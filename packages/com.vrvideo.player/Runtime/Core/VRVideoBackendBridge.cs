using UdonSharp;
using UnityEngine;
using VRC.SDK3.Components.Video;

namespace VRVideo
{
    /// <summary>
    /// Attached alongside a VRCAVProVideoPlayer or VRCUnityVideoPlayer component so
    /// VRChat SDK video callbacks are forwarded to VRVideoPlayerCore with an explicit backend ID.
    /// Source: VRChat SDK3 BaseVRCVideoPlayer events (OnVideoReady/Start/End/Error/Loop/Pause/Play).
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoBackendBridge : UdonSharpBehaviour
    {
        [Tooltip("Parent VRVideoPlayerCore controller.")]
        public VRVideoPlayerCore core;

        [Tooltip("1 = AVPro, 2 = UnityVideo")]
        public int backendId = VRVideoRules.BACKEND_AVPRO;

        public override void OnVideoReady()
        {
            if (core != null) core.HandleBackendReady(backendId);
        }

        public override void OnVideoStart()
        {
            if (core != null) core.HandleBackendStart(backendId);
        }

        public override void OnVideoEnd()
        {
            if (core != null) core.HandleBackendEnd(backendId);
        }

        public override void OnVideoError(VideoError videoError)
        {
            if (core != null) core.HandleBackendError(backendId, videoError);
        }

        public override void OnVideoLoop()
        {
            if (core != null) core.HandleBackendLoop(backendId);
        }

        public override void OnVideoPause()
        {
            if (core != null) core.HandleBackendPause(backendId);
        }

        public override void OnVideoPlay()
        {
            if (core != null) core.HandleBackendPlay(backendId);
        }
    }
}
