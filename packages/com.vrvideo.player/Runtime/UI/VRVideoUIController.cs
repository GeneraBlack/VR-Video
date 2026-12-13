using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest/iOS-friendly In-World UI controller for VRVideoPlayerCore.
    /// Uses fixed paginated catalog/playlist buttons (zero runtime Instantiate)
    /// and updates smoothly from OnVRVideoStateChanged / OnVRVideoCatalogUpdated callbacks.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoUIController : UdonSharpBehaviour
    {
        [Header("Core References")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;
        public VRVideoAudioLinkBridge audioLinkBridge;
        public Renderer[] visualizerTargetRenderers;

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

        [Header("Paginated Track Browser (Fixed Slots for Zero-GC Mobile Performance)")]
        public Button[] trackRowButtons;
        public TextMeshProUGUI[] trackRowLabels;

        private int _currentPage = 0;
        private int _selectedPlaylistIndex = -1; // -1 = Local Playlist (Direct), 0..N-1 = NS8 Remote Playlists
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

        // ---- User Input Callbacks ----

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
            }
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

        // Fixed row click handlers (UdonSharp buttons call parameterless methods)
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
            RefreshTrackBrowser();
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
    }
}
