using System;
using System.Collections.Generic;

namespace AIDupe
{
    /// <summary>2×3 变换矩阵，y 向下，和 kanim 文件里的顺序相同。</summary>
    internal struct Xf
    {
        internal float A, B, C, D, X, Y;

        internal Xf(float a, float b, float c, float d, float x, float y) { A = a; B = b; C = c; D = d; X = x; Y = y; }

        internal static Xf Rot(double degrees, float x = 0, float y = 0, float scale = 1)
        {
            double t = degrees * Math.PI / 180;
            float c = (float)Math.Cos(t) * scale, s = (float)Math.Sin(t) * scale;
            return new Xf(c, s, -s, c, x, y);
        }

        internal float Flip => A * D - B * C < 0 ? -1 : 1;

        /// <summary>旋转角度（度）；左右翻转的部件先翻回来再量。</summary>
        internal float Angle => (float)(Math.Atan2(B * Flip, A * Flip) * 180 / Math.PI);

        internal Xf Moved(float dx, float dy) => new Xf(A, B, C, D, X + dx, Y + dy);

        public static Xf operator *(Xf p, Xf q) => new Xf(
            p.A * q.A + p.C * q.B, p.B * q.A + p.D * q.B, p.A * q.C + p.C * q.D, p.B * q.C + p.D * q.D,
            p.A * q.X + p.C * q.Y + p.X, p.B * q.X + p.D * q.Y + p.Y);
    }

    /// <summary>一帧里的一个部件。Symbol 是部件名的哈希。</summary>
    internal struct Piece
    {
        internal int Symbol, Frame;
        internal float Alpha;
        internal Xf M;
    }

    /// <summary>
    /// 把原版动作的一帧换成 AI 小人自己的部件：决定正面、侧面、背面，头发和尾巴怎么摆，睡觉换成侧躺。
    /// 和 art/tools/dupe.py 是同一套规则，改这里也要改那边。
    /// </summary>
    internal sealed class AiPose
    {
        private enum Part { Other, Body, Head, Hair, Eyes, Mouth, Torso, Skirt, Sleeve, Cuff, Hand, Leg }

        internal static readonly int Head = Hash("aidupe_head"), Ahoge = Hash("aidupe_ahoge"), Ear = Hash("aidupe_ear"), Eyes = Hash("aidupe_eyes"),
            Mouth = Hash("aidupe_mouth"), Hair = Hash("aidupe_hair"), Tail = Hash("aidupe_tail"), Torso = Hash("aidupe_torso"), Skirt = Hash("aidupe_skirt"),
            Sleeve = Hash("aidupe_sleeve"), Cuff = Hash("aidupe_cuff"), Hand = Hash("aidupe_hand"), Leg = Hash("aidupe_leg"),
            Helm = Hash("aidupe_helm"), Pack = Hash("aidupe_pack");

        private static readonly Dictionary<int, Part> Vanilla = MakeVanilla();
        private static readonly Dictionary<int, int> EyeFrame = new Dictionary<int, int>
            { { 0, 0 }, { 8, 2 }, { 12, 2 }, { 21, 2 }, { 25, 2 }, { 37, 2 }, { 42, 2 }, { 9, 3 }, { 38, 3 }, { 18, 4 }, { 20, 4 }, { 32, 4 }, { 39, 4 } };
        private static readonly Dictionary<int, int> MouthFrame = new Dictionary<int, int>
            { { 0, 0 }, { 5, 2 }, { 7, 2 }, { 12, 2 }, { 14, 2 }, { 15, 2 }, { 16, 2 }, { 26, 2 }, { 44, 2 }, { 45, 2 }, { 46, 2 }, { 47, 2 }, { 48, 2 }, { 9, 3 },
              { 17, 3 }, { 35, 3 }, { 40, 3 }, { 54, 3 }, { 1, 4 }, { 2, 4 }, { 4, 4 }, { 6, 4 }, { 13, 4 }, { 20, 4 }, { 21, 4 }, { 24, 4 }, { 25, 4 }, { 27, 4 },
              { 49, 4 }, { 51, 4 }, { 10, 5 }, { 19, 5 }, { 30, 5 }, { 31, 5 }, { 36, 5 } };
        /// <summary>原版的手形 → 我们的手形：0 握拳 1 放松 2 张开 3 并拢 4 侧伸 5 指 6 点赞。</summary>
        private static readonly Dictionary<int, int> HandFrame = MakeHands();
        private static readonly Dictionary<int, int> Lean = new Dictionary<int, int>
            { { 1, 5 }, { 2, 9 }, { 3, 11 }, { 4, 14 }, { 11, 3 }, { 12, 6 }, { 21, 4 }, { 22, 7 }, { 23, 11 }, { 24, 13 }, { 26, 5 } };
        private static readonly float[] HairLength = { 1f, .75f, .5f, .55f };
        private static readonly float[] SoleX = { 1, -3, -2, 0 }, SoleY = { 50, 43, 34, 51 };

        /// <summary>睡觉类动作所在的文件，和床面相对地面的位置。</summary>
        private static readonly (string file, float x, float y)[] Beds =
        {
            ("pacify_bed", 65, -127), ("sleep_bed", 65, -127), ("_bed_", 65, -127), ("rest_bed", 65, -127), ("healing_bed", 15, -215),
            ("med_cot", 15, -215), ("sleep_floor", 0, 0), ("pacify_floor", 0, 0), ("restrain_victim", 0, 0)
        };

        private readonly Limbs limbs = new Limbs();
        private readonly List<int> order = new List<int>(), front = new List<int>();
        private readonly List<Piece> top = new List<Piece>(), arms = new List<Piece>(), rest = new List<Piece>();

        internal static int Hash(string name)
        {
            uint hash = 0;
            foreach (char c in name) hash = char.ToLowerInvariant(c) + (hash << 6) + (hash << 16) - hash;
            return (int)hash;
        }

        private static Dictionary<int, Part> MakeVanilla()
        {
            var map = new Dictionary<int, Part>();
            foreach (string name in new[] { "cuff", "arm_lower", "arm_upper", "foot", "leg", "belt", "pelvis", "neck", "necklace", "snapto_hat", "snapto_hat_hair", "snapto_hair_always", "snapto_goggles", "snapto_cheek" })
                map[Hash(name)] = Part.Body;
            map[Hash("snapto_headshape")] = Part.Head;
            map[Hash("snapto_hair")] = Part.Hair;
            map[Hash("snapto_eyes")] = Part.Eyes;
            map[Hash("snapto_mouth")] = Part.Mouth;
            map[Hash("torso")] = Part.Torso;
            map[Hash("skirt")] = Part.Skirt;
            map[Hash("arm_sleeve")] = Part.Sleeve;
            map[Hash("arm_lower_sleeve")] = Part.Cuff;
            map[Hash("hand_paint")] = Part.Hand;
            map[Hash("leg_skin")] = Part.Leg;
            return map;
        }

        private static Part Of(Piece piece) => Vanilla.TryGetValue(piece.Symbol, out Part part) ? part : Part.Other;

        /// <summary>这个部件是不是小人身体的一部分。</summary>
        internal static bool IsBody(int symbol) => Vanilla.ContainsKey(symbol);

        /// <summary>悬浮待机和太空步：原版只画了头和手，没有手臂和身体，所以不画飘着的手。</summary>
        internal static bool IsHidden(string file, int symbol) =>
            (file.Contains("anim_idles_hover") || file.Contains("anim_moonwalk")) && Vanilla.TryGetValue(symbol, out Part part) && part == Part.Hand;

        /// <summary>睡觉类动作返回床面位置，别的动作返回 null。</summary>
        internal static (float x, float y)? BedOf(string file, string anim)
        {
            if (anim.EndsWith("_bed", StringComparison.Ordinal)) return (65, -127);
            foreach ((string name, float x, float y) in Beds)
                if (file.Contains(name)) return (x, y);
            return null;
        }

        private static Piece Make(int symbol, int frame, Xf m, float alpha = 1) => new Piece { Symbol = symbol, Frame = frame, M = m, Alpha = alpha };

        private static int Map(Dictionary<int, int> map, int key, int other) => map.TryGetValue(key, out int value) ? value : other;

        /// <param name="bed">睡觉类动作的床面位置。</param>
        /// <param name="sway">尾巴、呆毛和鳍耳轻摆的相位（弧度）。</param>
        internal void Convert(List<Piece> from, (float x, float y)? bed, double sway, List<Piece> to)
        {
            Pose(from, bed, sway, to);
            Turn(to);
            Fit(to);
        }

        /// <summary>
        /// 手心朝里的手换成露出手背的样子：正面时是近侧（右手），背对镜头时是两只手，手指朝下或朝身体前面的时候。
        /// 方向按身体的坐标量，躺着时也对。和 dupe.py 的 palms() 是同一套规则。
        /// </summary>
        private static void Turn(List<Piece> to)
        {
            int torso = to.FindIndex(p => p.Symbol == Torso);
            Xf t = torso < 0 ? new Xf(1, 0, 0, 1, 0, 0) : to[torso].M;
            float k = t.A * t.D - t.B * t.C;
            if (k == 0) k = 1;
            for (int i = 0; i < to.Count; i++)
            {
                Piece hand = to[i];
                if (hand.Symbol != Hand || hand.Frame > 1) continue;
                Xf m = hand.M;
                bool far = (m.A * m.D - m.B * m.C) / k < 0;
                float inward = (t.D * m.C - t.C * m.D) / k * (far ? -1 : 1), down = (t.A * m.D - t.B * m.C) / k;
                if (inward + down <= 0 || (far && (torso < 0 || to[torso].Frame != 1))) continue;
                hand.Frame = hand.Frame == 1 ? 7 : 8;
                to[i] = hand;
            }
        }

        /// <summary>
        /// 加上头盔（在头的最前面）和背包（正面时在身体后面、头发和尾巴前面，背面时压在头发上）的位置。
        /// 平时这两个部件是空的，穿上太空服才看得见。和 dupe.py 的 fit() 是同一套规则。
        /// </summary>
        private static void Fit(List<Piece> to)
        {
            int head = to.FindIndex(p => p.Symbol == Head), torso = to.FindIndex(p => p.Symbol == Torso);
            Piece helm = head < 0 ? default : to[head];
            if (torso >= 0)
            {
                Piece pack = to[torso];
                bool back = pack.Frame == 1;
                int at = to.FindIndex(back ? 0 : torso + 1, p => p.Symbol == Tail || p.Symbol == Hair);
                if (at < 0) at = back ? torso : torso + 1;
                to.Insert(at, Make(Pack, 0, pack.M, pack.Alpha));
            }
            if (head >= 0) to.Insert(to.FindIndex(p => p.Symbol == Head || p.Symbol == Ahoge || p.Symbol == Eyes || p.Symbol == Mouth), Make(Helm, helm.Frame == 1 || helm.Frame == 2 ? helm.Frame : 0, helm.M, helm.Alpha));
        }

        private void Pose(List<Piece> from, (float x, float y)? bed, double sway, List<Piece> to)
        {
            int head = Find(from, Part.Head), torso = Find(from, Part.Torso), hairAt = Find(from, Part.Hair), eyesAt = Find(from, Part.Eyes), mouthAt = Find(from, Part.Mouth);
            int eyes = eyesAt < 0 ? -1 : Map(EyeFrame, from[eyesAt].Frame, 1), mouth = mouthAt < 0 ? -1 : Map(MouthFrame, from[mouthAt].Frame, 1);
            float angle = torso < 0 ? 0 : from[torso].M.Angle, swing = (float)Math.Sin(sway);
            to.Clear();

            if (bed.HasValue && torso >= 0 && head >= 0 && Math.Abs(angle) >= 70)
            {
                foreach (Piece piece in from) if (Of(piece) == Part.Other) to.Add(piece);
                Sleep(bed.Value.x, bed.Value.y, eyes < 0 ? 2 : eyes, mouth < 0 ? 3 : mouth, (float)(1 - Math.Cos(sway)) / 2, to);
                return;
            }

            bool side = head >= 0 && from[head].Frame == 2, behind = hairAt >= 0 && from[hairAt].Frame == 1;
            bool back = torso >= 0 && from[torso].Frame >= 20 && from[torso].Frame < 25;
            bool lying = Math.Abs(angle) > 60, low = torso >= 0 && from[torso].M.Y > -30 && !lying;
            Sort(from, side ? head : -1);
            limbs.Connect(from, head, side, head >= 0 && !side && !behind && !back && from[head].Frame != 3, lying);
            if (limbs.Lift.Count > 0) // 两手抱头：前臂和手画在头前面
            {
                foreach (int index in limbs.Lift) order.Remove(index);
                order.InsertRange(order.IndexOf(head), limbs.Lift);
            }

            top.Clear(); arms.Clear(); rest.Clear();
            foreach (int index in order)
            {
                Piece piece = from[index];
                Part part = Of(piece);
                Xf m = piece.M;
                float alpha = piece.Alpha;
                if (IsArm(part)) m = limbs.At[index];
                switch (part)
                {
                    case Part.Head when index != head: break;
                    case Part.Head:
                        int start = top.Count;
                        if (behind) top.Add(Make(Head, 2, m, alpha));
                        else if (side) top.Add(Make(Head, 1, m, alpha));
                        else if (piece.Frame == 3) // 趴着：原版只画后脑勺，这里闭着眼
                            Front(Xf.Rot(m.Angle, m.X, m.Y > -60 ? Math.Min(m.Y, -30) : m.Y) * new Xf(m.Flip, 0, 0, 1, 0, 0), alpha, swing, eyes < 0 ? 2 : eyes, 3);
                        else Front(m, alpha, swing, eyes, mouth);
                        if (!back) for (int i = start; i < top.Count; i++) rest.Add(top[i]);
                        break;
                    case Part.Skirt: rest.Add(Make(Skirt, back ? 2 : low ? 1 : 0, m, alpha)); break;
                    case Part.Torso:
                        float shear = (float)Math.Tan(Map(Lean, piece.Frame, 0) * Math.PI / 180);
                        rest.Add(Make(Torso, back ? 1 : 0, m * new Xf(1, 0, -shear, 1, 0, 0), alpha));
                        break;
                    case Part.Sleeve: Arm(back, Make(Sleeve, piece.Frame < 3 ? 0 : 1, m * SleeveTurn(piece.Frame), alpha)); break;
                    case Part.Cuff: Arm(back, Make(Cuff, 0, m, alpha)); break;
                    case Part.Hand:
                        Arm(back, Make(Hand, Map(HandFrame, piece.Frame, 1), m, alpha));
                        if (limbs.Forearms.TryGetValue(index, out Xf forearm)) Arm(back, Make(Sleeve, 2, forearm, alpha));
                        break;
                    case Part.Leg:
                        int frame = Math.Min(piece.Frame, 3);
                        if (!lying && m.Y > -90) // 站在地上时，鞋底不低于地面
                        {
                            float y = m.D * (SoleY[frame] + 14) + m.Y;
                            float sole = Math.Max(m.B * (SoleX[frame] - 10) + y, m.B * (SoleX[frame] + 20) + y);
                            m = m.Moved(0, -Math.Max(0, sole - 3));
                        }
                        rest.Add(Make(Leg, frame, m, alpha));
                        break;
                    case Part.Other: rest.Add(piece); break;
                }
            }

            if (back) to.AddRange(top); else to.AddRange(rest);
            if (torso >= 0)
            {
                float turn = Math.Abs(angle) < 40 ? 0 : angle - Math.Sign(angle) * 40;
                to.Add(Make(Tail, low ? 1 : 0, Xf.Rot(turn + 7 * swing, from[torso].M.X, from[torso].M.Y + (low ? -9 : 0)), from[torso].Alpha));
            }
            if (head >= 0) to.Add(LongHair(from[head], back || behind, lying, low, swing));
            if (back) // 背对镜头：头和长发在最前，盖住后背；尾巴在裙子前面
            {
                to.AddRange(rest);
                to.AddRange(arms);
            }
            if (!low) return;
            for (int i = 0; i < to.Count; i++) // 裙摆和鞋有厚度，坐下时整体抬高一点
            {
                Piece piece = to[i];
                if (Of(piece) == Part.Other && !IsOurs(piece.Symbol)) continue;
                piece.M = piece.M.Moved(0, -9);
                to[i] = piece;
            }
        }

        private static bool IsOurs(int s) => s == Head || s == Ahoge || s == Ear || s == Eyes || s == Mouth || s == Hair || s == Tail || s == Torso || s == Skirt
            || s == Sleeve || s == Cuff || s == Hand || s == Leg;

        private static bool IsArm(Part part) => part == Part.Sleeve || part == Part.Cuff || part == Part.Hand;

        private static Dictionary<int, int> MakeHands()
        {
            var map = new Dictionary<int, int>();
            int[][] frames =
            {
                new[] { 10, 11, 12, 13, 14, 15, 16, 19, 23, 44, 45, 46, 51, 59, 63 }, new[] { 2, 50 }, new[] { 0, 3, 4, 6, 7, 9, 31, 32, 34, 35, 47, 48, 53 },
                new[] { 1, 30, 33, 36, 37, 40, 41, 56, 60 }, new[] { 20, 21, 22, 24, 27, 29, 42, 43, 49, 55 }, new[] { 57, 58, 61, 62 }, new[] { 52, 54 }
            };
            for (int i = 0; i < frames.Length; i++) foreach (int frame in frames[i]) map[frame] = i;
            return map;
        }

        private static int Find(List<Piece> from, Part part)
        {
            for (int i = 0; i < from.Count; i++) if (Of(from[i]) == part) return i;
            return -1;
        }

        private void Arm(bool back, Piece piece) => (back ? arms : rest).Add(piece);

        /// <summary>调整前后顺序：手在袖口花边后面；侧面时（爬梯子）手臂在头后面。</summary>
        private void Sort(List<Piece> from, int sideHead)
        {
            order.Clear();
            for (int i = 0; i < from.Count; i++) order.Add(i);
            for (int i = 0; i < from.Count; i++)
            {
                if (Of(from[i]) != Part.Hand) continue;
                for (int j = i + 1; j < Math.Min(i + 6, from.Count); j++)
                {
                    if (Of(from[j]) != Part.Cuff) continue;
                    for (int k = i; k < j; k++) order[k] = k + 1;
                    order[j] = i;
                    break;
                }
            }
            if (sideHead < 0) return;
            int at = order.IndexOf(sideHead), kept = 0;
            front.Clear();
            for (int i = 0; i < at; i++)
            {
                Part part = Of(from[order[i]]);
                if (IsArm(part)) front.Add(order[i]);
                else order[kept++] = order[i];
            }
            order[kept++] = sideHead;
            foreach (int index in front) order[kept++] = index;
        }

        /// <summary>让手臂从肩膀到手连得上：我们的头比原版大，手臂要跟着往外挪，袖子也要够得到手。</summary>
        private sealed class Limbs
        {
            private static readonly HashSet<int> Calm = new HashSet<int> { Hash("snapto_neck"), Hash("snapto_headfx"), Hash("snapto_pivot"), Hash("snapto_chest") }; // 一直都在、但不是手里东西的部件

            internal readonly Dictionary<int, Xf> At = new Dictionary<int, Xf>(), Forearms = new Dictionary<int, Xf>();
            internal readonly List<int> Lift = new List<int>();
            private readonly List<int> sleeves = new List<int>(), cuffs = new List<int>(), hands = new List<int>();
            private readonly List<(double x, double y)> props = new List<(double, double)>();

            private static double Ease(double a, double b, double x)
            {
                x = Math.Min(1, Math.Max(0, (x - a) / (b - a)));
                return x * x * (3 - 2 * x);
            }

            private static double Far((double x, double y) p, (double x, double y) q) => Math.Sqrt((p.x - q.x) * (p.x - q.x) + (p.y - q.y) * (p.y - q.y));

            private static (double x, double y) Origin(Xf m) => (m.X, m.Y);

            /// <summary>贴着原版头部轮廓的点，往外挪到我们的头部轮廓上。away 是离头心多远，down 是头部坐标里的 y。</summary>
            private static (double x, double y) Around((double x, double y) p, Xf h, out double away, out double down)
            {
                double k = (double)h.A * h.D - (double)h.B * h.C, u = p.x - h.X, v = p.y - h.Y;
                double x = (h.D * u - h.C * v) / k, y = (h.A * v - h.B * u) / k, ex = (x - 3) / 68, ey = (y + 57) / 62;
                away = Math.Sqrt(ex * ex + ey * ey);
                double w = Ease(.35, 1, away) * (1 - Ease(1.6, 2.6, away)) * (1 - Ease(-20, 15, y));
                x += w * (13 + ex * 84 - x);
                y += w * (-71 + ey * 82 - y);
                down = y;
                return (h.A * x + h.C * y + h.X, h.B * x + h.D * y + h.Y);
            }

            internal void Connect(List<Piece> from, int head, bool side, bool front, bool lying)
            {
                At.Clear(); Forearms.Clear(); Lift.Clear(); sleeves.Clear(); cuffs.Clear(); hands.Clear(); props.Clear();
                for (int i = 0; i < from.Count; i++)
                {
                    Part part = Of(from[i]);
                    Xf m = from[i].M;
                    if (part == Part.Other && !Calm.Contains(from[i].Symbol)) props.Add(Origin(m));
                    if (!IsArm(part)) continue;
                    (part == Part.Sleeve ? sleeves : part == Part.Cuff ? cuffs : hands).Add(i);
                    At[i] = side ? m.Moved(Math.Sign(m.X) * (part == Part.Sleeve ? 14 : part == Part.Cuff ? 26 : 28), 0) : m; // 爬梯子：手往两边伸出来
                }
                foreach (int cuff in cuffs) Connect(from, cuff, head, front, lying);
            }

            private void Connect(List<Piece> from, int cuff, int head, bool front, bool lying)
            {
                (double x, double y) elbow = Origin(At[cuff]), wrist;
                int hand = -1, sleeve = -1;
                double best = 70;
                foreach (int i in hands) { double d = Far(Origin(At[i]), elbow); if (d < best || hand < 0 && d <= best) { best = d; hand = i; } }
                if (hand < 0) return;
                hands.Remove(hand);
                wrist = Origin(At[hand]);
                best = 60;
                foreach (int i in sleeves) { double d = Miss(At[i], elbow); if (d < best || sleeve < 0 && d <= best) { best = d; sleeve = i; } }
                if (sleeve >= 0) sleeves.Remove(sleeve);

                bool near = false;
                if (front && !Holding(wrist))
                {
                    elbow = Around(elbow, from[head].M, out _, out _);
                    wrist = Around(wrist, from[head].M, out double away, out double down);
                    near = away < 1.35 && down < -15;
                }
                double length = Far(elbow, wrist), ux = (wrist.x - elbow.x) / Math.Max(length, 1e-3), uy = (wrist.y - elbow.y) / Math.Max(length, 1e-3);
                double t = Ease(24, 34, length) * Math.Max(0, length - 17); // 前臂长的时候，袖口移到手腕那边，中间补一截袖子
                At[hand] = Put(At[hand], wrist.x, wrist.y);
                At[cuff] = Put(At[cuff], elbow.x + ux * t, elbow.y + uy * t);
                if (t > 4)
                {
                    double k = (t + 9) / 30;
                    Forearms[hand] = new Xf((float)uy, (float)-ux, (float)(ux * k), (float)(uy * k), (float)(elbow.x - ux * 5), (float)(elbow.y - uy * 5));
                }
                if (sleeve < 0) return;
                Xf m = At[sleeve];
                Reach(sleeve, from[sleeve].Frame, elbow);
                if (near && hand > head && !lying && elbow.y < m.Y - 5)
                {
                    if (cuff > head) Lift.Add(cuff);
                    Lift.Add(hand);
                }
            }

            private static Xf Put(Xf m, double x, double y) => new Xf(m.A, m.B, m.C, m.D, (float)x, (float)y);

            private static double Miss(Xf m, (double x, double y) elbow)
            {
                double n = Math.Sqrt((double)m.C * m.C + (double)m.D * m.D), l = Far(Origin(m), elbow);
                if (n == 0) n = 1;
                return Far((m.X + m.C / n * l, m.Y + m.D / n * l), elbow);
            }

            private bool Holding((double x, double y) wrist)
            {
                foreach ((double x, double y) prop in props) if (Far(prop, wrist) < 45) return true;
                return false;
            }

            /// <summary>袖子的末端没够到手肘时，转过去、拉长到手肘。</summary>
            private void Reach(int sleeve, int frame, (double x, double y) elbow)
            {
                Xf m = At[sleeve], z = m * SleeveTurn(frame);
                double l = frame < 3 ? 49 : 96;
                (double x, double y) tip = (z.C * l + z.X, z.D * l + z.Y), shoulder = Origin(m);
                double w = Ease(10, 22, Far(tip, elbow));
                if (w <= 0) return;
                double a = Math.Atan2(tip.y - m.Y, tip.x - m.X), turn = Math.Atan2(elbow.y - m.Y, elbow.x - m.X) - a;
                if (turn > Math.PI) turn -= 2 * Math.PI; else if (turn < -Math.PI) turn += 2 * Math.PI;
                double k = 1 + w * (Far(shoulder, elbow) / Math.Max(Far(shoulder, tip), 1e-3) - 1), degrees = a * 180 / Math.PI;
                Xf q = Xf.Rot(degrees + turn * w * 180 / Math.PI) * new Xf((float)k, 0, 0, 1, 0, 0) * (Xf.Rot(-degrees) * new Xf(m.A, m.B, m.C, m.D, 0, 0));
                At[sleeve] = new Xf(q.A, q.B, q.C, q.D, m.X, m.Y);
            }
        }

        private static Xf SleeveTurn(int frame) => Xf.Rot(frame == 0 ? 6 : frame == 2 ? -6 : 0);

        /// <summary>正面的头，从前到后：呆毛、嘴、眼、头、两只鳍耳。</summary>
        private void Front(Xf m, float alpha, float swing, int eyes, int mouth)
        {
            top.Add(Make(Ahoge, 0, m * Xf.Rot(6 * swing, -3.72f, -142.04f), alpha));
            if (mouth >= 0) top.Add(Make(Mouth, mouth, m, alpha));
            if (eyes >= 0) top.Add(Make(Eyes, eyes, m, alpha));
            top.Add(Make(Head, 0, m, alpha));
            top.Add(Make(Ear, 0, m * Xf.Rot(3 * swing, -81.84f, -52.76f), alpha));
            top.Add(Make(Ear, 1, m * Xf.Rot(-3 * swing, 88.04f, -51.52f), alpha));
        }

        private static Piece LongHair(Piece head, bool behind, bool lying, bool low, float swing)
        {
            if (head.Frame == 3 && head.M.Y > -60) return Make(Hair, 4, new Xf(-1, 0, 0, 1, head.M.X - 30, -3), head.Alpha); // 趴在地上，头发铺在背后
            float length = head.M.Y < -170 || lying ? 1 : Math.Max(.5f, Math.Min(1, (-head.M.Y - (low ? 20 : 10)) / 150));
            int frame = behind ? 3 : length > .87f ? 0 : length > .62f ? 1 : 2;
            if (behind) length = Math.Min(length, .6f);
            float t = head.M.Angle;
            float turn = Math.Abs(t) < 45 ? t * .45f : t - Math.Sign(t) * 24.75f; // 小角度只跟一半，大致往下垂
            return Make(Hair, frame, Xf.Rot(turn, head.M.X, head.M.Y) * new Xf(head.M.Flip, 0, -.03f * swing, length / HairLength[frame], 0, 0), head.Alpha);
        }

        /// <summary>侧躺睡觉：脸朝外，头枕在右边，腿微微蜷起。</summary>
        private static void Sleep(float x, float y, int eyes, int mouth, float breath, List<Piece> to)
        {
            var flip = new Xf(-1, 0, 0, 1, 0, 0);
            Xf head = Xf.Rot(76, -14, -70 - breath);
            void Add(int symbol, int frame, Xf m) => to.Add(Make(symbol, frame, m.Moved(x, y)));
            Add(Hand, 1, Xf.Rot(62, -60, -16));
            Add(Cuff, 0, Xf.Rot(58, -46, -26));
            Add(Sleeve, 0, Xf.Rot(30, -26, -66 - breath, .8f) * Xf.Rot(6));
            Add(Mouth, mouth, head);
            Add(Eyes, eyes, head);
            Add(Head, 3, head);
            Add(Skirt, 3, Xf.Rot(82, -98, -37 - breath * .5f));
            Add(Leg, 1, Xf.Rot(80, -108, -20) * flip);
            Add(Torso, 0, Xf.Rot(74, -98, -34 - breath * .5f));
            Add(Leg, 0, Xf.Rot(96, -108, -32) * flip);
            Add(Tail, 0, Xf.Rot(20 + 3 * breath, -104, -56));
            Add(Hair, 4, Xf.Rot(0, 34, -3));
        }
    }
}
