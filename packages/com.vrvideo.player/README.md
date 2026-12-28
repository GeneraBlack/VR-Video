# VR-Video Player (`com.vrvideo.player`)

Update-stable, cross-platform **VRChat World Video, Live-Stream, Web Radio, Karaoke, Live Event Branding, Club Lightshow & Remote Moderation Player** for **PC, Meta Quest/Android, and iOS** — featuring **22 sculpted 3D Creator Prefabs** (**4 Complete All-In-One Rigs + 4 Modular Plug-In Add-Ons + 5 Club & Disco Lightshow Prefabs + 3 Live Branding & Venue Theme Prefabs + 6 Drop-In Moderation Prefabs** built from **27 Blender 5.3 PBR `.fbx` models**). All **4 All-In-One Rigs** ship **pre-baked with the free public community relay (`https://vrvideo.bls-isp.net`)** for true zero-config drag-and-drop (QR Web Remote, 1-Click Maintenance Mode live display, Remote Moderation & Kill-Switch, Global & Profile Default Branding Studio, 60-Second Event Studio, 24/7 Web Radio, Karaoke & Zero-Reupload `yt-dlp` work immediately without hosting a server!), while creators can override with their own self-hosted **NethServer 8 relay (`ns8-vrvideo` `v3.0.1`, 100% Protocol `v1` compatible)** or click **Clear NS8 Endpoints** for 100% **standalone / Direct-First-only** playback in 1 click inside Unity.

- **Try Live Showcase World in VRChat:** [Launch VR-Video Public Showcase World](https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7)
- **1-Click VCC / ALCOM Repository:** [https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/) (`https://generablack.github.io/VR-Video/index.json`)
- **World Creator API v2 Reference (Real-Time Dual-Bucket Stream, Lossless `VRV2` PNG & 4-Channel Burst Relay):** [WORLD_CREATOR_API_V2.md](https://github.com/GeneraBlack/VR-Video/blob/main/docs/WORLD_CREATOR_API_V2.md)
- **World Creator API v1 Reference (HTTP, UdonSharp Events, Bitfields & Shaders):** [WORLD_CREATOR_API_V1.md](https://github.com/GeneraBlack/VR-Video/blob/main/docs/WORLD_CREATOR_API_V1.md)
- **Full Documentation & Source:** [https://github.com/GeneraBlack/VR-Video](https://github.com/GeneraBlack/VR-Video)

---

## Highlights (`v3.0.1`)

### Curtain-Bridge, Single-Stream Architecture & Show-Director Sync (`v3.0.1`)
- **Single-Player Curtain-Bridge & Zero-Copy Multi-Screen Mirroring (`VRVideoScreenVisualizer.shader`, `VRVideoPlayerCore`, `VRVideoScreenManager`, `VRVideoAudioLinkBridge`):** Strictly one in-world video player consuming one continuous stream (including NethServer 8's server-side A/B Program-Out HLS Mixer `/api/v1/rooms/{room}/program.m3u8`), zero-copy mirrored onto any number of `secondaryScreens[]`, with smooth GPU Curtain-Bridge transitions (`_CurtainMix`) and host dimmer control with zero hard black cuts.
- **Show-Design DMX, Countdown & Remote Transport (`VRVideoRemoteClient`, `VRVideoClubLightshowDriver`, `VRVideoSubtitleController`):** Synced fixture-layer masking (`fixtureMask`), light intensity/speed/BPM, Blackout, Curtain, Screen Dimmer, Mic Ducking, Intermission Countdowns, and Host Studio Transport (`play`/`pause`/`skip`/`restart`) paired with the NS8 `v3.0.1` Program-Out HLS Mixer & Stage Monitor Bar.

### Quality/Eco-Mode & Audience Reactions (`v2.12.0`)
- **Local Per-Player Eco/Quality Mode (`VRVideoPlayerCore`, `VRVideoUIController`, `VRVideoScreenManager`):** Switch locally between `Auto`, `720p`, `480p`, and `Audio-Only` (reduces bandwidth/battery per user with zero synced network load and visualizer fallback).
- **Live Audience Reactions:** Additive Protocol `v1` `reactionSeq`/`lastReactionKind` drives `OnVRVideoAudienceReactionReceived` and a strobe-safe `0.6s` `VRVideoClubLightshowDriver` glow burst.

### VR Wristband Laser Guide & Anti-Accidental Trigger (`v2.11.1`)
- **Native VRChat Controller Pointer (`VRCUiShape`):** Both `Mod_StaffWristband_Visual` (`Wristband_UICanvas`) and `Mod_PortableClipboard` (`Clipboard_UICanvas`) use Quest-safe World-Space `VRCUiShape` UI buttons so VRChat automatically draws its native laser line and hover highlight from the other hand.
- **Gaze/Posture Gate & Double-Tap Confirmation:** `VRVideoStaffWristbandTracker` keeps the wristband UI button disabled when your arm is down or out of view, and requires a 2x confirmation tap within `2.0s` (`TAP 2x` prompt + `WristLed_Armed`) in VR to eliminate accidental clicks.

### 1-Click Maintenance Mode, Live Banner & Double-Sided Spawn Barrier (`v2.11.0`)
- **Instant `state.json` & `config.json` Maintenance Display (`VRVideoRemoteClient` / `VRVideoPlayerCore` / `VRVideoUIController`):** Additive Protocol `v1` maintenance notices sync across instances (`[UdonSynced]`), surface `[MAINTENANCE]` banners immediately on the in-world UI and 5-language Web Remote (via 5s live polling + non-blocking reconnect banner), and auto-clear after NS8 module updates.
- **Double-Sided `SpawnGate_Barrier` Check-In Sign (`VRVideo_Mod_StaffBarrier_And_Banner`):** Closed spawn gates mount `CHECK-IN REQUIRED / PLEASE WAIT FOR STAFF` signage and crossbars on both `-Z` and `+Z` faces so visitors can read instructions from any spawn orientation.

### Remote Moderation Engine, Group Rights & Creator Kill-Switch (`v2.11.0`)
- **3-Tier Option C Inheritance (`Global Provider Staff -> World Profile -> Room PIN`) & Privacy Hash Mode:** `VRVideoRemoteClient` and `VRVideoPlayerCore` apply additive Protocol `v1` `config.json` (`moderation`) and `state.json` fields (`Dual-FNV-1a-32` matching via `VRVideoRules.ComputeModerationIdentityHash`) with zero extra HTTP polls, granting automatic control & moderation to configured Provider Staff via `grantProviderStaffControl = true`.
- **Unbypassable Kill-Switch & 6 Drop-In Moderation Prefabs (`22` Creator Prefabs Total):** Authoritative `roomShutdown`, `worldShutdown`, `blockedUsers[]`, and `adminRoomStaff[]` lock down `VRVideoPlayerCore`, booth doors, pickups, and `/r/{room}` PWA controls, paired with **6 Drop-In Moderation Prefabs** (`VRVideo_Moderation_Core`, `VRVideo_ModConsole_CheckInDesk`, `VRVideo_ModConsole_ControlBooth`, `VRVideo_Mod_HandheldAndWristband`, `VRVideo_Mod_ComicWarningRig` with `PROP_Mod_ComicHammers.fbx` + 2 WAV SFX, and `VRVideo_Mod_StaffBarrier_And_Banner`) and **1-Click Auto-Attach** in `VRVideoSetupWindow`.

### Global & World Profile Default Branding Studio (`v2.7.3`)
- **Zero-Reupload Server & Profile Default Studios (`NS8 v2.11.0` Cockpit):** Configure a persistent **`2048x2048` Logo + Poster + `2:1` Banner Atlas**, **Venue Mode** (`Default / Club / Bar / Cinema / Karaoke / Panel / Expo` or `Inherit Global` per World Profile), **2 Brand Colors** (`defaultBrandColorA` / `defaultBrandColorB`), and **Event Title & Live Ticker** globally (`Card 7`) or per World Profile (`Card 8`) right inside the NethServer 8 Cockpit (`BrandingStudioCard.vue`).
- **Clean 3-Tier Theme Inheritance & World PIN Isolation (`VRVideoRemoteClient` / `VRVideoPlayerCore` / `VRVideoVenueThemeDriver`):** Detached worlds and `BRANDING_GLOBAL` rooms automatically inherit server/profile `atlas2048` layout & venue theme defaults via additive Protocol `v1` `config.json` fields (`Room Override -> World Profile / Global Default -> Safe Default`), while `WorldPIN` checks evaluate strictly against per-room overrides so PIN-locked rooms still inherit Global/Profile branding cleanly.

### Live Room Branding Atlas (`2048x2048`) & Venue Theme Engine (`v2.6.0`)
- **3 Drop-In Live Branding & Venue Theme Prefabs (16 Creator Prefabs Total):** Transform any club, lounge, cinema, or expo room in seconds using **3 new sculpted Blender 5.3 PBR `.fbx` models** (`26` total: `VRV_Brand_WallSign.fbx`, `VRV_Brand_StageBanner.fbx`, `VRV_Brand_VenueConsole.fbx`) with **1-Click Auto-Attach** inside **`Tools -> VR-Video -> Player Setup & NS8 Baker`**:
  - `VRVideo_EventBrand_WallSign.prefab` (`VRV_Brand_WallSign.fbx`) — Framed `1:1` Event Poster Sign with brand-color neon rails and live Event Title / Ticker display.
  - `VRVideo_EventBrand_StageBanner.prefab` (`VRV_Brand_StageBanner.fbx`) — Rigged `2:1` Overhead Stage/DJ Banner with flanking `1:1` Logo Badges and brand-color LED strips.
  - `VRVideo_VenueTheme_Controller.prefab` (`VRV_Brand_VenueConsole.fbx` + `VRVideoVenueThemeDriver`) — Drop-In Live Venue Theme & `2048x2048` Atlas Router with local demo presets and 1-Click Auto-Attach!
- **60-Second Event Studio (Smartphone PWA) & `2048x2048` Atlas:** Upload independent **Logo + Poster + `2:1` Stage Banner** assets, pick **2 Brand Colors** (`brandColorA` / `brandColorB`), type an **Event Title & Live Ticker**, and tap any of **6 Venue Modes (`Club / Bar / Cinema / Karaoke / Panel / Expo` + `Default`)** from your phone via NethServer 8 `v2.6.0+` (`POST /api/v1/rooms/{room}/branding/atlas` & `/meta`, 100% backwards-compatible Protocol `v1` `state.json` fields).
- **`VRVideoBrandingSurface.shader` & `VRVideoVenueThemeDriver.cs`:** Quest-safe Single-Pass Stereo signage shader with automatic `_MainTex` fallback, `_IdleBrandingST` Poster quadrant crop on `VRVideoScreenVisualizer`, World PIN-verified `[UdonSynced]` theme sync, and automatic coordination of `VRVideoClubLightshowDriver`, `VRVideoAmbilightDriver`, neon rails, TMP title/ticker displays, and venue-mode `GameObject[]` sets.

### Club & Disco Lightshow Prefab Suite (`v2.5.0`)
- **5 Drop-In Club & Disco Lightshow Prefabs:** Drop standalone fixtures or a complete pre-wired 6m overhead Box-Truss Rig straight into any club, lounge, or music world — built from **8 sculpted Blender 5.3 PBR `.fbx` models** with **1-Click Auto-Attach** inside **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VR-Video -> Setup Wizard`).
- **4 Quest-Safe Single-Pass Stereo GPU Shaders (Zero Realtime Spotlight Shadows):** `VRVideo/ClubLightBeam` (`VRVideoClubLightBeam.shader`), `VRVideo/ClubLaserFan` (`VRVideoClubLaserFan.shader`), `VRVideo/ClubLedPixelBar` (`VRVideoClubLedPixelBar.shader`), and `VRVideo/ClubDancefloor` (`VRVideoClubDancefloor.shader`) read **AudioLink `_AudioTexture` first** and seamlessly fall back to **`_UdonVRVBands` / `_UdonVRVSpectrum`** standalone audio reactivity with zero realtime shadows and zero hard AudioLink compile dependency.
- **Synced DMX Presets & Per-Player Comfort Controls (`VRVideoClubLightshowDriver`):** Network-synced DMX presets (**`Auto` / `Rave` / `Laser` / `Chill` / `Strobe` / `Off`**) with mechanically clamped pan/tilt sweeps (60 Hz PC / 30 Hz Quest, zero CPU cost when off), paired with local per-player (never synced) **`Strobe-Safe` Comfort Mode** and **Local Brightness Control (`100%` / `60%` / `25%` / `Off`)**.
- **100% Backwards-Compatible Protocol `v1` (`NS8 v2.11.0`):** `ns8-vrvideo` `v2.11.0` adds 1-Click Maintenance Mode, Remote Moderation Engine, Kill-Switch & Cockpit Global/Profile Default Branding Studio while remaining 100% Protocol `v1` compatible with all `v1.6–v2.8` worlds.

### Zero-Starvation Startup Loading & Public-World Clarity (`v2.4.2`)
- **~15s Server Lists & Web Radio Startup:** Centralized `VRCStringDownloader` bootstrap priority (`STR_PRIO_BOOTSTRAP = 0`) and anti-starvation fair yield (`VRVideoRules.SelectNextStringQueueIndex`) prevent `5.5s` Web-Remote room polling from starving initial `config.json`, `catalog.json`, `server-lists/index.json`, and `page 0` loads.
- **Honest Loading UI & Clearer `AccessDenied` Hint:** Displays `"Loading Server Lists from <host>..."` while fetching (instead of prematurely saying no lists exist) and guides visitors & Public world creators clearly when `VideoError.AccessDenied` triggers.

> **Publishing a Public VRChat World? (1-Domain Setup):**
> Add just **ONE** domain (`vrvideo.bls-isp.net` or your own NS8 host) to **Video Player Allowed Domains** on `vrchat.com`. Because all 40,000+ live radio stations, Jellyfin/Plex/Subsonic media servers, YouTube & Twitch streams proxy through that single relay domain, visitors get instant access in Public worlds without maintaining long domain allowlists.

### Zero-Config Pre-Baked Community Relay & 1-Click Standalone Clear (`v2.4.1`)
- **Drag-and-Drop Instant Full Suite:** All 4 All-In-One Creator Prefabs (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`, `VRVideo_WallMountTV`) and newly spawned rigs ship pre-baked with the free public community relay (**`https://vrvideo.bls-isp.net`**) — unlocking the 512-room QR Web Remote, 24/7 Web Radio, Karaoke lyrics, Cross-Platform Cache Pre-Warming, and zero-reupload `yt-dlp` updates immediately with zero server setup.
- **1-Click Custom NS8 Override or Standalone Clear:** Open **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VRVideoSetupWindow`) to re-bake your own self-hosted NethServer 8 (`v2.11.0`) URL + optional World Profile Slug, or click **Clear NS8 Endpoints (Standalone / Direct-First Only)** for a 100% standalone world with zero external relay endpoints.

### Fast Multiplayer Sync & Latency Turbo (`< 1–2s` Lock)
- **~90% Smaller Compact `[UdonSynced]` Payloads & Zero Join Spam:** All 17 queue, skip-voter, and pending-approval arrays dynamically compact to their active length (`0` when idle), blanking redundant URLs for slot/room tracks, trimming titles to 80 characters, and eliminating redundant `OnPlayerJoined` serialization bursts.
- **Owner Ready-Anchor (No Double-Buffering Seeks):** On fresh track starts, the instance Owner anchors `_syncedStartServerTime` to the exact server timestamp once buffering completes — removing jarring 3–5s post-buffer seeks.
- **Tight Drift Lock (`2.0s` / `1.0s`), `1.2s` Fast-Converge, `+0.25s` AVPro Compensation & `4.0s` Anti-Thrash Cooldown:** PC, Quest, and iOS clients converge cleanly within `< 1–2s` after track start while slow-buffering Quest clients never thrash. Web-Remote room polling runs at `5.5s` (nearly 2x faster).
- **Zero-Cooldown Instant Resync (`ResyncNow()` & Smart `ReloadLocal()`):** Pressing `Reload` while drifted (`> 0.5s`) seeks immediately without triggering VRChat's `5.4s` `LoadURL` cooldown; pressing again within `4.0s` (or on error/live stream) performs a full reload.

### 16 Drop-In 3D Creator Prefabs & 1-Click Auto-Attach
Built from **26 Quest-safe, MIT-licensed Blender 5.3 PBR `.fbx` models** (`15` player/stage hardware models + `8` club lightshow models + `3` live branding & venue console models) + **9 shared Unity `Standard` PBR materials** + **Quest-safe Single-Pass Stereo GPU shaders** (`VRVideoBrandingSurface.shader`, 4 Club Lightshow shaders, `VRVideoScreenVisualizer.shader`, `VRVideoAmbilight.shader`, `VRVideoAVProProxy.shader`) with zero third-party shader dependencies:

- **4 Complete All-In-One Rigs (`Runtime/Prefabs/`, Pre-Baked with `https://vrvideo.bls-isp.net`):**
  - `VRVideo_ModernGlass.prefab` — Beveled titanium & smoked-glass 16:9 OLED frame + architectural soundbar + floor pedestal.
  - `VRVideo_CinemaConsole.prefab` — Grand 21:9 walnut & satin-brass proscenium + sloped cinema podium + dual Studio Speaker Towers.
  - `VRVideo_ClubDJDeck.prefab` — Aluminum box-truss gantry + Pro DJ Booth + dual subwoofer stacks + visualizer wings.
  - `VRVideo_WallMountTV.prefab` — Frameless 16:9 wall-mount OLED (`Z = 0` wall pivot) + recessed wall control dock.
- **4 Modular Plug-In Add-Ons (1-Click Auto-Attach):**
  - `VRVideo_PortableRemote.prefab` — Unibody aluminum handheld tablet (`VRCPickup`) in a weighted Magnetic Charging Dock with 1-click `ResetPosition()` snap-back.
  - `VRVideo_SecondaryScreen_TV.prefab` — Bar/Lounge/DJ preview monitor + rear Ambilight strip (`screenManager.secondaryScreens[]`).
  - `VRVideo_SpeakerTower_AudioLink.prefab` — Floor-standing studio reference speaker tower + 3D `AudioSource` (`audioLinkBridge.extraSpeakers[]`).
  - `VRVideo_QRStand_Tabletop.prefab` — Weighted tabletop QR tent + zero-network-overhead `VRVideoQrStand` UdonSharp listener (`core.uiListeners[]`).
- **5 Club & Disco Lightshow Prefabs (`v2.5.0` — 1-Click Auto-Attach):**
  - `VRVideo_MovingHead_Beam.prefab` — Articulated Pan/Tilt Moving Head (`VRV_Light_MovingHead_Base`, `Yoke`, `Head`) + Volumetric Fresnel Beam (`VRV_Light_VolumetricCone`, `VRVideo/ClubLightBeam`).
  - `VRVideo_LaserArray_Bar.prefab` — 1.80m 6-Aperture Laser Bar (`VRV_Light_LaserArray_Bar`) + Dual-Plane Volumetric Laser Fan (`VRVideo/ClubLaserFan`).
  - `VRVideo_LED_StrobeBar.prefab` — 2.20m 16-Segment RGB Pixel Bar (`VRV_Light_LedStrobeBar`, `VRVideo/ClubLedPixelBar`).
  - `VRVideo_Dancefloor_Visualizer.prefab` — 4m × 4m tileable reactive Club LED Deck (`VRV_Light_Dancefloor_Tile`, `VRVideo/ClubDancefloor`).
  - `VRVideo_ClubLightshow_TrussRig.prefab` — Complete 6m Overhead Box-Truss Rig (`VRV_Light_TrussBridge_6m`, 4 phased Moving Heads + 1 Center Laser Bar + 2 Flanking LED Strobe Bars + pre-wired `VRVideoClubLightshowDriver`).
- **3 Live Branding & Venue Theme Prefabs (`v2.6.0` — 1-Click Auto-Attach):**
  - `VRVideo_EventBrand_WallSign.prefab` (`VRV_Brand_WallSign.fbx`) — Framed `1:1` Event Poster Sign (`VRVideo/BrandingSurface`) with brand-color neon rails and live Event Title / Ticker display.
  - `VRVideo_EventBrand_StageBanner.prefab` (`VRV_Brand_StageBanner.fbx`) — Rigged `2:1` Overhead Stage/DJ Banner with flanking `1:1` Logo Badges, dual brand-color LED strips, and wide `2:1` Banner display.
  - `VRVideo_VenueTheme_Controller.prefab` (`VRV_Brand_VenueConsole.fbx` + `VRVideoVenueThemeDriver`) — Drop-In Live Theme & `2048x2048` Atlas Router with local Venue Mode buttons and **1-Click Auto-Attach**.

### World-Builder & Audience Features
- **AudioLink + 5 GPU Visualizers & 100% GPU Ambilight:** Automatic cover-art & music-reactive visualization (`Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`) on audio-only tracks with zero hard AudioLink compile dependency, plus Single-Pass Instanced Stereo GPU Ambilight (`Off` / `Subtle` / `Vivid`) and per-player 3D Cinema Comfort (`2D` / `3D SBS` / `3D OU`, Auto-Aspect Fit, Brightness/Gamma, 2D/3D Spatial Audio).
- **Public Creator Event-API & Drop-In `VRVideoCinemaLightingHook`:** Standardized UdonSharp callbacks (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`) smoothly dim house lights, coordinate `VRVideoClubLightshowDriver`, and toggle club props with zero custom code.
- **Synced 3-State Loop (`Off` / `Single` / `Queue`), Synced A-B Repeat & 0.6s Smooth Audio Fades:** Full client-side loop modes, A-B section repeat, smooth fade-in/out, and `SetZoneVolumeMultiplier(...)` for lounge audio zones.
- **Per-Room Idle Branding (`Global` / `Custom` / `None`) & Moderation:** Synced per-room idle posters with In-World Room PIN verification, Fair Queue, Vote-to-Skip, Approval Queue, Karaoke Pro 3-Line Lyrics, Chapters & SponsorBlock, and Multi-Zone Secondary Screens.

---

## 60-Second Unity Setup (VCC / ALCOM)

1. Add the repository via **[https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)** (1-Click VCC link) or add `https://generablack.github.io/VR-Video/index.json` in VCC / ALCOM, then install **`VR-Video Player`** (`com.vrvideo.player` `v3.0.1`) into your VRChat Worlds project (`Unity 2022.3`, VRChat Worlds SDK `>= 3.7.0`).
2. Either drag any of the 4 All-In-One Prefabs from `Packages/com.vrvideo.player/Runtime/Prefabs/` directly into your scene (**already pre-baked with the free public community relay `https://vrvideo.bls-isp.net`!**) **or** open **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VR-Video -> Setup Wizard` / `VRVideoSetupWindow`).
3. Choose a 3D rig (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, or `WallMountTV`) and click **Create Complete 3D VR-Video Player Rig in Scene**. Optionally click **1-Click Auto-Attach** to wire **Modular Add-Ons** (Portable Remotes, Secondary TVs, Speaker Towers, Tabletop QR Stands), **Club & Disco Lightshow Prefabs** (6m Truss Rig, Moving Heads, Laser Array Bar, LED Strobe Bars, 4m × 4m Dancefloor), and **Live Branding & Venue Theme Prefabs** (`VRVideo_EventBrand_WallSign`, `VRVideo_EventBrand_StageBanner`, `VRVideo_VenueTheme_Controller`) automatically.
4. *(Optional — Self-Hosting or Standalone Only)* Under **NethServer 8 v1 Slot Baker**, leave the pre-baked community relay (`https://vrvideo.bls-isp.net`) for instant zero-config operation, override it with your own self-hosted NS8 relay URL (`ns8-vrvideo` `v2.11.0`, e.g. `https://media.example.com`) + optional **World Profile Slug** and click **Bake NS8 v1 Endpoints**, or click **Clear NS8 Endpoints (Standalone / Direct-First Only)** for pure standalone playback.
5. Build and upload your world for **PC, Meta Quest/Android, and iOS**.

---

## Optional NethServer 8 (`v2.11.0`) Zero-Reupload Relay

The player runs 100% standalone in Direct-First mode without any server. When paired with the optional self-hosted **[NethServer 8 module (`ns8-vrvideo` `v2.11.0`, 100% Protocol `v1` compatible with Unity VPM `v2.11.1`)](https://github.com/GeneraBlack/VR-Video/blob/main/ns8-vrvideo/README.md)**, your uploaded worlds gain — **without ever re-uploading Unity scenes**:

- **Global & World Profile Default Branding Studio (`v2.7.3`):** Configure persistent `2048x2048` Logo + Poster + `2:1` Banner Atlases, Venue Modes, dual Brand Colors, and Event Title/Ticker server-wide or per World Profile in the NS8 Cockpit (`Room -> Profile/Global -> Default` inheritance)
- **60-Second Event Studio & `2048x2048` Atlas Compositor (`v2.6.0`):** Upload Logo + Poster + `2:1` Banner, 2 Brand Colors, Event Title/Ticker, and 6 Venue Modes (`Club / Bar / Cinema / Karaoke / Panel / Expo`) live from the smartphone PWA
- Automatic `yt-dlp` extractor updates & YouTube Anti-Bot Diagnostics
- Windows AVPro MediaFoundation absolute HTTPS `.m3u8` rewriting & `48 kHz` AAC clamping (`v2.4.3+`) plus Single-Domain Public World HLS proxying (`v2.4.2+`)
- **Cross-Platform PC+Quest Cache Pre-Warming** (`< 10 ms` cache hits for cross-platform friends)
- 512-Room 5-Language Mobile PWA Web Remote with Share-Target, Upvote Queue & Event Timetable
- Auto-published `Web Radio (24/7)` in-world catalog, 40,000+ Radio-Browser search & 3-mode 24/7 Auto-DJ
- Self-Hosted DJ Live-HLS Push & Pull Channels, Opt-In Server Audio DSP (`loudnorm`, speed, pitch-shift, vocal reduction), Multi-Tenant World Profiles, and Plex / Jellyfin / Subsonic / Navidrome server lists

---

## License

Licensed under the **[MIT License](LICENSE.md)** — Copyright (c) 2026 GeneraBlack / BLS-ISP.
