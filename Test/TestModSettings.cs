using Newtonsoft.Json;
using PeterHan.PLib.Options;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;

namespace Test
{
    [JsonObject(MemberSerialization.OptIn)]
    [ConfigFile("Controler.json", true, false)]
    [RestartRequired]
    public class TestModSettings
    {
        [Option("氧气输出速率", "oxygen output rate", null, Format = "F0")]//配置项显示
        [Limit(1f, 100f)]//数值范围
        [JsonProperty]
        public float a1 { get; set; } = 1f;//默认值

        [Option("氢气输出速率", "hydrogen output rate", null)]
        [Limit(1f, 100f)]
        [JsonProperty]
        public float a2 { get; set; } = 2f;
    }
}
