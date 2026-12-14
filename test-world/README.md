# VR-Video Interactive Showcase & Documentation World (`v2.5.0`)

Ready-to-upload Unity `2022.3.22f1` VRChat Worlds SDK (`3.10+`) showcase project demonstrating the reusable **`com.vrvideo.player` (`v2.5.0`)** VPM package, all **13 sculpted 3D Creator Prefabs** (**4 Complete All-In-One Rigs** pre-baked with the free public community relay `https://vrvideo.bls-isp.net` + **4 Modular Plug-In Add-Ons** + **5 Club & Disco Lightshow Prefabs**), **23 Blender 5.3 PBR `.fbx` models**, **13 UdonSharp programs**, **Zero-Starvation Startup Loading (~15s)**, and **Fast Multiplayer Sync (`< 1–2s`)** (100% Protocol `v1` compatible with NethServer 8 `v2.4.3`).

- **Try the Live Public Showcase World in VRChat:** **[Launch VR-Video Showcase World](https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7)**
- **Clean Upload Slot:** The cloned `test-world/` scene intentionally ships **without a bound VRChat Blueprint ID**, so creators can open, customize, and upload it directly to their own VRChat world slot without ID conflicts.

> **Publishing a Public VRChat World? (1-Domain Setup):**
> Creators only need **ONE** domain (`vrvideo.bls-isp.net` or their own self-hosted NethServer 8 domain) in **Video Player Allowed Domains** on `vrchat.com` — because all 40,000+ radios, Jellyfin/Plex/Subsonic media servers, YouTube & Twitch streams proxy cleanly through that single domain!

---

## What Visitors Experience Inside the World

- **Live Club & Disco Lightshow Stage (`v2.5.0`):**
  - **Overhead 6m Club Lightshow Truss Rig (`VRVideo_ClubLightshow_TrussRig`):** Mounted above the main stage with 4 phased articulated Pan/Tilt Moving Heads + volumetric Fresnel beams (`VRVideo/ClubLightBeam`), 1 center 1.80m 6-Aperture Laser Array Bar + dual-plane volumetric laser fan (`VRVideo/ClubLaserFan`), and 2 flanking 2.20m 16-Segment RGB LED Strobe Bars (`VRVideo/ClubLedPixelBar`) — 100% Quest-safe Single-Pass Stereo GPU shaders with AudioLink `_AudioTexture` first, automatic `_UdonVRVBands` / `_UdonVRVSpectrum` standalone fallback, and zero realtime spotlight shadows.
  - **Flush 4m × 4m Reactive Club LED Dancefloor (`VRVideo_Dancefloor_Visualizer`):** Installed flush in front of the main stage, reacting live with radial kick-drum bass shockwaves and synthwave chases via `VRVideo/ClubDancefloor`.
  - **Interactive Club Lightshow DMX Console Side Stand:** Control synced DMX presets (**`Auto` / `Rave` / `Laser` / `Chill` / `Strobe` / `Off`**) via `VRVideoClubLightshowDriver`, and test local per-player **`Strobe-Safe` Comfort Mode** and **Brightness Control (`100%` / `60%` / `25%` / `Off`)** right beside the stage.
- **Fast Multiplayer Sync (`< 1–2s`, `v2.4.0`):**
  - Demonstrates ~90% smaller dynamic `[UdonSynced]` payloads, Owner Ready-Anchor (no double-buffering seeks), `2.0s`/`1.0s` drift lock with `1.2s` post-start fast-converge, `+0.25s` AVPro seek compensation, `4.0s` anti-thrash cooldown, `5.5s` room polling, and instant zero-cooldown `ResyncNow()` / smart `ReloadLocal()`.
- **Architectural Multi-Screen Stage + 3D Hardware + Live Lighting Automation:**
  - Main Cinema Screen, Side Wall Sync Screen, sculpted 3D stage speaker towers (`VRV_StudioSpeakerTower`), sloped Cinema Control Podium (`VRV_Cinema_Podium`), and AudioLink-reactive pillars driven simultaneously by `VRVideo/ScreenVisualizer` (Cover-Art card + 5 GPU Visualizer themes: `Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`).
  - **Secondary Bar/DJ Preview Monitor (`VRV_SecondaryMonitor` / `VRVideo_SecondaryScreen_TV`):** Driven via `VRVideoScreenManager.secondaryScreens[]` with zero-copy GPU texture sharing.
  - **Live `VRVideoCinemaLightingHook`:** Automatically dims house lights across idle, audio-club, and cinema playback states and toggles stage accents with zero custom code.
  - **100% GPU Ambilight** (`VRVideo/Ambilight` + `VRVideoAmbilightDriver`), **Now-Playing / Up-Next Auto-Fading Screen Toast**, and **3-Line Karaoke Stage & Subtitle Overlay** (`VRVideoSubtitleController`).
- **Dedicated Rear-Left 3D Prefab Showroom Alcove & Lounge Demo Table:**
  - Inspect all **4 Complete All-In-One 3D Rigs** up close in VR (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`, `VRVideo_WallMountTV`) plus the **5 Club & Disco Lightshow Prefabs** (`VRVideo_MovingHead_Beam`, `VRVideo_LaserArray_Bar`, `VRVideo_LED_StrobeBar`, `VRVideo_Dancefloor_Visualizer`, `VRVideo_ClubLightshow_TrussRig`) crafted from **23 Quest-safe Blender 5.3 PBR `.fbx` models** and **9 shared `Standard` PBR materials**.
  - Grab the upgraded unibody aluminum **`VRVideo_PortableRemote`** from its weighted **Magnetic Charging Dock** (with 1-click `ResetPosition()` snap-back), scan the live **`VRVideo_QRStand_Tabletop`** (`VRVideoQrStand`), and experiment with the interactive **Creator Inputs & Outputs Lab Pods**.
- **Interactive 4-Tab Control Deck:**
  - **Control:** Paste any YouTube, Twitch, SoundCloud, MP4, HLS, or MP3 URL (Direct-First playback with optional NS8 fallback), seek/volume/mute, **3-State Loop (`Off` / `Single` / `Queue`)**, **Synced A-B Repeat**, permissions (`Everyone` / `Master` / `Owner` / `Approval`), backend toggle, 5-mode Visualizer switcher, **Fair Queue**, **Vote-to-Skip**, **Chapter navigation (`< Ch` / `Ch >`)**, **Auto-Skip Sponsors**, and **Approval Queue** (`Approve` / `Reject`).
  - **Playlists:** Built-in demo audio/video tracks + live NS8 synced catalogs (including auto-published `Web Radio (24/7)`) and community playlists.
  - **Server Lists:** Quest-safe paginated browser supporting up to 2,048 items across Jellyfin, Plex, Subsonic/Navidrome, and JSON/CSV catalogs.
  - **Display & Remote:** Per-player comfort controls (**3D Stereo** `2D`/`SBS`/`OU`, **Aspect** `Auto`/`16:9`/`21:9`/`4:3`/`9:16`/`Fill`, **Ambilight** `Off`/`Subtle`/`Vivid`, **Spatial Audio** `2D`/`3D`, **Subtitles** `CC` + size + lyrics offset, **Brightness** & **Gamma** sliders) plus the **512-Room QR Web Remote** selector (`Room 001`–`Room 512`, live QR code, short URL, **In-World Room PIN Lock**, and **Per-Room Idle Branding**).

---

## Opening & Rebuilding in Unity (`2022.3.22f1`)

1. Open `test-world/` via **VRChat Creator Companion (VCC)** or **ALCOM** (`Unity 2022.3.22f1` with VRChat Worlds SDK `3.10+` and AudioLink `3.1+`).
2. If prompted on a fresh clone, import **TextMeshPro Essential Resources** (`Window -> TextMeshPro -> Import TMP Essential Resources`).
3. Open `Assets/Scenes/VRVideoTestWorld.unity` — or regenerate the scene, all **13 UdonSharp programs**, and all **13 sculpted 3D Creator Prefabs** cleanly via **`Tools -> VR-Video -> Build Test World Scene`**.
4. Build & Upload to your own VRChat world slot via the **VRChat SDK Control Panel** (**PC**, **Meta Quest/Android**, and **iOS**).
