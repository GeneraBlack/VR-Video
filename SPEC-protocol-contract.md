# Spec: `protocol-contract`

## Objective
Define the immutable, backward-compatible `v1` HTTP/JSON contract between the VRChat UdonSharp player (`vrc-player-core`) and the NethServer 8 media relay (`ns8-media-relay`). This contract is the foundation that enables updating YouTube extractors, playlists, stream codecs, and remote player tuning exclusively on NethServer 8 without ever requiring VRChat world creators to re-upload their worlds.

## Tech Stack
- JSON Schema Draft 2020-12 (`protocol/v1/schemas/*.schema.json`)
- Python 3.11+ with `pytest` and `jsonschema` for automated contract & backward-compatibility verification

## Commands
- Validate contract & fixtures: `.venv\Scripts\python -m pytest protocol/tests -v`

## Project Structure
- `protocol/v1/schemas/config.schema.json` — Remote player configuration payload (`GET /api/v1/config.json`)
- `protocol/v1/schemas/catalog.schema.json` — Server-managed playlists, live channels & slot mappings (`GET /api/v1/catalog.json`)
- `protocol/v1/schemas/error.schema.json` — Standard API error envelope
- `protocol/v1/COMPATIBILITY.md` — URL routing contract, VRChat `VRCUrl` constraints, and additive-only evolution rules
- `protocol/v1/fixtures/` — Minimal v1, full v1, forward-compatible (unknown extra fields), and invalid test payloads
- `protocol/tests/test_contract.py` — Automated schema & compatibility assertions

## URL Contract (`v1`)
1. `GET /api/v1/config.json` — Remote configuration (loaded via `VRCStringDownloader`)
2. `GET /api/v1/catalog.json` — Playlists & slot-to-media index (loaded via `VRCStringDownloader`)
3. `GET /api/v1/m/{platform}/{slot}` — Media stream/redirect for pre-baked slot `0..255` where `platform ∈ {pc, android, ios}`
4. `GET /api/v1/r` and `GET /api/v1/r/{platform}?u=<encoded-url>` — On-demand stream relay for ad-hoc URLs pasted in-world
5. `GET /api/v1/health` — Liveness & extractor version status

## Code Style
- JSON field names use `camelCase`
- Enum string values use lowercase identifiers (`"avpro"`, `"unity"`, `"auto"`, `"video"`, `"audio"`, `"live"`, `"playlist"`, `"radio"`) except error codes which use `UPPER_SNAKE_CASE` (`"SLOT_NOT_FOUND"`, `"EXTRACTION_FAILED"`, `"INVALID_URL"`, `"UNSUPPORTED_PLATFORM"`, `"RATE_LIMITED"`)
- All public schemas set `additionalProperties: true` on objects so older Udon clients tolerate future additive NS8 fields

## Testing Strategy
- Positive validation of minimal and full `config.json`, `catalog.json`, and `error` fixtures
- Forward-compatibility tests proving unknown additive fields pass validation
- Negative validation proving broken types, invalid platforms, out-of-range slots (`<0` or `>255`), or wrong `protocolVersion` fail cleanly

## Boundaries
- Always: Keep `v1` additive-only; validate all fixtures via `pytest` after any schema edit
- Ask first: Introducing `v2` or changing any pre-baked URL path format
- Never: Remove/rename existing `v1` fields, change field types, or require dynamic runtime `VRCUrl` construction in Udon

## Success Criteria
- All three JSON schemas (`config`, `catalog`, `error`) parse cleanly under Draft 2020-12
- Compatibility doc explicitly defines every URL path, HTTP status code, and backward-compatibility rule
- `pytest protocol/tests -v` passes 100% with positive, forward-compat, and negative test cases
