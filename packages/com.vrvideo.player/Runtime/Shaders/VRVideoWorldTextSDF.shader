// Single-sided, depth-tested SDF shader for 3D TextMeshPro world signage (VR-Video).
// Unlike TextMeshPro/Mobile/Distance Field (which defaults to Cull Off and ZTest [unity_GUIZTestMode],
// causing 3D MeshRenderer signs in VRChat to bleed through opaque dividers when Screen-Space Overlay HUD
// canvases leave unity_GUIZTestMode = Always), this shader enforces ZTest LEqual and Cull Back by default.
// Quest (OpenGLES3/Vulkan), iOS (Metal), and PCVR Single-Pass Instanced Stereo safe. Pure ASCII.

Shader "VRVideo/WorldTextSDF"
{
    Properties
    {
        [HDR]_FaceColor     ("Face Color", Color) = (1,1,1,1)
        _FaceDilate         ("Face Dilate", Range(-1,1)) = 0

        [HDR]_OutlineColor  ("Outline Color", Color) = (0,0,0,1)
        _OutlineWidth       ("Outline Thickness", Range(0,1)) = 0
        _OutlineSoftness    ("Outline Softness", Range(0,1)) = 0

        _WeightNormal       ("Weight Normal", Float) = 0
        _WeightBold         ("Weight Bold", Float) = 0.75

        _ShaderFlags        ("Flags", Float) = 0
        _ScaleRatioA        ("Scale RatioA", Float) = 0.9
        _ScaleRatioB        ("Scale RatioB", Float) = 1
        _ScaleRatioC        ("Scale RatioC", Float) = 0.73125

        _MainTex            ("Font Atlas", 2D) = "white" {}
        _TextureWidth       ("Texture Width", Float) = 1024
        _TextureHeight      ("Texture Height", Float) = 1024
        _GradientScale      ("Gradient Scale", Float) = 10
        _ScaleX             ("Scale X", Float) = 1
        _ScaleY             ("Scale Y", Float) = 1
        _PerspectiveFilter  ("Perspective Correction", Range(0, 1)) = 0.875
        _Sharpness          ("Sharpness", Range(-1,1)) = 0

        _VertexOffsetX      ("Vertex OffsetX", Float) = 0
        _VertexOffsetY      ("Vertex OffsetY", Float) = 0

        _CullMode           ("Cull Mode", Float) = 2
    }

    SubShader
    {
        Tags
        {
            "Queue"="Transparent"
            "IgnoreProjector"="True"
            "RenderType"="Transparent"
        }

        Cull [_CullMode]
        ZWrite Off
        Lighting Off
        Fog { Mode Off }
        ZTest LEqual
        Blend One OneMinusSrcAlpha

        Pass
        {
            CGPROGRAM
            #pragma vertex VertShader
            #pragma fragment PixShader
            #pragma target 3.0
            #pragma shader_feature __ OUTLINE_ON

            #include "UnityCG.cginc"

            uniform sampler2D _MainTex;
            uniform fixed4 _FaceColor;
            uniform float _FaceDilate;
            uniform fixed4 _OutlineColor;
            uniform float _OutlineWidth;
            uniform float _OutlineSoftness;
            uniform float _WeightNormal;
            uniform float _WeightBold;
            uniform float _ShaderFlags;
            uniform float _ScaleRatioA;
            uniform float _ScaleRatioB;
            uniform float _ScaleRatioC;
            uniform float _TextureWidth;
            uniform float _TextureHeight;
            uniform float _GradientScale;
            uniform float _ScaleX;
            uniform float _ScaleY;
            uniform float _PerspectiveFilter;
            uniform float _Sharpness;
            uniform float _VertexOffsetX;
            uniform float _VertexOffsetY;

            struct vertex_t
            {
                UNITY_VERTEX_INPUT_INSTANCE_ID
                float4 vertex    : POSITION;
                float3 normal    : NORMAL;
                fixed4 color     : COLOR;
                float2 texcoord0 : TEXCOORD0;
                float2 texcoord1 : TEXCOORD1;
            };

            struct pixel_t
            {
                UNITY_VERTEX_INPUT_INSTANCE_ID
                UNITY_VERTEX_OUTPUT_STEREO
                float4 vertex       : SV_POSITION;
                fixed4 faceColor    : COLOR;
                fixed4 outlineColor : COLOR1;
                float2 texcoord0    : TEXCOORD0;
                half4 param         : TEXCOORD1;
            };

            pixel_t VertShader(vertex_t input)
            {
                pixel_t output;

                UNITY_INITIALIZE_OUTPUT(pixel_t, output);
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_TRANSFER_INSTANCE_ID(input, output);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);

                float bold = step(input.texcoord1.y, 0.0);

                float4 vert = input.vertex;
                vert.x += _VertexOffsetX;
                vert.y += _VertexOffsetY;
                float4 vPosition = UnityObjectToClipPos(vert);

                float2 pixelSize = vPosition.w;
                float2 projScale = float2(_ScaleX, _ScaleY) * abs(mul((float2x2)UNITY_MATRIX_P, _ScreenParams.xy));
                pixelSize /= max(projScale, float2(1e-5, 1e-5));

                float scale = rsqrt(max(dot(pixelSize, pixelSize), 1e-8));
                scale *= abs(input.texcoord1.y) * _GradientScale * (_Sharpness + 1.0);
                if (UNITY_MATRIX_P[3][3] == 0.0)
                {
                    float3 worldNorm = UnityObjectToWorldNormal(input.normal.xyz);
                    float3 viewDir = normalize(WorldSpaceViewDir(vert));
                    scale = lerp(abs(scale) * (1.0 - _PerspectiveFilter), scale, abs(dot(worldNorm, viewDir)));
                }

                float weight = lerp(_WeightNormal, _WeightBold, bold) / 4.0;
                weight = (weight + _FaceDilate) * _ScaleRatioA * 0.5;

                scale /= 1.0 + (_OutlineSoftness * _ScaleRatioA * scale);
                float bias = (0.5 - weight) * scale - 0.5;
                float outline = _OutlineWidth * _ScaleRatioA * 0.5 * scale;

                float opacity = input.color.a;
                fixed4 faceColor = fixed4(input.color.rgb, opacity) * _FaceColor;
                faceColor.rgb *= faceColor.a;

                fixed4 outlineColor = _OutlineColor;
                outlineColor.a *= opacity;
                outlineColor.rgb *= outlineColor.a;
                outlineColor = lerp(faceColor, outlineColor, sqrt(min(1.0, outline * 2.0)));

                output.vertex = vPosition;
                output.faceColor = faceColor;
                output.outlineColor = outlineColor;
                output.texcoord0 = input.texcoord0;
                output.param = half4(scale, bias - outline, bias + outline, bias);
                return output;
            }

            fixed4 PixShader(pixel_t input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);

                half d = tex2D(_MainTex, input.texcoord0).a * input.param.x;
                half4 c = input.faceColor * saturate(d - input.param.w);

                #ifdef OUTLINE_ON
                c = lerp(input.outlineColor, input.faceColor, saturate(d - input.param.z));
                c *= saturate(d - input.param.y);
                #endif

                return c;
            }
            ENDCG
        }
    }
}
