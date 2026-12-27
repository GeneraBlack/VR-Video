using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Zero-code lobby/bar Now Playing &amp; Event Ticker wall board (v2.22.0).
    /// Subscribes to VRVideoPlayerCore.creatorEventListeners[] (and/or uiListeners[])
    /// with zero per-frame Update cost and zero network overhead.
    /// Displays live active track title, playback/media badge, Next Up queue track,
    /// Event Title, and Event Ticker, plus live brand accent tinting.
    /// </summary>
    [AddComponentMenu("VR-Video/UI/VRVideo Now Playing Board")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoNowPlayingBoard : UdonSharpBehaviour
    {
        [Header("Connected Core & Theme")]
        public VRVideoPlayerCore core;
        public VRVideoVenueThemeDriver themeDriver;

        [Header("TMP Text Display Fields")]
        public TMP_Text trackTitleText;
        public TMP_Text trackStatusText;
        public TMP_Text nextUpText;
        public TMP_Text eventTitleText;
        public TMP_Text eventTickerText;

        [Header("Optional Legacy UI Text Fallbacks")]
        public Text legacyTrackTitleText;
        public Text legacyStatusText;

        [Header("Status Indicators & Brand Trim")]
        public GameObject liveBadgeObject;
        public Renderer[] accentRenderers;
        public string idleHeadline = "Standby - Ready for Next Track";

        private MaterialPropertyBlock _mpb;
        private bool _mpbInitialized = false;
        private int _propColor;
        private int _propEmissionColor;

        private void Start()
        {
            RefreshBoard();
        }

        // ---- Creator Event-API & UI Listener Callbacks ----

        public void OnVRVideoTrackStarted()
        {
            RefreshBoard();
        }

        public void OnVRVideoPlaybackStateChanged()
        {
            RefreshBoard();
        }

        public void OnVRVideoAudioModeChanged()
        {
            RefreshBoard();
        }

        public void OnVRVideoVenueThemeChanged()
        {
            RefreshBoard();
        }

        public void OnVRVideoStateChanged()
        {
            RefreshBoard();
        }

        public void RefreshBoard()
        {
            bool isPlaying = core != null && core.IsPlaying();
            bool isPaused = core != null && core.IsPaused();
            int mediaType = core != null ? core.GetActiveMediaType() : VRVideoRules.MEDIA_VIDEO;
            bool isLive = isPlaying && mediaType == VRVideoRules.MEDIA_LIVE;

            string activeTitle = core != null ? core.GetActiveTrackTitle() : "";
            string displayTitle = !string.IsNullOrEmpty(activeTitle)
                ? activeTitle
                : (idleHeadline != null ? idleHeadline : "Standby");

            string statusLabel;
            if (isLive)
            {
                statusLabel = "LIVE STREAM";
            }
            else if (isPlaying && mediaType == VRVideoRules.MEDIA_AUDIO)
            {
                statusLabel = "NOW PLAYING - AUDIO";
            }
            else if (isPlaying)
            {
                statusLabel = "NOW PLAYING";
            }
            else if (isPaused && !string.IsNullOrEmpty(activeTitle))
            {
                statusLabel = "PAUSED";
            }
            else
            {
                statusLabel = "STANDBY";
            }

            string nextTitle = core != null ? core.GetNextQueueTrackTitle() : "";
            string nextLabel = !string.IsNullOrEmpty(nextTitle) ? ("Next: " + nextTitle) : "Queue Empty";

            string evTitle = "";
            string evTicker = "";
            if (themeDriver != null)
            {
                evTitle = themeDriver.GetActiveEventTitle();
                evTicker = themeDriver.GetActiveEventTicker();
            }
            else if (core != null)
            {
                evTitle = core.GetEventTitle();
                evTicker = core.GetEventTicker();
            }

            if (trackTitleText != null)
            {
                trackTitleText.text = displayTitle;
            }
            if (legacyTrackTitleText != null)
            {
                legacyTrackTitleText.text = displayTitle;
            }
            if (trackStatusText != null)
            {
                trackStatusText.text = statusLabel;
            }
            if (legacyStatusText != null)
            {
                legacyStatusText.text = statusLabel;
            }
            if (nextUpText != null)
            {
                nextUpText.text = nextLabel;
            }
            if (eventTitleText != null)
            {
                eventTitleText.text = evTitle;
            }
            if (eventTickerText != null)
            {
                eventTickerText.text = evTicker;
            }
            if (liveBadgeObject != null)
            {
                liveBadgeObject.SetActive(isPlaying);
            }

            ApplyAccentColors();
        }

        private void ApplyAccentColors()
        {
            if (accentRenderers == null || accentRenderers.Length == 0 || themeDriver == null)
            {
                return;
            }

            if (!_mpbInitialized)
            {
                _mpb = new MaterialPropertyBlock();
                _propColor = VRCShader.PropertyToID("_Color");
                _propEmissionColor = VRCShader.PropertyToID("_EmissionColor");
                _mpbInitialized = true;
            }

            Color colA = themeDriver.GetActiveColorA();
            Color emission = new Color(colA.r * 1.35f, colA.g * 1.35f, colA.b * 1.35f, 1.0f);
            for (int i = 0; i < accentRenderers.Length; i++)
            {
                Renderer r = accentRenderers[i];
                if (r == null) continue;

                r.GetPropertyBlock(_mpb);
                _mpb.SetColor(_propColor, colA);
                _mpb.SetColor(_propEmissionColor, emission);
                r.SetPropertyBlock(_mpb);
            }
        }
    }
}
