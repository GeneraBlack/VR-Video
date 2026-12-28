using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest/iOS-friendly 4-Tab In-World UI controller for VRVideoPlayerCore:
    /// - Tab 0 (Control): Playback controls, direct URL bar, Fair Queue, Vote-to-Skip, Chapters, SponsorBlock, Approval bar
    /// - Tab 1 (Playlists): Local baked playlists & managed NS8 playlists
    /// - Tab 2 (Server Lists): Paginated NS8 media server lists (Jellyfin / JSON catalogs, up to 2,048 slots)
    /// - Tab 3 (Display & Remote): 5 Visualizer modes, 3D Stereo, Aspect, Brightness/Gamma, Ambilight, Spatial Audio, CC Subtitles & QR Web Remote
    /// All new Inspector references are optional and null-safe so existing 3-tab scenes keep working cleanly.
    /// Uses fixed pooled rows (zero runtime Instantiate) for optimal mobile/VR frame times.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoUIController : UdonSharpBehaviour
    {
        [Header("Core References")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;
        public VRVideoAudioLinkBridge audioLinkBridge;
        public VRVideoScreenManager screenManager;
        public VRVideoAmbilightDriver ambilightDriver;
        public VRVideoSubtitleController subtitleController;
        public Renderer[] visualizerTargetRenderers;

        [Header("Tabs (0 = Control, 1 = Playlists, 2 = Server Lists, 3 = Display & Remote)")]
        public GameObject tabControlPanel;
        public GameObject tabPlaylistsPanel;
        public GameObject tabServerListsPanel;
        public GameObject tabDisplayRemotePanel;
        public Image tabControlBg;
        public Image tabPlaylistsBg;
        public Image tabServerListsBg;
        public Image tabDisplayRemoteBg;
        public TextMeshProUGUI tabServerListsLabel;

        [Header("URL Input")]
        public VRCUrlInputField urlInputField;
        public bool queueInputMode = false;
        public TextMeshProUGUI inputModeLabel;

        [Header("Status & Now Playing Labels")]
        public TextMeshProUGUI titleText;
        public TextMeshProUGUI statusText;
        public TextMeshProUGUI errorText;
        public TextMeshProUGUI noticeText;
        public TextMeshProUGUI timeText;
        public TextMeshProUGUI lockLabel;
        public TextMeshProUGUI backendLabel;
        public TextMeshProUGUI visualizerModeLabel;
        public TextMeshProUGUI queueSummaryText;
        public TextMeshProUGUI pageLabel;

        [Header("Tab 0: Loop Mode & A-B Repeat (v2.0.0)")]
        public TextMeshProUGUI loopModeLabel;
        public TextMeshProUGUI abLoopLabel;

        [Header("Tab 0: Fair-Play, Chapters & Approval Queue")]
        public TextMeshProUGUI fairQueueLabel;
        public TextMeshProUGUI voteSkipLabel;
        public TextMeshProUGUI sponsorSkipLabel;
        public TextMeshProUGUI chapterLabel;
        public GameObject pendingApprovalBar;
        public TextMeshProUGUI pendingApprovalLabel;

        [Header("Sliders")]
        public Slider seekSlider;
        public Slider volumeSlider;

        [Header("Tab 1: Paginated Playlist Track Browser")]
        public TMP_InputField playlistFilterInput;
        public TextMeshProUGUI playlistTypeFilterLabel;
        public Button[] trackRowButtons;
        public TextMeshProUGUI[] trackRowLabels;

        [Header("Tab 2: Paginated NS8 Server Lists Browser")]
        public TMP_InputField serverListFilterInput;
        public TextMeshProUGUI serverListHeaderLabel;
        public TextMeshProUGUI serverListPageLabel;
        public GameObject serverBackToSeriesButton;
        public TextMeshProUGUI serverBackToSeriesLabel;
        public Button[] serverRowButtons;
        public TextMeshProUGUI[] serverRowLabels;

        [Header("Tab 3: Display, Comfort & Web-Remote")]
        public TextMeshProUGUI stereoModeLabel;
        public TextMeshProUGUI aspectModeLabel;
        public TextMeshProUGUI ambilightLabel;
        public TextMeshProUGUI spatialAudioLabel;
        public TextMeshProUGUI ccLabel;
        public TextMeshProUGUI ccFontSizeLabel;
        public TextMeshProUGUI karaokeModeLabel;
        public TextMeshProUGUI lyricsOffsetLabel;
        public TextMeshProUGUI qualityModeButtonLabel;
        public Slider brightnessSlider;
        public Slider gammaSlider;
        public TextMeshProUGUI remoteRoomLabel;
        public TextMeshProUGUI remoteUrlLabel;
        public TMP_InputField remoteUrlInputField;
        public RawImage remoteQrImage;
        public TextMeshProUGUI worldPinToggleLabel;
        public TextMeshProUGUI worldPinValueLabel;

        [Header("Always-Visible Side QR Remote Panel (Optional)")]
        public GameObject sideQrPanel;
        public RawImage sideQrImage;
        public TextMeshProUGUI sideQrRoomLabel;
        public TextMeshProUGUI sideQrUrlLabel;
        public TMP_InputField sideQrUrlInputField;
        public TextMeshProUGUI sideQrWorldPinLabel;

        private int _activeTab = 0;
        private int _currentPage = 0;
        private int _selectedPlaylistIndex = -1; // -1 = Local Playlist, 0..N-1 = NS8 Remote Playlists
        private int _selectedServerListIndex = 0;
        private int _serverListUiPage = 0;
        private string _playlistFilterQuery = "";
        private int _playlistTypeFilter = -1; // -1 = All, MEDIA_LIVE, MEDIA_AUDIO, MEDIA_VIDEO
        private string _serverListFilterQuery = "";
        private int[] _displayedServerSlots = new int[8];
        private int _selectedServerGroupIndex = -1;
        private int[] _displayedServerGroupIndices = new int[8];
        private bool _showingSeriesOverview = false;
        private int _lastServerListsRevision = -1;
        private bool _updatingFilterInputs = false;
        private int _visualizerMode = 0;
        private bool _updatingSliders = false;
        private float _nextTimeRefresh = 0f;
        private float _nextSeekAllowedTime = 0f;
        private Color _defaultNoticeColor = Color.white;
        private bool _noticeColorCaptured = false;
        private bool _pushNoticeRefreshScheduled = false;
        private MaterialPropertyBlock _visMpb;
        private int _propVisualizerMode;

        private void Start()
        {
            _visMpb = new MaterialPropertyBlock();
            _propVisualizerMode = VRCShader.PropertyToID("_VisualizerMode");
            if (noticeText != null)
            {
                _defaultNoticeColor = noticeText.color;
                _noticeColorCaptured = true;
            }
            ResetDisplayedServerSlots(serverRowButtons != null && serverRowButtons.Length > 0 ? serverRowButtons.Length : 8);

            SyncDisplayModesFromSource();

            _updatingSliders = true;
            if (volumeSlider != null && audioLinkBridge != null)
            {
                volumeSlider.value = audioLinkBridge.volume;
            }
            if (brightnessSlider != null && screenManager != null)
            {
                brightnessSlider.value = screenManager.GetBrightness();
            }
            if (gammaSlider != null && screenManager != null)
            {
                gammaSlider.value = screenManager.GetGamma();
            }
            _updatingSliders = false;

            ApplyActiveTab();
            RefreshAllUI();
        }

        private void Update()
        {
            if (core == null || Time.time < _nextTimeRefresh) return;
            _nextTimeRefresh = Time.time + 0.5f;
            RefreshTimeAndSeek();
            RefreshChapterLabel();
        }

        // ---- Events Invoked by VRVideoPlayerCore ----

        public void OnVRVideoStateChanged()
        {
            RefreshAllUI();
        }

        public void OnVRVideoCatalogUpdated()
        {
            _currentPage = 0;
            ClampSelectedPlaylist();
            RefreshTrackBrowser();
            RefreshNotice();
            RefreshChapterLabel();
        }

        public void OnVRVideoServerListsUpdated()
        {
            ClampSelectedServerList();
            if (_activeTab == 2 &&
                remoteClient != null &&
                remoteClient.enableRemoteService &&
                remoteClient.serverListIndexLoaded &&
                remoteClient.serverListCount > 0 &&
                !remoteClient.serverSearchIndexLoaded)
            {
                remoteClient.FetchServerListSearchIndexInteractive();
            }
            RefreshServerListBrowser();
            RefreshTabBadge();
        }

        public void OnVRVideoCoverUpdated()
        {
            RefreshDisplayAndRemoteUI();
        }

        public void OnVRVideoSubtitlesUpdated()
        {
            RefreshDisplayAndRemoteUI();
        }

        public void OnVRVideoRoomQrUpdated()
        {
            RefreshRemoteRoomUI();
        }

        // ---- Tab Switching ----

        public void OnTabControlPressed()
        {
            _activeTab = 0;
            ApplyActiveTab();
        }

        public void OnTabPlaylistsPressed()
        {
            _activeTab = 1;
            ApplyActiveTab();
            RefreshTrackBrowser();
        }

        public void OnTabServerListsPressed()
        {
            _activeTab = 2;
            ApplyActiveTab();
            if (remoteClient != null && remoteClient.enableRemoteService && !remoteClient.serverListIndexLoaded)
            {
                remoteClient.FetchServerListIndex();
            }
            else if (remoteClient != null && remoteClient.enableRemoteService &&
                     remoteClient.serverListIndexLoaded && remoteClient.serverListCount > 0 &&
                     !remoteClient.serverSearchIndexLoaded)
            {
                remoteClient.FetchServerListSearchIndexInteractive();
            }
            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnTabDisplayRemotePressed()
        {
            _activeTab = 3;
            ApplyActiveTab();
            RefreshDisplayAndRemoteUI();
        }

        private void ApplyActiveTab()
        {
            if (tabControlPanel != null) tabControlPanel.SetActive(_activeTab == 0);
            if (tabPlaylistsPanel != null) tabPlaylistsPanel.SetActive(_activeTab == 1);
            if (tabServerListsPanel != null) tabServerListsPanel.SetActive(_activeTab == 2);
            if (tabDisplayRemotePanel != null) tabDisplayRemotePanel.SetActive(_activeTab == 3);

            Color activeColor = new Color(0.11f, 0.45f, 0.88f, 1f);
            Color inactiveColor = new Color(0.13f, 0.17f, 0.24f, 1f);
            if (tabControlBg != null) tabControlBg.color = _activeTab == 0 ? activeColor : inactiveColor;
            if (tabPlaylistsBg != null) tabPlaylistsBg.color = _activeTab == 1 ? activeColor : inactiveColor;
            if (tabServerListsBg != null) tabServerListsBg.color = _activeTab == 2 ? activeColor : inactiveColor;
            if (tabDisplayRemoteBg != null) tabDisplayRemoteBg.color = _activeTab == 3 ? activeColor : inactiveColor;
        }

        // ---- User Input Callbacks (Tab 0: Control, Fair-Play, Chapters & Approval) ----

        public void OnUrlSubmitted()
        {
            if (core == null || urlInputField == null) return;
            VRCUrl url = urlInputField.GetUrl();
            if (url == null || string.IsNullOrEmpty(url.Get())) return;

            if (queueInputMode)
            {
                core.EnqueueDirectUrl(url);
            }
            else
            {
                core.PlayDirectUrl(url);
            }

            urlInputField.SetUrl(VRCUrl.Empty);
        }

        public void OnToggleInputMode()
        {
            queueInputMode = !queueInputMode;
            if (inputModeLabel != null)
            {
                inputModeLabel.text = queueInputMode ? "Mode: Queue" : "Mode: Play Now";
            }
        }

        public void OnPlayPausePressed()
        {
            if (core != null) core.TogglePause();
        }

        public void OnStopPressed()
        {
            if (core != null) core.StopPlayback();
        }

        public void OnNextPressed()
        {
            if (core != null) core.PlayNextInQueue();
        }

        public void OnReloadPressed()
        {
            if (core != null) core.ReloadLocal();
        }

        public void OnLoopPressed()
        {
            if (core != null) core.CycleLoopMode();
        }

        public void OnCycleLoopModeClicked()
        {
            if (core != null) core.CycleLoopMode();
        }

        public void OnMarkAbLoopClicked()
        {
            if (core != null) core.MarkAbLoopPoint();
        }

        public void OnLockPressed()
        {
            if (core != null) core.CycleLockMode();
        }

        public void OnClearQueuePressed()
        {
            if (core != null) core.ClearQueue();
        }

        public void OnCycleBackendPressed()
        {
            if (core == null) return;
            int next = (core.GetActiveBackend() == VRVideoRules.BACKEND_AVPRO)
                ? VRVideoRules.BACKEND_UNITY
                : VRVideoRules.BACKEND_AVPRO;
            core.SetBackendOverride(next);
        }

        public void OnCycleVisualizerModePressed()
        {
            if (core != null)
            {
                core.CycleVisualizerMode();
                _visualizerMode = core.GetVisualizerMode();
            }
            else if (screenManager != null)
            {
                screenManager.CycleVisualizerMode();
                _visualizerMode = screenManager.GetVisualizerMode();
            }
            else
            {
                _visualizerMode = VRVideoRules.CycleVisualizerMode(_visualizerMode);
            }

            ApplyVisualizerModeToScreens();
            RefreshVisualizerLabel();
        }

        public void OnMutePressed()
        {
            if (audioLinkBridge != null) audioLinkBridge.ToggleMute();
        }

        public void OnVolumeSliderChanged()
        {
            if (_updatingSliders || audioLinkBridge == null || volumeSlider == null) return;
            audioLinkBridge.SetVolume(volumeSlider.value);
        }

        public void OnSeekSliderChanged()
        {
            if (_updatingSliders || core == null || seekSlider == null) return;
            if (Time.time < _nextSeekAllowedTime) return;
            _nextSeekAllowedTime = Time.time + 0.3f;
            core.SeekNormalized(seekSlider.value);
        }

        public void OnRefreshCatalogPressed()
        {
            if (remoteClient != null)
            {
                remoteClient.FetchConfig();
                remoteClient.FetchCatalog();
                remoteClient.FetchServerListIndex();
            }
        }

        public void OnToggleFairQueuePressed()
        {
            if (core != null) core.ToggleFairQueue();
        }

        public void OnVoteSkipPressed()
        {
            if (core != null) core.VoteSkip();
        }

        public void OnToggleSponsorSkipPressed()
        {
            if (core != null) core.ToggleAutoSkipSponsors();
        }

        public void OnPrevChapterPressed()
        {
            if (core == null) return;
            core.PrevChapter();
            RefreshChapterLabel();
        }

        public void OnNextChapterPressed()
        {
            if (core == null) return;
            core.NextChapter();
            RefreshChapterLabel();
        }

        public void OnApprovePendingPressed()
        {
            if (core != null) core.ApprovePending(0);
        }

        public void OnRejectPendingPressed()
        {
            if (core != null) core.RejectPending(0);
        }

        // ---- User Input Callbacks (Tab 3: Display, Comfort, Subtitles & Web-Remote) ----

        public void OnCycleStereoModePressed()
        {
            if (core != null)
            {
                core.CycleStereoMode();
            }
            else if (screenManager != null)
            {
                screenManager.CycleStereoMode();
            }
            RefreshDisplayAndRemoteUI();
        }

        public void OnCycleAspectModePressed()
        {
            if (core != null)
            {
                core.CycleAspectMode();
            }
            else if (screenManager != null)
            {
                screenManager.CycleAspectMode();
            }
            RefreshDisplayAndRemoteUI();
        }

        public void OnCycleAmbilightPressed()
        {
            if (core != null)
            {
                core.CycleAmbilightPreset();
            }
            else
            {
                VRVideoAmbilightDriver drv = ResolveAmbilightDriver();
                if (drv == null) return;
                drv.CycleAmbilightPreset();
            }
            RefreshDisplayAndRemoteUI();
        }

        public void OnToggleSpatialAudioPressed()
        {
            if (audioLinkBridge == null) return;
            audioLinkBridge.ToggleSpatialAudio();
            RefreshDisplayAndRemoteUI();
        }

        public void OnQualityModeClicked()
        {
            if (core != null)
            {
                core.CycleLocalQualityMode();
            }
            RefreshQualityModeLabel();
        }

        public void OnToggleSubtitlesPressed()
        {
            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (sub == null) return;
            sub.ToggleSubtitles();
            RefreshDisplayAndRemoteUI();
        }

        public void OnCycleCcFontSizePressed()
        {
            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (sub == null) return;
            sub.CycleFontSize();
            RefreshDisplayAndRemoteUI();
        }

        public void OnToggleKaraokeModePressed()
        {
            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (sub == null) return;
            sub.ToggleKaraokeMode();
            RefreshDisplayAndRemoteUI();
        }

        public void OnLyricsOffsetMinusPressed()
        {
            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (sub == null) return;
            sub.NudgeSyncOffset(-0.25f);
            RefreshDisplayAndRemoteUI();
        }

        public void OnLyricsOffsetPlusPressed()
        {
            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (sub == null) return;
            sub.NudgeSyncOffset(0.25f);
            RefreshDisplayAndRemoteUI();
        }

        public void OnResetLyricsOffsetPressed()
        {
            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (sub == null) return;
            sub.ResetSyncOffset();
            RefreshDisplayAndRemoteUI();
        }

        public void OnToggleWorldPinPressed()
        {
            if (core == null) return;
            core.ToggleWorldPinLock();
            RefreshRemoteRoomUI();
        }

        public void OnRegenerateWorldPinPressed()
        {
            if (core == null) return;
            core.RegenerateWorldPin();
            RefreshRemoteRoomUI();
        }

        public void OnBrightnessSliderChanged()
        {
            if (_updatingSliders || screenManager == null || brightnessSlider == null) return;
            screenManager.SetBrightness(brightnessSlider.value);
        }

        public void OnGammaSliderChanged()
        {
            if (_updatingSliders || screenManager == null || gammaSlider == null) return;
            screenManager.SetGamma(gammaSlider.value);
        }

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

        public void OnPrevRemoteRoomPressed()
        {
            if (core == null) return;
            int maxRooms = GetAvailableRemoteRoomCount();
            if (maxRooms <= 0)
            {
                core.SetRemoteRoom(-1);
                return;
            }

            int current = core.GetRemoteRoom();
            if (current < 0)
            {
                core.SetRemoteRoom(maxRooms - 1);
            }
            else if (current == 0)
            {
                core.SetRemoteRoom(-1);
            }
            else
            {
                core.SetRemoteRoom(current - 1);
            }
        }

        public void OnNextRemoteRoomPressed()
        {
            if (core == null) return;
            int maxRooms = GetAvailableRemoteRoomCount();
            if (maxRooms <= 0)
            {
                core.SetRemoteRoom(-1);
                return;
            }

            int current = core.GetRemoteRoom();
            int next = current + 1;
            if (next >= maxRooms) next = -1;
            core.SetRemoteRoom(next);
        }

        public void OnDisableRemoteRoomPressed()
        {
            if (core == null) return;
            core.SetRemoteRoom(-1);
        }

        public void OnNewFreeRemoteRoomPressed()
        {
            if (core == null) return;
            core.AssignNewFreeRemoteRoom();
        }

        // ---- Playlist Tab Navigation & In-World VR Search/Filter ----

        public void OnPlaylistFilterChanged()
        {
            if (_updatingFilterInputs) return;
            string nextQuery = (playlistFilterInput != null && playlistFilterInput.text != null)
                ? playlistFilterInput.text
                : "";
            if (nextQuery == _playlistFilterQuery) return;
            _playlistFilterQuery = nextQuery;
            _currentPage = 0;
            RefreshTrackBrowser();
        }

        public void OnClearPlaylistFilterPressed()
        {
            _playlistFilterQuery = "";
            _playlistTypeFilter = -1;
            if (playlistFilterInput != null)
            {
                _updatingFilterInputs = true;
                playlistFilterInput.text = "";
                _updatingFilterInputs = false;
            }
            _currentPage = 0;
            RefreshPlaylistTypeFilterLabel();
            RefreshTrackBrowser();
        }

        public void OnCyclePlaylistTypeFilterPressed()
        {
            if (_playlistTypeFilter < 0)
            {
                _playlistTypeFilter = VRVideoRules.MEDIA_LIVE;
            }
            else if (_playlistTypeFilter == VRVideoRules.MEDIA_LIVE)
            {
                _playlistTypeFilter = VRVideoRules.MEDIA_AUDIO;
            }
            else if (_playlistTypeFilter == VRVideoRules.MEDIA_AUDIO)
            {
                _playlistTypeFilter = VRVideoRules.MEDIA_VIDEO;
            }
            else
            {
                _playlistTypeFilter = -1;
            }
            _currentPage = 0;
            RefreshPlaylistTypeFilterLabel();
            RefreshTrackBrowser();
        }

        public void OnNextPlaylistPressed()
        {
            bool hasLocal = HasLocalPlaylist();
            bool hasRemote = HasRemoteCatalog();
            if (!hasLocal && !hasRemote) return;

            if (hasRemote)
            {
                if (_selectedPlaylistIndex < 0)
                {
                    _selectedPlaylistIndex = 0;
                }
                else
                {
                    _selectedPlaylistIndex++;
                    if (_selectedPlaylistIndex >= remoteClient.playlistCount)
                    {
                        _selectedPlaylistIndex = hasLocal ? -1 : 0;
                    }
                }
            }
            else
            {
                _selectedPlaylistIndex = -1;
            }

            _currentPage = 0;
            RefreshTrackBrowser();
        }

        public void OnPrevPagePressed()
        {
            if (_currentPage > 0)
            {
                _currentPage--;
                RefreshTrackBrowser();
            }
        }

        public void OnNextPagePressed()
        {
            int pageSize = trackRowButtons != null ? trackRowButtons.Length : 0;
            if (pageSize <= 0) return;
            int total = CountVisibleSourceTracks();
            if ((_currentPage + 1) * pageSize < total)
            {
                _currentPage++;
                RefreshTrackBrowser();
            }
        }

        public void OnTrackRow0() { TriggerTrackRow(0); }
        public void OnTrackRow1() { TriggerTrackRow(1); }
        public void OnTrackRow2() { TriggerTrackRow(2); }
        public void OnTrackRow3() { TriggerTrackRow(3); }
        public void OnTrackRow4() { TriggerTrackRow(4); }
        public void OnTrackRow5() { TriggerTrackRow(5); }
        public void OnTrackRow6() { TriggerTrackRow(6); }
        public void OnTrackRow7() { TriggerTrackRow(7); }

        private void TriggerTrackRow(int rowOffset)
        {
            if (core == null || trackRowButtons == null) return;
            int pageSize = trackRowButtons.Length;
            int targetOrdinal = _currentPage * pageSize + rowOffset;

            if (_selectedPlaylistIndex >= 0 && HasRemoteCatalog())
            {
                int trackIndex = FindNthTrackInSelectedPlaylist(targetOrdinal);
                if (trackIndex < 0) return;
                int slot = remoteClient.trackSlots[trackIndex];
                if (queueInputMode) core.EnqueueRemoteSlot(slot);
                else core.PlayRemoteSlot(slot);
                return;
            }

            int localIdx = FindNthLocalTrack(targetOrdinal);
            if (localIdx >= 0 && core.localPlaylistUrls != null && localIdx < core.localPlaylistUrls.Length)
            {
                if (queueInputMode) core.EnqueueDirectUrl(core.localPlaylistUrls[localIdx]);
                else core.PlayLocalPlaylistIndex(localIdx);
            }
        }

        // ---- Server Lists Tab Navigation & In-World VR Search / A-Z Jump / Series Folders ----

        public void OnServerListFilterChanged()
        {
            if (_updatingFilterInputs) return;
            string nextQuery = (serverListFilterInput != null && serverListFilterInput.text != null)
                ? serverListFilterInput.text
                : "";
            if (nextQuery == _serverListFilterQuery) return;
            _serverListFilterQuery = nextQuery;
            _serverListUiPage = 0;
            RefreshServerListBrowser();
        }

        public void OnClearServerListFilterPressed()
        {
            ClearServerListFilterSilent();
            _serverListUiPage = 0;
            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnServerBackToSeriesPressed()
        {
            _selectedServerGroupIndex = -1;
            _serverListUiPage = 0;
            ClearServerListFilterSilent();
            RefreshServerListBrowser();
        }

        public void OnServerJumpBucket0() { JumpServerToBucket(0); }
        public void OnServerJumpBucket1() { JumpServerToBucket(1); }
        public void OnServerJumpBucket2() { JumpServerToBucket(2); }
        public void OnServerJumpBucket3() { JumpServerToBucket(3); }
        public void OnServerJumpBucket4() { JumpServerToBucket(4); }

        private void JumpServerToBucket(int bucketIndex)
        {
            if (!HasServerLists()) return;
            ClampSelectedServerList();
            int rowCount = serverRowButtons != null ? serverRowButtons.Length : 8;
            if (rowCount <= 0) rowCount = 8;
            int totalEntries = GetActiveServerTotalEntries();
            _serverListUiPage = VRVideoRules.ComputeServerListBucketPage(totalEntries, rowCount, bucketIndex, 5);
            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnPrevServerListPressed()
        {
            if (!HasServerLists()) return;
            _selectedServerListIndex--;
            if (_selectedServerListIndex < 0) _selectedServerListIndex = remoteClient.serverListCount - 1;
            _selectedServerGroupIndex = -1;
            _serverListUiPage = 0;
            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnNextServerListPressed()
        {
            if (!HasServerLists()) return;
            _selectedServerListIndex = (_selectedServerListIndex + 1) % remoteClient.serverListCount;
            _selectedServerGroupIndex = -1;
            _serverListUiPage = 0;
            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnServerPagePrev5Pressed() { JumpServerUiPage(-5); }
        public void OnServerPagePrevPressed() { JumpServerUiPage(-1); }
        public void OnServerPageNextPressed() { JumpServerUiPage(1); }
        public void OnServerPageNext5Pressed() { JumpServerUiPage(5); }

        private void JumpServerUiPage(int delta)
        {
            if (!HasServerLists()) return;
            ClampSelectedServerList();
            int rowCount = serverRowButtons != null ? serverRowButtons.Length : 8;
            if (rowCount <= 0) rowCount = 8;
            int totalEntries = GetActiveServerTotalEntries();
            int totalUiPages = totalEntries > 0 ? ((totalEntries - 1) / rowCount + 1) : 1;

            _serverListUiPage += delta;
            if (_serverListUiPage < 0) _serverListUiPage = 0;
            if (_serverListUiPage >= totalUiPages) _serverListUiPage = totalUiPages - 1;

            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnServerRow0() { ActivateServerRow(0); }
        public void OnServerRow1() { ActivateServerRow(1); }
        public void OnServerRow2() { ActivateServerRow(2); }
        public void OnServerRow3() { ActivateServerRow(3); }
        public void OnServerRow4() { ActivateServerRow(4); }
        public void OnServerRow5() { ActivateServerRow(5); }
        public void OnServerRow6() { ActivateServerRow(6); }
        public void OnServerRow7() { ActivateServerRow(7); }

        private void ActivateServerRow(int row)
        {
            if (core == null || !HasServerLists() || serverRowButtons == null) return;
            int rowCount = serverRowButtons.Length;
            if (row < 0 || row >= rowCount) return;

            EnsureDisplayedServerSlotsCapacity(rowCount);

            if (_showingSeriesOverview)
            {
                int groupIdx = _displayedServerGroupIndices[row];
                int groupCount = GetSelectedServerListGroupCount();
                if (groupIdx < 0 || groupIdx >= groupCount) return;

                _selectedServerGroupIndex = groupIdx;
                _serverListUiPage = 0;
                ClearServerListFilterSilent();
                EnsureActiveServerListPageLoaded();
                RefreshServerListBrowser();
                return;
            }

            int globalSlot = _displayedServerSlots[row];
            if (globalSlot < 0)
            {
                string trimmedFilter = _serverListFilterQuery != null ? _serverListFilterQuery.Trim() : "";
                if (trimmedFilter.Length > 0) return;

                int ordinal = _serverListUiPage * rowCount + row;
                int rangeItems = GetActiveServerRangeItemCount();
                if (ordinal < 0 || ordinal >= rangeItems) return;

                int rangeStart = GetActiveServerRangeStartSlot();
                globalSlot = rangeStart + ordinal;
            }

            int itemIdx = remoteClient.FindPageItemIndexBySlot(globalSlot);

            string title = "Server #" + globalSlot.ToString();
            int mediaType = VRVideoRules.MEDIA_VIDEO;
            int prefBackend = VRVideoRules.BACKEND_AUTO;
            if (itemIdx >= 0)
            {
                title = remoteClient.pageItemTitles[itemIdx];
                mediaType = remoteClient.pageItemMediaTypes[itemIdx];
                prefBackend = remoteClient.pageItemPreferredBackends[itemIdx];
            }
            else if (HasGlobalSearchIndex() &&
                     globalSlot >= 0 &&
                     globalSlot < remoteClient.allServerSlotTitles.Length &&
                     !string.IsNullOrEmpty(remoteClient.allServerSlotTitles[globalSlot]))
            {
                title = remoteClient.allServerSlotTitles[globalSlot];
                mediaType = (remoteClient.allServerSlotMediaTypes != null && globalSlot < remoteClient.allServerSlotMediaTypes.Length)
                    ? remoteClient.allServerSlotMediaTypes[globalSlot]
                    : VRVideoRules.MEDIA_VIDEO;
            }

            if (queueInputMode)
            {
                core.EnqueueServerListSlot(globalSlot, title, mediaType, prefBackend);
            }
            else
            {
                core.PlayServerListSlot(globalSlot, title, mediaType, prefBackend);
            }
        }

        // ---- UI Refresh Helpers ----

        private VRVideoAmbilightDriver ResolveAmbilightDriver()
        {
            if (ambilightDriver != null) return ambilightDriver;
            if (screenManager != null) return screenManager.ambilightDriver;
            return null;
        }

        private VRVideoSubtitleController ResolveSubtitleController()
        {
            if (subtitleController != null) return subtitleController;
            if (core != null) return core.subtitleController;
            return null;
        }

        private void RefreshAllUI()
        {
            if (core == null) return;

            if (titleText != null)
            {
                string t = core.GetCurrentTitle();
                titleText.text = string.IsNullOrEmpty(t) ? "VR-Video Ready" : t;
            }

            if (statusText != null)
            {
                string st = core.GetStatusMessage();
                if (core.IsPaused() && st == "Playing") st = "Paused";
                int lm = core.GetLoopMode();
                if (lm == VRVideoRules.LOOP_SINGLE || core.IsLooping()) st = st + " [Loop: Single]";
                else if (lm == VRVideoRules.LOOP_QUEUE) st = st + " [Loop: Queue]";
                if (core.HasAbLoop()) st = st + " [A-B]";
                statusText.text = st;
            }

            if (loopModeLabel != null)
            {
                loopModeLabel.text = "Loop: " + VRVideoRules.GetLoopModeLabel(core.GetLoopMode());
            }

            if (abLoopLabel != null)
            {
                if (core.HasAbLoop())
                {
                    abLoopLabel.text = "A-B: " + VRVideoRules.FormatTime(core.GetAbLoopStart()) + "-" + VRVideoRules.FormatTime(core.GetAbLoopEnd());
                }
                else if (core.GetAbLoopStart() >= 0f)
                {
                    abLoopLabel.text = "A: " + VRVideoRules.FormatTime(core.GetAbLoopStart()) + " -> B?";
                }
                else
                {
                    abLoopLabel.text = "A-B: Off";
                }
            }

            if (errorText != null)
            {
                errorText.text = core.GetErrorMessage();
            }

            if (lockLabel != null)
            {
                int lm = core.GetLockMode();
                if (lm == VRVideoRules.LOCK_MASTER) lockLabel.text = "Lock: Master";
                else if (lm == VRVideoRules.LOCK_INSTANCE_OWNER) lockLabel.text = "Lock: Owner";
                else if (lm == VRVideoRules.LOCK_APPROVAL) lockLabel.text = "Lock: Approval";
                else lockLabel.text = "Lock: Everyone";
            }

            if (backendLabel != null)
            {
                int b = core.GetActiveBackend();
                if (b == VRVideoRules.BACKEND_UNITY) backendLabel.text = "Backend: Unity";
                else if (b == VRVideoRules.BACKEND_AVPRO) backendLabel.text = "Backend: AVPro";
                else backendLabel.text = "Backend: Auto";
            }

            if (inputModeLabel != null)
            {
                inputModeLabel.text = queueInputMode ? "Mode: Queue" : "Mode: Play Now";
            }

            if (queueSummaryText != null)
            {
                int qCount = core.GetQueueCount();
                if (qCount <= 0)
                {
                    queueSummaryText.text = "Queue: Empty";
                }
                else
                {
                    queueSummaryText.text = "Queue (" + qCount.ToString() + ") Next: " + core.GetQueueTitle(0);
                }
            }

            RefreshFairPlayAndApprovalUI();
            RefreshChapterLabel();
            RefreshNotice();
            RefreshVisualizerLabel();
            RefreshTimeAndSeek();
            SyncVolumeSlider();
            RefreshTabBadge();
            RefreshTrackBrowser();
            RefreshServerListBrowser();
            RefreshDisplayUI();
            RefreshRemoteRoomUI();
        }

        private void SyncVolumeSlider()
        {
            if (volumeSlider == null || audioLinkBridge == null) return;
            float target = audioLinkBridge.volume;
            if (Mathf.Abs(volumeSlider.value - target) <= 0.001f) return;
            _updatingSliders = true;
            volumeSlider.value = target;
            _updatingSliders = false;
        }

        private void RefreshFairPlayAndApprovalUI()
        {
            if (core == null) return;

            if (fairQueueLabel != null)
            {
                fairQueueLabel.text = core.IsFairQueueEnabled() ? "Fair Queue: On" : "Fair Queue: Off";
            }

            if (voteSkipLabel != null)
            {
                int votes = core.GetSkipVoteCount();
                int needed = core.GetSkipVotesNeeded();
                voteSkipLabel.text = core.HasLocalPlayerVotedSkip()
                    ? ("Voted Skip (" + votes.ToString() + "/" + needed.ToString() + ")")
                    : ("Vote Skip (" + votes.ToString() + "/" + needed.ToString() + ")");
            }

            if (sponsorSkipLabel != null)
            {
                sponsorSkipLabel.text = core.IsAutoSkipSponsorsEnabled() ? "Sponsors: Auto-Skip" : "Sponsors: Off";
            }

            int pendingCount = core.GetPendingCount();
            if (pendingApprovalBar != null)
            {
                pendingApprovalBar.SetActive(pendingCount > 0);
            }
            if (pendingApprovalLabel != null)
            {
                if (pendingCount > 0)
                {
                    string title = core.GetPendingTitle(0);
                    string submitter = core.GetPendingSubmitter(0);
                    string line = "Pending (" + pendingCount.ToString() + "): " + title;
                    if (!string.IsNullOrEmpty(submitter))
                    {
                        line = line + " [" + submitter + "]";
                    }
                    pendingApprovalLabel.text = line;
                }
                else
                {
                    pendingApprovalLabel.text = "Pending: None";
                }
            }
        }

        private void RefreshChapterLabel()
        {
            if (chapterLabel == null || core == null) return;
            if (core.GetChapterCount() <= 0)
            {
                chapterLabel.text = "Chapters: None";
                return;
            }
            string ch = core.GetCurrentChapterTitle();
            chapterLabel.text = string.IsNullOrEmpty(ch) ? "Chapter: -" : ("Chapter: " + ch);
        }

        private void RefreshDisplayAndRemoteUI()
        {
            RefreshDisplayUI();
            RefreshRemoteRoomUI();
        }

        private void RefreshDisplayUI()
        {
            SyncDisplayModesFromSource();
            RefreshVisualizerLabel();

            if (stereoModeLabel != null)
            {
                int sm = core != null
                    ? core.GetStereoMode()
                    : (screenManager != null ? screenManager.GetStereoMode() : VRVideoRules.STEREO_2D);
                if (sm == VRVideoRules.STEREO_SBS) stereoModeLabel.text = "3D: SBS";
                else if (sm == VRVideoRules.STEREO_OU) stereoModeLabel.text = "3D: Over-Under";
                else stereoModeLabel.text = "3D: 2D";
            }

            if (aspectModeLabel != null)
            {
                int am = core != null
                    ? core.GetAspectMode()
                    : (screenManager != null ? screenManager.GetAspectMode() : VRVideoRules.ASPECT_AUTO);
                aspectModeLabel.text = "Aspect: " + VRVideoRules.GetAspectModeLabel(am);
            }

            if (ambilightLabel != null)
            {
                if (core != null)
                {
                    ambilightLabel.text = "Ambilight: " + VRVideoRules.GetAmbilightPresetLabel(core.GetAmbilightPreset());
                }
                else
                {
                    VRVideoAmbilightDriver drv = ResolveAmbilightDriver();
                    ambilightLabel.text = drv != null
                        ? ("Ambilight: " + drv.GetAmbilightPresetLabel())
                        : "Ambilight: Off";
                }
            }

            if (spatialAudioLabel != null)
            {
                bool spatial = audioLinkBridge != null && audioLinkBridge.IsSpatialAudio();
                spatialAudioLabel.text = spatial ? "Audio: 3D Spatial" : "Audio: 2D Global";
            }

            VRVideoSubtitleController sub = ResolveSubtitleController();
            if (ccLabel != null)
            {
                if (sub != null && sub.IsSubtitlesEnabled())
                {
                    string lang = sub.GetActiveLanguage();
                    ccLabel.text = !string.IsNullOrEmpty(lang)
                        ? ("CC: On (" + lang.ToUpper() + ")")
                        : "CC: On";
                }
                else
                {
                    ccLabel.text = "CC: Off";
                }
            }

            if (ccFontSizeLabel != null)
            {
                ccFontSizeLabel.text = sub != null
                    ? ("CC Size: " + sub.GetFontSizeLabel())
                    : "CC Size: M";
            }

            if (karaokeModeLabel != null)
            {
                bool karaokeOn = sub != null && sub.IsKaraokeModeEnabled();
                karaokeModeLabel.text = karaokeOn ? "Karaoke: 3-Line" : "Karaoke: Off";
            }

            if (lyricsOffsetLabel != null)
            {
                lyricsOffsetLabel.text = sub != null
                    ? ("Sync: " + sub.GetSyncOffsetLabel())
                    : "Sync: 0.00s";
            }

            RefreshQualityModeLabel();

            if (screenManager != null)
            {
                _updatingSliders = true;
                if (brightnessSlider != null) brightnessSlider.value = screenManager.GetBrightness();
                if (gammaSlider != null) gammaSlider.value = screenManager.GetGamma();
                _updatingSliders = false;
            }
        }

        private void RefreshRemoteRoomUI()
        {
            bool hasRemoteRooms = remoteClient != null && remoteClient.enableRemoteService && remoteClient.HasBakedRoomSlots();
            if (sideQrPanel != null)
            {
                sideQrPanel.SetActive(hasRemoteRooms);
            }

            int room = core != null ? core.GetRemoteRoom() : -1;

            string roomLabelFull;
            string roomLabelCompact;
            if (room < 0)
            {
                roomLabelFull = "Web Remote: Off";
                roomLabelCompact = "Room: Off";
            }
            else
            {
                string numStr = VRVideoRules.FormatRoomNumber(room);
                bool serverPin = remoteClient != null && remoteClient.roomStateId == room && remoteClient.roomStatePinProtected;
                bool worldPin = core != null && core.IsWorldPinEnabled();
                string pinBadge = (serverPin || worldPin) ? " [PIN]" : "";
                string customLabel = (remoteClient != null && remoteClient.roomStateId == room && !string.IsNullOrEmpty(remoteClient.roomStateLabel))
                    ? (" - " + remoteClient.roomStateLabel)
                    : "";
                roomLabelFull = "Room " + numStr + pinBadge + customLabel;
                roomLabelCompact = "Room " + numStr + pinBadge;
            }

            if (remoteRoomLabel != null)
            {
                remoteRoomLabel.text = roomLabelFull;
            }
            if (sideQrRoomLabel != null)
            {
                sideQrRoomLabel.text = roomLabelCompact;
            }

            bool worldPinEnabled = core != null && core.IsWorldPinEnabled();
            string worldPinDisp = core != null ? core.GetWorldPinDisplay() : "OFF";
            if (worldPinToggleLabel != null)
            {
                worldPinToggleLabel.text = worldPinEnabled ? "World PIN: ON" : "World PIN: OFF";
            }
            if (worldPinValueLabel != null)
            {
                worldPinValueLabel.text = worldPinEnabled ? ("WORLD PIN: " + worldPinDisp) : "WORLD PIN: OFF";
            }
            if (sideQrWorldPinLabel != null)
            {
                sideQrWorldPinLabel.text = worldPinEnabled ? ("WORLD PIN: " + worldPinDisp) : "World PIN: OFF (Open)";
            }

            string urlText;
            if (room < 0)
            {
                urlText = hasRemoteRooms
                    ? "Select Room 1-512 to connect phone remote"
                    : "NS8 Web Remote unavailable";
            }
            else
            {
                string urlDisp = remoteClient != null ? remoteClient.GetRoomPortalUrlDisplay(room) : "";
                urlText = !string.IsNullOrEmpty(urlDisp)
                    ? urlDisp
                    : ("Room " + VRVideoRules.FormatRoomNumber(room) + " Active");
            }

            if (remoteUrlLabel != null)
            {
                remoteUrlLabel.text = urlText;
            }
            if (remoteUrlInputField != null && remoteUrlInputField.text != urlText)
            {
                remoteUrlInputField.text = urlText;
            }
            if (sideQrUrlLabel != null)
            {
                sideQrUrlLabel.text = urlText;
            }
            if (sideQrUrlInputField != null && sideQrUrlInputField.text != urlText)
            {
                sideQrUrlInputField.text = urlText;
            }

            Texture2D qrTex = (room >= 0 && remoteClient != null)
                ? remoteClient.GetCurrentRoomQrTexture()
                : null;

            if (remoteQrImage != null)
            {
                remoteQrImage.texture = qrTex;
                remoteQrImage.enabled = (qrTex != null);
            }
            if (sideQrImage != null)
            {
                sideQrImage.texture = qrTex;
                sideQrImage.enabled = (qrTex != null);
            }
        }

        private void RefreshTabBadge()
        {
            if (tabServerListsLabel == null) return;
            if (HasServerLists() && remoteClient.serverListsTotalItems > 0)
            {
                tabServerListsLabel.text = "Server Lists (" + remoteClient.serverListsTotalItems.ToString() + ")";
            }
            else
            {
                tabServerListsLabel.text = "Server Lists";
            }
        }

        public void _RefreshNoticeDelayed()
        {
            _pushNoticeRefreshScheduled = false;
            RefreshNotice();
        }

        private void RefreshNotice()
        {
            if (noticeText == null) return;
            if (!_noticeColorCaptured)
            {
                _defaultNoticeColor = noticeText.color;
                _noticeColorCaptured = true;
            }
            if (core != null && core.IsLobbyShutdownActive())
            {
                string lockReason = core.GetLobbyShutdownReason();
                noticeText.color = new Color(1.00f, 0.36f, 0.36f, 1.0f);
                noticeText.text = string.IsNullOrEmpty(lockReason) ? "[LOCKDOWN] Lobby Locked by Creator" : ("[LOCKDOWN] " + lockReason);
                return;
            }
            if (core != null && core.IsRecentRoomPushActive())
            {
                string pushMsg = core.GetRecentRoomPushText();
                noticeText.color = new Color(0.22f, 0.85f, 1.00f, 1.0f);
                noticeText.text = "[PUSH] " + pushMsg;
                if (!_pushNoticeRefreshScheduled)
                {
                    _pushNoticeRefreshScheduled = true;
                    SendCustomEventDelayedSeconds(nameof(_RefreshNoticeDelayed), 15.2f);
                }
                return;
            }
            if (core != null && core.IsMaintenanceActive())
            {
                string maintMsg = core.GetMaintenanceMessage();
                if (string.IsNullOrEmpty(maintMsg))
                {
                    maintMsg = "Scheduled maintenance in progress.";
                }
                noticeText.color = new Color(1.00f, 0.72f, 0.30f, 1.0f);
                noticeText.text = "[MAINTENANCE] " + maintMsg;
                return;
            }
            noticeText.color = _defaultNoticeColor;
            string host = remoteClient != null ? remoteClient.GetFallbackHostDisplay() : "";
            if (remoteClient != null && remoteClient.remoteConfigLoaded && !string.IsNullOrEmpty(remoteClient.remoteNotice))
            {
                noticeText.text = remoteClient.remoteNotice;
            }
            else if (remoteClient != null && remoteClient.remoteConfigLoaded)
            {
                noticeText.text = "Direct Player + NS8 Fallback (" + host + " | yt-dlp " + remoteClient.remoteYtdlpVersion + ")";
            }
            else if (!string.IsNullOrEmpty(host))
            {
                noticeText.text = "Direct Player (NS8 Fallback: " + host + ")";
            }
            else
            {
                noticeText.text = "Direct Player (Standalone)";
            }
        }

        private void RefreshTimeAndSeek()
        {
            if (core == null) return;
            float curr = core.GetCurrentTime();
            float dur = core.GetDuration();

            if (timeText != null)
            {
                if (core.GetSyncedMediaType() == VRVideoRules.MEDIA_LIVE || float.IsInfinity(dur) || dur <= 0.01f)
                {
                    timeText.text = VRVideoRules.FormatTime(curr) + " / LIVE";
                }
                else
                {
                    timeText.text = VRVideoRules.FormatTime(curr) + " / " + VRVideoRules.FormatTime(dur);
                }
            }

            if (seekSlider != null && dur > 0.01f && !float.IsInfinity(dur))
            {
                _updatingSliders = true;
                seekSlider.value = Mathf.Clamp01(curr / dur);
                _updatingSliders = false;
            }
        }

        private void SyncDisplayModesFromSource()
        {
            SyncVisualizerModeFromSource();
            if (core != null && screenManager != null)
            {
                int targetStereo = core.GetStereoMode();
                if (screenManager.GetStereoMode() != targetStereo)
                {
                    screenManager.SetStereoMode(targetStereo);
                }

                int targetAspect = core.GetAspectMode();
                if (screenManager.GetAspectMode() != targetAspect)
                {
                    screenManager.SetAspectMode(targetAspect);
                }
            }

            if (core != null)
            {
                VRVideoAmbilightDriver drv = ResolveAmbilightDriver();
                if (drv != null)
                {
                    int targetAmbilight = core.GetAmbilightPreset();
                    if (drv.GetAmbilightPreset() != targetAmbilight)
                    {
                        drv.SetAmbilightPreset(targetAmbilight);
                    }
                }
            }
        }

        private void SyncVisualizerModeFromSource()
        {
            if (core != null)
            {
                _visualizerMode = core.GetVisualizerMode();
                if (screenManager != null && screenManager.GetVisualizerMode() != _visualizerMode)
                {
                    screenManager.SetVisualizerMode(_visualizerMode);
                }
            }
            else if (screenManager != null)
            {
                _visualizerMode = screenManager.GetVisualizerMode();
            }

            ApplyVisualizerModeToScreens();
        }

        private void RefreshVisualizerLabel()
        {
            if (visualizerModeLabel == null) return;
            int mode = core != null
                ? core.GetVisualizerMode()
                : (screenManager != null ? screenManager.GetVisualizerMode() : _visualizerMode);
            visualizerModeLabel.text = "Vis: " + VRVideoRules.GetVisualizerModeLabel(mode);
        }

        private void RefreshQualityModeLabel()
        {
            if (qualityModeButtonLabel == null) return;
            int mode = core != null ? core.GetLocalQualityMode() : VRVideoRules.QUALITY_AUTO;
            qualityModeButtonLabel.text = "Quality: " + VRVideoRules.GetQualityModeLabel(mode);
        }

        private void ApplyVisualizerModeToScreens()
        {
            if (visualizerTargetRenderers == null || _visMpb == null) return;
            for (int i = 0; i < visualizerTargetRenderers.Length; i++)
            {
                Renderer r = visualizerTargetRenderers[i];
                if (r == null) continue;
                r.GetPropertyBlock(_visMpb);
                _visMpb.SetFloat(_propVisualizerMode, (float)_visualizerMode);
                r.SetPropertyBlock(_visMpb);
            }
        }

        private bool HasLocalPlaylist()
        {
            return core != null && core.localPlaylistUrls != null && core.localPlaylistUrls.Length > 0;
        }

        private void ClampSelectedPlaylist()
        {
            if (!HasRemoteCatalog())
            {
                _selectedPlaylistIndex = -1;
                return;
            }
            if (_selectedPlaylistIndex == -1 && HasLocalPlaylist())
            {
                return;
            }
            if (_selectedPlaylistIndex < 0 || _selectedPlaylistIndex >= remoteClient.playlistCount)
            {
                _selectedPlaylistIndex = HasLocalPlaylist() ? -1 : 0;
            }
        }

        private bool HasRemoteCatalog()
        {
            return remoteClient != null && remoteClient.remoteCatalogLoaded && remoteClient.trackCount > 0;
        }

        private void RefreshPlaylistTypeFilterLabel()
        {
            if (playlistTypeFilterLabel == null) return;
            if (_playlistTypeFilter == VRVideoRules.MEDIA_LIVE)
            {
                playlistTypeFilterLabel.text = "Filter: Live";
            }
            else if (_playlistTypeFilter == VRVideoRules.MEDIA_AUDIO)
            {
                playlistTypeFilterLabel.text = "Filter: Audio";
            }
            else if (_playlistTypeFilter == VRVideoRules.MEDIA_VIDEO)
            {
                playlistTypeFilterLabel.text = "Filter: Video";
            }
            else
            {
                playlistTypeFilterLabel.text = "Filter: All";
            }
        }

        private string GetLocalPlaylistItemTitle(int localIndex)
        {
            if (core != null && core.localPlaylistTitles != null &&
                localIndex >= 0 && localIndex < core.localPlaylistTitles.Length &&
                !string.IsNullOrEmpty(core.localPlaylistTitles[localIndex]))
            {
                return core.localPlaylistTitles[localIndex];
            }
            return "Track " + (localIndex + 1).ToString();
        }

        private int GetLocalPlaylistItemMediaType(int localIndex)
        {
            if (core == null || localIndex < 0) return VRVideoRules.MEDIA_VIDEO;
            if (core.localPlaylistMediaTypes != null && localIndex < core.localPlaylistMediaTypes.Length)
            {
                return core.localPlaylistMediaTypes[localIndex];
            }
            if (core.localPlaylistUrls != null && localIndex < core.localPlaylistUrls.Length && core.localPlaylistUrls[localIndex] != null)
            {
                string[] audioExts = remoteClient != null ? remoteClient.remoteAudioExtensions : null;
                return VRVideoRules.DetectMediaType(core.localPlaylistUrls[localIndex].Get(), VRVideoRules.MEDIA_VIDEO, audioExts);
            }
            return VRVideoRules.MEDIA_VIDEO;
        }

        private bool MatchesRemoteTrackFilter(int trackIndex)
        {
            if (remoteClient == null || trackIndex < 0 || trackIndex >= remoteClient.trackCount) return false;
            if (_playlistTypeFilter >= 0)
            {
                int mType = (remoteClient.trackMediaTypes != null && trackIndex < remoteClient.trackMediaTypes.Length)
                    ? remoteClient.trackMediaTypes[trackIndex]
                    : VRVideoRules.MEDIA_VIDEO;
                if (mType != _playlistTypeFilter) return false;
            }
            string tTitle = (remoteClient.trackTitles != null && trackIndex < remoteClient.trackTitles.Length)
                ? remoteClient.trackTitles[trackIndex]
                : "";
            string tArtist = (remoteClient.trackArtists != null && trackIndex < remoteClient.trackArtists.Length)
                ? remoteClient.trackArtists[trackIndex]
                : "";
            return VRVideoRules.MatchesFilterQuery(tTitle, tArtist, _playlistFilterQuery);
        }

        private bool MatchesLocalTrackFilter(int localIndex)
        {
            if (core == null || core.localPlaylistUrls == null || localIndex < 0 || localIndex >= core.localPlaylistUrls.Length)
            {
                return false;
            }
            if (_playlistTypeFilter >= 0 && GetLocalPlaylistItemMediaType(localIndex) != _playlistTypeFilter)
            {
                return false;
            }
            string title = GetLocalPlaylistItemTitle(localIndex);
            string urlStr = core.localPlaylistUrls[localIndex] != null ? core.localPlaylistUrls[localIndex].Get() : "";
            return VRVideoRules.MatchesFilterQuery(title, urlStr, _playlistFilterQuery);
        }

        private int CountVisibleSourceTracks()
        {
            if (_selectedPlaylistIndex >= 0 && HasRemoteCatalog())
            {
                int count = 0;
                for (int i = 0; i < remoteClient.trackCount; i++)
                {
                    if (remoteClient.trackPlaylistIndices[i] == _selectedPlaylistIndex && MatchesRemoteTrackFilter(i))
                    {
                        count++;
                    }
                }
                return count;
            }

            if (core == null || core.localPlaylistUrls == null) return 0;
            int localCount = 0;
            for (int i = 0; i < core.localPlaylistUrls.Length; i++)
            {
                if (MatchesLocalTrackFilter(i))
                {
                    localCount++;
                }
            }
            return localCount;
        }

        private int FindNthTrackInSelectedPlaylist(int ordinal)
        {
            if (_selectedPlaylistIndex < 0 || !HasRemoteCatalog() || ordinal < 0) return -1;
            int seen = 0;
            for (int i = 0; i < remoteClient.trackCount; i++)
            {
                if (remoteClient.trackPlaylistIndices[i] == _selectedPlaylistIndex && MatchesRemoteTrackFilter(i))
                {
                    if (seen == ordinal) return i;
                    seen++;
                }
            }
            return -1;
        }

        private int FindNthLocalTrack(int ordinal)
        {
            if (core == null || core.localPlaylistUrls == null || ordinal < 0) return -1;
            int seen = 0;
            for (int i = 0; i < core.localPlaylistUrls.Length; i++)
            {
                if (MatchesLocalTrackFilter(i))
                {
                    if (seen == ordinal) return i;
                    seen++;
                }
            }
            return -1;
        }

        private void RefreshTrackBrowser()
        {
            RefreshPlaylistTypeFilterLabel();
            if (trackRowButtons == null || trackRowLabels == null) return;
            int pageSize = trackRowButtons.Length;
            if (pageSize <= 0) return;

            ClampSelectedPlaylist();
            int total = CountVisibleSourceTracks();
            int totalPages = total > 0 ? ((total - 1) / pageSize + 1) : 1;
            if (_currentPage >= totalPages) _currentPage = totalPages - 1;
            if (_currentPage < 0) _currentPage = 0;

            bool hasActiveFilter = _playlistTypeFilter >= 0 ||
                (!string.IsNullOrEmpty(_playlistFilterQuery) && _playlistFilterQuery.Trim().Length > 0);

            if (pageLabel != null)
            {
                string plHeader = (_selectedPlaylistIndex >= 0 && HasRemoteCatalog() && _selectedPlaylistIndex < remoteClient.playlistTitles.Length)
                    ? ("NS8: " + remoteClient.playlistTitles[_selectedPlaylistIndex])
                    : "Local Playlist";
                if (hasActiveFilter)
                {
                    pageLabel.text = plHeader + " [" + total.ToString() + "] (" + (_currentPage + 1).ToString() + "/" + totalPages.ToString() + ")";
                }
                else
                {
                    pageLabel.text = plHeader + " (" + (_currentPage + 1).ToString() + "/" + totalPages.ToString() + ")";
                }
            }

            for (int r = 0; r < pageSize; r++)
            {
                int ord = _currentPage * pageSize + r;
                bool active = ord < total;
                if (trackRowButtons[r] != null)
                {
                    trackRowButtons[r].interactable = active;
                }
                if (r >= trackRowLabels.Length || trackRowLabels[r] == null) continue;

                if (!active)
                {
                    trackRowLabels[r].text = (total == 0 && r == 0 && hasActiveFilter)
                        ? "No matching tracks (click Clear)"
                        : "-";
                    continue;
                }

                if (_selectedPlaylistIndex >= 0 && HasRemoteCatalog())
                {
                    int idx = FindNthTrackInSelectedPlaylist(ord);
                    if (idx >= 0)
                    {
                        string tag = remoteClient.trackMediaTypes[idx] == VRVideoRules.MEDIA_AUDIO
                            ? "[AUDIO] "
                            : (remoteClient.trackMediaTypes[idx] == VRVideoRules.MEDIA_LIVE ? "[LIVE] " : "");
                        trackRowLabels[r].text = tag + remoteClient.trackTitles[idx];
                    }
                    else
                    {
                        trackRowLabels[r].text = "-";
                    }
                }
                else
                {
                    int localIdx = FindNthLocalTrack(ord);
                    trackRowLabels[r].text = localIdx >= 0 ? GetLocalPlaylistItemTitle(localIdx) : "-";
                }
            }
        }

        // ---- Server Lists Helpers (Global 2,048-Slot Search & 2-Level Series Grouping) ----

        private void ClearServerListFilterSilent()
        {
            _serverListFilterQuery = "";
            if (serverListFilterInput != null)
            {
                _updatingFilterInputs = true;
                serverListFilterInput.text = "";
                _updatingFilterInputs = false;
            }
        }

        private void EnsureDisplayedServerSlotsCapacity(int rowCount)
        {
            if (rowCount <= 0) return;
            if (_displayedServerSlots == null || _displayedServerSlots.Length < rowCount)
            {
                int[] next = new int[rowCount];
                for (int i = 0; i < rowCount; i++)
                {
                    next[i] = -1;
                }
                _displayedServerSlots = next;
            }
            if (_displayedServerGroupIndices == null || _displayedServerGroupIndices.Length < rowCount)
            {
                int[] nextGroups = new int[rowCount];
                for (int i = 0; i < rowCount; i++)
                {
                    nextGroups[i] = -1;
                }
                _displayedServerGroupIndices = nextGroups;
            }
        }

        private void ResetDisplayedServerSlots(int rowCount)
        {
            EnsureDisplayedServerSlotsCapacity(rowCount);
            if (_displayedServerSlots != null)
            {
                for (int i = 0; i < _displayedServerSlots.Length; i++)
                {
                    _displayedServerSlots[i] = -1;
                }
            }
            if (_displayedServerGroupIndices != null)
            {
                for (int i = 0; i < _displayedServerGroupIndices.Length; i++)
                {
                    _displayedServerGroupIndices[i] = -1;
                }
            }
        }

        private bool HasGlobalSearchIndex()
        {
            return remoteClient != null &&
                   remoteClient.serverSearchIndexLoaded &&
                   remoteClient.allServerSlotTitles != null &&
                   remoteClient.allServerSlotTitles.Length > 0;
        }

        private string FormatGlobalSearchSlotRowText(int globalSlot)
        {
            if (HasGlobalSearchIndex() &&
                globalSlot >= 0 &&
                globalSlot < remoteClient.allServerSlotTitles.Length &&
                !string.IsNullOrEmpty(remoteClient.allServerSlotTitles[globalSlot]))
            {
                int mediaType = (remoteClient.allServerSlotMediaTypes != null && globalSlot < remoteClient.allServerSlotMediaTypes.Length)
                    ? remoteClient.allServerSlotMediaTypes[globalSlot]
                    : VRVideoRules.MEDIA_VIDEO;
                string prefix = mediaType == VRVideoRules.MEDIA_AUDIO
                    ? "[AUDIO] "
                    : (mediaType == VRVideoRules.MEDIA_LIVE ? "[LIVE] " : "[VIDEO] ");
                return prefix + remoteClient.allServerSlotTitles[globalSlot];
            }
            return "Slot #" + globalSlot.ToString();
        }

        private string FormatServerListItemRowText(int itemIdx, int globalSlot)
        {
            if (remoteClient != null && itemIdx >= 0 &&
                remoteClient.pageItemTitles != null && itemIdx < remoteClient.pageItemTitles.Length)
            {
                int mediaType = (remoteClient.pageItemMediaTypes != null && itemIdx < remoteClient.pageItemMediaTypes.Length)
                    ? remoteClient.pageItemMediaTypes[itemIdx]
                    : VRVideoRules.MEDIA_VIDEO;
                string prefix = mediaType == VRVideoRules.MEDIA_AUDIO
                    ? "[AUDIO] "
                    : (mediaType == VRVideoRules.MEDIA_LIVE ? "[LIVE] " : "[VIDEO] ");
                string line = prefix + remoteClient.pageItemTitles[itemIdx];
                string sub = (remoteClient.pageItemSubtitles != null && itemIdx < remoteClient.pageItemSubtitles.Length)
                    ? remoteClient.pageItemSubtitles[itemIdx]
                    : "";
                if (!string.IsNullOrEmpty(sub))
                {
                    line = line + "  |  " + sub;
                }
                return line;
            }
            return FormatGlobalSearchSlotRowText(globalSlot);
        }

        private bool HasServerLists()
        {
            return remoteClient != null && remoteClient.serverListsLoaded && remoteClient.serverListCount > 0;
        }

        private int GetSelectedServerListGroupOffset()
        {
            if (!HasServerLists() || remoteClient.serverListGroupOffsets == null) return 0;
            if (_selectedServerListIndex < 0 || _selectedServerListIndex >= remoteClient.serverListGroupOffsets.Length) return 0;
            int offset = remoteClient.serverListGroupOffsets[_selectedServerListIndex];
            return offset < 0 ? 0 : offset;
        }

        private int GetSelectedServerListGroupCount()
        {
            if (!HasServerLists()) return 0;
            if (remoteClient.serverListGroupCounts == null ||
                remoteClient.serverListGroupOffsets == null ||
                remoteClient.allServerGroupNames == null ||
                remoteClient.allServerGroupStartSlots == null ||
                remoteClient.allServerGroupItemCounts == null)
            {
                return 0;
            }
            if (_selectedServerListIndex < 0 ||
                _selectedServerListIndex >= remoteClient.serverListGroupCounts.Length ||
                _selectedServerListIndex >= remoteClient.serverListGroupOffsets.Length)
            {
                return 0;
            }
            int offset = remoteClient.serverListGroupOffsets[_selectedServerListIndex];
            int count = remoteClient.serverListGroupCounts[_selectedServerListIndex];
            if (offset < 0 || count <= 0) return 0;

            int maxAvail = remoteClient.allServerGroupNames.Length - offset;
            if (remoteClient.allServerGroupStartSlots.Length - offset < maxAvail) maxAvail = remoteClient.allServerGroupStartSlots.Length - offset;
            if (remoteClient.allServerGroupItemCounts.Length - offset < maxAvail) maxAvail = remoteClient.allServerGroupItemCounts.Length - offset;
            if (maxAvail <= 0) return 0;
            return count < maxAvail ? count : maxAvail;
        }

        private void ClampSelectedServerList()
        {
            if (!HasServerLists())
            {
                _selectedServerListIndex = 0;
                _serverListUiPage = 0;
                _selectedServerGroupIndex = -1;
                _lastServerListsRevision = -1;
                return;
            }
            if (remoteClient.serverListsRevision != _lastServerListsRevision)
            {
                _lastServerListsRevision = remoteClient.serverListsRevision;
                _selectedServerGroupIndex = -1;
                _serverListUiPage = 0;
            }
            if (_selectedServerListIndex < 0 || _selectedServerListIndex >= remoteClient.serverListCount)
            {
                _selectedServerListIndex = 0;
                _serverListUiPage = 0;
                _selectedServerGroupIndex = -1;
            }
            int groupCount = GetSelectedServerListGroupCount();
            if (groupCount <= 0 || _selectedServerGroupIndex >= groupCount)
            {
                _selectedServerGroupIndex = -1;
            }
        }

        private int GetSelectedServerListItemCount()
        {
            if (!HasServerLists()) return 0;
            if (_selectedServerListIndex < 0 || _selectedServerListIndex >= remoteClient.serverListItemCounts.Length) return 0;
            return remoteClient.serverListItemCounts[_selectedServerListIndex];
        }

        private int GetActiveServerRangeStartSlot()
        {
            if (!HasServerLists()) return 0;
            int groupCount = GetSelectedServerListGroupCount();
            if (groupCount > 0 && _selectedServerGroupIndex >= 0 && _selectedServerGroupIndex < groupCount)
            {
                int flatIdx = GetSelectedServerListGroupOffset() + _selectedServerGroupIndex;
                return remoteClient.allServerGroupStartSlots[flatIdx];
            }
            if (_selectedServerListIndex < 0 || _selectedServerListIndex >= remoteClient.serverListStartSlots.Length) return 0;
            return remoteClient.serverListStartSlots[_selectedServerListIndex];
        }

        private int GetActiveServerRangeItemCount()
        {
            if (!HasServerLists()) return 0;
            int groupCount = GetSelectedServerListGroupCount();
            if (groupCount > 0 && _selectedServerGroupIndex >= 0 && _selectedServerGroupIndex < groupCount)
            {
                int flatIdx = GetSelectedServerListGroupOffset() + _selectedServerGroupIndex;
                return remoteClient.allServerGroupItemCounts[flatIdx];
            }
            return GetSelectedServerListItemCount();
        }

        private int CountMatchingServerGroups(string query)
        {
            int groupCount = GetSelectedServerListGroupCount();
            if (groupCount <= 0) return 0;
            if (string.IsNullOrEmpty(query)) return groupCount;

            int offset = GetSelectedServerListGroupOffset();
            int matches = 0;
            for (int g = 0; g < groupCount; g++)
            {
                string gName = remoteClient.allServerGroupNames[offset + g];
                if (VRVideoRules.MatchesFilterQuery(gName, "", query))
                {
                    matches++;
                }
            }
            return matches;
        }

        private int CountMatchingGlobalSlots(int startSlot, int endSlotExclusive, string query)
        {
            if (!HasGlobalSearchIndex() || startSlot < 0) return 0;
            int maxSlot = endSlotExclusive;
            if (remoteClient.allServerSlotTitles.Length < maxSlot) maxSlot = remoteClient.allServerSlotTitles.Length;
            if (maxSlot <= startSlot) return 0;

            int matches = 0;
            for (int slot = startSlot; slot < maxSlot; slot++)
            {
                string title = remoteClient.allServerSlotTitles[slot];
                if (string.IsNullOrEmpty(title)) continue;
                if (VRVideoRules.MatchesFilterQuery(title, "", query))
                {
                    matches++;
                }
            }
            return matches;
        }

        private int GetActiveServerTotalEntries()
        {
            if (!HasServerLists()) return 0;
            string trimmedFilter = _serverListFilterQuery != null ? _serverListFilterQuery.Trim() : "";
            bool hasFilter = trimmedFilter.Length > 0;
            int groupCount = GetSelectedServerListGroupCount();

            if (groupCount > 0 && _selectedServerGroupIndex < 0)
            {
                return hasFilter ? CountMatchingServerGroups(trimmedFilter) : groupCount;
            }

            int rangeStart = GetActiveServerRangeStartSlot();
            int rangeItems = GetActiveServerRangeItemCount();
            if (hasFilter && HasGlobalSearchIndex())
            {
                return CountMatchingGlobalSlots(rangeStart, rangeStart + rangeItems, trimmedFilter);
            }
            return rangeItems;
        }

        private void EnsureActiveServerListPageLoaded()
        {
            if (!HasServerLists()) return;
            ClampSelectedServerList();

            int groupCount = GetSelectedServerListGroupCount();
            if (groupCount > 0 && _selectedServerGroupIndex < 0)
            {
                // Mode A (Series Folder Overview) uses index.json CSR arrays directly without page fetch
                return;
            }

            string trimmedFilter = _serverListFilterQuery != null ? _serverListFilterQuery.Trim() : "";
            if (trimmedFilter.Length > 0 && HasGlobalSearchIndex())
            {
                // Global search uses allServerSlotTitles directly without waiting for page fetches
                return;
            }

            int rowCount = serverRowButtons != null ? serverRowButtons.Length : 8;
            if (rowCount <= 0) rowCount = 8;
            int rangeItems = GetActiveServerRangeItemCount();
            if (rangeItems <= 0) return;

            int rangeStart = GetActiveServerRangeStartSlot();
            int firstOrdinal = _serverListUiPage * rowCount;
            int lastOrdinal = firstOrdinal + rowCount - 1;
            if (lastOrdinal >= rangeItems) lastOrdinal = rangeItems - 1;
            if (lastOrdinal < firstOrdinal) lastOrdinal = firstOrdinal;

            int firstGlobalSlot = rangeStart + firstOrdinal;
            int lastGlobalSlot = rangeStart + lastOrdinal;
            int firstPage = VRVideoRules.ComputeServerListPage(firstGlobalSlot);
            int lastPage = VRVideoRules.ComputeServerListPage(lastGlobalSlot);

            int targetPage = firstPage;
            if (remoteClient.loadedServerListPage == firstPage && lastPage != firstPage)
            {
                targetPage = lastPage;
            }

            if (remoteClient.loadedServerListPage != targetPage &&
                !(remoteClient.isLoadingServerListPage && remoteClient.requestedServerListPage == targetPage))
            {
                remoteClient.FetchServerListPage(targetPage);
            }
        }

        private void RefreshServerListBrowser()
        {
            if (serverRowButtons == null || serverRowLabels == null) return;
            int rowCount = serverRowButtons.Length;
            if (rowCount <= 0) return;

            ResetDisplayedServerSlots(rowCount);
            ClampSelectedServerList();
            if (!HasServerLists())
            {
                _showingSeriesOverview = false;
                if (serverBackToSeriesButton != null) serverBackToSeriesButton.SetActive(false);
                if (serverListHeaderLabel != null)
                {
                    string host = remoteClient != null ? remoteClient.GetFallbackHostDisplay() : "";
                    if (string.IsNullOrEmpty(host))
                    {
                        serverListHeaderLabel.text = "No NS8 Server Configured";
                    }
                    else if (remoteClient != null && remoteClient.enableRemoteService && !remoteClient.serverListIndexLoaded)
                    {
                        serverListHeaderLabel.text = "Loading Server Lists from " + host + "...";
                    }
                    else
                    {
                        serverListHeaderLabel.text = "No Server Lists on " + host + " (add in NS8 Cockpit)";
                    }
                }
                if (serverListPageLabel != null) serverListPageLabel.text = "Page 0 / 0";
                for (int r = 0; r < rowCount; r++)
                {
                    if (serverRowButtons[r] != null) serverRowButtons[r].interactable = false;
                    if (r < serverRowLabels.Length && serverRowLabels[r] != null) serverRowLabels[r].text = "-";
                }
                return;
            }

            string listTitle = remoteClient.serverListTitles[_selectedServerListIndex];
            int listItems = GetSelectedServerListItemCount();
            int groupCount = GetSelectedServerListGroupCount();
            int groupOffset = GetSelectedServerListGroupOffset();
            string trimmedFilter = _serverListFilterQuery != null ? _serverListFilterQuery.Trim() : "";
            bool hasFilter = trimmedFilter.Length > 0;

            // ---- Mode A: Series Folder Overview (active list has groups and no series opened) ----
            if (groupCount > 0 && _selectedServerGroupIndex < 0)
            {
                _showingSeriesOverview = true;
                if (serverBackToSeriesButton != null) serverBackToSeriesButton.SetActive(false);

                if (serverListHeaderLabel != null)
                {
                    serverListHeaderLabel.text = listTitle + " (" + groupCount.ToString() + " Series | " + listItems.ToString() + " Ep.)";
                }

                int totalSeriesMatches = hasFilter ? CountMatchingServerGroups(trimmedFilter) : groupCount;
                int totalSeriesPages = totalSeriesMatches > 0 ? ((totalSeriesMatches - 1) / rowCount + 1) : 1;
                if (_serverListUiPage >= totalSeriesPages) _serverListUiPage = totalSeriesPages - 1;
                if (_serverListUiPage < 0) _serverListUiPage = 0;

                int skipCount = _serverListUiPage * rowCount;
                int seenMatches = 0;
                int displayed = 0;

                for (int g = 0; g < groupCount && displayed < rowCount; g++)
                {
                    int flatIdx = groupOffset + g;
                    string gName = remoteClient.allServerGroupNames[flatIdx];
                    if (hasFilter && !VRVideoRules.MatchesFilterQuery(gName, "", trimmedFilter)) continue;

                    if (seenMatches >= skipCount)
                    {
                        int gItems = remoteClient.allServerGroupItemCounts[flatIdx];
                        int gSeasons = (remoteClient.allServerGroupSeasonCounts != null && flatIdx < remoteClient.allServerGroupSeasonCounts.Length)
                            ? remoteClient.allServerGroupSeasonCounts[flatIdx]
                            : 1;

                        _displayedServerGroupIndices[displayed] = g;
                        _displayedServerSlots[displayed] = -1;
                        if (serverRowButtons[displayed] != null) serverRowButtons[displayed].interactable = true;
                        if (displayed < serverRowLabels.Length && serverRowLabels[displayed] != null)
                        {
                            serverRowLabels[displayed].text = "[SERIES] " + gName + " (" + gItems.ToString() + " Ep." +
                                (gSeasons > 1 ? (" | " + gSeasons.ToString() + "S") : "") + ")";
                        }
                        displayed++;
                    }
                    seenMatches++;
                }

                for (int r = displayed; r < rowCount; r++)
                {
                    _displayedServerGroupIndices[r] = -1;
                    _displayedServerSlots[r] = -1;
                    if (serverRowButtons[r] != null) serverRowButtons[r].interactable = false;
                    if (r < serverRowLabels.Length && serverRowLabels[r] != null)
                    {
                        serverRowLabels[r].text = (totalSeriesMatches == 0 && r == 0 && hasFilter)
                            ? "No matching series (click Clear)"
                            : "-";
                    }
                }

                if (serverListPageLabel != null)
                {
                    if (hasFilter)
                    {
                        serverListPageLabel.text = "Search: " + totalSeriesMatches.ToString() + " series (Page " +
                            (_serverListUiPage + 1).ToString() + "/" + totalSeriesPages.ToString() + ")";
                    }
                    else
                    {
                        serverListPageLabel.text = "Series Page " + (_serverListUiPage + 1).ToString() + " / " + totalSeriesPages.ToString();
                    }
                }
                return;
            }

            // ---- Mode B (Inside a Series Group) & Mode C (Flat List: Movies / Music / Manual) ----
            _showingSeriesOverview = false;
            int rangeStartSlot;
            int rangeItemCount;

            if (groupCount > 0 && _selectedServerGroupIndex >= 0 && _selectedServerGroupIndex < groupCount)
            {
                int flatGIdx = groupOffset + _selectedServerGroupIndex;
                string gName = remoteClient.allServerGroupNames[flatGIdx];
                rangeStartSlot = remoteClient.allServerGroupStartSlots[flatGIdx];
                rangeItemCount = remoteClient.allServerGroupItemCounts[flatGIdx];

                if (serverBackToSeriesButton != null) serverBackToSeriesButton.SetActive(true);
                if (serverBackToSeriesLabel != null) serverBackToSeriesLabel.text = "< Series";
                if (serverListHeaderLabel != null)
                {
                    serverListHeaderLabel.text = gName + " (" + rangeItemCount.ToString() + " Ep.)";
                }
            }
            else
            {
                rangeStartSlot = remoteClient.serverListStartSlots[_selectedServerListIndex];
                rangeItemCount = listItems;

                if (serverBackToSeriesButton != null) serverBackToSeriesButton.SetActive(false);
                if (serverListHeaderLabel != null)
                {
                    serverListHeaderLabel.text = listTitle + " (" + listItems.ToString() + ")";
                }
            }

            int endSlotExclusive = rangeStartSlot + rangeItemCount;

            // Global search across ALL slots in [rangeStartSlot .. endSlotExclusive) when search index is loaded
            if (hasFilter && HasGlobalSearchIndex())
            {
                int maxSlot = endSlotExclusive;
                if (remoteClient.allServerSlotTitles.Length < maxSlot) maxSlot = remoteClient.allServerSlotTitles.Length;

                int matchCount = CountMatchingGlobalSlots(rangeStartSlot, maxSlot, trimmedFilter);
                int totalPages = matchCount > 0 ? ((matchCount - 1) / rowCount + 1) : 1;
                if (_serverListUiPage >= totalPages) _serverListUiPage = totalPages - 1;
                if (_serverListUiPage < 0) _serverListUiPage = 0;

                int skipCount = _serverListUiPage * rowCount;
                int seen = 0;
                int displayed = 0;

                for (int slot = rangeStartSlot; slot < maxSlot && displayed < rowCount; slot++)
                {
                    string slotTitle = remoteClient.allServerSlotTitles[slot];
                    if (string.IsNullOrEmpty(slotTitle)) continue;
                    if (!VRVideoRules.MatchesFilterQuery(slotTitle, "", trimmedFilter)) continue;

                    if (seen >= skipCount)
                    {
                        _displayedServerSlots[displayed] = slot;
                        if (serverRowButtons[displayed] != null) serverRowButtons[displayed].interactable = true;
                        if (displayed < serverRowLabels.Length && serverRowLabels[displayed] != null)
                        {
                            int pageIdx = remoteClient.FindPageItemIndexBySlot(slot);
                            serverRowLabels[displayed].text = pageIdx >= 0
                                ? FormatServerListItemRowText(pageIdx, slot)
                                : FormatGlobalSearchSlotRowText(slot);
                        }
                        displayed++;
                    }
                    seen++;
                }

                for (int r = displayed; r < rowCount; r++)
                {
                    _displayedServerSlots[r] = -1;
                    if (serverRowButtons[r] != null) serverRowButtons[r].interactable = false;
                    if (r < serverRowLabels.Length && serverRowLabels[r] != null)
                    {
                        serverRowLabels[r].text = (matchCount == 0 && r == 0)
                            ? "No matches across all items (click Clear)"
                            : "-";
                    }
                }

                if (serverListPageLabel != null)
                {
                    serverListPageLabel.text = "Search: " + matchCount.ToString() + " matches (Page " +
                        (_serverListUiPage + 1).ToString() + "/" + totalPages.ToString() + ")";
                }
                return;
            }

            int totalUiPages = rangeItemCount > 0 ? ((rangeItemCount - 1) / rowCount + 1) : 1;
            if (_serverListUiPage >= totalUiPages) _serverListUiPage = totalUiPages - 1;
            if (_serverListUiPage < 0) _serverListUiPage = 0;

            int firstOrdinal = _serverListUiPage * rowCount;
            int lastOrdinal = firstOrdinal + rowCount - 1;
            if (lastOrdinal >= rangeItemCount) lastOrdinal = rangeItemCount - 1;
            if (lastOrdinal < firstOrdinal) lastOrdinal = firstOrdinal;
            int firstGlobalSlot = rangeStartSlot + firstOrdinal;
            int lastGlobalSlot = rangeStartSlot + lastOrdinal;
            int firstServerPage = VRVideoRules.ComputeServerListPage(firstGlobalSlot);
            int lastServerPage = VRVideoRules.ComputeServerListPage(lastGlobalSlot);
            bool pageReady = (remoteClient.loadedServerListPage == firstServerPage) ||
                             (remoteClient.loadedServerListPage == lastServerPage);
            bool hasGlobalIndex = HasGlobalSearchIndex();

            // Fallback filter over currently loaded 64-item page if global search index is not yet loaded
            if (hasFilter)
            {
                if (!pageReady)
                {
                    if (serverListPageLabel != null)
                    {
                        serverListPageLabel.text = "Loading page " + (_serverListUiPage + 1).ToString() + "...";
                    }
                    for (int r = 0; r < rowCount; r++)
                    {
                        if (serverRowButtons[r] != null) serverRowButtons[r].interactable = false;
                        if (r < serverRowLabels.Length && serverRowLabels[r] != null)
                        {
                            serverRowLabels[r].text = "Loading from NS8...";
                        }
                    }
                    return;
                }

                int totalMatches = 0;
                int displayed = 0;
                int pageCount = remoteClient.pageItemSlots != null ? remoteClient.pageItemCount : 0;
                if (remoteClient.pageItemSlots != null && remoteClient.pageItemSlots.Length < pageCount)
                {
                    pageCount = remoteClient.pageItemSlots.Length;
                }

                for (int i = 0; i < pageCount; i++)
                {
                    int slot = remoteClient.pageItemSlots[i];
                    if (slot < rangeStartSlot || slot >= endSlotExclusive) continue;

                    string title = (remoteClient.pageItemTitles != null && i < remoteClient.pageItemTitles.Length)
                        ? remoteClient.pageItemTitles[i]
                        : "";
                    string sub = (remoteClient.pageItemSubtitles != null && i < remoteClient.pageItemSubtitles.Length)
                        ? remoteClient.pageItemSubtitles[i]
                        : "";
                    if (!VRVideoRules.MatchesFilterQuery(title, sub, trimmedFilter)) continue;

                    if (displayed < rowCount)
                    {
                        _displayedServerSlots[displayed] = slot;
                        if (serverRowButtons[displayed] != null) serverRowButtons[displayed].interactable = true;
                        if (displayed < serverRowLabels.Length && serverRowLabels[displayed] != null)
                        {
                            serverRowLabels[displayed].text = FormatServerListItemRowText(i, slot);
                        }
                        displayed++;
                    }
                    totalMatches++;
                }

                for (int r = displayed; r < rowCount; r++)
                {
                    _displayedServerSlots[r] = -1;
                    if (serverRowButtons[r] != null) serverRowButtons[r].interactable = false;
                    if (r < serverRowLabels.Length && serverRowLabels[r] != null)
                    {
                        serverRowLabels[r].text = (totalMatches == 0 && r == 0)
                            ? "No matches on this 64-item page (try A-Z or Page >)"
                            : "-";
                    }
                }

                if (serverListPageLabel != null)
                {
                    serverListPageLabel.text = "Filter: " + totalMatches.ToString() + " match(es) on Page " +
                        (_serverListUiPage + 1).ToString() + " / " + totalUiPages.ToString();
                }
                return;
            }

            if (serverListPageLabel != null)
            {
                serverListPageLabel.text = (pageReady || hasGlobalIndex)
                    ? ("Page " + (_serverListUiPage + 1).ToString() + " / " + totalUiPages.ToString())
                    : ("Loading page " + (_serverListUiPage + 1).ToString() + "...");
            }

            for (int r = 0; r < rowCount; r++)
            {
                int ordinal = _serverListUiPage * rowCount + r;
                bool inRange = ordinal < rangeItemCount;
                int slotCandidate = rangeStartSlot + ordinal;
                bool slotPageReady = inRange &&
                    VRVideoRules.ComputeServerListPage(slotCandidate) == remoteClient.loadedServerListPage;
                bool slotIndexReady = inRange && hasGlobalIndex &&
                    slotCandidate >= 0 &&
                    slotCandidate < remoteClient.allServerSlotTitles.Length &&
                    !string.IsNullOrEmpty(remoteClient.allServerSlotTitles[slotCandidate]);
                bool rowReady = inRange && (slotPageReady || slotIndexReady);
                int globalSlot = rowReady ? slotCandidate : -1;

                _displayedServerSlots[r] = globalSlot;
                if (serverRowButtons[r] != null)
                {
                    serverRowButtons[r].interactable = rowReady;
                }
                if (r >= serverRowLabels.Length || serverRowLabels[r] == null) continue;

                if (!inRange)
                {
                    serverRowLabels[r].text = "-";
                    continue;
                }
                if (!rowReady)
                {
                    serverRowLabels[r].text = "Loading from NS8...";
                    continue;
                }

                int itemIdx = remoteClient.FindPageItemIndexBySlot(globalSlot);
                serverRowLabels[r].text = FormatServerListItemRowText(itemIdx, globalSlot);
            }
        }
    }
}
