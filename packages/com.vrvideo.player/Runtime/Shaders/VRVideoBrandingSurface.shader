Shader "VRVideo/BrandingSurface"
{
    Properties
    {
        [Header(Branding Surface)]
        _MainTex ("Fallback Texture", 2D) = "black" {}
        _BaseColor ("Fallback Studio Color", Color) = (0.04, 0.05, 0.09, 1)

        [Header(Live 2048 Atlas Overlay)]
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (1, 1, 0, 0)

        [Header(Venue Theme Frame Accent)]
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_BorderWidth ("Accent Border Width", Range(0.0, 0.08)) = 0.018
        _VRV_FrameGlow ("Frame Glow Intensity", Range(0.0, 2.5)) = 1.15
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

            sampler2D _VRV_AtlasTex;
            float _VRV_HasAtlasTex;
            float4 _VRV_AtlasST;

            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_BorderWidth;
            float _VRV_FrameGlow;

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

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float2 unitUv = saturate(i.uv);
                float2 safeUv = lerp(float2(0.002, 0.002), float2(0.998, 0.998), unitUv);
                float2 atlasUv = safeUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;

                half4 fallbackSample = tex2D(_MainTex, unitUv);
                half4 atlasSample = tex2D(_VRV_AtlasTex, atlasUv);

                // When _MainTex is unassigned (4x4 Unity dummy black), render a sleek studio gradient instead of dead black
                half gradT = (half)saturate(unitUv.x * 0.65 + (1.0 - unitUv.y) * 0.35);
                half3 accentGrad = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, gradT);
                half3 studioPanel = _BaseColor.rgb + accentGrad * (half)0.12;
                float hasRealFallbackTex = step(8.0, _MainTex_TexelSize.z);
                half3 fallbackRgb = lerp(studioPanel, fallbackSample.rgb, (half)hasRealFallbackTex);

                float useAtlas = step(0.5, _VRV_HasAtlasTex);
                half3 surfaceRgb = lerp(fallbackRgb, atlasSample.rgb, (half)useAtlas);

                float bw = max(_VRV_BorderWidth, 0.0);
                float glow = max(_VRV_FrameGlow, 0.0);
                if (bw > 0.0001 && glow > 0.001)
                {
                    float edgeDist = min(min(unitUv.x, 1.0 - unitUv.x), min(unitUv.y, 1.0 - unitUv.y));
                    float borderMask = 1.0 - smoothstep(bw * 0.65, bw, edgeDist);
                    float innerGlow = exp(-max(edgeDist - bw, 0.0) * 48.0) * 0.25;
                    half3 frameAccent = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)saturate(unitUv.x * 0.75 + (1.0 - unitUv.y) * 0.25));
                    surfaceRgb = lerp(surfaceRgb, frameAccent * (half)glow, (half)saturate(borderMask * 0.85));
                    surfaceRgb += frameAccent * (half)(innerGlow * glow * 0.35);
                }

                return half4(surfaceRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Texture"
}
