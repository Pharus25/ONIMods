using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace AiDupe
{
    /// <summary>
    /// AI 小人的动作。游戏载入动画时，给每个原版小人动作生成一份换成新部件的副本；
    /// 待机、走路、跑步（art/tools/motion.py）、睡觉、吃饭（daily.py）、挖掘、建造（work.py）、爬梯子、滑杆（climb.py）、跳跃、掉落（jump.py）、操作机器（operate.py）、各种状态的待机和走跑（moods.py）、日常互动（life.py）、游泳（swim.py）、运输管道（tube.py）、表情和反应（emotes.py）、医疗和受伤（medic.py）、喷气飞行（hover.py）等用单独设计的。原版动作本身不变，别的小人不受影响。
    /// </summary>
    internal static class AiAnims
    {
        private const string ArtFile = "aidupe_art_kanim", PortraitFile = "aidupe_portrait_kanim", MovesFile = "aidupe_moves_kanim", SuitFile = "aidupe_suit_{0}_kanim";
        /// <summary>有专门画过的太空服：物品编号和部件文件（art/tools/suit.py）。</summary>
        private static readonly Dictionary<Tag, string> SuitNames = new Dictionary<Tag, string> { { "Atmo_Suit", "atmo" }, { "Jet_Suit", "jet" }, { "Lead_Suit", "lead" }, { "Oxygen_Mask", "mask" } };
        private static readonly Dictionary<Tag, KAnimFile> Suits = new Dictionary<Tag, KAnimFile>();
        // 原版的两个分组：小人换装用的部件，和小人共用的动作
        private static readonly HashedString Swaps = new HashedString(-77805842), Interacts = new HashedString(-1371425853);
        private const double SwayFrames = 45; // 尾巴大约 1.5 秒摆一次

        private static readonly Dictionary<int, KAnim.Anim> Twins = new Dictionary<int, KAnim.Anim>();
        private static KAnimFile art, portrait;
        private static KBatchGroupData made;

        /// <summary>新形象的部件；没有载入成功时是 null，AI 小人会保持原版长相。</summary>
        internal static KAnim.Build Art => art == null || Twins.Count == 0 ? null : art.GetData().build;

        /// <summary>界面没有光照，头像用没压暗的那一份贴图。</summary>
        internal static KAnim.Build PortraitArt => Art == null || portrait == null ? Art : portrait.GetData().build;

        /// <summary>穿这件太空服时要换上的部件；没有专门画过的（例如别的模组加的）返回 null。</summary>
        internal static KAnim.Build SuitArt(Tag suit) => Art != null && Suits.TryGetValue(suit, out KAnimFile file) ? file.GetData().build : null;

        internal static KAnim.Anim TwinOf(KAnim.Anim anim) => anim != null && Twins.TryGetValue(anim.index, out KAnim.Anim twin) ? twin : null;

        /// <summary>模组的动画默认各自成组，小人用不了，所以移到原版小人的分组里。</summary>
        internal static void Join(KAnimGroupFile groups)
        {
            art = portrait = null;
            made = null;
            Twins.Clear();
            Suits.Clear();
            KAnimFile artFile = Take(groups, ArtFile), portraitFile = Take(groups, PortraitFile), moves = Take(groups, MovesFile);
            KAnimGroupFile.Group swaps = KAnimGroupFile.GetGroup(Swaps), interacts = KAnimGroupFile.GetGroup(Interacts);
            if (artFile == null || moves == null || swaps == null || interacts == null)
            {
                Log.Warn("没有找到 AI 小人的贴图或动作，他会保持原版长相。");
                return;
            }
            Put(swaps, artFile);
            Put(interacts, moves);
            art = artFile;
            foreach (KeyValuePair<Tag, string> suit in SuitNames)
            {
                KAnimFile file = Take(groups, string.Format(SuitFile, suit.Value));
                if (file == null) { Log.Warn("没有找到太空服的贴图：" + suit.Value); continue; }
                Put(swaps, file); // 部件名字相同，要排在 artFile 后面
                Suits[suit.Key] = file;
            }
            if (portraitFile == null) return;
            Put(swaps, portraitFile); // 部件名字相同，要排在 artFile 后面
            portrait = portraitFile;
        }

        private static KAnimFile Take(KAnimGroupFile groups, string name)
        {
            List<KAnimGroupFile.Group> all = groups.GetData();
            int at = all.FindIndex(g => g.animFiles.Count == 1 && g.animFiles[0] != null && g.animFiles[0].name == name);
            if (at < 0) return null;
            KAnimFile file = all[at].animFiles[0];
            all.RemoveAt(at);
            return file;
        }

        private static void Put(KAnimGroupFile.Group group, KAnimFile file)
        {
            if (group.animFiles.Contains(file)) return;
            group.animFiles.Add(file);
            group.animNames.Add(file.name);
        }

        private static readonly string[] SharedFrom = { "anim_loco_new_kanim", "anim_loco_cry_kanim", "anim_loco_happy_kanim" };

        /// <summary>
        /// 各种心情的走法里，梯子、跳跃和掉落动作大多和普通、哭泣或开心的走法一样，名字和长度都相同就共用那一份设计。
        /// 规则和 art/tools 里 climb.py、jump.py 的 same_as() 一致。
        /// </summary>
        private static bool Shared(Dictionary<string, KAnim.Anim> designed, KAnim.Anim anim, out KAnim.Anim own)
        {
            own = null;
            string name = anim.name;
            bool ladder = name.Contains("ladder"), jump = name.StartsWith("fall_") || name == "climb_down_2_-1" || (name.StartsWith("floor_floor_") && name.Split('_').Length == 4);
            if (!anim.animFile.name.StartsWith("anim_loco_", StringComparison.OrdinalIgnoreCase) || !(ladder || jump)) return false;
            foreach (string file in SharedFrom)
                if (designed.TryGetValue(file + "." + name, out own) && own.numFrames == anim.numFrames) return true;
            own = null;
            return false;
        }

        /// <summary>原版动作都读完、还没写进显存时调用。</summary>
        internal static void MakeTwins(KBatchGroupData data)
        {
            if (art == null || made == data || data.groupID != KAnimBatchManager.BATCH_HUMAN) return;
            made = data;
            if (data.GetSymbolIndex(new KAnimHashedString(AiPose.Head)) < 0) throw new InvalidOperationException("部件没有加入小人的分组");

            float started = Time.realtimeSinceStartup;
            var designed = new Dictionary<string, KAnim.Anim>(StringComparer.OrdinalIgnoreCase);
            foreach (KAnim.Anim anim in data.anims)
                if (anim.animFile.name == MovesFile) designed[anim.name] = anim;

            var pose = new AiPose();
            var from = new List<Piece>();
            var to = new List<Piece>();
            int count = data.anims.Count, frames = data.animFrames.Count;
            for (int i = 0; i < count; i++)
            {
                KAnim.Anim anim = data.anims[i];
                if (anim.animFile.name == MovesFile) continue;
                if (designed.TryGetValue(anim.animFile.name + "." + anim.name, out KAnim.Anim own) || Shared(designed, anim, out own)) Twins[anim.index] = Copy(data, anim, own.firstFrameIdx, own.numFrames);
                else if (HasBody(data, anim)) Twins[anim.index] = Convert(data, anim, pose, from, to);
            }
            Log.Info($"AI 小人的动作准备好了：{Twins.Count} 个，其中单独设计 {designed.Count} 个，新增 {data.animFrames.Count - frames} 帧，用时 {Time.realtimeSinceStartup - started:0.0} 秒");
        }

        private static bool HasBody(KBatchGroupData data, KAnim.Anim anim)
        {
            for (int f = 0; f < anim.numFrames; f++)
            {
                KAnim.Anim.Frame frame = data.animFrames[anim.firstFrameIdx + f];
                for (int i = 0; i < frame.numElements; i++)
                    if (AiPose.IsBody(data.frameElements[frame.firstElementIdx + i].symbol.HashValue)) return true;
            }
            return false;
        }

        private static KAnim.Anim Convert(KBatchGroupData data, KAnim.Anim anim, AiPose pose, List<Piece> from, List<Piece> to)
        {
            (float x, float y)? bed = AiPose.BedOf(anim.animFile.name, anim.name);
            double turns = Math.Round(anim.numFrames / SwayFrames); // 摆动的圈数是整数，循环时首尾相接
            int first = data.animFrames.Count;
            for (int f = 0; f < anim.numFrames; f++)
            {
                KAnim.Anim.Frame frame = data.animFrames[anim.firstFrameIdx + f];
                from.Clear();
                for (int i = 0; i < frame.numElements; i++)
                {
                    KAnim.Anim.FrameElement e = data.frameElements[frame.firstElementIdx + i];
                    if (AiPose.IsHidden(anim.animFile.name, e.symbol.HashValue)) continue;
                    Matrix2x3 t = e.transform;
                    from.Add(new Piece { Symbol = e.symbol.HashValue, Frame = e.frame, Alpha = e.multAlpha, M = new Xf(t.m00, t.m10, t.m01, t.m11, t.m02, t.m12) });
                }
                pose.Convert(from, bed, 2 * Math.PI * turns * f / anim.numFrames, to);
                frame.firstElementIdx = data.frameElements.Count;
                frame.numElements = to.Count;
                data.animFrames.Add(frame);
                foreach (Piece piece in to)
                {
                    var e = new KAnim.Anim.FrameElement { symbol = new KAnimHashedString(piece.Symbol), frame = piece.Frame, multAlpha = piece.Alpha };
                    e.transform.m00 = piece.M.A; e.transform.m10 = piece.M.B;
                    e.transform.m01 = piece.M.C; e.transform.m11 = piece.M.D;
                    e.transform.m02 = piece.M.X; e.transform.m12 = piece.M.Y;
                    data.frameElements.Add(e);
                }
            }
            return Copy(data, anim, first, anim.numFrames);
        }

        /// <summary>名字和编号照抄原版，音效和动作事件才会照常触发。</summary>
        private static KAnim.Anim Copy(KBatchGroupData data, KAnim.Anim anim, int firstFrame, int numFrames)
        {
            var twin = new KAnim.Anim(anim.animFile, data.anims.Count)
            {
                name = anim.name, id = anim.id, hash = anim.hash, rootSymbol = anim.rootSymbol, frameRate = anim.frameRate,
                firstFrameIdx = firstFrame, numFrames = numFrames, totalTime = numFrames / anim.frameRate,
                scaledBoundingRadius = Math.Max(anim.scaledBoundingRadius, 2.5f), unScaledSize = anim.unScaledSize
            };
            data.AddAnim(twin);
            return twin;
        }
    }

    /// <summary>
    /// 挂在 AI 小人（和他的头像）身上，让他用自己的部件和动作。只在运行时生效，不写进存档。
    /// 穿太空服时把身上的部件换成 suit.py 画的那一套，动作不变；没有专门画过的太空服换回原版画面。
    /// </summary>
    internal sealed class AiLook : MonoBehaviour
    {
        // 部件里的帧号：眼睛 1 睁开 2 闭上 4 紧闭；嘴 1 开心 2 咀嚼 4 难过 5 平
        private const int Open = 1, Closed = 2, Squeezed = 4, Smile = 1, Frown = 4, Flat = 5;
        private const float TalkSpeed = 7, InFront = -0.1f;
        private const int OverSkin = 1; // 太空服的部件盖在平时的部件上面
        private static readonly KAnimHashedString VanillaHelmet = new KAnimHashedString("snapTo_neck");
        private static readonly HashSet<int> HelmetParts = new HashSet<int> { AiPose.Helm, AiPose.Head, AiPose.Ear }; // 摘下头盔时一起换回来
        private static readonly AccessTools.FieldRef<HelmetController, bool> HelmetShown = AccessTools.FieldRefAccess<HelmetController, bool>("is_shown");

        private static readonly Dictionary<HashedString, (int eyes, int mouth)> Faces = new Dictionary<HashedString, (int, int)>
        {
            { "Angry", (Open, Frown) }, { "Suffocate", (Squeezed, Frown) }, { "Uncomfortable", (Open, Frown) }, { "Hungry", (Open, Flat) },
            { "Tired", (Open, Flat) }, { "Cold", (Squeezed, Frown) }, { "Hot", (Open, Frown) }, { "Sick", (Open, Frown) },
            { "SickSpores", (Open, Frown) }, { "SickFierySkin", (Open, Frown) }, { "SickCold", (Open, Frown) }, { "Pollen", (Squeezed, Frown) },
            { "Zombie", (Open, Flat) }, { "Determined", (Open, Flat) }, { "Radiation1", (Open, Flat) }, { "Radiation2", (Open, Frown) },
            { "Radiation3", (Open, Frown) }, { "Radiation4", (Squeezed, Frown) }
        };

        private KBatchedAnimController controller;
        private SymbolOverrideController overrides;
        private MinionIdentity identity;
        private KAnim.Build build;
        private Transform heldFood;
        private float foodDepth;
        private bool strangeSuit; // 穿着没有专门画过的太空服
        private readonly List<HashedString> suitParts = new List<HashedString>();

        /// <summary>给小人或头像穿上新形象；身上没有动画的物体（例如存在火箭里的乘员）不处理。</summary>
        internal static void Wear(GameObject go)
        {
            if (AiAnims.Art == null || go == null || go.GetComponent<KBatchedAnimController>() == null || go.GetComponent<SymbolOverrideController>() == null) return;
            AiLook look = go.GetComponent<AiLook>();
            if (look == null) look = go.AddComponent<AiLook>();
            look.enabled = true;
            look.Dress();
        }

        private void Dress()
        {
            controller = GetComponent<KBatchedAnimController>();
            overrides = GetComponent<SymbolOverrideController>();
            identity = GetComponent<MinionIdentity>();
            build = identity == null ? AiAnims.PortraitArt : AiAnims.Art;
            foreach (KAnim.Build.Symbol symbol in build.symbols) overrides.AddSymbolOverride(symbol.hash, symbol);
            Outfit();
            Replay();
        }

        /// <summary>同一个头像会轮流显示不同的小人，轮到别人之前先换回原版画面。</summary>
        internal static void TakeOff(KBatchedAnimController portrait)
        {
            if (portrait == null || !portrait.TryGetComponent(out AiLook look) || !look.enabled) return;
            look.enabled = false;
            look.Replay();
        }

        /// <summary>循环动作不会自己重新开始，换形象后要重放一次才会换成对应的那一份。</summary>
        private void Replay()
        {
            if (controller.GetCurrentAnim() != null && controller.PlayMode == KAnim.PlayMode.Loop) controller.Play(controller.currentAnim, KAnim.PlayMode.Loop);
        }

        /// <summary>这个动作该换成哪一份；不用换时返回 null。</summary>
        internal KAnim.Anim Choose(KAnim.Anim anim) => IsWorn ? AiAnims.TwinOf(anim) : null;

        /// <summary>现在是否显示新形象（穿着没有专门画过的太空服时不显示）。</summary>
        internal bool IsWorn => enabled && !strangeSuit;

        /// <summary>穿上、脱下太空服，或者戴上、摘下头盔时，换成对应的部件。removed 是正在脱下的那一件。</summary>
        internal void Outfit(Assignable removed = null)
        {
            if (!enabled || identity == null || overrides == null) return;
            foreach (HashedString part in suitParts) overrides.RemoveSymbolOverride(part, OverSkin);
            suitParts.Clear();
            Assignable suit = Suit();
            if (suit == null || suit == removed) { strangeSuit = false; return; }
            KAnim.Build parts = AiAnims.SuitArt(suit.PrefabID());
            strangeSuit = parts == null;
            if (strangeSuit) return;
            bool helmet = !suit.TryGetComponent(out HelmetController helmets) || HelmetShown(helmets);
            foreach (KAnim.Build.Symbol symbol in parts.symbols)
            {
                if (!helmet && HelmetParts.Contains(symbol.hash.HashValue)) continue;
                overrides.AddSymbolOverride(symbol.hash, symbol, OverSkin);
                suitParts.Add(symbol.hash);
            }
            controller.SetSymbolVisiblity(VanillaHelmet, false); // 原版头盔的位置还留着，喷气火焰跟着它走
        }

        private Assignable Suit()
        {
            if (identity.assignableProxy == null || identity.assignableProxy.Get() == null) return null;
            Equipment equipment = identity.GetEquipment();
            return equipment == null ? null : equipment.GetSlot(Db.Get().AssignableSlots.Suit)?.assignable;
        }

        /// <summary>这套装备的主人是 AI 小人时，更新他的样子。</summary>
        internal static void Outfit(Equipment equipment, Assignable removed = null)
        {
            GameObject owner = equipment == null ? null : equipment.GetTargetGameObject();
            if (owner != null && owner.TryGetComponent(out AiLook look)) look.Outfit(removed);
        }

        /// <summary>吃饭时把食物移到身前，吃完或者中断时放回去。</summary>
        internal void HoldFood(Transform food)
        {
            if (!IsWorn || food.parent != transform || heldFood == food) return;
            heldFood = food;
            foodDepth = food.localPosition.z;
            SetDepth(food, InFront);
        }

        internal void PutFoodBack(Transform food)
        {
            if (heldFood == food && food.parent == transform) SetDepth(food, foodDepth);
            heldFood = null;
        }

        private static void SetDepth(Transform item, float z) => item.localPosition = new Vector3(item.localPosition.x, item.localPosition.y, z);

        /// <summary>按当前的心情、眨眼和说话换眼睛和嘴。</summary>
        internal void DrawFace(HashedString expression, bool blinking, bool talking)
        {
            if (!enabled || controller == null || build == null) return;
            if (!Faces.TryGetValue(expression, out (int eyes, int mouth) face)) face = (Open, Smile);
            if (blinking) face.eyes = Closed;
            if (talking) face.mouth = (int)(Time.time * TalkSpeed) % 2 == 0 ? Smile : Flat;
            Show(AiPose.Eyes, face.eyes);
            Show(AiPose.Mouth, face.mouth);
        }

        /// <summary>动作里的第 0 帧眼睛和嘴由表情决定，这里换成指定的那一帧。</summary>
        private void Show(int symbol, int frame)
        {
            KAnim.Build.Symbol target = KAnimBatchManager.Instance().GetBatchGroupData(controller.batchGroupID).GetSymbol(new KAnimHashedString(symbol));
            KAnim.Build.Symbol source = build.GetSymbol(new KAnimHashedString(symbol));
            if (target == null || source == null) return;
            KAnim.Build.SymbolFrameInstance instance = KAnimBatchManager.Instance().GetBatchGroupData(source.build.batchTag).GetSymbolFrameInstance(source.firstFrameIdx + frame);
            instance.buildImageIdx = overrides.GetAtlasIdx(source.build.GetTexture(0));
            controller.SetSymbolOverride(target.firstFrameIdx, ref instance);
        }
    }

    public static class LookPatches
    {
        [HarmonyPatch(typeof(KAnimGroupFile), "Load")]
        public static class KAnimGroupFile_Load
        {
            public static void Prefix(KAnimGroupFile __instance)
            {
                try { AiAnims.Join(__instance); }
                catch (Exception e) { Log.Warn("无法载入 AI 小人的形象：" + e); }
            }
        }

        [HarmonyPatch(typeof(KGlobalAnimParser), nameof(KGlobalAnimParser.PostParse))]
        public static class KGlobalAnimParser_PostParse
        {
            public static void Prefix(KBatchGroupData data)
            {
                try { AiAnims.MakeTwins(data); }
                catch (Exception e) { Log.Warn("无法生成 AI 小人的动作：" + e); }
            }
        }

        /// <summary>播放动作时，AI 小人换成自己的那一份。</summary>
        [HarmonyPatch(typeof(KBatchedAnimController), nameof(KBatchedAnimController.GetAnim), typeof(int))]
        public static class KBatchedAnimController_GetAnim
        {
            public static void Postfix(KBatchedAnimController __instance, ref KAnim.Anim __result)
            {
                if (__instance.TryGetComponent(out AiLook look)) __result = look.Choose(__result) ?? __result;
            }
        }

        [HarmonyPatch(typeof(MinionIdentity), "OnSpawn")]
        public static class MinionIdentity_OnSpawn
        {
            public static void Postfix(MinionIdentity __instance)
            {
                if (AiMark.IdOf(__instance) != null) AiLook.Wear(__instance.gameObject);
            }
        }

        [HarmonyPatch(typeof(FaceGraph), nameof(FaceGraph.ApplyShape), new Type[0])]
        public static class FaceGraph_ApplyShape
        {
            public static void Postfix(FaceGraph __instance, BlinkMonitor.Instance ___m_blinkMonitor, SpeechMonitor.Instance ___m_speechMonitor)
            {
                if (!__instance.TryGetComponent(out AiLook look)) return;
                look.DrawFace(__instance.currentExpression == null ? HashedString.Invalid : __instance.currentExpression.face.hash,
                    !___m_blinkMonitor.IsNullOrStopped() && ___m_blinkMonitor.IsBlinking(),
                    !___m_speechMonitor.IsNullOrStopped() && ___m_speechMonitor.IsPlayingSpeech());
            }
        }

        /// <summary>游戏把手里的东西画在小人身后；AI 小人吃饭时把食物捧在胸前，所以移到身前。</summary>
        [HarmonyPatch(typeof(Edible), "OnStartWork")]
        public static class Edible_OnStartWork
        {
            public static void Postfix(Edible __instance, WorkerBase worker)
            {
                if (worker != null && worker.TryGetComponent(out AiLook look)) look.HoldFood(__instance.transform);
            }
        }

        /// <summary>没吃完的食物放回原来的图层。</summary>
        [HarmonyPatch(typeof(Edible), "OnStopWork")]
        public static class Edible_OnStopWork
        {
            public static void Postfix(Edible __instance, WorkerBase worker)
            {
                if (__instance != null && worker != null && worker.TryGetComponent(out AiLook look)) look.PutFoodBack(__instance.transform);
            }
        }

        [HarmonyPatch(typeof(Equipment), nameof(Equipment.Equip))]
        public static class Equipment_Equip
        {
            public static void Postfix(Equipment __instance) => AiLook.Outfit(__instance);
        }

        [HarmonyPatch(typeof(Equipment), nameof(Equipment.Unequip))]
        public static class Equipment_Unequip
        {
            public static void Postfix(Equipment __instance, Equippable equippable) => AiLook.Outfit(__instance, equippable);
        }

        /// <summary>进运输管道、缓气时游戏会摘下头盔，之后再戴上。</summary>
        [HarmonyPatch(typeof(HelmetController), "ShowHelmet")]
        public static class HelmetController_ShowHelmet
        {
            public static void Postfix(HelmetController __instance) => Helmet(__instance);
        }

        [HarmonyPatch(typeof(HelmetController), "HideHelmet")]
        public static class HelmetController_HideHelmet
        {
            public static void Postfix(HelmetController __instance) => Helmet(__instance);
        }

        private static void Helmet(HelmetController helmet)
        {
            if (helmet.TryGetComponent(out Equippable suit) && suit.assignee != null) AiLook.Outfit(suit.assignee.GetSoleOwner()?.GetComponent<Equipment>());
        }

        /// <summary>界面上的头像。</summary>
        [HarmonyPatch(typeof(CrewPortrait), nameof(CrewPortrait.SetPortraitData))]
        public static class CrewPortrait_SetPortraitData
        {
            public static void Prefix(KBatchedAnimController controller) => AiLook.TakeOff(controller);

            public static void Postfix(IAssignableIdentity identityObject, KBatchedAnimController controller)
            {
                if (controller != null && IsAi(identityObject)) AiLook.Wear(controller.gameObject);
            }
        }

        /// <summary>技能界面左上角的全身像。</summary>
        [HarmonyPatch(typeof(FullBodyUIMinionWidget), nameof(FullBodyUIMinionWidget.SetPortraitAnimator))]
        public static class FullBodyUIMinionWidget_SetPortraitAnimator
        {
            public static void Prefix(FullBodyUIMinionWidget __instance) => AiLook.TakeOff(__instance.animController);

            public static void Postfix(FullBodyUIMinionWidget __instance, IAssignableIdentity assignableIdentity)
            {
                if (__instance.animController != null && IsAi(assignableIdentity)) AiLook.Wear(__instance.animController.gameObject);
            }
        }

        private static bool IsAi(IAssignableIdentity who)
        {
            if (who is MinionAssignablesProxy proxy) return AiMark.IdOf(proxy.target as Component) != null;
            return who is Component component && component != null && AiMark.IdOf(component) != null;
        }
    }
}
