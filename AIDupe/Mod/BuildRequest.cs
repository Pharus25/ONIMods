using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace AIDupe
{
    /// <summary>他想造一样东西，正在等玩家答复：一条通知，加上想造的位置上的虚影。没同意之前不放蓝图。</summary>
    internal sealed class BuildRequest
    {
        private const float Patience = 600f; // 等一个周期没人答复就算了（游戏秒）
        private const float ViewSize = 8f;     // 原版点通知后，镜头总是拉到这么远
        private const float PanelShift = 166f; // 往左让多少（界面缩放 100% 时的像素）
        private static readonly Color Tint = new Color(1f, 0.85f, 0.4f, 0.75f); // 偏黄，和蓝图分得开

        internal readonly Idea Idea;
        private readonly float askedAt = GameClock.Instance.GetTime();
        private readonly Notifier notifier;
        private readonly Notification notification;
        private readonly List<GameObject> previews;

        internal BuildRequest(Idea idea, MinionIdentity dupe)
        {
            Idea = idea;
            previews = idea.Cells.Select(cell => Preview(idea.Def, cell)).ToList();
            notifier = dupe.gameObject.AddOrGet<Notifier>();
            notification = new Notification(
                Perception.Plain(dupe.GetProperName()) + "想" + idea.Label + "，等你同意", NotificationType.Neutral,
                (_, __) => "点一下，看看他想造在哪里，再点“同意”或“不同意”。\n也可以跟他说“同意”或“不同意”。",
                expires: false, custom_click_callback: _ => LookAt(dupe));
            notifier.Add(notification);
        }

        internal bool Expired => GameClock.Instance.GetTime() - askedAt > Patience;

        /// <summary>有了答复，或者不想造了。</summary>
        internal void Close()
        {
            if (notifier != null) notifier.Remove(notification);
            foreach (GameObject preview in previews)
                if (preview != null) Util.KDestroyGameObject(preview);
            previews.Clear();
        }

        /// <summary>镜头移到想造的地方，再选中他，菜单里就有两个按钮。</summary>
        private void LookAt(MinionIdentity dupe)
        {
            if (dupe == null) return;
            // 选中他以后右边会打开面板，盖住屏幕中间，所以让那个地方偏左一点，落在通知和面板之间。
            float scale = GameScreenManager.Instance.ssOverlayCanvas.GetComponent<KCanvasScaler>().GetCanvasScale();
            Vector3 spot = Grid.CellToPosCCC(Idea.Cell, Grid.SceneLayer.Move);
            Vector3 center = spot + Vector3.right * (PanelShift * scale * 2f * ViewSize / Screen.height);
            int middle = Grid.PosToCell(center);
            bool inside = Grid.IsValidCell(middle) && Grid.WorldIdx[middle] == Grid.WorldIdx[Idea.Cell]; // 移到星球外面，镜头就不动了
            GameUtil.FocusCameraOnWorld(Grid.WorldIdx[Idea.Cell], inside ? center : spot);
            SelectTool.Instance.Select(dupe.GetComponent<KSelectable>());
        }

        /// <summary>和玩家自己选位置时看到的虚影一样，只是给人看，不占地方，也不会存进存档。</summary>
        private static GameObject Preview(BuildingDef def, int cell)
        {
            GameObject preview = GameUtil.KInstantiate(def.BuildingPreview, Grid.CellToPosCBC(cell, Grid.SceneLayer.Ore), Grid.SceneLayer.Ore, null, LayerMask.NameToLayer("Place"));
            var anim = preview.GetComponent<KBatchedAnimController>();
            if (anim != null)
            {
                anim.visibilityType = KAnimControllerBase.VisibilityType.Always;
                anim.Offset = def.GetVisualizerOffset();
            }
            preview.SetActive(true);
            if (anim != null) anim.TintColour = Tint;
            return preview;
        }
    }
}
