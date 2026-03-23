using Newtonsoft.Json;
using PeterHan.PLib.Options;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;

namespace QuickerOnTheLadder
{
    [JsonObject(MemberSerialization.OptIn)]
    [ConfigFile("Controler.json", true, false)]
    [RestartRequired]
    public class ModSettings
    {
        [Option("梯子攀爬速度", "climbing speed of ladder", null, Format = "F0")]
        [Limit(1f, 10f)]
        [JsonProperty]
        public float ladder { get; set; } = 1f;

        [Option("塑料梯子攀爬速度", "climbing speed of plastic ladder", null, Format = "F0")]
        [Limit(1f, 10f)]
        [JsonProperty]
        public float plasticLadder { get; set; } = 1f;

        [Option("梯床攀爬速度", "climbing speed of ladder bed", null, Format = "F0")]
        [Limit(1f, 10f)]
        [JsonProperty]
        public float ladderBed { get; set; } = 1f;
    }
}
