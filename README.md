# VR-Video — Update-Stable VRChat World Player (`v2.4.0`) + NethServer 8 Media Relay (`v2.4.0`)

Ein wiederverwendbares **VRChat-World-Plugin (VCC/VPM `v2.4.0`)** für ultraschnell synchronisierte Video-, Live-DJ-, Web-Radio-, Musik- und Karaoke-Wiedergabe auf **PC, Meta Quest/Android und iOS** — inklusive **Fast Multiplayer Sync (`< 1–2s`)** (90 % kleinere kompakte Udon-Sync-Payloads, **Ready-Anchor**, **Post-Start Fast-Converge**, **`+0,25s` AVPro-Seek-Kompensation**, **5,5s Raum-Polling** & **NS8 Cross-Platform PC+Quest Cache Pre-Warming**), **8 produktionsreifer, Quest-optimierter 3D Creator-Prefabs (4 Complete All-In-One Rigs + 4 Modular Plug-In Add-Ons aus 15 MIT-lizenzierten Blender-PBR-`.fbx`-Modellen & 1-Click Auto-Attach)**, **1-Klick-VCC-Repository**, **automatisch in VRChat veröffentlichtem `Web Radio (24/7)`-In-World-Katalog (ohne Unity-Welt-Reupload!)**, **dediziertem 5-Sprachen-`Web Radio`-Portal-Tab mit 10 Genre-Quick-Chips**, **sichtbarem 3-Modus-24/7-Auto-DJ (`Global` / `Custom` / `Off`) samt 1-Klick-Radio-Presets & Sofortstart**, **Per-Room Idle Branding (`Global` / `Custom Poster` / `None`) direkt per Smartphone-Web-Remote**, **Self-Hosted DJ Live-HLS Push & Pull Channels**, **512 Web-Remote-Räumen mit Democratic Upvote Queue, Event-Timetable, Host-/Gäste-Modus & Event-Sync**, **5-Sprachen-PWA mit Mobile Share-Target („Share → VR-Video“)**, **Opt-In Server Audio DSP (`loudnorm`, Playback Speed, Karaoke Pitch-Shift)**, **clientseitigen 0,6s Smooth Audio Fades & Audio Zones**, **Plex / Navidrome / Subsonic / Jellyfin Server-Listen**, **Multi-Tenant World Profiles**, **YouTube Anti-Bot Diagnostics & Discord Webhooks**, **Public Creator Event-API + `VRVideoCinemaLightingHook`**, **Synced 3-State Loop & A-B Repeat**, **Multi-Zone Secondary Screens** sowie einem optionalen **NethServer-8-Modul (`v2.4.0` — 100 % Protocol `v1` kompatibel!)**, über das `yt-dlp`-, Live-Sync-Tuning-, Cross-Platform-Pre-Warming-, Live-, Playlist-, Radio-, Auto-DJ- und Branding-Updates zentral ausgerollt werden, **ohne dass World-Creator ihre Welten neu hochladen müssen**.

> **Release-Hinweis `v2.4.0` — Fast Multiplayer Sync (`< 1–2s`) & Cross-Platform Cache Pre-Warming:** Sowohl das **Unity VPM-Paket (`com.vrvideo.player` → `v2.4.0`)** als auch das **NethServer-8-Modul (`ns8-vrvideo` → `v2.4.0`)** optimieren die Multiplayer-Synchronisation auf unter **1–2 Sekunden** — durch **90 % kleinere kompakte Udon-Sync-Payloads**, **Ready-Anchor**, **Post-Start Fast-Converge**, **`+0,25s` AVPro-Seek-Kompensation**, **5,5s Raum-Polling** sowie **NS8 Cross-Platform PC+Quest Cache Pre-Warming** (`< 10 ms` Cache-Hits für PC- & Quest-Freunde). Dank **100 % Protocol-`v1`-Kompatibilität** profitieren bereits alle bestehenden **`v1.6–v2.3`-Welten sofort nach dem NS8-Server-Update** (ohne Unity-Welt-Reupload!) von den neuen Live-Sync-Defaults (`2,0s` Intervall / `1,0s` Drift-Schwelle) und dem plattformübergreifenden Pre-Warming!

### 1-Klick Installation in VRChat Creator Companion (VCC)

- **VCC Listing-Seite (mit 1-Klick-Button & Versionshistorie):** [https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)
- **Direkter 1-Klick VCC-Deep-Link:** [Add to VRChat Creator Companion (VCC)](vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json)
- **Manuelle VPM-Repository-URL (`Settings → Packages → Add Repository`):**
  ```text
  https://generablack.github.io/VR-Video/index.json
  ```

---

## Architektur auf einen Blick

| Komponente | Pfad | Aufgabe |
|---|---|---|
| **Protocol Contract (`v1`)** | `protocol/v1/` | Fest versionierter, strikt additiv-kompatibler Vertrag (`config.json` inkl. schneller `2,0s`/`1,0s` Sync-Defaults & `crossPlatformPrewarmEnabled`, `catalog.json` inkl. auto-publiziertem `web-radio`, `radio/stations`, `server-lists`, `rooms/{0..511}/state.json` & `rooms/{0..511}/branding/idle.jpg`, `branding/idle.jpg`, `profiles/{slug}/config.json` & `branding/idle.jpg`, `live/channels` & `live/{slug}/index.m3u8`, `subs/*.json`, `playlist/resolve`, Plattform-Slots `/api/v1/m/`, `/api/v1/s/`, `/api/v1/rooms/`, Relay `/api/v1/r`) — `v1.6–v2.4`-Welten laufen ohne Re-Upload nahtlos weiter |
| **VRChat VPM Plugin (`v2.4.0`)** | `packages/com.vrvideo.player/` | Update-stabiler UdonSharp-Kern mit **Fast Multiplayer Sync (`< 1–2s`)** (90 % kleinere kompakte Udon-Sync-Payloads, **Ready-Anchor**, **Post-Start Fast-Converge**, **`+0,25s` AVPro-Seek-Kompensation**, **5,5s Raum-Polling**), **8 produktionsreifen 3D Creator-Prefabs** (`4 Complete All-In-One Rigs` + `4 Modular Plug-In Add-Ons`), **15 deterministisch in Blender 5.3 generierten, Quest-sicheren & MIT-lizenzierten `.fbx`-Hardware-Modellen** + 9 gemeinsamen Unity-`Standard`-PBR-Materialien, leichtgewichtigem `VRVideoQrStand`-UdonSharp-Listener, **1-Click Auto-Attach** im `VRVideoSetupWindow`, Dual-Backend (AVPro + UnityVideo inkl. AVPro-D3D11-Single-Flip-Fix) mit Auto-Aspect Fit & Multi-Zone Secondary Screens, Per-Room Idle Branding (`Global` / `Custom Poster` / `None`, `[UdonSynced]` + In-World-PIN-Tag-Prüfung), Public Creator Event-API + Drop-In `VRVideoCinemaLightingHook`, clientseitigem 0,6s Smooth Audio Fade & Audio Zones, Synced 3-State Loop (`Off`/`Single`/`Queue`) & A-B Repeat, Karaoke Pro Stage Callouts & 3-Zeilen-Lyrics, 4-Tab-Control-Deck (2.048-Slot-In-World-Suche & In-World PIN), Event-Sync, Now-Playing-Toast, Cover-Art + 5 GPU-Visualizer + AudioLink, GPU-Ambilight & 3D SBS/OU |
| **NethServer 8 Modul (`v2.4.0`)** | `ns8-vrvideo/` | Rootless-Podman-Modul mit FastAPI + `yt-dlp`-Auto-Updater + `ffmpeg` + `segno` QR-Generator, **Cross-Platform PC+Quest Cache Pre-Warming (`enableCrossPlatformPrewarm`, max. 2 parallele Background-Jobs, `< 10 ms` Cache-Hits)** & **schnelleren Live-Sync-Defaults (`2,0s` Intervall / `1,0s` Drift-Schwelle für alle `v1.6–v2.4`-Welten ohne Reupload!)**, **auto-publiziertem In-World-`Web Radio (24/7)`-Katalog (`publishRadioCatalog` + 18 kuratierte HTTPS-Presets + bis zu 32 eigene Admin-Sender)**, **dediziertem 5-Sprachen-`Web Radio`-Portal-Tab (`GET /api/v1/radio/stations`, 10 Genre-Quick-Chips, 40.000+ Radio-Browser-Sender)**, **sichtbarem 3-Modus-24/7-Auto-DJ (`Global` / `Custom` / `Off`, Sofortstart im leeren Raum, Icecast-/Shoutcast-Audio-Erkennung & 1-Klick-Presets im Cockpit)**, Per-Room Idle Branding (flüchtiger 64-MB-LRU-Cache), Self-Hosted DJ Live-HLS Push & Pull Channels, 512 Räume + Democratic Upvote Queue & Event-Timetable, Opt-In Audio DSP (`loudnorm`, `0.75x–1.5x`, `±4 st` Pitch-Shift, Vocal-Reduction), 5-Sprachen-PWA (`/manifest.webmanifest`, `/sw.js`, Mobile Share-Target), YouTube Anti-Bot Diagnostics + `cookies.txt` (`0600`) + PO-Token/Proxy, Discord Webhooks, Plex + Subsonic/Navidrome + Jellyfin Server-Listen, Multi-Tenant World Profiles, Community-Katalog + Dead-Link-Checker, gehärtetes NS8-Restic-Backup & Cockpit-UI |
| **Showcase-Welt (`v2.4.0`)** | `test-world/` | Fertige Unity-`2022.3.22f1`-VRChat-Demo-Welt mit Fast Multiplayer Sync (`< 1–2s`), 3D-Bühnenhardware (`VRV_StudioSpeakerTower`, `VRV_Cinema_Podium`), dedizierter **3D Prefab Showcase Alcove** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `WallMountTV`), Unibody-`VRVideo_PortableRemote` in magnetischer Ladestation, Live-`VRVideo_QRStand_Tabletop`, `VRV_SecondaryMonitor` am Bar-/DJ-Pult, Live-`VRVideoCinemaLightingHook`-Saaldimmung, GPU-Ambilight, Now-Playing-Toast, Karaoke-/Untertitel-Leiste, Creator Lab Pods & englischen Infotafeln |
| **VPM Repo Builder & Listing** | `scripts/build_vpm_repo.py` | Erzeugt deterministisches `.zip` (inkl. aller 8 `.prefab`-, 15 `.fbx`- und 9 PBR-`.mat`-Dateien + `.meta`) mit SHA-256, Multi-Version-`index.json` (`--existing-index`) und Zero-CDN Dark-Studio `index.html` mit 1-Klick-VCC-Button |

---

## Creator Prefab Suite (`v2.3.0` — 8 Drop-In 3D Prefabs & 1-Click Auto-Attach)

Alle **8 Creator-Prefabs** basieren auf **15 in Blender 5.3 skulptierten, Quest-optimierten & MIT-lizenzierten `.fbx`-Modellen** (`650–3.600` Tris/Modell, Lightmap-UVs, `isReadable = false`) mit **9 gemeinsamen Unity-Built-In-`Standard`-PBR-Materialien** — komplett ohne externe Shader-Abhängigkeiten auf **PC, Meta Quest/Android und iOS**.

| Kategorie | Prefab | Enthaltenes 3D-Hardware-Set (`.fbx`) & Einsatzbereich |
|---|---|---|
| **Complete All-In-One Rig** | `VRVideo_ModernGlass` | Ultra-schlanker 16:9-OLED-Rahmen aus gebürstetem Titan & Rauchglas (`VRV_ModernGlass_Frame`), Architektur-Soundbar (`VRV_ModernGlass_Soundbar`), schräger Boden-Pedestal (`VRV_ModernGlass_Pedestal`), Ambilight & 4-Tab-Control-Deck — ideal für moderne Lounges & Apartments |
| **Complete All-In-One Rig** | `VRVideo_CinemaConsole` | Großes 21:9-Proscenium aus Walnussholz & Satin-Messing (`VRV_Cinema_Frame21x9`), geneigtes Kino-Podium (`VRV_Cinema_Podium`), duale Studio-Referenz-Lautsprechertürme (`VRV_StudioSpeakerTower`) & Ambilight — ideal für Kinos & Heimkinos |
| **Complete All-In-One Rig** | `VRVideo_ClubDJDeck` | Aluminium-Box-Truss-Bühnenportal (`VRV_Club_TrussStage`), Pro-DJ-Booth mit Jog-Wheels & 4-Kanal-Mixer (`VRV_Club_DJBooth`), duale Club-Subwoofer-Stacks (`VRV_Club_SubStack`), Visualizer-Flügel & Vivid Ambilight — ideal für Clubs, Raves & DJ-Stages |
| **Complete All-In-One Rig** *(NEU)* | `VRVideo_WallMountTV` | Rahmenloser 16:9-Wand-OLED (`Z = 0` Wand-Pivot, `VRV_WallTV_Frame`) mit schwenkbarer VESA-Halterung, kompaktem Wand-Control-Dock (`VRV_WallControlDock`) & Ambilight-Halo — ideal für Bars, Zimmer & Wände |
| **Modular Plug-In Add-On** *(Upgraded)* | `VRVideo_PortableRemote` | Abgerundetes Unibody-Aluminium-Handheld-Tablet (`VRV_PortableTablet_Body`, `VRCPickup`) in gewichteter magnetischer Tisch-Ladestation (`VRV_PortableTablet_Dock`) mit Snap-Back-Home-Anker, Loop/A-B-Steuerung & Live-Raum-QR |
| **Modular Plug-In Add-On** *(NEU)* | `VRVideo_SecondaryScreen_TV` | Abgeschrägter 16:9 Bar-/Lounge-/DJ-Monitor mit Schwenkbügel (`VRV_SecondaryMonitor`) und Zero-Copy-GPU-Feed für `VRVideoScreenManager.secondaryScreens[]` |
| **Modular Plug-In Add-On** *(NEU)* | `VRVideo_SpeakerTower_AudioLink` | 1,95 m Studio-Referenz-Lautsprecherturm (`VRV_StudioSpeakerTower`) mit vorkonfigurierter 3D-`AudioSource` für `VRVideoAudioLinkBridge.extraSpeakers[]` |
| **Modular Plug-In Add-On** *(NEU)* | `VRVideo_QRStand_Tabletop` | Gewichteter eloxierter Alu-/Glas-Tischaufsteller (`VRV_TabletopQrStand`) mit leichtgewichtigem `VRVideoQrStand`-UdonSharp-Listener (`BehaviourSyncMode.None`, teilt die Core-QR-Textur ohne doppelten Netzwerk-Traffic) |

### 1-Click Auto-Attach Workflow (`Tools → VR-Video → Setup Player`)

1. Öffne in Unity **`Tools → VR-Video → Setup Player`** *(bzw. `Tools → VR-Video → Player Setup & NS8 Baker` / `VRVideoSetupWindow`)*.
2. Wähle eines der **4 Complete All-In-One Rigs** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck` oder `WallMountTV`) und spawne es mit einem Klick fertig verdrahtet in deine Szene.
3. Klicke im Bereich **Modular Add-Ons (1-Click Auto-Attach to Scene Player)** auf beliebig viele Erweiterungen (`Portable Remote + Dock`, `Secondary Screen TV`, `Speaker Tower`, `Tabletop QR Stand`): das Setup-Fenster erkennt automatisch den aktiven `VRVideoPlayerCore`, `VRVideoScreenManager` und `VRVideoAudioLinkBridge` in der offenen Szene und verdrahtet alle Referenzen ohne manuelles Inspector-Dragging.
4. Optional die **NS8-Relay-URL** (`v2.4.0` Server, 100 % Protocol `v1` kompatibel!) sowie optional einen **World Profile Slug** einmalig einbacken — fertig!

---

## Kernfunktionen (`v2.4.0` Unity VPM + `v2.4.0` NS8 Server)

### Fast Multiplayer Sync (`< 1–2s`) & NS8 Cross-Platform Cache Pre-Warming (`v2.4.0`)
- **90 % kleinere kompakte Udon-Sync-Payloads:** Reduziert den synchronisierten Netzwerk-Overhead massiv, verhindert VRChat-Serialization-Staus in vollen Club-/Kino-Instanzen und beschleunigt Track-Wechsel sowie Late-Joiner-Sync drastisch.
- **Ready-Anchor, Post-Start Fast-Converge & `+0,25s` AVPro-Seek-Kompensation:** Der Instanz-Owner verankert den exakten Wiedergabezeitpunkt erst, sobald der Stream tatsächlich spielbereit ist (**Ready-Anchor**), Clients konvergieren direkt nach dem Start aggressiv nach (**Post-Start Fast-Converge**), und AVPro-Seeks kompensieren die interne Dekodier-Latenz um **`+0,25s`** — für stabilen `< 1–2s`-Multiplayer-Gleichlauf zwischen PC und Quest.
- **Reaktionsschnelleres `5,5s` Raum-Polling:** Smartphone-Einreihungen aus dem Web-Portal starten in VR spürbar schneller ohne VRChat-Rate-Limit-Risiko.
- **NS8 Cross-Platform PC+Quest Cache Pre-Warming (`enableCrossPlatformPrewarm: true`):**
  - Sobald ein Link per Smartphone (`/api/v1/rooms/{room}/enqueue`), Event-Scheduler oder 24/7 Auto-DJ eingereiht wird, erwärmt das NS8-Backend im Hintergrund parallel sowohl den **`pc`**- als auch den **`android`/Quest**-Stream-Cache — noch **bevor** VRChat `state.json` überhaupt abfragt!
  - Spielt ein PC-Nutzer zuerst einen YouTube-/Twitch-/SoundCloud-Slot (`/api/v1/m/`, `/api/v1/s/`, `/api/v1/dyn/`, `/api/v1/rooms/`), erwärmt NS8 automatisch im Hintergrund die Gegenplattform (**`android`** bzw. **`pc`**) mit max. 2 parallelen, deduplizierten Background-Jobs (`fail-open`, überspringt direkte MP4/MP3/Radio-Streams) — Cross-Platform-Freunde landen direkt im **`< 10 ms` Cache-Hit** statt 3–5 s auf einen zweiten `yt-dlp`-Lauf zu warten.
- **Sofort schnellere Live-Sync-Defaults für bestehende Welten (`Zero World Re-Upload`):** `/api/v1/config.json` liefert ab `v2.4.0` standardmäßig **`syncIntervalSeconds: 2.0`** *(zuvor `5.0`)* und **`syncDriftThresholdSeconds: 1.0`** *(zuvor `2.5`)* — jede bestehende `v1.6–v2.3`-VRChat-Welt profitiert sofort nach dem NS8-Update!

### Veröffentlichter `Web Radio (24/7)`-In-World-Katalog, Web-Radio-Tab & 3-Modus 24/7 Auto-DJ (`v2.2.0` — Zero Unity Re-Upload!)
- **Sofort in VRChat Tab 1 (`Playlists`) — ganz ohne Welt-Reupload:** Das NS8-Backend veröffentlicht standardmäßig (`publishRadioCatalog: true`) die neue Playlist **`Web Radio (24/7)`** (`id: "web-radio"`, `mediaType: "audio"`) direkt in `/api/v1/catalog.json` — bestehend aus bis zu 32 eigenen Admin-Favoriten (`radioCustomStations`, erscheinen zuerst) plus 18 kuratierten, zuverlässigen 24/7-HTTPS-MP3/AAC-Streams (SomaFM, Nightride FM, Chillsynth FM, Radio Paradise, REYFM Lo-Fi, Dance Wave!, Deutschlandfunk Nova u. a.). Alle bestehenden `v1.6–v2.1`-Welten zeigen die Sender sofort in VR mit automatischem **AudioLink + GPU-Visualizer**!
- **Dedizierter 5-Sprachen-`Web Radio`-Portal-Tab:** Direkt neben *Live-Suche & Remote* bietet das Web-Portal einen eigenen Tab **`Web Radio`** mit **10 Genre-Quick-Chips** (`Top`, `Lo-Fi`, `Synthwave`, `EDM / Club`, `Chillout`, `Pop`, `Rock`, `Jazz`, `Anime / J-Pop`, `Deutsch`), Live-Suche über 40.000+ Radio-Browser-Sender (`GET /api/v1/radio/stations`, offline-sicherer Fallback auf kuratierte Sender) und 3 Direkt-Aktionen pro Sender: **`▶ Play Now`**, **`+ Queue`** und **`📻 24/7 Auto-DJ`**.
- **Sichtbarer 3-Modus-24/7-Auto-DJ (`Global` / `Custom` / `Off`) mit 1-Klick-Presets:** Jeder Raum zeigt ein Live-**`Auto-DJ`-Badge** im Web-Portal und im NS8-Cockpit (`Status.vue`) und lässt Hosts in *Host & Event Controls* zwischen **`Global`** *(Server-Standard)*, **`Custom`** *(eigener Sender / 1-Klick-Radio-Preset — auch wenn der globale Auto-DJ aus ist!)* und **`Off`** *(für diesen Raum stumm)* umschalten. Bei Aktivierung auf einem leeren Raum startet der Auto-DJ **sofort ohne 30s-Wartezeit** und erkennt Icecast-/Shoutcast-Radiostreams automatisch als `"audio"`. Im NS8-Cockpit (`Settings.vue`) steht ein **1-Klick-Radio-Preset-Picker** sowie die Verwaltung für eigene Favoriten-Radiosender bereit.

### Per-Room Idle Branding (`Global` / `Custom Poster` / `None`) & AVPro D3D11 Fix
- **Individuelles Raum-Poster per 5-Sprachen-Web-Remote:** Jeder der 512 Web-Remote-Räume kann im Bereich **Host & Event Controls** direkt vom Smartphone zwischen **`Global`** *(Server-/Profil-Standard)*, **`Custom Poster`** *(eigenes Event-/Club-Poster als PNG/JPEG ≤ 2 MB mit 16:9-Live-Vorschau, normalisiert auf ≤ 1920×1080 JPEG mit EXIF-Strip)* und **`None`** *(dunkler Leerlauf-Screen ohne globales Branding)* wechseln.
- **Multiplayer-Sync & Sicherheit:** Der VRChat-Instanz-Owner prüft bei aktiviertem **In-World Room PIN Lock** kryptografisch das `brandingPinTag` und synchronisiert Modus & Version per `[UdonSynced]` an alle Spieler (inklusive Late-Joinern). Auf dem NS8-Server liegen Raum-Poster ausschließlich in einem **flüchtigen 64-MB-LRU-Cache** (keine Aufblähung von Restic-Backups), werden beim Raum-Clear/Ablauf automatisch gelöscht, per IP-Rate-Limit geschützt und lassen sich im NS8-Cockpit zentral steuern (`enableRoomBranding`, `roomBrandingRequirePin`).
- **AVPro D3D11 Single-Flip Fix (`v2.0.1`):** Korrigierte Y-Orientierung im `VRVideoScreenVisualizer`-Shader verhindert auf dem Kopf stehende AVPro-Videos unter Windows D3D11 in VRChat.

### Zero-Reupload-Updates, Multi-Tenant World Profiles & 1-Klick VCC
- **Protocol `v1` Kompatibilität:** Einmalig im Unity-Editor gebackene NS8-Endpoints (`Tools → VR-Video → Player Setup & NS8 Baker`, inkl. 512 vorgebackener `roomBrandingUrls`) bleiben über alle `yt-dlp`-, Backend-, Live-, Katalog- und Branding-Updates hinweg stabil. Bestehende `v1.0`–`v2.0`-Welten funktionieren ohne Re-Upload weiter; ohne NS8-Server arbeitet der Player nahtlos im Direct-First-Modus.
- **Multi-Tenant World Profiles:** Bis zu 16 isolierte Welten-/Club-Profile auf einer einzigen NS8-Instanz (`/api/v1/profiles/{slug}/config.json` und `/api/v1/profiles/{slug}/branding/idle.jpg` mit Fallback auf globales Branding) — mit eigenem Hinweis, Standard-Server-Liste, Auto-DJ-URL und eigenem Idle-Poster, direkt per **World Profile Slug** in `VRVideoSetupWindow` einbackbar.
- **Multi-Version VPM-Repository:** GitHub Actions (`.github/workflows/publish-vpm.yml`) baut pro Release das VPM-Archiv, führt bestehende Versionen aus `index.json` zusammen (Upgrade- & Downgrade-Historie in VCC) und veröffentlicht die statische Dark-Studio-Landingpage auf GitHub Pages.

### Self-Hosted DJ Live-HLS Push & Pull Channels (Zero NS8 Firewall Config!)
- **HTTPS-natives Push-HLS über Traefik (`443`):** DJs streamen direkt per OBS Custom FFmpeg Output oder 1-Zeilen-`ffmpeg`-Kommando (im Cockpit generiert) an `PUT /api/v1/live/ingest/{slug}/{filename}` mit Bearer Stream-Key — **ohne manuelle NS8-Firewall-Regeln** (`tcp-ports-demand="1"`). Sliding-Ring-Buffer (max. `128 MB`, Auto-Offline nach 20s Inaktivität) und öffentliche Wiedergabe über `GET /api/v1/live/{slug}/index.m3u8`.
- **Pull-Stream Channels & `ON AIR`-Strip:** Externe HLS-/Icecast-/RTMP-Quellen lassen sich als benannte Pull-Kanäle anbinden; aktive Kanäle erscheinen als `ON AIR`-Karten im Web-Portal mit 1-Klick-Start im gewählten Raum.

### 512 Räume, Democratic Upvote Queue, 24/7 Auto-DJ & Event-Timetable
- **512 kollisionsfreie Räume + 512 Shared Dynamic Pool:** Räume `Room 001`–`Room 512` (Kurz-URLs `/r/1`..`/r/512`, QR-Code direkt in VR) mit Abandoned-Room Auto-Clear, **In-World Room PIN Lock**, **Host-/Gäste-Modus** (`hostOnlyControl`, Gast-Queue-Limit `1–16`) und **Multi-Instanz Watch-Party („Event-Sync“)**.
- **Democratic Upvote Queue:** Optional pro Raum aktivierbar — jeder Gast darf pro Queue-Eintrag einmal abstimmen (`POST /api/v1/rooms/{room}/items/{seq}/vote`); kommende Tracks werden stabil nach Stimmen sortiert, ohne den aktuell laufenden Slot zu unterbrechen.
- **24/7 Auto-DJ Fallback & Event-Timetable:** Der integrierte `EventScheduler` (bis zu 64 Regeln nach Wochentag & UTC-Uhrzeit) startet geplante Club-Sets/Shows automatisch im Zielraum (optional mit aktiviertem `Event-Sync`) und füllt verbundene, leere Räume per Cooldown-geschütztem **24/7 Auto-DJ** automatisch nach.

### 5-Sprachen-PWA & Mobile Share-Target („Share → VR-Video“)
- **Installierbare Progressive Web App:** Das Dark-Studio Web-Portal (`/` & `/remote/{room}`) liefert `/manifest.webmanifest`, `/sw.js` und App-Icons in **Deutsch, Englisch, Japanisch, Französisch und Spanisch** (`DE, EN, JA, FR, ES`) — strikt XSS-sicher (`0` `innerHTML`, `0` externe CDNs).
- **Mobile Share-Target („Share → VR-Video“):** Links aus YouTube, SoundCloud, Browser oder anderen Apps direkt per Android/iOS-Teilen-Menü an VR-Video senden (`?shared_url` / `?shared_text`) und mit 1 Tap in den zuletzt genutzten Raum einreihen.

### Opt-In Server Audio DSP, Client-Side Smooth Fades & Karaoke Pro
- **Opt-In Server Audio DSP (`enableAudioDsp: false` Standard):** CPU-begrenzt über `maxConcurrentTranscodes` + `500 MB` `/tmp`-LRU-Cap mit Fail-Open auf den Original-Stream:
  - **Loudness Normalization (`loudnorm`):** Einheitliche Lautstärke über wechselnde Quellen (`I=-14`, `TP=-1.5`).
  - **Playback Speed (`0.75x / 1.0x / 1.25x / 1.5x`):** Anpassbare Abspielgeschwindigkeit für Tanz-Training, Sprachlernen oder Speed-Listening.
  - **Karaoke Pitch-Shift (`±4 st` / `-4..+4` Halbtöne) & Vocal-Reduction:** Tonartenanpassung und Center-Channel-Gesangsreduktion direkt beim Einreihen, inklusive **Karaoke Pro Stage Callouts** (Sänger, Pitch, Speed, Instrumental & Up-Next) + **3-Zeilen-LRCLIB-Lyrics**.
- **Client-seitiges 0,6s Smooth Audio Fade & Audio Zones:** `VRVideoAudioLinkBridge` blendet Tracks sanft in `0,6s` ein und aus und bietet `SetZoneVolumeMultiplier(0..1)` für Lounge-/Zonen-Ducking per World-Trigger, ohne den Nutzer-Lautstärkeregler zu überschreiben (PC & Quest, 0 Server-CPU).

### Public Creator Event-API, `VRVideoCinemaLightingHook`, A-B Repeat & 8 3D Creator Prefabs
- **Public Creator Event-API:** Standardisierte UdonSharp-Events über `creatorEventListeners` (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`) samt Read-Only-Gettern (`GetActiveMediaType`, `GetActiveSingerName`, `GetLoopMode`, `HasAbLoop`, `IsEventSyncActive`).
- **Drop-In `VRVideoCinemaLightingHook`:** Fertige Zero-Code-Komponente, die bei Video-/Audio-Club-/Idle-Wechseln automatisch `Light[]`-Saalbeleuchtung sanft dimmt, Club-/Vorhang-`GameObject[]` schaltet und optionale `Animator`-Bool-Parameter setzt.
- **Synced 3-State Loop (`Off` / `Single` / `Queue`) & A-B Repeat Loop:** 100 % clientseitig und netzwerksynchron in Unity — im `Queue`-Modus werden beendete Tracks automatisch ans Ende der Warteschlange zurückgehängt; A-B-Abschnitte lassen sich direkt im Control-Deck oder Portable Remote setzen und löschen.
- **8 3D Creator-Prefabs, 15 Blender-`.fbx`-Modelle & Multi-Zone Secondary Screens:** Alle **4 Complete All-In-One Rigs** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `WallMountTV`) und **4 Modular Plug-In Add-Ons** (`PortableRemote + Charging Dock`, `SecondaryScreen_TV`, `SpeakerTower_AudioLink`, `QRStand_Tabletop`) nutzen Quest-sichere Blender-PBR-`.fbx`-Hardware mit **1-Click Auto-Attach** im Setup-Fenster. Über `VRVideoScreenManager.secondaryScreens[]` lassen sich beliebig viele Nebenbildschirme mit eigenem Aspect-Override (`16:9` Bar-TV neben `21:9` Kino) per Zero-Copy-GPU-Textur speisen.

### Plex, Navidrome/Subsonic, Plattformen, Operations & Backup Hardening
- **Plex & Subsonic / Navidrome Server-Listen:** Native Adapter für **Plex** (`X-Plex-Token` + `sectionId`, Filme/Serien/Audio) und **Subsonic / Navidrome / OpenSubsonic** (gesalzener MD5-Token ohne Credential-Leak, sofort mit GPU-Visualizer, Cover-Art & AudioLink in VRChat) ergänzen **Jellyfin**, JSON-Kataloge und manuelle Listen.
- **Erweiterte Plattformen, Radio & Community:** Unterstützung bzw. Media-Type-Hints für **YouTube**, **Twitch (Live/Clips/VODs)**, **SoundCloud**, **Spotify Metadata-Bridge**, **40.000+ Radio-Browser-Sender**, **Vimeo**, **PeerTube**, **Bilibili** und **NicoNico**; unbegrenzter Community-Katalog (4-Layer-Limiter, Top-Charts & SSRF-sicherer Dead-Link-Checker).
- **YouTube Anti-Bot Diagnostics, `cookies.txt` (`0600`) & PO-Token / Proxy:** Im NS8-Cockpit lassen sich Netscape-`cookies.txt` (`0600`, max. `512 KB`, niemals im Klartext exportiert), ein PO-Token-Provider sowie ein Outbound-Proxy hinterlegen und per **„Test Extraction“** live auf Bot-Checks, `yt-dlp`- und `deno`-Version testen.
- **Discord Webhooks:** SSRF-geprüfte, debouncte Benachrichtigungen für **Events / Live ON AIR**, **Community-Aktivität** und **`yt-dlp`-Fehler-/Bot-Alerts** (inkl. Test-Button im Cockpit).
- **Quest / iOS Smart-Transcode, Visuals & NS8 Restic Backup Hardening:** Jellyfin-HLS/FLAC-Fix & opt-in 720p Mobile-Transcode, 5 GPU-Visualizer, AudioLink, 100 % GPU-Ambilight, 3D-Kino (SBS/OU), datenschutzfreundliche Cockpit-Analytics (0 IP-/URL-Logs) sowie vollständige `state-include.conf`-Absicherung für NS8 Restic Backup/Restore (`live-channels.json`, `schedules.json`, `world-profiles.json`, `profiles/`, `ytdlp-cookies.txt`, `idle-branding.jpg`, `analytics.json`).

> **VRChat-Hinweis:** Für selbst gehostete NS8-Domains muss im VRChat-Client „Allow Untrusted URLs“ aktiviert sein. Direkte YouTube-/Twitch-Links funktionieren im serverlosen Direktmodus auch ohne diese Einstellung.

---

## Showcase-Welt (`test-world/`)

Das fertige Unity-`2022.3.22f1`-Projekt in [`test-world/`](test-world/README.md) demonstriert alle `v2.4.0`-Funktionen zum direkten Testen oder Hochladen in VRChat:
- Architektonisches Multi-Screen-Kino mit 3D-Bühnenhardware (`VRV_StudioSpeakerTower` & `VRV_Cinema_Podium`), synchronisierter Seitenwand, **sekundärem Bar-/DJ-Preview-Monitor** (`VRV_SecondaryMonitor` / `secondaryScreens`), **Live-`VRVideoCinemaLightingHook`** (automatische Saaldimmung & Club-Akzentlichter), AudioLink-Säulen, **100 % GPU-Ambilight**, **Now-Playing/Up-Next-Toast** und **Karaoke-/Untertitel-Leiste**.
- Dedizierte **3D Prefab Showcase Alcove** zur VR-Inspektion aller 4 Complete Rigs (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `WallMountTV`), plus Lounge-Beistelltisch mit dem upgegradeten Unibody-**`VRVideo_PortableRemote`** in seiner magnetischen Ladestation und einem Live-**`VRVideo_QRStand_Tabletop`** sowie interaktiven **Creator Inputs & Outputs Lab Pods**.
- 4-Tab-Control-Deck (inkl. 3-State Loop & A-B Repeat, QR-Web-Remote für 512 Räume + In-World PIN & Per-Room Idle Branding, 2.048-Slot-In-World-Suche) und englische `v2.4.0`-Dokumentations-Tafeln.

---

## Installation & Schnellstart

### 1. VRChat-Plugin über VCC installieren (1-Klick)

1. Öffne die gehostete Listing-Seite **[https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)** und klicke auf **Add to VRChat Creator Companion (VCC)** (oder nutze direkt `vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json`).
2. Füge im VCC unter **Manage Project** das Paket **`VR-Video Player`** (`com.vrvideo.player` `v2.4.0`) zu deinem VRChat-Worlds-Projekt hinzu.
3. Öffne in Unity `Tools → VR-Video → Setup Player` *(bzw. `Player Setup & NS8 Baker`)*, platziere eines der **4 Complete All-In-One Rigs** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `WallMountTV`), ergänze per **1-Click Auto-Attach** beliebige **Modular Add-Ons** (`PortableRemote + Charging Dock`, `SecondaryScreen_TV`, `SpeakerTower_AudioLink`, `QRStand_Tabletop`) und backe optional deine NS8-Relay-URL (`v2.4.0` Server, 100 % Protocol `v1` kompatibel) sowie bei Bedarf einen **World Profile Slug** einmalig ein.

### 2. NethServer 8 Modul installieren (NethForge oder CLI — `v2.4.0`, 100 % Protocol `v1` kompatibel)

**Empfohlen über die BLS-ISP NethForge (Software Center):**
- Repository-URL im NS8 Software Center hinterlegen:
  ```text
  https://raw.githubusercontent.com/BLS-ISP/ns8-nethforge/repomd/ns8/updates/
  ```
- **VR-Video** direkt im NS8 Software Center installieren oder auf **`2.4.0`** aktualisieren (**kein Unity-Welt-Reupload erforderlich — bestehende `v1.6–v2.3`-Welten profitieren sofort von `2,0s`/`1,0s` Sync-Defaults & PC+Quest Pre-Warming!**).

**Oder direkt per NS8-CLI:**
```bash
# Neuinstallation auf Node 1:
add-module ghcr.io/generablack/vrvideo:2.4.0 1

# Update einer bestehenden Instanz (ohne VRChat-Welt-Reupload!):
api-cli run update-module --data '{"module_url":"ghcr.io/generablack/vrvideo:2.4.0","instances":["vrvideo1"]}'
```

**Oder lokal aus den Quellen bauen (`ns8-vrvideo/`):**
```bash
cd ns8-vrvideo
IMAGETAG=2.4.0 REPO_PREFIX=ghcr.io/<eure-org> ./build-images.sh
add-module ghcr.io/<eure-org>/vrvideo:2.4.0 1
```
Anschließend im **NS8-Cockpit** Hostname (FQDN), Let's Encrypt, `yt-dlp`-Auto-Update, **Cross-Platform PC+Quest Cache Pre-Warming**, veröffentlichten `Web Radio (24/7)`-Katalog & eigene Favoriten-Sender, 24/7 Auto-DJ (inkl. 1-Klick-Radio-Presets), Live-DJ-Kanäle, Event-Timetable, Opt-In Audio DSP, YouTube-Cookies/PO-Token/Proxy + Diagnose, Discord Webhooks, Plex/Subsonic/Jellyfin Server-Listen, Multi-Tenant World Profiles, Radio-Verzeichnis sowie Idle-Event-Branding konfigurieren. Weitere Details stehen in [`ns8-vrvideo/README.md`](ns8-vrvideo/README.md).

### 3. Tests & lokalen VPM-Build ausführen

```powershell
# Python: Protokollvertrag + NS8-Backend + NS8-Modulregeln + VPM-Packaging
$env:PYTHONPATH = "ns8-vrvideo/backend;ns8-vrvideo/backend/tests"
.\.venv\Scripts\python.exe -m pytest protocol/tests ns8-vrvideo/backend/tests tests/test_vpm_packaging.py -v

# .NET: UdonSharp-Kernlogik, Loop/A-B, Fade, Creator Event-API, Karaoke, Fair-Queue, Vote-Skip & Guards
dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj

# NS8 Cockpit Vue UI Build
Push-Location ns8-vrvideo\ui; npm run build; Pop-Location

# VPM-Paket + Multi-Version index.json + Dark-Studio index.html lokal bauen
.\.venv\Scripts\python.exe scripts/build_vpm_repo.py `
  --repo-url https://generablack.github.io/VR-Video `
  --existing-index https://generablack.github.io/VR-Video/index.json
```
Ausgabe unter `dist/vpm/` (`index.html`, `index.json` + `com.vrvideo.player-2.4.0.zip`).
