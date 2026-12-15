using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Drop-in zero-code Creator Event-API lighting & atmosphere controller (v2.0.0 / v2.7.0).
    /// Add this component to VRVideoPlayerCore.creatorEventListeners[] to smoothly dim
    /// house lights and emissive fixtures during cinema video playback, shift to club lighting during audio-only
    /// sessions, toggle mode-specific props/curtains/rings, and drive Animator bool parameters.
    /// Runs at zero idle Update cost once light transitions settle.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoCinemaLightingHook : UdonSharpBehaviour
    {
        [Header("Core Reference")]
        [Tooltip("VRVideoPlayerCore to query for active playback & media type state.")]
        public VRVideoPlayerCore core;

        [Header("House Lights (Smooth Dimming)")]
        [Tooltip("Scene lights smoothly interpolated between idle, audio club, and cinema video intensities.")]
        public Light[] houseLights;

        public float idleIntensity = 1.0f;
        public float audioClubIntensity = 0.55f;
        public float cinemaVideoIntensity = 0.18f;
        public float transitionSpeed = 1.5f;

        [Header("Optional Emissive House Fixtures (Smooth MPB Dimming)")]
        [Tooltip("Optional emissive renderers (wall sconces, ceiling coves, starlights) smoothly scaled alongside houseLights via MaterialPropertyBlock.")]
        public Renderer[] houseEmissiveRenderers;

        [Range(0f, 2f)] public float emissiveIdleMultiplier = 1.0f;
        [Range(0f, 1f)] public float emissiveAudioMultiplier = 0.35f;
        [Range(0f, 1f)] public float emissiveVideoMultiplier = 0.03f;

        [Header("Optional Mode-Driven Objects")]
        [Tooltip("GameObjects enabled only during video/live playback (e.g., cinema exit strips, curtains).")]
        public GameObject[] enableOnVideo;

        [Tooltip("GameObjects enabled only during audio-only club/music playback (e.g., disco rings, stage accents).")]
        public GameObject[] enableOnAudioClub;

        [Tooltip("GameObjects enabled only when playback is idle or paused.")]
        public GameObject[] enableOnIdle;

        [Header("Optional Animator Integration")]
        public Animator targetAnimator;
        public string videoPlayingBoolParam = "isVideoPlaying";
        public string audioClubBoolParam = "isAudioClubMode";

        private float _currentIntensity = 1.0f;
        private float _targetIntensity = 1.0f;
        private float _currentEmissiveMult = 1.0f;
        private float _targetEmissiveMult = 1.0f;
        private bool _isTransitioning = false;

        private bool _mpbInitialized = false;
        private MaterialPropertyBlock _mpb;
        private int _propColor;
        private int _propEmissionColor;
        private Color[] _baseColors;
        private Color[] _baseEmissions;
        private bool[] _hasColorProp;
        private bool[] _hasEmissionProp;

        private void Start()
        {
            EnsureEmissiveCacheInitialized();
            _currentIntensity = idleIntensity;
            _targetIntensity = idleIntensity;
            _currentEmissiveMult = emissiveIdleMultiplier;
            _targetEmissiveMult = emissiveIdleMultiplier;
            RefreshLightingState(true);
        }

        private void Update()
        {
            if (!_isTransitioning)
            {
                return;
            }

            float speed = transitionSpeed > 0.05f ? transitionSpeed : 1.5f;
            float maxDelta = Mathf.Abs(idleIntensity - cinemaVideoIntensity);
            float emissiveDelta = Mathf.Abs(emissiveIdleMultiplier - emissiveVideoMultiplier);
            float emissiveSpeed = maxDelta > 0.001f ? speed * (emissiveDelta / maxDelta) : speed;

            _currentIntensity = Mathf.MoveTowards(_currentIntensity, _targetIntensity, Time.deltaTime * speed);
            _currentEmissiveMult = Mathf.MoveTowards(_currentEmissiveMult, _targetEmissiveMult, Time.deltaTime * (emissiveSpeed > 0.05f ? emissiveSpeed : speed));

            ApplyLightIntensities(_currentIntensity);
            ApplyEmissiveMultiplier(_currentEmissiveMult);

            if (Mathf.Abs(_currentIntensity - _targetIntensity) <= 0.001f &&
                Mathf.Abs(_currentEmissiveMult - _targetEmissiveMult) <= 0.001f)
            {
                _currentIntensity = _targetIntensity;
                _currentEmissiveMult = _targetEmissiveMult;
                ApplyLightIntensities(_currentIntensity);
                ApplyEmissiveMultiplier(_currentEmissiveMult);
                _isTransitioning = false;
            }
        }

        // ---- Public Creator Event-API Handlers ----

        public void OnVRVideoTrackStarted()
        {
            RefreshLightingState(false);
        }

        public void OnVRVideoPlaybackStateChanged()
        {
            RefreshLightingState(false);
        }

        public void OnVRVideoAudioModeChanged()
        {
            RefreshLightingState(false);
        }

        public void OnVRVideoEventSyncChanged()
        {
            RefreshLightingState(false);
        }

        public float GetCurrentIntensity()
        {
            return _currentIntensity;
        }

        public float GetTargetIntensity()
        {
            return _targetIntensity;
        }

        private void RefreshLightingState(bool instant)
        {
            bool isPlaying = core != null && core.IsPlaying();
            int mediaType = core != null ? core.GetActiveMediaType() : VRVideoRules.MEDIA_VIDEO;
            bool isAudioClub = isPlaying && mediaType == VRVideoRules.MEDIA_AUDIO;
            bool isVideoPlaying = isPlaying && mediaType != VRVideoRules.MEDIA_AUDIO;
            bool isIdle = !isPlaying;

            if (isVideoPlaying)
            {
                _targetIntensity = cinemaVideoIntensity;
                _targetEmissiveMult = emissiveVideoMultiplier;
            }
            else if (isAudioClub)
            {
                _targetIntensity = audioClubIntensity;
                _targetEmissiveMult = emissiveAudioMultiplier;
            }
            else
            {
                _targetIntensity = idleIntensity;
                _targetEmissiveMult = emissiveIdleMultiplier;
            }

            if (instant)
            {
                _currentIntensity = _targetIntensity;
                _currentEmissiveMult = _targetEmissiveMult;
                _isTransitioning = false;
                ApplyLightIntensities(_currentIntensity);
                ApplyEmissiveMultiplier(_currentEmissiveMult);
            }
            else if (Mathf.Abs(_currentIntensity - _targetIntensity) > 0.001f ||
                     Mathf.Abs(_currentEmissiveMult - _targetEmissiveMult) > 0.001f)
            {
                _isTransitioning = true;
            }

            SetObjectsActive(enableOnVideo, isVideoPlaying);
            SetObjectsActive(enableOnAudioClub, isAudioClub);
            SetObjectsActive(enableOnIdle, isIdle);

            if (targetAnimator != null)
            {
                if (!string.IsNullOrEmpty(videoPlayingBoolParam))
                {
                    targetAnimator.SetBool(videoPlayingBoolParam, isVideoPlaying);
                }
                if (!string.IsNullOrEmpty(audioClubBoolParam))
                {
                    targetAnimator.SetBool(audioClubBoolParam, isAudioClub);
                }
            }
        }

        private void ApplyLightIntensities(float intensity)
        {
            if (houseLights == null) return;
            float clamped = intensity < 0f ? 0f : intensity;
            for (int i = 0; i < houseLights.Length; i++)
            {
                if (houseLights[i] != null)
                {
                    houseLights[i].intensity = clamped;
                }
            }
        }

        private void EnsureEmissiveCacheInitialized()
        {
            if (_mpbInitialized) return;
            _mpb = new MaterialPropertyBlock();
            _propColor = VRCShader.PropertyToID("_Color");
            _propEmissionColor = VRCShader.PropertyToID("_EmissionColor");

            int count = houseEmissiveRenderers != null ? houseEmissiveRenderers.Length : 0;
            _baseColors = new Color[count];
            _baseEmissions = new Color[count];
            _hasColorProp = new bool[count];
            _hasEmissionProp = new bool[count];

            for (int i = 0; i < count; i++)
            {
                Renderer r = houseEmissiveRenderers[i];
                if (r == null) continue;
                Material[] mats = r.sharedMaterials;
                if (mats == null || mats.Length == 0) continue;

                for (int m = 0; m < mats.Length; m++)
                {
                    Material mat = mats[m];
                    if (mat == null) continue;
                    if (mat.IsKeywordEnabled("_EMISSION") && mat.HasProperty(_propEmissionColor))
                    {
                        Color em = mat.GetColor(_propEmissionColor);
                        if (em.r > 0.001f || em.g > 0.001f || em.b > 0.001f)
                        {
                            _hasEmissionProp[i] = true;
                            _baseEmissions[i] = em;
                            break;
                        }
                    }
                }

                if (!_hasEmissionProp[i])
                {
                    Material primaryMat = r.sharedMaterial;
                    if (primaryMat != null && primaryMat.HasProperty(_propColor))
                    {
                        _hasColorProp[i] = true;
                        _baseColors[i] = primaryMat.GetColor(_propColor);
                    }
                }
            }
            _mpbInitialized = true;
        }

        private void ApplyEmissiveMultiplier(float multiplier)
        {
            if (houseEmissiveRenderers == null || houseEmissiveRenderers.Length == 0) return;
            EnsureEmissiveCacheInitialized();

            float m = multiplier < 0f ? 0f : multiplier;
            int count = houseEmissiveRenderers.Length;
            for (int i = 0; i < count; i++)
            {
                Renderer r = houseEmissiveRenderers[i];
                if (r == null) continue;
                if (!_hasColorProp[i] && !_hasEmissionProp[i]) continue;

                r.GetPropertyBlock(_mpb);
                if (_hasColorProp[i])
                {
                    Color c = _baseColors[i];
                    _mpb.SetColor(_propColor, new Color(c.r * m, c.g * m, c.b * m, c.a));
                }
                if (_hasEmissionProp[i])
                {
                    Color e = _baseEmissions[i];
                    _mpb.SetColor(_propEmissionColor, new Color(e.r * m, e.g * m, e.b * m, e.a));
                }
                r.SetPropertyBlock(_mpb);
            }
        }

        private static void SetObjectsActive(GameObject[] targets, bool active)
        {
            if (targets == null) return;
            for (int i = 0; i < targets.Length; i++)
            {
                if (targets[i] != null && targets[i].activeSelf != active)
                {
                    targets[i].SetActive(active);
                }
            }
        }
    }
}
