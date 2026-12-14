using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoClubLightshowTests
    {
        [Fact]
        public void LightshowPresetConstantsClampAndLabelsMatchSpec()
        {
            Assert.Equal(0, VRVideoRules.LIGHTSHOW_AUTO);
            Assert.Equal(1, VRVideoRules.LIGHTSHOW_RAVE);
            Assert.Equal(2, VRVideoRules.LIGHTSHOW_LASER);
            Assert.Equal(3, VRVideoRules.LIGHTSHOW_CHILL);
            Assert.Equal(4, VRVideoRules.LIGHTSHOW_STROBE);
            Assert.Equal(5, VRVideoRules.LIGHTSHOW_OFF);
            Assert.Equal(6, VRVideoRules.LIGHTSHOW_PRESET_COUNT);

            Assert.Equal(VRVideoRules.LIGHTSHOW_AUTO, VRVideoRules.ClampLightshowPreset(-10));
            Assert.Equal(VRVideoRules.LIGHTSHOW_AUTO, VRVideoRules.ClampLightshowPreset(0));
            Assert.Equal(VRVideoRules.LIGHTSHOW_RAVE, VRVideoRules.ClampLightshowPreset(1));
            Assert.Equal(VRVideoRules.LIGHTSHOW_LASER, VRVideoRules.ClampLightshowPreset(2));
            Assert.Equal(VRVideoRules.LIGHTSHOW_CHILL, VRVideoRules.ClampLightshowPreset(3));
            Assert.Equal(VRVideoRules.LIGHTSHOW_STROBE, VRVideoRules.ClampLightshowPreset(4));
            Assert.Equal(VRVideoRules.LIGHTSHOW_OFF, VRVideoRules.ClampLightshowPreset(5));
            Assert.Equal(VRVideoRules.LIGHTSHOW_OFF, VRVideoRules.ClampLightshowPreset(99));

            Assert.Equal("Auto", VRVideoRules.GetLightshowPresetLabel(VRVideoRules.LIGHTSHOW_AUTO));
            Assert.Equal("Rave", VRVideoRules.GetLightshowPresetLabel(VRVideoRules.LIGHTSHOW_RAVE));
            Assert.Equal("Laser", VRVideoRules.GetLightshowPresetLabel(VRVideoRules.LIGHTSHOW_LASER));
            Assert.Equal("Chill", VRVideoRules.GetLightshowPresetLabel(VRVideoRules.LIGHTSHOW_CHILL));
            Assert.Equal("Strobe", VRVideoRules.GetLightshowPresetLabel(VRVideoRules.LIGHTSHOW_STROBE));
            Assert.Equal("Off", VRVideoRules.GetLightshowPresetLabel(VRVideoRules.LIGHTSHOW_OFF));
            Assert.Equal("Auto", VRVideoRules.GetLightshowPresetLabel(-3));
            Assert.Equal("Off", VRVideoRules.GetLightshowPresetLabel(42));
        }

        [Fact]
        public void ComputeLightshowTargetIntensityFollowsAllPresetAndMediaRules()
        {
            // OFF always returns 0 regardless of playback or media type
            Assert.Equal(0f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_OFF, true, VRVideoRules.MEDIA_AUDIO, 1.0f, 0.28f, 0.35f), 4);
            Assert.Equal(0f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_OFF, true, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, 0.35f), 4);
            Assert.Equal(0f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_OFF, false, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, 0.35f), 4);

            // AUTO: idle -> idleIntensity; playing audio -> audioClubIntensity; playing video/live -> cinemaVideoIntensity
            Assert.Equal(0.35f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, false, VRVideoRules.MEDIA_AUDIO, 1.0f, 0.28f, 0.35f), 4);
            Assert.Equal(1.00f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, true, VRVideoRules.MEDIA_AUDIO, 1.0f, 0.28f, 0.35f), 4);
            Assert.Equal(0.28f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, true, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, 0.35f), 4);
            Assert.Equal(0.28f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, true, VRVideoRules.MEDIA_LIVE, 1.0f, 0.28f, 0.35f), 4);

            // RAVE / LASER / STROBE: playing -> audioClubIntensity; idle -> max(idleIntensity, audioClubIntensity * 0.65f)
            int[] highEnergyPresets = new int[]
            {
                VRVideoRules.LIGHTSHOW_RAVE,
                VRVideoRules.LIGHTSHOW_LASER,
                VRVideoRules.LIGHTSHOW_STROBE
            };
            foreach (int preset in highEnergyPresets)
            {
                Assert.Equal(1.00f, VRVideoRules.ComputeLightshowTargetIntensity(preset, true, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, 0.35f), 4);
                Assert.Equal(1.00f, VRVideoRules.ComputeLightshowTargetIntensity(preset, true, VRVideoRules.MEDIA_AUDIO, 1.0f, 0.28f, 0.35f), 4);
                Assert.Equal(0.65f, VRVideoRules.ComputeLightshowTargetIntensity(preset, false, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, 0.35f), 4);
                Assert.Equal(0.80f, VRVideoRules.ComputeLightshowTargetIntensity(preset, false, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, 0.80f), 4);
            }

            // CHILL: clamp(audioClubIntensity * 0.55f, 0.25f, 0.65f)
            Assert.Equal(0.55f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_CHILL, true, VRVideoRules.MEDIA_AUDIO, 1.0f, 0.28f, 0.35f), 4);
            Assert.Equal(0.25f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_CHILL, false, VRVideoRules.MEDIA_VIDEO, 0.2f, 0.28f, 0.35f), 4);
            Assert.Equal(0.65f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_CHILL, true, VRVideoRules.MEDIA_VIDEO, 2.0f, 0.28f, 0.35f), 4);

            // NaN, Infinity, and negative values are sanitized safely
            Assert.Equal(0f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, true, VRVideoRules.MEDIA_AUDIO, float.NaN, 0.28f, 0.35f), 4);
            Assert.Equal(0f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, true, VRVideoRules.MEDIA_VIDEO, 1.0f, float.PositiveInfinity, 0.35f), 4);
            Assert.Equal(0f, VRVideoRules.ComputeLightshowTargetIntensity(VRVideoRules.LIGHTSHOW_AUTO, false, VRVideoRules.MEDIA_VIDEO, 1.0f, 0.28f, -1.5f), 4);
        }

        [Fact]
        public void ComputeMovingHeadPanTiltStaysWithinMechanicalLimitsAndDistinguishesPresets()
        {
            float[] phases = new float[] { 0f, 0.785398f, 1.570796f, 2.356194f };

            // OFF always parks cleanly at (0, 0)
            for (int t = 0; t < 10; t++)
            {
                foreach (float ph in phases)
                {
                    VRVideoRules.ComputeMovingHeadPanTilt(VRVideoRules.LIGHTSHOW_OFF, t * 1.7f, ph, out float panOff, out float tiltOff);
                    Assert.Equal(0f, panOff, 4);
                    Assert.Equal(0f, tiltOff, 4);
                }
            }

            // All patterns strictly stay within [-135, +135] pan and [-75, +75] tilt across wide time & phase range
            for (int pattern = 0; pattern < VRVideoRules.LIGHTSHOW_PRESET_COUNT; pattern++)
            {
                for (int step = 0; step < 60; step++)
                {
                    float timeSec = step * 0.43f;
                    foreach (float ph in phases)
                    {
                        VRVideoRules.ComputeMovingHeadPanTilt(pattern, timeSec, ph, out float pan, out float tilt);
                        Assert.False(float.IsNaN(pan) || float.IsInfinity(pan));
                        Assert.False(float.IsNaN(tilt) || float.IsInfinity(tilt));
                        Assert.InRange(pan, -135f, 135f);
                        Assert.InRange(tilt, -75f, 75f);
                    }
                }
            }

            // Deterministic output for identical inputs
            VRVideoRules.ComputeMovingHeadPanTilt(VRVideoRules.LIGHTSHOW_RAVE, 12.34f, 0.785f, out float p1, out float t1);
            VRVideoRules.ComputeMovingHeadPanTilt(VRVideoRules.LIGHTSHOW_RAVE, 12.34f, 0.785f, out float p2, out float t2);
            Assert.Equal(p1, p2, 5);
            Assert.Equal(t1, t2, 5);

            // Phase offset creates spatial spread between fixtures
            VRVideoRules.ComputeMovingHeadPanTilt(VRVideoRules.LIGHTSHOW_AUTO, 4.2f, 0f, out float pPhase0, out float tPhase0);
            VRVideoRules.ComputeMovingHeadPanTilt(VRVideoRules.LIGHTSHOW_AUTO, 4.2f, 1.57f, out float pPhase1, out float tPhase1);
            Assert.True(Math.Abs(pPhase0 - pPhase1) > 1.0f || Math.Abs(tPhase0 - tPhase1) > 1.0f);

            // Active presets produce distinct trajectories from each other
            float[] samplePans = new float[5];
            float[] sampleTilts = new float[5];
            for (int preset = 0; preset < 5; preset++)
            {
                VRVideoRules.ComputeMovingHeadPanTilt(preset, 3.7f, 0.5f, out samplePans[preset], out sampleTilts[preset]);
            }
            for (int a = 0; a < 5; a++)
            {
                for (int b = a + 1; b < 5; b++)
                {
                    Assert.True(
                        Math.Abs(samplePans[a] - samplePans[b]) > 0.5f ||
                        Math.Abs(sampleTilts[a] - sampleTilts[b]) > 0.5f,
                        "Expected distinct kinematics between presets " + a + " and " + b);
                }
            }

            // NaN / Infinity safety
            VRVideoRules.ComputeMovingHeadPanTilt(VRVideoRules.LIGHTSHOW_LASER, float.NaN, float.PositiveInfinity, out float safePan, out float safeTilt);
            Assert.False(float.IsNaN(safePan) || float.IsInfinity(safePan));
            Assert.False(float.IsNaN(safeTilt) || float.IsInfinity(safeTilt));
            Assert.InRange(safePan, -135f, 135f);
            Assert.InRange(safeTilt, -75f, 75f);
        }

        [Fact]
        public void ClubLightshowDriverAndVisualizerHookPassUdonSharpAndContractChecks()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string visDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Visualizer");
            string driverPath = Path.Combine(visDir, "VRVideoClubLightshowDriver.cs");
            string visDriverPath = Path.Combine(visDir, "VRVideoVisualizerDriver.cs");

            Assert.True(File.Exists(driverPath), "Missing VRVideoClubLightshowDriver.cs");
            Assert.True(File.Exists(driverPath + ".meta"), "Missing VRVideoClubLightshowDriver.cs.meta");
            Assert.True(File.Exists(visDriverPath), "Missing VRVideoVisualizerDriver.cs");

            string driverSrc = File.ReadAllText(driverPath);
            string visSrc = File.ReadAllText(visDriverPath);

            // Pure ASCII + UdonSharp safety (no Shader.PropertyToID, no synced comfort state)
            Assert.False(Regex.IsMatch(driverSrc, @"[^\x00-\x7F]"), "VRVideoClubLightshowDriver.cs must stay pure ASCII");
            Assert.False(Regex.IsMatch(visSrc, @"[^\x00-\x7F]"), "VRVideoVisualizerDriver.cs must stay pure ASCII");
            Assert.False(Regex.IsMatch(driverSrc, @"(?<![A-Za-z0-9_])Shader\.PropertyToID\("), "Must use VRCShader.PropertyToID");

            // Sync mode & synced preset only (local comfort MUST stay unsynced)
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]", driverSrc);
            Assert.Contains("[UdonSynced] private int _syncedPreset = VRVideoRules.LIGHTSHOW_AUTO;", driverSrc);
            Assert.Contains("private bool _localStrobeSafe = false;", driverSrc);
            Assert.DoesNotContain("[UdonSynced] private bool _localStrobeSafe", driverSrc);
            Assert.DoesNotContain("[UdonSynced] private int _localBrightnessStep", driverSrc);

            // Required public serialized fields for Setup Wizard & Test World Builder wiring
            string[] expectedFields = new string[]
            {
                "public VRVideoPlayerCore core;",
                "public VRVideoVisualizerDriver visualizerDriver;",
                "public Transform[] movingHeadYokes;",
                "public Transform[] movingHeadHeads;",
                "public float[] movingHeadPhases;",
                "public Renderer[] beamRenderers;",
                "public Renderer[] laserRenderers;",
                "public Renderer[] ledBarRenderers;",
                "public Renderer[] dancefloorRenderers;",
                "public Renderer[] fixtureLensRenderers;",
                "public Text presetStatusLabel;",
                "public Text strobeSafeLabel;",
                "public Text brightnessLabel;",
                "public float audioClubIntensity = 1.0f;",
                "public float cinemaVideoIntensity = 0.28f;",
                "public float idleIntensity = 0.35f;",
                "public Color colorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);",
                "public Color colorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);",
                "public float baseSpeed = 1.0f;"
            };
            foreach (string field in expectedFields)
            {
                Assert.Contains(field, driverSrc);
            }

            // Required Creator Event-API & UI / Trigger methods
            string[] expectedMethods = new string[]
            {
                "public void OnVRVideoTrackStarted()",
                "public void OnVRVideoPlaybackStateChanged()",
                "public void OnVRVideoAudioModeChanged()",
                "public void OnVRVideoEventSyncChanged()",
                "public void CyclePreset()",
                "public void SetPresetAuto()",
                "public void SetPresetRave()",
                "public void SetPresetLaser()",
                "public void SetPresetChill()",
                "public void SetPresetStrobe()",
                "public void SetPresetOff()",
                "public void ToggleStrobeSafe()",
                "public void CycleLocalBrightness()",
                "public void RefreshLighting()"
            };
            foreach (string method in expectedMethods)
            {
                Assert.Contains(method, driverSrc);
            }

            // Platform-aware kinematics cadence (60 Hz PC / 30 Hz Quest) + unified VRCShader properties
            Assert.Contains("#if UNITY_ANDROID", driverSrc);
            Assert.Contains("0.0333f", driverSrc);
            Assert.Contains("0.0166f", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_ClubIntensity\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_ClubMode\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_StrobeSafe\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_PhaseOffset\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_ColorA\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_ColorB\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_VRV_Speed\")", driverSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_EmissionColor\")", driverSrc);
            Assert.Contains("visualizerDriver.forceStandaloneSpectrum =", driverSrc);

            // VRVideoVisualizerDriver standalone fallback hook
            Assert.Contains("[HideInInspector]", visSrc);
            Assert.Contains("public bool forceStandaloneSpectrum = false;", visSrc);
            Assert.Contains("if (!visActive && !forceStandaloneSpectrum)", visSrc);
            Assert.Contains("audioLinkBridge.HasActiveAudioLink()", visSrc);
        }

        [Fact]
        public void ClubLightshowShadersPassSinglePassStereoAudioLinkFallbackAndQuestSafetyChecks()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string shadersDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders");

            var specs = new (string FileName, string ShaderName, bool IsTransparentAdditive)[]
            {
                ("VRVideoClubLightBeam.shader", "VRVideo/ClubLightBeam", true),
                ("VRVideoClubLaserFan.shader", "VRVideo/ClubLaserFan", true),
                ("VRVideoClubLedPixelBar.shader", "VRVideo/ClubLedPixelBar", false),
                ("VRVideoClubDancefloor.shader", "VRVideo/ClubDancefloor", false)
            };

            string[] requiredStereoMacros = new string[]
            {
                "#pragma target 3.0",
                "UNITY_INITIALIZE_OUTPUT(v2f, o);",
                "UNITY_VERTEX_INPUT_INSTANCE_ID",
                "UNITY_VERTEX_OUTPUT_STEREO",
                "UNITY_SETUP_INSTANCE_ID(v);",
                "UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);",
                "UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);"
            };

            string[] requiredUnifiedProps = new string[]
            {
                "_VRV_ClubIntensity (\"Club Intensity\", Range(0, 2)) = 0.85",
                "_VRV_ClubMode (\"Club Mode\", Float) = 0",
                "_VRV_StrobeSafe (\"Strobe Safe Comfort\", Range(0, 1)) = 0",
                "_VRV_PhaseOffset (\"Fixture Phase Offset\", Float) = 0",
                "_VRV_ColorA (\"Primary Color\", Color) = (0.0, 0.90, 1.0, 1.0)",
                "_VRV_ColorB (\"Secondary Color\", Color) = (1.0, 0.12, 0.68, 1.0)",
                "_VRV_Speed (\"Animation Speed\", Range(0.1, 4.0)) = 1.0"
            };

            foreach (var spec in specs)
            {
                string path = Path.Combine(shadersDir, spec.FileName);
                Assert.True(File.Exists(path), "Missing club lightshow shader: " + path);
                Assert.True(File.Exists(path + ".meta"), "Missing club lightshow shader meta: " + path + ".meta");

                string src = File.ReadAllText(path);
                Assert.False(Regex.IsMatch(src, @"[^\x00-\x7F]"), "Shader must remain pure ASCII: " + spec.FileName);
                Assert.Contains("Shader \"" + spec.ShaderName + "\"", src);

                foreach (string macro in requiredStereoMacros)
                {
                    Assert.Contains(macro, src);
                }

                foreach (string prop in requiredUnifiedProps)
                {
                    Assert.Contains(prop, src);
                }

                // AudioLink first + seamless standalone Udon fallback, zero hard AudioLink include
                Assert.Contains("sampler2D _AudioTexture;", src);
                Assert.Contains("_AudioTexture_TexelSize.z >= 16.0", src);
                Assert.Contains("tex2Dlod(_AudioTexture,", src);
                Assert.Contains("_UdonVRVBands", src);
                Assert.Contains("_UdonVRVSpectrum", src);
                Assert.Contains("_UdonVRVHasLocalAudio > 0.5", src);
                Assert.Contains("intensity <= 0.001", src);
                Assert.DoesNotContain("Packages/com.llealloo.audiolink", src);

                if (spec.IsTransparentAdditive)
                {
                    Assert.Contains("\"Queue\"=\"Transparent\"", src);
                    Assert.Contains("\"RenderType\"=\"Transparent\"", src);
                    Assert.Contains("\"IgnoreProjector\"=\"True\"", src);
                    Assert.Contains("Blend One One", src);
                    Assert.Contains("ZWrite Off", src);
                    Assert.Contains("Cull Off", src);
                    Assert.Contains("Fallback Off", src);
                }
                else
                {
                    Assert.Contains("\"Queue\"=\"Geometry\"", src);
                    Assert.Contains("\"RenderType\"=\"Opaque\"", src);
                }
            }
        }

        [Fact]
        public void NewShaderAndDriverMetaFilesHaveValidHeadersAndUniqueGuidsAcrossPackage()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages");
            string runtimeDir = Path.Combine(pkgRoot, "com.vrvideo.player", "Runtime");

            string[] shaderMetas = new string[]
            {
                Path.Combine(runtimeDir, "Shaders", "VRVideoClubLightBeam.shader.meta"),
                Path.Combine(runtimeDir, "Shaders", "VRVideoClubLaserFan.shader.meta"),
                Path.Combine(runtimeDir, "Shaders", "VRVideoClubLedPixelBar.shader.meta"),
                Path.Combine(runtimeDir, "Shaders", "VRVideoClubDancefloor.shader.meta")
            };

            foreach (string metaPath in shaderMetas)
            {
                Assert.True(File.Exists(metaPath), "Missing shader meta: " + metaPath);
                string yaml = File.ReadAllText(metaPath);
                Assert.Contains("fileFormatVersion: 2", yaml);
                Assert.Contains("ShaderImporter:", yaml);
                Assert.Matches(@"(?m)^guid:\s*[0-9a-f]{32}\s*$", yaml);
            }

            string driverMeta = Path.Combine(runtimeDir, "Visualizer", "VRVideoClubLightshowDriver.cs.meta");
            Assert.True(File.Exists(driverMeta), "Missing driver meta: " + driverMeta);
            string driverYaml = File.ReadAllText(driverMeta);
            Assert.Contains("fileFormatVersion: 2", driverYaml);
            Assert.Contains("MonoImporter:", driverYaml);
            Assert.Matches(@"(?m)^guid:\s*[0-9a-f]{32}\s*$", driverYaml);

            // Verify 100% unique GUIDs across ALL .meta files in packages/
            var seenGuids = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            string[] allMetas = Directory.GetFiles(pkgRoot, "*.meta", SearchOption.AllDirectories);
            Assert.NotEmpty(allMetas);

            foreach (string meta in allMetas)
            {
                string content = File.ReadAllText(meta);
                Match m = Regex.Match(content, @"(?m)^guid:\s*([0-9a-fA-F]{32})\s*$");
                Assert.True(m.Success, "Meta file missing valid 32-hex GUID: " + meta);
                string guid = m.Groups[1].Value.ToLowerInvariant();
                Assert.False(
                    seenGuids.ContainsKey(guid),
                    "Duplicate GUID " + guid + " found in " + meta + " (already used by " + (seenGuids.ContainsKey(guid) ? seenGuids[guid] : "") + ")");
                seenGuids[guid] = meta;
            }
        }
    }
}
