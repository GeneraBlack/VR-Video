using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest-safe, zero-GC left-wrist Staff Wristband tracker and Desktop hotkey (M) handler
    /// for toggling the personal handheld Mod_PortableClipboard from anywhere in the world.
    ///
    /// Mounted on an active empty parent GameObject (Mod_StaffWristbandController, 0 idle tris)
    /// so Udon Start() always initializes reliably while child wristbandVisualRoot starts SetActive(false)
    /// for all non-staff guests (instant fast-exit in LateUpdate -> 0 per-frame work for guests).
    ///
    /// Local Axis Contract for Builder:
    ///   - Local +Z = forearm axis pointing from elbow toward LeftHand (cuff wraps around Z axis).
    ///   - Local +Y = outward badge normal facing the player's eyes ("MOD" badge + LEDs sit at +Y).
    /// </summary>
    [AddComponentMenu("VR-Video/Moderation/VRVideo Staff Wristband Tracker")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoStaffWristbandTracker : UdonSharpBehaviour
    {
        [Tooltip("Target VRVideoModerationManager whose TogglePortableClipboard() is called on Desktop hotkey.")]
        public VRVideoModerationManager moderationManager;

        [Tooltip("Visual + trigger button root of Mod_StaffWristband (must start SetActive(false) for guests).")]
        public GameObject wristbandVisualRoot;

        [Tooltip("Transform positioned onto the local player's left wrist in LateUpdate (defaults to wristbandVisualRoot.transform).")]
        public Transform wristbandFollowTransform;

        [Tooltip("Status LED active when the local Staff member's Mod Clipboard is currently OPEN.")]
        public GameObject ledOpenIndicator;

        [Tooltip("Status LED active when the local Staff member's Mod Clipboard is currently STOWED.")]
        public GameObject ledStowedIndicator;

        [Tooltip("Desktop keyboard shortcut for verified Staff to spawn/stow the Mod Clipboard.")]
        public KeyCode desktopToggleKey = KeyCode.M;

        private bool _isStaffActive;
        private bool _clipboardOpen;
        private float _nextHotkeyTime;

        private void Start()
        {
            if (wristbandFollowTransform == null && wristbandVisualRoot != null)
            {
                wristbandFollowTransform = wristbandVisualRoot.transform;
            }

            ApplyVisualAndLedState();
        }

        /// <summary>
        /// Updates local Staff wristband visibility and Open/Stowed status LEDs.
        /// Called by VRVideoModerationManager whenever authority or clipboard state changes.
        /// </summary>
        public void SetWristbandState(bool isStaff, bool clipboardOpen)
        {
            _isStaffActive = isStaff;
            _clipboardOpen = clipboardOpen;

            if (wristbandFollowTransform == null && wristbandVisualRoot != null)
            {
                wristbandFollowTransform = wristbandVisualRoot.transform;
            }

            ApplyVisualAndLedState();

            if (_isStaffActive)
            {
                VRCPlayerApi localPlayer = Networking.LocalPlayer;
                if (Utilities.IsValid(localPlayer))
                {
                    UpdateWristFollow(localPlayer);
                }
            }
        }

        private void LateUpdate()
        {
            // Fast-exit for all non-staff guests: 0 per-frame work and 0 allocations!
            if (!_isStaffActive)
            {
                return;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            // Desktop hotkey (M) with 0.35s debounce
            if (!localPlayer.IsUserInVR() &&
                Input.GetKeyDown(desktopToggleKey) &&
                Time.time >= _nextHotkeyTime)
            {
                _nextHotkeyTime = Time.time + 0.35f;
                if (moderationManager != null)
                {
                    moderationManager.TogglePortableClipboard();
                }
            }

            UpdateWristFollow(localPlayer);
        }

        private void ApplyVisualAndLedState()
        {
            if (wristbandVisualRoot != null)
            {
                wristbandVisualRoot.SetActive(_isStaffActive);
            }

            if (ledOpenIndicator != null)
            {
                ledOpenIndicator.SetActive(_isStaffActive && _clipboardOpen);
            }

            if (ledStowedIndicator != null)
            {
                ledStowedIndicator.SetActive(_isStaffActive && !_clipboardOpen);
            }
        }

        private void UpdateWristFollow(VRCPlayerApi localPlayer)
        {
            if (wristbandFollowTransform == null)
            {
                return;
            }

            Vector3 handPos = localPlayer.GetBonePosition(HumanBodyBones.LeftHand);
            Vector3 armPos = localPlayer.GetBonePosition(HumanBodyBones.LeftLowerArm);
            Vector3 forearmVec = handPos - armPos;

            if (forearmVec.sqrMagnitude > 0.0004f)
            {
                Vector3 wristPos = Vector3.Lerp(handPos, armPos, 0.22f);
                Vector3 forearmDir = forearmVec.normalized;

                Vector3 headPos = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head).position;
                Vector3 toHead = headPos - wristPos;
                Vector3 badgeUp = toHead - forearmDir * Vector3.Dot(toHead, forearmDir);

                if (badgeUp.sqrMagnitude < 0.0004f)
                {
                    badgeUp = Vector3.up - forearmDir * Vector3.Dot(Vector3.up, forearmDir);
                    if (badgeUp.sqrMagnitude < 0.0004f)
                    {
                        badgeUp = Vector3.forward;
                    }
                }

                badgeUp.Normalize();
                wristbandFollowTransform.SetPositionAndRotation(
                    wristPos,
                    Quaternion.LookRotation(forearmDir, badgeUp));
                return;
            }

            // Graceful fallback for non-humanoid avatars
            VRCPlayerApi.TrackingData lh = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.LeftHand);
            Vector3 fallbackPos = lh.position - (lh.rotation * Vector3.forward) * 0.06f;
            wristbandFollowTransform.SetPositionAndRotation(fallbackPos, lh.rotation);
        }
    }
}
