using System;
using System.Runtime.CompilerServices;
using HarmonyLib;
using KSerialization;
using UnityEngine;

namespace WaterBoiler
{
    public class TemperatureControl : KMonoBehaviour, ISliderControl, IIntSliderControl
    {
        protected override void OnSpawn()
        {
            base.OnSpawn();
            // The converters start at their default temperature after loading, so apply the saved setting again.
            UpdateTemperature();
        }

        public string SliderTitleKey
        {
            get
            {
                return "STRINGS.BUILDINGS.PREFABS.WATERBOILER.TITLE";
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
            return Strings.Get(this.GetSliderTooltipKey(0));
        }

        public string GetSliderTooltipKey(int index)
        {
            return "STRINGS.BUILDINGS.PREFABS.WATERBOILER.SLIDERTOOLTIP";
        }

        public float GetSliderValue(int index)
        {
            return this.range;
        }

        public void SetSliderValue(float percent, int index)
        {
            this.range = percent;
            UpdateTemperature();
        }

        public int SliderDecimalPlaces(int index)
        {
            return 0;
        }

        public void UpdateTemperature()
        {
            setTemperature(this.range + KELVINS);
            elementConverter = gameObject.GetComponents<ElementConverter>();
            for (int i = 0; i < elementConverter.Length; i++) { 
                elementConverter[i].outputElements[0].minOutputTemperature = this.temperature;
            } 
            gameObject.GetComponent<Boiler>().UpdatePower();
        }

        public void setTemperature(float temperature)
        {
            this.temperature = temperature;
        }

        [Serialize]
        public float range = 100f;

        [Serialize]
        public float temperature;

        [Serialize]
        public ElementConverter[] elementConverter;

        public const float KELVINS = 273.15f;
    }
}
