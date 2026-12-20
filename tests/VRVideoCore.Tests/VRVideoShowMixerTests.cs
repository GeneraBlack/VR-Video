using System;
using System.IO;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoShowMixerTests
    {
        [Fact]
        public void ShowFixtureBitmaskConstantsClampAndLayerChecksMatchSpec()
        {
            Assert.Equal(1, VRVideoRules.FIXTURE_MOVING_HEADS);
            Assert.Equal(2, VRVideoRules.FIXTURE_BEAMS);
            Assert.Equal(4, VRVideoRules.FIXTURE_LASERS);
            Assert.Equal(8, VRVideoRules.FIXTURE_LED_BARS);
            Assert.Equal(16, VRVideoRules.FIXTURE_DANCEFLOOR);
            Assert.Equal(31, VRVideoRules.FIXTURE_ALL);

            Assert.Equal(0, VRVideoRules.ClampFixtureMask(-5));
            Assert.Equal(0, VRVideoRules.ClampFixtureMask(0));
            Assert.Equal(19, VRVideoRules.ClampFixtureMask(19));
            Assert.Equal(31, VRVideoRules.ClampFixtureMask(31));
            Assert.Equal(31, VRVideoRules.ClampFixtureMask(255));

            int combined = VRVideoRules.FIXTURE_MOVING_HEADS | VRVideoRules.FIXTURE_LASERS | VRVideoRules.FIXTURE_DANCEFLOOR;
            Assert.True(VRVideoRules.HasFixtureLayer(combined, VRVideoRules.FIXTURE_MOVING_HEADS));
            Assert.False(VRVideoRules.HasFixtureLayer(combined, VRVideoRules.FIXTURE_BEAMS));
            Assert.True(VRVideoRules.HasFixtureLayer(combined, VRVideoRules.FIXTURE_LASERS));
            Assert.False(VRVideoRules.HasFixtureLayer(combined, VRVideoRules.FIXTURE_LED_BARS));
            Assert.True(VRVideoRules.HasFixtureLayer(combined, VRVideoRules.FIXTURE_DANCEFLOOR));

            Assert.False(VRVideoRules.HasFixtureLayer(0, VRVideoRules.FIXTURE_MOVING_HEADS));
            Assert.False(VRVideoRules.HasFixtureLayer(-1, VRVideoRules.FIXTURE_ALL));
            Assert.False(VRVideoRules.HasFixtureLayer(VRVideoRules.FIXTURE_ALL, 0));
            Assert.False(VRVideoRules.HasFixtureLayer(VRVideoRules.FIXTURE_ALL, -2));
        }

        [Fact]
        public void ShowClampingHelpersHandleBoundsAndInvalidFloats()
        {
            Assert.Equal(0f, VRVideoRules.ClampShowBpm(0f), 4);
            Assert.Equal(0f, VRVideoRules.ClampShowBpm(-15f), 4);
            Assert.Equal(40f, VRVideoRules.ClampShowBpm(25f), 4);
            Assert.Equal(40f, VRVideoRules.ClampShowBpm(40f), 4);
            Assert.Equal(128f, VRVideoRules.ClampShowBpm(128f), 4);
            Assert.Equal(220f, VRVideoRules.ClampShowBpm(220f), 4);
            Assert.Equal(220f, VRVideoRules.ClampShowBpm(300f), 4);
            Assert.Equal(0f, VRVideoRules.ClampShowBpm(float.NaN), 4);
            Assert.Equal(0f, VRVideoRules.ClampShowBpm(float.PositiveInfinity), 4);

            Assert.Equal(0f, VRVideoRules.ClampFadeSeconds(-2f), 4);
            Assert.Equal(0f, VRVideoRules.ClampFadeSeconds(0f), 4);
            Assert.Equal(2.5f, VRVideoRules.ClampFadeSeconds(2.5f), 4);
            Assert.Equal(8f, VRVideoRules.ClampFadeSeconds(8f), 4);
            Assert.Equal(8f, VRVideoRules.ClampFadeSeconds(20f), 4);
            Assert.Equal(0f, VRVideoRules.ClampFadeSeconds(float.NaN), 4);

            Assert.Equal(0f, VRVideoRules.ClampLightIntensity(-1f), 4);
            Assert.Equal(0f, VRVideoRules.ClampLightIntensity(0f), 4);
            Assert.Equal(1.35f, VRVideoRules.ClampLightIntensity(1.35f), 4);
            Assert.Equal(2f, VRVideoRules.ClampLightIntensity(2f), 4);
            Assert.Equal(2f, VRVideoRules.ClampLightIntensity(9f), 4);
            Assert.Equal(0f, VRVideoRules.ClampLightIntensity(float.NaN), 4);

            Assert.Equal(0.25f, VRVideoRules.ClampLightSpeed(0.01f), 4);
            Assert.Equal(0.25f, VRVideoRules.ClampLightSpeed(0.25f), 4);
            Assert.Equal(1.75f, VRVideoRules.ClampLightSpeed(1.75f), 4);
            Assert.Equal(3.0f, VRVideoRules.ClampLightSpeed(3.0f), 4);
            Assert.Equal(3.0f, VRVideoRules.ClampLightSpeed(10.0f), 4);
            Assert.Equal(1.0f, VRVideoRules.ClampLightSpeed(float.NaN), 4);

            Assert.Equal(0.1f, VRVideoRules.ClampScreenDimmer(0.0f), 4);
            Assert.Equal(0.1f, VRVideoRules.ClampScreenDimmer(0.1f), 4);
            Assert.Equal(0.85f, VRVideoRules.ClampScreenDimmer(0.85f), 4);
            Assert.Equal(1.5f, VRVideoRules.ClampScreenDimmer(1.5f), 4);
            Assert.Equal(1.5f, VRVideoRules.ClampScreenDimmer(3.0f), 4);
            Assert.Equal(1.0f, VRVideoRules.ClampScreenDimmer(float.NaN), 4);
        }

        [Fact]
        public void ComputeBpmBeatPhaseProducesDeterministicSawtoothCycle()
        {
            Assert.Equal(0f, VRVideoRules.ComputeBpmBeatPhase(10.0, 0f), 4);
            Assert.Equal(0f, VRVideoRules.ComputeBpmBeatPhase(double.NaN, 120f), 4);
            Assert.Equal(0f, VRVideoRules.ComputeBpmBeatPhase(10.0, float.NaN), 4);

            // 120 BPM = 2 beats/sec -> 0.5s per beat
            Assert.Equal(0.00f, VRVideoRules.ComputeBpmBeatPhase(0.000, 120f), 4);
            Assert.Equal(0.25f, VRVideoRules.ComputeBpmBeatPhase(0.125, 120f), 4);
            Assert.Equal(0.50f, VRVideoRules.ComputeBpmBeatPhase(0.250, 120f), 4);
            Assert.Equal(0.75f, VRVideoRules.ComputeBpmBeatPhase(0.375, 120f), 4);
            Assert.Equal(0.00f, VRVideoRules.ComputeBpmBeatPhase(0.500, 120f), 4);
            Assert.Equal(0.50f, VRVideoRules.ComputeBpmBeatPhase(100.250, 120f), 4);

            // Clamped BPM values still stay strictly within [0, 1)
            for (int step = 0; step < 50; step++)
            {
                float pLow = VRVideoRules.ComputeBpmBeatPhase(step * 0.13, 15f);
                float pHigh = VRVideoRules.ComputeBpmBeatPhase(step * 0.07, 400f);
                Assert.InRange(pLow, 0f, 0.999999f);
                Assert.InRange(pHigh, 0f, 0.999999f);
            }
        }

        [Fact]
        public void FormatCountdownTextFormatsRemainingTimeAndHandlesExpired()
        {
            Assert.Equal("", VRVideoRules.FormatCountdownText("Main Set", 0.0, 1700000000.0));
            Assert.Equal("", VRVideoRules.FormatCountdownText("Main Set", 1700000000.0, 1700000000.0));
            Assert.Equal("", VRVideoRules.FormatCountdownText("Main Set", 1699999990.0, 1700000000.0));
            Assert.Equal("", VRVideoRules.FormatCountdownText("Main Set", double.NaN, 1700000000.0));

            Assert.Equal("Main Set: 02:45", VRVideoRules.FormatCountdownText("Main Set", 1700000165.0, 1700000000.0));
            Assert.Equal("COUNTDOWN: 01:05", VRVideoRules.FormatCountdownText("", 1700000065.0, 1700000000.0));
            Assert.Equal("Doors: 1:01:01", VRVideoRules.FormatCountdownText("Doors", 1700003661.0, 1700000000.0));
        }

        [Fact]
        public void ScreenVisualizerShaderExposesDualDeckCrossfadeAndCurtainProperties()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string shaderPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders", "VRVideoScreenVisualizer.shader");
            string shader = File.ReadAllText(shaderPath);

            Assert.False(Regex.IsMatch(shader, @"[^\x00-\x7F]"), "VRVideoScreenVisualizer.shader must stay pure ASCII");
            Assert.Contains("_SecondaryTex (\"Secondary Deck Video Texture\", 2D) = \"black\" {}", shader);
            Assert.Contains("[Toggle] _SecondaryIsAVPro (\"Secondary AVPro Active\", Float) = 0", shader);
            Assert.Contains("_SecondaryTexST (\"Secondary Texture ST\", Vector) = (1, 1, 0, 0)", shader);
            Assert.Contains("_CrossfadeMix (\"Deck A to B Mix\", Range(0, 1)) = 0", shader);
            Assert.Contains("_CurtainMix (\"Curtain Poster Overlay\", Range(0, 1)) = 0", shader);

            Assert.Contains("UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);", shader);
            Assert.Contains("if (crossfadeMix > 0.001)", shader);
            Assert.Contains("tex2D(_SecondaryTex,", shader);
            Assert.Contains("lerp(colA, colB, (half)crossfadeMix)", shader);
            Assert.Contains("if (curtainMix > 0.001)", shader);
            Assert.Contains("curtainPosterCol", shader);
        }

        [Fact]
        public void UnityShowMixerAndDualDeckContractsAreWiredAndPureAscii()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string runtimeDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime");

            string remoteClient = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoRemoteClient.cs"));
            string screenMgr = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoScreenManager.cs"));
            string audioBridge = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoAudioLinkBridge.cs"));
            string playerCore = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoPlayerCore.cs"));
            string lightshow = File.ReadAllText(Path.Combine(runtimeDir, "Visualizer", "VRVideoClubLightshowDriver.cs"));
            string subtitleCtrl = File.ReadAllText(Path.Combine(runtimeDir, "UI", "VRVideoSubtitleController.cs"));

            // 1. VRVideoRemoteClient additive fields & resets
            string[] remoteFields = new string[]
            {
                "cueSeq", "fadeSeconds", "lightIntensity", "lightSpeed", "showBpm",
                "fixtureMask", "blackoutActive", "curtainActive", "screenBrightness",
                "audioDucking", "countdownTitle", "countdownUntilUnix", "nextSlot",
                "programMixerEnabled"
            };
            foreach (string key in remoteFields)
            {
                Assert.Contains("\"" + key + "\"", remoteClient);
            }
            Assert.Contains("public int roomStateCueSeq = 0;", remoteClient);
            Assert.Contains("public int roomStateFixtureMask = VRVideoRules.FIXTURE_ALL;", remoteClient);
            Assert.Contains("public int roomStateNextSlot = -1;", remoteClient);
            Assert.Contains("public bool roomStateProgramMixerEnabled = false;", remoteClient);

            // 2. VRVideoScreenManager crossfade, curtain, dimmer & MPB properties
            Assert.Contains("public void SetCurtainActive(bool active, float fadeSeconds = 0.6f)", screenMgr);
            Assert.Contains("public void SetShowBrightnessMultiplier(float mult)", screenMgr);
            Assert.Contains("public void SetSecondaryDeckTexture(Texture tex, bool isAvPro, Vector4 st)", screenMgr);
            Assert.Contains("public void BeginDeckCrossfade(float targetMix, float durationSeconds)", screenMgr);
            Assert.Contains("public float GetCrossfadeMix()", screenMgr);
            Assert.Contains("VRCShader.PropertyToID(\"_SecondaryTex\")", screenMgr);
            Assert.Contains("VRCShader.PropertyToID(\"_SecondaryIsAVPro\")", screenMgr);
            Assert.Contains("VRCShader.PropertyToID(\"_SecondaryTexST\")", screenMgr);
            Assert.Contains("VRCShader.PropertyToID(\"_CrossfadeMix\")", screenMgr);
            Assert.Contains("VRCShader.PropertyToID(\"_CurtainMix\")", screenMgr);

            // 3. VRVideoAudioLinkBridge ducking (-12 dB = 0.25f) & Dual-Deck B AVPro/UnityAudio crossfade
            Assert.Contains("public AudioSource audioSourceDeckB;", audioBridge);
            Assert.Contains("public AudioSource avProAudioSourceDeckB;", audioBridge);
            Assert.Contains("public void SetDeckBackends(int deckABackend, int deckBBackend)", audioBridge);
            Assert.Contains("public void SetActiveDeckAndBackend(int deckIndex, int backendId)", audioBridge);
            Assert.Contains("public int GetActiveDeckIndex()", audioBridge);
            Assert.Contains("_lastSyncedAudioSource", audioBridge);
            Assert.Contains("public void SetHostDucking(bool active)", audioBridge);
            Assert.Contains("public void SetCrossfadeMix(float mix)", audioBridge);
            Assert.Contains("0.25f", audioBridge);
            Assert.Contains("audioSourceDeckB != null || avProAudioSourceDeckB != null", audioBridge);

            // 4. VRVideoPlayerCore dual-deck Inspector refs, Curtain-Bridge & show forwarding
            Assert.Contains("public VRCAVProVideoPlayer avProPlayerB;", playerCore);
            Assert.Contains("public VRCUnityVideoPlayer unityVideoPlayerB;", playerCore);
            Assert.Contains("public Renderer avProTextureProviderB;", playerCore);
            Assert.Contains("public RenderTexture unityRenderTextureB;", playerCore);
            Assert.Contains("public bool allowDualDeckCrossfade = true;", playerCore);
            Assert.Contains("public bool allowDualDeckOnAndroid = false;", playerCore);
            Assert.Contains("private int _deckABackend", playerCore);
            Assert.Contains("private int _deckBBackend", playerCore);
            Assert.Contains("!_crossfadeTransitionActive", playerCore);
            Assert.Contains("audioLinkBridge.SetDeckBackends(", playerCore);
            Assert.Contains("audioLinkBridge.SetActiveDeckAndBackend(", playerCore);
            Assert.Contains("screenManager.SetCurtainActive(true", playerCore);
            Assert.Contains("audioLinkBridge.SetHostDucking(", playerCore);
            Assert.Contains("subtitleController.SetEventCountdown(", playerCore);
            Assert.Contains("lightshowDriver.ApplyRemoteShowState(", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoShowCueChanged\")", playerCore);

            // 5b. VRVideoVenueThemeDriver pushes live show colors via SetShowColors
            string venueDriver = File.ReadAllText(Path.Combine(runtimeDir, "Visualizer", "VRVideoVenueThemeDriver.cs"));
            Assert.Contains("lightshowDriver.SetShowColors(colA, colB);", venueDriver);

            // 5. VRVideoClubLightshowDriver smooth show interpolation, BPM sync & in-world DMX controls
            Assert.Contains("public void ApplyRemoteShowState(", lightshow);
            Assert.Contains("public void OnVRVideoShowCueChanged()", lightshow);
            Assert.Contains("public void ToggleInstantBlackout()", lightshow);
            Assert.Contains("public void TriggerInWorldBlinderBurst()", lightshow);
            Assert.Contains("[UdonSynced] private bool _syncedInstantBlackout = false;", lightshow);
            Assert.Contains("[UdonSynced] private int _syncedBlinderSeq = 0;", lightshow);
            Assert.Contains("VRVideoRules.ComputeBpmBeatPhase(Networking.GetServerTimeInSeconds(), _showBpm)", lightshow);
            Assert.Matches(@"ApplyLocalBlinderBurst\(\)[\s\S]*?_localStrobeSafe[\s\S]*?_localBrightnessStep", lightshow);

            // 6. VRVideoSubtitleController 1Hz local countdown ticker
            Assert.Contains("public void SetEventCountdown(double untilUnix, string title, double serverNowUnix)", subtitleCtrl);
            Assert.Contains("VRVideoRules.FormatCountdownText(", subtitleCtrl);

            // 7. Pure ASCII across all modified files
            string[] sources = new string[] { remoteClient, screenMgr, audioBridge, playerCore, lightshow, subtitleCtrl };
            foreach (string src in sources)
            {
                Assert.DoesNotMatch(@"[^\x00-\x7F]", src);
            }
        }
    }
}
