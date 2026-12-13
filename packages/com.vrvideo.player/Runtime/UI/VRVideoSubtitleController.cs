using TMPro;
using UdonSharp;
using UnityEngine;

namespace VRVideo
{
    /// <summary>
    /// Local per-player subtitle overlay controller (SRT/VTT cues fetched via VRVideoRemoteClient).
    /// Syncs every 0.15s against VRVideoPlayerCore.GetCurrentTime() using O(1) hint + O(log N)
    /// binary search in VRVideoRules.FindSubtitleCueIndex for minimal Quest CPU overhead.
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

        [Header("Local Defaults")]
        public bool defaultSubtitlesEnabled = false;
        public float[] fontSizePresets;

        private bool _subtitlesEnabled = false;
        private int _fontSizeIndex = 1; // 0 = S, 1 = M, 2 = L
        private float[] _cueStarts;
        private float[] _cueEnds;
        private string[] _cueTexts;
        private int _cueCount = 0;
        private string _cueLang = "";
        private int _hintIndex = -1;
        private int _displayedCueIndex = -2;
        private float _nextUpdateTime = 0f;
        private Vector3 _baseOverlayScale = Vector3.one;
        private bool _baseScaleCaptured = false;

        private void Start()
        {
            _subtitlesEnabled = defaultSubtitlesEnabled;
            ApplyFontSize();
            HideOverlay();

            if (_subtitlesEnabled)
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
            if (Time.time < _nextUpdateTime) return;
            _nextUpdateTime = Time.time + SUBTITLE_UPDATE_INTERVAL;
            RefreshDisplayedCue(false);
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
                if (_displayedCueIndex != -1 || forceRefresh)
                {
                    HideOverlay();
                }
                return;
            }

            float currentTime = core.GetCurrentTime();
            int idx = VRVideoRules.FindSubtitleCueIndex(_cueStarts, _cueEnds, _cueCount, currentTime, _hintIndex);
            if (idx >= 0)
            {
                _hintIndex = idx;
            }

            if (!forceRefresh && idx == _displayedCueIndex)
            {
                return;
            }

            _displayedCueIndex = idx;
            if (idx >= 0 && idx < _cueTexts.Length && !string.IsNullOrEmpty(_cueTexts[idx]))
            {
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
