using HarmonyLib;
using KMod;

namespace AiDupe
{
    public class ModLoad : UserMod2
    {
        public override void OnLoad(Harmony harmony)
        {
            base.OnLoad(harmony);
            BridgeServer.Start();
        }
    }

    internal static class Log
    {
        internal static void Info(string message) => Debug.Log("[AiDupe] " + message);
        internal static void Warn(string message) => Debug.LogWarning("[AiDupe] " + message);
    }
}
