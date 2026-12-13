using System;
using System.IO;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoRulesTests
    {
        [Theory]
        [InlineData("https://cdn.example.com/song.mp3", true)]
        [InlineData("https://cdn.example.com/music/track.OGG?token=abc", true)]
        [InlineData("https://cdn.example.com/audio.flac#section", true)]
        [InlineData("https://media.ns8.tld/api/v1/r/android?u=abc&media=audio", true)]
        [InlineData("https://cdn.example.com/video.mp4", false)]
        [InlineData("https://www.youtube.com/watch?v=dQw4w9WgXcQ", false)]
        public void DetectsAudioOnlyUrls(string url, bool expected)
        {
            Assert.Equal(expected, VRVideoRules.IsAudioOnlyUrl(url, VRVideoRules.GetDefaultAudioExtensions()));
        }

        [Fact]
        public void SupportsRemoteUpdatedAudioExtensions()
        {
            string[] custom = new string[] { ".weba", ".mp3" };
            Assert.True(VRVideoRules.IsAudioOnlyUrl("https://cdn.example.com/stream.weba", custom));
            Assert.False(VRVideoRules.IsAudioOnlyUrl("https://cdn.example.com/stream.ogg", custom));
        }

        [Theory]
        [InlineData("https://stream.example.com/live/index.m3u8", true)]
        [InlineData("https://www.twitch.tv/monstercat", true)]
        [InlineData("rtsp://stream.example.com/feed", true)]
        [InlineData("https://cdn.example.com/movie.mp4", false)]
        public void DetectsLiveStreamUrls(string url, bool expected)
        {
            Assert.Equal(expected, VRVideoRules.IsLiveStreamUrl(url));
        }

        [Fact]
        public void AudioOnlyPrefersAvProForCrossPlatformAudioStreamSupportAndAudioLink()
        {
            int backend = VRVideoRules.ResolveBackend(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.MEDIA_AUDIO,
                "https://cdn.example.com/song.mp3",
                VRVideoRules.BACKEND_UNITY,
                null,
                null,
                hasAvPro: true,
                hasUnity: true);

            Assert.Equal(VRVideoRules.BACKEND_AVPRO, backend);
        }

        [Fact]
        public void LiveStreamsPreferAvProBackend()
        {
            int backend = VRVideoRules.ResolveBackend(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.MEDIA_LIVE,
                "https://www.twitch.tv/channel",
                VRVideoRules.BACKEND_UNITY,
                null,
                null,
                hasAvPro: true,
                hasUnity: true);

            Assert.Equal(VRVideoRules.BACKEND_AVPRO, backend);
        }

        [Fact]
        public void DomainOverridesFromRemoteConfigTakePrecedenceOverPlatformDefault()
        {
            int backend = VRVideoRules.ResolveBackend(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.MEDIA_VIDEO,
                "https://sub.custom.tv/video",
                VRVideoRules.BACKEND_AVPRO,
                new string[] { "custom.tv" },
                new int[] { VRVideoRules.BACKEND_UNITY },
                hasAvPro: true,
                hasUnity: true);

            Assert.Equal(VRVideoRules.BACKEND_UNITY, backend);
        }

        [Fact]
        public void FallbackSwitchesBetweenAvProAndUnityVideo()
        {
            Assert.Equal(VRVideoRules.BACKEND_UNITY, VRVideoRules.GetFallbackBackend(VRVideoRules.BACKEND_AVPRO, true, true));
            Assert.Equal(VRVideoRules.BACKEND_AVPRO, VRVideoRules.GetFallbackBackend(VRVideoRules.BACKEND_UNITY, true, true));
            Assert.Equal(VRVideoRules.BACKEND_AVPRO, VRVideoRules.GetFallbackBackend(VRVideoRules.BACKEND_AVPRO, true, false));
        }

        [Fact]
        public void ComputesSyncedTimeWithLoopAndPauseCorrectly()
        {
            float playing = VRVideoRules.ComputeTargetTime(100.0, 125.5, false, 0f, 180f, false);
            Assert.Equal(25.5f, playing, 2);

            float looped = VRVideoRules.ComputeTargetTime(100.0, 290.0, false, 0f, 180f, true);
            Assert.Equal(10.0f, looped, 2);

            float paused = VRVideoRules.ComputeTargetTime(100.0, 290.0, true, 42.25f, 180f, false);
            Assert.Equal(42.25f, paused, 2);

            float clamped = VRVideoRules.ComputeTargetTime(100.0, 500.0, false, 0f, 180f, false);
            Assert.Equal(180f, clamped, 2);
        }

        [Fact]
        public void DriftCorrectionSkipsLiveStreamsAndRespectsThreshold()
        {
            Assert.False(VRVideoRules.ShouldCorrectDrift(10f, 11.5f, 2.5f, false));
            Assert.True(VRVideoRules.ShouldCorrectDrift(10f, 13.0f, 2.5f, false));
            Assert.False(VRVideoRules.ShouldCorrectDrift(10f, 50.0f, 2.5f, true));

            // Loop seam: 179.5s vs 0.4s on a 180s video is only 0.9s apart, not 179.1s!
            Assert.False(VRVideoRules.ShouldCorrectDriftLoopAware(179.5f, 0.4f, 2.5f, false, true, 180f));
            Assert.True(VRVideoRules.ShouldCorrectDriftLoopAware(175.0f, 0.4f, 2.5f, false, true, 180f));
        }

        [Fact]
        public void PermissionRulesMatchLockModes()
        {
            Assert.True(VRVideoRules.CanControl(VRVideoRules.LOCK_EVERYONE, false, false));
            Assert.False(VRVideoRules.CanControl(VRVideoRules.LOCK_MASTER, false, false));
            Assert.True(VRVideoRules.CanControl(VRVideoRules.LOCK_MASTER, true, false));
            Assert.True(VRVideoRules.CanControl(VRVideoRules.LOCK_MASTER, false, true));
            Assert.False(VRVideoRules.CanControl(VRVideoRules.LOCK_INSTANCE_OWNER, true, false));
            Assert.True(VRVideoRules.CanControl(VRVideoRules.LOCK_INSTANCE_OWNER, false, true));
        }

        [Fact]
        public void FormatsTimeForVodAndLive()
        {
            Assert.Equal("03:05", VRVideoRules.FormatTime(185f));
            Assert.Equal("1:02:03", VRVideoRules.FormatTime(3723f));
            Assert.Equal("LIVE", VRVideoRules.FormatTime(float.PositiveInfinity));
        }

        [Theory]
        [InlineData("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ")]
        [InlineData("https://youtu.be/dQw4w9WgXcQ?t=42", "dQw4w9WgXcQ")]
        [InlineData("https://m.youtube.com/watch?feature=share&v=aqz-KE-bpKQ&t=10", "aqz-KE-bpKQ")]
        [InlineData("https://www.youtube.com/shorts/AbCdEf12345", "AbCdEf12345")]
        [InlineData("https://www.youtube.com/live/XyZ98765432?si=abc", "XyZ98765432")]
        [InlineData("https://cdn.example.com/song.mp3", "")]
        public void ExtractsYouTubeVideoIdsForFallbackMatching(string url, string expectedId)
        {
            Assert.Equal(expectedId, VRVideoRules.ExtractYouTubeVideoId(url));
        }

        [Fact]
        public void MatchesDirectUrlsToNs8CatalogFallbackSlotsAcrossYouTubeVariants()
        {
            string[] catalogSources = new string[]
            {
                "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
                "https://CDN.Example.com/audio/demo.mp3/"
            };
            int[] catalogSlots = new int[] { 7, 12 };

            Assert.Equal(7, VRVideoRules.FindMatchingSlot("https://youtu.be/aqz-KE-bpKQ?t=15", catalogSources, catalogSlots, 2));
            Assert.Equal(12, VRVideoRules.FindMatchingSlot("https://cdn.example.com/audio/demo.mp3", catalogSources, catalogSlots, 2));
            Assert.Equal(-1, VRVideoRules.FindMatchingSlot("https://example.org/unknown.mp4", catalogSources, catalogSlots, 2));
        }

        [Fact]
        public void ComputesServerListPageAndFindsSlotIndex()
        {
            Assert.Equal(0, VRVideoRules.ComputeServerListPage(0));
            Assert.Equal(0, VRVideoRules.ComputeServerListPage(63));
            Assert.Equal(1, VRVideoRules.ComputeServerListPage(64));
            Assert.Equal(31, VRVideoRules.ComputeServerListPage(2047));
            Assert.Equal(31, VRVideoRules.ComputeServerListPage(9999));

            int[] slots = new int[] { 64, 65, 72 };
            Assert.Equal(2, VRVideoRules.FindServerListItemIndexBySlot(slots, 3, 72));
            Assert.Equal(-1, VRVideoRules.FindServerListItemIndexBySlot(slots, 3, 99));
        }

        internal static string FindRepoRoot()
        {
            DirectoryInfo dir = new DirectoryInfo(AppContext.BaseDirectory);
            while (dir != null)
            {
                if (Directory.Exists(Path.Combine(dir.FullName, "packages", "com.vrvideo.player")))
                {
                    return dir.FullName;
                }
                dir = dir.Parent;
            }
            throw new DirectoryNotFoundException("Could not locate VR-Video repository root from " + AppContext.BaseDirectory);
        }

        [Fact]
        public void RuntimeUdonSharpScriptsContainNoForbiddenConstructs()
        {
            string repoRoot = FindRepoRoot();
            string runtimeDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime");
            Assert.True(Directory.Exists(runtimeDir), "Runtime directory not found: " + runtimeDir);

            string[] files = Directory.GetFiles(runtimeDir, "*.cs", SearchOption.AllDirectories);
            Assert.NotEmpty(files);

            string[] forbidden = new string[]
            {
                "using System.Linq",
                "using System.Collections.Generic",
                "async ",
                "await ",
                "new VRCUrl(",
                "try\n",
                "try\r\n",
                "try {",
                "catch (",
                "List<",
                "Dictionary<",
                "ToLowerInvariant(",
                "StringComparison.",
                "static readonly "
            };

            foreach (string file in files)
            {
                string content = File.ReadAllText(file);
                foreach (string bad in forbidden)
                {
                    Assert.DoesNotContain(bad, content);
                }
                Assert.False(
                    Regex.IsMatch(content, @"(?<![A-Za-z0-9_])Shader\.PropertyToID\("),
                    "Use VRCShader.PropertyToID instead of Shader.PropertyToID in UdonSharp: " + file);
            }
        }
    }
}
