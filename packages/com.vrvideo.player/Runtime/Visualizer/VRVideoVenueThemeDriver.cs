using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest-safe live room branding atlas and venue theme router (v2.13.5).
    /// Subscribes to VRVideoPlayerCore.creatorEventListeners[] (zero network overhead)
    /// to route the 2048x2048 Logo/Poster/Banner atlas, dual brand colors, event title/ticker,
    /// and 6 venue modes (Club, Bar, Cinema, Karaoke, Panel, Expo) onto world signage,
    /// neon trim renderers, venue-mode props, Club Lightshow, and Ambilight.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoVenueThemeDriver : UdonSharpBehaviour
    {
        private const int TICKER_SCROLL_THRESHOLD = 34;
        private const int TICKER_WINDOW_CHARS = 34;
        private const float TICKER_STEP_INTERVAL = 0.22f;

        [Header("Connected Subsystems")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;
        public VRVideoClubLightshowDriver lightshowDriver;
        public VRVideoAmbilightDriver ambilightDriver;
        public VRVideoScreenManager screenManager;

        [Header("Atlas Branding Signage Renderers (VRVideo/BrandingSurface)")]
        public Renderer[] logoRenderers;
        public Renderer[] posterRenderers;
        public Renderer[] bannerRenderers;

        [Header("Fallback Branding Textures")]
        public Texture defaultLogoTexture;
        public Texture defaultPosterTexture;
        public Texture defaultBannerTexture;

        [Header("Brand Color Neon Trim Renderers")]
        public Renderer[] neonColorARenderers;
        public Renderer[] neonColorBRenderers;

        [Header("Event Title & Live Ticker UI")]
        public Text[] eventTitleTexts;
        public Text[] eventTickerTexts;
        public Text statusSummaryText;

        [Header("Default Venue Theme")]
        public Color defaultColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        public Color defaultColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
        public string defaultEventTitle = "VR-Video v2.13.5 Live Showcase";
        public string defaultEventTicker = "Scan Web Remote QR to upload Logo, Poster, Banner, Colors & Venue Mode live in 60s!";

        [Header("Lighting Synchronization")]
        public bool syncLightshowColors = true;
        public bool syncLightshowPreset = true;

        [Header("Venue Mode Prop Groups")]
        public GameObject[] clubModeObjects;
        public GameObject[] barModeObjects;
        public GameObject[] cinemaModeObjects;
        public GameObject[] karaokeModeObjects;
        public GameObject[] panelModeObjects;
        public GameObject[] expoModeObjects;

        // ---- Internal State ----
        private MaterialPropertyBlock _mpb;
        private bool _initialized = false;

        private int _propMainTex;
        private int _propAtlasTex;
        private int _propHasAtlasTex;
        private int _propAtlasST;
        private int _propVrvColorA;
        private int _propVrvColorB;
        private int _propColor;
        private int _propEmissionColor;
        private int _propSecondaryColor;

        private bool _localDemoActive = false;
        private int _localDemoVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;

        private int _activeVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
        private Color _activeColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        private Color _activeColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
        private string _activeTitle = "";
        private string _activeTicker = "";

        private string _builtTickerSource = "";
        private string[] _tickerFrames = new string[0];
        private int _tickerFrameCount = 0;
        private int _tickerFrameIndex = 0;
        private float _nextTickerStepTime = 0f;
        private bool _tickerScrollActive = false;

        private void Start()
        {
            EnsureInitialized();
            ApplyThemeAndBranding(false);
        }

        private void Update()
        {
            if (!_tickerScrollActive || _tickerFrameCount <= 0)
            {
                return;
            }

            float now = Time.time;
            if (now < _nextTickerStepTime)
            {
                return;
            }

            _nextTickerStepTime = now + TICKER_STEP_INTERVAL;
            _tickerFrameIndex = (_tickerFrameIndex + 1) % _tickerFrameCount;
            PushTickerText(_tickerFrames[_tickerFrameIndex]);
        }

        // ---- Creator Event-API Callbacks (Invoked by VRVideoPlayerCore) ----

        public void OnVRVideoIdleBrandingUpdated()
        {
            ApplyThemeAndBranding(false);
        }

        public void OnVRVideoVenueThemeChanged()
        {
            _localDemoActive = false;
            ApplyThemeAndBranding(true);
        }

        public void RefreshVenueTheme()
        {
            ApplyThemeAndBranding(false);
        }

        // ---- Local Per-Player Demo Overrides (Zero Network Traffic) ----

        public void SetLocalDemoVenueClub()
        {
            ActivateLocalDemoVenue(VRVideoRules.VENUE_MODE_CLUB);
        }

        public void SetLocalDemoVenueBar()
        {
            ActivateLocalDemoVenue(VRVideoRules.VENUE_MODE_BAR);
        }

        public void SetLocalDemoVenueCinema()
        {
            ActivateLocalDemoVenue(VRVideoRules.VENUE_MODE_CINEMA);
        }

        public void SetLocalDemoVenueKaraoke()
        {
            ActivateLocalDemoVenue(VRVideoRules.VENUE_MODE_KARAOKE);
        }

        public void SetLocalDemoVenuePanel()
        {
            ActivateLocalDemoVenue(VRVideoRules.VENUE_MODE_PANEL);
        }

        public void SetLocalDemoVenueExpo()
        {
            ActivateLocalDemoVenue(VRVideoRules.VENUE_MODE_EXPO);
        }

        public void CycleLocalDemoVenue()
        {
            EnsureInitialized();
            int baseMode = _localDemoActive ? _localDemoVenueMode : _activeVenueMode;
            int nextMode = (VRVideoRules.ClampVenueMode(baseMode) + 1) % VRVideoRules.VENUE_MODE_COUNT;
            if (nextMode == VRVideoRules.VENUE_MODE_DEFAULT)
            {
                ResetLocalDemoTheme();
                return;
            }
            ActivateLocalDemoVenue(nextMode);
        }

        public void ResetLocalDemoTheme()
        {
            EnsureInitialized();
            _localDemoActive = false;
            _localDemoVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
            ApplyThemeAndBranding(true);
        }

        // ---- Public Read-Only Getters ----

        public int GetActiveVenueMode()
        {
            return _activeVenueMode;
        }

        public Color GetActiveColorA()
        {
            return _activeColorA;
        }

        public Color GetActiveColorB()
        {
            return _activeColorB;
        }

        public string GetActiveEventTitle()
        {
            return _activeTitle != null ? _activeTitle : "";
        }

        public string GetActiveEventTicker()
        {
            return _activeTicker != null ? _activeTicker : "";
        }

        public bool IsLocalDemoActive()
        {
            return _localDemoActive;
        }

        // ---- Internal Implementation ----

        private void ActivateLocalDemoVenue(int venueMode)
        {
            EnsureInitialized();
            _localDemoActive = true;
            _localDemoVenueMode = VRVideoRules.ClampVenueMode(venueMode);
            ApplyThemeAndBranding(false);
        }

        private void EnsureInitialized()
        {
            if (_initialized)
            {
                return;
            }

            _mpb = new MaterialPropertyBlock();
            _propMainTex = VRCShader.PropertyToID("_MainTex");
            _propAtlasTex = VRCShader.PropertyToID("_VRV_AtlasTex");
            _propHasAtlasTex = VRCShader.PropertyToID("_VRV_HasAtlasTex");
            _propAtlasST = VRCShader.PropertyToID("_VRV_AtlasST");
            _propVrvColorA = VRCShader.PropertyToID("_VRV_ColorA");
            _propVrvColorB = VRCShader.PropertyToID("_VRV_ColorB");
            _propColor = VRCShader.PropertyToID("_Color");
            _propEmissionColor = VRCShader.PropertyToID("_EmissionColor");
            _propSecondaryColor = VRCShader.PropertyToID("_SecondaryColor");
            _initialized = true;
        }

        private void ApplyThemeAndBranding(bool allowLightshowPresetSync)
        {
            EnsureInitialized();

            int brandingMode = core != null ? core.GetRoomBrandingMode() : VRVideoRules.BRANDING_GLOBAL;
            int layout = core != null
                ? core.GetRoomBrandingLayout()
                : (remoteClient != null && brandingMode != VRVideoRules.BRANDING_NONE
                    ? remoteClient.remoteIdleBrandingLayout
                    : VRVideoRules.BRANDING_LAYOUT_SINGLE);

            Texture liveTex = null;
            if (brandingMode != VRVideoRules.BRANDING_NONE)
            {
                if (core != null)
                {
                    liveTex = core.GetCurrentIdleBrandingTexture();
                }
                else if (remoteClient != null)
                {
                    liveTex = remoteClient.GetCurrentIdleBrandingTexture();
                }
            }

            int venueMode = _localDemoActive
                ? VRVideoRules.ClampVenueMode(_localDemoVenueMode)
                : (core != null
                    ? core.GetVenueMode()
                    : (remoteClient != null ? VRVideoRules.ClampVenueMode(remoteClient.remoteDefaultVenueMode) : VRVideoRules.VENUE_MODE_DEFAULT));

            Color colA = defaultColorA;
            Color colB = defaultColorB;
            if (_localDemoActive)
            {
                ResolveDemoPalette(venueMode, out colA, out colB);
            }
            else if (core != null || remoteClient != null)
            {
                float r;
                float g;
                float b;
                string hexA = core != null ? core.GetBrandColorAHex() : remoteClient.remoteDefaultBrandColorA;
                string hexB = core != null ? core.GetBrandColorBHex() : remoteClient.remoteDefaultBrandColorB;
                if (VRVideoRules.TryParseHexColor6(hexA, out r, out g, out b))
                {
                    colA = new Color(r, g, b, 1.0f);
                }
                if (VRVideoRules.TryParseHexColor6(hexB, out r, out g, out b))
                {
                    colB = new Color(r, g, b, 1.0f);
                }
            }

            string syncedTitle = "";
            string syncedTicker = "";
            if (!_localDemoActive)
            {
                if (core != null)
                {
                    syncedTitle = core.GetEventTitle();
                    syncedTicker = core.GetEventTicker();
                }
                else if (remoteClient != null)
                {
                    syncedTitle = remoteClient.remoteDefaultEventTitle != null ? remoteClient.remoteDefaultEventTitle : "";
                    syncedTicker = remoteClient.remoteDefaultEventTicker != null ? remoteClient.remoteDefaultEventTicker : "";
                }
            }

            string title;
            if (!string.IsNullOrEmpty(syncedTitle))
            {
                title = syncedTitle;
            }
            else if (_localDemoActive && venueMode != VRVideoRules.VENUE_MODE_DEFAULT)
            {
                title = "Demo Venue: " + VRVideoRules.GetVenueModeLabel(venueMode);
            }
            else
            {
                title = defaultEventTitle != null ? defaultEventTitle : "";
            }

            string ticker = !string.IsNullOrEmpty(syncedTicker)
                ? syncedTicker
                : (defaultEventTicker != null ? defaultEventTicker : "");

            _activeVenueMode = venueMode;
            _activeColorA = colA;
            _activeColorB = colB;
            _activeTitle = title;
            _activeTicker = ticker;

            ApplySlotRenderers(logoRenderers, liveTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, defaultLogoTexture, colA, colB);
            ApplySlotRenderers(posterRenderers, liveTex, layout, VRVideoRules.BRANDING_SLOT_POSTER, defaultPosterTexture, colA, colB);
            ApplySlotRenderers(bannerRenderers, liveTex, layout, VRVideoRules.BRANDING_SLOT_BANNER, defaultBannerTexture, colA, colB);

            ApplyNeonColorRenderers(neonColorARenderers, colA);
            ApplyNeonColorRenderers(neonColorBRenderers, colB);

            SetObjectsActive(clubModeObjects, venueMode == VRVideoRules.VENUE_MODE_CLUB);
            SetObjectsActive(barModeObjects, venueMode == VRVideoRules.VENUE_MODE_BAR);
            SetObjectsActive(cinemaModeObjects, venueMode == VRVideoRules.VENUE_MODE_CINEMA);
            SetObjectsActive(karaokeModeObjects, venueMode == VRVideoRules.VENUE_MODE_KARAOKE);
            SetObjectsActive(panelModeObjects, venueMode == VRVideoRules.VENUE_MODE_PANEL);
            SetObjectsActive(expoModeObjects, venueMode == VRVideoRules.VENUE_MODE_EXPO);

            if (screenManager != null)
            {
                screenManager.ambilightAccentColor = colA;
            }

            if (ambilightDriver != null && ambilightDriver.ambilightRenderers != null)
            {
                for (int i = 0; i < ambilightDriver.ambilightRenderers.Length; i++)
                {
                    Renderer ar = ambilightDriver.ambilightRenderers[i];
                    if (ar == null) continue;
                    ar.GetPropertyBlock(_mpb);
                    _mpb.SetColor(_propSecondaryColor, colB);
                    ar.SetPropertyBlock(_mpb);
                }
            }

            if (lightshowDriver != null)
            {
                if (syncLightshowColors)
                {
                    lightshowDriver.colorA = colA;
                    lightshowDriver.colorB = colB;
                    lightshowDriver.SetShowColors(colA, colB);
                    lightshowDriver.RefreshLighting();
                }

                if (syncLightshowPreset && allowLightshowPresetSync && !_localDemoActive &&
                    (core == null || Networking.IsOwner(core.gameObject)))
                {
                    int targetPreset = VRVideoRules.MapVenueModeToLightshowPreset(venueMode);
                    if (lightshowDriver.GetPreset() != targetPreset)
                    {
                        ApplyLightshowPreset(targetPreset);
                    }
                }
            }

            PushTitleText(title);
            ConfigureTicker(ticker);
            UpdateStatusSummary(venueMode, layout);
        }

        private void ResolveDemoPalette(int venueMode, out Color colA, out Color colB)
        {
            if (venueMode == VRVideoRules.VENUE_MODE_CLUB)
            {
                colA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
                colB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
                return;
            }
            if (venueMode == VRVideoRules.VENUE_MODE_BAR)
            {
                colA = new Color(0.96f, 0.62f, 0.04f, 1.0f);
                colB = new Color(0.08f, 0.72f, 0.65f, 1.0f);
                return;
            }
            if (venueMode == VRVideoRules.VENUE_MODE_CINEMA)
            {
                colA = new Color(0.88f, 0.11f, 0.28f, 1.0f);
                colB = new Color(0.96f, 0.62f, 0.04f, 1.0f);
                return;
            }
            if (venueMode == VRVideoRules.VENUE_MODE_KARAOKE)
            {
                colA = new Color(0.66f, 0.33f, 0.97f, 1.0f);
                colB = new Color(0.93f, 0.28f, 0.60f, 1.0f);
                return;
            }
            if (venueMode == VRVideoRules.VENUE_MODE_PANEL)
            {
                colA = new Color(0.22f, 0.74f, 0.97f, 1.0f);
                colB = new Color(0.58f, 0.64f, 0.72f, 1.0f);
                return;
            }
            if (venueMode == VRVideoRules.VENUE_MODE_EXPO)
            {
                colA = new Color(0.06f, 0.73f, 0.51f, 1.0f);
                colB = new Color(0.02f, 0.71f, 0.83f, 1.0f);
                return;
            }

            colA = defaultColorA;
            colB = defaultColorB;
        }

        private void ApplyLightshowPreset(int preset)
        {
            if (lightshowDriver == null) return;
            if (preset == VRVideoRules.LIGHTSHOW_RAVE) lightshowDriver.SetPresetRave();
            else if (preset == VRVideoRules.LIGHTSHOW_LASER) lightshowDriver.SetPresetLaser();
            else if (preset == VRVideoRules.LIGHTSHOW_CHILL) lightshowDriver.SetPresetChill();
            else if (preset == VRVideoRules.LIGHTSHOW_STROBE) lightshowDriver.SetPresetStrobe();
            else if (preset == VRVideoRules.LIGHTSHOW_OFF) lightshowDriver.SetPresetOff();
            else lightshowDriver.SetPresetAuto();
        }

        private void ApplySlotRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            int slot,
            Texture fallbackTex,
            Color colA,
            Color colB)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, slot, out sx, out sy, out ox, out oy);
            Vector4 st = new Vector4(sx, sy, ox, oy);
            bool hasAtlas = liveTex != null;

            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;

                r.GetPropertyBlock(_mpb);
                if (hasAtlas)
                {
                    _mpb.SetTexture(_propAtlasTex, liveTex);
                    _mpb.SetFloat(_propHasAtlasTex, 1.0f);
                }
                else
                {
                    _mpb.SetFloat(_propHasAtlasTex, 0.0f);
                }

                if (fallbackTex != null)
                {
                    _mpb.SetTexture(_propMainTex, fallbackTex);
                }

                _mpb.SetVector(_propAtlasST, st);
                _mpb.SetColor(_propVrvColorA, colA);
                _mpb.SetColor(_propVrvColorB, colB);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyNeonColorRenderers(Renderer[] renderers, Color color)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            Color emission = new Color(color.r * 1.4f, color.g * 1.4f, color.b * 1.4f, 1.0f);
            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;

                r.GetPropertyBlock(_mpb);
                _mpb.SetColor(_propColor, color);
                _mpb.SetColor(_propEmissionColor, emission);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void SetObjectsActive(GameObject[] objects, bool active)
        {
            if (objects == null) return;
            for (int i = 0; i < objects.Length; i++)
            {
                if (objects[i] != null && objects[i].activeSelf != active)
                {
                    objects[i].SetActive(active);
                }
            }
        }

        private void PushTitleText(string title)
        {
            if (eventTitleTexts == null) return;
            for (int i = 0; i < eventTitleTexts.Length; i++)
            {
                if (eventTitleTexts[i] != null)
                {
                    eventTitleTexts[i].text = title;
                }
            }
        }

        private void PushTickerText(string tickerText)
        {
            if (eventTickerTexts == null) return;
            for (int i = 0; i < eventTickerTexts.Length; i++)
            {
                if (eventTickerTexts[i] != null)
                {
                    eventTickerTexts[i].text = tickerText;
                }
            }
        }

        private void ConfigureTicker(string ticker)
        {
            string safe = ticker != null ? ticker : "";
            if (safe.Length <= TICKER_SCROLL_THRESHOLD)
            {
                _tickerScrollActive = false;
                _builtTickerSource = safe;
                _tickerFrameCount = 0;
                _tickerFrameIndex = 0;
                PushTickerText(safe);
                return;
            }

            if (safe != _builtTickerSource || _tickerFrameCount <= 0)
            {
                _builtTickerSource = safe;
                string padded = safe + "   *   ";
                int frameCount = padded.Length;
                string doubled = padded + padded;
                string[] frames = new string[frameCount];
                for (int i = 0; i < frameCount; i++)
                {
                    frames[i] = doubled.Substring(i, TICKER_WINDOW_CHARS);
                }
                _tickerFrames = frames;
                _tickerFrameCount = frameCount;
                _tickerFrameIndex = 0;
            }

            _tickerScrollActive = true;
            _nextTickerStepTime = Time.time + TICKER_STEP_INTERVAL;
            PushTickerText(_tickerFrames[_tickerFrameIndex]);
        }

        private void UpdateStatusSummary(int venueMode, int layout)
        {
            if (statusSummaryText == null)
            {
                return;
            }

            string layoutLabel = layout == VRVideoRules.BRANDING_LAYOUT_ATLAS_2048 ? "Atlas 2048" : "Single";
            string demoTag = _localDemoActive ? " [Local Demo]" : "";
            statusSummaryText.text = "Venue: " + VRVideoRules.GetVenueModeLabel(venueMode) + " | " + layoutLabel + demoTag;
        }
    }
}
