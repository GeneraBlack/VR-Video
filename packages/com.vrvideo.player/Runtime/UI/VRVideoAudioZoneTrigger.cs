using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Zero-code local audio zone volume ducking trigger (v2.22.0).
    /// Attach to a trigger BoxCollider in chill corners, VIP lounges, or balconies to smoothly
    /// duck VRVideoAudioLinkBridge while the local player is inside the zone and restore full
    /// volume upon exit. Zero network traffic and zero idle Update cost.
    /// </summary>
    [AddComponentMenu("VR-Video/UI/VRVideo Audio Zone Trigger")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoAudioZoneTrigger : UdonSharpBehaviour
    {
        [Header("Audio Zone Target")]
        [Tooltip("VRVideoAudioLinkBridge whose zone volume multiplier is adjusted for the local player.")]
        public VRVideoAudioLinkBridge audioBridge;

        [Header("Zone Volume Settings")]
        [Range(0f, 1f)]
        [Tooltip("Volume multiplier while the local player is inside this trigger zone (e.g. 0.35 = quiet chill lounge).")]
        public float zoneVolume = 0.35f;

        [Range(0f, 1f)]
        [Tooltip("Volume multiplier restored when the local player exits this trigger zone.")]
        public float exitVolume = 1.0f;

        [Tooltip("Smooth fade duration in seconds on enter/exit (0 = immediate).")]
        public float fadeDurationSeconds = 0.45f;

        [Tooltip("Optional human-readable label for this audio zone.")]
        public string zoneLabel = "Chill Zone";

        [Tooltip("Optional visual indicator enabled locally while the player is inside this zone.")]
        public GameObject insideZoneIndicator;

        private bool _localInside = false;
        private bool _isFading = false;
        private float _currentVolume = 1.0f;
        private float _targetVolume = 1.0f;

        private void Start()
        {
            _currentVolume = VRVideoRules.ClampVolume(exitVolume);
            _targetVolume = _currentVolume;
            if (insideZoneIndicator != null)
            {
                insideZoneIndicator.SetActive(false);
            }
        }

        private void Update()
        {
            if (!_isFading)
            {
                return;
            }

            if (fadeDurationSeconds <= 0.01f)
            {
                _currentVolume = _targetVolume;
                _isFading = false;
            }
            else
            {
                float step = Time.deltaTime / fadeDurationSeconds;
                _currentVolume = Mathf.MoveTowards(_currentVolume, _targetVolume, step);
                if (Mathf.Abs(_currentVolume - _targetVolume) <= 0.001f)
                {
                    _currentVolume = _targetVolume;
                    _isFading = false;
                }
            }

            if (audioBridge != null)
            {
                audioBridge.SetZoneVolumeMultiplier(_currentVolume);
            }
        }

        public override void OnPlayerTriggerEnter(VRCPlayerApi player)
        {
            if (!Utilities.IsValid(player) || !player.isLocal)
            {
                return;
            }

            _localInside = true;
            if (insideZoneIndicator != null)
            {
                insideZoneIndicator.SetActive(true);
            }

            BeginFadeTo(VRVideoRules.ClampVolume(zoneVolume));
        }

        public override void OnPlayerTriggerExit(VRCPlayerApi player)
        {
            if (!Utilities.IsValid(player) || !player.isLocal)
            {
                return;
            }

            _localInside = false;
            if (insideZoneIndicator != null)
            {
                insideZoneIndicator.SetActive(false);
            }

            BeginFadeTo(VRVideoRules.ClampVolume(exitVolume));
        }

        public bool IsLocalPlayerInside()
        {
            return _localInside;
        }

        public void ApplyZoneVolumeImmediate()
        {
            _localInside = true;
            _targetVolume = VRVideoRules.ClampVolume(zoneVolume);
            _currentVolume = _targetVolume;
            _isFading = false;
            if (insideZoneIndicator != null)
            {
                insideZoneIndicator.SetActive(true);
            }
            if (audioBridge != null)
            {
                audioBridge.SetZoneVolumeMultiplier(_currentVolume);
            }
        }

        public void ResetZoneVolumeImmediate()
        {
            _localInside = false;
            _targetVolume = VRVideoRules.ClampVolume(exitVolume);
            _currentVolume = _targetVolume;
            _isFading = false;
            if (insideZoneIndicator != null)
            {
                insideZoneIndicator.SetActive(false);
            }
            if (audioBridge != null)
            {
                audioBridge.SetZoneVolumeMultiplier(_currentVolume);
            }
        }

        private void BeginFadeTo(float target)
        {
            _targetVolume = target;
            if (audioBridge != null)
            {
                _currentVolume = audioBridge.GetZoneVolumeMultiplier();
            }

            if (fadeDurationSeconds <= 0.01f || Mathf.Abs(_currentVolume - _targetVolume) <= 0.001f)
            {
                _currentVolume = _targetVolume;
                _isFading = false;
                if (audioBridge != null)
                {
                    audioBridge.SetZoneVolumeMultiplier(_currentVolume);
                }
                return;
            }

            _isFading = true;
        }
    }
}
