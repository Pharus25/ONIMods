using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace AiDupe
{
    /// <summary>
    /// 没活干时出门探索：走到够得着的远处看看，优先去迷雾边上，逛几处就回来。走到哪，游戏自己会照亮哪。
    /// 大脑可以主动选；一直闲着没人管时，身体也会自己去。只走路，不挖也不造，一有活就不逛了。
    /// </summary>
    internal sealed class AiExplorer
    {
        private const float BoredAfter = 120f;   // 闲这么久就自己出门（游戏秒）
        private const float Pause = 300f;        // 两次出门至少隔这么久
        private const float TryAgain = 30f;      // 没有地方可去时，隔这么久再找
        private const int DailyLimit = 3;        // 每个周期最多出门几次
        private const int FarEnough = 12;        // 离现在的地方、最近去过的地方至少几格
        private const int MaxCost = 1200;        // 最远走多远，平地走一格是 10
        private const int MaxTries = 5;          // 每次最多细看几个地方，找路比较慢
        private const int Remember = 20;         // 记得最近去过的几处，不老去同一个地方
        private const int LongestHeldBreath = 8; // 路上最多连着几格不能呼吸
        private const int MaxGerms = 500;
        private const float MaxRadiation = 100f;

        private const SafeCellQuery.SafeFlags GoodSpot =
            SafeCellQuery.SafeFlags.IsClear | SafeCellQuery.SafeFlags.IsNotLadder | SafeCellQuery.SafeFlags.IsNotTube | SafeCellQuery.SafeFlags.IsBreathable |
            SafeCellQuery.SafeFlags.IsNotLiquid | SafeCellQuery.SafeFlags.IsNotLiquidOnMyFace;

        /// <summary>站在一处时，看这些方向是不是还有迷雾。游戏会照亮 18 格以内。</summary>
        private static readonly CellOffset[] Around = new[] { 8, 15 }.SelectMany(r => Enumerable.Range(0, 12).Select(i =>
            new CellOffset(Mathf.RoundToInt(r * Mathf.Cos(i * Mathf.PI / 6f)), Mathf.RoundToInt(r * Mathf.Sin(i * Mathf.PI / 6f))))).ToArray();

        private readonly MinionIdentity dupe;
        private readonly Navigator navigator;
        private readonly List<int> visited = new List<int>();
        private readonly int offerId = Chore.GetNextChoreID();
        private int planned = Grid.InvalidCell;
        private Trip trip;
        private float nextTime, nextTry;
        private int cycle = -1, trips;

        internal AiExplorer(MinionIdentity dupe)
        {
            this.dupe = dupe;
            navigator = dupe.GetComponent<Navigator>();
        }

        private static float Now => GameClock.Instance.GetTime();

        // ---- 要不要去 ----

        /// <summary>现在可以出门的话，给大脑看的选项；不合适时是 null。free 是他手上没有事。</summary>
        internal Idea Offer(bool free)
        {
            planned = free && CanGo() ? FindSpot(Grid.PosToCell(dupe.gameObject)) : Grid.InvalidCell;
            return planned == Grid.InvalidCell ? null : new Idea { Kind = Idea.Kinds.Explore, Id = offerId, Name = "探索", Cell = planned };
        }

        internal bool IsOffer(int id) => id == offerId;

        /// <summary>大脑选了出门。他想的这段时间里可能已经来了活，或者路不通了，那时返回 false。</summary>
        internal bool Go(bool free)
        {
            if (trip != null) return true;
            if (!free || !CanGo()) return false;
            int here = Grid.PosToCell(dupe.gameObject);
            int spot = planned != Grid.InvalidCell && IsSafeTrip(here, planned, here) ? planned : FindSpot(here);
            return Begin(spot, false);
        }

        /// <summary>每秒一次。idleFor 是已经闲了多久（游戏秒），在歇着或有打算时是 0。</summary>
        internal void Tick(float idleFor, bool free)
        {
            if (trip != null)
            {
                trip.LookAround();
                if (!SafeTime() || trip.IsStuckAtHome) Stop();
                return;
            }
            if (idleFor < BoredAfter || Now < nextTry || !free || !CanGo()) return;
            nextTry = Now + TryAgain;
            if (Begin(FindSpot(Grid.PosToCell(dupe.gameObject)), true))
                EventHub.Publish("bored", "你在家闲得无聊，自己出门探索去了。");
        }

        private bool CanGo()
        {
            int today = GameClock.Instance.GetCycle();
            if (today != cycle)
            {
                cycle = today;
                trips = 0;
            }
            return trips < DailyLimit && Now >= nextTime && SafeTime() && FeelsGood();
        }

        private bool SafeTime()
        {
            WorldContainer world = dupe.GetMyWorld();
            if (!AiIdeas.Enabled || world == null || world.IsModuleInterior || world.IsRedAlert() || world.IsYellowAlert()) return false;
            var types = Db.Get().ScheduleBlockTypes;
            var schedule = dupe.GetComponent<Schedulable>();
            return schedule.IsAllowed(types.Work) || schedule.IsAllowed(types.Recreation);
        }

        /// <summary>饿了、困了、受伤了就不出远门。穿着太空服也不去，免得把公用的衣服穿走。</summary>
        private bool FeelsGood()
        {
            var amounts = Db.Get().Amounts;
            const PathFinder.PotentialPath.Flags suits = PathFinder.PotentialPath.Flags.HasAtmoSuit | PathFinder.PotentialPath.Flags.HasJetPack |
                                                         PathFinder.PotentialPath.Flags.HasOxygenMask | PathFinder.PotentialPath.Flags.HasLeadSuit;
            return (navigator.flags & suits) == 0 &&
                   (Perception.Percent(amounts.Calories, dupe) ?? 100) >= 40 && (Perception.Percent(amounts.Stamina, dupe) ?? 100) >= 30 &&
                   (Perception.Percent(amounts.HitPoints, dupe) ?? 100) >= 85 && (Perception.Percent(amounts.Breath, dupe) ?? 100) >= 90 &&
                   (Perception.Percent(amounts.Bladder, dupe) ?? 0) <= 60;
        }

        // ---- 去哪 ----

        /// <summary>够得着、站着舒服、最想去的一处：迷雾越多越想去，其次是天然的地方，太远的不太想去。没有就是 InvalidCell。</summary>
        internal int FindSpot(int home)
        {
            int here = Grid.PosToCell(dupe.gameObject);
            WorldContainer world = dupe.GetMyWorld();
            if (world == null || !Grid.IsValidCell(here)) return Grid.InvalidCell;

            var spots = new List<(int cell, float wish)>();
            Vector2I corner = world.WorldOffset, size = world.WorldSize;
            for (int y = corner.y; y < corner.y + size.y; y++)
            for (int x = corner.x; x < corner.x + size.x; x++)
            {
                int cell = Grid.XYToCell(x, y);
                int cost = navigator.GetNavigationCost(cell);
                if (cost < 0 || cost > MaxCost || !Grid.IsVisible(cell) || !navigator.NavGrid.NavTable.IsValid(cell, NavType.Floor)) continue;
                if (IsNear(cell, here) || visited.Any(v => IsNear(cell, v)) || !IsHealthy(cell)) continue;
                bool wild = !Grid.Foundation[Grid.CellBelow(cell)] && !AiIdeas.HasThing(cell);
                spots.Add((cell, 100f * Fog(cell) + (wild ? 15f : 0f) + UnityEngine.Random.Range(0f, 25f) - cost / 40f));
            }

            MinionBrain brain = dupe.GetComponent<MinionBrain>();
            int tries = 0;
            foreach ((int cell, _) in spots.OrderByDescending(s => s.wish))
            {
                if ((SafeCellQuery.GetFlags(cell, brain) & GoodSpot) != GoodSpot) continue;
                if (IsSafeTrip(here, cell, home)) return cell;
                if (++tries == MaxTries) break;
            }
            return Grid.InvalidCell;
        }

        private static bool IsNear(int a, int b)
        {
            Vector2I p = Grid.CellToXY(a), q = Grid.CellToXY(b);
            return Grid.WorldIdx[a] == Grid.WorldIdx[b] && Math.Max(Math.Abs(p.x - q.x), Math.Abs(p.y - q.y)) < FarEnough;
        }

        /// <summary>站在这里，周围有多少是还没探明的，0 到 1。</summary>
        private static float Fog(int cell) => Around.Count(o =>
        {
            if (!Grid.IsCellOffsetValid(cell, o)) return false;
            int near = Grid.OffsetCell(cell, o);
            return Grid.WorldIdx[near] == Grid.WorldIdx[cell] && Grid.Visible[near] == 0;
        }) / (float)Around.Length;

        private static bool IsHealthy(int cell) =>
            AiIdeas.GoodTemperature(cell) && Grid.Radiation[cell] < MaxRadiation && Grid.DiseaseCount[cell] < MaxGerms;

        /// <summary>去得了，也回得来，路上都没有危险。</summary>
        private bool IsSafeTrip(int here, int spot, int home) =>
            IsSafePath(here, navigator.CurrentNavType, spot) && (spot == home || IsSafePath(spot, NavType.Floor, home));

        private bool IsSafePath(int from, NavType stance, int to)
        {
            var path = new PathFinder.Path();
            PathFinder.Run(navigator.NavGrid, navigator.GetCurrentAbilities(), new PathFinder.PotentialPath(from, stance, navigator.flags), PathFinderQueries.cellQuery.Reset(to), ref path);
            if (!path.IsValid()) return false;
            OxygenBreather breather = dupe.GetComponent<OxygenBreather>();
            int held = 0;
            foreach (PathFinder.Path.Node node in path.nodes)
            {
                int cell = node.cell;
                // 不去穿脱太空服，也不走玩家不让闲人走的地方。
                if (!IsHealthy(cell) || Grid.HasSuitMarker[cell] || Grid.PreventIdleTraversal[cell] || Grid.IsSubstantialLiquid(Grid.CellAbove(cell))) return false;
                bool air = breather == null || GasBreatherFromWorldProvider.GetBestBreathableCellAroundSpecificCell(cell, Grid.DefaultOffset, breather).IsBreathable;
                held = air ? 0 : held + 1;
                if (held > LongestHeldBreath) return false;
            }
            return true;
        }

        // ---- 出门 ----

        private bool Begin(int spot, bool bored)
        {
            if (spot == Grid.InvalidCell) return false;
            trips++;
            trip = new Trip(this, dupe, spot, bored);
            Log.Info(Perception.Plain(dupe.GetProperName()) + (bored ? " 闲得无聊，出门探索" : " 想出门探索"));
            return true;
        }

        /// <summary>去做别的了，或者不让去了。</summary>
        internal void Stop() => trip?.Cancel();

        internal void Remembered(int cell)
        {
            visited.Add(cell);
            if (visited.Count > Remember) visited.RemoveAt(0);
        }

        /// <summary>这一趟结束了。started 是真的动身了，没动身不算一次。report 是告诉大脑的话，没什么可说时是 null。</summary>
        internal void Ended(bool started, string report)
        {
            trip = null;
            if (started) nextTime = Now + Pause;
            else trips = Math.Max(0, trips - 1);
            if (report != null) EventHub.Publish("explored", report);
        }
    }

    /// <summary>出门一趟：走到一处，左右看看，再去下一处，最后回到出发的地方。被别的事打断就到此为止。</summary>
    internal sealed class Trip
    {
        private const int MaxStops = 3;
        private const float TimeLimit = 240f; // 逛了这么久就不再去新的地方（游戏秒）
        private const float StartLimit = 10f; // 这么久还没动身就算了（游戏秒）
        private const int MaxNames = 6;

        private readonly AiExplorer explorer;
        private readonly MinionIdentity dupe;
        private readonly bool bored;
        private readonly ExploreChore chore;
        private readonly float startedAt = GameClock.Instance.GetTime();
        private readonly byte[] knownBefore = (byte[])Grid.Visible.Clone(); // 出门前已经探明的地方
        private readonly HashSet<string> found = new HashSet<string>(), seen = new HashSet<string>(); // 第一次看到的，和早就知道的
        private int stops;
        private bool started, newLand, cancelled, over;

        internal int Home { get; }
        internal int Target { get; private set; }

        internal Trip(AiExplorer explorer, MinionIdentity dupe, int first, bool bored)
        {
            this.explorer = explorer;
            this.dupe = dupe;
            this.bored = bored;
            Home = Grid.PosToCell(dupe.gameObject);
            Target = first;
            chore = new ExploreChore(this, dupe);
        }

        /// <summary>刚要出门就来了别的事，一直没动身。不留着，免得忙完了又突然跑出去。</summary>
        internal bool IsStuckAtHome => !started && GameClock.Instance.GetTime() - startedAt > StartLimit;

        internal void SetOut() => started = true;

        internal void Arrive()
        {
            stops++;
            explorer.Remembered(Grid.PosToCell(dupe.gameObject));
            LookAround();
        }

        /// <summary>还想去下一处就返回 true。走不到的也算去过，不会一直试同一个地方。</summary>
        internal bool HasNext(bool arrived)
        {
            if (!arrived) explorer.Remembered(Target);
            if (!arrived || stops >= MaxStops || GameClock.Instance.GetTime() - startedAt > TimeLimit) return false;
            Target = explorer.FindSpot(Home);
            return Target != Grid.InvalidCell;
        }

        /// <summary>记下眼前的动物、野生植物、喷泉和新发现的金属矿。</summary>
        internal void LookAround()
        {
            if (over || dupe == null || !chore.InProgress()) return;
            int here = Grid.PosToCell(dupe.gameObject);
            if (!Grid.IsValidCell(here)) return;
            foreach (int cell in AiIdeas.CellsInSight(here))
            {
                if (knownBefore[cell] != 0) continue;
                newLand = true;
                if (Grid.Solid[cell] && Grid.Element[cell].materialCategory == GameTags.Metal) found.Add(Perception.Plain(Grid.Element[cell].name));
            }
            foreach (Geyser geyser in Components.Geysers.GetItems(Grid.WorldIdx[here])) Note(here, geyser);
            foreach (Capturable critter in Components.Capturables.Items) Note(here, critter);
            foreach (HarvestDesignatable plant in Components.HarvestDesignatables.Items)
                if (plant != null && !plant.InPlanterBox) Note(here, plant);
        }

        private void Note(int here, KMonoBehaviour thing)
        {
            if (thing == null || thing.HasTag(GameTags.Stored)) return;
            int cell = Grid.PosToCell(thing.gameObject);
            if (!Perception.InSight(here, cell)) return;
            (knownBefore[cell] == 0 ? found : seen).Add(Perception.Plain(thing.GetProperName()));
        }

        internal void Cancel()
        {
            cancelled = true;
            chore.Cancel("explore cancelled");
            End(false); // 还没动身时，任务不会通知
        }

        internal void End(bool finished)
        {
            if (over) return;
            over = true;
            if (GameClock.Instance == null) return; // 正在退出殖民地
            explorer.Ended(started, cancelled || stops == 0 && !newLand ? null : Report(finished));
        }

        private string Report(bool finished)
        {
            string text = finished ? (bored ? "你闲着没事，出门探索了一趟，刚回来。" : "你出门探索了一趟，刚回来。") : "你出门探索，逛到一半有别的事，就不逛了。";
            text += newLand ? "你看到了一片以前没探明的地方" : "这次去的都是早就探明的地方";
            if (newLand && found.Count > 0) text += "，第一次看到那里有：" + Names(found);
            else if (seen.Count > 0) text += "，路上看到了：" + Names(seen);
            return text + "。";
        }

        private static string Names(IEnumerable<string> names) => string.Join("、", names.Take(MaxNames));
    }

    /// <summary>探索的任务。和原版的“空闲”同一级，只比它优先一点，所以有任何正经活、想吃饭睡觉时都会让开。</summary>
    internal sealed class ExploreChore : Chore<ExploreChore.Instance>
    {
        private static ChoreType kind;

        /// <summary>自己的任务名，这样游戏里显示的是探索，不是空闲。</summary>
        private static ChoreType Kind
        {
            get
            {
                if (kind != null) return kind;
                ChoreType idle = Db.Get().ChoreTypes.Idle;
                return kind = new ChoreType("AiDupeExplore", null, new string[0], "", "出门探索", "正在探索", "闲着没活干，到处走走看看，有活时会回来干活", new Tag[0], idle.priority, idle.explicitPriority)
                    { interruptPriority = idle.interruptPriority + 1 }; // 要比“空闲”高才换得过去，别的任务都高出 100 以上
            }
        }

        internal ExploreChore(Trip trip, MinionIdentity dupe)
            : base(Kind, dupe, dupe.GetComponent<ChoreProvider>(), false, null, null, null,
                PriorityScreen.PriorityClass.idle, 6, false, true, 0, false, ReportManager.ReportType.IdleTime)
        {
            showAvailabilityInHoverText = false;
            smi = new Instance(this, trip, dupe.gameObject);
        }

        internal sealed class Instance : GameStateMachine<States, Instance, ExploreChore, object>.GameInstance
        {
            internal readonly Trip Trip;
            internal bool Finished;

            internal Instance(ExploreChore master, Trip trip, GameObject one) : base(master)
            {
                Trip = trip;
                sm.One.Set(one, smi, false);
            }

            internal void Next(bool arrived) => GoTo(Trip.HasNext(arrived) ? sm.walk : sm.back);
        }

        internal sealed class States : GameStateMachine<States, Instance, ExploreChore>
        {
#pragma warning disable 649 // 由游戏自动创建
            internal TargetParameter One;
            internal State walk, look, turn, next, lost, back, done;
#pragma warning restore 649

            public override void InitializeStates(out BaseState default_state)
            {
                default_state = walk;
                Target(One);
                root.Exit(smi => smi.Trip.End(smi.Finished));
                walk.Enter(smi => smi.Trip.SetOut()).MoveTo(smi => smi.Trip.Target, look, lost);
                look.Enter(smi => smi.Trip.Arrive()).PlayAnim("idle_default", KAnim.PlayMode.Loop).ScheduleGoTo(3f, turn);
                turn.Enter(smi => smi.GetComponent<Facing>().SwapFacing()).PlayAnim("idle_default", KAnim.PlayMode.Loop).ScheduleGoTo(3f, next);
                next.Enter(smi => smi.Next(true));
                lost.Enter(smi => smi.Next(false));
                back.MoveTo(smi => smi.Trip.Home, done, done);
                done.Enter(smi => smi.Finished = true).ReturnSuccess();
            }
        }
    }
}
