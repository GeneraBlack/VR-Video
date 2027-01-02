Shader "VRVideo/BrandingCloth"
{
    Properties
    {
        [Header(Waving Festival Flag and Stage Curtain)]
        _MainTex ("Fallback Fabric Texture", 2D) = "black" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (0.5, 0.5, 0.5, 0.5)
        _VRV_SurfaceAspect ("Cloth Physical Aspect", Float) = 1.0
        _VRV_SlotAspect ("Atlas Slot Content Aspect", Float) = 1.0
        [Enum(Contain,0,Cover,1,Blur Stage,2)] _VRV_FitMode ("Slot Fit Mode", Float) = 0

        [Header(Cloth Wind and Theme)]
        _VRV_SurfaceColor ("Fabric Base Color", Color) = (0.08, 0.05, 0.12, 1.0)
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_WindSpeed ("Wind Wave Speed", Range(0.0, 6.0)) = 1.8
        _VRV_WindStrength ("Wind Displacement Amplitude", Range(0.0, 0.35)) = 0.036
        _VRV_WaveFrequency ("Cloth Fold Frequency", Range(1.0, 16.0)) = 5.5
        [Enum(Top Pinned Curtain,0,Left Pinned Flag,1,Top and Bottom Pinned Banner,2)] _VRV_PinEdge ("Pinned Anchor Edge", Float) = 2
        [Enum(Static,0,Pulse,1,Scanline,2,Sweep,3,AudioLink,4)] _VRV_EffectMode ("Signage Effect Mode", Float) = 0
        _VRV_NeonIntensity ("Accent Hem Glow", Range(0.0, 2.5)) = 1.0
        _VRV_Bass ("Fallback Bass Level", Range(0.0, 1.0)) = 0.0
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        LOD 100
        Cull Off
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
                float3 normal : NORMAL;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv : TEXCOORD0;
                float foldShade : TEXCOORD1;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            sampler2D _MainTex;
            float4 _MainTex_ST;
            float4 _MainTex_TexelSize;

            sampler2D _VRV_AtlasTex;
            float _VRV_HasAtlasTex;
            float4 _VRV_AtlasST;
            float _VRV_SurfaceAspect;
            float _VRV_SlotAspect;
            float _VRV_FitMode;

            half4 _VRV_SurfaceColor;
            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_WindSpeed;
            float _VRV_WindStrength;
            float _VRV_WaveFrequency;
            float _VRV_PinEdge;
            float _VRV_EffectMode;
            float _VRV_NeonIntensity;
            float _VRV_Bass;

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

                float2 uv = TRANSFORM_TEX(v.uv, _MainTex);
                float pinFactor;
                if (_VRV_PinEdge > 1.5)
                {
                    // 2: Top and Bottom Pinned Banner (stays locked onto both top & bottom crossbars)
                    pinFactor = sin(saturate(uv.y) * 3.14159265);
                }
                else if (_VRV_PinEdge > 0.5)
                {
                    // 1: Left Pinned Flag
                    pinFactor = saturate(uv.x);
                }
                else
                {
                    // 0: Top Pinned Curtain
                    pinFactor = saturate(1.0 - uv.y);
                }

                float phaseCoord = (_VRV_PinEdge > 0.5 && _VRV_PinEdge < 1.5)
                    ? (uv.x * _VRV_WaveFrequency + uv.y * 1.7)
                    : (uv.x * _VRV_WaveFrequency + uv.y * 2.1);
                float t = _Time.y * _VRV_WindSpeed;

                float w1 = sin(phaseCoord - t);
                float w2 = cos(phaseCoord * 1.65 - t * 1.35) * 0.42;
                // Strictly forward-biased [0..1] billow along dispDir (-Z) so cloth NEVER clips
                // backward (+Z) through a flagpole, brass collar, crossbar, or rear wall!
                float wave01 = saturate((w1 + w2) * 0.35 + 0.5);
                float wave = wave01 * pinFactor;

                float3 dispDir = dot(v.normal, v.normal) > 1e-5 ? normalize(v.normal) : float3(0.0, 0.0, -1.0);
                float4 displaced = v.vertex;
                displaced.xyz += dispDir * (wave * _VRV_WindStrength);

                o.vertex = UnityObjectToClipPos(displaced);
                o.uv = uv;
                // Approximate analytical wave slope for soft velvet/nylon fold shading
                float slope = (cos(phaseCoord - t) - sin(phaseCoord * 1.65 - t * 1.35) * 0.55) * pinFactor;
                o.foldShade = clamp(0.90 + slope * 0.14, 0.68, 1.12);
                return o;
            }

            float SampleVRVBass()
            {
                if (_AudioTexture_TexelSize.z >= 16.0)
                {
                    float2 uv = float2(0.5, 0.5) * _AudioTexture_TexelSize.xy;
                    return saturate(tex2Dlod(_AudioTexture, float4(uv, 0.0, 0.0)).r);
                }
                if (_UdonVRVHasLocalAudio > 0.5)
                {
                    return saturate(_UdonVRVBands.x);
                }
                return saturate(_VRV_Bass);
            }

            float2 ApplyClothAspectFit(float2 uv, out float fitMask)
            {
                float surfAspect = _VRV_SurfaceAspect;
                float slotAspect = _VRV_SlotAspect;
                if (surfAspect <= 0.01 || slotAspect <= 0.01 || abs(surfAspect - slotAspect) < 0.02)
                {
                    fitMask = 1.0;
                    return saturate(uv);
                }

                float2 mapped = uv;
                if (slotAspect > surfAspect)
                {
                    mapped.y = (uv.y - 0.5) * (slotAspect / surfAspect) + 0.5;
                    fitMask = smoothstep(0.0, 0.04, mapped.y) * smoothstep(0.0, 0.04, 1.0 - mapped.y);
                }
                else
                {
                    mapped.x = (uv.x - 0.5) * (surfAspect / slotAspect) + 0.5;
                    fitMask = smoothstep(0.0, 0.04, mapped.x) * smoothstep(0.0, 0.04, 1.0 - mapped.x);
                }
                return saturate(mapped);
            }

            float2 ApplyClothAspectCover(float2 uv)
            {
                float surfAspect = _VRV_SurfaceAspect;
                float slotAspect = _VRV_SlotAspect;
                if (surfAspect <= 0.01 || slotAspect <= 0.01 || abs(surfAspect - slotAspect) < 0.02)
                {
                    return saturate(uv);
                }

                float2 mapped = uv;
                if (slotAspect > surfAspect)
                {
                    mapped.x = (uv.x - 0.5) * (surfAspect / slotAspect) + 0.5;
                }
                else
                {
                    mapped.y = (uv.y - 0.5) * (slotAspect / surfAspect) + 0.5;
                }
                return saturate(mapped);
            }

            half3 SampleClothSlotSafe(float2 localUv)
            {
                float2 safe = clamp(localUv, float2(0.015, 0.015), float2(0.985, 0.985));
                return tex2D(_VRV_AtlasTex, safe * _VRV_AtlasST.xy + _VRV_AtlasST.zw).rgb;
            }

            half4 frag(v2f i, fixed facing : VFACE) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float2 unitUv = saturate(i.uv);
                if (facing < 0.0)
                {
                    unitUv.x = 1.0 - unitUv.x;
                }

                float fitMode = _VRV_FitMode;
                float isCoverMode = step(0.5, fitMode) * step(fitMode, 1.5);
                float isBlurMode = step(1.5, fitMode);

                float contentInBounds = 1.0;
                float2 fittedUv;
                if (isCoverMode > 0.5)
                {
                    fittedUv = ApplyClothAspectCover(unitUv);
                    contentInBounds = 1.0;
                }
                else
                {
                    fittedUv = ApplyClothAspectFit(unitUv, contentInBounds);
                }

                float2 safeUv = lerp(float2(0.004, 0.004), float2(0.996, 0.996), fittedUv);
                float2 atlasUv = safeUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;

                half gradT = (half)saturate(unitUv.x * 0.65 + (1.0 - unitUv.y) * 0.35);
                half3 accentGrad = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, gradT);
                half3 fabricBackdrop = _VRV_SurfaceColor.rgb + accentGrad * (half)0.18;

                half3 clothRgb;
                if (_VRV_HasAtlasTex > 0.5)
                {
                    half3 artRgb = tex2D(_VRV_AtlasTex, atlasUv).rgb;
                    half3 flankRgb = fabricBackdrop;
                    if (isBlurMode > 0.5 && contentInBounds < 0.999)
                    {
                        float2 coverUv = ApplyClothAspectCover(unitUv);
                        float2 bOff = float2(0.028, 0.036);
                        half3 amb = (
                            SampleClothSlotSafe(coverUv + float2( bOff.x,  bOff.y)) +
                            SampleClothSlotSafe(coverUv + float2(-bOff.x,  bOff.y)) +
                            SampleClothSlotSafe(coverUv + float2( bOff.x, -bOff.y)) +
                            SampleClothSlotSafe(coverUv + float2(-bOff.x, -bOff.y))
                        ) * (half)0.25;
                        flankRgb = amb * (half)0.76 + _VRV_SurfaceColor.rgb * (half)0.16 + accentGrad * (half)0.06;
                    }
                    clothRgb = lerp(flankRgb, artRgb, (half)contentInBounds);
                }
                else if (_MainTex_TexelSize.z >= 8.0)
                {
                    half3 fbRgb = tex2D(_MainTex, fittedUv).rgb;
                    clothRgb = lerp(fabricBackdrop, fbRgb, (half)contentInBounds);
                }
                else
                {
                    // Rich stage curtain / festival flag gradient backdrop
                    clothRgb = _VRV_SurfaceColor.rgb + accentGrad * (half)0.24;
                }

                // Subtle fabric weave + analytical fold lighting
                float weave = 0.96 + 0.04 * sin(unitUv.x * 260.0) * sin(unitUv.y * 260.0);
                clothRgb *= (half)(i.foldShade * weave);

                // Subtle luminous trim along bottom / outer hem
                float hemEdge = _VRV_PinEdge > 0.5 ? (1.0 - unitUv.x) : unitUv.y;
                float hemMask = 1.0 - smoothstep(0.015, 0.045, hemEdge);
                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                float bass = (_VRV_EffectMode >= 3.5) ? SampleVRVBass() : 0.0;
                float fxGain = 0.85 + bass * 0.75;
                if (_VRV_EffectMode > 0.5 && _VRV_EffectMode < 1.5)
                {
                    fxGain = 0.75 + 0.45 * (0.5 + 0.5 * sin(_Time.y * 2.2));
                }

                clothRgb = lerp(clothRgb, accentGrad * (half)(neonMult * fxGain), (half)(hemMask * 0.75));
                return half4(clothRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Texture"
}
