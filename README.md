# VR-Video — Update-Stable VRChat World Player (`v2.4.2`) + Optional NethServer 8 Relay (`v2.4.2`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Unity 2022.3](https://img.shields.io/badge/Unity-2022.3-000000.svg?logo=unity)](https://unity.com/)
[![VRChat Worlds SDK >= 3.7](https://img.shields.io/badge/VRChat%20Worlds%20SDK-%3E%3D%203.7-0ea5e9.svg)](https://creators.vrchat.com/)
[![VPM v2.4.2](https://img.shields.io/badge/VPM-v2.4.2-10b981.svg)](https://generablack.github.io/VR-Video/)
[![VCC Repository](https://img.shields.io/badge/VCC%20Repo-GitHub%20Pages-38bdf8.svg)](https://generablack.github.io/VR-Video/)

A drop-in **VRChat World Video, Live-Stream, Radio & Karaoke Player (`com.vrvideo.player` `v2.4.2`)** built for **PC, Meta Quest/Android, and iOS** — all **4 All-In-One 3D Creator Prefabs** ship **pre-baked with the free public community relay (`https://vrvideo.bls-isp.net`)** so QR Web Remote, 24/7 Web Radio, Karaoke & zero-reupload `yt-dlp` updates work immediately via drag-and-drop without hosting a server! Features **Zero-Starvation Startup Loading (~15s Server Lists & Web Radio)**, **Fast Multiplayer Sync (`< 1–2s`)**, **8 sculpted Quest-safe 3D Creator Prefabs** with **1-Click Auto-Attach**, **AudioLink + 5 GPU Visualizers**, **100% GPU Ambilight**, **3D Cinema Comfort**, **Public Creator Event-API + `VRVideoCinemaLightingHook`**, **Synced 3-State Loop & A-B Repeat**, 1-click **Clear NS8 Endpoints** for pure standalone mode, and optional self-hosting via the **NethServer 8 Media Relay (`ns8-vrvideo` `v2.4.2`)**.

> **Start in 60 Seconds — Zero Server Hosting Required:**
> - **1-Click Install in VCC / ALCOM:** Open the **[VR-Video VPM Listing Page](https://generablack.github.io/VR-Video/)** or launch the direct deep-link **[Add to VRChat Creator Companion (VCC)](vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json)**
> - **Manual VPM Repository URL (`Settings -> Packages -> Add Repository`):**
>   ```text
>   https://generablack.github.io/VR-Video/index.json
>   ```
> - **Zero-Config Drag & Drop (`v2.4.2`):** All 4 All-In-One Prefabs (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`, `VRVideo_WallMountTV`) ship pre-baked with the free public community relay (**`https://vrvideo.bls-isp.net`**) — override with your own NS8 server or clear to standalone-only in 1 click inside `Tools -> VR-Video -> Player Setup & NS8 Baker`.
> - **Try It Live in VRChat (Public Showcase World):** **[Launch VR-Video Showcase World](https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7)** *(inspect all 8 3D Creator Prefabs, test Fast Multiplayer Sync, AudioLink, GPU Ambilight, Portable Remote, QR Stand & Cinema Lighting Hook live in VR!)*

> **Publishing a Public VRChat World? (1-Domain Setup):**
> You only need **ONE** domain in **Video Player Allowed Domains** on [`vrchat.com`](https://vrchat.com) — either **`vrvideo.bls-isp.net`** *(default community relay)* or your own self-hosted NethServer 8 domain! Because all **40,000+ live internet radio stations, Jellyfin/Plex/Subsonic media servers, YouTube & Twitch streams** proxy cleanly through that single relay domain, visitors in Public worlds get seamless playback without whitelisting dozens of domains.

---

## Zero-Friction Adoption: Pre-Baked Community Relay, Self-Hosted NS8, or Standalone

VR-Video `v2.4.2` works out of the box immediately on drag-and-drop — and lets every world creator choose their preferred hosting model in 1 click inside `Tools -> VR-Video -> Player Setup & NS8 Baker`:

| Mode | Setup Effort | What You Get Immediately |
|---|---|---|
| **Default — Zero-Config Pre-Baked Community Relay (`https://vrvideo.bls-isp.net`)** | 60 seconds in VCC + drag any of the 4 All-In-One Prefabs into your scene | **Zero server hosting required!** All 4 All-In-One Prefabs & spawned rigs ship pre-baked with the free public community NS8 `v2.4.2` relay — unlocking **512-Room Smartphone PWA Web Remote**, **24/7 Web Radio & Auto-DJ**, **Karaoke Pro 3-Line Lyrics**, **Cross-Platform PC+Quest Cache Pre-Warming**, **Single-Domain Public World HLS Proxy**, and **Zero-Reupload `yt-dlp` Updates** right away alongside **Fast Multiplayer Sync (`< 1–2s`)**, all **8 sculpted 3D Creator Prefabs**, AudioLink, GPU Ambilight & Creator Event-API. |
| **Optional — Self-Hosted NethServer 8 Relay (`ns8-vrvideo` `v2.4.2`)** | 1-click NS8 install + 1-click URL override in `VRVideoSetupWindow` | Full private control over your own domain: private **Plex / Jellyfin / Subsonic / Navidrome** server lists, **Self-Hosted DJ Live-HLS Push & Pull Channels**, **Multi-Tenant World Profiles**, custom **Global & Per-Room Idle Branding**, **Opt-In Server Audio DSP**, **Event Timetables**, **YouTube Anti-Bot `cookies.txt`**, and **Discord Webhooks** — all **100% Protocol `v1` compatible** with existing `v1.6–v2.4` worlds! |
| **Optional — 1-Click Standalone / Direct-First Only** | Click **Clear NS8 Endpoints** in `VRVideoSetupWindow` | Strips all baked relay endpoints in 1 click (`enableRemoteService = false`) for 100% serverless/offline worlds using direct URLs (YouTube, Twitch, MP4, MP3, OGG, HLS) and baked local playlists — keeping **Fast Multiplayer Sync (`< 1–2s`)**, Dual-Backend (AVPro + UnityVideo), AudioLink + 5 GPU Visualizers, 100% GPU Ambilight, 3D Stereo, 0.6s Smooth Fades, Synced Loop/A-B, Fair Queue, Vote-to-Skip, Approval Queue & `VRVideoCinemaLightingHook`. |

> **Release Note `v2.4.2` (Zero-Starvation Startup, Single-Domain Public World Proxy & HTTPS Reverse-Proxy Fix):** `com.vrvideo.player` **`v2.4.2`** introduces the zero-starvation `VRCStringDownloader` bootstrap & fair-yield scheduler (`VRVideoRules.SelectNextStringQueueIndex`, `STR_PRIO_BOOTSTRAP = 0`) so Server Lists & Web Radio catalog load in ~15 seconds on world join instead of waiting behind 5.5s Web-Remote room polling, replaces premature empty-list placeholders with `"Loading Server Lists from <host>..."`, and adds a clearer Public-World 1-Domain `AccessDenied` hint. Paired with **NS8 `v2.4.2`** (trusted Podman/Traefik HTTPS proxy detection + single-domain Public World HLS proxy for Jellyfin/Plex/external HLS streams). 100% Protocol `v1` compatible with existing `v1.6–v2.4` worlds.

---

## Architecture at a Glance

| Component | Path | Responsibility |
|---|---|---|
| **Protocol Contract (`v1`)** | `protocol/v1/` | Frozen, strictly additive HTTP/JSON contract (`config.json` with `2.0s`/`1.0s` sync defaults & `crossPlatformPrewarmEnabled`, `catalog.json` with auto-published `web-radio`, `radio/stations`, `server-lists`, `rooms/{0..511}/state.json` & `rooms/{0..511}/branding/idle.jpg`, `branding/idle.jpg`, `profiles/{slug}/config.json` & `branding/idle.jpg`, `live/channels` & `live/{slug}/index.m3u8`, `subs/*.json`, `playlist/resolve`, platform slots `/api/v1/m/`, `/api/v1/s/`, `/api/v1/rooms/`, relay `/api/v1/r`) — `v1.6–v2.4` worlds continue running without re-uploads. |
| **VRChat VPM Plugin (`v2.4.2`)** | `packages/com.vrvideo.player/` | Update-stable UdonSharp core with **Zero-Starvation Startup Loading (`STR_PRIO_BOOTSTRAP` + fair-yield scheduler)**, **Zero-Config Pre-Baked Community Relay (`https://vrvideo.bls-isp.net`)** across all 4 All-In-One Prefabs & spawned rigs (+ 1-click **Clear NS8 Endpoints** for standalone-only mode), **Fast Multiplayer Sync (`< 1–2s`)** (~90% smaller dynamic `[UdonSynced]` payloads, Owner Ready-Anchor, 1.2s Post-Start Fast-Converge, `+0.25s` AVPro seek compensation, 4.0s anti-thrash cooldown, 5.5s room polling, instant zero-cooldown `ResyncNow()` / smart `ReloadLocal()`), **8 production-grade 3D Creator Prefabs** (4 Complete All-In-One Rigs + 4 Modular Plug-In Add-Ons), **15 deterministically sculpted Quest-safe MIT-licensed Blender `.fbx` hardware models** + 9 shared Unity built-in `Standard` PBR materials, lightweight `VRVideoQrStand` UdonSharp listener, **1-Click Auto-Attach** in `VRVideoSetupWindow`, Dual-Backend (AVPro + UnityVideo incl. AVPro D3D11 single-flip fix) with Auto-Aspect Fit & Multi-Zone Secondary Screens, Per-Room Idle Branding (`Global` / `Custom Poster` / `None`, `[UdonSynced]` + In-World PIN tag verification), Public Creator Event-API + drop-in `VRVideoCinemaLightingHook`, client-side 0.6s Smooth Audio Fades & Audio Zones, Synced 3-State Loop (`Off`/`Single`/`Queue`) & A-B Repeat, Karaoke Pro Stage Callouts & 3-Line Lyrics, 4-Tab Control Deck (2,048-slot In-World Search, honest Server Lists loading UI & In-World PIN), Event-Sync, Now-Playing Toast, Cover-Art + 5 GPU Visualizers + AudioLink, GPU Ambilight & 3D SBS/OU. |
| **NethServer 8 Module (`v2.4.2`)** | `ns8-vrvideo/` | Rootless Podman module with FastAPI + `yt-dlp` auto-updater + `ffmpeg` + `segno` QR generator, **Trusted Podman/Traefik HTTPS Proxy & Single-Domain Public World HLS Proxy** (routes Jellyfin/Plex/external HLS through your single NS8 domain over HTTPS while keeping VRChat-trusted Twitch `ttvnw.net` direct), **Cross-Platform PC+Quest Cache Pre-Warming** (`enableCrossPlatformPrewarm`, max 2 concurrent background jobs, `< 10 ms` cache hits) & **faster live-sync defaults (`2.0s` interval / `1.0s` drift threshold for all `v1.6–v2.4` worlds without re-upload)**, **auto-published in-world `Web Radio (24/7)` catalog** (18 curated HTTPS presets + up to 32 admin custom stations), **dedicated 5-language `Web Radio` portal tab** (`GET /api/v1/radio/stations`, 10 genre quick-chips, 40,000+ Radio-Browser stations), **visible 3-mode 24/7 Auto-DJ (`Global` / `Custom` / `Off`, instant start in empty rooms, Icecast/Shoutcast detection & 1-click Cockpit presets)**, Per-Room Idle Branding (volatile 64 MB LRU cache), Self-Hosted DJ Live-HLS Push & Pull Channels, 512 rooms + Democratic Upvote Queue & Event Timetable, Opt-In Audio DSP (`loudnorm`, `0.75x–1.5x`, `±4 st` pitch-shift, vocal reduction), 5-Language PWA (`/manifest.webmanifest`, `/sw.js`, Mobile Share-Target), YouTube Anti-Bot Diagnostics + `cookies.txt` (`0600`) + PO-Token/Proxy, Discord Webhooks, Plex + Subsonic/Navidrome + Jellyfin Server Lists, Multi-Tenant World Profiles, Community Catalog + Dead-Link Scanner, hardened NS8 Restic Backup & Cockpit UI. |
| **Showcase World (`v2.4.2`)** | `test-world/` | Complete Unity `2022.3.22f1` VRChat demo world featuring Fast Multiplayer Sync (`< 1–2s`), 3D stage hardware (`VRV_StudioSpeakerTower`, `VRV_Cinema_Podium`), dedicated **3D Prefab Showcase Alcove** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `WallMountTV`), unibody `VRVideo_PortableRemote` in its Magnetic Charging Dock, live `VRVideo_QRStand_Tabletop`, `VRV_SecondaryMonitor` at the Bar/DJ desk, live `VRVideoCinemaLightingHook` house-light dimming, GPU Ambilight, Now-Playing Toast, Karaoke/Subtitle Bar, Creator Lab Pods & English exhibition boards. |
| **VPM Repo Builder & Listing** | `scripts/build_vpm_repo.py` | Generates deterministic `.zip` archives (all 8 `.prefab`, 15 `.fbx`, and 9 PBR `.mat` assets + `.meta` + `LICENSE.md` + `README.md`) with SHA-256 checksums, multi-version `index.json` (`--existing-index`), and a zero-CDN Dark-Studio `index.html` with 1-Click VCC & Live Showcase World buttons. |

---

## Creator Prefab Suite (`v2.4.2` — 8 Drop-In 3D Prefabs, Pre-Baked Community Relay & 1-Click Auto-Attach)

All **8 Creator Prefabs** are built on **15 sculpted, Quest-safe, MIT-licensed Blender `.fbx` hardware models** (`650–3,600` tris/model, clean lightmap UVs, `isReadable = false`) sharing **9 Unity built-in `Standard` PBR materials** — with zero third-party shader dependencies across **PC, Meta Quest/Android, and iOS**. All **4 Complete All-In-One Rigs** ship **pre-baked with the free public community relay (`https://vrvideo.bls-isp.net`)** for instant drag-and-drop operation, and can be switched to your own NS8 server or cleared to standalone-only in 1 click.

| Category | Prefab | Included 3D Hardware (`.fbx`) & Best Use Case |
|---|---|---|
| **Complete All-In-One Rig** | `VRVideo_ModernGlass` | Ultra-slim beveled brushed-titanium & smoked-glass 16:9 OLED frame (`VRV_ModernGlass_Frame`), architectural soundbar (`VRV_ModernGlass_Soundbar`), angled floor pedestal (`VRV_ModernGlass_Pedestal`), Ambilight & 4-Tab Control Deck — ideal for modern lounges & apartments. |
| **Complete All-In-One Rig** | `VRVideo_CinemaConsole` | Grand 21:9 walnut & satin-brass proscenium (`VRV_Cinema_Frame21x9`), sloped cinema podium (`VRV_Cinema_Podium`), dual Studio Reference Speaker Towers (`VRV_StudioSpeakerTower`) & Ambilight — ideal for theaters & home cinemas. |
| **Complete All-In-One Rig** | `VRVideo_ClubDJDeck` | Aluminum box-truss stage gantry (`VRV_Club_TrussStage`), Pro DJ Booth with jog-wheels & 4-channel mixer (`VRV_Club_DJBooth`), dual club subwoofer stacks (`VRV_Club_SubStack`), visualizer wings & Vivid Ambilight — ideal for clubs, raves & live DJ stages. |
| **Complete All-In-One Rig** | `VRVideo_WallMountTV` | Frameless 16:9 wall-mount OLED (`Z = 0` flush wall pivot, `VRV_WallTV_Frame`) with articulated VESA bracket, recessed wall control dock (`VRV_WallControlDock`) & Ambilight halo — ideal for bars, bedrooms & walls. |
| **Modular Plug-In Add-On** | `VRVideo_PortableRemote` | Rounded unibody machined-aluminum handheld tablet (`VRV_PortableTablet_Body`, `VRCPickup`) seated in a weighted Magnetic Charging Dock (`VRV_PortableTablet_Dock`) with 1-click `ResetPosition()` snap-back, Loop/A-B controls & live Room QR. |
| **Modular Plug-In Add-On** | `VRVideo_SecondaryScreen_TV` | Beveled 16:9 bar/lounge/DJ preview monitor with swivel yoke (`VRV_SecondaryMonitor`) and zero-copy GPU texture feed for `VRVideoScreenManager.secondaryScreens[]`. |
| **Modular Plug-In Add-On** | `VRVideo_SpeakerTower_AudioLink` | Floor-standing 1.95m studio reference speaker tower (`VRV_StudioSpeakerTower`) with pre-configured 3D `AudioSource` wired for `VRVideoAudioLinkBridge.extraSpeakers[]`. |
| **Modular Plug-In Add-On** | `VRVideo_QRStand_Tabletop` | Weighted anodized-aluminum & glass tabletop QR tent (`VRV_TabletopQrStand`) driven by the lightweight `VRVideoQrStand` UdonSharp listener (`BehaviourSyncMode.None`, shares Core QR texture with zero extra network traffic). |

### 1-Click Auto-Attach Workflow (`Tools -> VR-Video -> Player Setup & NS8 Baker`)

1. Open **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VRVideoSetupWindow`) in Unity — or simply drag any of the **4 Complete All-In-One Rigs** (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`, `VRVideo_WallMountTV`) from `Packages/com.vrvideo.player/Runtime/Prefabs/` into your scene (they already ship pre-baked with the free public community relay `https://vrvideo.bls-isp.net`!).
2. Or pick a rig inside `VRVideoSetupWindow` and click **Create Complete 3D VR-Video Player Rig in Scene** (if you entered your own NS8 URL or World Profile Slug first, it is baked automatically!).
3. Under **Modular Add-Ons (1-Click Auto-Attach to Scene Player)**, click to spawn as many add-ons as your world needs (`Portable Remote + Dock`, `Secondary Screen TV`, `Speaker Tower`, `Tabletop QR Stand`). The setup window automatically detects your scene's `VRVideoPlayerCore`, `VRVideoScreenManager`, `VRVideoAmbilightDriver`, and `VRVideoAudioLinkBridge` and wires every reference with zero manual Inspector dragging.
4. *(Optional — Self-Host or Standalone Only)* Enter your self-hosted **NethServer 8 relay URL** (`v2.4.0+`, 100% Protocol `v1` compatible) and optional **World Profile Slug** and click **Bake NS8 v1 Endpoints**, or click **Clear NS8 Endpoints (Standalone / Direct-First Only)** for pure standalone playback.

---

## Core Capabilities (`v2.4.2` Unity VPM + `v2.4.2` NS8 Server)

### Fast Multiplayer Sync (`< 1–2s`) & NS8 Cross-Platform Cache Pre-Warming (`v2.4.0`)
- **~90% Smaller Compact `[UdonSynced]` Payloads & Zero Join Spam:** All 17 synced queue, skip-voter, and pending-approval arrays compact dynamically to their active length (`0` when idle), blanking redundant URLs for slot/room tracks and capping synced titles at `80` characters while removing redundant `OnPlayerJoined` serialization bursts.
- **Owner Ready-Anchor, 1.2s Post-Start Fast-Converge & `+0.25s` AVPro Seek Compensation:** On fresh track starts, the instance Owner anchors `_syncedStartServerTime` only once buffering finishes (**Ready-Anchor**, eliminating jarring 3–5s double-buffering seeks). Clients converge aggressively `1.2s` after start (**Post-Start Fast-Converge**), AVPro seeks compensate `+0.25s` for decoder flush latency, and a `4.0s` anti-thrash cooldown keeps Quest/mobile playback smooth.
- **Instant Zero-Cooldown `ResyncNow()` & Smart `ReloadLocal()`:** Pressing `Reload` when drifted (`> 0.5s`) immediately time-aligns without hitting VRChat's `5.4s` `LoadURL` rate-limit; pressing again within `4.0s` (or on error/live stream) performs a full reload.
- **Faster `5.5s` Room Polling & NS8 Cross-Platform PC+Quest Cache Pre-Warming (`enableCrossPlatformPrewarm: true`):**
  - Enqueuing a link from a smartphone, Event Scheduler, or 24/7 Auto-DJ pre-warms both **`pc`** and **`android`/Quest** stream caches in parallel before VRChat even polls `state.json`.
  - When a PC user starts a YouTube/Twitch/SoundCloud slot, NS8 automatically pre-warms the counterpart platform (`android` or `pc`) in the background (max 2 deduplicated jobs, fail-open) so cross-platform friends hit a **`< 10 ms` cache hit** instead of waiting 3–5s for a second `yt-dlp` extraction.
- **Instant Live-Sync Upgrade for Existing Worlds (Zero World Re-Upload):** `/api/v1/config.json` ships **`syncIntervalSeconds: 2.0`** *(previously `5.0`)* and **`syncDriftThresholdSeconds: 1.0`** *(previously `2.5`)* out of the box — upgrading every existing `v1.6–v2.3` world immediately after updating NS8.

### Auto-Published `Web Radio (24/7)` Catalog, Web Radio Tab & 3-Mode Auto-DJ
- **Instant In-World Radio in Tab 1 (`Playlists`) — Zero Unity Re-Upload:** NS8 publishes **`Web Radio (24/7)`** (`id: "web-radio"`, `mediaType: "audio"`) straight into `/api/v1/catalog.json` (`publishRadioCatalog: true`), combining up to 32 admin custom favorites (`radioCustomStations`) with 18 curated 24/7 HTTPS MP3/AAC stations (SomaFM, Nightride FM, Chillsynth FM, Radio Paradise, REYFM Lo-Fi, Dance Wave!, Deutschlandfunk Nova, and more) — driving **AudioLink + GPU Visualizers** automatically.
- **Dedicated 5-Language `Web Radio` Portal Tab:** Browse **10 Genre Quick-Chips** (`Top`, `Lo-Fi`, `Synthwave`, `EDM / Club`, `Chillout`, `Pop`, `Rock`, `Jazz`, `Anime / J-Pop`, `German`), search **40,000+ Radio-Browser live stations** (`GET /api/v1/radio/stations`, offline-safe fallback), and trigger **`▶ Play Now`**, **`+ Queue`**, or **`📻 24/7 Auto-DJ`** in one tap.
- **Visible 3-Mode 24/7 Auto-DJ (`Global` / `Custom` / `Off`) with 1-Click Presets:** Live **`Auto-DJ`** badges appear in both the Web Portal and NS8 Cockpit (`Status.vue`). Hosts can switch each room between **`Global`** *(server default)*, **`Custom`** *(room-specific station or 1-click preset — works even when global Auto-DJ is off)*, and **`Off`**. Enabling Auto-DJ on an empty room starts playback immediately with automatic Icecast/Shoutcast audio detection.

### Per-Room Idle Branding (`Global` / `Custom Poster` / `None`) & AVPro D3D11 Fix
- **Room-Specific Event Posters via Smartphone Web Remote:** Any of the 512 Web-Remote rooms can switch between **`Global`** *(server/world-profile poster)*, **`Custom Poster`** *(uploaded PNG/JPEG ≤ 2 MB with 16:9 live preview, normalized to ≤ 1920×1080 JPEG with EXIF stripped)*, or **`None`** *(clean dark idle screen)*.
- **Multiplayer Sync & Zero Backup Bloat:** When **In-World Room PIN Lock** is active, the VRChat instance Owner cryptographically verifies `brandingPinTag` and syncs mode + version via `[UdonSynced]`. Room posters reside strictly in a **volatile 64 MB LRU cache** on NS8 (never bloating Restic backups), auto-clear on room reset/expiry, and are rate-limited and centrally toggled (`enableRoomBranding`, `roomBrandingRequirePin`).
- **AVPro D3D11 Single-Flip Fix:** Proper vertical UV handling in `VRVideo/ScreenVisualizer` prevents upside-down AVPro playback on Windows D3D11.

### Zero-Reupload Updates, Multi-Tenant World Profiles & 1-Click VCC
- **Protocol `v1` Stability:** Once baked in Unity (`Tools -> VR-Video -> Player Setup & NS8 Baker`), all NS8 endpoints remain valid across `yt-dlp`, backend, live-HLS, catalog, radio, and branding upgrades. Without an NS8 server, the player operates seamlessly in standalone Direct-First mode.
- **Multi-Tenant World Profiles:** Host up to 16 isolated world/club profiles on a single NS8 instance (`/api/v1/profiles/{slug}/config.json` & `/branding/idle.jpg`) with dedicated notices, default server lists, Auto-DJ URLs, and idle posters.
- **Multi-Version VPM Repository:** GitHub Actions (`.github/workflows/publish-vpm.yml`) packages each release, preserves version history in `index.json` for easy VCC upgrades/downgrades, and publishes the zero-CDN Dark-Studio listing page to GitHub Pages.

### Self-Hosted DJ Live-HLS Push & Pull Channels (Zero NS8 Firewall Config!)
- **HTTPS-Native Push-HLS Through Traefik (`443`):** DJs stream directly from OBS Custom FFmpeg Output or a 1-line `ffmpeg` command (generated in the Cockpit) to `PUT /api/v1/live/ingest/{slug}/{filename}` with a Bearer Stream Key — **no manual firewall ports required** (`tcp-ports-demand="1"`). Sliding ring buffer (max `128 MB`, auto-offline after 20s idle) served at `GET /api/v1/live/{slug}/index.m3u8`.
- **Pull-Stream Channels & `ON AIR` Strip:** Attach external HLS/Icecast/RTMP sources as named Pull channels; active channels appear as live `ON AIR` cards in the Web Portal for 1-click room playback.

### 512 Rooms, Democratic Upvote Queue, 24/7 Auto-DJ & Event Timetable
- **512 Collision-Free Rooms + 512 Shared Dynamic Pool:** Rooms `Room 001`–`Room 512` (short URLs `/r/1`..`/r/512`, live QR code in VR) with abandoned-room auto-clear, **In-World Room PIN Lock**, **Host/Guest Mode** (`hostOnlyControl`, guest queue cap `1–16`), and **Multi-Instance Watch-Party ("Event-Sync")**.
- **Democratic Upvote Queue:** Optional per-room voting (`POST /api/v1/rooms/{room}/items/{seq}/vote`) stably ranks upcoming tracks by votes without interrupting the active track.
- **Event Timetable & 24/7 Auto-DJ:** Built-in `EventScheduler` (up to 64 weekday/UTC rules) launches scheduled sets/shows into target rooms (with optional Event-Sync) and keeps connected idle rooms alive via cooldown-protected Auto-DJ.

### 5-Language Installable PWA & Mobile Share-Target ("Share -> VR-Video")
- **Zero-CDN Progressive Web App:** The Dark-Studio Web Portal (`/` & `/remote/{room}`) serves `/manifest.webmanifest`, `/sw.js`, and app icons in **English, German, Japanese, French, and Spanish** (`EN, DE, JA, FR, ES`) — strictly XSS-safe (`0` `innerHTML`, `0` external CDNs).
- **Mobile Share-Target:** Share URLs straight from YouTube, SoundCloud, or mobile browsers via the native Android/iOS share sheet (`?shared_url` / `?shared_text`) and enqueue into your active room in one tap.

### Opt-In Server Audio DSP, Client-Side 0.6s Smooth Fades & Karaoke Pro
- **Opt-In Server Audio DSP (`enableAudioDsp: false` default):** CPU-bounded by `maxConcurrentTranscodes` + `500 MB` `/tmp` LRU cap with fail-open fallback:
  - **Loudness Normalization (`loudnorm`):** Consistent loudness across mixed sources (`I=-14`, `TP=-1.5`).
  - **Playback Speed (`0.75x / 1.0x / 1.25x / 1.5x`):** Ideal for dance practice, language study, or speed listening.
  - **Karaoke Pitch-Shift (`±4 st` / `-4..+4` semitones) & Vocal Reduction:** Real-time key shifting and center-channel vocal reduction, paired with **Karaoke Pro Stage Callouts** (singer, pitch, speed, instrumental & up-next) and **3-Line LRCLIB Lyrics**.
- **Client-Side 0.6s Smooth Audio Fades & Audio Zones:** `VRVideoAudioLinkBridge` fades tracks smoothly over `0.6s` and exposes `SetZoneVolumeMultiplier(0..1)` for lounge/zone ducking without overriding the user's volume slider (0% server CPU).

### Public Creator Event-API, `VRVideoCinemaLightingHook`, Loop & A-B Repeat
- **Public Creator Event-API:** Standardized UdonSharp callbacks via `creatorEventListeners[]` (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`) plus read-only getters (`IsPlaying`, `GetActiveMediaType`, `GetActiveSingerName`, `GetLoopMode`, `HasAbLoop`, `GetAbLoopStart`, `GetAbLoopEnd`, `IsEventSyncActive`).
- **Drop-In `VRVideoCinemaLightingHook`:** Zero-code component that smoothly dims `Light[]` house lights across idle, audio-club, and cinema states, toggles club/curtain `GameObject[]` props, and drives optional `Animator` bool parameters.
- **Synced 3-State Loop (`Off` / `Single` / `Queue`) & Synced A-B Repeat:** 100% client-side and network-synced; `Queue` mode automatically re-enqueues finished tracks at the tail, and A-B loops can be set from the Control Deck or Portable Remote.
- **Multi-Zone Secondary Screens:** Drive unlimited bar/DJ/lounge monitors via `VRVideoScreenManager.secondaryScreens[]` with independent per-screen aspect overrides (`16:9` bar TV alongside a `21:9` cinema screen) using zero-copy GPU textures.

### Plex, Navidrome/Subsonic, Jellyfin, Extended Platforms, Operations & Backup Hardening
- **Native Media-Server Adapters:** Connect **Plex** (`X-Plex-Token` + `sectionId`), **Subsonic / Navidrome / OpenSubsonic** (salted MD5 tokens with zero credential leaks, instant cover-art + AudioLink + GPU Visualizer), **Jellyfin**, JSON/CSV catalogs, and curated lists.
- **Broad Platform Support & Community Catalog:** Playback & media-type detection for **YouTube**, **Twitch (Live/Clips/VODs)**, **SoundCloud**, **Spotify Metadata-Bridge**, **40,000+ Radio-Browser stations**, **Vimeo**, **PeerTube**, **Bilibili**, and **NicoNico**, plus an unlimited Community Catalog with 4-layer rate limiting, top charts, and an SSRF-safe Dead-Link Scanner.
- **YouTube Anti-Bot Diagnostics, `cookies.txt` (`0600`) & PO-Token / Proxy:** Manage Netscape `cookies.txt` (`0600`, max `512 KB`, never exported in plaintext), a PO-Token provider, and an outbound proxy in the NS8 Cockpit, and verify live extraction via **Test Extraction** (`yt-dlp` & `deno` diagnostics).
- **Discord Webhooks, Visuals & NS8 Restic Backup Hardening:** SSRF-validated, debounced Discord alerts (Events / Live ON AIR, Community activity, `yt-dlp` bot/error alerts), Jellyfin HLS/FLAC handling & opt-in 720p mobile transcode, 5 GPU Visualizers, AudioLink, 100% GPU Ambilight, 3D Cinema (SBS/OU), privacy-safe Cockpit analytics (0 IP/URL logs), and full `state-include.conf` protection for NS8 Restic backup/restore.

> **VRChat Note:** Using the community relay (`vrvideo.bls-isp.net`) or a self-hosted NethServer 8 domain requires **"Allow Untrusted URLs"** enabled in the VRChat client — and for **Public worlds**, simply add that **ONE** relay domain to **Video Player Allowed Domains** on [`vrchat.com`](https://vrchat.com) so all 40,000+ radios, media servers, YouTube & Twitch proxy cleanly. Direct YouTube and Twitch URLs also work in standalone Direct-First mode without that setting.

---

## Live Showcase World (`test-world/`)

- **Visit Public World in VRChat:** **[Open VR-Video Showcase World](https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7)**
- **Unity Project Source:** [`test-world/`](test-world/README.md) (`Unity 2022.3.22f1`, intentionally ships without a bound Blueprint ID so you can upload directly to your own slot!)

Inside the showcase world you can experience:
- Architectural multi-screen theater with 3D stage hardware (`VRV_StudioSpeakerTower` & `VRV_Cinema_Podium`), synchronized side wall, **Secondary Bar/DJ Monitor** (`VRV_SecondaryMonitor`), **Live `VRVideoCinemaLightingHook`** automatic house-light dimming, AudioLink pillars, **100% GPU Ambilight**, **Now-Playing / Up-Next Toast**, and **3-Line Karaoke / Subtitle Bar**.
- Dedicated **3D Prefab Showcase Alcove** to inspect all 4 Complete Rigs (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `WallMountTV`) up close, a lounge side table with the unibody **`VRVideo_PortableRemote`** in its Magnetic Charging Dock and a live **`VRVideo_QRStand_Tabletop`**, plus interactive **Creator Inputs & Outputs Lab Pods**.
- 4-Tab Control Deck (`v2.4.2` Zero-Starvation Bootstrap, Pre-Baked Community Relay & Fast Multiplayer Sync, 3-State Loop & A-B Repeat, 512-Room QR Web Remote + In-World PIN & Per-Room Idle Branding, 2,048-slot In-World Search) and English documentation boards.

---

## Installation & Quickstart

### 1. Install the VRChat Plugin via VCC / ALCOM (1-Click)

1. Open **[https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)** and click **Add to VRChat Creator Companion (VCC)** *(or open `vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json` directly)*.
2. In VCC or ALCOM under **Manage Project**, add **`VR-Video Player`** (`com.vrvideo.player` `v2.4.2`) to your VRChat Worlds project.
3. Drag any of the **4 Complete All-In-One Rigs** (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`, `VRVideo_WallMountTV`) directly into your scene (**already pre-baked with `https://vrvideo.bls-isp.net` for instant zero-config QR Web Remote, 24/7 Web Radio, Karaoke & `yt-dlp`!**) — or open **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VRVideoSetupWindow`) to spawn rigs, attach **Modular Add-Ons** (`PortableRemote + Charging Dock`, `SecondaryScreen_TV`, `SpeakerTower_AudioLink`, `QRStand_Tabletop`) via **1-Click Auto-Attach**, override with your own NS8 relay URL (`v2.4.0+`) + **World Profile Slug**, or click **Clear NS8 Endpoints** for standalone-only mode.

### 2. Optional: Install the NethServer 8 Module (`v2.4.2`, 100% Protocol `v1` Compatible)

**Recommended via BLS-ISP NethForge (NS8 Software Center):**
- Add the repository URL in the NS8 Software Center:
  ```text
  https://raw.githubusercontent.com/BLS-ISP/ns8-nethforge/repomd/ns8/updates/
  ```
- Install **VR-Video** or update to **`2.4.2`** directly from the Software Center (**zero Unity world re-upload required** — existing `v1.6–v2.4` worlds immediately gain trusted Podman/Traefik HTTPS proxy URLs, Single-Domain Public World HLS proxying, `2.0s`/`1.0s` sync defaults & PC+Quest Cache Pre-Warming).

**Or via NS8 CLI:**
```bash
# Fresh install on node 1:
add-module ghcr.io/generablack/vrvideo:2.4.2 1

# Update an existing instance (no VRChat world re-upload required!):
api-cli run update-module --data '{"module_url":"ghcr.io/generablack/vrvideo:2.4.2","instances":["vrvideo1"]}'
```

**Or build from source (`ns8-vrvideo/`):**
```bash
cd ns8-vrvideo
IMAGETAG=2.4.2 REPO_PREFIX=ghcr.io/<your-org> ./build-images.sh
add-module ghcr.io/<your-org>/vrvideo:2.4.2 1
```
Then open **NS8 Cockpit -> Apps -> VR-Video** to configure your FQDN, Let's Encrypt TLS, `yt-dlp` auto-updates, Cross-Platform Cache Pre-Warming, Web Radio catalog & 24/7 Auto-DJ, DJ Live-HLS channels, Event Timetable, Opt-In Audio DSP, YouTube Anti-Bot Diagnostics, Discord Webhooks, Plex/Subsonic/Jellyfin lists, Multi-Tenant World Profiles, and Idle Branding. See [`ns8-vrvideo/README.md`](ns8-vrvideo/README.md) for the complete server guide.

### 3. Local Tests & VPM Build

```powershell
# Python: Protocol contract + NS8 backend + NS8 module rules + VPM packaging
$env:PYTHONPATH = ".;ns8-vrvideo/backend;ns8-vrvideo/backend/tests"
.\.venv\Scripts\python.exe -m pytest protocol/tests ns8-vrvideo/backend/tests tests/test_vpm_packaging.py -v

# .NET: UdonSharp core rules, Fast Sync, Loop/A-B, Fade, Creator Event-API, Karaoke & lint guards
dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj

# NS8 Cockpit Vue UI build
Push-Location ns8-vrvideo\ui; npm run build; Pop-Location

# Build VPM zip + multi-version index.json + Dark-Studio index.html locally
.\.venv\Scripts\python.exe scripts/build_vpm_repo.py `
  --repo-url https://generablack.github.io/VR-Video `
  --existing-index https://generablack.github.io/VR-Video/index.json
```
Output is written to `dist/vpm/` (`index.html`, `index.json`, and `com.vrvideo.player-2.4.2.zip`).

---

## License

Released under the **[MIT License](LICENSE)** — Copyright (c) 2026 GeneraBlack / BLS-ISP. All UdonSharp scripts, shaders, editor tools, 15 Blender `.fbx` hardware models, 9 PBR materials, and the NethServer 8 module are free to use, customize, and include in public or private VRChat worlds.
