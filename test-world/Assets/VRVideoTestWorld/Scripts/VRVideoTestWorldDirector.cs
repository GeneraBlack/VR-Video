using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;
using VRVideo;

namespace VRVideo.TestWorld
{
    /// <summary>
    /// 4-Zone Showcase World Director for VRVideoTestWorld.
    /// Handles local zone-isolated speaker attenuation (Cabin / Cinema / Disco / Expo),
    /// 1-click zone teleporters, 3-state Quest-safe Avatar Mirrors (Off / Low / High),
    /// warm animated hearth firelight flicker, and motorized Cinema velvet curtains.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoTestWorldDirector : UdonSharpBehaviour
    {
        private const int ZONE_CABIN = 0;
        private const int ZONE_CINEMA = 1;
        private const int ZONE_DISCO = 2;
        private const int ZONE_EXPO = 3;

        private const int MIRROR_OFF = 0;
        private const int MIRROR_LOW = 1;
        private const int MIRROR_HIGH = 2;

        [Header("Core Player & Audio Bridge")]
        public VRVideoAudioLinkBridge audioBridge;
        public VRVideoPlayerCore core;

        [Header("Zone Speaker Arrays")]
        public AudioSource[] cabinSpeakers;
        public AudioSource[] cinemaSpeakers;
        public AudioSource[] discoSpeakers;
        public AudioSource[] expoSpeakers;

        [Header("Zone Audio Isolation Bounds & Tuning")]
        [Tooltip("X threshold separating Cozy Cabin from Left Cinema (<-portalCutX) and Right Disco (>+portalCutX).")]
        public float portalCutX = 13.8f;

        [Tooltip("Z threshold separating Cozy Cabin from Rear Creator Expo (<expoCutZ).")]
        public float expoCutZ = -13.9f;

        [Tooltip("Seconds between player position zone checks.")]
        public float zoneCheckInterval = 0.2f;

        [Tooltip("Smooth Lerp speed for zone audio crossfading.")]
        public float zoneFadeSpeed = 4.5f;

        [Tooltip("Residual volume multiplier for inactive zones (0.06 = whisper bleed, 0.0 = silent).")]
        [Range(0f, 0.25f)]
        public float inactiveZoneBleed = 0.06f;

        [Tooltip("Optional UI Text displaying the currently active audio zone.")]
        public Text activeZoneLabel;

        [Header("1-Click Zone Teleport Targets")]
        public Transform teleportCabinTarget;
        public Transform teleportCinemaTarget;
        public Transform teleportDiscoTarget;
        public Transform teleportExpoTarget;

        [Header("Avatar Mirrors (Off -> Low Players -> High Full)")]
        public GameObject cabinMirrorLowObj;
        public GameObject cabinMirrorHighObj;
        public Text cabinMirrorLabel;

        public GameObject discoMirrorLowObj;
        public GameObject discoMirrorHighObj;
        public Text discoMirrorLabel;

        [Tooltip("Initial mirror mode on start: 0=Off, 1=Low (Players), 2=High (Full).")]
        public int initialCabinMirrorState = 0;

        [Tooltip("Initial mirror mode on start: 0=Off, 1=Low (Players), 2=High (Full).")]
        public int initialDiscoMirrorState = 0;

        [Header("Animated Cozy Cabin Hearth Firelight")]
        public Light hearthFireLight;
        public float hearthBaseIntensity = 1.65f;
        public float hearthFlickerAmplitude = 0.35f;
        public Color hearthBaseColor = new Color(1.0f, 0.52f, 0.16f, 1.0f);
        public Color hearthWarmPeakColor = new Color(1.0f, 0.72f, 0.32f, 1.0f);

        [Header("Motorized Cinema Velvet Curtains")]
        public Transform cinemaCurtainLeft;
        public Transform cinemaCurtainRight;
        public float curtainClosedScaleX = 1.0f;
        public float curtainAudioScaleX = 0.14f;
        public float curtainOpenScaleX = 0.12f;
        public float curtainSlideOutX = 0.48f;
        public float curtainMoveSpeed = 1.6f;

        private int _activeZone = ZONE_CABIN;
        private float _nextZoneCheckTime = 0f;
        private float _cabinGain = 1.0f;
        private float _cinemaGain = 0.06f;
        private float _discoGain = 0.06f;
        private float _expoGain = 0.06f;

        private int _cabinMirrorState = MIRROR_OFF;
        private int _discoMirrorState = MIRROR_OFF;

        private bool _curtainsInitialized = false;
        private Vector3 _curtainLeftBaseScale = Vector3.one;
        private Vector3 _curtainRightBaseScale = Vector3.one;
        private Vector3 _curtainLeftBasePos = Vector3.zero;
        private Vector3 _curtainRightBasePos = Vector3.zero;
        private float _currentCurtainScaleX = 1.0f;

        private void Start()
        {
            float bleed = Mathf.Clamp01(inactiveZoneBleed);
            _activeZone = DetectLocalPlayerZone();
            _cabinGain = (_activeZone == ZONE_CABIN) ? 1.0f : bleed;
            _cinemaGain = (_activeZone == ZONE_CINEMA) ? 1.0f : bleed;
            _discoGain = (_activeZone == ZONE_DISCO) ? 1.0f : bleed;
            _expoGain = (_activeZone == ZONE_EXPO) ? 1.0f : bleed;
            UpdateZoneLabel(_activeZone);
            ApplyAllZoneSpeakerVolumes();

            _cabinMirrorState = ClampMirrorState(initialCabinMirrorState);
            _discoMirrorState = ClampMirrorState(initialDiscoMirrorState);
            ApplyMirrorState(cabinMirrorLowObj, cabinMirrorHighObj, cabinMirrorLabel, _cabinMirrorState);
            ApplyMirrorState(discoMirrorLowObj, discoMirrorHighObj, discoMirrorLabel, _discoMirrorState);

            CacheCurtainDefaults();
            _currentCurtainScaleX = GetTargetCurtainScaleX();
            ApplyCurtainTransform(_currentCurtainScaleX);
        }

        private void Update()
        {
            float now = Time.time;
            if (now >= _nextZoneCheckTime)
            {
                float interval = zoneCheckInterval > 0.05f ? zoneCheckInterval : 0.2f;
                _nextZoneCheckTime = now + interval;

                int detectedZone = DetectLocalPlayerZone();
                if (detectedZone != _activeZone)
                {
                    _activeZone = detectedZone;
                    UpdateZoneLabel(_activeZone);
                }
            }

            UpdateZoneGains(Time.deltaTime);
            UpdateHearthFirelight(now);
            UpdateCinemaCurtains(Time.deltaTime);
        }

        private void LateUpdate()
        {
            // Apply after VRVideoAudioLinkBridge.Update() so per-zone speaker attenuation is never overwritten mid-fade.
            ApplyAllZoneSpeakerVolumes();
        }

        // ---- Public 1-Click Teleporters ----

        public void TeleportToCabin()
        {
            TeleportLocalPlayer(teleportCabinTarget, ZONE_CABIN);
        }

        public void TeleportToCinema()
        {
            TeleportLocalPlayer(teleportCinemaTarget, ZONE_CINEMA);
        }

        public void TeleportToDisco()
        {
            TeleportLocalPlayer(teleportDiscoTarget, ZONE_DISCO);
        }

        public void TeleportToExpo()
        {
            TeleportLocalPlayer(teleportExpoTarget, ZONE_EXPO);
        }

        // ---- Public Avatar Mirror Controls ----

        public void CycleCabinMirror()
        {
            _cabinMirrorState = (_cabinMirrorState + 1) % 3;
            ApplyMirrorState(cabinMirrorLowObj, cabinMirrorHighObj, cabinMirrorLabel, _cabinMirrorState);
        }

        public void CycleDiscoMirror()
        {
            _discoMirrorState = (_discoMirrorState + 1) % 3;
            ApplyMirrorState(discoMirrorLowObj, discoMirrorHighObj, discoMirrorLabel, _discoMirrorState);
        }

        public void SetCabinMirrorState(int state)
        {
            _cabinMirrorState = ClampMirrorState(state);
            ApplyMirrorState(cabinMirrorLowObj, cabinMirrorHighObj, cabinMirrorLabel, _cabinMirrorState);
        }

        public void SetDiscoMirrorState(int state)
        {
            _discoMirrorState = ClampMirrorState(state);
            ApplyMirrorState(discoMirrorLowObj, discoMirrorHighObj, discoMirrorLabel, _discoMirrorState);
        }

        public int GetActiveZone()
        {
            return _activeZone;
        }

        public int GetCabinMirrorState()
        {
            return _cabinMirrorState;
        }

        public int GetDiscoMirrorState()
        {
            return _discoMirrorState;
        }

        // ---- Internal Helpers ----

        private int DetectLocalPlayerZone()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (localPlayer == null || !Utilities.IsValid(localPlayer))
            {
                return ZONE_CABIN;
            }

            Vector3 pos = localPlayer.GetPosition();
            if (pos.x < -portalCutX)
            {
                return ZONE_CINEMA;
            }
            if (pos.x > portalCutX)
            {
                return ZONE_DISCO;
            }
            if (pos.z < expoCutZ)
            {
                return ZONE_EXPO;
            }
            return ZONE_CABIN;
        }

        private void UpdateZoneGains(float dt)
        {
            float bleed = Mathf.Clamp01(inactiveZoneBleed);
            float tCabin = (_activeZone == ZONE_CABIN) ? 1.0f : bleed;
            float tCinema = (_activeZone == ZONE_CINEMA) ? 1.0f : bleed;
            float tDisco = (_activeZone == ZONE_DISCO) ? 1.0f : bleed;
            float tExpo = (_activeZone == ZONE_EXPO) ? 1.0f : bleed;

            float speed = zoneFadeSpeed > 0.1f ? zoneFadeSpeed : 4.5f;
            float lerpFactor = Mathf.Clamp01(dt * speed);

            _cabinGain = Mathf.Lerp(_cabinGain, tCabin, lerpFactor);
            _cinemaGain = Mathf.Lerp(_cinemaGain, tCinema, lerpFactor);
            _discoGain = Mathf.Lerp(_discoGain, tDisco, lerpFactor);
            _expoGain = Mathf.Lerp(_expoGain, tExpo, lerpFactor);
        }

        private void ApplyAllZoneSpeakerVolumes()
        {
            bool muted = false;
            float baseVol = 0.7f;

            if (audioBridge != null)
            {
                muted = audioBridge.IsLocalAudioMuted();
                baseVol = muted
                    ? 0.0f
                    : Mathf.Clamp01(audioBridge.volume * audioBridge.GetZoneVolumeMultiplier() * audioBridge.GetCurrentFadeGain());
            }

            ApplyZoneSpeakers(cabinSpeakers, baseVol * _cabinGain, muted);
            ApplyZoneSpeakers(cinemaSpeakers, baseVol * _cinemaGain, muted);
            ApplyZoneSpeakers(discoSpeakers, baseVol * _discoGain, muted);
            ApplyZoneSpeakers(expoSpeakers, baseVol * _expoGain, muted);
        }

        private static void ApplyZoneSpeakers(AudioSource[] speakers, float targetVolume, bool muted)
        {
            if (speakers == null)
            {
                return;
            }

            float clamped = Mathf.Clamp01(targetVolume);
            for (int i = 0; i < speakers.Length; i++)
            {
                AudioSource src = speakers[i];
                if (src == null)
                {
                    continue;
                }

                if (Mathf.Abs(src.volume - clamped) > 0.0005f)
                {
                    src.volume = clamped;
                }
                if (src.mute != muted)
                {
                    src.mute = muted;
                }
            }
        }

        private void UpdateZoneLabel(int zoneId)
        {
            if (activeZoneLabel == null)
            {
                return;
            }

            if (zoneId == ZONE_CINEMA)
            {
                activeZoneLabel.text = "Audio Focus: Private Cinema";
            }
            else if (zoneId == ZONE_DISCO)
            {
                activeZoneLabel.text = "Audio Focus: EDM Superclub";
            }
            else if (zoneId == ZONE_EXPO)
            {
                activeZoneLabel.text = "Audio Focus: Creator Expo";
            }
            else
            {
                activeZoneLabel.text = "Audio Focus: Cozy Cabin";
            }
        }

        private void TeleportLocalPlayer(Transform target, int zoneId)
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (localPlayer == null || !Utilities.IsValid(localPlayer) || target == null)
            {
                return;
            }

            localPlayer.TeleportTo(target.position, target.rotation);
            _activeZone = zoneId;
            _nextZoneCheckTime = Time.time + 0.05f;
            UpdateZoneLabel(zoneId);
        }

        private static int ClampMirrorState(int state)
        {
            if (state < MIRROR_OFF) return MIRROR_OFF;
            if (state > MIRROR_HIGH) return MIRROR_HIGH;
            return state;
        }

        private static void ApplyMirrorState(GameObject lowObj, GameObject highObj, Text label, int state)
        {
            bool showLow = state == MIRROR_LOW;
            bool showHigh = state == MIRROR_HIGH;

            if (lowObj != null && lowObj.activeSelf != showLow)
            {
                lowObj.SetActive(showLow);
            }
            if (highObj != null && highObj.activeSelf != showHigh)
            {
                highObj.SetActive(showHigh);
            }

            if (label != null)
            {
                if (state == MIRROR_LOW)
                {
                    label.text = "Mirror: Low (Players)";
                }
                else if (state == MIRROR_HIGH)
                {
                    label.text = "Mirror: High (Full)";
                }
                else
                {
                    label.text = "Mirror: Off";
                }
            }
        }

        private void UpdateHearthFirelight(float now)
        {
            if (hearthFireLight == null)
            {
                return;
            }

            float waveA = Mathf.Sin(now * 5.73f);
            float waveB = Mathf.Sin(now * 9.41f + 1.37f);
            float waveC = Mathf.Cos(now * 14.83f - 0.65f);
            float flicker = waveA * 0.50f + waveB * 0.32f + waveC * 0.18f;

            float intensity = hearthBaseIntensity + flicker * hearthFlickerAmplitude;
            hearthFireLight.intensity = intensity > 0.1f ? intensity : 0.1f;

            float warmthT = Mathf.Clamp01(0.5f + 0.5f * flicker);
            hearthFireLight.color = Color.Lerp(hearthBaseColor, hearthWarmPeakColor, warmthT);
        }

        private void CacheCurtainDefaults()
        {
            if (_curtainsInitialized)
            {
                return;
            }

            if (cinemaCurtainLeft != null)
            {
                _curtainLeftBaseScale = cinemaCurtainLeft.localScale;
                _curtainLeftBasePos = cinemaCurtainLeft.localPosition;
            }
            if (cinemaCurtainRight != null)
            {
                _curtainRightBaseScale = cinemaCurtainRight.localScale;
                _curtainRightBasePos = cinemaCurtainRight.localPosition;
            }
            _curtainsInitialized = true;
        }

        private float GetTargetCurtainScaleX()
        {
            if (core != null && core.IsPlaying())
            {
                if (core.GetActiveMediaType() == VRVideoRules.MEDIA_AUDIO)
                {
                    return curtainAudioScaleX;
                }
                return curtainOpenScaleX;
            }
            return curtainClosedScaleX;
        }

        private void UpdateCinemaCurtains(float dt)
        {
            if (cinemaCurtainLeft == null && cinemaCurtainRight == null)
            {
                return;
            }

            CacheCurtainDefaults();
            float targetScaleX = GetTargetCurtainScaleX();
            if (Mathf.Abs(_currentCurtainScaleX - targetScaleX) <= 0.0005f)
            {
                return;
            }

            float speed = curtainMoveSpeed > 0.1f ? curtainMoveSpeed : 1.6f;
            _currentCurtainScaleX = Mathf.MoveTowards(_currentCurtainScaleX, targetScaleX, dt * speed);
            ApplyCurtainTransform(_currentCurtainScaleX);
        }

        private void ApplyCurtainTransform(float scaleFactorX)
        {
            float span = curtainClosedScaleX - curtainOpenScaleX;
            float openT = Mathf.Abs(span) > 0.0001f
                ? Mathf.Clamp01((curtainClosedScaleX - scaleFactorX) / span)
                : 0.0f;
            float slideOffset = curtainSlideOutX * openT;

            if (cinemaCurtainLeft != null)
            {
                Vector3 ls = _curtainLeftBaseScale;
                ls.x = _curtainLeftBaseScale.x * scaleFactorX;
                cinemaCurtainLeft.localScale = ls;

                Vector3 lp = _curtainLeftBasePos;
                lp.x = _curtainLeftBasePos.x - slideOffset;
                cinemaCurtainLeft.localPosition = lp;
            }

            if (cinemaCurtainRight != null)
            {
                Vector3 rs = _curtainRightBaseScale;
                rs.x = _curtainRightBaseScale.x * scaleFactorX;
                cinemaCurtainRight.localScale = rs;

                Vector3 rp = _curtainRightBasePos;
                rp.x = _curtainRightBasePos.x + slideOffset;
                cinemaCurtainRight.localPosition = rp;
            }
        }
    }
}
