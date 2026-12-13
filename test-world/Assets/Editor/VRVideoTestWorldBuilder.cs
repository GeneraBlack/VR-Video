using System;
using System.Collections.Generic;
using UdonSharp;
using UdonSharp.Compiler;
using UdonSharpEditor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using VRC.SDK3.Components;
using VRC.SDKBase;
using VRVideo;
using VRVideo.Editor;

namespace VRVideo.TestWorld
{
    /// <summary>
    /// Builds a complete, ready-to-upload VRChat Test World scene (PC, Quest/Android, iOS)
    /// showcasing VR-Video: Multi-Screen Cinema + Wall Screen, AudioLink integration,
    /// automatic Audio-only Screen Visualizer (MP3/Audio streams), and Control Panel.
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

            // ---- Materials ----
            Material floorMat = CreateSimpleMaterial("FloorMat.mat", new Color(0.10f, 0.11f, 0.15f), 0.15f, 0.45f);
            Material wallMat = CreateSimpleMaterial("WallMat.mat", new Color(0.13f, 0.15f, 0.20f), 0.05f, 0.25f);
            Material stageMat = CreateSimpleMaterial("StageMat.mat", new Color(0.07f, 0.08f, 0.11f), 0.2f, 0.6f);
            Material benchMat = CreateSimpleMaterial("BenchMat.mat", new Color(0.18f, 0.20f, 0.27f), 0.1f, 0.35f);
            Material frameMat = CreateSimpleMaterial("ScreenFrameMat.mat", new Color(0.03f, 0.04f, 0.06f), 0.3f, 0.7f);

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

            // Seating Benches
            CreateBox(env.transform, "BenchRowLeft", new Vector3(-3.2f, 0.35f, -5.2f), new Vector3(3.6f, 0.7f, 0.9f), benchMat);
            CreateBox(env.transform, "BenchRowRight", new Vector3(3.2f, 0.35f, -5.2f), new Vector3(3.6f, 0.7f, 0.9f), benchMat);
            CreateBox(env.transform, "ControlStand", new Vector3(0f, 0.55f, -2.0f), new Vector3(0.35f, 1.1f, 0.35f), stageMat);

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

            // ---- Spawn VR-Video Player Rig via our Official Editor Setup API ----
            GameObject rig = VRVideoSetupWindow.CreateRigInActiveScene();
            rig.name = "VRVideoPlayerRig";
            rig.transform.position = Vector3.zero;

            VRVideoPlayerCore core = rig.GetComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = rig.GetComponent<VRVideoRemoteClient>();
            VRVideoScreenManager screenMgr = rig.GetComponent<VRVideoScreenManager>();
            VRVideoAudioLinkBridge audioBridge = rig.GetComponent<VRVideoAudioLinkBridge>();
            VRVideoUIController uiCtrl = rig.GetComponentInChildren<VRVideoUIController>(true);

            // Bake https://vrvideo.bls-isp.net as automatic NS8 fallback + 2,048 Server-List slots (player stays Direct-First)
            if (remote != null)
            {
                VRVideoSetupWindow.BakeNs8Slots(remote, "https://vrvideo.bls-isp.net", VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS);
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

            // Add Secondary Side Screen (proves Multi-Screen video + synced Audio-Only Screen Visualizer!)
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
                EditorUtility.SetDirty(screenMgr);
            }
            if (uiCtrl != null)
            {
                uiCtrl.visualizerTargetRenderers = allScreens;
                // Place interactive Control Panel ergonomically on the control stand facing spawn
                uiCtrl.transform.localPosition = new Vector3(0f, 1.55f, -2.0f);
                uiCtrl.transform.localRotation = Quaternion.Euler(14f, 0f, 0f);
                uiCtrl.transform.localScale = new Vector3(0.0018f, 0.0018f, 0.0018f);
                EditorUtility.SetDirty(uiCtrl);
            }

            // Link AudioLink explicitly
            if (audioBridge != null && audioLinkBehaviour != null)
            {
                audioBridge.audioLinkBehaviour = audioLinkBehaviour;
                EditorUtility.SetDirty(audioBridge);
            }

            // Pre-populate Demo Local Playlist so Audio-Only Visualizer & Video work immediately without NS8
            if (core != null)
            {
                List<string> demoUrls = new List<string>
                {
                    "https://download.samplelib.com/mp3/sample-15s.mp3",
                    "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
                    "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
                    "https://download.samplelib.com/mp3/sample-12s.mp3"
                };
                List<string> demoTitles = new List<string>
                {
                    "[AUDIO] Demo MP3 — Audio-Visualizer Test 1",
                    "[VIDEO] Big Buck Bunny (Direct HTTPS MP4 — PC/Quest/iOS)",
                    "[YOUTUBE] Big Buck Bunny 60fps (YouTube Test)",
                    "[AUDIO] Demo MP3 — Audio-Visualizer Test 2"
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

            // Add Preview Camera for Unity Editor inspection (disabled in build or standard MainCamera)
            GameObject camObj = new GameObject("EditorPreviewCamera");
            camObj.tag = "MainCamera";
            camObj.transform.position = new Vector3(0f, 2.2f, -6.5f);
            camObj.transform.LookAt(new Vector3(0f, 2.4f, 6.0f));
            camObj.AddComponent<Camera>();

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
            Debug.Log("[VRVideoTestWorld] Saved Test World scene to " + ScenePath + " (AudioLink linked: " + (audioLinkBehaviour != null) + ").");
        }

        private static void EnsureTmpEssentialResources()
        {
            if (AssetDatabase.IsValidFolder("Assets/TextMesh Pro")) return;
            string pkgPath = "Packages/com.unity.textmeshpro/Package Resources/TMP Essential Resources.unitypackage";
            if (System.IO.File.Exists(pkgPath))
            {
                AssetDatabase.ImportPackage(pkgPath, false);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                Debug.Log("[VRVideoTestWorld] Imported TextMeshPro Essential Resources.");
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
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoUIController.cs"
            };

            bool createdAny = false;
            for (int i = 0; i < scriptPaths.Length; i++)
            {
                string csPath = scriptPaths[i];
                string assetPath = csPath.Substring(0, csPath.Length - 3) + ".asset";
                UdonSharpProgramAsset existing = AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(assetPath);
                if (existing != null) continue;

                MonoScript monoScript = AssetDatabase.LoadAssetAtPath<MonoScript>(csPath);
                if (monoScript == null)
                {
                    throw new InvalidOperationException("Could not load MonoScript at " + csPath);
                }

                UdonSharpProgramAsset prog = ScriptableObject.CreateInstance<UdonSharpProgramAsset>();
                prog.sourceCsScript = monoScript;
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
            }
            Debug.Log("[VRVideoTestWorld] All 7 VR-Video UdonSharpProgramAssets compiled cleanly to Udon bytecode!");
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
    }
}
