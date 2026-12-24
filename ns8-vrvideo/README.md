# `ns8-vrvideo` — NethServer 8 Media Relay Module (`v2.15.0`)

Self-hosted rootless Podman module for **NethServer 8 (NS8)** implementing the update-stable, backwards-compatible **`v1` protocol contract** for the **[VR-Video Player (`com.vrvideo.player`)](../packages/com.vrvideo.player/README.md)** VRChat world plugin.

Roll out `yt-dlp` extractor updates, faster live-sync tuning, Cross-Platform Cache Pre-Warming, 24/7 Web Radio, Auto-DJ, DJ Live-HLS streams, playlists, and event branding centrally — **without ever re-uploading your VRChat worlds**.

---

## Key Features (`v2.15.0`)

- **Server-Side A/B Program-Out HLS Mixer, Show-Design State & Host Studio `Mixer / Regie` (`v2.15.0`):**
  - Added bounded per-room FFmpeg A/B Program-Out HLS Mixer (`program_mixer.py`, `/api/v1/rooms/{room}/program.m3u8`, `302` slot redirects when enabled, `enableProgramMixer` + `maxProgramMixerRooms` `1..4` settings in NS8 Cockpit `Settings.vue`), auto-queue prewarm hooks, decoupled audio (`AFV`, `audioGainA`/`B`, `muteA`/`B`, `micDucking`), visual mixins (`fade`, `pip_br`, `pip_bl`, `split`), `/mixer/preview.jpg` captures, Browser PFL (`/mixer/pfl/{deck}`), Show-Design Cue/DMX/BPM/Blackout/Curtain/Countdown state (`/show`, `/transport`, SSE `"show"` & `"mixer"`), and the Web Remote Stage Monitor Bar + 6-Slot Cue Deck + 5th Host Sub-Tab `Mixer / Regie`.

## Key Features (`v2.12.0`)

- **Mobile-First 4-Tab Web Remote (`portal_src/`), 3-Tier Security & Real-Time SSE (`v2.12.0`):**
  - Modularized `portal_html.py` into `portal_src/` with 4 mobile tabs (**Queue & Stage**, **Discover**, **Direct**, **Host Studio 🔒**), `<100ms` SSE sync (`/api/v1/rooms/{room}/events`), `GZip` + `ETag`, 4–8 alphanumeric Room PINs + `requirePinForHostControls`, guest DSP gating, allowlisted Audience Reactions (`/react`), `.m3u` session setlist export (`/setlist.m3u`), Event Autopilot (`scheduler.py`), NS8 Cache Inspector (`manage-cache`), and Prometheus `/api/v1/internal/metrics`.
- **Per-List Validator Error Reports & 6 New Catalog Adapters / Streaming Protocols (`v2.12.0`):**
  - Exports per-list validation failures as GitHub-ready **Markdown**, **CSV**, or **JSON** via `Status.vue` / `manage-validator`; supports MPEG-DASH (`.mpd`), `srt://`/`udp://`/`rtp://`/`mms://`, `.pls`/`.xspf`/`.asx` wrappers, extended video/audio containers + `.vtt`/`.srt`/`.ass` sidecars, and `rss_feed`, `archive_org`, `http_index`, `peertube`, `funkwhale`, and `xtream` adapters.

## Key Features (`v2.11.4`)

- **Self-Healing Validator Watchdog, Worker Config & NS8 Admin Dashboard (`v2.11.4`):**
  - **Self-Healing Watchdog & Hard Timeout:** 30s supervisor loop (`_validator_watchdog_loop`) auto-respawns crashed or stalled workers (`validatorStallThresholdSeconds`, default `120s`), enforces hard per-stream `asyncio.wait_for` timeouts (`validatorHardTimeoutSeconds`, default `45s`), and allows `1–8` parallel validator workers (`validatorWorkers`, default `2`) with live hot-reload.
  - **NS8 Cockpit Validator Monitor (`Status.vue` + `Settings.vue` + `manage-validator`):** Real-time KPIs (`Checked/Total`, `Passed/Failed/Waiting`, throughput `checks/min`, ETA, watchdog restarts & timeouts), progress bar, live checking stream ticker, per-catalog breakdown chips, worker/timeout settings, and manual controls (`Refresh`, `Run Sample +25`, `Pause/Resume`, `Recheck Failed`, `Restart Worker`).

- **40,000+ Web Radio Directory Validator & Status Search/Filter Chips (`v2.11.3`):**
  - **40,000+ Web Radio Caching & Audio Probing (`RadioDirectoryManager`):** Caches up to `50,000` playable Radio-Browser stations (`radio-directory-cache.json.gz` under `/data/state`, 12h auto-refresh) alongside curated & custom 24/7 stations (`media_type="audio"`) and interleaves them fairly in `CatalogSourceValidator` alongside server-list catalogs.
  - **Web Remote Source Testing Filters (`status=all|passed|failed|waiting`):** Displays status badges (`Waiting / Passed / Failed Source Testing`) on every radio card (`buildRadioStationCard`) plus status filter chips (`All Statuses`, `Passed`, `Failed / Broken`, `Waiting`) and pagination across Search, 24/7 Web Radio, and Server Catalogs (`GET /api/v1/server-lists/catalog`, `/api/v1/radio/stations`, `/api/v1/search`) so users can also check if a stream exists in a catalog while currently broken.

- **Persistent Background Catalog Source Validator & Web Remote Source Testing (`v2.11.2`):**
  - **Video & Audio Stream Verification:** Gentle round-robin background worker (`CatalogSourceValidator`) continuously verifies all server-list entries across catalogs via `MediaResolver` + `ffprobe` (`video_codec` & `audio_codec` required for `video`/`live`; `audio_codec` required for `audio`).
  - **Restart- & Update-Safe Persistent Cache:** Stores compact verdicts (`server-lists-validation-cache.json.gz` in `/data/state`) keyed by canonical secret-stripped stream hashes so tested statuses survive container restarts, NS8 module updates, catalog refreshes, and Subsonic salt rotations.
  - **Web Remote Source Testing Badges:** Displays `Waiting for Source Testing`, `Passed Source Testing`, or `Failed Source Testing` pills + overall validator progress (`#listsValidationBadge`) across Server Catalogs, search cards, and series episodes.

- **Native `.m3u` / IPTV `.m3u8` Import, RTSP/RTMP/MPEG-TS Live HLS Restreaming & Webstream Fallback (`v2.11.0`):**
  - **Native `.m3u` / IPTV `.m3u8` Playlist Import:** Import IPTV and M3U playlists in the 5-language Web Remote via URL, raw `#EXTM3U` paste, or `.m3u`/`.m3u8` file upload with `group-title` channel filter chips and instant room queueing/playback.
  - **Native `rtsp://`/`rtsps://`, `rtmp://`/`rtmps://` & MPEG-TS (`.ts`/`.m2ts`/`.mts`) Live HLS Restreaming:** Controlled via the **`enableLiveRestream` toggle in NS8 Cockpit UI** (`Settings`), `ffmpeg` performs `-c:v copy` smart remuxing with `-rtsp_transport tcp`, automatic `.ts` VOD detection, and a 90s idle reaper for unused restream jobs.
  - **Extensionless HTTP `Content-Type` Peek & HTML Webstream Fallback:** Inspects extensionless HTTP/HTTPS URLs by `Content-Type` and falls back to public HTML webstream extraction (`<video>`, `<source>`, `og:video`, embedded stream discovery) when direct extractors do not match.
  - **Showcase World Builder Multi-Scene & `PipelineManager` Fix:** Companion Unity showcase builder (`test-world/`) scans sibling `VRVideoTestWorld` scenes and preserves `PipelineManager` `blueprintId` via `SerializedObject` + `PrefabUtility`.

- **Public CDN & Karaoke Mugen (`24k+` Songs) Catalog Adapters, Web Remote Server Catalogs Tab, 50k Trigram/Disk Cache & Configurable PayPal Support (`v2.10.0`):**
  - **Public CDN & Karaoke Adapters (`m3u_catalog` & `json_catalog`, up to `50,000` entries per list):** Built-in parser adapters + **1-Click Recommended Bundle** presets in **NS8 Cockpit -> Server Lists** for `Free-TV` (`global` & `DE`), `iptv-org` (`Movies`, `Music`, `Documentary`, `Deutsch`), `Blender Open Movies` (`video.blender.org`), `SomaFM Radio` (`channels.json`), and **Karaoke Mugen (`kara.moe` — auto-paginated across all 24,600+ curated karaoke tracks with direct hardsubbed `.mp4` streams)**.
  - **Trigram Search Index, LRU Query Cache, Gzipped Disk Cache & 2-Hour Cockpit Auto-Refresh:** Pre-builds a fast O(1) per-list pager & inverted 3-char trigram search index (`GET /api/v1/server-lists/catalog` & `/api/v1/search`), persists `state/server-lists-cache.json.gz` for instant zero-network container restarts, and refreshes in the background on a configurable interval (**120 minutes / 2 hours default**, editable under **NS8 Cockpit -> Settings**).
  - **Web Remote Server Catalogs Tab (`#tabBtnLists`):** Browse, filter by catalog chip, search across all cached 24k+ entries, paginate, and 1-click queue/play directly from the smartphone Web Remote.
  - **Configurable PayPal Donation Link:** Displays an optional PayPal support pill & footer link in the 5-language Web Remote (configurable under **NS8 Cockpit -> Settings**, or hidden when left empty).

- **1-Click Maintenance Mode & Auto-Clear on Update (`v2.9.0`):**
  - **Cockpit Maintenance Strip (`Status.vue` + `manage-maintenance` action):** Announce planned NS8 maintenance in 1 click (`get` | `start` | `stop` | `update`) with 4 English presets or a custom message (max 240 chars), configurable auto-expiry (`15 / 30 / 60 min` or manual), live countdown, and offline `SETTINGS_FILE` fallback via `POST /api/v1/internal/maintenance` (`X-VRVideo-Internal-Token`).
  - **Auto-Clear on NS8 Module Update (`update-module.d/30restart`):** When `maintenanceAutoClearOnUpdate` is enabled, `30restart` automatically calls `clear_maintenance_on_update()` before restarting `vrvideo.service`, clearing active maintenance flags without modifying the permanent admin `notice`.
  - **Additive Protocol `v1` & 5-Language Web Remote Resilience:** Emits additive `maintenance` in `/api/v1/config.json` (`Cache-Control: no-store` while active) and `maintenanceActive` / `maintenanceMessage` in `/api/v1/health` & `/api/v1/rooms/{room}/state.json`. The 5-language PWA Web Remote displays a non-blocking amber `#roomMaintenanceBanner` and transient 502/503 reconnect banner with 5s silent polling without clearing room queues.

- **Option C Remote Moderation Engine & Creator Lobby Kill-Switch (`v2.8.0–v2.9.0`):**
  - **3-Tier Global -> World Profile -> Room PIN Moderation (`DiskModerationStore`):** Manage Global Provider Staff (`Card 7b` in NS8 Cockpit), per-World-Profile overrides (`Card 8`), Privacy Hash Mode (`Dual-FNV-1a-32`), Self-Service Smartphone PWA Event Moderation & Live World Broadcasts, spontaneous `adminRoomStaff[]`, Creator Blacklist (`blockedUsers[]`), and unbypassable per-lobby (`roomShutdown`) / profile (`worldShutdown`) emergency lockdowns (`Status.vue` + `ModerationRosterCard.vue`).

- **Global & World Profile Default Branding Studio (`v2.7.3`):**
  - **NS8 Cockpit Default Studio (`Settings -> Global Default Branding Studio` & per-World Profile Studio Overrides):** Upload independent **Logo** (`1:1`), **Poster** (`1:1`), and **Stage Banner** (`2:1`) atlas slots, configure **2 Brand Colors (`defaultBrandColorA` / `defaultBrandColorB`)**, **Event Title**, **Live Ticker**, and **Default Venue Mode** (`default`, `club`, `bar`, `cinema`, `karaoke`, `panel`, `expo`), persisted on disk (`state/data/branding/` and `state/data/profiles/<slug>/branding/`) and protected by Restic `state-include.conf`.
  - **Additive `config.json` Defaults & Inheritance:** Exposes `idleBrandingLayout`, `defaultVenueMode`, `defaultBrandColorA`, `defaultBrandColorB`, `defaultEventTitle`, and `defaultEventTicker` in `/api/v1/config.json` & `/api/v1/profiles/{slug}/config.json`, plus public slot preview endpoints (`GET|HEAD /api/v1/branding/slot/{slot}` & `/api/v1/profiles/{slug}/branding/slot/{slot}` with `?own=1` and `ETag` / `304`). World Profiles automatically inherit Global studio slots and theme defaults whenever unset and revert cleanly on profile branding clear.

- **Live Room Branding Atlas (`2048×2048`) & Venue Theme Engine (`v2.6.0`):**
  - Hosts can upload independent **Logo** (`1:1` transparent PNG/JPEG), **Poster** (`1:1`), and **Stage Banner** (`2:1`) slots via `POST /api/v1/rooms/{room}/branding/atlas`, composed server-side into a single deterministic `2048×2048` UV atlas JPEG (`quality=86`) cached in the volatile 64 MB LRU cache with crisp per-slot preview endpoints (`GET /api/v1/rooms/{room}/branding/slot/{slot}`).
  - Instant 1-tap **Venue Mode** (`default`, `club`, `bar`, `cinema`, `karaoke`, `panel`, `expo`), **Brand Colors (`brandColorA` / `brandColorB`)**, **Event Title**, and **Live Ticker** updates via `POST /api/v1/rooms/{room}/meta` without re-uploading images.

- **Windows AVPro MediaFoundation Absolute HLS Playlists & 48 kHz AAC Audio (`v2.4.3`):**
  - Rewrites relative segment and tag (`#EXT-X-MAP`, `#EXT-X-KEY`) URIs in transcoded (`/api/v1/transcode/{job}/index.m3u8`) and pushed Live-DJ (`/api/v1/live/{slug}/index.m3u8`) playlists to full `https://...` URLs with exact `Content-Length` headers on `GET` and `HEAD`, preventing Windows MediaFoundation (`WMFSDK`) from resolving relative segments against pre-redirect URLs after a `302`.
  - Clamps all `ffmpeg` HLS audio outputs (`mobile`, `audio-dsp`, `vocal-reduce`) to `48000 Hz` (`-ar 48000`) so `loudnorm` streams remain natively compatible with Windows MediaFoundation, Quest/Android, and iOS AAC decoders.

- **NS8 Podman Reverse-Proxy HTTPS & Single-Domain Public VRChat World HLS Proxy (`v2.4.2`):**
  - Trusts `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-For` from NS8 rootless Podman/Traefik bridge peers (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `::1`, `fc00::/7`, `fe80::/10`, and IPv4-mapped IPv6) while rejecting spoofed forwarded headers from public IPs — ensuring every transcode, token-HLS, live-ingest, and QR URL emits `https://`.
  - When **Stream Proxy Mode (`proxyMode`)** is enabled, external non-VRChat-trusted HLS streams (e.g., Jellyfin, Plex, or custom HLS relays) automatically route through opaque `/api/v1/hls/{token}.m3u8` proxy URLs on your NS8 FQDN while globally-trusted Twitch (`ttvnw.net`) remains direct `302`.
  - **Public VRChat World Tip (Single Domain):** When publishing a **Public** VRChat world, you only need to add **one single domain** (`vrvideo.bls-isp.net` or your own NS8 FQDN) to **Video Player Allowed Domains** in your world settings on `vrchat.com` — all proxied media servers, 40,000+ web radios, transcodes, and external HLS streams stay on that one domain.

- **Cross-Platform PC+Quest Cache Pre-Warming (`enableCrossPlatformPrewarm`):**
  - Enqueuing a link from the Smartphone Web Remote, Event Scheduler, or 24/7 Auto-DJ automatically pre-warms both **`pc`** and **`android`/Quest** stream caches in parallel before VRChat polls `state.json`.
  - When a PC user triggers a YouTube/Twitch/SoundCloud slot, the backend pre-warms the counterpart platform (`android` or `pc`) using up to 2 deduplicated fail-open background jobs so cross-platform friends hit `< 10 ms` cache responses instead of waiting for a second extraction.
- **Faster Live-Sync Defaults (Zero World Re-Upload):** `/api/v1/config.json` delivers `syncIntervalSeconds: 2.0` and `syncDriftThresholdSeconds: 1.0` by default — automatically speeding up sync for all existing `v1.6–v2.4` VRChat worlds.
- **Auto-Published `Web Radio (24/7)` Catalog & 3-Mode Auto-DJ (`Global` / `Custom` / `Off`):**
  - Publishes `Web Radio (24/7)` (`publishRadioCatalog: true`) straight into `/api/v1/catalog.json` (up to 32 admin custom favorites + 18 curated HTTPS streams) alongside a dedicated 5-language `Web Radio` portal tab (`GET /api/v1/radio/stations`, 10 genre quick-chips, 40,000+ Radio-Browser live stations).
  - Visible per-room **Auto-DJ** (`Global`, `Custom` with 1-click presets, or `Off`) with instant start on empty rooms and automatic Icecast/Shoutcast audio detection.
- **Per-Room Idle Branding (`Global` / `Custom Poster` / `None`):** Each of the 512 rooms can upload a custom event poster (`≤ 2 MB`, normalized to `≤ 1920×1080` JPEG with EXIF stripped) stored strictly in a **volatile 64 MB LRU cache** (zero Restic backup bloat) with IP rate limiting and optional In-World Room PIN verification.
- **Self-Hosted DJ Live-HLS Push & Pull Channels:** HTTPS-native Push-HLS through Traefik (`PUT /api/v1/live/ingest/{slug}/{filename}`, Bearer Stream Key, `128 MB` ring buffer, zero manual NS8 firewall rules) plus external Pull-Stream channels (`ON AIR` cards in the Web Portal).
- **512 Rooms, Democratic Upvote Queue, Event Timetable & Multi-Tenant World Profiles:** 512 isolated rooms (`/r/1`..`/r/512`), Host/Guest mode, In-World Room PIN Lock, Watch-Party Event-Sync, up to 64 scheduled timetable rules, and up to 16 isolated Multi-Tenant World Profiles (`/api/v1/profiles/{slug}/config.json` & `/branding/idle.jpg`).
- **Opt-In Server Audio DSP (`enableAudioDsp`):** CPU-bounded `ffmpeg` pipeline (`maxConcurrentTranscodes` + `500 MB` `/tmp` LRU cap, fail-open) supporting EBU R128 Loudness Normalization (`loudnorm`), Playback Speed (`0.75x–1.5x`), Karaoke Pitch-Shift (`±4 st`), and Center-Channel Vocal Reduction.
- **5-Language Installable Mobile PWA:** Dark-Studio Web Portal (`/` & `/remote/{room}`) in **English, German, Japanese, French, and Spanish** (`EN, DE, JA, FR, ES`) with `/manifest.webmanifest`, `/sw.js`, and Mobile Share-Target (`"Share -> VR-Video"`), strictly XSS-safe (`0` `innerHTML`, `0` external CDNs).
- **Media-Server Adapters & Community Catalog:** Native **Plex**, **Subsonic / Navidrome / OpenSubsonic**, and **Jellyfin** server lists, JSON/CSV catalogs, 40,000+ radios, SoundCloud, Spotify metadata bridge, and an unlimited Community Catalog with SSRF-safe Dead-Link Scanner.
- **YouTube Anti-Bot Diagnostics & Discord Webhooks:** Upload Netscape `cookies.txt` (`0600`, max `512 KB`, never exported in plaintext), configure a PO-Token provider or outbound proxy, run live **Test Extraction** (`yt-dlp` + `deno` checks), and receive debounced SSRF-checked Discord webhook alerts.

---

## Included Module Components

- **Backend (`backend/`):** Python 3.12 + FastAPI + `yt-dlp` (with persistent runtime auto-updater in `/data/ytdlp`) + `ffmpeg` + `segno` QR generator, strict Anti-SSRF guard, singleflight deduplication, LRU stream & branding caches, and persistent slot stability.
- **NS8 `imageroot/`:**
  - Actions: `create-module`, `configure-module` (with `01hostname-validation` & `validate-input.json`), `get-configuration`, `manage-maintenance`, `update-ytdlp`, `restore-module`, `clone-module`, `destroy-module` (plus live-ingest, profile, moderation, cookie & test-extraction helpers).
  - Systemd user unit: `systemd/user/vrvideo.service` bound to `127.0.0.1:${TCP_PORT}:8080` with `--pull=missing`.
  - Update hooks: `update-module.d/20pull_images` + `30restart` (auto-clearing active maintenance flags via `clear_maintenance_on_update()` before restart) for seamless upgrades.
  - Hardened Restic backup/restore (`etc/state-include.conf`, `bin/module-dump-state`, `bin/module-cleanup-state`) protecting `settings.json`, `slots.json`, `community.json`, `live-channels.json`, `schedules.json`, `world-profiles.json`, `branding/`, `profiles/`, `ytdlp-cookies.txt`, `idle-branding.jpg`, and `analytics.json` while excluding volatile room branding caches.
- **Cockpit UI (`ui/`):** Vue 2 + `@nethserver/ns8-ui-lib@2.2.2` + `@carbon/vue` (`en` + `de`), built & verified via `npm run build` (`ui/dist/`).

---

## Option A: Install via BLS-ISP NethForge (Recommended)

1. [GeneraBlack/VR-Video](https://github.com/GeneraBlack/VR-Video) automatically builds and publishes `ghcr.io/generablack/vrvideo-app:<semver>` and `ghcr.io/generablack/vrvideo:<semver>` via [publish-ns8.yml](../.github/workflows/publish-ns8.yml).
2. Add the **BLS-ISP NethForge** repository in the NS8 Software Center:
   ```text
   https://raw.githubusercontent.com/BLS-ISP/ns8-nethforge/repomd/ns8/updates/
   ```
   Install **VR-Video** directly from the Software Center — or install via the NS8 CLI:
   ```bash
   add-module ghcr.io/generablack/vrvideo:2.15.0 1
   ```
3. In **NS8 Cockpit -> Apps -> VR-Video -> Settings**:
   - Configure your **Hostname (FQDN)** (e.g. `media.example.com`), enable **Let's Encrypt**, and enable **Force HTTPS**.
   - Configure playlists, custom radio stations, 24/7 Auto-DJ presets, Cross-Platform Cache Pre-Warming, Live-HLS channels, Plex/Subsonic/Jellyfin lists, Multi-Tenant World Profiles, or Idle Event Branding.
4. In Unity (one time per world): open **`Tools -> VR-Video -> Player Setup & NS8 Baker`**, enter your NS8 URL (`https://media.example.com`) and optional World Profile Slug, and click **Bake NS8 v1 Endpoints**.
   - **Publishing a Public VRChat world?** Add just **one domain** (`vrvideo.bls-isp.net` or your own NS8 FQDN, e.g. `media.example.com`) to **Video Player Allowed Domains** in your world's settings on `vrchat.com` (with `proxyMode` enabled, every external stream and HLS relay stays on that single domain).

## Option B: Build Directly on a NethServer 8 Node

```bash
cd ns8-vrvideo
REPO_PREFIX=ghcr.io/generablack IMAGETAG=2.15.0 ./build-images.sh
podman push ghcr.io/generablack/vrvideo-app:2.15.0
podman push ghcr.io/generablack/vrvideo:2.15.0
add-module ghcr.io/generablack/vrvideo:2.15.0 1
```

## Updating Without VRChat World Re-Uploads

- **`yt-dlp` Extractors:** Update automatically on the configured schedule (default: every 12h) or immediately from the NS8 Cockpit (**Update yt-dlp Now**) or CLI:
  ```bash
  api-cli run module/vrvideo1/update-ytdlp
  ```
- **Playlists, Radio, Auto-DJ, Live Channels, Profiles & Idle Branding:** Save changes in the NS8 Cockpit — running VRChat worlds automatically pick up updates on their next poll.
- **Full NS8 Module Upgrade to `2.15.0`:**
  ```bash
  api-cli run update-module --data '{"module_url":"ghcr.io/generablack/vrvideo:2.15.0","instances":["vrvideo1"]}'
  ```

## Option C: Local Development & Testing (Windows / Linux Without NS8)

```powershell
# Run FastAPI directly with Python (from repository root):
$env:VRVIDEO_DATA_DIR = "$PWD\ns8-vrvideo\sample-data"
$env:VRVIDEO_YTDLP_DIR = "$env:TEMP\vrvideo-ytdlp"
$env:PYTHONPATH = "$PWD\ns8-vrvideo\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8080

# Run full backend + protocol + NS8 rule test suite:
$env:PYTHONPATH = ".;ns8-vrvideo/backend;ns8-vrvideo/backend/tests"
.\.venv\Scripts\python.exe -m pytest protocol/tests ns8-vrvideo/backend/tests -v

# Build the NS8 Cockpit Vue UI:
Push-Location ns8-vrvideo\ui; npm run build; Pop-Location

# Or launch with Docker / Podman Compose:
docker compose -f ns8-vrvideo/docker-compose.local.yml up --build
```
Once running, verify `http://127.0.0.1:8080/api/v1/health`, `/api/v1/config.json`, `/api/v1/catalog.json`, and the Mobile PWA Web Portal at `http://127.0.0.1:8080/`.

---

## License

Licensed under the **[MIT License](../LICENSE)** — Copyright (c) 2026 GeneraBlack / BLS-ISP.
