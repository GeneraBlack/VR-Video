using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Standalone audio spectrum driver for the VRVideo/ScreenVisualizer shader.
    /// Runs only when the audio-only screen visualizer is visible (zero overhead during
    /// normal video playback) and automatically rate-limits on Quest/Android/iOS.
    /// Uses VRChat SDK3 _Udon-prefixed global shader properties via VRCShader.
    /// Source: https://creators.vrchat.com/worlds/udon/vrc-graphics/vrcshader/
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoVisualizerDriver : UdonSharpBehaviour
    {
        [Header("Connected Subsystems")]
        public VRVideoAudioLinkBridge audioLinkBridge;
        public VRVideoScreenManager screenManager;

        [Header("Standalone Fallback Tuning")]
        [Tooltip("Multiplier applied to raw AudioSource.GetSpectrumData magnitudes.")]
        public float spectrumGain = 6.0f;
        public float attackSpeed = 28.0f;
        public float decaySpeed = 8.0f;

        [Tooltip("Sample update interval on PC (seconds).")]
        public float pcUpdateInterval = 0.016f;

        [Tooltip("Sample update interval on Quest/Android/iOS (seconds) for thermal safety.")]
        public float mobileUpdateInterval = 0.033f;

        private float[] _rawFft;
        private float[] _bars;
        private float[] _bands4;
        private float _nextSampleTime;

        private int _propSpectrum;
        private int _propBands;
        private int _propHasLocalAudio;

        private void Start()
        {
            _rawFft = new float[VRVideoSpectrumMath.FFT_SIZE];
            _bars = new float[VRVideoSpectrumMath.BAR_COUNT];
            _bands4 = new float[4];

            // VRChat SDK3 requires the "_Udon" prefix for VRCShader.SetGlobal* properties
            _propSpectrum = VRCShader.PropertyToID("_UdonVRVSpectrum");
            _propBands = VRCShader.PropertyToID("_UdonVRVBands");
            _propHasLocalAudio = VRCShader.PropertyToID("_UdonVRVHasLocalAudio");

            PushToShader(0f);
        }

        private void Update()
        {
            bool visActive = screenManager != null && screenManager.IsVisualizerVisible();
            if (!visActive)
            {
                return;
            }

            float interval = GetPlatformSampleInterval();
            if (Time.time < _nextSampleTime)
            {
                return;
            }
            _nextSampleTime = Time.time + interval;

            AudioSource src = audioLinkBridge != null ? audioLinkBridge.GetActiveAudioSource() : null;
            if (src == null || !src.isPlaying)
            {
                // Smoothly decay bars to zero when paused/silent
                for (int i = 0; i < _rawFft.Length; i++) _rawFft[i] = 0f;
                VRVideoSpectrumMath.ProcessSpectrum(_rawFft, _bars, _bands4, interval, spectrumGain, attackSpeed, decaySpeed);
                PushToShader(0f);
                return;
            }

            src.GetSpectrumData(_rawFft, 0, FFTWindow.BlackmanHarris);
            VRVideoSpectrumMath.ProcessSpectrum(_rawFft, _bars, _bands4, interval, spectrumGain, attackSpeed, decaySpeed);
            PushToShader(1f);
        }

        private float GetPlatformSampleInterval()
        {
#if UNITY_ANDROID || UNITY_IOS
            return mobileUpdateInterval < 0.02f ? 0.033f : mobileUpdateInterval;
#else
            return pcUpdateInterval < 0.008f ? 0.016f : pcUpdateInterval;
#endif
        }

        private void PushToShader(float hasLocalAudio)
        {
            VRCShader.SetGlobalFloatArray(_propSpectrum, _bars);
            VRCShader.SetGlobalVector(_propBands, new Vector4(_bands4[0], _bands4[1], _bands4[2], _bands4[3]));
            VRCShader.SetGlobalFloat(_propHasLocalAudio, hasLocalAudio);
        }
    }
}
