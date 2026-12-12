# VR-Video — Update-Stable VRChat World Player + NethServer 8 Media Relay

Ein wiederverwendbares **VRChat-World-Plugin (VCC/VPM)** für synchronisierte Video- und Audio-Wiedergabe auf **PC, Meta Quest/Android und iOS** — inklusive **AudioLink**-Anbindung, **automatischem Audio-only-Screen-Visualizer** (MP3/OGG/WAV/FLAC/Radio direkt auf den Player-Flächen) sowie einem optionalen **NethServer-8-Modul**, über das YouTube-/Playlist-/Stream-Updates zentral ausgerollt werden, **ohne dass World-Creator ihre Welten neu hochladen müssen**.

## Architektur auf einen Blick

| Komponente | Pfad | Aufgabe |
|---|---|---|
| **Protocol Contract (`v1`)** | `protocol/v1/` | Fest versionierter, additiv-kompatibler Vertrag (`config.json`, `catalog.json`, Plattform-Slots `/api/v1/m/{pc\|android\|ios}/{0..255}`, Relay `/api/v1/r`) |
| **VRChat VPM Plugin** | `packages/com.vrvideo.player/` | Update-stabiler UdonSharp-Kern, Dual-Backend (AVPro + UnityVideo), Late-Joiner-Sync, Queue, Lock, Multi-Screen, AudioLink-Bridge, VR-Stereo-Screen-Visualizer & Unity-Editor-Tools |
| **NethServer 8 Modul** | `ns8-vrvideo/` | Rootless-Podman-Modul mit FastAPI + `yt-dlp`-Auto-Updater + `ffmpeg`, SSRF-Schutz, Singleflight-Caching, Playlist-Slot-Stabilisierung, NS8-Backup/Restore & Cockpit-UI |
| **VPM Repo Builder** | `scripts/build_vpm_repo.py` | Erzeugt VCC-kompatibles `.zip` + `index.json` mit SHA-256 |

## Wie Updates ohne Welt-Reupload funktionieren

1. Im Unity-Editor backt der Creator einmalig den NS8-Host ein (`Tools → VR-Video → Player Setup & NS8 Baker`).
2. Dabei werden `config.json`, `catalog.json` und je 256 feste `VRCUrl`-Slots für **PC**, **Android/Quest** und **iOS** ins Prefab gebacken (`#if UNITY_ANDROID` / `#if UNITY_IOS` wählen zur Build-Zeit den plattformspezifischen Pool).
3. Im Spiel synchronisiert der Player nur die **Slot-Nummer** (`_syncedSlotIndex`) — jeder Spieler (PC, Quest, iOS) lädt automatisch den für seine Plattform optimierten Stream vom NS8-Relay.
4. Wenn YouTube Änderungen ausrollt, aktualisiert das NS8-Modul **`yt-dlp`** automatisch (oder per Klick im NS8-Cockpit) — bestehende Welten laufen sofort weiter, **ohne Unity-Reupload**.
5. Ohne konfigurierten oder erreichbaren NS8-Server fällt der Player nahtlos auf direkten In-World-Betrieb (Direkt-URLs + im Editor importierte Playlists) zurück.

> **VRChat-Hinweis:** Für selbst gehostete NS8-Domains muss im VRChat-Client „Allow Untrusted URLs“ aktiviert sein. Direkte YouTube-/Twitch-Links funktionieren im serverlosen Direktmodus auch ohne diese Einstellung.

## Schnellstart

### 1. Tests ausführen
```powershell
# Python: Protokollvertrag + NS8-Backend + NS8-Modulregeln + VPM-Packaging
$env:PYTHONPATH = "f:\Projekte\vr-video;f:\Projekte\vr-video\ns8-vrvideo\backend"
.\.venv\Scripts\python -m pytest protocol/tests ns8-vrvideo/backend/tests tests/test_vpm_packaging.py -v

# .NET: UdonSharp-Kernlogik, Spektrum-Mathematik, Shader- & UdonSharp-Lint-Prüfungen
dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj
```

### 2. VPM-Paket für VCC bauen
```powershell
.\.venv\Scripts\python scripts/build_vpm_repo.py --repo-url https://media.example.com/vpm
```
Ausgabe unter `dist/vpm/` (`index.json` + `com.vrvideo.player-1.0.0.zip`).

### 3. NethServer-8-Modul bauen & installieren
```bash
cd ns8-vrvideo
IMAGETAG=1.0.0 REPO_PREFIX=ghcr.io/<eure-org> ./build-images.sh
# Auf dem NS8-Cluster:
add-module ghcr.io/<eure-org>/vrvideo:1.0.0 1
```
Anschließend im **NS8-Cockpit** Hostname (FQDN), Let's Encrypt, Auto-Update-Intervall für `yt-dlp` und eure YouTube-/Stream-Playlists konfigurieren.
