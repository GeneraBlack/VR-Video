using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Local per-player subtitle overlay controller (SRT/VTT cues fetched via VRVideoRemoteClient).
    /// Syncs every 0.15s against VRVideoPlayerCore.GetCurrentTime() using O(1) hint + O(log N)
    /// binary search in VRVideoRules.FindSubtitleCueIndex for minimal Quest CPU overhead.
    /// Also drives ScreenToastCanvas (Now-Playing, Persistent Maintenance, Lobby Push) and the
    /// head-tracked HudNoticeCanvas + alert chimes so every player in the lobby stays informed.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoSubtitleController : UdonSharpBehaviour
    {
        private const float SUBTITLE_UPDATE_INTERVAL = 0.15f;
        private const int FONT_SIZE_PRESET_COUNT = 3;

        [Header("Core References")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;

        [Header("Overlay UI")]
        public TextMeshProUGUI subtitleText;
        public GameObject subtitleBackground;

        [Header("Now Playing Toast (Optional)")]
        public TextMeshProUGUI toastText;
        public GameObject toastBackground;
        public Image toastBackgroundImage;
        public Image toastAccentImage;
        public float toastDurationSeconds = 5.0f;

        [Header("Alert Styling & Local Player HUD Notification (v2.12.0)")]
        public GameObject hudNoticeRoot;
        public Image hudNoticeBackgroundImage;
        public Image hudNoticeAccentImage;
        public TextMeshProUGUI hudNoticeBadgeText;
        public TextMeshProUGUI hudNoticeMessageText;
        public AudioSource hudNoticeAudio;
        public AudioClip pushAlertClip;
        public AudioClip maintenanceAlertClip;
        public bool enableHudPopups = true;
        public float hudDistance = 1.35f;
        public float hudVerticalOffset = 0.22f;

        [Header("Show Event Countdown (v2.13.0)")]
        public TextMeshProUGUI countdownText;
        public GameObject countdownRoot;

        [Header("Local Defaults")]
        public bool defaultSubtitlesEnabled = false;
        public bool defaultKaraokeMode = false;
        public float[] fontSizePresets;

        private bool _subtitlesEnabled = false;
        private bool _karaokeMode = false;
        private bool _userToggledKaraoke = false;
        private float _syncOffsetSeconds = 0f;
        private int _fontSizeIndex = 1; // 0 = S, 1 = M, 2 = L
        private float[] _cueStarts;
        private float[] _cueEnds;
        private string[] _cueTexts;
        private int _cueCount = 0;
        private string _cueLang = "";
        private int _hintIndex = -1;
        private int _displayedCueIndex = -2;
        private string _lastDisplayedText = "";
        private float _nextUpdateTime = 0f;
        private Vector3 _baseOverlayScale = Vector3.one;
        private bool _baseScaleCaptured = false;
        private bool _toastVisible = false;
        private float _toastHideAt = 0f;
        private bool _persistentScreenActive = false;
        private string _persistentScreenBadge = "";
        private string _persistentScreenMessage = "";
        private Color _persistentAccentColor = new Color(1.00f, 0.62f, 0.11f, 1.0f);
        private Color _persistentBgColor = new Color(0.14f, 0.08f, 0.02f, 0.94f);
        private Color _defaultToastBgColor = new Color(0.03f, 0.05f, 0.09f, 0.86f);
        private Color _defaultToastAccentColor = new Color(0.22f, 0.78f, 0.98f, 1.0f);
        private bool _hudVisible = false;
        private float _hudHideAt = 0f;

        // Local 1Hz event countdown ticker state (v2.13.0)
        private bool _countdownActive = false;
        private double _countdownUntilUnix = 0.0;
        private string _countdownTitle = "";
        private double _countdownClockOffset = 0.0;
        private int _lastCountdownWholeSecond = -1;
        private string _lastCountdownText = "";

        private void Start()
        {
            _subtitlesEnabled = defaultSubtitlesEnabled;
            _karaokeMode = defaultKaraokeMode;
            if (toastBackgroundImage != null)
            {
                _defaultToastBgColor = toastBackgroundImage.color;
            }
            if (toastAccentImage != null)
            {
                _defaultToastAccentColor = toastAccentImage.color;
            }
            ApplyFontSize();
            HideOverlay();
            HideNowPlayingToast();
            HideHudNotification();
            HideCountdownDisplay();

            if (_subtitlesEnabled || _karaokeMode)
            {
                if (remoteClient != null && remoteClient.activeSubCount > 0)
                {
                    LoadCuesFromRemoteClient();
                }
                else if (core != null)
                {
                    core.RequestActiveTrackSubtitlesIfEnabled();
                }
            }
        }

        private void Update()
        {
            if (_toastVisible && Time.time >= _toastHideAt)
            {
                HandleToastExpired();
            }

            if (_countdownActive)
            {
                TickCountdown();
            }

            if (Time.time < _nextUpdateTime) return;
            _nextUpdateTime = Time.time + SUBTITLE_UPDATE_INTERVAL;
            RefreshDisplayedCue(false);
        }

        private void LateUpdate()
        {
            if (!_hudVisible || hudNoticeRoot == null) return;
            if (Time.time >= _hudHideAt)
            {
                HideHudNotification();
                return;
            }
            PositionHudAtLocalHead(false);
        }

        // ---- Show Event Countdown Ticker (v2.13.0, 0 extra network polls) ----

        public void SetEventCountdown(double untilUnix, string title, double serverNowUnix)
        {
            _countdownUntilUnix = untilUnix;
            _countdownTitle = !string.IsNullOrEmpty(title) ? VRVideoRules.TrimSyncedTitle(title, 60) : "";

            if (untilUnix <= 0.0 || serverNowUnix <= 0.0 ||
                double.IsNaN(untilUnix) || double.IsInfinity(untilUnix) ||
                double.IsNaN(serverNowUnix) || double.IsInfinity(serverNowUnix) ||
                untilUnix <= serverNowUnix)
            {
                _countdownActive = false;
                _countdownUntilUnix = 0.0;
                _lastCountdownWholeSecond = -1;
                HideCountdownDisplay();
                return;
            }

            _countdownClockOffset = serverNowUnix - (double)Time.realtimeSinceStartup;
            _countdownActive = true;
            _lastCountdownWholeSecond = -1;
            TickCountdown();
        }

        public bool IsEventCountdownActive()
        {
            return _countdownActive;
        }

        public string GetEventCountdownText()
        {
            return _countdownActive ? _lastCountdownText : "";
        }

        private void TickCountdown()
        {
            double currentServerUnix = (double)Time.realtimeSinceStartup + _countdownClockOffset;
            double remaining = _countdownUntilUnix - currentServerUnix;
            if (remaining <= 0.0)
            {
                _countdownActive = false;
                _countdownUntilUnix = 0.0;
                _lastCountdownWholeSecond = -1;
                HideCountdownDisplay();
                return;
            }

            int wholeSecs = (int)System.Math.Ceiling(remaining);
            if (wholeSecs == _lastCountdownWholeSecond)
            {
                return;
            }

            _lastCountdownWholeSecond = wholeSecs;
            string formatted = VRVideoRules.FormatCountdownText(_countdownTitle, _countdownUntilUnix, currentServerUnix);
            if (string.IsNullOrEmpty(formatted))
            {
                _countdownActive = false;
                _countdownUntilUnix = 0.0;
                HideCountdownDisplay();
                return;
            }

            _lastCountdownText = formatted;
            if (countdownText != null)
            {
                countdownText.text = formatted;
                if (countdownRoot != null && !countdownRoot.activeSelf)
                {
                    countdownRoot.SetActive(true);
                }
            }
            else if (!_toastVisible && !_persistentScreenActive)
            {
                ApplyScreenToastStyling(_defaultToastAccentColor, _defaultToastBgColor);
                if (toastText != null)
                {
                    toastText.text = formatted;
                }
                if (toastBackground != null && !toastBackground.activeSelf)
                {
                    toastBackground.SetActive(true);
                }
            }
        }

        private void HideCountdownDisplay()
        {
            _lastCountdownText = "";
            if (countdownText != null)
            {
                countdownText.text = "";
            }
            if (countdownRoot != null && countdownRoot.activeSelf)
            {
                countdownRoot.SetActive(false);
            }
            if (countdownText == null && !_toastVisible && !_persistentScreenActive)
            {
                if (toastText != null)
                {
                    toastText.text = "";
                }
                if (toastBackground != null && toastBackground.activeSelf)
                {
                    toastBackground.SetActive(false);
                }
            }
        }

        // ---- Now Playing / Up Next / Maintenance / Lobby Push Toasts ----

        public void ShowNowPlayingToast(string currentTitle, string nextTitle)
        {
            string formatted = VRVideoRules.FormatNowPlayingToast(currentTitle, nextTitle);
            if (string.IsNullOrEmpty(formatted))
            {
                HandleToastExpired();
                return;
            }

            ApplyScreenToastStyling(_defaultToastAccentColor, _defaultToastBgColor);
            if (toastText != null)
            {
                toastText.text = formatted;
            }
            if (toastBackground != null)
            {
                toastBackground.SetActive(true);
            }

            float duration = toastDurationSeconds > 0.5f ? toastDurationSeconds : 5.0f;
            _toastVisible = true;
            _toastHideAt = Time.time + duration;
        }

        public void ShowKaraokeStageToast(
            string singer,
            string title,
            int pitchSemitones,
            float playbackSpeed,
            bool vocalReduce,
            string nextTitle)
        {
            string formatted = VRVideoRules.FormatKaraokeStageToast(
                singer,
                title,
                pitchSemitones,
                playbackSpeed,
                vocalReduce,
                nextTitle);
            if (string.IsNullOrEmpty(formatted))
            {
                ShowNowPlayingToast(title, nextTitle);
                return;
            }

            ApplyScreenToastStyling(_defaultToastAccentColor, _defaultToastBgColor);
            if (toastText != null)
            {
                toastText.text = formatted;
            }
            if (toastBackground != null)
            {
                toastBackground.SetActive(true);
            }

            float duration = toastDurationSeconds > 0.5f ? toastDurationSeconds : 5.0f;
            _toastVisible = true;
            _toastHideAt = Time.time + duration;
        }

        public void ShowScreenAlertToast(
            string badge,
            string message,
            float durationSeconds,
            Color accentColor,
            Color bgColor)
        {
            string cleanBadge = !string.IsNullOrEmpty(badge) ? badge.Trim() : "NOTICE";
            string cleanMsg = !string.IsNullOrEmpty(message) ? message.Trim() : "";
            if (string.IsNullOrEmpty(cleanMsg))
            {
                HandleToastExpired();
                return;
            }

            ApplyScreenToastStyling(accentColor, bgColor);
            if (toastText != null)
            {
                toastText.text = "[" + cleanBadge + "] " + cleanMsg;
            }
            if (toastBackground != null)
            {
                toastBackground.SetActive(true);
            }

            float dur = durationSeconds > 1.0f ? durationSeconds : 8.0f;
            _toastVisible = true;
            _toastHideAt = Time.time + dur;
        }

        public void SetPersistentScreenAlert(
            bool active,
            string badge,
            string message,
            Color accentColor,
            Color bgColor)
        {
            _persistentScreenActive = active && !string.IsNullOrEmpty(message);
            _persistentScreenBadge = !string.IsNullOrEmpty(badge) ? badge.Trim() : "ALERT";
            _persistentScreenMessage = !string.IsNullOrEmpty(message) ? message.Trim() : "";
            _persistentAccentColor = accentColor;
            _persistentBgColor = bgColor;

            if (_persistentScreenActive)
            {
                if (!_toastVisible || _persistentScreenBadge == "LOCKDOWN" || _persistentScreenBadge == "MAINTENANCE")
                {
                    _toastVisible = false;
                    _toastHideAt = 0f;
                    RenderPersistentScreenAlert();
                }
            }
            else if (!_toastVisible)
            {
                HideNowPlayingToast();
            }
        }

        public void ShowMaintenanceState(bool active, string message, bool showRestoredBanner)
        {
            Color maintAccent = new Color(1.00f, 0.62f, 0.11f, 1.0f);
            Color maintBg = new Color(0.14f, 0.08f, 0.02f, 0.94f);
            Color okAccent = new Color(0.18f, 0.80f, 0.44f, 1.0f);
            Color okBg = new Color(0.03f, 0.13f, 0.07f, 0.93f);

            if (active)
            {
                string cleanMsg = !string.IsNullOrEmpty(message)
                    ? message.Trim()
                    : "Scheduled maintenance: VR-Video backend is updating (~2-5 min brief interruption).";
                SetPersistentScreenAlert(true, "MAINTENANCE", cleanMsg, maintAccent, maintBg);
                ShowHudNotification("SERVER MAINTENANCE", cleanMsg, 12.0f, maintAccent, maintBg, true, true);
                return;
            }

            SetPersistentScreenAlert(false, "", "", _defaultToastAccentColor, _defaultToastBgColor);
            if (showRestoredBanner)
            {
                string okMsg = "Backend maintenance finished - all services restored.";
                ShowScreenAlertToast("SERVICE ONLINE", okMsg, 6.0f, okAccent, okBg);
                ShowHudNotification("SERVICE ONLINE", okMsg, 6.0f, okAccent, okBg, false, true);
            }
        }

        public void ShowLobbyPushAlert(string badge, string message, float durationSeconds)
        {
            string cleanMsg = !string.IsNullOrEmpty(message) ? message.Trim() : "";
            if (string.IsNullOrEmpty(cleanMsg)) return;

            string cleanBadge = !string.IsNullOrEmpty(badge) ? badge.Trim() : "LOBBY PUSH";
            float dur = durationSeconds > 1.0f ? durationSeconds : 12.0f;
            Color pushAccent = new Color(0.22f, 0.82f, 0.98f, 1.0f);
            Color pushBg = new Color(0.05f, 0.07f, 0.17f, 0.95f);

            ShowScreenAlertToast(cleanBadge, cleanMsg, dur, pushAccent, pushBg);
            ShowHudNotification(cleanBadge, cleanMsg, dur, pushAccent, pushBg, false, true);
        }

        public void ShowHudNotification(
            string badge,
            string message,
            float durationSeconds,
            Color accentColor,
            Color bgColor,
            bool useMaintenanceSound,
            bool playSound)
        {
            string cleanMsg = !string.IsNullOrEmpty(message) ? message.Trim() : "";
            if (string.IsNullOrEmpty(cleanMsg)) return;

            if (playSound && hudNoticeAudio != null)
            {
                AudioClip chosen = (useMaintenanceSound && maintenanceAlertClip != null)
                    ? maintenanceAlertClip
                    : pushAlertClip;
                if (chosen != null)
                {
                    hudNoticeAudio.PlayOneShot(chosen);
                }
            }

            if (!enableHudPopups || hudNoticeRoot == null)
            {
                return;
            }

            if (hudNoticeBadgeText != null)
            {
                hudNoticeBadgeText.text = !string.IsNullOrEmpty(badge) ? badge.Trim() : "NOTIFICATION";
                hudNoticeBadgeText.color = accentColor;
            }
            if (hudNoticeMessageText != null)
            {
                hudNoticeMessageText.text = cleanMsg;
            }
            if (hudNoticeAccentImage != null)
            {
                hudNoticeAccentImage.color = accentColor;
            }
            if (hudNoticeBackgroundImage != null)
            {
                hudNoticeBackgroundImage.color = bgColor;
            }

            float dur = durationSeconds > 1.0f ? durationSeconds : 10.0f;
            _hudVisible = true;
            _hudHideAt = Time.time + dur;
            hudNoticeRoot.SetActive(true);
            PositionHudAtLocalHead(true);
        }

        public void HideHudNotification()
        {
            _hudVisible = false;
            _hudHideAt = 0f;
            if (hudNoticeRoot != null && hudNoticeRoot.activeSelf)
            {
                hudNoticeRoot.SetActive(false);
            }
        }

        public void HideNowPlayingToast()
        {
            _toastVisible = false;
            _toastHideAt = 0f;
            if (_persistentScreenActive)
            {
                RenderPersistentScreenAlert();
                return;
            }
            ApplyScreenToastStyling(_defaultToastAccentColor, _defaultToastBgColor);
            if (toastText != null)
            {
                toastText.text = "";
            }
            if (toastBackground != null)
            {
                toastBackground.SetActive(false);
            }
        }

        private void HandleToastExpired()
        {
            _toastVisible = false;
            _toastHideAt = 0f;
            if (_persistentScreenActive)
            {
                RenderPersistentScreenAlert();
                return;
            }
            ApplyScreenToastStyling(_defaultToastAccentColor, _defaultToastBgColor);
            if (toastText != null)
            {
                toastText.text = "";
            }
            if (toastBackground != null)
            {
                toastBackground.SetActive(false);
            }
        }

        private void RenderPersistentScreenAlert()
        {
            if (!_persistentScreenActive) return;
            ApplyScreenToastStyling(_persistentAccentColor, _persistentBgColor);
            if (toastText != null)
            {
                toastText.text = "[" + _persistentScreenBadge + "] " + _persistentScreenMessage;
            }
            if (toastBackground != null)
            {
                toastBackground.SetActive(true);
            }
        }

        private void ApplyScreenToastStyling(Color accentColor, Color bgColor)
        {
            if (toastBackgroundImage != null)
            {
                toastBackgroundImage.color = bgColor;
            }
            if (toastAccentImage != null)
            {
                toastAccentImage.color = accentColor;
            }
        }

        private void PositionHudAtLocalHead(bool snapImmediate)
        {
            if (hudNoticeRoot == null) return;
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            VRCPlayerApi.TrackingData head = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head);
            float dist = hudDistance > 0.5f ? hudDistance : 1.35f;
            Vector3 targetPos = head.position + (head.rotation * (Vector3.forward * dist + Vector3.up * hudVerticalOffset));
            Quaternion targetRot = head.rotation;

            Transform hudTf = hudNoticeRoot.transform;
            if (snapImmediate)
            {
                hudTf.SetPositionAndRotation(targetPos, targetRot);
            }
            else
            {
                float t = Mathf.Clamp01(Time.deltaTime * 10.0f);
                hudTf.position = Vector3.Lerp(hudTf.position, targetPos, t);
                hudTf.rotation = Quaternion.Slerp(hudTf.rotation, targetRot, t);
            }
        }

        // ---- Local Controls (Called by UI) ----

        public void ToggleSubtitles()
        {
            SetSubtitlesEnabled(!_subtitlesEnabled);
        }

        public void SetSubtitlesEnabled(bool enabled)
        {
            if (_subtitlesEnabled == enabled) return;
            _subtitlesEnabled = enabled;

            if (!_subtitlesEnabled)
            {
                HideOverlay();
                return;
            }

            if (_cueCount <= 0)
            {
                if (remoteClient != null && remoteClient.activeSubCount > 0)
                {
                    LoadCuesFromRemoteClient();
                }
                else if (core != null)
                {
                    core.RequestActiveTrackSubtitlesIfEnabled();
                }
            }

            _nextUpdateTime = 0f;
            RefreshDisplayedCue(true);
        }

        public bool IsSubtitlesEnabled()
        {
            return _subtitlesEnabled;
        }

        public void ToggleKaraokeMode()
        {
            _userToggledKaraoke = true;
            bool next = !_karaokeMode;
            _karaokeMode = next;
            if (next && !_subtitlesEnabled)
            {
                SetSubtitlesEnabled(true);
                return;
            }
            _displayedCueIndex = -2;
            _lastDisplayedText = "";
            _nextUpdateTime = 0f;
            RefreshDisplayedCue(true);
        }

        public void SetKaraokeMode(bool enabled)
        {
            _userToggledKaraoke = true;
            if (_karaokeMode == enabled) return;
            _karaokeMode = enabled;
            if (enabled && !_subtitlesEnabled)
            {
                SetSubtitlesEnabled(true);
                return;
            }
            _displayedCueIndex = -2;
            _lastDisplayedText = "";
            _nextUpdateTime = 0f;
            RefreshDisplayedCue(true);
        }

        public bool IsKaraokeModeEnabled()
        {
            return _karaokeMode;
        }

        public void NudgeSyncOffset(float delta)
        {
            _syncOffsetSeconds = Mathf.Clamp(_syncOffsetSeconds + delta, -2.0f, 2.0f);
            _syncOffsetSeconds = Mathf.Round(_syncOffsetSeconds * 20f) * 0.05f;
            _displayedCueIndex = -2;
            _lastDisplayedText = "";
            _nextUpdateTime = 0f;
            RefreshDisplayedCue(true);
        }

        public void ResetSyncOffset()
        {
            _syncOffsetSeconds = 0f;
            _displayedCueIndex = -2;
            _lastDisplayedText = "";
            _nextUpdateTime = 0f;
            RefreshDisplayedCue(true);
        }

        public float GetSyncOffsetSeconds()
        {
            return _syncOffsetSeconds;
        }

        public string GetSyncOffsetLabel()
        {
            int centis = Mathf.RoundToInt(_syncOffsetSeconds * 100f);
            if (centis == 0) return "0.00s";
            string sign = centis > 0 ? "+" : "-";
            int absC = centis < 0 ? -centis : centis;
            int whole = absC / 100;
            int frac = absC % 100;
            string fracStr = frac < 10 ? ("0" + frac.ToString()) : frac.ToString();
            return sign + whole.ToString() + "." + fracStr + "s";
        }

        public void CycleFontSize()
        {
            _fontSizeIndex = (_fontSizeIndex + 1) % FONT_SIZE_PRESET_COUNT;
            ApplyFontSize();
        }

        public string GetFontSizeLabel()
        {
            if (_fontSizeIndex == 0) return "S";
            if (_fontSizeIndex == 2) return "L";
            return "M";
        }

        public int GetFontSizeIndex()
        {
            return _fontSizeIndex;
        }

        public string GetActiveLanguage()
        {
            return _cueLang;
        }

        public int GetCueCount()
        {
            return _cueCount;
        }

        // ---- Cue Management (Called by VRVideoPlayerCore / VRVideoRemoteClient) ----

        public void LoadCuesFromRemoteClient()
        {
            if (remoteClient == null || remoteClient.activeSubCount <= 0)
            {
                ClearCues();
                return;
            }

            if (remoteClient.activeSubIsLyrics && !_userToggledKaraoke)
            {
                _karaokeMode = true;
            }

            SetCues(
                remoteClient.activeSubStarts,
                remoteClient.activeSubEnds,
                remoteClient.activeSubTexts,
                remoteClient.activeSubCount,
                remoteClient.activeSubLang);
        }

        public void SetCues(float[] starts, float[] ends, string[] texts, int count, string lang)
        {
            if (starts == null || ends == null || texts == null || count <= 0)
            {
                ClearCues();
                return;
            }

            _cueStarts = starts;
            _cueEnds = ends;
            _cueTexts = texts;
            _cueCount = count;
            _cueLang = string.IsNullOrEmpty(lang) ? "" : lang;
            _hintIndex = -1;
            _displayedCueIndex = -2;
            _nextUpdateTime = 0f;

            RefreshDisplayedCue(true);
        }

        public void ClearCues()
        {
            _cueStarts = null;
            _cueEnds = null;
            _cueTexts = null;
            _cueCount = 0;
            _cueLang = "";
            _hintIndex = -1;
            HideOverlay();
        }

        // ---- Internals ----

        private void ApplyFontSize()
        {
            Transform target = subtitleBackground != null
                ? subtitleBackground.transform
                : (subtitleText != null ? subtitleText.transform : null);
            if (target == null) return;

            if (!_baseScaleCaptured)
            {
                _baseOverlayScale = target.localScale;
                _baseScaleCaptured = true;
            }

            float size = 34f;
            if (fontSizePresets != null && _fontSizeIndex >= 0 && _fontSizeIndex < fontSizePresets.Length && fontSizePresets[_fontSizeIndex] > 1f)
            {
                size = fontSizePresets[_fontSizeIndex];
            }
            else if (_fontSizeIndex == 0)
            {
                size = 24f;
            }
            else if (_fontSizeIndex == 2)
            {
                size = 46f;
            }

            // TMP_Text.fontSize is not exposed to Udon; scale the SDF overlay transform cleanly instead.
            float scale = Mathf.Clamp(size / 34f, 0.65f, 1.45f);
            target.localScale = new Vector3(
                _baseOverlayScale.x * scale,
                _baseOverlayScale.y * scale,
                _baseOverlayScale.z);
        }

        private void HideOverlay()
        {
            _displayedCueIndex = -1;
            _lastDisplayedText = "";
            if (subtitleText != null)
            {
                subtitleText.text = "";
            }
            if (subtitleBackground != null)
            {
                subtitleBackground.SetActive(false);
            }
        }

        private void RefreshDisplayedCue(bool forceRefresh)
        {
            if (!_subtitlesEnabled || _cueCount <= 0 || core == null || _cueStarts == null || _cueEnds == null || _cueTexts == null)
            {
                if (_displayedCueIndex != -1 || !string.IsNullOrEmpty(_lastDisplayedText) || forceRefresh)
                {
                    HideOverlay();
                }
                return;
            }

            float adjustedTime = core.GetCurrentTime() + _syncOffsetSeconds;
            int idx = VRVideoRules.FindSubtitleCueIndex(_cueStarts, _cueEnds, _cueCount, adjustedTime, _hintIndex);
            if (idx >= 0)
            {
                _hintIndex = idx;
            }

            if (_karaokeMode)
            {
                float firstCueStart = _cueStarts.Length > 0 ? _cueStarts[0] : 0f;
                string formatted = VRVideoRules.FormatKaraokeThreeLineText(_cueTexts, _cueCount, idx, adjustedTime, firstCueStart);
                if (!forceRefresh && idx == _displayedCueIndex && formatted == _lastDisplayedText)
                {
                    return;
                }

                _displayedCueIndex = idx;
                _lastDisplayedText = formatted;
                if (!string.IsNullOrEmpty(formatted))
                {
                    if (subtitleText != null)
                    {
                        subtitleText.text = formatted;
                    }
                    if (subtitleBackground != null)
                    {
                        subtitleBackground.SetActive(true);
                    }
                }
                else
                {
                    if (subtitleText != null)
                    {
                        subtitleText.text = "";
                    }
                    if (subtitleBackground != null)
                    {
                        subtitleBackground.SetActive(false);
                    }
                }
                return;
            }

            if (!forceRefresh && idx == _displayedCueIndex)
            {
                return;
            }

            _displayedCueIndex = idx;
            if (idx >= 0 && idx < _cueTexts.Length && !string.IsNullOrEmpty(_cueTexts[idx]))
            {
                _lastDisplayedText = _cueTexts[idx];
                if (subtitleText != null)
                {
                    subtitleText.text = _cueTexts[idx];
                }
                if (subtitleBackground != null)
                {
                    subtitleBackground.SetActive(true);
                }
            }
            else
            {
                _lastDisplayedText = "";
                if (subtitleText != null)
                {
                    subtitleText.text = "";
                }
                if (subtitleBackground != null)
                {
                    subtitleBackground.SetActive(false);
                }
            }
        }
    }
}
