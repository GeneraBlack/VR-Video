using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Lightweight handheld VRCPickup tablet remote controller (v2.0.0).
    /// Subscribes to VRVideoPlayerCore.uiListeners[] to stay synchronized with track title,
    /// playback time, play/pause, volume, mute, spatial audio, 3-state loop, A-B repeat,
    /// and the active Web-Remote Room QR texture. Includes ResetPosition() dock respawn.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoPortableRemote : UdonSharpBehaviour
    {
        [Header("Core References")]
        public VRVideoPlayerCore core;
        public VRVideoAudioLinkBridge audioLinkBridge;
        public VRVideoRemoteClient remoteClient;

        [Header("Pickup & Home Dock")]
        public VRC_Pickup pickup;
        public Transform homeTransform;

        [Header("Tablet UI References")]
        public TextMeshProUGUI titleText;
        public TextMeshProUGUI timeText;
        public TextMeshProUGUI statusText;
        public TextMeshProUGUI playPauseLabel;
        public TextMeshProUGUI muteLabel;
        public TextMeshProUGUI spatialAudioLabel;
        public TextMeshProUGUI loopLabel;
        public TextMeshProUGUI abLoopLabel;
        public TextMeshProUGUI roomLabel;
        public Slider volumeSlider;
        public RawImage roomQrImage;

        private Vector3 _homePos;
        private Quaternion _homeRot;
        private bool _homeCaptured = false;
        private bool _updatingSlider = false;
        private float _nextTimeRefresh = 0f;
        private bool _pushRefreshScheduled = false;

        private void Start()
        {
            CaptureHomeTransform();
            SyncVolumeSlider();
            RefreshUI();
        }

        private void Update()
        {
            if (core == null || Time.time < _nextTimeRefresh)
            {
                return;
            }
            _nextTimeRefresh = Time.time + 0.5f;
            RefreshTimeText();
        }

        // ---- Events Invoked by VRVideoPlayerCore (via uiListeners[]) ----

        public void OnVRVideoStateChanged()
        {
            RefreshUI();
        }

        public void OnVRVideoRoomQrUpdated()
        {
            RefreshRoomAndQr();
        }

        public void OnVRVideoCatalogUpdated()
        {
            RefreshUI();
        }

        // ---- Tablet Button & Slider Callbacks ----

        public void OnPlayPausePressed()
        {
            if (core != null)
            {
                core.TogglePause();
            }
        }

        public void OnNextPressed()
        {
            if (core != null)
            {
                core.PlayNextInQueue();
            }
        }

        public void OnVolumeSliderChanged()
        {
            if (_updatingSlider || audioLinkBridge == null || volumeSlider == null)
            {
                return;
            }
            audioLinkBridge.SetVolume(volumeSlider.value);
            RefreshAudioLabels();
        }

        public void OnMutePressed()
        {
            if (audioLinkBridge != null)
            {
                audioLinkBridge.ToggleMute();
            }
            RefreshAudioLabels();
        }

        public void OnSpatialAudioPressed()
        {
            if (audioLinkBridge != null)
            {
                audioLinkBridge.ToggleSpatialAudio();
            }
            RefreshAudioLabels();
        }

        public void OnCycleLoopModePressed()
        {
            if (core != null)
            {
                core.CycleLoopMode();
            }
        }

        public void OnMarkAbLoopPressed()
        {
            if (core != null)
            {
                core.MarkAbLoopPoint();
            }
        }

        public void ResetPosition()
        {
            CaptureHomeTransform();
            if (pickup != null && pickup.IsHeld)
            {
                pickup.Drop();
            }

            Rigidbody rb = GetComponent<Rigidbody>();
            if (rb != null)
            {
                rb.velocity = Vector3.zero;
                rb.angularVelocity = Vector3.zero;
            }

            if (homeTransform != null)
            {
                transform.position = homeTransform.position;
                transform.rotation = homeTransform.rotation;
            }
            else
            {
                transform.position = _homePos;
                transform.rotation = _homeRot;
            }
        }

        // ---- Internal Refresh Helpers ----

        private void CaptureHomeTransform()
        {
            if (_homeCaptured) return;
            _homeCaptured = true;
            if (homeTransform != null)
            {
                _homePos = homeTransform.position;
                _homeRot = homeTransform.rotation;
            }
            else
            {
                _homePos = transform.position;
                _homeRot = transform.rotation;
            }
        }

        private void SyncVolumeSlider()
        {
            if (volumeSlider == null || audioLinkBridge == null) return;
            _updatingSlider = true;
            volumeSlider.value = audioLinkBridge.volume;
            _updatingSlider = false;
        }

        public void _RefreshStatusDelayed()
        {
            _pushRefreshScheduled = false;
            RefreshUI();
        }

        private void RefreshUI()
        {
            if (core != null)
            {
                if (titleText != null)
                {
                    string t = core.GetActiveTrackTitle();
                    titleText.text = string.IsNullOrEmpty(t) ? "VR-Video Ready" : t;
                }
                if (statusText != null)
                {
                    if (core.IsLobbyShutdownActive())
                    {
                        string lockReason = core.GetLobbyShutdownReason();
                        statusText.text = string.IsNullOrEmpty(lockReason) ? "[LOCKDOWN]" : ("[LOCKDOWN] " + lockReason);
                    }
                    else if (core.IsRecentRoomPushActive())
                    {
                        statusText.text = "[PUSH] " + core.GetRecentRoomPushText();
                        if (!_pushRefreshScheduled)
                        {
                            _pushRefreshScheduled = true;
                            SendCustomEventDelayedSeconds(nameof(_RefreshStatusDelayed), 15.2f);
                        }
                    }
                    else if (core.IsMaintenanceActive())
                    {
                        string mMsg = core.GetMaintenanceMessage();
                        statusText.text = string.IsNullOrEmpty(mMsg) ? "[MAINTENANCE]" : ("[MAINTENANCE] " + mMsg);
                    }
                    else
                    {
                        string st = core.GetStatusMessage();
                        if (core.IsPaused() && st == "Playing") st = "Paused";
                        statusText.text = st;
                    }
                }
                if (playPauseLabel != null)
                {
                    playPauseLabel.text = core.IsPaused() ? "Play" : "Pause";
                }
                if (loopLabel != null)
                {
                    loopLabel.text = "Loop: " + VRVideoRules.GetLoopModeLabel(core.GetLoopMode());
                }
                if (abLoopLabel != null)
                {
                    if (core.HasAbLoop())
                    {
                        abLoopLabel.text = "A-B: " + VRVideoRules.FormatTime(core.GetAbLoopStart()) + "-" + VRVideoRules.FormatTime(core.GetAbLoopEnd());
                    }
                    else if (core.GetAbLoopStart() >= 0f)
                    {
                        abLoopLabel.text = "A: " + VRVideoRules.FormatTime(core.GetAbLoopStart()) + " -> B?";
                    }
                    else
                    {
                        abLoopLabel.text = "A-B: Off";
                    }
                }
            }

            SyncVolumeSlider();
            RefreshTimeText();
            RefreshAudioLabels();
            RefreshRoomAndQr();
        }

        private void RefreshTimeText()
        {
            if (timeText == null || core == null) return;
            float curr = core.GetCurrentTime();
            float dur = core.GetDuration();
            if (core.GetSyncedMediaType() == VRVideoRules.MEDIA_LIVE || float.IsInfinity(dur) || dur <= 0.01f)
            {
                timeText.text = VRVideoRules.FormatTime(curr) + " / LIVE";
            }
            else
            {
                timeText.text = VRVideoRules.FormatTime(curr) + " / " + VRVideoRules.FormatTime(dur);
            }
        }

        private void RefreshAudioLabels()
        {
            if (audioLinkBridge == null) return;
            if (muteLabel != null)
            {
                muteLabel.text = audioLinkBridge.isMuted ? "Unmute" : "Mute";
            }
            if (spatialAudioLabel != null)
            {
                spatialAudioLabel.text = audioLinkBridge.IsSpatialAudio() ? "Audio: 3D" : "Audio: 2D";
            }
        }

        private void RefreshRoomAndQr()
        {
            int room = core != null ? core.GetRemoteRoom() : -1;
            if (roomLabel != null)
            {
                roomLabel.text = room >= 0
                    ? ("Room " + VRVideoRules.FormatRoomNumber(room))
                    : "Room: Off";
            }

            if (roomQrImage != null)
            {
                Texture2D qrTex = (room >= 0 && remoteClient != null)
                    ? remoteClient.GetCurrentRoomQrTexture()
                    : null;
                roomQrImage.texture = qrTex;
                roomQrImage.enabled = (qrTex != null);
            }
        }
    }
}
