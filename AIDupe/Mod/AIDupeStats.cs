using System;
using System.Collections.Generic;
using HarmonyLib;
using Klei.AI;
using Klei.CustomSettings;
using ProcGen;

namespace AIDupe
{
    /// <summary>即将来到殖民地的 AI 小人。特质和技能由原版随机，名字由玩家定，长相是他自己的。</summary>
    internal sealed class AIDupeStats : MinionStartingStats
    {
        private const string Swimming = "GrantSkill_Swimming";

        /// <summary>原版的性别编号。她固定是女，不跟着借来的脸走。</summary>
        internal const string Gender = "FEMALE";

        internal AiCharacter Character { get; }

        private AIDupeStats(AiCharacter character, Personality personality) : base(personality)
        {
            Character = character;
        }

        /// <param name="companions">同时到来的其他小人，长相会尽量和他们不同。</param>
        internal static AIDupeStats Create(IEnumerable<ITelepadDeliverable> companions = null)
        {
            var used = new HashSet<HashedString>();
            foreach (MinionIdentity identity in Components.LiveMinionIdentities.Items)
                if (identity != null) used.Add(identity.personalityResourceId);
            if (companions != null)
                foreach (ITelepadDeliverable companion in companions)
                    if (companion is MinionStartingStats other) used.Add(other.personality.IdHash);

            AiCharacter character = AiCharacter.Take();
            var stats = new AIDupeStats(character, CreatePersonality(character, used));
            stats.LearnSwimmingIfNeeded();
            return stats;
        }

        /// <summary>
        /// 编号和脸借用一个原版角色，头发和衣服来自另外两个。
        /// 编号会写进存档，必须是原版就有的，否则停用模组后存档无法载入。
        /// </summary>
        private static Personality CreatePersonality(AiCharacter character, HashSet<HashedString> used)
        {
            List<Personality> all = Db.Get().Personalities.GetAll(onlyEnabledMinions: true, onlyStartingMinions: false)
                .FindAll(p => p.model == GameTags.Minions.Models.Standard);
            List<Personality> free = all.FindAll(p => !used.Contains(p.IdHash));
            Personality face = Pick(free.Count > 0 ? free : all);
            Personality hair = Pick(all);
            Personality clothes = Pick(all);

            return new Personality(face.nameStringKey, ModSettings.Current.DupeName, Gender, face.personalityType,
                face.stresstrait, face.joyTrait, face.stickerType, face.congenitaltrait,
                face.headShape, face.mouth, face.neck, face.eyes, hair.hair,
                clothes.body, clothes.belt, clothes.cuff, clothes.foot, clothes.hand, clothes.pelvis, clothes.leg,
                face.arm_skin, face.leg_skin, character.About, false, face.graveStone, face.model, face.speech_mouth)
            {
                requiredDlcId = face.requiredDlcId
            };
        }

        private static Personality Pick(List<Personality> from) => from[UnityEngine.Random.Range(0, from.Count)];

        /// <summary>水世界开局时，原版会让每个小人都会游泳，他也一样。</summary>
        private void LearnSwimmingIfNeeded()
        {
            try
            {
                Trait trait = Db.Get().traits.TryGet(Swimming);
                if (trait == null || Traits.Exists(t => t.Id == Swimming)) return;
                string layout = CustomGameSettings.Instance.GetCurrentQualitySetting(CustomGameSettingConfigs.ClusterLayout).id;
                bool aquatic = (bool)AccessTools.Method(typeof(MinionSelectScreen), "IsAquaticStartWorld")
                    .Invoke(null, new object[] { SettingsCache.clusterLayouts.GetClusterData(layout) });
                if (aquatic) Traits.Insert(1, trait);
            }
            catch (Exception e) { Log.Warn("无法判断是不是水世界开局：" + e.Message); }
        }
    }
}
