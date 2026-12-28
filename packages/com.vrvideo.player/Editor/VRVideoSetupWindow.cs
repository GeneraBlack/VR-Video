using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using TMPro;
using UdonSharp;
using UdonSharp.Compiler;
using UdonSharpEditor;
using UnityEditor;
using UnityEditor.Events;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDK3.Video.Components;
using VRC.SDK3.Video.Components.AVPro;
using VRC.SDKBase;
using VRC.Udon;
using Debug = UnityEngine.Debug;

namespace VRVideo.Editor
{
    /// <summary>
    /// 1-click VRChat World Creator Setup Window (v3.0.6):
    /// - Spawns complete wired VR-Video rigs in 4 sculpted 3D Creator Prefab Skins
    ///   (ModernGlass, CinemaConsole, ClubDJDeck, WallMountTV) backed by 26 Quest-safe Blender .fbx
    ///   hardware models and shared Built-In Standard PBR + GPU Club Lightshow + BrandingSurface materials -- pre-baked out of the box with
    ///   the free public community relay (https://vrvideo.bls-isp.net) for instant zero-config usage
    /// - Spawns & 1-click Auto-Attaches 4 modular plug-in add-ons, 5 Club & Disco Lightshow prefabs,
    ///   and 3 Live Room Branding & Venue Theme prefabs to any scene VRVideoPlayerCore (16 self-contained VPM Prefabs total):
    ///   VRVideo_PortableRemote (+ Magnetic Charging Dock), VRVideo_SecondaryScreen_TV,
    ///   VRVideo_SpeakerTower_AudioLink, VRVideo_QRStand_Tabletop,
    ///   VRVideo_MovingHead_Beam, VRVideo_LaserArray_Bar, VRVideo_LED_StrobeBar,
    ///   VRVideo_Dancefloor_Visualizer, VRVideo_ClubLightshow_TrussRig (with VRVideoClubLightshowDriver),
    ///   VRVideo_EventBrand_WallSign, VRVideo_EventBrand_StageBanner, and VRVideo_VenueTheme_Controller (with VRVideoVenueThemeDriver)
    /// - Builds the 4-Tab Control Deck (Control with 3-State Loop & A-B Repeat, Playlists, Server Lists, Display & Remote)
    /// - Builds the top-of-screen Now-Playing / Karaoke Stage ScreenToastCanvas (inactive by default, 0 idle GPU cost)
    /// - Supports Public Creator Event-API + drop-in VRVideoCinemaLightingHook, VRVideoClubLightshowDriver & Multi-Zone Secondary Screens
    /// - Bakes custom NethServer 8 v1 endpoints with optional Multi-Tenant World Profile Slug (/api/v1/profiles/{slug}/config.json
    ///   and /branding/idle.jpg), 256 playlist slots, 2,048 server-list slots, thumbnails, subtitles, and
    ///   512 Web-Remote Rooms + 512 Shared Dynamic Media & Lyric Slots (x 3 platforms), or clears all NS8 endpoints
    ///   in 1 click (ClearNs8Slots) for 100% Standalone / Direct-First-Only mode
    /// - Safely imports YouTube playlists offline into localPlaylistUrls using ArgumentList (no shell injection)
    /// - Auto-links AudioLink and wires Ambilight, Subtitles & Screen Toast onto existing rigs
    /// </summary>
    public class VRVideoSetupWindow : EditorWindow
    {
        public const int SKIN_MODERN_GLASS = 0;
        public const int SKIN_CINEMA_CONSOLE = 1;
        public const int SKIN_CLUB_DJ_DECK = 2;
        public const int SKIN_WALL_MOUNT_TV = 3;

        private const string GeneratedAssetsDir = "Assets/VRVideoGenerated";
        public const string PackagePrefabsDir = "Packages/com.vrvideo.player/Runtime/Prefabs";
        public const string PackagePrefabAssetsDir = "Packages/com.vrvideo.player/Runtime/Prefabs/Assets";
        public const string PackagePrefabModelsDir = "Packages/com.vrvideo.player/Runtime/Prefabs/Models";
        public const string PackageModerationModelsDir = "Packages/com.vrvideo.player/Runtime/Moderation/Models";
        public const string PackageModerationAudioDir = "Packages/com.vrvideo.player/Runtime/Moderation/Audio";
        public const string PackageAudioDir = "Packages/com.vrvideo.player/Runtime/Audio";

        private static readonly string[] SkinDisplayNames = new string[]
        {
            "Modern Glass (3D Titanium/Glass OLED Frame + Soundbar + Angled Floor Pedestal)",
            "Cinema Console (3D 21:9 Walnut Proscenium + Cinema Podium + Dual Studio Speaker Towers)",
            "Club DJ Deck (3D Truss Stage + DJ Booth + Dual Sub Stacks + Visualizer Wings)",
            "Wall-Mount TV (3D Frameless Wall OLED + Recessed Wall Control Dock, Z=0 Wall Pivot)"
        };

        public const string DefaultCommunityRelayUrl = "https://vrvideo.bls-isp.net";

        private string _ns8BaseUrl = DefaultCommunityRelayUrl;
        private string _worldProfileSlug = "";
        private int _selectedSkinIndex = SKIN_MODERN_GLASS;
        private int _slotCount = VRVideoRules.MAX_SLOTS;
        private int _serverListSlotCount = VRVideoRules.MAX_SERVER_LIST_SLOTS;
        private string _youtubePlaylistUrl = "";
        private string _manualUrlsText = "";
        private VRVideoPlayerCore _targetCore;
        private VRVideoRemoteClient _targetRemote;
        private string _lastStatus = "";
        private Vector2 _scrollPos;
        private bool _showSpatialBrandingFoldout = true;
        private bool _showVenueFurnitureFoldout = true;
        private bool _showCreatorUtilitiesFoldout = true;

        [MenuItem("Tools/VR-Video/Player Setup & NS8 Baker")]
        public static void OpenWindow()
        {
            VRVideoSetupWindow win = GetWindow<VRVideoSetupWindow>("VR-Video Setup");
            win.minSize = new Vector2(480f, 640f);
        }

        [MenuItem("Tools/VR-Video/Rebuild All 48 VPM Creator Prefabs")]
        public static void RebuildAllPrefabsBatch()
        {
            Debug.Log("[VRVideo] RebuildAllPrefabsBatch starting (48 Creator Prefabs)...");
            GenerateCreatorPrefabs();
            Debug.Log("[VRVideo] RebuildAllPrefabsBatch completed cleanly (48 Creator Prefabs).");
        }

        public static void CompilePackageUdonSharpBatch()
        {
            Debug.Log("[VRVideo] CompilePackageUdonSharpBatch starting...");
            EnsurePackageUdonProgramAssetsAndCompile();
            Debug.Log("[VRVideo] CompilePackageUdonSharpBatch completed with 0 UdonSharp errors.");
        }

        private const int VRC_LAYER_WALKTHROUGH = 17; // Never collides with PlayerLocal(10)/Player(9), always raycastable by VRChat world VRCUiShape pointers

        public static void PatchHandheldUiCanvasLayersInPlaceBatch()
        {
            PatchVrcUiCanvasInPrefab(
                PackagePrefabsDir + "/VRVideo_Mod_HandheldAndWristband.prefab",
                new string[] { "Mod_PortableClipboard/Clipboard_UICanvas", "Mod_StaffWristbandController/Mod_StaffWristband_Visual/Wristband_UICanvas" },
                new float[] { 4.0f, 4.0f });
            PatchVrcUiCanvasInPrefab(
                PackagePrefabsDir + "/VRVideo_PortableRemote.prefab",
                new string[] { "PortableTablet/PortableRemoteCanvas" },
                new float[] { 8.0f });
            PatchVrcUiCanvasInPrefab(
                PackagePrefabsDir + "/VRVideo_Addon_MirrorToggleStation.prefab",
                new string[] { "MirrorControlCanvas" },
                new float[] { 4.0f });

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Debug.Log("[VRVideo] PatchHandheldUiCanvasLayersInPlaceBatch completed cleanly (Layer 17 Walkthrough + isTrigger BoxCollider, all fileIDs preserved).");
        }

        private static void PatchVrcUiCanvasInPrefab(string prefabPath, string[] canvasRelativePaths, float[] colliderDepths)
        {
            GameObject root = PrefabUtility.LoadPrefabContents(prefabPath);
            if (root == null)
            {
                throw new InvalidOperationException("Failed to load prefab contents: " + prefabPath);
            }
            try
            {
                for (int i = 0; i < canvasRelativePaths.Length; i++)
                {
                    Transform canvasTf = root.transform.Find(canvasRelativePaths[i]);
                    if (canvasTf == null)
                    {
                        throw new InvalidOperationException("Missing VRCUiShape canvas '" + canvasRelativePaths[i] + "' in " + prefabPath);
                    }

                    ConfigureWalkthroughVrcUiCanvas(canvasTf.gameObject, colliderDepths[i]);

                    Button[] btns = canvasTf.GetComponentsInChildren<Button>(true);
                    for (int b = 0; b < btns.Length; b++)
                    {
                        if (btns[b] == null) continue;
                        Navigation nav = btns[b].navigation;
                        nav.mode = Navigation.Mode.None;
                        btns[b].navigation = nav;
                    }
                }

                PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }

        private static void ConfigureWalkthroughVrcUiCanvas(GameObject canvasObj, float colliderDepthLocal)
        {
            if (canvasObj == null) return;
            foreach (Transform child in canvasObj.GetComponentsInChildren<Transform>(true))
            {
                child.gameObject.layer = VRC_LAYER_WALKTHROUGH;
            }

            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            Vector2 sz = rt != null ? rt.sizeDelta : new Vector2(100f, 100f);
            BoxCollider col = canvasObj.GetComponent<BoxCollider>();
            if (col == null)
            {
                col = canvasObj.AddComponent<BoxCollider>();
            }
            col.isTrigger = true;
            col.center = Vector3.zero;
            col.size = new Vector3(sz.x, sz.y, colliderDepthLocal);
        }

        public static void PatchMirrorToggleStationPrefabInPlaceBatch()
        {
            string prefabPath = PackagePrefabsDir + "/VRVideo_Addon_MirrorToggleStation.prefab";
            GameObject root = PrefabUtility.LoadPrefabContents(prefabPath);
            if (root == null)
            {
                throw new InvalidOperationException("Failed to load prefab contents: " + prefabPath);
            }

            try
            {
                // Log exact local mesh bounds of VRV_Addon_MirrorFrame & mirror surfaces for Z-depth verification
                foreach (MeshFilter mf in root.GetComponentsInChildren<MeshFilter>(true))
                {
                    if (mf != null && mf.sharedMesh != null)
                    {
                        Bounds b = mf.sharedMesh.bounds;
                        Vector3 minLocal = root.transform.InverseTransformPoint(mf.transform.TransformPoint(b.min));
                        Vector3 maxLocal = root.transform.InverseTransformPoint(mf.transform.TransformPoint(b.max));
                        Debug.Log("[VRVideo][MirrorBounds] " + mf.name + " localMin=" + minLocal.ToString("F4") + " localMax=" + maxLocal.ToString("F4"));
                    }
                }

                Transform canvasTf = root.transform.Find("MirrorControlCanvas");
                if (canvasTf == null)
                {
                    throw new InvalidOperationException("MirrorControlCanvas missing on VRVideo_Addon_MirrorToggleStation.prefab");
                }

                Canvas canvasComp = canvasTf.GetComponent<Canvas>();
                if (canvasComp != null)
                {
                    canvasComp.additionalShaderChannels =
                        AdditionalCanvasShaderChannels.TexCoord1 |
                        AdditionalCanvasShaderChannels.Normal |
                        AdditionalCanvasShaderChannels.Tangent;
                }

                // CRITICAL VRChat fix: Layer 5 (UI) is ignored by VRChat world-space VRCUiShape laser pointers!
                // Keep MirrorControlCanvas and all child buttons/labels on Layer 0 (Default).
                foreach (Transform uiChild in canvasTf.GetComponentsInChildren<Transform>(true))
                {
                    uiChild.gameObject.layer = 0;
                }

                Transform statusTf = canvasTf.Find("MirrorStatus_TMP");
                if (statusTf != null)
                {
                    TextMeshProUGUI statusTmp = statusTf.GetComponent<TextMeshProUGUI>();
                    if (statusTmp != null) statusTmp.raycastTarget = false;
                }

                string[] btnNames = new string[] { "Btn_MirrorHQ", "Btn_MirrorLQ", "Btn_MirrorOff" };
                Color[] btnColors = new Color[]
                {
                    new Color(0.10f, 0.44f, 0.62f, 1.0f),
                    new Color(0.12f, 0.36f, 0.46f, 1.0f),
                    new Color(0.32f, 0.16f, 0.24f, 1.0f)
                };
                float[] btnY = new float[] { 54f, -26f, -106f };

                for (int i = 0; i < btnNames.Length; i++)
                {
                    Transform btnTf = canvasTf.Find(btnNames[i]);
                    if (btnTf == null) continue;
                    RectTransform brt = btnTf.GetComponent<RectTransform>();
                    if (brt != null)
                    {
                        brt.anchoredPosition = new Vector2(8f, btnY[i]);
                        brt.sizeDelta = new Vector2(224f, 64f);
                    }
                    Button btn = btnTf.GetComponent<Button>();
                    if (btn != null)
                    {
                        ConfigureMirrorControlButton(btn, btnColors[i]);
                    }
                    Transform lblTf = btnTf.Find("Label");
                    if (lblTf != null)
                    {
                        RectTransform lrt = lblTf.GetComponent<RectTransform>();
                        if (lrt != null) lrt.sizeDelta = new Vector2(210f, 64f);
                        TextMeshProUGUI lblTmp = lblTf.GetComponent<TextMeshProUGUI>();
                        if (lblTmp != null) lblTmp.raycastTarget = false;
                    }
                }

                string[] indNames = new string[] { "Ind_HQ", "Ind_LQ", "Ind_OFF" };
                float[] indY = new float[] { 1.304f, 1.224f, 1.144f };
                for (int i = 0; i < indNames.Length; i++)
                {
                    Transform indTf = root.transform.Find(indNames[i]);
                    if (indTf == null) continue;
                    indTf.localPosition = new Vector3(1.754f, indY[i], -0.0615f);
                    indTf.localScale = new Vector3(0.010f, 0.056f, 0.004f);
                    MeshRenderer mr = indTf.GetComponent<MeshRenderer>();
                    if (mr != null)
                    {
                        mr.shadowCastingMode = ShadowCastingMode.Off;
                        mr.receiveShadows = false;
                    }
                }

                SyncAllUdonProxies(root);
                PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                Debug.Log("[VRVideo] PatchMirrorToggleStationPrefabInPlaceBatch completed cleanly (Layer 0 Default, all fileIDs preserved).");
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        private static void ApplyWelcomeArchTiltedHeaderLayout(GameObject root, string assetsDir)
        {
            if (root == null) return;
            string dir = string.IsNullOrEmpty(assetsDir) ? PackagePrefabAssetsDir : assetsDir;
            Dictionary<string, Material> pbr = EnsureSharedPbrMaterials(dir);
            Quaternion tiltRot = Quaternion.Euler(-12.0f, 0.0f, 0.0f);

            // Coplanar -12 deg downward-tilted header marquee sitting cleanly between the bottom cyan (y=3.20)
            // and top neon (y=4.14) arch trims so both glowing trims stay 100% unobstructed.
            // BannerMesh_ArchHeader uses an exact 2:1 (1.40m x 0.70m) aspect matching the 2048x1024 Atlas Banner
            // slot 1:1 so Web-Remote Branding Studio scaling, fit, zoom, padding, and offsets render faithfully.
            Transform bannerTf = root.transform.Find("BannerMesh_ArchHeader");
            if (bannerTf != null)
            {
                bannerTf.localPosition = new Vector3(0.0f, 3.773f, -0.428f);
                bannerTf.localRotation = tiltRot;
                bannerTf.localScale = new Vector3(1.40f, 0.70f, 1.0f);
            }

            Transform archCanvasTf = root.transform.Find("WelcomeArchCanvas");
            if (archCanvasTf != null)
            {
                archCanvasTf.localPosition = new Vector3(0.0f, 3.318f, -0.332f);
                archCanvasTf.localRotation = tiltRot;
                archCanvasTf.localScale = new Vector3(0.001f, 0.001f, 0.001f);
                RectTransform crt = archCanvasTf.GetComponent<RectTransform>();
                if (crt != null)
                {
                    crt.sizeDelta = new Vector2(4360f, 190f);
                }
                Image bg = archCanvasTf.GetComponent<Image>();
                if (bg != null)
                {
                    bg.raycastTarget = false;
                }

                Transform titleTf = archCanvasTf.Find("EventTitleText");
                if (titleTf != null)
                {
                    RectTransform trt = titleTf.GetComponent<RectTransform>();
                    if (trt != null)
                    {
                        trt.anchoredPosition = new Vector2(0f, 40f);
                        trt.sizeDelta = new Vector2(4160f, 96f);
                    }
                    Text t = titleTf.GetComponent<Text>();
                    if (t != null)
                    {
                        t.fontSize = 86;
                        t.resizeTextMaxSize = 86;
                        t.resizeTextMinSize = 32;
                        t.raycastTarget = false;
                    }
                }

                Transform tickerTf = archCanvasTf.Find("EventTickerText");
                if (tickerTf != null)
                {
                    RectTransform tkrt = tickerTf.GetComponent<RectTransform>();
                    if (tkrt != null)
                    {
                        tkrt.anchoredPosition = new Vector2(0f, -50f);
                        tkrt.sizeDelta = new Vector2(4160f, 64f);
                    }
                    Text tk = tickerTf.GetComponent<Text>();
                    if (tk != null)
                    {
                        tk.fontSize = 46;
                        tk.resizeTextMaxSize = 46;
                        tk.resizeTextMinSize = 20;
                        tk.raycastTarget = false;
                    }
                }
            }

            // Sleek dark-metal tilted marquee housing + brushed titanium bezel + rear mounting struts (idempotent)
            Transform oldFrame = root.transform.Find("ArchHeader_TiltFrame");
            if (oldFrame != null)
            {
                UnityEngine.Object.DestroyImmediate(oldFrame.gameObject);
            }

            Material darkMat = pbr["VRV_Mat_AnodizedDark"];
            Material titaniumMat = pbr["VRV_Mat_BrushedTitanium"];

            GameObject frameRoot = new GameObject("ArchHeader_TiltFrame");
            frameRoot.transform.SetParent(root.transform, false);
            frameRoot.transform.localPosition = Vector3.zero;
            frameRoot.transform.localRotation = Quaternion.identity;
            frameRoot.transform.localScale = Vector3.one;

            GameObject tiltPlane = new GameObject("TiltPlane");
            tiltPlane.transform.SetParent(frameRoot.transform, false);
            tiltPlane.transform.localPosition = new Vector3(0.0f, 3.670f, -0.407f);
            tiltPlane.transform.localRotation = tiltRot;
            tiltPlane.transform.localScale = Vector3.one;

            CreateArchitecturalBox(tiltPlane.transform, "TiltBacking_Plate", new Vector3(0.0f, 0.0f, 0.030f), new Vector3(4.42f, 0.94f, 0.048f), darkMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltBezel_BannerFrame", new Vector3(0.0f, 0.105f, 0.008f), new Vector3(1.46f, 0.74f, 0.012f), titaniumMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltWingRib_L_Top", new Vector3(-1.48f, 0.30f, 0.007f), new Vector3(1.24f, 0.020f, 0.012f), titaniumMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltWingRib_L_Mid", new Vector3(-1.48f, 0.105f, 0.007f), new Vector3(1.24f, 0.026f, 0.012f), titaniumMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltWingRib_L_Bot", new Vector3(-1.48f, -0.09f, 0.007f), new Vector3(1.24f, 0.020f, 0.012f), titaniumMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltWingRib_R_Top", new Vector3(1.48f, 0.30f, 0.007f), new Vector3(1.24f, 0.020f, 0.012f), titaniumMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltWingRib_R_Mid", new Vector3(1.48f, 0.105f, 0.007f), new Vector3(1.24f, 0.026f, 0.012f), titaniumMat);
            CreateArchitecturalBox(tiltPlane.transform, "TiltWingRib_R_Bot", new Vector3(1.48f, -0.09f, 0.007f), new Vector3(1.24f, 0.020f, 0.012f), titaniumMat);

            CreateArchitecturalBox(frameRoot.transform, "TiltStrut_L", new Vector3(-1.95f, 3.96f, -0.355f), new Vector3(0.08f, 0.08f, 0.18f), darkMat);
            CreateArchitecturalBox(frameRoot.transform, "TiltStrut_R", new Vector3(1.95f, 3.96f, -0.355f), new Vector3(0.08f, 0.08f, 0.18f), darkMat);
        }

        private static void CreateArchitecturalBox(Transform parent, string name, Vector3 localPos, Vector3 localScale, Material mat)
        {
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = name;
            box.transform.SetParent(parent, false);
            box.transform.localPosition = localPos;
            box.transform.localRotation = Quaternion.identity;
            box.transform.localScale = localScale;
            Collider col = box.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            Renderer r = box.GetComponent<Renderer>();
            if (r != null)
            {
                if (mat != null) r.sharedMaterial = mat;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                r.receiveShadows = true;
            }
        }

        public static void PatchWelcomeArchPrefabInPlaceBatch()
        {
            string prefabPath = PackagePrefabsDir + "/VRVideo_EventBrand_WelcomeArch.prefab";
            GameObject root = PrefabUtility.LoadPrefabContents(prefabPath);
            if (root == null)
            {
                throw new InvalidOperationException("Failed to load prefab: " + prefabPath);
            }
            try
            {
                ApplyWelcomeArchTiltedHeaderLayout(root, PackagePrefabAssetsDir);
                PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                Debug.Log("[VRVideo] PatchWelcomeArchPrefabInPlaceBatch completed cleanly (-13 deg tilt, exact 2:1 1.68x0.84 banner, angled housing, all fileIDs preserved).");
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        public static void GenerateAllPrefabs()
        {
            GenerateCreatorPrefabs();
        }

        private void OnGUI()
        {
            _scrollPos = EditorGUILayout.BeginScrollView(_scrollPos);

            EditorGUILayout.LabelField("VR-Video v3.0.6 -- Production 3D VRChat World Player, Branding v2, Lightshow & Moderation Suite", EditorStyles.boldLabel);
            EditorGUILayout.HelpBox(
                "All 4 All-In-One Prefabs and spawned rigs ship pre-baked with the free public community relay (https://vrvideo.bls-isp.net) so QR Web Remote (512 Rooms + 512 Shared Slots), 24/7 Web Radio, Karaoke, Zero-Reupload yt-dlp, Live Room Branding Engine v2 (9 Quest-safe shaders, 4-slide GPU carousel, Brand-Drop confetti, 8 scene layers), and Remote Moderation + Creator Kill-Switch work immediately out of the box alongside 48 sculpted 3D Quest-safe Creator Prefabs (4 Rigs + 8 Modular Add-Ons & Utilities + 7 Club & Disco Lightshow + 23 Live Branding, Merch & Venue Furniture + 6 Moderation Prefabs with 1-Click Auto-Attach). " +
                "Override with your own self-hosted NethServer 8 v2.4.0+ URL below anytime, or click Clear NS8 Endpoints for 100% standalone / Direct-First-only mode.\n" +
                "Public World Tip (1-Domain Setup): Add ONE domain (vrvideo.bls-isp.net or your NS8 host) to 'Video Player Allowed Domains' on vrchat.com so all 40,000+ radios, media servers, YouTube & Twitch work cleanly for visitors.",
                MessageType.Info);

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("1. Drop-In 3D Scene Rig & 48 VPM Creator Prefabs", EditorStyles.boldLabel);
            _selectedSkinIndex = EditorGUILayout.Popup("Creator Skin", _selectedSkinIndex, SkinDisplayNames);

            if (GUILayout.Button("Create Complete 3D VR-Video Player Rig in Scene", GUILayout.Height(32)))
            {
                CreateCompleteRig(_selectedSkinIndex);
            }

            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("Wire Ambilight & Subtitles", GUILayout.Height(24)))
            {
                WireAmbilightAndSubtitlesInScene();
            }
            if (GUILayout.Button("Generate All 48 VPM Creator Prefabs", GUILayout.Height(24)))
            {
                GenerateCreatorPrefabs();
                _lastStatus = "Generated all 48 self-contained 3D Creator Prefabs (4 Rigs + 8 Add-Ons & Utilities + 7 Club Lightshow + 23 Branding, Merch & Venue Props + 6 Moderation Prefabs) & shared assets in " + PackagePrefabsDir + ".";
            }
            EditorGUILayout.EndHorizontal();

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("Modular Add-Ons & Creator Utilities (1-Click Auto-Attach)", EditorStyles.boldLabel);
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Portable Remote (+ Dock)", GUILayout.Height(26)))
            {
                CreatePortableRemoteInScene();
            }
            if (GUILayout.Button("+ Secondary Screen TV", GUILayout.Height(26)))
            {
                CreateSecondaryScreenInScene();
            }
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Speaker Tower (AudioLink)", GUILayout.Height(26)))
            {
                CreateSpeakerTowerInScene();
            }
            if (GUILayout.Button("+ Tabletop QR Stand", GUILayout.Height(26)))
            {
                CreateQrStandInScene();
            }
            EditorGUILayout.EndHorizontal();
            _showCreatorUtilitiesFoldout = EditorGUILayout.Foldout(_showCreatorUtilitiesFoldout, "Creator Utility & Add-On Prefabs (4 New)", true);
            if (_showCreatorUtilitiesFoldout)
            {
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Expo Booth Module (3m)", GUILayout.Height(24)))
                {
                    CreateAddonExpoBoothModuleInScene();
                }
                if (GUILayout.Button("+ Audio Zone Trigger", GUILayout.Height(24)))
                {
                    CreateAddonAudioZoneTriggerInScene();
                }
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Now Playing Ticker Board", GUILayout.Height(24)))
                {
                    CreateAddonNowPlayingTickerBoardInScene();
                }
                if (GUILayout.Button("+ Mirror Toggle Station", GUILayout.Height(24)))
                {
                    CreateAddonMirrorToggleStationInScene();
                }
                EditorGUILayout.EndHorizontal();
            }

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("Club & Disco Lightshow Prefabs (7 Total, 1-Click Auto-Attach)", EditorStyles.boldLabel);
            if (GUILayout.Button("+ Club Lightshow 6m Truss Rig (4 Heads + Laser + 2 LED Bars + Driver)", GUILayout.Height(28)))
            {
                CreateClubLightshowTrussRigInScene();
            }
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Moving Head Beam", GUILayout.Height(26)))
            {
                CreateMovingHeadBeamInScene();
            }
            if (GUILayout.Button("+ Laser Array Bar", GUILayout.Height(26)))
            {
                CreateLaserArrayBarInScene();
            }
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ LED Strobe Bar (16-Cell)", GUILayout.Height(26)))
            {
                CreateLedStrobeBarInScene();
            }
            if (GUILayout.Button("+ Dancefloor Visualizer (4m x 4m)", GUILayout.Height(26)))
            {
                CreateDancefloorVisualizerInScene();
            }
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Brand Laser Pillar (Logo Cube)", GUILayout.Height(25)))
            {
                CreateLightshowBrandLaserPillarInScene();
            }
            if (GUILayout.Button("+ Sky Neon Ring (8m Overhead)", GUILayout.Height(25)))
            {
                CreateLightshowSkyNeonRingInScene();
            }
            EditorGUILayout.EndHorizontal();

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("Live Room Branding Engine v2 & Venue Props (23 Prefabs, 1-Click Auto-Attach)", EditorStyles.boldLabel);
            if (GUILayout.Button("+ Spawn Complete Branding Showcase Kit & Auto-Attach All", GUILayout.Height(30)))
            {
                CreateCompleteBrandingShowcaseKitInScene();
            }
            if (GUILayout.Button("1-Click Auto-Attach All Scene Branding & Venue Props", GUILayout.Height(24)))
            {
                AutoAttachAllSceneBrandingAndVenuePropsButtonClicked();
            }
            if (GUILayout.Button("+ Venue Theme Controller Console (VRVideoVenueThemeDriver)", GUILayout.Height(26)))
            {
                CreateVenueThemeControllerInScene();
            }
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Event Brand Wall Sign", GUILayout.Height(25)))
            {
                CreateEventBrandWallSignInScene();
            }
            if (GUILayout.Button("+ Event Brand Stage Banner", GUILayout.Height(25)))
            {
                CreateEventBrandStageBannerInScene();
            }
            EditorGUILayout.EndHorizontal();

            _showSpatialBrandingFoldout = EditorGUILayout.Foldout(_showSpatialBrandingFoldout, "Spatial Branding & Merch Prefabs (10 New)", true);
            if (_showSpatialBrandingFoldout)
            {
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Floating Cutout Logo", GUILayout.Height(24))) CreateEventBrandFloatingLogoInScene();
                if (GUILayout.Button("+ Holo3D Centerpiece", GUILayout.Height(24))) CreateEventBrandHolo3DCenterpieceInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Club Logo Gobo", GUILayout.Height(24))) CreateEventBrandLogoGoboInScene();
                if (GUILayout.Button("+ VIP Step-and-Repeat Wall", GUILayout.Height(24))) CreateEventBrandPhotoWallInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ 3D Event Selfie Frame", GUILayout.Height(24))) CreateEventBrandSelfieFrameInScene();
                if (GUILayout.Button("+ Confetti Brand-Drop Rig", GUILayout.Height(24))) CreateEventBrandConfettiDropInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ 360 LED Ticker Ring", GUILayout.Height(24))) CreateEventBrandLedTickerRingInScene();
                if (GUILayout.Button("+ Waving Festival Flag", GUILayout.Height(24))) CreateEventBrandFestivalFlagInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Welcome Arch (+ HUD)", GUILayout.Height(24))) CreateEventBrandWelcomeArchInScene();
                if (GUILayout.Button("+ Merch Glowstick Pickup", GUILayout.Height(24))) CreateEventBrandMerchGlowstickInScene();
                EditorGUILayout.EndHorizontal();
            }

            _showVenueFurnitureFoldout = EditorGUILayout.Foldout(_showVenueFurnitureFoldout, "Venue Furniture, Stage, Karaoke, Panel & Sponsor Prefabs (10 New)", true);
            if (_showVenueFurnitureFoldout)
            {
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Standing Info Totem", GUILayout.Height(24))) CreateEventBrandStandingInfoTotemInScene();
                if (GUILayout.Button("+ Branded DJ Booth", GUILayout.Height(24))) CreateVenueDjBoothBrandedInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Branded Bar Counter", GUILayout.Height(24))) CreateVenueBrandedBarCounterInScene();
                if (GUILayout.Button("+ Cinema Atmosphere Rig (8 Layers)", GUILayout.Height(24))) CreateVenueCinemaAtmosphereRigInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ VIP Lounge Sofa (VRCStation)", GUILayout.Height(24))) CreateVenueVipLoungeSofaInScene();
                if (GUILayout.Button("+ Cocktail Table + QR", GUILayout.Height(24))) CreateVenueCocktailTableQrInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ VIP Velvet Rope", GUILayout.Height(24))) CreateVenueVipVelvetRopeInScene();
                if (GUILayout.Button("+ Karaoke Mic Stand", GUILayout.Height(24))) CreateVenueKaraokeMicStandInScene();
                EditorGUILayout.EndHorizontal();
                EditorGUILayout.BeginHorizontal();
                if (GUILayout.Button("+ Talk Panel Desk (3-Seat)", GUILayout.Height(24))) CreateVenueTalkPanelDeskInScene();
                if (GUILayout.Button("+ Sponsor Backwall (6m)", GUILayout.Height(24))) CreateVenueSponsorBackwallInScene();
                EditorGUILayout.EndHorizontal();
            }

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("Moderation & Kill-Switch Prefabs (1-Click Auto-Attach)", EditorStyles.boldLabel);
            if (GUILayout.Button("+ Spawn Complete 6-Piece Moderation Suite & Auto-Attach All", GUILayout.Height(28)))
            {
                CreateCompleteModerationSuiteInScene();
            }
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Moderation Core", GUILayout.Height(25)))
            {
                CreateModerationCoreInScene();
            }
            if (GUILayout.Button("+ Check-In Desk Console", GUILayout.Height(25)))
            {
                CreateModConsoleCheckInDeskInScene();
            }
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Control Booth Console", GUILayout.Height(25)))
            {
                CreateModConsoleControlBoothInScene();
            }
            if (GUILayout.Button("+ Clipboard & Wristband", GUILayout.Height(25)))
            {
                CreateModHandheldAndWristbandInScene();
            }
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("+ Comic Bonk/Ban Rig", GUILayout.Height(25)))
            {
                CreateModComicWarningRigInScene();
            }
            if (GUILayout.Button("+ Staff Barrier & Banner", GUILayout.Height(25)))
            {
                CreateModStaffBarrierAndBannerInScene();
            }
            EditorGUILayout.EndHorizontal();
            if (GUILayout.Button("1-Click Auto-Attach Scene Moderation to Player & Layer-2 Lockout", GUILayout.Height(24)))
            {
                AutoAttachSceneModerationButtonClicked();
            }

            EditorGUILayout.Space(8);
            _targetCore = (VRVideoPlayerCore)EditorGUILayout.ObjectField("Player Core", _targetCore, typeof(VRVideoPlayerCore), true);
            _targetRemote = (VRVideoRemoteClient)EditorGUILayout.ObjectField("Remote NS8 Client", _targetRemote, typeof(VRVideoRemoteClient), true);

            if (GUILayout.Button("Auto-Detect Scene Player & Link AudioLink"))
            {
                AutoDetectAndLinkAudioLink();
            }

            EditorGUILayout.Space(12);
            EditorGUILayout.LabelField("2. NethServer 8 v1 Slot Baker (Update Without World Re-Upload)", EditorStyles.boldLabel);
            _ns8BaseUrl = EditorGUILayout.TextField("NS8 Relay Base URL", _ns8BaseUrl);
            _worldProfileSlug = EditorGUILayout.TextField("World Profile Slug (Optional)", _worldProfileSlug);
            _slotCount = EditorGUILayout.IntSlider("Baked Playlist Slots", _slotCount, 16, VRVideoRules.MAX_SLOTS);
            _serverListSlotCount = EditorGUILayout.IntSlider("Baked Server-List Slots", _serverListSlotCount, 64, VRVideoRules.MAX_SERVER_LIST_SLOTS);

            if (GUILayout.Button("Bake NS8 v1 Endpoints (512 Rooms + 512 Shared Slots)", GUILayout.Height(28)))
            {
                if (_targetRemote == null) AutoDetectAndLinkAudioLink();
                if (_targetRemote != null)
                {
                    if (BakeNs8Slots(_targetRemote, _ns8BaseUrl, _slotCount, _serverListSlotCount, _worldProfileSlug))
                    {
                        string slugNote = string.IsNullOrWhiteSpace(_worldProfileSlug) ? "" : (" [profile: " + SanitizeProfileSlug(_worldProfileSlug) + "]");
                        _lastStatus = "Baked " + _slotCount + " playlist slots + " + _serverListSlotCount +
                            " server-list slots + thumbnails/subtitles + 512 Rooms + 512 Shared Slots (x3 platforms) for " + _ns8BaseUrl.Trim() + slugNote;
                    }
                    else
                    {
                        _lastStatus = "Invalid NS8 Base URL. Must start with https:// or http://.";
                    }
                }
                else
                {
                    _lastStatus = "No VRVideoRemoteClient found in scene. Create a Player Rig first.";
                }
            }

            if (GUILayout.Button("Clear NS8 Endpoints (Standalone / Direct-First Only)", GUILayout.Height(24)))
            {
                if (_targetRemote == null) AutoDetectAndLinkAudioLink();
                if (_targetRemote != null)
                {
                    ClearNs8Slots(_targetRemote);
                    _lastStatus = "Cleared all NS8 v1 endpoints on " + _targetRemote.gameObject.name + " (Standalone / Direct-First Only mode).";
                }
                else
                {
                    _lastStatus = "No VRVideoRemoteClient found in scene. Create a Player Rig first.";
                }
            }

            EditorGUILayout.Space(12);
            EditorGUILayout.LabelField("3. Offline Editor Playlist Importer (Serverless Mode)", EditorStyles.boldLabel);
            _youtubePlaylistUrl = EditorGUILayout.TextField("YouTube Playlist URL", _youtubePlaylistUrl);
            if (GUILayout.Button("Import YouTube Playlist via Local yt-dlp into World"))
            {
                ImportYoutubePlaylistWithYtdlp();
            }

            EditorGUILayout.LabelField("Or paste direct URLs (one per line -- MP4, MP3, YouTube, HLS):");
            _manualUrlsText = EditorGUILayout.TextArea(_manualUrlsText, GUILayout.Height(70));
            if (GUILayout.Button("Bake Manual URLs into Local Playlist"))
            {
                BakeManualUrls();
            }

            if (!string.IsNullOrEmpty(_lastStatus))
            {
                EditorGUILayout.Space(8);
                EditorGUILayout.HelpBox(_lastStatus, MessageType.None);
            }

            EditorGUILayout.EndScrollView();
        }

        public static bool IsValidHttpUrl(string rawUrl, out Uri uri)
        {
            uri = null;
            string trimmed = (rawUrl ?? "").Trim();
            if (string.IsNullOrEmpty(trimmed) || trimmed.Length > 2048) return false;
            for (int i = 0; i < trimmed.Length; i++)
            {
                if (char.IsWhiteSpace(trimmed[i]) || char.IsControl(trimmed[i])) return false;
            }
            if (!Uri.TryCreate(trimmed, UriKind.Absolute, out uri)) return false;
            return uri.Scheme == Uri.UriSchemeHttps || uri.Scheme == Uri.UriSchemeHttp;
        }

        public static string SanitizeProfileSlug(string rawSlug)
        {
            if (string.IsNullOrWhiteSpace(rawSlug)) return "";
            string lower = rawSlug.Trim().ToLowerInvariant();
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < lower.Length && sb.Length < 32; i++)
            {
                char c = lower[i];
                bool isAlnum = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
                if (isAlnum || (c == '-' && sb.Length > 0))
                {
                    sb.Append(c);
                }
            }
            string cleaned = sb.ToString().TrimEnd('-');
            return cleaned.Length >= 2 ? cleaned : "";
        }

        public static bool BakeNs8Slots(VRVideoRemoteClient remote, string baseUrl, int count)
        {
            return BakeNs8Slots(remote, baseUrl, count, VRVideoRules.MAX_SERVER_LIST_SLOTS, "");
        }

        public static bool BakeNs8Slots(VRVideoRemoteClient remote, string baseUrl, int count, int serverListCount)
        {
            return BakeNs8Slots(remote, baseUrl, count, serverListCount, "");
        }

        public static bool BakeNs8Slots(VRVideoRemoteClient remote, string baseUrl, int count, int serverListCount, string worldProfileSlug)
        {
            if (remote == null) return false;
            Uri parsed;
            if (!IsValidHttpUrl(baseUrl, out parsed))
            {
                Debug.LogError("[VRVideo] Invalid NS8 Base URL. Expected absolute https:// or http:// URL.");
                return false;
            }

            string cleanBase = parsed.AbsoluteUri.TrimEnd('/');
            string cleanSlug = SanitizeProfileSlug(worldProfileSlug);
            int clamped = Mathf.Clamp(count, 1, VRVideoRules.MAX_SLOTS);
            int clampedServerSlots = Mathf.Clamp(serverListCount, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            Undo.RecordObject(remote, "Bake VR-Video NS8 Slots");

            // Assign distinct VRCUrl instances so serialized VRCUrl fields never alias VRCUrl.Empty
            remote.enableRemoteService = true;
            remote.fallbackHelperHost = parsed.Host;
            if (!string.IsNullOrEmpty(cleanSlug))
            {
                remote.bootstrapUrl = new VRCUrl(cleanBase + "/api/v1/profiles/" + cleanSlug + "/bootstrap.json");
                remote.configUrl = new VRCUrl(cleanBase + "/api/v1/profiles/" + cleanSlug + "/config.json");
            }
            else
            {
                remote.bootstrapUrl = new VRCUrl(cleanBase + "/api/v1/bootstrap.json");
                remote.configUrl = new VRCUrl(cleanBase + "/api/v1/config.json");
            }
            remote.catalogUrl = new VRCUrl(cleanBase + "/api/v1/catalog.json");
            remote.pcSlotUrls = CreateVrcUrlPool(cleanBase + "/api/v1/m/pc/", clamped);
            remote.androidSlotUrls = CreateVrcUrlPool(cleanBase + "/api/v1/m/android/", clamped);
            remote.iosSlotUrls = CreateVrcUrlPool(cleanBase + "/api/v1/m/ios/", clamped);

            // Server Lists index, global 2,048-slot search index, 32 compact 64-item page URLs, and platform media slots (0..2047)
            remote.serverListIndexUrl = new VRCUrl(cleanBase + "/api/v1/server-lists/index.json");
            remote.serverListSearchIndexUrl = new VRCUrl(cleanBase + "/api/v1/server-lists/search-index.json");
            remote.serverListPageUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/server-lists/p/", ".json", VRVideoRules.MAX_SERVER_LIST_PAGES);
            remote.serverListPcSlots = CreateVrcUrlPool(cleanBase + "/api/v1/s/pc/", clampedServerSlots);
            remote.serverListAndroidSlots = CreateVrcUrlPool(cleanBase + "/api/v1/s/android/", clampedServerSlots);
            remote.serverListIosSlots = CreateVrcUrlPool(cleanBase + "/api/v1/s/ios/", clampedServerSlots);

            // Cover thumbnails & synced subtitle JSON slots (v1.3+ / v1.5+)
            remote.thumbnailSlotUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/thumb/", ".jpg", clamped);
            remote.serverListThumbnailSlotUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/server-lists/thumb/", ".jpg", clampedServerSlots);
            remote.subtitleSlotUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/subs/", ".json", clamped);
            remote.serverListSubtitleSlotUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/server-lists/subs/", ".json", clampedServerSlots);

            // 512 collision-free Web-Remote rooms + 512 shared dynamic media & subtitle pool slots per platform + global & per-room idle branding
            remote.roomStateUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/rooms/", "/state.json", VRVideoRules.MAX_ROOMS);
            remote.roomQrUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/rooms/", "/qr.png", VRVideoRules.MAX_ROOMS);
            remote.roomBrandingUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/rooms/", "/branding/idle.jpg", VRVideoRules.MAX_ROOMS);
            remote.roomV2StreamJsonUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v2/rooms/", "/a.json", VRVideoRules.MAX_ROOMS);
            remote.roomV2StreamPngUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v2/rooms/", "/a.png", VRVideoRules.MAX_ROOMS);
            remote.dynamicPcSlots = CreateVrcUrlPool(cleanBase + "/api/v1/dyn/pc/", VRVideoRules.MAX_DYNAMIC_SLOTS);
            remote.dynamicAndroidSlots = CreateVrcUrlPool(cleanBase + "/api/v1/dyn/android/", VRVideoRules.MAX_DYNAMIC_SLOTS);
            remote.dynamicIosSlots = CreateVrcUrlPool(cleanBase + "/api/v1/dyn/ios/", VRVideoRules.MAX_DYNAMIC_SLOTS);
            remote.dynamicSubtitleSlotUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/dyn/subs/", ".json", VRVideoRules.MAX_DYNAMIC_SLOTS);
            if (!string.IsNullOrEmpty(cleanSlug))
            {
                remote.idleBrandingUrl = new VRCUrl(cleanBase + "/api/v1/profiles/" + cleanSlug + "/branding/idle.jpg");
            }
            else
            {
                remote.idleBrandingUrl = new VRCUrl(cleanBase + "/api/v1/branding/idle.jpg");
            }
            remote.roomPcSlots = new VRCUrl[0];
            remote.roomAndroidSlots = new VRCUrl[0];
            remote.roomIosSlots = new VRCUrl[0];

            UdonSharpEditorUtility.CopyProxyToUdon(remote);
            EditorUtility.SetDirty(remote);

            VRVideoV2BurstRelay burstRelay = FindBurstRelayForRemote(remote);
            if (burstRelay != null)
            {
                BakeV2BurstRelaySlots(burstRelay, cleanBase);
            }

            Debug.Log("[VRVideo] Baked NS8 v1/v2 endpoints (" + clamped + " playlist slots, " + clampedServerSlots +
                " server-list slots, thumbs, subs, global & per-room idle branding" +
                (string.IsNullOrEmpty(cleanSlug) ? "" : (", profile=" + cleanSlug)) +
                ", 512 Rooms + API v2 Dual-Bucket/Burst Pools + 512 Shared Media & Lyric Slots) for " + cleanBase);
            return true;
        }

        public static void ClearNs8Slots(VRVideoRemoteClient remote)
        {
            if (remote == null) return;
            Undo.RecordObject(remote, "Clear VR-Video NS8 Slots");

            remote.enableRemoteService = false;
            remote.fallbackHelperHost = "";
            remote.bootstrapUrl = VRCUrl.Empty;
            remote.configUrl = VRCUrl.Empty;
            remote.catalogUrl = VRCUrl.Empty;
            remote.serverListIndexUrl = VRCUrl.Empty;
            remote.serverListSearchIndexUrl = VRCUrl.Empty;
            remote.idleBrandingUrl = VRCUrl.Empty;

            remote.pcSlotUrls = new VRCUrl[0];
            remote.androidSlotUrls = new VRCUrl[0];
            remote.iosSlotUrls = new VRCUrl[0];
            remote.serverListPageUrls = new VRCUrl[0];
            remote.serverListPcSlots = new VRCUrl[0];
            remote.serverListAndroidSlots = new VRCUrl[0];
            remote.serverListIosSlots = new VRCUrl[0];
            remote.thumbnailSlotUrls = new VRCUrl[0];
            remote.serverListThumbnailSlotUrls = new VRCUrl[0];
            remote.subtitleSlotUrls = new VRCUrl[0];
            remote.serverListSubtitleSlotUrls = new VRCUrl[0];
            remote.roomStateUrls = new VRCUrl[0];
            remote.roomQrUrls = new VRCUrl[0];
            remote.roomBrandingUrls = new VRCUrl[0];
            remote.roomV2StreamJsonUrls = new VRCUrl[0];
            remote.roomV2StreamPngUrls = new VRCUrl[0];
            remote.dynamicPcSlots = new VRCUrl[0];
            remote.dynamicAndroidSlots = new VRCUrl[0];
            remote.dynamicIosSlots = new VRCUrl[0];
            remote.dynamicSubtitleSlotUrls = new VRCUrl[0];
            remote.roomPcSlots = new VRCUrl[0];
            remote.roomAndroidSlots = new VRCUrl[0];
            remote.roomIosSlots = new VRCUrl[0];

            UdonSharpEditorUtility.CopyProxyToUdon(remote);
            EditorUtility.SetDirty(remote);

            VRVideoV2BurstRelay burstRelay = FindBurstRelayForRemote(remote);
            if (burstRelay != null)
            {
                ClearV2BurstRelaySlots(burstRelay);
            }

            Debug.Log("[VRVideo] Cleared NS8 v1/v2 endpoints (Standalone / Direct-First mode).");
        }

        public static VRVideoV2BurstRelay EnsureV2BurstRelayOnRig(GameObject rigRoot)
        {
            if (rigRoot == null) return null;
            VRVideoPlayerCore core = rigRoot.GetComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = rigRoot.GetComponent<VRVideoRemoteClient>();

            VRVideoV2BurstRelay relay = rigRoot.GetComponentInChildren<VRVideoV2BurstRelay>(true);
            if (relay == null)
            {
                Transform existingChild = rigRoot.transform.Find("V2BurstRelay");
                GameObject relayObj = existingChild != null ? existingChild.gameObject : new GameObject("V2BurstRelay");
                if (existingChild == null)
                {
                    relayObj.transform.SetParent(rigRoot.transform, false);
                }
                relay = relayObj.GetComponent<VRVideoV2BurstRelay>();
                if (relay == null)
                {
                    relay = relayObj.AddUdonSharpComponent<VRVideoV2BurstRelay>();
                }
            }

            Undo.RecordObject(relay, "Wire VR-Video API v2 Burst Relay");
            relay.core = core;
            relay.remoteClient = remote;
            UdonSharpEditorUtility.CopyProxyToUdon(relay);
            EditorUtility.SetDirty(relay);
            return relay;
        }

        private static VRVideoV2BurstRelay FindBurstRelayForRemote(VRVideoRemoteClient remote)
        {
            if (remote == null) return null;
            VRVideoV2BurstRelay relay = remote.GetComponentInChildren<VRVideoV2BurstRelay>(true);
            if (relay != null) return relay;
            if (remote.core != null)
            {
                relay = remote.core.GetComponentInChildren<VRVideoV2BurstRelay>(true);
                if (relay != null) return relay;
            }
            VRVideoV2BurstRelay[] allRelays = FindObjectsOfType<VRVideoV2BurstRelay>(true);
            for (int i = 0; i < allRelays.Length; i++)
            {
                if (allRelays[i] != null && (allRelays[i].remoteClient == remote || (remote.core != null && allRelays[i].core == remote.core)))
                {
                    return allRelays[i];
                }
            }
            return null;
        }

        public static void BakeV2BurstRelaySlots(VRVideoV2BurstRelay relay, string cleanBase)
        {
            if (relay == null || string.IsNullOrEmpty(cleanBase)) return;
            string trimmedBase = cleanBase.TrimEnd('/');
            Undo.RecordObject(relay, "Bake VR-Video API v2 Burst Relay Slots");
            relay.roomV2BurstJsonUrls = CreateVrcUrlPoolWithSuffix(trimmedBase + "/api/v2/rooms/", "/b.json", VRVideoRules.MAX_ROOMS);
            relay.roomV2BurstPngUrls = CreateVrcUrlPoolWithSuffix(trimmedBase + "/api/v2/rooms/", "/b.png", VRVideoRules.MAX_ROOMS);
            UdonSharpEditorUtility.CopyProxyToUdon(relay);
            EditorUtility.SetDirty(relay);
        }

        public static void ClearV2BurstRelaySlots(VRVideoV2BurstRelay relay)
        {
            if (relay == null) return;
            Undo.RecordObject(relay, "Clear VR-Video API v2 Burst Relay Slots");
            relay.roomV2BurstJsonUrls = new VRCUrl[0];
            relay.roomV2BurstPngUrls = new VRCUrl[0];
            UdonSharpEditorUtility.CopyProxyToUdon(relay);
            EditorUtility.SetDirty(relay);
        }

        private static VRCUrl[] CreateVrcUrlPoolWithSuffix(string prefix, string suffix, int count)
        {
            VRCUrl[] pool = new VRCUrl[count];
            for (int i = 0; i < count; i++)
            {
                pool[i] = new VRCUrl(prefix + i + suffix);
            }
            return pool;
        }

        private static VRCUrl[] CreateVrcUrlPool(string prefix, int count)
        {
            VRCUrl[] pool = new VRCUrl[count];
            for (int i = 0; i < count; i++)
            {
                pool[i] = new VRCUrl(prefix + i);
            }
            return pool;
        }

        private static void SetVrcUrlProperty(SerializedProperty prop, string url)
        {
            if (prop == null) return;
            SerializedProperty inner = prop.FindPropertyRelative("url");
            if (inner != null)
            {
                inner.stringValue = url;
            }
        }

        private static void EnsureAssetFolder(string folderPath)
        {
            if (string.IsNullOrEmpty(folderPath)) return;
            folderPath = folderPath.Replace('\\', '/').TrimEnd('/');
            if (AssetDatabase.IsValidFolder(folderPath)) return;

            int slash = folderPath.LastIndexOf('/');
            if (slash > 0)
            {
                string parent = folderPath.Substring(0, slash);
                string leaf = folderPath.Substring(slash + 1);
                EnsureAssetFolder(parent);
                if (!AssetDatabase.IsValidFolder(folderPath))
                {
                    AssetDatabase.CreateFolder(parent, leaf);
                    AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                }
            }
        }

        private static T LoadOrCreateAssetInDir<T>(string assetDir, string fileName, Func<T> factory) where T : UnityEngine.Object
        {
            EnsureAssetFolder(assetDir);
            string path = assetDir.TrimEnd('/') + "/" + fileName;
            T existing = AssetDatabase.LoadAssetAtPath<T>(path);
            if (existing != null)
            {
                return existing;
            }

            T created = factory();
            if (path.StartsWith("Packages/", StringComparison.OrdinalIgnoreCase))
            {
                string ext = Path.GetExtension(fileName);
                string tempPath = "Assets/_vrv_tmp_" + Guid.NewGuid().ToString("N") + ext;
                AssetDatabase.CreateAsset(created, tempPath);
                AssetDatabase.SaveAssets();
                string moveErr = AssetDatabase.MoveAsset(tempPath, path);
                if (!string.IsNullOrEmpty(moveErr))
                {
                    AssetDatabase.DeleteAsset(tempPath);
                    throw new InvalidOperationException("Failed to move generated asset to " + path + ": " + moveErr);
                }
                AssetDatabase.SaveAssets();
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                return AssetDatabase.LoadAssetAtPath<T>(path);
            }

            AssetDatabase.CreateAsset(created, path);
            AssetDatabase.SaveAssets();
            return created;
        }

        private static TMP_FontAsset ResolveTmpFont()
        {
            TMP_FontAsset font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/TextMesh Pro/Resources/Fonts & Materials/LiberationSans SDF.asset");
            if (font == null && TMP_Settings.instance != null)
            {
                font = TMP_Settings.defaultFontAsset;
            }
            return font;
        }

        private void CreateCompleteRig(int skinIndex)
        {
            GameObject root = CreateRigInActiveScene(skinIndex);
            _targetCore = root.GetComponent<VRVideoPlayerCore>();
            _targetRemote = root.GetComponent<VRVideoRemoteClient>();

            string trimmedUrl = (_ns8BaseUrl ?? "").Trim().TrimEnd('/');
            bool hasCustomOverride = !string.Equals(trimmedUrl, DefaultCommunityRelayUrl, StringComparison.OrdinalIgnoreCase)
                || !string.IsNullOrWhiteSpace(_worldProfileSlug);
            if (_targetRemote != null && hasCustomOverride && IsValidHttpUrl(_ns8BaseUrl, out _))
            {
                BakeNs8Slots(_targetRemote, _ns8BaseUrl, _slotCount, _serverListSlotCount, _worldProfileSlug);
            }

            AutoDetectAndLinkAudioLink();
            Selection.activeGameObject = root;
            string relayNote = (_targetRemote != null && hasCustomOverride && IsValidHttpUrl(_ns8BaseUrl, out _))
                ? trimmedUrl
                : DefaultCommunityRelayUrl;
            _lastStatus = "Created " + root.name + " with 4-Tab Control Deck, Ambilight, Subtitles & pre-baked relay " + relayNote + " (assets in " + GeneratedAssetsDir + ").";
        }

        private void WireAmbilightAndSubtitlesInScene()
        {
            if (_targetCore == null) _targetCore = FindObjectOfType<VRVideoPlayerCore>();
            if (_targetCore == null)
            {
                _lastStatus = "No VRVideoPlayerCore found in scene. Create a Player Rig first.";
                return;
            }

            WireAmbilightAndSubtitles(_targetCore.gameObject, GeneratedAssetsDir);
            _lastStatus = "Wired VRVideoAmbilightDriver & VRVideoSubtitleController cleanly on " + _targetCore.gameObject.name + ".";
        }

        public static void WireAmbilightAndSubtitles(GameObject rigRoot, string assetsDir)
        {
            if (rigRoot == null) return;
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;

            VRVideoPlayerCore core = rigRoot.GetComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = rigRoot.GetComponent<VRVideoRemoteClient>();
            VRVideoScreenManager screenMgr = rigRoot.GetComponent<VRVideoScreenManager>();
            VRVideoUIController uiCtrl = rigRoot.GetComponentInChildren<VRVideoUIController>(true);

            Material ambilightMat = LoadOrCreateAssetInDir(dir, "VRVideo_Ambilight.mat", () =>
            {
                Shader ambShader = Shader.Find("VRVideo/Ambilight") ?? Shader.Find("Unlit/Color");
                return new Material(ambShader);
            });

            VRVideoAmbilightDriver ambDriver = rigRoot.GetComponent<VRVideoAmbilightDriver>();
            if (ambDriver == null)
            {
                ambDriver = rigRoot.AddUdonSharpComponent<VRVideoAmbilightDriver>();
                ambDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
            }

            if (ambDriver.ambilightRenderers == null || ambDriver.ambilightRenderers.Length == 0)
            {
                Transform mainTf = rigRoot.transform.Find("MainScreen");
                Vector3 basePos = mainTf != null ? mainTf.localPosition : new Vector3(0f, 2.65f, 0.45f);
                Vector3 baseScale = mainTf != null ? mainTf.localScale : new Vector3(3.2f, 1.8f, 1f);
                Renderer rimRenderer = CreateAmbilightQuad(
                    rigRoot.transform,
                    "AmbilightRim",
                    basePos + new Vector3(0f, 0f, 0.04f),
                    Vector3.zero,
                    new Vector3(baseScale.x + 0.30f, baseScale.y + 0.30f, 1f),
                    ambilightMat);
                ambDriver.ambilightRenderers = new Renderer[] { rimRenderer };
            }

            if (screenMgr != null)
            {
                screenMgr.ambilightDriver = ambDriver;
                EditorUtility.SetDirty(screenMgr);
            }

            VRVideoSubtitleController subCtrl = rigRoot.GetComponent<VRVideoSubtitleController>();
            if (subCtrl == null)
            {
                subCtrl = rigRoot.AddUdonSharpComponent<VRVideoSubtitleController>();
            }
            subCtrl.core = core;
            subCtrl.remoteClient = remote;
            subCtrl.fontSizePresets = new float[] { 24f, 34f, 46f };

            if (subCtrl.subtitleText == null || subCtrl.subtitleBackground == null)
            {
                Transform mainTf = rigRoot.transform.Find("MainScreen");
                Vector3 subPos = mainTf != null
                    ? new Vector3(mainTf.localPosition.x, mainTf.localPosition.y - (mainTf.localScale.y * 0.5f) - 0.22f, mainTf.localPosition.z - 0.03f)
                    : new Vector3(0f, 1.52f, 0.42f);
                BuildSubtitleOverlayCanvas(rigRoot.transform, subCtrl, subPos, 0.0022f);
            }

            if (subCtrl.toastText == null || subCtrl.toastBackground == null)
            {
                Transform mainTf = rigRoot.transform.Find("MainScreen");
                Vector3 toastPos = mainTf != null
                    ? new Vector3(mainTf.localPosition.x, mainTf.localPosition.y + (mainTf.localScale.y * 0.5f) - 0.16f, mainTf.localPosition.z - 0.03f)
                    : new Vector3(0f, 3.59f, 0.52f);
                BuildScreenToastCanvas(rigRoot.transform, subCtrl, toastPos, 0.0022f);
            }

            if (subCtrl.hudNoticeRoot == null)
            {
                BuildHudNotificationCanvas(rigRoot.transform, subCtrl);
            }

            if (core != null)
            {
                core.subtitleController = subCtrl;
                EditorUtility.SetDirty(core);
            }

            if (uiCtrl != null)
            {
                uiCtrl.screenManager = screenMgr;
                uiCtrl.ambilightDriver = ambDriver;
                uiCtrl.subtitleController = subCtrl;
                EditorUtility.SetDirty(uiCtrl);
            }

            SyncAllUdonProxies(rigRoot);
        }

        // ---- 9 Shared Built-In Standard PBR Materials + Clean FBX Mesh Instantiation (v2.3+) ----

        public static Dictionary<string, Material> EnsureSharedPbrMaterials(string assetsDir)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? PackagePrefabAssetsDir : assetsDir;
            EnsureAssetFolder(dir);

            Dictionary<string, Material> map = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            map["VRV_Mat_AnodizedDark"] = EnsurePbrMaterial(dir, "VRV_Mat_AnodizedDark", "#141821", 0.78f, 0.62f, false, Color.black);
            map["VRV_Mat_BrushedTitanium"] = EnsurePbrMaterial(dir, "VRV_Mat_BrushedTitanium", "#8b96a8", 0.85f, 0.70f, false, Color.black);
            map["VRV_Mat_MatteChassis"] = EnsurePbrMaterial(dir, "VRV_Mat_MatteChassis", "#0c0f15", 0.15f, 0.38f, false, Color.black);
            map["VRV_Mat_AcousticGrille"] = EnsurePbrMaterial(dir, "VRV_Mat_AcousticGrille", "#181c24", 0.05f, 0.20f, false, Color.black);
            map["VRV_Mat_WalnutWood"] = EnsurePbrMaterial(dir, "VRV_Mat_WalnutWood", "#472c1e", 0.00f, 0.42f, false, Color.black);
            map["VRV_Mat_SatinBrass"] = EnsurePbrMaterial(dir, "VRV_Mat_SatinBrass", "#b89254", 0.88f, 0.72f, false, Color.black);
            map["VRV_Mat_DarkGlass"] = EnsurePbrMaterial(dir, "VRV_Mat_DarkGlass", "#070a10", 0.15f, 0.92f, false, Color.black);
            map["VRV_Mat_EmissiveCyan"] = EnsurePbrMaterial(dir, "VRV_Mat_EmissiveCyan", "#18c9ff", 0.10f, 0.80f, true, new Color(0.12f, 0.95f, 1.30f, 1f));
            map["VRV_Mat_EmissiveMagenta"] = EnsurePbrMaterial(dir, "VRV_Mat_EmissiveMagenta", "#db38f5", 0.10f, 0.80f, true, new Color(1.10f, 0.20f, 1.25f, 1f));
            return map;
        }

        private static Material EnsurePbrMaterial(
            string assetsDir,
            string matName,
            string hexColor,
            float metallic,
            float smoothness,
            bool emissive,
            Color hdrEmissionColor)
        {
            Shader stdShader = Shader.Find("Standard") ?? Shader.Find("Mobile/Diffuse");
            Material mat = LoadOrCreateAssetInDir(assetsDir, matName + ".mat", () => new Material(stdShader));
            if (stdShader != null && mat.shader != stdShader)
            {
                mat.shader = stdShader;
            }

            Color baseColor = Color.gray;
            ColorUtility.TryParseHtmlString(hexColor, out baseColor);
            baseColor.a = 1f;
            mat.color = baseColor;

            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);

            if (emissive)
            {
                mat.EnableKeyword("_EMISSION");
                mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", hdrEmissionColor);
            }
            else
            {
                mat.DisableKeyword("_EMISSION");
                mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
                if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", Color.black);
            }

            EditorUtility.SetDirty(mat);
            return mat;
        }

        public static Material EnsureWorldTextSingleSidedMaterial(string assetsDir, TMP_FontAsset font)
        {
            if (font == null) font = ResolveTmpFont();
            if (font == null) return null;

            string dir = string.IsNullOrEmpty(assetsDir) ? PackagePrefabAssetsDir : assetsDir;
            // Prefer the shared package asset when present so scene spawns and Creator Prefabs share one material.
            string pkgMatPath = PackagePrefabAssetsDir + "/VRV_Mat_WorldText_SingleSided.mat";
            Material mat = null;
            if (!string.Equals(dir, PackagePrefabAssetsDir, StringComparison.OrdinalIgnoreCase))
            {
                mat = AssetDatabase.LoadAssetAtPath<Material>(pkgMatPath);
            }

            Shader sdfShader = Shader.Find("VRVideo/WorldTextSDF") ?? Shader.Find("TextMeshPro/Mobile/Distance Field");
            if (sdfShader == null) return font.material;

            if (mat == null)
            {
                mat = LoadOrCreateAssetInDir(dir, "VRV_Mat_WorldText_SingleSided.mat", () => new Material(sdfShader));
            }
            if (mat == null) return font.material;

            if (mat.shader != sdfShader)
            {
                mat.shader = sdfShader;
            }

            Material src = font.material;
            Texture atlasTex = font.atlasTexture != null ? (Texture)font.atlasTexture : (src != null && src.HasProperty("_MainTex") ? src.GetTexture("_MainTex") : null);
            if (atlasTex != null && mat.HasProperty("_MainTex"))
            {
                mat.SetTexture("_MainTex", atlasTex);
            }

            string[] floatProps = new string[]
            {
                "_TextureWidth",
                "_TextureHeight",
                "_GradientScale",
                "_WeightNormal",
                "_WeightBold",
                "_ScaleRatioA",
                "_ScaleRatioB",
                "_ScaleRatioC",
                "_ScaleX",
                "_ScaleY",
                "_PerspectiveFilter",
                "_Sharpness",
                "_FaceDilate",
                "_OutlineWidth",
                "_OutlineSoftness",
                "_ShaderFlags"
            };
            if (src != null)
            {
                for (int i = 0; i < floatProps.Length; i++)
                {
                    string prop = floatProps[i];
                    if (src.HasProperty(prop) && mat.HasProperty(prop))
                    {
                        mat.SetFloat(prop, src.GetFloat(prop));
                    }
                }
            }

            if (mat.HasProperty("_FaceColor")) mat.SetColor("_FaceColor", Color.white);
            if (mat.HasProperty("_OutlineColor")) mat.SetColor("_OutlineColor", Color.black);
            // Enforce hardware backface culling (Cull Back = 2) so double-sided barrier signs never bleed through.
            if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", (float)CullMode.Back);

            EditorUtility.SetDirty(mat);
            return mat;
        }

        public static GameObject InstantiateModelWithSharedPbr(
            string modelName,
            Transform parent,
            Vector3 localPos,
            Vector3 localEuler,
            string assetsDir,
            bool addBoxCollider)
        {
            return InstantiateModelWithSharedPbr(modelName, parent, localPos, localEuler, assetsDir, addBoxCollider, null);
        }

        public static GameObject InstantiateModelWithSharedPbr(
            string modelName,
            Transform parent,
            Vector3 localPos,
            Vector3 localEuler,
            string assetsDir,
            bool addBoxCollider,
            Dictionary<string, Material> slotOverrides)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? PackagePrefabAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);

            string fbxPath = PackagePrefabModelsDir + "/" + modelName + ".fbx";
            GameObject modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (modelAsset == null)
            {
                throw new InvalidOperationException("[VRVideo] Missing sculpted FBX model asset at: " + fbxPath);
            }

            MeshFilter[] srcFilters = modelAsset.GetComponentsInChildren<MeshFilter>(true);
            if (srcFilters == null || srcFilters.Length == 0)
            {
                throw new InvalidOperationException("[VRVideo] FBX model contains no MeshFilter: " + fbxPath);
            }

            GameObject go = new GameObject(modelName);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.Euler(localEuler);
            go.transform.localScale = Vector3.one;

            if (srcFilters.Length == 1 && srcFilters[0].transform == modelAsset.transform)
            {
                MeshFilter mf = go.AddComponent<MeshFilter>();
                mf.sharedMesh = srcFilters[0].sharedMesh;
                MeshRenderer mr = go.AddComponent<MeshRenderer>();
                MeshRenderer srcMr = srcFilters[0].GetComponent<MeshRenderer>();
                mr.sharedMaterials = MapSharedPbrMaterials(srcMr != null ? srcMr.sharedMaterials : null, pbrMats, slotOverrides, modelName);

                if (addBoxCollider)
                {
                    go.AddComponent<BoxCollider>();
                }
            }
            else
            {
                Bounds combinedBounds = new Bounds(Vector3.zero, Vector3.zero);
                bool hasBounds = false;

                for (int i = 0; i < srcFilters.Length; i++)
                {
                    MeshFilter srcMf = srcFilters[i];
                    if (srcMf == null || srcMf.sharedMesh == null) continue;

                    GameObject child = new GameObject(srcMf.gameObject.name);
                    child.transform.SetParent(go.transform, false);
                    child.transform.localPosition = srcMf.transform.localPosition;
                    child.transform.localRotation = srcMf.transform.localRotation;
                    child.transform.localScale = srcMf.transform.localScale;

                    MeshFilter mf = child.AddComponent<MeshFilter>();
                    mf.sharedMesh = srcMf.sharedMesh;
                    MeshRenderer mr = child.AddComponent<MeshRenderer>();
                    MeshRenderer srcMr = srcMf.GetComponent<MeshRenderer>();
                    mr.sharedMaterials = MapSharedPbrMaterials(srcMr != null ? srcMr.sharedMaterials : null, pbrMats, slotOverrides, modelName);

                    Bounds b = srcMf.sharedMesh.bounds;
                    Vector3 bCenter = child.transform.localPosition + (child.transform.localRotation * Vector3.Scale(b.center, child.transform.localScale));
                    Vector3 bSize = Vector3.Scale(b.size, new Vector3(
                        Mathf.Abs(child.transform.localScale.x),
                        Mathf.Abs(child.transform.localScale.y),
                        Mathf.Abs(child.transform.localScale.z)));
                    Bounds localB = new Bounds(bCenter, bSize);
                    if (!hasBounds)
                    {
                        combinedBounds = localB;
                        hasBounds = true;
                    }
                    else
                    {
                        combinedBounds.Encapsulate(localB);
                    }
                }

                if (addBoxCollider && hasBounds)
                {
                    BoxCollider col = go.AddComponent<BoxCollider>();
                    col.center = combinedBounds.center;
                    col.size = combinedBounds.size;
                }
            }

            return go;
        }

        private static Material[] MapSharedPbrMaterials(
            Material[] srcMaterials,
            Dictionary<string, Material> pbrMats,
            Dictionary<string, Material> slotOverrides,
            string modelName)
        {
            Material fallback = pbrMats["VRV_Mat_MatteChassis"];
            if (srcMaterials == null || srcMaterials.Length == 0)
            {
                return new Material[] { fallback };
            }

            Material[] mapped = new Material[srcMaterials.Length];
            for (int i = 0; i < srcMaterials.Length; i++)
            {
                string rawName = srcMaterials[i] != null ? srcMaterials[i].name : "";
                string cleanName = rawName.Replace(" (Instance)", "").Trim();
                int dotIdx = cleanName.IndexOf('.');
                if (dotIdx > 0)
                {
                    cleanName = cleanName.Substring(0, dotIdx);
                }

                Material resolved;
                if (!string.IsNullOrEmpty(cleanName) && slotOverrides != null && slotOverrides.TryGetValue(cleanName, out resolved) && resolved != null)
                {
                    mapped[i] = resolved;
                }
                else if (!string.IsNullOrEmpty(cleanName) && pbrMats.TryGetValue(cleanName, out resolved))
                {
                    mapped[i] = resolved;
                }
                else
                {
                    Debug.LogWarning("[VRVideo] Unrecognized FBX material slot '" + rawName + "' on " + modelName + "; falling back to VRV_Mat_MatteChassis.");
                    mapped[i] = fallback;
                }
            }

            return mapped;
        }

        private static AudioSource AddConfiguredSpeakerAudioSource(Transform parent, string name, Vector3 localPos)
        {
            GameObject audioObj = new GameObject(name);
            audioObj.transform.SetParent(parent, false);
            audioObj.transform.localPosition = localPos;
            audioObj.transform.localRotation = Quaternion.identity;

            AudioSource src = audioObj.AddComponent<AudioSource>();
            src.playOnAwake = false;
            src.spatialBlend = 0.85f;
            src.minDistance = 2.0f;
            src.maxDistance = 28.0f;
            src.rolloffMode = AudioRolloffMode.Logarithmic;
            return src;
        }

        // ---- Modular Add-Ons: 1-Click Auto-Attach Scene Spawners & Prefab Builders ----

        private void CreatePortableRemoteInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject remoteRoot = CreatePortableRemotePrefabObject(GeneratedAssetsDir, true);
            VRVideoPortableRemote pr = remoteRoot.GetComponentInChildren<VRVideoPortableRemote>(true);
            if (pr != null && _targetCore != null)
            {
                AttachPortableRemoteToCore(pr, _targetCore);
            }
            SyncAllUdonProxies(remoteRoot);
            Selection.activeGameObject = remoteRoot;
            _lastStatus = "Created VRVideo_PortableRemote (+ Magnetic Dock) in scene" +
                (_targetCore != null ? (" and auto-attached to " + _targetCore.gameObject.name + ".") : ".");
        }

        private void CreateSecondaryScreenInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject tvRoot = CreateSecondaryScreenPrefabObject(GeneratedAssetsDir, true);
            if (_targetCore != null)
            {
                AttachSecondaryScreenToCore(tvRoot, _targetCore);
            }
            Selection.activeGameObject = tvRoot;
            _lastStatus = "Created VRVideo_SecondaryScreen_TV in scene" +
                (_targetCore != null ? (" and auto-attached to " + _targetCore.gameObject.name + " (16:9 secondaryScreens[] + Ambilight).") : ".");
        }

        private void CreateSpeakerTowerInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject towerRoot = CreateSpeakerTowerPrefabObject(GeneratedAssetsDir, true);
            if (_targetCore != null)
            {
                AttachSpeakerTowerToCore(towerRoot, _targetCore);
            }
            Selection.activeGameObject = towerRoot;
            _lastStatus = "Created VRVideo_SpeakerTower_AudioLink in scene" +
                (_targetCore != null ? (" and auto-attached AudioSource to " + _targetCore.gameObject.name + " extraSpeakers[].") : ".");
        }

        private void CreateQrStandInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject standRoot = CreateQrStandPrefabObject(GeneratedAssetsDir, true);
            VRVideoQrStand stand = standRoot.GetComponentInChildren<VRVideoQrStand>(true);
            if (stand != null && _targetCore != null)
            {
                AttachQrStandToCore(stand, _targetCore);
            }
            SyncAllUdonProxies(standRoot);
            Selection.activeGameObject = standRoot;
            _lastStatus = "Created VRVideo_QRStand_Tabletop in scene" +
                (_targetCore != null ? (" and auto-attached to " + _targetCore.gameObject.name + " uiListeners[].") : ".");
        }

        public static void AttachPortableRemoteToCore(VRVideoPortableRemote pr, VRVideoPlayerCore core)
        {
            if (pr == null || core == null) return;
            Undo.RecordObject(pr, "Auto-Attach Portable Remote");
            Undo.RecordObject(core, "Auto-Attach Portable Remote to Core");
            pr.core = core;
            pr.audioLinkBridge = core.audioLinkBridge;
            pr.remoteClient = core.remoteClient;

            List<UdonSharpBehaviour> listeners = new List<UdonSharpBehaviour>();
            if (core.uiListeners != null) listeners.AddRange(core.uiListeners);
            if (!listeners.Contains(pr)) listeners.Add(pr);
            core.uiListeners = listeners.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(pr);
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(pr);
            EditorUtility.SetDirty(core);
        }

        public static void AttachSecondaryScreenToCore(GameObject tvRoot, VRVideoPlayerCore core)
        {
            if (tvRoot == null || core == null) return;

            Transform screenTf = tvRoot.transform.Find("SecondaryScreenQuad");
            Renderer screenR = screenTf != null ? screenTf.GetComponent<Renderer>() : null;
            Transform ambTf = tvRoot.transform.Find("AmbilightStrip");
            Renderer ambR = ambTf != null ? ambTf.GetComponent<Renderer>() : null;

            VRVideoScreenManager screenMgr = core.screenManager;
            if (screenMgr != null && screenR != null)
            {
                Undo.RecordObject(screenMgr, "Auto-Attach Secondary Screen TV");
                List<Renderer> secList = new List<Renderer>();
                List<int> aspectList = new List<int>();
                if (screenMgr.secondaryScreens != null)
                {
                    for (int i = 0; i < screenMgr.secondaryScreens.Length; i++)
                    {
                        secList.Add(screenMgr.secondaryScreens[i]);
                        int mode = (screenMgr.secondaryScreenAspectModes != null && i < screenMgr.secondaryScreenAspectModes.Length)
                            ? screenMgr.secondaryScreenAspectModes[i]
                            : VRVideoRules.ASPECT_16_9;
                        aspectList.Add(mode);
                    }
                }
                if (!secList.Contains(screenR))
                {
                    secList.Add(screenR);
                    aspectList.Add(VRVideoRules.ASPECT_16_9);
                }
                screenMgr.secondaryScreens = secList.ToArray();
                screenMgr.secondaryScreenAspectModes = aspectList.ToArray();
                UdonSharpEditorUtility.CopyProxyToUdon(screenMgr);
                EditorUtility.SetDirty(screenMgr);

                if (screenMgr.ambilightDriver != null && ambR != null)
                {
                    VRVideoAmbilightDriver ambDriver = screenMgr.ambilightDriver;
                    Undo.RecordObject(ambDriver, "Auto-Attach Secondary Screen Ambilight");
                    List<Renderer> ambList = new List<Renderer>();
                    if (ambDriver.ambilightRenderers != null) ambList.AddRange(ambDriver.ambilightRenderers);
                    if (!ambList.Contains(ambR)) ambList.Add(ambR);
                    ambDriver.ambilightRenderers = ambList.ToArray();
                    UdonSharpEditorUtility.CopyProxyToUdon(ambDriver);
                    EditorUtility.SetDirty(ambDriver);
                }
            }

            VRVideoUIController uiCtrl = core.GetComponentInChildren<VRVideoUIController>(true);
            if (uiCtrl != null && screenR != null)
            {
                Undo.RecordObject(uiCtrl, "Add Secondary Screen to UI Targets");
                List<Renderer> visTargets = new List<Renderer>();
                if (uiCtrl.visualizerTargetRenderers != null) visTargets.AddRange(uiCtrl.visualizerTargetRenderers);
                if (!visTargets.Contains(screenR)) visTargets.Add(screenR);
                uiCtrl.visualizerTargetRenderers = visTargets.ToArray();
                UdonSharpEditorUtility.CopyProxyToUdon(uiCtrl);
                EditorUtility.SetDirty(uiCtrl);
            }
        }

        public static void AttachSpeakerTowerToCore(GameObject towerRoot, VRVideoPlayerCore core)
        {
            if (towerRoot == null || core == null || core.audioLinkBridge == null) return;
            AudioSource src = towerRoot.GetComponentInChildren<AudioSource>(true);
            if (src == null) return;

            VRVideoAudioLinkBridge bridge = core.audioLinkBridge;
            Undo.RecordObject(bridge, "Auto-Attach Speaker Tower AudioSource");
            List<AudioSource> speakers = new List<AudioSource>();
            if (bridge.extraSpeakers != null) speakers.AddRange(bridge.extraSpeakers);
            if (!speakers.Contains(src)) speakers.Add(src);
            bridge.extraSpeakers = speakers.ToArray();
            UdonSharpEditorUtility.CopyProxyToUdon(bridge);
            EditorUtility.SetDirty(bridge);
        }

        public static void AttachQrStandToCore(VRVideoQrStand stand, VRVideoPlayerCore core)
        {
            if (stand == null || core == null) return;
            Undo.RecordObject(stand, "Auto-Attach Tabletop QR Stand");
            Undo.RecordObject(core, "Auto-Attach Tabletop QR Stand to Core");
            stand.core = core;
            stand.remoteClient = core.remoteClient;

            List<UdonSharpBehaviour> listeners = new List<UdonSharpBehaviour>();
            if (core.uiListeners != null) listeners.AddRange(core.uiListeners);
            if (!listeners.Contains(stand)) listeners.Add(stand);
            core.uiListeners = listeners.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(stand);
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(stand);
            EditorUtility.SetDirty(core);
        }

        public static GameObject CreatePortableRemotePrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            EnsureSharedPbrMaterials(dir);

            // Root grounded at desk/table surface (Y = 0) containing Magnetic Dock + Docked Unibody Tablet
            GameObject root = new GameObject("VRVideo_PortableRemote");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Portable Remote");
            }

            InstantiateModelWithSharedPbr("VRV_PortableTablet_Dock", root.transform, Vector3.zero, Vector3.zero, dir, true);

            GameObject homeAnchor = new GameObject("TabletHomeTransform");
            homeAnchor.transform.SetParent(root.transform, false);
            homeAnchor.transform.localPosition = new Vector3(0f, 0.1486f, -0.0056f);
            homeAnchor.transform.localRotation = Quaternion.Euler(18f, 0f, 0f);

            GameObject tabletObj = new GameObject("PortableTablet");
            tabletObj.transform.SetParent(root.transform, false);
            tabletObj.transform.localPosition = homeAnchor.transform.localPosition;
            tabletObj.transform.localRotation = homeAnchor.transform.localRotation;

            BoxCollider pickupCol = tabletObj.AddComponent<BoxCollider>();
            pickupCol.center = Vector3.zero;
            pickupCol.size = new Vector3(0.385f, 0.255f, 0.02f);

            Rigidbody rb = tabletObj.AddComponent<Rigidbody>();
            rb.isKinematic = true;
            rb.useGravity = false;

            VRCPickup pickup = tabletObj.AddComponent<VRCPickup>();
            pickup.pickupable = true;
            pickup.DisallowTheft = false;
            pickup.AutoHold = VRC_Pickup.AutoHoldMode.Yes;
            pickup.orientation = VRC_Pickup.PickupOrientation.Any;
            pickup.InteractionText = "Grab VR-Video Remote";

            VRVideoPortableRemote controller = tabletObj.AddUdonSharpComponent<VRVideoPortableRemote>();
            controller.pickup = pickup;
            controller.homeTransform = homeAnchor.transform;

            // Sculpted rounded-corner unibody aluminum tablet body (no duplicate collider; pickupCol handles VRCPickup)
            InstantiateModelWithSharedPbr("VRV_PortableTablet_Body", tabletObj.transform, Vector3.zero, Vector3.zero, dir, false);

            // Interactive World-Space Tablet Screen Canvas flush on front glass (680 x 420 @ 0.00052 -> 0.3536m x 0.2184m)
            GameObject canvasObj = new GameObject("PortableRemoteCanvas");
            canvasObj.transform.SetParent(tabletObj.transform, false);
            canvasObj.transform.localPosition = new Vector3(0f, 0f, -0.0092f);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(0.00052f, 0.00052f, 0.00052f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform canvasRt = canvasObj.GetComponent<RectTransform>();
            canvasRt.sizeDelta = new Vector2(680f, 420f);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();
            ConfigureWalkthroughVrcUiCanvas(canvasObj, 8.0f);

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.055f, 0.078f, 0.125f, 0.98f);

            // Top accent strip
            GameObject topStrip = new GameObject("TopAccentStrip");
            topStrip.transform.SetParent(canvasObj.transform, false);
            RectTransform topRt = topStrip.AddComponent<RectTransform>();
            topRt.anchorMin = new Vector2(0f, 1f);
            topRt.anchorMax = new Vector2(1f, 1f);
            topRt.offsetMin = new Vector2(0f, -7f);
            topRt.offsetMax = Vector2.zero;
            Image topImg = topStrip.AddComponent<Image>();
            topImg.color = new Color(0.20f, 0.82f, 0.98f, 1f);

            // Header bar: title, room label & Snap Back reset button
            TextMeshProUGUI brandLbl = CreateLabel(canvasObj.transform, "RemoteBrand", "VR-VIDEO PORTABLE REMOTE", new Vector2(-175f, 178f), new Vector2(290f, 28f), 16f);
            brandLbl.color = new Color(0.36f, 0.86f, 1.0f, 1f);
            brandLbl.fontStyle = FontStyles.Bold;
            brandLbl.enableWordWrapping = false;
            brandLbl.overflowMode = TextOverflowModes.Ellipsis;

            controller.roomLabel = CreateLabel(canvasObj.transform, "RoomLabel", "Room: Off", new Vector2(85f, 178f), new Vector2(170f, 28f), 15f);
            controller.roomLabel.alignment = TextAlignmentOptions.Center;
            controller.roomLabel.color = new Color(0.42f, 0.92f, 0.72f, 1f);
            controller.roomLabel.fontStyle = FontStyles.Bold;
            controller.roomLabel.enableWordWrapping = false;
            controller.roomLabel.overflowMode = TextOverflowModes.Ellipsis;

            Button resetBtn;
            TextMeshProUGUI resetLbl = CreateButtonWithRef(canvasObj.transform, "ResetPosBtn", "Dock", new Vector2(268f, 178f), new Vector2(106f, 32f), controller, "ResetPosition", out resetBtn);
            resetBtn.GetComponent<Image>().color = new Color(0.20f, 0.30f, 0.44f, 1f);
            resetLbl.fontSize = 14f;

            // Left column: Track Title, Time, Status, Transport, Loop/A-B & Audio Controls
            controller.titleText = CreateLabel(canvasObj.transform, "TitleText", "VR-Video Ready", new Vector2(-106f, 128f), new Vector2(424f, 34f), 20f);
            controller.titleText.fontStyle = FontStyles.Bold;
            controller.titleText.enableWordWrapping = false;
            controller.titleText.overflowMode = TextOverflowModes.Ellipsis;

            controller.timeText = CreateLabel(canvasObj.transform, "TimeText", "00:00 / 00:00", new Vector2(-215f, 92f), new Vector2(205f, 26f), 16f);
            controller.timeText.color = new Color(0.76f, 0.86f, 0.96f, 1f);
            controller.timeText.enableWordWrapping = false;

            controller.statusText = CreateLabel(canvasObj.transform, "StatusText", "Idle", new Vector2(4f, 92f), new Vector2(204f, 26f), 15f);
            controller.statusText.alignment = TextAlignmentOptions.MidlineRight;
            controller.statusText.color = new Color(0.60f, 0.82f, 0.94f, 1f);
            controller.statusText.enableWordWrapping = false;
            controller.statusText.overflowMode = TextOverflowModes.Ellipsis;

            // Transport row 1: Play/Pause + Skip
            Button ppBtn;
            controller.playPauseLabel = CreateButtonWithRef(canvasObj.transform, "PlayPauseBtn", "Play / Pause", new Vector2(-214f, 32f), new Vector2(204f, 52f), controller, "OnPlayPausePressed", out ppBtn);
            ppBtn.GetComponent<Image>().color = new Color(0.08f, 0.50f, 0.38f, 1f);
            controller.playPauseLabel.fontSize = 18f;

            Button skipBtn;
            TextMeshProUGUI skipLbl = CreateButtonWithRef(canvasObj.transform, "SkipBtn", "Next / Skip", new Vector2(2f, 32f), new Vector2(204f, 52f), controller, "OnNextPressed", out skipBtn);
            skipBtn.GetComponent<Image>().color = new Color(0.11f, 0.38f, 0.62f, 1f);
            skipLbl.fontSize = 18f;

            // Transport row 2: 3-State Loop + A-B Repeat
            Button loopBtn;
            controller.loopLabel = CreateButtonWithRef(canvasObj.transform, "LoopModeBtn", "Loop: Off", new Vector2(-214f, -34f), new Vector2(204f, 48f), controller, "OnCycleLoopModePressed", out loopBtn);
            loopBtn.GetComponent<Image>().color = new Color(0.16f, 0.25f, 0.42f, 1f);
            controller.loopLabel.fontSize = 16f;

            Button abBtn;
            controller.abLoopLabel = CreateButtonWithRef(canvasObj.transform, "AbLoopBtn", "A-B: Off", new Vector2(2f, -34f), new Vector2(204f, 48f), controller, "OnMarkAbLoopPressed", out abBtn);
            abBtn.GetComponent<Image>().color = new Color(0.32f, 0.18f, 0.48f, 1f);
            controller.abLoopLabel.fontSize = 16f;

            // Audio row: Volume slider
            TextMeshProUGUI volLbl = CreateLabel(canvasObj.transform, "VolLabel", "Volume", new Vector2(-276f, -98f), new Vector2(80f, 26f), 15f);
            volLbl.color = new Color(0.76f, 0.84f, 0.94f, 1f);
            controller.volumeSlider = CreateSlider(canvasObj.transform, "VolumeSlider", new Vector2(-62f, -98f), new Vector2(332f, 26f), controller, "OnVolumeSliderChanged");
            controller.volumeSlider.value = 0.7f;

            // Audio buttons: Mute + Spatial 2D/3D
            Button muteBtn;
            controller.muteLabel = CreateButtonWithRef(canvasObj.transform, "MuteBtn", "Mute", new Vector2(-214f, -158f), new Vector2(204f, 48f), controller, "OnMutePressed", out muteBtn);
            muteBtn.GetComponent<Image>().color = new Color(0.38f, 0.18f, 0.28f, 1f);
            controller.muteLabel.fontSize = 16f;

            Button spatialBtn;
            controller.spatialAudioLabel = CreateButtonWithRef(canvasObj.transform, "SpatialBtn", "Audio: 2D", new Vector2(2f, -158f), new Vector2(204f, 48f), controller, "OnSpatialAudioPressed", out spatialBtn);
            spatialBtn.GetComponent<Image>().color = new Color(0.14f, 0.34f, 0.46f, 1f);
            controller.spatialAudioLabel.fontSize = 16f;

            // Right column: Compact Live Room QR Card
            GameObject qrCard = new GameObject("RemoteQrCard");
            qrCard.transform.SetParent(canvasObj.transform, false);
            RectTransform qrCardRt = qrCard.AddComponent<RectTransform>();
            qrCardRt.anchoredPosition = new Vector2(226f, -16f);
            qrCardRt.sizeDelta = new Vector2(188f, 188f);
            Image qrCardImg = qrCard.AddComponent<Image>();
            qrCardImg.color = Color.white;

            TextMeshProUGUI qrPlaceholder = CreateLabel(qrCard.transform, "QrPlaceholder", "Room QR", Vector2.zero, new Vector2(160f, 40f), 15f);
            qrPlaceholder.alignment = TextAlignmentOptions.Center;
            qrPlaceholder.color = new Color(0.20f, 0.25f, 0.34f, 1f);

            GameObject qrImgObj = new GameObject("RoomQrImage");
            qrImgObj.transform.SetParent(qrCard.transform, false);
            RectTransform qrImgRt = qrImgObj.AddComponent<RectTransform>();
            qrImgRt.anchoredPosition = Vector2.zero;
            qrImgRt.sizeDelta = new Vector2(174f, 174f);
            RawImage qrRaw = qrImgObj.AddComponent<RawImage>();
            qrRaw.color = Color.white;
            qrRaw.enabled = false;
            controller.roomQrImage = qrRaw;

            TextMeshProUGUI qrHint = CreateLabel(canvasObj.transform, "QrHint", "Scan QR for Mobile PWA", new Vector2(226f, -142f), new Vector2(196f, 40f), 13.5f);
            qrHint.alignment = TextAlignmentOptions.Center;
            qrHint.color = new Color(0.76f, 0.88f, 0.96f, 1f);
            qrHint.enableWordWrapping = true;

            ConfigureWalkthroughVrcUiCanvas(canvasObj, 8.0f);
            SyncAllUdonProxies(root);
            return root;
        }

        public static GameObject CreateSecondaryScreenPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            EnsureSharedPbrMaterials(dir);

            Material screenMat = LoadOrCreateAssetInDir(dir, "VRVideo_ScreenVisualizer.mat", () =>
            {
                Shader visShader = Shader.Find("VRVideo/ScreenVisualizer") ?? Shader.Find("Unlit/Color");
                return new Material(visShader);
            });

            Material ambilightMat = LoadOrCreateAssetInDir(dir, "VRVideo_Ambilight.mat", () =>
            {
                Shader ambShader = Shader.Find("VRVideo/Ambilight") ?? Shader.Find("Unlit/Color");
                return new Material(ambShader);
            });

            GameObject root = new GameObject("VRVideo_SecondaryScreen_TV");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Secondary Screen TV");
            }

            InstantiateModelWithSharedPbr("VRV_SecondaryMonitor", root.transform, Vector3.zero, Vector3.zero, dir, true);

            GameObject screenQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            screenQuad.name = "SecondaryScreenQuad";
            screenQuad.transform.SetParent(root.transform, false);
            screenQuad.transform.localPosition = new Vector3(0f, 0.62f, -0.03f);
            screenQuad.transform.localRotation = Quaternion.identity;
            screenQuad.transform.localScale = new Vector3(1.60f, 0.90f, 1f);
            Collider quadCol = screenQuad.GetComponent<Collider>();
            if (quadCol != null) DestroyImmediate(quadCol);
            Renderer quadR = screenQuad.GetComponent<Renderer>();
            quadR.sharedMaterial = screenMat;

            CreateAmbilightQuad(
                root.transform,
                "AmbilightStrip",
                new Vector3(0f, 0.62f, 0.052f),
                Vector3.zero,
                new Vector3(1.72f, 1.02f, 1f),
                ambilightMat);

            return root;
        }

        public static GameObject CreateSpeakerTowerPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            EnsureSharedPbrMaterials(dir);

            GameObject root = new GameObject("VRVideo_SpeakerTower_AudioLink");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Speaker Tower");
            }

            InstantiateModelWithSharedPbr("VRV_StudioSpeakerTower", root.transform, Vector3.zero, Vector3.zero, dir, true);
            AddConfiguredSpeakerAudioSource(root.transform, "SpeakerAudioSource", new Vector3(0f, 1.15f, -0.22f));

            return root;
        }

        public static GameObject CreateQrStandPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            EnsureSharedPbrMaterials(dir);

            GameObject root = new GameObject("VRVideo_QRStand_Tabletop");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Tabletop QR Stand");
            }

            VRVideoQrStand stand = root.AddUdonSharpComponent<VRVideoQrStand>();

            InstantiateModelWithSharedPbr("VRV_TabletopQrStand", root.transform, Vector3.zero, Vector3.zero, dir, true);

            // Flush angled World-Space QR Canvas (440 x 540 @ 0.0005 -> 0.220m x 0.270m inside 0.224m x 0.280m glass)
            GameObject canvasObj = new GameObject("QrStandCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0f, 0.1919f, 0.0018f);
            canvasObj.transform.localRotation = Quaternion.Euler(15f, 0f, 0f);
            canvasObj.transform.localScale = new Vector3(0.0005f, 0.0005f, 0.0005f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform canvasRt = canvasObj.GetComponent<RectTransform>();
            canvasRt.sizeDelta = new Vector2(440f, 540f);

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.045f, 0.068f, 0.115f, 0.98f);

            GameObject topStrip = new GameObject("TopAccentStrip");
            topStrip.transform.SetParent(canvasObj.transform, false);
            RectTransform topRt = topStrip.AddComponent<RectTransform>();
            topRt.anchorMin = new Vector2(0f, 1f);
            topRt.anchorMax = new Vector2(1f, 1f);
            topRt.offsetMin = new Vector2(0f, -8f);
            topRt.offsetMax = Vector2.zero;
            Image topImg = topStrip.AddComponent<Image>();
            topImg.color = new Color(0.18f, 0.82f, 0.98f, 1f);

            TextMeshProUGUI brand = CreateLabel(canvasObj.transform, "QrStandBrand", "VR-VIDEO WEB REMOTE", new Vector2(0f, 238f), new Vector2(400f, 28f), 17f);
            brand.alignment = TextAlignmentOptions.Center;
            brand.color = new Color(0.42f, 0.88f, 1.0f, 1f);
            brand.fontStyle = FontStyles.Bold;
            brand.enableWordWrapping = false;

            stand.roomLabel = CreateLabel(canvasObj.transform, "RoomLabel", "ROOM 01", new Vector2(0f, 198f), new Vector2(400f, 40f), 30f);
            stand.roomLabel.alignment = TextAlignmentOptions.Center;
            stand.roomLabel.color = Color.white;
            stand.roomLabel.fontStyle = FontStyles.Bold;
            stand.roomLabel.enableWordWrapping = false;
            stand.roomLabel.overflowMode = TextOverflowModes.Ellipsis;

            GameObject qrCard = new GameObject("QrCardBackdrop");
            qrCard.transform.SetParent(canvasObj.transform, false);
            RectTransform qrCardRt = qrCard.AddComponent<RectTransform>();
            qrCardRt.anchoredPosition = new Vector2(0f, 16f);
            qrCardRt.sizeDelta = new Vector2(292f, 292f);
            Image qrCardImg = qrCard.AddComponent<Image>();
            qrCardImg.color = Color.white;

            TextMeshProUGUI qrPlaceholder = CreateLabel(qrCard.transform, "QrPlaceholder", "SCAN ROOM QR", Vector2.zero, new Vector2(250f, 48f), 22f);
            qrPlaceholder.alignment = TextAlignmentOptions.Center;
            qrPlaceholder.color = new Color(0.18f, 0.24f, 0.34f, 1f);
            qrPlaceholder.fontStyle = FontStyles.Bold;

            GameObject qrImgObj = new GameObject("QrImage");
            qrImgObj.transform.SetParent(qrCard.transform, false);
            RectTransform qrImgRt = qrImgObj.AddComponent<RectTransform>();
            qrImgRt.anchoredPosition = Vector2.zero;
            qrImgRt.sizeDelta = new Vector2(272f, 272f);
            RawImage qrRaw = qrImgObj.AddComponent<RawImage>();
            qrRaw.color = Color.white;
            qrRaw.enabled = false;
            stand.qrImage = qrRaw;

            stand.urlLabel = CreateLabel(canvasObj.transform, "UrlLabel", "vrvideo.bls-isp.net/r/1", new Vector2(0f, -162f), new Vector2(406f, 34f), 20f);
            stand.urlLabel.alignment = TextAlignmentOptions.Center;
            stand.urlLabel.color = new Color(0.45f, 0.92f, 0.78f, 1f);
            stand.urlLabel.fontStyle = FontStyles.Bold;
            stand.urlLabel.enableWordWrapping = false;
            stand.urlLabel.overflowMode = TextOverflowModes.Ellipsis;

            GameObject divider = new GameObject("PinDivider");
            divider.transform.SetParent(canvasObj.transform, false);
            RectTransform divRt = divider.AddComponent<RectTransform>();
            divRt.anchoredPosition = new Vector2(0f, -194f);
            divRt.sizeDelta = new Vector2(340f, 2f);
            Image divImg = divider.AddComponent<Image>();
            divImg.color = new Color(0.22f, 0.78f, 0.98f, 0.32f);

            stand.pinLabel = CreateLabel(canvasObj.transform, "PinLabel", "Scan QR to Control", new Vector2(0f, -228f), new Vector2(406f, 40f), 24f);
            stand.pinLabel.alignment = TextAlignmentOptions.Center;
            stand.pinLabel.color = new Color(0.99f, 0.83f, 0.30f, 1f);
            stand.pinLabel.fontStyle = FontStyles.Bold;
            stand.pinLabel.enableWordWrapping = false;
            stand.pinLabel.overflowMode = TextOverflowModes.Ellipsis;

            SyncAllUdonProxies(root);
            return root;
        }

        // ---- v2.5.0 Club & Disco Lightshow Persistent Assets, 5 Prefab Builders & 1-Click Auto-Attach ----

        public struct ClubLightshowAssetBundle
        {
            public Material BeamMat;
            public Material LaserFanMat;
            public Material LedPixelBarMat;
            public Material DancefloorMat;
            public Material FixtureLensMat;
            public Mesh LaserFanMesh;
        }

        public static ClubLightshowAssetBundle EnsureClubLightshowAssets(string assetsDir)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? PackagePrefabAssetsDir : assetsDir;
            EnsureAssetFolder(dir);
            EnsureSharedPbrMaterials(dir);

            ClubLightshowAssetBundle bundle = new ClubLightshowAssetBundle();

            Color defaultColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
            Color defaultColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);

            bundle.BeamMat = EnsureClubShaderMaterial(dir, "VRV_Mat_ClubLightBeam.mat", "VRVideo/ClubLightBeam", defaultColorA, defaultColorB, 0.85f);
            if (bundle.BeamMat.HasProperty("_FresnelPower")) bundle.BeamMat.SetFloat("_FresnelPower", 2.15f);
            if (bundle.BeamMat.HasProperty("_AxialFalloff")) bundle.BeamMat.SetFloat("_AxialFalloff", 1.85f);
            if (bundle.BeamMat.HasProperty("_DustAmount")) bundle.BeamMat.SetFloat("_DustAmount", 0.35f);
            if (bundle.BeamMat.HasProperty("_CoreBoost")) bundle.BeamMat.SetFloat("_CoreBoost", 0.50f);
            EditorUtility.SetDirty(bundle.BeamMat);

            bundle.LaserFanMat = EnsureClubShaderMaterial(dir, "VRV_Mat_ClubLaserFan.mat", "VRVideo/ClubLaserFan", defaultColorA, defaultColorB, 0.80f);
            if (bundle.LaserFanMat.HasProperty("_BeamCount")) bundle.LaserFanMat.SetFloat("_BeamCount", 8f);
            if (bundle.LaserFanMat.HasProperty("_BeamSharpness")) bundle.LaserFanMat.SetFloat("_BeamSharpness", 24.0f);
            if (bundle.LaserFanMat.HasProperty("_RibbonOpacity")) bundle.LaserFanMat.SetFloat("_RibbonOpacity", 0.28f);
            if (bundle.LaserFanMat.HasProperty("_SparkleAmount")) bundle.LaserFanMat.SetFloat("_SparkleAmount", 0.55f);
            EditorUtility.SetDirty(bundle.LaserFanMat);

            bundle.LedPixelBarMat = EnsureClubShaderMaterial(dir, "VRV_Mat_ClubLedPixelBar.mat", "VRVideo/ClubLedPixelBar", defaultColorA, defaultColorB, 0.95f);
            if (bundle.LedPixelBarMat.HasProperty("_GlowBoost")) bundle.LedPixelBarMat.SetFloat("_GlowBoost", 1.65f);
            EditorUtility.SetDirty(bundle.LedPixelBarMat);

            bundle.DancefloorMat = EnsureClubShaderMaterial(dir, "VRV_Mat_ClubDancefloor.mat", "VRVideo/ClubDancefloor", defaultColorA, defaultColorB, 0.95f);
            if (bundle.DancefloorMat.HasProperty("_GlassGloss")) bundle.DancefloorMat.SetFloat("_GlassGloss", 0.50f);
            EditorUtility.SetDirty(bundle.DancefloorMat);

            bundle.FixtureLensMat = EnsurePbrMaterial(
                dir,
                "VRV_Mat_ClubFixtureLens",
                "#070a10",
                0.15f,
                0.92f,
                true,
                new Color(0.08f, 0.72f, 0.95f, 1.0f));

            bundle.LaserFanMesh = LoadOrCreateAssetInDir(dir, "VRV_Mesh_LaserFanSheet.asset", () =>
            {
                Mesh m = new Mesh();
                m.name = "VRV_Mesh_LaserFanSheet";
                PopulateLaserFanSheetMesh(m);
                return m;
            });
            PopulateLaserFanSheetMesh(bundle.LaserFanMesh);
            EditorUtility.SetDirty(bundle.LaserFanMesh);

            return bundle;
        }

        private static Material EnsureClubShaderMaterial(
            string assetsDir,
            string fileName,
            string shaderName,
            Color colorA,
            Color colorB,
            float defaultIntensity)
        {
            Shader shader = Shader.Find(shaderName) ?? Shader.Find("Unlit/Color");
            Material mat = LoadOrCreateAssetInDir(assetsDir, fileName, () => new Material(shader));
            if (shader != null && mat.shader != shader)
            {
                mat.shader = shader;
            }
            if (mat.HasProperty("_VRV_ClubIntensity")) mat.SetFloat("_VRV_ClubIntensity", defaultIntensity);
            if (mat.HasProperty("_VRV_ClubMode")) mat.SetFloat("_VRV_ClubMode", 0f);
            if (mat.HasProperty("_VRV_StrobeSafe")) mat.SetFloat("_VRV_StrobeSafe", 0f);
            if (mat.HasProperty("_VRV_PhaseOffset")) mat.SetFloat("_VRV_PhaseOffset", 0f);
            if (mat.HasProperty("_VRV_ColorA")) mat.SetColor("_VRV_ColorA", colorA);
            if (mat.HasProperty("_VRV_ColorB")) mat.SetColor("_VRV_ColorB", colorB);
            if (mat.HasProperty("_VRV_Speed")) mat.SetFloat("_VRV_Speed", 1.0f);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void PopulateLaserFanSheetMesh(Mesh mesh)
        {
            if (mesh == null) return;

            const int segX = 8;
            const int segY = 8;
            const int cols = segX + 1;
            const int rows = segY + 1;
            const int vertsPerSheet = cols * rows;
            const int trisPerSheet = segX * segY * 6;

            Vector3[] vertices = new Vector3[vertsPerSheet * 2];
            Vector3[] normals = new Vector3[vertsPerSheet * 2];
            Vector2[] uvs = new Vector2[vertsPerSheet * 2];
            int[] triangles = new int[trisPerSheet * 2];

            // Dual overlapping downward-sweeping liquid-sky fan sheets aligned symmetrically at X = 0
            // along the 1.40m 6-aperture emitter bar (X = -0.70..+0.70, v=0 -> -4.60..+4.60, v=1):
            // Sheet 0: Upper downward liquid-sky sweep pitched -21 deg down with +5 deg roll (zero ceiling rays!)
            // Sheet 1: Lower dancefloor sweep pitched -34 deg down with -5 deg roll across dancefloor & audience
            BuildFanSheetSlice(vertices, normals, uvs, triangles, 0, 0, segX, segY, 0.70f, 4.60f, 10.5f, -21.0f, 5.0f);
            BuildFanSheetSlice(vertices, normals, uvs, triangles, vertsPerSheet, trisPerSheet, segX, segY, 0.70f, 4.40f, 10.0f, -34.0f, -5.0f);

            mesh.Clear();
            mesh.name = "VRV_Mesh_LaserFanSheet";
            mesh.vertices = vertices;
            mesh.normals = normals;
            mesh.uv = uvs;
            mesh.triangles = triangles;
            mesh.RecalculateBounds();
        }

        private static void BuildFanSheetSlice(
            Vector3[] vertices,
            Vector3[] normals,
            Vector2[] uvs,
            int[] triangles,
            int vertOffset,
            int triOffset,
            int segX,
            int segY,
            float nearHalfW,
            float farHalfW,
            float lengthMeters,
            float pitchDownDeg,
            float rollDeg)
        {
            int cols = segX + 1;
            float pitchRad = pitchDownDeg * Mathf.Deg2Rad;
            float rollRad = rollDeg * Mathf.Deg2Rad;
            float farY = lengthMeters * Mathf.Sin(pitchRad);
            float farZ = -lengthMeters * Mathf.Cos(pitchRad);
            float cosRoll = Mathf.Cos(rollRad);
            float sinRoll = Mathf.Sin(rollRad);

            Vector3 axial = new Vector3(0f, farY, farZ).normalized;
            Vector3 lateralAxis = new Vector3(cosRoll, sinRoll * 0.5f, 0f).normalized;
            Vector3 sheetNormal = Vector3.Cross(lateralAxis, axial).normalized;
            if (sheetNormal.y < 0f)
            {
                sheetNormal = -sheetNormal;
            }

            for (int iy = 0; iy <= segY; iy++)
            {
                float v = iy / (float)segY;
                float halfW = Mathf.Lerp(nearHalfW, farHalfW, v);
                float baseY = farY * v;
                float z = farZ * v;

                for (int ix = 0; ix <= segX; ix++)
                {
                    float u = ix / (float)segX;
                    float localX = Mathf.Lerp(-halfW, halfW, u);
                    float x = localX * Mathf.Lerp(1f, cosRoll, v);
                    float y = baseY + localX * sinRoll * v;
                    int idx = vertOffset + iy * cols + ix;
                    vertices[idx] = new Vector3(x, y, z);
                    normals[idx] = sheetNormal;
                    uvs[idx] = new Vector2(u, v);
                }
            }

            int t = triOffset;
            for (int iy = 0; iy < segY; iy++)
            {
                for (int ix = 0; ix < segX; ix++)
                {
                    int i00 = vertOffset + iy * cols + ix;
                    int i10 = i00 + 1;
                    int i01 = i00 + cols;
                    int i11 = i01 + 1;

                    triangles[t++] = i00;
                    triangles[t++] = i01;
                    triangles[t++] = i11;

                    triangles[t++] = i00;
                    triangles[t++] = i11;
                    triangles[t++] = i10;
                }
            }
        }

        public static GameObject CreateMovingHeadBeamPrefabObject(
            string assetsDir,
            bool registerUndo = false,
            float initialPanDeg = 0f,
            float initialTiltDeg = -38f,
            float beamScaleZ = 0.65f)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_MovingHead_Beam");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Moving Head Beam");
            }

            // Pivot (0,0,0) at top truss C-clamp inner saddle; lens & beam face -Z, negative X tilt aims downward into club!
            GameObject baseObj = InstantiateModelWithSharedPbr(
                "VRV_Light_MovingHead_Base", root.transform, Vector3.zero, Vector3.zero, dir, false, null);
            baseObj.name = "MovingHead_Base";

            GameObject yokeObj = InstantiateModelWithSharedPbr(
                "VRV_Light_MovingHead_Yoke", root.transform, new Vector3(0f, -0.170f, 0f), new Vector3(0f, initialPanDeg, 0f), dir, false, null);
            yokeObj.name = "MovingHead_Yoke";

            Dictionary<string, Material> headOverrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            headOverrides["VRV_Mat_DarkGlass"] = lightAssets.FixtureLensMat;
            GameObject headObj = InstantiateModelWithSharedPbr(
                "VRV_Light_MovingHead_Head", yokeObj.transform, new Vector3(0f, -0.260f, 0f), new Vector3(initialTiltDeg, 0f, 0f), dir, false, headOverrides);
            headObj.name = "MovingHead_Head";

            Dictionary<string, Material> coneOverrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            coneOverrides["VRV_Mat_EmissiveCyan"] = lightAssets.BeamMat;
            GameObject coneObj = InstantiateModelWithSharedPbr(
                "VRV_Light_VolumetricCone", headObj.transform, new Vector3(0f, 0f, -0.172f), Vector3.zero, dir, false, coneOverrides);
            coneObj.name = "VolumetricCone";
            coneObj.transform.localScale = new Vector3(1.0f, 1.0f, Mathf.Clamp(beamScaleZ, 0.35f, 1.5f));
            Renderer[] coneRenderers = coneObj.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < coneRenderers.Length; i++)
            {
                coneRenderers[i].shadowCastingMode = ShadowCastingMode.Off;
                coneRenderers[i].receiveShadows = false;
            }

            return root;
        }

        public static GameObject CreateLaserArrayBarPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_LaserArray_Bar");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Laser Array Bar");
            }

            Dictionary<string, Material> housingOverrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            housingOverrides["VRV_Mat_DarkGlass"] = lightAssets.FixtureLensMat;
            GameObject housing = InstantiateModelWithSharedPbr(
                "VRV_Light_LaserArray_Bar", root.transform, Vector3.zero, Vector3.zero, dir, false, housingOverrides);
            housing.name = "LaserArray_Housing";

            GameObject fanObj = new GameObject("LaserFanSheet");
            fanObj.transform.SetParent(root.transform, false);
            fanObj.transform.localPosition = new Vector3(0f, -0.104f, -0.120f);
            fanObj.transform.localRotation = Quaternion.identity;
            fanObj.transform.localScale = Vector3.one;

            MeshFilter mf = fanObj.AddComponent<MeshFilter>();
            mf.sharedMesh = lightAssets.LaserFanMesh;
            MeshRenderer mr = fanObj.AddComponent<MeshRenderer>();
            mr.sharedMaterial = lightAssets.LaserFanMat;
            mr.shadowCastingMode = ShadowCastingMode.Off;
            mr.receiveShadows = false;

            return root;
        }

        public static GameObject CreateLedStrobeBarPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_LED_StrobeBar");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video LED Strobe Bar");
            }

            Dictionary<string, Material> strobeOverrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            strobeOverrides["VRV_Mat_EmissiveCyan"] = lightAssets.LedPixelBarMat;
            GameObject barObj = InstantiateModelWithSharedPbr(
                "VRV_Light_LedStrobeBar", root.transform, Vector3.zero, Vector3.zero, dir, false, strobeOverrides);
            barObj.name = "LedStrobeBar_Mesh";

            return root;
        }

        public static GameObject CreateDancefloorVisualizerPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_Dancefloor_Visualizer");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Dancefloor Visualizer");
            }

            Dictionary<string, Material> floorOverrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            floorOverrides["VRV_Mat_DarkGlass"] = lightAssets.DancefloorMat;
            GameObject tileObj = InstantiateModelWithSharedPbr(
                "VRV_Light_Dancefloor_Tile", root.transform, Vector3.zero, Vector3.zero, dir, false, floorOverrides);
            tileObj.name = "Dancefloor_Tile";

            // Clean walkable 4m x 4m deck collider flush to Y = 0.000..0.075m
            BoxCollider col = root.AddComponent<BoxCollider>();
            col.center = new Vector3(0f, 0.0375f, 0f);
            col.size = new Vector3(4.0f, 0.075f, 4.0f);

            return root;
        }

        public static GameObject CreateClubLightshowTrussRigPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_ClubLightshow_TrussRig");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Club Lightshow Truss Rig");
            }

            VRVideoClubLightshowDriver driver = root.AddUdonSharpComponent<VRVideoClubLightshowDriver>();

            GameObject truss = InstantiateModelWithSharedPbr(
                "VRV_Light_TrussBridge_6m", root.transform, Vector3.zero, Vector3.zero, dir, false, null);
            truss.name = "TrussBridge_6m";

            // 4 Phased Moving Heads clamped cleanly onto bottom front truss chord (Y = -0.360, Z = -0.156)
            float[] headXs = new float[] { -2.55f, -1.32f, 1.32f, 2.55f };
            float[] initPans = new float[] { 22f, 9f, -9f, -22f };
            float[] initTilts = new float[] { -44f, -52f, -52f, -44f };
            float[] beamScalesZ = new float[] { 0.62f, 0.54f, 0.54f, 0.62f };
            float[] phases = new float[] { 0.0f, 0.25f, 0.50f, 0.75f };

            List<Transform> yokes = new List<Transform>();
            List<Transform> heads = new List<Transform>();
            List<float> phaseList = new List<float>();
            List<Renderer> beams = new List<Renderer>();
            List<Renderer> lenses = new List<Renderer>();

            for (int i = 0; i < headXs.Length; i++)
            {
                GameObject mh = CreateMovingHeadBeamPrefabObject(dir, false, initPans[i], initTilts[i], beamScalesZ[i]);
                mh.name = "MovingHead_" + (i + 1);
                mh.transform.SetParent(root.transform, false);
                mh.transform.localPosition = new Vector3(headXs[i], -0.360f, -0.156f);
                mh.transform.localRotation = Quaternion.identity;

                Transform yokeTf = mh.transform.Find("MovingHead_Yoke");
                Transform headTf = yokeTf != null ? yokeTf.Find("MovingHead_Head") : null;
                Transform coneTf = headTf != null ? headTf.Find("VolumetricCone") : null;

                if (yokeTf != null) yokes.Add(yokeTf);
                if (headTf != null)
                {
                    heads.Add(headTf);
                    Renderer lensR = headTf.GetComponent<Renderer>();
                    if (lensR != null) lenses.Add(lensR);
                }
                if (coneTf != null)
                {
                    Renderer coneR = coneTf.GetComponent<Renderer>();
                    if (coneR != null) beams.Add(coneR);
                }
                phaseList.Add(phases[i]);
            }

            // 1 Center 6-Aperture Laser Array Bar clamped onto bottom front chord at X = 0.0
            GameObject laserObj = CreateLaserArrayBarPrefabObject(dir, false);
            laserObj.name = "LaserArray_Center";
            laserObj.transform.SetParent(root.transform, false);
            laserObj.transform.localPosition = new Vector3(0.0f, -0.360f, -0.156f);
            laserObj.transform.localRotation = Quaternion.identity;

            List<Renderer> lasers = new List<Renderer>();
            Transform fanTf = laserObj.transform.Find("LaserFanSheet");
            if (fanTf != null)
            {
                Renderer fanR = fanTf.GetComponent<Renderer>();
                if (fanR != null) lasers.Add(fanR);
            }
            Transform laserHousingTf = laserObj.transform.Find("LaserArray_Housing");
            if (laserHousingTf != null)
            {
                Renderer laserLensR = laserHousingTf.GetComponent<Renderer>();
                if (laserLensR != null) lenses.Add(laserLensR);
            }

            // 2 Flanking 16-Cell LED Strobe Bars mounted flush on truss front face (Z = -0.180, Y = -0.180)
            List<Renderer> ledBars = new List<Renderer>();
            float[] strobeXs = new float[] { -1.72f, 1.72f };
            string[] strobeNames = new string[] { "LedStrobeBar_Left", "LedStrobeBar_Right" };
            for (int i = 0; i < strobeXs.Length; i++)
            {
                GameObject strobeObj = CreateLedStrobeBarPrefabObject(dir, false);
                strobeObj.name = strobeNames[i];
                strobeObj.transform.SetParent(root.transform, false);
                strobeObj.transform.localPosition = new Vector3(strobeXs[i], -0.180f, -0.180f);
                strobeObj.transform.localRotation = Quaternion.identity;

                Renderer barR = strobeObj.GetComponentInChildren<Renderer>(true);
                if (barR != null) ledBars.Add(barR);
            }

            driver.movingHeadYokes = yokes.ToArray();
            driver.movingHeadHeads = heads.ToArray();
            driver.movingHeadPhases = phaseList.ToArray();
            driver.beamRenderers = beams.ToArray();
            driver.laserRenderers = lasers.ToArray();
            driver.ledBarRenderers = ledBars.ToArray();
            driver.dancefloorRenderers = new Renderer[0];
            driver.fixtureLensRenderers = lenses.ToArray();

            SyncAllUdonProxies(root);
            return root;
        }

        private void CreateClubLightshowTrussRigInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject rigObj = InstantiatePackagePrefabOrFallback(
                "VRVideo_ClubLightshow_TrussRig",
                () => CreateClubLightshowTrussRigPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(rigObj, "Create Club Lightshow Truss Rig");
            rigObj.transform.position = new Vector3(0f, 5.45f, 0f);

            VRVideoClubLightshowDriver driver = rigObj.GetComponent<VRVideoClubLightshowDriver>();
            if (driver != null && _targetCore != null)
            {
                AttachLightshowDriverToCore(driver, _targetCore);
            }
            SyncAllUdonProxies(rigObj);
            Selection.activeGameObject = rigObj;
            _lastStatus = "Created VRVideo_ClubLightshow_TrussRig in scene" +
                (_targetCore != null ? (" and auto-attached VRVideoClubLightshowDriver to " + _targetCore.gameObject.name + ".") : ".");
        }

        private void CreateMovingHeadBeamInScene()
        {
            SpawnAndAttachClubFixtureInScene(
                "VRVideo_MovingHead_Beam",
                () => CreateMovingHeadBeamPrefabObject(GeneratedAssetsDir, false),
                new Vector3(0f, 4.5f, 0f));
        }

        private void CreateLaserArrayBarInScene()
        {
            SpawnAndAttachClubFixtureInScene(
                "VRVideo_LaserArray_Bar",
                () => CreateLaserArrayBarPrefabObject(GeneratedAssetsDir, false),
                new Vector3(0f, 4.8f, 0f));
        }

        private void CreateLedStrobeBarInScene()
        {
            SpawnAndAttachClubFixtureInScene(
                "VRVideo_LED_StrobeBar",
                () => CreateLedStrobeBarPrefabObject(GeneratedAssetsDir, false),
                new Vector3(0f, 4.2f, 0f));
        }

        private void CreateDancefloorVisualizerInScene()
        {
            SpawnAndAttachClubFixtureInScene(
                "VRVideo_Dancefloor_Visualizer",
                () => CreateDancefloorVisualizerPrefabObject(GeneratedAssetsDir, false),
                Vector3.zero);
        }

        private void SpawnAndAttachClubFixtureInScene(string prefabName, Func<GameObject> fallbackFactory, Vector3 spawnPos)
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject fixture = InstantiatePackagePrefabOrFallback(prefabName, fallbackFactory);
            Undo.RegisterCreatedObjectUndo(fixture, "Create " + prefabName);
            fixture.transform.position = spawnPos;

            VRVideoClubLightshowDriver driver = EnsureSceneClubLightshowDriver(_targetCore);
            AttachLightshowFixtureToDriver(fixture, driver);
            if (_targetCore != null)
            {
                AttachLightshowDriverToCore(driver, _targetCore);
            }

            Selection.activeGameObject = fixture;
            _lastStatus = "Created " + prefabName + " and auto-attached to " + driver.gameObject.name +
                (_targetCore != null ? (" -> " + _targetCore.gameObject.name + ".") : ".");
        }

        private static GameObject InstantiatePackagePrefabOrFallback(string prefabName, Func<GameObject> fallbackFactory)
        {
            string path = PackagePrefabsDir + "/" + prefabName + ".prefab";
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab != null)
            {
                GameObject inst = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                if (inst != null)
                {
                    inst.name = prefabName;
                    return inst;
                }
            }
            return fallbackFactory();
        }

        public static VRVideoClubLightshowDriver EnsureSceneClubLightshowDriver(VRVideoPlayerCore core)
        {
            VRVideoClubLightshowDriver existing = FindObjectOfType<VRVideoClubLightshowDriver>();
            if (existing != null)
            {
                return existing;
            }

            GameObject driverObj = new GameObject("VRVideo_ClubLightshowDriver");
            Undo.RegisterCreatedObjectUndo(driverObj, "Create VRVideoClubLightshowDriver");
            if (core != null)
            {
                driverObj.transform.SetParent(core.transform, false);
            }
            VRVideoClubLightshowDriver driver = driverObj.AddUdonSharpComponent<VRVideoClubLightshowDriver>();
            if (core != null)
            {
                AttachLightshowDriverToCore(driver, core);
            }
            return driver;
        }

        public static void AttachLightshowDriverToCore(VRVideoClubLightshowDriver driver, VRVideoPlayerCore core)
        {
            if (driver == null || core == null) return;
            Undo.RecordObject(driver, "Attach Club Lightshow Driver");
            Undo.RecordObject(core, "Register Club Lightshow Driver on Core");

            driver.core = core;
            VRVideoVisualizerDriver vis = core.GetComponentInChildren<VRVideoVisualizerDriver>(true);
            if (vis == null)
            {
                vis = FindObjectOfType<VRVideoVisualizerDriver>();
            }
            driver.visualizerDriver = vis;

            List<UdonSharpBehaviour> eventListeners = new List<UdonSharpBehaviour>();
            if (core.creatorEventListeners != null)
            {
                for (int i = 0; i < core.creatorEventListeners.Length; i++)
                {
                    if (core.creatorEventListeners[i] != null && !eventListeners.Contains(core.creatorEventListeners[i]))
                    {
                        eventListeners.Add(core.creatorEventListeners[i]);
                    }
                }
            }
            if (!eventListeners.Contains(driver))
            {
                eventListeners.Add(driver);
            }
            core.creatorEventListeners = eventListeners.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(driver);
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(driver);
            EditorUtility.SetDirty(core);
        }

        public static void AttachLightshowFixtureToDriver(GameObject fixtureRoot, VRVideoClubLightshowDriver driver)
        {
            if (fixtureRoot == null || driver == null) return;
            Undo.RecordObject(driver, "Attach Lightshow Fixture to Driver");

            List<Transform> yokes = driver.movingHeadYokes != null ? new List<Transform>(driver.movingHeadYokes) : new List<Transform>();
            List<Transform> heads = driver.movingHeadHeads != null ? new List<Transform>(driver.movingHeadHeads) : new List<Transform>();
            List<float> phases = driver.movingHeadPhases != null ? new List<float>(driver.movingHeadPhases) : new List<float>();
            List<Renderer> beams = driver.beamRenderers != null ? new List<Renderer>(driver.beamRenderers) : new List<Renderer>();
            List<Renderer> lasers = driver.laserRenderers != null ? new List<Renderer>(driver.laserRenderers) : new List<Renderer>();
            List<Renderer> ledBars = driver.ledBarRenderers != null ? new List<Renderer>(driver.ledBarRenderers) : new List<Renderer>();
            List<Renderer> dancefloors = driver.dancefloorRenderers != null ? new List<Renderer>(driver.dancefloorRenderers) : new List<Renderer>();
            List<Renderer> lenses = driver.fixtureLensRenderers != null ? new List<Renderer>(driver.fixtureLensRenderers) : new List<Renderer>();

            Transform[] allTransforms = fixtureRoot.GetComponentsInChildren<Transform>(true);
            for (int i = 0; i < allTransforms.Length; i++)
            {
                Transform tf = allTransforms[i];
                if (tf == null) continue;
                if (tf.name == "MovingHead_Yoke" && !yokes.Contains(tf))
                {
                    Transform headTf = tf.Find("MovingHead_Head");
                    yokes.Add(tf);
                    if (headTf != null && !heads.Contains(headTf))
                    {
                        heads.Add(headTf);
                    }
                    phases.Add((yokes.Count - 1) * 0.25f);
                }
            }

            Renderer[] allRenderers = fixtureRoot.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < allRenderers.Length; i++)
            {
                Renderer r = allRenderers[i];
                if (r == null) continue;
                Material[] mats = r.sharedMaterials;
                if (mats == null) continue;

                bool isBeam = false;
                bool isLaser = false;
                bool isLedBar = false;
                bool isDancefloor = false;
                bool isLens = false;

                for (int m = 0; m < mats.Length; m++)
                {
                    Material mat = mats[m];
                    if (mat == null) continue;
                    string sh = mat.shader != null ? mat.shader.name : "";
                    if (sh == "VRVideo/ClubLightBeam") isBeam = true;
                    else if (sh == "VRVideo/ClubLaserFan") isLaser = true;
                    else if (sh == "VRVideo/ClubLedPixelBar") isLedBar = true;
                    else if (sh == "VRVideo/ClubDancefloor") isDancefloor = true;
                    else if (mat.name == "VRV_Mat_ClubFixtureLens") isLens = true;
                }

                if (isBeam && !beams.Contains(r)) beams.Add(r);
                if (isLaser && !lasers.Contains(r)) lasers.Add(r);
                if (isLedBar && !ledBars.Contains(r)) ledBars.Add(r);
                if (isDancefloor && !dancefloors.Contains(r)) dancefloors.Add(r);
                if (isLens && !lenses.Contains(r)) lenses.Add(r);
            }

            driver.movingHeadYokes = yokes.ToArray();
            driver.movingHeadHeads = heads.ToArray();
            driver.movingHeadPhases = phases.ToArray();
            driver.beamRenderers = beams.ToArray();
            driver.laserRenderers = lasers.ToArray();
            driver.ledBarRenderers = ledBars.ToArray();
            driver.dancefloorRenderers = dancefloors.ToArray();
            driver.fixtureLensRenderers = lenses.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(driver);
            EditorUtility.SetDirty(driver);
        }

        // ---- v2.6.0 / v2.22.0 Live Room Branding Engine v2 Materials, Meshes, Prefab Builders & 1-Click Auto-Attach ----

        public struct VenueBrandingAssetBundle
        {
            public Material BrandingSurfaceMat;
            public Material BrandingCutoutMat;
            public Material BrandingGoboMat;
            public Material BrandingPhotoWallMat;
            public Material BrandingHolo3DMat;
            public Material BrandingParticleMat;
            public Material BrandingLedTickerMat;
            public Material BrandingClothMat;
            public Material BrandTintSurfaceMat;
            public Material MirrorReflectionMat;
            public Mesh LogoBadgeDiskMesh;
            public Mesh ClothFlagMesh;
            public Mesh TickerRingMesh;
            public Texture2D DefaultLogoTex;
        }

        private static Material EnsureBrandingShaderMaterial(
            string assetsDir,
            string fileName,
            string shaderName,
            Texture2D fallbackTex,
            Vector4 defaultAtlasSt,
            Color defaultColorA,
            Color defaultColorB,
            Color defaultSurface)
        {
            Shader sh = Shader.Find(shaderName) ?? Shader.Find("Unlit/Texture");
            Material mat = LoadOrCreateAssetInDir(assetsDir, fileName, () => new Material(sh));
            if (sh != null && mat.shader != sh)
            {
                mat.shader = sh;
            }
            if (fallbackTex != null && mat.HasProperty("_MainTex") && mat.GetTexture("_MainTex") == null)
            {
                mat.SetTexture("_MainTex", fallbackTex);
            }
            if (mat.HasProperty("_VRV_HasAtlasTex")) mat.SetFloat("_VRV_HasAtlasTex", 0.0f);
            if (mat.HasProperty("_VRV_AtlasST")) mat.SetVector("_VRV_AtlasST", defaultAtlasSt);
            if (mat.HasProperty("_VRV_ColorA")) mat.SetColor("_VRV_ColorA", defaultColorA);
            if (mat.HasProperty("_VRV_ColorB")) mat.SetColor("_VRV_ColorB", defaultColorB);
            if (mat.HasProperty("_VRV_SurfaceColor")) mat.SetColor("_VRV_SurfaceColor", defaultSurface);
            if (mat.HasProperty("_VRV_NeonIntensity")) mat.SetFloat("_VRV_NeonIntensity", 1.0f);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        public static VenueBrandingAssetBundle EnsureVenueBrandingAssets(string assetsDir)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? PackagePrefabAssetsDir : assetsDir;
            EnsureAssetFolder(dir);
            EnsureSharedPbrMaterials(dir);

            VenueBrandingAssetBundle bundle = new VenueBrandingAssetBundle();

            Texture2D logoTex = AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/VRVideo_LogoEmblem.png");
            if (logoTex == null && dir != PackagePrefabAssetsDir)
            {
                logoTex = AssetDatabase.LoadAssetAtPath<Texture2D>(PackagePrefabAssetsDir + "/VRVideo_LogoEmblem.png");
            }
            bundle.DefaultLogoTex = logoTex;

            Color colA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
            Color colB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
            Color colSurf = new Color(0.05f, 0.06f, 0.11f, 1.0f);
            Vector4 logoSt = new Vector4(0.5f, 0.5f, 0.0f, 0.5f);
            Vector4 posterSt = new Vector4(0.5f, 0.5f, 0.5f, 0.5f);
            Vector4 bannerSt = new Vector4(1.0f, 0.5f, 0.0f, 0.0f);

            Material brandMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingSurface.mat", "VRVideo/BrandingSurface", logoTex, new Vector4(1f, 1f, 0f, 0f), colA, colB, colSurf);
            if (brandMat.HasProperty("_BaseColor")) brandMat.SetColor("_BaseColor", new Color(0.04f, 0.05f, 0.09f, 1.0f));
            if (brandMat.HasProperty("_VRV_BorderWidth")) brandMat.SetFloat("_VRV_BorderWidth", 0.018f);
            if (brandMat.HasProperty("_VRV_FrameGlow")) brandMat.SetFloat("_VRV_FrameGlow", 1.15f);
            EditorUtility.SetDirty(brandMat);
            bundle.BrandingSurfaceMat = brandMat;

            // 8 Shared Branding Engine v2 Materials (v2.22.0)
            bundle.BrandingCutoutMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingCutout.mat", "VRVideo/BrandingCutout", logoTex, logoSt, colA, colB, colSurf);
            if (bundle.BrandingCutoutMat.HasProperty("_VRV_EdgeGlow")) bundle.BrandingCutoutMat.SetFloat("_VRV_EdgeGlow", 0.45f);
            EditorUtility.SetDirty(bundle.BrandingCutoutMat);

            bundle.BrandingGoboMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingGobo.mat", "VRVideo/BrandingGobo", logoTex, logoSt, colA, colB, colSurf);
            if (bundle.BrandingGoboMat.HasProperty("_VRV_GoboEnabled")) bundle.BrandingGoboMat.SetFloat("_VRV_GoboEnabled", 1.0f);
            if (bundle.BrandingGoboMat.HasProperty("_VRV_GoboRotate")) bundle.BrandingGoboMat.SetFloat("_VRV_GoboRotate", 1.0f);
            if (bundle.BrandingGoboMat.HasProperty("_VRV_Intensity")) bundle.BrandingGoboMat.SetFloat("_VRV_Intensity", 1.0f);
            EditorUtility.SetDirty(bundle.BrandingGoboMat);

            bundle.BrandingPhotoWallMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingPhotoWall.mat", "VRVideo/BrandingPhotoWall", logoTex, logoSt, colA, colB, colSurf);
            if (bundle.BrandingPhotoWallMat.HasProperty("_VRV_TileCount")) bundle.BrandingPhotoWallMat.SetFloat("_VRV_TileCount", 3.0f);
            if (bundle.BrandingPhotoWallMat.HasProperty("_VRV_SurfaceAspect")) bundle.BrandingPhotoWallMat.SetFloat("_VRV_SurfaceAspect", 1.54f);
            if (bundle.BrandingPhotoWallMat.HasProperty("_VRV_LogoScale")) bundle.BrandingPhotoWallMat.SetFloat("_VRV_LogoScale", 0.68f);
            EditorUtility.SetDirty(bundle.BrandingPhotoWallMat);

            bundle.BrandingHolo3DMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingHolo3D.mat", "VRVideo/BrandingHolo3D", logoTex, logoSt, colA, colB, colSurf);
            if (bundle.BrandingHolo3DMat.HasProperty("_VRV_ParallaxDepth")) bundle.BrandingHolo3DMat.SetFloat("_VRV_ParallaxDepth", 0.085f);
            if (bundle.BrandingHolo3DMat.HasProperty("_VRV_NeonIntensity")) bundle.BrandingHolo3DMat.SetFloat("_VRV_NeonIntensity", 1.25f);
            EditorUtility.SetDirty(bundle.BrandingHolo3DMat);

            bundle.BrandingParticleMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingParticle.mat", "VRVideo/BrandingParticle", logoTex, logoSt, colA, colB, colSurf);
            if (bundle.BrandingParticleMat.HasProperty("_VRV_DropKind")) bundle.BrandingParticleMat.SetFloat("_VRV_DropKind", 0.0f);
            if (bundle.BrandingParticleMat.HasProperty("_VRV_NeonIntensity")) bundle.BrandingParticleMat.SetFloat("_VRV_NeonIntensity", 1.35f);
            EditorUtility.SetDirty(bundle.BrandingParticleMat);

            bundle.BrandingLedTickerMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingLedTicker.mat", "VRVideo/BrandingLedTicker", logoTex, bannerSt, colA, colB, new Color(0.02f, 0.025f, 0.04f, 1.0f));
            if (bundle.BrandingLedTickerMat.HasProperty("_VRV_ScrollSpeed")) bundle.BrandingLedTickerMat.SetFloat("_VRV_ScrollSpeed", 0.14f);
            if (bundle.BrandingLedTickerMat.HasProperty("_VRV_RepeatX")) bundle.BrandingLedTickerMat.SetFloat("_VRV_RepeatX", 3.0f);
            if (bundle.BrandingLedTickerMat.HasProperty("_VRV_NeonIntensity")) bundle.BrandingLedTickerMat.SetFloat("_VRV_NeonIntensity", 1.25f);
            EditorUtility.SetDirty(bundle.BrandingLedTickerMat);

            bundle.BrandingClothMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandingCloth.mat", "VRVideo/BrandingCloth", logoTex, posterSt, colA, colB, new Color(0.08f, 0.05f, 0.12f, 1.0f));
            if (bundle.BrandingClothMat.HasProperty("_VRV_WindSpeed")) bundle.BrandingClothMat.SetFloat("_VRV_WindSpeed", 1.8f);
            if (bundle.BrandingClothMat.HasProperty("_VRV_WindStrength")) bundle.BrandingClothMat.SetFloat("_VRV_WindStrength", 0.036f);
            if (bundle.BrandingClothMat.HasProperty("_VRV_PinEdge")) bundle.BrandingClothMat.SetFloat("_VRV_PinEdge", 2.0f);
            EditorUtility.SetDirty(bundle.BrandingClothMat);

            bundle.BrandTintSurfaceMat = EnsureBrandingShaderMaterial(
                dir, "VRV_Mat_BrandTintSurface.mat", "VRVideo/BrandTintSurface", null, new Vector4(1f, 1f, 0f, 0f), colA, colB, new Color(0.10f, 0.12f, 0.18f, 1.0f));
            if (bundle.BrandTintSurfaceMat.HasProperty("_VRV_TintStrength")) bundle.BrandTintSurfaceMat.SetFloat("_VRV_TintStrength", 1.0f);
            if (bundle.BrandTintSurfaceMat.HasProperty("_VRV_AccentEmission")) bundle.BrandTintSurfaceMat.SetFloat("_VRV_AccentEmission", 0.35f);
            if (bundle.BrandTintSurfaceMat.HasProperty("_VRV_Specular")) bundle.BrandTintSurfaceMat.SetFloat("_VRV_Specular", 0.25f);
            EditorUtility.SetDirty(bundle.BrandTintSurfaceMat);

            Shader mirrorShader = Shader.Find("FX/MirrorReflection") ?? Shader.Find("Standard");
            Material mirrorMat = LoadOrCreateAssetInDir(dir, "VRV_Mat_MirrorReflection.mat", () => new Material(mirrorShader));
            if (mirrorShader != null && mirrorMat.shader != mirrorShader)
            {
                mirrorMat.shader = mirrorShader;
            }
            EditorUtility.SetDirty(mirrorMat);
            bundle.MirrorReflectionMat = mirrorMat;

            bundle.LogoBadgeDiskMesh = LoadOrCreateAssetInDir(dir, "VRV_Mesh_LogoBadgeDisk.asset", () =>
            {
                Mesh m = new Mesh();
                m.name = "VRV_Mesh_LogoBadgeDisk";
                PopulateLogoBadgeDiskMesh(m, 0.288f, 24);
                return m;
            });
            PopulateLogoBadgeDiskMesh(bundle.LogoBadgeDiskMesh, 0.288f, 24);
            EditorUtility.SetDirty(bundle.LogoBadgeDiskMesh);

            bundle.ClothFlagMesh = LoadOrCreateAssetInDir(dir, "VRV_Mesh_BrandingClothPlane.asset", () =>
            {
                Mesh m = new Mesh();
                m.name = "VRV_Mesh_BrandingClothPlane";
                PopulateBrandingClothMesh(m, 12, 16);
                return m;
            });
            PopulateBrandingClothMesh(bundle.ClothFlagMesh, 12, 16);
            EditorUtility.SetDirty(bundle.ClothFlagMesh);

            bundle.TickerRingMesh = LoadOrCreateAssetInDir(dir, "VRV_Mesh_LedTickerRing.asset", () =>
            {
                Mesh m = new Mesh();
                m.name = "VRV_Mesh_LedTickerRing";
                PopulateLedTickerRingMesh(m, 2.50f, 0.48f, 32);
                return m;
            });
            PopulateLedTickerRingMesh(bundle.TickerRingMesh, 2.50f, 0.48f, 32);
            EditorUtility.SetDirty(bundle.TickerRingMesh);

            return bundle;
        }

        private static void PopulateBrandingClothMesh(Mesh mesh, int segX, int segY)
        {
            if (mesh == null) return;
            int cols = Mathf.Max(2, segX) + 1;
            int rows = Mathf.Max(2, segY) + 1;
            Vector3[] verts = new Vector3[cols * rows];
            Vector3[] norms = new Vector3[cols * rows];
            Vector2[] uvs = new Vector2[cols * rows];
            int[] tris = new int[segX * segY * 6];

            for (int iy = 0; iy < rows; iy++)
            {
                float v = iy / (float)segY;
                float y = v - 0.5f;
                for (int ix = 0; ix < cols; ix++)
                {
                    float u = ix / (float)segX;
                    float x = u - 0.5f;
                    int idx = iy * cols + ix;
                    verts[idx] = new Vector3(x, y, 0.0f);
                    norms[idx] = new Vector3(0.0f, 0.0f, -1.0f);
                    uvs[idx] = new Vector2(u, v);
                }
            }

            int t = 0;
            for (int iy = 0; iy < segY; iy++)
            {
                for (int ix = 0; ix < segX; ix++)
                {
                    int i00 = iy * cols + ix;
                    int i10 = i00 + 1;
                    int i01 = i00 + cols;
                    int i11 = i01 + 1;
                    tris[t++] = i00;
                    tris[t++] = i01;
                    tris[t++] = i11;
                    tris[t++] = i00;
                    tris[t++] = i11;
                    tris[t++] = i10;
                }
            }

            mesh.Clear();
            mesh.name = "VRV_Mesh_BrandingClothPlane";
            mesh.vertices = verts;
            mesh.normals = norms;
            mesh.uv = uvs;
            mesh.triangles = tris;
            mesh.RecalculateBounds();
        }

        private static void PopulateLedTickerRingMesh(Mesh mesh, float radius, float height, int segments)
        {
            if (mesh == null) return;
            int segs = Mathf.Max(12, segments);
            int ringVerts = (segs + 1) * 2;
            Vector3[] verts = new Vector3[ringVerts * 2];
            Vector3[] norms = new Vector3[ringVerts * 2];
            Vector2[] uvs = new Vector2[ringVerts * 2];
            int[] tris = new int[segs * 6 * 2];
            float halfH = height * 0.5f;
            float innerRadius = Mathf.Max(0.25f, radius - 0.04f);

            for (int i = 0; i <= segs; i++)
            {
                float frac = i / (float)segs;
                float ang = frac * Mathf.PI * 2.0f;
                float s = Mathf.Sin(ang);
                float c = Mathf.Cos(ang);
                Vector3 outN = new Vector3(s, 0.0f, c);

                int oBot = i * 2;
                int oTop = oBot + 1;
                verts[oBot] = new Vector3(s * radius, -halfH, c * radius);
                verts[oTop] = new Vector3(s * radius, halfH, c * radius);
                norms[oBot] = outN;
                norms[oTop] = outN;
                uvs[oBot] = new Vector2(1.0f - frac, 0.0f);
                uvs[oTop] = new Vector2(1.0f - frac, 1.0f);

                int iBot = ringVerts + i * 2;
                int iTop = iBot + 1;
                verts[iBot] = new Vector3(s * innerRadius, -halfH, c * innerRadius);
                verts[iTop] = new Vector3(s * innerRadius, halfH, c * innerRadius);
                norms[iBot] = -outN;
                norms[iTop] = -outN;
                uvs[iBot] = new Vector2(frac, 0.0f);
                uvs[iTop] = new Vector2(frac, 1.0f);
            }

            int t = 0;
            for (int i = 0; i < segs; i++)
            {
                int o00 = i * 2;
                int o01 = o00 + 1;
                int o10 = o00 + 2;
                int o11 = o00 + 3;
                tris[t++] = o00;
                tris[t++] = o10;
                tris[t++] = o11;
                tris[t++] = o00;
                tris[t++] = o11;
                tris[t++] = o01;

                int i00 = ringVerts + i * 2;
                int i01 = i00 + 1;
                int i10 = i00 + 2;
                int i11 = i00 + 3;
                tris[t++] = i00;
                tris[t++] = i11;
                tris[t++] = i10;
                tris[t++] = i00;
                tris[t++] = i01;
                tris[t++] = i11;
            }

            mesh.Clear();
            mesh.name = "VRV_Mesh_LedTickerRing";
            mesh.vertices = verts;
            mesh.normals = norms;
            mesh.uv = uvs;
            mesh.triangles = tris;
            mesh.RecalculateBounds();
        }

        private static Renderer CreateBrandingSurfaceQuad(
            Transform parent,
            string name,
            Vector3 localPos,
            Quaternion localRot,
            Vector2 size,
            Material mat)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = localRot;
            go.transform.localScale = new Vector3(size.x, size.y, 1.0f);
            Collider col = go.GetComponent<Collider>();
            if (col != null) DestroyImmediate(col);
            MeshRenderer mr = go.GetComponent<MeshRenderer>();
            if (mr != null)
            {
                if (mat != null) mr.sharedMaterial = mat;
                mr.shadowCastingMode = ShadowCastingMode.Off;
                mr.receiveShadows = false;
            }
            return mr;
        }

        private static GameObject AddBrandingCylinder(
            Transform parent,
            string name,
            Vector3 localPos,
            Vector3 localScale,
            Material mat,
            bool keepCollider)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.identity;
            go.transform.localScale = localScale;
            MeshRenderer mr = go.GetComponent<MeshRenderer>();
            if (mr != null && mat != null)
            {
                mr.sharedMaterial = mat;
            }
            if (!keepCollider)
            {
                Collider col = go.GetComponent<Collider>();
                if (col != null) DestroyImmediate(col);
            }
            return go;
        }

        private static void PopulateLogoBadgeDiskMesh(Mesh mesh, float radius, int segments)
        {
            if (mesh == null) return;
            int segs = Mathf.Max(8, segments);
            Vector3[] vertices = new Vector3[segs + 1];
            Vector3[] normals = new Vector3[segs + 1];
            Vector2[] uvs = new Vector2[segs + 1];
            int[] triangles = new int[segs * 3];

            vertices[0] = Vector3.zero;
            normals[0] = new Vector3(0f, 0f, -1f);
            uvs[0] = new Vector2(0.5f, 0.5f);

            for (int i = 0; i < segs; i++)
            {
                float angle = (i / (float)segs) * Mathf.PI * 2f;
                float x = Mathf.Cos(angle) * radius;
                float y = Mathf.Sin(angle) * radius;
                vertices[i + 1] = new Vector3(x, y, 0f);
                normals[i + 1] = new Vector3(0f, 0f, -1f);
                uvs[i + 1] = new Vector2(0.5f + x / (2f * radius), 0.5f + y / (2f * radius));
            }

            // Clockwise winding when viewed from -Z facing +Z
            for (int i = 0; i < segs; i++)
            {
                int curr = 1 + i;
                int next = 1 + ((i + 1) % segs);
                triangles[i * 3] = 0;
                triangles[i * 3 + 1] = next;
                triangles[i * 3 + 2] = curr;
            }

            mesh.Clear();
            mesh.name = "VRV_Mesh_LogoBadgeDisk";
            mesh.vertices = vertices;
            mesh.normals = normals;
            mesh.uv = uvs;
            mesh.triangles = triangles;
            mesh.RecalculateBounds();
        }

        private static Renderer AddBrandingEmissiveTrim(
            Transform parent,
            string name,
            Vector3 localPos,
            Vector3 localSize,
            Material mat)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.identity;
            go.transform.localScale = localSize;
            Collider col = go.GetComponent<Collider>();
            if (col != null) DestroyImmediate(col);
            MeshRenderer mr = go.GetComponent<MeshRenderer>();
            if (mr != null)
            {
                mr.sharedMaterial = mat;
                mr.shadowCastingMode = ShadowCastingMode.Off;
                mr.receiveShadows = false;
            }
            return mr;
        }

        private static Text CreateBrandingLegacyText(
            Transform parent,
            string name,
            string initialText,
            Vector2 anchoredPos,
            Vector2 size,
            Color color,
            int fontSize,
            int minFitSize,
            FontStyle style)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            RectTransform rt = obj.AddComponent<RectTransform>();
            rt.anchoredPosition = anchoredPos;
            rt.sizeDelta = size;

            Text txt = obj.AddComponent<Text>();
            txt.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            txt.text = initialText;
            txt.fontSize = fontSize;
            txt.fontStyle = style;
            txt.color = color;
            txt.alignment = TextAnchor.MiddleCenter;
            txt.horizontalOverflow = HorizontalWrapMode.Wrap;
            txt.verticalOverflow = VerticalWrapMode.Truncate;
            txt.resizeTextForBestFit = true;
            txt.resizeTextMinSize = minFitSize;
            txt.resizeTextMaxSize = fontSize;
            return txt;
        }

        private static void CreateBrandingConsoleButton(
            Transform parent,
            string name,
            string label,
            Vector2 anchoredPos,
            Vector2 size,
            Color bgColor,
            VRVideoVenueThemeDriver driver,
            string eventName)
        {
            GameObject btnObj = new GameObject(name);
            btnObj.transform.SetParent(parent, false);
            RectTransform brt = btnObj.AddComponent<RectTransform>();
            brt.anchoredPosition = anchoredPos;
            brt.sizeDelta = size;

            Image img = btnObj.AddComponent<Image>();
            img.color = bgColor;

            Button btn = btnObj.AddComponent<Button>();
            btn.targetGraphic = img;
            if (driver != null && !string.IsNullOrEmpty(eventName))
            {
                UnityEventTools.AddStringPersistentListener(
                    btn.onClick,
                    new UnityAction<string>(UdonSharpEditorUtility.GetBackingUdonBehaviour(driver).SendCustomEvent),
                    eventName);
            }

            TextMeshProUGUI tmp = CreateLabel(btnObj.transform, "Label", label, Vector2.zero, size - new Vector2(10f, 4f), 20f);
            tmp.alignment = TextAlignmentOptions.Center;
            tmp.fontStyle = FontStyles.Bold;
            tmp.enableWordWrapping = false;
            tmp.overflowMode = TextOverflowModes.Ellipsis;
        }

        public static GameObject CreateEventBrandWallSignPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brandAssets = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_WallSign");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Event Brand Wall Sign");
            }

            Dictionary<string, Material> overrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            overrides["VRV_Mat_DarkGlass"] = brandAssets.BrandingSurfaceMat;
            overrides["VRV_Mat_EmissiveCyan"] = pbrMats["VRV_Mat_AnodizedDark"];
            overrides["VRV_Mat_EmissiveMagenta"] = pbrMats["VRV_Mat_AnodizedDark"];

            GameObject modelObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_WallSign", root.transform, Vector3.zero, Vector3.zero, dir, true, overrides);
            modelObj.name = "WallSign_PosterMesh";

            AddBrandingEmissiveTrim(root.transform, "NeonColorA_Top", new Vector3(0f, 0.884f, -0.079f), new Vector3(1.440f, 0.017f, 0.017f), pbrMats["VRV_Mat_EmissiveCyan"]);
            AddBrandingEmissiveTrim(root.transform, "NeonColorA_Bot", new Vector3(0f, -0.858f, -0.077f), new Vector3(1.360f, 0.010f, 0.013f), pbrMats["VRV_Mat_EmissiveCyan"]);
            AddBrandingEmissiveTrim(root.transform, "NeonColorB_Top", new Vector3(0f, 0.858f, -0.077f), new Vector3(1.360f, 0.010f, 0.013f), pbrMats["VRV_Mat_EmissiveMagenta"]);
            AddBrandingEmissiveTrim(root.transform, "NeonColorB_Bot", new Vector3(0f, -0.884f, -0.079f), new Vector3(1.440f, 0.017f, 0.017f), pbrMats["VRV_Mat_EmissiveMagenta"]);

            // Crisp WorldSpace Event Title + Ticker UI strip seated in the lower nameplate channel [0, -0.715, -0.090]
            GameObject canvasObj = new GameObject("WallSignLabelCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0f, -0.715f, -0.090f);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(1320f, 162f);

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.045f, 0.065f, 0.110f, 0.96f);

            GameObject divider = new GameObject("NameplateAccentBar");
            divider.transform.SetParent(canvasObj.transform, false);
            RectTransform divRt = divider.AddComponent<RectTransform>();
            divRt.anchoredPosition = new Vector2(0f, 4f);
            divRt.sizeDelta = new Vector2(1240f, 3f);
            Image divImg = divider.AddComponent<Image>();
            divImg.color = new Color(0.18f, 0.84f, 1.0f, 0.72f);

            CreateBrandingLegacyText(
                canvasObj.transform,
                "EventTitleText",
                "VR-Video v2.22.0 Live Showcase",
                new Vector2(0f, 38f),
                new Vector2(1260f, 60f),
                Color.white,
                40,
                22,
                FontStyle.Bold);

            CreateBrandingLegacyText(
                canvasObj.transform,
                "EventTickerText",
                "Scan Web Remote QR to upload Logo, Poster, Banner & Colors!",
                new Vector2(0f, -38f),
                new Vector2(1260f, 52f),
                new Color(0.46f, 0.94f, 0.86f, 1f),
                28,
                16,
                FontStyle.Normal);

            return root;
        }

        public static GameObject CreateEventBrandStageBannerPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brandAssets = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_StageBanner");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Event Brand Stage Banner");
            }

            Dictionary<string, Material> overrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            overrides["VRV_Mat_DarkGlass"] = brandAssets.BrandingSurfaceMat;
            overrides["VRV_Mat_AcousticGrille"] = pbrMats["VRV_Mat_DarkGlass"];
            overrides["VRV_Mat_EmissiveCyan"] = pbrMats["VRV_Mat_AnodizedDark"];
            overrides["VRV_Mat_EmissiveMagenta"] = pbrMats["VRV_Mat_AnodizedDark"];

            GameObject modelObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_StageBanner", root.transform, Vector3.zero, Vector3.zero, dir, true, overrides);
            modelObj.name = "StageBanner_BannerMesh";

            // Dedicated circular planar-UV Side Logo Badges (so logoRenderers[] never fights bannerRenderers[] MPB!)
            float[] sideXs = new float[] { -1.440f, 1.440f };
            string[] sideNames = new string[] { "LogoBadge_Left", "LogoBadge_Right" };
            for (int i = 0; i < sideXs.Length; i++)
            {
                GameObject badgeObj = new GameObject(sideNames[i]);
                badgeObj.transform.SetParent(root.transform, false);
                badgeObj.transform.localPosition = new Vector3(sideXs[i], -0.840f, -0.1145f);
                badgeObj.transform.localRotation = Quaternion.identity;

                MeshFilter mf = badgeObj.AddComponent<MeshFilter>();
                mf.sharedMesh = brandAssets.LogoBadgeDiskMesh;
                MeshRenderer mr = badgeObj.AddComponent<MeshRenderer>();
                mr.sharedMaterial = brandAssets.BrandingSurfaceMat;
                mr.shadowCastingMode = ShadowCastingMode.Off;
                mr.receiveShadows = false;
            }

            AddBrandingEmissiveTrim(root.transform, "NeonColorA_UpperOuter", new Vector3(0f, -0.172f, -0.0925f), new Vector3(2.880f, 0.019f, 0.017f), pbrMats["VRV_Mat_EmissiveCyan"]);
            AddBrandingEmissiveTrim(root.transform, "NeonColorA_UpperInner", new Vector3(0f, -0.120f, -0.0865f), new Vector3(2.600f, 0.010f, 0.011f), pbrMats["VRV_Mat_EmissiveCyan"]);
            AddBrandingEmissiveTrim(root.transform, "NeonColorB_LowerOuter", new Vector3(0f, -1.494f, -0.0865f), new Vector3(2.880f, 0.019f, 0.017f), pbrMats["VRV_Mat_EmissiveMagenta"]);
            AddBrandingEmissiveTrim(root.transform, "NeonColorB_LowerInner", new Vector3(0f, -1.536f, -0.0785f), new Vector3(2.600f, 0.010f, 0.011f), pbrMats["VRV_Mat_EmissiveMagenta"]);

            return root;
        }

        public static GameObject CreateVenueThemeControllerPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brandAssets = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_VenueTheme_Controller");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Venue Theme Controller");
            }

            VRVideoVenueThemeDriver driver = root.AddUdonSharpComponent<VRVideoVenueThemeDriver>();

            Dictionary<string, Material> overrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            overrides["VRV_Mat_DarkGlass"] = brandAssets.BrandingSurfaceMat;
            overrides["VRV_Mat_EmissiveCyan"] = pbrMats["VRV_Mat_AnodizedDark"];
            overrides["VRV_Mat_EmissiveMagenta"] = pbrMats["VRV_Mat_AnodizedDark"];

            GameObject consoleObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_VenueConsole", root.transform, Vector3.zero, Vector3.zero, dir, false, overrides);
            consoleObj.name = "VenueConsole_Body";
            Renderer fasciaRenderer = consoleObj.GetComponent<Renderer>();
            // Lower pedestal collider strictly below sloped VenueThemeConsoleCanvas (Y < 0.90) so UI laser clicks are never blocked!
            AddTargetedBoxCollider(root.transform, "VenueConsole_PedestalCol", new Vector3(0.0f, 0.45f, 0.0f), new Vector3(0.76f, 0.90f, 0.46f));

            List<Renderer> colorARenderers = new List<Renderer>();
            List<Renderer> colorBRenderers = new List<Renderer>();
            colorARenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorA_FasciaTop", new Vector3(0f, 0.876f, -0.1785f), new Vector3(0.560f, 0.010f, 0.011f), pbrMats["VRV_Mat_EmissiveCyan"]));
            colorARenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorA_SideL", new Vector3(-0.298f, 0.545f, -0.1725f), new Vector3(0.010f, 0.760f, 0.011f), pbrMats["VRV_Mat_EmissiveCyan"]));
            colorARenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorA_SideR", new Vector3(0.298f, 0.545f, -0.1725f), new Vector3(0.010f, 0.760f, 0.011f), pbrMats["VRV_Mat_EmissiveCyan"]));
            colorARenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorA_Plinth", new Vector3(0f, 0.036f, -0.2825f), new Vector3(0.720f, 0.011f, 0.013f), pbrMats["VRV_Mat_EmissiveCyan"]));

            colorBRenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorB_FasciaBot", new Vector3(0f, 0.604f, -0.1785f), new Vector3(0.560f, 0.010f, 0.011f), pbrMats["VRV_Mat_EmissiveMagenta"]));
            colorBRenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorB_InnerL", new Vector3(-0.282f, 0.345f, -0.1665f), new Vector3(0.008f, 0.380f, 0.009f), pbrMats["VRV_Mat_EmissiveMagenta"]));
            colorBRenderers.Add(AddBrandingEmissiveTrim(root.transform, "NeonColorB_InnerR", new Vector3(0.282f, 0.345f, -0.1665f), new Vector3(0.008f, 0.380f, 0.009f), pbrMats["VRV_Mat_EmissiveMagenta"]));

            // 22-deg UI Mount: localPosition=[0.0, 1.0895, -0.0388], localRotation=[22.0, 0.0, 0.0], clear aperture [0.74, 0.33]
            GameObject canvasObj = new GameObject("VenueThemeConsoleCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0f, 1.0895f, -0.0388f);
            canvasObj.transform.localRotation = Quaternion.Euler(22f, 0f, 0f);
            canvasObj.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(736f, 326f);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.045f, 0.065f, 0.115f, 0.98f);

            GameObject topStrip = new GameObject("TopAccentStrip");
            topStrip.transform.SetParent(canvasObj.transform, false);
            RectTransform topRt = topStrip.AddComponent<RectTransform>();
            topRt.anchorMin = new Vector2(0f, 1f);
            topRt.anchorMax = new Vector2(1f, 1f);
            topRt.offsetMin = new Vector2(0f, -6f);
            topRt.offsetMax = Vector2.zero;
            Image topImg = topStrip.AddComponent<Image>();
            topImg.color = new Color(0.18f, 0.84f, 1.0f, 1f);

            TextMeshProUGUI hdr = CreateLabel(canvasObj.transform, "HeaderLabel", "EVENT BRANDING & VENUE THEME STUDIO", new Vector2(0f, 142f), new Vector2(704f, 26f), 17f);
            hdr.alignment = TextAlignmentOptions.Center;
            hdr.color = new Color(0.32f, 0.88f, 1.0f, 1f);
            hdr.fontStyle = FontStyles.Bold;
            hdr.enableWordWrapping = false;

            Text statusTxt = CreateBrandingLegacyText(
                canvasObj.transform,
                "VenueStatusText",
                "Venue: Default | Single",
                new Vector2(0f, 114f),
                new Vector2(704f, 26f),
                new Color(0.99f, 0.83f, 0.34f, 1f),
                20,
                14,
                FontStyle.Bold);

            Text titleTxt = CreateBrandingLegacyText(
                canvasObj.transform,
                "EventTitleText",
                "VR-Video v2.22.0 Live Showcase",
                new Vector2(0f, 82f),
                new Vector2(704f, 32f),
                Color.white,
                24,
                14,
                FontStyle.Bold);

            Text tickerTxt = CreateBrandingLegacyText(
                canvasObj.transform,
                "EventTickerText",
                "Scan Web Remote QR to upload Logo, Poster, Banner, Colors & Venue Mode live in 60s!",
                new Vector2(0f, 52f),
                new Vector2(704f, 24f),
                new Color(0.46f, 0.94f, 0.86f, 1f),
                17,
                12,
                FontStyle.Normal);

            // Interactive local demo buttons: Row 1 (Club, Bar, Cinema, Karaoke), Row 2 (Panel, Expo, Reset)
            string[] row1Labels = new string[] { "Club", "Bar", "Cinema", "Karaoke" };
            string[] row1Events = new string[] { "SetLocalDemoVenueClub", "SetLocalDemoVenueBar", "SetLocalDemoVenueCinema", "SetLocalDemoVenueKaraoke" };
            Color[] row1Colors = new Color[]
            {
                new Color(0.08f, 0.44f, 0.62f, 1f),
                new Color(0.54f, 0.34f, 0.08f, 1f),
                new Color(0.54f, 0.12f, 0.22f, 1f),
                new Color(0.38f, 0.16f, 0.54f, 1f)
            };
            for (int i = 0; i < row1Labels.Length; i++)
            {
                float x = -255f + i * 170f;
                CreateBrandingConsoleButton(canvasObj.transform, "VenueBtn_" + row1Labels[i], row1Labels[i], new Vector2(x, -4f), new Vector2(156f, 54f), row1Colors[i], driver, row1Events[i]);
            }

            string[] row2Labels = new string[] { "Panel", "Expo", "Reset" };
            string[] row2Events = new string[] { "SetLocalDemoVenuePanel", "SetLocalDemoVenueExpo", "ResetLocalDemoTheme" };
            Color[] row2Colors = new Color[]
            {
                new Color(0.14f, 0.36f, 0.56f, 1f),
                new Color(0.08f, 0.48f, 0.36f, 1f),
                new Color(0.26f, 0.28f, 0.36f, 1f)
            };
            for (int i = 0; i < row2Labels.Length; i++)
            {
                float x = -205f + i * 205f;
                CreateBrandingConsoleButton(canvasObj.transform, "VenueBtn_" + row2Labels[i], row2Labels[i], new Vector2(x, -72f), new Vector2(188f, 54f), row2Colors[i], driver, row2Events[i]);
            }

            TextMeshProUGUI footer = CreateLabel(canvasObj.transform, "FooterNote", "Local Demo Preview (zero network)  |  Live Web Remote overrides all venues", new Vector2(0f, -130f), new Vector2(704f, 24f), 14f);
            footer.alignment = TextAlignmentOptions.Center;
            footer.color = new Color(0.70f, 0.80f, 0.92f, 1f);
            footer.enableWordWrapping = false;

            driver.defaultLogoTexture = brandAssets.DefaultLogoTex;
            driver.logoRenderers = fasciaRenderer != null ? new Renderer[] { fasciaRenderer } : new Renderer[0];
            driver.posterRenderers = new Renderer[0];
            driver.bannerRenderers = new Renderer[0];
            driver.neonColorARenderers = colorARenderers.ToArray();
            driver.neonColorBRenderers = colorBRenderers.ToArray();
            driver.eventTitleTexts = new Text[] { titleTxt };
            driver.eventTickerTexts = new Text[] { tickerTxt };
            driver.statusSummaryText = statusTxt;
            driver.syncLightshowColors = true;
            driver.syncLightshowPreset = true;

            SyncAllUdonProxies(root);
            return root;
        }

        private void CreateVenueThemeControllerInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject ctrlObj = InstantiatePackagePrefabOrFallback(
                "VRVideo_VenueTheme_Controller",
                () => CreateVenueThemeControllerPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(ctrlObj, "Create Venue Theme Controller");
            ctrlObj.transform.position = new Vector3(-2.0f, 0f, -1.6f);

            VRVideoVenueThemeDriver driver = ctrlObj.GetComponent<VRVideoVenueThemeDriver>();
            if (driver != null && _targetCore != null)
            {
                AttachVenueThemeDriverToCore(driver, _targetCore);
            }
            SyncAllUdonProxies(ctrlObj);
            Selection.activeGameObject = ctrlObj;
            _lastStatus = "Created VRVideo_VenueTheme_Controller in scene" +
                (_targetCore != null ? (" and auto-attached VRVideoVenueThemeDriver to " + _targetCore.gameObject.name + ".") : ".");
        }

        private void CreateEventBrandWallSignInScene()
        {
            SpawnAndAttachBrandingAssetInScene(
                "VRVideo_EventBrand_WallSign",
                () => CreateEventBrandWallSignPrefabObject(GeneratedAssetsDir, false),
                new Vector3(0f, 2.2f, 0f));
        }

        private void CreateEventBrandStageBannerInScene()
        {
            SpawnAndAttachBrandingAssetInScene(
                "VRVideo_EventBrand_StageBanner",
                () => CreateEventBrandStageBannerPrefabObject(GeneratedAssetsDir, false),
                new Vector3(0f, 4.8f, 0f));
        }

        private void SpawnAndAttachBrandingAssetInScene(string prefabName, Func<GameObject> fallbackFactory, Vector3 spawnPos)
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject brandObj = InstantiatePackagePrefabOrFallback(prefabName, fallbackFactory);
            Undo.RegisterCreatedObjectUndo(brandObj, "Create " + prefabName);
            brandObj.transform.position = spawnPos;

            VRVideoVenueThemeDriver driver = EnsureSceneVenueThemeDriver(_targetCore);
            AttachBrandingObjectToDriver(brandObj, driver);
            if (_targetCore != null)
            {
                AttachVenueThemeDriverToCore(driver, _targetCore);
            }

            Selection.activeGameObject = brandObj;
            _lastStatus = "Created " + prefabName + " and auto-attached to " + driver.gameObject.name +
                (_targetCore != null ? (" -> " + _targetCore.gameObject.name + ".") : ".");
        }

        public static VRVideoVenueThemeDriver EnsureSceneVenueThemeDriver(VRVideoPlayerCore core)
        {
            VRVideoVenueThemeDriver existing = FindObjectOfType<VRVideoVenueThemeDriver>();
            if (existing != null)
            {
                return existing;
            }

            GameObject driverObj = new GameObject("VRVideo_VenueThemeDriver");
            Undo.RegisterCreatedObjectUndo(driverObj, "Create VRVideoVenueThemeDriver");
            if (core != null)
            {
                driverObj.transform.SetParent(core.transform, false);
            }
            VRVideoVenueThemeDriver driver = driverObj.AddUdonSharpComponent<VRVideoVenueThemeDriver>();
            if (core != null)
            {
                AttachVenueThemeDriverToCore(driver, core);
            }
            return driver;
        }

        public static void AttachVenueThemeDriverToCore(VRVideoVenueThemeDriver driver, VRVideoPlayerCore core)
        {
            if (driver == null || core == null) return;
            Undo.RecordObject(driver, "Attach Venue Theme Driver");
            Undo.RecordObject(core, "Register Venue Theme Driver on Core");

            driver.core = core;
            driver.remoteClient = core.remoteClient != null ? core.remoteClient : FindObjectOfType<VRVideoRemoteClient>();
            driver.screenManager = core.GetComponentInChildren<VRVideoScreenManager>(true);
            if (driver.screenManager == null) driver.screenManager = FindObjectOfType<VRVideoScreenManager>();
            driver.ambilightDriver = core.GetComponentInChildren<VRVideoAmbilightDriver>(true);
            if (driver.ambilightDriver == null) driver.ambilightDriver = FindObjectOfType<VRVideoAmbilightDriver>();
            driver.lightshowDriver = core.GetComponentInChildren<VRVideoClubLightshowDriver>(true);
            if (driver.lightshowDriver == null) driver.lightshowDriver = FindObjectOfType<VRVideoClubLightshowDriver>();

            List<UdonSharpBehaviour> eventListeners = new List<UdonSharpBehaviour>();
            if (core.creatorEventListeners != null)
            {
                for (int i = 0; i < core.creatorEventListeners.Length; i++)
                {
                    if (core.creatorEventListeners[i] != null && !eventListeners.Contains(core.creatorEventListeners[i]))
                    {
                        eventListeners.Add(core.creatorEventListeners[i]);
                    }
                }
            }
            if (!eventListeners.Contains(driver))
            {
                eventListeners.Add(driver);
            }
            core.creatorEventListeners = eventListeners.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(driver);
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(driver);
            EditorUtility.SetDirty(core);
        }

        public static void AttachBrandingObjectToDriver(GameObject brandRoot, VRVideoVenueThemeDriver driver)
        {
            if (brandRoot == null || driver == null) return;
            Undo.RecordObject(driver, "Attach Branding Asset to Venue Theme Driver");

            List<Renderer> logos = driver.logoRenderers != null ? new List<Renderer>(driver.logoRenderers) : new List<Renderer>();
            List<Renderer> posters = driver.posterRenderers != null ? new List<Renderer>(driver.posterRenderers) : new List<Renderer>();
            List<Renderer> banners = driver.bannerRenderers != null ? new List<Renderer>(driver.bannerRenderers) : new List<Renderer>();
            List<Renderer> neonA = driver.neonColorARenderers != null ? new List<Renderer>(driver.neonColorARenderers) : new List<Renderer>();
            List<Renderer> neonB = driver.neonColorBRenderers != null ? new List<Renderer>(driver.neonColorBRenderers) : new List<Renderer>();
            List<Renderer> cutouts = driver.cutoutLogoRenderers != null ? new List<Renderer>(driver.cutoutLogoRenderers) : new List<Renderer>();
            List<Renderer> holos = driver.holoLogoRenderers != null ? new List<Renderer>(driver.holoLogoRenderers) : new List<Renderer>();
            List<Transform> holoPivots = driver.holoLogoTransforms != null ? new List<Transform>(driver.holoLogoTransforms) : new List<Transform>();
            List<Renderer> photoWalls = driver.photoWallRenderers != null ? new List<Renderer>(driver.photoWallRenderers) : new List<Renderer>();
            List<Renderer> ledTickers = driver.ledTickerRenderers != null ? new List<Renderer>(driver.ledTickerRenderers) : new List<Renderer>();
            List<Renderer> clothFlags = driver.clothFlagRenderers != null ? new List<Renderer>(driver.clothFlagRenderers) : new List<Renderer>();
            List<Renderer> gobos = driver.goboRenderers != null ? new List<Renderer>(driver.goboRenderers) : new List<Renderer>();
            List<Transform> goboPivots = driver.goboTransforms != null ? new List<Transform>(driver.goboTransforms) : new List<Transform>();
            List<Renderer> worldSkins = driver.worldSkinRenderers != null ? new List<Renderer>(driver.worldSkinRenderers) : new List<Renderer>();
            List<Renderer> merchLogos = driver.merchLogoRenderers != null ? new List<Renderer>(driver.merchLogoRenderers) : new List<Renderer>();
            List<Renderer> merchAccents = driver.merchAccentRenderers != null ? new List<Renderer>(driver.merchAccentRenderers) : new List<Renderer>();
            List<ParticleSystem> brandDrops = driver.brandDropParticles != null ? new List<ParticleSystem>(driver.brandDropParticles) : new List<ParticleSystem>();
            List<Renderer> brandDropRends = driver.brandDropRenderers != null ? new List<Renderer>(driver.brandDropRenderers) : new List<Renderer>();
            List<Light> roomLights = driver.roomLights != null ? new List<Light>(driver.roomLights) : new List<Light>();
            List<Text> titles = driver.eventTitleTexts != null ? new List<Text>(driver.eventTitleTexts) : new List<Text>();
            List<Text> tickers = driver.eventTickerTexts != null ? new List<Text>(driver.eventTickerTexts) : new List<Text>();

            Renderer[] renderers = brandRoot.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;
                string n = r.gameObject.name;
                string sh = (r.sharedMaterial != null && r.sharedMaterial.shader != null) ? r.sharedMaterial.shader.name : "";
                bool hasBrandTintSlot = (sh == "VRVideo/BrandTintSurface");
                if (!hasBrandTintSlot)
                {
                    Material[] mats = r.sharedMaterials;
                    if (mats != null)
                    {
                        for (int m = 0; m < mats.Length; m++)
                        {
                            if (mats[m] != null && mats[m].shader != null && mats[m].shader.name == "VRVideo/BrandTintSurface")
                            {
                                hasBrandTintSlot = true;
                                break;
                            }
                        }
                    }
                }

                if (n.StartsWith("MerchLogo", StringComparison.OrdinalIgnoreCase))
                {
                    if (!merchLogos.Contains(r)) merchLogos.Add(r);
                }
                else if (n.StartsWith("MerchAccent", StringComparison.OrdinalIgnoreCase))
                {
                    if (!merchAccents.Contains(r)) merchAccents.Add(r);
                }
                else if (sh == "VRVideo/BrandingParticle" || n.StartsWith("BrandDropEmitter", StringComparison.OrdinalIgnoreCase))
                {
                    if (!brandDropRends.Contains(r)) brandDropRends.Add(r);
                }
                else if (sh == "VRVideo/BrandingCutout" || n.StartsWith("CutoutLogo", StringComparison.OrdinalIgnoreCase))
                {
                    if (!cutouts.Contains(r)) cutouts.Add(r);
                }
                else if (sh == "VRVideo/BrandingHolo3D" || n.StartsWith("HoloLogo", StringComparison.OrdinalIgnoreCase))
                {
                    if (!holos.Contains(r)) holos.Add(r);
                }
                else if (sh == "VRVideo/BrandingPhotoWall" || n.StartsWith("PhotoWall", StringComparison.OrdinalIgnoreCase))
                {
                    if (!photoWalls.Contains(r)) photoWalls.Add(r);
                }
                else if (sh == "VRVideo/BrandingLedTicker" || n.StartsWith("LedTicker", StringComparison.OrdinalIgnoreCase))
                {
                    if (!ledTickers.Contains(r)) ledTickers.Add(r);
                }
                else if (sh == "VRVideo/BrandingCloth" || n.StartsWith("ClothFlag", StringComparison.OrdinalIgnoreCase) || n.StartsWith("ClothCurtain", StringComparison.OrdinalIgnoreCase))
                {
                    if (!clothFlags.Contains(r)) clothFlags.Add(r);
                }
                else if (sh == "VRVideo/BrandingGobo" || n.StartsWith("LogoGobo", StringComparison.OrdinalIgnoreCase))
                {
                    if (!gobos.Contains(r)) gobos.Add(r);
                }
                else if (hasBrandTintSlot || n.StartsWith("WorldSkin", StringComparison.OrdinalIgnoreCase))
                {
                    if (!worldSkins.Contains(r)) worldSkins.Add(r);
                }
                else if (n.StartsWith("NeonColorA", StringComparison.OrdinalIgnoreCase))
                {
                    if (!neonA.Contains(r)) neonA.Add(r);
                }
                else if (n.StartsWith("NeonColorB", StringComparison.OrdinalIgnoreCase))
                {
                    if (!neonB.Contains(r)) neonB.Add(r);
                }
                else if (n.IndexOf("BannerMesh", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    if (!banners.Contains(r)) banners.Add(r);
                }
                else if (n.IndexOf("PosterMesh", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    if (!posters.Contains(r)) posters.Add(r);
                }
                else if (n.IndexOf("LogoBadge", StringComparison.OrdinalIgnoreCase) >= 0 ||
                         n.IndexOf("VenueConsole", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    if (!logos.Contains(r)) logos.Add(r);
                }
            }

            Transform[] transforms = brandRoot.GetComponentsInChildren<Transform>(true);
            for (int i = 0; i < transforms.Length; i++)
            {
                Transform tf = transforms[i];
                if (tf == null) continue;
                string n = tf.name;
                if (n.StartsWith("HoloSpinPivot", StringComparison.OrdinalIgnoreCase))
                {
                    if (!holoPivots.Contains(tf)) holoPivots.Add(tf);
                }
                else if (n.StartsWith("GoboSpinPivot", StringComparison.OrdinalIgnoreCase))
                {
                    if (!goboPivots.Contains(tf)) goboPivots.Add(tf);
                }
                else if (string.Equals(n, "WelcomeToast_HUD", StringComparison.OrdinalIgnoreCase))
                {
                    driver.welcomeToastRoot = tf.gameObject;
                    CanvasGroup cg = tf.GetComponent<CanvasGroup>();
                    if (cg != null) driver.welcomeToastCanvasGroup = cg;
                }
                else if (n.StartsWith("Layer_0", StringComparison.OrdinalIgnoreCase) && n.Length >= 8)
                {
                    int idx = (n[7] - '1');
                    if (idx >= 0 && idx < VRVideoRules.MAX_CUSTOM_SCENE_LAYERS)
                    {
                        if (driver.customLayerRoots == null || driver.customLayerRoots.Length < VRVideoRules.MAX_CUSTOM_SCENE_LAYERS)
                        {
                            driver.customLayerRoots = new GameObject[VRVideoRules.MAX_CUSTOM_SCENE_LAYERS];
                        }
                        if (driver.customLayerNames == null || driver.customLayerNames.Length < VRVideoRules.MAX_CUSTOM_SCENE_LAYERS)
                        {
                            driver.customLayerNames = new string[VRVideoRules.MAX_CUSTOM_SCENE_LAYERS];
                        }
                        if (driver.customLayerDefaults == null || driver.customLayerDefaults.Length < VRVideoRules.MAX_CUSTOM_SCENE_LAYERS)
                        {
                            driver.customLayerDefaults = new bool[VRVideoRules.MAX_CUSTOM_SCENE_LAYERS];
                        }
                        driver.customLayerRoots[idx] = tf.gameObject;
                        driver.customLayerNames[idx] = n.Length > 9 ? n.Substring(9).Replace('_', ' ') : n;
                        driver.customLayerDefaults[idx] = tf.gameObject.activeSelf;
                    }
                }
            }

            ParticleSystem[] particles = brandRoot.GetComponentsInChildren<ParticleSystem>(true);
            for (int i = 0; i < particles.Length; i++)
            {
                ParticleSystem ps = particles[i];
                if (ps == null) continue;
                if (ps.gameObject.name.StartsWith("BrandDropEmitter", StringComparison.OrdinalIgnoreCase))
                {
                    if (!brandDrops.Contains(ps)) brandDrops.Add(ps);
                    ParticleSystemRenderer psr = ps.GetComponent<ParticleSystemRenderer>();
                    if (psr != null && !brandDropRends.Contains(psr)) brandDropRends.Add(psr);
                }
            }

            VRVideoCinemaLightingHook cinemaHook = brandRoot.GetComponentInChildren<VRVideoCinemaLightingHook>(true);
            if (cinemaHook != null && driver.cinemaLightingHook == null)
            {
                driver.cinemaLightingHook = cinemaHook;
            }

            // Never hijack lights already managed by a VRVideoCinemaLightingHook into driver.roomLights[],
            // otherwise ApplyAtmosphereLightingAndFog() would fight cinema auto-dimming during playback!
            HashSet<Light> hookManagedLights = new HashSet<Light>();
            if (cinemaHook != null && cinemaHook.houseLights != null)
            {
                for (int i = 0; i < cinemaHook.houseLights.Length; i++)
                {
                    if (cinemaHook.houseLights[i] != null) hookManagedLights.Add(cinemaHook.houseLights[i]);
                }
            }

            Light[] lights = brandRoot.GetComponentsInChildren<Light>(true);
            for (int i = 0; i < lights.Length; i++)
            {
                Light lt = lights[i];
                if (lt != null &&
                    !hookManagedLights.Contains(lt) &&
                    lt.gameObject.name.StartsWith("RoomLight_", StringComparison.OrdinalIgnoreCase))
                {
                    if (!roomLights.Contains(lt)) roomLights.Add(lt);
                }
            }

            VRVideoStaffWristbandTracker wristTracker = brandRoot.GetComponentInChildren<VRVideoStaffWristbandTracker>(true);
            if (wristTracker != null)
            {
                driver.staffWristbandTracker = wristTracker;
            }

            Text[] texts = brandRoot.GetComponentsInChildren<Text>(true);
            for (int i = 0; i < texts.Length; i++)
            {
                Text t = texts[i];
                if (t == null) continue;
                if (string.Equals(t.gameObject.name, "EventTitleText", StringComparison.OrdinalIgnoreCase))
                {
                    if (!titles.Contains(t)) titles.Add(t);
                }
                else if (string.Equals(t.gameObject.name, "EventTickerText", StringComparison.OrdinalIgnoreCase))
                {
                    if (!tickers.Contains(t)) tickers.Add(t);
                }
            }

            driver.logoRenderers = logos.ToArray();
            driver.posterRenderers = posters.ToArray();
            driver.bannerRenderers = banners.ToArray();
            driver.neonColorARenderers = neonA.ToArray();
            driver.neonColorBRenderers = neonB.ToArray();
            driver.cutoutLogoRenderers = cutouts.ToArray();
            driver.holoLogoRenderers = holos.ToArray();
            driver.holoLogoTransforms = holoPivots.ToArray();
            driver.photoWallRenderers = photoWalls.ToArray();
            driver.ledTickerRenderers = ledTickers.ToArray();
            driver.clothFlagRenderers = clothFlags.ToArray();
            driver.goboRenderers = gobos.ToArray();
            driver.goboTransforms = goboPivots.ToArray();
            driver.worldSkinRenderers = worldSkins.ToArray();
            driver.merchLogoRenderers = merchLogos.ToArray();
            driver.merchAccentRenderers = merchAccents.ToArray();
            driver.brandDropParticles = brandDrops.ToArray();
            driver.brandDropRenderers = brandDropRends.ToArray();
            driver.roomLights = roomLights.ToArray();
            driver.eventTitleTexts = titles.ToArray();
            driver.eventTickerTexts = tickers.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(driver);
            EditorUtility.SetDirty(driver);
        }

        public static void RegisterCreatorEventListener(VRVideoPlayerCore core, UdonSharpBehaviour listener)
        {
            if (core == null || listener == null) return;
            Undo.RecordObject(core, "Register Creator Event Listener");
            List<UdonSharpBehaviour> list = new List<UdonSharpBehaviour>();
            if (core.creatorEventListeners != null)
            {
                for (int i = 0; i < core.creatorEventListeners.Length; i++)
                {
                    if (core.creatorEventListeners[i] != null && !list.Contains(core.creatorEventListeners[i]))
                    {
                        list.Add(core.creatorEventListeners[i]);
                    }
                }
            }
            if (!list.Contains(listener))
            {
                list.Add(listener);
            }
            core.creatorEventListeners = list.ToArray();
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(core);
        }

        public static int AutoAttachAllSceneBrandingAndVenueProps(VRVideoPlayerCore core)
        {
            if (core == null) core = FindObjectOfType<VRVideoPlayerCore>(true);
            VRVideoVenueThemeDriver driver = EnsureSceneVenueThemeDriver(core);
            if (core != null)
            {
                AttachVenueThemeDriverToCore(driver, core);
            }

            int attachedCount = 0;
            GameObject[] roots = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects();
            for (int i = 0; i < roots.Length; i++)
            {
                GameObject root = roots[i];
                if (root == null) continue;
                string rn = root.name;
                if (rn.StartsWith("VRVideo_EventBrand_", StringComparison.OrdinalIgnoreCase) ||
                    rn.StartsWith("VRVideo_Venue_", StringComparison.OrdinalIgnoreCase) ||
                    rn.StartsWith("VRVideo_Addon_", StringComparison.OrdinalIgnoreCase) ||
                    rn.StartsWith("VRVideo_Lightshow_", StringComparison.OrdinalIgnoreCase) ||
                    rn.StartsWith("VRVideo_VenueTheme_", StringComparison.OrdinalIgnoreCase) ||
                    rn.StartsWith("VRVideo_Mod_", StringComparison.OrdinalIgnoreCase))
                {
                    AttachBrandingObjectToDriver(root, driver);
                    attachedCount++;
                }
            }

            VRVideoStaffWristbandTracker wrist = FindObjectOfType<VRVideoStaffWristbandTracker>(true);
            if (wrist != null && driver != null)
            {
                Undo.RecordObject(driver, "Link Staff Wristband to Theme Driver");
                driver.staffWristbandTracker = wrist;
                UdonSharpEditorUtility.CopyProxyToUdon(driver);
                EditorUtility.SetDirty(driver);
            }

            VRVideoCinemaLightingHook[] cinemaHooks = FindObjectsOfType<VRVideoCinemaLightingHook>(true);
            for (int i = 0; i < cinemaHooks.Length; i++)
            {
                VRVideoCinemaLightingHook hook = cinemaHooks[i];
                if (hook == null) continue;
                Undo.RecordObject(hook, "Wire Cinema Lighting Hook");
                hook.core = core;
                UdonSharpEditorUtility.CopyProxyToUdon(hook);
                EditorUtility.SetDirty(hook);
                if (core != null) RegisterCreatorEventListener(core, hook);
                if (driver != null)
                {
                    driver.cinemaLightingHook = hook;
                }
                attachedCount++;
            }

            VRVideoAudioZoneTrigger[] audioZones = FindObjectsOfType<VRVideoAudioZoneTrigger>(true);
            VRVideoAudioLinkBridge bridge = core != null ? core.audioLinkBridge : FindObjectOfType<VRVideoAudioLinkBridge>(true);
            for (int i = 0; i < audioZones.Length; i++)
            {
                VRVideoAudioZoneTrigger zone = audioZones[i];
                if (zone == null) continue;
                Undo.RecordObject(zone, "Wire Audio Zone Trigger");
                zone.audioBridge = bridge;
                UdonSharpEditorUtility.CopyProxyToUdon(zone);
                EditorUtility.SetDirty(zone);
                attachedCount++;
            }

            VRVideoNowPlayingBoard[] boards = FindObjectsOfType<VRVideoNowPlayingBoard>(true);
            for (int i = 0; i < boards.Length; i++)
            {
                VRVideoNowPlayingBoard board = boards[i];
                if (board == null) continue;
                Undo.RecordObject(board, "Wire Now Playing Board");
                board.core = core;
                board.themeDriver = driver;
                UdonSharpEditorUtility.CopyProxyToUdon(board);
                EditorUtility.SetDirty(board);
                if (core != null) RegisterCreatorEventListener(core, board);
                attachedCount++;
            }

            VRVideoClubLightshowDriver lightDriver = FindObjectOfType<VRVideoClubLightshowDriver>(true);
            if (lightDriver != null)
            {
                for (int i = 0; i < roots.Length; i++)
                {
                    if (roots[i] != null && roots[i].name.StartsWith("VRVideo_Lightshow_", StringComparison.OrdinalIgnoreCase))
                    {
                        AttachLightshowFixtureToDriver(roots[i], lightDriver);
                    }
                }
            }

            if (driver != null)
            {
                UdonSharpEditorUtility.CopyProxyToUdon(driver);
                EditorUtility.SetDirty(driver);
            }
            return attachedCount;
        }

        private void AutoAttachAllSceneBrandingAndVenuePropsButtonClicked()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            int count = AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
            _lastStatus = "Auto-attached " + count + " scene branding, spatial, cinema, audio-zone, and Now Playing props" +
                (_targetCore != null ? (" to " + _targetCore.gameObject.name + ".") : ".");
        }

        private void CreateCompleteBrandingShowcaseKitInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            VRVideoVenueThemeDriver driver = EnsureSceneVenueThemeDriver(_targetCore);
            if (_targetCore != null) AttachVenueThemeDriverToCore(driver, _targetCore);

            var placements = new (string Name, Func<GameObject> Factory, Vector3 Pos, Vector3 Euler)[]
            {
                ("VRVideo_EventBrand_WelcomeArch", () => CreateEventBrandWelcomeArchPrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 0.0f, -6.5f), Vector3.zero),
                ("VRVideo_EventBrand_PhotoWall", () => CreateEventBrandPhotoWallPrefabObject(GeneratedAssetsDir, false), new Vector3(-5.8f, 0.0f, -1.5f), new Vector3(0f, 35f, 0f)),
                ("VRVideo_EventBrand_SelfieFrame", () => CreateEventBrandSelfieFramePrefabObject(GeneratedAssetsDir, false), new Vector3(-3.6f, 0.0f, -4.4f), new Vector3(0f, 20f, 0f)),
                ("VRVideo_EventBrand_Holo3DCenterpiece", () => CreateEventBrandHolo3DCenterpiecePrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 0.0f, -2.2f), Vector3.zero),
                ("VRVideo_EventBrand_FloatingLogo", () => CreateEventBrandFloatingLogoPrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 4.4f, 1.8f), Vector3.zero),
                ("VRVideo_EventBrand_LogoGobo", () => CreateEventBrandLogoGoboPrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 0.0f, -2.2f), Vector3.zero),
                ("VRVideo_EventBrand_ConfettiDrop", () => CreateEventBrandConfettiDropPrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 5.2f, -2.0f), Vector3.zero),
                ("VRVideo_EventBrand_LedTickerRing", () => CreateEventBrandLedTickerRingPrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 4.8f, -2.2f), Vector3.zero),
                ("VRVideo_EventBrand_FestivalFlag", () => CreateEventBrandFestivalFlagPrefabObject(GeneratedAssetsDir, false), new Vector3(4.2f, 0.0f, -5.2f), Vector3.zero),
                ("VRVideo_EventBrand_StandingInfoTotem", () => CreateEventBrandStandingInfoTotemPrefabObject(GeneratedAssetsDir, false), new Vector3(3.4f, 0.0f, -3.4f), new Vector3(0f, -25f, 0f)),
                ("VRVideo_EventBrand_MerchGlowstick", () => CreateEventBrandMerchGlowstickPrefabObject(GeneratedAssetsDir, false), new Vector3(2.2f, 1.08f, -2.0f), Vector3.zero),
                ("VRVideo_Venue_CocktailTable_QR", () => CreateVenueCocktailTableQrPrefabObject(GeneratedAssetsDir, false), new Vector3(2.2f, 0.0f, -2.0f), Vector3.zero),
                ("VRVideo_Addon_NowPlayingTickerBoard", () => CreateAddonNowPlayingTickerBoardPrefabObject(GeneratedAssetsDir, false), new Vector3(5.6f, 2.2f, -1.0f), new Vector3(0f, -35f, 0f)),
                ("VRVideo_Addon_MirrorToggleStation", () => CreateAddonMirrorToggleStationPrefabObject(GeneratedAssetsDir, false), new Vector3(6.2f, 0.0f, 2.4f), new Vector3(0f, -65f, 0f))
            };

            for (int i = 0; i < placements.Length; i++)
            {
                GameObject go = InstantiatePackagePrefabOrFallback(placements[i].Name, placements[i].Factory);
                Undo.RegisterCreatedObjectUndo(go, "Spawn " + placements[i].Name);
                go.transform.position = placements[i].Pos;
                go.transform.rotation = Quaternion.Euler(placements[i].Euler);
            }

            int wired = AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
            Selection.activeGameObject = driver.gameObject;
            _lastStatus = "Spawned Complete Branding Showcase Kit (" + placements.Length + " props) and 1-Click Auto-Attached " + wired + " items.";
        }

        // ---- v2.22.x 26 Sculpted Blender 5.3 FBX Self-Contained Quest-Safe Creator Prefab Builders ----

        private static Dictionary<string, Material> CreateBrandTintOverrides(VenueBrandingAssetBundle brand)
        {
            Dictionary<string, Material> map = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            if (brand.BrandTintSurfaceMat != null)
            {
                map["VRV_Mat_MatteChassis"] = brand.BrandTintSurfaceMat;
            }
            return map;
        }

        private static void ConfigureSculptedEmissiveShadows(GameObject modelRoot, bool disableAllShadows = false)
        {
            if (modelRoot == null) return;
            Renderer[] rends = modelRoot.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < rends.Length; i++)
            {
                Renderer r = rends[i];
                if (r == null) continue;
                string n = r.gameObject.name;
                if (disableAllShadows ||
                    n.StartsWith("NeonColorA", StringComparison.OrdinalIgnoreCase) ||
                    n.StartsWith("NeonColorB", StringComparison.OrdinalIgnoreCase) ||
                    n.StartsWith("MerchAccent", StringComparison.OrdinalIgnoreCase) ||
                    n.StartsWith("WristAccent", StringComparison.OrdinalIgnoreCase))
                {
                    r.shadowCastingMode = ShadowCastingMode.Off;
                    r.receiveShadows = false;
                }
            }
        }

        private static BoxCollider AddTargetedBoxCollider(Transform parent, string name, Vector3 center, Vector3 size)
        {
            GameObject colGo = new GameObject(name);
            colGo.transform.SetParent(parent, false);
            colGo.transform.localPosition = Vector3.zero;
            BoxCollider col = colGo.AddComponent<BoxCollider>();
            col.center = center;
            col.size = size;
            return col;
        }

        // 1. VRVideo_EventBrand_FloatingLogo
        public static GameObject CreateEventBrandFloatingLogoPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_FloatingLogo");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Floating Cutout Logo");

            GameObject mountObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_FloatingLogoMount", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(mountObj);

            CreateBrandingSurfaceQuad(root.transform, "CutoutLogo_Front", new Vector3(0.0f, 0.0f, -0.004f), Quaternion.identity, new Vector2(1.54f, 1.54f), brand.BrandingCutoutMat);
            return root;
        }

        // 2. VRVideo_EventBrand_Holo3DCenterpiece
        public static GameObject CreateEventBrandHolo3DCenterpiecePrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_Holo3DCenterpiece");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Holo3D Centerpiece");

            GameObject pedObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_Holo3DPedestal", root.transform, Vector3.zero, Vector3.zero, dir, true);
            ConfigureSculptedEmissiveShadows(pedObj);

            GameObject spinPivot = new GameObject("HoloSpinPivot");
            spinPivot.transform.SetParent(root.transform, false);
            spinPivot.transform.localPosition = new Vector3(0.0f, 1.48f, 0.0f);

            CreateBrandingSurfaceQuad(spinPivot.transform, "HoloLogo_MainA", Vector3.zero, Quaternion.identity, new Vector2(1.45f, 1.45f), brand.BrandingHolo3DMat);
            CreateBrandingSurfaceQuad(spinPivot.transform, "HoloLogo_MainB", Vector3.zero, Quaternion.Euler(0.0f, 90.0f, 0.0f), new Vector2(1.45f, 1.45f), brand.BrandingHolo3DMat);
            return root;
        }

        // 3. VRVideo_EventBrand_LogoGobo
        public static GameObject CreateEventBrandLogoGoboPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_LogoGobo");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Club Logo Gobo");

            GameObject spinPivot = new GameObject("GoboSpinPivot");
            spinPivot.transform.SetParent(root.transform, false);
            spinPivot.transform.localPosition = new Vector3(0.0f, 0.016f, 0.0f);

            CreateBrandingSurfaceQuad(spinPivot.transform, "LogoGobo_Projection", Vector3.zero, Quaternion.Euler(90.0f, 0.0f, 0.0f), new Vector2(3.20f, 3.20f), brand.BrandingGoboMat);

            // Overhead sculpted machined stage gobo luminaire (zero collider so dancefloor stays 100% open)
            GameObject projectorObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_LogoGoboProjector", root.transform, new Vector3(0.0f, 3.60f, 0.0f), Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(projectorObj);
            return root;
        }

        // 4. VRVideo_EventBrand_PhotoWall
        public static GameObject CreateEventBrandPhotoWallPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_PhotoWall");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create VIP Photo Wall");

            GameObject rigObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_PhotoWallRig", root.transform, Vector3.zero, Vector3.zero, dir, false, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(rigObj);

            // Collider strictly on the rear wall/truss frame so guests walk freely over the front VIP carpet
            AddTargetedBoxCollider(root.transform, "PhotoWall_WallCollider", new Vector3(0.0f, 1.44f, 0.08f), new Vector3(4.24f, 2.88f, 0.24f));

            CreateBrandingSurfaceQuad(root.transform, "PhotoWall_Backdrop", new Vector3(0.0f, 1.42f, -0.008f), Quaternion.identity, new Vector2(3.92f, 2.52f), brand.BrandingPhotoWallMat);
            return root;
        }

        // 5. VRVideo_EventBrand_SelfieFrame
        public static GameObject CreateEventBrandSelfieFramePrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_SelfieFrame");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create 3D Event Selfie Frame");

            // Walkable hollow Polaroid frame (2.16m W x 2.56m H; center opening clear for posing!)
            GameObject frameObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_SelfieFrame", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(frameObj);

            AddTargetedBoxCollider(root.transform, "SelfieFrame_BaseCol", new Vector3(0.0f, 0.045f, 0.0f), new Vector3(2.24f, 0.09f, 0.68f));
            AddTargetedBoxCollider(root.transform, "SelfieFrame_PillarLCol", new Vector3(-0.98f, 1.32f, 0.0f), new Vector3(0.20f, 2.50f, 0.20f));
            AddTargetedBoxCollider(root.transform, "SelfieFrame_PillarRCol", new Vector3(0.98f, 1.32f, 0.0f), new Vector3(0.20f, 2.50f, 0.20f));

            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_Header", new Vector3(0.0f, 2.36f, -0.072f), Quaternion.identity, new Vector2(0.32f, 0.32f), brand.BrandingSurfaceMat);

            GameObject canvasObj = new GameObject("SelfieFrameCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0.0f, 0.29f, -0.074f);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);
            Canvas c = canvasObj.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            canvasObj.GetComponent<RectTransform>().sizeDelta = new Vector2(1800f, 300f);
            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.05f, 0.07f, 0.12f, 0.94f);

            CreateBrandingLegacyText(canvasObj.transform, "EventTitleText", "VR-Video Live Event", new Vector2(0f, 56f), new Vector2(1700f, 104f), Color.white, 70, 30, FontStyle.Bold);
            CreateBrandingLegacyText(canvasObj.transform, "EventTickerText", "#VRVideo  |  Pose Inside & Snap a Photo!", new Vector2(0f, -66f), new Vector2(1700f, 80f), new Color(0.46f, 0.94f, 0.86f, 1f), 44, 22, FontStyle.Normal);
            return root;
        }

        // 6. VRVideo_EventBrand_ConfettiDrop
        public static GameObject CreateEventBrandConfettiDropPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_ConfettiDrop");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Brand-Drop Confetti Cannon");

            GameObject cannonObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_ConfettiCannon", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(cannonObj);

            GameObject emitterGo = new GameObject("BrandDropEmitter_Main");
            emitterGo.transform.SetParent(root.transform, false);
            emitterGo.transform.localPosition = new Vector3(0.0f, -0.34f, 0.0f);
            emitterGo.transform.localRotation = Quaternion.Euler(90.0f, 0.0f, 0.0f);

            ParticleSystem ps = emitterGo.AddComponent<ParticleSystem>();
            ParticleSystem.MainModule main = ps.main;
            main.playOnAwake = false;
            main.loop = false;
            main.duration = 4.5f;
            main.maxParticles = 80;
            main.startLifetime = new ParticleSystem.MinMaxCurve(2.8f, 4.4f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.6f, 2.2f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.14f, 0.28f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0.0f, 6.283f);
            main.startColor = new ParticleSystem.MinMaxGradient(Color.white, new Color(0.85f, 0.96f, 1.0f, 1.0f));
            main.gravityModifier = 0.18f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;

            ParticleSystem.EmissionModule emission = ps.emission;
            emission.enabled = true;
            emission.rateOverTime = 0.0f;
            emission.SetBursts(new ParticleSystem.Burst[] { new ParticleSystem.Burst(0.0f, 48) });

            ParticleSystem.ShapeModule shape = ps.shape;
            shape.enabled = true;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = new Vector3(3.20f, 2.00f, 0.20f);

            ParticleSystem.RotationOverLifetimeModule rot = ps.rotationOverLifetime;
            rot.enabled = true;
            rot.z = new ParticleSystem.MinMaxCurve(-2.4f, 2.4f);

            ParticleSystem.ColorOverLifetimeModule colLife = ps.colorOverLifetime;
            colLife.enabled = true;
            Gradient g = new Gradient();
            g.SetKeys(
                new GradientColorKey[] { new GradientColorKey(Color.white, 0.0f), new GradientColorKey(Color.white, 1.0f) },
                new GradientAlphaKey[] { new GradientAlphaKey(0.0f, 0.0f), new GradientAlphaKey(1.0f, 0.08f), new GradientAlphaKey(1.0f, 0.78f), new GradientAlphaKey(0.0f, 1.0f) });
            colLife.color = new ParticleSystem.MinMaxGradient(g);

            ParticleSystem.CollisionModule col = ps.collision; col.enabled = false;
            ParticleSystem.SubEmittersModule sub = ps.subEmitters; sub.enabled = false;
            ParticleSystem.LightsModule lights = ps.lights; lights.enabled = false;
            ParticleSystem.TrailModule trails = ps.trails; trails.enabled = false;

            ParticleSystemRenderer psr = emitterGo.GetComponent<ParticleSystemRenderer>();
            if (psr != null)
            {
                psr.sharedMaterial = brand.BrandingParticleMat;
                psr.shadowCastingMode = ShadowCastingMode.Off;
                psr.receiveShadows = false;
                psr.lightProbeUsage = LightProbeUsage.Off;
                psr.reflectionProbeUsage = ReflectionProbeUsage.Off;
            }

            return root;
        }

        // 7. VRVideo_EventBrand_LedTickerRing
        public static GameObject CreateEventBrandLedTickerRingPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_LedTickerRing");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create 360 LED Ticker Ring");

            GameObject housingObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_LedTickerHousing", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(housingObj);

            GameObject ringMeshGo = new GameObject("LedTicker_RingMesh");
            ringMeshGo.transform.SetParent(root.transform, false);
            MeshFilter mf = ringMeshGo.AddComponent<MeshFilter>();
            mf.sharedMesh = brand.TickerRingMesh;
            MeshRenderer mr = ringMeshGo.AddComponent<MeshRenderer>();
            mr.sharedMaterial = brand.BrandingLedTickerMat;
            mr.shadowCastingMode = ShadowCastingMode.Off;
            mr.receiveShadows = false;
            return root;
        }

        // 8. VRVideo_EventBrand_FestivalFlag
        public static GameObject CreateEventBrandFestivalFlagPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_FestivalFlag");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Waving Festival Flag");

            GameObject poleObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_FestivalFlagPole", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(poleObj);
            AddTargetedBoxCollider(root.transform, "FlagPole_Collider", new Vector3(0.0f, 1.80f, 0.0f), new Vector3(0.36f, 3.60f, 0.36f));

            GameObject clothGo = new GameObject("ClothFlag_Fabric");
            clothGo.transform.SetParent(root.transform, false);
            clothGo.transform.localPosition = new Vector3(0.0f, 2.29f, -0.062f);
            clothGo.transform.localScale = new Vector3(1.18f, 2.26f, 1.0f);
            MeshFilter mf = clothGo.AddComponent<MeshFilter>();
            mf.sharedMesh = brand.ClothFlagMesh;
            MeshRenderer mr = clothGo.AddComponent<MeshRenderer>();
            mr.sharedMaterial = brand.BrandingClothMat;
            mr.shadowCastingMode = ShadowCastingMode.Off;
            mr.receiveShadows = false;
            return root;
        }

        // 9. VRVideo_EventBrand_WelcomeArch
        public static GameObject CreateEventBrandWelcomeArchPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_WelcomeArch");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Welcome Arch");

            // 4.10m clear walkable center opening (colliders strictly on left/right columns!)
            GameObject archObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_WelcomeArch", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(archObj);

            AddTargetedBoxCollider(root.transform, "Arch_PillarL_Col", new Vector3(-2.38f, 1.78f, 0.0f), new Vector3(0.72f, 3.56f, 0.72f));
            AddTargetedBoxCollider(root.transform, "Arch_PillarR_Col", new Vector3(2.38f, 1.78f, 0.0f), new Vector3(0.72f, 3.56f, 0.72f));

            CreateBrandingSurfaceQuad(root.transform, "BannerMesh_ArchHeader", new Vector3(0.0f, 3.773f, -0.428f), Quaternion.Euler(-12.0f, 0.0f, 0.0f), new Vector2(1.40f, 0.70f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_PillarL", new Vector3(-2.38f, 2.08f, -0.296f), Quaternion.identity, new Vector2(0.46f, 0.46f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_PillarR", new Vector3(2.38f, 2.08f, -0.296f), Quaternion.identity, new Vector2(0.46f, 0.46f), brand.BrandingSurfaceMat);

            GameObject archCanvas = new GameObject("WelcomeArchCanvas");
            archCanvas.transform.SetParent(root.transform, false);
            archCanvas.transform.localPosition = new Vector3(0.0f, 3.318f, -0.332f);
            archCanvas.transform.localRotation = Quaternion.Euler(-12.0f, 0.0f, 0.0f);
            archCanvas.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);
            Canvas c = archCanvas.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            archCanvas.GetComponent<RectTransform>().sizeDelta = new Vector2(4360f, 190f);
            Image archBg = archCanvas.AddComponent<Image>();
            archBg.color = new Color(0.04f, 0.06f, 0.11f, 0.94f);
            archBg.raycastTarget = false;
            Text archTitle = CreateBrandingLegacyText(archCanvas.transform, "EventTitleText", "WELCOME TO VR-VIDEO LIVE", new Vector2(0f, 40f), new Vector2(4160f, 96f), Color.white, 86, 32, FontStyle.Bold);
            archTitle.raycastTarget = false;
            Text archTicker = CreateBrandingLegacyText(archCanvas.transform, "EventTickerText", "Enjoy the Show  |  Scan Web Remote QR to Customize!", new Vector2(0f, -50f), new Vector2(4160f, 64f), new Color(0.46f, 0.94f, 0.86f, 1f), 46, 20, FontStyle.Normal);
            archTicker.raycastTarget = false;

            ApplyWelcomeArchTiltedHeaderLayout(root, dir);

            // Optional Auto-Fade Welcome Toast HUD (starts SetActive(false) -> 0 idle GPU cost)
            GameObject toastHud = new GameObject("WelcomeToast_HUD");
            toastHud.transform.SetParent(root.transform, false);
            toastHud.transform.localPosition = new Vector3(0.0f, 2.05f, -0.35f);
            toastHud.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);
            Canvas toastCanvas = toastHud.AddComponent<Canvas>();
            toastCanvas.renderMode = RenderMode.WorldSpace;
            toastHud.GetComponent<RectTransform>().sizeDelta = new Vector2(1420f, 300f);
            CanvasGroup toastGroup = toastHud.AddComponent<CanvasGroup>();
            toastGroup.alpha = 1.0f;
            Image toastBg = toastHud.AddComponent<Image>();
            toastBg.color = new Color(0.04f, 0.06f, 0.11f, 0.95f);

            CreateBrandingLegacyText(toastHud.transform, "EventTitleText", "Welcome to the Event!", new Vector2(0f, 56f), new Vector2(1320f, 108f), Color.white, 64, 28, FontStyle.Bold);
            CreateBrandingLegacyText(toastHud.transform, "EventTickerText", "Live Group Takeover Theme Active", new Vector2(0f, -64f), new Vector2(1320f, 80f), new Color(0.42f, 0.92f, 1.0f, 1f), 38, 18, FontStyle.Normal);
            toastHud.SetActive(false);

            return root;
        }

        // 10. VRVideo_EventBrand_MerchGlowstick
        public static GameObject CreateEventBrandMerchGlowstickPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_MerchGlowstick");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Merch Glowstick");

            Rigidbody rb = root.AddComponent<Rigidbody>();
            rb.isKinematic = true;
            rb.useGravity = false;

            BoxCollider col = root.AddComponent<BoxCollider>();
            col.isTrigger = false;
            col.center = new Vector3(0.0f, 0.18f, 0.0f);
            col.size = new Vector3(0.06f, 0.38f, 0.06f);

            VRCPickup pickup = root.AddComponent<VRCPickup>();
            pickup.pickupable = true;
            pickup.AutoHold = VRC_Pickup.AutoHoldMode.Yes;
            pickup.orientation = VRC_Pickup.PickupOrientation.Grip;
            pickup.InteractionText = "Grab Event Glowstick";

            GameObject wandObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_MerchGlowstick", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(wandObj);

            CreateBrandingSurfaceQuad(root.transform, "MerchLogo_CollarFront", new Vector3(0.0f, 0.142f, -0.0335f), Quaternion.identity, new Vector2(0.044f, 0.044f), brand.BrandingCutoutMat);
            CreateBrandingSurfaceQuad(root.transform, "MerchLogo_CollarBack", new Vector3(0.0f, 0.142f, 0.0335f), Quaternion.Euler(0.0f, 180.0f, 0.0f), new Vector2(0.044f, 0.044f), brand.BrandingCutoutMat);
            return root;
        }

        // 11. VRVideo_EventBrand_StandingInfoTotem
        public static GameObject CreateEventBrandStandingInfoTotemPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_EventBrand_StandingInfoTotem");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Standing Info Totem");

            GameObject totemObj = InstantiateModelWithSharedPbr(
                "VRV_Brand_StandingTotem", root.transform, Vector3.zero, Vector3.zero, dir, true);
            ConfigureSculptedEmissiveShadows(totemObj);

            // Double-sided Poster / Lineup / Rules & QR / 4-Slide Carousel surfaces
            CreateBrandingSurfaceQuad(root.transform, "PosterMesh_TotemFront", new Vector3(0.0f, 1.52f, -0.108f), Quaternion.identity, new Vector2(0.84f, 1.32f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "PosterMesh_TotemBack", new Vector3(0.0f, 1.52f, 0.108f), Quaternion.Euler(0.0f, 180.0f, 0.0f), new Vector2(0.84f, 1.32f), brand.BrandingSurfaceMat);

            GameObject canvasObj = new GameObject("TotemFooterCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0.0f, 0.40f, -0.114f);
            canvasObj.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);
            Canvas c = canvasObj.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            canvasObj.GetComponent<RectTransform>().sizeDelta = new Vector2(840f, 320f);
            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.045f, 0.065f, 0.115f, 0.96f);
            CreateBrandingLegacyText(canvasObj.transform, "EventTitleText", "LINEUP & INFO", new Vector2(0f, 64f), new Vector2(780f, 106f), Color.white, 56, 22, FontStyle.Bold);
            CreateBrandingLegacyText(canvasObj.transform, "EventTickerText", "Live Schedule, Rules & Web-Remote QR", new Vector2(0f, -60f), new Vector2(780f, 106f), new Color(0.46f, 0.94f, 0.86f, 1f), 34, 16, FontStyle.Normal);
            return root;
        }

        // 12. VRVideo_Venue_DjBooth_Branded
        public static GameObject CreateVenueDjBoothBrandedPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_DjBooth_Branded");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Branded DJ Booth");

            GameObject boothObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_BrandedDjBooth", root.transform, Vector3.zero, Vector3.zero, dir, true, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(boothObj);

            CreateBrandingSurfaceQuad(root.transform, "BannerMesh_DjFront", new Vector3(0.0f, 0.58f, -0.472f), Quaternion.identity, new Vector2(2.08f, 0.68f), brand.BrandingSurfaceMat);
            return root;
        }

        // 13. VRVideo_Venue_BrandedBarCounter
        public static GameObject CreateVenueBrandedBarCounterPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_BrandedBarCounter");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Branded Bar Counter");

            GameObject barObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_BrandedBarCounter", root.transform, Vector3.zero, Vector3.zero, dir, true, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(barObj);

            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_BarFront", new Vector3(0.0f, 0.58f, -0.402f), Quaternion.identity, new Vector2(0.64f, 0.64f), brand.BrandingSurfaceMat);
            return root;
        }

        // 14. VRVideo_Venue_CinemaAtmosphereRig
        public static GameObject CreateVenueCinemaAtmosphereRigPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbr = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_CinemaAtmosphereRig");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Cinema Atmosphere Rig");

            VRVideoCinemaLightingHook hook = root.AddUdonSharpComponent<VRVideoCinemaLightingHook>();
            hook.idleIntensity = 1.0f;
            hook.audioClubIntensity = 0.25f;
            hook.cinemaVideoIntensity = 0.04f;
            hook.transitionSpeed = 2.0f;

            // 2 Soft Dimmable Room Lights (Quest-safe: LightShadows.None!)
            Light[] lights = new Light[2];
            Vector3[] lightPositions = new Vector3[] { new Vector3(-3.6f, 3.8f, 0.0f), new Vector3(3.6f, 3.8f, 0.0f) };
            string[] lightNames = new string[] { "RoomLight_StageLeft", "RoomLight_StageRight" };
            for (int i = 0; i < 2; i++)
            {
                GameObject lgo = new GameObject(lightNames[i]);
                lgo.transform.SetParent(root.transform, false);
                lgo.transform.localPosition = lightPositions[i];
                Light lt = lgo.AddComponent<Light>();
                lt.type = LightType.Point;
                lt.range = 14.0f;
                lt.intensity = 1.0f;
                lt.color = new Color(0.95f, 0.92f, 0.88f, 1.0f);
                lt.shadows = LightShadows.None;
                lights[i] = lt;
            }
            hook.houseLights = lights;

            // Sculpted theatrical proscenium pelmet header + motorized track + 4 proscenium downlights
            GameObject valanceObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_CurtainValanceRig", root.transform, new Vector3(0.0f, 4.52f, 0.0f), Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(valanceObj);

            Renderer sconceL = AddBrandingEmissiveTrim(root.transform, "NeonColorA_HouseSconceL", new Vector3(-3.72f, 2.75f, 0.0f), new Vector3(0.055f, 0.92f, 0.055f), pbr["VRV_Mat_EmissiveCyan"]);
            Renderer sconceR = AddBrandingEmissiveTrim(root.transform, "NeonColorB_HouseSconceR", new Vector3(3.72f, 2.75f, 0.0f), new Vector3(0.055f, 0.92f, 0.055f), pbr["VRV_Mat_EmissiveMagenta"]);
            hook.houseEmissiveRenderers = new Renderer[] { sconceL, sconceR };

            float[] curtainXs = new float[] { -3.14f, 3.14f };
            string[] curtainNames = new string[] { "ClothCurtain_Left", "ClothCurtain_Right" };
            for (int i = 0; i < 2; i++)
            {
                GameObject cGo = new GameObject(curtainNames[i]);
                cGo.transform.SetParent(root.transform, false);
                cGo.transform.localPosition = new Vector3(curtainXs[i], 2.30f, 0.0f);
                cGo.transform.localScale = new Vector3(1.52f, 4.35f, 1.0f);
                MeshFilter mf = cGo.AddComponent<MeshFilter>();
                mf.sharedMesh = brand.ClothFlagMesh;
                MeshRenderer mr = cGo.AddComponent<MeshRenderer>();
                mr.sharedMaterial = brand.BrandingClothMat;
                mr.shadowCastingMode = ShadowCastingMode.Off;
                mr.receiveShadows = false;
            }

            // 8 Pre-Labeled Custom Scene Layer Folders (auto-wired to driver.customLayerRoots[0..7]!)
            GameObject layersRoot = new GameObject("SceneLayers_Root");
            layersRoot.transform.SetParent(root.transform, false);
            string[] layerFolderNames = new string[]
            {
                "Layer_01_VIP_Barrier",
                "Layer_02_Stage_FX",
                "Layer_03_Lounge_Tables",
                "Layer_04_Bar_Area",
                "Layer_05_Karaoke_Corner",
                "Layer_06_Expo_Booths",
                "Layer_07_Club_Lights",
                "Layer_08_Photo_Zone"
            };
            for (int i = 0; i < layerFolderNames.Length; i++)
            {
                GameObject folder = new GameObject(layerFolderNames[i]);
                folder.transform.SetParent(layersRoot.transform, false);
                folder.transform.localPosition = Vector3.zero;
            }

            SyncAllUdonProxies(root);
            return root;
        }

        // 15. VRVideo_Venue_VipLoungeSofa
        public static GameObject CreateVenueVipLoungeSofaPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_VipLoungeSofa");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create VIP Lounge Sofa");

            GameObject sofaObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_VipLoungeSofa", root.transform, Vector3.zero, Vector3.zero, dir, true, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(sofaObj);

            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_SofaCenter", new Vector3(0.0f, 0.69f, 0.156f), Quaternion.Euler(12.0f, 0.0f, 0.0f), new Vector2(0.26f, 0.26f), brand.BrandingSurfaceMat);

            // 3 VRChat VRCStation seats cleanly aligned with the 3 plush sculpted cushions facing -Z
            float[] seatXs = new float[] { -0.78f, 0.0f, 0.78f };
            string[] seatNames = new string[] { "VipSeat_Left", "VipSeat_Center", "VipSeat_Right" };
            for (int i = 0; i < seatXs.Length; i++)
            {
                GameObject seatGo = new GameObject(seatNames[i]);
                seatGo.transform.SetParent(root.transform, false);
                seatGo.transform.localPosition = new Vector3(seatXs[i], 0.45f, -0.06f);
                seatGo.transform.localRotation = Quaternion.Euler(0.0f, 180.0f, 0.0f);

                BoxCollider seatCol = seatGo.AddComponent<BoxCollider>();
                seatCol.isTrigger = true;
                seatCol.center = new Vector3(0.0f, 0.12f, 0.0f);
                seatCol.size = new Vector3(0.70f, 0.42f, 0.66f);

                GameObject enterPt = new GameObject("EnterPoint");
                enterPt.transform.SetParent(seatGo.transform, false);
                enterPt.transform.localPosition = new Vector3(0.0f, 0.02f, 0.0f);
                enterPt.transform.localRotation = Quaternion.identity;

                GameObject exitPt = new GameObject("ExitPoint");
                exitPt.transform.SetParent(seatGo.transform, false);
                exitPt.transform.localPosition = new Vector3(0.0f, -0.45f, 0.80f);
                exitPt.transform.localRotation = Quaternion.identity;

                VRC.SDK3.Components.VRCStation station = seatGo.AddComponent<VRC.SDK3.Components.VRCStation>();
                station.seated = true;
                station.canUseStationFromStation = true;
                station.stationEnterPlayerLocation = enterPt.transform;
                station.stationExitPlayerLocation = exitPt.transform;
            }
            return root;
        }

        // 16. VRVideo_Venue_CocktailTable_QR
        public static GameObject CreateVenueCocktailTableQrPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbr = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_CocktailTable_QR");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Illuminated Cocktail Table");

            GameObject tableObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_CocktailTable", root.transform, Vector3.zero, Vector3.zero, dir, true, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(tableObj);

            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_Tabletop", new Vector3(0.0f, 1.044f, 0.0f), Quaternion.Euler(90.0f, 0.0f, 0.0f), new Vector2(0.54f, 0.54f), brand.BrandingSurfaceMat);

            // Mini angled satin-brass tabletop QR / Rules placard
            GameObject placard = AddModStyledBox(root.transform, "QrPlacard_Stand", new Vector3(0.0f, 1.18f, 0.20f), new Vector3(0.22f, 0.26f, 0.016f), pbr["VRV_Mat_SatinBrass"], false, false);
            placard.transform.localRotation = Quaternion.Euler(14.0f, 0.0f, 0.0f);
            CreateBrandingSurfaceQuad(placard.transform, "PosterMesh_QrCard", new Vector3(0.0f, 0.0f, -0.010f), Quaternion.identity, new Vector2(0.20f, 0.24f), brand.BrandingSurfaceMat);
            return root;
        }

        // 17. VRVideo_Venue_VipVelvetRope
        public static GameObject CreateVenueVipVelvetRopePrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_VipVelvetRope");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create VIP Velvet Rope");

            BoxCollider barrierCol = root.AddComponent<BoxCollider>();
            barrierCol.center = new Vector3(0.0f, 0.50f, 0.0f);
            barrierCol.size = new Vector3(2.36f, 1.00f, 0.34f);

            GameObject ropeObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_VipVelvetRope", root.transform, Vector3.zero, Vector3.zero, dir, false, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(ropeObj);

            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_RopeFront", new Vector3(0.0f, 0.45f, -0.020f), Quaternion.identity, new Vector2(0.34f, 0.34f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_RopeBack", new Vector3(0.0f, 0.45f, 0.020f), Quaternion.Euler(0.0f, 180.0f, 0.0f), new Vector2(0.34f, 0.34f), brand.BrandingSurfaceMat);
            return root;
        }

        // 18. VRVideo_Venue_KaraokeMicStand
        public static GameObject CreateVenueKaraokeMicStandPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_KaraokeMicStand");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Karaoke Mic Stand");

            GameObject standObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_KaraokeMicStand", root.transform, Vector3.zero, Vector3.zero, dir, false, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(standObj);

            AddTargetedBoxCollider(root.transform, "Karaoke_BaseCol", new Vector3(0.0f, 0.025f, 0.14f), new Vector3(0.42f, 0.05f, 0.42f));
            AddTargetedBoxCollider(root.transform, "Karaoke_WedgeCol", new Vector3(0.0f, 0.21f, -0.56f), new Vector3(0.78f, 0.42f, 0.44f));

            // Pickable sculpted Blender VRC_Pickup Karaoke Microphone seated inside the brass spring cradle
            GameObject micGo = new GameObject("Karaoke_PickupMic");
            micGo.transform.SetParent(root.transform, false);
            micGo.transform.localPosition = new Vector3(0.0f, 1.56f, -0.17f);
            micGo.transform.localRotation = Quaternion.Euler(72.0f, 0.0f, 0.0f);

            Rigidbody rb = micGo.AddComponent<Rigidbody>();
            rb.isKinematic = true;
            rb.useGravity = false;
            BoxCollider micCol = micGo.AddComponent<BoxCollider>();
            micCol.size = new Vector3(0.065f, 0.25f, 0.065f);
            VRCPickup micPickup = micGo.AddComponent<VRCPickup>();
            micPickup.pickupable = true;
            micPickup.AutoHold = VRC_Pickup.AutoHoldMode.Yes;
            micPickup.orientation = VRC_Pickup.PickupOrientation.Grip;
            micPickup.InteractionText = "Grab Karaoke Microphone";

            GameObject micMeshObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_KaraokeMic", micGo.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(micMeshObj);

            // Stage Wedge Lyrics Prompter Canvas flush above the 36-deg angled monitor face (Euler +54 deg X matches normal!)
            GameObject canvasObj = new GameObject("KaraokeLyricsCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0.0f, 0.382f, -0.668f);
            canvasObj.transform.localRotation = Quaternion.Euler(54.0f, 0.0f, 0.0f);
            canvasObj.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);
            Canvas c = canvasObj.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            canvasObj.GetComponent<RectTransform>().sizeDelta = new Vector2(640f, 185f);
            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.04f, 0.055f, 0.10f, 0.96f);

            TextMeshProUGUI lyricsTmp = CreateLabel(canvasObj.transform, "LyricsDisplay_TMP", "KARAOKE STAGE MONITOR\nReady for Live Lyrics", new Vector2(0f, -18f), new Vector2(590f, 125f), 26f);
            lyricsTmp.alignment = TextAlignmentOptions.Center;
            lyricsTmp.fontStyle = FontStyles.Bold;
            CreateBrandingLegacyText(canvasObj.transform, "EventTitleText", "VR-Video Karaoke Stage", new Vector2(0f, 64f), new Vector2(590f, 36f), new Color(0.42f, 0.90f, 1.0f, 1f), 20, 14, FontStyle.Bold);
            return root;
        }

        // 19. VRVideo_Venue_TalkPanelDesk
        public static GameObject CreateVenueTalkPanelDeskPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_TalkPanelDesk");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Talk Panel Desk");

            GameObject deskObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_TalkPanelDesk", root.transform, Vector3.zero, Vector3.zero, dir, true, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(deskObj);

            CreateBrandingSurfaceQuad(root.transform, "BannerMesh_PanelFront", new Vector3(0.0f, 0.50f, -0.384f), Quaternion.identity, new Vector2(2.34f, 0.64f), brand.BrandingSurfaceMat);
            return root;
        }

        // 20. VRVideo_Venue_SponsorBackwall
        public static GameObject CreateVenueSponsorBackwallPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Venue_SponsorBackwall");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create 6m Sponsor Backwall");

            GameObject wallObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_SponsorBackwall", root.transform, Vector3.zero, Vector3.zero, dir, true);
            ConfigureSculptedEmissiveShadows(wallObj);

            CreateBrandingSurfaceQuad(root.transform, "BannerMesh_SponsorWall", new Vector3(0.0f, 1.58f, 0.002f), Quaternion.identity, new Vector2(4.32f, 2.52f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_SidePillarL", new Vector3(-2.712f, 1.56f, -0.171f), Quaternion.Euler(0.0f, -14.0f, 0.0f), new Vector2(0.80f, 0.80f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_SidePillarR", new Vector3(2.712f, 1.56f, -0.171f), Quaternion.Euler(0.0f, 14.0f, 0.0f), new Vector2(0.80f, 0.80f), brand.BrandingSurfaceMat);
            return root;
        }

        // 21. VRVideo_Addon_ExpoBoothModule
        public static GameObject CreateAddonExpoBoothModulePrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Addon_ExpoBoothModule");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create 3m Expo Booth Module");

            GameObject boothObj = InstantiateModelWithSharedPbr(
                "VRV_Venue_ExpoBooth", root.transform, Vector3.zero, Vector3.zero, dir, false, CreateBrandTintOverrides(brand));
            ConfigureSculptedEmissiveShadows(boothObj);

            AddTargetedBoxCollider(root.transform, "Expo_FloorCol", new Vector3(0.0f, 0.035f, 0.0f), new Vector3(3.20f, 0.07f, 3.00f));
            AddTargetedBoxCollider(root.transform, "Expo_BackwallCol", new Vector3(0.0f, 1.44f, 1.34f), new Vector3(2.96f, 2.74f, 0.16f));
            AddTargetedBoxCollider(root.transform, "Expo_CounterCol", new Vector3(0.46f, 0.54f, -0.94f), new Vector3(1.88f, 1.05f, 0.68f));
            AddTargetedBoxCollider(root.transform, "Expo_BrochureCol", new Vector3(-1.14f, 0.70f, -0.92f), new Vector3(0.46f, 1.24f, 0.36f));

            CreateBrandingSurfaceQuad(root.transform, "PosterMesh_ExpoBackwall", new Vector3(0.0f, 1.48f, 1.262f), Quaternion.identity, new Vector2(2.16f, 2.08f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "BannerMesh_ExpoHeader", new Vector3(0.0f, 2.82f, -1.508f), Quaternion.identity, new Vector2(2.86f, 0.38f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_CounterFront", new Vector3(0.46f, 0.55f, -1.238f), Quaternion.identity, new Vector2(0.48f, 0.48f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(root.transform, "PosterMesh_ExpoQr", new Vector3(-1.14f, 0.990f, -1.174f), Quaternion.Euler(16.0f, 0.0f, 0.0f), new Vector2(0.32f, 0.38f), brand.BrandingSurfaceMat);
            return root;
        }

        // 22. VRVideo_Addon_AudioZoneTrigger
        public static GameObject CreateAddonAudioZoneTriggerPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbr = EnsureSharedPbrMaterials(dir);

            GameObject root = new GameObject("VRVideo_Addon_AudioZoneTrigger");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Audio Zone Trigger");

            BoxCollider triggerCol = root.AddComponent<BoxCollider>();
            triggerCol.isTrigger = true;
            triggerCol.center = new Vector3(0.0f, 1.50f, 0.0f);
            triggerCol.size = new Vector3(5.00f, 3.00f, 5.00f);

            VRVideoAudioZoneTrigger zone = root.AddUdonSharpComponent<VRVideoAudioZoneTrigger>();
            zone.zoneVolume = 0.35f;
            zone.exitVolume = 1.0f;
            zone.fadeDurationSeconds = 0.45f;
            zone.zoneLabel = "Chill Zone";

            // 4 Sculpted minimalist acoustic zone corner beacons (zero collider interference)
            Vector2[] corners = new Vector2[]
            {
                new Vector2(-2.42f, -2.42f),
                new Vector2(2.42f, -2.42f),
                new Vector2(-2.42f, 2.42f),
                new Vector2(2.42f, 2.42f)
            };
            for (int i = 0; i < corners.Length; i++)
            {
                GameObject beacon = InstantiateModelWithSharedPbr(
                    "VRV_Addon_AudioZonePylon",
                    root.transform,
                    new Vector3(corners[i].x, 0.0f, corners[i].y),
                    Vector3.zero,
                    dir,
                    false);
                beacon.name = "AudioZone_CornerBeacon_" + i;
                beacon.transform.localScale = new Vector3(0.85f, 0.85f, 0.85f);
                ConfigureSculptedEmissiveShadows(beacon);
            }

            GameObject insideInd = new GameObject("InsideZone_Indicator");
            insideInd.transform.SetParent(root.transform, false);
            AddBrandingEmissiveTrim(insideInd.transform, "NeonColorB_ActiveBorderF", new Vector3(0.0f, 0.016f, -2.42f), new Vector3(4.30f, 0.012f, 0.020f), pbr["VRV_Mat_EmissiveMagenta"]);
            AddBrandingEmissiveTrim(insideInd.transform, "NeonColorB_ActiveBorderB", new Vector3(0.0f, 0.016f, 2.42f), new Vector3(4.30f, 0.012f, 0.020f), pbr["VRV_Mat_EmissiveMagenta"]);
            insideInd.SetActive(false);
            zone.insideZoneIndicator = insideInd;

            SyncAllUdonProxies(root);
            return root;
        }

        // 23. VRVideo_Addon_NowPlayingTickerBoard
        public static GameObject CreateAddonNowPlayingTickerBoardPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;

            GameObject root = new GameObject("VRVideo_Addon_NowPlayingTickerBoard");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Now Playing Ticker Board");

            VRVideoNowPlayingBoard board = root.AddUdonSharpComponent<VRVideoNowPlayingBoard>();
            board.idleHeadline = "Standby - Ready for Next Track";

            GameObject housingObj = InstantiateModelWithSharedPbr(
                "VRV_Addon_NowPlayingHousing", root.transform, Vector3.zero, Vector3.zero, dir, true);
            ConfigureSculptedEmissiveShadows(housingObj);

            List<Renderer> boardAccents = new List<Renderer>(2);
            Renderer[] housingRends = housingObj.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < housingRends.Length; i++)
            {
                if (housingRends[i] == null) continue;
                string rn = housingRends[i].gameObject.name;
                if (rn.StartsWith("NeonColorA", StringComparison.OrdinalIgnoreCase) ||
                    rn.StartsWith("NeonColorB", StringComparison.OrdinalIgnoreCase))
                {
                    boardAccents.Add(housingRends[i]);
                }
            }
            board.accentRenderers = boardAccents.ToArray();

            GameObject canvasObj = new GameObject("NowPlayingBoardCanvas");
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = new Vector3(0.0f, 0.0f, -0.034f);
            canvasObj.transform.localScale = new Vector3(0.0019f, 0.0019f, 0.0019f);
            Canvas c = canvasObj.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            canvasObj.GetComponent<RectTransform>().sizeDelta = new Vector2(1080f, 410f);
            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.04f, 0.06f, 0.105f, 0.97f);

            GameObject liveBadge = new GameObject("LiveBadge_Pill");
            liveBadge.transform.SetParent(canvasObj.transform, false);
            RectTransform liveRt = liveBadge.AddComponent<RectTransform>();
            liveRt.anchoredPosition = new Vector2(-430f, 152f);
            liveRt.sizeDelta = new Vector2(140f, 40f);
            Image liveImg = liveBadge.AddComponent<Image>();
            liveImg.color = new Color(0.88f, 0.14f, 0.24f, 1.0f);
            TextMeshProUGUI liveLbl = CreateLabel(liveBadge.transform, "LiveBadge_TMP", "ON AIR", Vector2.zero, new Vector2(130f, 36f), 20f);
            liveLbl.alignment = TextAlignmentOptions.Center;
            liveLbl.fontStyle = FontStyles.Bold;
            board.liveBadgeObject = liveBadge;

            TextMeshProUGUI statusTmp = CreateLabel(canvasObj.transform, "TrackStatus_TMP", "NOW PLAYING", new Vector2(-150f, 152f), new Vector2(390f, 40f), 24f);
            statusTmp.color = new Color(0.36f, 0.88f, 1.0f, 1.0f);
            statusTmp.fontStyle = FontStyles.Bold;
            board.trackStatusText = statusTmp;

            TextMeshProUGUI evTitleTmp = CreateLabel(canvasObj.transform, "EventTitle_TMP", "VR-Video Live Event", new Vector2(280f, 152f), new Vector2(440f, 40f), 22f);
            evTitleTmp.alignment = TextAlignmentOptions.MidlineRight;
            evTitleTmp.color = new Color(0.99f, 0.85f, 0.36f, 1.0f);
            evTitleTmp.fontStyle = FontStyles.Bold;
            board.eventTitleText = evTitleTmp;

            TextMeshProUGUI titleTmp = CreateLabel(canvasObj.transform, "TrackTitle_TMP", "Standby - Ready for Next Track", new Vector2(0f, 42f), new Vector2(1000f, 96f), 46f);
            titleTmp.alignment = TextAlignmentOptions.Center;
            titleTmp.fontStyle = FontStyles.Bold;
            titleTmp.enableAutoSizing = true;
            titleTmp.fontSizeMin = 24f;
            titleTmp.fontSizeMax = 46f;
            titleTmp.enableWordWrapping = false;
            titleTmp.overflowMode = TextOverflowModes.Ellipsis;
            board.trackTitleText = titleTmp;

            TextMeshProUGUI nextTmp = CreateLabel(canvasObj.transform, "NextUp_TMP", "Queue Empty", new Vector2(0f, -54f), new Vector2(1000f, 48f), 26f);
            nextTmp.alignment = TextAlignmentOptions.Center;
            nextTmp.color = new Color(0.76f, 0.86f, 0.96f, 1.0f);
            nextTmp.enableWordWrapping = false;
            nextTmp.overflowMode = TextOverflowModes.Ellipsis;
            board.nextUpText = nextTmp;

            TextMeshProUGUI tickerTmp = CreateLabel(canvasObj.transform, "EventTicker_TMP", "Scan Web-Remote QR to Queue Tracks & Control Venue Theme", new Vector2(0f, -142f), new Vector2(1000f, 44f), 22f);
            tickerTmp.alignment = TextAlignmentOptions.Center;
            tickerTmp.color = new Color(0.46f, 0.94f, 0.86f, 1.0f);
            tickerTmp.enableWordWrapping = false;
            tickerTmp.overflowMode = TextOverflowModes.Ellipsis;
            board.eventTickerText = tickerTmp;

            SyncAllUdonProxies(root);
            return root;
        }

        // 24. VRVideo_Addon_MirrorToggleStation
        public static GameObject CreateAddonMirrorToggleStationPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbr = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);

            GameObject root = new GameObject("VRVideo_Addon_MirrorToggleStation");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Mirror Toggle Station");

            VRVideoMirrorToggle toggle = root.AddUdonSharpComponent<VRVideoMirrorToggle>();
            toggle.defaultMirrorMode = VRVideoMirrorToggle.MIRROR_OFF;
            toggle.defaultMirrorLayers = -1;
            toggle.playerOnlyLayers = (1 << 9) | (1 << 10) | (1 << 18);

            // Sculpted luxury dressing mirror cabinet (no single oversized bounding collider -- targeted rear colliders keep MirrorControlCanvas 100% unblocked!)
            GameObject frameObj = InstantiateModelWithSharedPbr(
                "VRV_Addon_MirrorFrame", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(frameObj);
            AddTargetedBoxCollider(root.transform, "MirrorCabinet_Col", new Vector3(0.0f, 1.26f, 0.06f), new Vector3(3.36f, 2.48f, 0.14f));
            AddTargetedBoxCollider(root.transform, "MirrorVanityShelf_Col", new Vector3(0.0f, 0.14f, -0.14f), new Vector3(3.34f, 0.22f, 0.36f));
            AddTargetedBoxCollider(root.transform, "MirrorControlWingBack_Col", new Vector3(1.88f, 1.25f, 0.02f), new Vector3(0.36f, 0.44f, 0.08f));

            CreateBrandingSurfaceQuad(root.transform, "LogoBadge_MirrorHeader", new Vector3(0.0f, 2.38f, -0.122f), Quaternion.identity, new Vector2(0.22f, 0.22f), brand.BrandingSurfaceMat);

            // Dual VRCMirrorReflection Quads (HQ = 1024 Full, LQ = 512 Players Only) -- proven VRChat SDK3 pattern, both start OFF (0 idle GPU cost!)
            GameObject mirrorHq = GameObject.CreatePrimitive(PrimitiveType.Quad);
            mirrorHq.name = "Mirror_Surface_HQ";
            mirrorHq.layer = 4; // Water layer (VRChat standard mirror surface layer)
            mirrorHq.transform.SetParent(root.transform, false);
            mirrorHq.transform.localPosition = new Vector3(0.0f, 1.18f, -0.014f);
            mirrorHq.transform.localScale = new Vector3(3.04f, 1.94f, 1.0f);
            DestroyImmediate(mirrorHq.GetComponent<Collider>());
            MeshRenderer mirrorHqMr = mirrorHq.GetComponent<MeshRenderer>();
            mirrorHqMr.sharedMaterial = brand.MirrorReflectionMat;
            mirrorHqMr.shadowCastingMode = ShadowCastingMode.Off;
            mirrorHqMr.receiveShadows = false;
            VRCMirrorReflection mirrorHqRef = mirrorHq.AddComponent<VRCMirrorReflection>();
            mirrorHqRef.m_DisablePixelLights = true;
            mirrorHqRef.TurnOffMirrorOcclusion = true;
            mirrorHqRef.m_ReflectLayers = -1;
            {
                SerializedObject soHq = new SerializedObject(mirrorHqRef);
                SerializedProperty resProp = soHq.FindProperty("mirrorResolution");
                if (resProp != null) resProp.intValue = 1024;
                soHq.ApplyModifiedPropertiesWithoutUndo();
            }
            mirrorHq.SetActive(false);

            GameObject mirrorLq = GameObject.CreatePrimitive(PrimitiveType.Quad);
            mirrorLq.name = "Mirror_Surface_LQ";
            mirrorLq.layer = 4;
            mirrorLq.transform.SetParent(root.transform, false);
            mirrorLq.transform.localPosition = new Vector3(0.0f, 1.18f, -0.012f);
            mirrorLq.transform.localScale = new Vector3(3.04f, 1.94f, 1.0f);
            DestroyImmediate(mirrorLq.GetComponent<Collider>());
            MeshRenderer mirrorLqMr = mirrorLq.GetComponent<MeshRenderer>();
            mirrorLqMr.sharedMaterial = brand.MirrorReflectionMat;
            mirrorLqMr.shadowCastingMode = ShadowCastingMode.Off;
            mirrorLqMr.receiveShadows = false;
            VRCMirrorReflection mirrorLqRef = mirrorLq.AddComponent<VRCMirrorReflection>();
            mirrorLqRef.m_DisablePixelLights = true;
            mirrorLqRef.TurnOffMirrorOcclusion = true;
            mirrorLqRef.m_ReflectLayers = (1 << 9) | (1 << 10) | (1 << 18);
            {
                SerializedObject soLq = new SerializedObject(mirrorLqRef);
                SerializedProperty resProp = soLq.FindProperty("mirrorResolution");
                if (resProp != null) resProp.intValue = 512;
                soLq.ApplyModifiedPropertiesWithoutUndo();
            }
            mirrorLq.SetActive(false);

            toggle.mirrorReflection = null;
            toggle.mirrorSurfaceObject = null;
            toggle.mirrorHqObject = mirrorHq;
            toggle.mirrorLqObject = mirrorLq;

            // Front vanity rail quick-cycle interact trigger (proud of shelf front at Z=-0.33 so players can also click the rail directly)
            BoxCollider interactCol = root.AddComponent<BoxCollider>();
            interactCol.isTrigger = true;
            interactCol.center = new Vector3(0.0f, 0.20f, -0.33f);
            interactCol.size = new Vector3(0.90f, 0.16f, 0.08f);

            UdonBehaviour toggleBacking = UdonSharpEditorUtility.GetBackingUdonBehaviour(toggle);
            if (toggleBacking != null)
            {
                toggleBacking.interactText = "Cycle Mirror (Off / LQ / HQ)";
                toggleBacking.proximity = 3.0f;
                EditorUtility.SetDirty(toggleBacking);
            }

            // WorldSpace VRCUiShape 3-Button HQ / LQ / OFF Panel mounted proudly in front of right control wing
            // CRITICAL: Keep Canvas & children on Layer 0 (Default) -- VRChat world-space UI pointers ignore Layer 5 (UI)!
            GameObject uiCanvas = CreateVrcUiCanvasOverlay(
                root.transform,
                "MirrorControlCanvas",
                new Vector3(1.88f, 1.25f, -0.060f),
                Quaternion.identity,
                new Vector2(280.0f, 360.0f));
            Canvas uiCanvasComp = uiCanvas.GetComponent<Canvas>();
            if (uiCanvasComp != null)
            {
                uiCanvasComp.additionalShaderChannels =
                    AdditionalCanvasShaderChannels.TexCoord1 |
                    AdditionalCanvasShaderChannels.Normal |
                    AdditionalCanvasShaderChannels.Tangent;
            }
            Image uiBg = uiCanvas.AddComponent<Image>();
            uiBg.color = new Color(0.045f, 0.065f, 0.115f, 0.96f);

            TextMeshProUGUI statusLbl = CreateLabel(uiCanvas.transform, "MirrorStatus_TMP", "MIRROR: OFF", new Vector2(0f, 134f), new Vector2(250f, 44f), 22f);
            statusLbl.alignment = TextAlignmentOptions.Center;
            statusLbl.fontStyle = FontStyles.Bold;
            statusLbl.color = new Color(0.42f, 0.90f, 1.0f, 1.0f);
            statusLbl.raycastTarget = false;
            toggle.statusLabelText = statusLbl;

            Button hqBtn, lqBtn, offBtn;
            TextMeshProUGUI hqLbl = CreateButtonWithRef(uiCanvas.transform, "Btn_MirrorHQ", "HQ Mirror (Full)", new Vector2(8f, 54f), new Vector2(224f, 64f), toggle, "SetMirrorHq", out hqBtn);
            hqLbl.raycastTarget = false;
            ConfigureMirrorControlButton(hqBtn, new Color(0.10f, 0.44f, 0.62f, 1.0f));
            TextMeshProUGUI lqLbl = CreateButtonWithRef(uiCanvas.transform, "Btn_MirrorLQ", "LQ (Players Only)", new Vector2(8f, -26f), new Vector2(224f, 64f), toggle, "SetMirrorLq", out lqBtn);
            lqLbl.raycastTarget = false;
            ConfigureMirrorControlButton(lqBtn, new Color(0.12f, 0.36f, 0.46f, 1.0f));
            TextMeshProUGUI offLbl = CreateButtonWithRef(uiCanvas.transform, "Btn_MirrorOff", "Mirror OFF", new Vector2(8f, -106f), new Vector2(224f, 64f), toggle, "SetMirrorOff", out offBtn);
            offLbl.raycastTarget = false;
            ConfigureMirrorControlButton(offBtn, new Color(0.32f, 0.16f, 0.24f, 1.0f));

            ConfigureWalkthroughVrcUiCanvas(uiCanvas, 4.0f);

            GameObject hqInd = AddModStyledBox(root.transform, "Ind_HQ", new Vector3(1.754f, 1.304f, -0.0615f), new Vector3(0.010f, 0.056f, 0.004f), pbr["VRV_Mat_EmissiveCyan"], false, false);
            GameObject lqInd = AddModStyledBox(root.transform, "Ind_LQ", new Vector3(1.754f, 1.224f, -0.0615f), new Vector3(0.010f, 0.056f, 0.004f), pbr["VRV_Mat_EmissiveCyan"], false, false);
            GameObject offInd = AddModStyledBox(root.transform, "Ind_OFF", new Vector3(1.754f, 1.144f, -0.0615f), new Vector3(0.010f, 0.056f, 0.004f), pbr["VRV_Mat_EmissiveMagenta"], false, false);
            ConfigureSculptedEmissiveShadows(hqInd);
            ConfigureSculptedEmissiveShadows(lqInd);
            ConfigureSculptedEmissiveShadows(offInd);
            hqInd.SetActive(false);
            lqInd.SetActive(false);
            offInd.SetActive(true);
            toggle.hqIndicator = hqInd;
            toggle.lqIndicator = lqInd;
            toggle.offIndicator = offInd;

            SyncAllUdonProxies(root);
            return root;
        }

        private static void ConfigureMirrorControlButton(Button btn, Color baseColor)
        {
            if (btn == null) return;
            Image img = btn.GetComponent<Image>();
            if (img != null)
            {
                img.color = baseColor;
                img.raycastTarget = true;
                btn.targetGraphic = img;
            }
            Navigation nav = btn.navigation;
            nav.mode = Navigation.Mode.None;
            btn.navigation = nav;
            ColorBlock cb = btn.colors;
            cb.normalColor = new Color(0.94f, 0.94f, 0.94f, 1.0f);
            cb.highlightedColor = Color.white;
            cb.pressedColor = new Color(0.68f, 0.68f, 0.68f, 1.0f);
            cb.selectedColor = Color.white;
            cb.colorMultiplier = 1.15f;
            cb.fadeDuration = 0.08f;
            btn.colors = cb;
        }

        // 25. VRVideo_Lightshow_BrandLaserPillar
        public static GameObject CreateLightshowBrandLaserPillarPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbr = EnsureSharedPbrMaterials(dir);
            VenueBrandingAssetBundle brand = EnsureVenueBrandingAssets(dir);
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_Lightshow_BrandLaserPillar");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create Brand Laser Pillar");

            GameObject pillarObj = InstantiateModelWithSharedPbr(
                "VRV_Light_BrandLaserPillar", root.transform, Vector3.zero, Vector3.zero, dir, true);
            ConfigureSculptedEmissiveShadows(pillarObj);

            // 4 AudioLink LED Pixel vertical light strips nestled along the 4 cardinal channels
            AddBrandingEmissiveTrim(root.transform, "LedBar_Front", new Vector3(0.0f, 1.32f, -0.205f), new Vector3(0.075f, 2.16f, 0.020f), lightAssets.LedPixelBarMat);
            AddBrandingEmissiveTrim(root.transform, "LedBar_Back", new Vector3(0.0f, 1.32f, 0.205f), new Vector3(0.075f, 2.16f, 0.020f), lightAssets.LedPixelBarMat);
            AddBrandingEmissiveTrim(root.transform, "LedBar_Left", new Vector3(-0.205f, 1.32f, 0.0f), new Vector3(0.020f, 2.16f, 0.075f), lightAssets.LedPixelBarMat);
            AddBrandingEmissiveTrim(root.transform, "LedBar_Right", new Vector3(0.205f, 1.32f, 0.0f), new Vector3(0.020f, 2.16f, 0.075f), lightAssets.LedPixelBarMat);

            // Rotating Group Logo Cube hovering cleanly above the sculpted emitter cradle dish
            GameObject spinPivot = new GameObject("HoloSpinPivot_LogoCube");
            spinPivot.transform.SetParent(root.transform, false);
            spinPivot.transform.localPosition = new Vector3(0.0f, 2.94f, 0.0f);
            AddModStyledBox(spinPivot.transform, "LogoCube_Core", Vector3.zero, new Vector3(0.48f, 0.48f, 0.48f), pbr["VRV_Mat_AnodizedDark"], false, false);
            CreateBrandingSurfaceQuad(spinPivot.transform, "LogoBadge_CubeF", new Vector3(0.0f, 0.0f, -0.246f), Quaternion.identity, new Vector2(0.44f, 0.44f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(spinPivot.transform, "LogoBadge_CubeB", new Vector3(0.0f, 0.0f, 0.246f), Quaternion.Euler(0.0f, 180.0f, 0.0f), new Vector2(0.44f, 0.44f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(spinPivot.transform, "LogoBadge_CubeL", new Vector3(-0.246f, 0.0f, 0.0f), Quaternion.Euler(0.0f, 90.0f, 0.0f), new Vector2(0.44f, 0.44f), brand.BrandingSurfaceMat);
            CreateBrandingSurfaceQuad(spinPivot.transform, "LogoBadge_CubeR", new Vector3(0.246f, 0.0f, 0.0f), Quaternion.Euler(0.0f, -90.0f, 0.0f), new Vector2(0.44f, 0.44f), brand.BrandingSurfaceMat);
            return root;
        }

        // 26. VRVideo_Lightshow_SkyNeonRing
        public static GameObject CreateLightshowSkyNeonRingPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            GameObject root = new GameObject("VRVideo_Lightshow_SkyNeonRing");
            if (registerUndo) Undo.RegisterCreatedObjectUndo(root, "Create 8m Sky Neon Ring");

            GameObject ringObj = InstantiateModelWithSharedPbr(
                "VRV_Light_SkyNeonRing", root.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(ringObj);

            // 16 AudioLink LED Pixel segments along the inner truss channel (auto-wired to ClubLightshowDriver!)
            const int segs = 16;
            const float ledR = 3.74f;
            float segLen = (2.0f * Mathf.PI * ledR / segs) * 0.88f;
            for (int i = 0; i < segs; i++)
            {
                float ang = i * (360.0f / segs);
                float rad = ang * Mathf.Deg2Rad;
                Vector3 ledPos = new Vector3(Mathf.Sin(rad) * ledR, -0.055f, Mathf.Cos(rad) * ledR);
                Renderer ledRComp = AddBrandingEmissiveTrim(root.transform, "LedPixel_SkyRing_" + i, ledPos, new Vector3(segLen, 0.075f, 0.030f), lightAssets.LedPixelBarMat);
                ledRComp.transform.localRotation = Quaternion.Euler(0.0f, ang, 0.0f);
            }

            GameObject mountPoint = new GameObject("CenterMountPoint");
            mountPoint.transform.SetParent(root.transform, false);
            mountPoint.transform.localPosition = new Vector3(0.0f, -0.12f, 0.0f);
            return root;
        }

        // ---- Scene Spawner Wrappers for the 26 New Prefabs ----

        private void CreateEventBrandFloatingLogoInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_FloatingLogo", () => CreateEventBrandFloatingLogoPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 2.8f, 0f)); }
        private void CreateEventBrandHolo3DCenterpieceInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_Holo3DCenterpiece", () => CreateEventBrandHolo3DCenterpiecePrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, -2.0f)); }
        private void CreateEventBrandLogoGoboInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_LogoGobo", () => CreateEventBrandLogoGoboPrefabObject(GeneratedAssetsDir, false), Vector3.zero); }
        private void CreateEventBrandPhotoWallInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_PhotoWall", () => CreateEventBrandPhotoWallPrefabObject(GeneratedAssetsDir, false), new Vector3(-4.0f, 0f, 0f)); }
        private void CreateEventBrandSelfieFrameInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_SelfieFrame", () => CreateEventBrandSelfieFramePrefabObject(GeneratedAssetsDir, false), new Vector3(-2.5f, 0f, -2.5f)); }
        private void CreateEventBrandConfettiDropInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_ConfettiDrop", () => CreateEventBrandConfettiDropPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 5.0f, 0f)); }
        private void CreateEventBrandLedTickerRingInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_LedTickerRing", () => CreateEventBrandLedTickerRingPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 4.5f, 0f)); }
        private void CreateEventBrandFestivalFlagInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_FestivalFlag", () => CreateEventBrandFestivalFlagPrefabObject(GeneratedAssetsDir, false), new Vector3(3.5f, 0f, -2.5f)); }
        private void CreateEventBrandWelcomeArchInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_WelcomeArch", () => CreateEventBrandWelcomeArchPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, -6.0f)); }
        private void CreateEventBrandMerchGlowstickInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_MerchGlowstick", () => CreateEventBrandMerchGlowstickPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 1.0f, -1.0f)); }
        private void CreateEventBrandStandingInfoTotemInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_EventBrand_StandingInfoTotem", () => CreateEventBrandStandingInfoTotemPrefabObject(GeneratedAssetsDir, false), new Vector3(2.8f, 0f, -2.0f)); }
        private void CreateVenueDjBoothBrandedInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_DjBooth_Branded", () => CreateVenueDjBoothBrandedPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, 0f)); }
        private void CreateVenueBrandedBarCounterInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_BrandedBarCounter", () => CreateVenueBrandedBarCounterPrefabObject(GeneratedAssetsDir, false), new Vector3(-5.0f, 0f, 2.0f)); }
        private void CreateVenueCinemaAtmosphereRigInScene()
        {
            SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_CinemaAtmosphereRig", () => CreateVenueCinemaAtmosphereRigPrefabObject(GeneratedAssetsDir, false), Vector3.zero);
            AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
        }
        private void CreateVenueVipLoungeSofaInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_VipLoungeSofa", () => CreateVenueVipLoungeSofaPrefabObject(GeneratedAssetsDir, false), new Vector3(-3.0f, 0f, 2.5f)); }
        private void CreateVenueCocktailTableQrInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_CocktailTable_QR", () => CreateVenueCocktailTableQrPrefabObject(GeneratedAssetsDir, false), new Vector3(2.0f, 0f, -1.5f)); }
        private void CreateVenueVipVelvetRopeInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_VipVelvetRope", () => CreateVenueVipVelvetRopePrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, -3.5f)); }
        private void CreateVenueKaraokeMicStandInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_KaraokeMicStand", () => CreateVenueKaraokeMicStandPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, -1.0f)); }
        private void CreateVenueTalkPanelDeskInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_TalkPanelDesk", () => CreateVenueTalkPanelDeskPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, 1.0f)); }
        private void CreateVenueSponsorBackwallInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Venue_SponsorBackwall", () => CreateVenueSponsorBackwallPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 0f, 4.0f)); }
        private void CreateAddonExpoBoothModuleInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Addon_ExpoBoothModule", () => CreateAddonExpoBoothModulePrefabObject(GeneratedAssetsDir, false), new Vector3(4.5f, 0f, 1.5f)); }
        private void CreateAddonAudioZoneTriggerInScene()
        {
            SpawnAndAttachBrandingAssetInScene("VRVideo_Addon_AudioZoneTrigger", () => CreateAddonAudioZoneTriggerPrefabObject(GeneratedAssetsDir, false), new Vector3(-5.0f, 0f, -4.0f));
            AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
        }
        private void CreateAddonNowPlayingTickerBoardInScene()
        {
            SpawnAndAttachBrandingAssetInScene("VRVideo_Addon_NowPlayingTickerBoard", () => CreateAddonNowPlayingTickerBoardPrefabObject(GeneratedAssetsDir, false), new Vector3(4.0f, 2.2f, 0f));
            AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
        }
        private void CreateAddonMirrorToggleStationInScene() { SpawnAndAttachBrandingAssetInScene("VRVideo_Addon_MirrorToggleStation", () => CreateAddonMirrorToggleStationPrefabObject(GeneratedAssetsDir, false), new Vector3(5.0f, 0f, 3.0f)); }
        private void CreateLightshowBrandLaserPillarInScene()
        {
            SpawnAndAttachClubFixtureInScene("VRVideo_Lightshow_BrandLaserPillar", () => CreateLightshowBrandLaserPillarPrefabObject(GeneratedAssetsDir, false), new Vector3(-3.8f, 0f, 1.5f));
            AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
        }
        private void CreateLightshowSkyNeonRingInScene()
        {
            SpawnAndAttachClubFixtureInScene("VRVideo_Lightshow_SkyNeonRing", () => CreateLightshowSkyNeonRingPrefabObject(GeneratedAssetsDir, false), new Vector3(0f, 5.2f, 0f));
            AutoAttachAllSceneBrandingAndVenueProps(_targetCore);
        }

        private static void EnsurePackageUdonProgramAssetsAndCompile()
        {
            string[] scriptPaths = new string[]
            {
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoPlayerCore.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoRemoteClient.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoV2BurstRelay.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoScreenManager.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoAudioLinkBridge.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoBackendBridge.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoCinemaLightingHook.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoVisualizerDriver.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoAmbilightDriver.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoClubLightshowDriver.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoVenueThemeDriver.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoUIController.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoSubtitleController.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoPortableRemote.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoQrStand.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoAudioZoneTrigger.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoNowPlayingBoard.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoMirrorToggle.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationManager.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationWarningAnimator.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationConsoleView.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoStaffWristbandTracker.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationActionButton.cs"
            };

            bool createdAny = false;
            int targetScriptVersion = (int)UdonSharpProgramVersion.CurrentVersion;
            for (int i = 0; i < scriptPaths.Length; i++)
            {
                string csPath = scriptPaths[i];
                string assetPath = csPath.Substring(0, csPath.Length - 3) + ".asset";
                UnityEngine.Object existing = AssetDatabase.LoadMainAssetAtPath(assetPath);
                if (existing != null)
                {
                    SerializedObject exSo = new SerializedObject(existing);
                    SerializedProperty exVer = exSo.FindProperty("scriptVersion");
                    if (exVer != null && exVer.intValue < targetScriptVersion)
                    {
                        exVer.intValue = targetScriptVersion;
                        exSo.ApplyModifiedPropertiesWithoutUndo();
                        EditorUtility.SetDirty(existing);
                        createdAny = true;
                    }
                    continue;
                }

                MonoScript monoScript = AssetDatabase.LoadAssetAtPath<MonoScript>(csPath);
                if (monoScript == null)
                {
                    throw new InvalidOperationException("Could not load MonoScript at " + csPath);
                }

                ScriptableObject prog = ScriptableObject.CreateInstance("UdonSharpProgramAsset");
                if (prog == null)
                {
                    throw new InvalidOperationException("Could not instantiate UdonSharpProgramAsset");
                }
                SerializedObject so = new SerializedObject(prog);
                SerializedProperty srcProp = so.FindProperty("sourceCsScript");
                if (srcProp != null) srcProp.objectReferenceValue = monoScript;
                SerializedProperty verProp = so.FindProperty("scriptVersion");
                if (verProp != null) verProp.intValue = targetScriptVersion;
                so.ApplyModifiedPropertiesWithoutUndo();

                string tempPath = "Assets/pkgUdon_" + Guid.NewGuid().ToString("N") + ".asset";
                AssetDatabase.CreateAsset(prog, tempPath);
                string moveErr = AssetDatabase.MoveAsset(tempPath, assetPath);
                if (!string.IsNullOrEmpty(moveErr))
                {
                    AssetDatabase.DeleteAsset(tempPath);
                    throw new InvalidOperationException("Failed to move UdonSharpProgramAsset to " + assetPath + ": " + moveErr);
                }
                createdAny = true;
            }

            if (createdAny)
            {
                AssetDatabase.SaveAssets();
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            }

            UdonSharpCompilerV1.CompileSync();
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            for (int i = 0; i < scriptPaths.Length; i++)
            {
                string assetPath = scriptPaths[i].Substring(0, scriptPaths[i].Length - 3) + ".asset";
                UnityEngine.Object prog = AssetDatabase.LoadMainAssetAtPath(assetPath);
                if (prog == null)
                {
                    throw new InvalidOperationException("Missing compiled UdonSharpProgramAsset at " + assetPath);
                }
                SerializedObject progSo = new SerializedObject(prog);
                SerializedProperty errProp = progSo.FindProperty("assemblyError");
                if (errProp != null && !string.IsNullOrEmpty(errProp.stringValue))
                {
                    throw new InvalidOperationException("UdonSharp compile error in " + assetPath + ": " + errProp.stringValue);
                }
            }
        }

        public static void GenerateCreatorPrefabs()
        {
            EnsurePackageUdonProgramAssetsAndCompile();
            EnsureAssetFolder(PackagePrefabsDir);
            EnsureAssetFolder(PackagePrefabAssetsDir);
            EnsureSharedPbrMaterials(PackagePrefabAssetsDir);
            EnsureClubLightshowAssets(PackagePrefabAssetsDir);
            EnsureVenueBrandingAssets(PackagePrefabAssetsDir);
            EnsureWorldTextSingleSidedMaterial(PackagePrefabAssetsDir, ResolveTmpFont());

            // 4 Complete All-In-One 3D Player Rigs
            string[] rigPrefabNames = new string[]
            {
                "VRVideo_ModernGlass",
                "VRVideo_CinemaConsole",
                "VRVideo_ClubDJDeck",
                "VRVideo_WallMountTV"
            };

            for (int skin = 0; skin < rigPrefabNames.Length; skin++)
            {
                GameObject rig = CreateRigInternal(skin, PackagePrefabAssetsDir, false);
                rig.name = rigPrefabNames[skin];
                string targetPath = PackagePrefabsDir + "/" + rigPrefabNames[skin] + ".prefab";
                try
                {
                    SavePrefabToPackagePath(rig, targetPath);
                    Debug.Log("[VRVideo] Generated Creator Prefab: " + targetPath);
                }
                finally
                {
                    DestroyImmediate(rig);
                }
            }

            // 4 Modular Plug-In 3D Add-On Prefabs
            SaveStandaloneAddonPrefab("VRVideo_PortableRemote", () => CreatePortableRemotePrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_SecondaryScreen_TV", () => CreateSecondaryScreenPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_SpeakerTower_AudioLink", () => CreateSpeakerTowerPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_QRStand_Tabletop", () => CreateQrStandPrefabObject(PackagePrefabAssetsDir, false));

            // 5 Club & Disco Lightshow Prefabs (v2.5.0)
            SaveStandaloneAddonPrefab("VRVideo_MovingHead_Beam", () => CreateMovingHeadBeamPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_LaserArray_Bar", () => CreateLaserArrayBarPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_LED_StrobeBar", () => CreateLedStrobeBarPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Dancefloor_Visualizer", () => CreateDancefloorVisualizerPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_ClubLightshow_TrussRig", () => CreateClubLightshowTrussRigPrefabObject(PackagePrefabAssetsDir, false));

            // 3 Live Room Branding & Venue Theme Prefabs (v2.6.0)
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_WallSign", () => CreateEventBrandWallSignPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_StageBanner", () => CreateEventBrandStageBannerPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_VenueTheme_Controller", () => CreateVenueThemeControllerPrefabObject(PackagePrefabAssetsDir, false));

            // 6 Drop-In Moderation & Kill-Switch Prefabs (v2.22.0)
            SaveStandaloneAddonPrefab("VRVideo_Moderation_Core", () => CreateModerationCorePrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_ModConsole_CheckInDesk", () => CreateModConsoleCheckInDeskPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_ModConsole_ControlBooth", () => CreateModConsoleControlBoothPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Mod_HandheldAndWristband", () => CreateModHandheldAndWristbandPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Mod_ComicWarningRig", () => CreateModComicWarningRigPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Mod_StaffBarrier_And_Banner", () => CreateModStaffBarrierAndBannerPrefabObject(PackagePrefabAssetsDir, false));

            // 10 Spatial Branding & Merch Prefabs (v2.22.0)
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_FloatingLogo", () => CreateEventBrandFloatingLogoPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_Holo3DCenterpiece", () => CreateEventBrandHolo3DCenterpiecePrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_LogoGobo", () => CreateEventBrandLogoGoboPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_PhotoWall", () => CreateEventBrandPhotoWallPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_SelfieFrame", () => CreateEventBrandSelfieFramePrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_ConfettiDrop", () => CreateEventBrandConfettiDropPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_LedTickerRing", () => CreateEventBrandLedTickerRingPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_FestivalFlag", () => CreateEventBrandFestivalFlagPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_WelcomeArch", () => CreateEventBrandWelcomeArchPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_MerchGlowstick", () => CreateEventBrandMerchGlowstickPrefabObject(PackagePrefabAssetsDir, false));

            // 10 Venue Furniture, Stage, Karaoke, Panel & Sponsor Prefabs (v2.22.0)
            SaveStandaloneAddonPrefab("VRVideo_EventBrand_StandingInfoTotem", () => CreateEventBrandStandingInfoTotemPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_DjBooth_Branded", () => CreateVenueDjBoothBrandedPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_BrandedBarCounter", () => CreateVenueBrandedBarCounterPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_CinemaAtmosphereRig", () => CreateVenueCinemaAtmosphereRigPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_VipLoungeSofa", () => CreateVenueVipLoungeSofaPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_CocktailTable_QR", () => CreateVenueCocktailTableQrPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_VipVelvetRope", () => CreateVenueVipVelvetRopePrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_KaraokeMicStand", () => CreateVenueKaraokeMicStandPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_TalkPanelDesk", () => CreateVenueTalkPanelDeskPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Venue_SponsorBackwall", () => CreateVenueSponsorBackwallPrefabObject(PackagePrefabAssetsDir, false));

            // 4 Creator Utility & Add-On Prefabs (v2.22.0)
            SaveStandaloneAddonPrefab("VRVideo_Addon_ExpoBoothModule", () => CreateAddonExpoBoothModulePrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Addon_AudioZoneTrigger", () => CreateAddonAudioZoneTriggerPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Addon_NowPlayingTickerBoard", () => CreateAddonNowPlayingTickerBoardPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Addon_MirrorToggleStation", () => CreateAddonMirrorToggleStationPrefabObject(PackagePrefabAssetsDir, false));

            // 2 Branded Club Lightshow Prefabs (v2.22.0)
            SaveStandaloneAddonPrefab("VRVideo_Lightshow_BrandLaserPillar", () => CreateLightshowBrandLaserPillarPrefabObject(PackagePrefabAssetsDir, false));
            SaveStandaloneAddonPrefab("VRVideo_Lightshow_SkyNeonRing", () => CreateLightshowSkyNeonRingPrefabObject(PackagePrefabAssetsDir, false));

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        // ---- v2.22.0 Moderation & Kill-Switch 6 Prefab Builders + 1-Click Auto-Attach ----

        public static GameObject CreateModerationCorePrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);

            GameObject root = new GameObject("VRVideo_Moderation_Core");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Moderation Core");
            }

            VRVideoModerationManager modMgr = root.AddUdonSharpComponent<VRVideoModerationManager>();
            modMgr.spawnProtectionEnabled = false;
            modMgr.controlBoothStaffOnly = true;
            modMgr.masterFallbackAllowed = true;
            modMgr.allowLocalPinUnlock = true;

            AudioSource feedbackAudio = root.AddComponent<AudioSource>();
            feedbackAudio.playOnAwake = false;
            feedbackAudio.loop = false;
            feedbackAudio.spatialBlend = 0.0f;
            feedbackAudio.volume = 0.45f;
            modMgr.feedbackAudio = feedbackAudio;

            // Sleek compact Moderation Security Hub housing (+0 new materials)
            AddModStyledBox(root.transform, "CoreHub_Plinth", new Vector3(0.0f, 0.03f, 0.0f), new Vector3(0.46f, 0.06f, 0.36f), pbrMats["VRV_Mat_AnodizedDark"], true, false);
            AddModStyledBox(root.transform, "CoreHub_Body", new Vector3(0.0f, 0.54f, 0.0f), new Vector3(0.38f, 0.96f, 0.28f), pbrMats["VRV_Mat_MatteChassis"], false, false);
            AddModStyledBox(root.transform, "CoreHub_BrassTrim", new Vector3(0.0f, 1.03f, 0.0f), new Vector3(0.40f, 0.03f, 0.30f), pbrMats["VRV_Mat_SatinBrass"], false, false);
            AddModStyledBox(root.transform, "CoreHub_StatusBar", new Vector3(0.0f, 0.88f, -0.145f), new Vector3(0.30f, 0.025f, 0.014f), pbrMats["VRV_Mat_EmissiveCyan"], false, false);

            CreateModWorldText(
                root.transform,
                "CoreHub_Title_TMP",
                new Vector3(0.0f, 0.72f, -0.146f),
                Quaternion.identity,
                new Vector2(0.34f, 0.16f),
                "VR-VIDEO\nMODERATION CORE",
                0.28f,
                TextAlignmentOptions.Center,
                new Color(0.96f, 0.90f, 0.64f, 1.0f),
                true,
                0.14f,
                FontStyles.Bold,
                true,
                TextOverflowModes.Ellipsis);

            GameObject spawnHoldReturn = new GameObject("SpawnHoldReturnPoint");
            spawnHoldReturn.transform.SetParent(root.transform, false);
            spawnHoldReturn.transform.localPosition = new Vector3(0.0f, 0.0f, -1.6f);
            spawnHoldReturn.transform.localRotation = Quaternion.identity;
            modMgr.spawnHoldReturnPoint = spawnHoldReturn.transform;

            GameObject boothEjectPoint = new GameObject("ControlBoothEjectPoint");
            boothEjectPoint.transform.SetParent(root.transform, false);
            boothEjectPoint.transform.localPosition = new Vector3(0.0f, 0.0f, -3.2f);
            boothEjectPoint.transform.localRotation = Quaternion.identity;
            modMgr.controlBoothEjectPoint = boothEjectPoint.transform;

            SyncAllUdonProxies(root);
            return root;
        }

        public static GameObject CreateModConsoleCheckInDeskPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            Material matWood = pbrMats["VRV_Mat_WalnutWood"];
            Material matDark = pbrMats["VRV_Mat_AnodizedDark"];
            Material matChassis = pbrMats["VRV_Mat_MatteChassis"];
            Material matSlate = pbrMats["VRV_Mat_AcousticGrille"];
            Material matBrass = pbrMats["VRV_Mat_SatinBrass"];
            Material matPrimary = pbrMats["VRV_Mat_EmissiveCyan"];
            Material matSecondary = pbrMats["VRV_Mat_EmissiveMagenta"];

            GameObject root = new GameObject("VRVideo_ModConsole_CheckInDesk");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Check-In Desk Console");
            }

            AddModStyledBox(root.transform, "DeskTerm_Base", new Vector3(0.0f, 0.020f, 0.000f), new Vector3(1.16f, 0.040f, 0.16f), matDark, true, false);
            AddModStyledBox(root.transform, "DeskTerm_BrassTrim", new Vector3(0.0f, 0.450f, 0.010f), new Vector3(1.16f, 0.840f, 0.042f), matBrass, false, false);
            AddModStyledBox(root.transform, "DeskTerm_Backplate", new Vector3(0.0f, 0.450f, 0.022f), new Vector3(1.18f, 0.860f, 0.040f), matWood, false, false);
            AddModStyledBox(root.transform, "DeskTerm_Face", new Vector3(0.0f, 0.450f, 0.000f), new Vector3(1.12f, 0.800f, 0.044f), matChassis, false, false);
            AddModStyledBox(root.transform, "DeskTerm_DividerBar", new Vector3(0.0f, 0.268f, -0.023f), new Vector3(1.08f, 0.012f, 0.010f), matBrass, false, false);

            CreateModWorldText(
                root.transform,
                "ArrivalMod_Title_TMP",
                new Vector3(0.0f, 0.812f, -0.034f),
                Quaternion.identity,
                new Vector2(1.06f, 0.056f),
                "CHECK-IN & STAFF PIN",
                0.30f,
                TextAlignmentOptions.Center,
                new Color(0.99f, 0.87f, 0.56f, 1.0f),
                true,
                0.16f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            TMP_Text headerStatus = CreateModWorldText(
                root.transform,
                "ArrivalMod_Status_TMP",
                new Vector3(0.0f, 0.752f, -0.034f),
                Quaternion.identity,
                new Vector2(1.06f, 0.050f),
                "Guest Check-In | Spawn Protection: OFF",
                0.24f,
                TextAlignmentOptions.Center,
                new Color(0.84f, 0.96f, 1.0f, 1.0f),
                true,
                0.13f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            GameObject guestPinRoot = new GameObject("GuestPinUnlock_Panel");
            guestPinRoot.transform.SetParent(root.transform, false);

            TMP_Text pinDisplay = CreateModWorldText(
                guestPinRoot.transform,
                "ArrivalMod_PinDisplay_TMP",
                new Vector3(0.0f, 0.220f, -0.034f),
                Quaternion.identity,
                new Vector2(1.06f, 0.050f),
                "STAFF PIN: [0] [0] [0] [0] - Tap D1+..D4+ then UNLOCK",
                0.22f,
                TextAlignmentOptions.Center,
                new Color(0.98f, 0.92f, 0.72f, 1.0f),
                true,
                0.11f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            string[] pinNames = new string[] { "PinBtn_D1", "PinBtn_D2", "PinBtn_D3", "PinBtn_D4", "PinBtn_Clear", "PinBtn_Unlock" };
            string[] pinLabels = new string[] { "D1+", "D2+", "D3+", "D4+", "CLR", "UNLOCK" };
            string[] pinPrompts = new string[] { "Increment PIN Digit 1", "Increment PIN Digit 2", "Increment PIN Digit 3", "Increment PIN Digit 4", "Clear PIN Entry", "Unlock Staff Access" };
            int[] pinCodes = new int[] { 26, 26, 26, 26, 22, 23 };
            int[] pinArgs = new int[] { 0, 1, 2, 3, 0, 0 };

            for (int i = 0; i < pinNames.Length; i++)
            {
                float x = -0.435f + i * 0.174f;
                TMP_Text unusedTmp;
                Renderer unusedRend;
                GameObject unusedOn;
                GameObject unusedOff;
                CreateModActionButton(
                    guestPinRoot.transform,
                    pinNames[i],
                    new Vector3(x, 0.125f, -0.036f),
                    new Vector3(0.160f, 0.072f, 0.028f),
                    pinLabels[i],
                    pinPrompts[i],
                    pinCodes[i],
                    pinArgs[i],
                    null,
                    i == 5 ? matPrimary : matSlate,
                    matBrass,
                    out unusedTmp,
                    out unusedRend,
                    false,
                    null,
                    null,
                    false,
                    out unusedOn,
                    out unusedOff);
            }

            GameObject staffRoot = new GameObject("StaffOnlyControls_Arrival");
            staffRoot.transform.SetParent(root.transform, false);

            TMP_Text[] rowLabels = new TMP_Text[6];
            Renderer[] rowHighlights = new Renderer[6];

            for (int r = 0; r < 6; r++)
            {
                float ry = 0.675f - r * 0.058f;
                GameObject unusedOn;
                GameObject unusedOff;
                CreateModActionButton(
                    staffRoot.transform,
                    "ArrivalRow_" + r,
                    new Vector3(-0.275f, ry, -0.036f),
                    new Vector3(0.490f, 0.050f, 0.024f),
                    "-",
                    "Select Player Row " + (r + 1),
                    VRVideoModerationManager.ACTION_SELECT_ROW,
                    r,
                    null,
                    matSlate,
                    matBrass,
                    out rowLabels[r],
                    out rowHighlights[r],
                    false,
                    null,
                    null,
                    false,
                    out unusedOn,
                    out unusedOff);
            }

            TMP_Text unusedT;
            Renderer unusedR;
            GameObject uOn;
            GameObject uOff;
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_PrevPage", new Vector3(-0.400f, 0.320f, -0.036f), new Vector3(0.235f, 0.052f, 0.024f), "Prev", "Previous Player Page", VRVideoModerationManager.ACTION_PAGE_PREV, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_NextPage", new Vector3(-0.150f, 0.320f, -0.036f), new Vector3(0.235f, 0.052f, 0.024f), "Next", "Next Player Page", VRVideoModerationManager.ACTION_PAGE_NEXT, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);

            GameObject spawnIndOn;
            GameObject spawnIndOff;
            GameObject panicIndOn;
            GameObject panicIndOff;

            CreateModActionButton(staffRoot.transform, "ArrivalBtn_Approve", new Vector3(0.155f, 0.680f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Approve", "Approve Selected Guest", VRVideoModerationManager.ACTION_APPROVE_SELECTED, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_ApproveAll", new Vector3(0.415f, 0.680f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Appr All", "Approve All Waiting Guests", VRVideoModerationManager.ACTION_APPROVE_ALL_WAITING, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_ReturnSpawn", new Vector3(0.155f, 0.624f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "To Spawn", "Return Selected To Spawn", VRVideoModerationManager.ACTION_RETURN_SELECTED_TO_SPAWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_StaffToggle", new Vector3(0.415f, 0.624f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Staff +/-", "Promote or Revoke Staff", VRVideoModerationManager.ACTION_PROMOTE_OR_REVOKE_SELECTED, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_SpawnProt", new Vector3(0.155f, 0.568f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Spawn Prot", "Toggle Spawn Protection", VRVideoModerationManager.ACTION_TOGGLE_SPAWN_PROTECTION, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matPrimary, false, out spawnIndOn, out spawnIndOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_Panic", new Vector3(0.415f, 0.568f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Panic Lock", "Trigger Panic Lockdown", VRVideoModerationManager.ACTION_TRIGGER_PANIC_LOCKDOWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, false, out panicIndOn, out panicIndOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_Release", new Vector3(0.155f, 0.512f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Release", "Release Panic Lockdown", VRVideoModerationManager.ACTION_RELEASE_PANIC_LOCKDOWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_Clipboard", new Vector3(0.415f, 0.512f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Clipboard", "Toggle Mod Clipboard", VRVideoModerationManager.ACTION_SUMMON_CLIPBOARD, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_BonkWarn", new Vector3(0.155f, 0.456f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Bonk Warn", "Comic BONK Warning (Selected Player)", VRVideoModerationManager.ACTION_WARN_BONK, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_BanThreat", new Vector3(0.415f, 0.456f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Ban Threat", "Comic BAN THREAT Animation (Selected Player)", VRVideoModerationManager.ACTION_WARN_BAN_THREAT, 0, null, matSecondary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_EditPerm", new Vector3(0.155f, 0.400f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Edit Perm", "Edit Selected Player Permissions (DJ / Staff / Lock)", VRVideoModerationManager.ACTION_CYCLE_SELECTED_PERMISSION, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "ArrivalBtn_TeleportTo", new Vector3(0.415f, 0.400f, -0.036f), new Vector3(0.245f, 0.048f, 0.028f), "Teleport To", "Teleport To Selected Player", VRVideoModerationManager.ACTION_TELEPORT_TO_SELECTED, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);

            TMP_Text modeSummary = CreateModWorldText(
                staffRoot.transform,
                "ArrivalMod_ModeSummary_TMP",
                new Vector3(0.285f, 0.312f, -0.034f),
                Quaternion.identity,
                new Vector2(0.50f, 0.055f),
                "Booth: STAFF ONLY | Pens: OPEN | Pickups: OPEN",
                0.20f,
                TextAlignmentOptions.Center,
                new Color(0.84f, 0.96f, 1.0f, 1.0f),
                true,
                0.10f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            staffRoot.SetActive(false);

            VRVideoModerationConsoleView view = root.AddUdonSharpComponent<VRVideoModerationConsoleView>();
            view.headerStatusText = headerStatus;
            view.rowLabels = rowLabels;
            view.rowHighlightRenderers = rowHighlights;
            view.pinDisplayText = pinDisplay;
            view.modeSummaryText = modeSummary;
            view.staffOnlyControlsRoot = staffRoot;
            view.guestPinPanelRoot = guestPinRoot;
            view.hideGuestPinWhenStaff = false;
            view.spawnProtIndOn = spawnIndOn;
            view.spawnProtIndOff = spawnIndOff;
            view.panicIndOn = panicIndOn;
            view.panicIndOff = panicIndOff;

            SyncAllUdonProxies(root);
            return root;
        }

        public static GameObject CreateModConsoleControlBoothPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            Material matWood = pbrMats["VRV_Mat_WalnutWood"];
            Material matDark = pbrMats["VRV_Mat_AnodizedDark"];
            Material matChassis = pbrMats["VRV_Mat_MatteChassis"];
            Material matSlate = pbrMats["VRV_Mat_AcousticGrille"];
            Material matBrass = pbrMats["VRV_Mat_SatinBrass"];
            Material matPrimary = pbrMats["VRV_Mat_EmissiveCyan"];
            Material matSecondary = pbrMats["VRV_Mat_EmissiveMagenta"];

            GameObject root = new GameObject("VRVideo_ModConsole_ControlBooth");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Control Booth Console");
            }

            BuildModKioskFrame(root.transform, 1.66f, 1.66f, 1.44f, 2.04f, matWood, matDark, matChassis, matBrass, matPrimary);

            CreateModWorldText(
                root.transform,
                "BoothMod_Title_TMP",
                new Vector3(0.0f, 2.15f, -0.052f),
                Quaternion.identity,
                new Vector2(1.56f, 0.11f),
                "HOST CONTROL BOOTH - SECURITY & MODERATION",
                0.50f,
                TextAlignmentOptions.Center,
                new Color(0.99f, 0.87f, 0.56f, 1.0f),
                true,
                0.24f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            TMP_Text headerStatus = CreateModWorldText(
                root.transform,
                "BoothMod_Status_TMP",
                new Vector3(0.0f, 2.02f, -0.052f),
                Quaternion.identity,
                new Vector2(1.56f, 0.08f),
                "Staff Console | Control Booth: STAFF ONLY",
                0.34f,
                TextAlignmentOptions.Center,
                new Color(0.84f, 0.96f, 1.0f, 1.0f),
                true,
                0.16f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            TMP_Text modeSummary = CreateModWorldText(
                root.transform,
                "BoothMod_ModeSummary_TMP",
                new Vector3(0.0f, 1.92f, -0.052f),
                Quaternion.identity,
                new Vector2(1.56f, 0.07f),
                "Spawn Prot: OFF | Pens: OPEN | Pickups: OPEN | Duck: OFF",
                0.28f,
                TextAlignmentOptions.Center,
                new Color(0.96f, 0.92f, 0.78f, 1.0f),
                true,
                0.14f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            GameObject staffRoot = new GameObject("StaffOnlyControls_ControlBooth");
            staffRoot.transform.SetParent(root.transform, false);

            TMP_Text[] rowLabels = new TMP_Text[6];
            Renderer[] rowHighlights = new Renderer[6];
            TMP_Text unusedT;
            Renderer unusedR;
            GameObject uOn;
            GameObject uOff;

            for (int r = 0; r < 6; r++)
            {
                float ry = 1.79f - r * 0.106f;
                CreateModActionButton(
                    staffRoot.transform,
                    "BoothRow_" + r,
                    new Vector3(-0.415f, ry, -0.060f),
                    new Vector3(0.73f, 0.090f, 0.036f),
                    "-",
                    "Select Player Row " + (r + 1),
                    VRVideoModerationManager.ACTION_SELECT_ROW,
                    r,
                    null,
                    matSlate,
                    matBrass,
                    out rowLabels[r],
                    out rowHighlights[r],
                    false,
                    null,
                    null,
                    false,
                    out uOn,
                    out uOff);
            }

            CreateModActionButton(staffRoot.transform, "BoothBtn_PrevPage", new Vector3(-0.600f, 1.145f, -0.060f), new Vector3(0.355f, 0.092f, 0.036f), "Prev Page", "Previous Player Page", VRVideoModerationManager.ACTION_PAGE_PREV, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_NextPage", new Vector3(-0.230f, 1.145f, -0.060f), new Vector3(0.355f, 0.092f, 0.036f), "Next Page", "Next Player Page", VRVideoModerationManager.ACTION_PAGE_NEXT, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);

            TMP_Text pinDisplay = CreateModWorldText(
                staffRoot.transform,
                "BoothMod_PinDisplay_TMP",
                new Vector3(-0.415f, 1.025f, -0.052f),
                Quaternion.identity,
                new Vector2(0.74f, 0.068f),
                "STAFF PIN: [0][0][0][0] (Not Set)",
                0.28f,
                TextAlignmentOptions.Center,
                new Color(0.98f, 0.90f, 0.64f, 1.0f),
                true,
                0.14f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            for (int d = 0; d < 4; d++)
            {
                float dx = -0.690f + d * 0.183f;
                CreateModActionButton(staffRoot.transform, "BoothPin_D" + (d + 1), new Vector3(dx, 0.915f, -0.060f), new Vector3(0.172f, 0.088f, 0.036f), "D" + (d + 1) + "+", "Increment PIN Digit " + (d + 1), VRVideoModerationManager.ACTION_PIN_INCREMENT_SLOT, d, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            }

            CreateModActionButton(staffRoot.transform, "BoothPin_Set", new Vector3(-0.660f, 0.790f, -0.060f), new Vector3(0.235f, 0.092f, 0.036f), "Set PIN", "Save 4-Digit Staff PIN (Lead Staff)", VRVideoModerationManager.ACTION_PIN_SET, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothPin_Clear", new Vector3(-0.415f, 0.790f, -0.060f), new Vector3(0.235f, 0.092f, 0.036f), "Clear PIN", "Clear Saved Staff PIN (Lead Staff)", VRVideoModerationManager.ACTION_PIN_CLEAR_SAVED, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_Clip", new Vector3(-0.170f, 0.790f, -0.060f), new Vector3(0.235f, 0.092f, 0.036f), "Clipboard", "Toggle Mod Clipboard", VRVideoModerationManager.ACTION_SUMMON_CLIPBOARD, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);

            GameObject spawnIndOn, spawnIndOff, boothIndOn, boothIndOff, pensIndOn, pensIndOff, pickupsIndOn, pickupsIndOff, duckIndOn, duckIndOff, panicIndOn, panicIndOff;

            CreateModActionButton(staffRoot.transform, "BoothBtn_Approve", new Vector3(0.215f, 1.795f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Approve", "Approve Selected Guest", VRVideoModerationManager.ACTION_APPROVE_SELECTED, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_ApproveAll", new Vector3(0.605f, 1.795f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Approve All", "Approve All Waiting Guests", VRVideoModerationManager.ACTION_APPROVE_ALL_WAITING, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_ReturnSpawn", new Vector3(0.215f, 1.670f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Return Spawn", "Return Selected Guest To Spawn", VRVideoModerationManager.ACTION_RETURN_SELECTED_TO_SPAWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_StaffToggle", new Vector3(0.605f, 1.670f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Staff +/-", "Promote or Revoke Staff (Lead)", VRVideoModerationManager.ACTION_PROMOTE_OR_REVOKE_SELECTED, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_SpawnProt", new Vector3(0.215f, 1.545f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Spawn Prot", "Toggle Arrival Spawn Protection", VRVideoModerationManager.ACTION_TOGGLE_SPAWN_PROTECTION, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matPrimary, false, out spawnIndOn, out spawnIndOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_BoothLock", new Vector3(0.605f, 1.545f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Booth Lock", "Toggle Control Booth Staff-Only", VRVideoModerationManager.ACTION_TOGGLE_BOOTH_STAFF_ONLY, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, true, out boothIndOn, out boothIndOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_LockPens", new Vector3(0.215f, 1.420f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Lock QvPens", "Lock or Unlock All QvPens", VRVideoModerationManager.ACTION_TOGGLE_PENS_LOCK, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, false, out pensIndOn, out pensIndOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_LockPickups", new Vector3(0.605f, 1.420f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Lock Pickups", "Lock or Unlock World Pickups", VRVideoModerationManager.ACTION_TOGGLE_PICKUPS_LOCK, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, false, out pickupsIndOn, out pickupsIndOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_ResetAll", new Vector3(0.215f, 1.295f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Reset Pickups", "Global Reset All Pickups", VRVideoModerationManager.ACTION_GLOBAL_RESET_PICKUPS, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_CrowdDuck", new Vector3(0.605f, 1.295f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Crowd Duck", "Toggle Crowd Voice Ducking", VRVideoModerationManager.ACTION_TOGGLE_CROWD_DUCKING, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matPrimary, false, out duckIndOn, out duckIndOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_CycleNotice", new Vector3(0.215f, 1.170f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Cycle Notice", "Cycle Mod Broadcast Message", VRVideoModerationManager.ACTION_CYCLE_BROADCAST, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_SendNotice", new Vector3(0.605f, 1.170f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Send Notice", "Broadcast Selected Mod Notice", VRVideoModerationManager.ACTION_SEND_BROADCAST, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_PanicLock", new Vector3(0.215f, 1.045f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Panic Lock", "1-Click Panic Lockdown", VRVideoModerationManager.ACTION_TRIGGER_PANIC_LOCKDOWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, false, out panicIndOn, out panicIndOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_ReleaseLock", new Vector3(0.605f, 1.045f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Release Lock", "Release Panic Lockdown", VRVideoModerationManager.ACTION_RELEASE_PANIC_LOCKDOWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_BonkWarn", new Vector3(0.215f, 0.920f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Bonk Warn", "Comic BONK Warning (Selected Player)", VRVideoModerationManager.ACTION_WARN_BONK, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_BanThreat", new Vector3(0.605f, 0.920f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Ban Threat", "Comic BAN THREAT Animation (Selected Player)", VRVideoModerationManager.ACTION_WARN_BAN_THREAT, 0, null, matSecondary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_EditPerm", new Vector3(0.215f, 0.795f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Edit Perm", "Edit Selected Player Permissions (DJ / Staff / Lock)", VRVideoModerationManager.ACTION_CYCLE_SELECTED_PERMISSION, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            CreateModActionButton(staffRoot.transform, "BoothBtn_TeleportTo", new Vector3(0.605f, 0.795f, -0.060f), new Vector3(0.37f, 0.096f, 0.036f), "Teleport To", "Teleport To Selected Player", VRVideoModerationManager.ACTION_TELEPORT_TO_SELECTED, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);

            VRVideoModerationConsoleView view = root.AddUdonSharpComponent<VRVideoModerationConsoleView>();
            view.headerStatusText = headerStatus;
            view.rowLabels = rowLabels;
            view.rowHighlightRenderers = rowHighlights;
            view.pinDisplayText = pinDisplay;
            view.modeSummaryText = modeSummary;
            view.staffOnlyControlsRoot = staffRoot;
            view.spawnProtIndOn = spawnIndOn;
            view.spawnProtIndOff = spawnIndOff;
            view.boothLockIndOn = boothIndOn;
            view.boothLockIndOff = boothIndOff;
            view.pensLockIndOn = pensIndOn;
            view.pensLockIndOff = pensIndOff;
            view.pickupsLockIndOn = pickupsIndOn;
            view.pickupsLockIndOff = pickupsIndOff;
            view.duckIndOn = duckIndOn;
            view.duckIndOff = duckIndOff;
            view.panicIndOn = panicIndOn;
            view.panicIndOff = panicIndOff;

            SyncAllUdonProxies(root);
            return root;
        }

        public static GameObject CreateModHandheldAndWristbandPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            Material matWood = pbrMats["VRV_Mat_WalnutWood"];
            Material matDark = pbrMats["VRV_Mat_AnodizedDark"];
            Material matChassis = pbrMats["VRV_Mat_MatteChassis"];
            Material matSlate = pbrMats["VRV_Mat_AcousticGrille"];
            Material matBrass = pbrMats["VRV_Mat_SatinBrass"];
            Material matPrimary = pbrMats["VRV_Mat_EmissiveCyan"];
            Material matSecondary = pbrMats["VRV_Mat_EmissiveMagenta"];

            GameObject root = new GameObject("VRVideo_Mod_HandheldAndWristband");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Handheld Clipboard & Wristband");
            }

            // 1. Grounded Clipboard Cradle Stand with non-solid toggle trigger
            GameObject cradle = new GameObject("Mod_ClipboardCradle");
            cradle.transform.SetParent(root.transform, false);
            AddModStyledBox(cradle.transform, "Cradle_Plinth", new Vector3(0.0f, 0.030f, 0.0f), new Vector3(0.42f, 0.060f, 0.34f), matDark, true, false);
            AddModStyledBox(cradle.transform, "Cradle_Post", new Vector3(0.0f, 0.500f, 0.02f), new Vector3(0.09f, 0.880f, 0.09f), matDark, false, false);
            AddModStyledBox(cradle.transform, "Cradle_Collar", new Vector3(0.0f, 0.080f, 0.02f), new Vector3(0.13f, 0.040f, 0.13f), matBrass, false, false);
            AddModStyledBox(cradle.transform, "Cradle_Shelf", new Vector3(0.0f, 0.945f, 0.0f), new Vector3(0.46f, 0.030f, 0.24f), matWood, false, false);
            AddModStyledBox(cradle.transform, "Cradle_BrassLip", new Vector3(0.0f, 0.968f, -0.105f), new Vector3(0.44f, 0.024f, 0.020f), matBrass, false, false);

            GameObject anchorGo = new GameObject("PortableClipboardHomeAnchor");
            anchorGo.transform.SetParent(cradle.transform, false);
            anchorGo.transform.localPosition = new Vector3(0.0f, 1.220f, -0.015f);
            anchorGo.transform.localRotation = Quaternion.Euler(-16.0f, 0.0f, 0.0f);

            GameObject cradleTriggerGo = new GameObject("Cradle_ToggleTrigger");
            cradleTriggerGo.transform.SetParent(cradle.transform, false);
            cradleTriggerGo.transform.localPosition = new Vector3(0.0f, 1.150f, 0.0f);
            BoxCollider cradleTriggerCol = cradleTriggerGo.AddComponent<BoxCollider>();
            cradleTriggerCol.isTrigger = true;
            cradleTriggerCol.center = Vector3.zero;
            cradleTriggerCol.size = new Vector3(0.48f, 0.56f, 0.36f);
            VRVideoModerationActionButton cradleBtn = cradleTriggerGo.AddUdonSharpComponent<VRVideoModerationActionButton>();
            cradleBtn.actionCode = VRVideoModerationManager.ACTION_TOGGLE_CLIPBOARD;
            cradleBtn.actionArg = 0;
            cradleBtn.promptText = "Toggle Mod Clipboard";
            cradleBtn.InteractionText = "Toggle Mod Clipboard";
            UdonBehaviour cradleBacking = UdonSharpEditorUtility.GetBackingUdonBehaviour(cradleBtn);
            if (cradleBacking != null)
            {
                cradleBacking.interactText = "Toggle Mod Clipboard";
                cradleBacking.proximity = 2.5f;
                EditorUtility.SetDirty(cradleBacking);
            }

            // 2. Local Non-Synced VRCPickup Portable Mod Clipboard (0 VRCObjectSync -> up to 16 simultaneous Mods!)
            GameObject clipboardGo = new GameObject("Mod_PortableClipboard");
            clipboardGo.transform.SetParent(root.transform, false);
            clipboardGo.transform.position = anchorGo.transform.position;
            clipboardGo.transform.rotation = anchorGo.transform.rotation;

            Rigidbody rb = clipboardGo.AddComponent<Rigidbody>();
            rb.isKinematic = true;
            rb.useGravity = false;

            BoxCollider gripCol = clipboardGo.AddComponent<BoxCollider>();
            gripCol.isTrigger = false;
            gripCol.center = new Vector3(0.0f, 0.01f, 0.018f);
            gripCol.size = new Vector3(0.40f, 0.50f, 0.022f);

            VRCPickup clipboardPickup = clipboardGo.AddComponent<VRCPickup>();
            clipboardPickup.pickupable = true;
            clipboardPickup.AutoHold = VRC_Pickup.AutoHoldMode.Yes;
            clipboardPickup.orientation = VRC_Pickup.PickupOrientation.Any;
            clipboardPickup.InteractionText = "Pick Up Staff Mod Clipboard";

            AddModStyledBox(clipboardGo.transform, "Board_Wood", new Vector3(0.0f, 0.0f, 0.012f), new Vector3(0.40f, 0.50f, 0.020f), matWood, false, false);
            AddModStyledBox(clipboardGo.transform, "Board_Face", new Vector3(0.0f, -0.012f, 0.000f), new Vector3(0.37f, 0.44f, 0.014f), matChassis, false, false);
            AddModStyledBox(clipboardGo.transform, "Board_BrassClip", new Vector3(0.0f, 0.232f, -0.004f), new Vector3(0.14f, 0.044f, 0.026f), matBrass, false, false);

            CreateModWorldText(clipboardGo.transform, "Clip_Title_TMP", new Vector3(0.0f, 0.194f, -0.016f), Quaternion.identity, new Vector2(0.35f, 0.032f), "STAFF MOD CLIPBOARD", 0.15f, TextAlignmentOptions.Center, new Color(0.99f, 0.87f, 0.56f, 1.0f), true, 0.08f, FontStyles.Bold, false, TextOverflowModes.Ellipsis);
            TMP_Text clipHeader = CreateModWorldText(clipboardGo.transform, "Clip_Status_TMP", new Vector3(0.0f, 0.154f, -0.016f), Quaternion.identity, new Vector2(0.35f, 0.036f), "Staff Mobile Control", 0.12f, TextAlignmentOptions.Center, new Color(0.84f, 0.96f, 1.0f, 1.0f), true, 0.07f, FontStyles.Bold, false, TextOverflowModes.Ellipsis);
            TMP_Text clipPlayerList = CreateModWorldText(clipboardGo.transform, "Clip_Player_TMP", new Vector3(0.0f, 0.106f, -0.016f), Quaternion.identity, new Vector2(0.35f, 0.046f), "Selected: None", 0.12f, TextAlignmentOptions.Center, new Color(0.98f, 0.96f, 0.90f, 1.0f), true, 0.07f, FontStyles.Bold, true, TextOverflowModes.Ellipsis);
            TMP_Text clipModeSummary = CreateModWorldText(clipboardGo.transform, "Clip_Summary_TMP", new Vector3(0.0f, 0.062f, -0.016f), Quaternion.identity, new Vector2(0.35f, 0.032f), "Spawn:OFF | Pens:OPEN | Duck:OFF", 0.10f, TextAlignmentOptions.Center, new Color(0.96f, 0.90f, 0.72f, 1.0f), true, 0.06f, FontStyles.Bold, false, TextOverflowModes.Ellipsis);

            TMP_Text unusedT;
            Renderer unusedR;
            GameObject uOn, uOff, spawnIndOn, spawnIndOff, pensIndOn, pensIndOff, duckIndOn, duckIndOff, panicIndOn, panicIndOff;

            GameObject clipCanvasObj = CreateVrcUiCanvasOverlay(
                clipboardGo.transform,
                "Clipboard_UICanvas",
                new Vector3(0.0f, 0.0f, -0.0285f),
                Quaternion.identity,
                new Vector2(370.0f, 520.0f));

            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_PrevPlr", new Vector3(-0.092f, 0.022f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Prev Plr", "Previous Player", VRVideoModerationManager.ACTION_SELECT_PREV_PLAYER, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_NextPlr", new Vector3(0.092f, 0.022f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Next Plr", "Next Player", VRVideoModerationManager.ACTION_SELECT_NEXT_PLAYER, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_Approve", new Vector3(-0.092f, -0.023f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Approve", "Approve Selected Guest", VRVideoModerationManager.ACTION_APPROVE_SELECTED, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_ToSpawn", new Vector3(0.092f, -0.023f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "To Spawn", "Return Guest To Spawn", VRVideoModerationManager.ACTION_RETURN_SELECTED_TO_SPAWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_SpawnProt", new Vector3(-0.092f, -0.068f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Spawn Prot", "Toggle Spawn Protection", VRVideoModerationManager.ACTION_TOGGLE_SPAWN_PROTECTION, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matPrimary, false, out spawnIndOn, out spawnIndOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_LockPens", new Vector3(0.092f, -0.068f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Lock Pens", "Toggle QvPens Lock", VRVideoModerationManager.ACTION_TOGGLE_PENS_LOCK, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, false, out pensIndOn, out pensIndOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_CrowdDuck", new Vector3(-0.092f, -0.113f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Crowd Duck", "Toggle Crowd Ducking", VRVideoModerationManager.ACTION_TOGGLE_CROWD_DUCKING, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matPrimary, false, out duckIndOn, out duckIndOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_Panic", new Vector3(0.092f, -0.113f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Panic Lock", "Trigger Panic Lockdown", VRVideoModerationManager.ACTION_TRIGGER_PANIC_LOCKDOWN, 0, null, matSlate, matBrass, out unusedT, out unusedR, true, matDark, matSecondary, false, out panicIndOn, out panicIndOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_BonkWarn", new Vector3(-0.092f, -0.158f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Bonk Warn", "Comic BONK Warning (Selected Player)", VRVideoModerationManager.ACTION_WARN_BONK, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_BanThreat", new Vector3(0.092f, -0.158f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Ban Threat", "Comic BAN THREAT Animation (Selected Player)", VRVideoModerationManager.ACTION_WARN_BAN_THREAT, 0, null, matSecondary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_EditPerm", new Vector3(-0.092f, -0.203f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Edit Perm", "Edit Selected Player Permissions (DJ / Staff / Lock)", VRVideoModerationManager.ACTION_CYCLE_SELECTED_PERMISSION, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_TeleportTo", new Vector3(0.092f, -0.203f, -0.018f), new Vector3(0.170f, 0.038f, 0.018f), "Teleport To", "Teleport To Selected Player", VRVideoModerationManager.ACTION_TELEPORT_TO_SELECTED, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_WristFit", new Vector3(-0.132f, 0.230f, -0.008f), new Vector3(0.096f, 0.024f, 0.018f), "Wrist Fit", "Cycle Staff Wristband Fit Size", VRVideoModerationManager.ACTION_CYCLE_WRISTBAND_FIT, 0, null, matPrimary, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);
            AddClipboardActionButton(clipboardGo.transform, clipCanvasObj.transform, "ClipBtn_Hide", new Vector3(0.132f, 0.230f, -0.008f), new Vector3(0.088f, 0.024f, 0.018f), "Hide", "Stow / Hide Mod Clipboard", VRVideoModerationManager.ACTION_STOW_CLIPBOARD, 0, null, matSlate, matBrass, out unusedT, out unusedR, false, null, null, false, out uOn, out uOff);

            VRVideoModerationConsoleView clipView = clipboardGo.AddUdonSharpComponent<VRVideoModerationConsoleView>();
            clipView.headerStatusText = clipHeader;
            clipView.playerListText = clipPlayerList;
            clipView.modeSummaryText = clipModeSummary;
            clipView.spawnProtIndOn = spawnIndOn;
            clipView.spawnProtIndOff = spawnIndOff;
            clipView.pensLockIndOn = pensIndOn;
            clipView.pensLockIndOff = pensIndOff;
            clipView.duckIndOn = duckIndOn;
            clipView.duckIndOff = duckIndOff;
            clipView.panicIndOn = panicIndOn;
            clipView.panicIndOff = panicIndOff;

            clipboardGo.SetActive(false);

            // 3. Active-Controller / Inactive-Visual Staff Wristband (Post-IK LateUpdate + KeyCode.M, Sculpted 24-Segment Blender Cuff)
            VenueBrandingAssetBundle wristBrandAssets = EnsureVenueBrandingAssets(dir);

            GameObject wristCtrlGo = new GameObject("Mod_StaffWristbandController");
            wristCtrlGo.transform.SetParent(root.transform, false);

            GameObject wristVisual = new GameObject("Mod_StaffWristband_Visual");
            wristVisual.transform.SetParent(wristCtrlGo.transform, false);
            wristVisual.transform.localPosition = new Vector3(0.0f, -20.0f, 0.0f);

            // Smooth 24-segment ergonomic sculpted cuff + beveled brass watch bezel + obsidian face + tactile crown
            GameObject cuffModel = InstantiateModelWithSharedPbr(
                "VRV_Mod_StaffWristband", wristVisual.transform, Vector3.zero, Vector3.zero, dir, false);
            ConfigureSculptedEmissiveShadows(cuffModel, true);

            List<Renderer> wristAccentRenderers = new List<Renderer>(2);
            Renderer[] cuffRends = cuffModel.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < cuffRends.Length; i++)
            {
                if (cuffRends[i] != null && cuffRends[i].gameObject.name.StartsWith("WristAccent", StringComparison.OrdinalIgnoreCase))
                {
                    wristAccentRenderers.Add(cuffRends[i]);
                }
            }

            // Crisp Group Logo micro-plate seated flush on the watch glass face (+Y outward normal, top at Y=0.0755m)
            Renderer badgeLogoRend = CreateBrandingSurfaceQuad(
                wristVisual.transform,
                "Badge_GroupLogo",
                new Vector3(-0.018f, 0.0762f, -0.0115f),
                Quaternion.Euler(90.0f, 0.0f, 0.0f),
                new Vector2(0.011f, 0.011f),
                wristBrandAssets.BrandingSurfaceMat);

            // TMP front faces -Z; +90 deg X rotates -Z to +Y outward from forearm!
            // Zero margin + fontSizeMin=0.008f + TextOverflowModes.Overflow permanently eliminates "M..." truncation.
            TMP_Text badgeModTmp = CreateModWorldText(
                wristVisual.transform,
                "Badge_MOD_TMP",
                new Vector3(0.0f, 0.0772f, 0.004f),
                Quaternion.Euler(90.0f, 0.0f, 0.0f),
                new Vector2(0.052f, 0.020f),
                "MOD",
                0.075f,
                TextAlignmentOptions.Center,
                new Color(1.00f, 0.88f, 0.48f, 1.0f),
                true,
                0.008f,
                FontStyles.Bold,
                false,
                TextOverflowModes.Overflow);
            if (badgeModTmp != null)
            {
                badgeModTmp.margin = Vector4.zero;
            }

            GameObject ledOpen = AddModStyledBox(wristVisual.transform, "WristLed_Open", new Vector3(0.007f, 0.0765f, -0.0115f), new Vector3(0.032f, 0.003f, 0.004f), matPrimary, false, false);
            DisableShadows(ledOpen);
            ledOpen.SetActive(false);

            GameObject ledStowed = AddModStyledBox(wristVisual.transform, "WristLed_Stowed", new Vector3(0.007f, 0.0765f, -0.0115f), new Vector3(0.032f, 0.003f, 0.004f), matBrass, false, false);
            DisableShadows(ledStowed);
            ledStowed.SetActive(true);

            GameObject ledArmed = AddModStyledBox(wristVisual.transform, "WristLed_Armed", new Vector3(0.0f, 0.0774f, 0.0155f), new Vector3(0.042f, 0.004f, 0.004f), matPrimary, false, false);
            DisableShadows(ledArmed);
            ledArmed.SetActive(false);

            GameObject interactZone = new GameObject("Wristband_InteractZone");
            interactZone.transform.SetParent(wristVisual.transform, false);
            VRVideoModerationActionButton wristBtn = interactZone.AddUdonSharpComponent<VRVideoModerationActionButton>();
            wristBtn.actionCode = VRVideoModerationManager.ACTION_TOGGLE_CLIPBOARD;
            wristBtn.actionArg = 0;
            wristBtn.promptText = "Toggle Mod Clipboard (Wristband)";
            wristBtn.InteractionText = "Toggle Mod Clipboard (Wristband)";

            GameObject wristUiCanvas = CreateVrcUiCanvasOverlay(
                wristVisual.transform,
                "Wristband_UICanvas",
                new Vector3(0.0f, 0.0785f, 0.0f),
                Quaternion.Euler(90.0f, 0.0f, 0.0f),
                new Vector2(64.0f, 46.0f));
            wristUiCanvas.SetActive(false);

            wristVisual.SetActive(false);

            VRVideoStaffWristbandTracker tracker = wristCtrlGo.AddUdonSharpComponent<VRVideoStaffWristbandTracker>();
            tracker.wristbandVisualRoot = wristVisual;
            tracker.wristbandFollowTransform = wristVisual.transform;
            tracker.ledOpenIndicator = ledOpen;
            tracker.ledStowedIndicator = ledStowed;
            tracker.ledArmedIndicator = ledArmed;
            tracker.wristbandInteractRoot = wristUiCanvas;
            tracker.badgeLabelText = badgeModTmp;
            tracker.logoBadgeRenderers = badgeLogoRend != null ? new Renderer[] { badgeLogoRend } : new Renderer[0];
            tracker.brandAccentRenderers = wristAccentRenderers.ToArray();
            tracker.desktopToggleKey = KeyCode.M;
            tracker.requireDoubleTapInVr = true;
            tracker.doubleTapWindowSeconds = 2.0f;
            tracker.toggleCooldownSeconds = 0.85f;

            CreateVrcUiActionHitButton(
                wristUiCanvas.transform,
                "Wristband_ToggleBtn",
                Vector2.zero,
                new Vector2(64.0f, 46.0f),
                tracker,
                "OnWristbandButtonPressed",
                new Color(0.10f, 0.65f, 0.90f, 0.06f),
                new Color(0.16f, 0.82f, 1.00f, 0.34f));

            SyncAllUdonProxies(root);
            return root;
        }

        public static GameObject CreateModComicWarningRigPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            ClubLightshowAssetBundle lightAssets = EnsureClubLightshowAssets(dir);

            Material matDark = pbrMats["VRV_Mat_AnodizedDark"];
            Material matChassis = pbrMats["VRV_Mat_MatteChassis"];
            Material matBrass = pbrMats["VRV_Mat_SatinBrass"];
            Material matFx = AssetDatabase.GetBuiltinExtraResource<Material>("Default-ParticleSystem.mat");
            if (matFx == null) matFx = AssetDatabase.GetBuiltinExtraResource<Material>("Default-Particle.mat");
            if (matFx == null) matFx = pbrMats["VRV_Mat_EmissiveCyan"];

            GameObject fbxPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(PackageModerationModelsDir + "/PROP_Mod_ComicHammers.fbx");
            AudioClip bonkClip = AssetDatabase.LoadAssetAtPath<AudioClip>(PackageModerationAudioDir + "/SFX_Mod_BonkWarn.wav");
            AudioClip banClip = AssetDatabase.LoadAssetAtPath<AudioClip>(PackageModerationAudioDir + "/SFX_Mod_BanThreat.wav");

            GameObject root = new GameObject("VRVideo_Mod_ComicWarningRig");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Comic Warning Rig");
            }

            // Active empty parent so Udon Start() runs cleanly while visual child starts inactive (0 idle tris!)
            GameObject controllerGo = new GameObject("Mod_WarningController");
            controllerGo.transform.SetParent(root.transform, false);

            GameObject rigGo = new GameObject("Mod_WarningRig");
            rigGo.transform.SetParent(controllerGo.transform, false);
            rigGo.transform.position = new Vector3(0.0f, -20.0f, 0.0f);

            List<Renderer> crimsonPulse = new List<Renderer>(4);

            // Tier 1: BONK WARN (BonkMalletPivot at Z=-0.42f so +28 deg X-pitch strikes head center!)
            GameObject tier1Root = new GameObject("Tier1_BonkRoot");
            tier1Root.transform.SetParent(rigGo.transform, false);

            GameObject bonkPivot = new GameObject("BonkMalletPivot");
            bonkPivot.transform.SetParent(tier1Root.transform, false);
            bonkPivot.transform.localPosition = new Vector3(0.0f, 0.25f, -0.42f);
            MountModComicSubmesh(fbxPrefab, bonkPivot.transform, "Comic_BonkMallet", pbrMats);

            GameObject starCrownPivot = new GameObject("StarCrownPivot");
            starCrownPivot.transform.SetParent(tier1Root.transform, false);
            starCrownPivot.transform.localPosition = new Vector3(0.0f, 0.08f, 0.0f);
            MountModComicSubmesh(fbxPrefab, starCrownPivot.transform, "Comic_StarCrown", pbrMats);

            ParticleSystem bonkStars = CreateModBurstVfx(
                tier1Root.transform,
                "Particles_BonkStars",
                new Vector3(0.0f, 0.14f, 0.0f),
                24,
                18,
                new Color(1.00f, 0.86f, 0.26f, 0.95f),
                new Color(1.00f, 0.96f, 0.62f, 1.00f),
                1.4f,
                2.8f,
                0.10f,
                0.22f,
                matFx);

            // Tier 2: BAN THREAT (BanHammerPivot at Z=-0.56f so +32 deg X-pitch slams head center!)
            GameObject tier2Root = new GameObject("Tier2_BanRoot");
            tier2Root.transform.SetParent(rigGo.transform, false);

            GameObject banHammerPivot = new GameObject("BanHammerPivot");
            banHammerPivot.transform.SetParent(tier2Root.transform, false);
            banHammerPivot.transform.localPosition = new Vector3(0.0f, 0.32f, -0.56f);
            Renderer banHammerRend = MountModComicSubmesh(fbxPrefab, banHammerPivot.transform, "Comic_BanHammer", pbrMats);
            if (banHammerRend != null) crimsonPulse.Add(banHammerRend);

            GameObject alarmHaloPivot = new GameObject("AlarmHaloPivot");
            alarmHaloPivot.transform.SetParent(tier2Root.transform, false);
            alarmHaloPivot.transform.localPosition = new Vector3(0.0f, 0.12f, 0.0f);
            Renderer alarmHaloRend = MountModComicSubmesh(fbxPrefab, alarmHaloPivot.transform, "Comic_AlarmHalo", pbrMats);
            if (alarmHaloRend != null) crimsonPulse.Add(alarmHaloRend);

            // Unlit Crimson Spotlight Cone reusing VRV_Light_VolumetricCone.fbx + VRV_Mat_ClubLightBeam.mat (+0 mats!)
            Dictionary<string, Material> coneOverrides = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            coneOverrides["VRV_Mat_EmissiveCyan"] = lightAssets.BeamMat;
            GameObject banBeamGo = InstantiateModelWithSharedPbr(
                "VRV_Light_VolumetricCone",
                tier2Root.transform,
                new Vector3(0.0f, 1.35f, 0.0f),
                new Vector3(-90.0f, 0.0f, 0.0f),
                dir,
                false,
                coneOverrides);
            banBeamGo.name = "BanBeamCone";
            banBeamGo.transform.localScale = new Vector3(0.55f, 0.55f, 0.85f);
            Renderer[] coneRends = banBeamGo.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < coneRends.Length; i++)
            {
                coneRends[i].shadowCastingMode = ShadowCastingMode.Off;
                coneRends[i].receiveShadows = false;
                crimsonPulse.Add(coneRends[i]);
            }

            ParticleSystem banSparks = CreateModBurstVfx(
                tier2Root.transform,
                "Particles_BanSparks",
                new Vector3(0.0f, 0.18f, 0.0f),
                28,
                24,
                new Color(1.00f, 0.16f, 0.12f, 0.95f),
                new Color(1.00f, 0.72f, 0.18f, 1.00f),
                1.8f,
                3.6f,
                0.10f,
                0.24f,
                matFx);

            // Billboard Plaque (front TMP faces local -Z)
            GameObject plaqueRoot = new GameObject("BillboardPlaqueRoot");
            plaqueRoot.transform.SetParent(rigGo.transform, false);
            plaqueRoot.transform.localPosition = new Vector3(0.0f, 1.92f, 0.0f);

            GameObject rimGo = AddModStyledBox(plaqueRoot.transform, "Plaque_GlowRim", new Vector3(0.0f, 0.0f, 0.008f), new Vector3(1.34f, 0.44f, 0.028f), pbrMats["VRV_Mat_EmissiveCyan"], false, false);
            DisableShadows(rimGo);
            Renderer plaqueFrameRend = rimGo != null ? rimGo.GetComponent<Renderer>() : null;
            AddModStyledBox(plaqueRoot.transform, "Plaque_Back", new Vector3(0.0f, 0.0f, 0.016f), new Vector3(1.30f, 0.40f, 0.024f), matDark, false, false);
            AddModStyledBox(plaqueRoot.transform, "Plaque_Face", new Vector3(0.0f, 0.0f, 0.000f), new Vector3(1.26f, 0.36f, 0.036f), matChassis, false, false);

            TMP_Text plaqueTitle = CreateModWorldText(plaqueRoot.transform, "Plaque_Title_TMP", new Vector3(0.0f, 0.075f, -0.024f), Quaternion.identity, new Vector2(1.18f, 0.15f), "BONK! - STAFF WARNING", 0.76f, TextAlignmentOptions.Center, new Color(1.00f, 0.86f, 0.26f, 1.0f), true, 0.26f, FontStyles.Bold, false, TextOverflowModes.Ellipsis);
            TMP_Text plaqueSub = CreateModWorldText(plaqueRoot.transform, "Plaque_Sub_TMP", new Vector3(0.0f, -0.072f, -0.024f), Quaternion.identity, new Vector2(1.18f, 0.14f), "Please Follow World Rules!", 0.56f, TextAlignmentOptions.Center, new Color(0.98f, 0.96f, 0.92f, 1.0f), true, 0.20f, FontStyles.Bold, false, TextOverflowModes.Ellipsis);

            GameObject audioGo = new GameObject("WarningAudio3D");
            audioGo.transform.SetParent(rigGo.transform, false);
            AudioSource warningAudio = audioGo.AddComponent<AudioSource>();
            warningAudio.playOnAwake = false;
            warningAudio.loop = false;
            warningAudio.spatialBlend = 1.0f;
            warningAudio.minDistance = 4.0f;
            warningAudio.maxDistance = 28.0f;
            warningAudio.rolloffMode = AudioRolloffMode.Logarithmic;
            warningAudio.volume = 0.85f;
            if (bonkClip != null) warningAudio.clip = bonkClip;

            rigGo.SetActive(false);

            VRVideoModerationWarningAnimator anim = controllerGo.AddUdonSharpComponent<VRVideoModerationWarningAnimator>();
            anim.warningRigRoot = rigGo;
            anim.tier1BonkRoot = tier1Root;
            anim.bonkMalletPivot = bonkPivot.transform;
            anim.starCrownPivot = starCrownPivot.transform;
            anim.bonkStarsVfx = bonkStars;
            anim.tier2BanRoot = tier2Root;
            anim.banHammerPivot = banHammerPivot.transform;
            anim.alarmHaloPivot = alarmHaloPivot.transform;
            anim.banBeamCone = banBeamGo.transform;
            anim.banSparksVfx = banSparks;
            anim.crimsonPulseRenderers = crimsonPulse.ToArray();
            anim.billboardPlaqueRoot = plaqueRoot.transform;
            anim.plaqueTitleText = plaqueTitle;
            anim.plaqueSubText = plaqueSub;
            anim.plaqueFrameRenderer = plaqueFrameRend;
            anim.warningAudio3D = warningAudio;
            anim.bonkSfxClip = bonkClip;
            anim.banThreatSfxClip = banClip;

            SyncAllUdonProxies(root);
            return root;
        }

        public static GameObject CreateModStaffBarrierAndBannerPrefabObject(string assetsDir, bool registerUndo = false)
        {
            string dir = string.IsNullOrEmpty(assetsDir) ? GeneratedAssetsDir : assetsDir;
            Dictionary<string, Material> pbrMats = EnsureSharedPbrMaterials(dir);
            Material matDark = pbrMats["VRV_Mat_AnodizedDark"];
            Material matChassis = pbrMats["VRV_Mat_MatteChassis"];
            Material matBrass = pbrMats["VRV_Mat_SatinBrass"];
            Material matGlass = pbrMats["VRV_Mat_DarkGlass"];

            GameObject root = new GameObject("VRVideo_Mod_StaffBarrier_And_Banner");
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Staff Barrier & Broadcast Banner");
            }

            // 1. Retractable Spawn Gate Barrier (starts SetActive(false)!)
            GameObject spawnGate = BuildModBarrierDoor(root.transform, "SpawnGate_Barrier", new Vector3(0.0f, 0.0f, -2.5f), 3.20f, 2.80f, "CHECK-IN REQUIRED\nPLEASE WAIT FOR STAFF", matDark, matChassis, matBrass, matGlass);
            spawnGate.SetActive(false);

            // 2. Host Control Booth Staff Barrier Door
            BuildModBarrierDoor(root.transform, "ControlBooth_StaffBarrier", new Vector3(0.0f, 0.0f, 2.5f), 3.20f, 2.80f, "STAFF ONLY - HOST CONTROL BOOTH", matDark, matChassis, matBrass, matGlass);

            // 3. Scalable Trigger Bounds Volumes (Gizmo-resizable in Scene!)
            GameObject spawnBoxGo = new GameObject("SpawnSafeZone_Box");
            spawnBoxGo.transform.SetParent(root.transform, false);
            spawnBoxGo.transform.localPosition = new Vector3(0.0f, 0.0f, -5.0f);
            BoxCollider spawnBox = spawnBoxGo.AddComponent<BoxCollider>();
            spawnBox.isTrigger = true;
            spawnBox.center = new Vector3(0.0f, 2.0f, 0.0f);
            spawnBox.size = new Vector3(10.0f, 4.0f, 6.0f);

            GameObject boothBoxGo = new GameObject("ControlBooth_Box");
            boothBoxGo.transform.SetParent(root.transform, false);
            boothBoxGo.transform.localPosition = new Vector3(0.0f, 0.0f, 5.5f);
            BoxCollider boothBox = boothBoxGo.AddComponent<BoxCollider>();
            boothBox.isTrigger = true;
            boothBox.center = new Vector3(0.0f, 2.0f, 0.0f);
            boothBox.size = new Vector3(6.0f, 4.0f, 5.5f);

            // 4. Overhead Broadcast / Creator Lockdown Banner (starts SetActive(false) -> 0 idle tris!)
            GameObject banner = new GameObject("Mod_BroadcastBanner");
            banner.transform.SetParent(root.transform, false);
            banner.transform.localPosition = new Vector3(0.0f, 3.20f, 0.0f);
            AddModStyledBox(banner.transform, "Banner_Housing", new Vector3(0.0f, 0.0f, 0.025f), new Vector3(3.54f, 0.74f, 0.050f), matDark, false, false);
            AddModStyledBox(banner.transform, "Banner_BrassRim", new Vector3(0.0f, 0.0f, 0.010f), new Vector3(3.46f, 0.67f, 0.036f), matBrass, false, false);
            AddModStyledBox(banner.transform, "Banner_Face", new Vector3(0.0f, 0.0f, 0.002f), new Vector3(3.40f, 0.62f, 0.032f), matChassis, false, false);

            CreateModWorldText(
                banner.transform,
                "ModBanner_TMP",
                new Vector3(0.0f, 0.0f, -0.026f),
                Quaternion.identity,
                new Vector2(3.22f, 0.50f),
                "VR-VIDEO - STAFF NOTICE",
                0.78f,
                TextAlignmentOptions.Center,
                new Color(1.0f, 0.90f, 0.56f, 1.0f),
                true,
                0.28f,
                FontStyles.Bold,
                true,
                TextOverflowModes.Ellipsis);

            banner.SetActive(false);

            return root;
        }

        // ---- 1-Click Auto-Attach Scene Wiring for Moderation Suite ----

        private void CreateCompleteModerationSuiteInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            VRVideoModerationManager modMgr = EnsureSceneModerationManager(_targetCore);

            GameObject desk = InstantiatePackagePrefabOrFallback("VRVideo_ModConsole_CheckInDesk", () => CreateModConsoleCheckInDeskPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(desk, "Create Check-In Desk Console");
            desk.transform.position = new Vector3(-2.6f, 0.0f, -2.0f);

            GameObject booth = InstantiatePackagePrefabOrFallback("VRVideo_ModConsole_ControlBooth", () => CreateModConsoleControlBoothPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(booth, "Create Control Booth Console");
            booth.transform.position = new Vector3(2.8f, 0.0f, 1.8f);

            GameObject handheld = InstantiatePackagePrefabOrFallback("VRVideo_Mod_HandheldAndWristband", () => CreateModHandheldAndWristbandPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(handheld, "Create Handheld Clipboard & Wristband");
            handheld.transform.position = new Vector3(-3.8f, 0.0f, -2.0f);

            GameObject warnRig = InstantiatePackagePrefabOrFallback("VRVideo_Mod_ComicWarningRig", () => CreateModComicWarningRigPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(warnRig, "Create Comic Warning Rig");
            warnRig.transform.position = Vector3.zero;

            GameObject barrier = InstantiatePackagePrefabOrFallback("VRVideo_Mod_StaffBarrier_And_Banner", () => CreateModStaffBarrierAndBannerPrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(barrier, "Create Staff Barrier & Banner");
            barrier.transform.position = new Vector3(0.0f, 0.0f, 3.0f);

            AutoWireSceneModerationSubsystems(modMgr);
            if (_targetCore != null)
            {
                AttachModerationManagerToCore(modMgr, _targetCore);
            }

            Selection.activeGameObject = modMgr.gameObject;
            _lastStatus = "Spawned complete 6-piece Moderation Suite and 1-Click Auto-Attached to " +
                (_targetCore != null ? _targetCore.gameObject.name : "scene") + ".";
        }

        private void CreateModerationCoreInScene()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject obj = InstantiatePackagePrefabOrFallback("VRVideo_Moderation_Core", () => CreateModerationCorePrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(obj, "Create Moderation Core");
            obj.transform.position = new Vector3(-3.0f, 0.0f, 0.0f);
            VRVideoModerationManager modMgr = obj.GetComponentInChildren<VRVideoModerationManager>(true);
            if (modMgr != null)
            {
                AutoWireSceneModerationSubsystems(modMgr);
                if (_targetCore != null) AttachModerationManagerToCore(modMgr, _targetCore);
            }
            Selection.activeGameObject = obj;
            _lastStatus = "Created VRVideo_Moderation_Core and auto-attached to scene.";
        }

        private void CreateModConsoleCheckInDeskInScene()
        {
            SpawnAndAttachModerationAddonInScene("VRVideo_ModConsole_CheckInDesk", () => CreateModConsoleCheckInDeskPrefabObject(GeneratedAssetsDir, false), new Vector3(-2.4f, 0.0f, -1.8f));
        }

        private void CreateModConsoleControlBoothInScene()
        {
            SpawnAndAttachModerationAddonInScene("VRVideo_ModConsole_ControlBooth", () => CreateModConsoleControlBoothPrefabObject(GeneratedAssetsDir, false), new Vector3(2.8f, 0.0f, 1.8f));
        }

        private void CreateModHandheldAndWristbandInScene()
        {
            SpawnAndAttachModerationAddonInScene("VRVideo_Mod_HandheldAndWristband", () => CreateModHandheldAndWristbandPrefabObject(GeneratedAssetsDir, false), new Vector3(-3.6f, 0.0f, -1.8f));
        }

        private void CreateModComicWarningRigInScene()
        {
            SpawnAndAttachModerationAddonInScene("VRVideo_Mod_ComicWarningRig", () => CreateModComicWarningRigPrefabObject(GeneratedAssetsDir, false), Vector3.zero);
        }

        private void CreateModStaffBarrierAndBannerInScene()
        {
            SpawnAndAttachModerationAddonInScene("VRVideo_Mod_StaffBarrier_And_Banner", () => CreateModStaffBarrierAndBannerPrefabObject(GeneratedAssetsDir, false), new Vector3(0.0f, 0.0f, 3.0f));
        }

        private void SpawnAndAttachModerationAddonInScene(string prefabName, Func<GameObject> fallbackFactory, Vector3 spawnPos)
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            GameObject addon = InstantiatePackagePrefabOrFallback(prefabName, fallbackFactory);
            Undo.RegisterCreatedObjectUndo(addon, "Create " + prefabName);
            addon.transform.position = spawnPos;

            VRVideoModerationManager modMgr = EnsureSceneModerationManager(_targetCore);
            AutoWireSceneModerationSubsystems(modMgr);
            if (_targetCore != null)
            {
                AttachModerationManagerToCore(modMgr, _targetCore);
            }

            Selection.activeGameObject = addon;
            _lastStatus = "Created " + prefabName + " and auto-attached to " + modMgr.gameObject.name +
                (_targetCore != null ? (" -> " + _targetCore.gameObject.name + ".") : ".");
        }

        private void AutoAttachSceneModerationButtonClicked()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            VRVideoModerationManager modMgr = FindObjectOfType<VRVideoModerationManager>(true);
            if (modMgr == null)
            {
                modMgr = EnsureSceneModerationManager(_targetCore);
            }

            AutoWireSceneModerationSubsystems(modMgr);
            if (_targetCore != null)
            {
                AttachModerationManagerToCore(modMgr, _targetCore);
            }
            _lastStatus = "Auto-attached " + modMgr.gameObject.name + " to " +
                (_targetCore != null ? _targetCore.gameObject.name : "scene") + " (creatorEventListeners[], Layer-2 ControlPanelCanvas/VenueTheme lockout, muteAudioSources[]).";
        }

        public static VRVideoModerationManager EnsureSceneModerationManager(VRVideoPlayerCore core)
        {
            VRVideoModerationManager existing = FindObjectOfType<VRVideoModerationManager>(true);
            if (existing != null)
            {
                if (core != null) AttachModerationManagerToCore(existing, core);
                return existing;
            }

            GameObject mgrObj = InstantiatePackagePrefabOrFallback("VRVideo_Moderation_Core", () => CreateModerationCorePrefabObject(GeneratedAssetsDir, false));
            Undo.RegisterCreatedObjectUndo(mgrObj, "Create VRVideo_Moderation_Core");
            mgrObj.transform.position = new Vector3(-3.0f, 0.0f, 0.0f);
            VRVideoModerationManager modMgr = mgrObj.GetComponentInChildren<VRVideoModerationManager>(true);
            if (modMgr != null && core != null)
            {
                AttachModerationManagerToCore(modMgr, core);
            }
            return modMgr;
        }

        public static void AttachModerationManagerToCore(VRVideoModerationManager modMgr, VRVideoPlayerCore core)
        {
            if (modMgr == null || core == null) return;
            Undo.RecordObject(modMgr, "Attach Moderation Manager to Core");
            Undo.RecordObject(core, "Register Moderation Manager on Core");

            modMgr.vrVideoCore = core;
            core.moderationManager = modMgr;

            List<UdonSharpBehaviour> eventListeners = new List<UdonSharpBehaviour>();
            if (core.creatorEventListeners != null)
            {
                for (int i = 0; i < core.creatorEventListeners.Length; i++)
                {
                    if (core.creatorEventListeners[i] != null && !eventListeners.Contains(core.creatorEventListeners[i]))
                    {
                        eventListeners.Add(core.creatorEventListeners[i]);
                    }
                }
            }
            if (!eventListeners.Contains(modMgr))
            {
                eventListeners.Add(modMgr);
            }
            core.creatorEventListeners = eventListeners.ToArray();

            CollectControlBoothLockoutTargets(modMgr, core);

            UdonSharpEditorUtility.CopyProxyToUdon(modMgr);
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(modMgr);
            EditorUtility.SetDirty(core);
        }

        public static void CollectControlBoothLockoutTargets(VRVideoModerationManager modMgr, VRVideoPlayerCore core)
        {
            if (modMgr == null) return;

            List<GraphicRaycaster> raycasters = new List<GraphicRaycaster>();
            List<Collider> colliders = new List<Collider>();
            List<UdonBehaviour> udons = new List<UdonBehaviour>();
            List<AudioSource> muteSources = new List<AudioSource>();

            if (modMgr.controlBoothGraphicRaycasters != null) raycasters.AddRange(modMgr.controlBoothGraphicRaycasters);
            if (modMgr.controlBoothColliders != null) colliders.AddRange(modMgr.controlBoothColliders);
            if (modMgr.controlBoothUdonBehaviours != null) udons.AddRange(modMgr.controlBoothUdonBehaviours);
            if (modMgr.muteAudioSources != null) muteSources.AddRange(modMgr.muteAudioSources);

            UdonBehaviour modMgrBacking = UdonSharpEditorUtility.GetBackingUdonBehaviour(modMgr);

            List<Transform> scanRoots = new List<Transform>();
            if (core != null)
            {
                Transform ctrlCanvas = FindDescendantTransform(core.transform, "ControlPanelCanvas");
                if (ctrlCanvas != null) scanRoots.Add(ctrlCanvas);
                Transform ctrlDeck = FindDescendantTransform(core.transform, "VRVideo_ControlDeck");
                if (ctrlDeck != null) scanRoots.Add(ctrlDeck);

                AudioSource[] coreAudios = core.GetComponentsInChildren<AudioSource>(true);
                for (int i = 0; i < coreAudios.Length; i++)
                {
                    if (coreAudios[i] != null && !muteSources.Contains(coreAudios[i]))
                    {
                        muteSources.Add(coreAudios[i]);
                    }
                }
            }

            VRVideoVenueThemeDriver[] themeDrivers = FindObjectsOfType<VRVideoVenueThemeDriver>(true);
            for (int i = 0; i < themeDrivers.Length; i++)
            {
                if (themeDrivers[i] != null && !scanRoots.Contains(themeDrivers[i].transform))
                {
                    scanRoots.Add(themeDrivers[i].transform);
                }
            }

            VRVideoPortableRemote[] portables = FindObjectsOfType<VRVideoPortableRemote>(true);
            for (int i = 0; i < portables.Length; i++)
            {
                if (portables[i] != null && !scanRoots.Contains(portables[i].transform))
                {
                    scanRoots.Add(portables[i].transform);
                }
            }

            VRVideoModerationConsoleView[] views = FindObjectsOfType<VRVideoModerationConsoleView>(true);
            for (int i = 0; i < views.Length; i++)
            {
                if (views[i] != null && views[i].gameObject.name.IndexOf("ControlBooth", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    if (!scanRoots.Contains(views[i].transform))
                    {
                        scanRoots.Add(views[i].transform);
                    }
                }
            }

            for (int r = 0; r < scanRoots.Count; r++)
            {
                Transform target = scanRoots[r];
                if (target == null) continue;

                GraphicRaycaster[] rcs = target.GetComponentsInChildren<GraphicRaycaster>(true);
                for (int i = 0; i < rcs.Length; i++)
                {
                    if (rcs[i] != null && !raycasters.Contains(rcs[i])) raycasters.Add(rcs[i]);
                }

                Collider[] cols = target.GetComponentsInChildren<Collider>(true);
                for (int i = 0; i < cols.Length; i++)
                {
                    Collider c = cols[i];
                    if (c == null || colliders.Contains(c)) continue;
                    string cname = c.gameObject.name;
                    if (cname.IndexOf("Floor", StringComparison.OrdinalIgnoreCase) >= 0 ||
                        cname.IndexOf("Wall", StringComparison.OrdinalIgnoreCase) >= 0 ||
                        cname.IndexOf("Plinth", StringComparison.OrdinalIgnoreCase) >= 0)
                    {
                        continue;
                    }
                    colliders.Add(c);
                }

                UdonBehaviour[] ubs = target.GetComponentsInChildren<UdonBehaviour>(true);
                for (int i = 0; i < ubs.Length; i++)
                {
                    UdonBehaviour ub = ubs[i];
                    if (ub != null && ub != modMgrBacking && !udons.Contains(ub))
                    {
                        udons.Add(ub);
                    }
                }
            }

            modMgr.controlBoothGraphicRaycasters = raycasters.ToArray();
            modMgr.controlBoothColliders = colliders.ToArray();
            modMgr.controlBoothUdonBehaviours = udons.ToArray();
            modMgr.muteAudioSources = muteSources.ToArray();
        }

        public static void AutoWireSceneModerationSubsystems(VRVideoModerationManager modMgr)
        {
            if (modMgr == null) return;
            Undo.RecordObject(modMgr, "Auto-Wire Moderation Subsystems");

            VRVideoModerationWarningAnimator warnAnim = FindObjectOfType<VRVideoModerationWarningAnimator>(true);
            if (warnAnim != null)
            {
                modMgr.warningAnimator = warnAnim;
            }

            VRVideoStaffWristbandTracker wristband = FindObjectOfType<VRVideoStaffWristbandTracker>(true);
            if (wristband != null)
            {
                modMgr.staffWristband = wristband;
                Undo.RecordObject(wristband, "Wire Wristband Manager");
                wristband.moderationManager = modMgr;
                UdonSharpEditorUtility.CopyProxyToUdon(wristband);
                EditorUtility.SetDirty(wristband);
            }

            VRVideoModerationConsoleView[] views = FindObjectsOfType<VRVideoModerationConsoleView>(true);
            if (views != null && views.Length > 0)
            {
                modMgr.consoleViews = views;
            }

            VRVideoModerationActionButton[] buttons = FindObjectsOfType<VRVideoModerationActionButton>(true);
            for (int i = 0; i < buttons.Length; i++)
            {
                if (buttons[i] != null)
                {
                    Undo.RecordObject(buttons[i], "Wire Moderation Action Button");
                    buttons[i].manager = modMgr;
                    UdonSharpEditorUtility.CopyProxyToUdon(buttons[i]);
                    EditorUtility.SetDirty(buttons[i]);
                }
            }

            GameObject clipGo = GameObject.Find("Mod_PortableClipboard");
            if (clipGo == null)
            {
                VRVideoModerationConsoleView[] allViews = FindObjectsOfType<VRVideoModerationConsoleView>(true);
                for (int i = 0; i < allViews.Length; i++)
                {
                    if (allViews[i] != null && allViews[i].gameObject.name == "Mod_PortableClipboard")
                    {
                        clipGo = allViews[i].gameObject;
                        break;
                    }
                }
            }
            if (clipGo != null)
            {
                modMgr.portableClipboardPickup = clipGo.GetComponent<VRCPickup>();
                modMgr.staffOnlyObjects = new GameObject[] { clipGo };
                if (clipGo.transform.parent != null)
                {
                    Transform anchor = FindDescendantTransform(clipGo.transform.parent, "PortableClipboardHomeAnchor");
                    if (anchor != null) modMgr.portableClipboardHomeAnchor = anchor;
                }
            }

            Transform[] allTransforms = FindObjectsOfType<Transform>(true);
            List<GameObject> boothBarriers = new List<GameObject>();
            List<GameObject> bannerRoots = new List<GameObject>();
            List<TMP_Text> bannerTexts = new List<TMP_Text>();
            List<Renderer> bannerRenderers = new List<Renderer>();

            for (int i = 0; i < allTransforms.Length; i++)
            {
                Transform tf = allTransforms[i];
                if (tf == null) continue;
                string n = tf.name;

                if (n == "SpawnGate_Barrier")
                {
                    modMgr.spawnGateBarrier = tf.gameObject;
                }
                else if (n == "ControlBooth_StaffBarrier" && !boothBarriers.Contains(tf.gameObject))
                {
                    boothBarriers.Add(tf.gameObject);
                }
                else if (n == "SpawnSafeZone_Box")
                {
                    BoxCollider bc = tf.GetComponent<BoxCollider>();
                    if (bc != null) modMgr.spawnSafeZoneBox = bc;
                }
                else if (n == "ControlBooth_Box")
                {
                    BoxCollider bc = tf.GetComponent<BoxCollider>();
                    if (bc != null) modMgr.controlBoothBox = bc;
                }
                else if (n == "Mod_BroadcastBanner" && !bannerRoots.Contains(tf.gameObject))
                {
                    bannerRoots.Add(tf.gameObject);
                    TMP_Text tmp = tf.GetComponentInChildren<TMP_Text>(true);
                    if (tmp != null) bannerTexts.Add(tmp);
                    Transform faceTf = tf.Find("Banner_Face");
                    Renderer faceR = faceTf != null ? faceTf.GetComponent<Renderer>() : null;
                    if (faceR != null) bannerRenderers.Add(faceR);
                }
            }

            if (boothBarriers.Count > 0) modMgr.controlBoothBarrierObjects = boothBarriers.ToArray();
            if (bannerRoots.Count > 0)
            {
                modMgr.broadcastBannerRoots = bannerRoots.ToArray();
                modMgr.broadcastBannerTexts = bannerTexts.ToArray();
                modMgr.broadcastBannerBgRenderers = bannerRenderers.ToArray();
            }

            UdonSharpEditorUtility.CopyProxyToUdon(modMgr);
            EditorUtility.SetDirty(modMgr);
        }

        // ---- Moderation Prefab Geometry & Component Helpers ----

        private static Transform FindDescendantTransform(Transform root, string targetName)
        {
            if (root == null) return null;
            if (root.name == targetName) return root;
            for (int i = 0; i < root.childCount; i++)
            {
                Transform found = FindDescendantTransform(root.GetChild(i), targetName);
                if (found != null) return found;
            }
            return null;
        }

        private static void DisableShadows(GameObject go)
        {
            if (go == null) return;
            Renderer r = go.GetComponent<Renderer>();
            if (r != null)
            {
                r.shadowCastingMode = ShadowCastingMode.Off;
                r.receiveShadows = false;
            }
        }

        private static GameObject AddModStyledBox(
            Transform parent,
            string name,
            Vector3 localPos,
            Vector3 localScale,
            Material material,
            bool keepCollider,
            bool isTriggerCollider)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.identity;
            go.transform.localScale = localScale;

            MeshRenderer mr = go.GetComponent<MeshRenderer>();
            if (mr != null && material != null)
            {
                mr.sharedMaterial = material;
            }

            Collider col = go.GetComponent<Collider>();
            if (col != null)
            {
                if (!keepCollider)
                {
                    DestroyImmediate(col);
                }
                else
                {
                    col.isTrigger = isTriggerCollider;
                }
            }

            return go;
        }

        private static TMP_Text CreateModWorldText(
            Transform parent,
            string name,
            Vector3 localPos,
            Quaternion localRot,
            Vector2 rectSize,
            string text,
            float fontSize,
            TextAlignmentOptions alignment,
            Color color,
            bool enableAutoSizing,
            float fontSizeMin,
            FontStyles fontStyle,
            bool enableWordWrapping,
            TextOverflowModes overflowMode)
        {
            GameObject go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = localRot;
            go.transform.localScale = Vector3.one;

            TextMeshPro tmp = go.AddComponent<TextMeshPro>();
            TMP_FontAsset font = ResolveTmpFont();
            if (font != null) tmp.font = font;
            Material singleSidedMat = EnsureWorldTextSingleSidedMaterial(PackagePrefabAssetsDir, font);
            if (singleSidedMat != null)
            {
                tmp.fontSharedMaterial = singleSidedMat;
            }
            tmp.text = text;
            tmp.fontSize = fontSize;
            tmp.enableAutoSizing = enableAutoSizing;
            tmp.fontSizeMin = Mathf.Min(fontSizeMin, fontSize);
            tmp.fontSizeMax = fontSize;
            tmp.fontStyle = fontStyle;
            tmp.alignment = alignment;
            tmp.color = color;
            tmp.enableWordWrapping = enableWordWrapping;
            tmp.overflowMode = overflowMode;
            tmp.margin = new Vector4(0.012f, 0.005f, 0.012f, 0.005f);

            RectTransform rt = tmp.rectTransform;
            if (rt != null)
            {
                rt.sizeDelta = rectSize;
            }

            MeshRenderer mr = go.GetComponent<MeshRenderer>();
            if (mr != null)
            {
                if (singleSidedMat != null)
                {
                    mr.sharedMaterial = singleSidedMat;
                }
                mr.shadowCastingMode = ShadowCastingMode.Off;
                mr.receiveShadows = false;
            }

            return tmp;
        }

        private static GameObject CreateVrcUiCanvasOverlay(
            Transform parent,
            string name,
            Vector3 localPos,
            Quaternion localRot,
            Vector2 uiSize)
        {
            GameObject canvasObj = new GameObject(name);
            canvasObj.transform.SetParent(parent, false);
            canvasObj.transform.localPosition = localPos;
            canvasObj.transform.localRotation = localRot;
            canvasObj.transform.localScale = new Vector3(0.001f, 0.001f, 0.001f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = uiSize;
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();
            ConfigureWalkthroughVrcUiCanvas(canvasObj, 4.0f);
            return canvasObj;
        }

        private static Button CreateVrcUiActionHitButton(
            Transform uiCanvasParent,
            string name,
            Vector2 uiPos,
            Vector2 uiSize,
            UdonSharpBehaviour targetBehaviour,
            string customEventName,
            Color normalTint,
            Color highlightTint)
        {
            GameObject btnObj = new GameObject(name);
            btnObj.transform.SetParent(uiCanvasParent, false);
            btnObj.layer = uiCanvasParent != null ? uiCanvasParent.gameObject.layer : VRC_LAYER_WALKTHROUGH;
            RectTransform rt = btnObj.AddComponent<RectTransform>();
            rt.anchoredPosition = uiPos;
            rt.sizeDelta = uiSize;

            Image img = btnObj.AddComponent<Image>();
            img.color = Color.white;
            img.raycastTarget = true;

            Button uiBtn = btnObj.AddComponent<Button>();
            uiBtn.targetGraphic = img;
            Navigation nav = uiBtn.navigation;
            nav.mode = Navigation.Mode.None;
            uiBtn.navigation = nav;
            ColorBlock colors = uiBtn.colors;
            colors.normalColor = normalTint;
            colors.highlightedColor = highlightTint;
            colors.pressedColor = new Color(highlightTint.r, highlightTint.g, highlightTint.b, Mathf.Clamp01(highlightTint.a + 0.22f));
            colors.selectedColor = highlightTint;
            colors.colorMultiplier = 1.0f;
            colors.fadeDuration = 0.08f;
            uiBtn.colors = colors;

            UdonBehaviour backing = UdonSharpEditorUtility.GetBackingUdonBehaviour(targetBehaviour);
            if (backing != null && !string.IsNullOrEmpty(customEventName))
            {
                UnityEventTools.AddStringPersistentListener(
                    uiBtn.onClick,
                    new UnityAction<string>(backing.SendCustomEvent),
                    customEventName);
            }

            return uiBtn;
        }

        private static GameObject AddClipboardActionButton(
            Transform boardParent,
            Transform uiCanvasParent,
            string name,
            Vector3 localPos,
            Vector3 buttonSize,
            string labelText,
            string promptText,
            int actionCode,
            int actionArg,
            VRVideoModerationManager manager,
            Material matFace,
            Material matBrassRim,
            out TMP_Text labelTmp,
            out Renderer faceRenderer,
            bool addStatusLed,
            Material matLedOff,
            Material matLedOn,
            bool initialLedOn,
            out GameObject ledOnObj,
            out GameObject ledOffObj)
        {
            GameObject btnRoot = CreateModActionButton(
                boardParent,
                name,
                localPos,
                buttonSize,
                labelText,
                promptText,
                actionCode,
                actionArg,
                manager,
                matFace,
                matBrassRim,
                out labelTmp,
                out faceRenderer,
                addStatusLed,
                matLedOff,
                matLedOn,
                initialLedOn,
                out ledOnObj,
                out ledOffObj,
                false);

            VRVideoModerationActionButton actionComp = btnRoot.GetComponent<VRVideoModerationActionButton>();
            CreateVrcUiActionHitButton(
                uiCanvasParent,
                name + "_UiHit",
                new Vector2(localPos.x * 1000.0f, localPos.y * 1000.0f),
                new Vector2(buttonSize.x * 1000.0f, buttonSize.y * 1000.0f),
                actionComp,
                "OnUiButtonClicked",
                new Color(0.14f, 0.72f, 0.98f, 0.04f),
                new Color(0.18f, 0.84f, 1.00f, 0.28f));

            return btnRoot;
        }

        private static GameObject CreateModActionButton(
            Transform parent,
            string name,
            Vector3 localPos,
            Vector3 buttonSize,
            string labelText,
            string promptText,
            int actionCode,
            int actionArg,
            VRVideoModerationManager manager,
            Material matFace,
            Material matBrassRim,
            out TMP_Text labelTmp,
            out Renderer faceRenderer,
            bool addStatusLed,
            Material matLedOff,
            Material matLedOn,
            bool initialLedOn,
            out GameObject ledOnObj,
            out GameObject ledOffObj,
            bool addInteractCollider = true)
        {
            ledOnObj = null;
            ledOffObj = null;

            GameObject btnRoot = new GameObject(name);
            btnRoot.transform.SetParent(parent, false);
            btnRoot.transform.localPosition = localPos;
            btnRoot.transform.localRotation = Quaternion.identity;
            btnRoot.transform.localScale = Vector3.one;

            if (addInteractCollider)
            {
                BoxCollider col = btnRoot.AddComponent<BoxCollider>();
                col.center = Vector3.zero;
                col.size = buttonSize;
                col.isTrigger = true;
            }

            float rimZ = buttonSize.z * 0.16f;
            AddModStyledBox(
                btnRoot.transform,
                "Button_Rim",
                new Vector3(0.0f, 0.0f, rimZ),
                new Vector3(buttonSize.x + 0.016f, buttonSize.y + 0.016f, Mathf.Max(0.018f, buttonSize.z * 0.56f)),
                matBrassRim,
                false,
                false);

            GameObject face = AddModStyledBox(btnRoot.transform, "Button_Face", Vector3.zero, buttonSize, matFace, false, false);
            faceRenderer = face.GetComponent<Renderer>();

            float textOffsetX = 0.0f;
            float textWidth = buttonSize.x - 0.025f;
            if (addStatusLed && matLedOff != null && matLedOn != null)
            {
                float ledX = -buttonSize.x * 0.5f + 0.028f;
                float ledH = Mathf.Min(buttonSize.y * 0.62f, 0.072f);
                float ledW = Mathf.Min(buttonSize.x * 0.10f, 0.024f);
                float frontZ = -buttonSize.z * 0.5f;
                ledOffObj = AddModStyledBox(btnRoot.transform, name + "_LedOff", new Vector3(ledX, 0.0f, frontZ - 0.004f), new Vector3(ledW, ledH, 0.008f), matLedOff, false, false);
                ledOnObj = AddModStyledBox(btnRoot.transform, name + "_LedOn", new Vector3(ledX, 0.0f, frontZ - 0.007f), new Vector3(ledW, ledH, 0.010f), matLedOn, false, false);
                ledOnObj.SetActive(initialLedOn);
                ledOffObj.SetActive(!initialLedOn);
                textOffsetX = 0.018f;
                textWidth = Mathf.Max(0.06f, buttonSize.x - 0.056f);
            }

            float textZ = -buttonSize.z * 0.5f - 0.012f;
            float maxFont = Mathf.Clamp(buttonSize.y * 3.1f, 0.14f, 0.44f);
            float minFont = Mathf.Clamp(buttonSize.y * 1.4f, 0.08f, 0.22f);
            labelTmp = CreateModWorldText(
                btnRoot.transform,
                name + "_TMP",
                new Vector3(textOffsetX, 0.0f, textZ),
                Quaternion.identity,
                new Vector2(textWidth, buttonSize.y * 0.80f),
                labelText,
                maxFont,
                TextAlignmentOptions.Center,
                new Color(0.98f, 0.96f, 0.90f, 1.0f),
                true,
                minFont,
                FontStyles.Bold,
                false,
                TextOverflowModes.Ellipsis);

            VRVideoModerationActionButton btnProxy = btnRoot.AddUdonSharpComponent<VRVideoModerationActionButton>();
            btnProxy.manager = manager;
            btnProxy.actionCode = actionCode;
            btnProxy.actionArg = actionArg;
            btnProxy.promptText = promptText;
            btnProxy.InteractionText = promptText;

            UdonBehaviour backing = UdonSharpEditorUtility.GetBackingUdonBehaviour(btnProxy);
            if (backing != null)
            {
                backing.interactText = promptText;
                backing.proximity = 2.5f;
                EditorUtility.SetDirty(backing);
            }

            return btnRoot;
        }

        private static void BuildModKioskFrame(
            Transform parent,
            float panelW,
            float panelH,
            float panelCenterY,
            float headerDividerY,
            Material matWood,
            Material matDark,
            Material matChassis,
            Material matBrass,
            Material matAccent)
        {
            float postX = panelW * 0.5f + 0.055f;
            float topY = panelCenterY + panelH * 0.5f;
            float hoodBaseY = topY + 0.045f;

            AddModStyledBox(parent, "Kiosk_Plinth", new Vector3(0.0f, 0.06f, 0.0f), new Vector3(panelW + 0.22f, 0.12f, 0.38f), matDark, true, false);
            AddModStyledBox(parent, "Kiosk_Sill", new Vector3(0.0f, 0.145f, 0.0f), new Vector3(panelW + 0.16f, 0.05f, 0.30f), matDark, false, false);

            float postH = Mathf.Max(0.50f, topY - 0.12f);
            float postCenterY = 0.12f + postH * 0.5f;
            AddModStyledBox(parent, "Kiosk_PostL", new Vector3(-postX, postCenterY, 0.0f), new Vector3(0.095f, postH, 0.105f), matDark, false, false);
            AddModStyledBox(parent, "Kiosk_PostR", new Vector3(postX, postCenterY, 0.0f), new Vector3(0.095f, postH, 0.105f), matDark, false, false);
            AddModStyledBox(parent, "Kiosk_CollarLowL", new Vector3(-postX, 0.21f, 0.0f), new Vector3(0.115f, 0.045f, 0.125f), matBrass, false, false);
            AddModStyledBox(parent, "Kiosk_CollarLowR", new Vector3(postX, 0.21f, 0.0f), new Vector3(0.115f, 0.045f, 0.125f), matBrass, false, false);
            AddModStyledBox(parent, "Kiosk_CollarHighL", new Vector3(-postX, topY - 0.05f, 0.0f), new Vector3(0.115f, 0.045f, 0.125f), matBrass, false, false);
            AddModStyledBox(parent, "Kiosk_CollarHighR", new Vector3(postX, topY - 0.05f, 0.0f), new Vector3(0.115f, 0.045f, 0.125f), matBrass, false, false);

            AddModStyledBox(parent, "Kiosk_HeaderBeam", new Vector3(0.0f, hoodBaseY, 0.0f), new Vector3(panelW + 0.24f, 0.075f, 0.16f), matWood, false, false);
            AddModStyledBox(parent, "Kiosk_CorbelL", new Vector3(-(postX - 0.05f), topY - 0.08f, -0.085f), new Vector3(0.055f, 0.11f, 0.13f), matWood, false, false);
            AddModStyledBox(parent, "Kiosk_CorbelR", new Vector3((postX - 0.05f), topY - 0.08f, -0.085f), new Vector3(0.055f, 0.11f, 0.13f), matWood, false, false);

            GameObject roofFront = AddModStyledBox(parent, "Kiosk_RoofSlopeFront", new Vector3(0.0f, hoodBaseY + 0.092f, -0.105f), new Vector3(panelW + 0.30f, 0.042f, 0.23f), matDark, false, false);
            roofFront.transform.localRotation = Quaternion.Euler(-16.0f, 0.0f, 0.0f);
            GameObject roofBack = AddModStyledBox(parent, "Kiosk_RoofSlopeBack", new Vector3(0.0f, hoodBaseY + 0.092f, 0.105f), new Vector3(panelW + 0.30f, 0.042f, 0.23f), matDark, false, false);
            roofBack.transform.localRotation = Quaternion.Euler(16.0f, 0.0f, 0.0f);
            AddModStyledBox(parent, "Kiosk_RoofRidge", new Vector3(0.0f, hoodBaseY + 0.142f, 0.0f), new Vector3(panelW + 0.32f, 0.052f, 0.072f), matWood, false, false);
            AddModStyledBox(parent, "Kiosk_AccentStrip", new Vector3(0.0f, hoodBaseY - 0.025f, -0.105f), new Vector3(panelW - 0.08f, 0.018f, 0.024f), matAccent, false, false);

            AddModStyledBox(parent, "Kiosk_OuterFrame", new Vector3(0.0f, panelCenterY, 0.012f), new Vector3(panelW + 0.04f, panelH + 0.04f, 0.064f), matDark, false, false);
            AddModStyledBox(parent, "Kiosk_BrassRim", new Vector3(0.0f, panelCenterY, -0.012f), new Vector3(panelW, panelH, 0.040f), matBrass, false, false);
            AddModStyledBox(parent, "Kiosk_ChassisPlaque", new Vector3(0.0f, panelCenterY, -0.020f), new Vector3(panelW - 0.046f, panelH - 0.046f, 0.040f), matChassis, false, false);
            AddModStyledBox(parent, "Kiosk_HeaderDivider", new Vector3(0.0f, headerDividerY, -0.044f), new Vector3(panelW - 0.14f, 0.010f, 0.008f), matBrass, false, false);
        }

        private static GameObject BuildModBarrierDoor(
            Transform parent,
            string name,
            Vector3 localPos,
            float width,
            float height,
            string signText,
            Material matDark,
            Material matChassis,
            Material matBrass,
            Material matGlass)
        {
            GameObject door = new GameObject(name);
            door.transform.SetParent(parent, false);
            door.transform.localPosition = localPos;
            door.transform.localRotation = Quaternion.identity;

            BoxCollider col = door.AddComponent<BoxCollider>();
            col.isTrigger = false;
            col.center = new Vector3(0.0f, height * 0.5f, 0.0f);
            col.size = new Vector3(width + 0.04f, height, 0.14f);

            float frameThick = 0.09f;
            AddModStyledBox(door.transform, "Frame_Left", new Vector3(-width * 0.5f + frameThick * 0.5f, height * 0.5f, 0.0f), new Vector3(frameThick, height, 0.10f), matDark, false, false);
            AddModStyledBox(door.transform, "Frame_Right", new Vector3(width * 0.5f - frameThick * 0.5f, height * 0.5f, 0.0f), new Vector3(frameThick, height, 0.10f), matDark, false, false);
            AddModStyledBox(door.transform, "Frame_Top", new Vector3(0.0f, height - frameThick * 0.5f, 0.0f), new Vector3(width, frameThick, 0.10f), matDark, false, false);
            AddModStyledBox(door.transform, "Frame_Bottom", new Vector3(0.0f, 0.045f, 0.0f), new Vector3(width, 0.09f, 0.10f), matDark, false, false);
            AddModStyledBox(door.transform, "Glass_SecurityLeaf", new Vector3(0.0f, height * 0.5f, 0.0f), new Vector3(width - 0.16f, height - 0.16f, 0.03f), matGlass, false, false);

            bool multiLineSign = !string.IsNullOrEmpty(signText) && signText.IndexOf('\n') >= 0;
            float signRimW = multiLineSign ? 2.16f : 1.88f;
            float signRimH = multiLineSign ? 0.56f : 0.42f;
            float signFaceW = signRimW - 0.06f;
            float signFaceH = signRimH - 0.06f;
            float signFontMax = multiLineSign ? 1.35f : 1.15f;
            float signFontMin = 0.24f;

            // Solid opaque center core bridging front (-Z) and back (+Z) sign plaques so double-sided signage
            // has a continuous non-transparent divider even if Glass_SecurityLeaf is replaced with transparent glass.
            AddModStyledBox(
                door.transform,
                "Sign_OpaqueDivider",
                new Vector3(0.0f, 1.85f, 0.0f),
                new Vector3(signRimW + 0.02f, signRimH + 0.02f, 0.104f),
                matDark,
                false,
                false);

            // Mount crossbars and crisp single-sided signage on both sides (-Z front, +Z back) so closed gates remain readable from either direction.
            float[] sideSigns = new float[] { -1.0f, 1.0f };
            for (int i = 0; i < sideSigns.Length; i++)
            {
                float zSign = sideSigns[i];
                string suffix = zSign < 0.0f ? "" : "_Back";
                Quaternion textRot = zSign < 0.0f ? Quaternion.identity : Quaternion.Euler(0.0f, 180.0f, 0.0f);

                AddModStyledBox(door.transform, "Brass_CrossBar" + suffix, new Vector3(0.0f, 1.18f, 0.055f * zSign), new Vector3(width - 0.24f, 0.06f, 0.03f), matBrass, false, false);
                AddModStyledBox(door.transform, "Sign_BrassRim" + suffix, new Vector3(0.0f, 1.85f, 0.058f * zSign), new Vector3(signRimW, signRimH, 0.012f), matBrass, false, false);
                AddModStyledBox(door.transform, "Sign_ChassisFace" + suffix, new Vector3(0.0f, 1.85f, 0.068f * zSign), new Vector3(signFaceW, signFaceH, 0.012f), matChassis, false, false);
                CreateModWorldText(
                    door.transform,
                    "Sign_TMP" + suffix,
                    new Vector3(0.0f, 1.85f, 0.080f * zSign),
                    textRot,
                    new Vector2(signFaceW - 0.14f, signFaceH - 0.10f),
                    signText,
                    signFontMax,
                    TextAlignmentOptions.Center,
                    new Color(1.0f, 0.86f, 0.48f, 1.0f),
                    true,
                    signFontMin,
                    FontStyles.Bold,
                    multiLineSign,
                    TextOverflowModes.Ellipsis);
            }

            return door;
        }

        private static Renderer MountModComicSubmesh(
            GameObject fbxPrefab,
            Transform pivotParent,
            string meshChildName,
            Dictionary<string, Material> pbrMats)
        {
            if (fbxPrefab == null || pivotParent == null) return null;
            Transform srcTr = FindDescendantTransform(fbxPrefab.transform, meshChildName);
            if (srcTr == null) return null;

            MeshFilter srcMf = srcTr.GetComponent<MeshFilter>();
            MeshRenderer srcMr = srcTr.GetComponent<MeshRenderer>();
            if (srcMf == null || srcMf.sharedMesh == null) return null;

            GameObject visual = new GameObject(meshChildName);
            visual.transform.SetParent(pivotParent, false);
            visual.transform.localPosition = srcTr.localPosition;
            visual.transform.localRotation = srcTr.localRotation;
            visual.transform.localScale = srcTr.localScale;

            MeshFilter mf = visual.AddComponent<MeshFilter>();
            mf.sharedMesh = srcMf.sharedMesh;

            MeshRenderer mr = visual.AddComponent<MeshRenderer>();
            Material fallbackMat = pbrMats["VRV_Mat_SatinBrass"];
            Material[] srcMats = srcMr != null ? srcMr.sharedMaterials : null;
            if (srcMats != null && srcMats.Length > 0)
            {
                Material[] mapped = new Material[srcMats.Length];
                for (int i = 0; i < srcMats.Length; i++)
                {
                    string rawName = srcMats[i] != null ? srcMats[i].name : "";
                    string cleanName = rawName.Replace(" (Instance)", "").Trim();
                    int dotIdx = cleanName.IndexOf('.');
                    if (dotIdx > 0) cleanName = cleanName.Substring(0, dotIdx);

                    if (cleanName.IndexOf("Cedar", StringComparison.OrdinalIgnoreCase) >= 0) mapped[i] = pbrMats["VRV_Mat_WalnutWood"];
                    else if (cleanName.IndexOf("DarkTimber", StringComparison.OrdinalIgnoreCase) >= 0) mapped[i] = pbrMats["VRV_Mat_AnodizedDark"];
                    else if (cleanName.IndexOf("Brass", StringComparison.OrdinalIgnoreCase) >= 0) mapped[i] = pbrMats["VRV_Mat_SatinBrass"];
                    else if (cleanName.IndexOf("Basalt", StringComparison.OrdinalIgnoreCase) >= 0) mapped[i] = pbrMats["VRV_Mat_MatteChassis"];
                    else if (cleanName.IndexOf("Lantern", StringComparison.OrdinalIgnoreCase) >= 0) mapped[i] = pbrMats["VRV_Mat_EmissiveCyan"];
                    else if (cleanName.IndexOf("BrandSecondary", StringComparison.OrdinalIgnoreCase) >= 0) mapped[i] = pbrMats["VRV_Mat_EmissiveMagenta"];
                    else mapped[i] = fallbackMat;
                }
                mr.sharedMaterials = mapped;
            }
            else
            {
                mr.sharedMaterial = fallbackMat;
            }

            mr.shadowCastingMode = ShadowCastingMode.Off;
            mr.receiveShadows = false;
            return mr;
        }

        private static ParticleSystem CreateModBurstVfx(
            Transform parent,
            string name,
            Vector3 localPos,
            int maxParticles,
            int burstCount,
            Color colorMin,
            Color colorMax,
            float startSpeedMin,
            float startSpeedMax,
            float startSizeMin,
            float startSizeMax,
            Material sharedFxMat)
        {
            GameObject go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;

            ParticleSystem ps = go.AddComponent<ParticleSystem>();
            ParticleSystem.MainModule main = ps.main;
            main.playOnAwake = false;
            main.loop = false;
            main.duration = 0.90f;
            main.maxParticles = Mathf.Clamp(maxParticles, 8, 32);
            main.startLifetime = new ParticleSystem.MinMaxCurve(0.45f, 0.85f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(startSpeedMin, startSpeedMax);
            main.startSize = new ParticleSystem.MinMaxCurve(startSizeMin, startSizeMax);
            main.startColor = new ParticleSystem.MinMaxGradient(colorMin, colorMax);
            main.gravityModifier = 0.55f;
            main.simulationSpace = ParticleSystemSimulationSpace.Local;

            ParticleSystem.EmissionModule emission = ps.emission;
            emission.enabled = true;
            emission.rateOverTime = 0.0f;
            emission.SetBursts(new ParticleSystem.Burst[] { new ParticleSystem.Burst(0.0f, (short)burstCount) });

            ParticleSystem.ShapeModule shape = ps.shape;
            shape.enabled = true;
            shape.shapeType = ParticleSystemShapeType.Sphere;
            shape.radius = 0.22f;

            ParticleSystem.CollisionModule col = ps.collision;
            col.enabled = false;
            ParticleSystem.SubEmittersModule sub = ps.subEmitters;
            sub.enabled = false;
            ParticleSystem.LightsModule lights = ps.lights;
            lights.enabled = false;
            ParticleSystem.TrailModule trails = ps.trails;
            trails.enabled = false;

            ParticleSystemRenderer psr = go.GetComponent<ParticleSystemRenderer>();
            if (psr != null)
            {
                if (sharedFxMat != null) psr.sharedMaterial = sharedFxMat;
                psr.shadowCastingMode = ShadowCastingMode.Off;
                psr.receiveShadows = false;
                psr.lightProbeUsage = LightProbeUsage.Off;
                psr.reflectionProbeUsage = ReflectionProbeUsage.Off;
            }

            return ps;
        }

        private static void SaveStandaloneAddonPrefab(string prefabName, Func<GameObject> factory)
        {
            GameObject go = factory();
            go.name = prefabName;
            string targetPath = PackagePrefabsDir + "/" + prefabName + ".prefab";
            try
            {
                SavePrefabToPackagePath(go, targetPath);
                Debug.Log("[VRVideo] Generated Creator Prefab: " + targetPath);
            }
            finally
            {
                DestroyImmediate(go);
            }
        }

        private static void SavePrefabToPackagePath(GameObject root, string targetPackagePath)
        {
            SyncAllUdonProxies(root);

            bool success;
            GameObject saved = PrefabUtility.SaveAsPrefabAsset(root, targetPackagePath, out success);
            if (!success || saved == null)
            {
                string tempPath = "Assets/_vrv_tmp_" + Guid.NewGuid().ToString("N") + ".prefab";
                PrefabUtility.SaveAsPrefabAsset(root, tempPath, out success);
                if (!success)
                {
                    throw new InvalidOperationException("Failed to save prefab asset: " + targetPackagePath);
                }
                if (AssetDatabase.LoadAssetAtPath<GameObject>(targetPackagePath) != null)
                {
                    AssetDatabase.DeleteAsset(targetPackagePath);
                }
                string moveErr = AssetDatabase.MoveAsset(tempPath, targetPackagePath);
                if (!string.IsNullOrEmpty(moveErr))
                {
                    AssetDatabase.DeleteAsset(tempPath);
                    throw new InvalidOperationException("Failed to move prefab to " + targetPackagePath + ": " + moveErr);
                }
            }
        }

        private static void SyncAllUdonProxies(GameObject root)
        {
            if (root == null) return;
            UdonSharpBehaviour[] behaviours = root.GetComponentsInChildren<UdonSharpBehaviour>(true);
            for (int i = 0; i < behaviours.Length; i++)
            {
                if (behaviours[i] != null)
                {
                    UdonSharpEditorUtility.CopyProxyToUdon(behaviours[i]);
                    EditorUtility.SetDirty(behaviours[i]);
                }
            }
        }

        public static GameObject CreateRigInActiveScene()
        {
            return CreateRigInActiveScene(SKIN_MODERN_GLASS);
        }

        public static GameObject CreateRigInActiveScene(int skinIndex)
        {
            return CreateRigInternal(skinIndex, GeneratedAssetsDir, true);
        }

        private static GameObject CreateRigInternal(int skinIndex, string assetsDir, bool registerUndo)
        {
            int skin = Mathf.Clamp(skinIndex, SKIN_MODERN_GLASS, SKIN_WALL_MOUNT_TV);
            string rigName = skin == SKIN_CINEMA_CONSOLE
                ? "VRVideo_CinemaConsole"
                : (skin == SKIN_CLUB_DJ_DECK
                    ? "VRVideo_ClubDJDeck"
                    : (skin == SKIN_WALL_MOUNT_TV ? "VRVideo_WallMountTV" : "VRVideoPlayerRig"));

            GameObject root = new GameObject(rigName);
            if (registerUndo)
            {
                Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Player Rig");
            }

            EnsureSharedPbrMaterials(assetsDir);

            VRVideoPlayerCore core = root.AddUdonSharpComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = root.AddUdonSharpComponent<VRVideoRemoteClient>();
            VRVideoScreenManager screenMgr = root.AddUdonSharpComponent<VRVideoScreenManager>();
            VRVideoAudioLinkBridge audioBridge = root.AddUdonSharpComponent<VRVideoAudioLinkBridge>();
            VRVideoVisualizerDriver visDriver = root.AddUdonSharpComponent<VRVideoVisualizerDriver>();
            VRVideoAmbilightDriver ambilightDriver = root.AddUdonSharpComponent<VRVideoAmbilightDriver>();
            VRVideoSubtitleController subtitleCtrl = root.AddUdonSharpComponent<VRVideoSubtitleController>();

            // ---- Audio Sources ----
            GameObject speakersObj = new GameObject("Speakers");
            speakersObj.transform.SetParent(root.transform, false);
            AudioSource unityAudio = speakersObj.AddComponent<AudioSource>();
            unityAudio.spatialBlend = 0f;
            unityAudio.playOnAwake = false;

            GameObject avProSpeakerObj = new GameObject("AVProSpeaker");
            avProSpeakerObj.transform.SetParent(speakersObj.transform, false);
            AudioSource avProAudio = avProSpeakerObj.AddComponent<AudioSource>();
            avProAudio.spatialBlend = 0f;
            avProAudio.playOnAwake = false;
            VRCAVProVideoSpeaker avSpeaker = avProSpeakerObj.AddComponent<VRCAVProVideoSpeaker>();

            // ---- Persisted Assets (Self-Contained in assetsDir for Scene & VPM Prefab Safety) ----
            RenderTexture unityRt = LoadOrCreateAssetInDir(assetsDir, "VRVideo_UnityTargetRT.renderTexture", () =>
            {
                RenderTexture rt = new RenderTexture(1920, 1080, 0, RenderTextureFormat.ARGB32);
                rt.name = "VRVideo_UnityTargetRT";
                return rt;
            });

            Material screenMat = LoadOrCreateAssetInDir(assetsDir, "VRVideo_ScreenVisualizer.mat", () =>
            {
                Shader visShader = Shader.Find("VRVideo/ScreenVisualizer") ?? Shader.Find("Unlit/Color");
                return new Material(visShader);
            });

            Material avProProxyMat = LoadOrCreateAssetInDir(assetsDir, "VRVideo_AVProProxy.mat", () =>
            {
                Shader proxyShader = Shader.Find("VRVideo/AVProProxy") ?? Shader.Find("Unlit/Texture");
                return new Material(proxyShader);
            });

            Material ambilightMat = LoadOrCreateAssetInDir(assetsDir, "VRVideo_Ambilight.mat", () =>
            {
                Shader ambShader = Shader.Find("VRVideo/Ambilight") ?? Shader.Find("Unlit/Color");
                return new Material(ambShader);
            });

            // ---- Unity Video Backend ----
            GameObject unityBackendObj = new GameObject("UnityVideoBackend");
            unityBackendObj.transform.SetParent(root.transform, false);
            VRCUnityVideoPlayer unityVideo = unityBackendObj.AddComponent<VRCUnityVideoPlayer>();
            VRVideoBackendBridge unityBridge = unityBackendObj.AddUdonSharpComponent<VRVideoBackendBridge>();
            unityBridge.core = core;
            unityBridge.backendId = VRVideoRules.BACKEND_UNITY;

            SetSerializedEnumByName(unityVideo, "renderMode", "RenderTexture");
            SetSerializedObjectRef(unityVideo, "targetTexture", unityRt);
            SetSerializedArrayElementRef(unityVideo, "targetAudioSources", unityAudio);
            SetSerializedBool(unityVideo, "autoPlay", false);
            SetSerializedInt(unityVideo, "maximumResolution", 1080);

            // ---- AVPro Backend + Non-Culled Proxy Renderer ----
            GameObject avProBackendObj = new GameObject("AVProBackend");
            avProBackendObj.transform.SetParent(root.transform, false);
            VRCAVProVideoPlayer avProVideo = avProBackendObj.AddComponent<VRCAVProVideoPlayer>();
            VRVideoBackendBridge avProBridge = avProBackendObj.AddUdonSharpComponent<VRVideoBackendBridge>();
            avProBridge.core = core;
            avProBridge.backendId = VRVideoRules.BACKEND_AVPRO;

            SetSerializedBool(avProVideo, "autoPlay", false);
            SetSerializedInt(avProVideo, "maximumResolution", 1080);
            SetSerializedObjectRef(avSpeaker, "videoPlayer", avProVideo);
            SetSerializedEnumByName(avSpeaker, "mode", "StereoMix");

            GameObject avProProxy = GameObject.CreatePrimitive(PrimitiveType.Quad);
            avProProxy.name = "AVProTextureProxy";
            avProProxy.transform.SetParent(avProBackendObj.transform, false);
            avProProxy.transform.localScale = new Vector3(0.01f, 0.01f, 0.01f);
            DestroyImmediate(avProProxy.GetComponent<Collider>());
            MeshFilter proxyFilter = avProProxy.GetComponent<MeshFilter>();
            if (proxyFilter != null && proxyFilter.sharedMesh != null)
            {
                // Persist expanded bounds mesh so AVPro proxy is never frustum-culled when player looks away
                Mesh nonCulledMesh = LoadOrCreateAssetInDir(assetsDir, "VRVideo_ProxyQuadMesh.asset", () =>
                {
                    Mesh clone = UnityEngine.Object.Instantiate(proxyFilter.sharedMesh);
                    clone.name = "VRVideo_ProxyQuadMesh";
                    clone.bounds = new Bounds(Vector3.zero, new Vector3(10000f, 10000f, 10000f));
                    return clone;
                });
                proxyFilter.sharedMesh = nonCulledMesh;
            }
            MeshRenderer proxyRenderer = avProProxy.GetComponent<MeshRenderer>();
            proxyRenderer.sharedMaterial = avProProxyMat;
            VRCAVProVideoScreen avProScreen = avProProxy.AddComponent<VRCAVProVideoScreen>();
            SetSerializedObjectRef(avProScreen, "videoPlayer", avProVideo);

            // ---- Main Display Screen ----
            GameObject screenObj = GameObject.CreatePrimitive(PrimitiveType.Quad);
            screenObj.name = "MainScreen";
            screenObj.transform.SetParent(root.transform, false);
            MeshRenderer screenRenderer = screenObj.GetComponent<MeshRenderer>();
            screenRenderer.sharedMaterial = screenMat;

            List<Renderer> screenRendererList = new List<Renderer> { screenRenderer };
            List<Renderer> visualizerOnlyList = new List<Renderer>();
            List<Renderer> ambilightRendererList = new List<Renderer>();
            List<AudioSource> extraSpeakerList = new List<AudioSource>();
            Vector3 subtitlePos;
            Vector3 toastPos;
            float subtitleScale;

            if (skin == SKIN_CINEMA_CONSOLE)
            {
                // Skin 1: Sculpted 21:9 Walnut & Satin-Brass Cinema Proscenium + Podium + Dual Studio Speaker Towers
                InstantiateModelWithSharedPbr("VRV_Cinema_Frame21x9", root.transform, new Vector3(0f, 3.05f, 1.60f), Vector3.zero, assetsDir, false);
                screenObj.transform.localPosition = new Vector3(0f, 3.05f, 1.60f);
                screenObj.transform.localScale = new Vector3(5.60f, 2.40f, 1f);

                InstantiateModelWithSharedPbr("VRV_Cinema_Podium", root.transform, new Vector3(0f, 0f, -0.05f), Vector3.zero, assetsDir, true);

                GameObject spkLeft = InstantiateModelWithSharedPbr("VRV_StudioSpeakerTower", root.transform, new Vector3(-3.55f, 0f, 1.48f), Vector3.zero, assetsDir, true);
                spkLeft.name = "StudioSpeakerTower_Left";
                extraSpeakerList.Add(AddConfiguredSpeakerAudioSource(spkLeft.transform, "SpeakerAudioSourceLeft", new Vector3(0f, 1.15f, -0.22f)));

                GameObject spkRight = InstantiateModelWithSharedPbr("VRV_StudioSpeakerTower", root.transform, new Vector3(3.55f, 0f, 1.48f), Vector3.zero, assetsDir, true);
                spkRight.name = "StudioSpeakerTower_Right";
                extraSpeakerList.Add(AddConfiguredSpeakerAudioSource(spkRight.transform, "SpeakerAudioSourceRight", new Vector3(0f, 1.15f, -0.22f)));

                ambilightRendererList.Add(CreateAmbilightQuad(
                    root.transform, "AmbilightRim", new Vector3(0f, 3.05f, 1.755f), Vector3.zero, new Vector3(6.30f, 3.10f, 1f), ambilightMat));
                ambilightRendererList.Add(CreateAmbilightQuad(
                    root.transform, "AmbilightCoveTop", new Vector3(0f, 4.72f, 1.70f), Vector3.zero, new Vector3(6.20f, 0.28f, 1f), ambilightMat));

                screenMgr.defaultVisualizerMode = 2; // Ambient Wave
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
                subtitlePos = new Vector3(0f, 2.06f, 1.54f);
                toastPos = new Vector3(0f, 4.08f, 1.54f);
                subtitleScale = 0.0032f;
            }
            else if (skin == SKIN_CLUB_DJ_DECK)
            {
                // Skin 2: Sculpted Aluminum Truss Gantry + Club DJ Booth + Dual Sub Stacks + Visualizer Wings
                InstantiateModelWithSharedPbr("VRV_Club_TrussStage", root.transform, new Vector3(0f, 0f, 1.25f), Vector3.zero, assetsDir, false);
                screenObj.transform.localPosition = new Vector3(0f, 2.95f, 1.25f);
                screenObj.transform.localScale = new Vector3(4.00f, 2.25f, 1f);

                InstantiateModelWithSharedPbr("VRV_Club_DJBooth", root.transform, new Vector3(0f, 0f, -0.05f), Vector3.zero, assetsDir, true);

                GameObject subLeft = InstantiateModelWithSharedPbr("VRV_Club_SubStack", root.transform, new Vector3(-3.85f, 0f, 1.15f), Vector3.zero, assetsDir, true);
                subLeft.name = "ClubSubStack_Left";
                extraSpeakerList.Add(AddConfiguredSpeakerAudioSource(subLeft.transform, "SubAudioSourceLeft", new Vector3(0f, 0.85f, -0.38f)));

                GameObject subRight = InstantiateModelWithSharedPbr("VRV_Club_SubStack", root.transform, new Vector3(3.85f, 0f, 1.15f), Vector3.zero, assetsDir, true);
                subRight.name = "ClubSubStack_Right";
                extraSpeakerList.Add(AddConfiguredSpeakerAudioSource(subRight.transform, "SubAudioSourceRight", new Vector3(0f, 0.85f, -0.38f)));

                GameObject leftPillar = GameObject.CreatePrimitive(PrimitiveType.Quad);
                leftPillar.name = "VisualizerPillarLeft";
                leftPillar.transform.SetParent(root.transform, false);
                leftPillar.transform.localPosition = new Vector3(-2.75f, 2.45f, 1.25f);
                leftPillar.transform.localScale = new Vector3(0.85f, 3.20f, 1f);
                DestroyImmediate(leftPillar.GetComponent<Collider>());
                Renderer leftPillarR = leftPillar.GetComponent<Renderer>();
                leftPillarR.sharedMaterial = screenMat;
                visualizerOnlyList.Add(leftPillarR);

                GameObject rightPillar = GameObject.CreatePrimitive(PrimitiveType.Quad);
                rightPillar.name = "VisualizerPillarRight";
                rightPillar.transform.SetParent(root.transform, false);
                rightPillar.transform.localPosition = new Vector3(2.75f, 2.45f, 1.25f);
                rightPillar.transform.localScale = new Vector3(0.85f, 3.20f, 1f);
                DestroyImmediate(rightPillar.GetComponent<Collider>());
                Renderer rightPillarR = rightPillar.GetComponent<Renderer>();
                rightPillarR.sharedMaterial = screenMat;
                visualizerOnlyList.Add(rightPillarR);

                ambilightRendererList.Add(CreateAmbilightQuad(
                    root.transform, "AmbilightBackGlow", new Vector3(0f, 2.95f, 1.52f), Vector3.zero, new Vector3(4.50f, 2.70f, 1f), ambilightMat));
                ambilightRendererList.Add(CreateAmbilightQuad(
                    root.transform, "AmbilightFloorStrip", new Vector3(0f, 0.08f, 1.20f), Vector3.zero, new Vector3(6.40f, 0.16f, 1f), ambilightMat));

                screenMgr.defaultVisualizerMode = 4; // Club Plasma / Lasers preset
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_VIVID;
                subtitlePos = new Vector3(0f, 2.02f, 1.20f);
                toastPos = new Vector3(0f, 3.885f, 1.20f);
                subtitleScale = 0.0028f;
            }
            else if (skin == SKIN_WALL_MOUNT_TV)
            {
                // Skin 3: Frameless Wall-Mount OLED TV + Recessed Wall Control Dock (rear anchor flush at Z = 0)
                InstantiateModelWithSharedPbr("VRV_WallTV_Frame", root.transform, new Vector3(0f, 2.35f, 0f), Vector3.zero, assetsDir, false);
                screenObj.transform.localPosition = new Vector3(0f, 2.35f, -0.09f);
                screenObj.transform.localScale = new Vector3(2.40f, 1.35f, 1f);

                InstantiateModelWithSharedPbr("VRV_WallControlDock", root.transform, new Vector3(0f, 1.10f, 0f), Vector3.zero, assetsDir, true);

                ambilightRendererList.Add(CreateAmbilightQuad(
                    root.transform, "AmbilightRim", new Vector3(0f, 2.35f, -0.012f), Vector3.zero, new Vector3(2.66f, 1.60f, 1f), ambilightMat));

                screenMgr.defaultVisualizerMode = 0; // Spectrum Bars
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
                subtitlePos = new Vector3(0f, 1.84f, -0.115f);
                toastPos = new Vector3(0f, 2.88f, -0.115f);
                subtitleScale = 0.0018f;
            }
            else
            {
                // Skin 0: Modern Glass (Sculpted OLED Frame + Architectural Soundbar + Angled Floor Pedestal)
                InstantiateModelWithSharedPbr("VRV_ModernGlass_Frame", root.transform, new Vector3(0f, 2.85f, 0.55f), Vector3.zero, assetsDir, false);
                screenObj.transform.localPosition = new Vector3(0f, 2.85f, 0.55f);
                screenObj.transform.localScale = new Vector3(3.20f, 1.80f, 1f);

                InstantiateModelWithSharedPbr("VRV_ModernGlass_Soundbar", root.transform, new Vector3(0f, 1.69f, 0.57f), Vector3.zero, assetsDir, false);
                InstantiateModelWithSharedPbr("VRV_ModernGlass_Pedestal", root.transform, new Vector3(0f, 0f, -0.05f), Vector3.zero, assetsDir, true);

                ambilightRendererList.Add(CreateAmbilightQuad(
                    root.transform, "AmbilightRim", new Vector3(0f, 2.85f, 0.622f), Vector3.zero, new Vector3(3.48f, 2.08f, 1f), ambilightMat));

                screenMgr.defaultVisualizerMode = 0; // Spectrum Bars
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
                subtitlePos = new Vector3(0f, 2.04f, 0.51f);
                toastPos = new Vector3(0f, 3.59f, 0.51f);
                subtitleScale = 0.0022f;
            }

            // ---- API v2 Multi-Player Burst Relay (Separate Child GameObject, Never Steals Core Ownership) ----
            GameObject v2BurstRelayObj = new GameObject("V2BurstRelay");
            v2BurstRelayObj.transform.SetParent(root.transform, false);
            VRVideoV2BurstRelay v2BurstRelay = v2BurstRelayObj.AddUdonSharpComponent<VRVideoV2BurstRelay>();
            v2BurstRelay.core = core;
            v2BurstRelay.remoteClient = remote;

            // ---- Wire Subsystems ----
            core.avProPlayer = avProVideo;
            core.unityVideoPlayer = unityVideo;
            core.remoteClient = remote;
            core.screenManager = screenMgr;
            core.audioLinkBridge = audioBridge;
            core.subtitleController = subtitleCtrl;

            remote.core = core;

            Renderer[] screenRenderersArr = screenRendererList.ToArray();
            Renderer[] visualizerOnlyArr = visualizerOnlyList.ToArray();
            List<Renderer> allVisTargets = new List<Renderer>(screenRendererList);
            allVisTargets.AddRange(visualizerOnlyList);
            screenMgr.screenRenderers = screenRenderersArr;
            screenMgr.visualizerOnlyRenderers = visualizerOnlyArr;
            screenMgr.unityVideoRenderTexture = unityRt;
            screenMgr.avProTextureProvider = proxyRenderer;
            screenMgr.ambilightDriver = ambilightDriver;

            ambilightDriver.ambilightRenderers = ambilightRendererList.ToArray();

            audioBridge.unityVideoAudioSource = unityAudio;
            audioBridge.avProAudioSource = avProAudio;
            if (extraSpeakerList.Count > 0)
            {
                audioBridge.extraSpeakers = extraSpeakerList.ToArray();
            }

            visDriver.audioLinkBridge = audioBridge;
            visDriver.screenManager = screenMgr;

            subtitleCtrl.core = core;
            subtitleCtrl.remoteClient = remote;
            subtitleCtrl.defaultSubtitlesEnabled = false;
            subtitleCtrl.defaultKaraokeMode = false;
            subtitleCtrl.fontSizePresets = new float[] { 24f, 34f, 46f };
            subtitleCtrl.toastDurationSeconds = 5.0f;
            BuildSubtitleOverlayCanvas(root.transform, subtitleCtrl, subtitlePos, subtitleScale);
            BuildScreenToastCanvas(root.transform, subtitleCtrl, toastPos, subtitleScale);
            BuildHudNotificationCanvas(root.transform, subtitleCtrl);

            // ---- Create Complete 4-Tab Interactive World-Space Control Panel ----
            VRVideoUIController uiCtrl = BuildControlPanelCanvas(
                root.transform,
                core,
                remote,
                audioBridge,
                screenMgr,
                ambilightDriver,
                subtitleCtrl,
                allVisTargets.ToArray());

            RectTransform panelRt = uiCtrl.GetComponent<RectTransform>();
            if (skin == SKIN_CINEMA_CONSOLE)
            {
                // Flush along 16 deg Cinema Podium upper riser, clearing brass trim & walnut desk cleanly
                panelRt.anchoredPosition3D = new Vector3(0f, 1.710f, 0.073f);
                panelRt.localRotation = Quaternion.Euler(16f, 0f, 0f);
                panelRt.localScale = new Vector3(0.00125f, 0.00125f, 0.00125f);
            }
            else if (skin == SKIN_CLUB_DJ_DECK)
            {
                // Flush along 22 deg DJ Booth upper VESA bracket, clearing jog wheels & mixer faders cleanly
                panelRt.anchoredPosition3D = new Vector3(0f, 1.676f, 0.205f);
                panelRt.localRotation = Quaternion.Euler(22f, 0f, 0f);
                panelRt.localScale = new Vector3(0.00120f, 0.00120f, 0.00120f);
            }
            else if (skin == SKIN_WALL_MOUNT_TV)
            {
                // Recessed flush inside 1.42m x 0.84m WallControlDock aperture (Z = -0.049 in front of -0.045 glass)
                panelRt.anchoredPosition3D = new Vector3(0f, 1.10f, -0.049f);
                panelRt.localRotation = Quaternion.identity;
                panelRt.localScale = new Vector3(0.00108f, 0.00108f, 0.00108f);
                if (uiCtrl.sideQrPanel != null)
                {
                    // Shift companion Side QR wing slightly right so it clears the outer titanium bezel cleanly
                    RectTransform sqRt = uiCtrl.sideQrPanel.GetComponent<RectTransform>();
                    if (sqRt != null)
                    {
                        sqRt.anchoredPosition = new Vector2(915f, 0f);
                    }
                }
            }
            else
            {
                // Skin 0 ModernGlass: seated flush on 14 deg Pedestal dark-glass cradle, resting cleanly above titanium lip
                panelRt.anchoredPosition3D = new Vector3(0f, 1.274f, -0.048f);
                panelRt.localRotation = Quaternion.Euler(14f, 0f, 0f);
                panelRt.localScale = new Vector3(0.00112f, 0.00112f, 0.00112f);
            }

            core.uiListeners = new UdonSharpBehaviour[] { uiCtrl };
            BakeNs8Slots(remote, DefaultCommunityRelayUrl, VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS, "");
            SyncAllUdonProxies(root);

            return root;
        }

        private static Renderer CreateAmbilightQuad(
            Transform parent,
            string name,
            Vector3 localPos,
            Vector3 localEuler,
            Vector3 localScale,
            Material ambilightMat)
        {
            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = name;
            quad.transform.SetParent(parent, false);
            quad.transform.localPosition = localPos;
            quad.transform.localRotation = Quaternion.Euler(localEuler);
            quad.transform.localScale = localScale;
            Collider col = quad.GetComponent<Collider>();
            if (col != null) DestroyImmediate(col);
            Renderer r = quad.GetComponent<Renderer>();
            if (ambilightMat != null) r.sharedMaterial = ambilightMat;
            return r;
        }

        private static GameObject BuildSubtitleOverlayCanvas(
            Transform parent,
            VRVideoSubtitleController subtitleCtrl,
            Vector3 localPos,
            float uniformScale)
        {
            GameObject canvasObj = new GameObject("SubtitleOverlayCanvas");
            canvasObj.transform.SetParent(parent, false);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(uniformScale, uniformScale, uniformScale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform canvasRt = canvasObj.GetComponent<RectTransform>();
            canvasRt.anchoredPosition3D = localPos;
            canvasRt.sizeDelta = new Vector2(1280f, 220f);

            GameObject bgObj = new GameObject("SubtitleBackground");
            bgObj.transform.SetParent(canvasObj.transform, false);
            RectTransform bgRt = bgObj.AddComponent<RectTransform>();
            bgRt.anchorMin = Vector2.zero;
            bgRt.anchorMax = Vector2.one;
            bgRt.offsetMin = Vector2.zero;
            bgRt.offsetMax = Vector2.zero;
            Image bgImg = bgObj.AddComponent<Image>();
            bgImg.color = new Color(0.02f, 0.03f, 0.06f, 0.84f);

            GameObject txtObj = new GameObject("SubtitleText");
            txtObj.transform.SetParent(bgObj.transform, false);
            RectTransform txtRt = txtObj.AddComponent<RectTransform>();
            txtRt.anchorMin = Vector2.zero;
            txtRt.anchorMax = Vector2.one;
            txtRt.offsetMin = new Vector2(28f, 12f);
            txtRt.offsetMax = new Vector2(-28f, -12f);

            TextMeshProUGUI tmp = txtObj.AddComponent<TextMeshProUGUI>();
            TMP_FontAsset font = ResolveTmpFont();
            if (font != null)
            {
                tmp.font = font;
            }
            tmp.text = "";
            tmp.fontSize = 34f;
            tmp.color = Color.white;
            tmp.alignment = TextAlignmentOptions.Center;
            tmp.enableWordWrapping = true;
            tmp.richText = true;
            tmp.overflowMode = TextOverflowModes.Ellipsis;

            bgObj.SetActive(false);
            if (subtitleCtrl != null)
            {
                subtitleCtrl.subtitleBackground = bgObj;
                subtitleCtrl.subtitleText = tmp;
            }

            return canvasObj;
        }

        private static GameObject BuildScreenToastCanvas(
            Transform parent,
            VRVideoSubtitleController subtitleCtrl,
            Vector3 localPos,
            float uniformScale)
        {
            GameObject canvasObj = new GameObject("ScreenToastCanvas");
            canvasObj.transform.SetParent(parent, false);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(uniformScale, uniformScale, uniformScale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform canvasRt = canvasObj.GetComponent<RectTransform>();
            canvasRt.anchoredPosition3D = localPos;
            canvasRt.sizeDelta = new Vector2(1280f, 118f);

            GameObject bgObj = new GameObject("ToastBackground");
            bgObj.transform.SetParent(canvasObj.transform, false);
            RectTransform bgRt = bgObj.AddComponent<RectTransform>();
            bgRt.anchorMin = Vector2.zero;
            bgRt.anchorMax = Vector2.one;
            bgRt.offsetMin = Vector2.zero;
            bgRt.offsetMax = Vector2.zero;
            Image bgImg = bgObj.AddComponent<Image>();
            bgImg.color = new Color(0.03f, 0.05f, 0.09f, 0.86f);

            GameObject accentObj = new GameObject("ToastAccentBar");
            accentObj.transform.SetParent(bgObj.transform, false);
            RectTransform accentRt = accentObj.AddComponent<RectTransform>();
            accentRt.anchorMin = new Vector2(0f, 0f);
            accentRt.anchorMax = new Vector2(0f, 1f);
            accentRt.offsetMin = Vector2.zero;
            accentRt.offsetMax = new Vector2(8f, 0f);
            Image accentImg = accentObj.AddComponent<Image>();
            accentImg.color = new Color(0.22f, 0.78f, 0.98f, 1f);

            GameObject txtObj = new GameObject("ToastText");
            txtObj.transform.SetParent(bgObj.transform, false);
            RectTransform txtRt = txtObj.AddComponent<RectTransform>();
            txtRt.anchorMin = Vector2.zero;
            txtRt.anchorMax = Vector2.one;
            txtRt.offsetMin = new Vector2(28f, 10f);
            txtRt.offsetMax = new Vector2(-24f, -10f);

            TextMeshProUGUI tmp = txtObj.AddComponent<TextMeshProUGUI>();
            TMP_FontAsset font = ResolveTmpFont();
            if (font != null)
            {
                tmp.font = font;
            }
            tmp.text = "";
            tmp.fontSize = 26f;
            tmp.color = Color.white;
            tmp.alignment = TextAlignmentOptions.MidlineLeft;
            tmp.enableWordWrapping = true;
            tmp.richText = false;
            tmp.overflowMode = TextOverflowModes.Ellipsis;

            bgObj.SetActive(false);
            if (subtitleCtrl != null)
            {
                subtitleCtrl.toastBackground = bgObj;
                subtitleCtrl.toastBackgroundImage = bgImg;
                subtitleCtrl.toastAccentImage = accentImg;
                subtitleCtrl.toastText = tmp;
            }

            return canvasObj;
        }

        private static GameObject BuildHudNotificationCanvas(
            Transform parent,
            VRVideoSubtitleController subtitleCtrl)
        {
            if (parent != null)
            {
                Transform existing = parent.Find("HudNoticeCanvas");
                if (existing != null)
                {
                    DestroyImmediate(existing.gameObject);
                }
            }

            GameObject canvasObj = new GameObject("HudNoticeCanvas");
            canvasObj.transform.SetParent(parent, false);
            canvasObj.transform.localPosition = new Vector3(0f, 2.0f, 0f);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(0.00085f, 0.00085f, 0.00085f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            canvas.sortingOrder = 150;
            RectTransform canvasRt = canvasObj.GetComponent<RectTransform>();
            canvasRt.sizeDelta = new Vector2(960f, 195f);

            GameObject bgObj = new GameObject("HudNoticeBackground");
            bgObj.transform.SetParent(canvasObj.transform, false);
            RectTransform bgRt = bgObj.AddComponent<RectTransform>();
            bgRt.anchorMin = Vector2.zero;
            bgRt.anchorMax = Vector2.one;
            bgRt.offsetMin = Vector2.zero;
            bgRt.offsetMax = Vector2.zero;
            Image bgImg = bgObj.AddComponent<Image>();
            bgImg.color = new Color(0.05f, 0.07f, 0.17f, 0.94f);
            bgImg.raycastTarget = false;

            GameObject accentObj = new GameObject("HudNoticeAccentBar");
            accentObj.transform.SetParent(bgObj.transform, false);
            RectTransform accentRt = accentObj.AddComponent<RectTransform>();
            accentRt.anchorMin = new Vector2(0f, 0f);
            accentRt.anchorMax = new Vector2(0f, 1f);
            accentRt.offsetMin = Vector2.zero;
            accentRt.offsetMax = new Vector2(12f, 0f);
            Image accentImg = accentObj.AddComponent<Image>();
            accentImg.color = new Color(0.22f, 0.82f, 0.98f, 1f);
            accentImg.raycastTarget = false;

            TMP_FontAsset font = ResolveTmpFont();

            GameObject badgeObj = new GameObject("HudNoticeBadge_TMP");
            badgeObj.transform.SetParent(bgObj.transform, false);
            RectTransform badgeRt = badgeObj.AddComponent<RectTransform>();
            badgeRt.anchorMin = new Vector2(0f, 0.60f);
            badgeRt.anchorMax = new Vector2(1f, 1f);
            badgeRt.offsetMin = new Vector2(32f, 4f);
            badgeRt.offsetMax = new Vector2(-24f, -14f);
            TextMeshProUGUI badgeTmp = badgeObj.AddComponent<TextMeshProUGUI>();
            if (font != null) badgeTmp.font = font;
            badgeTmp.text = "NOTIFICATION";
            badgeTmp.fontSize = 24f;
            badgeTmp.fontStyle = FontStyles.Bold;
            badgeTmp.color = new Color(0.22f, 0.82f, 0.98f, 1f);
            badgeTmp.alignment = TextAlignmentOptions.MidlineLeft;
            badgeTmp.enableWordWrapping = false;
            badgeTmp.richText = false;
            badgeTmp.raycastTarget = false;

            GameObject msgObj = new GameObject("HudNoticeMessage_TMP");
            msgObj.transform.SetParent(bgObj.transform, false);
            RectTransform msgRt = msgObj.AddComponent<RectTransform>();
            msgRt.anchorMin = new Vector2(0f, 0f);
            msgRt.anchorMax = new Vector2(1f, 0.64f);
            msgRt.offsetMin = new Vector2(32f, 14f);
            msgRt.offsetMax = new Vector2(-24f, -2f);
            TextMeshProUGUI msgTmp = msgObj.AddComponent<TextMeshProUGUI>();
            if (font != null) msgTmp.font = font;
            msgTmp.text = "";
            msgTmp.fontSize = 28f;
            msgTmp.color = Color.white;
            msgTmp.alignment = TextAlignmentOptions.TopLeft;
            msgTmp.enableWordWrapping = true;
            msgTmp.richText = false;
            msgTmp.overflowMode = TextOverflowModes.Ellipsis;
            msgTmp.raycastTarget = false;

            AudioSource audioSrc = null;
            if (parent != null)
            {
                Transform existingAudioTf = parent.Find("HudNoticeAudio");
                GameObject audioObj = existingAudioTf != null ? existingAudioTf.gameObject : new GameObject("HudNoticeAudio");
                audioObj.transform.SetParent(parent, false);
                audioSrc = audioObj.GetComponent<AudioSource>();
                if (audioSrc == null) audioSrc = audioObj.AddComponent<AudioSource>();
                audioSrc.playOnAwake = false;
                audioSrc.loop = false;
                audioSrc.spatialBlend = 0f;
                audioSrc.volume = 0.65f;
            }

            AudioClip pushClip = AssetDatabase.LoadAssetAtPath<AudioClip>(PackageAudioDir + "/SFX_Push_Notify.wav");
            AudioClip maintClip = AssetDatabase.LoadAssetAtPath<AudioClip>(PackageAudioDir + "/SFX_Maintenance_Alert.wav");

            canvasObj.SetActive(false);

            if (subtitleCtrl != null)
            {
                subtitleCtrl.hudNoticeRoot = canvasObj;
                subtitleCtrl.hudNoticeBackgroundImage = bgImg;
                subtitleCtrl.hudNoticeAccentImage = accentImg;
                subtitleCtrl.hudNoticeBadgeText = badgeTmp;
                subtitleCtrl.hudNoticeMessageText = msgTmp;
                subtitleCtrl.hudNoticeAudio = audioSrc;
                subtitleCtrl.pushAlertClip = pushClip;
                subtitleCtrl.maintenanceAlertClip = maintClip;
                subtitleCtrl.enableHudPopups = true;
                EditorUtility.SetDirty(subtitleCtrl);
            }

            return canvasObj;
        }

        private static VRVideoUIController BuildControlPanelCanvas(
            Transform parent,
            VRVideoPlayerCore core,
            VRVideoRemoteClient remote,
            VRVideoAudioLinkBridge audioBridge,
            VRVideoScreenManager screenMgr,
            VRVideoAmbilightDriver ambilightDriver,
            VRVideoSubtitleController subtitleCtrl,
            Renderer[] screenRenderers)
        {
            GameObject canvasObj = new GameObject("ControlPanelCanvas");
            canvasObj.transform.SetParent(parent, false);
            canvasObj.transform.localPosition = new Vector3(0f, 0.55f, -0.05f);
            canvasObj.transform.localScale = new Vector3(0.002f, 0.002f, 0.002f);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.anchoredPosition3D = new Vector3(0f, 1.25f, -0.05f);
            rt.sizeDelta = new Vector2(1280f, 640f);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.06f, 0.08f, 0.12f, 0.94f);

            VRVideoUIController ui = canvasObj.AddUdonSharpComponent<VRVideoUIController>();
            ui.core = core;
            ui.remoteClient = remote;
            ui.audioLinkBridge = audioBridge;
            ui.screenManager = screenMgr;
            ui.ambilightDriver = ambilightDriver;
            ui.subtitleController = subtitleCtrl;
            ui.visualizerTargetRenderers = screenRenderers;

            // ---- Header Labels (Single-Line Ellipsis) ----
            ui.titleText = CreateLabel(canvasObj.transform, "TitleText", "VR-Video Ready", new Vector2(-310, 286), new Vector2(620, 34), 22);
            ui.titleText.enableWordWrapping = false;
            ui.titleText.overflowMode = TextOverflowModes.Ellipsis;
            ui.statusText = CreateLabel(canvasObj.transform, "StatusText", "Idle", new Vector2(380, 286), new Vector2(460, 30), 18);
            ui.statusText.enableWordWrapping = false;
            ui.statusText.overflowMode = TextOverflowModes.Ellipsis;
            ui.noticeText = CreateLabel(canvasObj.transform, "NoticeText", "Direct Player", new Vector2(-310, 254), new Vector2(620, 22), 14);
            ui.noticeText.enableWordWrapping = false;
            ui.noticeText.overflowMode = TextOverflowModes.Ellipsis;
            ui.errorText = CreateLabel(canvasObj.transform, "ErrorText", "", new Vector2(380, 254), new Vector2(460, 22), 14);
            ui.errorText.enableWordWrapping = false;
            ui.errorText.overflowMode = TextOverflowModes.Ellipsis;

            // ---- Top 4-Tab Switcher Bar ----
            Button tabCtrlBtn;
            CreateButtonWithRef(canvasObj.transform, "TabControlBtn", "Control", new Vector2(-462, 212), new Vector2(296, 40), ui, "OnTabControlPressed", out tabCtrlBtn);
            ui.tabControlBg = tabCtrlBtn.GetComponent<Image>();

            Button tabPlBtn;
            CreateButtonWithRef(canvasObj.transform, "TabPlaylistsBtn", "Playlists", new Vector2(-154, 212), new Vector2(296, 40), ui, "OnTabPlaylistsPressed", out tabPlBtn);
            ui.tabPlaylistsBg = tabPlBtn.GetComponent<Image>();

            Button tabSrvBtn;
            ui.tabServerListsLabel = CreateButtonWithRef(canvasObj.transform, "TabServerListsBtn", "Server Lists", new Vector2(154, 212), new Vector2(296, 40), ui, "OnTabServerListsPressed", out tabSrvBtn);
            ui.tabServerListsBg = tabSrvBtn.GetComponent<Image>();

            Button tabDispBtn;
            CreateButtonWithRef(canvasObj.transform, "TabDisplayRemoteBtn", "Display & Remote", new Vector2(462, 212), new Vector2(296, 40), ui, "OnTabDisplayRemotePressed", out tabDispBtn);
            ui.tabDisplayRemoteBg = tabDispBtn.GetComponent<Image>();

            // ---- Tab 0: Control, Fair-Play, Chapters & Approval ----
            GameObject tabCtrl = CreateTabContainer(canvasObj.transform, "TabControlPanel");
            ui.tabControlPanel = tabCtrl;

            ui.urlInputField = CreateUrlInputField(tabCtrl.transform, "UrlInputField", new Vector2(-115, 148), new Vector2(970, 44), ui);
            ui.inputModeLabel = CreateButton(tabCtrl.transform, "InputModeBtn", "Mode: Play Now", new Vector2(490, 148), new Vector2(220, 44), ui, "OnToggleInputMode");

            ui.seekSlider = CreateSlider(tabCtrl.transform, "SeekSlider", new Vector2(-140, 92), new Vector2(920, 26), ui, "OnSeekSliderChanged");
            ui.timeText = CreateLabel(tabCtrl.transform, "TimeText", "00:00 / 00:00", new Vector2(470, 92), new Vector2(260, 28), 18);

            CreateButton(tabCtrl.transform, "PlayPauseBtn", "Play / Pause", new Vector2(-540, 32), new Vector2(120, 44), ui, "OnPlayPausePressed");
            CreateButton(tabCtrl.transform, "StopBtn", "Stop", new Vector2(-431, 32), new Vector2(82, 44), ui, "OnStopPressed");
            CreateButton(tabCtrl.transform, "NextBtn", "Next", new Vector2(-341, 32), new Vector2(82, 44), ui, "OnNextPressed");
            CreateButton(tabCtrl.transform, "ReloadBtn", "Reload", new Vector2(-247, 32), new Vector2(90, 44), ui, "OnReloadPressed");
            ui.loopModeLabel = CreateButton(tabCtrl.transform, "LoopBtn", "Loop: Off", new Vector2(-132, 32), new Vector2(124, 44), ui, "OnCycleLoopModeClicked");
            Button abLoopBtn;
            ui.abLoopLabel = CreateButtonWithRef(tabCtrl.transform, "AbLoopBtn", "A-B: Off", new Vector2(2, 32), new Vector2(128, 44), ui, "OnMarkAbLoopClicked", out abLoopBtn);
            abLoopBtn.GetComponent<Image>().color = new Color(0.30f, 0.18f, 0.46f, 1f);
            ui.lockLabel = CreateButton(tabCtrl.transform, "LockBtn", "Lock: Everyone", new Vector2(155, 32), new Vector2(162, 44), ui, "OnLockPressed");
            ui.backendLabel = CreateButton(tabCtrl.transform, "BackendBtn", "Backend: Auto", new Vector2(326, 32), new Vector2(164, 44), ui, "OnCycleBackendPressed");
            ui.visualizerModeLabel = CreateButton(tabCtrl.transform, "VisBtn", "Vis: Spectrum", new Vector2(508, 32), new Vector2(184, 44), ui, "OnCycleVisualizerModePressed");

            CreateButton(tabCtrl.transform, "MuteBtn", "Mute", new Vector2(-535, -28), new Vector2(130, 42), ui, "OnMutePressed");
            ui.volumeSlider = CreateSlider(tabCtrl.transform, "VolumeSlider", new Vector2(-265, -28), new Vector2(370, 24), ui, "OnVolumeSliderChanged");
            CreateButton(tabCtrl.transform, "ClearQueueBtn", "Clear Queue", new Vector2(10, -28), new Vector2(145, 42), ui, "OnClearQueuePressed");
            CreateButton(tabCtrl.transform, "SyncNs8Btn", "Sync NS8", new Vector2(165, -28), new Vector2(135, 42), ui, "OnRefreshCatalogPressed");
            CreateButton(tabCtrl.transform, "OpenServerListsShortcut", "Server Lists >", new Vector2(330, -28), new Vector2(175, 42), ui, "OnTabServerListsPressed");
            CreateButton(tabCtrl.transform, "OpenDisplayShortcut", "Display / QR >", new Vector2(515, -28), new Vector2(170, 42), ui, "OnTabDisplayRemotePressed");

            // Compact Fair-Play, SponsorBlock & Chapters Row
            ui.fairQueueLabel = CreateButton(tabCtrl.transform, "FairQueueBtn", "Fair Queue: Off", new Vector2(-515, -90), new Vector2(170, 42), ui, "OnToggleFairQueuePressed");
            ui.voteSkipLabel = CreateButton(tabCtrl.transform, "VoteSkipBtn", "Vote Skip (0/1)", new Vector2(-335, -90), new Vector2(170, 42), ui, "OnVoteSkipPressed");
            ui.sponsorSkipLabel = CreateButton(tabCtrl.transform, "SponsorSkipBtn", "Sponsors: Off", new Vector2(-145, -90), new Vector2(190, 42), ui, "OnToggleSponsorSkipPressed");
            CreateButton(tabCtrl.transform, "PrevChapterBtn", "< Ch", new Vector2(5, -90), new Vector2(90, 42), ui, "OnPrevChapterPressed");
            ui.chapterLabel = CreateLabel(tabCtrl.transform, "ChapterLabel", "Chapters: None", new Vector2(280, -90), new Vector2(440, 36), 15);
            ui.chapterLabel.alignment = TextAlignmentOptions.Center;
            ui.chapterLabel.enableWordWrapping = false;
            ui.chapterLabel.overflowMode = TextOverflowModes.Ellipsis;
            CreateButton(tabCtrl.transform, "NextChapterBtn", "Ch >", new Vector2(555, -90), new Vector2(90, 42), ui, "OnNextChapterPressed");

            // Conditional Pending Approval Queue Bar (visible when LOCK_APPROVAL has pending items)
            GameObject pendingBar = new GameObject("PendingApprovalBar");
            pendingBar.transform.SetParent(tabCtrl.transform, false);
            RectTransform pendingRt = pendingBar.AddComponent<RectTransform>();
            pendingRt.anchoredPosition = new Vector2(0f, -152f);
            pendingRt.sizeDelta = new Vector2(1200f, 44f);
            Image pendingBg = pendingBar.AddComponent<Image>();
            pendingBg.color = new Color(0.18f, 0.14f, 0.06f, 0.95f);

            ui.pendingApprovalBar = pendingBar;
            ui.pendingApprovalLabel = CreateLabel(pendingBar.transform, "PendingApprovalLabel", "Pending: None", new Vector2(-135, 0), new Vector2(900, 36), 16);
            ui.pendingApprovalLabel.enableWordWrapping = false;
            ui.pendingApprovalLabel.overflowMode = TextOverflowModes.Ellipsis;

            Button approveBtn;
            CreateButtonWithRef(pendingBar.transform, "ApprovePendingBtn", "Approve", new Vector2(400, 0), new Vector2(130, 36), ui, "OnApprovePendingPressed", out approveBtn);
            approveBtn.GetComponent<Image>().color = new Color(0.10f, 0.45f, 0.24f, 1f);

            Button rejectBtn;
            CreateButtonWithRef(pendingBar.transform, "RejectPendingBtn", "Reject", new Vector2(535, 0), new Vector2(120, 36), ui, "OnRejectPendingPressed", out rejectBtn);
            rejectBtn.GetComponent<Image>().color = new Color(0.54f, 0.14f, 0.18f, 1f);

            pendingBar.SetActive(false);

            ui.queueSummaryText = CreateLabel(tabCtrl.transform, "QueueSummary", "Queue: Empty", new Vector2(0, -214), new Vector2(1200, 32), 18);
            ui.queueSummaryText.enableWordWrapping = false;
            ui.queueSummaryText.overflowMode = TextOverflowModes.Ellipsis;

            // ---- Tab 1: Playlists Panel (with In-World VR Search & Media-Type Filter) ----
            GameObject tabPl = CreateTabContainer(canvasObj.transform, "TabPlaylistsPanel");
            ui.tabPlaylistsPanel = tabPl;

            // Row 1 (y = +154, h = 36)
            CreateButton(tabPl.transform, "PlaylistBtn", "Playlist >", new Vector2(-505, 154), new Vector2(170, 36), ui, "OnNextPlaylistPressed");
            ui.pageLabel = CreateLabel(tabPl.transform, "PageLabel", "Local Playlist (1/1)", new Vector2(-180, 154), new Vector2(430, 32), 18);
            ui.pageLabel.enableWordWrapping = false;
            ui.pageLabel.overflowMode = TextOverflowModes.Ellipsis;
            CreateButton(tabPl.transform, "PrevPageBtn", "< Page", new Vector2(140, 154), new Vector2(120, 36), ui, "OnPrevPagePressed");
            CreateButton(tabPl.transform, "NextPageBtn", "Page >", new Vector2(275, 154), new Vector2(120, 36), ui, "OnNextPagePressed");
            CreateButton(tabPl.transform, "PlModeBtn", "Play / Queue", new Vector2(415, 154), new Vector2(135, 36), ui, "OnToggleInputMode");
            CreateButton(tabPl.transform, "RefreshBtn", "Sync", new Vector2(545, 154), new Vector2(100, 36), ui, "OnRefreshCatalogPressed");

            // Row 2 (y = +108, h = 34): VR Search + Clear + Media-Type Filter + Compact Hint
            ui.playlistFilterInput = CreateSearchInputField(
                tabPl.transform,
                "PlaylistFilterInput",
                "Search playlist tracks (VR keyboard)...",
                new Vector2(-235f, 108f),
                new Vector2(710f, 34f),
                ui,
                "OnPlaylistFilterChanged");
            CreateButton(tabPl.transform, "PlClearFilterBtn", "Clear", new Vector2(170f, 108f), new Vector2(82f, 34f), ui, "OnClearPlaylistFilterPressed");
            ui.playlistTypeFilterLabel = CreateButton(tabPl.transform, "PlTypeFilterBtn", "Filter: All", new Vector2(345f, 108f), new Vector2(240f, 34f), ui, "OnCyclePlaylistTypeFilterPressed");
            TextMeshProUGUI plFilterHint = CreateLabel(tabPl.transform, "PlFilterHint", "VR Search & Filter", new Vector2(535f, 108f), new Vector2(120f, 30f), 12f);
            plFilterHint.alignment = TextAlignmentOptions.Center;
            plFilterHint.color = new Color(0.62f, 0.76f, 0.90f, 1f);
            plFilterHint.enableWordWrapping = false;
            plFilterHint.overflowMode = TextOverflowModes.Ellipsis;

            ui.trackRowButtons = new Button[8];
            ui.trackRowLabels = new TextMeshProUGUI[8];
            for (int i = 0; i < 8; i++)
            {
                int col = i / 4;
                int row = i % 4;
                float x = col == 0 ? -305f : 305f;
                float y = 50f - row * 64f;
                Button rowBtn;
                TextMeshProUGUI rowLabel = CreateButtonWithRef(
                    tabPl.transform,
                    "TrackRow" + i,
                    "-",
                    new Vector2(x, y),
                    new Vector2(585f, 54f),
                    ui,
                    "OnTrackRow" + i,
                    out rowBtn);
                rowLabel.alignment = TextAlignmentOptions.MidlineLeft;
                rowLabel.enableWordWrapping = false;
                rowLabel.overflowMode = TextOverflowModes.Ellipsis;
                ui.trackRowButtons[i] = rowBtn;
                ui.trackRowLabels[i] = rowLabel;
            }

            // ---- Tab 2: Server Lists Panel (NS8 Jellyfin / JSON Catalogs + VR Search & A-Z Quick-Jump) ----
            GameObject tabSrv = CreateTabContainer(canvasObj.transform, "TabServerListsPanel");
            ui.tabServerListsPanel = tabSrv;

            // Row 1 (y = +158, h = 36)
            CreateButton(tabSrv.transform, "PrevSrvListBtn", "< List", new Vector2(-530, 158), new Vector2(120, 36), ui, "OnPrevServerListPressed");
            ui.serverListHeaderLabel = CreateLabel(tabSrv.transform, "ServerListHeader", "Server Lists", new Vector2(-110, 158), new Vector2(680, 32), 19);
            ui.serverListHeaderLabel.alignment = TextAlignmentOptions.Center;
            ui.serverListHeaderLabel.enableWordWrapping = false;
            ui.serverListHeaderLabel.overflowMode = TextOverflowModes.Ellipsis;
            CreateButton(tabSrv.transform, "NextSrvListBtn", "List >", new Vector2(310, 158), new Vector2(120, 36), ui, "OnNextServerListPressed");
            CreateButton(tabSrv.transform, "SrvModeBtn", "Play / Queue", new Vector2(445, 158), new Vector2(125, 36), ui, "OnToggleInputMode");
            CreateButton(tabSrv.transform, "SrvSyncBtn", "Sync", new Vector2(560, 158), new Vector2(85, 36), ui, "OnRefreshCatalogPressed");

            // Row 2 (y = +116, h = 34): Global VR Search + Clear + 5 A-Z Quick-Jump Buckets + All
            ui.serverListFilterInput = CreateSearchInputField(
                tabSrv.transform,
                "ServerListFilterInput",
                "Search ALL items or series (VR keyboard)...",
                new Vector2(-335f, 116f),
                new Vector2(505f, 34f),
                ui,
                "OnServerListFilterChanged");
            CreateButton(tabSrv.transform, "SrvClearFilterBtn", "Clear", new Vector2(-42f, 116f), new Vector2(68f, 34f), ui, "OnClearServerListFilterPressed");
            CreateButton(tabSrv.transform, "SrvJumpADBtn", "A-D", new Vector2(48f, 116f), new Vector2(92f, 34f), ui, "OnServerJumpBucket0");
            CreateButton(tabSrv.transform, "SrvJumpEIBtn", "E-I", new Vector2(146f, 116f), new Vector2(92f, 34f), ui, "OnServerJumpBucket1");
            CreateButton(tabSrv.transform, "SrvJumpJNBtn", "J-N", new Vector2(244f, 116f), new Vector2(92f, 34f), ui, "OnServerJumpBucket2");
            CreateButton(tabSrv.transform, "SrvJumpOSBtn", "O-S", new Vector2(342f, 116f), new Vector2(92f, 34f), ui, "OnServerJumpBucket3");
            CreateButton(tabSrv.transform, "SrvJumpTZBtn", "T-Z", new Vector2(440f, 116f), new Vector2(92f, 34f), ui, "OnServerJumpBucket4");
            CreateButton(tabSrv.transform, "SrvJumpAllBtn", "All", new Vector2(540f, 116f), new Vector2(88f, 34f), ui, "OnClearServerListFilterPressed");

            // Row 3 (y = +76, h = 32): Conditional Back-to-Series + Pagination Controls (zero overlap)
            Button backToSeriesBtn;
            ui.serverBackToSeriesLabel = CreateButtonWithRef(
                tabSrv.transform,
                "ServerBackToSeriesBtn",
                "< Series",
                new Vector2(-540f, 76f),
                new Vector2(110f, 32f),
                ui,
                "OnServerBackToSeriesPressed",
                out backToSeriesBtn);
            backToSeriesBtn.GetComponent<Image>().color = new Color(0.10f, 0.46f, 0.34f, 1f);
            ui.serverBackToSeriesButton = backToSeriesBtn.gameObject;
            backToSeriesBtn.gameObject.SetActive(false);

            CreateButton(tabSrv.transform, "SrvPrev5Btn", "<<", new Vector2(-435f, 76f), new Vector2(78f, 32f), ui, "OnServerPagePrev5Pressed");
            CreateButton(tabSrv.transform, "SrvPrevBtn", "< Page", new Vector2(-332f, 76f), new Vector2(108f, 32f), ui, "OnServerPagePrevPressed");
            ui.serverListPageLabel = CreateLabel(tabSrv.transform, "ServerListPageLabel", "Page 1 / 1", new Vector2(0f, 76f), new Vector2(440f, 28f), 15);
            ui.serverListPageLabel.alignment = TextAlignmentOptions.Center;
            ui.serverListPageLabel.enableWordWrapping = false;
            ui.serverListPageLabel.overflowMode = TextOverflowModes.Ellipsis;
            CreateButton(tabSrv.transform, "SrvNextBtn", "Page >", new Vector2(332f, 76f), new Vector2(108f, 32f), ui, "OnServerPageNextPressed");
            CreateButton(tabSrv.transform, "SrvNext5Btn", ">>", new Vector2(435f, 76f), new Vector2(78f, 32f), ui, "OnServerPageNext5Pressed");

            ui.serverRowButtons = new Button[8];
            ui.serverRowLabels = new TextMeshProUGUI[8];
            for (int i = 0; i < 8; i++)
            {
                int col = i / 4;
                int row = i % 4;
                float x = col == 0 ? -305f : 305f;
                float y = 24f - row * 60f;
                Button sBtn;
                TextMeshProUGUI sLabel = CreateButtonWithRef(
                    tabSrv.transform,
                    "ServerRow" + i,
                    "-",
                    new Vector2(x, y),
                    new Vector2(585f, 50f),
                    ui,
                    "OnServerRow" + i,
                    out sBtn);
                sLabel.alignment = TextAlignmentOptions.MidlineLeft;
                sLabel.fontSize = 14;
                sLabel.enableWordWrapping = false;
                sLabel.overflowMode = TextOverflowModes.Ellipsis;
                ui.serverRowButtons[i] = sBtn;
                ui.serverRowLabels[i] = sLabel;
            }

            // ---- Tab 3: Display, Comfort, Karaoke & Smartphone Web-Remote (QR + World PIN) ----
            GameObject tabDisp = CreateTabContainer(canvasObj.transform, "TabDisplayRemotePanel");
            ui.tabDisplayRemotePanel = tabDisp;

            // Left Column: Display, Comfort, Subtitles & Karaoke Stage Controls
            TextMeshProUGUI leftHeader = CreateLabel(tabDisp.transform, "DisplayHeader", "DISPLAY, COMFORT & KARAOKE (LOCAL)", new Vector2(-285, 156), new Vector2(620, 26), 15);
            leftHeader.color = new Color(0.49f, 0.83f, 0.99f, 1f);
            leftHeader.fontStyle = FontStyles.Bold;

            ui.stereoModeLabel = CreateButton(tabDisp.transform, "StereoModeBtn", "3D: 2D", new Vector2(-445, 114), new Vector2(300, 42), ui, "OnCycleStereoModePressed");
            ui.aspectModeLabel = CreateButton(tabDisp.transform, "AspectModeBtn", "Aspect: Auto", new Vector2(-125, 114), new Vector2(300, 42), ui, "OnCycleAspectModePressed");

            ui.ambilightLabel = CreateButton(tabDisp.transform, "AmbilightBtn", "Ambilight: Subtle", new Vector2(-445, 62), new Vector2(300, 42), ui, "OnCycleAmbilightPressed");
            ui.spatialAudioLabel = CreateButton(tabDisp.transform, "SpatialAudioBtn", "Audio: 2D Global", new Vector2(-125, 62), new Vector2(300, 42), ui, "OnToggleSpatialAudioPressed");

            ui.ccLabel = CreateButton(tabDisp.transform, "CcToggleBtn", "CC: Off", new Vector2(-445, 10), new Vector2(300, 42), ui, "OnToggleSubtitlesPressed");
            ui.ccFontSizeLabel = CreateButton(tabDisp.transform, "CcFontSizeBtn", "CC Size: M", new Vector2(-125, 10), new Vector2(300, 42), ui, "OnCycleCcFontSizePressed");

            // Karaoke 3-Line Stage Mode & Lyrics Sync Offset Row (-0.25s / Sync Reset / +0.25s)
            Button karaokeBtn;
            ui.karaokeModeLabel = CreateButtonWithRef(tabDisp.transform, "KaraokeModeBtn", "Karaoke: Off", new Vector2(-474, -42), new Vector2(242, 42), ui, "OnToggleKaraokeModePressed", out karaokeBtn);
            karaokeBtn.GetComponent<Image>().color = new Color(0.32f, 0.16f, 0.48f, 1f);
            CreateButton(tabDisp.transform, "LyricsOffsetMinusBtn", "-0.25s", new Vector2(-298, -42), new Vector2(92, 42), ui, "OnLyricsOffsetMinusPressed");
            ui.lyricsOffsetLabel = CreateButton(tabDisp.transform, "LyricsOffsetResetBtn", "Sync: 0.00s", new Vector2(-160, -42), new Vector2(168, 42), ui, "OnResetLyricsOffsetPressed");
            CreateButton(tabDisp.transform, "LyricsOffsetPlusBtn", "+0.25s", new Vector2(-21, -42), new Vector2(92, 42), ui, "OnLyricsOffsetPlusPressed");

            CreateLabel(tabDisp.transform, "BrightnessLabel", "Brightness", new Vector2(-525, -104), new Vector2(140, 28), 16);
            ui.brightnessSlider = CreateSlider(tabDisp.transform, "BrightnessSlider", new Vector2(-210, -104), new Vector2(450, 24), ui, "OnBrightnessSliderChanged");
            ui.brightnessSlider.minValue = 0f;
            ui.brightnessSlider.maxValue = 2f;
            ui.brightnessSlider.value = 1f;

            CreateLabel(tabDisp.transform, "GammaLabel", "Gamma", new Vector2(-525, -152), new Vector2(140, 28), 16);
            ui.gammaSlider = CreateSlider(tabDisp.transform, "GammaSlider", new Vector2(-210, -152), new Vector2(450, 24), ui, "OnGammaSliderChanged");
            ui.gammaSlider.minValue = 0.6f;
            ui.gammaSlider.maxValue = 1.6f;
            ui.gammaSlider.value = 1f;

            TextMeshProUGUI localNote = CreateLabel(tabDisp.transform, "ComfortNote", "Local comfort, karaoke & sync apply only to your headset.", new Vector2(-285, -208), new Vector2(620, 26), 14);
            localNote.color = new Color(0.62f, 0.72f, 0.84f, 1f);

            // Right Column: Smartphone Web-Remote, Live QR Card & In-World Room PIN Lock
            GameObject remoteCard = new GameObject("WebRemoteCard");
            remoteCard.transform.SetParent(tabDisp.transform, false);
            RectTransform remoteCardRt = remoteCard.AddComponent<RectTransform>();
            remoteCardRt.anchoredPosition = new Vector2(335f, -34f);
            remoteCardRt.sizeDelta = new Vector2(530f, 412f);
            Image remoteCardBg = remoteCard.AddComponent<Image>();
            remoteCardBg.color = new Color(0.09f, 0.12f, 0.18f, 0.94f);

            TextMeshProUGUI rightHeader = CreateLabel(tabDisp.transform, "RemoteHeader", "SMARTPHONE WEB REMOTE (QR + WORLD PIN)", new Vector2(335, 152), new Vector2(500, 26), 15);
            rightHeader.alignment = TextAlignmentOptions.Center;
            rightHeader.color = new Color(0.43f, 0.91f, 0.72f, 1f);
            rightHeader.fontStyle = FontStyles.Bold;

            CreateButton(tabDisp.transform, "PrevRemoteRoomBtn", "<", new Vector2(108, 110), new Vector2(58, 38), ui, "OnPrevRemoteRoomPressed");
            ui.remoteRoomLabel = CreateLabel(tabDisp.transform, "RemoteRoomLabel", "Web Remote: Off", new Vector2(252, 110), new Vector2(216, 36), 15);
            ui.remoteRoomLabel.alignment = TextAlignmentOptions.Center;
            ui.remoteRoomLabel.enableWordWrapping = false;
            ui.remoteRoomLabel.overflowMode = TextOverflowModes.Ellipsis;
            CreateButton(tabDisp.transform, "NextRemoteRoomBtn", ">", new Vector2(396, 110), new Vector2(58, 38), ui, "OnNextRemoteRoomPressed");
            Button newFreeRoomBtn;
            TextMeshProUGUI newFreeRoomLabel = CreateButtonWithRef(tabDisp.transform, "NewFreeRemoteRoomBtn", "New Room", new Vector2(482, 110), new Vector2(100, 38), ui, "OnNewFreeRemoteRoomPressed", out newFreeRoomBtn);
            newFreeRoomBtn.GetComponent<Image>().color = new Color(0.10f, 0.45f, 0.34f, 1f);
            newFreeRoomLabel.fontSize = 14;
            CreateButton(tabDisp.transform, "DisableRemoteRoomBtn", "Off", new Vector2(564, 110), new Vector2(50, 38), ui, "OnDisableRemoteRoomPressed");

            // QR Backdrop + 180x180 RawImage
            GameObject qrBox = new GameObject("QrCodeFrame");
            qrBox.transform.SetParent(tabDisp.transform, false);
            RectTransform qrBoxRt = qrBox.AddComponent<RectTransform>();
            qrBoxRt.anchoredPosition = new Vector2(335f, -12f);
            qrBoxRt.sizeDelta = new Vector2(192f, 192f);
            Image qrBoxImg = qrBox.AddComponent<Image>();
            qrBoxImg.color = new Color(0.13f, 0.17f, 0.24f, 1f);

            TextMeshProUGUI qrPlaceholder = CreateLabel(qrBox.transform, "QrPlaceholderLabel", "Select Room 1-512\nto load QR code", Vector2.zero, new Vector2(176, 60), 14);
            qrPlaceholder.alignment = TextAlignmentOptions.Center;
            qrPlaceholder.color = new Color(0.62f, 0.72f, 0.84f, 1f);

            GameObject qrImgObj = new GameObject("RemoteQrImage");
            qrImgObj.transform.SetParent(qrBox.transform, false);
            RectTransform qrImgRt = qrImgObj.AddComponent<RectTransform>();
            qrImgRt.anchoredPosition = Vector2.zero;
            qrImgRt.sizeDelta = new Vector2(180f, 180f);
            RawImage qrRaw = qrImgObj.AddComponent<RawImage>();
            qrRaw.color = Color.white;
            qrRaw.enabled = false;
            ui.remoteQrImage = qrRaw;

            // In-World Room PIN Lock Row (Master/Owner Only; PIN visible only in VRChat)
            ui.worldPinValueLabel = CreateLabel(tabDisp.transform, "WorldPinValueLabel", "WORLD PIN: OFF", new Vector2(185f, -134f), new Vector2(210f, 36f), 16f);
            ui.worldPinValueLabel.alignment = TextAlignmentOptions.Center;
            ui.worldPinValueLabel.color = new Color(0.99f, 0.83f, 0.30f, 1f);
            ui.worldPinValueLabel.fontStyle = FontStyles.Bold;
            ui.worldPinValueLabel.enableWordWrapping = false;
            ui.worldPinValueLabel.overflowMode = TextOverflowModes.Ellipsis;

            Button worldPinToggleBtn;
            ui.worldPinToggleLabel = CreateButtonWithRef(tabDisp.transform, "WorldPinToggleBtn", "World PIN: OFF", new Vector2(380f, -134f), new Vector2(162f, 36f), ui, "OnToggleWorldPinPressed", out worldPinToggleBtn);
            worldPinToggleBtn.GetComponent<Image>().color = new Color(0.42f, 0.28f, 0.08f, 1f);
            ui.worldPinToggleLabel.fontSize = 14f;

            Button regenPinBtn;
            TextMeshProUGUI regenPinLabel = CreateButtonWithRef(tabDisp.transform, "RegenWorldPinBtn", "New PIN", new Vector2(528f, -134f), new Vector2(116f, 36f), ui, "OnRegenerateWorldPinPressed", out regenPinBtn);
            regenPinBtn.GetComponent<Image>().color = new Color(0.24f, 0.28f, 0.40f, 1f);
            regenPinLabel.fontSize = 14f;

            ui.remoteUrlLabel = null;
            ui.remoteUrlInputField = CreateReadOnlyCopyField(
                tabDisp.transform,
                "RemoteUrlInputField",
                "Select Room 1-512 to connect phone remote",
                new Vector2(335f, -188f),
                new Vector2(490f, 40f),
                14.5f);

            // ---- Always-Visible Side QR Remote Wing (Right Edge of ControlPanelCanvas) ----
            GameObject sideQrPanel = new GameObject("SideQrRemotePanel");
            sideQrPanel.transform.SetParent(canvasObj.transform, false);
            RectTransform sideQrRt = sideQrPanel.AddComponent<RectTransform>();
            sideQrRt.anchoredPosition = new Vector2(825f, 0f);
            sideQrRt.sizeDelta = new Vector2(330f, 640f);
            Image sideQrBg = sideQrPanel.AddComponent<Image>();
            sideQrBg.color = new Color(0.06f, 0.09f, 0.14f, 0.95f);
            ui.sideQrPanel = sideQrPanel;

            GameObject sideAccentObj = new GameObject("SideQrAccentStrip");
            sideAccentObj.transform.SetParent(sideQrPanel.transform, false);
            RectTransform sideAccentRt = sideAccentObj.AddComponent<RectTransform>();
            sideAccentRt.anchorMin = new Vector2(0f, 1f);
            sideAccentRt.anchorMax = new Vector2(1f, 1f);
            sideAccentRt.offsetMin = new Vector2(0f, -8f);
            sideAccentRt.offsetMax = Vector2.zero;
            Image sideAccentImg = sideAccentObj.AddComponent<Image>();
            sideAccentImg.color = new Color(0.20f, 0.83f, 0.60f, 1f);

            TextMeshProUGUI sideHeader = CreateLabel(sideQrPanel.transform, "SideQrHeader", "WEB REMOTE (YT/TWITCH/SC)", new Vector2(0f, 282f), new Vector2(304f, 30f), 15.5f);
            sideHeader.alignment = TextAlignmentOptions.Center;
            sideHeader.color = new Color(0.20f, 0.88f, 0.68f, 1f);
            sideHeader.fontStyle = FontStyles.Bold;
            sideHeader.enableWordWrapping = false;
            sideHeader.overflowMode = TextOverflowModes.Ellipsis;

            TextMeshProUGUI sideSubtitle = CreateLabel(sideQrPanel.transform, "SideQrSubtitle", "PC, Quest & iOS (Spotify + Karaoke)", new Vector2(0f, 252f), new Vector2(304f, 24f), 12.5f);
            sideSubtitle.alignment = TextAlignmentOptions.Center;
            sideSubtitle.color = new Color(0.72f, 0.80f, 0.90f, 1f);
            sideSubtitle.enableWordWrapping = false;
            sideSubtitle.overflowMode = TextOverflowModes.Ellipsis;

            CreateButton(sideQrPanel.transform, "SidePrevRemoteRoomBtn", "<", new Vector2(-124f, 204f), new Vector2(46f, 38f), ui, "OnPrevRemoteRoomPressed");
            ui.sideQrRoomLabel = CreateLabel(sideQrPanel.transform, "SideQrRoomLabel", "Room 01", new Vector2(0f, 204f), new Vector2(190f, 36f), 16f);
            ui.sideQrRoomLabel.alignment = TextAlignmentOptions.Center;
            ui.sideQrRoomLabel.fontStyle = FontStyles.Bold;
            ui.sideQrRoomLabel.enableWordWrapping = false;
            ui.sideQrRoomLabel.overflowMode = TextOverflowModes.Ellipsis;
            CreateButton(sideQrPanel.transform, "SideNextRemoteRoomBtn", ">", new Vector2(124f, 204f), new Vector2(46f, 38f), ui, "OnNextRemoteRoomPressed");

            GameObject sideQrCard = new GameObject("SideQrCardBackdrop");
            sideQrCard.transform.SetParent(sideQrPanel.transform, false);
            RectTransform sideQrCardRt = sideQrCard.AddComponent<RectTransform>();
            sideQrCardRt.anchoredPosition = new Vector2(0f, 48f);
            sideQrCardRt.sizeDelta = new Vector2(246f, 246f);
            Image sideQrCardImg = sideQrCard.AddComponent<Image>();
            sideQrCardImg.color = Color.white;

            TextMeshProUGUI sideQrPlaceholder = CreateLabel(sideQrCard.transform, "SideQrPlaceholderLabel", "Loading QR...", Vector2.zero, new Vector2(210f, 48f), 15f);
            sideQrPlaceholder.alignment = TextAlignmentOptions.Center;
            sideQrPlaceholder.color = new Color(0.20f, 0.25f, 0.34f, 1f);

            GameObject sideQrImgObj = new GameObject("SideQrImage");
            sideQrImgObj.transform.SetParent(sideQrCard.transform, false);
            RectTransform sideQrImgRt = sideQrImgObj.AddComponent<RectTransform>();
            sideQrImgRt.anchoredPosition = Vector2.zero;
            sideQrImgRt.sizeDelta = new Vector2(230f, 230f);
            RawImage sideQrRaw = sideQrImgObj.AddComponent<RawImage>();
            sideQrRaw.color = Color.white;
            sideQrRaw.enabled = false;
            ui.sideQrImage = sideQrRaw;

            ui.sideQrUrlLabel = null;
            ui.sideQrUrlInputField = CreateReadOnlyCopyField(
                sideQrPanel.transform,
                "SideQrUrlInputField",
                "Select Room 1-512",
                new Vector2(0f, -106f),
                new Vector2(300f, 40f),
                13.5f);

            ui.sideQrWorldPinLabel = CreateLabel(sideQrPanel.transform, "SideQrWorldPinLabel", "World PIN: OFF (Open)", new Vector2(0f, -152f), new Vector2(300f, 30f), 15f);
            ui.sideQrWorldPinLabel.alignment = TextAlignmentOptions.Center;
            ui.sideQrWorldPinLabel.color = new Color(0.99f, 0.83f, 0.30f, 1f);
            ui.sideQrWorldPinLabel.fontStyle = FontStyles.Bold;
            ui.sideQrWorldPinLabel.enableWordWrapping = false;
            ui.sideQrWorldPinLabel.overflowMode = TextOverflowModes.Ellipsis;

            Button sideNewRoomBtn;
            TextMeshProUGUI sideNewRoomLabel = CreateButtonWithRef(
                sideQrPanel.transform,
                "SideNewFreeRemoteRoomBtn",
                "New Room",
                new Vector2(-76f, -196f),
                new Vector2(144f, 36f),
                ui,
                "OnNewFreeRemoteRoomPressed",
                out sideNewRoomBtn);
            sideNewRoomBtn.GetComponent<Image>().color = new Color(0.10f, 0.45f, 0.34f, 1f);
            sideNewRoomLabel.fontSize = 14f;

            Button sidePinBtn;
            TextMeshProUGUI sidePinLabel = CreateButtonWithRef(
                sideQrPanel.transform,
                "SideWorldPinToggleBtn",
                "World PIN",
                new Vector2(76f, -196f),
                new Vector2(144f, 36f),
                ui,
                "OnToggleWorldPinPressed",
                out sidePinBtn);
            sidePinBtn.GetComponent<Image>().color = new Color(0.42f, 0.28f, 0.08f, 1f);
            sidePinLabel.fontSize = 14f;

            GameObject sideDividerObj = new GameObject("SideQrDivider");
            sideDividerObj.transform.SetParent(sideQrPanel.transform, false);
            RectTransform sideDividerRt = sideDividerObj.AddComponent<RectTransform>();
            sideDividerRt.anchoredPosition = new Vector2(0f, -228f);
            sideDividerRt.sizeDelta = new Vector2(276f, 2f);
            Image sideDividerImg = sideDividerObj.AddComponent<Image>();
            sideDividerImg.color = new Color(0.20f, 0.83f, 0.60f, 0.30f);

            TextMeshProUGUI sideFooter = CreateLabel(sideQrPanel.transform, "SideQrFooterLabel", "Click URL to copy or scan QR!", new Vector2(0f, -270f), new Vector2(298f, 52f), 14f);
            sideFooter.alignment = TextAlignmentOptions.Center;
            sideFooter.color = new Color(0.84f, 0.94f, 0.90f, 1f);
            sideFooter.fontStyle = FontStyles.Bold;
            sideFooter.enableWordWrapping = true;
            sideFooter.overflowMode = TextOverflowModes.Ellipsis;

            tabPl.SetActive(false);
            tabSrv.SetActive(false);
            tabDisp.SetActive(false);

            return ui;
        }

        private static GameObject CreateTabContainer(Transform parent, string name)
        {
            GameObject go = new GameObject(name);
            go.transform.SetParent(parent, false);
            RectTransform rt = go.AddComponent<RectTransform>();
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
            return go;
        }

        private static void SetSerializedEnumByName(UnityEngine.Object target, string propertyName, string enumEntryName)
        {
            if (target == null) return;
            SerializedObject so = new SerializedObject(target);
            SerializedProperty prop = so.FindProperty(propertyName);
            if (prop == null || prop.propertyType != SerializedPropertyType.Enum)
            {
                Debug.LogWarning("[VRVideo] Could not locate enum property '" + propertyName + "' on " + target.GetType().Name);
                return;
            }
            string[] names = prop.enumNames;
            for (int i = 0; i < names.Length; i++)
            {
                if (string.Equals(names[i], enumEntryName, StringComparison.OrdinalIgnoreCase))
                {
                    prop.enumValueIndex = i;
                    so.ApplyModifiedPropertiesWithoutUndo();
                    return;
                }
            }
            Debug.LogWarning("[VRVideo] Enum value '" + enumEntryName + "' not found on " + target.GetType().Name + "." + propertyName);
        }

        private static void SetSerializedBool(UnityEngine.Object target, string propertyName, bool value)
        {
            if (target == null) return;
            SerializedObject so = new SerializedObject(target);
            SerializedProperty prop = so.FindProperty(propertyName);
            if (prop != null && prop.propertyType == SerializedPropertyType.Boolean)
            {
                prop.boolValue = value;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
        }

        private static void SetSerializedInt(UnityEngine.Object target, string propertyName, int value)
        {
            if (target == null) return;
            SerializedObject so = new SerializedObject(target);
            SerializedProperty prop = so.FindProperty(propertyName);
            if (prop != null && prop.propertyType == SerializedPropertyType.Integer)
            {
                prop.intValue = value;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
        }

        private static void SetSerializedObjectRef(UnityEngine.Object target, string propertyName, UnityEngine.Object value)
        {
            if (target == null || value == null) return;
            SerializedObject so = new SerializedObject(target);
            SerializedProperty prop = so.FindProperty(propertyName);
            if (prop != null)
            {
                prop.objectReferenceValue = value;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
            else
            {
                Debug.LogWarning("[VRVideo] Serialized property '" + propertyName + "' not found on " + target.GetType().Name + "; wire manually if SDK layout changed.");
            }
        }

        private static void SetSerializedArrayElementRef(UnityEngine.Object target, string propertyName, UnityEngine.Object value)
        {
            if (target == null || value == null) return;
            SerializedObject so = new SerializedObject(target);
            SerializedProperty prop = so.FindProperty(propertyName);
            if (prop != null && prop.isArray)
            {
                prop.arraySize = 1;
                prop.GetArrayElementAtIndex(0).objectReferenceValue = value;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
            else
            {
                Debug.LogWarning("[VRVideo] Serialized array property '" + propertyName + "' not found on " + target.GetType().Name);
            }
        }

        private static TMP_InputField CreateReadOnlyCopyField(
            Transform parent,
            string name,
            string initialText,
            Vector2 pos,
            Vector2 size,
            float fontSize)
        {
            GameObject fieldObj = new GameObject(name);
            fieldObj.transform.SetParent(parent, false);
            RectTransform rt = fieldObj.AddComponent<RectTransform>();
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;

            Image bg = fieldObj.AddComponent<Image>();
            bg.color = new Color(0.08f, 0.12f, 0.19f, 1f);

            GameObject viewportObj = new GameObject("Text Area");
            viewportObj.transform.SetParent(fieldObj.transform, false);
            RectTransform viewportRt = viewportObj.AddComponent<RectTransform>();
            viewportRt.anchorMin = Vector2.zero;
            viewportRt.anchorMax = Vector2.one;
            viewportRt.offsetMin = new Vector2(10f, 4f);
            viewportRt.offsetMax = new Vector2(-10f, -4f);
            viewportObj.AddComponent<RectMask2D>();

            GameObject textObj = new GameObject("Text");
            textObj.transform.SetParent(viewportObj.transform, false);
            RectTransform textRt = textObj.AddComponent<RectTransform>();
            textRt.anchorMin = Vector2.zero;
            textRt.anchorMax = Vector2.one;
            textRt.offsetMin = Vector2.zero;
            textRt.offsetMax = Vector2.zero;

            TextMeshProUGUI textTmp = textObj.AddComponent<TextMeshProUGUI>();
            TMP_FontAsset font = ResolveTmpFont();
            if (font != null)
            {
                textTmp.font = font;
            }
            textTmp.fontSize = fontSize;
            textTmp.color = new Color(0.42f, 0.88f, 1.0f, 1f);
            textTmp.alignment = TextAlignmentOptions.Center;
            textTmp.enableWordWrapping = false;
            textTmp.richText = false;
            textTmp.overflowMode = TextOverflowModes.Overflow;

            TMP_InputField input = fieldObj.AddComponent<TMP_InputField>();
            input.targetGraphic = bg;
            input.textViewport = viewportRt;
            input.textComponent = textTmp;
            if (font != null)
            {
                input.fontAsset = font;
            }
            input.pointSize = fontSize;
            input.lineType = TMP_InputField.LineType.SingleLine;
            input.readOnly = true;
            input.richText = false;
            input.onFocusSelectAll = true;
            input.selectionColor = new Color(0.20f, 0.62f, 0.96f, 0.45f);
            input.text = initialText ?? "";
            return input;
        }

        private static TMP_InputField CreateSearchInputField(
            Transform parent,
            string name,
            string placeholder,
            Vector2 pos,
            Vector2 size,
            VRVideoUIController ui,
            string onValueChangedMethod)
        {
            GameObject fieldObj = new GameObject(name);
            fieldObj.transform.SetParent(parent, false);
            RectTransform rt = fieldObj.AddComponent<RectTransform>();
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;

            Image bg = fieldObj.AddComponent<Image>();
            bg.color = new Color(0.10f, 0.14f, 0.21f, 1f);

            GameObject viewportObj = new GameObject("Text Area");
            viewportObj.transform.SetParent(fieldObj.transform, false);
            RectTransform viewportRt = viewportObj.AddComponent<RectTransform>();
            viewportRt.anchorMin = Vector2.zero;
            viewportRt.anchorMax = Vector2.one;
            viewportRt.offsetMin = new Vector2(12f, 4f);
            viewportRt.offsetMax = new Vector2(-12f, -4f);
            viewportObj.AddComponent<RectMask2D>();

            TMP_FontAsset font = ResolveTmpFont();

            GameObject phObj = new GameObject("Placeholder");
            phObj.transform.SetParent(viewportObj.transform, false);
            RectTransform phRt = phObj.AddComponent<RectTransform>();
            phRt.anchorMin = Vector2.zero;
            phRt.anchorMax = Vector2.one;
            phRt.offsetMin = Vector2.zero;
            phRt.offsetMax = Vector2.zero;

            TextMeshProUGUI phTmp = phObj.AddComponent<TextMeshProUGUI>();
            if (font != null)
            {
                phTmp.font = font;
            }
            phTmp.text = placeholder ?? "Search...";
            phTmp.fontSize = 14f;
            phTmp.fontStyle = FontStyles.Italic;
            phTmp.color = new Color(0.56f, 0.65f, 0.78f, 0.85f);
            phTmp.alignment = TextAlignmentOptions.MidlineLeft;
            phTmp.enableWordWrapping = false;
            phTmp.richText = false;
            phTmp.overflowMode = TextOverflowModes.Ellipsis;

            GameObject textObj = new GameObject("Text");
            textObj.transform.SetParent(viewportObj.transform, false);
            RectTransform textRt = textObj.AddComponent<RectTransform>();
            textRt.anchorMin = Vector2.zero;
            textRt.anchorMax = Vector2.one;
            textRt.offsetMin = Vector2.zero;
            textRt.offsetMax = Vector2.zero;

            TextMeshProUGUI textTmp = textObj.AddComponent<TextMeshProUGUI>();
            if (font != null)
            {
                textTmp.font = font;
            }
            textTmp.text = "";
            textTmp.fontSize = 15f;
            textTmp.color = Color.white;
            textTmp.alignment = TextAlignmentOptions.MidlineLeft;
            textTmp.enableWordWrapping = false;
            textTmp.richText = false;
            textTmp.overflowMode = TextOverflowModes.Overflow;

            TMP_InputField input = fieldObj.AddComponent<TMP_InputField>();
            input.targetGraphic = bg;
            input.textViewport = viewportRt;
            input.placeholder = phTmp;
            input.textComponent = textTmp;
            if (font != null)
            {
                input.fontAsset = font;
            }
            input.pointSize = 15f;
            input.lineType = TMP_InputField.LineType.SingleLine;
            input.richText = false;
            input.customCaretColor = true;
            input.caretColor = new Color(0.42f, 0.88f, 1.0f, 1f);
            input.selectionColor = new Color(0.20f, 0.62f, 0.96f, 0.45f);
            input.text = "";

            if (ui != null && !string.IsNullOrEmpty(onValueChangedMethod))
            {
                UnityAction<string> sendEvent = new UnityAction<string>(
                    UdonSharpEditorUtility.GetBackingUdonBehaviour(ui).SendCustomEvent);
                UnityEventTools.AddStringPersistentListener(input.onValueChanged, sendEvent, onValueChangedMethod);
                UnityEventTools.AddStringPersistentListener(input.onEndEdit, sendEvent, onValueChangedMethod);
            }

            return input;
        }

        private static VRCUrlInputField CreateUrlInputField(Transform parent, string name, Vector2 pos, Vector2 size, UdonSharpBehaviour target)
        {
            GameObject fieldObj = new GameObject(name);
            fieldObj.transform.SetParent(parent, false);
            RectTransform rt = fieldObj.AddComponent<RectTransform>();
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            Image img = fieldObj.AddComponent<Image>();
            img.color = new Color(0.11f, 0.14f, 0.20f, 1f);

            GameObject textObj = new GameObject("Text");
            textObj.transform.SetParent(fieldObj.transform, false);
            RectTransform textRt = textObj.AddComponent<RectTransform>();
            textRt.anchorMin = Vector2.zero;
            textRt.anchorMax = Vector2.one;
            textRt.offsetMin = new Vector2(12f, 4f);
            textRt.offsetMax = new Vector2(-12f, -4f);
            Text txt = textObj.AddComponent<Text>();
            // Unity 2022.3 requires explicit LegacyRuntime.ttf assignment or typed text renders invisible
            txt.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            txt.color = Color.white;
            txt.fontSize = 18;
            txt.alignment = TextAnchor.MiddleLeft;
            txt.supportRichText = false;

            VRCUrlInputField urlField = fieldObj.AddComponent<VRCUrlInputField>();
            urlField.textComponent = txt;
            UnityEventTools.AddStringPersistentListener(
                urlField.onEndEdit,
                new UnityAction<string>(UdonSharpEditorUtility.GetBackingUdonBehaviour(target).SendCustomEvent),
                "OnUrlSubmitted");
            return urlField;
        }

        private static Slider CreateSlider(Transform parent, string name, Vector2 pos, Vector2 size, UdonSharpBehaviour target, string eventName)
        {
            GameObject sliderObj = new GameObject(name);
            sliderObj.transform.SetParent(parent, false);
            RectTransform rt = sliderObj.AddComponent<RectTransform>();
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            Image bg = sliderObj.AddComponent<Image>();
            bg.color = new Color(0.16f, 0.20f, 0.28f, 1f);

            GameObject fillArea = new GameObject("Fill");
            fillArea.transform.SetParent(sliderObj.transform, false);
            RectTransform fillRt = fillArea.AddComponent<RectTransform>();
            fillRt.anchorMin = Vector2.zero;
            fillRt.anchorMax = Vector2.one;
            fillRt.sizeDelta = Vector2.zero;
            Image fillImg = fillArea.AddComponent<Image>();
            fillImg.color = new Color(0.15f, 0.72f, 0.98f, 1f);

            GameObject handleObj = new GameObject("Handle");
            handleObj.transform.SetParent(sliderObj.transform, false);
            RectTransform handleRt = handleObj.AddComponent<RectTransform>();
            handleRt.sizeDelta = new Vector2(18f, size.y + 8f);
            Image handleImg = handleObj.AddComponent<Image>();
            handleImg.color = Color.white;

            Slider slider = sliderObj.AddComponent<Slider>();
            slider.fillRect = fillRt;
            slider.handleRect = handleRt;
            slider.targetGraphic = handleImg;
            slider.minValue = 0f;
            slider.maxValue = 1f;
            UnityEventTools.AddStringPersistentListener(
                slider.onValueChanged,
                new UnityAction<string>(UdonSharpEditorUtility.GetBackingUdonBehaviour(target).SendCustomEvent),
                eventName);
            return slider;
        }

        private static TextMeshProUGUI CreateButtonWithRef(
            Transform parent,
            string name,
            string label,
            Vector2 pos,
            Vector2 size,
            UdonSharpBehaviour target,
            string eventName,
            out Button buttonOut)
        {
            GameObject btnObj = new GameObject(name);
            btnObj.transform.SetParent(parent, false);
            RectTransform rt = btnObj.AddComponent<RectTransform>();
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            Image img = btnObj.AddComponent<Image>();
            img.color = new Color(0.14f, 0.22f, 0.34f, 1f);
            buttonOut = btnObj.AddComponent<Button>();
            UnityEventTools.AddStringPersistentListener(
                buttonOut.onClick,
                new UnityAction<string>(UdonSharpEditorUtility.GetBackingUdonBehaviour(target).SendCustomEvent),
                eventName);

            TextMeshProUGUI tmp = CreateLabel(btnObj.transform, "Label", label, Vector2.zero, size - new Vector2(14f, 0f), 15);
            tmp.alignment = TextAlignmentOptions.Center;
            return tmp;
        }

        private static TextMeshProUGUI CreateLabel(Transform parent, string name, string text, Vector2 pos, Vector2 size, float fontSize)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            RectTransform rt = obj.AddComponent<RectTransform>();
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            TextMeshProUGUI tmp = obj.AddComponent<TextMeshProUGUI>();
            TMP_FontAsset font = ResolveTmpFont();
            if (font != null)
            {
                tmp.font = font;
            }
            tmp.text = text;
            tmp.fontSize = fontSize;
            tmp.color = Color.white;
            tmp.alignment = TextAlignmentOptions.MidlineLeft;
            return tmp;
        }

        private static TextMeshProUGUI CreateButton(Transform parent, string name, string label, Vector2 pos, Vector2 size, UdonSharpBehaviour target, string eventName)
        {
            Button unused;
            return CreateButtonWithRef(parent, name, label, pos, size, target, eventName, out unused);
        }

        private void AutoDetectAndLinkAudioLink()
        {
            if (_targetCore == null) _targetCore = FindObjectOfType<VRVideoPlayerCore>();
            if (_targetRemote == null) _targetRemote = FindObjectOfType<VRVideoRemoteClient>();

            if (_targetCore != null && _targetRemote != null)
            {
                VRVideoV2BurstRelay relay = EnsureV2BurstRelayOnRig(_targetCore.gameObject);
                if (relay != null && _targetRemote.enableRemoteService &&
                    _targetRemote.roomV2StreamJsonUrls != null && _targetRemote.roomV2StreamJsonUrls.Length > 0 &&
                    (relay.roomV2BurstJsonUrls == null || relay.roomV2BurstJsonUrls.Length == 0))
                {
                    string sample = _targetRemote.roomV2StreamJsonUrls[0] != null ? _targetRemote.roomV2StreamJsonUrls[0].Get() : "";
                    int apiIdx = sample.IndexOf("/api/v2/rooms/");
                    if (apiIdx > 0)
                    {
                        BakeV2BurstRelaySlots(relay, sample.Substring(0, apiIdx));
                    }
                }
            }

            VRVideoAudioLinkBridge bridge = _targetCore != null ? _targetCore.audioLinkBridge : FindObjectOfType<VRVideoAudioLinkBridge>();
            if (bridge == null)
            {
                _lastStatus = "No VRVideoAudioLinkBridge found in scene.";
                return;
            }

            UdonSharpBehaviour[] allUdon = FindObjectsOfType<UdonSharpBehaviour>(true);
            for (int i = 0; i < allUdon.Length; i++)
            {
                if (allUdon[i].GetType().Name == "AudioLink")
                {
                    Undo.RecordObject(bridge, "Link AudioLink");
                    bridge.audioLinkBehaviour = allUdon[i];
                    UdonSharpEditorUtility.CopyProxyToUdon(bridge);
                    EditorUtility.SetDirty(bridge);
                    _lastStatus = "Linked scene AudioLink (" + allUdon[i].gameObject.name + ") to VRVideoAudioLinkBridge.";
                    return;
                }
            }

            _lastStatus = "Scene player detected. No AudioLink object found in scene (standalone visualizer fallback will be used automatically).";
        }

        public static void ApplyLocalPlaylistPublic(VRVideoPlayerCore core, List<string> urls, List<string> titles, List<int> mediaTypes)
        {
            ApplyLocalPlaylistToCore(core, urls, titles, mediaTypes);
        }

        private static void ApplyLocalPlaylistToCore(VRVideoPlayerCore core, List<string> urls, List<string> titles, List<int> mediaTypes)
        {
            int count = Mathf.Min(urls.Count, VRVideoRules.MAX_SLOTS);
            Undo.RecordObject(core, "Update Local Playlist");
            SerializedObject so = new SerializedObject(core);
            SerializedProperty urlsProp = so.FindProperty("localPlaylistUrls");
            SerializedProperty titlesProp = so.FindProperty("localPlaylistTitles");
            SerializedProperty typesProp = so.FindProperty("localPlaylistMediaTypes");

            urlsProp.arraySize = count;
            titlesProp.arraySize = count;
            typesProp.arraySize = count;
            for (int i = 0; i < count; i++)
            {
                SetVrcUrlProperty(urlsProp.GetArrayElementAtIndex(i), urls[i]);
                titlesProp.GetArrayElementAtIndex(i).stringValue = titles[i];
                typesProp.GetArrayElementAtIndex(i).intValue = mediaTypes[i];
            }

            so.ApplyModifiedProperties();
            UdonSharpEditorUtility.CopyProxyToUdon(core);
            EditorUtility.SetDirty(core);
        }

        private void BakeManualUrls()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            if (_targetCore == null)
            {
                _lastStatus = "Assign or create a VRVideoPlayerCore first.";
                return;
            }

            string[] lines = (_manualUrlsText ?? "").Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
            List<string> urls = new List<string>();
            List<string> titles = new List<string>();
            List<int> mediaTypes = new List<int>();
            string[] defaultAudioExts = VRVideoRules.GetDefaultAudioExtensions();

            for (int i = 0; i < lines.Length && urls.Count < VRVideoRules.MAX_SLOTS; i++)
            {
                Uri parsed;
                if (!IsValidHttpUrl(lines[i], out parsed)) continue;
                string u = parsed.AbsoluteUri;
                urls.Add(u);
                titles.Add("Track " + urls.Count + " (" + VRVideoRules.ExtractHost(u) + ")");
                mediaTypes.Add(VRVideoRules.DetectMediaType(u, VRVideoRules.MEDIA_VIDEO, defaultAudioExts));
            }

            ApplyLocalPlaylistToCore(_targetCore, urls, titles, mediaTypes);
            _lastStatus = "Baked " + urls.Count + " URLs into localPlaylistUrls (works 100% without server).";
        }

        private void ImportYoutubePlaylistWithYtdlp()
        {
            if (_targetCore == null) AutoDetectAndLinkAudioLink();
            Uri parsedUrl;
            if (_targetCore == null || !IsValidHttpUrl(_youtubePlaylistUrl, out parsedUrl))
            {
                _lastStatus = "Provide both a VRVideoPlayerCore and a valid https:// YouTube Playlist URL.";
                return;
            }

            try
            {
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = "yt-dlp",
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    CreateNoWindow = true,
                };
                // ArgumentList + "--" completely prevents command & option injection
                psi.ArgumentList.Add("--no-config");
                psi.ArgumentList.Add("--flat-playlist");
                psi.ArgumentList.Add("--playlist-end");
                psi.ArgumentList.Add(VRVideoRules.MAX_SLOTS.ToString());
                psi.ArgumentList.Add("--print");
                psi.ArgumentList.Add("%(webpage_url)s\t%(title)s");
                psi.ArgumentList.Add("--");
                psi.ArgumentList.Add(parsedUrl.AbsoluteUri);

                using (Process proc = Process.Start(psi))
                {
                    if (proc == null)
                    {
                        _lastStatus = "Failed to start yt-dlp process.";
                        return;
                    }

                    StringBuilder stdoutSb = new StringBuilder();
                    StringBuilder stderrSb = new StringBuilder();
                    proc.OutputDataReceived += (s, e) => { if (e.Data != null) stdoutSb.AppendLine(e.Data); };
                    proc.ErrorDataReceived += (s, e) => { if (e.Data != null) stderrSb.AppendLine(e.Data); };
                    proc.BeginOutputReadLine();
                    proc.BeginErrorReadLine();

                    if (!proc.WaitForExit(30000))
                    {
                        try { proc.Kill(); } catch (Exception) { }
                        _lastStatus = "yt-dlp timed out after 30 seconds.";
                        return;
                    }
                    // Ensure async output handlers flush remaining buffered lines
                    proc.WaitForExit();

                    if (proc.ExitCode != 0)
                    {
                        _lastStatus = "yt-dlp error: " + stderrSb.ToString().Trim();
                        return;
                    }

                    List<string> urls = new List<string>();
                    List<string> titles = new List<string>();
                    List<int> types = new List<int>();
                    string[] defaultAudioExts = VRVideoRules.GetDefaultAudioExtensions();

                    using (StringReader sr = new StringReader(stdoutSb.ToString()))
                    {
                        string line;
                        while ((line = sr.ReadLine()) != null && urls.Count < VRVideoRules.MAX_SLOTS)
                        {
                            string[] parts = line.Split('\t');
                            Uri itemUri;
                            if (parts.Length >= 1 && IsValidHttpUrl(parts[0], out itemUri))
                            {
                                string url = itemUri.AbsoluteUri;
                                string title = parts.Length >= 2 ? parts[1].Trim() : url;
                                urls.Add(url);
                                titles.Add(title);
                                types.Add(VRVideoRules.DetectMediaType(url, VRVideoRules.MEDIA_VIDEO, defaultAudioExts));
                            }
                        }
                    }

                    ApplyLocalPlaylistToCore(_targetCore, urls, titles, types);
                    _lastStatus = "Imported " + urls.Count + " YouTube playlist items directly into localPlaylistUrls.";
                }
            }
            catch (Exception ex)
            {
                _lastStatus = "Could not invoke local yt-dlp (" + ex.Message + "). Install yt-dlp on PATH or use the NS8 server playlist feature.";
            }
        }
    }
}
