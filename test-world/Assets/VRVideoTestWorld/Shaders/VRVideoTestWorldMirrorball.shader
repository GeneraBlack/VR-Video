Shader "VRVideoTestWorld/Mirrorball"
{
    Properties
    {
        [Header(Disco Mirrorball Optics)]
        _BaseColor ("Mirror Chrome Base", Color) = (0.07, 0.09, 0.14, 1.0)
        _GroutColor ("Facet Gap Color", Color) = (0.015, 0.018, 0.025, 1.0)
        _ColorA ("Cyan Glint Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _ColorB ("Magenta Glint Color", Color) = (1.0, 0.14, 0.70, 1.0)
        _ColorWarm ("Warm White Glint Color", Color) = (1.0, 0.94, 0.84, 1.0)
        _FacetRows ("Facet Latitude Rows", Range(8, 36)) = 20
        _GroutWidth ("Facet Gap Width", Range(0.02, 0.22)) = 0.085
        _RotationSpeed ("Spin Speed", Range(-2.0, 2.0)) = 0.42
        _GlintSharpness ("Specular Sharpness", Range(8.0, 96.0)) = 36.0
        _Intensity ("Glint Intensity", Range(0.2, 3.0)) = 1.65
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
                float3 objPos : TEXCOORD1;
                float3 objNormal : TEXCOORD2;
                float3 worldPos : TEXCOORD3;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            half4 _BaseColor;
            half4 _GroutColor;
            half4 _ColorA;
            half4 _ColorB;
            half4 _ColorWarm;
            float _FacetRows;
            float _GroutWidth;
            float _RotationSpeed;
            float _GlintSharpness;
            float _Intensity;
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
                o.objPos = v.vertex.xyz;
                o.objNormal = v.normal;
                o.worldPos = mul(unity_ObjectToWorld, v.vertex).xyz;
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
                    0.34 + 0.16 * sin(t * 1.45),
                    0.28 + 0.14 * cos(t * 1.95),
                    0.24 + 0.12 * sin(t * 2.55),
                    0.22 + 0.12 * cos(t * 3.25)
                );
            }

            float2 Hash22(float2 p)
            {
                float3 p3 = frac(float3(p.xyx) * float3(0.1031, 0.1030, 0.0973));
                p3 += dot(p3, p3.yzx + 33.33);
                return frac((p3.xx + p3.yz) * p3.zy);
            }

            half SpecularGlint(float3 reflDir, float3 lightDir, float sharpness)
            {
                float ndl = max(dot(reflDir, normalize(lightDir)), 0.0);
                return (half)(pow(max(ndl, 1e-4), sharpness) * step(1e-4, ndl));
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float t = _Time.y;
                float4 bands = SampleClubBands(t);
                float bass = bands.x;
                float lowMid = bands.y;
                float highMid = bands.z;
                float treble = bands.w;

                half3 colA = _ColorA.rgb;
                half3 colB = _ColorB.rgb;
                if (_UseAudioLinkTheme > 0.5 && HasAudioLink())
                {
                    half3 theme0 = SampleAudioLinkPixel(float2(0.0, 23.0)).rgb;
                    half3 theme1 = SampleAudioLinkPixel(float2(1.0, 23.0)).rgb;
                    if (dot(theme0, half3(1.0, 1.0, 1.0)) > 0.05) colA = lerp(colA, theme0, (half)0.75);
                    if (dot(theme1, half3(1.0, 1.0, 1.0)) > 0.05) colB = lerp(colB, theme1, (half)0.75);
                }

                // Derive spherical angles (theta, phi) cleanly from object-space surface direction
                float pLenSq = dot(i.objPos, i.objPos);
                float3 sphereDir = pLenSq > 1e-8 ? (i.objPos * rsqrt(pLenSq)) : i.objNormal;
                float sLenSq = dot(sphereDir, sphereDir);
                sphereDir = sLenSq > 1e-8 ? (sphereDir * rsqrt(sLenSq)) : float3(0.0, 1.0, 0.0);

                float lat = asin(clamp(sphereDir.y, -0.9999, 0.9999));
                float lon = atan2(sphereDir.z, sphereDir.x) + t * _RotationSpeed;

                float rows = max(floor(_FacetRows + 0.5), 8.0);
                float vNorm = saturate(lat / 3.14159265 + 0.5);
                float rowId = clamp(floor(vNorm * rows), 0.0, rows - 1.0);
                float rowCenterLat = ((rowId + 0.5) / rows - 0.5) * 3.14159265;

                // Scale longitudinal columns by cos(lat) so facets remain crisp squares from equator to poles
                float cols = max(floor(2.0 * rows * cos(rowCenterLat) + 0.5), 6.0);
                float uNorm = frac(lon / 6.283185307);
                float colId = floor(uNorm * cols);

                float2 cellUv = float2(frac(uNorm * cols), frac(vNorm * rows));
                float gw = clamp(_GroutWidth, 0.02, 0.22);
                float minEdge = min(min(cellUv.x, 1.0 - cellUv.x), min(cellUv.y, 1.0 - cellUv.y));
                float mirrorMask = smoothstep(gw * 0.65, gw * 1.15, minEdge);
                float bevelMask = smoothstep(gw * 0.50, gw * 1.0, minEdge) * (1.0 - smoothstep(gw * 1.0, gw * 1.75, minEdge));

                // Reconstruct rotated faceted normal in object space with subtle per-tile random tilt
                float colCenterLon = ((colId + 0.5) / cols) * 6.283185307 - t * _RotationSpeed;
                float cosLat = cos(rowCenterLat);
                float3 facetObj = float3(
                    cosLat * cos(colCenterLon),
                    sin(rowCenterLat),
                    cosLat * sin(colCenterLon)
                );

                float2 tileRand = Hash22(float2(rowId + 17.0, colId + 31.0));
                float3 tangentObj = float3(-sin(colCenterLon), 0.0, cos(colCenterLon));
                float3 bitangentObj = cross(facetObj, tangentObj);
                facetObj += tangentObj * ((tileRand.x - 0.5) * 0.22) + bitangentObj * ((tileRand.y - 0.5) * 0.22);

                float3 facetWS = mul((float3x3)unity_ObjectToWorld, facetObj);
                float fLenSq = dot(facetWS, facetWS);
                facetWS = fLenSq > 1e-8 ? (facetWS * rsqrt(fLenSq)) : float3(0.0, 1.0, 0.0);

                float3 toCam = _WorldSpaceCameraPos.xyz - i.worldPos;
                float camLenSq = dot(toCam, toCam);
                float3 viewDir = camLenSq > 1e-8 ? (toCam * rsqrt(camLenSq)) : float3(0.0, 0.0, 1.0);
                float3 reflDir = reflect(-viewDir, facetWS);

                // Virtual rotating club spotlights reflected across the faceted sphere
                float spinA = t * 0.85;
                float spinB = -t * 0.72;
                float3 lightCyan1 = float3(cos(spinA), 0.35, sin(spinA));
                float3 lightCyan2 = float3(cos(spinA + 3.14159), -0.25, sin(spinA + 3.14159));
                float3 lightMag1  = float3(cos(spinB + 1.1), 0.48, sin(spinB + 1.1));
                float3 lightMag2  = float3(cos(spinB - 2.0), -0.35, sin(spinB - 2.0));
                float3 lightWarm  = float3(0.32 * sin(t * 0.5), 0.88, 0.32 * cos(t * 0.5));

                float sharp = clamp(_GlintSharpness, 8.0, 96.0);
                half glintC = SpecularGlint(reflDir, lightCyan1, sharp) + SpecularGlint(reflDir, lightCyan2, sharp * 0.85);
                half glintM = SpecularGlint(reflDir, lightMag1, sharp) + SpecularGlint(reflDir, lightMag2, sharp * 0.85);
                half glintW = SpecularGlint(reflDir, lightWarm, sharp * 1.15);

                // Per-facet diamond sparkle modulated by treble + slow phase shimmer
                float sparkleWave = pow(max(0.5 + 0.5 * sin(t * 3.8 + tileRand.x * 25.13 + tileRand.y * 19.7), 1e-4), 10.0);
                half sparkle = (half)(sparkleWave * (0.35 + treble * 1.35));

                // Horizon club reflection gradient so dark tiles still read like polished chrome
                float horizon = exp(-abs(reflDir.y) * 4.2);
                half3 envTint = lerp(colA, colB, (half)(0.5 + 0.5 * sin(reflDir.x * 2.5 + t * 0.9)));
                half3 mirrorBase = _BaseColor.rgb + envTint * (half)(horizon * (0.20 + lowMid * 0.32));

                float energy = clamp(_Intensity, 0.2, 3.0) * (0.70 + bass * 0.85 + highMid * 0.30);
                half3 glintSum = colA * glintC * (half)(1.15 * energy)
                               + colB * glintM * (half)(1.15 * energy)
                               + _ColorWarm.rgb * (glintW * (half)(1.25 * energy) + sparkle * (half)0.85);

                half3 tileSurface = mirrorBase + glintSum;
                half3 finalRgb = lerp(_GroutColor.rgb, tileSurface, (half)mirrorMask);
                finalRgb += lerp(colA, colB, (half)tileRand.x) * (half)(bevelMask * 0.16 * energy);

                return half4(finalRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
