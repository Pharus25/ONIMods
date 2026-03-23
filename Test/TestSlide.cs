using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;

namespace Test
{
    public class TestSlide : KMonoBehaviour, ISliderControl, IIntSliderControl
    {
        public string SliderTitleKey
        {
            get
            {
                return "Title";
            }
        }

        public string SliderUnits
        {
            get
            {
                return "";
            }
        }

        public float GetSliderMax(int index)
        {
            return 300f;
        }

        public float GetSliderMin(int index)
        {
            return 100f;
        }

        public string GetSliderTooltip(int index)
        {
            return "Tooltip";
        }

        public string GetSliderTooltipKey(int index)
        {
            return "TooltipKey";
        }

        public float GetSliderValue(int index)
        {
            return 0f;
        }

        public void SetSliderValue(float percent, int index)
        {
            
        }

        public int SliderDecimalPlaces(int index)
        {
            return 0;
        }
    }
}
