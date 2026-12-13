using UdonSharp;
using UnityEngine;

namespace VRVideo
{
    /// <summary>
    /// Drop-in zero-code Creator Event-API lighting & atmosphere controller (v2.0.0).
    /// Add this component to VRVideoPlayerCore.creatorEventListeners[] to smoothly dim
    /// house lights during cinema video playback, shift to club lighting during audio-only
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
        private bool _isTransitioning = false;

        private void Start()
        {
            _currentIntensity = idleIntensity;
            _targetIntensity = idleIntensity;
            RefreshLightingState(true);
        }

        private void Update()
        {
            if (!_isTransitioning)
            {
                return;
            }

            float speed = transitionSpeed > 0.05f ? transitionSpeed : 1.5f;
            _currentIntensity = Mathf.MoveTowards(_currentIntensity, _targetIntensity, Time.deltaTime * speed);
            ApplyLightIntensities(_currentIntensity);

            if (Mathf.Abs(_currentIntensity - _targetIntensity) <= 0.001f)
            {
                _currentIntensity = _targetIntensity;
                ApplyLightIntensities(_currentIntensity);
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
            }
            else if (isAudioClub)
            {
                _targetIntensity = audioClubIntensity;
            }
            else
            {
                _targetIntensity = idleIntensity;
            }

            if (instant)
            {
                _currentIntensity = _targetIntensity;
                _isTransitioning = false;
                ApplyLightIntensities(_currentIntensity);
            }
            else if (Mathf.Abs(_currentIntensity - _targetIntensity) > 0.001f)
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
