# VR-Video Player (`com.vrvideo.player`)

Update-stable, cross-platform **VRChat World Video, Live-Stream, Web Radio & Karaoke Player** for **PC, Meta Quest/Android, and iOS** — works immediately **standalone / Direct-First** with zero external server required, and unlocks zero-reupload `yt-dlp` updates, Cross-Platform Cache Pre-Warming, 512-room Smartphone PWA Web Remote, 24/7 Web Radio & Auto-DJ, DJ Live-HLS Push, and Plex/Jellyfin/Subsonic when paired with the optional self-hosted **NethServer 8 relay (`ns8-vrvideo` `v2.4.0+`)**.

- **Try Live Showcase World in VRChat:** [Launch VR-Video Public Showcase World](https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7)
- **1-Click VCC / ALCOM Repository:** [https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/) (`https://generablack.github.io/VR-Video/index.json`)
- **Full Documentation & Source:** [https://github.com/GeneraBlack/VR-Video](https://github.com/GeneraBlack/VR-Video)

---

## Highlights (`v2.4.0`)

### Fast Multiplayer Sync & Latency Turbo (`< 1–2s` Lock)
- **~90% Smaller Compact `[UdonSynced]` Payloads & Zero Join Spam:** All 17 queue, skip-voter, and pending-approval arrays dynamically compact to their active length (`0` when idle), blanking redundant URLs for slot/room tracks, trimming titles to 80 characters, and eliminating redundant `OnPlayerJoined` serialization bursts.
- **Owner Ready-Anchor (No Double-Buffering Seeks):** On fresh track starts, the instance Owner anchors `_syncedStartServerTime` to the exact server timestamp once buffering completes — removing jarring 3–5s post-buffer seeks.
- **Tight Drift Lock (`2.0s` / `1.0s`), `1.2s` Fast-Converge, `+0.25s` AVPro Compensation & `4.0s` Anti-Thrash Cooldown:** PC, Quest, and iOS clients converge cleanly within `< 1–2s` after track start while slow-buffering Quest clients never thrash. Web-Remote room polling runs at `5.5s` (nearly 2x faster).
- **Zero-Cooldown Instant Resync (`ResyncNow()` & Smart `ReloadLocal()`):** Pressing `Reload` while drifted (`> 0.5s`) seeks immediately without triggering VRChat's `5.4s` `LoadURL` cooldown; pressing again within `4.0s` (or on error/live stream) performs a full reload.

### 8 Drop-In 3D Creator Prefabs & 1-Click Auto-Attach
Built from **15 Quest-safe, MIT-licensed Blender `.fbx` hardware models** + **9 shared Unity `Standard` PBR materials** with zero third-party shader dependencies:

- **4 Complete All-In-One Rigs (`Runtime/Prefabs/`):**
  - `VRVideo_ModernGlass.prefab` — Beveled titanium & smoked-glass 16:9 OLED frame + architectural soundbar + floor pedestal.
  - `VRVideo_CinemaConsole.prefab` — Grand 21:9 walnut & satin-brass proscenium + sloped cinema podium + dual Studio Speaker Towers.
  - `VRVideo_ClubDJDeck.prefab` — Aluminum box-truss gantry + Pro DJ Booth + dual subwoofer stacks + visualizer wings.
  - `VRVideo_WallMountTV.prefab` — Frameless 16:9 wall-mount OLED (`Z = 0` wall pivot) + recessed wall control dock.
- **4 Modular Plug-In Add-Ons (1-Click Auto-Attach):**
  - `VRVideo_PortableRemote.prefab` — Unibody aluminum handheld tablet (`VRCPickup`) in a weighted Magnetic Charging Dock with 1-click `ResetPosition()` snap-back.
  - `VRVideo_SecondaryScreen_TV.prefab` — Bar/Lounge/DJ preview monitor + rear Ambilight strip (`screenManager.secondaryScreens[]`).
  - `VRVideo_SpeakerTower_AudioLink.prefab` — Floor-standing studio reference speaker tower + 3D `AudioSource` (`audioLinkBridge.extraSpeakers[]`).
  - `VRVideo_QRStand_Tabletop.prefab` — Weighted tabletop QR tent + zero-network-overhead `VRVideoQrStand` UdonSharp listener (`core.uiListeners[]`).

### World-Builder & Audience Features
- **AudioLink + 5 GPU Visualizers & 100% GPU Ambilight:** Automatic cover-art & music-reactive visualization (`Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`) on audio-only tracks with zero hard AudioLink compile dependency, plus Single-Pass Instanced Stereo GPU Ambilight (`Off` / `Subtle` / `Vivid`) and per-player 3D Cinema Comfort (`2D` / `3D SBS` / `3D OU`, Auto-Aspect Fit, Brightness/Gamma, 2D/3D Spatial Audio).
- **Public Creator Event-API & Drop-In `VRVideoCinemaLightingHook`:** Standardized UdonSharp callbacks (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`) smoothly dim house lights and toggle club props with zero custom code.
- **Synced 3-State Loop (`Off` / `Single` / `Queue`), Synced A-B Repeat & 0.6s Smooth Audio Fades:** Full client-side loop modes, A-B section repeat, smooth fade-in/out, and `SetZoneVolumeMultiplier(...)` for lounge audio zones.
- **Per-Room Idle Branding (`Global` / `Custom` / `None`) & Moderation:** Synced per-room idle posters with In-World Room PIN verification, Fair Queue, Vote-to-Skip, Approval Queue, Karaoke Pro 3-Line Lyrics, Chapters & SponsorBlock, and Multi-Zone Secondary Screens.

---

## 60-Second Unity Setup (VCC / ALCOM)

1. Add the repository via **[https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)** (1-Click VCC link) or add `https://generablack.github.io/VR-Video/index.json` in VCC / ALCOM, then install **`VR-Video Player`** (`com.vrvideo.player`) into your VRChat Worlds project (`Unity 2022.3`, VRChat Worlds SDK `>= 3.7.0`).
2. Either drag any prefab from `Packages/com.vrvideo.player/Runtime/Prefabs/` directly into your scene **or** open **`Tools -> VR-Video -> Player Setup & NS8 Baker`** (`VRVideoSetupWindow`).
3. Choose a 3D rig (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, or `WallMountTV`) and click **Create Complete 3D VR-Video Player Rig in Scene**. Optionally click **Modular Add-Ons (1-Click Auto-Attach)** to wire Portable Remotes, Secondary TVs, Speaker Towers, or Tabletop QR Stands automatically.
4. *(Optional)* Under **NethServer 8 v1 Slot Baker**, enter your self-hosted NS8 relay URL (e.g. `https://media.example.com`) and optional **World Profile Slug**, then click **Bake NS8 v1 Endpoints**.
5. Build and upload your world for **PC, Meta Quest/Android, and iOS**.

---

## Optional NethServer 8 (`v2.4.0+`) Zero-Reupload Relay

The player runs 100% standalone in Direct-First mode without any server. When paired with the optional self-hosted **[NethServer 8 module (`ns8-vrvideo` `v2.4.0+`)](https://github.com/GeneraBlack/VR-Video/blob/main/ns8-vrvideo/README.md)**, your uploaded worlds gain — **without ever re-uploading Unity scenes** (100% Protocol `v1` compatible):

- Automatic `yt-dlp` extractor updates & YouTube Anti-Bot Diagnostics
- **Cross-Platform PC+Quest Cache Pre-Warming** (`< 10 ms` cache hits for cross-platform friends)
- 512-Room 5-Language Mobile PWA Web Remote with Share-Target, Upvote Queue & Event Timetable
- Auto-published `Web Radio (24/7)` in-world catalog, 40,000+ Radio-Browser search & 3-mode 24/7 Auto-DJ
- Self-Hosted DJ Live-HLS Push & Pull Channels, Opt-In Server Audio DSP (`loudnorm`, speed, pitch-shift, vocal reduction), Multi-Tenant World Profiles, and Plex / Jellyfin / Subsonic / Navidrome server lists

---

## License

Licensed under the **[MIT License](LICENSE.md)** — Copyright (c) 2026 GeneraBlack / BLS-ISP.
