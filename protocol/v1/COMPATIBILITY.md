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
