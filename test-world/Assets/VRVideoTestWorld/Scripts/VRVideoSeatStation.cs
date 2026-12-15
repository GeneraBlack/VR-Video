using UdonSharp;
using UnityEngine;
using VRC.SDK3.Components;
using VRC.SDKBase;

namespace VRVideo.TestWorld
{
    /// <summary>
    /// Lightweight Quest-safe seat station trigger for Cozy Cabin armchairs,
    /// Cinema VIP recliners, and Disco Barstools / VIP lounges.
    /// Calls VRCStation.UseStation(Networking.LocalPlayer) on Interact.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoSeatStation : UdonSharpBehaviour
    {
        [Tooltip("Sibling or target VRCStation. Auto-resolves from this GameObject if left unassigned.")]
        public VRC.SDK3.Components.VRCStation targetStation;

        [Tooltip("Interaction hover prompt displayed to players.")]
        public string seatInteractionText = "Sit Down";

        private void Start()
        {
            if (targetStation == null)
            {
                targetStation = GetComponent<VRC.SDK3.Components.VRCStation>();
            }

            InteractionText = string.IsNullOrEmpty(seatInteractionText)
                ? "Sit Down"
                : seatInteractionText;
        }

        public override void Interact()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (localPlayer == null || !Utilities.IsValid(localPlayer))
            {
                return;
            }

            if (targetStation == null)
            {
                targetStation = GetComponent<VRC.SDK3.Components.VRCStation>();
            }

            if (targetStation != null)
            {
                targetStation.UseStation(localPlayer);
            }
            else
            {
                localPlayer.UseAttachedStation();
            }
        }
    }
}
