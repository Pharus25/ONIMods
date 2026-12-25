using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace AiDupe
{
    /// <summary>AI 小人的身体：感知变化、执行大脑的打算。大脑不在时按原版逻辑生活。</summary>
    public sealed class AiDupeController : MonoBehaviour
    {
        private const float UnavailableLimit = 10f; // 想做的任务连续这么久做不了就放弃（游戏秒）
        private const float StartLimit = 120f;      // 一直没能开始就放弃（游戏秒）
        private const float BuildLimit = 30f;       // 造东西分几步，中间断得久一点也不算做不了（游戏秒）
        internal const int MaxInARow = 5;            // 自己找的活，一次最多接连做几处
        private const int MaxSpeechLength = 80;
        private const int MinRest = 30, MaxRest = 600; // 一次歇多久（游戏秒），600 是一个周期
        internal const string Thinking = "……";     // 听到玩家说话后先显示这个，说明他听见了
        internal const float ThinkingSeconds = 20f; // 最多显示这么久，他也可能不回答

        private sealed class Intent
        {
            internal Chore Chore; // 自己下的单刚标记时还没有任务，是 null
            internal Order Order; // 自己找的活才有
            internal int Times;   // 自己找的活，已经接连做完几处
            internal string Label;
            internal float SetAt;
            internal float UnavailableSince = -1f;
            internal bool Started;
            internal bool Switch; // 玩家叫他换的活：不管手上的事是不是更优先，换过去一次
        }

        internal static AiDupeController Instance { get; private set; }

        private MinionIdentity dupe;
        private string id;
        private AiCharacter character;
        private ChoreConsumer consumer;
        private ChoreDriver driver;
        private Intent intent;
        private float restUntil; // 歇到什么时候（游戏秒），0 是没在歇
        private Chore lastChore;
        private string lastChoreLabel;
        private SpeechBubble bubble;

        internal AiSocial Social { get; private set; }
        private AiIdeas ideas;

        private readonly VitalsWatcher vitals = new VitalsWatcher();
        private readonly IdleWatcher idle = new IdleWatcher();
        private float nextSlowTick;

        private void Awake()
        {
            Instance = this;
            bubble = gameObject.AddComponent<SpeechBubble>();
        }

        private void OnDestroy()
        {
            if (Instance == this) Instance = null;
        }

        private void Update()
        {
            MainThread.Drain();
            if (dupe != null) WatchChore();

            if (Time.unscaledTime < nextSlowTick) return;
            nextSlowTick = Time.unscaledTime + 1f;
            if (dupe == null) FindDupe();
            else if (dupe.gameObject.HasTag(GameTags.Dead))
            {
                EventHub.Publish("died", "你死了。");
                Release();
            }
            else
            {
                CheckIntent();
                CheckRest();
                vitals.Check(dupe);
                idle.Check(!Resting && intent == null && IsIdle(driver.GetCurrentChore()));
                Social.Tick();
            }
        }

        // ---- 接管哪个小人 ----

        internal bool HasDupe => dupe != null;

        internal bool IsDupe(MinionIdentity identity) => dupe != null && ReferenceEquals(dupe, identity);

        internal bool Owns(ChoreConsumer other) => dupe != null && ReferenceEquals(consumer, other);

        /// <summary>按存档里的标记找到 AI 小人。刚来的、读档的、从火箭里出来的都走这里。</summary>
        private void FindDupe()
        {
            AiMemory.Restore(); // 要在大脑醒来之前
            MinionIdentity identity = AiMark.FindLiving();
            if (identity == null) return;
            Bind(identity);

            bool newborn = id == AiMark.Newborn;
            AiMark.Newborn = null;
            if (newborn) Announce();
            EventHub.Publish("awake", newborn
                ? "你刚刚从打印舱里走出来，第一次睁开眼睛看这个殖民地。"
                : "你回到了殖民地的生活里。");
        }

        private void Bind(MinionIdentity identity)
        {
            dupe = identity;
            id = AiMark.IdOf(identity);
            character = AiCharacter.Load(id);
            consumer = identity.GetComponent<ChoreConsumer>();
            driver = identity.GetComponent<ChoreDriver>();
            ideas = new AiIdeas(identity, consumer);
            Order.RemoveLeftovers();
            intent = null;
            restUntil = 0f;
            lastChore = driver.GetCurrentChore();
            lastChoreLabel = lastChore == null ? null : Perception.Label(lastChore, dupe);
            vitals.Reset();
            idle.Reset();
            Social = new AiSocial(identity);
            Log.Info(identity.GetProperName() + " 是 AI 小人");
        }

        private void Release()
        {
            DropIntent();
            dupe = null;
            consumer = null;
            driver = null;
            ideas = null;
            Social?.Stop();
            Social = null;
            bubble.Hide();
        }

        /// <summary>告诉玩家谁是 AI 小人，点通知可以找到他。</summary>
        private void Announce()
        {
            string about = character?.About ?? "";
            dupe.gameObject.AddOrGet<Notifier>().Add(new Notification(
                "AI 小人来了：" + Perception.Plain(dupe.GetProperName()), NotificationType.Good,
                (_, __) => about, expires: false, click_focus: dupe.transform, clear_on_click: true));
        }

        // ---- 玩家跟他说话 ----

        /// <summary>把玩家的话告诉大脑，让他马上醒来。没法听见时返回原因，听见了返回 null。</summary>
        internal string Hear(string text)
        {
            if (dupe == null) return "殖民地里现在没有 AI 小人。";
            if (!EventHub.HasListener) return "现在听不见，请先打开 DeepSeek Harness。";
            EventHub.Publish("player", "打印舱里传来一个声音，对你说：“" + Perception.Plain(text).Trim() + "”", urgent: true);
            bubble.Show(Thinking, dupe.transform, ThinkingSeconds);
            return null;
        }

        // ---- 大脑调用的动作 ----

        /// <summary>canSwitch 是玩家在跟他说话，这时也列出要放下手上的事才能做的任务。</summary>
        internal JObject Describe(bool canSwitch)
        {
            RequireDupe();
            JObject state = Perception.Describe(dupe, character, consumer, driver, ideas, canSwitch);
            state["key"] = id;
            state["intent"] = Resting ? "歇一会儿" : intent?.Label;
            return state;
        }

        internal JObject Choose(int choreId, bool canSwitch)
        {
            RequireDupe();
            Idea idea = ideas.Find(choreId);
            if (idea != null) return ChooseOwn(idea, canSwitch);
            foreach (Chore.Precondition.Context context in canSwitch ? Perception.AvailableToSwitch(consumer) : Perception.Available(consumer))
            {
                if (context.chore.id != choreId) continue;
                restUntil = 0f; // 决定干活，就不歇了
                if (intent?.Order != null && ReferenceEquals(context.chore, intent.Chore))
                {
                    intent.Switch |= canSwitch; // 选的就是自己刚下的单，不用重来
                    return new JObject { ["chosen"] = intent.Label };
                }
                DropIntent();
                intent = new Intent
                {
                    Chore = context.chore,
                    Label = Perception.Label(context.chore, dupe),
                    SetAt = GameClock.Instance.GetTime(),
                    Switch = canSwitch
                };
                return new JObject { ["chosen"] = intent.Label };
            }
            throw Unavailable();
        }

        /// <summary>做自己找的活：先替他标记好，之后和别的活一样去做。</summary>
        private JObject ChooseOwn(Idea idea, bool canSwitch)
        {
            if (!ideas.StillGood(idea)) throw Unavailable();
            DropIntent();
            restUntil = 0f;
            Order order = Order.Place(idea, consumer, ideas.MaterialsFor(idea)) ?? throw Unavailable();
            ideas.CountPlaced(idea);
            intent = new Intent { Order = order, Label = idea.Label, SetAt = GameClock.Instance.GetTime(), Switch = canSwitch };
            return new JObject { ["chosen"] = intent.Label };
        }

        private static BridgeException Unavailable() =>
            new BridgeException("task_unavailable", "这件事现在做不了了，可能已经完成、被别人接手或够不着。请重新看看周围再选。");

        /// <summary>不做原来打算的事了。自己下的单一起收走，不留给别人。</summary>
        private void DropIntent()
        {
            Order order = intent?.Order;
            intent = null;
            order?.Withdraw();
        }

        /// <summary>玩家关掉了“自己找活”，正在做的也停下。</summary>
        internal void StopOwnWork()
        {
            if (intent?.Order != null) DropIntent();
        }

        /// <summary>放下手里的活歇一会儿。seconds 是游戏秒，0 是不歇了。</summary>
        internal JObject Rest(int seconds)
        {
            RequireDupe();
            if (seconds <= 0)
            {
                restUntil = 0f;
                return new JObject { ["seconds"] = 0 };
            }
            seconds = Mathf.Clamp(seconds, MinRest, MaxRest);
            DropIntent();
            restUntil = GameClock.Instance.GetTime() + seconds;
            PutDownWork();
            return new JObject { ["seconds"] = seconds };
        }

        internal JObject Say(string text)
        {
            RequireDupe();
            text = Perception.Plain(text).Trim();
            if (text.Length == 0) throw new BridgeException("bad_request", "没有要说的内容。");
            if (text.Length > MaxSpeechLength) text = text.Substring(0, MaxSpeechLength) + "…";
            bubble.Show(text, dupe.transform);
            ChatBox.Show(text);
            return new JObject { ["said"] = text };
        }

        private void RequireDupe()
        {
            if (dupe == null)
                throw new BridgeException("no_dupe", "殖民地里现在没有 AI 小人。可以在游戏里选中打印舱，点“呼叫 AI 小人”。");
        }

        // ---- 把打算变成行动 ----

        internal void ApplyIntent(ref Chore.Precondition.Context chosen, ref bool found)
        {
            if (Resting)
            {
                StayAtRest(ref chosen, ref found);
                return;
            }
            if (intent?.Order != null) CheckIntent(); // 做完一处时，在挑下一件事之前就接上
            if (intent == null || intent.Chore?.isComplete == true) return;

            // 求生、紧急和强制任务永远优先，由原版处理。
            if (found && IsVital(chosen.masterPriority.priority_class)) return;

            Chore current = driver.GetCurrentChore();
            if (IsDoingIntent(current))
            {
                found = false; // 正在做想做的事，不被普通任务打断
                intent.UnavailableSince = -1f;
                return;
            }
            if (current != null && IsVital(current.masterPriority.priority_class)) return;

            if (intent.Order != null)
            {
                ApplyOwn(current, ref chosen, ref found);
                return;
            }

            foreach (Chore.Precondition.Context context in intent.Switch ? Perception.AvailableToSwitch(consumer) : Perception.Available(consumer))
            {
                if (!ReferenceEquals(context.chore, intent.Chore)) continue;
                chosen = context;
                found = true;
                intent.Switch = false; // 只换一次，不然搬东西这类会反复重新开始
                intent.UnavailableSince = -1f;
                return;
            }
            if (intent.UnavailableSince < 0f) intent.UnavailableSince = GameClock.Instance.GetTime();
        }

        /// <summary>自己找的活：手上的事做完就去做，玩家叫他换时马上去。</summary>
        private void ApplyOwn(Chore current, ref Chore.Precondition.Context chosen, ref bool found)
        {
            float now = GameClock.Instance.GetTime();
            bool free = current == null || IsIdle(current);
            if (!intent.Order.TryContext(out Chore.Precondition.Context context, out bool waiting))
            {
                if (free && intent.Order.IsFresh) found = false; // 标记马上就好，先不去做别的
                if (waiting || intent.Order.IsBuild && !ideas.WorkTime)
                {
                    intent.UnavailableSince = -1f; // 别人在运料，或者睡一觉起来接着造，都不算做不了
                    intent.SetAt = now;
                }
                else if (intent.UnavailableSince < 0f) intent.UnavailableSince = now;
                return;
            }
            intent.UnavailableSince = -1f;
            if (!free && !intent.Switch) return;
            intent.Switch = false;
            intent.Chore = intent.Order.Chore;
            chosen = context;
            found = true;
        }

        /// <summary>搬东西时，游戏会把几件搬运合成另一个任务来做。</summary>
        private bool IsDoingIntent(Chore current) =>
            current != null && ReferenceEquals(current, intent.Chore) ||
            current is FetchAreaChore && intent.Chore is FetchChore fetch && fetch.fetcher == dupe.gameObject;

        private static bool IsVital(PriorityScreen.PriorityClass priority) =>
            priority >= PriorityScreen.PriorityClass.personalNeeds;

        // ---- 休息 ----

        private bool Resting => restUntil > 0f;

        /// <summary>歇着时也可以做的事：求生和吃饭睡觉这些、闲着时的走动、娱乐。红色警报时一切照原版。</summary>
        private bool FitsRest(Chore chore, PriorityScreen.PriorityClass priority) =>
            IsVital(priority) || IsIdle(chore) || chore.choreType == Db.Get().ChoreTypes.Relax || dupe.GetMyWorld()?.IsRedAlert() == true;

        /// <summary>原版挑了活就换成待着。</summary>
        private void StayAtRest(ref Chore.Precondition.Context chosen, ref bool found)
        {
            if (!found || FitsRest(chosen.chore, chosen.masterPriority.priority_class)) return;
            found = false;
            if (driver.GetCurrentChore() != null) return;
            foreach (Chore.Precondition.Context context in Perception.Available(consumer))
            {
                if (context.chore.choreType != Db.Get().ChoreTypes.Idle) continue;
                chosen = context;
                found = true;
                return;
            }
        }

        private void PutDownWork()
        {
            Chore current = driver.GetCurrentChore();
            if (current == null || FitsRest(current, current.masterPriority.priority_class)) return;
            if (dupe.GetComponent<KPrefabID>().HasTag(GameTags.PreventChoreInterruption)) return; // 原版也不打断，下一秒再试
            driver.StopChore();
        }

        private void CheckRest()
        {
            if (!Resting) return;
            if (GameClock.Instance.GetTime() < restUntil)
            {
                PutDownWork();
                return;
            }
            restUntil = 0f;
            EventHub.Publish("rested", "你歇够了，可以接着干活了。");
        }

        private void CheckIntent()
        {
            if (intent == null) return;
            float now = GameClock.Instance.GetTime();
            if (intent.Order != null && CheckOwn()) return;
            if (intent.Chore?.isComplete == true)
                EndIntent("task_done", intent.Started ? "你做完了：" : "还没等你动手，这件事就已经完成了：");
            else if (IsDoingIntent(driver.GetCurrentChore()))
                intent.Started = true;
            else if (intent.UnavailableSince >= 0f && now - intent.UnavailableSince > PatienceFor(intent))
                EndIntent("task_failed", "你没法继续做这件事了：");
            else if (!intent.Started && now - intent.SetAt > StartLimit)
                EndIntent("task_failed", "你一直没能开始做这件事：");
        }

        /// <summary>自己找的活有没有结果。返回 true 就不用再往下看。</summary>
        private static float PatienceFor(Intent intent) => intent.Order?.IsBuild == true ? BuildLimit : UnavailableLimit;

        private bool CheckOwn()
        {
            switch (intent.Order.Check(IsDoingIntent(driver.GetCurrentChore()), intent.Started))
            {
                case Order.States.Done:
                    if (!KeepGoing()) EndIntent("task_done", intent.Started ? "你做完了：" : "还没等你动手，这件事就已经完成了：");
                    return true;
                case Order.States.Cancelled:
                    ideas.Refuse(intent.Order.Idea);
                    EndIntent("task_cancelled", "你打算做的事被取消了，大概是有人不想让你做：");
                    return true;
            }
            intent.Chore = intent.Order.Chore;
            if (intent.UnavailableSince < 0f || GameClock.Instance.GetTime() - intent.UnavailableSince <= PatienceFor(intent)) return false;
            ideas.Refuse(intent.Order.Idea); // 看着能做其实做不了，今天别再试
            if (intent.Times == 0) return false;
            EndIntent("task_done", "你做完了：");
            return true;
        }

        /// <summary>一格矿、一株植物很快就做完了，附近还有同样的就接着做，不用每次都重新想。</summary>
        private bool KeepGoing()
        {
            if (!intent.Started || ++intent.Times >= MaxInARow) return false;
            Idea next = ideas.Next(intent.Order.Idea);
            if (next == null) return false;
            intent.Order.Withdraw();
            Order order = Order.Place(next, consumer, ideas.MaterialsFor(next));
            if (order == null) return false;
            intent.Order = order;
            intent.Chore = null;
            intent.UnavailableSince = -1f;
            return true;
        }

        private void EndIntent(string type, string text)
        {
            string label = intent.Label;
            DropIntent();
            EventHub.Publish(type, text + label);
        }

        /// <summary>没有事做。换任务的间隙，和闲着时时不时挪到安全的地方也算，不然每挪一次都会重新计时、多思考一次。</summary>
        private static bool IsIdle(Chore chore) =>
            chore == null || chore.choreType == Db.Get().ChoreTypes.Idle || chore.choreType == Db.Get().ChoreTypes.MoveToSafety;

        private void WatchChore()
        {
            Chore current = driver.GetCurrentChore();
            if (ReferenceEquals(current, lastChore)) return;

            Chore ended = lastChore;
            string endedLabel = lastChoreLabel;
            lastChore = current;
            lastChoreLabel = current == null ? null : Perception.Label(current, dupe);

            if (intent != null)
            {
                if (IsDoingIntent(current)) intent.Started = true;
                CheckIntent();
            }
            else if (!Resting && !IsIdle(ended) && !(ended is MeetChore))
            {
                EventHub.Publish("free", "你刚刚停下手里的事：" + endedLabel);
            }
        }
    }

    /// <summary>一直闲着时，每隔一段时间提醒一次。次数有限，免得白白用掉每天的思考次数。</summary>
    internal sealed class IdleWatcher
    {
        private const float Interval = 300f; // 半个周期（游戏秒）
        private const int Limit = 3;         // 每次闲下来最多提醒几次，做过别的事后重新算

        private float since = -1f;
        private int reminded;

        internal void Reset()
        {
            since = -1f;
            reminded = 0;
        }

        internal void Check(bool isIdle)
        {
            if (!isIdle)
            {
                Reset();
                return;
            }
            float now = GameClock.Instance.GetTime();
            if (since < 0f) since = now;
            if (reminded >= Limit || now - since < Interval) return;
            since = now;
            reminded++;
            EventHub.Publish("idle", "你已经闲了好一会儿，没人给你派活。看看身边有没有自己想做的事；也可以自言自语、想想自己的目标，或者就这么发呆。");
        }
    }

    /// <summary>只在身体状况跨过界线时提醒一次，恢复后才会再次提醒。</summary>
    internal sealed class VitalsWatcher
    {
        private readonly HashSet<string> active = new HashSet<string>();
        private int cycle = -1;

        internal void Reset()
        {
            active.Clear();
            cycle = GameClock.Instance.GetCycle();
        }

        internal void Check(MinionIdentity dupe)
        {
            var amounts = Db.Get().Amounts;
            Low("breath", Perception.Percent(amounts.Breath, dupe), 45, 75, "你喘不过气来了！", true);
            Low("health", Perception.Percent(amounts.HitPoints, dupe), 60, 80, "你受伤了，身体很痛。", true);
            Low("calories", Perception.Percent(amounts.Calories, dupe), 25, 50, "你饿得厉害。", false);
            Low("calm", 100 - Perception.Percent(amounts.Stress, dupe), 40, 60, "你压力很大，快撑不住了。", false);

            int today = GameClock.Instance.GetCycle();
            if (today == cycle) return;
            cycle = today;
            EventHub.Publish("new_cycle", "新的一天开始了，今天是第 " + (today + 1) + " 天。");
        }

        private void Low(string key, int? value, int enter, int leave, string text, bool urgent)
        {
            if (value == null) return;
            if (value < enter && active.Add(key)) EventHub.Publish(key, text, urgent);
            else if (value > leave) active.Remove(key);
        }
    }
}
