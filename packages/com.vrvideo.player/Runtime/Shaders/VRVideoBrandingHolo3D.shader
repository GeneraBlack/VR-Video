Shader "VRVideo/BrandingHolo3D"
{
    Properties
    {
        [Header(3D Parallax Hologram Logo)]
        _MainTex ("Fallback Logo Texture", 2D) = "black" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (0.5, 0.5, 0.0, 0.5)
        [Toggle] _VRV_LogoTransparent ("Atlas Has Transparent RGBA Logo", Float) = 0

        [Header(Hologram Extrusion and Glow)]
        _VRV_ColorA ("Front Hologram Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Deep Extrusion Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_ParallaxDepth ("3D Parallax Extrusion Depth", Range(0.01, 0.25)) = 0.085
        _VRV_NeonIntensity ("Hologram Glow Intensity", Range(0.0, 2.5)) = 1.25
        _VRV_ScanlineDensity ("Hologram Scanline Density", Range(10.0, 120.0)) = 48.0
        _VRV_FresnelBoost ("Edge Fresnel Boost", Range(0.0, 2.0)) = 0.75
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
                float3 normal : NORMAL;
                float4 tangent : TANGENT;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 viewDirTS : TEXCOORD1;
                float3 normalWS : TEXCOORD2;
                float3 worldPos : TEXCOORD3;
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
            float _VRV_ParallaxDepth;
            float _VRV_NeonIntensity;
            float _VRV_ScanlineDensity;
            float _VRV_FresnelBoost;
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
                o.worldPos = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.normalWS = UnityObjectToWorldNormal(v.normal);

                float3 viewDirOS = ObjSpaceViewDir(v.vertex);
                float tLenSq = dot(v.tangent.xyz, v.tangent.xyz);
                float3 nOS = normalize(v.normal);
                float3 tOS = tLenSq > 1e-5 ? normalize(v.tangent.xyz) : normalize(abs(nOS.y) < 0.9 ? cross(float3(0.0, 1.0, 0.0), nOS) : cross(float3(1.0, 0.0, 0.0), nOS));
                float tSign = tLenSq > 1e-5 ? (v.tangent.w * unity_WorldTransformParams.w) : 1.0;
                float3 bOS = cross(nOS, tOS) * tSign;
                o.viewDirTS = float3(dot(viewDirOS, tOS), dot(viewDirOS, bOS), dot(viewDirOS, nOS));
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

            half4 SampleLogoSlice(float2 uv)
            {
                float inBounds = step(0.01, uv.x) * step(uv.x, 0.99) * step(0.01, uv.y) * step(uv.y, 0.99);
                if (inBounds < 0.5)
                {
                    return half4(0.0, 0.0, 0.0, 0.0);
                }

                if (_VRV_HasAtlasTex > 0.5)
                {
                    float2 safeUv = lerp(float2(0.005, 0.005), float2(0.995, 0.995), uv);
                    float2 atlasUv = safeUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;
                    half4 samp = tex2Dlod(_VRV_AtlasTex, float4(atlasUv, 0.0, 0.0));
                    float mask;
                    if (_VRV_LogoTransparent > 0.5)
                    {
                        mask = samp.a;
                    }
                    else
                    {
                        float luma = dot(samp.rgb, half3(0.299, 0.587, 0.114));
                        float chroma = max(max(samp.r, samp.g), samp.b) - min(min(samp.r, samp.g), samp.b);
                        float edgeFade = smoothstep(0.0, 0.06, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
                        mask = smoothstep(0.10, 0.30, max(luma, chroma * 1.15)) * edgeFade;
                    }
                    return half4(samp.rgb, (half)mask);
                }

                if (_MainTex_TexelSize.z >= 8.0)
                {
                    half4 fb = tex2Dlod(_MainTex, float4(uv, 0.0, 0.0));
                    float mask;
                    if (_VRV_LogoTransparent > 0.5 || fb.a < 0.98)
                    {
                        mask = fb.a;
                    }
                    else
                    {
                        float luma = dot(fb.rgb, half3(0.299, 0.587, 0.114));
                        float chroma = max(max(fb.r, fb.g), fb.b) - min(min(fb.r, fb.g), fb.b);
                        float edgeFade = smoothstep(0.0, 0.08, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
                        mask = smoothstep(0.16, 0.36, max(luma, chroma * 1.15)) * edgeFade;
                    }
                    return half4(fb.rgb, (half)mask);
                }

                // Procedural rotating neon hologram emblem fallback
                float2 p = (uv - 0.5) * 2.0;
                float diamond = abs(p.x) + abs(p.y);
                float ring = smoothstep(0.10, 0.02, abs(diamond - 0.70));
                float inner = smoothstep(0.08, 0.02, abs(length(p) - 0.32));
                float m = saturate(ring + inner);
                return half4(lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)uv.x), (half)m);
            }

            half4 frag(v2f i, fixed facing : VFACE) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float2 baseUv = i.uv;
                if (facing < 0.0)
                {
                    baseUv.x = 1.0 - baseUv.x;
                }

                float3 vTS = i.viewDirTS;
                float vLenSq = dot(vTS, vTS);
                float3 viewDir = vLenSq > 1e-6 ? (vTS * rsqrt(vLenSq)) : float3(0.0, 0.0, 1.0);
                float denom = max(abs(viewDir.z), 0.32);
                float2 parallaxDir = (viewDir.xy / denom) * clamp(_VRV_ParallaxDepth, 0.01, 0.25);
                if (facing < 0.0)
                {
                    parallaxDir.x = -parallaxDir.x;
                }

                // 6-slice tangent-space parallax 3D hologram extrusion
                half3 accumRgb = half3(0.0, 0.0, 0.0);
                float accumAlpha = 0.0;

                [unroll]
                for (int s = 0; s < 6; s++)
                {
                    float sliceT = (float)s / 5.0; // 0 = front layer, 1 = deepest rear layer
                    float depthOffset = sliceT - 0.5;
                    float2 sliceUv = baseUv + parallaxDir * depthOffset;
                    half4 sliceSamp = SampleLogoSlice(sliceUv);

                    half3 layerTint = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)sliceT);
                    half3 sliceCol = lerp(layerTint, sliceSamp.rgb, (half)(0.70 - sliceT * 0.45));
                    float layerWeight = (s == 0) ? 0.55 : (0.28 * (1.0 - sliceT * 0.40));
                    accumRgb += sliceCol * (half)(sliceSamp.a * layerWeight);
                    accumAlpha += sliceSamp.a * layerWeight;
                }

                float bass = SampleVRVBass();
                float scan = 0.84 + 0.16 * sin(i.uv.y * _VRV_ScanlineDensity * 3.14159 - _Time.y * 7.5);
                float pulse = 0.82 + 0.18 * sin(_Time.y * 2.6) + bass * 0.65;

                float3 nWS = normalize(i.normalWS);
                float3 camDir = normalize(_WorldSpaceCameraPos.xyz - i.worldPos);
                float fresnel = pow(max(1.0 - abs(dot(nWS, camDir)), 1e-4), 2.2) * _VRV_FresnelBoost;

                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                half3 holoRim = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)i.uv.y) * (half)(fresnel * saturate(accumAlpha) * 0.45);
                half3 finalRgb = (accumRgb + holoRim) * (half)(scan * pulse * neonMult);

                return half4(finalRgb, saturate(accumAlpha));
            }
            ENDCG
        }
    }
    Fallback Off
}
