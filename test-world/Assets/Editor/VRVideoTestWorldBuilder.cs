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
using VRVideo;
using VRVideo.Editor;

namespace VRVideo.TestWorld
{
    /// <summary>
    /// Builds a complete, ready-to-upload English VRChat Architectural Showcase & Documentation World (v2.5.0)
    /// (PC, Quest/Android, iOS) with procedural PBR textures, a luxury modern cinema & exhibition hall,
    /// sculpted 3D Blender .fbx stage/lounge hardware + Live Club & Disco Lightshow Zone + 3D Prefab Hardware Showroom,
    /// and a curated 10-board feature overview demonstrating all VR-Video v2.5.0 capabilities:
    /// Club & Disco Lightshow Prefab Suite (5 new Quest-safe prefabs: VRVideo_MovingHead_Beam, VRVideo_LaserArray_Bar,
    /// VRVideo_LED_StrobeBar, VRVideo_Dancefloor_Visualizer, VRVideo_ClubLightshow_TrussRig; 8 new VRV_Light_*.fbx
    /// models -> 23 Blender PBR models total; 4 Single-Pass Stereo GPU shaders with AudioLink-first + standalone
    /// _UdonVRVBands/_UdonVRVSpectrum fallback; synced DMX presets Auto/Rave/Laser/Chill/Strobe/Off + local per-player
    /// Strobe-Safe comfort & Brightness control via VRVideoClubLightshowDriver),
    /// Fast Multiplayer Sync & Latency Turbo (~90% smaller compact [UdonSynced] payloads, Owner Ready-Anchor,
    /// 2.0s/1.0s sync cadence, 1.2s post-start fast-converge, +0.25s AVPro compensation, 4.0s anti-thrash cooldown,
    /// 5.5s room polling, and instant zero-cooldown ResyncNow / smart ReloadLocal),
    /// 13 Self-Contained 3D Creator Prefabs (4 Complete Rigs: ModernGlass, CinemaConsole, ClubDJDeck, WallMountTV
    /// + 4 Modular Plug-In Add-Ons with 1-Click Auto-Attach: PortableRemote + Magnetic Dock, SecondaryScreen_TV,
    /// SpeakerTower_AudioLink, QRStand_Tabletop + 5 Club & Disco Lightshow Prefabs), 23 Quest-safe .fbx models,
    /// Per-Room Idle Branding (Global / Custom / None) via Web Remote with [UdonSynced] sync & PIN lock,
    /// Public Creator Event-API + live VRVideoCinemaLightingHook (auto-dim theater lights + club accent rings),
    /// Multi-Zone Secondary Bar/DJ Monitor with independent 16:9 aspect override (secondaryScreens[]),
    /// 0.6s Smooth Audio Fade-In/Out & Audio Zones, 3-State Synced Loop (Off/Single/Queue) & Synced A-B Repeat,
    /// Karaoke Pro Stage Callouts, Self-Hosted DJ Live-HLS Push & Pull Channels, Democratic Upvote Queue,
    /// 24/7 Auto-DJ & Event Timetable, Opt-In Server Audio DSP, 5-Language PWA + Mobile Share-Target,
    /// Plex & Subsonic/Navidrome Server Lists, Multi-Tenant World Profiles, YouTube Anti-Bot Diagnostics,
    /// Discord Webhooks, Swappable Idle Event Branding, Multi-Instance Watch-Party Event-Sync,
    /// In-World Now-Playing / Up-Next Screen Toast, 40k+ 24/7 Internet Radio, YouTube Playlist & SoundCloud Set Import,
    /// Host/Guest Mode, Auto-Aspect FitInside + AVPro Stride Fix, dedicated visualizerOnlyRenderers[] towers,
    /// 3-Line Karaoke Stage Mode + LRCLIB Synced Lyrics, True In-World 4-Digit Room PIN Lock,
    /// 512 Collision-Free Auto-Assigned Rooms + 512 Shared Media Pool, Full 2,048-Item In-World Search &
    /// Series -> Season -> Episode Grouping, Jellyfin FLAC-to-MP3 Audio, Cover-Art + 5 GPU Visualizer themes,
    /// Real-Time GPU Ambilight, 3D SBS/OU Cinema & Comfort, and Fair-Queue / Vote-to-Skip / Approval.
    /// </summary>
    public static class VRVideoTestWorldBuilder
    {
        private const string SceneDir = "Assets/Scenes";
        private const string ScenePath = "Assets/Scenes/VRVideoTestWorld.unity";
        private const string RootAssetDir = "Assets/VRVideoTestWorld";
        private const string TexturesDir = "Assets/VRVideoTestWorld/Textures";
        private const string MaterialsDir = "Assets/VRVideoTestWorld/Materials";
        private const string VrcWorldPrefabPath = "Packages/com.vrchat.worlds/Samples/UdonExampleScene/Prefabs/VRCWorld.prefab";
        private const string AudioLinkPrefabPath = "Packages/com.llealloo.audiolink/Runtime/AudioLink.prefab";

        private struct MaterialPalette
        {
            public Material SlateFloor;
            public Material WallAcousticWide;
            public Material WallAcousticLong;
            public Material CeilingAcoustic;
            public Material WoodSlats;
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
            public Material LedSoftWhite;
            public Material LedViolet;
            public Material LedEmerald;
            public Material StageAmbilight;
            public Material LogoEmblem;
            public Cubemap StudioReflection;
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

        [MenuItem("Tools/VR-Video/Capture v2.5.0 Lightshow Screenshots (1920x1080)")]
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

        public static void BuildAndCaptureV250Batch()
        {
            try
            {
                BuildTestWorldInternal();
                CaptureV250LightshowScreenshotsInternal();
                Debug.Log("[VRVideoTestWorld] v2.5.0 batch build + 1920x1080 lightshow screenshots completed cleanly.");
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(0);
                }
            }
            catch (Exception ex)
            {
                Debug.LogError("[VRVideoTestWorld] v2.5.0 batch build/capture FAILED: " + ex);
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
                    new Vector3(-7.15f, 1.85f, -8.35f), new Vector3(-10.55f, 1.35f, -11.95f), 58f);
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
            // volumetric beams, dual-plane laser fan, 16-cell LED bars & 8x8 dancefloor render at full live club vibrancy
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
            MaterialPropertyBlock previewMpb = new MaterialPropertyBlock();
            Color colA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
            Color colB = new Color(1.0f, 0.12f, 0.68f, 1.0f);

            if (clubDriver != null)
            {
                // Stagger outer Cyan / inner Magenta beam phases (matched to Fresnel lens tint!)
                float[] previewBeamPhases = new float[] { 2.25f, 0.0f, 0.0f, 2.25f };
                if (clubDriver.beamRenderers != null)
                {
                    for (int i = 0; i < clubDriver.beamRenderers.Length; i++)
                    {
                        Renderer r = clubDriver.beamRenderers[i];
                        if (r == null) continue;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetFloat("_VRV_ClubIntensity", 0.95f);
                        previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        previewMpb.SetFloat("_VRV_PhaseOffset", i < previewBeamPhases.Length ? previewBeamPhases[i] : i * 1.1f);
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
                        previewMpb.SetFloat("_VRV_ClubIntensity", 0.85f);
                        previewMpb.SetFloat("_VRV_ClubMode", 0.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        // phase = 1.21 rad zeroes crossSweep = cos(-phase * 1.3) for 100% left-right symmetry
                        previewMpb.SetFloat("_VRV_PhaseOffset", 1.21f);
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
                        previewMpb.SetFloat("_VRV_ClubIntensity", 1.10f);
                        previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        previewMpb.SetFloat("_VRV_PhaseOffset", i * 1.2f);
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
                        previewMpb.SetFloat("_VRV_ClubIntensity", 1.15f);
                        previewMpb.SetFloat("_VRV_ClubMode", 1.0f);
                        previewMpb.SetFloat("_VRV_StrobeSafe", 0.0f);
                        previewMpb.SetFloat("_VRV_PhaseOffset", 0.35f);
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
                        Color tint = (i == 1 || i == 2) ? colB : colA;
                        r.GetPropertyBlock(previewMpb);
                        previewMpb.SetColor("_EmissionColor", new Color(tint.r * 1.6f, tint.g * 1.6f, tint.b * 1.6f, 1.0f));
                        r.SetPropertyBlock(previewMpb);
                    }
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
                cam.farClipPlane = 120f;
                cam.allowHDR = false;
                cam.allowMSAA = true;

                rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                rt.antiAliasing = 4;
                rt.Create();

                tex = new Texture2D(width, height, TextureFormat.RGB24, false);

                CaptureShotMultiDir(cam, rt, tex, outDirs, "01_club_truss_overview.png",
                    new Vector3(-1.05f, 3.55f, -2.75f), new Vector3(0.05f, 2.35f, 5.85f), 64f);
                CaptureShotMultiDir(cam, rt, tex, outDirs, "02_moving_heads_lasers.png",
                    new Vector3(-2.15f, 5.25f, 2.55f), new Vector3(0.0f, 5.15f, 7.20f), 50f);
                CaptureShotMultiDir(cam, rt, tex, outDirs, "03_dancefloor_dmx_console.png",
                    new Vector3(3.85f, 2.18f, -1.95f), new Vector3(0.70f, 0.82f, 2.25f), 58f);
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
            EnsureFolders();
            EnsureTmpEssentialResources();
            EnsureVRVideoProgramAssetsAndCompile();

            // Build all 13 self-contained 3D VPM Creator Prefabs & shared PBR/Lightshow assets with freshly compiled UdonSharp bytecode
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            VRVideoSetupWindow.GenerateCreatorPrefabs();

            // Generate procedural 512x512 PBR textures, studio reflection cubemap & upgrade/save all material assets
            MaterialPalette mat = BuildTexturesAndMaterials();

            // Start fresh scene for VRVideoTestWorld.unity
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // ---- Lighting & Atmospheric Depth (Max 1 Directional + 6 Point Lights) ----
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.24f, 0.29f, 0.40f);
            RenderSettings.ambientEquatorColor = new Color(0.18f, 0.21f, 0.27f);
            RenderSettings.ambientGroundColor = new Color(0.10f, 0.11f, 0.15f);
            if (mat.StudioReflection != null)
            {
                RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
                RenderSettings.customReflectionTexture = mat.StudioReflection;
                RenderSettings.reflectionIntensity = 0.85f;
            }
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogColor = new Color(0.055f, 0.068f, 0.10f);
            RenderSettings.fogDensity = 0.0065f;

            GameObject lightingRoot = new GameObject("Lighting");
            CreateDirectionalLight(lightingRoot.transform, "KeyLight", new Vector3(42f, -28f, 0f), new Color(0.95f, 0.96f, 1.0f), 0.72f);
            CreatePointLight(lightingRoot.transform, "StageAccentLeft", new Vector3(-4.8f, 4.6f, 8.6f), new Color(0.22f, 0.80f, 1.0f), 1.65f, 15f);
            CreatePointLight(lightingRoot.transform, "StageAccentRight", new Vector3(4.8f, 4.6f, 8.6f), new Color(0.74f, 0.36f, 1.0f), 1.55f, 15f);
            CreatePointLight(lightingRoot.transform, "LoungeWarmLight", new Vector3(0f, 5.4f, -3.2f), new Color(1.0f, 0.90f, 0.76f), 1.45f, 17f);
            CreatePointLight(lightingRoot.transform, "GalleryPoolLeft", new Vector3(-8.5f, 4.8f, 0.2f), new Color(1.0f, 0.93f, 0.84f), 1.30f, 16f);
            CreatePointLight(lightingRoot.transform, "GalleryPoolRight", new Vector3(8.5f, 4.8f, 0.2f), new Color(1.0f, 0.93f, 0.84f), 1.30f, 16f);
            CreatePointLight(lightingRoot.transform, "FoyerRearWash", new Vector3(-2.4f, 5.0f, -10.8f), new Color(0.96f, 0.93f, 0.88f), 1.50f, 19f);
            Light loungeWarmLight = lightingRoot.transform.Find("LoungeWarmLight").GetComponent<Light>();
            Light galleryPoolLeft = lightingRoot.transform.Find("GalleryPoolLeft").GetComponent<Light>();
            Light galleryPoolRight = lightingRoot.transform.Find("GalleryPoolRight").GetComponent<Light>();
            Light foyerRearWash = lightingRoot.transform.Find("FoyerRearWash").GetComponent<Light>();

            // ---- Architectural Hall Environment (26m W x 28m D x 7.2m H) ----
            GameObject env = new GameObject("Environment");
            BuildArchitecturalHallShell(env.transform, mat);
            BuildCeilingArchitecture(env.transform, mat);
            BuildWallAlcovesAndPilasters(env.transform, mat);
            List<AudioSource> stageSpeakerSources = new List<AudioSource>();
            BuildGrandCinemaStage(env.transform, mat, stageSpeakerSources);
            BuildExecutiveControlPlaza(env.transform, mat);
            BuildTieredCinemaLounge(env.transform, mat);
            BuildSideMultiScreenLoungeNook(env.transform, mat);

            // ---- Curated English Feature Overview Exhibition & Architectural Brand Medallions ----
            BuildShowcaseExhibitionBoards(env.transform, mat);
            BuildBrandLogoMedallions(env.transform, mat);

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

            VRCSceneDescriptor descriptor = vrcWorldObj.GetComponent<VRCSceneDescriptor>();
            if (descriptor != null)
            {
                descriptor.spawns = new Transform[] { spawnObj.transform };
                descriptor.RespawnHeightY = -20f;
            }

            // ---- AudioLink Instance (Anchored at Left Studio Monitor Speaker Stack) ----
            GameObject audioLinkPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(AudioLinkPrefabPath);
            UdonSharpBehaviour audioLinkBehaviour = null;
            if (audioLinkPrefab != null)
            {
                GameObject alInstance = (GameObject)PrefabUtility.InstantiatePrefab(audioLinkPrefab);
                alInstance.name = "AudioLink";
                alInstance.transform.position = new Vector3(-7.4f, 1.4f, 10.55f);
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

            // Bake default community relay (https://vrvideo.bls-isp.net) + 2,048 Server-List slots + thumbs/subs + 512 Rooms + 512 Shared Slots
            if (remote != null)
            {
                VRVideoSetupWindow.BakeNs8Slots(remote, VRVideoSetupWindow.DefaultCommunityRelayUrl, VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            }

            // Remove default compact AmbilightRim & skin-0 3D props and replace with full-stage cinema proscenium + sculpted Cinema Podium & Speaker Towers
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

            // Reposition Main Cinema Screen (7.2m x 4.05m 16:9) inside the chamfered stage proscenium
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

            // ---- Live Creator Inputs & Outputs Interactive Lab Pods + Stage Hardware Callouts ----
            Renderer labExtraScreenRenderer;
            Renderer labAmbilightPanelRenderer;
            Renderer labAmbilightStripRenderer;
            BuildCreatorInputsAndOutputsLabs(
                rig.transform,
                env.transform,
                mat,
                mainScreenRenderer,
                uiCtrl,
                out labExtraScreenRenderer,
                out labAmbilightPanelRenderer,
                out labAmbilightStripRenderer);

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
                ambilightDriver.defaultPreset = VRVideoAmbilightDriver.PRESET_SUBTLE;
                ambilightDriver.ambilightRenderers = ambList.ToArray();
                EditorUtility.SetDirty(ambilightDriver);
            }

            // Add Secondary Side Multi-Screen in Front-Right Lounge Nook (zero overlap with 3 Right Wall alcoves)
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

            // ---- 3D Prefab Hardware Showroom (WallMountTV + ClubDJDeck + ClubSubStack + ModernGlassPedestal) ----
            Renderer showroomWallTvRenderer = BuildPrefabShowroom(env.transform, rig.transform, mainScreenRenderer, mat);

            if (ambilightDriver != null && barDjAmbilightRenderer != null)
            {
                List<Renderer> updatedAmb = new List<Renderer>();
                if (ambilightDriver.ambilightRenderers != null) updatedAmb.AddRange(ambilightDriver.ambilightRenderers);
                updatedAmb.Add(barDjAmbilightRenderer);
                ambilightDriver.ambilightRenderers = updatedAmb.ToArray();
                EditorUtility.SetDirty(ambilightDriver);
            }

            // ---- Lounge Side Table + Grabbable VRVideo_PortableRemote (+ Magnetic Dock) & Live VRVideo_QRStand_Tabletop ----
            VRVideoQrStand loungeQrStand;
            VRVideoPortableRemote portableRemote = BuildPortableRemoteLoungeStation(env.transform, rig.transform, core, audioBridge, remote, mat, out loungeQrStand);

            // ---- Live VRVideoCinemaLightingHook (Auto-Dim Overhead Lights + Club Audio Accent Rings) ----
            GameObject clubAccentRings = BuildClubAudioAccentRings(env.transform, mat);
            clubAccentRings.SetActive(false);

            GameObject lightingHookObj = new GameObject("CinemaLightingHook");
            lightingHookObj.transform.SetParent(rig.transform, false);
            VRVideoCinemaLightingHook lightingHook = lightingHookObj.AddUdonSharpComponent<VRVideoCinemaLightingHook>();
            lightingHook.core = core;
            lightingHook.houseLights = new Light[] { loungeWarmLight, galleryPoolLeft, galleryPoolRight, foyerRearWash };
            lightingHook.idleIntensity = 1.35f;
            lightingHook.audioClubIntensity = 0.65f;
            lightingHook.cinemaVideoIntensity = 0.22f;
            lightingHook.transitionSpeed = 1.8f;
            lightingHook.enableOnAudioClub = new GameObject[] { clubAccentRings };
            EditorUtility.SetDirty(lightingHook);

            // ---- Live Club & Disco Lightshow Zone (v2.5.0: Overhead 6m Truss Rig + 4m Dancefloor + DMX Console Stand) ----
            VRVideoVisualizerDriver visDriver = rig.GetComponent<VRVideoVisualizerDriver>();
            VRVideoClubLightshowDriver clubLightshowDriver = BuildClubLightshowDiscoZone(env.transform, rig.transform, core, visDriver, mat);

            if (core != null)
            {
                List<UdonSharpBehaviour> creatorListeners = new List<UdonSharpBehaviour> { lightingHook };
                if (clubLightshowDriver != null) creatorListeners.Add(clubLightshowDriver);
                core.creatorEventListeners = creatorListeners.ToArray();
                List<UdonSharpBehaviour> uiList = new List<UdonSharpBehaviour>();
                if (uiCtrl != null) uiList.Add(uiCtrl);
                if (portableRemote != null) uiList.Add(portableRemote);
                if (loungeQrStand != null) uiList.Add(loungeQrStand);
                core.uiListeners = uiList.ToArray();
                EditorUtility.SetDirty(core);
            }

            // Register main + side + Creator Outputs Lab monitor screens on screenRenderers[],
            // wire Bar/DJ Preview Monitor + Showroom WallTV on secondaryScreens[] with independent 16:9 aspect overrides,
            // and keep tall flanking towers strictly on visualizerOnlyRenderers[] so live video NEVER stretches on them!
            List<Renderer> screenList = new List<Renderer>();
            if (mainScreenRenderer != null) screenList.Add(mainScreenRenderer);
            if (sideScreenRenderer != null) screenList.Add(sideScreenRenderer);
            if (labExtraScreenRenderer != null) screenList.Add(labExtraScreenRenderer);
            Renderer[] videoScreens = screenList.ToArray();

            Renderer[] visualizerTowers = new Renderer[]
            {
                leftPillar.GetComponent<Renderer>(),
                rightPillar.GetComponent<Renderer>()
            };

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

            // Link AudioLink & Stage Studio Speaker Tower AudioSources explicitly
            if (audioBridge != null)
            {
                if (audioLinkBehaviour != null)
                {
                    audioBridge.audioLinkBehaviour = audioLinkBehaviour;
                }
                if (stageSpeakerSources.Count > 0)
                {
                    audioBridge.extraSpeakers = stageSpeakerSources.ToArray();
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
            Debug.Log("[VRVideoTestWorld] Saved v2.5.0 Architectural Showcase & Live Disco Zone scene to " + ScenePath +
                " (AudioLink linked: " + (audioLinkBehaviour != null) + ", TMP labels: " + allTmp.Length + ", font repairs: " + fixedFonts + ").");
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

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            Texture2D texSlate = ConfigureAndLoadTexture("Tex_SlateFloor.png", TextureWrapMode.Repeat);
            Texture2D texWoodSlats = ConfigureAndLoadTexture("Tex_WoodSlats.png", TextureWrapMode.Repeat);
            Texture2D texAcoustic = ConfigureAndLoadTexture("Tex_AcousticDark.png", TextureWrapMode.Repeat);
            Texture2D texRug = ConfigureAndLoadTexture("Tex_LoungeRug.png", TextureWrapMode.Clamp);
            Texture2D texUpholstery = ConfigureAndLoadTexture("Tex_Upholstery.png", TextureWrapMode.Repeat);

            MaterialPalette p = new MaterialPalette();

            // Standard materials (moderate metallic 0.05..0.28 so unbaked reflections never render black on PC/Quest/iOS)
            p.SlateFloor = CreateTexturedMaterial("FloorMat.mat", Color.white, 0.12f, 0.42f, texSlate, new Vector2(8f, 9f));
            p.WallAcousticWide = CreateTexturedMaterial("WallMat.mat", Color.white, 0.06f, 0.24f, texAcoustic, new Vector2(6.5f, 2.2f));
            p.WallAcousticLong = CreateTexturedMaterial("WallAcousticLongMat.mat", Color.white, 0.06f, 0.24f, texAcoustic, new Vector2(7.5f, 2.2f));
            p.CeilingAcoustic = CreateTexturedMaterial("CeilingAcousticMat.mat", new Color(0.88f, 0.90f, 0.95f), 0.05f, 0.20f, texAcoustic, new Vector2(7f, 7.5f));
            p.WoodSlats = CreateTexturedMaterial("WoodSlatsMat.mat", Color.white, 0.08f, 0.36f, texWoodSlats, new Vector2(3.0f, 1.5f));
            p.WalnutTrim = CreateMaterial("WalnutTrimMat.mat", new Color(0.38f, 0.24f, 0.14f), 0.10f, 0.44f);
            p.Gunmetal = CreateMaterial("GunmetalMat.mat", new Color(0.14f, 0.165f, 0.215f), 0.26f, 0.56f);
            p.ObsidianStage = CreateTexturedMaterial("StageMat.mat", new Color(0.68f, 0.72f, 0.80f), 0.22f, 0.52f, texSlate, new Vector2(4f, 2f));
            p.BezelDark = CreateMaterial("ScreenFrameMat.mat", new Color(0.085f, 0.10f, 0.14f), 0.24f, 0.54f);
            p.BrassAccent = CreateMaterial("BrassAccentMat.mat", new Color(0.70f, 0.56f, 0.32f), 0.28f, 0.62f);
            p.LoungeRug = CreateTexturedMaterial("LoungeRugMat.mat", Color.white, 0.05f, 0.18f, texRug, new Vector2(1f, 1f));
            p.Upholstery = CreateTexturedMaterial("BenchMat.mat", Color.white, 0.05f, 0.22f, texUpholstery, new Vector2(3f, 2f));
            p.PillowCyan = CreateTexturedMaterial("PillowCyanMat.mat", new Color(0.45f, 0.82f, 0.96f), 0.05f, 0.24f, texUpholstery, new Vector2(2f, 2f));
            p.PillowAmber = CreateTexturedMaterial("PillowAmberMat.mat", new Color(0.95f, 0.66f, 0.34f), 0.05f, 0.24f, texUpholstery, new Vector2(2f, 2f));

            // Emissive Unlit/Color architectural LED strips (100% PC/Quest/iOS cross-platform safe)
            p.LedWarmGold = CreateEmissiveMaterial("LedWarmGoldMat.mat", new Color(1.00f, 0.80f, 0.48f));
            p.LedCyan = CreateEmissiveMaterial("LedCyanMat.mat", new Color(0.24f, 0.84f, 1.00f));
            p.LedSoftWhite = CreateEmissiveMaterial("LedSoftWhiteMat.mat", new Color(0.95f, 0.96f, 1.00f));
            p.LedViolet = CreateEmissiveMaterial("LedVioletMat.mat", new Color(0.70f, 0.42f, 1.00f));
            p.LedEmerald = CreateEmissiveMaterial("LedEmeraldMat.mat", new Color(0.24f, 0.88f, 0.64f));

            // Real-Time GPU Ambilight shader material
            p.StageAmbilight = CreateAmbilightMaterial("StageAmbilightMat.mat");

            // Brand Logo Emblem (1024x1024 Unlit/Texture) + VRChat World Thumbnail textures
            Texture2D texLogo = ConfigureAndLoadTexture("VRVideo_LogoEmblem.png", TextureWrapMode.Clamp, 1024);
            ConfigureAndLoadTexture("VRVideo_WorldThumbnail_4x3.png", TextureWrapMode.Clamp, 2048);
            ConfigureAndLoadTexture("VRVideo_WorldThumbnail_16x9.png", TextureWrapMode.Clamp, 2048);
            p.LogoEmblem = CreateUnlitTextureMaterial("LogoEmblemMat.mat", texLogo);
            p.StudioReflection = BuildOrLoadStudioReflectionCubemap();

            AssetDatabase.SaveAssets();
            return p;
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
            Texture2D tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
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

        private static void BuildBrandLogoMedallions(Transform envParent, MaterialPalette mat)
        {
            if (mat.LogoEmblem == null) return;

            GameObject root = new GameObject("BrandLogoMedallions");
            root.transform.SetParent(envParent, false);

            // 1. Grand Rear Gallery Center Hero Crest between Board_07_Comparison and Board_08_ForCreators
            CreateFramedLogoMedallion(
                root.transform,
                "RearCenterBrandMedallion",
                new Vector3(0f, 2.75f, -13.62f),
                new Vector3(0f, 180f, 0f),
                2.05f,
                mat);

            // 2. Symmetrical Stage Proscenium Wing Crests above the Left & Right Studio Monitor Speakers
            CreateFramedLogoMedallion(
                root.transform,
                "StageWingBrandMedallionLeft",
                new Vector3(-7.40f, 5.20f, 11.42f),
                Vector3.zero,
                1.32f,
                mat);

            CreateFramedLogoMedallion(
                root.transform,
                "StageWingBrandMedallionRight",
                new Vector3(7.40f, 5.20f, 11.42f),
                Vector3.zero,
                1.32f,
                mat);
        }

        private static void CreateFramedLogoMedallion(
            Transform parent,
            string name,
            Vector3 pos,
            Vector3 euler,
            float sizeMeters,
            MaterialPalette mat)
        {
            GameObject med = new GameObject(name);
            med.transform.SetParent(parent, false);
            med.transform.localPosition = pos;
            med.transform.localRotation = Quaternion.Euler(euler);

            // Layered architectural obsidian bezel + brushed gunmetal outer frame (+localZ behind emblem)
            CreateBox(med.transform, "InnerBezel", new Vector3(0f, 0f, 0.04f), new Vector3(sizeMeters + 0.12f, sizeMeters + 0.12f, 0.06f), mat.BezelDark, Vector3.zero, false, false);
            CreateBox(med.transform, "OuterGunmetalFrame", new Vector3(0f, 0f, 0.075f), new Vector3(sizeMeters + 0.19f, sizeMeters + 0.19f, 0.03f), mat.Gunmetal, Vector3.zero, false, false);

            // Slim glowing cyan & emerald LED accent strips top and bottom
            CreateBox(med.transform, "TopLedBar", new Vector3(0f, sizeMeters * 0.5f + 0.075f, 0.015f), new Vector3(sizeMeters * 0.88f, 0.022f, 0.02f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(med.transform, "BottomLedBar", new Vector3(0f, -sizeMeters * 0.5f - 0.075f, 0.015f), new Vector3(sizeMeters * 0.88f, 0.022f, 0.02f), mat.LedEmerald, Vector3.zero, false, false);

            // Self-lit Unlit/Texture brand logo quad (front faces local -Z)
            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "LogoSurface";
            quad.transform.SetParent(med.transform, false);
            quad.transform.localPosition = new Vector3(0f, 0f, 0.005f);
            quad.transform.localRotation = Quaternion.identity;
            quad.transform.localScale = new Vector3(sizeMeters, sizeMeters, 1f);
            Collider col = quad.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            Renderer r = quad.GetComponent<Renderer>();
            r.sharedMaterial = mat.LogoEmblem;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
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
            Vector2 tiling)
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

            // 26m wide x 28m deep x 7.2m high envelope (disable shadow casting on ceiling/outer walls so KeyLight illuminates interior)
            CreateBox(shell.transform, "Floor", new Vector3(0f, -0.25f, -0.3f), new Vector3(26.0f, 0.5f, 28.4f), mat.SlateFloor, Vector3.zero, true, false);
            CreateBox(shell.transform, "Ceiling", new Vector3(0f, 7.45f, -0.3f), new Vector3(26.0f, 0.5f, 28.4f), mat.CeilingAcoustic, Vector3.zero, true, false);
            CreateBox(shell.transform, "FrontWall", new Vector3(0f, 3.6f, 13.6f), new Vector3(26.0f, 7.2f, 0.5f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "BackWall", new Vector3(0f, 3.6f, -14.2f), new Vector3(26.0f, 7.2f, 0.5f), mat.WallAcousticWide, Vector3.zero, true, false);
            CreateBox(shell.transform, "LeftWall", new Vector3(-12.75f, 3.6f, -0.3f), new Vector3(0.5f, 7.2f, 28.4f), mat.WallAcousticLong, Vector3.zero, true, false);
            CreateBox(shell.transform, "RightWall", new Vector3(12.75f, 3.6f, -0.3f), new Vector3(0.5f, 7.2f, 28.4f), mat.WallAcousticLong, Vector3.zero, true, false);

            // Perimeter gunmetal baseboards (y=0..0.18)
            CreateBox(shell.transform, "BaseboardFront", new Vector3(0f, 0.09f, 13.31f), new Vector3(25.0f, 0.18f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardBack", new Vector3(0f, 0.09f, -13.91f), new Vector3(25.0f, 0.18f, 0.08f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardLeft", new Vector3(-12.46f, 0.09f, -0.3f), new Vector3(0.08f, 0.18f, 27.3f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "BaseboardRight", new Vector3(12.46f, 0.09f, -0.3f), new Vector3(0.08f, 0.18f, 27.3f), mat.Gunmetal, Vector3.zero, false, false);

            // Perimeter gunmetal crown molding + recessed LED cove strips (warm gold on gallery walls, cyan over cinema stage)
            CreateBox(shell.transform, "CrownFront", new Vector3(0f, 7.07f, 13.24f), new Vector3(25.0f, 0.26f, 0.22f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "CrownBack", new Vector3(0f, 7.07f, -13.84f), new Vector3(25.0f, 0.26f, 0.22f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "CrownLeft", new Vector3(-12.39f, 7.07f, -0.3f), new Vector3(0.22f, 0.26f, 27.3f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(shell.transform, "CrownRight", new Vector3(12.39f, 7.07f, -0.3f), new Vector3(0.22f, 0.26f, 27.3f), mat.Gunmetal, Vector3.zero, false, false);

            CreateBox(shell.transform, "CoveLedFront", new Vector3(0f, 6.91f, 13.26f), new Vector3(24.6f, 0.045f, 0.06f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(shell.transform, "CoveLedBack", new Vector3(0f, 6.91f, -13.86f), new Vector3(24.6f, 0.045f, 0.06f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(shell.transform, "CoveLedLeft", new Vector3(-12.41f, 6.91f, -0.3f), new Vector3(0.06f, 0.045f, 27.0f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(shell.transform, "CoveLedRight", new Vector3(12.41f, 6.91f, -0.3f), new Vector3(0.06f, 0.045f, 27.0f), mat.LedWarmGold, Vector3.zero, false, false);

            // Subtle architectural floor promenade brass inlay strips guiding visitors from Spawn straight to Control Deck
            CreateBox(shell.transform, "AisleInlayLeft", new Vector3(-1.85f, 0.004f, -8.5f), new Vector3(0.04f, 0.008f, 5.2f), mat.BrassAccent, Vector3.zero, false, false);
            CreateBox(shell.transform, "AisleInlayRight", new Vector3(1.85f, 0.004f, -8.5f), new Vector3(0.04f, 0.008f, 5.2f), mat.BrassAccent, Vector3.zero, false, false);
        }

        private static void BuildCeilingArchitecture(Transform env, MaterialPalette mat)
        {
            GameObject ceilingRoot = new GameObject("CofferedCeiling");
            ceilingRoot.transform.SetParent(env, false);

            // Transverse structural ceiling beams every 4m along Z
            float[] beamZ = new float[] { -11.5f, -7.5f, -3.5f, 0.5f, 4.5f, 8.5f, 12.0f };
            for (int i = 0; i < beamZ.Length; i++)
            {
                CreateBox(ceilingRoot.transform, "CeilingBeamZ_" + i, new Vector3(0f, 7.02f, beamZ[i]), new Vector3(24.9f, 0.36f, 0.30f), mat.Gunmetal, Vector3.zero, false, false);
            }

            // 2 longitudinal structural beams framing central cinema nave vs side gallery aisles
            CreateBox(ceilingRoot.transform, "CeilingBeamLongLeft", new Vector3(-6.2f, 7.02f, -0.3f), new Vector3(0.30f, 0.36f, 27.2f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(ceilingRoot.transform, "CeilingBeamLongRight", new Vector3(6.2f, 7.02f, -0.3f), new Vector3(0.30f, 0.36f, 27.2f), mat.Gunmetal, Vector3.zero, false, false);

            // Suspended walnut acoustic ceiling baffles inside central bays + recessed ceiling light panels in side coffers
            float[] bayCenters = new float[] { -9.5f, -5.5f, -1.5f, 2.5f, 6.5f };
            for (int b = 0; b < bayCenters.Length; b++)
            {
                float cz = bayCenters[b];
                for (int s = -2; s <= 2; s++)
                {
                    float sz = cz + s * 0.56f;
                    CreateBox(ceilingRoot.transform, "WalnutBaffle_" + b + "_" + (s + 2), new Vector3(0f, 6.76f, sz), new Vector3(9.8f, 0.22f, 0.06f), mat.WalnutTrim, Vector3.zero, false, false);
                }

                // Side aisle recessed architectural ceiling light panels
                CreateCeilingLightPanel(ceilingRoot.transform, "CeilingPanelLeft_" + b, new Vector3(-9.3f, 7.15f, cz), mat);
                CreateCeilingLightPanel(ceilingRoot.transform, "CeilingPanelRight_" + b, new Vector3(9.3f, 7.15f, cz), mat);
            }

            // Stage overhead linear cyan accent light over cinema proscenium
            CreateBox(ceilingRoot.transform, "StageCeilingTrim", new Vector3(0f, 6.96f, 10.25f), new Vector3(11.6f, 0.14f, 0.36f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(ceilingRoot.transform, "StageCeilingLed", new Vector3(0f, 6.88f, 10.25f), new Vector3(11.0f, 0.03f, 0.10f), mat.LedCyan, Vector3.zero, false, false);
        }

        private static void CreateCeilingLightPanel(Transform parent, string name, Vector3 pos, MaterialPalette mat)
        {
            GameObject root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.localPosition = pos;
            CreateBox(root.transform, "Frame", Vector3.zero, new Vector3(1.38f, 0.06f, 2.38f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(root.transform, "Diffuser", new Vector3(0f, -0.025f, 0f), new Vector3(1.20f, 0.03f, 2.20f), mat.LedSoftWhite, Vector3.zero, false, false);
        }

        private static void BuildWallAlcovesAndPilasters(Transform env, MaterialPalette mat)
        {
            GameObject alcovesRoot = new GameObject("GalleryAlcoves");
            alcovesRoot.transform.SetParent(env, false);

            // Structural gunmetal pilasters along Left & Right walls framing the 3 exhibition alcoves + end wings
            float[] pilasterZ = new float[] { -12.3f, -7.3f, -2.3f, 2.7f, 7.6f, 12.6f };
            for (int i = 0; i < pilasterZ.Length; i++)
            {
                CreateBox(alcovesRoot.transform, "LeftPilaster_" + i, new Vector3(-12.36f, 3.55f, pilasterZ[i]), new Vector3(0.28f, 6.9f, 0.28f), mat.Gunmetal, Vector3.zero, true, false);
                CreateBox(alcovesRoot.transform, "RightPilaster_" + i, new Vector3(12.36f, 3.55f, pilasterZ[i]), new Vector3(0.28f, 6.9f, 0.28f), mat.Gunmetal, Vector3.zero, true, false);
            }

            // 3 warm wood-slat exhibition alcoves on each side wall (z = -4.8, +0.2, +5.2)
            float[] alcoveZ = new float[] { -4.8f, 0.2f, 5.2f };
            for (int i = 0; i < alcoveZ.Length; i++)
            {
                BuildSideWallAlcove(alcovesRoot.transform, "LeftAlcove_" + (i + 1), -1f, alcoveZ[i], mat);
                BuildSideWallAlcove(alcovesRoot.transform, "RightAlcove_" + (i + 1), 1f, alcoveZ[i], mat);
            }

            // Symmetrical front-left architectural wood-slat acoustic feature wing (balances front-right Side Multi-Screen Lounge Nook)
            CreateBox(alcovesRoot.transform, "FrontLeftFeatureSlats", new Vector3(-12.46f, 2.55f, 9.95f), new Vector3(0.08f, 4.1f, 4.4f), mat.WoodSlats, Vector3.zero, false, false);
            CreateBox(alcovesRoot.transform, "FrontLeftFeatureLedA", new Vector3(-12.41f, 2.55f, 7.90f), new Vector3(0.03f, 3.9f, 0.04f), mat.LedCyan, Vector3.zero, false, false);
            CreateBox(alcovesRoot.transform, "FrontLeftFeatureLedB", new Vector3(-12.41f, 2.55f, 12.00f), new Vector3(0.03f, 3.9f, 0.04f), mat.LedCyan, Vector3.zero, false, false);

            // Rear gallery wall pilasters & 2 wide warm wood-slat alcoves (for Board_07 & Board_08 at x=+-4.2, z=-13.68)
            float[] rearPilasterX = new float[] { -7.3f, 0f, 7.3f };
            for (int i = 0; i < rearPilasterX.Length; i++)
            {
                CreateBox(alcovesRoot.transform, "RearPilaster_" + i, new Vector3(rearPilasterX[i], 3.55f, -13.81f), new Vector3(0.32f, 6.9f, 0.28f), mat.Gunmetal, Vector3.zero, true, false);
            }

            float[] rearBayX = new float[] { -4.2f, 4.2f };
            for (int i = 0; i < rearBayX.Length; i++)
            {
                float bx = rearBayX[i];
                GameObject bay = new GameObject("RearAlcove_" + (i + 1));
                bay.transform.SetParent(alcovesRoot.transform, false);
                CreateBox(bay.transform, "WoodSlatBack", new Vector3(bx, 2.48f, -13.91f), new Vector3(6.6f, 4.25f, 0.08f), mat.WoodSlats, Vector3.zero, false, false);
                CreateBox(bay.transform, "LedGrooveLeft", new Vector3(bx - 3.16f, 2.48f, -13.86f), new Vector3(0.04f, 4.05f, 0.03f), mat.LedWarmGold, Vector3.zero, false, false);
                CreateBox(bay.transform, "LedGrooveRight", new Vector3(bx + 3.16f, 2.48f, -13.86f), new Vector3(0.04f, 4.05f, 0.03f), mat.LedWarmGold, Vector3.zero, false, false);
                CreateBox(bay.transform, "SpotlightValance", new Vector3(bx, 4.66f, -13.64f), new Vector3(6.5f, 0.14f, 0.56f), mat.Gunmetal, Vector3.zero, false, false);
                CreateSpotlightCanister(bay.transform, "SpotLeft", new Vector3(bx - 1.7f, 4.52f, -13.45f), new Vector3(28f, 180f, 0f), mat);
                CreateSpotlightCanister(bay.transform, "SpotRight", new Vector3(bx + 1.7f, 4.52f, -13.45f), new Vector3(28f, 180f, 0f), mat);
            }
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

            // 2 Sculpted 3D Studio Reference Speaker Towers (VRV_StudioSpeakerTower.fbx, AudioLink anchored at left stack)
            AudioSource leftSrc = BuildStudioMonitorStack(stageRoot.transform, "SpeakerStackLeft", new Vector3(-7.4f, 0.18f, 10.55f), 14f, mat.LedCyan, mat);
            AudioSource rightSrc = BuildStudioMonitorStack(stageRoot.transform, "SpeakerStackRight", new Vector3(7.4f, 0.18f, 10.55f), -14f, mat.LedViolet, mat);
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

        private static void BuildTieredCinemaLounge(Transform env, MaterialPalette mat)
        {
            GameObject lounge = new GameObject("TieredCinemaLounge");
            lounge.transform.SetParent(env, false);

            // Main Lounge Sofas at z = -5.0 (x = +-3.9 -> leaves wide 4.6m central promenade aisle from Spawn to Control Deck!)
            CreateArchitecturalSofa(lounge.transform, "MainSofaLeft", new Vector3(-3.9f, 0f, -5.0f), 0f, 3.2f, true, mat);
            CreateArchitecturalSofa(lounge.transform, "MainSofaRight", new Vector3(3.9f, 0f, -5.0f), 0f, 3.2f, true, mat);

            // Low walnut & gunmetal coffee tables + miniature warm accent lamps
            CreateCoffeeTable(lounge.transform, "CoffeeTableLeft", new Vector3(-3.9f, 0f, -3.55f), 0f, 1.90f, 0.76f, -0.66f, mat);
            CreateCoffeeTable(lounge.transform, "CoffeeTableRight", new Vector3(3.9f, 0f, -3.55f), 0f, 1.90f, 0.76f, 0.66f, mat);

            // Slightly raised 0.32m Rear Viewing Tier decks (z = -7.6, x = +-7.8 -- cleanly flanking Welcome/TryItNow monoliths with wide gallery aisles)
            BuildRearViewingTierDeck(lounge.transform, "RearTierLeft", -1f, mat);
            BuildRearViewingTierDeck(lounge.transform, "RearTierRight", 1f, mat);
        }

        private static void BuildRearViewingTierDeck(Transform parent, string name, float sideSign, MaterialPalette mat)
        {
            GameObject tier = new GameObject(name);
            tier.transform.SetParent(parent, false);
            float centerX = sideSign * 7.8f;

            // 0.32m raised obsidian deck with walnut rim + illuminated warm-gold step edge
            CreateBox(tier.transform, "PlatformDeck", new Vector3(centerX, 0.16f, -7.6f), new Vector3(3.6f, 0.32f, 2.5f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(tier.transform, "FrontStepNosing", new Vector3(centerX, 0.305f, -6.34f), new Vector3(3.62f, 0.04f, 0.08f), mat.WalnutTrim, Vector3.zero, false, false);
            CreateBox(tier.transform, "FrontStepLed", new Vector3(centerX, 0.275f, -6.335f), new Vector3(3.52f, 0.025f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);
            CreateBox(tier.transform, "InnerStepLed", new Vector3(centerX - sideSign * 1.81f, 0.275f, -7.6f), new Vector3(0.02f, 0.025f, 2.44f), mat.LedWarmGold, Vector3.zero, false, false);

            // Smooth walkable 0.16m intermediate step on the front edge so avatars never need to jump
            CreateBox(tier.transform, "WalkStep", new Vector3(centerX, 0.08f, -6.12f), new Vector3(2.2f, 0.16f, 0.44f), mat.ObsidianStage, Vector3.zero, true, false);
            CreateBox(tier.transform, "WalkStepLed", new Vector3(centerX, 0.135f, -5.895f), new Vector3(2.12f, 0.02f, 0.02f), mat.LedWarmGold, Vector3.zero, false, false);

            // Multi-part 3-seat VIP cinema sofa angled slightly inward toward MainScreen
            float inwardAngle = sideSign < 0f ? 8f : -8f;
            CreateArchitecturalSofa(tier.transform, "VipSofa", new Vector3(centerX, 0.32f, -7.85f), inwardAngle, 3.0f, true, mat);

            // Slim outer walnut side table + warm miniature accent lamp
            float lampX = centerX + sideSign * 1.48f;
            CreateBox(tier.transform, "EndTableTop", new Vector3(lampX, 0.84f, -7.10f), new Vector3(0.46f, 0.04f, 0.46f), mat.WalnutTrim, Vector3.zero, false, true);
            CreateBox(tier.transform, "EndTableLeg", new Vector3(lampX, 0.58f, -7.10f), new Vector3(0.06f, 0.50f, 0.06f), mat.Gunmetal, Vector3.zero, false, false);
            CreateMiniatureAccentLamp(tier.transform, "EndTableLamp", new Vector3(lampX, 0.86f, -7.10f), mat);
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
                CreateBox(sofa.transform, "SeatCushion_" + i, new Vector3(cx, 0.32f, 0.08f), new Vector3(cushionW, 0.24f, 0.78f), mat.Upholstery, Vector3.zero, true, true);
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

        private static void BuildShowcaseExhibitionBoards(Transform envParent, MaterialPalette mat)
        {
            GameObject boardsRoot = new GameObject("ShowcaseInfoBoards");
            boardsRoot.transform.SetParent(envParent, false);

            Color cyan = new Color(0.22f, 0.78f, 0.98f, 1f);
            Color emerald = new Color(0.20f, 0.84f, 0.62f, 1f);
            Color violet = new Color(0.68f, 0.38f, 0.98f, 1f);
            Color amber = new Color(0.96f, 0.66f, 0.14f, 1f);
            Color rose = new Color(0.96f, 0.32f, 0.44f, 1f);
            Color indigo = new Color(0.48f, 0.58f, 0.98f, 1f);

            // 1. Stage Header Banner above Main Cinema Screen
            CreateCompactBanner(
                boardsRoot.transform,
                "StageTitleBanner",
                new Vector3(0f, 6.08f, 11.44f),
                Vector3.zero,
                new Vector2(7.4f, 0.68f),
                cyan,
                "VR-VIDEO v2.5.0  |  CLUB LIGHTSHOW SUITE, 13 3D PREFABS & FAST SYNC",
                "6m DMX Truss + Beams + Lasers + Dancefloor  |  23 Quest-Safe .fbx Models  |  AudioLink + Fallback & Strobe-Safe",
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
                "VR-VIDEO v2.5.0  |  CONTROL DECK",
                "Fast Sync 2s/1s  |  Club DMX Suite  |  512 Rooms",
                mat);

            // 4. Entry Left Angled Glass Monolith: 00 / WELCOME & GALLERY MAP
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_Welcome",
                new Vector3(-3.85f, 1.88f, -7.45f),
                new Vector3(0f, -22f, 0f),
                new Vector2(2.70f, 1.98f),
                cyan,
                "00 / WELCOME & GALLERY MAP",
                "VR-Video v2.5.0 Architectural Showcase & Disco Zone",
                "<b>VR-Video v2.5.0</b> is an open-source, update-stable VRChat cinema, club, live-DJ, radio, and karaoke suite for <b>PC, Quest/Android, and iOS</b> featuring the new <b>Club & Disco Lightshow Prefab Suite</b>, <b>Fast Multiplayer Sync</b>, and <b>13 sculpted 3D Creator Prefabs</b> (23 Blender PBR .fbx models + 4 Quest-safe lightshow shaders):\n\n" +
                "  <color=#7DD3FC><b>- Live Disco Zone & DMX Console:</b></color> Overhead 6m Truss Rig (4 Moving Heads + Laser Fan + 2 16-Cell LED Bars), 4m x 4m Reactive Dancefloor & interactive DMX Console (Auto/Rave/Laser/Chill/Strobe/Off + local Strobe-Safe & Brightness).\n" +
                "  <color=#7DD3FC><b>- Center Plaza:</b></color> 3D Cinema Podium + 4-Tab Control Deck, Bar/DJ Secondary Monitor, Unibody Portable Remote (+ Magnetic Dock) & Tabletop QR Stand.\n" +
                "  <color=#7DD3FC><b>- Rear-Left 3D Prefab Showroom:</b></color> Inspect WallMountTV + WallControlDock, Club DJ Booth, Sub Stack & ModernGlass Pedestal up close!\n" +
                "  <color=#7DD3FC><b>- Front Cinema Stage & Galleries (01 - 08):</b></color> 7.2m Auto-Aspect Screen, AudioLink + Standalone Fallback, Live DJ Push-HLS, 40k Radio, Plex/Subsonic, 512 Rooms, 2,048 Search & 1-Click VCC Setup.",
                "Live Demo Portal: https://vrvideo.bls-isp.net/r/1   |   Package: com.vrvideo.player v2.5.0",
                mat,
                true,
                mat.LedCyan);

            // 5. Entry Right Angled Glass Monolith: LIVE DEMO / TRY ALL FEATURES IN 60 SECONDS
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_TryItNow",
                new Vector3(3.85f, 1.88f, -7.45f),
                new Vector3(0f, 22f, 0f),
                new Vector2(2.70f, 1.98f),
                emerald,
                "LIVE DEMO / TRY ALL FEATURES IN 60 SECONDS",
                "Hands-On Tour: Control Deck & Live DMX Lightshow",
                "Walk straight up the promenade to try every v2.5.0 feature live inside VR:\n\n" +
                "  <color=#6EE7B7><b>[1] Control the Live Club Lightshow DMX Console (Right of Podium):</b></color> Tap <b>Auto / Rave / Laser / Chill / Strobe / Off</b> to drive the overhead 6m Truss Rig, beams, laser fan & 4m Dancefloor -- plus local <b>Strobe-Safe</b> & <b>Brightness</b>!\n" +
                "  <color=#6EE7B7><b>[2] Grab the Unibody Portable Remote + Inspect QR Stand (Right Table):</b></color> Lift <b>VRVideo_PortableRemote.prefab</b> from its Magnetic Charging Dock or scan <b>VRVideo_QRStand_Tabletop</b> for the 5-language Mobile PWA.\n" +
                "  <color=#6EE7B7><b>[3] Watch Cinema Lights Dim & AudioLink Club Energy (Tab 0 / Tab 1):</b></color> Start a <b>[VIDEO]</b> or <b>[AUDIO]</b> demo -- <b>VRVideoCinemaLightingHook</b> & <b>VRVideoClubLightshowDriver</b> react automatically with AudioLink or standalone FFT fallback!\n" +
                "  <color=#6EE7B7><b>[4] 3-State Loop, A-B Repeat, 2,048 Search & 3D Showroom:</b></color> Browse Jellyfin/Plex/Subsonic <b>[SERIES]</b>, test <b>Global / Custom / None</b> posters & tour the <b>3D Prefab Hardware Showroom</b> behind Spawn.",
                "Tip: Enable \"Allow Untrusted URLs\" in VRChat Settings (Public worlds: allowlist 1 domain on vrchat.com)",
                mat,
                true,
                mat.LedEmerald);

            // 6. Left Wall Alcove 1: 01 / LIVE DJ PUSH-HLS, 40K RADIO, PLEX & SUBSONIC
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_01_PlaybackAndRelay",
                new Vector3(-12.22f, 2.35f, -4.8f),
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

            // 7. Left Wall Alcove 2: 02 / CREATOR EVENT-API, MULTI-TENANT BRANDING & VISUALIZERS
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_02_AudioVisualizer",
                new Vector3(-12.22f, 2.35f, 0.2f),
                new Vector3(0f, -90f, 0f),
                new Vector2(4.1f, 2.5f),
                violet,
                "02 / CREATOR EVENT-API, WORLD PROFILES & VISUALIZERS",
                "Auto-Dim Lighting Hooks, Per-World Branding & Reactive Audio Shows",
                "Turn every world into a responsive venue during cinema screenings, live DJ clubs, and idle lobby time:\n\n" +
                "  <color=#D8B4FE><b>- Public Creator Event-API + Drop-In VRVideoCinemaLightingHook:</b></color> Subscribe via <b>creatorEventListeners[]</b> (<b>TrackStarted</b>, <b>PlaybackStateChanged</b>, <b>AudioModeChanged</b>, <b>EventSyncChanged</b>) to dim lights & drive Animators.\n" +
                "  <color=#D8B4FE><b>- Per-Room Idle Branding (Global / Custom / None) & World Profiles:</b></color> Upload room-specific event posters live via Web Remote (<b>[UdonSynced]</b> + PIN-locked, 64 MB LRU auto-clear) alongside Global & 16 World Profiles (0 re-upload).\n" +
                "  <color=#D8B4FE><b>- Multi-Zone Secondary Screens & 5 GPU Visualizer Themes:</b></color> Drive Bar/DJ monitors via <b>secondaryScreens[]</b> with independent aspect overrides plus <b>Spectrum</b>, <b>Radial</b>, <b>Wave</b>, <b>Synthwave</b> & <b>Plasma</b>.\n" +
                "  <color=#D8B4FE><b>- Cover-Art Card, AudioLink DFT & Karaoke Stage Toast:</b></color> Rounded album art, native AudioLink + Udon FFT fallback, and 5s Now-Playing / Karaoke Pro Stage banners.",
                "Shader: VRVideo/ScreenVisualizer  |  Single-Pass Instanced Stereo & Quest GLES3 Verified",
                mat,
                false,
                null);

            // 8. Left Wall Alcove 3: 03 / SMOOTH AUDIO FADE, DSP, A-B REPEAT & KARAOKE PRO
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_03_AmbilightAndComfort",
                new Vector3(-12.22f, 2.35f, 5.2f),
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

            // 9. Right Wall Alcove 1: 04 / 512 ROOMS, UPVOTE QUEUE, PWA & WATCH-PARTY SYNC
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_04_ScalableRemote",
                new Vector3(12.22f, 2.35f, -4.8f),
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

            // 10. Right Wall Alcove 2: 05 / FULL 2,048-ITEM SEARCH, SERIES & AUTO-DJ
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_05_SearchSeriesCatalog",
                new Vector3(12.22f, 2.35f, 0.2f),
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

            // 11. Right Wall Alcove 3: 06 / OPS SUITE: DISCORD, YOUTUBE DIAGNOSTICS & BACKUP
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_06_FairPlayModeration",
                new Vector3(12.22f, 2.35f, 5.2f),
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

            // 12. Rear Gallery Wall Left (facing -Z puts +X on the left -> natural 07 -> 08 left-to-right reading!)
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_07_Comparison",
                new Vector3(4.2f, 2.45f, -13.68f),
                new Vector3(0f, 180f, 0f),
                new Vector2(5.2f, 2.65f),
                rose,
                "07 / COMPARISON MATRIX -- VR-VIDEO v2.5.0 VS. TRADITIONAL PLAYERS",
                "10 Reasons World Creators Upgrade to VR-Video v2.5.0",
                "<color=#E2E8F0><b>CAPABILITY</b></color><pos=24%><color=#34D399><b>VR-VIDEO v2.5.0</b></color><pos=64%><color=#94A3B8><b>TRADITIONAL PLAYERS</b></color>\n" +
                "<color=#FDA4AF><b>01. 3D Prefabs & Lights</b></color><pos=24%><color=#6EE7B7>13 PBR Prefabs + Club Lightshow Suite</color><pos=64%><color=#94A3B8>Bare grey quads & no light fixtures</color>\n" +
                "<color=#FDA4AF><b>02. DMX & Strobe-Safe</b></color><pos=24%><color=#6EE7B7>6 Synced DMX Presets + Local Comfort</color><pos=64%><color=#94A3B8>Uncontrolled flashing or paid packs</color>\n" +
                "<color=#FDA4AF><b>03. Live DJ & Auto-DJ</b></color><pos=24%><color=#6EE7B7>HTTPS Push-HLS + 24/7 Timetable</color><pos=64%><color=#94A3B8>External RTMP server + manual play</color>\n" +
                "<color=#FDA4AF><b>04. Audio Polish</b></color><pos=24%><color=#6EE7B7>0.6s Fade + Zones + DSP Pitch/Norm</color><pos=64%><color=#94A3B8>Abrupt audio cuts & uneven volume</color>\n" +
                "<color=#FDA4AF><b>05. Loop & A-B Repeat</b></color><pos=24%><color=#6EE7B7>3-State Loop + Synced A-B Repeat</color><pos=64%><color=#94A3B8>Single binary loop toggle only</color>\n" +
                "<color=#FDA4AF><b>06. Branding & Zones</b></color><pos=24%><color=#6EE7B7>Per-Room Posters + 16 World Profiles</color><pos=64%><color=#94A3B8>Static idle texture; re-upload needed</color>\n" +
                "<color=#FDA4AF><b>07. PWA & Upvotes</b></color><pos=24%><color=#6EE7B7>Share-Target PWA + Upvote Queue</color><pos=64%><color=#94A3B8>No mobile app or crowd voting</color>\n" +
                "<color=#FDA4AF><b>08. Library & Radio</b></color><pos=24%><color=#6EE7B7>Jellyfin/Plex/Subsonic + 40k Radio</color><pos=64%><color=#94A3B8>Manual single-URL pasting</color>\n" +
                "<color=#FDA4AF><b>09. Karaoke & Visuals</b></color><pos=24%><color=#6EE7B7>3-Line Lyrics + AudioLink + Fallback</color><pos=64%><color=#94A3B8>Black screen; no karaoke or fallback</color>\n" +
                "<color=#FDA4AF><b>10. Creator Event-API</b></color><pos=24%><color=#6EE7B7>Standard Events + Lighting & DMX Hooks</color><pos=64%><color=#94A3B8>Custom hacks or no lighting hooks</color>",
                "Direct-First Offline Safety Combined With 13 Studio 3D Prefabs, Club Lightshow Suite, Cinema, Live-DJ, Radio & Karaoke",
                mat,
                false,
                null,
                31f);

            // 13. Rear Gallery Wall Right (facing -Z puts -X on the right)
            CreateInfoBoard(
                boardsRoot.transform,
                "Board_08_ForCreators",
                new Vector3(-4.2f, 2.45f, -13.68f),
                new Vector3(0f, 180f, 0f),
                new Vector2(5.2f, 2.65f),
                cyan,
                "08 / FOR WORLD CREATORS -- 13 DROP-IN 3D PREFABS & 1-CLICK AUTO-ATTACH",
                "Install com.vrvideo.player v2.5.0 via VRChat Creator Companion",
                "Click <b>Add to VCC</b> at <b>generablack.github.io/VR-Video</b> to install <b>com.vrvideo.player v2.5.0</b> (23 Blender PBR .fbx models + 4 Quest-safe lightshow shaders) and drop in <b>13 self-contained 3D Prefabs</b> (all 4 All-In-One Rigs ship pre-baked with https://vrvideo.bls-isp.net!):\n\n" +
                "  <color=#7DD3FC><b>4 Complete Rigs + 4 Add-Ons:</b></color> <b>ModernGlass</b>, <b>CinemaConsole</b>, <b>ClubDJDeck</b>, <b>WallMountTV</b> + <b>PortableRemote</b>, <b>SecondaryScreen_TV</b>, <b>SpeakerTower_AudioLink</b>, <b>QRStand_Tabletop</b>.\n" +
                "  <color=#7DD3FC><b>5 Club & Disco Lightshow Prefabs (1-Click Auto-Attach):</b></color> <b>VRVideo_ClubLightshow_TrussRig</b> (6m Truss + 4 Moving Heads + Laser + 2 LED Bars + DMX Driver), <b>VRVideo_MovingHead_Beam</b>, <b>VRVideo_LaserArray_Bar</b>, <b>VRVideo_LED_StrobeBar</b>, <b>VRVideo_Dancefloor_Visualizer</b> (AudioLink + standalone fallback & Strobe-Safe comfort!).\n\n" +
                "<color=#7DD3FC><b>Public World 1-Domain Setup:</b></color> Add ONE domain (<b>vrvideo.bls-isp.net</b> or your NS8 host) to <b>Video Player Allowed Domains</b> on <b>vrchat.com</b>.\n" +
                "  1-Click VCC: <b>generablack.github.io/VR-Video</b>   |   GitHub: <b>github.com/GeneraBlack/VR-Video</b>   |   NS8 Forge: <b>github.com/BLS-ISP/ns8-nethforge</b>",
                "Unity 2022.3.22f1  |  VRChat Worlds SDK 3.10+  |  UdonSharp 1.x  |  PC, Quest & iOS Ready",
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
            Transform envParent,
            Transform rigParent,
            Renderer mainScreenRenderer,
            MaterialPalette mat)
        {
            GameObject showroom = new GameObject("PrefabHardwareShowroom");
            showroom.transform.SetParent(envParent, false);

            // Low architectural showroom plinth along the Rear-Left Exhibition Bay (X = -12.3..-7.5, Z = -13.6..-11.7)
            CreateBox(showroom.transform, "ShowroomPlinth", new Vector3(-9.85f, 0.03f, -12.68f), new Vector3(4.90f, 0.06f, 1.78f), mat.ObsidianStage, Vector3.zero, true, true);
            CreateBox(showroom.transform, "ShowroomPlinthLedFront", new Vector3(-9.85f, 0.015f, -11.785f), new Vector3(4.80f, 0.024f, 0.02f), mat.LedCyan, Vector3.zero, false, false);

            // 1. VRVideo_WallMountTV Hardware mounted flush on LeftWall (X = -12.48, facing +X into room)
            GameObject wallTvMount = new GameObject("Showroom_WallMountTV");
            wallTvMount.transform.SetParent(showroom.transform, false);
            wallTvMount.transform.localPosition = new Vector3(-12.48f, 0f, -10.45f);
            wallTvMount.transform.localRotation = Quaternion.Euler(0f, -90f, 0f);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_WallTV_Frame",
                wallTvMount.transform,
                new Vector3(0f, 2.55f, 0f),
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                false);
            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_WallControlDock",
                wallTvMount.transform,
                new Vector3(0f, 1.15f, 0f),
                Vector3.zero,
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            // Live mirrored Wall-Mount TV display quad wired into secondaryScreens[]
            GameObject wallTvQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            wallTvQuad.name = "ShowroomWallTvScreen";
            wallTvQuad.transform.SetParent(rigParent, false);
            wallTvQuad.transform.position = wallTvMount.transform.TransformPoint(new Vector3(0f, 2.55f, -0.09f));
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
                new Vector3(0f, 3.55f, -0.04f),
                Vector3.zero,
                new Vector2(2.30f, 0.30f),
                new Color(0.22f, 0.78f, 0.98f, 1f),
                "VRVideo_WallMountTV.prefab  (Z = 0 Wall Pivot)",
                "VRV_WallTV_Frame + VRV_WallControlDock  |  Live 16:9 Mirror",
                mat);

            // 2. VRV_Club_SubStack + VRV_Club_DJBooth + VRV_ModernGlass_Pedestal lineup on the showroom plinth (y = 0.06m)
            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Club_SubStack",
                showroom.transform,
                new Vector3(-11.55f, 0.06f, -12.75f),
                new Vector3(0f, 166f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_Club_DJBooth",
                showroom.transform,
                new Vector3(-9.85f, 0.06f, -12.70f),
                new Vector3(0f, 180f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            VRVideoSetupWindow.InstantiateModelWithSharedPbr(
                "VRV_ModernGlass_Pedestal",
                showroom.transform,
                new Vector3(-8.15f, 0.06f, -12.55f),
                new Vector3(0f, 194f, 0f),
                VRVideoSetupWindow.PackagePrefabAssetsDir,
                true);

            // Showroom Header Banner on Rear Wall
            CreateCompactBanner(
                showroom.transform,
                "ShowroomHeaderBanner",
                new Vector3(-9.85f, 3.25f, -13.86f),
                new Vector3(0f, 180f, 0f),
                new Vector2(4.40f, 0.56f),
                new Color(0.20f, 0.84f, 0.62f, 1f),
                "3D PREFAB HARDWARE SHOWROOM  |  v2.5.0",
                "13 Creator Prefabs  |  23 Blender PBR Models  |  Club DJ Booth, Wall-Mount TV & Live Disco Suite",
                mat);

            return wallTvRenderer;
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

        private static GameObject BuildClubAudioAccentRings(Transform envParent, MaterialPalette mat)
        {
            GameObject ringsRoot = new GameObject("ClubAudioAccentRings");
            ringsRoot.transform.SetParent(envParent, false);

            // Neon club accent frames flanking the speaker stacks & stage apron (toggled ON by VRVideoCinemaLightingHook during Audio Club mode)
            CreateBox(ringsRoot.transform, "ClubRingLeftTop", new Vector3(-7.40f, 3.38f, 10.12f), new Vector3(1.16f, 0.05f, 0.05f), mat.LedCyan, new Vector3(0f, 14f, 0f), false, false);
            CreateBox(ringsRoot.transform, "ClubRingLeftBottom", new Vector3(-7.40f, 0.24f, 10.12f), new Vector3(1.16f, 0.05f, 0.05f), mat.LedViolet, new Vector3(0f, 14f, 0f), false, false);
            CreateBox(ringsRoot.transform, "ClubRingRightTop", new Vector3(7.40f, 3.38f, 10.12f), new Vector3(1.16f, 0.05f, 0.05f), mat.LedViolet, new Vector3(0f, -14f, 0f), false, false);
            CreateBox(ringsRoot.transform, "ClubRingRightBottom", new Vector3(7.40f, 0.24f, 10.12f), new Vector3(1.16f, 0.05f, 0.05f), mat.LedCyan, new Vector3(0f, -14f, 0f), false, false);
            CreateBox(ringsRoot.transform, "ClubStageApronGlow", new Vector3(0f, 0.57f, 8.95f), new Vector3(13.6f, 0.04f, 0.06f), mat.LedViolet, Vector3.zero, false, false);

            return ringsRoot;
        }

        private static VRVideoClubLightshowDriver BuildClubLightshowDiscoZone(
            Transform envParent,
            Transform rigParent,
            VRVideoPlayerCore core,
            VRVideoVisualizerDriver visDriver,
            MaterialPalette mat)
        {
            // 1. Mount overhead 6m VRVideo_ClubLightshow_TrussRig cleanly at Y = 6.20m, Z = 7.34m
            // (0.45m below walnut ceiling baffles at Y=6.65m, 4.1m in front of MainScreen, facing -Z over Dancefloor & Lounge!)
            GameObject trussPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_ClubLightshow_TrussRig.prefab");
            GameObject trussObj = trussPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(trussPrefab)
                : VRVideoSetupWindow.CreateClubLightshowTrussRigPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            trussObj.name = "VRVideo_ClubLightshow_TrussRig";
            trussObj.transform.SetParent(rigParent, false);
            trussObj.transform.localPosition = new Vector3(0f, 6.20f, 7.34f);
            trussObj.transform.localRotation = Quaternion.identity;

            // Twin forged ceiling hoist steel drop cables connecting truss hoist eye-shackles (X = +-2.25) to ceiling deck (Y = 7.20m)
            GameObject riggingRoot = new GameObject("ClubTrussCeilingRigging");
            riggingRoot.transform.SetParent(envParent, false);
            CreateBox(riggingRoot.transform, "HoistCableLeft", new Vector3(-2.25f, 6.70f, 7.34f), new Vector3(0.024f, 1.00f, 0.024f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(riggingRoot.transform, "HoistCableRight", new Vector3(2.25f, 6.70f, 7.34f), new Vector3(0.024f, 1.00f, 0.024f), mat.Gunmetal, Vector3.zero, false, false);
            CreateBox(riggingRoot.transform, "CeilingAnchorLeft", new Vector3(-2.25f, 7.17f, 7.34f), new Vector3(0.18f, 0.06f, 0.18f), mat.BezelDark, Vector3.zero, false, false);
            CreateBox(riggingRoot.transform, "CeilingAnchorRight", new Vector3(2.25f, 7.17f, 7.34f), new Vector3(0.18f, 0.06f, 0.18f), mat.BezelDark, Vector3.zero, false, false);

            // 2. Place flush 4m x 4m VRVideo_Dancefloor_Visualizer centered cleanly in front of stage (Z = 2.10..6.10, Y = 0..0.075m)
            GameObject floorPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
                VRVideoSetupWindow.PackagePrefabsDir + "/VRVideo_Dancefloor_Visualizer.prefab");
            GameObject dancefloorObj = floorPrefab != null
                ? (GameObject)PrefabUtility.InstantiatePrefab(floorPrefab)
                : VRVideoSetupWindow.CreateDancefloorVisualizerPrefabObject(VRVideoSetupWindow.PackagePrefabAssetsDir, false);
            dancefloorObj.name = "VRVideo_Dancefloor_Visualizer";
            dancefloorObj.transform.SetParent(rigParent, false);
            dancefloorObj.transform.localPosition = new Vector3(0f, 0f, 4.10f);
            dancefloorObj.transform.localRotation = Quaternion.identity;

            // 3. Wire VRVideoClubLightshowDriver to Dancefloor, PlayerCore & VisualizerDriver
            VRVideoClubLightshowDriver driver = trussObj.GetComponent<VRVideoClubLightshowDriver>();
            if (driver != null)
            {
                driver.core = core;
                driver.visualizerDriver = visDriver;
                VRVideoSetupWindow.AttachLightshowFixtureToDriver(dancefloorObj, driver);

                // 4. Build sleek interactive Club Lightshow DMX Console side stand right next to Control Deck (zero overlap!)
                BuildClubLightshowDmxConsoleStand(envParent, driver, mat);

                UdonSharpEditorUtility.CopyProxyToUdon(driver);
                EditorUtility.SetDirty(driver);

                Debug.Log("[VRVideoTestWorld] Wired Live Club Lightshow Zone: " +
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

        private static void BuildClubLightshowDmxConsoleStand(
            Transform envParent,
            VRVideoClubLightshowDriver driver,
            MaterialPalette mat)
        {
            // Seated on right-front side of Control Plaza (X=+2.12, Z=-0.70, Y=-20 deg) with generous clearance
            // from ExecutiveConsoleDesk (X=0, Z=-1.52), PortableRemoteSideTable (X=+2.25, Z=-2.50), and Dancefloor (Z=+2.10)
            GameObject stand = new GameObject("ClubLightshowDmxConsoleStand");
            stand.transform.SetParent(envParent, false);
            stand.transform.localPosition = new Vector3(2.12f, 0f, -0.70f);
            stand.transform.localRotation = Quaternion.Euler(0f, -20f, 0f);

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
                "CLUB LIGHTSHOW DMX CONSOLE  |  v2.5.0",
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
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoScreenManager.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoAudioLinkBridge.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoBackendBridge.cs",
                "Packages/com.vrvideo.player/Runtime/Core/VRVideoCinemaLightingHook.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoVisualizerDriver.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoAmbilightDriver.cs",
                "Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoClubLightshowDriver.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoUIController.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoSubtitleController.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoPortableRemote.cs",
                "Packages/com.vrvideo.player/Runtime/UI/VRVideoQrStand.cs"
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
            Transform envParent,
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
            labsRoot.transform.SetParent(envParent, false);

            // ---- POD A (Left Front): CREATOR INPUTS LAB + LIVE STANDALONE WALL REMOTE ----
            GameObject inputPod = new GameObject("CreatorInputsLabPod");
            inputPod.transform.SetParent(labsRoot.transform, false);
            inputPod.transform.localPosition = new Vector3(-6.80f, 0f, 3.40f);
            inputPod.transform.localRotation = Quaternion.Euler(0f, -38f, 0f);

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

            // ---- POD B (Right Front): CREATOR OUTPUTS LAB + LIVE EXTRA SCREEN & AMBILIGHT HARDWARE ----
            GameObject outputPod = new GameObject("CreatorOutputsLabPod");
            outputPod.transform.SetParent(labsRoot.transform, false);
            outputPod.transform.localPosition = new Vector3(6.80f, 0f, 3.40f);
            outputPod.transform.localRotation = Quaternion.Euler(0f, 38f, 0f);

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

            // ---- 3 Stage Hardware Output Callout Plaques ----
            CreateCompactBanner(
                labsRoot.transform,
                "StageOutputPlaque_AudioLink",
                new Vector3(-7.40f, 3.65f, 10.45f),
                Vector3.zero,
                new Vector2(2.10f, 0.34f),
                amber,
                "OUTPUT: AUDIOLINK + SPEAKERS",
                "VRVideoAudioLinkBridge -> audioLinkBehaviour & extraSpeakers[]",
                mat);

            CreateCompactBanner(
                labsRoot.transform,
                "StageOutputPlaque_VisualizerTower",
                new Vector3(-5.05f, 5.45f, 11.40f),
                Vector3.zero,
                new Vector2(1.70f, 0.30f),
                violet,
                "OUTPUT: VISUALIZER TOWER",
                "VRVideoScreenManager -> visualizerOnlyRenderers[]",
                mat);

            CreateCompactBanner(
                labsRoot.transform,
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
}
