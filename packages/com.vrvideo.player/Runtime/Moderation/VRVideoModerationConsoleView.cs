using TMPro;
using UdonSharp;
using UnityEngine;

namespace VRVideo
{
    /// <summary>
    /// Event-driven, zero-Update UI view binder for VR-Video moderation consoles
    /// (VRVideo_ModConsole_CheckInDesk, VRVideo_ModConsole_ControlBooth, Mod_PortableClipboard).
    /// Updated exclusively by VRVideoModerationManager.RefreshAllViews().
    /// </summary>
    [AddComponentMenu("VR-Video/Moderation/VRVideo Moderation Console View")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoModerationConsoleView : UdonSharpBehaviour
    {
        [Tooltip("Header readout displaying local authority role, room counts, and notices.")]
        public TMP_Text headerStatusText;

        [Tooltip("Optional multi-line summary text showing the current paginated player list.")]
        public TMP_Text playerListText;

        [Tooltip("Optional 6 per-row TMP_Text labels for interactive player rows (0..5).")]
        public TMP_Text[] rowLabels;

        [Tooltip("Optional 6 per-row Renderers tinted via MaterialPropertyBlock to highlight the selected player.")]
        public Renderer[] rowHighlightRenderers;

        [Tooltip("Optional TMP_Text showing masked Staff PIN entry digits or PIN feedback.")]
        public TMP_Text pinDisplayText;

        [Tooltip("Optional TMP_Text displaying active moderation mode summary and broadcast preview.")]
        public TMP_Text modeSummaryText;

        [Tooltip("Root GameObject containing staff-only moderation controls (hidden locally for non-staff guests).")]
        public GameObject staffOnlyControlsRoot;

        [Tooltip("Optional root GameObject containing the guest-accessible 4-digit Staff PIN unlock pad.")]
        public GameObject guestPinPanelRoot;

        [Tooltip("If true, hides guestPinPanelRoot once the local player is verified Staff (prevents overlay collisions on shared tabletop layouts).")]
        public bool hideGuestPinWhenStaff = false;

        [Header("Status LED Indicators (ON)")]
        public GameObject spawnProtIndOn;
        public GameObject boothLockIndOn;
        public GameObject pensLockIndOn;
        public GameObject pickupsLockIndOn;
        public GameObject duckIndOn;
        public GameObject panicIndOn;

        [Header("Optional Status LED Indicators (OFF)")]
        public GameObject spawnProtIndOff;
        public GameObject boothLockIndOff;
        public GameObject pensLockIndOff;
        public GameObject pickupsLockIndOff;
        public GameObject duckIndOff;
        public GameObject panicIndOff;

        private MaterialPropertyBlock _mpb;

        /// <summary>
        /// Refreshes all text readouts, visibility gates, selection highlights, and status LEDs.
        /// Called by VRVideoModerationManager whenever permissions or moderation states change.
        /// </summary>
        public void ApplyViewState(
            bool isLocalStaff,
            bool isLocalLeadStaff,
            bool boothLocked,
            bool spawnProtectionOn,
            bool pensLocked,
            bool pickupsLocked,
            bool crowdDuckingOn,
            bool panicLockdownOn,
            bool allowGuestPin,
            string headerText,
            string listSummaryText,
            string[] pageRowTexts,
            int selectedRowIndex,
            string pinText,
            string modeSummary)
        {
            if (staffOnlyControlsRoot != null)
            {
                staffOnlyControlsRoot.SetActive(isLocalStaff);
            }

            if (guestPinPanelRoot != null)
            {
                bool showPinPanel = (isLocalLeadStaff && !hideGuestPinWhenStaff) ||
                                    (allowGuestPin && (!isLocalStaff || !hideGuestPinWhenStaff));
                guestPinPanelRoot.SetActive(showPinPanel);
            }

            if (headerStatusText != null)
            {
                headerStatusText.text = headerText != null ? headerText : string.Empty;
            }

            if (playerListText != null)
            {
                playerListText.text = listSummaryText != null ? listSummaryText : string.Empty;
            }

            if (rowLabels != null)
            {
                for (int i = 0; i < rowLabels.Length; i++)
                {
                    if (rowLabels[i] == null)
                    {
                        continue;
                    }

                    if (pageRowTexts != null && i < pageRowTexts.Length && pageRowTexts[i] != null)
                    {
                        rowLabels[i].text = pageRowTexts[i];
                    }
                    else
                    {
                        rowLabels[i].text = "-";
                    }
                }
            }

            if (rowHighlightRenderers != null && rowHighlightRenderers.Length > 0)
            {
                if (_mpb == null)
                {
                    _mpb = new MaterialPropertyBlock();
                }

                Color selectedColor = new Color(0.14f, 0.86f, 0.96f, 1.0f);
                Color idleColor = new Color(0.18f, 0.21f, 0.26f, 1.0f);

                for (int i = 0; i < rowHighlightRenderers.Length; i++)
                {
                    Renderer rend = rowHighlightRenderers[i];
                    if (rend == null)
                    {
                        continue;
                    }

                    bool isSelected = isLocalStaff && (i == selectedRowIndex);
                    Color c = isSelected ? selectedColor : idleColor;
                    rend.GetPropertyBlock(_mpb);
                    _mpb.SetColor("_Color", c);
                    _mpb.SetColor("_EmissionColor", c * (isSelected ? 1.25f : 0.08f));
                    rend.SetPropertyBlock(_mpb);
                }
            }

            if (pinDisplayText != null)
            {
                pinDisplayText.text = pinText != null ? pinText : string.Empty;
            }

            if (modeSummaryText != null)
            {
                modeSummaryText.text = modeSummary != null ? modeSummary : string.Empty;
            }

            SetIndicatorPair(spawnProtIndOn, spawnProtIndOff, spawnProtectionOn);
            SetIndicatorPair(boothLockIndOn, boothLockIndOff, boothLocked);
            SetIndicatorPair(pensLockIndOn, pensLockIndOff, pensLocked);
            SetIndicatorPair(pickupsLockIndOn, pickupsLockIndOff, pickupsLocked);
            SetIndicatorPair(duckIndOn, duckIndOff, crowdDuckingOn);
            SetIndicatorPair(panicIndOn, panicIndOff, panicLockdownOn);
        }

        private void SetIndicatorPair(GameObject onObj, GameObject offObj, bool isOn)
        {
            if (onObj != null)
            {
                onObj.SetActive(isOn);
            }

            if (offObj != null)
            {
                offObj.SetActive(!isOn);
            }
        }
    }
}
