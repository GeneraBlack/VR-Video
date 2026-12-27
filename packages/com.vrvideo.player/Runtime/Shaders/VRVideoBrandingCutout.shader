Shader "VRVideo/BrandingCutout"
{
    Properties
    {
        [Header(Floating Logo Cutout)]
        _MainTex ("Fallback Logo Texture", 2D) = "black" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (0.5, 0.5, 0.0, 0.5)
        [Toggle] _VRV_LogoTransparent ("Atlas Has Transparent RGBA Logo", Float) = 0

        [Header(Theme Glow and Cutout Tuning)]
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        [Enum(Static,0,Pulse,1,Scanline,2,Sweep,3,AudioLink,4)] _VRV_EffectMode ("Signage Effect Mode", Float) = 0
        _VRV_NeonIntensity ("Neon Intensity Multiplier", Range(0.0, 2.5)) = 1.0
        _VRV_AlphaCutoff ("Alpha Cutoff", Range(0.0, 0.5)) = 0.04
        _VRV_LumaKeyThreshold ("JPEG Luma Key Fallback Threshold", Range(0.02, 0.45)) = 0.09
        _VRV_EdgeGlow ("Backlight Rim Glow", Range(0.0, 2.0)) = 0.45
        _VRV_Bass ("Fallback Bass Level", Range(0.0, 1.0)) = 0.0
    }

    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" }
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

            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_EffectMode;
            float _VRV_NeonIntensity;
            float _VRV_AlphaCutoff;
            float _VRV_LumaKeyThreshold;
            float _VRV_EdgeGlow;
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

            half4 frag(v2f i, fixed facing : VFACE) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float2 unitUv = saturate(i.uv);
                if (facing < 0.0)
                {
                    unitUv.x = 1.0 - unitUv.x;
                }
                float2 safeUv = lerp(float2(0.004, 0.004), float2(0.996, 0.996), unitUv);
                float2 atlasUv = safeUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;

                half gradT = (half)saturate(unitUv.x * 0.65 + (1.0 - unitUv.y) * 0.35);
                half3 accent = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, gradT);

                float useAtlas = step(0.5, _VRV_HasAtlasTex);
                float hasFallbackTex = step(8.0, _MainTex_TexelSize.z);

                half3 rgb;
                float alpha;

                if (useAtlas > 0.5)
                {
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
                        float keySignal = max(luma, chroma * 1.15);
                        float edgeFade = smoothstep(0.0, 0.06, min(min(unitUv.x, 1.0 - unitUv.x), min(unitUv.y, 1.0 - unitUv.y)));
                        alpha = smoothstep(_VRV_LumaKeyThreshold, _VRV_LumaKeyThreshold + 0.16, keySignal) * edgeFade;
                    }
                }
                else if (hasFallbackTex > 0.5)
                {
                    half4 fb = tex2D(_MainTex, unitUv);
                    rgb = fb.rgb;
                    if (_VRV_LogoTransparent > 0.5 || fb.a < 0.98)
                    {
                        alpha = fb.a;
                    }
                    else
                    {
                        float luma = dot(fb.rgb, half3(0.299, 0.587, 0.114));
                        float chroma = max(max(fb.r, fb.g), fb.b) - min(min(fb.r, fb.g), fb.b);
                        float keySignal = max(luma, chroma * 1.15);
                        float edgeFade = smoothstep(0.0, 0.07, min(min(unitUv.x, 1.0 - unitUv.x), min(unitUv.y, 1.0 - unitUv.y)));
                        alpha = smoothstep(_VRV_LumaKeyThreshold + 0.05, _VRV_LumaKeyThreshold + 0.24, keySignal) * edgeFade;
                    }
                }
                else
                {
                    // Sleek procedural floating neon diamond emblem when no texture is assigned yet
                    float2 p = (unitUv - 0.5) * 2.0;
                    float d = abs(p.x) + abs(p.y);
                    float ring = smoothstep(0.09, 0.02, abs(d - 0.72));
                    float core = smoothstep(0.42, 0.34, d) * 0.45;
                    rgb = lerp(accent, half3(1.0, 1.0, 1.0), (half)(ring * 0.4));
                    alpha = saturate(ring + core);
                }

                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                float fxMode = _VRV_EffectMode;
                float glowGain = 1.0;

                if (fxMode > 0.5 && fxMode < 1.5)
                {
                    glowGain = 0.78 + 0.42 * (0.5 + 0.5 * sin(_Time.y * 2.5));
                }
                else if (fxMode >= 1.5 && fxMode < 2.5)
                {
                    float lines = 0.88 + 0.12 * sin(unitUv.y * 180.0 + _Time.y * 5.0);
                    rgb *= (half)lines;
                }
                else if (fxMode >= 2.5 && fxMode < 3.5)
                {
                    float diagPos = frac(_Time.y * 0.30) * 2.4 - 0.7;
                    float sheen = exp(-pow((unitUv.x * 0.7 + unitUv.y * 0.5 - diagPos) * 7.0, 2.0));
                    rgb += lerp(accent, half3(1.0, 1.0, 1.0), (half)0.5) * (half)(sheen * 0.38 * neonMult);
                }
                else if (fxMode >= 3.5)
                {
                    float bass = SampleVRVBass();
                    glowGain = 0.78 + bass * 0.85;
                }

                float edgeHalo = saturate((1.0 - alpha) * alpha * 4.0) * _VRV_EdgeGlow * neonMult;
                rgb = rgb * (half)(0.85 + 0.25 * glowGain) + accent * (half)(edgeHalo * glowGain);

                float finalAlpha = saturate(alpha);
                clip(finalAlpha - _VRV_AlphaCutoff * 0.5);
                return half4(rgb, finalAlpha);
            }
            ENDCG
        }
    }
    Fallback Off
}
