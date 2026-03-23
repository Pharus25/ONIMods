using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using HarmonyLib;
using PeterHan.PLib.Options;
using UnityEngine;

namespace QuickerOnTheLadder
{
    public class Patches
    {
        [HarmonyPatch(typeof(LadderConfig))]
        [HarmonyPatch("ConfigureBuildingTemplate")]
        public class Patch_ladder
        {
            public static void Postfix(ref GameObject go)
            {
                Ladder ladder = go.AddOrGet<Ladder>();
                ladder.upwardsMovementSpeedMultiplier = 1f * SingletonOptions<ModSettings>.Instance.ladder;
                ladder.downwardsMovementSpeedMultiplier = 1f * SingletonOptions<ModSettings>.Instance.ladder;
            }
        }

        [HarmonyPatch(typeof(LadderFastConfig))]
        [HarmonyPatch("ConfigureBuildingTemplate")]
        public class Patch_plasticLadder
        {
            public static void Postfix(ref GameObject go)
            {
                Ladder ladder = go.AddOrGet<Ladder>();
                ladder.upwardsMovementSpeedMultiplier = 1.2f * SingletonOptions<ModSettings>.Instance.plasticLadder;
                ladder.downwardsMovementSpeedMultiplier = 1.2f * SingletonOptions<ModSettings>.Instance.plasticLadder;
            }
        }

        [HarmonyPatch(typeof(LadderBedConfig))]
        [HarmonyPatch("DoPostConfigureComplete")]
        public class Patch_ladderBed
        {
            public static void Postfix(ref GameObject go)
            {
                Ladder ladder = go.AddOrGet<Ladder>();
                ladder.upwardsMovementSpeedMultiplier = 0.75f * SingletonOptions<ModSettings>.Instance.ladderBed;
                ladder.downwardsMovementSpeedMultiplier = 0.75f * SingletonOptions<ModSettings>.Instance.ladderBed;
            }
        }
    }
}
