# Changelog

## 1.8.0 — 2026-12-13
- **Twitch & AVPro Scaling / Aspect-Ratio Root-Cause Fix:** Upgraded `VRVideo/ScreenVisualizer` shader and `VRVideoScreenManager` with automatic `Auto Fit` (`_MainTex_TexelSize` + per-renderer `_ScreenAspect` + stereo 3D adjustment), 6 selectable aspect modes (`Auto`, `16:9`, `21:9`, `4:3`, `9:16`, `Fill`), `_MainTex_ST` -> `_AVProTexST` forwarding for D3D11/MediaFoundation stride-padded HLS textures, and dedicated `visualizerOnlyRenderers[]` so tall flanking towers never stretch live video.
- **3-Line Karaoke Stage Mode & Dynamic Room Lyrics:** Extended `VRVideoSubtitleController`, `VRVideoRemoteClient`, and `VRVideoPlayerCore` with 3-line TMP rich-text karaoke display (dimmed previous, bold cyan active, upcoming next + intro countdown), `+/-2.0s` lyrics sync offset controls, auto-activation on LRCLIB lyrics (`isLyrics: true`), pre-baked 512 dynamic room subtitle slots (`/api/v1/dyn/subs/0..511.json`), and singer name display (`[Singer] Title`).
- **True In-World Room PIN Lock:** Added Master/Instance-Owner synced 4-digit World PIN (`ToggleWorldPinLock`, `RegenerateWorldPin`) verified locally against the NS8 server's non-reversible FNV-1a `pinTag` so the PIN never leaves VRChat.
- **SoundCloud Native Audio & Spotify Metadata-Bridge Ready:** Added SoundCloud (`soundcloud.com` / `on.soundcloud.com`) audio-only detection in `VRVideoRules.IsAudioOnlyUrl` and updated all 3 VPM Creator Prefabs (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`) plus the Showcase World.

## 1.6.0 — 2026-12-13
- **4-Tab World-Space Control Deck & 3 Drop-In Creator Prefab Skins:** Upgraded `VRVideoUIController` and `VRVideoSetupWindow` to a 4-tab layout (`Control`, `Playlists`, `Server Lists`, `Display & Remote`) and added 3 self-contained creator prefabs under `Runtime/Prefabs/`: `VRVideo_ModernGlass.prefab`, `VRVideo_CinemaConsole.prefab`, and `VRVideo_ClubDJDeck.prefab`.
- **Cover-Art Display & 5 GPU Visualizer Themes:** Extended `VRVideo/ScreenVisualizer` with a beat-reactive rounded album-art card (`_CoverTex`) and 5 Quest/GLES3-safe themes (`Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`), backed by the SSRF-safe NS8 thumbnail proxy (`<=512x512` JPEG) and strict `IVRCImageDownload.Dispose()` VRAM cleanup.
- **100% GPU Ambilight / Room-Glow:** Added `VRVideo/Ambilight` shader and `VRVideoAmbilightDriver` (9-tap spread UV sampling, Single-Pass Instanced Stereo, zero `ReadPixels`, local `Off` / `Subtle` / `Vivid` presets).
- **3D Cinema & Local Comfort Controls:** Added per-player `3D Stereo` (`2D` / `3D SBS` / `3D Over-Under` via `unity_StereoEyeIndex`), `Aspect Ratio` (`16:9` / `21:9 Cinema` / `4:3`), `Brightness` & `Gamma` sliders, and `2D/3D Spatial Audio` toggle in `VRVideoAudioLinkBridge`.
- **Centralized 5.2s Download Schedulers:** Added prioritized `VRCStringDownloader` and `VRCImageDownloader` queues in `VRVideoRemoteClient` to prevent VRChat 5-second rate-limit collisions across config, catalogs, server lists, subtitles, covers, and remote rooms.
- **QR Web Remote (16 Rooms) & Live Search:** Added 16 isolated Web-Remote channels (`Room 01`–`Room 16`, 256 baked slots/platform, optional 4-digit PIN, live QR codes) and upgraded the mobile-first XSS-safe NS8 web portal (`/`, `/remote/{room}`) with live search across Jellyfin libraries, catalogs, and YouTube.
- **Synced Subtitles (SRT/VTT):** Added `VRVideoSubtitleController` (world-space subtitle overlay, `CC: On/Off`, font size presets, O(log N) binary-search cue sync) backed by NS8 subtitle extraction (`/api/v1/subs/{slot}.json`, `/api/v1/server-lists/subs/{slot}.json`).
- **YouTube Chapters & Optional SponsorBlock Skip:** Added chapter metadata (`< Ch` / `Ch >` navigation) and opt-in SponsorBlock skip segments (`Auto-Skip Sponsors`, owner-synced seek) via additive Protocol v1 fields.
- **Quest / iOS Smart-Transcode & Preferred Audio Language:** Added Jellyfin native HLS + `AudioStreamIndex` selection (`auto`/`deu`/`eng`, 0% NS8 CPU) and opt-in bounded NS8 `ffmpeg` 720p H.264/AAC HLS transcoding with 0% CPU passthrough for compatible H.264/AAC MP4 streams.
- **Social Fair-Play & Moderation:** Added synced Round-Robin **Fair Queue**, quorum-based **Vote-to-Skip** (auto-pruning disconnected voters), and **Approval Queue Mode (`LOCK_APPROVAL`)** with Master/Owner `Approve`/`Reject` controls.
- **100% Protocol v1 Backwards Compatibility:** All new schema fields and baked `VRCUrl[]` arrays are strictly additive (`protocolVersion: 1`), so existing `v1.0`–`v1.2` worlds continue working without re-upload.

## 1.0.0 — 2026-12-12
- Initial release of `com.vrvideo.player` VPM package.
- Added update-stable UdonSharp core (`VRVideoPlayerCore`, `VRVideoRemoteClient`, `VRVideoScreenManager`, `VRVideoAudioLinkBridge`).
- Added VR-stereo GPU Screen Visualizer shader (`VRVideo/ScreenVisualizer`) with automatic Audio-only detection, AudioLink `_AudioTexture` support, and Quest/iOS-safe `_Udon` standalone spectrum fallback.
- Added 1-click Unity Editor rig builder, NS8 v1 256-slot platform baker, and offline YouTube playlist importer.
