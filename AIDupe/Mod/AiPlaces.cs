using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace AIDupe
{
    /// <summary>一处去过的地方，写的是最后一次看到的样子。</summary>
    internal sealed class Place
    {
        public int Cell, World, Day;                  // Day 是最后一次看到是第几天，和游戏显示的一样从 1 开始
        public List<string> Things = new List<string>(), Buildings = new List<string>(), Critters = new List<string>();
        public bool Hot, Cold, Airless, Suit;         // Suit 是上次穿着太空服去的

        [JsonIgnore] internal float SeenAt = float.NegativeInfinity;

        internal bool SameAs(Place other) =>
            Day == other.Day && Hot == other.Hot && Cold == other.Cold && Airless == other.Airless && Suit == other.Suit &&
            Things.SequenceEqual(other.Things) && Buildings.SequenceEqual(other.Buildings) && Critters.SequenceEqual(other.Critters);
    }

    /// <summary>
    /// 他记得去过的地方。只有再走到附近亲眼看到时才更新，所以别处变了他不知道，和真人一样。
    /// 每处只留最新的样子，存在他文件夹的 places.json 里，由 AiMemory 跟着存档备份和还原。
    /// </summary>
    internal sealed class AiPlaces
    {
        private const int Limit = 20;          // 最多记几处，再多就忘掉最久没去的
        private const int Close = 5;           // 走到这么近才算又看到了
        private const int Apart = 12;          // 不到这么远的算同一处
        private const int StayFresh = 3;       // 这么多天内看过的，不用专程再去
        private const float LongAway = 300f;   // 离开这么久再来，才跟以前比有什么变化（游戏秒）
        private const int MaxNames = 6, MaxBuildings = 3, MaxCritters = 4;

        private readonly string id;
        private readonly List<Place> places;

        internal AiPlaces(string id)
        {
            this.id = id;
            places = Load(id);
        }

        private static int Today => GameClock.Instance.GetCycle() + 1;

        private static List<Place> Load(string id)
        {
            try
            {
                return (JsonConvert.DeserializeObject<List<Place>>(AiMemory.ReadPlaces(id)) ?? new List<Place>())
                    .Where(p => p != null && Grid.IsValidCell(p.Cell) && Grid.WorldIdx[p.Cell] == p.World).ToList();
            }
            catch (Exception e)
            {
                Log.Warn("无法读取 AI 小人去过的地方：" + e.Message);
                return new List<Place>();
            }
        }

        private void Save()
        {
            try { AiMemory.WritePlaces(id, JsonConvert.SerializeObject(places, Formatting.Indented)); }
            catch (Exception e) { Log.Warn("无法保存 AI 小人去过的地方：" + e.Message); }
        }

        // ---- 看到和更新 ----

        /// <summary>到了一处，记下来。原来就记得这里的，更新原来那条。</summary>
        internal void Arrive(int here, bool suit)
        {
            Place old = places.FirstOrDefault(p => IsNear(p.Cell, here, Close + 1));
            Place now = Scan(old?.Cell ?? here, suit);
            places.RemoveAll(p => IsNear(p.Cell, here, Apart));
            places.Add(now);
            while (places.Count > Limit) places.Remove(places.OrderBy(p => p.Day).First());
            Save();
        }

        /// <summary>每秒一次。走到记得的地方附近时更新；隔了很久再来，发现变了就返回要告诉大脑的话，否则是 null。</summary>
        internal string Look(int here, bool suit)
        {
            string news = null;
            bool changed = false;
            for (int i = 0; i < places.Count; i++)
            {
                Place old = places[i];
                if (!IsNear(old.Cell, here, Close + 1)) continue;
                Place now = Scan(old.Cell, suit);
                if (now.SeenAt - old.SeenAt > LongAway) news += Compare(old, now);
                changed |= !now.SameAs(old);
                places[i] = now;
            }
            if (changed) Save();
            return news;
        }

        private static Place Scan(int cell, bool suit)
        {
            var place = new Place
            {
                Cell = cell, World = Grid.WorldIdx[cell], Day = Today, SeenAt = GameClock.Instance.GetTime(), Suit = suit,
                Airless = !Grid.Element[cell].HasTag(GameTags.Breathable) && !Grid.Element[Grid.CellAbove(cell)].HasTag(GameTags.Breathable)
            };
            if (!AiIdeas.GoodTemperature(cell))
            {
                place.Hot = Grid.Temperature[cell] > 300f;
                place.Cold = !place.Hot;
            }
            place.Things.AddRange(Names(cell, Components.Geysers.GetItems(place.World)));
            place.Things.AddRange(Sorted(AiIdeas.CellsInSight(cell)
                .Where(c => Grid.Solid[c] && !Grid.Foundation[c] && Grid.Element[c].materialCategory == GameTags.Metal).Select(c => Grid.Element[c].name)));
            place.Things.AddRange(Names(cell, Components.HarvestDesignatables.Items.Where(p => p != null && !p.InPlanterBox)));
            // 砖、梯子、电线这类到处都有，不用记
            place.Buildings.AddRange(Names(cell, Components.BuildingCompletes.Items
                .Where(b => b != null && b.Def != null && !b.Def.IsTilePiece && !b.Def.isUtility && b.GetComponent<Ladder>() == null)));
            place.Critters.AddRange(Names(cell, Components.Capturables.Items));
            return place;
        }

        private static IEnumerable<string> Names(int cell, IEnumerable<KMonoBehaviour> things) =>
            Sorted(things.Where(t => t != null && !t.HasTag(GameTags.Stored) && Perception.InSight(cell, Grid.PosToCell(t.gameObject))).Select(t => t.GetProperName()));

        private static IEnumerable<string> Sorted(IEnumerable<string> names) => names.Select(Perception.Plain).Distinct().OrderBy(n => n, StringComparer.Ordinal).ToList();

        /// <summary>动物会走来走去，不算变化。</summary>
        private static string Compare(Place old, Place now)
        {
            List<string> before = old.Things.Concat(old.Buildings).ToList(), after = now.Things.Concat(now.Buildings).ToList();
            List<string> gone = before.Except(after).ToList(), added = after.Except(before).ToList();
            if (gone.Count == 0 && added.Count == 0) return null;
            var parts = new List<string>();
            if (gone.Count > 0) parts.Add("不见了：" + Join(gone, MaxNames));
            if (added.Count > 0) parts.Add("多了：" + Join(added, MaxNames));
            return $"你又到了{Where(now.Cell)}，跟第 {old.Day} 天看到的比，{string.Join("；", parts)}。";
        }

        // ---- 想去哪 ----

        /// <summary>最近几天才看过这附近，不用专程再去。</summary>
        internal bool IsFresh(int cell) => places.Any(p => Today - p.Day < StayFresh && IsNear(p.Cell, cell, Apart));

        /// <summary>隔了越多天没去，越想回去看看，最多 20。从来没去过是 0。</summary>
        internal float Curiosity(int cell)
        {
            Place place = places.FirstOrDefault(p => IsNear(p.Cell, cell, Apart));
            return place == null ? 0f : Mathf.Clamp(Today - place.Day, 0, 20);
        }

        internal static bool IsNear(int a, int b, int distance)
        {
            Vector2I p = Grid.CellToXY(a), q = Grid.CellToXY(b);
            return Grid.WorldIdx[a] == Grid.WorldIdx[b] && Math.Max(Math.Abs(p.x - q.x), Math.Abs(p.y - q.y)) < distance;
        }

        // ---- 说给大脑听 ----

        /// <summary>最近看到的排在前面。</summary>
        internal JArray Describe() => new JArray(places.OrderByDescending(p => p.Day).ThenByDescending(p => p.SeenAt)
            .Select(p => new JObject { ["day"] = p.Day, ["where"] = Where(p.Cell), ["what"] = What(p) }));

        private static string What(Place place)
        {
            var parts = new List<string>();
            if (place.Things.Count > 0) parts.Add("有" + Join(place.Things, MaxNames));
            if (place.Buildings.Count > 0) parts.Add("造了" + Join(place.Buildings, MaxBuildings));
            if (place.Critters.Count > 0) parts.Add("见到过" + Join(place.Critters, MaxCritters));
            if (place.Hot) parts.Add("很热");
            if (place.Cold) parts.Add("很冷");
            if (place.Airless) parts.Add("不能呼吸");
            if (place.Suit) parts.Add("是穿着太空服去的");
            return parts.Count == 0 ? "没什么特别的" : string.Join("，", parts);
        }

        private static string Join(List<string> names, int max) => string.Join("、", names.Take(max)) + (names.Count > max ? "等" : "");

        /// <summary>用打印舱当参照，例如“打印舱右边约 40 格、下面约 15 格”。</summary>
        internal static string Where(int cell)
        {
            int world = Grid.WorldIdx[cell];
            GameObject pod = GameUtil.GetTelepad(world);
            if (pod == null)
            {
                WorldContainer other = ClusterManager.Instance.GetWorld(world);
                return other == null ? "很远的地方" : "“" + Perception.Plain(other.GetProperName()) + "”上";
            }
            Vector2I from = Grid.PosToXY(pod.transform.GetPosition()), to = Grid.CellToXY(cell);
            int dx = to.x - from.x, dy = to.y - from.y;
            if (Math.Max(Math.Abs(dx), Math.Abs(dy)) <= Close) return "打印舱附近";
            var parts = new List<string>();
            if (Math.Abs(dx) >= 3) parts.Add((dx > 0 ? "右边" : "左边") + About(dx));
            if (Math.Abs(dy) >= 3) parts.Add((dy > 0 ? "上面" : "下面") + About(dy));
            return "打印舱" + string.Join("、", parts);
        }

        private static string About(int distance)
        {
            distance = Math.Abs(distance);
            return "约 " + (distance < 10 ? distance : Mathf.RoundToInt(distance / 5f) * 5) + " 格";
        }
    }
}
