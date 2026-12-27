Shader "VRVideo/BrandingLedTicker"
{
    Properties
    {
        [Header(360 Scrolling RGB LED Ticker Band)]
        _MainTex ("Fallback Banner Texture", 2D) = "black" {}
        _VRV_AtlasTex ("Live Branding Atlas Texture", 2D) = "black" {}
        [Toggle] _VRV_HasAtlasTex ("Has Live Atlas Texture", Float) = 0
        _VRV_AtlasST ("Atlas Slot UV ST", Vector) = (1.0, 0.5, 0.0, 0.0)

        [Header(LED Dot Matrix and Scroll)]
        _VRV_SurfaceColor ("LED PCB Dark Surface", Color) = (0.02, 0.025, 0.04, 1.0)
        _VRV_ColorA ("Primary Brand Color", Color) = (0.0, 0.90, 1.0, 1.0)
        _VRV_ColorB ("Secondary Brand Color", Color) = (1.0, 0.12, 0.68, 1.0)
        _VRV_ScrollSpeed ("Scroll Speed (Cycles/Sec)", Range(-2.0, 2.0)) = 0.14
        _VRV_RepeatX ("Horizontal Banner Repeats", Range(1.0, 12.0)) = 3.0
        _VRV_DotColumns ("LED Matrix Columns", Range(32.0, 512.0)) = 192.0
        _VRV_DotRows ("LED Matrix Rows", Range(8.0, 128.0)) = 28.0
        [Enum(Static,0,Pulse,1,Scanline,2,Sweep,3,AudioLink,4)] _VRV_EffectMode ("Signage Effect Mode", Float) = 0
        _VRV_NeonIntensity ("LED Brightness", Range(0.0, 2.5)) = 1.25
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

            half4 _VRV_SurfaceColor;
            half4 _VRV_ColorA;
            half4 _VRV_ColorB;
            float _VRV_ScrollSpeed;
            float _VRV_RepeatX;
            float _VRV_DotColumns;
            float _VRV_DotRows;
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
                float cols = max(_VRV_DotColumns, 32.0);
                float rows = max(_VRV_DotRows, 8.0);
                float2 gridPos = float2(unitUv.x * cols, unitUv.y * rows);
                float2 cellId = floor(gridPos);
                float2 cellFrac = frac(gridPos) - 0.5;
                float ledDot = smoothstep(0.46, 0.24, length(cellFrac));

                // Quantized sample coordinate scrolls seamlessly across banner
                float quantX = (cellId.x + 0.5) / cols;
                float quantY = (cellId.y + 0.5) / rows;
                float scrollX = frac(quantX * max(_VRV_RepeatX, 1.0) + _Time.y * _VRV_ScrollSpeed);
                float2 sampleUv = float2(lerp(0.004, 0.996, scrollX), lerp(0.008, 0.992, quantY));

                half3 ledColor;
                if (_VRV_HasAtlasTex > 0.5)
                {
                    float2 atlasUv = sampleUv * _VRV_AtlasST.xy + _VRV_AtlasST.zw;
                    ledColor = tex2D(_VRV_AtlasTex, atlasUv).rgb;
                }
                else if (_MainTex_TexelSize.z >= 8.0)
                {
                    ledColor = tex2D(_MainTex, sampleUv).rgb;
                }
                else
                {
                    // Animated scrolling neon chevron / equalizer band fallback
                    float chevron = frac(scrollX * 4.0 + abs(quantY - 0.5) * 1.4);
                    float bar = smoothstep(0.18, 0.35, chevron) * (1.0 - smoothstep(0.55, 0.72, chevron));
                    half3 grad = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)scrollX);
                    ledColor = grad * (half)(0.22 + bar * 0.95);
                }

                float bass = SampleVRVBass();
                float neonMult = clamp(_VRV_NeonIntensity, 0.0, 2.5);
                float fxGain = 1.0 + bass * 0.45;
                if (_VRV_EffectMode > 0.5 && _VRV_EffectMode < 1.5)
                {
                    fxGain *= (0.80 + 0.35 * (0.5 + 0.5 * sin(_Time.y * 3.0)));
                }
                else if (_VRV_EffectMode >= 2.5 && _VRV_EffectMode < 3.5)
                {
                    float sweep = exp(-pow((frac(unitUv.x - _Time.y * 0.35) - 0.5) * 6.0, 2.0));
                    fxGain += sweep * 0.65;
                }
                else if (_VRV_EffectMode >= 3.5)
                {
                    fxGain = 0.75 + bass * 1.25;
                }

                half3 pcb = _VRV_SurfaceColor.rgb * (half)0.65;
                half3 litDot = ledColor * (half)(ledDot * neonMult * fxGain);
                half3 finalRgb = pcb + litDot;

                // Crisp top and bottom accent rails
                float railMask = 1.0 - smoothstep(0.03, 0.06, min(unitUv.y, 1.0 - unitUv.y));
                half3 railCol = lerp(_VRV_ColorA.rgb, _VRV_ColorB.rgb, (half)frac(unitUv.x + _Time.y * 0.1));
                finalRgb = lerp(finalRgb, railCol * (half)(neonMult * (0.85 + bass * 0.45)), (half)(railMask * 0.85));

                return half4(finalRgb, 1.0);
            }
            ENDCG
        }
    }
    Fallback "Unlit/Texture"
}
