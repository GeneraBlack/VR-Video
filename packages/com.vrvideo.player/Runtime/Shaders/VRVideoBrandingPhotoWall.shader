Shader "VRVideo/BrandingPhotoWall"
{
    Properties
    {
        [Header(VIP Step and Repeat Photo Wall)]
        _MainTex ("Fallback Logo Texture", 2D) = "black" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (0.5, 0.5, 0.0, 0.5)
        [Toggle] _VRV_LogoTransparent ("Atlas Has Transparent RGBA Logo", Float) = 0

        [Header(Press Wall Tiling and Theme)]
        _VRV_SurfaceColor ("Backdrop Fabric Color", Color) = (0.05, 0.06, 0.10, 1.0)
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_TileCount ("Vertical Tile Density", Range(2.0, 6.0)) = 3.0
        _VRV_SurfaceAspect ("Wall Physical Aspect", Float) = 1.54
        _VRV_LogoScale ("Logo Fill Scale Per Cell", Range(0.35, 0.92)) = 0.68
        [Enum(Static,0,Pulse,1,Scanline,2,Sweep,3,AudioLink,4)] _VRV_EffectMode ("Signage Effect Mode", Float) = 0
        _VRV_NeonIntensity ("Neon Intensity Multiplier", Range(0.0, 2.5)) = 1.0
        _VRV_Bass ("Fallback Bass Level", Range(0.0, 1.0)) = 0.0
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

            sampler2D _VRV_AtlasTex;
            float _VRV_HasAtlasTex;
            float4 _VRV_AtlasST;
            float _VRV_LogoTransparent;

            half4 _VRV_SurfaceColor;
            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_TileCount;
            float _VRV_SurfaceAspect;
            float _VRV_LogoScale;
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

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float2 unitUv = saturate(i.uv);
                float rows = clamp(_VRV_TileCount, 2.0, 6.0);
                float aspect = clamp(_VRV_SurfaceAspect, 0.5, 4.0);
                float2 gridUv = float2(unitUv.x * rows * aspect, unitUv.y * rows);

                // Classic diagonal step-and-repeat brick offset on alternating rows
                float rowIndex = floor(gridUv.y);
                float isOddRow = fmod(rowIndex, 2.0);
                gridUv.x += isOddRow * 0.5;

                float colIndex = floor(gridUv.x);
                float2 cellUv = frac(gridUv);
                float logoScale = clamp(_VRV_LogoScale, 0.35, 0.92);
                float2 innerUv = (cellUv - 0.5) / logoScale + 0.5;
                float inCellLogo = step(0.01, innerUv.x) * step(innerUv.x, 0.99) * step(0.01, innerUv.y) * step(innerUv.y, 0.99);

                // Matte studio press-wall backdrop with subtle woven fabric sheen and soft overhead lighting
                float2 centerOff = unitUv - float2(0.5, 0.55);
                float softSpot = exp(-dot(centerOff, centerOff) * 2.4);
                float weave = 0.97 + 0.03 * sin(unitUv.x * 320.0) * sin(unitUv.y * 220.0);
                half3 accentGrad = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)saturate(unitUv.x * 0.7 + (1.0 - unitUv.y) * 0.3));
                half3 backdrop = _VRV_SurfaceColor.rgb * (half)((0.82 + softSpot * 0.32) * weave) + accentGrad * (half)(0.05 * softSpot);

                // Subtle alternating micro-diamond emblem between logos
                float2 cornerDist = min(cellUv, 1.0 - cellUv);
                float cornerDiamond = smoothstep(0.08, 0.03, cornerDist.x + cornerDist.y);
                float altTile = fmod(colIndex + rowIndex, 2.0);
                half3 cellAccent = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)altTile);
                backdrop += cellAccent * (half)(cornerDiamond * 0.22 * clamp(_VRV_NeonIntensity, 0.0, 2.5));

                half3 surfaceRgb = backdrop;

                if (_VRV_HasAtlasTex > 0.5)
                {
                    float2 safeInner = lerp(float2(0.005, 0.005), float2(0.995, 0.995), saturate(innerUv));
                    float2 atlasUv = safeInner * _VRV_AtlasST.xy + _VRV_AtlasST.zw;
                    half4 samp = tex2D(_VRV_AtlasTex, atlasUv);
                    float mask;
                    if (_VRV_LogoTransparent > 0.5)
                    {
                        mask = samp.a;
                    }
                    else
                    {
                        float luma = dot(samp.rgb, half3(0.299, 0.587, 0.114));
                        float chroma = max(max(samp.r, samp.g), samp.b) - min(min(samp.r, samp.g), samp.b);
                        float edgeFade = smoothstep(0.0, 0.07, min(min(innerUv.x, 1.0 - innerUv.x), min(innerUv.y, 1.0 - innerUv.y)));
                        mask = smoothstep(0.08, 0.25, max(luma, chroma * 1.1)) * edgeFade;
                    }
                    surfaceRgb = lerp(surfaceRgb, samp.rgb, (half)(mask * inCellLogo));
                }
                else if (_MainTex_TexelSize.z >= 8.0)
                {
                    half4 fb = tex2D(_MainTex, saturate(innerUv));
                    surfaceRgb = lerp(surfaceRgb, fb.rgb, (half)(fb.a * inCellLogo));
                }
                else
                {
                    // Clean VIP crest placeholder pattern when atlas is unassigned
                    float2 p = (innerUv - 0.5) * 2.0;
                    float d = abs(p.x) + abs(p.y);
                    float crest = smoothstep(0.08, 0.02, abs(d - 0.65)) * inCellLogo;
                    surfaceRgb = lerp(surfaceRgb, cellAccent * (half)0.95, (half)(crest * 0.85));
                }

                // Subtle optional signage FX on photo wall
                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                if (_VRV_EffectMode > 0.5 && _VRV_EffectMode < 1.5)
                {
                    surfaceRgb += accentGrad * (half)((0.5 + 0.5 * sin(_Time.y * 2.2)) * 0.04 * neonMult);
                }
                else if (_VRV_EffectMode >= 2.5 && _VRV_EffectMode < 3.5)
                {
                    float diagPos = frac(_Time.y * 0.22) * 2.4 - 0.7;
                    float sheen = exp(-pow((unitUv.x * 0.75 + unitUv.y * 0.45 - diagPos) * 7.0, 2.0));
                    surfaceRgb += lerp(accentGrad, half3(1.0, 1.0, 1.0), (half)0.5) * (half)(sheen * 0.18 * neonMult);
                }
                else if (_VRV_EffectMode >= 3.5)
                {
                    float bass = SampleVRVBass();
                    surfaceRgb += accentGrad * (half)(bass * 0.12 * neonMult);
                }

                return half4(surfaceRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Texture"
}
