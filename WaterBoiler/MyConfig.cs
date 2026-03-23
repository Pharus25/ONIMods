using HarmonyLib;
using PeterHan.PLib.AVC;
using PeterHan.PLib.Core;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using STRINGS;

namespace WaterBoiler
{
    public sealed class MyConfig : KMod.UserMod2
    {
        public override void OnLoad(Harmony harmony)
        {
            base.OnLoad(harmony);
            PUtil.InitLibrary();
            new PVersionCheck().Register(this, new SteamVersionChecker());
        }

    }
    
    public static class Patches
    {
        [HarmonyPatch(typeof(GeneratedBuildings), "LoadGeneratedBuildings")]
        public class Pathc_LoadGeneratedBuildings
        {
            public static void Prefix()
            {
                LocString.CreateLocStringKeys(typeof(STRINGS.BUILDINGS));
                Array NewBuildings = (new Array[] {
                    new string[]{ WaterBoilerConfig.ID, "Utilities", "AdvancedResearch", "Keyyy"},
                });

                foreach (string[] building in NewBuildings)
                {
                    AddNewBuilding(building[0], building[1], building[2], building[3]);
                }
            }
        }

        public static void AddNewBuilding(string building_id, string plan_screen_cat_id, string tech_id, string string_key)
        {
            ModUtil.AddBuildingToPlanScreen(plan_screen_cat_id, building_id);
            Db.Get().Techs.Get(tech_id).unlockedItemIDs.Add(building_id);
            TUNING.BUILDINGS.PLANSUBCATEGORYSORTING.Add(building_id, string_key);
        }
    }

    [HarmonyPatch(typeof(Localization), "Initialize")]
    public static class Localization_Initialize_Patch
    {
        public static void Postfix()
        {
            LocalisationUtil.Translate(typeof(STRINGS), true);
        }
    }
}
