using UdonSharp;
using UnityEngine;

namespace VRVideo
{
    /// <summary>
    /// Multi-screen renderer manager. Routes either the live video texture (UnityVideo
    /// RenderTexture or AVPro proxy Renderer _MainTex) or the automatic audio-only screen
    /// visualizer shader onto any number of world screens via MaterialPropertyBlock.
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

        private MaterialPropertyBlock _mpb;
        private MaterialPropertyBlock _avProReadMpb;
        private int _activeBackend = VRVideoRules.BACKEND_AVPRO;
        private bool _isPlaying = false;
        private bool _explicitAudioOnly = false;
        private float _targetVisualizerMix = 0f;
        private float _currentVisualizerMix = 0f;
        private float _playbackProgress = 0f;

        private int _propMainTex;
        private int _propIsAvPro;
        private int _propVisualizerMix;
        private int _propIsPlaying;
        private int _propProgress;

        private void Start()
        {
            _mpb = new MaterialPropertyBlock();
            _avProReadMpb = new MaterialPropertyBlock();
            _propMainTex = Shader.PropertyToID("_MainTex");
            _propIsAvPro = Shader.PropertyToID("_IsAVPro");
            _propVisualizerMix = Shader.PropertyToID("_VisualizerMix");
            _propIsPlaying = Shader.PropertyToID("_VRV_IsPlaying");
            _propProgress = Shader.PropertyToID("_VRV_Progress");
            ApplyToAllScreens();
        }

        public void SetPlaybackVisualState(int backendId, bool isPlaying, bool isAudioOnly, float progressNormalized)
        {
            _activeBackend = backendId;
            _isPlaying = isPlaying;
            _explicitAudioOnly = isAudioOnly;
            _playbackProgress = Mathf.Clamp01(progressNormalized);
            UpdateTargetMix();
            ApplyToAllScreens();
        }

        public void SetAudioVisualizerEnabled(bool enabled)
        {
            enableAudioVisualizer = enabled;
            UpdateTargetMix();
        }

        public bool IsVisualizerVisible()
        {
            return _currentVisualizerMix > 0.05f;
        }

        private void Update()
        {
            UpdateTargetMix();

            if (!Mathf.Approximately(_currentVisualizerMix, _targetVisualizerMix))
            {
                _currentVisualizerMix = Mathf.MoveTowards(
                    _currentVisualizerMix,
                    _targetVisualizerMix,
                    Time.deltaTime * visualizerFadeSpeed);
            }

            ApplyToAllScreens();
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
                    // Check MaterialPropertyBlock first (AVPro ApplyToMesh), then sharedMaterial (no material cloning)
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

        private void UpdateTargetMix()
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

            // Runtime safety fallback: if an audio-only radio/MP3 stream has no video frames
            // (tiny/null texture), engage the screen visualizer automatically instead of black.
            Texture tex = ResolveActiveTexture();
            if (tex == null || tex == idleTexture || tex.width <= 16 || tex.height <= 16)
            {
                _targetVisualizerMix = 1f;
            }
            else
            {
                _targetVisualizerMix = 0f;
            }
        }

        private void ApplyToAllScreens()
        {
            if (screenRenderers == null || _mpb == null)
            {
                return;
            }

            Texture activeTex = ResolveActiveTexture();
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
