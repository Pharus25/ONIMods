using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using HarmonyLib;
using KMod;
using UnityEngine;

namespace AIDupeShot
{
    /// <summary>只在测试时临时装上的模组：读档，让 AI 小人按 game.py 给的步骤做动作，逐帧截图，然后退出游戏。</summary>
    public class Load : UserMod2 { }

    [HarmonyPatch(typeof(MainMenu), "OnSpawn")]
    static class OnMenu { static void Postfix() { if (Run.I == null) Run.Make(); } }

    [HarmonyPatch(typeof(Game), "OnSpawn")]
    static class OnGame { static void Postfix() { if (Run.I != null) Run.I.StartCoroutine(Run.I.Guard(Run.I.Play())); } }

    /// <summary>不让她自己找活干，不然会跟测试抢着走。</summary>
    [HarmonyPatch(typeof(ChoreConsumer), "FindNextChore")]
    static class NoChores
    {
        static bool Prefix(ChoreConsumer __instance, ref bool __result)
        {
            if (Run.Hold == null || __instance.gameObject != Run.Hold && __instance.gameObject != Run.Mate) return true;
            if (Run.Meeting != null) return true;  // 她和同伴正要拥抱、击掌，让他们自己来
            return __result = false;
        }
    }

    class Run : MonoBehaviour
    {
        internal static Run I;
        internal static GameObject Hold, Mate;
        /// <summary>她正在和同伴一起做的事，没有就是 null。</summary>
        internal static object Meeting
        {
            get
            {
                object social = Social, m = social == null ? null : AccessTools.Field(social.GetType(), "meeting").GetValue(social);
                return m == null || (bool)AccessTools.Property(m.GetType(), "Over").GetValue(m) ? null : m;
            }
        }
        static object Social { get { var t = Type.GetType("AIDupe.AIDupeController, AIDupe"); var c = AccessTools.Property(t, "Instance").GetValue(null); return c == null ? null : AccessTools.Property(t, "Social").GetValue(c); } }
        string[] cfg;
        MinionIdentity d;
        KBatchedAnimController k;
        Navigator nav;
        int home;
        Vector3 at;
        NavType stance = NavType.Floor;

        [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
        [DllImport("user32.dll")] static extern IntPtr FindWindow(string cls, string title);

        internal static void Make() { var g = new GameObject("AIDupeShot"); DontDestroyOnLoad(g); I = g.AddComponent<Run>(); I.StartCoroutine(I.Menu()); }
        static void Back() => SetWindowPos(FindWindow("UnityWndClass", "Oxygen Not Included"), (IntPtr)1, 0, 0, 0, 0, 0x13);  // 放到别的窗口后面
        static void Say(string s) => Debug.Log("[Shot] " + s);
        static WaitForSecondsRealtime Wait(float s) => new WaitForSecondsRealtime(s);
        static float Now => Time.realtimeSinceStartup;
        static float F(string s) => float.Parse(s, CultureInfo.InvariantCulture);

        IEnumerator Menu()
        {
            cfg = File.ReadAllLines(Environment.GetEnvironmentVariable("AIDUPE_SHOT"));  // 存档、截图文件夹，后面每行一个步骤
            Application.runInBackground = true;
            Screen.SetResolution(1280, 800, false);
            yield return Wait(2);
            string rename = cfg.FirstOrDefault(l => l.StartsWith("options "));
            if (rename != null) yield return Guarded(Options(rename.Substring(8)));
            if (cfg.Contains("offline")) ((System.Net.HttpListener)AccessTools.Field(Type.GetType("AIDupe.BridgeServer, AIDupe"), "listener").GetValue(null)).Stop();
            Back();
            LoadScreen.DoLoad(cfg[0]);
        }

        /// <summary>出了错记下来，接着往下做。</summary>
        static IEnumerator Guarded(IEnumerator e)
        {
            while (true)
            {
                try { if (!e.MoveNext()) yield break; }
                catch (Exception x) { Say("FAIL " + x); yield break; }
                yield return e.Current;
            }
        }

        static object Settings => AccessTools.Property(Type.GetType("AIDupe.ModSettings, AIDupe"), "Current").GetValue(null);
        static string DupeName => (string)AccessTools.Property(Settings.GetType(), "DupeName").GetValue(Settings);

        /// <summary>和玩家一样，从模组列表点开“选项”，截图，改名字，点确定，看设置有没有生效、有没有告诉大脑。</summary>
        IEnumerator Options(string name)
        {
            void check(string what, bool ok) => Say((ok ? "成功 " : "FAIL ") + what);
            string words(Component c) => string.Join("|", c.GetComponentsInChildren<TMPro.TMP_Text>(true).Select(t => t.text));
            check("默认名字是" + DupeName, DupeName == "大肥鱼");
            var menu = Util.KInstantiateUI(ScreenPrefabs.Instance.modsMenu.gameObject, MainMenu.Instance.transform.parent.gameObject, true); yield return Wait(2f);
            ScreenCapture.CaptureScreenshot($"{cfg[1]}/模组列表.png"); yield return Wait(.5f);
            var row = menu.GetComponentsInChildren<HierarchyReferences>(true).FirstOrDefault(r => words(r).Contains("AI Dupe"));
            Say("  这一行：" + (row == null ? "没找到" : words(row) + "；按钮 " + string.Join("、", row.GetComponentsInChildren<KButton>(true).Select(b => b.name))));
            var open = row?.GetComponentsInChildren<KButton>(true).FirstOrDefault(b => b.name == "ModSettingsButton"); check("模组列表里有“选项”按钮", open != null); if (open == null) yield break;
            var before = new HashSet<KButton>(FindObjectsOfType<KButton>()); var tips = new HashSet<ToolTip>(FindObjectsOfType<ToolTip>()); open.SignalClick(KKeyCode.Mouse0); yield return Wait(1.5f);
            var fresh = FindObjectsOfType<KButton>().Where(b => !before.Contains(b)).ToList(); Say("  配置界面的按钮：" + string.Join("、", fresh.Select(b => b.name + "=" + words(b))));
            var fields = FindObjectsOfType<TMPro.TMP_InputField>().Where(f => f.text == "大肥鱼").ToList(); check("名字输入框里是大肥鱼", fields.Count == 1); if (fields.Count != 1) yield break;
            var scroll = fields[0].GetComponentInParent<UnityEngine.UI.ScrollRect>();
            foreach (var t in FindObjectsOfType<ToolTip>().Where(t => !tips.Contains(t))) Say($"  悬浮文字 {t.transform.parent.name}/{t.name}：“{(t.multiStringCount > 0 ? t.GetMultiString(0).Replace("\n", "|") : "")}”");
            for (int i = 0; i <= 1; i++) { if (scroll != null) scroll.verticalNormalizedPosition = 1f - i; yield return Wait(.4f); ScreenCapture.CaptureScreenshot($"{cfg[1]}/配置{i}.png"); yield return Wait(.3f); }
            fields[0].text = name; fields[0].onEndEdit.Invoke(name); yield return Wait(.3f);
            var ok1 = fresh.FirstOrDefault(b => b.name.ToLowerInvariant() == "ok"); check("有确定按钮", ok1 != null); if (ok1 == null) yield break;
            ok1.SignalClick(KKeyCode.Mouse0); yield return Wait(1f);
            check("点确定后马上生效：" + DupeName, DupeName == name);
            string file = Path.Combine(KMod.Manager.GetDirectory(), "config/AIDupe/config.json"); check("存进了 " + file, File.Exists(file) && File.ReadAllText(file).Contains(name));
            if (File.Exists(file)) Say("  " + File.ReadAllText(file).Replace("\r", "").Replace("\n", " "));
            var link = Newtonsoft.Json.Linq.JObject.Parse(File.ReadAllText(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".ai-dupe/connection.json")));
            using (var web = new System.Net.WebClient { Encoding = System.Text.Encoding.UTF8 }) { web.Headers["X-AIDupe-Token"] = (string)link["token"]; string reply = web.DownloadString($"http://127.0.0.1:{link["port"]}/events?after=-1&wait=0"); check("设置告诉了大脑：" + reply, reply.Contains("\"dailyLimit\":300")); }
            Destroy(menu); yield return Wait(.5f);
        }

        /// <summary>出错也要退出游戏，game.py 才能还原设置。</summary>
        internal IEnumerator Guard(IEnumerator e)
        {
            var stack = new Stack<IEnumerator>();
            stack.Push(e);
            while (stack.Count > 0)
            {
                object c = null; bool more;
                try { more = stack.Peek().MoveNext(); if (more) c = stack.Peek().Current; }
                catch (Exception x) { Say("FAIL " + x); break; }
                if (!more) { stack.Pop(); continue; }
                if (c is IEnumerator inner && !(c is CustomYieldInstruction)) { stack.Push(inner); continue; }
                yield return c;
            }
            if (loading) { loading = false; yield break; }  // 读完档再从下一步继续
            PutBack();
            Say("done");
            yield return Wait(1);
            App.Quit();
        }

        int next = 2;  // 下一个步骤在 cfg 的第几行
        bool loading;
        string NearSave(string name) => Path.Combine(Path.GetDirectoryName(cfg[0]), name);  // 写绝对路径也行；写名字就放在临时存档旁边，测完一起删

        string memory; byte[] before; bool hadCopies;
        string Copies => Path.Combine(Path.GetDirectoryName(memory), "saves");
        /// <summary>把她原来的记忆放回去，删掉测试留下的备份。</summary>
        void PutBack()
        {
            if (memory == null) return;
            if (before == null) File.Delete(memory); else File.WriteAllBytes(memory, before);
            if (!hadCopies && Directory.Exists(Copies)) Directory.Delete(Copies, true);
        }

        internal IEnumerator Play()
        {
            yield return Wait(3);
            Back();
            SaveGame.Instance.AutoSaveCycleInterval = 0;
            d = Components.LiveMinionIdentities.Items.FirstOrDefault(m => m.GetComponent<KPrefabID>().Tags.Any(t => t.Name != null && t.Name.StartsWith("AiDupe_")));
            if (d == null) { Say("FAIL 存档里没有 AI 小人"); yield break; }
            k = d.GetComponent<KBatchedAnimController>(); nav = d.GetComponent<Navigator>();
            foreach (var c in FindObjectsOfType<ConfirmDialogScreen>()) c.Deactivate();
            yield return Wait(.5f);
            DebugHandler.ToggleScreenshotMode();
            while (SpeedControlScreen.Instance.IsPaused) SpeedControlScreen.Instance.Unpause(false);
            foreach (var m in Components.LiveMinionIdentities.Items) { m.GetComponent<Brain>().Suspend("shot"); m.GetComponent<ChoreDriver>().StopChore(); }
            Hold = d.gameObject;
            foreach (var m in Components.LiveMinionIdentities.Items) m.GetSMI<ScaldingMonitor.Instance>()?.StopSM("shot");
            home = Grid.PosToCell(d); at = Grid.CellToPosCBC(home, Grid.SceneLayer.Move);
            for (; next < cfg.Length && !loading; next++) if (cfg[next].Trim() != "") { Say("> " + cfg[next]); yield return Step(cfg[next].Split((char[])null, StringSplitOptions.RemoveEmptyEntries)); }
        }

        int Cell(string x, string y) => Grid.OffsetCell(home, int.Parse(x), int.Parse(y));
        void Heal()
        {
            Comfort(d); if (Mate != null) Comfort(Mate.GetComponent<MinionIdentity>());
        }
        /// <summary>血、体温、呼吸、饱腹都保持舒服，测试存档里又热又饿。</summary>
        static void Comfort(MinionIdentity m, bool all = false)
        {
            var hp = m.GetComponent<Health>(); hp.hitPoints = hp.maxHitPoints; if (Mate == null && !all) return;
            var a = Db.Get().Amounts; m.GetComponent<PrimaryElement>().Temperature = 310.15f; foreach (var t in new[] { a.Breath, a.Calories, a.Stamina }) { var v = t.Lookup(m.gameObject); if (v != null) v.value = v.GetMax(); }
            foreach (var t in new[] { a.Stress, a.Bladder }) { var v = t.Lookup(m.gameObject); if (v != null) v.value = 0; }
        }
        /// <summary>跳到别的格子时人物的位置到最后才变，身体是动作自己挪过去的，所以镜头对着头的位置。</summary>
        float zoom = 2.3f;
        void Look()
        {
            Vector3 p = d.transform.GetPosition() + Vector3.up * .8f;
            if (nav.IsMoving()) { Vector3 h = k.GetSymbolTransform("snapto_headfx", out bool seen).GetColumn(3); if (seen) p = new Vector3(h.x, h.y - .3f, p.z); }
            CameraController.Instance.SnapTo(p, zoom);
        }

        IEnumerator Step(string[] s)
        {
            switch (s[0])
            {
                case "clear":  // clear x0 x1 y0 y1：挖空一片，没探明的也照亮
                    for (int x = int.Parse(s[1]); x <= int.Parse(s[2]); x++) for (int y = int.Parse(s[3]); y <= int.Parse(s[4]); y++) { int c = Grid.OffsetCell(home, x, y); Grid.Reveal(c); if (Grid.Solid[c] && !Grid.Foundation[c]) SimMessages.Dig(c); }
                    yield return Wait(.5f); break;
                case "column":  // column Ladder x y0 y1：挖空后造一列梯子（Ladder）或滑杆（FirePole）
                    var def = Assets.GetBuildingDef(s[1]);
                    for (int y = int.Parse(s[3]); y <= int.Parse(s[4]) + 1; y++) { int c = Grid.OffsetCell(home, int.Parse(s[2]), y); if (Grid.Solid[c] && !Grid.Foundation[c]) SimMessages.Dig(c); }  // 顶上多挖一格放头
                    yield return Wait(.5f);
                    for (int y = int.Parse(s[3]); y <= int.Parse(s[4]); y++) { int c = Grid.OffsetCell(home, int.Parse(s[2]), y); if (!Grid.Foundation[c]) def.Build(c, Orientation.Neutral, null, def.DefaultElements(), 293f, false); }
                    yield return Wait(1f); d.transform.SetPosition(at); nav.SetCurrentNavType(NavType.Floor); break;
                case "beside":  // beside x：让别的小人站到旁边（从 x 起每隔 2 格一个），比较颜色和大小
                    int bx = int.Parse(s[1]);
                    foreach (var m in Components.LiveMinionIdentities.Items)
                    {
                        var mk = m.GetComponent<KBatchedAnimController>();
                        if (m == d) continue;
                        m.transform.SetPosition(Grid.CellToPosCBC(Grid.OffsetCell(home, bx, 0), Grid.SceneLayer.Move)); m.GetComponent<Navigator>().SetCurrentNavType(NavType.Floor); bx += 2;
                        mk.Play("idle_default", KAnim.PlayMode.Loop);
                    }
                    break;
                case "options": break; // options 名字：读档前在主菜单里做，见 Options()
                case "called":  // called 名字：看她现在是不是叫这个
                    Say((d.GetProperName() == s[1] ? "成功 " : "FAIL ") + "她现在叫 " + d.GetProperName()); break;
                case "ui":  // ui 标签：打开优先级和技能界面，各截一张看头像和全身像
                    DebugHandler.ToggleScreenshotMode(); foreach (var u in FindObjectsOfType<KCanvasScaler>()) u.SetUserScale(.6f);  // 缩小界面，不然左边的头像在画面外
                    yield return Wait(.5f); ManagementMenu.Instance.TogglePriorities(); yield return Wait(1.5f); ScreenCapture.CaptureScreenshot($"{cfg[1]}/{s[1]}_000.png"); yield return Wait(.5f);
                    ManagementMenu.Instance.CloseAll(); ManagementMenu.Instance.OpenSkills(d); yield return Wait(1.5f);
                    for (int i = 1; i <= 8; i++)  // 多拍几张，看眨眼
                    {
                        foreach (var u in FindObjectsOfType<FullBodyUIMinionWidget>()) { var an = u.animController.GetCurrentAnim(); Say($"  全身像 {i} {an.animFile.name}.{an.name} 第 {u.animController.currentFrame} 帧"); }
                        ScreenCapture.CaptureScreenshot($"{cfg[1]}/{s[1]}_{i:000}.png"); yield return Wait(.4f);
                    }
                    ManagementMenu.Instance.CloseAll(); DebugHandler.ToggleScreenshotMode(); yield return Wait(.5f); break;
                case "scale":  // scale 1.5：改游戏的界面缩放（1 是 100%），看输入框和气泡会不会跟着变
                    foreach (var u in FindObjectsOfType<KCanvasScaler>()) u.SetUserScale(F(s[1])); yield return Wait(.5f); break;
                case "tint": k.TintColour = new Color(F(s[1]), F(s[2]), F(s[3])); break;  // tint r g b：在现在的颜色上再染暗，试颜色用
                case "tile":  // tile x0 x1 y0 y1：铺一片砖，用来搭平台
                    var brick = Assets.GetBuildingDef("Tile");
                    for (int x = int.Parse(s[1]); x <= int.Parse(s[2]); x++) for (int y = int.Parse(s[3]); y <= int.Parse(s[4]); y++) { int c = Grid.OffsetCell(home, x, y); if (!Grid.Solid[c]) brick.Build(c, Orientation.Neutral, null, brick.DefaultElements(), 293f, false); }
                    yield return Wait(1f); break;
                case "air":  // air x0 x1 y0 y1：换成凉快的氧气，把测试存档里的热气赶走
                    for (int x = int.Parse(s[1]); x <= int.Parse(s[2]); x++) for (int y = int.Parse(s[3]); y <= int.Parse(s[4]); y++) { int c = Grid.OffsetCell(home, x, y); if (!Grid.Solid[c]) SimMessages.ReplaceElement(c, SimHashes.Oxygen, CellEventLogger.Instance.DebugTool, 1.8f, 295f); }
                    yield return Wait(.5f); break;
                case "pool": zoom = 4.5f;  // 镜头太近时游戏会把液体画成一片黑
                    // pool x0 x1 y0 y1：灌满水，顺便让她学会游泳。池底和两边自动砌上不传热的中子物质，不然水会被测试存档烫开
                    for (int x = int.Parse(s[1]) - 1; x <= int.Parse(s[2]) + 1; x++) for (int y = int.Parse(s[3]) - 1; y <= int.Parse(s[4]); y++) if (y < int.Parse(s[3]) || x < int.Parse(s[1]) || x > int.Parse(s[2])) SimMessages.ReplaceElement(Grid.OffsetCell(home, x, y), SimHashes.Unobtanium, CellEventLogger.Instance.DebugTool, 1000f, 295f);
                    yield return Wait(.5f);
                    for (int x = int.Parse(s[1]); x <= int.Parse(s[2]); x++) for (int y = int.Parse(s[3]); y <= int.Parse(s[4]); y++) SimMessages.ReplaceElement(Grid.OffsetCell(home, x, y), SimHashes.Water, CellEventLogger.Instance.DebugTool, 1000f, 300f);
                    foreach (var sk in Db.Get().Skills.resources.Where(q => q.perks.Any(p => p.Id.Contains("Swim")))) { Say("  学会 " + sk.Id); d.GetComponent<MinionResume>().MasterSkill(sk.Id); }
                    yield return Wait(1f); for (int y = int.Parse(s[4]) + 1; y >= int.Parse(s[3]) - 1; y--) { int c = Grid.OffsetCell(home, int.Parse(s[1]) + 1, y); Say($"  池子 y={y} {Grid.Element[c].id} {Grid.Mass[c]:0} 千克 {Grid.Temperature[c] - 273:0} 度"); }
                    break;
                case "tube": Tube(s.Skip(1).Select(int.Parse).ToArray()); yield return Wait(2f); Say($"  管道有 {tubes.Count(g => g != null)} / {tubes.Count} 段，{tubes.Count(g => g != null && Grid.HasTube[Grid.PosToCell(g)])} 段能走"); break;  // tube x y x y …：沿着这些拐点铺一条运输管道
                case "in":  // in Tube x y：直接放进管道（Tube）或水里（Swim），之后的 clip 也在这里拍
                    stance = (NavType)Enum.Parse(typeof(NavType), s[1]); at = Grid.CellToPosCBC(Cell(s[2], s[3]), Grid.SceneLayer.Move); d.transform.SetPosition(at); nav.SetCurrentNavType(stance); yield return Wait(1f); break;
                case "suit": yield return Suit(s.Length > 1 ? s[1] : null, s.Length > 2 ? s[2] : null); yield return Wait(.5f); break;  // suit Atmo_Suit：换上这件（Jet_Suit、Oxygen_Mask），后面不写就只脱；铅服要眼冒金星 DLC，没有时用 suit Atmo_Suit Lead_Suit 只看贴图
                case "helmet": AccessTools.Method(typeof(HelmetController), s[1] + "Helmet").Invoke(d.GetEquipment().GetSlot(Db.Get().AssignableSlots.Suit).assignable.GetComponent<HelmetController>(), null); break;  // helmet Hide、helmet Show：摘下、戴上头盔（游戏在管道里和缓气时会这么做）
                case "save": SaveLoader.Instance.Save(NearSave(s[1]), false, false); Say("  存好了 " + File.Exists(NearSave(s[1])) + "，她身上的标签 " + string.Join(" ", d.GetComponent<KPrefabID>().Tags.Select(t => t.Name).Where(t => t != null && t.StartsWith("AiDupe")))); break;  // save 路径.sav：存一份，再用环境变量 AIDUPE_SAVE 读它，检查读档后的样子（路径里不能有空格）
                case "load": loading = true; LoadScreen.DoLoad(NearSave(s[1])); break;  // load 路径.sav：读这份存档，再接着做后面的步骤
                case "offline": break;  // offline：不让大脑连上，免得它在测试时也写记忆，在 Menu() 里处理
                case "memory":  // memory 文字：把她的记忆换成这一条，测完会放回原来的
                    if (memory == null) { string id = d.GetComponent<KPrefabID>().Tags.Select(t => t.Name).First(t => t != null && t.StartsWith("AiDupe_")).Substring(7); memory = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".ai-dupe", "dupes", id, "memory.json"); before = File.Exists(memory) ? File.ReadAllBytes(memory) : null; hadCopies = Directory.Exists(Copies); }
                    File.WriteAllText(memory, "{\"goal\":\"\",\"session\":{\"id\":\"test\",\"turns\":1},\"memories\":[{\"cycle\":1,\"importance\":3,\"text\":\"" + s[1] + "\"}]}"); break;
                case "recalls":  // recalls 文字 same|new：看她现在记得的是不是这一条，会话是接着用（same）还是换新的（new）
                    string now = File.ReadAllText(memory); bool same = now.Contains("\"test\""); Say((now.Contains("\"" + s[1] + "\"") && same == (s[2] == "same") ? "  成功 记得" : "FAIL 不对，应该记得") + s[1] + "，会话" + (same ? "没变" : "换新的") + "，记忆标签还在 " + d.GetComponent<KPrefabID>().Tags.Any(t => t.Name != null && t.Name.StartsWith("AiDupeMemory"))); break;
                case "fall": yield return Fall(s[1], Cell(s[2], s[3])); break;  // fall 标签 x y：放到半空中，让她自己掉下来
                case "stance": stance = (NavType)Enum.Parse(typeof(NavType), s[1]); break;  // 之后的 dig、build、clip 用这种站法：Floor、Ladder、Pole；放进水里或管道里用 in
                case "go": yield return Go(s[1], Cell(s[2], s[3])); break;  // go 标签 x y：自己走过去
                case "wait": yield return Film(s[1], F(s[2]), null); break;  // wait 标签 秒
                case "together": yield return Together(s[1], s[2], float.Parse(s[3], CultureInfo.InvariantCulture), s.Length > 4 ? s[4] : "0"); break;  // together 标签 Hug|HighFive|FistBump|chat|work x 秒：同伴站在 x，和她一起做；chat、work 是等她聊开心、干完活自己做；秒大于 0 时中途打断同伴
                case "clip": yield return Clip(s[1], Assets.GetAnim(s[2] + "_kanim"), s[3], F(s[4])); break;  // clip 标签 anim_文件 动作 秒：摆拍，循环播放
                case "work": yield return Work(s[1], s[2], F(s[3])); break;  // work 标签 建筑编号 秒：造一台机器让她去操作；一台机器有几种工作时写成 建筑编号:工作的类名
                case "dig": case "build": yield return Aim(s[1], int.Parse(s[2]), int.Parse(s[3]), s[0] == "build", F(s[4])); break;  // dig 标签 dx dy 秒：站着不动，用工具枪对着旁边的格子
                case "switch": yield return Switch(); break;  // switch：她在挖砂岩时，叫她去拆旁边的砖，看会不会换、换完会不会回去
                case "own": yield return Own(); break;  // own：她自己找活、接连做、被取消、改主意、关掉开关、收野生作物、收拾地上的东西
                case "explore": yield return Explore(); break;  // explore：她没活时出门探索、自己闲得出门、被活和休息打断、不去危险的地方、关掉开关
                case "stranded": yield return Stranded(); break;  // stranded：路断一会儿不算，满 15 秒才求救，被困时不出门，路通了自己走回家
                case "places": yield return Places(); break;  // places：去过的地方记得住，离开后变了不知道，再去看到才更新，几天内不重复去
                case "remembers":  // remembers 文字 yes|no：她现在记得的地方里有没有这个词，配合 save、load 用
                    string known = PlacesText(); Say((known.Contains(s[1]) == (s[2] == "yes") ? "  成功 " : "FAIL ") + "去过的地方：" + known); break;
                case "forget": Forget(Explorer()); AccessTools.Method(PlacesOf(Explorer()).GetType(), "Save").Invoke(PlacesOf(Explorer()), null); break;  // forget：忘掉去过的地方
                case "suits": yield return Suits(); break;  // suits：有可用的太空服时穿上去更危险的地方，没有就只去安全的；太热不去，氧气不多就回来，叫停后会还掉
                case "builds": yield return Builds(); break;  // builds：她自己造梯子、灯、床、餐桌、装饰，被取消，不重复造
                case "order": yield return Pending(s.Length > 1 ? s[1] : "挖"); break;  // order [造|问]：自己下一张单（造是同意以后的蓝图，问是还没答复）但不去做，再关掉开关，接着用 save、load
                case "noorder": yield return NoPending(); break;  // noorder：读档后，她的单已经收走，开关还是关着，再点打印舱的按钮打开
                case "see": See(s[1]); break;  // see 标签：记下这一刻告诉插件的位置和看得见的东西
                case "rest": yield return Rest(); break;  // rest：给她几格砂岩去挖，挖到一半叫她休息，看会不会停、到时间会不会接着挖
                case "chat": yield return Chat(s[1], string.Join(" ", s.Skip(2))); break;  // chat 标签 要说的话：选中她，点“说话”，打字发送，等她回答
                default: Say("FAIL 不认识的步骤 " + s[0]); break;
            }
        }

        /// <summary>每 0.05 秒截一张，换动作时记到日志里。each 返回 false 就停。</summary>
        IEnumerator Film(string tag, float max, Func<bool> each, bool follow = true)
        {
            float a = Now; string last = ""; int n = 0;
            while (Now - a < max)
            {
                Heal();
                if (each != null && !each()) break;
                var an = k.GetCurrentAnim(); string id = an.animFile.name + "." + an.name + " " + an.numFrames;
                if (id != last) Say($"  {tag} {n} {id}");
                last = id;
                if (follow) Look();
                yield return null;
                ScreenCapture.CaptureScreenshot($"{cfg[1]}/{tag}_{n++:000}.png");
                float next = Now + .05f;
                while (Now < next) { if (each != null && !each()) break; yield return null; }
            }
            Say($"  {tag} 共 {n} 张，光照 {Grid.LightIntensity[Grid.PosToCell(d)]} 勒克斯");
        }

        void Fill(int c, SimHashes e, float kg) => SimMessages.ReplaceElement(c, e, CellEventLogger.Instance.DebugTool, kg, 295f);

        /// <summary>围一间密闭的凉房间，里面 x -6..3、y 0..top，把她放进去，恢复她自己的行动。</summary>
        IEnumerator Room(SimHashes wall, int top)
        {
            // 测试存档很热，建筑也多。找一块没有建筑的地方，用凉的砂岩围一间房，右边墙里是铜矿，再往右藏一格水。
            var around = Enumerable.Range(-9, 24).SelectMany(x => Enumerable.Range(-4, 14).Select(y => new CellOffset(x, y))).ToArray();
            bool empty(int at) => around.All(o => { int c = Grid.OffsetCell(at, o); return Grid.IsValidCell(c) && Grid.WorldIdx[c] == Grid.WorldIdx[home] && !Grid.Foundation[c] && Grid.Element[c].hardness < 255 && Grid.Objects[c, (int)ObjectLayer.Building] == null && Grid.Objects[c, (int)ObjectLayer.Plants] == null; });
            home = Enumerable.Range(-60, 121).SelectMany(x => Enumerable.Range(-40, 81).Select(y => new CellOffset(x, y))).OrderBy(o => Math.Abs(o.x) + Math.Abs(o.y)).Select(o => Grid.OffsetCell(home, o)).First(empty);
            foreach (var o in around) Grid.Reveal(Grid.OffsetCell(home, o));
            for (int x = -9; x <= 14; x++) for (int y = -4; y <= 9; y++)
            {
                int c = Grid.OffsetCell(home, x, y); if (Grid.Foundation[c]) continue;
                bool room = x >= -6 && x <= 3 && y >= 0 && y <= top;
                Fill(c, room ? SimHashes.Oxygen : x == 8 && y == 2 ? SimHashes.Water : x >= 4 && x <= 6 && y >= 0 && y <= top ? wall : SimHashes.SandStone, room ? 1.8f : 1000f);
            }
            yield return Wait(.5f); d.transform.SetPosition(Grid.CellToPosCBC(home, Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor);
            yield return Wait(1f); Hold = null; d.GetComponent<Brain>().Resume("shot"); yield return Wait(1f);
        }

        /// <summary>她自己造东西：床、餐桌、梯子、灯、装饰，被取消、不重复造。</summary>
        IEnumerator Builds()
        {
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>();
            Dictionary<string, int> own() => ((IEnumerable<Newtonsoft.Json.Linq.JToken>)((Newtonsoft.Json.Linq.JObject)AccessTools.Method(type, "Describe").Invoke(body, new object[] { false }))["options"]).Where(o => o["own"] != null && ((string)o["what"]).StartsWith("造")).ToDictionary(o => (string)o["what"], o => (int)o["id"]);
            string intent() { var i = AccessTools.Field(type, "intent").GetValue(body); return i == null ? null : (string)AccessTools.Field(i.GetType(), "Label").GetValue(i); }
            void choose(int id) => AccessTools.Method(type, "Choose").Invoke(body, new object[] { id, false });
            void newDay() => AccessTools.Field(Type.GetType("AIDupe.AiIdeas, AIDupe"), "cycle").SetValue(AccessTools.Field(type, "ideas").GetValue(body), -1);
            string label(string id) => "造" + STRINGS.UI.StripLinkFormatting(Assets.GetBuildingDef(id).Name);
            List<GameObject> plans() => Components.Prioritizables.Items.Where(p => p != null && p.HasTag("AiDupeOrder") && p.GetComponent<BuildingUnderConstruction>() != null).Select(p => p.gameObject).ToList();
            List<GameObject> built(string id) => Components.BuildingCompletes.Items.Where(b => b != null && b.Def.PrefabID == id && Grid.GetCellDistance(home, Grid.PosToCell(b.gameObject)) < 20).Select(b => b.gameObject).ToList();
            void check(string what, bool ok) => Say((ok ? "  成功 " : "FAIL ") + what);
            IEnumerator until(Func<bool> ok, float max) { for (float a = Now; Now - a < max && !ok();) { Heal(); yield return null; } }
            GameObject put(string id, int x, int y) { var def = Assets.GetBuildingDef(id); return def.Build(Grid.OffsetCell(home, x, y), Orientation.Neutral, null, def.DefaultElements(), 293f, false); }
            void drop(SimHashes e, int x, float kg) => ElementLoader.FindElementByHash(e).substance.SpawnResource(Grid.CellToPosCCC(Grid.OffsetCell(home, x, 0), Grid.SceneLayer.Ore), kg, 295f, byte.MaxValue, 0);
            string asking() => (string)AccessTools.Property(type, "Asking").GetValue(body); object request() => AccessTools.Field(type, "request").GetValue(body);
            int ghosts() => UnityEngine.Object.FindObjectsOfType<BuildingPreview>().Length; void answer(bool yes) => AccessTools.Method(type, "Answer").Invoke(body, new object[] { yes }); string hear(string words) => (string)AccessTools.Method(type, "Hear").Invoke(body, new object[] { words });
            KButton button(string text) => UnityEngine.Object.FindObjectsOfType<KButton>().FirstOrDefault(b => b.GetComponentsInChildren<LocText>().Any(t => t.text == text));
            IEnumerator approved(int id) { choose(id); yield return Wait(.2f); answer(true); yield return until(() => plans().Count > 0, 3f); }
            IEnumerator make(string id, float max, string how = null)
            {
                var all = own(); if (!all.TryGetValue(label(id), out int n)) { Say("FAIL 没想到要" + label(id) + "，想到的是：" + string.Join("、", all.Keys)); yield break; }
                int most = 0, before = built(id).Count; bool carried = false, worked = false; choose(n);
                yield return Wait(1f); check(label(id) + "：先问，没放蓝图", asking() == label(id) && plans().Count == 0 && intent() == null && ghosts() == (id == "Ladder" ? 5 : 1)); check(label(id) + "：等答复时不提别的", own().Count == 0);
                if (how == "按钮")
                {
                    DebugHandler.ToggleScreenshotMode(); var note = (Notification)AccessTools.Field(request().GetType(), "notification").GetValue(request()); at = Grid.CellToPosCBC(Grid.OffsetCell(home, 0, 3), Grid.SceneLayer.Move); Look(); yield return Wait(.7f); ScreenCapture.CaptureScreenshot($"{cfg[1]}/虚影.png"); yield return Wait(.4f); check("有通知：" + note.titleText, note.Notifier != null); note.customClickCallback(null); yield return Wait(2f); { var idea0 = AccessTools.Field(request().GetType(), "Idea").GetValue(request()); var p = Camera.main.WorldToScreenPoint(Grid.CellToPosCCC((int)AccessTools.Field(idea0.GetType(), "Cell").GetValue(idea0), Grid.SceneLayer.Move)); var cs = GameScreenManager.Instance.ssOverlayCanvas; Say($"  屏幕 {Screen.width}x{Screen.height}，界面缩放 {cs.GetComponent<KCanvasScaler>().GetCanvasScale():0.00}、{cs.GetComponent<Canvas>().scaleFactor:0.00}，镜头 {Camera.main.orthographicSize:0.0}（正交 {Camera.main.orthographic}），想造的地方在 {p.x:0},{p.y:0}"); }
                    ScreenCapture.CaptureScreenshot($"{cfg[1]}/问能不能造.png"); yield return Wait(.4f); var yes = button("同意" + label(id)); check("点通知后菜单里有两个按钮", yes != null && button("不同意") != null); yes?.SignalClick(KKeyCode.Mouse0); yield return Wait(.2f); check("答复后按钮没了", button("不同意") == null);
                    SelectTool.Instance.Select(null); DebugHandler.ToggleScreenshotMode();
                }
                else if (how == "说话") { hear("可以"); yield return Wait(.3f); check("说“可以”不算同意", asking() == label(id) && plans().Count == 0); check("说“同意！”就算", hear("同意！") == null && asking() == null); }
                else answer(true);
                float a = Now;
                yield return until(() => { most = Math.Max(most, plans().Count); var c = driver.GetCurrentChore(); carried |= c is FetchAreaChore; worked |= c?.choreType.Id == "Build"; return intent() == null; }, max);
                Say($"  {label(id)}：{before} → {built(id).Count} 件，用了 {Now - a:0} 秒，位置 {string.Join("、", built(id).Select(b => { var p = Grid.CellToXY(Grid.PosToCell(b)) - Grid.CellToXY(home); return p.x + "," + p.y; }))}");
                check(label(id) + "：自己运料、动手造好", built(id).Count > before && carried && worked && intent() == null); check(label(id) + "：一次一张蓝图，没有留下", most == 1 && plans().Count == 0 && ghosts() == 0);
            }

            foreach (string id in new[] { "Bed", "DiningTable", "Ladder", "FloorLamp", "CeilingLight", "CrownMoulding", "CornerMoulding", "SmallSculpture" }) foreach (var item in Db.Get().TechItems.resources.Where(t => t.Id == id)) if (!item.IsComplete()) Research.Instance.Get(item.ParentTech).Purchased();
            foreach (var b in Components.BuildingCompletes.Items.Where(b => b != null && (b.HasTag(RoomConstraints.ConstraintTags.BedType) || b.HasTag(RoomConstraints.ConstraintTags.DiningTableType))).ToList()) Util.KDestroyGameObject(b.gameObject);  // 只是测试用的存档副本
            newDay(); yield return Room(SimHashes.SandStone, 7);
            var plan0 = d.GetComponent<Schedulable>().GetSchedule(); bool workTime() => d.GetComponent<Schedulable>().IsAllowed(Db.Get().ScheduleBlockTypes.Work);
            Say($"  工作时间 {workTime()}，红色警报 {d.GetMyWorld().IsRedAlert()}，准许造 {d.GetComponent<ChoreConsumer>().IsPermittedOrEnabled(Db.Get().ChoreTypes.Build, null)}，一天过了 {GameClock.Instance.GetCurrentCycleAsPercentage():P0}");
            if (!workTime()) { check("不是工作时间，不想造东西", own().Count == 0); }
            for (int i = 0; i < 24; i++) plan0.SetBlockGroup(i, Db.Get().ScheduleGroups.Worktime);  // 测试要跑一阵，全天都算工作时间
            check("现在是工作时间", workTime());
            for (int x = 1; x <= 3; x++) for (int y = 0; y <= 3; y++) Fill(Grid.OffsetCell(home, x, y), SimHashes.SandStone, 1000f);  // 右边一座 4 格高的台子，跳不上去
            for (int x = 4; x <= 6; x++) for (int y = 0; y <= 7; y++) Fill(Grid.OffsetCell(home, x, y), SimHashes.SandStone, 1000f);
            yield return Wait(1f); int ledge = Grid.OffsetCell(home, 2, 4); check("台子现在上不去", !nav.CanReach(ledge));
            var none = own(); check("身边没有材料，不想造东西", none.Count == 0); if (none.Count > 0) Say("  想到：" + string.Join("、", none.Keys));
            drop(SimHashes.SandStone, -5, 20000f); drop(SimHashes.Cuprite, -4, 20000f); yield return Wait(2f);
            Say("  想造：" + string.Join("、", own().Keys)); check("没有电线时不装灯", !own().ContainsKey(label("FloorLamp")) && !own().ContainsKey(label("CeilingLight"))); check("没有人造的地板和天花板，不添装饰", !own().Keys.Any(k => k == label("CrownMoulding") || k == label("CornerMoulding") || k == label("SmallSculpture")));

            int day = GameClock.Instance.GetCycle(); yield return make("Ladder", 120f, "按钮"); check("接好梯子就上得去了，而且不再想接", nav.CanReach(ledge) && !own().ContainsKey(label("Ladder")));
            var wire = put("Wire", -2, 0); yield return Wait(1f); string lamp = own().ContainsKey(label("FloorLamp")) ? "FloorLamp" : "CeilingLight"; yield return make(lamp, 90f, "说话");
            yield return make("Bed", 90f); bool sameDay = GameClock.Instance.GetCycle() == day; check(sameDay ? "一天最多造 3 次" : "中途过了一天，次数重新算", own().Count == 0 == sameDay); newDay();
            check("附近有床，不再装灯", !own().ContainsKey(label("FloorLamp")) && !own().ContainsKey(label("CeilingLight")));

            var table = own(); check("想造餐桌", table.ContainsKey(label("DiningTable")));
            if (table.TryGetValue(label("DiningTable"), out int pick))
            {
                string dining = label("DiningTable"); bool closed() => asking() == null && ghosts() == 0 && plans().Count == 0 && intent() == null;
                choose(pick); yield return Wait(.2f); hear("不同意"); yield return Wait(.3f); check("不同意后什么也不放，当天不再提", closed() && !own().ContainsKey(dining));
                newDay(); choose(own()[dining]); yield return Wait(.2f); AccessTools.Field(request().GetType(), "askedAt").SetValue(request(), -9999f); yield return Wait(1.5f); check("一天没人答复就算了，当天不再提", closed() && !own().ContainsKey(dining));
                newDay(); choose(own()[dining]); yield return Wait(.2f); AccessTools.Method(type, "StopOwnWork").Invoke(body, null); yield return Wait(.2f); check("关掉自己找活，问的也收回", closed());
                newDay(); choose(own()[dining]); yield return Wait(.2f); var asked = AccessTools.Field(request().GetType(), "Idea").GetValue(request()); int seat = (int)AccessTools.Field(asked.GetType(), "Cell").GetValue(asked); var block = Assets.GetBuildingDef("Ladder").Build(seat, Orientation.Neutral, null, Assets.GetBuildingDef("Ladder").DefaultElements(), 293f, false); yield return Wait(.2f); answer(true); yield return Wait(.3f); check("那里被占了，同意后也不乱放", closed()); Util.KDestroyGameObject(block); yield return Wait(.3f);
                newDay(); driver.StopChore(); yield return approved(own()[dining]); var plan = plans().FirstOrDefault(); check("放好了蓝图", plan != null);
                yield return until(() => driver.GetCurrentChore() is FetchAreaChore, 10f); plan?.Trigger((int)GameHashes.Cancel); yield return until(() => intent() == null, 6f); check("你取消蓝图后她放弃，当天不再提", intent() == null && plans().Count == 0 && !own().ContainsKey(label("DiningTable")));
                newDay(); yield return approved(own()[dining]); AccessTools.Method(type, "Rest").Invoke(body, new object[] { 30 }); yield return Wait(1f); check("改去休息，蓝图收走", plans().Count == 0 && intent() == null); AccessTools.Method(type, "Rest").Invoke(body, new object[] { 0 });
                yield return make("DiningTable", 90f);
            }
            int people = Components.LiveMinionIdentities.Items.Count(m => m != null && m.GetMyWorldId() == d.GetMyWorldId()); var spare = new List<GameObject>(); for (int i = 0; i < people; i++) spare.Add(put("DiningTable", i % 3 + 1, 4)); yield return Wait(.5f);
            check("餐桌够了就不想再造", !own().ContainsKey(label("DiningTable"))); foreach (var b in spare) Util.KDestroyGameObject(b); newDay();
            for (int x = -6; x <= -5; x++) put("Tile", x, 3); yield return Wait(1f);  // 搭一块人造的天花板
            string deco = own().Keys.FirstOrDefault(k => k == label("CrownMoulding") || k == label("CornerMoulding")); check("有人造天花板，想添装饰：" + deco, deco != null); if (deco != null) yield return make(deco == label("CrownMoulding") ? "CrownMoulding" : "CornerMoulding", 120f);
            Say("  最后想造：" + string.Join("、", own().Keys));
            DebugHandler.ToggleScreenshotMode(); at = Grid.CellToPosCBC(Grid.OffsetCell(home, -1, 3), Grid.SceneLayer.Move); Look(); yield return Wait(.7f); ScreenCapture.CaptureScreenshot($"{cfg[1]}/造好的东西.png"); yield return Wait(.5f); DebugHandler.ToggleScreenshotMode();
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }
        IEnumerator Own()
        {
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var ideas = Type.GetType("AIDupe.AiIdeas, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>();
            var enabled = AccessTools.Property(ideas, "Enabled");
            Dictionary<string, int> own() => ((IEnumerable<Newtonsoft.Json.Linq.JToken>)((Newtonsoft.Json.Linq.JObject)AccessTools.Method(type, "Describe").Invoke(body, new object[] { false }))["options"]).Where(o => o["own"] != null).ToDictionary(o => (string)o["what"], o => (int)o["id"]);
            string intent() { var i = AccessTools.Field(type, "intent").GetValue(body); return i == null ? null : (string)AccessTools.Field(i.GetType(), "Label").GetValue(i); }
            void choose(int id) => AccessTools.Method(type, "Choose").Invoke(body, new object[] { id, false });
            int marks() => Components.Diggables.Items.Count(x => x != null && Grid.Solid[x.GetCell()]);  // 刚挖完的标记过一会儿才消失，不算
            void check(string what, bool ok) => Say((ok ? "  成功 " : "FAIL ") + what);
            IEnumerator until(Func<bool> ok, float max) { for (float a = Now; Now - a < max && !ok();) { Heal(); yield return null; } }
            void fill(int c, SimHashes e, float kg) => SimMessages.ReplaceElement(c, e, CellEventLogger.Instance.DebugTool, kg, 295f);

            const SimHashes ore = SimHashes.Cuprite; yield return Room(ore, 3);
            var self = AccessTools.Field(type, "ideas").GetValue(body); var world = d.GetMyWorld(); var types = Db.Get().ChoreTypes; var c0 = d.GetComponent<ChoreConsumer>();
            Say($"  红色警报 {world.IsRedAlert()}，工作时间 {d.GetComponent<Schedulable>().IsAllowed(Db.Get().ScheduleBlockTypes.Work)}，准许挖 {c0.IsPermittedOrEnabled(types.Dig, null)} 收 {c0.IsPermittedOrEnabled(types.Harvest, null)} 扫 {c0.IsPermittedOrEnabled(types.Transport, null)}，工具选了砖 {DigTool.Instance.IsActiveLayer(ToolParameterMenu.FILTERLAYERS.TILES)}，她在 {Grid.PosToCell(d) - home}");
            for (int y = 3; y >= 0; y--) Say("  " + string.Join(" ", Enumerable.Range(4, 3).Select(x => { int c = Grid.OffsetCell(home, x, y); object call(string m) => AccessTools.Method(ideas, m).Invoke(AccessTools.Method(ideas, m).IsStatic ? null : self, new object[] { c }); return $"{Grid.Element[c].id} {Grid.Temperature[c] - 273:0}度 看得见{Grid.IsVisible(c)} 能挖{call("CanDig")} 安全{call("SafeToDig")};"; })));
            var found = own(); Say("  自己的想法：" + string.Join("、", found.Keys));
            string dig = found.Keys.FirstOrDefault(n => n.StartsWith("挖") && n.Contains(Perceived(ore))); check("看到铜矿", dig != null); if (dig == null) yield break;
            check("同一处编号不变", own()[dig] == found[dig]);

            int solid() => Enumerable.Range(4, 3).Sum(x => Enumerable.Range(0, 4).Count(y => Grid.Solid[Grid.OffsetCell(home, x, y)]));
            int before = solid(); enabled.SetValue(null, false); check("关掉开关就没有想法", own().Count == 0); enabled.SetValue(null, true);
            choose(own()[dig]); int most = 0; yield return until(() => { most = Math.Max(most, marks()); return intent() == null; }, 40f);
            Say($"  挖了 {before - solid()} 格，同时最多 {most} 个标记"); check("自己去挖，挖完自己停", intent() == null && before - solid() > 1 && before - solid() <= 5); check("一次只标一格，没有留下标记", most == 1 && marks() == 0);

            found = own(); dig = found.Keys.FirstOrDefault(n => n.StartsWith("挖")); Say("  还能挖：" + dig);
            if (dig != null)
            {
                driver.StopChore(); choose(found[dig]); yield return null; yield return null; yield return null; check("标上了", marks() == 1);
                var mark = Components.Diggables.Items.First(x => x != null); int cell = mark.GetCell(); check("只留给她", (mark.chore as StandardChoreBase)?.overrideTarget == d.GetComponent<ChoreConsumer>());
                mark.gameObject.Trigger((int)GameHashes.Cancel); yield return until(() => intent() == null, 6f); check("玩家取消后她放弃", intent() == null && marks() == 0);
                bool again = false; foreach (var kv in own().Where(o => o.Key == dig)) { choose(kv.Value); yield return null; yield return null; again = Components.Diggables.Items.Any(x => x != null && x.GetCell() == cell); }
                check("当天不再标同一格", !again);
                AccessTools.Method(type, "Rest").Invoke(body, new object[] { 30 }); yield return Wait(1f); check("改去休息，标记收走", marks() == 0 && intent() == null); AccessTools.Method(type, "Rest").Invoke(body, new object[] { 0 });
            }

            // 她正在挖玩家标的砂岩时，自己找的活等手上的做完；玩家叫她换，就马上换。
            foreach (bool asked in new[] { false, true })
            {
                d.transform.SetPosition(Grid.CellToPosCBC(home, Grid.SceneLayer.Move)); for (int x = 4; x <= 6; x++) for (int y = 0; y <= 3; y++) fill(Grid.OffsetCell(home, x, y), ore, 1000f);  // 把挖掉的铜矿补上
                int hard = Grid.OffsetCell(home, -7, asked ? 1 : 0); fill(hard, SimHashes.SandStone, 1800f); yield return Wait(.3f);
                var ordered = DigTool.PlaceDig(hard); yield return until(() => driver.GetCurrentChore()?.choreType.Id == "Dig" && !nav.IsMoving(), 15f);
                found = own(); dig = found.Keys.FirstOrDefault(n => n.Contains(Perceived(ore))); if (dig == null) { Say("FAIL 没有铜矿可以换"); break; }
                AccessTools.Method(type, "Choose").Invoke(body, new object[] { found[dig], asked }); bool wall = true; int start = solid();
                yield return until(() => { if (solid() < start) { wall = Grid.Solid[hard]; return true; } return intent() == null; }, 40f);
                check(asked ? "玩家叫她换，马上去挖铜矿" : "先挖完玩家标的，再去挖铜矿", solid() < start && wall == asked);
                yield return until(() => intent() == null && !Grid.Solid[hard], 40f); check("两边都做完了", intent() == null && !Grid.Solid[hard] && marks() == 0);
            }

            var plant = Util.KInstantiate(Assets.GetPrefab("BasicSingleHarvestPlant"), Grid.CellToPosCBC(Grid.OffsetCell(home, 1, 0), Grid.SceneLayer.BuildingBack)); plant.SetActive(true); yield return Wait(.5f); plant.GetComponent<Growing>().OverrideMaturityLevel(1f); yield return until(() => plant.GetComponent<Harvestable>().CanBeHarvested, 5f);
            found = own(); string pick = found.Keys.FirstOrDefault(n => n.StartsWith("收野生的")); check("看到野生作物：" + pick, pick != null);
            if (pick != null) { choose(found[pick]); bool worked = false; yield return until(() => { worked |= driver.GetCurrentChore()?.choreType.Id == "Harvest"; return intent() == null; }, 30f); check("去收了，没有重复收", worked && intent() == null && !own().ContainsKey(pick)); }

            string why; var def = Assets.GetBuildingDef("StorageLocker"); int spot = Grid.OffsetCell(home, -2, 0); if (!def.IsValidPlaceLocation(null, spot, Orientation.Neutral, out why)) Say("  仓库位置：" + why);
            var locker = def.Build(spot, Orientation.Neutral, null, def.DefaultElements(), 293f, false); yield return Wait(.5f);
            foreach (var p in Components.Pickupables.Items.Where(p => p != null && !p.HasTag(GameTags.Stored) && p.GetComponent<MinionIdentity>() == null && Perception(p)).ToList()) Util.KDestroyGameObject(p.gameObject);  // 别的东西先清掉
            bool Perception(Pickupable p) { var a = Grid.CellToXY(home); var b = Grid.CellToXY(Grid.PosToCell(p.gameObject)); return Math.Abs(a.x - b.x) <= 20 && Math.Abs(a.y - b.y) <= 20; }
            var rock = ElementLoader.FindElementByHash(SimHashes.SandStone).substance.SpawnResource(Grid.CellToPosCCC(Grid.OffsetCell(home, 2, 0), Grid.SceneLayer.Ore), 100f, 295f, byte.MaxValue, 0);
            var filter = locker.GetComponent<TreeFilterable>(); filter.UpdateFilters(new HashSet<Tag> { SimHashes.SandStone.CreateTag() }); locker.GetComponent<Storage>().SetOnlyFetchMarkedItems(true); yield return Wait(2f);
            found = own(); string tidy = found.Keys.FirstOrDefault(n => n.StartsWith("收拾") && n.Contains(Perceived(SimHashes.SandStone))); check("看到地上的东西：" + tidy, tidy != null);
            if (tidy != null) { choose(found[tidy]); yield return until(() => intent() == null, 30f); check("收进仓库", locker.GetComponent<Storage>().MassStored() > 0f && intent() == null); }
            check("地板没挖，水没漏", Enumerable.Range(-6, 10).All(x => Grid.Solid[Grid.OffsetCell(home, x, -1)]) && Grid.Solid[Grid.OffsetCell(home, 7, 2)]);
            Say("  最后的想法：" + string.Join("、", own().Keys));
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }
        /// <summary>找一块没有建筑的长条，填满凉的砂岩，把 home 挪过去。</summary>
        bool Strip(int left, int right)
        {
            var spots = Enumerable.Range(left, right - left + 1).SelectMany(i => Enumerable.Range(-4, 14).Select(j => new CellOffset(i, j))).ToArray(); int w = Grid.WorldIdx[home];
            var from = d.GetMyWorld().WorldOffset; var size = d.GetMyWorld().WorldSize; int at = Grid.InvalidCell, best = int.MaxValue;
            for (int cx = from.x - left + 3; cx < from.x + size.x - right - 4; cx += 3) for (int cy = from.y + 8; cy < from.y + size.y - 12; cy += 2)
            {
                int c = Grid.XYToCell(cx, cy), distance = Grid.GetCellDistance(home, c); if (distance >= best) continue; bool bad = false;
                foreach (var o in spots) { int q = Grid.OffsetCell(c, o); if (!Grid.IsValidCell(q) || Grid.WorldIdx[q] != w || Grid.Element[q].hardness == 255 || Grid.Foundation[q] || Grid.Objects[q, (int)ObjectLayer.Building] != null || Grid.Objects[q, (int)ObjectLayer.Plants] != null) { bad = true; break; } }
                if (!bad) { best = distance; at = c; }
            }
            if (at == Grid.InvalidCell) { Say("FAIL 找不到空地"); return false; }
            home = at; foreach (var o in spots) { int q = Grid.OffsetCell(home, o); Grid.Reveal(q); Fill(q, SimHashes.SandStone, 1000f); }
            return true;
        }

        static object Explorer() { var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); return AccessTools.Field(type, "explorer").GetValue(AccessTools.Property(type, "Instance").GetValue(null)); }
        static object PlacesOf(object explorer) => AccessTools.Field(explorer.GetType(), "places").GetValue(explorer);
        static System.Collections.IList PlaceList(object explorer) => (System.Collections.IList)AccessTools.Field(PlacesOf(explorer).GetType(), "places").GetValue(PlacesOf(explorer));
        static void Forget(object explorer) { PlaceList(explorer).Clear(); ((List<int>)AccessTools.Field(explorer.GetType(), "unreached").GetValue(explorer)).Clear(); }
        static string PlacesText() => ((Newtonsoft.Json.Linq.JArray)AccessTools.Method(Explorer().GetType(), "DescribePlaces").Invoke(Explorer(), null)).ToString(Newtonsoft.Json.Formatting.None);

        /// <summary>走廊尽头有黑钨矿。她去看过以后把它换成砂岩、造一个存放柜，看她什么时候才知道。</summary>
        IEnumerator Places()
        {
            const int far = 20, ore = 17;
            object explorer = Explorer(); var driver = d.GetComponent<ChoreDriver>(); var hub = Type.GetType("AIDupe.EventHub, AIDupe");
            object trip() => AccessTools.Field(explorer.GetType(), "trip").GetValue(explorer); int x(int cell) => Grid.CellToXY(cell).x - Grid.CellToXY(home).x;
            string last(string kind) => ((List<Newtonsoft.Json.Linq.JObject>)AccessTools.Field(hub, "Events").GetValue(null)).Where(e => (string)e["type"] == kind).Select(e => (string)e["text"]).LastOrDefault();
            void check(string what, bool ok) => Say((ok ? "  成功 " : "FAIL ") + what); IEnumerator until(Func<bool> ok, float max) { for (float a = Now; Now - a < max && !ok();) { Comfort(d, true); yield return null; } }
            void stand(int i) { d.GetComponent<Navigator>().Stop(); d.transform.SetPosition(Grid.CellToPosCBC(Grid.OffsetCell(home, i, 0), Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor); }
            var plan = d.GetComponent<Schedulable>().GetSchedule(); for (int i = 0; i < plan.GetBlocks().Count; i++) plan.SetBlockGroup(i, Db.Get().ScheduleGroups.Worktime);
            string rare = Perceived(SimHashes.Wolframite);

            if (!Strip(-9, far + 4)) yield break;
            yield return Wait(.5f); yield return Bed(-4); for (int i = 0; i <= far; i++) for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, i, j), SimHashes.Oxygen, 1.8f); Fill(Grid.OffsetCell(home, ore, 3), SimHashes.Wolframite, 1000f);
            yield return Wait(1f); SpeedControlScreen.Instance.SetSpeed(2); stand(0); Hold = null; d.GetComponent<Brain>().Resume("shot"); yield return Wait(.5f); stand(0);
            yield return until(() => nav.GetNavigationCost(home) >= 0 && driver.GetCurrentChore()?.choreType.Id == "IdleChore", 15f); yield return Wait(1f); stand(0); yield return Wait(1f);

            Comfort(d, true); yield return null;
            Forget(explorer); bool left = (bool)AccessTools.Method(explorer.GetType(), "Go").Invoke(explorer, new object[] { true }); check("出门", left); if (!left) yield break;
            yield return until(() => trip() == null, 40f); Say("  " + last("explored")); Say("  " + PlacesText());
            check("记住了去过的地方和那里的黑钨矿", PlaceList(explorer).Count >= 1 && PlacesText().Contains(rare)); check("说得出去了哪里", last("explored")?.Contains("你去了") == true);
            object place = PlaceList(explorer).Cast<object>().First(q => ((List<string>)AccessTools.Field(q.GetType(), "Things").GetValue(q)).Contains(rare)); int many = PlaceList(explorer).Count; int spot() => x((int)AccessTools.Field(place.GetType(), "Cell").GetValue(place)); int there = spot(); int spotOf(object q) => x((int)AccessTools.Field(q.GetType(), "Cell").GetValue(q)); void set(string f, object v) => AccessTools.Field(place.GetType(), f).SetValue(place, v);

            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); stand(0); Hold = d.gameObject; yield return Wait(.5f);
            Fill(Grid.OffsetCell(home, ore, 3), SimHashes.SandStone, 1000f); var def = Assets.GetBuildingDef("SuitLocker"); def.Build(Grid.OffsetCell(home, ore, 0), Orientation.Neutral, null, def.DefaultElements(), 293f, false); yield return Wait(2.5f);
            check($"她在 {x(Grid.PosToCell(d))}，那里（{there}）变了，她还不知道", PlacesText().Contains(rare) && last("revisited") == null);
            set("SeenAt", float.NegativeInfinity); set("Day", (int)AccessTools.Field(place.GetType(), "Day").GetValue(place) - 1); Hold = null; stand(there - 4); Hold = d.gameObject; yield return Wait(2.5f);
            string news = last("revisited"); Say("  " + news); Say("  " + PlacesText()); check("再走到附近就更新了", !PlacesText().Contains(rare) && PlacesText().Contains(Perceived(def)));
            check("说得出少了和多了什么", news != null && news.Contains("不见了：" + rare) && news.Contains("多了：" + Perceived(def))); check("更新的是原来那条，没有多出来", PlaceList(explorer).Count == many);

            Hold = null; stand(0); Hold = d.gameObject; yield return Wait(1.5f); int find() { int c = (int)AccessTools.Method(explorer.GetType(), "FindSpot").Invoke(explorer, new object[] { home }); return c == Grid.InvalidCell ? 0 : x(c); }
            place = PlaceList(explorer).Cast<object>().First(q => spotOf(q) == there); int soon = find(); set("Day", GameClock.Instance.GetCycle() + 1 - 3); int later = find(); check($"刚去过不再专程去（{soon}），过了 3 天可以再去（{later}）", soon == 0 && later >= 12); set("Day", GameClock.Instance.GetCycle() + 1);
        }

        static string Perceived(BuildingDef def) => System.Text.RegularExpressions.Regex.Replace(def.Name, "<[^>]*>", "");

        /// <summary>挖空 x 到 -1，放一张她自己的床。测试的走廊离打印舱很远，没有床的话她一直算被困。</summary>
        IEnumerator Bed(int x)
        {
            for (int i = x; i < 0; i++) for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, i, j), SimHashes.Oxygen, 1.8f);
            yield return Wait(.5f); var def = Assets.GetBuildingDef("Bed"); var bed = def.Build(Grid.OffsetCell(home, x, 0), Orientation.Neutral, null, def.DefaultElements(), 293f, false);
            yield return Wait(.3f); bed.GetComponent<Assignable>().Assign(d);
        }

        /// <summary>左头是她的床，她在右边时把走廊堵上。</summary>
        IEnumerator Stranded()
        {
            const int far = 26, wall = 5;
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>(); var hub = Type.GetType("AIDupe.EventHub, AIDupe");
            object explorer = Explorer(), rescue = AccessTools.Field(explorer.GetType(), "rescue").GetValue(explorer); object trip() => AccessTools.Field(explorer.GetType(), "trip").GetValue(explorer);
            Notification note() => (Notification)AccessTools.Field(rescue.GetType(), "notification").GetValue(rescue); float clock() => GameClock.Instance.GetTime();
            List<Newtonsoft.Json.Linq.JObject> events(string kind) => ((List<Newtonsoft.Json.Linq.JObject>)AccessTools.Field(hub, "Events").GetValue(null)).Where(e => (string)e["type"] == kind).ToList();
            Newtonsoft.Json.Linq.JObject state() => (Newtonsoft.Json.Linq.JObject)AccessTools.Method(type, "Describe").Invoke(body, new object[] { false }); bool offered() => state()["options"].Any(o => (string)o["what"] == "出门探索");
            void fresh() { foreach (var f in new[] { "nextTime", "nextTry" }) AccessTools.Field(explorer.GetType(), f).SetValue(explorer, 0f); AccessTools.Field(explorer.GetType(), "trips").SetValue(explorer, 0); Forget(explorer); }
            void check(string what, bool ok) => Say((ok ? "  成功 " : "FAIL ") + what); int x() => Grid.CellToXY(Grid.PosToCell(d)).x - Grid.CellToXY(home).x;
            IEnumerator until(Func<bool> ok, float max) { for (float a = clock(); clock() - a < max && !ok();) { Comfort(d, true); yield return null; } }  // 这里的 max 是游戏秒
            void block(bool shut) { for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, wall, j), shut ? SimHashes.SandStone : SimHashes.Oxygen, shut ? 1000f : 1.8f); }
            void stand(int i) { nav.Stop(); d.transform.SetPosition(Grid.CellToPosCBC(Grid.OffsetCell(home, i, 0), Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor); }
            bool cut() => !nav.CanReach(home);

            var plan = d.GetComponent<Schedulable>().GetSchedule(); for (int i = 0; i < plan.GetBlocks().Count; i++) plan.SetBlockGroup(i, Db.Get().ScheduleGroups.Worktime);
            if (!Strip(-9, far + 4)) yield break;
            yield return Wait(.5f); for (int i = 0; i <= far; i++) for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, i, j), SimHashes.Oxygen, 1.8f); yield return Bed(-4);
            SpeedControlScreen.Instance.SetSpeed(2); stand(0); Hold = null; d.GetComponent<Brain>().Resume("shot"); yield return Wait(.5f); stand(0);
            yield return until(() => !cut() && driver.GetCurrentChore()?.choreType.Id == "IdleChore", 40f); yield return until(() => false, 20f); check($"回得了家时不求救：{note()?.titleText}，{(string)state()["stranded"]}", note() == null && (string)state()["stranded"] == null);

            stand(12); block(true); yield return until(cut, 5f); check("路断了", cut()); yield return until(() => false, 9f); check("断了 9 秒，还不求救", note() == null); block(false); yield return until(() => !cut(), 5f); yield return until(() => false, 12f); check("路又通了，没有误报", note() == null && events("stranded").Count == 0);

            stand(0); yield return until(() => driver.GetCurrentChore()?.choreType.Id == "IdleChore", 20f); fresh(); Comfort(d, true); AccessTools.Field(explorer.GetType(), "planned").SetValue(explorer, Grid.InvalidCell);
            bool left = (bool)AccessTools.Method(explorer.GetType(), "Go").Invoke(explorer, new object[] { true }); check("出门", left); if (!left) yield break;
            yield return until(() => x() >= wall + 3, 60f); block(true); yield return until(cut, 5f); float from = clock(); yield return until(() => note() != null, 40f); float waited = clock() - from;
            check($"探索时路断了，{waited:0.0} 秒后求救：{note()?.titleText}", note()?.Notifier != null && waited >= 11f && waited <= 21f); if (note() == null) yield break;
            Say("  " + note().ToolTip(null, null).Replace("\n", " / ")); Say("  " + events("stranded").Last()); check("马上告诉大脑，状态里也有", (bool)events("stranded").Last()["urgent"] && (string)state()["stranded"] != null);
            yield return until(() => trip() == null, 40f); string told = (string)events("explored").LastOrDefault()?["text"]; check("不说自己回来了：" + told, trip() == null && (told == null || told.Contains("走不回") && !told.Contains("刚回来")));
            fresh(); check("被困时不出门", !offered()); yield return until(() => false, 20f); check("只求救一次", events("stranded").Count == 1 && x() > wall);
            IEnumerator shot(string name) { DebugHandler.ToggleScreenshotMode(); Look(); yield return Wait(.7f); ScreenCapture.CaptureScreenshot($"{cfg[1]}/{name}.png"); yield return Wait(.4f); DebugHandler.ToggleScreenshotMode(); }
            void say(string words, bool help) => AccessTools.Method(type, "Say").Invoke(body, new object[] { words, help }); string title() => note()?.titleText; int shown() => (int)NotificationManager.Instance.GetType().GetFields(AccessTools.all).Select(f => f.GetValue(NotificationManager.Instance)).OfType<List<Notification>>().Sum(l => l.Count(n => n.NotifierName == note().NotifierName && n.Type == NotificationType.Bad && n.titleText.Contains("：“")));
            check("先是现成的话：" + title(), title()?.Contains("我被困住了") == true); yield return shot("求救1"); var first = note();
            say("今天的泥巴真好吃", false); check("聊别的，通知不变", note() == first);
            say("救命呀！通道塌了，我在打印舱右边好远的地方，\n尾巴都卡住啦，快来挖我出去嘛，拜托拜托！", true); check("开口求救，换成她自己的话：" + title(), title()?.Contains("尾巴都卡住啦") == true && !title().Contains("\n") && first.Notifier == null && note().Notifier != null); yield return Wait(.5f); check($"只有一条求救通知（{shown()}）", shown() == 1); yield return shot("求救2");

            var old = note(); int trips = (int)AccessTools.Field(explorer.GetType(), "trips").GetValue(explorer); block(false); yield return until(() => note() == null, 10f); check("路通了，通知收起来：" + (string)events("freed").LastOrDefault()?["text"], note() == null && old.Notifier == null && events("freed").Count == 1);
            yield return until(() => x() <= 0 && trip() == null, 60f); check($"自己走回家，到了 {x()}，不算出门一次", x() <= 0 && trip() == null && (int)AccessTools.Field(explorer.GetType(), "trips").GetValue(explorer) == trips);

            say("救命！", true); check("没被困时喊救命，不弹通知", note() == null);
            stand(14); block(true); yield return until(() => note() != null, 40f); check("没在探索时被困也求救", note() != null && events("stranded").Count == 2);
            AccessTools.Method(type, "Release").Invoke(body, null); check("不归模组管了，通知也收走", note() == null);
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }

        /// <summary>左边是凉快的氧气，右边过了太空服检查站是很热的二氧化碳。</summary>
        IEnumerator Suits()
        {
            const int near = -22, gate = 5, far = 34;
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>(); var hub = Type.GetType("AIDupe.EventHub, AIDupe");
            object explorer = AccessTools.Field(type, "explorer").GetValue(body); object trip() => AccessTools.Field(explorer.GetType(), "trip").GetValue(explorer);
            int spot() { fresh(); int c = (int)AccessTools.Method(explorer.GetType(), "FindSpot").Invoke(explorer, new object[] { home }); return c == Grid.InvalidCell ? 0 : Grid.CellToXY(c).x - Grid.CellToXY(home).x; }
            void fresh() { AccessTools.Field(explorer.GetType(), "nextTime").SetValue(explorer, 0f); AccessTools.Field(explorer.GetType(), "trips").SetValue(explorer, 0); Forget(explorer); }
            bool go(bool one = true) { fresh(); Comfort(d, true); AccessTools.Field(explorer.GetType(), "planned").SetValue(explorer, Grid.InvalidCell); bool ok = (bool)AccessTools.Method(explorer.GetType(), "Go").Invoke(explorer, new object[] { true }); if (ok && one) AccessTools.Field(trip().GetType(), "startedAt").SetValue(trip(), GameClock.Instance.GetTime() - 300f); Say("  要去 " + (ok ? Grid.CellToXY((int)AccessTools.Property(trip().GetType(), "Target").GetValue(trip())).x - Grid.CellToXY(home).x : 0));
                if (!ok) Say($"  没出门：她在 {x()}，穿着 {worn()}，有衣服 {Grid.HasSuit(Grid.OffsetCell(home, gate, 0), d.GetComponent<KPrefabID>().InstanceID)}，正在 {driver.GetCurrentChore()?.choreType.Id}，时间合适 {AccessTools.Method(explorer.GetType(), "SafeTime").Invoke(explorer, null)}，身体舒服 {AccessTools.Method(explorer.GetType(), "FeelsGood").Invoke(explorer, null)}；" + string.Join("，", new[] { 9, 12, 14, 16, 17 }.Select(i => { int c = Grid.OffsetCell(home, i, 0); return $"{i} 格 {nav.GetNavigationCost(c)}/{Grid.Temperature[c] - 273:0} 度/{Grid.IsVisible(c)}/{(int)SafeCellQuery.GetFlags(c, d.GetComponent<MinionBrain>())}/{AccessTools.Method(explorer.GetType(), "IsSafeTrip").Invoke(explorer, new object[] { Grid.PosToCell(d), c, home })}"; })));
                if (!ok) Say("  路上没穿不能待：" + string.Join("，", Enumerable.Range(-6, 24).Select(i => (i, c: Grid.OffsetCell(home, i, 0))).Where(q => !(bool)AccessTools.Method(explorer.GetType(), "IsHealthy").Invoke(null, new object[] { q.c, PathFinder.PotentialPath.Flags.None, false })).Select(q => $"{q.i}:{Grid.Temperature[q.c] - 273:0}度"))
                    + "；穿了不能待：" + string.Join("，", Enumerable.Range(-6, 24).Select(i => (i, c: Grid.OffsetCell(home, i, 0))).Where(q => !(bool)AccessTools.Method(explorer.GetType(), "IsHealthy").Invoke(null, new object[] { q.c, PathFinder.PotentialPath.Flags.HasAtmoSuit, false })).Select(q => $"{q.i}:{Grid.Temperature[q.c] - 273:0}度")));
                return ok; }  // one：只逛一处就回来
            void rest(int s) => AccessTools.Method(type, "Rest").Invoke(body, new object[] { s });
            string last() => ((List<Newtonsoft.Json.Linq.JObject>)AccessTools.Field(hub, "Events").GetValue(null)).Where(e => (string)e["type"] == "explored").Select(e => (string)e["text"]).LastOrDefault();
            void check(string what, bool ok) => Say((ok ? "  成功 " : "FAIL ") + what);
            IEnumerator until(Func<bool> ok, float max) { for (float a = Now; Now - a < max && !ok();) { Comfort(d, true); yield return null; } }
            int x() => Grid.CellToXY(Grid.PosToCell(d)).x - Grid.CellToXY(home).x; bool worn() => (nav.flags & PathFinder.PotentialPath.Flags.HasAtmoSuit) != 0;
            void gas(float kelvin) { for (int i = gate + 1; i <= far; i++) for (int j = -2; j <= 4; j++) { bool open = j >= 0 && j <= 2; SimMessages.ReplaceElement(Grid.OffsetCell(home, i, j), open ? SimHashes.CarbonDioxide : SimHashes.SandStone, CellEventLogger.Instance.DebugTool, open ? 1.5f : 1000f, kelvin < 400f && i < gate + 8 ? 333f : kelvin); } }  // 墙也一样热，不然气体马上就凉了
            GameObject put(string id, int at) { var def = Assets.GetBuildingDef(id); return def.Build(Grid.OffsetCell(home, at, 0), Orientation.Neutral, null, def.DefaultElements(), 293f, false); }
            void hide() { for (int i = gate + 13; i <= far + 20; i++) for (int j = -20; j <= 20; j++) { int c = Grid.OffsetCell(home, i, j); if (!Grid.IsValidCell(c)) continue; Grid.Visible[c] = 0; Grid.Revealed[c] = false; } }

            var plan = d.GetComponent<Schedulable>().GetSchedule(); void allDay(int workFor) { int all = plan.GetBlocks().Count, now = plan.GetCurrentBlockIdx(); for (int i = 0; i < all; i++) plan.SetBlockGroup((now + i) % all, i < workFor ? Db.Get().ScheduleGroups.Worktime : Db.Get().ScheduleGroups.Sleep); }
            allDay(999);
            if (!Strip(near - 4, far + 4)) yield break;
            yield return Wait(.5f); for (int i = near; i <= gate; i++) for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, i, j), SimHashes.Oxygen, 1.8f); gas(363f); yield return Bed(-4); yield return Wait(1f);
            SpeedControlScreen.Instance.SetSpeed(2); d.transform.SetPosition(Grid.CellToPosCBC(home, Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor);
            var marker = put("SuitMarker", gate); var locker = put("SuitLocker", gate - 1).GetComponent<SuitLocker>(); locker.ConfigNoSuit(); hide();
            yield return Wait(1f); Hold = null; d.GetComponent<Brain>().Resume("shot"); yield return Wait(.5f); d.transform.SetPosition(Grid.CellToPosCBC(home, Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor); yield return until(() => nav.GetNavigationCost(home) >= 0 && driver.GetCurrentChore()?.choreType.Id == "IdleChore", 15f); yield return Wait(1f); gas(363f); yield return Wait(.2f); Say($"  她在 {x()}，{nav.CurrentNavType}，正在 {driver.GetCurrentChore()?.choreType.Id}");
            Say($"  检查站能用 {marker.GetComponent<Operational>().IsOperational}，外面 {Grid.Temperature[Grid.OffsetCell(home, 20, 1)] - 273:0} 度");
            int n = spot(); check("没有可用的太空服，只去安全的左边：" + n, n < 0);

            var suit = Util.KInstantiate(Assets.GetPrefab("Atmo_Suit"), locker.transform.GetPosition()); suit.SetActive(true); yield return Wait(.3f); suit.GetComponent<SuitTank>().FillTank(); locker.GetComponent<Storage>().Store(suit, true); yield return Wait(1f);
            hide(); gas(500f); yield return Wait(.2f); n = spot(); check("外面 227 度，有太空服也不去：" + n, n < 0);
            for (int i = near; i <= -8; i++) for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, i, j), SimHashes.SandStone, 1000f);  // 堵上左边，后面每次都要去外面
            gas(363f); yield return Wait(1f); hide(); n = spot(); check("有太空服，想去检查站外面：" + n, n > gate);
            var hp = d.GetComponent<Health>(); bool dressed = false; int most = 0; float least = 999f; int start = x(); Time.timeScale = 6f; bool left = go(false); check("出门", left); if (!left) yield break;
            bool late() { allDay(4); bool l = (bool)AccessTools.Method(explorer.GetType(), "IsLate").Invoke(explorer, new object[] { home }); allDay(999); return l; } bool? lateNear = null, lateFar = null;
            float day() => GameClock.Instance.GetTime(); float from = day(), wrote = -99f; var trace = new List<string>();
            for (float a = Now; Now - a < 120f && day() - from < 420f && trip() != null;) { if (day() - wrote >= 20f) { wrote = day(); trace.Add($"{day() - from:0}秒:{x()}"); } if (x() is >= 9 and <= 12) lateNear ??= late(); if (x() >= 27) lateFar ??= late(); dressed |= worn(); most = Math.Max(most, x()); least = Math.Min(least, hp.hitPoints); Comfort(d, true); yield return null; } SpeedControlScreen.Instance.SetSpeed(2); Time.timeScale = 3f;
            Say($"  最远走到 {most}，从 {start} 出发，回到 {x()}，血量最低 {least:0}，一天过了 {GameClock.Instance.GetCurrentCycleAsPercentage() * 100:0} %，正在 {driver.GetCurrentChore()?.choreType.Id}，氧气剩 {suit.GetComponent<SuitTank>().PercentFull():0.00}；{last()}"); Say("  行踪 " + string.Join(" ", trace));
            check("穿上太空服走到了深处", dressed && most >= gate + 8); check("离睡觉还有 100 秒，走得近时不急，走得远时该回头了", lateNear == false && lateFar == true); check("没有烫伤", least >= hp.maxHitPoints - 1f); check("回来还掉了太空服", !worn() && locker.GetStoredOutfit() != null); check("回到出发的地方", trip() == null && Math.Abs(x() - start) <= 1); check("知道自己穿了太空服", last()?.Contains("太空服") == true);

            suit.GetComponent<SuitTank>().FillTank(); yield return Wait(.5f); gas(363f); yield return Wait(1f); hide(); check("又出门", go()); yield return until(() => worn() && x() >= gate + 3, 20f); int turned = x();
            var tank = suit.GetComponent<SuitTank>(); tank.storage.ConsumeIgnoringDisease(tank.elementTag, tank.GetTankAmount() - .45f * tank.capacity); most = 0; yield return until(() => { most = Math.Max(most, x()); return trip() == null; }, 30f);
            check($"氧气不多就往回走：在 {turned} 处，最远 {most}", most <= turned + 3 && !worn() && locker.GetStoredOutfit() != null);

            suit.GetComponent<SuitTank>().FillTank(); yield return Wait(.5f); gas(363f); yield return Wait(1f); hide(); check("再出门", go()); yield return until(() => worn() && x() >= gate + 3, 20f);
            check("现在在外面，穿着太空服", worn() && x() > gate); rest(300); yield return until(() => !worn(), 20f); check("在外面叫她休息，也会先回来还太空服", trip() == null && !worn() && x() <= gate); rest(0); yield return until(() => locker.GetStoredOutfit() != null, 5f);
            suit.GetComponent<SuitTank>().FillTank(); yield return Wait(.5f); gas(363f); yield return Wait(1f); hide(); allDay(5); check("快到睡觉时间不出门", !go()); allDay(999); check("最后一次出门", go()); yield return until(() => worn() && x() >= gate + 3, 20f);
            check("现在在外面，穿着太空服", worn() && x() > gate); allDay(3); turned = x(); most = 0; yield return until(() => { most = Math.Max(most, x()); return trip() == null; }, 20f); check($"外面时快到睡觉时间就往回走：在 {turned} 处，最远 {most}", most <= turned + 3 && !worn() && x() < gate); allDay(999);
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }

        /// <summary>一条走廊通向迷雾，尽头有铜矿和一只哈奇。看她出门、回来、被打断和避开危险。</summary>
        IEnumerator Explore()
        {
            const int far = 44; const int dark = 22;
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>(); var hub = Type.GetType("AIDupe.EventHub, AIDupe");
            object explorer() => AccessTools.Field(type, "explorer").GetValue(body); object trip() => AccessTools.Field(explorer().GetType(), "trip").GetValue(explorer());
            int offer() => ((IEnumerable<Newtonsoft.Json.Linq.JToken>)((Newtonsoft.Json.Linq.JObject)AccessTools.Method(type, "Describe").Invoke(body, new object[] { false }))["options"]).Where(o => (string)o["what"] == "出门探索").Select(o => (int)o["id"]).FirstOrDefault();
            void choose(int id) => AccessTools.Method(type, "Choose").Invoke(body, new object[] { id, false });
            void rest(int s) => AccessTools.Method(type, "Rest").Invoke(body, new object[] { s });
            void fresh() { AccessTools.Field(explorer().GetType(), "nextTime").SetValue(explorer(), 0f); AccessTools.Field(explorer().GetType(), "nextTry").SetValue(explorer(), 0f); AccessTools.Field(explorer().GetType(), "trips").SetValue(explorer(), 0); Forget(explorer()); }
            List<Newtonsoft.Json.Linq.JObject> events() => (List<Newtonsoft.Json.Linq.JObject>)AccessTools.Field(hub, "Events").GetValue(null);
            string last(string kind) => events().Where(e => (string)e["type"] == kind).Select(e => (string)e["text"]).LastOrDefault();
            void check(string what, bool ok) => Say((ok ? "  成功 " : "FAIL ") + what);
            IEnumerator until(Func<bool> ok, float max) { for (float a = Now; Now - a < max && !ok();) { Heal(); Comfort(d, true); yield return null; } }
            string doing() => driver.GetCurrentChore()?.choreType.Id; int x() => Grid.CellToXY(Grid.PosToCell(d)).x - Grid.CellToXY(home).x;
            int fog() => Enumerable.Range(dark, far - dark).Count(i => Grid.Visible[Grid.OffsetCell(home, i, 0)] == 0);
            void hide() { for (int i = dark; i <= far + 4; i++) for (int j = -4; j <= 9; j++) { int c = Grid.OffsetCell(home, i, j); if (Grid.IsValidCell(c)) { Grid.Visible[c] = 0; Grid.Revealed[c] = false; } } }
            void air(int a, int b, float kelvin) { for (int i = a; i <= b; i++) for (int j = 0; j <= 2; j++) SimMessages.ReplaceElement(Grid.OffsetCell(home, i, j), SimHashes.Oxygen, CellEventLogger.Instance.DebugTool, 1.8f, kelvin); }
            IEnumerator back() { d.transform.SetPosition(Grid.CellToPosCBC(home, Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor); hide(); fresh(); yield return until(() => doing() == "IdleChore", 20f); yield return Wait(1.5f); }

            Say($"  一天过了 {GameClock.Instance.GetCurrentCycleAsPercentage() * 100:0} %"); var plan = d.GetComponent<Schedulable>().GetSchedule(); for (int i = 0; i < plan.GetBlocks().Count; i++) plan.SetBlockGroup(i, Db.Get().ScheduleGroups.Worktime); // 整天都不睡，免得快到睡觉时间就不出门
            if (!Strip(-9, far + 4)) yield break;
            yield return Wait(.5f); for (int i = -4; i <= far; i++) for (int j = 0; j <= 2; j++) Fill(Grid.OffsetCell(home, i, j), SimHashes.Oxygen, 1.8f); yield return Bed(-4);
            for (int j = 3; j <= 5; j++) Fill(Grid.OffsetCell(home, far - 2, j), SimHashes.Cuprite, 1000f);
            yield return Wait(.5f); var hatch = Util.KInstantiate(Assets.GetPrefab("Hatch"), Grid.CellToPosCBC(Grid.OffsetCell(home, far - 4, 0), Grid.SceneLayer.Creatures)); hatch.SetActive(true);
            SpeedControlScreen.Instance.SetSpeed(2); d.transform.SetPosition(Grid.CellToPosCBC(home, Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor); yield return Wait(1f); Hold = null; d.GetComponent<Brain>().Resume("shot"); yield return back();
            object call(string m, params object[] a) => AccessTools.Method(explorer().GetType(), m).Invoke(explorer(), a);
            Say($"  正在 {doing()}，迷雾 {fog()} 格，时间合适 {call("SafeTime")}，身体舒服 {call("FeelsGood")}，想去的地方 {(int)call("FindSpot", home) - home}，手上没事 {AccessTools.Property(type, "HasNothingToDo").GetValue(body)}，气温 {Grid.Temperature[home] - 273:0} 度");

            var clock = System.Diagnostics.Stopwatch.StartNew(); for (int i = 0; i < 10; i++) call("FindSpot", home); Say($"  找一次地方平均 {clock.ElapsedMilliseconds / 10f} 毫秒");
            int id = offer(); check("没活时可以选出门探索", id != 0); if (id == 0) yield break;
            int dark0 = fog(), most = 0; choose(id); yield return until(() => doing() == "AIDupeExplore", 5f); check("开始探索，名字是：" + STRINGS.UI.StripLinkFormatting(driver.GetCurrentChore()?.choreType.Name ?? ""), doing() == "AIDupeExplore"); check("正在探索时不再提", offer() == 0);
            yield return until(() => { most = Math.Max(most, x()); return trip() == null; }, 60f);
            Say($"  最远走到 {most}，迷雾 {dark0} → {fog()}，回到 {x()}；{last("explored")}"); check("走到远处，照亮了迷雾", most >= 12 && fog() < dark0); check("回到出发的地方", trip() == null && Math.Abs(x()) <= 1);
            check("说得出新发现的铜矿和哈奇", last("explored")?.Contains(Perceived(SimHashes.Cuprite)) == true && last("explored").Contains(STRINGS.UI.StripLinkFormatting(hatch.GetProperName()))); check("刚回来，先不再去", offer() == 0);

            yield return back(); var idle = AccessTools.Field(type, "idle").GetValue(body); AccessTools.Field(idle.GetType(), "from").SetValue(idle, GameClock.Instance.GetTime() - 60f); yield return Wait(1.5f); check("闲得不够久，不出门", trip() == null);
            AccessTools.Field(idle.GetType(), "from").SetValue(idle, GameClock.Instance.GetTime() - 121f); yield return until(() => doing() == "AIDupeExplore" && x() >= 5, 15f); Say($"  一天过了 {GameClock.Instance.GetCurrentCycleAsPercentage() * 100:0} %"); check("闲久了自己出门：" + last("bored"), doing() == "AIDupeExplore" && last("bored") != null);

            int rock = Grid.OffsetCell(home, 2, 3); DigTool.PlaceDig(rock); yield return until(() => doing() == "Dig", 10f); check("来了活就去干活", doing() == "Dig" && trip() == null); yield return until(() => !Grid.Solid[rock], 30f); check("活干完了", !Grid.Solid[rock]);

            yield return back(); id = offer(); choose(id); yield return until(() => x() >= 5, 15f); rest(60); yield return Wait(1.5f); check("叫她休息就停下", trip() == null && doing() != "AIDupeExplore"); rest(0);
            var enabled = AccessTools.Property(Type.GetType("AIDupe.AiIdeas, AIDupe"), "Enabled");
            yield return back(); id = offer(); choose(id); yield return until(() => x() >= 5, 15f); enabled.SetValue(null, false); AccessTools.Method(type, "StopOwnWork").Invoke(body, null); yield return Wait(1f); fresh(); check("关掉开关就停下，也不再提", trip() == null && offer() == 0); enabled.SetValue(null, true);

            yield return back(); check("换成热气之前可以去", offer() != 0); air(6, 11, 400f); yield return Wait(.3f); check("要穿过热气就不去", offer() == 0); air(-4, far, 295f); yield return Wait(.5f);
            for (int i = 4; i <= 9; i++) for (int j = 0; j <= 2; j++) SimMessages.ReplaceElement(Grid.OffsetCell(home, i, j), SimHashes.Water, CellEventLogger.Instance.DebugTool, 1000f, 295f); yield return Wait(.2f); check("要蹚深水就不去", offer() == 0);
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }
        IEnumerator Pending(string kind)
        {
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null);
            var options = (Newtonsoft.Json.Linq.JArray)((Newtonsoft.Json.Linq.JObject)AccessTools.Method(type, "Describe").Invoke(body, new object[] { false }))["options"];
            var idea = options.FirstOrDefault(o => o["own"] != null && ((string)o["what"]).StartsWith(kind == "问" ? "造" : kind)); if (idea == null) { Say("FAIL 没有可以" + kind + "的"); yield break; }
            AccessTools.Method(type, "Choose").Invoke(body, new object[] { (int)idea["id"], false }); yield return Wait(.3f);
            if (kind == "造") { AccessTools.Method(type, "Answer").Invoke(body, new object[] { true }); yield return Wait(.3f); }
            Say("  正在问 " + AccessTools.Property(type, "Asking").GetValue(body)); AccessTools.Property(Type.GetType("AIDupe.AiIdeas, AIDupe"), "Enabled").SetValue(null, false);
            Say("  带标签的单 " + Components.Prioritizables.Items.Count(x => x != null && x.HasTag("AiDupeOrder")));
        }

        IEnumerator NoPending()
        {
            var enabled = AccessTools.Property(Type.GetType("AIDupe.AiIdeas, AIDupe"), "Enabled"); int left = Components.Prioritizables.Items.Count(x => x != null && x.HasTag("AiDupeOrder"));
            Say((left == 0 ? "  成功 " : "FAIL ") + "读档后没有留下她的单"); var ctl = Type.GetType("AIDupe.AIDupeController, AIDupe"); Say((UnityEngine.Object.FindObjectsOfType<BuildingPreview>().Length == 0 && AccessTools.Property(ctl, "Asking").GetValue(AccessTools.Property(ctl, "Instance").GetValue(null)) == null ? "  成功 " : "FAIL ") + "读档后没有留下问的事和虚影"); Say(!(bool)enabled.GetValue(null) ? "  成功 开关还是关着" : "FAIL 开关没有存下来");
            DebugHandler.ToggleScreenshotMode(); var pod = Components.Telepads.Items[0]; at = pod.transform.position; Look(); SelectTool.Instance.Select(pod.GetComponent<KSelectable>());
            foreach (bool on in new[] { true, false, true })
            {
                yield return Wait(.7f); ScreenCapture.CaptureScreenshot($"{cfg[1]}/开关_{(on ? "关着" : "开着")}.png"); yield return Wait(.3f);
                var button = UnityEngine.Object.FindObjectsOfType<KButton>().FirstOrDefault(b => b.GetComponentsInChildren<LocText>().Any(t => t.text.Contains("自己找活"))); if (button == null) { Say("FAIL 菜单里没有开关"); yield break; }
                button.SignalClick(KKeyCode.Mouse0); yield return Wait(.2f); Say(((bool)enabled.GetValue(null) == on ? "  成功 " : "FAIL ") + "点一下，变成" + (on ? "开" : "关"));
            }
            SelectTool.Instance.Select(null); DebugHandler.ToggleScreenshotMode();
        }
        static string Perceived(SimHashes e) => System.Text.RegularExpressions.Regex.Replace(ElementLoader.FindElementByHash(e).name, "<[^>]*>", "");

        void See(string tag)
        {
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null);
            string state = AccessTools.Method(type, "Describe").Invoke(body, new object[] { false }).ToString();
            string part(string key) => System.Text.RegularExpressions.Regex.Replace(System.Text.RegularExpressions.Regex.Match(state, "\"" + key + "\": (\\{[^}]*\\}|\\[[^\\]]*\\]|\\w+)").Value, "\\s+", "");
            Say($"  {tag} {part("at")} {part("moreBuildings")}"); Say($"  {tag} {part("buildings")}");
        }

        IEnumerator Switch()
        {
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>();
            string Options(bool all) => string.Join("；", System.Text.RegularExpressions.Regex.Matches(AccessTools.Method(type, "Describe").Invoke(body, new object[] { all }).ToString(), "\"id\": (\\d+),\\s+\"what\": \"([^\"]+)\"").Cast<System.Text.RegularExpressions.Match>().Select(m => m.Groups[1].Value + " " + m.Groups[2].Value));
            var brick = Assets.GetBuildingDef("Tile"); var g = brick.Build(Grid.OffsetCell(home, 0, 2), Orientation.Neutral, null, brick.DefaultElements(), 293f, false);
            var cells = new[] { 2, 3, 4, 5 }.Select(x => Grid.OffsetCell(home, x, 0)).ToList();
            foreach (int c in cells) SimMessages.ReplaceElement(c, SimHashes.SandStone, CellEventLogger.Instance.DebugTool, 1800f, 295f);
            yield return Wait(.5f); foreach (int c in cells) DigTool.PlaceDig(c).GetComponent<Prioritizable>().SetMasterPriority(new PrioritySetting(PriorityScreen.PriorityClass.basic, 9));
            string last = null; string now() { string id = driver.GetCurrentChore()?.choreType.Id ?? "没有"; if (id != last) Say("    手上的事 " + id); last = id; return id; }
            IEnumerator until(string want, float max) { for (float a = Now; Now - a < max && now() != want;) { Heal(); yield return null; } }
            Hold = null; d.GetComponent<Brain>().Resume("shot"); yield return until("Dig", 15f); if (now() != "Dig") { Say("FAIL 她没去挖"); yield break; }
            g.GetComponent<Deconstructable>().QueueDeconstruction(false); for (float a = Now; Now - a < 1f;) { Heal(); now(); yield return null; }
            string few = Options(false), many = Options(true); Say($"  平时看到：{few}"); Say($"  你说话时看到：{many}");
            var hit = many.Split('；').FirstOrDefault(o => o.Contains("拆")); if (hit == null || few.Contains("拆")) { Say("FAIL 列表不对"); yield break; }
            AccessTools.Method(type, "Choose").Invoke(body, new object[] { int.Parse(hit.Split(' ')[0]), true });
            yield return until("Deconstruct", 5f); Say(now() == "Deconstruct" ? "  成功 放下挖掘去拆了" : "FAIL 没有换活");
            float began = Now; yield return until("Dig", 20f); string back = now(); Say($"  拆了 {Now - began:0.0} 秒"); yield return Wait(.5f); Say(back == "Dig" && g == null ? "  成功 拆完接着挖" : "FAIL 没有拆完回去挖");
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }

        IEnumerator Rest()
        {
            var type = Type.GetType("AIDupe.AIDupeController, AIDupe"); var body = AccessTools.Property(type, "Instance").GetValue(null); var driver = d.GetComponent<ChoreDriver>();
            var cells = Enumerable.Range(2, 5).Select(x => Grid.OffsetCell(home, x, 0)).ToList();
            foreach (int c in cells) SimMessages.ReplaceElement(c, SimHashes.SandStone, CellEventLogger.Instance.DebugTool, 1500f, 295f);
            yield return Wait(.5f); foreach (int c in cells) DigTool.PlaceDig(c);
            string last = null; int left() => cells.Count(c => Grid.Solid[c]);
            bool digging() { string id = driver.GetCurrentChore()?.choreType.Id ?? "没有"; if (id != last) Say($"    手上的事 {id}，还剩 {left()} 格"); last = id; return id == "Dig"; }
            IEnumerator until(bool want, float max) { for (float a = Now; Now - a < max && digging() != want;) { Heal(); yield return null; } }
            Hold = null; d.GetComponent<Brain>().Resume("shot");
            yield return until(true, 15f); if (!digging()) { Say("FAIL 她没去挖"); yield break; }
            AccessTools.Method(type, "Rest").Invoke(body, new object[] { 30 }); yield return null; int before = left(); float start = GameClock.Instance.GetTime(); bool worked = false;
            while (GameClock.Instance.GetTime() - start < 27f) { Heal(); worked |= digging(); yield return null; }
            Say(worked || left() != before ? "FAIL 休息时还在挖" : "  成功 休息时没有挖");
            yield return until(true, 15f); Say(digging() ? "  成功 歇够了接着挖" : "FAIL 歇够了没有接着挖");
            AccessTools.Method(type, "Rest").Invoke(body, new object[] { 600 }); yield return until(false, 3f); Say(digging() ? "FAIL 第二次没停" : "  成功 又停下了");
            AccessTools.Method(type, "Rest").Invoke(body, new object[] { 0 }); yield return until(true, 10f); Say(digging() ? "  成功 叫她干活就提前结束" : "FAIL 没有提前结束");
            d.GetComponent<Brain>().Suspend("shot"); driver.StopChore(); Hold = d.gameObject;
        }

        /// <summary>用真的菜单按钮和输入框走一遍。没开 dsh 时会拍到“听不见”的提示。</summary>
        IEnumerator Chat(string tag, string words)
        {
            int n = 0; void Snap() => ScreenCapture.CaptureScreenshot($"{cfg[1]}/{tag}_{n++:000}.png");
            Func<string, object> own = f => AccessTools.Field(Type.GetType("AIDupe.ChatBox, AIDupe"), f).GetValue(AccessTools.Field(Type.GetType("AIDupe.ChatBox, AIDupe"), "current").GetValue(null));
            var box = AccessTools.Field(Type.GetType("AIDupe.ChatBox, AIDupe"), "current"); var hub = Type.GetType("AIDupe.EventHub, AIDupe");
            DebugHandler.ToggleScreenshotMode(); Look(); SelectTool.Instance.Select(d.GetComponent<KSelectable>()); yield return Wait(1f); Snap(); yield return Wait(.3f);
            Say("  图标 " + (Assets.GetSprite("crew_state_chatty") != null) + "，大脑在线 " + AccessTools.Property(hub, "HasListener").GetValue(null));
            var menu = UnityEngine.Object.FindObjectsOfType<KButton>().FirstOrDefault(b => b.GetComponentsInChildren<LocText>().Any(t => t.text == "说话"));
            if (menu == null) { Say("FAIL 菜单里没有说话按钮"); yield break; }
            menu.SignalClick(KKeyCode.Mouse0); yield return Wait(.5f);
            if (box.GetValue(null) == null) { Say("FAIL 输入框没有打开"); yield break; }
            var input = (KInputTextField)own("input"); Say("  正在输入 " + input.isFocused); Snap(); yield return Wait(.3f);
            input.text = words; yield return Wait(.3f); Snap(); yield return Wait(.3f);
            input.onSubmit.Invoke(input.text); yield return Wait(.5f); Say($"  发送后剩下“{input.text}”，还在输入 {input.isFocused}"); Snap();
            var bubble = UnityEngine.Object.FindObjectsOfType<Canvas>().FirstOrDefault(c => c.name == "AIDupeSpeech"); string last = "";
            Say($"  缩放：输入框 {input.transform.lossyScale.x:0.00}，气泡 {(bubble == null ? "没有" : bubble.scaleFactor.ToString("0.00"))}");
            for (float a = Now; Now - a < 15f;)
            {
                string t = bubble == null ? "" : string.Join("", bubble.GetComponentsInChildren<TMPro.TextMeshProUGUI>().Select(x => x.text));
                if (t != last) { Say($"  {Now - a:0.0} 秒 气泡“{t}”"); last = t; yield return Wait(.2f); Snap(); }
                yield return null;
            }
            UnityEngine.EventSystems.EventSystem.current.SetSelectedGameObject(null); yield return Wait(.5f);
            Say(box.GetValue(null) == null ? "  点别处后关掉了" : "FAIL 点别处后没有关掉"); Snap(); yield return Wait(.3f);
            SelectTool.Instance.Select(null); DebugHandler.ToggleScreenshotMode(); yield return Wait(.3f);
        }

        List<GameObject> tubes;
        void Tube(int[] p)
        {
            var cells = new List<int> { Grid.OffsetCell(home, p[0], p[1]) }; var def = Assets.GetBuildingDef("TravelTube");
            for (int i = 2; i < p.Length; i += 2)
            {
                int end = Grid.OffsetCell(home, p[i], p[i + 1]), dx = Math.Sign(p[i] - p[i - 2]), dy = Math.Sign(p[i + 1] - p[i - 1]);
                while (cells[cells.Count - 1] != end) cells.Add(Grid.OffsetCell(cells[cells.Count - 1], dx, dy));
            }
            var made = cells.Select(c => def.Build(c, Orientation.Neutral, null, new List<Tag> { SimHashes.Steel.CreateTag() }, 293f, false)).ToList(); tubes = made;  // 用钢，测试存档太热，塑料的会化掉
            for (int i = 0; i < cells.Count; i++)
            {
                UtilityConnections q = 0;
                foreach (int j in new[] { i - 1, i + 1 }) if (j >= 0 && j < cells.Count) q |= UtilityConnectionsExtensions.DirectionFromToCell(cells[i], cells[j]);
                made[i].GetComponent<KAnimGraphTileVisualizer>().UpdateConnections(q); made[i].GetComponent<KAnimGraphTileVisualizer>().Refresh();
            }
        }

        IEnumerator Go(string tag, int c)
        {
            nav.UpdateProbe(true); yield return Wait(.2f);  // 她停着不想事情，寻路要手动刷新
            if (!nav.CanReach(c)) { Say("FAIL 走不到 " + tag); yield break; }
            var chores = d.GetComponent<ChoreDriver>(); if (chores.GetCurrentChore() != null) chores.StopChore();
            nav.GoTo(c); float a = Now, end = 0;
            yield return Film(tag, 9f, () =>
            {
                if (!nav.IsMoving() && Now - a > .3f) { if (Grid.PosToCell(d) != c) nav.GoTo(c); else if (end == 0) end = Now + .25f; }
                return end == 0 || Now < end;
            });
        }

        IEnumerator Suit(string id, string look)
        {
            var kit = d.GetEquipment(); var old = kit.GetSlot(Db.Get().AssignableSlots.Suit)?.assignable;
            if (old != null) { old.Unassign(); yield return Wait(.5f); Util.KDestroyGameObject(old.gameObject); }
            if (id == null) yield break;
            if (look != null)
            {
                var suits = (IDictionary)Type.GetType("AIDupe.AiAnims, AIDupe").GetField("Suits", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static).GetValue(null); suits[new Tag(id)] = suits[new Tag(look)];
            }
            var g = Util.KInstantiate(Assets.GetPrefab(id), d.transform.GetPosition()); g.SetActive(true);
            var suit = g.GetComponent<Equippable>(); yield return Wait(.3f);  // 先等它出现，不然会穿两次
            var jet = g.GetComponent<JetSuitTank>(); if (jet != null) jet.amount = 100f;  // 穿上时没有燃料就飞不起来
            suit.Assign(d.assignableProxy.Get()); g.GetComponent<EquippableWorkable>()?.CancelChore("shot"); d.GetEquipment().Equip(suit); yield return Wait(.2f);
            var tank = g.GetComponent<SuitTank>(); if (tank != null) tank.storage.AddGasChunk(SimHashes.Oxygen, tank.capacity, 300f, byte.MaxValue, 0, false);
            Say((suit.isEquipped ? "  穿上 " : "FAIL 没穿上 ") + id);
        }

        IEnumerator Fall(string tag, int c)
        {
            float a = Now, end = 0; var fall = d.GetSMI<FallMonitor.Instance>();
            d.transform.SetPosition(Grid.CellToPosCBC(c, Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor);
            yield return Film(tag, 9f, () =>
            {
                // 平时落地后由她自己的下一件事接着放动作；测试里她不找活干，所以替她站好
                if (end == 0 && Now - a > .3f && fall.IsInsideState(fall.sm.standing)) { end = Now + .3f; Say("  落地"); k.Play("idle_default", KAnim.PlayMode.Loop); }
                return end == 0 || Now < end;
            });
        }

        MinionIdentity friend;
        IEnumerator Together(string tag, string kind, float x, string cut)
        {
            if (friend == null)  // 测试存档里的同伴都伤得很重，临时放一个健康的
            {
                var g = Util.KInstantiate(Assets.GetPrefab(BaseMinionConfig.GetMinionIDForModel(GameTags.Minions.Models.Standard)), at + Vector3.right); g.SetActive(true);
                new MinionStartingStats(GameTags.Minions.Models.Standard, false, null, null, true).Apply(g); friend = g.GetComponent<MinionIdentity>(); yield return Wait(.5f);
                friend.GetSMI<ScaldingMonitor.Instance>()?.StopSM("shot"); friend.GetComponent<Brain>().Suspend("shot"); friend.GetComponent<ChoreDriver>().StopChore();
            }
            var mate = friend;
            d.transform.SetPosition(at); nav.SetCurrentNavType(NavType.Floor); mate.GetComponent<Navigator>().SetCurrentNavType(NavType.Floor);
            mate.transform.SetPosition(Grid.CellToPosCBC(Grid.OffsetCell(home, (int)x, 0), Grid.SceneLayer.Move)); Mate = mate.gameObject; var mk = mate.GetComponent<KBatchedAnimController>(); mk.Play("idle_default", KAnim.PlayMode.Loop); k.Play("idle_default", KAnim.PlayMode.Loop);
            foreach (var m in new[] { d, mate }) { m.GetComponent<Brain>().Resume("shot"); m.GetComponent<Navigator>().UpdateProbe(true); Comfort(m); }
            for (float w = Now; Now - w < 2f;) { Heal(); yield return null; } object social = Social; var type = social.GetType();
            foreach (var f in new[] { "HugChance", "CheerChance" }) AccessTools.Field(type, f).SetValue(null, 1f);
            AccessTools.Field(type, "nextTime").SetValue(social, 0f); ((IDictionary)AccessTools.Field(type, "last").GetValue(social)).Clear();
            if (kind == "chat") { var tune = TuningData<ConversationManager.Tuning>.Get(); Say($"  最多 {tune.maxUtterances} 句，距离 {tune.maxDistance}，开始前 {tune.delayBeforeStart}，间隔 {tune.delayBetweenUtterances}，一句 {tune.speakTime}，再聊 {tune.minionCooldownTime}"); }
            float limit = kind == "chat" ? 90f : 14f, a = Now, end = 0, stop = F(cut); bool seen = false; string last = "";
            if (kind == "work") { var w = (IDictionary)AccessTools.Field(type, "work").GetValue(social); foreach (var m in new[] { d, mate }) w[m] = ((Chore)null, GameClock.Instance.GetTime()); }
            else if (kind != "chat") { var b = AccessTools.Method(type, "Begin"); b.Invoke(social, new[] { Enum.Parse(b.GetParameters()[0].ParameterType, kind), mate }); }
            Func<bool> each = () =>
            {
                Heal(); Talk(kind); if (Meeting != null && !seen) { seen = true; Say($"  开始，等了 {Now - a:0.0} 秒"); a = Now; }
                var an = mk.GetCurrentAnim(); string id = $"{an.animFile.name}.{an.name}"; if (id != last) Say($"    同伴 {id} 她 {d.transform.GetPosition()} 同伴 {mate.transform.GetPosition()} 朝左 {d.GetComponent<Facing>().GetFacing()} {mate.GetComponent<Facing>().GetFacing()}"); last = id;
                if (stop > 0 && seen && Now - a > stop) { stop = 0; Say("  打断同伴"); mate.GetComponent<ChoreDriver>().StopChore(); }
                if (seen && Meeting == null && end == 0) { end = Now + .6f; Say("  结束"); }
                return end == 0 || Now < end;
            };
            while (kind == "chat" && !seen && Now - a < limit) { each(); yield return null; }  // 聊天要等很久，开始抱了才拍
            yield return Film(tag, limit, each); Say(seen ? "  成功 " + tag : "FAIL 没有一起做 " + tag);
            foreach (var m in new[] { d, mate }) { m.GetComponent<Brain>().Suspend("shot"); m.GetComponent<ChoreDriver>().StopChore(); }
            Mate = null; yield return Wait(.5f);
        }

        int talked;
        void Talk(string kind)
        {
            if (kind != "chat") return; object[] q = { d, null }; var cm = UnityEngine.Object.FindObjectOfType<ConversationManager>(); if (cm == null) return;
            var map = (IDictionary)AccessTools.Field(typeof(ConversationManager), "minionConversations").GetValue(cm); if (!map.Contains(d)) return; var c = (Conversation)map[d];
            if (c != null && c.numUtterances != talked) { talked = c.numUtterances; Say($"    第 {talked} 句 {c.lastTopic?.mode}"); }
        }

        IEnumerator Clip(string tag, KAnimFile file, string name, float sec)
        {
            if (file == null) { Say("FAIL 没有这个动作文件"); yield break; }
            d.transform.SetPosition(at); nav.SetCurrentNavType(stance); Look();
            k.AddAnimOverrides(file, 100); k.Play(name, KAnim.PlayMode.Loop);
            yield return Film(tag, sec, () => { if (k.GetCurrentAnim().name != name) k.Play(name, KAnim.PlayMode.Loop); return true; }, false);
            k.RemoveAnimOverrides(file);
        }

        IEnumerator Work(string tag, string id, float sec)
        {
            string kind = null; if (id.Contains(":")) { var q = id.Split(':'); id = q[0]; kind = q[1]; }
            var def = Assets.GetBuildingDef(id); GameObject g = null; string why = "";
            if (def == null) { Say("FAIL 没有这种建筑 " + id); yield break; }
            for (int r = 0; r <= 12 && g == null; r++) foreach (int s in new[] { 1, -1 })
            {
                int c = Grid.OffsetCell(home, s * r, 0);
                if (!def.IsValidPlaceLocation(null, c, Orientation.Neutral, out why) || !def.IsValidBuildLocation(null, c, Orientation.Neutral, false, out why)) continue;
                g = def.Build(c, Orientation.Neutral, null, def.DefaultElements(), 293f, false); break;
            }
            if (g == null) { Say("FAIL 附近放不下 " + id + "：" + why); yield break; }
            yield return Wait(.6f);
            var wk = g.GetComponents<Workable>().FirstOrDefault(w => kind != null ? w.GetType().Name == kind : w.overrideAnims != null && w.overrideAnims.Any(f => f != null && f.name.StartsWith("anim_interacts")));
            // 娱乐设施的工作挂在机器旁边另建的物体上（每个座位一个），动作要用的时候才定
            if (wk == null) wk = UnityEngine.Object.FindObjectsOfType<Workable>().Where(w => w.GetType().Name == (kind ?? id + "Workable") && ((Vector2)(w.transform.position - g.transform.position)).magnitude < 6f).OrderBy(w => ((Vector2)(w.transform.position - g.transform.position)).magnitude).FirstOrDefault();
            if (wk == null) { Say("FAIL 这台机器上找不到带动作的工作：" + string.Join(",", g.GetComponents<Workable>().Select(w => w.GetType().Name))); yield break; }
            d.transform.SetPosition(Grid.CellToPosCBC(Grid.PosToCell(wk), Grid.SceneLayer.Move)); nav.SetCurrentNavType(NavType.Floor); Say("  " + wk.GetType().Name);
            yield return Use(tag, wk, sec);
            Util.KDestroyGameObject(g); yield return Wait(.2f); d.transform.SetPosition(at);
        }

        IEnumerator Aim(string tag, int dx, int dy, bool build, float sec)
        {
            d.transform.SetPosition(at); nav.SetCurrentNavType(stance); int c = Grid.OffsetCell(home, dx, dy); GameObject g;
            if (Grid.Foundation[c]) { Say("FAIL 目标是砖块，不能用"); yield break; }
            if (build)
            {
                if (Grid.Solid[c]) SimMessages.Dig(c);
                yield return Wait(.4f);
                var def = Assets.GetBuildingDef("Tile"); g = def.Instantiate(Grid.CellToPosCBC(c, def.SceneLayer), Orientation.Neutral, def.DefaultElements(), 0);
            }
            else
            {
                if (!Grid.Solid[c]) SimMessages.ReplaceElement(c, SimHashes.Granite, CellEventLogger.Instance.DebugTool, 2000f, 293f);
                yield return Wait(.4f); g = DigTool.PlaceDig(c);
            }
            if (g == null) { Say("FAIL 没有目标"); yield break; }
            yield return Wait(.1f); d.transform.SetPosition(at); nav.SetCurrentNavType(stance); Look();
            yield return Use(tag, build ? (Workable)g.GetComponent<Constructable>() : g.GetComponent<Diggable>(), sec);
            if (g != null) Util.KDestroyGameObject(g);
            if (!build && Grid.Solid[c]) SimMessages.Dig(c);
            yield return Wait(.2f);
        }

        /// <summary>走游戏自己的工作流程（开始、循环、结束），但位置固定，进度不会做完。</summary>
        IEnumerator Use(string tag, Workable wk, float sec)
        {
            var w = d.GetComponent<WorkerBase>(); float a = Now; bool stop = false;
            w.StartWork(new WorkerBase.StartWorkInfo(wk)); var p = d.transform.GetPosition();  // 开始工作时、进浴缸和风洞时游戏会给她换前后层次（z），所以只按住 x、y
            yield return Film(tag, sec + 1f, () =>
            {
                if (stop) return true;
                if (wk == null || w.GetWorkable() == null) { Say("  工作提前结束"); stop = true; }
                else if (Now - a > sec) { w.StopWork(); stop = true; }
                else { p.z = d.transform.GetPosition().z; d.transform.SetPosition(p); if (!(wk is Diggable)) wk.WorkTimeRemaining = 1000f; w.Work(Time.deltaTime); }
                return true;
            });
        }
    }
}
