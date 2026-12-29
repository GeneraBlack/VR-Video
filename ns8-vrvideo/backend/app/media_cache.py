from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import re
import time
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import orjson as _orjson
except ImportError:  # pragma: no cover - stdlib json fallback
    _orjson = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

# Bounded server-side RAM cache budgets (designed for 512 MB - 2 GB NS8 containers)
DEFAULT_HLS_RAM_CACHE_BYTES = 96 * 1024 * 1024  # 96 MB LRU for shared HLS manifests & segments
DEFAULT_HLS_MAX_ITEM_BYTES = 8 * 1024 * 1024  # 8 MB cap per individual HLS asset
DEFAULT_HLS_MANIFEST_TTL_SECONDS = 1.5  # Micro-cache collapsing multi-client manifest polls
DEFAULT_HLS_SEGMENT_TTL_SECONDS = 35.0  # Covers VRChat multi-client join jitter & rebuffering
DEFAULT_HLS_STALE_GRACE_SECONDS = 12.0  # Serve last valid live manifest during brief CDN blips

DEFAULT_VOD_RANGE_CACHE_BYTES = 64 * 1024 * 1024  # 64 MB LRU for shared VOD Range/moov blocks
DEFAULT_VOD_RANGE_MAX_ENTRY_BYTES = 4 * 1024 * 1024  # 4 MB max per cached Range response
DEFAULT_VOD_FULL_MAX_ENTRY_BYTES = 2 * 1024 * 1024  # 2 MB max per cached full-file 200 VOD
DEFAULT_VOD_RANGE_TTL_SECONDS = 180.0

DEFAULT_LOCAL_SEG_CACHE_BYTES = 32 * 1024 * 1024  # 32 MB LRU for local transcoder / program-mixer .ts
DEFAULT_LOCAL_SEG_MAX_ITEM_BYTES = 8 * 1024 * 1024

DEFAULT_RADIO_MAX_CHANNELS = 64
DEFAULT_RADIO_RING_BYTES = 192 * 1024  # ~12s of 128 kbps MP3 for instant client start
DEFAULT_RADIO_SUBSCRIBER_QUEUE = 64
DEFAULT_RADIO_IDLE_LINGER_SECONDS = 6.0
DEFAULT_RADIO_CHUNK_BYTES = 16384
DEFAULT_RADIO_MAX_RECONNECTS = 6
DEFAULT_RADIO_RECONNECT_DELAY_SECONDS = 1.0
DEFAULT_RADIO_MAX_RECONNECT_DELAY_SECONDS = 8.0
DEFAULT_RADIO_CHUNK_READ_TIMEOUT_SECONDS = 15.0
DEFAULT_RADIO_EOF_RECONNECT_MIN_SECONDS = 5.0

_SINGLE_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$", re.IGNORECASE)


def auth_headers_fingerprint(headers: dict[str, str] | None) -> str:
    """Compute a short privacy-safe scope tag for auth tokens so caches never mix credentials."""
    if not headers:
        return ""
    tokens: list[str] = []
    for k, v in sorted(headers.items(), key=lambda kv: kv[0].lower()):
        kl = k.lower()
        if kl in ("x-emby-token", "x-plex-token", "authorization") and v:
            tokens.append(f"{kl}={v}")
    if not tokens:
        return ""
    return hashlib.sha256("|".join(tokens).encode("utf-8")).hexdigest()[:16]


def matches_if_none_match(header_value: str | None, etag: str) -> bool:
    """Return True if an HTTP If-None-Match header matches `etag` (handles weak and multi-tag forms)."""
    raw = (header_value or "").strip()
    if not raw or not etag:
        return False
    clean_etag = etag.strip()
    if not clean_etag.startswith('"'):
        clean_etag = f'"{clean_etag}"'
    weak_etag = f"W/{clean_etag}"
    for part in raw.split(","):
        tok = part.strip()
        if tok == "*" or tok == clean_etag or tok == weak_etag:
            return True
        if tok.startswith("W/") and tok[2:].strip() == clean_etag:
            return True
    return False


def parse_single_byte_range(range_header: str, total_size: int) -> tuple[int, int] | None:
    """Parse a single HTTP byte range against `total_size`. Returns inclusive (start, end) or None."""
    if total_size <= 0:
        return None
    m = _SINGLE_RANGE_RE.match((range_header or "").strip())
    if not m:
        return None
    start_s, end_s = m.group(1), m.group(2)
    if not start_s and not end_s:
        return None
    if not start_s:
        # Suffix range: bytes=-N
        suffix = int(end_s)
        if suffix <= 0:
            return None
        start = max(0, total_size - suffix)
        return start, total_size - 1
    start = int(start_s)
    if start >= total_size:
        return None
    if not end_s:
        return start, total_size - 1
    end = min(int(end_s), total_size - 1)
    if end < start:
        return None
    return start, end


# ---------------------------------------------------------------------------
# 1. Shared HLS Segment & Manifest RAM Cache + Singleflight
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class CachedHlsAsset:
    data: bytes
    content_type: str
    expires_at: float
    status_code: int = 200
    content_range: str = ""
    accept_ranges: str = ""


class HlsAssetRamCache:
    """Bounded LRU RAM cache with singleflight coalescing for proxied HLS manifests and segments.

    Collapses 40+ concurrent VRChat client requests for the same live/VOD HLS manifest or segment
    into ONE upstream HTTP fetch, serving all peers from RAM in sub-millisecond latency.
    """

    def __init__(
        self,
        *,
        max_bytes: int = DEFAULT_HLS_RAM_CACHE_BYTES,
        max_item_bytes: int = DEFAULT_HLS_MAX_ITEM_BYTES,
        manifest_ttl_seconds: float = DEFAULT_HLS_MANIFEST_TTL_SECONDS,
        segment_ttl_seconds: float = DEFAULT_HLS_SEGMENT_TTL_SECONDS,
        stale_grace_seconds: float = DEFAULT_HLS_STALE_GRACE_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_bytes = max(1024 * 1024, int(max_bytes))
        self._max_item_bytes = max(64 * 1024, int(max_item_bytes))
        self.manifest_ttl_seconds = max(0.1, float(manifest_ttl_seconds))
        self.segment_ttl_seconds = max(1.0, float(segment_ttl_seconds))
        self.stale_grace_seconds = max(0.0, float(stale_grace_seconds))
        self._clock = clock

        self._entries: OrderedDict[tuple[str, ...], CachedHlsAsset] = OrderedDict()
        self._inflight: dict[tuple[str, ...], asyncio.Task[tuple[CachedHlsAsset | None, Any]]] = {}
        self._total_bytes: int = 0
        self.hits: int = 0
        self.misses: int = 0
        self.coalesced: int = 0
        self.bytes_saved: int = 0
        self.stale_served: int = 0

    @property
    def max_item_bytes(self) -> int:
        return self._max_item_bytes

    def _prune_expired(self, now: float) -> None:
        grace = self.stale_grace_seconds
        expired = [k for k, v in self._entries.items() if (v.expires_at + grace) <= now]
        for k in expired:
            entry = self._entries.pop(k, None)
            if entry is not None:
                self._total_bytes = max(0, self._total_bytes - len(entry.data))

    def get(self, key: tuple[str, ...]) -> CachedHlsAsset | None:
        now = self._clock()
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.expires_at <= now:
            if (entry.expires_at + self.stale_grace_seconds) <= now:
                self._entries.pop(key, None)
                self._total_bytes = max(0, self._total_bytes - len(entry.data))
            return None
        self._entries.move_to_end(key)
        return entry

    def get_stale(
        self,
        key: tuple[str, ...],
        *,
        max_stale_seconds: float | None = None,
    ) -> CachedHlsAsset | None:
        """Return a recently expired entry within stale-if-error grace window (for resilient live HLS)."""
        now = self._clock()
        entry = self._entries.get(key)
        if entry is None:
            return None
        grace = self.stale_grace_seconds if max_stale_seconds is None else max(0.0, float(max_stale_seconds))
        if (entry.expires_at + grace) <= now:
            self._entries.pop(key, None)
            self._total_bytes = max(0, self._total_bytes - len(entry.data))
            return None
        self._entries.move_to_end(key)
        return entry

    def put(self, key: tuple[str, ...], asset: CachedHlsAsset) -> bool:
        size = len(asset.data)
        if size <= 0 or size > self._max_item_bytes or size > self._max_bytes:
            return False
        now = self._clock()
        self._prune_expired(now)
        old = self._entries.pop(key, None)
        if old is not None:
            self._total_bytes = max(0, self._total_bytes - len(old.data))
        while self._entries and (self._total_bytes + size > self._max_bytes):
            _, evicted = self._entries.popitem(last=False)
            self._total_bytes = max(0, self._total_bytes - len(evicted.data))
        self._entries[key] = asset
        self._entries.move_to_end(key)
        self._total_bytes += size
        return True

    async def get_or_fetch(
        self,
        key: tuple[str, ...],
        fetcher: Callable[[], Awaitable[tuple[CachedHlsAsset | None, Any]]],
    ) -> tuple[CachedHlsAsset | None, Any, bool]:
        """Return `(asset, error_or_passthrough, from_cache)` with singleflight deduplication."""
        cached = self.get(key)
        if cached is not None:
            self.hits += 1
            self.bytes_saved += len(cached.data)
            return cached, None, True

        existing = self._inflight.get(key)
        if existing is not None:
            self.coalesced += 1
            asset, passthrough = await asyncio.shield(existing)
            if asset is not None:
                self.hits += 1
                self.bytes_saved += len(asset.data)
                return asset, None, True
            if passthrough is not None and hasattr(passthrough, "body_iterator"):
                # Never share a one-shot StreamingResponse iterator across waiters; fetch independently.
                _, fresh_passthrough = await fetcher()
                return None, fresh_passthrough, False
            return None, passthrough, False

        self.misses += 1

        async def _run() -> tuple[CachedHlsAsset | None, Any]:
            asset, passthrough = await fetcher()
            if asset is not None:
                self.put(key, asset)
            return asset, passthrough

        task = asyncio.create_task(_run())
        self._inflight[key] = task
        try:
            asset, passthrough = await asyncio.shield(task)
            return asset, passthrough, False
        finally:
            if self._inflight.get(key) is task:
                self._inflight.pop(key, None)

    async def get_or_fetch_with_stale(
        self,
        key: tuple[str, ...],
        fetcher: Callable[[], Awaitable[tuple[CachedHlsAsset | None, Any]]],
    ) -> tuple[CachedHlsAsset | None, Any, str]:
        """Return `(asset, error_or_passthrough, cache_state)` where `cache_state` is HIT, MISS, or STALE."""
        asset, passthrough, from_cache = await self.get_or_fetch(key, fetcher)
        if asset is not None:
            return asset, None, ("HIT" if from_cache else "MISS")
        status_code = getattr(passthrough, "status_code", 500)
        if status_code >= 500:
            stale = self.get_stale(key)
            if stale is not None:
                self.stale_served += 1
                self.bytes_saved += len(stale.data)
                return stale, None, "STALE"
        return None, passthrough, "MISS"

    def invalidate(self, key: tuple[str, ...]) -> bool:
        entry = self._entries.pop(key, None)
        if entry is None:
            return False
        self._total_bytes = max(0, self._total_bytes - len(entry.data))
        return True

    def invalidate_token(self, token: str) -> int:
        if not token:
            return 0
        matching = [k for k in self._entries if len(k) >= 2 and k[1] == token]
        removed = 0
        for k in matching:
            entry = self._entries.pop(k, None)
            if entry is not None:
                self._total_bytes = max(0, self._total_bytes - len(entry.data))
                removed += 1
        return removed

    def clear(self) -> int:
        count = len(self._entries)
        self._entries.clear()
        self._total_bytes = 0
        return count

    def stats(self) -> dict[str, int]:
        self._prune_expired(self._clock())
        return {
            "entries": len(self._entries),
            "bytes": self._total_bytes,
            "hits": self.hits,
            "misses": self.misses,
            "coalesced": self.coalesced,
            "bytesSaved": self.bytes_saved,
            "staleServed": self.stale_served,
        }


# ---------------------------------------------------------------------------
# 2. Shared Live-Radio / Icecast Fan-Out Hub (1 Upstream -> N Clients)
# ---------------------------------------------------------------------------


class LiveFanoutOpenError(Exception):
    """Wraps an HTTP error Response produced while opening the shared live upstream."""

    def __init__(self, response: Any) -> None:
        super().__init__("Live fan-out upstream open failed.")
        self.response = response


@dataclass
class _LiveAudioChannel:
    key: tuple[str, str]
    content_type: str
    opener: Callable[[], Awaitable[tuple[Any, str]]] | None = None
    ring: deque[bytes] = field(default_factory=deque)
    ring_bytes: int = 0
    subscribers: set[asyncio.Queue[bytes | None]] = field(default_factory=set)
    pump_task: asyncio.Task[None] | None = None
    linger_task: asyncio.Task[None] | None = None
    ended: bool = False
    created_at: float = field(default_factory=time.monotonic)
    last_chunk_at: float = field(default_factory=time.monotonic)


class LiveAudioFanoutHub:
    """Shares ONE upstream Icecast/Shoutcast connection across all concurrent listeners.

    Prevents upstream IP/connection throttling in large VRChat worlds (40-80 players), delivers
    instant audio playback startup from a small rolling RAM ringbuffer (~192 KB), detects stalled
    half-open NAT sockets after ISP forced reconnects, and seamlessly reconnects with backoff.
    """

    def __init__(
        self,
        *,
        max_channels: int = DEFAULT_RADIO_MAX_CHANNELS,
        ring_buffer_bytes: int = DEFAULT_RADIO_RING_BYTES,
        subscriber_queue_size: int = DEFAULT_RADIO_SUBSCRIBER_QUEUE,
        idle_linger_seconds: float = DEFAULT_RADIO_IDLE_LINGER_SECONDS,
        chunk_size: int = DEFAULT_RADIO_CHUNK_BYTES,
        max_reconnects: int = DEFAULT_RADIO_MAX_RECONNECTS,
        reconnect_delay_seconds: float = DEFAULT_RADIO_RECONNECT_DELAY_SECONDS,
        max_reconnect_delay_seconds: float = DEFAULT_RADIO_MAX_RECONNECT_DELAY_SECONDS,
        chunk_read_timeout_seconds: float = DEFAULT_RADIO_CHUNK_READ_TIMEOUT_SECONDS,
        eof_reconnect_min_seconds: float = DEFAULT_RADIO_EOF_RECONNECT_MIN_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_channels = max(4, int(max_channels))
        self._ring_buffer_bytes = max(16 * 1024, int(ring_buffer_bytes))
        self._subscriber_queue_size = max(8, int(subscriber_queue_size))
        self._idle_linger_seconds = max(0.1, float(idle_linger_seconds))
        self._chunk_size = max(4096, int(chunk_size))
        self._max_reconnects = max(0, int(max_reconnects))
        self._reconnect_delay_seconds = max(0.0, float(reconnect_delay_seconds))
        self._max_reconnect_delay_seconds = max(self._reconnect_delay_seconds, float(max_reconnect_delay_seconds))
        self._chunk_read_timeout_seconds = max(0.05, float(chunk_read_timeout_seconds))
        self._eof_reconnect_min_seconds = max(0.0, float(eof_reconnect_min_seconds))
        self._clock = clock

        self._channels: dict[tuple[str, str], _LiveAudioChannel] = {}
        self._opening: dict[tuple[str, str], asyncio.Task[_LiveAudioChannel]] = {}
        self.upstream_opens: int = 0
        self.shared_joins: int = 0
        self.reconnects: int = 0
        self.stall_recoveries: int = 0
        self.network_resets: int = 0

    def has_capacity(self, key: tuple[str, str]) -> bool:
        return key in self._channels or key in self._opening or len(self._channels) < self._max_channels

    def _is_channel_stalled(self, channel: _LiveAudioChannel) -> bool:
        return (self._clock() - channel.last_chunk_at) > self._chunk_read_timeout_seconds

    def _evict_stalled_channel_now(self, channel: _LiveAudioChannel) -> None:
        channel.ended = True
        if self._channels.get(channel.key) is channel:
            self._channels.pop(channel.key, None)
        if channel.linger_task is not None and not channel.linger_task.done():
            channel.linger_task.cancel()
            channel.linger_task = None
        if channel.pump_task is not None and not channel.pump_task.done():
            channel.pump_task.cancel()

    async def subscribe(
        self,
        key: tuple[str, str],
        open_upstream: Callable[[], Awaitable[tuple[Any, str]]],
    ) -> tuple[str, AsyncIterator[bytes]]:
        """Attach a subscriber to a shared live audio channel, opening upstream once if needed."""
        channel = self._channels.get(key)
        joined_existing = False
        if channel is not None and not channel.ended and self._is_channel_stalled(channel):
            logger.warning(
                "Live audio fan-out channel for %s stalled (> %.1fs without data); tearing down zombie channel.",
                key[0],
                self._chunk_read_timeout_seconds,
            )
            self.stall_recoveries += 1
            self._evict_stalled_channel_now(channel)
            channel = None
        if channel is not None and not channel.ended:
            joined_existing = True
        else:
            existing_open = self._opening.get(key)
            if existing_open is not None:
                joined_existing = True
                channel = await asyncio.shield(existing_open)
            else:
                task = asyncio.create_task(self._open_channel(key, open_upstream))
                self._opening[key] = task
                try:
                    channel = await asyncio.shield(task)
                finally:
                    if self._opening.get(key) is task:
                        self._opening.pop(key, None)

        if channel.linger_task is not None and not channel.linger_task.done():
            channel.linger_task.cancel()
            channel.linger_task = None

        if joined_existing:
            self.shared_joins += 1

        q: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=self._subscriber_queue_size)
        for buffered in list(channel.ring):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    break
            try:
                q.put_nowait(buffered)
            except asyncio.QueueFull:
                break

        if channel.ended:
            try:
                q.put_nowait(None)
            except asyncio.QueueFull:
                pass
        else:
            channel.subscribers.add(q)

        async def _iter() -> AsyncIterator[bytes]:
            try:
                while True:
                    chunk = await q.get()
                    if chunk is None:
                        break
                    yield chunk
            finally:
                channel.subscribers.discard(q)
                if not channel.subscribers and not channel.ended:
                    self._schedule_idle_close(channel)

        return channel.content_type, _iter()

    async def _open_channel(
        self,
        key: tuple[str, str],
        open_upstream: Callable[[], Awaitable[tuple[Any, str]]],
    ) -> _LiveAudioChannel:
        upstream_resp, safe_ct = await open_upstream()
        self.upstream_opens += 1
        now = self._clock()
        channel = _LiveAudioChannel(
            key=key,
            content_type=safe_ct,
            opener=open_upstream,
            created_at=now,
            last_chunk_at=now,
        )
        self._channels[key] = channel
        channel.pump_task = asyncio.create_task(self._pump_loop(channel, upstream_resp))
        return channel

    async def _pump_loop(self, channel: _LiveAudioChannel, upstream_resp: Any) -> None:
        current_resp = upstream_resp
        reconnect_attempts = 0
        try:
            while not channel.ended:
                attempt_started = self._clock()
                bytes_read = 0
                had_error = False
                try:
                    aiter = current_resp.aiter_bytes(chunk_size=self._chunk_size).__aiter__()
                    while not channel.ended:
                        try:
                            chunk = await asyncio.wait_for(
                                aiter.__anext__(),
                                timeout=self._chunk_read_timeout_seconds,
                            )
                        except StopAsyncIteration:
                            break
                        except asyncio.TimeoutError:
                            had_error = True
                            self.stall_recoveries += 1
                            logger.warning(
                                "Live audio fan-out read stalled (> %.1fs) for %s; reconnecting.",
                                self._chunk_read_timeout_seconds,
                                channel.key[0],
                            )
                            break
                        if not chunk:
                            continue
                        channel.last_chunk_at = self._clock()
                        bytes_read += len(chunk)
                        channel.ring.append(chunk)
                        channel.ring_bytes += len(chunk)
                        while channel.ring and channel.ring_bytes > self._ring_buffer_bytes:
                            dropped = channel.ring.popleft()
                            channel.ring_bytes = max(0, channel.ring_bytes - len(dropped))

                        for sub_q in list(channel.subscribers):
                            if sub_q.full():
                                try:
                                    sub_q.get_nowait()
                                except asyncio.QueueEmpty:
                                    pass
                            try:
                                sub_q.put_nowait(chunk)
                            except asyncio.QueueFull:
                                pass
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    had_error = True
                    logger.debug("Live audio fan-out upstream interrupted for %s: %s", channel.key[0], exc)
                finally:
                    try:
                        await current_resp.aclose()
                    except Exception:
                        pass

                elapsed = self._clock() - attempt_started
                if elapsed >= 15.0 and bytes_read > 0:
                    reconnect_attempts = 0

                should_reconnect = (
                    not channel.ended
                    and bool(channel.subscribers)
                    and channel.opener is not None
                    and reconnect_attempts < self._max_reconnects
                    and (had_error or (bytes_read > 0 and elapsed >= self._eof_reconnect_min_seconds))
                )
                if not should_reconnect:
                    break

                reconnected_resp: Any = None
                while (
                    not channel.ended
                    and bool(channel.subscribers)
                    and channel.opener is not None
                    and reconnect_attempts < self._max_reconnects
                ):
                    reconnect_attempts += 1
                    if self._reconnect_delay_seconds > 0:
                        backoff = min(
                            self._max_reconnect_delay_seconds,
                            self._reconnect_delay_seconds * (2 ** (reconnect_attempts - 1)),
                        )
                        await asyncio.sleep(backoff)
                    if channel.ended or not channel.subscribers or channel.opener is None:
                        break
                    try:
                        next_resp, _next_ct = await channel.opener()
                    except asyncio.CancelledError:
                        raise
                    except Exception as rec_exc:
                        logger.debug(
                            "Live audio fan-out reconnect #%d/%d failed for %s: %s",
                            reconnect_attempts,
                            self._max_reconnects,
                            channel.key[0],
                            rec_exc,
                        )
                        continue
                    self.upstream_opens += 1
                    self.reconnects += 1
                    channel.last_chunk_at = self._clock()
                    reconnected_resp = next_resp
                    break

                if reconnected_resp is None:
                    break
                current_resp = reconnected_resp
        except asyncio.CancelledError:
            raise
        finally:
            channel.ended = True
            if self._channels.get(channel.key) is channel:
                self._channels.pop(channel.key, None)
            if channel.linger_task is not None and not channel.linger_task.done():
                channel.linger_task.cancel()
                channel.linger_task = None
            for sub_q in list(channel.subscribers):
                if sub_q.full():
                    try:
                        sub_q.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                try:
                    sub_q.put_nowait(None)
                except asyncio.QueueFull:
                    pass
            channel.subscribers.clear()
            try:
                await current_resp.aclose()
            except Exception:
                pass

    def _schedule_idle_close(self, channel: _LiveAudioChannel) -> None:
        if channel.linger_task is not None and not channel.linger_task.done():
            return

        async def _linger() -> None:
            try:
                await asyncio.sleep(self._idle_linger_seconds)
                if not channel.subscribers and not channel.ended:
                    if self._channels.get(channel.key) is channel:
                        self._channels.pop(channel.key, None)
                    if channel.pump_task is not None and not channel.pump_task.done():
                        channel.pump_task.cancel()
            except asyncio.CancelledError:
                pass

        channel.linger_task = asyncio.create_task(_linger())

    async def reset_all_channels(self) -> int:
        """Tear down all active live audio channels (e.g. after WAN IP change) so listeners reconnect cleanly."""
        count = len(self._channels) + len(self._opening)
        self.network_resets += 1
        await self.shutdown()
        return count

    async def shutdown(self) -> None:
        tasks: list[asyncio.Task[Any]] = []
        for ch in list(self._channels.values()):
            ch.ended = True
            if ch.linger_task is not None and not ch.linger_task.done():
                ch.linger_task.cancel()
                tasks.append(ch.linger_task)
            if ch.pump_task is not None and not ch.pump_task.done():
                ch.pump_task.cancel()
                tasks.append(ch.pump_task)
            for sub_q in list(ch.subscribers):
                try:
                    sub_q.put_nowait(None)
                except asyncio.QueueFull:
                    pass
            ch.subscribers.clear()
        self._channels.clear()
        for open_task in list(self._opening.values()):
            if not open_task.done():
                open_task.cancel()
                tasks.append(open_task)
        self._opening.clear()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def stats(self) -> dict[str, int]:
        active = [ch for ch in self._channels.values() if not ch.ended]
        return {
            "activeChannels": len(active),
            "subscribers": sum(len(ch.subscribers) for ch in active),
            "ringBytes": sum(ch.ring_bytes for ch in active),
            "upstreamOpens": self.upstream_opens,
            "sharedJoins": self.shared_joins,
            "reconnects": self.reconnects,
            "stallRecoveries": self.stall_recoveries,
            "networkResets": self.network_resets,
        }


# ---------------------------------------------------------------------------
# 3. Direct VOD Range / Hot-Start Block Cache (MP4 moov + synchronized chunks)
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class CachedVodChunk:
    data: bytes
    status_code: int
    content_type: str
    content_range: str
    accept_ranges: str
    expires_at: float


class VodRangeBlockCache:
    """Bounded LRU RAM cache + singleflight for bounded VOD Range requests (MP4/Jellyfin)."""

    def __init__(
        self,
        *,
        max_bytes: int = DEFAULT_VOD_RANGE_CACHE_BYTES,
        max_entry_bytes: int = DEFAULT_VOD_RANGE_MAX_ENTRY_BYTES,
        max_full_entry_bytes: int = DEFAULT_VOD_FULL_MAX_ENTRY_BYTES,
        ttl_seconds: float = DEFAULT_VOD_RANGE_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_bytes = max(1024 * 1024, int(max_bytes))
        self.max_entry_bytes = max(64 * 1024, int(max_entry_bytes))
        self.max_full_entry_bytes = max(64 * 1024, int(max_full_entry_bytes))
        self.ttl_seconds = max(5.0, float(ttl_seconds))
        self._clock = clock

        self._entries: OrderedDict[tuple[str, str, str], CachedVodChunk] = OrderedDict()
        self._inflight: dict[tuple[str, str, str], asyncio.Task[tuple[CachedVodChunk | None, Any]]] = {}
        self._total_bytes: int = 0
        self.hits: int = 0
        self.misses: int = 0
        self.coalesced: int = 0
        self.bytes_saved: int = 0

    def is_cacheable_range_request(self, range_header: str) -> bool:
        """Return True when Range is a single bounded byte range <= max_entry_bytes."""
        m = _SINGLE_RANGE_RE.match((range_header or "").strip())
        if not m:
            return False
        start_s, end_s = m.group(1), m.group(2)
        if not start_s and end_s:
            return 0 < int(end_s) <= self.max_entry_bytes
        if start_s and end_s:
            start, end = int(start_s), int(end_s)
            return end >= start and (end - start + 1) <= self.max_entry_bytes
        return False

    def _prune_expired(self, now: float) -> None:
        expired = [k for k, v in self._entries.items() if v.expires_at <= now]
        for k in expired:
            entry = self._entries.pop(k, None)
            if entry is not None:
                self._total_bytes = max(0, self._total_bytes - len(entry.data))

    def get(self, key: tuple[str, str, str]) -> CachedVodChunk | None:
        now = self._clock()
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.expires_at <= now:
            self._entries.pop(key, None)
            self._total_bytes = max(0, self._total_bytes - len(entry.data))
            return None
        self._entries.move_to_end(key)
        return entry

    def put(self, key: tuple[str, str, str], chunk: CachedVodChunk) -> bool:
        size = len(chunk.data)
        limit = self.max_entry_bytes if chunk.status_code == 206 else self.max_full_entry_bytes
        if size <= 0 or size > limit or size > self._max_bytes:
            return False
        now = self._clock()
        self._prune_expired(now)
        old = self._entries.pop(key, None)
        if old is not None:
            self._total_bytes = max(0, self._total_bytes - len(old.data))
        while self._entries and (self._total_bytes + size > self._max_bytes):
            _, evicted = self._entries.popitem(last=False)
            self._total_bytes = max(0, self._total_bytes - len(evicted.data))
        self._entries[key] = chunk
        self._entries.move_to_end(key)
        self._total_bytes += size
        return True

    async def get_or_fetch(
        self,
        key: tuple[str, str, str],
        fetcher: Callable[[], Awaitable[tuple[CachedVodChunk | None, Any]]],
    ) -> tuple[CachedVodChunk | None, Any, bool]:
        cached = self.get(key)
        if cached is not None:
            self.hits += 1
            self.bytes_saved += len(cached.data)
            return cached, None, True

        existing = self._inflight.get(key)
        if existing is not None:
            self.coalesced += 1
            chunk, passthrough = await asyncio.shield(existing)
            if chunk is not None:
                self.hits += 1
                self.bytes_saved += len(chunk.data)
                return chunk, None, True
            if passthrough is not None and hasattr(passthrough, "body_iterator"):
                # Never share a one-shot StreamingResponse iterator across waiters; fetch independently.
                _, fresh_passthrough = await fetcher()
                return None, fresh_passthrough, False
            return None, passthrough, False

        self.misses += 1

        async def _run() -> tuple[CachedVodChunk | None, Any]:
            chunk, passthrough = await fetcher()
            if chunk is not None:
                self.put(key, chunk)
            return chunk, passthrough

        task = asyncio.create_task(_run())
        self._inflight[key] = task
        try:
            chunk, passthrough = await asyncio.shield(task)
            return chunk, passthrough, False
        finally:
            if self._inflight.get(key) is task:
                self._inflight.pop(key, None)

    def invalidate(self, key: tuple[str, ...]) -> bool:
        entry = self._entries.pop(key, None)
        if entry is None:
            return False
        self._total_bytes = max(0, self._total_bytes - len(entry.data))
        return True

    def invalidate_token(self, token: str) -> int:
        if not token:
            return 0
        matching = [k for k in self._entries if len(k) >= 2 and k[1] == token]
        removed = 0
        for k in matching:
            entry = self._entries.pop(k, None)
            if entry is not None:
                self._total_bytes = max(0, self._total_bytes - len(entry.data))
                removed += 1
        return removed

    def clear(self) -> int:
        count = len(self._entries)
        self._entries.clear()
        self._total_bytes = 0
        return count

    def stats(self) -> dict[str, int]:
        self._prune_expired(self._clock())
        return {
            "entries": len(self._entries),
            "bytes": self._total_bytes,
            "hits": self.hits,
            "misses": self.misses,
            "coalesced": self.coalesced,
            "bytesSaved": self.bytes_saved,
        }


# ---------------------------------------------------------------------------
# 4. Pre-Serialized JSON + ETag Cache & Local HLS Segment RAM Cache
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _SerializedJsonEntry:
    fingerprint: Any
    raw_bytes: bytes
    gzip_bytes: bytes | None
    etag: str


class SerializedJsonCache:
    """Caches compact UTF-8 JSON bytes + pre-compressed gzip bytes + strong ETag."""

    def __init__(self, *, max_entries: int = 256, gzip_min_bytes: int = 1024) -> None:
        self._max_entries = max(16, int(max_entries))
        self._gzip_min_bytes = max(256, int(gzip_min_bytes))
        self._entries: OrderedDict[str, _SerializedJsonEntry] = OrderedDict()
        self.hits: int = 0
        self.misses: int = 0

    def get_or_serialize(
        self,
        key: str,
        fingerprint: Any,
        build_payload: Callable[[], Any],
    ) -> tuple[bytes, str, bool]:
        raw_bytes, _gz, etag, from_cache = self.get_or_serialize_with_gzip(key, fingerprint, build_payload)
        return raw_bytes, etag, from_cache

    def get_or_serialize_with_gzip(
        self,
        key: str,
        fingerprint: Any,
        build_payload: Callable[[], Any],
    ) -> tuple[bytes, bytes | None, str, bool]:
        entry = self._entries.get(key)
        if entry is not None and entry.fingerprint == fingerprint:
            self._entries.move_to_end(key)
            self.hits += 1
            return entry.raw_bytes, entry.gzip_bytes, entry.etag, True

        self.misses += 1
        payload = build_payload()
        raw_bytes: bytes
        if _orjson is not None:
            try:
                raw_bytes = _orjson.dumps(payload, option=_orjson.OPT_NON_STR_KEYS)
            except TypeError:
                raw_bytes = json.dumps(
                    payload,
                    ensure_ascii=False,
                    allow_nan=False,
                    separators=(",", ":"),
                ).encode("utf-8")
        else:
            raw_bytes = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
        gz_bytes = gzip.compress(raw_bytes, compresslevel=5) if len(raw_bytes) >= self._gzip_min_bytes else None
        etag = f'"{hashlib.sha256(raw_bytes).hexdigest()[:20]}"'
        self._entries[key] = _SerializedJsonEntry(
            fingerprint=fingerprint,
            raw_bytes=raw_bytes,
            gzip_bytes=gz_bytes,
            etag=etag,
        )
        self._entries.move_to_end(key)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)
        return raw_bytes, gz_bytes, etag, False

    def clear(self) -> int:
        count = len(self._entries)
        self._entries.clear()
        return count

    def stats(self) -> dict[str, int]:
        return {
            "entries": len(self._entries),
            "bytes": sum(len(v.raw_bytes) for v in self._entries.values()),
            "hits": self.hits,
            "misses": self.misses,
        }


class LocalSegmentRamCache:
    """Non-blocking LRU RAM cache for local transcoder and Program Mixer `.ts` HLS segments."""

    def __init__(
        self,
        *,
        max_bytes: int = DEFAULT_LOCAL_SEG_CACHE_BYTES,
        max_item_bytes: int = DEFAULT_LOCAL_SEG_MAX_ITEM_BYTES,
    ) -> None:
        self._max_bytes = max(1024 * 1024, int(max_bytes))
        self._max_item_bytes = max(64 * 1024, int(max_item_bytes))
        self._entries: OrderedDict[tuple[str, int, int], bytes] = OrderedDict()
        self._total_bytes: int = 0
        self.hits: int = 0
        self.misses: int = 0

    async def read_segment(self, file_path: Path) -> bytes:
        """Read a local segment file with mtime+size keyed RAM caching and off-loop disk reads."""
        st = await asyncio.to_thread(file_path.stat)
        key = (str(file_path), int(st.st_mtime_ns), int(st.st_size))
        cached = self._entries.get(key)
        if cached is not None:
            self._entries.move_to_end(key)
            self.hits += 1
            return cached

        self.misses += 1
        data = await asyncio.to_thread(file_path.read_bytes)
        size = len(data)
        if 0 < size <= self._max_item_bytes and size <= self._max_bytes:
            while self._entries and (self._total_bytes + size > self._max_bytes):
                _, evicted = self._entries.popitem(last=False)
                self._total_bytes = max(0, self._total_bytes - len(evicted))
            self._entries[key] = data
            self._entries.move_to_end(key)
            self._total_bytes += size
        return data

    def invalidate(self, key: tuple[str, ...]) -> bool:
        entry = self._entries.pop(key, None)
        if entry is None:
            return False
        self._total_bytes = max(0, self._total_bytes - len(entry.data))
        return True

    def invalidate_token(self, token: str) -> int:
        if not token:
            return 0
        matching = [k for k in self._entries if len(k) >= 2 and k[1] == token]
        removed = 0
        for k in matching:
            entry = self._entries.pop(k, None)
            if entry is not None:
                self._total_bytes = max(0, self._total_bytes - len(entry.data))
                removed += 1
        return removed

    def clear(self) -> int:
        count = len(self._entries)
        self._entries.clear()
        self._total_bytes = 0
        return count

    def stats(self) -> dict[str, int]:
        return {
            "entries": len(self._entries),
            "bytes": self._total_bytes,
            "hits": self.hits,
            "misses": self.misses,
        }
