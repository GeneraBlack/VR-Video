using System;
using System.IO;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoFastSyncAndSmoothTests
    {
        private static string FindRepoRoot()
        {
            string dir = AppContext.BaseDirectory;
            for (int i = 0; i < 8 && !string.IsNullOrEmpty(dir); i++)
            {
                if (Directory.Exists(Path.Combine(dir, "packages", "com.vrvideo.player")))
                {
                    return dir;
                }
                DirectoryInfo parent = Directory.GetParent(dir);
                dir = parent != null ? parent.FullName : "";
            }
            throw new DirectoryNotFoundException("Could not locate repository root.");
        }

        [Fact]
        public void ShouldRefreshMetaRevisionDetectsInitialAndChangedRevisions()
        {
            // Zero/negative remote revisions never trigger redundant fetches
            Assert.False(VRVideoRules.ShouldRefreshMetaRevision(false, -1, 0));
            Assert.False(VRVideoRules.ShouldRefreshMetaRevision(true, 5, 0));
            Assert.False(VRVideoRules.ShouldRefreshMetaRevision(true, 5, -3));

            // Unloaded client with positive remote rev refreshes
            Assert.True(VRVideoRules.ShouldRefreshMetaRevision(false, -1, 1));
            Assert.True(VRVideoRules.ShouldRefreshMetaRevision(false, 4, 4));

            // Loaded client skips matching revision and refreshes on mismatch
            Assert.False(VRVideoRules.ShouldRefreshMetaRevision(true, 12, 12));
            Assert.True(VRVideoRules.ShouldRefreshMetaRevision(true, 12, 13));
            Assert.True(VRVideoRules.ShouldRefreshMetaRevision(true, 12, 7));
        }

        [Fact]
        public void ShouldSkipPeriodicMetaPollGuardsRoomActivityAndFreshness()
        {
            // No active room never skips periodic refresh
            Assert.False(VRVideoRules.ShouldSkipPeriodicMetaPoll(false, 1.0f, 15.0f));

            // Fresh room poll within window skips redundant blind fetches
            Assert.True(VRVideoRules.ShouldSkipPeriodicMetaPoll(true, 0.0f, 15.0f));
            Assert.True(VRVideoRules.ShouldSkipPeriodicMetaPoll(true, 5.15f, 15.0f));
            Assert.True(VRVideoRules.ShouldSkipPeriodicMetaPoll(true, 15.0f, 15.0f));

            // Stale or negative elapsed time falls back to periodic refresh
            Assert.False(VRVideoRules.ShouldSkipPeriodicMetaPoll(true, 15.1f, 15.0f));
            Assert.False(VRVideoRules.ShouldSkipPeriodicMetaPoll(true, -0.5f, 15.0f));
            Assert.False(VRVideoRules.ShouldSkipPeriodicMetaPoll(true, 2.0f, 0.0f));
        }

        [Fact]
        public void ComputeSmoothDampFactorConvergesMonotonicallyAndClamps()
        {
            Assert.Equal(1.0f, VRVideoRules.ComputeSmoothDampFactor(0.016f, 0.0f), 4);
            Assert.Equal(1.0f, VRVideoRules.ComputeSmoothDampFactor(0.016f, 0.005f), 4);
            Assert.Equal(0.0f, VRVideoRules.ComputeSmoothDampFactor(0.0f, 1.0f), 4);
            Assert.Equal(0.0f, VRVideoRules.ComputeSmoothDampFactor(-0.1f, 1.0f), 4);

            float stepSmall = VRVideoRules.ComputeSmoothDampFactor(0.016f, 0.85f);
            float stepLarger = VRVideoRules.ComputeSmoothDampFactor(0.050f, 0.85f);
            Assert.InRange(stepSmall, 0.01f, 0.25f);
            Assert.True(stepLarger > stepSmall);

            // Integrating 60 steps over 1.0s at 0.85s fade reaches >99% convergence
            float cur = 0.0f;
            for (int i = 0; i < 60; i++)
            {
                float t = VRVideoRules.ComputeSmoothDampFactor(1.0f / 60.0f, 0.85f);
                cur = cur + (1.0f - cur) * t;
            }
            Assert.True(cur > 0.99f, $"Expected smooth convergence > 0.99, got {cur}");
        }

        [Fact]
        public void ComputeSoftSwitchDelaySecondsRespectsPlaybackAndCooldown()
        {
            Assert.Equal(0.0f, VRVideoRules.ComputeSoftSwitchDelaySeconds(false, 0.0f, 0.22f), 4);
            Assert.Equal(0.0f, VRVideoRules.ComputeSoftSwitchDelaySeconds(true, 0.0f, 0.0f), 4);
            Assert.Equal(0.22f, VRVideoRules.ComputeSoftSwitchDelaySeconds(true, 0.0f, 0.22f), 4);
            Assert.Equal(0.22f, VRVideoRules.ComputeSoftSwitchDelaySeconds(true, 0.10f, 0.22f), 4);
            Assert.Equal(0.0f, VRVideoRules.ComputeSoftSwitchDelaySeconds(true, 0.22f, 0.22f), 4);
            Assert.Equal(0.0f, VRVideoRules.ComputeSoftSwitchDelaySeconds(true, 3.0f, 0.22f), 4);
        }

        [Fact]
        public void ModifiedUnityScriptsArePureAsciiAndExposeFastSyncContracts()
        {
            string root = FindRepoRoot();
            string pkg = Path.Combine(root, "packages", "com.vrvideo.player");
            string[] files =
            {
                Path.Combine(pkg, "Runtime", "Core", "VRVideoRules.cs"),
                Path.Combine(pkg, "Runtime", "Core", "VRVideoRemoteClient.cs"),
                Path.Combine(pkg, "Runtime", "Core", "VRVideoPlayerCore.cs"),
                Path.Combine(pkg, "Runtime", "Core", "VRVideoScreenManager.cs"),
                Path.Combine(pkg, "Runtime", "Core", "VRVideoAudioLinkBridge.cs"),
                Path.Combine(pkg, "Runtime", "Visualizer", "VRVideoVenueThemeDriver.cs"),
                Path.Combine(pkg, "Runtime", "Visualizer", "VRVideoClubLightshowDriver.cs"),
                Path.Combine(pkg, "Editor", "VRVideoSetupWindow.cs")
            };

            foreach (string path in files)
            {
                Assert.True(File.Exists(path), $"Expected Unity script at {path}");
                string text = File.ReadAllText(path);
                for (int i = 0; i < text.Length; i++)
                {
                    Assert.True(text[i] <= 127, $"Non-ASCII char (U+{(int)text[i]:X4}) in {Path.GetFileName(path)} at index {i}");
                }
            }

            string coreSrc = File.ReadAllText(Path.Combine(pkg, "Runtime", "Core", "VRVideoPlayerCore.cs"));
            Assert.Contains("ROOM_POLL_INTERVAL_SECONDS = 5.15f", coreSrc);
            Assert.Contains("_ExecuteSoftSwitchLoad", coreSrc);
            Assert.Contains("_ExecuteSoftPause", coreSrc);
            Assert.Contains("SetVolumeSmooth", coreSrc);
            Assert.Contains("SetShowBrightnessMultiplierSmooth", coreSrc);

            string remoteSrc = File.ReadAllText(Path.Combine(pkg, "Runtime", "Core", "VRVideoRemoteClient.cs"));
            Assert.Contains("public VRCUrl bootstrapUrl;", remoteSrc);
            Assert.Contains("ParseBootstrapJson", remoteSrc);
            Assert.Contains("\"metaRevs\"", remoteSrc);
            Assert.Contains("ShouldSkipPeriodicMetaPoll", remoteSrc);

            string themeSrc = File.ReadAllText(Path.Combine(pkg, "Runtime", "Visualizer", "VRVideoVenueThemeDriver.cs"));
            Assert.Contains("defaultThemeFadeSeconds", themeSrc);
            Assert.Contains("StepThemeTransition", themeSrc);
            Assert.Contains("!_themeTransitionActive", themeSrc);
        }

        [Fact]
        public void IsAutoDjSubmitterMatchesCaseInsensitiveAndRejectsOthers()
        {
            Assert.True(VRVideoRules.IsAutoDjSubmitter("Auto-DJ"));
            Assert.True(VRVideoRules.IsAutoDjSubmitter("auto-dj"));
            Assert.True(VRVideoRules.IsAutoDjSubmitter("  AUTO-DJ  "));

            Assert.False(VRVideoRules.IsAutoDjSubmitter(null));
            Assert.False(VRVideoRules.IsAutoDjSubmitter(""));
            Assert.False(VRVideoRules.IsAutoDjSubmitter("Schedule"));
            Assert.False(VRVideoRules.IsAutoDjSubmitter("Auto-DJ Bot"));
            Assert.False(VRVideoRules.IsAutoDjSubmitter("Guest"));
        }

        [Fact]
        public void SelectInitialRoomAutoStartIndexStartsAutoDjAndEventSyncButSkipsStaleUserHistory()
        {
            // Empty or null queue -> -1
            Assert.Equal(-1, VRVideoRules.SelectInitialRoomAutoStartIndex(false, 0.0, null, null, null, 0));
            Assert.Equal(-1, VRVideoRules.SelectInitialRoomAutoStartIndex(false, 0.0, new int[0], new bool[0], new string[0], 0));

            // Single Auto-DJ track with eventSync OFF (the exact server Auto-DJ payload) -> auto-starts!
            Assert.Equal(
                0,
                VRVideoRules.SelectInitialRoomAutoStartIndex(
                    false,
                    0.0,
                    new int[] { 1 },
                    new bool[] { true },
                    new string[] { "Auto-DJ" },
                    1));

            // Auto-DJ is the latest item (seq == maxSeq) after an older item -> auto-starts Auto-DJ!
            Assert.Equal(
                1,
                VRVideoRules.SelectInitialRoomAutoStartIndex(
                    false,
                    0.0,
                    new int[] { 2, 5 },
                    new bool[] { false, true },
                    new string[] { "Alice", "Auto-DJ" },
                    2));

            // Old buried Auto-DJ behind a newer manual user item (eventSync OFF) -> skip stale history (-1)
            Assert.Equal(
                -1,
                VRVideoRules.SelectInitialRoomAutoStartIndex(
                    false,
                    0.0,
                    new int[] { 1, 3 },
                    new bool[] { true, true },
                    new string[] { "Auto-DJ", "Alice" },
                    2));

            // Stale manual user items only (eventSync OFF) -> skip stale history (-1)
            Assert.Equal(
                -1,
                VRVideoRules.SelectInitialRoomAutoStartIndex(
                    false,
                    0.0,
                    new int[] { 4 },
                    new bool[] { true },
                    new string[] { "Alice" },
                    1));

            // Event-Sync watch party active -> picks latest playNow item (or fallback index 0)
            Assert.Equal(
                1,
                VRVideoRules.SelectInitialRoomAutoStartIndex(
                    true,
                    1798485000.0,
                    new int[] { 1, 2 },
                    new bool[] { false, true },
                    new string[] { "Alice", "Host" },
                    2));
            Assert.Equal(
                0,
                VRVideoRules.SelectInitialRoomAutoStartIndex(
                    true,
                    1798485000.0,
                    new int[] { 1, 2 },
                    new bool[] { false, false },
                    new string[] { "Alice", "Host" },
                    2));
        }

        [Fact]
        public void BootstrapParsesCatalogAndServerListsBeforeConfigAndPrioritizesRoomSync()
        {
            string root = FindRepoRoot();
            string pkg = Path.Combine(root, "packages", "com.vrvideo.player");
            string remoteSrc = File.ReadAllText(Path.Combine(pkg, "Runtime", "Core", "VRVideoRemoteClient.cs"));
            string coreSrc = File.ReadAllText(Path.Combine(pkg, "Runtime", "Core", "VRVideoPlayerCore.cs"));

            int parseBootstrapStart = remoteSrc.IndexOf("private void ParseBootstrapJson(", StringComparison.Ordinal);
            Assert.True(parseBootstrapStart >= 0);
            int parseBootstrapEnd = remoteSrc.IndexOf("private void ParseConfigJson(", parseBootstrapStart, StringComparison.Ordinal);
            Assert.True(parseBootstrapEnd > parseBootstrapStart);
            string bootstrapBody = remoteSrc.Substring(parseBootstrapStart, parseBootstrapEnd - parseBootstrapStart);

            int catIdx = bootstrapBody.IndexOf("ParseCatalogDict(", StringComparison.Ordinal);
            int slIdx = bootstrapBody.IndexOf("ParseServerListIndexDict(", StringComparison.Ordinal);
            int cfgIdx = bootstrapBody.IndexOf("ParseConfigDict(", StringComparison.Ordinal);
            Assert.True(catIdx >= 0 && slIdx >= 0 && cfgIdx >= 0);
            Assert.True(catIdx < cfgIdx, "ParseBootstrapJson must parse catalog BEFORE config to avoid redundant FetchCatalog().");
            Assert.True(slIdx < cfgIdx, "ParseBootstrapJson must parse serverListsIndex BEFORE config to avoid redundant FetchServerListIndex().");

            Assert.Contains("RemoveQueuedStringKind(STR_KIND_CONFIG);", remoteSrc);
            Assert.Contains("RemoveQueuedStringKind(STR_KIND_CATALOG);", remoteSrc);
            Assert.Contains("RemoveQueuedStringKind(STR_KIND_SL_INDEX);", remoteSrc);
            Assert.Contains("FetchServerListPageWithPriority(initialPage, STR_PRIO_BACKGROUND);", remoteSrc);
            Assert.Contains("VRVideoRules.SelectInitialRoomAutoStartIndex(", coreSrc);
        }
    }
}
