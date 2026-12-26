using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using PeterHan.PLib.Options;

namespace AiDupe
{
    /// <summary>
    /// 玩家在游戏的模组列表里点“选项”改的设置，存在 mods/config/AiDupe/ 里，重装模组也不会丢。
    /// 用到时都读 Current，所以改完马上生效，不用重启游戏。
    /// </summary>
    [JsonObject(MemberSerialization.OptIn)]
    [ConfigFile("config.json", true, true)]
    public sealed class ModSettings : IOptions
    {
        private const string DefaultName = "大肥鱼";

        internal static ModSettings Current { get; private set; } = new ModSettings();

        internal static void Load()
        {
            try { Directory.CreateDirectory(Path.GetDirectoryName(POptions.GetConfigFilePath(typeof(ModSettings)))); } // 没有文件夹时 PLib 会在日志里报错
            catch (Exception e) { Log.Warn("无法建立放设置的文件夹：" + e.Message); }
            Current = POptions.ReadSettings<ModSettings>() ?? new ModSettings();
        }

        [Option("名字")]
        [Limit(1, AiCharacter.MaxName)]
        [JsonProperty]
        public string Name { get; set; } = DefaultName;

        [Option("气泡大小（%）")]
        [Limit(50, 200)]
        [JsonProperty]
        public int BubbleSize { get; set; } = 75;

        [Option("每天最多思考几次", Format = "F0")] // 不写 Format，上限会显示成 2E+03
        [Limit(1, 2000)]
        [JsonProperty]
        public int ThoughtsPerDay { get; set; } = 300;

        /// <summary>整理过的名字，不会是空的。</summary>
        internal string DupeName
        {
            get
            {
                string name = AiCharacter.Clean(Name, AiCharacter.MaxName);
                return name == "" ? DefaultName : name;
            }
        }

        /// <summary>插件要用的设置，每次来取消息时带给它。名字和插件的设置一致。</summary>
        internal JObject ForBrain() => new JObject { ["dailyLimit"] = ThoughtsPerDay };

        public IEnumerable<IOptionsEntry> CreateOptions() => Enumerable.Empty<IOptionsEntry>();

        /// <summary>玩家点了确定，这个对象就是新的设置。</summary>
        public void OnOptionsChanged() => Current = this;
    }
}
