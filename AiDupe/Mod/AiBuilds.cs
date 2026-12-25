using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace AiDupe
{
    /// <summary>
    /// 他可以自己想造的东西：床、餐桌、梯子、灯、装饰，放错了也不要紧。
    /// 造什么由他选，这里检查科技、材料和数量，再挑好位置，玩家同意了才造。
    /// </summary>
    internal sealed class AiBuilds
    {
        private const float Spare = 4f;     // 存量至少是需要的这么多倍，不跟别的工程抢材料
        private const int MaxClimb = 6;     // 梯子最高接到这么高，一次造得完
        private const int MaxDecorations = 4; // 眼前有这么多装饰就不再添
        private const int DarkBelow = 300;  // 比这暗才装灯（勒克斯）

        private static readonly string[] Lamps = { "FloorLamp", "CeilingLight" };
        private static readonly string[] Decorations = { "CrownMoulding", "CornerMoulding", "SmallSculpture" };
        private static readonly string[] WildRooms = { "NatureReserve", "Park", "CreaturePen", "Farm" };

        private readonly MinionIdentity dupe;
        private readonly ChoreConsumer consumer;
        private readonly Navigator navigator;

        internal AiBuilds(MinionIdentity dupe, ChoreConsumer consumer)
        {
            this.dupe = dupe;
            this.consumer = consumer;
            navigator = dupe.GetComponent<Navigator>();
        }

        internal IEnumerable<Idea> Find(int here)
        {
            if (!Permitted) yield break;
            List<int> sight = AiIdeas.CellsInSight(here).Where(AiIdeas.IsOpen).ToList();
            List<int> floor = sight.Where(c => navigator.CanReach(c) && Grid.Solid[Grid.CellBelow(c)]).ToList();
            List<Building> near = sight.Select(c => Grid.Objects[c, (int)ObjectLayer.Building]).Where(o => o != null).Distinct()
                .Select(o => o.GetComponent<Building>()).Where(b => b != null).ToList();

            Idea[] ideas =
            {
                Furniture("Bed", RoomConstraints.ConstraintTags.BedType, floor, near, "Barracks"),
                Furniture("DiningTable", RoomConstraints.ConstraintTags.DiningTableType, floor, near, "MessHall", "GreatHall"),
                Ladder(floor, near),
                Lamps.Select(id => Lamp(id, sight, floor, near)).FirstOrDefault(i => i != null),
                Decorations.Select(id => Decoration(id, sight, floor, near)).FirstOrDefault(i => i != null)
            };
            foreach (Idea idea in ideas)
                if (idea != null) yield return idea;
        }

        /// <summary>还能不能造在原来挑好的地方。</summary>
        internal bool StillGood(Idea idea) => Permitted && CanFit(idea.Def, idea.Cell) && Materials(idea.Def) != null;

        /// <summary>梯子接着往上造玩家同意过的下一格，上得去了就停。别的造一件就够。</summary>
        internal Idea Next(Idea done)
        {
            int next = done.Cells.IndexOf(done.Cell) + 1;
            if (next >= done.Cells.Count || navigator.CanReach(done.Goal) || !CanFit(done.Def, done.Cells[next])) return null;
            return new Idea { Kind = done.Kind, Def = done.Def, Name = done.Name, Cell = done.Cells[next], Cells = done.Cells, Goal = done.Goal };
        }

        private bool Permitted => consumer.IsPermittedOrEnabled(Db.Get().ChoreTypes.Build, null)
                                  && consumer.IsPermittedOrEnabled(Db.Get().ChoreTypes.BuildFetch, null);

        // ---- 造什么、造在哪 ----

        /// <summary>床和餐桌：比人少才造，尽量和原来的放在一起。</summary>
        private Idea Furniture(string id, Tag type, List<int> floor, List<Building> near, params string[] rooms)
        {
            BuildingDef def = Ready(id, near);
            if (def == null) return null;
            int world = dupe.GetMyWorldId();
            int people = Components.LiveMinionIdentities.Items.Count(m => m != null && m.GetMyWorldId() == world);
            int have = Components.BuildingCompletes.Items.Count(b => b != null && b.HasTag(type) && b.GetMyWorldId() == world);
            // 等着造的也算，不管是谁放的蓝图。
            int coming = Components.Prioritizables.Items.Select(p => p == null ? null : p.GetComponent<BuildingUnderConstruction>())
                .Count(b => b != null && b.Def.BuildingComplete.HasTag(type) && b.GetMyWorldId() == world);
            if (have + coming >= people) return null;

            List<int> same = near.Where(b => b.HasTag(type)).Select(b => Grid.PosToCell(b.gameObject)).ToList();
            return Pick(def, floor.Where(c => Grid.Element[c].HasTag(GameTags.Breathable) && InRoom(c, rooms))
                .OrderBy(c => same.Count == 0 ? navigator.GetNavigationCost(c) : same.Min(s => Grid.GetCellDistance(c, s))));
        }

        /// <summary>灯：没有电线就不会亮，所以只装在已经有电线、又暗的地方。灯光会吵醒人，附近有床就不装。</summary>
        private Idea Lamp(string id, List<int> sight, List<int> floor, List<Building> near)
        {
            BuildingDef def = Ready(id, near);
            if (def == null || near.Any(b => b.HasTag(RoomConstraints.ConstraintTags.BedType))) return null;
            IEnumerable<int> spots = (def.BuildLocationRule == BuildLocationRule.OnFloor ? floor : sight)
                .Where(c => Grid.LightIntensity[c] < DarkBelow && !IsWild(c))
                .Where(c => Grid.Objects[Grid.OffsetCell(c, def.PowerInputOffset), (int)ObjectLayer.Wire] != null);
            return Pick(def, Nearest(spots));
        }

        /// <summary>装饰：只装在人造的地板和天花板上。雕塑要会雕刻才造。</summary>
        private Idea Decoration(string id, List<int> sight, List<int> floor, List<Building> near)
        {
            if (near.Count(b => b.HasTag(GameTags.Decoration)) >= MaxDecorations) return null;
            BuildingDef def = Ready(id, near);
            if (def == null || !string.IsNullOrEmpty(def.RequiredSkillPerkID) && !dupe.GetComponent<MinionResume>().HasPerk(def.RequiredSkillPerkID)) return null;
            IEnumerable<int> spots = def.BuildLocationRule == BuildLocationRule.OnFloor
                ? floor.Where(c => Grid.Foundation[Grid.CellBelow(c)])
                : sight.Where(c => Grid.Foundation[Grid.CellAbove(c)]);
            return Pick(def, Nearest(spots.Where(c => !IsWild(c))));
        }

        /// <summary>梯子：上面有站得住、现在却上不去的地方，才从下面往上接。一次造一格，从最低的缺口开始。</summary>
        private Idea Ladder(List<int> floor, List<Building> near)
        {
            BuildingDef def = Ready("Ladder", null);
            if (def == null) return null;
            Idea best = null;
            int fewest = int.MaxValue;
            foreach (int bottom in floor.OrderBy(c => navigator.GetNavigationCost(c)))
            {
                var missing = new List<int>();
                for (int up = 0, cell = bottom; up <= MaxClimb && missing.Count < fewest; up++, cell = Grid.CellAbove(cell))
                {
                    if (!Perception.InSight(Grid.PosToCell(dupe.gameObject), cell) || !AiIdeas.IsOpen(cell)) break;
                    if (!HasLadder(cell))
                    {
                        // 高处的站在下面的梯子上造，所以只有第一格要现在就够得着。
                        if (missing.Count == 0 ? !CanFit(def, cell) : !IsFree(def, cell)) break;
                        missing.Add(cell);
                    }
                    if (missing.Count == 0 || missing.Count > AiDupeController.MaxInARow || !LeadsSomewhere(cell, out int goal)) continue;
                    fewest = missing.Count;
                    best = new Idea { Kind = Idea.Kinds.Build, Def = def, Name = Perception.Plain(def.Name), Cell = missing[0], Cells = missing, Goal = goal, Cost = navigator.GetNavigationCost(bottom) };
                    break;
                }
            }
            return best;
        }

        /// <summary>从这一格往旁边走，能站到现在上不去的地方，而且不只一格宽。</summary>
        private bool LeadsSomewhere(int cell, out int goal)
        {
            foreach (int side in new[] { -1, 1 })
            {
                goal = Grid.OffsetCell(cell, side, 0);
                if (IsOutOfReach(goal) && IsOutOfReach(Grid.OffsetCell(cell, side * 2, 0))) return true;
            }
            goal = Grid.InvalidCell;
            return false;
        }

        private bool IsOutOfReach(int stand) =>
            AiIdeas.IsOpen(stand) && AiIdeas.IsOpen(Grid.CellAbove(stand)) && Grid.IsVisible(stand) && Grid.Solid[Grid.CellBelow(stand)]
            && !Grid.Element[stand].IsLiquid && AiIdeas.GoodTemperature(stand) && !navigator.CanReach(stand);

        private static bool HasLadder(int cell)
        {
            GameObject there = Grid.Objects[cell, (int)ObjectLayer.Building];
            return there != null && there.GetComponent<Ladder>() != null && there.GetComponent<BuildingComplete>() != null;
        }

        // ---- 检查 ----

        /// <summary>研究过、材料够，而且附近没有正等着造的同一种。near 是 null 就不看附近。</summary>
        private BuildingDef Ready(string id, List<Building> near)
        {
            BuildingDef def = Assets.GetBuildingDef(id);
            if (def == null || !def.IsAvailable() || !Db.Get().TechItems.IsTechItemComplete(id)) return null;
            if (near != null && near.Any(b => b.Def == def && b is BuildingUnderConstruction)) return null;
            return Materials(def) == null ? null : def;
        }

        /// <summary>每种材料都挑他拿得到、存量最多的，有一种不够宽裕就返回 null。</summary>
        internal List<Tag> Materials(BuildingDef def)
        {
            WorldInventory stock = dupe.GetMyWorld()?.worldInventory;
            if (stock == null) return null;
            var chosen = new List<Tag>();
            for (int i = 0; i < def.MaterialCategory.Length; i++)
            {
                float need = def.Mass[i];
                Tag best = MaterialSelector.GetValidMaterials(def.MaterialCategory[i]).Distinct().Where(m => !AiIdeas.IsNasty(m))
                    .Select(m => new { Material = m, Amount = stock.GetAmount(m, true) }).Where(m => m.Amount >= need * Spare)
                    .OrderByDescending(m => m.Amount).Select(m => m.Material).FirstOrDefault(m => InReach(stock, m, need));
                if (!best.IsValid) return null;
                chosen.Add(best);
            }
            return chosen;
        }

        private bool InReach(WorldInventory stock, Tag material, float need)
        {
            ICollection<Pickupable> all = stock.GetPickupables(material);
            if (all == null) return false;
            foreach (Pickupable item in all)
            {
                if (item == null || navigator.GetNavigationCost(item.cachedCell) < 0) continue;
                need -= item.UnreservedFetchAmount;
                if (need <= 0f) return true;
            }
            return false;
        }

        private Idea Pick(BuildingDef def, IEnumerable<int> spots)
        {
            foreach (int cell in spots)
                if (CanFit(def, cell))
                    return new Idea { Kind = Idea.Kinds.Build, Def = def, Name = Perception.Plain(def.Name), Cell = cell, Cells = new List<int> { cell }, Cost = CostToBuild(cell) };
            return null;
        }

        private IEnumerable<int> Nearest(IEnumerable<int> spots) =>
            spots.Select(c => new { Cell = c, Cost = CostToBuild(c) }).Where(s => s.Cost >= 0).OrderBy(s => s.Cost).Select(s => s.Cell);

        private int CostToBuild(int cell) => AiIdeas.CostToReach(navigator, cell, OffsetGroups.InvertedStandardTable);

        private bool CanFit(BuildingDef def, int cell) => IsFree(def, cell) && CostToBuild(cell) >= 0;

        /// <summary>占的每一格都空着、不冷不热、没有水，不挡在门边，游戏也允许造。</summary>
        private static bool IsFree(BuildingDef def, int cell)
        {
            foreach (CellOffset offset in def.PlacementOffsets)
            {
                int at = Grid.OffsetCell(cell, offset);
                if (!AiIdeas.IsOpen(at) || !Grid.IsVisible(at) || Grid.WorldIdx[at] != Grid.WorldIdx[cell] || AiIdeas.HasThing(at)) return false;
                if (Grid.Element[at].IsLiquid || Grid.Element[at].IsVacuum || !AiIdeas.GoodTemperature(at)) return false;
                int left = Grid.CellLeft(at), right = Grid.CellRight(at), below = Grid.CellBelow(at);
                if (Grid.IsValidCell(left) && Grid.HasDoor[left] || Grid.IsValidCell(right) && Grid.HasDoor[right]) return false;
                if (Grid.IsValidCell(below) && Grid.Solid[below] && Grid.Element[below].IsUnstable) return false; // 沙子会塌
            }
            Vector3 position = Grid.CellToPosCBC(cell, def.SceneLayer);
            return def.IsValidPlaceLocation(null, cell, Orientation.Neutral, false, out string _, false)
                   && def.IsValidBuildLocation(null, position, Orientation.Neutral, false);
        }

        private static string RoomAt(int cell) => Game.Instance.roomProber.GetCavityForCell(cell)?.room?.roomType.Id;

        /// <summary>不成房间的地方，或者本来就是放这些东西的房间，免得把别的房间弄得不合格。</summary>
        private static bool InRoom(int cell, string[] rooms)
        {
            string room = RoomAt(cell);
            return room == null || room == "Neutral" || rooms.Contains(room);
        }

        private static bool IsWild(int cell) => WildRooms.Contains(RoomAt(cell));
    }
}
