using System;
using System.Runtime.CompilerServices;
using HarmonyLib;
using KSerialization;
using UnityEngine;

namespace Test
{
    // Token: 0x02000004 RID: 4
    public class SolidTransferArmControl : KMonoBehaviour, ISliderControl, IIntSliderControl
    {
        // Token: 0x06000003 RID: 3 RVA: 0x0000206C File Offset: 0x0000026C
        public int SliderDecimalPlaces(int index)
        {
            return 0;
        }

        // Token: 0x06000004 RID: 4 RVA: 0x00002080 File Offset: 0x00000280
        public float GetSliderMin(int index)
        {
            return 1f;
        }

        // Token: 0x06000005 RID: 5 RVA: 0x00002098 File Offset: 0x00000298
        public float GetSliderMax(int index)
        {
            return 32f;
        }

        // Token: 0x06000006 RID: 6 RVA: 0x000020B0 File Offset: 0x000002B0
        public float GetSliderValue(int index)
        {
            return (float)this.range;
        }

        // Token: 0x06000007 RID: 7 RVA: 0x000020C9 File Offset: 0x000002C9
        public void SetSliderValue(float percent, int index)
        {
            this.range = Convert.ToInt32(percent);
            //this.UpdateRange();
        }

        // Token: 0x06000008 RID: 8 RVA: 0x000020E0 File Offset: 0x000002E0
        public string GetSliderTooltipKey(int index)
        {
            return "SliderTooltipKey";
        }

        // Token: 0x06000009 RID: 9 RVA: 0x000020F8 File Offset: 0x000002F8
        public string GetSliderTooltip(int index)
        {
            return Strings.Get(this.GetSliderTooltipKey(0));
        }

        // Token: 0x17000001 RID: 1
        // (get) Token: 0x0600000A RID: 10 RVA: 0x0000211B File Offset: 0x0000031B
        public string SliderTitleKey
        {
            get
            {
                return this.ControlTitleKey;
            }
        }

        // Token: 0x17000002 RID: 2
        // (get) Token: 0x0600000B RID: 11 RVA: 0x00002123 File Offset: 0x00000323
        public string SliderUnits
        {
            get
            {
                return "";
            }
        }

        // Token: 0x17000003 RID: 3
        // (get) Token: 0x0600000C RID: 12 RVA: 0x0000212A File Offset: 0x0000032A
        public string ControlTitleKey
        {
            get
            {
                return "ControlTitleKey";
            }
        }

        // Token: 0x17000004 RID: 4
        // (get) Token: 0x0600000D RID: 13 RVA: 0x00002131 File Offset: 0x00000331
        /*public string HideRangeCheckboxLabel
        {
            get
            {
                return Strings.Get("HideRangeCheckboxLabel");
            }
        }

        // Token: 0x17000005 RID: 5
        // (get) Token: 0x0600000E RID: 14 RVA: 0x00002142 File Offset: 0x00000342
        public string HideRangeCheckboxTooltip
        {
            get
            {
                return Strings.Get("HideRangeCheckboxTooltip");
            }
        }

        // Token: 0x17000006 RID: 6
        // (get) Token: 0x0600000F RID: 15 RVA: 0x00002153 File Offset: 0x00000353
        public string CrossWallCheckboxLabel
        {
            get
            {
                return Strings.Get("CrossWallCheckboxLabel");
            }
        }

        // Token: 0x17000007 RID: 7
        // (get) Token: 0x06000010 RID: 16 RVA: 0x00002164 File Offset: 0x00000364
        public string CrossWallCheckboxTooltip
        {
            get
            {
                return Strings.Get("CrossWallCheckboxTooltip");
            }
        }

        // Token: 0x17000008 RID: 8
        // (get) Token: 0x06000011 RID: 17 RVA: 0x0000211B File Offset: 0x0000031B
        public string CheckboxTitleKey
        {
            get
            {
                return this.ControlTitleKey;
            }
        }

        // Token: 0x17000009 RID: 9
        // (get) Token: 0x06000012 RID: 18 RVA: 0x00002175 File Offset: 0x00000375
        public string CheckboxLabel
        {
            get
            {
                return this.CrossWallCheckboxLabel;
            }
        }

        // Token: 0x1700000A RID: 10
        // (get) Token: 0x06000013 RID: 19 RVA: 0x0000217D File Offset: 0x0000037D
        public string CheckboxTooltip
        {
            get
            {
                return this.CrossWallCheckboxTooltip;
            }
        }

        // Token: 0x06000014 RID: 20 RVA: 0x00002188 File Offset: 0x00000388
        public bool GetCheckboxValue()
        {
            return this.isCrossWall;
        }

        // Token: 0x06000015 RID: 21 RVA: 0x000021A0 File Offset: 0x000003A0
        public void SetCheckboxValue(bool value)
        {
            this.isCrossWall = value;
            //this.UpdateRange();
        }*/

        // Token: 0x06000016 RID: 22 RVA: 0x000021B1 File Offset: 0x000003B1
        /*protected override void OnPrefabInit()
        {
            base.OnPrefabInit();
            //base.Subscribe(-905833192, new Action<object>(this.OnCopySettings));
        }*/

        // Token: 0x06000017 RID: 23 RVA: 0x000021D4 File Offset: 0x000003D4
        /*private void OnCopySettings(object data)
        {
            GameObject gameObject = data as GameObject;
            SolidTransferArmControl component = null;
            bool flag;
            if (gameObject != null)
            {
                component = gameObject.GetComponent<SolidTransferArmControl>();
                flag = (component == null);
            }
            else
            {
                flag = true;
            }
            bool flag2 = flag;
            if (!flag2)
            {
                this.range = component.range;
                this.isCrossWall = component.isCrossWall;
                //this.UpdateRange();
            }
        }*/

        // Token: 0x06000018 RID: 24 RVA: 0x00002224 File Offset: 0x00000424
        /*protected override void OnSpawn()
        {
            base.OnSpawn();
            bool flag = this.range < 1;
            if (flag)
            {
                this.range = this.solidTransferArm.pickupRange;
            }
            else
            {
                //this.UpdateRange();
            }
        }*/

        // Token: 0x06000019 RID: 25 RVA: 0x00002264 File Offset: 0x00000464
        /*private void UpdateRange()
        {
            this.solidTransferArm.pickupRange = this.range;
            Traverse.Create(this.solidTransferArm).Field<ChoreConsumer>("choreConsumer").Value.SetReach(this.range);
            this.rangeVisualizer.RangeMin.x = -this.range;
            this.rangeVisualizer.RangeMin.y = -this.range;
            this.rangeVisualizer.RangeMax.x = this.range;
            this.rangeVisualizer.RangeMax.y = this.range;
            bool flag = this.isCrossWall;
            if (flag)
            {
                this.rangeVisualizer.BlockingCb = ((int _) => false);
            }
            else
            {
                RangeVisualizer rangeVisualizer = this.rangeVisualizer;
                Func<int, bool> blockingCb;
                if ((blockingCb = SolidTransferArmControl.<> O.< 0 > __IsSolidCell) == null)
                {
                    blockingCb = (SolidTransferArmControl.<> O.< 0 > __IsSolidCell = new Func<int, bool>(Grid.IsSolidCell));
                }
                rangeVisualizer.BlockingCb = blockingCb;
            }
        }*/

        // Token: 0x04000002 RID: 2
        [Serialize]
        public int range;

        // Token: 0x04000003 RID: 3
        /*[Serialize]
        public bool isCrossWall;*/

        // Token: 0x04000004 RID: 4
        /*[MyCmpReq]
        public SolidTransferArm solidTransferArm;*/

        // Token: 0x04000005 RID: 5
        /*[MyCmpReq]
        public RangeVisualizer rangeVisualizer;

        // Token: 0x04000006 RID: 6
        [MyCmpAdd]
        public CopyBuildingSettings copyBuildingSettings;*/

        // Token: 0x02000007 RID: 7
        /*[CompilerGenerated]
        private static class <>O
		{
			// Token: 0x04000007 RID: 7
			public static Func<int, bool> <0>__IsSolidCell;
		}*/
    }
}
