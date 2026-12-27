# VR-Video API v2 — Real-Time Stream Specification

> **Status:** **Protocol v2 (Frozen)** — Strictly additive alongside [Protocol v1 (`WORLD_CREATOR_API_V1.md`)](WORLD_CREATOR_API_V1.md).
> **Backwards Compatibility:** Every `/api/v1/*` endpoint remains 100% unchanged and supported. All media playback (`/api/v1/m/*`, `/api/v1/s/*`, `/api/v1/dyn/*`, `/api/v1/hls/*`), Web-Remote REST mutations, SSE streams, QR codes, and branding textures continue to operate on v1 with zero interference.

---

## 1. Why API v2?

VRChat enforces independent **1 request / 5.0 seconds** rate limits on `VRCStringDownloader` and `VRCImageDownloader` per client. API v2 combines four techniques to deliver **sub-100 ms Web-Remote → World reaction times** even during rapid burst clicks:

1. **Dual-Bucket Owner Streaming (`a.json` + `a.png`):** The Room Owner staggers its `VRCStringDownloader` (`a.json`) and `VRCImageDownloader` (`a.png`) buckets by ~2.55 s, keeping up to **2 armed long-poll channels** open per solo player.
2. **Multi-Player Burst Relay (`b.json` + `b.png`):** When 2+ players are in the instance, one deterministically elected Buddy player arms `b.json` + `b.png` (+1.275 s / +3.825 s offset) and relays burst updates to the Room Owner via an isolated `[UdonSynced]` child behaviour (never touching `VRVideoPlayerCore` ownership).
3. **FIFO Priority Waiter Pool (`V2RoomStreamHub`):** On any room mutation, the server wakes **only ONE** armed channel in strict priority order:
   `a.json -> a.png -> b.json -> b.png`
   leaving the remaining armed channels open for immediate back-to-back burst clicks (up to 4 instant clicks within a single 5-second window).
4. **Compact VRChat-Only JSON + Lossless 24-bit RGB PNG:** Strips browser-only fields (`recentPlayed`, `savedSetlists`, `brandingStudio`, `activePoll`, `cues`, `activeListeners`) and encodes binary state directly into raw bottom-up RGB pixels read back in-world with `VRCAsyncGPUReadback` (zero color-space distortion, zero GC churn).

---

## 2. Frozen API v2 Endpoints

### 2.1 Bootstrap (`VRCStringDownloader`)

| Endpoint | Method | Notes |
|---|---|---|
| `/api/v2/bootstrap.json` | `GET` | 1-shot bootstrap returning `protocolVersion: 2`, `v2StreamEnabled: true`, `v2LongPollSeconds`, plus `config`, `catalog`, and `serverListsIndex`. Supports `GZip` + `ETag` / `304 Not Modified`. |
| `/api/v2/profiles/{slug}/bootstrap.json` | `GET` | Multi-tenant World Profile variant applying profile notice, branding, and moderation overrides (`404` if unknown slug). |

```json
{
  "protocolVersion": 2,
  "v2StreamEnabled": true,
  "v2LongPollSeconds": 4.1,
  "config": { "...v1 RemoteConfigPayload..." },
  "catalog": { "...v1 CatalogPayload..." },
  "serverListsIndex": { "...v1 ServerListIndexPayload..." }
}
```

### 2.2 Real-Time Room Stream Channels (`room` = `0..511`)

| Endpoint | Role | Content-Type | Cache-Control |
|---|---|---|---|
| `/api/v2/rooms/{room}/a.json` | Owner String Long-Poll | `application/json` | `no-store` |
| `/api/v2/rooms/{room}/a.png` | Owner Lossless RGB PNG Long-Poll | `image/png` | `no-store` |
| `/api/v2/rooms/{room}/b.json` | Buddy Burst-Relay String Long-Poll | `application/json` | `no-store` |
| `/api/v2/rooms/{room}/b.png` | Buddy Burst-Relay Lossless RGB PNG Long-Poll | `image/png` | `no-store` |

**Query Parameters (all 4 routes):**
- `peek` (`bool`, default `false`): Always returns immediately (0 ms hold) with full compact state and never marks `worldConnected`. Browsers, monitoring tools, and bots **must** pass `?peek=true`.
- `wait` (`float`, optional `0.0..4.3`): Overrides server `ServerSettings.roomV2LongPollSeconds` (default `4.1`). Passing `wait=0` returns immediately with full compact state.

**Long-Poll & Coalescing Behavior:**
- **Instant 0 ms full state** on: `peek=true`, `wait=0`, first poll for the room, idle gap `> 12s`, state fingerprint change since last delivery, or global concurrency cap (`1024`).
- **Event wakeup:** Wakes **1** highest-priority armed waiter (`a.json -> a.png -> b.json -> b.png`), coalesces rapid writes for `40 ms`, and returns the latest full compact state.
- **Same-channel reconnect:** Wakes **only** the older waiter on the same channel slot (never sibling channels).
- **Idle timeout:** Returns a minimal heartbeat (`{"v":2,"hb":1,...}` on `.json`, or a `16×16` heartbeat PNG on `.png`).
- **SSE listener immunity:** Browser Web-Remote presence changes (`activeListeners`) never wake armed v2 streams.

---

## 3. Lossless 24-bit RGB PNG Packet Format (`VRV2`)

Used by `a.png` and `b.png` (`ns8-vrvideo/backend/app/v2_stream.py::encode_v2_data_png`):

- **PNG Encoding:** Truecolor RGB (`color_type = 2`, `bit_depth = 8`, filter `0`, non-interlaced). Contains **strictly** `IHDR`, `IDAT`, `IEND` — **NO** `gAMA`, `sRGB`, `iCCP`, or `cHRM` chunks so Unity never applies gamma/color conversion to raw data bytes.
- **Canvas Dimensions:**
  - `16 × 16` (`768` bytes): Heartbeat packet (`is_heartbeat = True`, `payload_len = 0`).
  - `64 × 64` (`12,288` bytes): Payload length `0 .. 12,276` bytes.
  - `128 × 128` (`49,152` bytes): Payload length `12,277 .. 49,140` bytes.
- **Unity Bottom-Up Pixel Order:** Linear pixel index `i` (`0 .. W*H - 1`, 3 bytes/pixel `R, G, B`) is written at PNG column `col = i % W` and PNG row `row = H - 1 - (i // W)`. When Unity reads the texture via `VRCAsyncGPUReadback.Request(tex, 0, TextureFormat.RGBA32, ...)`, `Color32[] buf` reads the packet linearly starting from `buf[0]`.

### 12-Byte Binary Header (Bytes `0..11`, Linear Pixels `0..3`)

| Offset | Size | Type | Field | Value / Notes |
|---|---|---|---|---|
| `0..3` | 4 B | ASCII | `magic` | `"VRV2"` (`0x56, 0x52, 0x56, 0x32`) |
| `4..5` | 2 B | `uint16 LE` | `payload_len` | UTF-8 JSON byte length (`0` for heartbeat, max `49140`) |
| `6` | 1 B | `uint8` | `flags` | Bit `0` (`0x01`) = `1` if heartbeat, `0` otherwise |
| `7` | 1 B | `uint8` | `header_ver` | `1` |
| `8..11` | 4 B | `uint32 LE` | `fnv1a32` | FNV-1a-32 of `payload_bytes` (offset `2166136261`, prime `16777619`; empty = `2166136261`) |
| `12..` | `payload_len` | UTF-8 | `payload` | Compact UTF-8 JSON bytes, zero-padded to `W * H * 3` |

---

## 4. Compact VRChat-Only JSON Schema

### 4.1 Heartbeat (`a.json` / `b.json` on Idle Timeout)

```json
{"v":2,"hb":1,"r":0,"rev":42,"t":1735300000.125}
```

### 4.2 Full Compact State

```json
{
  "v": 2,
  "r": 0,
  "rev": 42,
  "t": 1735300000.125,
  "pin": false,
  "wc": true,
  "lbl": "Main Stage",
  "ho": false,
  "es": false,
  "uv": true,
  "esa": 0.0,
  "mr": { "cfg": 1001, "cat": 12, "sl": 5, "mod": 3 },
  "mt": { "a": false, "m": "" },
  "br": {
    "m": "global", "v": "", "s": 0, "p": "", "l": "single",
    "vm": "default", "ca": "", "cb": "", "cs": "",
    "fx": 134217664, "ex": 0, "ds": 0, "tt": "", "tk": ""
  },
  "dp": {
    "s": 0, "p": "", "vis": "inherit", "ls": "inherit",
    "st": "inherit", "as": "inherit", "am": "inherit"
  },
  "md": {
    "s": 0, "p": "", "mm": "hash", "hs": "vrv_...",
    "sp": "inherit", "cb": "inherit", "pl": "inherit", "gc": "inherit",
    "st": [], "vp": [], "bl": [], "as": [],
    "bs": 0, "bt": "", "sh": false, "sr": ""
  },
  "rx": { "s": 0, "k": "" },
  "sh": {
    "s": 0, "f": 1.5, "li": 1.0, "ls": 1.0, "bpm": 0.0, "fm": 31,
    "bo": false, "cu": false, "sb": 1.0, "dk": false,
    "ct": "", "cuu": 0.0, "ns": -1, "mx": false
  },
  "tr": {
    "s": 0, "pa": false, "pos": 0.0, "at": 0.0, "ss": 0, "vol": -1.0, "p": ""
  },
  "q": [
    {
      "sl": 0, "ds": 17, "sq": 1, "ti": "Track Title", "mt": "video",
      "pb": "auto", "ht": true, "hs": false, "by": "Guest",
      "pn": true, "pt": "", "pi": 0, "sp": 1.0, "vr": false, "vo": 0
    }
  ]
}
```

---

## 5. Observability, Telemetry & Fallback Guarantees

- **Live Telemetry (`/api/v1/internal/telemetry`):** Exposes `v2Stream` (`active`, `total`, `wakeups`, `heartbeats`, `timeouts`, `avgWaitMs`, `maxConcurrent`, `activeRooms`). Long-poll wait duration is subtracted via `request.scope["_vrvideo_long_poll_wait_ms"]` so HTTP latency percentiles stay accurate.
- **Prometheus Metrics (`/metrics`):**
  - `vrvideo_v2_streams_active` (gauge)
  - `vrvideo_v2_wakeups_total` (counter)
  - `vrvideo_v2_heartbeats_total` (counter)
- **Client Graceful Fallback:** Worlds baked for API v2 automatically fall back to `/api/v1/rooms/{room}/state.json` if talking to an older v1 server (`404`), yield `a.png`/`b.png` whenever higher-priority QR / Branding / Cover textures are pending, and disable Channel B silently if GPU readback or FNV-1a-32 fails twice in a row.

For all v1 REST control endpoints, Atlas 2048 UV coordinates, packed bitfields, moderation hash rules, and UdonSharp creator callbacks, see [WORLD_CREATOR_API_V1.md](WORLD_CREATOR_API_V1.md).
