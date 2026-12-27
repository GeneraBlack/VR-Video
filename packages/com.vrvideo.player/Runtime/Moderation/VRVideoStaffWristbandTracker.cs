using TMPro;
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest-safe, zero-GC left-wrist Staff Wristband tracker and Desktop hotkey (M) handler
    /// for toggling the personal handheld Mod_PortableClipboard from anywhere in the world (v2.22.0).
    ///
    /// Mounted on an active empty parent GameObject (Mod_StaffWristbandController, 0 idle tris)
    /// so Udon Start() always initializes reliably while child wristbandVisualRoot starts SetActive(false)
    /// for all non-staff guests (instant fast-exit in LateUpdate/PostLateUpdate -> 0 per-frame work for guests).
    ///
    /// Local Axis Contract for Builder:
    ///   - Local +Z = forearm axis pointing from elbow toward LeftHand (cuff wraps around Z axis).
    ///   - Local +Y = outward badge normal facing outward/upward ("LEAD"/"STAFF"/"MOD" badge + LEDs sit at +Y).
    /// </summary>
    [AddComponentMenu("VR-Video/Moderation/VRVideo Staff Wristband Tracker")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoStaffWristbandTracker : UdonSharpBehaviour
    {
        private const int FIT_PRESET_COUNT = 4;

        [Tooltip("Target VRVideoModerationManager whose TogglePortableClipboard() is called on Desktop hotkey.")]
        public VRVideoModerationManager moderationManager;

        [Tooltip("Visual + trigger button root of Mod_StaffWristband (must start SetActive(false) for guests).")]
        public GameObject wristbandVisualRoot;

        [Tooltip("Transform positioned onto the local player's left wrist in PostLateUpdate (defaults to wristbandVisualRoot.transform).")]
        public Transform wristbandFollowTransform;

        [Tooltip("Status LED active when the local Staff member's Mod Clipboard is currently OPEN.")]
        public GameObject ledOpenIndicator;

        [Tooltip("Status LED active when the local Staff member's Mod Clipboard is currently STOWED.")]
        public GameObject ledStowedIndicator;

        [Tooltip("Optional status LED active while VR wristband double-tap arming window is open.")]
        public GameObject ledArmedIndicator;

        [Tooltip("Interactive VRCUiShape Canvas root enabled in VR only when the user raises and looks at their left wrist.")]
        public GameObject wristbandInteractRoot;

        [Tooltip("Optional badge TMP_Text updated between role ('LEAD'/'STAFF'/'MOD') and 'TAP 2x' during the VR arming window.")]
        public TMP_Text badgeLabelText;

        [Tooltip("Desktop keyboard shortcut for verified Staff to spawn/stow the Mod Clipboard.")]
        public KeyCode desktopToggleKey = KeyCode.M;

        [Tooltip("When enabled in VR, requires raising/looking at the wrist and double-tapping within the arming window to prevent accidental opens.")]
        public bool requireDoubleTapInVr = true;

        [Tooltip("Duration in seconds that a first VR tap keeps the wristband armed for confirmation.")]
        public float doubleTapWindowSeconds = 2.0f;

        [Tooltip("Cooldown in seconds between completed clipboard toggles.")]
        public float toggleCooldownSeconds = 0.85f;

        [Header("Ergonomic Avatar Fit (v2.22.0)")]
        [Tooltip("Axial forearm shift fraction away from wrist/gloves (+Z toward hand, negative toward elbow).")]
        public float cuffAxialOffset = 0.02f;

        [Tooltip("Radial circumference fit multiplier (0.85 Compact, 1.15 Normal, 1.40 Sleeve, 1.70 Oversize).")]
        public float cuffCircumferenceMultiplier = 1.15f;

        [Header("Live Group Branding Hooks (v2.22.0)")]
        [Tooltip("Optional micro Group Logo badge renderers updated live by VRVideoVenueThemeDriver.")]
        public Renderer[] logoBadgeRenderers;

        [Tooltip("Optional wristband accent trim/ring renderers tinted live with Group brand colors.")]
        public Renderer[] brandAccentRenderers;

        private bool _isStaffActive;
        private bool _clipboardOpen;
        private bool _interactGateOpen;
        private bool _lastGateSet;
        private float _nextHotkeyTime;
        private float _nextToggleAllowedTime;
        private float _vrArmedUntil;
        private bool _armedVisualActive;

        private int _fitPresetIndex = 1; // 0=Compact(0.85), 1=Normal(1.15), 2=Sleeve(1.40), 3=Oversize(1.70)
        private string _staffRoleLabel = "MOD";

        private MaterialPropertyBlock _brandMpb;
        private bool _brandPropsInit;
        private int _propAtlasTex;
        private int _propHasAtlasTex;
        private int _propAtlasST;
        private int _propVrvColorA;
        private int _propVrvColorB;
        private int _propColor;
        private int _propEmissionColor;

        private void Start()
        {
            if (wristbandFollowTransform == null && wristbandVisualRoot != null)
            {
                wristbandFollowTransform = wristbandVisualRoot.transform;
            }

            _fitPresetIndex = ResolveNearestFitPresetIndex(cuffCircumferenceMultiplier);
            ApplyVisualAndLedState();
            ApplyArmedVisuals(false);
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

        /// <summary>
        /// Cycles local ergonomic cuff circumference presets (zero network overhead):
        /// 0.85x Compact -> 1.15x Normal -> 1.40x Sleeve -> 1.70x Oversize.
        /// </summary>
        public void CycleWristbandFitSize()
        {
            _fitPresetIndex = (_fitPresetIndex + 1) % FIT_PRESET_COUNT;
            cuffCircumferenceMultiplier = GetFitPresetMultiplier(_fitPresetIndex);

            if (_isStaffActive)
            {
                VRCPlayerApi localPlayer = Networking.LocalPlayer;
                if (Utilities.IsValid(localPlayer))
                {
                    UpdateWristFollow(localPlayer);
                }
            }
        }

        /// <summary>
        /// Returns the human-readable label for the active local wrist fit preset.
        /// </summary>
        public string GetWristbandFitLabel()
        {
            if (_fitPresetIndex == 0) return "Compact (0.85x)";
            if (_fitPresetIndex == 2) return "Sleeve (1.40x)";
            if (_fitPresetIndex == 3) return "Oversize (1.70x)";
            return "Normal (1.15x)";
        }

        /// <summary>
        /// Updates the idle wristband badge role label ("LEAD", "STAFF", or "MOD").
        /// </summary>
        public void SetStaffRoleLabel(string roleLabel)
        {
            string clean = !string.IsNullOrEmpty(roleLabel) ? roleLabel.Trim() : "MOD";
            if (clean.Length == 0)
            {
                clean = "MOD";
            }
            _staffRoleLabel = clean;
            if (!_armedVisualActive && badgeLabelText != null)
            {
                badgeLabelText.text = _staffRoleLabel;
            }
        }

        /// <summary>
        /// Applies live Group Logo atlas and dual brand colors to optional wristband logo badge
        /// and accent trim renderers (called by VRVideoVenueThemeDriver, zero allocations).
        /// </summary>
        public void ApplyBrandTheme(Texture atlasTex, int layout, Color colA, Color colB)
        {
            bool hasLogos = logoBadgeRenderers != null && logoBadgeRenderers.Length > 0;
            bool hasAccents = brandAccentRenderers != null && brandAccentRenderers.Length > 0;
            if (!hasLogos && !hasAccents)
            {
                return;
            }

            EnsureBrandPropsInitialized();

            if (hasLogos)
            {
                float sx;
                float sy;
                float ox;
                float oy;
                VRVideoRules.GetBrandingSlotUvRect(layout, VRVideoRules.BRANDING_SLOT_LOGO, out sx, out sy, out ox, out oy);
                Vector4 st = new Vector4(sx, sy, ox, oy);
                bool hasAtlas = atlasTex != null;

                for (int i = 0; i < logoBadgeRenderers.Length; i++)
                {
                    Renderer r = logoBadgeRenderers[i];
                    if (r == null) continue;

                    r.GetPropertyBlock(_brandMpb);
                    if (hasAtlas)
                    {
                        _brandMpb.SetTexture(_propAtlasTex, atlasTex);
                        _brandMpb.SetFloat(_propHasAtlasTex, 1.0f);
                    }
                    else
                    {
                        _brandMpb.SetFloat(_propHasAtlasTex, 0.0f);
                    }
                    _brandMpb.SetVector(_propAtlasST, st);
                    _brandMpb.SetColor(_propVrvColorA, colA);
                    _brandMpb.SetColor(_propVrvColorB, colB);
                    r.SetPropertyBlock(_brandMpb);
                }
            }

            if (hasAccents)
            {
                Color emission = new Color(colA.r * 1.25f, colA.g * 1.25f, colA.b * 1.25f, 1.0f);
                for (int i = 0; i < brandAccentRenderers.Length; i++)
                {
                    Renderer r = brandAccentRenderers[i];
                    if (r == null) continue;

                    r.GetPropertyBlock(_brandMpb);
                    _brandMpb.SetColor(_propColor, colA);
                    _brandMpb.SetColor(_propEmissionColor, emission);
                    _brandMpb.SetColor(_propVrvColorA, colA);
                    _brandMpb.SetColor(_propVrvColorB, colB);
                    r.SetPropertyBlock(_brandMpb);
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

        private void EnsureBrandPropsInitialized()
        {
            if (_brandPropsInit)
            {
                return;
            }

            _brandMpb = new MaterialPropertyBlock();
            _propAtlasTex = VRCShader.PropertyToID("_VRV_AtlasTex");
            _propHasAtlasTex = VRCShader.PropertyToID("_VRV_HasAtlasTex");
            _propAtlasST = VRCShader.PropertyToID("_VRV_AtlasST");
            _propVrvColorA = VRCShader.PropertyToID("_VRV_ColorA");
            _propVrvColorB = VRCShader.PropertyToID("_VRV_ColorB");
            _propColor = VRCShader.PropertyToID("_Color");
            _propEmissionColor = VRCShader.PropertyToID("_EmissionColor");
            _brandPropsInit = true;
        }

        private float GetFitPresetMultiplier(int presetIndex)
        {
            if (presetIndex == 0) return 0.85f;
            if (presetIndex == 2) return 1.40f;
            if (presetIndex == 3) return 1.70f;
            return 1.15f;
        }

        private int ResolveNearestFitPresetIndex(float mult)
        {
            if (mult < 1.00f) return 0;
            if (mult < 1.28f) return 1;
            if (mult < 1.55f) return 2;
            return 3;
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
                string idleText = !string.IsNullOrEmpty(_staffRoleLabel) ? _staffRoleLabel : "MOD";
                badgeLabelText.text = isArmed ? "TAP 2x" : idleText;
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

        /// <summary>
        /// Applies independent radial (X/Y cuff circumference) and axial (Z forearm length)
        /// world-space scales so thick sleeves or short forearms never crush the cuff ring.
        /// </summary>
        private void ApplyTargetWristScale(float radialScale, float axialScale)
        {
            if (wristbandFollowTransform == null)
            {
                return;
            }

            float safeRadial = Mathf.Clamp(radialScale, 0.45f, 2.80f);
            float safeAxial = Mathf.Clamp(axialScale, 0.45f, 2.20f);

            Transform parentTf = wristbandFollowTransform.parent;
            if (parentTf != null)
            {
                Vector3 ps = parentTf.lossyScale;
                float sx = Mathf.Abs(ps.x) > 0.001f ? safeRadial / Mathf.Abs(ps.x) : safeRadial;
                float sy = Mathf.Abs(ps.y) > 0.001f ? safeRadial / Mathf.Abs(ps.y) : safeRadial;
                float sz = Mathf.Abs(ps.z) > 0.001f ? safeAxial / Mathf.Abs(ps.z) : safeAxial;
                wristbandFollowTransform.localScale = new Vector3(sx, sy, sz);
            }
            else
            {
                wristbandFollowTransform.localScale = new Vector3(safeRadial, safeRadial, safeAxial);
            }
        }

        private void UpdateWristFollow(VRCPlayerApi localPlayer)
        {
            if (wristbandFollowTransform == null)
            {
                return;
            }

            float safeMult = Mathf.Clamp(cuffCircumferenceMultiplier, 0.70f, 2.20f);
            float eyeHeight = localPlayer.GetAvatarEyeHeightAsMeters();
            if (eyeHeight < 0.25f || eyeHeight > 5.0f)
            {
                eyeHeight = 1.55f;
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
                Vector3 forearmDir = forearmVec / forearmLen;
                Vector3 wristPos = Vector3.Lerp(handPos, armPos, 0.22f) + forearmDir * (forearmLen * cuffAxialOffset);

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

                // Asymmetric ergonomic scaling: avatar eye-height floor prevents short forearms / thick sleeves from crushing the cuff
                float armScale = Mathf.Clamp(forearmLen / 0.25f, 0.45f, 1.85f);
                float eyeFloorScale = (eyeHeight / 1.55f) * 0.90f;
                float radialScale = Mathf.Max(armScale, eyeFloorScale) * safeMult;
                float axialScale = Mathf.Clamp(armScale, 0.55f, 1.85f);
                ApplyTargetWristScale(radialScale, axialScale);
                UpdateWristInteractGate(localPlayer, wristPos, chestPos, badgeUp, true);
                return;
            }

            // Graceful fallback when arm bones are temporarily unavailable (e.g. avatar swap / non-humanoid):
            // Never use Desktop TrackingDataType.LeftHand (which VRChat anchors near the player's hip).
            float fallbackEyeScale = Mathf.Clamp((eyeHeight / 1.55f), 0.55f, 1.65f);
            if (localPlayer.IsUserInVR())
            {
                VRCPlayerApi.TrackingData lh = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.LeftHand);
                Vector3 fallbackPos = lh.position - (lh.rotation * Vector3.forward) * 0.06f;
                wristbandFollowTransform.SetPositionAndRotation(fallbackPos, lh.rotation);
                ApplyTargetWristScale(fallbackEyeScale * safeMult, fallbackEyeScale);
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
            ApplyTargetWristScale(fallbackEyeScale * safeMult, fallbackEyeScale);
        }
    }
}
