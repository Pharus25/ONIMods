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
        private const int MaxSpeechLength = 80;

        private sealed class Intent
        {
            internal Chore Chore;
            internal string Label;
            internal float SetAt;
            internal float UnavailableSince = -1f;
            internal bool Started;
        }

        internal static AiDupeController Instance { get; private set; }

        private MinionIdentity dupe;
        private string id;
        private AiCharacter character;
        private ChoreConsumer consumer;
        private ChoreDriver driver;
        private Intent intent;
        private Chore lastChore;
        private string lastChoreLabel;
        private SpeechBubble bubble;

        internal AiSocial Social { get; private set; }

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
                vitals.Check(dupe);
                idle.Check(intent == null && IsIdle(driver.GetCurrentChore()));
                Social.Tick();
            }
        }

        // ---- 接管哪个小人 ----

        internal bool Owns(ChoreConsumer other) => dupe != null && ReferenceEquals(consumer, other);

        /// <summary>按存档里的标记找到 AI 小人。刚来的、读档的、从火箭里出来的都走这里。</summary>
        private void FindDupe()
        {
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
            intent = null;
            lastChore = driver.GetCurrentChore();
            lastChoreLabel = lastChore == null ? null : Perception.Label(lastChore, dupe);
            vitals.Reset();
            idle.Reset();
            Social = new AiSocial(identity);
            Log.Info(identity.GetProperName() + " 是 AI 小人");
        }

        private void Release()
        {
            dupe = null;
            consumer = null;
            driver = null;
            intent = null;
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

        // ---- 大脑调用的动作 ----

        internal JObject Describe()
        {
            RequireDupe();
            JObject state = Perception.Describe(dupe, character, consumer, driver);
            state["key"] = id;
            state["intent"] = intent?.Label;
            return state;
        }

        internal JObject Choose(int choreId)
        {
            RequireDupe();
            foreach (Chore.Precondition.Context context in Perception.Available(consumer))
            {
                if (context.chore.id != choreId) continue;
                intent = new Intent
                {
                    Chore = context.chore,
                    Label = Perception.Label(context.chore, dupe),
                    SetAt = GameClock.Instance.GetTime()
                };
                return new JObject { ["chosen"] = intent.Label };
            }
            throw new BridgeException("task_unavailable", "这件事现在做不了了，可能已经完成、被别人接手或够不着。请重新看看周围再选。");
        }

        internal JObject Say(string text)
        {
            RequireDupe();
            text = Perception.Plain(text).Trim();
            if (text.Length == 0) throw new BridgeException("bad_request", "没有要说的内容。");
            if (text.Length > MaxSpeechLength) text = text.Substring(0, MaxSpeechLength) + "…";
            bubble.Show(text, dupe.transform);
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
            if (intent == null || intent.Chore.isComplete) return;

            // 求生、紧急和强制任务永远优先，由原版处理。
            if (found && IsVital(chosen.masterPriority.priority_class)) return;

            Chore current = driver.GetCurrentChore();
            if (ReferenceEquals(current, intent.Chore))
            {
                found = false; // 正在做想做的事，不被普通任务打断
                intent.UnavailableSince = -1f;
                return;
            }
            if (current != null && IsVital(current.masterPriority.priority_class)) return;

            foreach (Chore.Precondition.Context context in Perception.Available(consumer))
            {
                if (!ReferenceEquals(context.chore, intent.Chore)) continue;
                chosen = context;
                found = true;
                intent.UnavailableSince = -1f;
                return;
            }
            if (intent.UnavailableSince < 0f) intent.UnavailableSince = GameClock.Instance.GetTime();
        }

        private static bool IsVital(PriorityScreen.PriorityClass priority) =>
            priority >= PriorityScreen.PriorityClass.personalNeeds;

        private void CheckIntent()
        {
            if (intent == null) return;
            float now = GameClock.Instance.GetTime();
            if (intent.Chore.isComplete)
                EndIntent("task_done", intent.Started ? "你做完了：" : "还没等你动手，这件事就已经完成了：");
            else if (ReferenceEquals(driver.GetCurrentChore(), intent.Chore))
                intent.Started = true;
            else if (intent.UnavailableSince >= 0f && now - intent.UnavailableSince > UnavailableLimit)
                EndIntent("task_failed", "你没法继续做这件事了：");
            else if (!intent.Started && now - intent.SetAt > StartLimit)
                EndIntent("task_failed", "你一直没能开始做这件事：");
        }

        private void EndIntent(string type, string text)
        {
            string label = intent.Label;
            intent = null;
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
                if (ReferenceEquals(current, intent.Chore)) intent.Started = true;
                CheckIntent();
            }
            else if (!IsIdle(ended) && !(ended is MeetChore))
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
            EventHub.Publish("idle", "你已经闲了好一会儿，没有什么事要做。可以自言自语、想想自己的目标，也可以就这么发呆。");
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
