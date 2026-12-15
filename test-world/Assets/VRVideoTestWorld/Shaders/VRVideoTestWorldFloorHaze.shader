Shader "VRVideoTestWorld/FloorHaze"
{
    Properties
    {
        [Header(Additive Club Floor Fog)]
        _ColorA ("Primary Haze Color", Color) = (0.0, 0.86, 1.0, 1.0)
        _ColorB ("Secondary Haze Color", Color) = (1.0, 0.14, 0.68, 1.0)
        _Opacity ("Haze Opacity", Range(0.0, 1.0)) = 0.24
        _Speed ("Fog Drift Speed", Range(0.05, 2.0)) = 0.28
        _Scale ("Wisp Scale", Range(1.0, 12.0)) = 3.6
        _EdgeSoftness ("Radial Softness", Range(0.5, 4.0)) = 1.6
        [Toggle] _UseAudioLinkTheme ("Use AudioLink Theme Colors", Float) = 1
    }

    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" }
        LOD 100
        Blend One One
        ZWrite Off
        Cull Off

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

            half4 _ColorA;
            half4 _ColorB;
            float _Opacity;
            float _Speed;
            float _Scale;
            float _EdgeSoftness;
            float _UseAudioLinkTheme;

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
                o.uv = v.uv;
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

            float4 SampleClubBands(float t)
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

                return float4(
                    0.30 + 0.14 * sin(t * 1.4),
                    0.26 + 0.12 * cos(t * 1.9),
                    0.22 + 0.10 * sin(t * 2.4),
                    0.18 + 0.08 * cos(t * 3.0)
                );
            }

            float Hash21(float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float ValueNoise2D(float2 p)
            {
                float2 i = floor(p);
                float2 f = frac(p);
                float2 u = f * f * (3.0 - 2.0 * f);

                float a = Hash21(i);
                float b = Hash21(i + float2(1.0, 0.0));
                float c = Hash21(i + float2(0.0, 1.0));
                float d = Hash21(i + float2(1.0, 1.0));

                return lerp(lerp(a, b, u.x), lerp(c, d, u.x), u.y);
            }

            float HazeFbm(float2 p)
            {
                float sum = 0.0;
                sum += 0.55 * ValueNoise2D(p);
                p = p * 2.03 + float2(17.4, -9.2);
                sum += 0.30 * ValueNoise2D(p);
                p = p * 2.11 + float2(-6.1, 14.7);
                sum += 0.15 * ValueNoise2D(p);
                return sum;
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float opacity = saturate(_Opacity);
                if (opacity <= 0.001)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                // Soft radial falloff reaching strictly 0 before the quad borders (zero hard quad edges)
                float2 centered = (i.uv - 0.5) * 2.0;
                float dist = length(centered);
                float radial = 1.0 - smoothstep(0.18, 0.96, dist);
                float softness = clamp(_EdgeSoftness, 0.5, 4.0);
                float radialMask = pow(max(radial, 1e-4), softness) * step(1e-4, radial);
                if (radialMask <= 0.0005)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                float t = _Time.y * clamp(_Speed, 0.05, 2.0);
                float4 bands = SampleClubBands(t * 2.5);
                float bass = bands.x;
                float lowMid = bands.y;
                float highMid = bands.z;

                half3 colA = _ColorA.rgb;
                half3 colB = _ColorB.rgb;
                if (_UseAudioLinkTheme > 0.5 && HasAudioLink())
                {
                    half3 theme0 = SampleAudioLinkPixel(float2(0.0, 23.0)).rgb;
                    half3 theme1 = SampleAudioLinkPixel(float2(1.0, 23.0)).rgb;
                    if (dot(theme0, half3(1.0, 1.0, 1.0)) > 0.05) colA = lerp(colA, theme0, (half)0.75);
                    if (dot(theme1, half3(1.0, 1.0, 1.0)) > 0.05) colB = lerp(colB, theme1, (half)0.75);
                }

                // Dual counter-drifting club fog layers
                float scale = clamp(_Scale, 1.0, 12.0);
                float2 uvA = i.uv * scale + float2(t * 0.34, t * 0.19);
                float2 uvB = i.uv * (scale * 1.55) + float2(-t * 0.27, t * 0.31) + float2(4.2, 2.7);
                float layerA = HazeFbm(uvA);
                float layerB = HazeFbm(uvB);

                float wisp = saturate(0.22 + 0.85 * (layerA * 0.58 + layerB * 0.42));
                float swirl = saturate(0.5 + 0.5 * sin((layerA - layerB) * 6.283185 + t * 0.85 + dist * 2.2));
                half3 hazeTint = lerp(colA, colB, (half)swirl);

                float audioGain = 0.68 + bass * 0.65 + lowMid * 0.28 + highMid * 0.15;
                float alpha = saturate(radialMask * wisp * opacity * audioGain);
                half3 finalRgb = hazeTint * (half)alpha;

                return half4(finalRgb, alpha);
            }
            ENDCG
        }
    }
    Fallback Off
}
