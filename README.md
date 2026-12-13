# VR-Video — Update-Stable VRChat World Player + NethServer 8 Media Relay (`v1.9.0`)

Ein wiederverwendbares **VRChat-World-Plugin (VCC/VPM)** für synchronisierte Video-, Radio-, Musik- und Karaoke-Wiedergabe auf **PC, Meta Quest/Android und iOS** — inklusive **1-Klick-VCC-Repository**, **512 Web-Remote-Räumen mit Host-/Gäste-Modus & Event-Sync**, **unbegrenztem Community-Katalog**, **SoundCloud / Spotify-Bridge / 40.000+ Live-Radios / Karaoke-Stage**, **Twitch/AVPro Auto-Aspect Fit**, **austauschbarem Idle-Event-Branding**, **Now-Playing-Toast**, **Cover-Art & 5 GPU-Visualizer-Themes**, **100 % GPU-Ambilight**, **3D-Kino-Komfort**, **3 fertigen Creator-Prefabs** sowie einem optionalen **NethServer-8-Modul**, über das `yt-dlp`-, Playlist-, Radio- und Branding-Updates zentral ausgerollt werden, **ohne dass World-Creator ihre Welten neu hochladen müssen**.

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
| **Protocol Contract (`v1`)** | `protocol/v1/` | Fest versionierter, strikt additiv-kompatibler Vertrag (`config.json`, `catalog.json`, `server-lists`, `rooms/{0..511}/state.json`, `branding/idle.jpg`, `subs/*.json`, `playlist/resolve`, Plattform-Slots `/api/v1/m/`, `/api/v1/s/`, `/api/v1/rooms/`, Relay `/api/v1/r`) |
| **VRChat VPM Plugin (`v1.9.0`)** | `packages/com.vrvideo.player/` | Update-stabiler UdonSharp-Kern, Dual-Backend (AVPro + UnityVideo) mit Twitch/AVPro Auto-Aspect Fit, zentraler 5,2s-Download-Scheduler, 4-Tab-Control-Deck (inkl. 2.048-Slot-In-World-Suche & In-World Room PIN), Event-Sync Watch-Party, austauschbares Idle-Branding, Now-Playing/Up-Next-Toast, 3-Zeilen-Karaoke-Stage & Untertitel, Cover-Art + 5 GPU-Visualizer + AudioLink, GPU-Ambilight, 3D SBS/OU, Fair-Queue/Vote-Skip/Approval & 3 fertige Creator-Prefabs (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`) |
| **NethServer 8 Modul (`v1.9.0`)** | `ns8-vrvideo/` | Rootless-Podman-Modul mit FastAPI + `yt-dlp`-Auto-Updater + `ffmpeg` + `segno` QR-Generator, SSRF-Schutz, 512 isolierte Web-Remote-Räume + 512 Shared Dynamic Pool Slots + Abandoned Auto-Clear, Host-/Gäste-Modus & Event-Sync, unbegrenzter Community-Katalog (4-Layer-Limiter + Play-Charts + Dead-Link-Checker), SoundCloud + Spotify-Bridge + 40k+ Radio-Browser + YouTube/SoundCloud-Playlist-Import + LRCLIB-Lyrics + opt-in Karaoke Vocal-Reduction, Quest/iOS Smart-Transcode & Jellyfin FLAC-Fix, Idle-Branding-Upload, datenschutzfreundliche Cockpit-Analytics, 5-Sprachen-Web-Portal (`EN/DE/JA/FR/ES`), NS8-Backup/Restore & Cockpit-UI |
| **Showcase-Welt** | `test-world/` | Fertige Unity-`2022.3.22f1`-VRChat-Demo-Welt mit architektonischem Multi-Screen-Kino, GPU-Ambilight, Now-Playing-Toast, Karaoke-/Untertitel-Leiste, interaktiven Creator Inputs & Outputs Lab Pods, 4-Tab-Control-Deck mit QR-Remote & englischen Infotafeln |
| **VPM Repo Builder & Listing** | `scripts/build_vpm_repo.py` | Erzeugt deterministisches `.zip` mit SHA-256, Multi-Version-`index.json` (`--existing-index`) und Zero-CDN Dark-Studio `index.html` mit 1-Klick-VCC-Button |

---

## Kernfunktionen (`v1.9.0`)

### Zero-Reupload-Updates & 1-Klick VCC-Repository
- **Protocol `v1` Stabilität:** Einmalig im Unity-Editor gebackene NS8-Endpoints (`Tools → VR-Video → Player Setup & NS8 Baker`) bleiben über alle `yt-dlp`-, Backend-, Katalog- und Branding-Updates hinweg stabil. Bestehende `v1.0`–`v1.8`-Welten laufen ohne Re-Upload weiter; ohne NS8-Server arbeitet der Player nahtlos im Direct-First-Modus.
- **Multi-Version VPM-Repository:** GitHub Actions (`.github/workflows/publish-vpm.yml`) baut pro Release das VPM-Archiv, führt bestehende Versionen aus `index.json` zusammen (Upgrade- & Downgrade-Historie in VCC) und veröffentlicht die statische Dark-Studio-Landingpage auf GitHub Pages.

### 512 Räume, Host-/Gäste-Modus, Event-Sync & In-World PIN
- **512 kollisionsfreie Räume + 512 Shared Dynamic Pool:** Räume `Room 001`–`Room 512` (Kurz-URLs `/r/1`..`/r/512`, QR-Code direkt in VR) teilen sich einen dynamischen 512-Slot-Pool mit automatischem **Abandoned-Room Auto-Clear**, sodass verlassene Räume sauber freigegeben werden.
- **In-World Room PIN Lock:** Raum-PINs lassen sich direkt im VR-Control-Deck setzen, sperren und entsperren.
- **Granulare Queue-Verwaltung & Host-/Gäste-Modus:** Einzelne Tracks gezielt löschen oder per **↑ „Als Nächstes“** / hoch-runter umsortieren. Im aktivierbaren **Host-Modus** (`hostOnlyControl`) steuern nur Hosts mit Raum-PIN *Play Now*, *Reorder*, *Delete*, *Clear* & *Policy*, während Gäste ohne PIN fair bis zum einstellbaren **Gast-Queue-Limit (`1–16`)** einreihen dürfen.
- **Multi-Instanz Watch-Party („Event-Sync“):** Über Server-Startzeitstempel (`serverNowUnix` / `eventStartedAtUnix`) laufen beliebig viele VRChat-Instanzen im selben Raum synchron auf ~0,5–1,5 Sekunden genau (Livestreams bleiben automatisch an der Live-Edge).

### Musik, 40.000+ Live-Radios, Playlists & Karaoke-Stage
- **Multi-Plattform-Audio & Playlists:** Native Unterstützung für **SoundCloud** (Tracks & Sets), **Spotify Metadata-Bridge** (Track-/Album-/Playlist-Auflösung), **YouTube-Playlist- & SoundCloud-Set-Import** (`POST /api/v1/playlist/resolve`, 1-Klick komplett in den Raum einreihen) sowie **40.000+ 24/7 Internetradio-Sender** über die freie **Radio-Browser API** (automatisch auf spielbare HTTPS MP3/AAC/HLS-Streams für PC, Quest & iOS gefiltert).
- **Karaoke 3-Line Stage Mode & LRCLIB:** Zeitgesteuerte Songtexte werden automatisch über **LRCLIB** geladen und in einem 3-zeiligen Karaoke-Bühnenmodus (vorherige / aktive / nächste Zeile) unter der Leinwand synchronisiert.
- **Opt-in Karaoke Vocal-Reduction (NS8 `ffmpeg`):** Standardmäßig deaktiviert (`enableVocalReduction: false`) und über denselben `maxConcurrentTranscodes`-Semaphore CPU-begrenzt — reduziert per Center-Channel-Filter Gesang bei normalen Audio-Tracks (mit Fail-Open auf den Original-Stream).

### Unbegrenzter Community-Katalog, 4-Layer-Limiter & Dead-Link-Checker
- **Unbegrenzter Community-Katalog mit 4-stufigem Schutz:** Geschützt durch mehrstufige Sicherheits-Limiter (Rate-Limits, Payload-/Eintrag-Validierung, kanonische URL-Deduplizierung und strikte Anti-SSRF-Prüfung).
- **Community-Play-Charts & Persönliche Favoriten:** Sortierung im Web-Portal nach **Neueste** oder **Top Charts** (`?sort=popular` per `playCount`), ergänzt durch 100 % lokale Browser-**Favoriten & Verlauf** (`localStorage`).
- **Dead-Link-Checker & 1-Klick-Bereinigung:** Im NS8-Cockpit prüft der SSRF-sichere Scanner Community-Links (leichtes YouTube-oEmbed + `HEAD`-Check), markiert tote Einträge (`OK`/`Tot`) und entfernt sie per 1 Klick.

### Video-Qualität, Branding, Toast & Visuelle In-World-Features
- **Twitch / AVPro Auto-Aspect Fit:** Automatische, verzerrungsfreie Bildanpassung für 16:9, 21:9, 4:3 und Hochformat ohne abgeschnittene Ränder.
- **Austauschbares Idle-Event-Branding ohne Welt-Reupload:** Club- oder Event-Poster (PNG/JPG bis 2 MB, serverseitig sicher auf max. `1920×1080` JPEG re-encodiert) direkt im NS8-Cockpit hochladen — alle verbundenen VRChat-Screens zeigen das Branding im Leerlauf über `/api/v1/branding/idle.jpg` automatisch an.
- **In-World „Now Playing / Up Next“-Toast:** Dezentes 5-Sekunden-Banner am oberen Leinwandrand bei Trackwechsel (`0` GPU-Kosten wenn ausgeblendet).
- **Visuals, Komfort & Moderation:** Cover-Art-Card + **5 GPU-Visualizer** (`Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`), **AudioLink-Integration**, **100 % GPU-Ambilight** (`Off`/`Subtle`/`Vivid`), **3D-Kino (SBS/OU)** & per-Player-Komfortregler, synchronisierte SRT/VTT-Untertitel, YouTube-Kapitel + opt-in SponsorBlock, **2.048-Slot-In-World-Suche** mit **Serien → Staffeln → Episoden**-Gruppierung, Fair-Queue, Vote-to-Skip, Approval-Queue (`LOCK_APPROVAL`) sowie **3 fertige Creator-Prefabs** (`VRVideo_ModernGlass`, `VRVideo_CinemaConsole`, `VRVideo_ClubDJDeck`).

### Quest / iOS Smart-Transcode, 5-Sprachen-Portal & Privacy-Safe Analytics
- **Quest / iOS Smart-Transcode & Jellyfin Audio-Fix:**
  - *Stufe 1 (0 % NS8-CPU):* Jellyfin-Quellen schalten bei inkompatiblen Codecs (`HEVC`/`MKV`/`AC3`/`DTS`) oder gewählter Audiosprache (`preferredAudioLang`: `auto`/`deu`/`eng`) automatisch auf natives Jellyfin-HLS um; Jellyfin FLAC/Lossless-Audio wird für VRChat AVPro sauber nach 320 kbps MP3 transkodiert.
  - *Stufe 2 (Opt-in im NS8-Cockpit):* `enableMobileTranscode` (Standard aus, `maxConcurrentTranscodes` 1–4, 500 MB `/tmp`-LRU) transkodiert inkompatible Fremd-Streams für Quest/iOS nach 720p H.264/AAC HLS; bereits kompatible MP4s bleiben **0-%-CPU-Passthrough**.
- **5-Sprachen Dark-Studio Web-Portal (`/` & `/remote/{room}`):** Mobile-first in **Deutsch, Englisch, Japanisch, Französisch und Spanisch** (`DE, EN, JA, FR, ES`), 0 `innerHTML`, 0 externe CDNs.
- **Datenschutzfreundliche Cockpit-Analytics:** Aggregierte Tages- und 7-Tage-Statistiken im NS8-Cockpit (Streams, Cache-Hit-Rate %, Quellen-Verteilung, `yt-dlp`-Fehlerquote) mit **0 IP-Speicherung, 0 Nutzernamen und 0 URL-Logs**.

> **VRChat-Hinweis:** Für selbst gehostete NS8-Domains muss im VRChat-Client „Allow Untrusted URLs“ aktiviert sein. Direkte YouTube-/Twitch-Links funktionieren im serverlosen Direktmodus auch ohne diese Einstellung.

---

## Showcase-Welt (`test-world/`)

Das fertige Unity-`2022.3.22f1`-Projekt in [`test-world/`](test-world/README.md) demonstriert alle `v1.9.0`-Funktionen zum direkten Testen oder Hochladen in VRChat:
- Architektonisches Multi-Screen-Kino mit Hauptleinwand, synchronisierter Seitenwand, AudioLink-Säulen, **100 % GPU-Ambilight**, **Now-Playing/Up-Next-Toast** und **Karaoke-/Untertitel-Leiste**.
- Interaktive **Creator Inputs & Outputs Lab Pods** sowie alle **3 Creator-Prefabs** (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`).
- 4-Tab-Control-Deck mit QR-Web-Remote (512 Räume + In-World PIN), 2.048-Slot-In-World-Suche (A–Z & Serien/Staffeln) und englischen Dokumentations-Tafeln.

---

## Installation & Schnellstart

### 1. VRChat-Plugin über VCC installieren (1-Klick)

1. Öffne die gehostete Listing-Seite **[https://generablack.github.io/VR-Video/](https://generablack.github.io/VR-Video/)** und klicke auf **Add to VRChat Creator Companion (VCC)** (oder nutze direkt `vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json`).
2. Füge im VCC unter **Manage Project** das Paket **`VR-Video Player`** (`com.vrvideo.player`) zu deinem VRChat-Worlds-Projekt hinzu.
3. Öffne in Unity `Tools → VR-Video → Player Setup & NS8 Baker`, platziere eines der 3 Prefabs und backe optional deine NS8-Relay-URL einmalig ein.

### 2. NethServer 8 Modul installieren (NethForge oder CLI)

**Empfohlen über die BLS-ISP NethForge (Software Center):**
- Repository-URL im NS8 Software Center hinterlegen:
  ```text
  https://raw.githubusercontent.com/BLS-ISP/ns8-nethforge/repomd/ns8/updates/
  ```
- **VR-Video** direkt im NS8 Software Center installieren oder auf **`1.9.0`** aktualisieren.

**Oder direkt per NS8-CLI:**
```bash
# Neuinstallation auf Node 1:
add-module ghcr.io/generablack/vrvideo:1.9.0 1

# Update einer bestehenden Instanz (ohne VRChat-Welt-Reupload!):
api-cli run update-module --data '{"module_url":"ghcr.io/generablack/vrvideo:1.9.0","instances":["vrvideo1"]}'
```

**Oder lokal aus den Quellen bauen (`ns8-vrvideo/`):**
```bash
cd ns8-vrvideo
IMAGETAG=1.9.0 REPO_PREFIX=ghcr.io/<eure-org> ./build-images.sh
add-module ghcr.io/<eure-org>/vrvideo:1.9.0 1
```
Anschließend im **NS8-Cockpit** Hostname (FQDN), Let's Encrypt, `yt-dlp`-Auto-Update, Playlists/Server-Listen, Radio-Verzeichnis, Idle-Event-Branding sowie optional Untertitel, SponsorBlock, Audiosprache, Mobile-Transcode oder Karaoke Vocal-Reduction konfigurieren. Weitere Details stehen in [`ns8-vrvideo/README.md`](ns8-vrvideo/README.md).

### 3. Tests & lokalen VPM-Build ausführen

```powershell
# Python: Protokollvertrag + NS8-Backend + NS8-Modulregeln + VPM-Packaging
$env:PYTHONPATH = "ns8-vrvideo/backend;ns8-vrvideo/backend/tests"
.\.venv\Scripts\python.exe -m pytest protocol/tests ns8-vrvideo/backend/tests tests/test_vpm_packaging.py -v

# .NET: UdonSharp-Kernlogik, Event-Sync, Now-Playing-Toast, Fair-Queue, Vote-Skip, Shader- & UdonSharp-Guards
dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj

# NS8 Cockpit Vue UI Build
Push-Location ns8-vrvideo\ui; npm run build; Pop-Location

# VPM-Paket + Multi-Version index.json + Dark-Studio index.html lokal bauen
.\.venv\Scripts\python.exe scripts/build_vpm_repo.py `
  --repo-url https://generablack.github.io/VR-Video `
  --existing-index https://generablack.github.io/VR-Video/index.json
```
Ausgabe unter `dist/vpm/` (`index.html`, `index.json` + `com.vrvideo.player-1.9.0.zip`).
