using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using UnityEngine;
using TUNING;

namespace WaterBoiler
{
    public class WaterBoilerConfig : IBuildingConfig
    {
        public override BuildingDef CreateBuildingDef()
        {
            string id = "WaterBoiler";
            int width = 1;
            int height = 3;
            string anim = "gas_emptying_station_kanim";
            int hitpoints = 30;
            float construction_time = 60f;
            float[] tier = BUILDINGS.CONSTRUCTION_MASS_KG.TIER2;
            string[] refined_METALS = MATERIALS.REFINED_METALS;
            float melting_point = 1600f;
            BuildLocationRule build_location_rule = BuildLocationRule.OnFloor;
            EffectorValues tier2 = NOISE_POLLUTION.NOISY.TIER1;
            BuildingDef buildingDef = BuildingTemplates.CreateBuildingDef(id, width, height, anim, hitpoints, construction_time, tier, refined_METALS, melting_point, build_location_rule, BUILDINGS.DECOR.PENALTY.TIER2, tier2, 0.2f);
            buildingDef.Floodable = true;
            buildingDef.AudioCategory = "Metal";
            buildingDef.Overheatable = false;
            buildingDef.ExhaustKilowattsWhenActive = 1f;
            buildingDef.SelfHeatKilowattsWhenActive = 2f;
            buildingDef.PermittedRotations = PermittedRotations.FlipH;
            buildingDef.RequiresPowerInput = true;
            buildingDef.EnergyConsumptionWhenActive = 200f;
            buildingDef.InputConduitType = ConduitType.Liquid;
            buildingDef.ViewMode = OverlayModes.LiquidConduits.ID;
            return buildingDef;
        }

        public override void ConfigureBuildingTemplate(GameObject go, Tag prefab_tag)
        {
            Prioritizable.AddRef(go);
            go.GetComponent<KPrefabID>().AddTag(RoomConstraints.ConstraintTags.IndustrialMachinery, false);
            Storage storage = go.AddOrGet<Storage>();
            storage.capacityKg = 50f;
            storage.SetDefaultStoredItemModifiers(Storage.StandardSealedStorage);
            storage.showInUI = true;
            ConduitConsumer conduitConsumer = go.AddOrGet<ConduitConsumer>();
            conduitConsumer.conduitType = ConduitType.Liquid;
            conduitConsumer.consumptionRate = 1.5f;
            conduitConsumer.capacityTag = GameTags.AnyWater;
            conduitConsumer.wrongElementResult = ConduitConsumer.WrongElementResult.Dump;
            conduitConsumer.capacityKG = storage.capacityKg;
            conduitConsumer.forceAlwaysSatisfied = true;

            //Water
            ElementConverter elementConverter = go.AddComponent<ElementConverter>();
            elementConverter.consumedElements = new ElementConverter.ConsumedElement[]
            { 
                new ElementConverter.ConsumedElement(new Tag("Water"), 1f)
            };
            elementConverter.outputElements = new ElementConverter.OutputElement[]
            { 
                new ElementConverter.OutputElement(1f, SimHashes.Steam, 373.15f, outputElementOffsety: 1f)
            };

            //SaltWater
            ElementConverter elementConverter2 = go.AddComponent<ElementConverter>();
            elementConverter2.consumedElements = new ElementConverter.ConsumedElement[]
            {
                new ElementConverter.ConsumedElement(new Tag("SaltWater"), 1f)
            };
            elementConverter2.outputElements = new ElementConverter.OutputElement[]
            {
                new ElementConverter.OutputElement(0.93f, SimHashes.Steam, 373.15f, outputElementOffsety: 1f),
                new ElementConverter.OutputElement(0.07f, SimHashes.Salt, 373.15f, outputElementOffsety: 0f)
            };

            //Brine
            ElementConverter elementConverter3 = go.AddComponent<ElementConverter>();
            elementConverter3.consumedElements = new ElementConverter.ConsumedElement[]
            {
                new ElementConverter.ConsumedElement(new Tag("Brine"), 1f)
            };
            elementConverter3.outputElements = new ElementConverter.OutputElement[]
            {
                new ElementConverter.OutputElement(0.7f, SimHashes.Steam, 373.15f, outputElementOffsety: 1f),
                new ElementConverter.OutputElement(0.3f, SimHashes.Salt, 373.15f, outputElementOffsety: 0f)
            };

            //DirtyWater
            ElementConverter elementConverter4 = go.AddComponent<ElementConverter>();
            elementConverter4.consumedElements = new ElementConverter.ConsumedElement[]
            {
                new ElementConverter.ConsumedElement(new Tag("DirtyWater"), 1f)
            };
            elementConverter4.outputElements = new ElementConverter.OutputElement[]
            {
                new ElementConverter.OutputElement(0.99f, SimHashes.Steam, 373.15f, outputElementOffsety: 1f),
                new ElementConverter.OutputElement(0.01f, SimHashes.ToxicSand, 373.15f, outputElementOffsety: 0f)
            };
            go.AddOrGet<Boiler>();
        }

        public override void DoPostConfigureComplete(GameObject go)
        {
            BuildingTemplates.DoPostConfigure(go);
            go.AddOrGet<TemperatureControl>();
        }

        public const string ID = "WaterBoiler";
    }
}
