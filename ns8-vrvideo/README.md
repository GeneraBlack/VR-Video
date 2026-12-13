# `ns8-vrvideo` — NethServer 8 Media Relay Modul

Rootless-Podman-Modul für **NethServer 8 (NS8)**, das den update-stabilen `v1`-Protokollvertrag für das VRChat-Plugin (`com.vrvideo.player`) bereitstellt.

## Enthaltene Komponenten
- **Backend (`backend/`)**: FastAPI + `yt-dlp` (mit automatischem Runtime-Update in `/data/ytdlp`) + `ffmpeg`, Anti-SSRF-Guard, Singleflight-Deduplizierung, LRU-Cache, persistente Slot-Stabilität (`0..255`).
- **NS8 `imageroot/`**:
  - `actions/create-module`, `configure-module` (inkl. `01hostname-validation` & `validate-input.json`), `get-configuration`, `update-ytdlp`, `restore-module`, `clone-module`, `destroy-module`
  - `systemd/user/vrvideo.service` (gebunden an `127.0.0.1:${TCP_PORT}:8080`, `--pull=missing`)
  - `update-module.d/20pull_images` + `30restart` (zieht neue Images & startet `vrvideo.service` automatisch neu)
  - Restic Backup-Include (`etc/state-include.conf`, `bin/module-dump-state`, `bin/module-cleanup-state`)
- **Cockpit-UI (`ui/`)**: Vue 2 + `@nethserver/ns8-ui-lib@2.2.2` + `@carbon/vue` (`en` + `de`), gebaut und geprüft via `npm run build` (`ui/dist/`).

---

## Option A: Direkt auf NethServer 8 über GHCR installieren (empfohlen)

1. Repository auf GitHub pushen — der Workflow [build-ns8-module.yml](../.github/workflows/build-ns8-module.yml) testet alles, baut die Cockpit-UI und pusht automatisch `ghcr.io/<euer-user>/vrvideo-app:latest` und `ghcr.io/<euer-user>/vrvideo:latest`.
2. Auf dem NethServer-8-Cluster installieren:
   ```bash
   add-module ghcr.io/<euer-user>/vrvideo:latest 1
   ```
3. Im **NS8-Cockpit** unter **Apps → VR-Video → Einstellungen**:
   - **Hostname (FQDN)** (z. B. `media.euredomain.de`), **Let's Encrypt** und **HTTPS erzwingen** aktivieren.
   - Eure YouTube-Playlists / Radio- / Live-Streams im JSON-Feld eintragen und speichern.
4. In Unity (einmalig pro Welt): `Tools → VR-Video → Player Setup & NS8 Baker` → eure NS8-URL (`https://media.euredomain.de`) eintragen → **Bake NS8 v1 Endpoints & Platform Slots**.

## Option B: Direkt auf dem NethServer-8-Node bauen

```bash
cd ns8-vrvideo
REPO_PREFIX=ghcr.io/<euer-user> IMAGETAG=1.0.0 ./build-images.sh
podman push ghcr.io/<euer-user>/vrvideo-app:1.0.0
podman push ghcr.io/<euer-user>/vrvideo:1.0.0
add-module ghcr.io/<euer-user>/vrvideo:1.0.0 1
```

## Updates ohne VRChat-Welt-Reupload

- **`yt-dlp`-Extraktoren:** Aktualisieren sich automatisch im konfigurierten Intervall (Standard: 12 h) oder sofort per Klick auf **„yt-dlp jetzt aktualisieren“** im NS8-Cockpit (oder CLI: `api-cli run module/vrvideo1/update-ytdlp`).
- **Playlists / Notice / Stream-Profile:** Im NS8-Cockpit ändern & speichern — laufende VRChat-Welten laden den neuen Katalog automatisch nach.
- **Komplettes Modul-Update:**
  ```bash
  api-cli run update-module --data '{"module_url":"ghcr.io/<euer-user>/vrvideo:latest","instances":["vrvideo1"]}'
  ```

## Option C: Lokal testen (Windows / Linux ohne NS8)

```powershell
# Direkt mit Python (ohne Docker):
$env:VRVIDEO_DATA_DIR = "f:\Projekte\vr-video\ns8-vrvideo\sample-data"
$env:VRVIDEO_YTDLP_DIR = "$env:TEMP\vrvideo-ytdlp"
$env:PYTHONPATH = "f:\Projekte\vr-video\ns8-vrvideo\backend"
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8080

# Oder mit Docker / Podman Compose:
docker compose -f ns8-vrvideo/docker-compose.local.yml up --build
```
Danach erreichbar unter `http://127.0.0.1:8080/api/v1/health`, `/api/v1/config.json` und `/api/v1/catalog.json`.
