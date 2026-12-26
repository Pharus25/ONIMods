using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using Klei.AI;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace AIDupe
{
    /// <summary>小人能知道的事：自己的身体、身边的环境、现在能做什么。不提供全图信息。</summary>
    internal static class Perception
    {
        internal const int SightRadius = 10;
        private const int MaxOptions = 14;
        private const int MaxBuildings = 12;
        private static readonly Regex Tags = new Regex("<[^>]*>");

        internal static string Plain(string text) => text == null ? "" : Tags.Replace(text, "");

        internal static int? Percent(Amount amount, MinionIdentity dupe)
        {
            AmountInstance value = amount.Lookup(dupe.gameObject);
            if (value == null || value.GetMax() <= 0f) return null;
            return Mathf.RoundToInt(100f * value.value / value.GetMax());
        }

        /// <summary>原版刚刚判定为可做的任务，最合适的排在最前面。</summary>
        internal static IEnumerable<Chore.Precondition.Context> Available(ChoreConsumer consumer)
        {
            List<Chore.Precondition.Context> contexts = consumer.GetLastPreconditionSnapshot().succeededContexts;
            for (int i = contexts.Count - 1; i >= 0; i--)
            {
                Chore.Precondition.Context context = contexts[i];
                if (context.chore != null && !context.chore.isComplete && context.IsSuccess()) yield return context;
            }
        }

        /// <summary>
        /// 除了 Available 的，再加上只因为没有手上的事优先、原版才没列出来的任务。玩家叫他换活时才用。
        /// </summary>
        internal static List<Chore.Precondition.Context> AvailableToSwitch(ChoreConsumer consumer)
        {
            var extra = new List<Chore.Precondition.Context>();
            foreach (Chore.Precondition.Context failed in consumer.GetLastPreconditionSnapshot().failedContexts)
                if (CanSwitch(consumer, failed, out Chore.Precondition.Context context)) extra.Add(context);
            extra.Sort(Chore.Precondition.Comparer);
            extra.Reverse();
            return Available(consumer).Concat(extra).ToList();
        }

        private static bool CanSwitch(ChoreConsumer consumer, Chore.Precondition.Context failed, out Chore.Precondition.Context context)
        {
            context = default;
            Chore chore = failed.chore;
            // 下面的重新判定会允许抢别人正在做的、留给别人的活，这里先排除。
            if (chore == null || chore.isNull || !chore.IsValid() || chore.isComplete || chore.driver != null) return false;
            if (chore.overrideTarget != null && chore.overrideTarget != consumer) return false;
            if (chore.masterPriority.priority_class == PriorityScreen.PriorityClass.idle) return false; // 想歇着用休息
            List<Chore.PreconditionInstance> conditions = chore.GetPreconditions();
            if (failed.failedPreconditionId < 0 || failed.failedPreconditionId >= conditions.Count) return false;
            string reason = conditions[failed.failedPreconditionId].condition.id;
            if (reason != ChorePreconditions.instance.IsMoreSatisfyingEarly.id && reason != ChorePreconditions.instance.IsMoreSatisfyingLate.id) return false;

            // 原版在这一条就停了，后面的条件（够不够得着、会不会做）还没看，要重新判定。
            context = new Chore.Precondition.Context(chore, failed.consumerState, true, failed.data);
            context.RunPreconditions();
            return context.IsSuccess();
        }

        internal static string Label(Chore chore, MinionIdentity dupe)
        {
            string what = Plain(chore.choreType.Name);
            GameObject target = TargetOf(chore, dupe);
            return target == null ? what : what + "（" + Plain(target.GetProperName()) + "）";
        }

        private static GameObject TargetOf(Chore chore, MinionIdentity dupe)
        {
            if (chore.isNull || chore.target == null || chore.target.isNull) return null;
            GameObject target = chore.target.gameObject;
            return target == null || target == dupe.gameObject ? null : target;
        }

        internal static JObject Describe(MinionIdentity dupe, AiCharacter character, ChoreConsumer consumer, ChoreDriver driver, IEnumerable<Idea> ideas, bool canSwitch)
        {
            int cell = Grid.PosToCell(dupe.gameObject);
            Chore current = driver.GetCurrentChore();
            JArray buildings = DescribeBuildings(cell, out bool more);
            return new JObject
            {
                ["self"] = DescribeSelf(dupe, character),
                ["doing"] = current == null ? null : Label(current, dupe),
                ["time"] = DescribeTime(dupe),
                ["at"] = DescribePosition(cell),
                ["place"] = DescribePlace(cell),
                ["people"] = DescribePeople(dupe, cell),
                ["buildings"] = buildings,
                ["moreBuildings"] = more,
                ["options"] = DescribeOptions(dupe, canSwitch ? AvailableToSwitch(consumer) : Available(consumer), ideas, cell)
            };
        }

        private static JObject DescribeSelf(MinionIdentity dupe, AiCharacter character)
        {
            var amounts = Db.Get().Amounts;
            var traits = new JArray();
            foreach (Trait trait in dupe.GetComponent<Traits>().TraitList)
                if (!string.IsNullOrEmpty(trait.Name))
                    traits.Add(Plain(trait.Name) + "：" + Plain(trait.description));

            return new JObject
            {
                ["name"] = Plain(dupe.GetProperName()),
                ["about"] = character?.About,
                ["persona"] = character?.Persona,
                ["traits"] = traits,
                ["stress"] = Percent(amounts.Stress, dupe),
                ["calories"] = Percent(amounts.Calories, dupe),
                ["stamina"] = Percent(amounts.Stamina, dupe),
                ["breath"] = Percent(amounts.Breath, dupe),
                ["health"] = Percent(amounts.HitPoints, dupe),
                ["bladder"] = Percent(amounts.Bladder, dupe)
            };
        }

        private static JObject DescribeTime(MinionIdentity dupe)
        {
            ScheduleBlock block = dupe.GetComponent<Schedulable>()?.GetSchedule()?.GetCurrentScheduleBlock();
            return new JObject
            {
                ["cycle"] = GameClock.Instance.GetCycle() + 1,
                ["dayPercent"] = Mathf.RoundToInt(100f * GameClock.Instance.GetCurrentCycleAsPercentage()),
                ["night"] = GameClock.Instance.IsNighttime(),
                ["schedule"] = block == null ? null : Plain(block.name)
            };
        }

        /// <summary>只给插件比较他有没有走动，不会告诉他坐标。</summary>
        private static JObject DescribePosition(int cell)
        {
            if (!Grid.IsValidCell(cell)) return null;
            Vector2I at = Grid.CellToXY(cell);
            return new JObject { ["world"] = (int)Grid.WorldIdx[cell], ["x"] = at.x, ["y"] = at.y };
        }

        private static JObject DescribePlace(int cell)
        {
            if (!Grid.IsValidCell(cell)) return null;
            Element element = Grid.Element[cell];
            return new JObject
            {
                ["element"] = Plain(element.name),
                ["breathable"] = element.HasTag(GameTags.Breathable),
                ["massKg"] = System.Math.Round(Grid.Mass[cell], 2),
                ["temperatureC"] = System.Math.Round(Grid.Temperature[cell] - 273.15f, 1)
            };
        }

        private static JArray DescribePeople(MinionIdentity dupe, int cell)
        {
            var people = new JArray();
            foreach (MinionIdentity other in Components.LiveMinionIdentities.Items)
            {
                if (other == null || other == dupe || !InSight(cell, Grid.PosToCell(other.gameObject))) continue;
                Chore chore = other.GetComponent<ChoreDriver>()?.GetCurrentChore();
                people.Add(new JObject
                {
                    ["name"] = Plain(other.GetProperName()),
                    ["where"] = Direction(cell, Grid.PosToCell(other.gameObject)),
                    ["doing"] = chore == null ? null : Label(chore, other)
                });
            }
            return people;
        }

        /// <summary>只说有什么，不说有几个：他走几步数量就会变，他会以为东西真的变多或变少了。</summary>
        private static JArray DescribeBuildings(int cell, out bool more)
        {
            List<string> names = Components.BuildingCompletes.Items
                .Where(b => b != null && InSight(cell, Grid.PosToCell(b.gameObject)))
                .GroupBy(b => Plain(b.GetProperName()))
                .OrderBy(g => g.Count()) // 砖、梯子这类数量多的不重要，排在后面
                .Select(g => g.Key)
                .ToList();
            more = names.Count > MaxBuildings;
            return new JArray(names.Take(MaxBuildings));
        }

        private static JArray DescribeOptions(MinionIdentity dupe, IEnumerable<Chore.Precondition.Context> available, IEnumerable<Idea> ideas, int cell)
        {
            var options = new JArray();
            var seen = new HashSet<string>();
            foreach (Chore.Precondition.Context context in available)
            {
                // 强制任务由身体自己处理，不需要选择。
                if (context.masterPriority.priority_class == PriorityScreen.PriorityClass.compulsory) continue;
                if (context.chore is ExploreChore) continue; // 已经要出门了，不用再选
                string label = Label(context.chore, dupe);
                if (!seen.Add(label)) continue; // 相同的事只列最合适的一个
                GameObject target = TargetOf(context.chore, dupe);
                options.Add(new JObject
                {
                    ["id"] = context.chore.id,
                    ["what"] = label,
                    ["where"] = target == null ? null : Direction(cell, Grid.PosToCell(target))
                });
                if (options.Count == MaxOptions) break;
            }
            foreach (Idea idea in ideas)
                options.Add(new JObject { ["id"] = idea.Id, ["what"] = idea.Label, ["where"] = Direction(cell, idea.Cell), ["own"] = true, ["ask"] = idea.Kind == Idea.Kinds.Build });
            return options;
        }

        internal static bool InSight(int from, int to)
        {
            if (!Grid.IsValidCell(from) || !Grid.IsValidCell(to)) return false;
            if (Grid.WorldIdx[from] != Grid.WorldIdx[to] || !Grid.IsVisible(to)) return false;
            Vector2I a = Grid.CellToXY(from), b = Grid.CellToXY(to);
            return Mathf.Abs(a.x - b.x) <= SightRadius && Mathf.Abs(a.y - b.y) <= SightRadius;
        }

        private static string Direction(int from, int to)
        {
            if (!Grid.IsValidCell(from) || !Grid.IsValidCell(to)) return null;
            Vector2I a = Grid.CellToXY(from), b = Grid.CellToXY(to);
            int dx = b.x - a.x, dy = b.y - a.y;
            if (Mathf.Abs(dx) <= 1 && Mathf.Abs(dy) <= 1) return "就在身边";
            string text = "";
            if (dx != 0) text += (dx > 0 ? "右" : "左") + Mathf.Abs(dx) + "格";
            if (dy != 0) text += (dy > 0 ? "上" : "下") + Mathf.Abs(dy) + "格";
            return text;
        }
    }
}
