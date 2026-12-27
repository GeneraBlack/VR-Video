Shader "VRVideo/BrandingParticle"
{
    Properties
    {
        [Header(Brand Drop Logo Particle)]
        _MainTex ("Fallback Particle Texture", 2D) = "white" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (0.5, 0.5, 0.0, 0.5)
        [Toggle] _VRV_LogoTransparent ("Atlas Has Transparent RGBA Logo", Float) = 0

        [Header(Drop Style and Theme)]
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        [Enum(Confetti,0,Spark,1,Burst,2)] _VRV_DropKind ("Brand-Drop Style", Float) = 0
        _VRV_NeonIntensity ("Glow Intensity", Range(0.0, 3.0)) = 1.35
        _VRV_Bass ("Fallback Bass Level", Range(0.0, 1.0)) = 0.0
    }

    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" "PreviewType"="Plane" }
        LOD 100
        Blend SrcAlpha OneMinusSrcAlpha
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
                half4 color : COLOR;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                half4 color : COLOR;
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

            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_DropKind;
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
                o.color = v.color;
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
                float2 centered = unitUv - 0.5;
                float r = length(centered);
                float circleMask = smoothstep(0.50, 0.42, r);

                half gradT = (half)saturate(unitUv.x * 0.65 + (1.0 - unitUv.y) * 0.35);
                half3 brandTint = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, gradT);

                half3 rgb;
                float alpha;

                if (_VRV_HasAtlasTex > 0.5)
                {
                    float2 safeUv = lerp(float2(0.008, 0.008), float2(0.992, 0.992), unitUv);
                    float2 atlasUv = safeUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;
                    half4 samp = tex2D(_VRV_AtlasTex, atlasUv);
                    rgb = samp.rgb;
                    if (_VRV_LogoTransparent > 0.5)
                    {
                        alpha = samp.a;
                    }
                    else
                    {
                        float luma = dot(samp.rgb, half3(0.299, 0.587, 0.114));
                        float chroma = max(max(samp.r, samp.g), samp.b) - min(min(samp.r, samp.g), samp.b);
                        alpha = smoothstep(0.08, 0.24, max(luma, chroma * 1.15)) * circleMask;
                    }
                }
                else
                {
                    // Crisp glowing confetti star / emblem fallback
                    float2 ap = abs(centered);
                    float star = smoothstep(0.46, 0.18, ap.x + ap.y) + smoothstep(0.08, 0.01, min(ap.x, ap.y)) * smoothstep(0.48, 0.12, r) * 0.65;
                    rgb = lerp(brandTint, half3(1.0, 1.0, 1.0), (half)0.35);
                    alpha = saturate(star);
                }

                float bass = SampleVRVBass();
                float glow = clamp(_VRV_NeonIntensity, 0.0, 3.0) * (0.90 + bass * 0.45);

                if (_VRV_DropKind > 0.5 && _VRV_DropKind < 1.5)
                {
                    // 1: Spark - bright star-flare halo
                    float flare = exp(-r * 6.5) * 0.85;
                    rgb = rgb * (half)1.2 + lerp(brandTint, half3(1.0, 1.0, 1.0), (half)0.5) * (half)flare;
                    alpha = saturate(max(alpha, flare * 0.85));
                }
                else if (_VRV_DropKind >= 1.5)
                {
                    // 2: Burst - vivid neon shockwave ring around logo
                    float ring = smoothstep(0.055, 0.0, abs(r - 0.42)) * 1.1;
                    rgb = rgb * (half)1.15 + brandTint * (half)ring;
                    alpha = saturate(max(alpha, ring * 0.90));
                }
                else
                {
                    // 0: Confetti - vibrant metallic foil shimmer
                    float shimmer = 0.85 + 0.30 * sin(_Time.y * 8.0 + unitUv.x * 6.0);
                    rgb = lerp(rgb, rgb * brandTint * (half)1.35 + brandTint * (half)0.15, (half)0.28) * (half)shimmer;
                }

                half3 outRgb = rgb * i.color.rgb * (half)glow;
                float outAlpha = saturate(alpha * i.color.a);
                clip(outAlpha - 0.01);
                return half4(outRgb, outAlpha);
            }
            ENDCG
        }
    }
    Fallback Off
}
