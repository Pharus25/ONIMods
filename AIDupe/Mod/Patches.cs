using System;
using HarmonyLib;
using UnityEngine;
using UnityEngine.UI;

namespace AIDupe
{
    public static class Patches
    {
        /// <summary>每次载入殖民地时创建控制器，它随场景一起销毁。</summary>
        [HarmonyPatch(typeof(Game), "OnSpawn")]
        public static class Game_OnSpawn
        {
            public static void Postfix()
            {
                new GameObject("AIDupeController").AddComponent<AIDupeController>();
            }
        }

        /// <summary>选中物体时的菜单只认它自己列表里的图标，别的要自己换上。</summary>
        private static void SetIcon(KIconButtonMenu.ButtonInfo info, string icon)
        {
            Image image = info.buttonGo.GetComponent<KButton>()?.fgImage;
            Sprite sprite = Assets.GetSprite(icon);
            if (image == null || sprite == null) return;
            image.sprite = sprite;
            image.gameObject.SetActive(true);
        }

        // ---- 来到殖民地 ----

        /// <summary>新殖民地：在玩家选好的小人后面加上 AI 小人，由原版一起生成。</summary>
        [HarmonyPatch(typeof(NewBaseScreen), "SpawnMinions")]
        public static class NewBaseScreen_SpawnMinions
        {
            public static void Prefix(ref ITelepadDeliverable[] ___m_minionStartingStats)
            {
                try
                {
                    ___m_minionStartingStats = ___m_minionStartingStats.Append(AIDupeStats.Create(___m_minionStartingStats));
                }
                catch (Exception e)
                {
                    // 不能影响开局，之后还可以从打印舱呼叫。
                    Log.Warn("无法在开局加入 AI 小人：" + e);
                }
            }
        }

        /// <summary>小人的身体刚做好时打上标记，之后读档就靠它认人。</summary>
        [HarmonyPatch(typeof(MinionStartingStats), nameof(MinionStartingStats.Apply))]
        public static class MinionStartingStats_Apply
        {
            public static void Postfix(MinionStartingStats __instance, GameObject go)
            {
                if (__instance is AIDupeStats stats) AiMark.Create(go, stats.Character);
            }
        }

        /// <summary>打印舱的菜单：没有活着的 AI 小人时可以呼叫，有的话可以决定让不让他自己找活。</summary>
        [HarmonyPatch(typeof(Telepad), "OnSpawn")]
        public static class Telepad_OnSpawn
        {
            public static void Postfix(Telepad __instance)
            {
                __instance.Subscribe((int)GameHashes.RefreshUserMenu, _ => AddButton(__instance));
            }

            private static void AddButton(Telepad telepad)
            {
                if (telepad == null) return;
                if (AiMark.AnyLiving())
                {
                    AddIdeasButton(telepad);
                    return;
                }
                if (GameFlowManager.Instance != null && GameFlowManager.Instance.IsGameOver()) return;
                Game.Instance.userMenu.AddButton(telepad.gameObject, new KIconButtonMenu.ButtonInfo(
                    "action_follow_cam",
                    "呼叫 AI 小人",
                    () => Call(telepad),
                    tooltipText: "让一个由 DeepSeek 当大脑的小人来到殖民地，不占用打印次数。\n没有运行 dsh 时，他会像普通小人一样生活。"));
            }

            private static void AddIdeasButton(Telepad telepad)
            {
                bool on = AiIdeas.Enabled;
                Game.Instance.userMenu.AddButton(telepad.gameObject, new KIconButtonMenu.ButtonInfo(
                    "",
                    on ? "不让他自己找活" : "让他自己找活",
                    () =>
                    {
                        AiIdeas.Enabled = !on;
                        if (on && AIDupeController.Instance != null) AIDupeController.Instance.StopOwnWork();
                        Game.Instance.userMenu.Refresh(telepad.gameObject);
                    },
                    on_create: info => SetIcon(info, "icon_errand_dig"),
                    tooltipText: on
                        ? "AI 小人现在会自己在身边找活干：挖矿、收野生作物、收拾地上的东西。想造床、餐桌、梯子、灯和装饰时，会先问你。闲得无聊时会出门探索。\n点一下，他就只做你安排的活，也不出门。"
                        : "AI 小人现在只做你安排的活。\n点一下，他会自己在身边找活干：挖矿、收野生作物、收拾地上的东西。想造床、餐桌、梯子、灯和装饰时，会先问你。闲得无聊时会出门探索。"));
            }

            private static void Call(Telepad telepad)
            {
                if (AiMark.AnyLiving()) return; // 他刚出来、菜单还没刷新时又点了一次
                try
                {
                    AIDupeStats stats = AIDupeStats.Create();
                    Immigration_EndImmigration.Skip = true;
                    telepad.OnAcceptDelivery(stats);
                }
                catch (Exception e) { Log.Warn("呼叫 AI 小人时出错：" + e); }
                finally { Immigration_EndImmigration.Skip = false; }
            }
        }

        /// <summary>选中 AI 小人时，菜单里有跟他说话的按钮。</summary>
        [HarmonyPatch(typeof(MinionIdentity), "OnSpawn")]
        public static class MinionIdentity_OnSpawn
        {
            public static void Postfix(MinionIdentity __instance)
            {
                __instance.Subscribe((int)GameHashes.RefreshUserMenu, _ => AddButton(__instance));
            }

            private static void AddButton(MinionIdentity identity)
            {
                if (AIDupeController.Instance == null || !AIDupeController.Instance.IsDupe(identity)) return;
                Game.Instance.userMenu.AddButton(identity.gameObject, new KIconButtonMenu.ButtonInfo(
                    "",
                    "说话",
                    () => ChatBox.Open(Perception.Plain(identity.GetProperName())),
                    on_create: info => SetIcon(info, "crew_state_chatty"),
                    tooltipText: "打字跟他说话，也可以请他去做事。他会用头顶的气泡回答。\n需要打开 DeepSeek Harness。"));
                string asking = AIDupeController.Instance.Asking;
                if (asking == null) return;
                AddAnswer(identity, AIDupeController.Yes + asking, "icon_errand_toggle", true, "放下蓝图，他自己运料、动手造。\n淡黄色的虚影就是他想造的位置。");
                AddAnswer(identity, AIDupeController.No, "action_cancel", false, "他想" + asking + "。\n点一下，他今天不会再提。");
            }

            private static void AddAnswer(MinionIdentity identity, string text, string icon, bool yes, string tooltip)
            {
                Game.Instance.userMenu.AddButton(identity.gameObject, new KIconButtonMenu.ButtonInfo(
                    "", text, () => AIDupeController.Instance?.Answer(yes), on_create: info => SetIcon(info, icon), tooltipText: tooltip));
            }
        }

        /// <summary>原版接收小人时会结束这一轮打印，呼叫 AI 小人时跳过这一步。</summary>
        [HarmonyPatch(typeof(Immigration), nameof(Immigration.EndImmigration))]
        public static class Immigration_EndImmigration
        {
            internal static bool Skip;

            public static bool Prefix() => !Skip;
        }

        /// <summary>简介页原本按编号显示原版角色的介绍，换成他自己的。</summary>
        [HarmonyPatch(typeof(MinionPersonalityPanel), "RefreshBioPanel")]
        public static class MinionPersonalityPanel_RefreshBioPanel
        {
            public static void Postfix(CollapsibleDetailContentPanel targetPanel, GameObject targetEntity)
            {
                string id = AiMark.IdOf(targetEntity.transform);
                AiCharacter character = id == null ? null : AiCharacter.Load(id);
                if (character != null) targetPanel.SetLabel("personality", character.About, "由 DeepSeek 当大脑的 AI 小人");
            }
        }

        // ---- 原版火箭会把乘员换成另一个物体存起来，标记要跟着走 ----

        [HarmonyPatch(typeof(MinionStorage), "CreateSerializedMinion")]
        public static class MinionStorage_CreateSerializedMinion
        {
            public static void Prefix(GameObject src_minion, out string __state) => __state = AiMark.IdOf(src_minion.transform);

            public static void Postfix(KPrefabID __result, string __state)
            {
                if (__state != null) AiMark.Put(__result.gameObject, __state);
            }
        }

        [HarmonyPatch(typeof(MinionStorage), nameof(MinionStorage.DeserializeMinion), typeof(GameObject), typeof(Vector3))]
        public static class MinionStorage_DeserializeMinion
        {
            public static void Prefix(GameObject sourceMinion, out string __state) => __state = AiMark.IdOf(sourceMinion.transform);

            public static void Postfix(GameObject __result, string __state)
            {
                if (__state != null) AiMark.Put(__result, __state);
            }
        }

        // ---- 记忆跟着存档走 ----

        /// <summary>手动存档和自动存档都走这里。</summary>
        [HarmonyPatch(typeof(SaveLoader), nameof(SaveLoader.Save), typeof(string), typeof(bool), typeof(bool))]
        public static class SaveLoader_Save
        {
            public static void Prefix() => AiMemory.BeforeSave();

            public static void Finalizer() => AiMemory.AfterSave();
        }

        // ---- 决策 ----

        /// <summary>
        /// 小人决策的入口。原版已经算出“现在能做的任务”并挑了一个，
        /// 这里只在 AI 小人有自己的打算时，换成他想做的那一个。
        /// </summary>
        [HarmonyPatch(typeof(ChoreConsumer), nameof(ChoreConsumer.FindNextChore))]
        public static class ChoreConsumer_FindNextChore
        {
            private static bool errorLogged;

            public static void Postfix(ChoreConsumer __instance, ref Chore.Precondition.Context out_context, ref bool __result)
            {
                AIDupeController controller = AIDupeController.Instance;
                if (controller == null || !controller.Owns(__instance)) return;
                try
                {
                    controller.ApplyIntent(ref out_context, ref __result);
                }
                catch (Exception e)
                {
                    // 出错时保留原版的选择，不影响小人继续生活。
                    if (errorLogged) return;
                    errorLogged = true;
                    Log.Warn("选择任务时出错，已使用原版逻辑：" + e);
                }
            }
        }
    }
}
