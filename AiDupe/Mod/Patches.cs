using System;
using HarmonyLib;
using UnityEngine;

namespace AiDupe
{
    public static class Patches
    {
        /// <summary>每次载入殖民地时创建控制器，它随场景一起销毁。</summary>
        [HarmonyPatch(typeof(Game), "OnSpawn")]
        public static class Game_OnSpawn
        {
            public static void Postfix()
            {
                new GameObject("AiDupeController").AddComponent<AiDupeController>();
            }
        }

        /// <summary>给每个小人的菜单加上“AI 小人”开关。</summary>
        [HarmonyPatch(typeof(MinionIdentity), "OnSpawn")]
        public static class MinionIdentity_OnSpawn
        {
            public static void Postfix(MinionIdentity __instance)
            {
                __instance.Subscribe((int)GameHashes.RefreshUserMenu, _ => AddButton(__instance));
            }

            private static void AddButton(MinionIdentity identity)
            {
                AiDupeController controller = AiDupeController.Instance;
                if (controller == null || identity == null) return;

                bool isAi = controller.IsBoundTo(identity);
                Game.Instance.userMenu.AddButton(identity.gameObject, new KIconButtonMenu.ButtonInfo(
                    "action_follow_cam",
                    isAi ? "解除 AI 小人" : "设为 AI 小人",
                    () =>
                    {
                        if (isAi) controller.Release();
                        else controller.Select(identity);
                        Game.Instance.userMenu.Refresh(identity.gameObject);
                    },
                    tooltipText: isAi
                        ? "让这个小人恢复成普通小人"
                        : "让 DeepSeek 成为这个小人的大脑（需要运行 dsh 和 dsh-oni-dupe 插件）"));
            }
        }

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
                AiDupeController controller = AiDupeController.Instance;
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
