Shader "VRVideo/ClubLightBeam"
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

        [Header(Volumetric Beam Tuning)]
        _FresnelPower ("Fresnel Edge Softness", Range(0.5, 5.0)) = 2.15
        _AxialFalloff ("Axial Distance Falloff", Range(0.5, 4.0)) = 1.65
        _DustAmount ("Atmospheric Haze Shimmer", Range(0, 1)) = 0.35
        _CoreBoost ("White Hot Core Boost", Range(0, 1.5)) = 0.55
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

            float _FresnelPower;
            float _AxialFalloff;
            float _DustAmount;
            float _CoreBoost;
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

                // Subtle idle breathing shimmer so fixtures look alive in Edit Mode and before playback
                return float4(
                    0.32 + 0.16 * sin(t * 1.45 + phase),
                    0.26 + 0.12 * cos(t * 1.95 + phase * 1.3),
                    0.22 + 0.10 * sin(t * 2.55 - phase * 0.7),
                    0.18 + 0.08 * cos(t * 3.10 + phase * 1.7)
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

                return saturate(0.28 + 0.16 * sin(t * 1.9 + x * 9.0 + phase));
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
                float t = _Time.y * speed;
                float phase = _VRV_PhaseOffset;
                float strobeSafe = saturate(_VRV_StrobeSafe);

                float4 bands = SampleClubBands(t, phase);
                float specMid = SampleClubSpectrum(saturate(i.uv.x), t, phase);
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

                // Smooth Fresnel edge fade across both front and back cone surfaces (Quest-safe)
                float nLenSq = dot(i.normalWS, i.normalWS);
                float3 n = nLenSq > 1e-8 ? (i.normalWS * rsqrt(nLenSq)) : float3(0.0, 1.0, 0.0);
                float3 toCam = _WorldSpaceCameraPos.xyz - i.worldPos;
                float camLenSq = dot(toCam, toCam);
                float3 viewDir = camLenSq > 1e-8 ? (toCam * rsqrt(camLenSq)) : float3(0.0, 0.0, 1.0);
                float ndotv = abs(dot(n, viewDir));

                float fresnelExp = max(_FresnelPower, 0.5);
                if (_VRV_ClubMode > 1.5 && _VRV_ClubMode < 2.5)
                {
                    // Laser mode: tighter focused beam profile
                    fresnelExp += 0.95;
                }
                else if (_VRV_ClubMode > 2.5 && _VRV_ClubMode < 3.5)
                {
                    // Chill mode: softer wider wash cone
                    fresnelExp = max(fresnelExp * 0.72, 0.85);
                }

                float fresnel = pow(max(ndotv, 1e-4), fresnelExp) * step(1e-4, ndotv);
                float innerCore = pow(max(ndotv, 1e-4), fresnelExp * 2.1 + 1.2) * step(1e-4, ndotv);

                // Smooth axial distance falloff along uv.y (0 = apex at lens, 1 = far tip)
                float axialY = saturate(i.uv.y);
                float apexRamp = smoothstep(0.0, 0.055, axialY);
                float farRamp = smoothstep(1.0, 0.76, axialY);
                float axialFalloff = pow(max(1.0 - axialY, 1e-4), max(_AxialFalloff, 0.5)) * step(1e-4, 1.0 - axialY);
                float axialMask = apexRamp * farRamp * (0.14 + 0.86 * axialFalloff);
                float lensHotspot = exp(-axialY * 11.0) * smoothstep(0.0, 0.025, axialY);

                // World-space atmospheric dust-mote shimmer in the volumetric haze
                float3 wp = i.worldPos * 1.45;
                float dust1 = sin(wp.x * 2.1 + t * 0.85 + phase) * cos(wp.y * 1.9 - t * 0.65);
                float dust2 = sin(wp.z * 2.6 - t * 1.15 + wp.x * 1.3);
                float radialRib = 0.5 + 0.5 * sin(i.uv.x * 18.849556 + t * 1.2 + phase);
                float dustMod = 1.0 + (0.35 * dust1 + 0.25 * dust2 + 0.20 * (radialRib - 0.5)) * _DustAmount * (0.65 + lowMid * 0.75);

                // Mode-specific energy and color envelope
                float colorMix = 0.5 + 0.5 * sin(t * 0.55 + phase * 1.15 + axialY * 1.6);
                float energy = 0.45 + bass * 0.85 + lowMid * 0.25;
                float coreMix = _CoreBoost * (0.45 + bass * 0.55);

                if (_VRV_ClubMode < 0.5)
                {
                    // 0: Auto - balanced club haze beam with bass bloom
                    energy = 0.44 + bass * 0.90 + specMid * 0.25;
                }
                else if (_VRV_ClubMode < 1.5)
                {
                    // 1: Rave - high-energy punchy color alternation and big bass bloom
                    colorMix = 0.5 + 0.5 * sin(t * 1.65 + phase * 1.570796 + axialY * 2.2);
                    energy = 0.52 + bass * 1.15 + highMid * 0.35;
                    coreMix *= 1.15;
                }
                else if (_VRV_ClubMode < 2.5)
                {
                    // 2: Laser - razor-crisp focused shafts with treble glint
                    colorMix = saturate(0.5 + 0.5 * cos(t * 1.1 + phase * 2.094395));
                    energy = 0.42 + highMid * 0.75 + treble * 0.85;
                    coreMix *= 1.35;
                }
                else if (_VRV_ClubMode < 3.5)
                {
                    // 3: Chill - smooth slow atmospheric drift
                    colorMix = 0.5 + 0.5 * sin(t * 0.28 + phase * 0.8 + axialY * 0.9);
                    energy = 0.38 + bass * 0.38 + lowMid * 0.22;
                    coreMix *= 0.60;
                }
                else
                {
                    // 4: Strobe - punchy blinder beat pulse with strict Strobe-Safe comfort clamp
                    float fastPulse = step(0.35, frac(t * 3.5 + phase * 0.25)) * (0.35 + bass * 0.95 + treble * 0.55);
                    float safePulse = 0.45 + 0.30 * sin(t * 0.95 + phase) + bass * 0.30;
                    energy = lerp(fastPulse, safePulse, strobeSafe);
                    colorMix = lerp(step(0.5, frac(t * 1.75 + phase * 0.5)), 0.5 + 0.5 * sin(t * 0.45 + phase), strobeSafe);
                    coreMix = lerp(1.15, 0.50, strobeSafe);
                }

                // Comfort clamp caps extreme luminance spikes across all modes when StrobeSafe is active
                if (strobeSafe > 0.001)
                {
                    energy = lerp(energy, min(energy, 0.95), strobeSafe);
                }

                half3 beamTint = lerp(colA, colB, (half)saturate(colorMix));
                half3 whiteHot = lerp(beamTint, half3(1.0, 0.98, 1.0), (half)0.78);

                float volumetric = fresnel * axialMask * max(dustMod, 0.15);
                float beamPower = (volumetric * energy + lensHotspot * (0.55 + bass * 0.55) * fresnel) * intensity * 0.52;
                float corePower = innerCore * axialMask * energy * coreMix * intensity * 0.36;

                half3 finalRgb = beamTint * (half)beamPower + whiteHot * (half)corePower;
                float outAlpha = saturate(beamPower + corePower);
                return half4(finalRgb, outAlpha);
            }
            ENDCG
        }
    }
    Fallback Off
}
