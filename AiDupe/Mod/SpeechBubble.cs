using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace AiDupe
{
    /// <summary>跟在小人头顶的对话气泡，使用游戏状态气泡的图片。</summary>
    internal sealed class SpeechBubble : MonoBehaviour
    {
        private const float Size = 0.75f; // 整个气泡相对游戏界面的大小，嫌大嫌小改这里
        private const float MaxTextWidth = 300f;
        private const float ImageScale = 3.2f; // 原图较大，按这个倍数缩小边框
        private static readonly Vector2 TailSize = new Vector2(23f, 25f);
        private const float TailOverlap = 6f; // 尖角盖住底边黑线，和气泡连成一体
        private Canvas canvas;
        private Canvas gameCanvas; // 游戏自己的界面，大小跟着它走
        private RectTransform panel;
        private LayoutElement layout;
        private TextMeshProUGUI label;
        private Transform speaker;
        private float hideAt;

        /// <summary>不写 seconds 时按字数决定显示多久。</summary>
        internal void Show(string text, Transform target, float? seconds = null)
        {
            if (panel == null) Build();
            speaker = target;
            label.text = text;
            layout.preferredWidth = Mathf.Min(MaxTextWidth, label.GetPreferredValues(text).x);
            hideAt = Time.unscaledTime + (seconds ?? 4f + text.Length * 0.12f);
            panel.gameObject.SetActive(true);
            Follow();
        }

        internal void Hide()
        {
            speaker = null;
            if (panel != null) panel.gameObject.SetActive(false);
        }

        private void LateUpdate()
        {
            if (panel == null || !panel.gameObject.activeSelf) return;
            if (speaker == null || Time.unscaledTime > hideAt) Hide();
            else Follow();
        }

        private void Follow()
        {
            if (Camera.main == null) return;
            if (gameCanvas != null) canvas.scaleFactor = gameCanvas.scaleFactor * Size; // 玩家随时可能改界面缩放或窗口大小
            panel.position = (Vector2)Camera.main.WorldToScreenPoint(speaker.position + Vector3.up * 2f)
                + Vector2.up * (TailSize.y - TailOverlap) * canvas.scaleFactor;
        }

        private void Build()
        {
            var canvasObject = new GameObject("AiDupeSpeech", typeof(Canvas));
            canvasObject.transform.SetParent(transform, false);
            canvas = canvasObject.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = -1; // 在游戏界面下面，不挡按钮
            gameCanvas = GameScreenManager.Instance.GetParent(GameScreenManager.UIRenderTarget.ScreenSpaceOverlay)
                .GetComponentInParent<Canvas>().rootCanvas;

            var panelObject = new GameObject("Panel", typeof(RectTransform), typeof(Image),
                typeof(HorizontalLayoutGroup), typeof(ContentSizeFitter));
            panel = panelObject.GetComponent<RectTransform>();
            panel.SetParent(canvasObject.transform, false);
            panel.pivot = new Vector2(0.5f, 0f);

            var background = panelObject.GetComponent<Image>();
            background.sprite = Assets.GetSprite("StatusBubble");
            background.type = Image.Type.Sliced;
            background.pixelsPerUnitMultiplier = ImageScale;
            background.raycastTarget = false;

            var group = panelObject.GetComponent<HorizontalLayoutGroup>();
            group.padding = new RectOffset(16, 16, 9, 18); // 底部留出阴影的位置
            group.childForceExpandWidth = false;
            group.childForceExpandHeight = false;

            var fitter = panelObject.GetComponent<ContentSizeFitter>();
            fitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
            fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            var textObject = new GameObject("Text", typeof(RectTransform), typeof(TextMeshProUGUI), typeof(LayoutElement));
            textObject.transform.SetParent(panel, false);
            layout = textObject.GetComponent<LayoutElement>();
            label = textObject.GetComponent<TextMeshProUGUI>();
            if (Localization.FontAsset != null) label.font = Localization.FontAsset; // 含中文字形
            label.fontSize = 17f;
            label.color = new Color(0.13f, 0.13f, 0.16f);
            label.richText = false;
            label.raycastTarget = false;

            BuildTail();
        }

        private void BuildTail()
        {
            var sprite = Assets.GetSprite("StatusBubbleTop");
            if (sprite == null) return;
            var tailObject = new GameObject("Tail", typeof(RectTransform), typeof(Image), typeof(LayoutElement));
            tailObject.GetComponent<LayoutElement>().ignoreLayout = true;

            var image = tailObject.GetComponent<Image>();
            image.sprite = sprite;
            image.color = new Color(0.7f, 0.7f, 0.7f); // 与气泡底部的阴影同色
            image.raycastTarget = false;

            var tail = tailObject.GetComponent<RectTransform>();
            tail.SetParent(panel, false);
            tail.anchorMin = tail.anchorMax = new Vector2(0.5f, 0f);
            tail.sizeDelta = TailSize;
            tail.anchoredPosition = new Vector2(0f, TailOverlap - TailSize.y / 2f);
            tail.localRotation = Quaternion.Euler(0f, 0f, 180f); // 原图尖角朝上
        }
    }
}
