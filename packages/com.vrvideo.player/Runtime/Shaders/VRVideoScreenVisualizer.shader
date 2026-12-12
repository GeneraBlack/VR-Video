Shader "VRVideo/ScreenVisualizer"
{
    Properties
    {
        [Header(Video Surface)]
        _MainTex ("Video Texture", 2D) = "black" {}
        _IdleColor ("Idle Screen Color", Color) = (0.04, 0.05, 0.08, 1)
        _Brightness ("Screen Brightness", Range(0, 2)) = 1.0
        [Toggle] _IsAVPro ("AVPro Active (Auto Flip & Gamma)", Float) = 0
        [Toggle] _AVProGammaFix ("Apply AVPro sRGB Fix", Float) = 1

        [Header(Audio Only Screen Visualizer)]
        _VisualizerMix ("Visualizer Mix (Auto Driven)", Range(0, 1)) = 0
        [Enum(Spectrum Bars,0,Radial Pulse,1,Ambient Wave,2)] _VisualizerMode ("Visualizer Style", Float) = 0
        _PrimaryColor ("Primary Accent Color", Color) = (0.12, 0.78, 1.0, 1)
        _SecondaryColor ("Secondary Accent Color", Color) = (0.85, 0.22, 0.96, 1)
        _BackgroundColor ("Visualizer Background", Color) = (0.03, 0.04, 0.08, 1)
        _GlowIntensity ("Glow Intensity", Range(0.2, 2.5)) = 1.15
        [Toggle] _UseAudioLinkTheme ("Use AudioLink Theme Colors", Float) = 1
        _VRV_IsPlaying ("Playback Active", Float) = 0
        _VRV_Progress ("Playback Progress", Range(0, 1)) = 0
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        LOD 100
        Cull Back
        ZWrite On

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_instancing

            #include "UnityCG.cginc"

            struct appdata
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            sampler2D _MainTex;
            float4 _MainTex_ST;
            fixed4 _IdleColor;
            float _Brightness;
            float _IsAVPro;
            float _AVProGammaFix;

            float _VisualizerMix;
            float _VisualizerMode;
            fixed4 _PrimaryColor;
            fixed4 _SecondaryColor;
            fixed4 _BackgroundColor;
            float _GlowIntensity;
            float _UseAudioLinkTheme;
            float _VRV_IsPlaying;
            float _VRV_Progress;

            // Global AudioLink texture (0.3.x & 1.x standard layout — zero hard package include required)
            // Verified against AudioLink.cginc: ALPASS_AUDIOLINK (y=0..3), ALPASS_DFT (y=4..5), ALPASS_THEME_COLOR0..1 (y=23)
            sampler2D _AudioTexture;
            float4 _AudioTexture_TexelSize;

            // Standalone VRChat Udon global fallback properties (prefixed strictly with _Udon per VRCShader rules)
            float _UdonVRVSpectrum[32];
            float4 _UdonVRVBands;
            float _UdonVRVHasLocalAudio;

            v2f vert(appdata v)
            {
                v2f o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.vertex = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                return o;
            }

            bool HasAudioLink()
            {
                return _AudioTexture_TexelSize.z >= 16.0;
            }

            float4 SampleAudioLinkPixel(float2 coord)
            {
                float2 uv = (coord + 0.5) * _AudioTexture_TexelSize.xy;
                return tex2Dlod(_AudioTexture, float4(uv, 0.0, 0.0));
            }

            float4 GetFourBands()
            {
                if (HasAudioLink())
                {
                    float b = SampleAudioLinkPixel(float2(0.0, 0.0)).r;
                    float lm = SampleAudioLinkPixel(float2(0.0, 1.0)).r;
                    float hm = SampleAudioLinkPixel(float2(0.0, 2.0)).r;
                    float tr = SampleAudioLinkPixel(float2(0.0, 3.0)).r;
                    return saturate(float4(b, lm, hm, tr));
                }
                if (_UdonVRVHasLocalAudio > 0.5)
                {
                    return saturate(_UdonVRVBands);
                }
                // Gentle animated breathing fallback if audio analysis is unavailable on a platform
                float t = _Time.y;
                return float4(
                    0.18 + 0.10 * sin(t * 2.1),
                    0.15 + 0.08 * sin(t * 3.1 + 1.0),
                    0.12 + 0.07 * sin(t * 4.3 + 2.0),
                    0.10 + 0.06 * sin(t * 5.7 + 3.0)
                ) * _VRV_IsPlaying;
            }

            float GetSpectrumBin(float norm01)
            {
                float x = saturate(norm01);
                if (HasAudioLink())
                {
                    // ALPASS_DFT lives on rows y=4 (bins 0..127) and y=5 (bins 128..255)
                    float idx = x * 110.0;
                    float row = 4.0 + floor(idx / 128.0);
                    float col = fmod(idx, 128.0);
                    return saturate(SampleAudioLinkPixel(float2(col, row)).r * 1.35);
                }
                if (_UdonVRVHasLocalAudio > 0.5)
                {
                    int bin = (int)clamp(floor(x * 31.999), 0.0, 31.0);
                    return saturate(_UdonVRVSpectrum[bin]);
                }
                float wave = 0.20 + 0.14 * sin(_Time.y * 3.2 + x * 12.0) * cos(_Time.y * 1.7 - x * 5.0);
                return saturate(wave * _VRV_IsPlaying);
            }

            float3 RenderSpectrumBars(float2 uv, float4 bands, float3 colA, float3 colB)
            {
                // Symmetric mirrored frequency axis from center
                float mirroredX = abs(uv.x - 0.5) * 2.0;
                float barCount = 32.0;
                float cell = mirroredX * barCount;
                float barIndex = floor(cell);
                float cellFrac = frac(cell);
                float binNorm = (barIndex + 0.5) / barCount;

                float amp = GetSpectrumBin(binNorm);
                float barHeight = 0.06 + amp * 0.72;

                // Crisp bar mask with soft horizontal padding
                float hMask = smoothstep(0.08, 0.18, cellFrac) * (1.0 - smoothstep(0.82, 0.92, cellFrac));
                float yCentered = abs(uv.y - 0.50) * 2.0;
                float vMask = 1.0 - smoothstep(barHeight - 0.025, barHeight + 0.015, yCentered);

                // Subtle peak cap
                float cap = smoothstep(0.035, 0.0, abs(yCentered - barHeight - 0.03));

                float3 grad = lerp(colA, colB, binNorm);
                float3 bg = _BackgroundColor.rgb;

                // Reactive radial bass halo behind bars
                float2 p = (uv - 0.5) * float2(1.77, 1.0);
                float halo = exp(-dot(p, p) * 2.6) * (0.20 + bands.x * 0.65);
                float3 color = bg + lerp(colA, colB, 0.35) * halo;

                // Subtle horizontal horizon line
                float horizon = smoothstep(0.008, 0.0, abs(uv.y - 0.50)) * (0.35 + bands.y * 0.65);
                color += grad * horizon * 0.6;

                // Bars + peak caps
                color += grad * (hMask * vMask) * _GlowIntensity * (0.85 + 0.45 * yCentered);
                color += lerp(grad, float3(1.0, 1.0, 1.0), 0.5) * (hMask * cap) * 0.9;

                return color;
            }

            float3 RenderRadialPulse(float2 uv, float4 bands, float3 colA, float3 colB)
            {
                float2 p = (uv - 0.5) * float2(1.777, 1.0);
                float r = length(p);
                float angle = atan2(p.y, p.x); // -pi..pi
                float normAngle = abs(angle) / 3.14159265; // symmetric 0..1

                float spec = GetSpectrumBin(normAngle);
                float baseRadius = 0.20 + bands.x * 0.08;
                float outerRadius = baseRadius + spec * 0.24;

                float ringCore = smoothstep(0.018, 0.0, abs(r - baseRadius));
                float radialBars = step(baseRadius, r) * (1.0 - smoothstep(outerRadius - 0.012, outerRadius + 0.012, r));
                float angularTicks = smoothstep(0.15, 0.35, abs(sin(angle * 24.0)));

                float3 grad = lerp(colA, colB, normAngle);
                float3 color = _BackgroundColor.rgb;
                color += colA * exp(-r * 3.5) * (0.25 + bands.x * 0.75);
                color += grad * radialBars * angularTicks * _GlowIntensity;
                color += lerp(colA, float3(1.0, 1.0, 1.0), 0.4) * ringCore * (0.9 + bands.z * 0.8);

                // Inner center pulse wave
                float innerWave = smoothstep(0.014, 0.0, abs(p.y - sin(p.x * 26.0 + _Time.y * 5.0) * (0.02 + bands.y * 0.08))) * step(r, baseRadius * 0.85);
                color += colB * innerWave * _GlowIntensity;
                return color;
            }

            float3 RenderAmbientWave(float2 uv, float4 bands, float3 colA, float3 colB)
            {
                float3 color = _BackgroundColor.rgb;
                float t = _Time.y;

                // Three layered audio-reactive ribbons
                float y1 = 0.5 + sin(uv.x * 8.0 + t * 2.2) * (0.06 + bands.x * 0.22) + (GetSpectrumBin(uv.x) - 0.3) * 0.14;
                float y2 = 0.5 + cos(uv.x * 13.0 - t * 3.1) * (0.05 + bands.y * 0.18);
                float y3 = 0.5 + sin(uv.x * 21.0 + t * 4.4) * (0.03 + bands.w * 0.14);

                float w1 = exp(-abs(uv.y - y1) * 18.0);
                float w2 = exp(-abs(uv.y - y2) * 24.0);
                float w3 = exp(-abs(uv.y - y3) * 32.0);

                color += colA * w1 * _GlowIntensity;
                color += lerp(colA, colB, 0.5) * w2 * _GlowIntensity * 0.85;
                color += colB * w3 * _GlowIntensity * 0.75;
                return color;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                // ---- Video Texture Sampling ----
                float2 vidUv = i.uv;
                if (_IsAVPro > 0.5)
                {
                    vidUv.y = 1.0 - vidUv.y;
                }

                fixed4 vidCol = tex2D(_MainTex, vidUv);
                #if !UNITY_COLORSPACE_GAMMA
                if (_IsAVPro > 0.5 && _AVProGammaFix > 0.5)
                {
                    vidCol.rgb = GammaToLinearSpace(vidCol.rgb);
                }
                #endif

                float3 videoRgb = lerp(_IdleColor.rgb, vidCol.rgb, saturate(_VRV_IsPlaying));

                // Fast exit when regular video is showing (saves Quest/iOS ALU cycles!)
                if (_VisualizerMix <= 0.001)
                {
                    return fixed4(videoRgb * _Brightness, 1.0);
                }

                // ---- Audio-Only Screen Visualizer ----
                float4 bands = GetFourBands();
                float3 colA = _PrimaryColor.rgb;
                float3 colB = _SecondaryColor.rgb;

                if (_UseAudioLinkTheme > 0.5 && HasAudioLink())
                {
                    float3 theme0 = SampleAudioLinkPixel(float2(0.0, 23.0)).rgb;
                    float3 theme1 = SampleAudioLinkPixel(float2(1.0, 23.0)).rgb;
                    if (dot(theme0, float3(1.0, 1.0, 1.0)) > 0.05) colA = theme0;
                    if (dot(theme1, float3(1.0, 1.0, 1.0)) > 0.05) colB = theme1;
                }

                float3 visRgb;
                if (_VisualizerMode < 0.5)
                {
                    visRgb = RenderSpectrumBars(i.uv, bands, colA, colB);
                }
                else if (_VisualizerMode < 1.5)
                {
                    visRgb = RenderRadialPulse(i.uv, bands, colA, colB);
                }
                else
                {
                    visRgb = RenderAmbientWave(i.uv, bands, colA, colB);
                }

                // Bottom playback progress bar when visualizer is active
                if (i.uv.y < 0.022)
                {
                    float progFill = step(i.uv.x, _VRV_Progress);
                    float3 barCol = lerp(float3(0.15, 0.17, 0.22), lerp(colA, colB, i.uv.x), progFill);
                    visRgb = lerp(visRgb, barCol * 1.15, 0.85);
                }

                float3 finalRgb = lerp(videoRgb, visRgb, saturate(_VisualizerMix)) * _Brightness;
                return fixed4(finalRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
