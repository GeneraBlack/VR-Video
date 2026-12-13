# VR-Video Player (`com.vrvideo.player`)

Update-stabiler VRChat-World-Video- & Audio-Player (PC, Quest/Android, iOS) — 100 % abwärtskompatibel zu Protocol `v1`, Direct-First und vollständig offline-/serverlos nutzbar oder mit dem optionalen NethServer-8-Media-Relay (`ns8-vrvideo`).

## Highlights (`v2.1.0`)

- **Per-Room Idle Branding (`Global` / `Custom` / `None`) per Web-Remote:** Jeder Web-Remote-Raum (`Room 01..512`) kann direkt über das Smartphone-Portal zwischen dem globalen Server-/World-Profile-Poster (**Global**), einem eigenen Event-/Club-Poster (**Custom**) oder einem sauberen dunklen Idle-Screen (**None**) wählen. Synchronisiert per `[UdonSynced]` an alle Spieler (inkl. Late-Joiner), geschützt durch den **In-World Room PIN Lock** (`pinTag`) und mit automatischem Fallback auf Global Branding bei älteren Szenen oder fehlenden Postern.
- **Public Creator Event-API & Drop-In `VRVideoCinemaLightingHook`:** `VRVideoPlayerCore.creatorEventListeners[]` feuert standardisierte Events (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`). Mit dem mitgelieferten `VRVideoCinemaLightingHook` dimmen Kinolichter automatisch bei Filmstart, wechseln auf Club-Beleuchtung bei Musik und schalten optionale Props/Animator-Parameter — ohne eine Zeile Code und mit `0` Idle-Update-Last.
- **Tragbares `VRVideo_PortableRemote.prefab` (4. Creator-Prefab):** Greifbares `VRCPickup`-Tablet mit Titel/Zeit, Play/Pause, Skip, Lautstärke-Slider, Mute, 2D/3D Spatial Audio, Loop/A-B-Repeat, Live-Room-QR-Code und 1-Klick-`ResetPosition()`-Dock-Rücksprung.
- **3-Stufen-Loop (`Off` / `Single` / `Queue`), Synchronisiertes A-B-Repeat & 0,6s Smooth Audio-Fade:** Synced Loop-Modi inkl. Queue-Endlosrotation, A-B-Abschnittswiederholung (automatischer Reset bei Trackwechsel), weiche 0,6-Sekunden-Ein-/Ausblendung und `SetZoneVolumeMultiplier(...)` für Lounge-Audiozonen in `VRVideoAudioLinkBridge`.
- **Multi-Zone Secondary Screens & Multi-Tenant World Profiles:** `VRVideoScreenManager.secondaryScreens[]` erlaubt unabhängige Aspect-Overrides pro Nebendisplay (z. B. `16:9` Bar-TV bei `21:9` Kino-Leinwand) auf derselben Zero-Copy-GPU-Textur. Der Setup-Baker unterstützt optionale **World Profile Slugs** (`/api/v1/profiles/{slug}/config.json` & `/branding/idle.jpg`) sowie 512 vorgebackene Per-Room-Branding-Slots (`/api/v1/rooms/0..511/branding/idle.jpg`).
- **Karaoke Pro Stage-Banner & NS8 `v2.1.0` Ready:** Zeigt Sängername, Pitch (`±4 st`), Speed (`0.75x–1.5x`) und `[INST]`-Status im Screen-Toast und ist voll kompatibel mit NS8 `v2.1.0` (Per-Room Idle Branding, Self-Hosted DJ Live-HLS, Upvote-Queue, 24/7 Auto-DJ, Audio-DSP, 5-Sprachen-PWA + Share-Target, Plex/Subsonic/Navidrome, Discord-Webhooks).
- **4 Drop-In Creator-Prefabs (`Runtime/Prefabs/`):** `VRVideo_ModernGlass.prefab`, `VRVideo_CinemaConsole.prefab`, `VRVideo_ClubDJDeck.prefab` und `VRVideo_PortableRemote.prefab` — 100 % abwärtskompatibel zu Protocol `v1`, Direct-First und PC/Quest/iOS-optimiert.

## Schnellstart in Unity (VCC)

1. Paket per 1-Klick-VCC-Link (`https://generablack.github.io/VR-Video/`) in der VRChat Creator Companion (VCC) App hinzufügen.
2. Entweder eines der 4 fertigen Prefabs unter `Packages/com.vrvideo.player/Runtime/Prefabs/` direkt in die Szene ziehen **oder** in Unity `Tools → VR-Video → Player Setup & NS8 Baker` öffnen.
3. Gewünschten Skin (`ModernGlass` / `CinemaConsole` / `ClubDJDeck`) wählen und **Create Complete VR-Video Player Rig in Scene** klicken (optional zusätzlich **Create Portable Remote Tablet in Scene**).
4. Optional: Unter **2. NethServer 8 v1 Slot Baker** eure NS8-URL (z. B. `https://media.example.com`) sowie optional einen **World Profile Slug** eintragen und **Bake NS8 v1 Endpoints** klicken.
5. Welt für PC, Android/Quest und iOS bauen & hochladen.
