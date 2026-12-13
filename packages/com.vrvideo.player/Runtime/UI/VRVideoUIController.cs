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
        public Button[] trackRowButtons;
        public TextMeshProUGUI[] trackRowLabels;

        [Header("Tab 2: Paginated NS8 Server Lists Browser")]
        public TextMeshProUGUI serverListHeaderLabel;
        public TextMeshProUGUI serverListPageLabel;
        public Button[] serverRowButtons;
        public TextMeshProUGUI[] serverRowLabels;

        [Header("Tab 3: Display, Comfort & Web-Remote")]
        public TextMeshProUGUI stereoModeLabel;
        public TextMeshProUGUI aspectModeLabel;
        public TextMeshProUGUI ambilightLabel;
        public TextMeshProUGUI spatialAudioLabel;
        public TextMeshProUGUI ccLabel;
        public TextMeshProUGUI ccFontSizeLabel;
        public Slider brightnessSlider;
        public Slider gammaSlider;
        public TextMeshProUGUI remoteRoomLabel;
        public TextMeshProUGUI remoteUrlLabel;
        public RawImage remoteQrImage;

        [Header("Always-Visible Side QR Remote Panel (Optional)")]
        public GameObject sideQrPanel;
        public RawImage sideQrImage;
        public TextMeshProUGUI sideQrRoomLabel;
        public TextMeshProUGUI sideQrUrlLabel;

        private int _activeTab = 0;
        private int _currentPage = 0;
        private int _selectedPlaylistIndex = -1; // -1 = Local Playlist, 0..N-1 = NS8 Remote Playlists
        private int _selectedServerListIndex = 0;
        private int _serverListUiPage = 0;
        private int _visualizerMode = 0;
        private bool _updatingSliders = false;
        private float _nextTimeRefresh = 0f;
        private float _nextSeekAllowedTime = 0f;
        private MaterialPropertyBlock _visMpb;
        private int _propVisualizerMode;

        private void Start()
        {
            _visMpb = new MaterialPropertyBlock();
            _propVisualizerMode = VRCShader.PropertyToID("_VisualizerMode");

            if (screenManager != null)
            {
                _visualizerMode = screenManager.GetVisualizerMode();
            }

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
            if (remoteClient != null && remoteClient.enableRemoteService && !remoteClient.serverListsLoaded)
            {
                remoteClient.FetchServerListIndex();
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
            if (core != null) core.ToggleLoop();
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
            if (screenManager != null)
            {
                screenManager.CycleVisualizerMode();
                _visualizerMode = screenManager.GetVisualizerMode();
            }
            else
            {
                _visualizerMode = (_visualizerMode + 1) % VRVideoRules.VIS_MODE_COUNT;
                ApplyVisualizerModeToScreens();
            }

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
            if (screenManager == null) return;
            screenManager.CycleStereoMode();
            RefreshDisplayAndRemoteUI();
        }

        public void OnCycleAspectModePressed()
        {
            if (screenManager == null) return;
            screenManager.CycleAspectMode();
            RefreshDisplayAndRemoteUI();
        }

        public void OnCycleAmbilightPressed()
        {
            VRVideoAmbilightDriver drv = ResolveAmbilightDriver();
            if (drv == null) return;
            drv.CycleAmbilightPreset();
            RefreshDisplayAndRemoteUI();
        }

        public void OnToggleSpatialAudioPressed()
        {
            if (audioLinkBridge == null) return;
            audioLinkBridge.ToggleSpatialAudio();
            RefreshDisplayAndRemoteUI();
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

        public void OnPrevRemoteRoomPressed()
        {
            if (core == null) return;
            int maxRooms = (remoteClient != null && remoteClient.remoteRoomsCount > 0)
                ? remoteClient.remoteRoomsCount
                : VRVideoRules.MAX_ROOMS;
            if (maxRooms > VRVideoRules.MAX_ROOMS) maxRooms = VRVideoRules.MAX_ROOMS;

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
            core.CycleRemoteRoom();
        }

        public void OnDisableRemoteRoomPressed()
        {
            if (core == null) return;
            core.SetRemoteRoom(-1);
        }

        // ---- Playlist Tab Navigation ----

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

            if (core.localPlaylistUrls != null && targetOrdinal >= 0 && targetOrdinal < core.localPlaylistUrls.Length)
            {
                if (queueInputMode) core.EnqueueDirectUrl(core.localPlaylistUrls[targetOrdinal]);
                else core.PlayLocalPlaylistIndex(targetOrdinal);
            }
        }

        // ---- Server Lists Tab Navigation ----

        public void OnPrevServerListPressed()
        {
            if (!HasServerLists()) return;
            _selectedServerListIndex--;
            if (_selectedServerListIndex < 0) _selectedServerListIndex = remoteClient.serverListCount - 1;
            _serverListUiPage = 0;
            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnNextServerListPressed()
        {
            if (!HasServerLists()) return;
            _selectedServerListIndex = (_selectedServerListIndex + 1) % remoteClient.serverListCount;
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
            int rowCount = serverRowButtons != null ? serverRowButtons.Length : 8;
            if (rowCount <= 0) rowCount = 8;
            int listItems = GetSelectedServerListItemCount();
            int totalUiPages = listItems > 0 ? ((listItems - 1) / rowCount + 1) : 1;

            _serverListUiPage += delta;
            if (_serverListUiPage < 0) _serverListUiPage = 0;
            if (_serverListUiPage >= totalUiPages) _serverListUiPage = totalUiPages - 1;

            EnsureActiveServerListPageLoaded();
            RefreshServerListBrowser();
        }

        public void OnServerRow0() { TriggerServerRow(0); }
        public void OnServerRow1() { TriggerServerRow(1); }
        public void OnServerRow2() { TriggerServerRow(2); }
        public void OnServerRow3() { TriggerServerRow(3); }
        public void OnServerRow4() { TriggerServerRow(4); }
        public void OnServerRow5() { TriggerServerRow(5); }
        public void OnServerRow6() { TriggerServerRow(6); }
        public void OnServerRow7() { TriggerServerRow(7); }

        private void TriggerServerRow(int rowOffset)
        {
            if (core == null || !HasServerLists() || serverRowButtons == null) return;
            int rowCount = serverRowButtons.Length;
            int ordinal = _serverListUiPage * rowCount + rowOffset;
            int listItems = GetSelectedServerListItemCount();
            if (ordinal < 0 || ordinal >= listItems) return;

            int startSlot = remoteClient.serverListStartSlots[_selectedServerListIndex];
            int globalSlot = startSlot + ordinal;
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
                if (core.IsLooping()) st = st + " [Loop]";
                statusText.text = st;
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
            RefreshTabBadge();
            RefreshTrackBrowser();
            RefreshServerListBrowser();
            RefreshDisplayUI();
            RefreshRemoteRoomUI();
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
            if (screenManager != null)
            {
                _visualizerMode = screenManager.GetVisualizerMode();
            }
            RefreshVisualizerLabel();

            if (stereoModeLabel != null)
            {
                int sm = screenManager != null ? screenManager.GetStereoMode() : VRVideoRules.STEREO_2D;
                if (sm == VRVideoRules.STEREO_SBS) stereoModeLabel.text = "3D: SBS";
                else if (sm == VRVideoRules.STEREO_OU) stereoModeLabel.text = "3D: Over-Under";
                else stereoModeLabel.text = "3D: 2D";
            }

            if (aspectModeLabel != null)
            {
                int am = screenManager != null ? screenManager.GetAspectMode() : VRVideoRules.ASPECT_16_9;
                if (am == VRVideoRules.ASPECT_21_9) aspectModeLabel.text = "Aspect: 21:9";
                else if (am == VRVideoRules.ASPECT_4_3) aspectModeLabel.text = "Aspect: 4:3";
                else aspectModeLabel.text = "Aspect: 16:9";
            }

            if (ambilightLabel != null)
            {
                VRVideoAmbilightDriver drv = ResolveAmbilightDriver();
                ambilightLabel.text = drv != null
                    ? ("Ambilight: " + drv.GetAmbilightPresetLabel())
                    : "Ambilight: Off";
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
                int displayNum = room + 1;
                string numStr = displayNum < 10 ? ("0" + displayNum.ToString()) : displayNum.ToString();
                string pinBadge = (remoteClient != null && remoteClient.roomStateId == room && remoteClient.roomStatePinProtected)
                    ? " [PIN]"
                    : "";
                roomLabelFull = "Web Remote: Room " + numStr + pinBadge;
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

            string urlText;
            if (room < 0)
            {
                urlText = hasRemoteRooms
                    ? "Select Room 01-16 to connect phone remote"
                    : "NS8 Web Remote unavailable";
            }
            else
            {
                string urlDisp = remoteClient != null ? remoteClient.GetRoomPortalUrlDisplay(room) : "";
                urlText = !string.IsNullOrEmpty(urlDisp)
                    ? urlDisp
                    : ("Room " + (room + 1).ToString() + " Active");
            }

            if (remoteUrlLabel != null)
            {
                remoteUrlLabel.text = urlText;
            }
            if (sideQrUrlLabel != null)
            {
                sideQrUrlLabel.text = urlText;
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

        private void RefreshNotice()
        {
            if (noticeText == null) return;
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

        private void RefreshVisualizerLabel()
        {
            if (visualizerModeLabel == null) return;
            int mode = screenManager != null ? screenManager.GetVisualizerMode() : _visualizerMode;
            if (mode == 0) visualizerModeLabel.text = "Vis: Spectrum";
            else if (mode == 1) visualizerModeLabel.text = "Vis: Radial";
            else if (mode == 2) visualizerModeLabel.text = "Vis: Wave";
            else if (mode == 3) visualizerModeLabel.text = "Vis: Synthwave";
            else visualizerModeLabel.text = "Vis: Plasma";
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

        private int CountVisibleSourceTracks()
        {
            if (_selectedPlaylistIndex >= 0 && HasRemoteCatalog())
            {
                int count = 0;
                for (int i = 0; i < remoteClient.trackCount; i++)
                {
                    if (remoteClient.trackPlaylistIndices[i] == _selectedPlaylistIndex)
                    {
                        count++;
                    }
                }
                return count;
            }
            return (core != null && core.localPlaylistUrls != null) ? core.localPlaylistUrls.Length : 0;
        }

        private int FindNthTrackInSelectedPlaylist(int ordinal)
        {
            if (_selectedPlaylistIndex < 0 || !HasRemoteCatalog() || ordinal < 0) return -1;
            int seen = 0;
            for (int i = 0; i < remoteClient.trackCount; i++)
            {
                if (remoteClient.trackPlaylistIndices[i] == _selectedPlaylistIndex)
                {
                    if (seen == ordinal) return i;
                    seen++;
                }
            }
            return -1;
        }

        private void RefreshTrackBrowser()
        {
            if (trackRowButtons == null || trackRowLabels == null) return;
            int pageSize = trackRowButtons.Length;
            if (pageSize <= 0) return;

            ClampSelectedPlaylist();
            int total = CountVisibleSourceTracks();
            int totalPages = total > 0 ? ((total - 1) / pageSize + 1) : 1;

            if (pageLabel != null)
            {
                string plHeader = (_selectedPlaylistIndex >= 0 && HasRemoteCatalog() && _selectedPlaylistIndex < remoteClient.playlistTitles.Length)
                    ? ("NS8: " + remoteClient.playlistTitles[_selectedPlaylistIndex])
                    : "Local Playlist";
                pageLabel.text = plHeader + " (" + (_currentPage + 1).ToString() + "/" + totalPages.ToString() + ")";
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
                    trackRowLabels[r].text = "-";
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
                }
                else if (core != null && core.localPlaylistTitles != null && ord < core.localPlaylistTitles.Length)
                {
                    trackRowLabels[r].text = core.localPlaylistTitles[ord];
                }
                else
                {
                    trackRowLabels[r].text = "Track " + (ord + 1).ToString();
                }
            }
        }

        // ---- Server Lists Helpers ----

        private bool HasServerLists()
        {
            return remoteClient != null && remoteClient.serverListsLoaded && remoteClient.serverListCount > 0;
        }

        private void ClampSelectedServerList()
        {
            if (!HasServerLists())
            {
                _selectedServerListIndex = 0;
                _serverListUiPage = 0;
                return;
            }
            if (_selectedServerListIndex < 0 || _selectedServerListIndex >= remoteClient.serverListCount)
            {
                _selectedServerListIndex = 0;
                _serverListUiPage = 0;
            }
        }

        private int GetSelectedServerListItemCount()
        {
            if (!HasServerLists()) return 0;
            if (_selectedServerListIndex < 0 || _selectedServerListIndex >= remoteClient.serverListItemCounts.Length) return 0;
            return remoteClient.serverListItemCounts[_selectedServerListIndex];
        }

        private void EnsureActiveServerListPageLoaded()
        {
            if (!HasServerLists()) return;
            int rowCount = serverRowButtons != null ? serverRowButtons.Length : 8;
            if (rowCount <= 0) rowCount = 8;
            int listItems = GetSelectedServerListItemCount();
            if (listItems <= 0) return;

            int startSlot = remoteClient.serverListStartSlots[_selectedServerListIndex];
            int firstGlobalSlot = startSlot + _serverListUiPage * rowCount;
            int requiredServerPage = VRVideoRules.ComputeServerListPage(firstGlobalSlot);

            if (remoteClient.loadedServerListPage != requiredServerPage &&
                !(remoteClient.isLoadingServerListPage && remoteClient.requestedServerListPage == requiredServerPage))
            {
                remoteClient.FetchServerListPage(requiredServerPage);
            }
        }

        private void RefreshServerListBrowser()
        {
            if (serverRowButtons == null || serverRowLabels == null) return;
            int rowCount = serverRowButtons.Length;
            if (rowCount <= 0) return;

            ClampSelectedServerList();
            if (!HasServerLists())
            {
                if (serverListHeaderLabel != null)
                {
                    string host = remoteClient != null ? remoteClient.GetFallbackHostDisplay() : "";
                    serverListHeaderLabel.text = string.IsNullOrEmpty(host)
                        ? "No NS8 Server Configured"
                        : "No Server Lists on " + host + " (add in NS8 Cockpit)";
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
            int startSlot = remoteClient.serverListStartSlots[_selectedServerListIndex];
            int totalUiPages = listItems > 0 ? ((listItems - 1) / rowCount + 1) : 1;
            if (_serverListUiPage >= totalUiPages) _serverListUiPage = totalUiPages - 1;

            int firstGlobalSlot = startSlot + _serverListUiPage * rowCount;
            int neededServerPage = VRVideoRules.ComputeServerListPage(firstGlobalSlot);
            bool pageReady = remoteClient.loadedServerListPage == neededServerPage;

            if (serverListHeaderLabel != null)
            {
                serverListHeaderLabel.text = listTitle + " (" + listItems.ToString() + ")";
            }
            if (serverListPageLabel != null)
            {
                serverListPageLabel.text = pageReady
                    ? ("Page " + (_serverListUiPage + 1).ToString() + " / " + totalUiPages.ToString())
                    : ("Loading page " + (_serverListUiPage + 1).ToString() + "...");
            }

            for (int r = 0; r < rowCount; r++)
            {
                int ordinal = _serverListUiPage * rowCount + r;
                bool inRange = ordinal < listItems;
                if (serverRowButtons[r] != null)
                {
                    serverRowButtons[r].interactable = inRange && pageReady;
                }
                if (r >= serverRowLabels.Length || serverRowLabels[r] == null) continue;

                if (!inRange)
                {
                    serverRowLabels[r].text = "-";
                    continue;
                }
                if (!pageReady)
                {
                    serverRowLabels[r].text = "Loading from NS8...";
                    continue;
                }

                int globalSlot = startSlot + ordinal;
                int itemIdx = remoteClient.FindPageItemIndexBySlot(globalSlot);
                if (itemIdx >= 0)
                {
                    string prefix = remoteClient.pageItemMediaTypes[itemIdx] == VRVideoRules.MEDIA_AUDIO
                        ? "[AUDIO] "
                        : (remoteClient.pageItemMediaTypes[itemIdx] == VRVideoRules.MEDIA_LIVE ? "[LIVE] " : "[VIDEO] ");
                    string line = prefix + remoteClient.pageItemTitles[itemIdx];
                    string sub = remoteClient.pageItemSubtitles[itemIdx];
                    if (!string.IsNullOrEmpty(sub))
                    {
                        line = line + "  |  " + sub;
                    }
                    serverRowLabels[r].text = line;
                }
                else
                {
                    serverRowLabels[r].text = "Slot #" + globalSlot.ToString();
                }
            }
        }
    }
}
