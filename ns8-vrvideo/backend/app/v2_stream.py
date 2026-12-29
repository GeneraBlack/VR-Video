"""VR-Video API v2 Real-Time Stream (Dual-Bucket JSON + Lossless RGB PNG + Multi-Player Burst Relay).

Wire Contract (Protocol v2 — Frozen):
- Compact VRChat-only JSON schema (zero browser bloat) with instant heartbeat (`hb:1`).
- Pure-Python lossless 24-bit RGB PNG packet encoder (`color_type=2`, `bit_depth=8`,
  ZERO `gAMA`/`sRGB`/`iCCP` color-space chunks) written in Unity bottom-up pixel order
  so `VRCAsyncGPUReadback` `Color32[]` reads bytes linearly from `buf[0]`.
- `V2RoomStreamHub`: per-room FIFO armed waiter pool across 4 independent channels
  (`a.json`, `a.png`, `b.json`, `b.png`). `notify_room()` wakes ONLY ONE waiter in
  priority order (`a.json -> a.png -> b.json -> b.png`) so remaining armed channels
  stay open for immediate burst clicks.
"""
from __future__ import annotations

import asyncio
import json
import math
import struct
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

V2_PROTOCOL_VERSION = 2

V2_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
V2_PNG_MAGIC = b"VRV2"
V2_PNG_HEADER_SIZE = 12
V2_PNG_HEADER_VERSION = 1
V2_PNG_FLAG_HEARTBEAT = 0x01

V2_PNG_DIM_HEARTBEAT = 16
V2_PNG_DIM_SMALL = 64
V2_PNG_DIM_LARGE = 128

V2_PNG_MAX_SMALL_PAYLOAD = V2_PNG_DIM_SMALL * V2_PNG_DIM_SMALL * 3 - V2_PNG_HEADER_SIZE  # 12276
V2_PNG_MAX_LARGE_PAYLOAD = V2_PNG_DIM_LARGE * V2_PNG_DIM_LARGE * 3 - V2_PNG_HEADER_SIZE  # 49140

FNV1A_32_OFFSET = 2166136261
FNV1A_32_PRIME = 16777619

MAX_CONCURRENT_V2_STREAMS = 1024
V2_RECENT_WINDOW_SECONDS = 12.0
V2_COALESCE_SECONDS = 0.04
V2_CHANNEL_PRIORITY: tuple[str, ...] = ("a.json", "a.png", "b.json", "b.png")
_VALID_V2_CHANNELS: frozenset[str] = frozenset(V2_CHANNEL_PRIORITY)
_FORBIDDEN_PNG_CHUNKS: frozenset[bytes] = frozenset({b"gAMA", b"sRGB", b"iCCP", b"cHRM"})

_DEFAULT_BRANDING_FX_PACKED = 134217664
_DEFAULT_FIXTURE_MASK = 31


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float = 0.0, *, ndigits: int | None = None) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(f):
        return default
    return round(f, ndigits) if ndigits is not None else f


def compute_fnv1a_32(data: bytes | bytearray | memoryview) -> int:
    """Compute unsigned 32-bit FNV-1a checksum (offset=2166136261, prime=16777619)."""
    h = FNV1A_32_OFFSET
    for b in data:
        h ^= b
        h = (h * FNV1A_32_PRIME) & 0xFFFFFFFF
    return h


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _encode_rgb_png_bottom_up(width: int, height: int, linear_rgb: bytes | bytearray) -> bytes:
    """Encode a 24-bit lossless RGB PNG (color_type=2, bit_depth=8, NO color chunks).

    Linear pixel index `i` (0..W*H-1) is placed at PNG `(col = i % W, row = H - 1 - (i // W))`
    so Unity's `VRCAsyncGPUReadback` `Color32[]` reads bytes linearly from `buf[0]`.
    """
    row_stride = width * 3
    expected_len = row_stride * height
    if len(linear_rgb) != expected_len:
        raise ValueError(f"Expected {expected_len} RGB bytes for {width}x{height}, got {len(linear_rgb)}")

    raw_scanlines = bytearray(height * (1 + row_stride))
    mv = memoryview(linear_rgb)
    pos = 0
    for png_row in range(height):
        unity_y = height - 1 - png_row
        src_off = unity_y * row_stride
        raw_scanlines[pos] = 0  # Filter type 0 (None)
        raw_scanlines[pos + 1 : pos + 1 + row_stride] = mv[src_off : src_off + row_stride]
        pos += 1 + row_stride

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw_scanlines), level=6)
    return (
        V2_PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _build_v2_png_bytes(payload_bytes: bytes, *, is_heartbeat: bool) -> bytes:
    if is_heartbeat:
        effective_payload = b""
        width = height = V2_PNG_DIM_HEARTBEAT
        flags = V2_PNG_FLAG_HEARTBEAT
    else:
        effective_payload = payload_bytes
        payload_len = len(effective_payload)
        if payload_len <= V2_PNG_MAX_SMALL_PAYLOAD:
            width = height = V2_PNG_DIM_SMALL
        elif payload_len <= V2_PNG_MAX_LARGE_PAYLOAD:
            width = height = V2_PNG_DIM_LARGE
        else:
            raise ValueError(
                f"API v2 PNG payload length {payload_len} exceeds maximum {V2_PNG_MAX_LARGE_PAYLOAD} bytes."
            )
        flags = 0

    payload_len = len(effective_payload)
    checksum = compute_fnv1a_32(effective_payload)
    header = struct.pack(
        "<4sHBBI",
        V2_PNG_MAGIC,
        payload_len,
        flags,
        V2_PNG_HEADER_VERSION,
        checksum,
    )

    linear = bytearray(width * height * 3)
    linear[0:V2_PNG_HEADER_SIZE] = header
    if payload_len > 0:
        linear[V2_PNG_HEADER_SIZE : V2_PNG_HEADER_SIZE + payload_len] = effective_payload

    return _encode_rgb_png_bottom_up(width, height, linear)


_HEARTBEAT_PNG_BYTES: bytes = _build_v2_png_bytes(b"", is_heartbeat=True)


def encode_v2_data_png(
    payload: bytes | bytearray | memoryview | str = b"",
    *,
    is_heartbeat: bool = False,
) -> bytes:
    """Encode compact UTF-8 JSON bytes (or a 0-byte heartbeat) into a VRV2 lossless RGB PNG."""
    if is_heartbeat:
        return _HEARTBEAT_PNG_BYTES
    if isinstance(payload, str):
        payload_bytes = payload.encode("utf-8")
    else:
        payload_bytes = bytes(payload)
    return _build_v2_png_bytes(payload_bytes, is_heartbeat=False)


def decode_v2_data_png(png_bytes: bytes) -> tuple[bytes, dict[str, Any]]:
    """Pure-Python decoder/validator for VRV2 lossless RGB PNG packets (Unity bottom-up order)."""
    if len(png_bytes) < len(V2_PNG_SIGNATURE) + 12 or not png_bytes.startswith(V2_PNG_SIGNATURE):
        raise ValueError("Invalid PNG signature.")

    pos = len(V2_PNG_SIGNATURE)
    width = 0
    height = 0
    idat_parts: list[bytes] = []
    chunk_types: list[str] = []
    saw_ihdr = False
    saw_iend = False

    while pos < len(png_bytes):
        if pos + 12 > len(png_bytes):
            raise ValueError("Truncated PNG chunk header.")
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        data_start = pos + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > len(png_bytes):
            raise ValueError(f"Truncated PNG chunk {ctype!r}.")
        cdata = png_bytes[data_start:data_end]
        expected_crc = struct.unpack(">I", png_bytes[data_end:crc_end])[0]
        actual_crc = zlib.crc32(cdata, zlib.crc32(ctype)) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError(f"PNG chunk CRC mismatch in {ctype!r}.")
        pos = crc_end

        if ctype in _FORBIDDEN_PNG_CHUNKS:
            raise ValueError(f"Forbidden color-space chunk {ctype!r} present in VRV2 PNG.")
        chunk_types.append(ctype.decode("ascii", errors="replace"))

        if ctype == b"IHDR":
            if length != 13:
                raise ValueError("Invalid IHDR chunk length.")
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", cdata)
            if (bit_depth, color_type, comp, filt, interlace) != (8, 2, 0, 0, 0):
                raise ValueError(
                    f"Unsupported VRV2 PNG format: depth={bit_depth}, color={color_type}, "
                    f"comp={comp}, filt={filt}, interlace={interlace}."
                )
            saw_ihdr = True
        elif ctype == b"IDAT":
            idat_parts.append(cdata)
        elif ctype == b"IEND":
            saw_iend = True
            break

    if not saw_ihdr or not saw_iend or width <= 0 or height <= 0:
        raise ValueError("Incomplete PNG structure.")

    raw = zlib.decompress(b"".join(idat_parts))
    row_stride = width * 3
    expected_raw_len = height * (1 + row_stride)
    if len(raw) != expected_raw_len:
        raise ValueError(f"Unexpected decompressed PNG size: {len(raw)} != {expected_raw_len}.")

    # Reconstruct Unity bottom-up linear Color32[] RGB stream
    linear = bytearray(width * height * 3)
    mv = memoryview(raw)
    for png_row in range(height):
        src_off = png_row * (1 + row_stride)
        if mv[src_off] != 0:
            raise ValueError(f"Unsupported PNG scanline filter {mv[src_off]} at row {png_row}.")
        unity_y = height - 1 - png_row
        dst_off = unity_y * row_stride
        linear[dst_off : dst_off + row_stride] = mv[src_off + 1 : src_off + 1 + row_stride]

    if len(linear) < V2_PNG_HEADER_SIZE:
        raise ValueError("Decoded PNG buffer smaller than 12-byte VRV2 header.")

    magic, payload_len, flags, header_ver, expected_fnv = struct.unpack_from("<4sHBBI", linear, 0)
    if magic != V2_PNG_MAGIC:
        raise ValueError(f"Invalid VRV2 magic: {magic!r}.")
    if header_ver != V2_PNG_HEADER_VERSION:
        raise ValueError(f"Unsupported VRV2 header version: {header_ver}.")
    if V2_PNG_HEADER_SIZE + payload_len > len(linear):
        raise ValueError(f"VRV2 payload_len {payload_len} exceeds image capacity {len(linear) - V2_PNG_HEADER_SIZE}.")

    payload = bytes(linear[V2_PNG_HEADER_SIZE : V2_PNG_HEADER_SIZE + payload_len])
    actual_fnv = compute_fnv1a_32(payload)
    if actual_fnv != expected_fnv:
        raise ValueError(f"VRV2 FNV-1a-32 mismatch: expected 0x{expected_fnv:08x}, got 0x{actual_fnv:08x}.")

    return payload, {
        "width": width,
        "height": height,
        "payloadLen": payload_len,
        "flags": flags,
        "isHeartbeat": bool(flags & V2_PNG_FLAG_HEARTBEAT),
        "headerVer": header_ver,
        "checksum": actual_fnv,
        "chunks": chunk_types,
    }


def build_v2_heartbeat_payload(
    room: int,
    rev: int,
    t: float | None = None,
) -> dict[str, Any]:
    """Build compact API v2 heartbeat JSON payload (`hb: 1`)."""
    now_unix = time.time() if t is None else t
    return {
        "v": V2_PROTOCOL_VERSION,
        "hb": 1,
        "r": int(room),
        "rev": int(rev),
        "t": _safe_float(now_unix, 0.0, ndigits=3),
    }


def build_v2_world_payload(state: dict[str, Any]) -> dict[str, Any]:
    """Convert full v1 room state dict into compact VRChat-only API v2 JSON payload.

    Strips browser-only bloat (recentPlayed, savedSetlists, brandingStudio, activePoll,
    cues, activeListeners, chapters, sourceUrl, etc.) while preserving 100% of fields
    consumed by `VRVideoRemoteClient`.
    """
    meta_revs = state.get("metaRevs")
    if not isinstance(meta_revs, dict):
        meta_revs = {}

    raw_items = state.get("items") or ()
    compact_q: list[dict[str, Any]] = []
    for it in raw_items:
        if not isinstance(it, dict):
            continue
        compact_q.append(
            {
                "sl": _safe_int(it.get("slot"), 0),
                "ds": _safe_int(it.get("dynSlot"), -1),
                "sq": _safe_int(it.get("seq"), 0),
                "ti": str(it.get("title") or ""),
                "mt": str(it.get("mediaType") or "video"),
                "pb": str(it.get("preferredBackend") or "auto"),
                "ht": bool(it.get("hasThumbnail", False)),
                "hs": bool(it.get("hasSubtitles", False)),
                "by": str(it.get("submittedBy") or ""),
                "pn": bool(it.get("playNow", False)),
                "pt": str(it.get("pinTag") or ""),
                "pi": _safe_int(it.get("pitchSemitones"), 0),
                "sp": _safe_float(it.get("playbackSpeed"), 1.0),
                "vr": bool(it.get("vocalReduce", False)),
                "vo": _safe_int(it.get("votes"), 0),
            }
        )

    return {
        "v": V2_PROTOCOL_VERSION,
        "r": _safe_int(state.get("room"), 0),
        "rev": _safe_int(state.get("revision"), 0),
        "t": _safe_float(state.get("serverNowUnix"), 0.0),
        "pin": bool(state.get("pinProtected", False)),
        "wc": bool(state.get("worldConnected", False)),
        "lbl": str(state.get("roomLabel") or ""),
        "ho": bool(state.get("hostOnlyControl", False)),
        "es": bool(state.get("eventSyncEnabled", False)),
        "uv": bool(state.get("upvoteQueueEnabled", False)),
        "esa": _safe_float(state.get("eventStartedAtUnix"), 0.0),
        "mr": {
            "cfg": _safe_int(meta_revs.get("configRev"), 0),
            "cat": _safe_int(meta_revs.get("catalogRev"), 0),
            "sl": _safe_int(meta_revs.get("serverListsRev"), 0),
            "mod": _safe_int(meta_revs.get("moderationRev"), 0),
        },
        "mt": {
            "a": bool(state.get("maintenanceActive", False)),
            "m": str(state.get("maintenanceMessage") or ""),
        },
        "br": {
            "m": str(state.get("brandingMode") or "global"),
            "v": str(state.get("brandingVersion") or ""),
            "s": _safe_int(state.get("brandingSeq"), 0),
            "p": str(state.get("brandingPinTag") or ""),
            "l": str(state.get("brandingLayout") or "single"),
            "vm": str(state.get("venueMode") or "default"),
            "ca": str(state.get("brandColorA") or ""),
            "cb": str(state.get("brandColorB") or ""),
            "cs": str(state.get("brandColorSurface") or ""),
            "fx": _safe_int(state.get("brandingFxPacked"), _DEFAULT_BRANDING_FX_PACKED),
            "ex": _safe_int(state.get("brandingExtrasPacked"), 0),
            "ds": _safe_int(state.get("brandDropSeq"), 0),
            "tt": str(state.get("eventTitle") or ""),
            "tk": str(state.get("eventTicker") or ""),
        },
        "dp": {
            "s": _safe_int(state.get("displaySeq"), 0),
            "p": str(state.get("displayPinTag") or ""),
            "vis": str(state.get("visualizerMode") or "inherit"),
            "ls": str(state.get("lightshowPreset") or "inherit"),
            "st": str(state.get("stereoMode") or "inherit"),
            "as": str(state.get("aspectMode") or "inherit"),
            "am": str(state.get("ambilightPreset") or "inherit"),
        },
        "md": {
            "s": _safe_int(state.get("moderationSeq"), 0),
            "p": str(state.get("moderationPinTag") or ""),
            "mm": str(state.get("moderationMatchMode") or "hash"),
            "hs": str(state.get("moderationHashSalt") or ""),
            "sp": str(state.get("roomSpawnProtection") or "inherit"),
            "cb": str(state.get("roomControlBoothLock") or "inherit"),
            "pl": str(state.get("roomPanicLockdown") or "inherit"),
            "gc": str(state.get("roomGroupControlMode") or "inherit"),
            "st": [str(x) for x in (state.get("roomStaff") or ()) if x is not None],
            "vp": [str(x) for x in (state.get("roomVipAutoApprove") or ()) if x is not None],
            "bl": [str(x) for x in (state.get("roomBlockedUsers") or ()) if x is not None],
            "as": [str(x) for x in (state.get("adminRoomStaff") or ()) if x is not None],
            "bs": _safe_int(state.get("roomBroadcastSeq"), 0),
            "bt": str(state.get("roomBroadcastText") or ""),
            "sh": bool(state.get("roomShutdown", False)),
            "sr": str(state.get("roomShutdownReason") or ""),
        },
        "rx": {
            "s": _safe_int(state.get("reactionSeq"), 0),
            "k": str(state.get("lastReactionKind") or ""),
            "p": str(state.get("reactionPinTag") or ""),
        },
        "sh": {
            "s": _safe_int(state.get("cueSeq"), 0),
            "p": str(state.get("cuePinTag") or ""),
            "f": _safe_float(state.get("fadeSeconds"), 1.5),
            "li": _safe_float(state.get("lightIntensity"), 1.0),
            "ls": _safe_float(state.get("lightSpeed"), 1.0),
            "bpm": _safe_float(state.get("showBpm"), 0.0),
            "fm": _safe_int(state.get("fixtureMask"), _DEFAULT_FIXTURE_MASK),
            "bo": bool(state.get("blackoutActive", False)),
            "cu": bool(state.get("curtainActive", False)),
            "sb": _safe_float(state.get("screenBrightness"), 1.0),
            "dk": bool(state.get("audioDucking", False)),
            "ct": str(state.get("countdownTitle") or ""),
            "cuu": _safe_float(state.get("countdownUntilUnix"), 0.0),
            "ns": _safe_int(state.get("nextSlot"), -1),
            "mx": bool(state.get("programMixerEnabled", False)),
        },
        "tr": {
            "s": _safe_int(state.get("transportSeq"), 0),
            "pa": bool(state.get("transportPaused", False)),
            "pos": _safe_float(state.get("transportPositionSec"), 0.0),
            "at": _safe_float(state.get("transportUpdatedAtUnix"), 0.0),
            "ss": _safe_int(state.get("transportSeekSeq"), 0),
            "vol": _safe_float(state.get("transportVolume"), -1.0),
            "p": str(state.get("transportPinTag") or ""),
        },
        "q": compact_q,
    }


def serialize_v2_json_bytes(payload: dict[str, Any]) -> bytes:
    """Serialize a v2 payload dict to compact UTF-8 JSON bytes."""
    return json.dumps(
        payload,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


@dataclass
class _V2Waiter:
    channel: str
    event: asyncio.Event
    woken_by_event: bool = False
    replaced: bool = False


@dataclass
class _V2RoomSlot:
    last_world_fp: tuple[Any, ...] | None = None
    last_poll_mono: float = -1e9
    waiters: dict[str, _V2Waiter] = field(default_factory=dict)


@dataclass(frozen=True)
class V2WaitOutcome:
    is_heartbeat: bool
    woke_by_event: bool
    waited_ms: float
    held: bool


class V2RoomStreamHub:
    """Per-room FIFO armed waiter pool for API v2 real-time streams.

    Channels per room: `"a.json"`, `"a.png"`, `"b.json"`, `"b.png"`.
    - Same-channel reconnection wakes ONLY that channel's older waiter.
    - `notify_room(room_id)` wakes ONLY ONE armed waiter in strict priority order
      (`a.json -> a.png -> b.json -> b.png`) so remaining armed waiters stay open
      for zero-latency burst clicks.
    """

    def __init__(
        self,
        *,
        max_concurrent: int = MAX_CONCURRENT_V2_STREAMS,
        recent_window_seconds: float = V2_RECENT_WINDOW_SECONDS,
        coalesce_seconds: float = V2_COALESCE_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_concurrent = max(1, int(max_concurrent))
        self.recent_window_seconds = max(0.0, float(recent_window_seconds))
        self.coalesce_seconds = max(0.0, float(coalesce_seconds))
        self._clock = clock
        self._rooms: dict[int, _V2RoomSlot] = {}
        self._shutting_down: bool = False
        self._shutdown_event: asyncio.Event | None = None
        self._shutdown_event_loop: asyncio.AbstractEventLoop | None = None
        self._active: int = 0
        self._total: int = 0
        self._wakeups: int = 0
        self._heartbeats: int = 0
        self._timeouts: int = 0
        self._wait_ms_sum: float = 0.0

    @property
    def active_streams(self) -> int:
        return self._active

    @property
    def is_shutting_down(self) -> bool:
        return self._shutting_down

    def _get_or_create_shutdown_event(self) -> asyncio.Event | None:
        try:
            cur_loop = asyncio.get_running_loop()
        except RuntimeError:
            return None
        if self._shutdown_event is None or self._shutdown_event_loop is not cur_loop:
            ev = asyncio.Event()
            if self._shutting_down:
                ev.set()
            self._shutdown_event = ev
            self._shutdown_event_loop = cur_loop
        return self._shutdown_event

    def reset_shutdown(self) -> None:
        """Reset shutdown signal during runtime startup."""
        self._shutting_down = False
        try:
            cur_loop = asyncio.get_running_loop()
            self._shutdown_event = asyncio.Event()
            self._shutdown_event_loop = cur_loop
        except RuntimeError:
            self._shutdown_event = None
            self._shutdown_event_loop = None

    def get_armed_channels(self, room_id: int) -> list[str]:
        """Return armed channel names for a room in priority order."""
        slot = self._rooms.get(room_id)
        if slot is None or not slot.waiters:
            return []
        return [ch for ch in V2_CHANNEL_PRIORITY if ch in slot.waiters]

    def get_last_world_fp(self, room_id: int) -> tuple[Any, ...] | None:
        """Return the latest delivered world fingerprint for a room, or None."""
        slot = self._rooms.get(room_id)
        return slot.last_world_fp if slot is not None else None

    def notify_room(self, room_id: int) -> str | None:
        """Wake ONLY ONE armed waiter for room_id in priority order:
        a.json -> a.png -> b.json -> b.png.
        Remaining armed channels stay open for subsequent burst updates.
        """
        slot = self._rooms.get(room_id)
        if slot is None or not slot.waiters:
            return None
        for ch in V2_CHANNEL_PRIORITY:
            waiter = slot.waiters.get(ch)
            if waiter is not None and not waiter.woken_by_event and not waiter.replaced:
                slot.waiters.pop(ch, None)
                waiter.woken_by_event = True
                waiter.event.set()
                return ch
        return None

    def notify_all(self) -> int:
        """Wake one highest-priority armed waiter in each room that has armed waiters."""
        woken = 0
        for room_id in list(self._rooms.keys()):
            if self.notify_room(room_id) is not None:
                woken += 1
        return woken

    def shutdown(self) -> int:
        """Signal shutdown and wake EVERY armed waiter across every room and channel."""
        self._shutting_down = True
        if self._shutdown_event is not None:
            self._shutdown_event.set()
        woken = 0
        for slot in list(self._rooms.values()):
            for ch, waiter in list(slot.waiters.items()):
                slot.waiters.pop(ch, None)
                waiter.event.set()
                woken += 1
        return woken

    def record_delivered_fp(self, room_id: int, world_fp: tuple[Any, ...]) -> None:
        """Record the latest delivered room fingerprint and refresh recent poll timestamp."""
        slot = self._rooms.setdefault(room_id, _V2RoomSlot())
        slot.last_world_fp = world_fp
        slot.last_poll_mono = self._clock()

    def record_heartbeat(self, room_id: int) -> None:
        """Record that a heartbeat response was delivered and refresh poll timestamp."""
        slot = self._rooms.setdefault(room_id, _V2RoomSlot())
        slot.last_poll_mono = self._clock()
        self._heartbeats += 1

    async def wait_for_change(
        self,
        room_id: int,
        channel: str,
        world_fp: tuple[Any, ...],
        *,
        effective_wait: float,
    ) -> V2WaitOutcome:
        """Hold an unchanged v2 stream channel up to `effective_wait` seconds, or return immediately.

        Instant 0ms return when:
        - `effective_wait <= 0.0`
        - First poll for this room (`last_world_fp is None`)
        - Idle gap `> 12.0s` since last v2 poll on this room
        - `world_fp != last_world_fp` (room state already changed)
        - Hub is shutting down or reached `max_concurrent`
        """
        if channel not in _VALID_V2_CHANNELS:
            raise ValueError(f"Unsupported API v2 channel {channel!r}.")

        now_mono = self._clock()
        slot = self._rooms.setdefault(room_id, _V2RoomSlot())
        prev_fp = slot.last_world_fp
        prev_poll = slot.last_poll_mono
        slot.last_poll_mono = now_mono

        # Same channel slot reconnecting wakes ONLY its own older waiter (never sibling channels!)
        old_waiter = slot.waiters.get(channel)
        if old_waiter is not None:
            old_waiter.replaced = True
            old_waiter.event.set()

        is_recent_poller = (
            prev_fp is not None
            and (now_mono - prev_poll) <= self.recent_window_seconds
        )
        should_hold = (
            effective_wait > 0.0
            and prev_fp is not None
            and world_fp == prev_fp
            and is_recent_poller
            and not self._shutting_down
            and self._active < self.max_concurrent
        )
        if not should_hold:
            slot.last_world_fp = world_fp
            return V2WaitOutcome(
                is_heartbeat=False,
                woke_by_event=False,
                waited_ms=0.0,
                held=False,
            )

        wait_started = self._clock()
        waiter = _V2Waiter(channel=channel, event=asyncio.Event())
        slot.waiters[channel] = waiter
        self._active += 1
        self._total += 1
        woke_by_signal = False
        try:
            shutdown_ev = self._get_or_create_shutdown_event()
            if shutdown_ev is not None and not shutdown_ev.is_set():
                w_task = asyncio.create_task(waiter.event.wait())
                s_task = asyncio.create_task(shutdown_ev.wait())
                try:
                    done, pending = await asyncio.wait(
                        {w_task, s_task},
                        timeout=effective_wait,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    for p in pending:
                        p.cancel()
                    if pending:
                        await asyncio.gather(*pending, return_exceptions=True)
                    woke_by_signal = (w_task in done) and waiter.event.is_set()
                except BaseException:
                    w_task.cancel()
                    s_task.cancel()
                    raise
            else:
                try:
                    await asyncio.wait_for(waiter.event.wait(), timeout=effective_wait)
                    woke_by_signal = waiter.event.is_set()
                except asyncio.TimeoutError:
                    woke_by_signal = False

            if woke_by_signal and waiter.woken_by_event and not waiter.replaced and not self._shutting_down:
                if self.coalesce_seconds > 0.0:
                    if shutdown_ev is not None and not shutdown_ev.is_set():
                        try:
                            await asyncio.wait_for(shutdown_ev.wait(), timeout=self.coalesce_seconds)
                        except asyncio.TimeoutError:
                            pass
                    else:
                        await asyncio.sleep(self.coalesce_seconds)
                waited_ms = max(0.0, (self._clock() - wait_started) * 1000.0)
                if not self._shutting_down:
                    self._wakeups += 1
                    return V2WaitOutcome(
                        is_heartbeat=False,
                        woke_by_event=True,
                        waited_ms=waited_ms,
                        held=True,
                    )
                return V2WaitOutcome(
                    is_heartbeat=True,
                    woke_by_event=False,
                    waited_ms=waited_ms,
                    held=True,
                )

            waited_ms = max(0.0, (self._clock() - wait_started) * 1000.0)
            if waiter.replaced:
                return V2WaitOutcome(
                    is_heartbeat=True,
                    woke_by_event=False,
                    waited_ms=waited_ms,
                    held=True,
                )

            if not self._shutting_down:
                self._timeouts += 1
            return V2WaitOutcome(
                is_heartbeat=True,
                woke_by_event=False,
                waited_ms=waited_ms,
                held=True,
            )
        finally:
            if slot.waiters.get(channel) is waiter:
                slot.waiters.pop(channel, None)
            self._active = max(0, self._active - 1)
            waited_ms_final = max(0.0, (self._clock() - wait_started) * 1000.0)
            self._wait_ms_sum += waited_ms_final

    def get_stats(self) -> dict[str, Any]:
        avg_ms = (
            round(self._wait_ms_sum / float(self._total), 1)
            if self._total > 0
            else 0.0
        )
        return {
            "active": int(self._active),
            "total": int(self._total),
            "wakeups": int(self._wakeups),
            "heartbeats": int(self._heartbeats),
            "timeouts": int(self._timeouts),
            "avgWaitMs": avg_ms,
            "maxConcurrent": int(self.max_concurrent),
            "activeRooms": sum(1 for r in self._rooms.values() if r.waiters),
        }
