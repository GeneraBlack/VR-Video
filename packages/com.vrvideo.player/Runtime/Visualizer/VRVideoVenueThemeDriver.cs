using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest-safe live room branding atlas, spatial showcase &amp; venue theme router (v2.22.0).
    /// Subscribes to VRVideoPlayerCore.creatorEventListeners[] (zero network overhead)
    /// to route the 2048x2048 Logo/Poster/Banner atlas (opaque JPEG or transparent RGBA PNG),
    /// tri-tone brand colors (A, B, Surface), event title/ticker, 5 signage FX modes,
    /// 3 frame styles, 4-slide GPU carousel, Atmosphere dimmer/fog, 8 named custom scene layers,
    /// Brand-Drop logo particle cannons, spatial props (Cutout, Holo3D, PhotoWall, LED Ticker,
    /// Cloth Flags, Club Gobo, World Skin, Merch, Staff Wristband), and auto-fade Spawn Welcome Toast.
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
        public Color defaultSurfaceColor = new Color(0.05f, 0.06f, 0.11f, 1.0f);
        public string defaultEventTitle = "VR-Video v2.22.0 Live Showcase";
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

        [Header("v2.22.0 Spatial Branding Renderers")]
        public Renderer[] cutoutLogoRenderers;
        public Renderer[] holoLogoRenderers;
        public Transform[] holoLogoTransforms;
        public float holoRotateSpeed = 28.0f;
        public Renderer[] photoWallRenderers;
        public Renderer[] ledTickerRenderers;
        public Renderer[] clothFlagRenderers;
        public Renderer[] goboRenderers;
        public Transform[] goboTransforms;
        public float goboRotateSpeed = 20.0f;
        public bool defaultGoboEnabled = true;
        public bool defaultGoboRotate = true;

        [Header("v2.22.0 World Skin & Live Merch Hooks")]
        public Renderer[] worldSkinRenderers;
        public Renderer[] merchLogoRenderers;
        public Renderer[] merchAccentRenderers;
        public VRVideoStaffWristbandTracker staffWristbandTracker;

        [Header("v2.22.0 Brand-Drop Particle Cannons")]
        public ParticleSystem[] brandDropParticles;
        public Renderer[] brandDropRenderers;
        public int brandDropBurstCount = 48;

        [Header("v2.22.0 Atmosphere & Lighting")]
        public Light[] roomLights;
        public VRVideoCinemaLightingHook cinemaLightingHook;
        public bool syncFogAtmosphere = false;
        public float maxFogDensity = 0.045f;

        [Header("v2.22.0 8 Named Custom Scene Layers")]
        public string[] customLayerNames = new string[8];
        public GameObject[] customLayerRoots = new GameObject[8];
        public bool[] customLayerDefaults = new bool[8];

        [Header("v2.22.0 Spawn Welcome Toast Overlay")]
        public GameObject welcomeToastRoot;
        public CanvasGroup welcomeToastCanvasGroup;
        public float welcomeToastDuration = 5.0f;
        public bool showWelcomeOnJoin = true;

        [Header("v2.23.0 Smooth Transition Tuning")]
        [Tooltip("Default transition duration in seconds when colors, lights, neon, or fog change live.")]
        public float defaultThemeFadeSeconds = 0.85f;

        // ---- Internal State ----
        private MaterialPropertyBlock _mpb;
        private bool _initialized = false;

        private int _propMainTex;
        private int _propAtlasTex;
        private int _propHasAtlasTex;
        private int _propAtlasST;
        private int _propVrvColorA;
        private int _propVrvColorB;
        private int _propVrvSurfaceColor;
        private int _propVrvSurfaceAspect;
        private int _propVrvSlotAspect;
        private int _propVrvFitMode;
        private int _propVrvEffectMode;
        private int _propVrvFrameStyle;
        private int _propVrvNeonIntensity;
        private int _propVrvCarouselSlides;
        private int _propVrvCarouselInterval;
        private int _propVrvLogoTransparent;
        private int _propVrvGoboEnabled;
        private int _propVrvGoboRotate;
        private int _propVrvTileCount;
        private int _propVrvDropKind;
        private int _propVrvRoomBrightness;
        private int _propVrvPinEdge;
        private int _propColor;
        private int _propEmissionColor;
        private int _propSecondaryColor;

        private bool _localDemoActive = false;
        private int _localDemoVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;

        private int _activeVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
        private Color _activeColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        private Color _activeColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
        private Color _activeSurfaceColor = new Color(0.05f, 0.06f, 0.11f, 1.0f);
        private string _activeTitle = "";
        private string _activeTicker = "";

        private int _activeSignageEffect = VRVideoRules.SIGNAGE_FX_STATIC;
        private int _activeFrameStyle = VRVideoRules.FRAME_STYLE_NEON;
        private bool _activeLogoTransparent = false;
        private float _activeRoomBrightness = 1.0f;
        private float _activeNeonIntensity = 1.0f;
        private bool _activeGoboEnabled = false;
        private bool _activeGoboRotate = false;
        private int _activeCarouselSlides = 1;
        private float _activeCarouselInterval = 15.0f;
        private int _activeBrandDropKind = VRVideoRules.BRAND_DROP_CONFETTI;
        private int _activePhotoWallTileCount = 3;
        private bool _activeWelcomeEnabled = false;
        private int _activeLogoFit = VRVideoRules.FIT_MODE_CONTAIN;
        private int _activePosterFit = VRVideoRules.FIT_MODE_CONTAIN;
        private int _activeBannerFit = VRVideoRules.FIT_MODE_CONTAIN;

        private Texture _lastLiveTexture;
        private int _lastLiveLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;

        private float[] _baseRoomLightIntensities;
        private bool _capturedRoomLights = false;
        private float _baseCinemaIdleIntensity = 1.0f;
        private bool _capturedCinemaBase = false;
        private bool _capturedFogBaseline = false;
        private bool _baseFogEnabled = false;
        private Color _baseFogColor = Color.black;
        private float _baseFogDensity = 0.01f;

        private bool _hasAppliedThemeOnce = false;
        private bool _themeTransitionActive = false;
        private float _themeTransitionSeconds = 0.85f;
        private float _nextThemeLerpWriteTime = 0f;
        private Color _targetColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        private Color _targetColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
        private Color _targetSurfaceColor = new Color(0.05f, 0.06f, 0.11f, 1.0f);
        private float _targetRoomBrightness = 1.0f;
        private float _targetNeonIntensity = 1.0f;
        private bool _currentFogEnabled = false;
        private Color _currentFogColor = Color.black;
        private float _currentFogDensity = 0.01f;
        private bool _targetFogEnabled = false;
        private Color _targetFogColor = Color.black;
        private float _targetFogDensity = 0.01f;

        private bool _holoAnimActive = false;
        private bool _goboAnimActive = false;
        private bool _welcomeToastActive = false;
        private bool _welcomeShownOnce = false;
        private float _welcomeToastStartTime = 0f;

        private string _builtTickerSource = "";
        private string[] _tickerFrames = new string[0];
        private int _tickerFrameCount = 0;
        private int _tickerFrameIndex = 0;
        private float _nextTickerStepTime = 0f;
        private bool _tickerScrollActive = false;

        private void Start()
        {
            EnsureInitialized();
            if (welcomeToastRoot != null)
            {
                welcomeToastRoot.SetActive(false);
            }
            ApplyThemeAndBranding(false);
        }

        private void Update()
        {
            // Fast-exit when no ticker, holo, gobo, welcome toast, or smooth theme transition is active (0 idle CPU cost!)
            if (!_tickerScrollActive && !_holoAnimActive && !_goboAnimActive && !_welcomeToastActive && !_themeTransitionActive)
            {
                return;
            }

            float dt = Time.deltaTime;
            float now = Time.time;

            if (_themeTransitionActive)
            {
                StepThemeTransition(dt, now);
            }

            if (_tickerScrollActive && _tickerFrameCount > 0 && now >= _nextTickerStepTime)
            {
                _nextTickerStepTime = now + TICKER_STEP_INTERVAL;
                _tickerFrameIndex = (_tickerFrameIndex + 1) % _tickerFrameCount;
                PushTickerText(_tickerFrames[_tickerFrameIndex]);
            }

            if (_holoAnimActive && holoLogoTransforms != null)
            {
                float yawStep = holoRotateSpeed * dt;
                for (int i = 0; i < holoLogoTransforms.Length; i++)
                {
                    Transform tf = holoLogoTransforms[i];
                    if (tf != null && tf.gameObject.activeInHierarchy)
                    {
                        tf.Rotate(0.0f, yawStep, 0.0f, Space.Self);
                    }
                }
            }

            if (_goboAnimActive && goboTransforms != null)
            {
                float rotStep = goboRotateSpeed * dt;
                for (int i = 0; i < goboTransforms.Length; i++)
                {
                    Transform tf = goboTransforms[i];
                    if (tf != null && tf.gameObject.activeInHierarchy)
                    {
                        tf.Rotate(0.0f, rotStep, 0.0f, Space.Self);
                    }
                }
            }

            if (_welcomeToastActive)
            {
                float duration = welcomeToastDuration > 1.0f ? welcomeToastDuration : 5.0f;
                float elapsed = now - _welcomeToastStartTime;
                if (elapsed >= duration)
                {
                    _welcomeToastActive = false;
                    if (welcomeToastCanvasGroup != null)
                    {
                        welcomeToastCanvasGroup.alpha = 0.0f;
                    }
                    if (welcomeToastRoot != null)
                    {
                        welcomeToastRoot.SetActive(false);
                    }
                }
                else if (welcomeToastCanvasGroup != null)
                {
                    float alpha = 1.0f;
                    if (elapsed < 0.45f)
                    {
                        alpha = elapsed / 0.45f;
                    }
                    else if (elapsed > duration - 0.85f)
                    {
                        alpha = Mathf.Clamp01((duration - elapsed) / 0.85f);
                    }
                    welcomeToastCanvasGroup.alpha = alpha;
                }
            }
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

        public void OnVRVideoBrandDropTriggered()
        {
            EnsureInitialized();
            TriggerBrandDropParticlesInternal();
        }

        public void RefreshVenueTheme()
        {
            ApplyThemeAndBranding(false);
        }

        public void TriggerLocalBrandDrop()
        {
            EnsureInitialized();
            TriggerBrandDropParticlesInternal();
        }

        public void ShowWelcomeToast()
        {
            EnsureInitialized();
            if (welcomeToastRoot == null)
            {
                return;
            }
            welcomeToastRoot.SetActive(true);
            if (welcomeToastCanvasGroup != null)
            {
                welcomeToastCanvasGroup.alpha = 0.0f;
            }
            _welcomeToastStartTime = Time.time;
            _welcomeToastActive = true;
            _welcomeShownOnce = true;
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

        public Color GetActiveSurfaceColor()
        {
            return _activeSurfaceColor;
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

        public int GetActiveSignageEffect()
        {
            return _activeSignageEffect;
        }

        public int GetActiveFrameStyle()
        {
            return _activeFrameStyle;
        }

        public bool IsLogoTransparent()
        {
            return _activeLogoTransparent;
        }

        public float GetActiveNeonIntensity()
        {
            return _activeNeonIntensity;
        }

        public float GetActiveRoomBrightness()
        {
            return _activeRoomBrightness;
        }

        public bool IsGoboEnabled()
        {
            return _activeGoboEnabled;
        }

        public int GetActiveCarouselSlides()
        {
            return _activeCarouselSlides;
        }

        public int GetActiveBrandDropKind()
        {
            return _activeBrandDropKind;
        }

        public int GetActivePhotoWallTileCount()
        {
            return _activePhotoWallTileCount;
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
            _propVrvSurfaceColor = VRCShader.PropertyToID("_VRV_SurfaceColor");
            _propVrvSurfaceAspect = VRCShader.PropertyToID("_VRV_SurfaceAspect");
            _propVrvSlotAspect = VRCShader.PropertyToID("_VRV_SlotAspect");
            _propVrvFitMode = VRCShader.PropertyToID("_VRV_FitMode");
            _propVrvEffectMode = VRCShader.PropertyToID("_VRV_EffectMode");
            _propVrvFrameStyle = VRCShader.PropertyToID("_VRV_FrameStyle");
            _propVrvNeonIntensity = VRCShader.PropertyToID("_VRV_NeonIntensity");
            _propVrvCarouselSlides = VRCShader.PropertyToID("_VRV_CarouselSlides");
            _propVrvCarouselInterval = VRCShader.PropertyToID("_VRV_CarouselInterval");
            _propVrvLogoTransparent = VRCShader.PropertyToID("_VRV_LogoTransparent");
            _propVrvGoboEnabled = VRCShader.PropertyToID("_VRV_GoboEnabled");
            _propVrvGoboRotate = VRCShader.PropertyToID("_VRV_GoboRotate");
            _propVrvTileCount = VRCShader.PropertyToID("_VRV_TileCount");
            _propVrvDropKind = VRCShader.PropertyToID("_VRV_DropKind");
            _propVrvRoomBrightness = VRCShader.PropertyToID("_VRV_RoomBrightness");
            _propVrvPinEdge = VRCShader.PropertyToID("_VRV_PinEdge");
            _propColor = VRCShader.PropertyToID("_Color");
            _propEmissionColor = VRCShader.PropertyToID("_EmissionColor");
            _propSecondaryColor = VRCShader.PropertyToID("_SecondaryColor");

            if (!_capturedRoomLights && roomLights != null)
            {
                _baseRoomLightIntensities = new float[roomLights.Length];
                for (int i = 0; i < roomLights.Length; i++)
                {
                    _baseRoomLightIntensities[i] = roomLights[i] != null ? roomLights[i].intensity : 1.0f;
                }
                _capturedRoomLights = true;
            }

            if (!_capturedCinemaBase && cinemaLightingHook != null)
            {
                _baseCinemaIdleIntensity = cinemaLightingHook.idleIntensity;
                _capturedCinemaBase = true;
            }

            if (!_capturedFogBaseline)
            {
                _baseFogEnabled = RenderSettings.fog;
                _baseFogColor = RenderSettings.fogColor;
                _baseFogDensity = RenderSettings.fogDensity;
                _currentFogEnabled = _baseFogEnabled;
                _currentFogColor = _baseFogColor;
                _currentFogDensity = _baseFogDensity;
                _targetFogEnabled = _baseFogEnabled;
                _targetFogColor = _baseFogColor;
                _targetFogDensity = _baseFogDensity;
                _capturedFogBaseline = true;
            }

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
            Color colSurface = defaultSurfaceColor;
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
                string hexSurf = core != null ? core.GetBrandColorSurfaceHex() : remoteClient.remoteDefaultBrandColorSurface;
                if (VRVideoRules.TryParseHexColor6(hexA, out r, out g, out b))
                {
                    colA = new Color(r, g, b, 1.0f);
                }
                if (VRVideoRules.TryParseHexColor6(hexB, out r, out g, out b))
                {
                    colB = new Color(r, g, b, 1.0f);
                }
                if (VRVideoRules.TryParseHexColor6(hexSurf, out r, out g, out b))
                {
                    colSurface = new Color(r, g, b, 1.0f);
                }
            }

            int fxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
            int extrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
            if (!_localDemoActive)
            {
                if (core != null)
                {
                    fxPacked = core.GetBrandingFxPacked();
                    extrasPacked = core.GetBrandingExtrasPacked();
                }
                else if (remoteClient != null)
                {
                    fxPacked = remoteClient.remoteDefaultBrandingFxPacked;
                    extrasPacked = remoteClient.remoteDefaultBrandingExtrasPacked;
                }
            }

            int signageEffect;
            int frameStyle;
            bool logoTransparent;
            int roomBrightnessPct;
            int neonIntensityPct;
            int fogDensityPct;
            bool goboEnabled;
            bool goboRotate;
            int carouselCode;
            VRVideoRules.UnpackBrandingFx(
                fxPacked,
                out signageEffect,
                out frameStyle,
                out logoTransparent,
                out roomBrightnessPct,
                out neonIntensityPct,
                out fogDensityPct,
                out goboEnabled,
                out goboRotate,
                out carouselCode);

            // When room/server atmosphere is still at the untouched default bitfield, show placed LogoGobo
            // floor projectors using this world's defaultGoboEnabled / defaultGoboRotate settings!
            if (fxPacked == VRVideoRules.BRANDING_FX_DEFAULT)
            {
                goboEnabled = defaultGoboEnabled;
                goboRotate = defaultGoboRotate;
            }

            int sceneLayerMask;
            int sceneLayerOverrideMask;
            int carouselIntervalIdx;
            bool welcomeBannerEnabled;
            int brandDropKind;
            int photoWallTileIdx;
            VRVideoRules.UnpackBrandingExtras(
                extrasPacked,
                out sceneLayerMask,
                out sceneLayerOverrideMask,
                out carouselIntervalIdx,
                out welcomeBannerEnabled,
                out brandDropKind,
                out photoWallTileIdx);

            int logoFitMode;
            int posterFitMode;
            int bannerFitMode;
            VRVideoRules.UnpackBrandingSlotFits(
                extrasPacked,
                out logoFitMode,
                out posterFitMode,
                out bannerFitMode);

            float roomBrightnessMult = roomBrightnessPct >= VRVideoRules.BRANDING_PCT_INHERIT
                ? 1.0f
                : Mathf.Clamp(roomBrightnessPct / 100.0f, 0.0f, 1.5f);
            float neonMult = neonIntensityPct >= VRVideoRules.BRANDING_PCT_INHERIT
                ? 1.0f
                : Mathf.Clamp((neonIntensityPct / 100.0f) * 2.0f, 0.0f, 2.0f);
            int carouselSlideCount = VRVideoRules.GetCarouselSlideCount(carouselCode);
            float carouselIntervalSec = VRVideoRules.GetCarouselIntervalSeconds(carouselIntervalIdx);
            int photoWallTiles = VRVideoRules.GetPhotoWallTileCount(photoWallTileIdx);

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

            bool targetFogEnabled = _baseFogEnabled;
            Color targetFogColor = _baseFogColor;
            float targetFogDensity = _baseFogDensity;
            if (syncFogAtmosphere && _capturedFogBaseline)
            {
                if (fogDensityPct < VRVideoRules.BRANDING_PCT_INHERIT)
                {
                    float maxFog = maxFogDensity > 0.001f ? maxFogDensity : 0.045f;
                    float density = Mathf.Clamp01(fogDensityPct / 100.0f) * maxFog;
                    targetFogEnabled = density > 0.0005f;
                    targetFogColor = colSurface;
                    targetFogDensity = density;
                }
            }

            _activeVenueMode = venueMode;
            _activeTitle = title;
            _activeTicker = ticker;

            _activeSignageEffect = signageEffect;
            _activeFrameStyle = frameStyle;
            _activeLogoTransparent = logoTransparent;
            _activeGoboEnabled = goboEnabled;
            _activeGoboRotate = goboRotate;
            _activeCarouselSlides = carouselSlideCount;
            _activeCarouselInterval = carouselIntervalSec;
            _activeBrandDropKind = brandDropKind;
            _activePhotoWallTileCount = photoWallTiles;
            _activeWelcomeEnabled = welcomeBannerEnabled;
            _activeLogoFit = logoFitMode;
            _activePosterFit = posterFitMode;
            _activeBannerFit = bannerFitMode;
            _lastLiveTexture = liveTex;
            _lastLiveLayout = layout;

            _targetColorA = colA;
            _targetColorB = colB;
            _targetSurfaceColor = colSurface;
            _targetRoomBrightness = roomBrightnessMult;
            _targetNeonIntensity = neonMult;
            _targetFogEnabled = targetFogEnabled;
            _targetFogColor = targetFogColor;
            _targetFogDensity = targetFogDensity;

            float fadeSec = ResolveThemeFadeSeconds();
            if (!_hasAppliedThemeOnce || fadeSec <= 0.01f)
            {
                _activeColorA = colA;
                _activeColorB = colB;
                _activeSurfaceColor = colSurface;
                _activeRoomBrightness = roomBrightnessMult;
                _activeNeonIntensity = neonMult;
                _currentFogEnabled = targetFogEnabled;
                _currentFogColor = targetFogColor;
                _currentFogDensity = targetFogDensity;
                _hasAppliedThemeOnce = true;
                _themeTransitionActive = false;
            }
            else
            {
                _themeTransitionSeconds = fadeSec;
                _themeTransitionActive = HasPendingContinuousThemeDelta();
                _nextThemeLerpWriteTime = 0f;
                if (!_themeTransitionActive)
                {
                    _activeColorA = colA;
                    _activeColorB = colB;
                    _activeSurfaceColor = colSurface;
                    _activeRoomBrightness = roomBrightnessMult;
                    _activeNeonIntensity = neonMult;
                    _currentFogEnabled = targetFogEnabled;
                    _currentFogColor = targetFogColor;
                    _currentFogDensity = targetFogDensity;
                }
            }

            // Apply all discrete & continuous visuals at current live state immediately
            PushContinuousThemeVisuals();

            // Venue Mode Prop Groups & 8 Named Custom Scene Layers
            SetObjectsActive(clubModeObjects, venueMode == VRVideoRules.VENUE_MODE_CLUB);
            SetObjectsActive(barModeObjects, venueMode == VRVideoRules.VENUE_MODE_BAR);
            SetObjectsActive(cinemaModeObjects, venueMode == VRVideoRules.VENUE_MODE_CINEMA);
            SetObjectsActive(karaokeModeObjects, venueMode == VRVideoRules.VENUE_MODE_KARAOKE);
            SetObjectsActive(panelModeObjects, venueMode == VRVideoRules.VENUE_MODE_PANEL);
            SetObjectsActive(expoModeObjects, venueMode == VRVideoRules.VENUE_MODE_EXPO);
            ApplyCustomSceneLayers(sceneLayerMask, sceneLayerOverrideMask);

            // Track whether lightweight Update() animations need to run
            _holoAnimActive = holoLogoTransforms != null && holoLogoTransforms.Length > 0 && Mathf.Abs(holoRotateSpeed) > 0.01f;
            _goboAnimActive = goboEnabled && goboRotate && goboTransforms != null && goboTransforms.Length > 0 && Mathf.Abs(goboRotateSpeed) > 0.01f;

            if (lightshowDriver != null)
            {
                if (syncLightshowColors)
                {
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

            if (showWelcomeOnJoin && welcomeBannerEnabled && !_welcomeShownOnce && welcomeToastRoot != null)
            {
                ShowWelcomeToast();
            }
        }

        private float ResolveThemeFadeSeconds()
        {
            if (core != null)
            {
                float showFade = core.GetShowFadeSeconds();
                if (showFade > 0.05f)
                {
                    return Mathf.Clamp(showFade, 0.1f, 6.0f);
                }
            }
            return Mathf.Clamp(defaultThemeFadeSeconds, 0.0f, 6.0f);
        }

        private float GetThemeLerpWriteInterval()
        {
#if UNITY_ANDROID || UNITY_IOS
            return 0.0333f;
#else
            return 0.0166f;
#endif
        }

        private static float ColorDiffManhattan(Color a, Color b)
        {
            return Mathf.Abs(a.r - b.r) + Mathf.Abs(a.g - b.g) + Mathf.Abs(a.b - b.b);
        }

        private bool HasPendingContinuousThemeDelta()
        {
            if (ColorDiffManhattan(_activeColorA, _targetColorA) > 0.003f) return true;
            if (ColorDiffManhattan(_activeColorB, _targetColorB) > 0.003f) return true;
            if (ColorDiffManhattan(_activeSurfaceColor, _targetSurfaceColor) > 0.003f) return true;
            if (Mathf.Abs(_activeRoomBrightness - _targetRoomBrightness) > 0.002f) return true;
            if (Mathf.Abs(_activeNeonIntensity - _targetNeonIntensity) > 0.002f) return true;
            if (syncFogAtmosphere && _capturedFogBaseline)
            {
                if (_currentFogEnabled != _targetFogEnabled) return true;
                if (Mathf.Abs(_currentFogDensity - _targetFogDensity) > 0.0002f) return true;
                if ((_currentFogEnabled || _targetFogEnabled) && ColorDiffManhattan(_currentFogColor, _targetFogColor) > 0.003f) return true;
            }
            return false;
        }

        private void StepThemeTransition(float dt, float now)
        {
            float factor = VRVideoRules.ComputeSmoothDampFactor(dt, _themeTransitionSeconds);
            _activeColorA = Color.Lerp(_activeColorA, _targetColorA, factor);
            _activeColorB = Color.Lerp(_activeColorB, _targetColorB, factor);
            _activeSurfaceColor = Color.Lerp(_activeSurfaceColor, _targetSurfaceColor, factor);
            _activeRoomBrightness = Mathf.Lerp(_activeRoomBrightness, _targetRoomBrightness, factor);
            _activeNeonIntensity = Mathf.Lerp(_activeNeonIntensity, _targetNeonIntensity, factor);

            if (syncFogAtmosphere && _capturedFogBaseline)
            {
                float targetDens = _targetFogEnabled ? _targetFogDensity : 0.0f;
                float currDens = _currentFogEnabled ? _currentFogDensity : 0.0f;
                float nextDens = Mathf.Lerp(currDens, targetDens, factor);
                _currentFogColor = Color.Lerp(_currentFogColor, _targetFogColor, factor);
                _currentFogDensity = nextDens;
                _currentFogEnabled = _targetFogEnabled || nextDens > 0.0005f;
            }

            bool finished = !HasPendingContinuousThemeDelta();
            if (finished)
            {
                _activeColorA = _targetColorA;
                _activeColorB = _targetColorB;
                _activeSurfaceColor = _targetSurfaceColor;
                _activeRoomBrightness = _targetRoomBrightness;
                _activeNeonIntensity = _targetNeonIntensity;
                _currentFogEnabled = _targetFogEnabled;
                _currentFogColor = _targetFogColor;
                _currentFogDensity = _targetFogDensity;
                _themeTransitionActive = false;
                PushContinuousThemeVisuals();
                return;
            }

            if (now >= _nextThemeLerpWriteTime)
            {
                _nextThemeLerpWriteTime = now + GetThemeLerpWriteInterval();
                PushContinuousThemeVisuals();
            }
        }

        private void PushContinuousThemeVisuals()
        {
            Texture liveTex = _lastLiveTexture;
            int layout = _lastLiveLayout;
            Color colA = _activeColorA;
            Color colB = _activeColorB;
            Color colSurface = _activeSurfaceColor;
            float roomBrightnessMult = _activeRoomBrightness;
            float neonMult = _activeNeonIntensity;
            int signageEffect = _activeSignageEffect;
            int frameStyle = _activeFrameStyle;
            bool logoTransparent = _activeLogoTransparent;
            bool goboEnabled = _activeGoboEnabled;
            bool goboRotate = _activeGoboRotate;
            int carouselSlideCount = _activeCarouselSlides;
            float carouselIntervalSec = _activeCarouselInterval;
            int brandDropKind = _activeBrandDropKind;
            int photoWallTiles = _activePhotoWallTileCount;

            // Core 3 Signage Surfaces (with aspect auto-compute, per-slot Fit Mode, FX, Frame Style, and Poster 4-Slide Carousel)
            ApplySlotRenderers(logoRenderers, liveTex, layout, VRVideoRules.BRANDING_SLOT_LOGO, defaultLogoTexture, colA, colB, colSurface, _activeLogoFit, signageEffect, frameStyle, neonMult, 0, carouselIntervalSec);
            ApplySlotRenderers(posterRenderers, liveTex, layout, VRVideoRules.BRANDING_SLOT_POSTER, defaultPosterTexture, colA, colB, colSurface, _activePosterFit, signageEffect, frameStyle, neonMult, carouselSlideCount > 1 ? carouselSlideCount : 0, carouselIntervalSec);
            ApplySlotRenderers(bannerRenderers, liveTex, layout, VRVideoRules.BRANDING_SLOT_BANNER, defaultBannerTexture, colA, colB, colSurface, _activeBannerFit, signageEffect, frameStyle, neonMult, 0, carouselIntervalSec);

            // Spatial Branding Shaders (Cutout, Holo3D, PhotoWall, LED Ticker, Cloth, Gobo, World Skin, Merch, Brand-Drop)
            ApplySpatialLogoRenderers(cutoutLogoRenderers, liveTex, layout, defaultLogoTexture, colA, colB, colSurface, logoTransparent, signageEffect, neonMult);
            ApplySpatialLogoRenderers(holoLogoRenderers, liveTex, layout, defaultLogoTexture, colA, colB, colSurface, logoTransparent, signageEffect, neonMult);
            ApplySpatialLogoRenderers(merchLogoRenderers, liveTex, layout, defaultLogoTexture, colA, colB, colSurface, logoTransparent, signageEffect, neonMult);
            ApplyPhotoWallRenderers(photoWallRenderers, liveTex, layout, defaultLogoTexture, colA, colB, colSurface, logoTransparent, signageEffect, neonMult, photoWallTiles);
            ApplyLedTickerRenderers(ledTickerRenderers, liveTex, layout, defaultBannerTexture, colA, colB, colSurface, signageEffect, neonMult);
            ApplyClothFlagRenderers(clothFlagRenderers, liveTex, layout, defaultPosterTexture, colA, colB, colSurface, _activePosterFit, signageEffect, neonMult);
            ApplyGoboRenderers(goboRenderers, liveTex, layout, defaultLogoTexture, colA, colB, logoTransparent, goboEnabled, goboRotate, neonMult);
            ApplyWorldSkinRenderers(worldSkinRenderers, colA, colB, colSurface, neonMult, roomBrightnessMult);
            ApplyBrandDropRendererProperties(liveTex, layout, colA, colB, logoTransparent, brandDropKind, neonMult);

            // Neon trim & merch accents
            ApplyNeonColorRenderers(neonColorARenderers, colA, neonMult);
            ApplyNeonColorRenderers(neonColorBRenderers, colB, neonMult);
            ApplyNeonColorRenderers(merchAccentRenderers, colA, neonMult);

            if (staffWristbandTracker != null)
            {
                staffWristbandTracker.ApplyBrandTheme(liveTex, layout, colA, colB);
            }

            // Room Lighting & Opt-In Fog Atmosphere
            ApplyAtmosphereLightingAndFogInterpolated(roomBrightnessMult, _currentFogEnabled, _currentFogColor, _currentFogDensity);

            if (screenManager != null)
            {
                screenManager.ambilightAccentColor = colA;
                int screenSlot = screenManager.idleAtlasSlot;
                int screenFit = _activePosterFit;
                if (screenSlot == VRVideoRules.BRANDING_SLOT_LOGO) screenFit = _activeLogoFit;
                else if (screenSlot == VRVideoRules.BRANDING_SLOT_BANNER) screenFit = _activeBannerFit;
                screenManager.SetIdleBrandingFitMode(screenFit);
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

        private float ComputeSlotAspect(int layout, int slot, Texture liveTex)
        {
            if (layout == VRVideoRules.BRANDING_LAYOUT_ATLAS_2048)
            {
                if (slot == VRVideoRules.BRANDING_SLOT_BANNER)
                {
                    return 2.0f;
                }
                return 1.0f;
            }

            if (liveTex != null && liveTex.width > 16 && liveTex.height > 16)
            {
                return (float)liveTex.width / (float)liveTex.height;
            }
            return 1.0f;
        }

        private float ComputeRendererSurfaceAspect(Renderer r, float slotAspect)
        {
            if (r == null) return slotAspect > 0.01f ? slotAspect : 1.0f;
            Transform t = r.transform;
            float sx = t.TransformVector(Vector3.right).magnitude;
            float sy = t.TransformVector(Vector3.up).magnitude;
            if (sy < 0.001f)
            {
                sy = t.TransformVector(Vector3.forward).magnitude;
            }
            // Sculpted multi-submesh FBX rigs (StageBanner, WallSign, VenueConsole) sit at uniform
            // scale (1,1,1) with UV-authored panel geometry matching the target slot aspect 1:1.
            Material[] mats = r.sharedMaterials;
            if (mats != null && mats.Length > 1 && Mathf.Abs(sx - sy) < 0.01f)
            {
                return slotAspect > 0.01f ? slotAspect : 1.0f;
            }
            return sx / Mathf.Max(0.001f, sy);
        }

        private void ApplySlotRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            int slot,
            Texture fallbackTex,
            Color colA,
            Color colB,
            Color colSurface,
            int slotFitMode,
            int signageEffect,
            int frameStyle,
            float neonMult,
            int carouselSlides,
            float carouselInterval)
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
            float slotAspect = ComputeSlotAspect(layout, slot, liveTex);
            int clampedFit = VRVideoRules.ClampFitMode(slotFitMode);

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
                _mpb.SetColor(_propVrvSurfaceColor, colSurface);
                _mpb.SetFloat(_propVrvSurfaceAspect, ComputeRendererSurfaceAspect(r, slotAspect));
                _mpb.SetFloat(_propVrvSlotAspect, slotAspect);
                _mpb.SetFloat(_propVrvFitMode, (float)clampedFit);
                _mpb.SetFloat(_propVrvEffectMode, (float)signageEffect);
                _mpb.SetFloat(_propVrvFrameStyle, (float)frameStyle);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                _mpb.SetFloat(_propVrvCarouselSlides, (float)carouselSlides);
                _mpb.SetFloat(_propVrvCarouselInterval, carouselInterval);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplySpatialLogoRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            Texture fallbackTex,
            Color colA,
            Color colB,
            Color colSurface,
            bool logoTransparent,
            int signageEffect,
            float neonMult)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_LOGO, out sx, out sy, out ox, out oy);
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
                _mpb.SetFloat(_propVrvLogoTransparent, logoTransparent ? 1.0f : 0.0f);
                _mpb.SetColor(_propVrvColorA, colA);
                _mpb.SetColor(_propVrvColorB, colB);
                _mpb.SetColor(_propVrvSurfaceColor, colSurface);
                _mpb.SetFloat(_propVrvEffectMode, (float)signageEffect);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyPhotoWallRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            Texture fallbackTex,
            Color colA,
            Color colB,
            Color colSurface,
            bool logoTransparent,
            int signageEffect,
            float neonMult,
            int tileCount)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_LOGO, out sx, out sy, out ox, out oy);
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
                _mpb.SetFloat(_propVrvLogoTransparent, logoTransparent ? 1.0f : 0.0f);
                _mpb.SetColor(_propVrvColorA, colA);
                _mpb.SetColor(_propVrvColorB, colB);
                _mpb.SetColor(_propVrvSurfaceColor, colSurface);
                _mpb.SetFloat(_propVrvTileCount, (float)tileCount);
                _mpb.SetFloat(_propVrvSurfaceAspect, ComputeRendererSurfaceAspect(r, 1.54f));
                _mpb.SetFloat(_propVrvEffectMode, (float)signageEffect);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyLedTickerRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            Texture fallbackTex,
            Color colA,
            Color colB,
            Color colSurface,
            int signageEffect,
            float neonMult)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_BANNER, out sx, out sy, out ox, out oy);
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
                _mpb.SetColor(_propVrvSurfaceColor, colSurface);
                _mpb.SetFloat(_propVrvEffectMode, (float)signageEffect);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyClothFlagRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            Texture fallbackTex,
            Color colA,
            Color colB,
            Color colSurface,
            int slotFitMode,
            int signageEffect,
            float neonMult)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_POSTER, out sx, out sy, out ox, out oy);
            Vector4 st = new Vector4(sx, sy, ox, oy);
            bool hasAtlas = liveTex != null;
            float slotAspect = ComputeSlotAspect(layout, VRVideoRules.BRANDING_SLOT_POSTER, liveTex);
            int clampedFit = VRVideoRules.ClampFitMode(slotFitMode);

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
                _mpb.SetColor(_propVrvSurfaceColor, colSurface);
                _mpb.SetFloat(_propVrvSurfaceAspect, ComputeRendererSurfaceAspect(r, slotAspect));
                _mpb.SetFloat(_propVrvSlotAspect, slotAspect);
                _mpb.SetFloat(_propVrvFitMode, (float)clampedFit);
                _mpb.SetFloat(_propVrvEffectMode, (float)signageEffect);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                bool isCurtain = r.name != null && r.name.ToLower().StartsWith("clothcurtain");
                _mpb.SetFloat(_propVrvPinEdge, isCurtain ? 0.0f : 2.0f);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyGoboRenderers(
            Renderer[] renderers,
            Texture liveTex,
            int layout,
            Texture fallbackTex,
            Color colA,
            Color colB,
            bool logoTransparent,
            bool goboEnabled,
            bool goboRotate,
            float neonMult)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_LOGO, out sx, out sy, out ox, out oy);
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
                _mpb.SetFloat(_propVrvLogoTransparent, logoTransparent ? 1.0f : 0.0f);
                _mpb.SetColor(_propVrvColorA, colA);
                _mpb.SetColor(_propVrvColorB, colB);
                _mpb.SetFloat(_propVrvGoboEnabled, goboEnabled ? 1.0f : 0.0f);
                _mpb.SetFloat(_propVrvGoboRotate, goboRotate ? 1.0f : 0.0f);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyWorldSkinRenderers(
            Renderer[] renderers,
            Color colA,
            Color colB,
            Color colSurface,
            float neonMult,
            float roomBrightnessMult)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;

                r.GetPropertyBlock(_mpb);
                _mpb.SetColor(_propVrvColorA, colA);
                _mpb.SetColor(_propVrvColorB, colB);
                _mpb.SetColor(_propVrvSurfaceColor, colSurface);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                _mpb.SetFloat(_propVrvRoomBrightness, roomBrightnessMult);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyBrandDropRendererProperties(
            Texture liveTex,
            int layout,
            Color colA,
            Color colB,
            bool logoTransparent,
            int dropKind,
            float neonMult)
        {
            if (brandDropRenderers == null || brandDropRenderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float sx;
            float sy;
            float ox;
            float oy;
            VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_LOGO, out sx, out sy, out ox, out oy);
            Vector4 st = new Vector4(sx, sy, ox, oy);
            bool hasAtlas = liveTex != null;

            for (int i = 0; i < brandDropRenderers.Length; i++)
            {
                Renderer r = brandDropRenderers[i];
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

                _mpb.SetVector(_propAtlasST, st);
                _mpb.SetFloat(_propVrvLogoTransparent, logoTransparent ? 1.0f : 0.0f);
                _mpb.SetColor(_propVrvColorA, colA);
                _mpb.SetColor(_propVrvColorB, colB);
                _mpb.SetFloat(_propVrvDropKind, (float)dropKind);
                _mpb.SetFloat(_propVrvNeonIntensity, neonMult);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void TriggerBrandDropParticlesInternal()
        {
            ApplyBrandDropRendererProperties(
                _lastLiveTexture,
                _lastLiveLayout,
                _activeColorA,
                _activeColorB,
                _activeLogoTransparent,
                _activeBrandDropKind,
                _activeNeonIntensity);

            if (brandDropParticles == null || brandDropParticles.Length == 0)
            {
                return;
            }

            int burstCount = brandDropBurstCount > 0 ? brandDropBurstCount : 48;
            if (_activeBrandDropKind == VRVideoRules.BRAND_DROP_BURST)
            {
                burstCount = (int)(burstCount * 1.4f);
            }
            if (burstCount > 120)
            {
                burstCount = 120;
            }

            for (int i = 0; i < brandDropParticles.Length; i++)
            {
                ParticleSystem ps = brandDropParticles[i];
                if (ps == null) continue;
                ps.Emit(burstCount);
            }
        }

        private void ApplyAtmosphereLightingAndFogInterpolated(
            float roomBrightnessMult,
            bool fogEnabled,
            Color fogColor,
            float fogDensity)
        {
            if (roomLights != null && _capturedRoomLights && _baseRoomLightIntensities != null)
            {
                int count = roomLights.Length < _baseRoomLightIntensities.Length
                    ? roomLights.Length
                    : _baseRoomLightIntensities.Length;
                for (int i = 0; i < count; i++)
                {
                    if (roomLights[i] != null)
                    {
                        roomLights[i].intensity = _baseRoomLightIntensities[i] * roomBrightnessMult;
                    }
                }
            }

            if (cinemaLightingHook != null && _capturedCinemaBase)
            {
                cinemaLightingHook.idleIntensity = _baseCinemaIdleIntensity * roomBrightnessMult;
            }

            if (syncFogAtmosphere && _capturedFogBaseline)
            {
                RenderSettings.fog = fogEnabled;
                RenderSettings.fogColor = fogColor;
                RenderSettings.fogDensity = fogEnabled ? fogDensity : 0.0f;
            }
        }

        private void ApplyCustomSceneLayers(int layerMask, int overrideMask)
        {
            if (customLayerRoots == null || customLayerRoots.Length == 0)
            {
                return;
            }

            int count = customLayerRoots.Length;
            if (count > VRVideoRules.MAX_CUSTOM_SCENE_LAYERS)
            {
                count = VRVideoRules.MAX_CUSTOM_SCENE_LAYERS;
            }

            for (int i = 0; i < count; i++)
            {
                GameObject layerRoot = customLayerRoots[i];
                if (layerRoot == null) continue;

                bool defaultActive = (customLayerDefaults != null && i < customLayerDefaults.Length)
                    ? customLayerDefaults[i]
                    : layerRoot.activeSelf;
                bool active = VRVideoRules.ResolveCustomSceneLayerActive(i, layerMask, overrideMask, defaultActive);
                if (layerRoot.activeSelf != active)
                {
                    layerRoot.SetActive(active);
                }
            }
        }

        private void ApplyNeonColorRenderers(Renderer[] renderers, Color color, float neonMult)
        {
            if (renderers == null || renderers.Length == 0 || _mpb == null)
            {
                return;
            }

            float emGain = 1.4f * Mathf.Clamp(neonMult, 0.0f, 2.5f);
            Color emission = new Color(color.r * emGain, color.g * emGain, color.b * emGain, 1.0f);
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
