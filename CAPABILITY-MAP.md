# Capability Map: `vr-video`

| Module ID | Responsibility | Depends on |
|---|---|---|
| `protocol-contract` | Fest versionierter `v1`-API-Vertrag (JSON-Schemas für `config.json` & `catalog.json`, Plattform-Slot-URL-Schema, Fehlercodes, Rückwärtskompatibilitätsregeln) zwischen VRChat-Plugin und NS8-Dienst | — |
| `ns8-media-relay` | Schlankes NethServer-8-Rootless-Container-Modul (`imageroot/`, Cockpit-Vue/Carbon-UI, Python/FastAPI + `yt-dlp` + `ffmpeg`): `yt-dlp`-Auto-Update, Playlist-Sync & Slot-Mapping, plattformgerechte Stream-Auflösung/Proxy (PC/Quest/iOS), Remote-Config & NS8-Backup/Restore | `protocol-contract` |
| `vrc-player-core` | Update-stabiler UdonSharp-Kern (`packages/com.vrvideo.player/Runtime/`): Dual-Backend (`VRCAVProVideoPlayer` + `VRCUnityVideoPlayer`), Network-Sync inkl. Late-Joiner, Queue/Playlist-Engine, Master/Owner-Lock, Multi-Screen-Ausgabe, AudioLink-Bridge, Direkt-URL-Fallback & NS8-Protokoll-Client (`VRCStringDownloader` + `VRCJson` + Plattform-Slots) | `protocol-contract` |
| `audio-visualizer` | GPU-Visualizer-Shader + Udon-Treiber für automatische Audio-Visualisierung auf Videoplayer-Screens bei reinen Audio-Formaten (MP3/OGG/Radio/video-lose Streams), gespeist über AudioLink (`_AudioTexture`) mit automatischem Standalone-Fallback (`GetSpectrumData`), Quest/iOS-optimiert | `vrc-player-core` |
| `vrc-ui-and-editor` | In-World-Bedienoberfläche & Drop-in-Prefabs, Unity-Editor-Tooling (1-Klick-NS8-Slot-Baking, Editor-YouTube-Playlist-Importer, Scene/Prefab-Setup), VPM-`package.json` & VPM-Repo-Generator | `vrc-player-core`, `audio-visualizer` |

**Build Order:** `protocol-contract` → (`ns8-media-relay` ‖ `vrc-player-core`) → `audio-visualizer` → `vrc-ui-and-editor`

## Specs Index
- [SPEC-protocol-contract.md](SPEC-protocol-contract.md)
- [SPEC-ns8-media-relay.md](SPEC-ns8-media-relay.md)
- [SPEC-vrc-player-core.md](SPEC-vrc-player-core.md)
- [SPEC-audio-visualizer.md](SPEC-audio-visualizer.md)
- [SPEC-vrc-ui-and-editor.md](SPEC-vrc-ui-and-editor.md)
