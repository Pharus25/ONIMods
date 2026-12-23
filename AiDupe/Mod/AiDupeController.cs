using System;
using System.Collections.Generic;
using System.IO;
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
        private ChoreConsumer consumer;
        private ChoreDriver driver;
        private Intent intent;
        private Chore lastChore;
        private string lastChoreLabel;
        private SpeechBubble bubble;
        private readonly VitalsWatcher vitals = new VitalsWatcher();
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
            if (dupe == null) RestoreSelection();
            else if (dupe.gameObject.HasTag(GameTags.Dead))
            {
                EventHub.Publish("died", "你死了。");
                Release();
            }
            else
            {
                CheckIntent();
                vitals.Check(dupe);
            }
        }

        // ---- 选择哪个小人 ----

        internal bool IsBoundTo(MinionIdentity identity) => dupe != null && dupe == identity;

        internal bool Owns(ChoreConsumer other) => dupe != null && ReferenceEquals(consumer, other);

        internal void Select(MinionIdentity identity)
        {
            Bind(identity);
            Selection.Save(ColonyId(), InstanceId(identity));
            EventHub.Publish("awake", "你在殖民地里睁开了眼睛。");
        }

        internal void Release()
        {
            Selection.Save(ColonyId(), null);
            dupe = null;
            consumer = null;
            driver = null;
            intent = null;
            bubble.Hide();
        }

        private void RestoreSelection()
        {
            int? saved = Selection.Load(ColonyId());
            if (saved == null) return;
            foreach (MinionIdentity identity in Components.LiveMinionIdentities.Items)
            {
                if (identity == null || InstanceId(identity) != saved) continue;
                Bind(identity);
                EventHub.Publish("awake", "你回到了殖民地的生活里。");
                return;
            }
        }

        private void Bind(MinionIdentity identity)
        {
            dupe = identity;
            consumer = identity.GetComponent<ChoreConsumer>();
            driver = identity.GetComponent<ChoreDriver>();
            intent = null;
            lastChore = driver.GetCurrentChore();
            lastChoreLabel = lastChore == null ? null : Perception.Label(lastChore, dupe);
            vitals.Reset();
            Log.Info(identity.GetProperName() + " 现在是 AI 小人");
        }

        private static string ColonyId() => SaveLoader.Instance.GameInfo.colonyGuid.ToString("N");

        private static int InstanceId(MinionIdentity identity) => identity.GetComponent<KPrefabID>().InstanceID;

        // ---- 大脑调用的动作 ----

        internal JObject Describe()
        {
            RequireDupe();
            JObject state = Perception.Describe(dupe, consumer, driver);
            state["key"] = ColonyId() + "-" + InstanceId(dupe);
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
                throw new BridgeException("no_dupe", "还没有选定 AI 小人。请在游戏里选中一个小人，点“设为 AI 小人”。");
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
            else if (ended != null && ended.choreType != Db.Get().ChoreTypes.Idle)
            {
                EventHub.Publish("free", "你刚刚停下手里的事：" + endedLabel);
            }
        }

        /// <summary>记住每个殖民地选中的小人。放在存档外，卸载模组不会影响存档。</summary>
        private static class Selection
        {
            private static readonly string FilePath = Path.Combine(BridgeServer.HomeDir, "selection.json");
            private static JObject cache;

            internal static int? Load(string colony) => Read().Value<int?>(colony);

            internal static void Save(string colony, int? instanceId)
            {
                JObject all = Read();
                if (instanceId == null) all.Remove(colony);
                else all[colony] = instanceId.Value;
                try
                {
                    Directory.CreateDirectory(BridgeServer.HomeDir);
                    File.WriteAllText(FilePath, all.ToString());
                }
                catch (Exception e) { Log.Warn("无法保存选中的小人：" + e.Message); }
            }

            private static JObject Read()
            {
                if (cache != null) return cache;
                try { cache = File.Exists(FilePath) ? JObject.Parse(File.ReadAllText(FilePath)) : new JObject(); }
                catch (Exception e)
                {
                    Log.Warn("无法读取选中的小人：" + e.Message);
                    cache = new JObject();
                }
                return cache;
            }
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
