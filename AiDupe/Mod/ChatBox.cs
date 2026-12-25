using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace AiDupe
{
    /// <summary>
    /// 玩家跟 AI 小人说话的输入框，不会暂停游戏。回车发送后留着，可以接着说；
    /// 按 Esc、点别处或空着按回车会关掉，没发出去的话下次打开还在。
    /// 他的回答也显示在这里，免得头顶的气泡被别的界面挡住。
    /// </summary>
    internal sealed class ChatBox : KScreen
    {
        private const int MaxLength = 200;
        private const float Width = 520f;
        private const string Help = "回车发送，Esc 关闭";
        private static readonly Color Ink = new Color(0.13f, 0.13f, 0.16f);
        private static readonly Color Faint = new Color(0.13f, 0.13f, 0.16f, 0.55f);
        private static readonly Color Problem = new Color(0.72f, 0.16f, 0.16f);

        private static ChatBox current;
        private static string draft = "";

        private string dupeName;
        private GameObject panel;
        private TextMeshProUGUI talk; // 开头是“对谁说”，发送后是他的回答
        private KInputTextField input;
        private TextMeshProUGUI hint;
        private bool hadFocus; // 真正开始输入以后，失去焦点才算要关掉
        private bool refocus;
        private bool closing;
        private float waitUntil; // 等他回答到什么时候，0 是没在等

        internal static void Open(string name)
        {
            if (current != null)
            {
                current.closing = false;
                current.panel.SetActive(true);
                current.Focus();
                return;
            }
            GameObject parent = GameScreenManager.Instance.GetParent(GameScreenManager.UIRenderTarget.ScreenSpaceOverlay);
            var root = new GameObject("AiDupeChat", typeof(RectTransform)) { layer = parent.layer };
            root.SetActive(false); // 全部搭好再启用，输入框启用时就要找到文字
            root.transform.SetParent(parent.transform, false);
            current = root.AddComponent<ChatBox>();
            current.Build(name);
            current.Activate();
        }

        /// <summary>他说了话。输入框没打开时不用管，头顶有气泡。</summary>
        internal static void Show(string said)
        {
            if (current == null) return;
            current.waitUntil = 0f;
            current.talk.text = current.dupeName + "：" + said;
        }

        protected override void OnActivate()
        {
            base.OnActivate();
            isEditing = true; // 打字时按键不会触发游戏的快捷键
            Focus();
        }

        protected override void OnCleanUp()
        {
            if (current == this) current = null;
            base.OnCleanUp();
        }

        /// <summary>关闭时按下的 Esc 到松开都由这里收下，不然会顺带取消选中或打开菜单。</summary>
        public override void OnKeyUp(KButtonEvent e)
        {
            if (!e.TryConsume(Action.Escape)) base.OnKeyUp(e);
        }

        private void LateUpdate()
        {
            if (waitUntil > 0f && Time.unscaledTime > waitUntil) // 他也可以不回答
            {
                waitUntil = 0f;
                talk.text = Prompt;
            }
            if (hint.color != Problem && hint.text != HelpNow) hint.text = HelpNow;
            if (closing)
            {
                if (!Input.GetKey(KeyCode.Escape)) Deactivate();
            }
            else if (AiDupeController.Instance == null || !AiDupeController.Instance.HasDupe) Close();
            else if (refocus) Focus();
            else if (input.isFocused) hadFocus = true;
            else if (hadFocus) Close();
        }

        private void Focus()
        {
            refocus = false;
            hadFocus = false;
            input.Select();
            input.ActivateInputField();
        }

        private void Close()
        {
            draft = input.text;
            closing = true;
            panel.SetActive(false);
        }

        private void Send(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return;
            refocus = true; // 输入框提交后会自己失去焦点
            string problem = AiDupeController.Instance.Hear(text);
            if (problem == null)
            {
                input.text = "";
                Show(AiDupeController.Thinking);
                waitUntil = Time.unscaledTime + AiDupeController.ThinkingSeconds;
            }
            hint.text = problem ?? HelpNow;
            hint.color = problem == null ? Faint : Problem;
        }

        // ---- 界面 ----

        /// <summary>他在等答复时，告诉玩家怎么回答才算数。</summary>
        private static string HelpNow => AiDupeController.Instance?.Asking is string asking
            ? "他想" + asking + "：发送“" + AiDupeController.Yes + "”或“" + AiDupeController.No + "”就算答复。" + Help : Help;

        private string Prompt => "对" + dupeName + "说：";

        private void Build(string name)
        {
            dupeName = name;
            var root = (RectTransform)transform;
            root.anchorMin = root.anchorMax = new Vector2(0.5f, 0f);
            root.pivot = new Vector2(0.5f, 0f);
            root.anchoredPosition = new Vector2(0f, 180f);
            root.sizeDelta = new Vector2(Width, 0f);

            panel = new GameObject("Panel", typeof(RectTransform), typeof(Image), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            var rect = panel.GetComponent<RectTransform>();
            rect.SetParent(root, false);
            rect.pivot = rect.anchorMin = rect.anchorMax = new Vector2(0.5f, 0f);
            rect.sizeDelta = new Vector2(Width, 0f);

            var background = panel.GetComponent<Image>();
            background.sprite = Assets.GetSprite("StatusBubble"); // 和她的对话气泡一样
            background.type = Image.Type.Sliced;
            background.pixelsPerUnitMultiplier = 3.2f;

            var group = panel.GetComponent<VerticalLayoutGroup>();
            group.padding = new RectOffset(18, 18, 12, 32);
            group.spacing = 6f;
            group.childForceExpandHeight = false;
            panel.GetComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            talk = AddText("Talk", panel.transform, Prompt, 18f, Ink);
            BuildInput();
            hint = AddText("Hint", panel.transform, Help, 14f, Faint);
        }

        private void BuildInput()
        {
            var field = new GameObject("Input", typeof(RectTransform), typeof(Image), typeof(LayoutElement));
            field.transform.SetParent(panel.transform, false);
            field.GetComponent<Image>().color = new Color(0.13f, 0.13f, 0.16f, 0.1f);
            field.GetComponent<LayoutElement>().preferredHeight = 38f;

            var viewport = new GameObject("Viewport", typeof(RectTransform), typeof(RectMask2D));
            var area = viewport.GetComponent<RectTransform>();
            area.SetParent(field.transform, false);
            Fill(area);
            area.offsetMin = new Vector2(8f, 3f);
            area.offsetMax = new Vector2(-8f, -3f);

            input = field.AddComponent<KInputTextField>();
            input.textViewport = area;
            input.textComponent = AddLine("Text", area, "", Ink);
            input.placeholder = AddLine("Placeholder", area, "想说什么？", Faint);
            input.fontAsset = input.textComponent.font;
            input.pointSize = input.textComponent.fontSize;
            input.lineType = TMP_InputField.LineType.SingleLine;
            input.characterLimit = MaxLength;
            input.richText = false;
            input.restoreOriginalTextOnEscape = false; // 按 Esc 也留着没发出去的话
            input.customCaretColor = true;
            input.caretColor = Ink;
            input.selectionColor = new Color(0.45f, 0.65f, 0.95f, 0.6f);
            input.text = draft;
            input.onSubmit.AddListener(Send);
        }

        private static TextMeshProUGUI AddLine(string name, Transform parent, string text, Color color)
        {
            TextMeshProUGUI line = AddText(name, parent, text, 19f, color);
            line.alignment = TextAlignmentOptions.MidlineLeft;
            line.textWrappingMode = TextWrappingModes.NoWrap;
            Fill(line.rectTransform);
            return line;
        }

        private static TextMeshProUGUI AddText(string name, Transform parent, string text, float size, Color color)
        {
            var label = new GameObject(name, typeof(RectTransform), typeof(TextMeshProUGUI)).GetComponent<TextMeshProUGUI>();
            label.transform.SetParent(parent, false);
            if (Localization.FontAsset != null) label.font = Localization.FontAsset; // 含中文字形
            label.fontSize = size;
            label.color = color;
            label.richText = false;
            label.raycastTarget = false;
            label.text = text;
            return label;
        }

        private static void Fill(RectTransform rect)
        {
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = rect.offsetMax = Vector2.zero;
        }
    }
}
