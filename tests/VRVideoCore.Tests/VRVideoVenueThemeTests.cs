using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoVenueThemeTests
    {
        [Fact]
        public void BrandingAtlasAndVenueModeConstantsMatchSpec()
        {
            Assert.Equal(0, VRVideoRules.BRANDING_LAYOUT_SINGLE);
            Assert.Equal(1, VRVideoRules.BRANDING_LAYOUT_ATLAS_2048);

            Assert.Equal(0, VRVideoRules.BRANDING_SLOT_LOGO);
            Assert.Equal(1, VRVideoRules.BRANDING_SLOT_POSTER);
            Assert.Equal(2, VRVideoRules.BRANDING_SLOT_BANNER);
            Assert.Equal(3, VRVideoRules.BRANDING_SLOT_FULL);

            Assert.Equal(0, VRVideoRules.VENUE_MODE_DEFAULT);
            Assert.Equal(1, VRVideoRules.VENUE_MODE_CLUB);
            Assert.Equal(2, VRVideoRules.VENUE_MODE_BAR);
            Assert.Equal(3, VRVideoRules.VENUE_MODE_CINEMA);
            Assert.Equal(4, VRVideoRules.VENUE_MODE_KARAOKE);
            Assert.Equal(5, VRVideoRules.VENUE_MODE_PANEL);
            Assert.Equal(6, VRVideoRules.VENUE_MODE_EXPO);
            Assert.Equal(7, VRVideoRules.VENUE_MODE_COUNT);
        }

        [Theory]
        [InlineData("atlas2048", VRVideoRules.BRANDING_LAYOUT_ATLAS_2048)]
        [InlineData("  ATLAS2048  ", VRVideoRules.BRANDING_LAYOUT_ATLAS_2048)]
        [InlineData("single", VRVideoRules.BRANDING_LAYOUT_SINGLE)]
        [InlineData("", VRVideoRules.BRANDING_LAYOUT_SINGLE)]
        [InlineData(null, VRVideoRules.BRANDING_LAYOUT_SINGLE)]
        [InlineData("unknown", VRVideoRules.BRANDING_LAYOUT_SINGLE)]
        public void ParseBrandingLayoutHandlesAllInputsSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseBrandingLayout(raw));
        }

        [Theory]
        [InlineData("default", VRVideoRules.VENUE_MODE_DEFAULT)]
        [InlineData("club", VRVideoRules.VENUE_MODE_CLUB)]
        [InlineData("  CLUB  ", VRVideoRules.VENUE_MODE_CLUB)]
        [InlineData("Bar", VRVideoRules.VENUE_MODE_BAR)]
        [InlineData("CINEMA", VRVideoRules.VENUE_MODE_CINEMA)]
        [InlineData("karaoke", VRVideoRules.VENUE_MODE_KARAOKE)]
        [InlineData("Panel", VRVideoRules.VENUE_MODE_PANEL)]
        [InlineData("expo", VRVideoRules.VENUE_MODE_EXPO)]
        [InlineData("", VRVideoRules.VENUE_MODE_DEFAULT)]
        [InlineData(null, VRVideoRules.VENUE_MODE_DEFAULT)]
        [InlineData("stage", VRVideoRules.VENUE_MODE_DEFAULT)]
        public void ParseVenueModeHandlesCaseWhitespaceAndUnknownSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseVenueMode(raw));
        }

        [Fact]
        public void ClampVenueModeAndLabelsCoverAllModes()
        {
            Assert.Equal(VRVideoRules.VENUE_MODE_DEFAULT, VRVideoRules.ClampVenueMode(-10));
            Assert.Equal(VRVideoRules.VENUE_MODE_EXPO, VRVideoRules.ClampVenueMode(99));

            string[] expectedLabels = new string[]
            {
                "Default", "Club", "Bar", "Cinema", "Karaoke", "Panel", "Expo"
            };
            for (int mode = 0; mode < VRVideoRules.VENUE_MODE_COUNT; mode++)
            {
                Assert.Equal(mode, VRVideoRules.ClampVenueMode(mode));
                Assert.Equal(expectedLabels[mode], VRVideoRules.GetVenueModeLabel(mode));
            }
            Assert.Equal("Default", VRVideoRules.GetVenueModeLabel(-1));
            Assert.Equal("Default", VRVideoRules.GetVenueModeLabel(42));
        }

        [Fact]
        public void TryParseHexColor6ParsesValidColorsAndRejectsInvalidWithoutThrowing()
        {
            Assert.True(VRVideoRules.TryParseHexColor6("#00E5FF", out float r1, out float g1, out float b1));
            Assert.Equal(0.0f, r1, 4);
            Assert.Equal(229f / 255f, g1, 4);
            Assert.Equal(1.0f, b1, 4);

            Assert.True(VRVideoRules.TryParseHexColor6(" #ff1fad ", out float r2, out float g2, out float b2));
            Assert.Equal(1.0f, r2, 4);
            Assert.Equal(31f / 255f, g2, 4);
            Assert.Equal(173f / 255f, b2, 4);

            string[] invalidInputs = new string[]
            {
                null,
                "",
                "   ",
                "00E5FF",
                "#12345",
                "#1234567",
                "#GGGGGG",
                "#12 345",
                "#FFF"
            };
            foreach (string bad in invalidInputs)
            {
                Assert.False(VRVideoRules.TryParseHexColor6(bad, out float br, out float bg, out float bb));
                Assert.Equal(0f, br, 4);
                Assert.Equal(0f, bg, 4);
                Assert.Equal(0f, bb, 4);
            }
        }

        [Fact]
        public void GetBrandingSlotUvRectMatchesUnityBottomLeftUvAndAtlas2048Regions()
        {
            // Single layout always returns full (1, 1, 0, 0) regardless of slot
            for (int slot = 0; slot <= 3; slot++)
            {
                VRVideoRules.GetBrandingSlotUvRect(VRVideoRules.BRANDING_LAYOUT_SINGLE, slot, out float sx, out float sy, out float ox, out float oy);
                Assert.Equal(1f, sx, 4);
                Assert.Equal(1f, sy, 4);
                Assert.Equal(0f, ox, 4);
                Assert.Equal(0f, oy, 4);
            }

            // Atlas 2048 FULL returns (1, 1, 0, 0)
            VRVideoRules.GetBrandingSlotUvRect(VRVideoRules.BRANDING_LAYOUT_ATLAS_2048, VRVideoRules.BRANDING_SLOT_FULL, out float fsx, out float fsy, out float fox, out float foy);
            Assert.Equal(1f, fsx, 4);
            Assert.Equal(1f, fsy, 4);
            Assert.Equal(0f, fox, 4);
            Assert.Equal(0f, foy, 4);

            // Atlas 2048 LOGO (top-left pixel 0..1024, 0..1024) -> (0.5, 0.5, 0.0, 0.5)
            VRVideoRules.GetBrandingSlotUvRect(VRVideoRules.BRANDING_LAYOUT_ATLAS_2048, VRVideoRules.BRANDING_SLOT_LOGO, out float lsx, out float lsy, out float lox, out float loy);
            Assert.Equal(0.5f, lsx, 4);
            Assert.Equal(0.5f, lsy, 4);
            Assert.Equal(0.0f, lox, 4);
            Assert.Equal(0.5f, loy, 4);

            // Atlas 2048 POSTER (top-right pixel 1024..2048, 0..1024) -> (0.5, 0.5, 0.5, 0.5)
            VRVideoRules.GetBrandingSlotUvRect(VRVideoRules.BRANDING_LAYOUT_ATLAS_2048, VRVideoRules.BRANDING_SLOT_POSTER, out float psx, out float psy, out float pox, out float poy);
            Assert.Equal(0.5f, psx, 4);
            Assert.Equal(0.5f, psy, 4);
            Assert.Equal(0.5f, pox, 4);
            Assert.Equal(0.5f, poy, 4);

            // Atlas 2048 BANNER (bottom pixel 0..2048, 1024..2048) -> (1.0, 0.5, 0.0, 0.0)
            VRVideoRules.GetBrandingSlotUvRect(VRVideoRules.BRANDING_LAYOUT_ATLAS_2048, VRVideoRules.BRANDING_SLOT_BANNER, out float bsx, out float bsy, out float box, out float boy);
            Assert.Equal(1.0f, bsx, 4);
            Assert.Equal(0.5f, bsy, 4);
            Assert.Equal(0.0f, box, 4);
            Assert.Equal(0.0f, boy, 4);
        }

        [Fact]
        public void MapVenueModeToLightshowPresetMatchesDesignContract()
        {
            Assert.Equal(VRVideoRules.LIGHTSHOW_AUTO, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_DEFAULT));
            Assert.Equal(VRVideoRules.LIGHTSHOW_RAVE, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_CLUB));
            Assert.Equal(VRVideoRules.LIGHTSHOW_CHILL, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_BAR));
            Assert.Equal(VRVideoRules.LIGHTSHOW_AUTO, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_CINEMA));
            Assert.Equal(VRVideoRules.LIGHTSHOW_LASER, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_KARAOKE));
            Assert.Equal(VRVideoRules.LIGHTSHOW_OFF, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_PANEL));
            Assert.Equal(VRVideoRules.LIGHTSHOW_CHILL, VRVideoRules.MapVenueModeToLightshowPreset(VRVideoRules.VENUE_MODE_EXPO));
            Assert.Equal(VRVideoRules.LIGHTSHOW_AUTO, VRVideoRules.MapVenueModeToLightshowPreset(99));
        }

        [Fact]
        public void BrandingSurfaceAndScreenVisualizerAtlasShadersPassStereoAndFallbackChecks()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string shadersDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders");
            string brandShaderPath = Path.Combine(shadersDir, "VRVideoBrandingSurface.shader");
            string screenShaderPath = Path.Combine(shadersDir, "VRVideoScreenVisualizer.shader");

            Assert.True(File.Exists(brandShaderPath), "Missing VRVideoBrandingSurface.shader");
            Assert.True(File.Exists(brandShaderPath + ".meta"), "Missing VRVideoBrandingSurface.shader.meta");
            Assert.True(File.Exists(screenShaderPath), "Missing VRVideoScreenVisualizer.shader");

            string brandSrc = File.ReadAllText(brandShaderPath);
            string screenSrc = File.ReadAllText(screenShaderPath);

            Assert.False(Regex.IsMatch(brandSrc, @"[^\x00-\x7F]"), "VRVideoBrandingSurface.shader must remain pure ASCII");
            Assert.Contains("Shader \"VRVideo/BrandingSurface\"", brandSrc);
            Assert.Contains("\"RenderType\"=\"Opaque\"", brandSrc);
            Assert.Contains("\"Queue\"=\"Geometry\"", brandSrc);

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
            foreach (string macro in requiredStereoMacros)
            {
                Assert.Contains(macro, brandSrc);
            }

            string[] requiredBrandProps = new string[]
            {
                "_MainTex",
                "_VRV_AtlasTex",
                "_VRV_HasAtlasTex",
                "_VRV_AtlasST",
                "_VRV_ColorA",
                "_VRV_ColorB",
                "_VRV_BorderWidth",
                "_VRV_FrameGlow"
            };
            foreach (string prop in requiredBrandProps)
            {
                Assert.Contains(prop, brandSrc);
            }
            Assert.Contains("tex2D(_MainTex,", brandSrc);
            Assert.Contains("tex2D(_VRV_AtlasTex,", brandSrc);
            Assert.Contains("step(0.5, _VRV_HasAtlasTex)", brandSrc);

            // ScreenVisualizer idle atlas poster crop contract
            Assert.Contains("_IdleBrandingST (\"Idle Branding Crop ST\", Vector) = (1, 1, 0, 0)", screenSrc);
            Assert.Contains("float4 _IdleBrandingST;", screenSrc);
            int stCropIdx = screenSrc.IndexOf("idleUv = idleUv * _IdleBrandingST.xy + _IdleBrandingST.zw;", StringComparison.Ordinal);
            int idleSampleIdx = screenSrc.IndexOf("half4 idleCol = tex2D(_MainTex, idleUv);", StringComparison.Ordinal);
            Assert.True(stCropIdx >= 0, "Expected _IdleBrandingST UV transform in VRVideoScreenVisualizer.shader");
            Assert.True(idleSampleIdx > stCropIdx, "_IdleBrandingST crop must run before tex2D(_MainTex, idleUv)");
        }

        [Fact]
        public void RuntimeScriptsPassUdonSharpLintAndV260ThemeSyncContracts()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string runtimeDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime");
            string rulesPath = Path.Combine(runtimeDir, "Core", "VRVideoRules.cs");
            string remotePath = Path.Combine(runtimeDir, "Core", "VRVideoRemoteClient.cs");
            string corePath = Path.Combine(runtimeDir, "Core", "VRVideoPlayerCore.cs");
            string screenMgrPath = Path.Combine(runtimeDir, "Core", "VRVideoScreenManager.cs");
            string themeDriverPath = Path.Combine(runtimeDir, "Visualizer", "VRVideoVenueThemeDriver.cs");

            Assert.True(File.Exists(themeDriverPath), "Missing VRVideoVenueThemeDriver.cs");
            Assert.True(File.Exists(themeDriverPath + ".meta"), "Missing VRVideoVenueThemeDriver.cs.meta");

            string rulesSrc = File.ReadAllText(rulesPath);
            string remoteSrc = File.ReadAllText(remotePath);
            string coreSrc = File.ReadAllText(corePath);
            string screenMgrSrc = File.ReadAllText(screenMgrPath);
            string themeSrc = File.ReadAllText(themeDriverPath);

            // Pure ASCII + UdonSharp safety across all touched runtime C# files
            foreach (var entry in new (string Name, string Src)[]
            {
                ("VRVideoRules.cs", rulesSrc),
                ("VRVideoRemoteClient.cs", remoteSrc),
                ("VRVideoPlayerCore.cs", coreSrc),
                ("VRVideoScreenManager.cs", screenMgrSrc),
                ("VRVideoVenueThemeDriver.cs", themeSrc)
            })
            {
                Assert.False(Regex.IsMatch(entry.Src, @"[^\x00-\x7F]"), entry.Name + " must remain pure ASCII");
                Assert.False(Regex.IsMatch(entry.Src, @"(?<![A-Za-z0-9_])Shader\.PropertyToID\("), entry.Name + " must use VRCShader.PropertyToID");
                Assert.False(Regex.IsMatch(entry.Src, @"\bArray\.Resize\b"), entry.Name + " must not use Array.Resize");
                Assert.False(Regex.IsMatch(entry.Src, @"\bToLowerInvariant\b"), entry.Name + " must not use ToLowerInvariant");
                Assert.False(Regex.IsMatch(entry.Src, @"\bStringComparison\."), entry.Name + " must not use StringComparison");
                Assert.False(Regex.IsMatch(entry.Src, @"\bout\s+_\b"), entry.Name + " must not use C# out _ discards");
            }

            // VRVideoRemoteClient protocol-v1 additive roomState theme fields
            string[] remoteFields = new string[]
            {
                "roomStateBrandingLayout",
                "roomStateVenueMode",
                "roomStateBrandColorA",
                "roomStateBrandColorB",
                "roomStateEventTitle",
                "roomStateEventTicker",
                "ReadString(root, \"brandingLayout\"",
                "ReadString(root, \"venueMode\"",
                "ReadString(root, \"brandColorA\"",
                "ReadString(root, \"brandColorB\"",
                "ReadString(root, \"eventTitle\"",
                "ReadString(root, \"eventTicker\""
            };
            foreach (string f in remoteFields)
            {
                Assert.Contains(f, remoteSrc);
            }

            // VRVideoPlayerCore compact [UdonSynced] fields, PIN gating, getters & event dispatch
            string[] coreContracts = new string[]
            {
                "[UdonSynced] private int _syncedRoomBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;",
                "[UdonSynced] private int _syncedVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;",
                "[UdonSynced] private string _syncedBrandColorAHex = \"\";",
                "[UdonSynced] private string _syncedBrandColorBHex = \"\";",
                "[UdonSynced] private string _syncedEventTitle = \"\";",
                "[UdonSynced] private string _syncedEventTicker = \"\";",
                "public int GetRoomBrandingLayout()",
                "public int GetVenueMode()",
                "public string GetBrandColorAHex()",
                "public string GetBrandColorBHex()",
                "public string GetEventTitle()",
                "public string GetEventTicker()",
                "public Texture2D GetCurrentIdleBrandingTexture()",
                "screenManager.SetIdleBrandingLayout(",
                "NotifyCreatorEvent(\"OnVRVideoVenueThemeChanged\")",
                "NotifyCreatorEvent(\"OnVRVideoIdleBrandingUpdated\")"
            };
            foreach (string c in coreContracts)
            {
                Assert.Contains(c, coreSrc);
            }

            // VRVideoScreenManager SetIdleBrandingLayout & _IdleBrandingST wiring
            Assert.Contains("public void SetIdleBrandingLayout(int layout)", screenMgrSrc);
            Assert.Contains("VRCShader.PropertyToID(\"_IdleBrandingST\")", screenMgrSrc);
            Assert.Contains("VRVideoRules.BRANDING_SLOT_POSTER", screenMgrSrc);

            // VRVideoVenueThemeDriver sync mode, fields & methods for Wave 2 prefab wiring
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", themeSrc);
            string[] driverFieldsAndMethods = new string[]
            {
                "public VRVideoPlayerCore core;",
                "public VRVideoRemoteClient remoteClient;",
                "public VRVideoClubLightshowDriver lightshowDriver;",
                "public VRVideoAmbilightDriver ambilightDriver;",
                "public VRVideoScreenManager screenManager;",
                "public Renderer[] logoRenderers;",
                "public Renderer[] posterRenderers;",
                "public Renderer[] bannerRenderers;",
                "public Texture defaultLogoTexture;",
                "public Texture defaultPosterTexture;",
                "public Texture defaultBannerTexture;",
                "public Renderer[] neonColorARenderers;",
                "public Renderer[] neonColorBRenderers;",
                "public Text[] eventTitleTexts;",
                "public Text[] eventTickerTexts;",
                "public Text statusSummaryText;",
                "public Color defaultColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);",
                "public Color defaultColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);",
                "public string defaultEventTitle = \"VR-Video v2.16.0 Live Showcase\";",
                "public string defaultEventTicker = \"Scan Web Remote QR to upload Logo, Poster, Banner, Colors & Venue Mode live in 60s!\";",
                "public bool syncLightshowColors = true;",
                "public bool syncLightshowPreset = true;",
                "public GameObject[] clubModeObjects;",
                "public GameObject[] barModeObjects;",
                "public GameObject[] cinemaModeObjects;",
                "public GameObject[] karaokeModeObjects;",
                "public GameObject[] panelModeObjects;",
                "public GameObject[] expoModeObjects;",
                "public void OnVRVideoIdleBrandingUpdated()",
                "public void OnVRVideoVenueThemeChanged()",
                "public void SetLocalDemoVenueClub()",
                "public void SetLocalDemoVenueBar()",
                "public void SetLocalDemoVenueCinema()",
                "public void SetLocalDemoVenueKaraoke()",
                "public void SetLocalDemoVenuePanel()",
                "public void SetLocalDemoVenueExpo()",
                "public void CycleLocalDemoVenue()",
                "public void ResetLocalDemoTheme()"
            };
            foreach (string item in driverFieldsAndMethods)
            {
                Assert.Contains(item, themeSrc);
            }
        }

        [Fact]
        public void NewV260MetaFilesHaveValidHeadersAndUniqueGuidsAcrossPackages()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages");
            string runtimeDir = Path.Combine(pkgRoot, "com.vrvideo.player", "Runtime");

            string shaderMeta = Path.Combine(runtimeDir, "Shaders", "VRVideoBrandingSurface.shader.meta");
            string driverMeta = Path.Combine(runtimeDir, "Visualizer", "VRVideoVenueThemeDriver.cs.meta");

            Assert.True(File.Exists(shaderMeta), "Missing VRVideoBrandingSurface.shader.meta");
            Assert.True(File.Exists(driverMeta), "Missing VRVideoVenueThemeDriver.cs.meta");

            string shaderYaml = File.ReadAllText(shaderMeta);
            Assert.Contains("fileFormatVersion: 2", shaderYaml);
            Assert.Contains("ShaderImporter:", shaderYaml);
            Assert.Matches(@"(?m)^guid:\s*[0-9a-f]{32}\s*$", shaderYaml);

            string driverYaml = File.ReadAllText(driverMeta);
            Assert.Contains("fileFormatVersion: 2", driverYaml);
            Assert.Contains("MonoImporter:", driverYaml);
            Assert.Matches(@"(?m)^guid:\s*[0-9a-f]{32}\s*$", driverYaml);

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

        [Fact]
        public void V270RemoteConfigDefaultBrandingAndThemeContracts()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string remotePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string remoteSrc = File.ReadAllText(remotePath);

            string[] requiredFields = new string[]
            {
                "[HideInInspector] public int remoteIdleBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;",
                "[HideInInspector] public int remoteDefaultVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;",
                "[HideInInspector] public string remoteDefaultBrandColorA = \"\";",
                "[HideInInspector] public string remoteDefaultBrandColorB = \"\";",
                "[HideInInspector] public string remoteDefaultEventTitle = \"\";",
                "[HideInInspector] public string remoteDefaultEventTicker = \"\";"
            };
            foreach (string field in requiredFields)
            {
                Assert.Contains(field, remoteSrc);
            }

            int parseIdx = remoteSrc.IndexOf("private void ParseConfigJson(string json)", StringComparison.Ordinal);
            Assert.True(parseIdx >= 0, "ParseConfigJson not found");
            int nextParserIdx = remoteSrc.IndexOf("private void ParseCatalogJson(string json)", parseIdx, StringComparison.Ordinal);
            Assert.True(nextParserIdx > parseIdx, "ParseCatalogJson not found after ParseConfigJson");
            string parseBody = remoteSrc.Substring(parseIdx, nextParserIdx - parseIdx);

            string[] requiredParseSnippets = new string[]
            {
                "ReadString(root, \"idleBrandingLayout\", \"single\")",
                "ReadString(root, \"defaultVenueMode\", \"default\")",
                "ReadString(root, \"defaultBrandColorA\", \"\")",
                "ReadString(root, \"defaultBrandColorB\", \"\")",
                "ReadString(root, \"defaultEventTitle\", \"\")",
                "ReadString(root, \"defaultEventTicker\", \"\")",
                "ReadString(feats, \"idleBrandingLayout\", null)",
                "ReadString(feats, \"defaultVenueMode\", null)",
                "ReadString(feats, \"defaultBrandColorA\", null)",
                "ReadString(feats, \"defaultBrandColorB\", null)",
                "ReadString(feats, \"defaultEventTitle\", null)",
                "ReadString(feats, \"defaultEventTicker\", null)",
                "VRVideoRules.ParseBrandingLayout(",
                "VRVideoRules.ParseVenueMode(",
                "VRVideoRules.TrimSyncedTitle(",
                "NormalizeHexColor6(",
                "core.HandleRemoteConfigUpdated();"
            };
            foreach (string snippet in requiredParseSnippets)
            {
                Assert.Contains(snippet, parseBody);
            }
            Assert.Contains("VRVideoRules.TryParseHexColor6(", remoteSrc);
        }

        [Fact]
        public void V270PlayerCoreGlobalToRoomInheritanceAndWorldPinIsolationContracts()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string corePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string coreSrc = File.ReadAllText(corePath);

            // 1. GetRoomBrandingLayout resolves Room NONE -> SINGLE, Room CUSTOM -> _syncedRoomBrandingLayout, else -> remoteIdleBrandingLayout when loaded
            int layoutGetterIdx = coreSrc.IndexOf("public int GetRoomBrandingLayout()", StringComparison.Ordinal);
            int venueGetterIdx = coreSrc.IndexOf("public int GetVenueMode()", StringComparison.Ordinal);
            Assert.True(layoutGetterIdx >= 0 && venueGetterIdx > layoutGetterIdx);
            string layoutGetterBody = coreSrc.Substring(layoutGetterIdx, venueGetterIdx - layoutGetterIdx);
            Assert.Contains("_syncedRemoteRoom >= 0 && _syncedRoomBrandingMode == VRVideoRules.BRANDING_NONE", layoutGetterBody);
            Assert.Contains("_syncedRemoteRoom >= 0 && _syncedRoomBrandingMode == VRVideoRules.BRANDING_CUSTOM", layoutGetterBody);
            Assert.Contains("remoteClient != null && remoteClient.remoteConfigLoaded", layoutGetterBody);
            Assert.Contains("remoteClient.remoteIdleBrandingLayout", layoutGetterBody);

            // 2. Theme getters resolve Room Override -> remoteClient.remoteDefault* -> Safe Default
            int texGetterIdx = coreSrc.IndexOf("public Texture2D GetCurrentIdleBrandingTexture()", StringComparison.Ordinal);
            Assert.True(texGetterIdx > venueGetterIdx);
            string themeGettersBody = coreSrc.Substring(venueGetterIdx, texGetterIdx - venueGetterIdx);
            Assert.Contains("remoteClient.remoteDefaultVenueMode", themeGettersBody);
            Assert.Contains("remoteClient.remoteDefaultBrandColorA", themeGettersBody);
            Assert.Contains("remoteClient.remoteDefaultBrandColorB", themeGettersBody);
            Assert.Contains("remoteClient.remoteDefaultEventTitle", themeGettersBody);
            Assert.Contains("remoteClient.remoteDefaultEventTicker", themeGettersBody);

            // 3. HandleRemoteRoomStateUpdated evaluates WorldPIN purely on raw roomState* fields and does not force SINGLE in BRANDING_GLOBAL
            int roomUpdateIdx = coreSrc.IndexOf("public void HandleRemoteRoomStateUpdated()", StringComparison.Ordinal);
            int nextHelperIdx = coreSrc.IndexOf("private bool HasUnprocessedRoomSeq(", roomUpdateIdx, StringComparison.Ordinal);
            Assert.True(roomUpdateIdx >= 0 && nextHelperIdx > roomUpdateIdx);
            string roomUpdateBody = coreSrc.Substring(roomUpdateIdx, nextHelperIdx - roomUpdateIdx);

            int nextBrandingModeIdx = roomUpdateBody.IndexOf("int nextBrandingMode =", StringComparison.Ordinal);
            int hasCustomIdx = roomUpdateBody.IndexOf("bool hasCustomTheme =", StringComparison.Ordinal);
            int pinCheckIdx = hasCustomIdx >= 0
                ? roomUpdateBody.IndexOf("_syncedWorldPinEnabled", hasCustomIdx, StringComparison.Ordinal)
                : -1;
            Assert.True(nextBrandingModeIdx >= 0 && hasCustomIdx > nextBrandingModeIdx && pinCheckIdx > hasCustomIdx);

            string prePinSegment = roomUpdateBody.Substring(nextBrandingModeIdx, pinCheckIdx - nextBrandingModeIdx);
            Assert.DoesNotContain("remoteDefault", prePinSegment);
            Assert.Contains("remoteClient.roomStateVenueMode", prePinSegment);
            Assert.Contains("remoteClient.roomStateBrandColorA", prePinSegment);
            Assert.Contains("remoteClient.roomStateBrandColorB", prePinSegment);
            Assert.Contains("remoteClient.roomStateEventTitle", prePinSegment);
            Assert.Contains("remoteClient.roomStateEventTicker", prePinSegment);
            Assert.Contains("remoteClient.remoteIdleBrandingLayout", prePinSegment);

            // 4. OnRemoteIdleBrandingUpdated, ApplyIdleBrandingLocally, DispatchVenueThemeChangedIfNeeded use resolved getters
            int onBrandIdx = coreSrc.IndexOf("public void OnRemoteIdleBrandingUpdated(Texture tex)", StringComparison.Ordinal);
            Assert.True(onBrandIdx >= 0 && roomUpdateIdx > onBrandIdx);
            string onBrandBody = coreSrc.Substring(onBrandIdx, roomUpdateIdx - onBrandIdx);
            Assert.Contains("screenManager.SetIdleBrandingLayout(GetRoomBrandingLayout());", onBrandBody);

            int applyIdx = coreSrc.IndexOf("private void ApplyIdleBrandingLocally()", StringComparison.Ordinal);
            int dispatchIdx = coreSrc.IndexOf("private void DispatchVenueThemeChangedIfNeeded()", StringComparison.Ordinal);
            int pollIdx = coreSrc.IndexOf("private void EnsureRoomPollScheduled()", StringComparison.Ordinal);
            Assert.True(applyIdx >= 0 && dispatchIdx > applyIdx && pollIdx > dispatchIdx);

            string applyBody = coreSrc.Substring(applyIdx, dispatchIdx - applyIdx);
            Assert.Contains("screenManager.SetIdleBrandingLayout(GetRoomBrandingLayout());", applyBody);

            string dispatchBody = coreSrc.Substring(dispatchIdx, pollIdx - dispatchIdx);
            Assert.Contains("GetRoomBrandingLayout()", dispatchBody);
            Assert.Contains("GetVenueMode()", dispatchBody);
            Assert.Contains("GetBrandColorAHex()", dispatchBody);
            Assert.Contains("GetBrandColorBHex()", dispatchBody);
            Assert.Contains("GetEventTitle()", dispatchBody);
            Assert.Contains("GetEventTicker()", dispatchBody);
        }

        [Fact]
        public void V270VenueThemeDriverGlobalLayoutAndFallbackContracts()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string driverPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Visualizer", "VRVideoVenueThemeDriver.cs");
            string driverSrc = File.ReadAllText(driverPath);

            int applyIdx = driverSrc.IndexOf("private void ApplyThemeAndBranding(bool allowLightshowPresetSync)", StringComparison.Ordinal);
            Assert.True(applyIdx >= 0);
            string applyBody = driverSrc.Substring(applyIdx, Math.Min(2600, driverSrc.Length - applyIdx));

            Assert.DoesNotContain("brandingMode == VRVideoRules.BRANDING_CUSTOM)\n", applyBody);
            Assert.DoesNotContain("brandingMode == VRVideoRules.BRANDING_CUSTOM)", applyBody);
            Assert.Contains("core.GetRoomBrandingLayout()", applyBody);
            Assert.Contains("remoteClient.remoteIdleBrandingLayout", applyBody);
            Assert.Contains("brandingMode != VRVideoRules.BRANDING_NONE", applyBody);
        }

        [Fact]
        public void V270ConfigDefaultsParsingAndWorldPinIsolationRulesBehavior()
        {
            // Layout & venue defaults parse safely
            Assert.Equal(VRVideoRules.BRANDING_LAYOUT_ATLAS_2048, VRVideoRules.ParseBrandingLayout("atlas2048"));
            Assert.Equal(VRVideoRules.BRANDING_LAYOUT_SINGLE, VRVideoRules.ParseBrandingLayout("single"));
            Assert.Equal(VRVideoRules.VENUE_MODE_EXPO, VRVideoRules.ParseVenueMode("EXPO"));
            Assert.Equal(VRVideoRules.VENUE_MODE_DEFAULT, VRVideoRules.ParseVenueMode(""));

            // Title (max 80) and Ticker (max 160) trimming behavior
            string longTitle = new string('A', 95);
            string longTicker = new string('B', 180);
            Assert.Equal(80, VRVideoRules.TrimSyncedTitle("  " + longTitle + "  ", 80).Length);
            Assert.Equal(160, VRVideoRules.TrimSyncedTitle("  " + longTicker + "  ", 160).Length);

            // WorldPIN tag isolation: valid tag matches exact room + seq + pin; invalid/empty fails
            string validTag = VRVideoRules.ComputeRoomPinTag(2, 7, "1234");
            Assert.False(string.IsNullOrEmpty(validTag));
            Assert.Equal(validTag, VRVideoRules.ComputeRoomPinTag(2, 7, "1234"));
            Assert.NotEqual(validTag, VRVideoRules.ComputeRoomPinTag(2, 8, "1234"));
            Assert.NotEqual(validTag, VRVideoRules.ComputeRoomPinTag(3, 7, "1234"));
            Assert.NotEqual(validTag, VRVideoRules.ComputeRoomPinTag(2, 7, "9999"));
        }
    }
}
