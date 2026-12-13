# VR-Video Interactive Showcase & Documentation World (`v1.6.0`)

Ready-to-upload Unity `2022.3.22f1` VRChat Worlds SDK (`3.10+`) showcase project demonstrating the reusable **`com.vrvideo.player`** VPM module and all v1.6.0 features.

## What Visitors See Inside the World (All in English)

- **Live Multi-Screen Cinema + GPU Ambilight + Synced Subtitles:**
  - Main Cinema Screen, Side Wall Sync Screen, and flanking AudioLink-reactive stage pillars driven simultaneously by `VRVideo/ScreenVisualizer` (Cover-Art card + 5 GPU Visualizer themes: `Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`).
  - **100% GPU Ambilight** (`VRVideo/Ambilight` + `VRVideoAmbilightDriver`, default `Subtle`) casting dynamic stage and wall glow directly from the active video or AudioLink palette without `ReadPixels`.
  - **World-Space Subtitle Overlay** (`VRVideoSubtitleController`) mounted cleanly beneath `MainScreen` with local `CC: On/Off` and font-size presets.
- **Interactive 4-Tab Control Deck:**
  - **Control:** Paste any YouTube, MP4, HLS, or MP3 URL (Direct-First playback with automatic NS8 fallback), seek/volume/loop/lock (`Everyone` / `Master` / `Owner` / `Approval`), backend selector, 5-mode Visualizer switcher, **Fair Queue** (Round-Robin), **Vote-to-Skip**, **Chapter navigation (`< Ch` / `Ch >`)**, **Auto-Skip Sponsors**, and **Approval Queue** (`Approve` / `Reject`).
  - **Playlists:** Local demo MP3 + video tracks + live NS8 synced & community playlists.
  - **Server Lists:** Quest-safe 64-item paginated browser supporting up to 2,048 items (Jellyfin, JSON/CSV catalogs).
  - **Display & Remote:** Per-player comfort controls (**3D Stereo** `2D`/`SBS`/`OU`, **Aspect** `16:9`/`21:9`/`4:3`, **Ambilight** `Off`/`Subtle`/`Vivid`, **Spatial Audio** `2D`/`3D`, **Subtitles** `CC` + size, **Brightness** & **Gamma** sliders) alongside the **QR Web Remote** selector (`Room 01`–`Room 16` + live QR code + portal short link).
- **Updated English Exhibition & Documentation Boards:** Showcasing all 10 v1.6.0 features — Cover-Art & 5 Visualizer themes, GPU Ambilight, 3D Cinema & Comfort, QR Web Remote & Live Search across unlimited libraries, Synced Subtitles, Chapters & SponsorBlock, Quest/iOS Smart-Transcode, Fair-Queue/Vote-Skip/Approval, and the 3 Drop-In Creator Prefabs (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`).

## Opening & Rebuilding in Unity

1. Open `test-world/` via **VRChat Creator Companion (VCC)** (Unity `2022.3.22f1` with VRChat Worlds SDK `3.10+` and AudioLink `3.1+`).
2. If prompted on a fresh clone, import **TextMeshPro Essential Resources** (`Window -> TextMeshPro -> Import TMP Essential Resources`).
3. Open `Assets/Scenes/VRVideoTestWorld.unity` (or regenerate the scene, all 9 UdonSharp program assets, and the 3 creator prefabs cleanly via `Tools -> VR-Video -> Build Test World Scene`).
4. Build & Upload via the **VRChat SDK Control Panel** (PC / Quest Android / iOS).
