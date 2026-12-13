using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using TMPro;
using UdonSharp;
using UdonSharpEditor;
using UnityEditor;
using UnityEditor.Events;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDK3.Video.Components;
using VRC.SDK3.Video.Components.AVPro;
using VRC.SDKBase;
using Debug = UnityEngine.Debug;

namespace VRVideo.Editor
{
    /// <summary>
    /// 1-click VRChat World Creator Setup Window:
    /// - Spawns a complete wired VR-Video rig with persisted RenderTexture & Material assets
    /// - Bakes NethServer 8 v1 config/catalog URLs + 256 platform-specific VRCUrl slots (pc/android/ios)
    /// - Safely imports YouTube playlists offline into localPlaylistUrls using ArgumentList (no shell injection)
    /// - Auto-links any AudioLink instance in the open scene
    /// </summary>
    public class VRVideoSetupWindow : EditorWindow
    {
        private const string GeneratedAssetsDir = "Assets/VRVideoGenerated";

        private string _ns8BaseUrl = "https://vrvideo.bls-isp.net";
        private int _slotCount = VRVideoRules.MAX_SLOTS;
        private int _serverListSlotCount = VRVideoRules.MAX_SERVER_LIST_SLOTS;
        private string _youtubePlaylistUrl = "";
        private string _manualUrlsText = "";
        private VRVideoPlayerCore _targetCore;
        private VRVideoRemoteClient _targetRemote;
        private string _lastStatus = "";

        [MenuItem("Tools/VR-Video/Player Setup & NS8 Baker")]
        public static void OpenWindow()
        {
            VRVideoSetupWindow win = GetWindow<VRVideoSetupWindow>("VR-Video Setup");
            win.minSize = new Vector2(460f, 560f);
        }

        private void OnGUI()
        {
            EditorGUILayout.LabelField("VR-Video — Update-Stable VRChat World Player", EditorStyles.boldLabel);
            EditorGUILayout.HelpBox(
                "Runs 100% standalone in VRChat for direct URLs and baked playlists. " +
                "Connect your NethServer 8 VR-Video module once to push YouTube/stream/playlist updates centrally without re-uploading worlds.",
                MessageType.Info);

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("1. Drop-In Scene Rig", EditorStyles.boldLabel);
            if (GUILayout.Button("Create Complete VR-Video Player Rig in Scene", GUILayout.Height(32)))
            {
                CreateCompleteRig();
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
            _slotCount = EditorGUILayout.IntSlider("Baked Playlist Slots", _slotCount, 16, VRVideoRules.MAX_SLOTS);
            _serverListSlotCount = EditorGUILayout.IntSlider("Baked Server-List Slots", _serverListSlotCount, 64, VRVideoRules.MAX_SERVER_LIST_SLOTS);

            if (GUILayout.Button("Bake NS8 v1 Endpoints & Platform Slots (PC / Android / iOS)", GUILayout.Height(28)))
            {
                if (_targetRemote == null) AutoDetectAndLinkAudioLink();
                if (_targetRemote != null)
                {
                    if (BakeNs8Slots(_targetRemote, _ns8BaseUrl, _slotCount, _serverListSlotCount))
                    {
                        _lastStatus = "Baked " + _slotCount + " playlist slots + " + _serverListSlotCount + " server-list slots x 3 platforms for " + _ns8BaseUrl.Trim();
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

            EditorGUILayout.Space(12);
            EditorGUILayout.LabelField("3. Offline Editor Playlist Importer (Serverless Mode)", EditorStyles.boldLabel);
            _youtubePlaylistUrl = EditorGUILayout.TextField("YouTube Playlist URL", _youtubePlaylistUrl);
            if (GUILayout.Button("Import YouTube Playlist via Local yt-dlp into World"))
            {
                ImportYoutubePlaylistWithYtdlp();
            }

            EditorGUILayout.LabelField("Or paste direct URLs (one per line — MP4, MP3, YouTube, HLS):");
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

        public static bool BakeNs8Slots(VRVideoRemoteClient remote, string baseUrl, int count)
        {
            return BakeNs8Slots(remote, baseUrl, count, VRVideoRules.MAX_SERVER_LIST_SLOTS);
        }

        public static bool BakeNs8Slots(VRVideoRemoteClient remote, string baseUrl, int count, int serverListCount)
        {
            if (remote == null) return false;
            Uri parsed;
            if (!IsValidHttpUrl(baseUrl, out parsed))
            {
                Debug.LogError("[VRVideo] Invalid NS8 Base URL. Expected absolute https:// or http:// URL.");
                return false;
            }

            string cleanBase = parsed.AbsoluteUri.TrimEnd('/');
            int clamped = Mathf.Clamp(count, 1, VRVideoRules.MAX_SLOTS);
            int clampedServerSlots = Mathf.Clamp(serverListCount, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            Undo.RecordObject(remote, "Bake VR-Video NS8 Slots");

            // Assign distinct VRCUrl instances so configUrl/catalogUrl never alias VRCUrl.Empty
            remote.enableRemoteService = true;
            remote.fallbackHelperHost = parsed.Host;
            remote.configUrl = new VRCUrl(cleanBase + "/api/v1/config.json");
            remote.catalogUrl = new VRCUrl(cleanBase + "/api/v1/catalog.json");
            remote.pcSlotUrls = CreateVrcUrlPool(cleanBase + "/api/v1/m/pc/", clamped);
            remote.androidSlotUrls = CreateVrcUrlPool(cleanBase + "/api/v1/m/android/", clamped);
            remote.iosSlotUrls = CreateVrcUrlPool(cleanBase + "/api/v1/m/ios/", clamped);

            // Server Lists index, 32 compact 64-item page URLs, and platform media slots (0..2047)
            remote.serverListIndexUrl = new VRCUrl(cleanBase + "/api/v1/server-lists/index.json");
            remote.serverListPageUrls = CreateVrcUrlPoolWithSuffix(cleanBase + "/api/v1/server-lists/p/", ".json", VRVideoRules.MAX_SERVER_LIST_PAGES);
            remote.serverListPcSlots = CreateVrcUrlPool(cleanBase + "/api/v1/s/pc/", clampedServerSlots);
            remote.serverListAndroidSlots = CreateVrcUrlPool(cleanBase + "/api/v1/s/android/", clampedServerSlots);
            remote.serverListIosSlots = CreateVrcUrlPool(cleanBase + "/api/v1/s/ios/", clampedServerSlots);

            EditorUtility.SetDirty(remote);
            Debug.Log("[VRVideo] Baked NS8 v1 endpoints (" + clamped + " playlist slots + " + clampedServerSlots + " server-list slots) for " + cleanBase);
            return true;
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

        private static void PopulateVrcUrlArray(SerializedProperty arrayProp, string prefix, int count)
        {
            if (arrayProp == null || !arrayProp.isArray) return;
            arrayProp.arraySize = count;
            for (int i = 0; i < count; i++)
            {
                SetVrcUrlProperty(arrayProp.GetArrayElementAtIndex(i), prefix + i);
            }
        }

        private static T LoadOrCreateAsset<T>(string fileName, Func<T> factory) where T : UnityEngine.Object
        {
            if (!AssetDatabase.IsValidFolder(GeneratedAssetsDir))
            {
                AssetDatabase.CreateFolder("Assets", "VRVideoGenerated");
            }

            string path = GeneratedAssetsDir + "/" + fileName;
            T existing = AssetDatabase.LoadAssetAtPath<T>(path);
            if (existing != null)
            {
                return existing;
            }

            T created = factory();
            AssetDatabase.CreateAsset(created, path);
            AssetDatabase.SaveAssets();
            return created;
        }

        private void CreateCompleteRig()
        {
            GameObject root = CreateRigInActiveScene();
            _targetCore = root.GetComponent<VRVideoPlayerCore>();
            _targetRemote = root.GetComponent<VRVideoRemoteClient>();
            AutoDetectAndLinkAudioLink();
            Selection.activeGameObject = root;
            _lastStatus = "Created complete VRVideoPlayerRig with persisted assets in " + GeneratedAssetsDir + ".";
        }

        public static GameObject CreateRigInActiveScene()
        {
            GameObject root = new GameObject("VRVideoPlayerRig");
            Undo.RegisterCreatedObjectUndo(root, "Create VR-Video Player Rig");

            VRVideoPlayerCore core = root.AddUdonSharpComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = root.AddUdonSharpComponent<VRVideoRemoteClient>();
            VRVideoScreenManager screenMgr = root.AddUdonSharpComponent<VRVideoScreenManager>();
            VRVideoAudioLinkBridge audioBridge = root.AddUdonSharpComponent<VRVideoAudioLinkBridge>();
            VRVideoVisualizerDriver visDriver = root.AddUdonSharpComponent<VRVideoVisualizerDriver>();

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

            // ---- Persisted Assets (Survive Scene Save/Reload & Prefab Packing) ----
            RenderTexture unityRt = LoadOrCreateAsset("VRVideo_UnityTargetRT.renderTexture", () =>
            {
                RenderTexture rt = new RenderTexture(1920, 1080, 0, RenderTextureFormat.ARGB32);
                rt.name = "VRVideo_UnityTargetRT";
                return rt;
            });

            Material screenMat = LoadOrCreateAsset("VRVideo_ScreenVisualizer.mat", () =>
            {
                Shader visShader = Shader.Find("VRVideo/ScreenVisualizer") ?? Shader.Find("Unlit/Color");
                return new Material(visShader);
            });

            Material avProProxyMat = LoadOrCreateAsset("VRVideo_AVProProxy.mat", () =>
            {
                Shader proxyShader = Shader.Find("VRVideo/AVProProxy") ?? Shader.Find("Unlit/Texture");
                return new Material(proxyShader);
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
                Mesh nonCulledMesh = LoadOrCreateAsset("VRVideo_ProxyQuadMesh.asset", () =>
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

            // ---- Main Display Screen (16:9) ----
            GameObject screenObj = GameObject.CreatePrimitive(PrimitiveType.Quad);
            screenObj.name = "MainScreen";
            screenObj.transform.SetParent(root.transform, false);
            screenObj.transform.localPosition = new Vector3(0f, 1.8f, 0f);
            screenObj.transform.localScale = new Vector3(3.2f, 1.8f, 1f);
            MeshRenderer screenRenderer = screenObj.GetComponent<MeshRenderer>();
            screenRenderer.sharedMaterial = screenMat;

            // ---- Wire Subsystems ----
            core.avProPlayer = avProVideo;
            core.unityVideoPlayer = unityVideo;
            core.remoteClient = remote;
            core.screenManager = screenMgr;
            core.audioLinkBridge = audioBridge;

            remote.core = core;

            screenMgr.screenRenderers = new Renderer[] { screenRenderer };
            screenMgr.unityVideoRenderTexture = unityRt;
            screenMgr.avProTextureProvider = proxyRenderer;

            audioBridge.unityVideoAudioSource = unityAudio;
            audioBridge.avProAudioSource = avProAudio;

            visDriver.audioLinkBridge = audioBridge;
            visDriver.screenManager = screenMgr;

            // ---- Create Complete Interactive World-Space Control Panel ----
            VRVideoUIController uiCtrl = BuildControlPanelCanvas(root.transform, core, remote, audioBridge, screenRenderer);
            core.uiListeners = new UdonSharpBehaviour[] { uiCtrl };

            return root;
        }

        private static VRVideoUIController BuildControlPanelCanvas(
            Transform parent,
            VRVideoPlayerCore core,
            VRVideoRemoteClient remote,
            VRVideoAudioLinkBridge audioBridge,
            Renderer mainScreen)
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
            ui.visualizerTargetRenderers = new Renderer[] { mainScreen };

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

            // ---- Top 3-Tab Switcher Bar ----
            Button tabCtrlBtn;
            CreateButtonWithRef(canvasObj.transform, "TabControlBtn", "Control", new Vector2(-415, 212), new Vector2(390, 40), ui, "OnTabControlPressed", out tabCtrlBtn);
            ui.tabControlBg = tabCtrlBtn.GetComponent<Image>();

            Button tabPlBtn;
            CreateButtonWithRef(canvasObj.transform, "TabPlaylistsBtn", "Playlists", new Vector2(0, 212), new Vector2(390, 40), ui, "OnTabPlaylistsPressed", out tabPlBtn);
            ui.tabPlaylistsBg = tabPlBtn.GetComponent<Image>();

            Button tabSrvBtn;
            ui.tabServerListsLabel = CreateButtonWithRef(canvasObj.transform, "TabServerListsBtn", "Server Lists", new Vector2(415, 212), new Vector2(390, 40), ui, "OnTabServerListsPressed", out tabSrvBtn);
            ui.tabServerListsBg = tabSrvBtn.GetComponent<Image>();

            // ---- Tab 0: Control Panel ----
            GameObject tabCtrl = CreateTabContainer(canvasObj.transform, "TabControlPanel");
            ui.tabControlPanel = tabCtrl;

            ui.urlInputField = CreateUrlInputField(tabCtrl.transform, "UrlInputField", new Vector2(-120, 145), new Vector2(960, 46), ui);
            ui.inputModeLabel = CreateButton(tabCtrl.transform, "InputModeBtn", "Mode: Play Now", new Vector2(485, 145), new Vector2(210, 46), ui, "OnToggleInputMode");

            ui.seekSlider = CreateSlider(tabCtrl.transform, "SeekSlider", new Vector2(-140, 82), new Vector2(920, 26), ui, "OnSeekSliderChanged");
            ui.timeText = CreateLabel(tabCtrl.transform, "TimeText", "00:00 / 00:00", new Vector2(460, 82), new Vector2(260, 28), 18);

            CreateButton(tabCtrl.transform, "PlayPauseBtn", "Play / Pause", new Vector2(-520, 18), new Vector2(160, 46), ui, "OnPlayPausePressed");
            CreateButton(tabCtrl.transform, "StopBtn", "Stop", new Vector2(-370, 18), new Vector2(110, 46), ui, "OnStopPressed");
            CreateButton(tabCtrl.transform, "NextBtn", "Next", new Vector2(-250, 18), new Vector2(110, 46), ui, "OnNextPressed");
            CreateButton(tabCtrl.transform, "ReloadBtn", "Reload", new Vector2(-125, 18), new Vector2(120, 46), ui, "OnReloadPressed");
            CreateButton(tabCtrl.transform, "LoopBtn", "Loop", new Vector2(0, 18), new Vector2(105, 46), ui, "OnLoopPressed");
            ui.lockLabel = CreateButton(tabCtrl.transform, "LockBtn", "Lock: Everyone", new Vector2(150, 18), new Vector2(170, 46), ui, "OnLockPressed");
            ui.backendLabel = CreateButton(tabCtrl.transform, "BackendBtn", "Backend: Auto", new Vector2(335, 18), new Vector2(170, 46), ui, "OnCycleBackendPressed");
            ui.visualizerModeLabel = CreateButton(tabCtrl.transform, "VisBtn", "Vis: Spectrum", new Vector2(515, 18), new Vector2(165, 46), ui, "OnCycleVisualizerModePressed");

            CreateButton(tabCtrl.transform, "MuteBtn", "Mute", new Vector2(-535, -52), new Vector2(130, 42), ui, "OnMutePressed");
            ui.volumeSlider = CreateSlider(tabCtrl.transform, "VolumeSlider", new Vector2(-265, -52), new Vector2(370, 24), ui, "OnVolumeSliderChanged");
            CreateButton(tabCtrl.transform, "ClearQueueBtn", "Clear Queue", new Vector2(65, -52), new Vector2(170, 42), ui, "OnClearQueuePressed");
            CreateButton(tabCtrl.transform, "SyncNs8Btn", "Sync NS8", new Vector2(255, -52), new Vector2(160, 42), ui, "OnRefreshCatalogPressed");
            CreateButton(tabCtrl.transform, "OpenServerListsShortcut", "Server Lists >", new Vector2(465, -52), new Vector2(220, 42), ui, "OnTabServerListsPressed");

            ui.queueSummaryText = CreateLabel(tabCtrl.transform, "QueueSummary", "Queue: Empty", new Vector2(0, -135), new Vector2(1200, 32), 18);

            // ---- Tab 1: Playlists Panel ----
            GameObject tabPl = CreateTabContainer(canvasObj.transform, "TabPlaylistsPanel");
            ui.tabPlaylistsPanel = tabPl;

            CreateButton(tabPl.transform, "PlaylistBtn", "Playlist >", new Vector2(-505, 148), new Vector2(170, 40), ui, "OnNextPlaylistPressed");
            ui.pageLabel = CreateLabel(tabPl.transform, "PageLabel", "Local Playlist (1/1)", new Vector2(-180, 148), new Vector2(430, 32), 18);
            CreateButton(tabPl.transform, "PrevPageBtn", "< Page", new Vector2(140, 148), new Vector2(120, 40), ui, "OnPrevPagePressed");
            CreateButton(tabPl.transform, "NextPageBtn", "Page >", new Vector2(275, 148), new Vector2(120, 40), ui, "OnNextPagePressed");
            CreateButton(tabPl.transform, "PlModeBtn", "Play / Queue", new Vector2(415, 148), new Vector2(135, 40), ui, "OnToggleInputMode");
            CreateButton(tabPl.transform, "RefreshBtn", "Sync", new Vector2(545, 148), new Vector2(100, 40), ui, "OnRefreshCatalogPressed");

            ui.trackRowButtons = new Button[8];
            ui.trackRowLabels = new TextMeshProUGUI[8];
            for (int i = 0; i < 8; i++)
            {
                int col = i / 4;
                int row = i % 4;
                float x = col == 0 ? -305f : 305f;
                float y = 78f - row * 68f;
                Button rowBtn;
                TextMeshProUGUI rowLabel = CreateButtonWithRef(
                    tabPl.transform,
                    "TrackRow" + i,
                    "-",
                    new Vector2(x, y),
                    new Vector2(585f, 56f),
                    ui,
                    "OnTrackRow" + i,
                    out rowBtn);
                rowLabel.alignment = TextAlignmentOptions.MidlineLeft;
                ui.trackRowButtons[i] = rowBtn;
                ui.trackRowLabels[i] = rowLabel;
            }

            // ---- Tab 2: Server Lists Panel (NS8 Jellyfin / CDNBean / JSON Catalogs) ----
            GameObject tabSrv = CreateTabContainer(canvasObj.transform, "TabServerListsPanel");
            ui.tabServerListsPanel = tabSrv;

            CreateButton(tabSrv.transform, "PrevSrvListBtn", "< List", new Vector2(-530, 154), new Vector2(120, 38), ui, "OnPrevServerListPressed");
            ui.serverListHeaderLabel = CreateLabel(tabSrv.transform, "ServerListHeader", "Server Lists", new Vector2(-110, 154), new Vector2(680, 32), 19);
            ui.serverListHeaderLabel.alignment = TextAlignmentOptions.Center;
            CreateButton(tabSrv.transform, "NextSrvListBtn", "List >", new Vector2(310, 154), new Vector2(120, 38), ui, "OnNextServerListPressed");
            CreateButton(tabSrv.transform, "SrvModeBtn", "Play / Queue", new Vector2(445, 154), new Vector2(125, 38), ui, "OnToggleInputMode");
            CreateButton(tabSrv.transform, "SrvSyncBtn", "Sync", new Vector2(560, 154), new Vector2(85, 38), ui, "OnRefreshCatalogPressed");

            CreateButton(tabSrv.transform, "SrvPrev5Btn", "<< -5", new Vector2(-460, 108), new Vector2(110, 34), ui, "OnServerPagePrev5Pressed");
            CreateButton(tabSrv.transform, "SrvPrevBtn", "< Page", new Vector2(-335, 108), new Vector2(120, 34), ui, "OnServerPagePrevPressed");
            ui.serverListPageLabel = CreateLabel(tabSrv.transform, "ServerListPageLabel", "Page 1 / 1", new Vector2(0, 108), new Vector2(460, 28), 16);
            ui.serverListPageLabel.alignment = TextAlignmentOptions.Center;
            CreateButton(tabSrv.transform, "SrvNextBtn", "Page >", new Vector2(335, 108), new Vector2(120, 34), ui, "OnServerPageNextPressed");
            CreateButton(tabSrv.transform, "SrvNext5Btn", "+5 >>", new Vector2(460, 108), new Vector2(110, 34), ui, "OnServerPageNext5Pressed");

            ui.serverRowButtons = new Button[8];
            ui.serverRowLabels = new TextMeshProUGUI[8];
            for (int i = 0; i < 8; i++)
            {
                int col = i / 4;
                int row = i % 4;
                float x = col == 0 ? -305f : 305f;
                float y = 44f - row * 64f;
                Button sBtn;
                TextMeshProUGUI sLabel = CreateButtonWithRef(
                    tabSrv.transform,
                    "ServerRow" + i,
                    "-",
                    new Vector2(x, y),
                    new Vector2(585f, 54f),
                    ui,
                    "OnServerRow" + i,
                    out sBtn);
                sLabel.alignment = TextAlignmentOptions.MidlineLeft;
                sLabel.fontSize = 14;
                ui.serverRowButtons[i] = sBtn;
                ui.serverRowLabels[i] = sLabel;
            }

            tabPl.SetActive(false);
            tabSrv.SetActive(false);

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

            TextMeshProUGUI tmp = CreateLabel(btnObj.transform, "Label", label, Vector2.zero, size - new Vector2(16f, 0f), 15);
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
            TMP_FontAsset font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/TextMesh Pro/Resources/Fonts & Materials/LiberationSans SDF.asset");
            if (font == null && TMP_Settings.instance != null)
            {
                font = TMP_Settings.defaultFontAsset;
            }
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
