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

        private const float SPATIAL_BLEND_2D = 0f;
        private const float SPATIAL_BLEND_3D = 0.85f;

        private AudioSource _activeSource;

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

        private void ApplyVolume()
        {
            float effective = isMuted ? 0f : volume;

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
            if (audioLinkBehaviour == null || _activeSource == null)
            {
                return;
            }

            audioLinkBehaviour.SetProgramVariable("audioSource", _activeSource);
            audioLinkBehaviour.SendCustomEvent("UpdateSettings");
        }
    }
}
