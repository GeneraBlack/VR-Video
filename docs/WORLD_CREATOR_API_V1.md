# VR-Video API v1 — Complete World Creator & Integration Reference

> **Status:** **Protocol v1 Final (Frozen)** — Strictly additive & 100% backwards-compatible across all `com.vrvideo.player` (`v1.6–v2.23+`) and `ns8-vrvideo` (`v1.x–v2.23+`) releases.
> **Public Community Relay:** `https://vrvideo.bls-isp.net` *(or any self-hosted NethServer 8 `ns8-vrvideo` instance)*
> **Unity Package:** `com.vrvideo.player` (VRChat Worlds SDK `>= 3.7.0`, Unity `2022.3`, PC / Meta Quest / Android / iOS)

This document is the complete, authoritative specification for **VRChat World Creators**, **Map Teams**, **Shader Authors**, and **External Tool / Bot / Stream-Deck Developers** building on top of VR-Video's **Protocol v1** HTTP API and **Unity / UdonSharp Creator API**.

---

## Table of Contents

1. [Architecture & Frozen Protocol v1 Guarantees](#1-architecture--frozen-protocol-v1-guarantees)
2. [Pre-Baked VRChat Client Endpoints (`VRCUrl` Surface)](#2-pre-baked-vrchat-client-endpoints-vrcurl-surface)
3. [Core JSON Payloads & Fast-Sync Rules](#3-core-json-payloads--fast-sync-rules)
4. [Web-Remote, Bot & Stream-Deck REST / SSE API](#4-web-remote-bot--stream-deck-rest--sse-api)
5. [Binary Specs: Atlas 2048 UV Map, Packed Bitfields & PIN/Moderation Hashes](#5-binary-specs-atlas-2048-uv-map-packed-bitfields--pinmoderation-hashes)
6. [Unity / UdonSharp Creator Integration API](#6-unity--udonsharp-creator-integration-api)
7. [Custom Brand-Reactive & Audio-Reactive Shaders](#7-custom-brand-reactive--audio-reactive-shaders)
8. [Quest, Public-World & Performance Checklist](#8-quest-public-world--performance-checklist)

---

## 1. Architecture & Frozen Protocol v1 Guarantees

VR-Video is built around **four core design guarantees** tailored specifically to VRChat's UdonSharp & Quest constraints:

1. **Single-Stream Relay Philosophy:** A VRChat world runs strictly **one** active video player consuming **one** continuous stream from NethServer 8 (including live streams, 24/7 radio, and NS8's server-side A/B Program-Out HLS Mixer `program.m3u8`). Secondary TVs, DJ preview monitors, and bar displays mirror the exact same GPU texture at **zero network/decode cost** (`VRVideoScreenManager.secondaryScreens[]`).
2. **Zero World Re-Uploads:** VRChat cannot build `VRCUrl` objects from runtime strings. All VRChat-facing paths (`/api/v1/bootstrap.json`, `config.json`, `catalog.json`, `m/{platform}/{slot}`, `s/{platform}/{slot}`, `dyn/{platform}/{slot}`, `rooms/{0..511}/state.json`, etc.) are **permanently frozen in v1**. Extractor updates (`yt-dlp`), codec/transcode changes, playlists, server lists, live radio directories, and new additive features ship exclusively on the server.
3. **1-Domain Public-World Allowlist:** Public VRChat worlds only need **one** domain added to **Video Player Allowed Domains** on `vrchat.com` (e.g., `vrvideo.bls-isp.net` or your own NS8 host). All external sources (YouTube, Twitch, SoundCloud, 40,000+ Web Radios, Jellyfin/Plex/Subsonic, IPTV/HLS, RTSP/RTMP) proxy cleanly through that single domain.
4. **Fast Sync Despite VRChat's 5-Second Rate Limit:**
   - VRChat limits `VRCStringDownloader` and `VRCImageDownloader` to **1 request per 5.0 seconds per client** (counted from request start).
   - `VRVideoRemoteClient` runs centralized `5.1s` string / `5.2s` image priority schedulers so requests never collide.
   - `GET /api/v1/rooms/{room}/state.json` implements **Server-Side Adaptive Short Long-Polling** (holds unchanged Owner polls up to `3.8s`, waking immediately in `< 1 ms` via `asyncio.Event` on any room mutation) and embeds `metaRevs` so active rooms skip unnecessary background `config.json`/`catalog.json` fetches.
   - Result: **~0.25–0.5s typical Web-Remote → World reaction time** (even for a solo player!) with zero extra Udon network chatter.

### Protocol v1 Compatibility Rules
- Every public JSON payload sets `"protocolVersion": 1` and treats unknown keys as forward-compatible (`additionalProperties: true`).
- VRChat Udon endpoints **never** require custom HTTP headers or cookies (Udon's `VRCStringDownloader` and `BaseVRCVideoPlayer` cannot attach custom headers).
- Existing fields are never removed, renamed, or type-changed.

---

## 2. Pre-Baked VRChat Client Endpoints (`VRCUrl` Surface)

These are the exact URLs pre-baked into `VRVideoRemoteClient` by **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VRVideoSetupWindow`). Map teams implementing custom clients or compatible backends MUST preserve these exact URL templates.

### 2.1 Bootstrap, Config & Catalogs (`VRCStringDownloader`)

| Endpoint | Methods | Purpose | Notes |
|---|---|---|---|
| `/api/v1/bootstrap.json` | `GET` | **1-Shot Fast Join**: returns `config` + `catalog` + `serverListsIndex` in 1 single gzip JSON (~3.6 KB) | Fallback to individual endpoints if server is older than `v2.23.0` |
| `/api/v1/profiles/{slug}/bootstrap.json` | `GET` | Multi-Tenant World Profile variant of `bootstrap.json` | Applies profile notice, branding & moderation overrides |
| `/api/v1/config.json` | `GET` | Global player defaults, `configRev`, feature flags, maintenance, moderation & default branding | `ETag` / `304`, `GZip` |
| `/api/v1/profiles/{slug}/config.json` | `GET` | Multi-Tenant World Profile config | Inherits Global branding/moderation unless overridden |
| `/api/v1/catalog.json` | `GET` | Server playlists, live channels & auto-published `web-radio` (`slots 0..255`) | `ETag` / `304`, `GZip` |
| `/api/v1/server-lists/index.json` | `GET` | Lightweight metadata & series groups for up to `2,048` items / `32` pages | `ETag` / `304`, `GZip` |
| `/api/v1/server-lists/search-index.json` | `GET` | Flat global title/mediaType array for instant in-world search | Loaded lazily / interactively |
| `/api/v1/server-lists/p/{0..31}.json` | `GET` | Paginated `64`-item chunks of Server Lists (`slot 0..2047`) | Quest-safe low RAM |
| `/api/v1/rooms/{0..511}/state.json` | `GET` | Live Web-Remote Room state (queue, transport, show cues, branding, moderation, reactions, `metaRevs`) | Supports Adaptive Short Long-Polling (`?peek=true`, `?wait=0..4.2`) |
| `/api/v1/subs/{0..255}.json` | `GET` | Synced subtitles / Karaoke lyrics for Catalog slot | Compact cue tuples `[[start, end, text], ...]` |
| `/api/v1/server-lists/subs/{0..2047}.json` | `GET` | Synced subtitles / lyrics for Server List slot | Compact cue tuples |
| `/api/v1/dyn/subs/{0..511}.json` | `GET` | Synced subtitles / Karaoke lyrics for Web-Remote dynamic slot | Compact cue tuples |

### 2.2 Media Playback Endpoints (`BaseVRCVideoPlayer` — AVPro & UnityVideo)

`{platform}` is strictly one of: `pc`, `android` *(Meta Quest / Android)*, `ios`.

| Endpoint | Methods | Purpose | Notes |
|---|---|---|---|
| `/api/v1/m/{platform}/{0..255}` | `GET`, `HEAD` | Catalog playlist slot media stream / `302` redirect | Optional `?q=720p\|480p\|audio` & `?audioLang=auto\|deu\|eng` |
| `/api/v1/s/{platform}/{0..2047}` | `GET`, `HEAD` | Server List slot media stream (Jellyfin/Plex/Subsonic/M3U/PeerTube/etc.) | Automatic platform codec/transcode selection |
| `/api/v1/dyn/{platform}/{0..511}` | `GET`, `HEAD` | Shared dynamic media pool slot used by Web-Remote rooms (`items[].dynSlot`) | Cross-platform pre-warmed + 2-seg HLS prefetch |
| `/api/v1/rooms/{0..511}/{platform}/{0..15}` | `GET`, `HEAD` | Legacy per-room slot route (still supported for `v1.4–v1.6` worlds) | Maps directly to room slot `0..15` |
| `/api/v1/rooms/{0..511}/program.m3u8` | `GET`, `HEAD` | Continuous server-side A/B Program-Out HLS Mixer stream for the room | Single continuous stream to VRChat |
| `/api/v1/live/{slug}/index.m3u8` | `GET`, `HEAD` | Self-hosted DJ / Live Ingest HLS stream | Compatible with PC, Quest & iOS |
| `/api/v1/r` & `/api/v1/r/{platform}?u={url}` | `GET`, `HEAD` | On-demand relay for ad-hoc URLs pasted into `VRCUrlInputField` | SSRF-validated, supports `?mode=auto\|redirect\|proxy` |
| `/api/v1/hls/{token}.{ext}` | `GET`, `HEAD` | Rewritten single-domain HLS manifests & RAM-cached segments (`.m3u8`, `.ts`, `.m4s`, `.mp4`, `.aac`, `.key`) | Absolute HTTPS rewriting for Windows AVPro |

### 2.3 Images, QR Codes & Branding Textures (`VRCImageDownloader`)

| Endpoint | Methods | Purpose | Notes |
|---|---|---|---|
| `/api/v1/rooms/{0..511}/qr.png` | `GET` | 24-bit Truecolor RGB PNG QR code linking to `/r/{room+1}` | RGB PNG avoids Unity 2022 `R8` red-channel bug |
| `/api/v1/branding/idle.jpg` | `GET`, `HEAD` | Global idle branding texture (`single` 16:9 or `atlas2048` 2048×2048) | `ETag` / `304` |
| `/api/v1/profiles/{slug}/branding/idle.jpg` | `GET`, `HEAD` | World Profile idle branding (falls back to Global) | `ETag` / `304` |
| `/api/v1/rooms/{0..511}/branding/idle.jpg` | `GET`, `HEAD` | Per-room custom branding (`atlas.jpg` alias also available) | Serves JPEG or transparent PNG when `logoBgMode == "transparent"` |
| `/api/v1/thumb/{0..255}.jpg` | `GET` | Proxied, Quest-safe cover art for Catalog slot | Resized & SSRF-safe |
| `/api/v1/server-lists/thumb/{0..2047}.jpg` | `GET` | Proxied cover art for Server List slot | Resized & SSRF-safe |
| `/api/v1/dyn/thumb/{0..511}.jpg` | `GET` | Proxied cover art for Web-Remote dynamic slot | Used by Web Remote, OBS Overlay & in-world cover art |

---

## 3. Core JSON Payloads & Fast-Sync Rules

### 3.1 `GET /api/v1/bootstrap.json` (1-Shot Startup)

Combines `config`, `catalog`, and `serverListsIndex` into a single response so newly baked worlds finish bootstrapping in **1 string-download slot (~0.4s)** instead of 3 sequential 5.2s slots (~15.6s).

```json
{
  "protocolVersion": 1,
  "config": { "...exact /api/v1/config.json payload..." },
  "catalog": { "...exact /api/v1/catalog.json payload..." },
  "serverListsIndex": { "...exact /api/v1/server-lists/index.json payload..." }
}
```

### 3.2 `GET /api/v1/config.json`

Key fields consumed by VRChat worlds:

```json
{
  "protocolVersion": 1,
  "configRev": 1842910442,
  "serverVersion": "2.23.0",
  "ytdlpVersion": "2026.12.12",
  "updatedAt": "2026-12-27T22:00:00Z",
  "slotCount": 256,
  "notice": "",
  "defaults": {
    "pcBackend": "avpro",
    "androidBackend": "unity",
    "iosBackend": "unity",
    "retryDelaySeconds": 5.0,
    "maxRetries": 3,
    "syncIntervalSeconds": 2.0,
    "syncDriftThresholdSeconds": 1.0,
    "catalogRefreshSeconds": 300,
    "audioVisualizerEnabled": true,
    "audioExtensions": [".mp3", ".ogg", ".wav", ".flac", ".aac", ".m4a", ".opus"]
  },
  "domainBackendOverrides": { "youtube.com": "avpro", "twitch.tv": "avpro" },
  "remoteRoomsCount": 512,
  "dynamicSlotCount": 512,
  "suggestedFreeRooms": [14, 15, 16, 17, 18, 19, 20, 21],
  "subtitlesEnabled": true,
  "sponsorBlockEnabled": false,
  "hasIdleBranding": true,
  "idleBrandingVersion": "a1b2c3d4e5f60708",
  "idleBrandingLayout": "atlas2048",
  "defaultVenueMode": "club",
  "defaultBrandColorA": "#00E5FF",
  "defaultBrandColorB": "#FF1FAD",
  "defaultBrandColorSurface": "#0D101C",
  "defaultEventTitle": "Friday Night Live",
  "defaultEventTicker": "Welcome! Scan QR to queue tracks.",
  "defaultBrandingFxPacked": 134217664,
  "defaultBrandingExtrasPacked": 0,
  "sceneLayerLabels": ["VIP Barrier", "Stage Fog", "Lounge Tables", "Photo Wall", "DJ Booth", "Dancefloor FX", "Stage Curtain", "Extra Decor"],
  "maintenance": {
    "active": false,
    "message": "",
    "startedAtUnix": 0.0,
    "expiresAtUnix": 0.0,
    "autoClearOnUpdate": true
  },
  "moderation": {
    "revision": 3,
    "matchMode": "hash",
    "hashSalt": "vrv_9f2a...",
    "policy": {
      "spawnProtectionDefault": false,
      "controlBoothStaffOnlyDefault": true,
      "masterFallbackAllowed": true,
      "allowLocalPinUnlock": true,
      "worldShutdown": false,
      "shutdownMessage": ""
    },
    "leadStaff": ["a1b2c3d4e5f60708"],
    "staff": [],
    "vipAutoApprove": [],
    "blockedUsers": []
  }
}
```

### 3.3 `GET /api/v1/rooms/{room}/state.json` — Adaptive Short Long-Polling & `metaRevs`

**Query Parameters:**
- `peek` (`bool`, default `false`): **MUST be set to `true` by browsers, bots, overlays, and monitoring!** When `peek=true`, the server never marks the room as VRChat-connected (`worldConnected`) and **always returns immediately (0 ms hold)**.
- `wait` (`float`, optional `0.0..4.2`): Override the Adaptive Short Long-Poll wait window for this request (`wait=0` forces instant return). When omitted on non-peek VRChat Owner polls, defaults to server `roomLongPollSeconds` (`3.8s`).

**Server-Side Short Long-Poll Behavior (Automatic for VRChat Owners):**
- Returns **immediately (0 ms)** on: `peek=true`, `wait=0`, first poll or idle gap `> 12s`, any state change since previous Owner poll (`world_state_fp` changed), or global concurrency cap (`512`).
- Otherwise holds up to `3.8s` on an `asyncio.Event` and wakes up **within `< 60 ms`** (including `50 ms` micro-coalescing) whenever any room mutation, global maintenance, or config/catalog update occurs.
- Changes in `activeListeners` (browser visitors opening/closing the Web Remote) do **not** wake VRChat's long-poll.

**Client `metaRevs` Optimization:**
Every `state.json` includes:
```json
"metaRevs": {
  "configRev": 1842910442,
  "catalogRev": 12,
  "serverListsRev": 7,
  "moderationRev": 3
}
```
While a VRChat Owner is actively polling a room (`state.json` succeeded within the last `15s`), it skips periodic `45s` `config.json` heartbeats and `300s` full refreshes — fetching `config.json`, `catalog.json`, or `server-lists/index.json` **only** when the corresponding `metaRevs.*` integer changes.

**Complete `state.json` Structure (Grouped by Subsystem):**

| Group | Key Fields | Description |
|---|---|---|
| **Identity & Health** | `protocolVersion`, `room` (`0..511`), `revision`, `updatedAt`, `expiresAt`, `worldConnected`, `lastPollAgoSeconds`, `activeListeners`, `serverNow`, `serverNowUnix`, `metaRevs` | Core room lifecycle & clock alignment |
| **Queue & Playback** | `items[]` (`slot`, `dynSlot`, `seq`, `title`, `artist`, `duration`, `mediaType`, `preferredBackend`, `hasThumbnail`, `hasSubtitles`, `submittedBy`, `dedication`, `playNow`, `pinTag`, `playbackStatus`, `errorCode`, `errorMessage`, `pitchSemitones`, `playbackSpeed`, `vocalReduce`, `votes`, `chapters[]`), `nextSlot`, `nextTitle`, `nextPrewarmHint` | Active stage track is `items[0]` (highest `seq` among `playNow` / ordered queue) |
| **Two-Way Transport** | `transportSeq`, `transportPaused`, `transportPositionSec`, `transportUpdatedAtUnix`, `transportSeekSeq`, `transportVolume` (`-1` inherit or `0..1`), `transportPinTag` | Play/Pause/Seek/Volume from Web Remote with clock-drift compensation |
| **Show Director & Mixer** | `cueSeq`, `activeCueName`, `fadeSeconds`, `lightIntensity`, `lightSpeed`, `showBpm`, `fixtureMask`, `blackoutActive`, `curtainActive`, `screenBrightness`, `audioDucking`, `countdownTitle`, `countdownUntilUnix`, `programMixerEnabled`, `programMixerUrl`, `cues[]` | Live DMX, curtain, dimmer, mic ducking, countdown & Program-Out HLS Mixer |
| **Display Overrides** | `displaySeq`, `displayPinTag`, `visualizerMode`, `lightshowPreset`, `stereoMode`, `aspectMode`, `ambilightPreset` | `"inherit"` or explicit enum override |
| **Branding Engine v2** | `brandingMode` (`global\|custom\|none`), `brandingLayout` (`single\|atlas2048`), `brandingMediaType`, `brandingVersion`, `brandingSeq`, `brandingPinTag`, `venueMode`, `brandColorA`, `brandColorB`, `brandColorSurface`, `eventTitle`, `eventTicker`, `brandingFxPacked`, `brandingExtrasPacked`, `brandDropSeq`, `brandDropKind`, `hasStingerJingle`, `sceneLayerLabels[]` | Full room visual theme, atlas version, packed FX/extras & Brand-Drop trigger |
| **Moderation & Safety** | `pinProtected`, `hostOnlyControl`, `moderationSeq`, `moderationPinTag`, `moderationMatchMode`, `moderationHashSalt`, `roomSpawnProtection`, `roomControlBoothLock`, `roomPanicLockdown`, `roomGroupControlMode`, `roomStaff[]`, `roomVipAutoApprove[]`, `roomBlockedUsers[]`, `adminRoomStaff[]`, `roomBroadcastSeq`, `roomBroadcastText`, `roomShutdown`, `roomShutdownReason` | 3-Tier Option C rights, broadcasts & unbypassable lobby kill-switch |
| **Party & Maintenance** | `reactionsEnabled`, `reactionSeq`, `lastReactionKind`, `lastReactionBy`, `voteSkipThreshold`, `repeatQueue`, `upvoteQueueEnabled`, `eventSyncEnabled`, `eventStartedAtUnix`, `activePoll`, `savedSetlists[]`, `recentPlayed[]`, `maintenanceActive`, `maintenanceMessage` | Reactions, polls, setlists, event-sync & live maintenance banner |

---

## 4. Web-Remote, Bot & Stream-Deck REST / SSE API

External tools (Stream Decks, Discord bots, stage automation scripts, custom web UIs) can control any VRChat room (`room` = `0..511`, displayed to users as Room `1..512`) over standard HTTP JSON. If a room has a PIN set, pass `"pin": "<4-8 alnum>"` in the JSON body (or `?pin=` on `DELETE`).

### 4.1 Queue, Transport & Playback

| Endpoint | Method | Body / Params | Description |
|---|---|---|---|
| `/api/v1/rooms/{room}/enqueue` | `POST` | `{ url, title?, artist?, duration?, mediaType?, playNow?, submittedBy?, dedication?, pitchSemitones?, playbackSpeed?, vocalReduce?, normalizeAudio?, pin? }` | Enqueue or immediately play (`playNow: true`) any URL (YouTube, Twitch, SoundCloud, Spotify, Jellyfin, HLS, RTSP/RTMP, Radio, MP4/MP3). Automatically pre-warms PC+Quest & prefetches HLS live edge! |
| `/api/v1/rooms/{room}/transport` | `POST` | `{ action: "play"\|"pause"\|"toggle"\|"seek"\|"volume"\|"restart"\|"skip", positionSec?, volume?, pin? }` | Spotify-Connect style live transport control |
| `/api/v1/rooms/{room}/advance` | `POST` | `{ pin? }` | Advance to next queued track (honors `repeatQueue`) |
| `/api/v1/rooms/{room}/shuffle` | `POST` | `{ pin? }` | Shuffle upcoming queue items while keeping the active track playing |
| `/api/v1/rooms/{room}/items/{seq}` | `DELETE` | `?pin=` | Remove a single item by sequence number |
| `/api/v1/rooms/{room}/items/{seq}/move` | `POST` | `{ direction: "up"\|"down"\|"top", pin? }` | Reorder queue item |
| `/api/v1/rooms/{room}/items/{seq}/vote` | `POST` | `{}` | Toggle upvote on a queued item |
| `/api/v1/rooms/{room}/items/{seq}/retry` | `POST` | `{ pin? }` | Retry resolution on an errored queue item |
| `/api/v1/rooms/{room}/skip-vote` | `POST` | `{}` | Cast democratic Vote-to-Skip (auto-advances at `voteSkipThreshold`) |
| `/api/v1/rooms/{room}/clear-errors` | `POST` | `{ pin? }` | Remove all failed items from queue |
| `/api/v1/rooms/{room}` | `DELETE` | `?pin=` | Clear entire room queue |
| `/api/v1/rooms/{room}/setlist.m3u` | `GET` | — | Export current queue as `#EXTM3U` playlist |

### 4.2 Live Show Director, Branding, Mixer & Reactions

| Endpoint | Method | Body / Params | Description |
|---|---|---|---|
| `/api/v1/rooms/{room}/show` | `POST` | `{ activeCueName?, fadeSeconds?, lightIntensity?, lightSpeed?, showBpm?, fixtureMask?, blackoutActive?, curtainActive?, screenBrightness?, audioDucking?, countdownTitle?, countdownSeconds?, pin? }` | Fire lighting cues, blackout, curtain, screen dimmer, mic ducking or intermission countdown (smoothly interpolated in-world!) |
| `/api/v1/rooms/{room}/meta` | `POST` | `{ label?, hostOnlyControl?, eventSyncEnabled?, upvoteQueueEnabled?, autoSkipOnError?, reactionsEnabled?, guestDspAllowed?, venueMode?, brandColorA?, brandColorB?, brandColorSurface?, eventTitle?, eventTicker?, brandingStudio?, visualizerMode?, lightshowPreset?, stereoMode?, aspectMode?, ambilightPreset?, pin? }` | Instant lightweight room theme, venue mode, display mode & policy update (no atlas image rebuild!) |
| `/api/v1/rooms/{room}/branding/atlas` | `POST` | `{ logoBase64?, posterBase64?, bannerBase64?, partner1..3Base64?, slide1..4Base64?, clearSlots?, venueMode?, brandColorA?, brandColorB?, brandColorSurface?, eventTitle?, eventTicker?, brandingStudio?, pin? }` | Compose & publish a `2048x2048` room branding atlas |
| `/api/v1/rooms/{room}/branding/drop` | `POST` | `{ kind?: "confetti"\|"spark"\|"burst", pin? }` | Trigger synchronized in-world 3D Brand-Drop particle celebration |
| `/api/v1/rooms/{room}/branding/stinger/play` | `POST` | `{ pin? }` | Play generated room stinger video/jingle |
| `/api/v1/rooms/{room}/branding/kits/{kit_id}/apply` | `POST` | `{ pin? }` | Apply a saved Brand Kit to the room in 1 click |
| `/api/v1/rooms/{room}/branding` | `DELETE` | `?mode=global\|none&pin=` | Reset room branding to Global or None |
| `/api/v1/rooms/{room}/react` | `POST` | `{ kind: "clap"\|"love"\|"star"\|"fire"\|"cheer", by? }` | Send audience reaction (triggers `OnVRVideoAudienceReactionReceived` + lightshow glow burst) |
| `/api/v1/rooms/{room}/mixer` | `POST` | `{ action: "enable"\|"disable"\|"cut"\|"fade"\|"load_deck"\|"layout"\|"audio", ... }` | Control server-side A/B Program-Out HLS Mixer |
| `/api/v1/rooms/{room}/pin` | `POST` | `{ pin, currentPin? }` | Set or clear Room PIN (`4–8` alphanumeric chars) |
| `/api/v1/rooms/{room}/moderation` | `POST` | `{ roomSpawnProtection?, roomControlBoothLock?, roomPanicLockdown?, roomGroupControlMode?, roomStaff?, roomVipAutoApprove?, roomBlockedUsers?, broadcastText?, pin? }` | Update live room moderation overrides or send in-world host broadcast |

### 4.3 Real-Time SSE, OBS Overlay, Discovery & Health

- **Real-Time SSE Events:** `GET /api/v1/rooms/{room}/events` — emits `event: state`, `event: show`, `event: reaction`, `event: mixer` with full JSON payloads in `< 100 ms`.
- **OBS Browser Source Overlay:** `GET /overlay/{1..512}?theme=glass|neon|minimal&compact=0|1&align=left|right` — transparent, zero-XSS Now-Playing overlay driven by SSE.
- **Discovery & Search:** `GET /api/v1/search?q=...`, `GET /api/v1/radio/stations?q=...`, `GET /api/v1/series?q=...`, `GET /api/v1/quick-start`, `POST /api/v1/playlist/resolve`, `POST /api/v1/spotify/resolve`.
- **Health Check:** `GET /api/v1/health` — returns `{ status, serverVersion, ytdlpVersion, slotCount, playlistCount, maintenanceActive, ... }`.
- **DJ Live-HLS Ingest:** `PUT /api/v1/live/ingest/{slug}/{filename}` (bearer token auth) → served publicly at `/api/v1/live/{slug}/index.m3u8`.

### 4.4 Standard Error Envelope

All error responses return a uniform JSON envelope:

```json
{
  "error": {
    "code": "EXTRACTION_FAILED",
    "message": "Human-readable explanation",
    "details": {}
  }
}
```

Valid `error.code` values: `INVALID_URL`, `SLOT_NOT_FOUND`, `UNSUPPORTED_PLATFORM`, `EXTRACTION_FAILED`, `RATE_LIMITED`, `UPSTREAM_UNAVAILABLE`, `INTERNAL_ERROR`.

---

## 5. Binary Specs: Atlas 2048 UV Map, Packed Bitfields & PIN/Moderation Hashes

### 5.1 Branding Atlas `2048×2048` Quadrant Coordinates

When `brandingLayout == "atlas2048"`, the single texture downloaded via `VRCImageDownloader` contains 3 deterministic slots (zero extra image downloads!):

| Slot | Constant (`VRVideoRules`) | Pixel Box (Top-Left Origin) | Unity UV `_VRV_AtlasST` `(scaleX, scaleY, offsetX, offsetY)` | Aspect |
|---|---|---|---|---|
| **Logo** | `BRANDING_SLOT_LOGO` (`0`) | `(0, 0) .. (1024, 1024)` | `(0.5, 0.5, 0.0, 0.5)` | `1:1` |
| **Poster** | `BRANDING_SLOT_POSTER` (`1`) | `(1024, 0) .. (2048, 1024)` | `(0.5, 0.5, 0.5, 0.5)` | `1:1` (or `2×2` carousel grid) |
| **Banner** | `BRANDING_SLOT_BANNER` (`2`) | `(0, 1024) .. (2048, 2048)` | `(1.0, 0.5, 0.0, 0.0)` | `2:1` |
| **Full** | `BRANDING_SLOT_FULL` (`3`) | `(0, 0) .. (2048, 2048)` | `(1.0, 1.0, 0.0, 0.0)` | `1:1` |

### 5.2 Packed Bitfields (`brandingFxPacked`, `brandingExtrasPacked`, `fixtureMask`)

Packed into compact non-negative integers for minimal `[UdonSynced]` bandwidth (bit-identical between Python `rooms.py` and C# `VRVideoRules.cs`):

**`brandingFxPacked` (31-bit, default `134217664`):**

| Bits | Field | Values |
|---|---|---|
| `0..2` | `signageEffect` | `0`=Static, `1`=Pulse, `2`=Scanline, `3`=Sweep, `4`=AudioLink |
| `3..4` | `frameStyle` | `0`=Neon, `1`=Minimal, `2`=None |
| `5` | `logoTransparent` | `0`=Opaque/Studio, `1`=Alpha Cutout |
| `6..12` | `roomBrightnessPct` | `0..100` (`%`), `127`=Inherit World Default |
| `13..19` | `neonIntensityPct` | `0..100` (mapped to `0.0..2.0×`), `127`=Inherit |
| `20..26` | `fogDensityPct` | `0..100` (`%` of `maxFogDensity`), `127`=Inherit |
| `27` | `goboEnabled` | `0`=Off, `1`=On |
| `28` | `goboRotate` | `0`=Static, `1`=Rotate |
| `29..30` | `carouselSlides` | `0`=Off (1 slide), `1`=2, `2`=3, `3`=4 slides |

**`brandingExtrasPacked` (24-bit, default `0`):**

| Bits | Field | Values |
|---|---|---|
| `0..7` | `sceneLayerMask` | 8-bit on/off mask for custom scene layers `0..7` |
| `8..15` | `sceneLayerOverrideMask` | 8-bit override mask (`0`=inherit default, `1`=use `sceneLayerMask` bit) |
| `16..17` | `carouselIntervalIdx` | `0`=10s, `1`=15s, `2`=20s, `3`=30s |
| `18` | `welcomeBannerEnabled` | `0`=Off, `1`=Show Spawn Welcome Toast |
| `19..20` | `brandDropKind` | `0`=Confetti, `1`=Spark, `2`=Burst |
| `21..23` | `photoWallTileIdx` | `0`=3×, `1`=2×, `2`=4×, `3`=5× |

**`fixtureMask` (5-bit, default `31` = `FIXTURE_ALL`):**
- Bit `0` (`1`): `FIXTURE_MOVING_HEADS`
- Bit `1` (`2`): `FIXTURE_BEAMS`
- Bit `2` (`4`): `FIXTURE_LASERS`
- Bit `3` (`8`): `FIXTURE_LED_BARS`
- Bit `4` (`16`): `FIXTURE_DANCEFLOOR`

### 5.3 Room PIN Verification Tag & Privacy Moderation Hash

- **Room PIN Tag (`pinTag`, `displayPinTag`, `brandingPinTag`, `moderationPinTag`, `transportPinTag`):**
  Non-reversible 8-char lowercase hex tag allowing the In-World PIN Lock to verify Web-Remote commands without ever transmitting the World PIN over the internet:
  - `payload = "vrv-pin-v1:" + room + ":" + seq + ":" + pin.Trim()`
  - `h = fnv1a_32_hex8(payload)`
  - Repeat 3 times: `h = fnv1a_32_hex8(h + ":" + payload)`
- **Privacy Moderation Identity Hash (`matchMode == "hash"`):**
  `normalized = displayName.Trim().ToLower()`, UTF-8 Dual-FNV-1a-32:
  - `h1 = fnv1a_32(salt + ":" + normalized, offset=2166136261, prime=16777619)`
  - `h2 = fnv1a_32(normalized + "#" + salt, offset=3735928559, prime=2654435761)`
  - Result: 16-char lowercase hex `hex8(h1) + hex8(h2)`.

---

## 6. Unity / UdonSharp Creator Integration API

### 6.1 Public Creator Event-API (`creatorEventListeners[]`)

Drag any custom `UdonSharpBehaviour` into `VRVideoPlayerCore.creatorEventListeners[]` in the Inspector (or use `uiListeners[]` for UI refresh events). `VRVideoPlayerCore` invokes matching public parameterless methods automatically:

| Event Method Name | Triggered When | Useful Getters on `VRVideoPlayerCore` |
|---|---|---|
| `OnVRVideoTrackStarted` | A new track begins playing | `GetCurrentTitle()`, `GetActiveMediaType()`, `GetDuration()`, `IsPlaying()` |
| `OnVRVideoPlaybackStateChanged` | Play, Pause, Stop, Ready, or Track End changes | `IsPlaying()`, `IsPaused()`, `GetCurrentTime()`, `GetDuration()` |
| `OnVRVideoAudioModeChanged` | Switching between Video and Audio-Only / Visualizer mode | `GetActiveMediaType()` (`0`=Video, `1`=Audio, `2`=Live) |
| `OnVRVideoEventSyncChanged` | Event-Sync mode toggles or aligns | `IsPlaying()`, `GetCurrentTime()` |
| `OnVRVideoShowCueChanged` | Any Show-Director cue changes (fade, light intensity/speed/BPM, fixtureMask, blackout, curtain, dimmer, ducking, countdown) | `GetShowFadeSeconds()`, `GetShowLightIntensity()`, `GetShowLightSpeed()`, `GetShowBpm()`, `GetShowFixtureMask()`, `IsShowBlackoutActive()`, `IsShowCurtainActive()`, `GetShowScreenBrightness()`, `IsShowAudioDucking()`, `GetShowCountdownTitle()`, `GetShowCountdownUntilUnix()` |
| `OnVRVideoVenueThemeChanged` | Venue Mode, Brand Colors A/B/Surface, FX/Extras, Event Title, or Ticker changes | `GetVenueMode()`, `GetBrandColorAHex()`, `GetBrandColorBHex()`, `GetBrandColorSurfaceHex()`, `GetBrandingFxPacked()`, `GetBrandingExtrasPacked()`, `GetEventTitle()`, `GetEventTicker()` |
| `OnVRVideoIdleBrandingUpdated` | Live branding atlas texture finishes loading or changes | `GetCurrentIdleBrandingTexture()`, `GetRoomBrandingMode()`, `GetRoomBrandingLayout()` |
| `OnVRVideoBrandDropTriggered` | Host fires a 3D Brand-Drop celebration | `GetBrandDropSeq()`, `GetBrandingExtrasPacked()` |
| `OnVRVideoAudienceReactionReceived` | A visitor sends an emoji reaction from the Web Remote | `GetLastReactionKind()` (`1`=Applause, `2`=Heart, `3`=Star, `4`=Fire, `5`=Cheer), `GetLastReactionKindRaw()` |
| `OnVRVideoWebRemoteLightshowChanged` | Web Remote selects a DMX lightshow preset | `GetPendingWebRemoteLightshowPreset()` |
| `OnVRVideoAmbilightPresetChanged` | Ambilight preset changes (`Off`/`Subtle`/`Vivid`) | `GetAmbilightPreset()` |
| `OnVRVideoMaintenanceChanged` | NS8 server enters or exits Maintenance Mode | `IsMaintenanceActive()`, `GetMaintenanceMessage()` |
| `OnVRVideoModerationConfigUpdated` | Global/Profile moderation roster or policy updates | `IsRemoteLeadStaff(name)`, `IsRemoteStaff(name)`, `IsRemoteVipAutoApprove(name)`, `IsRemoteUserBlocked(name)` |
| `OnVRVideoRoomModerationUpdated` | Per-room moderation override changes | `GetEffectiveSpawnProtection(fallback)`, `GetEffectiveControlBoothLock(fallback)`, `GetEffectivePanicLockdown(fallback)`, `GetEffectiveGroupControlMode()` |
| `OnVRVideoRoomBroadcastReceived` | Host sends a live room broadcast message | `GetVerifiedRoomBroadcastSeq()`, `GetVerifiedRoomBroadcastText()` |
| `OnVRVideoLobbyShutdown` | Admin triggers Lobby or World Kill-Switch | `IsLobbyShutdownActive()`, `GetLobbyShutdownReason()` |

*(UI Listeners in `uiListeners[]` additionally receive: `OnVRVideoStateChanged`, `OnVRVideoCatalogUpdated`, `OnVRVideoServerListsUpdated`, `OnVRVideoCoverUpdated`, `OnVRVideoRoomQrUpdated`, `OnVRVideoSubtitlesUpdated`, `OnVRVideoIdleBrandingUpdated`.)*

### 6.2 Copy-Paste Example: Custom UdonSharp World Hook

```csharp
using UdonSharp;
using UnityEngine;
using VRVideo;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class MyClubStageHook : UdonSharpBehaviour
{
    public VRVideoPlayerCore core;
    public VRVideoVenueThemeDriver themeDriver;
    public ParticleSystem fireReactionBurst;
    public GameObject djStageLaserSign;

    public void OnVRVideoTrackStarted()
    {
        if (core == null) return;
        bool isMusicMode = core.GetActiveMediaType() == VRVideoRules.MEDIA_AUDIO;
        if (djStageLaserSign != null)
        {
            djStageLaserSign.SetActive(isMusicMode);
        }
    }

    public void OnVRVideoShowCueChanged()
    {
        if (core == null) return;
        bool blackout = core.IsShowBlackoutActive();
        if (djStageLaserSign != null)
        {
            djStageLaserSign.SetActive(!blackout);
        }
    }

    public void OnVRVideoAudienceReactionReceived()
    {
        if (core == null || fireReactionBurst == null) return;
        if (core.GetLastReactionKind() == VRVideoRules.REACTION_FIRE)
        {
            fireReactionBurst.Emit(32);
        }
    }

    public void OnVRVideoVenueThemeChanged()
    {
        if (themeDriver == null) return;
        Color primary = themeDriver.GetActiveColorA();
        Color accent = themeDriver.GetActiveColorB();
        // Drive custom club props smoothly using themeDriver colors
        Debug.Log("[MyClub] Venue=" + themeDriver.GetActiveVenueMode() + " A=" + primary + " B=" + accent);
    }
}
```

### 6.3 Smooth Runtime Control Methods (UdonSharp)

| Component | Key Public Methods |
|---|---|
| **`VRVideoPlayerCore`** | `PlayDirectUrl(VRCUrl)`, `PlayRemoteSlot(int)`, `PlayServerListSlot(...)`, `PlayNextInQueue()`, `TogglePause()`, `SeekSeconds(float)`, `SeekNormalized(float)`, `SetRemoteRoom(int)`, `ResyncNow()`, `ReloadLocal()`, `SetLocalQualityMode(int)` |
| **`VRVideoScreenManager`** | `SetCurtainActive(bool active, float fadeSeconds)`, `SetShowBrightnessMultiplierSmooth(float mult, float fadeSeconds)`, `SetStereoMode(int)`, `SetAspectMode(int)`, `SetVisualizerMode(int)`, `SetBrightness(float)`, `SetGamma(float)` |
| **`VRVideoAudioLinkBridge`** | `SetVolume(float)` *(instant local)*, `SetVolumeSmooth(float vol, float duration)` *(smooth remote)*, `SetZoneVolumeMultiplier(float)` *(lounge audio zones)*, `SetHostDucking(bool)`, `TriggerFadeInWithDuration(float)`, `TriggerFadeOutWithDuration(float)`, `SetSpatialAudio(bool)` |
| **`VRVideoVenueThemeDriver`** | `RefreshVenueTheme()`, `TriggerLocalBrandDrop()`, `ShowWelcomeToast()`, `SetLocalDemoVenueClub()` / `Bar` / `Cinema` / `Karaoke` / `Panel` / `Expo`, `ResetLocalDemoTheme()`, `GetActiveColorA()` / `B` / `SurfaceColor()` |
| **`VRVideoClubLightshowDriver`** | `SetPresetAuto()` / `Rave` / `Laser` / `Chill` / `Strobe` / `Off`, `ToggleInstantBlackout()`, `TriggerInWorldBlinderBurst()`, `ToggleStrobeSafe()`, `CycleLocalBrightness()`, `SetShowColors(Color a, Color b)` |

---

## 7. Custom Brand-Reactive & Audio-Reactive Shaders

World creators writing custom Unity/Quest shaders can hook directly into VR-Video's **zero-GC `MaterialPropertyBlock` properties** and **global audio shader variables** without compiling against AudioLink.

### 7.1 Per-Renderer Branding Properties (`VRVideoVenueThemeDriver`)

Assign any custom renderer to `VRVideoVenueThemeDriver`'s renderer arrays (`logoRenderers`, `posterRenderers`, `bannerRenderers`, `worldSkinRenderers`, `neonColorARenderers`, etc.) to receive smoothly interpolated values automatically:

| Shader Property | Type | Description |
|---|---|---|
| `_VRV_AtlasTex` | `sampler2D` | Live downloaded branding texture (`single` or `2048×2048` atlas) |
| `_VRV_HasAtlasTex` | `float` | `1.0` when live texture is active, `0.0` to use `_MainTex` fallback |
| `_VRV_AtlasST` | `float4` | `(scaleX, scaleY, offsetX, offsetY)` UV transform for the assigned quadrant |
| `_VRV_ColorA` | `half4` | Smoothly interpolated Primary Brand Color |
| `_VRV_ColorB` | `half4` | Smoothly interpolated Secondary Brand Color |
| `_VRV_SurfaceColor` | `half4` | Smoothly interpolated Dark/Surface Accent Color |
| `_VRV_NeonIntensity` | `float` | Smoothly interpolated Neon emission multiplier (`0.0..2.0`) |
| `_VRV_RoomBrightness` | `float` | Smoothly interpolated Room Brightness multiplier (`0.0..1.5`) |
| `_VRV_EffectMode` | `float` | `0`=Static, `1`=Pulse, `2`=Scanline, `3`=Sweep, `4`=AudioLink |
| `_VRV_FrameStyle` | `float` | `0`=Neon, `1`=Minimal, `2`=None |
| `_VRV_SurfaceAspect` / `_VRV_SlotAspect` | `float` | Physical surface aspect vs. atlas slot aspect (distortion-free fitting) |

### 7.2 Global Standalone Audio Reactivity (AudioLink Fallback)

Whenever AudioLink is absent (or as an automatic fallback), `VRVideoVisualizerDriver` publishes these global shader uniforms via `VRCShader.SetGlobal*`:

| Global Shader Uniform | Type | Description |
|---|---|---|
| `_UdonVRVBands` | `float4` | `(Bass, LowMid, HighMid, Treble)` normalized `0..1` |
| `_UdonVRVSpectrum` | `float[32]` | 32-band FFT spectrum bars (`0..1`) |
| `_UdonVRVHasLocalAudio` | `float` | `1.0` when live local FFT audio data is active, `0.0` when idle |

---

## 8. Quest, Public-World & Performance Checklist

- **Public Worlds (1-Domain Setup):** Add `vrvideo.bls-isp.net` (or your self-hosted NS8 domain) to **Video Player Allowed Domains** on `vrchat.com`.
- **Single-Player Rule:** Never place a second active `VRVideoPlayerCore` in the same room for bar TVs or DJ preview monitors — add extra displays to `VRVideoScreenManager.secondaryScreens[]` instead (0 extra bandwidth, 0 extra decode).
- **1-Click Auto-Attach:** Always use **`Tools -> VR-Video -> Player Setup & NS8 Baker`** to attach modular add-ons, lightshow rigs, branding props, and moderation prefabs — it automatically wires all references and bakes `/api/v1/bootstrap.json` + all v1 pools.
- **Zero-Idle-CPU Smooth Transitions:** `VRVideoVenueThemeDriver`, `VRVideoScreenManager`, `VRVideoClubLightshowDriver`, and `VRVideoAudioLinkBridge` all fast-exit `Update()` at **0% CPU** when transitions settle, and throttle `MaterialPropertyBlock` updates to `30 Hz` on Quest/Android while interpolating.
- **Lighting & Probes in Unity:** Never bake scenes or Reflection Probes with `-nographics` (produces black probes / washed-out PBR metals); always bake on GPU.
- **UdonSharp Purity:** Keep custom listener scripts pure 7-bit ASCII, avoid per-frame allocations (`new` / LINQ) in `Update()`, and use `[UdonBehaviourSyncMode(BehaviourSyncMode.None)]` for purely local reaction scripts.
