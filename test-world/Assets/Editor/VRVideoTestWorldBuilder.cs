using System;
using System.Collections.Generic;
using TMPro;
using UdonSharp;
using UdonSharp.Compiler;
using UdonSharpEditor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDKBase;
using VRVideo;
using VRVideo.Editor;

namespace VRVideo.TestWorld
{
    /// <summary>
    /// Builds a complete, ready-to-upload English VRChat Showcase & Documentation World (v1.7.0)
    /// (PC, Quest/Android, iOS) demonstrating all VR-Video differentiation features:
    /// 512 Collision-Free Auto-Assigned Rooms + 512 Shared Media Pool, Full 2,048-Item In-World Search
    /// & Series -> Season -> Episode Grouping, YouTube VOD/Live, Twitch Livestreams, Jellyfin FLAC-to-MP3 Audio,
    /// Copyable Short /r/1..512 Remote URLs + Side QR & 1-Click New Room, Cover-Art + 5 GPU Visualizer themes,
    /// Real-Time GPU Ambilight, 3D SBS/OU Cinema & Comfort, Synced SRT/VTT Subtitles, YouTube Chapters & SponsorBlock,
    /// Quest/iOS Smart-Transcode, Fair-Queue / Vote-to-Skip / Approval, and 3 Drop-In Creator Prefab Skins.
    /// </summary>
    public static class VRVideoTestWorldBuilder
    {
        private const string SceneDir = "Assets/Scenes";
        private const string ScenePath = "Assets/Scenes/VRVideoTestWorld.unity";
        private const string MaterialsDir = "Assets/VRVideoTestWorld/Materials";
        private const string VrcWorldPrefabPath = "Packages/com.vrchat.worlds/Samples/UdonExampleScene/Prefabs/VRCWorld.prefab";
        private const string AudioLinkPrefabPath = "Packages/com.llealloo.audiolink/Runtime/AudioLink.prefab";

        [MenuItem("Tools/VR-Video/Build Test World Scene")]
        public static void BuildTestWorldMenu()
        {
            BuildTestWorldInternal();
        }

        public static void BuildTestWorldBatch()
        {
            try
            {
                BuildTestWorldInternal();
                Debug.Log("[VRVideoTestWorld] Batch build completed cleanly: " + ScenePath);
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] Batch build FAILED: " + ex);
                EditorApplication.Exit(1);
            }
        }

        private static void BuildTestWorldInternal()
        {
            EnsureFolders();
            EnsureTmpEssentialResources();
            EnsureVRVideoProgramAssetsAndCompile();

            // Build all 3 self-contained VPM Creator Prefab Skins with freshly compiled UdonSharp bytecode
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            VRVideoSetupWindow.GenerateCreatorPrefabs();

            // Start fresh scene for VRVideoTestWorld.unity
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // ---- Lighting & Atmosphere ----
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.14f, 0.18f, 0.28f);
            RenderSettings.ambientEquatorColor = new Color(0.10f, 0.12f, 0.18f);
            RenderSettings.ambientGroundColor = new Color(0.05f, 0.06f, 0.09f);

            GameObject lightingRoot = new GameObject("Lighting");
            CreateDirectionalLight(lightingRoot.transform, "KeyLight", new Vector3(45f, -35f, 0f), new Color(0.92f, 0.95f, 1f), 0.75f);
            CreatePointLight(lightingRoot.transform, "StageAccentLeft", new Vector3(-4.2f, 4.2f, 4.5f), new Color(0.15f, 0.78f, 1f), 2.2f, 14f);
            CreatePointLight(lightingRoot.transform, "StageAccentRight", new Vector3(4.2f, 4.2f, 4.5f), new Color(0.85f, 0.25f, 0.95f), 2.2f, 14f);
            CreatePointLight(lightingRoot.transform, "LoungeWarmLight", new Vector3(0f, 4.8f, -4.5f), new Color(1f, 0.92f, 0.82f), 1.4f, 16f);
            CreatePointLight(lightingRoot.transform, "GalleryFillLeft", new Vector3(-7.2f, 4.4f, 0f), new Color(0.86f, 0.92f, 1f), 0.9f, 14f);
            CreatePointLight(lightingRoot.transform, "GalleryFillRight", new Vector3(7.2f, 4.4f, 0f), new Color(0.86f, 0.92f, 1f), 0.9f, 14f);

            // ---- Materials ----
            Material floorMat = CreateSimpleMaterial("FloorMat.mat", new Color(0.10f, 0.11f, 0.15f), 0.15f, 0.45f);
            Material wallMat = CreateSimpleMaterial("WallMat.mat", new Color(0.13f, 0.15f, 0.20f), 0.05f, 0.25f);
            Material stageMat = CreateSimpleMaterial("StageMat.mat", new Color(0.07f, 0.08f, 0.11f), 0.2f, 0.6f);
            Material benchMat = CreateSimpleMaterial("BenchMat.mat", new Color(0.18f, 0.20f, 0.27f), 0.1f, 0.35f);
            Material frameMat = CreateSimpleMaterial("ScreenFrameMat.mat", new Color(0.03f, 0.04f, 0.06f), 0.3f, 0.7f);
            Material stageAmbilightMat = CreateAmbilightMaterial("StageAmbilightMat.mat");

            // ---- Environment Geometry ----
            GameObject env = new GameObject("Environment");
            CreateBox(env.transform, "Floor", new Vector3(0f, -0.25f, 0f), new Vector3(22f, 0.5f, 22f), floorMat);
            CreateBox(env.transform, "Ceiling", new Vector3(0f, 6.25f, 0f), new Vector3(22f, 0.5f, 22f), wallMat);
            CreateBox(env.transform, "FrontWall", new Vector3(0f, 3f, 9f), new Vector3(22f, 6.5f, 0.5f), wallMat);
            CreateBox(env.transform, "BackWall", new Vector3(0f, 3f, -10.5f), new Vector3(22f, 6.5f, 0.5f), wallMat);
            CreateBox(env.transform, "LeftWall", new Vector3(-10.75f, 3f, -0.75f), new Vector3(0.5f, 6.5f, 20f), wallMat);
            CreateBox(env.transform, "RightWall", new Vector3(10.75f, 3f, -0.75f), new Vector3(0.5f, 6.5f, 20f), wallMat);

            // Stage & Cinema Bezel
            CreateBox(env.transform, "StagePlatform", new Vector3(0f, 0.2f, 6.5f), new Vector3(11f, 0.4f, 4.5f), stageMat);
            CreateBox(env.transform, "MainScreenBezel", new Vector3(0f, 3.1f, 7.62f), new Vector3(6.72f, 3.92f, 0.16f), frameMat);
            CreateBox(env.transform, "SideScreenBezel", new Vector3(10.35f, 2.65f, 0f), new Vector3(0.16f, 2.02f, 3.42f), frameMat);

            // Seating Benches & Control Deck Stand
            CreateBox(env.transform, "BenchRowLeft", new Vector3(-3.2f, 0.35f, -5.2f), new Vector3(3.6f, 0.7f, 0.9f), benchMat);
            CreateBox(env.transform, "BenchRowRight", new Vector3(3.2f, 0.35f, -5.2f), new Vector3(3.6f, 0.7f, 0.9f), benchMat);
            CreateBox(env.transform, "ControlStand", new Vector3(0f, 0.56f, -2.0f), new Vector3(0.68f, 1.12f, 0.38f), stageMat);

            // ---- English Showcase, Architecture & Comparison Exhibition Boards ----
            BuildShowcaseExhibitionBoards(env.transform, frameMat);

            // ---- VRCWorld / VRCSceneDescriptor + SpawnPoint ----
            GameObject spawnObj = new GameObject("SpawnPoint");
            spawnObj.transform.position = new Vector3(0f, 0.1f, -7.2f);
            spawnObj.transform.rotation = Quaternion.identity;

            GameObject vrcWorldPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VrcWorldPrefabPath);
            GameObject vrcWorldObj;
            if (vrcWorldPrefab != null)
            {
                vrcWorldObj = (GameObject)PrefabUtility.InstantiatePrefab(vrcWorldPrefab);
                vrcWorldObj.name = "VRCWorld";
                vrcWorldObj.transform.position = spawnObj.transform.position;
            }
            else
            {
                vrcWorldObj = new GameObject("VRCWorld");
                vrcWorldObj.AddComponent<VRCSceneDescriptor>();
            }

            VRCSceneDescriptor descriptor = vrcWorldObj.GetComponent<VRCSceneDescriptor>();
            if (descriptor != null)
            {
                descriptor.spawns = new Transform[] { spawnObj.transform };
                descriptor.RespawnHeightY = -20f;
            }

            // ---- AudioLink Instance ----
            GameObject audioLinkPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(AudioLinkPrefabPath);
            UdonSharpBehaviour audioLinkBehaviour = null;
            if (audioLinkPrefab != null)
            {
                GameObject alInstance = (GameObject)PrefabUtility.InstantiatePrefab(audioLinkPrefab);
                alInstance.name = "AudioLink";
                alInstance.transform.position = new Vector3(-6.5f, 1.0f, 6.5f);
                UdonSharpBehaviour[] alBehaviours = alInstance.GetComponentsInChildren<UdonSharpBehaviour>(true);
                for (int i = 0; i < alBehaviours.Length; i++)
                {
                    if (alBehaviours[i].GetType().Name == "AudioLink")
                    {
                        audioLinkBehaviour = alBehaviours[i];
                        break;
                    }
                }
            }

            // ---- Spawn VR-Video Player Rig via Official Editor Setup API ----
            GameObject rig = VRVideoSetupWindow.CreateRigInActiveScene(VRVideoSetupWindow.SKIN_MODERN_GLASS);
            rig.name = "VRVideoPlayerRig";
            rig.transform.position = Vector3.zero;

            VRVideoPlayerCore core = rig.GetComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = rig.GetComponent<VRVideoRemoteClient>();
            VRVideoScreenManager screenMgr = rig.GetComponent<VRVideoScreenManager>();
            VRVideoAudioLinkBridge audioBridge = rig.GetComponent<VRVideoAudioLinkBridge>();
            VRVideoAmbilightDriver ambilightDriver = rig.GetComponent<VRVideoAmbilightDriver>();
            VRVideoSubtitleController subtitleCtrl = rig.GetComponent<VRVideoSubtitleController>();
            VRVideoUIController uiCtrl = rig.GetComponentInChildren<VRVideoUIController>(true);

            // Bake https://vrvideo.bls-isp.net as automatic NS8 fallback + 2,048 Server-List slots + thumbs/subs + 512 Rooms + 512 Shared Slots
            if (remote != null)
            {
                VRVideoSetupWindow.BakeNs8Slots(remote, "https://vrvideo.bls-isp.net", VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            }

            // Remove default compact AmbilightRim from skin 0 and replace with full-stage cinema Ambilight surfaces
            Transform defaultRim = rig.transform.Find("AmbilightRim");
            if (defaultRim != null)
            {
                UnityEngine.Object.DestroyImmediate(defaultRim.gameObject);
            }

            // Reposition Main Cinema Screen onto the stage bezel
            Transform mainScreenTf = rig.transform.Find("MainScreen");
            Renderer mainScreenRenderer = null;
            if (mainScreenTf != null)
            {
                mainScreenTf.localPosition = new Vector3(0f, 3.1f, 7.50f);
                mainScreenTf.localScale = new Vector3(6.4f, 3.6f, 1f);
                mainScreenRenderer = mainScreenTf.GetComponent<Renderer>();
            }

            // Position World-Space Subtitle Overlay cleanly below MainScreen
            Transform subtitleCanvasTf = rig.transform.Find("SubtitleOverlayCanvas");
            if (subtitleCanvasTf != null)
            {
                RectTransform subRt = subtitleCanvasTf.GetComponent<RectTransform>();
                if (subRt != null)
                {
                    subRt.anchoredPosition3D = new Vector3(0f, 0.88f, 7.42f);
                    subRt.localRotation = Quaternion.identity;
                    subRt.localScale = new Vector3(0.0042f, 0.0042f, 0.0042f);
                    EditorUtility.SetDirty(subRt);
                }
                else
                {
                    subtitleCanvasTf.localPosition = new Vector3(0f, 0.88f, 7.42f);
                    subtitleCanvasTf.localRotation = Quaternion.identity;
                    subtitleCanvasTf.localScale = new Vector3(0.0042f, 0.0042f, 0.0042f);
                }
            }

            // Add GPU Ambilight stage & wall glow surfaces wired to VRVideoAmbilightDriver (default: Subtle)
            GameObject ambRoot = new GameObject("StageAmbilightSurfaces");
            ambRoot.transform.SetParent(rig.transform, false);
            Renderer ambBackdrop = CreateAmbilightQuad(ambRoot.transform, "AmbilightStageBackdrop", new Vector3(0f, 3.1f, 7.72f), Vector3.zero, new Vector3(8.2f, 4.7f, 1f), stageAmbilightMat);
            Renderer ambLeftCove = CreateAmbilightQuad(ambRoot.transform, "AmbilightWallCoveLeft", new Vector3(-6.2f, 3.0f, 7.75f), Vector3.zero, new Vector3(1.5f, 4.6f, 1f), stageAmbilightMat);
            Renderer ambRightCove = CreateAmbilightQuad(ambRoot.transform, "AmbilightWallCoveRight", new Vector3(6.2f, 3.0f, 7.75f), Vector3.zero, new Vector3(1.5f, 4.6f, 1f), stageAmbilightMat);
            Renderer ambFloorStrip = CreateAmbilightQuad(ambRoot.transform, "AmbilightStageFloorStrip", new Vector3(0f, 0.41f, 4.24f), Vector3.zero, new Vector3(10.8f, 0.14f, 1f), stageAmbilightMat);

            if (ambilightDriver != null)
            {
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
                ambilightDriver.ambilightRenderers = new Renderer[] { ambBackdrop, ambLeftCove, ambRightCove, ambFloorStrip };
                EditorUtility.SetDirty(ambilightDriver);
            }

            // Add Secondary Side Screen (proves Multi-Screen video + synced 5-Mode Audio-Only Screen Visualizer!)
            GameObject sideScreen = GameObject.CreatePrimitive(PrimitiveType.Quad);
            sideScreen.name = "SideWallScreen";
            sideScreen.transform.SetParent(rig.transform, false);
            sideScreen.transform.localPosition = new Vector3(10.22f, 2.65f, 0f);
            sideScreen.transform.localRotation = Quaternion.Euler(0f, 90f, 0f);
            sideScreen.transform.localScale = new Vector3(3.2f, 1.8f, 1f);
            Renderer sideScreenRenderer = sideScreen.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                sideScreenRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            // Add 2 Audio-Visualizer Accent Pillars flanking the main screen (reuse ScreenVisualizer material)
            GameObject leftPillar = GameObject.CreatePrimitive(PrimitiveType.Quad);
            leftPillar.name = "StageVisualizerLeft";
            leftPillar.transform.SetParent(rig.transform, false);
            leftPillar.transform.localPosition = new Vector3(-4.5f, 2.6f, 7.45f);
            leftPillar.transform.localScale = new Vector3(1.1f, 3.6f, 1f);
            if (mainScreenRenderer != null) leftPillar.GetComponent<Renderer>().sharedMaterial = mainScreenRenderer.sharedMaterial;

            GameObject rightPillar = GameObject.CreatePrimitive(PrimitiveType.Quad);
            rightPillar.name = "StageVisualizerRight";
            rightPillar.transform.SetParent(rig.transform, false);
            rightPillar.transform.localPosition = new Vector3(4.5f, 2.6f, 7.45f);
            rightPillar.transform.localScale = new Vector3(1.1f, 3.6f, 1f);
            if (mainScreenRenderer != null) rightPillar.GetComponent<Renderer>().sharedMaterial = mainScreenRenderer.sharedMaterial;

            // Register main + secondary screens on ScreenManager & UI Visualizer mode switcher
            Renderer[] allScreens = mainScreenRenderer != null
                ? new Renderer[] { mainScreenRenderer, sideScreenRenderer, leftPillar.GetComponent<Renderer>(), rightPillar.GetComponent<Renderer>() }
                : new Renderer[] { sideScreenRenderer };

            if (screenMgr != null)
            {
                screenMgr.screenRenderers = allScreens;
                screenMgr.ambilightDriver = ambilightDriver;
                EditorUtility.SetDirty(screenMgr);
            }
            if (uiCtrl != null)
            {
                uiCtrl.screenManager = screenMgr;
                uiCtrl.ambilightDriver = ambilightDriver;
                uiCtrl.subtitleController = subtitleCtrl;
                uiCtrl.visualizerTargetRenderers = allScreens;

                // Place interactive 4-Tab Control Panel strictly above the ControlStand (RectTransform requires anchoredPosition3D!)
                RectTransform panelRt = uiCtrl.GetComponent<RectTransform>();
                if (panelRt != null)
                {
                    panelRt.anchoredPosition3D = new Vector3(0f, 1.72f, -2.0f);
                    panelRt.localRotation = Quaternion.Euler(14f, 0f, 0f);
                    panelRt.localScale = new Vector3(0.0017f, 0.0017f, 0.0017f);
                    EditorUtility.SetDirty(panelRt);
                }
                else
                {
                    uiCtrl.transform.localPosition = new Vector3(0f, 1.72f, -2.0f);
                    uiCtrl.transform.localRotation = Quaternion.Euler(14f, 0f, 0f);
                    uiCtrl.transform.localScale = new Vector3(0.0017f, 0.0017f, 0.0017f);
                }
                EditorUtility.SetDirty(uiCtrl);
            }

            // Link AudioLink explicitly
            if (audioBridge != null && audioLinkBehaviour != null)
            {
                audioBridge.audioLinkBehaviour = audioLinkBehaviour;
                EditorUtility.SetDirty(audioBridge);
            }

            // Pre-populate Demo Local Playlist with verified HTTP 200 Direct HTTPS MP3 & H.264 MP4 URLs
            if (core != null)
            {
                core.subtitleController = subtitleCtrl;
                List<string> demoUrls = new List<string>
                {
                    "https://download.samplelib.com/mp3/sample-15s.mp3",
                    "https://test-videos.co.uk/vids/bigbuckbunny/mp4/h264/720/Big_Buck_Bunny_720_10s_5MB.mp4",
                    "https://download.samplelib.com/mp4/sample-20s.mp4",
                    "https://download.samplelib.com/mp3/sample-12s.mp3"
                };
                List<string> demoTitles = new List<string>
                {
                    "[AUDIO] Demo MP3 -- Audio-Visualizer Test 1 (15s)",
                    "[VIDEO] Big Buck Bunny 720p (Direct H.264 MP4 -- PC/Quest/iOS)",
                    "[VIDEO] Sample Clip 20s (Direct H.264 MP4 -- PC/Quest/iOS)",
                    "[AUDIO] Demo MP3 -- Audio-Visualizer Test 2 (12s)"
                };
                List<int> demoTypes = new List<int>
                {
                    VRVideoRules.MEDIA_AUDIO,
                    VRVideoRules.MEDIA_VIDEO,
                    VRVideoRules.MEDIA_VIDEO,
                    VRVideoRules.MEDIA_AUDIO
                };

                VRVideoSetupWindow.ApplyLocalPlaylistPublic(core, demoUrls, demoTitles, demoTypes);
            }

            // Flush all UdonSharp proxy references to backing UdonBehaviours before saving scene
            UdonSharpBehaviour[] rigBehaviours = rig.GetComponentsInChildren<UdonSharpBehaviour>(true);
            for (int i = 0; i < rigBehaviours.Length; i++)
            {
                if (rigBehaviours[i] != null)
                {
                    UdonSharpEditorUtility.CopyProxyToUdon(rigBehaviours[i]);
                    EditorUtility.SetDirty(rigBehaviours[i]);
                }
            }

            // Add Preview Camera for Unity Editor inspection
            GameObject camObj = new GameObject("EditorPreviewCamera");
            camObj.tag = "MainCamera";
            camObj.transform.position = new Vector3(0f, 2.2f, -6.5f);
            camObj.transform.LookAt(new Vector3(0f, 2.4f, 6.0f));
            camObj.AddComponent<Camera>();

            // Verify all TextMeshProUGUI labels have a valid FontAsset bound so text is never invisible in VRChat
            TMP_FontAsset defaultFont = ResolveDefaultTmpFont();
            if (defaultFont == null)
            {
                throw new InvalidOperationException("TMP Essential Resources (LiberationSans SDF.asset) not found. Import TMP Essential Resources before building the test world.");
            }
            TextMeshProUGUI[] allTmp = UnityEngine.Object.FindObjectsOfType<TextMeshProUGUI>(true);
            int fixedFonts = 0;
            for (int i = 0; i < allTmp.Length; i++)
            {
                if (allTmp[i].font == null)
                {
                    allTmp[i].font = defaultFont;
                    EditorUtility.SetDirty(allTmp[i]);
                    fixedFonts++;
                }
            }

            // Save Scene & Register in EditorBuildSettings
            EditorSceneManager.MarkSceneDirty(scene);
            bool saved = EditorSceneManager.SaveScene(scene, ScenePath);
            if (!saved)
            {
                throw new InvalidOperationException("Failed to save scene to " + ScenePath);
            }

            EditorBuildSettings.scenes = new EditorBuildSettingsScene[]
            {
                new EditorBuildSettingsScene(ScenePath, true)
            };
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log("[VRVideoTestWorld] Saved Test World scene to " + ScenePath + " (AudioLink linked: " + (audioLinkBehaviour != null) + ", TMP labels: " + allTmp.Length + ", font repairs: " + fixedFonts + ").");
        }

        private static TMP_FontAsset ResolveDefaultTmpFont()
        {
            TMP_FontAsset font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/TextMesh Pro/Resources/Fonts & Materials/LiberationSans SDF.asset");
            if (font != null) return font;
            if (AssetDatabase.IsValidFolder("Assets/TextMesh Pro") && TMP_Settings.instance != null)
            {
                return TMP_Settings.defaultFontAsset;
            }
            return null;
        }

        private static void EnsureTmpEssentialResources()
        {
            if (ResolveDefaultTmpFont() != null) return;

            string pkgPath = null;
            UnityEditor.PackageManager.PackageInfo tmpPkg = UnityEditor.PackageManager.PackageInfo.FindForAssetPath("Packages/com.unity.textmeshpro");
            if (tmpPkg != null && !string.IsNullOrEmpty(tmpPkg.resolvedPath))
            {
                string candidate = System.IO.Path.Combine(tmpPkg.resolvedPath, "Package Resources", "TMP Essential Resources.unitypackage");
                if (System.IO.File.Exists(candidate))
                {
                    pkgPath = candidate;
                }
            }
            if (string.IsNullOrEmpty(pkgPath))
            {
                string fallback = System.IO.Path.GetFullPath("Packages/com.unity.textmeshpro/Package Resources/TMP Essential Resources.unitypackage");
                if (System.IO.File.Exists(fallback))
                {
                    pkgPath = fallback;
                }
            }

            if (!string.IsNullOrEmpty(pkgPath))
            {
                AssetDatabase.ImportPackage(pkgPath, false);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                Debug.Log("[VRVideoTestWorld] Imported TextMeshPro Essential Resources from: " + pkgPath);
            }
            else
            {
                Debug.LogWarning("[VRVideoTestWorld] Could not locate TMP Essential Resources.unitypackage automatically.");
            }
        }

        private static void EnsureVRVideoProgramAssetsAndCompile()
        {
            string[] scriptPaths = new string[]
            {
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoPlayerCore.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoRemoteClient.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoScreenManager.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoAudioLinkBridge.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoBackendBridge.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoVisualizerDriver.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoAmbilightDriver.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoUIController.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoSubtitleController.cs"
            };

            bool createdAny = false;
            for (int i = 0; i < scriptPaths.Length; i++)
            {
                string csPath = scriptPaths[i];
                string assetPath = csPath.Substring(0, csPath.Length - 3) + ".asset";
                UdonSharpProgramAsset existing = AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(assetPath);
                if (existing != null)
                {
                    if (existing.ScriptVersion < UdonSharpProgramVersion.CurrentVersion)
                    {
                        existing.ScriptVersion = UdonSharpProgramVersion.CurrentVersion;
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

                UdonSharpProgramAsset prog = ScriptableObject.CreateInstance<UdonSharpProgramAsset>();
                prog.sourceCsScript = monoScript;
                prog.ScriptVersion = UdonSharpProgramVersion.CurrentVersion;
                string tempPath = "Assets/pkgUdon_" + Guid.NewGuid().ToString("N") + ".asset";
                AssetDatabase.CreateAsset(prog, tempPath);
                string moveErr = AssetDatabase.MoveAsset(tempPath, assetPath);
                if (!string.IsNullOrEmpty(moveErr))
                {
                    AssetDatabase.DeleteAsset(tempPath);
                    throw new InvalidOperationException("Failed to move UdonSharpProgramAsset to " + assetPath + ": " + moveErr);
                }
                createdAny = true;
                Debug.Log("[VRVideoTestWorld] Created UdonSharpProgramAsset: " + assetPath);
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
                UdonSharpProgramAsset prog = AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(assetPath);
                if (prog == null)
                {
                    throw new InvalidOperationException("Missing compiled UdonSharpProgramAsset at " + assetPath);
                }
                if (prog.ScriptVersion < UdonSharpProgramVersion.CurrentVersion)
                {
                    prog.ScriptVersion = UdonSharpProgramVersion.CurrentVersion;
                }
                if (prog.CompiledVersion < UdonSharpProgramVersion.CurrentVersion)
                {
                    throw new InvalidOperationException("UdonSharpProgramAsset has outdated CompiledVersion (" + prog.CompiledVersion + ") at " + assetPath);
                }
                SerializedObject progSo = new SerializedObject(prog);
                SerializedProperty errProp = progSo.FindProperty("assemblyError");
                if (errProp != null && !string.IsNullOrEmpty(errProp.stringValue))
                {
                    throw new InvalidOperationException("UdonSharp compile error in " + assetPath + ": " + errProp.stringValue);
                }
                SerializedProperty compiledProp = progSo.FindProperty("serializedUdonProgramAsset");
                if (compiledProp == null || compiledProp.objectReferenceValue == null)
                {
                    throw new InvalidOperationException("UdonSharp produced no compiled Udon program for " + assetPath);
                }
                EditorUtility.SetDirty(prog);
            }
            AssetDatabase.SaveAssets();
            Debug.Log("[VRVideoTestWorld] All " + scriptPaths.Length + " VR-Video UdonSharpProgramAssets compiled cleanly to Udon bytecode!");
        }

        private static void EnsureFolders()
        {
            if (!AssetDatabase.IsValidFolder(SceneDir))
            {
                AssetDatabase.CreateFolder("Assets", "Scenes");
            }
            if (!AssetDatabase.IsValidFolder("Assets/VRVideoTestWorld"))
            {
                AssetDatabase.CreateFolder("Assets", "VRVideoTestWorld");
            }
            if (!AssetDatabase.IsValidFolder(MaterialsDir))
            {
                AssetDatabase.CreateFolder("Assets/VRVideoTestWorld", "Materials");
            }
        }

        private static Material CreateSimpleMaterial(string fileName, Color color, float metallic, float smoothness)
        {
            string path = MaterialsDir + "/" + fileName;
            Material existing = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (existing != null) return existing;

            Shader shader = Shader.Find("Standard") ?? Shader.Find("Mobile/Diffuse");
            Material mat = new Material(shader);
            mat.color = color;
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);
            AssetDatabase.CreateAsset(mat, path);
            return mat;
        }

        private static Material CreateAmbilightMaterial(string fileName)
        {
            string path = MaterialsDir + "/" + fileName;
            Material existing = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (existing != null) return existing;

            Shader shader = Shader.Find("VRVideo/Ambilight") ?? Shader.Find("Unlit/Color");
            Material mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, path);
            return mat;
        }

        private static Renderer CreateAmbilightQuad(Transform parent, string name, Vector3 pos, Vector3 euler, Vector3 scale, Material mat)
        {
            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = name;
            quad.transform.SetParent(parent, false);
            quad.transform.localPosition = pos;
            quad.transform.localRotation = Quaternion.Euler(euler);
            quad.transform.localScale = scale;
            Collider col = quad.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            Renderer r = quad.GetComponent<Renderer>();
            if (mat != null) r.sharedMaterial = mat;
            return r;
        }

        private static GameObject CreateBox(Transform parent, string name, Vector3 pos, Vector3 scale, Material mat)
        {
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = name;
            box.transform.SetParent(parent, false);
            box.transform.localPosition = pos;
            box.transform.localScale = scale;
            box.isStatic = true;
            if (mat != null)
            {
                box.GetComponent<Renderer>().sharedMaterial = mat;
            }
            return box;
        }

        private static void CreateDirectionalLight(Transform parent, string name, Vector3 euler, Color color, float intensity)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            obj.transform.rotation = Quaternion.Euler(euler);
            Light l = obj.AddComponent<Light>();
            l.type = LightType.Directional;
            l.color = color;
            l.intensity = intensity;
            l.shadows = LightShadows.Soft;
        }

        private static void CreatePointLight(Transform parent, string name, Vector3 pos, Color color, float intensity, float range)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            obj.transform.localPosition = pos;
            Light l = obj.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = color;
            l.intensity = intensity;
            l.range = range;
        }

        // ------------------------------------------------------------------
        // English Exhibition & Documentation Boards (Strictly Pure ASCII)
        // ------------------------------------------------------------------

        private static void BuildShowcaseExhibitionBoards(Transform envParent, Material frameMat)
        {
            GameObject boardsRoot = new GameObject("ShowcaseInfoBoards");
            boardsRoot.transform.SetParent(envParent, false);

            Color cyan = new Color(0.22f, 0.74f, 0.97f, 1f);
            Color emerald = new Color(0.20f, 0.83f, 0.60f, 1f);
            Color violet = new Color(0.66f, 0.33f, 0.97f, 1f);
            Color amber = new Color(0.96f, 0.62f, 0.04f, 1f);
            Color rose = new Color(0.96f, 0.25f, 0.37f, 1f);
            Color indigo = new Color(0.51f, 0.55f, 0.97f, 1f);

            // 1. Stage Header Banner above Main Cinema Screen
            CreateCompactBanner(
                boardsRoot.transform,
                "StageTitleBanner",
                new Vector3(0f, 5.48f, 7.50f),
                Vector3.zero,
                new Vector2(6.6f, 0.62f),
                cyan,
                "VR-VIDEO v1.7.0  |  NEXT-GEN VRCHAT CINEMA, LIVESTREAMS & VISUALIZER",
                "512 Collision-Free Rooms + 512 Shared Media Pool  |  2,048-Item Search & Series  |  YouTube / Twitch / FLAC-to-MP3",
                frameMat);

            // 2. Side Screen Sync Plaque above SideWallScreen
            CreateCompactBanner(
                boardsRoot.transform,
                "SideScreenLabel",
                new Vector3(10.42f, 3.98f, 0f),
                new Vector3(0f, 90f, 0f),
                new Vector2(3.2f, 0.42f),
                violet,
                "MULTI-SCREEN + AMBILIGHT SYNC",
                "Mirrors Video, Cover-Art & All 5 GPU Visualizer Modes Across Every Surface",
                frameMat);

            // 3. Podium Pedestal Plaque on front of ControlStand
            CreateCompactBanner(
                boardsRoot.transform,
                "PodiumLabel",
                new Vector3(0f, 0.56f, -2.21f),
                Vector3.zero,
                new Vector2(0.86f, 0.34f),
                emerald,
                "VR-VIDEO v1.7.0 CONTROL DECK",
                "4 Tabs  |  512 Auto-Assigned Rooms  |  2,048-Item Search & Series",
                frameMat);

            // 4. Front-Left Freestanding Welcome Monolith (faces SpawnPoint directly)
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_Welcome",
                new Vector3(-5.2f, 1.88f, -3.2f),
                new Vector3(0f, -35f, 0f),
                new Vector2(3.4f, 2.05f),
                cyan,
                "WELCOME  |  VR-VIDEO v1.7.0 SHOWCASE",
                "512 Collision-Free Rooms, 512 Shared Pool & 2,048-Item Search",
                "<b>VR-Video v1.7.0</b> is an open, update-stable VRChat cinema, livestream, and club player built for PC, Quest/Android, and iOS -- 100% usable inside VR without a phone, with optional NethServer 8 (NS8) superpowers:\n\n" +
                "  <color=#7DD3FC><b>- 512 Collision-Free Auto-Assigned Rooms + 512 Shared Media Pool:</b></color> Every world instance claims an unused room (<b>/r/1</b>..<b>/r/512</b>) via <b>suggestedFreeRooms</b> with 1-click <b>New Room</b>, inline PIN lock, copyable URL & Side QR.\n" +
                "  <color=#7DD3FC><b>- Full 2,048-Item In-World Search & Series -> Season -> Episode Grouping:</b></color> Search ALL 2,048 server-list slots instantly across every page, browse 2-level <b>[SERIES]</b> folders in exact <b>S01E01</b> order, or filter Playlists by <b>Live / Audio / Video</b>.\n" +
                "  <color=#7DD3FC><b>- YouTube / Twitch Live, FLAC-to-MP3 & Visuals:</b></color> YouTube VOD/Live, <b>Twitch Live</b>, auto Jellyfin <b>FLAC-to-MP3</b> 320kbps audio, Cover-Art, <b>5 GPU Visualizers</b>, <b>GPU Ambilight</b>, 3D SBS/OU, CC subtitles, chapters, SponsorBlock & Fair-Play.",
                "Live Demo Portal: https://vrvideo.bls-isp.net/r/1   |   VPM Package: com.vrvideo.player v1.7.0",
                frameMat,
                true);

            // 5. Front-Right Freestanding Quick-Try Monolith (faces SpawnPoint directly)
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_TryItNow",
                new Vector3(5.2f, 1.88f, -3.2f),
                new Vector3(0f, 35f, 0f),
                new Vector2(3.4f, 2.05f),
                emerald,
                "LIVE DEMO  |  TEST 512 ROOMS, SEARCH & SERIES",
                "Try VR-Video v1.7.0 at the Control Deck",
                "Walk up to the center 4-Tab Control Deck (100% usable inside VR without a phone!) and test live:\n\n" +
                "  <color=#6EE7B7><b>[1] 512 Collision-Free Auto-Assigned Rooms + 512 Shared Media Pool:</b></color> Click the short URL (<b>https://vrvideo.bls-isp.net/r/1</b>..<b>/r/512</b>) on the Side QR wing or Tab 3 to copy in VR/Desktop, tap <b>New Room</b> for a fresh free room, or scan QR for YouTube, Twitch Live & FLAC-to-MP3.\n" +
                "  <color=#6EE7B7><b>[2] Full 2,048-Item In-World Search & Series Grouping (Tab 2):</b></color> Open <b>Server Lists</b> to search ALL 2,048 items across all 32 pages with the VR keyboard, open <b>[SERIES]</b> folders for ordered <b>S01E01..</b> episodes, and return with <b>< Series</b>.\n" +
                "  <color=#6EE7B7><b>[3] Cover-Art, 5 Visualizers, Ambilight & 3D (Tab 3):</b></color> Play any <b>[AUDIO] Demo MP3</b> and cycle all 5 GPU themes, or toggle 3D SBS/OU, 21:9/4:3 Aspect, Ambilight, Spatial Audio & <b>CC Subtitles</b>.\n" +
                "  <color=#6EE7B7><b>[4] Fair-Play & Chapters (Tab 0):</b></color> Toggle <b>Fair Queue</b>, cast a <b>Vote Skip</b>, test <b>Lock: Approval</b>, or jump chapters & auto-skip sponsors.",
                "Tip: Enable \"Allow Untrusted URLs\" in VRChat Settings -> Comfort & Safety",
                frameMat,
                true);

            // 6. Left Wall #1 -- Direct-First, NS8 Fallback & Quest/iOS Smart-Transcode
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_01_DirectAndFallback",
                new Vector3(-10.405f, 2.25f, -5.2f),
                new Vector3(0f, -90f, 0f),
                new Vector2(3.8f, 2.35f),
                cyan,
                "ARCHITECTURE  |  01 OF 03",
                "Direct-First + 512 Shared Pool + Quest/FLAC-to-MP3",
                "VR-Video stays 100% standalone when direct playback works, while eliminating broken links, room collisions, and codec errors when NS8 is connected:\n\n" +
                "<color=#7DD3FC><b>1. Direct-First + YouTube/Twitch Relay + 512 Shared Media Pool</b></color>\n" +
                "Tries AVPro / UnityVideo directly first, switches backends on error, and resolves <b>YouTube VOD/Live</b> (SSRF-safe HLS token proxy), <b>Twitch Livestreams</b> (native .m3u8 redirect), and all <b>512 Web-Remote Rooms</b> via <b>512 shared dynamic slots</b> (<b>/api/v1/dyn/pc|android|ios/0..511</b>).\n\n" +
                "<color=#7DD3FC><b>2. Quest/iOS Smart-Transcode & Jellyfin FLAC-to-MP3 Audio</b></color>\n" +
                "Native H.264/AAC MP4 & MP3/M4A pass through at 0% CPU. Lossless <b>FLAC/ALAC/WAV</b> Jellyfin tracks automatically transcode to <b>320kbps stereo MP3</b> for AVPro across PC/Quest/iOS, while HEVC/MKV/AC3 videos use HLS transcode.\n\n" +
                "<color=#7DD3FC><b>3. Centralized 5.2s VRChat Download Scheduler</b></color>\n" +
                "Prioritizes Room polls, Server-List pages, Subtitles, Cover-Art & QR downloads without hitting VRChat's 5-second rate limit or leaking Quest VRAM.",
                "Protocol v1 stays 100% backwards compatible -- older worlds keep working without re-upload.",
                frameMat,
                false);

            // 7. Left Wall #2 -- Visuals, Cover-Art, Ambilight, 3D Cinema & Comfort
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_02_AudioVisualizer",
                new Vector3(-10.405f, 2.25f, -0.3f),
                new Vector3(0f, -90f, 0f),
                new Vector2(3.8f, 2.35f),
                violet,
                "VISUALS & COMFORT  |  02 OF 03",
                "Cover-Art, 5 GPU Themes, Ambilight & 3D Cinema",
                "Every visual comfort and atmosphere control runs locally per player on the GPU -- Quest GLES3 & PC Single-Pass Instanced Stereo safe:\n\n" +
                "  <color=#D8B4FE><b>- Rounded Cover-Art Card:</b></color> Displays album covers and movie posters cleanly inside the audio visualizer via our SSRF-safe JPEG thumbnail proxy.\n" +
                "  <color=#D8B4FE><b>- 5 AudioLink GPU Themes:</b></color> Switch live between <b>Spectrum Bars</b>, <b>Radial Pulse</b>, <b>Ambient Wave</b>, <b>Synthwave Grid</b> (neon horizon + beat sun), and <b>Club Plasma</b> (volumetric laser fans).\n" +
                "  <color=#D8B4FE><b>- Real-Time GPU Ambilight:</b></color> 9-tap room-glow shader lights walls and stage strips from live video or AudioLink colors -- zero ReadPixels, zero extra cameras (Off / Subtle / Vivid).\n" +
                "  <color=#D8B4FE><b>- Cinema Comfort:</b></color> Local <b>3D SBS / Over-Under</b> eye split, <b>16:9 / 21:9 / 4:3</b> aspect ratios, <b>Brightness & Gamma</b> sliders, and <b>2D Global / 3D Spatial</b> audio toggle.",
                "Shaders: VRVideo/ScreenVisualizer & VRVideo/Ambilight  |  Zero Extra Cameras",
                frameMat,
                false);

            // 8. Left Wall #3 -- 512 Collision-Free Rooms, Search, Subtitles, Chapters & Fair-Play
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_03_UpdatesAndLibraries",
                new Vector3(-10.405f, 2.25f, 4.6f),
                new Vector3(0f, -90f, 0f),
                new Vector2(3.8f, 2.35f),
                amber,
                "REMOTE, SUBTITLES & FAIR-PLAY  |  03 OF 03",
                "512 Collision-Free Rooms, Subtitles & Moderation",
                "Designed for hundreds of concurrent public hangouts, cinema nights, and DJ clubs without collisions or chaos:\n\n" +
                "  <color=#FCD34D><b>- 512 Auto-Assigned Rooms + 512 Shared Pool + Inline PIN Lock:</b></color> Instances claim free rooms (<b>/r/1</b>..<b>/r/512</b>) automatically via <b>suggestedFreeRooms</b>, switch rooms in 1 click (<b>New Room</b>), and lock with a 4-digit PIN.\n" +
                "  <color=#FCD34D><b>- Full 2,048-Item In-World Search & Series -> Season -> Episode Grouping:</b></color> Search ALL 2,048 server-list items across every page in VR and browse <b>[SERIES]</b> folders in episode order.\n" +
                "  <color=#FCD34D><b>- Synced SRT/VTT Subtitles (CC) + Chapters & SponsorBlock:</b></color> Local subtitle overlay (S / M / L) with O(log N) binary-search sync, chapter skipping, and optional owner SponsorBlock auto-skip.\n" +
                "  <color=#FCD34D><b>- Social Fair-Play:</b></color> Toggle <b>Round-Robin Fair Queue</b>, <b>Vote-to-Skip</b> (50% quorum), and <b>Lock: Approval</b> (guests propose, hosts Approve/Reject).",
                "Portal: https://vrvideo.bls-isp.net   |   512 Rooms + 512 Shared Slots + 2,048-Item Search",
                frameMat,
                false);

            // 9. Right Wall #1 -- Comparison: VR-Video v1.7.0 vs. Traditional VRChat Players
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_04_Comparison",
                new Vector3(10.405f, 2.25f, -5.4f),
                new Vector3(0f, 90f, 0f),
                new Vector2(4.2f, 2.45f),
                rose,
                "COMPARISON  |  WHY VR-VIDEO v1.7.0 STANDS OUT",
                "VR-Video v1.7.0 vs. Traditional VRChat Players",
                "<color=#FDA4AF><b>Zero-Reupload Resilience, YouTube/Twitch & FLAC-to-MP3</b></color>\n" +
                "  <color=#94A3B8>[Traditional]</color> Worlds break on YouTube/Twitch changes; Quest fails on HEVC/MKV/FLAC.\n" +
                "  <color=#6EE7B7>[VR-Video]   </color> Central NS8 yt-dlp + YouTube/Twitch Live + Quest HLS + FLAC-to-MP3.\n\n" +
                "<color=#FDA4AF><b>512 Collision-Free Auto-Assigned Rooms + 512 Shared Media Pool</b></color>\n" +
                "  <color=#94A3B8>[Traditional]</color> No phone remote or tiny hardcoded room pools that collide across worlds.\n" +
                "  <color=#6EE7B7>[VR-Video]   </color> 512 Rooms (/r/1..512) + 512 Shared Slots + suggestedFreeRooms + New Room.\n\n" +
                "<color=#FDA4AF><b>Full 2,048-Item Search, Series Grouping & Visuals</b></color>\n" +
                "  <color=#94A3B8>[Traditional]</color> Endless paging, flat episodes, black audio screens, no Ambilight or CC.\n" +
                "  <color=#6EE7B7>[VR-Video]   </color> Full 2,048-Item Search + Series -> Season -> Episode + 5 Vis + Ambilight + CC.\n\n" +
                "<color=#FDA4AF><b>Public Instance Fair-Play & Moderation</b></color>\n" +
                "  <color=#94A3B8>[Traditional]</color> All-or-nothing lock; one user floods the queue.\n" +
                "  <color=#6EE7B7>[VR-Video]   </color> Round-Robin Fair Queue, Vote-to-Skip quorum, Approval Queue & Room PIN.",
                "Direct-First offline safety combined with studio-grade cinema & club features.",
                frameMat,
                false);

            // 10. Right Wall #2 -- For World Creators: 3 Drop-In Prefab Skins & VPM Package
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_05_ForCreators",
                new Vector3(10.405f, 2.25f, 5.2f),
                new Vector3(0f, 90f, 0f),
                new Vector2(4.0f, 2.45f),
                indigo,
                "FOR WORLD CREATORS  |  3 DROP-IN PREFAB SKINS",
                "Install in 60 Seconds via VCC / VPM",
                "Add <b>com.vrvideo.player v1.7.0</b> via VRChat Creator Companion (VCC) and drag in one of <b>3 self-contained Creator Prefab Skins</b>:\n\n" +
                "  <color=#A5B4FC><b>1. VRVideo_ModernGlass.prefab:</b></color> Sleek floating dark-glass 4-tab panel + 16:9 screen + subtle Ambilight rim + subtitle bar.\n" +
                "  <color=#A5B4FC><b>2. VRVideo_CinemaConsole.prefab:</b></color> Tilted cinema podium + widescreen bezel + room Ambilight panels + subtitle bar.\n" +
                "  <color=#A5B4FC><b>3. VRVideo_ClubDJDeck.prefab:</b></color> Compact DJ desk + 2 AudioLink visualizer pillars + Club Plasma & Vivid Ambilight preset.\n\n" +
                "<color=#A5B4FC><b>1-Click Setup & Optional Self-Hosted NS8 Backend (512 Rooms + 512 Shared Slots):</b></color>\n" +
                "  Open <b>Tools -> VR-Video -> Player Setup & NS8 Baker</b> to pick a skin, auto-link AudioLink, wire Ambilight/Subtitles, or bake your own NethServer 8 relay.\n" +
                "  GitHub: <b>github.com/GeneraBlack/VR-Video</b>   |   NS8 Forge: <b>github.com/BLS-ISP/ns8-nethforge</b>",
                "Unity 2022.3.22f1  |  VRChat Worlds SDK 3.10+  |  UdonSharp 1.x  |  AudioLink Ready",
                frameMat,
                false);
        }

        private static void CreateInfoBoard(
            Transform parent,
            string name,
            Vector3 pos,
            Vector3 euler,
            Vector2 metersSize,
            Color accentColor,
            string badge,
            string headline,
            string bodyRichText,
            string footerText,
            Material frameMat,
            bool addFloorStand)
        {
            const float pixelsPerMeter = 400f;
            float pxW = metersSize.x * pixelsPerMeter;
            float pxH = metersSize.y * pixelsPerMeter;

            GameObject boardRoot = new GameObject(name);
            boardRoot.transform.SetParent(parent, false);
            boardRoot.transform.localPosition = pos;
            boardRoot.transform.localRotation = Quaternion.Euler(euler);

            // Physical dark matte bezel mounted behind the canvas (+localZ)
            CreateBox(
                boardRoot.transform,
                "Bezel",
                new Vector3(0f, 0f, 0.055f),
                new Vector3(metersSize.x + 0.14f, metersSize.y + 0.14f, 0.08f),
                frameMat);

            if (addFloorStand)
            {
                float bezelHalfH = (metersSize.y + 0.14f) * 0.5f;
                float legHeight = Mathf.Max(0.25f, pos.y - bezelHalfH);
                float legCenterY = -bezelHalfH - (legHeight * 0.5f);
                float legOffsetX = metersSize.x * 0.34f;
                CreateBox(boardRoot.transform, "StandLegLeft", new Vector3(-legOffsetX, legCenterY, 0.055f), new Vector3(0.10f, legHeight, 0.10f), frameMat);
                CreateBox(boardRoot.transform, "StandLegRight", new Vector3(legOffsetX, legCenterY, 0.055f), new Vector3(0.10f, legHeight, 0.10f), frameMat);
                CreateBox(boardRoot.transform, "StandBase", new Vector3(0f, -pos.y + 0.03f, 0.055f), new Vector3(metersSize.x * 0.82f, 0.06f, 0.42f), frameMat);
            }

            // WorldSpace Canvas (front surface faces local -Z)
            GameObject canvasObj = new GameObject("Canvas");
            canvasObj.transform.SetParent(boardRoot.transform, false);
            canvasObj.transform.localPosition = Vector3.zero;
            canvasObj.transform.localRotation = Quaternion.identity;
            float scale = 1f / pixelsPerMeter;
            canvasObj.transform.localScale = new Vector3(scale, scale, scale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rootRt = canvasObj.GetComponent<RectTransform>();
            rootRt.sizeDelta = new Vector2(pxW, pxH);

            // Dark-glass background panel
            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.055f, 0.075f, 0.118f, 0.97f);

            // Top glowing accent bar
            CreateUiRectImage(
                canvasObj.transform,
                "TopAccentBar",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(0f, -14f),
                Vector2.zero,
                accentColor);

            // Category badge pill
            TextMeshProUGUI badgeTmp = CreateBoardText(
                canvasObj.transform,
                "Badge",
                badge,
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(56f, -68f),
                new Vector2(-56f, -26f),
                24f,
                accentColor,
                FontStyles.Bold,
                TextAlignmentOptions.MidlineLeft,
                false,
                20f,
                24f);
            badgeTmp.characterSpacing = 4f;

            // Main board headline
            CreateBoardText(
                canvasObj.transform,
                "Headline",
                headline,
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(56f, -142f),
                new Vector2(-56f, -72f),
                44f,
                Color.white,
                FontStyles.Bold,
                TextAlignmentOptions.MidlineLeft,
                true,
                28f,
                46f);

            // Thin horizontal header divider
            CreateUiRectImage(
                canvasObj.transform,
                "HeaderDivider",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(56f, -158f),
                new Vector2(-56f, -155f),
                new Color(accentColor.r, accentColor.g, accentColor.b, 0.45f));

            // Main rich-text body with auto-sizing guard against overflow
            TextMeshProUGUI bodyTmp = CreateBoardText(
                canvasObj.transform,
                "Body",
                bodyRichText,
                new Vector2(0f, 0f),
                new Vector2(1f, 1f),
                new Vector2(56f, 82f),
                new Vector2(-56f, -176f),
                26f,
                new Color(0.89f, 0.92f, 0.96f, 1f),
                FontStyles.Normal,
                TextAlignmentOptions.TopLeft,
                true,
                18f,
                27f);
            bodyTmp.lineSpacing = 7f;

            // Subtle footer strip
            CreateUiRectImage(
                canvasObj.transform,
                "FooterBar",
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                Vector2.zero,
                new Vector2(0f, 64f),
                new Color(0.09f, 0.12f, 0.19f, 1f));

            CreateBoardText(
                canvasObj.transform,
                "Footer",
                footerText,
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                new Vector2(56f, 10f),
                new Vector2(-56f, 54f),
                21f,
                new Color(0.68f, 0.78f, 0.90f, 1f),
                FontStyles.Bold,
                TextAlignmentOptions.MidlineLeft,
                true,
                15f,
                22f);
        }

        private static void CreateCompactBanner(
            Transform parent,
            string name,
            Vector3 pos,
            Vector3 euler,
            Vector2 metersSize,
            Color accentColor,
            string title,
            string subtitle,
            Material frameMat)
        {
            const float pixelsPerMeter = 400f;
            float pxW = metersSize.x * pixelsPerMeter;
            float pxH = metersSize.y * pixelsPerMeter;

            GameObject bannerRoot = new GameObject(name);
            bannerRoot.transform.SetParent(parent, false);
            bannerRoot.transform.localPosition = pos;
            bannerRoot.transform.localRotation = Quaternion.Euler(euler);

            CreateBox(
                bannerRoot.transform,
                "Bezel",
                new Vector3(0f, 0f, 0.045f),
                new Vector3(metersSize.x + 0.08f, metersSize.y + 0.08f, 0.06f),
                frameMat);

            GameObject canvasObj = new GameObject("Canvas");
            canvasObj.transform.SetParent(bannerRoot.transform, false);
            canvasObj.transform.localPosition = Vector3.zero;
            canvasObj.transform.localRotation = Quaternion.identity;
            float scale = 1f / pixelsPerMeter;
            canvasObj.transform.localScale = new Vector3(scale, scale, scale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rootRt = canvasObj.GetComponent<RectTransform>();
            rootRt.sizeDelta = new Vector2(pxW, pxH);

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.055f, 0.075f, 0.125f, 0.96f);

            CreateUiRectImage(
                canvasObj.transform,
                "AccentStrip",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(0f, -8f),
                Vector2.zero,
                accentColor);

            CreateBoardText(
                canvasObj.transform,
                "Title",
                title,
                new Vector2(0f, 0.46f),
                new Vector2(1f, 1f),
                new Vector2(24f, 0f),
                new Vector2(-24f, -12f),
                38f,
                Color.white,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                18f,
                46f);

            CreateBoardText(
                canvasObj.transform,
                "Subtitle",
                subtitle,
                new Vector2(0f, 0f),
                new Vector2(1f, 0.48f),
                new Vector2(24f, 8f),
                new Vector2(-24f, 0f),
                24f,
                new Color(0.75f, 0.86f, 0.98f, 1f),
                FontStyles.Normal,
                TextAlignmentOptions.Center,
                true,
                14f,
                28f);
        }

        private static void CreateUiRectImage(
            Transform parent,
            string name,
            Vector2 anchorMin,
            Vector2 anchorMax,
            Vector2 offsetMin,
            Vector2 offsetMax,
            Color color)
        {
            GameObject go = new GameObject(name);
            go.transform.SetParent(parent, false);
            RectTransform rt = go.AddComponent<RectTransform>();
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.offsetMin = offsetMin;
            rt.offsetMax = offsetMax;
            Image img = go.AddComponent<Image>();
            img.color = color;
        }

        private static TextMeshProUGUI CreateBoardText(
            Transform parent,
            string name,
            string text,
            Vector2 anchorMin,
            Vector2 anchorMax,
            Vector2 offsetMin,
            Vector2 offsetMax,
            float fontSize,
            Color color,
            FontStyles style,
            TextAlignmentOptions alignment,
            bool autoSize,
            float minSize,
            float maxSize)
        {
            GameObject go = new GameObject(name);
            go.transform.SetParent(parent, false);
            RectTransform rt = go.AddComponent<RectTransform>();
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.offsetMin = offsetMin;
            rt.offsetMax = offsetMax;

            TextMeshProUGUI tmp = go.AddComponent<TextMeshProUGUI>();
            TMP_FontAsset defaultFont = ResolveDefaultTmpFont();
            if (defaultFont != null)
            {
                tmp.font = defaultFont;
            }
            tmp.text = text;
            tmp.fontSize = fontSize;
            tmp.color = color;
            tmp.fontStyle = style;
            tmp.alignment = alignment;
            tmp.richText = true;
            tmp.enableWordWrapping = true;
            tmp.enableAutoSizing = autoSize;
            if (autoSize)
            {
                tmp.fontSizeMin = minSize;
                tmp.fontSizeMax = maxSize;
            }
            return tmp;
        }
    }
}
