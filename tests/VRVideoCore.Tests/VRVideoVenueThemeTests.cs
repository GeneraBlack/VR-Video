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
                "public string defaultEventTitle = \"VR-Video v2.22.0 Live Showcase\";",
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

        [Fact]
        public void V2220BrandingFxAndExtrasBitPackingRoundTripAndParity()
        {
            Assert.Equal(134217664, VRVideoRules.BRANDING_FX_DEFAULT);
            Assert.Equal((127 << 6) | (127 << 13) | (127 << 20), VRVideoRules.BRANDING_FX_DEFAULT);
            Assert.Equal(0, VRVideoRules.BRANDING_EXTRAS_DEFAULT);

            // Default unpack invariants
            VRVideoRules.UnpackBrandingFx(
                VRVideoRules.BRANDING_FX_DEFAULT,
                out int dFx, out int dFrame, out bool dTrans,
                out int dBright, out int dNeon, out int dFog,
                out bool dGobo, out bool dGoboRot, out int dCar);
            Assert.Equal(VRVideoRules.SIGNAGE_FX_STATIC, dFx);
            Assert.Equal(VRVideoRules.FRAME_STYLE_NEON, dFrame);
            Assert.False(dTrans);
            Assert.Equal(127, dBright);
            Assert.Equal(127, dNeon);
            Assert.Equal(127, dFog);
            Assert.False(dGobo);
            Assert.False(dGoboRot);
            Assert.Equal(0, dCar);

            // Exact bit-position parity vector (must match Python pack_branding_fx bit-for-bit)
            int expectedFx = 4 | (2 << 3) | (1 << 5) | (75 << 6) | (80 << 13) | (40 << 20) | (1 << 27) | (1 << 28) | (3 << 29);
            int packedFx = VRVideoRules.PackBrandingFx(4, 2, true, 75, 80, 40, true, true, 3);
            Assert.Equal(expectedFx, packedFx);
            Assert.True(packedFx >= 0, "Packed FX must remain strictly non-negative 31-bit int");

            VRVideoRules.UnpackBrandingFx(
                packedFx,
                out int uFx, out int uFrame, out bool uTrans,
                out int uBright, out int uNeon, out int uFog,
                out bool uGobo, out bool uGoboRot, out int uCar);
            Assert.Equal(4, uFx);
            Assert.Equal(2, uFrame);
            Assert.True(uTrans);
            Assert.Equal(75, uBright);
            Assert.Equal(80, uNeon);
            Assert.Equal(40, uFog);
            Assert.True(uGobo);
            Assert.True(uGoboRot);
            Assert.Equal(3, uCar);

            // Clamping & edge cases for negative / overflow inputs
            Assert.Equal(VRVideoRules.BRANDING_FX_DEFAULT, VRVideoRules.SanitizeBrandingFxPacked(-42));
            Assert.Equal(VRVideoRules.BRANDING_EXTRAS_DEFAULT, VRVideoRules.SanitizeBrandingExtrasPacked(-99));
            int clampedFx = VRVideoRules.PackBrandingFx(99, 99, false, 150, -5, 127, false, true, 9);
            VRVideoRules.UnpackBrandingFx(
                clampedFx,
                out uFx, out uFrame, out uTrans,
                out uBright, out uNeon, out uFog,
                out uGobo, out uGoboRot, out uCar);
            Assert.Equal(VRVideoRules.SIGNAGE_FX_AUDIOLINK, uFx);
            Assert.Equal(VRVideoRules.FRAME_STYLE_NONE, uFrame);
            Assert.Equal(127, uBright);
            Assert.Equal(127, uNeon);
            Assert.Equal(127, uFog);
            Assert.Equal(3, uCar);

            // Exact bit-position parity vector for Extras (must match Python pack_branding_extras bit-for-bit)
            int expectedExtras = 0xA5 | (0xFF << 8) | (2 << 16) | (1 << 18) | (2 << 19) | (3 << 21);
            int packedExtras = VRVideoRules.PackBrandingExtras(0xA5, 0xFF, 2, true, 2, 3);
            Assert.Equal(expectedExtras, packedExtras);
            Assert.True(packedExtras >= 0 && packedExtras <= 0x00FFFFFF);

            VRVideoRules.UnpackBrandingExtras(
                packedExtras,
                out int uLayers, out int uOverrides, out int uInterval,
                out bool uWelcome, out int uDrop, out int uTile);
            Assert.Equal(0xA5, uLayers);
            Assert.Equal(0xFF, uOverrides);
            Assert.Equal(2, uInterval);
            Assert.True(uWelcome);
            Assert.Equal(2, uDrop);
            Assert.Equal(3, uTile);

            // Exact 30-bit per-slot Fit Mode parity (bits 24..29, must match Python pack_branding_extras bit-for-bit)
            int expectedExtrasFits = expectedExtras | (1 << 24) | (2 << 26) | (1 << 28);
            int packedExtrasFits = VRVideoRules.PackBrandingExtrasWithFits(
                0xA5, 0xFF, 2, true, 2, 3,
                VRVideoRules.FIT_MODE_COVER,
                VRVideoRules.FIT_MODE_BLUR_BACKDROP,
                VRVideoRules.FIT_MODE_COVER);
            Assert.Equal(expectedExtrasFits, packedExtrasFits);
            Assert.True(packedExtrasFits >= 0 && packedExtrasFits <= 0x3FFFFFFF);
            VRVideoRules.UnpackBrandingSlotFits(packedExtrasFits, out int uLogoFit, out int uPosterFit, out int uBannerFit);
            Assert.Equal(VRVideoRules.FIT_MODE_COVER, uLogoFit);
            Assert.Equal(VRVideoRules.FIT_MODE_BLUR_BACKDROP, uPosterFit);
            Assert.Equal(VRVideoRules.FIT_MODE_COVER, uBannerFit);

            // Legacy 24-bit extras default all 3 slot fits cleanly to FIT_MODE_CONTAIN
            VRVideoRules.UnpackBrandingSlotFits(packedExtras, out uLogoFit, out uPosterFit, out uBannerFit);
            Assert.Equal(VRVideoRules.FIT_MODE_CONTAIN, uLogoFit);
            Assert.Equal(VRVideoRules.FIT_MODE_CONTAIN, uPosterFit);
            Assert.Equal(VRVideoRules.FIT_MODE_CONTAIN, uBannerFit);

            // Verify shader & driver contracts for in-world per-slot fit modes & FBX multi-submesh aspect guard
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime");
            string brandingShader = File.ReadAllText(Path.Combine(pkgRoot, "Shaders", "VRVideoBrandingSurface.shader"));
            string clothShader = File.ReadAllText(Path.Combine(pkgRoot, "Shaders", "VRVideoBrandingCloth.shader"));
            string screenShader = File.ReadAllText(Path.Combine(pkgRoot, "Shaders", "VRVideoScreenVisualizer.shader"));
            string themeDriver = File.ReadAllText(Path.Combine(pkgRoot, "Visualizer", "VRVideoVenueThemeDriver.cs"));
            string screenMgr = File.ReadAllText(Path.Combine(pkgRoot, "Core", "VRVideoScreenManager.cs"));
            Assert.Contains("_VRV_FitMode", brandingShader);
            Assert.Contains("if (isCoverMode > 0.5)", brandingShader);
            Assert.Contains("isBlurMode > 0.5", brandingShader);
            Assert.Contains("_VRV_FitMode", clothShader);
            Assert.Contains("_VRV_SurfaceAspect", clothShader);
            Assert.Contains("_VRV_SlotAspect", clothShader);
            Assert.Contains("_IdleFitMode", screenShader);
            Assert.Contains("UnpackBrandingSlotFits(", themeDriver);
            Assert.Contains("SetIdleBrandingFitMode(", themeDriver);
            Assert.Contains("mats.Length > 1", themeDriver);
            Assert.Contains("public void SetIdleBrandingFitMode(int fitMode)", screenMgr);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", brandingShader);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", clothShader);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", screenShader);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", themeDriver);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", screenMgr);

            // Parsers & lookup helpers
            Assert.Equal(VRVideoRules.SIGNAGE_FX_STATIC, VRVideoRules.ParseSignageEffect("static"));
            Assert.Equal(VRVideoRules.SIGNAGE_FX_PULSE, VRVideoRules.ParseSignageEffect(" PULSE "));
            Assert.Equal(VRVideoRules.SIGNAGE_FX_SCANLINE, VRVideoRules.ParseSignageEffect("scanline"));
            Assert.Equal(VRVideoRules.SIGNAGE_FX_SWEEP, VRVideoRules.ParseSignageEffect("sweep"));
            Assert.Equal(VRVideoRules.SIGNAGE_FX_AUDIOLINK, VRVideoRules.ParseSignageEffect("audiolink"));
            Assert.Equal(VRVideoRules.SIGNAGE_FX_STATIC, VRVideoRules.ParseSignageEffect(null));

            Assert.Equal(VRVideoRules.FRAME_STYLE_NEON, VRVideoRules.ParseFrameStyle("neon"));
            Assert.Equal(VRVideoRules.FRAME_STYLE_MINIMAL, VRVideoRules.ParseFrameStyle("minimal"));
            Assert.Equal(VRVideoRules.FRAME_STYLE_NONE, VRVideoRules.ParseFrameStyle("none"));

            Assert.Equal(VRVideoRules.BRAND_DROP_CONFETTI, VRVideoRules.ParseBrandDropKind("confetti"));
            Assert.Equal(VRVideoRules.BRAND_DROP_SPARK, VRVideoRules.ParseBrandDropKind("spark"));
            Assert.Equal(VRVideoRules.BRAND_DROP_BURST, VRVideoRules.ParseBrandDropKind("burst"));

            Assert.Equal(1, VRVideoRules.GetCarouselSlideCount(0));
            Assert.Equal(2, VRVideoRules.GetCarouselSlideCount(1));
            Assert.Equal(3, VRVideoRules.GetCarouselSlideCount(2));
            Assert.Equal(4, VRVideoRules.GetCarouselSlideCount(3));
            Assert.Equal(0, VRVideoRules.EncodeCarouselSlideCount(1));
            Assert.Equal(3, VRVideoRules.EncodeCarouselSlideCount(4));

            Assert.Equal(10f, VRVideoRules.GetCarouselIntervalSeconds(0), 3);
            Assert.Equal(15f, VRVideoRules.GetCarouselIntervalSeconds(1), 3);
            Assert.Equal(20f, VRVideoRules.GetCarouselIntervalSeconds(2), 3);
            Assert.Equal(30f, VRVideoRules.GetCarouselIntervalSeconds(3), 3);

            Assert.Equal(3, VRVideoRules.GetPhotoWallTileCount(0));
            Assert.Equal(2, VRVideoRules.GetPhotoWallTileCount(1));
            Assert.Equal(4, VRVideoRules.GetPhotoWallTileCount(2));
            Assert.Equal(5, VRVideoRules.GetPhotoWallTileCount(3));

            // 8 Custom Scene Layer resolution
            Assert.True(VRVideoRules.ResolveCustomSceneLayerActive(0, 0x01, 0x01, false));
            Assert.False(VRVideoRules.ResolveCustomSceneLayerActive(0, 0x00, 0x01, true));
            Assert.True(VRVideoRules.ResolveCustomSceneLayerActive(1, 0x00, 0x01, true));
            Assert.False(VRVideoRules.ResolveCustomSceneLayerActive(1, 0xFF, 0x00, false));
            Assert.True(VRVideoRules.ResolveCustomSceneLayerActive(99, 0x00, 0xFF, true));
        }

        [Fact]
        public void V2220AllNineBrandingShadersAndScreenVisualizerPassStereoAsciiAndMetaChecks()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string shadersDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders");

            var expectedShaders = new (string FileName, string ShaderName)[]
            {
                ("VRVideoBrandingSurface.shader", "VRVideo/BrandingSurface"),
                ("VRVideoBrandingCutout.shader", "VRVideo/BrandingCutout"),
                ("VRVideoBrandingGobo.shader", "VRVideo/BrandingGobo"),
                ("VRVideoBrandingPhotoWall.shader", "VRVideo/BrandingPhotoWall"),
                ("VRVideoBrandingHolo3D.shader", "VRVideo/BrandingHolo3D"),
                ("VRVideoBrandingParticle.shader", "VRVideo/BrandingParticle"),
                ("VRVideoBrandingLedTicker.shader", "VRVideo/BrandingLedTicker"),
                ("VRVideoBrandingCloth.shader", "VRVideo/BrandingCloth"),
                ("VRVideoBrandTintSurface.shader", "VRVideo/BrandTintSurface")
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

            foreach (var entry in expectedShaders)
            {
                string shaderPath = Path.Combine(shadersDir, entry.FileName);
                string metaPath = shaderPath + ".meta";
                Assert.True(File.Exists(shaderPath), "Missing shader: " + entry.FileName);
                Assert.True(File.Exists(metaPath), "Missing shader meta: " + entry.FileName + ".meta");

                string src = File.ReadAllText(shaderPath);
                Assert.False(Regex.IsMatch(src, @"[^\x00-\x7F]"), entry.FileName + " must remain pure ASCII");
                Assert.Contains("Shader \"" + entry.ShaderName + "\"", src);
                Assert.DoesNotContain("AudioLink.cginc", src);
                Assert.Contains("_AudioTexture", src);
                Assert.Contains("_VRV_Bass", src);

                foreach (string macro in requiredStereoMacros)
                {
                    Assert.Contains(macro, src);
                }

                string metaSrc = File.ReadAllText(metaPath);
                Assert.Contains("fileFormatVersion: 2", metaSrc);
                Assert.Contains("ShaderImporter:", metaSrc);
                Assert.Matches(@"(?m)^guid:\s*[0-9a-f]{32}\s*$", metaSrc);
            }

            // VRVideoBrandingSurface v2.22.0 extended properties & 4-slide GPU carousel
            string surfSrc = File.ReadAllText(Path.Combine(shadersDir, "VRVideoBrandingSurface.shader"));
            foreach (string prop in new string[]
            {
                "_VRV_SurfaceColor",
                "_VRV_SurfaceAspect",
                "_VRV_SlotAspect",
                "_VRV_EffectMode",
                "_VRV_FrameStyle",
                "_VRV_NeonIntensity",
                "_VRV_CarouselSlides",
                "_VRV_CarouselInterval",
                "ComputeCarouselAtlasUV"
            })
            {
                Assert.Contains(prop, surfSrc);
            }

            // VRVideoScreenVisualizer idle atlas aspect fix
            string screenSrc = File.ReadAllText(Path.Combine(shadersDir, "VRVideoScreenVisualizer.shader"));
            Assert.Contains("_VRV_IsPlaying <= 0.5 && _HasIdleTex > 0.5", screenSrc);
            Assert.Contains("srcAspect *= abs(_IdleBrandingST.x) / abs(_IdleBrandingST.y);", screenSrc);
        }

        [Fact]
        public void V2220RuntimeSyncDriverAndThreeHelperScriptsPassUdonSharpLintAndContracts()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string runtimeDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime");

            string remoteSrc = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoRemoteClient.cs"));
            string coreSrc = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoPlayerCore.cs"));
            string screenMgrSrc = File.ReadAllText(Path.Combine(runtimeDir, "Core", "VRVideoScreenManager.cs"));
            string themeSrc = File.ReadAllText(Path.Combine(runtimeDir, "Visualizer", "VRVideoVenueThemeDriver.cs"));

            string audioZonePath = Path.Combine(runtimeDir, "UI", "VRVideoAudioZoneTrigger.cs");
            string nowPlayingPath = Path.Combine(runtimeDir, "UI", "VRVideoNowPlayingBoard.cs");
            string mirrorPath = Path.Combine(runtimeDir, "UI", "VRVideoMirrorToggle.cs");

            Assert.True(File.Exists(audioZonePath), "Missing VRVideoAudioZoneTrigger.cs");
            Assert.True(File.Exists(nowPlayingPath), "Missing VRVideoNowPlayingBoard.cs");
            Assert.True(File.Exists(mirrorPath), "Missing VRVideoMirrorToggle.cs");

            string audioZoneSrc = File.ReadAllText(audioZonePath);
            string nowPlayingSrc = File.ReadAllText(nowPlayingPath);
            string mirrorSrc = File.ReadAllText(mirrorPath);

            // Strict pure-ASCII & UdonSharp safety checks on all 3 new helpers
            foreach (var entry in new (string Name, string Src)[]
            {
                ("VRVideoAudioZoneTrigger.cs", audioZoneSrc),
                ("VRVideoNowPlayingBoard.cs", nowPlayingSrc),
                ("VRVideoMirrorToggle.cs", mirrorSrc)
            })
            {
                Assert.False(Regex.IsMatch(entry.Src, @"[^\x00-\x7F]"), entry.Name + " must remain pure ASCII");
                Assert.Contains("namespace VRVideo", entry.Src);
                Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", entry.Src);
                Assert.False(Regex.IsMatch(entry.Src, @"(?<![A-Za-z0-9_])Shader\.PropertyToID\("), entry.Name + " must use VRCShader.PropertyToID");
                Assert.False(Regex.IsMatch(entry.Src, @"\bforeach\s*\("), entry.Name + " must not use foreach");
                Assert.False(Regex.IsMatch(entry.Src, @"\bSystem\.Linq\b"), entry.Name + " must not use LINQ");
                Assert.False(Regex.IsMatch(entry.Src, @"\bList\s*<"), entry.Name + " must not use List<T>");
                Assert.False(Regex.IsMatch(entry.Src, @"\bArray\.Resize\b"), entry.Name + " must not use Array.Resize");
                Assert.False(Regex.IsMatch(entry.Src, @"\bToLowerInvariant\b"), entry.Name + " must not use ToLowerInvariant");
                Assert.False(Regex.IsMatch(entry.Src, @"\bStringComparison\."), entry.Name + " must not use StringComparison");
                Assert.False(Regex.IsMatch(entry.Src, @"\bout\s+_\b"), entry.Name + " must not use out _ discards");
            }

            // RemoteClient v2.22.0 JSON keys
            foreach (string key in new string[]
            {
                "\"defaultBrandColorSurface\"",
                "\"defaultBrandingFxPacked\"",
                "\"defaultBrandingExtrasPacked\"",
                "\"brandColorSurface\"",
                "\"brandingFxPacked\"",
                "\"brandingExtrasPacked\"",
                "\"brandDropSeq\""
            })
            {
                Assert.Contains(key, remoteSrc);
            }

            // PlayerCore v2.22.0 4 synced fields + Brand-Drop event
            foreach (string contract in new string[]
            {
                "[UdonSynced] private string _syncedBrandColorSurfaceHex = \"\";",
                "[UdonSynced] private int _syncedBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;",
                "[UdonSynced] private int _syncedBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;",
                "[UdonSynced] private int _syncedBrandDropSeq = 0;",
                "public string GetBrandColorSurfaceHex()",
                "public int GetBrandingFxPacked()",
                "public int GetBrandingExtrasPacked()",
                "public int GetBrandDropSeq()",
                "NotifyCreatorEvent(\"OnVRVideoBrandDropTriggered\")"
            })
            {
                Assert.Contains(contract, coreSrc);
            }

            // ScreenManager optional idleAtlasSlot
            Assert.Contains("public int idleAtlasSlot = VRVideoRules.BRANDING_SLOT_POSTER;", screenMgrSrc);

            // VenueThemeDriver v2.22.0 spatial props, atmosphere, 8 scene layers, Brand-Drop, Welcome Toast, Wristband hook
            foreach (string item in new string[]
            {
                "public Renderer[] cutoutLogoRenderers;",
                "public Renderer[] holoLogoRenderers;",
                "public Transform[] holoLogoTransforms;",
                "public Renderer[] photoWallRenderers;",
                "public Renderer[] ledTickerRenderers;",
                "public Renderer[] clothFlagRenderers;",
                "public Renderer[] goboRenderers;",
                "public Renderer[] worldSkinRenderers;",
                "public Renderer[] merchLogoRenderers;",
                "public Renderer[] merchAccentRenderers;",
                "public VRVideoStaffWristbandTracker staffWristbandTracker;",
                "public ParticleSystem[] brandDropParticles;",
                "public Renderer[] brandDropRenderers;",
                "public Light[] roomLights;",
                "public VRVideoCinemaLightingHook cinemaLightingHook;",
                "public bool syncFogAtmosphere = false;",
                "public string[] customLayerNames = new string[8];",
                "public GameObject[] customLayerRoots = new GameObject[8];",
                "public bool[] customLayerDefaults = new bool[8];",
                "public GameObject welcomeToastRoot;",
                "public CanvasGroup welcomeToastCanvasGroup;",
                "public void OnVRVideoBrandDropTriggered()",
                "public void TriggerLocalBrandDrop()",
                "public void ShowWelcomeToast()"
            })
            {
                Assert.Contains(item, themeSrc);
            }

            // 3 Zero-Code Helper Script contracts
            Assert.Contains("public VRVideoAudioLinkBridge audioBridge;", audioZoneSrc);
            Assert.Contains("OnPlayerTriggerEnter(VRCPlayerApi player)", audioZoneSrc);
            Assert.Contains("OnPlayerTriggerExit(VRCPlayerApi player)", audioZoneSrc);
            Assert.Contains("audioBridge.SetZoneVolumeMultiplier(", audioZoneSrc);

            Assert.Contains("public void OnVRVideoTrackStarted()", nowPlayingSrc);
            Assert.Contains("public void OnVRVideoPlaybackStateChanged()", nowPlayingSrc);
            Assert.Contains("public void OnVRVideoVenueThemeChanged()", nowPlayingSrc);
            Assert.Contains("public void RefreshBoard()", nowPlayingSrc);

            Assert.Contains("public VRCMirrorReflection mirrorReflection;", mirrorSrc);
            Assert.Contains("public LayerMask defaultMirrorLayers", mirrorSrc);
            Assert.Contains("public LayerMask playerOnlyLayers", mirrorSrc);
            Assert.Contains("public void CycleMirrorMode()", mirrorSrc);
            Assert.Contains("public void SetMirrorHq()", mirrorSrc);
            Assert.Contains("public void SetMirrorLq()", mirrorSrc);
            Assert.Contains("public void SetMirrorOff()", mirrorSrc);

            // Handheld/Wristband/Mirror VRCUiShape canvases MUST use Layer 17 (Walkthrough) + isTrigger BoxCollider:
            // - Never Layer 0 (Default), whose runtime VRCUiShape BoxCollider collides with PlayerLocal (Layer 10) and blocks Staff movement
            // - Never Layer 5 (UI), which VRChat's world-space VRCUiShape pointer raycaster ignores when the Quick Menu is closed
            string mirrorPkgRoot = Path.GetDirectoryName(runtimeDir);
            string mirrorPrefab = File.ReadAllText(Path.Combine(mirrorPkgRoot, "Runtime", "Prefabs", "VRVideo_Addon_MirrorToggleStation.prefab"));
            string handheldPrefab = File.ReadAllText(Path.Combine(mirrorPkgRoot, "Runtime", "Prefabs", "VRVideo_Mod_HandheldAndWristband.prefab"));
            string portablePrefab = File.ReadAllText(Path.Combine(mirrorPkgRoot, "Runtime", "Prefabs", "VRVideo_PortableRemote.prefab"));
            string setupWinSrc = File.ReadAllText(Path.Combine(mirrorPkgRoot, "Editor", "VRVideoSetupWindow.cs"));
            Assert.DoesNotContain("m_Layer: 5", mirrorPrefab);
            Assert.DoesNotContain("m_Layer: 5", handheldPrefab);
            Assert.DoesNotContain("m_Layer: 5", portablePrefab);
            Assert.Contains("m_Layer: 17", mirrorPrefab);
            Assert.Contains("m_Layer: 17", handheldPrefab);
            Assert.Contains("m_Layer: 17", portablePrefab);
            Assert.DoesNotContain("uiChild.gameObject.layer = 5;", setupWinSrc);
            Assert.Contains("private const int VRC_LAYER_WALKTHROUGH = 17;", setupWinSrc);
            Assert.Contains("m_StringArgument: SetMirrorHq", mirrorPrefab);
            Assert.Contains("m_StringArgument: SetMirrorLq", mirrorPrefab);
            Assert.Contains("m_StringArgument: SetMirrorOff", mirrorPrefab);

            // BrandingSurface shader must use aspect-corrected physical border thickness & ambient cover flanks on wide banners
            string brandSurfaceShader = File.ReadAllText(Path.Combine(mirrorPkgRoot, "Runtime", "Shaders", "VRVideoBrandingSurface.shader"));
            Assert.Contains("ApplySlotAspectCover(", brandSurfaceShader);
            Assert.Contains("SampleAtlasSlotSafe(", brandSurfaceShader);
            Assert.Contains("edgeDistX = min(unitUv.x, 1.0 - unitUv.x) * max(surfAspectSafe, 1.0);", brandSurfaceShader);
            Assert.Contains("edgeDistY = min(unitUv.y, 1.0 - unitUv.y) * max(1.0 / surfAspectSafe, 1.0);", brandSurfaceShader);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", brandSurfaceShader);
        }

        [Fact]
        public void V2220All48CreatorPrefabsSharedMaterialsAndThreeHelperAssetsExist()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string prefabsDir = Path.Combine(pkgDir, "Runtime", "Prefabs");
            string assetsDir = Path.Combine(prefabsDir, "Assets");
            string uiDir = Path.Combine(pkgDir, "Runtime", "UI");
            string setupWinSrc = File.ReadAllText(Path.Combine(pkgDir, "Editor", "VRVideoSetupWindow.cs"));

            // 1. Exact 48 self-contained Quest-safe Creator Prefabs + .meta files
            string[] expectedPrefabs = new string[]
            {
                // 4 Rigs
                "VRVideo_ModernGlass",
                "VRVideo_CinemaConsole",
                "VRVideo_ClubDJDeck",
                "VRVideo_WallMountTV",
                // 4 Core Add-Ons
                "VRVideo_PortableRemote",
                "VRVideo_SecondaryScreen_TV",
                "VRVideo_SpeakerTower_AudioLink",
                "VRVideo_QRStand_Tabletop",
                // 5 Core Club Lightshow
                "VRVideo_MovingHead_Beam",
                "VRVideo_LaserArray_Bar",
                "VRVideo_LED_StrobeBar",
                "VRVideo_Dancefloor_Visualizer",
                "VRVideo_ClubLightshow_TrussRig",
                // 3 Core Branding
                "VRVideo_EventBrand_WallSign",
                "VRVideo_EventBrand_StageBanner",
                "VRVideo_VenueTheme_Controller",
                // 6 Moderation
                "VRVideo_Moderation_Core",
                "VRVideo_ModConsole_CheckInDesk",
                "VRVideo_ModConsole_ControlBooth",
                "VRVideo_Mod_HandheldAndWristband",
                "VRVideo_Mod_ComicWarningRig",
                "VRVideo_Mod_StaffBarrier_And_Banner",
                // 10 NEW Spatial Branding & Merch
                "VRVideo_EventBrand_FloatingLogo",
                "VRVideo_EventBrand_Holo3DCenterpiece",
                "VRVideo_EventBrand_LogoGobo",
                "VRVideo_EventBrand_PhotoWall",
                "VRVideo_EventBrand_SelfieFrame",
                "VRVideo_EventBrand_ConfettiDrop",
                "VRVideo_EventBrand_LedTickerRing",
                "VRVideo_EventBrand_FestivalFlag",
                "VRVideo_EventBrand_WelcomeArch",
                "VRVideo_EventBrand_MerchGlowstick",
                // 10 NEW Venue Furniture, Stage, Karaoke, Panel & Sponsor
                "VRVideo_EventBrand_StandingInfoTotem",
                "VRVideo_Venue_DjBooth_Branded",
                "VRVideo_Venue_BrandedBarCounter",
                "VRVideo_Venue_CinemaAtmosphereRig",
                "VRVideo_Venue_VipLoungeSofa",
                "VRVideo_Venue_CocktailTable_QR",
                "VRVideo_Venue_VipVelvetRope",
                "VRVideo_Venue_KaraokeMicStand",
                "VRVideo_Venue_TalkPanelDesk",
                "VRVideo_Venue_SponsorBackwall",
                // 4 NEW Creator Utility & Add-On Prefabs
                "VRVideo_Addon_ExpoBoothModule",
                "VRVideo_Addon_AudioZoneTrigger",
                "VRVideo_Addon_NowPlayingTickerBoard",
                "VRVideo_Addon_MirrorToggleStation",
                // 2 NEW Branded Club Lightshow Prefabs
                "VRVideo_Lightshow_BrandLaserPillar",
                "VRVideo_Lightshow_SkyNeonRing"
            };

            Assert.Equal(48, expectedPrefabs.Length);
            string[] actualPrefabs = Directory.GetFiles(prefabsDir, "*.prefab", SearchOption.TopDirectoryOnly);
            Assert.Equal(48, actualPrefabs.Length);

            foreach (string prefabName in expectedPrefabs)
            {
                string pPath = Path.Combine(prefabsDir, prefabName + ".prefab");
                string mPath = pPath + ".meta";
                Assert.True(File.Exists(pPath), "Missing baked prefab: " + prefabName + ".prefab");
                Assert.True(File.Exists(mPath), "Missing baked prefab meta: " + prefabName + ".prefab.meta");
                Assert.True(new FileInfo(pPath).Length > 200, "Baked prefab appears empty: " + prefabName);
            }

            // 2. All 9 Branding v2 shared materials + .meta exist and bind their EXACT custom shader GUID (never Unlit/Texture fallback!)
            var expectedBrandMats = new (string MatName, string ShaderFile)[]
            {
                ("VRV_Mat_BrandingSurface.mat", "VRVideoBrandingSurface.shader"),
                ("VRV_Mat_BrandingCutout.mat", "VRVideoBrandingCutout.shader"),
                ("VRV_Mat_BrandingGobo.mat", "VRVideoBrandingGobo.shader"),
                ("VRV_Mat_BrandingPhotoWall.mat", "VRVideoBrandingPhotoWall.shader"),
                ("VRV_Mat_BrandingHolo3D.mat", "VRVideoBrandingHolo3D.shader"),
                ("VRV_Mat_BrandingParticle.mat", "VRVideoBrandingParticle.shader"),
                ("VRV_Mat_BrandingLedTicker.mat", "VRVideoBrandingLedTicker.shader"),
                ("VRV_Mat_BrandingCloth.mat", "VRVideoBrandingCloth.shader"),
                ("VRV_Mat_BrandTintSurface.mat", "VRVideoBrandTintSurface.shader")
            };
            string shadersDir = Path.Combine(pkgDir, "Runtime", "Shaders");
            foreach (var entry in expectedBrandMats)
            {
                string matPath = Path.Combine(assetsDir, entry.MatName);
                Assert.True(File.Exists(matPath), "Missing shared Branding v2 material: " + entry.MatName);
                Assert.True(File.Exists(matPath + ".meta"), "Missing material meta: " + entry.MatName + ".meta");

                string shaderMeta = File.ReadAllText(Path.Combine(shadersDir, entry.ShaderFile + ".meta"));
                Match shaderGuidMatch = Regex.Match(shaderMeta, @"(?m)^guid:\s*([0-9a-fA-F]{32})\s*$");
                Assert.True(shaderGuidMatch.Success, "Missing shader GUID in " + entry.ShaderFile + ".meta");
                string expectedGuid = shaderGuidMatch.Groups[1].Value;

                string matYaml = File.ReadAllText(matPath);
                Assert.Contains("guid: " + expectedGuid, matYaml);
            }

            // 3. All 3 new UI helper scripts have valid .cs.meta + compiled UdonSharp .asset + .asset.meta
            string[] helperNames = new string[]
            {
                "VRVideoAudioZoneTrigger",
                "VRVideoNowPlayingBoard",
                "VRVideoMirrorToggle"
            };
            foreach (string helper in helperNames)
            {
                string csPath = Path.Combine(uiDir, helper + ".cs");
                string csMeta = csPath + ".meta";
                string assetPath = Path.Combine(uiDir, helper + ".asset");
                string assetMeta = assetPath + ".meta";
                Assert.True(File.Exists(csPath), "Missing helper script: " + csPath);
                Assert.True(File.Exists(csMeta), "Missing helper script meta: " + csMeta);
                Assert.True(File.Exists(assetPath), "Missing compiled UdonSharp asset: " + assetPath);
                Assert.True(File.Exists(assetMeta), "Missing compiled UdonSharp asset meta: " + assetMeta);

                string assetYaml = File.ReadAllText(assetPath);
                Assert.DoesNotContain("error CS", assetYaml);
            }

            // 4. Key baked prefab structural contracts
            string confettiYaml = File.ReadAllText(Path.Combine(prefabsDir, "VRVideo_EventBrand_ConfettiDrop.prefab"));
            Assert.Contains("playOnAwake: 0", confettiYaml);
            Assert.Contains("maxNumParticles: 80", confettiYaml);

            string welcomeArchYaml = File.ReadAllText(Path.Combine(prefabsDir, "VRVideo_EventBrand_WelcomeArch.prefab"));
            Assert.Contains("m_Name: WelcomeToast_HUD", welcomeArchYaml);
            Assert.Contains("m_Name: BannerMesh_ArchHeader", welcomeArchYaml);
            Assert.Contains("m_Name: ArchHeader_TiltFrame", welcomeArchYaml);
            Assert.Contains("m_LocalScale: {x: 1.4, y: 0.7, z: 1}", welcomeArchYaml);
            Assert.Contains("m_LocalRotation: {x: -0.1045284", welcomeArchYaml);

            string themeDriverSrc = File.ReadAllText(
                Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Visualizer", "VRVideoVenueThemeDriver.cs"));
            Assert.Contains("t.TransformVector(Vector3.right).magnitude", themeDriverSrc);
            Assert.Contains("t.TransformVector(Vector3.up).magnitude", themeDriverSrc);

            string cinemaRigYaml = File.ReadAllText(Path.Combine(prefabsDir, "VRVideo_Venue_CinemaAtmosphereRig.prefab"));
            string[] expectedLayers = new string[]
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
            foreach (string layerName in expectedLayers)
            {
                Assert.Contains("m_Name: " + layerName, cinemaRigYaml);
            }

            // 5. All 28 sculpted v2.22.x Blender 5.3 FBX models (+ 26 core FBX = 54 total) exist with valid .meta files
            string modelsDir = Path.Combine(prefabsDir, "Models");
            string[] expectedV222Fbx = new string[]
            {
                "VRV_Brand_Holo3DPedestal",
                "VRV_Brand_LogoGoboProjector",
                "VRV_Brand_PhotoWallRig",
                "VRV_Brand_SelfieFrame",
                "VRV_Brand_WelcomeArch",
                "VRV_Brand_StandingTotem",
                "VRV_Brand_FloatingLogoMount",
                "VRV_Brand_ConfettiCannon",
                "VRV_Brand_FestivalFlagPole",
                "VRV_Brand_LedTickerHousing",
                "VRV_Brand_MerchGlowstick",
                "VRV_Venue_BrandedDjBooth",
                "VRV_Venue_BrandedBarCounter",
                "VRV_Venue_VipLoungeSofa",
                "VRV_Venue_CocktailTable",
                "VRV_Venue_VipVelvetRope",
                "VRV_Venue_KaraokeMicStand",
                "VRV_Venue_KaraokeMic",
                "VRV_Venue_TalkPanelDesk",
                "VRV_Venue_SponsorBackwall",
                "VRV_Venue_ExpoBooth",
                "VRV_Venue_CurtainValanceRig",
                "VRV_Addon_MirrorFrame",
                "VRV_Addon_NowPlayingHousing",
                "VRV_Light_BrandLaserPillar",
                "VRV_Light_SkyNeonRing",
                "VRV_Mod_StaffWristband",
                "VRV_Addon_AudioZonePylon"
            };
            foreach (string fbxName in expectedV222Fbx)
            {
                string fbxPath = Path.Combine(modelsDir, fbxName + ".fbx");
                Assert.True(File.Exists(fbxPath), "Missing sculpted FBX model: " + fbxName + ".fbx");
                Assert.True(File.Exists(fbxPath + ".meta"), "Missing sculpted FBX meta: " + fbxName + ".fbx.meta");
                Assert.True(new FileInfo(fbxPath).Length > 4096, "Sculpted FBX model unexpectedly small: " + fbxName);
            }
            Assert.True(Directory.GetFiles(modelsDir, "*.fbx", SearchOption.TopDirectoryOnly).Length >= 54);

            // 6. SetupWindow batchmode & 1-click auto-attach entrypoints
            Assert.Contains("public static void RebuildAllPrefabsBatch()", setupWinSrc);
            Assert.Contains("public static int AutoAttachAllSceneBrandingAndVenueProps(", setupWinSrc);
            Assert.Contains("CreateCompleteBrandingShowcaseKitInScene()", setupWinSrc);
        }
    }
}
