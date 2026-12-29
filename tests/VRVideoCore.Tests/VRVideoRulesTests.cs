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
        [InlineData("https://stream.example.com/live/index.m3u8?token=abc", true)]
        [InlineData("rtsp://stream.example.com/feed", true)]
        [InlineData("rtmp://live.example.com/app/streamkey", true)]
        [InlineData("https://www.twitch.tv/monstercat", true)]
        [InlineData("https://twitch.tv/bobross", true)]
        [InlineData("https://www.twitch.tv/bobross", true)]
        [InlineData("https://www.twitch.tv/bobross/", true)]
        [InlineData("https://m.twitch.tv/bobross", true)]
        [InlineData("twitch.tv/bobross", true)]
        [InlineData("m.twitch.tv/bobross", true)]
        [InlineData("https://clips.twitch.tv/FancyClip", false)]
        [InlineData("clips.twitch.tv/FancyClip", false)]
        [InlineData("https://www.twitch.tv/videos/12345", false)]
        [InlineData("https://twitch.tv/videos/12345", false)]
        [InlineData("https://www.twitch.tv/bobross/clip/Abc", false)]
        [InlineData("https://www.twitch.tv/bobross/video/98765", false)]
        [InlineData("https://www.twitch.tv/clip/Abc", false)]
        [InlineData("https://www.twitch.tv/collections/abc123", false)]
        [InlineData("https://www.twitch.tv/directory", false)]
        [InlineData("https://www.twitch.tv/directory/following", false)]
        [InlineData("https://www.twitch.tv/search?term=vrchat", false)]
        [InlineData("https://www.twitch.tv/", false)]
        [InlineData("https://kick.com/streamer", true)]
        [InlineData("https://www.kick.com/streamer", true)]
        [InlineData("https://kick.com/video/123", false)]
        [InlineData("https://kick.com/clip/123", false)]
        [InlineData("https://kick.com/streamer/video/123", false)]
        [InlineData("https://kick.com/streamer/clip/abc", false)]
        [InlineData("https://kick.com/", false)]
        [InlineData("https://www.youtube.com/@LofiGirl/live", true)]
        [InlineData("https://www.youtube.com/@LofiGirl/live/", true)]
        [InlineData("https://m.youtube.com/@LofiGirl/live", true)]
        [InlineData("https://youtube.com/live/xyz", true)]
        [InlineData("https://www.youtube.com/live/abc123?si=token", true)]
        [InlineData("https://www.youtube.com/watch?v=abc", false)]
        [InlineData("https://m.youtube.com/watch?v=abc", false)]
        [InlineData("https://www.youtube.com/shorts/abc123", false)]
        [InlineData("https://www.youtube.com/playlist?list=PL123", false)]
        [InlineData("https://www.youtube.com/", false)]
        [InlineData("https://cdn.example.com/movie.mp4", false)]
        public void DetectsLiveStreamUrls(string url, bool expected)
        {
            Assert.Equal(expected, VRVideoRules.IsLiveStreamUrl(url));
        }

        [Theory]
        [InlineData("https://www.twitch.tv/bobross", VRVideoRules.MEDIA_LIVE)]
        [InlineData("https://m.twitch.tv/bobross", VRVideoRules.MEDIA_LIVE)]
        [InlineData("https://kick.com/streamer", VRVideoRules.MEDIA_LIVE)]
        [InlineData("https://www.youtube.com/@LofiGirl/live", VRVideoRules.MEDIA_LIVE)]
        [InlineData("https://www.youtube.com/live/xyz", VRVideoRules.MEDIA_LIVE)]
        [InlineData("https://clips.twitch.tv/FancyClip", VRVideoRules.MEDIA_VIDEO)]
        [InlineData("https://www.twitch.tv/videos/12345", VRVideoRules.MEDIA_VIDEO)]
        [InlineData("https://www.twitch.tv/bobross/clip/Abc", VRVideoRules.MEDIA_VIDEO)]
        [InlineData("https://kick.com/video/123", VRVideoRules.MEDIA_VIDEO)]
        [InlineData("https://www.youtube.com/watch?v=abc", VRVideoRules.MEDIA_VIDEO)]
        public void DetectsMediaTypeDistinguishingLiveChannelsFromVodsAndClips(string url, int expectedMediaType)
        {
            Assert.Equal(
                expectedMediaType,
                VRVideoRules.DetectMediaType(url, VRVideoRules.MEDIA_VIDEO, VRVideoRules.GetDefaultAudioExtensions()));
        }

        [Theory]
        [InlineData("https://www.twitch.tv/bobross", VRVideoRules.PLATFORM_PC, VRVideoRules.BACKEND_AVPRO)]
        [InlineData("https://www.twitch.tv/bobross", VRVideoRules.PLATFORM_ANDROID, VRVideoRules.BACKEND_UNITY)]
        [InlineData("https://www.twitch.tv/bobross", VRVideoRules.PLATFORM_IOS, VRVideoRules.BACKEND_UNITY)]
        [InlineData("https://m.twitch.tv/bobross", VRVideoRules.PLATFORM_ANDROID, VRVideoRules.BACKEND_UNITY)]
        [InlineData("https://www.youtube.com/@LofiGirl/live", VRVideoRules.PLATFORM_ANDROID, VRVideoRules.BACKEND_UNITY)]
        [InlineData("https://www.youtube.com/live/xyz", VRVideoRules.PLATFORM_IOS, VRVideoRules.BACKEND_UNITY)]
        public void LiveChannelsRouteToAvProAcrossPcAndroidAndIos(string url, int platform, int platformDefaultBackend)
        {
            Assert.True(platform >= VRVideoRules.PLATFORM_PC && platform <= VRVideoRules.PLATFORM_IOS);
            int mediaType = VRVideoRules.DetectMediaType(url, VRVideoRules.MEDIA_VIDEO, VRVideoRules.GetDefaultAudioExtensions());
            Assert.Equal(VRVideoRules.MEDIA_LIVE, mediaType);

            int backendFromMediaType = VRVideoRules.ResolveBackend(
                VRVideoRules.BACKEND_AUTO,
                mediaType,
                url,
                platformDefaultBackend,
                new string[] { "twitch.tv", "youtube.com" },
                new int[] { VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_UNITY },
                hasAvPro: true,
                hasUnity: true);
            Assert.Equal(VRVideoRules.BACKEND_AVPRO, backendFromMediaType);

            int backendFromUrlOnly = VRVideoRules.ResolveBackend(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.MEDIA_VIDEO,
                url,
                platformDefaultBackend,
                null,
                null,
                hasAvPro: true,
                hasUnity: true);
            Assert.Equal(VRVideoRules.BACKEND_AVPRO, backendFromUrlOnly);
        }

        [Theory]
        [InlineData("https://clips.twitch.tv/FancyClip", VRVideoRules.BACKEND_AVPRO, VRVideoRules.BACKEND_AVPRO)]
        [InlineData("https://clips.twitch.tv/FancyClip", VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_UNITY)]
        [InlineData("https://www.twitch.tv/videos/12345", VRVideoRules.BACKEND_AVPRO, VRVideoRules.BACKEND_AVPRO)]
        [InlineData("https://www.twitch.tv/videos/12345", VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_UNITY)]
        [InlineData("https://www.twitch.tv/bobross/clip/Abc", VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_UNITY)]
        public void TwitchVodAndClipsTreatAsVideoAndRespectPlatformDefaultBackend(
            string url,
            int platformDefaultBackend,
            int expectedBackend)
        {
            int mediaType = VRVideoRules.DetectMediaType(url, VRVideoRules.MEDIA_VIDEO, VRVideoRules.GetDefaultAudioExtensions());
            Assert.Equal(VRVideoRules.MEDIA_VIDEO, mediaType);

            int backend = VRVideoRules.ResolveBackend(
                VRVideoRules.BACKEND_AUTO,
                mediaType,
                url,
                platformDefaultBackend,
                null,
                null,
                hasAvPro: true,
                hasUnity: true);
            Assert.Equal(expectedBackend, backend);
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

            // Approval mode: Master/InstanceOwner control directly, guests submit to pending queue
            Assert.False(VRVideoRules.CanControl(VRVideoRules.LOCK_APPROVAL, false, false));
            Assert.True(VRVideoRules.CanControl(VRVideoRules.LOCK_APPROVAL, true, false));
            Assert.True(VRVideoRules.CanControl(VRVideoRules.LOCK_APPROVAL, false, true));

            Assert.True(VRVideoRules.CanSubmitPending(VRVideoRules.LOCK_APPROVAL, false, false));
            Assert.False(VRVideoRules.CanSubmitPending(VRVideoRules.LOCK_APPROVAL, true, false));
            Assert.False(VRVideoRules.CanSubmitPending(VRVideoRules.LOCK_APPROVAL, false, true));
            Assert.False(VRVideoRules.CanSubmitPending(VRVideoRules.LOCK_EVERYONE, false, false));
            Assert.False(VRVideoRules.CanSubmitPending(VRVideoRules.LOCK_MASTER, false, false));
            Assert.False(VRVideoRules.CanSubmitPending(VRVideoRules.LOCK_INSTANCE_OWNER, false, false));
        }

        [Fact]
        public void FeatureConstantsHaveExpectedValues()
        {
            Assert.Equal(3, VRVideoRules.LOCK_APPROVAL);
            Assert.Equal(512, VRVideoRules.MAX_ROOMS);
            Assert.Equal(512, VRVideoRules.MAX_DYNAMIC_SLOTS);
            Assert.Equal(16, VRVideoRules.MAX_ROOM_SLOTS);
            Assert.Equal(8, VRVideoRules.MAX_PENDING_QUEUE);
            Assert.Equal(0, VRVideoRules.STEREO_2D);
            Assert.Equal(1, VRVideoRules.STEREO_SBS);
            Assert.Equal(2, VRVideoRules.STEREO_OU);
            Assert.Equal(0, VRVideoRules.ASPECT_AUTO);
            Assert.Equal(1, VRVideoRules.ASPECT_16_9);
            Assert.Equal(2, VRVideoRules.ASPECT_21_9);
            Assert.Equal(3, VRVideoRules.ASPECT_4_3);
            Assert.Equal(4, VRVideoRules.ASPECT_9_16);
            Assert.Equal(5, VRVideoRules.ASPECT_FILL);
            Assert.Equal(6, VRVideoRules.ASPECT_MODE_COUNT);
            Assert.Equal(5, VRVideoRules.VIS_MODE_COUNT);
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

        [Fact]
        public void SelectNextQueueIndexPerformsRoundRobinWhenFairQueueEnabled()
        {
            // Empty queue
            Assert.Equal(-1, VRVideoRules.SelectNextQueueIndex(new int[0], 0, -1, true));
            Assert.Equal(-1, VRVideoRules.SelectNextQueueIndex(null, 0, 1, false));

            // Disabled fair queue always picks FIFO index 0
            int[] owners = new int[] { 10, 10, 20, 30 };
            Assert.Equal(0, VRVideoRules.SelectNextQueueIndex(owners, 4, 10, false));

            // No prior owner starts at index 0
            Assert.Equal(0, VRVideoRules.SelectNextQueueIndex(owners, 4, -1, true));

            // Full round-robin simulation: Player 10 queued 3 tracks, Player 20 queued 2, Player 30 queued 1
            int[] simOwners = new int[] { 10, 10, 10, 20, 20, 30 };
            int[] simTrackIds = new int[] { 101, 102, 103, 201, 202, 301 };
            int simCount = 6;
            int lastOwner = 10; // Assume Player 10 just finished a track

            int[] expectedPlayOrder = new int[] { 201, 301, 101, 202, 102, 103 };
            for (int step = 0; step < expectedPlayOrder.Length; step++)
            {
                int pick = VRVideoRules.SelectNextQueueIndex(simOwners, simCount, lastOwner, true);
                Assert.True(pick >= 0 && pick < simCount);
                Assert.Equal(expectedPlayOrder[step], simTrackIds[pick]);

                lastOwner = simOwners[pick];
                for (int i = pick + 1; i < simCount; i++)
                {
                    simOwners[i - 1] = simOwners[i];
                    simTrackIds[i - 1] = simTrackIds[i];
                }
                simCount--;
            }

            // Single owner remaining falls back to FIFO index 0
            int[] singleOwner = new int[] { 7, 7, 7 };
            Assert.Equal(0, VRVideoRules.SelectNextQueueIndex(singleOwner, 3, 7, true));

            // Unsorted player IDs still cycle fairly and wrap cleanly
            int[] unsorted = new int[] { 50, 10, 50, 30 };
            Assert.Equal(0, VRVideoRules.SelectNextQueueIndex(unsorted, 4, 30, true)); // 50 > 30
            Assert.Equal(1, VRVideoRules.SelectNextQueueIndex(unsorted, 4, 50, true)); // wrap to 10
        }

        [Theory]
        [InlineData(0, 0.5f, 1)]
        [InlineData(1, 0.5f, 1)]
        [InlineData(2, 0.5f, 1)]
        [InlineData(3, 0.5f, 2)]
        [InlineData(4, 0.5f, 2)]
        [InlineData(5, 0.5f, 3)]
        [InlineData(10, 0.5f, 5)]
        [InlineData(10, 0.51f, 6)]
        [InlineData(5, 1.0f, 5)]
        [InlineData(5, 2.0f, 5)]
        [InlineData(5, 0.0f, 3)]
        [InlineData(10, 0.01f, 1)]
        public void ComputeSkipVotesNeededUsesCeilWithMinimumOne(int activePlayers, float ratio, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ComputeSkipVotesNeeded(activePlayers, ratio));
        }

        [Fact]
        public void ComputeSkipVotesNeededHandlesNaNAndInfinitySafely()
        {
            Assert.Equal(3, VRVideoRules.ComputeSkipVotesNeeded(5, float.NaN));
            Assert.Equal(3, VRVideoRules.ComputeSkipVotesNeeded(5, float.PositiveInfinity));
        }

        [Fact]
        public void CountActiveVotersFiltersDisconnectedAndDuplicateVoters()
        {
            int[] activePlayers = new int[] { 1, 2, 4, 7, 99 };

            // Voter 3 left the instance, voter 2 appears twice, tail element 99 beyond voterCount=4 is ignored
            int[] voters = new int[] { 1, 2, 3, 2, 99 };
            Assert.Equal(2, VRVideoRules.CountActiveVoters(voters, 4, activePlayers, 4));

            // All active unique voters counted
            int[] allActive = new int[] { 1, 4, 7 };
            Assert.Equal(3, VRVideoRules.CountActiveVoters(allActive, 3, activePlayers, 4));

            // Null / empty safety
            Assert.Equal(0, VRVideoRules.CountActiveVoters(null, 3, activePlayers, 4));
            Assert.Equal(0, VRVideoRules.CountActiveVoters(voters, 0, activePlayers, 4));
            Assert.Equal(0, VRVideoRules.CountActiveVoters(voters, 3, null, 4));
            Assert.Equal(0, VRVideoRules.CountActiveVoters(voters, 3, activePlayers, 0));
        }

        [Fact]
        public void FindSubtitleCueIndexSupportsHintBinarySearchAndEdgeCases()
        {
            float[] starts = new float[] { 1.0f, 3.0f, 5.0f, 10.0f };
            float[] ends = new float[] { 2.5f, 5.0f, 7.0f, 12.0f };

            // Null / empty / NaN / Infinity
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(null, ends, 4, 1.5f, -1));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, null, 4, 1.5f, -1));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 0, 1.5f, -1));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, float.NaN, 0));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, float.PositiveInfinity, 0));

            // Boundaries: before first, exact start, mid, gap, back-to-back seam, after last
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 0.5f, -1));
            Assert.Equal(0, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 1.0f, -1));
            Assert.Equal(0, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 2.49f, 0));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 2.5f, 0)); // Gap [2.5, 3.0)
            Assert.Equal(1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 3.0f, 0)); // Hint + 1 hit
            Assert.Equal(2, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 5.0f, 1)); // Adjacent [3,5) -> [5,7)
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 12.0f, 3));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 25.0f, 3));

            // Seek forward & backward with stale or out-of-range hint
            Assert.Equal(3, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 11.2f, 0));
            Assert.Equal(0, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 1.2f, 3));
            Assert.Equal(2, VRVideoRules.FindSubtitleCueIndex(starts, ends, 4, 6.0f, 999));

            // Large 2,500-cue binary search accuracy
            int n = 2500;
            float[] bigStarts = new float[n];
            float[] bigEnds = new float[n];
            for (int i = 0; i < n; i++)
            {
                bigStarts[i] = i * 3.0f;
                bigEnds[i] = i * 3.0f + 2.0f;
            }
            Assert.Equal(1987, VRVideoRules.FindSubtitleCueIndex(bigStarts, bigEnds, n, 1987 * 3.0f + 1.0f, 0));
            Assert.Equal(-1, VRVideoRules.FindSubtitleCueIndex(bigStarts, bigEnds, n, 1987 * 3.0f + 2.5f, 1987));

            // Overlapping nested cue edge case: [0, 10) contains [2, 4)
            float[] ovStarts = new float[] { 0.0f, 2.0f };
            float[] ovEnds = new float[] { 10.0f, 4.0f };
            Assert.Equal(1, VRVideoRules.FindSubtitleCueIndex(ovStarts, ovEnds, 2, 2.5f, 0));
            Assert.Equal(0, VRVideoRules.FindSubtitleCueIndex(ovStarts, ovEnds, 2, 6.0f, 1));
        }

        [Fact]
        public void FindChapterIndexMatchesBinarySearchBoundaries()
        {
            float[] chapters = new float[] { 10.0f, 65.5f, 180.0f, 360.0f };

            Assert.Equal(-1, VRVideoRules.FindChapterIndex(null, 4, 20.0f));
            Assert.Equal(-1, VRVideoRules.FindChapterIndex(chapters, 0, 20.0f));
            Assert.Equal(-1, VRVideoRules.FindChapterIndex(chapters, 4, float.NaN));
            Assert.Equal(-1, VRVideoRules.FindChapterIndex(chapters, 4, 5.0f));
            Assert.Equal(0, VRVideoRules.FindChapterIndex(chapters, 4, 10.0f));
            Assert.Equal(0, VRVideoRules.FindChapterIndex(chapters, 4, 65.4f));
            Assert.Equal(1, VRVideoRules.FindChapterIndex(chapters, 4, 65.5f));
            Assert.Equal(2, VRVideoRules.FindChapterIndex(chapters, 4, 250.0f));
            Assert.Equal(3, VRVideoRules.FindChapterIndex(chapters, 4, 999.0f));
            Assert.Equal(1, VRVideoRules.FindChapterIndex(chapters, 2, 999.0f));
        }

        [Fact]
        public void FindActiveSkipSegmentDetectsSponsorIntervalsCleanly()
        {
            float[] starts = new float[] { 15.0f, 120.0f, 200.0f };
            float[] ends = new float[] { 45.0f, 150.0f, 180.0f }; // 3rd entry invalid (end < start)

            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(null, ends, 3, 20.0f));
            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(starts, null, 3, 20.0f));
            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(starts, ends, 0, 20.0f));
            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, float.NaN));

            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, 14.9f));
            Assert.Equal(45.0f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, 15.0f), 2);
            Assert.Equal(45.0f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, 30.0f), 2);
            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, 45.0f)); // Half-open exit prevents seek loop
            Assert.Equal(150.0f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, 135.0f), 2);
            Assert.Equal(-1f, VRVideoRules.FindActiveSkipSegment(starts, ends, 3, 190.0f));

            // Overlapping skip segments return furthest end time
            float[] ovS = new float[] { 10.0f, 25.0f };
            float[] ovE = new float[] { 30.0f, 55.0f };
            Assert.Equal(55.0f, VRVideoRules.FindActiveSkipSegment(ovS, ovE, 2, 27.0f), 2);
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
                "static readonly ",
                "System.Uri",
                "using UnityEditor",
                "SetPlaybackSpeed",
                "Array.Resize"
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
                Assert.False(
                    Regex.IsMatch(content, @"\.fontSize\s*="),
                    "Do not mutate TMP_Text.fontSize at runtime in UdonSharp: " + file);
                Assert.False(
                    Regex.IsMatch(content, @"[^\x00-\x7F]"),
                    "Runtime UdonSharp scripts must stay pure ASCII for TMP compatibility: " + file);
            }
        }

        [Fact]
        public void V163WebRemoteAutoConnectPlayNowAndSideQrContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string uiCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");

            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("public bool[] roomStateItemPlayNow = new bool[0];", remoteClient);
            Assert.Contains("ReadBool(d, \"playNow\", false)", remoteClient);
            Assert.Contains("roomStateItemPlayNow = playNowFlags;", remoteClient);

            string playerCore = File.ReadAllText(playerCorePath);
            Assert.Contains("public bool autoActivateRemoteRoomOnStart = true;", playerCore);
            Assert.Contains("private bool _hasPlaybackFailed = false;", playerCore);
            Assert.Contains("if (_trackEnded || _hasPlaybackFailed) return true;", playerCore);
            Assert.Contains("VRVideoRules.PickSuggestedFreeRoom(", playerCore);
            Assert.Contains("PlayRoomSlotInternal(_syncedRemoteRoom, rSlot, rDynSlot, rTitle, rType, rBackend, 0);", playerCore);
            Assert.Contains("remoteClient.GetRoomPortalUrlDisplay(_syncedRemoteRoom)", playerCore);

            string uiCtrl = File.ReadAllText(uiCtrlPath);
            Assert.Contains("public GameObject sideQrPanel;", uiCtrl);
            Assert.Contains("public RawImage sideQrImage;", uiCtrl);
            Assert.Contains("public TextMeshProUGUI sideQrRoomLabel;", uiCtrl);
            Assert.Contains("public TextMeshProUGUI sideQrUrlLabel;", uiCtrl);
            Assert.Contains("sideQrPanel.SetActive(hasRemoteRooms);", uiCtrl);
            Assert.Matches(@"private void RefreshAllUI\(\)[\s\S]*?RefreshRemoteRoomUI\(\);", uiCtrl);

            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("SideQrRemotePanel", setupWin);
            Assert.Contains("new Vector2(825f, 0f)", setupWin);
            Assert.Contains("new Vector2(330f, 640f)", setupWin);
            Assert.Contains("ui.sideQrPanel = sideQrPanel;", setupWin);
            Assert.Contains("ui.sideQrImage = sideQrRaw;", setupWin);
            Assert.Contains("ui.sideQrRoomLabel", setupWin);
            Assert.Contains("ui.sideQrUrlInputField", setupWin);
            Assert.Contains("VR-Video v3.0.8", setupWin);
        }

        [Theory]
        [InlineData("Lofi Hip Hop Radio", "Lofi Girl", null, true)]
        [InlineData("Lofi Hip Hop Radio", "Lofi Girl", "", true)]
        [InlineData("Lofi Hip Hop Radio", "Lofi Girl", "   \t  ", true)]
        [InlineData(null, null, "   ", true)]
        [InlineData(null, null, "lofi", false)]
        [InlineData("Lofi Hip Hop Radio", "Lofi Girl", "LOFI", true)]
        [InlineData("Lofi Hip Hop Radio", "Lofi Girl", "  hip hop  ", true)]
        [InlineData("Big Buck Bunny", "Blender Foundation", "BLENDER", true)]
        [InlineData(null, "Synthwave DJ Set", "wave", true)]
        [InlineData("Big Buck Bunny", "Blender Foundation", "twitch", false)]
        public void MatchesFilterQueryHandlesCaseInsensitiveTitleSubtitleAndEmptyQueries(
            string title,
            string subtitle,
            string query,
            bool expected)
        {
            Assert.Equal(expected, VRVideoRules.MatchesFilterQuery(title, subtitle, query));
        }

        [Theory]
        [InlineData(0, 8, 0, 5, 0)]
        [InlineData(0, 8, 4, 5, 0)]
        [InlineData(10, 0, 2, 5, 0)]
        [InlineData(5, 8, 4, 5, 0)]
        [InlineData(80, 8, 0, 5, 0)]
        [InlineData(80, 8, 1, 5, 2)]
        [InlineData(80, 8, 2, 5, 4)]
        [InlineData(80, 8, 3, 5, 6)]
        [InlineData(80, 8, 4, 5, 8)]
        [InlineData(80, 8, -2, 5, 0)]
        [InlineData(80, 8, 99, 5, 8)]
        [InlineData(2048, 8, 0, 5, 0)]
        [InlineData(2048, 8, 1, 5, 51)]
        [InlineData(2048, 8, 2, 5, 102)]
        [InlineData(2048, 8, 3, 5, 153)]
        [InlineData(2048, 8, 4, 5, 204)]
        [InlineData(20, 8, 0, 5, 0)]
        [InlineData(20, 8, 4, 5, 2)]
        [InlineData(40, 8, 2, 1, 0)]
        public void ComputeServerListBucketPageComputesAndClampsCleanly(
            int listItems,
            int rowCount,
            int bucketIndex,
            int bucketCount,
            int expectedPage)
        {
            Assert.Equal(expectedPage, VRVideoRules.ComputeServerListBucketPage(listItems, rowCount, bucketIndex, bucketCount));
        }

        [Fact]
        public void V164VrFirstCopyableShortUrlAndInWorldSearchContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string uiCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("return \"https://\" + host + \"/r/\" + (roomId + 1).ToString();", remoteClient);

            string uiCtrl = File.ReadAllText(uiCtrlPath);
            Assert.Contains("public TMP_InputField remoteUrlInputField;", uiCtrl);
            Assert.Contains("public TMP_InputField sideQrUrlInputField;", uiCtrl);
            Assert.Contains("public TMP_InputField playlistFilterInput;", uiCtrl);
            Assert.Contains("public TextMeshProUGUI playlistTypeFilterLabel;", uiCtrl);
            Assert.Contains("public TMP_InputField serverListFilterInput;", uiCtrl);
            Assert.Contains("private int[] _displayedServerSlots = new int[8];", uiCtrl);
            Assert.Contains("public void OnPlaylistFilterChanged()", uiCtrl);
            Assert.Contains("public void OnClearPlaylistFilterPressed()", uiCtrl);
            Assert.Contains("public void OnCyclePlaylistTypeFilterPressed()", uiCtrl);
            Assert.Contains("public void OnServerListFilterChanged()", uiCtrl);
            Assert.Contains("public void OnClearServerListFilterPressed()", uiCtrl);
            Assert.Contains("public void OnServerJumpBucket0()", uiCtrl);
            Assert.Contains("public void OnServerJumpBucket4()", uiCtrl);
            Assert.Contains("VRVideoRules.MatchesFilterQuery(", uiCtrl);
            Assert.Contains("VRVideoRules.ComputeServerListBucketPage(", uiCtrl);
            Assert.Contains("if (remoteUrlLabel != null)", uiCtrl);
            Assert.Contains("if (sideQrUrlLabel != null)", uiCtrl);

            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("CreateReadOnlyCopyField(", setupWin);
            Assert.Contains("CreateSearchInputField(", setupWin);
            Assert.Contains("\"SideQrUrlInputField\"", setupWin);
            Assert.Contains("\"RemoteUrlInputField\"", setupWin);
            Assert.Contains("Click URL to copy or scan QR!", setupWin);
            Assert.Contains("\"PlaylistFilterInput\"", setupWin);
            Assert.Contains("\"PlClearFilterBtn\"", setupWin);
            Assert.Contains("\"PlTypeFilterBtn\"", setupWin);
            Assert.Contains("\"ServerListFilterInput\"", setupWin);
            Assert.Contains("\"SrvClearFilterBtn\"", setupWin);
            Assert.Contains("\"OnServerJumpBucket0\"", setupWin);
            Assert.Contains("\"OnServerJumpBucket4\"", setupWin);
            Assert.Contains("ui.playlistFilterInput =", setupWin);
            Assert.Contains("ui.playlistTypeFilterLabel =", setupWin);
            Assert.Contains("ui.serverListFilterInput =", setupWin);
            Assert.Contains("ui.remoteUrlInputField =", setupWin);
            Assert.Contains("ui.sideQrUrlInputField =", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("/r/1", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.DoesNotContain("v1.6.3", worldBuilder);
            Assert.DoesNotContain("v1.6.4", worldBuilder);
            Assert.DoesNotContain("v1.6.5", worldBuilder);
            Assert.DoesNotContain("v1.7.0", worldBuilder);
            Assert.DoesNotContain("v1.7.1", worldBuilder);
            Assert.DoesNotContain("v1.8.0", worldBuilder);
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        [Fact]
        public void V165GlobalSearchIndexAndSeriesGroupingContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string uiCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("private const int STR_KIND_SL_SEARCH_INDEX = 7;", remoteClient);
            Assert.Contains("public VRCUrl serverListSearchIndexUrl;", remoteClient);
            Assert.Contains("public int[] serverListGroupOffsets = new int[0];", remoteClient);
            Assert.Contains("public int[] serverListGroupCounts = new int[0];", remoteClient);
            Assert.Contains("public string[] allServerGroupNames = new string[0];", remoteClient);
            Assert.Contains("public int[] allServerGroupStartSlots = new int[0];", remoteClient);
            Assert.Contains("public int[] allServerGroupItemCounts = new int[0];", remoteClient);
            Assert.Contains("public int[] allServerGroupSeasonCounts = new int[0];", remoteClient);
            Assert.Contains("public bool serverSearchIndexLoaded = false;", remoteClient);
            Assert.Contains("public int serverSearchIndexRevision = -1;", remoteClient);
            Assert.Contains("public string[] allServerSlotTitles = new string[0];", remoteClient);
            Assert.Contains("public int[] allServerSlotMediaTypes = new int[0];", remoteClient);
            Assert.Contains("public void FetchServerListSearchIndex()", remoteClient);
            Assert.Contains("private void ParseServerListSearchIndexJson(string json)", remoteClient);
            Assert.Contains("ParseServerListSearchIndexJson(result.Result);", remoteClient);
            Assert.Matches(@"private void ParseServerListIndexJson\(string json\)[\s\S]*?FetchServerListSearchIndex\(\);", remoteClient);
            Assert.Contains("\"groups\"", remoteClient);
            Assert.Contains("\"seasonCount\"", remoteClient);
            Assert.Contains("\"mediaTypes\"", remoteClient);

            string uiCtrl = File.ReadAllText(uiCtrlPath);
            Assert.Contains("public GameObject serverBackToSeriesButton;", uiCtrl);
            Assert.Contains("public TextMeshProUGUI serverBackToSeriesLabel;", uiCtrl);
            Assert.Contains("private int _selectedServerGroupIndex = -1;", uiCtrl);
            Assert.Contains("private int[] _displayedServerGroupIndices = new int[8];", uiCtrl);
            Assert.Contains("private bool _showingSeriesOverview = false;", uiCtrl);
            Assert.Contains("public void OnServerBackToSeriesPressed()", uiCtrl);
            Assert.Contains("\"[SERIES] \"", uiCtrl);
            Assert.Contains("remoteClient.serverSearchIndexLoaded", uiCtrl);
            Assert.Contains("remoteClient.allServerSlotTitles", uiCtrl);
            Assert.Contains("remoteClient.allServerSlotMediaTypes", uiCtrl);
            Assert.Contains("if (serverBackToSeriesButton != null)", uiCtrl);
            Assert.Contains("if (serverBackToSeriesLabel != null)", uiCtrl);
            Assert.Matches(@"public void OnServerListFilterChanged\(\)[\s\S]*?_serverListUiPage = 0;", uiCtrl);
            Assert.Matches(@"public void OnPrevServerListPressed\(\)[\s\S]*?_selectedServerGroupIndex = -1;", uiCtrl);
            Assert.Matches(@"public void OnNextServerListPressed\(\)[\s\S]*?_selectedServerGroupIndex = -1;", uiCtrl);

            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("remote.serverListSearchIndexUrl = new VRCUrl(cleanBase + \"/api/v1/server-lists/search-index.json\");", setupWin);
            Assert.Contains("\"ServerBackToSeriesBtn\"", setupWin);
            Assert.Contains("\"< Series\"", setupWin);
            Assert.Contains("\"OnServerBackToSeriesPressed\"", setupWin);
            Assert.Contains("ui.serverBackToSeriesButton =", setupWin);
            Assert.Contains("ui.serverBackToSeriesLabel =", setupWin);
            Assert.Contains("backToSeriesBtn.gameObject.SetActive(false);", setupWin);
            Assert.Contains("Search ALL items or series (VR keyboard)...", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("Full 2,048-Item In-World Search", worldBuilder);
            Assert.Contains("Series -> Season -> Episode Grouping", worldBuilder);
            Assert.DoesNotContain("v1.6.4", worldBuilder);
            Assert.DoesNotContain("v1.6.5", worldBuilder);
            Assert.DoesNotContain("v1.7.0", worldBuilder);
            Assert.DoesNotContain("v1.7.1", worldBuilder);
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        [Fact]
        public void PickSuggestedFreeRoomSpreadsAcrossSuggestionsAndFallsBackSafely()
        {
            // Non-positive maxRooms returns -1
            Assert.Equal(-1, VRVideoRules.PickSuggestedFreeRoom(new int[] { 0, 1 }, 0, 0));
            Assert.Equal(-1, VRVideoRules.PickSuggestedFreeRoom(new int[] { 0, 1 }, -5, 3));

            // Null or empty suggestions fall back to abs(fallbackRandomIndex) % maxRooms
            Assert.Equal(17, VRVideoRules.PickSuggestedFreeRoom(null, 512, 17));
            Assert.Equal(17, VRVideoRules.PickSuggestedFreeRoom(new int[0], 512, 17));
            Assert.Equal(17, VRVideoRules.PickSuggestedFreeRoom(null, 512, -17));
            Assert.Equal(0, VRVideoRules.PickSuggestedFreeRoom(null, 512, int.MinValue));
            Assert.Equal(3, VRVideoRules.PickSuggestedFreeRoom(null, 512, 515));

            // Valid suggestions spread out starting at abs(fallbackRandomIndex) % Length
            int[] suggested = new int[] { 12, 141, 305, 511 };
            Assert.Equal(12, VRVideoRules.PickSuggestedFreeRoom(suggested, 512, 0));
            Assert.Equal(141, VRVideoRules.PickSuggestedFreeRoom(suggested, 512, 1));
            Assert.Equal(305, VRVideoRules.PickSuggestedFreeRoom(suggested, 512, 2));
            Assert.Equal(511, VRVideoRules.PickSuggestedFreeRoom(suggested, 512, 3));
            Assert.Equal(141, VRVideoRules.PickSuggestedFreeRoom(suggested, 512, 5));
            Assert.Equal(305, VRVideoRules.PickSuggestedFreeRoom(suggested, 512, -2));

            // Wraps around out-of-range entries to find valid room
            int[] mixed = new int[] { 42, -1, 512, 999 };
            Assert.Equal(42, VRVideoRules.PickSuggestedFreeRoom(mixed, 512, 1));
            Assert.Equal(42, VRVideoRules.PickSuggestedFreeRoom(mixed, 512, 2));
            Assert.Equal(42, VRVideoRules.PickSuggestedFreeRoom(mixed, 512, 3));

            // Respects smaller maxRooms (e.g. legacy 16-room scene) and falls back if none fit
            int[] onlyHigh = new int[] { 100, 200, 511 };
            Assert.Equal(5, VRVideoRules.PickSuggestedFreeRoom(onlyHigh, 16, 21));
            int[] mixedLegacy = new int[] { 100, 7, 511 };
            Assert.Equal(7, VRVideoRules.PickSuggestedFreeRoom(mixedLegacy, 16, 0));
            Assert.Equal(7, VRVideoRules.PickSuggestedFreeRoom(mixedLegacy, 16, 2));
        }

        [Theory]
        [InlineData(-1, "00")]
        [InlineData(0, "01")]
        [InlineData(1, "02")]
        [InlineData(8, "09")]
        [InlineData(9, "10")]
        [InlineData(15, "16")]
        [InlineData(98, "99")]
        [InlineData(99, "100")]
        [InlineData(141, "142")]
        [InlineData(511, "512")]
        public void FormatRoomNumberFormatsOneBasedDisplayCorrectly(int roomId, string expected)
        {
            Assert.Equal(expected, VRVideoRules.FormatRoomNumber(roomId));
        }

        [Fact]
        public void V170ScalableRoomsDynamicPoolAndSuggestedFreeRoomsContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string rulesPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRules.cs");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string uiCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            string rules = File.ReadAllText(rulesPath);
            Assert.Contains("public const int MAX_ROOMS = 512;", rules);
            Assert.Contains("public const int MAX_DYNAMIC_SLOTS = 512;", rules);
            Assert.Contains("public const int MAX_ROOM_SLOTS = 16;", rules);
            Assert.Contains("public static int PickSuggestedFreeRoom(", rules);
            Assert.Contains("public static string FormatRoomNumber(", rules);

            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("[Header(\"Optional Pre-Baked Shared Dynamic Media Pool (512 Slots, v1.7+)\")]", remoteClient);
            Assert.Contains("public VRCUrl[] dynamicPcSlots;", remoteClient);
            Assert.Contains("public VRCUrl[] dynamicAndroidSlots;", remoteClient);
            Assert.Contains("public VRCUrl[] dynamicIosSlots;", remoteClient);
            Assert.Contains("public int remoteDynamicSlotCount = 0;", remoteClient);
            Assert.Contains("public int[] remoteSuggestedFreeRooms = new int[0];", remoteClient);
            Assert.Contains("public int[] roomStateItemDynSlots = new int[0];", remoteClient);
            Assert.Contains("ReadInt(root, \"remoteRoomsCount\", VRVideoRules.MAX_ROOMS, 0, VRVideoRules.MAX_ROOMS)", remoteClient);
            Assert.Contains("ReadInt(root, \"dynamicSlotCount\", 0, 0, VRVideoRules.MAX_DYNAMIC_SLOTS)", remoteClient);
            Assert.Contains("\"suggestedFreeRooms\"", remoteClient);
            Assert.Contains("ReadInt(d, \"dynSlot\", -1, -1, VRVideoRules.MAX_DYNAMIC_SLOTS - 1)", remoteClient);
            Assert.Contains("roomStateItemDynSlots = dynSlots;", remoteClient);
            Assert.Contains("public bool HasBakedDynamicSlots()", remoteClient);
            Assert.Contains("public VRCUrl GetDynamicSlotUrl(int dynSlot)", remoteClient);
            Assert.Matches(@"public bool HasBakedRoomSlots\(\)[\s\S]*?HasBakedDynamicSlots\(\)", remoteClient);

            string playerCore = File.ReadAllText(playerCorePath);
            Assert.Contains("[UdonSynced] private int _syncedDynamicSlot = -1;", playerCore);
            Assert.Contains("[UdonSynced] private int[] _queueDynamicSlots = new int[0];", playerCore);
            Assert.Contains("private bool _waitingForFreeRoomFromConfig = false;", playerCore);
            Assert.Contains("private int GetAvailableRemoteRoomCount()", playerCore);
            Assert.Contains("private void AssignFreeRemoteRoomAsOwner()", playerCore);
            Assert.Contains("public void _FallbackPickRandomRoom()", playerCore);
            Assert.Contains("public void AssignNewFreeRemoteRoom()", playerCore);
            Assert.Contains("SendCustomEventDelayedSeconds(nameof(_FallbackPickRandomRoom), 8.0f);", playerCore);
            Assert.Matches(@"private bool IsIdleForAutoStart\(\)[\s\S]*?if \(_trackEnded \|\| _hasPlaybackFailed\) return true;[\s\S]*?if \(_syncedDynamicSlot >= 0\) return false;", playerCore);
            Assert.Matches(@"private VRCUrl ResolveEffectiveUrl\(\)[\s\S]*?if \(_syncedDynamicSlot >= 0 && remoteClient != null && remoteClient\.HasBakedDynamicSlots\(\)\)[\s\S]*?remoteClient\.GetDynamicSlotUrl\(_syncedDynamicSlot\)", playerCore);
            Assert.Contains("PlayRoomSlotInternal(roomId, roomSlot, -1, title, mediaType, preferredBackend, GetLocalPlayerId());", playerCore);
            Assert.Contains("EnqueueRoomSlotInternal(roomId, roomSlot, -1, title, mediaType, preferredBackend, GetLocalPlayerId());", playerCore);
            Assert.Contains("PlayRoomSlotInternal(_syncedRemoteRoom, rSlot, rDynSlot, rTitle, rType, rBackend, 0);", playerCore);
            Assert.Contains("EnqueueRoomSlotInternal(_syncedRemoteRoom, rSlot, rDynSlot, rTitle, rType, rBackend, 0);", playerCore);

            string uiCtrl = File.ReadAllText(uiCtrlPath);
            Assert.Contains("VRVideoRules.FormatRoomNumber(room)", uiCtrl);
            Assert.Contains("Select Room 1-512", uiCtrl);
            Assert.Contains("public void OnNewFreeRemoteRoomPressed()", uiCtrl);
            Assert.Contains("core.AssignNewFreeRemoteRoom();", uiCtrl);
            Assert.Contains("remoteClient.roomStateUrls.Length", uiCtrl);
            Assert.DoesNotContain("Select Room 01-16", uiCtrl);

            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("512 Rooms + 512 Shared Slots", setupWin);
            Assert.Contains("remote.dynamicPcSlots = CreateVrcUrlPool(cleanBase + \"/api/v1/dyn/pc/\", VRVideoRules.MAX_DYNAMIC_SLOTS);", setupWin);
            Assert.Contains("remote.dynamicAndroidSlots = CreateVrcUrlPool(cleanBase + \"/api/v1/dyn/android/\", VRVideoRules.MAX_DYNAMIC_SLOTS);", setupWin);
            Assert.Contains("remote.dynamicIosSlots = CreateVrcUrlPool(cleanBase + \"/api/v1/dyn/ios/\", VRVideoRules.MAX_DYNAMIC_SLOTS);", setupWin);
            Assert.Contains("remote.roomPcSlots = new VRCUrl[0];", setupWin);
            Assert.Contains("remote.roomAndroidSlots = new VRCUrl[0];", setupWin);
            Assert.Contains("remote.roomIosSlots = new VRCUrl[0];", setupWin);
            Assert.Contains("\"New Room\"", setupWin);
            Assert.Contains("\"OnNewFreeRemoteRoomPressed\"", setupWin);
            Assert.Contains("Select Room 1-512", setupWin);
            Assert.DoesNotContain("Select Room 01-16", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("512 Collision-Free", worldBuilder);
            Assert.Contains("512 Shared Media Pool", worldBuilder);
            Assert.Contains("FLAC-to-MP3", worldBuilder);
            Assert.Contains("/r/512", worldBuilder);
            Assert.DoesNotContain("v1.6.5", worldBuilder);
            Assert.DoesNotContain("v1.7.0", worldBuilder);
            Assert.DoesNotContain("v1.7.1", worldBuilder);
            Assert.DoesNotContain("/r/16", worldBuilder);
            Assert.DoesNotContain("01-16", worldBuilder);
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        [Fact]
        public void V171ShowcaseWorldRedesignAndExhibitionContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.DoesNotContain("v1.7.0", setupWin);
            Assert.DoesNotContain("v1.7.1", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);

            // Version, feature keywords & strict generic hygiene
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("Full 2,048-Item In-World Search", worldBuilder);
            Assert.Contains("Series -> Season -> Episode Grouping", worldBuilder);
            Assert.Contains("512 Collision-Free", worldBuilder);
            Assert.Contains("512 Shared Media Pool", worldBuilder);
            Assert.Contains("FLAC-to-MP3", worldBuilder);
            Assert.Contains("/r/1", worldBuilder);
            Assert.Contains("/r/512", worldBuilder);
            Assert.Contains("Multi-Language", worldBuilder);
            Assert.DoesNotContain("v1.7.0", worldBuilder);
            Assert.DoesNotContain("v1.7.1", worldBuilder);
            Assert.False(worldBuilder.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic (no hardcoded VRChat world blueprint IDs)");
            Assert.False(worldBuilder.IndexOf("blueprintId", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic (no private blueprint bindings)");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");

            // All 5 procedural 512x512 PBR textures + in-place material asset upgrade fix
            Assert.Contains("Tex_SlateFloor.png", worldBuilder);
            Assert.Contains("Tex_WoodSlats.png", worldBuilder);
            Assert.Contains("Tex_AcousticDark.png", worldBuilder);
            Assert.Contains("Tex_LoungeRug.png", worldBuilder);
            Assert.Contains("Tex_Upholstery.png", worldBuilder);
            Assert.Contains("Assets/VRVideoTestWorld/Textures", worldBuilder);
            Assert.Contains("CreateTexturedMaterial(", worldBuilder);
            Assert.Contains("CreateEmissiveMaterial(", worldBuilder);
            Assert.Contains("EditorUtility.SetDirty(mat);", worldBuilder);
            Assert.Contains("Mathf.Clamp(metallic, 0.05f, 0.28f)", worldBuilder);

            // Lighting, atmosphere, console centering & cross-platform light count budget (max 1 directional + 6 point)
            Assert.Contains("AmbientMode.Trilight", worldBuilder);
            Assert.Contains("FogMode.ExponentialSquared", worldBuilder);
            Assert.Contains("new Vector3(-0.25f, 1.78f, -1.36f)", worldBuilder);
            Assert.Single(Regex.Matches(worldBuilder, @"(?<!void\s)CreateDirectionalLight\("));
            Assert.InRange(Regex.Matches(worldBuilder, @"(?<!void\s)CreatePointLight\(").Count, 1, 6);

            // Full 10-board English feature overview exhibition + 3 banners
            string[] requiredBoards = new string[]
            {
                "\"StageTitleBanner\"",
                "\"SideScreenLabel\"",
                "\"PodiumLabel\"",
                "\"Board_Welcome\"",
                "\"Board_TryItNow\"",
                "\"Board_01_PlaybackAndRelay\"",
                "\"Board_02_AudioVisualizer\"",
                "\"Board_03_AmbilightAndComfort\"",
                "\"Board_04_ScalableRemote\"",
                "\"Board_05_SearchSeriesCatalog\"",
                "\"Board_06_FairPlayModeration\"",
                "\"Board_07_Comparison\"",
                "\"Board_08_ForCreators\""
            };
            foreach (string boardName in requiredBoards)
            {
                Assert.Contains(boardName, worldBuilder);
            }

            // Multi-angle batchmode preview screenshot helper
            Assert.Contains("public static void CapturePreviewScreenshotsBatch()", worldBuilder);
            Assert.Contains("VRVIDEO_PREVIEW_OUT", worldBuilder);
            Assert.Contains("01_spawn_view.png", worldBuilder);
            Assert.Contains("02_control_deck.png", worldBuilder);
            Assert.Contains("03_left_gallery.png", worldBuilder);
            Assert.Contains("04_right_gallery.png", worldBuilder);
            Assert.Contains("05_rear_gallery.png", worldBuilder);
            Assert.Contains("06_creator_inputs_lab.png", worldBuilder);
            Assert.Contains("07_creator_outputs_lab.png", worldBuilder);

            // Live Creator Inputs & Outputs Interactive Lab Pods + Stage Hardware Callouts
            Assert.Contains("BuildCreatorInputsAndOutputsLabs(", worldBuilder);
            Assert.Contains("\"CreatorInputsLabPod\"", worldBuilder);
            Assert.Contains("\"CreatorOutputsLabPod\"", worldBuilder);
            Assert.Contains("\"StandaloneWallRemoteCanvas\"", worldBuilder);
            Assert.Contains("\"LiveOutputTestBarCanvas\"", worldBuilder);
            Assert.Contains("\"Board_CreatorInputs\"", worldBuilder);
            Assert.Contains("\"Board_CreatorOutputs\"", worldBuilder);
            Assert.Contains("\"LabExtraOutputScreen\"", worldBuilder);
            Assert.Contains("\"LabAmbilightSamplePanel\"", worldBuilder);
            Assert.Contains("\"LabAmbilightDeskStrip\"", worldBuilder);
            Assert.Contains("\"StageOutputPlaque_AudioLink\"", worldBuilder);
            Assert.Contains("\"StageOutputPlaque_VisualizerTower\"", worldBuilder);
            Assert.Contains("\"StageOutputPlaque_Subtitles\"", worldBuilder);
            Assert.Contains("UnityEventTools.AddStringPersistentListener(", worldBuilder);

            // Architectural VR-Video Brand Logo Medallions & VRChat Upload Thumbnail Textures
            Assert.Contains("VRVideo_LogoEmblem.png", worldBuilder);
            Assert.Contains("VRVideo_WorldThumbnail_4x3.png", worldBuilder);
            Assert.Contains("VRVideo_WorldThumbnail_16x9.png", worldBuilder);
            Assert.Contains("BuildBrandLogoMedallions(", worldBuilder);
            Assert.Contains("\"RearCenterBrandMedallion\"", worldBuilder);
            Assert.Contains("\"StageWingBrandMedallionLeft\"", worldBuilder);
            Assert.Contains("\"StageWingBrandMedallionRight\"", worldBuilder);
        }

        // ---- v1.8.0 Unit & Contract Tests ----

        [Theory]
        [InlineData(0, 1, "1234", "4b70f0ae")]
        [InlineData(0, 1, " 1234 ", "4b70f0ae")]
        [InlineData(41, 7, "4829", "6c7cc06e")]
        [InlineData(511, 999, "0000", "de6e0319")]
        [InlineData(12, 3, "9876", "bb4f960f")]
        [InlineData(0, 1, "4829", "bcb8dd9c")]
        [InlineData(3, 1, "4829", "64988f3b")]
        [InlineData(12, 7, "0000", "411415a7")]
        [InlineData(511, 42, "9999", "5c435602")]
        [InlineData(5, 1, " 4829 ", "62b22b65")]
        [InlineData(0, 1, "", "")]
        [InlineData(0, 0, "", "")]
        [InlineData(0, 0, "   ", "")]
        [InlineData(0, 0, null, "")]
        public void ComputeRoomPinTagMatchesPythonFnv1aBitForBit(int room, int seq, string pin, string expectedTag)
        {
            Assert.Equal(expectedTag, VRVideoRules.ComputeRoomPinTag(room, seq, pin));
        }

        [Fact]
        public void ComputeFnv1a32Hex8MatchesUtf8ReferenceVectors()
        {
            Assert.Equal("811c9dc5", VRVideoRules.ComputeFnv1a32Hex8(""));
            Assert.Equal("4f9f2cab", VRVideoRules.ComputeFnv1a32Hex8("hello"));
            Assert.Equal("a82b5049", VRVideoRules.ComputeFnv1a32Hex8("caf\u00e9"));

            // Different room, seq, or pin produces distinct 8-char lowercase hex tags
            string tagA = VRVideoRules.ComputeRoomPinTag(0, 1, "1234");
            string tagB = VRVideoRules.ComputeRoomPinTag(1, 1, "1234");
            string tagC = VRVideoRules.ComputeRoomPinTag(0, 2, "1234");
            string tagD = VRVideoRules.ComputeRoomPinTag(0, 1, "1235");
            Assert.Equal(8, tagA.Length);
            Assert.NotEqual(tagA, tagB);
            Assert.NotEqual(tagA, tagC);
            Assert.NotEqual(tagA, tagD);
        }

        [Theory]
        [InlineData(VRVideoRules.ASPECT_AUTO, "Auto")]
        [InlineData(VRVideoRules.ASPECT_16_9, "16:9")]
        [InlineData(VRVideoRules.ASPECT_21_9, "21:9")]
        [InlineData(VRVideoRules.ASPECT_4_3, "4:3")]
        [InlineData(VRVideoRules.ASPECT_9_16, "9:16")]
        [InlineData(VRVideoRules.ASPECT_FILL, "Fill")]
        [InlineData(-1, "Auto")]
        [InlineData(99, "Auto")]
        public void GetAspectModeLabelCoversAllSixAspectModes(int mode, string expectedLabel)
        {
            Assert.Equal(expectedLabel, VRVideoRules.GetAspectModeLabel(mode));
        }

        [Theory]
        [InlineData("https://soundcloud.com/artist/track", true)]
        [InlineData("https://www.soundcloud.com/artist/sets/album", true)]
        [InlineData("https://m.soundcloud.com/artist/track", true)]
        [InlineData("https://on.soundcloud.com/AbCdEf123", true)]
        [InlineData("https://evil-soundcloud.com/artist/track", false)]
        [InlineData("https://www.twitch.tv/monstercat", false)]
        public void DetectsSoundCloudUrlsAsAudioOnly(string url, bool expectedAudio)
        {
            Assert.Equal(expectedAudio, VRVideoRules.IsAudioOnlyUrl(url, VRVideoRules.GetDefaultAudioExtensions()));
            if (expectedAudio)
            {
                Assert.Equal(
                    VRVideoRules.MEDIA_AUDIO,
                    VRVideoRules.DetectMediaType(url, VRVideoRules.MEDIA_VIDEO, VRVideoRules.GetDefaultAudioExtensions()));
            }
        }

        [Fact]
        public void FormatKaraokeThreeLineTextRendersPrevActiveNextAndIntroPreview()
        {
            string[] cues = new string[]
            {
                "Line One",
                "Line Two <script>",
                "Line Three\nSecond Half"
            };

            // Null / empty safety
            Assert.Equal("", VRVideoRules.FormatKaraokeThreeLineText(null, 3, 0, 5f, 3f));
            Assert.Equal("", VRVideoRules.FormatKaraokeThreeLineText(cues, 0, 0, 5f, 3f));

            // First cue active (no prev line, bold cyan active, upcoming next)
            string first = VRVideoRules.FormatKaraokeThreeLineText(cues, 3, 0, 3.5f, 3.0f);
            Assert.DoesNotContain("#94A3B8", first);
            Assert.Contains("<b><size=118%><color=#38BDF8>Line One</color></size></b>", first);
            Assert.Contains("<size=84%><color=#CBD5E1>Line Two script</color></size>", first);
            Assert.DoesNotContain("<script>", first);

            // Middle cue active (prev + active + next all 3 lines)
            string middle = VRVideoRules.FormatKaraokeThreeLineText(cues, 3, 1, 6.0f, 3.0f);
            Assert.Contains("<size=76%><color=#94A3B8>Line One</color></size>", middle);
            Assert.Contains("<b><size=118%><color=#38BDF8>Line Two script</color></size></b>", middle);
            Assert.Contains("<size=84%><color=#CBD5E1>Line Three Second Half</color></size>", middle);

            // Last cue active (prev + active, no next line)
            string last = VRVideoRules.FormatKaraokeThreeLineText(cues, 3, 2, 10.0f, 3.0f);
            Assert.Contains("<size=76%><color=#94A3B8>Line Two script</color></size>", last);
            Assert.Contains("<b><size=118%><color=#38BDF8>Line Three Second Half</color></size></b>", last);
            Assert.DoesNotContain("#CBD5E1", last);

            // Intro preview before first cue starts (countdown + preview of cues 0 and 1)
            string intro = VRVideoRules.FormatKaraokeThreeLineText(cues, 3, -1, 0.5f, 4.0f);
            Assert.Contains("[Intro - 4s]", intro);
            Assert.Contains("<size=84%><color=#CBD5E1>Line One</color></size>", intro);
            Assert.Contains("<size=76%><color=#94A3B8>Line Two script</color></size>", intro);

            // Silence gap after first cue started returns empty
            Assert.Equal("", VRVideoRules.FormatKaraokeThreeLineText(cues, 3, -1, 15.0f, 3.0f));
        }

        [Theory]
        [InlineData("Bohemian Rhapsody", "Alice", "[Alice] Bohemian Rhapsody")]
        [InlineData("Bohemian Rhapsody", "  Bob  ", "[Bob] Bohemian Rhapsody")]
        [InlineData("[Alice] Bohemian Rhapsody", "Alice", "[Alice] Bohemian Rhapsody")]
        [InlineData("Bohemian Rhapsody", "", "Bohemian Rhapsody")]
        [InlineData("Bohemian Rhapsody", "   ", "Bohemian Rhapsody")]
        [InlineData("Bohemian Rhapsody", null, "Bohemian Rhapsody")]
        [InlineData("", "Alice", "[Alice]")]
        public void FormatTrackTitleWithSubmitterFormatsPureAsciiSingerPrefix(string title, string submitter, string expected)
        {
            Assert.Equal(expected, VRVideoRules.FormatTrackTitleWithSubmitter(title, submitter));
        }

        [Fact]
        public void V180TwitchScalingKaraokeDynamicLyricsAndWorldPinContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string shaderPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders", "VRVideoScreenVisualizer.shader");
            string screenMgrPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoScreenManager.cs");
            string subCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoSubtitleController.cs");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string uiCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            // 1. Twitch & AVPro Scaling / Aspect-Ratio Root-Cause Fix
            string shader = File.ReadAllText(shaderPath);
            Assert.Contains("float4 _MainTex_TexelSize;", shader);
            Assert.Contains("float _ScreenAspect;", shader);
            Assert.Contains("float4 _AVProTexST;", shader);
            Assert.Contains("[Enum(Auto Fit,0,16x9,1,21x9 Cinema,2,4x3 Pillarbox,3,9x16 Vertical,4,Fill Stretch,5)] _AspectMode", shader);
            Assert.Contains("ApplyAspectUV(float2 uv, float aspectMode, float stereoMode, out float inBounds)", shader);
            Assert.Contains("vidUv = vidUv * _AVProTexST.xy + _AVProTexST.zw;", shader);

            string screenMgr = File.ReadAllText(screenMgrPath);
            Assert.Contains("public const int ASPECT_AUTO = 0;", screenMgr);
            Assert.Contains("public const int ASPECT_FILL = 5;", screenMgr);
            Assert.Contains("public const int ASPECT_MODE_COUNT = 6;", screenMgr);
            Assert.Contains("private int _aspectMode = ASPECT_AUTO;", screenMgr);
            Assert.Contains("public Renderer[] visualizerOnlyRenderers;", screenMgr);
            Assert.Contains("_propMainTexST = VRCShader.PropertyToID(\"_MainTex_ST\");", screenMgr);
            Assert.Contains("_propAvProTexST = VRCShader.PropertyToID(\"_AVProTexST\");", screenMgr);
            Assert.Contains("_propScreenAspect = VRCShader.PropertyToID(\"_ScreenAspect\");", screenMgr);
            Assert.Contains("_mpb.SetFloat(_propVisualizerMix, 1.0f);", screenMgr);

            // 2. 3-Line Karaoke Stage Mode & Sync Offset
            string subCtrl = File.ReadAllText(subCtrlPath);
            Assert.Contains("public void ToggleKaraokeMode()", subCtrl);
            Assert.Contains("public void SetKaraokeMode(bool enabled)", subCtrl);
            Assert.Contains("public bool IsKaraokeModeEnabled()", subCtrl);
            Assert.Contains("public void NudgeSyncOffset(float delta)", subCtrl);
            Assert.Contains("public void ResetSyncOffset()", subCtrl);
            Assert.Contains("public float GetSyncOffsetSeconds()", subCtrl);
            Assert.Contains("VRVideoRules.FormatKaraokeThreeLineText(", subCtrl);
            Assert.Contains("remoteClient.activeSubIsLyrics", subCtrl);

            // 3. Dynamic Room Subtitles & Room State v1.8.0 Fields
            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("public VRCUrl[] dynamicSubtitleSlotUrls;", remoteClient);
            Assert.Contains("public bool activeSubIsLyrics = false;", remoteClient);
            Assert.Contains("public bool roomStateWorldConnected = false;", remoteClient);
            Assert.Contains("public string roomStateLabel = \"\";", remoteClient);
            Assert.Contains("public string[] roomStateItemPinTags = new string[0];", remoteClient);
            Assert.Contains("public void RequestDynamicSubtitles(int dynSlot)", remoteClient);
            Assert.Contains("ReadString(d, \"pinTag\", \"\")", remoteClient);
            Assert.Contains("ReadBool(root, \"worldConnected\", false)", remoteClient);
            Assert.Contains("ReadString(root, \"roomLabel\", \"\")", remoteClient);
            Assert.Contains("ReadBool(root, \"isLyrics\", false)", remoteClient);

            // 4. In-World Room PIN Lock & Dynamic Room Lyrics & Singer Prefix
            string playerCore = File.ReadAllText(playerCorePath);
            Assert.Contains("[UdonSynced] private bool _syncedWorldPinEnabled = false;", playerCore);
            Assert.Contains("[UdonSynced] private string _syncedWorldPin = \"\";", playerCore);
            Assert.Contains("public void ToggleWorldPinLock()", playerCore);
            Assert.Contains("public void RegenerateWorldPin()", playerCore);
            Assert.Contains("public bool IsWorldPinEnabled()", playerCore);
            Assert.Contains("public string GetWorldPinDisplay()", playerCore);
            Assert.Contains("VRVideoRules.ComputeRoomPinTag(_syncedRemoteRoom, bestSeq, _syncedWorldPin)", playerCore);
            Assert.Contains("remoteClient.RequestDynamicSubtitles(_syncedDynamicSlot);", playerCore);
            Assert.Contains("VRVideoRules.FormatTrackTitleWithSubmitter(", playerCore);

            // 5. UI Callbacks & Aspect Labels
            string uiCtrl = File.ReadAllText(uiCtrlPath);
            Assert.Contains("public void OnToggleKaraokeModePressed()", uiCtrl);
            Assert.Contains("public void OnLyricsOffsetMinusPressed()", uiCtrl);
            Assert.Contains("public void OnLyricsOffsetPlusPressed()", uiCtrl);
            Assert.Contains("public void OnToggleWorldPinPressed()", uiCtrl);
            Assert.Contains("public void OnRegenerateWorldPinPressed()", uiCtrl);
            Assert.Contains("VRVideoRules.GetAspectModeLabel(", uiCtrl);

            // 6. Setup Window & Showcase World Builder
            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("remote.dynamicSubtitleSlotUrls = CreateVrcUrlPoolWithSuffix(cleanBase + \"/api/v1/dyn/subs/\", \".json\", VRVideoRules.MAX_DYNAMIC_SLOTS);", setupWin);
            Assert.Contains("screenMgr.visualizerOnlyRenderers = visualizerOnlyArr;", setupWin);
            Assert.Contains("\"OnToggleKaraokeModePressed\"", setupWin);
            Assert.Contains("\"OnLyricsOffsetMinusPressed\"", setupWin);
            Assert.Contains("\"OnLyricsOffsetPlusPressed\"", setupWin);
            Assert.Contains("\"OnToggleWorldPinPressed\"", setupWin);
            Assert.Contains("\"OnRegenerateWorldPinPressed\"", setupWin);
            Assert.Contains("tmp.richText = true;", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("screenMgr.visualizerOnlyRenderers = visualizerTowers;", worldBuilder);
            Assert.Contains("\"OnToggleKaraokeModePressed\"", worldBuilder);
            Assert.Contains("\"OnToggleWorldPinPressed\"", worldBuilder);
            Assert.Contains("SoundCloud", worldBuilder);
            Assert.Contains("Spotify", worldBuilder);
            Assert.Contains("Karaoke", worldBuilder);
            Assert.Contains("Auto-Aspect", worldBuilder);
            Assert.Contains("World PIN", worldBuilder);
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        // ---- v1.9.0 Unit & Contract Tests ----

        [Fact]
        public void ComputeEventSyncTargetTimeCalculatesClampsAndRejectsInvalidTimestamps()
        {
            // Invalid / zero / negative / NaN / Infinity timestamps return -1f
            Assert.Equal(-1f, VRVideoRules.ComputeEventSyncTargetTime(0.0, 1700000100.0, 2.0f, 180f));
            Assert.Equal(-1f, VRVideoRules.ComputeEventSyncTargetTime(1700000120.0, 0.0, 2.0f, 180f));
            Assert.Equal(-1f, VRVideoRules.ComputeEventSyncTargetTime(-10.0, 1700000100.0, 2.0f, 180f));
            Assert.Equal(-1f, VRVideoRules.ComputeEventSyncTargetTime(1700000120.0, -5.0, 2.0f, 180f));
            Assert.Equal(-1f, VRVideoRules.ComputeEventSyncTargetTime(double.NaN, 1700000100.0, 1.0f, 180f));
            Assert.Equal(-1f, VRVideoRules.ComputeEventSyncTargetTime(1700000120.0, double.PositiveInfinity, 1.0f, 180f));

            // Standard multi-instance sync calculation: (serverNow - eventStarted) + localElapsed
            Assert.Equal(24.7f, VRVideoRules.ComputeEventSyncTargetTime(1700000120.5, 1700000100.0, 4.2f, 180f), 2);

            // Clamps negative localElapsed / NaN localElapsed safely to 0
            Assert.Equal(20.5f, VRVideoRules.ComputeEventSyncTargetTime(1700000120.5, 1700000100.0, -3.0f, 180f), 2);
            Assert.Equal(20.5f, VRVideoRules.ComputeEventSyncTargetTime(1700000120.5, 1700000100.0, float.NaN, 180f), 2);

            // Clamps negative elapsed (slight future start / skew) to 0f
            Assert.Equal(0f, VRVideoRules.ComputeEventSyncTargetTime(1700000095.0, 1700000100.0, 1.0f, 180f), 2);

            // Clamps upper bound to finite positive duration
            Assert.Equal(180f, VRVideoRules.ComputeEventSyncTargetTime(1700000400.0, 1700000100.0, 5.0f, 180f), 2);

            // Unknown/infinite duration leaves elapsed unclamped
            Assert.Equal(305f, VRVideoRules.ComputeEventSyncTargetTime(1700000400.0, 1700000100.0, 5.0f, 0f), 2);
            Assert.Equal(305f, VRVideoRules.ComputeEventSyncTargetTime(1700000400.0, 1700000100.0, 5.0f, float.PositiveInfinity), 2);
        }

        [Fact]
        public void FormatNowPlayingToastFormatsSanitizesAndTruncatesTo96CharsPerLine()
        {
            // Blank current title returns empty string
            Assert.Equal("", VRVideoRules.FormatNowPlayingToast(null, "Next Song"));
            Assert.Equal("", VRVideoRules.FormatNowPlayingToast("", "Next Song"));
            Assert.Equal("", VRVideoRules.FormatNowPlayingToast("   \t\n  ", "Next Song"));

            // Single-line when no next track
            string oneLine = VRVideoRules.FormatNowPlayingToast("[Alice] Synthwave Dreams", null);
            Assert.Equal("NOW PLAYING: [Alice] Synthwave Dreams", oneLine);
            Assert.DoesNotContain("\n", oneLine);

            // Two-line with current + next
            string twoLines = VRVideoRules.FormatNowPlayingToast("Track One", "Track Two");
            Assert.Equal("NOW PLAYING: Track One\nUP NEXT: Track Two", twoLines);

            // Sanitizes markup tags, newlines, tabs, and repeated spaces
            string sanitized = VRVideoRules.FormatNowPlayingToast(
                "<b>Hero\nSong</b>\t  Mix",
                "<i>Next\r\nTrack</i>   Live");
            Assert.Equal("NOW PLAYING: bHero Song/b Mix\nUP NEXT: iNext Track/i Live", sanitized);
            Assert.DoesNotContain("<", sanitized);
            Assert.DoesNotContain(">", sanitized);

            // Long lines safely truncated to <= 96 chars per line with pure-ASCII ellipsis
            string veryLongCurrent = new string('A', 140);
            string veryLongNext = new string('B', 140);
            string truncated = VRVideoRules.FormatNowPlayingToast(veryLongCurrent, veryLongNext);
            string[] lines = truncated.Split('\n');
            Assert.Equal(2, lines.Length);
            Assert.True(lines[0].Length <= 96, "Line 1 exceeded 96 chars: " + lines[0].Length);
            Assert.True(lines[1].Length <= 96, "Line 2 exceeded 96 chars: " + lines[1].Length);
            Assert.StartsWith("NOW PLAYING: ", lines[0]);
            Assert.EndsWith("...", lines[0]);
            Assert.StartsWith("UP NEXT: ", lines[1]);
            Assert.EndsWith("...", lines[1]);
            Assert.False(Regex.IsMatch(truncated, @"[^\x00-\x7F]"), "Toast formatting must be pure ASCII");
        }

        [Fact]
        public void V190IdleBrandingEventSyncAndScreenToastContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string shaderPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders", "VRVideoScreenVisualizer.shader");
            string screenMgrPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoScreenManager.cs");
            string subCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoSubtitleController.cs");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            // 1. Swappable Idle Event Branding (Shader + ScreenManager + RemoteClient + Core)
            string shader = File.ReadAllText(shaderPath);
            Assert.Contains("[Toggle] _HasIdleTex (\"Has Idle Branding Texture\", Float) = 0", shader);
            Assert.Contains("float _HasIdleTex;", shader);
            Assert.Contains("else if (_HasIdleTex > 0.5)", shader);
            Assert.Contains("ApplyAspectUV(i.uv, 0.0, 0.0, inBounds)", shader);
            Assert.False(Regex.IsMatch(shader, @"[^\x00-\x7F]"), "VRVideoScreenVisualizer.shader must remain pure ASCII");

            string screenMgr = File.ReadAllText(screenMgrPath);
            Assert.Contains("_propHasIdleTex = VRCShader.PropertyToID(\"_HasIdleTex\");", screenMgr);
            Assert.Contains("private Texture _customIdleTexture;", screenMgr);
            Assert.Contains("public void SetIdleTexture(Texture tex)", screenMgr);
            Assert.Contains("public void ClearCustomIdleTexture()", screenMgr);
            Assert.Contains("return _customIdleTexture != null ? _customIdleTexture : idleTexture;", screenMgr);
            Assert.Contains("_mpb.SetFloat(_propHasIdleTex,", screenMgr);

            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("public VRCUrl idleBrandingUrl;", remoteClient);
            Assert.Contains("private const int IMG_KIND_BRANDING = 3;", remoteClient);
            Assert.Contains("private IVRCImageDownload _activeBrandingDownload;", remoteClient);
            Assert.Contains("ReadBool(root, \"hasIdleBranding\"", remoteClient);
            Assert.Contains("ReadString(root, \"idleBrandingVersion\"", remoteClient);
            Assert.Contains("core.OnRemoteIdleBrandingUpdated(", remoteClient);
            Assert.Contains("public bool roomStateHostOnlyControl = false;", remoteClient);
            Assert.Contains("public bool roomStateEventSyncEnabled = false;", remoteClient);
            Assert.Contains("public double roomStateEventStartedAtUnix = 0.0;", remoteClient);
            Assert.Contains("public double roomStateServerNowUnix = 0.0;", remoteClient);
            Assert.Contains("public float roomStatePollLocalTime = 0f;", remoteClient);
            Assert.Contains("ReadBool(root, \"hostOnlyControl\", false)", remoteClient);
            Assert.Contains("ReadBool(root, \"eventSyncEnabled\", false)", remoteClient);
            Assert.Contains("ReadDouble(root, \"eventStartedAtUnix\", 0.0)", remoteClient);
            Assert.Contains("ReadDouble(root, \"serverNowUnix\", 0.0)", remoteClient);

            // 2. Multi-Instance Event-Sync & Screen Toast Triggers in PlayerCore
            string playerCore = File.ReadAllText(playerCorePath);
            Assert.Contains("public void OnRemoteIdleBrandingUpdated(Texture tex)", playerCore);
            Assert.Contains("screenManager.SetIdleTexture(tex);", playerCore);
            Assert.Contains("screenManager.ClearCustomIdleTexture();", playerCore);
            Assert.Contains("VRVideoRules.ComputeEventSyncTargetTime(", playerCore);
            Assert.Contains("remoteClient.roomStateEventSyncEnabled", playerCore);
            Assert.Contains("public string GetActiveTrackTitle()", playerCore);
            Assert.Contains("public string GetNextQueueTrackTitle()", playerCore);
            Assert.Contains("subtitleController.ShowNowPlayingToast(", playerCore);

            // 3. Auto-Fading Screen Toast in SubtitleController
            string subCtrl = File.ReadAllText(subCtrlPath);
            Assert.Contains("public TextMeshProUGUI toastText;", subCtrl);
            Assert.Contains("public GameObject toastBackground;", subCtrl);
            Assert.Contains("public float toastDurationSeconds = 5.0f;", subCtrl);
            Assert.Contains("public void ShowNowPlayingToast(string currentTitle, string nextTitle)", subCtrl);
            Assert.Contains("public void HideNowPlayingToast()", subCtrl);
            Assert.Contains("VRVideoRules.FormatNowPlayingToast(currentTitle, nextTitle)", subCtrl);

            // 4. Setup Window & Showcase World Builder (Pure ASCII + Zero Private Blueprint IDs)
            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("remote.idleBrandingUrl = new VRCUrl(cleanBase + \"/api/v1/branding/idle.jpg\");", setupWin);
            Assert.Contains("\"ScreenToastCanvas\"", setupWin);
            Assert.Contains("subtitleCtrl.toastBackground = bgObj;", setupWin);
            Assert.Contains("subtitleCtrl.toastText = tmp;", setupWin);
            Assert.DoesNotContain("v1.8.0", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("\"ScreenToastCanvas\"", worldBuilder);
            Assert.Contains("Radio", worldBuilder);
            Assert.Contains("Playlist Import", worldBuilder);
            Assert.Contains("Host Mode", worldBuilder);
            Assert.Contains("Event Branding", worldBuilder);
            Assert.Contains("Watch-Party", worldBuilder);
            Assert.Contains("Now-Playing", worldBuilder);
            Assert.DoesNotContain("v1.8.0", worldBuilder);
            Assert.False(worldBuilder.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(worldBuilder.IndexOf("blueprintId", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        // ---- v2.0.0 Unit & Contract Tests ----

        [Fact]
        public void LoopModeConstantsCycleAndLabelsWorkCleanly()
        {
            Assert.Equal(0, VRVideoRules.LOOP_OFF);
            Assert.Equal(1, VRVideoRules.LOOP_SINGLE);
            Assert.Equal(2, VRVideoRules.LOOP_QUEUE);

            Assert.Equal(VRVideoRules.LOOP_SINGLE, VRVideoRules.CycleLoopMode(VRVideoRules.LOOP_OFF));
            Assert.Equal(VRVideoRules.LOOP_QUEUE, VRVideoRules.CycleLoopMode(VRVideoRules.LOOP_SINGLE));
            Assert.Equal(VRVideoRules.LOOP_OFF, VRVideoRules.CycleLoopMode(VRVideoRules.LOOP_QUEUE));
            Assert.Equal(VRVideoRules.LOOP_OFF, VRVideoRules.CycleLoopMode(-1));
            Assert.Equal(VRVideoRules.LOOP_OFF, VRVideoRules.CycleLoopMode(99));

            Assert.Equal("Off", VRVideoRules.GetLoopModeLabel(VRVideoRules.LOOP_OFF));
            Assert.Equal("Single", VRVideoRules.GetLoopModeLabel(VRVideoRules.LOOP_SINGLE));
            Assert.Equal("Queue", VRVideoRules.GetLoopModeLabel(VRVideoRules.LOOP_QUEUE));
            Assert.Equal("Off", VRVideoRules.GetLoopModeLabel(-5));
            Assert.Equal("Off", VRVideoRules.GetLoopModeLabel(42));
        }

        [Theory]
        [InlineData(25.0f, 10.0f, 25.0f, false, true)]
        [InlineData(26.5f, 10.0f, 25.0f, false, true)]
        [InlineData(24.9f, 10.0f, 25.0f, false, false)]
        [InlineData(25.0f, 10.0f, 25.0f, true, false)]
        [InlineData(11.0f, 10.0f, 11.0f, false, false)]
        [InlineData(11.5f, 10.0f, 11.01f, false, true)]
        [InlineData(15.0f, -1.0f, 10.0f, false, false)]
        [InlineData(15.0f, 10.0f, -1.0f, false, false)]
        [InlineData(15.0f, 10.0f, 5.0f, false, false)]
        public void EvaluateAbLoopRespectsBoundsLiveAndMinimumSpan(
            float currentTime,
            float loopStart,
            float loopEnd,
            bool isLive,
            bool expected)
        {
            Assert.Equal(expected, VRVideoRules.EvaluateAbLoop(currentTime, loopStart, loopEnd, isLive));
        }

        [Fact]
        public void EvaluateAbLoopRejectsNaNAndInfinity()
        {
            Assert.False(VRVideoRules.EvaluateAbLoop(float.NaN, 10f, 25f, false));
            Assert.False(VRVideoRules.EvaluateAbLoop(float.PositiveInfinity, 10f, 25f, false));
            Assert.False(VRVideoRules.EvaluateAbLoop(30f, float.NaN, 25f, false));
            Assert.False(VRVideoRules.EvaluateAbLoop(30f, 10f, float.PositiveInfinity, false));
        }

        [Fact]
        public void ComputeFadeGainRampsClampsAndHandlesEdgeDurations()
        {
            // Linear fade-in over 0.6s
            Assert.Equal(0.5f, VRVideoRules.ComputeFadeGain(0f, 1f, 0.3f, 0.6f), 3);
            Assert.Equal(1.0f, VRVideoRules.ComputeFadeGain(0.8f, 1f, 0.3f, 0.6f), 3);

            // Linear fade-out over 0.6s
            Assert.Equal(0.5f, VRVideoRules.ComputeFadeGain(1f, 0f, 0.3f, 0.6f), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeFadeGain(0.2f, 0f, 0.3f, 0.6f), 3);

            // fadeDuration <= 0 snaps immediately to clamped target
            Assert.Equal(1.0f, VRVideoRules.ComputeFadeGain(0f, 1f, 0.016f, 0f), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeFadeGain(1f, 0f, 0.016f, -1f), 3);
            Assert.Equal(1.0f, VRVideoRules.ComputeFadeGain(0f, 2.5f, 0.016f, 0f), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeFadeGain(1f, -0.5f, 0.016f, 0f), 3);

            // deltaTime <= 0 keeps clamped current
            Assert.Equal(0.4f, VRVideoRules.ComputeFadeGain(0.4f, 1f, 0f, 0.6f), 3);
            Assert.Equal(0.4f, VRVideoRules.ComputeFadeGain(0.4f, 1f, -0.1f, 0.6f), 3);
            Assert.Equal(1.0f, VRVideoRules.ComputeFadeGain(1.5f, 0f, 0f, 0.6f), 3);

            // NaN / Infinity safety
            Assert.InRange(VRVideoRules.ComputeFadeGain(float.NaN, 0.5f, 0.1f, 0.6f), 0f, 1f);
            Assert.InRange(VRVideoRules.ComputeFadeGain(0.5f, float.NaN, 0.1f, 0.6f), 0f, 1f);
            Assert.Equal(0.5f, VRVideoRules.ComputeFadeGain(0.5f, 1f, float.NaN, 0.6f), 3);
        }

        [Fact]
        public void FormatKaraokeStageToastFormatsBadgesSanitizesAndClampsTo96Chars()
        {
            // Blank singer and title returns empty string
            Assert.Equal("", VRVideoRules.FormatKaraokeStageToast("", "", 0, 1.0f, false, "Next"));
            Assert.Equal("", VRVideoRules.FormatKaraokeStageToast(null, "   ", 0, 1.0f, false, null));

            // Full karaoke stage toast with singer, badges, deduped [Singer] prefix, and next track
            string full = VRVideoRules.FormatKaraokeStageToast(
                "Alice",
                "[Alice] Bohemian Rhapsody",
                2,
                1.25f,
                true,
                "Don't Stop Me Now");
            string[] lines = full.Split('\n');
            Assert.Equal(2, lines.Length);
            Assert.Equal("KARAOKE [Alice]: Bohemian Rhapsody [INST] [+2st] [1.25x]", lines[0]);
            Assert.Equal("UP NEXT: Don't Stop Me Now", lines[1]);

            // Negative pitch and 0.75x / 1.5x speed formatting
            string negPitch = VRVideoRules.FormatKaraokeStageToast("Bob", "Yesterday", -3, 1.5f, false, "");
            Assert.Equal("KARAOKE [Bob]: Yesterday [-3st] [1.5x]", negPitch);
            Assert.DoesNotContain("\n", negPitch);

            // Markup and newline sanitization
            string sanitized = VRVideoRules.FormatKaraokeStageToast(
                "<b>DJ\nStar</b>",
                "<script>Neon\tNight</script>",
                -1,
                0.75f,
                true,
                "<i>Next\r\nSong</i>");
            Assert.DoesNotContain("<", sanitized);
            Assert.DoesNotContain(">", sanitized);
            Assert.False(Regex.IsMatch(sanitized, @"[^\x00-\x7F]"), "Karaoke toast must be pure ASCII");

            // Strict <= 96 chars/line limit even with huge inputs and all DSP badges
            string veryLong = VRVideoRules.FormatKaraokeStageToast(
                new string('S', 50),
                new string('T', 160),
                4,
                1.25f,
                true,
                new string('N', 160));
            string[] longLines = veryLong.Split('\n');
            Assert.Equal(2, longLines.Length);
            Assert.True(longLines[0].Length <= 96, "Line 1 exceeded 96 chars: " + longLines[0].Length);
            Assert.True(longLines[1].Length <= 96, "Line 2 exceeded 96 chars: " + longLines[1].Length);
            Assert.False(Regex.IsMatch(veryLong, @"[^\x00-\x7F]"), "Karaoke toast must be pure ASCII");
        }

        [Fact]
        public void V200CreatorEventApiFadeLoopAbRemoteAndMultiZoneContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string audioBridgePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoAudioLinkBridge.cs");
            string screenMgrPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoScreenManager.cs");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string lightingHookPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoCinemaLightingHook.cs");
            string portableRemotePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoPortableRemote.cs");
            string subCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoSubtitleController.cs");
            string uiCtrlPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            // 1. Package bumped to 2.1.0
            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            // 2. Smooth 0.6s Audio Fade & Audio Zones
            string audioBridge = File.ReadAllText(audioBridgePath);
            Assert.Contains("public float audioFadeDurationSeconds = 0.6f;", audioBridge);
            Assert.Contains("public void TriggerFadeIn()", audioBridge);
            Assert.Contains("public void TriggerFadeOut()", audioBridge);
            Assert.Contains("public void SetZoneVolumeMultiplier(float mult)", audioBridge);
            Assert.Contains("VRVideoRules.ComputeFadeGain(", audioBridge);

            // 3. Multi-Zone Secondary Screens
            string screenMgr = File.ReadAllText(screenMgrPath);
            Assert.Contains("public Renderer[] secondaryScreens;", screenMgr);
            Assert.Contains("public int[] secondaryScreenAspectModes;", screenMgr);
            Assert.Contains("public int GetEffectiveSecondaryAspectMode(int index)", screenMgr);

            // 4. Remote Client Additive State & Config
            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("public bool remoteLiveIngestEnabled = false;", remoteClient);
            Assert.Contains("public bool remoteAudioDspEnabled = false;", remoteClient);
            Assert.Contains("public string remoteWorldProfileSlug = \"\";", remoteClient);
            Assert.Contains("public bool roomStateUpvoteQueueEnabled = false;", remoteClient);
            Assert.Contains("public int[] roomStateItemPitchSemitones = new int[0];", remoteClient);
            Assert.Contains("public float[] roomStateItemPlaybackSpeeds = new float[0];", remoteClient);
            Assert.Contains("public bool[] roomStateItemVocalReduces = new bool[0];", remoteClient);
            Assert.Contains("public int[] roomStateItemVotes = new int[0];", remoteClient);

            // 5. PlayerCore Creator Event-API, 3-State Loop & Synced A-B Repeat
            string playerCore = File.ReadAllText(playerCorePath);
            Assert.Contains("public UdonSharpBehaviour[] creatorEventListeners;", playerCore);
            Assert.Contains("OnVRVideoTrackStarted", playerCore);
            Assert.Contains("OnVRVideoPlaybackStateChanged", playerCore);
            Assert.Contains("OnVRVideoAudioModeChanged", playerCore);
            Assert.Contains("OnVRVideoEventSyncChanged", playerCore);
            Assert.Contains("public int GetActiveMediaType()", playerCore);
            Assert.Contains("public string GetActiveSingerName()", playerCore);
            Assert.Contains("public int GetLoopMode()", playerCore);
            Assert.Contains("public bool HasAbLoop()", playerCore);
            Assert.Contains("public float GetAbLoopStart()", playerCore);
            Assert.Contains("public float GetAbLoopEnd()", playerCore);
            Assert.Contains("public bool IsEventSyncActive()", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedLoopMode = VRVideoRules.LOOP_OFF;", playerCore);
            Assert.Contains("[UdonSynced] private float _syncedAbLoopStart = -1f;", playerCore);
            Assert.Contains("[UdonSynced] private float _syncedAbLoopEnd = -1f;", playerCore);
            Assert.Contains("public void CycleLoopMode()", playerCore);
            Assert.Contains("public void MarkAbLoopPoint()", playerCore);
            Assert.Contains("public void ClearAbLoop()", playerCore);
            Assert.Contains("VRVideoRules.EvaluateAbLoop(", playerCore);
            Assert.Contains("audioLinkBridge.TriggerFadeIn();", playerCore);
            Assert.Contains("subtitleController.ShowKaraokeStageToast(", playerCore);

            // 6. Drop-In VRVideoCinemaLightingHook
            Assert.True(File.Exists(lightingHookPath));
            string lightingHook = File.ReadAllText(lightingHookPath);
            Assert.Contains("public Light[] houseLights;", lightingHook);
            Assert.Contains("public Renderer[] houseEmissiveRenderers;", lightingHook);
            Assert.Contains("public float idleIntensity", lightingHook);
            Assert.Contains("public float audioClubIntensity", lightingHook);
            Assert.Contains("public float cinemaVideoIntensity", lightingHook);
            Assert.Contains("public GameObject[] enableOnVideo;", lightingHook);
            Assert.Contains("public GameObject[] enableOnAudioClub;", lightingHook);
            Assert.Contains("public GameObject[] enableOnIdle;", lightingHook);
            Assert.Contains("public void OnVRVideoTrackStarted()", lightingHook);
            Assert.Contains("public void OnVRVideoPlaybackStateChanged()", lightingHook);
            Assert.Contains("public void OnVRVideoAudioModeChanged()", lightingHook);
            Assert.Contains("isVideoPlaying", lightingHook);
            Assert.Contains("isAudioClubMode", lightingHook);

            // 7. Grabbable VRVideoPortableRemote
            Assert.True(File.Exists(portableRemotePath));
            string portableRemote = File.ReadAllText(portableRemotePath);
            Assert.Contains("public VRC_Pickup pickup;", portableRemote);
            Assert.Contains("public Transform homeTransform;", portableRemote);
            Assert.Contains("public RawImage roomQrImage;", portableRemote);
            Assert.Contains("public void ResetPosition()", portableRemote);
            Assert.Contains("public void OnVRVideoStateChanged()", portableRemote);
            Assert.Contains("public void OnVRVideoRoomQrUpdated()", portableRemote);

            // 8. UIController & SubtitleController v2.0.0 hooks
            string uiCtrl = File.ReadAllText(uiCtrlPath);
            Assert.Contains("public TextMeshProUGUI loopModeLabel;", uiCtrl);
            Assert.Contains("public TextMeshProUGUI abLoopLabel;", uiCtrl);
            Assert.Contains("public void OnCycleLoopModeClicked()", uiCtrl);
            Assert.Contains("public void OnMarkAbLoopClicked()", uiCtrl);

            string subCtrl = File.ReadAllText(subCtrlPath);
            Assert.Contains("public void ShowKaraokeStageToast(", subCtrl);
            Assert.Contains("VRVideoRules.FormatKaraokeStageToast(", subCtrl);

            // 9. Setup Window (World Profile Slug + 4 Prefabs + Tab 0 Loop/A-B) & Showcase World v2.0.0
            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("World Profile Slug", setupWin);
            Assert.Contains("/api/v1/profiles/", setupWin);
            Assert.Contains("VRVideo_PortableRemote", setupWin);
            Assert.Contains("OnCycleLoopModeClicked", setupWin);
            Assert.Contains("OnMarkAbLoopClicked", setupWin);
            Assert.DoesNotContain("v1.9.0", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("VRVideoCinemaLightingHook", worldBuilder);
            Assert.Contains("VRVideo_PortableRemote", worldBuilder);
            Assert.Contains("screenMgr.secondaryScreens", worldBuilder);
            Assert.Contains("BarDjPreviewScreen", worldBuilder);
            Assert.Contains("08_v200_remote_and_zone.png", worldBuilder);
            Assert.DoesNotContain("v1.9.0", worldBuilder);
            Assert.False(worldBuilder.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(worldBuilder.IndexOf("blueprintId", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        // ---- v2.1.0 Per-Room Idle Branding Unit & Contract Tests ----

        [Fact]
        public void BrandingModeConstantsHaveExpectedValues()
        {
            Assert.Equal(0, VRVideoRules.BRANDING_GLOBAL);
            Assert.Equal(1, VRVideoRules.BRANDING_CUSTOM);
            Assert.Equal(2, VRVideoRules.BRANDING_NONE);
        }

        [Theory]
        [InlineData("global", VRVideoRules.BRANDING_GLOBAL)]
        [InlineData("GLOBAL", VRVideoRules.BRANDING_GLOBAL)]
        [InlineData("  Global  ", VRVideoRules.BRANDING_GLOBAL)]
        [InlineData("custom", VRVideoRules.BRANDING_CUSTOM)]
        [InlineData("CUSTOM", VRVideoRules.BRANDING_CUSTOM)]
        [InlineData("  Custom\t", VRVideoRules.BRANDING_CUSTOM)]
        [InlineData("none", VRVideoRules.BRANDING_NONE)]
        [InlineData("NONE", VRVideoRules.BRANDING_NONE)]
        [InlineData(" None ", VRVideoRules.BRANDING_NONE)]
        [InlineData("", VRVideoRules.BRANDING_GLOBAL)]
        [InlineData("   ", VRVideoRules.BRANDING_GLOBAL)]
        [InlineData(null, VRVideoRules.BRANDING_GLOBAL)]
        [InlineData("default", VRVideoRules.BRANDING_GLOBAL)]
        [InlineData("invalid", VRVideoRules.BRANDING_GLOBAL)]
        public void ParseRoomBrandingModeHandlesCaseWhitespaceNullAndUnknownSafely(string rawMode, int expectedMode)
        {
            Assert.Equal(expectedMode, VRVideoRules.ParseRoomBrandingMode(rawMode));
        }

        [Fact]
        public void ComputeRoomPinTagMatchesBrandingSeqParityAndPreventsReplayAcrossRoomsAndSeqs()
        {
            // Exact parity with Python rooms.py compute_room_pin_tag(room_id, branding_seq, pin)
            Assert.Equal("4b70f0ae", VRVideoRules.ComputeRoomPinTag(0, 1, "1234"));
            Assert.Equal("6c7cc06e", VRVideoRules.ComputeRoomPinTag(41, 7, "4829"));
            Assert.Equal("5c435602", VRVideoRules.ComputeRoomPinTag(511, 42, "9999"));
            Assert.Equal("", VRVideoRules.ComputeRoomPinTag(0, 1, ""));
            Assert.Equal("", VRVideoRules.ComputeRoomPinTag(0, 1, null));

            // Sequential branding updates (seq 1 -> 2 -> 3) produce distinct tags, blocking replay & tampering
            string seq1 = VRVideoRules.ComputeRoomPinTag(12, 1, "4829");
            string seq2 = VRVideoRules.ComputeRoomPinTag(12, 2, "4829");
            string otherRoom = VRVideoRules.ComputeRoomPinTag(13, 1, "4829");
            string wrongPin = VRVideoRules.ComputeRoomPinTag(12, 1, "4828");

            Assert.Equal(8, seq1.Length);
            Assert.Equal(8, seq2.Length);
            Assert.NotEqual(seq1, seq2);
            Assert.NotEqual(seq1, otherRoom);
            Assert.NotEqual(seq1, wrongPin);
            Assert.NotEqual(seq2, otherRoom);
        }

        [Fact]
        public void V210PerRoomIdleBrandingContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgJsonPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "package.json");
            string rulesPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRules.cs");
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            // 1. Package bumped to 2.1.0
            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            // 2. VRVideoRules branding mode constants & parser
            string rules = File.ReadAllText(rulesPath);
            Assert.Contains("public const int BRANDING_GLOBAL = 0;", rules);
            Assert.Contains("public const int BRANDING_CUSTOM = 1;", rules);
            Assert.Contains("public const int BRANDING_NONE = 2;", rules);
            Assert.Contains("public static int ParseRoomBrandingMode(string rawMode)", rules);

            // 3. VRVideoRemoteClient pre-baked roomBrandingUrls, state/config parsing & composite cache keys
            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("[Header(\"Optional Pre-Baked Per-Room Branding (v2.1+)\")]", remoteClient);
            Assert.Contains("public VRCUrl[] roomBrandingUrls;", remoteClient);
            Assert.Contains("public bool remoteRoomBrandingEnabled = true;", remoteClient);
            Assert.Contains("public bool remoteRoomBrandingRequirePin = false;", remoteClient);
            Assert.Contains("public int roomStateBrandingMode = VRVideoRules.BRANDING_GLOBAL;", remoteClient);
            Assert.Contains("public string roomStateBrandingVersion = \"\";", remoteClient);
            Assert.Contains("public int roomStateBrandingSeq = 0;", remoteClient);
            Assert.Contains("public string roomStateBrandingPinTag = \"\";", remoteClient);
            Assert.Contains("VRVideoRules.ParseRoomBrandingMode(ReadString(root, \"brandingMode\", \"global\"))", remoteClient);
            Assert.Contains("ReadString(root, \"brandingVersion\", \"\")", remoteClient);
            Assert.Contains("ReadInt(root, \"brandingSeq\", 0, 0, 2000000000)", remoteClient);
            Assert.Contains("ReadString(root, \"brandingPinTag\", \"\")", remoteClient);
            Assert.Contains("ReadBool(root, \"roomBrandingEnabled\", true)", remoteClient);
            Assert.Contains("ReadBool(root, \"roomBrandingRequirePin\", false)", remoteClient);
            Assert.Contains("public void RequestRoomIdleBranding(int roomId, string version)", remoteClient);
            Assert.Contains("string key = \"global:\" + remoteIdleBrandingVersion;", remoteClient);
            Assert.Contains("string key = \"room:\" + roomId.ToString() + \":\" + version;", remoteClient);
            Assert.Contains("private string _pendingBrandingVersion = \"\";", remoteClient);
            Assert.Contains("_loadedBrandingVersion = _pendingBrandingVersion;", remoteClient);
            Assert.Matches(@"public override void OnImageLoadError\(IVRCImageDownload result\)[\s\S]*?if \(meta >= 0\)[\s\S]*?RequestIdleBranding\(\);", remoteClient);

            // 4. VRVideoPlayerCore [UdonSynced] room branding, PIN check, ApplyIdleBrandingLocally & room-switch reset
            string playerCore = File.ReadAllText(playerCorePath);
            Assert.Contains("[UdonSynced] private int _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;", playerCore);
            Assert.Contains("[UdonSynced] private string _syncedRoomBrandingVersion = \"\";", playerCore);
            Assert.Contains("VRVideoRules.ComputeRoomPinTag(_syncedRemoteRoom, remoteClient.roomStateBrandingSeq, _syncedWorldPin)", playerCore);
            Assert.Contains("private void ApplyIdleBrandingLocally()", playerCore);
            Assert.Contains("remoteClient.ClearIdleBrandingTexture();", playerCore);
            Assert.Contains("remoteClient.RequestRoomIdleBranding(_syncedRemoteRoom, _syncedRoomBrandingVersion);", playerCore);
            Assert.Contains("remoteClient.RequestIdleBranding();", playerCore);
            Assert.Matches(@"private void AssignFreeRemoteRoomAsOwner\(\)[\s\S]*?_syncedRoomBrandingMode = VRVideoRules\.BRANDING_GLOBAL;[\s\S]*?_syncedRoomBrandingVersion = """";", playerCore);
            Assert.Matches(@"public void SetRemoteRoom\(int roomId\)[\s\S]*?_syncedRoomBrandingMode = VRVideoRules\.BRANDING_GLOBAL;[\s\S]*?_syncedRoomBrandingVersion = """";", playerCore);
            Assert.Matches(@"private void Start\(\)[\s\S]*?ApplyIdleBrandingLocally\(\);", playerCore);
            Assert.Matches(@"public override void OnDeserialization\(\)[\s\S]*?ApplyIdleBrandingLocally\(\);", playerCore);
            Assert.Matches(@"public void HandleRemoteConfigUpdated\(\)[\s\S]*?ApplyIdleBrandingLocally\(\);", playerCore);
            Assert.Matches(@"public void HandleRemoteRoomStateUpdated\(\)[\s\S]*?ApplyIdleBrandingLocally\(\);", playerCore);
            Assert.Matches(@"private void ApplyRemoteRoomLocally\(\)[\s\S]*?ApplyIdleBrandingLocally\(\);", playerCore);

            // 5. VRVideoSetupWindow bakes 512 roomBrandingUrls (/api/v1/rooms/0..511/branding/idle.jpg)
            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("remote.roomBrandingUrls = CreateVrcUrlPoolWithSuffix(cleanBase + \"/api/v1/rooms/\", \"/branding/idle.jpg\", VRVideoRules.MAX_ROOMS);", setupWin);
            Assert.DoesNotContain("v2.0.0", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            // 6. Showcase World Builder refreshed to v2.1.0 highlighting Per-Room Idle Branding
            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("Per-Room Idle Branding", worldBuilder);
            Assert.Contains("Global / Custom / None", worldBuilder);
            Assert.DoesNotContain("v2.0.0", worldBuilder);
            Assert.False(worldBuilder.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(worldBuilder.IndexOf("blueprintId", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        // ---- v2.3.0 Production 3D Creator Prefab Suite, Models, PBR Materials, QR Stand & Auto-Attach Tests ----

        [Fact]
        public void V230CreatorPrefabsModelsMaterialsQrStandAndAutoAttachContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string pkgJsonPath = Path.Combine(pkgDir, "package.json");
            string postprocessorPath = Path.Combine(pkgDir, "Editor", "VRVideoModelImporterPostprocessor.cs");
            string qrStandPath = Path.Combine(pkgDir, "Runtime", "UI", "VRVideoQrStand.cs");
            string setupWinPath = Path.Combine(pkgDir, "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");
            string prefabsDir = Path.Combine(pkgDir, "Runtime", "Prefabs");
            string assetsDir = Path.Combine(prefabsDir, "Assets");
            string modelsDir = Path.Combine(prefabsDir, "Models");

            // 1. Package bumped to 2.3.0
            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            // 2. VRVideoModelImporterPostprocessor scoped strictly to package FBX models
            Assert.True(File.Exists(postprocessorPath), "Missing VRVideoModelImporterPostprocessor.cs");
            string postSrc = File.ReadAllText(postprocessorPath);
            Assert.Contains("AssetPostprocessor", postSrc);
            Assert.Contains("Packages/com.vrvideo.player/Runtime/Prefabs/Models/", postSrc);
            Assert.Contains("importer.generateSecondaryUV = true;", postSrc);
            Assert.Contains("importer.isReadable = false;", postSrc);
            Assert.Contains("importer.importCameras = false;", postSrc);
            Assert.Contains("importer.importLights = false;", postSrc);
            Assert.Contains("importer.importAnimation = false;", postSrc);
            Assert.Contains("ModelImporterMaterialImportMode.ImportStandard", postSrc);
            Assert.Contains("ModelImporterMeshCompression.Low", postSrc);
            Assert.False(Regex.IsMatch(postSrc, @"[^\x00-\x7F]"), "VRVideoModelImporterPostprocessor.cs must remain pure ASCII");

            // 3. VRVideoQrStand UdonSharp listener (pure ASCII, zero network calls)
            Assert.True(File.Exists(qrStandPath), "Missing VRVideoQrStand.cs");
            string qrSrc = File.ReadAllText(qrStandPath);
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", qrSrc);
            Assert.Contains("public VRVideoPlayerCore core;", qrSrc);
            Assert.Contains("public VRVideoRemoteClient remoteClient;", qrSrc);
            Assert.Contains("public RawImage qrImage;", qrSrc);
            Assert.Contains("public TextMeshProUGUI roomLabel;", qrSrc);
            Assert.Contains("public TextMeshProUGUI urlLabel;", qrSrc);
            Assert.Contains("public TextMeshProUGUI pinLabel;", qrSrc);
            Assert.Contains("public void OnVRVideoStateChanged()", qrSrc);
            Assert.Contains("public void OnVRVideoRoomQrUpdated()", qrSrc);
            Assert.Contains("public void OnVRVideoCatalogUpdated()", qrSrc);
            Assert.Contains("core.IsWorldPinEnabled()", qrSrc);
            Assert.DoesNotContain("VRCStringDownloader", qrSrc);
            Assert.DoesNotContain("VRCImageDownloader", qrSrc);
            Assert.False(Regex.IsMatch(qrSrc, @"[^\x00-\x7F]"), "VRVideoQrStand.cs must remain pure ASCII");

            // 4. All 15 sculpted Quest-safe Blender .fbx hardware models exist non-empty
            string[] expectedModels = new string[]
            {
                "VRV_ModernGlass_Frame.fbx",
                "VRV_ModernGlass_Soundbar.fbx",
                "VRV_ModernGlass_Pedestal.fbx",
                "VRV_Cinema_Frame21x9.fbx",
                "VRV_Cinema_Podium.fbx",
                "VRV_StudioSpeakerTower.fbx",
                "VRV_Club_TrussStage.fbx",
                "VRV_Club_DJBooth.fbx",
                "VRV_Club_SubStack.fbx",
                "VRV_WallTV_Frame.fbx",
                "VRV_WallControlDock.fbx",
                "VRV_PortableTablet_Body.fbx",
                "VRV_PortableTablet_Dock.fbx",
                "VRV_SecondaryMonitor.fbx",
                "VRV_TabletopQrStand.fbx"
            };
            Assert.Equal(15, expectedModels.Length);
            foreach (string fbxName in expectedModels)
            {
                string fbxPath = Path.Combine(modelsDir, fbxName);
                Assert.True(File.Exists(fbxPath), "Missing sculpted FBX model: " + fbxPath);
                Assert.True(new FileInfo(fbxPath).Length > 1000, "FBX model is unexpectedly empty: " + fbxPath);
            }

            // 5. All 9 shared Standard PBR materials exist in Runtime/Prefabs/Assets/
            string[] expectedMaterials = new string[]
            {
                "VRV_Mat_AnodizedDark.mat",
                "VRV_Mat_BrushedTitanium.mat",
                "VRV_Mat_MatteChassis.mat",
                "VRV_Mat_AcousticGrille.mat",
                "VRV_Mat_WalnutWood.mat",
                "VRV_Mat_SatinBrass.mat",
                "VRV_Mat_DarkGlass.mat",
                "VRV_Mat_EmissiveCyan.mat",
                "VRV_Mat_EmissiveMagenta.mat"
            };
            Assert.Equal(9, expectedMaterials.Length);
            foreach (string matName in expectedMaterials)
            {
                string matPath = Path.Combine(assetsDir, matName);
                Assert.True(File.Exists(matPath), "Missing shared PBR material: " + matPath);
                Assert.True(new FileInfo(matPath).Length > 100, "Shared PBR material is unexpectedly small: " + matPath);
            }

            // 6. All 8 self-contained VPM Creator Prefabs exist and contain ZERO references to Assets/VRVideoGenerated/
            string[] expectedPrefabs = new string[]
            {
                "VRVideo_ModernGlass.prefab",
                "VRVideo_CinemaConsole.prefab",
                "VRVideo_ClubDJDeck.prefab",
                "VRVideo_WallMountTV.prefab",
                "VRVideo_PortableRemote.prefab",
                "VRVideo_SecondaryScreen_TV.prefab",
                "VRVideo_SpeakerTower_AudioLink.prefab",
                "VRVideo_QRStand_Tabletop.prefab"
            };
            Assert.Equal(8, expectedPrefabs.Length);

            // Collect any GUIDs from test-world/Assets/VRVideoGenerated/*.meta to ensure zero prefab leaks
            var generatedGuids = new System.Collections.Generic.HashSet<string>(StringComparer.OrdinalIgnoreCase);
            string testGenDir = Path.Combine(repoRoot, "test-world", "Assets", "VRVideoGenerated");
            if (Directory.Exists(testGenDir))
            {
                foreach (string metaPath in Directory.GetFiles(testGenDir, "*.meta", SearchOption.AllDirectories))
                {
                    Match m = Regex.Match(File.ReadAllText(metaPath), @"(?m)^guid:\s*([0-9a-fA-F]{32})\s*$");
                    if (m.Success) generatedGuids.Add(m.Groups[1].Value);
                }
            }

            foreach (string prefabName in expectedPrefabs)
            {
                string prefabPath = Path.Combine(prefabsDir, prefabName);
                Assert.True(File.Exists(prefabPath), "Missing VPM Creator Prefab: " + prefabPath);
                string yaml = File.ReadAllText(prefabPath);
                Assert.True(yaml.Length > 500, "Prefab YAML is unexpectedly tiny: " + prefabPath);
                Assert.DoesNotContain("Assets/VRVideoGenerated", yaml);
                foreach (string genGuid in generatedGuids)
                {
                    Assert.DoesNotContain(genGuid, yaml);
                }
            }

            // 7. VRVideoSetupWindow wires 4 Skins, 9 PBR Materials, FBX Instantiation & 1-Click Auto-Attach
            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("public const int SKIN_WALL_MOUNT_TV = 3;", setupWin);
            Assert.Contains("EnsureSharedPbrMaterials(", setupWin);
            Assert.Contains("InstantiateModelWithSharedPbr(", setupWin);
            Assert.Contains("AttachPortableRemoteToCore(", setupWin);
            Assert.Contains("AttachSecondaryScreenToCore(", setupWin);
            Assert.Contains("AttachSpeakerTowerToCore(", setupWin);
            Assert.Contains("AttachQrStandToCore(", setupWin);
            Assert.DoesNotContain("v2.1.0", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            // 8. Showcase World Builder compiles 12 UdonSharp assets, mounts 3D hardware + Showroom & studio cameras
            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("Packages/com.vrvideo.player/Runtime/UI/VRVideoQrStand.cs", worldBuilder);
            Assert.Contains("BuildPrefabShowroom(", worldBuilder);
            Assert.Contains("VRV_StudioSpeakerTower", worldBuilder);
            Assert.Contains("VRV_Cinema_Podium", worldBuilder);
            Assert.Contains("VRV_SecondaryMonitor", worldBuilder);
            Assert.Contains("VRVideo_QRStand_Tabletop", worldBuilder);
            Assert.Contains("v230_podium_and_speakers.png", worldBuilder);
            Assert.Contains("v230_lounge_tablet_qr.png", worldBuilder);
            Assert.Contains("v230_prefab_showroom.png", worldBuilder);
            Assert.DoesNotContain("v2.1.0", worldBuilder);
            Assert.False(worldBuilder.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(worldBuilder.IndexOf("blueprintId", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        // ---- v2.4.0 Fast Multiplayer Sync & Latency Turbo Unit & Contract Tests ----

        [Fact]
        public void V240SyncLatencyConstantsHaveExpectedValues()
        {
            Assert.Equal(2.0f, VRVideoRules.DEFAULT_SYNC_INTERVAL_SECONDS, 3);
            Assert.Equal(1.0f, VRVideoRules.DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS, 3);
            Assert.Equal(0.6f, VRVideoRules.FAST_CONVERGE_DRIFT_THRESHOLD_SECONDS, 3);
            Assert.Equal(0.25f, VRVideoRules.AVPRO_SEEK_COMPENSATION_SECONDS, 3);
            Assert.Equal(4.0f, VRVideoRules.MIN_DRIFT_SEEK_COOLDOWN_SECONDS, 3);
        }

        [Fact]
        public void ComputeCompensatedSeekTargetAppliesCompensationClampsAndWrapsCleanly()
        {
            // Normal AVPro +0.25s seek compensation on finite non-looping track
            Assert.Equal(30.25f, VRVideoRules.ComputeCompensatedSeekTarget(30.0f, 180.0f, 0.25f, false), 3);

            // Zero and negative compensation are ignored (no backward shift)
            Assert.Equal(30.0f, VRVideoRules.ComputeCompensatedSeekTarget(30.0f, 180.0f, 0.0f, false), 3);
            Assert.Equal(30.0f, VRVideoRules.ComputeCompensatedSeekTarget(30.0f, 180.0f, -0.5f, false), 3);

            // Non-looping finite duration clamps safely to [0, duration - 0.25f]
            Assert.Equal(179.75f, VRVideoRules.ComputeCompensatedSeekTarget(179.6f, 180.0f, 0.25f, false), 3);
            Assert.Equal(179.75f, VRVideoRules.ComputeCompensatedSeekTarget(185.0f, 180.0f, 0.25f, false), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeCompensatedSeekTarget(0.1f, 0.2f, 0.25f, false), 3);

            // Looping with duration > 1.0f wraps cleanly past loop boundary
            Assert.Equal(0.15f, VRVideoRules.ComputeCompensatedSeekTarget(179.9f, 180.0f, 0.25f, true), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeCompensatedSeekTarget(179.75f, 180.0f, 0.25f, true), 3);
            Assert.Equal(10.25f, VRVideoRules.ComputeCompensatedSeekTarget(10.0f, 180.0f, 0.25f, true), 3);
            Assert.Equal(0.75f, VRVideoRules.ComputeCompensatedSeekTarget(360.5f, 180.0f, 0.25f, true), 3);

            // Very short looping clip (duration <= 1.0f) clamps instead of wrapping rapidly
            Assert.Equal(0.55f, VRVideoRules.ComputeCompensatedSeekTarget(0.5f, 0.8f, 0.25f, true), 3);

            // Unknown (<= 0) or infinite duration does not clamp upper bound
            Assert.Equal(45.25f, VRVideoRules.ComputeCompensatedSeekTarget(45.0f, 0.0f, 0.25f, false), 3);
            Assert.Equal(45.25f, VRVideoRules.ComputeCompensatedSeekTarget(45.0f, float.PositiveInfinity, 0.25f, false), 3);

            // Negative / NaN / Infinity safety: always >= 0f
            Assert.Equal(0.0f, VRVideoRules.ComputeCompensatedSeekTarget(-5.0f, 180.0f, 0.25f, false), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeCompensatedSeekTarget(float.NaN, 180.0f, 0.25f, false), 3);
            Assert.Equal(0.0f, VRVideoRules.ComputeCompensatedSeekTarget(float.PositiveInfinity, 180.0f, 0.25f, false), 3);
            Assert.Equal(10.0f, VRVideoRules.ComputeCompensatedSeekTarget(10.0f, 180.0f, float.NaN, false), 3);
        }

        [Fact]
        public void ShouldCorrectDriftWithCooldownEnforcesCooldownLiveSkipAndLoopSeam()
        {
            // Cooldown blocks drift correction even when drift exceeds threshold
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 15.0f, 1.0f, 0.5f, 4.0f, false, false, 180.0f));
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 15.0f, 1.0f, 3.99f, 4.0f, false, false, 180.0f));
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 15.0f, 1.0f, float.NaN, 4.0f, false, false, 180.0f));

            // Cooldown elapsed allows drift correction when drift >= threshold
            Assert.True(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 11.2f, 1.0f, 4.0f, 4.0f, false, false, 180.0f));
            Assert.True(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 11.2f, 1.0f, 10.0f, 4.0f, false, false, 180.0f));
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 10.6f, 1.0f, 10.0f, 4.0f, false, false, 180.0f));

            // Fast-converge tight threshold (0.6f) with cooldown bypassed (0f)
            Assert.True(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 10.7f, 0.6f, 0.5f, 0.0f, false, false, 180.0f));
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 10.4f, 0.6f, 0.5f, 0.0f, false, false, 180.0f));

            // Live stream never seeks even when cooldown elapsed and drift is huge
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(10.0f, 50.0f, 1.0f, 20.0f, 4.0f, true, false, 0.0f));

            // Loop seam awareness preserved: 179.7s vs 0.1s on 180s video is only 0.4s apart
            Assert.False(VRVideoRules.ShouldCorrectDriftWithCooldown(179.7f, 0.1f, 1.0f, 10.0f, 4.0f, false, true, 180.0f));
            Assert.True(VRVideoRules.ShouldCorrectDriftWithCooldown(177.5f, 0.1f, 1.0f, 10.0f, 4.0f, false, true, 180.0f));
        }

        [Fact]
        public void TrimSyncedTitleTrimsSanitizesHandlesDefaultMaxLenAndSurrogatesSafely()
        {
            // Null / empty / whitespace
            Assert.Equal("", VRVideoRules.TrimSyncedTitle(null, 80));
            Assert.Equal("", VRVideoRules.TrimSyncedTitle("", 80));
            Assert.Equal("", VRVideoRules.TrimSyncedTitle("   \r\n\t  ", 80));

            // Short and exact-length strings pass through cleaned of newlines/tabs
            Assert.Equal("Short Title", VRVideoRules.TrimSyncedTitle("  Short\tTitle\r\n", 80));
            string exact80 = new string('X', 80);
            Assert.Equal(exact80, VRVideoRules.TrimSyncedTitle(exact80));
            Assert.Equal(exact80, VRVideoRules.TrimSyncedTitle(exact80, 0)); // <= 0 falls back to default 80

            // Over-length string trims cleanly to <= maxLen with pure-ASCII "..."
            string longTitle = new string('A', 120);
            string trimmedDefault = VRVideoRules.TrimSyncedTitle(longTitle);
            Assert.Equal(80, trimmedDefault.Length);
            Assert.EndsWith("...", trimmedDefault);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", trimmedDefault);

            string trimmed20 = VRVideoRules.TrimSyncedTitle("This is a very long track title for VRChat sync", 20);
            Assert.True(trimmed20.Length <= 20);
            Assert.EndsWith("...", trimmed20);

            // Tiny maxLen <= 3 truncates without ellipsis overflow
            Assert.Equal("ABC", VRVideoRules.TrimSyncedTitle("ABCDEF", 3));
            Assert.Equal("AB", VRVideoRules.TrimSyncedTitle("ABCDEF", 2));

            // Surrogate pair boundary protection (never leaves dangling high surrogate)
            string withSurrogate = "123456\uD83C\uDFB5XYZ";
            string cutAtSurrogate = VRVideoRules.TrimSyncedTitle(withSurrogate, 10); // cut = 7 hits high surrogate at index 6
            Assert.True(cutAtSurrogate.Length <= 10);
            Assert.False(char.IsHighSurrogate(cutAtSurrogate[cutAtSurrogate.Length - 4]));
            Assert.EndsWith("...", cutAtSurrogate);
        }

        [Fact]
        public void V240FastMultiplayerSyncAndLatencyTurboContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string pkgJsonPath = Path.Combine(pkgDir, "package.json");
            string rulesPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRules.cs");
            string playerCorePath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoPlayerCore.cs");
            string remoteClientPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRemoteClient.cs");
            string shaderPath = Path.Combine(pkgDir, "Runtime", "Shaders", "VRVideoScreenVisualizer.shader");
            string setupWinPath = Path.Combine(pkgDir, "Editor", "VRVideoSetupWindow.cs");
            string worldBuilderPath = Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");

            // 1. Package bumped to 2.4.0
            string pkgJson = File.ReadAllText(pkgJsonPath);
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);

            // 2. Rules constants & pure helpers
            string rules = File.ReadAllText(rulesPath);
            Assert.Contains("public const float DEFAULT_SYNC_INTERVAL_SECONDS = 2.0f;", rules);
            Assert.Contains("public const float DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS = 1.0f;", rules);
            Assert.Contains("public const float FAST_CONVERGE_DRIFT_THRESHOLD_SECONDS = 0.6f;", rules);
            Assert.Contains("public const float AVPRO_SEEK_COMPENSATION_SECONDS = 0.25f;", rules);
            Assert.Contains("public const float MIN_DRIFT_SEEK_COOLDOWN_SECONDS = 4.0f;", rules);
            Assert.Contains("public static float ComputeCompensatedSeekTarget(", rules);
            Assert.Contains("public static bool ShouldCorrectDriftWithCooldown(", rules);
            Assert.Contains("public static string TrimSyncedTitle(", rules);

            // 3. VRVideoPlayerCore compact dynamic [UdonSynced] arrays, no Array.Resize, no OnPlayerJoined RequestSerialization spam
            string playerCore = File.ReadAllText(playerCorePath);
            Assert.DoesNotContain("Array.Resize", playerCore);
            Assert.DoesNotContain("new VRCUrl[VRVideoRules.MAX_QUEUE_SIZE]", playerCore);
            Assert.DoesNotContain("new int[VRVideoRules.MAX_QUEUE_SIZE]", playerCore);
            Assert.DoesNotContain("new string[VRVideoRules.MAX_QUEUE_SIZE]", playerCore);
            Assert.DoesNotContain("new VRCUrl[VRVideoRules.MAX_PENDING_QUEUE]", playerCore);
            Assert.DoesNotContain("new int[VRVideoRules.MAX_PENDING_QUEUE]", playerCore);
            Assert.DoesNotContain("new string[VRVideoRules.MAX_PENDING_QUEUE]", playerCore);

            string[] compactSyncedDecls = new string[]
            {
                "[UdonSynced] private VRCUrl[] _queueUrls = new VRCUrl[0];",
                "[UdonSynced] private int[] _queueSlots = new int[0];",
                "[UdonSynced] private int[] _queueServerListSlots = new int[0];",
                "[UdonSynced] private int[] _queueRoomIds = new int[0];",
                "[UdonSynced] private int[] _queueRoomSlots = new int[0];",
                "[UdonSynced] private int[] _queueDynamicSlots = new int[0];",
                "[UdonSynced] private int[] _queueMediaTypes = new int[0];",
                "[UdonSynced] private string[] _queueTitles = new string[0];",
                "[UdonSynced] private int[] _queueOwnerIds = new int[0];",
                "[UdonSynced] private int[] _skipVoterIds = new int[0];",
                "[UdonSynced] private VRCUrl[] _pendingUrls = new VRCUrl[0];",
                "[UdonSynced] private int[] _pendingSlots = new int[0];",
                "[UdonSynced] private int[] _pendingServerListSlots = new int[0];",
                "[UdonSynced] private string[] _pendingTitles = new string[0];",
                "[UdonSynced] private int[] _pendingMediaTypes = new int[0];",
                "[UdonSynced] private string[] _pendingSubmitters = new string[0];",
                "[UdonSynced] private int[] _pendingSubmitterIds = new int[0];"
            };
            foreach (string decl in compactSyncedDecls)
            {
                Assert.Contains(decl, playerCore);
            }

            Assert.Contains("private VRCUrl[] ResizeUrlArray(VRCUrl[] src, int newLen)", playerCore);
            Assert.Contains("private int[] ResizeIntArray(int[] src, int newLen)", playerCore);
            Assert.Contains("private string[] ResizeStringArray(string[] src, int newLen)", playerCore);
            Assert.Contains("private void CompactSyncedArrays()", playerCore);
            Assert.Contains("VRVideoRules.TrimSyncedTitle(", playerCore);

            // OnPlayerJoined MUST NOT call RequestSerialization()
            Match joinMatch = Regex.Match(playerCore, @"public override void OnPlayerJoined\(VRCPlayerApi player\)\s*\{([^}]*)\}");
            Assert.True(joinMatch.Success, "Could not locate OnPlayerJoined in VRVideoPlayerCore.cs");
            Assert.DoesNotContain("RequestSerialization", joinMatch.Groups[1].Value);
            Assert.DoesNotContain("RequestCompactSerialization", joinMatch.Groups[1].Value);

            // 4. Sync intervals, drift threshold, and room poll interval <= 6.0f
            Assert.Contains("public float defaultSyncInterval = VRVideoRules.DEFAULT_SYNC_INTERVAL_SECONDS;", playerCore);
            Assert.Contains("public float defaultSyncDriftThreshold = VRVideoRules.DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS;", playerCore);
            Match roomPollMatch = Regex.Match(playerCore, @"ROOM_POLL_INTERVAL_SECONDS\s*=\s*([0-9]+(?:\.[0-9]+)?)f;");
            Assert.True(roomPollMatch.Success, "Could not locate ROOM_POLL_INTERVAL_SECONDS");
            float roomPollSec = float.Parse(roomPollMatch.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture);
            Assert.True(roomPollSec > 0f && roomPollSec <= 6.0f, "ROOM_POLL_INTERVAL_SECONDS must be <= 6.0f, got " + roomPollSec);

            // 5. Owner Ready-Anchor, Post-Start Fast-Converge, AVPro Compensation, Anti-Thrash Cooldown & ResyncNow
            Assert.Contains("private bool _pendingOwnerStartAnchor = false;", playerCore);
            Assert.Contains("private int _pendingOwnerStartAnchorNonce = -1;", playerCore);
            Assert.Contains("elapsed > 0.35 && elapsed < 18.0", playerCore);
            Assert.Contains("private float _lastDriftSeekTime = -100f;", playerCore);
            Assert.Contains("private int _fastConvergeToken = -1;", playerCore);
            Assert.Contains("SendCustomEventDelayedSeconds(nameof(_RunPostStartFastConverge), 1.2f);", playerCore);
            Assert.Contains("public void _RunPostStartFastConverge()", playerCore);
            Assert.Contains("VRVideoRules.FAST_CONVERGE_DRIFT_THRESHOLD_SECONDS", playerCore);
            Assert.Contains("VRVideoRules.ShouldCorrectDriftWithCooldown(", playerCore);
            Assert.Contains("VRVideoRules.MIN_DRIFT_SEEK_COOLDOWN_SECONDS", playerCore);
            Assert.Contains("VRVideoRules.ComputeCompensatedSeekTarget(", playerCore);
            Assert.Contains("VRVideoRules.AVPRO_SEEK_COMPENSATION_SECONDS", playerCore);
            Assert.Contains("public void ResyncNow()", playerCore);
            Assert.Contains("_statusMessage = \"Resynced\";", playerCore);
            Assert.Contains("private float _lastQuickResyncTime = -100f;", playerCore);

            // 6. VRVideoRemoteClient fast defaults
            string remoteClient = File.ReadAllText(remoteClientPath);
            Assert.Contains("public float remoteSyncInterval = 2f;", remoteClient);
            Assert.Contains("public float remoteSyncDriftThreshold = 1.0f;", remoteClient);
            Assert.Contains("ReadFloat(defs, \"syncIntervalSeconds\", VRVideoRules.DEFAULT_SYNC_INTERVAL_SECONDS", remoteClient);
            Assert.Contains("ReadFloat(defs, \"syncDriftThresholdSeconds\", VRVideoRules.DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS", remoteClient);

            // 7. v2.0.1 AVPro D3D11 single-flip guard untouched in shader
            string shader = File.ReadAllText(shaderPath);
            Assert.Contains("if (_AVProTexST.y < -0.001)", shader);

            // 8. Setup Window & Showcase World updated cleanly to v2.4.0 with zero v2.3.0 labels
            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.DoesNotContain("v2.3.0", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string worldBuilder = File.ReadAllText(worldBuilderPath);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.DoesNotContain("v2.3.0", worldBuilder);
            Assert.False(worldBuilder.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(worldBuilder.IndexOf("blueprintId", StringComparison.OrdinalIgnoreCase) >= 0, "Showcase world must stay 100% generic");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        [Fact]
        public void V241PreBakedCommunityRelayAndClearNs8ContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string setupWinPath = Path.Combine(pkgDir, "Editor", "VRVideoSetupWindow.cs");
            string prefabsDir = Path.Combine(pkgDir, "Runtime", "Prefabs");

            string setupWin = File.ReadAllText(setupWinPath);
            Assert.Contains("public const string DefaultCommunityRelayUrl = \"https://vrvideo.bls-isp.net\";", setupWin);
            Assert.Contains("private string _ns8BaseUrl = DefaultCommunityRelayUrl;", setupWin);
            Assert.Contains("public static void ClearNs8Slots(VRVideoRemoteClient remote)", setupWin);
            Assert.Contains("Clear NS8 Endpoints (Standalone / Direct-First Only)", setupWin);
            Assert.Contains("BakeNs8Slots(remote, DefaultCommunityRelayUrl, VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS, \"\");", setupWin);
            Assert.Contains("remote.enableRemoteService = false;", setupWin);
            Assert.Contains("remote.fallbackHelperHost = \"\";", setupWin);
            Assert.Contains("remote.configUrl = VRCUrl.Empty;", setupWin);
            Assert.Contains("remote.catalogUrl = VRCUrl.Empty;", setupWin);
            Assert.Contains("remote.serverListIndexUrl = VRCUrl.Empty;", setupWin);
            Assert.Contains("remote.serverListSearchIndexUrl = VRCUrl.Empty;", setupWin);
            Assert.Contains("remote.idleBrandingUrl = VRCUrl.Empty;", setupWin);
            Assert.Contains("remote.roomBrandingUrls = new VRCUrl[0];", setupWin);
            Assert.Contains("remote.dynamicSubtitleSlotUrls = new VRCUrl[0];", setupWin);
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");

            string[] allInOnePrefabs = new string[]
            {
                "VRVideo_ModernGlass.prefab",
                "VRVideo_CinemaConsole.prefab",
                "VRVideo_ClubDJDeck.prefab",
                "VRVideo_WallMountTV.prefab"
            };
            string[] bakedMarkers = new string[]
            {
                "enableRemoteService: 1",
                "https://vrvideo.bls-isp.net/api/v1/config.json",
                "https://vrvideo.bls-isp.net/api/v1/catalog.json",
                "https://vrvideo.bls-isp.net/api/v1/rooms/0/state.json",
                "https://vrvideo.bls-isp.net/api/v1/rooms/511/branding/idle.jpg",
                "https://vrvideo.bls-isp.net/api/v1/dyn/pc/0"
            };
            foreach (string prefabName in allInOnePrefabs)
            {
                string yaml = File.ReadAllText(Path.Combine(prefabsDir, prefabName));
                foreach (string marker in bakedMarkers)
                {
                    Assert.Contains(marker, yaml);
                }
                Assert.False(yaml.IndexOf("wrld_", StringComparison.OrdinalIgnoreCase) >= 0, "Prefab must not contain wrld_: " + prefabName);
                Assert.False(yaml.IndexOf("avtr_", StringComparison.OrdinalIgnoreCase) >= 0, "Prefab must not contain avtr_: " + prefabName);
                Assert.False(yaml.IndexOf("clawsucht", StringComparison.OrdinalIgnoreCase) >= 0, "Prefab must not contain private handle: " + prefabName);
            }
        }

        // ---- v2.4.2 Zero-Starvation String Scheduler, Loading UI & Public-World AccessDenied Tests ----

        [Fact]
        public void SelectNextStringQueueIndexHandlesInvalidAndEmptyBoundsSafely()
        {
            const int ROOM = 6;
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(null, new int[] { 1 }, 1, 0, ROOM));
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(new int[] { 1 }, null, 1, 0, ROOM));
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(new int[0], new int[0], 0, 0, ROOM));
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(new int[] { ROOM }, new int[] { 1 }, 0, 0, ROOM));
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(new int[] { ROOM }, new int[] { 1 }, -3, 0, ROOM));
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(new int[0], new int[] { 1 }, 2, ROOM, ROOM));
            Assert.Equal(-1, VRVideoRules.SelectNextStringQueueIndex(new int[] { 1 }, new int[0], 2, ROOM, ROOM));

            // Count larger than backing array lengths clamps safely without throwing
            int idx = VRVideoRules.SelectNextStringQueueIndex(new int[] { ROOM, 2 }, new int[] { 1, 3 }, 10, ROOM, ROOM);
            Assert.Equal(1, idx);
        }

        [Fact]
        public void SelectNextStringQueueIndexPrioritizesBootstrapZeroOverInteractiveWithFifoTieBreak()
        {
            const int CONFIG = 1;
            const int CATALOG = 2;
            const int SL_INDEX = 3;
            const int SL_PAGE = 4;
            const int ROOM = 6;

            // Bootstrap (prio 0) beats interactive room polling (prio 1) even when room is at index 0
            int[] kinds = new int[] { ROOM, CATALOG, SL_INDEX, SL_PAGE };
            int[] prios = new int[] { 1, 0, 0, 0 };
            Assert.Equal(1, VRVideoRules.SelectNextStringQueueIndex(kinds, prios, 4, CONFIG, ROOM));

            // Remaining bootstrap entries drain strictly FIFO ahead of interactive room polling
            int[] kinds2 = new int[] { ROOM, SL_INDEX, SL_PAGE };
            int[] prios2 = new int[] { 1, 0, 0 };
            Assert.Equal(1, VRVideoRules.SelectNextStringQueueIndex(kinds2, prios2, 3, CATALOG, ROOM));

            int[] kinds3 = new int[] { ROOM, SL_PAGE };
            int[] prios3 = new int[] { 1, 0 };
            Assert.Equal(1, VRVideoRules.SelectNextStringQueueIndex(kinds3, prios3, 2, SL_INDEX, ROOM));
        }

        [Fact]
        public void SelectNextStringQueueIndexPreventsRoomStateFromStarvingBackgroundAndPlaybackRequests()
        {
            const int CATALOG = 2;
            const int SL_INDEX = 3;
            const int SL_PAGE = 4;
            const int SUBTITLES = 5;
            const int ROOM = 6;
            const int SL_SEARCH = 7;

            // When last dispatched was NOT room state, interactive ROOM (1) beats background CATALOG (3)
            int[] kindsA = new int[] { ROOM, CATALOG, SL_INDEX };
            int[] priosA = new int[] { 1, 3, 3 };
            Assert.Equal(0, VRVideoRules.SelectNextStringQueueIndex(kindsA, priosA, 3, 0, ROOM));

            // Once ROOM has just dispatched, it MUST fair-yield to CATALOG (3) FIFO over SL_INDEX (3)
            Assert.Equal(1, VRVideoRules.SelectNextStringQueueIndex(kindsA, priosA, 3, ROOM, ROOM));

            // Fair yield still picks highest priority among waiting non-room-state items:
            // SL_PAGE (1) > SUBTITLES (2) > CATALOG (3) > SL_SEARCH (3)
            int[] kindsB = new int[] { ROOM, CATALOG, SUBTITLES, SL_PAGE, SL_SEARCH };
            int[] priosB = new int[] { 1, 3, 2, 1, 3 };
            Assert.Equal(3, VRVideoRules.SelectNextStringQueueIndex(kindsB, priosB, 5, ROOM, ROOM));

            // Without SL_PAGE, SUBTITLES (2) beats CATALOG (3) and SL_INDEX (3)
            int[] kindsC = new int[] { ROOM, SL_INDEX, SUBTITLES, CATALOG };
            int[] priosC = new int[] { 1, 3, 2, 3 };
            Assert.Equal(2, VRVideoRules.SelectNextStringQueueIndex(kindsC, priosC, 4, ROOM, ROOM));

            // Without SUBTITLES, SL_INDEX (3) beats CATALOG (3) by FIFO order
            int[] kindsD = new int[] { ROOM, SL_INDEX, CATALOG };
            int[] priosD = new int[] { 1, 3, 3 };
            Assert.Equal(1, VRVideoRules.SelectNextStringQueueIndex(kindsD, priosD, 3, ROOM, ROOM));

            // When ONLY ROOM_STATE is queued, it still dispatches immediately even back-to-back
            int[] kindsOnlyRoom = new int[] { ROOM };
            int[] priosOnlyRoom = new int[] { 1 };
            Assert.Equal(0, VRVideoRules.SelectNextStringQueueIndex(kindsOnlyRoom, priosOnlyRoom, 1, ROOM, ROOM));
        }

        [Fact]
        public void SelectNextStringQueueIndexDrainsAllBackgroundRequestsDespiteContinuousRoomPolling()
        {
            const int CATALOG = 2;
            const int SL_INDEX = 3;
            const int SUBTITLES = 5;
            const int ROOM = 6;
            const int SL_SEARCH = 7;

            // Simulate continuous room polling re-enqueuing ROOM(1) on every single 5.2s tick
            var queueKinds = new System.Collections.Generic.List<int> { ROOM, CATALOG, SL_INDEX, SUBTITLES, SL_SEARCH };
            var queuePrios = new System.Collections.Generic.List<int> { 1, 3, 3, 2, 3 };
            var dispatched = new System.Collections.Generic.List<int>();
            int lastKind = 0;

            for (int tick = 0; tick < 8; tick++)
            {
                int idx = VRVideoRules.SelectNextStringQueueIndex(
                    queueKinds.ToArray(),
                    queuePrios.ToArray(),
                    queueKinds.Count,
                    lastKind,
                    ROOM);
                Assert.InRange(idx, 0, queueKinds.Count - 1);

                int chosenKind = queueKinds[idx];
                dispatched.Add(chosenKind);
                lastKind = chosenKind;
                queueKinds.RemoveAt(idx);
                queuePrios.RemoveAt(idx);

                // Room polling fires every tick and re-inserts ROOM at head with interactive prio 1
                if (chosenKind == ROOM)
                {
                    queueKinds.Insert(0, ROOM);
                    queuePrios.Insert(0, 1);
                }
            }

            // Expected alternating order: ROOM, SUBTITLES(2), ROOM, CATALOG(3), ROOM, SL_INDEX(3), ROOM, SL_SEARCH(3)
            Assert.Equal(new int[] { ROOM, SUBTITLES, ROOM, CATALOG, ROOM, SL_INDEX, ROOM, SL_SEARCH }, dispatched.ToArray());
        }

        [Fact]
        public void V242ZeroStarvationSchedulerLoadingUiAndPublicWorldContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string pkgJson = File.ReadAllText(Path.Combine(pkgDir, "package.json"));
            string changelog = File.ReadAllText(Path.Combine(pkgDir, "CHANGELOG.md"));
            string rules = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRules.cs"));
            string remoteClient = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRemoteClient.cs"));
            string uiCtrl = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "UI", "VRVideoUIController.cs"));
            string playerCore = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Core", "VRVideoPlayerCore.cs"));
            string setupWin = File.ReadAllText(Path.Combine(pkgDir, "Editor", "VRVideoSetupWindow.cs"));
            string worldBuilder = File.ReadAllText(Path.Combine(repoRoot, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs"));
            string rootReadme = File.ReadAllText(Path.Combine(repoRoot, "README.md"));
            string pkgReadme = File.ReadAllText(Path.Combine(pkgDir, "README.md"));
            string testWorldReadme = File.ReadAllText(Path.Combine(repoRoot, "test-world", "README.md"));
            string vpmScript = File.ReadAllText(Path.Combine(repoRoot, "scripts", "build_vpm_repo.py"));

            // 1. Version bump to 2.4.2 + CHANGELOG entry
            Assert.Contains("\"version\": \"3.0.8\"", pkgJson);
            Assert.Contains("## [2.4.2]", changelog);
            Assert.Contains("SelectNextStringQueueIndex", changelog);
            Assert.Contains("STR_PRIO_BOOTSTRAP", changelog);

            // 2. VRVideoRules + VRVideoRemoteClient zero-starvation bootstrap & fair-yield scheduler
            Assert.Contains("public static int SelectNextStringQueueIndex(", rules);
            Assert.Contains("private const int STR_PRIO_BOOTSTRAP = 0;", remoteClient);
            Assert.Contains("[HideInInspector] public bool serverListIndexLoaded = false;", remoteClient);
            Assert.Contains("private int _lastDispatchedStrKind = STR_KIND_NONE;", remoteClient);
            Assert.Contains("remoteConfigLoaded ? STR_PRIO_BACKGROUND : STR_PRIO_BOOTSTRAP", remoteClient);
            Assert.Contains("remoteCatalogLoaded ? STR_PRIO_BACKGROUND : STR_PRIO_BOOTSTRAP", remoteClient);
            Assert.Contains("serverListIndexLoaded ? STR_PRIO_BACKGROUND : STR_PRIO_BOOTSTRAP", remoteClient);
            Assert.Contains("FetchServerListPageWithPriority(pageIndex, STR_PRIO_INTERACTIVE);", remoteClient);
            Assert.Contains("FetchServerListPageWithPriority(initialPage, STR_PRIO_BACKGROUND);", remoteClient);
            Assert.Contains("VRVideoRules.SelectNextStringQueueIndex(", remoteClient);
            Assert.Contains("_lastDispatchedStrKind = kind;", remoteClient);
            Assert.Contains("serverListIndexLoaded = true;", remoteClient);

            // 3. VRVideoUIController honest loading state & proactive tab fetch
            Assert.Contains("!remoteClient.serverListIndexLoaded", uiCtrl);
            Assert.Contains("Loading Server Lists from ", uiCtrl);
            Assert.Contains("No Server Lists on ", uiCtrl);
            Assert.Matches(@"public void OnTabServerListsPressed\(\)[\s\S]*?!remoteClient\.serverListIndexLoaded[\s\S]*?remoteClient\.FetchServerListIndex\(\);", uiCtrl);

            // 4. VRVideoPlayerCore clearer Public-World AccessDenied message
            Assert.Contains(
                "Access denied: Enable 'Allow Untrusted URLs' in VRChat Settings (Public worlds: add relay domain to 'Video Player Allowed Domains' on vrchat.com).",
                playerCore);

            // 5. 1-Domain Public World docs & banners across SetupWindow, Showcase World, READMEs & VPM index
            Assert.Contains("VR-Video v3.0.8", setupWin);
            Assert.Contains("Video Player Allowed Domains", setupWin);
            Assert.Contains("vrvideo.bls-isp.net", setupWin);
            Assert.Contains("VR-VIDEO v3.0.8", worldBuilder);
            Assert.Contains("com.vrvideo.player v3.0.8", worldBuilder);
            Assert.Contains("Video Player Allowed Domains", worldBuilder);
            Assert.Contains("Publishing a Public VRChat World? (1-Domain Setup)", rootReadme);
            Assert.Contains("Publishing a Public VRChat World? (1-Domain Setup)", pkgReadme);
            Assert.Contains("Publishing a Public VRChat World? (1-Domain Setup)", testWorldReadme);
            Assert.Contains("Publishing a Public VRChat World? (1-Domain Setup)", vpmScript);
            Assert.Contains("Video Player Allowed Domains", rootReadme);
            Assert.Contains("Video Player Allowed Domains", vpmScript);

            // 6. Strict pure-ASCII guard on modified C# scripts
            Assert.False(Regex.IsMatch(rules, @"[^\x00-\x7F]"), "VRVideoRules.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(remoteClient, @"[^\x00-\x7F]"), "VRVideoRemoteClient.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(uiCtrl, @"[^\x00-\x7F]"), "VRVideoUIController.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(playerCore, @"[^\x00-\x7F]"), "VRVideoPlayerCore.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(setupWin, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(worldBuilder, @"[^\x00-\x7F]"), "VRVideoTestWorldBuilder.cs must remain pure ASCII");
        }

        [Fact]
        public void VisualizerModeClampCycleAndLabelsWork()
        {
            Assert.Equal(VRVideoRules.VIS_MODE_SPECTRUM, VRVideoRules.ClampVisualizerMode(-5));
            Assert.Equal(VRVideoRules.VIS_MODE_PLASMA, VRVideoRules.ClampVisualizerMode(99));
            Assert.Equal(VRVideoRules.VIS_MODE_RADIAL, VRVideoRules.CycleVisualizerMode(VRVideoRules.VIS_MODE_SPECTRUM));
            Assert.Equal(VRVideoRules.VIS_MODE_WAVE, VRVideoRules.CycleVisualizerMode(VRVideoRules.VIS_MODE_RADIAL));
            Assert.Equal(VRVideoRules.VIS_MODE_SYNTHWAVE, VRVideoRules.CycleVisualizerMode(VRVideoRules.VIS_MODE_WAVE));
            Assert.Equal(VRVideoRules.VIS_MODE_PLASMA, VRVideoRules.CycleVisualizerMode(VRVideoRules.VIS_MODE_SYNTHWAVE));
            Assert.Equal(VRVideoRules.VIS_MODE_SPECTRUM, VRVideoRules.CycleVisualizerMode(VRVideoRules.VIS_MODE_PLASMA));
            Assert.Equal(VRVideoRules.VIS_MODE_RADIAL, VRVideoRules.CycleVisualizerMode(-1));

            Assert.Equal("Spectrum", VRVideoRules.GetVisualizerModeLabel(0));
            Assert.Equal("Radial", VRVideoRules.GetVisualizerModeLabel(1));
            Assert.Equal("Wave", VRVideoRules.GetVisualizerModeLabel(2));
            Assert.Equal("Synthwave", VRVideoRules.GetVisualizerModeLabel(3));
            Assert.Equal("Plasma", VRVideoRules.GetVisualizerModeLabel(4));
            Assert.Equal("Spectrum", VRVideoRules.GetVisualizerModeLabel(-10));
            Assert.Equal("Plasma", VRVideoRules.GetVisualizerModeLabel(100));
        }

        [Fact]
        public void VisualizerModeAndTowerSpectrumSyncContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string rules = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRules.cs"));
            string playerCore = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Core", "VRVideoPlayerCore.cs"));
            string screenMgr = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Core", "VRVideoScreenManager.cs"));
            string uiCtrl = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "UI", "VRVideoUIController.cs"));
            string visDriver = File.ReadAllText(Path.Combine(pkgDir, "Runtime", "Visualizer", "VRVideoVisualizerDriver.cs"));

            Assert.Contains("[UdonSynced] private int _syncedVisualizerMode = -1;", playerCore);
            Assert.Contains("public int GetVisualizerMode()", playerCore);
            Assert.Contains("public void SetVisualizerMode(int mode)", playerCore);
            Assert.Contains("public void CycleVisualizerMode()", playerCore);
            Assert.Contains("private void ApplyVisualizerModeLocally()", playerCore);
            Assert.Matches(@"public override void OnDeserialization\(\)[\s\S]*?ApplyVisualizerModeLocally\(\);", playerCore);
            Assert.Matches(@"public void SetVisualizerMode\(int mode\)[\s\S]*?CanLocalPlayerControl\(\)[\s\S]*?TakeOwnership\(\)[\s\S]*?RequestCompactSerialization\(\)", playerCore);

            Assert.Contains("public bool IsPlaying()", screenMgr);
            Assert.Contains("public bool HasVisualizerOnlyRenderers()", screenMgr);
            Assert.Contains("screenManager.HasVisualizerOnlyRenderers()", visDriver);

            Assert.Matches(@"public void OnCycleVisualizerModePressed\(\)[\s\S]*?core\.CycleVisualizerMode\(\);", uiCtrl);
            Assert.Matches(@"private void RefreshDisplayUI\(\)[\s\S]*?SyncVisualizerModeFromSource\(\);", uiCtrl);
            Assert.Contains("VRVideoRules.GetVisualizerModeLabel(", uiCtrl);

            Assert.False(Regex.IsMatch(rules, @"[^\x00-\x7F]"), "VRVideoRules.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(playerCore, @"[^\x00-\x7F]"), "VRVideoPlayerCore.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(screenMgr, @"[^\x00-\x7F]"), "VRVideoScreenManager.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(uiCtrl, @"[^\x00-\x7F]"), "VRVideoUIController.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(visDriver, @"[^\x00-\x7F]"), "VRVideoVisualizerDriver.cs must remain pure ASCII");
        }

        [Fact]
        public void StereoAndAspectModeClampAndCycleWork()
        {
            Assert.Equal(3, VRVideoRules.STEREO_MODE_COUNT);
            Assert.Equal(VRVideoRules.STEREO_2D, VRVideoRules.ClampStereoMode(-5));
            Assert.Equal(VRVideoRules.STEREO_SBS, VRVideoRules.ClampStereoMode(VRVideoRules.STEREO_SBS));
            Assert.Equal(VRVideoRules.STEREO_OU, VRVideoRules.ClampStereoMode(99));

            Assert.Equal(VRVideoRules.STEREO_SBS, VRVideoRules.CycleStereoMode(VRVideoRules.STEREO_2D));
            Assert.Equal(VRVideoRules.STEREO_OU, VRVideoRules.CycleStereoMode(VRVideoRules.STEREO_SBS));
            Assert.Equal(VRVideoRules.STEREO_2D, VRVideoRules.CycleStereoMode(VRVideoRules.STEREO_OU));
            Assert.Equal(VRVideoRules.STEREO_SBS, VRVideoRules.CycleStereoMode(-1));

            Assert.Equal(VRVideoRules.ASPECT_AUTO, VRVideoRules.ClampAspectMode(-3));
            Assert.Equal(VRVideoRules.ASPECT_21_9, VRVideoRules.ClampAspectMode(VRVideoRules.ASPECT_21_9));
            Assert.Equal(VRVideoRules.ASPECT_FILL, VRVideoRules.ClampAspectMode(99));

            Assert.Equal(VRVideoRules.ASPECT_16_9, VRVideoRules.CycleAspectMode(VRVideoRules.ASPECT_AUTO));
            Assert.Equal(VRVideoRules.ASPECT_21_9, VRVideoRules.CycleAspectMode(VRVideoRules.ASPECT_16_9));
            Assert.Equal(VRVideoRules.ASPECT_4_3, VRVideoRules.CycleAspectMode(VRVideoRules.ASPECT_21_9));
            Assert.Equal(VRVideoRules.ASPECT_9_16, VRVideoRules.CycleAspectMode(VRVideoRules.ASPECT_4_3));
            Assert.Equal(VRVideoRules.ASPECT_FILL, VRVideoRules.CycleAspectMode(VRVideoRules.ASPECT_9_16));
            Assert.Equal(VRVideoRules.ASPECT_AUTO, VRVideoRules.CycleAspectMode(VRVideoRules.ASPECT_FILL));
            Assert.Equal(VRVideoRules.ASPECT_16_9, VRVideoRules.CycleAspectMode(-1));
        }

        [Fact]
        public void ResolveEffectiveJoinerBackendUsesResolvedBackendOnlyForMatchingNonce()
        {
            Assert.Equal(
                VRVideoRules.BACKEND_UNITY,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_AUTO, VRVideoRules.BACKEND_UNITY, 4, 4));
            Assert.Equal(
                VRVideoRules.BACKEND_AVPRO,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_AVPRO, 7, 7));

            // Stale or uninitialized resolvedNonce falls back to backendOverride
            Assert.Equal(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_AUTO, VRVideoRules.BACKEND_UNITY, 5, 4));
            Assert.Equal(
                VRVideoRules.BACKEND_UNITY,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_AVPRO, 1, -1));
            Assert.Equal(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_AUTO, VRVideoRules.BACKEND_UNITY, -1, -1));

            // Unresolved BACKEND_AUTO or invalid backend preserves backendOverride
            Assert.Equal(
                VRVideoRules.BACKEND_UNITY,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_UNITY, VRVideoRules.BACKEND_AUTO, 3, 3));
            Assert.Equal(
                VRVideoRules.BACKEND_AUTO,
                VRVideoRules.ResolveEffectiveJoinerBackend(VRVideoRules.BACKEND_AUTO, 99, 3, 3));
        }

        [Fact]
        public void FastLateJoinerDisplaySyncAndCrossPageContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string rulesPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRules.cs");
            string playerCorePath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoPlayerCore.cs");
            string screenMgrPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoScreenManager.cs");
            string remoteClientPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRemoteClient.cs");
            string uiCtrlPath = Path.Combine(pkgDir, "Runtime", "UI", "VRVideoUIController.cs");
            string testsPath = Path.Combine(repoRoot, "tests", "VRVideoCore.Tests", "VRVideoRulesTests.cs");

            string rules = File.ReadAllText(rulesPath);
            string playerCore = File.ReadAllText(playerCorePath);
            string screenMgr = File.ReadAllText(screenMgrPath);
            string remoteClient = File.ReadAllText(remoteClientPath);
            string uiCtrl = File.ReadAllText(uiCtrlPath);
            string testsSrc = File.ReadAllText(testsPath);

            // 1. VRVideoPlayerCore late-joiner resolved fallback/backend sync & debounced join snapshot
            Assert.Contains("[UdonSynced] private int _syncedResolvedFallbackNonce = -1;", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedResolvedFallbackSlot = -1;", playerCore);
            Assert.Contains("[UdonSynced] private bool _syncedResolvedFallbackIsServerList = false;", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedResolvedBackend = VRVideoRules.BACKEND_AUTO;", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedStereoMode = -1;", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedAspectMode = -1;", playerCore);
            Assert.Contains("private void ResetResolvedPlaybackState()", playerCore);
            Assert.Matches(@"private void AdvancePlaybackNonce\(\)[\s\S]*?ResetResolvedPlaybackState\(\);", playerCore);
            Assert.Contains("UpdateSyncedResolvedPlaybackStateAsOwner(", playerCore);
            Assert.Contains("VRVideoRules.ResolveEffectiveJoinerBackend(", playerCore);
            Assert.Contains("_pendingJoinSnapshot", playerCore);
            Assert.Contains("_lastJoinSnapshotTime", playerCore);
            Assert.Contains("SendCustomEventDelayedSeconds(nameof(_SendLateJoinSnapshot), 1.0f);", playerCore);
            Assert.Contains("public void _SendLateJoinSnapshot()", playerCore);

            // 2. _RunPostStartFastConverge passes real elapsed time since last seek instead of 0f cooldown
            Match convergeMatch = Regex.Match(playerCore, @"public void _RunPostStartFastConverge\(\)[\s\S]*?public void HandleBackendEnd");
            Assert.True(convergeMatch.Success, "Could not locate _RunPostStartFastConverge");
            Assert.Contains("Time.realtimeSinceStartup - _lastDriftSeekTime", convergeMatch.Value);
            Assert.Contains("VRVideoRules.MIN_DRIFT_SEEK_COOLDOWN_SECONDS", convergeMatch.Value);
            Assert.DoesNotContain("0f,", convergeMatch.Value);

            // 3. Stereo & Aspect synced API and ScreenManager defaults
            Assert.Contains("public int GetStereoMode()", playerCore);
            Assert.Contains("public void SetStereoMode(int mode)", playerCore);
            Assert.Contains("public void CycleStereoMode()", playerCore);
            Assert.Contains("public int GetAspectMode()", playerCore);
            Assert.Contains("public void SetAspectMode(int mode)", playerCore);
            Assert.Contains("public void CycleAspectMode()", playerCore);
            Assert.Contains("private void ApplyDisplayModesLocally()", playerCore);
            Assert.Contains("public int defaultStereoMode = STEREO_2D;", screenMgr);
            Assert.Contains("public int defaultAspectMode = ASPECT_AUTO;", screenMgr);

            // 4. Interactive search index fetch + cross-page boundary checks + core display routing
            Assert.Contains("public void FetchServerListSearchIndexInteractive()", remoteClient);
            Assert.Matches(@"FetchServerListSearchIndexInteractive\(\)[\s\S]*?STR_KIND_SL_SEARCH_INDEX,\s*STR_PRIO_INTERACTIVE,\s*0,\s*false,\s*0,\s*true", remoteClient);
            Assert.Matches(@"public void OnTabServerListsPressed\(\)[\s\S]*?FetchServerListSearchIndexInteractive\(\);", uiCtrl);
            Assert.Matches(@"private void EnsureActiveServerListPageLoaded\(\)[\s\S]*?ComputeServerListPage\(firstGlobalSlot\)[\s\S]*?ComputeServerListPage\(lastGlobalSlot\)", uiCtrl);
            Assert.Contains("VRVideoRules.ComputeServerListPage(slotCandidate) == remoteClient.loadedServerListPage", uiCtrl);
            Assert.Matches(@"public void OnCycleStereoModePressed\(\)[\s\S]*?core\.CycleStereoMode\(\);", uiCtrl);
            Assert.Matches(@"public void OnCycleAspectModePressed\(\)[\s\S]*?core\.CycleAspectMode\(\);", uiCtrl);
            Assert.Contains("private void SyncDisplayModesFromSource()", uiCtrl);

            // 5. Strict pure-ASCII guard on all modified C# files
            Assert.False(Regex.IsMatch(rules, @"[^\x00-\x7F]"), "VRVideoRules.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(playerCore, @"[^\x00-\x7F]"), "VRVideoPlayerCore.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(screenMgr, @"[^\x00-\x7F]"), "VRVideoScreenManager.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(remoteClient, @"[^\x00-\x7F]"), "VRVideoRemoteClient.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(uiCtrl, @"[^\x00-\x7F]"), "VRVideoUIController.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(testsSrc, @"[^\x00-\x7F]"), "VRVideoRulesTests.cs must remain pure ASCII");
        }

        [Fact]
        public void AmbilightPresetClampCycleAndLabelsWork()
        {
            Assert.Equal(3, VRVideoRules.AMBILIGHT_PRESET_COUNT);
            Assert.Equal(VRVideoRules.AMBILIGHT_OFF, VRVideoRules.ClampAmbilightPreset(-5));
            Assert.Equal(VRVideoRules.AMBILIGHT_SUBTLE, VRVideoRules.ClampAmbilightPreset(VRVideoRules.AMBILIGHT_SUBTLE));
            Assert.Equal(VRVideoRules.AMBILIGHT_VIVID, VRVideoRules.ClampAmbilightPreset(99));

            Assert.Equal(VRVideoRules.AMBILIGHT_SUBTLE, VRVideoRules.CycleAmbilightPreset(VRVideoRules.AMBILIGHT_OFF));
            Assert.Equal(VRVideoRules.AMBILIGHT_VIVID, VRVideoRules.CycleAmbilightPreset(VRVideoRules.AMBILIGHT_SUBTLE));
            Assert.Equal(VRVideoRules.AMBILIGHT_OFF, VRVideoRules.CycleAmbilightPreset(VRVideoRules.AMBILIGHT_VIVID));
            Assert.Equal(VRVideoRules.AMBILIGHT_SUBTLE, VRVideoRules.CycleAmbilightPreset(-1));

            Assert.Equal("Off", VRVideoRules.GetAmbilightPresetLabel(VRVideoRules.AMBILIGHT_OFF));
            Assert.Equal("Subtle", VRVideoRules.GetAmbilightPresetLabel(VRVideoRules.AMBILIGHT_SUBTLE));
            Assert.Equal("Vivid", VRVideoRules.GetAmbilightPresetLabel(VRVideoRules.AMBILIGHT_VIVID));
            Assert.Equal("Off", VRVideoRules.GetAmbilightPresetLabel(-10));
            Assert.Equal("Vivid", VRVideoRules.GetAmbilightPresetLabel(100));
        }

        [Theory]
        [InlineData("spectrum", VRVideoRules.VIS_MODE_SPECTRUM)]
        [InlineData("RADIAL", VRVideoRules.VIS_MODE_RADIAL)]
        [InlineData(" wave ", VRVideoRules.VIS_MODE_WAVE)]
        [InlineData("synthwave", VRVideoRules.VIS_MODE_SYNTHWAVE)]
        [InlineData("plasma", VRVideoRules.VIS_MODE_PLASMA)]
        [InlineData("inherit", -1)]
        [InlineData("", -1)]
        [InlineData(null, -1)]
        [InlineData("unknown", -1)]
        public void ParsesRemoteVisualizerModesSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseRemoteVisualizerMode(raw));
        }

        [Theory]
        [InlineData("auto", VRVideoRules.LIGHTSHOW_AUTO)]
        [InlineData("RAVE", VRVideoRules.LIGHTSHOW_RAVE)]
        [InlineData(" laser ", VRVideoRules.LIGHTSHOW_LASER)]
        [InlineData("chill", VRVideoRules.LIGHTSHOW_CHILL)]
        [InlineData("strobe", VRVideoRules.LIGHTSHOW_STROBE)]
        [InlineData("off", VRVideoRules.LIGHTSHOW_OFF)]
        [InlineData("inherit", -1)]
        [InlineData("", -1)]
        [InlineData(null, -1)]
        [InlineData("disco", -1)]
        public void ParsesRemoteLightshowPresetsSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseRemoteLightshowPreset(raw));
        }

        [Theory]
        [InlineData("2d", VRVideoRules.STEREO_2D)]
        [InlineData("SBS", VRVideoRules.STEREO_SBS)]
        [InlineData("ou", VRVideoRules.STEREO_OU)]
        [InlineData("over_under", VRVideoRules.STEREO_OU)]
        [InlineData(" over-under ", VRVideoRules.STEREO_OU)]
        [InlineData("inherit", -1)]
        [InlineData("", -1)]
        [InlineData(null, -1)]
        [InlineData("vr180", -1)]
        public void ParsesRemoteStereoModesSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseRemoteStereoMode(raw));
        }

        [Theory]
        [InlineData("auto", VRVideoRules.ASPECT_AUTO)]
        [InlineData("16:9", VRVideoRules.ASPECT_16_9)]
        [InlineData("16_9", VRVideoRules.ASPECT_16_9)]
        [InlineData("21:9", VRVideoRules.ASPECT_21_9)]
        [InlineData("21_9", VRVideoRules.ASPECT_21_9)]
        [InlineData("4:3", VRVideoRules.ASPECT_4_3)]
        [InlineData("4_3", VRVideoRules.ASPECT_4_3)]
        [InlineData("9:16", VRVideoRules.ASPECT_9_16)]
        [InlineData("9_16", VRVideoRules.ASPECT_9_16)]
        [InlineData("FILL", VRVideoRules.ASPECT_FILL)]
        [InlineData("inherit", -1)]
        [InlineData("", -1)]
        [InlineData(null, -1)]
        [InlineData("3:2", -1)]
        public void ParsesRemoteAspectModesSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseRemoteAspectMode(raw));
        }

        [Theory]
        [InlineData("off", VRVideoRules.AMBILIGHT_OFF)]
        [InlineData("SUBTLE", VRVideoRules.AMBILIGHT_SUBTLE)]
        [InlineData(" vivid ", VRVideoRules.AMBILIGHT_VIVID)]
        [InlineData("inherit", -1)]
        [InlineData("", -1)]
        [InlineData(null, -1)]
        [InlineData("ultra", -1)]
        public void ParsesRemoteAmbilightPresetsSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseRemoteAmbilightPreset(raw));
        }

        [Fact]
        public void ComputeDisplayPinTagMatchesRoomPinTagContract()
        {
            Assert.Equal("", VRVideoRules.ComputeDisplayPinTag(12, 4, ""));
            Assert.Equal("", VRVideoRules.ComputeDisplayPinTag(12, 4, "   "));

            string tagA = VRVideoRules.ComputeDisplayPinTag(12, 4, "4829");
            string tagB = VRVideoRules.ComputeRoomPinTag(12, 4, "4829");
            Assert.Equal(8, tagA.Length);
            Assert.Equal(tagB, tagA);

            Assert.NotEqual(tagA, VRVideoRules.ComputeDisplayPinTag(12, 5, "4829"));
            Assert.NotEqual(tagA, VRVideoRules.ComputeDisplayPinTag(13, 4, "4829"));
            Assert.NotEqual(tagA, VRVideoRules.ComputeDisplayPinTag(12, 4, "9999"));
        }

        [Fact]
        public void OwnershipTransferRetryAmbilightSyncAndRemoteDisplayRoutingContractsHold()
        {
            string repoRoot = FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string rulesPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRules.cs");
            string remoteClientPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoPlayerCore.cs");
            string screenMgrPath = Path.Combine(pkgDir, "Runtime", "Core", "VRVideoScreenManager.cs");
            string ambilightPath = Path.Combine(pkgDir, "Runtime", "Visualizer", "VRVideoAmbilightDriver.cs");
            string lightshowPath = Path.Combine(pkgDir, "Runtime", "Visualizer", "VRVideoClubLightshowDriver.cs");
            string uiCtrlPath = Path.Combine(pkgDir, "Runtime", "UI", "VRVideoUIController.cs");
            string testsPath = Path.Combine(repoRoot, "tests", "VRVideoCore.Tests", "VRVideoRulesTests.cs");

            string rules = File.ReadAllText(rulesPath);
            string remoteClient = File.ReadAllText(remoteClientPath);
            string playerCore = File.ReadAllText(playerCorePath);
            string screenMgr = File.ReadAllText(screenMgrPath);
            string ambilight = File.ReadAllText(ambilightPath);
            string lightshow = File.ReadAllText(lightshowPath);
            string uiCtrl = File.ReadAllText(uiCtrlPath);
            string testsSrc = File.ReadAllText(testsPath);

            // 1. Non-owner Manual sync ownership-transfer retry on VRVideoPlayerCore
            Assert.Contains("_wasOwnerBeforeMutate", playerCore);
            Assert.Contains("_pendingOwnershipSerialization", playerCore);
            Assert.Contains("SendCustomEventDelayedSeconds(nameof(_VerifyPendingOwnershipSerialization), 0.35f);", playerCore);
            Assert.Contains("public void _VerifyPendingOwnershipSerialization()", playerCore);
            Assert.Matches(@"public override void OnOwnershipTransferred\(VRCPlayerApi player\)[\s\S]*?_pendingOwnershipSerialization[\s\S]*?RequestCompactSerialization\(\);", playerCore);

            // 2. Non-owner Manual sync ownership-transfer retry + Web-Remote lightshow callback on VRVideoClubLightshowDriver
            Assert.Contains("_pendingOwnershipSerialization", lightshow);
            Assert.Contains("SendCustomEventDelayedSeconds(nameof(_RetryPendingOwnershipSerialization), 0.35f);", lightshow);
            Assert.Contains("public void _RetryPendingOwnershipSerialization()", lightshow);
            Assert.Matches(@"public override void OnOwnershipTransferred\(VRCPlayerApi player\)[\s\S]*?_pendingOwnershipSerialization[\s\S]*?RequestSerialization\(\);", lightshow);
            Assert.Contains("public void OnVRVideoWebRemoteLightshowChanged()", lightshow);
            Assert.Contains("core.GetPendingWebRemoteLightshowPreset()", lightshow);

            // 3. Synced Ambilight preset on Core, ScreenManager, AmbilightDriver, and UIController
            Assert.Contains("[UdonSynced] private int _syncedAmbilightPreset = -1;", playerCore);
            Assert.Contains("public int GetAmbilightPreset()", playerCore);
            Assert.Contains("public void SetAmbilightPreset(int preset)", playerCore);
            Assert.Contains("public void CycleAmbilightPreset()", playerCore);
            Assert.Contains("private void ApplyAmbilightPresetToDrivers()", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoAmbilightPresetChanged\")", playerCore);
            Assert.Contains("public void SetAmbilightPreset(int preset)", screenMgr);
            Assert.Matches(@"public void SetAmbilightPreset\(int preset\)[\s\S]*?if \(_preset == clamped\)[\s\S]*?return;", ambilight);
            Assert.Matches(@"public void OnCycleAmbilightPressed\(\)[\s\S]*?core\.CycleAmbilightPreset\(\);", uiCtrl);

            // 4. Web-Remote Room Display polling & PIN validation
            Assert.Contains("public int roomStateDisplaySeq = 0;", remoteClient);
            Assert.Contains("public string roomStateDisplayPinTag = \"\";", remoteClient);
            Assert.Contains("public int roomStateVisualizerMode = -1;", remoteClient);
            Assert.Contains("public int roomStateLightshowPreset = -1;", remoteClient);
            Assert.Contains("public int roomStateStereoMode = -1;", remoteClient);
            Assert.Contains("public int roomStateAspectMode = -1;", remoteClient);
            Assert.Contains("public int roomStateAmbilightPreset = -1;", remoteClient);
            Assert.Contains("VRVideoRules.ParseRemoteVisualizerMode(", remoteClient);
            Assert.Contains("VRVideoRules.ParseRemoteLightshowPreset(", remoteClient);
            Assert.Contains("VRVideoRules.ParseRemoteStereoMode(", remoteClient);
            Assert.Contains("VRVideoRules.ParseRemoteAspectMode(", remoteClient);
            Assert.Contains("VRVideoRules.ParseRemoteAmbilightPreset(", remoteClient);
            Assert.Contains("public void ClearRoomState()", remoteClient);

            Assert.Contains("[UdonSynced] private int _syncedRoomProcessedDisplaySeq = -1;", playerCore);
            Assert.Contains("VRVideoRules.ComputeDisplayPinTag(_syncedRemoteRoom, remoteDisplaySeq, _syncedWorldPin)", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoWebRemoteLightshowChanged\")", playerCore);
            Assert.Contains("public int GetPendingWebRemoteLightshowPreset()", playerCore);

            // 5. Strict pure-ASCII guard on all 8 owned C# files
            Assert.False(Regex.IsMatch(rules, @"[^\x00-\x7F]"), "VRVideoRules.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(remoteClient, @"[^\x00-\x7F]"), "VRVideoRemoteClient.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(playerCore, @"[^\x00-\x7F]"), "VRVideoPlayerCore.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(screenMgr, @"[^\x00-\x7F]"), "VRVideoScreenManager.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(ambilight, @"[^\x00-\x7F]"), "VRVideoAmbilightDriver.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(lightshow, @"[^\x00-\x7F]"), "VRVideoClubLightshowDriver.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(uiCtrl, @"[^\x00-\x7F]"), "VRVideoUIController.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(testsSrc, @"[^\x00-\x7F]"), "VRVideoRulesTests.cs must remain pure ASCII");
        }

        // ---- v2.9.0 Remote Moderation, Group Control & Lobby Kill-Switch Tests ----

        [Theory]
        [InlineData("GeneraBlack", "fwc_9f3a21", "a12c6ec3db1cda62")]
        [InlineData("  generablack  ", "fwc_9f3a21", "a12c6ec3db1cda62")]
        [InlineData("DJ_Mochi_VR", "vrv_salt01", "2392602b72bcc250")]
        [InlineData("K\u00e4seKuchen_99", "fwc_9f3a21", "9339a1458c4ca274")]
        [InlineData("\u00dcmlaut \u00d6\u00c4\u00dc\u00df", "s\u00e4lt_\u00fc8", "9c8ad22846669b97")]
        [InlineData("\u65e5\u672c\u8a9e\u30e6\u30fc\u30b6\u30fc", "fwc_9f3a21", "74b4dc2b4d7dbc20")]
        [InlineData("\ud83e\udd8aFox_Mod\u2605", "room0_48a1", "751b2ed31037a6a4")]
        [InlineData("Host-One", "", "a585c8a661fb6945")]
        [InlineData("Caf\u00e9_Lune", "club-eu", "b0b477e996f9eb9a")]
        [InlineData("a", "b", "6699ac04fc68cfef")]
        [InlineData("Mod User Two", "vrv_salt01", "dc202890e64863c1")]
        [InlineData("", "fwc_9f3a21", "")]
        [InlineData("   ", "fwc_9f3a21", "")]
        [InlineData(null, "fwc_9f3a21", "")]
        public void ComputeModerationIdentityHashMatchesPythonUtf8ParityVectors(
            string displayName,
            string hashSalt,
            string expectedHash)
        {
            Assert.Equal(expectedHash, VRVideoRules.ComputeModerationIdentityHash(displayName, hashSalt));
        }

        [Fact]
        public void ModerationConstantsAndPinTagMatchSpec()
        {
            Assert.Equal(-1, VRVideoRules.MOD_TOGGLE_INHERIT);
            Assert.Equal(0, VRVideoRules.MOD_TOGGLE_OFF);
            Assert.Equal(1, VRVideoRules.MOD_TOGGLE_ON);

            Assert.Equal(-1, VRVideoRules.GROUP_CONTROL_INHERIT);
            Assert.Equal(0, VRVideoRules.GROUP_CONTROL_OPEN);
            Assert.Equal(1, VRVideoRules.GROUP_CONTROL_STAFF_ONLY);
            Assert.Equal(2, VRVideoRules.GROUP_CONTROL_LEAD_ONLY);

            Assert.Equal("", VRVideoRules.ComputeModerationPinTag(0, 1, ""));
            Assert.Equal("", VRVideoRules.ComputeModerationPinTag(0, 1, "  "));
            string modTag = VRVideoRules.ComputeModerationPinTag(7, 3, "4829");
            Assert.Equal(VRVideoRules.ComputeRoomPinTag(7, 3, "4829"), modTag);
            Assert.NotEqual(modTag, VRVideoRules.ComputeModerationPinTag(7, 4, "4829"));
        }

        [Theory]
        [InlineData("on", VRVideoRules.MOD_TOGGLE_ON)]
        [InlineData(" ON ", VRVideoRules.MOD_TOGGLE_ON)]
        [InlineData("true", VRVideoRules.MOD_TOGGLE_ON)]
        [InlineData("1", VRVideoRules.MOD_TOGGLE_ON)]
        [InlineData("off", VRVideoRules.MOD_TOGGLE_OFF)]
        [InlineData("OFF", VRVideoRules.MOD_TOGGLE_OFF)]
        [InlineData("false", VRVideoRules.MOD_TOGGLE_OFF)]
        [InlineData("0", VRVideoRules.MOD_TOGGLE_OFF)]
        [InlineData("inherit", VRVideoRules.MOD_TOGGLE_INHERIT)]
        [InlineData("", VRVideoRules.MOD_TOGGLE_INHERIT)]
        [InlineData(null, VRVideoRules.MOD_TOGGLE_INHERIT)]
        [InlineData("unknown", VRVideoRules.MOD_TOGGLE_INHERIT)]
        public void ParsesModerationTogglesSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseModerationToggle(raw));
        }

        [Theory]
        [InlineData("open", VRVideoRules.GROUP_CONTROL_OPEN)]
        [InlineData("everyone", VRVideoRules.GROUP_CONTROL_OPEN)]
        [InlineData("staff_only", VRVideoRules.GROUP_CONTROL_STAFF_ONLY)]
        [InlineData("STAFF-ONLY", VRVideoRules.GROUP_CONTROL_STAFF_ONLY)]
        [InlineData("lead_only", VRVideoRules.GROUP_CONTROL_LEAD_ONLY)]
        [InlineData("LEAD-ONLY", VRVideoRules.GROUP_CONTROL_LEAD_ONLY)]
        [InlineData("inherit", VRVideoRules.GROUP_CONTROL_INHERIT)]
        [InlineData("", VRVideoRules.GROUP_CONTROL_INHERIT)]
        [InlineData(null, VRVideoRules.GROUP_CONTROL_INHERIT)]
        [InlineData("unknown", VRVideoRules.GROUP_CONTROL_INHERIT)]
        public void ParsesGroupControlModesSafely(string raw, int expected)
        {
            Assert.Equal(expected, VRVideoRules.ParseGroupControlMode(raw));
        }

        [Fact]
        public void ResolveEffectivePolicyBoolAppliesThreeTierInheritance()
        {
            // Offline fallback when remote config not loaded
            Assert.False(VRVideoRules.ResolveEffectivePolicyBool(VRVideoRules.MOD_TOGGLE_INHERIT, false, true, false));
            Assert.True(VRVideoRules.ResolveEffectivePolicyBool(VRVideoRules.MOD_TOGGLE_INHERIT, false, false, true));

            // Remote config overrides local fallback when room is inherit
            Assert.True(VRVideoRules.ResolveEffectivePolicyBool(VRVideoRules.MOD_TOGGLE_INHERIT, true, true, false));
            Assert.False(VRVideoRules.ResolveEffectivePolicyBool(VRVideoRules.MOD_TOGGLE_INHERIT, true, false, true));

            // Room override wins over remote config and local fallback
            Assert.True(VRVideoRules.ResolveEffectivePolicyBool(VRVideoRules.MOD_TOGGLE_ON, true, false, false));
            Assert.False(VRVideoRules.ResolveEffectivePolicyBool(VRVideoRules.MOD_TOGGLE_OFF, true, true, true));
        }

        [Fact]
        public void MatchesIdentityTokensInHashAndPlainModesIncludingPackedTransport()
        {
            string hashA = VRVideoRules.ComputeModerationIdentityHash("GeneraBlack", "fwc_9f3a21");
            string hashB = VRVideoRules.ComputeModerationIdentityHash("K\u00e4seKuchen_99", "fwc_9f3a21");
            string[] hashedList = new string[] { "", hashA, hashB };

            Assert.True(VRVideoRules.MatchesIdentityTokenList("generablack", hashedList, true, "fwc_9f3a21"));
            Assert.True(VRVideoRules.MatchesIdentityTokenList("  k\u00e4sekuchen_99 ", hashedList, true, "fwc_9f3a21"));
            Assert.False(VRVideoRules.MatchesIdentityTokenList("GuestUser", hashedList, true, "fwc_9f3a21"));
            Assert.False(VRVideoRules.MatchesIdentityTokenList("GeneraBlack", hashedList, true, "wrong_salt"));
            Assert.False(VRVideoRules.MatchesIdentityTokenList("", hashedList, true, "fwc_9f3a21"));
            Assert.False(VRVideoRules.MatchesIdentityTokenList("GeneraBlack", null, true, "fwc_9f3a21"));

            string[] plainList = new string[] { "  DJ_Mochi_VR ", "Host-One" };
            Assert.True(VRVideoRules.MatchesIdentityTokenList("dj_mochi_vr", plainList, false, ""));
            Assert.True(VRVideoRules.MatchesIdentityTokenList("HOST-ONE", plainList, false, ""));
            Assert.False(VRVideoRules.MatchesIdentityTokenList("OtherUser", plainList, false, ""));

            string packedHashed = VRVideoRules.PackIdentityTokens(hashedList);
            Assert.True(VRVideoRules.MatchesPackedIdentityTokens("GeneraBlack", packedHashed, true, "fwc_9f3a21"));
            Assert.True(VRVideoRules.MatchesPackedIdentityTokens("K\u00e4seKuchen_99", packedHashed, true, "fwc_9f3a21"));
            Assert.False(VRVideoRules.MatchesPackedIdentityTokens("GuestUser", packedHashed, true, "fwc_9f3a21"));
            Assert.False(VRVideoRules.MatchesPackedIdentityTokens("GeneraBlack", "", true, "fwc_9f3a21"));
        }

        [Fact]
        public void V280RemoteModerationGroupControlAndKillSwitchContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string coreDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core");
            string rulesPath = Path.Combine(coreDir, "VRVideoRules.cs");
            string remoteClientPath = Path.Combine(coreDir, "VRVideoRemoteClient.cs");
            string playerCorePath = Path.Combine(coreDir, "VRVideoPlayerCore.cs");
            string testsPath = Path.Combine(repoRoot, "tests", "VRVideoCore.Tests", "VRVideoRulesTests.cs");

            string rules = File.ReadAllText(rulesPath);
            string remoteClient = File.ReadAllText(remoteClientPath);
            string playerCore = File.ReadAllText(playerCorePath);
            string testsSrc = File.ReadAllText(testsPath);

            // 1. VRVideoRemoteClient additive fields, parsers, and ClearRoomState resets
            Assert.Contains("public bool remoteModerationLoaded = false;", remoteClient);
            Assert.Contains("public int remoteModerationRevision = -1;", remoteClient);
            Assert.Contains("public bool remotePolicyWorldShutdown = false;", remoteClient);
            Assert.Contains("public string remoteShutdownMessage = \"\";", remoteClient);
            Assert.Contains("public string[] remoteBlockedUsers = new string[0];", remoteClient);
            Assert.Contains("public int roomGroupControlMode = VRVideoRules.GROUP_CONTROL_INHERIT;", remoteClient);
            Assert.Contains("public string[] roomBlockedUsers = new string[0];", remoteClient);
            Assert.Contains("public string[] roomAdminStaffTokens = new string[0];", remoteClient);
            Assert.Contains("public bool roomShutdown = false;", remoteClient);
            Assert.Contains("public string roomShutdownReason = \"\";", remoteClient);
            Assert.Contains("root.TryGetValue(\"moderation\", out modToken)", remoteClient);
            Assert.Contains("ReadStringArray(root, \"adminRoomStaff\", 32)", remoteClient);
            Assert.Matches(@"public void ClearRoomState\(\)[\s\S]*?roomShutdown = false;", remoteClient);

            // 2. VRVideoPlayerCore Option C API, Inspector fields, lockdown bypass guards, and events
            Assert.Contains("public bool grantProviderStaffControl = true;", playerCore);
            Assert.Contains("public UdonSharpBehaviour moderationManager;", playerCore);
            Assert.Contains("public bool IsRemoteLeadStaff(string displayName)", playerCore);
            Assert.Contains("public bool IsRemoteStaff(string displayName)", playerCore);
            Assert.Contains("public bool IsRemoteVipAutoApprove(string displayName)", playerCore);
            Assert.Contains("public bool IsRemoteUserBlocked(string displayName)", playerCore);
            Assert.Contains("public bool GetEffectiveSpawnProtectionDefault(bool localFallback)", playerCore);
            Assert.Contains("public bool GetEffectiveControlBoothStaffOnly(bool localFallback)", playerCore);
            Assert.Contains("public bool GetEffectiveMasterFallbackAllowed(bool localFallback)", playerCore);
            Assert.Contains("public bool GetEffectiveAllowLocalPinUnlock(bool localFallback)", playerCore);
            Assert.Contains("public int GetEffectiveGroupControlMode()", playerCore);
            Assert.Contains("public int GetVerifiedRoomBroadcastSeq()", playerCore);
            Assert.Contains("public string GetVerifiedRoomBroadcastText()", playerCore);
            Assert.Contains("public bool IsLobbyShutdownActive()", playerCore);
            Assert.Contains("public string GetLobbyShutdownReason()", playerCore);
            Assert.Contains("VRVideoRules.ComputeModerationPinTag(", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoModerationConfigUpdated\")", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoRoomModerationUpdated\")", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoRoomBroadcastReceived\")", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoLobbyShutdown\")", playerCore);
            Assert.Matches(@"public bool CanLocalPlayerControl\(\)[\s\S]*?if \(IsLobbyShutdownActive\(\)\) return false;[\s\S]*?if \(IsRemoteUserBlocked\(localName\)\) return false;", playerCore);
            Assert.Matches(@"public bool CanLocalPlayerModerate\(\)[\s\S]*?if \(IsLobbyShutdownActive\(\)\) return false;[\s\S]*?if \(IsRemoteUserBlocked\(localName\)\) return false;", playerCore);
            Assert.Matches(@"public void AssignNewFreeRemoteRoom\(\)[\s\S]*?if \(IsLobbyShutdownActive\(\)\) return;", playerCore);
            Assert.Matches(@"public void SetRemoteRoom\(int roomId\)[\s\S]*?if \(IsLobbyShutdownActive\(\)\) return;", playerCore);
            Assert.Matches(@"public void CycleRemoteRoom\(\)[\s\S]*?if \(IsLobbyShutdownActive\(\)\) return;", playerCore);

            // 3. Strict pure-ASCII guard on all owned files
            Assert.False(Regex.IsMatch(rules, @"[^\x00-\x7F]"), "VRVideoRules.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(remoteClient, @"[^\x00-\x7F]"), "VRVideoRemoteClient.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(playerCore, @"[^\x00-\x7F]"), "VRVideoPlayerCore.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(testsSrc, @"[^\x00-\x7F]"), "VRVideoRulesTests.cs must remain pure ASCII");
        }

        [Fact]
        public void ModerationPanelIncludesSelectedPlayerPermissionAndTeleportControls()
        {
            string repoRoot = FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string modManagerPath = Path.Combine(pkgRoot, "Runtime", "Moderation", "VRVideoModerationManager.cs");
            string playerCorePath = Path.Combine(pkgRoot, "Runtime", "Core", "VRVideoPlayerCore.cs");
            string setupWindowPath = Path.Combine(pkgRoot, "Editor", "VRVideoSetupWindow.cs");
            string prefabsDir = Path.Combine(pkgRoot, "Runtime", "Prefabs");

            string modManager = File.ReadAllText(modManagerPath);
            string playerCore = File.ReadAllText(playerCorePath);
            string setupWindow = File.ReadAllText(setupWindowPath);

            // 1. Action codes, synced permission arrays, and methods in VRVideoModerationManager
            Assert.Contains("public const int ACTION_TELEPORT_TO_SELECTED = 14;", modManager);
            Assert.Contains("public const int ACTION_CYCLE_SELECTED_PERMISSION = 27;", modManager);
            Assert.Contains("private int[] _djPlayerIds = new int[32];", modManager);
            Assert.Contains("private int[] _blockedControlPlayerIds = new int[32];", modManager);
            Assert.Contains("public bool coreCachedLocalHasMediaGrant = false;", modManager);
            Assert.Contains("public bool coreCachedLocalMediaBlocked = false;", modManager);
            Assert.Contains("public void TeleportToSelectedPlayer()", modManager);
            Assert.Contains("public void CycleSelectedPlayerPermission()", modManager);
            Assert.Matches(@"if \(actionCode == ACTION_TELEPORT_TO_SELECTED\)\s*\{\s*TeleportToSelectedPlayer\(\);", modManager);
            Assert.Matches(@"if \(actionCode == ACTION_CYCLE_SELECTED_PERMISSION\)\s*\{\s*CycleSelectedPlayerPermission\(\);", modManager);

            // 2. VRVideoPlayerCore enforces linked moderation media grant and block flags
            Assert.Contains("private bool IsLinkedModerationMediaGranted()", playerCore);
            Assert.Contains("private bool IsLinkedModerationMediaBlocked()", playerCore);
            Assert.Contains("coreCachedLocalHasMediaGrant", playerCore);
            Assert.Contains("coreCachedLocalMediaBlocked", playerCore);
            Assert.Matches(@"public bool CanLocalPlayerControl\(\)[\s\S]*?if \(!isLead && IsLinkedModerationMediaBlocked\(\)\) return false;[\s\S]*?if \(IsLinkedModerationMediaGranted\(\)\) return true;", playerCore);

            // 3. SetupWindow builder and regenerated .prefab files expose both buttons across all 3 consoles
            string[] expectedButtons = new string[]
            {
                "ArrivalBtn_EditPerm",
                "ArrivalBtn_TeleportTo",
                "BoothBtn_EditPerm",
                "BoothBtn_TeleportTo",
                "ClipBtn_EditPerm",
                "ClipBtn_TeleportTo"
            };
            foreach (string btn in expectedButtons)
            {
                Assert.Contains(btn, setupWindow);
            }

            string checkInPrefab = File.ReadAllText(Path.Combine(prefabsDir, "VRVideo_ModConsole_CheckInDesk.prefab"));
            string boothPrefab = File.ReadAllText(Path.Combine(prefabsDir, "VRVideo_ModConsole_ControlBooth.prefab"));
            string clipPrefab = File.ReadAllText(Path.Combine(prefabsDir, "VRVideo_Mod_HandheldAndWristband.prefab"));

            Assert.Contains("m_Name: ArrivalBtn_EditPerm", checkInPrefab);
            Assert.Contains("m_Name: ArrivalBtn_TeleportTo", checkInPrefab);
            Assert.Contains("m_Name: BoothBtn_EditPerm", boothPrefab);
            Assert.Contains("m_Name: BoothBtn_TeleportTo", boothPrefab);
            Assert.Contains("m_Name: ClipBtn_EditPerm", clipPrefab);
            Assert.Contains("m_Name: ClipBtn_TeleportTo", clipPrefab);

            // 4. Pure-ASCII guard
            Assert.False(Regex.IsMatch(modManager, @"[^\x00-\x7F]"), "VRVideoModerationManager.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(setupWindow, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");
        }

        [Fact]
        public void MaintenanceHeartbeatAndLobbyPushNotificationContractsAreWired()
        {
            string repoRoot = FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string coreDir = Path.Combine(pkgRoot, "Runtime", "Core");
            string uiDir = Path.Combine(pkgRoot, "Runtime", "UI");
            string modDir = Path.Combine(pkgRoot, "Runtime", "Moderation");
            string audioDir = Path.Combine(pkgRoot, "Runtime", "Audio");
            string prefabsDir = Path.Combine(pkgRoot, "Runtime", "Prefabs");

            string remoteClient = File.ReadAllText(Path.Combine(coreDir, "VRVideoRemoteClient.cs"));
            string playerCore = File.ReadAllText(Path.Combine(coreDir, "VRVideoPlayerCore.cs"));
            string subtitleCtrl = File.ReadAllText(Path.Combine(uiDir, "VRVideoSubtitleController.cs"));
            string uiCtrl = File.ReadAllText(Path.Combine(uiDir, "VRVideoUIController.cs"));
            string portableRemote = File.ReadAllText(Path.Combine(uiDir, "VRVideoPortableRemote.cs"));
            string modManager = File.ReadAllText(Path.Combine(modDir, "VRVideoModerationManager.cs"));
            string setupWindow = File.ReadAllText(Path.Combine(pkgRoot, "Editor", "VRVideoSetupWindow.cs"));

            // 1. Lightweight config heartbeat works even without an active room open
            Assert.Contains("CONFIG_HEARTBEAT_IDLE_SECONDS = 20.0f;", remoteClient);
            Assert.Contains("CONFIG_HEARTBEAT_MAINT_SECONDS = 12.0f;", remoteClient);
            Assert.Contains("public void _ScheduledConfigHeartbeat()", remoteClient);
            Assert.Contains("ScheduleNextConfigHeartbeat();", remoteClient);

            // 2. Notification WAV assets exist
            Assert.True(File.Exists(Path.Combine(audioDir, "SFX_Push_Notify.wav")));
            Assert.True(File.Exists(Path.Combine(audioDir, "SFX_Maintenance_Alert.wav")));

            // 3. VRVideoSubtitleController supports Persistent Screen Alerts + Head-Tracked HUD + Chimes
            Assert.Contains("public GameObject hudNoticeRoot;", subtitleCtrl);
            Assert.Contains("public AudioSource hudNoticeAudio;", subtitleCtrl);
            Assert.Contains("public AudioClip pushAlertClip;", subtitleCtrl);
            Assert.Contains("public AudioClip maintenanceAlertClip;", subtitleCtrl);
            Assert.Contains("public void ShowMaintenanceState(bool active, string message, bool showRestoredBanner)", subtitleCtrl);
            Assert.Contains("public void ShowLobbyPushAlert(string badge, string message, float durationSeconds)", subtitleCtrl);
            Assert.Contains("public void SetPersistentScreenAlert(", subtitleCtrl);
            Assert.Contains("public void ShowHudNotification(", subtitleCtrl);
            Assert.Contains("PositionHudAtLocalHead", subtitleCtrl);

            // 4. Core, UI Panel, Portable Remote, and ModerationManager react to Maintenance & Lobby Push
            Assert.Contains("subtitleController.ShowMaintenanceState(activeNow, msgNow, wasActive && !activeNow);", playerCore);
            Assert.Contains("subtitleController.ShowLobbyPushAlert(\"LOBBY PUSH\", bText, 12.0f);", playerCore);
            Assert.Contains("public bool IsRecentRoomPushActive()", playerCore);
            Assert.Contains("public string GetRecentRoomPushText()", playerCore);
            Assert.Contains("IsRecentRoomPushActive()", uiCtrl);
            Assert.Contains("IsRecentRoomPushActive()", portableRemote);
            Assert.Contains("public void OnVRVideoMaintenanceChanged()", modManager);

            // 5. All 4 main Player Prefabs include HudNoticeCanvas + HudNoticeAudio
            string[] playerPrefabs = new string[]
            {
                "VRVideo_ModernGlass.prefab",
                "VRVideo_CinemaConsole.prefab",
                "VRVideo_ClubDJDeck.prefab",
                "VRVideo_WallMountTV.prefab"
            };
            foreach (string prefabFile in playerPrefabs)
            {
                string prefabSrc = File.ReadAllText(Path.Combine(prefabsDir, prefabFile));
                Assert.Contains("m_Name: HudNoticeCanvas", prefabSrc);
                Assert.Contains("m_Name: HudNoticeAudio", prefabSrc);
                Assert.Contains("m_Name: HudNoticeBadge_TMP", prefabSrc);
                Assert.Contains("m_Name: HudNoticeMessage_TMP", prefabSrc);
            }

            // 6. Strict pure-ASCII guard on modified scripts
            Assert.False(Regex.IsMatch(remoteClient, @"[^\x00-\x7F]"), "VRVideoRemoteClient.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(playerCore, @"[^\x00-\x7F]"), "VRVideoPlayerCore.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(subtitleCtrl, @"[^\x00-\x7F]"), "VRVideoSubtitleController.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(uiCtrl, @"[^\x00-\x7F]"), "VRVideoUIController.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(portableRemote, @"[^\x00-\x7F]"), "VRVideoPortableRemote.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(modManager, @"[^\x00-\x7F]"), "VRVideoModerationManager.cs must remain pure ASCII");
            Assert.False(Regex.IsMatch(setupWindow, @"[^\x00-\x7F]"), "VRVideoSetupWindow.cs must remain pure ASCII");
        }
    }
}
