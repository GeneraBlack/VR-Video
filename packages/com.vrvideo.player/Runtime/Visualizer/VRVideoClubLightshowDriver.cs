using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Synchronized Quest-safe Club & Disco Lightshow DMX controller (v2.5.0).
    /// Drives articulated Pan/Tilt moving heads, volumetric Fresnel beams, laser fans,
    /// 16-segment RGB LED pixel bars, modular LED dancefloors, and fixture lenses via
    /// a single reusable MaterialPropertyBlock (zero realtime lights or shadow casters).
    /// Supports synced DMX presets (Auto/Rave/Laser/Chill/Strobe/Off) plus strictly local
    /// per-player Strobe-Safe comfort mode and Brightness control (100%/60%/25%/Off).
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
    public class VRVideoClubLightshowDriver : UdonSharpBehaviour
    {
        private const int BRIGHTNESS_STEP_100 = 0;
        private const int BRIGHTNESS_STEP_60 = 1;
        private const int BRIGHTNESS_STEP_25 = 2;
        private const int BRIGHTNESS_STEP_OFF = 3;
        private const int BRIGHTNESS_STEP_COUNT = 4;

        private const float INTENSITY_FADE_SPEED = 3.5f;
        private const float REACTION_BURST_DURATION = 0.6f;
        private const float BLINDER_BURST_DURATION = 0.85f;

        [Header("Connected Subsystems")]
        [Tooltip("Optional VRVideoPlayerCore for automatic cinema dimming vs audio club energy.")]
        public VRVideoPlayerCore core;

        [Tooltip("Optional VRVideoVisualizerDriver for standalone FFT fallback when AudioLink is absent.")]
        public VRVideoVisualizerDriver visualizerDriver;

        [Header("Articulated Moving Head Rig")]
        public Transform[] movingHeadYokes;
        public Transform[] movingHeadHeads;
        public float[] movingHeadPhases;

        [Header("GPU Shader Fixture Renderers")]
        public Renderer[] beamRenderers;
        public Renderer[] laserRenderers;
        public Renderer[] ledBarRenderers;
        public Renderer[] dancefloorRenderers;
        public Renderer[] fixtureLensRenderers;

        [Header("Optional DMX Console UI Labels")]
        public Text presetStatusLabel;
        public Text strobeSafeLabel;
        public Text brightnessLabel;

        [Header("Lightshow Intensity & Palette Tuning")]
        [Range(0f, 2f)]
        public float audioClubIntensity = 1.0f;

        [Range(0f, 2f)]
        public float cinemaVideoIntensity = 0.28f;

        [Range(0f, 2f)]
        public float idleIntensity = 0.35f;

        public Color colorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        public Color colorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);

        [Range(0.1f, 4.0f)]
        public float baseSpeed = 1.0f;

        // ---- Synced Network State ----
        [UdonSynced] private int _syncedPreset = VRVideoRules.LIGHTSHOW_AUTO;
        [UdonSynced] private bool _syncedInstantBlackout = false;
        [UdonSynced] private int _syncedBlinderSeq = 0;

        // ---- Local Per-Player Comfort State (NEVER Synced) ----
        private bool _localStrobeSafe = false;
        private int _localBrightnessStep = BRIGHTNESS_STEP_100;

        // ---- Internal Runtime State ----
        private MaterialPropertyBlock _mpb;
        private bool _initialized = false;
        private float _currentIntensity = 0f;
        private float _targetIntensity = 0f;
        private float _nextKinematicsTime = 0f;
        private bool _shaderDirty = true;
        private bool _headsParked = false;
        private bool _hasPositionedHeads = false;
        private bool _isActive = false;
        private bool _pendingOwnershipSerialization = false;
        private bool _pendingRetryScheduled = false;
        private float _reactionBurstTimer = 0f;
        private float _blinderBurstTimer = 0f;
        private int _lastHandledBlinderSeq = 0;

        // ---- Show-Design Interpolation & BPM Sync State (v2.13.0) ----
        private float _remoteTransitionSeconds = 1.5f;
        private float _targetShowIntensity = 1.0f;
        private float _currentShowIntensity = 1.0f;
        private float _targetShowSpeed = 1.0f;
        private float _currentShowSpeed = 1.0f;
        private float _showBpm = 0f;
        private int _targetFixtureMask = VRVideoRules.FIXTURE_ALL;
        private bool _remoteBlackoutActive = false;
        private float _maskHeads = 1.0f;
        private float _maskBeams = 1.0f;
        private float _maskLasers = 1.0f;
        private float _maskLedBars = 1.0f;
        private float _maskDancefloor = 1.0f;
        private Color _currentColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        private Color _currentColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);
        private Color _targetColorA = new Color(0.0f, 0.90f, 1.0f, 1.0f);
        private Color _targetColorB = new Color(1.0f, 0.12f, 0.68f, 1.0f);

        private int _propClubIntensity;
        private int _propClubMode;
        private int _propStrobeSafe;
        private int _propPhaseOffset;
        private int _propColorA;
        private int _propColorB;
        private int _propSpeed;
        private int _propEmissionColor;

        private void Start()
        {
            EnsureInitialized();
            _syncedPreset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            RecomputeTargetState(true);
            ApplyAllShaders();
            UpdateMovingHeads(Time.time, true);
            UpdateStatusLabels();
            _shaderDirty = false;
        }

        private void Update()
        {
            if (!_initialized)
            {
                return;
            }

            bool showInterpolating = IsShowStateInterpolating();

            // Fast zero-CPU exit when lightshow is turned Off or local brightness is Off and settled
            if (!_isActive && !_shaderDirty && _headsParked && _reactionBurstTimer <= 0f && _blinderBurstTimer <= 0f && !showInterpolating)
            {
                return;
            }

            float now = Time.time;
            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            bool blackoutNow = IsBlackoutActive();
            bool burstAllowed = !_localStrobeSafe &&
                                _localBrightnessStep != BRIGHTNESS_STEP_OFF &&
                                preset != VRVideoRules.LIGHTSHOW_OFF &&
                                !blackoutNow;
            if (_reactionBurstTimer > 0f)
            {
                if (!burstAllowed)
                {
                    _reactionBurstTimer = 0f;
                    _shaderDirty = true;
                }
                else
                {
                    _reactionBurstTimer -= Time.deltaTime;
                    if (_reactionBurstTimer < 0f)
                    {
                        _reactionBurstTimer = 0f;
                    }
                    _shaderDirty = true;
                }
            }

            if (_blinderBurstTimer > 0f)
            {
                if (!burstAllowed)
                {
                    _blinderBurstTimer = 0f;
                    _shaderDirty = true;
                }
                else
                {
                    _blinderBurstTimer -= Time.deltaTime;
                    if (_blinderBurstTimer < 0f)
                    {
                        _blinderBurstTimer = 0f;
                    }
                    _shaderDirty = true;
                }
            }

            if (showInterpolating)
            {
                StepShowInterpolation(Time.deltaTime);
                RecomputeTargetState(false);
                _shaderDirty = true;
            }

            if (_showBpm > 0f && _isActive && !blackoutNow && _localBrightnessStep != BRIGHTNESS_STEP_OFF && preset != VRVideoRules.LIGHTSHOW_OFF)
            {
                _shaderDirty = true;
            }

            float intensityFadeRate = INTENSITY_FADE_SPEED;
            if (_remoteTransitionSeconds > 0.05f)
            {
                float showRate = 1.0f / _remoteTransitionSeconds;
                if (showRate < intensityFadeRate && !_syncedInstantBlackout)
                {
                    intensityFadeRate = showRate;
                }
            }

            bool fading = !Mathf.Approximately(_currentIntensity, _targetIntensity);
            if (fading)
            {
                _currentIntensity = Mathf.MoveTowards(
                    _currentIntensity,
                    _targetIntensity,
                    Time.deltaTime * intensityFadeRate);
                if (Mathf.Abs(_currentIntensity - _targetIntensity) <= 0.001f)
                {
                    _currentIntensity = _targetIntensity;
                }
                _shaderDirty = true;
            }

            if (_shaderDirty)
            {
                ApplyAllShaders();
                _shaderDirty = false;
            }

            bool turnedOff = preset == VRVideoRules.LIGHTSHOW_OFF ||
                             _localBrightnessStep == BRIGHTNESS_STEP_OFF ||
                             (_targetIntensity <= 0.001f && _currentIntensity <= 0.001f);

            if (turnedOff)
            {
                if (!_headsParked)
                {
                    UpdateMovingHeads(now, true);
                }
                _isActive = false;
                SyncStandaloneSpectrumFlag(false);
                return;
            }

            if (now >= _nextKinematicsTime)
            {
                _nextKinematicsTime = now + GetKinematicsInterval();
                UpdateMovingHeads(now, false);
                if (fixtureLensRenderers != null && fixtureLensRenderers.Length > 0)
                {
                    ApplyFixtureLensEmission(now);
                }
            }
        }

        public override void OnDeserialization()
        {
            EnsureInitialized();
            if (!Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = false;
            }
            _syncedPreset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            if (_syncedBlinderSeq != _lastHandledBlinderSeq)
            {
                _lastHandledBlinderSeq = _syncedBlinderSeq;
                ApplyLocalBlinderBurst();
            }
            RefreshLighting();
        }

        public override void OnOwnershipTransferred(VRCPlayerApi player)
        {
            if (!Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = false;
                return;
            }

            if (_pendingOwnershipSerialization)
            {
                _pendingOwnershipSerialization = false;
                RequestSerialization();
            }
        }

        public void _RetryPendingOwnershipSerialization()
        {
            _pendingRetryScheduled = false;
            if (!_pendingOwnershipSerialization)
            {
                return;
            }

            if (Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = false;
                RequestSerialization();
            }
            else
            {
                _pendingOwnershipSerialization = false;
            }
        }

        // ---- Creator Event-API Callbacks ----

        public void OnVRVideoWebRemoteLightshowChanged()
        {
            if (core == null || !Networking.IsOwner(core.gameObject))
            {
                return;
            }

            int nextPreset = core.GetPendingWebRemoteLightshowPreset();
            if (nextPreset < 0)
            {
                return;
            }

            ApplyAndSyncPresetInternal(nextPreset);
        }

        public void OnVRVideoTrackStarted()
        {
            RefreshLighting();
        }

        public void OnVRVideoPlaybackStateChanged()
        {
            RefreshLighting();
        }

        public void OnVRVideoAudioModeChanged()
        {
            RefreshLighting();
        }

        public void OnVRVideoEventSyncChanged()
        {
            RefreshLighting();
        }

        public void OnVRVideoAudienceReactionReceived()
        {
            EnsureInitialized();
            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            if (_localStrobeSafe ||
                _localBrightnessStep == BRIGHTNESS_STEP_OFF ||
                preset == VRVideoRules.LIGHTSHOW_OFF)
            {
                _reactionBurstTimer = 0f;
                return;
            }

            _reactionBurstTimer = REACTION_BURST_DURATION;
            _shaderDirty = true;
        }

        public void OnVRVideoShowCueChanged()
        {
            if (core == null)
            {
                return;
            }

            ApplyRemoteShowState(
                core.GetShowFadeSeconds(),
                core.GetShowLightIntensity(),
                core.GetShowLightSpeed(),
                core.GetShowBpm(),
                core.GetShowFixtureMask(),
                core.IsShowBlackoutActive());
        }

        // ---- Show-Design & In-World DMX Instant Control API (v2.13.0) ----

        public void ApplyRemoteShowState(
            float fadeSeconds,
            float lightIntensity,
            float lightSpeed,
            float showBpm,
            int fixtureMask,
            bool blackoutActive)
        {
            EnsureInitialized();
            _remoteTransitionSeconds = VRVideoRules.ClampFadeSeconds(fadeSeconds);
            _targetShowIntensity = VRVideoRules.ClampLightIntensity(lightIntensity);
            _targetShowSpeed = VRVideoRules.ClampLightSpeed(lightSpeed);
            _showBpm = VRVideoRules.ClampShowBpm(showBpm);
            _targetFixtureMask = VRVideoRules.ClampFixtureMask(fixtureMask);
            _remoteBlackoutActive = blackoutActive;

            if (_remoteTransitionSeconds <= 0.01f)
            {
                _currentShowIntensity = _targetShowIntensity;
                _currentShowSpeed = _targetShowSpeed;
                _maskHeads = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_MOVING_HEADS) ? 1f : 0f;
                _maskBeams = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_BEAMS) ? 1f : 0f;
                _maskLasers = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_LASERS) ? 1f : 0f;
                _maskLedBars = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_LED_BARS) ? 1f : 0f;
                _maskDancefloor = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_DANCEFLOOR) ? 1f : 0f;
            }

            RefreshLighting();
        }

        public void SetShowColors(Color nextColorA, Color nextColorB)
        {
            EnsureInitialized();
            _targetColorA = nextColorA;
            _targetColorB = nextColorB;
            if (_remoteTransitionSeconds <= 0.01f)
            {
                _currentColorA = nextColorA;
                _currentColorB = nextColorB;
            }
            _shaderDirty = true;
        }

        public void ToggleInstantBlackout()
        {
            EnsureInitialized();
            if (core != null && !core.CanLocalPlayerControl())
            {
                return;
            }

            TakeOwnershipForSync();
            _syncedInstantBlackout = !_syncedInstantBlackout;
            if (_syncedInstantBlackout)
            {
                _reactionBurstTimer = 0f;
                _blinderBurstTimer = 0f;
            }
            RequestSerialization();
            RefreshLighting();
        }

        public void TriggerInWorldBlinderBurst()
        {
            EnsureInitialized();
            if (core != null && !core.CanLocalPlayerControl())
            {
                return;
            }

            TakeOwnershipForSync();
            _syncedBlinderSeq++;
            _lastHandledBlinderSeq = _syncedBlinderSeq;
            ApplyLocalBlinderBurst();
            RequestSerialization();
        }

        public bool IsBlackoutActive()
        {
            return _syncedInstantBlackout || _remoteBlackoutActive;
        }

        public float GetShowBpm()
        {
            return _showBpm;
        }

        public int GetFixtureMask()
        {
            return _targetFixtureMask;
        }

        // ---- Public UI & Trigger API ----

        public void CyclePreset()
        {
            EnsureInitialized();
            int next = (VRVideoRules.ClampLightshowPreset(_syncedPreset) + 1) % VRVideoRules.LIGHTSHOW_PRESET_COUNT;
            SetPresetInternal(next);
        }

        public void SetPresetAuto()
        {
            SetPresetInternal(VRVideoRules.LIGHTSHOW_AUTO);
        }

        public void SetPresetRave()
        {
            SetPresetInternal(VRVideoRules.LIGHTSHOW_RAVE);
        }

        public void SetPresetLaser()
        {
            SetPresetInternal(VRVideoRules.LIGHTSHOW_LASER);
        }

        public void SetPresetChill()
        {
            SetPresetInternal(VRVideoRules.LIGHTSHOW_CHILL);
        }

        public void SetPresetStrobe()
        {
            SetPresetInternal(VRVideoRules.LIGHTSHOW_STROBE);
        }

        public void SetPresetOff()
        {
            SetPresetInternal(VRVideoRules.LIGHTSHOW_OFF);
        }

        public void ToggleStrobeSafe()
        {
            EnsureInitialized();
            _localStrobeSafe = !_localStrobeSafe;
            if (_localStrobeSafe)
            {
                _reactionBurstTimer = 0f;
                _blinderBurstTimer = 0f;
            }
            _shaderDirty = true;
            UpdateStatusLabels();
            if (!_isActive)
            {
                ApplyAllShaders();
                _shaderDirty = false;
            }
        }

        public void CycleLocalBrightness()
        {
            EnsureInitialized();
            _localBrightnessStep = (_localBrightnessStep + 1) % BRIGHTNESS_STEP_COUNT;
            if (_localBrightnessStep == BRIGHTNESS_STEP_OFF)
            {
                _reactionBurstTimer = 0f;
                _blinderBurstTimer = 0f;
            }
            RefreshLighting();
        }

        public void RefreshLighting()
        {
            EnsureInitialized();
            RecomputeTargetState(false);
            _shaderDirty = true;
            UpdateStatusLabels();
            if (!_isActive && _currentIntensity <= 0.001f)
            {
                ApplyAllShaders();
                UpdateMovingHeads(Time.time, true);
                _shaderDirty = false;
            }
        }

        // ---- Public Read-Only Getters ----

        public int GetPreset()
        {
            return VRVideoRules.ClampLightshowPreset(_syncedPreset);
        }

        public bool IsStrobeSafe()
        {
            return _localStrobeSafe;
        }

        public float GetLocalBrightnessMultiplier()
        {
            return GetBrightnessMultiplierForStep(_localBrightnessStep);
        }

        public float GetEffectiveIntensity()
        {
            return _currentIntensity;
        }

        // ---- Internal Implementation ----

        private void SetPresetInternal(int preset)
        {
            EnsureInitialized();
            if (core != null && !core.CanLocalPlayerControl())
            {
                return;
            }

            ApplyAndSyncPresetInternal(preset);
        }

        private void TakeOwnershipForSync()
        {
            bool tookOwnership = false;
            if (Networking.LocalPlayer != null && !Networking.IsOwner(gameObject))
            {
                Networking.SetOwner(Networking.LocalPlayer, gameObject);
                tookOwnership = true;
            }

            if (tookOwnership || !Networking.IsOwner(gameObject))
            {
                _pendingOwnershipSerialization = true;
                if (!_pendingRetryScheduled)
                {
                    _pendingRetryScheduled = true;
                    SendCustomEventDelayedSeconds(nameof(_RetryPendingOwnershipSerialization), 0.35f);
                }
            }
            else
            {
                _pendingOwnershipSerialization = false;
            }
        }

        private void ApplyAndSyncPresetInternal(int preset)
        {
            EnsureInitialized();
            TakeOwnershipForSync();
            _syncedPreset = VRVideoRules.ClampLightshowPreset(preset);
            RequestSerialization();
            RefreshLighting();
        }

        private void ApplyLocalBlinderBurst()
        {
            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            if (_localStrobeSafe ||
                _localBrightnessStep == BRIGHTNESS_STEP_OFF ||
                preset == VRVideoRules.LIGHTSHOW_OFF ||
                IsBlackoutActive())
            {
                _blinderBurstTimer = 0f;
                return;
            }

            _blinderBurstTimer = BLINDER_BURST_DURATION;
            _shaderDirty = true;
        }

        private bool IsShowStateInterpolating()
        {
            float tHeads = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_MOVING_HEADS) ? 1f : 0f;
            float tBeams = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_BEAMS) ? 1f : 0f;
            float tLasers = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_LASERS) ? 1f : 0f;
            float tLeds = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_LED_BARS) ? 1f : 0f;
            float tFloor = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_DANCEFLOOR) ? 1f : 0f;

            if (!Mathf.Approximately(_currentShowIntensity, _targetShowIntensity) ||
                !Mathf.Approximately(_currentShowSpeed, _targetShowSpeed) ||
                !Mathf.Approximately(_maskHeads, tHeads) ||
                !Mathf.Approximately(_maskBeams, tBeams) ||
                !Mathf.Approximately(_maskLasers, tLasers) ||
                !Mathf.Approximately(_maskLedBars, tLeds) ||
                !Mathf.Approximately(_maskDancefloor, tFloor))
            {
                return true;
            }

            float cDiff = Mathf.Abs(_currentColorA.r - _targetColorA.r) +
                          Mathf.Abs(_currentColorA.g - _targetColorA.g) +
                          Mathf.Abs(_currentColorA.b - _targetColorA.b) +
                          Mathf.Abs(_currentColorB.r - _targetColorB.r) +
                          Mathf.Abs(_currentColorB.g - _targetColorB.g) +
                          Mathf.Abs(_currentColorB.b - _targetColorB.b);
            return cDiff > 0.004f;
        }

        private void StepShowInterpolation(float deltaTime)
        {
            float dur = _remoteTransitionSeconds > 0.05f ? _remoteTransitionSeconds : 0.25f;
            float rate = 1.0f / dur;
            float step = deltaTime * rate;

            _currentShowIntensity = Mathf.MoveTowards(_currentShowIntensity, _targetShowIntensity, step * 2.0f);
            _currentShowSpeed = Mathf.MoveTowards(_currentShowSpeed, _targetShowSpeed, step * 2.0f);

            float tHeads = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_MOVING_HEADS) ? 1f : 0f;
            float tBeams = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_BEAMS) ? 1f : 0f;
            float tLasers = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_LASERS) ? 1f : 0f;
            float tLeds = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_LED_BARS) ? 1f : 0f;
            float tFloor = VRVideoRules.HasFixtureLayer(_targetFixtureMask, VRVideoRules.FIXTURE_DANCEFLOOR) ? 1f : 0f;

            _maskHeads = Mathf.MoveTowards(_maskHeads, tHeads, step);
            _maskBeams = Mathf.MoveTowards(_maskBeams, tBeams, step);
            _maskLasers = Mathf.MoveTowards(_maskLasers, tLasers, step);
            _maskLedBars = Mathf.MoveTowards(_maskLedBars, tLeds, step);
            _maskDancefloor = Mathf.MoveTowards(_maskDancefloor, tFloor, step);

            float colorT = Mathf.Clamp01(step * 3.0f);
            _currentColorA = Color.Lerp(_currentColorA, _targetColorA, colorT);
            _currentColorB = Color.Lerp(_currentColorB, _targetColorB, colorT);
        }

        private void EnsureInitialized()
        {
            if (_initialized)
            {
                return;
            }

            _mpb = new MaterialPropertyBlock();
            _propClubIntensity = VRCShader.PropertyToID("_VRV_ClubIntensity");
            _propClubMode = VRCShader.PropertyToID("_VRV_ClubMode");
            _propStrobeSafe = VRCShader.PropertyToID("_VRV_StrobeSafe");
            _propPhaseOffset = VRCShader.PropertyToID("_VRV_PhaseOffset");
            _propColorA = VRCShader.PropertyToID("_VRV_ColorA");
            _propColorB = VRCShader.PropertyToID("_VRV_ColorB");
            _propSpeed = VRCShader.PropertyToID("_VRV_Speed");
            _propEmissionColor = VRCShader.PropertyToID("_EmissionColor");
            _currentColorA = colorA;
            _currentColorB = colorB;
            _targetColorA = colorA;
            _targetColorB = colorB;
            _initialized = true;
        }

        private void RecomputeTargetState(bool instant)
        {
            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            bool isPlaying = core != null && core.IsPlaying();
            int mediaType = core != null ? core.GetActiveMediaType() : VRVideoRules.MEDIA_AUDIO;

            float baseTarget = VRVideoRules.ComputeLightshowTargetIntensity(
                preset,
                isPlaying,
                mediaType,
                audioClubIntensity,
                cinemaVideoIntensity,
                idleIntensity);

            float brightnessMult = GetBrightnessMultiplierForStep(_localBrightnessStep);
            bool blackoutNow = IsBlackoutActive();
            bool hardOff = preset == VRVideoRules.LIGHTSHOW_OFF || _localBrightnessStep == BRIGHTNESS_STEP_OFF;

            _targetIntensity = (hardOff || blackoutNow)
                ? 0f
                : Mathf.Clamp(baseTarget * _currentShowIntensity * brightnessMult, 0f, 2.0f);

            if (instant || hardOff || _syncedInstantBlackout)
            {
                _currentIntensity = (hardOff || blackoutNow) ? 0f : _targetIntensity;
                if (hardOff || blackoutNow)
                {
                    _reactionBurstTimer = 0f;
                    _blinderBurstTimer = 0f;
                }
            }

            bool shouldBeActive = !hardOff &&
                                  (!blackoutNow || _currentIntensity > 0.001f) &&
                                  (_targetIntensity > 0.001f || _currentIntensity > 0.001f);
            _isActive = shouldBeActive;

            if (shouldBeActive)
            {
                _headsParked = false;
            }

            SyncStandaloneSpectrumFlag(shouldBeActive);
        }

        private void SyncStandaloneSpectrumFlag(bool clubActive)
        {
            if (visualizerDriver != null)
            {
                visualizerDriver.forceStandaloneSpectrum = clubActive;
            }
        }

        private float GetKinematicsInterval()
        {
#if UNITY_ANDROID || UNITY_IOS
            return 0.0333f;
#else
            return 0.0166f;
#endif
        }

        private float GetBrightnessMultiplierForStep(int step)
        {
            if (step == BRIGHTNESS_STEP_60) return 0.60f;
            if (step == BRIGHTNESS_STEP_25) return 0.25f;
            if (step == BRIGHTNESS_STEP_OFF) return 0.0f;
            return 1.0f;
        }

        private string GetBrightnessLabelForStep(int step)
        {
            if (step == BRIGHTNESS_STEP_60) return "60%";
            if (step == BRIGHTNESS_STEP_25) return "25%";
            if (step == BRIGHTNESS_STEP_OFF) return "Off";
            return "100%";
        }

        private float GetFixturePhase(int index)
        {
            if (movingHeadPhases != null && index >= 0 && index < movingHeadPhases.Length)
            {
                return movingHeadPhases[index];
            }
            return index * 0.785398f;
        }

        private void UpdateMovingHeads(float now, bool forcePark)
        {
            int yokeCount = movingHeadYokes != null ? movingHeadYokes.Length : 0;
            int headCount = movingHeadHeads != null ? movingHeadHeads.Length : 0;
            int fixtureCount = yokeCount > headCount ? yokeCount : headCount;

            if (fixtureCount <= 0)
            {
                if (forcePark) _headsParked = true;
                return;
            }

            bool parkHeads = forcePark || _maskHeads <= 0.001f;
            int preset = parkHeads ? VRVideoRules.LIGHTSHOW_OFF : VRVideoRules.ClampLightshowPreset(_syncedPreset);
            float speed = Mathf.Clamp(baseSpeed * _currentShowSpeed, 0.1f, 4.0f);
            if (_localStrobeSafe && preset == VRVideoRules.LIGHTSHOW_STROBE)
            {
                speed *= 0.45f;
            }

            float scaledTime = now * speed;
            float headDamp = VRVideoRules.ComputeSmoothDampFactor(GetKinematicsInterval(), 0.35f);
            bool snapImmediate = !_hasPositionedHeads;
            bool anyHeadMoving = false;
            for (int i = 0; i < fixtureCount; i++)
            {
                float panDeg;
                float tiltDeg;
                VRVideoRules.ComputeMovingHeadPanTilt(
                    preset,
                    scaledTime,
                    GetFixturePhase(i),
                    out panDeg,
                    out tiltDeg);
                panDeg *= _maskHeads;
                tiltDeg *= _maskHeads;

                if (movingHeadYokes != null && i < movingHeadYokes.Length && movingHeadYokes[i] != null)
                {
                    Quaternion targetYoke = Quaternion.Euler(0f, panDeg, 0f);
                    if (snapImmediate)
                    {
                        movingHeadYokes[i].localRotation = targetYoke;
                    }
                    else
                    {
                        Quaternion nextYoke = Quaternion.Slerp(movingHeadYokes[i].localRotation, targetYoke, headDamp);
                        if (Quaternion.Angle(nextYoke, targetYoke) <= 0.4f)
                        {
                            nextYoke = targetYoke;
                        }
                        else
                        {
                            anyHeadMoving = true;
                        }
                        movingHeadYokes[i].localRotation = nextYoke;
                    }
                }

                if (movingHeadHeads != null && i < movingHeadHeads.Length && movingHeadHeads[i] != null)
                {
                    Quaternion targetHead = Quaternion.Euler(tiltDeg, 0f, 0f);
                    if (snapImmediate)
                    {
                        movingHeadHeads[i].localRotation = targetHead;
                    }
                    else
                    {
                        Quaternion nextHead = Quaternion.Slerp(movingHeadHeads[i].localRotation, targetHead, headDamp);
                        if (Quaternion.Angle(nextHead, targetHead) <= 0.4f)
                        {
                            nextHead = targetHead;
                        }
                        else
                        {
                            anyHeadMoving = true;
                        }
                        movingHeadHeads[i].localRotation = nextHead;
                    }
                }
            }

            _hasPositionedHeads = true;
            _headsParked = (parkHeads || preset == VRVideoRules.LIGHTSHOW_OFF) && !anyHeadMoving;
        }

        private float GetReactionBurst01()
        {
            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            if (_localStrobeSafe ||
                _localBrightnessStep == BRIGHTNESS_STEP_OFF ||
                preset == VRVideoRules.LIGHTSHOW_OFF ||
                IsBlackoutActive() ||
                _reactionBurstTimer <= 0f)
            {
                return 0f;
            }
            return Mathf.Clamp01(_reactionBurstTimer / REACTION_BURST_DURATION);
        }

        private float GetBlinderBurst01()
        {
            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            if (_localStrobeSafe ||
                _localBrightnessStep == BRIGHTNESS_STEP_OFF ||
                preset == VRVideoRules.LIGHTSHOW_OFF ||
                IsBlackoutActive() ||
                _blinderBurstTimer <= 0f)
            {
                return 0f;
            }
            return Mathf.Clamp01(_blinderBurstTimer / BLINDER_BURST_DURATION);
        }

        private float GetBpmBeatBoost(float brightnessMult)
        {
            if (_showBpm <= 0f || IsBlackoutActive() || _localBrightnessStep == BRIGHTNESS_STEP_OFF)
            {
                return 0f;
            }
            float phase = VRVideoRules.ComputeBpmBeatPhase(Networking.GetServerTimeInSeconds(), _showBpm);
            float pulse = Mathf.Exp(-phase * 4.0f);
            float scale = _localStrobeSafe ? 0.08f : 0.28f;
            return pulse * scale * _currentShowIntensity * brightnessMult;
        }

        private Color GetReactionAccentColor()
        {
            int kind = core != null ? core.GetLastReactionKind() : VRVideoRules.REACTION_NONE;
            if (kind == VRVideoRules.REACTION_APPLAUSE) return new Color(1.00f, 0.84f, 0.28f, 1.0f);
            if (kind == VRVideoRules.REACTION_HEART) return new Color(1.00f, 0.25f, 0.58f, 1.0f);
            if (kind == VRVideoRules.REACTION_STAR) return new Color(0.25f, 0.88f, 1.00f, 1.0f);
            if (kind == VRVideoRules.REACTION_FIRE) return new Color(1.00f, 0.45f, 0.12f, 1.0f);
            if (kind == VRVideoRules.REACTION_CHEER) return new Color(0.22f, 0.95f, 0.62f, 1.0f);
            return Color.Lerp(colorA, Color.white, 0.35f);
        }

        private void ApplyAllShaders()
        {
            if (_mpb == null)
            {
                return;
            }

            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            float brightnessMult = GetBrightnessMultiplierForStep(_localBrightnessStep);
            float burst01 = GetReactionBurst01();
            float blinder01 = GetBlinderBurst01();
            float burstBoost = burst01 * 0.35f * brightnessMult;
            float blinderBoost = blinder01 * 0.90f * brightnessMult;
            float bpmBoost = GetBpmBeatBoost(brightnessMult);
            bool offOrBlackout = preset == VRVideoRules.LIGHTSHOW_OFF || _localBrightnessStep == BRIGHTNESS_STEP_OFF || _syncedInstantBlackout;
            float effectiveIntensity = offOrBlackout
                ? 0f
                : Mathf.Clamp(_currentIntensity + burstBoost + blinderBoost + bpmBoost, 0f, 2.0f);
            float modeFloat = (float)preset;
            float strobeSafeFloat = _localStrobeSafe ? 1.0f : 0.0f;
            float clampedSpeed = Mathf.Clamp(baseSpeed * _currentShowSpeed, 0.1f, 4.0f);

            Color effColorA = _currentColorA;
            Color effColorB = _currentColorB;
            if (burst01 > 0f)
            {
                Color accent = GetReactionAccentColor();
                effColorA = Color.Lerp(effColorA, accent, burst01 * 0.55f);
                effColorB = Color.Lerp(effColorB, accent, burst01 * 0.45f);
            }
            if (blinder01 > 0f)
            {
                effColorA = Color.Lerp(effColorA, Color.white, blinder01 * 0.85f);
                effColorB = Color.Lerp(effColorB, Color.white, blinder01 * 0.85f);
            }

            PushClubGroup(beamRenderers, effectiveIntensity * _maskBeams, modeFloat, strobeSafeFloat, clampedSpeed, effColorA, effColorB, true);
            PushClubGroup(laserRenderers, effectiveIntensity * _maskLasers, modeFloat, strobeSafeFloat, clampedSpeed, effColorA, effColorB, false);
            PushClubGroup(ledBarRenderers, effectiveIntensity * _maskLedBars, modeFloat, strobeSafeFloat, clampedSpeed, effColorA, effColorB, false);
            PushClubGroup(dancefloorRenderers, effectiveIntensity * _maskDancefloor, modeFloat, strobeSafeFloat, clampedSpeed, effColorA, effColorB, false);
            ApplyFixtureLensEmission(Time.time);
        }

        private void PushClubGroup(
            Renderer[] renderers,
            float intensity,
            float modeFloat,
            float strobeSafeFloat,
            float speed,
            Color activeColorA,
            Color activeColorB,
            bool useMovingHeadPhases)
        {
            if (renderers == null || renderers.Length == 0)
            {
                return;
            }

            for (int i = 0; i < renderers.Length; i++)
            {
                Renderer r = renderers[i];
                if (r == null) continue;

                float phase = useMovingHeadPhases ? GetFixturePhase(i) : (i * 0.785398f);
                r.GetPropertyBlock(_mpb);
                _mpb.SetFloat(_propClubIntensity, intensity);
                _mpb.SetFloat(_propClubMode, modeFloat);
                _mpb.SetFloat(_propStrobeSafe, strobeSafeFloat);
                _mpb.SetFloat(_propPhaseOffset, phase);
                _mpb.SetColor(_propColorA, activeColorA);
                _mpb.SetColor(_propColorB, activeColorB);
                _mpb.SetFloat(_propSpeed, speed);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void ApplyFixtureLensEmission(float now)
        {
            if (fixtureLensRenderers == null || fixtureLensRenderers.Length == 0 || _mpb == null)
            {
                return;
            }

            int preset = VRVideoRules.ClampLightshowPreset(_syncedPreset);
            float brightnessMult = GetBrightnessMultiplierForStep(_localBrightnessStep);
            float burst01 = GetReactionBurst01();
            float blinder01 = GetBlinderBurst01();
            float burstBoost = burst01 * 0.35f * brightnessMult;
            float blinderBoost = blinder01 * 0.90f * brightnessMult;
            float bpmBoost = GetBpmBeatBoost(brightnessMult);
            float effective = (preset == VRVideoRules.LIGHTSHOW_OFF || _localBrightnessStep == BRIGHTNESS_STEP_OFF || _syncedInstantBlackout)
                ? 0f
                : Mathf.Clamp(_currentIntensity + burstBoost + blinderBoost + bpmBoost, 0f, 2.0f);
            float speed = Mathf.Clamp(baseSpeed * _currentShowSpeed, 0.1f, 4.0f);

            Color effColorA = _currentColorA;
            Color effColorB = _currentColorB;
            if (burst01 > 0f)
            {
                Color accent = GetReactionAccentColor();
                effColorA = Color.Lerp(effColorA, accent, burst01 * 0.55f);
                effColorB = Color.Lerp(effColorB, accent, burst01 * 0.45f);
            }
            if (blinder01 > 0f)
            {
                effColorA = Color.Lerp(effColorA, Color.white, blinder01 * 0.85f);
                effColorB = Color.Lerp(effColorB, Color.white, blinder01 * 0.85f);
            }

            for (int i = 0; i < fixtureLensRenderers.Length; i++)
            {
                Renderer r = fixtureLensRenderers[i];
                if (r == null) continue;

                Color emission = Color.black;
                if (effective > 0.001f)
                {
                    float phase = GetFixturePhase(i);
                    float mix = 0.5f + 0.5f * Mathf.Sin(now * speed * 0.85f + phase);
                    Color tint = Color.Lerp(effColorA, effColorB, mix);
                    float gain = effective * (_localStrobeSafe ? 1.15f : 1.55f);
                    emission = new Color(tint.r * gain, tint.g * gain, tint.b * gain, 1.0f);
                }

                r.GetPropertyBlock(_mpb);
                _mpb.SetColor(_propEmissionColor, emission);
                r.SetPropertyBlock(_mpb);
            }
        }

        private void UpdateStatusLabels()
        {
            if (presetStatusLabel != null)
            {
                presetStatusLabel.text = IsBlackoutActive()
                    ? "Lightshow: BLACKOUT"
                    : ("Lightshow: " + VRVideoRules.GetLightshowPresetLabel(_syncedPreset));
            }

            if (strobeSafeLabel != null)
            {
                strobeSafeLabel.text = _localStrobeSafe ? "Strobe-Safe: ON" : "Strobe-Safe: OFF";
            }

            if (brightnessLabel != null)
            {
                brightnessLabel.text = "Brightness: " + GetBrightnessLabelForStep(_localBrightnessStep);
            }
        }
    }
}
