# Statement of Intent: VR-Video (VRChat World Plugin + NethServer 8 Media Service)

**Status:** Approved (2026-12-12)

## Outcome
A long-term, update-stable, reusable VRChat World plugin (VCC/VPM) for synchronized video and audio playback (YouTube, playlists, live streams, and general media URLs) across PC, Meta Quest/Android, and iOS — with AudioLink integration and automatic GPU visualization on video player surfaces for audio-only formats (MP3, web radio, etc.) — paired with a lightweight optional NethServer 8 module that delivers ongoing updates centrally without requiring world creators to re-upload their worlds.

## User
VRChat world creators (including creators maintaining their own venues and social worlds) who want to drop a player in once and operate it reliably long-term without repeated Unity world re-uploads.

## Why Now
Existing VRChat video players often go months without updates, break whenever YouTube or streaming platforms change or fail cross-platform on Quest/Android and iOS, and leave player screens blank or black during audio-only playback (MP3, radio, audio streams).

## Success Criteria
1. **Resilient In-World Core (Fully Functional Standalone Without a Server):**
   - Drop-in VCC/VPM package for VRChat Worlds (UdonSharp).
   - Synchronized playback for all players including late-joiners.
   - In-world UI controls (URL input, play/pause/seek, volume, queue/playlist, Everyone/Master/Owner lock).
   - Multi-screen support (multiple surfaces sharing the same player).
   - Editor YouTube playlist importer (baked at Editor time as `VRCUrl[]`) + in-world queue.
   - Cross-platform backend switching (AVPro / UnityVideo) for PC, Quest/Android, and iOS.
   - Optional standards-compliant AudioLink integration.
   - Automatic audio visualizer rendered directly on video player screens for audio-only media (MP3, OGG, audio streams, etc.).
   - Direct-URL fallback with zero server dependency.
   - Frozen, versioned, long-term compatible protocol contract to the optional NS8 service.
2. **Centralized Updates Exclusively via NethServer 8 (Zero World Re-Upload):**
   - YouTube/stream extraction (including `yt-dlp` auto-updates), dynamic playlist resolution, PC/Quest/iOS stream compatibility, and remote configuration update centrally on the NethServer 8 module.
   - Already-uploaded VRChat worlds benefit immediately from NS8 updates without re-uploading from Unity.

## Constraints
- **In-World First:** Everything stable runs directly in VRChat/Udon; standard Direct-URL playback requires no running server.
- **Update Stability:** Strictly backward-compatible, versioned protocol contract between the VRChat plugin and the NS8 module.
- **NethServer 8:** The optional server service is implemented as a lightweight, self-hostable NS8 rootless container module.
- **VRChat Platform Limits:** Hard SDK/engine limits (`VRCUrl` sandbox, AVPro vs. UnityVideo, Quest/Android/iOS performance and audio pipelines) are strictly respected.

## Deliberately Out of Scope (Initial `v1` Baseline)
- Mandatory server requirement for basic direct playback.
- External web dashboard requiring user accounts/logins.
- Subtitles / karaoke lyrics *(subsequently delivered as additive `v1` enhancements in `v1.6+`)*.
- Complex external 3D DMX stage lighting rigs beyond player screens *(cinema house-light hook delivered as opt-in `VRVideoCinemaLightingHook` in `v2.0+`)*.
- Patreon / role-based / external whitelist integrations.
