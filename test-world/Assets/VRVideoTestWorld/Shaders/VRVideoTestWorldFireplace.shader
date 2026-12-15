Shader "VRVideoTestWorld/Fireplace"
{
    Properties
    {
        [Header(Stylized Cozy Hearth Fire and Embers)]
        _ColorHot ("Flame Core Color", Color) = (1.0, 0.94, 0.62, 1.0)
        _ColorEmber ("Molten Ember Color", Color) = (1.0, 0.36, 0.05, 1.0)
        _ColorDark ("Charcoal Coal Color", Color) = (0.09, 0.025, 0.012, 1.0)
        _Intensity ("Emissive Intensity", Range(0.2, 4.0)) = 1.85
        _Speed ("Flame Flicker Speed", Range(0.2, 4.0)) = 1.25
        _Scale ("Turbulence Scale", Range(1.0, 24.0)) = 7.5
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

            half4 _ColorHot;
            half4 _ColorEmber;
            half4 _ColorDark;
            float _Intensity;
            float _Speed;
            float _Scale;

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

            float Hash31(float3 p)
            {
                p = frac(p * 0.1031);
                p += dot(p, p.yzx + 33.33);
                return frac((p.x + p.y) * p.z);
            }

            float ValueNoise3D(float3 p)
            {
                float3 i = floor(p);
                float3 f = frac(p);
                float3 u = f * f * (3.0 - 2.0 * f);

                float n000 = Hash31(i + float3(0.0, 0.0, 0.0));
                float n100 = Hash31(i + float3(1.0, 0.0, 0.0));
                float n010 = Hash31(i + float3(0.0, 1.0, 0.0));
                float n110 = Hash31(i + float3(1.0, 1.0, 0.0));
                float n001 = Hash31(i + float3(0.0, 0.0, 1.0));
                float n101 = Hash31(i + float3(1.0, 0.0, 1.0));
                float n011 = Hash31(i + float3(0.0, 1.0, 1.0));
                float n111 = Hash31(i + float3(1.0, 1.0, 1.0));

                float nx00 = lerp(n000, n100, u.x);
                float nx10 = lerp(n010, n110, u.x);
                float nx01 = lerp(n001, n101, u.x);
                float nx11 = lerp(n011, n111, u.x);

                float nxy0 = lerp(nx00, nx10, u.y);
                float nxy1 = lerp(nx01, nx11, u.y);

                return lerp(nxy0, nxy1, u.z);
            }

            float FireFbm(float3 p)
            {
                float sum = 0.0;
                float amp = 0.52;
                sum += amp * ValueNoise3D(p);
                p = p * 2.07 + float3(13.1, -7.4, 5.2);
                amp *= 0.50;
                sum += amp * ValueNoise3D(p);
                p = p * 2.13 + float3(-4.7, 9.8, -11.3);
                amp *= 0.50;
                sum += amp * ValueNoise3D(p);
                return sum;
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);

                float t = _Time.y * clamp(_Speed, 0.2, 4.0);
                float scale = clamp(_Scale, 1.0, 24.0);
                float intensity = clamp(_Intensity, 0.2, 4.0);

                float nLenSq = dot(i.objNormal, i.objNormal);
                float3 objN = nLenSq > 1e-8 ? (i.objNormal * rsqrt(nLenSq)) : float3(0.0, 1.0, 0.0);

                // Rising procedural flame turbulence in 3D object space (seamless from every angle)
                float3 flowA = i.objPos * scale + float3(
                    sin(t * 1.35 + i.objPos.y * 4.5) * 0.28,
                    -t * 1.95,
                    cos(t * 1.15 + i.objPos.x * 4.5) * 0.28
                );
                float3 flowB = i.objPos * (scale * 1.85) + float3(
                    cos(t * 1.85 - i.objPos.z * 6.0) * 0.35,
                    -t * 2.85,
                    sin(t * 1.55 + i.objPos.y * 5.5) * 0.35
                );

                float fbmBase = FireFbm(flowA);
                float fbmDetail = FireFbm(flowB);

                // Gentle sine curl modulation in UV + world space for extra living flame tongues
                float lick = 0.5 + 0.5 * sin(i.objPos.x * 11.0 + i.objPos.z * 9.0 - t * 4.2 + fbmBase * 4.5);
                float uvRipple = 0.5 + 0.5 * cos(i.uv.x * 12.56637 + i.uv.y * 6.283185 - t * 3.1);

                // Distinguish horizontal ember coal bed surfaces from vertical flame surfaces
                float coalBedWeight = smoothstep(0.35, 0.85, abs(objN.y));
                float coalCracks = FireFbm(i.objPos * (scale * 1.45) + float3(0.0, -t * 0.22, 0.0));
                float coalPulse = 0.72 + 0.28 * sin(t * 1.65 + coalCracks * 5.0);
                float coalHeat = saturate((coalCracks * 0.80 + fbmDetail * 0.35) * coalPulse);

                float flameHeat = saturate(fbmBase * 0.68 + fbmDetail * 0.42 + lick * 0.22 + uvRipple * 0.08 - 0.14);
                float heat = lerp(flameHeat, coalHeat, coalBedWeight * 0.60);

                // Organic hearth breathing shimmer
                float breathe = 0.90 + 0.10 * sin(t * 2.75) * cos(t * 1.85 + 0.7);
                heat = saturate(heat * (0.85 + 0.25 * breathe));

                // 3-stop thermal ramp: deep charcoal -> molten cherry orange -> golden-white flame core
                float midMix = smoothstep(0.14, 0.56, heat);
                float hotMix = smoothstep(0.54, 0.90, heat);

                half3 col = lerp(_ColorDark.rgb, _ColorEmber.rgb, (half)midMix);
                col = lerp(col, _ColorHot.rgb, (half)hotMix);

                // Subtle rim warmth so curved logs/coals stay glowing brightly from oblique views
                float3 toCam = _WorldSpaceCameraPos.xyz - i.worldPos;
                float camLenSq = dot(toCam, toCam);
                float3 viewDir = camLenSq > 1e-8 ? (toCam * rsqrt(camLenSq)) : float3(0.0, 0.0, 1.0);
                float3 worldN = UnityObjectToWorldNormal(objN);
                float wLenSq = dot(worldN, worldN);
                worldN = wLenSq > 1e-8 ? (worldN * rsqrt(wLenSq)) : float3(0.0, 1.0, 0.0);
                float rim = pow(max(1.0 - abs(dot(worldN, viewDir)), 1e-4), 2.2) * step(1e-4, 1.0 - abs(dot(worldN, viewDir)));

                half3 emissiveBoost = _ColorEmber.rgb * (half)(rim * 0.32 * (0.4 + 0.6 * heat));
                half3 finalRgb = col * (half)(intensity * (0.45 + 0.85 * heat) * breathe) + emissiveBoost;

                return half4(finalRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
