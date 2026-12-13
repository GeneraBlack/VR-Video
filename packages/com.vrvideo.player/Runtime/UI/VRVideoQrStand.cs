using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;

namespace VRVideo
{
    /// <summary>
    /// Lightweight local Tabletop QR Stand UI listener (v2.3.0).
    /// Subscribes via VRVideoPlayerCore.uiListeners[] with zero network overhead,
    /// reusing the active Room QR texture already fetched by VRVideoRemoteClient.
    /// Displays active Room number (ROOM 01..512), short portal URL, and In-World PIN
    /// (only when VRVideoPlayerCore.IsWorldPinEnabled() is true).
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoQrStand : UdonSharpBehaviour
    {
        [Header("Core References")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;

        [Header("Tabletop QR Stand UI")]
        public RawImage qrImage;
        public TextMeshProUGUI roomLabel;
        public TextMeshProUGUI urlLabel;
        public TextMeshProUGUI pinLabel;

        private void Start()
        {
            RefreshStand();
        }

        // ---- Events Invoked by VRVideoPlayerCore (via uiListeners[]) ----

        public void OnVRVideoStateChanged()
        {
            RefreshStand();
        }

        public void OnVRVideoRoomQrUpdated()
        {
            RefreshStand();
        }

        public void OnVRVideoCatalogUpdated()
        {
            RefreshStand();
        }

        private void RefreshStand()
        {
            int room = core != null ? core.GetRemoteRoom() : -1;

            if (roomLabel != null)
            {
                roomLabel.text = room >= 0
                    ? ("ROOM " + VRVideoRules.FormatRoomNumber(room))
                    : "ROOM: OFF";
            }

            if (urlLabel != null)
            {
                if (room >= 0)
                {
                    string urlDisp = remoteClient != null ? remoteClient.GetRoomPortalUrlDisplay(room) : "";
                    urlLabel.text = !string.IsNullOrEmpty(urlDisp)
                        ? urlDisp
                        : ("Room " + VRVideoRules.FormatRoomNumber(room) + " Active");
                }
                else
                {
                    urlLabel.text = "Select Room 1-512";
                }
            }

            if (pinLabel != null)
            {
                if (core != null && core.IsWorldPinEnabled())
                {
                    pinLabel.text = "PIN: " + core.GetWorldPinDisplay();
                }
                else if (room >= 0)
                {
                    pinLabel.text = "Scan QR to Control";
                }
                else
                {
                    pinLabel.text = "Web Remote Standby";
                }
            }

            if (qrImage != null)
            {
                Texture2D qrTex = (room >= 0 && remoteClient != null)
                    ? remoteClient.GetCurrentRoomQrTexture()
                    : null;
                qrImage.texture = qrTex;
                qrImage.enabled = (qrTex != null);
            }
        }
    }
}
