using UdonSharpEditor;
using UnityEditor;
using UnityEngine;

namespace VRVideo.Editor
{
    [CustomEditor(typeof(VRVideoRemoteClient))]
    public class VRVideoRemoteClientEditor : UnityEditor.Editor
    {
        private string _quickBaseUrl = "https://media.example.com";
        private int _quickSlotCount = VRVideoRules.MAX_SLOTS;

        private void OnEnable()
        {
            VRVideoRemoteClient client = target as VRVideoRemoteClient;
            if (client != null && client.configUrl != null)
            {
                string existing = client.configUrl.Get();
                if (!string.IsNullOrEmpty(existing))
                {
                    int idx = existing.IndexOf("/api/v1/");
                    if (idx > 0)
                    {
                        _quickBaseUrl = existing.Substring(0, idx);
                    }
                }
            }
        }

        public override void OnInspectorGUI()
        {
            if (UdonSharpGUI.DrawDefaultUdonSharpBehaviourHeader(target))
            {
                return;
            }

            VRVideoRemoteClient client = (VRVideoRemoteClient)target;

            int pcCount = client.pcSlotUrls != null ? client.pcSlotUrls.Length : 0;
            int androidCount = client.androidSlotUrls != null ? client.androidSlotUrls.Length : 0;
            int iosCount = client.iosSlotUrls != null ? client.iosSlotUrls.Length : 0;

            EditorGUILayout.HelpBox(
                "Baked NS8 v1 Platform Slots — PC: " + pcCount +
                " | Android/Quest: " + androidCount +
                " | iOS: " + iosCount +
                "\nOnce baked, YouTube/stream/playlist updates happen purely on NethServer 8 without re-uploading this world.",
                MessageType.Info);

            EditorGUILayout.Space(4);
            _quickBaseUrl = EditorGUILayout.TextField("NS8 Base URL", _quickBaseUrl);
            _quickSlotCount = EditorGUILayout.IntSlider("Slot Count", _quickSlotCount, 16, VRVideoRules.MAX_SLOTS);
            if (GUILayout.Button("Bake NS8 v1 Endpoints & Platform Slots"))
            {
                VRVideoSetupWindow.BakeNs8Slots(client, _quickBaseUrl, _quickSlotCount);
            }

            EditorGUILayout.Space(8);
            DrawDefaultInspector();
        }
    }
}
