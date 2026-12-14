Shader "VRVideo/ClubLedPixelBar"
{
    Properties
    {
        [Header(Club Lightshow Unified Controls)]
        _VRV_ClubIntensity ("Club Intensity", Range(0, 2)) = 0.85
        [Enum(Auto,0,Rave,1,Laser,2,Chill,3,Strobe,4,Off,5)] _VRV_ClubMode ("Club Mode", Float) = 0
        _VRV_StrobeSafe ("Strobe Safe Comfort", Range(0, 1)) = 0
        _VRV_PhaseOffset ("Fixture Phase Offset", Float) = 0
        _VRV_ColorA ("Primary Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_Speed ("Animation Speed", Range(0.1, 4.0)) = 1.0

        [Header(Pixel Bar Housing)]
        _BaseColor ("Unlit Housing Color", Color) = (0.018, 0.020, 0.028, 1.0)
        _CellBevel ("Cell Divider Width", Range(0.02, 0.22)) = 0.085
        _GlowBoost ("LED Emission Boost", Range(0.5, 3.0)) = 1.55
        [Toggle] _UseAudioLinkTheme ("Use AudioLink Theme Colors", Float) = 1
    }

    SubShader
    {
        Tags { "Queue"="Geometry" "RenderType"="Opaque" }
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

            float _VRV_ClubIntensity;
            float _VRV_ClubMode;
            float _VRV_StrobeSafe;
            float _VRV_PhaseOffset;
            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_Speed;

            half4 _BaseColor;
            float _CellBevel;
            float _GlowBoost;
            float _UseAudioLinkTheme;

            // Optional AudioLink & standalone Udon spectrum globals (zero hard package dependency)
            sampler2D _AudioTexture;
            float4 _AudioTexture_TexelSize;
            float _UdonVRVSpectrum[32];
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

            float4 SampleClubBands(float t, float phase)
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

                // Subtle idle breathing shimmer so pixel bar looks alive in Edit Mode and idle scenes
                return float4(
                    0.34 + 0.16 * sin(t * 1.65 + phase),
                    0.28 + 0.14 * cos(t * 2.15 + phase * 1.1),
                    0.24 + 0.12 * sin(t * 2.85 - phase * 0.8),
                    0.20 + 0.10 * cos(t * 3.55 + phase * 1.4)
                );
            }

            float SampleClubSpectrum(float norm01, float t, float phase)
            {
                float x = saturate(norm01);
                if (HasAudioLink())
                {
                    float idx = floor(x * 239.0);
                    float row = 4.0 + floor(idx / 128.0);
                    float col = idx - floor(idx / 128.0) * 128.0;
                    return saturate(SampleAudioLinkPixel(float2(col, row)).r * 1.45);
                }

                if (_UdonVRVHasLocalAudio > 0.5)
                {
                    int bin = (int)clamp(floor(x * 31.999), 0.0, 31.0);
                    return saturate(_UdonVRVSpectrum[bin]);
                }

                return saturate(0.32 + 0.28 * (0.5 + 0.5 * sin(t * 2.4 - x * 6.5 + phase)) * (1.0 - x * 0.35));
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float intensity = clamp(_VRV_ClubIntensity, 0.0, 2.0);
                if (intensity <= 0.001 || _VRV_ClubMode > 4.5)
                {
                    return half4(_BaseColor.rgb, 1.0);
                }

                float speed = clamp(_VRV_Speed, 0.1, 4.0);
                float t = _Time.y * speed;
                float phase = _VRV_PhaseOffset;
                float strobeSafe = saturate(_VRV_StrobeSafe);

                float4 bands = SampleClubBands(t, phase);
                float bass = bands.x;
                float lowMid = bands.y;
                float highMid = bands.z;
                float treble = bands.w;

                half3 colA = _VRV_ColorA.rgb;
                half3 colB = _VRV_ColorB.rgb;
                if (_UseAudioLinkTheme > 0.5 && HasAudioLink())
                {
                    half3 theme0 = SampleAudioLinkPixel(float2(0.0, 23.0)).rgb;
                    half3 theme1 = SampleAudioLinkPixel(float2(1.0, 23.0)).rgb;
                    if (dot(theme0, half3(1.0, 1.0, 1.0)) > 0.05) colA = lerp(colA, theme0, (half)0.75);
                    if (dot(theme1, half3(1.0, 1.0, 1.0)) > 0.05) colB = lerp(colB, theme1, (half)0.75);
                }

                // 16 discrete RGB pixel cells mapped across uv.x (0..1)
                float cellCoord = saturate(i.uv.x) * 16.0;
                float cellIdx = floor(clamp(cellCoord, 0.0, 15.999));
                float cellU = frac(cellCoord);
                float cellV = saturate(i.uv.y);
                float cellNorm = (cellIdx + 0.5) / 16.0;
                float centerNorm = abs(cellIdx - 7.5) / 7.5;

                // Realistic beveled dark cell dividers & soft lens-cell diffuser vignette
                float bw = clamp(_CellBevel, 0.02, 0.22);
                float maskU = smoothstep(bw * 0.5, bw, cellU) * (1.0 - smoothstep(1.0 - bw, 1.0 - bw * 0.5, cellU));
                float maskV = smoothstep(bw * 0.6, bw * 1.3, cellV) * (1.0 - smoothstep(1.0 - bw * 1.3, 1.0 - bw * 0.6, cellV));
                float cellMask = maskU * maskV;

                float2 lensP = float2(cellU - 0.5, cellV - 0.5) * 2.0;
                float lensR = length(lensP);
                float lensVignette = saturate(1.0 - lensR * lensR * 0.42);
                float diodeHotspot = exp(-lensR * lensR * 4.5);

                // Subtle brushed-dark metallic bevel edge around each divider
                float bevelRim = saturate((1.0 - cellMask) * smoothstep(0.0, bw * 1.6, min(min(cellU, 1.0 - cellU), min(cellV, 1.0 - cellV))));

                half3 cellCol = lerp(colA, colB, (half)centerNorm);
                float cellLevel = 0.0;
                float peakSpark = 0.0;

                if (_VRV_ClubMode < 1.5)
                {
                    // 0 (Auto) & 1 (Rave): Center-Out 16-Band Spectrum VU
                    float raveBoost = _VRV_ClubMode > 0.5 ? 1.30 : 1.0;
                    float spec = SampleClubSpectrum(centerNorm * 0.92, t, phase);
                    float vuReach = saturate((0.18 + bass * 0.68 + lowMid * 0.28) * raveBoost);
                    float litBar = smoothstep(centerNorm - 0.08, centerNorm + 0.08, vuReach);
                    float activeEnergy = max(litBar * (0.45 + spec * 0.90), spec * 0.85 * raveBoost);

                    // Peak cap near outer active VU edge
                    peakSpark = smoothstep(0.14, 0.0, abs(centerNorm - vuReach)) * (0.55 + treble * 0.85);
                    float colorShift = saturate(centerNorm + 0.22 * sin(t * (raveBoost > 1.1 ? 1.8 : 0.7) + phase));
                    cellCol = lerp(colA, colB, (half)colorShift);
                    cellLevel = saturate(0.10 + activeEnergy);
                }
                else if (_VRV_ClubMode < 2.5)
                {
                    // 2 (Laser): DMX Color Chase sweeping cleanly across all 16 cells
                    float headPos1 = 0.5 + 0.48 * sin(t * 2.2 + phase);
                    float headPos2 = 0.5 + 0.48 * cos(t * 2.2 + phase + 1.570796);
                    float d1 = abs(cellNorm - headPos1);
                    float d2 = abs(cellNorm - headPos2);
                    float chase1 = exp(-d1 * d1 * 48.0) * (0.65 + bass * 0.75);
                    float chase2 = exp(-d2 * d2 * 48.0) * (0.65 + highMid * 0.75);
                    cellCol = colA * (half)chase1 + colB * (half)chase2;
                    cellLevel = saturate(0.08 + chase1 + chase2);
                    peakSpark = saturate((chase1 * chase1 + chase2 * chase2) * (0.5 + treble * 0.7));
                }
                else if (_VRV_ClubMode < 3.5)
                {
                    // 3 (Chill): Silky Chill Lounge Gradient
                    float wave = 0.5 + 0.5 * sin(cellNorm * 4.5 - t * 0.65 + phase);
                    cellCol = lerp(colA, colB, (half)wave);
                    cellLevel = 0.32 + 0.24 * (0.5 + 0.5 * cos(cellNorm * 3.0 + t * 0.45 + phase)) + bass * 0.30;
                }
                else
                {
                    // 4 (Strobe): Peak Blinder Pulse, smoothly clamped to gentle wave under StrobeSafe
                    float parity = fmod(cellIdx, 2.0);
                    float altStep = step(0.5, frac(t * 4.0 + phase * 0.25));
                    float strobeCell = lerp(1.0 - parity, parity, altStep);
                    float rawBlinder = (0.12 + strobeCell * (0.60 + bass * 0.85 + treble * 0.55));
                    float safeWave = 0.35 + 0.28 * (0.5 + 0.5 * sin(cellNorm * 6.2831853 - t * 1.15 + phase)) + bass * 0.24;

                    cellLevel = lerp(rawBlinder, safeWave, strobeSafe);
                    half3 blinderTint = lerp(lerp(colA, colB, (half)parity), half3(1.0, 0.98, 1.0), (half)0.60);
                    half3 safeTint = lerp(colA, colB, (half)(0.5 + 0.5 * sin(cellNorm * 3.14159265 + t * 0.5 + phase)));
                    cellCol = lerp(blinderTint, safeTint, (half)strobeSafe);
                    peakSpark = lerp(strobeCell * (0.45 + treble * 0.55), 0.12, strobeSafe);
                }

                if (strobeSafe > 0.001)
                {
                    cellLevel = lerp(cellLevel, min(cellLevel, 0.90), strobeSafe);
                }

                half3 ledRgb = cellCol * (half)(cellLevel * lensVignette * _GlowBoost);
                ledRgb += lerp(cellCol, half3(1.0, 0.99, 1.0), (half)0.72) * (half)((diodeHotspot * cellLevel * 0.55 + peakSpark * 0.65) * _GlowBoost);

                half3 housingRgb = _BaseColor.rgb + half3(0.035, 0.042, 0.055) * (half)bevelRim;
                half3 finalRgb = housingRgb + ledRgb * (half)(cellMask * intensity);
                return half4(finalRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
