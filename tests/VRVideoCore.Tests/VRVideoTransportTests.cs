using System;
using System.IO;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoTransportTests
    {
        [Fact]
        public void ClampTransportVolumeHandlesInheritBoundsAndInvalidFloats()
        {
            // Negative / inherit and invalid IEEE-754 floats map strictly to -1f
            Assert.Equal(-1f, VRVideoRules.ClampTransportVolume(-1f), 4);
            Assert.Equal(-1f, VRVideoRules.ClampTransportVolume(-0.001f), 4);
            Assert.Equal(-1f, VRVideoRules.ClampTransportVolume(-42f), 4);
            Assert.Equal(-1f, VRVideoRules.ClampTransportVolume(float.NaN), 4);
            Assert.Equal(-1f, VRVideoRules.ClampTransportVolume(float.PositiveInfinity), 4);
            Assert.Equal(-1f, VRVideoRules.ClampTransportVolume(float.NegativeInfinity), 4);

            // Valid [0f, 1f] override values pass through accurately
            Assert.Equal(0f, VRVideoRules.ClampTransportVolume(0f), 4);
            Assert.Equal(0.25f, VRVideoRules.ClampTransportVolume(0.25f), 4);
            Assert.Equal(0.75f, VRVideoRules.ClampTransportVolume(0.75f), 4);
            Assert.Equal(1f, VRVideoRules.ClampTransportVolume(1f), 4);

            // Values above 1f clamp cleanly to 1f
            Assert.Equal(1f, VRVideoRules.ClampTransportVolume(1.01f), 4);
            Assert.Equal(1f, VRVideoRules.ClampTransportVolume(99f), 4);
        }

        [Fact]
        public void ComputeTransportPinTagMatchesRoomPinTagContract()
        {
            Assert.Equal("", VRVideoRules.ComputeTransportPinTag(0, 1, null));
            Assert.Equal("", VRVideoRules.ComputeTransportPinTag(0, 1, ""));
            Assert.Equal("", VRVideoRules.ComputeTransportPinTag(0, 1, "   "));

            string tag = VRVideoRules.ComputeTransportPinTag(7, 14, "Host2026");
            Assert.Matches(@"^[0-9a-f]{8}$", tag);
            Assert.Equal(VRVideoRules.ComputeRoomPinTag(7, 14, "Host2026"), tag);
            Assert.Equal(VRVideoRules.ComputeDisplayPinTag(7, 14, "Host2026"), tag);
            Assert.NotEqual(tag, VRVideoRules.ComputeTransportPinTag(7, 15, "Host2026"));
            Assert.NotEqual(tag, VRVideoRules.ComputeTransportPinTag(8, 14, "Host2026"));
            Assert.NotEqual(tag, VRVideoRules.ComputeTransportPinTag(7, 14, "WrongPin"));
        }

        [Fact]
        public void ComputeTransportTargetPositionPausedHoldsBaseAndClampsDuration()
        {
            // Paused ignores elapsed server + local wall clock delta
            float pausedPos = VRVideoRules.ComputeTransportTargetPosition(
                42.5f,
                1700000000.0,
                1700000020.0,
                3.5f,
                true,
                300f);
            Assert.Equal(42.5f, pausedPos, 3);

            // Clamps to maxDuration - 0.25f when maxDuration > 0.5f
            float clampedLong = VRVideoRules.ComputeTransportTargetPosition(
                150f,
                1700000000.0,
                1700000005.0,
                0f,
                true,
                120f);
            Assert.Equal(119.75f, clampedLong, 3);

            // Short clips (0 < maxDuration <= 0.5f) clamp to maxDuration directly
            float clampedShort = VRVideoRules.ComputeTransportTargetPosition(
                5f,
                0.0,
                0.0,
                0f,
                true,
                0.4f);
            Assert.Equal(0.4f, clampedShort, 3);

            float clampedHalfSec = VRVideoRules.ComputeTransportTargetPosition(
                5f,
                0.0,
                0.0,
                0f,
                true,
                0.5f);
            Assert.Equal(0.5f, clampedHalfSec, 3);

            // Unknown or infinite duration does not artificially clamp target position
            Assert.Equal(88.25f, VRVideoRules.ComputeTransportTargetPosition(88.25f, 0.0, 0.0, 0f, true, 0f), 3);
            Assert.Equal(88.25f, VRVideoRules.ComputeTransportTargetPosition(88.25f, 0.0, 0.0, 0f, true, -5f), 3);
            Assert.Equal(88.25f, VRVideoRules.ComputeTransportTargetPosition(88.25f, 0.0, 0.0, 0f, true, float.PositiveInfinity), 3);
            Assert.Equal(88.25f, VRVideoRules.ComputeTransportTargetPosition(88.25f, 0.0, 0.0, 0f, true, float.NaN), 3);
        }

        [Fact]
        public void ComputeTransportTargetPositionPlayingAddsElapsedAndClamps()
        {
            // Playing adds (serverNowUnix - updatedAtUnix) + localElapsedSec
            float pos = VRVideoRules.ComputeTransportTargetPosition(
                30.0f,
                1700000000.0,
                1700000004.5,
                1.25f,
                false,
                300f);
            Assert.Equal(35.75f, pos, 3);

            // Negative server clock skew never rewinds below basePosSec
            float skewed = VRVideoRules.ComputeTransportTargetPosition(
                30.0f,
                1700000010.0,
                1700000002.0,
                1.0f,
                false,
                300f);
            Assert.Equal(30.0f, skewed, 3);

            // Negative localElapsedSec is sanitized to 0 while keeping positive server delta
            float negLocal = VRVideoRules.ComputeTransportTargetPosition(
                30.0f,
                1700000000.0,
                1700000005.0,
                -3.0f,
                false,
                300f);
            Assert.Equal(35.0f, negLocal, 3);

            // Playing elapsed that overshoots track duration clamps cleanly to maxDuration - 0.25f
            float overshot = VRVideoRules.ComputeTransportTargetPosition(
                115.0f,
                1700000000.0,
                1700000010.0,
                2.0f,
                false,
                120f);
            Assert.Equal(119.75f, overshot, 3);

            // Missing timestamps (<= 0) skip elapsed offset even when not paused
            Assert.Equal(22f, VRVideoRules.ComputeTransportTargetPosition(22f, 0.0, 1700000010.0, 2f, false, 300f), 3);
            Assert.Equal(22f, VRVideoRules.ComputeTransportTargetPosition(22f, 1700000000.0, 0.0, 2f, false, 300f), 3);
        }

        [Fact]
        public void ComputeTransportTargetPositionGuardsNegativeNaNAndInfinityInputs()
        {
            Assert.Equal(0f, VRVideoRules.ComputeTransportTargetPosition(-10f, 0.0, 0.0, 0f, true, 120f), 3);
            Assert.Equal(0f, VRVideoRules.ComputeTransportTargetPosition(float.NaN, 0.0, 0.0, 0f, true, 120f), 3);
            Assert.Equal(0f, VRVideoRules.ComputeTransportTargetPosition(float.PositiveInfinity, 0.0, 0.0, 0f, true, 120f), 3);
            Assert.Equal(0f, VRVideoRules.ComputeTransportTargetPosition(float.NegativeInfinity, 0.0, 0.0, 0f, true, 120f), 3);

            // NaN basePosSec becomes 0f before adding playing elapsed delta
            float fromNanBase = VRVideoRules.ComputeTransportTargetPosition(
                float.NaN,
                1700000000.0,
                1700000003.0,
                0.5f,
                false,
                120f);
            Assert.Equal(3.5f, fromNanBase, 3);

            // NaN / Infinity timestamps or localElapsedSec are ignored safely
            Assert.Equal(15f, VRVideoRules.ComputeTransportTargetPosition(15f, double.NaN, 1700000005.0, 1f, false, 120f), 3);
            Assert.Equal(15f, VRVideoRules.ComputeTransportTargetPosition(15f, 1700000000.0, double.PositiveInfinity, 1f, false, 120f), 3);
            Assert.Equal(20f, VRVideoRules.ComputeTransportTargetPosition(15f, 1700000000.0, 1700000005.0, float.NaN, false, 120f), 3);
            Assert.Equal(20f, VRVideoRules.ComputeTransportTargetPosition(15f, 1700000000.0, 1700000005.0, float.PositiveInfinity, false, 120f), 3);
        }

        [Fact]
        public void RemoteClientTransportParsingAndClearContractsAreWiredAndUdonSafe()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string remoteClientPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string remoteClient = File.ReadAllText(remoteClientPath);

            // 1. Additive [HideInInspector] fields for all 7 state.json transport fields
            Assert.Contains("[HideInInspector] public int roomStateTransportSeq = 0;", remoteClient);
            Assert.Contains("[HideInInspector] public bool roomStateTransportPaused = false;", remoteClient);
            Assert.Contains("[HideInInspector] public float roomStateTransportPositionSec = 0f;", remoteClient);
            Assert.Contains("[HideInInspector] public double roomStateTransportUpdatedAtUnix = 0.0;", remoteClient);
            Assert.Contains("[HideInInspector] public int roomStateTransportSeekSeq = 0;", remoteClient);
            Assert.Contains("[HideInInspector] public float roomStateTransportVolume = -1f;", remoteClient);
            Assert.Contains("[HideInInspector] public string roomStateTransportPinTag = \"\";", remoteClient);

            // 2. ClearRoomState resets all 7 fields
            int clearIdx = remoteClient.IndexOf("public void ClearRoomState()", StringComparison.Ordinal);
            int clearEnd = remoteClient.IndexOf("// ---- Show-Design", clearIdx, StringComparison.Ordinal);
            Assert.True(clearIdx >= 0 && clearEnd > clearIdx);
            string clearBody = remoteClient.Substring(clearIdx, clearEnd - clearIdx);
            Assert.Contains("roomStateTransportSeq = 0;", clearBody);
            Assert.Contains("roomStateTransportPaused = false;", clearBody);
            Assert.Contains("roomStateTransportPositionSec = 0f;", clearBody);
            Assert.Contains("roomStateTransportUpdatedAtUnix = 0.0;", clearBody);
            Assert.Contains("roomStateTransportSeekSeq = 0;", clearBody);
            Assert.Contains("roomStateTransportVolume = -1f;", clearBody);
            Assert.Contains("roomStateTransportPinTag = \"\";", clearBody);

            // 3. ParseRoomStateJson parses all 7 exact JSON keys and clamps transportVolume
            int parseIdx = remoteClient.IndexOf("private void ParseRoomStateJson(", StringComparison.Ordinal);
            int parseEnd = remoteClient.IndexOf("private void ParseSubtitlesJson(", parseIdx, StringComparison.Ordinal);
            Assert.True(parseIdx >= 0 && parseEnd > parseIdx);
            string parseBody = remoteClient.Substring(parseIdx, parseEnd - parseIdx);

            string[] jsonKeys = new string[]
            {
                "transportSeq",
                "transportPaused",
                "transportPositionSec",
                "transportUpdatedAtUnix",
                "transportSeekSeq",
                "transportVolume",
                "transportPinTag"
            };
            foreach (string key in jsonKeys)
            {
                Assert.Contains("\"" + key + "\"", parseBody);
            }
            Assert.Contains("ReadInt(root, \"transportSeq\", 0, 0, 2000000000)", parseBody);
            Assert.Contains("ReadBool(root, \"transportPaused\", false)", parseBody);
            Assert.Contains("ReadFloat(root, \"transportPositionSec\",", parseBody);
            Assert.Contains("ReadDouble(root, \"transportUpdatedAtUnix\", 0.0)", parseBody);
            Assert.Contains("ReadInt(root, \"transportSeekSeq\", 0, 0, 2000000000)", parseBody);
            Assert.Contains("VRVideoRules.ClampTransportVolume(ReadFloat(root, \"transportVolume\",", parseBody);
            Assert.Contains("ReadString(root, \"transportPinTag\", \"\")", parseBody);

            // 4. UdonSharp safety + Pure ASCII
            Assert.DoesNotContain("using System.Linq;", remoteClient);
            Assert.DoesNotContain("using System.Collections.Generic;", remoteClient);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", remoteClient);
        }

        [Fact]
        public void PlayerCoreTransportSyncSecurityAndRoomResetContractsAreWiredAndUdonSafe()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string coreDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core");
            string rules = File.ReadAllText(Path.Combine(coreDir, "VRVideoRules.cs"));
            string playerCore = File.ReadAllText(Path.Combine(coreDir, "VRVideoPlayerCore.cs"));
            string testSrc = File.ReadAllText(Path.Combine(repoRoot, "tests", "VRVideoCore.Tests", "VRVideoTransportTests.cs"));

            // 1. Private local tracking fields (never [UdonSynced])
            Assert.Contains("private int _lastHandledTransportSeq = -1;", playerCore);
            Assert.Contains("private int _lastHandledTransportSeekSeq = -1;", playerCore);
            Assert.Contains("private float _lastAppliedTransportVolume = -1f;", playerCore);
            Assert.DoesNotContain("[UdonSynced] private int _lastHandledTransportSeq", playerCore);
            Assert.DoesNotContain("[UdonSynced] private int _lastHandledTransportSeekSeq", playerCore);
            Assert.DoesNotContain("[UdonSynced] private float _lastAppliedTransportVolume", playerCore);

            // 2. HandleRemoteRoomStateUpdated baseline, PIN tag check, owner pause/seek, and volume override
            int roomUpdateIdx = playerCore.IndexOf("public void HandleRemoteRoomStateUpdated()", StringComparison.Ordinal);
            int nextHelperIdx = playerCore.IndexOf("private bool HasUnprocessedRoomSeq(", roomUpdateIdx, StringComparison.Ordinal);
            Assert.True(roomUpdateIdx >= 0 && nextHelperIdx > roomUpdateIdx);
            string roomUpdateBody = playerCore.Substring(roomUpdateIdx, nextHelperIdx - roomUpdateIdx);

            Assert.Contains("remoteClient.roomStateTransportSeq", roomUpdateBody);
            Assert.Contains("remoteClient.roomStateTransportSeekSeq", roomUpdateBody);
            Assert.Contains("_lastHandledTransportSeq < 0 || remoteTransportSeq < _lastHandledTransportSeq", roomUpdateBody);
            Assert.Contains("remoteTransportSeq > _lastHandledTransportSeq", roomUpdateBody);
            Assert.Contains("VRVideoRules.ComputeTransportPinTag(", roomUpdateBody);
            Assert.Contains("remoteClient.roomStateTransportPinTag", roomUpdateBody);
            Assert.Contains("Networking.IsOwner(gameObject) && _isReady", roomUpdateBody);
            Assert.Contains("remoteClient.roomStateTransportPaused", roomUpdateBody);
            Assert.Contains("ApplyPauseStateLocally();", roomUpdateBody);
            Assert.Contains("remoteTransportSeekSeq > _lastHandledTransportSeekSeq", roomUpdateBody);
            Assert.Contains("VRVideoRules.ComputeTransportTargetPosition(", roomUpdateBody);
            Assert.Contains("SeekSecondsInternal(targetSec);", roomUpdateBody);
            Assert.Contains("VRVideoRules.ClampTransportVolume(remoteClient.roomStateTransportVolume)", roomUpdateBody);
            Assert.Contains("Mathf.Abs(remoteVol - _lastAppliedTransportVolume) > 0.005f", roomUpdateBody);
            Assert.Contains("audioLinkBridge.SetVolumeSmooth(remoteVol,", roomUpdateBody);

            // 3. Room-switch reset paths reset _lastHandledTransportSeq & _lastHandledTransportSeekSeq
            int assignIdx = playerCore.IndexOf("private void AssignFreeRemoteRoomAsOwner()", StringComparison.Ordinal);
            int fallbackIdx = playerCore.IndexOf("public void _FallbackPickRandomRoom()", assignIdx, StringComparison.Ordinal);
            Assert.True(assignIdx >= 0 && fallbackIdx > assignIdx);
            string assignBody = playerCore.Substring(assignIdx, fallbackIdx - assignIdx);
            Assert.Contains("_lastHandledTransportSeq = -1;", assignBody);
            Assert.Contains("_lastHandledTransportSeekSeq = -1;", assignBody);

            int setRoomIdx = playerCore.IndexOf("public void SetRemoteRoom(int roomId)", StringComparison.Ordinal);
            int getRoomIdx = playerCore.IndexOf("public int GetRemoteRoom()", setRoomIdx, StringComparison.Ordinal);
            Assert.True(setRoomIdx >= 0 && getRoomIdx > setRoomIdx);
            string setRoomBody = playerCore.Substring(setRoomIdx, getRoomIdx - setRoomIdx);
            Assert.Contains("_lastHandledTransportSeq = -1;", setRoomBody);
            Assert.Contains("_lastHandledTransportSeekSeq = -1;", setRoomBody);

            int applyRoomIdx = playerCore.IndexOf("private void ApplyRemoteRoomLocally()", StringComparison.Ordinal);
            int applyBrandIdx = playerCore.IndexOf("private void ApplyIdleBrandingLocally()", applyRoomIdx, StringComparison.Ordinal);
            Assert.True(applyRoomIdx >= 0 && applyBrandIdx > applyRoomIdx);
            string applyRoomBody = playerCore.Substring(applyRoomIdx, applyBrandIdx - applyRoomIdx);
            Assert.Contains("_lastHandledTransportSeq = -1;", applyRoomBody);
            Assert.Contains("_lastHandledTransportSeekSeq = -1;", applyRoomBody);

            // 4. UdonSharp safety + Pure ASCII across all touched files
            Assert.DoesNotContain("using System.Linq;", rules);
            Assert.DoesNotContain("using System.Collections.Generic;", rules);
            Assert.DoesNotContain("using System.Linq;", playerCore);
            Assert.DoesNotContain("using System.Collections.Generic;", playerCore);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", rules);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", playerCore);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", testSrc);
        }

        [Fact]
        public void RemoteVolumeAndReactionsSyncToAllGuestsAndRefreshUiSliders()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string coreDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core");
            string uiDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI");
            string playerCore = File.ReadAllText(Path.Combine(coreDir, "VRVideoPlayerCore.cs"));
            string uiController = File.ReadAllText(Path.Combine(uiDir, "VRVideoUIController.cs"));

            // 1. Sequence-gated [UdonSynced] remote volume & audience reaction fields
            Assert.Contains("[UdonSynced] private int _syncedRemoteTransportVolSeq = 0;", playerCore);
            Assert.Contains("[UdonSynced] private float _syncedRemoteTransportVolume = -1f;", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedReactionSeq = 0;", playerCore);
            Assert.Contains("[UdonSynced] private int _syncedReactionKind = VRVideoRules.REACTION_NONE;", playerCore);

            // 2. Owner serializes remote volume & reactions inside HandleRemoteRoomStateUpdated()
            int roomUpdateIdx = playerCore.IndexOf("public void HandleRemoteRoomStateUpdated()", StringComparison.Ordinal);
            int nextHelperIdx = playerCore.IndexOf("private bool HasUnprocessedRoomSeq(", roomUpdateIdx, StringComparison.Ordinal);
            Assert.True(roomUpdateIdx >= 0 && nextHelperIdx > roomUpdateIdx);
            string roomUpdateBody = playerCore.Substring(roomUpdateIdx, nextHelperIdx - roomUpdateIdx);

            Assert.Contains("_syncedRemoteTransportVolume = remoteVol;", roomUpdateBody);
            Assert.Contains("_syncedRemoteTransportVolSeq++;", roomUpdateBody);
            Assert.Contains("_syncedReactionKind = _lastReactionKind;", roomUpdateBody);
            Assert.Contains("_syncedReactionSeq++;", roomUpdateBody);
            Assert.Contains("RequestCompactSerialization();", roomUpdateBody);

            // 3. OnDeserialization applies synced volume & reactions BEFORE NotifyUiStateChanged()
            int deserIdx = playerCore.IndexOf("public override void OnDeserialization()", StringComparison.Ordinal);
            int joinIdx = playerCore.IndexOf("public override void OnPlayerJoined(", deserIdx, StringComparison.Ordinal);
            Assert.True(deserIdx >= 0 && joinIdx > deserIdx);
            string deserBody = playerCore.Substring(deserIdx, joinIdx - deserIdx);

            int applyVolCall = deserBody.IndexOf("ApplySyncedRemoteTransportVolumeLocally();", StringComparison.Ordinal);
            int applyReactCall = deserBody.IndexOf("ApplySyncedAudienceReactionLocally();", StringComparison.Ordinal);
            int notifyUiCall = deserBody.IndexOf("NotifyUiStateChanged();", StringComparison.Ordinal);
            Assert.True(applyVolCall >= 0 && applyReactCall >= 0 && notifyUiCall > applyVolCall && notifyUiCall > applyReactCall);

            // 4. Guest volume helper respects seq gating (preserving local slider overrides between remote changes)
            int volHelperIdx = playerCore.IndexOf("private void ApplySyncedRemoteTransportVolumeLocally()", StringComparison.Ordinal);
            int reactHelperIdx = playerCore.IndexOf("private void ApplySyncedAudienceReactionLocally()", volHelperIdx, StringComparison.Ordinal);
            Assert.True(volHelperIdx >= 0 && reactHelperIdx > volHelperIdx);
            string volHelperBody = playerCore.Substring(volHelperIdx, reactHelperIdx - volHelperIdx);

            Assert.Contains("_syncedRemoteTransportVolSeq == _lastAppliedSyncedTransportVolSeq", volHelperBody);
            Assert.Contains("if (Networking.IsOwner(gameObject))", volHelperBody);
            Assert.Contains("VRVideoRules.ClampTransportVolume(_syncedRemoteTransportVolume)", volHelperBody);
            Assert.Contains("audioLinkBridge.SetVolumeSmooth(syncedVol, 0.25f);", volHelperBody);

            // 5. Room switches clear _syncedRemoteTransportVolume so late joiners do not inherit previous room volume
            int setRoomIdx = playerCore.IndexOf("public void SetRemoteRoom(int roomId)", StringComparison.Ordinal);
            int getRoomIdx = playerCore.IndexOf("public int GetRemoteRoom()", setRoomIdx, StringComparison.Ordinal);
            Assert.True(setRoomIdx >= 0 && getRoomIdx > setRoomIdx);
            string setRoomBody = playerCore.Substring(setRoomIdx, getRoomIdx - setRoomIdx);
            Assert.Contains("_syncedRemoteTransportVolume = -1f;", setRoomBody);

            // 6. VRVideoUIController keeps in-world volumeSlider synced when remote volume changes
            int refreshIdx = uiController.IndexOf("private void RefreshAllUI()", StringComparison.Ordinal);
            int fairIdx = uiController.IndexOf("private void RefreshFairPlayAndApprovalUI()", refreshIdx, StringComparison.Ordinal);
            Assert.True(refreshIdx >= 0 && fairIdx > refreshIdx);
            string refreshBody = uiController.Substring(refreshIdx, fairIdx - refreshIdx);
            Assert.Contains("SyncVolumeSlider();", refreshBody);
            Assert.Contains("_updatingSliders = true;", refreshBody);
            Assert.Contains("volumeSlider.value = target;", refreshBody);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", uiController);
        }

        [Fact]
        public void WorldPinProtectionCoversShowDesignReactionsAndBrandingResetBitForBit()
        {
            // 1. Cross-language parity for Show-Design & Reaction PIN tags
            Assert.Equal(VRVideoRules.ComputeRoomPinTag(4, 3, "4821"), VRVideoRules.ComputeShowCuePinTag(4, 3, "4821"));
            Assert.Equal(VRVideoRules.ComputeRoomPinTag(4, 9, "4821"), VRVideoRules.ComputeReactionPinTag(4, 9, "4821"));
            Assert.Equal("", VRVideoRules.ComputeShowCuePinTag(4, 3, ""));
            Assert.Equal("", VRVideoRules.ComputeReactionPinTag(4, 9, "   "));

            // 2. VerifyWorldPinTag allows when disabled, rejects empty/wrong tags when enabled, accepts exact tag
            Assert.True(VRVideoRules.VerifyWorldPinTag(false, "", 4, 3, ""));
            Assert.True(VRVideoRules.VerifyWorldPinTag(true, "", 4, 3, ""));
            Assert.False(VRVideoRules.VerifyWorldPinTag(true, "4821", 4, 3, ""));
            Assert.False(VRVideoRules.VerifyWorldPinTag(true, "4821", 4, 3, "deadbeef"));
            Assert.False(VRVideoRules.VerifyWorldPinTag(true, "4821", 4, 4, VRVideoRules.ComputeShowCuePinTag(4, 3, "4821")));
            Assert.True(VRVideoRules.VerifyWorldPinTag(true, "4821", 4, 3, VRVideoRules.ComputeShowCuePinTag(4, 3, "4821")));

            // 3. Static contracts on VRVideoRemoteClient (V1 + V2) and VRVideoPlayerCore
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string coreDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core");
            string remoteClient = File.ReadAllText(Path.Combine(coreDir, "VRVideoRemoteClient.cs"));
            string playerCore = File.ReadAllText(Path.Combine(coreDir, "VRVideoPlayerCore.cs"));

            Assert.Contains("[HideInInspector] public string roomStateCuePinTag = \"\";", remoteClient);
            Assert.Contains("[HideInInspector] public string roomStateReactionPinTag = \"\";", remoteClient);
            Assert.Contains("ReadString(root, \"cuePinTag\", \"\")", remoteClient);
            Assert.Contains("ReadString(root, \"reactionPinTag\", \"\")", remoteClient);
            Assert.Contains("cuePinTag = ReadString(sh, \"p\", \"\");", remoteClient);
            Assert.Contains("reactionPinTag = ReadString(rx, \"p\", \"\");", remoteClient);

            Assert.Contains("remoteClient.roomStateBrandingSeq > 0 || nextBrandingMode != VRVideoRules.BRANDING_GLOBAL || hasCustomTheme", playerCore);
            Assert.Contains("remoteClient.roomStateReactionPinTag", playerCore);
            Assert.Contains("remoteClient.roomStateCuePinTag", playerCore);
            Assert.Contains("VRVideoRules.VerifyWorldPinTag(", playerCore);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", remoteClient);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", playerCore);
        }

        [Fact]
        public void ForcedReconnectAutoRecoveryRulesAndContracts()
        {
            // 1. IsContinuousLiveMedia distinguishes 24/7 radio & live streams from finite VOD songs
            Assert.True(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_LIVE, 0f));
            Assert.True(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_LIVE, 120f));
            Assert.True(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_AUDIO, 0f));
            Assert.True(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_AUDIO, float.PositiveInfinity));
            Assert.True(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_AUDIO, float.NaN));
            Assert.False(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_AUDIO, 215.5f));
            Assert.False(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_VIDEO, 0f));
            Assert.False(VRVideoRules.IsContinuousLiveMedia(VRVideoRules.MEDIA_VIDEO, 600f));

            // 2. ShouldAutoRecoverOnPlaybackFailure guards AccessDenied, lockdown, non-server URLs, and max cap
            Assert.True(VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(false, false, true, 0, VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS));
            Assert.True(VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(false, false, true, 3, VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS));
            Assert.False(VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(false, false, true, 4, VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS));
            Assert.False(VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(true, false, true, 0, VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS));
            Assert.False(VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(false, true, true, 0, VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS));
            Assert.False(VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(false, false, false, 0, VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS));

            // 3. Backoff schedules cover multi-minute ISP forced reconnect + DynDNS propagation windows
            Assert.Equal(20.0f, VRVideoRules.ComputeAutoRecoveryDelaySeconds(1));
            Assert.Equal(40.0f, VRVideoRules.ComputeAutoRecoveryDelaySeconds(2));
            Assert.Equal(60.0f, VRVideoRules.ComputeAutoRecoveryDelaySeconds(3));
            Assert.Equal(90.0f, VRVideoRules.ComputeAutoRecoveryDelaySeconds(4));
            Assert.Equal(6.0f, VRVideoRules.ComputeLiveEofReconnectDelaySeconds(1));
            Assert.Equal(12.0f, VRVideoRules.ComputeLiveEofReconnectDelaySeconds(2));
            Assert.Equal(20.0f, VRVideoRules.ComputeLiveEofReconnectDelaySeconds(3));
            Assert.Equal(35.0f, VRVideoRules.ComputeLiveEofReconnectDelaySeconds(4));
            Assert.Equal(60.0f, VRVideoRules.ComputeLiveEofReconnectDelaySeconds(5));

            // 4. Static contracts & pure 7-bit ASCII on VRVideoRules + VRVideoPlayerCore
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string coreDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core");
            string rules = File.ReadAllText(Path.Combine(coreDir, "VRVideoRules.cs"));
            string playerCore = File.ReadAllText(Path.Combine(coreDir, "VRVideoPlayerCore.cs"));

            Assert.Contains("TryAutoRecoverAfterServerOnline();", playerCore);
            Assert.Contains("public void _AutoRecoverLoad()", playerCore);
            Assert.Contains("VRVideoRules.IsContinuousLiveMedia(_syncedMediaType, GetDuration())", playerCore);
            Assert.Contains("VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(", playerCore);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", rules);
            Assert.DoesNotMatch(@"[^\x00-\x7F]", playerCore);
        }
    }
}
