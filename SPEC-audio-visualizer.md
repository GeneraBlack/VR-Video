# Spec: `audio-visualizer`

## Objective
Automatically render a smooth, music-reactive GPU audio visualizer directly on all connected VRChat video player screen surfaces whenever audio-only formats (MP3, OGG, WAV, FLAC, audio streams, radio, or video-less streams) are playing — supporting AudioLink (`_AudioTexture`) natively with zero hard dependency, plus an automatic Quest/iOS-safe standalone `GetSpectrumData` fallback when AudioLink is not present in the world.

## Tech Stack
- Unity Built-in Render Pipeline HLSL/CG Shader (`#pragma target 3.0`, Single-Pass Instanced Stereo VR safe for PC DX11, Quest/Android GLES3/Vulkan, and iOS Metal)
- UdonSharp 1.x driver (`VRVideoVisualizerDriver.cs`) + pure C# spectrum math (`VRVideoSpectrumMath.cs`)
- VRChat `VRCShader` global properties prefixed strictly with `_Udon` (per VRChat SDK3 `VRCShader` documentation)

## Commands
- Run C# spectrum math & shader verification tests: `dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj`

## Project Structure
- `packages/com.vrvideo.player/Runtime/Visualizer/VRVideoSpectrumMath.cs` — Pure 64-bin FFT -> 32-band logarithmic bar mapper, 4-band energy extraction, and attack/decay envelope smoothing
- `packages/com.vrvideo.player/Runtime/Visualizer/VRVideoVisualizerDriver.cs` — Rate-limited UdonSharp `AudioSource.GetSpectrumData` fallback driver pushing `_UdonVRVSpectrum`, `_UdonVRVBands`, and `_UdonVRVHasLocalAudio`
- `packages/com.vrvideo.player/Runtime/Shaders/VRVideoScreenVisualizer.shader` — Combined Video + Audio-Only Screen Visualizer shader (3 modes: Spectrum Bars, Radial Pulse Ring, Ambient Dual Wave)
- `packages/com.vrvideo.player/Runtime/Shaders/VRVideoAVProProxy.shader` — Minimal proxy shader for hidden `VRCAVProVideoPlayer` texture capture quad

## Code Style
- Shader includes full Single-Pass Instanced Stereo macros (`UNITY_VERTEX_INPUT_INSTANCE_ID`, `UNITY_VERTEX_OUTPUT_STEREO`, `UNITY_SETUP_INSTANCE_ID`, `UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO`, `UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX`)
- Uses `tex2Dlod(_AudioTexture, ...)` for universal compatibility across PC, Quest/Android, and iOS without `#include "AudioLink.cginc"`
- Throttles standalone `GetSpectrumData` to 30 Hz on Android/Quest/iOS and pauses sampling completely while regular video is playing

## Boundaries
- Always: Keep `#pragma target 3.0` and VR stereo macros intact; prefix all `VRCShader` globals with `_Udon`
- Ask first: Adding compute shaders or requiring Shader Model 4.5+ (breaks mobile/Quest compatibility)
- Never: Require `com.llealloo.audiolink` as a hard shader `#include` or C# compile dependency

## Success Criteria
- Shader smoothly crossfades from video (`_VisualizerMix = 0`) to audio visualization (`_VisualizerMix = 1`)
- AudioLink `_AudioTexture` drives all 3 visualizer modes when present; `_UdonVRVSpectrum`/`_UdonVRVBands` drives them automatically when AudioLink is absent
- All spectrum math tests and static shader/stereo/Udon checks pass via `dotnet test`
