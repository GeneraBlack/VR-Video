using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

namespace VRVideo
{
    /// <summary>
    /// Multi-screen renderer manager. Routes either the live video texture (UnityVideo
    /// RenderTexture or AVPro proxy Renderer _MainTex) or the automatic audio-only screen
    /// visualizer shader onto any number of world screens via MaterialPropertyBlock.
    /// Single per-frame Update apply path avoids redundant GPU/CPU work.
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoScreenManager : UdonSharpBehaviour
    {
        [Header("Target World Screens")]
        [Tooltip("All display MeshRenderers sharing this player (using VRVideo/ScreenVisualizer shader).")]
        public Renderer[] screenRenderers;

        [Header("Video Texture Sources")]
        [Tooltip("RenderTexture assigned to VRCUnityVideoPlayer.targetTexture.")]
        public RenderTexture unityVideoRenderTexture;

        [Tooltip("Hidden proxy Renderer targeted by VRCAVProVideoPlayer.")]
        public Renderer avProTextureProvider;

        [Tooltip("Fallback idle texture when nothing is playing (optional).")]
        public Texture idleTexture;

        [Header("Audio-Only Visualizer Transitions")]
        public bool enableAudioVisualizer = true;
        public float visualizerFadeSpeed = 4f;
        [Tooltip("Seconds after playback start before engaging AVPro missing-frame fallback (avoids startup flash).")]
        public float avProFirstFrameGraceSeconds = 1.5f;

        private MaterialPropertyBlock _mpb;
        private MaterialPropertyBlock _avProReadMpb;
        private int _activeBackend = VRVideoRules.BACKEND_AVPRO;
        private bool _isPlaying = false;
        private bool _explicitAudioOnly = false;
        private float _playbackStartedAt = 0f;
        private float _targetVisualizerMix = 0f;
        private float _currentVisualizerMix = 0f;
        private float _playbackProgress = 0f;
        private bool _dirty = true;

        private int _propMainTex;
        private int _propIsAvPro;
        private int _propVisualizerMix;
        private int _propIsPlaying;
        private int _propProgress;

        private void Start()
        {
            _mpb = new MaterialPropertyBlock();
            _avProReadMpb = new MaterialPropertyBlock();
            _propMainTex = VRCShader.PropertyToID("_MainTex");
            _propIsAvPro = VRCShader.PropertyToID("_IsAVPro");
            _propVisualizerMix = VRCShader.PropertyToID("_VisualizerMix");
            _propIsPlaying = VRCShader.PropertyToID("_VRV_IsPlaying");
            _propProgress = VRCShader.PropertyToID("_VRV_Progress");
            _dirty = true;
            ApplyToAllScreens();
        }

        public void SetPlaybackVisualState(int backendId, bool isPlaying, bool isAudioOnly, float progressNormalized)
        {
            if (isPlaying && !_isPlaying)
            {
                _playbackStartedAt = Time.time;
            }
            _activeBackend = backendId;
            _isPlaying = isPlaying;
            _explicitAudioOnly = isAudioOnly;
            _playbackProgress = Mathf.Clamp01(progressNormalized);
            _dirty = true;
        }

        public void SetAudioVisualizerEnabled(bool enabled)
        {
            enableAudioVisualizer = enabled;
            _dirty = true;
        }

        public bool IsVisualizerVisible()
        {
            return _currentVisualizerMix > 0.05f;
        }

        private void Update()
        {
            Texture activeTex = ResolveActiveTexture();
            UpdateTargetMix(activeTex);

            bool animatingMix = !Mathf.Approximately(_currentVisualizerMix, _targetVisualizerMix);
            if (animatingMix)
            {
                _currentVisualizerMix = Mathf.MoveTowards(
                    _currentVisualizerMix,
                    _targetVisualizerMix,
                    Time.deltaTime * visualizerFadeSpeed);
                _dirty = true;
            }

            if (_dirty || _isPlaying)
            {
                ApplyToAllScreensWithTexture(activeTex);
                _dirty = false;
            }
        }

        private Texture ResolveActiveTexture()
        {
            if (!_isPlaying)
            {
                return idleTexture;
            }

            if (_activeBackend == VRVideoRules.BACKEND_AVPRO)
            {
                if (avProTextureProvider != null)
                {
                    if (_avProReadMpb != null)
                    {
                        avProTextureProvider.GetPropertyBlock(_avProReadMpb);
                        Texture mpbTex = _avProReadMpb.GetTexture(_propMainTex);
                        if (mpbTex != null)
                        {
                            return mpbTex;
                        }
                    }

                    if (avProTextureProvider.sharedMaterial != null)
                    {
                        Texture avTex = avProTextureProvider.sharedMaterial.GetTexture(_propMainTex);
                        if (avTex != null)
                        {
                            return avTex;
                        }
                    }
                }
            }
            else if (unityVideoRenderTexture != null)
            {
                return unityVideoRenderTexture;
            }

            return idleTexture;
        }

        private void UpdateTargetMix(Texture activeTex)
        {
            if (!enableAudioVisualizer || !_isPlaying)
            {
                _targetVisualizerMix = 0f;
                return;
            }

            if (_explicitAudioOnly)
            {
                _targetVisualizerMix = 1f;
                return;
            }

            // For AVPro streams without an explicit audio extension (e.g. radio), wait past the
            // startup grace window so normal video streams do not briefly flash the visualizer.
            if (_activeBackend == VRVideoRules.BACKEND_AVPRO &&
                (Time.time - _playbackStartedAt) >= avProFirstFrameGraceSeconds)
            {
                if (activeTex == null || activeTex == idleTexture || activeTex.width <= 16 || activeTex.height <= 16)
                {
                    _targetVisualizerMix = 1f;
                    return;
                }
            }

            _targetVisualizerMix = 0f;
        }

        private void ApplyToAllScreens()
        {
            ApplyToAllScreensWithTexture(ResolveActiveTexture());
        }

        private void ApplyToAllScreensWithTexture(Texture activeTex)
        {
            if (screenRenderers == null || _mpb == null)
            {
                return;
            }

            float isAvProFlag = (_isPlaying && _activeBackend == VRVideoRules.BACKEND_AVPRO) ? 1f : 0f;

            for (int i = 0; i < screenRenderers.Length; i++)
            {
                Renderer r = screenRenderers[i];
                if (r == null) continue;

                r.GetPropertyBlock(_mpb);
                if (activeTex != null)
                {
                    _mpb.SetTexture(_propMainTex, activeTex);
                }
                _mpb.SetFloat(_propIsAvPro, isAvProFlag);
                _mpb.SetFloat(_propVisualizerMix, _currentVisualizerMix);
                _mpb.SetFloat(_propIsPlaying, _isPlaying ? 1f : 0f);
                _mpb.SetFloat(_propProgress, _playbackProgress);
                r.SetPropertyBlock(_mpb);
            }
        }
    }
}
