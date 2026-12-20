using UdonSharp;
using UnityEngine;

namespace VRVideo
{
    /// <summary>
    /// Quest-safe, zero-Update tactile button proxy forwarding clicks to VRVideoModerationManager.
    /// Action codes match VRVideoModerationManager.ACTION_* constants.
    /// </summary>
    [AddComponentMenu("VR-Video/Moderation/VRVideo Moderation Action Button")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoModerationActionButton : UdonSharpBehaviour
    {
        [Tooltip("Target VRVideoModerationManager handling this button action.")]
        public VRVideoModerationManager manager;

        [Tooltip("Action code constant from VRVideoModerationManager (ACTION_*).")]
        public int actionCode;

        [Tooltip("Optional integer argument (e.g., row index 0..5 or PIN digit 0..9 / slot 0..3).")]
        public int actionArg;

        [Tooltip("Tooltip shown when aiming at this button in VRChat / ClientSim.")]
        public string promptText = "Mod Action";

        private void Start()
        {
            InteractionText = string.IsNullOrEmpty(promptText) ? "Mod Action" : promptText;
        }

        public override void Interact()
        {
            if (manager != null)
            {
                manager.HandleButtonAction(actionCode, actionArg);
            }
        }

        /// <summary>
        /// Entry point invoked by World-Space VRCUiShape Canvas Buttons so VRChat renders
        /// its native hand pointer guide line and hover highlight on moderation controls.
        /// </summary>
        public void OnUiButtonClicked()
        {
            Interact();
        }
    }
}
