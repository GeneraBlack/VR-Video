using System;
using System.Collections.Generic;
using System.IO;
using TMPro;
using UdonSharp;
using UdonSharp.Compiler;
using UdonSharpEditor;
using UnityEditor;
using UnityEditor.Events;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDKBase;
using VRC.Udon;
using VRVideo;
using VRVideo.Editor;

namespace VRVideo.TestWorld
{
    /// <summary>
    /// Builds a complete, ready-to-upload English VRChat 4-Zone Architectural Showcase World (v3.0.6)
    /// (PC, Quest/Android, iOS) powered by 1 synchronized Master VR-Video Player across 4 rooms:
    /// 1) CENTER HALL: Cozy Alpine Chalet Cabin Lounge (timber plank floor + normal map, stone hearth
    ///    with animated fireplace shader + flickering firelight, 6 night-forest panoramic windows,
    ///    bookshelves & potted plants, 4 VRCStation armchairs + 2 VRCStation sofas, 4-Room Teleporter,
    ///    VRVideo_VenueTheme_Controller + WallSign + StageBanner, Cabin Avatar Mirror Off/Low/High,
    ///    Main Control Deck, Portable Remote + QR Stand, and Stage);
    /// 2) LEFT WING: Dedicated Luxury Private Cinema Theater (17.0m x 24.4m, 9.6m x 5.4m screen + motorized
    ///    crimson velvet curtains & scalloped valance + GPU Ambilight, 24 clickable VRCStation VIP recliners
    ///    across 3 tiers with glowing ROW A/B/C markers & gunmetal-brass handrails, concession props,
    ///    auto-dimming CinemaHouseLight via VRVideoCinemaLightingHook, and Cinema Control Pod);
    /// 3) RIGHT WING: Full-Scale EDM Superclub & Disco Arena (21.0m x 24.4m, raised DJ Stage with VRV_Club_DJBooth,
    ///    8.4m x 4.72m Club Backdrop Screen, 2 Visualizer Towers, 4 Club Sound Stacks + AudioLink, 4-corner Box-Truss
    ///    Mega-Rig canopy with Mirrorball shader, Floor Haze shader, 10 Moving Heads + 2 Laser Fans + 10 LED/VU Bars,
    ///    VRVideo_EventBrand_StageBanner over DJ stage, 8m x 8m Reactive Dancefloor, interactive DMX Console,
    ///    Elevated Neon Club Bar with 5 VRCStation Barstools, VIP Lounge VRCStation sofas, and Club Avatar Mirror Off/Low/High);
    /// 4) SOUTH REAR WING: Creator Expo & Feature Gallery (25.0m x 17.0m, 8 Feature Boards 01-08, Comparison Matrix,
    ///    Creator Inputs & Outputs Interactive Labs, 3D Prefab Hardware Showroom, and Remote Moderation Suite with overhauled 12-segment Staff Wristband);
    /// 5) SOUTH BRANDING ENGINE v2 & 48-PREFAB PAVILION (25.0m x 15.0m open extension behind South Expo, connected via 4.4m portal):
    ///    Live Showcase for all 26 new v3.0.6 Prefabs (48 Prefabs total, 9 Quest-safe Branding Shaders, VIP Photo Wall, Selfie Frame,
    ///    3D Hologram Logo, Logo Gobo, Confetti Brand-Drop, 360 LED Ticker, Waving Flags, Welcome Arch, Merch Glowsticks, Standing Info Totem,
    ///    Branded DJ Booth, Bar Counter, Talk Panel Desk, Sponsor Backwall, VIP Lounge Sofa, Cocktail Table, VIP Velvet Rope, Karaoke Mic Stand,
    ///    Expo Booth Module, Audio Zone Trigger, Now Playing Board, Mirror Toggle Station, Brand Laser Pillars & Sky Neon Ring).
    /// Demonstrates all VR-Video v3.0.6 features: Branding Engine v2 (Smart Atlas 2.0, Brand-Kits, HD Intro Stinger, 4-Slide GPU Carousel, White-Label Web-Remote & OBS Overlay), Option C Remote Moderation Engine + Overhauled Staff Wristband + 6 Drop-In Moderation Prefabs + Creator Kill-Switch, Global & World Profile Default Branding Studio, Live Room Branding Atlas (2048x2048 Logo/Poster/Banner),
    /// Swappable Idle Event Branding, Venue Theme Engine (6 Venue Modes + Dual Brand Colors + Live Ticker), Per-Room Idle Branding (Global / Custom / None),
    /// Fast Sync, 512 Rooms, 2,048-Item Search, Series -> Season -> Episode Grouping, Host Mode, Watch-Party Sync,
    /// Now-Playing Toast, AudioLink + Standalone Fallback, and VRVideoCinemaLightingHook.
    /// </summary>
    public static class VRVideoTestWorldBuilder
    {
        private const string SceneDir = "Assets/Scenes";
        private const string ScenePath = "Assets/Scenes/VRVideoTestWorld.unity";
        private const string RootAssetDir = "Assets/VRVideoTestWorld";
        private const string TexturesDir = "Assets/VRVideoTestWorld/Textures";
        private const string MaterialsDir = "Assets/VRVideoTestWorld/Materials";
        private const string ModelsDir = "Assets/VRVideoTestWorld/Models";
        private const string VrcWorldPrefabPath = "Packages/com.vrchat.worlds/Samples/UdonExampleScene/Prefabs/VRCWorld.prefab";
        private const string VrcMirrorPrefabPath = "Packages/com.vrchat.worlds/Samples/UdonExampleScene/Prefabs/VRCMirror.prefab";
        private const string AudioLinkPrefabPath = "Packages/com.llealloo.audiolink/Runtime/AudioLink.prefab";

        private struct MaterialPalette
        {
            public Material SlateFloor;
            public Material CabinWoodFloor;
            public Material CabinStone;
            public Material CinemaCarpet;
            public Material WallAcousticWide;
            public Material WallAcousticLong;
            public Material CeilingAcoustic;
            public Material WoodSlats;
            public Material CinemaWallDark;
            public Material CinemaCeilingDark;
            public Material CinemaWoodSlatsDark;
            public Material WalnutTrim;
            public Material Gunmetal;
            public Material ObsidianStage;
            public Material BezelDark;
            public Material BrassAccent;
            public Material LoungeRug;
            public Material Upholstery;
            public Material PillowCyan;
            public Material PillowAmber;
            public Material LedWarmGold;
            public Material LedCyan;
            public Material LedMagenta;
            public Material LedSoftWhite;
            public Material LedViolet;
            public Material LedEmerald;
            public Material StageAmbilight;
            public Material LogoEmblem;
            public Material CabinForestNight;
            public Material ClubMirrorball;
            public Material ClubFloorHaze;
            public Cubemap StudioReflection;
            public Dictionary<string, Material> TestWorldProps;
        }

        [MenuItem("Tools/VR-Video/Build Test World Scene")]
        public static void BuildTestWorldMenu()
        {
            BuildTestWorldInternal();
        }

        [MenuItem("Tools/VR-Video/Capture Preview Screenshots")]
        public static void CapturePreviewScreenshotsMenu()
        {
            CapturePreviewScreenshotsInternal();
        }

        [MenuItem("Tools/VR-Video/Capture 4-Zone Showcase Screenshots (1920x1080)")]
        public static void CaptureV250LightshowScreenshotsMenu()
        {
            CaptureV250LightshowScreenshotsInternal();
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

        public static void BuildAndCapture3ZoneBatch()
        {
            BuildAndCaptureV250Batch();
        }

        public static void BuildAndCapture4ZoneBatch()
        {
            BuildAndCaptureV260Batch();
        }

        public static void BuildAndCaptureV260Batch()
        {
            try
            {
                BuildTestWorldInternal();
                if (!string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("VRVIDEO_V250_OUT_DIRS")))
                {
                    CaptureV250LightshowScreenshotsInternal();
                }
                CaptureV260BrandingScreenshotsInternal();
                Debug.Log("[VRVideoTestWorld] v3.0.6 4-Zone batch build + 1920x1080 screenshots completed cleanly.");
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(0);
                }
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] v3.0.6 4-Zone batch build/capture FAILED: " + ex);
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(1);
                }
            }
        }

        public static void CaptureV260BrandingScreenshotsBatch()
        {
            try
            {
                CaptureV260BrandingScreenshotsInternal();
                Debug.Log("[VRVideoTestWorld] v3.0.6 branding & venue theme screenshot capture completed cleanly.");
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(0);
                }
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] v3.0.6 branding screenshot capture FAILED: " + ex);
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(1);
                }
            }
        }

        public static void BuildAndCaptureV250Batch()
        {
            try
            {
                BuildTestWorldInternal();
                CaptureV250LightshowScreenshotsInternal();
                Debug.Log("[VRVideoTestWorld] v3.0.6 4-Zone batch build + 1920x1080 screenshots completed cleanly.");
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(0);
                }
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] v3.0.6 4-Zone batch build/capture FAILED: " + ex);
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(1);
                }
            }
        }

        public static void CaptureV250LightshowScreenshotsBatch()
        {
            try
            {
                CaptureV250LightshowScreenshotsInternal();
                Debug.Log("[VRVideoTestWorld] v2.5.0 lightshow screenshot capture completed cleanly.");
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(0);
                }
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] v2.5.0 lightshow screenshot capture FAILED: " + ex);
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(1);
                }
            }
        }

        public static void CapturePreviewScreenshotsBatch()
        {
            try
            {
                CapturePreviewScreenshotsInternal();
                Debug.Log("[VRVideoTestWorld] Preview screenshot capture completed cleanly.");
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(0);
                }
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] Preview screenshot capture FAILED: " + ex);
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(1);
                }
            }
        }

        private static void CapturePreviewScreenshotsInternal()
        {
            string outDir = Environment.GetEnvironmentVariable("VRVIDEO_PREVIEW_OUT");
            if (string.IsNullOrWhiteSpace(outDir))
            {
                outDir = Path.GetFullPath("Logs/PreviewShots");
            }
            else
            {
                outDir = Path.GetFullPath(outDir.Trim());
            }
            Directory.CreateDirectory(outDir);

            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);

            // Force TextMeshPro & WorldSpace Canvases to build SDF meshes before batchmode camera render
            Canvas.ForceUpdateCanvases();
            TextMeshProUGUI[] allTmp = UnityEngine.Object.FindObjectsOfType<TextMeshProUGUI>(true);
            for (int i = 0; i < allTmp.Length; i++)
            {
                if (allTmp[i] != null)
                {
                    allTmp[i].ForceMeshUpdate(true, true);
                }
            }
            Canvas.ForceUpdateCanvases();

            const int width = 1280;
            const int height = 720;

            GameObject tempCamObj = null;
            RenderTexture rt = null;
            Texture2D tex = null;
            RenderTexture prevActive = RenderTexture.active;

            try
            {
                tempCamObj = new GameObject("TempPreviewCaptureCamera");
                tempCamObj.hideFlags = HideFlags.DontSave;
                Camera cam = tempCamObj.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.04f, 0.055f, 0.085f, 1f);
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 120f;
                cam.allowHDR = false;
                cam.allowMSAA = true;

                rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                rt.antiAliasing = 4;
                rt.Create();

                tex = new Texture2D(width, height, TextureFormat.RGB24, false);

                CaptureShot(cam, rt, tex, Path.Combine(outDir, "01_spawn_view.png"),
                    new Vector3(0f, 2.35f, -11.8f), new Vector3(0f, 2.55f, 6.5f), 62f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "02_control_deck.png"),
                    new Vector3(0f, 1.85f, -4.55f), new Vector3(0f, 1.62f, -1.60f), 50f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "03_left_gallery.png"),
                    new Vector3(-4.6f, 2.45f, 0.2f), new Vector3(-12.22f, 2.35f, 0.2f), 62f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "04_right_gallery.png"),
                    new Vector3(3.2f, 2.45f, 2.2f), new Vector3(12.22f, 2.40f, 2.2f), 64f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "05_rear_gallery.png"),
                    new Vector3(0f, 2.45f, -6.2f), new Vector3(0f, 2.45f, -13.68f), 60f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "06_creator_inputs_lab.png"),
                    new Vector3(-4.15f, 1.95f, -0.05f), new Vector3(-6.80f, 1.70f, 3.40f), 54f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "07_creator_outputs_lab.png"),
                    new Vector3(4.15f, 1.95f, -0.05f), new Vector3(6.80f, 1.75f, 3.40f), 54f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "08_v200_remote_and_zone.png"),
                    new Vector3(2.68f, 1.30f, -3.55f), new Vector3(2.18f, 0.90f, -2.48f), 42f);

                // Dedicated 3D Hardware & Prefab Showroom Close-Up Studio Shots
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "v230_podium_and_speakers.png"),
                    new Vector3(-0.15f, 2.05f, -5.25f), new Vector3(-0.20f, 1.65f, 1.50f), 60f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "v230_lounge_tablet_qr.png"),
                    new Vector3(2.75f, 1.24f, -3.52f), new Vector3(2.24f, 0.94f, -2.48f), 38f);
                CaptureShot(cam, rt, tex, Path.Combine(outDir, "v230_prefab_showroom.png"),
                    new Vector3(-7.15f, 1.85f, -8.35f), new Vector3(-9.90f, 1.35f, -12.70f), 58f);
            }
            finally
            {
                RenderTexture.active = prevActive;
                if (tempCamObj != null)
                {
                    Camera cam = tempCamObj.GetComponent<Camera>();
                    if (cam != null) cam.targetTexture = null;
                    UnityEngine.Object.DestroyImmediate(tempCamObj);
                }
                if (rt != null)
                {
                    rt.Release();
                    UnityEngine.Object.DestroyImmediate(rt);
                }
                if (tex != null)
                {
                    UnityEngine.Object.DestroyImmediate(tex);
                }
            }
        }

        private static void CaptureV250LightshowScreenshotsInternal()
        {
            string rawDirs = Environment.GetEnvironmentVariable("VRVIDEO_V250_OUT_DIRS");
            List<string> outDirs = new List<string>();
            if (!string.IsNullOrWhiteSpace(rawDirs))
            {
                string[] parts = rawDirs.Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries);
                for (int i = 0; i < parts.Length; i++)
                {
                    string trimmed = parts[i].Trim();
                    if (!string.IsNullOrEmpty(trimmed))
                    {
                        string full = Path.GetFullPath(trimmed);
                        Directory.CreateDirectory(full);
                        outDirs.Add(full);
                    }
                }
            }
            if (outDirs.Count == 0)
            {
                string fallbackDir = Path.GetFullPath("Logs/V250Screens");
                Directory.CreateDirectory(fallbackDir);
                outDirs.Add(fallbackDir);
            }

            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);

            // Force TextMeshPro & WorldSpace Canvases to build meshes cleanly before batchmode GPU render
            Canvas.ForceUpdateCanvases();
            TextMeshProUGUI[] allTmp = UnityEngine.Object.FindObjectsOfType<TextMeshProUGUI>(true);
            for (int i = 0; i < allTmp.Length; i++)
            {
                if (allTmp[i] != null)
                {
                    allTmp[i].ForceMeshUpdate(true, true);
                }
            }
            Canvas.ForceUpdateCanvases();

            // Drive live standalone FFT shader globals & staggered fixture MaterialPropertyBlocks so
            // volumetric beams, dual-plane laser fan, 16-cell LED bars, 8x8m dancefloor, screens & Ambilight render vibrantly
            float[] demoSpectrum = new float[32];
            for (int b = 0; b < 32; b++)
            {
                float norm = b / 31.0f;
                demoSpectrum[b] = Mathf.Clamp01(0.92f - norm * 0.45f + 0.24f * Mathf.Sin(b * 0.65f + 0.5f));
            }
            Shader.SetGlobalFloat("_UdonVRVHasLocalAudio", 1.0f);
            Shader.SetGlobalVector("_UdonVRVBands", new Vector4(0.80f, 0.56f, 0.52f, 0.62f));
            Shader.SetGlobalFloatArray("_UdonVRVSpectrum", demoSpectrum);

            VRVideoClubLightshowDriver clubDriver = UnityEngine.Object.FindObjectOfType<VRVideoClubLightshowDriver>();
            VRVideoScreenManager screenMgr = UnityEngine.Object.FindObjectOfType<VRVideoScreenManager>();
            VRVideoAmbilightDriver ambilightDriver = UnityEngine.Object.FindObjectOfType<VRVideoAmbilightDriver>();
            MaterialPropertyBlock previewMpb = new MaterialPropertyBlock();
            Color colA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
            Color colB = new Color(1.0f, 0.12f, 0.68f, 1.0f);

            if (screenMgr != null)
            {
                Texture2D heroThumb = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturesDir + "/VRVideo_WorldThumbnail_16x9.png");
                ApplyScreenPreviewBlock(screenMgr.screenRenderers, previewMpb, heroThumb, false, 0f, 1.0f);
                ApplyScreenPreviewBlock(screenMgr.secondaryScreens, previewMpb, heroThumb, true, 3f, 0.72f);
                ApplyScreenPreviewBlock(screenMgr.visualizerOnlyRenderers, previewMpb, null, true, 0f, 1.0f);
            }

            if (ambilightDriver != null && ambilightDriver.ambilightRenderers != null)
            {
                Color cabinAmbPrimary = new Color(1.00f, 0.68f, 0.24f, 1.0f);
                Color cabinAmbSecondary = new Color(0.24f, 0.62f, 0.80f, 1.0f);
                Color cinemaAmbPrimary = new Color(0.20f, 0.56f, 0.96f, 1.0f);
                Color cinemaAmbSecondary = new Color(1.00f, 0.70f, 0.26f, 1.0f);

                for (int i = 0; i < ambilightDriver.ambilightRenderers.Length; i++)
                {
                    Renderer r = ambilightDriver.ambilightRenderers[i];
                    if (r == null) continue;
                    string rName = r.gameObject.name;
                    bool isDiscoAmb = rName.StartsWith("Club", StringComparison.OrdinalIgnoreCase) ||
                                      rName.StartsWith("Disco", StringComparison.OrdinalIgnoreCase);
                    bool isCinemaAmb = rName.StartsWith("Cinema", StringComparison.OrdinalIgnoreCase);

                    r.GetPropertyBlock(previewMpb);
                    previewMpb.SetFloat("_VRV_IsPlaying", 1.0f);
                    if (isDiscoAmb)
                    {
                        previewMpb.SetFloat("_VisualizerMix", 1.0f);
                        previewMpb.SetFloat("_AmbilightIntensity", 1.25f);
                        previewMpb.SetColor("_AccentColor", colA);
                        previewMpb.SetColor("_SecondaryColor", colB);
                    }
                    else if (isCinemaAmb)
                    {
                        previewMpb.SetFloat("_VisualizerMix", 0.55f);
                        previewMpb.SetFloat("_AmbilightIntensity", 0.85f);
                        previewMpb.SetColor("_AccentColor", cinemaAmbPrimary);
                        previewMpb.SetColor("_SecondaryColor", cinemaAmbSecondary);
                    }
                    else
                    {
                        // Cozy Cabin stage, side screen & labs get warm amber + soft teal Ambilight
                        previewMpb.SetFloat("_VisualizerMix", 0.60f);
                        previewMpb.SetFloat("_AmbilightIntensity", 0.65f);
                        previewMpb.SetColor("_AccentColor", cabinAmbPrimary);
                        previewMpb.SetColor("_SecondaryColor", cabinAmbSecondary);
                    }
                    r.SetPropertyBlock(previewMpb);
                }
            }

            if (screenMgr != null && screenMgr.visualizerOnlyRenderers != null)
            {
                Color cabinVisA = new Color(1.00f, 0.72f, 0.28f, 1.0f);
                Color cabinVisB = new Color(0.24f, 0.68f, 0.88f, 1.0f);
                for (int i = 0; i < screenMgr.visualizerOnlyRenderers.Length; i++)
                {
                    Renderer vr = screenMgr.visualizerOnlyRenderers[i];
                    if (vr == null) continue;
                    bool isCabinTower = vr.gameObject.name.StartsWith("StageVisualizer", StringComparison.OrdinalIgnoreCase);
                    vr.GetPropertyBlock(previewMpb);
                    previewMpb.SetColor("_PrimaryColor", isCabinTower ? cabinVisA : colA);
                    previewMpb.SetColor("_SecondaryColor", isCabinTower ? cabinVisB : colB);
                    vr.SetPropertyBlock(previewMpb);
                }
            }

            if (clubDriver != null)
            {
                // Stagger alternating Cyan / Magenta beam phases across all Moving Heads (matched to Fresnel lens tint!)
                if (clubDriver.beamRenderers != null)
                {
                    for (int i = 0; i < clubDriver.beamRenderers.Length; i++)
                    {
                        Renderer r = clubDriver.beamRenderers[i];
                        if (r == null) continue;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetFloat("_VRV_ClubIntensity", 0.68f);
                        previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        previewMpb.SetFloat("_VRV_PhaseOffset", (i % 2 == 0) ? 2.25f : 0.0f);
                        previewMpb.SetColor("_VRV_ColorA", colA);
                        previewMpb.SetColor("_VRV_ColorB", colB);
                        previewMpb.SetFloat("_VRV_Speed", 1.0f);
                        r.SetPropertyBlock(previewMpb);
                    }
                }
                if (clubDriver.laserRenderers != null)
                {
                    for (int i = 0; i < clubDriver.laserRenderers.Length; i++)
                    {
                        Renderer r = clubDriver.laserRenderers[i];
                        if (r == null) continue;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetFloat("_VRV_ClubIntensity", 0.78f);
                        previewMpb.SetFloat("_VRV_ClubMode", 0.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        // phase = 1.21 rad zeroes crossSweep = cos(-phase * 1.3) for 100% left-right symmetry
                        previewMpb.SetFloat("_VRV_PhaseOffset", 1.21f + i * 0.45f);
                        previewMpb.SetColor("_VRV_ColorA", colA);
                        previewMpb.SetColor("_VRV_ColorB", colB);
                        previewMpb.SetFloat("_VRV_Speed", 1.0f);
                        r.SetPropertyBlock(previewMpb);
                    }
                }
                if (clubDriver.ledBarRenderers != null)
                {
                    for (int i = 0; i < clubDriver.ledBarRenderers.Length; i++)
                    {
                        Renderer r = clubDriver.ledBarRenderers[i];
                        if (r == null) continue;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetFloat("_VRV_ClubIntensity", 1.15f);
                        previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        previewMpb.SetFloat("_VRV_PhaseOffset", i * 0.85f);
                        previewMpb.SetColor("_VRV_ColorA", colA);
                        previewMpb.SetColor("_VRV_ColorB", colB);
                        previewMpb.SetFloat("_VRV_Speed", 1.0f);
                        r.SetPropertyBlock(previewMpb);
                    }
                }
                if (clubDriver.dancefloorRenderers != null)
                {
                    for (int i = 0; i < clubDriver.dancefloorRenderers.Length; i++)
                    {
                        Renderer r = clubDriver.dancefloorRenderers[i];
                        if (r == null) continue;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetFloat("_VRV_ClubIntensity", 1.18f);
                        previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        previewMpb.SetFloat("_VRV_PhaseOffset", 0.35f + i * 0.45f);
                        previewMpb.SetColor("_VRV_ColorA", colA);
                        previewMpb.SetColor("_VRV_ColorB", colB);
                        previewMpb.SetFloat("_VRV_Speed", 1.0f);
                        r.SetPropertyBlock(previewMpb);
                    }
                }
                if (clubDriver.fixtureLensRenderers != null)
                {
                    for (int i = 0; i < clubDriver.fixtureLensRenderers.Length; i++)
                    {
                        Renderer r = clubDriver.fixtureLensRenderers[i];
                        if (r == null) continue;
                        Color tint = (i % 2 == 1) ? colB : colA;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetColor("_EmissionColor", new Color(tint.r * 1.6f, tint.g * 1.6f, tint.b * 1.6f, 1.0f));
                        r.SetPropertyBlock(previewMpb);
                    }
                }
            }

            // Temporarily part motorized Cinema velvet curtains so 9.6m screen + Ambilight shine cleanly in the cinema shot
            VRVideoTestWorldDirector director = UnityEngine.Object.FindObjectOfType<VRVideoTestWorldDirector>();
            if (director != null)
            {
                if (director.cinemaCurtainLeft != null)
                {
                    Vector3 ls = director.cinemaCurtainLeft.localScale;
                    ls.x = director.curtainOpenScaleX;
                    director.cinemaCurtainLeft.localScale = ls;
                    Vector3 lp = director.cinemaCurtainLeft.localPosition;
                    lp.x -= director.curtainSlideOutX;
                    director.cinemaCurtainLeft.localPosition = lp;
                }
                if (director.cinemaCurtainRight != null)
                {
                    Vector3 rs = director.cinemaCurtainRight.localScale;
                    rs.x = director.curtainOpenScaleX;
                    director.cinemaCurtainRight.localScale = rs;
                    Vector3 rp = director.cinemaCurtainRight.localPosition;
                    rp.x += director.curtainSlideOutX;
                    director.cinemaCurtainRight.localPosition = rp;
                }
            }

            const int width = 1920;
            const int height = 1080;

            GameObject tempCamObj = null;
            RenderTexture rt = null;
            Texture2D tex = null;
            RenderTexture prevActive = RenderTexture.active;

            try
            {
                tempCamObj = new GameObject("TempV250CaptureCamera");
                tempCamObj.hideFlags = HideFlags.DontSave;
                Camera cam = tempCamObj.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.035f, 0.048f, 0.075f, 1f);
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 140f;
                cam.allowHDR = false;
                cam.allowMSAA = true;

                rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                rt.antiAliasing = 4;
                rt.Create();

                tex = new Texture2D(width, height, TextureFormat.RGB24, false);

                // 1. Cozy Cabin Lounge overview: fireplace flame shader, timber/stone relief, night-forest windows, bookshelves, Control Deck, Teleporter & Cabin Mirror
                CaptureShotMultiDir(cam, rt, tex, outDirs, "01_cozy_cabin_lounge.png",
                    new Vector3(-6.80f, 2.55f, -11.40f), new Vector3(0.80f, 1.85f, 3.00f), 78f);

                // 2. Close threshold shot standing inside Cozy Cabin looking through Cinema Portal Tunnel (proves 0 z-fighting & 0 clipping)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "02_cinema_portal_threshold.png",
                    new Vector3(-9.55f, 1.68f, -8.50f), new Vector3(-16.80f, 1.05f, -10.10f), 62f);

                // 3. Dedicated Left Private Cinema Theater (Idle Lights ON -> open curtains framing 9.6m screen)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "03_cinema_theater_room.png",
                    new Vector3(-17.35f, 2.85f, -9.20f), new Vector3(-25.80f, 2.65f, 3.50f), 66f);

                // 3b. Dedicated Left Private Cinema Theater with Movie-Mode Auto-Dimming active
                VRVideoCinemaLightingHook previewHook = UnityEngine.Object.FindObjectOfType<VRVideoCinemaLightingHook>();
                if (previewHook != null)
                {
                    if (previewHook.houseLights != null)
                    {
                        for (int i = 0; i < previewHook.houseLights.Length; i++)
                        {
                            if (previewHook.houseLights[i] != null) previewHook.houseLights[i].intensity = previewHook.cinemaVideoIntensity;
                        }
                    }
                    if (previewHook.houseEmissiveRenderers != null)
                    {
                        float emM = previewHook.emissiveVideoMultiplier;
                        for (int i = 0; i < previewHook.houseEmissiveRenderers.Length; i++)
                        {
                            Renderer er = previewHook.houseEmissiveRenderers[i];
                            if (er == null) continue;
                            Material[] erMats = er.sharedMaterials;
                            bool dimmedEmission = false;
                            if (erMats != null)
                            {
                                for (int m = 0; m < erMats.Length; m++)
                                {
                                    Material emat = erMats[m];
                                    if (emat != null && emat.IsKeywordEnabled("_EMISSION") && emat.HasProperty("_EmissionColor"))
                                    {
                                        Color ec = emat.GetColor("_EmissionColor");
                                        if (ec.r > 0.001f || ec.g > 0.001f || ec.b > 0.001f)
                                        {
                                            er.GetPropertyBlock(previewMpb);
                                            previewMpb.SetColor("_EmissionColor", new Color(ec.r * emM, ec.g * emM, ec.b * emM, ec.a));
                                            er.SetPropertyBlock(previewMpb);
                                            dimmedEmission = true;
                                            break;
                                        }
                                    }
                                }
                            }
                            if (!dimmedEmission && er.sharedMaterial != null && er.sharedMaterial.HasProperty("_Color"))
                            {
                                er.GetPropertyBlock(previewMpb);
                                Color c = er.sharedMaterial.GetColor("_Color");
                                previewMpb.SetColor("_Color", new Color(c.r * emM, c.g * emM, c.b * emM, c.a));
                                er.SetPropertyBlock(previewMpb);
                            }
                        }
                    }
                }
                CaptureShotMultiDir(cam, rt, tex, outDirs, "03b_cinema_theater_dark.png",
                    new Vector3(-17.35f, 2.85f, -9.20f), new Vector3(-25.80f, 2.65f, 3.50f), 66f);
                if (previewHook != null && previewHook.houseLights != null)
                {
                    for (int i = 0; i < previewHook.houseLights.Length; i++)
                    {
                        if (previewHook.houseLights[i] != null) previewHook.houseLights[i].intensity = previewHook.idleIntensity;
                    }
                    if (previewHook.houseEmissiveRenderers != null)
                    {
                        for (int i = 0; i < previewHook.houseEmissiveRenderers.Length; i++)
                        {
                            Renderer er = previewHook.houseEmissiveRenderers[i];
                            if (er != null) er.SetPropertyBlock(null);
                        }
                    }
                }

                // 4. Full-Scale Nightclub & Disco Superclub overview (4-corner Truss Cage, Mirrorball, Floor Haze, 10 Moving Heads, Dual Lasers, Wall VU Bars, 8m Dancefloor & DJ Stage)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "04_disco_superclub_overview.png",
                    new Vector3(17.80f, 3.85f, -9.80f), new Vector3(26.60f, 2.65f, 3.80f), 68f);

                // 5. Disco Neon Club Bar Terrace (5 barstools, bottle wall, Bar TV) + VIP Deck + Club Mirror + Interactive Club DMX Console
                CaptureShotMultiDir(cam, rt, tex, outDirs, "05_disco_bar_vip_mirror.png",
                    new Vector3(19.40f, 2.35f, -9.20f), new Vector3(26.20f, 1.55f, 1.20f), 78f);

                // 6. New 4th Rear Wing: Creator Expo & Feature Gallery (Boards 01..08, Comparison Matrix, Creator I/O Labs & 3D Prefab Showroom)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "06_rear_creator_expo_hall.png",
                    new Vector3(0.00f, 3.15f, -15.65f), new Vector3(0.00f, 2.05f, -29.20f), 78f);
            }
            finally
            {
                Shader.SetGlobalFloat("_UdonVRVHasLocalAudio", 0.0f);
                Shader.SetGlobalVector("_UdonVRVBands", Vector4.zero);
                RenderTexture.active = prevActive;
                if (tempCamObj != null)
                {
                    Camera cam = tempCamObj.GetComponent<Camera>();
                    if (cam != null) cam.targetTexture = null;
                    UnityEngine.Object.DestroyImmediate(tempCamObj);
                }
                if (rt != null)
                {
                    rt.Release();
                    UnityEngine.Object.DestroyImmediate(rt);
                }
                if (tex != null)
                {
                    UnityEngine.Object.DestroyImmediate(tex);
                }
            }
        }

        private static void CaptureV260BrandingScreenshotsInternal()
        {
            string rawDirs = Environment.GetEnvironmentVariable("VRVIDEO_V260_OUT_DIRS");
            List<string> outDirs = new List<string>();
            if (!string.IsNullOrWhiteSpace(rawDirs))
            {
                string[] parts = rawDirs.Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries);
                for (int i = 0; i < parts.Length; i++)
                {
                    string trimmed = parts[i].Trim();
                    if (!string.IsNullOrEmpty(trimmed))
                    {
                        string full = Path.GetFullPath(trimmed);
                        Directory.CreateDirectory(full);
                        outDirs.Add(full);
                    }
                }
            }
            if (outDirs.Count == 0)
            {
                string fallbackDir = Path.GetFullPath("Logs/V260Screens");
                Directory.CreateDirectory(fallbackDir);
                outDirs.Add(fallbackDir);
            }

            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);

            Canvas.ForceUpdateCanvases();
            TextMeshProUGUI[] allTmp = UnityEngine.Object.FindObjectsOfType<TextMeshProUGUI>(true);
            for (int i = 0; i < allTmp.Length; i++)
            {
                if (allTmp[i] != null) allTmp[i].ForceMeshUpdate(true, true);
            }
            Canvas.ForceUpdateCanvases();

            VRVideoVenueThemeDriver themeDriver = UnityEngine.Object.FindObjectOfType<VRVideoVenueThemeDriver>();
            VRVideoClubLightshowDriver clubDriver = UnityEngine.Object.FindObjectOfType<VRVideoClubLightshowDriver>();
            VRVideoScreenManager screenMgr = UnityEngine.Object.FindObjectOfType<VRVideoScreenManager>();
            VRVideoAmbilightDriver ambilightDriver = UnityEngine.Object.FindObjectOfType<VRVideoAmbilightDriver>();
            MaterialPropertyBlock previewMpb = new MaterialPropertyBlock();

            Texture2D heroThumb16x9 = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturesDir + "/VRVideo_WorldThumbnail_16x9.png");
            if (screenMgr != null)
            {
                ApplyScreenPreviewBlock(screenMgr.screenRenderers, previewMpb, heroThumb16x9, false, 0f, 1.0f);
                ApplyScreenPreviewBlock(screenMgr.secondaryScreens, previewMpb, heroThumb16x9, true, 3f, 0.65f);
                ApplyScreenPreviewBlock(screenMgr.visualizerOnlyRenderers, previewMpb, null, true, 0f, 1.0f);
            }

            const int width = 1920;
            const int height = 1080;

            GameObject tempCamObj = null;
            RenderTexture rt = null;
            Texture2D tex = null;
            Texture2D liveAtlasTex = null;
            RenderTexture prevActive = RenderTexture.active;

            try
            {
                tempCamObj = new GameObject("TempV260CaptureCamera");
                tempCamObj.hideFlags = HideFlags.DontSave;
                Camera cam = tempCamObj.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.035f, 0.048f, 0.075f, 1f);
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 140f;
                cam.allowHDR = false;
                cam.allowMSAA = true;

                rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                rt.antiAliasing = 4;
                rt.Create();
                tex = new Texture2D(width, height, TextureFormat.RGB24, false);

                // Shot 01: Default Showcase State in Cozy Cabin (VRVideo_VenueTheme_Controller + VRVideo_EventBrand_WallSign + Teleporter)
                Color defaultColA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
                Color defaultColB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
                ApplyVenueThemePreviewState(
                    themeDriver,
                    previewMpb,
                    null,
                    VRVideoRules.BRANDING_LAYOUT_SINGLE,
                    defaultColA,
                    defaultColB,
                    "VR-Video v3.0.6 Live Showcase",
                    "Scan Web Remote QR to upload Logo, Poster, Banner, Colors & Venue Mode live in 60s!",
                    "Venue: Default | Single");

                CaptureShotMultiDir(cam, rt, tex, outDirs, "01_cabin_brand_console_wallsign.png",
                    new Vector3(4.35f, 1.55f, -11.55f), new Vector3(4.55f, 1.55f, -7.35f), 66f);

                // Build crisp procedural 512x512 4-quadrant Branding Atlas texture (Logo TL, Poster TR, 2:1 Banner Bottom)
                liveAtlasTex = BuildProceduralDemoBrandingAtlas(512);

                // Shot 02: Simulated Live Atlas + Club Neon Venue Theme on Club Stage Banner & Lightshow
                float[] demoSpectrum = new float[32];
                for (int b = 0; b < 32; b++)
                {
                    float norm = b / 31.0f;
                    demoSpectrum[b] = Mathf.Clamp01(0.92f - norm * 0.45f + 0.24f * Mathf.Sin(b * 0.65f + 0.5f));
                }
                Shader.SetGlobalFloat("_UdonVRVHasLocalAudio", 1.0f);
                Shader.SetGlobalVector("_UdonVRVBands", new Vector4(0.80f, 0.56f, 0.52f, 0.62f));
                Shader.SetGlobalFloatArray("_UdonVRVSpectrum", demoSpectrum);

                ApplyVenueThemePreviewState(
                    themeDriver,
                    previewMpb,
                    liveAtlasTex,
                    VRVideoRules.BRANDING_LAYOUT_ATLAS_2048,
                    new Color(0.0f, 0.92f, 1.0f, 1.0f),
                    new Color(1.0f, 0.14f, 0.72f, 1.0f),
                    "NEON PULSE CLUB NIGHT",
                    "Live DJ Push-HLS + 2048x2048 Stage Branding + DMX Lightshow",
                    "Venue: Club | Atlas 2048 [Local Demo]");

                if (clubDriver != null)
                {
                    ApplyClubPreviewToDriver(clubDriver, previewMpb, new Color(0.0f, 0.92f, 1.0f, 1.0f), new Color(1.0f, 0.14f, 0.72f, 1.0f));
                }
                if (ambilightDriver != null && ambilightDriver.ambilightRenderers != null)
                {
                    for (int i = 0; i < ambilightDriver.ambilightRenderers.Length; i++)
                    {
                        Renderer ar = ambilightDriver.ambilightRenderers[i];
                        if (ar == null) continue;
                        ar.GetPropertyBlock(previewMpb);
                        previewMpb.SetFloat("_VRV_IsPlaying", 1.0f);
                        previewMpb.SetFloat("_VisualizerMix", 0.95f);
                        previewMpb.SetFloat("_AmbilightIntensity", 1.15f);
                        previewMpb.SetColor("_AccentColor", new Color(0.0f, 0.92f, 1.0f, 1.0f));
                        previewMpb.SetColor("_SecondaryColor", new Color(1.0f, 0.14f, 0.72f, 1.0f));
                        ar.SetPropertyBlock(previewMpb);
                    }
                }

                CaptureShotMultiDir(cam, rt, tex, outDirs, "02_club_stage_banner_theme.png",
                    new Vector3(21.20f, 2.85f, 5.95f), new Vector3(25.95f, 4.40f, 9.20f), 68f);

                // Shot 03: Simulated Live Expo Venue Theme (Emerald + Amber Gold) across Creator Expo Showroom & Medallion
                ApplyVenueThemePreviewState(
                    themeDriver,
                    previewMpb,
                    liveAtlasTex,
                    VRVideoRules.BRANDING_LAYOUT_ATLAS_2048,
                    new Color(0.08f, 0.86f, 0.58f, 1.0f),
                    new Color(0.98f, 0.70f, 0.16f, 1.0f),
                    "CREATOR EXPO 2026 | LIVE THEME",
                    "48 Prefabs + 9 Quest Shaders + 2048x2048 Branding Engine v2 Live!",
                    "Venue: Expo | Atlas 2048 [Local Demo]");

                CaptureShotMultiDir(cam, rt, tex, outDirs, "03_expo_brand_showroom_updated.png",
                    new Vector3(0.00f, 1.85f, -18.50f), new Vector3(-0.35f, 2.35f, -28.60f), 74f);

                // Shot 04: Branding Engine v2 & 48-Prefab Showcase Pavilion (South Extension)
                ApplyVenueThemePreviewState(
                    themeDriver,
                    previewMpb,
                    liveAtlasTex,
                    VRVideoRules.BRANDING_LAYOUT_ATLAS_2048,
                    new Color(0.0f, 0.90f, 1.0f, 1.0f),
                    new Color(1.0f, 0.14f, 0.68f, 1.0f),
                    "BRANDING ENGINE v2 | 48 PREFABS",
                    "Smart Atlas 2.0 | Brand-Kits | Holo3D | Photo Wall | Brand-Drop | Stinger",
                    "Venue: Club | Branding Engine v2");

                CaptureShotMultiDir(cam, rt, tex, outDirs, "04_branding_v2_pavilion.png",
                    new Vector3(0.00f, 2.75f, -36.55f), new Vector3(0.00f, 1.85f, -47.20f), 78f);

                // Shot 05: Close-up West Bay Sculpted Blender Prefabs (PhotoWall Truss, SelfieFrame, VIP Lounge Sofa, CocktailTable, VelvetRope, Karaoke)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "05_pavilion_west_sculpted_closeup.png",
                    new Vector3(-2.60f, 1.85f, -38.40f), new Vector3(-8.20f, 1.25f, -45.60f), 64f);

                // Shot 06: Close-up East & Stage Sculpted Blender Prefabs (Branded DJ Booth, TalkPanel, Bar Counter, Expo Booth, Mirror, Totem, NowPlaying)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "06_pavilion_east_sculpted_closeup.png",
                    new Vector3(0.40f, 1.95f, -38.10f), new Vector3(7.60f, 1.35f, -45.20f), 68f);

                // Shot 07 & 08: WelcomeArch front eye-level & 3/4 side view (verifies -12 deg downward tilt + 2:1 Banner scaling)
                CaptureShotMultiDir(cam, rt, tex, outDirs, "07_welcome_arch_front.png",
                    new Vector3(0.00f, 1.75f, -30.20f), new Vector3(0.00f, 3.15f, -35.95f), 58f);
                CaptureShotMultiDir(cam, rt, tex, outDirs, "08_welcome_arch_side34.png",
                    new Vector3(1.65f, 2.25f, -32.20f), new Vector3(-0.35f, 3.55f, -35.95f), 54f);
            }
            finally
            {
                Shader.SetGlobalFloat("_UdonVRVHasLocalAudio", 0.0f);
                Shader.SetGlobalVector("_UdonVRVBands", Vector4.zero);
                RenderTexture.active = prevActive;
                if (tempCamObj != null)
                {
                    Camera cam = tempCamObj.GetComponent<Camera>();
                    if (cam != null) cam.targetTexture = null;
                    UnityEngine.Object.DestroyImmediate(tempCamObj);
                }
                if (rt != null)
                {
                    rt.Release();
                    UnityEngine.Object.DestroyImmediate(rt);
                }
                if (tex != null) UnityEngine.Object.DestroyImmediate(tex);
                if (liveAtlasTex != null) UnityEngine.Object.DestroyImmediate(liveAtlasTex);
            }
        }

        private static Texture2D BuildProceduralDemoBrandingAtlas(int size)
        {
            Texture2D atlas = new Texture2D(size, size, TextureFormat.RGBA32, false);
            atlas.wrapMode = TextureWrapMode.Clamp;
            atlas.filterMode = FilterMode.Bilinear;
            Color32[] px = new Color32[size * size];
            int half = size / 2;

            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    int idx = y * size + x;
                    if (y >= half)
                    {
                        if (x < half)
                        {
                            // Top-Left Quadrant: LOGO (0..0.5, 0.5..1.0) - Radial Crest & Gold/Cyan Emblem Ring
                            float u = (x / (float)half) * 2f - 1f;
                            float v = ((y - half) / (float)half) * 2f - 1f;
                            float r = Mathf.Sqrt(u * u + v * v);
                            float ang = Mathf.Atan2(v, u);
                            float bg = 0.06f + 0.08f * Mathf.Clamp01(1f - r);
                            Color col = new Color(bg * 0.6f, bg * 0.9f, bg * 1.6f, 1f);
                            float ringA = Mathf.Exp(-Mathf.Pow((r - 0.72f) * 18f, 2f));
                            float ringB = Mathf.Exp(-Mathf.Pow((r - 0.48f) * 16f, 2f));
                            float diamond = Mathf.Exp(-Mathf.Pow((Mathf.Abs(u) + Mathf.Abs(v) - 0.34f) * 20f, 2f));
                            float rays = (r > 0.48f && r < 0.72f) ? Mathf.Pow(Mathf.Abs(Mathf.Sin(ang * 6f)), 6f) * 0.55f : 0f;
                            col += new Color(0.05f, 0.85f, 1.0f, 0f) * (ringA + rays);
                            col += new Color(1.0f, 0.76f, 0.22f, 0f) * (ringB + diamond);
                            px[idx] = col;
                        }
                        else
                        {
                            // Top-Right Quadrant: POSTER (0.5..1.0, 0.5..1.0) - Vibrant Event Poster Horizon & Synth Grid
                            float u = (x - half) / (float)half;
                            float v = (y - half) / (float)half;
                            Color sky = Color.Lerp(new Color(0.18f, 0.04f, 0.28f, 1f), new Color(0.03f, 0.14f, 0.32f, 1f), v);
                            float du = u - 0.5f;
                            float dv = v - 0.58f;
                            float sun = Mathf.Exp(-Mathf.Pow(Mathf.Sqrt(du * du + dv * dv) / 0.26f, 6f));
                            Color sunCol = Color.Lerp(new Color(1.0f, 0.18f, 0.62f, 1f), new Color(1.0f, 0.82f, 0.22f, 1f), Mathf.Clamp01((v - 0.36f) / 0.42f));
                            float stripe = (v < 0.58f && Mathf.Sin(v * 90f) > 0.35f) ? 0.3f : 1.0f;
                            Color col = sky + sunCol * (sun * stripe * 0.92f);
                            if (v < 0.36f)
                            {
                                float gz = (0.36f - v) + 0.05f;
                                float gx = Mathf.Abs(Mathf.Sin(((u - 0.5f) / gz) * 6f));
                                float gy = Mathf.Abs(Mathf.Sin((1f / gz) * 4f));
                                float grid = Mathf.Clamp01(Mathf.Pow(gx, 12f) + Mathf.Pow(gy, 12f));
                                col = new Color(0.04f, 0.05f, 0.14f, 1f) + new Color(0.08f, 0.88f, 1.0f, 0f) * (grid * 0.75f);
                            }
                            px[idx] = col;
                        }
                    }
                    else
                    {
                        // Bottom Half: 2:1 BANNER (0..1, 0..0.5) - Wide Equalizer Stage Wave + Center Crest
                        float u = x / (float)size;
                        float v = y / (float)half;
                        Color baseCol = Color.Lerp(new Color(0.03f, 0.06f, 0.16f, 1f), new Color(0.12f, 0.04f, 0.22f, 1f), u);
                        float wave = 0.5f + 0.26f * Mathf.Sin(u * Mathf.PI * 6f) * Mathf.Sin(u * Mathf.PI);
                        float distWave = Mathf.Exp(-Mathf.Pow((v - wave) * 14f, 2f));
                        float bars = Mathf.Pow(Mathf.Abs(Mathf.Sin(u * Mathf.PI * 24f)), 8f) * Mathf.Clamp01(1f - Mathf.Abs(v - 0.5f) * 2.4f);
                        float centerGlow = Mathf.Exp(-(Mathf.Pow((u - 0.5f) * 4.5f, 2f) + Mathf.Pow((v - 0.5f) * 4.5f, 2f)));
                        Color accent = Color.Lerp(new Color(0.0f, 0.92f, 1.0f, 1f), new Color(1.0f, 0.24f, 0.74f, 1f), u);
                        Color col = baseCol + accent * (distWave * 0.85f + bars * 0.45f) + new Color(1.0f, 0.80f, 0.28f, 0f) * (centerGlow * 0.65f);
                        px[idx] = col;
                    }
                }
            }

            atlas.SetPixels32(px);
            atlas.Apply(false, false);
            return atlas;
        }

        private static void ApplyVenueThemePreviewState(
            VRVideoVenueThemeDriver driver,
            MaterialPropertyBlock mpb,
            Texture2D liveAtlasTex,
            int layout,
            Color colA,
            Color colB,
            string title,
            string ticker,
            string summary)
        {
            if (driver == null || mpb == null) return;
            ApplyBrandingSlotPreview(driver.logoRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, driver.defaultLogoTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.posterRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_POSTER, driver.defaultPosterTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.bannerRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_BANNER, driver.defaultBannerTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.cutoutLogoRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, driver.defaultLogoTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.holoLogoRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, driver.defaultLogoTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.photoWallRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, driver.defaultLogoTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.goboRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, driver.defaultLogoTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.ledTickerRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_BANNER, driver.defaultBannerTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.clothFlagRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_BANNER, driver.defaultBannerTexture, colA, colB);
            ApplyBrandingSlotPreview(driver.merchLogoRenderers, mpb, liveAtlasTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, driver.defaultLogoTexture, colA, colB);
            ApplyNeonPreview(driver.neonColorARenderers, mpb, colA);
            ApplyNeonPreview(driver.neonColorBRenderers, mpb, colB);
            ApplyNeonPreview(driver.merchAccentRenderers, mpb, colA);
            if (driver.worldSkinRenderers != null)
            {
                Color surfCol = new Color(0.08f, 0.10f, 0.16f, 1.0f);
                for (int i = 0; i < driver.worldSkinRenderers.Length; i++)
                {
                    Renderer wr = driver.worldSkinRenderers[i];
                    if (wr == null) continue;
                    wr.GetPropertyBlock(mpb);
                    mpb.SetColor("_VRV_SurfaceColor", surfCol);
                    mpb.SetColor("_VRV_ColorA", colA);
                    mpb.SetColor("_VRV_ColorB", colB);
                    wr.SetPropertyBlock(mpb);
                }
            }

            if (driver.eventTitleTexts != null)
            {
                for (int i = 0; i < driver.eventTitleTexts.Length; i++)
                {
                    if (driver.eventTitleTexts[i] != null) driver.eventTitleTexts[i].text = title;
                }
            }
            if (driver.eventTickerTexts != null)
            {
                for (int i = 0; i < driver.eventTickerTexts.Length; i++)
                {
                    if (driver.eventTickerTexts[i] != null) driver.eventTickerTexts[i].text = ticker;
                }
            }
            if (driver.statusSummaryText != null)
            {
                driver.statusSummaryText.text = summary;
            }
            Canvas.ForceUpdateCanvases();
        }

        private static void ApplyBrandingSlotPreview(
            Renderer[] renderers,
            MaterialPropertyBlock mpb,
            Texture2D liveAtlasTex,
            int layout,
            int slot,
            Texture fallbackTex,
            Color colA,
            Color colB)
        {
            if (renderers == null || mpb == null) return;
            float sx, sy, ox, oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, slot, out sx, out sy, out ox, out oy);
            Vector4 st = new Vector4(sx, sy, ox, oy);
            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;
                r.GetPropertyBlock(mpb);
                if (liveAtlasTex != null)
                {
                    mpb.SetTexture("_VRV_AtlasTex", liveAtlasTex);
                    mpb.SetFloat("_VRV_HasAtlasTex", 1.0f);
                }
                else
                {
                    mpb.SetFloat("_VRV_HasAtlasTex", 0.0f);
                }
                if (fallbackTex != null) mpb.SetTexture("_MainTex", fallbackTex);
                mpb.SetVector("_VRV_AtlasST", st);
                float slotAspect = (layout == VRVideoRules.BRANDING_LAYOUT_ATLAS_2048 && slot == VRVideoRules.BRANDING_SLOT_BANNER) ? 2.0f : 1.0f;
                float surfW = r.transform.TransformVector(Vector3.right).magnitude;
                float surfH = r.transform.TransformVector(Vector3.up).magnitude;
                if (surfH < 0.001f) surfH = r.transform.TransformVector(Vector3.forward).magnitude;
                mpb.SetFloat("_VRV_SurfaceAspect", surfW / Mathf.Max(0.001f, surfH));
                mpb.SetFloat("_VRV_SlotAspect", slotAspect);
                mpb.SetColor("_VRV_ColorA", colA);
                mpb.SetColor("_VRV_ColorB", colB);
                r.SetPropertyBlock(mpb);
            }
        }

        private static void ApplyNeonPreview(Renderer[] renderers, MaterialPropertyBlock mpb, Color col)
        {
            if (renderers == null || mpb == null) return;
            Color emission = new Color(col.r * 1.4f, col.g * 1.4f, col.b * 1.4f, 1.0f);
            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;
                r.GetPropertyBlock(mpb);
                mpb.SetColor("_Color", col);
                mpb.SetColor("_EmissionColor", emission);
                r.SetPropertyBlock(mpb);
            }
        }

        private static void ApplyClubPreviewToDriver(VRVideoClubLightshowDriver clubDriver, MaterialPropertyBlock previewMpb, Color colA, Color colB)
        {
            if (clubDriver == null) return;
            if (clubDriver.beamRenderers != null)
            {
                for (int i = 0; i < clubDriver.beamRenderers.Length; i++)
                {
                    Renderer r = clubDriver.beamRenderers[i];
                    if (r == null) continue;
                    r.GetPropertyBlock(previewMpb);
                    previewMpb.SetFloat("_VRV_ClubIntensity", 0.72f);
                    previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                    previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                    previewMpb.SetFloat("_VRV_PhaseOffset", (i % 2 == 0) ? 2.25f : 0.0f);
                    previewMpb.SetColor("_VRV_ColorA", colA);
                    previewMpb.SetColor("_VRV_ColorB", colB);
                    previewMpb.SetFloat("_VRV_Speed", 1.0f);
                    r.SetPropertyBlock(previewMpb);
                }
            }
            if (clubDriver.laserRenderers != null)
            {
                for (int i = 0; i < clubDriver.laserRenderers.Length; i++)
                {
                    Renderer r = clubDriver.laserRenderers[i];
                    if (r == null) continue;
                    r.GetPropertyBlock(previewMpb);
                    previewMpb.SetFloat("_VRV_ClubIntensity", 0.82f);
                    previewMpb.SetFloat("_VRV_ClubMode", 0.0f);
                    previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                    previewMpb.SetFloat("_VRV_PhaseOffset", 1.21f + i * 0.45f);
                    previewMpb.SetColor("_VRV_ColorA", colA);
                    previewMpb.SetColor("_VRV_ColorB", colB);
                    previewMpb.SetFloat("_VRV_Speed", 1.0f);
                    r.SetPropertyBlock(previewMpb);
                }
            }
            if (clubDriver.ledBarRenderers != null)
            {
                for (int i = 0; i < clubDriver.ledBarRenderers.Length; i++)
                {
                    Renderer r = clubDriver.ledBarRenderers[i];
                    if (r == null) continue;
                    r.GetPropertyBlock(previewMpb);
                    previewMpb.SetFloat("_VRV_ClubIntensity", 1.15f);
                    previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                    previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                    previewMpb.SetFloat("_VRV_PhaseOffset", i * 0.85f);
                    previewMpb.SetColor("_VRV_ColorA", colA);
                    previewMpb.SetColor("_VRV_ColorB", colB);
                    previewMpb.SetFloat("_VRV_Speed", 1.0f);
                    r.SetPropertyBlock(previewMpb);
                }
            }
            if (clubDriver.dancefloorRenderers != null)
            {
                for (int i = 0; i < clubDriver.dancefloorRenderers.Length; i++)
                {
                    Renderer r = clubDriver.dancefloorRenderers[i];
                    if (r == null) continue;
                    r.GetPropertyBlock(previewMpb);
                    previewMpb.SetFloat("_VRV_ClubIntensity", 1.18f);
                    previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                    previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                    previewMpb.SetFloat("_VRV_PhaseOffset", 0.35f + i * 0.45f);
                    previewMpb.SetColor("_VRV_ColorA", colA);
                    previewMpb.SetColor("_VRV_ColorB", colB);
                    previewMpb.SetFloat("_VRV_Speed", 1.0f);
                    r.SetPropertyBlock(previewMpb);
                }
            }
            if (clubDriver.fixtureLensRenderers != null)
            {
                for (int i = 0; i < clubDriver.fixtureLensRenderers.Length; i++)
                {
                    Renderer r = clubDriver.fixtureLensRenderers[i];
                    if (r == null) continue;
                    Color tint = (i % 2 == 1) ? colB : colA;
                    r.GetPropertyBlock(previewMpb);
                    previewMpb.SetColor("_EmissionColor", new Color(tint.r * 1.6f, tint.g * 1.6f, tint.b * 1.6f, 1.0f));
                    r.SetPropertyBlock(previewMpb);
                }
            }
        }

        private static void ApplyScreenPreviewBlock(
            Renderer[] renderers,
            MaterialPropertyBlock mpb,
            Texture2D idleTex,
            bool forceVisualizer,
            float visMode,
            float visMix)
        {
            if (renderers == null || mpb == null) return;
            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;
                Vector3 lossy = r.transform.lossyScale;
                float aspect = Mathf.Abs(lossy.x) / Mathf.Max(0.001f, Mathf.Abs(lossy.y));
                r.GetPropertyBlock(mpb);
                if (idleTex != null)
                {
                    mpb.SetTexture("_MainTex", idleTex);
                    mpb.SetFloat("_HasIdleTex", 1.0f);
                }
                mpb.SetFloat("_ScreenAspect", aspect);
                mpb.SetFloat("_AspectMode", 0.0f);
                mpb.SetFloat("_VisualizerMode", visMode);
                mpb.SetFloat("_VisualizerMix", forceVisualizer ? visMix : 0.0f);
                mpb.SetFloat("_VRV_IsPlaying", forceVisualizer ? 1.0f : 0.0f);
                mpb.SetFloat("_Brightness", 1.0f);
                mpb.SetFloat("_Gamma", 1.0f);
                r.SetPropertyBlock(mpb);
            }
        }

        private static void CaptureShotMultiDir(
            Camera cam,
            RenderTexture rt,
            Texture2D tex,
            List<string> outDirs,
            string fileName,
            Vector3 position,
            Vector3 lookAtTarget,
            float fieldOfView)
        {
            cam.transform.position = position;
            cam.transform.LookAt(lookAtTarget, Vector3.up);
            cam.fieldOfView = fieldOfView;
            cam.targetTexture = rt;
            cam.Render();

            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0, false);
            tex.Apply(false, false);

            byte[] png = tex.EncodeToPNG();
            for (int i = 0; i < outDirs.Count; i++)
            {
                string fullPath = Path.Combine(outDirs[i], fileName);
                File.WriteAllBytes(fullPath, png);
                Debug.Log("[VRVideoTestWorld] Captured v2.5.0 1920x1080 screenshot: " + fullPath + " (" + png.Length + " bytes)");
            }
        }

        private static void CaptureShot(
            Camera cam,
            RenderTexture rt,
            Texture2D tex,
            string outputPath,
            Vector3 position,
            Vector3 lookAtTarget,
            float fieldOfView)
        {
            cam.transform.position = position;
            cam.transform.LookAt(lookAtTarget, Vector3.up);
            cam.fieldOfView = fieldOfView;
            cam.targetTexture = rt;
            cam.Render();

            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0, false);
            tex.Apply(false, false);

            byte[] png = tex.EncodeToPNG();
            File.WriteAllBytes(outputPath, png);
            Debug.Log("[VRVideoTestWorld] Captured preview screenshot: " + outputPath + " (" + png.Length + " bytes)");
        }

        private static void BuildTestWorldInternal()
        {
            string targetScenePath = ResolveTargetScenePath();
            string preservedWorldId = CapturePipelineWorldId(targetScenePath);

            EnsureFolders();
            EnsureTmpEssentialResources();
            EnsureTestWorldModelImportSettings();
            EnsureVRVideoProgramAssetsAndCompile();

            // Ensure all 22 self-contained 3D VPM Creator Prefabs exist (regenerate when new v3.0.6 moderation prefabs are absent)
            if (AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Moderation_Core.prefab") == null)
            {
                EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                VRVideoSetupWindow.GenerateCreatorPrefabs();
            }

            // Generate procedural 512x512 PBR textures, studio reflection cubemap & upgrade/save all material assets
            MaterialPalette mat = BuildTexturesAndMaterials();

            // Start fresh scene for target VRVideoTestWorld scene
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // ---- Lighting & Atmospheric Depth (Exact Budget: 1 Directional + 6 Point Lights) ----
            RenderSettings.skybox = null;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.16f, 0.17f, 0.21f);
            RenderSettings.ambientEquatorColor = new Color(0.11f, 0.11f, 0.14f);
            RenderSettings.ambientGroundColor = new Color(0.06f, 0.06f, 0.08f);
            if (mat.StudioReflection != null)
            {
                RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
                RenderSettings.customReflectionTexture = mat.StudioReflection;
                RenderSettings.reflectionIntensity = 0.56f;
            }
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogColor = new Color(0.055f, 0.060f, 0.085f);
            RenderSettings.fogDensity = 0.0042f;

            GameObject lightingRoot = new GameObject("Lighting");
            CreateDirectionalLight(lightingRoot.transform, "KeyLight", new Vector3(42f, -28f, 0f), new Color(1.0f, 0.95f, 0.88f), 0.42f);
            CreatePointLight(lightingRoot.transform, "CabinWarmLoungeLight", new Vector3(0f, 5.4f, -2.5f), new Color(1.0f, 0.86f, 0.68f), 1.85f, 23f);
            CreatePointLight(lightingRoot.transform, "CabinHearthFireLight", new Vector3(-10.8f, 1.15f, 9.95f), new Color(1.0f, 0.52f, 0.18f), 1.65f, 11f);
            CreatePointLight(lightingRoot.transform, "CabinGalleryWashLight", new Vector3(0f, 5.2f, -9.8f), new Color(1.0f, 0.90f, 0.78f), 1.70f, 21f);
            CreatePointLight(lightingRoot.transform, "CinemaHouseLight", new Vector3(-23.95f, 5.75f, 1.5f), new Color(1.0f, 0.84f, 0.62f), 3.20f, 28f);
            CreatePointLight(lightingRoot.transform, "DiscoCyanAccentLight", new Vector3(23.5f, 5.6f, 4.2f), new Color(0.18f, 0.86f, 1.0f), 1.95f, 24f);
            CreatePointLight(lightingRoot.transform, "DiscoMagentaAccentLight", new Vector3(30.2f, 5.4f, -2.5f), new Color(1.0f, 0.24f, 0.74f), 1.85f, 24f);

            Light hearthFireLight = lightingRoot.transform.Find("CabinHearthFireLight").GetComponent<Light>();
            Light cinemaHouseLight = lightingRoot.transform.Find("CinemaHouseLight").GetComponent<Light>();
            cinemaHouseLight.renderMode = LightRenderMode.ForcePixel;
            ConfigureZoneLightBakeModes(lightingRoot.transform, hearthFireLight, cinemaHouseLight);

            // Baked-only fill lights (zero runtime shader passes, enrich lightmap GI in Expo, Cabin & Cinema)
            CreateBakedFillLight(lightingRoot.transform, "ExpoGalleryFillNorth", new Vector3(0f, 5.6f, -20.5f), new Color(0.95f, 0.97f, 1.0f), 2.00f, 22f);
            CreateBakedFillLight(lightingRoot.transform, "ExpoGalleryFillSouth", new Vector3(0f, 5.6f, -28.0f), new Color(0.95f, 0.97f, 1.0f), 2.00f, 22f);
            CreateBakedFillLight(lightingRoot.transform, "CabinStageWarmBounce", new Vector3(0f, 4.8f, 7.2f), new Color(1.0f, 0.88f, 0.70f), 1.25f, 17f);
            CreateBakedFillLight(lightingRoot.transform, "CinemaFoyerFill", new Vector3(-18.0f, 3.3f, -10.8f), new Color(1.0f, 0.86f, 0.64f), 0.25f, 6.5f);

            // 4 Baked Zone ReflectionProbes + Pavilion Probe (box-projected PBR highlights per room)
            CreateZoneReflectionProbe(lightingRoot.transform, "CabinReflectionProbe", new Vector3(0f, 3.0f, 0.55f), new Vector3(25.5f, 7.6f, 26.5f), 0.90f);
            CreateZoneReflectionProbe(lightingRoot.transform, "CinemaReflectionProbe", new Vector3(-23.95f, 3.2f, 0f), new Vector3(17.5f, 8.0f, 25.0f), 0.28f);
            CreateZoneReflectionProbe(lightingRoot.transform, "DiscoReflectionProbe", new Vector3(25.95f, 3.2f, 0f), new Vector3(21.5f, 8.0f, 25.0f), 0.95f);
            CreateZoneReflectionProbe(lightingRoot.transform, "ExpoReflectionProbe", new Vector3(0f, 3.2f, -23.95f), new Vector3(25.5f, 7.6f, 17.5f), 0.90f);
            CreateZoneReflectionProbe(lightingRoot.transform, "PavilionReflectionProbe", new Vector3(0f, 3.2f, -42.90f), new Vector3(25.5f, 7.6f, 16.0f), 0.92f);
            CreateBakedFillLight(lightingRoot.transform, "PavilionFillWest", new Vector3(-6.5f, 5.2f, -43.0f), new Color(0.84f, 0.94f, 1.0f), 0.72f, 16.0f);
            CreateBakedFillLight(lightingRoot.transform, "PavilionFillEast", new Vector3(6.5f, 5.2f, -43.0f), new Color(1.0f, 0.88f, 0.96f), 0.72f, 16.0f);

            // ---- Center Cozy Alpine Cabin Lounge Shell (25.0m W x 26.1m D x 7.2m H) ----
            GameObject env = new GameObject("Environment");
            BuildArchitecturalHallShell(env.transform, mat);
            BuildCeilingArchitecture(env.transform, mat);
            BuildWallAlcovesAndPilasters(env.transform, mat);
            BuildPortalArchways(env.transform, mat);
            List<AudioSource> cabinSpeakerSources = new List<AudioSource>();
            List<AudioSource> cinemaSpeakerSources = new List<AudioSource>();
            List<AudioSource> discoSpeakerSources = new List<AudioSource>();
            List<AudioSource> expoSpeakerSources = new List<AudioSource>();
            BuildGrandCinemaStage(env.transform, mat, cabinSpeakerSources);
            BuildExecutiveControlPlaza(env.transform, mat);
            BuildTieredCinemaLounge(env.transform, mat);
            BuildSideMultiScreenLoungeNook(env.transform, mat);

            // ---- South Rear Wing: Creator Expo & Feature Gallery Shell ----
            GameObject expoRoot = BuildSouthCreatorExpoShell(env.transform, mat, expoSpeakerSources);

            // ---- Curated English Feature Overview Exhibition (Cabin Welcome/Stage + Expo Boards 01..08) & Brand Medallions ----
            BuildShowcaseExhibitionBoards(env.transform, expoRoot.transform, mat);
            List<Renderer> medallionLogoRenderers;
            List<Renderer> medallionColorARenderers;
            List<Renderer> medallionColorBRenderers;
            BuildBrandLogoMedallions(env.transform, expoRoot.transform, mat, out medallionLogoRenderers, out medallionColorARenderers, out medallionColorBRenderers);

            // ---- VRCWorld / VRCSceneDescriptor + SpawnPoint ----
            GameObject spawnObj = new GameObject("SpawnPoint");
            spawnObj.transform.position = new Vector3(0f, 0.1f, -10.4f);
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
            RestorePipelineWorldId(vrcWorldObj, preservedWorldId);

            VRCSceneDescriptor descriptor = vrcWorldObj.GetComponent<VRCSceneDescriptor>();
            if (descriptor != null)
            {
                descriptor.spawns = new Transform[] { spawnObj.transform };
                descriptor.RespawnHeightY = -20f;
            }

            // ---- AudioLink Instance (Anchored at Disco Club Sound-System Stack) ----
            GameObject audioLinkPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(AudioLinkPrefabPath);
            UdonSharpBehaviour audioLinkBehaviour = null;
            if (audioLinkPrefab != null)
            {
                GameObject alInstance = (GameObject)PrefabUtility.InstantiatePrefab(audioLinkPrefab);
                alInstance.name = "AudioLink";
                alInstance.transform.position = new Vector3(18.95f, 1.8f, 10.15f);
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

            // ---- Spawn Master VR-Video Player Rig via Official Editor Setup API ----
            GameObject rig = VRVideoSetupWindow.CreateRigInActiveScene(VRVideoSetupWindow.SKIN_MODERN_GLASS);
            rig.name = "VRVideoPlayerRig";
            rig.transform.position = Vector3.zero;

            VRVideoPlayerCore core = rig.GetComponent<VRVideoPlayerCore>();
            VRVideoRemoteClient remote = rig.GetComponent<VRVideoRemoteClient>();
            VRVideoV2BurstRelay v2BurstRelay = VRVideoSetupWindow.EnsureV2BurstRelayOnRig(rig);
            VRVideoScreenManager screenMgr = rig.GetComponent<VRVideoScreenManager>();
            VRVideoAudioLinkBridge audioBridge = rig.GetComponent<VRVideoAudioLinkBridge>();
            VRVideoAmbilightDriver ambilightDriver = rig.GetComponent<VRVideoAmbilightDriver>();
            VRVideoSubtitleController subtitleCtrl = rig.GetComponent<VRVideoSubtitleController>();
            VRVideoUIController uiCtrl = rig.GetComponentInChildren<VRVideoUIController>(true);

            // Bake default community relay (https://vrvideo.bls-isp.net) + 2,048 Server-List slots + thumbs/subs + 512 Rooms + API v2 pools + 512 Shared Slots
            if (remote != null)
            {
                VRVideoSetupWindow.BakeNs8Slots(remote, VRVideoSetupWindow.DefaultCommunityRelayUrl, VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            }
            if (v2BurstRelay != null && (v2BurstRelay.roomV2BurstJsonUrls == null || v2BurstRelay.roomV2BurstJsonUrls.Length == 0))
            {
                VRVideoSetupWindow.BakeV2BurstRelaySlots(v2BurstRelay, VRVideoSetupWindow.DefaultCommunityRelayUrl);
            }

            // Remove default compact AmbilightRim & skin-0 3D props and replace with full-stage proscenium + sculpted Podium & Speaker Towers
            string[] skinPropsToStrip = new string[]
            {
                "AmbilightRim",
                "VRV_ModernGlass_Frame",
                "VRV_ModernGlass_Soundbar",
                "VRV_ModernGlass_Pedestal"
            };
            for (int i = 0; i < skinPropsToStrip.Length; i++)
            {
                Transform propTf = rig.transform.Find(skinPropsToStrip[i]);
                if (propTf != null)
                {
                    UnityEngine.Object.DestroyImmediate(propTf.gameObject);
                }
            }

            // Reposition Main Cabin Screen (7.2m x 4.05m 16:9) inside the chamfered stage proscenium
            Transform mainScreenTf = rig.transform.Find("MainScreen");
            Renderer mainScreenRenderer = null;
            if (mainScreenTf != null)
            {
                mainScreenTf.localPosition = new Vector3(0f, 3.35f, 11.45f);
                mainScreenTf.localScale = new Vector3(7.2f, 4.05f, 1f);
                mainScreenRenderer = mainScreenTf.GetComponent<Renderer>();
            }

            // Position World-Space Subtitle & 3-Line Karaoke Overlay cleanly below MainScreen
            Transform subtitleCanvasTf = rig.transform.Find("SubtitleOverlayCanvas");
            if (subtitleCanvasTf != null)
            {
                RectTransform subRt = subtitleCanvasTf.GetComponent<RectTransform>();
                if (subRt != null)
                {
                    subRt.anchoredPosition3D = new Vector3(0f, 1.00f, 11.34f);
                    subRt.localRotation = Quaternion.identity;
                    subRt.localScale = new Vector3(0.0036f, 0.0036f, 0.0036f);
                    EditorUtility.SetDirty(subRt);
                }
                else
                {
                    subtitleCanvasTf.localPosition = new Vector3(0f, 1.00f, 11.34f);
                    subtitleCanvasTf.localRotation = Quaternion.identity;
                    subtitleCanvasTf.localScale = new Vector3(0.0036f, 0.0036f, 0.0036f);
                }
            }

            // Position World-Space Now-Playing / Up-Next ScreenToastCanvas cleanly along the top bezel of the 7.2m x 4.05m MainScreen
            Transform toastCanvasTf = rig.transform.Find("ScreenToastCanvas");
            if (toastCanvasTf != null)
            {
                RectTransform toastRt = toastCanvasTf.GetComponent<RectTransform>();
                if (toastRt != null)
                {
                    toastRt.anchoredPosition3D = new Vector3(0f, 5.10f, 11.34f);
                    toastRt.localRotation = Quaternion.identity;
                    toastRt.localScale = new Vector3(0.0036f, 0.0036f, 0.0036f);
                    EditorUtility.SetDirty(toastRt);
                }
                else
                {
                    toastCanvasTf.localPosition = new Vector3(0f, 5.10f, 11.34f);
                    toastCanvasTf.localRotation = Quaternion.identity;
                    toastCanvasTf.localScale = new Vector3(0.0036f, 0.0036f, 0.0036f);
                }
            }

            // Add GPU Ambilight stage backdrop, wall coves, stage floor strip, and side-screen halo
            GameObject ambRoot = new GameObject("StageAmbilightSurfaces");
            ambRoot.transform.SetParent(rig.transform, false);
            Renderer ambBackdrop = CreateAmbilightQuad(ambRoot.transform, "AmbilightStageBackdrop", new Vector3(0f, 3.35f, 11.82f), Vector3.zero, new Vector3(9.2f, 5.4f, 1f), mat.StageAmbilight);
            Renderer ambLeftCove = CreateAmbilightQuad(ambRoot.transform, "AmbilightWallCoveLeft", new Vector3(-6.35f, 3.35f, 11.88f), Vector3.zero, new Vector3(1.35f, 5.1f, 1f), mat.StageAmbilight);
            Renderer ambRightCove = CreateAmbilightQuad(ambRoot.transform, "AmbilightWallCoveRight", new Vector3(6.35f, 3.35f, 11.88f), Vector3.zero, new Vector3(1.35f, 5.1f, 1f), mat.StageAmbilight);
            Renderer ambFloorStrip = CreateAmbilightQuad(ambRoot.transform, "AmbilightStageFloorStrip", new Vector3(0f, 0.55f, 8.96f), Vector3.zero, new Vector3(13.8f, 0.12f, 1f), mat.StageAmbilight);
            Renderer ambSideHalo = CreateAmbilightQuad(ambRoot.transform, "AmbilightSideScreenHalo", new Vector3(12.32f, 2.55f, 9.95f), new Vector3(0f, 90f, 0f), new Vector3(3.85f, 2.35f, 1f), mat.StageAmbilight);

            // ---- Live Creator Inputs & Outputs Interactive Lab Pods (in South Creator Expo) + Stage Callouts (in Cabin) ----
            Renderer labExtraScreenRenderer;
            Renderer labAmbilightPanelRenderer;
            Renderer labAmbilightStripRenderer;
            BuildCreatorInputsAndOutputsLabs(
                rig.transform,
                expoRoot.transform,
                env.transform,
                mat,
                mainScreenRenderer,
                uiCtrl,
                out labExtraScreenRenderer,
                out labAmbilightPanelRenderer,
                out labAmbilightStripRenderer);

            // Add Secondary Side Multi-Screen in Front-Right Lounge Nook
            GameObject sideScreen = GameObject.CreatePrimitive(PrimitiveType.Quad);
            sideScreen.name = "SideWallScreen";
            sideScreen.transform.SetParent(rig.transform, false);
            sideScreen.transform.localPosition = new Vector3(12.14f, 2.55f, 9.95f);
            sideScreen.transform.localRotation = Quaternion.Euler(0f, 90f, 0f);
            sideScreen.transform.localScale = new Vector3(3.2f, 1.8f, 1f);
            Collider sideCol = sideScreen.GetComponent<Collider>();
            if (sideCol != null) UnityEngine.Object.DestroyImmediate(sideCol);
            Renderer sideScreenRenderer = sideScreen.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                sideScreenRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            // Add 2 Framed AudioLink Visualizer Towers flanking MainScreen at x=+-5.05
            GameObject leftPillar = GameObject.CreatePrimitive(PrimitiveType.Quad);
            leftPillar.name = "StageVisualizerLeft";
            leftPillar.transform.SetParent(rig.transform, false);
            leftPillar.transform.localPosition = new Vector3(-5.05f, 3.25f, 11.42f);
            leftPillar.transform.localScale = new Vector3(1.20f, 3.90f, 1f);
            Collider lpCol = leftPillar.GetComponent<Collider>();
            if (lpCol != null) UnityEngine.Object.DestroyImmediate(lpCol);
            if (mainScreenRenderer != null) leftPillar.GetComponent<Renderer>().sharedMaterial = mainScreenRenderer.sharedMaterial;

            GameObject rightPillar = GameObject.CreatePrimitive(PrimitiveType.Quad);
            rightPillar.name = "StageVisualizerRight";
            rightPillar.transform.SetParent(rig.transform, false);
            rightPillar.transform.localPosition = new Vector3(5.05f, 3.25f, 11.42f);
            rightPillar.transform.localScale = new Vector3(1.20f, 3.90f, 1f);
            Collider rpCol = rightPillar.GetComponent<Collider>();
            if (rpCol != null) UnityEngine.Object.DestroyImmediate(rpCol);
            if (mainScreenRenderer != null) rightPillar.GetComponent<Renderer>().sharedMaterial = mainScreenRenderer.sharedMaterial;

            // ---- Secondary Bar/DJ Preview Monitor (VRV_SecondaryMonitor.fbx, secondaryScreens[] with 16:9 override + Ambilight) ----
            Renderer barDjAmbilightRenderer;
            Renderer barDjPreviewRenderer = BuildBarDjPreviewMonitor(env.transform, rig.transform, mainScreenRenderer, mat, out barDjAmbilightRenderer);

            // ---- 3D Prefab Hardware Showroom (Inside South Creator Expo Hall) ----
            List<GameObject> showroomBrandingObjects;
            Renderer showroomWallTvRenderer = BuildPrefabShowroom(expoRoot.transform, rig.transform, mainScreenRenderer, mat, out showroomBrandingObjects);

            // ---- Remote Moderation & Group Rights Prefab Showcase (v3.0.6: All 6 Moderation Prefabs in South Expo Front Bays) ----
            VRVideoModerationManager modMgr = BuildModerationPrefabShowcase(expoRoot.transform, rig.transform, core, mat);

            // ---- Lounge Side Table + Grabbable VRVideo_PortableRemote (+ Magnetic Dock) & Live VRVideo_QRStand_Tabletop ----
            VRVideoQrStand loungeQrStand;
            VRVideoPortableRemote portableRemote = BuildPortableRemoteLoungeStation(env.transform, rig.transform, core, audioBridge, remote, mat, out loungeQrStand);

            // ---- LEFT WING: Dedicated Private Cinema Theater (9.6m Screen + Motorized Curtains + Ambilight + 24 VRCStation Recliners) ----
            Renderer cinemaMainScreenRenderer;
            List<Renderer> cinemaAmbilightRenderers;
            List<Renderer> cinemaEmissiveRenderers;
            Transform cinemaCurtainLeft;
            Transform cinemaCurtainRight;
            BuildLeftCinemaTheaterWing(
                env.transform,
                rig.transform,
                mainScreenRenderer,
                uiCtrl,
                mat,
                cinemaSpeakerSources,
                out cinemaMainScreenRenderer,
                out cinemaAmbilightRenderers,
                out cinemaEmissiveRenderers,
                out cinemaCurtainLeft,
                out cinemaCurtainRight);

            // ---- RIGHT WING: Full-Scale Nightclub & Disco Arena (DJ Stage + 8.4m Screen + Bar + 5 VRCStation Barstools + VIP Booths) ----
            Renderer clubBackdropRenderer;
            Renderer discoBarTvRenderer;
            Renderer clubVisLeft;
            Renderer clubVisRight;
            List<Renderer> discoAmbilightRenderers;
            BuildRightDiscoArenaWing(
                env.transform,
                rig.transform,
                mainScreenRenderer,
                uiCtrl,
                mat,
                discoSpeakerSources,
                out clubBackdropRenderer,
                out discoBarTvRenderer,
                out clubVisLeft,
                out clubVisRight,
                out discoAmbilightRenderers);

            // ---- Combine All Real-Time GPU Ambilight Surfaces Across All 4 Rooms ----
            if (ambilightDriver != null)
            {
                List<Renderer> ambList = new List<Renderer>
                {
                    ambBackdrop,
                    ambLeftCove,
                    ambRightCove,
                    ambFloorStrip,
                    ambSideHalo
                };
                if (labAmbilightPanelRenderer != null) ambList.Add(labAmbilightPanelRenderer);
                if (labAmbilightStripRenderer != null) ambList.Add(labAmbilightStripRenderer);
                if (barDjAmbilightRenderer != null) ambList.Add(barDjAmbilightRenderer);
                if (cinemaAmbilightRenderers != null) ambList.AddRange(cinemaAmbilightRenderers);
                if (discoAmbilightRenderers != null) ambList.AddRange(discoAmbilightRenderers);
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
                ambilightDriver.ambilightRenderers = ambList.ToArray();
                EditorUtility.SetDirty(ambilightDriver);
            }

            // ---- Live VRVideoCinemaLightingHook (Auto-Dim CinemaHouseLight + Club Audio Accent Rings in Disco) ----
            GameObject clubAccentRings = BuildClubAudioAccentRings(env.transform, mat);
            clubAccentRings.SetActive(false);

            GameObject lightingHookObj = new GameObject("CinemaLightingHook");
            lightingHookObj.transform.SetParent(rig.transform, false);
            VRVideoCinemaLightingHook lightingHook = lightingHookObj.AddUdonSharpComponent<VRVideoCinemaLightingHook>();
            lightingHook.core = core;
            lightingHook.houseLights = new Light[] { cinemaHouseLight };
            lightingHook.idleIntensity = 3.20f;
            lightingHook.audioClubIntensity = 0.55f;
            lightingHook.cinemaVideoIntensity = 0.02f;
            lightingHook.transitionSpeed = 2.4f;
            lightingHook.houseEmissiveRenderers = cinemaEmissiveRenderers != null ? cinemaEmissiveRenderers.ToArray() : new Renderer[0];
            lightingHook.emissiveIdleMultiplier = 1.0f;
            lightingHook.emissiveAudioMultiplier = 0.25f;
            lightingHook.emissiveVideoMultiplier = 0.02f;
            lightingHook.enableOnAudioClub = new GameObject[] { clubAccentRings };
            UdonSharpEditorUtility.CopyProxyToUdon(lightingHook);
            EditorUtility.SetDirty(lightingHook);

            // ---- Live Club & Disco Lightshow Zone (Inside Right Wing: 4-Corner Truss + Mirrorball + Floor Haze + 10 Moving Heads + 2 Lasers + DMX Console) ----
            VRVideoVisualizerDriver visDriver = rig.GetComponent<VRVideoVisualizerDriver>();
            VRVideoClubLightshowDriver clubLightshowDriver = BuildClubLightshowDiscoZone(env.transform, rig.transform, core, visDriver, mat);

            // ---- Live Room Branding & Venue Theme Engine (v2.6.0 + v3.0.6 Branding Engine v2 & 48-Prefab Showcase) ----
            VRVideoVenueThemeDriver venueThemeDriver = BuildLiveBrandingAndVenueThemeZone(
                env.transform,
                rig.transform,
                core,
                remote,
                screenMgr,
                ambilightDriver,
                clubLightshowDriver,
                mat,
                showroomBrandingObjects,
                medallionLogoRenderers,
                medallionColorARenderers,
                medallionColorBRenderers);

            // ---- v3.0.6 Live Spatial Integrations (Cabin, Cinema, Club) + South Branding Engine v2 & 48-Prefab Pavilion ----
            List<UdonSharpBehaviour> extraBrandingListeners = new List<UdonSharpBehaviour>();
            BuildBrandingV2PavilionAndLiveIntegrations(
                env.transform,
                expoRoot.transform,
                rig.transform,
                core,
                audioBridge,
                lightingHook,
                clubLightshowDriver,
                venueThemeDriver,
                mat,
                extraBrandingListeners);

            // ---- 4-Zone World Director (Zone Audio Isolation, 1-Click Teleporters, Cabin & Disco Mirrors, Firelight & Cinema Curtains) ----
            GameObject directorObj = new GameObject("VRVideoTestWorldDirector");
            directorObj.transform.SetParent(rig.transform, false);
            VRVideoTestWorldDirector director = directorObj.AddUdonSharpComponent<VRVideoTestWorldDirector>();

            // Safe arrival transforms for 4-Room Quick-Teleport Stand
            GameObject tpRoot = new GameObject("ZoneTeleportTargets");
            tpRoot.transform.SetParent(env.transform, false);
            Transform tpCabin = CreateTeleportTarget(tpRoot.transform, "TeleportTarget_Cabin", new Vector3(0f, 0.05f, -9.20f), Vector3.zero);
            Transform tpCinema = CreateTeleportTarget(tpRoot.transform, "TeleportTarget_Cinema", new Vector3(-23.95f, 0.05f, -9.20f), Vector3.zero);
            Transform tpDisco = CreateTeleportTarget(tpRoot.transform, "TeleportTarget_Disco", new Vector3(24.50f, 0.05f, -6.50f), Vector3.zero);
            Transform tpExpo = CreateTeleportTarget(tpRoot.transform, "TeleportTarget_Expo", new Vector3(0f, 0.05f, -17.60f), new Vector3(0f, 180f, 0f));

            // 4-Room Quick-Teleport Stand near Spawn
            Text activeZoneLabelText = BuildFourZoneTeleporterStand(env.transform, director, mat);

            // Cabin & Disco Quest-safe 3-state Avatar Mirrors (Off / Low Players / High Full)
            GameObject cabinMirrorLow;
            GameObject cabinMirrorHigh;
            Text cabinMirrorLabelText = BuildMirrorPair(
                env.transform,
                "CabinAvatarMirror",
                new Vector3(12.26f, 0f, 0.20f),
                new Vector3(0f, 90f, 0f),
                new Vector2(2.80f, 1.95f),
                true,
                director,
                "CycleCabinMirror",
                mat,
                out cabinMirrorLow,
                out cabinMirrorHigh);

            GameObject discoMirrorLow;
            GameObject discoMirrorHigh;
            Text discoMirrorLabelText = BuildMirrorPair(
                env.transform,
                "DiscoAvatarMirror",
                new Vector3(16.65f, 0f, 7.55f),
                new Vector3(0f, -25f, 0f),
                new Vector2(2.40f, 1.90f),
                false,
                director,
                "CycleDiscoMirror",
                mat,
                out discoMirrorLow,
                out discoMirrorHigh);

            director.audioBridge = audioBridge;
            director.core = core;
            director.cabinSpeakers = cabinSpeakerSources.ToArray();
            director.cinemaSpeakers = cinemaSpeakerSources.ToArray();
            director.discoSpeakers = discoSpeakerSources.ToArray();
            director.expoSpeakers = expoSpeakerSources.ToArray();
            director.portalCutX = 13.8f;
            director.expoCutZ = -13.9f;
            director.zoneCheckInterval = 0.2f;
            director.zoneFadeSpeed = 4.5f;
            director.inactiveZoneBleed = 0.06f;
            director.activeZoneLabel = activeZoneLabelText;
            director.teleportCabinTarget = tpCabin;
            director.teleportCinemaTarget = tpCinema;
            director.teleportDiscoTarget = tpDisco;
            director.teleportExpoTarget = tpExpo;
            director.cabinMirrorLowObj = cabinMirrorLow;
            director.cabinMirrorHighObj = cabinMirrorHigh;
            director.cabinMirrorLabel = cabinMirrorLabelText;
            director.discoMirrorLowObj = discoMirrorLow;
            director.discoMirrorHighObj = discoMirrorHigh;
            director.discoMirrorLabel = discoMirrorLabelText;
            director.initialCabinMirrorState = 0;
            director.initialDiscoMirrorState = 0;
            director.hearthFireLight = hearthFireLight;
            director.hearthBaseIntensity = 1.65f;
            director.hearthFlickerAmplitude = 0.35f;
            director.cinemaCurtainLeft = cinemaCurtainLeft;
            director.cinemaCurtainRight = cinemaCurtainRight;
            director.curtainClosedScaleX = 1.0f;
            director.curtainAudioScaleX = 0.14f;
            director.curtainOpenScaleX = 0.12f;
            director.curtainSlideOutX = 0.48f;
            director.curtainMoveSpeed = 1.8f;
            UdonSharpEditorUtility.CopyProxyToUdon(director);
            EditorUtility.SetDirty(director);

            if (core != null)
            {
                List<UdonSharpBehaviour> creatorListeners = new List<UdonSharpBehaviour> { lightingHook };
                if (clubLightshowDriver != null) creatorListeners.Add(clubLightshowDriver);
                if (venueThemeDriver != null) creatorListeners.Add(venueThemeDriver);
                if (modMgr != null) creatorListeners.Add(modMgr);
                for (int li = 0; li < extraBrandingListeners.Count; li++)
                {
                    if (extraBrandingListeners[li] != null && !creatorListeners.Contains(extraBrandingListeners[li]))
                    {
                        creatorListeners.Add(extraBrandingListeners[li]);
                    }
                }
                core.creatorEventListeners = creatorListeners.ToArray();
                List<UdonSharpBehaviour> uiList = new List<UdonSharpBehaviour>();
                if (uiCtrl != null) uiList.Add(uiCtrl);
                if (portableRemote != null) uiList.Add(portableRemote);
                if (loungeQrStand != null) uiList.Add(loungeQrStand);
                core.uiListeners = uiList.ToArray();
                EditorUtility.SetDirty(core);
            }

            // Register Cabin + Cinema + Lab screens on screenRenderers[],
            // wire Bar/DJ Monitor + Showroom WallTV + Disco 8.4m Backdrop + Club Bar TV on secondaryScreens[] with 16:9 overrides,
            // and keep tall flanking towers (Cabin & Disco) strictly on visualizerOnlyRenderers[] so live video NEVER stretches on them!
            List<Renderer> screenList = new List<Renderer>();
            if (mainScreenRenderer != null) screenList.Add(mainScreenRenderer);
            if (sideScreenRenderer != null) screenList.Add(sideScreenRenderer);
            if (labExtraScreenRenderer != null) screenList.Add(labExtraScreenRenderer);
            if (cinemaMainScreenRenderer != null) screenList.Add(cinemaMainScreenRenderer);
            Renderer[] videoScreens = screenList.ToArray();

            List<Renderer> visTowerList = new List<Renderer>
            {
                leftPillar.GetComponent<Renderer>(),
                rightPillar.GetComponent<Renderer>()
            };
            if (clubVisLeft != null) visTowerList.Add(clubVisLeft);
            if (clubVisRight != null) visTowerList.Add(clubVisRight);
            Renderer[] visualizerTowers = visTowerList.ToArray();

            List<Renderer> secondaryList = new List<Renderer>();
            List<int> secondaryAspects = new List<int>();
            if (barDjPreviewRenderer != null)
            {
                secondaryList.Add(barDjPreviewRenderer);
                secondaryAspects.Add(VRVideoRules.ASPECT_16_9);
            }
            if (showroomWallTvRenderer != null)
            {
                secondaryList.Add(showroomWallTvRenderer);
                secondaryAspects.Add(VRVideoRules.ASPECT_16_9);
            }
            if (clubBackdropRenderer != null)
            {
                secondaryList.Add(clubBackdropRenderer);
                secondaryAspects.Add(VRVideoRules.ASPECT_16_9);
            }
            if (discoBarTvRenderer != null)
            {
                secondaryList.Add(discoBarTvRenderer);
                secondaryAspects.Add(VRVideoRules.ASPECT_16_9);
            }

            List<Renderer> allVisTargets = new List<Renderer>(screenList);
            allVisTargets.AddRange(secondaryList);
            allVisTargets.AddRange(visualizerTowers);

            if (screenMgr != null)
            {
                screenMgr.screenRenderers = videoScreens;
                if (secondaryList.Count > 0)
                {
                    screenMgr.secondaryScreens = secondaryList.ToArray();
                    screenMgr.secondaryScreenAspectModes = secondaryAspects.ToArray();
                }
                screenMgr.visualizerOnlyRenderers = visualizerTowers;
                screenMgr.ambilightDriver = ambilightDriver;
                EditorUtility.SetDirty(screenMgr);
            }
            if (uiCtrl != null)
            {
                uiCtrl.screenManager = screenMgr;
                uiCtrl.ambilightDriver = ambilightDriver;
                uiCtrl.subtitleController = subtitleCtrl;
                uiCtrl.visualizerTargetRenderers = allVisTargets.ToArray();

                // Seat combined 4-Tab Control Deck + right-hand SideQrRemotePanel flush over sculpted VRV_Cinema_Podium (16 deg)
                RectTransform panelRt = uiCtrl.GetComponent<RectTransform>();
                if (panelRt != null)
                {
                    panelRt.anchoredPosition3D = new Vector3(-0.25f, 1.78f, -1.36f);
                    panelRt.localRotation = Quaternion.Euler(16f, 0f, 0f);
                    panelRt.localScale = new Vector3(0.00145f, 0.00145f, 0.00145f);
                    EditorUtility.SetDirty(panelRt);
                }
                else
                {
                    uiCtrl.transform.localPosition = new Vector3(-0.25f, 1.78f, -1.36f);
                    uiCtrl.transform.localRotation = Quaternion.Euler(16f, 0f, 0f);
                    uiCtrl.transform.localScale = new Vector3(0.00145f, 0.00145f, 0.00145f);
                }
                EditorUtility.SetDirty(uiCtrl);
            }

            // Link AudioLink & All 4-Zone Speaker AudioSources explicitly
            List<AudioSource> allSpeakerSources = new List<AudioSource>();
            allSpeakerSources.AddRange(cabinSpeakerSources);
            allSpeakerSources.AddRange(cinemaSpeakerSources);
            allSpeakerSources.AddRange(discoSpeakerSources);
            allSpeakerSources.AddRange(expoSpeakerSources);
            if (audioBridge != null)
            {
                if (audioLinkBehaviour != null)
                {
                    audioBridge.audioLinkBehaviour = audioLinkBehaviour;
                }
                if (allSpeakerSources.Count > 0)
                {
                    audioBridge.extraSpeakers = allSpeakerSources.ToArray();
                }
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
            UdonSharpBehaviour[] envSeatBehaviours = env.GetComponentsInChildren<UdonSharpBehaviour>(true);
            for (int i = 0; i < envSeatBehaviours.Length; i++)
            {
                if (envSeatBehaviours[i] != null)
                {
                    UdonSharpEditorUtility.CopyProxyToUdon(envSeatBehaviours[i]);
                    EditorUtility.SetDirty(envSeatBehaviours[i]);
                }
            }

            // Add Preview Camera for Unity Editor inspection
            GameObject camObj = new GameObject("EditorPreviewCamera");
            camObj.tag = "MainCamera";
            camObj.transform.position = new Vector3(0f, 2.35f, -11.8f);
            camObj.transform.LookAt(new Vector3(0f, 2.55f, 6.5f));
            Camera editorCam = camObj.AddComponent<Camera>();
            editorCam.fieldOfView = 62f;
            editorCam.clearFlags = CameraClearFlags.SolidColor;
            editorCam.backgroundColor = new Color(0.04f, 0.055f, 0.085f, 1f);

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

            // Save initial Scene before baking so Unity knows the scene folder for LightmapData & ReflectionProbes
            EditorSceneManager.MarkSceneDirty(scene);
            bool saved = EditorSceneManager.SaveScene(scene, targetScenePath);
            if (!saved)
            {
                throw new InvalidOperationException("Failed to save scene to " + targetScenePath);
            }

            // Configure Lightmapping & Bake Lightmaps + 4 ReflectionProbes cleanly
            ConfigureAndBakeSceneLighting(targetScenePath);

            // Re-save Scene & Register in EditorBuildSettings after Lightmap bake
            EditorSceneManager.MarkSceneDirty(scene);
            saved = EditorSceneManager.SaveScene(scene, targetScenePath);
            if (!saved)
            {
                throw new InvalidOperationException("Failed to re-save baked scene to " + targetScenePath);
            }

            EditorBuildSettings.scenes = new EditorBuildSettingsScene[]
            {
                new EditorBuildSettingsScene(targetScenePath, true)
            };
            AssetDatabase.SaveAssets();
            SyncSiblingShowcaseScene(targetScenePath);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Debug.Log("[VRVideoTestWorld] Saved v3.0.6 4-Zone Architectural Showcase scene to " + targetScenePath +
                " (AudioLink linked: " + (audioLinkBehaviour != null) +
                ", TMP labels: " + allTmp.Length +
                ", font repairs: " + fixedFonts +
                ", lightmaps: " + LightmapSettings.lightmaps.Length +
                ", reflectionProbes: " + UnityEngine.Object.FindObjectsOfType<ReflectionProbe>().Length + ").");
            if (!Application.isBatchMode)
            {
                Canvas.ForceUpdateCanvases();
                SceneView.RepaintAll();
            }
        }

        // ------------------------------------------------------------------
        // Procedural 512x512 PBR Textures & Upgraded Material Library
        // ------------------------------------------------------------------

        private static MaterialPalette BuildTexturesAndMaterials()
        {
            const int texSize = 512;

            WriteProceduralPng("Tex_SlateFloor.png", GenerateSlateFloorPixels(texSize), texSize);
            WriteProceduralPng("Tex_WoodSlats.png", GenerateWoodSlatsPixels(texSize), texSize);
            WriteProceduralPng("Tex_AcousticDark.png", GenerateAcousticDarkPixels(texSize), texSize);
            WriteProceduralPng("Tex_LoungeRug.png", GenerateLoungeRugPixels(texSize), texSize);
            WriteProceduralPng("Tex_Upholstery.png", GenerateUpholsteryPixels(texSize), texSize);
            WriteProceduralPng("Tex_CabinWoodFloor.png", GenerateCabinWoodFloorPixels(texSize), texSize);
            WriteProceduralPng("Tex_CabinStone.png", GenerateCabinStonePixels(texSize), texSize);
            WriteProceduralPng("Tex_CinemaCarpet.png", GenerateCinemaCarpetPixels(texSize), texSize);

            // Companion tangent-space Normal Maps from deterministic heightfields
            WriteProceduralPng("Tex_CabinWoodFloor_Normal.png", GenerateNormalMapFromHeights(GenerateCabinWoodFloorHeights(texSize), texSize, 2.2f), texSize);
            WriteProceduralPng("Tex_CabinStone_Normal.png", GenerateNormalMapFromHeights(GenerateCabinStoneHeights(texSize), texSize, 3.2f), texSize);
            WriteProceduralPng("Tex_CinemaCarpet_Normal.png", GenerateNormalMapFromHeights(GenerateCinemaCarpetHeights(texSize), texSize, 1.8f), texSize);
            WriteProceduralPng("Tex_SlateFloor_Normal.png", GenerateNormalMapFromHeights(GenerateSlateFloorHeights(texSize), texSize, 2.4f), texSize);

            // Moonlit Alpine Night-Forest Panorama for Cozy Cabin Windows (1024x512)
            WriteProceduralPng("Tex_CabinForestNight.png", GenerateCabinForestNightPixels(1024, 512), 1024, 512);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            Texture2D texSlate = ConfigureAndLoadTexture("Tex_SlateFloor.png", TextureWrapMode.Repeat);
            Texture2D texWoodSlats = ConfigureAndLoadTexture("Tex_WoodSlats.png", TextureWrapMode.Repeat);
            Texture2D texAcoustic = ConfigureAndLoadTexture("Tex_AcousticDark.png", TextureWrapMode.Repeat);
            Texture2D texRug = ConfigureAndLoadTexture("Tex_LoungeRug.png", TextureWrapMode.Clamp);
            Texture2D texUpholstery = ConfigureAndLoadTexture("Tex_Upholstery.png", TextureWrapMode.Repeat);
            Texture2D texCabinWood = ConfigureAndLoadTexture("Tex_CabinWoodFloor.png", TextureWrapMode.Repeat);
            Texture2D texCabinStone = ConfigureAndLoadTexture("Tex_CabinStone.png", TextureWrapMode.Repeat);
            Texture2D texCinemaCarpet = ConfigureAndLoadTexture("Tex_CinemaCarpet.png", TextureWrapMode.Repeat);

            Texture2D nrmSlate = ConfigureAndLoadNormalMap("Tex_SlateFloor_Normal.png", TextureWrapMode.Repeat);
            Texture2D nrmCabinWood = ConfigureAndLoadNormalMap("Tex_CabinWoodFloor_Normal.png", TextureWrapMode.Repeat);
            Texture2D nrmCabinStone = ConfigureAndLoadNormalMap("Tex_CabinStone_Normal.png", TextureWrapMode.Repeat);
            Texture2D nrmCinemaCarpet = ConfigureAndLoadNormalMap("Tex_CinemaCarpet_Normal.png", TextureWrapMode.Repeat);

            Texture2D texForestNight = ConfigureAndLoadTexture("Tex_CabinForestNight.png", TextureWrapMode.Clamp, 1024);

            MaterialPalette p = new MaterialPalette();

            // Standard materials (moderate metallic 0.05..0.28 so unbaked reflections never render black on PC/Quest/iOS)
            p.SlateFloor = CreateTexturedMaterial("FloorMat.mat", Color.white, 0.12f, 0.44f, texSlate, new Vector2(8f, 9f), nrmSlate, 0.85f);
            p.CabinWoodFloor = CreateTexturedMaterial("CabinWoodFloorMat.mat", Color.white, 0.06f, 0.50f, texCabinWood, new Vector2(6.5f, 7.2f), nrmCabinWood, 0.80f);
            p.CabinStone = CreateTexturedMaterial("CabinStoneMat.mat", Color.white, 0.05f, 0.24f, texCabinStone, new Vector2(2.2f, 3.4f), nrmCabinStone, 1.15f);
            p.CinemaCarpet = CreateTexturedMaterial("CinemaCarpetMat.mat", Color.white, 0.05f, 0.18f, texCinemaCarpet, new Vector2(7f, 7f), nrmCinemaCarpet, 0.65f);
            p.WallAcousticWide = CreateTexturedMaterial("WallMat.mat", Color.white, 0.06f, 0.24f, texAcoustic, new Vector2(6.5f, 2.2f));
            p.WallAcousticLong = CreateTexturedMaterial("WallAcousticLongMat.mat", Color.white, 0.06f, 0.24f, texAcoustic, new Vector2(7.5f, 2.2f));
            p.CeilingAcoustic = CreateTexturedMaterial("CeilingAcousticMat.mat", new Color(0.88f, 0.90f, 0.95f), 0.05f, 0.20f, texAcoustic, new Vector2(7f, 7.5f));
            p.WoodSlats = CreateTexturedMaterial("WoodSlatsMat.mat", Color.white, 0.08f, 0.36f, texWoodSlats, new Vector2(3.0f, 1.5f));
            p.CinemaWallDark = CreateTexturedMaterial("CinemaWallDarkMat.mat", new Color(0.46f, 0.45f, 0.50f), 0.04f, 0.14f, texAcoustic, new Vector2(7.5f, 2.2f));
            p.CinemaCeilingDark = CreateTexturedMaterial("CinemaCeilingDarkMat.mat", new Color(0.42f, 0.42f, 0.46f), 0.04f, 0.12f, texAcoustic, new Vector2(7f, 7.5f));
            p.CinemaWoodSlatsDark = CreateTexturedMaterial("CinemaWoodSlatsDarkMat.mat", new Color(0.56f, 0.52f, 0.50f), 0.06f, 0.26f, texWoodSlats, new Vector2(3.0f, 1.5f));
            p.WalnutTrim = CreateMaterial("WalnutTrimMat.mat", new Color(0.38f, 0.24f, 0.14f), 0.10f, 0.46f);
            p.Gunmetal = CreateMaterial("GunmetalMat.mat", new Color(0.14f, 0.165f, 0.215f), 0.26f, 0.58f);
            p.ObsidianStage = CreateTexturedMaterial("StageMat.mat", new Color(0.68f, 0.72f, 0.80f), 0.22f, 0.54f, texSlate, new Vector2(4f, 2f), nrmSlate, 0.60f);
            p.BezelDark = CreateMaterial("ScreenFrameMat.mat", new Color(0.085f, 0.10f, 0.14f), 0.24f, 0.54f);
            p.BrassAccent = CreateMaterial("BrassAccentMat.mat", new Color(0.70f, 0.56f, 0.32f), 0.28f, 0.64f);
            p.LoungeRug = CreateTexturedMaterial("LoungeRugMat.mat", Color.white, 0.05f, 0.18f, texRug, new Vector2(1f, 1f));
            p.Upholstery = CreateTexturedMaterial("BenchMat.mat", Color.white, 0.05f, 0.22f, texUpholstery, new Vector2(3f, 2f));
            p.PillowCyan = CreateTexturedMaterial("PillowCyanMat.mat", new Color(0.45f, 0.82f, 0.96f), 0.05f, 0.24f, texUpholstery, new Vector2(2f, 2f));
            p.PillowAmber = CreateTexturedMaterial("PillowAmberMat.mat", new Color(0.95f, 0.66f, 0.34f), 0.05f, 0.24f, texUpholstery, new Vector2(2f, 2f));

            // Emissive Unlit/Color architectural LED strips (100% PC/Quest/iOS cross-platform safe)
            p.LedWarmGold = CreateEmissiveMaterial("LedWarmGoldMat.mat", new Color(1.00f, 0.80f, 0.48f));
            p.LedCyan = CreateEmissiveMaterial("LedCyanMat.mat", new Color(0.24f, 0.84f, 1.00f));
            p.LedMagenta = CreateEmissiveMaterial("LedMagentaMat.mat", new Color(1.00f, 0.14f, 0.68f));
            p.LedSoftWhite = CreateEmissiveMaterial("LedSoftWhiteMat.mat", new Color(0.95f, 0.96f, 1.00f));
            p.LedViolet = CreateEmissiveMaterial("LedVioletMat.mat", new Color(0.70f, 0.42f, 1.00f));
            p.LedEmerald = CreateEmissiveMaterial("LedEmeraldMat.mat", new Color(0.24f, 0.88f, 0.64f));

            // Real-Time GPU Ambilight shader material
            p.StageAmbilight = CreateAmbilightMaterial("StageAmbilightMat.mat");

            // Cozy Panoramic Night-Forest Window + 2 New Quest-Safe Club Shaders
            p.CabinForestNight = CreateUnlitTextureMaterial("CabinForestNightMat.mat", texForestNight);
            p.ClubMirrorball = CreateMirrorballShaderMaterial("ClubMirrorballMat.mat");
            p.ClubFloorHaze = CreateFloorHazeShaderMaterial("ClubFloorHazeMat.mat");

            // All 16 TW_Mat_* persistent PBR/emissive materials for sculpted Blender 5.3 room props (including VRVideoTestWorld/Fireplace!)
            p.TestWorldProps = BuildTestWorldPropMaterials(texCabinStone, nrmCabinStone, texCabinWood, nrmCabinWood, texUpholstery);

            // Brand Logo Emblem (1024x1024 Unlit/Texture) + VRChat World Thumbnail textures
            Texture2D texLogo = ConfigureAndLoadTexture("VRVideo_LogoEmblem.png", TextureWrapMode.Clamp, 1024);
            ConfigureAndLoadTexture("VRVideo_WorldThumbnail_4x3.png", TextureWrapMode.Clamp, 2048);
            ConfigureAndLoadTexture("VRVideo_WorldThumbnail_16x9.png", TextureWrapMode.Clamp, 2048);
            p.LogoEmblem = CreateUnlitTextureMaterial("LogoEmblemMat.mat", texLogo);
            p.StudioReflection = BuildOrLoadStudioReflectionCubemap();

            AssetDatabase.SaveAssets();
            return p;
        }

        private static Dictionary<string, Material> BuildTestWorldPropMaterials(
            Texture2D texCabinStone,
            Texture2D nrmCabinStone,
            Texture2D texCabinWood,
            Texture2D nrmCabinWood,
            Texture2D texUpholstery)
        {
            Dictionary<string, Material> dict = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);

            dict["TW_Mat_StoneHearth"] = CreateTexturedMaterial("TW_StoneHearthMat.mat", new Color(0.92f, 0.88f, 0.84f), 0.05f, 0.24f, texCabinStone, new Vector2(2.0f, 2.0f), nrmCabinStone, 1.15f);
            dict["TW_Mat_WarmTimber"] = CreateTexturedMaterial("TW_WarmTimberMat.mat", new Color(0.84f, 0.58f, 0.36f), 0.06f, 0.48f, texCabinWood, new Vector2(1.5f, 1.5f), nrmCabinWood, 0.80f);
            dict["TW_Mat_DarkIron"] = CreateMaterial("TW_DarkIronMat.mat", new Color(0.11f, 0.12f, 0.145f), 0.24f, 0.52f);
            dict["TW_Mat_Firewood"] = CreateMaterial("TW_FirewoodMat.mat", new Color(0.32f, 0.19f, 0.10f), 0.05f, 0.18f);
            dict["TW_Mat_EmberGlow"] = CreateFireplaceShaderMaterial("TW_EmberGlowMat.mat");
            dict["TW_Mat_WarmLeather"] = CreateMaterial("TW_WarmLeatherMat.mat", new Color(0.50f, 0.24f, 0.11f), 0.05f, 0.42f);
            dict["TW_Mat_FabricAccent"] = CreateMaterial("TW_FabricAccentMat.mat", new Color(0.76f, 0.56f, 0.34f), 0.05f, 0.20f);
            dict["TW_Mat_CinemaVelvet"] = CreateMaterial("TW_CinemaVelvetMat.mat", new Color(0.52f, 0.06f, 0.10f), 0.05f, 0.24f);
            dict["TW_Mat_BrushedMetal"] = CreateMaterial("TW_BrushedMetalMat.mat", new Color(0.66f, 0.70f, 0.76f), 0.28f, 0.72f);
            dict["TW_Mat_SatinBrass"] = CreateMaterial("TW_SatinBrassMat.mat", new Color(0.82f, 0.63f, 0.28f), 0.28f, 0.66f);
            dict["TW_Mat_WarmGlow"] = CreateEmissivePbrMaterial("TW_WarmGlowMat.mat", new Color(0.24f, 0.18f, 0.10f), 0.10f, 0.55f, new Color(1.15f, 0.88f, 0.46f));
            dict["TW_Mat_Obsidian"] = CreateMaterial("TW_ObsidianMat.mat", new Color(0.06f, 0.07f, 0.10f), 0.22f, 0.86f);
            dict["TW_Mat_NeonCyan"] = CreateEmissiveMaterial("TW_NeonCyanMat.mat", new Color(0.06f, 0.90f, 1.00f));
            dict["TW_Mat_NeonMagenta"] = CreateEmissiveMaterial("TW_NeonMagentaMat.mat", new Color(1.00f, 0.14f, 0.68f));
            dict["TW_Mat_GlassBottle"] = CreateEmissivePbrMaterial("TW_GlassBottleMat.mat", new Color(0.10f, 0.62f, 0.76f), 0.24f, 0.88f, new Color(0.06f, 0.46f, 0.60f));
            dict["TW_Mat_ClubLeather"] = CreateMaterial("TW_ClubLeatherMat.mat", new Color(0.09f, 0.10f, 0.14f), 0.08f, 0.48f);

            return dict;
        }

        private static Material CreateEmissivePbrMaterial(string fileName, Color color, float metallic, float smoothness, Color emissionColor)
        {
            Material mat = CreateTexturedMaterial(fileName, color, metallic, smoothness, null, Vector2.one);
            mat.EnableKeyword("_EMISSION");
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", emissionColor);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static GameObject InstantiateTestWorldProp(
            string modelName,
            Transform parent,
            Vector3 localPos,
            Vector3 localEuler,
            Vector3 localScale,
            Dictionary<string, Material> twMats,
            bool addColliders)
        {
            string fbxPath = ModelsDir + "/" + modelName + ".fbx";
            GameObject modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (modelAsset == null)
            {
                throw new InvalidOperationException("[VRVideoTestWorld] Missing sculpted TestWorld FBX prop at: " + fbxPath);
            }

            MeshFilter[] srcFilters = modelAsset.GetComponentsInChildren<MeshFilter>(true);
            if (srcFilters == null || srcFilters.Length == 0)
            {
                throw new InvalidOperationException("[VRVideoTestWorld] TestWorld FBX prop contains no MeshFilter: " + fbxPath);
            }

            GameObject go = new GameObject(modelName);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.Euler(localEuler);
            go.transform.localScale = localScale;
            go.isStatic = true;

            if (srcFilters.Length == 1 && srcFilters[0].transform == modelAsset.transform)
            {
                MeshFilter mf = go.AddComponent<MeshFilter>();
                mf.sharedMesh = srcFilters[0].sharedMesh;
                MeshRenderer mr = go.AddComponent<MeshRenderer>();
                MeshRenderer srcMr = srcFilters[0].GetComponent<MeshRenderer>();
                mr.sharedMaterials = MapTestWorldPropMaterials(srcMr != null ? srcMr.sharedMaterials : null, twMats);
                mr.shadowCastingMode = ShadowCastingMode.On;
                if (addColliders)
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
                    child.isStatic = true;

                    MeshFilter mf = child.AddComponent<MeshFilter>();
                    mf.sharedMesh = srcMf.sharedMesh;
                    MeshRenderer mr = child.AddComponent<MeshRenderer>();
                    MeshRenderer srcMr = srcMf.GetComponent<MeshRenderer>();
                    mr.sharedMaterials = MapTestWorldPropMaterials(srcMr != null ? srcMr.sharedMaterials : null, twMats);
                    mr.shadowCastingMode = ShadowCastingMode.On;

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

                if (addColliders && hasBounds)
                {
                    BoxCollider col = go.AddComponent<BoxCollider>();
                    col.center = combinedBounds.center;
                    col.size = combinedBounds.size;
                }
            }

            return go;
        }

        private static Material[] MapTestWorldPropMaterials(Material[] srcMats, Dictionary<string, Material> twMats)
        {
            if (srcMats == null || srcMats.Length == 0)
            {
                return new Material[0];
            }

            Material[] mapped = new Material[srcMats.Length];
            Material fallbackMat = twMats != null && twMats.ContainsKey("TW_Mat_DarkIron") ? twMats["TW_Mat_DarkIron"] : null;
            for (int i = 0; i < srcMats.Length; i++)
            {
                Material src = srcMats[i];
                if (src == null)
                {
                    mapped[i] = fallbackMat;
                    continue;
                }

                string key = src.name.Replace(" (Instance)", "").Trim();
                Material resolved = null;
                if (twMats != null && !twMats.TryGetValue(key, out resolved))
                {
                    foreach (KeyValuePair<string, Material> kv in twMats)
                    {
                        if (key.StartsWith(kv.Key, StringComparison.OrdinalIgnoreCase))
                        {
                            resolved = kv.Value;
                            break;
                        }
                    }
                }
                mapped[i] = resolved != null ? resolved : (fallbackMat != null ? fallbackMat : src);
            }
            return mapped;
        }

        private static void EnsureTestWorldModelImportSettings()
        {
            string fullModelsDir = Path.GetFullPath(ModelsDir);
            if (!Directory.Exists(fullModelsDir)) return;

            string[] fbxFiles = Directory.GetFiles(fullModelsDir, "*.fbx", SearchOption.TopDirectoryOnly);
            for (int i = 0; i < fbxFiles.Length; i++)
            {
                string fileName = Path.GetFileName(fbxFiles[i]);
                string assetPath = ModelsDir + "/" + fileName;
                ModelImporter importer = AssetImporter.GetAtPath(assetPath) as ModelImporter;
                if (importer == null) continue;

                bool needsReimport =
                    importer.isReadable ||
                    importer.importCameras ||
                    importer.importLights ||
                    !importer.generateSecondaryUV ||
                    importer.importAnimation ||
                    importer.materialImportMode != ModelImporterMaterialImportMode.ImportStandard ||
                    importer.meshCompression != ModelImporterMeshCompression.Low;

                if (needsReimport)
                {
                    importer.isReadable = false;
                    importer.importCameras = false;
                    importer.importLights = false;
                    importer.generateSecondaryUV = true;
                    importer.importAnimation = false;
                    importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                    importer.meshCompression = ModelImporterMeshCompression.Low;
                    importer.SaveAndReimport();
                    Debug.Log("[VRVideoTestWorld] Applied Quest-safe FBX import settings to: " + assetPath);
                }
            }
        }

        private static Cubemap BuildOrLoadStudioReflectionCubemap()
        {
            string assetPath = TexturesDir + "/VRVideo_StudioReflection.asset";
            Cubemap existing = AssetDatabase.LoadAssetAtPath<Cubemap>(assetPath);
            if (existing != null)
            {
                return existing;
            }

            const int size = 64;
            Cubemap cube = new Cubemap(size, TextureFormat.RGBA32, true);
            cube.name = "VRVideo_StudioReflection";

            CubemapFace[] faces = new CubemapFace[]
            {
                CubemapFace.PositiveX,
                CubemapFace.NegativeX,
                CubemapFace.PositiveY,
                CubemapFace.NegativeY,
                CubemapFace.PositiveZ,
                CubemapFace.NegativeZ
            };

            Color skyTop = new Color(0.72f, 0.78f, 0.88f, 1f);
            Color warmSoftbox = new Color(0.95f, 0.88f, 0.76f, 1f);
            Color horizonCyan = new Color(0.24f, 0.42f, 0.56f, 1f);
            Color floorDark = new Color(0.10f, 0.12f, 0.16f, 1f);

            for (int f = 0; f < faces.Length; f++)
            {
                CubemapFace face = faces[f];
                Color[] pixels = new Color[size * size];
                for (int y = 0; y < size; y++)
                {
                    float v = (y + 0.5f) / size * 2f - 1f;
                    for (int x = 0; x < size; x++)
                    {
                        float u = (x + 0.5f) / size * 2f - 1f;
                        Vector3 dir;
                        switch (face)
                        {
                            case CubemapFace.PositiveX: dir = new Vector3(1f, -v, -u); break;
                            case CubemapFace.NegativeX: dir = new Vector3(-1f, -v, u); break;
                            case CubemapFace.PositiveY: dir = new Vector3(u, 1f, v); break;
                            case CubemapFace.NegativeY: dir = new Vector3(u, -1f, -v); break;
                            case CubemapFace.PositiveZ: dir = new Vector3(u, -v, 1f); break;
                            default: dir = new Vector3(-u, -v, -1f); break;
                        }
                        dir.Normalize();

                        Color c;
                        if (dir.y >= 0f)
                        {
                            c = Color.Lerp(horizonCyan, skyTop, Mathf.Pow(dir.y, 0.65f));
                            // Overhead warm softbox specular strips for crisp metallic titanium & brass highlights
                            if (dir.y > 0.65f && Mathf.Abs(dir.x) < 0.45f)
                            {
                                c = Color.Lerp(c, warmSoftbox, 0.55f);
                            }
                        }
                        else
                        {
                            c = Color.Lerp(horizonCyan * 0.65f, floorDark, Mathf.Pow(-dir.y, 0.55f));
                        }
                        pixels[y * size + x] = c;
                    }
                }
                cube.SetPixels(pixels, face);
            }
            cube.Apply(true, false);

            AssetDatabase.CreateAsset(cube, assetPath);
            EditorUtility.SetDirty(cube);
            return cube;
        }

        private static void WriteProceduralPng(string fileName, Color32[] pixels, int size)
        {
            WriteProceduralPng(fileName, pixels, size, size);
        }

        private static void WriteProceduralPng(string fileName, Color32[] pixels, int width, int height)
        {
            Texture2D tex = new Texture2D(width, height, TextureFormat.RGBA32, false);
            try
            {
                tex.SetPixels32(pixels);
                tex.Apply(false, false);
                byte[] pngBytes = tex.EncodeToPNG();
                string fullPath = Path.Combine(Application.dataPath, "VRVideoTestWorld", "Textures", fileName);
                Directory.CreateDirectory(Path.GetDirectoryName(fullPath));
                File.WriteAllBytes(fullPath, pngBytes);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(tex);
            }
        }

        private static Texture2D ConfigureAndLoadTexture(string fileName, TextureWrapMode wrapMode, int maxSize = 512)
        {
            string assetPath = TexturesDir + "/" + fileName;
            TextureImporter importer = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (importer != null)
            {
                importer.textureType = TextureImporterType.Default;
                importer.sRGBTexture = true;
                importer.wrapMode = wrapMode;
                importer.filterMode = FilterMode.Trilinear;
                importer.anisoLevel = 8;
                importer.mipmapEnabled = true;
                importer.maxTextureSize = maxSize;
                importer.textureCompression = TextureImporterCompression.Compressed;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(assetPath);
        }

        private static Texture2D ConfigureAndLoadNormalMap(string fileName, TextureWrapMode wrapMode, int maxSize = 512)
        {
            string assetPath = TexturesDir + "/" + fileName;
            TextureImporter importer = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (importer != null)
            {
                importer.textureType = TextureImporterType.NormalMap;
                importer.sRGBTexture = false;
                importer.wrapMode = wrapMode;
                importer.filterMode = FilterMode.Trilinear;
                importer.anisoLevel = 8;
                importer.mipmapEnabled = true;
                importer.maxTextureSize = maxSize;
                importer.textureCompression = TextureImporterCompression.Compressed;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(assetPath);
        }

        private static Material CreateUnlitTextureMaterial(string fileName, Texture2D mainTex)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("Unlit/Texture") ?? Shader.Find("Standard");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = new Material(shader);
                AssetDatabase.CreateAsset(mat, path);
            }
            else if (shader != null && mat.shader != shader)
            {
                mat.shader = shader;
            }
            if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", mainTex);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void BuildBrandLogoMedallions(
            Transform envParent,
            Transform expoParent,
            MaterialPalette mat,
            out List<Renderer> logoRenderersOut,
            out List<Renderer> colorARenderersOut,
            out List<Renderer> colorBRenderersOut)
        {
            logoRenderersOut = new List<Renderer>();
            colorARenderersOut = new List<Renderer>();
            colorBRenderersOut = new List<Renderer>();

            VRVideoSetupWindow.VenueBrandingAssetBundle brandAssets = VRVideoSetupWindow.EnsureVenueBrandingAssets(VRVideoSetupWindow.PackagePrefabAssetsDir);
            Material logoMat = brandAssets.BrandingSurfaceMat != null ? brandAssets.BrandingSurfaceMat : mat.LogoEmblem;
            if (logoMat == null) return;

            GameObject root = new GameObject("BrandLogoMedallions");
            root.transform.SetParent(envParent, false);

            GameObject expoMedRoot = new GameObject("ExpoBrandLogoMedallion");
            expoMedRoot.transform.SetParent(expoParent, false);

            // 1. Grand Pavilion North Entry Crest above the 4.4m Portal (facing -Z into the Branding v2 Pavilion)
            CreateFramedLogoMedallion(
                expoMedRoot.transform,
                "RearCenterBrandMedallion",
                new Vector3(0f, 5.20f, -35.42f),
                Vector3.zero,
                2.05f,
                logoMat,
                mat,
                logoRenderersOut,
                colorARenderersOut,
                colorBRenderersOut);

            // 2. Symmetrical Stage Proscenium Wing Crests above the Left & Right Studio Monitor Speakers
            CreateFramedLogoMedallion(
                root.transform,
                "StageWingBrandMedallionLeft",
                new Vector3(-7.40f, 5.20f, 11.42f),
                Vector3.zero,
                1.32f,
                logoMat,
                mat,
                logoRenderersOut,
                colorARenderersOut,
                colorBRenderersOut);

            CreateFramedLogoMedallion(
                root.transform,
                "StageWingBrandMedallionRight",
                new Vector3(7.40f, 5.20f, 11.42f),
                Vector3.zero,
                1.32f,
                logoMat,
                mat,
                logoRenderersOut,
                colorARenderersOut,
                colorBRenderersOut);
        }

        private static void CreateFramedLogoMedallion(
            Transform parent,
            string name,
            Vector3 pos,
            Vector3 euler,
            float sizeMeters,
            Material logoMat,
            MaterialPalette mat,
            List<Renderer> logoRenderersOut,
            List<Renderer> colorARenderersOut,
            List<Renderer> colorBRenderersOut)
        {
            GameObject med = new GameObject(name);
            med.transform.SetParent(parent, false);
            med.transform.localPosition = pos;
            med.transform.localRotation = Quaternion.Euler(euler);

            // Layered architectural obsidian bezel + brushed gunmetal outer frame (+localZ behind emblem)
            CreateBox(med.transform, "InnerBezel", new Vector3(0f, 0f, 0.04f), new Vector3(sizeMeters + 0.12f, sizeMeters + 0.12f, 0.06f), mat.BezelDark, Vector3.zero, false, false);
            CreateBox(med.transform, "OuterGunmetalFrame", new Vector3(0f, 0f, 0.075f), new Vector3(sizeMeters + 0.19f, sizeMeters + 0.19f, 0.03f), mat.Gunmetal, Vector3.zero, false, false);

            // Slim glowing LED accent strips top (ColorA) and bottom (ColorB)
            GameObject topBar = CreateBox(med.transform, "TopLedBar", new Vector3(0f, sizeMeters * 0.5f + 0.075f, 0.015f), new Vector3(sizeMeters * 0.88f, 0.022f, 0.02f), mat.LedCyan, Vector3.zero, false, false);
            GameObject botBar = CreateBox(med.transform, "BottomLedBar", new Vector3(0f, -sizeMeters * 0.5f - 0.075f, 0.015f), new Vector3(sizeMeters * 0.88f, 0.022f, 0.02f), mat.LedMagenta, Vector3.zero, false, false);
            if (colorARenderersOut != null && topBar != null) colorARenderersOut.Add(topBar.GetComponent<Renderer>());
            if (colorBRenderersOut != null && botBar != null) colorBRenderersOut.Add(botBar.GetComponent<Renderer>());

            // Self-lit BrandingSurface brand logo quad (front faces local -Z)
            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "LogoSurface";
            quad.transform.SetParent(med.transform, false);
            quad.transform.localPosition = new Vector3(0f, 0f, 0.005f);
            quad.transform.localRotation = Quaternion.identity;
            quad.transform.localScale = new Vector3(sizeMeters, sizeMeters, 1f);
            Collider col = quad.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            Renderer r = quad.GetComponent<Renderer>();
            r.sharedMaterial = logoMat;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
            if (logoRenderersOut != null) logoRenderersOut.Add(r);
        }

        private static float Hash01(int x, int y, int seed)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263 + seed * 1442695041);
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0x00FFFFFFu) / 16777215f;
            }
        }

        private static Color32 ToColor32(float r, float g, float b)
        {
            return new Color32(
                (byte)Mathf.RoundToInt(Mathf.Clamp01(r) * 255f),
                (byte)Mathf.RoundToInt(Mathf.Clamp01(g) * 255f),
                (byte)Mathf.RoundToInt(Mathf.Clamp01(b) * 255f),
                255);
        }

        private static Color32[] GenerateSlateFloorPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            int tileH = size / 2;
            int tileW = size / 2;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int row = y / tileH;
                int localY = y % tileH;
                int xOffset = (row % 2 == 1) ? (tileW / 2) : 0;

                for (int x = 0; x < size; x++)
                {
                    int shiftedX = (x + xOffset) % size;
                    int col = shiftedX / tileW;
                    int localX = shiftedX % tileW;

                    bool isGrout = localX < 3 || localX >= tileW - 2 || localY < 3 || localY >= tileH - 2;
                    bool isBevelHighlight = !isGrout && (localX == 3 || localX == 4 || localY == 3 || localY == 4);
                    bool isBevelShadow = !isGrout && (localX == tileW - 3 || localY == tileH - 3);

                    float u = x / (float)size;
                    float v = y / (float)size;
                    float grain = (Hash01(x, y, 11) - 0.5f) * 0.022f;

                    if (isGrout)
                    {
                        float gr = 0.062f + grain * 0.5f;
                        pixels[y * size + x] = ToColor32(gr, gr * 1.08f, gr * 1.24f);
                        continue;
                    }

                    float tileTint = (Hash01(col + row * 7, row * 13, 37) - 0.5f) * 0.026f;
                    float vein = Mathf.Sin(twoPi * (u * 2f + v * 1f) + Mathf.Sin(twoPi * v * 3f) * 0.6f) * 0.011f
                        + Mathf.Cos(twoPi * (u * 3f - v * 2f)) * 0.008f;

                    float bevel = isBevelHighlight ? 0.022f : (isBevelShadow ? -0.016f : 0f);
                    float r = 0.155f + tileTint + vein + grain + bevel;
                    float g = 0.172f + tileTint + vein + grain + bevel;
                    float b = 0.212f + tileTint * 1.1f + vein * 1.1f + grain + bevel;

                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateWoodSlatsPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            const int slatCount = 8;
            int pitch = size / slatCount;
            const int slatWidth = 46;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                float v = y / (float)size;
                for (int x = 0; x < size; x++)
                {
                    int slatIdx = x / pitch;
                    int localX = x % pitch;
                    float micro = (Hash01(x, y, 73) - 0.5f) * 0.024f;

                    if (localX >= slatWidth)
                    {
                        // Deep charcoal acoustic felt groove between walnut slats
                        int groovePos = localX - slatWidth;
                        int grooveW = pitch - slatWidth;
                        float edgeDist = Mathf.Min(groovePos, grooveW - 1 - groovePos) / (float)Mathf.Max(1, grooveW / 2);
                        float feltShade = 0.048f + 0.022f * edgeDist + micro * 0.45f;
                        pixels[y * size + x] = ToColor32(feltShade, feltShade * 1.04f, feltShade * 1.18f);
                        continue;
                    }

                    // Warm architectural walnut/oak vertical slat with realistic cylindrical edge bevel & wood grain
                    float plankShift = (Hash01(slatIdx, 19, 101) - 0.5f) * 0.075f;
                    float normX = localX / (float)slatWidth;
                    float edgeBevel = 1.0f;
                    if (localX < 4) edgeBevel = 0.72f + (localX / 4f) * 0.28f;
                    else if (localX >= slatWidth - 4) edgeBevel = 0.72f + ((slatWidth - 1 - localX) / 4f) * 0.28f;

                    float phase = slatIdx * 1.73f;
                    float grainWave = Mathf.Sin(normX * 26f + phase + Mathf.Sin(twoPi * v * 2f + phase) * 1.4f) * 0.036f
                        + Mathf.Sin(normX * 62f + twoPi * v * 1f + phase * 2.1f) * 0.016f;
                    float streak = (Hash01(x, y / 8, 211) - 0.5f) * 0.030f;

                    float r = (0.48f + plankShift + grainWave + streak + micro * 0.5f) * edgeBevel;
                    float g = (0.31f + plankShift * 0.78f + grainWave * 0.72f + streak * 0.72f + micro * 0.4f) * edgeBevel;
                    float b = (0.18f + plankShift * 0.52f + grainWave * 0.48f + streak * 0.48f + micro * 0.3f) * edgeBevel;

                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateAcousticDarkPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            int cell = size / 4;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int ly = y % cell;
                float v = y / (float)size;
                for (int x = 0; x < size; x++)
                {
                    int lx = x % cell;
                    float u = x / (float)size;
                    bool seam = lx == 0 || ly == 0;

                    float weave = Mathf.Sin(twoPi * u * 64f) * 0.008f + Mathf.Cos(twoPi * v * 64f) * 0.008f;
                    float subtlePanel = (Hash01(x / cell, y / cell, 53) - 0.5f) * 0.014f;
                    float micro = (Hash01(x, y, 59) - 0.5f) * 0.018f;

                    float baseR = 0.132f + weave + subtlePanel + micro;
                    float baseG = 0.148f + weave + subtlePanel + micro;
                    float baseB = 0.186f + weave + subtlePanel * 1.1f + micro;

                    if (seam)
                    {
                        baseR *= 0.74f;
                        baseG *= 0.74f;
                        baseB *= 0.76f;
                    }

                    pixels[y * size + x] = ToColor32(baseR, baseG, baseB);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateLoungeRugPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            float half = size * 0.5f;

            for (int y = 0; y < size; y++)
            {
                int dy = Mathf.Min(y, size - 1 - y);
                for (int x = 0; x < size; x++)
                {
                    int dx = Mathf.Min(x, size - 1 - x);
                    int borderDist = Mathf.Min(dx, dy);

                    int basket = ((x / 4 + y / 4) % 2 == 0) ? ((x % 4 < 2) ? 1 : -1) : ((y % 4 < 2) ? 1 : -1);
                    float weave = basket * 0.012f + (Hash01(x, y, 307) - 0.5f) * 0.022f;

                    float r;
                    float g;
                    float b;

                    if (borderDist < 16)
                    {
                        // Outer stitched midnight binding
                        r = 0.105f + weave * 0.6f;
                        g = 0.125f + weave * 0.6f;
                        b = 0.172f + weave * 0.6f;
                    }
                    else if (borderDist >= 26 && borderDist < 34)
                    {
                        // Primary warm champagne accent frame line
                        r = 0.44f + weave * 0.7f;
                        g = 0.36f + weave * 0.7f;
                        b = 0.25f + weave * 0.7f;
                    }
                    else if (borderDist >= 42 && borderDist < 47)
                    {
                        // Secondary subtle cyan architectural hairline
                        r = 0.20f + weave * 0.6f;
                        g = 0.38f + weave * 0.6f;
                        b = 0.48f + weave * 0.6f;
                    }
                    else
                    {
                        // Deep midnight-slate heathered woven body with soft radial richness
                        float nx = (x - half) / half;
                        float ny = (y - half) / half;
                        float centerWarmth = Mathf.Clamp01(1f - Mathf.Sqrt(nx * nx + ny * ny) * 0.45f) * 0.025f;
                        r = 0.138f + centerWarmth + weave;
                        g = 0.165f + centerWarmth + weave;
                        b = 0.222f + centerWarmth * 1.1f + weave;
                    }

                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateUpholsteryPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                float v = y / (float)size;
                for (int x = 0; x < size; x++)
                {
                    float u = x / (float)size;
                    int twill = ((x + y * 2) % 6 < 3) ? 1 : -1;
                    float thread = twill * 0.011f
                        + Mathf.Sin(twoPi * u * 32f) * 0.006f
                        + Mathf.Sin(twoPi * v * 32f) * 0.006f;
                    float heather = (Hash01(x / 2, y / 2, 409) - 0.5f) * 0.024f;
                    float grain = (Hash01(x, y, 421) - 0.5f) * 0.016f;

                    float r = 0.195f + thread + heather + grain;
                    float g = 0.215f + thread + heather + grain;
                    float b = 0.262f + thread + heather * 1.05f + grain;

                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateCabinWoodFloorPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            const int plankRows = 8;
            int plankH = size / plankRows;
            int plankW = size / 2;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int row = y / plankH;
                int ly = y % plankH;
                int xOffset = ((row * 167) % plankW);

                for (int x = 0; x < size; x++)
                {
                    int sx = (x + xOffset) % size;
                    int col = sx / plankW;
                    int lx = sx % plankW;

                    bool isSeam = ly < 2 || ly >= plankH - 1 || lx < 2 || lx >= plankW - 1;
                    bool isBevel = !isSeam && (ly == 2 || ly == 3);
                    float micro = (Hash01(x, y, 509) - 0.5f) * 0.020f;

                    if (isSeam)
                    {
                        float sShade = 0.085f + micro * 0.4f;
                        pixels[y * size + x] = ToColor32(sShade * 1.15f, sShade * 0.78f, sShade * 0.48f);
                        continue;
                    }

                    int plankId = row * 11 + col * 3;
                    float plankTone = (Hash01(plankId, 17, 613) - 0.5f) * 0.085f;
                    float normY = ly / (float)plankH;
                    float u = sx / (float)plankW;
                    float grain = Mathf.Sin(normY * 22f + plankId * 1.7f + Mathf.Sin(twoPi * u * 1.5f + plankId) * 1.6f) * 0.032f
                        + Mathf.Sin(normY * 54f + twoPi * u * 2.0f + plankId * 0.9f) * 0.014f;
                    float streak = (Hash01(x / 6, y, 701) - 0.5f) * 0.024f;
                    float bevelGlow = isBevel ? 0.026f : 0f;

                    float r = 0.49f + plankTone + grain + streak + micro + bevelGlow;
                    float g = 0.31f + plankTone * 0.78f + grain * 0.72f + streak * 0.72f + micro * 0.7f + bevelGlow;
                    float b = 0.17f + plankTone * 0.50f + grain * 0.45f + streak * 0.45f + micro * 0.5f + bevelGlow * 0.7f;
                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateCabinStonePixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            const int courses = 8;
            int rowH = size / courses;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int row = y / rowH;
                int ly = y % rowH;
                int blockW = (row % 2 == 0) ? (size / 4) : (size / 3);
                int xOff = ((row * 97) % size);

                for (int x = 0; x < size; x++)
                {
                    int sx = (x + xOff) % size;
                    int col = sx / blockW;
                    int lx = sx % blockW;

                    float edgeJitter = Mathf.Sin(twoPi * (x / (float)size) * 12f + row) * 1.2f;
                    bool mortar = ly < 3 || ly >= rowH - 2 || lx < 3 || lx >= blockW - 2;
                    float micro = (Hash01(x, y, 821) - 0.5f) * 0.028f;

                    if (mortar)
                    {
                        float m = 0.135f + micro * 0.6f;
                        pixels[y * size + x] = ToColor32(m * 1.04f, m * 0.99f, m * 0.92f);
                        continue;
                    }

                    bool edgeHighlight = ly == 3 || lx == 3;
                    bool edgeShadow = ly == rowH - 3 || lx == blockW - 3;
                    float stoneTint = (Hash01(col * 19 + row * 7, row * 23, 911) - 0.5f) * 0.09f;
                    float mineral = Mathf.Sin(twoPi * (x / (float)size) * 5f + edgeJitter * 0.4f) * 0.015f
                        + Mathf.Cos(twoPi * (y / (float)size) * 7f) * 0.012f;
                    float bevel = edgeHighlight ? 0.030f : (edgeShadow ? -0.025f : 0f);

                    float r = 0.30f + stoneTint + mineral + micro + bevel;
                    float g = 0.285f + stoneTint * 0.94f + mineral + micro + bevel;
                    float b = 0.265f + stoneTint * 0.88f + mineral + micro + bevel;
                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateCinemaCarpetPixels(int size)
        {
            Color32[] pixels = new Color32[size * size];
            int cell = size / 4;

            for (int y = 0; y < size; y++)
            {
                int ly = y % cell;
                float cy = (ly / (float)cell) - 0.5f;
                for (int x = 0; x < size; x++)
                {
                    int lx = x % cell;
                    float cx = (lx / (float)cell) - 0.5f;

                    float pile = (Hash01(x, y, 991) - 0.5f) * 0.026f;
                    float weave = ((x + y) % 4 < 2 ? 0.008f : -0.008f);
                    float diamond = Mathf.Abs(cx) + Mathf.Abs(cy);
                    bool goldLine = Mathf.Abs(diamond - 0.44f) < 0.030f;
                    bool darkChevron = Mathf.Abs(diamond - 0.22f) < 0.028f;

                    float r = 0.205f + pile + weave;
                    float g = 0.048f + pile * 0.4f + weave * 0.5f;
                    float b = 0.072f + pile * 0.5f + weave * 0.5f;

                    if (goldLine)
                    {
                        r = 0.38f + pile * 0.5f;
                        g = 0.25f + pile * 0.4f;
                        b = 0.13f + pile * 0.3f;
                    }
                    else if (darkChevron)
                    {
                        r *= 0.72f;
                        g *= 0.72f;
                        b *= 0.72f;
                    }

                    pixels[y * size + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Color32[] GenerateNormalMapFromHeights(float[] heights, int size, float strength)
        {
            Color32[] normals = new Color32[size * size];
            for (int y = 0; y < size; y++)
            {
                int ym = (y - 1 + size) % size;
                int yp = (y + 1) % size;
                for (int x = 0; x < size; x++)
                {
                    int xm = (x - 1 + size) % size;
                    int xp = (x + 1) % size;
                    float hL = heights[y * size + xm];
                    float hR = heights[y * size + xp];
                    float hD = heights[ym * size + x];
                    float hU = heights[yp * size + x];
                    float dx = (hR - hL) * strength;
                    float dy = (hU - hD) * strength;
                    Vector3 n = new Vector3(-dx, -dy, 1.0f).normalized;
                    normals[y * size + x] = ToColor32(n.x * 0.5f + 0.5f, n.y * 0.5f + 0.5f, n.z * 0.5f + 0.5f);
                }
            }
            return normals;
        }

        private static float[] GenerateCabinWoodFloorHeights(int size)
        {
            float[] heights = new float[size * size];
            const int plankRows = 8;
            int plankH = size / plankRows;
            int plankW = size / 2;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int row = y / plankH;
                int ly = y % plankH;
                int xOffset = (row * 167) % plankW;
                for (int x = 0; x < size; x++)
                {
                    int sx = (x + xOffset) % size;
                    int col = sx / plankW;
                    int lx = sx % plankW;
                    bool isSeam = ly < 2 || ly >= plankH - 1 || lx < 2 || lx >= plankW - 1;
                    if (isSeam)
                    {
                        heights[y * size + x] = 0.08f;
                        continue;
                    }
                    int plankId = row * 11 + col * 3;
                    float normY = ly / (float)plankH;
                    float u = sx / (float)plankW;
                    float bevelEdge = Mathf.Min(Mathf.Min(ly - 2, plankH - 2 - ly), Mathf.Min(lx - 2, plankW - 2 - lx));
                    float bevel = Mathf.Clamp01(bevelEdge / 3.0f) * 0.25f;
                    float grain = Mathf.Sin(normY * 22f + plankId * 1.7f + Mathf.Sin(twoPi * u * 1.5f + plankId) * 1.6f) * 0.09f
                        + Mathf.Sin(normY * 54f + twoPi * u * 2.0f + plankId * 0.9f) * 0.04f;
                    float micro = (Hash01(x, y, 509) - 0.5f) * 0.05f;
                    heights[y * size + x] = 0.55f + bevel + grain + micro;
                }
            }
            return heights;
        }

        private static float[] GenerateCabinStoneHeights(int size)
        {
            float[] heights = new float[size * size];
            const int courses = 8;
            int rowH = size / courses;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int row = y / rowH;
                int ly = y % rowH;
                int blockW = (row % 2 == 0) ? (size / 4) : (size / 3);
                int xOff = (row * 97) % size;
                for (int x = 0; x < size; x++)
                {
                    int sx = (x + xOff) % size;
                    int col = sx / blockW;
                    int lx = sx % blockW;
                    bool mortar = ly < 3 || ly >= rowH - 2 || lx < 3 || lx >= blockW - 2;
                    if (mortar)
                    {
                        heights[y * size + x] = 0.12f + (Hash01(x, y, 821) - 0.5f) * 0.04f;
                        continue;
                    }
                    float edgeDist = Mathf.Min(Mathf.Min(ly - 3, rowH - 3 - ly), Mathf.Min(lx - 3, blockW - 3 - lx));
                    float pillow = Mathf.Clamp01(edgeDist / 6.0f) * 0.34f;
                    float blockHeight = (Hash01(col * 19 + row * 7, row * 23, 911) - 0.5f) * 0.14f;
                    float mineral = Mathf.Sin(twoPi * (x / (float)size) * 5f + row) * 0.05f
                        + Mathf.Cos(twoPi * (y / (float)size) * 7f) * 0.04f;
                    float micro = (Hash01(x, y, 821) - 0.5f) * 0.08f;
                    heights[y * size + x] = 0.48f + pillow + blockHeight + mineral + micro;
                }
            }
            return heights;
        }

        private static float[] GenerateCinemaCarpetHeights(int size)
        {
            float[] heights = new float[size * size];
            int cell = size / 4;
            for (int y = 0; y < size; y++)
            {
                int ly = y % cell;
                float cy = (ly / (float)cell) - 0.5f;
                for (int x = 0; x < size; x++)
                {
                    int lx = x % cell;
                    float cx = (lx / (float)cell) - 0.5f;
                    float diamond = Mathf.Abs(cx) + Mathf.Abs(cy);
                    float weave = ((x + y) % 4 < 2 ? 0.06f : -0.06f);
                    float pile = (Hash01(x, y, 991) - 0.5f) * 0.12f;
                    float ridge = Mathf.Abs(diamond - 0.44f) < 0.030f ? 0.14f : (Mathf.Abs(diamond - 0.22f) < 0.028f ? -0.10f : 0f);
                    heights[y * size + x] = 0.50f + weave + pile + ridge;
                }
            }
            return heights;
        }

        private static float[] GenerateSlateFloorHeights(int size)
        {
            float[] heights = new float[size * size];
            int tileH = size / 2;
            int tileW = size / 2;
            float twoPi = Mathf.PI * 2f;

            for (int y = 0; y < size; y++)
            {
                int row = y / tileH;
                int localY = y % tileH;
                int xOffset = (row % 2 == 1) ? (tileW / 2) : 0;
                for (int x = 0; x < size; x++)
                {
                    int shiftedX = (x + xOffset) % size;
                    int col = shiftedX / tileW;
                    int localX = shiftedX % tileW;
                    bool isGrout = localX < 3 || localX >= tileW - 2 || localY < 3 || localY >= tileH - 2;
                    if (isGrout)
                    {
                        heights[y * size + x] = 0.10f;
                        continue;
                    }
                    float edgeDist = Mathf.Min(Mathf.Min(localX - 3, tileW - 3 - localX), Mathf.Min(localY - 3, tileH - 3 - localY));
                    float bevel = Mathf.Clamp01(edgeDist / 4.0f) * 0.24f;
                    float tileStep = (Hash01(col + row * 7, row * 13, 37) - 0.5f) * 0.08f;
                    float u = x / (float)size;
                    float v = y / (float)size;
                    float vein = Mathf.Sin(twoPi * (u * 2f + v * 1f) + Mathf.Sin(twoPi * v * 3f) * 0.6f) * 0.04f;
                    float grain = (Hash01(x, y, 11) - 0.5f) * 0.05f;
                    heights[y * size + x] = 0.54f + bevel + tileStep + vein + grain;
                }
            }
            return heights;
        }

        private static Color32[] GenerateCabinForestNightPixels(int width, int height)
        {
            Color32[] pixels = new Color32[width * height];
            float moonX = 0.74f;
            float moonY = 0.78f;

            for (int y = 0; y < height; y++)
            {
                float v = y / (float)(height - 1);
                for (int x = 0; x < width; x++)
                {
                    float u = x / (float)(width - 1);

                    // Deep indigo zenith fading to moonlit sapphire-teal horizon mist
                    float skyT = Mathf.Pow(Mathf.Clamp01(v), 0.75f);
                    float r = Mathf.Lerp(0.085f, 0.022f, skyT);
                    float g = Mathf.Lerp(0.145f, 0.040f, skyT);
                    float b = Mathf.Lerp(0.275f, 0.115f, skyT);

                    // Soft alpine aurora / horizon mist ribbon
                    float mistBand = Mathf.Exp(-Mathf.Pow((v - 0.34f) * 5.2f, 2f));
                    float auroraWave = 0.5f + 0.5f * Mathf.Sin(u * 12f + Mathf.Cos(u * 5f) * 1.4f);
                    r += mistBand * 0.028f;
                    g += mistBand * (0.065f + 0.030f * auroraWave);
                    b += mistBand * (0.095f + 0.045f * auroraWave);

                    // Full moon + warm silver atmospheric halo
                    float mdx = (u - moonX) * (width / (float)height);
                    float mdy = v - moonY;
                    float moonDist = Mathf.Sqrt(mdx * mdx + mdy * mdy);
                    float halo = Mathf.Exp(-moonDist * 4.8f) * 0.38f + Mathf.Exp(-moonDist * 16.0f) * 0.55f;
                    r += halo * 0.85f;
                    g += halo * 0.90f;
                    b += halo * 1.05f;
                    if (moonDist < 0.048f)
                    {
                        float disc = Mathf.SmoothStep(0.048f, 0.038f, moonDist);
                        float crater = 0.92f + 0.08f * Mathf.Sin(mdx * 120f) * Mathf.Cos(mdy * 120f);
                        r = Mathf.Lerp(r, 0.98f * crater, disc);
                        g = Mathf.Lerp(g, 0.96f * crater, disc);
                        b = Mathf.Lerp(b, 0.90f * crater, disc);
                    }

                    // Twinkling starfield in upper sky
                    if (v > 0.32f && moonDist > 0.055f)
                    {
                        float starRand = Hash01(x / 2, y / 2, 1337);
                        if (starRand > 0.992f)
                        {
                            float twinkle = ((starRand - 0.992f) / 0.008f);
                            float starBright = (0.45f + 0.55f * twinkle) * Mathf.SmoothStep(0.32f, 0.58f, v);
                            r += starBright * 0.88f;
                            g += starBright * 0.94f;
                            b += starBright * 1.05f;
                        }
                    }

                    // Distant moonlit alpine mountain ridge
                    float ridgeH = 0.31f + 0.08f * Mathf.Sin(u * 9.5f + 0.6f) + 0.045f * Mathf.Abs(Mathf.Sin(u * 23f - 1.1f)) + 0.02f * Mathf.Cos(u * 41f);
                    if (v < ridgeH)
                    {
                        float ridgeDepth = Mathf.Clamp01((ridgeH - v) * 28f);
                        float rim = Mathf.Exp(-(ridgeH - v) * 95f) * 0.16f;
                        r = Mathf.Lerp(r, 0.032f + rim * 0.6f, ridgeDepth);
                        g = Mathf.Lerp(g, 0.058f + rim * 0.8f, ridgeDepth);
                        b = Mathf.Lerp(b, 0.118f + rim * 1.1f, ridgeDepth);
                    }

                    // Midground & Foreground Alpine Pine Tree Silhouettes (28 deterministic pines)
                    bool inPine = false;
                    float pineRim = 0f;
                    for (int p = 0; p < 28; p++)
                    {
                        float treeU = (p + 0.5f) / 28f + (Hash01(p, 7, 401) - 0.5f) * 0.025f;
                        float treeH = 0.24f + Hash01(p, 19, 409) * 0.24f;
                        float treeW = 0.030f + Hash01(p, 31, 419) * 0.022f;
                        float du = Mathf.Abs(u - treeU);
                        if (du < treeW && v < treeH)
                        {
                            float relY = v / treeH;
                            // Tiered spruce silhouette (4 layered boughs)
                            float boughMod = 0.72f + 0.28f * Mathf.Repeat((1f - relY) * 4.5f, 1f);
                            float maxHalfW = treeW * (1f - relY * 0.92f) * boughMod;
                            if (du <= maxHalfW)
                            {
                                inPine = true;
                                if (du > maxHalfW * 0.78f && u > treeU * 0.98f)
                                {
                                    pineRim = Mathf.Max(pineRim, 0.045f);
                                }
                            }
                        }
                    }

                    if (inPine || v < 0.075f)
                    {
                        float snowFloor = v < 0.075f ? Mathf.SmoothStep(0.075f, 0.01f, v) * 0.05f : 0f;
                        r = 0.014f + pineRim * 0.5f + snowFloor;
                        g = 0.030f + pineRim * 0.8f + snowFloor * 1.2f;
                        b = 0.056f + pineRim * 1.1f + snowFloor * 1.6f;
                    }

                    pixels[y * width + x] = ToColor32(r, g, b);
                }
            }
            return pixels;
        }

        private static Material CreateMaterial(string fileName, Color color, float metallic, float smoothness)
        {
            return CreateTexturedMaterial(fileName, color, metallic, smoothness, null, Vector2.one);
        }

        private static Material CreateTexturedMaterial(
            string fileName,
            Color color,
            float metallic,
            float smoothness,
            Texture2D mainTex,
            Vector2 tiling,
            Texture2D bumpMap = null,
            float bumpScale = 1.0f)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("Standard") ?? Shader.Find("Mobile/Diffuse");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;

            if (isNew)
            {
                mat = new Material(shader);
            }
            else if (shader != null && mat.shader != shader)
            {
                mat.shader = shader;
            }

            float safeMetallic = Mathf.Clamp(metallic, 0.05f, 0.28f);
            mat.color = color;
            if (mat.HasProperty("_MainTex"))
            {
                mat.SetTexture("_MainTex", mainTex);
                mat.SetTextureScale("_MainTex", tiling);
                mat.SetTextureOffset("_MainTex", Vector2.zero);
            }
            if (bumpMap != null && mat.HasProperty("_BumpMap"))
            {
                mat.SetTexture("_BumpMap", bumpMap);
                mat.SetTextureScale("_BumpMap", tiling);
                mat.SetTextureOffset("_BumpMap", Vector2.zero);
                if (mat.HasProperty("_BumpScale")) mat.SetFloat("_BumpScale", bumpScale);
                mat.EnableKeyword("_NORMALMAP");
            }
            else
            {
                mat.DisableKeyword("_NORMALMAP");
                if (mat.HasProperty("_BumpMap")) mat.SetTexture("_BumpMap", null);
            }
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", safeMetallic);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);
            mat.DisableKeyword("_EMISSION");
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", Color.black);

            if (isNew)
            {
                AssetDatabase.CreateAsset(mat, path);
            }
            else
            {
                EditorUtility.SetDirty(mat);
            }
            return mat;
        }

        private static Material CreateFireplaceShaderMaterial(string fileName)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("VRVideoTestWorld/Fireplace") ?? Shader.Find("Unlit/Color");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;
            if (isNew) mat = new Material(shader);
            else if (shader != null && mat.shader != shader) mat.shader = shader;

            if (mat.HasProperty("_ColorHot")) mat.SetColor("_ColorHot", new Color(1.0f, 0.94f, 0.62f, 1.0f));
            if (mat.HasProperty("_ColorEmber")) mat.SetColor("_ColorEmber", new Color(1.0f, 0.36f, 0.05f, 1.0f));
            if (mat.HasProperty("_ColorDark")) mat.SetColor("_ColorDark", new Color(0.09f, 0.025f, 0.012f, 1.0f));
            if (mat.HasProperty("_Intensity")) mat.SetFloat("_Intensity", 2.0f);
            if (mat.HasProperty("_Speed")) mat.SetFloat("_Speed", 1.25f);
            if (mat.HasProperty("_Scale")) mat.SetFloat("_Scale", 7.5f);

            if (isNew) AssetDatabase.CreateAsset(mat, path);
            else EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateMirrorballShaderMaterial(string fileName)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("VRVideoTestWorld/Mirrorball") ?? Shader.Find("Standard");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;
            if (isNew) mat = new Material(shader);
            else if (shader != null && mat.shader != shader) mat.shader = shader;

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.07f, 0.09f, 0.14f, 1.0f));
            if (mat.HasProperty("_GroutColor")) mat.SetColor("_GroutColor", new Color(0.015f, 0.018f, 0.025f, 1.0f));
            if (mat.HasProperty("_ColorA")) mat.SetColor("_ColorA", new Color(0.0f, 0.90f, 1.0f, 1.0f));
            if (mat.HasProperty("_ColorB")) mat.SetColor("_ColorB", new Color(1.0f, 0.14f, 0.70f, 1.0f));
            if (mat.HasProperty("_ColorWarm")) mat.SetColor("_ColorWarm", new Color(1.0f, 0.94f, 0.84f, 1.0f));
            if (mat.HasProperty("_FacetRows")) mat.SetFloat("_FacetRows", 20f);
            if (mat.HasProperty("_GroutWidth")) mat.SetFloat("_GroutWidth", 0.085f);
            if (mat.HasProperty("_RotationSpeed")) mat.SetFloat("_RotationSpeed", 0.42f);
            if (mat.HasProperty("_GlintSharpness")) mat.SetFloat("_GlintSharpness", 36f);
            if (mat.HasProperty("_Intensity")) mat.SetFloat("_Intensity", 1.85f);
            if (mat.HasProperty("_UseAudioLinkTheme")) mat.SetFloat("_UseAudioLinkTheme", 1.0f);

            if (isNew) AssetDatabase.CreateAsset(mat, path);
            else EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateFloorHazeShaderMaterial(string fileName)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("VRVideoTestWorld/FloorHaze") ?? Shader.Find("Unlit/Color");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;
            if (isNew) mat = new Material(shader);
            else if (shader != null && mat.shader != shader) mat.shader = shader;

            if (mat.HasProperty("_ColorA")) mat.SetColor("_ColorA", new Color(0.0f, 0.86f, 1.0f, 1.0f));
            if (mat.HasProperty("_ColorB")) mat.SetColor("_ColorB", new Color(1.0f, 0.14f, 0.68f, 1.0f));
            if (mat.HasProperty("_Opacity")) mat.SetFloat("_Opacity", 0.24f);
            if (mat.HasProperty("_Speed")) mat.SetFloat("_Speed", 0.28f);
            if (mat.HasProperty("_Scale")) mat.SetFloat("_Scale", 3.6f);
            if (mat.HasProperty("_EdgeSoftness")) mat.SetFloat("_EdgeSoftness", 1.6f);
            if (mat.HasProperty("_UseAudioLinkTheme")) mat.SetFloat("_UseAudioLinkTheme", 1.0f);

            if (isNew) AssetDatabase.CreateAsset(mat, path);
            else EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateEmissiveMaterial(string fileName, Color color)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("Unlit/Color") ?? Shader.Find("Standard");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;

            if (isNew)
            {
                mat = new Material(shader);
            }
            else if (shader != null && mat.shader != shader)
            {
                mat.shader = shader;
            }

            mat.color = color;

            if (isNew)
            {
                AssetDatabase.CreateAsset(mat, path);
            }
            else
            {
                EditorUtility.SetDirty(mat);
            }
            return mat;
        }

        private static Material CreateAmbilightMaterial(string fileName)
        {
            string path = MaterialsDir + "/" + fileName;
            Shader shader = Shader.Find("VRVideo/Ambilight") ?? Shader.Find("Unlit/Color");
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;

            if (isNew)
            {
                mat = new Material(shader);
            }
            else if (shader != null && mat.shader != shader)
            {
                mat.shader = shader;
            }

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.05f, 0.08f, 0.135f, 1f));
            if (mat.HasProperty("_AmbilightIntensity")) mat.SetFloat("_AmbilightIntensity", 0.90f);
            if (mat.HasProperty("_EdgeFalloff")) mat.SetFloat("_EdgeFalloff", 0.65f);

            if (isNew)
            {
                AssetDatabase.CreateAsset(mat, path);
            }
            else
            {
                EditorUtility.SetDirty(mat);
            }
            return mat;
        }

        // ------------------------------------------------------------------
        // Architectural Hall, Ceiling, Alcoves, Stage, Console & Lounge
        // ------------------------------------------------------------------

        private static void BuildArchitecturalHallShell(Transform env, MaterialPalette mat)
        {
            GameObject shell = new GameObject("ArchitecturalShell");
            shell.transform.SetParent(env, false);

            // Center Hall: True Cozy Alpine Chalet Cabin Lounge (25.00m wide x 26.10m deep x 7.20m high)
            // 0.000m coplanar overlap with Cinema, Disco, or Rear Expo tunnels:
            // Floor strictly spans X = [-12.500, +12.500], Z = [-12.500, +13.600]!
            CreateBox(shell.transform, "Floor", new Vector3(0f, -0.25f, 0.55f), new Vector3(25.00f, 0.50f, 26.10f), mat.CabinWoodFloor, Vector3.zero, true, false);
            CreateBox(shell.transform, "Ceiling", new Vector3(0f, 7.45f, 0.675f), new Vector3(26.00f, 0.50f, 26.35f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(shell.transform, "FrontWall", new Vector3(0f, 3.60f, 13.60f), new Vector3(26.00f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);

            // BackWall (Z = [-13.000, -12.500]) split cleanly around Rear Creator Expo Portal (X = [-2.200, +2.200], Y = [0.000, 3.800])
            CreateBox(shell.transform, "BackWall_Left", new Vector3(-7.75f, 3.60f, -12.75f), new Vector3(10.50f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "BackWall_Header", new Vector3(0f, 5.75f, -12.75f), new Vector3(5.00f, 2.90f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "BackWall_Right", new Vector3(7.75f, 3.60f, -12.75f), new Vector3(10.50f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);

            // LeftWall (X = [-13.000, -12.500]) split cleanly around Left Cinema Portal (Z = [-11.700, -7.900], Y = [0.000, 3.800])
            CreateBox(shell.transform, "LeftWall_Back", new Vector3(-12.75f, 3.60f, -12.25f), new Vector3(0.50f, 7.20f, 0.50f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "LeftWall_Header", new Vector3(-12.75f, 5.75f, -9.80f), new Vector3(0.50f, 2.90f, 4.40f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "LeftWall_Front", new Vector3(-12.75f, 3.60f, 2.875f), new Vector3(0.50f, 7.20f, 20.95f), mat.WallAcousticLong, Vector3.zero, true, false);

            // RightWall (X = [+12.500, +13.000]) exact mirror around Right Disco Portal
            CreateBox(shell.transform, "RightWall_Back", new Vector3(12.75f, 3.60f, -12.25f), new Vector3(0.50f, 7.20f, 0.50f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "RightWall_Header", new Vector3(12.75f, 5.75f, -9.80f), new Vector3(0.50f, 2.90f, 4.40f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "RightWall_Front", new Vector3(12.75f, 3.60f, 2.875f), new Vector3(0.50f, 7.20f, 20.95f), mat.WallAcousticLong, Vector3.zero, true, false);

            // Warm walnut/cedar perimeter baseboards split cleanly strictly OUTSIDE all 3 portal jambs
            CreateBox(shell.transform, "BaseboardFront", new Vector3(0f, 0.09f, 13.31f), new Vector3(25.00f, 0.18f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardBack_Left", new Vector3(-7.48f, 0.09f, -12.46f), new Vector3(10.04f, 0.18f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardBack_Right", new Vector3(7.48f, 0.09f, -12.46f), new Vector3(10.04f, 0.18f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardLeft_Back", new Vector3(-12.46f, 0.09f, -12.21f), new Vector3(0.08f, 0.18f, 0.50f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardLeft_Front", new Vector3(-12.46f, 0.09f, 2.815f), new Vector3(0.08f, 0.18f, 20.91f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardRight_Back", new Vector3(12.46f, 0.09f, -12.21f), new Vector3(0.08f, 0.18f, 0.50f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardRight_Front", new Vector3(12.46f, 0.09f, 2.815f), new Vector3(0.08f, 0.18f, 20.91f), mat.WalnutTrim, Vector3.zero, false, false);

            // Warm walnut lower chalet wainscoting along rear cabin wall (clear of Rear Portal at X = [-2.50, +2.50])
            CreateBox(shell.transform, "CabinRearWainscotLeft", new Vector3(-7.48f, 0.62f, -12.46f), new Vector3(9.96f, 0.90f, 0.06f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(shell.transform, "CabinRearWainscotCapL", new Vector3(-7.48f, 1.09f, -12.44f), new Vector3(10.00f, 0.05f, 0.10f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "CabinRearWainscotRight", new Vector3(7.48f, 0.62f, -12.47f), new Vector3(9.96f, 0.90f, 0.04f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(shell.transform, "CabinRearWainscotCapR", new Vector3(7.48f, 1.09f, -12.45f), new Vector3(10.00f, 0.05f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);

            // Warm walnut crown molding + cozy warm-gold LED cove strips around entire cabin
            CreateBox(shell.transform, "CrownFront", new Vector3(0f, 7.07f, 13.24f), new Vector3(25.00f, 0.26f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "CrownBack", new Vector3(0f, 7.07f, -12.39f), new Vector3(25.00f, 0.26f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "CrownLeft", new Vector3(-12.39f, 7.07f, 0.425f), new Vector3(0.22f, 0.26f, 25.41f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "CrownRight", new Vector3(12.39f, 7.07f, 0.425f), new Vector3(0.22f, 0.26f, 25.41f), mat.WalnutTrim, Vector3.zero, false, false);

            CreateBox(shell.transform, "CoveLedFront", new Vector3(0f, 6.91f, 13.26f), new Vector3(24.60f, 0.045f, 0.06f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(shell.transform, "CoveLedBack", new Vector3(0f, 6.91f, -12.41f), new Vector3(24.60f, 0.045f, 0.06f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(shell.transform, "CoveLedLeft", new Vector3(-12.41f, 6.91f, 0.425f), new Vector3(0.06f, 0.045f, 25.35f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(shell.transform, "CoveLedRight", new Vector3(12.41f, 6.91f, 0.425f), new Vector3(0.06f, 0.045f, 25.35f), mat.LedWarmGold, Vector3.zero, false, false);

            // Warm brass promenade inlay strips guiding from Spawn straight to Control Deck AND stopping cleanly at X = +-12.35 before tunnel saddles
            CreateBox(shell.transform, "AisleInlayLeft", new Vector3(-1.85f, 0.004f, -8.50f), new Vector3(0.04f, 0.008f, 5.20f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(shell.transform, "AisleInlayRight", new Vector3(1.85f, 0.004f, -8.50f), new Vector3(0.04f, 0.008f, 5.20f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(shell.transform, "PortalWalkGuideLeft", new Vector3(-7.40f, 0.004f, -9.80f), new Vector3(9.90f, 0.008f, 0.05f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(shell.transform, "PortalWalkGuideRight", new Vector3(7.40f, 0.004f, -9.80f), new Vector3(9.90f, 0.008f, 0.05f), mat.LedCyan, Vector3.zero, false, false);
        }

        private static void BuildCeilingArchitecture(Transform env, MaterialPalette mat)
        {
            GameObject ceilingRoot = new GameObject("CofferedCeiling");
            ceilingRoot.transform.SetParent(env, false);

            // Heavy cedar/walnut transverse timber ceiling beams every 4m along Z
            float[] beamZ = new float[] { -11.5f, -7.5f, -3.5f, 0.5f, 4.5f, 8.5f, 12.0f };
            for (int i = 0; i < beamZ.Length; i++)
            {
                CreateBox(ceilingRoot.transform, "CeilingBeamZ_" + i, new Vector3(0f, 6.98f, beamZ[i]), new Vector3(24.9f, 0.42f, 0.34f), mat.WalnutTrim, Vector3.zero, false, false);
                CreateBox(ceilingRoot.transform, "CeilingBeamBrassPlateL_" + i, new Vector3(-6.2f, 6.96f, beamZ[i]), new Vector3(0.42f, 0.44f, 0.38f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(ceilingRoot.transform, "CeilingBeamBrassPlateR_" + i, new Vector3(6.2f, 6.96f, beamZ[i]), new Vector3(0.42f, 0.44f, 0.38f), mat.Gunmetal, Vector3.zero, false, false);
            }

            // 2 heavy longitudinal cedar girders framing central cabin nave (Y=[6.74, 7.18] -- zero coplanar beam intersections!)
            CreateBox(ceilingRoot.transform, "CeilingBeamLongLeft", new Vector3(-6.2f, 6.96f, 0.45f), new Vector3(0.36f, 0.44f, 25.5f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(ceilingRoot.transform, "CeilingBeamLongRight", new Vector3(6.2f, 6.96f, 0.45f), new Vector3(0.36f, 0.44f, 25.5f), mat.WalnutTrim, Vector3.zero, false, false);

            // Suspended warm walnut acoustic ceiling rafters inside central bays + warm recessed ceiling light panels in side coffers
            float[] bayCenters = new float[] { -9.5f, -5.5f, -1.5f, 2.5f, 6.5f };
            for (int b = 0; b < bayCenters.Length; b++)
            {
                float cz = bayCenters[b];
                for (int s = -2; s <= 2; s++)
                {
                    float sz = cz + s * 0.56f;
                    CreateBox(ceilingRoot.transform, "WalnutBaffle_" + b + "_" + (s + 2), new Vector3(0f, 6.76f, sz), new Vector3(9.8f, 0.22f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
                }

                // Side aisle recessed warm architectural ceiling light panels
                CreateCeilingLightPanel(ceilingRoot.transform, "CeilingPanelLeft_" + b, new Vector3(-9.3f, 7.15f, cz), mat);
                CreateCeilingLightPanel(ceilingRoot.transform, "CeilingPanelRight_" + b, new Vector3(9.3f, 7.15f, cz), mat);
            }

            // Stage overhead warm timber trim & golden accent bar over Cabin main screen
            CreateBox(ceilingRoot.transform, "StageCeilingTrim", new Vector3(0f, 6.96f, 10.25f), new Vector3(11.6f, 0.14f, 0.36f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(ceilingRoot.transform, "StageCeilingLed", new Vector3(0f, 6.88f, 10.25f), new Vector3(11.0f, 0.03f, 0.10f), mat.LedWarmGold, Vector3.zero, false, false);
        }

        private static void CreateCeilingLightPanel(Transform parent, string name, Vector3 pos, MaterialPalette mat)
        {
            GameObject root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.localPosition = pos;
            CreateBox(root.transform, "Frame", Vector3.zero, new Vector3(1.38f, 0.06f, 2.38f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(root.transform, "Diffuser", new Vector3(0f, -0.025f, 0f), new Vector3(1.20f, 0.03f, 2.20f), mat.LedWarmGold, Vector3.zero, false, false);
        }

        private static void BuildWallAlcovesAndPilasters(Transform env, MaterialPalette mat)
        {
            GameObject alcovesRoot = new GameObject("CabinChaletWallsAndWindows");
            alcovesRoot.transform.SetParent(env, false);

            // Structural walnut-clad pilasters along Left & Right walls framing the 3 chalet window bays + end wings
            // Pilaster_0 (-12.25) and Pilaster_1 (-7.3) frame the Portal openings at Z = -11.70..-7.90 cleanly!
            float[] pilasterZ = new float[] { -12.25f, -7.3f, -2.3f, 2.7f, 7.6f, 12.6f };
            for (int i = 0; i < pilasterZ.Length; i++)
            {
                CreateBox(alcovesRoot.transform, "LeftPilaster_" + i, new Vector3(-12.36f, 3.56f, pilasterZ[i]), new Vector3(0.28f, 6.76f, 0.28f), mat.WalnutTrim, Vector3.zero, true, false);
                CreateBox(alcovesRoot.transform, "RightPilaster_" + i, new Vector3(12.36f, 3.56f, pilasterZ[i]), new Vector3(0.28f, 6.76f, 0.28f), mat.WalnutTrim, Vector3.zero, true, false);
            }

            // Warm glowing Chalet Wall Lanterns mounted on the interior pilasters between panoramic windows
            float[] lanternZ = new float[] { -7.3f, -2.3f, 2.7f, 7.6f };
            for (int i = 0; i < lanternZ.Length; i++)
            {
                BuildCabinWallLantern(alcovesRoot.transform, "LeftChaletLantern_" + i, new Vector3(-12.16f, 2.85f, lanternZ[i]), -90f, mat);
                BuildCabinWallLantern(alcovesRoot.transform, "RightChaletLantern_" + i, new Vector3(12.16f, 2.85f, lanternZ[i]), 90f, mat);
            }

            // 6 Large Framed Panoramic Night-Forest Windows (Tex_CabinForestNight.png) + Warm Vertical Wood Paneling:
            // Left Wall: 3 windows at Z = -4.8, +0.2, +5.2
            float[] leftWinZ = new float[] { -4.8f, 0.2f, 5.2f };
            for (int i = 0; i < leftWinZ.Length; i++)
            {
                BuildCabinNightWindowBay(alcovesRoot.transform, "CabinNightWindow_L_" + (i + 1), new Vector3(-12.45f, 0f, leftWinZ[i]), -90f, 4.30f, mat);
            }
            // Right Wall: 2 windows at Z = -4.8, +5.2 (middle bay Z = +0.2 holds the Walnut Cabin Avatar Mirror!),
            // plus 6th panoramic Night-Forest window on the Rear-Right Chalet Wall at (7.80, 0, -12.45) facing +Z!
            BuildCabinNightWindowBay(alcovesRoot.transform, "CabinNightWindow_R_1", new Vector3(12.45f, 0f, -4.8f), 90f, 4.30f, mat);
            BuildCabinNightWindowBay(alcovesRoot.transform, "CabinNightWindow_R_2", new Vector3(12.45f, 0f, 5.2f), 90f, 4.30f, mat);
            BuildCabinNightWindowBay(alcovesRoot.transform, "CabinNightWindow_Rear_6", new Vector3(7.60f, 0f, -12.40f), 180f, 4.30f, mat);

            // Warm vertical wood paneling backing behind CabinAvatarMirror on Right Wall middle bay (Z = +0.2)
            CreateBox(alcovesRoot.transform, "CabinMirrorBayWoodBack", new Vector3(12.46f, 2.42f, 0.20f), new Vector3(0.08f, 4.35f, 4.56f), mat.WoodSlats, Vector3.zero, false, false);

            // Front-left Cozy Cabin Stone Chimney Breast backing behind TW_Cabin_Fireplace.fbx (X = -12.30, Z = 9.95)
            CreateBox(alcovesRoot.transform, "FireplaceChimneyBreast", new Vector3(-12.30f, 3.60f, 9.95f), new Vector3(0.36f, 7.20f, 2.95f), mat.CabinStone, Vector3.zero, true, false);
            CreateBox(alcovesRoot.transform, "FireplaceChimneyTrimL", new Vector3(-12.16f, 3.60f, 8.44f), new Vector3(0.14f, 7.20f, 0.12f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(alcovesRoot.transform, "FireplaceChimneyTrimR", new Vector3(-12.16f, 3.60f, 11.46f), new Vector3(0.14f, 7.20f, 0.12f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(alcovesRoot.transform, "FireplaceChimneyMantelCap", new Vector3(-12.14f, 4.95f, 9.95f), new Vector3(0.20f, 0.18f, 3.10f), mat.WalnutTrim, Vector3.zero, false, false);

            // Rear Cabin Chalet wall pilasters flanking the Rear Creator Expo Portal
            float[] rearPilasterX = new float[] { -7.5f, -2.55f, 2.55f, 7.5f };
            for (int i = 0; i < rearPilasterX.Length; i++)
            {
                CreateBox(alcovesRoot.transform, "RearPilaster_" + i, new Vector3(rearPilasterX[i], 3.56f, -12.36f), new Vector3(0.28f, 6.76f, 0.28f), mat.WalnutTrim, Vector3.zero, true, false);
            }
        }

        private static void BuildCabinNightWindowBay(
            Transform parent,
            string name,
            Vector3 localPos,
            float yRot,
            float width,
            MaterialPalette mat)
        {
            GameObject bay = new GameObject(name);
            bay.transform.SetParent(parent, false);
            bay.transform.localPosition = localPos;
            bay.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            // Lower warm vertical chalet wood paneling below window sill (Y = 0.18..1.22m)
            CreateBox(bay.transform, "LowerWoodPanel", new Vector3(0f, 0.70f, 0f), new Vector3(width + 0.36f, 1.04f, 0.08f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(bay.transform, "UpperWoodHeader", new Vector3(0f, 4.46f, 0f), new Vector3(width + 0.36f, 0.72f, 0.08f), mat.WoodSlats, Vector3.zero, false, false);

            // Panoramic window sill & walnut perimeter frame (window glass spans Y = 1.28..3.98m -> center Y = 2.63m, H = 2.70m)
            const float winY = 2.63f;
            const float winH = 2.70f;
            CreateBox(bay.transform, "WindowSill", new Vector3(0f, 1.24f, -0.06f), new Vector3(width + 0.32f, 0.09f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(bay.transform, "SillBrassEdge", new Vector3(0f, 1.24f, -0.175f), new Vector3(width + 0.28f, 0.024f, 0.02f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(bay.transform, "FrameTop", new Vector3(0f, 4.04f, -0.04f), new Vector3(width + 0.24f, 0.14f, 0.16f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(bay.transform, "FrameLeft", new Vector3(-width * 0.5f - 0.06f, winY, -0.04f), new Vector3(0.14f, winH + 0.14f, 0.16f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(bay.transform, "FrameRight", new Vector3(width * 0.5f + 0.06f, winY, -0.04f), new Vector3(0.14f, winH + 0.14f, 0.16f), mat.WalnutTrim, Vector3.zero, false, false);

            // Recessed glowing Night-Forest Panorama Quad (front faces local -Z into cabin!)
            GameObject glass = GameObject.CreatePrimitive(PrimitiveType.Quad);
            glass.name = "NightForestPanorama";
            glass.transform.SetParent(bay.transform, false);
            glass.transform.localPosition = new Vector3(0f, winY, -0.025f);
            glass.transform.localRotation = Quaternion.identity;
            glass.transform.localScale = new Vector3(width, winH, 1f);
            Collider gCol = glass.GetComponent<Collider>();
            if (gCol != null) UnityEngine.Object.DestroyImmediate(gCol);
            Renderer gr = glass.GetComponent<Renderer>();
            if (mat.CabinForestNight != null) gr.sharedMaterial = mat.CabinForestNight;
            gr.shadowCastingMode = ShadowCastingMode.Off;
            gr.receiveShadows = false;

            // Crisp chalet wooden mullions dividing panoramic glass cleanly into 3x2 panes
            CreateBox(bay.transform, "MullionV_L", new Vector3(-width * 0.17f, winY, -0.045f), new Vector3(0.065f, winH, 0.05f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(bay.transform, "MullionV_R", new Vector3(width * 0.17f, winY, -0.045f), new Vector3(0.065f, winH, 0.05f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(bay.transform, "MullionH", new Vector3(0f, winY + 0.58f, -0.045f), new Vector3(width, 0.065f, 0.05f), mat.WalnutTrim, Vector3.zero, false, false);
        }

        private static void BuildCabinWallLantern(Transform parent, string name, Vector3 pos, float yRot, MaterialPalette mat)
        {
            GameObject lantern = new GameObject(name);
            lantern.transform.SetParent(parent, false);
            lantern.transform.localPosition = pos;
            lantern.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            Material warmGlow = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_WarmGlow"))
                ? mat.TestWorldProps["TW_Mat_WarmGlow"]
                : mat.LedWarmGold;

            CreateBox(lantern.transform, "Backplate", new Vector3(0f, 0f, 0.03f), new Vector3(0.16f, 0.28f, 0.04f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(lantern.transform, "BracketArm", new Vector3(0f, 0.05f, -0.07f), new Vector3(0.04f, 0.04f, 0.18f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(lantern.transform, "LanternCap", new Vector3(0f, 0.02f, -0.14f), new Vector3(0.18f, 0.035f, 0.18f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(lantern.transform, "GlowCore", new Vector3(0f, -0.09f, -0.14f), new Vector3(0.12f, 0.18f, 0.12f), warmGlow, Vector3.zero, false, false);
            CreateBox(lantern.transform, "LanternBase", new Vector3(0f, -0.20f, -0.14f), new Vector3(0.15f, 0.03f, 0.15f), mat.BrassAccent, Vector3.zero, false, false);
        }

        private static void BuildPortalArchways(Transform env, MaterialPalette mat)
        {
            GameObject portalsRoot = new GameObject("WingPortalArchways");
            portalsRoot.transform.SetParent(env, false);

            Color goldColor = new Color(0.98f, 0.72f, 0.24f, 1f);
            Color cyanColor = new Color(0.18f, 0.86f, 1.00f, 1f);
            Color emeraldColor = new Color(0.20f, 0.84f, 0.62f, 1f);

            // ---- LEFT PORTAL: <- PRIVATE CINEMA THEATER (flush at X = -12.42, back face at -12.500 -> zero wall clipping!) ----
            BuildPortalArchFrame(
                portalsRoot.transform,
                "LeftCinemaPortalArch",
                new Vector3(-12.42f, 0f, -9.80f),
                new Vector3(0f, -90f, 0f),
                1.90f,
                mat.WalnutTrim,
                mat.WalnutTrim,
                mat.LedWarmGold,
                mat.LedWarmGold,
                true,
                mat,
                "CinemaPortalMarquee",
                goldColor,
                "<- PRIVATE CINEMA THEATER",
                "9.6m Screen  |  Crimson Curtains  |  GPU Ambilight  |  Auto-Dim  |  24 VIP Recliners");

            // ---- RIGHT PORTAL: NIGHTCLUB & DISCO ARENA -> (flush at X = +12.42, back face at +12.500 -> zero wall clipping!) ----
            BuildPortalArchFrame(
                portalsRoot.transform,
                "RightDiscoPortalArch",
                new Vector3(12.42f, 0f, -9.80f),
                new Vector3(0f, 90f, 0f),
                1.90f,
                mat.BezelDark,
                mat.Gunmetal,
                mat.LedCyan,
                mat.LedMagenta,
                false,
                mat,
                "DiscoPortalMarquee",
                cyanColor,
                "NIGHTCLUB & DISCO ARENA ->",
                "4-Corner Box-Truss  |  Mirrorball & Haze  |  10 Moving Heads  |  2 Laser Fans  |  Bar & VIP");

            // ---- REAR PORTAL: CREATOR EXPO & FEATURE GALLERY -> (flush at Z = -12.42, opening X = [-2.20, +2.20], facing +Z!) ----
            BuildPortalArchFrame(
                portalsRoot.transform,
                "RearExpoPortalArch",
                new Vector3(0f, 0f, -12.42f),
                new Vector3(0f, 180f, 0f),
                2.20f,
                mat.WalnutTrim,
                mat.Gunmetal,
                mat.LedEmerald,
                mat.LedCyan,
                true,
                mat,
                "ExpoPortalMarquee",
                emeraldColor,
                "CREATOR EXPO & FEATURE GALLERY ->",
                "Boards 01-08  |  Comparison  |  Creator I/O Labs  |  3D Prefab Showroom");

            // ---- INTERIOR WING PORTAL EXIT ARCH TRIMS (flush at X = -15.53, +15.53, Z = -15.53!) ----
            BuildPortalArchFrame(
                portalsRoot.transform,
                "CinemaPortalExitArch",
                new Vector3(-15.53f, 0f, -9.80f),
                new Vector3(0f, 90f, 0f),
                1.90f,
                mat.WalnutTrim,
                mat.WalnutTrim,
                mat.LedWarmGold,
                mat.LedWarmGold,
                true,
                mat,
                "CinemaExitMarquee",
                goldColor,
                "COZY CABIN LOUNGE ->",
                "Return to Main Hall, Nightclub Arena & Creator Expo");

            BuildPortalArchFrame(
                portalsRoot.transform,
                "DiscoPortalExitArch",
                new Vector3(15.53f, 0f, -9.80f),
                new Vector3(0f, -90f, 0f),
                1.90f,
                mat.BezelDark,
                mat.Gunmetal,
                mat.LedCyan,
                mat.LedMagenta,
                false,
                mat,
                "DiscoExitMarquee",
                cyanColor,
                "<- COZY CABIN LOUNGE",
                "Return to Main Hall, Private Cinema & Creator Expo");

            BuildPortalArchFrame(
                portalsRoot.transform,
                "ExpoPortalExitArch",
                new Vector3(0f, 0f, -15.53f),
                Vector3.zero,
                2.20f,
                mat.Gunmetal,
                mat.BezelDark,
                mat.LedCyan,
                mat.LedEmerald,
                true,
                mat,
                "ExpoExitMarquee",
                emeraldColor,
                "COZY CABIN LOUNGE ->",
                "Return to Cozy Cabin, Private Cinema & EDM Superclub");

            // Overhead 4-Zone Cabin Wayfinder Banner suspended cleanly from transverse beam at Z = -7.50, Y = 5.92m
            CreateCompactBanner(
                portalsRoot.transform,
                "CabinOverheadWayfinder",
                new Vector3(0f, 5.92f, -7.50f),
                Vector3.zero,
                new Vector2(7.60f, 0.62f),
                goldColor,
                "<- PRIVATE CINEMA   |   COZY CABIN   |   EDM SUPERCLUB ->   |   REAR: CREATOR EXPO",
                "4 Architected Zones Powered By 1 Synchronized Master VR-Video v3.0.6 Player",
                mat);
        }

        private static void BuildPortalArchFrame(
            Transform parent,
            string archName,
            Vector3 localPos,
            Vector3 localEuler,
            float halfOpeningW,
            Material jambMat,
            Material headerMat,
            Material ledLeftMat,
            Material ledRightMat,
            bool addBrassTrim,
            MaterialPalette mat,
            string marqueeName,
            Color marqueeColor,
            string marqueeTitle,
            string marqueeSubtitle)
        {
            GameObject arch = new GameObject(archName);
            arch.transform.SetParent(parent, false);
            arch.transform.localPosition = localPos;
            arch.transform.localRotation = Quaternion.Euler(localEuler);

            const float jambW = 0.26f;
            float jambX = halfOpeningW + jambW * 0.5f;
            float totalW = (halfOpeningW + jambW) * 2f;
            float ledX = halfOpeningW + 0.03f;
            float topLedHalfW = halfOpeningW + 0.04f;

            CreateBox(arch.transform, "JambLeft", new Vector3(-jambX, 1.90f, 0f), new Vector3(jambW, 3.80f, 0.16f), jambMat, Vector3.zero, true, false);
            CreateBox(arch.transform, "JambRight", new Vector3(jambX, 1.90f, 0f), new Vector3(jambW, 3.80f, 0.16f), jambMat, Vector3.zero, true, false);
            CreateBox(arch.transform, "HeaderBeam", new Vector3(0f, 3.96f, 0f), new Vector3(totalW, 0.32f, 0.16f), headerMat, Vector3.zero, false, false);

            if (addBrassTrim)
            {
                CreateBox(arch.transform, "BrassTrimLeft", new Vector3(-(halfOpeningW - 0.005f), 1.90f, -0.088f), new Vector3(0.025f, 3.76f, 0.016f), mat.BrassAccent, Vector3.zero, false, false);
                CreateBox(arch.transform, "BrassTrimRight", new Vector3(halfOpeningW - 0.005f, 1.90f, -0.088f), new Vector3(0.025f, 3.76f, 0.016f), mat.BrassAccent, Vector3.zero, false, false);
            }

            CreateBox(arch.transform, "LedLeft", new Vector3(-ledX, 1.90f, -0.088f), new Vector3(0.036f, 3.74f, 0.020f), ledLeftMat, Vector3.zero, false, false);
            CreateBox(arch.transform, "LedRight", new Vector3(ledX, 1.90f, -0.088f), new Vector3(0.036f, 3.74f, 0.020f), ledRightMat, Vector3.zero, false, false);
            CreateBox(arch.transform, "LedTopLeft", new Vector3(-topLedHalfW * 0.5f, 3.82f, -0.088f), new Vector3(topLedHalfW, 0.036f, 0.020f), ledLeftMat, Vector3.zero, false, false);
            CreateBox(arch.transform, "LedTopRight", new Vector3(topLedHalfW * 0.5f, 3.82f, -0.088f), new Vector3(topLedHalfW, 0.036f, 0.020f), ledRightMat, Vector3.zero, false, false);

            CreateCompactBanner(
                arch.transform,
                marqueeName,
                new Vector3(0f, 4.52f, -0.06f),
                Vector3.zero,
                new Vector2(Mathf.Max(3.96f, halfOpeningW * 2.05f), 0.72f),
                marqueeColor,
                marqueeTitle,
                marqueeSubtitle,
                mat);
        }

        private static void BuildSideWallAlcove(Transform parent, string name, float sideSign, float centerZ, MaterialPalette mat)
        {
            GameObject alcove = new GameObject(name);
            alcove.transform.SetParent(parent, false);

            // Warm vertical walnut wood-slat acoustic panel recessed inside the alcove
            CreateBox(alcove.transform, "WoodSlatBack", new Vector3(sideSign * 12.46f, 2.42f, centerZ), new Vector3(0.08f, 4.15f, 4.56f), mat.WoodSlats, Vector3.zero, false, false);

            // Vertical slim warm-gold accent LED grooves framing the wood slats
            CreateBox(alcove.transform, "LedGrooveBack", new Vector3(sideSign * 12.41f, 2.42f, centerZ - 2.18f), new Vector3(0.03f, 3.95f, 0.04f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(alcove.transform, "LedGrooveFront", new Vector3(sideSign * 12.41f, 2.42f, centerZ + 2.18f), new Vector3(0.03f, 3.95f, 0.04f), mat.LedWarmGold, Vector3.zero, false, false);

            // Overhead soffit valance + 2 angled architectural spotlight canisters aimed at the exhibition board
            CreateBox(alcove.transform, "SpotlightValance", new Vector3(sideSign * 12.18f, 4.58f, centerZ), new Vector3(0.58f, 0.14f, 4.56f), mat.Gunmetal, Vector3.zero, false, false);
            float spotYRot = sideSign < 0f ? -90f : 90f;
            CreateSpotlightCanister(alcove.transform, "SpotA", new Vector3(sideSign * 11.98f, 4.44f, centerZ - 1.2f), new Vector3(28f, spotYRot, 0f), mat);
            CreateSpotlightCanister(alcove.transform, "SpotB", new Vector3(sideSign * 11.98f, 4.44f, centerZ + 1.2f), new Vector3(28f, spotYRot, 0f), mat);
        }

        private static void CreateSpotlightCanister(Transform parent, string name, Vector3 pos, Vector3 euler, MaterialPalette mat)
        {
            GameObject spot = new GameObject(name);
            spot.transform.SetParent(parent, false);
            spot.transform.localPosition = pos;
            spot.transform.localRotation = Quaternion.Euler(euler);
            CreateBox(spot.transform, "Housing", Vector3.zero, new Vector3(0.11f, 0.11f, 0.22f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(spot.transform, "BrassRing", new Vector3(0f, 0f, 0.105f), new Vector3(0.12f, 0.12f, 0.025f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(spot.transform, "Lens", new Vector3(0f, 0f, 0.12f), new Vector3(0.08f, 0.08f, 0.01f), mat.LedSoftWhite, Vector3.zero, false, false);
        }

        private static void BuildGrandCinemaStage(Transform env, MaterialPalette mat, List<AudioSource> stageSpeakerSources)
        {
            GameObject stageRoot = new GameObject("GrandCinemaStage");
            stageRoot.transform.SetParent(env, false);

            // 3-Tier Stepped Cinema Stage (z = +7.0 to +13.2; each 0.18m riser is comfortably walkable in VRChat)
            // Tier 1 (y = 0.00..0.18)
            CreateBox(stageRoot.transform, "StageTier1", new Vector3(0f, 0.09f, 10.10f), new Vector3(16.4f, 0.18f, 6.2f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(stageRoot.transform, "StageTier1Nosing", new Vector3(0f, 0.17f, 6.99f), new Vector3(16.42f, 0.04f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "StageTier1Led", new Vector3(0f, 0.135f, 6.985f), new Vector3(16.2f, 0.025f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            // Tier 2 (y = 0.18..0.36)
            CreateBox(stageRoot.transform, "StageTier2", new Vector3(0f, 0.27f, 10.60f), new Vector3(15.2f, 0.18f, 5.2f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(stageRoot.transform, "StageTier2Nosing", new Vector3(0f, 0.35f, 7.99f), new Vector3(15.22f, 0.04f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "StageTier2Led", new Vector3(0f, 0.315f, 7.985f), new Vector3(15.0f, 0.025f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            // Tier 3 (y = 0.36..0.54) -- walnut-trimmed upper cinema deck
            CreateBox(stageRoot.transform, "StageTier3Walnut", new Vector3(0f, 0.45f, 11.10f), new Vector3(14.0f, 0.18f, 4.2f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(stageRoot.transform, "StageTier3Inlay", new Vector3(0f, 0.545f, 11.15f), new Vector3(13.4f, 0.015f, 3.8f), mat.ObsidianStage, Vector3.zero, false, false);

            // Architectural wood-slat wings & chamfered proscenium surrounding MainScreen (7.2m x 4.05m at (0, 3.35, 11.45))
            CreateBox(stageRoot.transform, "StageBackWingLeft", new Vector3(-7.6f, 3.55f, 12.95f), new Vector3(3.2f, 6.1f, 0.12f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "StageBackWingRight", new Vector3(7.6f, 3.55f, 12.95f), new Vector3(3.2f, 6.1f, 0.12f), mat.WoodSlats, Vector3.zero, false, false);

            // MainScreen backing bezel & chamfered proscenium frame (recessed behind SubtitleOverlayCanvas at z=11.35)
            CreateBox(stageRoot.transform, "MainScreenBacking", new Vector3(0f, 3.35f, 11.55f), new Vector3(7.44f, 4.29f, 0.12f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(stageRoot.transform, "ProsceniumTop", new Vector3(0f, 5.56f, 11.49f), new Vector3(7.92f, 0.22f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "ProsceniumBottom", new Vector3(0f, 1.22f, 11.53f), new Vector3(7.92f, 0.16f, 0.14f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "ProsceniumLeft", new Vector3(-3.84f, 3.38f, 11.49f), new Vector3(0.24f, 4.54f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "ProsceniumRight", new Vector3(3.84f, 3.38f, 11.49f), new Vector3(0.24f, 4.54f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "ProsceniumInnerTrimTop", new Vector3(0f, 5.44f, 11.44f), new Vector3(7.50f, 0.03f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "ProsceniumInnerTrimLeft", new Vector3(-3.70f, 3.35f, 11.44f), new Vector3(0.03f, 4.22f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(stageRoot.transform, "ProsceniumInnerTrimRight", new Vector3(3.70f, 3.35f, 11.44f), new Vector3(0.03f, 4.22f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);

            // 2 Walnut & Gunmetal Architectural Frames for Flanking AudioLink Visualizer Towers (x = +-5.05)
            BuildVisualizerTowerFrame(stageRoot.transform, "VisualizerTowerFrameLeft", -5.05f, mat);
            BuildVisualizerTowerFrame(stageRoot.transform, "VisualizerTowerFrameRight", 5.05f, mat);

            // 2 Sculpted 3D Studio Reference Speaker Towers (VRV_StudioSpeakerTower.fbx) toed inward toward Cabin lounge
            AudioSource leftSrc = BuildStudioMonitorStack(stageRoot.transform, "SpeakerStackLeft", new Vector3(-7.4f, 0.18f, 10.55f), -14f, mat.LedWarmGold, mat);
            AudioSource rightSrc = BuildStudioMonitorStack(stageRoot.transform, "SpeakerStackRight", new Vector3(7.4f, 0.18f, 10.55f), 14f, mat.LedWarmGold, mat);
            if (stageSpeakerSources != null)
            {
                if (leftSrc != null) stageSpeakerSources.Add(leftSrc);
                if (rightSrc != null) stageSpeakerSources.Add(rightSrc);
            }
        }

        private static void BuildVisualizerTowerFrame(Transform parent, string name, float xPos, MaterialPalette mat)
        {
            GameObject tower = new GameObject(name);
            tower.transform.SetParent(parent, false);
            tower.transform.localPosition = new Vector3(xPos, 0f, 11.45f);

            // Plinth resting on Tier 3 (y=0.54)
            CreateBox(tower.transform, "Plinth", new Vector3(0f, 0.89f, 0.04f), new Vector3(1.48f, 0.70f, 0.28f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(tower.transform, "Backing", new Vector3(0f, 3.25f, 0.06f), new Vector3(1.36f, 4.06f, 0.12f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(tower.transform, "WalnutRailLeft", new Vector3(-0.69f, 3.25f, 0.02f), new Vector3(0.10f, 4.20f, 0.18f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(tower.transform, "WalnutRailRight", new Vector3(0.69f, 3.25f, 0.02f), new Vector3(0.10f, 4.20f, 0.18f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(tower.transform, "CapTop", new Vector3(0f, 5.36f, 0.02f), new Vector3(1.50f, 0.14f, 0.22f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(tower.transform, "CapBottom", new Vector3(0f, 1.24f, 0.02f), new Vector3(1.50f, 0.12f, 0.22f), mat.Gunmetal, Vector3.zero, false, false);
        }

        private static AudioSource BuildStudioMonitorStack(Transform parent, string name, Vector3 pos, float yRot, Material accentLed, MaterialPalette mat)
        {
            GameObject stack = new GameObject(name);
            stack.transform.SetParent(parent, false);
            stack.transform.localPosition = pos;
            stack.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            // Low architectural plinth + glowing accent lip beneath the sculpted 3D Reference Speaker Tower
            CreateBox(stack.transform, "SpeakerPlinth", new Vector3(0f, 0.07f, 0f), new Vector3(1.12f, 0.14f, 0.96f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(stack.transform, "StatusLedStrip", new Vector3(0f, 0.025f, -0.49f), new Vector3(0.92f, 0.03f, 0.02f), accentLed, Vector3.zero, false, false);

            GameObject tower = VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_StudioSpeakerTower",
                stack.transform,
                new Vector3(0f, 0.14f, 0f),
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);
            tower.transform.localScale = new Vector3(1.48f, 1.48f, 1.48f);

            GameObject audioObj = new GameObject("SpeakerAudioSource");
            audioObj.transform.SetParent(tower.transform, false);
            audioObj.transform.localPosition = new Vector3(0f, 1.15f, -0.22f);
            AudioSource src = audioObj.AddComponent<AudioSource>();
            src.playOnAwake = false;
            src.spatialBlend = 0.85f;
            src.minDistance = 2.5f;
            src.maxDistance = 30f;
            src.rolloffMode = AudioRolloffMode.Logarithmic;
            return src;
        }

        private static void BuildExecutiveControlPlaza(Transform env, MaterialPalette mat)
        {
            GameObject plaza = new GameObject("ExecutiveControlPlaza");
            plaza.transform.SetParent(env, false);

            // Woven designer area rug uniting the Control Console Plaza & Main Lounge seating
            CreateBox(plaza.transform, "LoungePlazaRug", new Vector3(0f, 0.008f, -2.5f), new Vector3(12.4f, 0.016f, 7.6f), mat.LoungeRug, Vector3.zero, false, false);

            // Sculpted 3D Walnut & Satin-Brass Cinema Control Podium (VRV_Cinema_Podium.fbx) at z = -1.52
            GameObject desk = new GameObject("ExecutiveConsoleDesk");
            desk.transform.SetParent(plaza.transform, false);
            desk.transform.localPosition = new Vector3(0f, 0f, -1.52f);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Cinema_Podium",
                desk.transform,
                Vector3.zero,
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);
        }

        private static float YawToFaceTargetFromNegZ(Vector3 sourcePos, Vector3 targetPos)
        {
            Vector3 away = sourcePos - targetPos;
            away.y = 0f;
            if (away.sqrMagnitude < 0.0001f) return 0f;
            return Quaternion.LookRotation(away, Vector3.up).eulerAngles.y;
        }

        private static void BuildTieredCinemaLounge(Transform env, MaterialPalette mat)
        {
            GameObject lounge = new GameObject("CozyCabinLoungeAndHearth");
            lounge.transform.SetParent(env, false);

            // Main Lounge Sofas at z = -5.0 (x = +-3.9 -> leaves wide 4.6m central promenade aisle from Spawn to Control Deck!)
            CreateArchitecturalSofa(lounge.transform, "MainSofaLeft", new Vector3(-3.9f, 0f, -5.0f), 0f, 3.2f, true, mat);
            CreateArchitecturalSofa(lounge.transform, "MainSofaRight", new Vector3(3.9f, 0f, -5.0f), 0f, 3.2f, true, mat);

            // Low walnut & gunmetal coffee tables + miniature warm accent lamps
            CreateCoffeeTable(lounge.transform, "CoffeeTableLeft", new Vector3(-3.9f, 0f, -3.55f), 0f, 1.90f, 0.76f, -0.66f, mat);
            CreateCoffeeTable(lounge.transform, "CoffeeTableRight", new Vector3(3.9f, 0f, -3.55f), 0f, 1.90f, 0.76f, 0.66f, mat);

            // 2 Sculpted TW_Cabin_Armchair.fbx enriching the central cozy cabin lounge seating ((-6.4, 0, -4.6) & (+6.4, 0, -4.6))
            Vector3 centralSeatTarget = new Vector3(0f, 0f, 1.5f);
            Vector3 leftLoungeChairPos = new Vector3(-6.4f, 0f, -4.6f);
            Vector3 rightLoungeChairPos = new Vector3(6.4f, 0f, -4.6f);
            GameObject loungeChairL = InstantiateTestWorldProp(
                "TW_Cabin_Armchair",
                lounge.transform,
                leftLoungeChairPos,
                new Vector3(0f, YawToFaceTargetFromNegZ(leftLoungeChairPos, centralSeatTarget), 0f),
                Vector3.one,
                mat.TestWorldProps,
                true);
            loungeChairL.name = "CabinLoungeArmchair_Left";
            AddSeatStationToObject(loungeChairL, new Vector3(0f, 0.44f, -0.04f), new Vector3(0f, 180f, 0f), new Vector3(0f, 0.05f, -0.82f), "Sit in Armchair", false);

            GameObject loungeChairR = InstantiateTestWorldProp(
                "TW_Cabin_Armchair",
                lounge.transform,
                rightLoungeChairPos,
                new Vector3(0f, YawToFaceTargetFromNegZ(rightLoungeChairPos, centralSeatTarget), 0f),
                Vector3.one,
                mat.TestWorldProps,
                true);
            loungeChairR.name = "CabinLoungeArmchair_Right";
            AddSeatStationToObject(loungeChairR, new Vector3(0f, 0.44f, -0.04f), new Vector3(0f, 180f, 0f), new Vector3(0f, 0.05f, -0.82f), "Sit in Armchair", false);

            // Cozy Cabin Stone Fireplace Lounge (Front-Left Bay: X = -11.95, Y = 0, Z = +9.95, rotated Y = -90 so -Z faces +X!)
            GameObject hearthRoot = new GameObject("CabinStoneFireplaceHearth");
            hearthRoot.transform.SetParent(lounge.transform, false);

            Vector3 fireplacePos = new Vector3(-11.95f, 0f, 9.95f);
            InstantiateTestWorldProp(
                "TW_Cabin_Fireplace",
                hearthRoot.transform,
                fireplacePos,
                new Vector3(0f, -90f, 0f),
                Vector3.one,
                mat.TestWorldProps,
                true);

            // Layered warm hearth rugs, rustic coffee table, and 2 angled TW_Cabin_Armchair.fbx facing the fireplace
            CreateBox(hearthRoot.transform, "HearthLoungeRugOuter", new Vector3(-9.75f, 0.007f, 9.95f), new Vector3(3.15f, 0.014f, 4.05f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(hearthRoot.transform, "HearthLoungeRug", new Vector3(-9.80f, 0.015f, 9.95f), new Vector3(2.85f, 0.016f, 3.65f), mat.LoungeRug, Vector3.zero, false, false);
            CreateCoffeeTable(hearthRoot.transform, "HearthCoffeeTable", new Vector3(-9.95f, 0f, 9.95f), 90f, 1.15f, 0.62f, 0.34f, mat);

            Vector3 hearthChairNorthPos = new Vector3(-9.15f, 0f, 11.40f);
            Vector3 hearthChairSouthPos = new Vector3(-9.15f, 0f, 8.50f);
            GameObject hearthChairN = InstantiateTestWorldProp(
                "TW_Cabin_Armchair",
                hearthRoot.transform,
                hearthChairNorthPos,
                new Vector3(0f, YawToFaceTargetFromNegZ(hearthChairNorthPos, fireplacePos), 0f),
                Vector3.one,
                mat.TestWorldProps,
                true);
            hearthChairN.name = "CabinHearthArmchair_North";
            AddSeatStationToObject(hearthChairN, new Vector3(0f, 0.44f, -0.04f), new Vector3(0f, 180f, 0f), new Vector3(0f, 0.05f, -0.82f), "Sit by Fireplace", false);

            GameObject hearthChairS = InstantiateTestWorldProp(
                "TW_Cabin_Armchair",
                hearthRoot.transform,
                hearthChairSouthPos,
                new Vector3(0f, YawToFaceTargetFromNegZ(hearthChairSouthPos, fireplacePos), 0f),
                Vector3.one,
                mat.TestWorldProps,
                true);
            hearthChairS.name = "CabinHearthArmchair_South";
            AddSeatStationToObject(hearthChairS, new Vector3(0f, 0.44f, -0.04f), new Vector3(0f, 180f, 0f), new Vector3(0f, 0.05f, -0.82f), "Sit by Fireplace", false);

            // 2 Cozy Wooden Bookshelves with colorful book spines & small green potted plants flanking the Front Chalet Corners
            BuildCozyBookshelfAndPlants(lounge.transform, "CabinBookshelf_FrontLeft", new Vector3(-10.45f, 0f, 13.05f), 0f, mat);
            BuildCozyBookshelfAndPlants(lounge.transform, "CabinBookshelf_FrontRight", new Vector3(10.45f, 0f, 13.05f), 0f, mat);
        }

        private static void BuildCozyBookshelfAndPlants(
            Transform parent,
            string name,
            Vector3 pos,
            float yRot,
            MaterialPalette mat)
        {
            GameObject shelf = new GameObject(name);
            shelf.transform.SetParent(parent, false);
            shelf.transform.localPosition = pos;
            shelf.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            // Frame (1.76m W x 2.15m H x 0.42m D, front faces -Z into room)
            CreateBox(shelf.transform, "BackPanel", new Vector3(0f, 1.075f, 0.18f), new Vector3(1.72f, 2.12f, 0.04f), mat.WoodSlats, Vector3.zero, true, true);
            CreateBox(shelf.transform, "SideLeft", new Vector3(-0.85f, 1.075f, 0f), new Vector3(0.06f, 2.15f, 0.40f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(shelf.transform, "SideRight", new Vector3(0.85f, 1.075f, 0f), new Vector3(0.06f, 2.15f, 0.40f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(shelf.transform, "TopCrown", new Vector3(0f, 2.14f, -0.02f), new Vector3(1.84f, 0.07f, 0.46f), mat.WalnutTrim, Vector3.zero, false, false);

            float[] shelfYs = new float[] { 0.08f, 0.62f, 1.14f, 1.66f };
            for (int s = 0; s < shelfYs.Length; s++)
            {
                CreateBox(shelf.transform, "ShelfPlank_" + s, new Vector3(0f, shelfYs[s], 0f), new Vector3(1.66f, 0.045f, 0.38f), mat.WalnutTrim, Vector3.zero, true, false);
            }

            // Colorful book rows across shelves 1..3
            Material[] bookMats = new Material[]
            {
                mat.PillowCyan,
                mat.PillowAmber,
                (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_CinemaVelvet")) ? mat.TestWorldProps["TW_Mat_CinemaVelvet"] : mat.PillowAmber,
                mat.Upholstery,
                mat.BrassAccent,
                mat.Gunmetal
            };
            for (int row = 1; row <= 3; row++)
            {
                float baseY = shelfYs[row] + 0.022f;
                int bookCount = 11;
                for (int b = 0; b < bookCount; b++)
                {
                    if ((row == 2 && b >= 8) || (row == 3 && b <= 2)) continue; // Leave space for potted plants & lantern!
                    float bx = -0.68f + b * 0.125f;
                    float bh = 0.24f + Hash01(b, row, 71) * 0.09f;
                    float bw = 0.048f + Hash01(row, b, 83) * 0.022f;
                    float tilt = (b == 6 && row == 1) ? 14f : 0f;
                    Material bm = bookMats[(b + row * 2) % bookMats.Length];
                    CreateBox(shelf.transform, "Book_" + row + "_" + b, new Vector3(bx, baseY + bh * 0.5f, -0.01f), new Vector3(bw, bh, 0.22f), bm, new Vector3(0f, 0f, tilt), false, false);
                }
            }

            // Small green potted plants on shelf & floor beside bookshelf
            Material leafMat = mat.LedEmerald;
            Material potMat = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_StoneHearth")) ? mat.TestWorldProps["TW_Mat_StoneHearth"] : mat.CabinStone;
            CreatePottedPlant(shelf.transform, "ShelfPlant_A", new Vector3(0.56f, shelfYs[2] + 0.022f, -0.02f), 0.72f, potMat, leafMat);
            CreatePottedPlant(shelf.transform, "ShelfPlant_B", new Vector3(-0.52f, shelfYs[3] + 0.022f, -0.02f), 0.68f, potMat, leafMat);
            CreatePottedPlant(shelf.transform, "FloorCornerPlant", new Vector3(1.12f, 0f, -0.08f), 1.35f, potMat, leafMat);
        }

        private static void CreatePottedPlant(
            Transform parent,
            string name,
            Vector3 pos,
            float scale,
            Material potMat,
            Material leafMat)
        {
            GameObject plant = new GameObject(name);
            plant.transform.SetParent(parent, false);
            plant.transform.localPosition = pos;
            plant.transform.localScale = new Vector3(scale, scale, scale);

            CreateBox(plant.transform, "PotBase", new Vector3(0f, 0.11f, 0f), new Vector3(0.20f, 0.22f, 0.20f), potMat, Vector3.zero, false, false);
            CreateBox(plant.transform, "PotRim", new Vector3(0f, 0.225f, 0f), new Vector3(0.23f, 0.035f, 0.23f), potMat, Vector3.zero, false, false);

            for (int i = 0; i < 6; i++)
            {
                float yaw = i * 60f;
                float pitch = (i % 2 == 0) ? 24f : 40f;
                CreateBox(plant.transform, "Leaf_" + i, new Vector3(0f, 0.34f + (i % 2) * 0.05f, 0f), new Vector3(0.06f, 0.22f, 0.04f), leafMat, new Vector3(pitch, yaw, 0f), false, false);
            }
        }

        private static void CreateArchitecturalSofa(
            Transform parent,
            string name,
            Vector3 pos,
            float yRot,
            float width,
            bool threeSeater,
            MaterialPalette mat)
        {
            GameObject sofa = new GameObject(name);
            sofa.transform.SetParent(parent, false);
            sofa.transform.localPosition = pos;
            sofa.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            // Walnut plinth base & 4 recessed gunmetal feet
            CreateBox(sofa.transform, "WalnutPlinth", new Vector3(0f, 0.14f, 0f), new Vector3(width, 0.12f, 0.96f), mat.WalnutTrim, Vector3.zero, true, true);
            float footX = width * 0.44f;
            CreateBox(sofa.transform, "FootFL", new Vector3(-footX, 0.04f, 0.38f), new Vector3(0.08f, 0.08f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(sofa.transform, "FootFR", new Vector3(footX, 0.04f, 0.38f), new Vector3(0.08f, 0.08f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(sofa.transform, "FootBL", new Vector3(-footX, 0.04f, -0.38f), new Vector3(0.08f, 0.08f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(sofa.transform, "FootBR", new Vector3(footX, 0.04f, -0.38f), new Vector3(0.08f, 0.08f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);

            // Sculpted left & right armrests with walnut top caps
            float armW = 0.22f;
            float armX = (width - armW) * 0.5f;
            CreateBox(sofa.transform, "ArmLeft", new Vector3(-armX, 0.42f, 0.02f), new Vector3(armW, 0.44f, 0.94f), mat.Upholstery, Vector3.zero, true, true);
            CreateBox(sofa.transform, "ArmRight", new Vector3(armX, 0.42f, 0.02f), new Vector3(armW, 0.44f, 0.94f), mat.Upholstery, Vector3.zero, true, true);
            CreateBox(sofa.transform, "ArmCapLeft", new Vector3(-armX, 0.65f, 0.02f), new Vector3(armW + 0.02f, 0.03f, 0.96f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(sofa.transform, "ArmCapRight", new Vector3(armX, 0.65f, 0.02f), new Vector3(armW + 0.02f, 0.03f, 0.96f), mat.WalnutTrim, Vector3.zero, false, false);

            // Segmented seat cushions & slightly reclined backrest cushions
            int seatCount = threeSeater ? 3 : 2;
            float innerW = width - armW * 2f;
            float cushionW = (innerW - (seatCount - 1) * 0.03f) / seatCount;
            float startX = -innerW * 0.5f + cushionW * 0.5f;

            CreateBox(sofa.transform, "BackShell", new Vector3(0f, 0.54f, -0.40f), new Vector3(width, 0.68f, 0.16f), mat.Upholstery, Vector3.zero, true, true);
            for (int i = 0; i < seatCount; i++)
            {
                float cx = startX + i * (cushionW + 0.03f);
                GameObject cushion = CreateBox(sofa.transform, "SeatCushion_" + i, new Vector3(cx, 0.32f, 0.08f), new Vector3(cushionW, 0.24f, 0.78f), mat.Upholstery, Vector3.zero, true, true);
                if (i == 0 || i == seatCount - 1)
                {
                    AddSeatStationToObject(cushion, new Vector3(0f, 0.12f, 0.02f), Vector3.zero, new Vector3(0f, -0.27f, 0.76f), "Sit on Sofa", false);
                }
                CreateBox(sofa.transform, "BackCushion_" + i, new Vector3(cx, 0.64f, -0.25f), new Vector3(cushionW, 0.48f, 0.22f), mat.Upholstery, new Vector3(-12f, 0f, 0f), false, true);
            }

            // Two accent throw pillows tucked into the inner corners
            float pillowX = innerW * 0.5f - 0.24f;
            CreateBox(sofa.transform, "AccentPillowLeft", new Vector3(-pillowX, 0.55f, -0.06f), new Vector3(0.34f, 0.32f, 0.12f), mat.PillowCyan, new Vector3(-16f, 22f, -6f), false, false);
            CreateBox(sofa.transform, "AccentPillowRight", new Vector3(pillowX, 0.55f, -0.06f), new Vector3(0.34f, 0.32f, 0.12f), mat.PillowAmber, new Vector3(-16f, -22f, 6f), false, false);
        }

        private static void CreateCoffeeTable(
            Transform parent,
            string name,
            Vector3 pos,
            float yRot,
            float width,
            float depth,
            float lampOffsetX,
            MaterialPalette mat)
        {
            GameObject table = new GameObject(name);
            table.transform.SetParent(parent, false);
            table.transform.localPosition = pos;
            table.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            // Walnut top + lower shelf + gunmetal sled frames
            CreateBox(table.transform, "TableTop", new Vector3(0f, 0.37f, 0f), new Vector3(width, 0.055f, depth), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(table.transform, "LowerShelf", new Vector3(0f, 0.16f, 0f), new Vector3(width - 0.18f, 0.03f, depth - 0.14f), mat.Gunmetal, Vector3.zero, false, false);
            float legX = width * 0.44f;
            CreateBox(table.transform, "SledLeft", new Vector3(-legX, 0.185f, 0f), new Vector3(0.05f, 0.35f, depth - 0.06f), mat.Gunmetal, Vector3.zero, false, true);
            CreateBox(table.transform, "SledRight", new Vector3(legX, 0.185f, 0f), new Vector3(0.05f, 0.35f, depth - 0.06f), mat.Gunmetal, Vector3.zero, false, true);

            if (Mathf.Abs(lampOffsetX) > 0.01f)
            {
                CreateMiniatureAccentLamp(table.transform, "AccentLamp", new Vector3(lampOffsetX, 0.398f, 0f), mat);
            }
        }

        private static void CreateMiniatureAccentLamp(Transform parent, string name, Vector3 pos, MaterialPalette mat)
        {
            GameObject lamp = new GameObject(name);
            lamp.transform.SetParent(parent, false);
            lamp.transform.localPosition = pos;

            CreateBox(lamp.transform, "Base", new Vector3(0f, 0.02f, 0f), new Vector3(0.14f, 0.04f, 0.14f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(lamp.transform, "Stem", new Vector3(0f, 0.08f, 0f), new Vector3(0.03f, 0.10f, 0.03f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(lamp.transform, "WarmLantern", new Vector3(0f, 0.19f, 0f), new Vector3(0.11f, 0.14f, 0.11f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(lamp.transform, "TopCap", new Vector3(0f, 0.27f, 0f), new Vector3(0.14f, 0.025f, 0.14f), mat.Gunmetal, Vector3.zero, false, false);
        }

        private static void BuildSideMultiScreenLoungeNook(Transform env, MaterialPalette mat)
        {
            GameObject nook = new GameObject("SideMultiScreenLoungeNook");
            nook.transform.SetParent(env, false);

            // Dedicated front-right architectural wood-slat feature bay (z = +7.75 to +12.25; zero overlap with 3 Right Wall alcoves!)
            CreateBox(nook.transform, "NookWoodSlats", new Vector3(12.46f, 2.55f, 9.95f), new Vector3(0.08f, 4.10f, 4.40f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(nook.transform, "NookLedBack", new Vector3(12.41f, 2.55f, 7.90f), new Vector3(0.03f, 3.90f, 0.04f), mat.LedViolet, Vector3.zero, false, false);
            CreateBox(nook.transform, "NookLedFront", new Vector3(12.41f, 2.55f, 12.00f), new Vector3(0.03f, 3.90f, 0.04f), mat.LedViolet, Vector3.zero, false, false);

            // Walnut & gunmetal frame surrounding SideWallScreen (3.2m x 1.8m at (12.14, 2.55, 9.95), yRot=+90)
            CreateBox(nook.transform, "SideScreenBacking", new Vector3(12.22f, 2.55f, 9.95f), new Vector3(0.08f, 1.94f, 3.34f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(nook.transform, "SideFrameTop", new Vector3(12.18f, 3.53f, 9.95f), new Vector3(0.14f, 0.12f, 3.52f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(nook.transform, "SideFrameBottom", new Vector3(12.18f, 1.57f, 9.95f), new Vector3(0.14f, 0.12f, 3.52f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(nook.transform, "SideFrameLeft", new Vector3(12.18f, 2.55f, 8.25f), new Vector3(0.14f, 2.08f, 0.12f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(nook.transform, "SideFrameRight", new Vector3(12.18f, 2.55f, 11.65f), new Vector3(0.14f, 2.08f, 0.12f), mat.WalnutTrim, Vector3.zero, false, false);

            // Cozy nook rug, angled 2-seat loveseat facing SideWallScreen, and low coffee table
            CreateBox(nook.transform, "NookRug", new Vector3(10.15f, 0.008f, 9.95f), new Vector3(2.8f, 0.016f, 3.4f), mat.LoungeRug, Vector3.zero, false, false);
            CreateArchitecturalSofa(nook.transform, "NookLoveseat", new Vector3(9.35f, 0f, 9.85f), 86f, 2.15f, false, mat);
            CreateCoffeeTable(nook.transform, "NookCoffeeTable", new Vector3(10.55f, 0f, 9.90f), 86f, 1.15f, 0.56f, 0.36f, mat);
        }

        // ------------------------------------------------------------------
        // Complete English Feature Overview Exhibition (100% Pure ASCII)
        // ------------------------------------------------------------------

        private static void BuildShowcaseExhibitionBoards(Transform cabinEnvParent, Transform expoEnvParent, MaterialPalette mat)
        {
            GameObject boardsRoot = new GameObject("ShowcaseInfoBoards");
            boardsRoot.transform.SetParent(cabinEnvParent, false);

            GameObject expoBoardsRoot = new GameObject("ExpoShowcaseInfoBoards");
            expoBoardsRoot.transform.SetParent(expoEnvParent, false);

            Color cyan = new Color(0.22f, 0.78f, 0.98f, 1f);
            Color emerald = new Color(0.20f, 0.84f, 0.62f, 1f);
            Color violet = new Color(0.68f, 0.38f, 0.98f, 1f);
            Color amber = new Color(0.96f, 0.66f, 0.14f, 1f);
            Color rose = new Color(0.96f, 0.32f, 0.44f, 1f);
            Color indigo = new Color(0.48f, 0.58f, 0.98f, 1f);

            // 1. Stage Header Banner above Main Cabin Screen
            CreateCompactBanner(
                boardsRoot.transform,
                "StageTitleBanner",
                new Vector3(0f, 6.08f, 11.44f),
                Vector3.zero,
                new Vector2(7.4f, 0.68f),
                cyan,
                "VR-VIDEO v3.0.6  |  4-ZONE ARCHITECTURAL SHOWCASE WORLD",
                "Cozy Cabin Lounge  |  <- Private Cinema (9.6m)  |  EDM Superclub ->  |  Rear: Creator Expo",
                mat);

            // 2. Side Screen Sync Plaque above SideWallScreen
            CreateCompactBanner(
                boardsRoot.transform,
                "SideScreenLabel",
                new Vector3(12.16f, 3.88f, 9.95f),
                new Vector3(0f, 90f, 0f),
                new Vector2(3.2f, 0.44f),
                violet,
                "MULTI-ZONE SCREENS + EVENT BRANDING",
                "Zero-Copy secondaryScreens[] Overrides + Auto-Aspect (16:9 / 9:16 / 4:3 / 21:9) + 5 GPU Visualizers",
                mat);

            // 3. Podium Plaque flush on front fascia of sculpted Cinema Control Podium
            CreateCompactBanner(
                boardsRoot.transform,
                "PodiumLabel",
                new Vector3(0f, 0.56f, -1.91f),
                Vector3.zero,
                new Vector2(1.24f, 0.30f),
                emerald,
                "VR-VIDEO v3.0.6  |  CONTROL DECK",
                "Fast Sync 2s/1s  |  4-Zone Sync  |  512 Rooms",
                mat);

            // 4. Entry Left Angled Glass Monolith: 00 / WELCOME & 4-ZONE SHOWCASE MAP
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_Welcome",
                new Vector3(-3.85f, 1.88f, -7.45f),
                new Vector3(0f, -22f, 0f),
                new Vector2(2.70f, 1.98f),
                cyan,
                "00 / WELCOME & 4-ZONE SHOWCASE MAP",
                "VR-Video v3.0.6: Cabin + Cinema + Superclub + Creator Expo",
                "<b>VR-Video v3.0.6</b> drives all <b>4 architectural zones</b> from <b>1 synchronized Master Player</b> across <b>PC, Quest/Android & iOS</b> (22 3D Creator Prefabs, 27 Blender PBR .fbx models + Remote Moderation & Kill-Switch + Default Branding Studio + Venue Theme Engine):\n\n" +
                "  <color=#7DD3FC><b>- Center (Cozy Alpine Cabin):</b></color> Timber plank floor, stone hearth firelight, night-forest panoramic windows, 4-Tab Control Deck, Quick-Teleporter, Venue Theme Console + WallSign, Cabin Mirror & Portable Remote + QR.\n" +
                "  <color=#7DD3FC><b>- Left Wing (<- Private Cinema):</b></color> 9.6m Screen + motorized crimson velvet curtains + GPU Ambilight, 24 clickable VIP recliners, ROW A/B/C markers & auto-dim house lights.\n" +
                "  <color=#7DD3FC><b>- Right Wing (EDM Superclub ->):</b></color> 4-Corner Truss Mega-Rig, Mirrorball, Floor Haze, 10 Moving Heads, Dual Lasers, Wall VU Bars, 8m Dancefloor, Barstools, VIP & Club Mirror.\n" +
                "  <color=#7DD3FC><b>- Rear Wing (Creator Expo):</b></color> Feature Boards 01-08, Comparison Matrix, Creator I/O Labs, Remote Moderation Suite & 3D Prefab Showroom.",
                "Live Demo Portal: https://vrvideo.bls-isp.net/r/1   |   Package: com.vrvideo.player v3.0.6",
                mat,
                true,
                mat.LedCyan);

            // 5. Entry Right Angled Glass Monolith: LIVE DEMO / TRY ALL 4 ZONES IN 60 SECONDS
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_TryItNow",
                new Vector3(3.85f, 1.88f, -7.45f),
                new Vector3(0f, 22f, 0f),
                new Vector2(2.70f, 1.98f),
                emerald,
                "LIVE DEMO / TRY ALL 4 ZONES IN 60 SECONDS",
                "Hands-On Tour Across Cabin, Cinema, Superclub & Creator Expo",
                "Explore all 4 connected rooms powered simultaneously by the Master VR-Video v3.0.6 player:\n\n" +
                "  <color=#6EE7B7><b>[1] Cozy Cabin Lounge & Teleporter:</b></color> Start a <b>[VIDEO]</b> or <b>[AUDIO]</b> track, sit by the stone fireplace, lift <b>VRVideo_PortableRemote</b>, or use the <b>4-Room Teleporter</b> beside Spawn.\n" +
                "  <color=#6EE7B7><b>[2] Walk Left (<- Private Cinema Theater):</b></color> Watch the crimson velvet curtains part automatically while <b>VRVideoCinemaLightingHook</b> smoothly dims CinemaHouseLight from your VIP recliner.\n" +
                "  <color=#6EE7B7><b>[3] Walk Right (EDM Superclub ->):</b></color> Tap <b>Auto / Rave / Laser / Chill / Strobe / Off</b> at the DMX Console to drive the Mirrorball, Floor Haze, 10 Moving Heads, Dual Lasers & 8m Dancefloor!\n" +
                "  <color=#6EE7B7><b>[4] Walk Rear (Creator Expo):</b></color> Browse 2,048 Search & <b>[SERIES]</b>, test <b>Global / Custom / None</b> posters, trigger Creator I/O Labs & tour the 3D Prefab Showroom.",
                "Tip: Enable \"Allow Untrusted URLs\" in VRChat Settings (Public worlds: allowlist 1 domain on vrchat.com)",
                mat,
                true,
                mat.LedEmerald);

            // 6. South Creator Expo Left Wall Alcove 1: 01 / LIVE DJ PUSH-HLS, 40K RADIO, PLEX & SUBSONIC
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_01_PlaybackAndRelay",
                new Vector3(-12.22f, 2.45f, -19.20f),
                new Vector3(0f, -90f, 0f),
                new Vector2(4.1f, 2.5f),
                cyan,
                "01 / LIVE DJ PUSH-HLS, 40K RADIO, PLEX & SUBSONIC",
                "Direct-First Resilience, Self-Hosted Live Streams & Full Ecosystem",
                "VR-Video runs 100% standalone for direct URLs and upgrades seamlessly with NethServer 8 (NS8) v2.2.0+:\n\n" +
                "  <color=#7DD3FC><b>- Self-Hosted DJ Live-HLS Push & Pull Channels:</b></color> Push live OBS/FFmpeg HLS straight over HTTPS 443 with Bearer stream keys (0 firewall rules!) or relay pull channels with live ON AIR badges.\n" +
                "  <color=#7DD3FC><b>- 24/7 Internet Radio (40,000+ Stations), Playlist Import & Spotify:</b></color> Search 40k+ Radio-Browser stations, import full YouTube Playlists & SoundCloud Sets, or bridge Spotify metadata in 1 click.\n" +
                "  <color=#7DD3FC><b>- Jellyfin, Plex & Subsonic/Navidrome + FLAC-to-MP3:</b></color> Browse Movies, Series & Music directly from Jellyfin, Plex & Navidrome with automatic <b>FLAC-to-MP3</b> conversion and Quest/iOS Smart-Transcode.\n" +
                "  <color=#7DD3FC><b>- Direct-First AVPro + UnityVideo & Zero-Reupload Relay:</b></color> Tries direct playback first with auto backend switch, central yt-dlp updates & optional YouTube cookies/PO-Token diagnostics.",
                "Cross-Platform: Windows PCVR, Meta Quest / Android & iOS  |  Protocol v1 Backwards-Compatible",
                mat,
                false,
                null);

            // 7. South Creator Expo Left Wall Alcove 2: 02 / CREATOR EVENT-API, MULTI-TENANT BRANDING & VISUALIZERS
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_02_AudioVisualizer",
                new Vector3(-12.22f, 2.45f, -23.95f),
                new Vector3(0f, -90f, 0f),
                new Vector2(4.1f, 2.5f),
                violet,
                "02 / CREATOR EVENT-API, WORLD PROFILES & VISUALIZERS",
                "Auto-Dim Lighting Hooks, Per-World Branding & Reactive Audio Shows",
                "Turn every world into a responsive venue during cinema screenings, live DJ clubs, and idle lobby time:\n\n" +
                "  <color=#D8B4FE><b>- Public Creator Event-API + Drop-In VRVideoCinemaLightingHook:</b></color> Subscribe via <b>creatorEventListeners[]</b> (<b>TrackStarted</b>, <b>PlaybackStateChanged</b>, <b>AudioModeChanged</b>, <b>EventSyncChanged</b>) to dim lights & drive Animators.\n" +
                "  <color=#D8B4FE><b>- Global & World Profile Default Branding Studio (NS8 Cockpit v2.11.0) & Per-Room Posters:</b></color> Configure server-wide & per-World-Profile 2048px Atlas + Venue Mode + Colors + Ticker in NS8 Cockpit Default Studio (clean Room -> Profile/Global -> Default inheritance) plus live room overrides (PIN-locked, 0 re-upload).\n" +
                "  <color=#D8B4FE><b>- Multi-Zone Secondary Screens & 5 GPU Visualizer Themes:</b></color> Drive Bar/DJ monitors via <b>secondaryScreens[]</b> with independent aspect overrides plus <b>Spectrum</b>, <b>Radial</b>, <b>Wave</b>, <b>Synthwave</b> & <b>Plasma</b>.\n" +
                "  <color=#D8B4FE><b>- Cover-Art Card, AudioLink DFT & Karaoke Stage Toast:</b></color> Rounded album art, native AudioLink + Udon FFT fallback, and 5s Now-Playing / Karaoke Pro Stage banners.",
                "Shader: VRVideo/ScreenVisualizer  |  Single-Pass Instanced Stereo & Quest GLES3 Verified",
                mat,
                false,
                null);

            // 8. South Creator Expo Left Wall Alcove 3: 03 / SMOOTH AUDIO FADE, DSP, A-B REPEAT & KARAOKE PRO
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_03_AmbilightAndComfort",
                new Vector3(-12.22f, 2.45f, -28.70f),
                new Vector3(0f, -90f, 0f),
                new Vector2(4.1f, 2.5f),
                amber,
                "03 / SMOOTH AUDIO FADE, DSP, A-B REPEAT & KARAOKE PRO",
                "Zero-Distortion Auto-Aspect, 0.6s Fade, Audio Zones & Karaoke Stage",
                "Studio-grade playback polish and local comfort running smoothly across PC, Quest, and iOS:\n\n" +
                "  <color=#FCD34D><b>- 0.6s Smooth Audio Fade-In/Out & Audio Zones:</b></color> <b>VRVideoAudioLinkBridge</b> gently fades tracks on start/resume/pause and supports <b>SetZoneVolumeMultiplier()</b> without overwriting the user volume slider.\n" +
                "  <color=#FCD34D><b>- 3-State Synced Loop & Synced A-B Repeat:</b></color> Cycle <b>Off / Single / Queue</b> (re-enqueues finished tracks to tail) and mark synced <b>A-B</b> repeat sections (auto-reset on track change).\n" +
                "  <color=#FCD34D><b>- Karaoke Pro + Opt-In Audio DSP:</b></color> 3-Line Stage lyrics + LRCLIB + <b>+/-2.0s</b> sync + opt-in NS8 <b>loudnorm</b>, <b>0.75x-1.5x</b> speed, <b>+/-4st</b> pitch-shift & vocal reduction shown in the stage toast.\n" +
                "  <color=#FCD34D><b>- Auto-Aspect FitInside, 9-Tap Ambilight & 3D SBS/OU:</b></color> Zero Twitch/9:16 distortion via <b>_AVProTexST</b>, local Brightness/Gamma sliders & 2D/3D spatial audio.",
                "Shader: VRVideo/ScreenVisualizer + VRVideo/Ambilight  |  100% Local Comfort Controls",
                mat,
                false,
                null);

            // 9. South Creator Expo Right Wall Alcove 1: 04 / 512 ROOMS, UPVOTE QUEUE, PWA & WATCH-PARTY SYNC
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_04_ScalableRemote",
                new Vector3(12.22f, 2.45f, -19.20f),
                new Vector3(0f, 90f, 0f),
                new Vector2(4.1f, 2.5f),
                emerald,
                "04 / 512 ROOMS, UPVOTE QUEUE, PWA & WATCH-PARTY SYNC",
                "Installable 5-Language Mobile PWA, Democratic Queue & Host Mode",
                "Engineered for public instances, DJ clubs, and synchronized multi-instance VRChat watch parties:\n\n" +
                "  <color=#6EE7B7><b>- Installable 5-Language PWA + Mobile Share-Target:</b></color> Install the Web Portal on Android/iOS (EN/DE/JA/FR/ES) and tap <b>Share -> VR-Video</b> from YouTube/SoundCloud/Spotify for 1-tap room enqueue.\n" +
                "  <color=#6EE7B7><b>- Democratic Upvote Queue + Host Mode & World PIN:</b></color> Guests upvote upcoming songs (1 vote/client) to float favorites to the top, while Host Mode + 4-digit World PIN (<b>pinTag</b>) guard control.\n" +
                "  <color=#6EE7B7><b>- Multi-Instance Watch-Party (Event-Sync):</b></color> Server UTC timestamps keep multiple VRChat instances on the same room aligned within ~1s (live streams remain on live edge).\n" +
                "  <color=#6EE7B7><b>- 512 Collision-Free Rooms, Per-Room Posters & 512 Shared Media Pool:</b></color> Auto-claims free <b>/r/1</b>..<b>/r/512</b> rooms with Side QR wing, Portable Remote QR, per-room <b>Global / Custom / None</b> branding & 15-min auto-cleanup.",
                "Live Multi-Language PWA Portal: https://vrvideo.bls-isp.net   |   512 Rooms + 512 Shared Slots",
                mat,
                false,
                null);

            // 10. South Creator Expo Right Wall Alcove 2: 05 / FULL 2,048-ITEM SEARCH, SERIES & AUTO-DJ
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_05_SearchSeriesCatalog",
                new Vector3(12.22f, 2.45f, -23.95f),
                new Vector3(0f, 90f, 0f),
                new Vector2(4.1f, 2.5f),
                indigo,
                "05 / FULL 2,048-ITEM SEARCH, SERIES & 24/7 AUTO-DJ",
                "Jellyfin, Plex & Navidrome Libraries + Scheduled Event Timetables",
                "Browse huge self-hosted media libraries in VR and keep club rooms alive 24/7 without manual babysitting:\n\n" +
                "  <color=#A5B4FC><b>- Full 2,048-Item In-World Search:</b></color> Filter across all 32 Server-List pages (2,048 media slots) instantaneously using the native VRChat keyboard.\n" +
                "  <color=#A5B4FC><b>- 2-Level Series -> Season -> Episode Grouping:</b></color> Automatically groups TV shows and anime from Jellyfin & Plex into <b>[SERIES]</b> folders in exact <b>S01E01</b> order, plus Navidrome/Subsonic music.\n" +
                "  <color=#A5B4FC><b>- 24/7 Auto-DJ Fallback & Event Timetable Scheduler:</b></color> Automatically starts a fallback radio/playlist when connected rooms run dry and triggers scheduled DJ sets / Event-Sync shows on time.\n" +
                "  <color=#A5B4FC><b>- Chapters, SponsorBlock, Top Charts & Dead-Link Scanner:</b></color> Jump chapters, auto-skip sponsors, browse Community Top Charts & prune dead links in NS8 Cockpit.",
                "Up to 2,048 Server-List Slots + 256 Playlist Slots  |  100% Usable Inside VR",
                mat,
                false,
                null);

            // 11. South Creator Expo Right Wall Alcove 3: 06 / OPS SUITE: DISCORD, YOUTUBE DIAGNOSTICS & BACKUP
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_06_FairPlayModeration",
                new Vector3(12.22f, 2.45f, -28.70f),
                new Vector3(0f, 90f, 0f),
                new Vector2(4.1f, 2.5f),
                rose,
                "06 / FAIR-PLAY, DISCORD WEBHOOKS & YOUTUBE DIAGNOSTICS",
                "Zero-Trust Operations, Moderation & Restic Backup Hardening",
                "Built for long-running communities with effortless diagnostics, moderation, and zero-PII privacy:\n\n" +
                "  <color=#FDA4AF><b>- Round-Robin Fair Queue, Vote-to-Skip & Approval Mode:</b></color> Fair rotation across players, 50% active-voter quorum, Everyone/Master/Owner/Approval lock modes & In-World PIN.\n" +
                "  <color=#FDA4AF><b>- YouTube Anti-Bot Diagnostics, Cookies (0600) & PO-Token/Proxy:</b></color> Run live extraction probes right inside NS8 Cockpit and upload Netscape cookies or PO-Token URLs safely with strict redaction.\n" +
                "  <color=#FDA4AF><b>- Discord Webhooks (Events, Live ON AIR & yt-dlp Alerts):</b></color> Debounced SSRF-validated notifications keep staff & community channels informed automatically.\n" +
                "  <color=#FDA4AF><b>- Privacy-Safe Analytics & Full NS8 Restic Backup:</b></color> 7-day metrics (0 IPs/PII), zero-trust 0600 loopback actions & complete state backup (profiles, live channels, schedules, branding).",
                "Hardened NethServer 8 v2.2.0+ Relay  |  Quest VRAM Safe  |  Zero-Allocation UdonSharp Loops",
                mat,
                false,
                null);

            // 12. South Creator Expo Rear Wall Left (facing +Z puts +X on the left -> natural 07 -> 08 left-to-right reading, clear of 4.4m center Pavilion portal!)
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_07_Comparison",
                new Vector3(5.6f, 2.45f, -32.15f),
                new Vector3(0f, 180f, 0f),
                new Vector2(5.2f, 2.65f),
                rose,
                "07 / COMPARISON MATRIX -- VR-VIDEO v3.0.6 VS. TRADITIONAL PLAYERS",
                "10 Reasons World Creators Upgrade to VR-Video v3.0.6",
                "<color=#E2E8F0><b>CAPABILITY</b></color><pos=24%><color=#34D399><b>VR-VIDEO v3.0.6</b></color><pos=64%><color=#94A3B8><b>TRADITIONAL PLAYERS</b></color>\n" +
                "<color=#FDA4AF><b>01. 3D Prefabs & Lights</b></color><pos=24%><color=#6EE7B7>48 PBR Prefabs + Club Lightshow + Mod Suite</color><pos=64%><color=#94A3B8>Bare grey quads & no light fixtures</color>\n" +
                "<color=#FDA4AF><b>02. DMX & Strobe-Safe</b></color><pos=24%><color=#6EE7B7>6 Synced DMX Presets + Local Comfort</color><pos=64%><color=#94A3B8>Uncontrolled flashing or paid packs</color>\n" +
                "<color=#FDA4AF><b>03. Live DJ & Auto-DJ</b></color><pos=24%><color=#6EE7B7>HTTPS Push-HLS + 24/7 Timetable</color><pos=64%><color=#94A3B8>External RTMP server + manual play</color>\n" +
                "<color=#FDA4AF><b>04. Audio Polish</b></color><pos=24%><color=#6EE7B7>0.6s Fade + Audio Zones + DSP Pitch/Norm</color><pos=64%><color=#94A3B8>Abrupt audio cuts & uneven volume</color>\n" +
                "<color=#FDA4AF><b>05. Loop & A-B Repeat</b></color><pos=24%><color=#6EE7B7>3-State Loop + Synced A-B Repeat</color><pos=64%><color=#94A3B8>Single binary loop toggle only</color>\n" +
                "<color=#FDA4AF><b>06. Branding Engine v2</b></color><pos=24%><color=#6EE7B7>Smart Atlas + Brand-Kits + Stinger + 9 Shaders</color><pos=64%><color=#94A3B8>Static idle texture; re-upload needed</color>\n" +
                "<color=#FDA4AF><b>07. White-Label & OBS</b></color><pos=24%><color=#6EE7B7>Branded PWA + OBS Overlay + Brand-Drop</color><pos=64%><color=#94A3B8>No mobile app or stream overlay</color>\n" +
                "<color=#FDA4AF><b>08. Library & Radio</b></color><pos=24%><color=#6EE7B7>Jellyfin/Plex/Subsonic + 40k Radio</color><pos=64%><color=#94A3B8>Manual single-URL pasting</color>\n" +
                "<color=#FDA4AF><b>09. Karaoke & Visuals</b></color><pos=24%><color=#6EE7B7>3-Line Lyrics + AudioLink + Fallback</color><pos=64%><color=#94A3B8>Black screen; no karaoke or fallback</color>\n" +
                "<color=#FDA4AF><b>10. Creator Event-API</b></color><pos=24%><color=#6EE7B7>8 Named Scene Layers + Lighting & Merch</color><pos=64%><color=#94A3B8>Custom hacks or no lighting hooks</color>",
                "Direct-First Offline Safety Combined With 48 Studio 3D Prefabs, Branding Engine v2, Brand-Kits, HD Intro Stinger, Remote Moderation & Lightshow Suite",
                mat,
                false,
                null,
                31f);

            // 13. South Creator Expo Rear Wall Right (facing +Z puts -X on the right, clear of 4.4m center Pavilion portal!)
            CreateInfoBoard(
                expoBoardsRoot.transform,
                "Board_08_ForCreators",
                new Vector3(-5.6f, 2.45f, -32.15f),
                new Vector3(0f, 180f, 0f),
                new Vector2(5.2f, 2.65f),
                cyan,
                "08 / FOR WORLD CREATORS -- 48 DROP-IN 3D PREFABS & 1-CLICK AUTO-ATTACH",
                "Install com.vrvideo.player v3.0.6 via VRChat Creator Companion",
                "Click <b>Add to VCC</b> at <b>generablack.github.io/VR-Video</b> to install <b>com.vrvideo.player v3.0.6</b> (9 Quest-safe Branding Shaders + 27 Blender PBR models + NS8 Cockpit Branding Studio v2) and drop in <b>48 self-contained 3D Prefabs</b> (all 4 All-In-One Rigs ship pre-baked with https://vrvideo.bls-isp.net!):\n\n" +
                "  <color=#7DD3FC><b>4 Rigs + 8 Add-Ons + 13 Branding + 10 Venue Furniture + 7 Lightshow + 6 Moderation Prefabs:</b></color> Walk south through the center portal into the <b>Branding Engine v2 Pavilion</b> to inspect <b>PhotoWall</b>, <b>SelfieFrame</b>, <b>Holo3D</b>, <b>LogoGobo</b>, <b>ConfettiDrop</b>, <b>LedTickerRing</b>, <b>FestivalFlag</b>, <b>WelcomeArch</b>, <b>MerchGlowstick</b>, <b>StandingInfoTotem</b>, <b>DjBooth_Branded</b>, <b>BarCounter</b>, <b>TalkPanelDesk</b>, <b>SponsorBackwall</b>, <b>VipLoungeSofa</b>, <b>KaraokeMicStand</b>, <b>ExpoBoothModule</b>, <b>AudioZoneTrigger</b>, <b>NowPlayingBoard</b> & <b>MirrorToggleStation</b>!\n" +
                "  <color=#7DD3FC><b>1-Click Auto-Attach & Overhauled Staff Wristband:</b></color> Every prefab auto-wires to <b>VRVideoVenueThemeDriver</b>, <b>VRVideoClubLightshowDriver</b> & <b>VRVideoPlayerCore</b>; ergonomic 12-segment <b>Staff Wristband</b> features 4 in-world fit presets, crisp LEAD/STAFF text & live group logo!\n\n" +
                "<color=#7DD3FC><b>Public World 1-Domain Setup:</b></color> Add ONE domain (<b>vrvideo.bls-isp.net</b> or your NS8 host) to <b>Video Player Allowed Domains</b> on <b>vrchat.com</b>.\n" +
                "  1-Click VCC: <b>generablack.github.io/VR-Video</b>   |   GitHub: <b>github.com/GeneraBlack/VR-Video</b>   |   NS8 Forge: <b>github.com/BLS-ISP/ns8-nethforge</b>",
                "Unity 2022.3.22f1  |  VRChat Worlds SDK 3.10+  |  UdonSharp 1.x  |  48 Quest-Safe Prefabs",
                mat,
                false,
                null);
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
            MaterialPalette mat,
            bool addFloorStand,
            Material standLedMat,
            float bodyMaxFontSize = 42f)
        {
            const float pixelsPerMeter = 400f;
            float pxW = metersSize.x * pixelsPerMeter;
            float pxH = metersSize.y * pixelsPerMeter;

            GameObject boardRoot = new GameObject(name);
            boardRoot.transform.SetParent(parent, false);
            boardRoot.transform.localPosition = pos;
            boardRoot.transform.localRotation = Quaternion.Euler(euler);

            // Museum-grade dark matte bezel + subtle chamfered gunmetal backing frame (+localZ behind canvas)
            CreateBox(
                boardRoot.transform,
                "Bezel",
                new Vector3(0f, 0f, 0.045f),
                new Vector3(metersSize.x + 0.14f, metersSize.y + 0.14f, 0.07f),
                mat.BezelDark,
                Vector3.zero,
                addFloorStand,
                addFloorStand);

            CreateBox(
                boardRoot.transform,
                "OuterTrimFrame",
                new Vector3(0f, 0f, 0.085f),
                new Vector3(metersSize.x + 0.20f, metersSize.y + 0.20f, 0.03f),
                mat.Gunmetal,
                Vector3.zero,
                false,
                false);

            if (addFloorStand)
            {
                float bezelHalfH = (metersSize.y + 0.14f) * 0.5f;
                float legHeight = Mathf.Max(0.25f, pos.y - bezelHalfH);
                float legCenterY = -bezelHalfH - (legHeight * 0.5f);
                float legOffsetX = metersSize.x * 0.34f;
                CreateBox(boardRoot.transform, "StandLegLeft", new Vector3(-legOffsetX, legCenterY, 0.055f), new Vector3(0.09f, legHeight, 0.09f), mat.Gunmetal, Vector3.zero, true, true);
                CreateBox(boardRoot.transform, "StandLegRight", new Vector3(legOffsetX, legCenterY, 0.055f), new Vector3(0.09f, legHeight, 0.09f), mat.Gunmetal, Vector3.zero, true, true);
                CreateBox(boardRoot.transform, "StandBaseWalnut", new Vector3(0f, -pos.y + 0.04f, 0.055f), new Vector3(metersSize.x * 0.84f, 0.08f, 0.46f), mat.WalnutTrim, Vector3.zero, true, true);
                if (standLedMat != null)
                {
                    CreateBox(boardRoot.transform, "StandBaseLed", new Vector3(0f, -pos.y + 0.015f, -0.175f), new Vector3(metersSize.x * 0.78f, 0.02f, 0.02f), standLedMat, Vector3.zero, false, false);
                }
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

            // Deep dark-glass panel backdrop
            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.048f, 0.068f, 0.112f, 0.98f);

            // Subtle border frame lines around perimeter
            Color borderHairline = new Color(accentColor.r, accentColor.g, accentColor.b, 0.28f);
            CreateUiRectImage(canvasObj.transform, "BorderLeft", new Vector2(0f, 0f), new Vector2(0f, 1f), Vector2.zero, new Vector2(4f, 0f), borderHairline);
            CreateUiRectImage(canvasObj.transform, "BorderRight", new Vector2(1f, 0f), new Vector2(1f, 1f), new Vector2(-4f, 0f), Vector2.zero, borderHairline);

            // Top glowing accent bar
            CreateUiRectImage(
                canvasObj.transform,
                "TopAccentBar",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(0f, -15f),
                Vector2.zero,
                accentColor);

            // Tinted pill badge backdrop + solid left accent pip
            CreateUiRectImage(
                canvasObj.transform,
                "BadgePillBg",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(56f, -72f),
                new Vector2(-56f, -26f),
                new Color(accentColor.r, accentColor.g, accentColor.b, 0.13f));
            CreateUiRectImage(
                canvasObj.transform,
                "BadgePillStripe",
                new Vector2(0f, 1f),
                new Vector2(0f, 1f),
                new Vector2(56f, -72f),
                new Vector2(64f, -26f),
                accentColor);

            TextMeshProUGUI badgeTmp = CreateBoardText(
                canvasObj.transform,
                "Badge",
                badge,
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(78f, -76f),
                new Vector2(-68f, -26f),
                26f,
                accentColor,
                FontStyles.Bold,
                TextAlignmentOptions.MidlineLeft,
                true,
                18f,
                28f);
            badgeTmp.characterSpacing = 3.5f;

            // Main board headline
            CreateBoardText(
                canvasObj.transform,
                "Headline",
                headline,
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(58f, -158f),
                new Vector2(-58f, -82f),
                48f,
                Color.white,
                FontStyles.Bold,
                TextAlignmentOptions.MidlineLeft,
                true,
                26f,
                54f);

            // Horizontal header divider
            CreateUiRectImage(
                canvasObj.transform,
                "HeaderDivider",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(58f, -172f),
                new Vector2(-58f, -169f),
                new Color(accentColor.r, accentColor.g, accentColor.b, 0.45f));

            // Main rich-text body with generous margins & auto-size guard against overflow
            TextMeshProUGUI bodyTmp = CreateBoardText(
                canvasObj.transform,
                "Body",
                bodyRichText,
                new Vector2(0f, 0f),
                new Vector2(1f, 1f),
                new Vector2(58f, 92f),
                new Vector2(-58f, -190f),
                Mathf.Min(36f, bodyMaxFontSize),
                new Color(0.92f, 0.94f, 0.98f, 1f),
                FontStyles.Normal,
                TextAlignmentOptions.TopLeft,
                true,
                20f,
                bodyMaxFontSize);
            bodyTmp.lineSpacing = bodyMaxFontSize < 35f ? 18f : 14f;
            bodyTmp.paragraphSpacing = 10f;

            // Subtle elevated footer strip
            CreateUiRectImage(
                canvasObj.transform,
                "FooterBar",
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                Vector2.zero,
                new Vector2(0f, 74f),
                new Color(0.082f, 0.112f, 0.178f, 1f));
            CreateUiRectImage(
                canvasObj.transform,
                "FooterTopLine",
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                new Vector2(0f, 73f),
                new Vector2(0f, 75f),
                new Color(accentColor.r, accentColor.g, accentColor.b, 0.35f));

            CreateBoardText(
                canvasObj.transform,
                "Footer",
                footerText,
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                new Vector2(58f, 12f),
                new Vector2(-58f, 64f),
                24f,
                new Color(0.74f, 0.84f, 0.95f, 1f),
                FontStyles.Bold,
                TextAlignmentOptions.MidlineLeft,
                true,
                16f,
                26f);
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
            MaterialPalette mat)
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
                new Vector3(0f, 0f, 0.04f),
                new Vector3(metersSize.x + 0.08f, metersSize.y + 0.08f, 0.05f),
                mat.BezelDark,
                Vector3.zero,
                false,
                false);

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
            bg.color = new Color(0.050f, 0.070f, 0.118f, 0.97f);

            CreateUiRectImage(
                canvasObj.transform,
                "AccentStrip",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(0f, -9f),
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
                16f,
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
                new Color(0.76f, 0.87f, 0.98f, 1f),
                FontStyles.Normal,
                TextAlignmentOptions.Center,
                true,
                13f,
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
            tmp.overflowMode = TextOverflowModes.Ellipsis;
            tmp.enableAutoSizing = autoSize;
            if (autoSize)
            {
                tmp.fontSizeMin = minSize;
                tmp.fontSizeMax = maxSize;
            }
            return tmp;
        }

        // ------------------------------------------------------------------
        // Scene Primitives, Lighting, TMP & UdonSharp Compilation Helpers
        // ------------------------------------------------------------------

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
            r.shadowCastingMode = ShadowCastingMode.Off;
            if (mat != null) r.sharedMaterial = mat;
            return r;
        }

        private static GameObject CreateBox(
            Transform parent,
            string name,
            Vector3 pos,
            Vector3 scale,
            Material mat,
            Vector3 euler,
            bool keepCollider,
            bool castShadows)
        {
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = name;
            box.transform.SetParent(parent, false);
            box.transform.localPosition = pos;
            box.transform.localRotation = Quaternion.Euler(euler);
            box.transform.localScale = scale;
            box.isStatic = true;
            GameObjectUtility.SetStaticEditorFlags(
                box,
                StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
            if (!keepCollider)
            {
                Collider col = box.GetComponent<Collider>();
                if (col != null) UnityEngine.Object.DestroyImmediate(col);
            }
            Renderer r = box.GetComponent<Renderer>();
            if (r != null)
            {
                r.shadowCastingMode = castShadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
                if (mat != null)
                {
                    r.sharedMaterial = mat;
                }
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
            l.shadowStrength = 0.45f;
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
            l.shadows = LightShadows.None;
        }

        // ------------------------------------------------------------------
        // Showcase Props: Sculpted 3D Bar/DJ Monitor, Portable Remote + QR Stand, 3D Prefab Showroom & Club Rings
        // ------------------------------------------------------------------

        private static Renderer BuildBarDjPreviewMonitor(
            Transform envParent,
            Transform rigParent,
            Renderer mainScreenRenderer,
            MaterialPalette mat,
            out Renderer ambilightStripRenderer)
        {
            GameObject station = new GameObject("BarDjPreviewMonitorStation");
            station.transform.SetParent(envParent, false);
            station.transform.localPosition = new Vector3(-2.72f, 0f, -1.90f);
            station.transform.localRotation = Quaternion.Euler(0f, 26f, 0f);

            // Waist-high walnut & gunmetal architectural counter plinth (top at y = 0.88m)
            CreateBox(station.transform, "CounterBase", new Vector3(0f, 0.04f, 0f), new Vector3(1.12f, 0.08f, 0.50f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(station.transform, "StandLed", new Vector3(0f, 0.02f, -0.255f), new Vector3(0.98f, 0.02f, 0.015f), mat.LedViolet, Vector3.zero, false, false);
            CreateBox(station.transform, "CounterBody", new Vector3(0f, 0.46f, 0f), new Vector3(1.04f, 0.76f, 0.44f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(station.transform, "CounterTop", new Vector3(0f, 0.86f, 0f), new Vector3(1.16f, 0.04f, 0.52f), mat.WalnutTrim, Vector3.zero, true, true);

            // Sculpted 3D Bar/DJ Secondary Monitor (VRV_SecondaryMonitor.fbx) seated cleanly at y = 0.88m
            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_SecondaryMonitor",
                station.transform,
                new Vector3(0f, 0.88f, 0f),
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            GameObject screenQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            screenQuad.name = "BarDjPreviewScreen";
            screenQuad.transform.SetParent(rigParent, false);
            screenQuad.transform.position = station.transform.TransformPoint(new Vector3(0f, 0.88f + 0.62f, -0.03f));
            screenQuad.transform.rotation = station.transform.rotation;
            screenQuad.transform.localScale = new Vector3(1.60f, 0.90f, 1f);
            Collider col = screenQuad.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            Renderer r = screenQuad.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                r.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            ambilightStripRenderer = CreateAmbilightQuad(
                station.transform,
                "BarDjAmbilightStrip",
                new Vector3(0f, 0.88f + 0.62f, 0.042f),
                Vector3.zero,
                new Vector3(1.72f, 1.02f, 1f),
                mat.StageAmbilight);

            CreateCompactBanner(
                station.transform,
                "BarDjPreviewPlaque",
                new Vector3(0f, 2.16f, -0.02f),
                Vector3.zero,
                new Vector2(1.56f, 0.24f),
                new Color(0.68f, 0.38f, 0.98f, 1f),
                "BAR / DJ SECONDARY MONITOR (16:9)",
                "VRVideo_SecondaryScreen_TV.prefab  |  secondaryScreens[]",
                mat);

            return r;
        }

        private static Renderer BuildPrefabShowroom(
            Transform expoEnvParent,
            Transform rigParent,
            Renderer mainScreenRenderer,
            MaterialPalette mat,
            out List<GameObject> showroomBrandingObjects)
        {
            showroomBrandingObjects = new List<GameObject>();
            GameObject showroom = new GameObject("PrefabHardwareShowroom");
            showroom.transform.SetParent(expoEnvParent, false);

            // Low architectural showroom island in South Creator Expo Hall (centered around X = -0.35, Z = [-28.10, -26.10], facing +Z toward entrance!)
            CreateBox(showroom.transform, "ShowroomPlinth", new Vector3(-0.35f, 0.03f, -27.10f), new Vector3(10.80f, 0.06f, 2.00f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(showroom.transform, "ShowroomPlinthLedFront", new Vector3(-0.35f, 0.015f, -26.095f), new Vector3(10.68f, 0.024f, 0.02f), mat.LedEmerald, Vector3.zero, false, false);

            // 1. VRVideo_WallMountTV Hardware mounted on an angled freestanding Gallery Display Wall at (+8.75, 0, -27.20) in the left showcase flank (completely clear of Board_07_Comparison!)
            GameObject wallTvMount = new GameObject("Showroom_WallMountTV");
            wallTvMount.transform.SetParent(showroom.transform, false);
            wallTvMount.transform.localPosition = new Vector3(8.75f, 0f, -27.20f);
            wallTvMount.transform.localRotation = Quaternion.Euler(0f, 134f, 0f);

            CreateBox(wallTvMount.transform, "WallMountGalleryBack", new Vector3(0f, 1.90f, 0.14f), new Vector3(2.85f, 3.80f, 0.22f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(wallTvMount.transform, "WallMountGallerySlats", new Vector3(0f, 1.90f, 0.02f), new Vector3(2.62f, 3.56f, 0.04f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(wallTvMount.transform, "WallMountGalleryLed", new Vector3(0f, 3.74f, 0.01f), new Vector3(2.62f, 0.03f, 0.02f), mat.LedCyan, Vector3.zero, false, false);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_WallTV_Frame",
                wallTvMount.transform,
                new Vector3(0f, 2.38f, 0f),
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                false);
            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_WallControlDock",
                wallTvMount.transform,
                new Vector3(0f, 1.05f, 0f),
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            // Live mirrored Wall-Mount TV display quad wired into secondaryScreens[]
            GameObject wallTvQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            wallTvQuad.name = "ShowroomWallTvScreen";
            wallTvQuad.transform.SetParent(rigParent, false);
            wallTvQuad.transform.position = wallTvMount.transform.TransformPoint(new Vector3(0f, 2.38f, -0.09f));
            wallTvQuad.transform.rotation = wallTvMount.transform.rotation;
            wallTvQuad.transform.localScale = new Vector3(2.40f, 1.35f, 1f);
            Collider wtCol = wallTvQuad.GetComponent<Collider>();
            if (wtCol != null) UnityEngine.Object.DestroyImmediate(wtCol);
            Renderer wallTvRenderer = wallTvQuad.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                wallTvRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            CreateCompactBanner(
                wallTvMount.transform,
                "ShowroomWallTvPlaque",
                new Vector3(0f, 3.36f, -0.04f),
                Vector3.zero,
                new Vector2(2.30f, 0.30f),
                new Color(0.22f, 0.78f, 0.98f, 1f),
                "VRVideo_WallMountTV.prefab  (Z = 0 Wall Pivot)",
                "VRV_WallTV_Frame + VRV_WallControlDock  |  Live 16:9 Mirror",
                mat);

            // 2. VRV_Brand_VenueConsole + VRV_Club_SubStack + VRV_Club_DJBooth + VRV_ModernGlass_Pedestal + Club Lightshow Fixture Plinths on centered island (y = 0.06m)
            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Brand_VenueConsole",
                showroom.transform,
                new Vector3(-4.65f, 0.06f, -27.10f),
                new Vector3(0f, 170f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Club_SubStack",
                showroom.transform,
                new Vector3(-3.25f, 0.06f, -27.10f),
                new Vector3(0f, 168f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Club_DJBooth",
                showroom.transform,
                new Vector3(-1.55f, 0.06f, -27.10f),
                new Vector3(0f, 180f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_ModernGlass_Pedestal",
                showroom.transform,
                new Vector3(0.15f, 0.06f, -27.05f),
                new Vector3(0f, 192f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            // Showcase Plinths for the v2.5.0 Club Lightshow Fixtures (with volumetric cones disabled for clean museum display)
            CreateBox(showroom.transform, "LightshowFixturePlinthA", new Vector3(1.55f, 0.36f, -27.10f), new Vector3(0.76f, 0.60f, 0.76f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(showroom.transform, "LightshowFixturePlinthB", new Vector3(2.65f, 0.36f, -27.10f), new Vector3(0.76f, 0.60f, 0.76f), mat.Gunmetal, Vector3.zero, true, true);
            GameObject showcaseMh = VRVideoSetupWindow.CreateMovingHeadBeamPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false, 0f, -24f, 0.0f);
            showcaseMh.name = "Showroom_MovingHead_Display";
            showcaseMh.transform.SetParent(showroom.transform, false);
            showcaseMh.transform.localPosition = new Vector3(1.55f, 0.66f, -27.10f);
            showcaseMh.transform.localRotation = Quaternion.Euler(0f, 180f, 180f);
            DisableDisplayBeamCones(showcaseMh);

            GameObject showcaseLaser = VRVideoSetupWindow.CreateLaserArrayBarPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            showcaseLaser.name = "Showroom_LaserArray_Display";
            showcaseLaser.transform.SetParent(showroom.transform, false);
            showcaseLaser.transform.localPosition = new Vector3(2.65f, 0.86f, -27.10f);
            showcaseLaser.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
            DisableDisplayBeamCones(showcaseLaser);

            // 3. Symmetrical Left Showcase Flank: VRVideo_EventBrand_WallSign on angled Gallery Display Wall (-8.75, 0, -27.20)
            GameObject brandWallMount = new GameObject("Showroom_BrandHardwareWall");
            brandWallMount.transform.SetParent(showroom.transform, false);
            brandWallMount.transform.localPosition = new Vector3(-8.75f, 0f, -27.20f);
            brandWallMount.transform.localRotation = Quaternion.Euler(0f, -134f, 0f);

            CreateBox(brandWallMount.transform, "BrandGalleryBack", new Vector3(0f, 1.90f, 0.14f), new Vector3(2.85f, 3.80f, 0.22f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(brandWallMount.transform, "BrandGallerySlats", new Vector3(0f, 1.90f, 0.02f), new Vector3(2.62f, 3.56f, 0.04f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(brandWallMount.transform, "BrandGalleryLed", new Vector3(0f, 3.74f, 0.01f), new Vector3(2.62f, 0.03f, 0.02f), mat.LedEmerald, Vector3.zero, false, false);

            GameObject wallSignPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_EventBrand_WallSign.prefab");
            GameObject showroomWallSign = wallSignPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(wallSignPrefab)
                : VRVideoSetupWindow.CreateEventBrandWallSignPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            showroomWallSign.name = "Showroom_EventBrand_WallSign";
            showroomWallSign.transform.SetParent(brandWallMount.transform, false);
            showroomWallSign.transform.localPosition = new Vector3(0f, 2.02f, 0f);
            showroomWallSign.transform.localRotation = Quaternion.identity;
            showroomBrandingObjects.Add(showroomWallSign);

            CreateCompactBanner(
                brandWallMount.transform,
                "ShowroomBrandWallPlaque",
                new Vector3(0f, 3.36f, -0.04f),
                Vector3.zero,
                new Vector2(2.38f, 0.30f),
                new Color(0.20f, 0.84f, 0.62f, 1f),
                "VRVideo_EventBrand_WallSign.prefab  (Z = 0 Wall Pivot)",
                "VRV_Brand_WallSign.fbx  |  Live 2048px Atlas Poster + Ticker",
                mat);

            // 4. Suspended VRVideo_EventBrand_StageBanner over Showroom Island (with twin rigging rods to ceiling)
            CreateBox(showroom.transform, "ShowroomBannerRodL", new Vector3(-1.40f, 5.75f, -27.10f), new Vector3(0.03f, 2.70f, 0.03f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(showroom.transform, "ShowroomBannerRodR", new Vector3(0.70f, 5.75f, -27.10f), new Vector3(0.03f, 2.70f, 0.03f), mat.Gunmetal, Vector3.zero, false, false);
            GameObject bannerPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_EventBrand_StageBanner.prefab");
            GameObject showroomBanner = bannerPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(bannerPrefab)
                : VRVideoSetupWindow.CreateEventBrandStageBannerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            showroomBanner.name = "Showroom_EventBrand_StageBanner";
            showroomBanner.transform.SetParent(showroom.transform, false);
            showroomBanner.transform.localPosition = new Vector3(-0.35f, 4.45f, -27.10f);
            showroomBanner.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
            showroomBrandingObjects.Add(showroomBanner);

            // Showroom Floor Plaque at front edge of island
            CreateCompactBanner(
                showroom.transform,
                "ShowroomHeaderBanner",
                new Vector3(-0.35f, 0.42f, -25.98f),
                new Vector3(22f, 180f, 0f),
                new Vector2(4.80f, 0.56f),
                new Color(0.20f, 0.84f, 0.62f, 1f),
                "3D PREFAB HARDWARE SHOWROOM  |  v3.0.6",
                "48 Creator Prefabs  |  9 Branding Shaders  |  Walk South Into Branding Engine v2 Pavilion!",
                mat);

            return wallTvRenderer;
        }

        private static VRVideoModerationManager BuildModerationPrefabShowcase(
            Transform expoEnvParent,
            Transform rigParent,
            VRVideoPlayerCore core,
            MaterialPalette mat)
        {
            GameObject modRoot = new GameObject("ModerationPrefabShowcase");
            modRoot.transform.SetParent(rigParent, false);

            // Left Front Expo Bay (Z = -16.80, X = [-9.80, -4.40], facing -Z into the hall, completely clear of Board_01 & CreatorInputsLabPod)
            CreateBox(expoEnvParent, "ModShowcaseDeskPedestal", new Vector3(-7.70f, 0.40f, -16.80f), new Vector3(1.42f, 0.80f, 0.48f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(expoEnvParent, "ModShowcaseDeskLed", new Vector3(-7.70f, 0.785f, -17.045f), new Vector3(1.32f, 0.018f, 0.014f), mat.LedCyan, Vector3.zero, false, false);
            CreateCompactBanner(
                expoEnvParent,
                "ModerationShowcaseLeftPlaque",
                new Vector3(-7.70f, 0.42f, -17.06f),
                Vector3.zero,
                new Vector2(1.26f, 0.32f),
                new Color(0.20f, 0.84f, 0.98f, 1f),
                "MODERATION PREFABS (v3.0.6)",
                "Core + CheckInDesk + Clipboard + ComicWarningRig",
                mat);

            GameObject corePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Moderation_Core.prefab");
            GameObject coreObj = corePrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(corePrefab)
                : VRVideoSetupWindow.CreateModerationCorePrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            coreObj.name = "VRVideo_Moderation_Core";
            coreObj.transform.SetParent(modRoot.transform, false);
            coreObj.transform.localPosition = new Vector3(-4.60f, 0.0f, -16.80f);
            coreObj.transform.localRotation = Quaternion.identity;

            GameObject handheldPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Mod_HandheldAndWristband.prefab");
            GameObject handheldObj = handheldPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(handheldPrefab)
                : VRVideoSetupWindow.CreateModHandheldAndWristbandPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            handheldObj.name = "VRVideo_Mod_HandheldAndWristband";
            handheldObj.transform.SetParent(modRoot.transform, false);
            handheldObj.transform.localPosition = new Vector3(-5.90f, 0.0f, -16.80f);
            handheldObj.transform.localRotation = Quaternion.identity;

            GameObject deskPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_ModConsole_CheckInDesk.prefab");
            GameObject deskObj = deskPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(deskPrefab)
                : VRVideoSetupWindow.CreateModConsoleCheckInDeskPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            deskObj.name = "VRVideo_ModConsole_CheckInDesk";
            deskObj.transform.SetParent(modRoot.transform, false);
            deskObj.transform.localPosition = new Vector3(-7.70f, 0.80f, -16.80f);
            deskObj.transform.localRotation = Quaternion.identity;

            GameObject warnPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Mod_ComicWarningRig.prefab");
            GameObject warnObj = warnPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(warnPrefab)
                : VRVideoSetupWindow.CreateModComicWarningRigPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            warnObj.name = "VRVideo_Mod_ComicWarningRig";
            warnObj.transform.SetParent(modRoot.transform, false);
            warnObj.transform.localPosition = new Vector3(-9.50f, 0.0f, -16.80f);
            warnObj.transform.localRotation = Quaternion.identity;

            // Right Front Expo Bay (Z = [-19.8, -16.0], X = [+4.95, +10.30], clear of Board_04 & CreatorOutputsLabPod)
            GameObject boothPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_ModConsole_ControlBooth.prefab");
            GameObject boothObj = boothPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(boothPrefab)
                : VRVideoSetupWindow.CreateModConsoleControlBoothPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            boothObj.name = "VRVideo_ModConsole_ControlBooth";
            boothObj.transform.SetParent(modRoot.transform, false);
            boothObj.transform.localPosition = new Vector3(5.80f, 0.0f, -16.80f);
            boothObj.transform.localRotation = Quaternion.identity;

            GameObject barrierPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Mod_StaffBarrier_And_Banner.prefab");
            GameObject barrierObj = barrierPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(barrierPrefab)
                : VRVideoSetupWindow.CreateModStaffBarrierAndBannerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            barrierObj.name = "VRVideo_Mod_StaffBarrier_And_Banner";
            barrierObj.transform.SetParent(modRoot.transform, false);
            barrierObj.transform.localPosition = new Vector3(9.00f, 0.0f, -17.90f);
            barrierObj.transform.localRotation = Quaternion.identity;
            barrierObj.transform.localScale = new Vector3(0.75f, 0.75f, 0.75f);

            // Disable standalone trigger eject zones on the public Showcase instance so guests can walk freely
            Transform spawnZoneTf = barrierObj.transform.Find("SpawnSafeZone_Box");
            if (spawnZoneTf != null)
            {
                BoxCollider bc = spawnZoneTf.GetComponent<BoxCollider>();
                if (bc != null) bc.enabled = false;
            }
            Transform boothZoneTf = barrierObj.transform.Find("ControlBooth_Box");
            if (boothZoneTf != null)
            {
                BoxCollider bc = boothZoneTf.GetComponent<BoxCollider>();
                if (bc != null) bc.enabled = false;
            }

            CreateCompactBanner(
                expoEnvParent,
                "ModerationShowcaseRightPlaque",
                new Vector3(9.00f, 0.28f, -20.05f),
                new Vector3(18f, 0f, 0f),
                new Vector2(2.30f, 0.32f),
                new Color(0.98f, 0.68f, 0.22f, 1f),
                "HOST CONTROL BOOTH & STAFF BARRIER (v3.0.6)",
                "VRVideo_ModConsole_ControlBooth + VRVideo_Mod_StaffBarrier_And_Banner",
                mat);

            VRVideoModerationManager modMgr = coreObj.GetComponentInChildren<VRVideoModerationManager>(true);
            if (modMgr != null)
            {
                VRVideoSetupWindow.AutoWireSceneModerationSubsystems(modMgr);
                modMgr.vrVideoCore = core;
                modMgr.spawnSafeZoneBox = null;
                modMgr.controlBoothBox = null;
                modMgr.controlBoothStaffOnly = false;
                modMgr.spawnProtectionEnabled = false;
                // Keep ControlPanelCanvas unlocked for Showcase visitors; core still enforces Kill-Switch & blockedUsers[]
                modMgr.controlBoothGraphicRaycasters = new GraphicRaycaster[0];
                modMgr.controlBoothColliders = new Collider[0];
                modMgr.controlBoothUdonBehaviours = new UdonBehaviour[0];
                UdonSharpEditorUtility.CopyProxyToUdon(modMgr);
                EditorUtility.SetDirty(modMgr);
            }

            return modMgr;
        }

        private static void DisableDisplayBeamCones(GameObject fixtureRoot)
        {
            if (fixtureRoot == null) return;
            Renderer[] rens = fixtureRoot.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < rens.Length; i++)
            {
                Renderer r = rens[i];
                if (r == null) continue;
                string n = r.gameObject.name;
                string shaderName = r.sharedMaterial != null && r.sharedMaterial.shader != null
                    ? r.sharedMaterial.shader.name
                    : string.Empty;
                if (n.IndexOf("Beam", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    n.IndexOf("Cone", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    n.IndexOf("LaserPlane", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    n.IndexOf("Volumetric", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    shaderName.IndexOf("Beam", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    shaderName.IndexOf("Laser", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    r.gameObject.SetActive(false);
                }
            }
        }

        private static VRVideoPortableRemote BuildPortableRemoteLoungeStation(
            Transform envParent,
            Transform rigParent,
            VRVideoPlayerCore core,
            VRVideoAudioLinkBridge audioBridge,
            VRVideoRemoteClient remote,
            MaterialPalette mat,
            out VRVideoQrStand qrStandOut)
        {
            qrStandOut = null;

            GameObject table = new GameObject("PortableRemoteSideTable");
            table.transform.SetParent(envParent, false);
            table.transform.localPosition = new Vector3(2.25f, 0f, -2.50f);
            table.transform.localRotation = Quaternion.Euler(0f, -24f, 0f);

            // Widened walnut & gunmetal lounge side table holding Magnetic Tablet Dock + Tabletop QR Stand (top at y = 0.785m)
            CreateBox(table.transform, "TablePlinth", new Vector3(0f, 0.03f, 0f), new Vector3(0.86f, 0.06f, 0.46f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(table.transform, "TablePedestal", new Vector3(0f, 0.40f, 0f), new Vector3(0.22f, 0.70f, 0.16f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(table.transform, "TableTop", new Vector3(0f, 0.76f, 0f), new Vector3(1.04f, 0.05f, 0.52f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(table.transform, "DockLedStrip", new Vector3(0f, 0.76f, -0.265f), new Vector3(0.92f, 0.018f, 0.015f), mat.LedCyan, Vector3.zero, false, false);

            CreateCompactBanner(
                table.transform,
                "PortableRemotePlaque",
                new Vector3(0f, 0.46f, -0.18f),
                Vector3.zero,
                new Vector2(0.88f, 0.22f),
                new Color(0.20f, 0.84f, 0.62f, 1f),
                "PORTABLE REMOTE + TABLETOP QR STAND",
                "VRVideo_PortableRemote & VRVideo_QRStand_Tabletop",
                mat);

            // 1. Upgraded VRVideo_PortableRemote.prefab (Magnetic Charging Dock + Unibody Aluminum Tablet seated at y = 0.785m)
            GameObject remotePrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Packages/com.vrvideo.player/Runtime/Prefabs/VRVideo_PortableRemote.prefab");
            GameObject remoteObj = remotePrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(remotePrefab)
                : VRVideoSetupWindow.CreatePortableRemotePrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            remoteObj.name = "VRVideo_PortableRemote";
            remoteObj.transform.SetParent(rigParent, true);
            remoteObj.transform.position = table.transform.TransformPoint(new Vector3(-0.19f, 0.785f, 0.02f));
            remoteObj.transform.rotation = table.transform.rotation;

            VRVideoPortableRemote pr = remoteObj.GetComponentInChildren<VRVideoPortableRemote>(true);
            if (pr != null)
            {
                pr.core = core;
                pr.audioLinkBridge = audioBridge;
                pr.remoteClient = remote;
                UdonSharpEditorUtility.CopyProxyToUdon(pr);
                EditorUtility.SetDirty(pr);
            }

            // 2. Live VRVideo_QRStand_Tabletop.prefab right beside the charging dock
            GameObject qrPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Packages/com.vrvideo.player/Runtime/Prefabs/VRVideo_QRStand_Tabletop.prefab");
            GameObject qrObj = qrPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(qrPrefab)
                : VRVideoSetupWindow.CreateQrStandPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            qrObj.name = "VRVideo_QRStand_Tabletop";
            qrObj.transform.SetParent(rigParent, true);
            qrObj.transform.position = table.transform.TransformPoint(new Vector3(0.28f, 0.785f, 0.02f));
            qrObj.transform.rotation = table.transform.rotation * Quaternion.Euler(0f, -10f, 0f);

            VRVideoQrStand qrStand = qrObj.GetComponentInChildren<VRVideoQrStand>(true);
            if (qrStand != null)
            {
                qrStand.core = core;
                qrStand.remoteClient = remote;
                UdonSharpEditorUtility.CopyProxyToUdon(qrStand);
                EditorUtility.SetDirty(qrStand);
                qrStandOut = qrStand;
            }

            return pr;
        }

        private static void BuildThresholdSaddle(
            Transform parent,
            string name,
            float xPos,
            float zCenter,
            Material bodyMat,
            Material accentMat)
        {
            GameObject saddle = new GameObject(name);
            saddle.transform.SetParent(parent, false);
            // Beveled threshold saddle strip cleanly spanning doorway seam (7mm top clearance -> zero Z-fighting!)
            CreateBox(saddle.transform, "SaddleBase", new Vector3(xPos, 0.004f, zCenter), new Vector3(0.16f, 0.008f, 3.78f), bodyMat, Vector3.zero, false, false);
            CreateBox(saddle.transform, "SaddleBevelAccent", new Vector3(xPos, 0.0115f, zCenter), new Vector3(0.055f, 0.007f, 3.74f), accentMat, Vector3.zero, false, false);
        }

        private static void MarkDynamicEmissiveAndCollect(GameObject go, List<Renderer> list)
        {
            if (go == null) return;
            go.isStatic = false;
            GameObjectUtility.SetStaticEditorFlags(go, (StaticEditorFlags)0);
            if (list == null) return;
            Renderer r = go.GetComponent<Renderer>();
            if (r != null && !list.Contains(r))
            {
                list.Add(r);
            }
        }

        private static void BuildCinemaPosterLightbox(
            Transform parent,
            string name,
            Vector3 pos,
            Vector3 euler,
            Color accentColor,
            string badge,
            string title,
            string subtitle,
            MaterialPalette mat,
            List<Renderer> cinemaEmissiveRenderers = null)
        {
            GameObject box = new GameObject(name);
            box.transform.SetParent(parent, false);
            box.transform.localPosition = pos;
            box.transform.localRotation = Quaternion.Euler(euler);

            // Walnut outer molding + dark bezel + brass fillet + overhead gallery light hood (rear at localZ = 0, faces -Z)
            CreateBox(box.transform, "WalnutFrame", new Vector3(0f, 0f, -0.025f), new Vector3(1.52f, 2.22f, 0.05f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(box.transform, "InnerBezel", new Vector3(0f, 0f, -0.055f), new Vector3(1.38f, 2.08f, 0.025f), mat.BezelDark, Vector3.zero, false, false);
            CreateBox(box.transform, "BrassFilletTop", new Vector3(0f, 1.03f, -0.068f), new Vector3(1.34f, 0.022f, 0.014f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(box.transform, "BrassFilletBot", new Vector3(0f, -1.03f, -0.068f), new Vector3(1.34f, 0.022f, 0.014f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(box.transform, "PictureLightHood", new Vector3(0f, 1.18f, -0.13f), new Vector3(0.76f, 0.045f, 0.14f), mat.BrassAccent, Vector3.zero, false, false);
            GameObject picGlow = CreateBox(box.transform, "PictureLightGlow", new Vector3(0f, 1.155f, -0.14f), new Vector3(0.68f, 0.018f, 0.06f), mat.LedWarmGold, Vector3.zero, false, false);
            MarkDynamicEmissiveAndCollect(picGlow, cinemaEmissiveRenderers);

            const float ppm = 400f;
            const float w = 1.26f;
            const float h = 1.96f;
            GameObject canvasObj = new GameObject("PosterCanvas");
            canvasObj.transform.SetParent(box.transform, false);
            canvasObj.transform.localPosition = new Vector3(0f, 0f, -0.078f);
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(1f / ppm, 1f / ppm, 1f / ppm);

            Canvas c = canvasObj.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(w * ppm, h * ppm);

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.055f, 0.050f, 0.075f, 0.98f);

            CreateUiRectImage(canvasObj.transform, "TopGlow", new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(0f, -14f), Vector2.zero, accentColor);
            CreateUiRectImage(canvasObj.transform, "BotGlow", new Vector2(0f, 0f), new Vector2(1f, 0f), Vector2.zero, new Vector2(0f, 14f), accentColor);
            CreateUiRectImage(canvasObj.transform, "FeatureBand", new Vector2(0.08f, 0.34f), new Vector2(0.92f, 0.68f), Vector2.zero, Vector2.zero, new Color(accentColor.r, accentColor.g, accentColor.b, 0.18f));
            CreateUiRectImage(canvasObj.transform, "FeatureAccentLeft", new Vector2(0.08f, 0.34f), new Vector2(0.10f, 0.68f), Vector2.zero, Vector2.zero, accentColor);

            CreateBoardText(canvasObj.transform, "Badge", badge, new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(28f, -108f), new Vector2(-28f, -32f),
                26f, accentColor, FontStyles.Bold, TextAlignmentOptions.Center, true, 16f, 28f);
            CreateBoardText(canvasObj.transform, "Title", title, new Vector2(0.08f, 0.36f), new Vector2(0.92f, 0.66f), new Vector2(24f, 14f), new Vector2(-24f, -14f),
                44f, Color.white, FontStyles.Bold, TextAlignmentOptions.Center, true, 22f, 48f);
            CreateBoardText(canvasObj.transform, "Sub", subtitle, new Vector2(0f, 0f), new Vector2(1f, 0.30f), new Vector2(28f, 28f), new Vector2(-28f, -14f),
                24f, new Color(0.92f, 0.86f, 0.72f, 1f), FontStyles.Normal, TextAlignmentOptions.Center, true, 14f, 26f);
        }

        private static void BuildStairHandrailRun(
            Transform parent,
            string name,
            Vector3 startBase,
            Vector3 endBase,
            float railHeight,
            int intermediatePosts,
            MaterialPalette mat)
        {
            GameObject railRoot = new GameObject(name);
            railRoot.transform.SetParent(parent, false);

            int postCount = Math.Max(2, intermediatePosts + 2);
            for (int i = 0; i < postCount; i++)
            {
                float t = i / (float)(postCount - 1);
                Vector3 basePos = Vector3.Lerp(startBase, endBase, t);
                CreateBox(railRoot.transform, "Flange_" + i, basePos + new Vector3(0f, 0.015f, 0f), new Vector3(0.095f, 0.03f, 0.095f), mat.BrassAccent, Vector3.zero, false, false);
                CreateBox(railRoot.transform, "Post_" + i, basePos + new Vector3(0f, railHeight * 0.5f, 0f), new Vector3(0.042f, railHeight, 0.042f), mat.Gunmetal, Vector3.zero, true, false);
                CreateBox(railRoot.transform, "Collar_" + i, basePos + new Vector3(0f, railHeight - 0.04f, 0f), new Vector3(0.060f, 0.03f, 0.060f), mat.BrassAccent, Vector3.zero, false, false);
            }

            Vector3 topStart = startBase + new Vector3(0f, railHeight, 0f);
            Vector3 topEnd = endBase + new Vector3(0f, railHeight, 0f);
            Vector3 midStart = startBase + new Vector3(0f, railHeight * 0.52f, 0f);
            Vector3 midEnd = endBase + new Vector3(0f, railHeight * 0.52f, 0f);

            Vector3 deltaTop = topEnd - topStart;
            float len = deltaTop.magnitude;
            if (len > 0.02f)
            {
                Vector3 euler = Quaternion.LookRotation(deltaTop.normalized, Vector3.up).eulerAngles;
                CreateBox(railRoot.transform, "TopBrassRail", (topStart + topEnd) * 0.5f, new Vector3(0.046f, 0.046f, len + 0.06f), mat.BrassAccent, euler, false, false);
                CreateBox(railRoot.transform, "MidGunmetalRail", (midStart + midEnd) * 0.5f, new Vector3(0.026f, 0.026f, len), mat.Gunmetal, euler, false, false);
            }
        }

        private static void BuildCinemaVelvetCurtainsAndValance(
            Transform parent,
            float centerX,
            float screenZ,
            MaterialPalette mat,
            out Transform curtainLeft,
            out Transform curtainRight)
        {
            GameObject drapes = new GameObject("CinemaVelvetStageDrapes");
            drapes.transform.SetParent(parent, false);
            Material velvetMat = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_CinemaVelvet"))
                ? mat.TestWorldProps["TW_Mat_CinemaVelvet"]
                : mat.WalnutTrim;

            // Motorized Curtain Rail spanning full retracted proscenium travel width
            CreateBox(drapes.transform, "CinemaCurtainRail", new Vector3(centerX, 6.62f, screenZ - 0.24f), new Vector3(13.80f, 0.08f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(drapes.transform, "CinemaCurtainRailBrass", new Vector3(centerX, 6.575f, screenZ - 0.255f), new Vector3(13.76f, 0.025f, 0.03f), mat.BrassAccent, Vector3.zero, false, false);

            // Motorized Crimson Velvet Curtains pivoted cleanly at outer left & right stage edges (span 6.35m inward to centerX; retract completely clear of 9.6m screen)
            GameObject leftPivot = new GameObject("CinemaCurtainLeft");
            leftPivot.transform.SetParent(drapes.transform, false);
            leftPivot.transform.localPosition = new Vector3(centerX - 6.35f, 0f, screenZ - 0.24f);
            leftPivot.isStatic = false;
            curtainLeft = leftPivot.transform;

            GameObject rightPivot = new GameObject("CinemaCurtainRight");
            rightPivot.transform.SetParent(drapes.transform, false);
            rightPivot.transform.localPosition = new Vector3(centerX + 6.35f, 0f, screenZ - 0.24f);
            rightPivot.isStatic = false;
            curtainRight = rightPivot.transform;

            const int pleatCount = 14;
            const float totalSpan = 6.35f;
            float step = totalSpan / pleatCount;
            for (int side = -1; side <= 1; side += 2)
            {
                Transform pivotTf = (side < 0) ? curtainLeft : curtainRight;
                float dir = (side < 0) ? 1f : -1f; // extends inward toward centerX
                for (int p = 0; p < pleatCount; p++)
                {
                    float px = dir * ((p + 0.5f) * step);
                    float pz = (p % 2 == 0) ? -0.048f : 0.042f;
                    float pHeight = 6.22f;
                    GameObject pleat = CreateBox(pivotTf, "CurtainPleat_" + (side < 0 ? "L" : "R") + "_" + p,
                        new Vector3(px, 0.36f + pHeight * 0.5f, pz),
                        new Vector3(step * 1.18f, pHeight, 0.14f),
                        velvetMat,
                        new Vector3(0f, side * ((p % 2 == 0) ? 10f : -10f), 0f),
                        false,
                        false);
                    pleat.isStatic = false;
                    GameObjectUtility.SetStaticEditorFlags(pleat, (StaticEditorFlags)0);
                }

                // Satin brass tieback band tucked neatly on outer gathered bundle
                GameObject tie = CreateBox(pivotTf, "Tieback_" + (side < 0 ? "L" : "R"),
                    new Vector3(dir * 0.42f, 2.35f, -0.01f),
                    new Vector3(0.88f, 0.085f, 0.26f),
                    mat.BrassAccent,
                    Vector3.zero,
                    false,
                    false);
                tie.isStatic = false;
                GameObjectUtility.SetStaticEditorFlags(tie, (StaticEditorFlags)0);
            }

            // Overhead scalloped velvet valance pelmet + brass trim cord framing top of stage
            CreateBox(drapes.transform, "VelvetValanceMain", new Vector3(centerX, 6.84f, screenZ - 0.30f), new Vector3(13.90f, 0.62f, 0.22f), velvetMat, Vector3.zero, false, false);
            for (int s = -6; s <= 6; s++)
            {
                float sx = centerX + s * 1.08f;
                CreateBox(drapes.transform, "ValanceSwag_" + (s + 6),
                    new Vector3(sx, 6.50f, screenZ - 0.33f),
                    new Vector3(1.02f, 0.26f, 0.14f),
                    velvetMat,
                    new Vector3(0f, 0f, (s % 2 == 0) ? 4f : -4f),
                    false,
                    false);
            }
            CreateBox(drapes.transform, "ValanceBrassTrim", new Vector3(centerX, 6.53f, screenZ - 0.42f), new Vector3(13.94f, 0.035f, 0.025f), mat.BrassAccent, Vector3.zero, false, false);
        }

        private static void BuildLeftCinemaTheaterWing(
            Transform envParent,
            Transform rigParent,
            Renderer mainScreenRenderer,
            VRVideoUIController uiCtrl,
            MaterialPalette mat,
            List<AudioSource> speakerSources,
            out Renderer cinemaScreenRenderer,
            out List<Renderer> cinemaAmbilightRenderers,
            out List<Renderer> cinemaEmissiveRenderers,
            out Transform cinemaCurtainLeft,
            out Transform cinemaCurtainRight)
        {
            cinemaAmbilightRenderers = new List<Renderer>();
            cinemaEmissiveRenderers = new List<Renderer>();
            GameObject wing = new GameObject("LeftPrivateCinemaTheater");
            wing.transform.SetParent(envParent, false);

            const float cx = -23.95f;

            // 1. Dark Acoustic Entry Tunnel (strictly X = [-15.450, -12.500], Z = [-11.700, -7.900], H = 3.800m, 0.000m overlap!)
            GameObject tunnel = new GameObject("CinemaEntryTunnel");
            tunnel.transform.SetParent(wing.transform, false);
            CreateBox(tunnel.transform, "TunnelFloor", new Vector3(-13.975f, -0.25f, -9.80f), new Vector3(2.950f, 0.50f, 3.800f), mat.CinemaCarpet, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelCeiling", new Vector3(-13.975f, 4.05f, -9.80f), new Vector3(2.950f, 0.50f, 3.800f), mat.CinemaCeilingDark, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelWallBack", new Vector3(-13.975f, 2.15f, -11.85f), new Vector3(2.950f, 4.30f, 0.30f), mat.CinemaWallDark, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelWallFront", new Vector3(-13.975f, 2.15f, -7.75f), new Vector3(2.950f, 4.30f, 0.30f), mat.CinemaWallDark, Vector3.zero, true, false);
            // Wood slats strictly recessed inside X = [-14.94, -13.01]
            CreateBox(tunnel.transform, "TunnelSlatBack", new Vector3(-13.975f, 1.90f, -11.675f), new Vector3(1.93f, 3.60f, 0.05f), mat.CinemaWoodSlatsDark, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelSlatFront", new Vector3(-13.975f, 1.90f, -7.925f), new Vector3(1.93f, 3.60f, 0.05f), mat.CinemaWoodSlatsDark, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelFloorStripA", new Vector3(-13.975f, 0.004f, -11.45f), new Vector3(2.66f, 0.008f, 0.05f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelFloorStripB", new Vector3(-13.975f, 0.004f, -8.15f), new Vector3(2.66f, 0.008f, 0.05f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelCeilingStripA", new Vector3(-13.975f, 3.792f, -11.45f), new Vector3(1.93f, 0.016f, 0.045f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelCeilingStripB", new Vector3(-13.975f, 3.792f, -8.15f), new Vector3(1.93f, 0.016f, 0.045f), mat.LedWarmGold, Vector3.zero, false, false);
            BuildThresholdSaddle(tunnel.transform, "ThresholdSaddleCabin", -12.50f, -9.80f, mat.WalnutTrim, mat.BrassAccent);
            BuildThresholdSaddle(tunnel.transform, "ThresholdSaddleCinema", -15.45f, -9.80f, mat.WalnutTrim, mat.BrassAccent);

            // 2. Intimate 17.0m x 24.4m Multiplex Cinema Shell (X = [-32.450, -15.450], Center X = -23.95, Z = [-12.200, +12.200], H = 7.6m)
            GameObject shell = new GameObject("CinemaShell");
            shell.transform.SetParent(wing.transform, false);
            CreateBox(shell.transform, "CinemaFloor", new Vector3(cx, -0.25f, 0f), new Vector3(17.00f, 0.50f, 24.40f), mat.CinemaCarpet, Vector3.zero, true, false);
            CreateBox(shell.transform, "CinemaCeiling", new Vector3(cx, 7.85f, 0f), new Vector3(18.00f, 0.50f, 25.40f), mat.CinemaCeilingDark, Vector3.zero, true, false);
            CreateBox(shell.transform, "CinemaFrontWall", new Vector3(cx, 3.80f, 12.45f), new Vector3(18.00f, 7.60f, 0.50f), mat.CinemaWallDark, Vector3.zero, true, false);
            CreateBox(shell.transform, "CinemaBackWall", new Vector3(cx, 3.80f, -12.45f), new Vector3(18.00f, 7.60f, 0.50f), mat.CinemaWallDark, Vector3.zero, true, false);
            CreateBox(shell.transform, "CinemaLeftWall", new Vector3(-32.70f, 3.80f, 0f), new Vector3(0.50f, 7.60f, 24.40f), mat.CinemaWallDark, Vector3.zero, true, false);

            // Split CinemaRightWall (X = [-15.450, -14.950]) cleanly around Portal (Z = [-12.000, -7.600], Y = [0, 4.300])
            CreateBox(shell.transform, "CinemaRightWall_Back", new Vector3(-15.20f, 3.80f, -12.10f), new Vector3(0.50f, 7.60f, 0.20f), mat.CinemaWallDark, Vector3.zero, true, false);
            CreateBox(shell.transform, "CinemaRightWall_Header", new Vector3(-15.20f, 5.95f, -9.80f), new Vector3(0.50f, 3.30f, 4.40f), mat.CinemaWallDark, Vector3.zero, true, false);
            CreateBox(shell.transform, "CinemaRightWall_Front", new Vector3(-15.20f, 3.80f, 2.30f), new Vector3(0.50f, 7.60f, 19.80f), mat.CinemaWallDark, Vector3.zero, true, false);

            // Warm walnut lower wainscoting (Y = 0..1.15m) + cap rail + brass trim bead around perimeter (split cleanly at portal!)
            CreateBox(shell.transform, "WainscotLeft", new Vector3(-32.41f, 0.575f, 0f), new Vector3(0.08f, 1.15f, 24.24f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotCapLeft", new Vector3(-32.395f, 1.17f, 0f), new Vector3(0.11f, 0.05f, 24.28f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotBrassLeft", new Vector3(-32.365f, 1.11f, 0f), new Vector3(0.02f, 0.025f, 24.22f), mat.BrassAccent, Vector3.zero, false, false);

            CreateBox(shell.transform, "WainscotRightFront", new Vector3(-15.49f, 0.575f, 2.25f), new Vector3(0.08f, 1.15f, 19.74f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotCapRightFront", new Vector3(-15.505f, 1.17f, 2.25f), new Vector3(0.11f, 0.05f, 19.78f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotBrassRightFront", new Vector3(-15.535f, 1.11f, 2.25f), new Vector3(0.02f, 0.025f, 19.72f), mat.BrassAccent, Vector3.zero, false, false);

            CreateBox(shell.transform, "WainscotFront", new Vector3(cx, 0.575f, 12.16f), new Vector3(16.84f, 1.15f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotCapFront", new Vector3(cx, 1.17f, 12.145f), new Vector3(16.88f, 0.05f, 0.11f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotBack", new Vector3(cx, 0.575f, -12.16f), new Vector3(16.84f, 1.15f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(shell.transform, "WainscotCapBack", new Vector3(cx, 1.17f, -12.145f), new Vector3(16.88f, 0.05f, 0.11f), mat.WalnutTrim, Vector3.zero, false, false);

            // Starlight Floating Acoustic Ceiling Clouds backlit with smooth auto-dimmable warm-gold LED halo strips
            MarkDynamicEmissiveAndCollect(CreateBox(shell.transform, "CinemaCoveL", new Vector3(-32.36f, 7.35f, 0f), new Vector3(0.05f, 0.04f, 23.8f), mat.LedWarmGold, Vector3.zero, false, false), cinemaEmissiveRenderers);
            MarkDynamicEmissiveAndCollect(CreateBox(shell.transform, "CinemaCoveR", new Vector3(-15.54f, 7.35f, 0f), new Vector3(0.05f, 0.04f, 23.8f), mat.LedWarmGold, Vector3.zero, false, false), cinemaEmissiveRenderers);
            float[] cloudZs = new float[] { -4.5f, 0.5f, 5.5f };
            for (int c = 0; c < cloudZs.Length; c++)
            {
                float cz = cloudZs[c];
                CreateBox(shell.transform, "CeilingCloud_" + c, new Vector3(cx, 7.12f, cz), new Vector3(11.6f, 0.18f, 3.8f), mat.BezelDark, Vector3.zero, false, false);
                CreateBox(shell.transform, "CeilingCloudTrim_" + c, new Vector3(cx, 7.04f, cz), new Vector3(11.72f, 0.05f, 3.92f), mat.WalnutTrim, Vector3.zero, false, false);
                MarkDynamicEmissiveAndCollect(CreateBox(shell.transform, "CeilingCloudHaloF_" + c, new Vector3(cx, 7.23f, cz + 1.92f), new Vector3(11.4f, 0.03f, 0.04f), mat.LedWarmGold, Vector3.zero, false, false), cinemaEmissiveRenderers);
                MarkDynamicEmissiveAndCollect(CreateBox(shell.transform, "CeilingCloudHaloB_" + c, new Vector3(cx, 7.23f, cz - 1.92f), new Vector3(11.4f, 0.03f, 0.04f), mat.LedWarmGold, Vector3.zero, false, false), cinemaEmissiveRenderers);
                MarkDynamicEmissiveAndCollect(CreateBox(shell.transform, "CeilingCloudHaloL_" + c, new Vector3(cx - 5.82f, 7.23f, cz), new Vector3(0.04f, 0.03f, 3.80f), mat.LedWarmGold, Vector3.zero, false, false), cinemaEmissiveRenderers);
                MarkDynamicEmissiveAndCollect(CreateBox(shell.transform, "CeilingCloudHaloR_" + c, new Vector3(cx + 5.82f, 7.23f, cz), new Vector3(0.04f, 0.03f, 3.80f), mat.LedWarmGold, Vector3.zero, false, false), cinemaEmissiveRenderers);
                for (int sx = -2; sx <= 2; sx++)
                {
                    for (int sz = -1; sz <= 1; sz++)
                    {
                        Material starMat = ((sx + sz + c) % 2 == 0) ? mat.LedSoftWhite : mat.LedWarmGold;
                        MarkDynamicEmissiveAndCollect(
                            CreateBox(shell.transform, "Starlight_" + c + "_" + (sx + 2) + "_" + (sz + 1),
                                new Vector3(cx + sx * 2.15f, 7.015f, cz + sz * 1.10f),
                                new Vector3(0.045f, 0.015f, 0.045f), starMat, Vector3.zero, false, false),
                            cinemaEmissiveRenderers);
                    }
                }
            }

            // Deep acoustic panel bays (CinemaWoodSlatsDark) + walnut pilasters + 8 sculpted auto-dimmable TW_Cinema_WallSconce.fbx
            float[] bayZs = new float[] { -3.65f, 0.65f, 4.95f, 9.25f };
            for (int i = 0; i < bayZs.Length; i++)
            {
                float bz = bayZs[i];
                CreateBox(shell.transform, "CinemaLeftAcousticBay_" + i, new Vector3(-32.42f, 3.68f, bz), new Vector3(0.05f, 4.90f, 2.95f), mat.CinemaWoodSlatsDark, Vector3.zero, false, false);
                CreateBox(shell.transform, "CinemaRightAcousticBay_" + i, new Vector3(-15.48f, 3.68f, bz), new Vector3(0.05f, 4.90f, 2.95f), mat.CinemaWoodSlatsDark, Vector3.zero, false, false);
            }

            float[] sconceZs = new float[] { -5.80f, -1.50f, 2.80f, 7.10f };
            for (int i = 0; i < sconceZs.Length; i++)
            {
                float sz = sconceZs[i];
                CreateBox(shell.transform, "CinemaLeftPilaster_" + i, new Vector3(-32.41f, 3.68f, sz), new Vector3(0.08f, 5.02f, 1.05f), mat.WalnutTrim, Vector3.zero, false, false);
                CreateBox(shell.transform, "CinemaLeftPilasterBrass_" + i, new Vector3(-32.365f, 3.68f, sz), new Vector3(0.02f, 4.80f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);

                CreateBox(shell.transform, "CinemaRightPilaster_" + i, new Vector3(-15.49f, 3.68f, sz), new Vector3(0.08f, 5.02f, 1.05f), mat.WalnutTrim, Vector3.zero, false, false);
                CreateBox(shell.transform, "CinemaRightPilasterBrass_" + i, new Vector3(-15.535f, 3.68f, sz), new Vector3(0.02f, 4.80f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);

                GameObject sconceL = InstantiateTestWorldProp(
                    "TW_Cinema_WallSconce",
                    wing.transform,
                    new Vector3(-32.36f, 2.65f, sz),
                    new Vector3(0f, -90f, 0f),
                    Vector3.one,
                    mat.TestWorldProps,
                    false);
                GameObject sconceR = InstantiateTestWorldProp(
                    "TW_Cinema_WallSconce",
                    wing.transform,
                    new Vector3(-15.54f, 2.65f, sz),
                    new Vector3(0f, 90f, 0f),
                    Vector3.one,
                    mat.TestWorldProps,
                    false);
                GameObject[] pair = new GameObject[] { sconceL, sconceR };
                for (int si = 0; si < pair.Length; si++)
                {
                    Renderer[] sRenderers = pair[si].GetComponentsInChildren<Renderer>(true);
                    for (int sr = 0; sr < sRenderers.Length; sr++)
                    {
                        Renderer rend = sRenderers[sr];
                        if (rend == null) continue;
                        Material[] sMats = rend.sharedMaterials;
                        bool hasWarmGlow = false;
                        if (sMats != null)
                        {
                            for (int sm = 0; sm < sMats.Length; sm++)
                            {
                                if (sMats[sm] != null && sMats[sm].name.StartsWith("TW_WarmGlow", StringComparison.OrdinalIgnoreCase))
                                {
                                    hasWarmGlow = true;
                                    break;
                                }
                            }
                        }
                        if (hasWarmGlow)
                        {
                            MarkDynamicEmissiveAndCollect(rend.gameObject, cinemaEmissiveRenderers);
                        }
                    }
                }
            }

            // 4 Illuminated Cinema Feature Poster Lightboxes along the aisles
            Color posterGold = new Color(0.98f, 0.72f, 0.24f, 1f);
            Color posterCyan = new Color(0.22f, 0.78f, 0.98f, 1f);
            Color posterRose = new Color(0.96f, 0.34f, 0.48f, 1f);
            Color posterEmerald = new Color(0.20f, 0.84f, 0.62f, 1f);
            BuildCinemaPosterLightbox(wing.transform, "CinemaPoster_Left1", new Vector3(-32.39f, 3.05f, -3.65f), new Vector3(0f, -90f, 0f), posterGold,
                "FEATURE PRESENTATION", "4K 21:9 & 16:9 CINEMA", "Auto-Aspect FitInside  |  Zero Distortion", mat, cinemaEmissiveRenderers);
            BuildCinemaPosterLightbox(wing.transform, "CinemaPoster_Left2", new Vector3(-32.39f, 3.05f, 0.65f), new Vector3(0f, -90f, 0f), posterCyan,
                "GPU LIGHTING ENGINE", "9-TAP AMBILIGHT", "Spills Live Screen Colors Into The Theater", mat, cinemaEmissiveRenderers);
            BuildCinemaPosterLightbox(wing.transform, "CinemaPoster_Right1", new Vector3(-15.51f, 3.05f, -3.65f), new Vector3(0f, 90f, 0f), posterRose,
                "IMMERSIVE 3D", "3D SBS / OU + CC", "Synced Subtitles & 3-Line Karaoke Mode", mat, cinemaEmissiveRenderers);
            BuildCinemaPosterLightbox(wing.transform, "CinemaPoster_Right2", new Vector3(-15.51f, 3.05f, 0.65f), new Vector3(0f, 90f, 0f), posterEmerald,
                "AUDIOLINK SURROUND", "AUTO-DIM THEATER", "House Lights + Sconces Smoothly Dim 3.20 -> 0.02", mat, cinemaEmissiveRenderers);

            // 3. Giant 9.6m x 5.4m Cinema Screen + Crimson Velvet Curtains + Scalloped Pelmet + GPU Ambilight + Surround Speakers
            GameObject stage = new GameObject("CinemaProsceniumStage");
            stage.transform.SetParent(wing.transform, false);

            CreateBox(stage.transform, "CinemaStageTier1", new Vector3(cx, 0.09f, 10.20f), new Vector3(15.6f, 0.18f, 3.8f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(stage.transform, "CinemaStageTier1Led", new Vector3(cx, 0.14f, 8.295f), new Vector3(15.4f, 0.025f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(stage.transform, "CinemaStageTier2", new Vector3(cx, 0.27f, 10.65f), new Vector3(11.8f, 0.18f, 2.9f), mat.WalnutTrim, Vector3.zero, true, true);

            // Screen quad wired to Master VRVideoScreenManager.screenRenderers[]
            GameObject screenQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            screenQuad.name = "CinemaMainScreen";
            screenQuad.transform.SetParent(rigParent, false);
            screenQuad.transform.localPosition = new Vector3(cx, 3.75f, 11.15f);
            screenQuad.transform.localRotation = Quaternion.identity;
            screenQuad.transform.localScale = new Vector3(9.6f, 5.4f, 1f);
            Collider cCol = screenQuad.GetComponent<Collider>();
            if (cCol != null) UnityEngine.Object.DestroyImmediate(cCol);
            cinemaScreenRenderer = screenQuad.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                cinemaScreenRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            // Proscenium surround frame
            CreateBox(stage.transform, "ScreenBacking", new Vector3(cx, 3.75f, 11.25f), new Vector3(9.90f, 5.70f, 0.12f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(stage.transform, "ProsceniumTop", new Vector3(cx, 6.60f, 11.18f), new Vector3(10.36f, 0.24f, 0.24f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stage.transform, "ProsceniumBottom", new Vector3(cx, 0.94f, 11.18f), new Vector3(10.36f, 0.20f, 0.22f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stage.transform, "ProsceniumLeft", new Vector3(cx - 4.98f, 3.77f, 11.18f), new Vector3(0.28f, 5.90f, 0.24f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stage.transform, "ProsceniumRight", new Vector3(cx + 4.98f, 3.77f, 11.18f), new Vector3(0.28f, 5.90f, 0.24f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(stage.transform, "BrassInnerLeft", new Vector3(cx - 4.81f, 3.75f, 11.13f), new Vector3(0.035f, 5.52f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(stage.transform, "BrassInnerRight", new Vector3(cx + 4.81f, 3.75f, 11.13f), new Vector3(0.035f, 5.52f, 0.04f), mat.BrassAccent, Vector3.zero, false, false);

            // Motorized Crimson Velvet Theater Stage Curtains & Scalloped Valance Pelmet
            BuildCinemaVelvetCurtainsAndValance(stage.transform, cx, 11.15f, mat, out cinemaCurtainLeft, out cinemaCurtainRight);

            // Real-Time GPU Ambilight surfaces spilling dramatically behind Cinema Screen & Velvet Curtains
            cinemaAmbilightRenderers.Add(CreateAmbilightQuad(rigParent, "CinemaAmbilightBackdrop", new Vector3(cx, 3.75f, 11.55f), Vector3.zero, new Vector3(12.8f, 7.0f, 1f), mat.StageAmbilight));
            cinemaAmbilightRenderers.Add(CreateAmbilightQuad(rigParent, "CinemaAmbilightLeftCove", new Vector3(cx - 6.85f, 3.75f, 11.65f), Vector3.zero, new Vector3(1.6f, 6.2f, 1f), mat.StageAmbilight));
            cinemaAmbilightRenderers.Add(CreateAmbilightQuad(rigParent, "CinemaAmbilightRightCove", new Vector3(cx + 6.85f, 3.75f, 11.65f), Vector3.zero, new Vector3(1.6f, 6.2f, 1f), mat.StageAmbilight));
            cinemaAmbilightRenderers.Add(CreateAmbilightQuad(rigParent, "CinemaAmbilightFloorStrip", new Vector3(cx, 0.37f, 9.10f), Vector3.zero, new Vector3(11.6f, 0.12f, 1f), mat.StageAmbilight));

            CreateCompactBanner(
                stage.transform,
                "CinemaProsceniumBanner",
                new Vector3(cx, 7.36f, 10.65f),
                Vector3.zero,
                new Vector2(7.60f, 0.44f),
                posterGold,
                "PRIVATE CINEMA THEATER  |  9.6m SCREEN + GPU AMBILIGHT",
                "Auto-Dim Lighting (VRVideoCinemaLightingHook)  |  3D SBS / OU  |  Synced Subtitles & 24 VIP Recliners",
                mat);

            // 2 Surround Speaker Towers flanking Cinema Screen & Velvet Curtains (toed inward toward recliners)
            AudioSource cLeft = BuildStudioMonitorStack(stage.transform, "CinemaSpeakerLeft", new Vector3(cx - 6.95f, 0.18f, 10.25f), -18f, mat.LedWarmGold, mat);
            AudioSource cRight = BuildStudioMonitorStack(stage.transform, "CinemaSpeakerRight", new Vector3(cx + 6.95f, 0.18f, 10.25f), 18f, mat.LedWarmGold, mat);
            if (speakerSources != null)
            {
                if (cLeft != null) speakerSources.Add(cLeft);
                if (cRight != null) speakerSources.Add(cRight);
            }

            // 4. 3 Elevated 11.2m Wide Stadium Tiers + 24 Luxury TW_Cinema_Recliner.fbx + Gunmetal-and-Brass Stair Handrails
            GameObject seating = new GameObject("CinemaStadiumSeating");
            seating.transform.SetParent(wing.transform, false);

            // Tier 2 Deck (11.2m W, Y = 0.42m, Z = -1.25..+1.55) + Tier 3 Deck (11.2m W, Y = 0.84m, Z = -4.25..-1.25)
            CreateBox(seating.transform, "Tier2Deck", new Vector3(cx, 0.21f, 0.15f), new Vector3(11.20f, 0.42f, 2.80f), mat.CinemaCarpet, Vector3.zero, true, true);
            CreateBox(seating.transform, "Tier2FrontTrim", new Vector3(cx, 0.412f, 1.55f), new Vector3(11.22f, 0.03f, 0.06f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier2FrontLed", new Vector3(cx, 0.38f, 1.56f), new Vector3(11.00f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier2FasciaLeft", new Vector3(cx - 5.61f, 0.21f, 0.15f), new Vector3(0.04f, 0.42f, 2.82f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier2FasciaRight", new Vector3(cx + 5.61f, 0.21f, 0.15f), new Vector3(0.04f, 0.42f, 2.82f), mat.WalnutTrim, Vector3.zero, false, false);

            CreateBox(seating.transform, "Tier3Deck", new Vector3(cx, 0.42f, -2.75f), new Vector3(11.20f, 0.84f, 3.00f), mat.CinemaCarpet, Vector3.zero, true, true);
            CreateBox(seating.transform, "Tier3FrontTrim", new Vector3(cx, 0.832f, -1.25f), new Vector3(11.22f, 0.03f, 0.06f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier3FrontLed", new Vector3(cx, 0.80f, -1.24f), new Vector3(11.00f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier3FasciaLeft", new Vector3(cx - 5.61f, 0.42f, -2.75f), new Vector3(0.04f, 0.84f, 3.02f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier3FasciaRight", new Vector3(cx + 5.61f, 0.42f, -2.75f), new Vector3(0.04f, 0.84f, 3.02f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(seating.transform, "Tier3FasciaRear", new Vector3(cx, 0.42f, -4.26f), new Vector3(11.24f, 0.84f, 0.04f), mat.WalnutTrim, Vector3.zero, false, false);

            // Walkable 0.21m lit central-aisle steps (front AND rear)
            CreateBox(seating.transform, "AisleStep1_2", new Vector3(cx, 0.105f, 1.79f), new Vector3(1.64f, 0.21f, 0.48f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(seating.transform, "AisleStep1_2Led", new Vector3(cx, 0.19f, 2.035f), new Vector3(1.56f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            CreateBox(seating.transform, "AisleStep2_3", new Vector3(cx, 0.525f, -1.01f), new Vector3(1.64f, 0.21f, 0.48f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(seating.transform, "AisleStep2_3Led", new Vector3(cx, 0.61f, -0.765f), new Vector3(1.56f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            CreateBox(seating.transform, "RearAisleStepA", new Vector3(cx, 0.315f, -4.49f), new Vector3(1.64f, 0.63f, 0.48f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(seating.transform, "RearAisleStepALed", new Vector3(cx, 0.61f, -4.735f), new Vector3(1.56f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            CreateBox(seating.transform, "RearAisleStepB", new Vector3(cx, 0.210f, -4.97f), new Vector3(1.64f, 0.42f, 0.48f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(seating.transform, "RearAisleStepBLed", new Vector3(cx, 0.40f, -5.215f), new Vector3(1.56f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            CreateBox(seating.transform, "RearAisleStepC", new Vector3(cx, 0.105f, -5.45f), new Vector3(1.64f, 0.21f, 0.48f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(seating.transform, "RearAisleStepCLed", new Vector3(cx, 0.19f, -5.695f), new Vector3(1.56f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            // Sleek Gunmetal-and-Brass Stair Handrails wrapping left, right, and rear tiers + rear steps continuously
            BuildStairHandrailRun(seating.transform, "RailLeft_Tier3", new Vector3(cx - 5.50f, 0.84f, -4.16f), new Vector3(cx - 5.50f, 0.84f, -1.36f), 0.90f, 1, mat);
            BuildStairHandrailRun(seating.transform, "RailLeft_Slope", new Vector3(cx - 5.50f, 0.84f, -1.36f), new Vector3(cx - 5.50f, 0.42f, -1.04f), 0.90f, 0, mat);
            BuildStairHandrailRun(seating.transform, "RailLeft_Tier2", new Vector3(cx - 5.50f, 0.42f, -1.04f), new Vector3(cx - 5.50f, 0.42f, 1.48f), 0.90f, 1, mat);
            BuildStairHandrailRun(seating.transform, "RailRight_Tier3", new Vector3(cx + 5.50f, 0.84f, -4.16f), new Vector3(cx + 5.50f, 0.84f, -1.36f), 0.90f, 1, mat);
            BuildStairHandrailRun(seating.transform, "RailRight_Slope", new Vector3(cx + 5.50f, 0.84f, -1.36f), new Vector3(cx + 5.50f, 0.42f, -1.04f), 0.90f, 0, mat);
            BuildStairHandrailRun(seating.transform, "RailRight_Tier2", new Vector3(cx + 5.50f, 0.42f, -1.04f), new Vector3(cx + 5.50f, 0.42f, 1.48f), 0.90f, 1, mat);
            BuildStairHandrailRun(seating.transform, "RailRear_Left", new Vector3(cx - 5.50f, 0.84f, -4.16f), new Vector3(cx - 0.88f, 0.84f, -4.16f), 0.90f, 2, mat);
            BuildStairHandrailRun(seating.transform, "RailRear_Right", new Vector3(cx + 0.88f, 0.84f, -4.16f), new Vector3(cx + 5.50f, 0.84f, -4.16f), 0.90f, 2, mat);
            BuildStairHandrailRun(seating.transform, "RailStairs_Left", new Vector3(cx - 0.88f, 0.84f, -4.25f), new Vector3(cx - 0.88f, 0.00f, -5.68f), 0.90f, 1, mat);
            BuildStairHandrailRun(seating.transform, "RailStairs_Right", new Vector3(cx + 0.88f, 0.84f, -4.25f), new Vector3(cx + 0.88f, 0.00f, -5.68f), 0.90f, 1, mat);

            // 3 tiers x 8 seats = 24 Luxury Clickable VRCStation TW_Cinema_Recliner.fbx (+Z facing Screen!) + Glowing ROW A / B / C Markers
            float[] rowYs = new float[] { 0.00f, 0.42f, 0.84f };
            float[] rowZs = new float[] { 3.35f, 0.25f, -2.65f };
            float[] seatOffsetXs = new float[] { -4.85f, -3.75f, -2.65f, -1.55f, 1.55f, 2.65f, 3.75f, 4.85f };
            string[] rowNames = new string[] { "ROW A", "ROW B", "ROW C" };

            for (int r = 0; r < 3; r++)
            {
                BuildCinemaRowMarker(seating.transform, "CinemaRowMarker_" + rowNames[r].Replace(" ", ""),
                    new Vector3(cx - 0.94f, rowYs[r], rowZs[r] + 0.36f), rowNames[r], posterGold, mat);

                for (int s = 0; s < seatOffsetXs.Length; s++)
                {
                    Vector3 seatPos = new Vector3(cx + seatOffsetXs[s], rowYs[r], rowZs[r]);
                    GameObject recl = InstantiateTestWorldProp(
                        "TW_Cinema_Recliner",
                        seating.transform,
                        seatPos,
                        Vector3.zero,
                        Vector3.one,
                        mat.TestWorldProps,
                        true);
                    recl.name = "CinemaRecliner_R" + (r + 1) + "_S" + (s + 1);
                    AddSeatStationToObject(recl, new Vector3(0f, 0.44f, 0.05f), Vector3.zero, new Vector3(0f, 0.05f, 0.78f), "Sit in VIP Recliner (" + rowNames[r] + ")", false);
                }
            }

            // 5. Welcoming Cinema Foyer Lounge (just inside tunnel at X = -18.5..-16.2, clear of Z = -9.80 walkway!)
            GameObject foyer = new GameObject("CinemaFoyerLounge");
            foyer.transform.SetParent(wing.transform, false);
            CreateBox(foyer.transform, "FoyerAreaRug", new Vector3(-17.80f, 0.007f, -9.25f), new Vector3(3.40f, 0.014f, 4.40f), mat.LoungeRug, Vector3.zero, false, false);

            // Sleek Cinema Concession / Lobby Counter (Walnut + Obsidian + glowing warm showcase vitrine + Popcorn & Beverages) at (-17.85, 0, -11.38) facing +Z
            GameObject conc = new GameObject("CinemaConcessionCounter");
            conc.transform.SetParent(foyer.transform, false);
            conc.transform.localPosition = new Vector3(-17.85f, 0f, -11.38f);
            CreateBox(conc.transform, "CabinetPlinth", new Vector3(0f, 0.05f, 0f), new Vector3(2.44f, 0.10f, 0.68f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(conc.transform, "PlinthWarmLed", new Vector3(0f, 0.025f, 0.345f), new Vector3(2.34f, 0.022f, 0.016f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(conc.transform, "CabinetBody", new Vector3(0f, 0.48f, 0f), new Vector3(2.40f, 0.76f, 0.64f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(conc.transform, "CabinetSlats", new Vector3(0f, 0.48f, 0.325f), new Vector3(2.10f, 0.62f, 0.025f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(conc.transform, "CounterTop", new Vector3(0f, 0.89f, 0f), new Vector3(2.56f, 0.06f, 0.76f), mat.ObsidianStage, Vector3.zero, true, true);
            // Glowing warm glass showcase vitrine on left half of concession counter
            Material warmGlowMat = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_WarmGlow"))
                ? mat.TestWorldProps["TW_Mat_WarmGlow"]
                : mat.LedWarmGold;
            CreateBox(conc.transform, "VitrineBase", new Vector3(-0.56f, 0.94f, 0.02f), new Vector3(1.10f, 0.04f, 0.50f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(conc.transform, "VitrineGlowBack", new Vector3(-0.56f, 1.15f, -0.20f), new Vector3(1.04f, 0.38f, 0.025f), warmGlowMat, Vector3.zero, false, false);
            CreateBox(conc.transform, "VitrineFrameTop", new Vector3(-0.56f, 1.35f, 0.02f), new Vector3(1.10f, 0.03f, 0.50f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(conc.transform, "VitrinePostL", new Vector3(-1.09f, 1.15f, 0.25f), new Vector3(0.03f, 0.40f, 0.03f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(conc.transform, "VitrinePostR", new Vector3(-0.03f, 1.15f, 0.25f), new Vector3(0.03f, 0.40f, 0.03f), mat.BrassAccent, Vector3.zero, false, false);
            CreateCompactBanner(conc.transform, "ConcessionBanner", new Vector3(0.55f, 1.46f, 0f), new Vector3(0f, 180f, 0f), new Vector2(1.12f, 0.24f),
                posterGold, "CINEMA LOUNGE", "Concessions & VIP Foyer", mat);
            BuildConcessionCounterProps(conc.transform, mat);

            // Plush Velvet Cinema Foyer Bench at (-17.75, 0, -7.05) facing -Z into foyer
            Material velvetMat = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_CinemaVelvet"))
                ? mat.TestWorldProps["TW_Mat_CinemaVelvet"]
                : mat.Upholstery;
            GameObject bench = new GameObject("CinemaFoyerVelvetBench");
            bench.transform.SetParent(foyer.transform, false);
            bench.transform.localPosition = new Vector3(-17.75f, 0f, -7.05f);
            CreateBox(bench.transform, "BenchPlinth", new Vector3(0f, 0.14f, 0f), new Vector3(2.10f, 0.10f, 0.72f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(bench.transform, "BenchFootL", new Vector3(-0.92f, 0.045f, 0f), new Vector3(0.08f, 0.09f, 0.62f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(bench.transform, "BenchFootR", new Vector3(0.92f, 0.045f, 0f), new Vector3(0.08f, 0.09f, 0.62f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(bench.transform, "BenchCushion", new Vector3(0f, 0.31f, 0f), new Vector3(2.14f, 0.24f, 0.76f), velvetMat, Vector3.zero, true, true);
            CreateBox(bench.transform, "BenchBolsterL", new Vector3(-0.96f, 0.47f, 0f), new Vector3(0.18f, 0.16f, 0.72f), velvetMat, Vector3.zero, false, false);
            CreateBox(bench.transform, "BenchBolsterR", new Vector3(0.96f, 0.47f, 0f), new Vector3(0.18f, 0.16f, 0.72f), velvetMat, Vector3.zero, false, false);

            // 6. In-Cinema Control Pod (VRV_Cinema_Podium.fbx cleanly centered at (-23.95, 0, -7.20) looking straight over center aisle at 9.6m screen!)
            GameObject podRoot = new GameObject("CinemaControlPod");
            podRoot.transform.SetParent(wing.transform, false);
            podRoot.transform.localPosition = new Vector3(cx, 0f, -7.20f);
            podRoot.transform.localRotation = Quaternion.identity;

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Cinema_Podium",
                podRoot.transform,
                Vector3.zero,
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            BuildInteractiveTriggerCanvas(
                podRoot.transform,
                "CinemaQuickControlCanvas",
                new Vector3(0f, 1.50f, 0.08f),
                new Vector3(16f, 0f, 0f),
                new Vector2(1.18f, 0.56f),
                posterGold,
                "CINEMA QUICK-CONTROL POD",
                "Synced with Master VR-Video v3.0.6 Player",
                uiCtrl,
                new string[] { "Play / Pause", "Next Track", "Subtitles CC", "Ambilight", "3D SBS / OU", "Aspect Ratio" },
                new string[] { "OnPlayPausePressed", "OnNextPressed", "OnToggleSubtitlesPressed", "OnCycleAmbilightPressed", "OnCycleStereoModePressed", "OnCycleAspectModePressed" },
                new Color[]
                {
                    new Color(0.08f, 0.52f, 0.38f, 1f),
                    new Color(0.10f, 0.36f, 0.58f, 1f),
                    new Color(0.50f, 0.34f, 0.10f, 1f),
                    new Color(0.38f, 0.18f, 0.58f, 1f),
                    new Color(0.18f, 0.28f, 0.48f, 1f),
                    new Color(0.16f, 0.32f, 0.42f, 1f)
                },
                3,
                mat);

            // 7. Cinema Showcase Wall Board on Rear Wall (-24.8, 2.45, -12.08)
            CreateInfoBoard(
                wing.transform,
                "Board_CinemaTheaterGuide",
                new Vector3(-24.80f, 2.45f, -12.08f),
                new Vector3(0f, 180f, 0f),
                new Vector2(4.60f, 2.30f),
                posterGold,
                "PRIVATE CINEMA THEATER  |  VR-VIDEO v3.0.6",
                "Auto-Dim Lighting, Crimson Velvet Drapes & GPU Ambilight",
                "Welcome to the dedicated <b>Private Cinema Theater</b> powered by the single Master VR-Video v3.0.6 rig:\n\n" +
                "  <color=#FCD34D><b>- Auto-Dimming Cinema Lighting:</b></color> <b>VRVideoCinemaLightingHook</b> smoothly dims <b>CinemaHouseLight</b> (3.20 -> 0.02) plus overhead coves, starlights & wall sconces whenever movies start.\n" +
                "  <color=#FCD34D><b>- 9.6m x 5.4m Screen + 9-Tap GPU Ambilight:</b></color> Driven via <b>screenRenderers[]</b> & <b>ambilightRenderers[]</b> behind crimson velvet curtains with zero extra cameras (Quest & iOS safe).\n" +
                "  <color=#FCD34D><b>- 24 VIP Recliners & In-Cinema Control Pod:</b></color> Use the podium ahead to toggle <b>Subtitles CC</b>, <b>3D SBS / OU</b>, <b>Ambilight</b> & <b>Aspect Ratio</b>.",
                "Walk back through the warm-gold tunnel to return to the Cozy Cabin Showroom & Nightclub Arena",
                mat,
                false,
                null);
        }

        private static void BuildRightDiscoArenaWing(
            Transform envParent,
            Transform rigParent,
            Renderer mainScreenRenderer,
            VRVideoUIController uiCtrl,
            MaterialPalette mat,
            List<AudioSource> speakerSources,
            out Renderer clubBackdropRenderer,
            out Renderer discoBarTvRenderer,
            out Renderer clubVisLeft,
            out Renderer clubVisRight,
            out List<Renderer> discoAmbilightRenderers)
        {
            discoAmbilightRenderers = new List<Renderer>();
            GameObject wing = new GameObject("RightNightclubDiscoArena");
            wing.transform.SetParent(envParent, false);

            const float cx = 25.95f;

            // 1. Neon Bass Entry Tunnel (strictly X = [+12.500, +15.450], Z = [-11.700, -7.900], H = 3.800m, 0.000m overlap!)
            GameObject tunnel = new GameObject("DiscoEntryTunnel");
            tunnel.transform.SetParent(wing.transform, false);
            CreateBox(tunnel.transform, "TunnelFloor", new Vector3(13.975f, -0.25f, -9.80f), new Vector3(2.950f, 0.50f, 3.800f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelCeiling", new Vector3(13.975f, 4.05f, -9.80f), new Vector3(2.950f, 0.50f, 3.800f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelWallBack", new Vector3(13.975f, 2.15f, -11.85f), new Vector3(2.950f, 4.30f, 0.30f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelWallFront", new Vector3(13.975f, 2.15f, -7.75f), new Vector3(2.950f, 4.30f, 0.30f), mat.WallAcousticLong, Vector3.zero, true, false);
            // Neon ribs strictly recessed inside X = [+13.01, +14.94]
            float[] ribXs = new float[] { 13.15f, 13.975f, 14.80f };
            for (int i = 0; i < ribXs.Length; i++)
            {
                Material ribMat = (i % 2 == 0) ? mat.LedCyan : mat.LedMagenta;
                CreateBox(tunnel.transform, "NeonRibBack_" + i, new Vector3(ribXs[i], 1.90f, -11.675f), new Vector3(0.05f, 3.60f, 0.04f), ribMat, Vector3.zero, false, false);
                CreateBox(tunnel.transform, "NeonRibFront_" + i, new Vector3(ribXs[i], 1.90f, -7.925f), new Vector3(0.05f, 3.60f, 0.04f), ribMat, Vector3.zero, false, false);
                CreateBox(tunnel.transform, "NeonRibTop_" + i, new Vector3(ribXs[i], 3.77f, -9.80f), new Vector3(0.05f, 0.04f, 3.74f), ribMat, Vector3.zero, false, false);
            }
            CreateBox(tunnel.transform, "TunnelFloorStripA", new Vector3(13.975f, 0.004f, -11.45f), new Vector3(2.66f, 0.008f, 0.045f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelFloorStripB", new Vector3(13.975f, 0.004f, -8.15f), new Vector3(2.66f, 0.008f, 0.045f), mat.LedMagenta, Vector3.zero, false, false);
            BuildThresholdSaddle(tunnel.transform, "ThresholdSaddleCabin", 12.50f, -9.80f, mat.Gunmetal, mat.LedCyan);
            BuildThresholdSaddle(tunnel.transform, "ThresholdSaddleDisco", 15.45f, -9.80f, mat.Gunmetal, mat.LedMagenta);

            // 2. Superclub 21.0m x 24.4m Arena Shell (X = [+15.450, +36.450], Center X = +25.95, Z = [-12.200, +12.200], H = 7.6m)
            GameObject shell = new GameObject("DiscoShell");
            shell.transform.SetParent(wing.transform, false);
            CreateBox(shell.transform, "DiscoFloor", new Vector3(cx, -0.25f, 0f), new Vector3(21.00f, 0.50f, 24.40f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(shell.transform, "DiscoCeiling", new Vector3(cx, 7.85f, 0f), new Vector3(22.00f, 0.50f, 25.40f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(shell.transform, "DiscoFrontWall", new Vector3(cx, 3.80f, 12.45f), new Vector3(22.00f, 7.60f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "DiscoBackWall", new Vector3(cx, 3.80f, -12.45f), new Vector3(22.00f, 7.60f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "DiscoRightWall", new Vector3(36.70f, 3.80f, 0f), new Vector3(0.50f, 7.60f, 24.40f), mat.WallAcousticLong, Vector3.zero, true, false);

            // Split DiscoLeftWall (X = [+14.950, +15.450]) cleanly around Portal (Z = [-12.000, -7.600], Y = [0, 4.300])
            CreateBox(shell.transform, "DiscoLeftWall_Back", new Vector3(15.20f, 3.80f, -12.10f), new Vector3(0.50f, 7.60f, 0.20f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "DiscoLeftWall_Header", new Vector3(15.20f, 5.95f, -9.80f), new Vector3(0.50f, 3.30f, 4.40f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "DiscoLeftWall_Front", new Vector3(15.20f, 3.80f, 2.30f), new Vector3(0.50f, 7.60f, 19.80f), mat.WallAcousticLong, Vector3.zero, true, false);

            // Industrial ceiling beams & perimeter club neon coves spaced clear of 4-Corner Truss Canopy
            float[] ceilBeamZs = new float[] { -8.2f, -4.6f, 8.8f };
            for (int i = 0; i < ceilBeamZs.Length; i++)
            {
                CreateBox(shell.transform, "DiscoCeilingBeamZ_" + i, new Vector3(cx, 7.38f, ceilBeamZs[i]), new Vector3(20.6f, 0.34f, 0.32f), mat.Gunmetal, Vector3.zero, false, false);
            }
            CreateBox(shell.transform, "DiscoCeilingBeamLongL", new Vector3(19.6f, 7.38f, 0f), new Vector3(0.32f, 0.34f, 24.0f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "DiscoCeilingBeamLongR", new Vector3(32.3f, 7.38f, 0f), new Vector3(0.32f, 0.34f, 24.0f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "DiscoCeilingCoveL", new Vector3(15.52f, 7.34f, 0f), new Vector3(0.05f, 0.04f, 23.8f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(shell.transform, "DiscoCeilingCoveR", new Vector3(36.38f, 7.34f, 0f), new Vector3(0.05f, 0.04f, 23.8f), mat.LedMagenta, Vector3.zero, false, false);

            // Structural Gunmetal Club Side Columns (Z = -6.0 & +3.8 hold 4 Vertical Wall VU LED Pillars; Z = -1.1 & +8.7 hold neon accents!)
            float[] wallRibZs = new float[] { -6.0f, -1.1f, 3.8f, 8.7f };
            for (int i = 0; i < wallRibZs.Length; i++)
            {
                float wz = wallRibZs[i];
                float leftMinY = (i == 1 || i == 2) ? 0.54f : 0f;
                float rightMinY = (i <= 2) ? 0.54f : 0f;
                float leftH = 7.34f - leftMinY;
                float rightH = 7.34f - rightMinY;
                CreateBox(shell.transform, "LeftSteelRib_" + i, new Vector3(15.56f, leftMinY + leftH * 0.5f, wz), new Vector3(0.22f, leftH, 0.36f), mat.Gunmetal, Vector3.zero, true, false);
                CreateBox(shell.transform, "RightSteelRib_" + i, new Vector3(36.34f, rightMinY + rightH * 0.5f, wz), new Vector3(0.22f, rightH, 0.36f), mat.Gunmetal, Vector3.zero, true, false);
                if (i % 2 == 1)
                {
                    Material neonL = (i == 1) ? mat.LedMagenta : mat.LedCyan;
                    Material neonR = (i == 1) ? mat.LedCyan : mat.LedMagenta;
                    CreateBox(shell.transform, "LeftNeonBar_" + i, new Vector3(15.68f, 3.94f, wz), new Vector3(0.035f, 5.40f, 0.045f), neonL, Vector3.zero, false, false);
                    CreateBox(shell.transform, "RightNeonBar_" + i, new Vector3(36.22f, 3.94f, wz), new Vector3(0.035f, 5.40f, 0.045f), neonR, Vector3.zero, false, false);
                }
            }

            // 3. Raised Superclub DJ Stage (X = +18.2..+33.7, Z = +7.4..+11.8, Y = 0.72m, walkable 0.18m steps)
            GameObject djStage = new GameObject("DiscoClubDjStage");
            djStage.transform.SetParent(wing.transform, false);
            CreateBox(djStage.transform, "StageDeck", new Vector3(cx, 0.36f, 9.60f), new Vector3(15.50f, 0.72f, 4.40f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(djStage.transform, "StageApronCyan", new Vector3(cx, 0.68f, 7.382f), new Vector3(15.30f, 0.035f, 0.025f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(djStage.transform, "StageStep1", new Vector3(cx, 0.09f, 5.95f), new Vector3(6.40f, 0.18f, 0.44f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(djStage.transform, "StageStep1Led", new Vector3(cx, 0.165f, 5.725f), new Vector3(6.30f, 0.02f, 0.02f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(djStage.transform, "StageStep2", new Vector3(cx, 0.18f, 6.38f), new Vector3(6.40f, 0.36f, 0.44f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(djStage.transform, "StageStep2Led", new Vector3(cx, 0.345f, 6.155f), new Vector3(6.30f, 0.02f, 0.02f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(djStage.transform, "StageStep3", new Vector3(cx, 0.27f, 6.81f), new Vector3(6.40f, 0.54f, 0.44f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(djStage.transform, "StageStep3Led", new Vector3(cx, 0.525f, 6.585f), new Vector3(6.30f, 0.02f, 0.02f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(djStage.transform, "StageStep4Fill", new Vector3(cx, 0.36f, 7.21f), new Vector3(6.40f, 0.72f, 0.38f), mat.ObsidianStage, Vector3.zero, true, false);

            // Sculpted VRV_Club_DJBooth.fbx centerpiece at (25.95, 0.72, +8.55) facing -Z over the dancefloor!
            GameObject djBoothRoot = new GameObject("ClubDjBoothStation");
            djBoothRoot.transform.SetParent(djStage.transform, false);
            djBoothRoot.transform.localPosition = new Vector3(cx, 0.72f, 8.55f);
            djBoothRoot.transform.localRotation = Quaternion.identity;

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Club_DJBooth",
                djBoothRoot.transform,
                Vector3.zero,
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            // Live DJ Quick-Control Canvas seated flush on the DJ Booth's angled 22 deg VESA bracket
            BuildInteractiveTriggerCanvas(
                djBoothRoot.transform,
                "ClubDjQuickControlCanvas",
                new Vector3(0f, 1.54f, 0.16f),
                new Vector3(22f, 0f, 0f),
                new Vector2(1.14f, 0.44f),
                new Color(0.18f, 0.86f, 1.00f, 1f),
                "DJ DECK QUICK-CONTROL  |  MASTER SYNC",
                null,
                uiCtrl,
                new string[] { "Play / Pause", "Next Track", "Vote Skip", "5 Visualizers", "Loop Mode", "Audio Mode" },
                new string[] { "OnPlayPausePressed", "OnNextPressed", "OnVoteSkipPressed", "OnCycleVisualizerModePressed", "OnCycleLoopModeClicked", "OnToggleSpatialAudioPressed" },
                new Color[]
                {
                    new Color(0.08f, 0.52f, 0.38f, 1f),
                    new Color(0.10f, 0.36f, 0.58f, 1f),
                    new Color(0.45f, 0.26f, 0.14f, 1f),
                    new Color(0.38f, 0.16f, 0.54f, 1f),
                    new Color(0.16f, 0.25f, 0.42f, 1f),
                    new Color(0.08f, 0.44f, 0.56f, 1f)
                },
                3,
                mat);

            // Huge 8.4m x 4.72m Club LED Backdrop Screen wired into screenMgr.secondaryScreens[] (16:9 override)
            GameObject backdropObj = GameObject.CreatePrimitive(PrimitiveType.Quad);
            backdropObj.name = "ClubBackdropScreen";
            backdropObj.transform.SetParent(rigParent, false);
            backdropObj.transform.localPosition = new Vector3(cx, 4.35f, 11.45f);
            backdropObj.transform.localRotation = Quaternion.identity;
            backdropObj.transform.localScale = new Vector3(8.40f, 4.72f, 1f);
            Collider bdCol = backdropObj.GetComponent<Collider>();
            if (bdCol != null) UnityEngine.Object.DestroyImmediate(bdCol);
            clubBackdropRenderer = backdropObj.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                clubBackdropRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            CreateBox(djStage.transform, "BackdropBacking", new Vector3(cx, 4.35f, 11.55f), new Vector3(8.66f, 4.98f, 0.12f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(djStage.transform, "BackdropFrameTop", new Vector3(cx, 6.89f, 11.49f), new Vector3(8.90f, 0.16f, 0.20f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(djStage.transform, "BackdropFrameBot", new Vector3(cx, 1.81f, 11.49f), new Vector3(8.90f, 0.16f, 0.20f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(djStage.transform, "BackdropNeonL", new Vector3(cx - 4.35f, 4.35f, 11.44f), new Vector3(0.05f, 4.88f, 0.04f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(djStage.transform, "BackdropNeonR", new Vector3(cx + 4.35f, 4.35f, 11.44f), new Vector3(0.05f, 4.88f, 0.04f), mat.LedMagenta, Vector3.zero, false, false);
            discoAmbilightRenderers.Add(CreateAmbilightQuad(rigParent, "ClubBackdropAmbilight", new Vector3(cx, 4.35f, 11.82f), Vector3.zero, new Vector3(10.2f, 5.8f, 1f), mat.StageAmbilight));

            CreateCompactBanner(
                djStage.transform,
                "ClubStageBanner",
                new Vector3(cx, 7.25f, 11.42f),
                Vector3.zero,
                new Vector2(8.20f, 0.50f),
                new Color(0.18f, 0.86f, 1.00f, 1f),
                "VR-VIDEO NIGHTCLUB  |  AUDIOLINK + 4-CORNER BOX-TRUSS DMX LIGHTSHOW",
                "10 Moving Heads  |  2 Laser Fans  |  10 LED & Wall VU Bars  |  8m x 8m Reactive Dancefloor",
                mat);

            // 2 Flanking Club AudioLink Visualizer Pillars (X = 20.65 & 31.25, visualizerOnlyRenderers[])
            clubVisLeft = CreateClubVisualizerPillar(djStage.transform, rigParent, "ClubVisualizerLeft", cx - 5.30f, mainScreenRenderer, mat.LedCyan, mat);
            clubVisRight = CreateClubVisualizerPillar(djStage.transform, rigParent, "ClubVisualizerRight", cx + 5.30f, mainScreenRenderer, mat.LedMagenta, mat);

            // 4 Heavy Club Sound-System Stacks (2x VRV_Club_SubStack + 2x VRV_StudioSpeakerTower -> extraSpeakers[], toed inward)
            AudioSource subL = BuildClubSoundStack(djStage.transform, "ClubSubStackLeft", "VRV_Club_SubStack", new Vector3(18.95f, 0.72f, 10.15f), -14f, 1.0f, mat.LedCyan, mat);
            AudioSource spkL = BuildClubSoundStack(djStage.transform, "ClubTowerLeft", "VRV_StudioSpeakerTower", new Vector3(19.85f, 0.72f, 10.60f), -12f, 1.35f, mat.LedMagenta, mat);
            AudioSource spkR = BuildClubSoundStack(djStage.transform, "ClubTowerRight", "VRV_StudioSpeakerTower", new Vector3(32.05f, 0.72f, 10.60f), 12f, 1.35f, mat.LedCyan, mat);
            AudioSource subR = BuildClubSoundStack(djStage.transform, "ClubSubStackRight", "VRV_Club_SubStack", new Vector3(32.95f, 0.72f, 10.15f), 14f, 1.0f, mat.LedMagenta, mat);
            if (speakerSources != null)
            {
                if (subL != null) speakerSources.Add(subL);
                if (spkL != null) speakerSources.Add(spkL);
                if (spkR != null) speakerSources.Add(spkR);
                if (subR != null) speakerSources.Add(subR);
            }

            // 4. Right Elevated Neon Club Bar Terrace (X = +31.80..+36.45, Z = -7.00..+6.50, Y = 0.54m, walkable steps)
            GameObject barArea = new GameObject("DiscoNeonClubBar");
            barArea.transform.SetParent(wing.transform, false);

            CreateBox(barArea.transform, "BarTerraceDeck", new Vector3(34.125f, 0.27f, -0.25f), new Vector3(4.65f, 0.54f, 13.50f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(barArea.transform, "BarTerraceLedEdge", new Vector3(31.79f, 0.51f, -0.25f), new Vector3(0.025f, 0.035f, 13.40f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(barArea.transform, "BarTerraceLedSouth", new Vector3(34.125f, 0.51f, -7.01f), new Vector3(4.60f, 0.035f, 0.025f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(barArea.transform, "BarTerraceLedNorth", new Vector3(34.125f, 0.51f, 6.51f), new Vector3(4.60f, 0.035f, 0.025f), mat.LedCyan, Vector3.zero, false, false);

            // Walkable 3-step stairs at South (Z = -6.70..-4.30) and North (Z = +3.80..+6.20) ends of Bar Terrace
            float[] barStairZs = new float[] { -5.50f, 5.00f };
            for (int s = 0; s < barStairZs.Length; s++)
            {
                float bsz = barStairZs[s];
                CreateBox(barArea.transform, "BarStep1_" + s, new Vector3(31.18f, 0.09f, bsz), new Vector3(0.42f, 0.18f, 2.40f), mat.ObsidianStage, Vector3.zero, true, false);
                CreateBox(barArea.transform, "BarStep1Led_" + s, new Vector3(30.965f, 0.165f, bsz), new Vector3(0.02f, 0.02f, 2.34f), mat.LedCyan, Vector3.zero, false, false);
                CreateBox(barArea.transform, "BarStep2_" + s, new Vector3(31.59f, 0.18f, bsz), new Vector3(0.42f, 0.36f, 2.40f), mat.ObsidianStage, Vector3.zero, true, false);
                CreateBox(barArea.transform, "BarStep2Led_" + s, new Vector3(31.375f, 0.345f, bsz), new Vector3(0.02f, 0.02f, 2.34f), mat.LedMagenta, Vector3.zero, false, false);
            }
            BuildClubBalustrade(barArea.transform, "BarTerraceBalustrade", new Vector3(31.88f, 0.54f, -4.10f), new Vector3(31.88f, 0.54f, 3.60f), mat.LedMagenta, mat);

            // Sculpted TW_Club_BarCounter.fbx seated at Y = 0.54m (guest front faces -X into club)
            InstantiateTestWorldProp(
                "TW_Club_BarCounter",
                barArea.transform,
                new Vector3(34.80f, 0.54f, -0.50f),
                new Vector3(0f, 90f, 0f),
                Vector3.one,
                mat.TestWorldProps,
                true);

            // 5 Clickable VRCStation TW_Club_Barstool.fbx lined cleanly along footrest rail on terrace (X = 33.55, Y = 0.54, facing +X -> Y = -90)
            for (int b = 0; b < 5; b++)
            {
                float sz = -0.50f + (b - 2) * 0.86f;
                GameObject stool = InstantiateTestWorldProp(
                    "TW_Club_Barstool",
                    barArea.transform,
                    new Vector3(33.55f, 0.54f, sz),
                    new Vector3(0f, -90f, 0f),
                    Vector3.one,
                    mat.TestWorldProps,
                    true);
                stool.name = "ClubBarstool_" + (b + 1);
                AddSeatStationToObject(stool, new Vector3(0f, 0.72f, 0f), new Vector3(0f, 180f, 0f), new Vector3(0f, 0.05f, 0.62f), "Sit at Club Bar", false);
            }

            // Illuminated Multi-Shelf Backbar Bottle Wall + glowing bottle rows + Bar TV
            CreateBox(barArea.transform, "BackBarWallPanel", new Vector3(36.38f, 2.44f, -0.50f), new Vector3(0.10f, 3.80f, 5.40f), mat.BezelDark, Vector3.zero, false, false);
            CreateBox(barArea.transform, "BackBarNeonTop", new Vector3(36.32f, 4.30f, -0.50f), new Vector3(0.03f, 0.04f, 5.20f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(barArea.transform, "BackBarNeonLeft", new Vector3(36.32f, 2.44f, -3.14f), new Vector3(0.03f, 3.72f, 0.04f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(barArea.transform, "BackBarNeonRight", new Vector3(36.32f, 2.44f, 2.14f), new Vector3(0.03f, 3.72f, 0.04f), mat.LedMagenta, Vector3.zero, false, false);

            BuildBackbarBottleRack(barArea.transform, "BackbarShelfWing_South", 36.22f, -2.28f, mat);
            BuildBackbarBottleRack(barArea.transform, "BackbarShelfWing_North", 36.22f, 1.28f, mat);

            CreateBox(barArea.transform, "BarTvWallShelf", new Vector3(36.12f, 2.65f, -0.50f), new Vector3(0.46f, 0.06f, 1.20f), mat.Gunmetal, Vector3.zero, true, true);
            GameObject barTvMount = new GameObject("DiscoBarTvMount");
            barTvMount.transform.SetParent(barArea.transform, false);
            barTvMount.transform.localPosition = new Vector3(36.12f, 2.68f, -0.50f);
            barTvMount.transform.localRotation = Quaternion.Euler(0f, 90f, 0f);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_SecondaryMonitor",
                barTvMount.transform,
                Vector3.zero,
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                false);

            GameObject barTvQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            barTvQuad.name = "DiscoBarTvScreen";
            barTvQuad.transform.SetParent(rigParent, false);
            barTvQuad.transform.position = barTvMount.transform.TransformPoint(new Vector3(0f, 0.62f, -0.03f));
            barTvQuad.transform.rotation = barTvMount.transform.rotation;
            barTvQuad.transform.localScale = new Vector3(1.60f, 0.90f, 1f);
            Collider btvCol = barTvQuad.GetComponent<Collider>();
            if (btvCol != null) UnityEngine.Object.DestroyImmediate(btvCol);
            discoBarTvRenderer = barTvQuad.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                discoBarTvRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }

            discoAmbilightRenderers.Add(CreateAmbilightQuad(barTvMount.transform, "DiscoBarTvAmbilight", new Vector3(0f, 0.62f, 0.042f), Vector3.zero, new Vector3(1.78f, 1.08f, 1f), mat.StageAmbilight));

            CreateCompactBanner(
                barArea.transform,
                "DiscoClubBarSign",
                new Vector3(36.12f, 4.02f, -0.50f),
                new Vector3(0f, 90f, 0f),
                new Vector2(2.60f, 0.42f),
                new Color(1.00f, 0.14f, 0.68f, 1f),
                "VR-VIDEO NEON CLUB BAR",
                "Live Sync Bar TV (secondaryScreens[])  |  Illuminated Backbar",
                mat);

            // 5. Left Elevated VIP Bottle-Service Lounge Deck (X = +15.45..+20.20, Z = -4.50..+5.50, Y = 0.54m)
            GameObject vipDeck = new GameObject("DiscoLeftVipBottleLoungeDeck");
            vipDeck.transform.SetParent(wing.transform, false);
            CreateBox(vipDeck.transform, "VipDeck", new Vector3(17.825f, 0.27f, 0.50f), new Vector3(4.75f, 0.54f, 10.00f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(vipDeck.transform, "VipDeckEdgeLed", new Vector3(20.21f, 0.51f, 0.50f), new Vector3(0.025f, 0.035f, 9.90f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(vipDeck.transform, "VipDeckRug", new Vector3(17.75f, 0.548f, 0.50f), new Vector3(3.60f, 0.016f, 8.60f), mat.LoungeRug, Vector3.zero, false, false);

            // Walkable South & North steps into VIP Deck
            CreateBox(vipDeck.transform, "VipStepSouth1", new Vector3(17.85f, 0.09f, -5.06f), new Vector3(3.60f, 0.18f, 0.42f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(vipDeck.transform, "VipStepSouth1Led", new Vector3(17.85f, 0.165f, -5.275f), new Vector3(3.50f, 0.02f, 0.02f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(vipDeck.transform, "VipStepSouth2", new Vector3(17.85f, 0.18f, -4.68f), new Vector3(3.60f, 0.36f, 0.38f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(vipDeck.transform, "VipStepSouth2Led", new Vector3(17.85f, 0.345f, -4.875f), new Vector3(3.50f, 0.02f, 0.02f), mat.LedMagenta, Vector3.zero, false, false);

            CreateBox(vipDeck.transform, "VipStepNorth1", new Vector3(17.85f, 0.09f, 6.06f), new Vector3(3.60f, 0.18f, 0.42f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(vipDeck.transform, "VipStepNorth1Led", new Vector3(17.85f, 0.165f, 6.275f), new Vector3(3.50f, 0.02f, 0.02f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(vipDeck.transform, "VipStepNorth2", new Vector3(17.85f, 0.18f, 5.68f), new Vector3(3.60f, 0.36f, 0.38f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(vipDeck.transform, "VipStepNorth2Led", new Vector3(17.85f, 0.345f, 5.875f), new Vector3(3.50f, 0.02f, 0.02f), mat.LedMagenta, Vector3.zero, false, false);

            BuildClubBalustrade(vipDeck.transform, "VipDeckBalustrade", new Vector3(20.12f, 0.54f, -4.35f), new Vector3(20.12f, 0.54f, 5.35f), mat.LedCyan, mat);

            // 2 Plush Club Sofas + Obsidian Tables with Glowing Lanterns/Bottles overlooking the Dancefloor
            CreateArchitecturalSofa(vipDeck.transform, "VipDeckSofa_South", new Vector3(16.80f, 0.54f, -1.75f), 90f, 2.90f, true, mat);
            CreateArchitecturalSofa(vipDeck.transform, "VipDeckSofa_North", new Vector3(16.80f, 0.54f, 2.75f), 90f, 2.90f, true, mat);
            CreateCoffeeTable(vipDeck.transform, "VipDeckTable_South", new Vector3(18.25f, 0.54f, -1.75f), 90f, 1.55f, 0.68f, -0.46f, mat);
            CreateCoffeeTable(vipDeck.transform, "VipDeckTable_North", new Vector3(18.25f, 0.54f, 2.75f), 90f, 1.55f, 0.68f, 0.46f, mat);
            BuildTableBottleSet(vipDeck.transform, "VipBottleSet_South", new Vector3(18.25f, 0.938f, -1.48f), mat);
            BuildTableBottleSet(vipDeck.transform, "VipBottleSet_North", new Vector3(18.25f, 0.938f, 2.48f), mat);

            // 6. Club Entrance Foyer (Velvet-Rope Stanchions welcoming visitors through portal toward DMX Console & Dancefloor)
            GameObject foyer = new GameObject("ClubEntranceFoyer");
            foyer.transform.SetParent(wing.transform, false);
            CreateBox(foyer.transform, "EntranceRunner", new Vector3(17.95f, 0.006f, -9.80f), new Vector3(4.50f, 0.012f, 2.20f), mat.LoungeRug, Vector3.zero, false, false);
            CreateBox(foyer.transform, "EntranceRunnerLedA", new Vector3(17.95f, 0.013f, -10.90f), new Vector3(4.45f, 0.008f, 0.035f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(foyer.transform, "EntranceRunnerLedB", new Vector3(17.95f, 0.013f, -8.70f), new Vector3(4.45f, 0.008f, 0.035f), mat.LedMagenta, Vector3.zero, false, false);

            Material ropeVelvet = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_CinemaVelvet"))
                ? mat.TestWorldProps["TW_Mat_CinemaVelvet"]
                : mat.LedMagenta;
            float[] stanchionXs = new float[] { 16.25f, 17.65f, 19.05f, 20.45f };
            for (int r = 0; r < 2; r++)
            {
                float sz = (r == 0) ? -11.05f : -8.55f;
                for (int i = 0; i < stanchionXs.Length; i++)
                {
                    float sx = stanchionXs[i];
                    CreateBox(foyer.transform, "StanchionBase_" + r + "_" + i, new Vector3(sx, 0.02f, sz), new Vector3(0.28f, 0.04f, 0.28f), mat.Gunmetal, Vector3.zero, true, false);
                    CreateBox(foyer.transform, "StanchionPost_" + r + "_" + i, new Vector3(sx, 0.50f, sz), new Vector3(0.055f, 0.92f, 0.055f), mat.BrassAccent, Vector3.zero, false, false);
                    CreateBox(foyer.transform, "StanchionBall_" + r + "_" + i, new Vector3(sx, 0.98f, sz), new Vector3(0.085f, 0.085f, 0.085f), mat.BrassAccent, Vector3.zero, false, false);
                    if (i < stanchionXs.Length - 1)
                    {
                        float midX = (sx + stanchionXs[i + 1]) * 0.5f;
                        CreateBox(foyer.transform, "VelvetRope_" + r + "_" + i, new Vector3(midX, 0.80f, sz), new Vector3(1.36f, 0.045f, 0.045f), ropeVelvet, Vector3.zero, false, false);
                    }
                }
            }

            // 7. Rear VIP Club Lounge Booths along Back Wall (X = 23.4 & 28.5, Z = -10.55) + Disco Guide Board
            GameObject vip = new GameObject("DiscoVipClubBooths");
            vip.transform.SetParent(wing.transform, false);
            CreateBox(vip.transform, "VipBoothRug", new Vector3(cx, 0.008f, -10.00f), new Vector3(8.60f, 0.016f, 3.40f), mat.LoungeRug, Vector3.zero, false, false);
            CreateArchitecturalSofa(vip.transform, "VipBoothLeft", new Vector3(23.40f, 0f, -10.75f), 0f, 2.80f, true, mat);
            CreateArchitecturalSofa(vip.transform, "VipBoothRight", new Vector3(28.50f, 0f, -10.75f), 0f, 2.80f, true, mat);
            CreateCoffeeTable(vip.transform, "VipTableLeft", new Vector3(23.40f, 0f, -9.40f), 0f, 1.45f, 0.65f, -0.45f, mat);
            CreateCoffeeTable(vip.transform, "VipTableRight", new Vector3(28.50f, 0f, -9.40f), 0f, 1.45f, 0.65f, 0.45f, mat);

            CreateInfoBoard(
                vip.transform,
                "Board_DiscoArenaGuide",
                new Vector3(cx, 2.65f, -12.08f),
                new Vector3(0f, 180f, 0f),
                new Vector2(4.80f, 2.20f),
                new Color(0.18f, 0.86f, 1.00f, 1f),
                "NIGHTCLUB & DISCO ARENA  |  VR-VIDEO v3.0.6 LIGHTSHOW SUITE",
                "4-Corner Box-Truss Mega-Rig, 8m x 8m Dancefloor & AudioLink",
                "Powered by <b>VRVideoClubLightshowDriver</b> + 4 Quest-safe Single-Pass Stereo shaders:\n\n" +
                "  <color=#7DD3FC><b>- 4-Corner Superclub Truss Mega-Rig:</b></color> 10 Moving Heads + 2 Opposing 6-Aperture Laser Fans + 6 Overhead & 4 Wall VU LED Bars + Octagonal Halo.\n" +
                "  <color=#7DD3FC><b>- 8m x 8m Dancefloor, Bar Terrace & VIP Deck:</b></color> 4 butt-joined <b>Dancefloor</b> tiles + Elevated Neon Bar, 5 Barstools, Bottle Wall & Left VIP Lounge.\n" +
                "  <color=#7DD3FC><b>- Interactive DMX Console & Comfort:</b></color> Tap <b>Auto / Rave / Laser / Chill / Strobe / Off</b> plus per-player <b>Strobe-Safe</b> & <b>Brightness</b>!",
                "AudioLink anchored at Club Stage  |  Automatic Standalone _UdonVRVSpectrum Fallback Included",
                mat,
                false,
                null);
        }

        private static void BuildClubBalustrade(
            Transform parent,
            string name,
            Vector3 startBase,
            Vector3 endBase,
            Material railLedMat,
            MaterialPalette mat)
        {
            GameObject rail = new GameObject(name);
            rail.transform.SetParent(parent, false);
            Vector3 delta = endBase - startBase;
            float len = delta.magnitude;
            int posts = Math.Max(2, Mathf.RoundToInt(len / 2.2f) + 1);
            for (int i = 0; i < posts; i++)
            {
                float t = i / (float)(posts - 1);
                Vector3 bp = Vector3.Lerp(startBase, endBase, t);
                CreateBox(rail.transform, "Post_" + i, bp + new Vector3(0f, 0.46f, 0f), new Vector3(0.055f, 0.92f, 0.055f), mat.Gunmetal, Vector3.zero, true, false);
            }
            if (len > 0.05f)
            {
                Vector3 euler = Quaternion.LookRotation(delta.normalized, Vector3.up).eulerAngles;
                Vector3 mid = (startBase + endBase) * 0.5f;
                // Sleek open-sightline dual horizontal rails so barstools, bar counter & VIP sofas stay 100% visible!
                CreateBox(rail.transform, "SafetyCableLow", mid + new Vector3(0f, 0.32f, 0f), new Vector3(0.024f, 0.024f, len), mat.Gunmetal, euler, true, false);
                CreateBox(rail.transform, "SafetyCableMid", mid + new Vector3(0f, 0.62f, 0f), new Vector3(0.024f, 0.024f, len), mat.Gunmetal, euler, false, false);
                CreateBox(rail.transform, "TopRail", mid + new Vector3(0f, 0.93f, 0f), new Vector3(0.075f, 0.045f, len + 0.06f), mat.Gunmetal, euler, false, false);
                CreateBox(rail.transform, "TopRailLed", mid + new Vector3(0f, 0.96f, 0f), new Vector3(0.032f, 0.020f, len), railLedMat, euler, false, false);
            }
        }

        private static void BuildBackbarBottleRack(
            Transform parent,
            string name,
            float xPlane,
            float zCenter,
            MaterialPalette mat)
        {
            GameObject rack = new GameObject(name);
            rack.transform.SetParent(parent, false);
            Material bottleGlass = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_GlassBottle"))
                ? mat.TestWorldProps["TW_Mat_GlassBottle"]
                : mat.LedCyan;
            float[] shelfYs = new float[] { 1.62f, 2.12f, 2.62f };
            for (int s = 0; s < shelfYs.Length; s++)
            {
                float sy = shelfYs[s];
                Material edgeLed = (s % 2 == 0) ? mat.LedCyan : mat.LedMagenta;
                CreateBox(rack.transform, "ShelfPlank_" + s, new Vector3(xPlane - 0.14f, sy, zCenter), new Vector3(0.28f, 0.035f, 1.44f), mat.ObsidianStage, Vector3.zero, false, false);
                CreateBox(rack.transform, "ShelfGlow_" + s, new Vector3(xPlane - 0.285f, sy, zCenter), new Vector3(0.015f, 0.020f, 1.40f), edgeLed, Vector3.zero, false, false);
                CreateBox(rack.transform, "ShelfBackGlow_" + s, new Vector3(xPlane - 0.01f, sy + 0.045f, zCenter), new Vector3(0.018f, 0.032f, 1.38f), edgeLed, Vector3.zero, false, false);
                for (int b = 0; b < 5; b++)
                {
                    float bz = zCenter + (b - 2) * 0.25f;
                    float bh = 0.24f + ((b + s) % 3) * 0.045f;
                    CreateBox(rack.transform, "BottleBody_" + s + "_" + b, new Vector3(xPlane - 0.12f, sy + 0.018f + bh * 0.5f, bz), new Vector3(0.085f, bh, 0.085f), bottleGlass, Vector3.zero, false, false);
                    CreateBox(rack.transform, "BottleCap_" + s + "_" + b, new Vector3(xPlane - 0.12f, sy + 0.018f + bh + 0.025f, bz), new Vector3(0.036f, 0.05f, 0.036f), mat.BrassAccent, Vector3.zero, false, false);
                }
            }
        }

        private static void BuildTableBottleSet(
            Transform parent,
            string name,
            Vector3 basePos,
            MaterialPalette mat)
        {
            GameObject set = new GameObject(name);
            set.transform.SetParent(parent, false);
            set.transform.localPosition = basePos;
            Material bottleGlass = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_GlassBottle"))
                ? mat.TestWorldProps["TW_Mat_GlassBottle"]
                : mat.LedCyan;
            CreateBox(set.transform, "Tray", new Vector3(0f, 0.012f, 0f), new Vector3(0.32f, 0.024f, 0.32f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(set.transform, "TrayNeon", new Vector3(0f, 0.026f, 0f), new Vector3(0.28f, 0.008f, 0.28f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(set.transform, "BottleA", new Vector3(-0.06f, 0.17f, 0f), new Vector3(0.08f, 0.28f, 0.08f), bottleGlass, Vector3.zero, false, false);
            CreateBox(set.transform, "BottleACap", new Vector3(-0.06f, 0.33f, 0f), new Vector3(0.035f, 0.04f, 0.035f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(set.transform, "BottleB", new Vector3(0.06f, 0.14f, 0.03f), new Vector3(0.085f, 0.22f, 0.085f), bottleGlass, Vector3.zero, false, false);
            CreateBox(set.transform, "BottleBCap", new Vector3(0.06f, 0.27f, 0.03f), new Vector3(0.035f, 0.04f, 0.035f), mat.BrassAccent, Vector3.zero, false, false);
        }

        private static Renderer CreateClubVisualizerPillar(
            Transform stageParent,
            Transform rigParent,
            string name,
            float xPos,
            Renderer mainScreenRenderer,
            Material ledAccent,
            MaterialPalette mat)
        {
            CreateBox(stageParent, name + "_Backing", new Vector3(xPos, 3.77f, 11.46f), new Vector3(1.38f, 4.24f, 0.12f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(stageParent, name + "_Base", new Vector3(xPos, 1.18f, 11.46f), new Vector3(1.44f, 0.92f, 0.24f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(stageParent, name + "_LedL", new Vector3(xPos - 0.68f, 3.77f, 11.405f), new Vector3(0.035f, 4.18f, 0.04f), ledAccent, Vector3.zero, false, false);
            CreateBox(stageParent, name + "_LedR", new Vector3(xPos + 0.68f, 3.77f, 11.405f), new Vector3(0.035f, 4.18f, 0.04f), ledAccent, Vector3.zero, false, false);

            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = name;
            quad.transform.SetParent(rigParent, false);
            quad.transform.localPosition = new Vector3(xPos, 3.77f, 11.39f);
            quad.transform.localRotation = Quaternion.identity;
            quad.transform.localScale = new Vector3(1.25f, 4.10f, 1f);
            Collider col = quad.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            Renderer r = quad.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                r.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }
            return r;
        }

        private static AudioSource BuildClubSoundStack(
            Transform parent,
            string name,
            string modelName,
            Vector3 pos,
            float yRot,
            float scale,
            Material accentLed,
            MaterialPalette mat)
        {
            GameObject stack = new GameObject(name);
            stack.transform.SetParent(parent, false);
            stack.transform.localPosition = pos;
            stack.transform.localRotation = Quaternion.Euler(0f, yRot, 0f);

            GameObject model = VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                modelName,
                stack.transform,
                Vector3.zero,
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);
            model.transform.localScale = new Vector3(scale, scale, scale);
            CreateBox(stack.transform, "StackGlow", new Vector3(0f, 0.025f, -0.42f), new Vector3(0.86f, 0.03f, 0.02f), accentLed, Vector3.zero, false, false);

            GameObject audioObj = new GameObject("SpeakerAudioSource");
            audioObj.transform.SetParent(model.transform, false);
            audioObj.transform.localPosition = new Vector3(0f, 1.0f, -0.25f);
            AudioSource src = audioObj.AddComponent<AudioSource>();
            src.playOnAwake = false;
            src.spatialBlend = 0.85f;
            src.minDistance = 3.0f;
            src.maxDistance = 34.0f;
            src.rolloffMode = AudioRolloffMode.Logarithmic;
            return src;
        }

        private static GameObject BuildClubAudioAccentRings(Transform envParent, MaterialPalette mat)
        {
            GameObject ringsRoot = new GameObject("ClubAudioAccentRings");
            ringsRoot.transform.SetParent(envParent, false);

            // Neon club accent frames inside the Right Disco Arena flanking the Sound Stacks & DJ Stage apron
            CreateBox(ringsRoot.transform, "ClubRingLeftTop", new Vector3(18.95f, 3.22f, 10.15f), new Vector3(1.16f, 0.05f, 0.05f), mat.LedCyan, new Vector3(0f, 14f, 0f), false, false);
            CreateBox(ringsRoot.transform, "ClubRingRightTop", new Vector3(32.95f, 3.22f, 10.15f), new Vector3(1.16f, 0.05f, 0.05f), mat.LedMagenta, new Vector3(0f, -14f, 0f), false, false);
            CreateBox(ringsRoot.transform, "ClubStageApronGlow", new Vector3(25.95f, 0.74f, 7.42f), new Vector3(15.20f, 0.04f, 0.06f), mat.LedMagenta, Vector3.zero, false, false);

            return ringsRoot;
        }

        private static VRVideoClubLightshowDriver BuildClubLightshowDiscoZone(
            Transform envParent,
            Transform rigParent,
            VRVideoPlayerCore core,
            VRVideoVisualizerDriver visDriver,
            MaterialPalette mat)
        {
            const float cx = 25.95f;
            const float danceZ = 1.50f;
            const float leftX = 22.65f;
            const float rightX = 29.25f;
            const float rearZ = -2.40f;
            const float frontZ = 5.40f;
            const float canopyTopY = 6.51f;

            // 1. 4-Corner Box-Truss Mega-Rig Canopy around the 8m x 8m Dancefloor
            //    4 Vertical Structural Goalpost Towers (Y = 0.15m..6.15m) + 4 Corner Junction Cubes + Hoist Drops
            GameObject riggingRoot = new GameObject("ClubTrussCanopyRigging");
            riggingRoot.transform.SetParent(envParent, false);

            Vector2[] cornerXzs = new Vector2[]
            {
                new Vector2(leftX, rearZ),
                new Vector2(rightX, rearZ),
                new Vector2(leftX, frontZ),
                new Vector2(rightX, frontZ)
            };
            for (int c = 0; c < cornerXzs.Length; c++)
            {
                float tx = cornerXzs[c].x;
                float tz = cornerXzs[c].y;
                Material accent = (c % 2 == 0) ? mat.LedCyan : mat.LedMagenta;

                // Plinth resting cleanly at Y = 0.076..0.150m over the dancefloor border with zero z-fighting
                CreateBox(riggingRoot.transform, "TowerPlinth_" + c, new Vector3(tx, 0.113f, tz), new Vector3(0.54f, 0.074f, 0.54f), mat.ObsidianStage, Vector3.zero, true, true);
                CreateBox(riggingRoot.transform, "TowerPlinthLed_" + c, new Vector3(tx, 0.152f, tz), new Vector3(0.50f, 0.014f, 0.50f), accent, Vector3.zero, false, false);

                // Vertical 6m Box-Truss column (local X [-3..+3] rotated Z=+90 -> World Y [0.15..6.15], cross-section centered at (tx, tz))
                VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                    "VRV_Light_TrussBridge_6m",
                    riggingRoot.transform,
                    new Vector3(tx - 0.18f, 3.15f, tz),
                    new Vector3(0f, 0f, 90f),
                    VRVideoSetupWindow.PackagePrefabAssetsDir,
                    true);

                // Top Corner Junction Block (Y = 6.13..6.53) + ceiling safety hoist rod
                CreateBox(riggingRoot.transform, "CornerJunction_" + c, new Vector3(tx, 6.33f, tz), new Vector3(0.44f, 0.40f, 0.44f), mat.BezelDark, Vector3.zero, false, false);
                CreateBox(riggingRoot.transform, "CornerJunctionRim_" + c, new Vector3(tx, 6.33f, tz), new Vector3(0.46f, 0.05f, 0.46f), accent, Vector3.zero, false, false);
                CreateBox(riggingRoot.transform, "HoistRod_" + c, new Vector3(tx, 7.065f, tz), new Vector3(0.04f, 1.07f, 0.04f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(riggingRoot.transform, "CeilingAnchor_" + c, new Vector3(tx, 7.57f, tz), new Vector3(0.24f, 0.06f, 0.24f), mat.BezelDark, Vector3.zero, false, false);
            }

            // Coupler sleeves bridging Front & Rear 6m trusses cleanly into Corner Junction Blocks
            float[] fbZs = new float[] { frontZ, rearZ };
            for (int r = 0; r < fbZs.Length; r++)
            {
                CreateBox(riggingRoot.transform, "CouplerL_" + r, new Vector3(leftX + 0.26f, 6.33f, fbZs[r]), new Vector3(0.16f, 0.36f, 0.36f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(riggingRoot.transform, "CouplerR_" + r, new Vector3(rightX - 0.26f, 6.33f, fbZs[r]), new Vector3(0.16f, 0.36f, 0.36f), mat.Gunmetal, Vector3.zero, false, false);
            }

            // 2. Primary Front Overhead Truss (VRVideo_ClubLightshow_TrussRig.prefab at Z = +5.40): 4 Moving Heads + 1 Laser Fan + 2 Strobe Bars
            GameObject trussPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_ClubLightshow_TrussRig.prefab");
            GameObject trussObj = trussPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(trussPrefab)
                : VRVideoSetupWindow.CreateClubLightshowTrussRigPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            trussObj.name = "VRVideo_ClubLightshow_TrussRig";
            trussObj.transform.SetParent(rigParent, false);
            trussObj.transform.localPosition = new Vector3(cx, canopyTopY, frontZ);
            trussObj.transform.localRotation = Quaternion.identity;

            // 3. Secondary Rear Overhead Truss (Z = -2.40, rotated 180 deg): 2 Moving Heads + Opposing 6-Aperture Laser Array Bar + 2 Strobe Bars
            GameObject rearTrussRoot = new GameObject("DiscoRearLightshowTrussSpan");
            rearTrussRoot.transform.SetParent(rigParent, false);
            rearTrussRoot.transform.localPosition = new Vector3(cx, canopyTopY, rearZ);
            rearTrussRoot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Light_TrussBridge_6m",
                rearTrussRoot.transform,
                Vector3.zero,
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                false);

            List<GameObject> extraFixtures = new List<GameObject>();
            GameObject rearMhLeft = VRVideoSetupWindow.CreateMovingHeadBeamPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false, 18f, -42f, 0.62f);
            rearMhLeft.name = "RearMovingHead_Left";
            rearMhLeft.transform.SetParent(rearTrussRoot.transform, false);
            rearMhLeft.transform.localPosition = new Vector3(-2.40f, -0.360f, -0.156f);
            extraFixtures.Add(rearMhLeft);

            GameObject rearMhRight = VRVideoSetupWindow.CreateMovingHeadBeamPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false, -18f, -42f, 0.62f);
            rearMhRight.name = "RearMovingHead_Right";
            rearMhRight.transform.SetParent(rearTrussRoot.transform, false);
            rearMhRight.transform.localPosition = new Vector3(2.40f, -0.360f, -0.156f);
            extraFixtures.Add(rearMhRight);

            GameObject rearLaser = VRVideoSetupWindow.CreateLaserArrayBarPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            rearLaser.name = "RearLaserArray_Center";
            rearLaser.transform.SetParent(rearTrussRoot.transform, false);
            rearLaser.transform.localPosition = new Vector3(0f, -0.360f, -0.156f);
            extraFixtures.Add(rearLaser);

            GameObject rearStrobeLeft = VRVideoSetupWindow.CreateLedStrobeBarPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            rearStrobeLeft.name = "RearLedStrobeBar_Left";
            rearStrobeLeft.transform.SetParent(rearTrussRoot.transform, false);
            rearStrobeLeft.transform.localPosition = new Vector3(-1.72f, -0.180f, -0.180f);
            extraFixtures.Add(rearStrobeLeft);

            GameObject rearStrobeRight = VRVideoSetupWindow.CreateLedStrobeBarPrefabObject(
                VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            rearStrobeRight.name = "RearLedStrobeBar_Right";
            rearStrobeRight.transform.SetParent(rearTrussRoot.transform, false);
            rearStrobeRight.transform.localPosition = new Vector3(1.72f, -0.180f, -0.180f);
            extraFixtures.Add(rearStrobeRight);

            // 4. Left & Right Side Overhead Trusses connecting Front & Rear Corner Towers (4 Side Moving Heads + 2 Side LED Strobe Bars)
            float[] sideXs = new float[] { leftX, rightX };
            float[] sideYaws = new float[] { -90f, 90f };
            string[] sideNames = new string[] { "DiscoLeftLightshowTrussSpan", "DiscoRightLightshowTrussSpan" };
            for (int s = 0; s < 2; s++)
            {
                GameObject sideTrussRoot = new GameObject(sideNames[s]);
                sideTrussRoot.transform.SetParent(rigParent, false);
                sideTrussRoot.transform.localPosition = new Vector3(sideXs[s], canopyTopY, danceZ);
                sideTrussRoot.transform.localRotation = Quaternion.Euler(0f, sideYaws[s], 0f);

                GameObject sideSpan = VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                    "VRV_Light_TrussBridge_6m",
                    sideTrussRoot.transform,
                    Vector3.zero,
                    Vector3.zero,
                    VRVideoSetupWindow.PackagePrefabAssetsDir,
                    false);
                sideSpan.transform.localScale = new Vector3(7.42f / 6.0f, 1f, 1f);

                GameObject sideMhA = VRVideoSetupWindow.CreateMovingHeadBeamPrefabObject(
                    VRVideoSetupWindow.PackagePrefabAssetsDir, false, 16f, -46f, 0.56f);
                sideMhA.name = "SideMovingHead_" + s + "_A";
                sideMhA.transform.SetParent(sideTrussRoot.transform, false);
                sideMhA.transform.localPosition = new Vector3(-2.05f, -0.360f, -0.156f);
                extraFixtures.Add(sideMhA);

                GameObject sideMhB = VRVideoSetupWindow.CreateMovingHeadBeamPrefabObject(
                    VRVideoSetupWindow.PackagePrefabAssetsDir, false, -16f, -46f, 0.56f);
                sideMhB.name = "SideMovingHead_" + s + "_B";
                sideMhB.transform.SetParent(sideTrussRoot.transform, false);
                sideMhB.transform.localPosition = new Vector3(2.05f, -0.360f, -0.156f);
                extraFixtures.Add(sideMhB);

                GameObject sideStrobe = VRVideoSetupWindow.CreateLedStrobeBarPrefabObject(
                    VRVideoSetupWindow.PackagePrefabAssetsDir, false);
                sideStrobe.name = "SideLedStrobeBar_" + s;
                sideStrobe.transform.SetParent(sideTrussRoot.transform, false);
                sideStrobe.transform.localPosition = new Vector3(0f, -0.180f, -0.180f);
                extraFixtures.Add(sideStrobe);
            }

            // 5. 4 Vertical Wall Equalizer LED Matrix Pillars mounted on Club Side Columns (Euler(0, +-90, 90))
            float[] pillarZs = new float[] { -6.0f, 3.8f };
            for (int p = 0; p < pillarZs.Length; p++)
            {
                GameObject leftVu = VRVideoSetupWindow.CreateLedStrobeBarPrefabObject(
                    VRVideoSetupWindow.PackagePrefabAssetsDir, false);
                leftVu.name = "WallEqualizerVuPillar_L_" + p;
                leftVu.transform.SetParent(rigParent, false);
                leftVu.transform.localPosition = new Vector3(15.67f, 2.65f, pillarZs[p]);
                leftVu.transform.localRotation = Quaternion.Euler(0f, -90f, 90f);
                extraFixtures.Add(leftVu);

                GameObject rightVu = VRVideoSetupWindow.CreateLedStrobeBarPrefabObject(
                    VRVideoSetupWindow.PackagePrefabAssetsDir, false);
                rightVu.name = "WallEqualizerVuPillar_R_" + p;
                rightVu.transform.SetParent(rigParent, false);
                rightVu.transform.localPosition = new Vector3(36.23f, 2.65f, pillarZs[p]);
                rightVu.transform.localRotation = Quaternion.Euler(0f, 90f, 90f);
                extraFixtures.Add(rightVu);
            }

            // 6. Suspended Concentric Cyan/Magenta Octagonal Neon Canopy Halo above center of Dancefloor (25.95, 6.20, 1.50)
            BuildOctagonalNeonCanopyHalo(envParent, new Vector3(cx, 6.20f, danceZ), mat);

            // 6b. Faceted Mirrorball (VRVideoTestWorld/Mirrorball) suspended cleanly below the octagonal Neon Halo at (25.95, 5.05, 1.50)
            GameObject mirrorballRod = CreateBox(envParent, "DiscoMirrorballRod", new Vector3(cx, 5.62f, danceZ), new Vector3(0.035f, 1.12f, 0.035f), mat.Gunmetal, Vector3.zero, false, false);
            mirrorballRod.isStatic = false;
            GameObjectUtility.SetStaticEditorFlags(mirrorballRod, (StaticEditorFlags)0);
            GameObject mirrorball = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            mirrorball.name = "DiscoMirrorball";
            mirrorball.transform.SetParent(rigParent, false);
            mirrorball.transform.localPosition = new Vector3(cx, 5.05f, danceZ);
            mirrorball.transform.localScale = new Vector3(0.85f, 0.85f, 0.85f);
            mirrorball.isStatic = false;
            GameObjectUtility.SetStaticEditorFlags(mirrorball, (StaticEditorFlags)0);
            Collider mbCol = mirrorball.GetComponent<Collider>();
            if (mbCol != null) UnityEngine.Object.DestroyImmediate(mbCol);
            Renderer mbRen = mirrorball.GetComponent<Renderer>();
            if (mbRen != null)
            {
                mbRen.shadowCastingMode = ShadowCastingMode.Off;
                mbRen.receiveShadows = false;
                if (mat.ClubMirrorball != null) mbRen.sharedMaterial = mat.ClubMirrorball;
            }

            // 6c. Translucent Additive Club Floor Haze (VRVideoTestWorld/FloorHaze) hovering at Y = 0.085m over 8m x 8m Dancefloor
            GameObject floorHaze = GameObject.CreatePrimitive(PrimitiveType.Quad);
            floorHaze.name = "DiscoFloorHaze";
            floorHaze.transform.SetParent(rigParent, false);
            floorHaze.transform.localPosition = new Vector3(cx, 0.085f, danceZ);
            floorHaze.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            floorHaze.transform.localScale = new Vector3(9.5f, 9.5f, 1f);
            floorHaze.isStatic = false;
            GameObjectUtility.SetStaticEditorFlags(floorHaze, (StaticEditorFlags)0);
            Collider fhCol = floorHaze.GetComponent<Collider>();
            if (fhCol != null) UnityEngine.Object.DestroyImmediate(fhCol);
            Renderer fhRen = floorHaze.GetComponent<Renderer>();
            if (fhRen != null)
            {
                fhRen.shadowCastingMode = ShadowCastingMode.Off;
                fhRen.receiveShadows = false;
                if (mat.ClubFloorHaze != null) fhRen.sharedMaterial = mat.ClubFloorHaze;
            }

            // 7. Giant 8m x 8m (2x2 Seamlessly Tiled) Reactive Dancefloor centered around (25.95, 0.0, +1.50)
            GameObject floorPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Dancefloor_Visualizer.prefab");
            Vector2[] tileOffsets = new Vector2[]
            {
                new Vector2(-2.0f, -2.0f),
                new Vector2(2.0f, -2.0f),
                new Vector2(-2.0f, 2.0f),
                new Vector2(2.0f, 2.0f)
            };
            for (int i = 0; i < tileOffsets.Length; i++)
            {
                GameObject tileObj = floorPrefab != null
                    ? (GameObject)PrefabUtility.InstantiatePrefab(floorPrefab)
                    : VRVideoSetupWindow.CreateDancefloorVisualizerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
                tileObj.name = "VRVideo_Dancefloor_Tile_" + (i + 1);
                tileObj.transform.SetParent(rigParent, false);
                tileObj.transform.localPosition = new Vector3(cx + tileOffsets[i].x, 0f, danceZ + tileOffsets[i].y);
                tileObj.transform.localRotation = Quaternion.identity;
                extraFixtures.Add(tileObj);
            }

            // 8. Wire ALL Canopy + Wall VU + Dancefloor Fixtures to the SAME VRVideoClubLightshowDriver
            //    with vibrant live idle & club audio intensity!
            VRVideoClubLightshowDriver driver = trussObj.GetComponent<VRVideoClubLightshowDriver>();
            if (driver != null)
            {
                driver.core = core;
                driver.visualizerDriver = visDriver;
                driver.idleIntensity = 0.72f;
                driver.audioClubIntensity = 1.25f;

                for (int i = 0; i < extraFixtures.Count; i++)
                {
                    VRVideoSetupWindow.AttachLightshowFixtureToDriver(extraFixtures[i], driver);
                }

                // 9. Interactive Club Lightshow DMX Console inside the Club Entrance Foyer at (20.6, 0.0, -6.2)
                BuildClubLightshowDmxConsoleStand(envParent, driver, mat);

                UdonSharpEditorUtility.CopyProxyToUdon(driver);
                EditorUtility.SetDirty(driver);

                Debug.Log("[VRVideoTestWorld] Wired Right Disco Arena Superclub Lightshow: " +
                    "yokes=" + (driver.movingHeadYokes != null ? driver.movingHeadYokes.Length : 0) +
                    ", heads=" + (driver.movingHeadHeads != null ? driver.movingHeadHeads.Length : 0) +
                    ", beams=" + (driver.beamRenderers != null ? driver.beamRenderers.Length : 0) +
                    ", lasers=" + (driver.laserRenderers != null ? driver.laserRenderers.Length : 0) +
                    ", ledBars=" + (driver.ledBarRenderers != null ? driver.ledBarRenderers.Length : 0) +
                    ", dancefloors=" + (driver.dancefloorRenderers != null ? driver.dancefloorRenderers.Length : 0) +
                    ", lenses=" + (driver.fixtureLensRenderers != null ? driver.fixtureLensRenderers.Length : 0));
            }

            return driver;
        }

        private static VRVideoVenueThemeDriver BuildLiveBrandingAndVenueThemeZone(
            Transform envParent,
            Transform rigParent,
            VRVideoPlayerCore core,
            VRVideoRemoteClient remote,
            VRVideoScreenManager screenMgr,
            VRVideoAmbilightDriver ambilightDriver,
            VRVideoClubLightshowDriver clubLightshowDriver,
            MaterialPalette mat,
            List<GameObject> showroomBrandingObjects,
            List<Renderer> medallionLogoRenderers,
            List<Renderer> medallionColorARenderers,
            List<Renderer> medallionColorBRenderers)
        {
            // 1. Mount VRVideo_VenueTheme_Controller cleanly in Cozy Cabin Plaza opposite 4-Room Teleporter
            GameObject ctrlPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_VenueTheme_Controller.prefab");
            GameObject ctrlObj = ctrlPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(ctrlPrefab)
                : VRVideoSetupWindow.CreateVenueThemeControllerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            ctrlObj.name = "VRVideo_VenueTheme_Controller";
            ctrlObj.transform.SetParent(rigParent, false);
            ctrlObj.transform.localPosition = new Vector3(2.15f, 0f, -8.65f);
            ctrlObj.transform.localRotation = Quaternion.Euler(0f, 22f, 0f);

            VRVideoVenueThemeDriver driver = ctrlObj.GetComponent<VRVideoVenueThemeDriver>();
            if (driver == null)
            {
                return null;
            }

            VRVideoSetupWindow.AttachVenueThemeDriverToCore(driver, core);
            driver.remoteClient = remote;
            driver.screenManager = screenMgr;
            driver.ambilightDriver = ambilightDriver;
            driver.lightshowDriver = clubLightshowDriver;

            Texture2D logoFallback = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturesDir + "/VRVideo_LogoEmblem.png");
            Texture2D posterFallback = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturesDir + "/VRVideo_WorldThumbnail_4x3.png");
            Texture2D bannerFallback = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturesDir + "/VRVideo_WorldThumbnail_16x9.png");
            if (logoFallback != null) driver.defaultLogoTexture = logoFallback;
            if (posterFallback != null) driver.defaultPosterTexture = posterFallback;
            if (bannerFallback != null) driver.defaultBannerTexture = bannerFallback;

            GameObject wallSignPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_EventBrand_WallSign.prefab");
            GameObject stageBannerPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_EventBrand_StageBanner.prefab");

            // 2. Freestanding Cabin Brand Showcase Pylon beside Plaza + VRVideo_EventBrand_WallSign (visible right from Spawn!)
            GameObject cabinPylon = new GameObject("CabinBrandShowcasePylon");
            cabinPylon.transform.SetParent(envParent, false);
            cabinPylon.transform.localPosition = new Vector3(6.85f, 0f, -6.55f);
            cabinPylon.transform.localRotation = Quaternion.Euler(0f, 34f, 0f);
            CreateBox(cabinPylon.transform, "PylonPlinth", new Vector3(0f, 0.05f, 0.08f), new Vector3(1.96f, 0.10f, 0.56f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(cabinPylon.transform, "PylonBackWall", new Vector3(0f, 1.68f, 0.12f), new Vector3(1.88f, 3.16f, 0.24f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(cabinPylon.transform, "PylonSlats", new Vector3(0f, 1.68f, -0.01f), new Vector3(1.74f, 2.98f, 0.03f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(cabinPylon.transform, "PylonCap", new Vector3(0f, 3.28f, 0.10f), new Vector3(1.98f, 0.08f, 0.34f), mat.WalnutTrim, Vector3.zero, false, false);

            GameObject cabinPlazaWallSign = wallSignPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(wallSignPrefab)
                : VRVideoSetupWindow.CreateEventBrandWallSignPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            cabinPlazaWallSign.name = "CabinPlaza_EventBrand_WallSign";
            cabinPlazaWallSign.transform.SetParent(cabinPylon.transform, false);
            cabinPlazaWallSign.transform.localPosition = new Vector3(0f, 1.98f, -0.025f);
            cabinPlazaWallSign.transform.localRotation = Quaternion.identity;
            VRVideoSetupWindow.AttachBrandingObjectToDriver(cabinPlazaWallSign, driver);

            // 3. Flush Wall-Mounted WallSigns in Cabin Rear Bay & Cinema Foyer
            GameObject cabinRearWallSign = wallSignPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(wallSignPrefab)
                : VRVideoSetupWindow.CreateEventBrandWallSignPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            cabinRearWallSign.name = "CabinRear_EventBrand_WallSign";
            cabinRearWallSign.transform.SetParent(rigParent, false);
            cabinRearWallSign.transform.localPosition = new Vector3(-5.05f, 2.60f, -12.50f);
            cabinRearWallSign.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
            VRVideoSetupWindow.AttachBrandingObjectToDriver(cabinRearWallSign, driver);

            GameObject cinemaWallSign = wallSignPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(wallSignPrefab)
                : VRVideoSetupWindow.CreateEventBrandWallSignPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            cinemaWallSign.name = "CinemaFoyer_EventBrand_WallSign";
            cinemaWallSign.transform.SetParent(rigParent, false);
            cinemaWallSign.transform.localPosition = new Vector3(-20.20f, 2.65f, -12.20f);
            cinemaWallSign.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
            VRVideoSetupWindow.AttachBrandingObjectToDriver(cinemaWallSign, driver);

            // 4. Overhead Stage Banners clamped cleanly onto Cozy Cabin Ceiling Beam & Superclub DJ Stage Beam
            GameObject cabinStageBanner = stageBannerPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(stageBannerPrefab)
                : VRVideoSetupWindow.CreateEventBrandStageBannerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            cabinStageBanner.name = "Cabin_EventBrand_StageBanner";
            cabinStageBanner.transform.SetParent(rigParent, false);
            cabinStageBanner.transform.localPosition = new Vector3(0f, 6.38f, 4.50f);
            cabinStageBanner.transform.localRotation = Quaternion.identity;
            VRVideoSetupWindow.AttachBrandingObjectToDriver(cabinStageBanner, driver);

            GameObject clubStageBanner = stageBannerPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(stageBannerPrefab)
                : VRVideoSetupWindow.CreateEventBrandStageBannerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            clubStageBanner.name = "Club_EventBrand_StageBanner";
            clubStageBanner.transform.SetParent(rigParent, false);
            clubStageBanner.transform.localPosition = new Vector3(25.95f, 6.86f, 8.80f);
            clubStageBanner.transform.localRotation = Quaternion.identity;
            VRVideoSetupWindow.AttachBrandingObjectToDriver(clubStageBanner, driver);

            // 5. Wire Showroom Branding Units & Architectural Brand Medallions (RearCenterBrandMedallion + Stage Wings)
            if (showroomBrandingObjects != null)
            {
                for (int i = 0; i < showroomBrandingObjects.Count; i++)
                {
                    if (showroomBrandingObjects[i] != null)
                    {
                        VRVideoSetupWindow.AttachBrandingObjectToDriver(showroomBrandingObjects[i], driver);
                    }
                }
            }

            List<Renderer> logos = driver.logoRenderers != null ? new List<Renderer>(driver.logoRenderers) : new List<Renderer>();
            List<Renderer> neonA = driver.neonColorARenderers != null ? new List<Renderer>(driver.neonColorARenderers) : new List<Renderer>();
            List<Renderer> neonB = driver.neonColorBRenderers != null ? new List<Renderer>(driver.neonColorBRenderers) : new List<Renderer>();

            if (medallionLogoRenderers != null)
            {
                for (int i = 0; i < medallionLogoRenderers.Count; i++)
                {
                    if (medallionLogoRenderers[i] != null && !logos.Contains(medallionLogoRenderers[i]))
                    {
                        logos.Add(medallionLogoRenderers[i]);
                    }
                }
            }
            if (medallionColorARenderers != null)
            {
                for (int i = 0; i < medallionColorARenderers.Count; i++)
                {
                    if (medallionColorARenderers[i] != null && !neonA.Contains(medallionColorARenderers[i]))
                    {
                        neonA.Add(medallionColorARenderers[i]);
                    }
                }
            }
            if (medallionColorBRenderers != null)
            {
                for (int i = 0; i < medallionColorBRenderers.Count; i++)
                {
                    if (medallionColorBRenderers[i] != null && !neonB.Contains(medallionColorBRenderers[i]))
                    {
                        neonB.Add(medallionColorBRenderers[i]);
                    }
                }
            }

            driver.logoRenderers = logos.ToArray();
            driver.neonColorARenderers = neonA.ToArray();
            driver.neonColorBRenderers = neonB.ToArray();

            UdonSharpEditorUtility.CopyProxyToUdon(driver);
            EditorUtility.SetDirty(driver);

            Debug.Log("[VRVideoTestWorld] Wired Live Branding & Venue Theme Engine: " +
                "logos=" + (driver.logoRenderers != null ? driver.logoRenderers.Length : 0) +
                ", posters=" + (driver.posterRenderers != null ? driver.posterRenderers.Length : 0) +
                ", banners=" + (driver.bannerRenderers != null ? driver.bannerRenderers.Length : 0) +
                ", neonA=" + (driver.neonColorARenderers != null ? driver.neonColorARenderers.Length : 0) +
                ", neonB=" + (driver.neonColorBRenderers != null ? driver.neonColorBRenderers.Length : 0) +
                ", titles=" + (driver.eventTitleTexts != null ? driver.eventTitleTexts.Length : 0));

            return driver;
        }

        private static GameObject InstantiatePackagePrefabForShowcase(
            string prefabBaseName,
            string instanceName,
            Transform parent,
            Vector3 localPos,
            Vector3 localEuler,
            float uniformScale = 1.0f)
        {
            string prefabPath = VRVideoSetupWindow.PackagePrefabsDir + "/" + prefabBaseName + ".prefab";
            GameObject asset = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
            if (asset == null)
            {
                Debug.LogWarning("[VRVideoTestWorld] Missing showcase prefab asset: " + prefabPath);
                return null;
            }

            GameObject inst = (GameObject)PrefabUtility.InstantiatePrefab(asset);
            if (inst == null) return null;
            inst.name = string.IsNullOrEmpty(instanceName) ? prefabBaseName : instanceName;
            inst.transform.SetParent(parent, false);
            inst.transform.localPosition = localPos;
            inst.transform.localRotation = Quaternion.Euler(localEuler);
            if (Mathf.Abs(uniformScale - 1.0f) > 0.001f)
            {
                inst.transform.localScale = new Vector3(uniformScale, uniformScale, uniformScale);
            }
            return inst;
        }

        private static void BuildBrandingV2PavilionAndLiveIntegrations(
            Transform envParent,
            Transform expoParent,
            Transform rigParent,
            VRVideoPlayerCore core,
            VRVideoAudioLinkBridge audioBridge,
            VRVideoCinemaLightingHook cinemaLightingHook,
            VRVideoClubLightshowDriver clubLightshowDriver,
            VRVideoVenueThemeDriver venueThemeDriver,
            MaterialPalette mat,
            List<UdonSharpBehaviour> extraListenersOut)
        {
            GameObject showcaseRoot = new GameObject("BrandingV2_48Prefab_Showcase");
            showcaseRoot.transform.SetParent(rigParent, false);

            // 8 Named Scene Layer container roots (all default ON so every prop is visible on join, and live-toggleable from Web-Remote!)
            string[] layerNames = new string[]
            {
                "VIP Barrier",
                "Stage Flags",
                "Photo Zone",
                "3D Hologram",
                "LED Ticker",
                "Karaoke Stage",
                "Expo Booth",
                "Lounge Props"
            };
            GameObject[] layerRoots = new GameObject[8];
            bool[] layerDefaults = new bool[8];
            for (int i = 0; i < 8; i++)
            {
                GameObject lr = new GameObject("SceneLayer_0" + (i + 1) + "_" + layerNames[i].Replace(" ", ""));
                lr.transform.SetParent(showcaseRoot.transform, false);
                layerRoots[i] = lr;
                layerDefaults[i] = true;
            }

            List<GameObject> brandingObjects = new List<GameObject>();
            List<GameObject> lightshowObjects = new List<GameObject>();

            // =========================================================================
            // A. CENTER CABIN LIVE INTEGRATIONS (Totem, Solid-Wall NowPlaying, Lounge Glowsticks, Fireplace Audio Zone)
            //    (WelcomeArch moved to Pavilion Entrance Portal so Cozy Cabin Spawn stays 100% open & uncluttered!)
            // =========================================================================
            GameObject cabinInfoTotem = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_StandingInfoTotem",
                "Cabin_EventBrand_StandingInfoTotem",
                showcaseRoot.transform,
                new Vector3(-6.85f, 0f, -6.55f),
                new Vector3(0f, -34f, 0f));
            if (cabinInfoTotem != null) brandingObjects.Add(cabinInfoTotem);

            // Solid outer rear-left timber bay (X=[-12.36,-7.50], Z=-12.32 -- zero overlap with CabinRear_EventBrand_WallSign at X=-5.05!)
            GameObject cabinNowPlaying = InstantiatePackagePrefabForShowcase(
                "VRVideo_Addon_NowPlayingTickerBoard",
                "Cabin_Addon_NowPlayingTickerBoard",
                showcaseRoot.transform,
                new Vector3(-9.90f, 2.65f, -12.32f),
                new Vector3(0f, 180f, 0f));
            if (cabinNowPlaying != null) brandingObjects.Add(cabinNowPlaying);

            // Cleanly seated on the open left half of CoffeeTableRight (top Y=0.398; lamp sits on right at X=4.56)
            GameObject cabinGlowA = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_MerchGlowstick",
                "Cabin_EventBrand_MerchGlowstick_A",
                showcaseRoot.transform,
                new Vector3(3.32f, 0.425f, -3.50f),
                new Vector3(0f, -24f, 0f));
            if (cabinGlowA != null) brandingObjects.Add(cabinGlowA);

            GameObject cabinGlowB = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_MerchGlowstick",
                "Cabin_EventBrand_MerchGlowstick_B",
                showcaseRoot.transform,
                new Vector3(3.60f, 0.425f, -3.62f),
                new Vector3(0f, -48f, 0f));
            if (cabinGlowB != null) brandingObjects.Add(cabinGlowB);

            // Centered symmetrically around HearthCoffeeTable (-9.95, 9.95); X=[-11.43,-8.47] clears StageTier1 & SpeakerStackLeft completely!
            GameObject cabinAudioZone = InstantiatePackagePrefabForShowcase(
                "VRVideo_Addon_AudioZoneTrigger",
                "Cabin_Fireplace_AudioZoneTrigger",
                showcaseRoot.transform,
                new Vector3(-9.95f, 0f, 9.95f),
                Vector3.zero);
            if (cabinAudioZone != null)
            {
                cabinAudioZone.transform.localScale = new Vector3(0.58f, 1.0f, 0.58f);
                brandingObjects.Add(cabinAudioZone);
                VRVideoAudioZoneTrigger az = cabinAudioZone.GetComponentInChildren<VRVideoAudioZoneTrigger>(true);
                if (az != null)
                {
                    az.audioBridge = audioBridge;
                    az.zoneVolume = 0.35f;
                    az.zoneLabel = "Quiet Fireplace Chill Zone (35%)";
                    UdonSharpEditorUtility.CopyProxyToUdon(az);
                    EditorUtility.SetDirty(az);
                }
                CreateCompactBanner(
                    envParent,
                    "FireplaceAudioZonePlaque",
                    new Vector3(-11.45f, 1.35f, 7.85f),
                    new Vector3(0f, -45f, 0f),
                    new Vector2(1.48f, 0.28f),
                    new Color(0.20f, 0.84f, 0.98f, 1f),
                    "VRVideo_Addon_AudioZoneTrigger",
                    "Quiet Fireplace Nook -- Auto 35% Volume",
                    mat);
            }

            // =========================================================================
            // B. LEFT CINEMA WING LIVE INTEGRATIONS (Atmosphere Rig framing Rear Marquee + West Foyer Mirror)
            // =========================================================================
            GameObject cinemaAtmoRig = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_CinemaAtmosphereRig",
                "Cinema_Venue_CinemaAtmosphereRig",
                showcaseRoot.transform,
                new Vector3(-24.80f, 0f, -11.50f),
                new Vector3(0f, 180f, 0f));
            if (cinemaAtmoRig != null)
            {
                brandingObjects.Add(cinemaAtmoRig);
                VRVideoCinemaLightingHook rigHook = cinemaAtmoRig.GetComponentInChildren<VRVideoCinemaLightingHook>(true);
                if (rigHook != null)
                {
                    rigHook.core = core;
                    rigHook.idleIntensity = 0.85f;
                    rigHook.audioClubIntensity = 0.20f;
                    rigHook.cinemaVideoIntensity = 0.01f;
                    rigHook.transitionSpeed = 2.4f;
                    if (rigHook.houseLights != null)
                    {
                        for (int li = 0; li < rigHook.houseLights.Length; li++)
                        {
                            if (rigHook.houseLights[li] != null)
                            {
                                rigHook.houseLights[li].lightmapBakeType = LightmapBakeType.Realtime;
                                rigHook.houseLights[li].intensity = rigHook.idleIntensity;
                            }
                        }
                    }
                    UdonSharpEditorUtility.CopyProxyToUdon(rigHook);
                    EditorUtility.SetDirty(rigHook);
                    if (extraListenersOut != null) extraListenersOut.Add(rigHook);
                }
            }

            // Flush against the open West Cinema Foyer Wall facing +X into the foyer (zero wainscot/board overlap!)
            GameObject cinemaMirror = InstantiatePackagePrefabForShowcase(
                "VRVideo_Addon_MirrorToggleStation",
                "CinemaFoyer_Addon_MirrorToggleStation",
                showcaseRoot.transform,
                new Vector3(-32.08f, 0f, -8.40f),
                new Vector3(0f, -90f, 0f));
            if (cinemaMirror != null) brandingObjects.Add(cinemaMirror);

            // =========================================================================
            // C. RIGHT EDM SUPERCLUB LIVE INTEGRATIONS (Spaced cleanly across Entry Atrium, Dancefloor & DJ Stage!)
            // =========================================================================
            GameObject clubHolo3d = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_Holo3DCenterpiece",
                "Club_EventBrand_Holo3DCenterpiece",
                layerRoots[3].transform,
                new Vector3(29.55f, 0.72f, 7.80f),
                Vector3.zero);
            if (clubHolo3d != null) brandingObjects.Add(clubHolo3d);

            // Club Entry Foyer floor welcome gobo directly ahead of VIP Velvet Rope (Z=-10.15 -- 100% clear of FloatingLogo & Rope!)
            GameObject clubGobo = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_LogoGobo",
                "Club_EventBrand_LogoGobo",
                showcaseRoot.transform,
                new Vector3(25.95f, 0.032f, -10.15f),
                Vector3.zero);
            if (clubGobo != null) brandingObjects.Add(clubGobo);

            // Overhead ConfettiDrop between front truss (Z=5.40) and mirrorball (Z=1.50) -- zero truss/mirrorball collision!
            GameObject clubConfetti = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_ConfettiDrop",
                "Club_EventBrand_ConfettiDrop",
                showcaseRoot.transform,
                new Vector3(25.95f, 6.45f, 4.10f),
                Vector3.zero);
            if (clubConfetti != null) brandingObjects.Add(clubConfetti);

            GameObject clubSkyRing = InstantiatePackagePrefabForShowcase(
                "VRVideo_Lightshow_SkyNeonRing",
                "Club_Lightshow_SkyNeonRing",
                showcaseRoot.transform,
                new Vector3(25.95f, 6.20f, -6.50f),
                Vector3.zero,
                0.78f);
            if (clubSkyRing != null)
            {
                brandingObjects.Add(clubSkyRing);
                lightshowObjects.Add(clubSkyRing);
            }

            // Symmetrical stage-flank laser pillars pulled clear of Club Bar Steps & Truss legs
            GameObject clubPillarL = InstantiatePackagePrefabForShowcase(
                "VRVideo_Lightshow_BrandLaserPillar",
                "Club_Lightshow_BrandLaserPillar_L",
                showcaseRoot.transform,
                new Vector3(21.45f, 0f, 5.45f),
                Vector3.zero);
            if (clubPillarL != null)
            {
                brandingObjects.Add(clubPillarL);
                lightshowObjects.Add(clubPillarL);
            }

            GameObject clubPillarR = InstantiatePackagePrefabForShowcase(
                "VRVideo_Lightshow_BrandLaserPillar",
                "Club_Lightshow_BrandLaserPillar_R",
                showcaseRoot.transform,
                new Vector3(30.45f, 0f, 5.45f),
                Vector3.zero);
            if (clubPillarR != null)
            {
                brandingObjects.Add(clubPillarR);
                lightshowObjects.Add(clubPillarR);
            }

            // Coaxial Entry Atrium floating centerpiece (Y=[2.57,4.22] -- 2.57m headroom below, unobstructed ClubBackdropScreen!)
            GameObject clubFloatingLogo = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_FloatingLogo",
                "Club_EventBrand_FloatingLogo",
                showcaseRoot.transform,
                new Vector3(25.95f, 3.35f, -6.50f),
                Vector3.zero,
                0.78f);
            if (clubFloatingLogo != null) brandingObjects.Add(clubFloatingLogo);

            GameObject clubLedTicker = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_LedTickerRing",
                "Club_EventBrand_LedTickerRing",
                layerRoots[4].transform,
                new Vector3(25.95f, 4.95f, -6.50f),
                Vector3.zero,
                0.68f);
            if (clubLedTicker != null) brandingObjects.Add(clubLedTicker);

            // Stage-wing flags pulled 95cm clear of DiscoShell steel wall ribs
            GameObject clubFlagL = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_FestivalFlag",
                "Club_EventBrand_FestivalFlag_L",
                layerRoots[1].transform,
                new Vector3(17.35f, 0f, 9.20f),
                new Vector3(0f, -28f, 0f));
            if (clubFlagL != null) brandingObjects.Add(clubFlagL);

            GameObject clubFlagR = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_FestivalFlag",
                "Club_EventBrand_FestivalFlag_R",
                layerRoots[1].transform,
                new Vector3(34.55f, 0f, 9.20f),
                new Vector3(0f, 28f, 0f));
            if (clubFlagR != null) brandingObjects.Add(clubFlagR);

            // Facing -Z out toward the dancefloor (rotY=0)
            GameObject clubKaraoke = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_KaraokeMicStand",
                "Club_Venue_KaraokeMicStand",
                layerRoots[5].transform,
                new Vector3(22.40f, 0.72f, 7.80f),
                Vector3.zero);
            if (clubKaraoke != null) brandingObjects.Add(clubKaraoke);

            GameObject clubVipRope = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_VipVelvetRope",
                "Club_Venue_VipVelvetRope",
                layerRoots[0].transform,
                new Vector3(25.95f, 0f, -8.10f),
                Vector3.zero);
            if (clubVipRope != null) brandingObjects.Add(clubVipRope);

            // =========================================================================
            // D. SOUTH BRANDING ENGINE v2 & 48-PREFAB PAVILION (Z = [-50.40, -35.40])
            // =========================================================================
            // Grand Welcome Arch framing visitors stepping South from Creator Expo into the Pavilion!
            GameObject pavWelcomeArch = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_WelcomeArch",
                "Pavilion_EventBrand_WelcomeArch",
                showcaseRoot.transform,
                new Vector3(0f, 0f, -35.95f),
                new Vector3(0f, 180f, 0f));
            if (pavWelcomeArch != null) brandingObjects.Add(pavWelcomeArch);

            // --- West Bay: VIP Photo Zone & Lounge Furniture ---
            GameObject pavPhotoWall = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_PhotoWall",
                "Pavilion_EventBrand_PhotoWall",
                layerRoots[2].transform,
                new Vector3(-7.95f, 0f, -49.25f),
                new Vector3(0f, 180f, 0f));
            if (pavPhotoWall != null) brandingObjects.Add(pavPhotoWall);

            GameObject pavSelfieFrame = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_SelfieFrame",
                "Pavilion_EventBrand_SelfieFrame",
                layerRoots[2].transform,
                new Vector3(-5.60f, 0f, -46.20f),
                new Vector3(0f, 155f, 0f));
            if (pavSelfieFrame != null) brandingObjects.Add(pavSelfieFrame);

            GameObject pavVipSofa = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_VipLoungeSofa",
                "Pavilion_Venue_VipLoungeSofa",
                layerRoots[7].transform,
                new Vector3(-9.80f, 0f, -42.20f),
                new Vector3(0f, -90f, 0f));
            if (pavVipSofa != null) brandingObjects.Add(pavVipSofa);

            GameObject pavCocktailTable = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_CocktailTable_QR",
                "Pavilion_Venue_CocktailTable_QR",
                layerRoots[7].transform,
                new Vector3(-7.70f, 0f, -42.20f),
                Vector3.zero);
            if (pavCocktailTable != null) brandingObjects.Add(pavCocktailTable);

            GameObject pavTableGlow = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_MerchGlowstick",
                "Pavilion_CocktailTable_MerchGlowstick",
                layerRoots[7].transform,
                new Vector3(-7.55f, 1.07f, -42.15f),
                new Vector3(0f, 25f, 0f));
            if (pavTableGlow != null) brandingObjects.Add(pavTableGlow);

            GameObject pavVipRope = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_VipVelvetRope",
                "Pavilion_Venue_VipVelvetRope",
                layerRoots[0].transform,
                new Vector3(-6.20f, 0f, -39.60f),
                new Vector3(0f, 180f, 0f));
            if (pavVipRope != null) brandingObjects.Add(pavVipRope);

            CreateCompactBanner(
                expoParent,
                "PavilionWestPlaque",
                new Vector3(-8.00f, 3.32f, -50.24f),
                new Vector3(0f, 180f, 0f),
                new Vector2(4.20f, 0.44f),
                new Color(1.0f, 0.24f, 0.72f, 1f),
                "VIP PHOTO ZONE & BRAND-TINT LOUNGE",
                "PhotoWall + SelfieFrame + VipLoungeSofa + CocktailTable_QR + VipVelvetRope",
                mat);

            // --- Center Hero Stage: Sponsor Backwall, Branded DJ Booth, Talk Panel, Holo3D, Gobo, Confetti, Ticker, Flags ---
            GameObject pavSponsorWall = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_SponsorBackwall",
                "Pavilion_Venue_SponsorBackwall",
                showcaseRoot.transform,
                new Vector3(0f, 0f, -49.55f),
                new Vector3(0f, 180f, 0f));
            if (pavSponsorWall != null) brandingObjects.Add(pavSponsorWall);

            GameObject pavFloatingLogo = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_FloatingLogo",
                "Pavilion_EventBrand_FloatingLogo",
                showcaseRoot.transform,
                new Vector3(0f, 4.48f, -49.10f),
                new Vector3(0f, 180f, 0f));
            if (pavFloatingLogo != null) brandingObjects.Add(pavFloatingLogo);

            GameObject pavDjBooth = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_DjBooth_Branded",
                "Pavilion_Venue_DjBooth_Branded",
                showcaseRoot.transform,
                new Vector3(-2.40f, 0f, -44.80f),
                new Vector3(0f, 168f, 0f));
            if (pavDjBooth != null) brandingObjects.Add(pavDjBooth);

            GameObject pavKaraoke = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_KaraokeMicStand",
                "Pavilion_Venue_KaraokeMicStand",
                layerRoots[5].transform,
                new Vector3(-4.55f, 0f, -43.30f),
                new Vector3(0f, 162f, 0f));
            if (pavKaraoke != null) brandingObjects.Add(pavKaraoke);

            GameObject pavLedTicker = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_LedTickerRing",
                "Pavilion_EventBrand_LedTickerRing",
                layerRoots[4].transform,
                new Vector3(0f, 4.95f, -43.50f),
                Vector3.zero,
                0.82f);
            if (pavLedTicker != null) brandingObjects.Add(pavLedTicker);

            GameObject pavConfetti = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_ConfettiDrop",
                "Pavilion_EventBrand_ConfettiDrop",
                showcaseRoot.transform,
                new Vector3(0f, 6.42f, -43.50f),
                Vector3.zero);
            if (pavConfetti != null) brandingObjects.Add(pavConfetti);

            GameObject pavTalkDesk = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_TalkPanelDesk",
                "Pavilion_Venue_TalkPanelDesk",
                showcaseRoot.transform,
                new Vector3(2.55f, 0f, -44.30f),
                new Vector3(0f, 192f, 0f));
            if (pavTalkDesk != null) brandingObjects.Add(pavTalkDesk);

            GameObject pavHolo3d = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_Holo3DCenterpiece",
                "Pavilion_EventBrand_Holo3DCenterpiece",
                layerRoots[3].transform,
                new Vector3(0f, 0.0f, -39.50f),
                new Vector3(0f, 180f, 0f));
            if (pavHolo3d != null) brandingObjects.Add(pavHolo3d);

            GameObject pavGobo = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_LogoGobo",
                "Pavilion_EventBrand_LogoGobo",
                showcaseRoot.transform,
                new Vector3(-2.45f, 0.032f, -39.50f),
                new Vector3(0f, 180f, 0f));
            if (pavGobo != null) brandingObjects.Add(pavGobo);

            GameObject pavFlagL = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_FestivalFlag",
                "Pavilion_EventBrand_FestivalFlag_L",
                layerRoots[1].transform,
                new Vector3(-3.95f, 0f, -48.20f),
                new Vector3(0f, 180f, 0f));
            if (pavFlagL != null) brandingObjects.Add(pavFlagL);

            GameObject pavFlagR = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_FestivalFlag",
                "Pavilion_EventBrand_FestivalFlag_R",
                layerRoots[1].transform,
                new Vector3(3.95f, 0f, -48.20f),
                new Vector3(0f, 180f, 0f));
            if (pavFlagR != null) brandingObjects.Add(pavFlagR);

            // --- East Bay: Branded Bar Counter, Community Expo Booth, Totem, Now Playing Board, Mirror ---
            GameObject pavBar = InstantiatePackagePrefabForShowcase(
                "VRVideo_Venue_BrandedBarCounter",
                "Pavilion_Venue_BrandedBarCounter",
                showcaseRoot.transform,
                new Vector3(9.20f, 0f, -46.80f),
                new Vector3(0f, 125f, 0f));
            if (pavBar != null) brandingObjects.Add(pavBar);

            GameObject pavBarGlowA = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_MerchGlowstick",
                "Pavilion_Bar_MerchGlowstick_A",
                showcaseRoot.transform,
                new Vector3(8.75f, 1.16f, -46.45f),
                new Vector3(0f, 120f, 0f));
            if (pavBarGlowA != null) brandingObjects.Add(pavBarGlowA);

            GameObject pavBarGlowB = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_MerchGlowstick",
                "Pavilion_Bar_MerchGlowstick_B",
                showcaseRoot.transform,
                new Vector3(9.40f, 1.16f, -47.05f),
                new Vector3(0f, 145f, 0f));
            if (pavBarGlowB != null) brandingObjects.Add(pavBarGlowB);

            GameObject pavExpoBooth = InstantiatePackagePrefabForShowcase(
                "VRVideo_Addon_ExpoBoothModule",
                "Pavilion_Addon_ExpoBoothModule",
                layerRoots[6].transform,
                new Vector3(9.50f, 0f, -40.20f),
                new Vector3(0f, 90f, 0f));
            if (pavExpoBooth != null) brandingObjects.Add(pavExpoBooth);

            GameObject pavTotem = InstantiatePackagePrefabForShowcase(
                "VRVideo_EventBrand_StandingInfoTotem",
                "Pavilion_EventBrand_StandingInfoTotem",
                showcaseRoot.transform,
                new Vector3(4.40f, 0f, -37.80f),
                new Vector3(0f, 155f, 0f));
            if (pavTotem != null) brandingObjects.Add(pavTotem);

            // Mounted flush on the South Pavilion Wall directly behind the Bar Counter (unobstructed from every angle!)
            GameObject pavNowPlaying = InstantiatePackagePrefabForShowcase(
                "VRVideo_Addon_NowPlayingTickerBoard",
                "Pavilion_Addon_NowPlayingTickerBoard",
                showcaseRoot.transform,
                new Vector3(9.55f, 2.25f, -50.22f),
                new Vector3(0f, 180f, 0f));
            if (pavNowPlaying != null) brandingObjects.Add(pavNowPlaying);

            GameObject pavMirror = InstantiatePackagePrefabForShowcase(
                "VRVideo_Addon_MirrorToggleStation",
                "Pavilion_Addon_MirrorToggleStation",
                showcaseRoot.transform,
                new Vector3(6.55f, 0f, -49.55f),
                new Vector3(0f, 180f, 0f));
            if (pavMirror != null) brandingObjects.Add(pavMirror);

            CreateCompactBanner(
                expoParent,
                "PavilionEastPlaque",
                new Vector3(8.80f, 3.25f, -50.24f),
                new Vector3(0f, 180f, 0f),
                new Vector2(4.20f, 0.44f),
                new Color(0.20f, 0.84f, 0.62f, 1f),
                "BRANDED BAR, EXPO BOOTH & CREATOR ADD-ONS",
                "BrandedBarCounter + ExpoBoothModule + StandingInfoTotem + NowPlayingBoard + MirrorStation",
                mat);

            // --- Interactive Pavilion Local VR Demo Console (Cycle Venue / Brand-Drop / Welcome Toast / Reset) ---
            if (venueThemeDriver != null)
            {
                BuildPavilionBrandingDemoConsole(expoParent, venueThemeDriver, mat);
            }

            // =========================================================================
            // E. WIRE ALL NEW PREFABS TO VENUE THEME, LIGHTSHOW, WRISTBAND & CORE
            // =========================================================================
            if (venueThemeDriver != null)
            {
                for (int i = 0; i < brandingObjects.Count; i++)
                {
                    VRVideoSetupWindow.AttachBrandingObjectToDriver(brandingObjects[i], venueThemeDriver);
                }

                // Wire the 8 live showcase Scene Layer groups onto VRVideoVenueThemeDriver
                venueThemeDriver.customLayerNames = layerNames;
                venueThemeDriver.customLayerRoots = layerRoots;
                venueThemeDriver.customLayerDefaults = layerDefaults;

                // Preserve primary CinemaLightingHook & bind overhauled 12-segment Staff Wristband for live group branding!
                if (cinemaLightingHook != null)
                {
                    venueThemeDriver.cinemaLightingHook = cinemaLightingHook;
                }
                VRVideoStaffWristbandTracker staffWrist = UnityEngine.Object.FindObjectOfType<VRVideoStaffWristbandTracker>(true);
                if (staffWrist != null)
                {
                    venueThemeDriver.staffWristbandTracker = staffWrist;
                }

                UdonSharpEditorUtility.CopyProxyToUdon(venueThemeDriver);
                EditorUtility.SetDirty(venueThemeDriver);
            }

            if (clubLightshowDriver != null)
            {
                for (int i = 0; i < lightshowObjects.Count; i++)
                {
                    VRVideoSetupWindow.AttachLightshowFixtureToDriver(lightshowObjects[i], clubLightshowDriver);
                }
                UdonSharpEditorUtility.CopyProxyToUdon(clubLightshowDriver);
                EditorUtility.SetDirty(clubLightshowDriver);
            }

            // Wire all VRVideoNowPlayingBoard instances to core + themeDriver + creatorEventListeners[]
            VRVideoNowPlayingBoard[] npBoards = showcaseRoot.GetComponentsInChildren<VRVideoNowPlayingBoard>(true);
            for (int i = 0; i < npBoards.Length; i++)
            {
                VRVideoNowPlayingBoard b = npBoards[i];
                if (b == null) continue;
                b.core = core;
                b.themeDriver = venueThemeDriver;
                UdonSharpEditorUtility.CopyProxyToUdon(b);
                EditorUtility.SetDirty(b);
                if (extraListenersOut != null) extraListenersOut.Add(b);
            }

            Debug.Log("[VRVideoTestWorld] Mounted Branding Engine v2 Showcase & Live Integrations: " +
                "brandingPrefabs=" + brandingObjects.Count +
                ", lightshowPrefabs=" + lightshowObjects.Count +
                ", nowPlayingBoards=" + npBoards.Length +
                ", sceneLayers=8");
        }

        private static void BuildPavilionBrandingDemoConsole(
            Transform parent,
            VRVideoVenueThemeDriver driver,
            MaterialPalette mat)
        {
            GameObject stand = new GameObject("PavilionBrandingV2DemoConsole");
            stand.transform.SetParent(parent, false);
            stand.transform.localPosition = new Vector3(-3.80f, 0f, -36.85f);
            stand.transform.localRotation = Quaternion.Euler(0f, 160f, 0f);

            CreateBox(stand.transform, "ConsolePlinth", new Vector3(0f, 0.04f, 0f), new Vector3(0.96f, 0.08f, 0.48f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(stand.transform, "PedestalBody", new Vector3(0f, 0.50f, 0.02f), new Vector3(0.76f, 0.84f, 0.32f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(stand.transform, "DeskShelf", new Vector3(0f, 0.94f, 0f), new Vector3(0.96f, 0.05f, 0.46f), mat.ObsidianStage, Vector3.zero, true, true);

            CreateCompactBanner(
                stand.transform,
                "PavilionDemoPlaque",
                new Vector3(0f, 0.50f, -0.155f),
                Vector3.zero,
                new Vector2(0.72f, 0.24f),
                new Color(0.0f, 0.90f, 1.0f, 1f),
                "BRANDING ENGINE v2 DEMO",
                "Try Brand-Drop, Welcome HUD & Themes",
                mat);

            GameObject holder = new GameObject("DemoPanelHolder");
            holder.transform.SetParent(stand.transform, false);
            holder.transform.localPosition = new Vector3(0f, 1.28f, 0.03f);
            holder.transform.localRotation = Quaternion.Euler(20f, 0f, 0f);

            const float ppm = 700f;
            const float panelW = 0.96f;
            const float panelH = 0.56f;
            float pxW = panelW * ppm;
            float pxH = panelH * ppm;

            CreateBox(holder.transform, "PanelBezel", new Vector3(0f, 0f, 0.024f), new Vector3(panelW + 0.06f, panelH + 0.06f, 0.036f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(holder.transform, "PanelTopLed", new Vector3(0f, panelH * 0.5f + 0.034f, 0.004f), new Vector3(panelW * 0.88f, 0.016f, 0.016f), mat.LedMagenta, Vector3.zero, false, false);

            GameObject canvasObj = new GameObject("PavilionBrandingDemoCanvas");
            canvasObj.transform.SetParent(holder.transform, false);
            canvasObj.transform.localPosition = Vector3.zero;
            canvasObj.transform.localRotation = Quaternion.identity;
            float scale = 1f / ppm;
            canvasObj.transform.localScale = new Vector3(scale, scale, scale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(pxW, pxH);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.05f, 0.07f, 0.13f, 0.98f);

            Color cyan = new Color(0.18f, 0.86f, 1.0f, 1f);
            Color magenta = new Color(0.96f, 0.24f, 0.72f, 1f);
            CreateUiRectImage(canvasObj.transform, "TopStripL", new Vector2(0f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -10f), Vector2.zero, cyan);
            CreateUiRectImage(canvasObj.transform, "TopStripR", new Vector2(0.5f, 1f), new Vector2(1f, 1f), new Vector2(0f, -10f), Vector2.zero, magenta);

            CreateBoardText(
                canvasObj.transform,
                "Header",
                "BRANDING ENGINE v2  |  LOCAL VR DEMO",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(20f, -60f),
                new Vector2(-20f, -14f),
                24f,
                cyan,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                16f,
                28f);

            VRC.Udon.UdonBehaviour driverUdon = UdonSharpEditorUtility.GetBackingUdonBehaviour(driver);
            string[] labels = new string[] { "Cycle Venue Mode", "Brand-Drop Confetti", "Welcome Toast HUD", "Reset Live Theme" };
            string[] events = new string[] { "CycleLocalDemoVenue", "TriggerLocalBrandDrop", "ShowWelcomeToast", "ResetLocalDemoTheme" };
            Color[] colors = new Color[]
            {
                new Color(0.08f, 0.44f, 0.62f, 1f),
                new Color(0.58f, 0.14f, 0.50f, 1f),
                new Color(0.10f, 0.46f, 0.36f, 1f),
                new Color(0.26f, 0.28f, 0.36f, 1f)
            };

            float padX = 24f;
            float gapX = 18f;
            float gapY = 16f;
            float btnW = (pxW - padX * 2f - gapX) * 0.5f;
            float btnH = 112f;
            float row0Y = pxH * 0.5f - 80f - btnH * 0.5f;
            for (int i = 0; i < labels.Length; i++)
            {
                int row = i / 2;
                int col = i % 2;
                float x = -pxW * 0.5f + padX + col * (btnW + gapX) + btnW * 0.5f;
                float y = row0Y - row * (btnH + gapY);
                CreateDmxConsoleButton(
                    canvasObj.transform,
                    "PavDemoBtn_" + i,
                    labels[i],
                    new Vector2(x, y),
                    new Vector2(btnW, btnH),
                    colors[i],
                    driverUdon,
                    events[i]);
            }
        }

        private static void BuildOctagonalNeonCanopyHalo(Transform envParent, Vector3 center, MaterialPalette mat)
        {
            GameObject halo = new GameObject("DiscoCenterOctagonalHalo");
            halo.transform.SetParent(envParent, false);
            halo.transform.localPosition = center;

            float[] ringRadii = new float[] { 2.25f, 1.38f };
            float[] ringYs = new float[] { 0.00f, -0.14f };
            Material[] ringMats = new Material[] { mat.LedCyan, mat.LedMagenta };

            for (int r = 0; r < 2; r++)
            {
                float rad = ringRadii[r];
                float segLen = 2f * rad * Mathf.Tan(Mathf.PI / 8f);
                for (int k = 0; k < 8; k++)
                {
                    float ang = (k * 45f) * Mathf.Deg2Rad;
                    float px = Mathf.Sin(ang) * rad;
                    float pz = Mathf.Cos(ang) * rad;
                    Vector3 segPos = new Vector3(px, ringYs[r], pz);
                    Vector3 segRot = new Vector3(0f, k * 45f, 0f);
                    CreateBox(halo.transform, "HaloChassis_" + r + "_" + k, segPos, new Vector3(segLen + 0.06f, 0.08f, 0.10f), mat.BezelDark, segRot, false, false);
                    CreateBox(halo.transform, "HaloNeonBot_" + r + "_" + k, segPos + new Vector3(0f, -0.045f, 0f), new Vector3(segLen + 0.02f, 0.025f, 0.055f), ringMats[r], segRot, false, false);
                }
            }

            // Center dark anodized hub + 4 structural radial struts + ceiling suspension cables
            CreateBox(halo.transform, "CenterHub", new Vector3(0f, -0.06f, 0f), new Vector3(0.56f, 0.12f, 0.56f), mat.Gunmetal, new Vector3(0f, 45f, 0f), false, false);
            CreateBox(halo.transform, "CenterHubCore", new Vector3(0f, -0.13f, 0f), new Vector3(0.32f, 0.02f, 0.32f), mat.LedCyan, new Vector3(0f, 45f, 0f), false, false);
            for (int a = 0; a < 4; a++)
            {
                float yaw = a * 90f + 45f;
                float ang = yaw * Mathf.Deg2Rad;
                CreateBox(halo.transform, "Spoke_" + a, new Vector3(Mathf.Sin(ang) * 1.12f, 0.01f, Mathf.Cos(ang) * 1.12f), new Vector3(0.05f, 0.05f, 2.25f), mat.Gunmetal, new Vector3(0f, yaw, 0f), false, false);
                CreateBox(halo.transform, "HaloHoist_" + a, new Vector3(Mathf.Sin(ang) * 2.18f, 0.72f, Mathf.Cos(ang) * 2.18f), new Vector3(0.025f, 1.40f, 0.025f), mat.Gunmetal, Vector3.zero, false, false);
            }
        }

        private static void BuildClubLightshowDmxConsoleStand(
            Transform envParent,
            VRVideoClubLightshowDriver driver,
            MaterialPalette mat)
        {
            // Seated cleanly in Club Entrance Foyer at (20.6, 0.0, -6.2), rotated Y = +24 deg facing Dancefloor & DJ Stage
            GameObject stand = new GameObject("ClubLightshowDmxConsoleStand");
            stand.transform.SetParent(envParent, false);
            stand.transform.localPosition = new Vector3(20.6f, 0f, -6.2f);
            stand.transform.localRotation = Quaternion.Euler(0f, 24f, 0f);

            // Architectural plinth + gunmetal pedestal + walnut side cheeks + glowing cyan/violet accent trims
            CreateBox(stand.transform, "ConsolePlinth", new Vector3(0f, 0.04f, 0f), new Vector3(0.96f, 0.08f, 0.50f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(stand.transform, "PlinthLedCyan", new Vector3(-0.23f, 0.025f, -0.255f), new Vector3(0.42f, 0.02f, 0.015f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(stand.transform, "PlinthLedViolet", new Vector3(0.23f, 0.025f, -0.255f), new Vector3(0.42f, 0.02f, 0.015f), mat.LedViolet, Vector3.zero, false, false);

            CreateBox(stand.transform, "PedestalBody", new Vector3(0f, 0.52f, 0.02f), new Vector3(0.76f, 0.88f, 0.34f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(stand.transform, "WalnutCheekLeft", new Vector3(-0.42f, 0.52f, 0.02f), new Vector3(0.08f, 0.92f, 0.42f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(stand.transform, "WalnutCheekRight", new Vector3(0.42f, 0.52f, 0.02f), new Vector3(0.08f, 0.92f, 0.42f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(stand.transform, "BrassTrimLeft", new Vector3(-0.465f, 0.52f, -0.15f), new Vector3(0.014f, 0.82f, 0.018f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(stand.transform, "BrassTrimRight", new Vector3(0.465f, 0.52f, -0.15f), new Vector3(0.014f, 0.82f, 0.018f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(stand.transform, "DeskShelf", new Vector3(0f, 0.98f, 0f), new Vector3(0.96f, 0.05f, 0.48f), mat.ObsidianStage, Vector3.zero, true, true);

            // Front pedestal identification plaque
            CreateCompactBanner(
                stand.transform,
                "DmxConsolePlaque",
                new Vector3(0f, 0.54f, -0.165f),
                Vector3.zero,
                new Vector2(0.70f, 0.24f),
                new Color(0.22f, 0.78f, 0.98f, 1f),
                "CLUB DMX CONSOLE",
                "Synced DMX Presets  |  Local Comfort",
                mat);

            // Angled console riser housing + World-Space interactive VR UI Canvas (tilted 20 deg ergonomically)
            GameObject panelHolder = new GameObject("DmxPanelHolder");
            panelHolder.transform.SetParent(stand.transform, false);
            panelHolder.transform.localPosition = new Vector3(0f, 1.34f, 0.04f);
            panelHolder.transform.localRotation = Quaternion.Euler(20f, 0f, 0f);

            const float ppm = 800f;
            const float panelW = 0.92f;
            const float panelH = 0.66f;
            float pxW = panelW * ppm;
            float pxH = panelH * ppm;

            CreateBox(panelHolder.transform, "PanelBezel", new Vector3(0f, 0f, 0.026f), new Vector3(panelW + 0.06f, panelH + 0.06f, 0.04f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(panelHolder.transform, "PanelOuterTrim", new Vector3(0f, 0f, 0.048f), new Vector3(panelW + 0.09f, panelH + 0.09f, 0.018f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(panelHolder.transform, "PanelTopLed", new Vector3(0f, panelH * 0.5f + 0.036f, 0.004f), new Vector3(panelW * 0.86f, 0.016f, 0.016f), mat.LedCyan, Vector3.zero, false, false);

            GameObject canvasObj = new GameObject("ClubLightshowDmxCanvas");
            canvasObj.transform.SetParent(panelHolder.transform, false);
            canvasObj.transform.localPosition = Vector3.zero;
            canvasObj.transform.localRotation = Quaternion.identity;
            float scale = 1f / ppm;
            canvasObj.transform.localScale = new Vector3(scale, scale, scale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(pxW, pxH);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.045f, 0.065f, 0.115f, 0.98f);

            Color cyan = new Color(0.18f, 0.84f, 1.0f, 1f);
            Color magenta = new Color(0.95f, 0.24f, 0.72f, 1f);
            CreateUiRectImage(canvasObj.transform, "TopStripLeft", new Vector2(0f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -12f), Vector2.zero, cyan);
            CreateUiRectImage(canvasObj.transform, "TopStripRight", new Vector2(0.5f, 1f), new Vector2(1f, 1f), new Vector2(0f, -12f), Vector2.zero, magenta);

            CreateBoardText(
                canvasObj.transform,
                "Header",
                "CLUB LIGHTSHOW DMX CONSOLE  |  v3.0.6",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(24f, -68f),
                new Vector2(-24f, -16f),
                28f,
                cyan,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                20f,
                32f);

            // Live Status Readout Bar using UnityEngine.UI.Text (exact type bound on VRVideoClubLightshowDriver!)
            GameObject statusStrip = new GameObject("LiveStatusStrip");
            statusStrip.transform.SetParent(canvasObj.transform, false);
            RectTransform statusRt = statusStrip.AddComponent<RectTransform>();
            statusRt.anchorMin = new Vector2(0f, 1f);
            statusRt.anchorMax = new Vector2(1f, 1f);
            statusRt.offsetMin = new Vector2(24f, -128f);
            statusRt.offsetMax = new Vector2(-24f, -72f);
            Image statusBg = statusStrip.AddComponent<Image>();
            statusBg.color = new Color(0.08f, 0.12f, 0.20f, 1f);

            driver.presetStatusLabel = CreateLegacyUiText(
                statusStrip.transform,
                "PresetStatusLabel",
                "Lightshow: Auto",
                new Vector2(0f, 0f),
                new Vector2(0.36f, 1f),
                new Color(0.42f, 0.92f, 1.0f, 1f),
                22);
            driver.strobeSafeLabel = CreateLegacyUiText(
                statusStrip.transform,
                "StrobeSafeLabel",
                "Strobe-Safe: OFF",
                new Vector2(0.36f, 0f),
                new Vector2(0.69f, 1f),
                new Color(0.99f, 0.84f, 0.36f, 1f),
                22);
            driver.brightnessLabel = CreateLegacyUiText(
                statusStrip.transform,
                "BrightnessLabel",
                "Brightness: 100%",
                new Vector2(0.69f, 0f),
                new Vector2(1.0f, 1f),
                new Color(0.46f, 0.94f, 0.72f, 1f),
                22);

            VRC.Udon.UdonBehaviour driverUdon = UdonSharpEditorUtility.GetBackingUdonBehaviour(driver);

            // 6 Synced DMX Preset Buttons (3 x 2 grid)
            string[] presetLabels = new string[] { "Auto", "Rave", "Laser", "Chill", "Strobe", "Off" };
            string[] presetEvents = new string[]
            {
                "SetPresetAuto",
                "SetPresetRave",
                "SetPresetLaser",
                "SetPresetChill",
                "SetPresetStrobe",
                "SetPresetOff"
            };
            Color[] presetColors = new Color[]
            {
                new Color(0.08f, 0.44f, 0.62f, 1f),
                new Color(0.56f, 0.14f, 0.48f, 1f),
                new Color(0.28f, 0.18f, 0.62f, 1f),
                new Color(0.10f, 0.42f, 0.44f, 1f),
                new Color(0.56f, 0.32f, 0.10f, 1f),
                new Color(0.24f, 0.26f, 0.34f, 1f)
            };

            float padX = 28f;
            float gapX = 20f;
            float gapY = 16f;
            float btnW = (pxW - padX * 2f - gapX * 2f) / 3f;
            float btnH = 88f;
            float row0Y = pxH * 0.5f - 148f - btnH * 0.5f;

            for (int i = 0; i < presetLabels.Length; i++)
            {
                int row = i / 3;
                int col = i % 3;
                float x = -pxW * 0.5f + padX + col * (btnW + gapX) + btnW * 0.5f;
                float y = row0Y - row * (btnH + gapY);
                CreateDmxConsoleButton(
                    canvasObj.transform,
                    "PresetBtn_" + presetLabels[i],
                    presetLabels[i],
                    new Vector2(x, y),
                    new Vector2(btnW, btnH),
                    presetColors[i],
                    driverUdon,
                    presetEvents[i]);
            }

            // Bottom Local Comfort Row: Strobe-Safe + Cycle Brightness (local per-player, never synced!)
            float comfortW = (pxW - padX * 2f - gapX) * 0.5f;
            float comfortH = 88f;
            float comfortY = row0Y - 2f * (btnH + gapY) - 8f;
            CreateDmxConsoleButton(
                canvasObj.transform,
                "ToggleStrobeSafeBtn",
                "Strobe-Safe Comfort",
                new Vector2(-pxW * 0.5f + padX + comfortW * 0.5f, comfortY),
                new Vector2(comfortW, comfortH),
                new Color(0.10f, 0.46f, 0.32f, 1f),
                driverUdon,
                "ToggleStrobeSafe");
            CreateDmxConsoleButton(
                canvasObj.transform,
                "CycleBrightnessBtn",
                "Cycle Brightness",
                new Vector2(-pxW * 0.5f + padX + comfortW + gapX + comfortW * 0.5f, comfortY),
                new Vector2(comfortW, comfortH),
                new Color(0.16f, 0.30f, 0.52f, 1f),
                driverUdon,
                "CycleLocalBrightness");

            CreateBoardText(
                canvasObj.transform,
                "FooterNote",
                "DMX Presets sync to room  |  Strobe-Safe & Brightness are local per-player",
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                new Vector2(20f, 12f),
                new Vector2(-20f, 52f),
                20f,
                new Color(0.72f, 0.82f, 0.94f, 1f),
                FontStyles.Normal,
                TextAlignmentOptions.Center,
                true,
                15f,
                22f);
        }

        private static Text CreateLegacyUiText(
            Transform parent,
            string name,
            string initialText,
            Vector2 anchorMin,
            Vector2 anchorMax,
            Color color,
            int fontSize)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            RectTransform rt = obj.AddComponent<RectTransform>();
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.offsetMin = new Vector2(8f, 4f);
            rt.offsetMax = new Vector2(-8f, -4f);

            Text txt = obj.AddComponent<Text>();
            txt.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            txt.text = initialText;
            txt.fontSize = fontSize;
            txt.fontStyle = FontStyle.Bold;
            txt.color = color;
            txt.alignment = TextAnchor.MiddleCenter;
            txt.horizontalOverflow = HorizontalWrapMode.Overflow;
            txt.verticalOverflow = VerticalWrapMode.Overflow;
            txt.resizeTextForBestFit = true;
            txt.resizeTextMinSize = 14;
            txt.resizeTextMaxSize = fontSize;
            return txt;
        }

        private static void CreateDmxConsoleButton(
            Transform parent,
            string name,
            string label,
            Vector2 anchoredPos,
            Vector2 size,
            Color bgColor,
            VRC.Udon.UdonBehaviour udonBacking,
            string eventName)
        {
            GameObject btnObj = new GameObject(name);
            btnObj.transform.SetParent(parent, false);
            RectTransform brt = btnObj.AddComponent<RectTransform>();
            brt.anchoredPosition = anchoredPos;
            brt.sizeDelta = size;

            Image bImg = btnObj.AddComponent<Image>();
            bImg.color = bgColor;

            Button btn = btnObj.AddComponent<Button>();
            btn.targetGraphic = bImg;
            ColorBlock cb = btn.colors;
            cb.normalColor = Color.white;
            cb.highlightedColor = new Color(1.18f, 1.18f, 1.18f, 1f);
            cb.pressedColor = new Color(0.80f, 0.80f, 0.80f, 1f);
            btn.colors = cb;

            if (udonBacking != null && !string.IsNullOrEmpty(eventName))
            {
                UnityEventTools.AddStringPersistentListener(
                    btn.onClick,
                    new UnityAction<string>(udonBacking.SendCustomEvent),
                    eventName);
            }

            CreateBoardText(
                btnObj.transform,
                "Label",
                label,
                Vector2.zero,
                Vector2.one,
                new Vector2(12f, 8f),
                new Vector2(-12f, -8f),
                28f,
                Color.white,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                18f,
                32f);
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
                string candidate = Path.Combine(tmpPkg.resolvedPath, "Package Resources", "TMP Essential Resources.unitypackage");
                if (File.Exists(candidate))
                {
                    pkgPath = candidate;
                }
            }
            if (string.IsNullOrEmpty(pkgPath))
            {
                string fallback = Path.GetFullPath("Packages/com.unity.textmeshpro/Package Resources/TMP Essential Resources.unitypackage");
                if (File.Exists(fallback))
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
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationManager.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationWarningAnimator.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationConsoleView.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoStaffWristbandTracker.cs",
                "Packages/com.vrvideo.player/Runtime/Moderation/VRVideoModerationActionButton.cs",
                "Assets/VRVideoTestWorld/Scripts/VRVideoSeatStation.cs",
                "Assets/VRVideoTestWorld/Scripts/VRVideoTestWorldDirector.cs"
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

        // ------------------------------------------------------------------
        // Live Creator Inputs & Outputs Interactive Lab Pods + Stage Callouts
        // ------------------------------------------------------------------

        private static void BuildCreatorInputsAndOutputsLabs(
            Transform rigParent,
            Transform expoEnvParent,
            Transform cabinEnvParent,
            MaterialPalette mat,
            Renderer mainScreenRenderer,
            VRVideoUIController uiCtrl,
            out Renderer labExtraScreenRenderer,
            out Renderer labAmbilightPanelRenderer,
            out Renderer labAmbilightStripRenderer)
        {
            Color cyan = new Color(0.22f, 0.74f, 0.97f, 1f);
            Color emerald = new Color(0.20f, 0.83f, 0.60f, 1f);
            Color violet = new Color(0.66f, 0.33f, 0.97f, 1f);
            Color amber = new Color(0.96f, 0.62f, 0.04f, 1f);

            GameObject labsRoot = new GameObject("CreatorIOLabs");
            labsRoot.transform.SetParent(expoEnvParent, false);

            GameObject cabinPlaquesRoot = new GameObject("StageHardwareOutputPlaques");
            cabinPlaquesRoot.transform.SetParent(cabinEnvParent, false);

            // ---- POD A (Expo Left): CREATOR INPUTS LAB + LIVE STANDALONE WALL REMOTE ----
            GameObject inputPod = new GameObject("CreatorInputsLabPod");
            inputPod.transform.SetParent(labsRoot.transform, false);
            inputPod.transform.localPosition = new Vector3(-5.25f, 0f, -21.20f);
            inputPod.transform.localRotation = Quaternion.Euler(0f, 152f, 0f);

            BuildIoLabPedestal(inputPod.transform, "InputsPedestal", mat, mat.LedCyan);

            CreateCompactBanner(
                inputPod.transform,
                "InputsPodPlaque",
                new Vector3(0f, 0.50f, -0.455f),
                Vector3.zero,
                new Vector2(2.24f, 0.36f),
                cyan,
                "CREATOR INPUTS LAB  |  WALL REMOTE",
                "Try the 8 Live Trigger Buttons Above  |  Button.onClick -> SendCustomEvent",
                mat);

            // Slanted interactive 8-button Standalone Wall Remote mounted on the pedestal top (includes Karaoke Mode & World PIN Lock!)
            BuildInteractiveTriggerCanvas(
                inputPod.transform,
                "StandaloneWallRemoteCanvas",
                new Vector3(0f, 1.095f, -0.08f),
                new Vector3(28f, 0f, 0f),
                new Vector2(2.15f, 0.56f),
                cyan,
                "LIVE INPUT DEMO: STANDALONE WALL REMOTE (COPY INTO ANY ROOM / DJ BOOTH)",
                "Click live! Wire any UI Button -> UdonBehaviour.SendCustomEvent(methodName) -- zero coding required.",
                uiCtrl,
                new string[] { "Play / Pause", "Next Track", "Loop On/Off", "Vote Skip", "New Free Room", "Karaoke Mode", "World PIN Lock", "Mute / Unmute" },
                new string[] { "OnPlayPausePressed", "OnNextPressed", "OnLoopPressed", "OnVoteSkipPressed", "OnNewFreeRemoteRoomPressed", "OnToggleKaraokeModePressed", "OnToggleWorldPinPressed", "OnMutePressed" },
                new Color[]
                {
                    new Color(0.08f, 0.52f, 0.38f, 1f),
                    new Color(0.10f, 0.36f, 0.58f, 1f),
                    new Color(0.16f, 0.25f, 0.42f, 1f),
                    new Color(0.45f, 0.26f, 0.14f, 1f),
                    new Color(0.08f, 0.44f, 0.56f, 1f),
                    new Color(0.38f, 0.16f, 0.54f, 1f),
                    new Color(0.48f, 0.32f, 0.08f, 1f),
                    new Color(0.36f, 0.18f, 0.28f, 1f)
                },
                4,
                mat);

            // Raised architectural support columns holding the Creator Inputs blueprint board
            CreateBox(inputPod.transform, "BoardPostLeft", new Vector3(-0.96f, 1.56f, 0.34f), new Vector3(0.07f, 1.32f, 0.07f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(inputPod.transform, "BoardPostRight", new Vector3(0.96f, 1.56f, 0.34f), new Vector3(0.07f, 1.32f, 0.07f), mat.Gunmetal, Vector3.zero, false, false);

            CreateInfoBoard(
                inputPod.transform,
                "Board_CreatorInputs",
                new Vector3(0f, 2.38f, 0.28f),
                Vector3.zero,
                new Vector2(2.85f, 1.66f),
                cyan,
                "CREATOR INPUTS  |  5 MODULAR WAYS TO FEED VR-VIDEO",
                "Reusable Inputs & Public UdonSharp Triggers",
                "Plug any combination of these built-in inputs into your own VRChat world without writing glue code:\n\n" +
                "  <color=#7DD3FC><b>[IN 1] Direct URL & Offline Playlist:</b></color> Bind <b>VRCUrlInputField</b> or fill <b>VRVideoPlayerCore.localPlaylistUrls[]</b>; trigger via <b>PlayDirectUrl(url)</b> or <b>PlayLocalPlaylistIndex(i)</b>.\n" +
                "  <color=#7DD3FC><b>[IN 2] 512-Room Web-Remote & Side QR:</b></color> Run <b>Tools -> VR-Video -> Bake NS8 Slots</b> to enable <b>/r/1../r/512</b> phone/PC remote + 1-click <b>AssignNewFreeRemoteRoom()</b>.\n" +
                "  <color=#7DD3FC><b>[IN 3] 256 Catalog + 2,048 Server Lists:</b></color> Auto-pulls Jellyfin, Navidrome, Plex, M3U, JSON & Community lists; call <b>PlayRemoteSlot(i)</b> or <b>PlayServerListSlot(...)</b>.\n" +
                "  <color=#7DD3FC><b>[IN 4] Zero-Code Wall Buttons (Try Below!):</b></color> Point any Unity UI <b>Button.onClick</b> to <b>SendCustomEvent</b> (<b>OnPlayPausePressed</b>, <b>OnNextPressed</b>, <b>OnLoopPressed</b>, <b>OnMutePressed</b>).\n" +
                "  <color=#7DD3FC><b>[IN 5] Sync & Moderation Knobs:</b></color> Configure <b>defaultLockMode</b>, <b>autoFallbackToNs8OnError</b>, <b>autoActivateRemoteRoomOnStart</b> & <b>voteSkipRatio</b> in Inspector.",
                "8 Drop-In 3D Prefabs: ModernGlass | CinemaConsole | ClubDJDeck | WallMountTV + 4 Auto-Attach Add-Ons",
                mat,
                false,
                null,
                32f);

            // ---- POD B (Expo Right): CREATOR OUTPUTS LAB + LIVE EXTRA SCREEN & AMBILIGHT HARDWARE ----
            GameObject outputPod = new GameObject("CreatorOutputsLabPod");
            outputPod.transform.SetParent(labsRoot.transform, false);
            outputPod.transform.localPosition = new Vector3(5.25f, 0f, -21.20f);
            outputPod.transform.localRotation = Quaternion.Euler(0f, 208f, 0f);

            BuildIoLabPedestal(outputPod.transform, "OutputsPedestal", mat, mat.LedEmerald);

            CreateCompactBanner(
                outputPod.transform,
                "OutputsPodPlaque",
                new Vector3(0f, 0.50f, -0.455f),
                Vector3.zero,
                new Vector2(2.24f, 0.36f),
                emerald,
                "CREATOR OUTPUTS LAB  |  LIVE HARDWARE",
                "Left: Extra Screen (screenRenderers[])  |  Right: Ambilight (ambilightRenderers[])",
                mat);

            // Live Sample #1 (Left Tabletop): Angled Extra Output Monitor wired into VRVideoScreenManager.screenRenderers[]
            GameObject monitorStand = new GameObject("LiveExtraScreenSample");
            monitorStand.transform.SetParent(outputPod.transform, false);
            monitorStand.transform.localPosition = new Vector3(-0.62f, 0.94f, 0.04f);
            CreateBox(monitorStand.transform, "MonitorBase", new Vector3(0f, 0.02f, 0f), new Vector3(0.46f, 0.04f, 0.24f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(monitorStand.transform, "MonitorNeck", new Vector3(0f, 0.14f, 0.04f), new Vector3(0.08f, 0.22f, 0.06f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(monitorStand.transform, "MonitorBezel", new Vector3(0f, 0.42f, 0.015f), new Vector3(1.04f, 0.62f, 0.04f), mat.BezelDark, new Vector3(-8f, 0f, 0f), false, false);
            CreateBox(monitorStand.transform, "MonitorTrim", new Vector3(0f, 0.42f, 0.032f), new Vector3(1.08f, 0.66f, 0.02f), mat.Gunmetal, new Vector3(-8f, 0f, 0f), false, false);

            GameObject labScreenQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            labScreenQuad.name = "LabExtraOutputScreen";
            labScreenQuad.transform.SetParent(monitorStand.transform, false);
            labScreenQuad.transform.localPosition = new Vector3(0f, 0.42f, -0.010f);
            labScreenQuad.transform.localRotation = Quaternion.Euler(-8f, 0f, 0f);
            labScreenQuad.transform.localScale = new Vector3(0.96f, 0.54f, 1f);
            Collider labScreenCol = labScreenQuad.GetComponent<Collider>();
            if (labScreenCol != null) UnityEngine.Object.DestroyImmediate(labScreenCol);
            labExtraScreenRenderer = labScreenQuad.GetComponent<Renderer>();
            if (mainScreenRenderer != null)
            {
                labExtraScreenRenderer.sharedMaterial = mainScreenRenderer.sharedMaterial;
            }
            CreateCompactBanner(
                monitorStand.transform,
                "LabScreenTag",
                new Vector3(0f, 0.835f, -0.025f),
                new Vector3(-8f, 0f, 0f),
                new Vector2(1.04f, 0.16f),
                cyan,
                "LIVE: screenRenderers[]",
                "VRVideo/ScreenVisualizer",
                mat);

            // Live Sample #2 (Right Tabletop): Sculptural GPU Ambilight Sample Frame + Desk Edge Strip
            GameObject ambSample = new GameObject("LiveAmbilightSample");
            ambSample.transform.SetParent(outputPod.transform, false);
            ambSample.transform.localPosition = new Vector3(0.62f, 0.94f, 0.04f);
            CreateBox(ambSample.transform, "AmbBase", new Vector3(0f, 0.02f, 0f), new Vector3(0.46f, 0.04f, 0.24f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(ambSample.transform, "AmbNeck", new Vector3(0f, 0.14f, 0.04f), new Vector3(0.08f, 0.22f, 0.06f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(ambSample.transform, "AmbBackFrame", new Vector3(0f, 0.42f, 0.02f), new Vector3(1.00f, 0.62f, 0.04f), mat.BezelDark, new Vector3(-8f, 0f, 0f), false, false);
            labAmbilightPanelRenderer = CreateAmbilightQuad(
                ambSample.transform,
                "LabAmbilightSamplePanel",
                new Vector3(0f, 0.42f, -0.008f),
                new Vector3(-8f, 0f, 0f),
                new Vector3(0.92f, 0.54f, 1f),
                mat.StageAmbilight);
            CreateCompactBanner(
                ambSample.transform,
                "LabAmbilightTag",
                new Vector3(0f, 0.835f, -0.025f),
                new Vector3(-8f, 0f, 0f),
                new Vector2(1.04f, 0.16f),
                violet,
                "LIVE: ambilightRenderers[]",
                "VRVideo/Ambilight (0 Cams)",
                mat);

            // Live GPU Ambilight strip running right across the front lip of the Outputs Pedestal
            labAmbilightStripRenderer = CreateAmbilightQuad(
                outputPod.transform,
                "LabAmbilightDeskStrip",
                new Vector3(0f, 0.89f, -0.435f),
                Vector3.zero,
                new Vector3(2.36f, 0.055f, 1f),
                mat.StageAmbilight);

            // Live 6-Button Output Switcher Strip along the front tabletop edge
            BuildInteractiveTriggerCanvas(
                outputPod.transform,
                "LiveOutputTestBarCanvas",
                new Vector3(0f, 0.995f, -0.30f),
                new Vector3(44f, 0f, 0f),
                new Vector2(2.34f, 0.28f),
                emerald,
                "LIVE OUTPUT TESTER (CLICK TO SEE SCREEN, AMBILIGHT, AUDIO & SUBTITLES REACT)",
                null,
                uiCtrl,
                new string[] { "5 Visualizers", "Ambilight", "3D SBS / OU", "Aspect Ratio", "2D / 3D Audio", "Subtitles CC" },
                new string[] { "OnCycleVisualizerModePressed", "OnCycleAmbilightPressed", "OnCycleStereoModePressed", "OnCycleAspectModePressed", "OnToggleSpatialAudioPressed", "OnToggleSubtitlesPressed" },
                new Color[]
                {
                    new Color(0.38f, 0.18f, 0.58f, 1f),
                    new Color(0.10f, 0.44f, 0.56f, 1f),
                    new Color(0.18f, 0.28f, 0.48f, 1f),
                    new Color(0.16f, 0.32f, 0.42f, 1f),
                    new Color(0.08f, 0.48f, 0.36f, 1f),
                    new Color(0.50f, 0.34f, 0.10f, 1f)
                },
                6,
                mat);

            // Raised architectural support columns holding the Creator Outputs blueprint board cleanly above the monitor tags
            CreateBox(outputPod.transform, "OutBoardPostLeft", new Vector3(-0.96f, 1.92f, 0.38f), new Vector3(0.07f, 1.98f, 0.07f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(outputPod.transform, "OutBoardPostRight", new Vector3(0.96f, 1.92f, 0.38f), new Vector3(0.07f, 1.98f, 0.07f), mat.Gunmetal, Vector3.zero, false, false);

            CreateInfoBoard(
                outputPod.transform,
                "Board_CreatorOutputs",
                new Vector3(0f, 2.86f, 0.32f),
                Vector3.zero,
                new Vector2(2.85f, 1.66f),
                emerald,
                "CREATOR OUTPUTS  |  5 LIVE WORLD OUTPUTS & UDON HOOKS",
                "Reusable Outputs You Can Bind to Any World Object",
                "Connect unlimited screens, Ambilight walls, speakers, subtitle bars, and custom Udon scripts in seconds:\n\n" +
                "  <color=#6EE7B7><b>[OUT 1] Multi-Screens & Secondary Zones:</b></color> Drag MeshRenderers into <b>screenRenderers[]</b> or <b>secondaryScreens[]</b> (per-screen aspect overrides).\n" +
                "  <color=#6EE7B7><b>[OUT 2] Real-Time GPU Ambilight (Right):</b></color> Drag walls, coves or strips into <b>ambilightRenderers[]</b> (<b>VRVideo/Ambilight</b>, zero extra cameras).\n" +
                "  <color=#6EE7B7><b>[OUT 3] AudioLink, Smooth Fade & Zones:</b></color> Assign <b>audioLinkBehaviour</b> & <b>extraSpeakers[]</b> for 0.6s fade, <b>SetZoneVolumeMultiplier()</b> & 2D/3D blend.\n" +
                "  <color=#6EE7B7><b>[OUT 4] Subtitles & Karaoke Pro Toast:</b></color> Wire TMP UI to <b>VRVideoSubtitleController</b> for 3-line Karaoke lyrics & 5s stage callouts.\n" +
                "  <color=#6EE7B7><b>[OUT 5] Creator Event-API & Lighting Hook:</b></color> Add scripts to <b>creatorEventListeners[]</b> (<b>TrackStarted</b>, <b>PlaybackState</b>, <b>AudioMode</b>) or <b>VRVideoCinemaLightingHook</b>.",
                "Test all live outputs below -- the monitor & Ambilight panel react immediately!",
                mat,
                false,
                null,
                32f);

            // ---- 3 Stage Hardware Output Callout Plaques (Anchored in Cozy Cabin Stage) ----
            CreateCompactBanner(
                cabinPlaquesRoot.transform,
                "StageOutputPlaque_AudioLink",
                new Vector3(-7.40f, 3.65f, 10.45f),
                Vector3.zero,
                new Vector2(2.10f, 0.34f),
                amber,
                "OUTPUT: AUDIOLINK + SPEAKERS",
                "VRVideoAudioLinkBridge -> audioLinkBehaviour & extraSpeakers[]",
                mat);

            CreateCompactBanner(
                cabinPlaquesRoot.transform,
                "StageOutputPlaque_VisualizerTower",
                new Vector3(-5.05f, 5.45f, 11.40f),
                Vector3.zero,
                new Vector2(1.70f, 0.30f),
                violet,
                "OUTPUT: VISUALIZER TOWER",
                "VRVideoScreenManager -> visualizerOnlyRenderers[]",
                mat);

            CreateCompactBanner(
                cabinPlaquesRoot.transform,
                "StageOutputPlaque_Subtitles",
                new Vector3(0f, 0.66f, 11.18f),
                Vector3.zero,
                new Vector2(2.25f, 0.24f),
                cyan,
                "OUTPUT: SYNCED CC & 3-LINE KARAOKE",
                "VRVideoSubtitleController -> subtitleText & subtitleBackground",
                mat);
        }

        private static void BuildIoLabPedestal(Transform parent, string name, MaterialPalette mat, Material ledMat)
        {
            GameObject ped = new GameObject(name);
            ped.transform.SetParent(parent, false);

            // Recessed obsidian plinth + glowing LED perimeter strip
            CreateBox(ped.transform, "Plinth", new Vector3(0f, 0.06f, 0f), new Vector3(2.36f, 0.12f, 0.74f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(ped.transform, "PlinthLed", new Vector3(0f, 0.02f, 0f), new Vector3(2.42f, 0.025f, 0.78f), ledMat, Vector3.zero, false, false);

            // Gunmetal body + walnut side cheeks + 2.55m x 0.86m beveled desktop (top at y = 0.94m)
            CreateBox(ped.transform, "Body", new Vector3(0f, 0.50f, 0f), new Vector3(2.38f, 0.76f, 0.72f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(ped.transform, "WalnutSideLeft", new Vector3(-1.24f, 0.46f, 0f), new Vector3(0.10f, 0.92f, 0.84f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(ped.transform, "WalnutSideRight", new Vector3(1.24f, 0.46f, 0f), new Vector3(0.10f, 0.92f, 0.84f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(ped.transform, "Desktop", new Vector3(0f, 0.91f, 0f), new Vector3(2.58f, 0.06f, 0.86f), mat.ObsidianStage, Vector3.zero, true, true);
        }

        private static void BuildInteractiveTriggerCanvas(
            Transform parent,
            string name,
            Vector3 localPos,
            Vector3 localEuler,
            Vector2 metersSize,
            Color accentColor,
            string headerText,
            string footerText,
            VRVideoUIController uiCtrl,
            string[] buttonLabels,
            string[] eventNames,
            Color[] buttonColors,
            int columns,
            MaterialPalette mat)
        {
            const float ppm = 400f;
            float pxW = metersSize.x * ppm;
            float pxH = metersSize.y * ppm;

            GameObject root = new GameObject(name + "_Root");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = localPos;
            root.transform.localRotation = Quaternion.Euler(localEuler);

            // Sleek matte bezel backing behind the interactive canvas (+localZ)
            CreateBox(root.transform, "BackingBezel", new Vector3(0f, 0f, 0.025f), new Vector3(metersSize.x + 0.06f, metersSize.y + 0.06f, 0.036f), mat.BezelDark, Vector3.zero, false, false);

            GameObject canvasObj = new GameObject(name);
            canvasObj.transform.SetParent(root.transform, false);
            canvasObj.transform.localPosition = Vector3.zero;
            canvasObj.transform.localRotation = Quaternion.identity;
            float scale = 1f / ppm;
            canvasObj.transform.localScale = new Vector3(scale, scale, scale);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(pxW, pxH);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.055f, 0.080f, 0.130f, 0.98f);

            CreateUiRectImage(canvasObj.transform, "TopStrip", new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(0f, -8f), Vector2.zero, accentColor);

            float headerH = 34f;
            CreateBoardText(
                canvasObj.transform,
                "Header",
                headerText,
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(18f, -headerH - 8f),
                new Vector2(-18f, -10f),
                17f,
                accentColor,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                12f,
                18f);

            float footerH = string.IsNullOrEmpty(footerText) ? 10f : 32f;
            if (!string.IsNullOrEmpty(footerText))
            {
                CreateBoardText(
                    canvasObj.transform,
                    "FooterHint",
                    footerText,
                    new Vector2(0f, 0f),
                    new Vector2(1f, 0f),
                    new Vector2(18f, 6f),
                    new Vector2(-18f, footerH),
                    14f,
                    new Color(0.70f, 0.80f, 0.92f, 1f),
                    FontStyles.Normal,
                    TextAlignmentOptions.Center,
                    true,
                    11f,
                    15f);
            }

            int count = buttonLabels != null ? buttonLabels.Length : 0;
            int rows = Math.Max(1, (count + columns - 1) / columns);
            float padX = 18f;
            float gapX = 12f;
            float gapY = 10f;
            float availW = pxW - (padX * 2f) - (gapX * (columns - 1));
            float availH = pxH - (headerH + 14f) - (footerH + 8f) - (gapY * (rows - 1));
            float btnW = availW / columns;
            float btnH = Math.Max(36f, availH / rows);

            VRC.Udon.UdonBehaviour udonBacking = uiCtrl != null
                ? UdonSharpEditorUtility.GetBackingUdonBehaviour(uiCtrl)
                : null;

            for (int i = 0; i < count; i++)
            {
                int row = i / columns;
                int col = i % columns;
                float xCenter = -pxW * 0.5f + padX + col * (btnW + gapX) + btnW * 0.5f;
                float yCenter = pxH * 0.5f - (headerH + 14f) - row * (btnH + gapY) - btnH * 0.5f;

                GameObject btnObj = new GameObject("TriggerBtn_" + i.ToString());
                btnObj.transform.SetParent(canvasObj.transform, false);
                RectTransform brt = btnObj.AddComponent<RectTransform>();
                brt.anchoredPosition = new Vector2(xCenter, yCenter);
                brt.sizeDelta = new Vector2(btnW, btnH);

                Image bImg = btnObj.AddComponent<Image>();
                Color baseCol = (buttonColors != null && i < buttonColors.Length)
                    ? buttonColors[i]
                    : new Color(0.14f, 0.28f, 0.44f, 1f);
                bImg.color = baseCol;

                Button btn = btnObj.AddComponent<Button>();
                btn.targetGraphic = bImg;
                ColorBlock cb = btn.colors;
                cb.normalColor = Color.white;
                cb.highlightedColor = new Color(1.18f, 1.18f, 1.18f, 1f);
                cb.pressedColor = new Color(0.80f, 0.80f, 0.80f, 1f);
                btn.colors = cb;

                if (udonBacking != null && eventNames != null && i < eventNames.Length && !string.IsNullOrEmpty(eventNames[i]))
                {
                    UnityEventTools.AddStringPersistentListener(
                        btn.onClick,
                        new UnityAction<string>(udonBacking.SendCustomEvent),
                        eventNames[i]);
                }

                CreateBoardText(
                    btnObj.transform,
                    "Label",
                    buttonLabels[i],
                    Vector2.zero,
                    Vector2.one,
                    new Vector2(8f, 4f),
                    new Vector2(-8f, -4f),
                    20f,
                    Color.white,
                    FontStyles.Bold,
                    TextAlignmentOptions.Center,
                    true,
                    12f,
                    22f);
            }
        }

        // ------------------------------------------------------------------
        // 4-Zone Overhaul Helpers: South Creator Expo, Teleporter, Mirrors, VRCStations & Lightmapping
        // ------------------------------------------------------------------

        private static GameObject BuildSouthCreatorExpoShell(
            Transform envParent,
            MaterialPalette mat,
            List<AudioSource> expoSpeakerSources)
        {
            GameObject expo = new GameObject("SouthCreatorExpoGallery");
            expo.transform.SetParent(envParent, false);

            // 1. Zero-Overlap Entry Tunnel (strictly Z = [-15.450, -12.500], X = [-2.200, +2.200], H = 3.800m)
            GameObject tunnel = new GameObject("ExpoEntryTunnel");
            tunnel.transform.SetParent(expo.transform, false);
            CreateBox(tunnel.transform, "TunnelFloor", new Vector3(0f, -0.25f, -13.975f), new Vector3(4.400f, 0.50f, 2.950f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelCeiling", new Vector3(0f, 4.05f, -13.975f), new Vector3(4.400f, 0.50f, 2.950f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelWallLeft", new Vector3(-2.35f, 2.15f, -13.975f), new Vector3(0.30f, 4.30f, 2.950f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelWallRight", new Vector3(2.35f, 2.15f, -13.975f), new Vector3(0.30f, 4.30f, 2.950f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(tunnel.transform, "TunnelSlatLeft", new Vector3(-2.175f, 1.90f, -13.975f), new Vector3(0.05f, 3.60f, 1.93f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelSlatRight", new Vector3(2.175f, 1.90f, -13.975f), new Vector3(0.05f, 3.60f, 1.93f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelFloorStripL", new Vector3(-1.95f, 0.004f, -13.975f), new Vector3(0.05f, 0.008f, 2.66f), mat.LedEmerald, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelFloorStripR", new Vector3(1.95f, 0.004f, -13.975f), new Vector3(0.05f, 0.008f, 2.66f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelCeilingStripL", new Vector3(-1.95f, 3.792f, -13.975f), new Vector3(0.045f, 0.016f, 1.93f), mat.LedEmerald, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "TunnelCeilingStripR", new Vector3(1.95f, 3.792f, -13.975f), new Vector3(0.045f, 0.016f, 1.93f), mat.LedCyan, Vector3.zero, false, false);

            // Brass threshold saddles along Z = -12.50 and Z = -15.45 spanning X = [-2.20, +2.20] (7mm proud -> zero Z-fighting!)
            CreateBox(tunnel.transform, "ExpoSaddleCabinBase", new Vector3(0f, 0.004f, -12.50f), new Vector3(4.38f, 0.008f, 0.16f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "ExpoSaddleCabinAccent", new Vector3(0f, 0.0115f, -12.50f), new Vector3(4.34f, 0.007f, 0.055f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "ExpoSaddleHallBase", new Vector3(0f, 0.004f, -15.45f), new Vector3(4.38f, 0.008f, 0.16f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(tunnel.transform, "ExpoSaddleHallAccent", new Vector3(0f, 0.0115f, -15.45f), new Vector3(4.34f, 0.007f, 0.055f), mat.LedEmerald, Vector3.zero, false, false);

            // 2. Crisp Bright Gallery Shell (X = [-12.500, +12.500], Z = [-32.450, -15.450], Center (0, 0, -23.95), H = 7.20m)
            GameObject shell = new GameObject("ExpoShell");
            shell.transform.SetParent(expo.transform, false);
            CreateBox(shell.transform, "ExpoFloor", new Vector3(0f, -0.25f, -23.95f), new Vector3(25.00f, 0.50f, 17.00f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoCeiling", new Vector3(0f, 7.45f, -23.95f), new Vector3(26.00f, 0.50f, 18.00f), mat.CeilingAcoustic, Vector3.zero, true, false);
            // Split ExpoBackWall (Z = -32.70) cleanly around the 4.4m x 4.0m center portal into the South Branding Engine v2 Pavilion!
            CreateBox(shell.transform, "ExpoBackWall_Left", new Vector3(-7.60f, 3.60f, -32.70f), new Vector3(10.80f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoBackWall_Right", new Vector3(7.60f, 3.60f, -32.70f), new Vector3(10.80f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoBackWall_Header", new Vector3(0f, 5.60f, -32.70f), new Vector3(4.40f, 3.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoLeftWall", new Vector3(-12.75f, 3.60f, -23.95f), new Vector3(0.50f, 7.20f, 17.00f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoRightWall", new Vector3(12.75f, 3.60f, -23.95f), new Vector3(0.50f, 7.20f, 17.00f), mat.WallAcousticLong, Vector3.zero, true, false);

            // Split ExpoFrontWall (Z = [-15.450, -14.950]) cleanly around ExpoEntryTunnel (X = [-2.50, +2.50], Y = [0, 4.30])
            CreateBox(shell.transform, "ExpoFrontWall_Left", new Vector3(-7.75f, 3.60f, -15.20f), new Vector3(10.50f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoFrontWall_Header", new Vector3(0f, 5.75f, -15.20f), new Vector3(5.00f, 2.90f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "ExpoFrontWall_Right", new Vector3(7.75f, 3.60f, -15.20f), new Vector3(10.50f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);

            // Gunmetal gallery baseboards split cleanly around the 4.4m Pavilion portal (zero doorway curb / Z-fighting!)
            CreateBox(shell.transform, "ExpoBaseboardBackL", new Vector3(-7.35f, 0.09f, -32.41f), new Vector3(10.30f, 0.18f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "ExpoBaseboardBackR", new Vector3(7.35f, 0.09f, -32.41f), new Vector3(10.30f, 0.18f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "ExpoBaseboardLeft", new Vector3(-12.46f, 0.09f, -23.95f), new Vector3(0.08f, 0.18f, 16.92f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "ExpoBaseboardRight", new Vector3(12.46f, 0.09f, -23.95f), new Vector3(0.08f, 0.18f, 16.92f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "ExpoCoveLeft", new Vector3(-12.41f, 6.91f, -23.95f), new Vector3(0.06f, 0.045f, 16.60f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(shell.transform, "ExpoCoveRight", new Vector3(12.41f, 6.91f, -23.95f), new Vector3(0.06f, 0.045f, 16.60f), mat.LedEmerald, Vector3.zero, false, false);
            CreateBox(shell.transform, "ExpoCoveBack", new Vector3(0f, 6.91f, -32.36f), new Vector3(24.60f, 0.045f, 0.06f), mat.LedSoftWhite, Vector3.zero, false, false);

            // Crisp architectural ceiling beams & soft-white gallery skylights
            float[] expoBeamZs = new float[] { -16.8f, -21.5f, -26.3f, -31.1f };
            for (int i = 0; i < expoBeamZs.Length; i++)
            {
                CreateBox(shell.transform, "ExpoCeilingBeam_" + i, new Vector3(0f, 7.00f, expoBeamZs[i]), new Vector3(24.8f, 0.36f, 0.28f), mat.Gunmetal, Vector3.zero, false, false);
            }
            float[] panelZs = new float[] { -19.15f, -23.95f, -28.70f };
            for (int i = 0; i < panelZs.Length; i++)
            {
                CreateBox(shell.transform, "ExpoSkylightFrameC_" + i, new Vector3(0f, 7.15f, panelZs[i]), new Vector3(5.40f, 0.06f, 2.50f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(shell.transform, "ExpoSkylightDiffC_" + i, new Vector3(0f, 7.125f, panelZs[i]), new Vector3(5.20f, 0.03f, 2.30f), mat.LedSoftWhite, Vector3.zero, false, false);
                CreateBox(shell.transform, "ExpoSkylightFrameL_" + i, new Vector3(-8.80f, 7.15f, panelZs[i]), new Vector3(2.40f, 0.06f, 2.40f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(shell.transform, "ExpoSkylightDiffL_" + i, new Vector3(-8.80f, 7.125f, panelZs[i]), new Vector3(2.20f, 0.03f, 2.20f), mat.LedSoftWhite, Vector3.zero, false, false);
                CreateBox(shell.transform, "ExpoSkylightFrameR_" + i, new Vector3(8.80f, 7.15f, panelZs[i]), new Vector3(2.40f, 0.06f, 2.40f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(shell.transform, "ExpoSkylightDiffR_" + i, new Vector3(8.80f, 7.125f, panelZs[i]), new Vector3(2.20f, 0.03f, 2.20f), mat.LedSoftWhite, Vector3.zero, false, false);
            }

            // 6 WoodSlat Exhibition Alcoves (Board_01..06) + Pilasters
            float[] pilZs = new float[] { -16.8f, -21.55f, -26.35f, -31.1f };
            for (int i = 0; i < pilZs.Length; i++)
            {
                CreateBox(shell.transform, "ExpoPilasterL_" + i, new Vector3(-12.36f, 3.56f, pilZs[i]), new Vector3(0.28f, 6.76f, 0.28f), mat.Gunmetal, Vector3.zero, true, false);
                CreateBox(shell.transform, "ExpoPilasterR_" + i, new Vector3(12.36f, 3.56f, pilZs[i]), new Vector3(0.28f, 6.76f, 0.28f), mat.Gunmetal, Vector3.zero, true, false);
            }
            float[] expoAlcoveZ = new float[] { -19.20f, -23.95f, -28.70f };
            for (int i = 0; i < expoAlcoveZ.Length; i++)
            {
                BuildSideWallAlcove(shell.transform, "ExpoLeftAlcove_" + (i + 1), -1f, expoAlcoveZ[i], mat);
                BuildSideWallAlcove(shell.transform, "ExpoRightAlcove_" + (i + 1), 1f, expoAlcoveZ[i], mat);
            }

            // 2 Wide Rear Exhibition Alcoves (Board_07 & Board_08 at X = +-5.6, Z = -32.15, framing the 4.4m Pavilion portal!)
            float[] rearBayX = new float[] { -5.6f, 5.6f };
            for (int i = 0; i < rearBayX.Length; i++)
            {
                float bx = rearBayX[i];
                GameObject bay = new GameObject("ExpoRearAlcove_" + (i + 1));
                bay.transform.SetParent(shell.transform, false);
                CreateBox(bay.transform, "WoodSlatBack", new Vector3(bx, 2.48f, -32.39f), new Vector3(5.8f, 4.25f, 0.08f), mat.WoodSlats, Vector3.zero, false, false);
                CreateBox(bay.transform, "LedGrooveLeft", new Vector3(bx - 2.78f, 2.48f, -32.34f), new Vector3(0.04f, 4.05f, 0.03f), mat.LedCyan, Vector3.zero, false, false);
                CreateBox(bay.transform, "LedGrooveRight", new Vector3(bx + 2.78f, 2.48f, -32.34f), new Vector3(0.04f, 4.05f, 0.03f), mat.LedEmerald, Vector3.zero, false, false);
                CreateBox(bay.transform, "SpotlightValance", new Vector3(bx, 4.66f, -32.12f), new Vector3(5.7f, 0.14f, 0.56f), mat.Gunmetal, Vector3.zero, false, false);
                CreateSpotlightCanister(bay.transform, "SpotLeft", new Vector3(bx - 1.5f, 4.52f, -31.93f), new Vector3(28f, 180f, 0f), mat);
                CreateSpotlightCanister(bay.transform, "SpotRight", new Vector3(bx + 1.5f, 4.52f, -31.93f), new Vector3(28f, 180f, 0f), mat);
            }

            // Directional Portal Header above the 4.4m Pavilion Archway
            CreateCompactBanner(
                shell.transform,
                "ExpoGalleryHeaderBanner",
                new Vector3(0f, 5.45f, -32.22f),
                new Vector3(0f, 180f, 0f),
                new Vector2(8.80f, 0.62f),
                new Color(0.20f, 0.84f, 0.98f, 1f),
                "BRANDING ENGINE v2 & 48-PREFAB PAVILION  |  WALK THROUGH",
                "Photo Wall  |  Selfie Frame  |  Holo3D  |  Brand-Drop  |  DJ & Bar  |  Talk Panel  |  Expo Booth  |  48 Prefabs",
                mat);

            // 2 Spatial Audio Monitors dedicated to Expo Zone (expoSpeakers[], toed inward toward Expo hall center)
            AudioSource expL = BuildStudioMonitorStack(expo.transform, "ExpoSpeakerLeft", new Vector3(-10.35f, 0f, -31.40f), -162f, mat.LedCyan, mat);
            AudioSource expR = BuildStudioMonitorStack(expo.transform, "ExpoSpeakerRight", new Vector3(10.35f, 0f, -31.40f), 162f, mat.LedEmerald, mat);
            if (expoSpeakerSources != null)
            {
                if (expL != null) expoSpeakerSources.Add(expL);
                if (expR != null) expoSpeakerSources.Add(expR);
            }

            // ---- 3. Connecting Tunnel & South Branding Engine v2 Pavilion Shell (25.0m W x 15.0m D x 7.2m H, Z = [-50.40, -35.40]) ----
            // Tunnel walls/ceiling strictly span Z = [-34.900, -32.950] (1.950m) between ExpoBackWall & PavilionFrontWall -> ZERO coplanar Z-fighting!
            GameObject pavTunnel = new GameObject("PavilionEntryTunnel");
            pavTunnel.transform.SetParent(expo.transform, false);
            CreateBox(pavTunnel.transform, "TunnelFloor", new Vector3(0f, -0.25f, -33.925f), new Vector3(4.400f, 0.50f, 2.950f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(pavTunnel.transform, "TunnelCeiling", new Vector3(0f, 4.25f, -33.925f), new Vector3(4.400f, 0.50f, 1.950f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(pavTunnel.transform, "TunnelWallLeft", new Vector3(-2.35f, 2.25f, -33.925f), new Vector3(0.30f, 4.50f, 1.950f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(pavTunnel.transform, "TunnelWallRight", new Vector3(2.35f, 2.25f, -33.925f), new Vector3(0.30f, 4.50f, 1.950f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(pavTunnel.transform, "TunnelFloorStripL", new Vector3(-1.95f, 0.004f, -33.925f), new Vector3(0.05f, 0.008f, 2.66f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(pavTunnel.transform, "TunnelFloorStripR", new Vector3(1.95f, 0.004f, -33.925f), new Vector3(0.05f, 0.008f, 2.66f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(pavTunnel.transform, "TunnelCeilingStripL", new Vector3(-1.95f, 3.98f, -33.925f), new Vector3(0.045f, 0.018f, 2.20f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(pavTunnel.transform, "TunnelCeilingStripR", new Vector3(1.95f, 3.98f, -33.925f), new Vector3(0.045f, 0.018f, 2.20f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(pavTunnel.transform, "PavSaddleNorth", new Vector3(0f, 0.004f, -32.45f), new Vector3(4.38f, 0.008f, 0.16f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(pavTunnel.transform, "PavSaddleSouth", new Vector3(0f, 0.004f, -35.40f), new Vector3(4.38f, 0.008f, 0.16f), mat.Gunmetal, Vector3.zero, false, false);

            GameObject pavShell = new GameObject("BrandingV2PavilionShell");
            pavShell.transform.SetParent(expo.transform, false);
            CreateBox(pavShell.transform, "PavilionFloor", new Vector3(0f, -0.25f, -42.90f), new Vector3(25.00f, 0.50f, 15.00f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionCeiling", new Vector3(0f, 7.45f, -42.90f), new Vector3(26.00f, 0.50f, 16.00f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionBackWall", new Vector3(0f, 3.60f, -50.65f), new Vector3(26.00f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionLeftWall", new Vector3(-12.75f, 3.60f, -42.90f), new Vector3(0.50f, 7.20f, 15.00f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionRightWall", new Vector3(12.75f, 3.60f, -42.90f), new Vector3(0.50f, 7.20f, 15.00f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionFrontWall_Left", new Vector3(-7.60f, 3.60f, -35.15f), new Vector3(10.80f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionFrontWall_Right", new Vector3(7.60f, 3.60f, -35.15f), new Vector3(10.80f, 7.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(pavShell.transform, "PavilionFrontWall_Header", new Vector3(0f, 5.60f, -35.15f), new Vector3(4.40f, 3.20f, 0.50f), mat.WallAcousticWide, Vector3.zero, true, false);

            CreateBox(pavShell.transform, "PavilionCoveLeft", new Vector3(-12.41f, 6.91f, -42.90f), new Vector3(0.06f, 0.045f, 14.60f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(pavShell.transform, "PavilionCoveRight", new Vector3(12.41f, 6.91f, -42.90f), new Vector3(0.06f, 0.045f, 14.60f), mat.LedMagenta, Vector3.zero, false, false);
            CreateBox(pavShell.transform, "PavilionCoveBack", new Vector3(0f, 6.91f, -50.32f), new Vector3(24.60f, 0.045f, 0.06f), mat.LedEmerald, Vector3.zero, false, false);

            float[] pavBeamZs = new float[] { -37.2f, -42.9f, -48.6f };
            for (int i = 0; i < pavBeamZs.Length; i++)
            {
                CreateBox(pavShell.transform, "PavilionBeam_" + i, new Vector3(0f, 7.00f, pavBeamZs[i]), new Vector3(24.8f, 0.34f, 0.28f), mat.Gunmetal, Vector3.zero, false, false);
            }
            float[] pavSkyZs = new float[] { -40.05f, -45.75f };
            for (int i = 0; i < pavSkyZs.Length; i++)
            {
                CreateBox(pavShell.transform, "PavSkyFrameC_" + i, new Vector3(0f, 7.15f, pavSkyZs[i]), new Vector3(6.20f, 0.06f, 2.40f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(pavShell.transform, "PavSkyDiffC_" + i, new Vector3(0f, 7.125f, pavSkyZs[i]), new Vector3(6.00f, 0.03f, 2.20f), mat.LedSoftWhite, Vector3.zero, false, false);
                CreateBox(pavShell.transform, "PavSkyFrameL_" + i, new Vector3(-8.40f, 7.15f, pavSkyZs[i]), new Vector3(2.80f, 0.06f, 2.40f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(pavShell.transform, "PavSkyDiffL_" + i, new Vector3(-8.40f, 7.125f, pavSkyZs[i]), new Vector3(2.60f, 0.03f, 2.20f), mat.LedSoftWhite, Vector3.zero, false, false);
                CreateBox(pavShell.transform, "PavSkyFrameR_" + i, new Vector3(8.40f, 7.15f, pavSkyZs[i]), new Vector3(2.80f, 0.06f, 2.40f), mat.Gunmetal, Vector3.zero, false, false);
                CreateBox(pavShell.transform, "PavSkyDiffR_" + i, new Vector3(8.40f, 7.125f, pavSkyZs[i]), new Vector3(2.60f, 0.03f, 2.20f), mat.LedSoftWhite, Vector3.zero, false, false);
            }

            // 3 Quest-safe soft showroom fill lights so sculpted PBR brass, walnut, titanium trusses & cushions gleam
            float[] pavLightXs = new float[] { -7.80f, 0.0f, 7.80f };
            Color[] pavLightCols = new Color[]
            {
                new Color(0.92f, 0.95f, 1.00f, 1.0f),
                new Color(0.96f, 0.95f, 0.98f, 1.0f),
                new Color(1.00f, 0.95f, 0.90f, 1.0f)
            };
            for (int i = 0; i < pavLightXs.Length; i++)
            {
                GameObject plGo = new GameObject("PavilionShowroomFillLight_" + i);
                plGo.transform.SetParent(pavShell.transform, false);
                plGo.transform.localPosition = new Vector3(pavLightXs[i], 4.65f, -43.20f);
                Light pl = plGo.AddComponent<Light>();
                pl.type = LightType.Point;
                pl.range = 17.5f;
                pl.intensity = 1.25f;
                pl.color = pavLightCols[i];
                pl.shadows = LightShadows.None;
                pl.lightmapBakeType = LightmapBakeType.Baked;
            }

            CreateCompactBanner(
                pavShell.transform,
                "PavilionBackHeaderBanner",
                new Vector3(0f, 6.28f, -50.25f),
                new Vector3(0f, 180f, 0f),
                new Vector2(10.60f, 0.64f),
                new Color(0.0f, 0.90f, 1.0f, 1f),
                "VR-VIDEO v3.0.6  |  BRANDING ENGINE v2 & 48-PREFAB SHOWCASE PAVILION",
                "Live-Wired To VRVideoVenueThemeDriver  |  Change Colors, Logos, Kits, Atmosphere & 8 Scene Layers From Web-Remote!",
                mat);

            // Placed cleanly in the open South-West & South-East Pavilion corners, aimed diagonally inward toward Pavilion center
            AudioSource pavL = BuildStudioMonitorStack(expo.transform, "PavilionSpeakerLeft", new Vector3(-11.45f, 0f, -49.10f), -142f, mat.LedCyan, mat);
            AudioSource pavR = BuildStudioMonitorStack(expo.transform, "PavilionSpeakerRight", new Vector3(11.45f, 0f, -49.10f), 142f, mat.LedMagenta, mat);
            if (expoSpeakerSources != null)
            {
                if (pavL != null) expoSpeakerSources.Add(pavL);
                if (pavR != null) expoSpeakerSources.Add(pavR);
            }

            return expo;
        }

        private static Text BuildFourZoneTeleporterStand(
            Transform envParent,
            VRVideoTestWorldDirector director,
            MaterialPalette mat)
        {
            GameObject stand = new GameObject("FourZoneQuickTeleporterStand");
            stand.transform.SetParent(envParent, false);
            stand.transform.localPosition = new Vector3(-2.75f, 0f, -8.35f);
            stand.transform.localRotation = Quaternion.Euler(0f, -25f, 0f);

            // Sleek walnut & gunmetal quick-teleport kiosk near Spawn
            CreateBox(stand.transform, "Plinth", new Vector3(0f, 0.04f, 0f), new Vector3(1.14f, 0.08f, 0.46f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(stand.transform, "PlinthLed", new Vector3(0f, 0.02f, -0.235f), new Vector3(1.04f, 0.02f, 0.015f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(stand.transform, "Pedestal", new Vector3(0f, 0.50f, 0.02f), new Vector3(0.90f, 0.84f, 0.30f), mat.Gunmetal, Vector3.zero, true, true);
            CreateBox(stand.transform, "WalnutTrimL", new Vector3(-0.49f, 0.50f, 0.02f), new Vector3(0.08f, 0.88f, 0.38f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(stand.transform, "WalnutTrimR", new Vector3(0.49f, 0.50f, 0.02f), new Vector3(0.08f, 0.88f, 0.38f), mat.WalnutTrim, Vector3.zero, true, true);
            CreateBox(stand.transform, "TopShelf", new Vector3(0f, 0.94f, 0f), new Vector3(1.12f, 0.05f, 0.44f), mat.ObsidianStage, Vector3.zero, true, true);

            CreateCompactBanner(
                stand.transform,
                "TeleporterPlaque",
                new Vector3(0f, 0.50f, -0.145f),
                Vector3.zero,
                new Vector2(0.82f, 0.24f),
                new Color(0.22f, 0.78f, 0.98f, 1f),
                "4-ROOM TELEPORTER",
                "Instant Jump + Zone Audio",
                mat);

            GameObject holder = new GameObject("TeleporterPanelHolder");
            holder.transform.SetParent(stand.transform, false);
            holder.transform.localPosition = new Vector3(0f, 1.28f, 0.03f);
            holder.transform.localRotation = Quaternion.Euler(20f, 0f, 0f);

            const float ppm = 600f;
            const float panelW = 1.04f;
            const float panelH = 0.58f;
            float pxW = panelW * ppm;
            float pxH = panelH * ppm;

            CreateBox(holder.transform, "PanelBezel", new Vector3(0f, 0f, 0.024f), new Vector3(panelW + 0.06f, panelH + 0.06f, 0.036f), mat.BezelDark, Vector3.zero, false, true);
            CreateBox(holder.transform, "PanelTopLed", new Vector3(0f, panelH * 0.5f + 0.034f, 0.004f), new Vector3(panelW * 0.88f, 0.016f, 0.016f), mat.LedCyan, Vector3.zero, false, false);

            GameObject canvasObj = new GameObject("TeleporterCanvas");
            canvasObj.transform.SetParent(holder.transform, false);
            canvasObj.transform.localPosition = Vector3.zero;
            canvasObj.transform.localRotation = Quaternion.identity;
            canvasObj.transform.localScale = new Vector3(1f / ppm, 1f / ppm, 1f / ppm);

            Canvas canvas = canvasObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(pxW, pxH);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.045f, 0.068f, 0.120f, 0.98f);

            Color cyan = new Color(0.22f, 0.78f, 0.98f, 1f);
            CreateUiRectImage(canvasObj.transform, "TopStrip", new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(0f, -10f), Vector2.zero, cyan);

            CreateBoardText(
                canvasObj.transform,
                "Header",
                "JUMP TO ZONE  |  4-ROOM QUICK-TELEPORT",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(16f, -52f),
                new Vector2(-16f, -12f),
                22f,
                cyan,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                14f,
                24f);

            GameObject statusStrip = new GameObject("ZoneStatusStrip");
            statusStrip.transform.SetParent(canvasObj.transform, false);
            RectTransform statusRt = statusStrip.AddComponent<RectTransform>();
            statusRt.anchorMin = new Vector2(0f, 1f);
            statusRt.anchorMax = new Vector2(1f, 1f);
            statusRt.offsetMin = new Vector2(18f, -100f);
            statusRt.offsetMax = new Vector2(-18f, -56f);
            Image statusBg = statusStrip.AddComponent<Image>();
            statusBg.color = new Color(0.08f, 0.13f, 0.22f, 1f);

            Text activeZoneText = CreateLegacyUiText(
                statusStrip.transform,
                "ActiveZoneLabel",
                "Audio Focus: Cozy Cabin",
                Vector2.zero,
                Vector2.one,
                new Color(0.46f, 0.94f, 0.76f, 1f),
                18);

            VRC.Udon.UdonBehaviour directorUdon = director != null
                ? UdonSharpEditorUtility.GetBackingUdonBehaviour(director)
                : null;

            string[] labels = new string[] { "Cozy Cabin", "Private Cinema", "EDM Superclub", "Creator Expo" };
            string[] events = new string[] { "TeleportToCabin", "TeleportToCinema", "TeleportToDisco", "TeleportToExpo" };
            Color[] colors = new Color[]
            {
                new Color(0.46f, 0.28f, 0.12f, 1f),
                new Color(0.48f, 0.14f, 0.20f, 1f),
                new Color(0.10f, 0.36f, 0.58f, 1f),
                new Color(0.10f, 0.46f, 0.34f, 1f)
            };

            float padX = 20f;
            float gapX = 14f;
            float gapY = 12f;
            float btnW = (pxW - padX * 2f - gapX) * 0.5f;
            float btnH = 82f;
            float row0Y = pxH * 0.5f - 114f - btnH * 0.5f;

            for (int i = 0; i < labels.Length; i++)
            {
                int row = i / 2;
                int col = i % 2;
                float x = -pxW * 0.5f + padX + col * (btnW + gapX) + btnW * 0.5f;
                float y = row0Y - row * (btnH + gapY);
                CreateDmxConsoleButton(
                    canvasObj.transform,
                    "TeleportBtn_" + i,
                    labels[i],
                    new Vector2(x, y),
                    new Vector2(btnW, btnH),
                    colors[i],
                    directorUdon,
                    events[i]);
            }

            CreateBoardText(
                canvasObj.transform,
                "Footer",
                "Local Spatial Audio Isolation Auto-Switches Per Room",
                new Vector2(0f, 0f),
                new Vector2(1f, 0f),
                new Vector2(14f, 8f),
                new Vector2(-14f, 38f),
                15f,
                new Color(0.72f, 0.82f, 0.94f, 1f),
                FontStyles.Normal,
                TextAlignmentOptions.Center,
                true,
                11f,
                16f);

            return activeZoneText;
        }

        private static Text BuildMirrorPair(
            Transform envParent,
            string name,
            Vector3 localPos,
            Vector3 localEuler,
            Vector2 mirrorSize,
            bool warmWoodFrame,
            VRVideoTestWorldDirector director,
            string cycleMethodName,
            MaterialPalette mat,
            out GameObject mirrorLowObj,
            out GameObject mirrorHighObj)
        {
            GameObject root = new GameObject(name);
            root.transform.SetParent(envParent, false);
            root.transform.localPosition = localPos;
            root.transform.localRotation = Quaternion.Euler(localEuler);

            Material outerMat = warmWoodFrame ? mat.WalnutTrim : mat.Gunmetal;
            Material accentLed = warmWoodFrame ? mat.LedWarmGold : mat.LedCyan;
            Color accentColor = warmWoodFrame ? new Color(0.98f, 0.72f, 0.24f, 1f) : new Color(0.18f, 0.86f, 1.00f, 1f);

            float centerY = mirrorSize.y * 0.5f + 0.52f;
            Material darkGlassMat = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_Obsidian"))
                ? mat.TestWorldProps["TW_Mat_Obsidian"]
                : mat.BezelDark;

            // Sleek architectural frame + smoked glass backing (visible cleanly when Mirror = Off)
            CreateBox(root.transform, "MirrorBacking", new Vector3(0f, centerY, 0.045f), new Vector3(mirrorSize.x + 0.16f, mirrorSize.y + 0.16f, 0.05f), mat.BezelDark, Vector3.zero, true, true);
            CreateBox(root.transform, "SmokedGlassPane", new Vector3(0f, centerY, 0.012f), new Vector3(mirrorSize.x, mirrorSize.y, 0.015f), darkGlassMat, Vector3.zero, false, false);
            CreateBox(root.transform, "FrameTop", new Vector3(0f, centerY + mirrorSize.y * 0.5f + 0.07f, 0.01f), new Vector3(mirrorSize.x + 0.26f, 0.14f, 0.12f), outerMat, Vector3.zero, false, false);
            CreateBox(root.transform, "FrameBottom", new Vector3(0f, centerY - mirrorSize.y * 0.5f - 0.07f, 0.01f), new Vector3(mirrorSize.x + 0.26f, 0.14f, 0.12f), outerMat, Vector3.zero, false, false);
            CreateBox(root.transform, "FrameLeft", new Vector3(-mirrorSize.x * 0.5f - 0.07f, centerY, 0.01f), new Vector3(0.14f, mirrorSize.y + 0.14f, 0.12f), outerMat, Vector3.zero, false, false);
            CreateBox(root.transform, "FrameRight", new Vector3(mirrorSize.x * 0.5f + 0.07f, centerY, 0.01f), new Vector3(0.14f, mirrorSize.y + 0.14f, 0.12f), outerMat, Vector3.zero, false, false);
            CreateBox(root.transform, "FrameLedTop", new Vector3(0f, centerY + mirrorSize.y * 0.5f + 0.005f, -0.052f), new Vector3(mirrorSize.x * 0.92f, 0.022f, 0.016f), accentLed, Vector3.zero, false, false);
            if (!warmWoodFrame)
            {
                CreateBox(root.transform, "FrameLedBottom", new Vector3(0f, centerY - mirrorSize.y * 0.5f - 0.005f, -0.052f), new Vector3(mirrorSize.x * 0.92f, 0.022f, 0.016f), accentLed, Vector3.zero, false, false);
                CreateBox(root.transform, "FrameLedLeft", new Vector3(-mirrorSize.x * 0.5f - 0.005f, centerY, -0.052f), new Vector3(0.022f, mirrorSize.y * 0.92f, 0.016f), accentLed, Vector3.zero, false, false);
                CreateBox(root.transform, "FrameLedRight", new Vector3(mirrorSize.x * 0.5f + 0.005f, centerY, -0.052f), new Vector3(0.022f, mirrorSize.y * 0.92f, 0.016f), accentLed, Vector3.zero, false, false);
            }
            CreateBox(root.transform, "MirrorPlinth", new Vector3(0f, 0.22f, 0.03f), new Vector3(mirrorSize.x + 0.22f, 0.44f, 0.18f), outerMat, Vector3.zero, true, true);
            CreateCompactBanner(
                root.transform,
                name + "_TopSign",
                new Vector3(0f, centerY + mirrorSize.y * 0.5f + 0.25f, -0.02f),
                Vector3.zero,
                new Vector2(1.65f, 0.24f),
                accentColor,
                warmWoodFrame ? "CABIN AVATAR MIRROR" : "CLUB AVATAR MIRROR",
                "Toggle: Off / Low (Players) / High (Full)",
                mat);

            // Instantiate 2 VRCMirror.prefab quads (Low = 512 Players only, High = 1024 Full), starting OFF for Quest/FPS safety
            mirrorLowObj = InstantiateConfiguredMirrorQuad(
                root.transform,
                name + "_Low",
                new Vector3(0f, centerY, -0.012f),
                mirrorSize,
                512,
                (1 << 9) | (1 << 10) | (1 << 18));
            mirrorLowObj.SetActive(false);

            mirrorHighObj = InstantiateConfiguredMirrorQuad(
                root.transform,
                name + "_High",
                new Vector3(0f, centerY, -0.014f),
                mirrorSize,
                1024,
                -1);
            mirrorHighObj.SetActive(false);

            // Side interactive Mirror Control Pedestal (Off / Low Players / High Full)
            float sideX = mirrorSize.x * 0.5f + 0.44f;
            CreateBox(root.transform, "MirrorStandPost", new Vector3(sideX, 0.56f, -0.08f), new Vector3(0.10f, 1.12f, 0.10f), mat.Gunmetal, Vector3.zero, true, false);
            CreateBox(root.transform, "MirrorStandBase", new Vector3(sideX, 0.03f, -0.08f), new Vector3(0.32f, 0.06f, 0.32f), outerMat, Vector3.zero, true, false);

            GameObject ctrlHolder = new GameObject("MirrorControlHolder");
            ctrlHolder.transform.SetParent(root.transform, false);
            ctrlHolder.transform.localPosition = new Vector3(sideX, 1.16f, -0.10f);
            ctrlHolder.transform.localRotation = Quaternion.Euler(18f, 0f, 0f);

            const float ppm = 600f;
            const float cw = 0.52f;
            const float ch = 0.34f;
            float pxW = cw * ppm;
            float pxH = ch * ppm;
            CreateBox(ctrlHolder.transform, "CtrlBezel", new Vector3(0f, 0f, 0.02f), new Vector3(cw + 0.04f, ch + 0.04f, 0.03f), mat.BezelDark, Vector3.zero, false, false);

            GameObject canvasObj = new GameObject(name + "_ControlCanvas");
            canvasObj.transform.SetParent(ctrlHolder.transform, false);
            canvasObj.transform.localScale = new Vector3(1f / ppm, 1f / ppm, 1f / ppm);

            Canvas c = canvasObj.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            RectTransform rt = canvasObj.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(pxW, pxH);
            canvasObj.AddComponent<GraphicRaycaster>();
            canvasObj.AddComponent<VRCUiShape>();

            Image bg = canvasObj.AddComponent<Image>();
            bg.color = new Color(0.05f, 0.075f, 0.13f, 0.98f);
            CreateUiRectImage(canvasObj.transform, "TopStrip", new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(0f, -8f), Vector2.zero, accentColor);

            CreateBoardText(
                canvasObj.transform,
                "Header",
                "AVATAR MIRROR",
                new Vector2(0f, 1f),
                new Vector2(1f, 1f),
                new Vector2(10f, -44f),
                new Vector2(-10f, -10f),
                20f,
                accentColor,
                FontStyles.Bold,
                TextAlignmentOptions.Center,
                true,
                14f,
                22f);

            GameObject labelBox = new GameObject("StateBox");
            labelBox.transform.SetParent(canvasObj.transform, false);
            RectTransform lrt = labelBox.AddComponent<RectTransform>();
            lrt.anchorMin = new Vector2(0.06f, 0.44f);
            lrt.anchorMax = new Vector2(0.94f, 0.72f);
            lrt.offsetMin = Vector2.zero;
            lrt.offsetMax = Vector2.zero;
            Image lBg = labelBox.AddComponent<Image>();
            lBg.color = new Color(0.09f, 0.13f, 0.22f, 1f);

            Text stateLabel = CreateLegacyUiText(
                labelBox.transform,
                "MirrorStateLabel",
                "Mirror: Off",
                Vector2.zero,
                Vector2.one,
                Color.white,
                18);

            VRC.Udon.UdonBehaviour directorUdon = director != null
                ? UdonSharpEditorUtility.GetBackingUdonBehaviour(director)
                : null;
            CreateDmxConsoleButton(
                canvasObj.transform,
                "CycleMirrorBtn",
                "Cycle: Off / Low / High",
                new Vector2(0f, -pxH * 0.28f),
                new Vector2(pxW - 32f, 64f),
                new Color(0.12f, 0.42f, 0.56f, 1f),
                directorUdon,
                cycleMethodName);

            return stateLabel;
        }

        private static GameObject InstantiateConfiguredMirrorQuad(
            Transform parent,
            string quadName,
            Vector3 localPos,
            Vector2 mirrorSize,
            int targetResolution,
            int reflectLayerMask)
        {
            GameObject mirrorPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VrcMirrorPrefabPath);
            GameObject obj;
            if (mirrorPrefab != null)
            {
                obj = (GameObject)PrefabUtility.InstantiatePrefab(mirrorPrefab);
                obj.transform.SetParent(parent, false);
            }
            else
            {
                obj = GameObject.CreatePrimitive(PrimitiveType.Quad);
                obj.transform.SetParent(parent, false);
            }

            obj.name = quadName;
            obj.transform.localPosition = localPos;
            obj.transform.localRotation = Quaternion.identity;
            obj.transform.localScale = new Vector3(mirrorSize.x, mirrorSize.y, 1f);
            obj.isStatic = false;
            GameObjectUtility.SetStaticEditorFlags(obj, (StaticEditorFlags)0);

            Component mirrorComp = obj.GetComponent("VRCMirrorReflection");
            if (mirrorComp != null)
            {
                SerializedObject so = new SerializedObject(mirrorComp);
                SerializedProperty layersProp = so.FindProperty("m_ReflectLayers");
                if (layersProp != null)
                {
                    layersProp.intValue = reflectLayerMask;
                }
                SerializedProperty resProp = so.FindProperty("mirrorResolution");
                if (resProp != null)
                {
                    resProp.intValue = targetResolution;
                }
                so.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(mirrorComp);
            }
            return obj;
        }

        private static void AddSeatStationToObject(
            GameObject targetObj,
            Vector3 enterLocalPos,
            Vector3 enterLocalEuler,
            Vector3 exitLocalPos,
            string interactPrompt,
            bool ensureCollider)
        {
            if (targetObj == null) return;

            if (ensureCollider && targetObj.GetComponent<Collider>() == null)
            {
                BoxCollider col = targetObj.AddComponent<BoxCollider>();
                col.size = new Vector3(0.75f, 0.85f, 0.75f);
                col.center = new Vector3(0f, 0.42f, 0f);
            }

            GameObject enterObj = new GameObject("SeatEnter");
            enterObj.transform.SetParent(targetObj.transform, false);
            enterObj.transform.localPosition = enterLocalPos;
            enterObj.transform.localRotation = Quaternion.Euler(enterLocalEuler);

            GameObject exitObj = new GameObject("SeatExit");
            exitObj.transform.SetParent(targetObj.transform, false);
            exitObj.transform.localPosition = exitLocalPos;
            exitObj.transform.localRotation = enterObj.transform.localRotation;

            VRC.SDK3.Components.VRCStation station = targetObj.GetComponent<VRC.SDK3.Components.VRCStation>();
            if (station == null)
            {
                station = targetObj.AddComponent<VRC.SDK3.Components.VRCStation>();
            }
            station.stationEnterPlayerLocation = enterObj.transform;
            station.stationExitPlayerLocation = exitObj.transform;
            station.seated = true;
            station.canUseStationFromStation = true;
            station.disableStationExit = false;

            VRVideoSeatStation seatBehaviour = targetObj.GetComponent<VRVideoSeatStation>();
            if (seatBehaviour == null)
            {
                seatBehaviour = targetObj.AddUdonSharpComponent<VRVideoSeatStation>();
            }
            seatBehaviour.targetStation = station;
            seatBehaviour.seatInteractionText = interactPrompt;
            UdonSharpEditorUtility.CopyProxyToUdon(seatBehaviour);
            EditorUtility.SetDirty(seatBehaviour);
        }

        private static void BuildCinemaRowMarker(
            Transform parent,
            string name,
            Vector3 pos,
            string rowText,
            Color accentColor,
            MaterialPalette mat)
        {
            GameObject marker = new GameObject(name);
            marker.transform.SetParent(parent, false);
            marker.transform.localPosition = pos;

            CreateBox(marker.transform, "Post", new Vector3(0f, 0.47f, 0f), new Vector3(0.08f, 0.94f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(marker.transform, "GlowTrim", new Vector3(0f, 0.95f, -0.04f), new Vector3(0.36f, 0.035f, 0.04f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateCompactBanner(
                marker.transform,
                name + "_Plaque",
                new Vector3(0f, 1.04f, -0.04f),
                Vector3.zero,
                new Vector2(0.42f, 0.18f),
                accentColor,
                rowText,
                null,
                mat);
        }

        private static void BuildConcessionCounterProps(Transform concParent, MaterialPalette mat)
        {
            GameObject props = new GameObject("ConcessionProps");
            props.transform.SetParent(concParent, false);
            props.transform.localPosition = new Vector3(0.54f, 0.92f, 0.06f);

            Material redMat = (mat.TestWorldProps != null && mat.TestWorldProps.ContainsKey("TW_Mat_CinemaVelvet"))
                ? mat.TestWorldProps["TW_Mat_CinemaVelvet"]
                : mat.PillowAmber;
            Material butterMat = mat.LedWarmGold;
            Material cupMat = mat.BezelDark;
            Material lidMat = mat.BrassAccent;

            // 2 Popcorn Tubs (striped box + butter-gold popcorn mound)
            float[] tubXs = new float[] { -0.28f, 0.02f };
            for (int i = 0; i < tubXs.Length; i++)
            {
                GameObject tub = new GameObject("PopcornTub_" + (i + 1));
                tub.transform.SetParent(props.transform, false);
                tub.transform.localPosition = new Vector3(tubXs[i], 0f, i == 0 ? 0.04f : -0.05f);
                CreateBox(tub.transform, "TubBody", new Vector3(0f, 0.105f, 0f), new Vector3(0.16f, 0.21f, 0.16f), redMat, Vector3.zero, false, true);
                CreateBox(tub.transform, "TubStripe", new Vector3(0f, 0.105f, 0f), new Vector3(0.166f, 0.06f, 0.166f), mat.LedSoftWhite, Vector3.zero, false, false);
                CreateBox(tub.transform, "PopcornCore", new Vector3(0f, 0.22f, 0f), new Vector3(0.14f, 0.06f, 0.14f), butterMat, Vector3.zero, false, false);
                CreateBox(tub.transform, "PopcornTop", new Vector3(0.02f, 0.255f, -0.01f), new Vector3(0.09f, 0.045f, 0.09f), butterMat, new Vector3(12f, 25f, 8f), false, false);
            }

            // 2 Cinema Beverage Cups with Brass Lids & Straws
            float[] cupXs = new float[] { 0.30f, 0.48f };
            for (int i = 0; i < cupXs.Length; i++)
            {
                GameObject cup = new GameObject("BeverageCup_" + (i + 1));
                cup.transform.SetParent(props.transform, false);
                cup.transform.localPosition = new Vector3(cupXs[i], 0f, i == 0 ? 0.02f : -0.08f);
                CreateBox(cup.transform, "CupBody", new Vector3(0f, 0.095f, 0f), new Vector3(0.095f, 0.19f, 0.095f), cupMat, Vector3.zero, false, true);
                CreateBox(cup.transform, "CupBand", new Vector3(0f, 0.105f, 0f), new Vector3(0.099f, 0.03f, 0.099f), i == 0 ? mat.LedCyan : mat.LedMagenta, Vector3.zero, false, false);
                CreateBox(cup.transform, "CupLid", new Vector3(0f, 0.198f, 0f), new Vector3(0.106f, 0.02f, 0.106f), lidMat, Vector3.zero, false, false);
                CreateBox(cup.transform, "Straw", new Vector3(0.015f, 0.25f, 0f), new Vector3(0.012f, 0.11f, 0.012f), mat.LedSoftWhite, new Vector3(0f, 0f, -12f), false, false);
            }
        }

        private static Transform CreateTeleportTarget(Transform parent, string name, Vector3 pos, Vector3 euler)
        {
            GameObject target = new GameObject(name);
            target.transform.SetParent(parent, false);
            target.transform.localPosition = pos;
            target.transform.localRotation = Quaternion.Euler(euler);
            return target.transform;
        }

        private static void ConfigureZoneLightBakeModes(Transform lightingRoot, Light hearthFireLight, Light cinemaHouseLight)
        {
            Light[] lights = lightingRoot.GetComponentsInChildren<Light>(true);
            for (int i = 0; i < lights.Length; i++)
            {
                Light l = lights[i];
                if (l == null) continue;
                if (l == hearthFireLight || l == cinemaHouseLight)
                {
                    l.lightmapBakeType = LightmapBakeType.Realtime;
                }
                else if (l.type == LightType.Directional)
                {
                    l.lightmapBakeType = LightmapBakeType.Baked;
                }
                else
                {
                    l.lightmapBakeType = LightmapBakeType.Mixed;
                }
            }
        }

        private static void CreateBakedFillLight(Transform parent, string name, Vector3 pos, Color color, float intensity, float range)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            obj.transform.localPosition = pos;
            Light l = obj.AddComponent<Light>();
            l.type = LightType.Point;
            l.lightmapBakeType = LightmapBakeType.Baked;
            l.color = color;
            l.intensity = intensity;
            l.range = range;
            l.shadows = LightShadows.None;
        }

        private static void CreateZoneReflectionProbe(Transform parent, string name, Vector3 pos, Vector3 size, float intensity = 0.90f)
        {
            GameObject obj = new GameObject(name);
            obj.transform.SetParent(parent, false);
            obj.transform.localPosition = pos;
            ReflectionProbe probe = obj.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Baked;
            probe.boxProjection = true;
            probe.size = size;
            probe.resolution = 128;
            probe.importance = 2;
            probe.intensity = intensity;
            probe.backgroundColor = new Color(0.05f, 0.06f, 0.09f, 1f);
            probe.clearFlags = ReflectionProbeClearFlags.SolidColor;
            probe.cullingMask = -1;
        }

        private static string ResolveTargetScenePath()
        {
            if (!Application.isBatchMode)
            {
                Scene active = SceneManager.GetActiveScene();
                if (active.IsValid() && !string.IsNullOrEmpty(active.path))
                {
                    string normalized = active.path.Replace('\\', '/');
                    if (normalized.EndsWith("/VRVideoTestWorld.unity", StringComparison.OrdinalIgnoreCase))
                    {
                        return normalized;
                    }
                }
            }
            return ScenePath;
        }

        private static string ExtractPipelineWorldIdFromComponent(Component comp)
        {
            if (comp == null)
            {
                return null;
            }
            SerializedObject so = new SerializedObject(comp);
            SerializedProperty it = so.GetIterator();
            bool enterChildren = true;
            while (it.Next(enterChildren))
            {
                enterChildren = false;
                if (it.propertyType == SerializedPropertyType.String &&
                    it.name.EndsWith("Id", StringComparison.Ordinal) &&
                    !string.IsNullOrWhiteSpace(it.stringValue))
                {
                    return it.stringValue.Trim();
                }
            }
            return null;
        }

        private static string ExtractPipelineWorldIdFromSceneFile(string sceneAssetPath)
        {
            if (string.IsNullOrEmpty(sceneAssetPath) || !File.Exists(sceneAssetPath))
            {
                return null;
            }
            string yaml = File.ReadAllText(sceneAssetPath);
            System.Text.RegularExpressions.MatchCollection matches = System.Text.RegularExpressions.Regex.Matches(
                yaml,
                @"(?:propertyPath:\s*[A-Za-z]+Id\s*\r?\n\s*value:|[A-Za-z]+Id:)\s*([A-Za-z0-9_-]{8,})");
            for (int i = 0; i < matches.Count; i++)
            {
                string candidate = matches[i].Groups[1].Value.Trim();
                if (candidate.StartsWith("w" + "rld_", StringComparison.OrdinalIgnoreCase))
                {
                    return candidate;
                }
            }
            return null;
        }

        private static string CapturePipelineWorldId(string targetScenePath)
        {
            if (!Application.isBatchMode)
            {
                Scene active = SceneManager.GetActiveScene();
                if (active.IsValid())
                {
                    GameObject[] roots = active.GetRootGameObjects();
                    for (int r = 0; r < roots.Length; r++)
                    {
                        Component[] comps = roots[r].GetComponentsInChildren<Component>(true);
                        for (int c = 0; c < comps.Length; c++)
                        {
                            Component comp = comps[c];
                            if (comp != null && comp.GetType().Name == "PipelineManager")
                            {
                                string liveId = ExtractPipelineWorldIdFromComponent(comp);
                                if (!string.IsNullOrEmpty(liveId))
                                {
                                    return liveId;
                                }
                            }
                        }
                    }
                }
            }

            string[] candidates = new string[]
            {
                targetScenePath,
                ScenePath,
                "Assets/VRVideoTestWorld.unity"
            };
            for (int i = 0; i < candidates.Length; i++)
            {
                string found = ExtractPipelineWorldIdFromSceneFile(candidates[i]);
                if (!string.IsNullOrEmpty(found))
                {
                    return found;
                }
            }
            return null;
        }

        private static void SyncSiblingShowcaseScene(string targetScenePath)
        {
            if (string.IsNullOrEmpty(targetScenePath) || !File.Exists(targetScenePath))
            {
                return;
            }
            string normalized = targetScenePath.Replace('\\', '/');
            string siblingScenePath = null;
            if (string.Equals(normalized, ScenePath, StringComparison.OrdinalIgnoreCase))
            {
                siblingScenePath = "Assets/VRVideoTestWorld.unity";
            }
            else if (string.Equals(normalized, "Assets/VRVideoTestWorld.unity", StringComparison.OrdinalIgnoreCase))
            {
                siblingScenePath = ScenePath;
            }
            if (string.IsNullOrEmpty(siblingScenePath) || !File.Exists(siblingScenePath))
            {
                return;
            }
            File.Copy(targetScenePath, siblingScenePath, true);
            Debug.Log("[VRVideoTestWorld] Synced updated v3.0.6 showcase scene to sibling path: " + siblingScenePath);
        }

        private static void RestorePipelineWorldId(GameObject vrcWorldObj, string pipelineWorldId)
        {
            if (vrcWorldObj == null || string.IsNullOrEmpty(pipelineWorldId))
            {
                return;
            }
            Component[] comps = vrcWorldObj.GetComponentsInChildren<Component>(true);
            for (int c = 0; c < comps.Length; c++)
            {
                Component comp = comps[c];
                if (comp == null || comp.GetType().Name != "PipelineManager")
                {
                    continue;
                }
                SerializedObject so = new SerializedObject(comp);
                SerializedProperty it = so.GetIterator();
                bool enterChildren = true;
                while (it.Next(enterChildren))
                {
                    enterChildren = false;
                    if (it.propertyType == SerializedPropertyType.String &&
                        it.name.EndsWith("Id", StringComparison.Ordinal))
                    {
                        it.stringValue = pipelineWorldId;
                        so.ApplyModifiedPropertiesWithoutUndo();
                        PrefabUtility.RecordPrefabInstancePropertyModifications(comp);
                        EditorUtility.SetDirty(comp);
                        Debug.Log("[VRVideoTestWorld] Preserved existing PipelineManager world binding on VRCWorld.");
                        return;
                    }
                }
            }
        }

        private static void ClearStaleLightingOutputs(string scenePath)
        {
            Lightmapping.ClearLightingDataAsset();
            Lightmapping.Clear();

            string sceneLightingDir = Path.ChangeExtension(scenePath, null);
            if (string.IsNullOrEmpty(sceneLightingDir) || !Directory.Exists(sceneLightingDir))
            {
                return;
            }

            string[] files = Directory.GetFiles(sceneLightingDir);
            for (int i = 0; i < files.Length; i++)
            {
                string fileName = Path.GetFileName(files[i]);
                if (fileName.EndsWith(".meta", StringComparison.OrdinalIgnoreCase))
                {
                    continue;
                }
                if (string.Equals(fileName, "LightingData.asset", StringComparison.OrdinalIgnoreCase) ||
                    fileName.StartsWith("Lightmap-", StringComparison.OrdinalIgnoreCase) ||
                    fileName.StartsWith("ReflectionProbe-", StringComparison.OrdinalIgnoreCase))
                {
                    string assetPath = files[i].Replace('\\', '/');
                    AssetDatabase.DeleteAsset(assetPath);
                }
            }
        }

        private static void ConfigureAndBakeSceneLighting(string scenePath)
        {
            ClearStaleLightingOutputs(scenePath);
            Lightmapping.giWorkflowMode = Lightmapping.GIWorkflowMode.OnDemand;
            LightmapEditorSettings.lightmapper = LightmapEditorSettings.Lightmapper.ProgressiveCPU;
            LightmapEditorSettings.lightmapsMode = LightmapsMode.NonDirectional;
            LightmapEditorSettings.mixedBakeMode = MixedLightingMode.Subtractive;
            LightmapEditorSettings.bakeResolution = 10f;
            LightmapEditorSettings.directSampleCount = 8;
            LightmapEditorSettings.indirectSampleCount = 32;
            LightmapEditorSettings.bounces = 2;
            LightmapEditorSettings.enableAmbientOcclusion = true;
            LightmapEditorSettings.aoMaxDistance = 1.2f;
            LightmapEditorSettings.maxAtlasSize = 1024;

            System.Diagnostics.Stopwatch sw = System.Diagnostics.Stopwatch.StartNew();
            bool ok = Lightmapping.Bake();
            sw.Stop();
            Debug.Log("[VRVideoTestWorld] Lightmapping.Bake() finished=" + ok +
                " in " + sw.Elapsed.TotalSeconds.ToString("F1") + "s" +
                ", lightmaps=" + LightmapSettings.lightmaps.Length +
                ", reflectionProbes=" + UnityEngine.Object.FindObjectsOfType<ReflectionProbe>().Length);
        }

        private static void EnsureFolders()
        {
            if (!AssetDatabase.IsValidFolder(SceneDir))
            {
                AssetDatabase.CreateFolder("Assets", "Scenes");
            }
            if (!AssetDatabase.IsValidFolder(RootAssetDir))
            {
                AssetDatabase.CreateFolder("Assets", "VRVideoTestWorld");
            }
            if (!AssetDatabase.IsValidFolder(TexturesDir))
            {
                AssetDatabase.CreateFolder(RootAssetDir, "Textures");
            }
            if (!AssetDatabase.IsValidFolder(MaterialsDir))
            {
                AssetDatabase.CreateFolder(RootAssetDir, "Materials");
            }
        }
    }

    /// <summary>
    /// Deterministic Quest-safe FBX importer settings scoped strictly to the 6 sculpted
    /// 3-Zone Showcase World props in Assets/VRVideoTestWorld/Models/*.fbx.
    /// </summary>
    public class VRVideoTestWorldModelPostprocessor : AssetPostprocessor
    {
        private const string TestWorldModelsPrefix = "Assets/VRVideoTestWorld/Models/";

        private void OnPreprocessModel()
        {
            if (string.IsNullOrEmpty(assetPath))
            {
                return;
            }

            string normalized = assetPath.Replace('\\', '/');
            if (!normalized.StartsWith(TestWorldModelsPrefix, StringComparison.OrdinalIgnoreCase) ||
                !normalized.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
            {
                return;
            }

            ModelImporter importer = assetImporter as ModelImporter;
            if (importer == null)
            {
                return;
            }

            importer.generateSecondaryUV = true;
            importer.isReadable = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.importAnimation = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.meshCompression = ModelImporterMeshCompression.Low;
        }
    }
}
