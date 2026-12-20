using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Multi-screen renderer manager. Routes either the live video texture (UnityVideo
    /// RenderTexture or AVPro proxy Renderer _MainTex) or the automatic audio-only screen
    /// visualizer shader onto any number of world screens via MaterialPropertyBlock.
    /// Also exposes local per-player display/comfort controls (Cover Art, 3D Stereo,
    /// Aspect Ratio, Brightness, Gamma, 5 Visualizer Modes) and optional GPU Ambilight sync.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoScreenManager : UdonSharpBehaviour
    {
        public const int STEREO_2D = 0;
        public const int STEREO_SBS = 1;
        public const int STEREO_OU = 2;
        public const int STEREO_MODE_COUNT = 3;

        public const int ASPECT_AUTO = 0;
        public const int ASPECT_16_9 = 1;
        public const int ASPECT_21_9 = 2;
        public const int ASPECT_4_3 = 3;
        public const int ASPECT_9_16 = 4;
        public const int ASPECT_FILL = 5;
        public const int ASPECT_MODE_COUNT = 6;

        public const int VIS_MODE_COUNT = 5;

        public const int SECONDARY_MODE_MIRROR_MAIN = 0;
        public const int SECONDARY_MODE_CHANNEL2_WHEN_CONFIGURED = 1;

        [Header("Target World Screens")]
        [Tooltip("All display MeshRenderers sharing this player (using VRVideo/ScreenVisualizer shader).")]
        public Renderer[] screenRenderers;

        [Tooltip("Decorative MeshRenderers (e.g., tall AudioLink pillars) that always render the GPU visualizer (_VisualizerMix = 1.0) and never stretch video.")]
        public Renderer[] visualizerOnlyRenderers;

        [Header("Multi-Zone Secondary Screens (v2.0.0)")]
        [Tooltip("Optional secondary screens (e.g., Bar TV, DJ Preview Monitor) sharing the same zero-copy GPU texture with independent aspect overrides.")]
        public Renderer[] secondaryScreens;

        [Tooltip("Per-secondary-screen aspect override (-1 inherits main screen aspect, 0..5 overrides: Auto/16:9/21:9/4:3/9:16/Fill).")]
        public int[] secondaryScreenAspectModes;

        [Tooltip("Secondary screen routing mode: 0 = MirrorMain (default), 1 = Channel2WhenConfigured.")]
        public int secondaryChannelMode = 0;

        [Header("Video Texture Sources")]
        [Tooltip("RenderTexture assigned to VRCUnityVideoPlayer.targetTexture.")]
        public RenderTexture unityVideoRenderTexture;

        [Tooltip("Hidden proxy Renderer targeted by VRCAVProVideoPlayer.")]
        public Renderer avProTextureProvider;

        [Tooltip("Fallback idle texture when nothing is playing (optional).")]
        public Texture idleTexture;

        [Header("Audio-Only Visualizer Transitions")]
        public bool enableAudioVisualizer = true;
        public float visualizerFadeSpeed = 4f;
        [Tooltip("Seconds after playback start before engaging AVPro missing-frame fallback (avoids startup flash).")]
        public float avProFirstFrameGraceSeconds = 1.5f;

        [Header("Local Display & Comfort Defaults")]
        [Range(0f, 2f)]
        public float defaultBrightness = 1.0f;

        [Range(0.6f, 1.6f)]
        public float defaultGamma = 1.0f;

        [Range(0, 4)]
        public int defaultVisualizerMode = 0;

        [Range(0, 2)]
        public int defaultStereoMode = STEREO_2D;

        [Range(0, 5)]
        public int defaultAspectMode = ASPECT_AUTO;

        [Header("Ambilight (Optional)")]
        [Tooltip("Optional real-time GPU Ambilight driver synchronized with active video/visualizer state.")]
        public VRVideoAmbilightDriver ambilightDriver;

        [Tooltip("Default accent color passed to Ambilight when AudioLink theme colors are unavailable.")]
        public Color ambilightAccentColor = new Color(0.12f, 0.78f, 1.0f, 1.0f);

        private MaterialPropertyBlock _mpb;
        private MaterialPropertyBlock _avProReadMpb;
        private bool _initialized = false;
        private int _activeBackend = VRVideoRules.BACKEND_AVPRO;
        private bool _isPlaying = false;
        private bool _explicitAudioOnly = false;
        private float _playbackStartedAt = 0f;
        private float _targetVisualizerMix = 0f;
        private float _currentVisualizerMix = 0f;
        private float _playbackProgress = 0f;
        private bool _dirty = true;

        private Texture _coverTexture;
        private Texture _customIdleTexture;
        private int _idleBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
        private Texture _activeVideoTexture;
        private int _stereoMode = STEREO_2D;
        private int _aspectMode = ASPECT_AUTO;
        private float _brightness = 1.0f;
        private float _gamma = 1.0f;
        private int _visualizerMode = 0;
        private bool _hasChannel2Override = false;
        private Texture _channel2Texture;
        private bool _channel2Configured = false;

        // Dual-deck crossfade, curtain overlay & show-design dimmer state (v2.13.0)
        private float _currentCrossfadeMix = 0f;
        private float _targetCrossfadeMix = 0f;
        private float _crossfadeSpeed = 2.0f;
        private float _currentCurtainMix = 0f;
        private float _targetCurtainMix = 0f;
        private float _curtainFadeSpeed = 1.6667f;
        private bool _curtainActive = false;
        private float _showBrightnessMultiplier = 1.0f;
        private Texture _secondaryDeckTexture;
        private bool _secondaryDeckIsAvPro = false;
        private Vector4 _secondaryDeckTexST = new Vector4(1f, 1f, 0f, 0f);

        private int _propMainTex;
        private int _propMainTexST;
        private int _propAvProTexST;
        private int _propScreenAspect;
        private int _propIsAvPro;
        private int _propVisualizerMix;
        private int _propVisualizerMode;
        private int _propIsPlaying;
        private int _propHasIdleTex;
        private int _propIdleBrandingST;
        private int _propProgress;
        private int _propCoverTex;
        private int _propHasCoverTex;
        private int _propStereoMode;
        private int _propAspectMode;
        private int _propBrightness;
        private int _propGamma;
        private int _propSecondaryTex;
        private int _propSecondaryIsAvPro;
        private int _propSecondaryTexST;
        private int _propCrossfadeMix;
        private int _propCurtainMix;

        private void Start()
        {
            EnsureInitialized();
            _dirty = true;
            ApplyToAllScreens();
            _dirty = false;
        }

        private void EnsureInitialized()
        {
            if (_initialized)
            {
                return;
            }

            _mpb = new MaterialPropertyBlock();
            _avProReadMpb = new MaterialPropertyBlock();
            _propMainTex = VRCShader.PropertyToID("_MainTex");
            _propMainTexST = VRCShader.PropertyToID("_MainTex_ST");
            _propAvProTexST = VRCShader.PropertyToID("_AVProTexST");
            _propScreenAspect = VRCShader.PropertyToID("_ScreenAspect");
            _propIsAvPro = VRCShader.PropertyToID("_IsAVPro");
            _propVisualizerMix = VRCShader.PropertyToID("_VisualizerMix");
            _propVisualizerMode = VRCShader.PropertyToID("_VisualizerMode");
            _propIsPlaying = VRCShader.PropertyToID("_VRV_IsPlaying");
            _propHasIdleTex = VRCShader.PropertyToID("_HasIdleTex");
            _propIdleBrandingST = VRCShader.PropertyToID("_IdleBrandingST");
            _propProgress = VRCShader.PropertyToID("_VRV_Progress");
            _propCoverTex = VRCShader.PropertyToID("_CoverTex");
            _propHasCoverTex = VRCShader.PropertyToID("_HasCoverTex");
            _propStereoMode = VRCShader.PropertyToID("_StereoMode");
            _propAspectMode = VRCShader.PropertyToID("_AspectMode");
            _propBrightness = VRCShader.PropertyToID("_Brightness");
            _propGamma = VRCShader.PropertyToID("_Gamma");
            _propSecondaryTex = VRCShader.PropertyToID("_SecondaryTex");
            _propSecondaryIsAvPro = VRCShader.PropertyToID("_SecondaryIsAVPro");
            _propSecondaryTexST = VRCShader.PropertyToID("_SecondaryTexST");
            _propCrossfadeMix = VRCShader.PropertyToID("_CrossfadeMix");
            _propCurtainMix = VRCShader.PropertyToID("_CurtainMix");

            _brightness = Mathf.Clamp(defaultBrightness, 0f, 2f);
            _gamma = Mathf.Clamp(defaultGamma, 0.6f, 1.6f);
            int visDef = defaultVisualizerMode;
            if (visDef < 0) visDef = 0;
            if (visDef >= VIS_MODE_COUNT) visDef = VIS_MODE_COUNT - 1;
            _visualizerMode = visDef;
            _stereoMode = VRVideoRules.ClampStereoMode(defaultStereoMode);
            _aspectMode = VRVideoRules.ClampAspectMode(defaultAspectMode);

            _initialized = true;
        }

        public void SetPlaybackVisualState(int backendId, bool isPlaying, bool isAudioOnly, float progressNormalized)
        {
            if (isPlaying && !_isPlaying)
            {
                _playbackStartedAt = Time.time;
            }
            _activeBackend = backendId;
            _isPlaying = isPlaying;
            _explicitAudioOnly = isAudioOnly;
            _playbackProgress = Mathf.Clamp01(progressNormalized);
            _dirty = true;
        }

        public void SetAudioVisualizerEnabled(bool enabled)
        {
            enableAudioVisualizer = enabled;
            _dirty = true;
        }

        public bool IsVisualizerVisible()
        {
            return _currentVisualizerMix > 0.05f;
        }

        public bool IsPlaying()
        {
            return _isPlaying;
        }

        public bool IsExplicitAudioOnly()
        {
            return _explicitAudioOnly;
        }

        public void SetChannel2Configured(bool configured)
        {
            EnsureInitialized();
            _channel2Configured = configured;
            _dirty = true;
        }

        public void SetChannel2Texture(Texture tex)
        {
            EnsureInitialized();
            _channel2Texture = tex;
            _hasChannel2Override = tex != null;
            if (tex != null)
            {
                _channel2Configured = true;
            }
            _dirty = true;
        }

        public void ClearChannel2Texture()
        {
            EnsureInitialized();
            _channel2Texture = null;
            _hasChannel2Override = false;
            _channel2Configured = false;
            _dirty = true;
        }

        public bool IsChannel2Configured()
        {
            return _channel2Configured;
        }

        public bool IsSecondaryChannel2Active()
        {
            return secondaryChannelMode == SECONDARY_MODE_CHANNEL2_WHEN_CONFIGURED &&
                   _hasChannel2Override &&
                   _channel2Texture != null;
        }

        public bool HasVisualizerOnlyRenderers()
        {
            return visualizerOnlyRenderers != null && visualizerOnlyRenderers.Length > 0;
        }

        // ---- Local Per-Player Cover Art, Cinema & Comfort API ----

        public void SetCoverTexture(Texture tex)
        {
            EnsureInitialized();
            _coverTexture = tex;
            _dirty = true;
        }

        public void ClearCoverTexture()
        {
            EnsureInitialized();
            _coverTexture = null;
            _dirty = true;
        }

        public void SetIdleTexture(Texture tex)
        {
            EnsureInitialized();
            _customIdleTexture = tex;
            _dirty = true;
        }

        public void ClearCustomIdleTexture()
        {
            EnsureInitialized();
            _customIdleTexture = null;
            _idleBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
            _dirty = true;
        }

        public void SetIdleBrandingLayout(int layout)
        {
            EnsureInitialized();
            int normalized = layout == VRVideoRules.BRANDING_LAYOUT_ATLAS_2048
                ? VRVideoRules.BRANDING_LAYOUT_ATLAS_2048
                : VRVideoRules.BRANDING_LAYOUT_SINGLE;
            if (normalized != _idleBrandingLayout)
            {
                _idleBrandingLayout = normalized;
                _dirty = true;
            }
        }

        public void SetStereoMode(int mode)
        {
            EnsureInitialized();
            if (mode < 0) mode = 0;
            if (mode >= STEREO_MODE_COUNT) mode = STEREO_MODE_COUNT - 1;
            _stereoMode = mode;
            _dirty = true;
        }

        public int GetStereoMode()
        {
            EnsureInitialized();
            return _stereoMode;
        }

        public void CycleStereoMode()
        {
            EnsureInitialized();
            SetStereoMode((_stereoMode + 1) % STEREO_MODE_COUNT);
        }

        public void SetAspectMode(int mode)
        {
            EnsureInitialized();
            if (mode < 0) mode = 0;
            if (mode >= ASPECT_MODE_COUNT) mode = ASPECT_MODE_COUNT - 1;
            _aspectMode = mode;
            _dirty = true;
        }

        public int GetAspectMode()
        {
            EnsureInitialized();
            return _aspectMode;
        }

        public void CycleAspectMode()
        {
            EnsureInitialized();
            SetAspectMode((_aspectMode + 1) % ASPECT_MODE_COUNT);
        }

        public int GetEffectiveSecondaryAspectMode(int index)
        {
            EnsureInitialized();
            if (secondaryScreenAspectModes != null && index >= 0 && index < secondaryScreenAspectModes.Length)
            {
                int mode = secondaryScreenAspectModes[index];
                if (mode >= 0 && mode < ASPECT_MODE_COUNT)
                {
                    return mode;
                }
            }
            return _aspectMode;
        }

        public void SetSecondaryScreenAspectMode(int index, int aspectMode)
        {
            EnsureInitialized();
            if (secondaryScreenAspectModes == null || index < 0 || index >= secondaryScreenAspectModes.Length)
            {
                return;
            }
            if (aspectMode < 0)
            {
                secondaryScreenAspectModes[index] = -1;
            }
            else if (aspectMode >= ASPECT_MODE_COUNT)
            {
                secondaryScreenAspectModes[index] = ASPECT_MODE_COUNT - 1;
            }
            else
            {
                secondaryScreenAspectModes[index] = aspectMode;
            }
            _dirty = true;
        }

        public void SetShowBrightnessMultiplier(float mult)
        {
            EnsureInitialized();
            float clamped = VRVideoRules.ClampScreenDimmer(mult);
            if (!Mathf.Approximately(_showBrightnessMultiplier, clamped))
            {
                _showBrightnessMultiplier = clamped;
                _dirty = true;
            }
        }

        public float GetShowBrightnessMultiplier()
        {
            EnsureInitialized();
            return _showBrightnessMultiplier;
        }

        public void SetCurtainActive(bool active, float fadeSeconds = 0.6f)
        {
            EnsureInitialized();
            _curtainActive = active;
            float target = active ? 1.0f : 0.0f;
            _targetCurtainMix = target;
            float clampedFade = VRVideoRules.ClampFadeSeconds(fadeSeconds);
            if (clampedFade <= 0.01f)
            {
                _currentCurtainMix = target;
                _curtainFadeSpeed = 100.0f;
            }
            else
            {
                _curtainFadeSpeed = 1.0f / clampedFade;
            }
            _dirty = true;
        }

        public bool IsCurtainActive()
        {
            return _curtainActive;
        }

        public float GetCurtainMix()
        {
            return _currentCurtainMix;
        }

        public void SetSecondaryDeckTexture(Texture tex, bool isAvPro, Vector4 st)
        {
            EnsureInitialized();
            _secondaryDeckTexture = tex;
            _secondaryDeckIsAvPro = isAvPro;
            _secondaryDeckTexST = (Mathf.Abs(st.x) > 0.001f && Mathf.Abs(st.y) > 0.001f)
                ? st
                : new Vector4(1f, 1f, 0f, 0f);
            _dirty = true;
        }

        public void BeginDeckCrossfade(float targetMix, float durationSeconds)
        {
            EnsureInitialized();
            float clampedTarget = Mathf.Clamp01(targetMix);
            _targetCrossfadeMix = clampedTarget;
            float clampedDur = VRVideoRules.ClampFadeSeconds(durationSeconds);
            if (clampedDur <= 0.01f)
            {
                _currentCrossfadeMix = clampedTarget;
                _crossfadeSpeed = 100.0f;
            }
            else
            {
                _crossfadeSpeed = 1.0f / clampedDur;
            }
            _dirty = true;
        }

        public float GetCrossfadeMix()
        {
            return _currentCrossfadeMix;
        }

        public void SetBrightness(float val)
        {
            EnsureInitialized();
            _brightness = Mathf.Clamp(val, 0f, 2f);
            _dirty = true;
        }

        public float GetBrightness()
        {
            EnsureInitialized();
            return _brightness;
        }

        public void SetGamma(float val)
        {
            EnsureInitialized();
            _gamma = Mathf.Clamp(val, 0.6f, 1.6f);
            _dirty = true;
        }

        public float GetGamma()
        {
            EnsureInitialized();
            return _gamma;
        }

        public void SetVisualizerMode(int mode)
        {
            EnsureInitialized();
            if (mode < 0) mode = 0;
            if (mode >= VIS_MODE_COUNT) mode = VIS_MODE_COUNT - 1;
            _visualizerMode = mode;
            _dirty = true;
        }

        public int GetVisualizerMode()
        {
            EnsureInitialized();
            return _visualizerMode;
        }

        public void CycleVisualizerMode()
        {
            EnsureInitialized();
            SetVisualizerMode((_visualizerMode + 1) % VIS_MODE_COUNT);
        }

        public void SetAmbilightPreset(int preset)
        {
            if (ambilightDriver != null)
            {
                ambilightDriver.SetAmbilightPreset(preset);
            }
        }

        public int GetAmbilightPreset()
        {
            if (ambilightDriver != null)
            {
                return ambilightDriver.GetAmbilightPreset();
            }
            return VRVideoRules.AMBILIGHT_SUBTLE;
        }

        public void CycleAmbilightPreset()
        {
            if (ambilightDriver != null)
            {
                ambilightDriver.CycleAmbilightPreset();
            }
        }

        public Texture GetActiveVideoTexture()
        {
            EnsureInitialized();
            _activeVideoTexture = ResolveActiveTexture();
            return _activeVideoTexture;
        }

        private void Update()
        {
            EnsureInitialized();
            Texture activeTex = ResolveActiveTexture();
            _activeVideoTexture = activeTex;
            Texture visCheckTex = (_currentCrossfadeMix > 0.5f && _secondaryDeckTexture != null)
                ? _secondaryDeckTexture
                : activeTex;
            UpdateTargetMix(visCheckTex);

            bool animatingMix = !Mathf.Approximately(_currentVisualizerMix, _targetVisualizerMix);
            if (animatingMix)
            {
                _currentVisualizerMix = Mathf.MoveTowards(
                    _currentVisualizerMix,
                    _targetVisualizerMix,
                    Time.deltaTime * visualizerFadeSpeed);
                _dirty = true;
            }

            if (!Mathf.Approximately(_currentCrossfadeMix, _targetCrossfadeMix))
            {
                _currentCrossfadeMix = Mathf.MoveTowards(
                    _currentCrossfadeMix,
                    _targetCrossfadeMix,
                    Time.deltaTime * _crossfadeSpeed);
                if (Mathf.Abs(_currentCrossfadeMix - _targetCrossfadeMix) <= 0.001f)
                {
                    _currentCrossfadeMix = _targetCrossfadeMix;
                }
                _dirty = true;
            }

            if (!Mathf.Approximately(_currentCurtainMix, _targetCurtainMix))
            {
                _currentCurtainMix = Mathf.MoveTowards(
                    _currentCurtainMix,
                    _targetCurtainMix,
                    Time.deltaTime * _curtainFadeSpeed);
                if (Mathf.Abs(_currentCurtainMix - _targetCurtainMix) <= 0.001f)
                {
                    _currentCurtainMix = _targetCurtainMix;
                }
                _dirty = true;
            }

            if (_dirty || _isPlaying || _currentCrossfadeMix > 0.001f || _currentCurtainMix > 0.001f)
            {
                ApplyToAllScreensWithTexture(activeTex);
                UpdateAmbilightDriver(visCheckTex);
                _dirty = false;
            }
        }

        private Texture ResolveActiveTexture()
        {
            if (!_isPlaying)
            {
                return _customIdleTexture != null ? _customIdleTexture : idleTexture;
            }

            if (_activeBackend == VRVideoRules.BACKEND_AVPRO)
            {
                if (avProTextureProvider != null)
                {
                    if (_avProReadMpb != null)
                    {
                        avProTextureProvider.GetPropertyBlock(_avProReadMpb);
                        Texture mpbTex = _avProReadMpb.GetTexture(_propMainTex);
                        if (mpbTex != null)
                        {
                            return mpbTex;
                        }
                    }

                    if (avProTextureProvider.sharedMaterial != null)
                    {
                        Texture avTex = avProTextureProvider.sharedMaterial.GetTexture(_propMainTex);
                        if (avTex != null)
                        {
                            return avTex;
                        }
                    }
                }
            }
            else if (unityVideoRenderTexture != null)
            {
                return unityVideoRenderTexture;
            }

            return idleTexture;
        }

        private void UpdateTargetMix(Texture activeTex)
        {
            if (!enableAudioVisualizer || !_isPlaying)
            {
                _targetVisualizerMix = 0f;
                return;
            }

            if (_explicitAudioOnly)
            {
                _targetVisualizerMix = 1f;
                return;
            }

            // For AVPro streams without an explicit audio extension (e.g. radio), wait past the
            // startup grace window so normal video streams do not briefly flash the visualizer.
            if (_activeBackend == VRVideoRules.BACKEND_AVPRO &&
                (Time.time - _playbackStartedAt) >= avProFirstFrameGraceSeconds)
            {
                if (activeTex == null || activeTex == idleTexture || activeTex == _customIdleTexture || activeTex.width <= 16 || activeTex.height <= 16)
                {
                    _targetVisualizerMix = 1f;
                    return;
                }
            }

            _targetVisualizerMix = 0f;
        }

        private void ApplyToAllScreens()
        {
            Texture activeTex = ResolveActiveTexture();
            _activeVideoTexture = activeTex;
            ApplyToAllScreensWithTexture(activeTex);
            UpdateAmbilightDriver(activeTex);
        }

        private void UpdateAmbilightDriver(Texture activeTex)
        {
            if (ambilightDriver == null)
            {
                return;
            }

            bool isAvPro = _isPlaying && _activeBackend == VRVideoRules.BACKEND_AVPRO;
            ambilightDriver.UpdateFromScreenState(
                activeTex,
                isAvPro,
                _isPlaying,
                _currentVisualizerMix,
                ambilightAccentColor);
        }

        private Vector4 ResolveAvProTexST()
        {
            if (_isPlaying && _activeBackend == VRVideoRules.BACKEND_AVPRO && avProTextureProvider != null)
            {
                if (_avProReadMpb != null)
                {
                    avProTextureProvider.GetPropertyBlock(_avProReadMpb);
                    Vector4 mpbSt = _avProReadMpb.GetVector(_propMainTexST);
                    if (Mathf.Abs(mpbSt.x) > 0.001f && Mathf.Abs(mpbSt.y) > 0.001f)
                    {
                        return mpbSt;
                    }
                }

                if (avProTextureProvider.sharedMaterial != null)
                {
                    Vector4 matSt = avProTextureProvider.sharedMaterial.GetVector(_propMainTexST);
                    if (Mathf.Abs(matSt.x) > 0.001f && Mathf.Abs(matSt.y) > 0.001f)
                    {
                        return matSt;
                    }
                }
            }

            return new Vector4(1f, 1f, 0f, 0f);
        }

        private void ApplyToAllScreensWithTexture(Texture activeTex)
        {
            if (_mpb == null)
            {
                return;
            }

            float isAvProFlag = (_isPlaying && _activeBackend == VRVideoRules.BACKEND_AVPRO) ? 1f : 0f;
            float isPlayingFlag = _isPlaying ? 1f : 0f;
            float hasIdleTexFlag = (!_isPlaying && activeTex != null) ? 1f : 0f;
            bool hasCover = _coverTexture != null;
            Vector4 avProTexSt = ResolveAvProTexST();
            float effectiveBrightness = Mathf.Clamp(_brightness * _showBrightnessMultiplier, 0f, 2f);
            float secondaryAvProFlag = _secondaryDeckIsAvPro ? 1f : 0f;

            Vector4 idleBrandingSt = new Vector4(1f, 1f, 0f, 0f);
            if (_customIdleTexture != null && _idleBrandingLayout == VRVideoRules.BRANDING_LAYOUT_ATLAS_2048)
            {
                float sx;
                float sy;
                float ox;
                float oy;
                VRVideoRules.GetBrandingSlotUvRect(
                    VRVideoRules.BRANDING_LAYOUT_ATLAS_2048,
                    VRVideoRules.BRANDING_SLOT_POSTER,
                    out sx,
                    out sy,
                    out ox,
                    out oy);
                idleBrandingSt = new Vector4(sx, sy, ox, oy);
            }

            if (screenRenderers != null)
            {
                for (int i = 0; i < screenRenderers.Length; i++)
                {
                    Renderer r = screenRenderers[i];
                    if (r == null) continue;

                    Vector3 lossy = r.transform.lossyScale;
                    float screenAspect = Mathf.Abs(lossy.x) / Mathf.Max(0.001f, Mathf.Abs(lossy.y));

                    r.GetPropertyBlock(_mpb);
                    if (activeTex != null)
                    {
                        _mpb.SetTexture(_propMainTex, activeTex);
                    }
                    if (hasCover)
                    {
                        _mpb.SetTexture(_propCoverTex, _coverTexture);
                    }
                    _mpb.SetFloat(_propHasCoverTex, hasCover ? 1f : 0f);
                    _mpb.SetFloat(_propHasIdleTex, hasIdleTexFlag);
                    _mpb.SetVector(_propIdleBrandingST, idleBrandingSt);
                    _mpb.SetFloat(_propIsAvPro, isAvProFlag);
                    _mpb.SetVector(_propAvProTexST, avProTexSt);
                    _mpb.SetFloat(_propScreenAspect, screenAspect);
                    _mpb.SetFloat(_propVisualizerMix, _currentVisualizerMix);
                    _mpb.SetFloat(_propVisualizerMode, (float)_visualizerMode);
                    _mpb.SetFloat(_propStereoMode, (float)_stereoMode);
                    _mpb.SetFloat(_propAspectMode, (float)_aspectMode);
                    _mpb.SetFloat(_propBrightness, effectiveBrightness);
                    _mpb.SetFloat(_propGamma, _gamma);
                    _mpb.SetFloat(_propIsPlaying, isPlayingFlag);
                    _mpb.SetFloat(_propProgress, _playbackProgress);
                    if (_secondaryDeckTexture != null)
                    {
                        _mpb.SetTexture(_propSecondaryTex, _secondaryDeckTexture);
                    }
                    _mpb.SetFloat(_propSecondaryIsAvPro, secondaryAvProFlag);
                    _mpb.SetVector(_propSecondaryTexST, _secondaryDeckTexST);
                    _mpb.SetFloat(_propCrossfadeMix, _currentCrossfadeMix);
                    _mpb.SetFloat(_propCurtainMix, _currentCurtainMix);
                    r.SetPropertyBlock(_mpb);
                }
            }

            if (secondaryScreens != null)
            {
                bool useChannel2 = IsSecondaryChannel2Active();
                for (int i = 0; i < secondaryScreens.Length; i++)
                {
                    Renderer sr = secondaryScreens[i];
                    if (sr == null) continue;

                    Vector3 lossy = sr.transform.lossyScale;
                    float screenAspect = Mathf.Abs(lossy.x) / Mathf.Max(0.001f, Mathf.Abs(lossy.y));
                    int effectiveAspect = GetEffectiveSecondaryAspectMode(i);

                    sr.GetPropertyBlock(_mpb);
                    if (useChannel2)
                    {
                        _mpb.SetTexture(_propMainTex, _channel2Texture);
                        _mpb.SetFloat(_propHasCoverTex, 0f);
                        _mpb.SetFloat(_propHasIdleTex, 0f);
                        _mpb.SetVector(_propIdleBrandingST, new Vector4(1f, 1f, 0f, 0f));
                        _mpb.SetFloat(_propIsAvPro, 0f);
                        _mpb.SetVector(_propAvProTexST, new Vector4(1f, 1f, 0f, 0f));
                        _mpb.SetFloat(_propScreenAspect, screenAspect);
                        _mpb.SetFloat(_propVisualizerMix, 0f);
                        _mpb.SetFloat(_propVisualizerMode, (float)_visualizerMode);
                        _mpb.SetFloat(_propStereoMode, (float)STEREO_2D);
                        _mpb.SetFloat(_propAspectMode, (float)effectiveAspect);
                        _mpb.SetFloat(_propBrightness, effectiveBrightness);
                        _mpb.SetFloat(_propGamma, _gamma);
                        _mpb.SetFloat(_propIsPlaying, 1f);
                        _mpb.SetFloat(_propProgress, 0f);
                        _mpb.SetFloat(_propCrossfadeMix, 0f);
                        _mpb.SetFloat(_propCurtainMix, _currentCurtainMix);
                    }
                    else
                    {
                        if (activeTex != null)
                        {
                            _mpb.SetTexture(_propMainTex, activeTex);
                        }
                        if (hasCover)
                        {
                            _mpb.SetTexture(_propCoverTex, _coverTexture);
                        }
                        _mpb.SetFloat(_propHasCoverTex, hasCover ? 1f : 0f);
                        _mpb.SetFloat(_propHasIdleTex, hasIdleTexFlag);
                        _mpb.SetVector(_propIdleBrandingST, idleBrandingSt);
                        _mpb.SetFloat(_propIsAvPro, isAvProFlag);
                        _mpb.SetVector(_propAvProTexST, avProTexSt);
                        _mpb.SetFloat(_propScreenAspect, screenAspect);
                        _mpb.SetFloat(_propVisualizerMix, _currentVisualizerMix);
                        _mpb.SetFloat(_propVisualizerMode, (float)_visualizerMode);
                        _mpb.SetFloat(_propStereoMode, (float)_stereoMode);
                        _mpb.SetFloat(_propAspectMode, (float)effectiveAspect);
                        _mpb.SetFloat(_propBrightness, effectiveBrightness);
                        _mpb.SetFloat(_propGamma, _gamma);
                        _mpb.SetFloat(_propIsPlaying, isPlayingFlag);
                        _mpb.SetFloat(_propProgress, _playbackProgress);
                        if (_secondaryDeckTexture != null)
                        {
                            _mpb.SetTexture(_propSecondaryTex, _secondaryDeckTexture);
                        }
                        _mpb.SetFloat(_propSecondaryIsAvPro, secondaryAvProFlag);
                        _mpb.SetVector(_propSecondaryTexST, _secondaryDeckTexST);
                        _mpb.SetFloat(_propCrossfadeMix, _currentCrossfadeMix);
                        _mpb.SetFloat(_propCurtainMix, _currentCurtainMix);
                    }
                    sr.SetPropertyBlock(_mpb);
                }
            }

            if (visualizerOnlyRenderers != null)
            {
                for (int i = 0; i < visualizerOnlyRenderers.Length; i++)
                {
                    Renderer vr = visualizerOnlyRenderers[i];
                    if (vr == null) continue;

                    Vector3 lossy = vr.transform.lossyScale;
                    float towerAspect = Mathf.Abs(lossy.x) / Mathf.Max(0.001f, Mathf.Abs(lossy.y));

                    vr.GetPropertyBlock(_mpb);
                    _mpb.SetFloat(_propHasCoverTex, 0f);
                    _mpb.SetFloat(_propHasIdleTex, 0f);
                    _mpb.SetVector(_propIdleBrandingST, new Vector4(1f, 1f, 0f, 0f));
                    _mpb.SetFloat(_propIsAvPro, 0f);
                    _mpb.SetVector(_propAvProTexST, new Vector4(1f, 1f, 0f, 0f));
                    _mpb.SetFloat(_propScreenAspect, towerAspect);
                    _mpb.SetFloat(_propVisualizerMix, 1.0f);
                    _mpb.SetFloat(_propVisualizerMode, (float)_visualizerMode);
                    _mpb.SetFloat(_propStereoMode, (float)STEREO_2D);
                    _mpb.SetFloat(_propAspectMode, (float)ASPECT_AUTO);
                    _mpb.SetFloat(_propBrightness, effectiveBrightness);
                    _mpb.SetFloat(_propGamma, _gamma);
                    _mpb.SetFloat(_propIsPlaying, isPlayingFlag);
                    _mpb.SetFloat(_propProgress, _playbackProgress);
                    _mpb.SetFloat(_propCrossfadeMix, 0f);
                    _mpb.SetFloat(_propCurtainMix, 0f);
                    vr.SetPropertyBlock(_mpb);
                }
            }
        }
    }
}
