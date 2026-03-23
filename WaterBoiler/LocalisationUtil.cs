using System;
using System.IO;
using System.Reflection;
using KMod;

namespace WaterBoiler
{
    public static class LocalisationUtil
    {
        public static void Translate(Type root, bool generateTemplate = false)
        {
            Localization.RegisterForTranslation(root);
            LocalisationUtil.OverLoadStrings();
            LocString.CreateLocStringKeys(root, null);
            if (!generateTemplate)
            {
                return;
            }
            Localization.GenerateStringsTemplate(root, Path.Combine(Manager.GetDirectory(), "strings_templates"));
        }

        private static void OverLoadStrings()
        {
            Localization.Locale locale = Localization.GetLocale();
            string text = (locale != null) ? locale.Code : null;
            Debug.Log("WaterBoiler: Find translation file for " + text + ".");
            if (text.IsNullOrWhiteSpace())
            {
                return;
            }
            string path = Path.Combine(Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location), "translations", Localization.GetLocale().Code + ".po");
            if (!File.Exists(path))
            {
                Debug.LogWarning("WaterBoiler: Not Found translation file for " + text + "!");
                return;
            }
            Localization.OverloadStrings(Localization.LoadStringsFile(path, false));
            Debug.Log("WaterBoiler: Found translation file for " + text + ".");
        }
    }
}
