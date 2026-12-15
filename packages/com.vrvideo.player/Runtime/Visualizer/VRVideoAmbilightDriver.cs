using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// 100% GPU real-time Ambilight / Room-Glow driver (Quest-safe: zero ReadPixels, zero extra cameras).
    /// Synchronizes any number of room wall/trim/frame MeshRenderers (using VRVideo/Ambilight shader)
    /// via a single reused MaterialPropertyBlock from the active video texture or audio visualizer state.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoAmbilightDriver : UdonSharpBehaviour
    {
        public const int PRESET_OFF = 0;
        public const int PRESET_SUBTLE = 1;
        public const int PRESET_VIVID = 2;
        public const int PRESET_COUNT = 3;

        [Header("Target Ambilight Surfaces")]
        [Tooltip("Room walls, stage trims, or glow frames using the VRVideo/Ambilight shader.")]
        public Renderer[] ambilightRenderers;

        [Tooltip("Optional VRVideoPlayerCore when subscribed via creatorEventListeners[].")]
        public VRVideoPlayerCore core;

        [Header("Ambilight Presets (0=Off, 1=Subtle, 2=Vivid)")]
        [Range(0, 2)]
        public int defaultPreset = PRESET_SUBTLE;

        [Range(0f, 2f)]
        public float subtleIntensity = 0.65f;

        [Range(0f, 2f)]
        public float vividIntensity = 1.45f;

        [Tooltip("Smooth intensity fade speed when toggling presets.")]
        public float fadeSpeed = 4f;

        private MaterialPropertyBlock _mpb;
        private bool _initialized = false;
        private int _preset = PRESET_SUBTLE;
        private float _targetIntensity = 0.65f;
        private float _currentIntensity = 0.65f;
        private bool _dirty = true;

        private Texture _lastActiveTex;
        private bool _lastIsAvPro = false;
        private bool _lastIsPlaying = false;
        private float _lastVisualizerMix = 0f;
        private Color _lastAccentColor = new Color(0.12f, 0.78f, 1.0f, 1.0f);

        private int _propMainTex;
        private int _propIsAvPro;
        private int _propIsPlaying;
        private int _propVisualizerMix;
        private int _propAccentColor;
        private int _propAmbilightIntensity;

        private void Start()
        {
            EnsureInitialized();
            if (core != null)
            {
                SetAmbilightPreset(core.GetAmbilightPreset());
            }
            ApplyToRenderers();
            _dirty = false;
        }

        private void Update()
        {
            if (!_initialized)
            {
                return;
            }

            bool animating = !Mathf.Approximately(_currentIntensity, _targetIntensity);
            if (animating)
            {
                _currentIntensity = Mathf.MoveTowards(
                    _currentIntensity,
                    _targetIntensity,
                    Time.deltaTime * fadeSpeed);
                _dirty = true;
            }

            if (_dirty)
            {
                ApplyToRenderers();
                _dirty = false;
            }
        }

        public void OnVRVideoAmbilightPresetChanged()
        {
            if (core != null)
            {
                SetAmbilightPreset(core.GetAmbilightPreset());
            }
        }

        public void SetAmbilightPreset(int preset)
        {
            EnsureInitialized();
            int clamped = VRVideoRules.ClampAmbilightPreset(preset);
            if (_preset == clamped)
            {
                return;
            }

            _preset = clamped;
            _targetIntensity = GetIntensityForPreset(_preset);
            _dirty = true;
        }

        public int GetAmbilightPreset()
        {
            EnsureInitialized();
            return _preset;
        }

        public void CycleAmbilightPreset()
        {
            EnsureInitialized();
            SetAmbilightPreset(VRVideoRules.CycleAmbilightPreset(_preset));
        }

        public string GetAmbilightPresetLabel()
        {
            EnsureInitialized();
            return VRVideoRules.GetAmbilightPresetLabel(_preset);
        }

        public void UpdateFromScreenState(
            Texture activeTex,
            bool isAvPro,
            bool isPlaying,
            float visualizerMix,
            Color accentColor)
        {
            EnsureInitialized();

            _lastActiveTex = activeTex;
            _lastIsAvPro = isAvPro;
            _lastIsPlaying = isPlaying;
            _lastVisualizerMix = Mathf.Clamp01(visualizerMix);
            _lastAccentColor = accentColor;

            if (!Mathf.Approximately(_currentIntensity, _targetIntensity))
            {
                _currentIntensity = Mathf.MoveTowards(
                    _currentIntensity,
                    _targetIntensity,
                    Time.deltaTime * fadeSpeed);
            }

            ApplyToRenderers();
            _dirty = !Mathf.Approximately(_currentIntensity, _targetIntensity);
        }

        private void EnsureInitialized()
        {
            if (_initialized)
            {
                return;
            }

            _mpb = new MaterialPropertyBlock();
            _propMainTex = VRCShader.PropertyToID("_MainTex");
            _propIsAvPro = VRCShader.PropertyToID("_IsAVPro");
            _propIsPlaying = VRCShader.PropertyToID("_VRV_IsPlaying");
            _propVisualizerMix = VRCShader.PropertyToID("_VisualizerMix");
            _propAccentColor = VRCShader.PropertyToID("_AccentColor");
            _propAmbilightIntensity = VRCShader.PropertyToID("_AmbilightIntensity");

            int clampedDefault = defaultPreset;
            if (clampedDefault < PRESET_OFF) clampedDefault = PRESET_OFF;
            if (clampedDefault >= PRESET_COUNT) clampedDefault = PRESET_COUNT - 1;

            _preset = clampedDefault;
            _targetIntensity = GetIntensityForPreset(_preset);
            _currentIntensity = _targetIntensity;
            _initialized = true;
        }

        private float GetIntensityForPreset(int preset)
        {
            if (preset == PRESET_OFF) return 0f;
            if (preset == PRESET_VIVID) return Mathf.Clamp(vividIntensity, 0f, 2f);
            return Mathf.Clamp(subtleIntensity, 0f, 2f);
        }

        private void ApplyToRenderers()
        {
            if (ambilightRenderers == null || _mpb == null)
            {
                return;
            }

            float isAvProFlag = _lastIsAvPro ? 1f : 0f;
            float isPlayingFlag = _lastIsPlaying ? 1f : 0f;
            float clampedIntensity = Mathf.Clamp(_currentIntensity, 0f, 2f);

            for (int i = 0; i < ambilightRenderers.Length; i++)
            {
                Renderer r = ambilightRenderers[i];
                if (r == null) continue;

                r.GetPropertyBlock(_mpb);
                if (_lastActiveTex != null)
                {
                    _mpb.SetTexture(_propMainTex, _lastActiveTex);
                }
                _mpb.SetFloat(_propIsAvPro, isAvProFlag);
                _mpb.SetFloat(_propIsPlaying, isPlayingFlag);
                _mpb.SetFloat(_propVisualizerMix, _lastVisualizerMix);
                _mpb.SetColor(_propAccentColor, _lastAccentColor);
                _mpb.SetFloat(_propAmbilightIntensity, clampedIntensity);
                r.SetPropertyBlock(_mpb);
            }
        }
    }
}
