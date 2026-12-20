using TMPro;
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
    /// for all non-staff guests (instant fast-exit in Update/PostLateUpdate -> 0 per-frame work for guests).
    ///
    /// Local Axis Contract for Builder:
    ///   - Local +Z = forearm axis pointing from elbow toward LeftHand (cuff wraps around Z axis).
    ///   - Local +Y = outward badge normal facing outward/upward ("MOD" badge + LEDs sit at +Y).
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

        [Tooltip("Optional status LED active while VR wristband double-tap arming window is open.")]
        public GameObject ledArmedIndicator;

        [Tooltip("Interactive VRCUiShape Canvas root enabled in VR only when the user raises and looks at their left wrist.")]
        public GameObject wristbandInteractRoot;

        [Tooltip("Optional badge TMP_Text updated between 'MOD' and 'TAP 2x' during the VR arming window.")]
        public TMP_Text badgeLabelText;

        [Tooltip("Desktop keyboard shortcut for verified Staff to spawn/stow the Mod Clipboard.")]
        public KeyCode desktopToggleKey = KeyCode.M;

        [Tooltip("When enabled in VR, requires raising/looking at the wrist and double-tapping within the arming window to prevent accidental opens.")]
        public bool requireDoubleTapInVr = true;

        [Tooltip("Duration in seconds that a first VR tap keeps the wristband armed for confirmation.")]
        public float doubleTapWindowSeconds = 2.0f;

        [Tooltip("Cooldown in seconds between completed clipboard toggles.")]
        public float toggleCooldownSeconds = 0.85f;

        private bool _isStaffActive;
        private bool _clipboardOpen;
        private bool _interactGateOpen;
        private bool _lastGateSet;
        private float _nextHotkeyTime;
        private float _nextToggleAllowedTime;
        private float _vrArmedUntil;
        private bool _armedVisualActive;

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

            if (_armedVisualActive && Time.time > _vrArmedUntil)
            {
                ClearArmedState();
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
        }

        /// <summary>
        /// Called by the Wristband VRCUiShape Canvas button (OnClick -> SendCustomEvent).
        /// Enforces cooldown and optional VR double-tap confirmation to prevent accidental opens.
        /// </summary>
        public void OnWristbandButtonPressed()
        {
            if (!_isStaffActive || moderationManager == null)
            {
                return;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            if (Time.time < _nextToggleAllowedTime)
            {
                return;
            }

            if (requireDoubleTapInVr && localPlayer.IsUserInVR())
            {
                if (!_interactGateOpen)
                {
                    return;
                }

                if (Time.time > _vrArmedUntil)
                {
                    _vrArmedUntil = Time.time + Mathf.Max(0.8f, doubleTapWindowSeconds);
                    _armedVisualActive = true;
                    ApplyArmedVisuals(true);
                    return;
                }
            }

            ClearArmedState();
            _nextToggleAllowedTime = Time.time + Mathf.Max(0.35f, toggleCooldownSeconds);
            moderationManager.TogglePortableClipboard();
        }

        /// <summary>
        /// VRChat runs Avatar IK and bone transforms after LateUpdate(), so bone tracking
        /// must run inside PostLateUpdate() to lock cleanly onto the wrist with 0-frame lag.
        /// </summary>
        public override void PostLateUpdate()
        {
            if (!_isStaffActive)
            {
                return;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            UpdateWristFollow(localPlayer);
        }

        public override void OnAvatarChanged(VRCPlayerApi player)
        {
            if (_isStaffActive && Utilities.IsValid(player) && player.isLocal)
            {
                UpdateWristFollow(player);
            }
        }

        public override void OnAvatarEyeHeightChanged(VRCPlayerApi player, float prevEyeHeightAsMeters)
        {
            if (_isStaffActive && Utilities.IsValid(player) && player.isLocal)
            {
                UpdateWristFollow(player);
            }
        }

        private void ApplyVisualAndLedState()
        {
            if (wristbandVisualRoot != null)
            {
                wristbandVisualRoot.SetActive(_isStaffActive);
            }

            if (!_isStaffActive)
            {
                ClearArmedState();
                SetInteractGate(false);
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

        private void ClearArmedState()
        {
            _vrArmedUntil = 0.0f;
            _armedVisualActive = false;
            ApplyArmedVisuals(false);
        }

        private void ApplyArmedVisuals(bool isArmed)
        {
            if (ledArmedIndicator != null)
            {
                ledArmedIndicator.SetActive(_isStaffActive && isArmed);
            }

            if (badgeLabelText != null)
            {
                badgeLabelText.text = isArmed ? "TAP 2x" : "MOD";
            }
        }

        private void SetInteractGate(bool allowInteract)
        {
            _interactGateOpen = allowInteract;
            if (!allowInteract && _armedVisualActive)
            {
                ClearArmedState();
            }

            if (wristbandInteractRoot != null && (!_lastGateSet || wristbandInteractRoot.activeSelf != allowInteract))
            {
                _lastGateSet = true;
                wristbandInteractRoot.SetActive(allowInteract);
            }
        }

        private void UpdateWristInteractGate(VRCPlayerApi localPlayer, Vector3 wristPos, Vector3 chestPos, Vector3 badgeUp, bool hasBadgeUp)
        {
            if (!_isStaffActive || !localPlayer.IsUserInVR())
            {
                SetInteractGate(false);
                return;
            }

            VRCPlayerApi.TrackingData headData = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head);
            Vector3 toWrist = wristPos - headData.position;
            float distSqr = toWrist.sqrMagnitude;
            if (distSqr < 0.01f || distSqr > 0.90f)
            {
                SetInteractGate(false);
                return;
            }

            bool armRaised = wristPos.y > (chestPos.y - 0.14f);
            if (!armRaised)
            {
                SetInteractGate(false);
                return;
            }

            Vector3 dirToWrist = toWrist / Mathf.Sqrt(distSqr);
            Vector3 headFwd = headData.rotation * Vector3.forward;
            bool lookingAtWrist = Vector3.Dot(headFwd, dirToWrist) > 0.35f;
            bool badgeFacingHead = !hasBadgeUp || Vector3.Dot(badgeUp, -dirToWrist) > 0.05f;
            SetInteractGate(lookingAtWrist && badgeFacingHead);
        }

        private void ApplyTargetWorldScale(float targetWorldScale)
        {
            if (wristbandFollowTransform == null)
            {
                return;
            }

            Transform parentTf = wristbandFollowTransform.parent;
            if (parentTf != null)
            {
                Vector3 ps = parentTf.lossyScale;
                float sx = Mathf.Abs(ps.x) > 0.001f ? targetWorldScale / Mathf.Abs(ps.x) : targetWorldScale;
                float sy = Mathf.Abs(ps.y) > 0.001f ? targetWorldScale / Mathf.Abs(ps.y) : targetWorldScale;
                float sz = Mathf.Abs(ps.z) > 0.001f ? targetWorldScale / Mathf.Abs(ps.z) : targetWorldScale;
                wristbandFollowTransform.localScale = new Vector3(sx, sy, sz);
            }
            else
            {
                wristbandFollowTransform.localScale = new Vector3(targetWorldScale, targetWorldScale, targetWorldScale);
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
            bool hasHand = handPos.sqrMagnitude > 0.0001f;
            bool hasArm = armPos.sqrMagnitude > 0.0001f;

            // Partial-rig fallback: estimate lower-arm pivot from LeftUpperArm if LeftLowerArm is unmapped
            if (hasHand && !hasArm)
            {
                Vector3 upperArmPos = localPlayer.GetBonePosition(HumanBodyBones.LeftUpperArm);
                if (upperArmPos.sqrMagnitude > 0.0001f)
                {
                    armPos = Vector3.Lerp(upperArmPos, handPos, 0.52f);
                    hasArm = true;
                }
            }

            Vector3 forearmVec = (hasHand && hasArm) ? (handPos - armPos) : Vector3.zero;
            float forearmSqr = forearmVec.sqrMagnitude;

            if (hasHand && hasArm && forearmSqr > 0.0016f && forearmSqr < 1.0f)
            {
                float forearmLen = Mathf.Sqrt(forearmSqr);
                Vector3 wristPos = Vector3.Lerp(handPos, armPos, 0.22f);
                Vector3 forearmDir = forearmVec / forearmLen;

                VRCPlayerApi.TrackingData headData = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head);
                Vector3 headPos = headData.position;
                Vector3 chestPos = localPlayer.GetBonePosition(HumanBodyBones.Chest);
                if (chestPos.sqrMagnitude < 0.0001f)
                {
                    chestPos = localPlayer.GetBonePosition(HumanBodyBones.Spine);
                }
                if (chestPos.sqrMagnitude < 0.0001f)
                {
                    chestPos = headPos - Vector3.up * 0.35f;
                }

                // Outward-from-torso normal keeps badge facing away from the hip when arm hangs down
                Vector3 awayFromTorso = wristPos - chestPos;
                Vector3 torsoOut = awayFromTorso - forearmDir * Vector3.Dot(awayFromTorso, forearmDir);
                bool hasTorsoOut = torsoOut.sqrMagnitude > 0.0004f;
                if (hasTorsoOut)
                {
                    torsoOut.Normalize();
                }

                Vector3 toHead = headPos - wristPos;
                Vector3 eyePerp = toHead - forearmDir * Vector3.Dot(toHead, forearmDir);
                bool hasEyePerp = eyePerp.sqrMagnitude > 0.01f;
                if (hasEyePerp)
                {
                    eyePerp.Normalize();
                }

                Vector3 badgeUp;
                bool armRaised = wristPos.y > (chestPos.y - 0.12f);
                if (armRaised && hasEyePerp && hasTorsoOut)
                {
                    badgeUp = (eyePerp * 0.72f + torsoOut * 0.28f);
                    if (badgeUp.sqrMagnitude < 0.0004f)
                    {
                        badgeUp = eyePerp;
                    }
                }
                else if (hasTorsoOut)
                {
                    badgeUp = torsoOut;
                }
                else if (hasEyePerp)
                {
                    badgeUp = eyePerp;
                }
                else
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
                ApplyTargetWorldScale(Mathf.Clamp(forearmLen / 0.25f, 0.45f, 1.85f));
                UpdateWristInteractGate(localPlayer, wristPos, chestPos, badgeUp, true);
                return;
            }

            // Graceful fallback when arm bones are temporarily unavailable (e.g. avatar swap / non-humanoid):
            // Never use Desktop TrackingDataType.LeftHand (which VRChat anchors near the player's hip).
            if (localPlayer.IsUserInVR())
            {
                VRCPlayerApi.TrackingData lh = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.LeftHand);
                Vector3 fallbackPos = lh.position - (lh.rotation * Vector3.forward) * 0.06f;
                wristbandFollowTransform.SetPositionAndRotation(fallbackPos, lh.rotation);
                ApplyTargetWorldScale(1.0f);
                VRCPlayerApi.TrackingData headFb = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head);
                UpdateWristInteractGate(localPlayer, fallbackPos, headFb.position - Vector3.up * 0.35f, Vector3.zero, false);
                return;
            }

            SetInteractGate(false);

            VRCPlayerApi.TrackingData desktopHead = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head);
            Vector3 headFwd = desktopHead.rotation * Vector3.forward;
            headFwd.y = 0.0f;
            if (headFwd.sqrMagnitude < 0.0004f)
            {
                headFwd = Vector3.forward;
            }
            headFwd.Normalize();
            Quaternion flatYaw = Quaternion.LookRotation(headFwd, Vector3.up);
            Vector3 desktopPos = desktopHead.position + flatYaw * new Vector3(-0.24f, -0.32f, 0.14f);
            wristbandFollowTransform.SetPositionAndRotation(desktopPos, flatYaw * Quaternion.Euler(90.0f, 0.0f, 0.0f));
            ApplyTargetWorldScale(1.0f);
        }
    }
}
