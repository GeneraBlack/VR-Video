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

        [Header("Defaults (Overridable From NS8 config.json Without World Re-Upload)")]
        public int defaultLockMode = VRVideoRules.LOCK_EVERYONE;
        public float defaultSyncInterval = 5f;
        public float defaultSyncDriftThreshold = 2.5f;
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
        [UdonSynced] private double _syncedStartServerTime = 0.0;
        [UdonSynced] private float _syncedPauseTime = 0f;
        [UdonSynced] private int _syncedPlaybackNonce = 0;
        [UdonSynced] private int _syncedSeekNonce = 0;
        [UdonSynced] private string _syncedTitle = "";

        // Synced Queue & Fair-Queue Round-Robin
        [UdonSynced] private VRCUrl[] _queueUrls = new VRCUrl[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueSlots = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueServerListSlots = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueRoomIds = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueRoomSlots = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueDynamicSlots = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueMediaTypes = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private string[] _queueTitles = new string[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueOwnerIds = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int _queueCount = 0;
        [UdonSynced] private bool _syncedFairQueueEnabled = false;
        [UdonSynced] private int _lastPlayedOwnerId = -1;

        // Synced Vote-to-Skip (reset whenever _syncedPlaybackNonce increments)
        [UdonSynced] private int[] _skipVoterIds = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int _skipVoterCount = 0;

        // Synced Approval Queue (LOCK_APPROVAL, 8 slots)
        [UdonSynced] private VRCUrl[] _pendingUrls = new VRCUrl[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private int[] _pendingSlots = new int[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private int[] _pendingServerListSlots = new int[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private string[] _pendingTitles = new string[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private int[] _pendingMediaTypes = new int[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private string[] _pendingSubmitters = new string[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private int[] _pendingSubmitterIds = new int[VRVideoRules.MAX_PENDING_QUEUE];
        [UdonSynced] private int _pendingCount = 0;

        // Synced Web-Remote Room, Per-Room Idle Branding, In-World Room PIN Lock & SponsorBlock Auto-Skip
        [UdonSynced] private int _syncedRemoteRoom = -1; // -1 = Off, 0..511 = Room 01..512
        [UdonSynced] private int _syncedRoomProcessedRevision = -1;
        [UdonSynced] private int _syncedRoomProcessedSeq = -1;
        [UdonSynced] private int _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;
        [UdonSynced] private string _syncedRoomBrandingVersion = "";
        [UdonSynced] private bool _syncedWorldPinEnabled = false;
        [UdonSynced] private string _syncedWorldPin = "";
        [UdonSynced] private bool _syncedAutoSkipSponsors = false;

        // ---- Local Runtime State ----
        private int _localNonce = -1;
        private int _localSeekNonce = -1;
        private bool _localPaused = false;
        private int _localRemoteRoom = -1;
        private bool _hasDeserialized = false;
        private bool _queueInitialized = false;
        private int _loadToken = 0;
        private int _pendingRetryToken = -1;
        private int _deferredLoadToken = -1;
        private VRCUrl _deferredUrl;
        private int _deferredBackend = VRVideoRules.BACKEND_AVPRO;
        private float _lastLoadUrlTime = -100f;
        private const float VRCHAT_LOAD_COOLDOWN_SECONDS = 5.4f;
        private const float ROOM_POLL_INTERVAL_SECONDS = 10.0f;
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

        // Preallocated buffers for zero-GC active voter counting
        private VRCPlayerApi[] _playerCache;
        private int[] _activePlayerIdCache;

        private void Start()
        {
            EnsureQueueArrays();

            if (!_hasDeserialized && Networking.IsOwner(gameObject))
            {
                _syncedLockMode = defaultLockMode;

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
                ApplyIdleBrandingLocally();
            }
            else
            {
                ApplyRemoteRoomLocally();
                ApplyIdleBrandingLocally();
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
                    screenManager.SetPlaybackVisualState(
                        _activeBackend,
                        !_syncedPaused,
                        _syncedMediaType == VRVideoRules.MEDIA_AUDIO,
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
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return true;
            return VRVideoRules.CanControl(_syncedLockMode, local.isMaster, local.isInstanceOwner);
        }

        public bool CanLocalPlayerModerate()
        {
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return true;
            return local.isMaster || local.isInstanceOwner;
        }

        public bool CanLocalPlayerSubmit()
        {
            if (CanLocalPlayerControl()) return true;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return true;
            return VRVideoRules.CanSubmitPending(_syncedLockMode, local.isMaster, local.isInstanceOwner);
        }

        private bool ShouldRouteToApprovalQueue()
        {
            if (CanLocalPlayerControl()) return false;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return false;
            return VRVideoRules.CanSubmitPending(_syncedLockMode, local.isMaster, local.isInstanceOwner);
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
            for (int i = 0; i < VRVideoRules.MAX_QUEUE_SIZE; i++)
            {
                _queueUrls[i] = VRCUrl.Empty;
                _queueSlots[i] = -1;
                _queueServerListSlots[i] = -1;
                _queueRoomIds[i] = -1;
                _queueRoomSlots[i] = -1;
                _queueDynamicSlots[i] = -1;
                _queueMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
                _queueTitles[i] = "";
                _queueOwnerIds[i] = -1;
            }
            _queueCount = 0;
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void TogglePause()
        {
            if (!CanLocalPlayerControl()) return;
            if (_syncedMediaType == VRVideoRules.MEDIA_LIVE) return;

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
            RequestSerialization();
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
            RequestSerialization();
            ApplyLoopLocally();
            NotifyUiStateChanged();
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

            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void ClearAbLoop()
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedAbLoopStart = -1f;
            _syncedAbLoopEnd = -1f;
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void CycleLockMode()
        {
            if (!CanLocalPlayerModerate()) return;

            TakeOwnership();
            _syncedLockMode = (_syncedLockMode + 1) % 4;
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void SetBackendOverride(int backendMode)
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedBackendOverride = backendMode;
            AdvancePlaybackNonce();
            CommitAndApply();
        }

        public void ReloadLocal()
        {
            _retryCount = 0;
            _triedFallbackBackend = false;
            _triedNs8Fallback = false;
            _activeFallbackSlot = -1;
            _activeFallbackIsServerList = false;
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
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public bool IsFairQueueEnabled()
        {
            return _syncedFairQueueEnabled;
        }

        // ---- Vote-to-Skip API ----

        public void VoteSkip()
        {
            if (IsIdleForAutoStart()) return;
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local == null) return;
            EnsureQueueArrays();

            int pid = local.playerId;
            if (HasPlayerVotedSkip(pid)) return;

            TakeOwnership();
            CompactSkipVoters();

            if (_skipVoterCount < VRVideoRules.MAX_QUEUE_SIZE)
            {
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

            RequestSerialization();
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
            int activeCount = CollectActivePlayerIds();
            if (activeCount <= 0)
            {
                return _skipVoterCount;
            }
            return VRVideoRules.CountActiveVoters(_skipVoterIds, _skipVoterCount, _activePlayerIdCache, activeCount);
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

            VRCUrl url = _pendingUrls[index];
            int slot = _pendingSlots[index];
            int slSlot = _pendingServerListSlots[index];
            string title = _pendingTitles[index];
            int mType = _pendingMediaTypes[index];
            int submitterId = _pendingSubmitterIds[index];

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
                RequestSerialization();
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
            RequestSerialization();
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
            _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;
            _syncedRoomBrandingVersion = "";
            RequestSerialization();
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
            _syncedRoomBrandingMode = VRVideoRules.BRANDING_GLOBAL;
            _syncedRoomBrandingVersion = "";
            RequestSerialization();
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

        public void CycleRemoteRoom()
        {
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
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void RegenerateWorldPin()
        {
            if (!CanLocalPlayerModerate()) return;
            TakeOwnership();
            _syncedWorldPinEnabled = true;
            _syncedWorldPin = UnityEngine.Random.Range(1000, 10000).ToString();
            RequestSerialization();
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
            RequestSerialization();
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
        public string GetQueueTitle(int index) { return (index >= 0 && index < _queueCount) ? _queueTitles[index] : ""; }
        public bool IsUsingNs8Fallback() { return _activeFallbackSlot >= 0; }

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
                }
                EnforceTimeSync(forceSeek);
            }

            ApplyRemoteRoomLocally();
            ApplyIdleBrandingLocally();
            NotifyUiStateChanged();
        }

        public override void OnPlayerJoined(VRCPlayerApi player)
        {
            EnsureQueueArrays();
            if (Networking.IsOwner(gameObject))
            {
                RequestSerialization();
            }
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
            if (!Networking.IsOwner(gameObject)) return;

            if (_syncedRemoteRoom >= 0 && remoteClient != null && remoteClient.enableRemoteService)
            {
                remoteClient.RequestRoomState(_syncedRemoteRoom);
                EnsureRoomPollScheduled();
            }

            if (_skipVoterCount > 0)
            {
                EvaluateSkipQuorumAsOwner();
            }
        }

        public void HandleRemoteConfigUpdated()
        {
            if (screenManager != null && remoteClient != null)
            {
                screenManager.SetAudioVisualizerEnabled(remoteClient.remoteAudioVisualizerEnabled);
            }
            if (_waitingForFreeRoomFromConfig && _syncedRemoteRoom < 0 && Networking.IsOwner(gameObject))
            {
                _waitingForFreeRoomFromConfig = false;
                AssignFreeRemoteRoomAsOwner();
            }
            ApplyIdleBrandingLocally();
            NotifyUiStateChanged();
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
        }

        public void HandleRemoteRoomStateUpdated()
        {
            if (remoteClient == null || _syncedRemoteRoom < 0) return;
            if (remoteClient.roomStateId != _syncedRemoteRoom) return;

            if (Networking.IsOwner(gameObject))
            {
                int rev = remoteClient.roomStateRevision;
                int itemCount = remoteClient.roomStateItemCount;

                // Baseline existing room items on first poll or room reset so stale history is not replayed.
                // Stored in [UdonSynced] fields so ownership transfers never duplicate or drop room pushes.
                if (_syncedRoomProcessedSeq < 0 || rev < _syncedRoomProcessedRevision)
                {
                    _syncedRoomProcessedRevision = rev;
                    int maxSeq = 0;
                    int eventJoinIdx = -1;
                    int eventJoinPlayNowSeq = -1;
                    for (int i = 0; i < itemCount; i++)
                    {
                        int seqVal = remoteClient.roomStateItemSeqs[i];
                        if (seqVal > maxSeq)
                        {
                            maxSeq = seqVal;
                        }
                        bool isPlayNowItem = remoteClient.roomStateItemPlayNow != null &&
                            i < remoteClient.roomStateItemPlayNow.Length &&
                            remoteClient.roomStateItemPlayNow[i];
                        if (isPlayNowItem && seqVal > eventJoinPlayNowSeq)
                        {
                            eventJoinPlayNowSeq = seqVal;
                            eventJoinIdx = i;
                        }
                    }
                    _syncedRoomProcessedSeq = maxSeq;

                    bool joinedActiveEvent = false;
                    if (remoteClient.roomStateEventSyncEnabled &&
                        remoteClient.roomStateEventStartedAtUnix > 0.0 &&
                        itemCount > 0 &&
                        IsIdleForAutoStart())
                    {
                        int joinIdx = eventJoinIdx >= 0 ? eventJoinIdx : 0;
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
                        RequestSerialization();
                    }
                }
                else if (rev > _syncedRoomProcessedRevision || HasUnprocessedRoomSeq(itemCount))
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
                        RequestSerialization();
                    }
                }

                // Sync per-room idle branding mode & version (v2.1.0), enforcing In-World PIN Lock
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

                bool brandingAllowed = true;
                if (_syncedWorldPinEnabled && !string.IsNullOrEmpty(_syncedWorldPin) && nextBrandingMode != VRVideoRules.BRANDING_GLOBAL)
                {
                    string expectedTag = VRVideoRules.ComputeRoomPinTag(_syncedRemoteRoom, remoteClient.roomStateBrandingSeq, _syncedWorldPin);
                    string actualTag = remoteClient.roomStateBrandingPinTag != null ? remoteClient.roomStateBrandingPinTag : "";
                    if (string.IsNullOrEmpty(actualTag) || actualTag != expectedTag)
                    {
                        brandingAllowed = false;
                    }
                }

                if (brandingAllowed)
                {
                    string curBrandingVer = _syncedRoomBrandingVersion != null ? _syncedRoomBrandingVersion : "";
                    if (nextBrandingMode != _syncedRoomBrandingMode || nextBrandingVer != curBrandingVer)
                    {
                        _syncedRoomBrandingMode = nextBrandingMode;
                        _syncedRoomBrandingVersion = nextBrandingVer;
                        RequestSerialization();
                    }
                }

                TryAlignEventSyncAsOwner(false);
            }

            ApplyIdleBrandingLocally();
            NotifyUiStateChanged();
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
            _isLoading = false;
            _isReady = true;
            _trackEnded = false;
            _hasPlaybackFailed = false;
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
                    audioLinkBridge.TriggerFadeIn();
                }
                _activePlayer.Play();
                TryAlignEventSyncAsOwner(false);
                EnforceTimeSync(true);
                TriggerNowPlayingToastIfNewTrack();
                DispatchCreatorTrackStartedIfNewTrack();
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
            _isReady = true;
            _trackEnded = false;
            if (!_syncedPaused && audioLinkBridge != null && _lastFadeInNonce != _syncedPlaybackNonce)
            {
                _lastFadeInNonce = _syncedPlaybackNonce;
                audioLinkBridge.TriggerFadeIn();
            }
            EnforceTimeSync(false);
            TriggerNowPlayingToastIfNewTrack();
            DispatchCreatorTrackStartedIfNewTrack();
            EvaluateAndDispatchCreatorStateEvents();
            NotifyUiStateChanged();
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
                _trackEnded = true;
                _statusMessage = "Ended";
                if (Networking.IsOwner(gameObject))
                {
                    _syncedPaused = true;
                    _localPaused = true;
                    _syncedPauseTime = 0f;
                    RequestSerialization();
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
                RequestSerialization();
            }
        }

        public void HandleBackendPause(int backendId) { NotifyUiStateChanged(); }
        public void HandleBackendPlay(int backendId) { NotifyUiStateChanged(); }

        public void HandleBackendError(int backendId, VideoError error)
        {
            if (backendId != _activeBackend) return;
            _isLoading = false;
            _isReady = false;

            if (error == VideoError.AccessDenied)
            {
                _hasPlaybackFailed = true;
                _errorMessage = "Access denied: Enable 'Allow Untrusted URLs' in VRChat Settings.";
                _statusMessage = "Error";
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
            }

            NotifyUiStateChanged();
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

        private void EnsureQueueArrays()
        {
            int qMax = VRVideoRules.MAX_QUEUE_SIZE;
            bool reallocated = false;
            if (_queueUrls == null || _queueUrls.Length != qMax) { _queueUrls = new VRCUrl[qMax]; reallocated = true; }
            if (_queueSlots == null || _queueSlots.Length != qMax) { _queueSlots = new int[qMax]; reallocated = true; }
            if (_queueServerListSlots == null || _queueServerListSlots.Length != qMax) { _queueServerListSlots = new int[qMax]; reallocated = true; }
            if (_queueRoomIds == null || _queueRoomIds.Length != qMax) { _queueRoomIds = new int[qMax]; reallocated = true; }
            if (_queueRoomSlots == null || _queueRoomSlots.Length != qMax) { _queueRoomSlots = new int[qMax]; reallocated = true; }
            if (_queueDynamicSlots == null || _queueDynamicSlots.Length != qMax) { _queueDynamicSlots = new int[qMax]; reallocated = true; }
            if (_queueMediaTypes == null || _queueMediaTypes.Length != qMax) { _queueMediaTypes = new int[qMax]; reallocated = true; }
            if (_queueTitles == null || _queueTitles.Length != qMax) { _queueTitles = new string[qMax]; reallocated = true; }
            if (_queueOwnerIds == null || _queueOwnerIds.Length != qMax) { _queueOwnerIds = new int[qMax]; reallocated = true; }
            if (_skipVoterIds == null || _skipVoterIds.Length != qMax) { _skipVoterIds = new int[qMax]; reallocated = true; }

            int pMax = VRVideoRules.MAX_PENDING_QUEUE;
            if (_pendingUrls == null || _pendingUrls.Length != pMax) { _pendingUrls = new VRCUrl[pMax]; reallocated = true; }
            if (_pendingSlots == null || _pendingSlots.Length != pMax) { _pendingSlots = new int[pMax]; reallocated = true; }
            if (_pendingServerListSlots == null || _pendingServerListSlots.Length != pMax) { _pendingServerListSlots = new int[pMax]; reallocated = true; }
            if (_pendingTitles == null || _pendingTitles.Length != pMax) { _pendingTitles = new string[pMax]; reallocated = true; }
            if (_pendingMediaTypes == null || _pendingMediaTypes.Length != pMax) { _pendingMediaTypes = new int[pMax]; reallocated = true; }
            if (_pendingSubmitters == null || _pendingSubmitters.Length != pMax) { _pendingSubmitters = new string[pMax]; reallocated = true; }
            if (_pendingSubmitterIds == null || _pendingSubmitterIds.Length != pMax) { _pendingSubmitterIds = new int[pMax]; reallocated = true; }

            if (reallocated)
            {
                _queueInitialized = false;
            }
            if (_queueInitialized) return;
            _queueInitialized = true;

            for (int i = 0; i < qMax; i++)
            {
                if (_queueUrls[i] == null) _queueUrls[i] = VRCUrl.Empty;
                if (_queueTitles[i] == null) _queueTitles[i] = "";
                if (i >= _queueCount)
                {
                    _queueSlots[i] = -1;
                    _queueServerListSlots[i] = -1;
                    _queueRoomIds[i] = -1;
                    _queueRoomSlots[i] = -1;
                    _queueDynamicSlots[i] = -1;
                    _queueOwnerIds[i] = -1;
                }
            }

            for (int i = 0; i < pMax; i++)
            {
                if (_pendingUrls[i] == null) _pendingUrls[i] = VRCUrl.Empty;
                if (_pendingTitles[i] == null) _pendingTitles[i] = "";
                if (_pendingSubmitters[i] == null) _pendingSubmitters[i] = "";
                if (i >= _pendingCount)
                {
                    _pendingSlots[i] = -1;
                    _pendingServerListSlots[i] = -1;
                    _pendingMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
                    _pendingSubmitterIds[i] = -1;
                }
            }
        }

        private void AdvancePlaybackNonce()
        {
            _syncedPlaybackNonce++;
            _syncedAbLoopStart = -1f;
            _syncedAbLoopEnd = -1f;
            _lastAbLoopWrapTime = -10f;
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
            _queueUrls[idx] = hasUrl ? _syncedUrl : VRCUrl.Empty;
            _queueSlots[idx] = _syncedSlotIndex;
            _queueServerListSlots[idx] = _syncedServerListSlot;
            _queueRoomIds[idx] = _syncedRoomId;
            _queueRoomSlots[idx] = _syncedRoomSlot;
            _queueDynamicSlots[idx] = _syncedDynamicSlot;
            _queueMediaTypes[idx] = _syncedMediaType;
            _queueTitles[idx] = string.IsNullOrEmpty(_syncedTitle) ? "Track" : _syncedTitle;
            _queueOwnerIds[idx] = _lastPlayedOwnerId;
            _queueCount++;
        }

        private void ResetSkipVotes()
        {
            EnsureQueueArrays();
            for (int i = 0; i < VRVideoRules.MAX_QUEUE_SIZE; i++)
            {
                _skipVoterIds[i] = 0;
            }
            _skipVoterCount = 0;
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
                RequestSerialization();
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
            _pendingUrls[idx] = url != null ? url : VRCUrl.Empty;
            _pendingSlots[idx] = slot;
            _pendingServerListSlots[idx] = serverListSlot;
            _pendingTitles[idx] = string.IsNullOrEmpty(title) ? "Pending Item" : title;
            _pendingMediaTypes[idx] = mediaType;
            _pendingSubmitters[idx] = GetLocalPlayerName();
            _pendingSubmitterIds[idx] = GetLocalPlayerId();
            _pendingCount++;

            _statusMessage = "Submitted for approval (" + _pendingCount.ToString() + ")";
            RequestSerialization();
            NotifyUiStateChanged();
        }

        private void RemovePendingAt(int index)
        {
            if (index < 0 || index >= _pendingCount) return;
            for (int i = index + 1; i < _pendingCount; i++)
            {
                _pendingUrls[i - 1] = _pendingUrls[i];
                _pendingSlots[i - 1] = _pendingSlots[i];
                _pendingServerListSlots[i - 1] = _pendingServerListSlots[i];
                _pendingTitles[i - 1] = _pendingTitles[i];
                _pendingMediaTypes[i - 1] = _pendingMediaTypes[i];
                _pendingSubmitters[i - 1] = _pendingSubmitters[i];
                _pendingSubmitterIds[i - 1] = _pendingSubmitterIds[i];
            }
            _pendingCount--;
            _pendingUrls[_pendingCount] = VRCUrl.Empty;
            _pendingSlots[_pendingCount] = -1;
            _pendingServerListSlots[_pendingCount] = -1;
            _pendingTitles[_pendingCount] = "";
            _pendingMediaTypes[_pendingCount] = VRVideoRules.MEDIA_VIDEO;
            _pendingSubmitters[_pendingCount] = "";
            _pendingSubmitterIds[_pendingCount] = -1;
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
            _queueUrls[idx] = url;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = -1;
            _queueRoomIds[idx] = -1;
            _queueRoomSlots[idx] = -1;
            _queueDynamicSlots[idx] = -1;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = string.IsNullOrEmpty(title) ? url.Get() : title;
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestSerialization();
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
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = slotIndex;
            _queueServerListSlots[idx] = -1;
            _queueRoomIds[idx] = -1;
            _queueRoomSlots[idx] = -1;
            _queueDynamicSlots[idx] = -1;
            _queueMediaTypes[idx] = mType;
            _queueTitles[idx] = title;
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestSerialization();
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
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = slotIndex;
            _queueRoomIds[idx] = -1;
            _queueRoomSlots[idx] = -1;
            _queueDynamicSlots[idx] = -1;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title;
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestSerialization();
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
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = -1;
            _queueRoomIds[idx] = roomId;
            _queueRoomSlots[idx] = roomSlot;
            _queueDynamicSlots[idx] = dynSlot;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = string.IsNullOrEmpty(title) ? ("Room #" + VRVideoRules.FormatRoomNumber(roomId) + " Slot " + (roomSlot >= 0 ? roomSlot : dynSlot).ToString()) : title;
            _queueOwnerIds[idx] = ownerId;
            _queueCount++;
            RequestSerialization();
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
            _syncedTitle = title;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            ClearActiveKaraokeMetadata();
            AdvancePlaybackNonce();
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
            _syncedTitle = string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            ClearActiveKaraokeMetadata();
            AdvancePlaybackNonce();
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
            _syncedTitle = string.IsNullOrEmpty(title) ? ("Room #" + VRVideoRules.FormatRoomNumber(roomId) + " Slot " + (roomSlot >= 0 ? roomSlot : dynSlot).ToString()) : title;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            PopulateActiveKaraokeMetadataFromRoom(roomId, roomSlot, dynSlot);
            AdvancePlaybackNonce();
            CommitAndApply();
        }

        private void PlayNextInQueueInternal()
        {
            if (_queueCount <= 0) return;
            EnsureQueueArrays();

            int pickIdx = VRVideoRules.SelectNextQueueIndex(_queueOwnerIds, _queueCount, _lastPlayedOwnerId, _syncedFairQueueEnabled);
            if (pickIdx < 0 || pickIdx >= _queueCount) return;

            VRCUrl nextUrl = _queueUrls[pickIdx];
            int nextSlot = _queueSlots[pickIdx];
            int nextServerListSlot = _queueServerListSlots[pickIdx];
            int nextRoomId = _queueRoomIds[pickIdx];
            int nextRoomSlot = _queueRoomSlots[pickIdx];
            int nextDynamicSlot = _queueDynamicSlots[pickIdx];
            int nextMediaType = _queueMediaTypes[pickIdx];
            string nextTitle = _queueTitles[pickIdx];
            int nextOwnerId = _queueOwnerIds[pickIdx];

            TakeOwnership();
            for (int i = pickIdx + 1; i < _queueCount; i++)
            {
                _queueUrls[i - 1] = _queueUrls[i];
                _queueSlots[i - 1] = _queueSlots[i];
                _queueServerListSlots[i - 1] = _queueServerListSlots[i];
                _queueRoomIds[i - 1] = _queueRoomIds[i];
                _queueRoomSlots[i - 1] = _queueRoomSlots[i];
                _queueDynamicSlots[i - 1] = _queueDynamicSlots[i];
                _queueMediaTypes[i - 1] = _queueMediaTypes[i];
                _queueTitles[i - 1] = _queueTitles[i];
                _queueOwnerIds[i - 1] = _queueOwnerIds[i];
            }
            _queueCount = VRVideoRules.ShiftQueueOnPop(_queueCount);
            _queueUrls[_queueCount] = VRCUrl.Empty;
            _queueSlots[_queueCount] = -1;
            _queueServerListSlots[_queueCount] = -1;
            _queueRoomIds[_queueCount] = -1;
            _queueRoomSlots[_queueCount] = -1;
            _queueDynamicSlots[_queueCount] = -1;
            _queueMediaTypes[_queueCount] = VRVideoRules.MEDIA_VIDEO;
            _queueTitles[_queueCount] = "";
            _queueOwnerIds[_queueCount] = -1;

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
                RequestSerialization();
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
            _syncedTitle = string.IsNullOrEmpty(title) ? url.Get() : title;
            _syncedMediaType = mediaType;
            _syncedBackendOverride = backendOverride;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _lastPlayedOwnerId = ownerId;
            ClearActiveKaraokeMetadata();
            AdvancePlaybackNonce();
            CommitAndApply();
        }

        private void StopPlaybackInternal()
        {
            _hasPlaybackFailed = false;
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

            TakeOwnership();
            _syncedPauseTime = targetSeconds;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds() - (double)targetSeconds;
            _syncedSeekNonce++;
            _localSeekNonce = _syncedSeekNonce;
            RequestSerialization();

            if (_activePlayer != null && _isReady)
            {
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

        private void ApplyRemoteRoomLocally()
        {
            if (_syncedRemoteRoom != _localRemoteRoom)
            {
                _localRemoteRoom = _syncedRemoteRoom;

                if (remoteClient != null && remoteClient.enableRemoteService)
                {
                    if (_syncedRemoteRoom >= 0)
                    {
                        remoteClient.RequestRoomQr(_syncedRemoteRoom);
                        if (Networking.IsOwner(gameObject))
                        {
                            remoteClient.RequestRoomState(_syncedRemoteRoom);
                            EnsureRoomPollScheduled();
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
            }

            ApplyIdleBrandingLocally();
        }

        private void ApplyIdleBrandingLocally()
        {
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

        private void EnsureRoomPollScheduled()
        {
            if (_roomPollScheduled || _syncedRemoteRoom < 0) return;
            _roomPollScheduled = true;
            SendCustomEventDelayedSeconds(nameof(_PollRemoteRoom), ROOM_POLL_INTERVAL_SECONDS);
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
                Networking.SetOwner(Networking.LocalPlayer, gameObject);
            }
        }

        private void CommitAndApply()
        {
            _localNonce = _syncedPlaybackNonce;
            _localSeekNonce = _syncedSeekNonce;
            _localPaused = _syncedPaused;
            _retryCount = 0;
            _triedFallbackBackend = false;
            _triedNs8Fallback = false;
            _activeFallbackSlot = -1;
            _activeFallbackIsServerList = false;
            _lastAutoSkippedEnd = -1f;
            RequestSerialization();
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
            _trackEnded = false;
            _hasPlaybackFailed = false;
            _lastAutoSkippedEnd = -1f;
            StopAllBackends();

            if (subtitleController != null)
            {
                subtitleController.ClearCues();
            }
            if (remoteClient != null)
            {
                remoteClient.ClearActiveSubtitles();
            }

            RefreshActiveTrackMetadata();

            VRCUrl targetUrl = ResolveEffectiveUrl();
            if (targetUrl == null || string.IsNullOrEmpty(targetUrl.Get()))
            {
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
                }
                EvaluateAndDispatchCreatorStateEvents();
                return;
            }

            RequestActiveTrackMediaAssets();

            int platformDefault = remoteClient != null
                ? remoteClient.GetPlatformDefaultBackend()
                : VRVideoRules.BACKEND_AVPRO;

            int chosenBackend = VRVideoRules.ResolveBackend(
                _syncedBackendOverride,
                _syncedMediaType,
                targetUrl.Get(),
                platformDefault,
                remoteClient != null ? remoteClient.domainOverrideKeys : null,
                remoteClient != null ? remoteClient.domainOverrideBackends : null,
                avProPlayer != null,
                unityVideoPlayer != null);

            LoadOrDeferBackend(targetUrl, chosenBackend, "Loading (cooldown)...");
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
            _lastLoadUrlTime = Time.realtimeSinceStartup;
            _activePlayer.LoadURL(targetUrl);
        }

        private void StopAllBackends()
        {
            _isLoading = false;
            _isReady = false;
            if (avProPlayer != null) avProPlayer.Stop();
            if (unityVideoPlayer != null) unityVideoPlayer.Stop();
        }

        private void ApplyPauseStateLocally()
        {
            if (_activePlayer == null || !_isReady) return;
            if (_syncedPaused)
            {
                if (audioLinkBridge != null)
                {
                    audioLinkBridge.TriggerFadeOut();
                }
                _activePlayer.Pause();
                _activePlayer.SetTime(_syncedPauseTime);
            }
            else
            {
                if (audioLinkBridge != null)
                {
                    audioLinkBridge.TriggerFadeIn();
                }
                _activePlayer.Play();
                EnforceTimeSync(true);
            }
            EvaluateAndDispatchCreatorStateEvents();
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
                _syncedStartServerTime = serverNow - (double)targetTime;
                _syncedPauseTime = targetTime;
                _syncedSeekNonce++;
                _localSeekNonce = _syncedSeekNonce;
                RequestSerialization();
                if (_activePlayer != null && _isReady)
                {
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

            float target = VRVideoRules.ComputeTargetTime(
                _syncedStartServerTime,
                Networking.GetServerTimeInSeconds(),
                _syncedPaused,
                _syncedPauseTime,
                duration,
                _syncedLoop);

            if (forceSeek || VRVideoRules.ShouldCorrectDriftLoopAware(
                _activePlayer.GetTime(),
                target,
                GetSyncDriftThreshold(),
                false,
                _syncedLoop,
                duration))
            {
                _activePlayer.SetTime(target);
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
    }
}
