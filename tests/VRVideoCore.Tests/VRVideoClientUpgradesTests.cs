using System.IO;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoClientUpgradesTests
    {
        [Fact]
        public void QualityModeConstantsClampCycleLabelsAndMaxHeight()
        {
            Assert.Equal(0, VRVideoRules.QUALITY_AUTO);
            Assert.Equal(1, VRVideoRules.QUALITY_720P);
            Assert.Equal(2, VRVideoRules.QUALITY_480P);
            Assert.Equal(3, VRVideoRules.QUALITY_AUDIO_ONLY);
            Assert.Equal(4, VRVideoRules.QUALITY_MODE_COUNT);

            Assert.Equal(VRVideoRules.QUALITY_AUTO, VRVideoRules.ClampQualityMode(-5));
            Assert.Equal(VRVideoRules.QUALITY_AUTO, VRVideoRules.ClampQualityMode(0));
            Assert.Equal(VRVideoRules.QUALITY_720P, VRVideoRules.ClampQualityMode(1));
            Assert.Equal(VRVideoRules.QUALITY_480P, VRVideoRules.ClampQualityMode(2));
            Assert.Equal(VRVideoRules.QUALITY_AUDIO_ONLY, VRVideoRules.ClampQualityMode(3));
            Assert.Equal(VRVideoRules.QUALITY_AUDIO_ONLY, VRVideoRules.ClampQualityMode(99));

            Assert.Equal(VRVideoRules.QUALITY_720P, VRVideoRules.CycleQualityMode(VRVideoRules.QUALITY_AUTO));
            Assert.Equal(VRVideoRules.QUALITY_480P, VRVideoRules.CycleQualityMode(VRVideoRules.QUALITY_720P));
            Assert.Equal(VRVideoRules.QUALITY_AUDIO_ONLY, VRVideoRules.CycleQualityMode(VRVideoRules.QUALITY_480P));
            Assert.Equal(VRVideoRules.QUALITY_AUTO, VRVideoRules.CycleQualityMode(VRVideoRules.QUALITY_AUDIO_ONLY));

            Assert.Equal("Auto", VRVideoRules.GetQualityModeLabel(VRVideoRules.QUALITY_AUTO));
            Assert.Equal("720p", VRVideoRules.GetQualityModeLabel(VRVideoRules.QUALITY_720P));
            Assert.Equal("480p", VRVideoRules.GetQualityModeLabel(VRVideoRules.QUALITY_480P));
            Assert.Equal("Audio-Only", VRVideoRules.GetQualityModeLabel(VRVideoRules.QUALITY_AUDIO_ONLY));

            Assert.Equal(0, VRVideoRules.GetQualityMaxHeight(VRVideoRules.QUALITY_AUTO));
            Assert.Equal(720, VRVideoRules.GetQualityMaxHeight(VRVideoRules.QUALITY_720P));
            Assert.Equal(480, VRVideoRules.GetQualityMaxHeight(VRVideoRules.QUALITY_480P));
            Assert.Equal(0, VRVideoRules.GetQualityMaxHeight(VRVideoRules.QUALITY_AUDIO_ONLY));
        }

        [Fact]
        public void AppendRelayQualityQueryHandlesRelayAndNonRelayUrlsIdempotently()
        {
            Assert.Equal("", VRVideoRules.AppendRelayQualityQuery(null, VRVideoRules.QUALITY_720P));
            Assert.Equal("", VRVideoRules.AppendRelayQualityQuery("", VRVideoRules.QUALITY_480P));

            // Non-relay URLs remain untouched regardless of quality mode
            string directYt = "https://www.youtube.com/watch?v=dQw4w9WgXcQ";
            string roomState = "https://hub.example.com/api/v1/rooms/0/state.json";
            string catalogSlot = "https://hub.example.com/api/v1/m/pc/4";
            Assert.Equal(directYt, VRVideoRules.AppendRelayQualityQuery(directYt, VRVideoRules.QUALITY_720P));
            Assert.Equal(directYt, VRVideoRules.AppendRelayQualityQuery(directYt, VRVideoRules.QUALITY_AUDIO_ONLY));
            Assert.Equal(roomState, VRVideoRules.AppendRelayQualityQuery(roomState, VRVideoRules.QUALITY_480P));
            Assert.Equal(catalogSlot, VRVideoRules.AppendRelayQualityQuery(catalogSlot, VRVideoRules.QUALITY_720P));

            // Relay /api/v1/s/ and /api/v1/r URLs remain unchanged in QUALITY_AUTO
            string serverSlot = "https://hub.example.com/api/v1/s/pc/12";
            string relayUrl = "https://hub.example.com/api/v1/r?url=https%3A%2F%2Fyoutu.be%2Fabc";
            string relayPlatformUrl = "https://hub.example.com/api/v1/r/pc?url=xyz";
            Assert.Equal(serverSlot, VRVideoRules.AppendRelayQualityQuery(serverSlot, VRVideoRules.QUALITY_AUTO));
            Assert.Equal(relayUrl, VRVideoRules.AppendRelayQualityQuery(relayUrl, VRVideoRules.QUALITY_AUTO));

            // Appends maxHeight=720 idempotently
            string s720 = VRVideoRules.AppendRelayQualityQuery(serverSlot, VRVideoRules.QUALITY_720P);
            Assert.Equal("https://hub.example.com/api/v1/s/pc/12?maxHeight=720", s720);
            Assert.Equal(s720, VRVideoRules.AppendRelayQualityQuery(s720, VRVideoRules.QUALITY_720P));

            // Updates cleanly from 720p -> 480p -> audioOnly -> 720p while preserving existing query args & fragment
            string r480 = VRVideoRules.AppendRelayQualityQuery(relayUrl, VRVideoRules.QUALITY_480P);
            Assert.Equal("https://hub.example.com/api/v1/r?url=https%3A%2F%2Fyoutu.be%2Fabc&maxHeight=480", r480);

            string rAudio = VRVideoRules.AppendRelayQualityQuery(r480, VRVideoRules.QUALITY_AUDIO_ONLY);
            Assert.Equal("https://hub.example.com/api/v1/r?url=https%3A%2F%2Fyoutu.be%2Fabc&audioOnly=1", rAudio);
            Assert.Equal(rAudio, VRVideoRules.AppendRelayQualityQuery(rAudio, VRVideoRules.QUALITY_AUDIO_ONLY));

            string r720 = VRVideoRules.AppendRelayQualityQuery(rAudio, VRVideoRules.QUALITY_720P);
            Assert.Equal("https://hub.example.com/api/v1/r?url=https%3A%2F%2Fyoutu.be%2Fabc&maxHeight=720", r720);

            string fragUrl = relayPlatformUrl + "&maxHeight=720#t=10";
            Assert.Equal(
                "https://hub.example.com/api/v1/r/pc?url=xyz&audioOnly=1#t=10",
                VRVideoRules.AppendRelayQualityQuery(fragUrl, VRVideoRules.QUALITY_AUDIO_ONLY));
        }

        [Fact]
        public void IsValidRoomPinSupportsFourToEightAlphanumericAndRejectsInvalid()
        {
            Assert.True(VRVideoRules.IsValidRoomPin("1234"));
            Assert.True(VRVideoRules.IsValidRoomPin("0000"));
            Assert.True(VRVideoRules.IsValidRoomPin("Ab12"));
            Assert.True(VRVideoRules.IsValidRoomPin("Host2026"));
            Assert.True(VRVideoRules.IsValidRoomPin(" 9aB4c "));

            Assert.False(VRVideoRules.IsValidRoomPin(null));
            Assert.False(VRVideoRules.IsValidRoomPin(""));
            Assert.False(VRVideoRules.IsValidRoomPin("123"));
            Assert.False(VRVideoRules.IsValidRoomPin("123456789"));
            Assert.False(VRVideoRules.IsValidRoomPin("12-34"));
            Assert.False(VRVideoRules.IsValidRoomPin("12 34"));
            Assert.False(VRVideoRules.IsValidRoomPin("pin!"));

            // Alphanumeric 4..8 char PINs produce valid deterministic 8-hex verification tags
            string tag = VRVideoRules.ComputeRoomPinTag(3, 7, "Host2026");
            Assert.Matches(@"^[0-9a-f]{8}$", tag);
            Assert.Equal(tag, VRVideoRules.ComputeRoomPinTag(3, 7, "Host2026"));
            Assert.NotEqual(tag, VRVideoRules.ComputeRoomPinTag(3, 7, "Host2027"));
        }

        [Fact]
        public void ParseAudienceReactionKindHandlesAllAllowedKindsAndRejectsUnknown()
        {
            Assert.Equal(0, VRVideoRules.REACTION_NONE);
            Assert.Equal(1, VRVideoRules.REACTION_APPLAUSE);
            Assert.Equal(2, VRVideoRules.REACTION_HEART);
            Assert.Equal(3, VRVideoRules.REACTION_STAR);
            Assert.Equal(4, VRVideoRules.REACTION_FIRE);
            Assert.Equal(5, VRVideoRules.REACTION_CHEER);

            Assert.Equal(VRVideoRules.REACTION_APPLAUSE, VRVideoRules.ParseAudienceReactionKind("applause"));
            Assert.Equal(VRVideoRules.REACTION_APPLAUSE, VRVideoRules.ParseAudienceReactionKind(" APPLAUSE "));
            Assert.Equal(VRVideoRules.REACTION_HEART, VRVideoRules.ParseAudienceReactionKind("heart"));
            Assert.Equal(VRVideoRules.REACTION_STAR, VRVideoRules.ParseAudienceReactionKind("Star"));
            Assert.Equal(VRVideoRules.REACTION_FIRE, VRVideoRules.ParseAudienceReactionKind("fire"));
            Assert.Equal(VRVideoRules.REACTION_CHEER, VRVideoRules.ParseAudienceReactionKind("CHEER"));

            Assert.Equal(VRVideoRules.REACTION_NONE, VRVideoRules.ParseAudienceReactionKind(null));
            Assert.Equal(VRVideoRules.REACTION_NONE, VRVideoRules.ParseAudienceReactionKind(""));
            Assert.Equal(VRVideoRules.REACTION_NONE, VRVideoRules.ParseAudienceReactionKind("unknown"));
            Assert.Equal(VRVideoRules.REACTION_NONE, VRVideoRules.ParseAudienceReactionKind("<script>"));
        }

        [Fact]
        public void ClientUpgradeContractsAndNonSyncedIsolationAreWired()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string coreDir = Path.Combine(pkgRoot, "Runtime", "Core");
            string visDir = Path.Combine(pkgRoot, "Runtime", "Visualizer");
            string uiDir = Path.Combine(pkgRoot, "Runtime", "UI");

            string remoteClient = File.ReadAllText(Path.Combine(coreDir, "VRVideoRemoteClient.cs"));
            string playerCore = File.ReadAllText(Path.Combine(coreDir, "VRVideoPlayerCore.cs"));
            string screenMgr = File.ReadAllText(Path.Combine(coreDir, "VRVideoScreenManager.cs"));
            string lightshow = File.ReadAllText(Path.Combine(visDir, "VRVideoClubLightshowDriver.cs"));
            string uiCtrl = File.ReadAllText(Path.Combine(uiDir, "VRVideoUIController.cs"));

            // 1. VRVideoRemoteClient additive state.json fields (no Channel 2 second stream)
            Assert.Contains("public int roomStateReactionSeq = 0;", remoteClient);
            Assert.Contains("public string roomStateLastReactionKind = \"\";", remoteClient);
            Assert.Contains("ReadInt(root, \"reactionSeq\",", remoteClient);
            Assert.Contains("ReadString(root, \"lastReactionKind\",", remoteClient);
            Assert.DoesNotContain("roomStateChannel2Url", remoteClient);
            Assert.DoesNotContain("roomStateChannel2Title", remoteClient);
            Assert.DoesNotContain("channel2Url", remoteClient);
            Assert.DoesNotContain("channel2Title", remoteClient);

            // 2. VRVideoPlayerCore local Quality/Eco-Mode (never [UdonSynced]) & reactions (no Channel 2)
            Assert.Contains("private int _localQualityMode = VRVideoRules.QUALITY_AUTO;", playerCore);
            Assert.DoesNotContain("[UdonSynced] private int _localQualityMode", playerCore);
            Assert.Contains("public void CycleLocalQualityMode()", playerCore);
            Assert.Contains("public void SetLocalQualityMode(int mode)", playerCore);
            Assert.Contains("public int GetLocalQualityMode()", playerCore);
            Assert.Contains("VRVideoRules.AppendRelayQualityQuery(", playerCore);
            Assert.Contains("public int GetLastReactionKind()", playerCore);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoAudienceReactionReceived\")", playerCore);
            Assert.DoesNotContain("GetRoomChannel2Url", playerCore);
            Assert.DoesNotContain("GetRoomChannel2Title", playerCore);
            Assert.DoesNotContain("OnVRVideoChannel2Changed", playerCore);

            // 3. VRVideoScreenManager zero-copy main-stream mirroring (no Channel 2 override)
            Assert.DoesNotContain("secondaryChannelMode", screenMgr);
            Assert.DoesNotContain("_hasChannel2Override", screenMgr);
            Assert.DoesNotContain("_channel2Texture", screenMgr);
            Assert.Contains("public void SetPlaybackVisualState(", screenMgr);

            // 4. VRVideoClubLightshowDriver reaction burst respects _localStrobeSafe & _localBrightnessStep
            Assert.Contains("public void OnVRVideoAudienceReactionReceived()", lightshow);
            Assert.Contains("_reactionBurstTimer", lightshow);
            Assert.Contains("0.6f", lightshow);
            Assert.Matches(@"OnVRVideoAudienceReactionReceived\(\)[\s\S]*?_localStrobeSafe[\s\S]*?_localBrightnessStep", lightshow);

            // 5. VRVideoUIController optional qualityModeButtonLabel & OnQualityModeClicked
            Assert.Contains("public TextMeshProUGUI qualityModeButtonLabel;", uiCtrl);
            Assert.Contains("public void OnQualityModeClicked()", uiCtrl);
            Assert.Contains("core.CycleLocalQualityMode()", uiCtrl);
            Assert.Contains("if (qualityModeButtonLabel == null) return;", uiCtrl);

            // 6. Room QR automatic retry, watchdog, priority & post-timeout bootstrap recovery
            Assert.Equal(6.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(0));
            Assert.Equal(6.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(1));
            Assert.Equal(12.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(2));
            Assert.Equal(24.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(3));
            Assert.Equal(40.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(4));
            Assert.Equal(60.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(5));
            Assert.Equal(60.0f, VRVideoRules.ComputeAssetRetryDelaySeconds(99));

            Assert.Contains("private const int IMG_PRIO_QR = 0;", remoteClient);
            Assert.Contains("else if (kind == IMG_KIND_QR && gen == _qrRequestGen)", remoteClient);
            Assert.Contains("ScheduleRoomQrRetry();", remoteClient);
            Assert.Contains("public void _RetryRoomQrDownload()", remoteClient);
            Assert.Contains("public void _CheckStuckImageDownload()", remoteClient);
            Assert.Contains("public void EnsureRoomQrLoaded(int roomId)", remoteClient);
            Assert.Contains("EnsureRoomQrLoaded(_desiredRoomQrId);", remoteClient);
            Assert.Contains("EnsureRoomQrLoaded(_syncedRemoteRoom);", playerCore);

            // 7. Pure-ASCII verification
            Assert.DoesNotMatch(@"[^\x00-\x7F]", remoteClient);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", playerCore);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", screenMgr);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", lightshow);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", uiCtrl);
        }
    }
}
