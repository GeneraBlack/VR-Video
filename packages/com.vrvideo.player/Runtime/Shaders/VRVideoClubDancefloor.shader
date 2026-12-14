Shader "VRVideo/ClubDancefloor"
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

        [Header(Modular Glass Matrix Deck)]
        _BaseColor ("Dark Glass Base Color", Color) = (0.016, 0.020, 0.030, 1.0)
        _GroutColor ("Titanium Grout Color", Color) = (0.055, 0.062, 0.078, 1.0)
        _GroutWidth ("Grout Line Width", Range(0.02, 0.16)) = 0.065
        _GlassGloss ("Beveled Glass Specular", Range(0, 1.5)) = 0.45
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

            half4 _BaseColor;
            half4 _GroutColor;
            float _GroutWidth;
            float _GlassGloss;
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

                // Subtle idle breathing shimmer so the LED dancefloor looks alive in Edit Mode & idle state
                return float4(
                    0.34 + 0.16 * sin(t * 1.55 + phase),
                    0.26 + 0.14 * cos(t * 2.05 + phase * 1.2),
                    0.22 + 0.11 * sin(t * 2.65 - phase * 0.7),
                    0.18 + 0.09 * cos(t * 3.30 + phase * 1.5)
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

                return saturate(0.28 + 0.22 * (0.5 + 0.5 * sin(t * 2.0 - x * 7.5 + phase)));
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

                // 8x8 crisp sub-tiles per 4m x 4m modular deck
                float2 grid = frac(i.uv) * 8.0;
                float2 tileId = floor(clamp(grid, 0.0, 7.999));
                float2 tileUv = frac(grid);

                // Glossy dark-titanium grout lines & beveled glass edge frame
                float gw = clamp(_GroutWidth, 0.02, 0.16);
                float edgeDistX = min(tileUv.x, 1.0 - tileUv.x);
                float edgeDistY = min(tileUv.y, 1.0 - tileUv.y);
                float minEdge = min(edgeDistX, edgeDistY);

                float glassMask = smoothstep(gw * 0.65, gw, minEdge);
                float bevelEdge = smoothstep(gw * 0.55, gw * 1.05, minEdge) * (1.0 - smoothstep(gw * 1.05, gw * 1.85, minEdge));

                // Inner frosted LED tile diffuser profile
                float2 subP = (tileUv - 0.5) * 2.0;
                float subR = length(subP);
                float diffuser = saturate(1.0 - subR * subR * 0.35);
                float innerBorderGlow = smoothstep(gw * 1.9, gw * 0.95, minEdge) * glassMask;

                // Subtle view-dependent glass Fresnel gloss as players walk across the floor
                float nLenSq = dot(i.normalWS, i.normalWS);
                float3 n = nLenSq > 1e-8 ? (i.normalWS * rsqrt(nLenSq)) : float3(0.0, 1.0, 0.0);
                float3 toCam = _WorldSpaceCameraPos.xyz - i.worldPos;
                float camLenSq = dot(toCam, toCam);
                float3 viewDir = camLenSq > 1e-8 ? (toCam * rsqrt(camLenSq)) : float3(0.0, 1.0, 0.0);
                float viewFresnel = pow(max(1.0 - abs(dot(n, viewDir)), 1e-4), 3.0) * _GlassGloss;

                // Tile-centered polar & diagonal coordinates for reactive patterns
                float2 tileCenter = (tileId + 0.5) / 8.0 - 0.5;
                float radial = length(tileCenter) * 2.0; // 0 at center, ~1.24 at corners
                float diagSum = (tileId.x + tileId.y) / 14.0;
                float diagDiff = (tileId.x - tileId.y + 7.0) / 14.0;
                float checker = fmod(tileId.x + tileId.y, 2.0);

                // Radial kick-drum bass shockwave expanding outward from deck center
                float ringPhase = frac(radial * 0.72 - t * 0.58 - phase * 0.15);
                float shockwave = exp(-pow(max(min(ringPhase, 1.0 - ringPhase) * 3.8, 1e-4), 2.0));
                float radialSpec = SampleClubSpectrum(saturate(radial * 0.78), t, phase);
                float bassRing = shockwave * (0.42 + bass * 1.15) + radialSpec * 0.45;

                // Diagonal synthwave chases driven by mids/highs
                float chaseA = 0.5 + 0.5 * sin(diagSum * 12.56637 - t * 2.4 + phase);
                float chaseB = 0.5 + 0.5 * cos(diagDiff * 12.56637 + t * 2.0 - phase);
                float synthChase = pow(max(chaseA, 1e-4), 3.0) * (0.35 + lowMid * 0.85)
                                 + pow(max(chaseB, 1e-4), 3.5) * (0.25 + highMid * 0.75);

                half3 tileCol = lerp(colA, colB, (half)saturate(radial * 0.75));
                float tileEnergy = 0.20;

                if (_VRV_ClubMode < 0.5)
                {
                    // 0: Auto - radial bass shockwave + diagonal synthwave shimmer
                    float palT = saturate(radial * 0.65 + 0.25 * sin(t * 0.55 + diagSum * 4.0 + phase));
                    tileCol = lerp(colA, colB, (half)palT);
                    tileEnergy = 0.18 + bassRing * 0.78 + synthChase * 0.45;
                }
                else if (_VRV_ClubMode < 1.5)
                {
                    // 1: Rave - high-energy kick rings + fast diagonal chases + treble checker pop
                    float palT = saturate(0.5 + 0.5 * sin(diagSum * 6.2831853 - t * 1.6 + phase));
                    tileCol = lerp(colA, colB, (half)palT);
                    float checkerPop = checker * treble * 0.65;
                    tileEnergy = 0.24 + bassRing * 0.98 + synthChase * 0.65 + checkerPop;
                }
                else if (_VRV_ClubMode < 2.5)
                {
                    // 2: Laser - crisp neon diagonal scanlines + glowing deck crosshairs on smoked glass
                    float scan1 = exp(-pow(max(abs(frac(diagSum - t * 0.45 + phase * 0.2) - 0.5) * 6.0, 1e-4), 2.0));
                    float scan2 = exp(-pow(max(abs(frac(diagDiff + t * 0.38 - phase * 0.2) - 0.5) * 6.0, 1e-4), 2.0));
                    float crosshair = (abs(tileCenter.x) < 0.08 || abs(tileCenter.y) < 0.08) ? 1.0 : 0.0;
                    tileCol = colA * (half)(scan1 + crosshair * 0.45) + colB * (half)scan2;
                    tileEnergy = 0.12 + (scan1 + scan2) * (0.65 + highMid * 0.85) + crosshair * (0.20 + bass * 0.60);
                }
                else if (_VRV_ClubMode < 3.5)
                {
                    // 3: Chill - smooth slow radial aurora waves
                    float aurora = 0.5 + 0.5 * sin(radial * 4.2 - t * 0.55 + diagSum * 3.0 + phase);
                    tileCol = lerp(colA, colB, (half)aurora);
                    tileEnergy = 0.22 + aurora * 0.35 + bass * 0.30 + lowMid * 0.18;
                }
                else
                {
                    // 4: Strobe - alternating checkerboard kick blinder, comfort-clamped under StrobeSafe
                    float stepBeat = step(0.5, frac(t * 3.8 + phase * 0.25));
                    float altCheck = lerp(checker, 1.0 - checker, stepBeat);
                    float rawStrobe = 0.14 + altCheck * (0.55 + bass * 0.90 + treble * 0.50);
                    float safeFlow = 0.26 + 0.24 * (0.5 + 0.5 * sin(diagSum * 6.2831853 - t * 0.95 + phase)) + bassRing * 0.32;
                    tileEnergy = lerp(rawStrobe, safeFlow, strobeSafe);
                    half3 rawCol = lerp(lerp(colA, colB, (half)altCheck), half3(1.0, 0.98, 1.0), (half)(altCheck * 0.45));
                    half3 safeCol = lerp(colA, colB, (half)(0.5 + 0.5 * sin(radial * 3.0 + t * 0.45 + phase)));
                    tileCol = lerp(rawCol, safeCol, (half)strobeSafe);
                }

                if (strobeSafe > 0.001)
                {
                    tileEnergy = lerp(tileEnergy, min(tileEnergy, 0.92), strobeSafe);
                }

                // Combine dark smoked glass, LED emission, inner bevel rim, titanium grout, and glass sheen
                half3 ledGlow = tileCol * (half)(tileEnergy * (0.72 * diffuser + 0.45 * innerBorderGlow) * intensity);
                half3 glassSurface = _BaseColor.rgb + ledGlow;
                half3 groutSurface = _GroutColor.rgb + tileCol * (half)(bevelEdge * tileEnergy * 0.28 * intensity);
                half3 combined = lerp(groutSurface, glassSurface, (half)glassMask);

                // Glossy bevel specular highlight + subtle VR grazing glass reflection
                half3 glossCol = lerp(half3(0.45, 0.50, 0.58), tileCol, (half)0.45);
                combined += glossCol * (half)((bevelEdge * 0.22 + viewFresnel * 0.24) * (0.45 + 0.55 * intensity));

                return half4(combined, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
