# VR-Video Interactive Showcase & Documentation World

Ready-to-upload Unity `2022.3.22f1` VRChat Worlds SDK (`3.10+`) showcase project demonstrating the reusable **`com.vrvideo.player`** VPM module.

## What Visitors See Inside the World (All in English)

- **Live Multi-Screen Cinema + Synced Visualizer Stage:** Main Cinema Screen, Side Wall Sync Screen, and two flanking AudioLink-reactive stage accent pillars driven simultaneously by `VRVideo/ScreenVisualizer`.
- **Interactive 3-Tab Control Deck:**
  - **Control:** Paste any YouTube, MP4, HLS, or MP3 URL (Direct-First playback with automatic NS8 fallback), seek/volume/loop/lock controls, backend selector, and live Visualizer mode switcher (`Spectrum` / `Radial` / `Wave`).
  - **Playlists:** Local demo MP3 + video tracks + live NS8 synced playlists.
  - **Server Lists:** Quest-safe 64-item paginated browser supporting up to 2,048 items (Jellyfin, JSON/CSV catalogs).
- **10 Exhibition & Documentation Boards:**
  - *Stage Title Banner*, *Side Screen Multi-Screen Sync Plaque*, and *Control Deck Podium Label*
  - *Welcome: What Is VR-Video?* & *Live Demo: Try VR-Video at the Control Deck* (freestanding spawn monoliths)
  - *How It Works 01 — Direct-First Playback + Auto NS8 Fallback*
  - *How It Works 02 — Automatic Audio Visualizer + AudioLink*
  - *How It Works 03 — Zero-Reupload Updates, 2,048-Slot Server Lists & Public Community Catalog*
  - *Comparison — VR-Video vs. Traditional VRChat Players*
  - *For World Creators — Drop-In VPM Package & Self-Hosted NS8 Backend*

## Opening & Rebuilding in Unity

1. Open `test-world/` via **VRChat Creator Companion (VCC)** (Unity `2022.3.22f1` with VRChat Worlds SDK `3.10+` and AudioLink `3.1+`).
2. If prompted on a fresh clone, import **TextMeshPro Essential Resources** (`Window -> TextMeshPro -> Import TMP Essential Resources`).
3. Open `Assets/Scenes/VRVideoTestWorld.unity` (or regenerate it cleanly via `Tools -> VR-Video -> Build Test World Scene`).
4. Build & Upload via the **VRChat SDK Control Panel** (PC / Quest Android / iOS).
