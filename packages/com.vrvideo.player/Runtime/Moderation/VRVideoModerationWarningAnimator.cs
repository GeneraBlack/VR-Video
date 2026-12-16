using TMPro;
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Quest-safe, zero-GC procedural animation driver for the
    /// 2-Tier Comic Bonk &amp; Ban Hammer Moderation Warning Rig.
    ///
    /// Starts completely inactive (0 idle tris, 0 Update cost when idle). Driven on all clients
    /// by VRVideoModerationManager whenever verified Staff triggers a Tier 1 (BONK WARN, 8.8s)
    /// or Tier 2 (BAN THREAT, 9.5s) warning against a target player.
    ///
    /// Local Axis Contract for Builder:
    ///   - bonkMalletPivot / banHammerPivot: pivot at handle base (0,0,0), mallet head along +Y,
    ///     striking direction along +Z (negative X pitch winds back, positive X pitch swings down).
    ///   - billboardPlaqueRoot: readable front TMP_Text faces local -Z (Quaternion.identity).
    /// </summary>
    [AddComponentMenu("VR-Video/Moderation/VRVideo Moderation Warning Animator")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoModerationWarningAnimator : UdonSharpBehaviour
    {
        [Header("Root & Tier 1 - Comic Bonk Mallet")]
        [Tooltip("Root GameObject of Mod_WarningRig (must start SetActive(false) for 0 idle tris).")]
        public GameObject warningRigRoot;

        [Tooltip("Parent group for Tier 1 Bonk Mallet + Star Crown + Star Burst VFX.")]
        public GameObject tier1BonkRoot;

        [Tooltip("Pivot Transform at bottom of Comic_BonkMallet handle.")]
        public Transform bonkMalletPivot;

        [Tooltip("Pivot Transform at center of Comic_StarCrown.")]
        public Transform starCrownPivot;

        [Tooltip("Quest-safe starburst ParticleSystem triggered on Bonk impact.")]
        public ParticleSystem bonkStarsVfx;

        [Header("Tier 2 - Oversized Ban Hammer & Crimson Alarm")]
        [Tooltip("Parent group for Tier 2 Ban Hammer + Alarm Halo + Crimson Beam + Sparks VFX.")]
        public GameObject tier2BanRoot;

        [Tooltip("Pivot Transform at bottom of Comic_BanHammer haft.")]
        public Transform banHammerPivot;

        [Tooltip("Pivot Transform at center of Comic_AlarmHalo.")]
        public Transform alarmHaloPivot;

        [Tooltip("Translucent crimson spotlight cone Transform pulsing over the target.")]
        public Transform banBeamCone;

        [Tooltip("Quest-safe impact spark ParticleSystem triggered on Ban Hammer slam.")]
        public ParticleSystem banSparksVfx;

        [Tooltip("Renderers tinted & pulsed crimson via MaterialPropertyBlock during Tier 2 (0 material clones).")]
        public Renderer[] crimsonPulseRenderers;

        [Header("Billboard Plaque & 3D Spatial Audio")]
        [Tooltip("Billboard plaque root whose readable front face points along local -Z.")]
        public Transform billboardPlaqueRoot;

        [Tooltip("Headline TMP_Text on the billboard plaque.")]
        public TMP_Text plaqueTitleText;

        [Tooltip("Subtitle TMP_Text on the billboard plaque showing targeted player name & notice.")]
        public TMP_Text plaqueSubText;

        [Tooltip("Plaque frame/rim Renderer tinted via MaterialPropertyBlock (gold for Tier 1, pulsing crimson for Tier 2).")]
        public Renderer plaqueFrameRenderer;

        [Tooltip("3D spatial AudioSource attached to the warning rig so nearby players hear the bonk/gong clearly.")]
        public AudioSource warningAudio3D;

        [Tooltip("Comedic wooden bonk / boing sound effect played on Tier 1 impact.")]
        public AudioClip bonkSfxClip;

        [Tooltip("Dramatic alarm / anvil gong sound effect played on Tier 2 Ban Threat trigger.")]
        public AudioClip banThreatSfxClip;

        [Header("Head Tracking & Timing")]
        [Tooltip("Vertical clearance added above target player's Head bone (accounts automatically for 2.30m+ avatars).")]
        public float headVerticalOffset = 0.48f;

        [Tooltip("Minimum clearance above target player's feet Y so short/crouched avatars never clip the ground.")]
        public float minFeetClearanceY = 1.55f;

        [Tooltip("Fallback vertical offset above target feet if Head bone is unavailable.")]
        public float fallbackFeetOffsetY = 2.05f;

        [Tooltip("Total animation duration in seconds for Tier 1 (BONK WARN).")]
        public float tier1Duration = 8.8f;

        [Tooltip("Total animation duration in seconds for Tier 2 (BAN THREAT).")]
        public float tier2Duration = 9.5f;

        // Cached rest local transforms (captured once before first animation)
        private bool _capturedRest;
        private Vector3 _bonkRestPos;
        private Vector3 _bonkRestScale;
        private Vector3 _starCrownRestPos;
        private Vector3 _starCrownRestScale;
        private Vector3 _banHammerRestPos;
        private Vector3 _banHammerRestScale;
        private Vector3 _alarmHaloRestPos;
        private Vector3 _alarmHaloRestScale;
        private Vector3 _banBeamRestScale;
        private Vector3 _plaqueRestPos;
        private Vector3 _plaqueRestScale;

        // Active runtime animation state (zero allocations in Update)
        private bool _active;
        private int _targetPlayerId;
        private int _activeTier;
        private float _elapsed;
        private float _duration;
        private bool _hit1Fired;
        private bool _hit2Fired;
        private bool _snappedPosition;
        private MaterialPropertyBlock _mpb;

        private void Start()
        {
            CaptureRestTransforms();
            if (!_active && warningRigRoot != null)
            {
                warningRigRoot.SetActive(false);
            }
        }

        /// <summary>
        /// Activates and plays the Tier 1 (BONK WARN, 8.8s) or Tier 2 (BAN THREAT, 9.5s) comic warning
        /// tracking smoothly above the target player's head. Called on all clients by VRVideoModerationManager.
        /// </summary>
        public void TriggerWarning(int targetPlayerId, int tier, string targetDisplayName)
        {
            if (warningRigRoot == null || targetPlayerId <= 0)
            {
                return;
            }

            CaptureRestTransforms();

            if (_mpb == null)
            {
                _mpb = new MaterialPropertyBlock();
            }

            _targetPlayerId = targetPlayerId;
            _activeTier = (tier == 2) ? 2 : 1;
            _elapsed = 0.0f;
            _duration = (_activeTier == 2)
                ? (tier2Duration > 2.0f ? tier2Duration : 9.5f)
                : (tier1Duration > 2.0f ? tier1Duration : 8.8f);
            _hit1Fired = false;
            _hit2Fired = false;
            _snappedPosition = false;
            _active = true;

            if (bonkStarsVfx != null)
            {
                bonkStarsVfx.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            }
            if (banSparksVfx != null)
            {
                banSparksVfx.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            }

            string safeName = string.IsNullOrEmpty(targetDisplayName)
                ? ("Player #" + targetPlayerId)
                : targetDisplayName;

            bool isTier2 = (_activeTier == 2);
            if (tier1BonkRoot != null)
            {
                tier1BonkRoot.SetActive(!isTier2);
            }
            if (tier2BanRoot != null)
            {
                tier2BanRoot.SetActive(isTier2);
            }

            if (plaqueTitleText != null)
            {
                plaqueTitleText.text = isTier2 ? "FINAL WARNING!" : "BONK! - STAFF WARNING";
                plaqueTitleText.color = isTier2
                    ? new Color(1.00f, 0.24f, 0.18f, 1.0f)
                    : new Color(1.00f, 0.86f, 0.26f, 1.0f);
            }
            if (plaqueSubText != null)
            {
                plaqueSubText.text = isTier2
                    ? (safeName + " - KICK / BAN INCOMING!")
                    : (safeName + ": Please Follow World Rules!");
                plaqueSubText.color = new Color(0.98f, 0.96f, 0.92f, 1.0f);
            }

            // Reset child transforms to clean starting pose before showing rig
            ResetRigPosesForStart(isTier2);
            warningRigRoot.SetActive(true);

            // Snap immediately to target head on Frame 0
            if (!UpdateHeadTracking(true))
            {
                StopWarning();
                return;
            }

            OrientBillboardToLocalViewer();

            if (isTier2)
            {
                ApplyPlaqueTint(new Color(0.96f, 0.12f, 0.10f, 1.0f), 1.8f);
                ApplyCrimsonPulse(0.6f);
                PlaySpatialClip(banThreatSfxClip, 1.0f);
            }
            else
            {
                ApplyPlaqueTint(new Color(0.96f, 0.72f, 0.18f, 1.0f), 1.1f);
            }
        }

        /// <summary>
        /// Immediately stops any active warning animation and hides the rig (0 idle tris).
        /// </summary>
        public void StopWarning()
        {
            _active = false;
            _targetPlayerId = 0;
            _elapsed = 0.0f;

            if (bonkStarsVfx != null)
            {
                bonkStarsVfx.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            }
            if (banSparksVfx != null)
            {
                banSparksVfx.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            }
            if (warningAudio3D != null && warningAudio3D.isPlaying)
            {
                warningAudio3D.Stop();
            }
            if (warningRigRoot != null)
            {
                warningRigRoot.SetActive(false);
            }
        }

        private void Update()
        {
            // Fast-exit when idle: zero per-frame work and zero allocations!
            if (!_active)
            {
                return;
            }

            if (!UpdateHeadTracking(!_snappedPosition))
            {
                StopWarning();
                return;
            }

            _snappedPosition = true;
            _elapsed += Time.deltaTime;

            if (_elapsed >= _duration)
            {
                StopWarning();
                return;
            }

            if (_activeTier == 2)
            {
                AnimateTier2BanThreat(_elapsed, _duration);
            }
            else
            {
                AnimateTier1Bonk(_elapsed, _duration);
            }

            OrientBillboardToLocalViewer();
        }

        // =====================================================================
        // Tier 1: BONK WARN (8.8s)
        // =====================================================================
        private void AnimateTier1Bonk(float t, float dur)
        {
            float shrinkStart = dur - 0.50f;
            float exitScale = 1.0f;
            if (t >= shrinkStart)
            {
                float u = Mathf.Clamp01((t - shrinkStart) / 0.50f);
                exitScale = 1.0f - u * u * u;
            }

            // 1. Mallet elastic pop-in, wind-up wobble, comedic BONK swing, spring recoil & second mini-bonk
            if (bonkMalletPivot != null)
            {
                float malletScale = exitScale;
                float pitch = -55.0f;
                float roll = 0.0f;
                float bobY = 0.0f;

                if (t < 0.30f)
                {
                    float u = t / 0.30f;
                    malletScale = ElasticPopIn(u);
                    pitch = -55.0f;
                }
                else if (t < 0.58f)
                {
                    float u = (t - 0.30f) / 0.28f;
                    float smooth = u * u * (3.0f - 2.0f * u);
                    pitch = Mathf.Lerp(-55.0f, -72.0f, smooth) + Mathf.Sin(t * 38.0f) * 3.5f;
                    roll = Mathf.Cos(t * 32.0f) * 4.0f;
                }
                else if (t < 0.74f)
                {
                    float u = (t - 0.58f) / 0.16f;
                    float slam = u * u * u;
                    pitch = Mathf.Lerp(-72.0f, 28.0f, slam);
                }
                else
                {
                    if (!_hit1Fired)
                    {
                        _hit1Fired = true;
                        PlaySpatialClip(bonkSfxClip, 1.0f);
                        if (bonkStarsVfx != null)
                        {
                            bonkStarsVfx.Play();
                        }
                    }

                    if (t < 1.30f)
                    {
                        float u = (t - 0.74f) / 0.56f;
                        pitch = -4.0f + Mathf.Exp(-3.6f * u) * Mathf.Cos(u * Mathf.PI * 3.0f) * 32.0f;
                    }
                    else if (t >= 4.05f && t < 4.90f)
                    {
                        if (t < 4.28f)
                        {
                            float u = (t - 4.05f) / 0.23f;
                            pitch = Mathf.Lerp(-10.0f, -38.0f, u * u * (3.0f - 2.0f * u));
                        }
                        else if (t < 4.40f)
                        {
                            float u = (t - 4.28f) / 0.12f;
                            pitch = Mathf.Lerp(-38.0f, 18.0f, u * u);
                        }
                        else
                        {
                            if (!_hit2Fired)
                            {
                                _hit2Fired = true;
                                PlaySpatialClip(bonkSfxClip, 0.78f);
                                if (bonkStarsVfx != null)
                                {
                                    bonkStarsVfx.Play();
                                }
                            }
                            float u = (t - 4.40f) / 0.50f;
                            pitch = -10.0f + Mathf.Exp(-4.2f * u) * Mathf.Cos(u * Mathf.PI * 2.5f) * 28.0f;
                        }
                    }
                    else
                    {
                        pitch = -10.0f + Mathf.Sin(t * 4.5f) * 7.5f;
                        roll = Mathf.Sin(t * 3.1f) * 5.0f;
                        bobY = Mathf.Sin(t * 4.5f) * 0.06f;
                    }
                }

                bonkMalletPivot.localPosition = _bonkRestPos + new Vector3(0.0f, bobY, 0.0f);
                bonkMalletPivot.localRotation = Quaternion.Euler(pitch, 0.0f, roll);
                bonkMalletPivot.localScale = _bonkRestScale * malletScale;
            }

            // 2. Dizzy cartoon Star Crown
            if (starCrownPivot != null)
            {
                float crownScale = 0.0f;
                if (t >= 0.74f)
                {
                    float popU = Mathf.Clamp01((t - 0.74f) / 0.28f);
                    crownScale = ElasticPopIn(popU) * exitScale;
                }

                float spinY = t * 170.0f;
                float tiltX = Mathf.Sin(t * 3.4f) * 10.0f;
                float tiltZ = Mathf.Cos(t * 2.9f) * 10.0f;
                starCrownPivot.localPosition = _starCrownRestPos + new Vector3(0.0f, Mathf.Sin(t * 5.0f) * 0.03f, 0.0f);
                starCrownPivot.localRotation = Quaternion.Euler(tiltX, spinY, tiltZ);
                starCrownPivot.localScale = _starCrownRestScale * crownScale;
            }

            // 3. Billboard plaque joyful spring bounce
            if (billboardPlaqueRoot != null)
            {
                float plaqueScale = (t < 0.32f ? ElasticPopIn(t / 0.32f) : 1.0f) * exitScale;
                float bounceY = Mathf.Abs(Mathf.Sin(t * 4.2f)) * 0.055f;
                billboardPlaqueRoot.localPosition = _plaqueRestPos + new Vector3(0.0f, bounceY, 0.0f);
                billboardPlaqueRoot.localScale = _plaqueRestScale * plaqueScale;
            }

            float warmPulse = 0.95f + 0.35f * Mathf.Sin(t * 6.5f);
            ApplyPlaqueTint(new Color(1.00f, 0.74f, 0.16f, 1.0f), warmPulse);
        }

        // =====================================================================
        // Tier 2: BAN THREAT (9.5s)
        // =====================================================================
        private void AnimateTier2BanThreat(float t, float dur)
        {
            float shrinkStart = dur - 0.50f;
            float exitScale = 1.0f;
            if (t >= shrinkStart)
            {
                float u = Mathf.Clamp01((t - shrinkStart) / 0.50f);
                exitScale = 1.0f - u * u * u;
            }

            // 1. Oversized Ban Hammer drop-in, wind-up, slam, and second warning slam
            if (banHammerPivot != null)
            {
                float dropY = 0.0f;
                float pitch = 0.0f;
                float roll = 0.0f;
                float hammerScale = exitScale;

                if (t < 0.45f)
                {
                    float u = t / 0.45f;
                    float dropCurve = 1.0f - (1.0f - u) * (1.0f - u) * (1.0f - u);
                    dropY = Mathf.Lerp(1.40f, 0.0f, dropCurve);
                    pitch = Mathf.Lerp(-24.0f, -8.0f, dropCurve);
                    hammerScale = Mathf.Lerp(0.45f, 1.0f, dropCurve);
                }
                else if (t < 0.94f)
                {
                    float u = (t - 0.45f) / 0.49f;
                    float smooth = u * u * (3.0f - 2.0f * u);
                    float shakeMag = Mathf.Lerp(0.6f, 3.6f, u);
                    pitch = Mathf.Lerp(-8.0f, -68.0f, smooth) + Mathf.Sin(t * 58.0f) * shakeMag;
                    roll = Mathf.Cos(t * 64.0f) * shakeMag * 0.85f;
                }
                else if (t < 1.10f)
                {
                    float u = (t - 0.94f) / 0.16f;
                    float slam = u * u * u;
                    pitch = Mathf.Lerp(-68.0f, 32.0f, slam);
                }
                else
                {
                    if (!_hit1Fired)
                    {
                        _hit1Fired = true;
                        if (banSparksVfx != null)
                        {
                            banSparksVfx.Play();
                        }
                    }

                    if (t < 1.65f)
                    {
                        float u = (t - 1.10f) / 0.55f;
                        pitch = -14.0f + Mathf.Exp(-3.4f * u) * Mathf.Cos(u * Mathf.PI * 2.5f) * 46.0f;
                        roll = Mathf.Exp(-5.0f * u) * Mathf.Sin(t * 54.0f) * 5.0f;
                    }
                    else if (t >= 4.55f && t < 5.55f)
                    {
                        if (t < 4.86f)
                        {
                            float u = (t - 4.55f) / 0.31f;
                            float smooth = u * u * (3.0f - 2.0f * u);
                            pitch = Mathf.Lerp(-14.0f, -60.0f, smooth) + Mathf.Sin(t * 55.0f) * 2.6f;
                        }
                        else if (t < 5.00f)
                        {
                            float u = (t - 4.86f) / 0.14f;
                            pitch = Mathf.Lerp(-60.0f, 30.0f, u * u * u);
                        }
                        else
                        {
                            if (!_hit2Fired)
                            {
                                _hit2Fired = true;
                                PlaySpatialClip(banThreatSfxClip, 0.72f);
                                if (banSparksVfx != null)
                                {
                                    banSparksVfx.Play();
                                }
                            }
                            float u = (t - 5.00f) / 0.55f;
                            pitch = -14.0f + Mathf.Exp(-3.8f * u) * Mathf.Cos(u * Mathf.PI * 2.5f) * 44.0f;
                        }
                    }
                    else
                    {
                        pitch = -14.0f + Mathf.Sin(t * 3.0f) * 6.0f;
                        roll = Mathf.Sin(t * 2.3f) * 3.5f;
                        dropY = Mathf.Sin(t * 3.0f) * 0.07f;
                    }
                }

                banHammerPivot.localPosition = _banHammerRestPos + new Vector3(0.0f, dropY, 0.0f);
                banHammerPivot.localRotation = Quaternion.Euler(pitch, 0.0f, roll);
                banHammerPivot.localScale = _banHammerRestScale * hammerScale;
            }

            // 2. Rapidly spinning Alarm Halo (240 deg/s)
            if (alarmHaloPivot != null)
            {
                float haloIn = Mathf.Clamp01(t / 0.35f);
                float haloScale = ElasticPopIn(haloIn) * exitScale;
                alarmHaloPivot.localPosition = _alarmHaloRestPos;
                alarmHaloPivot.localRotation = Quaternion.Euler(0.0f, t * 240.0f, 0.0f);
                alarmHaloPivot.localScale = _alarmHaloRestScale * haloScale;
            }

            // 3. Pulsing Crimson Spotlight Cone (0 realtime lights!)
            if (banBeamCone != null)
            {
                float coneIn = Mathf.Clamp01(t / 0.45f);
                float conePulse = 1.0f + Mathf.Sin(t * 10.0f) * 0.06f;
                float xzScale = coneIn * conePulse * exitScale;
                float yScale = coneIn * exitScale;
                banBeamCone.localScale = new Vector3(
                    _banBeamRestScale.x * xzScale,
                    _banBeamRestScale.y * yScale,
                    _banBeamRestScale.z * xzScale);
            }

            // 4. Dramatic crimson strobe on renderers + plaque frame + flashing headline
            float strobe = 0.5f + 0.5f * Mathf.Sin(t * 14.0f);
            ApplyCrimsonPulse(strobe);
            ApplyPlaqueTint(new Color(0.98f, 0.08f, 0.06f, 1.0f), 1.0f + strobe * 2.0f);

            if (plaqueTitleText != null)
            {
                plaqueTitleText.color = (strobe > 0.52f)
                    ? new Color(1.00f, 0.22f, 0.16f, 1.0f)
                    : new Color(1.00f, 0.96f, 0.92f, 1.0f);
            }

            if (billboardPlaqueRoot != null)
            {
                float plaqueIn = t < 0.35f ? ElasticPopIn(t / 0.35f) : 1.0f;
                float pulseScale = 1.0f + strobe * 0.045f;
                billboardPlaqueRoot.localPosition = _plaqueRestPos + new Vector3(0.0f, Mathf.Sin(t * 7.0f) * 0.03f, 0.0f);
                billboardPlaqueRoot.localScale = _plaqueRestScale * (plaqueIn * pulseScale * exitScale);
            }
        }

        // =====================================================================
        // Tracking, Orientation & MPB Helpers (Zero GC)
        // =====================================================================
        private bool UpdateHeadTracking(bool snapImmediate)
        {
            VRCPlayerApi target = VRCPlayerApi.GetPlayerById(_targetPlayerId);
            if (!Utilities.IsValid(target))
            {
                return false;
            }

            Vector3 feetPos = target.GetPosition();
            Vector3 headBone = target.GetBonePosition(HumanBodyBones.Head);
            Vector3 anchorPos;

            bool headBoneValid = headBone.sqrMagnitude > 0.0001f &&
                (headBone - feetPos).sqrMagnitude < 16.0f &&
                headBone.y >= feetPos.y + 0.35f;

            if (headBoneValid)
            {
                anchorPos = headBone + new Vector3(0.0f, headVerticalOffset, 0.0f);
                float minY = feetPos.y + minFeetClearanceY;
                if (anchorPos.y < minY)
                {
                    anchorPos.y = minY;
                }
            }
            else
            {
                anchorPos = feetPos + new Vector3(0.0f, fallbackFeetOffsetY, 0.0f);
            }

            Transform rigTr = warningRigRoot.transform;
            if (snapImmediate)
            {
                rigTr.position = anchorPos;
            }
            else
            {
                float lerpFactor = Mathf.Clamp01(Time.deltaTime * 18.0f);
                rigTr.position = Vector3.Lerp(rigTr.position, anchorPos, lerpFactor);
            }

            return true;
        }

        private void OrientBillboardToLocalViewer()
        {
            if (billboardPlaqueRoot == null)
            {
                return;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            Vector3 viewerHead = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head).position;
            Vector3 toViewer = viewerHead - billboardPlaqueRoot.position;
            toViewer.y = 0.0f;

            if (toViewer.sqrMagnitude > 0.001f)
            {
                // Front TMP_Text faces local -Z (Quaternion.identity), so +Z looks away from viewer
                Quaternion desiredRot = Quaternion.LookRotation(-toViewer.normalized, Vector3.up);
                billboardPlaqueRoot.rotation = Quaternion.Slerp(
                    billboardPlaqueRoot.rotation,
                    desiredRot,
                    Mathf.Clamp01(Time.deltaTime * 14.0f));
            }
        }

        private void ApplyCrimsonPulse(float strobe01)
        {
            if (crimsonPulseRenderers == null || crimsonPulseRenderers.Length == 0)
            {
                return;
            }

            if (_mpb == null)
            {
                _mpb = new MaterialPropertyBlock();
            }

            Color baseCol = Color.Lerp(
                new Color(0.76f, 0.06f, 0.06f, 0.72f),
                new Color(1.00f, 0.16f, 0.10f, 0.92f),
                strobe01);
            Color emissCol = new Color(1.00f, 0.10f, 0.08f, 1.0f) * (0.9f + strobe01 * 2.4f);
            Color beamColA = new Color(1.00f, 0.14f, 0.10f, 1.0f);
            Color beamColB = new Color(0.95f, 0.04f, 0.06f, 1.0f);
            float beamIntensity = 0.75f + strobe01 * 0.90f;

            for (int i = 0; i < crimsonPulseRenderers.Length; i++)
            {
                Renderer rend = crimsonPulseRenderers[i];
                if (rend == null)
                {
                    continue;
                }

                rend.GetPropertyBlock(_mpb);
                _mpb.SetColor("_Color", baseCol);
                _mpb.SetColor("_EmissionColor", emissCol);
                _mpb.SetColor("_VRV_ColorA", beamColA);
                _mpb.SetColor("_VRV_ColorB", beamColB);
                _mpb.SetFloat("_VRV_ClubIntensity", beamIntensity);
                rend.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyPlaqueTint(Color color, float emissionScale)
        {
            if (plaqueFrameRenderer == null)
            {
                return;
            }

            if (_mpb == null)
            {
                _mpb = new MaterialPropertyBlock();
            }

            plaqueFrameRenderer.GetPropertyBlock(_mpb);
            _mpb.SetColor("_Color", color);
            _mpb.SetColor("_EmissionColor", color * emissionScale);
            plaqueFrameRenderer.SetPropertyBlock(_mpb);
        }

        private void PlaySpatialClip(AudioClip clip, float volumeScale)
        {
            if (warningAudio3D == null)
            {
                return;
            }

            if (clip != null)
            {
                warningAudio3D.PlayOneShot(clip, volumeScale);
            }
            else if (warningAudio3D.clip != null)
            {
                warningAudio3D.Play();
            }
        }

        private float ElasticPopIn(float u)
        {
            u = Mathf.Clamp01(u);
            if (u < 0.70f)
            {
                float k = u / 0.70f;
                return (1.0f - (1.0f - k) * (1.0f - k)) * 1.15f;
            }
            float b = (u - 0.70f) / 0.30f;
            return Mathf.Lerp(1.15f, 1.0f, b * b * (3.0f - 2.0f * b));
        }

        private void CaptureRestTransforms()
        {
            if (_capturedRest)
            {
                return;
            }

            _capturedRest = true;

            if (bonkMalletPivot != null)
            {
                _bonkRestPos = bonkMalletPivot.localPosition;
                _bonkRestScale = bonkMalletPivot.localScale;
            }
            if (starCrownPivot != null)
            {
                _starCrownRestPos = starCrownPivot.localPosition;
                _starCrownRestScale = starCrownPivot.localScale;
            }
            if (banHammerPivot != null)
            {
                _banHammerRestPos = banHammerPivot.localPosition;
                _banHammerRestScale = banHammerPivot.localScale;
            }
            if (alarmHaloPivot != null)
            {
                _alarmHaloRestPos = alarmHaloPivot.localPosition;
                _alarmHaloRestScale = alarmHaloPivot.localScale;
            }
            if (banBeamCone != null)
            {
                _banBeamRestScale = banBeamCone.localScale;
            }
            if (billboardPlaqueRoot != null)
            {
                _plaqueRestPos = billboardPlaqueRoot.localPosition;
                _plaqueRestScale = billboardPlaqueRoot.localScale;
            }
        }

        private void ResetRigPosesForStart(bool isTier2)
        {
            if (bonkMalletPivot != null)
            {
                bonkMalletPivot.localPosition = _bonkRestPos;
                bonkMalletPivot.localRotation = Quaternion.Euler(-55.0f, 0.0f, 0.0f);
                bonkMalletPivot.localScale = Vector3.zero;
            }
            if (starCrownPivot != null)
            {
                starCrownPivot.localPosition = _starCrownRestPos;
                starCrownPivot.localRotation = Quaternion.identity;
                starCrownPivot.localScale = Vector3.zero;
            }
            if (banHammerPivot != null)
            {
                banHammerPivot.localPosition = _banHammerRestPos + new Vector3(0.0f, isTier2 ? 1.40f : 0.0f, 0.0f);
                banHammerPivot.localRotation = Quaternion.Euler(-24.0f, 0.0f, 0.0f);
                banHammerPivot.localScale = _banHammerRestScale * 0.45f;
            }
            if (alarmHaloPivot != null)
            {
                alarmHaloPivot.localPosition = _alarmHaloRestPos;
                alarmHaloPivot.localRotation = Quaternion.identity;
                alarmHaloPivot.localScale = Vector3.zero;
            }
            if (banBeamCone != null)
            {
                banBeamCone.localScale = Vector3.zero;
            }
            if (billboardPlaqueRoot != null)
            {
                billboardPlaqueRoot.localPosition = _plaqueRestPos;
                billboardPlaqueRoot.localScale = Vector3.zero;
            }
        }
    }
}
