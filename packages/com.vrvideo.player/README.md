# VR-Video Player (`com.vrvideo.player`)

Update-stabiler VRChat-World-Video- & Audio-Player (PC, Quest/Android, iOS) — 100 % abwärtskompatibel zu Protocol `v1`, Direct-First und vollständig offline-/serverlos nutzbar oder mit dem optionalen NethServer-8-Media-Relay (`ns8-vrvideo`).

## Highlights (`v2.4.0`)

- **Fast Multiplayer Sync & Latency Turbo (`v2.4.0`):**
  - **~90 % kleinere `[UdonSynced]`-Payloads & kein Join-Spam:** Alle 17 Queue-, Vote-Skip- und Approval-Arrays werden dynamisch auf ihre exakte Länge (`0` im Leerlauf) kompaktiert, redundante Slot-URLs geleert, Titel auf 80 Zeichen begrenzt und unnötige `RequestSerialization()`-Resends in `OnPlayerJoined` entfernt.
  - **Owner Ready-Anchor ohne Doppel-Buffering:** Beim frischen Track-Start ankert der Owner `_syncedStartServerTime` exakt beim ersten Ready-Signal neu — kein ruckelndes 3-5 s Nachspringen nach dem Puffern.
  - **Präziser Sync (`2,0 s` Intervall / `1,0 s` Drift), `1,2 s` Fast-Converge, `+0,25 s` AVPro-Kompensation & `4,0 s` Anti-Thrash-Cooldown:** Alle Spieler (PC/Quest/iOS) rasten direkt nach dem Laden auf `< 0,4 s` synchron ein; Web-Remote-Room-Polling ist fast doppelt so schnell (`5,5 s` statt `10,0 s`).
  - **Sofort-Resync ohne 5,4 s Reload-Cooldown (`ResyncNow()` & smartes `ReloadLocal()`):** Ein Klick auf `Reload` korrigiert Zeit-Drift (`> 0,5 s`) sofort per Seek ohne `LoadURL`-Sperre; ein zweiter Klick innerhalb von `4 s` (oder bei Fehler/Live) lädt den Stream komplett neu.
- **8 Drop-In 3D Creator-Prefabs (15 Quest-sichere Blender-`.fbx`-Modelle & 9 geteilte PBR-Materialien):**
  - **4 komplette All-in-One-Player-Rigs (`Runtime/Prefabs/`):** `VRVideo_ModernGlass.prefab` (OLED-Rahmen + Soundbar + Boden-Pedestal), `VRVideo_CinemaConsole.prefab` (21:9 Walnuss-/Messing-Proscenium + Kino-Podium + Dual-Studio-Speaker-Towers), `VRVideo_ClubDJDeck.prefab` (Alu-Truss-Gantry + Pro-DJ-Booth + Dual-Sub-Stacks + Visualizer-Wings) und **NEU** `VRVideo_WallMountTV.prefab` (rahmenloser Wand-OLED + Wand-Control-Dock mit `Z = 0` Wand-Pivot).
  - **4 modulare Plug-In-Add-Ons mit 1-Klick-Auto-Attach:** `VRVideo_PortableRemote.prefab` *(Unibody-Alu-Tablet + magnetisches Tisch-Ladedock mit `ResetPosition()`-Rücksprung)*, **NEU** `VRVideo_SecondaryScreen_TV.prefab` *(Bar-/DJ-Monitor + Ambilight-Strip)*, **NEU** `VRVideo_SpeakerTower_AudioLink.prefab` *(3D-Referenz-Standlautsprecher + 3D-AudioSource)* und **NEU** `VRVideo_QRStand_Tabletop.prefab` *(Tisch-QR-Aufsteller + leichtgewichtiger `VRVideoQrStand`-UdonSharp-Listener ohne Netzwerk-Traffic)*.
- **1-Klick-Auto-Attach im Setup-Fenster (`Tools -> VR-Video -> Player Setup & NS8 Baker`):** Spawnt modulare Add-Ons direkt in der Szene und verdrahtet sie automatisch in `core.uiListeners[]`, `screenManager.secondaryScreens[]`, `ambilightDriver.ambilightRenderers[]` bzw. `audioLinkBridge.extraSpeakers[]`.
- **Per-Room Idle Branding (`Global` / `Custom` / `None`) per Web-Remote:** Jeder Web-Remote-Raum (`Room 01..512`) kann direkt über das Smartphone-Portal zwischen globalem Server-/World-Profile-Poster (**Global**), eigenem Event-/Club-Poster (**Custom**) oder sauberem dunklem Idle-Screen (**None**) wählen (`[UdonSynced]` + In-World Room PIN Lock).
- **Public Creator Event-API & Drop-In `VRVideoCinemaLightingHook`:** Standardisierte Creator-Events (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`) dimmen Kinolichter automatisch und schalten Club-Props ohne eine Zeile Code.
- **3-Stufen-Loop (`Off` / `Single` / `Queue`), Synchronisiertes A-B-Repeat & 0,6s Smooth Audio-Fade:** Synced Loop-Modi inkl. Queue-Endlosrotation, A-B-Abschnittswiederholung, weiche 0,6-Sekunden-Ein-/Ausblendung und `SetZoneVolumeMultiplier(...)` für Lounge-Audiozonen.
- **Karaoke Pro Stage-Banner, Multi-Zone Secondary Screens & NS8 `v2.2.0+` Ready:** Vollständig kompatibel mit NS8 `v2.2.0+` (Per-Room Idle Branding, Self-Hosted DJ Live-HLS, Upvote-Queue, 24/7 Auto-DJ, Audio-DSP, 5-Sprachen-PWA + Share-Target, Jellyfin/Plex/Subsonic/Navidrome, Discord-Webhooks).

## Schnellstart in Unity (VCC)

1. Paket per 1-Klick-VCC-Link (`https://generablack.github.io/VR-Video/`) in der VRChat Creator Companion (VCC) App hinzufügen.
2. Entweder eines der 8 fertigen 3D-Prefabs unter `Packages/com.vrvideo.player/Runtime/Prefabs/` direkt in die Szene ziehen **oder** in Unity `Tools -> VR-Video -> Player Setup & NS8 Baker` öffnen.
3. Gewünschten 3D-Skin (`ModernGlass` / `CinemaConsole` / `ClubDJDeck` / `WallMountTV`) wählen und **Create Complete 3D VR-Video Player Rig in Scene** klicken — und optional mit einem Klick unter **Modular Add-Ons (1-Click Auto-Attach)** beliebig viele Portable Remotes, Secondary TVs, Speaker Towers oder Tabletop QR Stands automatisch anbinden.
4. Optional: Unter **2. NethServer 8 v1 Slot Baker** eure NS8-URL (z. B. `https://media.example.com`) sowie optional einen **World Profile Slug** eintragen und **Bake NS8 v1 Endpoints** klicken.
5. Welt für PC, Android/Quest und iOS bauen & hochladen.
