Shader "VRVideo/ClubLaserFan"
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

        [Header(Laser Fan Optics)]
        _BeamCount ("Base Laser Beam Count", Range(6, 12)) = 8
        _BeamSharpness ("Beam Sharpness", Range(6, 48)) = 22.0
        _RibbonOpacity ("Liquid Sky Ribbon Glow", Range(0, 1)) = 0.42
        _SparkleAmount ("Treble Glint Sparkles", Range(0, 1.5)) = 0.65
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
                float3 normal : NORMAL;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 worldPos : TEXCOORD1;
                float3 normalWS : TEXCOORD2;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            float _VRV_ClubIntensity;
            float _VRV_ClubMode;
            float _VRV_StrobeSafe;
            float _VRV_PhaseOffset;
            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_Speed;

            float _BeamCount;
            float _BeamSharpness;
            float _RibbonOpacity;
            float _SparkleAmount;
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
                o.worldPos = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.normalWS = UnityObjectToWorldNormal(v.normal);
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

                // Subtle living laser drift in Edit Mode and idle state
                return float4(
                    0.30 + 0.14 * sin(t * 1.35 + phase),
                    0.28 + 0.14 * cos(t * 2.05 + phase * 1.2),
                    0.24 + 0.12 * sin(t * 2.75 - phase * 0.9),
                    0.22 + 0.12 * cos(t * 3.45 + phase * 1.5)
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
                    return saturate(SampleAudioLinkPixel(float2(col, row)).r * 1.35);
                }

                if (_UdonVRVHasLocalAudio > 0.5)
                {
                    int bin = (int)clamp(floor(x * 31.999), 0.0, 31.0);
                    return saturate(_UdonVRVSpectrum[bin]);
                }

                return saturate(0.32 + 0.18 * sin(t * 2.3 + x * 11.0 + phase));
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float intensity = clamp(_VRV_ClubIntensity, 0.0, 2.0);
                if (intensity <= 0.001 || _VRV_ClubMode > 4.5)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                float speed = clamp(_VRV_Speed, 0.1, 4.0);
                float strobeSafe = saturate(_VRV_StrobeSafe);
                float safeSpeed = lerp(speed, min(speed, 0.85), strobeSafe);
                float t = _Time.y * safeSpeed;
                float phase = _VRV_PhaseOffset;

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

                // Lateral fan coordinate (-1..+1) and axial distance (0 = emitter, 1 = far fade)
                float lat = i.uv.x * 2.0 - 1.0;
                float dist = saturate(i.uv.y);

                // Soft grazing fade so crossed fan sheets never show hard edge-on line artifacts
                float nLenSq = dot(i.normalWS, i.normalWS);
                float3 n = nLenSq > 1e-8 ? (i.normalWS * rsqrt(nLenSq)) : float3(0.0, 1.0, 0.0);
                float3 toCam = _WorldSpaceCameraPos.xyz - i.worldPos;
                float camLenSq = dot(toCam, toCam);
                float3 viewDir = camLenSq > 1e-8 ? (toCam * rsqrt(camLenSq)) : float3(0.0, 0.0, 1.0);
                float grazingFade = smoothstep(0.02, 0.24, abs(dot(n, viewDir)));

                // Bass-widened fan spread with zero hard quad edges
                float fanSpread = lerp(0.70, 0.96, bass);
                float lateralFade = smoothstep(1.0, 0.68, abs(lat)) * smoothstep(fanSpread + 0.18, fanSpread - 0.12, abs(lat));
                float emitterRamp = smoothstep(0.0, 0.045, dist);
                float farTipFade = pow(max(1.0 - dist, 1e-4), 1.35) * step(1e-4, 1.0 - dist) * smoothstep(1.0, 0.72, dist);
                float sheetEnvelope = lateralFade * emitterRamp * farTipFade * (0.25 + 0.75 * grazingFade);

                if (sheetEnvelope <= 0.0005)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                // Mode-specific beam density, sweep frequency, and sharpness
                float beamCount = clamp(_BeamCount, 6.0, 12.0);
                float sweepFreq = 1.35;
                float waveAmp = 0.24 + lowMid * 0.42;
                float sharpness = max(_BeamSharpness, 6.0);
                float energy = 0.55 + bass * 0.75 + highMid * 0.35;

                if (_VRV_ClubMode < 0.5)
                {
                    // 0: Auto
                    beamCount = clamp(_BeamCount, 6.0, 12.0);
                }
                else if (_VRV_ClubMode < 1.5)
                {
                    // 1: Rave
                    beamCount = 10.0;
                    sweepFreq = 2.15;
                    waveAmp = 0.32 + lowMid * 0.55;
                    energy = 0.65 + bass * 0.95 + highMid * 0.45;
                }
                else if (_VRV_ClubMode < 2.5)
                {
                    // 2: Laser - dense razor-sharp 12-beam array
                    beamCount = 12.0;
                    sweepFreq = 1.85;
                    sharpness *= 1.35;
                    energy = 0.70 + highMid * 0.85 + treble * 0.55;
                }
                else if (_VRV_ClubMode < 3.5)
                {
                    // 3: Chill - wide silky 6-beam liquid sky
                    beamCount = 6.0;
                    sweepFreq = 0.55;
                    waveAmp = 0.16 + lowMid * 0.22;
                    sharpness *= 0.65;
                    energy = 0.45 + bass * 0.35 + lowMid * 0.25;
                }
                else
                {
                    // 4: Strobe - gated laser burst, smoothly clamped under Strobe-Safe
                    beamCount = 10.0;
                    sweepFreq = lerp(2.8, 0.75, strobeSafe);
                    float rawGate = step(0.32, frac(t * 4.2 + phase * 0.3)) * (0.50 + bass * 0.85 + treble * 0.65);
                    float safeGate = 0.52 + 0.28 * sin(t * 1.0 + phase) + bass * 0.28;
                    energy = lerp(rawGate, safeGate, strobeSafe);
                }

                // Polar fan angle (second arg >= 0.08 guards atan2 on Quest GLES3/Metal)
                float fanAngle = atan2(lat, max(dist * 1.15 + 0.08, 0.08));
                float midWave = sin(t * sweepFreq + phase + dist * (2.6 + lowMid * 2.2)) * waveAmp;
                float crossSweep = cos(t * sweepFreq * 0.68 - phase * 1.3) * 0.28;

                // Primary razor-sharp sweeping beam comb
                float combPhase = (fanAngle + midWave * 0.42 + crossSweep * 0.35) * beamCount;
                float beamDelta = abs(frac(combPhase * 0.5 + 0.5) - 0.5) * 2.0;
                float razorCore = exp(-beamDelta * beamDelta * sharpness);
                float softHalo = exp(-beamDelta * beamDelta * (sharpness * 0.18));

                // Secondary counter-sweeping beam comb for rich club multi-scanner illusion
                float combPhase2 = (fanAngle - midWave * 0.35 - crossSweep * 0.48) * (beamCount * 0.75);
                float beamDelta2 = abs(frac(combPhase2 * 0.5 + 0.5) - 0.5) * 2.0;
                float razorCore2 = exp(-beamDelta2 * beamDelta2 * (sharpness * 0.85)) * 0.65;

                // Liquid-sky sheet ribbon wave flowing outward along the fan
                float ribbonWave = sin(dist * 9.5 - t * 2.8 + lat * 3.8 + lowMid * 2.4 + phase);
                float ribbon = smoothstep(0.15, 0.92, 0.5 + 0.5 * ribbonWave) * _RibbonOpacity * (0.45 + lowMid * 0.85);

                // Spectrum modulation across fan angle
                float specVal = SampleClubSpectrum(saturate(abs(lat)), t, phase);
                float specBoost = 0.62 + 0.78 * specVal;

                // Treble star-glint sparkles suspended along the beams
                float2 glintCell = floor(float2(i.uv.x * 28.0, dist * 36.0 - t * 2.2));
                float glintHash = frac(sin(dot(glintCell, float2(127.1, 311.7))) * 43758.5453);
                float glintGate = step(0.86, glintHash);
                float glintPulse = 0.5 + 0.5 * sin(t * lerp(9.0, 2.2, strobeSafe) + glintHash * 62.831853);
                float sparkles = glintGate * glintPulse * (razorCore + razorCore2) * (0.20 + treble * 1.25) * _SparkleAmount;

                // Emitter aperture flare along uv.y near 0
                float emitterFlare = exp(-dist * 14.0) * (0.40 + bass * 0.65) * smoothstep(1.0, 0.25, abs(lat));

                // Color blending between primary & secondary across beams and counter-beams
                float gradT = saturate(0.5 + 0.5 * sin(lat * 2.4 + t * 0.85 + phase));
                half3 primaryCol = lerp(colA, colB, (half)gradT);
                half3 secondaryCol = lerp(colB, colA, (half)gradT);
                half3 whiteCore = half3(0.95, 0.98, 1.0);

                if (strobeSafe > 0.001)
                {
                    energy = lerp(energy, min(energy, 0.95), strobeSafe);
                }

                half3 rgb = half3(0.0, 0.0, 0.0);
                rgb += primaryCol * (half)((razorCore * 1.15 + softHalo * 0.35) * specBoost);
                rgb += secondaryCol * (half)(razorCore2 * specBoost);
                rgb += lerp(primaryCol, secondaryCol, (half)0.5) * (half)ribbon;
                rgb += lerp(primaryCol, whiteCore, (half)0.68) * (half)((razorCore * razorCore * 0.75 + sparkles) + emitterFlare * 0.65);

                float finalGain = sheetEnvelope * energy * intensity * 0.78;
                half3 finalRgb = rgb * (half)finalGain;
                float outAlpha = saturate(dot(finalRgb, half3(0.333, 0.333, 0.334)));
                return half4(finalRgb, outAlpha);
            }
            ENDCG
        }
    }
    Fallback Off
}
