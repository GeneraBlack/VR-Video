using TMPro;
using UdonSharp;
using UnityEngine;
using VRC.SDK3.Components;

namespace VRVideo
{
    /// <summary>
    /// Zero-code local 3-way HQ / LQ / Off mirror controller (v2.22.0).
    /// Drives either a single VRCMirrorReflection component (swapping defaultMirrorLayers vs
    /// playerOnlyLayers) or optional dual mirrorHqObject/mirrorLqObject GameObjects.
    /// Purely local per player with zero network sync overhead and zero per-frame Update cost.
    /// </summary>
    [AddComponentMenu("VR-Video/UI/VRVideo Mirror Toggle")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoMirrorToggle : UdonSharpBehaviour
    {
        public const int MIRROR_OFF = 0;
        public const int MIRROR_LQ = 1;
        public const int MIRROR_HQ = 2;

        [Header("Mirror Target (Single VRCMirrorReflection or Dual Objects)")]
        [Tooltip("Primary VRCMirrorReflection component toggled between Off, LQ (Player Only), and HQ (Full).")]
        public VRCMirrorReflection mirrorReflection;

        [Tooltip("Optional mirror surface GameObject (defaults to mirrorReflection.gameObject when unassigned).")]
        public GameObject mirrorSurfaceObject;

        [Tooltip("Optional separate HQ Mirror GameObject for dual-mirror setups.")]
        public GameObject mirrorHqObject;

        [Tooltip("Optional separate LQ Mirror GameObject for dual-mirror setups.")]
        public GameObject mirrorLqObject;

        [Header("Reflection Layer Masks")]
        [Tooltip("LayerMask reflected in HQ mode (world + players).")]
        public LayerMask defaultMirrorLayers = -1;

        [Tooltip("LayerMask reflected in LQ mode (VRChat Player=9, PlayerLocal=10, MirrorReflection=18).")]
        public LayerMask playerOnlyLayers = (1 << 9) | (1 << 10) | (1 << 18);

        [Header("Local Defaults & Status Indicators")]
        [Range(0, 2)]
        public int defaultMirrorMode = MIRROR_OFF;

        public TMP_Text statusLabelText;
        public GameObject hqIndicator;
        public GameObject lqIndicator;
        public GameObject offIndicator;

        private int _mirrorMode = MIRROR_OFF;

        private void Start()
        {
            if (mirrorSurfaceObject == null && mirrorReflection != null)
            {
                mirrorSurfaceObject = mirrorReflection.gameObject;
            }
            SetMirrorMode(defaultMirrorMode);
        }

        public override void Interact()
        {
            CycleMirrorMode();
        }

        public void SetMirrorOff()
        {
            SetMirrorMode(MIRROR_OFF);
        }

        public void SetMirrorLq()
        {
            SetMirrorMode(MIRROR_LQ);
        }

        public void SetMirrorHq()
        {
            SetMirrorMode(MIRROR_HQ);
        }

        public void CycleMirrorMode()
        {
            int next = (_mirrorMode + 1) % 3;
            SetMirrorMode(next);
        }

        public void SetMirrorMode(int mode)
        {
            if (mode < MIRROR_OFF) mode = MIRROR_OFF;
            if (mode > MIRROR_HQ) mode = MIRROR_HQ;
            _mirrorMode = mode;
            ApplyMirrorState();
        }

        public int GetMirrorMode()
        {
            return _mirrorMode;
        }

        public string GetMirrorModeLabel()
        {
            if (_mirrorMode == MIRROR_HQ) return "MIRROR: HQ";
            if (_mirrorMode == MIRROR_LQ) return "MIRROR: LQ";
            return "MIRROR: OFF";
        }

        private void ApplyMirrorState()
        {
            bool isHq = _mirrorMode == MIRROR_HQ;
            bool isLq = _mirrorMode == MIRROR_LQ;
            bool isOn = isHq || isLq;

            if (mirrorHqObject != null || mirrorLqObject != null)
            {
                if (mirrorHqObject != null)
                {
                    mirrorHqObject.SetActive(isHq);
                }
                if (mirrorLqObject != null)
                {
                    mirrorLqObject.SetActive(isLq);
                }
            }

            if (mirrorReflection != null)
            {
                if (isHq)
                {
                    mirrorReflection.m_ReflectLayers = defaultMirrorLayers;
                }
                else if (isLq)
                {
                    mirrorReflection.m_ReflectLayers = playerOnlyLayers;
                }
                else
                {
                    mirrorReflection.m_ReflectLayers = 0;
                }

                GameObject surf = mirrorSurfaceObject != null ? mirrorSurfaceObject : mirrorReflection.gameObject;
                if (surf != null && surf != gameObject)
                {
                    surf.SetActive(isOn);
                }
            }
            else if (mirrorSurfaceObject != null && mirrorSurfaceObject != gameObject)
            {
                mirrorSurfaceObject.SetActive(isOn);
            }

            if (hqIndicator != null)
            {
                hqIndicator.SetActive(isHq);
            }
            if (lqIndicator != null)
            {
                lqIndicator.SetActive(isLq);
            }
            if (offIndicator != null)
            {
                offIndicator.SetActive(!isOn);
            }
            if (statusLabelText != null)
            {
                statusLabelText.text = GetMirrorModeLabel();
            }
        }
    }
}
