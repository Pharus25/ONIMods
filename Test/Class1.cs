using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using HarmonyLib;
using PeterHan.PLib.Options;
using UnityEngine;

namespace Test {
    public class Patches {
        [HarmonyPatch(typeof(ElectrolyzerConfig))]//电解器
        [HarmonyPatch("CreateBuildingDef")]
        public class Patch_a { //项目编号
            public static void Postfix(ref BuildingDef __result) { //result修改返回值
                __result.EnergyConsumptionWhenActive = 10f;
                __result.Floodable = false;
                __result.Overheatable = false;
            }
        }

        [HarmonyPatch(typeof(ElectrolyzerConfig))]
        [HarmonyPatch("ConfigureBuildingTemplate")]
        public class Patch_b
        {
            public static void Postfix(ref GameObject go)
            {
                CellOffset cellOffset = new CellOffset(0, 1);
                go.AddOrGet<ElementConverter>().outputElements = new ElementConverter.OutputElement[]
                {
                    new ElementConverter.OutputElement(SingletonOptions<TestModSettings>.Instance.a1, SimHashes.Oxygen, 500f, false, false, (float)cellOffset.x, (float)cellOffset.y, 1f, byte.MaxValue, 0, true),
                    new ElementConverter.OutputElement(SingletonOptions<TestModSettings>.Instance.a2, SimHashes.Hydrogen, 1000f, false, false, (float)cellOffset.x, (float)cellOffset.y, 1f, byte.MaxValue, 0, true)
                };
            }
        }
        /*
        [HarmonyPatch(typeof(LogicPressureSensorGasConfig))]
        [HarmonyPatch("DoPostConfigureComplete")]
        public class Patch_c
        {
            public static void Postfix(ref GameObject go)
            {
                go.AddOrGet<LogicPressureSensor>().rangeMax = 1000f;
            }
        }
        */

        [HarmonyPatch(typeof(SolidTransferArmConfig))]
        [HarmonyPatch("DoPostConfigureComplete")]
        public class Patch_d
        {
            public static void Postfix(ref GameObject go) 
            {
                go.AddComponent<TestSlide>();
            }
        }
    }
}
