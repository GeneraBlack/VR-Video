using UdonSharp;
using UnityEngine;
using VRC.SDK3.Components.Video;
using VRC.SDK3.Video.Components;
using VRC.SDK3.Video.Components.AVPro;
using VRC.SDK3.Video.Components.Base;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Update-stable VRChat synchronized video & audio player controller.
    /// Runs 100% standalone for direct URLs and editor-baked playlists, and seamlessly
    /// consumes NethServer 8 v1 platform slots, server lists, covers, subtitles, chapters,
    /// SponsorBlock skip segments, web-remote rooms, Fair Queue, Vote-to-Skip, and Approval Queue.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
    public class VRVideoPlayerCore : UdonSharpBehaviour
    {
        [Header("Video Backends")]
        public VRCAVProVideoPlayer avProPlayer;
        public VRCUnityVideoPlayer unityVideoPlayer;

        [Header("Subsystems")]
        public VRVideoRemoteClient remoteClient;
        public VRVideoScreenManager screenManager;
        public VRVideoAudioLinkBridge audioLinkBridge;
        public VRVideoSubtitleController subtitleController;
        public VRVideoAmbilightDriver ambilightDriver;
        public VRVideoClubLightshowDriver lightshowDriver;

        [Header("Editor-Baked Local Playlist (Works 100% Without Server)")]
        public VRCUrl[] localPlaylistUrls;
        public string[] localPlaylistTitles;
        public int[] localPlaylistMediaTypes;
        public int[] localPlaylistFallbackSlots;
        public bool autoPlayFirstLocalItem = false;

        [Header("NS8 Fallback Policy (Direct-First Like Standard Players)")]
        public bool autoFallbackToNs8OnError = true;

        [Header("Web-Remote Auto-Connect")]
        public bool autoActivateRemoteRoomOnStart = true;

        [Header("UI Listeners (Receive OnVRVideoStateChanged / Catalog / Cover / Subtitles / RoomQr)")]
        public UdonSharpBehaviour[] uiListeners;

        [Header("Creator Event-API Listeners (v2.0.0: TrackStarted / PlaybackState / AudioMode / EventSync)")]
        public UdonSharpBehaviour[] creatorEventListeners;

        [Header("Moderation")]
        public bool grantProviderStaffControl = true;
        public UdonSharpBehaviour moderationManager;

        [Header("Defaults (Overridable From NS8 config.json Without World Re-Upload)")]
        public int defaultLockMode = VRVideoRules.LOCK_EVERYONE;
        public float defaultSyncInterval = VRVideoRules.DEFAULT_SYNC_INTERVAL_SECONDS;
        public float defaultSyncDriftThreshold = VRVideoRules.DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS;
        public float defaultRetryDelay = 5f;
        public int defaultMaxRetries = 3;
        public float voteSkipRatio = 0.5f;

        // ---- Synced Network State ----
        [UdonSynced] private VRCUrl _syncedUrl = VRCUrl.Empty;
        [UdonSynced] private int _syncedSlotIndex = -1;
        [UdonSynced] private int _syncedServerListSlot = -1;
        [UdonSynced] private int _syncedRoomId = -1;
        [UdonSynced] private int _syncedRoomSlot = -1;
        [UdonSynced] private int _syncedDynamicSlot = -1;
        [UdonSynced] private int _syncedMediaType = VRVideoRules.MEDIA_VIDEO;
        [UdonSynced] private int _syncedBackendOverride = VRVideoRules.BACKEND_AUTO;
        [UdonSynced] private bool _syncedPaused = false;
        [UdonSynced] private bool _syncedLoop = false;
        [UdonSynced] private int _syncedLoopMode = VRVideoRules.LOOP_OFF;
        [UdonSynced] private float _syncedAbLoopStart = -1f;
        [UdonSynced] private float _syncedAbLoopEnd = -1f;
        [UdonSynced] private string _syncedActiveSinger = "";
        [UdonSynced] private int _syncedActivePitchSemitones = 0;
        [UdonSynced] private float _syncedActivePlaybackSpeed = 1.0f;
        [UdonSynced] private bool _syncedActiveVocalReduce = false;
        [UdonSynced] private int _syncedLockMode = VRVideoRules.LOCK_EVERYONE;
        [UdonSynced] private int _syncedVisualizerMode = -1;
        [UdonSynced] private int _syncedStereoMode = -1;
        [UdonSynced] private int _syncedAspectMode = -1;
        [UdonSynced] private int _syncedAmbilightPreset = -1;
        [UdonSynced] private int _syncedResolvedFallbackNonce = -1;
        [UdonSynced] private int _syncedResolvedFallbackSlot = -1;
        [UdonSynced] private bool _syncedResolvedFallbackIsServerList = false;
        [UdonSynced] private int _syncedResolvedBackend = VRVideoRules.BACKEND_AUTO;
        [UdonSynced] private double _syncedStartServerTime = 0.0;
        [UdonSynced] private float _syncedPauseTime = 0f;
        [UdonSynced] private int _syncedPlaybackNonce = 0;
        [UdonSynced] private int _syncedSeekNonce = 0;
        [UdonSynced] private string _syncedTitle = "";

        // Synced Queue & Fair-Queue Round-Robin (compact dynamic arrays: length 0 when empty)
        [UdonSynced] private VRCUrl[] _queueUrls = new VRCUrl[0];
        [UdonSynced] private int[] _queueSlots = new int[0];
        [UdonSynced] private int[] _queueServerListSlots = new int[0];
        [UdonSynced] private int[] _queueRoomIds = new int[0];
        [UdonSynced] private int[] _queueRoomSlots = new int[0];
        [UdonSynced] private int[] _queueDynamicSlots = new int[0];
        [UdonSynced] private int[] _queueMediaTypes = new int[0];
        [UdonSynced] private string[] _queueTitles = new string[0];
        [UdonSynced] private int[] _queueOwnerIds = new int[0];
        [UdonSynced] private int _queueCount = 0;
        [UdonSynced] private bool _syncedFairQueueEnabled = false;
        [UdonSynced] private int _lastPlayedOwnerId = -1;

        // Synced Vote-to-Skip (reset whenever _syncedPlaybackNonce increments)
        [UdonSynced] private int[] _skipVoterIds = new int[0];
        [UdonSynced] private int _skipVoterCount = 0;

        // Synced Approval Queue (LOCK_APPROVAL, capped at MAX_PENDING_QUEUE, length 0 when empty)
        [UdonSynced] private VRCUrl[] _pendingUrls = new VRCUrl[0];
        [UdonSynced] private int[] _pendingSlots = new int[0];
        [UdonSynced] private int[] _pendingServerListSlots = new int[0];
        [UdonSynced] private string[] _pendingTitles = new string[0];
        [UdonSynced] private int[] _pendingMediaTypes = new int[0];
        [UdonSynced] private string[] _pendingSubmitters = new string[0];
        [UdonSynced] private int[] _pendingSubmitterIds = new int[0];
        [UdonSynced] private int _pendingCount = 0;

        // Synced Web-Remote Room, Per-Room Idle Branding, In-World Room PIN Lock & SponsorBlock Auto-Skip
        [UdonSynced] private int _syncedRemoteRoom = -1; // -1 = Off, 0..511 = Room 01..512
        [UdonSynced] private int _syncedRoomProcessedRevision = -1;
        [UdonSynced] private int _syncedRoomProcessedSeq = -1;
        [UdonSynced] private int _syncedRoomProcessedDisplaySeq = -1;
        [UdonSynced] private int _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;
        [UdonSynced] private string _syncedRoomBrandingVersion = "";
        [UdonSynced] private int _syncedRoomBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
        [UdonSynced] private int _syncedVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
        [UdonSynced] private string _syncedBrandColorAHex = "";
        [UdonSynced] private string _syncedBrandColorBHex = "";
        [UdonSynced] private string _syncedBrandColorSurfaceHex = "";
        [UdonSynced] private int _syncedBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
        [UdonSynced] private int _syncedBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
        [UdonSynced] private int _syncedBrandDropSeq = 0;
        [UdonSynced] private string _syncedEventTitle = "";
        [UdonSynced] private string _syncedEventTicker = "";
        [UdonSynced] private bool _syncedWorldPinEnabled = false;
        [UdonSynced] private string _syncedWorldPin = "";
        [UdonSynced] private bool _syncedAutoSkipSponsors = false;

        // Synced Web-Remote Room Moderation, Group Control & Lobby Kill-Switch (v2.8.0)
        [UdonSynced] private int _syncedRoomProcessedModSeq = -1;
        [UdonSynced] private bool _syncedRoomModPinValid = false;
        [UdonSynced] private bool _syncedRoomModHashMode = true;
        [UdonSynced] private string _syncedRoomModHashSalt = "";
        [UdonSynced] private int _syncedRoomSpawnProtection = VRVideoRules.MOD_TOGGLE_INHERIT;
        [UdonSynced] private int _syncedRoomControlBoothLock = VRVideoRules.MOD_TOGGLE_INHERIT;
        [UdonSynced] private int _syncedRoomPanicLockdown = VRVideoRules.MOD_TOGGLE_INHERIT;
        [UdonSynced] private int _syncedRoomGroupControlMode = VRVideoRules.GROUP_CONTROL_INHERIT;
        [UdonSynced] private string _syncedRoomStaffPacked = "";
        [UdonSynced] private string _syncedRoomVipPacked = "";
        [UdonSynced] private string _syncedRoomBlockedPacked = "";
        [UdonSynced] private string _syncedRoomAdminStaffPacked = "";
        [UdonSynced] private int _syncedRoomBroadcastSeq = 0;
        [UdonSynced] private string _syncedRoomBroadcastText = "";
        [UdonSynced] private bool _syncedRoomShutdown = false;
        [UdonSynced] private string _syncedRoomShutdownReason = "";

        // Synced Maintenance Banner State (v2.9.0)
        [UdonSynced] private bool _syncedMaintenanceActive = false;
        [UdonSynced] private string _syncedMaintenanceMessage = "";

        // Synced Show-Design & Stage Cue State (v2.13.0)
        [UdonSynced] private int _syncedShowCueSeq = 0;
        [UdonSynced] private float _syncedShowFadeSeconds = 1.5f;
        [UdonSynced] private float _syncedShowLightIntensity = 1.0f;
        [UdonSynced] private float _syncedShowLightSpeed = 1.0f;
        [UdonSynced] private float _syncedShowBpm = 0f;
        [UdonSynced] private int _syncedShowFixtureMask = VRVideoRules.FIXTURE_ALL;
        [UdonSynced] private bool _syncedShowBlackout = false;
        [UdonSynced] private bool _syncedShowCurtain = false;
        [UdonSynced] private float _syncedShowScreenBrightness = 1.0f;
        [UdonSynced] private bool _syncedShowAudioDucking = false;
        [UdonSynced] private string _syncedShowCountdownTitle = "";
        [UdonSynced] private double _syncedShowCountdownUntilUnix = 0.0;
        [UdonSynced] private double _syncedShowServerNowUnix = 0.0;
        [UdonSynced] private double _syncedShowServerAnchorVrcTime = 0.0;

        // Synced Web-Remote Transport Volume & Audience Reactions (v3.0.1)
        [UdonSynced] private int _syncedRemoteTransportVolSeq = 0;
        [UdonSynced] private float _syncedRemoteTransportVolume = -1f;
        [UdonSynced] private int _syncedReactionSeq = 0;
        [UdonSynced] private int _syncedReactionKind = VRVideoRules.REACTION_NONE;

        // ---- Local Runtime State ----
        private int _localNonce = -1;
        private int _localSeekNonce = -1;
        private bool _localPaused = false;
        private int _localRemoteRoom = -1;
        private bool _hasDeserialized = false;
        private int _loadToken = 0;
        private int _pendingRetryToken = -1;
        private int _deferredLoadToken = -1;
        private VRCUrl _deferredUrl;
        private int _deferredBackend = VRVideoRules.BACKEND_AVPRO;
        private float _lastLoadUrlTime = -100f;
        private const float VRCHAT_LOAD_COOLDOWN_SECONDS = 5.4f;
        private const float ROOM_POLL_INTERVAL_SECONDS = 5.15f;
        private const float ROOM_V2_STRING_POLL_INTERVAL_SECONDS = 5.10f;
        private const float ROOM_V2_IMAGE_POLL_OFFSET_SECONDS = 2.55f;
        private const float ROOM_V2_IMAGE_POLL_INTERVAL_SECONDS = 5.25f;
        private const float SOFT_SWITCH_FADE_SECONDS = 0.22f;
        private const float SOFT_PAUSE_FADE_SECONDS = 0.18f;
        private int _softSwitchToken = -1;
        private VRCUrl _softSwitchUrl;
        private int _softSwitchBackend = VRVideoRules.BACKEND_AVPRO;
        private int _softPauseToken = 0;
        private int _pendingSoftPauseToken = -1;
        private bool _pendingOwnerStartAnchor = false;
        private int _pendingOwnerStartAnchorNonce = -1;
        private float _lastDriftSeekTime = -100f;
        private int _fastConvergeToken = -1;
        private float _lastQuickResyncTime = -100f;
        private bool _pendingJoinSnapshot = false;
        private float _lastJoinSnapshotTime = -100f;
        private bool _wasOwnerBeforeMutate = false;
        private bool _pendingOwnershipSerialization = false;
        private bool _pendingOwnershipVerifyScheduled = false;
        private int _pendingWebRemoteLightshowPreset = -1;
        private int _lastCreatorAmbilightPreset = -1;
        private int _activeBackend = VRVideoRules.BACKEND_AUTO;
        private BaseVRCVideoPlayer _activePlayer;
        private bool _isLoading = false;
        private bool _isReady = false;
        private bool _trackEnded = false;
        private bool _hasPlaybackFailed = false;
        private bool _triedFallbackBackend = false;
        private bool _triedNs8Fallback = false;
        private int _activeFallbackSlot = -1;
        private bool _activeFallbackIsServerList = false;
        private int _activeLocalPlaylistIndex = -1;
        private int _retryCount = 0;
        private int _autoRecoveryAttempts = 0;
        private float _lastAutoRecoveryTime = -100f;
        private bool _lastFailureWasAccessDenied = false;
        private int _liveEofRecoverAttempts = 0;
        private float _nextSyncCheckTime = 0f;
        private string _statusMessage = "Idle";
        private string _errorMessage = "";

        // Active track chapters & SponsorBlock skip segments (local cache from remoteClient)
        private float[] _activeChapterTimes;
        private string[] _activeChapterTitles;
        private int _activeChapterCount = 0;
        private float[] _activeSkipStarts;
        private float[] _activeSkipEnds;
        private int _activeSkipCount = 0;
        private float _lastAutoSkippedEnd = -1f;
        private float _nextSponsorCheckTime = 0f;

        // Web-Remote room polling & collision-free auto-assign state (owner-only)
        private bool _roomPollScheduled = false;
        private bool _roomV2ImagePollScheduled = false;
        private bool _waitingForFreeRoomFromConfig = false;

        // Active track cover tracking (prevents stale album art across track switches)
        private int _lastCoverRequestedSlot = -1;
        private bool _lastCoverRequestedIsServerList = false;
        private int _lastToastShownNonce = -1;
        private int _lastFadeInNonce = -1;
        private float _lastAbLoopWrapTime = -10f;

        // Creator Event-API edge detection state (prevents redundant event spam)
        private int _lastCreatorTrackNonce = -1;
        private bool _lastCreatorIsPlaying = false;
        private int _lastCreatorMediaType = -1;
        private bool _lastCreatorEventSync = false;
        private int _lastVenueThemeRoom = -2;
        private int _lastVenueThemeBrandingMode = -1;
        private int _lastVenueThemeLayout = -1;
        private int _lastVenueThemeMode = -1;
        private string _lastVenueThemeColorA = "";
        private string _lastVenueThemeColorB = "";
        private string _lastVenueThemeColorSurface = "";
        private int _lastVenueThemeFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
        private int _lastVenueThemeExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
        private string _lastVenueThemeTitle = "";
        private string _lastVenueThemeTicker = "";
        private int _lastPolledBrandDropRoom = -2;
        private int _lastHandledBrandDropRoom = -2;
        private int _lastHandledBrandDropSeq = -1;
        private bool _lastHandledConfigModLoaded = false;
        private int _lastHandledConfigModRevision = -1;
        private int _lastCreatorModRoomId = -2;
        private int _lastCreatorModSeq = -1;
        private bool _lastCreatorModPinValid = false;
        private int _lastCreatorModSpawnProt = VRVideoRules.MOD_TOGGLE_INHERIT;
        private int _lastCreatorModBoothLock = VRVideoRules.MOD_TOGGLE_INHERIT;
        private int _lastCreatorModPanicLock = VRVideoRules.MOD_TOGGLE_INHERIT;
        private int _lastCreatorModGroupMode = VRVideoRules.GROUP_CONTROL_INHERIT;
        private string _lastCreatorModAdminStaff = "";
        private string _lastCreatorModRoomStaff = "";
        private string _lastCreatorModRoomVip = "";
        private string _lastCreatorModRoomBlocked = "";
        private int _lastCreatorRoomBroadcastSeq = 0;
        private string _lastCreatorRoomBroadcastText = "";
        private float _lastRoomPushHighlightUntil = -1.0f;
        private bool _lastCreatorLobbyShutdown = false;
        private string _lastCreatorLobbyShutdownReason = "";
        private bool _localMaintenanceActive = false;
        private string _localMaintenanceMessage = "";
        private bool _lastCreatorMaintenanceActive = false;
        private string _lastCreatorMaintenanceMessage = "";

        // Local per-player Quality/Eco-Mode & Audience Reactions state (NEVER [UdonSynced])
        private int _localQualityMode = VRVideoRules.QUALITY_AUTO;
        private string _activeEffectivePlaybackUrl = "";
        private int _lastReactionRoomId = -2;
        private int _lastHandledReactionSeq = -1;
        private int _lastReactionKind = VRVideoRules.REACTION_NONE;
        private string _lastReactionKindRaw = "";

        // Local Spotify-Connect Two-Way Transport tracking (v2.21.0, NEVER [UdonSynced])
        private int _lastTransportRoomId = -2;
        private int _lastHandledTransportSeq = -1;
        private int _lastHandledTransportSeekSeq = -1;
        private float _lastAppliedTransportVolume = -1f;
        private int _lastAppliedSyncedTransportVolSeq = -1;
        private int _lastAppliedSyncedReactionSeq = -1;

        // Local Show-Design edge detection & Curtain-Bridge state (v2.13.0)
        private int _lastAppliedShowCueSeq = -1;
        private float _lastAppliedShowFadeSeconds = -1f;
        private float _lastAppliedShowLightIntensity = -1f;
        private float _lastAppliedShowLightSpeed = -1f;
        private float _lastAppliedShowBpm = -1f;
        private int _lastAppliedShowFixtureMask = -1;
        private bool _lastAppliedShowBlackout = false;
        private bool _lastAppliedShowCurtain = false;
        private float _lastAppliedShowScreenBrightness = -1f;
        private bool _lastAppliedShowAudioDucking = false;
        private string _lastAppliedShowCountdownTitle = "";
        private double _lastAppliedShowCountdownUntilUnix = -1.0;

        private bool _curtainBridgeActive = false;

        // Preallocated buffers for zero-GC active voter counting
        private VRCPlayerApi[] _playerCache;
        private int[] _activePlayerIdCache;

        private void Start()
        {
            EnsureQueueArrays();
            _wasOwnerBeforeMutate = Networking.IsOwner(gameObject);

            if (!_hasDeserialized && Networking.IsOwner(gameObject))
            {
                _syncedLockMode = defaultLockMode;
                _syncedVisualizerMode = screenManager != null
                    ? VRVideoRules.ClampVisualizerMode(screenManager.defaultVisualizerMode)
                    : 0;
                _syncedStereoMode = screenManager != null
                    ? VRVideoRules.ClampStereoMode(screenManager.defaultStereoMode)
                    : VRVideoRules.STEREO_2D;
                _syncedAspectMode = screenManager != null
                    ? VRVideoRules.ClampAspectMode(screenManager.defaultAspectMode)
                    : VRVideoRules.ASPECT_AUTO;
                _syncedAmbilightPreset = ambilightDriver != null
                    ? VRVideoRules.ClampAmbilightPreset(ambilightDriver.defaultPreset)
                    : ((screenManager != null && screenManager.ambilightDriver != null)
                        ? VRVideoRules.ClampAmbilightPreset(screenManager.ambilightDriver.defaultPreset)
                        : VRVideoRules.AMBILIGHT_SUBTLE);

                if (_syncedRemoteRoom < 0 &&
                    autoActivateRemoteRoomOnStart &&
                    remoteClient != null &&
                    remoteClient.enableRemoteService &&
                    remoteClient.HasBakedRoomSlots())
                {
                    if (remoteClient.remoteConfigLoaded)
                    {
                        AssignFreeRemoteRoomAsOwner();
                    }
                    else
                    {
                        _waitingForFreeRoomFromConfig = true;
                        SendCustomEventDelayedSeconds(nameof(_FallbackPickRandomRoom), 8.0f);
                    }
                }
            }

            if (Networking.IsOwner(gameObject) &&
                autoPlayFirstLocalItem &&
                !IsLobbyShutdownActive() &&
                localPlaylistUrls != null &&
                localPlaylistUrls.Length > 0 &&
                localPlaylistUrls[0] != null &&
                !string.IsNullOrEmpty(localPlaylistUrls[0].Get()))
            {
                string title = (localPlaylistTitles != null && localPlaylistTitles.Length > 0)
                    ? localPlaylistTitles[0]
                    : "Track 1";
                int mType = (localPlaylistMediaTypes != null && localPlaylistMediaTypes.Length > 0)
                    ? localPlaylistMediaTypes[0]
                    : VRVideoRules.MEDIA_VIDEO;
                PlayDirectUrlInternal(localPlaylistUrls[0], title, mType, VRVideoRules.BACKEND_AUTO, 0, GetLocalPlayerId());
                ApplyVisualizerModeLocally();
                ApplyDisplayModesLocally();
                ApplyIdleBrandingLocally();
            }
            else
            {
                ApplyVisualizerModeLocally();
                ApplyDisplayModesLocally();
                ApplyRemoteRoomLocally();
                ApplyIdleBrandingLocally();
                ApplyShowDesignLocally();
                EvaluateLobbyShutdownAndModerationEvents(false);
                NotifyUiStateChanged();
            }
        }

        private void Update()
        {
            if (_activePlayer != null && _isReady)
            {
                float duration = GetDuration();
                float current = GetCurrentTime();
                float progress = (duration > 0.01f && !float.IsInfinity(duration))
                    ? Mathf.Clamp01(current / duration)
                    : 0f;

                if (screenManager != null)
                {
                    bool effectiveAudioOnly = _localQualityMode == VRVideoRules.QUALITY_AUDIO_ONLY ||
                        _syncedMediaType == VRVideoRules.MEDIA_AUDIO;
                    screenManager.SetPlaybackVisualState(
                        _activeBackend,
                        !_syncedPaused,
                        effectiveAudioOnly,
                        progress);
                }

                if (!_syncedPaused)
                {
                    bool isLive = _syncedMediaType == VRVideoRules.MEDIA_LIVE || float.IsInfinity(duration);
                    if (VRVideoRules.EvaluateAbLoop(current, _syncedAbLoopStart, _syncedAbLoopEnd, isLive) &&
                        (Time.time - _lastAbLoopWrapTime) >= 0.35f)
                    {
                        _lastAbLoopWrapTime = Time.time;
                        if (Networking.IsOwner(gameObject))
                        {
                            SeekSecondsInternal(_syncedAbLoopStart);
                        }
                        else
                        {
                            _activePlayer.SetTime(_syncedAbLoopStart);
                        }
                    }
                }

                if (!_syncedPaused && Time.time >= _nextSyncCheckTime)
                {
                    _nextSyncCheckTime = Time.time + GetSyncInterval();
                    TryAlignEventSyncAsOwner(false);
                    EnforceTimeSync(false);
                }

                if (!_syncedPaused &&
                    _syncedAutoSkipSponsors &&
                    _activeSkipCount > 0 &&
                    Networking.IsOwner(gameObject) &&
                    Time.time >= _nextSponsorCheckTime)
                {
                    _nextSponsorCheckTime = Time.time + 0.5f;
                    CheckSponsorAutoSkip(current, duration);
                }
            }
        }

        // ---- Public Control API (Called by In-World UI or World Scripts) ----

        public bool CanLocalPlayerControl()
        {
            if (IsLobbyShutdownActive()) return false;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return true;
            string localName = local.displayName;
            if (IsRemoteUserBlocked(localName)) return false;
            if (grantProviderStaffControl && IsRemoteProviderStaff(localName)) return true;

            bool effectiveMaster = local.isMaster && GetEffectiveMasterFallbackAllowed(true);
            bool isLead = local.isInstanceOwner || effectiveMaster || IsRemoteLeadStaff(localName);
            int groupMode = GetEffectiveGroupControlMode();
            if (groupMode == VRVideoRules.GROUP_CONTROL_LEAD_ONLY)
            {
                return isLead;
            }
            if (groupMode == VRVideoRules.GROUP_CONTROL_STAFF_ONLY)
            {
                return isLead || IsRemoteStaff(localName) || IsLinkedModerationStaff();
            }

            if (grantProviderStaffControl && IsRemoteStaff(localName)) return true;
            if (!isLead && IsLinkedModerationMediaBlocked()) return false;
            if (IsLinkedModerationMediaGranted()) return true;
            if (moderationManager != null && !IsLinkedModerationBoothUnlocked()) return false;
            if (groupMode == VRVideoRules.GROUP_CONTROL_OPEN) return true;
            return VRVideoRules.CanControl(_syncedLockMode, effectiveMaster, local.isInstanceOwner);
        }

        public bool CanLocalPlayerModerate()
        {
            if (IsLobbyShutdownActive()) return false;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return true;
            string localName = local.displayName;
            if (IsRemoteUserBlocked(localName)) return false;
            if (grantProviderStaffControl && IsRemoteProviderStaff(localName)) return true;

            bool effectiveMaster = local.isMaster && GetEffectiveMasterFallbackAllowed(true);
            if (local.isInstanceOwner || effectiveMaster || IsRemoteLeadStaff(localName)) return true;
            if (GetEffectiveGroupControlMode() == VRVideoRules.GROUP_CONTROL_LEAD_ONLY) return false;
            if (grantProviderStaffControl && IsRemoteStaff(localName)) return true;
            if (IsLinkedModerationStaff()) return true;
            return false;
        }

        public bool CanLocalPlayerSubmit()
        {
            if (IsLobbyShutdownActive()) return false;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return true;
            if (IsRemoteUserBlocked(local.displayName)) return false;
            if (CanLocalPlayerControl()) return true;
            bool effectiveMaster = local.isMaster && GetEffectiveMasterFallbackAllowed(true);
            return VRVideoRules.CanSubmitPending(_syncedLockMode, effectiveMaster, local.isInstanceOwner);
        }

        private bool ShouldRouteToApprovalQueue()
        {
            if (IsLobbyShutdownActive()) return false;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return false;
            if (IsRemoteUserBlocked(local.displayName)) return false;
            if (CanLocalPlayerControl()) return false;
            bool effectiveMaster = local.isMaster && GetEffectiveMasterFallbackAllowed(true);
            return VRVideoRules.CanSubmitPending(_syncedLockMode, effectiveMaster, local.isInstanceOwner);
        }

        // ---- Public Option C Remote Moderation, Group Control & Lobby Kill-Switch API (v2.8.0) ----

        public bool IsRemoteLeadStaff(string displayName)
        {
            if (string.IsNullOrEmpty(displayName) || remoteClient == null || !remoteClient.remoteModerationLoaded)
            {
                return false;
            }
            return VRVideoRules.MatchesIdentityTokenList(
                displayName,
                remoteClient.remoteLeadStaffTokens,
                remoteClient.remoteModerationHashMode,
                remoteClient.remoteModerationHashSalt);
        }

        private bool IsRemoteProviderStaff(string displayName)
        {
            if (string.IsNullOrEmpty(displayName)) return false;
            if (IsRemoteLeadStaff(displayName)) return true;
            if (remoteClient != null && remoteClient.remoteModerationLoaded &&
                VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.remoteStaffTokens,
                    remoteClient.remoteModerationHashMode,
                    remoteClient.remoteModerationHashSalt))
            {
                return true;
            }
            return MatchesRoomAdminStaff(displayName);
        }

        public bool IsRemoteStaff(string displayName)
        {
            if (string.IsNullOrEmpty(displayName)) return false;
            if (IsRemoteProviderStaff(displayName)) return true;
            return MatchesRoomVerifiedStaff(displayName);
        }

        public bool IsRemoteVipAutoApprove(string displayName)
        {
            if (string.IsNullOrEmpty(displayName)) return false;
            if (remoteClient != null && remoteClient.remoteModerationLoaded &&
                VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.remoteVipTokens,
                    remoteClient.remoteModerationHashMode,
                    remoteClient.remoteModerationHashSalt))
            {
                return true;
            }
            return MatchesRoomVerifiedVip(displayName);
        }

        public bool IsRemoteUserBlocked(string displayName)
        {
            if (string.IsNullOrEmpty(displayName)) return false;
            if (remoteClient != null && remoteClient.remoteModerationLoaded &&
                VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.remoteBlockedUsers,
                    remoteClient.remoteModerationHashMode,
                    remoteClient.remoteModerationHashSalt))
            {
                return true;
            }
            return MatchesRoomVerifiedBlocked(displayName);
        }

        public int GetVerifiedRoomSpawnProtectionOverride()
        {
            if (_syncedRemoteRoom < 0) return VRVideoRules.MOD_TOGGLE_INHERIT;
            if (HasLiveRoomStateForActiveRoom())
            {
                return IsRoomModerationPinValid()
                    ? remoteClient.roomSpawnProtectionOverride
                    : VRVideoRules.MOD_TOGGLE_INHERIT;
            }
            return _syncedRoomModPinValid ? _syncedRoomSpawnProtection : VRVideoRules.MOD_TOGGLE_INHERIT;
        }

        public int GetVerifiedRoomControlBoothLockOverride()
        {
            if (_syncedRemoteRoom < 0) return VRVideoRules.MOD_TOGGLE_INHERIT;
            if (HasLiveRoomStateForActiveRoom())
            {
                return IsRoomModerationPinValid()
                    ? remoteClient.roomControlBoothLockOverride
                    : VRVideoRules.MOD_TOGGLE_INHERIT;
            }
            return _syncedRoomModPinValid ? _syncedRoomControlBoothLock : VRVideoRules.MOD_TOGGLE_INHERIT;
        }

        public int GetVerifiedRoomPanicLockdownOverride()
        {
            if (_syncedRemoteRoom < 0) return VRVideoRules.MOD_TOGGLE_INHERIT;
            if (HasLiveRoomStateForActiveRoom())
            {
                return IsRoomModerationPinValid()
                    ? remoteClient.roomPanicLockdownOverride
                    : VRVideoRules.MOD_TOGGLE_INHERIT;
            }
            return _syncedRoomModPinValid ? _syncedRoomPanicLockdown : VRVideoRules.MOD_TOGGLE_INHERIT;
        }

        public bool GetEffectiveSpawnProtectionDefault(bool localFallback)
        {
            bool configLoaded = remoteClient != null && remoteClient.remoteModerationLoaded;
            bool configVal = configLoaded ? remoteClient.remotePolicySpawnProtectionDefault : localFallback;
            return VRVideoRules.ResolveEffectivePolicyBool(
                GetVerifiedRoomSpawnProtectionOverride(),
                configLoaded,
                configVal,
                localFallback);
        }

        public bool GetEffectiveControlBoothStaffOnly(bool localFallback)
        {
            bool configLoaded = remoteClient != null && remoteClient.remoteModerationLoaded;
            bool configVal = configLoaded ? remoteClient.remotePolicyControlBoothStaffOnly : localFallback;
            return VRVideoRules.ResolveEffectivePolicyBool(
                GetVerifiedRoomControlBoothLockOverride(),
                configLoaded,
                configVal,
                localFallback);
        }

        public bool GetEffectiveSpawnProtection(bool localFallback)
        {
            return GetEffectiveSpawnProtectionDefault(localFallback);
        }

        public bool GetEffectiveControlBoothLock(bool localFallback)
        {
            return GetEffectiveControlBoothStaffOnly(localFallback);
        }

        public bool GetEffectivePanicLockdown(bool localFallback)
        {
            int ov = GetVerifiedRoomPanicLockdownOverride();
            if (ov == VRVideoRules.MOD_TOGGLE_ON) return true;
            if (ov == VRVideoRules.MOD_TOGGLE_OFF) return false;
            return localFallback;
        }

        public bool GetEffectiveMasterFallbackAllowed(bool localFallback)
        {
            if (remoteClient != null && remoteClient.remoteModerationLoaded)
            {
                return remoteClient.remotePolicyMasterFallbackAllowed;
            }
            return localFallback;
        }

        public bool GetEffectiveAllowLocalPinUnlock(bool localFallback)
        {
            if (remoteClient != null && remoteClient.remoteModerationLoaded)
            {
                return remoteClient.remotePolicyAllowLocalPinUnlock;
            }
            return localFallback;
        }

        public int GetEffectiveGroupControlMode()
        {
            if (_syncedRemoteRoom < 0) return VRVideoRules.GROUP_CONTROL_INHERIT;
            if (HasLiveRoomStateForActiveRoom())
            {
                return IsRoomModerationPinValid()
                    ? remoteClient.roomGroupControlMode
                    : VRVideoRules.GROUP_CONTROL_INHERIT;
            }
            return _syncedRoomModPinValid ? _syncedRoomGroupControlMode : VRVideoRules.GROUP_CONTROL_INHERIT;
        }

        public int GetVerifiedRoomBroadcastSeq()
        {
            if (_syncedRemoteRoom < 0) return 0;
            if (HasLiveRoomStateForActiveRoom())
            {
                return IsRoomModerationPinValid() ? remoteClient.roomBroadcastSeq : 0;
            }
            return _syncedRoomModPinValid ? _syncedRoomBroadcastSeq : 0;
        }

        public string GetVerifiedRoomBroadcastText()
        {
            if (_syncedRemoteRoom < 0) return "";
            if (HasLiveRoomStateForActiveRoom())
            {
                return (IsRoomModerationPinValid() && remoteClient.roomBroadcastText != null)
                    ? remoteClient.roomBroadcastText
                    : "";
            }
            return (_syncedRoomModPinValid && _syncedRoomBroadcastText != null) ? _syncedRoomBroadcastText : "";
        }

        public bool IsRecentRoomPushActive()
        {
            return _lastCreatorRoomBroadcastSeq > 0 &&
                !string.IsNullOrEmpty(_lastCreatorRoomBroadcastText) &&
                Time.time <= _lastRoomPushHighlightUntil;
        }

        public string GetRecentRoomPushText()
        {
            return IsRecentRoomPushActive() ? _lastCreatorRoomBroadcastText : "";
        }

        public bool IsLobbyShutdownActive()
        {
            if (remoteClient != null && remoteClient.remoteModerationLoaded && remoteClient.remotePolicyWorldShutdown)
            {
                return true;
            }
            if (_syncedRemoteRoom >= 0)
            {
                if (HasLiveRoomStateForActiveRoom())
                {
                    if (remoteClient.roomShutdown) return true;
                }
                else if (_syncedRoomShutdown)
                {
                    return true;
                }
            }
            return false;
        }

        public string GetLobbyShutdownReason()
        {
            if (_syncedRemoteRoom >= 0)
            {
                if (HasLiveRoomStateForActiveRoom() && remoteClient.roomShutdown)
                {
                    return !string.IsNullOrEmpty(remoteClient.roomShutdownReason)
                        ? remoteClient.roomShutdownReason
                        : "Lobby closed by world creator.";
                }
                if (!HasLiveRoomStateForActiveRoom() && _syncedRoomShutdown)
                {
                    return !string.IsNullOrEmpty(_syncedRoomShutdownReason)
                        ? _syncedRoomShutdownReason
                        : "Lobby closed by world creator.";
                }
            }
            if (remoteClient != null && remoteClient.remoteModerationLoaded && remoteClient.remotePolicyWorldShutdown)
            {
                return !string.IsNullOrEmpty(remoteClient.remoteShutdownMessage)
                    ? remoteClient.remoteShutdownMessage
                    : "World moderation lockdown active.";
            }
            return "";
        }

        public bool IsMaintenanceActive()
        {
            if (Networking.IsOwner(gameObject))
            {
                return _syncedMaintenanceActive;
            }
            return _localMaintenanceActive || _syncedMaintenanceActive;
        }

        public string GetMaintenanceMessage()
        {
            if (!IsMaintenanceActive())
            {
                return "";
            }
            if (Networking.IsOwner(gameObject))
            {
                if (!string.IsNullOrEmpty(_syncedMaintenanceMessage))
                {
                    return _syncedMaintenanceMessage;
                }
            }
            else if (!string.IsNullOrEmpty(_localMaintenanceMessage))
            {
                return _localMaintenanceMessage;
            }
            else if (!string.IsNullOrEmpty(_syncedMaintenanceMessage))
            {
                return _syncedMaintenanceMessage;
            }

            if (remoteClient != null && remoteClient.remoteMaintenanceActive && !string.IsNullOrEmpty(remoteClient.remoteMaintenanceMessage))
            {
                return remoteClient.remoteMaintenanceMessage;
            }
            return "";
        }

        public void PlayDirectUrl(VRCUrl url)
        {
            if (url == null || string.IsNullOrEmpty(url.Get())) return;
            string raw = url.Get();
            int detected = VRVideoRules.DetectMediaType(raw, VRVideoRules.MEDIA_VIDEO, GetAudioExtensions());

            if (ShouldRouteToApprovalQueue())
            {
                SubmitPendingInternal(url, -1, -1, raw, detected);
                return;
            }
            if (!CanLocalPlayerControl()) return;

            // Always reset to BACKEND_AUTO on new track so audio-only URLs route cleanly
            PlayDirectUrlInternal(url, raw, detected, VRVideoRules.BACKEND_AUTO, -1, GetLocalPlayerId());
        }

        public void PlayLocalPlaylistIndex(int index)
        {
            if (localPlaylistUrls == null) return;
            if (index < 0 || index >= localPlaylistUrls.Length) return;
            VRCUrl url = localPlaylistUrls[index];
            if (url == null || string.IsNullOrEmpty(url.Get())) return;

            string title = (localPlaylistTitles != null && index < localPlaylistTitles.Length && !string.IsNullOrEmpty(localPlaylistTitles[index]))
                ? localPlaylistTitles[index]
                : ("Track " + (index + 1).ToString());
            int mType = (localPlaylistMediaTypes != null && index < localPlaylistMediaTypes.Length)
                ? localPlaylistMediaTypes[index]
                : VRVideoRules.DetectMediaType(url.Get(), VRVideoRules.MEDIA_VIDEO, GetAudioExtensions());

            if (ShouldRouteToApprovalQueue())
            {
                SubmitPendingInternal(url, -1, -1, title, mType);
                return;
            }
            if (!CanLocalPlayerControl()) return;

            PlayDirectUrlInternal(url, title, mType, VRVideoRules.BACKEND_AUTO, index, GetLocalPlayerId());
        }

        public void PlayRemoteSlot(int slotIndex)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SLOTS) return;

            if (ShouldRouteToApprovalQueue())
            {
                string title = "Slot " + slotIndex.ToString();
                int mType = VRVideoRules.MEDIA_VIDEO;
                int trackIdx = remoteClient.FindTrackIndexBySlot(slotIndex);
                if (trackIdx >= 0)
                {
                    title = remoteClient.trackTitles[trackIdx];
                    mType = remoteClient.trackMediaTypes[trackIdx];
                }
                SubmitPendingInternal(VRCUrl.Empty, slotIndex, -1, title, mType);
                return;
            }
            if (!CanLocalPlayerControl()) return;

            PlayRemoteSlotInternal(slotIndex, GetLocalPlayerId());
        }

        public void PlayServerListSlot(int slotIndex, string title, int mediaType, int preferredBackend)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS) return;

            if (ShouldRouteToApprovalQueue())
            {
                string safeTitle = string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title;
                SubmitPendingInternal(VRCUrl.Empty, -1, slotIndex, safeTitle, mediaType);
                return;
            }
            if (!CanLocalPlayerControl()) return;

            PlayServerListSlotInternal(slotIndex, title, mediaType, preferredBackend, GetLocalPlayerId());
        }

        public void PlayRoomSlot(int roomId, int roomSlot, string title, int mediaType, int preferredBackend)
        {
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            PlayRoomSlotInternal(roomId, roomSlot, -1, title, mediaType, preferredBackend, GetLocalPlayerId());
        }

        public void EnqueueServerListSlot(int slotIndex, string title, int mediaType, int preferredBackend)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS) return;

            if (ShouldRouteToApprovalQueue())
            {
                string safeTitle = string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title;
                SubmitPendingInternal(VRCUrl.Empty, -1, slotIndex, safeTitle, mediaType);
                return;
            }
            if (!CanLocalPlayerControl()) return;
            EnqueueServerListSlotInternal(slotIndex, title, mediaType, preferredBackend, GetLocalPlayerId());
        }

        public void EnqueueDirectUrl(VRCUrl url)
        {
            if (url == null || string.IsNullOrEmpty(url.Get())) return;
            string raw = url.Get();
            int mType = VRVideoRules.DetectMediaType(raw, VRVideoRules.MEDIA_VIDEO, GetAudioExtensions());

            if (ShouldRouteToApprovalQueue())
            {
                SubmitPendingInternal(url, -1, -1, raw, mType);
                return;
            }
            if (!CanLocalPlayerControl()) return;
            EnqueueDirectUrlInternal(url, raw, mType, GetLocalPlayerId());
        }

        public void EnqueueRemoteSlot(int slotIndex)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SLOTS) return;

            if (ShouldRouteToApprovalQueue())
            {
                string title = "Slot " + slotIndex.ToString();
                int mType = VRVideoRules.MEDIA_VIDEO;
                int trackIdx = remoteClient.FindTrackIndexBySlot(slotIndex);
                if (trackIdx >= 0)
                {
                    title = remoteClient.trackTitles[trackIdx];
                    mType = remoteClient.trackMediaTypes[trackIdx];
                }
                SubmitPendingInternal(VRCUrl.Empty, slotIndex, -1, title, mType);
                return;
            }
            if (!CanLocalPlayerControl()) return;
            EnqueueRemoteSlotInternal(slotIndex, GetLocalPlayerId());
        }

        public void EnqueueRoomSlot(int roomId, int roomSlot, string title, int mediaType, int preferredBackend)
        {
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            EnqueueRoomSlotInternal(roomId, roomSlot, -1, title, mediaType, preferredBackend, GetLocalPlayerId());
        }

        public void PlayNextInQueue()
        {
            if (!CanLocalPlayerControl()) return;
            PlayNextInQueueInternal();
        }

        public void ClearQueue()
        {
            if (!CanLocalPlayerControl()) return;
            EnsureQueueArrays();
            TakeOwnership();
            _queueCount = 0;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public void TogglePause()
        {
            if (!CanLocalPlayerControl()) return;
            if (_syncedMediaType == VRVideoRules.MEDIA_LIVE) return;

            _pendingOwnerStartAnchor = false;
            _pendingOwnerStartAnchorNonce = -1;
            TakeOwnership();
            if (_syncedPaused)
            {
                _syncedPaused = false;
                _syncedStartServerTime = Networking.GetServerTimeInSeconds() - (double)_syncedPauseTime;
            }
            else
            {
                _syncedPauseTime = GetCurrentTime();
                _syncedPaused = true;
            }

            _localPaused = _syncedPaused;
            RequestCompactSerialization();
            ApplyPauseStateLocally();
            NotifyUiStateChanged();
        }

        public void SeekNormalized(float normalized01)
        {
            if (!CanLocalPlayerControl()) return;
            float duration = GetDuration();
            if (duration <= 0.01f || float.IsInfinity(duration) || _syncedMediaType == VRVideoRules.MEDIA_LIVE)
            {
                return;
            }

            SeekSeconds(Mathf.Clamp01(normalized01) * duration);
        }

        public void SeekSeconds(float targetSeconds)
        {
            if (!CanLocalPlayerControl()) return;
            _lastAutoSkippedEnd = -1f;
            SeekSecondsInternal(targetSeconds);
        }

        public void ToggleLoop()
        {
            CycleLoopMode();
        }

        public void CycleLoopMode()
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedLoopMode = VRVideoRules.CycleLoopMode(_syncedLoopMode);
            _syncedLoop = (_syncedLoopMode == VRVideoRules.LOOP_SINGLE);
            RequestCompactSerialization();
            ApplyLoopLocally();
            NotifyUiStateChanged();
        }

        public int GetVisualizerMode()
        {
            if (_syncedVisualizerMode >= 0)
            {
                return VRVideoRules.ClampVisualizerMode(_syncedVisualizerMode);
            }

            return screenManager != null
                ? VRVideoRules.ClampVisualizerMode(screenManager.defaultVisualizerMode)
                : 0;
        }

        public void SetVisualizerMode(int mode)
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedVisualizerMode = VRVideoRules.ClampVisualizerMode(mode);
            RequestCompactSerialization();
            ApplyVisualizerModeLocally();
            NotifyUiStateChanged();
        }

        public void CycleVisualizerMode()
        {
            SetVisualizerMode(VRVideoRules.CycleVisualizerMode(GetVisualizerMode()));
        }

        public int GetStereoMode()
        {
            if (_syncedStereoMode >= 0)
            {
                return VRVideoRules.ClampStereoMode(_syncedStereoMode);
            }

            return screenManager != null
                ? VRVideoRules.ClampStereoMode(screenManager.defaultStereoMode)
                : VRVideoRules.STEREO_2D;
        }

        public void SetStereoMode(int mode)
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedStereoMode = VRVideoRules.ClampStereoMode(mode);
            RequestCompactSerialization();
            ApplyDisplayModesLocally();
            NotifyUiStateChanged();
        }

        public void CycleStereoMode()
        {
            SetStereoMode(VRVideoRules.CycleStereoMode(GetStereoMode()));
        }

        public int GetAspectMode()
        {
            if (_syncedAspectMode >= 0)
            {
                return VRVideoRules.ClampAspectMode(_syncedAspectMode);
            }

            return screenManager != null
                ? VRVideoRules.ClampAspectMode(screenManager.defaultAspectMode)
                : VRVideoRules.ASPECT_AUTO;
        }

        public void SetAspectMode(int mode)
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedAspectMode = VRVideoRules.ClampAspectMode(mode);
            RequestCompactSerialization();
            ApplyDisplayModesLocally();
            NotifyUiStateChanged();
        }

        public void CycleAspectMode()
        {
            SetAspectMode(VRVideoRules.CycleAspectMode(GetAspectMode()));
        }

        public int GetAmbilightPreset()
        {
            if (_syncedAmbilightPreset >= 0)
            {
                return VRVideoRules.ClampAmbilightPreset(_syncedAmbilightPreset);
            }

            if (ambilightDriver != null)
            {
                return VRVideoRules.ClampAmbilightPreset(ambilightDriver.defaultPreset);
            }

            if (screenManager != null && screenManager.ambilightDriver != null)
            {
                return VRVideoRules.ClampAmbilightPreset(screenManager.ambilightDriver.defaultPreset);
            }

            return VRVideoRules.AMBILIGHT_SUBTLE;
        }

        public void SetAmbilightPreset(int preset)
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedAmbilightPreset = VRVideoRules.ClampAmbilightPreset(preset);
            RequestCompactSerialization();
            ApplyAmbilightPresetToDrivers();
            NotifyUiStateChanged();
        }

        public void CycleAmbilightPreset()
        {
            SetAmbilightPreset(VRVideoRules.CycleAmbilightPreset(GetAmbilightPreset()));
        }

        public int GetPendingWebRemoteLightshowPreset()
        {
            return _pendingWebRemoteLightshowPreset;
        }

        // ---- Local Per-Player Quality/Eco-Mode & Audience Reactions API (v2.12.0) ----

        public int GetLocalQualityMode()
        {
            return VRVideoRules.ClampQualityMode(_localQualityMode);
        }

        public void SetLocalQualityMode(int mode)
        {
            int clamped = VRVideoRules.ClampQualityMode(mode);
            if (clamped == _localQualityMode)
            {
                return;
            }

            _localQualityMode = clamped;

            if (screenManager != null)
            {
                bool effectiveAudioOnly = _localQualityMode == VRVideoRules.QUALITY_AUDIO_ONLY ||
                    _syncedMediaType == VRVideoRules.MEDIA_AUDIO;
                float duration = GetDuration();
                float current = GetCurrentTime();
                float progress = (duration > 0.01f && !float.IsInfinity(duration))
                    ? Mathf.Clamp01(current / duration)
                    : 0f;
                screenManager.SetPlaybackVisualState(
                    _activeBackend,
                    IsPlaying(),
                    effectiveAudioOnly,
                    progress);
            }

            NotifyUiStateChanged();

            if (_isReady || _isLoading)
            {
                VRCUrl activeUrl = ResolveEffectiveUrl();
                string raw = activeUrl != null ? activeUrl.Get() : "";
                if (VRVideoRules.IsRelayQualityUrl(raw))
                {
                    ReloadLocal();
                }
            }
        }

        public void CycleLocalQualityMode()
        {
            SetLocalQualityMode(VRVideoRules.CycleQualityMode(_localQualityMode));
        }

        public string GetEffectivePlaybackUrl()
        {
            return _activeEffectivePlaybackUrl != null ? _activeEffectivePlaybackUrl : "";
        }

        public int GetLastReactionKind()
        {
            return _lastReactionKind;
        }

        public string GetLastReactionKindRaw()
        {
            return _lastReactionKindRaw != null ? _lastReactionKindRaw : "";
        }

        public void MarkAbLoopPoint()
        {
            if (!CanLocalPlayerControl()) return;
            if (_syncedMediaType == VRVideoRules.MEDIA_LIVE) return;
            float dur = GetDuration();
            if (!_isReady || float.IsInfinity(dur)) return;

            float now = GetCurrentTime();
            if (float.IsNaN(now) || float.IsInfinity(now) || now < 0f) now = 0f;

            TakeOwnership();
            if (_syncedAbLoopStart < 0f)
            {
                _syncedAbLoopStart = now;
                _syncedAbLoopEnd = -1f;
                _statusMessage = "A-B Loop: A set (" + VRVideoRules.FormatTime(now) + ")";
            }
            else if (_syncedAbLoopEnd <= _syncedAbLoopStart + 1.0f)
            {
                if (now > _syncedAbLoopStart + 1.0f)
                {
                    _syncedAbLoopEnd = now;
                    _statusMessage = "A-B Loop: " + VRVideoRules.FormatTime(_syncedAbLoopStart) + " - " + VRVideoRules.FormatTime(_syncedAbLoopEnd);
                }
                else
                {
                    _statusMessage = "A-B Loop: Move past A + 1s to set B";
                }
            }
            else
            {
                _syncedAbLoopStart = -1f;
                _syncedAbLoopEnd = -1f;
                _statusMessage = "A-B Loop cleared";
            }

            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public void ClearAbLoop()
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedAbLoopStart = -1f;
            _syncedAbLoopEnd = -1f;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public void CycleLockMode()
        {
            if (!CanLocalPlayerModerate()) return;

            TakeOwnership();
            _syncedLockMode = (_syncedLockMode + 1) % 4;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public void SetBackendOverride(int backendMode)
        {
            if (!CanLocalPlayerControl()) return;
            _pendingOwnerStartAnchor = false;
            _pendingOwnerStartAnchorNonce = -1;
            TakeOwnership();
            _syncedBackendOverride = backendMode;
            AdvancePlaybackNonce();
            CommitAndApply();
        }

        public void ResyncNow()
        {
            if (_activePlayer != null &&
                _isReady &&
                !_hasPlaybackFailed &&
                !_syncedPaused &&
                _syncedMediaType != VRVideoRules.MEDIA_LIVE)
            {
                float duration = GetDuration();
                if (!float.IsInfinity(duration))
                {
                    _lastQuickResyncTime = Time.realtimeSinceStartup;
                    EnforceTimeSync(true);
                    _statusMessage = "Resynced";
                    NotifyUiStateChanged();
                    return;
                }
            }

            ForceFullReloadLocal();
        }

        public void ReloadLocal()
        {
            if (_activePlayer != null &&
                _isReady &&
                !_hasPlaybackFailed &&
                !_syncedPaused &&
                _syncedMediaType != VRVideoRules.MEDIA_LIVE)
            {
                float duration = GetDuration();
                if (!float.IsInfinity(duration) && (Time.realtimeSinceStartup - _lastQuickResyncTime) >= 4.0f)
                {
                    bool isSingleLoop = (_syncedLoopMode == VRVideoRules.LOOP_SINGLE) || (_syncedLoopMode == VRVideoRules.LOOP_OFF && _syncedLoop);
                    float target = VRVideoRules.ComputeTargetTime(
                        _syncedStartServerTime,
                        Networking.GetServerTimeInSeconds(),
                        _syncedPaused,
                        _syncedPauseTime,
                        duration,
                        isSingleLoop);
                    if (VRVideoRules.ShouldCorrectDriftLoopAware(
                        _activePlayer.GetTime(),
                        target,
                        0.5f,
                        false,
                        isSingleLoop,
                        duration))
                    {
                        ResyncNow();
                        return;
                    }
                }
            }

            ForceFullReloadLocal();
        }

        private void ForceFullReloadLocal()
        {
            _retryCount = 0;
            _autoRecoveryAttempts = 0;
            _liveEofRecoverAttempts = 0;
            _lastFailureWasAccessDenied = false;
            _triedFallbackBackend = false;
            _triedNs8Fallback = false;
            _activeFallbackSlot = -1;
            _activeFallbackIsServerList = false;
            _lastQuickResyncTime = -100f;
            StartLocalLoad();
        }

        public void StopPlayback()
        {
            if (!CanLocalPlayerControl()) return;
            StopPlaybackInternal();
        }

        // ---- Fair Queue Round-Robin API ----

        public void ToggleFairQueue()
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedFairQueueEnabled = !_syncedFairQueueEnabled;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public bool IsFairQueueEnabled()
        {
            return _syncedFairQueueEnabled;
        }

        // ---- Vote-to-Skip API ----

        public void VoteSkip()
        {
            if (IsLobbyShutdownActive()) return;
            if (IsIdleForAutoStart()) return;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return;
            if (IsRemoteUserBlocked(local.displayName)) return;
            EnsureQueueArrays();

            int pid = local.playerId;
            if (HasPlayerVotedSkip(pid)) return;

            TakeOwnership();
            CompactSkipVoters();

            if (_skipVoterCount < VRVideoRules.MAX_QUEUE_SIZE)
            {
                EnsureSkipVoterCapacity(_skipVoterCount + 1);
                _skipVoterIds[_skipVoterCount] = pid;
                _skipVoterCount++;
            }

            int votes = GetSkipVoteCount();
            int needed = GetSkipVotesNeeded();
            if (votes >= needed)
            {
                if (_queueCount > 0)
                {
                    PlayNextInQueueInternal();
                }
                else
                {
                    StopPlaybackInternal();
                }
                return;
            }

            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public bool HasLocalPlayerVotedSkip()
        {
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return false;
            return HasPlayerVotedSkip(local.playerId);
        }

        public int GetSkipVoteCount()
        {
            if (_skipVoterCount <= 0 || _skipVoterIds == null) return 0;
            int safeCount = _skipVoterCount < _skipVoterIds.Length ? _skipVoterCount : _skipVoterIds.Length;
            int activeCount = CollectActivePlayerIds();
            if (activeCount <= 0)
            {
                return safeCount;
            }
            return VRVideoRules.CountActiveVoters(_skipVoterIds, safeCount, _activePlayerIdCache, activeCount);
        }

        public int GetSkipVotesNeeded()
        {
            int activeCount = VRCPlayerApi.GetPlayerCount();
            return VRVideoRules.ComputeSkipVotesNeeded(activeCount, voteSkipRatio);
        }

        // ---- Approval Queue API (LOCK_APPROVAL) ----

        public void ApprovePending(int index)
        {
            if (!CanLocalPlayerModerate()) return;
            EnsureQueueArrays();
            if (index < 0 || index >= _pendingCount) return;

            VRCUrl url = (_pendingUrls != null && index < _pendingUrls.Length) ? _pendingUrls[index] : VRCUrl.Empty;
            int slot = (_pendingSlots != null && index < _pendingSlots.Length) ? _pendingSlots[index] : -1;
            int slSlot = (_pendingServerListSlots != null && index < _pendingServerListSlots.Length) ? _pendingServerListSlots[index] : -1;
            string title = (_pendingTitles != null && index < _pendingTitles.Length) ? _pendingTitles[index] : "";
            int mType = (_pendingMediaTypes != null && index < _pendingMediaTypes.Length) ? _pendingMediaTypes[index] : VRVideoRules.MEDIA_VIDEO;
            int submitterId = (_pendingSubmitterIds != null && index < _pendingSubmitterIds.Length) ? _pendingSubmitterIds[index] : -1;

            TakeOwnership();
            RemovePendingAt(index);

            if (slSlot >= 0)
            {
                EnqueueServerListSlotInternal(slSlot, title, mType, VRVideoRules.BACKEND_AUTO, submitterId);
            }
            else if (slot >= 0)
            {
                EnqueueRemoteSlotInternal(slot, submitterId);
            }
            else if (url != null && !string.IsNullOrEmpty(url.Get()))
            {
                EnqueueDirectUrlInternal(url, title, mType, submitterId);
            }
            else
            {
                RequestCompactSerialization();
                NotifyUiStateChanged();
            }
        }

        public void RejectPending(int index)
        {
            if (!CanLocalPlayerModerate()) return;
            EnsureQueueArrays();
            if (index < 0 || index >= _pendingCount) return;

            TakeOwnership();
            RemovePendingAt(index);
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public int GetPendingCount()
        {
            return _pendingCount;
        }

        public string GetPendingTitle(int index)
        {
            if (index < 0 || index >= _pendingCount || _pendingTitles == null || index >= _pendingTitles.Length)
            {
                return "";
            }
            return _pendingTitles[index];
        }

        public string GetPendingSubmitter(int index)
        {
            if (index < 0 || index >= _pendingCount || _pendingSubmitters == null || index >= _pendingSubmitters.Length)
            {
                return "";
            }
            return _pendingSubmitters[index];
        }

        // ---- Web-Remote Room API ----

        private int GetAvailableRemoteRoomCount()
        {
            if (remoteClient == null || remoteClient.roomStateUrls == null || remoteClient.roomStateUrls.Length <= 0)
            {
                return 0;
            }
            if (remoteClient.remoteConfigLoaded && remoteClient.remoteRoomsCount <= 0)
            {
                return 0;
            }
            int maxRooms = remoteClient.remoteRoomsCount > 0
                ? remoteClient.remoteRoomsCount
                : VRVideoRules.MAX_ROOMS;
            if (maxRooms > VRVideoRules.MAX_ROOMS) maxRooms = VRVideoRules.MAX_ROOMS;
            if (remoteClient.roomStateUrls.Length < maxRooms)
            {
                maxRooms = remoteClient.roomStateUrls.Length;
            }
            return maxRooms;
        }

        private void AssignFreeRemoteRoomAsOwner()
        {
            if (!Networking.IsOwner(gameObject) || remoteClient == null) return;
            int maxRooms = GetAvailableRemoteRoomCount();
            if (maxRooms <= 0) return;

            int picked = VRVideoRules.PickSuggestedFreeRoom(
                remoteClient.remoteSuggestedFreeRooms,
                maxRooms,
                UnityEngine.Random.Range(0, 100000));
            if (picked < 0) return;

            _syncedRemoteRoom = picked;
            _syncedRoomProcessedRevision = -1;
            _syncedRoomProcessedSeq = -1;
            _syncedRoomProcessedDisplaySeq = -1;
            _lastTransportRoomId = picked;
            _lastHandledTransportSeq = -1;
            _lastHandledTransportSeekSeq = -1;
            _lastAppliedTransportVolume = -1f;
            _syncedRemoteTransportVolume = -1f;
            _pendingWebRemoteLightshowPreset = -1;
            _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;
            _syncedRoomBrandingVersion = "";
            _syncedRoomBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
            _syncedVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
            _syncedBrandColorAHex = "";
            _syncedBrandColorBHex = "";
            _syncedBrandColorSurfaceHex = "";
            _syncedBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
            _syncedBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
            _syncedBrandDropSeq = 0;
            _lastPolledBrandDropRoom = -2;
            _lastHandledBrandDropRoom = -2;
            _lastHandledBrandDropSeq = -1;
            _syncedEventTitle = "";
            _syncedEventTicker = "";
            ResetSyncedRoomModerationState();
            RequestCompactSerialization();
            ApplyRemoteRoomLocally();
            NotifyUiStateChanged();
        }

        public void _FallbackPickRandomRoom()
        {
            if (_waitingForFreeRoomFromConfig && _syncedRemoteRoom < 0 && Networking.IsOwner(gameObject))
            {
                _waitingForFreeRoomFromConfig = false;
                AssignFreeRemoteRoomAsOwner();
            }
        }

        public void AssignNewFreeRemoteRoom()
        {
            if (IsLobbyShutdownActive()) return;
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            int maxRooms = GetAvailableRemoteRoomCount();
            if (maxRooms <= 0) return;

            _waitingForFreeRoomFromConfig = false;
            TakeOwnership();

            int current = _syncedRemoteRoom;
            int seed = UnityEngine.Random.Range(0, 100000);
            int picked = VRVideoRules.PickSuggestedFreeRoom(remoteClient.remoteSuggestedFreeRooms, maxRooms, seed);

            if (maxRooms > 1 && picked == current)
            {
                int[] suggested = remoteClient.remoteSuggestedFreeRooms;
                bool foundDifferent = false;
                if (suggested != null && suggested.Length > 1)
                {
                    int start = seed % suggested.Length;
                    for (int i = 1; i < suggested.Length; i++)
                    {
                        int candidate = suggested[(start + i) % suggested.Length];
                        if (candidate >= 0 && candidate < maxRooms && candidate != current)
                        {
                            picked = candidate;
                            foundDifferent = true;
                            break;
                        }
                    }
                }
                if (!foundDifferent)
                {
                    int alt = UnityEngine.Random.Range(0, maxRooms);
                    if (alt == current)
                    {
                        alt = (current + 1) % maxRooms;
                    }
                    picked = alt;
                }
            }

            if (picked >= 0)
            {
                SetRemoteRoom(picked);
                remoteClient.FetchConfig();
            }
        }

        public void SetRemoteRoom(int roomId)
        {
            if (IsLobbyShutdownActive()) return;
            if (!CanLocalPlayerControl()) return;
            int maxRooms = GetAvailableRemoteRoomCount();

            if (roomId < 0 || roomId >= maxRooms)
            {
                roomId = -1;
            }

            _waitingForFreeRoomFromConfig = false;
            TakeOwnership();
            _syncedRemoteRoom = roomId;
            _syncedRoomProcessedRevision = -1;
            _syncedRoomProcessedSeq = -1;
            _syncedRoomProcessedDisplaySeq = -1;
            _lastTransportRoomId = roomId;
            _lastHandledTransportSeq = -1;
            _lastHandledTransportSeekSeq = -1;
            _lastAppliedTransportVolume = -1f;
            _syncedRemoteTransportVolume = -1f;
            _pendingWebRemoteLightshowPreset = -1;
            _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;
            _syncedRoomBrandingVersion = "";
            _syncedRoomBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
            _syncedVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
            _syncedBrandColorAHex = "";
            _syncedBrandColorBHex = "";
            _syncedBrandColorSurfaceHex = "";
            _syncedBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
            _syncedBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
            _syncedBrandDropSeq = 0;
            _lastPolledBrandDropRoom = -2;
            _lastHandledBrandDropRoom = -2;
            _lastHandledBrandDropSeq = -1;
            _syncedEventTitle = "";
            _syncedEventTicker = "";
            ResetSyncedRoomModerationState();
            RequestCompactSerialization();
            ApplyRemoteRoomLocally();
            NotifyUiStateChanged();
        }

        public int GetRemoteRoom()
        {
            return _syncedRemoteRoom;
        }

        public int GetRoomBrandingMode()
        {
            return _syncedRoomBrandingMode;
        }

        public string GetRoomBrandingVersion()
        {
            return _syncedRoomBrandingVersion != null ? _syncedRoomBrandingVersion : "";
        }

        public int GetRoomBrandingLayout()
        {
            if (_syncedRemoteRoom >= 0 && _syncedRoomBrandingMode == VRVideoRules.BRANDING_NONE)
            {
                return VRVideoRules.BRANDING_LAYOUT_SINGLE;
            }
            if (_syncedRemoteRoom >= 0 && _syncedRoomBrandingMode == VRVideoRules.BRANDING_CUSTOM)
            {
                return _syncedRoomBrandingLayout;
            }
            return remoteClient != null && remoteClient.remoteConfigLoaded
                ? remoteClient.remoteIdleBrandingLayout
                : VRVideoRules.BRANDING_LAYOUT_SINGLE;
        }

        public int GetVenueMode()
        {
            if (_syncedRemoteRoom >= 0 && _syncedVenueMode != VRVideoRules.VENUE_MODE_DEFAULT)
            {
                return VRVideoRules.ClampVenueMode(_syncedVenueMode);
            }
            return remoteClient != null
                ? VRVideoRules.ClampVenueMode(remoteClient.remoteDefaultVenueMode)
                : VRVideoRules.VENUE_MODE_DEFAULT;
        }

        public string GetBrandColorAHex()
        {
            if (_syncedRemoteRoom >= 0 && !string.IsNullOrEmpty(_syncedBrandColorAHex))
            {
                return _syncedBrandColorAHex;
            }
            return remoteClient != null && remoteClient.remoteDefaultBrandColorA != null
                ? remoteClient.remoteDefaultBrandColorA
                : "";
        }

        public string GetBrandColorBHex()
        {
            if (_syncedRemoteRoom >= 0 && !string.IsNullOrEmpty(_syncedBrandColorBHex))
            {
                return _syncedBrandColorBHex;
            }
            return remoteClient != null && remoteClient.remoteDefaultBrandColorB != null
                ? remoteClient.remoteDefaultBrandColorB
                : "";
        }

        public string GetBrandColorSurfaceHex()
        {
            if (_syncedRemoteRoom >= 0 && !string.IsNullOrEmpty(_syncedBrandColorSurfaceHex))
            {
                return _syncedBrandColorSurfaceHex;
            }
            return remoteClient != null && remoteClient.remoteDefaultBrandColorSurface != null
                ? remoteClient.remoteDefaultBrandColorSurface
                : "";
        }

        public int GetBrandingFxPacked()
        {
            if (_syncedRemoteRoom >= 0 && _syncedBrandingFxPacked != VRVideoRules.BRANDING_FX_DEFAULT)
            {
                return VRVideoRules.SanitizeBrandingFxPacked(_syncedBrandingFxPacked);
            }
            return remoteClient != null && remoteClient.remoteConfigLoaded
                ? VRVideoRules.SanitizeBrandingFxPacked(remoteClient.remoteDefaultBrandingFxPacked)
                : VRVideoRules.BRANDING_FX_DEFAULT;
        }

        public int GetBrandingExtrasPacked()
        {
            if (_syncedRemoteRoom >= 0 && _syncedBrandingExtrasPacked != VRVideoRules.BRANDING_EXTRAS_DEFAULT)
            {
                return VRVideoRules.SanitizeBrandingExtrasPacked(_syncedBrandingExtrasPacked);
            }
            return remoteClient != null && remoteClient.remoteConfigLoaded
                ? VRVideoRules.SanitizeBrandingExtrasPacked(remoteClient.remoteDefaultBrandingExtrasPacked)
                : VRVideoRules.BRANDING_EXTRAS_DEFAULT;
        }

        public int GetBrandDropSeq()
        {
            return _syncedBrandDropSeq;
        }

        public string GetEventTitle()
        {
            if (_syncedRemoteRoom >= 0 && !string.IsNullOrEmpty(_syncedEventTitle))
            {
                return _syncedEventTitle;
            }
            return remoteClient != null && remoteClient.remoteDefaultEventTitle != null
                ? remoteClient.remoteDefaultEventTitle
                : "";
        }

        public string GetEventTicker()
        {
            if (_syncedRemoteRoom >= 0 && !string.IsNullOrEmpty(_syncedEventTicker))
            {
                return _syncedEventTicker;
            }
            return remoteClient != null && remoteClient.remoteDefaultEventTicker != null
                ? remoteClient.remoteDefaultEventTicker
                : "";
        }

        public Texture2D GetCurrentIdleBrandingTexture()
        {
            return remoteClient != null ? remoteClient.GetCurrentIdleBrandingTexture() : null;
        }

        public void CycleRemoteRoom()
        {
            if (IsLobbyShutdownActive()) return;
            if (!CanLocalPlayerControl()) return;
            int maxRooms = GetAvailableRemoteRoomCount();
            if (maxRooms <= 0)
            {
                SetRemoteRoom(-1);
                return;
            }

            int next = _syncedRemoteRoom + 1;
            if (next >= maxRooms) next = -1;
            SetRemoteRoom(next);
        }

        public void _PollRemoteRoom()
        {
            _roomPollScheduled = false;
            if (_syncedRemoteRoom < 0 || remoteClient == null || !remoteClient.enableRemoteService) return;
            if (!Networking.IsOwner(gameObject)) return;

            remoteClient.RequestRoomState(_syncedRemoteRoom);
            EnsureRoomPollScheduled();
            EnsureRoomV2ImagePollScheduled(false);
        }

        public void _PollRemoteRoomV2Image()
        {
            _roomV2ImagePollScheduled = false;
            if (_syncedRemoteRoom < 0 || remoteClient == null || !remoteClient.enableRemoteService) return;
            if (!Networking.IsOwner(gameObject)) return;
            if (!remoteClient.IsV2ImageStreamEnabled()) return;

            if (!remoteClient.HasHigherPriorityImagePending())
            {
                remoteClient.RequestRoomV2ImageStream(_syncedRemoteRoom);
            }
            EnsureRoomV2ImagePollScheduled(false);
        }

        // ---- In-World Room PIN Lock API (Master / Instance Owner Only; PIN Never Leaves VRChat) ----

        public void ToggleWorldPinLock()
        {
            if (!CanLocalPlayerModerate()) return;
            TakeOwnership();
            if (_syncedWorldPinEnabled)
            {
                _syncedWorldPinEnabled = false;
                _syncedWorldPin = "";
            }
            else
            {
                _syncedWorldPinEnabled = true;
                _syncedWorldPin = UnityEngine.Random.Range(1000, 10000).ToString();
            }
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public void RegenerateWorldPin()
        {
            if (!CanLocalPlayerModerate()) return;
            TakeOwnership();
            _syncedWorldPinEnabled = true;
            _syncedWorldPin = UnityEngine.Random.Range(1000, 10000).ToString();
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public bool IsWorldPinEnabled()
        {
            return _syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin);
        }

        public string GetWorldPinDisplay()
        {
            if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin))
            {
                return _syncedWorldPin;
            }
            return "OFF";
        }

        // ---- Chapters & SponsorBlock API ----

        public string GetCurrentChapterTitle()
        {
            if (_activeChapterCount <= 0 || _activeChapterTimes == null || _activeChapterTitles == null)
            {
                return "";
            }
            int idx = VRVideoRules.FindChapterIndex(_activeChapterTimes, _activeChapterCount, GetCurrentTime());
            if (idx < 0 || idx >= _activeChapterTitles.Length)
            {
                return "";
            }
            return _activeChapterTitles[idx];
        }

        public int GetChapterCount()
        {
            return _activeChapterCount;
        }

        public void NextChapter()
        {
            if (!CanLocalPlayerControl() || _activeChapterCount <= 0 || _activeChapterTimes == null) return;
            int idx = VRVideoRules.FindChapterIndex(_activeChapterTimes, _activeChapterCount, GetCurrentTime());
            int targetIdx = idx + 1;
            if (targetIdx < 0) targetIdx = 0;
            if (targetIdx >= _activeChapterCount) return;
            SeekSeconds(_activeChapterTimes[targetIdx]);
        }

        public void PrevChapter()
        {
            if (!CanLocalPlayerControl() || _activeChapterCount <= 0 || _activeChapterTimes == null) return;
            float curr = GetCurrentTime();
            int idx = VRVideoRules.FindChapterIndex(_activeChapterTimes, _activeChapterCount, curr);
            if (idx < 0)
            {
                SeekSeconds(0f);
                return;
            }

            if (curr - _activeChapterTimes[idx] > 3.0f)
            {
                SeekSeconds(_activeChapterTimes[idx]);
            }
            else if (idx > 0)
            {
                SeekSeconds(_activeChapterTimes[idx - 1]);
            }
            else
            {
                SeekSeconds(0f);
            }
        }

        public void ToggleAutoSkipSponsors()
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedAutoSkipSponsors = !_syncedAutoSkipSponsors;
            _lastAutoSkippedEnd = -1f;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        public bool IsAutoSkipSponsorsEnabled()
        {
            return _syncedAutoSkipSponsors;
        }

        // ---- Subtitle Request Helper (Called by VRVideoSubtitleController when CC toggled ON) ----

        public void RequestActiveTrackSubtitlesIfEnabled()
        {
            if (remoteClient == null || !remoteClient.enableRemoteService || !remoteClient.remoteSubtitlesEnabled) return;
            if (subtitleController == null || (!subtitleController.IsSubtitlesEnabled() && !subtitleController.IsKaraokeModeEnabled())) return;

            if (_syncedDynamicSlot >= 0)
            {
                if (remoteClient.HasDynamicSubtitlesForSlot(_syncedDynamicSlot))
                {
                    remoteClient.RequestDynamicSubtitles(_syncedDynamicSlot);
                }
                return;
            }

            int slSlot = _syncedServerListSlot >= 0 ? _syncedServerListSlot : (_activeFallbackIsServerList ? _activeFallbackSlot : -1);
            if (slSlot >= 0)
            {
                if (remoteClient.HasSubtitlesForSlot(slSlot, true))
                {
                    remoteClient.RequestSubtitlesForSlot(slSlot, true);
                }
                return;
            }

            int catSlot = _syncedSlotIndex >= 0 ? _syncedSlotIndex : (!_activeFallbackIsServerList ? _activeFallbackSlot : -1);
            if (catSlot >= 0 && remoteClient.HasSubtitlesForSlot(catSlot, false))
            {
                remoteClient.RequestSubtitlesForSlot(catSlot, false);
            }
        }

        // ---- State Accessors for UI ----

        public string GetCurrentTitle() { return _syncedTitle; }
        public string GetActiveTrackTitle()
        {
            if (!string.IsNullOrEmpty(_syncedTitle))
            {
                return _syncedTitle;
            }
            if (_syncedSlotIndex >= 0 && remoteClient != null)
            {
                int idx = remoteClient.FindTrackIndexBySlot(_syncedSlotIndex);
                if (idx >= 0 && remoteClient.trackTitles != null && idx < remoteClient.trackTitles.Length)
                {
                    return remoteClient.trackTitles[idx];
                }
            }
            return "";
        }

        public string GetNextQueueTrackTitle()
        {
            if (_queueCount <= 0 || _queueTitles == null)
            {
                return "";
            }
            int nextIdx = VRVideoRules.SelectNextQueueIndex(_queueOwnerIds, _queueCount, _lastPlayedOwnerId, _syncedFairQueueEnabled);
            if (nextIdx >= 0 && nextIdx < _queueCount && nextIdx < _queueTitles.Length)
            {
                return _queueTitles[nextIdx];
            }
            return "";
        }

        public string GetStatusMessage() { return _statusMessage; }
        public string GetErrorMessage() { return _errorMessage; }
        public bool IsPlaying() { return _isReady && !_syncedPaused && !_trackEnded; }
        public bool IsPaused() { return _syncedPaused; }
        public bool IsLooping() { return _syncedLoopMode == VRVideoRules.LOOP_SINGLE || _syncedLoop; }
        public int GetLoopMode() { return _syncedLoopMode; }
        public bool HasAbLoop() { return _syncedAbLoopStart >= 0f && _syncedAbLoopEnd > _syncedAbLoopStart + 1.0f; }
        public float GetAbLoopStart() { return _syncedAbLoopStart; }
        public float GetAbLoopEnd() { return _syncedAbLoopEnd; }
        public int GetActiveMediaType() { return _syncedMediaType; }
        public string GetActiveSingerName() { return _syncedActiveSinger != null ? _syncedActiveSinger : ""; }
        public bool IsEventSyncActive()
        {
            return remoteClient != null &&
                _syncedRemoteRoom >= 0 &&
                remoteClient.roomStateId == _syncedRemoteRoom &&
                remoteClient.roomStateEventSyncEnabled;
        }
        public int GetLockMode() { return _syncedLockMode; }
        public int GetActiveBackend() { return _activeBackend; }
        public int GetSyncedMediaType() { return _syncedMediaType; }
        public int GetQueueCount() { return _queueCount; }
        public string GetQueueTitle(int index) { return (index >= 0 && index < _queueCount && _queueTitles != null && index < _queueTitles.Length) ? _queueTitles[index] : ""; }
        public bool IsUsingNs8Fallback() { return _activeFallbackSlot >= 0; }

        public int GetShowCueSeq() { return _syncedShowCueSeq; }
        public float GetShowFadeSeconds() { return _syncedShowFadeSeconds; }
        public float GetShowLightIntensity() { return _syncedShowLightIntensity; }
        public float GetShowLightSpeed() { return _syncedShowLightSpeed; }
        public float GetShowBpm() { return _syncedShowBpm; }
        public int GetShowFixtureMask() { return _syncedShowFixtureMask; }
        public bool IsShowBlackoutActive() { return _syncedShowBlackout; }
        public bool IsShowCurtainActive() { return _syncedShowCurtain; }
        public float GetShowScreenBrightness() { return _syncedShowScreenBrightness; }
        public bool IsShowAudioDucking() { return _syncedShowAudioDucking; }
        public string GetShowCountdownTitle() { return _syncedShowCountdownTitle != null ? _syncedShowCountdownTitle : ""; }
        public double GetShowCountdownUntilUnix() { return _syncedShowCountdownUntilUnix; }

        public float GetCurrentTime()
        {
            if (_activePlayer == null || !_isReady) return _syncedPauseTime;
            return _activePlayer.GetTime();
        }

        public float GetDuration()
        {
            if (_activePlayer == null || !_isReady) return 0f;
            return _activePlayer.GetDuration();
        }

        // ---- Network Sync & Remote Callbacks ----

        public override void OnDeserialization()
        {
            _hasDeserialized = true;
            if (!Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = false;
                _wasOwnerBeforeMutate = false;
            }
            _pendingOwnerStartAnchor = false;
            _pendingOwnerStartAnchorNonce = -1;
            if (_syncedRemoteRoom >= 0)
            {
                _waitingForFreeRoomFromConfig = false;
            }
            EnsureQueueArrays();

            if (_syncedPlaybackNonce != _localNonce)
            {
                _localNonce = _syncedPlaybackNonce;
                _localSeekNonce = _syncedSeekNonce;
                _localPaused = _syncedPaused;
                _retryCount = 0;
                _triedFallbackBackend = false;
                _triedNs8Fallback = false;
                _activeFallbackSlot = -1;
                _activeFallbackIsServerList = false;
                if (_syncedResolvedFallbackNonce == _syncedPlaybackNonce && _syncedResolvedFallbackSlot >= 0)
                {
                    _activeFallbackSlot = _syncedResolvedFallbackSlot;
                    _activeFallbackIsServerList = _syncedResolvedFallbackIsServerList;
                    _triedNs8Fallback = true;
                }
                _activeLocalPlaylistIndex = -1;
                _lastAutoSkippedEnd = -1f;
                StartLocalLoad();
            }
            else
            {
                ApplyLoopLocally();
                if (_syncedPaused != _localPaused)
                {
                    _localPaused = _syncedPaused;
                    ApplyPauseStateLocally();
                }

                bool forceSeek = _syncedSeekNonce != _localSeekNonce;
                _localSeekNonce = _syncedSeekNonce;
                if (forceSeek)
                {
                    _lastAutoSkippedEnd = -1f;
                    if (_syncedPaused && _activePlayer != null && _isReady)
                    {
                        _activePlayer.SetTime(_syncedPauseTime);
                    }
                }
                EnforceTimeSync(forceSeek);
            }

            ApplyVisualizerModeLocally();
            ApplyDisplayModesLocally();
            ApplyRemoteRoomLocally();
            ApplyIdleBrandingLocally();
            ApplyShowDesignLocally();
            ApplySyncedRemoteTransportVolumeLocally();
            ApplySyncedAudienceReactionLocally();
            EvaluateLobbyShutdownAndModerationEvents(false);
            if (!Networking.IsOwner(gameObject))
            {
                _localMaintenanceActive = _syncedMaintenanceActive;
                _localMaintenanceMessage = _syncedMaintenanceMessage != null ? _syncedMaintenanceMessage : "";
            }
            EvaluateMaintenanceChangedEvent();
            NotifyUiStateChanged();
        }

        public override void OnPlayerJoined(VRCPlayerApi player)
        {
            // VRChat BehaviourSyncMode.Manual delivers the latest state to joining players automatically.
            EnsureQueueArrays();
            if (!Networking.IsOwner(gameObject)) return;
            if (_pendingJoinSnapshot) return;
            _pendingJoinSnapshot = true;
            SendCustomEventDelayedSeconds(nameof(_SendLateJoinSnapshot), 1.0f);
        }

        public void _SendLateJoinSnapshot()
        {
            _pendingJoinSnapshot = false;
            if (!Networking.IsOwner(gameObject)) return;
            float now = Time.realtimeSinceStartup;
            if ((now - _lastJoinSnapshotTime) < 3.0f) return;
            _lastJoinSnapshotTime = now;
            RequestCompactSerialization();
        }

        public override void OnPlayerLeft(VRCPlayerApi player)
        {
            if (!Networking.IsOwner(gameObject)) return;
            if (_skipVoterCount > 0)
            {
                EvaluateSkipQuorumAsOwner();
            }
        }

        public override void OnOwnershipTransferred(VRCPlayerApi player)
        {
            if (!Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = false;
                _wasOwnerBeforeMutate = false;
                return;
            }

            _wasOwnerBeforeMutate = true;
            if (_pendingOwnershipSerialization)
            {
                _pendingOwnershipSerialization = false;
                RequestCompactSerialization();
            }

            if (_syncedRemoteRoom >= 0 && remoteClient != null && remoteClient.enableRemoteService)
            {
                remoteClient.RequestRoomState(_syncedRemoteRoom);
                EnsureRoomPollScheduled();
                EnsureRoomV2ImagePollScheduled(true);
            }

            if (_skipVoterCount > 0)
            {
                EvaluateSkipQuorumAsOwner();
            }
        }

        public void _VerifyPendingOwnershipSerialization()
        {
            _pendingOwnershipVerifyScheduled = false;
            if (!_pendingOwnershipSerialization) return;

            if (Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = false;
                _wasOwnerBeforeMutate = true;
                RequestCompactSerialization();
            }
            else
            {
                _pendingOwnershipSerialization = false;
                _wasOwnerBeforeMutate = false;
            }
        }

        public void HandleRemoteConfigUpdated()
        {
            if (screenManager != null && remoteClient != null)
            {
                screenManager.SetAudioVisualizerEnabled(remoteClient.remoteAudioVisualizerEnabled);
            }
            if (_waitingForFreeRoomFromConfig && _syncedRemoteRoom < 0 && Networking.IsOwner(gameObject) && !IsLobbyShutdownActive())
            {
                _waitingForFreeRoomFromConfig = false;
                AssignFreeRemoteRoomAsOwner();
            }
            if (_syncedRemoteRoom >= 0 && remoteClient != null && remoteClient.enableRemoteService)
            {
                remoteClient.EnsureRoomQrLoaded(_syncedRemoteRoom);
            }
            ApplyIdleBrandingLocally();
            EvaluateConfigModerationUpdatedEvent();
            EvaluateLobbyShutdownAndModerationEvents(true);
            NotifyUiStateChanged();
        }

        public void OnRemoteMaintenanceUpdated()
        {
            bool nextActive = remoteClient != null && remoteClient.remoteMaintenanceActive;
            string nextMsg = (nextActive && remoteClient != null && remoteClient.remoteMaintenanceMessage != null)
                ? VRVideoRules.TrimSyncedTitle(remoteClient.remoteMaintenanceMessage, 240)
                : "";

            _localMaintenanceActive = nextActive;
            _localMaintenanceMessage = nextMsg;

            if (Networking.IsOwner(gameObject))
            {
                string curSyncedMsg = _syncedMaintenanceMessage != null ? _syncedMaintenanceMessage : "";
                if (nextActive != _syncedMaintenanceActive || nextMsg != curSyncedMsg)
                {
                    _syncedMaintenanceActive = nextActive;
                    _syncedMaintenanceMessage = nextMsg;
                    RequestCompactSerialization();
                }
            }

            EvaluateMaintenanceChangedEvent();
            NotifyUiStateChanged();
        }

        private void EvaluateMaintenanceChangedEvent()
        {
            bool activeNow = IsMaintenanceActive();
            string msgNow = GetMaintenanceMessage();
            if (activeNow != _lastCreatorMaintenanceActive || msgNow != _lastCreatorMaintenanceMessage)
            {
                bool wasActive = _lastCreatorMaintenanceActive;
                _lastCreatorMaintenanceActive = activeNow;
                _lastCreatorMaintenanceMessage = msgNow;
                if (subtitleController != null && !IsLobbyShutdownActive())
                {
                    subtitleController.ShowMaintenanceState(activeNow, msgNow, wasActive && !activeNow);
                }
                NotifyUiStateChanged();
                NotifyCreatorEvent("OnVRVideoMaintenanceChanged");
            }
        }

        public void HandleRemoteCatalogUpdated()
        {
            RefreshActiveTrackMetadata();
            RequestActiveTrackMediaAssets();
            NotifyListeners("OnVRVideoCatalogUpdated");
        }

        public void HandleRemoteServerListsUpdated()
        {
            RequestActiveTrackMediaAssets();
            NotifyListeners("OnVRVideoServerListsUpdated");
        }

        public void HandleRemoteCoverUpdated()
        {
            if (screenManager != null)
            {
                Texture2D cover = remoteClient != null ? remoteClient.GetCurrentCoverTexture() : null;
                if (cover != null)
                {
                    screenManager.SetCoverTexture(cover);
                }
                else
                {
                    screenManager.ClearCoverTexture();
                }
            }
            NotifyListeners("OnVRVideoCoverUpdated");
        }

        public void HandleRemoteSubtitlesUpdated()
        {
            if (subtitleController != null)
            {
                subtitleController.LoadCuesFromRemoteClient();
            }
            NotifyListeners("OnVRVideoSubtitlesUpdated");
        }

        public void HandleRemoteRoomQrUpdated()
        {
            NotifyListeners("OnVRVideoRoomQrUpdated");
        }

        public void OnRemoteIdleBrandingUpdated(Texture tex)
        {
            if (screenManager != null)
            {
                screenManager.SetIdleBrandingLayout(GetRoomBrandingLayout());
                if (tex != null)
                {
                    screenManager.SetIdleTexture(tex);
                }
                else
                {
                    screenManager.ClearCustomIdleTexture();
                }
            }
            NotifyListeners("OnVRVideoIdleBrandingUpdated");
            NotifyCreatorEvent("OnVRVideoIdleBrandingUpdated");
        }

        public void HandleRemoteRoomStateUpdated()
        {
            if (remoteClient == null || _syncedRemoteRoom < 0) return;
            if (remoteClient.roomStateId != _syncedRemoteRoom) return;

            if (Networking.IsOwner(gameObject))
            {
                bool modSyncedChanged = SyncRoomModerationStateAsOwner();
                bool shutdownBlocked = IsLobbyShutdownActive();

                int rev = remoteClient.roomStateRevision;
                int itemCount = remoteClient.roomStateItemCount;

                // Baseline existing room items on first poll or room reset so stale history is not replayed.
                // Stored in [UdonSynced] fields so ownership transfers never duplicate or drop room pushes.
                if (_syncedRoomProcessedSeq < 0 || rev < _syncedRoomProcessedRevision)
                {
                    _syncedRoomProcessedRevision = rev;
                    int maxSeq = 0;
                    for (int i = 0; i < itemCount; i++)
                    {
                        int seqVal = remoteClient.roomStateItemSeqs[i];
                        if (seqVal > maxSeq)
                        {
                            maxSeq = seqVal;
                        }
                    }
                    _syncedRoomProcessedSeq = maxSeq;

                    int joinIdx = VRVideoRules.SelectInitialRoomAutoStartIndex(
                        remoteClient.roomStateEventSyncEnabled,
                        remoteClient.roomStateEventStartedAtUnix,
                        remoteClient.roomStateItemSeqs,
                        remoteClient.roomStateItemPlayNow,
                        remoteClient.roomStateItemSubmitters,
                        itemCount);

                    bool joinedActiveEvent = false;
                    if (!shutdownBlocked &&
                        joinIdx >= 0 &&
                        joinIdx < itemCount &&
                        IsIdleForAutoStart())
                    {
                        int joinSeq = remoteClient.roomStateItemSeqs[joinIdx];
                        bool pinAllowed = true;
                        if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin))
                        {
                            string joinPinTag = (remoteClient.roomStateItemPinTags != null && joinIdx < remoteClient.roomStateItemPinTags.Length)
                                ? remoteClient.roomStateItemPinTags[joinIdx]
                                : "";
                            string expectedJoinPinTag = VRVideoRules.ComputeRoomPinTag(_syncedRemoteRoom, joinSeq, _syncedWorldPin);
                            if (string.IsNullOrEmpty(joinPinTag) || joinPinTag != expectedJoinPinTag)
                            {
                                pinAllowed = false;
                            }
                        }

                        if (pinAllowed)
                        {
                            int jSlot = remoteClient.roomStateItemSlots[joinIdx];
                            int jDynSlot = (remoteClient.roomStateItemDynSlots != null && joinIdx < remoteClient.roomStateItemDynSlots.Length)
                                ? remoteClient.roomStateItemDynSlots[joinIdx]
                                : -1;
                            string jTitle = remoteClient.roomStateItemTitles[joinIdx];
                            string jSubmitter = (remoteClient.roomStateItemSubmitters != null && joinIdx < remoteClient.roomStateItemSubmitters.Length)
                                ? remoteClient.roomStateItemSubmitters[joinIdx]
                                : "";
                            if (!string.IsNullOrEmpty(jSubmitter))
                            {
                                jTitle = VRVideoRules.FormatTrackTitleWithSubmitter(jTitle, jSubmitter);
                            }
                            int jType = remoteClient.roomStateItemMediaTypes[joinIdx];
                            int jBackend = remoteClient.roomStateItemPreferredBackends[joinIdx];
                            PlayRoomSlotInternal(_syncedRemoteRoom, jSlot, jDynSlot, jTitle, jType, jBackend, 0);
                            joinedActiveEvent = true;
                        }
                    }

                    if (!joinedActiveEvent)
                    {
                        RequestCompactSerialization();
                    }
                }
                else if (!shutdownBlocked && (rev > _syncedRoomProcessedRevision || HasUnprocessedRoomSeq(itemCount)))
                {
                    _syncedRoomProcessedRevision = rev;
                    bool enqueuedAny = false;

                    // Enqueue new items (seq > _syncedRoomProcessedSeq) in strictly ascending seq order
                    int nextMinSeq = _syncedRoomProcessedSeq;
                    for (int pass = 0; pass < itemCount; pass++)
                    {
                        int bestIdx = -1;
                        int bestSeq = int.MaxValue;
                        for (int i = 0; i < itemCount; i++)
                        {
                            int s = remoteClient.roomStateItemSeqs[i];
                            if (s > nextMinSeq && s < bestSeq)
                            {
                                bestSeq = s;
                                bestIdx = i;
                            }
                        }
                        if (bestIdx < 0) break;

                        nextMinSeq = bestSeq;
                        _syncedRoomProcessedSeq = bestSeq;

                        // Verify optional In-World Room PIN Lock via non-reversible pinTag (PIN stays inside VRChat)
                        if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin))
                        {
                            string itemPinTag = (remoteClient.roomStateItemPinTags != null && bestIdx < remoteClient.roomStateItemPinTags.Length)
                                ? remoteClient.roomStateItemPinTags[bestIdx]
                                : "";
                            string expectedPinTag = VRVideoRules.ComputeRoomPinTag(_syncedRemoteRoom, bestSeq, _syncedWorldPin);
                            if (string.IsNullOrEmpty(itemPinTag) || itemPinTag != expectedPinTag)
                            {
                                continue;
                            }
                        }

                        int rSlot = remoteClient.roomStateItemSlots[bestIdx];
                        int rDynSlot = (remoteClient.roomStateItemDynSlots != null && bestIdx < remoteClient.roomStateItemDynSlots.Length)
                            ? remoteClient.roomStateItemDynSlots[bestIdx]
                            : -1;
                        string rTitle = remoteClient.roomStateItemTitles[bestIdx];
                        string rSubmitter = (remoteClient.roomStateItemSubmitters != null && bestIdx < remoteClient.roomStateItemSubmitters.Length)
                            ? remoteClient.roomStateItemSubmitters[bestIdx]
                            : "";
                        if (!string.IsNullOrEmpty(rSubmitter))
                        {
                            rTitle = VRVideoRules.FormatTrackTitleWithSubmitter(rTitle, rSubmitter);
                        }
                        int rType = remoteClient.roomStateItemMediaTypes[bestIdx];
                        int rBackend = remoteClient.roomStateItemPreferredBackends[bestIdx];
                        bool rPlayNow = (remoteClient.roomStateItemPlayNow != null && bestIdx < remoteClient.roomStateItemPlayNow.Length) && remoteClient.roomStateItemPlayNow[bestIdx];
                        if (rPlayNow)
                        {
                            PlayRoomSlotInternal(_syncedRemoteRoom, rSlot, rDynSlot, rTitle, rType, rBackend, 0);
                        }
                        else
                        {
                            EnqueueRoomSlotInternal(_syncedRemoteRoom, rSlot, rDynSlot, rTitle, rType, rBackend, 0);
                        }
                        enqueuedAny = true;
                    }

                    if (!enqueuedAny)
                    {
                        RequestCompactSerialization();
                    }
                }
                else if (modSyncedChanged)
                {
                    RequestCompactSerialization();
                }

                // Sync per-room idle branding mode, layout, version & venue theme (v2.1.0 / v2.6.0), enforcing In-World PIN Lock
                int nextBrandingMode = remoteClient.roomStateBrandingMode;
                string nextBrandingVer = remoteClient.roomStateBrandingVersion != null
                    ? remoteClient.roomStateBrandingVersion
                    : "";
                if (nextBrandingMode != VRVideoRules.BRANDING_CUSTOM)
                {
                    nextBrandingVer = "";
                }
                else if (string.IsNullOrEmpty(nextBrandingVer))
                {
                    nextBrandingMode = VRVideoRules.BRANDING_GLOBAL;
                }

                int nextBrandingLayout = nextBrandingMode == VRVideoRules.BRANDING_CUSTOM
                    ? remoteClient.roomStateBrandingLayout
                    : (nextBrandingMode == VRVideoRules.BRANDING_GLOBAL && remoteClient.remoteConfigLoaded
                        ? remoteClient.remoteIdleBrandingLayout
                        : VRVideoRules.BRANDING_LAYOUT_SINGLE);
                int nextVenueMode = VRVideoRules.ClampVenueMode(remoteClient.roomStateVenueMode);
                string nextColorA = remoteClient.roomStateBrandColorA != null ? remoteClient.roomStateBrandColorA : "";
                string nextColorB = remoteClient.roomStateBrandColorB != null ? remoteClient.roomStateBrandColorB : "";
                string nextColorSurface = remoteClient.roomStateBrandColorSurface != null ? remoteClient.roomStateBrandColorSurface : "";
                int nextFxPacked = VRVideoRules.SanitizeBrandingFxPacked(remoteClient.roomStateBrandingFxPacked);
                int nextExtrasPacked = VRVideoRules.SanitizeBrandingExtrasPacked(remoteClient.roomStateBrandingExtrasPacked);
                int nextDropSeq = remoteClient.roomStateBrandDropSeq >= 0 ? remoteClient.roomStateBrandDropSeq : 0;
                string nextTitle = remoteClient.roomStateEventTitle != null ? remoteClient.roomStateEventTitle : "";
                string nextTicker = remoteClient.roomStateEventTicker != null ? remoteClient.roomStateEventTicker : "";

                bool isFirstDropPollForRoom = _lastPolledBrandDropRoom != _syncedRemoteRoom;
                bool hasCustomTheme = nextVenueMode != VRVideoRules.VENUE_MODE_DEFAULT ||
                                      !string.IsNullOrEmpty(nextColorA) ||
                                      !string.IsNullOrEmpty(nextColorB) ||
                                      !string.IsNullOrEmpty(nextColorSurface) ||
                                      nextFxPacked != VRVideoRules.BRANDING_FX_DEFAULT ||
                                      nextExtrasPacked != VRVideoRules.BRANDING_EXTRAS_DEFAULT ||
                                      (!isFirstDropPollForRoom && nextDropSeq > _syncedBrandDropSeq) ||
                                      !string.IsNullOrEmpty(nextTitle) ||
                                      !string.IsNullOrEmpty(nextTicker);

                bool brandingAllowed = true;
                if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin) &&
                    (remoteClient.roomStateBrandingSeq > 0 || nextBrandingMode != VRVideoRules.BRANDING_GLOBAL || hasCustomTheme))
                {
                    string expectedTag = VRVideoRules.ComputeRoomPinTag(_syncedRemoteRoom, remoteClient.roomStateBrandingSeq, _syncedWorldPin);
                    string actualTag = remoteClient.roomStateBrandingPinTag != null ? remoteClient.roomStateBrandingPinTag : "";
                    if (string.IsNullOrEmpty(actualTag) || actualTag != expectedTag)
                    {
                        brandingAllowed = false;
                    }
                }

                if (isFirstDropPollForRoom)
                {
                    _lastPolledBrandDropRoom = _syncedRemoteRoom;
                    _lastHandledBrandDropRoom = _syncedRemoteRoom;
                    _lastHandledBrandDropSeq = brandingAllowed ? nextDropSeq : _syncedBrandDropSeq;
                }

                if (brandingAllowed)
                {
                    string curBrandingVer = _syncedRoomBrandingVersion != null ? _syncedRoomBrandingVersion : "";
                    string curColorA = _syncedBrandColorAHex != null ? _syncedBrandColorAHex : "";
                    string curColorB = _syncedBrandColorBHex != null ? _syncedBrandColorBHex : "";
                    string curColorSurface = _syncedBrandColorSurfaceHex != null ? _syncedBrandColorSurfaceHex : "";
                    string curTitle = _syncedEventTitle != null ? _syncedEventTitle : "";
                    string curTicker = _syncedEventTicker != null ? _syncedEventTicker : "";
                    if (nextBrandingMode != _syncedRoomBrandingMode ||
                        nextBrandingVer != curBrandingVer ||
                        nextBrandingLayout != _syncedRoomBrandingLayout ||
                        nextVenueMode != _syncedVenueMode ||
                        nextColorA != curColorA ||
                        nextColorB != curColorB ||
                        nextColorSurface != curColorSurface ||
                        nextFxPacked != _syncedBrandingFxPacked ||
                        nextExtrasPacked != _syncedBrandingExtrasPacked ||
                        nextDropSeq != _syncedBrandDropSeq ||
                        nextTitle != curTitle ||
                        nextTicker != curTicker)
                    {
                        _syncedRoomBrandingMode = nextBrandingMode;
                        _syncedRoomBrandingVersion = nextBrandingVer;
                        _syncedRoomBrandingLayout = nextBrandingLayout;
                        _syncedVenueMode = nextVenueMode;
                        _syncedBrandColorAHex = nextColorA;
                        _syncedBrandColorBHex = nextColorB;
                        _syncedBrandColorSurfaceHex = nextColorSurface;
                        _syncedBrandingFxPacked = nextFxPacked;
                        _syncedBrandingExtrasPacked = nextExtrasPacked;
                        _syncedBrandDropSeq = nextDropSeq;
                        _syncedEventTitle = nextTitle;
                        _syncedEventTicker = nextTicker;
                        RequestCompactSerialization();
                    }
                }

                // Sync Web-Remote room display & show controls (v2.7.2), enforcing In-World PIN Lock
                int remoteDisplaySeq = remoteClient.roomStateDisplaySeq;
                if (remoteDisplaySeq != _syncedRoomProcessedDisplaySeq)
                {
                    bool hasDisplayOverride = remoteClient.roomStateVisualizerMode >= 0 ||
                                              remoteClient.roomStateLightshowPreset >= 0 ||
                                              remoteClient.roomStateStereoMode >= 0 ||
                                              remoteClient.roomStateAspectMode >= 0 ||
                                              remoteClient.roomStateAmbilightPreset >= 0;

                    bool displayAllowed = true;
                    if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin) &&
                        (remoteDisplaySeq > 0 || hasDisplayOverride))
                    {
                        string expectedDisplayTag = VRVideoRules.ComputeDisplayPinTag(_syncedRemoteRoom, remoteDisplaySeq, _syncedWorldPin);
                        string actualDisplayTag = remoteClient.roomStateDisplayPinTag != null ? remoteClient.roomStateDisplayPinTag : "";
                        if (string.IsNullOrEmpty(actualDisplayTag) || actualDisplayTag != expectedDisplayTag)
                        {
                            displayAllowed = false;
                        }
                    }

                    _syncedRoomProcessedDisplaySeq = remoteDisplaySeq;
                    bool displayChanged = false;

                    if (displayAllowed)
                    {
                        if (remoteClient.roomStateVisualizerMode >= 0)
                        {
                            int nextVis = VRVideoRules.ClampVisualizerMode(remoteClient.roomStateVisualizerMode);
                            if (_syncedVisualizerMode != nextVis)
                            {
                                _syncedVisualizerMode = nextVis;
                                displayChanged = true;
                            }
                        }

                        if (remoteClient.roomStateStereoMode >= 0)
                        {
                            int nextStereo = VRVideoRules.ClampStereoMode(remoteClient.roomStateStereoMode);
                            if (_syncedStereoMode != nextStereo)
                            {
                                _syncedStereoMode = nextStereo;
                                displayChanged = true;
                            }
                        }

                        if (remoteClient.roomStateAspectMode >= 0)
                        {
                            int nextAspect = VRVideoRules.ClampAspectMode(remoteClient.roomStateAspectMode);
                            if (_syncedAspectMode != nextAspect)
                            {
                                _syncedAspectMode = nextAspect;
                                displayChanged = true;
                            }
                        }

                        if (remoteClient.roomStateAmbilightPreset >= 0)
                        {
                            int nextAmbilight = VRVideoRules.ClampAmbilightPreset(remoteClient.roomStateAmbilightPreset);
                            if (_syncedAmbilightPreset != nextAmbilight)
                            {
                                _syncedAmbilightPreset = nextAmbilight;
                                displayChanged = true;
                            }
                        }

                        if (remoteClient.roomStateLightshowPreset >= 0)
                        {
                            _pendingWebRemoteLightshowPreset = VRVideoRules.ClampLightshowPreset(remoteClient.roomStateLightshowPreset);
                            NotifyCreatorEvent("OnVRVideoWebRemoteLightshowChanged");
                        }
                    }

                    if (displayChanged)
                    {
                        ApplyDisplayModesLocally();
                    }
                    if (displayChanged || remoteDisplaySeq > 0)
                    {
                        RequestCompactSerialization();
                    }
                }

                if (!IsLobbyShutdownActive())
                {
                    TryAlignEventSyncAsOwner(false);
                }

                // Sync Web-Remote Show-Design cue parameters (v2.13.0)
                if (SyncShowDesignStateAsOwner())
                {
                    RequestCompactSerialization();
                }
            }

            ApplyShowDesignLocally();

            // Audience Reactions (live increment only; ignore initial bootstrap)
            bool remoteSyncNeeded = false;
            if (_syncedRemoteRoom != _lastReactionRoomId)
            {
                _lastReactionRoomId = _syncedRemoteRoom;
                _lastHandledReactionSeq = -1;
            }
            int remoteReactionSeq = remoteClient.roomStateReactionSeq;
            if (_lastHandledReactionSeq < 0 || remoteReactionSeq < _lastHandledReactionSeq)
            {
                _lastHandledReactionSeq = remoteReactionSeq;
            }
            else if (remoteReactionSeq > _lastHandledReactionSeq)
            {
                _lastHandledReactionSeq = remoteReactionSeq;
                bool reactionAllowed = VRVideoRules.VerifyWorldPinTag(
                    _syncedWorldPinEnabled,
                    _syncedWorldPin,
                    _syncedRemoteRoom,
                    remoteReactionSeq,
                    remoteClient.roomStateReactionPinTag);
                if (reactionAllowed)
                {
                    _lastReactionKindRaw = remoteClient.roomStateLastReactionKind != null
                        ? remoteClient.roomStateLastReactionKind
                        : "";
                    _lastReactionKind = VRVideoRules.ParseAudienceReactionKind(_lastReactionKindRaw);
                    if (Networking.IsOwner(gameObject))
                    {
                        _syncedReactionKind = _lastReactionKind;
                        _syncedReactionSeq++;
                        _lastAppliedSyncedReactionSeq = _syncedReactionSeq;
                        remoteSyncNeeded = true;
                    }
                    NotifyCreatorEvent("OnVRVideoAudienceReactionReceived");
                }
            }

            // Spotify-Connect Two-Way Transport Sync (v2.21.0; live increment only, ignore initial baseline)
            if (_syncedRemoteRoom != _lastTransportRoomId)
            {
                _lastTransportRoomId = _syncedRemoteRoom;
                _lastHandledTransportSeq = -1;
                _lastHandledTransportSeekSeq = -1;
                _lastAppliedTransportVolume = -1f;
            }
            int remoteTransportSeq = remoteClient.roomStateTransportSeq;
            int remoteTransportSeekSeq = remoteClient.roomStateTransportSeekSeq;
            if (_lastHandledTransportSeq < 0 || remoteTransportSeq < _lastHandledTransportSeq)
            {
                _lastHandledTransportSeq = remoteTransportSeq;
                _lastHandledTransportSeekSeq = remoteTransportSeekSeq;
                _lastAppliedTransportVolume = VRVideoRules.ClampTransportVolume(remoteClient.roomStateTransportVolume);
            }
            else if (remoteTransportSeq > _lastHandledTransportSeq)
            {
                bool transportAllowed = !IsLobbyShutdownActive();
                if (transportAllowed && _syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin))
                {
                    string expectedTransportTag = VRVideoRules.ComputeTransportPinTag(
                        _syncedRemoteRoom,
                        remoteTransportSeq,
                        _syncedWorldPin);
                    string actualTransportTag = remoteClient.roomStateTransportPinTag != null
                        ? remoteClient.roomStateTransportPinTag
                        : "";
                    if (string.IsNullOrEmpty(actualTransportTag) || actualTransportTag != expectedTransportTag)
                    {
                        transportAllowed = false;
                    }
                }

                _lastHandledTransportSeq = remoteTransportSeq;

                if (transportAllowed)
                {
                    if (Networking.IsOwner(gameObject) && _isReady && _syncedMediaType != VRVideoRules.MEDIA_LIVE)
                    {
                        bool transportChanged = false;
                        bool wantPaused = remoteClient.roomStateTransportPaused;
                        if (wantPaused != _syncedPaused)
                        {
                            _pendingOwnerStartAnchor = false;
                            _pendingOwnerStartAnchorNonce = -1;
                            if (wantPaused)
                            {
                                _syncedPauseTime = GetCurrentTime();
                                _syncedPaused = true;
                            }
                            else
                            {
                                _syncedPaused = false;
                                _syncedStartServerTime = Networking.GetServerTimeInSeconds() - (double)_syncedPauseTime;
                            }
                            _localPaused = _syncedPaused;
                            ApplyPauseStateLocally();
                            transportChanged = true;
                        }

                        if (remoteTransportSeekSeq < _lastHandledTransportSeekSeq)
                        {
                            _lastHandledTransportSeekSeq = remoteTransportSeekSeq;
                        }
                        else if (remoteTransportSeekSeq > _lastHandledTransportSeekSeq)
                        {
                            _lastHandledTransportSeekSeq = remoteTransportSeekSeq;
                            float localElapsed = Time.time - remoteClient.roomStatePollLocalTime;
                            if (localElapsed < 0f) localElapsed = 0f;
                            float targetSec = VRVideoRules.ComputeTransportTargetPosition(
                                remoteClient.roomStateTransportPositionSec,
                                remoteClient.roomStateTransportUpdatedAtUnix,
                                remoteClient.roomStateServerNowUnix,
                                localElapsed,
                                _syncedPaused,
                                GetDuration());
                            _lastAutoSkippedEnd = -1f;
                            SeekSecondsInternal(targetSec);
                            transportChanged = false;
                        }

                        if (transportChanged)
                        {
                            remoteSyncNeeded = true;
                        }
                    }
                    else if (remoteTransportSeekSeq != _lastHandledTransportSeekSeq)
                    {
                        _lastHandledTransportSeekSeq = remoteTransportSeekSeq;
                    }

                    float remoteVol = VRVideoRules.ClampTransportVolume(remoteClient.roomStateTransportVolume);
                    if (remoteVol >= 0f && Mathf.Abs(remoteVol - _lastAppliedTransportVolume) > 0.005f)
                    {
                        _lastAppliedTransportVolume = remoteVol;
                        if (Networking.IsOwner(gameObject))
                        {
                            _syncedRemoteTransportVolume = remoteVol;
                            _syncedRemoteTransportVolSeq++;
                            _lastAppliedSyncedTransportVolSeq = _syncedRemoteTransportVolSeq;
                            remoteSyncNeeded = true;
                        }
                        if (audioLinkBridge != null)
                        {
                            audioLinkBridge.SetVolumeSmooth(remoteVol, 0.25f);
                        }
                    }
                    else if (remoteVol < 0f)
                    {
                        _lastAppliedTransportVolume = -1f;
                    }
                }
                else if (remoteTransportSeekSeq > _lastHandledTransportSeekSeq)
                {
                    _lastHandledTransportSeekSeq = remoteTransportSeekSeq;
                }
            }

            if (remoteSyncNeeded)
            {
                RequestCompactSerialization();
            }

            ApplyIdleBrandingLocally();
            EvaluateLobbyShutdownAndModerationEvents(true);
            TryAutoRecoverAfterServerOnline();
            NotifyUiStateChanged();
        }

        private bool HasServerBackedActiveMedia()
        {
            return _syncedRoomId >= 0 ||
                   _syncedDynamicSlot >= 0 ||
                   _syncedSlotIndex >= 0 ||
                   _syncedServerListSlot >= 0 ||
                   _activeFallbackSlot >= 0;
        }

        private void TryAutoRecoverAfterServerOnline()
        {
            if (!_hasPlaybackFailed || _isReady || _isLoading || _syncedPaused)
            {
                return;
            }
            if (!VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(
                _lastFailureWasAccessDenied,
                IsLobbyShutdownActive(),
                HasServerBackedActiveMedia(),
                _autoRecoveryAttempts,
                VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS))
            {
                return;
            }
            float elapsed = Time.realtimeSinceStartup - _lastAutoRecoveryTime;
            if (elapsed < VRVideoRules.AUTO_RECOVERY_POLL_COOLDOWN_SECONDS)
            {
                return;
            }
            _autoRecoveryAttempts++;
            _lastAutoRecoveryTime = Time.realtimeSinceStartup;
            _retryCount = 0;
            _triedFallbackBackend = false;
            _pendingRetryToken = -1;
            _statusMessage = "Server online - reconnecting...";
            _errorMessage = "";
            StartLocalLoad();
        }

        private bool HasUnprocessedRoomSeq(int itemCount)
        {
            if (remoteClient == null || remoteClient.roomStateItemSeqs == null) return false;
            int limit = itemCount < remoteClient.roomStateItemSeqs.Length ? itemCount : remoteClient.roomStateItemSeqs.Length;
            for (int i = 0; i < limit; i++)
            {
                if (remoteClient.roomStateItemSeqs[i] > _syncedRoomProcessedSeq)
                {
                    return true;
                }
            }
            return false;
        }

        // ---- Video Backend Callbacks (Routed via VRVideoBackendBridge) ----

        public void HandleBackendReady(int backendId)
        {
            if (backendId != _activeBackend || _activePlayer == null) return;

            if (_curtainBridgeActive)
            {
                _curtainBridgeActive = false;
                if (screenManager != null)
                {
                    screenManager.SetCurtainActive(_syncedShowCurtain, 0.45f);
                }
            }

            _isLoading = false;
            _isReady = true;
            _trackEnded = false;
            _hasPlaybackFailed = false;
            _autoRecoveryAttempts = 0;
            _liveEofRecoverAttempts = 0;
            _lastFailureWasAccessDenied = false;
            _errorMessage = "";
            bool isRoomTrack = _syncedRoomId >= 0 || _syncedDynamicSlot >= 0;
            string roomBadge = _syncedRoomId >= 0
                ? ("Room #" + VRVideoRules.FormatRoomNumber(_syncedRoomId))
                : "Web Remote";
            if (_syncedMediaType == VRVideoRules.MEDIA_AUDIO)
            {
                if (isRoomTrack)
                {
                    _statusMessage = "Playing Audio (" + roomBadge + ")";
                }
                else
                {
                    _statusMessage = _activeFallbackSlot >= 0
                        ? "Playing Audio (NS8 Fallback)"
                        : "Playing Audio (Visualizer)";
                }
            }
            else if (_syncedMediaType == VRVideoRules.MEDIA_LIVE)
            {
                if (isRoomTrack)
                {
                    _statusMessage = "LIVE (" + roomBadge + ")";
                }
                else if (_activeFallbackSlot >= 0)
                {
                    _statusMessage = "LIVE (NS8 Fallback)";
                }
                else if (_syncedSlotIndex >= 0 || _syncedServerListSlot >= 0)
                {
                    _statusMessage = "LIVE (NS8)";
                }
                else
                {
                    _statusMessage = "LIVE";
                }
            }
            else if (isRoomTrack)
            {
                _statusMessage = "Playing (" + roomBadge + ")";
            }
            else if (_activeFallbackSlot >= 0)
            {
                _statusMessage = "Playing (NS8 Fallback)";
            }
            else if (_syncedSlotIndex >= 0 || _syncedServerListSlot >= 0)
            {
                _statusMessage = "Playing (NS8)";
            }
            else
            {
                _statusMessage = "Playing";
            }

            bool needCompactSync = UpdateSyncedResolvedPlaybackStateAsOwner(
                _activeBackend,
                _activeFallbackSlot,
                _activeFallbackIsServerList);

            if (screenManager != null)
            {
                bool effectiveAudioOnly = _localQualityMode == VRVideoRules.QUALITY_AUDIO_ONLY ||
                    _syncedMediaType == VRVideoRules.MEDIA_AUDIO;
                screenManager.SetPlaybackVisualState(
                    _activeBackend,
                    !_syncedPaused,
                    effectiveAudioOnly,
                    0f);
            }

            ApplyLoopLocally();
            if (_syncedPaused)
            {
                _activePlayer.SetTime(_syncedPauseTime);
                _activePlayer.Pause();
            }
            else
            {
                if (audioLinkBridge != null && _lastFadeInNonce != _syncedPlaybackNonce)
                {
                    _lastFadeInNonce = _syncedPlaybackNonce;
                    audioLinkBridge.TriggerFadeInWithDuration(0.35f);
                }

                bool ownerAnchoredFreshStart = false;
                bool ownerFreshNearZero = false;
                if (Networking.IsOwner(gameObject) &&
                    _pendingOwnerStartAnchor &&
                    _pendingOwnerStartAnchorNonce == _syncedPlaybackNonce &&
                    _syncedMediaType != VRVideoRules.MEDIA_LIVE &&
                    !IsEventSyncActive())
                {
                    _pendingOwnerStartAnchor = false;
                    _pendingOwnerStartAnchorNonce = -1;
                    double nowServer = Networking.GetServerTimeInSeconds();
                    double elapsed = nowServer - _syncedStartServerTime;
                    if (elapsed > 0.35 && elapsed < 18.0)
                    {
                        _syncedStartServerTime = nowServer;
                        needCompactSync = true;
                        ownerAnchoredFreshStart = true;
                    }
                    else if (elapsed >= 0.0 && elapsed <= 0.35)
                    {
                        ownerFreshNearZero = true;
                    }
                }
                else
                {
                    _pendingOwnerStartAnchor = false;
                    _pendingOwnerStartAnchorNonce = -1;
                }

                _activePlayer.Play();
                if (ownerAnchoredFreshStart)
                {
                    _lastDriftSeekTime = Time.realtimeSinceStartup;
                }
                else if (ownerFreshNearZero)
                {
                    TryAlignEventSyncAsOwner(false);
                    EnforceTimeSync(false);
                }
                else
                {
                    TryAlignEventSyncAsOwner(false);
                    EnforceTimeSync(true);
                }
                TriggerNowPlayingToastIfNewTrack();
                DispatchCreatorTrackStartedIfNewTrack();
            }

            if (needCompactSync)
            {
                RequestCompactSerialization();
            }

            if (audioLinkBridge != null)
            {
                audioLinkBridge.SetActiveBackend(_activeBackend);
            }

            EvaluateAndDispatchCreatorStateEvents();
            NotifyUiStateChanged();
        }

        public void HandleBackendStart(int backendId)
        {
            if (backendId != _activeBackend) return;
            if (_curtainBridgeActive)
            {
                _curtainBridgeActive = false;
                if (screenManager != null)
                {
                    screenManager.SetCurtainActive(_syncedShowCurtain, 0.45f);
                }
            }
            _isReady = true;
            _trackEnded = false;
            _autoRecoveryAttempts = 0;
            _liveEofRecoverAttempts = 0;
            _lastFailureWasAccessDenied = false;
            if (audioLinkBridge != null)
            {
                audioLinkBridge.SetActiveBackend(_activeBackend);
            }
            if (!_syncedPaused && audioLinkBridge != null && _lastFadeInNonce != _syncedPlaybackNonce)
            {
                _lastFadeInNonce = _syncedPlaybackNonce;
                audioLinkBridge.TriggerFadeIn();
            }
            EnforceTimeSync(false);
            if (!_syncedPaused && _syncedMediaType != VRVideoRules.MEDIA_LIVE)
            {
                _fastConvergeToken = _loadToken;
                SendCustomEventDelayedSeconds(nameof(_RunPostStartFastConverge), 1.2f);
            }
            TriggerNowPlayingToastIfNewTrack();
            DispatchCreatorTrackStartedIfNewTrack();
            EvaluateAndDispatchCreatorStateEvents();
            NotifyUiStateChanged();
        }

        public void _RunPostStartFastConverge()
        {
            if (_fastConvergeToken != _loadToken || !_isReady || _syncedPaused || _activePlayer == null)
            {
                return;
            }
            _fastConvergeToken = -1;

            float duration = GetDuration();
            bool isLive = _syncedMediaType == VRVideoRules.MEDIA_LIVE || float.IsInfinity(duration);
            if (isLive) return;

            bool isSingleLoop = (_syncedLoopMode == VRVideoRules.LOOP_SINGLE) || (_syncedLoopMode == VRVideoRules.LOOP_OFF && _syncedLoop);
            float target = VRVideoRules.ComputeTargetTime(
                _syncedStartServerTime,
                Networking.GetServerTimeInSeconds(),
                _syncedPaused,
                _syncedPauseTime,
                duration,
                isSingleLoop);

            float secondsSinceLastSeek = Time.realtimeSinceStartup - _lastDriftSeekTime;
            if (VRVideoRules.ShouldCorrectDriftWithCooldown(
                _activePlayer.GetTime(),
                target,
                VRVideoRules.FAST_CONVERGE_DRIFT_THRESHOLD_SECONDS,
                secondsSinceLastSeek,
                VRVideoRules.MIN_DRIFT_SEEK_COOLDOWN_SECONDS,
                false,
                isSingleLoop,
                duration))
            {
                float seekTarget = target;
                if (_activeBackend == VRVideoRules.BACKEND_AVPRO)
                {
                    seekTarget = VRVideoRules.ComputeCompensatedSeekTarget(
                        target,
                        duration,
                        VRVideoRules.AVPRO_SEEK_COMPENSATION_SECONDS,
                        isSingleLoop);
                }
                _lastDriftSeekTime = Time.realtimeSinceStartup;
                _activePlayer.SetTime(seekTarget);
            }
        }

        public void HandleBackendEnd(int backendId)
        {
            if (backendId != _activeBackend) return;
            if ((_syncedLoopMode == VRVideoRules.LOOP_SINGLE || _syncedLoop) && _syncedMediaType != VRVideoRules.MEDIA_LIVE) return;

            _isReady = false;
            _isLoading = false;

            if (Networking.IsOwner(gameObject) && _queueCount > 0)
            {
                if (_syncedLoopMode == VRVideoRules.LOOP_QUEUE)
                {
                    ReenqueueActiveTrackToTail();
                }
                // Auto-advance queue regardless of lock mode so playback never stalls on ownership transfer
                PlayNextInQueueInternal();
            }
            else
            {
                bool isContinuousLive = VRVideoRules.IsContinuousLiveMedia(_syncedMediaType, GetDuration());
                if (isContinuousLive &&
                    HasServerBackedActiveMedia() &&
                    !_syncedPaused &&
                    !IsLobbyShutdownActive() &&
                    _liveEofRecoverAttempts < VRVideoRules.LIVE_EOF_MAX_RECOVER_ATTEMPTS)
                {
                    _liveEofRecoverAttempts++;
                    float eofDelay = VRVideoRules.ComputeLiveEofReconnectDelaySeconds(_liveEofRecoverAttempts);
                    _pendingRetryToken = _loadToken;
                    _statusMessage = "Reconnecting live (" + _liveEofRecoverAttempts.ToString() + "/" + VRVideoRules.LIVE_EOF_MAX_RECOVER_ATTEMPTS.ToString() + ")...";
                    _errorMessage = "Live stream interrupted - reconnecting...";
                    SendCustomEventDelayedSeconds(nameof(_RetryLoad), eofDelay);
                    NotifyUiStateChanged();
                    return;
                }

                _trackEnded = true;
                _statusMessage = "Ended";
                if (Networking.IsOwner(gameObject))
                {
                    _syncedPaused = true;
                    _localPaused = true;
                    _syncedPauseTime = 0f;
                    RequestCompactSerialization();
                }
                if (screenManager != null)
                {
                    screenManager.SetPlaybackVisualState(_activeBackend, false, false, 1f);
                }
                if (subtitleController != null)
                {
                    subtitleController.HideNowPlayingToast();
                }
                EvaluateAndDispatchCreatorStateEvents();
                NotifyUiStateChanged();
            }
        }

        public void HandleBackendLoop(int backendId)
        {
            if (backendId != _activeBackend) return;
            _lastAutoSkippedEnd = -1f;
            if (Networking.IsOwner(gameObject))
            {
                _syncedStartServerTime = Networking.GetServerTimeInSeconds();
                RequestCompactSerialization();
            }
        }

        public void HandleBackendPause(int backendId) { NotifyUiStateChanged(); }
        public void HandleBackendPlay(int backendId) { NotifyUiStateChanged(); }

        public void HandleBackendError(int backendId, VideoError error)
        {
            if (backendId != _activeBackend) return;
            _isLoading = false;
            _isReady = false;
            if (_curtainBridgeActive)
            {
                _curtainBridgeActive = false;
                if (screenManager != null)
                {
                    screenManager.SetCurtainActive(_syncedShowCurtain, 0.5f);
                }
            }

            if (error == VideoError.AccessDenied)
            {
                _hasPlaybackFailed = true;
                _lastFailureWasAccessDenied = true;
                _errorMessage = "Access denied: Enable 'Allow Untrusted URLs' in VRChat Settings (Public worlds: add relay domain to 'Video Player Allowed Domains' on vrchat.com).";
                _statusMessage = "Error";
                if (screenManager != null)
                {
                    screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
                }
                NotifyUiStateChanged();
                return;
            }

            if (error == VideoError.RateLimited)
            {
                _lastLoadUrlTime = Time.realtimeSinceStartup;
                int maxRlRetries = GetMaxRetries();
                if (_retryCount < maxRlRetries)
                {
                    _retryCount++;
                    _errorMessage = "VRChat 5s rate limit - retrying...";
                    LoadOrDeferBackend(ResolveEffectiveUrl(), _activeBackend, "Waiting for cooldown...");
                }
                else
                {
                    _hasPlaybackFailed = true;
                    _statusMessage = "Rate limited";
                    _errorMessage = "VRChat video rate limit reached. Try again in 5s.";
                    if (screenManager != null)
                    {
                        screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
                    }
                    NotifyUiStateChanged();
                }
                return;
            }

            bool hasAvPro = avProPlayer != null;
            bool hasUnity = unityVideoPlayer != null;
            if (!_triedFallbackBackend && hasAvPro && hasUnity)
            {
                _triedFallbackBackend = true;
                int fallback = VRVideoRules.GetFallbackBackend(_activeBackend, hasAvPro, hasUnity);
                if (UpdateSyncedResolvedPlaybackStateAsOwner(fallback, _activeFallbackSlot, _activeFallbackIsServerList))
                {
                    RequestCompactSerialization();
                }
                LoadOrDeferBackend(ResolveEffectiveUrl(), fallback, "Switching backend...");
                NotifyUiStateChanged();
                return;
            }

            if (_syncedSlotIndex < 0 && _syncedServerListSlot < 0 && _syncedRoomId < 0 && _syncedDynamicSlot < 0 && !_triedNs8Fallback)
            {
                bool fbIsServerList = false;
                int fbSlot = ResolveNs8FallbackSlotForDirectUrl();
                if (fbSlot < 0 && autoFallbackToNs8OnError && remoteClient != null && remoteClient.HasBakedServerListSlots() &&
                    _syncedUrl != null && !string.IsNullOrEmpty(_syncedUrl.Get()))
                {
                    fbSlot = remoteClient.FindServerListSlotBySourceUrl(_syncedUrl.Get());
                    fbIsServerList = fbSlot >= 0;
                }
                if (fbSlot >= 0 && remoteClient != null)
                {
                    VRCUrl fbUrl = fbIsServerList
                        ? remoteClient.GetServerListSlotUrl(fbSlot)
                        : remoteClient.GetSlotUrl(fbSlot);
                    if (fbUrl != null && !string.IsNullOrEmpty(fbUrl.Get()))
                    {
                        _triedNs8Fallback = true;
                        _activeFallbackSlot = fbSlot;
                        _activeFallbackIsServerList = fbIsServerList;
                        _triedFallbackBackend = false;
                        _errorMessage = "";

                        RefreshActiveTrackMetadata();
                        RequestActiveTrackMediaAssets();

                        int platformDefault = remoteClient.GetPlatformDefaultBackend();
                        int fbBackend = VRVideoRules.ResolveBackend(
                            _syncedBackendOverride,
                            _syncedMediaType,
                            fbUrl.Get(),
                            platformDefault,
                            remoteClient.domainOverrideKeys,
                            remoteClient.domainOverrideBackends,
                            hasAvPro,
                            hasUnity);
                        if (UpdateSyncedResolvedPlaybackStateAsOwner(fbBackend, fbSlot, fbIsServerList))
                        {
                            RequestCompactSerialization();
                        }
                        LoadOrDeferBackend(fbUrl, fbBackend, "Fallback: NS8 Relay...");
                        NotifyUiStateChanged();
                        return;
                    }
                }
            }

            int maxRetries = GetMaxRetries();
            if (_retryCount < maxRetries)
            {
                _retryCount++;
                float delay = GetRetryDelay() * _retryCount;
                _pendingRetryToken = _loadToken;
                _statusMessage = "Retrying (" + _retryCount.ToString() + "/" + maxRetries.ToString() + ")...";
                _errorMessage = "VideoError: " + error.ToString();
                SendCustomEventDelayedSeconds(nameof(_RetryLoad), delay);
            }
            else
            {
                _hasPlaybackFailed = true;
                _lastFailureWasAccessDenied = false;
                _statusMessage = "Playback failed";
                string helperHost = remoteClient != null ? remoteClient.GetFallbackHostDisplay() : "";
                if (_syncedSlotIndex < 0 && _syncedServerListSlot < 0 && _syncedRoomId < 0 && _syncedDynamicSlot < 0 && _activeFallbackSlot < 0)
                {
                    if (_syncedRemoteRoom >= 0 && remoteClient != null)
                    {
                        string portalUrl = remoteClient.GetRoomPortalUrlDisplay(_syncedRemoteRoom);
                        if (!string.IsNullOrEmpty(portalUrl))
                        {
                            _errorMessage = "Direct failed (" + error.ToString() + "). Use QR -> " + portalUrl;
                        }
                        else if (!string.IsNullOrEmpty(helperHost))
                        {
                            _errorMessage = "Direct failed (" + error.ToString() + "). Use Web-Remote Tab or https://" + helperHost;
                        }
                        else
                        {
                            _errorMessage = "Failed after retries (" + error.ToString() + ").";
                        }
                    }
                    else if (!string.IsNullOrEmpty(helperHost))
                    {
                        _errorMessage = "Direct failed (" + error.ToString() + "). Use Web-Remote Tab or https://" + helperHost;
                    }
                    else
                    {
                        _errorMessage = "Failed after retries (" + error.ToString() + ").";
                    }
                }
                else
                {
                    _errorMessage = "Failed after retries (" + error.ToString() + ").";
                }

                if (!_syncedPaused && VRVideoRules.ShouldAutoRecoverOnPlaybackFailure(
                    _lastFailureWasAccessDenied,
                    IsLobbyShutdownActive(),
                    HasServerBackedActiveMedia(),
                    _autoRecoveryAttempts,
                    VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS))
                {
                    _autoRecoveryAttempts++;
                    _lastAutoRecoveryTime = Time.realtimeSinceStartup;
                    float recoverDelay = VRVideoRules.ComputeAutoRecoveryDelaySeconds(_autoRecoveryAttempts);
                    _pendingRetryToken = _loadToken;
                    _statusMessage = "Reconnecting (" + _autoRecoveryAttempts.ToString() + "/" + VRVideoRules.AUTO_RECOVERY_MAX_ATTEMPTS.ToString() + ")...";
                    SendCustomEventDelayedSeconds(nameof(_AutoRecoverLoad), recoverDelay);
                }
            }

            if (_hasPlaybackFailed && screenManager != null)
            {
                screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
            }

            NotifyUiStateChanged();
        }

        public void _AutoRecoverLoad()
        {
            if (_pendingRetryToken != _loadToken ||
                !_hasPlaybackFailed ||
                _isReady ||
                _isLoading ||
                _syncedPaused ||
                IsLobbyShutdownActive())
            {
                return;
            }
            _pendingRetryToken = -1;
            _retryCount = 0;
            _triedFallbackBackend = false;
            StartLocalLoad();
        }

        public void _RetryLoad()
        {
            // Ignore stale retries if a new track/reload started during the backoff window
            if (_pendingRetryToken != _loadToken)
            {
                return;
            }
            _triedFallbackBackend = false;
            StartLocalLoad();
        }

        // ---- Internal Helpers ----

        private int GetLocalPlayerId()
        {
            VRCPlayerApi local = Networking.LocalPlayer;
            return local != null ? local.playerId : 0;
        }

        private string GetLocalPlayerName()
        {
            VRCPlayerApi local = Networking.LocalPlayer;
            return (local != null && !string.IsNullOrEmpty(local.displayName)) ? local.displayName : "Guest";
        }

        private bool IsIdleForAutoStart()
        {
            if (_isReady || _isLoading) return false;
            if (_trackEnded || _hasPlaybackFailed) return true;
            if (_syncedSlotIndex >= 0 || _syncedServerListSlot >= 0) return false;
            if (_syncedDynamicSlot >= 0) return false;
            if (_syncedRoomId >= 0 && _syncedRoomSlot >= 0) return false;
            return _syncedUrl == null || string.IsNullOrEmpty(_syncedUrl.Get());
        }

        private VRCUrl[] ResizeUrlArray(VRCUrl[] src, int newLen)
        {
            if (newLen < 0) newLen = 0;
            VRCUrl[] dst = new VRCUrl[newLen];
            int copyLen = src != null ? (src.Length < newLen ? src.Length : newLen) : 0;
            for (int i = 0; i < copyLen; i++)
            {
                dst[i] = src[i] != null ? src[i] : VRCUrl.Empty;
            }
            for (int i = copyLen; i < newLen; i++)
            {
                dst[i] = VRCUrl.Empty;
            }
            return dst;
        }

        private int[] ResizeIntArray(int[] src, int newLen)
        {
            if (newLen < 0) newLen = 0;
            int[] dst = new int[newLen];
            int copyLen = src != null ? (src.Length < newLen ? src.Length : newLen) : 0;
            for (int i = 0; i < copyLen; i++)
            {
                dst[i] = src[i];
            }
            return dst;
        }

        private string[] ResizeStringArray(string[] src, int newLen)
        {
            if (newLen < 0) newLen = 0;
            string[] dst = new string[newLen];
            int copyLen = src != null ? (src.Length < newLen ? src.Length : newLen) : 0;
            for (int i = 0; i < copyLen; i++)
            {
                dst[i] = src[i] != null ? src[i] : "";
            }
            for (int i = copyLen; i < newLen; i++)
            {
                dst[i] = "";
            }
            return dst;
        }

        private void EnsureQueueCapacity(int neededCount)
        {
            if (neededCount < 0) neededCount = 0;
            if (neededCount > VRVideoRules.MAX_QUEUE_SIZE) neededCount = VRVideoRules.MAX_QUEUE_SIZE;

            if (_queueUrls == null || _queueUrls.Length < neededCount)
            {
                _queueUrls = ResizeUrlArray(_queueUrls, neededCount);
            }
            if (_queueSlots == null || _queueSlots.Length < neededCount)
            {
                int oldLen = _queueSlots != null ? _queueSlots.Length : 0;
                _queueSlots = ResizeIntArray(_queueSlots, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueSlots[i] = -1;
            }
            if (_queueServerListSlots == null || _queueServerListSlots.Length < neededCount)
            {
                int oldLen = _queueServerListSlots != null ? _queueServerListSlots.Length : 0;
                _queueServerListSlots = ResizeIntArray(_queueServerListSlots, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueServerListSlots[i] = -1;
            }
            if (_queueRoomIds == null || _queueRoomIds.Length < neededCount)
            {
                int oldLen = _queueRoomIds != null ? _queueRoomIds.Length : 0;
                _queueRoomIds = ResizeIntArray(_queueRoomIds, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueRoomIds[i] = -1;
            }
            if (_queueRoomSlots == null || _queueRoomSlots.Length < neededCount)
            {
                int oldLen = _queueRoomSlots != null ? _queueRoomSlots.Length : 0;
                _queueRoomSlots = ResizeIntArray(_queueRoomSlots, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueRoomSlots[i] = -1;
            }
            if (_queueDynamicSlots == null || _queueDynamicSlots.Length < neededCount)
            {
                int oldLen = _queueDynamicSlots != null ? _queueDynamicSlots.Length : 0;
                _queueDynamicSlots = ResizeIntArray(_queueDynamicSlots, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueDynamicSlots[i] = -1;
            }
            if (_queueMediaTypes == null || _queueMediaTypes.Length < neededCount)
            {
                int oldLen = _queueMediaTypes != null ? _queueMediaTypes.Length : 0;
                _queueMediaTypes = ResizeIntArray(_queueMediaTypes, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
            }
            if (_queueTitles == null || _queueTitles.Length < neededCount)
            {
                _queueTitles = ResizeStringArray(_queueTitles, neededCount);
            }
            if (_queueOwnerIds == null || _queueOwnerIds.Length < neededCount)
            {
                int oldLen = _queueOwnerIds != null ? _queueOwnerIds.Length : 0;
                _queueOwnerIds = ResizeIntArray(_queueOwnerIds, neededCount);
                for (int i = oldLen; i < neededCount; i++) _queueOwnerIds[i] = -1;
            }
        }

        private void EnsureSkipVoterCapacity(int neededCount)
        {
            if (neededCount < 0) neededCount = 0;
            if (neededCount > VRVideoRules.MAX_QUEUE_SIZE) neededCount = VRVideoRules.MAX_QUEUE_SIZE;
            if (_skipVoterIds == null || _skipVoterIds.Length < neededCount)
            {
                _skipVoterIds = ResizeIntArray(_skipVoterIds, neededCount);
            }
        }

        private void EnsurePendingCapacity(int neededCount)
        {
            if (neededCount < 0) neededCount = 0;
            if (neededCount > VRVideoRules.MAX_PENDING_QUEUE) neededCount = VRVideoRules.MAX_PENDING_QUEUE;

            if (_pendingUrls == null || _pendingUrls.Length < neededCount)
            {
                _pendingUrls = ResizeUrlArray(_pendingUrls, neededCount);
            }
            if (_pendingSlots == null || _pendingSlots.Length < neededCount)
            {
                int oldLen = _pendingSlots != null ? _pendingSlots.Length : 0;
                _pendingSlots = ResizeIntArray(_pendingSlots, neededCount);
                for (int i = oldLen; i < neededCount; i++) _pendingSlots[i] = -1;
            }
            if (_pendingServerListSlots == null || _pendingServerListSlots.Length < neededCount)
            {
                int oldLen = _pendingServerListSlots != null ? _pendingServerListSlots.Length : 0;
                _pendingServerListSlots = ResizeIntArray(_pendingServerListSlots, neededCount);
                for (int i = oldLen; i < neededCount; i++) _pendingServerListSlots[i] = -1;
            }
            if (_pendingTitles == null || _pendingTitles.Length < neededCount)
            {
                _pendingTitles = ResizeStringArray(_pendingTitles, neededCount);
            }
            if (_pendingMediaTypes == null || _pendingMediaTypes.Length < neededCount)
            {
                int oldLen = _pendingMediaTypes != null ? _pendingMediaTypes.Length : 0;
                _pendingMediaTypes = ResizeIntArray(_pendingMediaTypes, neededCount);
                for (int i = oldLen; i < neededCount; i++) _pendingMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
            }
            if (_pendingSubmitters == null || _pendingSubmitters.Length < neededCount)
            {
                _pendingSubmitters = ResizeStringArray(_pendingSubmitters, neededCount);
            }
            if (_pendingSubmitterIds == null || _pendingSubmitterIds.Length < neededCount)
            {
                int oldLen = _pendingSubmitterIds != null ? _pendingSubmitterIds.Length : 0;
                _pendingSubmitterIds = ResizeIntArray(_pendingSubmitterIds, neededCount);
                for (int i = oldLen; i < neededCount; i++) _pendingSubmitterIds[i] = -1;
            }
        }

        private void EnsureQueueArrays()
        {
            if (_queueCount < 0) _queueCount = 0;
            if (_queueCount > VRVideoRules.MAX_QUEUE_SIZE) _queueCount = VRVideoRules.MAX_QUEUE_SIZE;
            if (_skipVoterCount < 0) _skipVoterCount = 0;
            if (_skipVoterCount > VRVideoRules.MAX_QUEUE_SIZE) _skipVoterCount = VRVideoRules.MAX_QUEUE_SIZE;
            if (_pendingCount < 0) _pendingCount = 0;
            if (_pendingCount > VRVideoRules.MAX_PENDING_QUEUE) _pendingCount = VRVideoRules.MAX_PENDING_QUEUE;

            EnsureQueueCapacity(_queueCount);
            EnsureSkipVoterCapacity(_skipVoterCount);
            EnsurePendingCapacity(_pendingCount);

            for (int i = 0; i < _queueCount; i++)
            {
                if (_queueUrls[i] == null) _queueUrls[i] = VRCUrl.Empty;
                if (_queueTitles[i] == null) _queueTitles[i] = "";
            }

            for (int i = 0; i < _pendingCount; i++)
            {
                if (_pendingUrls[i] == null) _pendingUrls[i] = VRCUrl.Empty;
                if (_pendingTitles[i] == null) _pendingTitles[i] = "";
                if (_pendingSubmitters[i] == null) _pendingSubmitters[i] = "";
            }

            if (_syncedTitle == null) _syncedTitle = "";
            if (_syncedMaintenanceMessage == null) _syncedMaintenanceMessage = "";
        }

        private void CompactSyncedArrays()
        {
            if (_queueCount < 0) _queueCount = 0;
            if (_queueCount > VRVideoRules.MAX_QUEUE_SIZE) _queueCount = VRVideoRules.MAX_QUEUE_SIZE;
            if (_skipVoterCount < 0) _skipVoterCount = 0;
            if (_skipVoterCount > VRVideoRules.MAX_QUEUE_SIZE) _skipVoterCount = VRVideoRules.MAX_QUEUE_SIZE;
            if (_pendingCount < 0) _pendingCount = 0;
            if (_pendingCount > VRVideoRules.MAX_PENDING_QUEUE) _pendingCount = VRVideoRules.MAX_PENDING_QUEUE;

            _syncedTitle = VRVideoRules.TrimSyncedTitle(_syncedTitle, 80);
            _syncedMaintenanceMessage = VRVideoRules.TrimSyncedTitle(_syncedMaintenanceMessage, 240);
            if (_syncedSlotIndex >= 0 || _syncedServerListSlot >= 0 || _syncedRoomId >= 0 || _syncedDynamicSlot >= 0)
            {
                _syncedUrl = VRCUrl.Empty;
            }
            else if (_syncedUrl == null)
            {
                _syncedUrl = VRCUrl.Empty;
            }

            if (_queueUrls == null || _queueUrls.Length != _queueCount) _queueUrls = ResizeUrlArray(_queueUrls, _queueCount);
            if (_queueSlots == null || _queueSlots.Length != _queueCount)
            {
                int oldLen = _queueSlots != null ? _queueSlots.Length : 0;
                _queueSlots = ResizeIntArray(_queueSlots, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueSlots[i] = -1;
            }
            if (_queueServerListSlots == null || _queueServerListSlots.Length != _queueCount)
            {
                int oldLen = _queueServerListSlots != null ? _queueServerListSlots.Length : 0;
                _queueServerListSlots = ResizeIntArray(_queueServerListSlots, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueServerListSlots[i] = -1;
            }
            if (_queueRoomIds == null || _queueRoomIds.Length != _queueCount)
            {
                int oldLen = _queueRoomIds != null ? _queueRoomIds.Length : 0;
                _queueRoomIds = ResizeIntArray(_queueRoomIds, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueRoomIds[i] = -1;
            }
            if (_queueRoomSlots == null || _queueRoomSlots.Length != _queueCount)
            {
                int oldLen = _queueRoomSlots != null ? _queueRoomSlots.Length : 0;
                _queueRoomSlots = ResizeIntArray(_queueRoomSlots, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueRoomSlots[i] = -1;
            }
            if (_queueDynamicSlots == null || _queueDynamicSlots.Length != _queueCount)
            {
                int oldLen = _queueDynamicSlots != null ? _queueDynamicSlots.Length : 0;
                _queueDynamicSlots = ResizeIntArray(_queueDynamicSlots, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueDynamicSlots[i] = -1;
            }
            if (_queueMediaTypes == null || _queueMediaTypes.Length != _queueCount)
            {
                int oldLen = _queueMediaTypes != null ? _queueMediaTypes.Length : 0;
                _queueMediaTypes = ResizeIntArray(_queueMediaTypes, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
            }
            if (_queueTitles == null || _queueTitles.Length != _queueCount) _queueTitles = ResizeStringArray(_queueTitles, _queueCount);
            if (_queueOwnerIds == null || _queueOwnerIds.Length != _queueCount)
            {
                int oldLen = _queueOwnerIds != null ? _queueOwnerIds.Length : 0;
                _queueOwnerIds = ResizeIntArray(_queueOwnerIds, _queueCount);
                for (int i = oldLen; i < _queueCount; i++) _queueOwnerIds[i] = -1;
            }

            for (int i = 0; i < _queueCount; i++)
            {
                if (_queueSlots[i] >= 0 || _queueServerListSlots[i] >= 0 || _queueRoomIds[i] >= 0 || _queueDynamicSlots[i] >= 0)
                {
                    _queueUrls[i] = VRCUrl.Empty;
                }
                else if (_queueUrls[i] == null)
                {
                    _queueUrls[i] = VRCUrl.Empty;
                }
                _queueTitles[i] = VRVideoRules.TrimSyncedTitle(_queueTitles[i], 80);
            }

            if (_skipVoterIds == null || _skipVoterIds.Length != _skipVoterCount)
            {
                _skipVoterIds = ResizeIntArray(_skipVoterIds, _skipVoterCount);
            }

            if (_pendingUrls == null || _pendingUrls.Length != _pendingCount) _pendingUrls = ResizeUrlArray(_pendingUrls, _pendingCount);
            if (_pendingSlots == null || _pendingSlots.Length != _pendingCount)
            {
                int oldLen = _pendingSlots != null ? _pendingSlots.Length : 0;
                _pendingSlots = ResizeIntArray(_pendingSlots, _pendingCount);
                for (int i = oldLen; i < _pendingCount; i++) _pendingSlots[i] = -1;
            }
            if (_pendingServerListSlots == null || _pendingServerListSlots.Length != _pendingCount)
            {
                int oldLen = _pendingServerListSlots != null ? _pendingServerListSlots.Length : 0;
                _pendingServerListSlots = ResizeIntArray(_pendingServerListSlots, _pendingCount);
                for (int i = oldLen; i < _pendingCount; i++) _pendingServerListSlots[i] = -1;
            }
            if (_pendingTitles == null || _pendingTitles.Length != _pendingCount) _pendingTitles = ResizeStringArray(_pendingTitles, _pendingCount);
            if (_pendingMediaTypes == null || _pendingMediaTypes.Length != _pendingCount)
            {
                int oldLen = _pendingMediaTypes != null ? _pendingMediaTypes.Length : 0;
                _pendingMediaTypes = ResizeIntArray(_pendingMediaTypes, _pendingCount);
                for (int i = oldLen; i < _pendingCount; i++) _pendingMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
            }
            if (_pendingSubmitters == null || _pendingSubmitters.Length != _pendingCount) _pendingSubmitters = ResizeStringArray(_pendingSubmitters, _pendingCount);
            if (_pendingSubmitterIds == null || _pendingSubmitterIds.Length != _pendingCount)
            {
                int oldLen = _pendingSubmitterIds != null ? _pendingSubmitterIds.Length : 0;
                _pendingSubmitterIds = ResizeIntArray(_pendingSubmitterIds, _pendingCount);
                for (int i = oldLen; i < _pendingCount; i++) _pendingSubmitterIds[i] = -1;
            }

            for (int i = 0; i < _pendingCount; i++)
            {
                if (_pendingSlots[i] >= 0 || _pendingServerListSlots[i] >= 0)
                {
                    _pendingUrls[i] = VRCUrl.Empty;
                }
                else if (_pendingUrls[i] == null)
                {
                    _pendingUrls[i] = VRCUrl.Empty;
                }
                _pendingTitles[i] = VRVideoRules.TrimSyncedTitle(_pendingTitles[i], 80);
                _pendingSubmitters[i] = VRVideoRules.TrimSyncedTitle(_pendingSubmitters[i], 80);
            }
        }

        private void RequestCompactSerialization()
        {
            CompactSyncedArrays();
            if (!_wasOwnerBeforeMutate || !Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = true;
                if (!_pendingOwnershipVerifyScheduled)
                {
                    _pendingOwnershipVerifyScheduled = true;
                    SendCustomEventDelayedSeconds(nameof(_VerifyPendingOwnershipSerialization), 0.35f);
                }
            }
            else
            {
                _pendingOwnershipSerialization = false;
            }
            _wasOwnerBeforeMutate = Networking.IsOwner(gameObject);
            RequestSerialization();
        }

        private void ResetResolvedPlaybackState()
        {
            _syncedResolvedFallbackNonce = -1;
            _syncedResolvedFallbackSlot = -1;
            _syncedResolvedFallbackIsServerList = false;
            _syncedResolvedBackend = VRVideoRules.BACKEND_AUTO;
        }

        private bool UpdateSyncedResolvedPlaybackStateAsOwner(int backendId, int fallbackSlot, bool fallbackIsServerList)
        {
            if (!Networking.IsOwner(gameObject)) return false;
            int targetSlot = fallbackSlot >= 0 ? fallbackSlot : -1;
            bool targetIsSl = targetSlot >= 0 && fallbackIsServerList;
            if (_syncedResolvedFallbackNonce == _syncedPlaybackNonce &&
                _syncedResolvedFallbackSlot == targetSlot &&
                _syncedResolvedFallbackIsServerList == targetIsSl &&
                _syncedResolvedBackend == backendId)
            {
                return false;
            }

            _syncedResolvedFallbackNonce = _syncedPlaybackNonce;
            _syncedResolvedFallbackSlot = targetSlot;
            _syncedResolvedFallbackIsServerList = targetIsSl;
            _syncedResolvedBackend = backendId;
            return true;
        }

        private void AdvancePlaybackNonce()
        {
            _syncedPlaybackNonce++;
            _syncedAbLoopStart = -1f;
            _syncedAbLoopEnd = -1f;
            _lastAbLoopWrapTime = -10f;
            ResetResolvedPlaybackState();
            ResetSkipVotes();
        }

        private void ClearActiveKaraokeMetadata()
        {
            _syncedActiveSinger = "";
            _syncedActivePitchSemitones = 0;
            _syncedActivePlaybackSpeed = 1.0f;
            _syncedActiveVocalReduce = false;
        }

        private void PopulateActiveKaraokeMetadataFromRoom(int roomId, int roomSlot, int dynSlot)
        {
            ClearActiveKaraokeMetadata();
            if (remoteClient == null || remoteClient.roomStateId != roomId || remoteClient.roomStateItemCount <= 0)
            {
                return;
            }

            int matchIdx = -1;
            int count = remoteClient.roomStateItemCount;
            for (int i = 0; i < count; i++)
            {
                bool dynMatch = dynSlot >= 0 &&
                    remoteClient.roomStateItemDynSlots != null &&
                    i < remoteClient.roomStateItemDynSlots.Length &&
                    remoteClient.roomStateItemDynSlots[i] == dynSlot;
                bool slotMatch = dynSlot < 0 &&
                    roomSlot >= 0 &&
                    remoteClient.roomStateItemSlots != null &&
                    i < remoteClient.roomStateItemSlots.Length &&
                    remoteClient.roomStateItemSlots[i] == roomSlot;
                if (dynMatch || slotMatch)
                {
                    matchIdx = i;
                    break;
                }
            }

            if (matchIdx < 0)
            {
                return;
            }

            if (remoteClient.roomStateItemSubmitters != null && matchIdx < remoteClient.roomStateItemSubmitters.Length)
            {
                _syncedActiveSinger = remoteClient.roomStateItemSubmitters[matchIdx] != null
                    ? remoteClient.roomStateItemSubmitters[matchIdx]
                    : "";
            }
            if (remoteClient.roomStateItemPitchSemitones != null && matchIdx < remoteClient.roomStateItemPitchSemitones.Length)
            {
                _syncedActivePitchSemitones = remoteClient.roomStateItemPitchSemitones[matchIdx];
            }
            if (remoteClient.roomStateItemPlaybackSpeeds != null && matchIdx < remoteClient.roomStateItemPlaybackSpeeds.Length)
            {
                float spd = remoteClient.roomStateItemPlaybackSpeeds[matchIdx];
                _syncedActivePlaybackSpeed = (spd > 0.1f && !float.IsNaN(spd) && !float.IsInfinity(spd)) ? spd : 1.0f;
            }
            if (remoteClient.roomStateItemVocalReduces != null && matchIdx < remoteClient.roomStateItemVocalReduces.Length)
            {
                _syncedActiveVocalReduce = remoteClient.roomStateItemVocalReduces[matchIdx];
            }
        }

        private void ReenqueueActiveTrackToTail()
        {
            EnsureQueueArrays();
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            bool hasRoom = _syncedRoomId >= 0 && (_syncedRoomSlot >= 0 || _syncedDynamicSlot >= 0);
            bool hasSl = _syncedServerListSlot >= 0;
            bool hasCat = _syncedSlotIndex >= 0;
            bool hasUrl = _syncedUrl != null && !string.IsNullOrEmpty(_syncedUrl.Get());
            if (!hasRoom && !hasSl && !hasCat && !hasUrl) return;

            int idx = _queueCount;
            EnsureQueueCapacity(idx + 1);
            _queueUrls[idx] = (hasRoom || hasSl || hasCat) ? VRCUrl.Empty : (hasUrl ? _syncedUrl : VRCUrl.Empty);
            _queueSlots[idx] = _syncedSlotIndex;
            _queueServerListSlots[idx] = _syncedServerListSlot;
            _queueRoomIds[idx] = _syncedRoomId;
            _queueRoomSlots[idx] = _syncedRoomSlot;
            _queueDynamicSlots[idx] = _syncedDynamicSlot;
            _queueMediaTypes[idx] = _syncedMediaType;
            _queueTitles[idx] = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(_syncedTitle) ? "Track" : _syncedTitle, 80);
            _queueOwnerIds[idx] = _lastPlayedOwnerId;
            _queueCount++;
        }

        private void ResetSkipVotes()
        {
            _skipVoterCount = 0;
            _skipVoterIds = new int[0];
        }

        private bool HasPlayerVotedSkip(int playerId)
        {
            if (_skipVoterIds == null || _skipVoterCount <= 0) return false;
            int limit = _skipVoterCount < _skipVoterIds.Length ? _skipVoterCount : _skipVoterIds.Length;
            for (int i = 0; i < limit; i++)
            {
                if (_skipVoterIds[i] == playerId)
                {
                    return true;
                }
            }
            return false;
        }

        private int CollectActivePlayerIds()
        {
            int count = VRCPlayerApi.GetPlayerCount();
            if (count <= 0) return 0;

            if (_playerCache == null || _playerCache.Length < count)
            {
                _playerCache = new VRCPlayerApi[count];
            }
            if (_activePlayerIdCache == null || _activePlayerIdCache.Length < count)
            {
                _activePlayerIdCache = new int[count];
            }

            VRCPlayerApi.GetPlayers(_playerCache);
            int valid = 0;
            for (int i = 0; i < count; i++)
            {
                VRCPlayerApi p = _playerCache[i];
                if (Utilities.IsValid(p))
                {
                    _activePlayerIdCache[valid] = p.playerId;
                    valid++;
                }
            }
            return valid;
        }

        private void CompactSkipVoters()
        {
            if (_skipVoterCount <= 0 || _skipVoterIds == null) return;
            int activeCount = CollectActivePlayerIds();
            if (activeCount <= 0) return;

            int write = 0;
            for (int i = 0; i < _skipVoterCount && i < _skipVoterIds.Length; i++)
            {
                int vid = _skipVoterIds[i];
                bool isActive = false;
                for (int j = 0; j < activeCount; j++)
                {
                    if (_activePlayerIdCache[j] == vid)
                    {
                        isActive = true;
                        break;
                    }
                }
                if (isActive)
                {
                    bool dup = false;
                    for (int k = 0; k < write; k++)
                    {
                        if (_skipVoterIds[k] == vid)
                        {
                            dup = true;
                            break;
                        }
                    }
                    if (!dup)
                    {
                        _skipVoterIds[write] = vid;
                        write++;
                    }
                }
            }

            for (int i = write; i < _skipVoterCount && i < _skipVoterIds.Length; i++)
            {
                _skipVoterIds[i] = 0;
            }
            _skipVoterCount = write;
        }

        private void EvaluateSkipQuorumAsOwner()
        {
            if (!Networking.IsOwner(gameObject) || IsIdleForAutoStart()) return;
            CompactSkipVoters();

            if (GetSkipVoteCount() >= GetSkipVotesNeeded())
            {
                if (_queueCount > 0)
                {
                    PlayNextInQueueInternal();
                }
                else
                {
                    StopPlaybackInternal();
                }
            }
            else
            {
                RequestCompactSerialization();
                NotifyUiStateChanged();
            }
        }

        private void SubmitPendingInternal(VRCUrl url, int slot, int serverListSlot, string title, int mediaType)
        {
            EnsureQueueArrays();
            if (_pendingCount >= VRVideoRules.MAX_PENDING_QUEUE)
            {
                _statusMessage = "Approval queue full (" + VRVideoRules.MAX_PENDING_QUEUE.ToString() + ")";
                NotifyUiStateChanged();
                return;
            }

            TakeOwnership();
            int idx = _pendingCount;
            EnsurePendingCapacity(idx + 1);
            _pendingUrls[idx] = (slot >= 0 || serverListSlot >= 0) ? VRCUrl.Empty : (url != null ? url : VRCUrl.Empty);
            _pendingSlots[idx] = slot;
            _pendingServerListSlots[idx] = serverListSlot;
            _pendingTitles[idx] = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? "Pending Item" : title, 80);
            _pendingMediaTypes[idx] = mediaType;
            _pendingSubmitters[idx] = VRVideoRules.TrimSyncedTitle(GetLocalPlayerName(), 80);
            _pendingSubmitterIds[idx] = GetLocalPlayerId();
            _pendingCount++;

            _statusMessage = "Submitted for approval (" + _pendingCount.ToString() + ")";
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        private void RemovePendingAt(int index)
        {
            EnsureQueueArrays();
            if (index < 0 || index >= _pendingCount) return;
            for (int i = index + 1; i < _pendingCount; i++)
            {
                if (_pendingUrls != null && i < _pendingUrls.Length) _pendingUrls[i - 1] = _pendingUrls[i];
                if (_pendingSlots != null && i < _pendingSlots.Length) _pendingSlots[i - 1] = _pendingSlots[i];
                if (_pendingServerListSlots != null && i < _pendingServerListSlots.Length) _pendingServerListSlots[i - 1] = _pendingServerListSlots[i];
                if (_pendingTitles != null && i < _pendingTitles.Length) _pendingTitles[i - 1] = _pendingTitles[i];
                if (_pendingMediaTypes != null && i < _pendingMediaTypes.Length) _pendingMediaTypes[i - 1] = _pendingMediaTypes[i];
                if (_pendingSubmitters != null && i < _pendingSubmitters.Length) _pendingSubmitters[i - 1] = _pendingSubmitters[i];
                if (_pendingSubmitterIds != null && i < _pendingSubmitterIds.Length) _pendingSubmitterIds[i - 1] = _pendingSubmitterIds[i];
            }
            _pendingCount--;
            if (_pendingUrls != null && _pendingCount < _pendingUrls.Length) _pendingUrls[_pendingCount] = VRCUrl.Empty;
            if (_pendingSlots != null && _pendingCount < _pendingSlots.Length) _pendingSlots[_pendingCount] = -1;
            if (_pendingServerListSlots != null && _pendingCount < _pendingServerListSlots.Length) _pendingServerListSlots[_pendingCount] = -1;
            if (_pendingTitles != null && _pendingCount < _pendingTitles.Length) _pendingTitles[_pendingCount] = "";
            if (_pendingMediaTypes != null && _pendingCount < _pendingMediaTypes.Length) _pendingMediaTypes[_pendingCount] = VRVideoRules.MEDIA_VIDEO;
            if (_pendingSubmitters != null && _pendingCount < _pendingSubmitters.Length) _pendingSubmitters[_pendingCount] = "";
            if (_pendingSubmitterIds != null && _pendingCount < _pendingSubmitterIds.Length) _pendingSubmitterIds[_pendingCount] = -1;
        }

        private void EnqueueDirectUrlInternal(VRCUrl url, string title, int mediaType, int ownerId)
        {
            if (url == null || string.IsNullOrEmpty(url.Get())) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            if (IsIdleForAutoStart())
            {
                PlayDirectUrlInternal(url, title, mediaType, VRVideoRules.BACKEND_AUTO, -1, ownerId);
                return;
            }

            TakeOwnership();
            int idx = _queueCount;
            EnsureQueueCapacity(idx + 1);
            _queueUrls[idx] = url;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = -1;
            _queueRoomIds[idx] = -1;
            _queueRoomSlots[idx] = -1;
            _queueDynamicSlots[idx] = -1;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? url.Get() : title, 80);
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        private void EnqueueRemoteSlotInternal(int slotIndex, int ownerId)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SLOTS) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            if (IsIdleForAutoStart())
            {
                PlayRemoteSlotInternal(slotIndex, ownerId);
                return;
            }

            string title = "Slot " + slotIndex.ToString();
            int mType = VRVideoRules.MEDIA_VIDEO;
            int trackIdx = remoteClient.FindTrackIndexBySlot(slotIndex);
            if (trackIdx >= 0)
            {
                title = remoteClient.trackTitles[trackIdx];
                mType = remoteClient.trackMediaTypes[trackIdx];
            }

            TakeOwnership();
            int idx = _queueCount;
            EnsureQueueCapacity(idx + 1);
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = slotIndex;
            _queueServerListSlots[idx] = -1;
            _queueRoomIds[idx] = -1;
            _queueRoomSlots[idx] = -1;
            _queueDynamicSlots[idx] = -1;
            _queueMediaTypes[idx] = mType;
            _queueTitles[idx] = VRVideoRules.TrimSyncedTitle(title, 80);
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        private void EnqueueServerListSlotInternal(int slotIndex, string title, int mediaType, int preferredBackend, int ownerId)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            if (IsIdleForAutoStart())
            {
                PlayServerListSlotInternal(slotIndex, title, mediaType, preferredBackend, ownerId);
                return;
            }

            TakeOwnership();
            int idx = _queueCount;
            EnsureQueueCapacity(idx + 1);
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = slotIndex;
            _queueRoomIds[idx] = -1;
            _queueRoomSlots[idx] = -1;
            _queueDynamicSlots[idx] = -1;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title, 80);
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        private void EnqueueRoomSlotInternal(int roomId, int roomSlot, int dynSlot, string title, int mediaType, int preferredBackend, int ownerId)
        {
            if (remoteClient == null) return;
            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;
            if (dynSlot < 0 || dynSlot >= VRVideoRules.MAX_DYNAMIC_SLOTS) dynSlot = -1;
            if (roomSlot < 0 && dynSlot < 0) return;
            if (roomSlot >= VRVideoRules.MAX_ROOM_SLOTS) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            if (IsIdleForAutoStart())
            {
                PlayRoomSlotInternal(roomId, roomSlot, dynSlot, title, mediaType, preferredBackend, ownerId);
                return;
            }

            TakeOwnership();
            int idx = _queueCount;
            EnsureQueueCapacity(idx + 1);
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = -1;
            _queueRoomIds[idx] = roomId;
            _queueRoomSlots[idx] = roomSlot;
            _queueDynamicSlots[idx] = dynSlot;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? ("Room #" + VRVideoRules.FormatRoomNumber(roomId) + " Slot " + (roomSlot >= 0 ? roomSlot : dynSlot).ToString()) : title, 80);
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestCompactSerialization();
            NotifyUiStateChanged();
        }

        private void PlayRemoteSlotInternal(int slotIndex, int ownerId)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SLOTS) return;
            EnsureQueueArrays();

            string title = "Slot " + slotIndex.ToString();
            int mType = VRVideoRules.MEDIA_VIDEO;
            int prefBackend = VRVideoRules.BACKEND_AUTO;

            int trackIdx = remoteClient.FindTrackIndexBySlot(slotIndex);
            if (trackIdx >= 0)
            {
                title = remoteClient.trackTitles[trackIdx];
                mType = remoteClient.trackMediaTypes[trackIdx];
                prefBackend = remoteClient.trackPreferredBackends[trackIdx];
            }

            TakeOwnership();
            _syncedSlotIndex = slotIndex;
            _syncedServerListSlot = -1;
            _syncedRoomId = -1;
            _syncedRoomSlot = -1;
            _syncedDynamicSlot = -1;
            _syncedUrl = VRCUrl.Empty;
            _syncedMediaType = mType;
            _syncedBackendOverride = prefBackend;
            _syncedTitle = VRVideoRules.TrimSyncedTitle(title, 80);
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            ClearActiveKaraokeMetadata();
            AdvancePlaybackNonce();
            _pendingOwnerStartAnchor = true;
            _pendingOwnerStartAnchorNonce = _syncedPlaybackNonce;
            CommitAndApply();
        }

        private void PlayServerListSlotInternal(int slotIndex, string title, int mediaType, int preferredBackend, int ownerId)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS) return;
            EnsureQueueArrays();

            TakeOwnership();
            _syncedSlotIndex = -1;
            _syncedServerListSlot = slotIndex;
            _syncedRoomId = -1;
            _syncedRoomSlot = -1;
            _syncedDynamicSlot = -1;
            _syncedUrl = VRCUrl.Empty;
            _syncedMediaType = mediaType;
            _syncedBackendOverride = preferredBackend;
            _syncedTitle = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title, 80);
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            ClearActiveKaraokeMetadata();
            AdvancePlaybackNonce();
            _pendingOwnerStartAnchor = true;
            _pendingOwnerStartAnchorNonce = _syncedPlaybackNonce;
            CommitAndApply();
        }

        private void PlayRoomSlotInternal(int roomId, int roomSlot, int dynSlot, string title, int mediaType, int preferredBackend, int ownerId)
        {
            if (remoteClient == null) return;
            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;
            if (dynSlot < 0 || dynSlot >= VRVideoRules.MAX_DYNAMIC_SLOTS) dynSlot = -1;
            if (roomSlot < 0 && dynSlot < 0) return;
            if (roomSlot >= VRVideoRules.MAX_ROOM_SLOTS) return;
            EnsureQueueArrays();

            TakeOwnership();
            _syncedSlotIndex = -1;
            _syncedServerListSlot = -1;
            _syncedRoomId = roomId;
            _syncedRoomSlot = roomSlot;
            _syncedDynamicSlot = dynSlot;
            _syncedUrl = VRCUrl.Empty;
            _syncedMediaType = mediaType;
            _syncedBackendOverride = preferredBackend;
            _syncedTitle = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? ("Room #" + VRVideoRules.FormatRoomNumber(roomId) + " Slot " + (roomSlot >= 0 ? roomSlot : dynSlot).ToString()) : title, 80);
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            PopulateActiveKaraokeMetadataFromRoom(roomId, roomSlot, dynSlot);
            AdvancePlaybackNonce();
            _pendingOwnerStartAnchor = true;
            _pendingOwnerStartAnchorNonce = _syncedPlaybackNonce;
            CommitAndApply();
        }

        private void PlayNextInQueueInternal()
        {
            if (_queueCount <= 0) return;
            EnsureQueueArrays();

            int pickIdx = VRVideoRules.SelectNextQueueIndex(_queueOwnerIds, _queueCount, _lastPlayedOwnerId, _syncedFairQueueEnabled);
            if (pickIdx < 0 || pickIdx >= _queueCount) return;

            VRCUrl nextUrl = (_queueUrls != null && pickIdx < _queueUrls.Length) ? _queueUrls[pickIdx] : VRCUrl.Empty;
            int nextSlot = (_queueSlots != null && pickIdx < _queueSlots.Length) ? _queueSlots[pickIdx] : -1;
            int nextServerListSlot = (_queueServerListSlots != null && pickIdx < _queueServerListSlots.Length) ? _queueServerListSlots[pickIdx] : -1;
            int nextRoomId = (_queueRoomIds != null && pickIdx < _queueRoomIds.Length) ? _queueRoomIds[pickIdx] : -1;
            int nextRoomSlot = (_queueRoomSlots != null && pickIdx < _queueRoomSlots.Length) ? _queueRoomSlots[pickIdx] : -1;
            int nextDynamicSlot = (_queueDynamicSlots != null && pickIdx < _queueDynamicSlots.Length) ? _queueDynamicSlots[pickIdx] : -1;
            int nextMediaType = (_queueMediaTypes != null && pickIdx < _queueMediaTypes.Length) ? _queueMediaTypes[pickIdx] : VRVideoRules.MEDIA_VIDEO;
            string nextTitle = (_queueTitles != null && pickIdx < _queueTitles.Length) ? _queueTitles[pickIdx] : "";
            int nextOwnerId = (_queueOwnerIds != null && pickIdx < _queueOwnerIds.Length) ? _queueOwnerIds[pickIdx] : -1;

            TakeOwnership();
            for (int i = pickIdx + 1; i < _queueCount; i++)
            {
                if (_queueUrls != null && i < _queueUrls.Length) _queueUrls[i - 1] = _queueUrls[i];
                if (_queueSlots != null && i < _queueSlots.Length) _queueSlots[i - 1] = _queueSlots[i];
                if (_queueServerListSlots != null && i < _queueServerListSlots.Length) _queueServerListSlots[i - 1] = _queueServerListSlots[i];
                if (_queueRoomIds != null && i < _queueRoomIds.Length) _queueRoomIds[i - 1] = _queueRoomIds[i];
                if (_queueRoomSlots != null && i < _queueRoomSlots.Length) _queueRoomSlots[i - 1] = _queueRoomSlots[i];
                if (_queueDynamicSlots != null && i < _queueDynamicSlots.Length) _queueDynamicSlots[i - 1] = _queueDynamicSlots[i];
                if (_queueMediaTypes != null && i < _queueMediaTypes.Length) _queueMediaTypes[i - 1] = _queueMediaTypes[i];
                if (_queueTitles != null && i < _queueTitles.Length) _queueTitles[i - 1] = _queueTitles[i];
                if (_queueOwnerIds != null && i < _queueOwnerIds.Length) _queueOwnerIds[i - 1] = _queueOwnerIds[i];
            }
            _queueCount = VRVideoRules.ShiftQueueOnPop(_queueCount);
            if (_queueUrls != null && _queueCount < _queueUrls.Length) _queueUrls[_queueCount] = VRCUrl.Empty;
            if (_queueSlots != null && _queueCount < _queueSlots.Length) _queueSlots[_queueCount] = -1;
            if (_queueServerListSlots != null && _queueCount < _queueServerListSlots.Length) _queueServerListSlots[_queueCount] = -1;
            if (_queueRoomIds != null && _queueCount < _queueRoomIds.Length) _queueRoomIds[_queueCount] = -1;
            if (_queueRoomSlots != null && _queueCount < _queueRoomSlots.Length) _queueRoomSlots[_queueCount] = -1;
            if (_queueDynamicSlots != null && _queueCount < _queueDynamicSlots.Length) _queueDynamicSlots[_queueCount] = -1;
            if (_queueMediaTypes != null && _queueCount < _queueMediaTypes.Length) _queueMediaTypes[_queueCount] = VRVideoRules.MEDIA_VIDEO;
            if (_queueTitles != null && _queueCount < _queueTitles.Length) _queueTitles[_queueCount] = "";
            if (_queueOwnerIds != null && _queueCount < _queueOwnerIds.Length) _queueOwnerIds[_queueCount] = -1;

            if (nextRoomId >= 0 && (nextRoomSlot >= 0 || nextDynamicSlot >= 0))
            {
                PlayRoomSlotInternal(nextRoomId, nextRoomSlot, nextDynamicSlot, nextTitle, nextMediaType, VRVideoRules.BACKEND_AUTO, nextOwnerId);
            }
            else if (nextServerListSlot >= 0)
            {
                PlayServerListSlotInternal(nextServerListSlot, nextTitle, nextMediaType, VRVideoRules.BACKEND_AUTO, nextOwnerId);
            }
            else if (nextSlot >= 0)
            {
                PlayRemoteSlotInternal(nextSlot, nextOwnerId);
            }
            else if (nextUrl != null && !string.IsNullOrEmpty(nextUrl.Get()))
            {
                PlayDirectUrlInternal(nextUrl, nextTitle, nextMediaType, VRVideoRules.BACKEND_AUTO, -1, nextOwnerId);
            }
            else
            {
                RequestCompactSerialization();
                NotifyUiStateChanged();
            }
        }

        private void PlayDirectUrlInternal(VRCUrl url, string title, int mediaType, int backendOverride, int localPlaylistIndex, int ownerId)
        {
            EnsureQueueArrays();
            TakeOwnership();
            _activeLocalPlaylistIndex = localPlaylistIndex;
            _syncedSlotIndex = -1;
            _syncedServerListSlot = -1;
            _syncedRoomId = -1;
            _syncedRoomSlot = -1;
            _syncedDynamicSlot = -1;
            _syncedUrl = url;
            _syncedTitle = VRVideoRules.TrimSyncedTitle(string.IsNullOrEmpty(title) ? url.Get() : title, 80);
            _syncedMediaType = mediaType;
            _syncedBackendOverride = backendOverride;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            ClearActiveKaraokeMetadata();
            AdvancePlaybackNonce();
            _pendingOwnerStartAnchor = true;
            _pendingOwnerStartAnchorNonce = _syncedPlaybackNonce;
            CommitAndApply();
        }

        private void StopPlaybackInternal()
        {
            _hasPlaybackFailed = false;
            _pendingOwnerStartAnchor = false;
            _pendingOwnerStartAnchorNonce = -1;
            TakeOwnership();
            _syncedSlotIndex = -1;
            _syncedServerListSlot = -1;
            _syncedRoomId = -1;
            _syncedRoomSlot = -1;
            _syncedDynamicSlot = -1;
            _syncedUrl = VRCUrl.Empty;
            _syncedTitle = "";
            _syncedPaused = true;
            _syncedPauseTime = 0f;
            ClearActiveKaraokeMetadata();
            if (audioLinkBridge != null)
            {
                audioLinkBridge.TriggerFadeOut();
            }
            AdvancePlaybackNonce();
            CommitAndApply();
            EvaluateAndDispatchCreatorStateEvents();
        }

        private void SeekSecondsInternal(float targetSeconds)
        {
            if (targetSeconds < 0f) targetSeconds = 0f;

            _pendingOwnerStartAnchor = false;
            _pendingOwnerStartAnchorNonce = -1;
            TakeOwnership();
            _syncedPauseTime = targetSeconds;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds() - (double)targetSeconds;
            _syncedSeekNonce++;
            _localSeekNonce = _syncedSeekNonce;
            RequestCompactSerialization();

            if (_activePlayer != null && _isReady)
            {
                _lastDriftSeekTime = Time.realtimeSinceStartup;
                _activePlayer.SetTime(targetSeconds);
            }
            NotifyUiStateChanged();
        }

        private void CheckSponsorAutoSkip(float currentTime, float duration)
        {
            if (_activeSkipCount <= 0 || _activeSkipStarts == null || _activeSkipEnds == null) return;
            float skipEnd = VRVideoRules.FindActiveSkipSegment(_activeSkipStarts, _activeSkipEnds, _activeSkipCount, currentTime);
            if (skipEnd <= 0f) return;

            if (Mathf.Abs(skipEnd - _lastAutoSkippedEnd) <= 0.25f) return;
            _lastAutoSkippedEnd = skipEnd;

            float target = skipEnd;
            if (duration > 0.5f && !float.IsInfinity(duration) && target > duration - 0.1f)
            {
                target = duration - 0.1f;
            }
            SeekSecondsInternal(target);
        }

        private void ApplyVisualizerModeLocally()
        {
            if (screenManager == null) return;
            int targetMode = GetVisualizerMode();
            if (screenManager.GetVisualizerMode() != targetMode)
            {
                screenManager.SetVisualizerMode(targetMode);
            }
        }

        private void ApplyAmbilightPresetToDrivers()
        {
            int targetPreset = GetAmbilightPreset();
            if (ambilightDriver != null)
            {
                ambilightDriver.SetAmbilightPreset(targetPreset);
            }
            if (screenManager != null)
            {
                screenManager.SetAmbilightPreset(targetPreset);
            }
            if (targetPreset != _lastCreatorAmbilightPreset)
            {
                _lastCreatorAmbilightPreset = targetPreset;
                NotifyCreatorEvent("OnVRVideoAmbilightPresetChanged");
            }
        }

        private void ApplyDisplayModesLocally()
        {
            ApplyVisualizerModeLocally();
            ApplyAmbilightPresetToDrivers();
            if (screenManager == null) return;
            int targetStereo = GetStereoMode();
            if (screenManager.GetStereoMode() != targetStereo)
            {
                screenManager.SetStereoMode(targetStereo);
            }
            int targetAspect = GetAspectMode();
            if (screenManager.GetAspectMode() != targetAspect)
            {
                screenManager.SetAspectMode(targetAspect);
            }
        }

        private void ApplyRemoteRoomLocally()
        {
            if (_syncedRemoteRoom != _localRemoteRoom)
            {
                _localRemoteRoom = _syncedRemoteRoom;
                _lastReactionRoomId = _syncedRemoteRoom;
                _lastHandledReactionSeq = -1;
                _lastTransportRoomId = _syncedRemoteRoom;
                _lastHandledTransportSeq = -1;
                _lastHandledTransportSeekSeq = -1;
                _lastAppliedTransportVolume = -1f;
                if (_syncedRemoteRoom < 0)
                {
                    _lastReactionKind = VRVideoRules.REACTION_NONE;
                    _lastReactionKindRaw = "";
                    if (Networking.IsOwner(gameObject))
                    {
                        _syncedShowCueSeq = 0;
                        _syncedShowFadeSeconds = 1.5f;
                        _syncedShowLightIntensity = 1.0f;
                        _syncedShowLightSpeed = 1.0f;
                        _syncedShowBpm = 0f;
                        _syncedShowFixtureMask = VRVideoRules.FIXTURE_ALL;
                        _syncedShowBlackout = false;
                        _syncedShowCurtain = false;
                        _syncedShowScreenBrightness = 1.0f;
                        _syncedShowAudioDucking = false;
                        _syncedShowCountdownTitle = "";
                        _syncedShowCountdownUntilUnix = 0.0;
                        _syncedShowServerNowUnix = 0.0;
                        _syncedShowServerAnchorVrcTime = 0.0;
                        _syncedRemoteTransportVolume = -1f;
                    }
                    ApplyShowDesignLocally();
                }

                if (remoteClient != null && (_syncedRemoteRoom < 0 || remoteClient.roomStateId != _syncedRemoteRoom))
                {
                    remoteClient.ClearRoomState();
                }

                if (remoteClient != null && remoteClient.enableRemoteService)
                {
                    if (_syncedRemoteRoom >= 0)
                    {
                        remoteClient.RequestRoomQr(_syncedRemoteRoom);
                        if (Networking.IsOwner(gameObject))
                        {
                            remoteClient.RequestRoomState(_syncedRemoteRoom);
                            EnsureRoomPollScheduled();
                            EnsureRoomV2ImagePollScheduled(true);
                        }
                    }
                    else
                    {
                        remoteClient.ClearRoomQrTexture();
                    }
                }
            }
            else if (_syncedRemoteRoom >= 0 && Networking.IsOwner(gameObject) && remoteClient != null && remoteClient.enableRemoteService)
            {
                EnsureRoomPollScheduled();
                EnsureRoomV2ImagePollScheduled(true);
            }

            ApplyIdleBrandingLocally();
        }

        private void ApplyIdleBrandingLocally()
        {
            if (screenManager != null)
            {
                screenManager.SetIdleBrandingLayout(GetRoomBrandingLayout());
            }

            DispatchVenueThemeChangedIfNeeded();

            if (remoteClient == null || !remoteClient.enableRemoteService) return;

            if (_syncedRemoteRoom >= 0 && _syncedRoomBrandingMode == VRVideoRules.BRANDING_NONE)
            {
                remoteClient.ClearIdleBrandingTexture();
            }
            else if (_syncedRemoteRoom >= 0 &&
                _syncedRoomBrandingMode == VRVideoRules.BRANDING_CUSTOM &&
                !string.IsNullOrEmpty(_syncedRoomBrandingVersion))
            {
                remoteClient.RequestRoomIdleBranding(_syncedRemoteRoom, _syncedRoomBrandingVersion);
            }
            else
            {
                remoteClient.RequestIdleBranding();
            }
        }

        private void DispatchVenueThemeChangedIfNeeded()
        {
            int curLayout = GetRoomBrandingLayout();
            int curMode = GetVenueMode();
            string curColorA = GetBrandColorAHex();
            string curColorB = GetBrandColorBHex();
            string curColorSurface = GetBrandColorSurfaceHex();
            int curFxPacked = GetBrandingFxPacked();
            int curExtrasPacked = GetBrandingExtrasPacked();
            string curTitle = GetEventTitle();
            string curTicker = GetEventTicker();

            if (_syncedRemoteRoom != _lastVenueThemeRoom ||
                _syncedRoomBrandingMode != _lastVenueThemeBrandingMode ||
                curLayout != _lastVenueThemeLayout ||
                curMode != _lastVenueThemeMode ||
                curColorA != _lastVenueThemeColorA ||
                curColorB != _lastVenueThemeColorB ||
                curColorSurface != _lastVenueThemeColorSurface ||
                curFxPacked != _lastVenueThemeFxPacked ||
                curExtrasPacked != _lastVenueThemeExtrasPacked ||
                curTitle != _lastVenueThemeTitle ||
                curTicker != _lastVenueThemeTicker)
            {
                _lastVenueThemeRoom = _syncedRemoteRoom;
                _lastVenueThemeBrandingMode = _syncedRoomBrandingMode;
                _lastVenueThemeLayout = curLayout;
                _lastVenueThemeMode = curMode;
                _lastVenueThemeColorA = curColorA;
                _lastVenueThemeColorB = curColorB;
                _lastVenueThemeColorSurface = curColorSurface;
                _lastVenueThemeFxPacked = curFxPacked;
                _lastVenueThemeExtrasPacked = curExtrasPacked;
                _lastVenueThemeTitle = curTitle;
                _lastVenueThemeTicker = curTicker;
                NotifyCreatorEvent("OnVRVideoVenueThemeChanged");
            }

            // Brand-Drop synced edge detection (ignores late-join baseline, fires on live increments)
            if (_syncedRemoteRoom != _lastHandledBrandDropRoom)
            {
                _lastHandledBrandDropRoom = _syncedRemoteRoom;
                _lastHandledBrandDropSeq = _syncedBrandDropSeq;
            }
            else if (_lastHandledBrandDropSeq < 0 || _syncedBrandDropSeq < _lastHandledBrandDropSeq)
            {
                _lastHandledBrandDropSeq = _syncedBrandDropSeq;
            }
            else if (_syncedBrandDropSeq > _lastHandledBrandDropSeq)
            {
                _lastHandledBrandDropSeq = _syncedBrandDropSeq;
                NotifyCreatorEvent("OnVRVideoBrandDropTriggered");
            }
        }

        private void EnsureRoomPollScheduled()
        {
            if (_roomPollScheduled || _syncedRemoteRoom < 0) return;
            _roomPollScheduled = true;
            float interval = (remoteClient != null && remoteClient.IsV2StreamActive())
                ? ROOM_V2_STRING_POLL_INTERVAL_SECONDS
                : ROOM_POLL_INTERVAL_SECONDS;
            SendCustomEventDelayedSeconds(nameof(_PollRemoteRoom), interval);
        }

        private void EnsureRoomV2ImagePollScheduled(bool useInitialOffset)
        {
            if (_roomV2ImagePollScheduled || _syncedRemoteRoom < 0) return;
            if (remoteClient == null || !remoteClient.IsV2ImageStreamEnabled()) return;
            if (!Networking.IsOwner(gameObject)) return;
            _roomV2ImagePollScheduled = true;
            float delay = useInitialOffset
                ? ROOM_V2_IMAGE_POLL_OFFSET_SECONDS
                : ROOM_V2_IMAGE_POLL_INTERVAL_SECONDS;
            SendCustomEventDelayedSeconds(nameof(_PollRemoteRoomV2Image), delay);
        }

        private void RefreshActiveTrackMetadata()
        {
            _activeChapterCount = 0;
            _activeChapterTimes = null;
            _activeChapterTitles = null;
            _activeSkipCount = 0;
            _activeSkipStarts = null;
            _activeSkipEnds = null;

            if (remoteClient == null || !remoteClient.remoteCatalogLoaded) return;

            int catSlot = _syncedSlotIndex >= 0
                ? _syncedSlotIndex
                : (!_activeFallbackIsServerList ? _activeFallbackSlot : -1);
            if (catSlot < 0) return;

            int trackIdx = remoteClient.FindTrackIndexBySlot(catSlot);
            if (trackIdx < 0) return;

            int chCount = remoteClient.GetTrackChapterCount(trackIdx);
            if (chCount > 0)
            {
                _activeChapterTimes = remoteClient.GetTrackChapterTimes(trackIdx);
                _activeChapterTitles = remoteClient.GetTrackChapterTitles(trackIdx);
                _activeChapterCount = _activeChapterTimes.Length;
            }

            int skCount = remoteClient.GetTrackSkipCount(trackIdx);
            if (skCount > 0)
            {
                _activeSkipStarts = remoteClient.GetTrackSkipStarts(trackIdx);
                _activeSkipEnds = remoteClient.GetTrackSkipEnds(trackIdx);
                _activeSkipCount = _activeSkipStarts.Length;
            }
        }

        private void RequestActiveTrackMediaAssets()
        {
            if (remoteClient == null || !remoteClient.enableRemoteService)
            {
                ClearCoverOnScreen();
                return;
            }

            bool wantSubsOrKaraoke = subtitleController != null &&
                (subtitleController.IsSubtitlesEnabled() || subtitleController.IsKaraokeModeEnabled());

            if (_syncedDynamicSlot >= 0)
            {
                ClearCoverEverywhere();
                if (wantSubsOrKaraoke && remoteClient.HasDynamicSubtitlesForSlot(_syncedDynamicSlot))
                {
                    remoteClient.RequestDynamicSubtitles(_syncedDynamicSlot);
                }
                return;
            }

            int slSlot = _syncedServerListSlot >= 0
                ? _syncedServerListSlot
                : (_activeFallbackIsServerList ? _activeFallbackSlot : -1);
            if (slSlot >= 0)
            {
                if (remoteClient.HasThumbnailForSlot(slSlot, true))
                {
                    RequestOrApplyTrackCover(slSlot, true);
                }
                else
                {
                    ClearCoverEverywhere();
                }

                if (wantSubsOrKaraoke && remoteClient.HasSubtitlesForSlot(slSlot, true))
                {
                    remoteClient.RequestSubtitlesForSlot(slSlot, true);
                }
                return;
            }

            int catSlot = _syncedSlotIndex >= 0
                ? _syncedSlotIndex
                : (!_activeFallbackIsServerList ? _activeFallbackSlot : -1);
            if (catSlot >= 0)
            {
                if (remoteClient.HasThumbnailForSlot(catSlot, false))
                {
                    RequestOrApplyTrackCover(catSlot, false);
                }
                else
                {
                    ClearCoverEverywhere();
                }

                if (wantSubsOrKaraoke && remoteClient.HasSubtitlesForSlot(catSlot, false))
                {
                    remoteClient.RequestSubtitlesForSlot(catSlot, false);
                }
                return;
            }

            ClearCoverEverywhere();
        }

        private void RequestOrApplyTrackCover(int slot, bool isServerList)
        {
            bool sameTrackCover = (_lastCoverRequestedSlot == slot && _lastCoverRequestedIsServerList == isServerList);
            if (!sameTrackCover)
            {
                _lastCoverRequestedSlot = slot;
                _lastCoverRequestedIsServerList = isServerList;
                if (screenManager != null)
                {
                    screenManager.ClearCoverTexture();
                }
            }
            else if (screenManager != null && remoteClient != null)
            {
                Texture2D existing = remoteClient.GetCurrentCoverTexture();
                if (existing != null)
                {
                    screenManager.SetCoverTexture(existing);
                }
            }

            if (remoteClient != null)
            {
                remoteClient.RequestCoverForSlot(slot, isServerList);
            }
        }

        private void ClearCoverOnScreen()
        {
            _lastCoverRequestedSlot = -1;
            _lastCoverRequestedIsServerList = false;
            if (screenManager != null)
            {
                screenManager.ClearCoverTexture();
            }
        }

        private void ClearCoverEverywhere()
        {
            ClearCoverOnScreen();
            if (remoteClient != null)
            {
                remoteClient.ClearCoverTexture();
            }
        }

        private int ResolveNs8FallbackSlotForDirectUrl()
        {
            if (!autoFallbackToNs8OnError || remoteClient == null || !remoteClient.HasBakedSlots())
            {
                return -1;
            }

            if (_activeLocalPlaylistIndex >= 0 &&
                localPlaylistFallbackSlots != null &&
                _activeLocalPlaylistIndex < localPlaylistFallbackSlots.Length)
            {
                int explicitSlot = localPlaylistFallbackSlots[_activeLocalPlaylistIndex];
                if (explicitSlot >= 0 && explicitSlot < VRVideoRules.MAX_SLOTS)
                {
                    return explicitSlot;
                }
            }

            if (_syncedUrl != null && !string.IsNullOrEmpty(_syncedUrl.Get()))
            {
                return remoteClient.FindSlotBySourceUrl(_syncedUrl.Get());
            }

            return -1;
        }

        private void TakeOwnership()
        {
            if (Networking.LocalPlayer != null && !Networking.IsOwner(gameObject))
            {
                _wasOwnerBeforeMutate = false;
                Networking.SetOwner(Networking.LocalPlayer, gameObject);
            }
            else
            {
                _wasOwnerBeforeMutate = Networking.IsOwner(gameObject);
            }
        }

        private void CommitAndApply()
        {
            _localNonce = _syncedPlaybackNonce;
            _localSeekNonce = _syncedSeekNonce;
            _localPaused = _syncedPaused;
            _retryCount = 0;
            _autoRecoveryAttempts = 0;
            _liveEofRecoverAttempts = 0;
            _lastFailureWasAccessDenied = false;
            _triedFallbackBackend = false;
            _triedNs8Fallback = false;
            _activeFallbackSlot = -1;
            _activeFallbackIsServerList = false;
            _lastAutoSkippedEnd = -1f;
            RequestCompactSerialization();
            StartLocalLoad();
            NotifyUiStateChanged();
        }

        private VRCUrl ResolveEffectiveUrl()
        {
            if (_activeFallbackSlot >= 0 && remoteClient != null)
            {
                return _activeFallbackIsServerList
                    ? remoteClient.GetServerListSlotUrl(_activeFallbackSlot)
                    : remoteClient.GetSlotUrl(_activeFallbackSlot);
            }
            if (_syncedDynamicSlot >= 0 && remoteClient != null && remoteClient.HasBakedDynamicSlots())
            {
                return remoteClient.GetDynamicSlotUrl(_syncedDynamicSlot);
            }
            if (_syncedRoomId >= 0 && _syncedRoomSlot >= 0 && remoteClient != null)
            {
                return remoteClient.GetRoomSlotUrl(_syncedRoomId, _syncedRoomSlot);
            }
            if (_syncedServerListSlot >= 0 && remoteClient != null)
            {
                return remoteClient.GetServerListSlotUrl(_syncedServerListSlot);
            }
            if (_syncedSlotIndex >= 0 && remoteClient != null)
            {
                return remoteClient.GetSlotUrl(_syncedSlotIndex);
            }
            return _syncedUrl != null ? _syncedUrl : VRCUrl.Empty;
        }

        private void StartLocalLoad()
        {
            _loadToken++;
            _fastConvergeToken = -1;
            _lastDriftSeekTime = -100f;
            _trackEnded = false;
            _hasPlaybackFailed = false;
            _lastAutoSkippedEnd = -1f;

            if (subtitleController != null)
            {
                subtitleController.ClearCues();
            }
            if (remoteClient != null)
            {
                remoteClient.ClearActiveSubtitles();
            }

            if (IsLobbyShutdownActive())
            {
                _curtainBridgeActive = false;
                StopAllBackends();
                _statusMessage = "LOCKDOWN";
                _errorMessage = GetLobbyShutdownReason();
                ClearCoverEverywhere();
                if (subtitleController != null)
                {
                    subtitleController.ShowNowPlayingToast("LOCKDOWN", _errorMessage);
                }
                if (screenManager != null)
                {
                    screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
                    screenManager.SetCurtainActive(_syncedShowCurtain, 0.5f);
                }
                EvaluateAndDispatchCreatorStateEvents();
                return;
            }

            if (_syncedResolvedFallbackNonce == _syncedPlaybackNonce && _syncedResolvedFallbackSlot >= 0)
            {
                _activeFallbackSlot = _syncedResolvedFallbackSlot;
                _activeFallbackIsServerList = _syncedResolvedFallbackIsServerList;
                _triedNs8Fallback = true;
            }

            RefreshActiveTrackMetadata();

            VRCUrl targetUrl = ResolveEffectiveUrl();
            if (targetUrl == null || string.IsNullOrEmpty(targetUrl.Get()))
            {
                _curtainBridgeActive = false;
                StopAllBackends();
                _statusMessage = "Idle";
                _errorMessage = "";
                ClearCoverEverywhere();
                if (subtitleController != null)
                {
                    subtitleController.HideNowPlayingToast();
                }
                if (screenManager != null)
                {
                    screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
                    screenManager.SetCurtainActive(_syncedShowCurtain, 0.5f);
                }
                EvaluateAndDispatchCreatorStateEvents();
                return;
            }

            RequestActiveTrackMediaAssets();

            int platformDefault = remoteClient != null
                ? remoteClient.GetPlatformDefaultBackend()
                : VRVideoRules.BACKEND_AVPRO;

            int effectiveBackendRequest = VRVideoRules.ResolveEffectiveJoinerBackend(
                _syncedBackendOverride,
                _syncedResolvedBackend,
                _syncedPlaybackNonce,
                _syncedResolvedFallbackNonce);

            int effectiveMediaTypeForBackend = (_localQualityMode == VRVideoRules.QUALITY_AUDIO_ONLY)
                ? VRVideoRules.MEDIA_AUDIO
                : _syncedMediaType;

            bool wasPlayingBeforeSwitch = _isReady && !_syncedPaused;
            _softPauseToken++;
            _softSwitchToken = -1;

            int chosenBackend = VRVideoRules.ResolveBackend(
                effectiveBackendRequest,
                effectiveMediaTypeForBackend,
                targetUrl.Get(),
                platformDefault,
                remoteClient != null ? remoteClient.domainOverrideKeys : null,
                remoteClient != null ? remoteClient.domainOverrideBackends : null,
                avProPlayer != null,
                unityVideoPlayer != null);

            if (wasPlayingBeforeSwitch && screenManager != null)
            {
                _curtainBridgeActive = true;
                screenManager.SetCurtainActive(true, 0.25f);
                if (audioLinkBridge != null)
                {
                    audioLinkBridge.TriggerFadeOutWithDuration(SOFT_SWITCH_FADE_SECONDS);
                }
            }

            if (wasPlayingBeforeSwitch && SOFT_SWITCH_FADE_SECONDS > 0.01f)
            {
                // Let the brief audio fade-out and curtain close finish before stopping the active backend
                _isLoading = true;
                _isReady = false;
                _softSwitchUrl = targetUrl;
                _softSwitchBackend = chosenBackend;
                _softSwitchToken = _loadToken;
                _statusMessage = "Switching...";
                SendCustomEventDelayedSeconds(nameof(_ExecuteSoftSwitchLoad), SOFT_SWITCH_FADE_SECONDS);
                NotifyUiStateChanged();
                return;
            }

            StopAllBackends();
            LoadOrDeferBackend(targetUrl, chosenBackend, "Loading (cooldown)...");
        }

        public void _ExecuteSoftSwitchLoad()
        {
            if (_softSwitchToken != _loadToken)
            {
                return;
            }
            _softSwitchToken = -1;
            if (_softSwitchUrl == null || string.IsNullOrEmpty(_softSwitchUrl.Get()))
            {
                return;
            }
            StopAllBackends();
            LoadOrDeferBackend(_softSwitchUrl, _softSwitchBackend, "Loading (cooldown)...");
            NotifyUiStateChanged();
        }

        private float ComputeLoadCooldownRemaining()
        {
            float elapsed = Time.realtimeSinceStartup - _lastLoadUrlTime;
            float remaining = VRCHAT_LOAD_COOLDOWN_SECONDS - elapsed;
            return remaining > 0f ? remaining : 0f;
        }

        private void LoadOrDeferBackend(VRCUrl targetUrl, int backendId, string waitingStatus)
        {
            if (targetUrl == null || string.IsNullOrEmpty(targetUrl.Get())) return;

            float wait = ComputeLoadCooldownRemaining();
            if (wait > 0.1f)
            {
                StopAllBackends();
                _activeBackend = backendId;
                _isLoading = true;
                _isReady = false;
                _deferredUrl = targetUrl;
                _deferredBackend = backendId;
                _deferredLoadToken = _loadToken;
                _statusMessage = string.IsNullOrEmpty(waitingStatus) ? "Waiting (cooldown)..." : waitingStatus;
                SendCustomEventDelayedSeconds(nameof(_ExecuteDeferredLoad), wait);
                NotifyUiStateChanged();
                return;
            }

            LoadWithSpecificBackend(targetUrl, backendId);
        }

        public void _ExecuteDeferredLoad()
        {
            if (_deferredLoadToken != _loadToken)
            {
                return;
            }
            _deferredLoadToken = -1;
            if (_deferredUrl == null || string.IsNullOrEmpty(_deferredUrl.Get()))
            {
                return;
            }
            LoadWithSpecificBackend(_deferredUrl, _deferredBackend);
            NotifyUiStateChanged();
        }

        private void LoadWithSpecificBackend(VRCUrl targetUrl, int backendId)
        {
            StopAllBackends();

            _activeBackend = backendId;
            _activePlayer = (backendId == VRVideoRules.BACKEND_UNITY && unityVideoPlayer != null)
                ? (BaseVRCVideoPlayer)unityVideoPlayer
                : (BaseVRCVideoPlayer)avProPlayer;

            if (_activePlayer == null)
            {
                _errorMessage = "No VRCVideoPlayer component assigned.";
                _statusMessage = "Config Error";
                return;
            }

            _isLoading = true;
            _isReady = false;
            _errorMessage = "";
            _statusMessage = "Loading...";

            if (audioLinkBridge != null)
            {
                audioLinkBridge.SetActiveBackend(_activeBackend);
            }

            ApplyLoopLocally();
            string rawUrl = targetUrl != null ? targetUrl.Get() : "";
            _activeEffectivePlaybackUrl = VRVideoRules.AppendRelayQualityQuery(rawUrl, _localQualityMode);
            _lastLoadUrlTime = Time.realtimeSinceStartup;
            _activePlayer.LoadURL(targetUrl);
        }

        private void StopAllBackends()
        {
            _softPauseToken++;
            _isLoading = false;
            _isReady = false;
            if (avProPlayer != null) avProPlayer.Stop();
            if (unityVideoPlayer != null) unityVideoPlayer.Stop();
        }

        private bool SyncShowDesignStateAsOwner()
        {
            if (remoteClient == null || _syncedRemoteRoom < 0) return false;
            if (remoteClient.roomStateId != _syncedRemoteRoom) return false;

            int nextCueSeq = remoteClient.roomStateCueSeq;
            float nextFade = VRVideoRules.ClampFadeSeconds(remoteClient.roomStateFadeSeconds);
            float nextLightInt = VRVideoRules.ClampLightIntensity(remoteClient.roomStateLightIntensity);
            float nextLightSpd = VRVideoRules.ClampLightSpeed(remoteClient.roomStateLightSpeed);
            float nextBpm = VRVideoRules.ClampShowBpm(remoteClient.roomStateShowBpm);
            int nextMask = VRVideoRules.ClampFixtureMask(remoteClient.roomStateFixtureMask);
            bool nextBlackout = remoteClient.roomStateBlackoutActive;
            bool nextCurtain = remoteClient.roomStateCurtainActive;
            float nextScreenBr = VRVideoRules.ClampScreenDimmer(remoteClient.roomStateScreenBrightness);
            bool nextDucking = remoteClient.roomStateAudioDucking;
            string nextCountdownTitle = remoteClient.roomStateCountdownTitle != null ? remoteClient.roomStateCountdownTitle : "";
            double nextCountdownUntil = remoteClient.roomStateCountdownUntilUnix;
            double nextServerNow = remoteClient.roomStateServerNowUnix;

            string curCountdownTitle = _syncedShowCountdownTitle != null ? _syncedShowCountdownTitle : "";
            bool changed = nextCueSeq != _syncedShowCueSeq ||
                           !Mathf.Approximately(nextFade, _syncedShowFadeSeconds) ||
                           !Mathf.Approximately(nextLightInt, _syncedShowLightIntensity) ||
                           !Mathf.Approximately(nextLightSpd, _syncedShowLightSpeed) ||
                           !Mathf.Approximately(nextBpm, _syncedShowBpm) ||
                           nextMask != _syncedShowFixtureMask ||
                           nextBlackout != _syncedShowBlackout ||
                           nextCurtain != _syncedShowCurtain ||
                           !Mathf.Approximately(nextScreenBr, _syncedShowScreenBrightness) ||
                           nextDucking != _syncedShowAudioDucking ||
                           nextCountdownTitle != curCountdownTitle ||
                           nextCountdownUntil != _syncedShowCountdownUntilUnix;

            if (!changed)
            {
                return false;
            }

            if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin))
            {
                bool hasShowOverride = nextCueSeq > 0 ||
                                       nextBlackout ||
                                       nextCurtain ||
                                       nextDucking ||
                                       !Mathf.Approximately(nextScreenBr, 1.0f) ||
                                       !Mathf.Approximately(nextLightInt, 1.0f) ||
                                       !Mathf.Approximately(nextLightSpd, 1.0f) ||
                                       nextBpm > 0f ||
                                       nextMask != VRVideoRules.FIXTURE_ALL ||
                                       !string.IsNullOrEmpty(nextCountdownTitle) ||
                                       nextCountdownUntil > 0.0;
                if (hasShowOverride && !VRVideoRules.VerifyWorldPinTag(
                    _syncedWorldPinEnabled,
                    _syncedWorldPin,
                    _syncedRemoteRoom,
                    nextCueSeq,
                    remoteClient.roomStateCuePinTag))
                {
                    return false;
                }
            }

            _syncedShowCueSeq = nextCueSeq;
            _syncedShowFadeSeconds = nextFade;
            _syncedShowLightIntensity = nextLightInt;
            _syncedShowLightSpeed = nextLightSpd;
            _syncedShowBpm = nextBpm;
            _syncedShowFixtureMask = nextMask;
            _syncedShowBlackout = nextBlackout;
            _syncedShowCurtain = nextCurtain;
            _syncedShowScreenBrightness = nextScreenBr;
            _syncedShowAudioDucking = nextDucking;
            _syncedShowCountdownTitle = nextCountdownTitle;
            _syncedShowCountdownUntilUnix = nextCountdownUntil;
            _syncedShowServerNowUnix = nextServerNow;
            _syncedShowServerAnchorVrcTime = Networking.GetServerTimeInSeconds();
            return true;
        }

        private void ApplyShowDesignLocally()
        {
            string curCountdownTitle = _syncedShowCountdownTitle != null ? _syncedShowCountdownTitle : "";
            bool showChanged = _syncedShowCueSeq != _lastAppliedShowCueSeq ||
                               !Mathf.Approximately(_syncedShowFadeSeconds, _lastAppliedShowFadeSeconds) ||
                               !Mathf.Approximately(_syncedShowLightIntensity, _lastAppliedShowLightIntensity) ||
                               !Mathf.Approximately(_syncedShowLightSpeed, _lastAppliedShowLightSpeed) ||
                               !Mathf.Approximately(_syncedShowBpm, _lastAppliedShowBpm) ||
                               _syncedShowFixtureMask != _lastAppliedShowFixtureMask ||
                               _syncedShowBlackout != _lastAppliedShowBlackout ||
                               _syncedShowCurtain != _lastAppliedShowCurtain ||
                               !Mathf.Approximately(_syncedShowScreenBrightness, _lastAppliedShowScreenBrightness) ||
                               _syncedShowAudioDucking != _lastAppliedShowAudioDucking ||
                               curCountdownTitle != _lastAppliedShowCountdownTitle ||
                               _syncedShowCountdownUntilUnix != _lastAppliedShowCountdownUntilUnix;

            if (!showChanged)
            {
                return;
            }

            _lastAppliedShowCueSeq = _syncedShowCueSeq;
            _lastAppliedShowFadeSeconds = _syncedShowFadeSeconds;
            _lastAppliedShowLightIntensity = _syncedShowLightIntensity;
            _lastAppliedShowLightSpeed = _syncedShowLightSpeed;
            _lastAppliedShowBpm = _syncedShowBpm;
            _lastAppliedShowFixtureMask = _syncedShowFixtureMask;
            _lastAppliedShowBlackout = _syncedShowBlackout;
            _lastAppliedShowCurtain = _syncedShowCurtain;
            _lastAppliedShowScreenBrightness = _syncedShowScreenBrightness;
            _lastAppliedShowAudioDucking = _syncedShowAudioDucking;
            _lastAppliedShowCountdownTitle = curCountdownTitle;
            _lastAppliedShowCountdownUntilUnix = _syncedShowCountdownUntilUnix;

            if (screenManager != null)
            {
                screenManager.SetShowBrightnessMultiplierSmooth(_syncedShowScreenBrightness, _syncedShowFadeSeconds);
                if (!_curtainBridgeActive)
                {
                    screenManager.SetCurtainActive(_syncedShowCurtain, _syncedShowFadeSeconds);
                }
            }

            if (audioLinkBridge != null)
            {
                audioLinkBridge.SetHostDucking(_syncedShowAudioDucking);
            }

            if (subtitleController != null)
            {
                double currentServerUnix = _syncedShowServerNowUnix;
                if (_syncedShowServerNowUnix > 0.0 && _syncedShowServerAnchorVrcTime > 0.0)
                {
                    double elapsed = Networking.GetServerTimeInSeconds() - _syncedShowServerAnchorVrcTime;
                    if (elapsed > 0.0)
                    {
                        currentServerUnix += elapsed;
                    }
                }
                subtitleController.SetEventCountdown(
                    _syncedShowCountdownUntilUnix,
                    curCountdownTitle,
                    currentServerUnix);
            }

            if (lightshowDriver != null)
            {
                lightshowDriver.ApplyRemoteShowState(
                    _syncedShowFadeSeconds,
                    _syncedShowLightIntensity,
                    _syncedShowLightSpeed,
                    _syncedShowBpm,
                    _syncedShowFixtureMask,
                    _syncedShowBlackout);
            }

            NotifyCreatorEvent("OnVRVideoShowCueChanged");
        }

        private void ApplySyncedRemoteTransportVolumeLocally()
        {
            if (_syncedRemoteTransportVolSeq <= 0)
            {
                _lastAppliedSyncedTransportVolSeq = 0;
                return;
            }

            if (_syncedRemoteTransportVolSeq == _lastAppliedSyncedTransportVolSeq)
            {
                return;
            }

            _lastAppliedSyncedTransportVolSeq = _syncedRemoteTransportVolSeq;
            if (Networking.IsOwner(gameObject))
            {
                return;
            }

            float syncedVol = VRVideoRules.ClampTransportVolume(_syncedRemoteTransportVolume);
            if (syncedVol >= 0f)
            {
                _lastAppliedTransportVolume = syncedVol;
                if (audioLinkBridge != null)
                {
                    audioLinkBridge.SetVolumeSmooth(syncedVol, 0.25f);
                }
            }
        }

        private void ApplySyncedAudienceReactionLocally()
        {
            if (_lastAppliedSyncedReactionSeq < 0 || _syncedReactionSeq < _lastAppliedSyncedReactionSeq)
            {
                _lastAppliedSyncedReactionSeq = _syncedReactionSeq;
                return;
            }

            if (_syncedReactionSeq == _lastAppliedSyncedReactionSeq)
            {
                return;
            }

            _lastAppliedSyncedReactionSeq = _syncedReactionSeq;
            if (Networking.IsOwner(gameObject))
            {
                return;
            }

            _lastReactionKind = _syncedReactionKind;
            if (_syncedReactionKind == VRVideoRules.REACTION_APPLAUSE) _lastReactionKindRaw = "applause";
            else if (_syncedReactionKind == VRVideoRules.REACTION_HEART) _lastReactionKindRaw = "heart";
            else if (_syncedReactionKind == VRVideoRules.REACTION_STAR) _lastReactionKindRaw = "star";
            else if (_syncedReactionKind == VRVideoRules.REACTION_FIRE) _lastReactionKindRaw = "fire";
            else if (_syncedReactionKind == VRVideoRules.REACTION_CHEER) _lastReactionKindRaw = "cheer";
            else _lastReactionKindRaw = "";

            NotifyCreatorEvent("OnVRVideoAudienceReactionReceived");
        }

        private void ApplyPauseStateLocally()
        {
            if (_activePlayer == null || !_isReady) return;
            _softPauseToken++;
            if (_syncedPaused)
            {
                if (audioLinkBridge != null && !audioLinkBridge.IsLocalAudioMuted() && SOFT_PAUSE_FADE_SECONDS > 0.01f)
                {
                    audioLinkBridge.TriggerFadeOutWithDuration(SOFT_PAUSE_FADE_SECONDS);
                    _pendingSoftPauseToken = _softPauseToken;
                    SendCustomEventDelayedSeconds(nameof(_ExecuteSoftPause), SOFT_PAUSE_FADE_SECONDS);
                }
                else
                {
                    _activePlayer.Pause();
                    _activePlayer.SetTime(_syncedPauseTime);
                }
            }
            else
            {
                if (audioLinkBridge != null)
                {
                    audioLinkBridge.TriggerFadeInWithDuration(0.25f);
                }
                _activePlayer.Play();
                EnforceTimeSync(true);
            }
            EvaluateAndDispatchCreatorStateEvents();
        }

        public void _ExecuteSoftPause()
        {
            if (_pendingSoftPauseToken != _softPauseToken) return;
            _pendingSoftPauseToken = -1;
            if (!_syncedPaused || _activePlayer == null || !_isReady) return;
            _activePlayer.Pause();
            _activePlayer.SetTime(_syncedPauseTime);
        }

        private void ApplyLoopLocally()
        {
            if (_activePlayer != null)
            {
                bool singleLoop = (_syncedLoopMode == VRVideoRules.LOOP_SINGLE) || (_syncedLoopMode == VRVideoRules.LOOP_OFF && _syncedLoop);
                _activePlayer.Loop = (_syncedMediaType != VRVideoRules.MEDIA_LIVE) && singleLoop;
            }
        }

        private void TriggerNowPlayingToastIfNewTrack()
        {
            if (subtitleController == null || _syncedPaused) return;
            if (_syncedPlaybackNonce == _lastToastShownNonce) return;
            string activeTitle = GetActiveTrackTitle();
            if (string.IsNullOrEmpty(activeTitle)) return;

            _lastToastShownNonce = _syncedPlaybackNonce;
            string nextTitle = GetNextQueueTrackTitle();
            bool hasKaraokeMeta = !string.IsNullOrEmpty(_syncedActiveSinger) ||
                _syncedActivePitchSemitones != 0 ||
                Mathf.Abs(_syncedActivePlaybackSpeed - 1.0f) > 0.01f ||
                _syncedActiveVocalReduce;
            if (hasKaraokeMeta)
            {
                subtitleController.ShowKaraokeStageToast(
                    _syncedActiveSinger,
                    activeTitle,
                    _syncedActivePitchSemitones,
                    _syncedActivePlaybackSpeed,
                    _syncedActiveVocalReduce,
                    nextTitle);
            }
            else
            {
                subtitleController.ShowNowPlayingToast(activeTitle, nextTitle);
            }
        }

        private void DispatchCreatorTrackStartedIfNewTrack()
        {
            if (_syncedPaused || !_isReady) return;
            if (_syncedPlaybackNonce == _lastCreatorTrackNonce) return;
            _lastCreatorTrackNonce = _syncedPlaybackNonce;
            NotifyCreatorEvent("OnVRVideoTrackStarted");
        }

        private void EvaluateAndDispatchCreatorStateEvents()
        {
            bool playingNow = IsPlaying();
            int mediaTypeNow = GetActiveMediaType();
            bool eventSyncNow = IsEventSyncActive();

            if (playingNow != _lastCreatorIsPlaying)
            {
                _lastCreatorIsPlaying = playingNow;
                NotifyCreatorEvent("OnVRVideoPlaybackStateChanged");
            }

            if (mediaTypeNow != _lastCreatorMediaType)
            {
                _lastCreatorMediaType = mediaTypeNow;
                NotifyCreatorEvent("OnVRVideoAudioModeChanged");
            }

            if (eventSyncNow != _lastCreatorEventSync)
            {
                _lastCreatorEventSync = eventSyncNow;
                NotifyCreatorEvent("OnVRVideoEventSyncChanged");
            }
        }

        private void TryAlignEventSyncAsOwner(bool forceAlign)
        {
            if (!Networking.IsOwner(gameObject)) return;
            if (remoteClient == null || !remoteClient.roomStateEventSyncEnabled) return;
            if (_syncedRemoteRoom < 0 || remoteClient.roomStateId != _syncedRemoteRoom) return;
            if (_syncedMediaType == VRVideoRules.MEDIA_LIVE || _syncedPaused) return;
            if (_syncedRoomId != _syncedRemoteRoom && _syncedDynamicSlot < 0) return;
            if (IsIdleForAutoStart()) return;

            float duration = GetDuration();
            if (float.IsInfinity(duration)) return;

            float localElapsed = Time.time - remoteClient.roomStatePollLocalTime;
            if (localElapsed < 0f) localElapsed = 0f;

            float targetTime = VRVideoRules.ComputeEventSyncTargetTime(
                remoteClient.roomStateServerNowUnix,
                remoteClient.roomStateEventStartedAtUnix,
                localElapsed,
                duration);
            if (targetTime < 0f) return;

            double serverNow = Networking.GetServerTimeInSeconds();
            float currentSynced = VRVideoRules.ComputeTargetTime(
                _syncedStartServerTime,
                serverNow,
                _syncedPaused,
                _syncedPauseTime,
                duration,
                _syncedLoop);

            float drift = currentSynced - targetTime;
            if (drift < 0f) drift = -drift;

            if (forceAlign || drift > GetSyncDriftThreshold())
            {
                _pendingOwnerStartAnchor = false;
                _pendingOwnerStartAnchorNonce = -1;
                _syncedStartServerTime = serverNow - (double)targetTime;
                _syncedPauseTime = targetTime;
                _syncedSeekNonce++;
                _localSeekNonce = _syncedSeekNonce;
                RequestCompactSerialization();
                if (_activePlayer != null && _isReady)
                {
                    _lastDriftSeekTime = Time.realtimeSinceStartup;
                    _activePlayer.SetTime(targetTime);
                }
            }
        }

        private void EnforceTimeSync(bool forceSeek)
        {
            if (_activePlayer == null || !_isReady || _syncedPaused) return;
            float duration = GetDuration();
            bool isLive = _syncedMediaType == VRVideoRules.MEDIA_LIVE || float.IsInfinity(duration);
            if (isLive) return;

            bool isSingleLoop = (_syncedLoopMode == VRVideoRules.LOOP_SINGLE) || (_syncedLoopMode == VRVideoRules.LOOP_OFF && _syncedLoop);
            float target = VRVideoRules.ComputeTargetTime(
                _syncedStartServerTime,
                Networking.GetServerTimeInSeconds(),
                _syncedPaused,
                _syncedPauseTime,
                duration,
                isSingleLoop);

            float secondsSinceLastSeek = Time.realtimeSinceStartup - _lastDriftSeekTime;
            if (forceSeek || VRVideoRules.ShouldCorrectDriftWithCooldown(
                _activePlayer.GetTime(),
                target,
                GetSyncDriftThreshold(),
                secondsSinceLastSeek,
                VRVideoRules.MIN_DRIFT_SEEK_COOLDOWN_SECONDS,
                false,
                isSingleLoop,
                duration))
            {
                float seekTarget = target;
                if (_activeBackend == VRVideoRules.BACKEND_AVPRO)
                {
                    seekTarget = VRVideoRules.ComputeCompensatedSeekTarget(
                        target,
                        duration,
                        VRVideoRules.AVPRO_SEEK_COMPENSATION_SECONDS,
                        isSingleLoop);
                }
                _lastDriftSeekTime = Time.realtimeSinceStartup;
                _activePlayer.SetTime(seekTarget);
            }
        }

        private string[] GetAudioExtensions()
        {
            if (remoteClient != null && remoteClient.remoteAudioExtensions != null && remoteClient.remoteAudioExtensions.Length > 0)
            {
                return remoteClient.remoteAudioExtensions;
            }
            return VRVideoRules.GetDefaultAudioExtensions();
        }

        private float GetSyncInterval()
        {
            return (remoteClient != null && remoteClient.remoteConfigLoaded) ? remoteClient.remoteSyncInterval : defaultSyncInterval;
        }

        private float GetSyncDriftThreshold()
        {
            return (remoteClient != null && remoteClient.remoteConfigLoaded) ? remoteClient.remoteSyncDriftThreshold : defaultSyncDriftThreshold;
        }

        private float GetRetryDelay()
        {
            return (remoteClient != null && remoteClient.remoteConfigLoaded) ? remoteClient.remoteRetryDelay : defaultRetryDelay;
        }

        private int GetMaxRetries()
        {
            return (remoteClient != null && remoteClient.remoteConfigLoaded) ? remoteClient.remoteMaxRetries : defaultMaxRetries;
        }

        private void NotifyUiStateChanged()
        {
            EvaluateAndDispatchCreatorStateEvents();
            NotifyListeners("OnVRVideoStateChanged");
        }

        private void NotifyListeners(string eventName)
        {
            if (uiListeners == null || string.IsNullOrEmpty(eventName)) return;
            for (int i = 0; i < uiListeners.Length; i++)
            {
                if (uiListeners[i] != null)
                {
                    uiListeners[i].SendCustomEvent(eventName);
                }
            }
        }

        private void NotifyCreatorEvent(string eventName)
        {
            if (creatorEventListeners == null || string.IsNullOrEmpty(eventName)) return;
            for (int i = 0; i < creatorEventListeners.Length; i++)
            {
                if (creatorEventListeners[i] != null)
                {
                    creatorEventListeners[i].SendCustomEvent(eventName);
                }
            }
        }

        // ---- Internal Option C Moderation, Sync & Lockdown Helpers (v2.8.0) ----

        private bool IsLinkedModerationBoothUnlocked()
        {
            if (moderationManager == null)
            {
                return true;
            }
            object unlockedObj = moderationManager.GetProgramVariable("coreCachedControlBoothUnlocked");
            if (unlockedObj != null)
            {
                return (bool)unlockedObj;
            }
            object boothLockObj = moderationManager.GetProgramVariable("controlBoothStaffOnly");
            if (boothLockObj != null && (bool)boothLockObj)
            {
                return IsLinkedModerationStaff();
            }
            return true;
        }

        private bool IsLinkedModerationStaff()
        {
            if (moderationManager == null)
            {
                return false;
            }
            object staffObj = moderationManager.GetProgramVariable("coreCachedLocalIsStaff");
            if (staffObj != null)
            {
                return (bool)staffObj;
            }
            return false;
        }

        private bool IsLinkedModerationMediaGranted()
        {
            if (moderationManager == null)
            {
                return false;
            }
            object grantedObj = moderationManager.GetProgramVariable("coreCachedLocalHasMediaGrant");
            if (grantedObj != null)
            {
                return (bool)grantedObj;
            }
            return false;
        }

        private bool IsLinkedModerationMediaBlocked()
        {
            if (moderationManager == null)
            {
                return false;
            }
            object blockedObj = moderationManager.GetProgramVariable("coreCachedLocalMediaBlocked");
            if (blockedObj != null)
            {
                return (bool)blockedObj;
            }
            return false;
        }

        private bool HasLiveRoomStateForActiveRoom()
        {
            return remoteClient != null &&
                _syncedRemoteRoom >= 0 &&
                remoteClient.roomStateId == _syncedRemoteRoom;
        }

        private bool IsRoomModerationPinValid()
        {
            if (!HasLiveRoomStateForActiveRoom())
            {
                return false;
            }
            if (!_syncedWorldPinEnabled || string.IsNullOrEmpty(_syncedWorldPin))
            {
                return true;
            }
            string actualTag = remoteClient.roomModerationPinTag != null ? remoteClient.roomModerationPinTag : "";
            if (string.IsNullOrEmpty(actualTag))
            {
                return false;
            }
            string expectedTag = VRVideoRules.ComputeModerationPinTag(
                _syncedRemoteRoom,
                remoteClient.roomModerationSeq,
                _syncedWorldPin);
            return actualTag == expectedTag;
        }

        private bool MatchesRoomAdminStaff(string displayName)
        {
            if (_syncedRemoteRoom < 0 || string.IsNullOrEmpty(displayName)) return false;
            if (HasLiveRoomStateForActiveRoom())
            {
                return VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.roomAdminStaffTokens,
                    remoteClient.roomModerationHashMode,
                    remoteClient.roomModerationHashSalt);
            }
            return VRVideoRules.MatchesPackedIdentityTokens(
                displayName,
                _syncedRoomAdminStaffPacked,
                _syncedRoomModHashMode,
                _syncedRoomModHashSalt);
        }

        private bool MatchesRoomVerifiedStaff(string displayName)
        {
            if (_syncedRemoteRoom < 0 || string.IsNullOrEmpty(displayName)) return false;
            if (HasLiveRoomStateForActiveRoom())
            {
                if (!IsRoomModerationPinValid()) return false;
                return VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.roomStaffTokens,
                    remoteClient.roomModerationHashMode,
                    remoteClient.roomModerationHashSalt);
            }
            if (!_syncedRoomModPinValid) return false;
            return VRVideoRules.MatchesPackedIdentityTokens(
                displayName,
                _syncedRoomStaffPacked,
                _syncedRoomModHashMode,
                _syncedRoomModHashSalt);
        }

        private bool MatchesRoomVerifiedVip(string displayName)
        {
            if (_syncedRemoteRoom < 0 || string.IsNullOrEmpty(displayName)) return false;
            if (HasLiveRoomStateForActiveRoom())
            {
                if (!IsRoomModerationPinValid()) return false;
                return VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.roomVipTokens,
                    remoteClient.roomModerationHashMode,
                    remoteClient.roomModerationHashSalt);
            }
            if (!_syncedRoomModPinValid) return false;
            return VRVideoRules.MatchesPackedIdentityTokens(
                displayName,
                _syncedRoomVipPacked,
                _syncedRoomModHashMode,
                _syncedRoomModHashSalt);
        }

        private bool MatchesRoomVerifiedBlocked(string displayName)
        {
            if (_syncedRemoteRoom < 0 || string.IsNullOrEmpty(displayName)) return false;
            if (HasLiveRoomStateForActiveRoom())
            {
                if (!IsRoomModerationPinValid()) return false;
                return VRVideoRules.MatchesIdentityTokenList(
                    displayName,
                    remoteClient.roomBlockedUsers,
                    remoteClient.roomModerationHashMode,
                    remoteClient.roomModerationHashSalt);
            }
            if (!_syncedRoomModPinValid) return false;
            return VRVideoRules.MatchesPackedIdentityTokens(
                displayName,
                _syncedRoomBlockedPacked,
                _syncedRoomModHashMode,
                _syncedRoomModHashSalt);
        }

        private void ResetSyncedRoomModerationState()
        {
            _syncedRoomProcessedModSeq = -1;
            _syncedRoomModPinValid = false;
            _syncedRoomModHashMode = true;
            _syncedRoomModHashSalt = "";
            _syncedRoomSpawnProtection = VRVideoRules.MOD_TOGGLE_INHERIT;
            _syncedRoomControlBoothLock = VRVideoRules.MOD_TOGGLE_INHERIT;
            _syncedRoomPanicLockdown = VRVideoRules.MOD_TOGGLE_INHERIT;
            _syncedRoomGroupControlMode = VRVideoRules.GROUP_CONTROL_INHERIT;
            _syncedRoomStaffPacked = "";
            _syncedRoomVipPacked = "";
            _syncedRoomBlockedPacked = "";
            _syncedRoomAdminStaffPacked = "";
            _syncedRoomBroadcastSeq = 0;
            _syncedRoomBroadcastText = "";
            _syncedRoomShutdown = false;
            _syncedRoomShutdownReason = "";
        }

        private bool SyncRoomModerationStateAsOwner()
        {
            if (remoteClient == null || !Networking.IsOwner(gameObject)) return false;

            bool modPinValid = IsRoomModerationPinValid();
            int nextModSeq = remoteClient.roomModerationSeq;
            bool nextHashMode = remoteClient.roomModerationHashMode;
            string nextHashSalt = remoteClient.roomModerationHashSalt != null ? remoteClient.roomModerationHashSalt : "";
            int nextSpawnProt = modPinValid ? remoteClient.roomSpawnProtectionOverride : VRVideoRules.MOD_TOGGLE_INHERIT;
            int nextBoothLock = modPinValid ? remoteClient.roomControlBoothLockOverride : VRVideoRules.MOD_TOGGLE_INHERIT;
            int nextPanicLock = modPinValid ? remoteClient.roomPanicLockdownOverride : VRVideoRules.MOD_TOGGLE_INHERIT;
            int nextGroupMode = modPinValid ? remoteClient.roomGroupControlMode : VRVideoRules.GROUP_CONTROL_INHERIT;
            string nextStaff = modPinValid ? VRVideoRules.PackIdentityTokens(remoteClient.roomStaffTokens) : "";
            string nextVip = modPinValid ? VRVideoRules.PackIdentityTokens(remoteClient.roomVipTokens) : "";
            string nextBlocked = modPinValid ? VRVideoRules.PackIdentityTokens(remoteClient.roomBlockedUsers) : "";
            string nextAdminStaff = VRVideoRules.PackIdentityTokens(remoteClient.roomAdminStaffTokens);
            int nextBroadcastSeq = modPinValid ? remoteClient.roomBroadcastSeq : 0;
            string nextBroadcastText = (modPinValid && remoteClient.roomBroadcastText != null) ? remoteClient.roomBroadcastText : "";
            bool nextShutdown = remoteClient.roomShutdown;
            string nextShutdownReason = (nextShutdown && remoteClient.roomShutdownReason != null) ? remoteClient.roomShutdownReason : "";

            string curSalt = _syncedRoomModHashSalt != null ? _syncedRoomModHashSalt : "";
            string curStaff = _syncedRoomStaffPacked != null ? _syncedRoomStaffPacked : "";
            string curVip = _syncedRoomVipPacked != null ? _syncedRoomVipPacked : "";
            string curBlocked = _syncedRoomBlockedPacked != null ? _syncedRoomBlockedPacked : "";
            string curAdmin = _syncedRoomAdminStaffPacked != null ? _syncedRoomAdminStaffPacked : "";
            string curBroadcast = _syncedRoomBroadcastText != null ? _syncedRoomBroadcastText : "";
            string curReason = _syncedRoomShutdownReason != null ? _syncedRoomShutdownReason : "";

            if (nextModSeq == _syncedRoomProcessedModSeq &&
                modPinValid == _syncedRoomModPinValid &&
                nextHashMode == _syncedRoomModHashMode &&
                nextHashSalt == curSalt &&
                nextSpawnProt == _syncedRoomSpawnProtection &&
                nextBoothLock == _syncedRoomControlBoothLock &&
                nextPanicLock == _syncedRoomPanicLockdown &&
                nextGroupMode == _syncedRoomGroupControlMode &&
                nextStaff == curStaff &&
                nextVip == curVip &&
                nextBlocked == curBlocked &&
                nextAdminStaff == curAdmin &&
                nextBroadcastSeq == _syncedRoomBroadcastSeq &&
                nextBroadcastText == curBroadcast &&
                nextShutdown == _syncedRoomShutdown &&
                nextShutdownReason == curReason)
            {
                return false;
            }

            _syncedRoomProcessedModSeq = nextModSeq;
            _syncedRoomModPinValid = modPinValid;
            _syncedRoomModHashMode = nextHashMode;
            _syncedRoomModHashSalt = nextHashSalt;
            _syncedRoomSpawnProtection = nextSpawnProt;
            _syncedRoomControlBoothLock = nextBoothLock;
            _syncedRoomPanicLockdown = nextPanicLock;
            _syncedRoomGroupControlMode = nextGroupMode;
            _syncedRoomStaffPacked = nextStaff;
            _syncedRoomVipPacked = nextVip;
            _syncedRoomBlockedPacked = nextBlocked;
            _syncedRoomAdminStaffPacked = nextAdminStaff;
            _syncedRoomBroadcastSeq = nextBroadcastSeq;
            _syncedRoomBroadcastText = nextBroadcastText;
            _syncedRoomShutdown = nextShutdown;
            _syncedRoomShutdownReason = nextShutdownReason;
            return true;
        }

        private void EvaluateConfigModerationUpdatedEvent()
        {
            if (remoteClient == null) return;
            bool loadedNow = remoteClient.remoteModerationLoaded;
            int revNow = remoteClient.remoteModerationRevision;
            if (loadedNow != _lastHandledConfigModLoaded || (loadedNow && revNow != _lastHandledConfigModRevision))
            {
                _lastHandledConfigModLoaded = loadedNow;
                _lastHandledConfigModRevision = revNow;
                NotifyCreatorEvent("OnVRVideoModerationConfigUpdated");
            }
        }

        private void EnforceLobbyShutdownVisuals(bool shutdownNow, string reasonNow)
        {
            if (shutdownNow)
            {
                bool hadSyncedTrack = _syncedSlotIndex >= 0 ||
                    _syncedServerListSlot >= 0 ||
                    _syncedDynamicSlot >= 0 ||
                    (_syncedRoomId >= 0 && _syncedRoomSlot >= 0) ||
                    (_syncedUrl != null && !string.IsNullOrEmpty(_syncedUrl.Get())) ||
                    !_syncedPaused;

                StopAllBackends();
                if (Networking.IsOwner(gameObject) && hadSyncedTrack)
                {
                    StopPlaybackInternal();
                }

                _statusMessage = "LOCKDOWN";
                _errorMessage = reasonNow;
                ClearCoverEverywhere();
                if (screenManager != null)
                {
                    screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
                    screenManager.ClearCoverTexture();
                }
                if (subtitleController != null)
                {
                    Color lockAccent = new Color(0.94f, 0.27f, 0.27f, 1.0f);
                    Color lockBg = new Color(0.20f, 0.03f, 0.04f, 0.95f);
                    subtitleController.SetPersistentScreenAlert(true, "LOCKDOWN", reasonNow, lockAccent, lockBg);
                }
            }
            else if (_statusMessage == "LOCKDOWN")
            {
                _statusMessage = "Idle";
                _errorMessage = "";
                if (subtitleController != null)
                {
                    if (IsMaintenanceActive())
                    {
                        subtitleController.ShowMaintenanceState(true, GetMaintenanceMessage(), false);
                    }
                    else
                    {
                        subtitleController.SetPersistentScreenAlert(false, "", "", Color.cyan, Color.black);
                        subtitleController.HideNowPlayingToast();
                    }
                }
            }
        }

        private void EvaluateLobbyShutdownAndModerationEvents(bool fireRoomEvents)
        {
            bool shutdownNow = IsLobbyShutdownActive();
            string reasonNow = shutdownNow ? GetLobbyShutdownReason() : "";
            if (shutdownNow)
            {
                EnforceLobbyShutdownVisuals(true, reasonNow);
            }
            else if (_lastCreatorLobbyShutdown)
            {
                EnforceLobbyShutdownVisuals(false, "");
            }

            if (shutdownNow != _lastCreatorLobbyShutdown || (shutdownNow && reasonNow != _lastCreatorLobbyShutdownReason))
            {
                _lastCreatorLobbyShutdown = shutdownNow;
                _lastCreatorLobbyShutdownReason = reasonNow;
                NotifyCreatorEvent("OnVRVideoLobbyShutdown");
            }

            if (!fireRoomEvents || _syncedRemoteRoom < 0)
            {
                return;
            }

            bool live = HasLiveRoomStateForActiveRoom();
            bool pinValid = live ? IsRoomModerationPinValid() : _syncedRoomModPinValid;
            int modSeq = live ? remoteClient.roomModerationSeq : _syncedRoomProcessedModSeq;
            int spawnProt = GetVerifiedRoomSpawnProtectionOverride();
            int boothLock = GetVerifiedRoomControlBoothLockOverride();
            int panicLock = GetVerifiedRoomPanicLockdownOverride();
            int groupMode = GetEffectiveGroupControlMode();
            string adminPacked = live ? VRVideoRules.PackIdentityTokens(remoteClient.roomAdminStaffTokens) : (_syncedRoomAdminStaffPacked != null ? _syncedRoomAdminStaffPacked : "");
            string staffPacked = live ? (pinValid ? VRVideoRules.PackIdentityTokens(remoteClient.roomStaffTokens) : "") : (_syncedRoomStaffPacked != null ? _syncedRoomStaffPacked : "");
            string vipPacked = live ? (pinValid ? VRVideoRules.PackIdentityTokens(remoteClient.roomVipTokens) : "") : (_syncedRoomVipPacked != null ? _syncedRoomVipPacked : "");
            string blockedPacked = live ? (pinValid ? VRVideoRules.PackIdentityTokens(remoteClient.roomBlockedUsers) : "") : (_syncedRoomBlockedPacked != null ? _syncedRoomBlockedPacked : "");

            if (_syncedRemoteRoom != _lastCreatorModRoomId ||
                modSeq != _lastCreatorModSeq ||
                pinValid != _lastCreatorModPinValid ||
                spawnProt != _lastCreatorModSpawnProt ||
                boothLock != _lastCreatorModBoothLock ||
                panicLock != _lastCreatorModPanicLock ||
                groupMode != _lastCreatorModGroupMode ||
                adminPacked != _lastCreatorModAdminStaff ||
                staffPacked != _lastCreatorModRoomStaff ||
                vipPacked != _lastCreatorModRoomVip ||
                blockedPacked != _lastCreatorModRoomBlocked)
            {
                _lastCreatorModRoomId = _syncedRemoteRoom;
                _lastCreatorModSeq = modSeq;
                _lastCreatorModPinValid = pinValid;
                _lastCreatorModSpawnProt = spawnProt;
                _lastCreatorModBoothLock = boothLock;
                _lastCreatorModPanicLock = panicLock;
                _lastCreatorModGroupMode = groupMode;
                _lastCreatorModAdminStaff = adminPacked;
                _lastCreatorModRoomStaff = staffPacked;
                _lastCreatorModRoomVip = vipPacked;
                _lastCreatorModRoomBlocked = blockedPacked;

                if (modSeq > 0 ||
                    spawnProt != VRVideoRules.MOD_TOGGLE_INHERIT ||
                    boothLock != VRVideoRules.MOD_TOGGLE_INHERIT ||
                    panicLock != VRVideoRules.MOD_TOGGLE_INHERIT ||
                    groupMode != VRVideoRules.GROUP_CONTROL_INHERIT ||
                    !string.IsNullOrEmpty(adminPacked) ||
                    !string.IsNullOrEmpty(staffPacked) ||
                    !string.IsNullOrEmpty(vipPacked) ||
                    !string.IsNullOrEmpty(blockedPacked))
                {
                    NotifyCreatorEvent("OnVRVideoRoomModerationUpdated");
                }
            }

            int bSeq = GetVerifiedRoomBroadcastSeq();
            string bText = GetVerifiedRoomBroadcastText();
            if (bSeq > 0 && bSeq != _lastCreatorRoomBroadcastSeq && !string.IsNullOrEmpty(bText))
            {
                _lastCreatorRoomBroadcastSeq = bSeq;
                _lastCreatorRoomBroadcastText = bText;
                _lastRoomPushHighlightUntil = Time.time + 15.0f;
                if (!shutdownNow && subtitleController != null)
                {
                    subtitleController.ShowLobbyPushAlert("LOBBY PUSH", bText, 12.0f);
                }
                NotifyUiStateChanged();
                NotifyCreatorEvent("OnVRVideoRoomBroadcastReceived");
            }
            else if (bSeq == 0)
            {
                _lastCreatorRoomBroadcastSeq = 0;
                _lastCreatorRoomBroadcastText = "";
            }
        }
    }
}
