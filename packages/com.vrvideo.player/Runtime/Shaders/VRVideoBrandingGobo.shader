Shader "VRVideo/BrandingGobo"
{
    Properties
    {
        [Header(Club Spotlight Logo Gobo)]
        _MainTex ("Fallback Gobo Texture", 2D) = "black" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (0.5, 0.5, 0.0, 0.5)
        [Toggle] _VRV_LogoTransparent ("Atlas Has Transparent RGBA Logo", Float) = 0

        [Header(Projection Controls)]
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        [Toggle] _VRV_GoboEnabled ("Gobo Projection Enabled", Float) = 1
        [Toggle] _VRV_GoboRotate ("Rotate Gobo", Float) = 1
        _VRV_RotateSpeed ("Rotation Speed Rad/Sec", Range(-2.5, 2.5)) = 0.35
        _VRV_Intensity ("Projection Intensity", Range(0.0, 2.5)) = 1.0
        _VRV_NeonIntensity ("Neon Intensity Multiplier", Range(0.0, 2.5)) = 1.0
        _VRV_SoftEdge ("Radial Spotlight Softness", Range(0.05, 0.45)) = 0.20
        _VRV_Bass ("Fallback Bass Level", Range(0.0, 1.0)) = 0.0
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
            float _VRV_GoboEnabled;
            float _VRV_GoboRotate;
            float _VRV_RotateSpeed;
            float _VRV_Intensity;
            float _VRV_NeonIntensity;
            float _VRV_SoftEdge;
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

                if (_VRV_GoboEnabled < 0.5 || _VRV_Intensity <= 0.001)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                float2 centered = i.uv - 0.5;
                float radius = length(centered);
                float soft = clamp(_VRV_SoftEdge, 0.05, 0.45);
                float circleMask = smoothstep(0.50, 0.50 - soft, radius);
                if (circleMask <= 0.001)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                float angle = _VRV_GoboRotate > 0.5 ? (_Time.y * _VRV_RotateSpeed) : 0.0;
                float cs = cos(angle);
                float sn = sin(angle);
                float2 rotCentered = float2(centered.x * cs - centered.y * sn, centered.x * sn + centered.y * cs);
                float2 logoUv = rotCentered * 1.28 + 0.5;

                float inLogo = step(0.01, logoUv.x) * step(logoUv.x, 0.99) * step(0.01, logoUv.y) * step(logoUv.y, 0.99);
                float2 safeLogoUv = saturate(logoUv);
                float2 atlasUv = lerp(float2(0.004, 0.004), float2(0.996, 0.996), safeLogoUv) * _VRV_AtlasST.xy + _VRV_AtlasST.zw;

                float bass = SampleVRVBass();
                float energy = (0.72 + bass * 0.65) * _VRV_Intensity * clamp(_VRV_NeonIntensity, 0.0, 2.5);

                float theta = radius > 1e-5 ? atan2(rotCentered.y, rotCentered.x) : 0.0;
                half colorMix = (half)(0.5 + 0.5 * sin(theta * 2.0 + _Time.y * 0.7));
                half3 tint = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, colorMix);

                // Subtle outer club spotlight ring
                float outerRing = smoothstep(0.025, 0.0, abs(radius - 0.43)) * (0.55 + 0.45 * sin(theta * 12.0));
                float wash = exp(-radius * radius * 7.0) * 0.22;

                half3 projRgb = tint * (half)(outerRing * 0.65 + wash);

                if (_VRV_HasAtlasTex > 0.5)
                {
                    half4 samp = tex2D(_VRV_AtlasTex, atlasUv);
                    float luma = dot(samp.rgb, half3(0.299, 0.587, 0.114));
                    float mask = _VRV_LogoTransparent > 0.5 ? samp.a : smoothstep(0.10, 0.32, luma);
                    half3 logoCol = lerp(tint * (half)max(luma, 0.25), samp.rgb, (half)0.70);
                    projRgb += logoCol * (half)(mask * inLogo * 1.15);
                }
                else if (_MainTex_TexelSize.z >= 8.0)
                {
                    half4 fb = tex2D(_MainTex, safeLogoUv);
                    projRgb += fb.rgb * (half)(fb.a * inLogo);
                }
                else
                {
                    // Crisp procedural club star gobo fallback
                    float spokes = pow(max(abs(cos(theta * 4.0)), 1e-4), 10.0) * smoothstep(0.42, 0.10, radius);
                    float innerRing = smoothstep(0.022, 0.0, abs(radius - 0.22));
                    projRgb += tint * (half)((spokes * 0.75 + innerRing * 0.90) * inLogo);
                }

                half3 finalRgb = projRgb * (half)(circleMask * energy);
                return half4(finalRgb, saturate(dot(finalRgb, half3(0.33, 0.34, 0.33))));
            }
            ENDCG
        }
    }
    Fallback Off
}
