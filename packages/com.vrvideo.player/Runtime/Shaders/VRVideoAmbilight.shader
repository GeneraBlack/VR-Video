Shader "VRVideo/Ambilight"
{
    Properties
    {
        [Header(Video Source)]
        _MainTex ("Video Texture", 2D) = "black" {}
        [Toggle] _IsAVPro ("AVPro Active (Auto Flip & Gamma)", Float) = 0
        [Toggle] _AVProGammaFix ("Apply AVPro sRGB Fix", Float) = 1

        [Header(Room Glow Tuning)]
        _AmbilightIntensity ("Ambilight Intensity", Range(0, 2)) = 0.85
        _Saturation ("Color Saturation", Range(0.5, 2.0)) = 1.25
        _Spread ("Sample UV Spread", Range(0.05, 0.45)) = 0.22
        _EdgeFalloff ("Soft Edge Falloff", Range(0, 4)) = 0.0
        _BaseColor ("Base Surface Color", Color) = (0.02, 0.025, 0.04, 1)

        [Header(Visualizer Sync)]
        _VisualizerMix ("Visualizer Mix (Auto Driven)", Range(0, 1)) = 0
        _AccentColor ("Primary Accent Color", Color) = (0.12, 0.78, 1.0, 1)
        _SecondaryColor ("Secondary Accent Color", Color) = (0.85, 0.22, 0.96, 1)
        [Toggle] _UseAudioLinkTheme ("Use AudioLink Theme Colors", Float) = 1
        _VRV_IsPlaying ("Playback Active", Float) = 0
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
            float _IsAVPro;
            float _AVProGammaFix;

            float _AmbilightIntensity;
            float _Saturation;
            float _Spread;
            float _EdgeFalloff;
            half4 _BaseColor;

            float _VisualizerMix;
            half4 _AccentColor;
            half4 _SecondaryColor;
            float _UseAudioLinkTheme;
            float _VRV_IsPlaying;

            // Optional AudioLink & standalone Udon spectrum globals (zero hard package dependency)
            sampler2D _AudioTexture;
            float4 _AudioTexture_TexelSize;
            float4 _UdonVRVBands;
            float _UdonVRVHasLocalAudio;

            v2f vert(appdata v)
            {
                v2f o;
                UNITY_INITIALIZE_OUTPUT(v2f, o);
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
                float2 uv = (floor(coord) + 0.5) * _AudioTexture_TexelSize.xy;
                return tex2Dlod(_AudioTexture, float4(uv, 0.0, 0.0));
            }

            half3 SampleVideoTap(float2 uv)
            {
                float2 clamped = clamp(uv, float2(0.04, 0.04), float2(0.96, 0.96));
                #if UNITY_UV_STARTS_AT_TOP
                if (_IsAVPro > 0.5)
                {
                    clamped.y = 1.0 - clamped.y;
                }
                #endif

                half3 rgb = tex2Dlod(_MainTex, float4(clamped, 0.0, 0.0)).rgb;
                #if !UNITY_COLORSPACE_GAMMA
                if (_IsAVPro > 0.5 && _AVProGammaFix > 0.5)
                {
                    rgb = GammaToLinearSpace(rgb);
                }
                #endif
                return rgb;
            }

            half3 SampleVideoAmbilight9Tap(float2 uv)
            {
                // Anchor spatially toward nearest screen edge while blending smoothly with global frame color
                float2 baseUv = lerp(float2(0.5, 0.5), uv, 0.65);
                float s = clamp(_Spread, 0.05, 0.45);

                half3 acc = SampleVideoTap(baseUv) * (half)0.20;
                acc += SampleVideoTap(baseUv + float2(-s, 0.0)) * (half)0.12;
                acc += SampleVideoTap(baseUv + float2( s, 0.0)) * (half)0.12;
                acc += SampleVideoTap(baseUv + float2(0.0, -s)) * (half)0.12;
                acc += SampleVideoTap(baseUv + float2(0.0,  s)) * (half)0.12;
                acc += SampleVideoTap(baseUv + float2(-s, -s)) * (half)0.08;
                acc += SampleVideoTap(baseUv + float2( s, -s)) * (half)0.08;
                acc += SampleVideoTap(baseUv + float2(-s,  s)) * (half)0.08;
                acc += SampleVideoTap(baseUv + float2( s,  s)) * (half)0.08;

                half luma = dot(acc, half3(0.2126, 0.7152, 0.0722));
                half3 saturated = lerp(half3(luma, luma, luma), acc, (half)_Saturation);
                return max(saturated, half3(0.0, 0.0, 0.0));
            }

            half3 SampleVisualizerAmbilight(float2 uv)
            {
                half3 colA = _AccentColor.rgb;
                half3 colB = _SecondaryColor.rgb;

                float bass = 0.25 + 0.15 * sin(_Time.y * 2.2);
                float mid = 0.20 + 0.12 * cos(_Time.y * 3.1 + 1.1);

                if (HasAudioLink())
                {
                    bass = saturate(SampleAudioLinkPixel(float2(0.0, 0.0)).r);
                    mid = saturate(SampleAudioLinkPixel(float2(0.0, 1.0)).r);

                    if (_UseAudioLinkTheme > 0.5)
                    {
                        half3 theme0 = SampleAudioLinkPixel(float2(0.0, 23.0)).rgb;
                        half3 theme1 = SampleAudioLinkPixel(float2(1.0, 23.0)).rgb;
                        if (dot(theme0, half3(1.0, 1.0, 1.0)) > 0.05) colA = theme0;
                        if (dot(theme1, half3(1.0, 1.0, 1.0)) > 0.05) colB = theme1;
                    }
                }
                else if (_UdonVRVHasLocalAudio > 0.5)
                {
                    bass = saturate(_UdonVRVBands.x);
                    mid = saturate(_UdonVRVBands.y);
                }

                float wave = 0.5 + 0.5 * sin(uv.x * 3.14159265 + _Time.y * 0.85 + uv.y * 1.5);
                half3 glow = lerp(colA, colB, (half)wave);
                float energy = 0.42 + bass * 0.65 + mid * 0.25;
                return glow * (half)energy;
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float intensity = clamp(_AmbilightIntensity, 0.0, 2.0);
                float activePlay = saturate(_VRV_IsPlaying);

                // Fast zero-tap exit when Ambilight is Off or playback is idle (optimal Quest fill-rate)
                if (intensity <= 0.001 || activePlay <= 0.001)
                {
                    return half4(_BaseColor.rgb, 1.0);
                }

                float visMix = saturate(_VisualizerMix);
                half3 glowCol = half3(0.0, 0.0, 0.0);

                if (visMix > 0.5)
                {
                    glowCol = SampleVisualizerAmbilight(i.uv);
                }
                else
                {
                    half3 videoGlow = SampleVideoAmbilight9Tap(i.uv);
                    if (visMix > 0.001)
                    {
                        half3 visGlow = SampleVisualizerAmbilight(i.uv);
                        glowCol = lerp(videoGlow, visGlow, (half)(visMix * 2.0));
                    }
                    else
                    {
                        glowCol = videoGlow;
                    }
                }

                float falloff = 1.0;
                if (_EdgeFalloff > 0.001)
                {
                    float edge = saturate(min(min(i.uv.x, 1.0 - i.uv.x), min(i.uv.y, 1.0 - i.uv.y)) * 2.0);
                    falloff = pow(max(edge, 1e-4), _EdgeFalloff * 0.5) * step(1e-4, edge);
                }

                half3 finalRgb = _BaseColor.rgb + glowCol * (half)(intensity * activePlay * falloff);
                return half4(finalRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
