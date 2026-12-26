using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Suit = PathFinder.PotentialPath.Flags;

namespace AiDupe
{
    /// <summary>
    /// 没活干时出门探索：走到够得着的远处看看，优先去迷雾边上，逛几处就回来。走到哪，游戏自己会照亮哪。
    /// 大脑可以主动选；一直闲着没人管时，身体也会自己去。只走路，不挖也不造，一有活就不逛了。
    /// 平时只去安全的地方；太空服检查站里有可用的太空服时，可以穿上去更远更危险的地方，回来时还掉。
    /// </summary>
    internal sealed class AiExplorer
    {
        private const float BoredAfter = 120f;   // 闲这么久就自己出门（游戏秒）
        private const float Pause = 300f;        // 两次出门至少隔这么久
        private const float TryAgain = 30f;      // 没有地方可去时，隔这么久再找
        private const int DailyLimit = 3;        // 每个周期最多出门几次
        private const int FarEnough = 12;        // 离现在的地方、最近去过的地方至少几格
        private const int MaxCost = 1200;        // 最远走多远，平地走一格是 10
        private const int HoursToGo = 7, HoursToReturn = 4; // 离睡觉至少还有这么多格日程才出门、才接着逛，一格是 25 秒。走得远时还要更早
        private const float SecondsPerStep = 1.5f, SecondsPerStepInSuit = 3f; // 走一格大约几秒，往慢里算
        private const int MaxTries = 8;          // 每次最多细看几个地方，找路比较慢
        private const int Remember = 20;         // 记得最近没走到的几处，不一直试同一个地方
        private const int LongestHeldBreath = 8; // 路上最多连着几格不能呼吸
        private const int MaxGerms = 500;
        internal const int AlreadyHome = 4;      // 离家不到这么远就算到了
        private const float MaxRadiation = 100f, MaxRadiationInLead = 290f; // 铅服能挡掉三分之二
        private const float ColdestInSuit = 173f, HottestInSuit = 423f;     // 穿气压服这类时，零下 100 度到 150 度。衣服能撑到更热，留些余地
        private const float ColdestInPassing = 213f, HottestInPassing = 343f; // 检查站门口常漏气，穿脱时路过几格，不烫伤冻伤就行
        private const int Doorstep = 4;                                     // 检查站前后几格算门口
        private const int SuitSteps = 120, MaskSteps = 40;                  // 穿着时最多走多少格，单程。氧气面罩的氧气少得多
        internal const Suit Airtight = Suit.HasAtmoSuit | Suit.HasJetPack | Suit.HasLeadSuit, AnySuit = Airtight | Suit.HasOxygenMask;

        private const SafeCellQuery.SafeFlags GoodSpot =
            SafeCellQuery.SafeFlags.IsClear | SafeCellQuery.SafeFlags.IsNotLadder | SafeCellQuery.SafeFlags.IsNotTube |
            SafeCellQuery.SafeFlags.IsNotLiquid | SafeCellQuery.SafeFlags.IsNotLiquidOnMyFace;

        /// <summary>站在一处时，看这些方向是不是还有迷雾。游戏会照亮 18 格以内。</summary>
        private static readonly CellOffset[] Around = new[] { 8, 15 }.SelectMany(r => Enumerable.Range(0, 12).Select(i =>
            new CellOffset(Mathf.RoundToInt(r * Mathf.Cos(i * Mathf.PI / 6f)), Mathf.RoundToInt(r * Mathf.Sin(i * Mathf.PI / 6f))))).ToArray();

        private readonly MinionIdentity dupe;
        private readonly Navigator navigator;
        private readonly AiPlaces places;
        private readonly AiRescue rescue;
        private readonly List<int> unreached = new List<int>();
        private readonly int offerId = Chore.GetNextChoreID();
        private int planned = Grid.InvalidCell;
        private int wayHome = Grid.InvalidCell; // 路通了，要走回这里
        private Trip trip;
        private float nextTime, nextTry;
        private int cycle = -1, trips;

        internal AiExplorer(MinionIdentity dupe, string id)
        {
            this.dupe = dupe;
            places = new AiPlaces(id);
            navigator = dupe.GetComponent<Navigator>();
            rescue = new AiRescue(dupe);
        }

        private static float Now => GameClock.Instance.GetTime();

        // ---- 要不要去 ----

        /// <summary>现在可以出门的话，给大脑看的选项；不合适时是 null。free 是他手上没有事。</summary>
        internal Idea Offer(bool free)
        {
            planned = free && CanGo() ? FindSpot(Grid.PosToCell(dupe.gameObject)) : Grid.InvalidCell;
            return planned == Grid.InvalidCell ? null : new Idea { Kind = Idea.Kinds.Explore, Id = offerId, Name = "探索", Cell = planned };
        }

        /// <summary>身上穿着哪种太空服，没穿是 None。</summary>
        internal Suit Worn => navigator.flags & AnySuit;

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
        internal void Tick(float idleFor, bool free, bool resting)
        {
            LookAtPlaces();
            if (rescue.Tick(trip == null ? Grid.InvalidCell : trip.Home)) wayHome = rescue.ReachableHome();
            if (!resting) GoHome(free);
            if (trip != null)
            {
                trip.LookAround();
                if (!trip.Homeward && !SafeTime() || trip.IsStuckAtHome) Stop();
                return;
            }
            if (idleFor < BoredAfter || Now < nextTry || !free || !CanGo()) return;
            nextTry = Now + TryAgain;
            if (Begin(FindSpot(Grid.PosToCell(dupe.gameObject)), true))
                EventHub.Publish("bored", "你在家闲得无聊，自己出门探索去了。");
        }

        /// <summary>被困住了，现在在哪。没被困是 null。</summary>
        internal string StrandedAt => rescue.Where;

        internal bool Stranded => rescue.Stranded;

        internal void CallForHelp(string words) => rescue.Speak(words);

        /// <summary>脱困以后走回家。已经有别的事做就不专门回去；路上危险就先等着。</summary>
        private void GoHome(bool free)
        {
            if (wayHome == Grid.InvalidCell || trip != null) return;
            int here = Grid.PosToCell(dupe.gameObject), home = wayHome;
            if (!free || !Grid.IsValidCell(here) || AiPlaces.IsNear(here, home, AlreadyHome))
            {
                wayHome = Grid.InvalidCell;
                return;
            }
            Suit suit = Worn;
            if (!navigator.CanReach(home) || !IsSafePath(here, navigator.CurrentNavType, home, ref suit, out _)) return;
            wayHome = Grid.InvalidCell;
            trip = new Trip(this, dupe, home);
        }

        /// <summary>走到以前去过的地方附近时更新记忆，不管是去干活还是探索。</summary>
        private void LookAtPlaces()
        {
            int here = Grid.PosToCell(dupe.gameObject);
            if (!Grid.IsValidCell(here)) return;
            string news = places.Look(here, Worn != Suit.None);
            if (news == null) return;
            if (trip != null) trip.Hear(news); // 回来再一起说
            else EventHub.Publish("revisited", news);
        }

        internal JArray DescribePlaces() => places.Describe();

        private bool CanGo()
        {
            int today = GameClock.Instance.GetCycle();
            if (today != cycle)
            {
                cycle = today;
                trips = 0;
            }
            return !Stranded && trips < DailyLimit && Now >= nextTime && SafeTime() && IsFreeFor(HoursToGo) && FeelsGood();
        }

        private bool SafeTime()
        {
            WorldContainer world = dupe.GetMyWorld();
            if (!AiIdeas.Enabled || world == null || world.IsModuleInterior || world.IsRedAlert() || world.IsYellowAlert()) return false;
            return IsFreeFor(1);
        }

        /// <summary>快到睡觉时间了，该往回走，不然会睡在外面。</summary>
        internal bool IsLate(int home) => !IsFreeFor(Math.Max(HoursToReturn, 1 + HoursToWalk(navigator.GetNavigationCost(home), Worn != Suit.None)));

        /// <summary>走这么远大约要几格日程。去不了时 cost 是 -1，按 0 算。</summary>
        private static int HoursToWalk(int cost, bool inSuit) =>
            Mathf.CeilToInt(Math.Max(cost, 0) / 10f * (inSuit ? SecondsPerStepInSuit : SecondsPerStep) / 25f);

        private bool IsFreeFor(int hours) => FreeHours() >= hours;

        /// <summary>从现在起连着多少格日程可以干活或娱乐。</summary>
        private int FreeHours()
        {
            Schedule schedule = dupe.GetComponent<Schedulable>().GetSchedule();
            if (schedule == null) return 0;
            var types = Db.Get().ScheduleBlockTypes;
            List<ScheduleBlock> blocks = schedule.GetBlocks();
            int now = schedule.GetCurrentBlockIdx();
            int free = Enumerable.Range(now, blocks.Count).Select(i => blocks[i % blocks.Count])
                .TakeWhile(b => b.IsAllowed(types.Work) || b.IsAllowed(types.Recreation)).Count();
            return free == blocks.Count ? int.MaxValue : free; // 整天都不睡
        }

        /// <summary>饿了、困了、受伤了就不出远门。还穿着太空服时先去还掉。</summary>
        private bool FeelsGood()
        {
            var amounts = Db.Get().Amounts;
            return Worn == Suit.None &&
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

            var spots = new List<(int cell, float wish, bool plain)>();
            bool suitReady = Worn != Suit.None;
            int me = dupe.GetComponent<KPrefabID>().InstanceID;
            Vector2I corner = world.WorldOffset, size = world.WorldSize;
            for (int y = corner.y; y < corner.y + size.y; y++)
            for (int x = corner.x; x < corner.x + size.x; x++)
            {
                int cell = Grid.XYToCell(x, y);
                int cost = navigator.GetNavigationCost(cell);
                if (cost < 0 || cost > MaxCost) continue;
                suitReady |= Grid.HasSuitMarker[cell] && Grid.HasSuit(cell, me);
                if (!Grid.IsVisible(cell) || !navigator.NavGrid.NavTable.IsValid(cell, NavType.Floor)) continue;
                if (IsNear(cell, here) || places.IsFresh(cell) || unreached.Any(v => IsNear(cell, v)) || !IsHealthy(cell, AnySuit)) continue;
                bool wild = !Grid.Foundation[Grid.CellBelow(cell)] && !AiIdeas.HasThing(cell);
                spots.Add((cell, 100f * Fog(cell) + (wild ? 15f : 0f) + UnityEngine.Random.Range(0f, 25f) + places.Curiosity(cell) - cost / 40f, IsHealthy(cell, Suit.None)));
            }

            MinionBrain brain = dupe.GetComponent<MinionBrain>();
            var failed = new List<int>();
            int free = FreeHours(), wayHome = Math.Max(navigator.GetNavigationCost(home), 0);
            foreach ((int cell, _, bool plain) in spots.OrderByDescending(s => s.wish))
            {
                if (free < 1 + HoursToWalk(2 * navigator.GetNavigationCost(cell) + wayHome, !plain)) continue; // 睡觉前回不来
                if (!plain && !suitReady || failed.Any(f => IsNear(cell, f))) continue; // 附近的刚看过，不行就换个方向
                SafeCellQuery.SafeFlags flags = SafeCellQuery.GetFlags(cell, brain);
                if ((flags & GoodSpot) != GoodSpot || !suitReady && (flags & SafeCellQuery.SafeFlags.IsBreathable) == 0) continue;
                if (IsSafeTrip(here, cell, home)) return cell;
                failed.Add(cell);
                if (failed.Count == MaxTries) break;
            }
            return Grid.InvalidCell;
        }

        private static bool IsNear(int a, int b) => AiPlaces.IsNear(a, b, FarEnough);

        /// <summary>站在这里，周围有多少是还没探明的，0 到 1。</summary>
        private static float Fog(int cell) => Around.Count(o =>
        {
            if (!Grid.IsCellOffsetValid(cell, o)) return false;
            int near = Grid.OffsetCell(cell, o);
            return Grid.WorldIdx[near] == Grid.WorldIdx[cell] && Grid.Visible[near] == 0;
        }) / (float)Around.Length;

        /// <summary>穿着这种太空服时，这一格能不能待。露天的地方可能有流星雨，穿什么都不去。</summary>
        private static bool IsHealthy(int cell, Suit suit, bool passing = false)
        {
            if (Grid.ExposedToSunlight[cell] > 0) return false;
            bool airtight = (suit & Airtight) != 0;
            float t = Grid.Temperature[cell];
            bool mild = AiIdeas.GoodTemperature(cell) || airtight && t > ColdestInSuit && t < HottestInSuit || passing && t > ColdestInPassing && t < HottestInPassing;
            return mild && Grid.Radiation[cell] < ((suit & Suit.HasLeadSuit) != 0 ? MaxRadiationInLead : MaxRadiation) &&
                   (suit != Suit.None || Grid.DiseaseCount[cell] < MaxGerms);
        }

        /// <summary>去得了，也回得来，路上都没有危险。</summary>
        private bool IsSafeTrip(int here, int spot, int home)
        {
            Suit suit = Worn;
            if (!IsSafePath(here, navigator.CurrentNavType, spot, ref suit, out int gate) || suit == Suit.None && !CanBreathe(spot)) return false;
            if (spot == home) return true;
            if (gate == Grid.InvalidCell) return IsSafePath(spot, NavType.Floor, home, ref suit, out _) && suit == Suit.None;
            // 路上要穿太空服：先看能不能回到检查站，再看脱掉以后能不能到家。她穿走一套，存放柜就会空出一个，现在还看不出来。
            return IsSafePath(spot, NavType.Floor, gate, ref suit, out _) && suit != Suit.None &&
                   IsSafePath(gate, NavType.Floor, home, Suit.None);
        }

        private bool IsSafePath(int from, NavType stance, int to, Suit suit) => from == to || IsSafePath(from, stance, to, ref suit, out _) && suit == Suit.None;

        /// <summary>suit 传入出发时穿的，传出到达时穿的。gate 是路上穿太空服的检查站，没有就是 InvalidCell。</summary>
        private bool IsSafePath(int from, NavType stance, int to, ref Suit suit, out int gate)
        {
            gate = Grid.InvalidCell;
            var path = new PathFinder.Path();
            var start = new PathFinder.PotentialPath(from, stance, navigator.flags & ~AnySuit | suit);
            PathFinder.Run(navigator.NavGrid, navigator.GetCurrentAbilities(), start, PathFinderQueries.cellQuery.Reset(to), ref path);
            if (!path.IsValid()) return false;
            int held = 0, inSuit = 0;
            List<int> gates = Enumerable.Range(0, path.nodes.Count).Where(i => Grid.HasSuitMarker[path.nodes[i].cell]).ToList();
            for (int i = 0; i < path.nodes.Count; i++)
            {
                int cell = path.nodes[i].cell;
                if (!IsHealthy(cell, suit, gates.Any(g => Math.Abs(g - i) <= Doorstep)) || path.nodes[i].navType == NavType.Hover) return false; // 不为了闲逛烧喷气服的燃料
                if ((suit & Airtight) == 0 && Grid.IsSubstantialLiquid(Grid.CellAbove(cell))) return false;
                if (Grid.PreventIdleTraversal[cell] && !IsCheckpoint(cell)) return false; // 玩家不让闲人走的地方
                held = suit != Suit.None || CanBreathe(cell) ? 0 : held + 1;
                if (held > LongestHeldBreath) return false;
                if (suit != Suit.None && ++inSuit > ((suit & Airtight) != 0 ? SuitSteps : MaskSteps)) return false;

                if (i == path.nodes.Count - 1 || !Grid.TryGetSuitMarkerFlags(cell, out Grid.SuitMarker.Flags marker, out Suit offered) ||
                    (marker & Grid.SuitMarker.Flags.Operational) == 0) continue;
                if (!SuitMarker.DoesTraversalDirectionRequireSuit(cell, path.nodes[i + 1].cell, marker)) suit = Suit.None;
                else if (suit == Suit.None)
                {
                    if (gate != Grid.InvalidCell) return false; // 要换两次太空服，太麻烦
                    gate = cell;
                    suit = offered & AnySuit;
                }
            }
            return true;
        }

        private static bool IsCheckpoint(int cell)
        {
            GameObject building = Grid.Objects[cell, (int)ObjectLayer.Building];
            return building != null && building.GetComponent<SuitMarker>() != null;
        }

        /// <summary>和原版一样，身边几格里有氧气就能呼吸，不只看脚下，地面上常常积着二氧化碳。</summary>
        private bool CanBreathe(int cell)
        {
            OxygenBreather breather = dupe.GetComponent<OxygenBreather>();
            return breather == null || GasBreatherFromWorldProvider.GetBestBreathableCellAroundSpecificCell(cell, GasBreatherFromWorldProvider.DEFAULT_BREATHABLE_OFFSETS, breather).IsBreathable;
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
        internal void Stop()
        {
            wayHome = Grid.InvalidCell;
            trip?.Cancel();
        }

        /// <summary>他不在了，连求救的通知也收走。</summary>
        internal void Close()
        {
            Stop();
            rescue.Close();
        }

        /// <summary>走不回出发的地方。家里别处还走得到就去那里，都走不到时过一会儿会求救。</summary>
        internal void LostWayBack() => wayHome = rescue.ReachableHome();

        internal void Arrived(int cell) => places.Arrive(cell, Worn != Suit.None);

        internal void Unreached(int cell)
        {
            unreached.Add(cell);
            if (unreached.Count > Remember) unreached.RemoveAt(0);
        }

        /// <summary>这一趟结束了。started 是真的动身了，没动身不算一次。report 是告诉大脑的话，没什么可说时是 null。</summary>
        internal void Ended(bool started, string report)
        {
            bool homeward = trip?.Homeward == true;
            trip = null;
            if (homeward) { } // 只是回家，不算出门
            else if (started) nextTime = Now + Pause;
            else trips = Math.Max(0, trips - 1);
            if (report != null) EventHub.Publish("explored", report);
        }
    }

    /// <summary>出门一趟：走到一处，左右看看，再去下一处，最后回到出发的地方。被别的事打断就到此为止。脱困后回家也用它，这时哪也不逛。</summary>
    internal sealed class Trip
    {
        private const int MaxStops = 3;
        private const float TimeLimit = 240f; // 逛了这么久就不再去新的地方（游戏秒）
        private const float StartLimit = 10f; // 这么久还没动身就算了（游戏秒）
        private const int MaxNames = 6;
        private const float EnoughOxygen = .55f; // 太空服的氧气只剩这么多就往回走，回去要用的和来时差不多
        private const int HurtBelow = 85;       // 血量低于这个百分比就往回走

        private readonly AiExplorer explorer;
        private readonly MinionIdentity dupe;
        private readonly bool bored;
        private readonly ExploreChore chore;
        private readonly float startedAt = GameClock.Instance.GetTime();
        private readonly byte[] knownBefore = (byte[])Grid.Visible.Clone(); // 出门前已经探明的地方
        private readonly HashSet<string> found = new HashSet<string>(), seen = new HashSet<string>(); // 第一次看到的，和早就知道的
        private readonly List<string> went = new List<string>(); // 去了哪几处
        private string news;
        private int stops;
        private bool started, newLand, cancelled, over, woreSuit, cutOff;

        internal int Home { get; }
        internal int Target { get; private set; }
        internal bool Homeward { get; }

        internal Trip(AiExplorer explorer, MinionIdentity dupe, int first, bool bored)
        {
            this.explorer = explorer;
            this.dupe = dupe;
            this.bored = bored;
            Home = Grid.PosToCell(dupe.gameObject);
            Target = first;
            chore = new ExploreChore(this, dupe);
        }

        /// <summary>直接回家。</summary>
        internal Trip(AiExplorer explorer, MinionIdentity dupe, int home)
        {
            this.explorer = explorer;
            this.dupe = dupe;
            Home = Target = home;
            Homeward = true;
            chore = new ExploreChore(this, dupe);
        }

        /// <summary>刚要出门就来了别的事，一直没动身。不留着，免得忙完了又突然跑出去。</summary>
        internal bool IsStuckAtHome => !started && GameClock.Instance.GetTime() - startedAt > StartLimit;

        internal void SetOut() => started = true;

        /// <summary>没能走到家。已经在旁边了就算到了，例如出发的那一格后来造了东西，返回 true。</summary>
        internal bool EndNearHome()
        {
            int here = Grid.PosToCell(dupe.gameObject);
            if (Grid.IsValidCell(here) && AiPlaces.IsNear(here, Home, AiExplorer.AlreadyHome)) return true;
            cutOff = true;
            if (!Homeward) explorer.LostWayBack();
            return false;
        }

        /// <summary>被困了、天晚了、氧气不多了，或者受伤了，别再往前走。</summary>
        internal bool MustTurnBack
        {
            get
            {
                if (explorer.Stranded || explorer.IsLate(Home) || (Perception.Percent(Db.Get().Amounts.HitPoints, dupe) ?? 100) < HurtBelow) return true;
                if (explorer.Worn == Suit.None) return false;
                Assignable suit = dupe.GetEquipment().GetAssignable(Db.Get().AssignableSlots.Suit);
                SuitTank tank = suit == null ? null : suit.GetComponent<SuitTank>();
                return tank != null && tank.PercentFull() < EnoughOxygen;
            }
        }

        internal void Arrive()
        {
            stops++;
            int here = Grid.PosToCell(dupe.gameObject);
            if (Grid.IsValidCell(here))
            {
                explorer.Arrived(here);
                string where = AiPlaces.Where(here);
                if (!went.Contains(where)) went.Add(where);
            }
            LookAround();
        }

        /// <summary>路上发现以前去过的地方变了。</summary>
        internal void Hear(string change) => news += change;

        /// <summary>还想去下一处就返回 true。走不到的先记下，不会一直试同一个地方。</summary>
        internal bool HasNext(bool arrived)
        {
            if (!arrived) explorer.Unreached(Target);
            if (!arrived || MustTurnBack || stops >= MaxStops || GameClock.Instance.GetTime() - startedAt > TimeLimit) return false;
            Target = explorer.FindSpot(Home);
            return Target != Grid.InvalidCell;
        }

        /// <summary>记下眼前的动物、野生植物、喷泉和新发现的金属矿。</summary>
        internal void LookAround()
        {
            if (over || dupe == null || !chore.InProgress()) return;
            int here = Grid.PosToCell(dupe.gameObject);
            if (!Grid.IsValidCell(here)) return;
            woreSuit |= explorer.Worn != Suit.None;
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
            string report = Homeward || cancelled || stops == 0 && !newLand ? null : Report(finished);
            explorer.Ended(started, news == null ? report : report + news);
        }

        private string Report(bool finished)
        {
            string text = cutOff ? "你出门探索了一趟，可是走不回出发的地方了。" : finished ? (bored ? "你闲着没事，出门探索了一趟，刚回来。" : "你出门探索了一趟，刚回来。") : "你出门探索，逛到一半有别的事，就不逛了。";
            if (went.Count > 0) text += "你去了" + string.Join("，还有", went) + "。";
            if (woreSuit) text += "路上穿了太空服，到了平时到不了的地方。";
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
            internal State start, walk, look, turn, next, lost, back, cutOff, done;
#pragma warning restore 649

            public override void InitializeStates(out BaseState default_state)
            {
                default_state = start;
                Target(One);
                root.Exit(smi => smi.Trip.End(smi.Finished));
                start.Enter(smi =>
                {
                    smi.Trip.SetOut();
                    smi.GoTo(smi.Trip.Homeward ? back : walk);
                });
                walk.MoveTo(smi => smi.Trip.Target, look, lost).Transition(back, smi => smi.Trip.MustTurnBack);
                look.Enter(smi => smi.Trip.Arrive()).PlayAnim("idle_default", KAnim.PlayMode.Loop).ScheduleGoTo(3f, turn);
                turn.Enter(smi => smi.GetComponent<Facing>().SwapFacing()).PlayAnim("idle_default", KAnim.PlayMode.Loop).ScheduleGoTo(3f, next);
                next.Enter(smi => smi.Next(true));
                lost.Enter(smi => smi.Next(false));
                back.MoveTo(smi => smi.Trip.Home, done, cutOff);
                cutOff.Enter(smi => smi.Finished = smi.Trip.EndNearHome()).ReturnSuccess();
                done.Enter(smi => smi.Finished = true).ReturnSuccess();
            }
        }
    }
}
