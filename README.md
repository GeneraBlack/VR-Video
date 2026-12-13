# VR-Video — Update-Stable VRChat World Player + NethServer 8 Media Relay (`v1.6.0`)

Ein wiederverwendbares **VRChat-World-Plugin (VCC/VPM)** für synchronisierte Video- und Audio-Wiedergabe auf **PC, Meta Quest/Android und iOS** — inklusive **Cover-Art & 5 GPU-Visualizer-Themes**, **100 % GPU-Ambilight**, **3D-Kino- & Komfort-Modi**, **QR-Smartphone-Remote mit Live-Suche**, **Untertiteln (SRT/VTT)**, **Kapiteln/SponsorBlock**, **Fair-Queue / Vote-to-Skip / Approval-Moderation**, **3 fertigen Creator-Prefabs** sowie einem optionalen **NethServer-8-Modul**, über das YouTube-/Playlist-/Stream-Updates zentral ausgerollt werden, **ohne dass World-Creator ihre Welten neu hochladen müssen**.

## Architektur auf einen Blick

| Komponente | Pfad | Aufgabe |
|---|---|---|
| **Protocol Contract (`v1`)** | `protocol/v1/` | Fest versionierter, strikt additiv-kompatibler Vertrag (`config.json`, `catalog.json`, `server-lists`, `rooms/{0..15}/state.json`, `subs/*.json`, Plattform-Slots `/api/v1/m/`, `/api/v1/s/`, `/api/v1/rooms/`, Relay `/api/v1/r`) |
| **VRChat VPM Plugin** | `packages/com.vrvideo.player/` | Update-stabiler UdonSharp-Kern, Dual-Backend (AVPro + UnityVideo), zentrale 5,2s-Download-Scheduler, 4-Tab-Control-Deck, Cover-Art + 5 GPU-Visualizer, GPU-Ambilight, 3D SBS/OU, Untertitel-Overlay, Fair-Queue/Vote-Skip/Approval & 3 fertige Creator-Prefabs (`ModernGlass`, `CinemaConsole`, `ClubDJDeck`) |
| **NethServer 8 Modul** | `ns8-vrvideo/` | Rootless-Podman-Modul mit FastAPI + `yt-dlp`-Auto-Updater + `ffmpeg` + `segno` QR-Generator, SSRF-Schutz, Thumbnail-/Untertitel-Proxy, Live-Suche (Jellyfin/Kataloge/YouTube), 16 isolierte Web-Remote-Räume, Quest/iOS Smart-Transcode (Jellyfin natives HLS + opt-in `ffmpeg`), öffentliches 3-Tab-Web-Portal (`/`, `/remote/{room}`), NS8-Backup/Restore & Cockpit-UI |
| **Showcase-Welt** | `test-world/` | Fertige Unity-`2022.3.22f1`-VRChat-Demo-Welt mit Multi-Screen-Kino, GPU-Ambilight, Untertitel-Leiste, 4-Tab-Control-Deck mit QR-Remote & englischen Infotafeln |
| **VPM Repo Builder** | `scripts/build_vpm_repo.py` | Erzeugt VCC-kompatibles `.zip` + `index.json` mit SHA-256 |

## Kernfunktionen (`v1.6.0`)

- **Zero-Reupload-Updates (Protocol `v1`):** Einmalig im Unity-Editor gebackene NS8-Endpoints (`Tools → VR-Video → Player Setup & NS8 Baker`) bleiben über alle `yt-dlp`- & Backend-Updates hinweg stabil. Bestehende `v1.0`–`v1.2`-Welten laufen ohne Re-Upload weiter; ohne NS8-Server arbeitet der Player nahtlos im Direct-First-Modus.
- **QR-Web-Remote & Live-Suche (NS8 Portal `/` & `/remote/{room}`):** Besucher scannen im Tab **Display & Remote** den QR-Code für einen der 16 isolierten Räume (`Room 01`–`Room 16`, optional mit 4-stelliger PIN), durchsuchen am Smartphone unbegrenzte Jellyfin-Bibliotheken, Kataloge und YouTube (`GET /api/v1/search`) und senden Treffer per 1-Klick direkt in die laufende VRChat-Instanz oder den globalen Community-Katalog.
- **Quest / iOS Smart-Transcode & Audiospuren (NS8 Cockpit):**
  - *Stufe 1 (0 % NS8-CPU):* Jellyfin-Quellen schalten bei inkompatiblen Codecs (`HEVC`/`MKV`/`AC3`/`DTS`) oder gewählter Audiosprache (`preferredAudioLang`: `auto`/`deu`/`eng`) automatisch auf Jellyfins natives HLS-Transcoding um.
  - *Stufe 2 (Opt-in im NS8-Cockpit):* `enableMobileTranscode` (Standard aus, begrenzt über `maxConcurrentTranscodes` 1–4 und 500 MB `/tmp`-LRU) transkodiert inkompatible Fremd-Streams für Quest/iOS nach 720p H.264/AAC HLS; bereits kompatible H.264/AAC-MP4s bleiben **0 %-CPU-Passthrough**.
- **Visuelle & Social-Upgrades:** Cover-Art-Card + 5 GPU-Visualizer (`Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`), 100 % GPU-Ambilight (`Off`/`Subtle`/`Vivid`), 3D SBS/Over-Under & Aspect/Brightness/Gamma/Spatial-Audio pro Spieler, synchronisierte SRT/VTT-Untertitel, YouTube-Kapitel + opt-in SponsorBlock sowie Fair-Queue, Vote-to-Skip und Approval-Queue (`LOCK_APPROVAL`).

> **VRChat-Hinweis:** Für selbst gehostete NS8-Domains muss im VRChat-Client „Allow Untrusted URLs“ aktiviert sein. Direkte YouTube-/Twitch-Links funktionieren im serverlosen Direktmodus auch ohne diese Einstellung.

## Schnellstart

### 1. Tests ausführen
```powershell
# Python: Protokollvertrag + NS8-Backend + NS8-Modulregeln + VPM-Packaging
$env:PYTHONPATH = "ns8-vrvideo/backend"
.\.venv\Scripts\python.exe -m pytest protocol/tests ns8-vrvideo/backend/tests tests/test_vpm_packaging.py -v

# .NET: UdonSharp-Kernlogik, Fair-Queue, Vote-Skip, Untertitel-Sync, Shader- & UdonSharp-Guards
dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj

# NS8 Cockpit UI Build
Push-Location ns8-vrvideo\ui; npm run build; Pop-Location
```

### 2. VPM-Paket für VCC bauen
```powershell
.\.venv\Scripts\python.exe scripts/build_vpm_repo.py --repo-url https://media.example.com/vpm
```
Ausgabe unter `dist/vpm/` (`index.json` + `com.vrvideo.player-1.6.0.zip`).

### 3. NethServer-8-Modul bauen & installieren
```bash
cd ns8-vrvideo
IMAGETAG=1.6.0 REPO_PREFIX=ghcr.io/<eure-org> ./build-images.sh
# Auf dem NS8-Cluster:
add-module ghcr.io/<eure-org>/vrvideo:1.6.0 1
```
Anschließend im **NS8-Cockpit** Hostname (FQDN), Let's Encrypt, `yt-dlp`-Auto-Update, Playlists/Server-Listen sowie optional Untertitel, SponsorBlock, Audiosprache, Mobile-Transcode (Opt-in), Live-Suche und Web-Remote-Räume konfigurieren.
