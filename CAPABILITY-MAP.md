# Capability Map: `vr-video`

| Module ID | Responsibility | Depends on |
|---|---|---|
| `protocol-contract` | Frozen, versioned `v1` API contract (JSON schemas for `config.json`, `catalog.json`, rooms, radio, live channels & error envelopes, platform slot URL scheme, and additive backward-compatibility rules) between the VRChat plugin and the NethServer 8 service | — |
| `ns8-media-relay` | Lightweight NethServer 8 rootless container module (`imageroot/`, Cockpit Vue/Carbon UI, Python/FastAPI + `yt-dlp` + `ffmpeg`): automatic `yt-dlp` updates, Cross-Platform PC+Quest Cache Pre-Warming, playlist/radio/live-HLS/room sync & slot mapping, platform-targeted stream resolution/proxy (PC/Quest/iOS), remote configuration & hardened NS8 Restic backup/restore | `protocol-contract` |
| `vrc-player-core` | Update-stable UdonSharp core (`packages/com.vrvideo.player/Runtime/`): Dual-Backend (`VRCAVProVideoPlayer` + `VRCUnityVideoPlayer`), Fast Multiplayer Sync (`< 1–2s`) including late-joiners, Queue/Playlist/Loop/A-B engine, Master/Owner/Approval permissions, Multi-Screen output, AudioLink bridge, Public Creator Event-API, Direct-First URL fallback & NS8 protocol client (`VRCStringDownloader` + `VRCJson` + platform slots) | `protocol-contract` |
| `audio-visualizer` | GPU visualizer shader + Udon driver rendering automatic audio visualization & cover-art on video player screens for audio-only formats (MP3/OGG/Web Radio/video-less streams), driven via AudioLink (`_AudioTexture`) with an automatic Quest/iOS-safe standalone `GetSpectrumData` fallback, plus 100% GPU Ambilight | `vrc-player-core` |
| `vrc-ui-and-editor` | In-world 4-tab control UI, 8 sculpted 3D Creator Prefabs (15 Blender PBR `.fbx` models + 9 shared PBR materials), Unity Editor tooling (1-Click Auto-Attach rig/add-on spawner, NS8 slot baker, offline YouTube playlist importer), VPM `package.json` & VPM repository generator | `vrc-player-core`, `audio-visualizer` |

**Build Order:** `protocol-contract` -> (`ns8-media-relay` || `vrc-player-core`) -> `audio-visualizer` -> `vrc-ui-and-editor`

## Specs Index
- [SPEC-protocol-contract.md](SPEC-protocol-contract.md)
- [SPEC-ns8-media-relay.md](SPEC-ns8-media-relay.md)
- [SPEC-vrc-player-core.md](SPEC-vrc-player-core.md)
- [SPEC-audio-visualizer.md](SPEC-audio-visualizer.md)
- [SPEC-vrc-ui-and-editor.md](SPEC-vrc-ui-and-editor.md)
