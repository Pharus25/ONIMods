using HarmonyLib;
using KMod;
using PeterHan.PLib.Core;
using PeterHan.PLib.Options;

namespace AiDupe
{
    public class ModLoad : UserMod2
    {
        public override void OnLoad(Harmony harmony)
        {
            base.OnLoad(harmony);
            PUtil.InitLibrary(false);
            new POptions().RegisterOptions(this, typeof(ModSettings));
            ModSettings.Load();
            BridgeServer.Start();
        }
    }

    internal static class Log
    {
        internal static void Info(string message) => Debug.Log("[AiDupe] " + message);
        internal static void Warn(string message) => Debug.LogWarning("[AiDupe] " + message);
    }
}
