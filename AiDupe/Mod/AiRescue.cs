using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace AiDupe
{
    /// <summary>
    /// 被困时求救。走不到打印舱、自己的床，探索时也走不回出发的地方，这样过了一会儿就算被困：
    /// 弹一条能点过去找他的通知，再告诉大脑。通知先写一句现成的话，他自己开口求救后换成他说的。路一通就自动收起来。
    /// </summary>
    internal sealed class AiRescue
    {
        private const float Patience = 15f; // 连续这么久回不去才算，免得门开关一下就误报（游戏秒）

        private const string FirstWords = "我被困住了，回不去了，快来救救我！"; // 还没开口，或者没有打开 dsh 时
        private const int MaxWords = 40; // 通知里最多写这么多字，再长就省略

        private readonly MinionIdentity dupe;
        private readonly Navigator navigator;
        private float since = -1f;
        private Notification notification;

        internal AiRescue(MinionIdentity dupe)
        {
            this.dupe = dupe;
            navigator = dupe.GetComponent<Navigator>();
        }

        internal bool Stranded => notification != null;

        /// <summary>每秒一次。departure 是探索时出发的地方，没在探索是 InvalidCell。刚刚脱困时返回 true。</summary>
        internal bool Tick(int departure)
        {
            List<int> homes = Homes(departure);
            if (homes.Count == 0 || homes.Any(navigator.CanReach))
            {
                since = -1f;
                if (!Stranded) return false;
                Close();
                if (homes.Count == 0) return false; // 上了火箭这类，不算回来了
                EventHub.Publish("freed", "回家的路通了，你不再被困住了。");
                Log.Info(Name + " 脱困了");
                return true;
            }
            float now = GameClock.Instance.GetTime();
            if (since < 0f) since = now;
            if (!Stranded && now - since >= Patience) CallForHelp();
            return false;
        }

        /// <summary>现在走得到的家，先看打印舱，再看床。都走不到是 InvalidCell。</summary>
        internal int ReachableHome()
        {
            foreach (int cell in Homes(Grid.InvalidCell))
                if (navigator.CanReach(cell)) return cell;
            return Grid.InvalidCell;
        }

        /// <summary>他现在在哪，例如“打印舱右边约 40 格”。没被困是 null。</summary>
        internal string Where => Stranded ? Here : null;

        /// <summary>他不在了，或者不归模组管了。</summary>
        internal void Close()
        {
            if (notification == null) return;
            if (dupe != null) dupe.gameObject.AddOrGet<Notifier>().Remove(notification);
            notification = null;
        }

        private string Name => Perception.Plain(dupe.GetProperName());

        private string Here
        {
            get
            {
                int cell = dupe == null ? Grid.InvalidCell : Grid.PosToCell(dupe.gameObject);
                return Grid.IsValidCell(cell) ? AiPlaces.Where(cell) : "很远的地方";
            }
        }

        private void CallForHelp()
        {
            Notify(FirstWords, true);
            EventHub.Publish("stranded", "回家的路断了，你试过了，走不回去，被困住了。你在" + Here + "。你自己出不去，照看殖民地的人能听见你说话，可以求救。", urgent: true);
            Log.Info(Name + " 被困住了，在" + Here);
        }

        /// <summary>他自己开口求救了，通知换成他的话。没被困时不管。</summary>
        internal void Speak(string words)
        {
            if (Stranded) Notify(words, false); // 已经响过一声，换字时不再响
        }

        /// <summary>通知的字弹出来以后就改不了，所以换一条新的。</summary>
        private void Notify(string words, bool sound)
        {
            Close();
            words = string.Join(" ", words.Split((char[])null, System.StringSplitOptions.RemoveEmptyEntries)); // 不要换行
            if (words.Length > MaxWords) words = words.Substring(0, MaxWords) + "…";
            notification = new Notification(Name + "：“" + words + "”", NotificationType.Bad,
                (_, __) => Name + "被困住了，现在在" + Here + "。回去的路断了，自己出不来。\n点一下可以找到人。挖开通道、搭梯子或打开门，路通了就会自己回来。",
                expires: false, click_focus: dupe.transform) { playSound = sound };
            dupe.gameObject.AddOrGet<Notifier>().Add(notification);
        }

        /// <summary>能算是家的格子，只看同一个星球的。在火箭里时没有。</summary>
        private List<int> Homes(int departure)
        {
            var homes = new List<int>();
            int here = Grid.PosToCell(dupe.gameObject);
            WorldContainer world = dupe.GetMyWorld();
            if (!Grid.IsValidCell(here) || world == null || world.IsModuleInterior || dupe.HasTag(GameTags.Stored)) return homes;
            foreach (Telepad pod in Components.Telepads.Items) Add(homes, pod);
            Add(homes, dupe.GetSoleOwner()?.GetAssignable(Db.Get().AssignableSlots.Bed));
            if (Grid.IsValidCell(departure)) homes.Add(departure);
            homes.RemoveAll(cell => !Grid.IsValidCell(cell) || Grid.WorldIdx[cell] != Grid.WorldIdx[here]);
            return homes;
        }

        private static void Add(List<int> homes, KMonoBehaviour thing)
        {
            Building building = thing == null ? null : thing.GetComponent<Building>();
            if (building != null) homes.AddRange(building.PlacementCells);
        }
    }
}
