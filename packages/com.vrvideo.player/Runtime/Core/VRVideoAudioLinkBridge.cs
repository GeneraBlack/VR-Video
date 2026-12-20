using UdonSharp;
using UnityEngine;

namespace VRVideo
{
    /// <summary>
    /// Soft-coupled AudioLink bridge & speaker controller.
    /// Zero hard compile-time dependency on com.llealloo.audiolink so worlds work
    /// cleanly with AudioLink 0.3.x, AudioLink 1.x, or without AudioLink installed.
    /// Verified against local AudioLink 0.3.1 Runtime/Scripts/AudioLink.cs:
    /// public AudioSource audioSource; public void UpdateSettings().
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoAudioLinkBridge : UdonSharpBehaviour
    {
        [Header("AudioLink (Optional)")]
        [Tooltip("Drag your scene's AudioLink UdonBehaviour here (optional).")]
        public UdonSharpBehaviour audioLinkBehaviour;

        [Header("Player Audio Sources")]
        [Tooltip("AudioSource fed by VRCUnityVideoPlayer.")]
        public AudioSource unityVideoAudioSource;

        [Tooltip("Primary AudioSource fed by VRCAVProVideoSpeaker (if assigned).")]
        public AudioSource avProAudioSource;

        [Tooltip("Optional AudioSource for Dual-Deck B seamless crossfading.")]
        public AudioSource audioSourceDeckB;

        [Tooltip("Additional world speaker AudioSources controlled by player volume/mute.")]
        public AudioSource[] extraSpeakers;

        [Header("Initial Volume")]
        [Range(0f, 1f)]
        public float volume = 0.7f;
        public bool isMuted = false;

        [Header("Spatial Audio")]
        [Tooltip("False = Global 2D audio (spatialBlend 0.0), True = 3D spatialized audio (spatialBlend 0.85).")]
        public bool spatialAudio = false;

        [Header("Smooth Fade & Audio Zones (v2.0.0)")]
        [Tooltip("Duration in seconds for smooth audio fade-in/out on track start, resume, or pause.")]
        public float audioFadeDurationSeconds = 0.6f;

        private const float SPATIAL_BLEND_2D = 0f;
        private const float SPATIAL_BLEND_3D = 0.85f;
        private const float HOST_DUCK_GAIN = 0.25f;
        private const float HOST_DUCK_FADE_SECONDS = 0.35f;

        private AudioSource _activeSource;
        private float _fadeGain = 1.0f;
        private float _targetFadeGain = 1.0f;
        private float _zoneVolumeMultiplier = 1.0f;
        private bool _isFading = false;
        private bool _hostDucking = false;
        private float _duckGain = 1.0f;
        private float _targetDuckGain = 1.0f;
        private bool _isDuckFading = false;
        private float _crossfadeMix = 0.0f;

        private void Start()
        {
            if (_activeSource == null)
            {
                _activeSource = unityVideoAudioSource != null ? unityVideoAudioSource : avProAudioSource;
            }
            ApplyVolume();
            ApplySpatialAudio();
            SyncAudioLinkSource();
        }

        private void Update()
        {
            if (!_isFading && !_isDuckFading)
            {
                return;
            }

            if (_isFading)
            {
                _fadeGain = VRVideoRules.ComputeFadeGain(_fadeGain, _targetFadeGain, Time.deltaTime, audioFadeDurationSeconds);
                if (Mathf.Abs(_fadeGain - _targetFadeGain) <= 0.0005f)
                {
                    _fadeGain = _targetFadeGain;
                    _isFading = false;
                }
            }

            if (_isDuckFading)
            {
                _duckGain = VRVideoRules.ComputeFadeGain(_duckGain, _targetDuckGain, Time.deltaTime, HOST_DUCK_FADE_SECONDS);
                if (Mathf.Abs(_duckGain - _targetDuckGain) <= 0.0005f)
                {
                    _duckGain = _targetDuckGain;
                    _isDuckFading = false;
                }
            }

            ApplyVolume();
        }

        public AudioSource GetActiveAudioSource()
        {
            return _activeSource;
        }

        public bool HasActiveAudioLink()
        {
            return audioLinkBehaviour != null && audioLinkBehaviour.gameObject.activeInHierarchy && audioLinkBehaviour.enabled;
        }

        public bool IsLocalAudioMuted()
        {
            return isMuted || volume <= 0.001f;
        }

        public void SetActiveBackend(int backendId)
        {
            if (backendId == VRVideoRules.BACKEND_UNITY && unityVideoAudioSource != null)
            {
                _activeSource = unityVideoAudioSource;
            }
            else if (backendId == VRVideoRules.BACKEND_AVPRO && avProAudioSource != null)
            {
                _activeSource = avProAudioSource;
            }
            else if (unityVideoAudioSource != null)
            {
                _activeSource = unityVideoAudioSource;
            }
            else
            {
                _activeSource = avProAudioSource;
            }

            SyncAudioLinkSource();
        }

        public void SetVolume(float newVolume)
        {
            volume = VRVideoRules.ClampVolume(newVolume);
            ApplyVolume();
        }

        public void SetMuted(bool muted)
        {
            isMuted = muted;
            ApplyVolume();
        }

        public void ToggleMute()
        {
            isMuted = !isMuted;
            ApplyVolume();
        }

        public void SetSpatialAudio(bool spatial)
        {
            spatialAudio = spatial;
            ApplySpatialAudio();
        }

        public bool IsSpatialAudio()
        {
            return spatialAudio;
        }

        public void ToggleSpatialAudio()
        {
            spatialAudio = !spatialAudio;
            ApplySpatialAudio();
        }

        public void TriggerFadeIn()
        {
            if (audioFadeDurationSeconds <= 0.001f)
            {
                _fadeGain = 1.0f;
                _targetFadeGain = 1.0f;
                _isFading = false;
                ApplyVolume();
                return;
            }

            _fadeGain = 0.0f;
            _targetFadeGain = 1.0f;
            _isFading = true;
            ApplyVolume();
        }

        public void TriggerFadeOut()
        {
            if (audioFadeDurationSeconds <= 0.001f)
            {
                _fadeGain = 0.0f;
                _targetFadeGain = 0.0f;
                _isFading = false;
                ApplyVolume();
                return;
            }

            _targetFadeGain = 0.0f;
            _isFading = true;
        }

        public void SetZoneVolumeMultiplier(float mult)
        {
            _zoneVolumeMultiplier = VRVideoRules.ClampVolume(mult);
            ApplyVolume();
        }

        public float GetZoneVolumeMultiplier()
        {
            return _zoneVolumeMultiplier;
        }

        public float GetCurrentFadeGain()
        {
            return _fadeGain;
        }

        public void SetHostDucking(bool active)
        {
            _hostDucking = active;
            _targetDuckGain = active ? HOST_DUCK_GAIN : 1.0f;
            if (!Mathf.Approximately(_duckGain, _targetDuckGain))
            {
                _isDuckFading = true;
            }
            else
            {
                _duckGain = _targetDuckGain;
                _isDuckFading = false;
                ApplyVolume();
            }
        }

        public bool IsHostDucking()
        {
            return _hostDucking;
        }

        public float GetHostDuckMultiplier()
        {
            return _duckGain;
        }

        public void SetCrossfadeMix(float mix)
        {
            float clamped = Mathf.Clamp01(mix);
            if (!Mathf.Approximately(_crossfadeMix, clamped))
            {
                _crossfadeMix = clamped;
                ApplyVolume();
            }
        }

        public float GetCrossfadeMix()
        {
            return _crossfadeMix;
        }

        private void ApplyVolume()
        {
            float baseEffective = isMuted ? 0f : VRVideoRules.ClampVolume(volume * _zoneVolumeMultiplier * _fadeGain * _duckGain);
            float deckAGain = audioSourceDeckB != null ? Mathf.Cos(_crossfadeMix * (Mathf.PI * 0.5f)) : 1.0f;
            float deckBGain = audioSourceDeckB != null ? Mathf.Sin(_crossfadeMix * (Mathf.PI * 0.5f)) : 0.0f;
            float effectiveA = isMuted ? 0f : VRVideoRules.ClampVolume(baseEffective * deckAGain);
            float effectiveB = isMuted ? 0f : VRVideoRules.ClampVolume(baseEffective * deckBGain);

            if (unityVideoAudioSource != null)
            {
                unityVideoAudioSource.volume = effectiveA;
                unityVideoAudioSource.mute = isMuted;
            }

            if (avProAudioSource != null)
            {
                avProAudioSource.volume = effectiveA;
                avProAudioSource.mute = isMuted;
            }

            if (audioSourceDeckB != null)
            {
                audioSourceDeckB.volume = effectiveB;
                audioSourceDeckB.mute = isMuted;
            }

            if (extraSpeakers != null)
            {
                for (int i = 0; i < extraSpeakers.Length; i++)
                {
                    if (extraSpeakers[i] != null)
                    {
                        extraSpeakers[i].volume = baseEffective;
                        extraSpeakers[i].mute = isMuted;
                    }
                }
            }
        }

        private void ApplySpatialAudio()
        {
            float blend = spatialAudio ? SPATIAL_BLEND_3D : SPATIAL_BLEND_2D;

            if (unityVideoAudioSource != null)
            {
                unityVideoAudioSource.spatialBlend = blend;
            }

            if (avProAudioSource != null)
            {
                avProAudioSource.spatialBlend = blend;
            }

            if (audioSourceDeckB != null)
            {
                audioSourceDeckB.spatialBlend = blend;
            }

            if (extraSpeakers != null)
            {
                for (int i = 0; i < extraSpeakers.Length; i++)
                {
                    if (extraSpeakers[i] != null)
                    {
                        extraSpeakers[i].spatialBlend = blend;
                    }
                }
            }
        }

        private void SyncAudioLinkSource()
        {
            if (audioLinkBehaviour == null || _activeSource == null)
            {
                return;
            }

            audioLinkBehaviour.SetProgramVariable("audioSource", _activeSource);
            audioLinkBehaviour.SendCustomEvent("UpdateSettings");
        }
    }
}
