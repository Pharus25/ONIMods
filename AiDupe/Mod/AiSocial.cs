using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using UnityEngine;

namespace AiDupe
{
    /// <summary>和同伴一起做的动作。她的动作见 art/tools/pair.py，同伴用原版的动作。</summary>
    internal enum Together { Hug, HighFive, FistBump }

    /// <summary>
    /// 决定什么时候和同伴拥抱、击掌、碰拳：聊得开心就抱一下；两个人差不多同时干完活、又离得近，就击掌或碰拳。
    /// 只由她发起，不影响双方的数值。同一个同伴、同一件事有间隔，不会没完没了。
    /// </summary>
    internal sealed class AiSocial
    {
        private const float CycleLength = 600f;             // 一个周期（游戏秒）
        private const float Pause = 120f;                   // 刚做过一次，隔这么久才会再做
        private const float HugAgain = CycleLength, CheerAgain = CycleLength / 2f; // 和同一个同伴隔多久
        private const int GoodTalk = 4, Warmth = 2;         // 至少聊了几句，高兴的话比不高兴的多几句
        private const float SameTime = 10f;                 // 前后差不多同时干完活（游戏秒）
        private const int Near = 4;                         // 离得近：几格以内
        private const int CalmBelow = 60;                   // 双方的压力都低于这个百分比

        /// <summary>条件都合适时，真的去做的可能性。</summary>
        internal static float HugChance = .6f, CheerChance = .5f;

        private readonly MinionIdentity dupe;
        private readonly Dictionary<(int, bool), float> last = new Dictionary<(int, bool), float>(); // (同伴, 是不是拥抱) -> 上次的时间
        private readonly Dictionary<MinionIdentity, (Chore chore, float doneAt)> work = new Dictionary<MinionIdentity, (Chore, float)>();
        private float nextTime;
        private Conversation talk;
        private int warmth;
        private bool talkUsed;
        private Meeting meeting;

        internal AiSocial(MinionIdentity dupe) => this.dupe = dupe;

        private static float Now => GameClock.Instance.GetTime();

        // ---- 聊天 ----

        /// <summary>有人在聊天里说了一句。</summary>
        internal void Heard(Conversation conversation)
        {
            if (!conversation.minions.Contains(dupe)) return;
            if (!ReferenceEquals(conversation, talk)) { talk = conversation; warmth = 0; talkUsed = false; }
            warmth += Mood(conversation.lastTopic.mode);
            if (talkUsed || warmth < Warmth || conversation.numUtterances + 1 < GoodTalk) return; // 原版在这之后才加上这一句

            MinionIdentity mate = conversation.minions.Where(m => m != null && m != dupe).OrderBy(Distance).FirstOrDefault();
            if (!CanDo(Together.Hug, mate)) return;
            talkUsed = true;
            if (UnityEngine.Random.value < HugChance) Begin(Together.Hug, mate);
        }

        private static int Mood(Conversation.ModeType mode)
        {
            switch (mode)
            {
                case Conversation.ModeType.Agreement:
                case Conversation.ModeType.Satisfaction: return 2;
                case Conversation.ModeType.Disagreement:
                case Conversation.ModeType.Dissatisfaction:
                case Conversation.ModeType.Stressing: return -2;
                default: return 1;
            }
        }

        // ---- 干完活 ----

        /// <summary>每秒看一次谁刚干完活。</summary>
        internal void Tick()
        {
            if (dupe.GetMyWorld() == null) return;
            meeting?.Check(); // 有人一直没能停下手里的事，也要按时放弃
            foreach (MinionIdentity other in Components.LiveMinionIdentities.Items)
            {
                if (other == null) continue;
                Chore current = other.GetComponent<ChoreDriver>()?.GetCurrentChore();
                if (!work.TryGetValue(other, out var seen)) seen = (current, -SameTime);
                else if (!ReferenceEquals(seen.chore, current)) seen = (current, IsDoneWork(seen.chore) ? Now : seen.doneAt);
                work[other] = seen;
            }
            if (!work.TryGetValue(dupe, out var mine) || Now - mine.doneAt > SameTime || Now < nextTime) return;

            foreach (MinionIdentity other in Components.LiveMinionIdentities.Items)
            {
                if (other == null || other == dupe || !work.TryGetValue(other, out var theirs) || Now - theirs.doneAt > SameTime) continue;
                Together kind = UnityEngine.Random.value < .5f ? Together.HighFive : Together.FistBump;
                if (!CanDo(kind, other)) continue;
                work[dupe] = (mine.chore, -SameTime); // 这次干完活只考虑一次
                if (UnityEngine.Random.value < CheerChance) Begin(kind, other);
                return;
            }
        }

        /// <summary>真正的活才算：搬东西太频繁，吃饭、休息这些不是活。</summary>
        private static bool IsDoneWork(Chore chore) =>
            chore != null && chore.isComplete && !(chore is FetchChore) && !(chore is FetchAreaChore) &&
            (chore.masterPriority.priority_class == PriorityScreen.PriorityClass.basic || chore.masterPriority.priority_class == PriorityScreen.PriorityClass.high || chore.masterPriority.priority_class == PriorityScreen.PriorityClass.topPriority) &&
            chore.choreType != Db.Get().ChoreTypes.Relax;

        // ---- 能不能做 ----

        private float Distance(MinionIdentity other) => (other.transform.GetPosition() - dupe.transform.GetPosition()).sqrMagnitude;

        private bool CanDo(Together kind, MinionIdentity mate)
        {
            if (mate == null || meeting != null && !meeting.Over || Now < nextTime) return false;
            if (last.TryGetValue((mate.GetInstanceID(), kind == Together.Hug), out float before) && Now - before < (kind == Together.Hug ? HugAgain : CheerAgain)) return false;
            WorldContainer world = dupe.GetMyWorld();
            if (world == null || mate.GetMyWorld() != world || world.IsRedAlert() || world.IsYellowAlert()) return false;
            if (!IsFree(dupe) || !IsFree(mate)) return false;
            Grid.CellToXY(Grid.PosToCell(dupe), out int x, out int y);
            Grid.CellToXY(Grid.PosToCell(mate), out int mx, out int my);
            return y == my && Math.Abs(x - mx) <= Near && Meeting.Spot(dupe, mate) != Grid.InvalidCell;
        }

        /// <summary>站在地上、心情不坏，也没在做要紧的事。</summary>
        private static bool IsFree(MinionIdentity one)
        {
            KPrefabID tags = one.GetComponent<KPrefabID>();
            if (tags.HasAnyTags(Busy) || one.GetComponent<Navigator>().CurrentNavType != NavType.Floor) return false;
            Chore chore = one.GetComponent<ChoreDriver>().GetCurrentChore();
            if (chore != null && chore.masterPriority.priority_class >= PriorityScreen.PriorityClass.personalNeeds) return false;
            return (Perception.Percent(Db.Get().Amounts.Stress, one) ?? 0) < CalmBelow;
        }

        private static readonly Tag[] Busy =
        {
            GameTags.Dead, GameTags.Dying, GameTags.Incapacitated, GameTags.Asleep, GameTags.BionicBedTime, GameTags.HoldingBreath,
            GameTags.DoNotInterruptMe, GameTags.PreventChoreInterruption, GameTags.CommunalDining, GameTags.Partying
        };

        // ---- 开始 ----

        internal void Begin(Together kind, MinionIdentity mate)
        {
            nextTime = Now + Pause;
            last[(mate.GetInstanceID(), kind == Together.Hug)] = Now;
            meeting = new Meeting(kind, dupe, mate, Report);
            Log.Info($"{Perception.Plain(dupe.GetProperName())} 要和 {Perception.Plain(mate.GetProperName())} {Meeting.NameOf(kind)}");
        }

        /// <summary>做完了告诉她的大脑，她会记得这件事。</summary>
        private static void Report(Together kind, MinionIdentity mate)
        {
            string name = Perception.Plain(mate.GetProperName());
            EventHub.Publish("together", kind == Together.Hug ? $"你和{name}聊得很开心，你们抱了抱。"
                : $"你和{name}都干完了手里的活，开心地{(kind == Together.HighFive ? "击了个掌" : "碰了碰拳")}。");
        }

        internal void Stop() => meeting?.Break();

        [HarmonyPatch(typeof(ConversationManager), "DoTalking")]
        public static class ConversationManager_DoTalking
        {
            private static bool errorLogged;

            public static void Postfix(Conversation __0, bool __result)
            {
                if (!__result) return;
                try
                {
                    AiDupeController.Instance?.Social?.Heard(__0);
                }
                catch (Exception e)
                {
                    // 出错也不影响原版的聊天。
                    if (errorLogged) return;
                    errorLogged = true;
                    Log.Warn("留意聊天时出错：" + e);
                }
            }
        }
    }

    /// <summary>一次拥抱或击掌：同伴停下来等，她走到旁边，面对面站好后两个人同一刻开始。有一个人走不开，另一个也停下。</summary>
    internal sealed class Meeting
    {
        private const float WaitLimit = 15f; // 这么久还没站好就算了（游戏秒）
        private const float InFront = -.05f; // 她画在同伴前面，手才能环住同伴

        private static readonly HashedString[]
            Hers = { "working_pre", "working_loop", "working_pst" }, Theirs = { "hug_dupe_pre", "hug_dupe_loop", "hug_dupe_pst" },
            Left = { "react_l" }, Right = { "react_r" };

        private readonly Together kind;
        private readonly MinionIdentity her, mate;
        private readonly Action<Together, MinionIdentity> onDone;
        private readonly MeetChore herChore, mateChore;
        private readonly float startedAt;
        private bool acting;

        internal bool Over { get; private set; }

        internal Meeting(Together kind, MinionIdentity her, MinionIdentity mate, Action<Together, MinionIdentity> onDone)
        {
            this.kind = kind;
            this.her = her;
            this.mate = mate;
            this.onDone = onDone;
            startedAt = GameClock.Instance.GetTime();
            mateChore = new MeetChore(this, mate);
            herChore = new MeetChore(this, her);
        }

        internal static string NameOf(Together kind) => kind == Together.Hug ? "拥抱" : kind == Together.HighFive ? "击掌" : "碰拳";

        internal bool IsHer(MeetChore chore) => ReferenceEquals(chore, herChore);

        /// <summary>同伴左右两边，她能走到、离她最近的一格；没有就是 InvalidCell。</summary>
        internal static int Spot(MinionIdentity her, MinionIdentity mate)
        {
            int at = Grid.PosToCell(mate), best = Grid.InvalidCell, least = int.MaxValue;
            Navigator walker = her.GetComponent<Navigator>();
            if (!walker.NavGrid.NavTable.IsValid(at, NavType.Floor)) return Grid.InvalidCell;
            foreach (int cell in new[] { Grid.CellLeft(at), Grid.CellRight(at) })
            {
                if (!Grid.IsValidCell(cell) || Grid.WorldIdx[cell] != Grid.WorldIdx[at] || Grid.HasDoor[cell] || !walker.NavGrid.NavTable.IsValid(cell, NavType.Floor)) continue;
                int cost = cell == Grid.PosToCell(her) ? 0 : walker.GetNavigationCost(cell);
                if (cost >= 0 && cost < least) { least = cost; best = cell; }
            }
            return best;
        }

        internal int SpotNow() => Spot(her, mate);

        /// <summary>两个人都在等的时候调用：站好了就一起开始，没站好就让她走过去。</summary>
        internal void Check()
        {
            if (Over || acting) return;
            if (GameClock.Instance.GetTime() - startedAt > WaitLimit) { Break(); return; }
            if (!mateChore.IsWaiting || !herChore.IsWaiting) return;

            int at = Grid.PosToCell(mate), here = Grid.PosToCell(her);
            if (here != Grid.CellLeft(at) && here != Grid.CellRight(at))
            {
                if (SpotNow() == Grid.InvalidCell) Break();
                else herChore.Walk();
                return;
            }
            acting = true;
            bool onLeft = here == Grid.CellLeft(at);
            Place(her, here, onLeft, InFront);
            Place(mate, at, !onLeft, 0f);
            if (kind == Together.Hug) { herChore.Act("anim_react_hug_kanim", Hers); mateChore.Act("anim_react_pip_kanim", Theirs); return; }
            string file = kind == Together.HighFive ? "anim_react_highfive_kanim" : "anim_react_fistbump_kanim"; // _l 是左边的人，_r 是右边的
            herChore.Act(file, onLeft ? Left : Right);
            mateChore.Act(file, onLeft ? Right : Left);
        }

        private static void Place(MinionIdentity one, int cell, bool faceRight, float depth)
        {
            one.transform.SetPosition(Grid.CellToPosCBC(cell, Grid.SceneLayer.Move) + new Vector3(0f, 0f, depth));
            one.GetComponent<Facing>().SetFacing(!faceRight);
        }

        /// <summary>有人离开了。做完离开的，等另一个也做完。</summary>
        internal void Leave(MeetChore chore, bool finished)
        {
            if (IsHer(chore)) ResetDepth();
            if (Over) return;
            if (!finished) { Break(); return; }
            if (!IsHer(chore)) return;
            Over = true;
            onDone(kind, mate);
        }

        private void ResetDepth()
        {
            if (her == null) return;
            Vector3 p = her.transform.GetPosition();
            p.z = Grid.GetLayerZ(Grid.SceneLayer.Move);
            her.transform.SetPosition(p);
        }

        internal void Break()
        {
            if (Over) return;
            Over = true;
            herChore?.Cancel("meeting broken");
            mateChore?.Cancel("meeting broken");
        }
    }

    /// <summary>一个人的那一半。等待时一直看另一个人准备好没有。</summary>
    internal sealed class MeetChore : Chore<MeetChore.Instance>
    {
        internal MeetChore(Meeting meeting, MinionIdentity one)
            : base(Db.Get().ChoreTypes.EmoteHighPriority, one, one.GetComponent<ChoreProvider>(), false, null, null, null,
                PriorityScreen.PriorityClass.compulsory)
        {
            smi = new Instance(this, meeting, one.gameObject);
        }

        internal bool IsWaiting => smi.IsRunning() && smi.IsInsideState(smi.sm.wait);

        internal void Walk() => smi.GoTo(smi.sm.walk);

        internal void Act(string file, HashedString[] anims)
        {
            smi.File = Assets.GetAnim(file);
            smi.Anims = anims;
            smi.GoTo(smi.sm.act);
        }

        internal sealed class Instance : GameStateMachine<States, Instance, MeetChore, object>.GameInstance
        {
            internal readonly Meeting Meeting;
            internal KAnimFile File;
            internal HashedString[] Anims;
            internal bool Finished;

            internal Instance(MeetChore master, Meeting meeting, GameObject one) : base(master)
            {
                Meeting = meeting;
                sm.One.Set(one, smi, false);
            }
        }

        internal sealed class States : GameStateMachine<States, Instance, MeetChore>
        {
#pragma warning disable 649 // 由游戏自动创建
            internal TargetParameter One;
            internal State wait, walk, act, done;
#pragma warning restore 649

            public override void InitializeStates(out BaseState default_state)
            {
                default_state = wait;
                Target(One);
                root.ToggleTag(GameTags.SuppressConversation).Exit(smi =>
                {
                    // 做到一半被打断，先站好，不要僵在拥抱的姿势里。
                    if (!smi.Finished && smi.File != null) smi.GetComponent<KBatchedAnimController>().Play("idle_default", KAnim.PlayMode.Loop);
                    smi.Meeting.Leave(smi.master, smi.Finished);
                });
                wait.PlayAnim("idle_default", KAnim.PlayMode.Loop).Update((smi, dt) => smi.Meeting.Check(), UpdateRate.SIM_EVERY_TICK);
                walk.MoveTo(smi => smi.Meeting.SpotNow(), wait, wait);
                act.ToggleAnims(smi => smi.File).PlayAnims(smi => smi.Anims).ScheduleGoTo(10f, done).OnAnimQueueComplete(done);
                done.Enter(smi => smi.Finished = true).ReturnSuccess();
            }
        }
    }
}
