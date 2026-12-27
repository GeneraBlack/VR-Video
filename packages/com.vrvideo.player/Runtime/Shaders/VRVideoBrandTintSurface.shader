Shader "VRVideo/BrandTintSurface"
{
    Properties
    {
        [Header(Architectural Tri Tone World Skin)]
        _MainTex ("Base Albedo / Detail Texture", 2D) = "white" {}
        _MaskTex ("Tri-Tone RGB Mask (R=Surface, G=ColorA, B=ColorB)", 2D) = "red" {}

        [Header(Live Group Brand Palette)]
        _VRV_SurfaceColor ("Surface Base Color (R Channel)", Color) = (0.10, 0.12, 0.18, 1.0)
        _VRV_ColorA ("Primary Brand Accent (G Channel)", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Accent (B Channel)", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_TintStrength ("Brand Tint Blend", Range(0.0, 1.0)) = 1.0
        _VRV_AccentEmission ("G/B Accent Emission Glow", Range(0.0, 2.5)) = 0.35
        _VRV_NeonIntensity ("Neon Intensity Multiplier", Range(0.0, 2.5)) = 1.0
        _VRV_RoomBrightness ("Room Brightness Multiplier", Range(0.1, 1.5)) = 1.0
        _VRV_Specular ("Soft Studio Sheen", Range(0.0, 1.0)) = 0.25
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
                float3 normal : NORMAL;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float3 worldPos : TEXCOORD2;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            sampler2D _MainTex;
            float4 _MainTex_ST;
            sampler2D _MaskTex;
            float4 _MaskTex_ST;

            half4 _VRV_SurfaceColor;
            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_TintStrength;
            float _VRV_AccentEmission;
            float _VRV_NeonIntensity;
            float _VRV_RoomBrightness;
            float _VRV_Specular;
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
                o.normalWS = UnityObjectToWorldNormal(v.normal);
                o.worldPos = mul(unity_ObjectToWorld, v.vertex).xyz;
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

                half4 baseSample = tex2D(_MainTex, i.uv);
                half3 maskRgb = saturate(tex2D(_MaskTex, i.uv * _MaskTex_ST.xy + _MaskTex_ST.zw).rgb);

                float sumW = maskRgb.r + maskRgb.g + maskRgb.b;
                float normInv = sumW > 1.0 ? (1.0 / sumW) : 1.0;
                float wSurf = maskRgb.r * normInv;
                float wA = maskRgb.g * normInv;
                float wB = maskRgb.b * normInv;
                float wRaw = saturate(1.0 - (wSurf + wA + wB));

                half3 mappedPalette = _VRV_SurfaceColor.rgb * (half)wSurf +
                                      _VRV_ColorA.rgb * (half)wA +
                                      _VRV_ColorB.rgb * (half)wB +
                                      half3(1.0, 1.0, 1.0) * (half)wRaw;

                half3 albedo = lerp(baseSample.rgb, baseSample.rgb * mappedPalette, (half)saturate(_VRV_TintStrength));

                // Clean Quest-fast studio hemisphere + key directional + Blinn-Phong sheen
                float3 nWS = normalize(i.normalWS);
                float3 viewDir = normalize(_WorldSpaceCameraPos.xyz - i.worldPos);
                float3 keyDir = normalize(float3(0.35, 0.85, 0.40));
                float ndotl = saturate(dot(nWS, keyDir));
                float hemi = saturate(nWS.y * 0.5 + 0.5);
                float diffuse = lerp(0.42, 0.92, hemi) * 0.72 + ndotl * 0.38;

                float3 halfVec = normalize(keyDir + viewDir);
                float spec = pow(max(saturate(dot(nWS, halfVec)), 1e-4), 24.0) * _VRV_Specular;

                float roomBright = clamp(_VRV_RoomBrightness, 0.1, 1.5);
                half3 litRgb = albedo * (half)(diffuse * roomBright) + half3(spec, spec, spec) * (half)(0.35 * roomBright);

                // Emissive brand accents on G and B mask channels
                float bass = SampleVRVBass();
                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                float accentEmiss = _VRV_AccentEmission * neonMult * (0.88 + bass * 0.35);
                half3 emissRgb = (_VRV_ColorA.rgb * (half)wA + _VRV_ColorB.rgb * (half)wB) * (half)accentEmiss;

                return half4(litRgb + emissRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Diffuse"
}
