# VR-Video — Update-Stable VRChat World Player + NethServer 8 Media Relay (`v2.1.0`)

Ein wiederverwendbares **VRChat-World-Plugin (VCC/VPM)** für synchronisierte Video-, Live-DJ-, Radio-, Musik- und Karaoke-Wiedergabe auf **PC, Meta Quest/Android und iOS** — inklusive **1-Klick-VCC-Repository**, **Per-Room Idle Branding (`Global` / `Custom Poster` / `None`) direkt per Smartphone-Web-Remote**, **Self-Hosted DJ Live-HLS Push & Pull Channels**, **512 Web-Remote-Räumen mit Democratic Upvote Queue, 24/7 Auto-DJ, Event-Timetable, Host-/Gäste-Modus & Event-Sync**, **5-Sprachen-PWA mit Mobile Share-Target („Share → VR-Video“)**, **Opt-In Server Audio DSP (`loudnorm`, Playback Speed, Karaoke Pitch-Shift)**, **clientseitigen 0,6s Smooth Audio Fades & Audio Zones**, **Plex / Navidrome / Subsonic / Jellyfin Server-Listen**, **Multi-Tenant World Profiles**, **YouTube Anti-Bot Diagnostics & Discord Webhooks**, **Public Creator Event-API + `VRVideoCinemaLightingHook`**, **Synced 3-State Loop & A-B Repeat**, **Multi-Zone Secondary Screens**, **4 fertigen Creator-Prefabs (inkl. greifbarem `VRVideo_PortableRemote`)** sowie einem optionalen **NethServer-8-Modul**, über das `yt-dlp`-, Live-, Playlist-, Radio- und Branding-Updates zentral ausgerollt werden, **ohne dass World-Creator ihre Welten neu hochladen müssen**.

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
| **Protocol Contract (`v1`)** | `protocol/v1/` | Fest versionierter, strikt additiv-kompatibler Vertrag (`config.json`, `catalog.json`, `server-lists`, `rooms/{0..511}/state.json` & `rooms/{0..511}/branding/idle.jpg`, `branding/idle.jpg`, `profiles/{slug}/config.json` & `branding/idle.jpg`, `live/channels` & `live/{slug}/index.m3u8`, `subs/*.json`, `playlist/resolve`, Plattform-Slots `/api/v1/m/`, `/api/v1/s/`, `/api/v1/rooms/`, Relay `/api/v1/r`) — `v1.6–v2.0`-Welten laufen nahtlos weiter |
| **VRChat VPM Plugin (`v2.1.0`)** | `packages/com.vrvideo.player/` | Update-stabiler UdonSharp-Kern, Dual-Backend (AVPro + UnityVideo inkl. `v2.0.1` AVPro-D3D11-Single-Flip-Fix) mit Auto-Aspect Fit & Multi-Zone Secondary Screens, **Per-Room Idle Branding (`Global` / `Custom Poster` / `None`, `[UdonSynced]` für alle Spieler & Late-Joiner + In-World-PIN-Tag-Prüfung)**, Public Creator Event-API + Drop-In `VRVideoCinemaLightingHook`, clientseitiges 0,6s Smooth Audio Fade & Audio Zones, Synced 3-State Loop (`Off`/`Single`/`Queue`) & A-B Repeat, Karaoke Pro Stage Callouts & 3-Zeilen-Lyrics, 4-Tab-Control-Deck (2.048-Slot-In-World-Suche & In-World PIN), Event-Sync, Idle-Branding, Now-Playing-Toast, Cover-Art + 5 GPU-Visualizer + AudioLink, GPU-Ambilight, 3D SBS/OU & **4 fertige Creator-Prefabs** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`, `VRVideo_PortableRemote`) |
| **NethServer 8 Modul (`v2.1.0`)** | `ns8-vrvideo/` | Rootless-Podman-Modul mit FastAPI + `yt-dlp`-Auto-Updater + `ffmpeg` + `segno` QR-Generator, **Per-Room Idle Branding (`POST/DELETE /api/v1/rooms/{room}/branding`, flüchtiger 64-MB-LRU-Cache, EXIF-Strip, IP-Rate-Limit, Auto-Purge & Cockpit-Schalter)**, Self-Hosted DJ Live-HLS Push (`PUT /api/v1/live/ingest/{slug}/...`) & Pull Channels, 512 Räume + Democratic Upvote Queue + 24/7 Auto-DJ & Event-Timetable, Opt-In Audio DSP (`loudnorm`, `0.75x–1.5x`, `±4 st` Pitch-Shift, Vocal-Reduction), 5-Sprachen-PWA (`/manifest.webmanifest`, `/sw.js`, Mobile Share-Target), YouTube Anti-Bot Diagnostics + `cookies.txt` (`0600`) + PO-Token/Proxy, Discord Webhooks, Plex + Subsonic/Navidrome + Jellyfin Server-Listen, Multi-Tenant World Profiles, Community-Katalog + Dead-Link-Checker, gehärtetes NS8-Restic-Backup & Cockpit-UI |
| **Showcase-Welt** | `test-world/` | Fertige Unity-`2022.3.22f1`-VRChat-Demo-Welt mit architektonischem Multi-Screen-Kino, Live-`VRVideoCinemaLightingHook`-Saaldimmung, greifbarem `VRVideo_PortableRemote`-Tablet, sekundärem Bar-/DJ-Preview-Monitor, GPU-Ambilight, Now-Playing-Toast, Karaoke-/Untertitel-Leiste, Creator Lab Pods & englischen `v2.1.0`-Infotafeln |
| **VPM Repo Builder & Listing** | `scripts/build_vpm_repo.py` | Erzeugt deterministisches `.zip` (inkl. aller Creator-Prefabs) mit SHA-256, Multi-Version-`index.json` (`--existing-index`) und Zero-CDN Dark-Studio `index.html` mit 1-Klick-VCC-Button |

---

## Kernfunktionen (`v2.1.0`)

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

### Public Creator Event-API, `VRVideoCinemaLightingHook`, A-B Repeat & 4 Creator Prefabs
- **Public Creator Event-API:** Standardisierte UdonSharp-Events über `creatorEventListeners` (`OnVRVideoTrackStarted`, `OnVRVideoPlaybackStateChanged`, `OnVRVideoAudioModeChanged`, `OnVRVideoEventSyncChanged`) samt Read-Only-Gettern (`GetActiveMediaType`, `GetActiveSingerName`, `GetLoopMode`, `HasAbLoop`, `IsEventSyncActive`).
- **Drop-In `VRVideoCinemaLightingHook`:** Fertige Zero-Code-Komponente, die bei Video-/Audio-Club-/Idle-Wechseln automatisch `Light[]`-Saalbeleuchtung sanft dimmt, Club-/Vorhang-`GameObject[]` schaltet und optionale `Animator`-Bool-Parameter setzt.
- **Synced 3-State Loop (`Off` / `Single` / `Queue`) & A-B Repeat Loop:** 100 % clientseitig und netzwerksynchron in Unity — im `Queue`-Modus werden beendete Tracks automatisch ans Ende der Warteschlange zurückgehängt; A-B-Abschnitte lassen sich direkt im Control-Deck oder Portable Remote setzen und löschen.
- **4 Creator-Prefabs & Multi-Zone Secondary Screens:** Neben `VRVideo_ModernGlass`, `VRVideo_CinemaConsole` und `VRVideo_ClubDJDeck` enthält `v2.1.0` das greifbare Handheld-Tablet **`VRVideo_PortableRemote.prefab`** (Play/Pause, Volume, Mute, Spatial Audio, Loop/A-B, Raum-QR & Snap-Back/Respawn). Über `VRVideoScreenManager.secondaryScreens[]` lassen sich beliebig viele Nebenbildschirme mit eigenem Aspect-Override (`16:9` Bar-TV neben `21:9` Kino) per Zero-Copy-GPU-Textur speisen.

### Plex, Navidrome/Subsonic, Plattformen, Operations & Backup Hardening
- **Plex & Subsonic / Navidrome Server-Listen:** Native Adapter für **Plex** (`X-Plex-Token` + `sectionId`, Filme/Serien/Audio) und **Subsonic / Navidrome / OpenSubsonic** (gesalzener MD5-Token ohne Credential-Leak, sofort mit GPU-Visualizer, Cover-Art & AudioLink in VRChat) ergänzen **Jellyfin**, JSON-Kataloge und manuelle Listen.
- **Erweiterte Plattformen, Radio & Community:** Unterstützung bzw. Media-Type-Hints für **YouTube**, **Twitch (Live/Clips/VODs)**, **SoundCloud**, **Spotify Metadata-Bridge**, **40.000+ Radio-Browser-Sender**, **Vimeo**, **PeerTube**, **Bilibili** und **NicoNico**; unbegrenzter Community-Katalog (4-Layer-Limiter, Top-Charts & SSRF-sicherer Dead-Link-Checker).
- **YouTube Anti-Bot Diagnostics, `cookies.txt` (`0600`) & PO-Token / Proxy:** Im NS8-Cockpit lassen sich Netscape-`cookies.txt` (`0600`, max. `512 KB`, niemals im Klartext exportiert), ein PO-Token-Provider sowie ein Outbound-Proxy hinterlegen und per **„Test Extraction“** live auf Bot-Checks, `yt-dlp`- und `deno`-Version testen.
- **Discord Webhooks:** SSRF-geprüfte, debouncte Benachrichtigungen für **Events / Live ON AIR**, **Community-Aktivität** und **`yt-dlp`-Fehler-/Bot-Alerts** (inkl. Test-Button im Cockpit).
- **Quest / iOS Smart-Transcode, Visuals & NS8 Restic Backup Hardening:** Jellyfin-HLS/FLAC-Fix & opt-in 720p Mobile-Transcode, 5 GPU-Visualizer, AudioLink, 100 % GPU-Ambilight, 3D-Kino (SBS/OU), datenschutzfreundliche Cockpit-Analytics (0 IP-/URL-Logs) sowie vollständige `state-include.conf`-Absicherung für NS8 Restic Backup/Restore (`live-channels.json`, `schedules.json`, `world-profiles.json`, `profiles/`, `ytdlp-cookies.txt`, `idle-branding.jpg`, `analytics.json`).

> **VRChat-Hinweis:** Für selbst gehostete NS8-Domains muss im VRChat-Client „Allow Untrusted URLs“ aktiviert sein. Direkte YouTube-/Twitch-Links funktionieren im serverlosen Direktmodus auch ohne diese Einstellung.

---

## Showcase-Welt (`test-world/`)

Das fertige Unity-`2022.3.22f1`-Projekt in [`test-world/`](test-world/README.md) demonstriert alle `v2.1.0`-Funktionen zum direkten Testen oder Hochladen in VRChat:
- Architektonisches Multi-Screen-Kino mit Hauptleinwand, synchronisierter Seitenwand, **sekundärem Bar-/DJ-Preview-Monitor** (`secondaryScreens`), **Live-`VRVideoCinemaLightingHook`** (automatische Saaldimmung & Club-Akzentlichter), AudioLink-Säulen, **100 % GPU-Ambilight**, **Now-Playing/Up-Next-Toast** und **Karaoke-/Untertitel-Leiste**.
- Interaktive **Creator Inputs & Outputs Lab Pods** sowie alle **4 Creator-Prefabs** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck` und das greifbare **`VRVideo_PortableRemote`**-Tablet am Lounge-Tisch).
- 4-Tab-Control-Deck (inkl. 3-State Loop & A-B Repeat, QR-Web-Remote für 512 Räume + In-World PIN & Per-Room Idle Branding, 2.048-Slot-In-World-Suche) und englische `v2.1.0`-Dokumentations-Tafeln.

---

## Installation & Schnellstart

### 1. VRChat-Plugin über VCC installieren (1-Klick)

1. Öffne die gehostete Listing-Seite **[https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)** und klicke auf **Add to VRChat Creator Companion (VCC)** (oder nutze direkt `vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json`).
2. Füge im VCC unter **Manage Project** das Paket **`VR-Video Player`** (`com.vrvideo.player`) zu deinem VRChat-Worlds-Projekt hinzu.
3. Öffne in Unity `Tools → VR-Video → Player Setup & NS8 Baker`, platziere eines der **4 Creator-Prefabs** (inkl. `VRVideo_PortableRemote`) und backe optional deine NS8-Relay-URL (und bei Bedarf einen **World Profile Slug**) einmalig ein.

### 2. NethServer 8 Modul installieren (NethForge oder CLI)

**Empfohlen über die BLS-ISP NethForge (Software Center):**
- Repository-URL im NS8 Software Center hinterlegen:
  ```text
  https://raw.githubusercontent.com/BLS-ISP/ns8-nethforge/repomd/ns8/updates/
  ```
- **VR-Video** direkt im NS8 Software Center installieren oder auf **`2.1.0`** aktualisieren.

**Oder direkt per NS8-CLI:**
```bash
# Neuinstallation auf Node 1:
add-module ghcr.io/generablack/vrvideo:2.1.0 1

# Update einer bestehenden Instanz (ohne VRChat-Welt-Reupload!):
api-cli run update-module --data '{"module_url":"ghcr.io/generablack/vrvideo:2.1.0","instances":["vrvideo1"]}'
```

**Oder lokal aus den Quellen bauen (`ns8-vrvideo/`):**
```bash
cd ns8-vrvideo
IMAGETAG=2.1.0 REPO_PREFIX=ghcr.io/<eure-org> ./build-images.sh
add-module ghcr.io/<eure-org>/vrvideo:2.1.0 1
```
Anschließend im **NS8-Cockpit** Hostname (FQDN), Let's Encrypt, `yt-dlp`-Auto-Update, Live-DJ-Kanäle, Event-Timetable & 24/7 Auto-DJ, Opt-In Audio DSP, YouTube-Cookies/PO-Token/Proxy + Diagnose, Discord Webhooks, Plex/Subsonic/Jellyfin Server-Listen, Multi-Tenant World Profiles, Radio-Verzeichnis sowie Idle-Event-Branding konfigurieren. Weitere Details stehen in [`ns8-vrvideo/README.md`](ns8-vrvideo/README.md).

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
Ausgabe unter `dist/vpm/` (`index.html`, `index.json` + `com.vrvideo.player-2.1.0.zip`).
