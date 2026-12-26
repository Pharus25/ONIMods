using STRINGS;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;

namespace WaterBoiler
{
    public class STRINGS
    {
        public class BUILDINGS
        {
            public class PREFABS
            {
                public class WATERBOILER
                {
                    public static LocString NAME = UI.FormatAsLink("Water Boiler", "WATERBOILER");
                    public static LocString DESC = "By applying pressure inside the container, higher temperature steam can be created.";
                    public static LocString EFFECT = "Converts " + UI.FormatAsLink("Water ", "WATER") + "into " + UI.FormatAsLink("Steam", "STEAM") + ".\n\nThe more the water has to be heated, the more " + UI.FormatAsLink("Power", "POWER") + " it uses: 6 W per °C, and at least 200 W.";
                    public static LocString TITLE = "Temperature Adjustment";
                    public static LocString SLIDERTOOLTIP = "Unit:°C\nHotter steam uses more power";
                }
            }
        }
    }
}
