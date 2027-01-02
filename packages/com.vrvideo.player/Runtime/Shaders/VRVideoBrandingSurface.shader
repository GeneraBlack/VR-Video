Shader "VRVideo/BrandingSurface"
{
    Properties
    {
        [Header(Branding Surface)]
        _MainTex ("Fallback Texture", 2D) = "black" {}
        _BaseColor ("Fallback Studio Color", Color) = (0.04, 0.05, 0.09, 1)
        _VRV_SurfaceColor ("Brand Surface Color", Color) = (0.04, 0.05, 0.09, 1)

        [Header(Live 2048 Atlas Overlay)]
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (1, 1, 0, 0)
        _VRV_SurfaceAspect ("Surface Physical Aspect", Float) = 1.0
        _VRV_SlotAspect ("Atlas Slot Content Aspect", Float) = 1.0
        [Enum(Contain,0,Cover,1,Blur Stage,2)] _VRV_FitMode ("Slot Fit Mode", Float) = 0

        [Header(Venue Theme Frame and FX)]
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_BorderWidth ("Accent Border Width", Range(0.0, 0.08)) = 0.018
        _VRV_FrameGlow ("Frame Glow Intensity", Range(0.0, 2.5)) = 1.15
        [Enum(Static,0,Pulse,1,Scanline,2,Sweep,3,AudioLink,4)] _VRV_EffectMode ("Signage Effect Mode", Float) = 0
        [Enum(Neon,0,Minimal,1,None,2)] _VRV_FrameStyle ("Frame Style", Float) = 0
        _VRV_NeonIntensity ("Neon Intensity Multiplier", Range(0.0, 2.5)) = 1.0
        _VRV_Bass ("Fallback Bass Level", Range(0.0, 1.0)) = 0.0

        [Header(GPU 4 Slide Signage Carousel)]
        _VRV_CarouselSlides ("Carousel Slides (0-1=Off, 2-4=2x2 Grid)", Range(0, 4)) = 0
        _VRV_CarouselInterval ("Carousel Slide Interval Seconds", Range(3.0, 60.0)) = 15.0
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
            float4 _MainTex_TexelSize;
            half4 _BaseColor;
            half4 _VRV_SurfaceColor;

            sampler2D _VRV_AtlasTex;
            float _VRV_HasAtlasTex;
            float4 _VRV_AtlasST;
            float _VRV_SurfaceAspect;
            float _VRV_SlotAspect;
            float _VRV_FitMode;

            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_BorderWidth;
            float _VRV_FrameGlow;
            float _VRV_EffectMode;
            float _VRV_FrameStyle;
            float _VRV_NeonIntensity;
            float _VRV_Bass;

            float _VRV_CarouselSlides;
            float _VRV_CarouselInterval;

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

            float2 ComputeCarouselAtlasUV(float2 localUv, float slideIdx)
            {
                float2 innerUv = lerp(float2(0.004, 0.004), float2(0.996, 0.996), saturate(localUv));
                float col = fmod(slideIdx, 2.0);
                float rowTop = floor(slideIdx * 0.5);
                // Unity bottom-left UV: top row (slides 0,1) -> y=0.5..1.0; bottom row (slides 2,3) -> y=0.0..0.5
                float2 subOffset = float2(col * 0.5, (1.0 - rowTop) * 0.5);
                float2 slotUv = innerUv * 0.5 + subOffset;
                return slotUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;
            }

            float2 ApplySlotAspectFit(float2 uv, out float fitMask)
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

            float2 ApplySlotAspectCover(float2 uv)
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

            half3 SampleAtlasSlotSafe(float2 localUv)
            {
                float2 safe = clamp(localUv, float2(0.015, 0.015), float2(0.985, 0.985));
                return tex2D(_VRV_AtlasTex, safe * _VRV_AtlasST.xy + _VRV_AtlasST.zw).rgb;
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float2 unitUv = saturate(i.uv);
                float fitMode = _VRV_FitMode;
                float isCoverMode = step(0.5, fitMode) * step(fitMode, 1.5);
                float isBlurMode = step(1.5, fitMode);

                float contentInBounds = 1.0;
                float2 fittedUv;
                if (isCoverMode > 0.5)
                {
                    fittedUv = ApplySlotAspectCover(unitUv);
                    contentInBounds = 1.0;
                }
                else
                {
                    fittedUv = ApplySlotAspectFit(unitUv, contentInBounds);
                }

                float2 safeUv = lerp(float2(0.002, 0.002), float2(0.998, 0.998), fittedUv);
                float2 atlasUv = safeUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;

                half4 fallbackSample = tex2D(_MainTex, unitUv);
                half4 atlasSample = tex2D(_VRV_AtlasTex, atlasUv);

                if (_VRV_CarouselSlides >= 1.5 && _VRV_HasAtlasTex > 0.5)
                {
                    float slideCount = clamp(floor(_VRV_CarouselSlides + 0.5), 2.0, 4.0);
                    float interval = max(_VRV_CarouselInterval, 3.0);
                    float cyclePos = _Time.y / interval;
                    float idxA = fmod(floor(cyclePos), slideCount);
                    float idxB = fmod(idxA + 1.0, slideCount);
                    float localFrac = frac(cyclePos);
                    float fadeFrac = min(0.85 / interval, 0.25);
                    float blendT = smoothstep(1.0 - fadeFrac, 1.0, localFrac);

                    float2 uvA = ComputeCarouselAtlasUV(fittedUv, idxA);
                    float2 uvB = ComputeCarouselAtlasUV(fittedUv, idxB);
                    half4 sampA = tex2Dlod(_VRV_AtlasTex, float4(uvA, 0.0, 0.0));
                    half4 sampB = tex2Dlod(_VRV_AtlasTex, float4(uvB, 0.0, 0.0));
                    atlasSample = lerp(sampA, sampB, (half)blendT);
                }

                // Studio backdrop uses _VRV_SurfaceColor blended with subtle brand gradient
                half gradT = (half)saturate(unitUv.x * 0.65 + (1.0 - unitUv.y) * 0.35);
                half3 accentGrad = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, gradT);
                half3 baseSurface = max(_VRV_SurfaceColor.rgb, _BaseColor.rgb * (half)0.35);
                half3 studioPanel = baseSurface + accentGrad * (half)0.12;
                float hasRealFallbackTex = step(8.0, _MainTex_TexelSize.z);
                half3 fallbackRgb = lerp(studioPanel, fallbackSample.rgb, (half)hasRealFallbackTex);

                float useAtlas = step(0.5, _VRV_HasAtlasTex);
                half3 flankBackdrop = studioPanel;
                if (useAtlas > 0.5 && isBlurMode > 0.5 && contentInBounds < 0.999)
                {
                    float2 coverUv = ApplySlotAspectCover(unitUv);
                    float2 b1 = float2(0.022, 0.028);
                    float2 b2 = float2(0.048, 0.060);
                    half3 amb =
                        SampleAtlasSlotSafe(coverUv + float2( b1.x,  b1.y)) +
                        SampleAtlasSlotSafe(coverUv + float2(-b1.x,  b1.y)) +
                        SampleAtlasSlotSafe(coverUv + float2( b1.x, -b1.y)) +
                        SampleAtlasSlotSafe(coverUv + float2(-b1.x, -b1.y)) +
                        SampleAtlasSlotSafe(coverUv + float2( b2.x,  0.0)) +
                        SampleAtlasSlotSafe(coverUv + float2(-b2.x,  0.0)) +
                        SampleAtlasSlotSafe(coverUv + float2( 0.0,   b2.y)) +
                        SampleAtlasSlotSafe(coverUv + float2( 0.0,  -b2.y));
                    amb *= (half)0.125;
                    flankBackdrop = amb * (half)0.78 + baseSurface * (half)0.14 + accentGrad * (half)0.06;
                }
                half3 atlasComposite = lerp(flankBackdrop, atlasSample.rgb, (half)contentInBounds);
                half3 surfaceRgb = lerp(fallbackRgb, atlasComposite, (half)useAtlas);

                // Aspect-corrected physical edge distance so wide/tall banners have uniform border thickness on all 4 edges
                float surfAspectSafe = max(_VRV_SurfaceAspect, 0.01);
                float edgeDistX = min(unitUv.x, 1.0 - unitUv.x) * max(surfAspectSafe, 1.0);
                float edgeDistY = min(unitUv.y, 1.0 - unitUv.y) * max(1.0 / surfAspectSafe, 1.0);
                float edgeDist = min(edgeDistX, edgeDistY);

                // Signage FX Modes (0=Static, 1=Pulse, 2=Scanline, 3=Sweep, 4=AudioLink)
                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                float fxMode = _VRV_EffectMode;
                float fxGlowMod = 1.0;

                if (fxMode > 0.5 && fxMode < 1.5)
                {
                    // 1: Pulse
                    float pulse = 0.5 + 0.5 * sin(_Time.y * 2.4);
                    fxGlowMod = 0.72 + pulse * 0.58;
                    surfaceRgb += accentGrad * (half)(pulse * 0.055 * neonMult);
                }
                else if (fxMode >= 1.5 && fxMode < 2.5)
                {
                    // 2: Scanline
                    float fineLines = 0.90 + 0.10 * sin(unitUv.y * 220.0 + _Time.y * 6.0);
                    float sweepY = frac(_Time.y * 0.22);
                    float scanBar = exp(-abs(unitUv.y - sweepY) * 28.0) * 0.16 * neonMult;
                    surfaceRgb = surfaceRgb * (half)fineLines + accentGrad * (half)scanBar;
                    fxGlowMod = 0.95 + 0.15 * sin(_Time.y * 5.0);
                }
                else if (fxMode >= 2.5 && fxMode < 3.5)
                {
                    // 3: Sweep
                    float diagPos = frac(_Time.y * 0.28) * 2.4 - 0.7;
                    float diagCoord = unitUv.x * 0.75 + unitUv.y * 0.45;
                    float sheen = exp(-pow((diagCoord - diagPos) * 7.5, 2.0)) * 0.28 * neonMult;
                    surfaceRgb += lerp(accentGrad, half3(1.0, 1.0, 1.0), (half)0.45) * (half)sheen;
                    fxGlowMod = 1.0 + sheen * 0.8;
                }
                else if (fxMode >= 3.5)
                {
                    // 4: AudioLink (soft-coupled)
                    float bass = SampleVRVBass();
                    fxGlowMod = 0.70 + bass * 1.15;
                    float edgeVignette = 1.0 - saturate(edgeDist * 5.0);
                    surfaceRgb += accentGrad * (half)(bass * 0.22 * edgeVignette * neonMult);
                }

                // Frame Styles (0=Neon, 1=Minimal, 2=None)
                float frameStyle = _VRV_FrameStyle;
                float bw = max(_VRV_BorderWidth, 0.0);
                float glow = max(_VRV_FrameGlow, 0.0) * neonMult * fxGlowMod;
                if (frameStyle < 1.5 && bw > 0.0001 && glow > 0.001)
                {
                    float isMinimal = step(0.5, frameStyle);
                    float effBw = lerp(bw, bw * 0.42, isMinimal);
                    float borderMask = 1.0 - smoothstep(effBw * 0.65, effBw, edgeDist);
                    float innerGlow = exp(-max(edgeDist - effBw, 0.0) * 48.0) * lerp(0.25, 0.06, isMinimal);
                    half3 frameAccent = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)saturate(unitUv.x * 0.75 + (1.0 - unitUv.y) * 0.25));
                    float borderAlpha = lerp(0.85, 0.62, isMinimal);
                    float borderGlow = lerp(glow, min(glow, 1.05) * 0.75, isMinimal);
                    surfaceRgb = lerp(surfaceRgb, frameAccent * (half)borderGlow, (half)saturate(borderMask * borderAlpha));
                    surfaceRgb += frameAccent * (half)(innerGlow * borderGlow * 0.35);
                }

                return half4(surfaceRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Texture"
}
