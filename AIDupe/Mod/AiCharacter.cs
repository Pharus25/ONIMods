using System;
using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace AIDupe
{
    /// <summary>
    /// AI 小人是谁：简介和性格由大脑提前写好一个，没有时用内置的。
    /// 游戏里的名字由玩家在模组配置里定，这里的名字只用来让大脑别写出重复的人。
    /// </summary>
    internal sealed class AiCharacter
    {
        internal const int MaxName = 12;
        private const int MaxAbout = 120;
        private const int MaxPersona = 500;

        private static readonly AiCharacter[] BuiltIn =
        {
            new AiCharacter("阿澈", "总在琢磨这颗星球为什么是这样的人。",
                "好奇心重，见到没见过的东西就想凑近看看。说话轻快，爱打比方。做事容易分心，但答应别人的事一定会做完。"),
            new AiCharacter("老姜", "嘴上抱怨不停，手里的活却从不落下。",
                "嘴硬心软，讲究实际，看不惯浪费。说话简短，常带点冷幽默。不擅长表达关心，会用帮忙干活来代替。"),
            new AiCharacter("小满", "觉得只要有氧气和朋友，日子就不算坏。",
                "温和乐观，很在意身边的人开不开心。说话柔和，喜欢记住别人的小事。胆子不大，遇到危险会先害怕再硬着头皮上。")
        };

        private static readonly object Gate = new object();
        private static AiCharacter next;
        private static bool nextLoaded;

        internal readonly string Name;
        internal readonly string About;
        internal readonly string Persona;

        private AiCharacter(string name, string about, string persona)
        {
            Name = name;
            About = about;
            Persona = persona;
        }

        private static string NextFile => Path.Combine(BridgeServer.HomeDir, "next-character.json");

        /// <summary>还没有准备好下一个角色，需要大脑写一个。</summary>
        internal static bool Wanted
        {
            get
            {
                lock (Gate) return Next() == null;
            }
        }

        /// <summary>收下大脑写的角色，留给下一个来到殖民地的 AI 小人。</summary>
        internal static JObject Prepare(JObject json)
        {
            AiCharacter character = Parse(json)
                ?? throw new BridgeException("bad_request", "名字、简介和性格都要写。");
            lock (Gate)
            {
                if (Next() != null) throw new BridgeException("not_wanted", "已经有一个角色在等着了。");
                WriteFile(NextFile, character);
                next = character;
            }
            Log.Info("下一个 AI 小人准备好了：" + character.Name);
            return new JObject { ["name"] = character.Name };
        }

        /// <summary>取出准备好的角色。每个角色只用一次。</summary>
        internal static AiCharacter Take()
        {
            lock (Gate)
            {
                AiCharacter character = Next();
                if (character == null) return BuiltIn[UnityEngine.Random.Range(0, BuiltIn.Length)];
                next = null;
                try { File.Delete(NextFile); }
                catch (Exception e) { Log.Warn("无法删除用过的角色：" + e.Message); }
                return character;
            }
        }

        internal static AiCharacter Load(string id) => ReadFile(FileOf(id));

        internal void Save(string id)
        {
            try { WriteFile(FileOf(id), this); }
            catch (Exception e) { Log.Warn("无法保存 AI 小人的角色：" + e.Message); }
        }

        /// <summary>和他的记忆放在同一个文件夹，插件也会读它来避免重名。</summary>
        private static string FileOf(string id) => Path.Combine(BridgeServer.HomeDir, "dupes", id, "character.json");

        private static AiCharacter Next()
        {
            if (!nextLoaded)
            {
                next = ReadFile(NextFile);
                nextLoaded = true;
            }
            return next;
        }

        private static AiCharacter Parse(JObject json)
        {
            string name = Clean(json.Value<string>("name"), MaxName);
            string about = Clean(json.Value<string>("about"), MaxAbout);
            string persona = Clean(json.Value<string>("persona"), MaxPersona);
            return name == "" || about == "" || persona == "" ? null : new AiCharacter(name, about, persona);
        }

        /// <summary>去掉游戏会当成格式的标签和换行，并限制长度。</summary>
        internal static string Clean(string text, int max)
        {
            text = Perception.Plain(text).Replace('\r', ' ').Replace('\n', ' ').Trim();
            return text.Length > max ? text.Substring(0, max) : text;
        }

        private static AiCharacter ReadFile(string file)
        {
            try { return File.Exists(file) ? Parse(JObject.Parse(File.ReadAllText(file))) : null; }
            catch (Exception e)
            {
                Log.Warn("无法读取角色 " + file + "：" + e.Message);
                return null;
            }
        }

        private static void WriteFile(string file, AiCharacter character)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(file));
            File.WriteAllText(file, new JObject
            {
                ["name"] = character.Name,
                ["about"] = character.About,
                ["persona"] = character.Persona
            }.ToString());
        }
    }

    /// <summary>
    /// 存档里的 AI 标记。它只是小人身上的一个标签，停用模组后游戏会忽略它，他就是普通小人。
    /// </summary>
    internal static class AiMark
    {
        private const string Prefix = "AiDupe_"; // 写在存档里，改了就认不出旧存档里的他，所以仍是 Ai
        internal const int IdLength = 12;

        /// <summary>刚来到殖民地、还没被控制器接管的那一个。</summary>
        internal static string Newborn { get; set; }

        internal static void Create(GameObject go, AiCharacter character)
        {
            string id = Guid.NewGuid().ToString("N").Substring(0, IdLength);
            character.Save(id);
            Put(go, id);
            Newborn = id;
        }

        internal static void Put(GameObject go, string id)
        {
            go.GetComponent<KPrefabID>().AddTag(new Tag(Prefix + id), serialize: true);
            AiLook.Wear(go);
        }

        /// <summary>AI 小人的唯一编号，普通小人返回 null。</summary>
        internal static string IdOf(Component component)
        {
            KPrefabID prefab = component == null ? null : component.GetComponent<KPrefabID>();
            return prefab == null ? null : Find(prefab, Prefix);
        }

        /// <summary>找出以 prefix 开头的标签里的编号，没有就返回 null。</summary>
        internal static string Find(KPrefabID prefab, string prefix)
        {
            foreach (Tag tag in prefab.Tags)
            {
                string name = tag.Name;
                if (name == null || !name.StartsWith(prefix, StringComparison.Ordinal)) continue;
                string id = name.Substring(prefix.Length);
                if (IsValid(id)) return id;
            }
            return null;
        }

        /// <summary>编号会用作文件夹名和文件名，而存档可能来自别人，所以只接受自己生成的格式。</summary>
        private static bool IsValid(string id)
        {
            if (id.Length != IdLength) return false;
            foreach (char c in id)
                if (!(c >= '0' && c <= '9' || c >= 'a' && c <= 'f')) return false;
            return true;
        }

        internal static MinionIdentity FindLiving()
        {
            foreach (MinionIdentity identity in Components.LiveMinionIdentities.Items)
                if (identity != null && !identity.gameObject.HasTag(GameTags.Dead) && IdOf(identity) != null)
                    return identity;
            return null;
        }

        /// <summary>殖民地里有没有活着的 AI 小人，包括正待在火箭里的。</summary>
        internal static bool AnyLiving() => Everyone().Count > 0;

        /// <summary>活着的 AI 小人，包括正待在火箭里的。正常情况下最多一个。</summary>
        internal static List<KPrefabID> Everyone()
        {
            var found = new List<KPrefabID>();
            MinionIdentity living = FindLiving();
            if (living != null) found.Add(living.GetComponent<KPrefabID>());
            foreach (MinionStorage storage in Components.MinionStorages.Items)
            {
                if (storage == null) continue;
                foreach (MinionStorage.Info info in storage.GetStoredMinionInfo())
                {
                    KPrefabID stored = info.serializedMinion?.Get();
                    if (IdOf(stored) != null) found.Add(stored);
                }
            }
            return found;
        }
    }
}
