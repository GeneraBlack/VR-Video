# Spec: `ns8-media-relay`

## Objective
Provide a lightweight, self-hostable NethServer 8 (NS8) rootless container module (`vrvideo`) that implements the `v1` protocol contract so YouTube extractors (`yt-dlp`), dynamic YouTube playlists, cross-platform stream resolution (`pc`, `android`, `ios`), and remote player tuning can be updated exclusively on NS8 without VRChat world creators ever re-uploading their worlds.

## Tech Stack
- Backend service: Python 3.12+, FastAPI, Uvicorn, Pydantic v2, `httpx`, `yt-dlp` (with runtime auto-update), `ffmpeg` (optional remux/transcode fallback)
- Container & NS8 runtime: Rootless Podman container behind Traefik (`127.0.0.1:${TCP_PORT}`), systemd user units, NS8 agent actions (`imageroot/`), Restic backup/restore
- Admin UI: NethServer 8 Cockpit Vue 2 + Carbon Design System (`@nethserver/ns8-ui-lib`)

## Commands
- Run backend + contract tests: `.venv\Scripts\python -m pytest ns8-vrvideo/backend/tests -v`
- Syntax-check all NS8 imageroot Python actions: `.venv\Scripts\python -m py_compile ns8-vrvideo/imageroot/actions/...`
- Build container image (when Docker/Podman daemon available): `docker build -t vrvideo-backend:test ns8-vrvideo/backend`

## Project Structure
- `ns8-vrvideo/backend/app/` — FastAPI application (`main.py`, `models.py`, `security.py`, `resolver.py`, `catalog.py`, `updater.py`, `store.py`)
- `ns8-vrvideo/backend/tests/` — Unit & integration tests (`pytest` + `TestClient` + JSON Schema verification against `protocol/v1/schemas/`)
- `ns8-vrvideo/backend/Containerfile` — Backend runtime container (Python + `ffmpeg` + `yt-dlp` + writable auto-update dir)
- `ns8-vrvideo/Dockerfile` — NS8 module image (`scratch` with `/imageroot` & `/ui` + `org.nethserver.*` labels + LF strip & `chmod +x`)
- `ns8-vrvideo/build-images.sh` — Standard NS8 build script for module & backend images
- `ns8-vrvideo/imageroot/` — NS8 actions, systemd user units, update hooks, backup/restore/clone scripts
- `ns8-vrvideo/ui/` — NS8 Cockpit Vue/Carbon management UI (`en` + `de` i18n)

## Code Style
- Strict type annotations on all Python functions
- Single-responsibility modules; validate all untrusted URLs at boundaries (SSRF guard)
- Singleflight async locks per `(source_url, platform)` to deduplicate simultaneous VRChat instance joins
- Consistent error envelope matching `protocol/v1/schemas/error.schema.json`

## Testing Strategy
- Unit tests: SSRF validator (blocking private/loopback/link-local/non-HTTP), media type detection, platform `yt-dlp` format selector, slot allocator stability across refreshes, auto-updater command handling
- Integration tests: Full FastAPI `TestClient` tests for `/api/v1/health`, `/api/v1/config.json`, `/api/v1/catalog.json`, `/api/v1/m/{platform}/{slot}` (redirect, proxy mode, invalid platform, unassigned slot), `/api/v1/r/{platform}` (relay, SSRF block, disabled relay), plus live validation of responses against `protocol/v1/schemas/*.schema.json`
- Static verification: NS8 imageroot script syntax, LF line endings, and audit against all `nethserver8-module` checklist rules

## Boundaries
- Always: Keep public Traefik endpoints strictly read-only; enforce SSRF protection on every external URL; follow every rule in `nethserver8-module` (`agent.dump_env()`, no custom `get-status`, `--pull=missing`, `127.0.0.1:${TCP_PORT}`, LF endings)
- Ask first: Adding databases, authentication systems, or breaking `v1` routes
- Never: Expose write/admin endpoints unauthenticated on the public route; allow SSRF to loopback/RFC1918/link-local; override NS8 core `get-status`

## Success Criteria
- All FastAPI endpoints conform 100% to `protocol/v1/schemas/*.schema.json`
- Simultaneous requests to the same slot deduplicate upstream extraction via TTL cache + singleflight lock
- `yt-dlp` auto-updater supports scheduled & manual updates to a persistent writable directory with graceful fallback
- All NS8 `imageroot/` scripts compile cleanly with LF line endings and satisfy every NS8 architectural rule
- Full `pytest` suite passes with zero skipped tests
