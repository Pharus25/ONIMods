using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json.Linq;

namespace AiDupe
{
    /// <summary>
    /// 让记忆跟着存档走。插件把记忆写在存档外面的 memory.json 里，所以每次存档都备份一份，
    /// 备份的编号写进存档；读档时换回那一份，没存档的事他就不记得了。
    /// </summary>
    internal static class AiMemory
    {
        private const string Prefix = "AiDupeMemory_";
        private const string Empty = "{}"; // 还没有记忆

        /// <summary>存档前备份。标签只留在存档里，存完就由 AfterSave 去掉。</summary>
        internal static void BeforeSave()
        {
            foreach (KPrefabID dupe in AiMark.Everyone())
            {
                try
                {
                    string id = AiMark.IdOf(dupe), text = Read(FileOf(id)), key = KeyOf(text);
                    string copy = CopyOf(id, key);
                    if (!File.Exists(copy)) Write(copy, text);
                    dupe.AddTag(new Tag(Prefix + key), serialize: true);
                }
                catch (Exception e) { Log.Warn("无法备份 AI 小人的记忆：" + e.Message); } // 不能影响存档
            }
        }

        internal static void AfterSave()
        {
            foreach (KPrefabID dupe in AiMark.Everyone()) TakeKey(dupe);
        }

        /// <summary>刚读档时，把记忆换回存档那一刻的。以前的存档没有编号，记忆保持原样。</summary>
        internal static void Restore()
        {
            foreach (KPrefabID dupe in AiMark.Everyone())
            {
                string key = TakeKey(dupe);
                if (key == null) continue;
                try
                {
                    string id = AiMark.IdOf(dupe), copy = CopyOf(id, key);
                    if (KeyOf(Read(FileOf(id))) == key) continue; // 存档后没有变过，原来的会话也接着用
                    if (!File.Exists(copy))
                    {
                        Log.Warn("找不到这个存档的记忆备份，AI 小人的记忆保持原样");
                        continue;
                    }
                    JObject memory = JObject.Parse(Read(copy));
                    memory["session"] = null; // 原来的会话里有存档以后的事，换一个新的
                    Write(FileOf(id), memory.ToString());
                    Log.Info("AI 小人的记忆回到了存档的时候");
                }
                catch (Exception e) { Log.Warn("无法还原 AI 小人的记忆：" + e.Message); }
            }
        }

        /// <summary>取下记忆编号，没有就返回 null。</summary>
        private static string TakeKey(KPrefabID dupe)
        {
            string key = AiMark.Find(dupe, Prefix);
            if (key != null) dupe.RemoveTag(new Tag(Prefix + key));
            return key;
        }

        private static string FileOf(string id) => Path.Combine(BridgeServer.HomeDir, "dupes", id, "memory.json");

        private static string CopyOf(string id, string key) => Path.Combine(BridgeServer.HomeDir, "dupes", id, "saves", key + ".json");

        /// <summary>编号由内容算出，内容相同的存档共用一份备份。</summary>
        private static string KeyOf(string text)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(text)))
                    .Replace("-", "").Substring(0, AiMark.IdLength).ToLowerInvariant();
        }

        /// <summary>插件可能正好要换掉这个文件，所以读的时候不锁住它。</summary>
        private static string Read(string file)
        {
            if (!File.Exists(file)) return Empty;
            using (var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            using (var reader = new StreamReader(stream, Encoding.UTF8))
                return reader.ReadToEnd();
        }

        /// <summary>先写临时文件再替换，中途退出也不会损坏原来的内容。</summary>
        private static void Write(string file, string text)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(file));
            string temp = file + ".new";
            File.WriteAllText(temp, text);
            if (File.Exists(file)) File.Replace(temp, file, null);
            else File.Move(temp, file);
        }
    }
}
