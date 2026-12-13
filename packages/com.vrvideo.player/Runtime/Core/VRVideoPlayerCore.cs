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
    /// consumes NethServer 8 v1 platform slots & remote config when enabled.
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

        [Header("Editor-Baked Local Playlist (Works 100% Without Server)")]
        public VRCUrl[] localPlaylistUrls;
        public string[] localPlaylistTitles;
        public int[] localPlaylistMediaTypes;
        public int[] localPlaylistFallbackSlots;
        public bool autoPlayFirstLocalItem = false;

        [Header("NS8 Fallback Policy (Direct-First Like Standard Players)")]
        public bool autoFallbackToNs8OnError = true;

        [Header("UI Listeners (Receive OnVRVideoStateChanged / OnVRVideoCatalogUpdated)")]
        public UdonSharpBehaviour[] uiListeners;

        [Header("Defaults (Overridable From NS8 config.json Without World Re-Upload)")]
        public int defaultLockMode = VRVideoRules.LOCK_EVERYONE;
        public float defaultSyncInterval = 5f;
        public float defaultSyncDriftThreshold = 2.5f;
        public float defaultRetryDelay = 5f;
        public int defaultMaxRetries = 3;

        // ---- Synced Network State ----
        [UdonSynced] private VRCUrl _syncedUrl = VRCUrl.Empty;
        [UdonSynced] private int _syncedSlotIndex = -1;
        [UdonSynced] private int _syncedServerListSlot = -1;
        [UdonSynced] private int _syncedMediaType = VRVideoRules.MEDIA_VIDEO;
        [UdonSynced] private int _syncedBackendOverride = VRVideoRules.BACKEND_AUTO;
        [UdonSynced] private bool _syncedPaused = false;
        [UdonSynced] private bool _syncedLoop = false;
        [UdonSynced] private int _syncedLockMode = VRVideoRules.LOCK_EVERYONE;
        [UdonSynced] private double _syncedStartServerTime = 0.0;
        [UdonSynced] private float _syncedPauseTime = 0f;
        [UdonSynced] private int _syncedPlaybackNonce = 0;
        [UdonSynced] private int _syncedSeekNonce = 0;
        [UdonSynced] private string _syncedTitle = "";

        [UdonSynced] private VRCUrl[] _queueUrls = new VRCUrl[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueSlots = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueServerListSlots = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int[] _queueMediaTypes = new int[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private string[] _queueTitles = new string[VRVideoRules.MAX_QUEUE_SIZE];
        [UdonSynced] private int _queueCount = 0;

        // ---- Local Runtime State ----
        private int _localNonce = -1;
        private int _localSeekNonce = -1;
        private bool _localPaused = false;
        private bool _hasDeserialized = false;
        private bool _queueInitialized = false;
        private int _loadToken = 0;
        private int _pendingRetryToken = -1;
        private int _deferredLoadToken = -1;
        private VRCUrl _deferredUrl;
        private int _deferredBackend = VRVideoRules.BACKEND_AVPRO;
        private float _lastLoadUrlTime = -100f;
        private const float VRCHAT_LOAD_COOLDOWN_SECONDS = 5.4f;
        private int _activeBackend = VRVideoRules.BACKEND_AUTO;
        private BaseVRCVideoPlayer _activePlayer;
        private bool _isLoading = false;
        private bool _isReady = false;
        private bool _triedFallbackBackend = false;
        private bool _triedNs8Fallback = false;
        private int _activeFallbackSlot = -1;
        private bool _activeFallbackIsServerList = false;
        private int _activeLocalPlaylistIndex = -1;
        private int _retryCount = 0;
        private float _nextSyncCheckTime = 0f;
        private string _statusMessage = "Idle";
        private string _errorMessage = "";

        private void Start()
        {
            EnsureQueueArrays();

            if (!_hasDeserialized && Networking.IsOwner(gameObject))
            {
                _syncedLockMode = defaultLockMode;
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
                PlayDirectUrlInternal(localPlaylistUrls[0], title, mType, VRVideoRules.BACKEND_AUTO);
            }
            else
            {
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

                if (!_syncedPaused && Time.time >= _nextSyncCheckTime)
                {
                    _nextSyncCheckTime = Time.time + GetSyncInterval();
                    EnforceTimeSync(false);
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

        public void PlayDirectUrl(VRCUrl url)
        {
            if (!CanLocalPlayerControl() || url == null || string.IsNullOrEmpty(url.Get())) return;
            string raw = url.Get();
            int detected = VRVideoRules.DetectMediaType(raw, VRVideoRules.MEDIA_VIDEO, GetAudioExtensions());
            // Always reset to BACKEND_AUTO on new track so audio-only URLs route to UnityVideo
            PlayDirectUrlInternal(url, raw, detected, VRVideoRules.BACKEND_AUTO);
        }

        public void PlayLocalPlaylistIndex(int index)
        {
            if (!CanLocalPlayerControl() || localPlaylistUrls == null) return;
            if (index < 0 || index >= localPlaylistUrls.Length) return;
            VRCUrl url = localPlaylistUrls[index];
            if (url == null || string.IsNullOrEmpty(url.Get())) return;

            string title = (localPlaylistTitles != null && index < localPlaylistTitles.Length && !string.IsNullOrEmpty(localPlaylistTitles[index]))
                ? localPlaylistTitles[index]
                : ("Track " + (index + 1).ToString());
            int mType = (localPlaylistMediaTypes != null && index < localPlaylistMediaTypes.Length)
                ? localPlaylistMediaTypes[index]
                : VRVideoRules.DetectMediaType(url.Get(), VRVideoRules.MEDIA_VIDEO, GetAudioExtensions());

            PlayDirectUrlInternal(url, title, mType, VRVideoRules.BACKEND_AUTO, index);
        }

        public void PlayRemoteSlot(int slotIndex)
        {
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            PlayRemoteSlotInternal(slotIndex);
        }

        public void PlayServerListSlot(int slotIndex, string title, int mediaType, int preferredBackend)
        {
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            PlayServerListSlotInternal(slotIndex, title, mediaType, preferredBackend);
        }

        public void EnqueueServerListSlot(int slotIndex, string title, int mediaType, int preferredBackend)
        {
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            if (slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            if (IsIdleForAutoStart())
            {
                PlayServerListSlotInternal(slotIndex, title, mediaType, preferredBackend);
                return;
            }

            TakeOwnership();
            int idx = _queueCount;
            _queueUrls[idx] = VRCUrl.Empty;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = slotIndex;
            _queueMediaTypes[idx] = mediaType;
            _queueTitles[idx] = string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title;
            _queueCount++;
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void EnqueueDirectUrl(VRCUrl url)
        {
            if (!CanLocalPlayerControl() || url == null || string.IsNullOrEmpty(url.Get())) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            string raw = url.Get();
            int mType = VRVideoRules.DetectMediaType(raw, VRVideoRules.MEDIA_VIDEO, GetAudioExtensions());

            if (IsIdleForAutoStart())
            {
                PlayDirectUrlInternal(url, raw, mType, VRVideoRules.BACKEND_AUTO);
                return;
            }

            TakeOwnership();
            int idx = _queueCount;
            _queueUrls[idx] = url;
            _queueSlots[idx] = -1;
            _queueServerListSlots[idx] = -1;
            _queueMediaTypes[idx] = mType;
            _queueTitles[idx] = raw;
            _queueCount++;
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void EnqueueRemoteSlot(int slotIndex)
        {
            if (!CanLocalPlayerControl() || remoteClient == null) return;
            if (slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SLOTS) return;
            if (_queueCount >= VRVideoRules.MAX_QUEUE_SIZE) return;
            EnsureQueueArrays();

            if (IsIdleForAutoStart())
            {
                PlayRemoteSlotInternal(slotIndex);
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
            _queueMediaTypes[idx] = mType;
            _queueTitles[idx] = title;
            _queueCount++;
            RequestSerialization();
            NotifyUiStateChanged();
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
                _queueMediaTypes[i] = VRVideoRules.MEDIA_VIDEO;
                _queueTitles[i] = "";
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

        public void ToggleLoop()
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedLoop = !_syncedLoop;
            RequestSerialization();
            ApplyLoopLocally();
            NotifyUiStateChanged();
        }

        public void CycleLockMode()
        {
            VRCPlayerApi local = Networking.LocalPlayer;
            if (local != null && !local.isMaster && !local.isInstanceOwner) return;

            TakeOwnership();
            _syncedLockMode = (_syncedLockMode + 1) % 3;
            RequestSerialization();
            NotifyUiStateChanged();
        }

        public void SetBackendOverride(int backendMode)
        {
            if (!CanLocalPlayerControl()) return;
            TakeOwnership();
            _syncedBackendOverride = backendMode;
            _syncedPlaybackNonce++;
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
            TakeOwnership();
            _syncedSlotIndex = -1;
            _syncedServerListSlot = -1;
            _syncedUrl = VRCUrl.Empty;
            _syncedTitle = "";
            _syncedPaused = true;
            _syncedPauseTime = 0f;
            _syncedPlaybackNonce++;
            CommitAndApply();
        }

        // ---- State Accessors for UI ----

        public string GetCurrentTitle() { return _syncedTitle; }
        public string GetStatusMessage() { return _statusMessage; }
        public string GetErrorMessage() { return _errorMessage; }
        public bool IsPaused() { return _syncedPaused; }
        public bool IsLooping() { return _syncedLoop; }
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
                EnforceTimeSync(forceSeek);
            }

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

        public void HandleRemoteConfigUpdated()
        {
            if (screenManager != null && remoteClient != null)
            {
                screenManager.SetAudioVisualizerEnabled(remoteClient.remoteAudioVisualizerEnabled);
            }
            NotifyUiStateChanged();
        }

        public void HandleRemoteCatalogUpdated()
        {
            if (uiListeners == null) return;
            for (int i = 0; i < uiListeners.Length; i++)
            {
                if (uiListeners[i] != null)
                {
                    uiListeners[i].SendCustomEvent("OnVRVideoCatalogUpdated");
                }
            }
        }

        public void HandleRemoteServerListsUpdated()
        {
            if (uiListeners == null) return;
            for (int i = 0; i < uiListeners.Length; i++)
            {
                if (uiListeners[i] != null)
                {
                    uiListeners[i].SendCustomEvent("OnVRVideoServerListsUpdated");
                }
            }
        }

        // ---- Video Backend Callbacks (Routed via VRVideoBackendBridge) ----

        public void HandleBackendReady(int backendId)
        {
            if (backendId != _activeBackend || _activePlayer == null) return;
            _isLoading = false;
            _isReady = true;
            _errorMessage = "";
            if (_syncedMediaType == VRVideoRules.MEDIA_AUDIO)
            {
                _statusMessage = _activeFallbackSlot >= 0
                    ? "Playing Audio (NS8 Fallback)"
                    : "Playing Audio (Visualizer)";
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
                _activePlayer.Play();
                EnforceTimeSync(true);
            }

            if (audioLinkBridge != null)
            {
                audioLinkBridge.SetActiveBackend(_activeBackend);
            }

            NotifyUiStateChanged();
        }

        public void HandleBackendStart(int backendId)
        {
            if (backendId != _activeBackend) return;
            _isReady = true;
            EnforceTimeSync(false);
            NotifyUiStateChanged();
        }

        public void HandleBackendEnd(int backendId)
        {
            if (backendId != _activeBackend) return;
            if (_syncedLoop) return;

            _isReady = false;
            _isLoading = false;

            if (Networking.IsOwner(gameObject) && _queueCount > 0)
            {
                // Auto-advance queue regardless of lock mode so playback never stalls on ownership transfer
                PlayNextInQueueInternal();
            }
            else
            {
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
                NotifyUiStateChanged();
            }
        }

        public void HandleBackendLoop(int backendId)
        {
            if (backendId != _activeBackend) return;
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
                    _errorMessage = "VRChat 5s rate limit — retrying...";
                    LoadOrDeferBackend(ResolveEffectiveUrl(), _activeBackend, "Waiting for cooldown...");
                }
                else
                {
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

            if (_syncedSlotIndex < 0 && _syncedServerListSlot < 0 && !_triedNs8Fallback)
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
                _statusMessage = "Playback failed";
                string helperHost = remoteClient != null ? remoteClient.GetFallbackHostDisplay() : "";
                if (_syncedSlotIndex < 0 && _activeFallbackSlot < 0 && !string.IsNullOrEmpty(helperHost))
                {
                    _errorMessage = "Direct failed (" + error.ToString() + "). Fallback: https://" + helperHost;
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

        private bool IsIdleForAutoStart()
        {
            if (_isReady || _isLoading) return false;
            if (_syncedSlotIndex >= 0 || _syncedServerListSlot >= 0) return false;
            return _syncedUrl == null || string.IsNullOrEmpty(_syncedUrl.Get());
        }

        private void EnsureQueueArrays()
        {
            if (_queueInitialized) return;
            _queueInitialized = true;
            for (int i = 0; i < VRVideoRules.MAX_QUEUE_SIZE; i++)
            {
                if (_queueUrls[i] == null) _queueUrls[i] = VRCUrl.Empty;
                if (_queueTitles[i] == null) _queueTitles[i] = "";
                if (i >= _queueCount)
                {
                    _queueSlots[i] = -1;
                    _queueServerListSlots[i] = -1;
                }
            }
        }

        private void PlayRemoteSlotInternal(int slotIndex)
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
            _syncedUrl = VRCUrl.Empty;
            _syncedMediaType = mType;
            _syncedBackendOverride = prefBackend;
            _syncedTitle = title;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _syncedPlaybackNonce++;
            CommitAndApply();
        }

        private void PlayServerListSlotInternal(int slotIndex, string title, int mediaType, int preferredBackend)
        {
            if (remoteClient == null || slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS) return;
            EnsureQueueArrays();

            TakeOwnership();
            _syncedSlotIndex = -1;
            _syncedServerListSlot = slotIndex;
            _syncedUrl = VRCUrl.Empty;
            _syncedMediaType = mediaType;
            _syncedBackendOverride = preferredBackend;
            _syncedTitle = string.IsNullOrEmpty(title) ? ("Server #" + slotIndex.ToString()) : title;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _syncedPlaybackNonce++;
            CommitAndApply();
        }

        private void PlayNextInQueueInternal()
        {
            if (_queueCount <= 0) return;
            EnsureQueueArrays();

            VRCUrl nextUrl = _queueUrls[0];
            int nextSlot = _queueSlots[0];
            int nextServerListSlot = _queueServerListSlots[0];
            int nextMediaType = _queueMediaTypes[0];
            string nextTitle = _queueTitles[0];

            TakeOwnership();
            for (int i = 1; i < _queueCount; i++)
            {
                _queueUrls[i - 1] = _queueUrls[i];
                _queueSlots[i - 1] = _queueSlots[i];
                _queueServerListSlots[i - 1] = _queueServerListSlots[i];
                _queueMediaTypes[i - 1] = _queueMediaTypes[i];
                _queueTitles[i - 1] = _queueTitles[i];
            }
            _queueCount = VRVideoRules.ShiftQueueOnPop(_queueCount);
            _queueUrls[_queueCount] = VRCUrl.Empty;
            _queueSlots[_queueCount] = -1;
            _queueServerListSlots[_queueCount] = -1;
            _queueMediaTypes[_queueCount] = VRVideoRules.MEDIA_VIDEO;
            _queueTitles[_queueCount] = "";

            if (nextServerListSlot >= 0)
            {
                PlayServerListSlotInternal(nextServerListSlot, nextTitle, nextMediaType, VRVideoRules.BACKEND_AUTO);
            }
            else if (nextSlot >= 0)
            {
                PlayRemoteSlotInternal(nextSlot);
            }
            else if (nextUrl != null && !string.IsNullOrEmpty(nextUrl.Get()))
            {
                PlayDirectUrlInternal(nextUrl, nextTitle, nextMediaType, VRVideoRules.BACKEND_AUTO);
            }
            else
            {
                RequestSerialization();
                NotifyUiStateChanged();
            }
        }

        private void PlayDirectUrlInternal(VRCUrl url, string title, int mediaType, int backendOverride)
        {
            PlayDirectUrlInternal(url, title, mediaType, backendOverride, -1);
        }

        private void PlayDirectUrlInternal(VRCUrl url, string title, int mediaType, int backendOverride, int localPlaylistIndex)
        {
            EnsureQueueArrays();
            TakeOwnership();
            _activeLocalPlaylistIndex = localPlaylistIndex;
            _syncedSlotIndex = -1;
            _syncedServerListSlot = -1;
            _syncedUrl = url;
            _syncedTitle = string.IsNullOrEmpty(title) ? url.Get() : title;
            _syncedMediaType = mediaType;
            _syncedBackendOverride = backendOverride;
            _syncedPaused = false;
            _localPaused = false;
            _syncedPauseTime = 0f;
            _syncedStartServerTime = Networking.GetServerTimeInSeconds();
            _syncedPlaybackNonce++;
            CommitAndApply();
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
            StopAllBackends();

            VRCUrl targetUrl = ResolveEffectiveUrl();
            if (targetUrl == null || string.IsNullOrEmpty(targetUrl.Get()))
            {
                _statusMessage = "Idle";
                _errorMessage = "";
                if (screenManager != null)
                {
                    screenManager.SetPlaybackVisualState(_activeBackend, false, false, 0f);
                }
                return;
            }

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
                _activePlayer.Pause();
                _activePlayer.SetTime(_syncedPauseTime);
            }
            else
            {
                _activePlayer.Play();
                EnforceTimeSync(true);
            }
        }

        private void ApplyLoopLocally()
        {
            if (_activePlayer != null)
            {
                _activePlayer.Loop = _syncedLoop;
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
            if (uiListeners == null) return;
            for (int i = 0; i < uiListeners.Length; i++)
            {
                if (uiListeners[i] != null)
                {
                    uiListeners[i].SendCustomEvent("OnVRVideoStateChanged");
                }
            }
        }
    }
}
