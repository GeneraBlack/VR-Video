# VR-Video Protocol v1 — Compatibility & Routing Contract

This contract governs every interaction between the VRChat UdonSharp client (`com.vrvideo.player`) and the NethServer 8 media relay (`ns8-vrvideo`).

## Design Principle: Update Stability Without World Re-Uploads

VRChat worlds compile Udon scripts and `VRCUrl` arrays at Unity build time and cannot dynamically construct new `VRCUrl` objects from runtime strings. Therefore:

1. **Baked URL Surface Is Frozen in `v1`:**
   - `GET /api/v1/config.json` — Remote player tuning, backend defaults, audio extensions, domain overrides, optional notice banner.
   - `GET /api/v1/catalog.json` — Server-managed playlists, radio stations, live channels, and their `slot` assignments (`0..255`).
   - `GET /api/v1/m/{platform}/{slot}` — Fixed media playback slots where:
     - `platform` ∈ `{pc, android, ios}` (selected in Unity via `#if UNITY_ANDROID` / `#if UNITY_IOS` / PC fallback).
     - `slot` ∈ `{0..255}` (integer index matching `items[].slot` in `catalog.json`).
   - `GET /api/v1/r` and `GET /api/v1/r/{platform}?u=<url>` — Ad-hoc relay endpoint for users pasting wrapped URLs into `VRCUrlInputField`.
   - `GET /api/v1/health` — JSON liveness check (`status`, `serverVersion`, `ytdlpVersion`, `slotCount`, `playlistCount`).

2. **Server-Side Resolution Strategy (`/api/v1/m/{platform}/{slot}` & `/api/v1/r`):**
   - For direct HTTPS streams compatible with the target platform (e.g., H.264/AAC MP4, MP3, OGG, HLS `.m3u8`), the server may return `302 Found` (redirect) or proxy-stream the bytes directly (selectable per profile, with proxy/remux fallback for Quest/iOS or expiring signed URLs).
   - For YouTube and extractor-backed platforms, the NS8 service resolves media using auto-updated `yt-dlp`, selecting platform-safe streams:
     - `pc`: H.264/VP9/HLS up to configured max height (default 1080p), AAC/Opus audio.
     - `android` (Quest / Android mobile): strictly HTTPS, H.264 + AAC (`avc1` + `mp4a`) progressive MP4 or HLS, max 1080p/720p, or direct MP3/AAC for audio-only.
     - `ios`: strictly HTTPS, H.264 + AAC (`avc1` + `mp4a`) progressive MP4 or Apple-compatible HLS, or MP3/AAC for audio-only.
   - If a slot has no assigned media, return HTTP `404` with `error.code = "SLOT_NOT_FOUND"`.

3. **Additive-Only Evolution Rules (`v1`):**
   - **Allowed without world updates:**
     - Updating `yt-dlp`, extractors, `ffmpeg` profiles, proxy/redirect logic, playlist contents, slot assignments, `notice`, `audioExtensions`, and `domainBackendOverrides`.
     - Adding **optional** JSON properties to `config.json` or `catalog.json`.
   - **Forbidden in `v1`:**
     - Changing URL paths of `/api/v1/config.json`, `/api/v1/catalog.json`, or `/api/v1/m/{platform}/{slot}`.
     - Removing or renaming existing JSON fields, or altering their data types.
     - Requiring authentication headers or cookies from VRChat clients (Udon `VRCStringDownloader` and `BaseVRCVideoPlayer` cannot attach custom HTTP headers).

4. **Client Tolerance Rules (`vrc-player-core`):**
   - Parse JSON defensively via `VRCJson.TryDeserializeFromJson`; ignore unknown keys.
   - Supply safe hardcoded defaults whenever an optional key is missing or the NS8 server is unreachable.
   - If NS8 is unconfigured or offline, direct URLs (YouTube, Twitch, MP4, MP3, HLS) MUST continue playing in-world without error.

5. **Additive `v2.6.0` Live Room Branding Atlas & Venue Theme Engine:**
   - Optional `room_state.schema.json` fields (`brandingLayout`, `venueMode`, `brandColorA`, `brandColorB`, `eventTitle`, `eventTicker`) extend `/api/v1/rooms/{room}/state.json` without changing `required` keys.
   - When `brandingLayout == "atlas2048"`, `/api/v1/rooms/{room}/branding/idle.jpg` (and `/api/v1/rooms/{room}/branding/atlas.jpg`) serves a composed `2048x2048` JPEG texture with deterministic UV regions (`logo` top-left `0..1024,0..1024` -> Unity UV `(0.0, 0.5, 0.5, 0.5)`; `poster` top-right `1024..2048,0..1024` -> Unity UV `(0.5, 0.5, 0.5, 0.5)`; `banner` bottom `0..2048,1024..2048` -> Unity UV `(0.0, 0.0, 1.0, 0.5)`).
   - Host control endpoints `/api/v1/rooms/{room}/branding/atlas`, `/api/v1/rooms/{room}/branding/slot/{slot}`, and `/api/v1/rooms/{room}/meta` remain strictly additive.

6. **Additive `v2.7.0` Global & World Profile Default Branding Studio:**
   - Optional `config.schema.json` fields (`idleBrandingLayout`, `defaultVenueMode`, `defaultBrandColorA`, `defaultBrandColorB`, `defaultEventTitle`, `defaultEventTicker`) extend `/api/v1/config.json` and `/api/v1/profiles/{slug}/config.json` without altering `required` keys.
   - When `idleBrandingLayout == "atlas2048"`, `/api/v1/branding/idle.jpg` and `/api/v1/profiles/{slug}/branding/idle.jpg` serve the composed `2048x2048` atlas JPEG, while `GET|HEAD /api/v1/branding/slot/{slot}` and `GET|HEAD /api/v1/profiles/{slug}/branding/slot/{slot}` (`?own=1` skips global fallback) expose crisp per-slot previews with `ETag` / `304` support.
   - World Profiles inherit Global Branding Studio slots and theme fields whenever unset, while explicit profile overrides take precedence and clearing profile branding (`DELETE /api/v1/internal/profiles/{slug}/branding`) reverts cleanly to Global inheritance.

7. **Final Frozen Protocol `v1` Additions (`v2.8–v2.23`, Strictly Additive):**
   - **Moderation & Kill-Switch (`v2.8.0`):** Optional `moderation` block in `config.json` and room moderation fields (`moderationSeq`, `moderationPinTag`, `roomStaff`, `roomBlockedUsers`, `roomBroadcastSeq`, `roomShutdown`) in `state.json` using Dual-FNV-1a-32 Privacy Hash Mode (`matchMode: "hash"`).
   - **1-Click Maintenance Mode (`v2.10.0`):** Optional `maintenance` object in `config.json` and `maintenanceActive` / `maintenanceMessage` in `state.json` and `health`.
   - **Audience Reactions, Show-Design DMX & Program-Out HLS Mixer (`v2.12–v2.13`):** Optional `reactionSeq` / `lastReactionKind`, `cueSeq` / `fadeSeconds` / `lightIntensity` / `lightSpeed` / `showBpm` / `fixtureMask` / `blackoutActive` / `curtainActive` / `screenBrightness` / `audioDucking` / `countdownTitle` / `countdownUntilUnix`, and continuous `/api/v1/rooms/{room}/program.m3u8`.
   - **Spotify-Connect Two-Way Transport (`v2.21.0`):** Optional `transportSeq`, `transportPaused`, `transportPositionSec`, `transportUpdatedAtUnix`, `transportSeekSeq`, `transportVolume`, `transportPinTag` in `state.json` + `POST /api/v1/rooms/{room}/transport`.
   - **Branding Engine v2 (`v2.22.0`):** Optional `brandColorSurface`, `brandingFxPacked` (31-bit), `brandingExtrasPacked` (24-bit), `brandDropSeq`, `brandDropKind`, `sceneLayerLabels[]`, and `hasStingerJingle`.
   - **Fast World Sync & 1-Shot Bootstrap (`v2.23.0` — Protocol v1 Complete):**
     - `GET /api/v1/rooms/{room}/state.json` supports **Adaptive Short Long-Polling** (`roomLongPollSeconds` default `3.8s`, `?wait=0..4.2`, instant return on `?peek=true`, first poll, idle gap `> 12s`, or changed `world_state_fp`) — accelerating both newly baked and already-uploaded `v1` worlds with zero breaking changes.
     - Optional `configRev` in `config.json` and `metaRevs` (`configRev`, `catalogRev`, `serverListsRev`, `moderationRev`) in `state.json` allow active rooms to eliminate unnecessary periodic background polls.
     - Optional `GET /api/v1/bootstrap.json` and `GET /api/v1/profiles/{slug}/bootstrap.json` combine `config` + `catalog` + `serverListsIndex` into 1 single gzip JSON request, with automatic fallback to individual endpoints on older servers.
   - **Full World Creator & Integration Reference:** See [`docs/WORLD_CREATOR_API_V1.md`](../../docs/WORLD_CREATOR_API_V1.md).
