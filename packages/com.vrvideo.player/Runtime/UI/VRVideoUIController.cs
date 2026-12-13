using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest/iOS-friendly 3-Tab In-World UI controller for VRVideoPlayerCore:
    /// - Tab 0 (Control): Standard VRChat video player controls, direct URL bar, AudioLink/Visualizer
    /// - Tab 1 (Playlists): Local baked playlists & managed NS8 playlists
    /// - Tab 2 (Server Lists): Paginated NS8 media server lists (Jellyfin / CDNBean / JSON catalogs, up to 2,048 slots)
    /// Uses fixed pooled rows (zero runtime Instantiate) for optimal mobile/VR frame times.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoUIController : UdonSharpBehaviour
    {
        [Header("Core References")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;
        public VRVideoAudioLinkBridge audioLinkBridge;
        public Renderer[] visualizerTargetRenderers;

        [Header("Tabs (0 = Control, 1 = Playlists, 2 = Server Lists)")]
        public GameObject tabControlPanel;
        public GameObject tabPlaylistsPanel;
        public GameObject tabServerListsPanel;
        public Image tabControlBg;
        public Image tabPlaylistsBg;
        public Image tabServerListsBg;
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

            if (volumeSlider != null && audioLinkBridge != null)
            {
                _updatingSliders = true;
                volumeSlider.value = audioLinkBridge.volume;
                _updatingSliders = false;
            }

            ApplyActiveTab();
            RefreshAllUI();
        }

        private void Update()
        {
            if (core == null || Time.time < _nextTimeRefresh) return;
            _nextTimeRefresh = Time.time + 0.5f;
            RefreshTimeAndSeek();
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
        }

        public void OnVRVideoServerListsUpdated()
        {
            ClampSelectedServerList();
            RefreshServerListBrowser();
            RefreshTabBadge();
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

        private void ApplyActiveTab()
        {
            if (tabControlPanel != null) tabControlPanel.SetActive(_activeTab == 0);
            if (tabPlaylistsPanel != null) tabPlaylistsPanel.SetActive(_activeTab == 1);
            if (tabServerListsPanel != null) tabServerListsPanel.SetActive(_activeTab == 2);

            Color activeColor = new Color(0.11f, 0.45f, 0.88f, 1f);
            Color inactiveColor = new Color(0.13f, 0.17f, 0.24f, 1f);
            if (tabControlBg != null) tabControlBg.color = _activeTab == 0 ? activeColor : inactiveColor;
            if (tabPlaylistsBg != null) tabPlaylistsBg.color = _activeTab == 1 ? activeColor : inactiveColor;
            if (tabServerListsBg != null) tabServerListsBg.color = _activeTab == 2 ? activeColor : inactiveColor;
        }

        // ---- User Input Callbacks (Control Tab) ----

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
            _visualizerMode = (_visualizerMode + 1) % 3;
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

            RefreshNotice();
            RefreshVisualizerLabel();
            RefreshTimeAndSeek();
            RefreshTabBadge();
            RefreshTrackBrowser();
            RefreshServerListBrowser();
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
            if (_visualizerMode == 0) visualizerModeLabel.text = "Vis: Spectrum";
            else if (_visualizerMode == 1) visualizerModeLabel.text = "Vis: Radial";
            else visualizerModeLabel.text = "Vis: Wave";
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
