Shader "VRVideo/ScreenVisualizer"
{
    Properties
    {
        [Header(Video Surface)]
        _MainTex ("Video Texture", 2D) = "black" {}
        _IdleColor ("Idle Screen Color", Color) = (0.04, 0.05, 0.08, 1)
        [Toggle] _HasIdleTex ("Has Idle Branding Texture", Float) = 0
        _IdleBrandingST ("Idle Branding Crop ST", Vector) = (1, 1, 0, 0)
        [Enum(Contain,0,Cover,1,Blur Stage,2)] _IdleFitMode ("Idle Branding Fit Mode", Float) = 0
        _Brightness ("Screen Brightness", Range(0, 2)) = 1.0
        _Gamma ("Screen Gamma", Range(0.6, 1.6)) = 1.0
        [Toggle] _IsAVPro ("AVPro Active (Auto Flip & Gamma)", Float) = 0
        [Toggle] _AVProGammaFix ("Apply AVPro sRGB Fix", Float) = 1

        [Header(Cinema and Comfort)]
        [Enum(2D,0,3D Side by Side,1,3D Over Under,2)] _StereoMode ("Stereo 3D Mode", Float) = 0
        [Enum(Auto Fit,0,16x9,1,21x9 Cinema,2,4x3 Pillarbox,3,9x16 Vertical,4,Fill Stretch,5)] _AspectMode ("Aspect Ratio Mode", Float) = 0
        _ScreenAspect ("Screen Physical Aspect (Auto Driven)", Float) = 1.777778
        _AVProTexST ("AVPro Texture ST (Auto Driven)", Vector) = (1, 1, 0, 0)

        [Header(Curtain Overlay)]
        _CurtainMix ("Curtain Poster Overlay", Range(0, 1)) = 0

        [Header(Cover Art Card)]
        _CoverTex ("Cover Art", 2D) = "black" {}
        [Toggle] _HasCoverTex ("Has Cover", Float) = 0

        [Header(Audio Only Screen Visualizer)]
        _VisualizerMix ("Visualizer Mix (Auto Driven)", Range(0, 1)) = 0
        [Enum(Spectrum Bars,0,Radial Pulse,1,Ambient Wave,2,Synthwave Grid,3,Club Plasma,4)] _VisualizerMode ("Visualizer Style", Float) = 0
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
            half4 _IdleColor;
            float _HasIdleTex;
            float4 _IdleBrandingST;
            float _IdleFitMode;
            float _Brightness;
            float _Gamma;
            float _IsAVPro;
            float _AVProGammaFix;

            float _StereoMode;
            float _AspectMode;
            float _ScreenAspect;
            float4 _AVProTexST;

            sampler2D _CoverTex;
            float _HasCoverTex;

            float _CurtainMix;

            float _VisualizerMix;
            float _VisualizerMode;
            half4 _PrimaryColor;
            half4 _SecondaryColor;
            half4 _BackgroundColor;
            float _GlowIntensity;
            float _UseAudioLinkTheme;
            float _VRV_IsPlaying;
            float _VRV_Progress;

            // Global AudioLink texture (0.3.x & 1.x standard layout - zero hard package include required)
            // Verified against AudioLink.cginc: ALPASS_AUDIOLINK (y=0..3), ALPASS_DFT (y=4..5, 240 bins), ALPASS_THEME_COLOR0..1 (y=23)
            sampler2D _AudioTexture;
            float4 _AudioTexture_TexelSize;

            // Standalone VRChat Udon global fallback properties (prefixed strictly with _Udon per VRCShader rules)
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

            float4 GetFourBands()
            {
                float t = _Time.y;
                float4 result = float4(
                    0.18 + 0.10 * sin(t * 2.1),
                    0.15 + 0.08 * sin(t * 3.1 + 1.0),
                    0.12 + 0.07 * sin(t * 4.3 + 2.0),
                    0.10 + 0.06 * sin(t * 5.7 + 3.0)
                ) * _VRV_IsPlaying;

                if (HasAudioLink())
                {
                    float b = SampleAudioLinkPixel(float2(0.0, 0.0)).r;
                    float lm = SampleAudioLinkPixel(float2(0.0, 1.0)).r;
                    float hm = SampleAudioLinkPixel(float2(0.0, 2.0)).r;
                    float tr = SampleAudioLinkPixel(float2(0.0, 3.0)).r;
                    result = saturate(float4(b, lm, hm, tr));
                }
                else if (_UdonVRVHasLocalAudio > 0.5)
                {
                    result = saturate(_UdonVRVBands);
                }

                return result;
            }

            float GetSpectrumBin(float norm01)
            {
                float x = saturate(norm01);
                if (HasAudioLink())
                {
                    // ALPASS_DFT spans 240 bins across row y=4 (0..127) and row y=5 (128..239)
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
                float wave = 0.20 + 0.14 * sin(_Time.y * 3.2 + x * 12.0) * cos(_Time.y * 1.7 - x * 5.0);
                return saturate(wave * _VRV_IsPlaying);
            }

            float2 ApplyAspectUV(float2 uv, float aspectMode, float stereoMode, out float inBounds)
            {
                // Mode 5: Fill / Stretch (no letterboxing or pillarboxing)
                if (aspectMode > 4.5)
                {
                    inBounds = 1.0;
                    return saturate(uv);
                }

                float dstAspect = max(_ScreenAspect, 0.1);
                float targetAspect = 1.777778;

                if (aspectMode < 0.5)
                {
                    // Mode 0: Auto Fit (computes FitInside from live texture dimensions vs screen physical aspect)
                    float srcAspect = (_MainTex_TexelSize.z > 16.0 && _MainTex_TexelSize.w > 16.0)
                        ? (_MainTex_TexelSize.z / _MainTex_TexelSize.w)
                        : 1.777778;
                    if (_VRV_IsPlaying > 0.5 && _IsAVPro > 0.5 && abs(_AVProTexST.x) > 0.001 && abs(_AVProTexST.y) > 0.001)
                    {
                        srcAspect *= abs(_AVProTexST.x) / abs(_AVProTexST.y);
                    }
                    else if (_VRV_IsPlaying <= 0.5 && _HasIdleTex > 0.5 && abs(_IdleBrandingST.x) > 0.001 && abs(_IdleBrandingST.y) > 0.001)
                    {
                        srcAspect *= abs(_IdleBrandingST.x) / abs(_IdleBrandingST.y);
                    }
                    if (stereoMode > 0.5 && stereoMode < 1.5)
                    {
                        srcAspect *= 0.5;
                    }
                    else if (stereoMode > 1.5)
                    {
                        srcAspect *= 2.0;
                    }
                    targetAspect = max(srcAspect, 0.1);
                }
                else if (aspectMode < 1.5)
                {
                    // Mode 1: 16:9
                    targetAspect = 1.777778;
                }
                else if (aspectMode < 2.5)
                {
                    // Mode 2: 21:9 Cinema
                    targetAspect = 2.333333;
                }
                else if (aspectMode < 3.5)
                {
                    // Mode 3: 4:3 Pillarbox
                    targetAspect = 1.333333;
                }
                else
                {
                    // Mode 4: 9:16 Vertical
                    targetAspect = 0.5625;
                }

                float2 mapped = uv;
                if (targetAspect > dstAspect)
                {
                    // Source is wider than screen: letterbox top/bottom
                    mapped.y = (uv.y - 0.5) * (targetAspect / dstAspect) + 0.5;
                }
                else
                {
                    // Source is narrower than screen: pillarbox left/right
                    mapped.x = (uv.x - 0.5) * (dstAspect / targetAspect) + 0.5;
                }

                inBounds = step(0.0, mapped.x) * step(mapped.x, 1.0) * step(0.0, mapped.y) * step(mapped.y, 1.0);
                return saturate(mapped);
            }

            half3 SampleCurtainPoster(float2 uv, half3 idleFallbackCol)
            {
                if (_HasCoverTex > 0.5)
                {
                    half4 posterSamp = tex2Dlod(_CoverTex, float4(saturate(uv), 0.0, 0.0));
                    return lerp(_IdleColor.rgb, posterSamp.rgb, posterSamp.a);
                }
                if (_VRV_IsPlaying <= 0.5 && _HasIdleTex > 0.5)
                {
                    return idleFallbackCol;
                }
                float2 centered = (uv - 0.5) * float2(1.77778, 1.0);
                float stageGlow = exp(-dot(centered, centered) * 3.2);
                half3 gradCol = lerp(_BackgroundColor.rgb, _IdleColor.rgb, (half)saturate(uv.y));
                half3 accentTint = lerp(_PrimaryColor.rgb, _SecondaryColor.rgb, (half)saturate(uv.x));
                return gradCol + accentTint * (half)(stageGlow * 0.22);
            }

            float2 ApplyStereoUV(float2 uv, float stereoMode)
            {
                float eye = (float)unity_StereoEyeIndex;
                if (stereoMode > 1.5)
                {
                    // 3D Over-Under (Top = Left Eye, Bottom = Right Eye)
                    return float2(uv.x, uv.y * 0.5 + (1.0 - eye) * 0.5);
                }
                else if (stereoMode > 0.5)
                {
                    // 3D Side-by-Side (Left = Left Eye, Right = Right Eye)
                    return float2(uv.x * 0.5 + eye * 0.5, uv.y);
                }
                return uv;
            }

            half3 ApplyGammaAndBrightness(half3 rgb)
            {
                half3 col = max(rgb, half3(0.0, 0.0, 0.0));
                if (abs(_Gamma - 1.0) > 0.001)
                {
                    float invGamma = 1.0 / clamp(_Gamma, 0.6, 1.6);
                    float3 c3 = (float3)col;
                    float3 safeCol = max(c3, float3(1e-5, 1e-5, 1e-5));
                    float3 expVec = float3(invGamma, invGamma, invGamma);
                    float3 corrected = pow(safeCol, expVec) * step(float3(1e-5, 1e-5, 1e-5), c3);
                    col = (half3)corrected;
                }
                return col * (half)_Brightness;
            }

            float RoundedBoxSDF(float2 p, float2 b, float r)
            {
                float2 d = abs(p) - b + float2(r, r);
                return length(max(d, float2(0.0, 0.0))) + min(max(d.x, d.y), 0.0) - r;
            }

            half3 CompositeCoverArtCard(half3 visRgb, float2 uv, float4 bands, half3 colA, half3 colB)
            {
                float2 cardCenter = float2(0.5, 0.53);
                float2 q = (uv - cardCenter) * float2(1.77778, 1.0);
                float pulse = 1.0 + bands.x * 0.025;
                float2 boxHalf = float2(0.235, 0.235) * pulse;
                float cornerR = 0.032;

                float cardD = RoundedBoxSDF(q, boxHalf, cornerR);
                float shadowD = RoundedBoxSDF(q - float2(0.0, -0.020), boxHalf * 1.02, cornerR);

                // Soft drop shadow behind album card
                float shadowMask = exp(-max(shadowD, 0.0) * 14.0) * 0.65;
                visRgb *= (half)(1.0 - shadowMask);

                // Soft AudioLink-reactive accent glow around card edges
                half3 accent = lerp(colA, colB, (half)saturate(uv.x * 1.4 - 0.2));
                float glowMask = exp(-max(cardD, 0.0) * 18.0) * (0.32 + bands.x * 0.55);
                visRgb += accent * (half)(glowMask * _GlowIntensity * 0.65);

                // Cover texture sample via tex2Dlod (warning-free inside uniform branches on d3d11 & GLES3)
                float2 coverUv = (q / max(boxHalf * 2.0, float2(1e-4, 1e-4))) + 0.5;
                half4 coverCol = tex2Dlod(_CoverTex, float4(saturate(coverUv), 0.0, 0.0));
                float cardMask = 1.0 - smoothstep(-0.004, 0.004, cardD);

                // Subtle top glass sheen on the album card
                half sheen = (half)(smoothstep(0.60, 1.0, coverUv.y) * 0.065);
                visRgb = lerp(visRgb, coverCol.rgb + half3(sheen, sheen, sheen), (half)cardMask);

                // Thin luminous rim around rounded corners
                float rimMask = smoothstep(0.007, 0.0, abs(cardD)) * (0.45 + bands.y * 0.40);
                visRgb += lerp(accent, half3(1.0, 1.0, 1.0), (half)0.35) * (half)rimMask;

                return visRgb;
            }

            half3 RenderSpectrumBars(float2 uv, float4 bands, half3 colA, half3 colB)
            {
                float mirroredX = abs(uv.x - 0.5) * 2.0;
                float barCount = 32.0;
                float cell = mirroredX * barCount;
                float barIndex = floor(cell);
                float cellFrac = frac(cell);
                float binNorm = (barIndex + 0.5) / barCount;

                float amp = GetSpectrumBin(binNorm);
                float barHeight = 0.06 + amp * 0.72;

                float hMask = smoothstep(0.08, 0.18, cellFrac) * (1.0 - smoothstep(0.82, 0.92, cellFrac));
                float yCentered = abs(uv.y - 0.50) * 2.0;
                float vMask = 1.0 - smoothstep(barHeight - 0.025, barHeight + 0.015, yCentered);
                float cap = smoothstep(0.035, 0.0, abs(yCentered - barHeight - 0.03));

                half3 grad = lerp(colA, colB, (half)binNorm);
                half3 color = _BackgroundColor.rgb;

                float2 p = (uv - 0.5) * float2(1.77, 1.0);
                float halo = exp(-dot(p, p) * 2.6) * (0.20 + bands.x * 0.65);
                color += lerp(colA, colB, (half)0.35) * (half)halo;

                float horizon = smoothstep(0.008, 0.0, abs(uv.y - 0.50)) * (0.35 + bands.y * 0.65);
                color += grad * (half)(horizon * 0.6);

                color += grad * (half)(hMask * vMask * _GlowIntensity * (0.85 + 0.45 * yCentered));
                color += lerp(grad, half3(1.0, 1.0, 1.0), (half)0.5) * (half)(hMask * cap * 0.9);

                return color;
            }

            half3 RenderRadialPulse(float2 uv, float4 bands, half3 colA, half3 colB)
            {
                float2 p = (uv - 0.5) * float2(1.777, 1.0);
                float r = length(p);
                // Guard atan2(0,0) which produces NaN on Quest GLES3 and iOS Metal GPUs
                float angle = r > 1e-5 ? atan2(p.y, p.x) : 0.0;
                float normAngle = abs(angle) / 3.14159265;

                float spec = GetSpectrumBin(normAngle);
                float baseRadius = 0.20 + bands.x * 0.08;
                float outerRadius = baseRadius + spec * 0.24;

                float ringCore = smoothstep(0.018, 0.0, abs(r - baseRadius));
                float radialBars = step(baseRadius, r) * (1.0 - smoothstep(outerRadius - 0.012, outerRadius + 0.012, r));
                float angularTicks = smoothstep(0.15, 0.35, abs(sin(angle * 24.0)));

                half3 grad = lerp(colA, colB, (half)normAngle);
                half3 color = _BackgroundColor.rgb;
                color += colA * (half)(exp(-r * 3.5) * (0.25 + bands.x * 0.75));
                color += grad * (half)(radialBars * angularTicks * _GlowIntensity);
                color += lerp(colA, half3(1.0, 1.0, 1.0), (half)0.4) * (half)(ringCore * (0.9 + bands.z * 0.8));

                float innerWave = smoothstep(0.014, 0.0, abs(p.y - sin(p.x * 26.0 + _Time.y * 5.0) * (0.02 + bands.y * 0.08))) * step(r, baseRadius * 0.85);
                color += colB * (half)(innerWave * _GlowIntensity);
                return color;
            }

            half3 RenderAmbientWave(float2 uv, float4 bands, half3 colA, half3 colB)
            {
                half3 color = _BackgroundColor.rgb;
                float t = _Time.y;

                float y1 = 0.5 + sin(uv.x * 8.0 + t * 2.2) * (0.06 + bands.x * 0.22) + (GetSpectrumBin(uv.x) - 0.3) * 0.14;
                float y2 = 0.5 + cos(uv.x * 13.0 - t * 3.1) * (0.05 + bands.y * 0.18);
                float y3 = 0.5 + sin(uv.x * 21.0 + t * 4.4) * (0.03 + bands.w * 0.14);

                float w1 = exp(-abs(uv.y - y1) * 18.0);
                float w2 = exp(-abs(uv.y - y2) * 24.0);
                float w3 = exp(-abs(uv.y - y3) * 32.0);

                color += colA * (half)(w1 * _GlowIntensity);
                color += lerp(colA, colB, (half)0.5) * (half)(w2 * _GlowIntensity * 0.85);
                color += colB * (half)(w3 * _GlowIntensity * 0.75);
                return color;
            }

            half3 RenderSynthwaveGrid(float2 uv, float4 bands, half3 colA, half3 colB)
            {
                float t = _Time.y;
                float horizonY = 0.47;
                half3 color = _BackgroundColor.rgb;

                if (uv.y >= horizonY)
                {
                    // Twilight sky gradient
                    float skyT = saturate((uv.y - horizonY) / max(1.0 - horizonY, 0.001));
                    half3 skyLow = lerp(_BackgroundColor.rgb, colB * (half)0.45, (half)0.65);
                    half3 skyHigh = _BackgroundColor.rgb * (half)0.65;
                    color = lerp(skyLow, skyHigh, (half)pow(max(skyT, 1e-4), 0.75));

                    // Subtle twinkling procedural starfield in upper sky
                    float2 starGrid = uv * float2(96.0, 54.0);
                    float2 starCell = floor(starGrid);
                    float starHash = frac(sin(dot(starCell, float2(127.1, 311.7))) * 43758.5453);
                    if (starHash > 0.985)
                    {
                        float2 cellFrac = frac(starGrid) - 0.5;
                        float starDot = smoothstep(0.28, 0.05, length(cellFrac));
                        float twinkle = 0.55 + 0.45 * sin(t * 2.8 + starHash * 62.83);
                        color += lerp(colA, half3(1.0, 1.0, 1.0), (half)0.7) * (half)(starDot * twinkle * skyT * 0.75);
                    }

                    // Beat-reactive synthwave sun with horizontal retro scanline slices
                    float2 sunCenter = float2(0.5, horizonY + 0.17);
                    float2 sunP = (uv - sunCenter) * float2(1.77778, 1.0);
                    float sunDist = length(sunP);
                    float sunRadius = 0.215 + bands.x * 0.032;

                    float sunHalo = exp(-sunDist * 4.2) * (0.35 + bands.x * 0.55);
                    color += lerp(colB, colA, (half)0.45) * (half)(sunHalo * _GlowIntensity * 0.85);

                    float sunMask = 1.0 - smoothstep(sunRadius - 0.006, sunRadius + 0.006, sunDist);
                    float sunNormY = saturate((sunP.y + sunRadius) / max(sunRadius * 2.0, 0.001));
                    float sliceMask = 1.0;
                    if (sunNormY < 0.60)
                    {
                        float stripePhase = frac((0.60 - sunNormY) * 18.0 - t * 0.45);
                        float gapWidth = lerp(0.46, 0.10, saturate(sunNormY / 0.60));
                        sliceMask = smoothstep(gapWidth - 0.06, gapWidth + 0.06, stripePhase);
                    }

                    half3 sunTop = lerp(colA, half3(1.0, 0.96, 0.82), (half)0.55);
                    half3 sunCol = lerp(colB, sunTop, (half)sunNormY);
                    color = lerp(color, sunCol * (half)(0.95 + bands.y * 0.35), (half)(sunMask * sliceMask));

                    // Audio-reactive spectrum ridge silhouette along the horizon
                    float ridgeX = abs(uv.x - 0.5) * 2.0;
                    float ridgeSpec = GetSpectrumBin(ridgeX);
                    float ridgeH = 0.015 + ridgeSpec * 0.16 * (0.45 + 0.55 * smoothstep(0.0, 0.35, ridgeX));
                    float ridgeY = horizonY + ridgeH;
                    float inRidge = 1.0 - smoothstep(ridgeY - 0.005, ridgeY + 0.005, uv.y);
                    float ridgeRim = smoothstep(0.012, 0.0, abs(uv.y - ridgeY));
                    color = lerp(color, _BackgroundColor.rgb * (half)0.85, (half)(inRidge * 0.85));
                    color += lerp(colA, colB, (half)ridgeX) * (half)(ridgeRim * _GlowIntensity * (0.85 + bands.z * 0.6));
                }
                else
                {
                    // Perspective scrolling neon grid floor
                    float dy = max(horizonY - uv.y, 0.012);
                    float z = 0.22 / dy;
                    float px = (uv.x - 0.5) * z * 2.4;
                    float pz = z + t * (1.85 + bands.x * 0.85);

                    float gx = abs(frac(px) - 0.5);
                    float gz = abs(frac(pz) - 0.5);

                    float lineW = clamp(0.025 + z * 0.006, 0.025, 0.14);
                    float lineX = 1.0 - smoothstep(0.5 - lineW, 0.5, gx);
                    float lineZ = 1.0 - smoothstep(0.5 - lineW, 0.5, gz);
                    float grid = max(lineX, lineZ);

                    float distFade = exp(-z * 0.11);
                    float floorGrad = saturate(1.0 - dy * 2.2);
                    color = lerp(_BackgroundColor.rgb, colB * (half)0.22, (half)(floorGrad * 0.75));

                    half3 gridCol = lerp(colA, colB, (half)saturate(abs(uv.x - 0.5) * 1.6));
                    float beatPulse = 0.80 + bands.x * 0.55 + bands.y * 0.25;
                    color += gridCol * (half)(grid * distFade * _GlowIntensity * beatPulse);

                    float reflectX = exp(-abs(uv.x - 0.5) * 9.0) * floorGrad;
                    color += lerp(colB, colA, (half)0.5) * (half)(reflectX * (0.20 + bands.x * 0.35));
                }

                // Glowing horizon seam
                float horizonGlow = exp(-abs(uv.y - horizonY) * 42.0) * (0.65 + bands.x * 0.75);
                color += lerp(colA, colB, (half)0.5) * (half)(horizonGlow * _GlowIntensity);

                return color;
            }

            half3 RenderClubPlasma(float2 uv, float4 bands, half3 colA, half3 colB)
            {
                float t = _Time.y;
                float2 p = (uv - 0.5) * float2(1.77778, 1.0);

                // AudioLink-reactive club plasma haze backdrop
                float pl1 = sin(p.x * 3.8 + t * 1.3 + bands.x * 1.5);
                float pl2 = cos(p.y * 4.4 - t * 1.1 + bands.y * 1.4);
                float pl3 = sin((p.x + p.y) * 3.2 + t * 1.7);
                float pl4 = cos(length(p) * 5.0 - t * 2.1 - bands.x * 2.2);
                float plasma = saturate(0.5 + 0.16 * (pl1 + pl2 + pl3 + pl4));

                half3 colC = lerp(colA, colB, (half)0.5) + half3(0.12, 0.12, 0.12);
                half3 color = lerp(_BackgroundColor.rgb, lerp(colA, colB, (half)plasma), (half)(0.30 + bands.x * 0.35));

                // Left & right overhead laser fan emitters (y=1.03 ensures d.y <= -0.03, safe for atan2 on GLES3)
                float2 dL = (uv - float2(0.16, 1.03)) * float2(1.77778, 1.0);
                float2 dR = (uv - float2(0.84, 1.03)) * float2(1.77778, 1.0);
                float distL = length(dL);
                float distR = length(dR);
                float angL = atan2(dL.y, dL.x);
                float angR = atan2(dR.y, dR.x);

                float sweepL = sin(t * 1.35) * 0.45 + bands.y * 0.18;
                float sweepR = -sin(t * 1.35 + 0.6) * 0.45 - bands.z * 0.18;

                float fanL = pow(max(abs(cos((angL + sweepL) * 7.0)), 1e-4), 18.0);
                float fanR = pow(max(abs(cos((angR + sweepR) * 7.0)), 1e-4), 18.0);

                float specL = 0.45 + 0.95 * GetSpectrumBin(saturate(abs(angL + 1.570796) * 0.6));
                float specR = 0.45 + 0.95 * GetSpectrumBin(saturate(abs(angR + 1.570796) * 0.6));
                float attenL = exp(-distL * 0.85) * smoothstep(0.0, 0.18, 1.0 - uv.y);
                float attenR = exp(-distR * 0.85) * smoothstep(0.0, 0.18, 1.0 - uv.y);

                color += colA * (half)(fanL * attenL * specL * (0.55 + bands.x * 0.95) * _GlowIntensity);
                color += colB * (half)(fanR * attenR * specR * (0.55 + bands.z * 0.95) * _GlowIntensity);

                // Center top treble strobe laser fan
                float2 dC = (uv - float2(0.50, 1.04)) * float2(1.77778, 1.0);
                float distC = length(dC);
                float angC = atan2(dC.y, dC.x);
                float sweepC = cos(t * 2.1) * 0.35;
                float fanC = pow(max(abs(cos((angC + sweepC) * 11.0)), 1e-4), 24.0);
                float attenC = exp(-distC * 1.05);
                color += colC * (half)(fanC * attenC * (0.25 + bands.w * 1.15) * _GlowIntensity);

                // Bass floor bounce glow + emitter lens flares
                float floorBounce = exp(-uv.y * 5.2) * (0.22 + bands.x * 0.72);
                color += lerp(colA, colB, (half)uv.x) * (half)(floorBounce * _GlowIntensity * 0.8);

                float flareL = exp(-distL * 9.5) * (0.65 + bands.x * 0.6);
                float flareR = exp(-distR * 9.5) * (0.65 + bands.z * 0.6);
                color += lerp(colA, half3(1.0, 1.0, 1.0), (half)0.55) * (half)flareL;
                color += lerp(colB, half3(1.0, 1.0, 1.0), (half)0.55) * (half)flareR;

                return color;
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float visMix = saturate(_VisualizerMix);
                float curtainMix = saturate(_CurtainMix);
                half3 videoRgb = _IdleColor.rgb;

                // Skip 1080p video texture fetch entirely when audio visualizer is fully active
                if (visMix < 0.999)
                {
                    if (_VRV_IsPlaying > 0.5)
                    {
                        float inBounds = 1.0;
                        float2 vidUv = ApplyAspectUV(i.uv, _AspectMode, _StereoMode, inBounds);
                        vidUv = ApplyStereoUV(vidUv, _StereoMode);

                        if (_IsAVPro > 0.5)
                        {
                            if (_AVProTexST.y < -0.001)
                            {
                                // VRChat VRCAVProVideoScreen already encodes the D3D11 vertical flip
                                // (negative Y scale) and any stride crop in _MainTex_ST. Apply once.
                                vidUv = vidUv * _AVProTexST.xy + _AVProTexST.zw;
                            }
                            else
                            {
                                #if UNITY_UV_STARTS_AT_TOP
                                vidUv.y = 1.0 - vidUv.y;
                                #endif
                                if (abs(_AVProTexST.x) > 0.001 && abs(_AVProTexST.y) > 0.001)
                                {
                                    vidUv = vidUv * _AVProTexST.xy + _AVProTexST.zw;
                                }
                            }
                        }

                        half4 vidCol = tex2D(_MainTex, vidUv);
                        #if !UNITY_COLORSPACE_GAMMA
                        if (_IsAVPro > 0.5 && _AVProGammaFix > 0.5)
                        {
                            vidCol.rgb = GammaToLinearSpace(vidCol.rgb);
                        }
                        #endif

                        half3 maskedVid = vidCol.rgb * (half)inBounds;
                        videoRgb = lerp(_IdleColor.rgb, maskedVid, (half)saturate(_VRV_IsPlaying));
                    }
                    else if (_HasIdleTex > 0.5)
                    {
                        float dstAspect = max(_ScreenAspect, 0.1);
                        float idleSrcAspect = (_MainTex_TexelSize.z > 16.0 && _MainTex_TexelSize.w > 16.0)
                            ? (_MainTex_TexelSize.z / _MainTex_TexelSize.w)
                            : 1.777778;
                        if (abs(_IdleBrandingST.x) > 0.001 && abs(_IdleBrandingST.y) > 0.001)
                        {
                            idleSrcAspect *= abs(_IdleBrandingST.x) / abs(_IdleBrandingST.y);
                        }
                        idleSrcAspect = max(idleSrcAspect, 0.1);

                        if (_IdleFitMode >= 0.5 && _IdleFitMode < 1.5)
                        {
                            // Cover (Full-Bleed): fill entire screen edge-to-edge without black bars
                            float2 covUv = i.uv;
                            if (idleSrcAspect > dstAspect)
                            {
                                covUv.x = (i.uv.x - 0.5) * (dstAspect / idleSrcAspect) + 0.5;
                            }
                            else
                            {
                                covUv.y = (i.uv.y - 0.5) * (idleSrcAspect / dstAspect) + 0.5;
                            }
                            float2 safeCov = lerp(float2(0.002, 0.002), float2(0.998, 0.998), saturate(covUv));
                            videoRgb = tex2D(_MainTex, safeCov * _IdleBrandingST.xy + _IdleBrandingST.zw).rgb;
                        }
                        else
                        {
                            float inBounds = 1.0;
                            float2 idleUv = ApplyAspectUV(i.uv, 0.0, 0.0, inBounds);
                            idleUv = lerp(float2(0.002, 0.002), float2(0.998, 0.998), idleUv);
                            idleUv = idleUv * _IdleBrandingST.xy + _IdleBrandingST.zw;
                            half4 idleCol = tex2D(_MainTex, idleUv);
                            half3 idleBg = _IdleColor.rgb;
                            if (_IdleFitMode >= 1.5 && inBounds < 0.999)
                            {
                                float2 covUv = i.uv;
                                if (idleSrcAspect > dstAspect)
                                {
                                    covUv.x = (i.uv.x - 0.5) * (dstAspect / idleSrcAspect) + 0.5;
                                }
                                else
                                {
                                    covUv.y = (i.uv.y - 0.5) * (idleSrcAspect / dstAspect) + 0.5;
                                }
                                float2 bOff = float2(0.026, 0.032);
                                float2 c1 = clamp(covUv + float2( bOff.x,  bOff.y), float2(0.015, 0.015), float2(0.985, 0.985));
                                float2 c2 = clamp(covUv + float2(-bOff.x,  bOff.y), float2(0.015, 0.015), float2(0.985, 0.985));
                                float2 c3 = clamp(covUv + float2( bOff.x, -bOff.y), float2(0.015, 0.015), float2(0.985, 0.985));
                                float2 c4 = clamp(covUv + float2(-bOff.x, -bOff.y), float2(0.015, 0.015), float2(0.985, 0.985));
                                half3 amb = (
                                    tex2D(_MainTex, c1 * _IdleBrandingST.xy + _IdleBrandingST.zw).rgb +
                                    tex2D(_MainTex, c2 * _IdleBrandingST.xy + _IdleBrandingST.zw).rgb +
                                    tex2D(_MainTex, c3 * _IdleBrandingST.xy + _IdleBrandingST.zw).rgb +
                                    tex2D(_MainTex, c4 * _IdleBrandingST.xy + _IdleBrandingST.zw).rgb
                                ) * (half)0.25;
                                idleBg = amb * (half)0.74 + _IdleColor.rgb * (half)0.18;
                            }
                            videoRgb = lerp(idleBg, idleCol.rgb, (half)inBounds);
                        }
                    }
                }

                // Fast exit when regular video is showing (saves Quest/iOS ALU cycles)
                if (visMix <= 0.001)
                {
                    if (curtainMix > 0.001)
                    {
                        half3 curtainPosterCol = SampleCurtainPoster(i.uv, videoRgb);
                        videoRgb = lerp(videoRgb, curtainPosterCol, (half)curtainMix);
                    }
                    return half4(ApplyGammaAndBrightness(videoRgb), 1.0);
                }

                // ---- Audio-Only Screen Visualizer (5 Modes) ----
                float4 bands = GetFourBands();
                half3 colA = _PrimaryColor.rgb;
                half3 colB = _SecondaryColor.rgb;

                if (_UseAudioLinkTheme > 0.5 && HasAudioLink())
                {
                    half3 theme0 = SampleAudioLinkPixel(float2(0.0, 23.0)).rgb;
                    half3 theme1 = SampleAudioLinkPixel(float2(1.0, 23.0)).rgb;
                    if (dot(theme0, half3(1.0, 1.0, 1.0)) > 0.05) colA = theme0;
                    if (dot(theme1, half3(1.0, 1.0, 1.0)) > 0.05) colB = theme1;
                }

                half3 visRgb;
                if (_VisualizerMode < 0.5)
                {
                    visRgb = RenderSpectrumBars(i.uv, bands, colA, colB);
                }
                else if (_VisualizerMode < 1.5)
                {
                    visRgb = RenderRadialPulse(i.uv, bands, colA, colB);
                }
                else if (_VisualizerMode < 2.5)
                {
                    visRgb = RenderAmbientWave(i.uv, bands, colA, colB);
                }
                else if (_VisualizerMode < 3.5)
                {
                    visRgb = RenderSynthwaveGrid(i.uv, bands, colA, colB);
                }
                else
                {
                    visRgb = RenderClubPlasma(i.uv, bands, colA, colB);
                }

                if (_HasCoverTex > 0.5)
                {
                    visRgb = CompositeCoverArtCard(visRgb, i.uv, bands, colA, colB);
                }

                if (i.uv.y < 0.022)
                {
                    float progFill = step(i.uv.x, _VRV_Progress);
                    half3 barCol = lerp(half3(0.15, 0.17, 0.22), lerp(colA, colB, (half)i.uv.x), (half)progFill);
                    visRgb = lerp(visRgb, barCol * (half)1.15, (half)0.85);
                }

                half3 finalRgb = lerp(videoRgb, visRgb, (half)visMix);
                if (curtainMix > 0.001)
                {
                    half3 curtainPosterCol = SampleCurtainPoster(i.uv, videoRgb);
                    finalRgb = lerp(finalRgb, curtainPosterCol, (half)curtainMix);
                }
                return half4(ApplyGammaAndBrightness(finalRgb), 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
