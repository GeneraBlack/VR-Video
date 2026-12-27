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
        private AudioSource _lastSyncedAudioSource;
        private int _activeBackend = VRVideoRules.BACKEND_AVPRO;
        private float _fadeGain = 1.0f;
        private float _targetFadeGain = 1.0f;
        private float _activeFadeDuration = 0.6f;
        private float _zoneVolumeMultiplier = 1.0f;
        private bool _isFading = false;
        private bool _hostDucking = false;
        private float _duckGain = 1.0f;
        private float _targetDuckGain = 1.0f;
        private bool _isDuckFading = false;
        private float _smoothedVolume = 0.7f;
        private float _targetVolume = 0.7f;
        private float _volumeFadeDuration = 0.25f;
        private bool _isVolumeFading = false;

        private void Start()
        {
            if (_activeSource == null)
            {
                _activeSource = ResolveSourceForBackend(_activeBackend);
            }
            _smoothedVolume = VRVideoRules.ClampVolume(volume);
            _targetVolume = _smoothedVolume;
            _activeFadeDuration = audioFadeDurationSeconds;
            ApplyVolume();
            ApplySpatialAudio();
            SyncAudioLinkSource();
        }

        private void Update()
        {
            if (!_isFading && !_isDuckFading && !_isVolumeFading)
            {
                return;
            }

            if (_isFading)
            {
                _fadeGain = VRVideoRules.ComputeFadeGain(_fadeGain, _targetFadeGain, Time.deltaTime, _activeFadeDuration);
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

            if (_isVolumeFading)
            {
                _smoothedVolume = VRVideoRules.ComputeFadeGain(_smoothedVolume, _targetVolume, Time.deltaTime, _volumeFadeDuration);
                if (Mathf.Abs(_smoothedVolume - _targetVolume) <= 0.0005f)
                {
                    _smoothedVolume = _targetVolume;
                    _isVolumeFading = false;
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
            _activeBackend = backendId;
            _activeSource = ResolveSourceForBackend(backendId);
            SyncAudioLinkSource();
        }

        private AudioSource ResolveSourceForBackend(int backendId)
        {
            if (backendId == VRVideoRules.BACKEND_UNITY && unityVideoAudioSource != null)
            {
                return unityVideoAudioSource;
            }
            if (backendId == VRVideoRules.BACKEND_AVPRO && avProAudioSource != null)
            {
                return avProAudioSource;
            }
            return unityVideoAudioSource != null ? unityVideoAudioSource : avProAudioSource;
        }

        public void SetVolume(float newVolume)
        {
            float clamped = VRVideoRules.ClampVolume(newVolume);
            volume = clamped;
            _smoothedVolume = clamped;
            _targetVolume = clamped;
            _isVolumeFading = false;
            ApplyVolume();
        }

        public void SetVolumeSmooth(float newVolume, float durationSeconds)
        {
            float clamped = VRVideoRules.ClampVolume(newVolume);
            volume = clamped;
            _targetVolume = clamped;
            if (durationSeconds <= 0.01f || Mathf.Approximately(_smoothedVolume, clamped))
            {
                _smoothedVolume = clamped;
                _isVolumeFading = false;
                ApplyVolume();
                return;
            }
            _volumeFadeDuration = durationSeconds;
            _isVolumeFading = true;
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
            TriggerFadeInWithDuration(audioFadeDurationSeconds);
        }

        public void TriggerFadeInWithDuration(float durationSeconds)
        {
            _activeFadeDuration = durationSeconds;
            if (durationSeconds <= 0.001f)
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
            TriggerFadeOutWithDuration(audioFadeDurationSeconds);
        }

        public void TriggerFadeOutWithDuration(float durationSeconds)
        {
            _activeFadeDuration = durationSeconds;
            if (durationSeconds <= 0.001f)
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

        private void ApplyVolume()
        {
            float effective = isMuted ? 0f : VRVideoRules.ClampVolume(_smoothedVolume * _zoneVolumeMultiplier * _fadeGain * _duckGain);

            if (unityVideoAudioSource != null)
            {
                unityVideoAudioSource.volume = effective;
                unityVideoAudioSource.mute = isMuted;
            }

            if (avProAudioSource != null)
            {
                avProAudioSource.volume = effective;
                avProAudioSource.mute = isMuted;
            }

            if (extraSpeakers != null)
            {
                for (int i = 0; i < extraSpeakers.Length; i++)
                {
                    if (extraSpeakers[i] != null)
                    {
                        extraSpeakers[i].volume = effective;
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
            if (audioLinkBehaviour == null || _activeSource == null || _activeSource == _lastSyncedAudioSource)
            {
                return;
            }

            _lastSyncedAudioSource = _activeSource;
            audioLinkBehaviour.SetProgramVariable("audioSource", _activeSource);
            audioLinkBehaviour.SendCustomEvent("UpdateSettings");
        }
    }
}
