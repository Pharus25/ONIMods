using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using UnityEngine;

namespace AIDupe
{
    /// <summary>他自己看到、没人标记、但可以去做的一件事。</summary>
    internal sealed class Idea
    {
        internal enum Kinds { Dig, Harvest, Sweep, Build, Explore }

        internal Kinds Kind;
        internal int Id;             // 和任务编号一起分配，不会重复
        internal string Name;        // 铜矿、毛刺花、梯子……
        internal int Cell;
        internal GameObject Target;  // 植物或地上的东西，挖掘和建造没有
        internal BuildingDef Def;    // 要造什么，只有建造有
        internal List<int> Cells;    // 打算造在哪些格，只有建造有。梯子从下往上，别的只有一格
        internal int Goal = Grid.InvalidCell; // 接梯子是想上到哪里
        internal int Cost;           // 走过去要多远

        internal string Label => (Kind == Kinds.Dig ? "挖" : Kind == Kinds.Harvest ? "收野生的" : Kind == Kinds.Sweep ? "收拾地上的" : Kind == Kinds.Explore ? "出门" : "造") + Name;

        /// <summary>认出是不是同一处。建造只看造什么：换个位置还是同一个想法，被取消了当天也不再提。</summary>
        internal string Key => Def != null ? Kind + ":" + Def.PrefabID : Kind + ":" + (Target == null ? Cell : Target.GetComponent<KPrefabID>().InstanceID);

        internal bool IsLike(Idea other) => Kind == other.Kind && Name == other.Name;
    }

    /// <summary>在他身边找没人标记、做了也不会弄坏基地的事。只看得见、够得着的才算。</summary>
    internal sealed class AiIdeas
    {
        private const int DailyLimit = 12;          // 每个周期最多自己下几次单
        private const int DailyBuilds = 3;          // 其中最多问几次能不能造东西，一架梯子算一次
        private const int MaxDigs = 4, MaxOthers = 2; // 每种最多列几件
        private const float Coldest = 253f, Hottest = 318f; // 零下 20 度到 45 度，超出就不去
        private const int TooHard = 150;            // 这么硬的（例如深渊晶石）留给玩家决定
        private const string OffTag = "AiDupeNoIdeas"; // 写在存档里，不能改

        /// <summary>挖开会放出病菌、毒气或辐射的，不自己去挖。</summary>
        private static readonly HashSet<SimHashes> Nasty = new HashSet<SimHashes>
            { SimHashes.SlimeMold, SimHashes.ToxicSand, SimHashes.BleachStone, SimHashes.UraniumOre };

        private static readonly CellOffset[] Ring = // 绕一圈，从正上方开始
        {
            new CellOffset(0, 1), new CellOffset(1, 1), new CellOffset(1, 0), new CellOffset(1, -1),
            new CellOffset(0, -1), new CellOffset(-1, -1), new CellOffset(-1, 0), new CellOffset(-1, 1)
        };

        private readonly MinionIdentity dupe;
        private readonly ChoreConsumer consumer;
        private readonly Navigator navigator;
        private readonly HashSet<string> refused = new HashSet<string>(); // 今天被叫停或做不成的，不再提
        private Dictionary<string, Idea> offered = new Dictionary<string, Idea>();
        private readonly AiBuilds builds;
        private int cycle = -1, placed, built;

        internal AiIdeas(MinionIdentity dupe, ChoreConsumer consumer)
        {
            this.dupe = dupe;
            this.consumer = consumer;
            navigator = dupe.GetComponent<Navigator>();
            builds = new AiBuilds(dupe, consumer);
        }

        // ---- 开关，记在打印舱上，跟着存档走 ----

        internal static bool Enabled
        {
            get => !Components.Telepads.Items.Any(t => t != null && t.HasTag(OffTag));
            set
            {
                foreach (Telepad telepad in Components.Telepads.Items)
                {
                    if (telepad == null) continue;
                    var prefab = telepad.GetComponent<KPrefabID>();
                    if (value) prefab.RemoveTag(OffTag);
                    else prefab.AddTag(OffTag, serialize: true);
                }
            }
        }

        // ---- 给他看的 ----

        /// <summary>现在可以自己找来做的事，同类只列最近的一处。一次只问一样能不能造，等答复和正在造时不再提别的。</summary>
        internal IEnumerable<Idea> Offer(bool mayAskToBuild)
        {
            NewDay();
            var next = new Dictionary<string, Idea>();
            if (placed < DailyLimit)
            {
                foreach (Idea idea in FindAll().Where(i => i.Kind != Idea.Kinds.Build || mayAskToBuild && built < DailyBuilds).OrderBy(i => i.Cost).GroupBy(i => i.Label).Select(g => g.First())
                             .GroupBy(i => i.Kind).SelectMany(g => g.Take(g.Key == Idea.Kinds.Build ? int.MaxValue : g.Key == Idea.Kinds.Dig ? MaxDigs : MaxOthers)))
                {
                    // 同一处一直用同一个编号，他想的时候再看一眼也不会变。
                    idea.Id = offered.TryGetValue(idea.Key, out Idea old) ? old.Id : Chore.GetNextChoreID();
                    next[idea.Key] = idea;
                }
            }
            offered = next;
            return next.Values;
        }

        /// <summary>他选的编号是不是自己的想法。</summary>
        internal Idea Find(int id) => offered.Values.FirstOrDefault(i => i.Id == id);

        /// <summary>他想的这段时间里，情况可能已经变了，动手前重新看一遍。</summary>
        internal bool StillGood(Idea idea) =>
            idea.Kind == Idea.Kinds.Build ? MayWork && builds.StillGood(idea) : FindAll().Any(i => i.Key == idea.Key);

        /// <summary>做完一处，接着做最近的同一种。大堆的东西一次搬不完，可以再搬；收过的植物不能再收；造东西只造玩家同意过的那几格。</summary>
        internal Idea Next(Idea done) => done.Kind == Idea.Kinds.Build ? MayWork ? builds.Next(done) : null : FindAll()
            .Where(i => i.IsLike(done) && (i.Kind != Idea.Kinds.Harvest || i.Key != done.Key)).OrderBy(i => i.Cost).FirstOrDefault();

        internal void CountPlaced(Idea idea)
        {
            placed++;
            if (idea.Kind == Idea.Kinds.Build) built++;
        }

        internal List<Tag> MaterialsFor(Idea idea) => idea.Def == null ? null : builds.Materials(idea.Def);

        /// <summary>玩家同意以后再看一眼那个地方。放蓝图不用等到工作时间，到时候他自然会去造。</summary>
        internal bool CanStillBuild(Idea idea) => Enabled && builds.StillGood(idea);

        internal void Refuse(Idea idea)
        {
            NewDay(); // 刚过午夜时，不要马上又被清掉
            refused.Add(idea.Key);
        }

        private void NewDay()
        {
            int today = GameClock.Instance.GetCycle();
            if (today == cycle) return;
            cycle = today;
            placed = built = 0;
            refused.Clear();
        }

        private bool MayWork => Enabled && Grid.IsValidCell(Grid.PosToCell(dupe.gameObject)) && dupe.GetMyWorld()?.IsRedAlert() == false && WorkTime;

        internal bool WorkTime => dupe.GetComponent<Schedulable>().IsAllowed(Db.Get().ScheduleBlockTypes.Work);

        // ---- 找 ----

        private IEnumerable<Idea> FindAll()
        {
            if (!MayWork) return Enumerable.Empty<Idea>();
            int here = Grid.PosToCell(dupe.gameObject);
            return Digs(here).Concat(Harvests(here)).Concat(Sweeps(here)).Concat(builds.Find(here)).Where(i => !refused.Contains(i.Key));
        }

        private IEnumerable<Idea> Digs(int here)
        {
            if (!consumer.IsPermittedOrEnabled(Db.Get().ChoreTypes.Dig, null)) yield break;
            if (!DigTool.Instance.IsActiveLayer(ToolParameterMenu.FILTERLAYERS.TILES)) yield break; // 挖掘工具只选了背景墙时标不了
            foreach (int cell in CellsInSight(here))
            {
                if (!CanDig(cell) || !SafeToDig(cell)) continue;
                int cost = CostToReach(navigator, cell, OffsetGroups.InvertedStandardTableWithCorners);
                if (cost >= 0) yield return new Idea { Kind = Idea.Kinds.Dig, Name = NameOf(Grid.Element[cell]), Cell = cell, Cost = cost };
            }
        }

        internal static IEnumerable<int> CellsInSight(int here)
        {
            const int r = Perception.SightRadius;
            for (int dy = -r; dy <= r; dy++)
            for (int dx = -r; dx <= r; dx++)
            {
                int cell = Grid.OffsetCell(here, dx, dy);
                if (Perception.InSight(here, cell)) yield return cell;
            }
        }

        internal static bool IsNasty(Tag material)
        {
            Element element = ElementLoader.GetElement(material);
            return element != null && Nasty.Contains(element.id);
        }

        private static string NameOf(Element element) => Perception.Plain(element.name);

        private bool CanDig(int cell)
        {
            if (!Grid.Solid[cell] || Grid.Foundation[cell] || Diggable.GetDiggable(cell) != null) return false;
            Element element = Grid.Element[cell];
            if (element.hardness >= TooHard || Nasty.Contains(element.id)) return false;
            return element.hardness < 50 || dupe.GetComponent<MinionResume>().HasPerk(Db.Get().SkillPerks.CanDigVeryFirm);
        }

        /// <summary>不挖地板，不挖穿隔墙，不碰建筑和植物，不靠近液体、真空、太冷太热和没探索的地方。</summary>
        private static bool SafeToDig(int cell)
        {
            if (!GoodTemperature(cell) || HasThing(cell)) return false;
            int above = Grid.CellAbove(cell);
            if (!Grid.IsValidCell(above) || !Grid.Solid[above] || Grid.Element[above].IsUnstable) return false; // 上面能站人，或者会塌下来

            int openings = 0;
            bool wasOpen = IsOpen(Grid.OffsetCell(cell, Ring[Ring.Length - 1]));
            foreach (CellOffset offset in Ring)
            {
                int near = Grid.OffsetCell(cell, offset);
                if (!Grid.IsValidCell(near) || Grid.WorldIdx[near] != Grid.WorldIdx[cell] || !Grid.IsVisible(near)) return false;
                if (HasThing(near) || Grid.Element[near].hardness == byte.MaxValue || Grid.Element[near].IsLiquid || !GoodTemperature(near)) return false;
                bool open = IsOpen(near);
                if (open && Grid.Element[near].IsVacuum) return false;
                if (open && !wasOpen) openings++;
                wasOpen = open;
            }
            return openings <= 1; // 两边都是空的，挖开就通了
        }

        internal static bool IsOpen(int cell) => Grid.IsValidCell(cell) && !Grid.Solid[cell];

        internal static bool HasThing(int cell) =>
            Grid.Objects[cell, (int)ObjectLayer.Building] != null || Grid.Objects[cell, (int)ObjectLayer.Plants] != null ||
            Grid.Objects[cell, (int)ObjectLayer.FoundationTile] != null || Grid.Objects[cell, (int)ObjectLayer.LadderTile] != null;

        internal static bool GoodTemperature(int cell) =>
            Grid.Element[cell].IsVacuum || Grid.Temperature[cell] > Coldest && Grid.Temperature[cell] < Hottest;

        /// <summary>走到够得着这一格的地方要多远，够不着是 -1。table 是游戏自己的表：每行第一格站人，后面几格不能有东西挡着。</summary>
        internal static int CostToReach(Navigator navigator, int cell, CellOffset[][] table)
        {
            int best = -1;
            foreach (CellOffset[] reach in table)
            {
                int stand = Grid.OffsetCell(cell, reach[0]);
                int cost = navigator.GetNavigationCost(stand);
                if (cost < 0 || best >= 0 && cost >= best || !GoodTemperature(stand)) continue;
                if (reach.Skip(1).All(o => IsOpen(Grid.OffsetCell(cell, o)))) best = cost;
            }
            return best;
        }

        /// <summary>只收野生的：种下去的作物默认会自动收，没收的是玩家特意关掉的。</summary>
        private IEnumerable<Idea> Harvests(int here)
        {
            if (!consumer.IsPermittedOrEnabled(Db.Get().ChoreTypes.Harvest, null)) yield break;
            foreach (HarvestDesignatable plant in Components.HarvestDesignatables.Items)
            {
                if (plant == null || plant.InPlanterBox || plant.HarvestWhenReady || plant.MarkedForHarvest) continue;
                int cell = Grid.PosToCell(plant.gameObject);
                if (!Perception.InSight(here, cell) || !GoodTemperature(cell)) continue;
                Harvestable harvest = plant.GetComponent<Harvestable>();
                if (harvest == null || !harvest.CanBeHarvested) continue;
                int cost = navigator.GetNavigationCost(harvest);
                if (cost >= 0) yield return new Idea { Kind = Idea.Kinds.Harvest, Name = Perception.Plain(plant.GetProperName()), Cell = cell, Target = plant.gameObject, Cost = cost };
            }
        }

        /// <summary>矿石和食物，而且有仓库愿意收。</summary>
        private IEnumerable<Idea> Sweeps(int here)
        {
            if (!consumer.IsPermittedOrEnabled(Db.Get().ChoreTypes.Transport, null)) yield break;
            foreach (Pickupable item in Components.Pickupables.Items)
            {
                if (item == null || item.IsEntombed || item.Clearable == null || !item.Clearable.isClearable) continue;
                int cell = Grid.PosToCell(item.gameObject);
                if (!Perception.InSight(here, cell) || !GoodTemperature(cell)) continue;
                KPrefabID prefab = item.KPrefabID;
                if (prefab.HasTag(GameTags.Stored) || prefab.HasTag(GameTags.Garbage) || prefab.HasTag(GameTags.MarkedForMove)) continue;
                if (item.GetComponent<ElementChunk>() == null && item.GetComponent<Edible>() == null) continue;
                if (!GlobalChoreProvider.Instance.ClearableHasDestination(item)) continue;
                int cost = navigator.GetNavigationCost(item);
                if (cost >= 0) yield return new Idea { Kind = Idea.Kinds.Sweep, Name = Perception.Plain(item.GetProperName()), Cell = cell, Target = item.gameObject, Cost = cost };
            }
        }
    }

    /// <summary>替他下的一张单，和玩家用工具标记的一样，只是留给他自己做。</summary>
    internal sealed class Order
    {
        internal enum States { Open, Done, Cancelled }

        private const string MarkTag = "AiDupeOrder"; // 读档后靠它找到没做完的单。写在存档里，不能改
        private static readonly AccessTools.FieldRef<Harvestable, Chore> HarvestChore = AccessTools.FieldRefAccess<Harvestable, Chore>("chore");
        private static readonly AccessTools.FieldRef<Constructable, Chore> BuildChore = AccessTools.FieldRefAccess<Constructable, Chore>("buildChore");
        private const float MarkerDelay = 2f; // 刚标记好要等一会儿才有任务（游戏秒）

        internal readonly Idea Idea;
        private readonly float placedAt = GameClock.Instance.GetTime();
        private readonly ChoreConsumer consumer;
        private GameObject marker; // 挖掘标记、蓝图、植物或地上的东西
        private Chore reserved;

        private Order(Idea idea, ChoreConsumer consumer, GameObject marker)
        {
            Idea = idea;
            this.consumer = consumer;
            this.marker = marker;
        }

        /// <summary>标不上时返回 null。</summary>
        internal static Order Place(Idea idea, ChoreConsumer consumer, List<Tag> materials)
        {
            GameObject marker = idea.Kind == Idea.Kinds.Dig ? DigTool.PlaceDig(idea.Cell)
                : idea.Kind == Idea.Kinds.Build ? PlaceBlueprint(idea, materials) : idea.Target;
            if (marker == null) return null;
            if (idea.Kind == Idea.Kinds.Harvest) marker.GetComponent<HarvestDesignatable>().MarkForHarvest();
            if (idea.Kind == Idea.Kinds.Sweep) marker.GetComponent<Clearable>().MarkForClear();
            else marker.GetComponent<KPrefabID>().AddTag(MarkTag, serialize: true);
            return new Order(idea, consumer, marker);
        }

        private static GameObject PlaceBlueprint(Idea idea, List<Tag> materials) => materials == null ? null
            : idea.Def.TryPlace(null, Grid.CellToPosCBC(idea.Cell, idea.Def.SceneLayer), Orientation.Neutral, materials, null, false);

        /// <summary>
        /// 这张单现在对应的任务。标记要到下一帧才有任务，那之前是 null。
        /// 清扫用的是仓库的搬运，建造要先运料再动手，运料也是搬运，这些由 TryContext 找到。
        /// </summary>
        internal Chore Chore
        {
            get
            {
                if (IsSweep || marker == null) return reserved;
                Chore chore = Idea.Kind == Idea.Kinds.Dig ? marker.GetComponent<Diggable>().chore
                    : Idea.Kind == Idea.Kinds.Harvest ? HarvestChore(marker.GetComponent<Harvestable>())
                    : BuildChore(marker.GetComponent<Constructable>());
                if (chore == null && reserved is FetchChore && reserved.isComplete) return null; // 运完一趟，还没造好
                if (chore != null && !ReferenceEquals(chore, reserved))
                {
                    reserved = chore;
                    if (chore.driver == null) (chore as StandardChoreBase)?.SetOverrideTarget(consumer); // 别人不会来抢
                }
                return reserved;
            }
        }

        private bool IsSweep => Idea.Kind == Idea.Kinds.Sweep;

        internal bool IsBuild => Idea.Kind == Idea.Kinds.Build;

        /// <summary>刚标记好，任务马上就有。</summary>
        internal bool IsFresh => !IsSweep && GameClock.Instance.GetTime() - placedAt < MarkerDelay;

        /// <summary>下一步该做的任务。找不到时，waiting 表示等一等就好，不是做不了。</summary>
        internal bool TryContext(out Chore.Precondition.Context context, out bool waiting)
        {
            waiting = false;
            if (IsSweep) return TrySweep(out context);
            Chore chore = Chore;
            if (chore != null && !(IsBuild && chore is FetchChore))
            {
                foreach (Chore.Precondition.Context possible in Perception.AvailableToSwitch(consumer))
                {
                    if (!ReferenceEquals(possible.chore, chore)) continue;
                    context = possible;
                    return true;
                }
                context = default;
                return false;
            }
            if (IsBuild && TryDeliver(out context, out waiting)) return true;
            context = default;
            waiting |= IsFresh;
            return false;
        }

        /// <summary>给蓝图运料。别人正在运的话就等他。</summary>
        private bool TryDeliver(out Chore.Precondition.Context context, out bool waiting)
        {
            context = default;
            waiting = false;
            if (marker == null || !GlobalChoreProvider.Instance.fetchMap.TryGetValue(marker.GetMyParentWorldId(), out List<FetchChore> all)) return false;
            foreach (FetchChore chore in all)
            {
                if (chore.destination == null || chore.destination.gameObject != marker) continue;
                if (chore.driver != null)
                {
                    waiting = true;
                    continue;
                }
                context = new Chore.Precondition.Context(chore, consumer.consumerState, true);
                context.RunPreconditions();
                if (!context.IsSuccess()) continue;
                reserved = chore;
                return true;
            }
            return false;
        }

        /// <summary>给要清扫的东西找一个仓库。原版只会给出一件，不一定是他想收的那件，所以自己配对。</summary>
        private bool TrySweep(out Chore.Precondition.Context context)
        {
            context = default;
            Pickupable item = marker == null ? null : marker.GetComponent<Pickupable>();
            if (item == null || !item.KPrefabID.HasTag(GameTags.Garbage)) return false;
            var types = Db.Get().ChoreTypes;
            foreach (GlobalChoreProvider.Fetch fetch in GlobalChoreProvider.Instance.fetches)
            {
                FetchChore chore = fetch.chore;
                if (chore.choreType != types.StorageFetch && chore.choreType != types.FoodFetch) continue;
                if (chore.driver != null || chore.overrideTarget != null) continue;
                if (chore.criteria == FetchChore.MatchCriteria.MatchID
                        ? !chore.tags.Contains(item.KPrefabID.PrefabTag)
                        : !item.KPrefabID.HasTag(chore.tagsFirst)) continue;
                context = new Chore.Precondition.Context(chore, consumer.consumerState, true, item) { choreTypeForPermission = types.Transport };
                context.RunPreconditions();
                if (!context.IsSuccess()) continue;
                reserved = chore;
                return true;
            }
            return false;
        }

        /// <summary>doing 是他正在做，started 是他动过手。</summary>
        internal States Check(bool doing, bool started)
        {
            if (reserved != null && reserved.isComplete && !(IsBuild && reserved is FetchChore)) return States.Done;
            if (doing) return States.Open;
            switch (Idea.Kind)
            {
                case Idea.Kinds.Dig:
                    if (!Grid.Solid[Idea.Cell]) return States.Done;
                    return marker == null ? States.Cancelled : States.Open;
                case Idea.Kinds.Build:
                    GameObject there = Grid.Objects[Idea.Cell, (int)Idea.Def.ObjectLayer];
                    if (there != null && there.GetComponent<BuildingComplete>()?.Def == Idea.Def) return States.Done;
                    return marker == null ? States.Cancelled : States.Open;
                case Idea.Kinds.Harvest:
                    if (marker == null || !marker.GetComponent<Harvestable>().CanBeHarvested) return States.Done;
                    return marker.GetComponent<HarvestDesignatable>().MarkedForHarvest ? States.Open : States.Cancelled;
                default:
                    if (marker == null || marker.HasTag(GameTags.Stored)) return States.Done;
                    if (marker.HasTag(GameTags.Garbage)) return States.Open;
                    return started ? States.Done : States.Cancelled;
            }
        }

        /// <summary>做完了或不做了，把还留着的标记收走。</summary>
        internal void Withdraw()
        {
            GameObject target = marker;
            marker = null;
            if (target == null) return;
            if (IsSweep) target.GetComponent<Clearable>().CancelClearing();
            else Remove(target);
        }

        private static void Remove(GameObject target)
        {
            target.GetComponent<KPrefabID>().RemoveTag(MarkTag);
            HarvestDesignatable plant = target.GetComponent<HarvestDesignatable>();
            if (plant == null || plant.MarkedForHarvest) target.Trigger((int)GameHashes.Cancel);
        }

        /// <summary>读档前他没做完的单，读档后他已经不记得了，收走。</summary>
        internal static void RemoveLeftovers()
        {
            foreach (GameObject target in Components.Prioritizables.Items.Where(p => p != null).Select(p => p.gameObject) // 挖掘标记和蓝图
                         .Concat(Components.HarvestDesignatables.Items.Where(h => h != null).Select(h => h.gameObject))
                         .Where(g => g.HasTag(MarkTag)).ToList())
                Remove(target);
        }
    }
}
