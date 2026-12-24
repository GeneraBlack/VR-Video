from __future__ import annotations

import asyncio
import gzip
import logging
import math
import os
import shutil
import tempfile
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Only compress genuinely compressible text/manifest/JSON payloads; NEVER waste CPU re-compressing
# already-compressed binary video/audio/image streams or buffering SSE event streams.
COMPRESSIBLE_CONTENT_TYPE_PREFIXES: tuple[str, ...] = (
    "application/json",
    "application/vnd.apple.mpegurl",
    "application/x-mpegurl",
    "application/javascript",
    "application/manifest+json",
    "application/xml",
    "image/svg+xml",
    "text/html",
    "text/plain",
    "text/css",
    "text/javascript",
    "text/vtt",
    "text/csv",
    "text/markdown",
)
NEVER_COMPRESS_PREFIXES: tuple[str, ...] = (
    "video/",
    "audio/",
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "application/octet-stream",
    "text/event-stream",
)

ROUTE_GROUPS: tuple[str, ...] = (
    "hls_proxy",
    "media_resolve",
    "transcode",
    "catalog_api",
    "other",
)

LATENCY_WINDOW_SECONDS = 300.0  # 5-minute rolling percentile window
LATENCY_MAX_SAMPLES_PER_GROUP = 512
THROUGHPUT_WINDOW_SECONDS = 10  # 10-second rolling Mbit/s meter
MAX_RECENT_ERRORS = 40
SLOW_REQUEST_LOG_THRESHOLD_MS = 1500.0


def is_compressible_content_type(raw_ct: str | None) -> bool:
    """Return True only for text/JSON/HLS-manifest types that actually benefit from gzip."""
    clean = (raw_ct or "").split(";", 1)[0].strip().lower()
    if not clean:
        return False
    if clean.startswith(NEVER_COMPRESS_PREFIXES):
        return False
    return clean.startswith(COMPRESSIBLE_CONTENT_TYPE_PREFIXES)


def classify_route_group(path: str) -> str:
    """Map an HTTP request path into a low-cardinality telemetry group (never leaks URLs/tokens)."""
    p = (path or "").strip()
    if p.startswith("/api/v1/hls/"):
        return "hls_proxy"
    if p.startswith(("/api/v1/transcode/",)) or (
        p.startswith("/api/v1/rooms/") and ("/program.m3u8" in p or "/program/" in p)
    ):
        return "transcode"
    if p.startswith(("/api/v1/s/", "/api/v1/m/", "/api/v1/dyn/", "/api/v1/r/", "/api/v1/live/")) or p == "/api/v1/r":
        return "media_resolve"
    if p.startswith("/api/v1/rooms/") and (
        "/s/" in p or "/pc/" in p or "/android/" in p or "/ios/" in p
    ):
        return "media_resolve"
    if p.startswith(
        (
            "/api/v1/config.json",
            "/api/v1/catalog.json",
            "/api/v1/server-lists/",
            "/api/v1/search",
            "/api/v1/series",
            "/api/v1/radio/",
            "/api/v1/thumb/",
            "/api/v1/subs/",
            "/api/v1/community",
        )
    ) or (p.startswith("/api/v1/rooms/") and p.endswith("/state.json")):
        return "catalog_api"
    return "other"


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 1)
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    lo = math.floor(k)
    hi = min(len(sorted_vals) - 1, math.ceil(k))
    if lo == hi:
        return round(sorted_vals[lo], 1)
    frac = k - lo
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac, 1)


@dataclass(slots=True)
class _ErrorRecord:
    key: tuple[str, int, str, str]
    source: str
    status_code: int
    host: str
    message: str
    count: int
    first_seen_unix: float
    last_seen_unix: float


class ServerTelemetry:
    """Lightweight privacy-safe live server telemetry: latencies, throughput, errors & container health.

    Stores ZERO client IPs, ZERO usernames, and ZERO secret query parameters/tokens.
    """

    def __init__(self, *, clock=time.monotonic, wall_clock=time.time) -> None:
        self._clock = clock
        self._wall_clock = wall_clock
        self._started_mono: float = self._clock()
        self._started_unix: float = self._wall_clock()

        self._latencies: dict[str, deque[tuple[float, float]]] = {
            grp: deque(maxlen=LATENCY_MAX_SAMPLES_PER_GROUP) for grp in ROUTE_GROUPS
        }
        self._request_counts: dict[str, int] = {grp: 0 for grp in ROUTE_GROUPS}
        self._status_counts: dict[str, int] = {
            "2xx": 0,
            "304": 0,
            "3xx": 0,
            "4xx": 0,
            "5xx": 0,
            "502": 0,
            "429": 0,
        }
        self._recent_requests: deque[tuple[float, int]] = deque(maxlen=4096)

        self.active_streams: int = 0
        self.total_requests: int = 0
        self.total_egress_bytes: int = 0
        self._egress_buckets: deque[list[int]] = deque(maxlen=60)  # [unix_sec, bytes]

        self._errors: dict[tuple[str, int, str, str], _ErrorRecord] = {}
        self.event_loop_lag_ms: float = 0.0
        self._loop_lag_samples: deque[tuple[float, float]] = deque(maxlen=180)

        self._prev_cpu_time: float = self._read_process_cpu_seconds()
        self._prev_cpu_mono: float = self._clock()
        self._last_cpu_pct: float = 0.0

    @staticmethod
    def _read_process_cpu_seconds() -> float:
        try:
            t = os.times()
            return float(t.user + t.system)
        except Exception:
            return 0.0

    def record_egress_bytes(self, nbytes: int) -> None:
        if nbytes <= 0:
            return
        self.total_egress_bytes += nbytes
        sec = int(self._clock())
        if self._egress_buckets and self._egress_buckets[-1][0] == sec:
            self._egress_buckets[-1][1] += nbytes
        else:
            self._egress_buckets.append([sec, nbytes])

    def current_egress_mbps(self) -> float:
        now_sec = int(self._clock())
        cutoff = now_sec - THROUGHPUT_WINDOW_SECONDS
        total_bytes = sum(b for s, b in self._egress_buckets if s > cutoff)
        if total_bytes <= 0:
            return 0.0
        return round((total_bytes * 8.0) / (THROUGHPUT_WINDOW_SECONDS * 1_000_000.0), 2)

    def record_request(self, route_group: str, status_code: int, duration_ms: float) -> None:
        grp = route_group if route_group in self._latencies else "other"
        now = self._clock()
        self.total_requests += 1
        self._request_counts[grp] += 1
        self._latencies[grp].append((now, max(0.0, float(duration_ms))))
        self._recent_requests.append((now, int(status_code)))

        if status_code == 304:
            self._status_counts["304"] += 1
        elif 200 <= status_code < 300:
            self._status_counts["2xx"] += 1
        elif 300 <= status_code < 400:
            self._status_counts["3xx"] += 1
        elif 400 <= status_code < 500:
            self._status_counts["4xx"] += 1
            if status_code == 429:
                self._status_counts["429"] += 1
        elif status_code >= 500:
            self._status_counts["5xx"] += 1
            if status_code == 502:
                self._status_counts["502"] += 1

    def record_error(
        self,
        *,
        source: str,
        status_code: int,
        message: str,
        url_or_host: str = "",
    ) -> None:
        """Record a privacy-safe grouped upstream/server error into the bounded RAM ringbuffer."""
        clean_src = (source or "backend").strip().lower()[:32]
        clean_msg = " ".join((message or "Unknown error").split())[:180]
        host = ""
        raw_h = (url_or_host or "").strip()
        if raw_h:
            if "://" in raw_h:
                try:
                    host = (urlparse(raw_h).hostname or "").lower()[:96]
                except ValueError:
                    host = ""
            else:
                host = raw_h.split("/", 1)[0].split("?", 1)[0].lower()[:96]
        key = (clean_src, int(status_code), host, clean_msg)
        now_unix = self._wall_clock()
        existing = self._errors.get(key)
        if existing is not None:
            existing.count += 1
            existing.last_seen_unix = now_unix
            return
        if len(self._errors) >= MAX_RECENT_ERRORS:
            oldest_key = min(self._errors.items(), key=lambda kv: kv[1].last_seen_unix)[0]
            self._errors.pop(oldest_key, None)
        self._errors[key] = _ErrorRecord(
            key=key,
            source=clean_src,
            status_code=int(status_code),
            host=host,
            message=clean_msg,
            count=1,
            first_seen_unix=now_unix,
            last_seen_unix=now_unix,
        )

    def clear_errors(self) -> int:
        n = len(self._errors)
        self._errors.clear()
        return n

    def record_loop_lag(self, lag_ms: float) -> None:
        val = max(0.0, round(float(lag_ms), 2))
        self.event_loop_lag_ms = val
        self._loop_lag_samples.append((self._clock(), val))

    def _compute_cpu_percent(self) -> float:
        now_mono = self._clock()
        dt = now_mono - self._prev_cpu_mono
        if dt < 0.25:
            return self._last_cpu_pct
        now_cpu = self._read_process_cpu_seconds()
        dcpu = max(0.0, now_cpu - self._prev_cpu_time)
        self._prev_cpu_mono = now_mono
        self._prev_cpu_time = now_cpu
        self._last_cpu_pct = round(min(100.0 * (os.cpu_count() or 1), (dcpu / dt) * 100.0), 1)
        return self._last_cpu_pct

    @staticmethod
    def _read_linux_memory() -> tuple[int, int]:
        """Return (rss_or_cgroup_bytes, cgroup_limit_bytes) on Linux containers; (0, 0) otherwise."""
        rss_bytes = 0
        limit_bytes = 0
        # cgroup v2 current & max memory
        try:
            cur_p = Path("/sys/fs/cgroup/memory.current")
            if cur_p.is_file():
                rss_bytes = int(cur_p.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            pass
        try:
            max_p = Path("/sys/fs/cgroup/memory.max")
            if max_p.is_file():
                raw_max = max_p.read_text(encoding="utf-8").strip()
                if raw_max.isdigit():
                    limit_bytes = int(raw_max)
        except (OSError, ValueError):
            pass
        if rss_bytes == 0:
            try:
                status_p = Path("/proc/self/status")
                if status_p.is_file():
                    for line in status_p.read_text(encoding="utf-8").splitlines():
                        if line.startswith("VmRSS:"):
                            parts = line.split()
                            if len(parts) >= 2 and parts[1].isdigit():
                                rss_bytes = int(parts[1]) * 1024
                            break
            except (OSError, ValueError):
                pass
        return rss_bytes, limit_bytes

    @staticmethod
    def _read_open_fds() -> int:
        try:
            fd_dir = Path("/proc/self/fd")
            if fd_dir.is_dir():
                return sum(1 for _ in fd_dir.iterdir())
        except OSError:
            pass
        return 0

    def collect_system_health(self, tmp_dir: Path | None = None) -> dict[str, Any]:
        now = self._clock()
        cutoff_5m = now - LATENCY_WINDOW_SECONDS
        recent_lags = [v for ts, v in self._loop_lag_samples if ts >= cutoff_5m]
        max_lag_5m = round(max(recent_lags), 1) if recent_lags else round(self.event_loop_lag_ms, 1)

        mem_bytes, mem_limit = self._read_linux_memory()
        open_fds = self._read_open_fds()
        target_tmp = tmp_dir if (tmp_dir is not None and tmp_dir.exists()) else Path(tempfile.gettempdir())
        tmp_used = 0
        tmp_total = 0
        try:
            du = shutil.disk_usage(str(target_tmp))
            tmp_used = int(du.used)
            tmp_total = int(du.total)
        except OSError:
            pass

        return {
            "uptimeSeconds": max(0, int(now - self._started_mono)),
            "startedAtUnix": int(self._started_unix),
            "memoryBytes": mem_bytes,
            "memoryLimitBytes": mem_limit,
            "cpuPercent": self._compute_cpu_percent(),
            "openFds": open_fds,
            "eventLoopLagMs": round(self.event_loop_lag_ms, 1),
            "eventLoopLagMax5mMs": max_lag_5m,
            "tmpUsedBytes": tmp_used,
            "tmpTotalBytes": tmp_total,
        }

    def snapshot(
        self,
        *,
        hls_stats: dict[str, int],
        vod_stats: dict[str, int],
        local_seg_stats: dict[str, int],
        radio_hub_stats: dict[str, int],
        dns_stats: dict[str, int],
        json_stats: dict[str, int],
        sse_clients: int,
        active_transcodes: int,
        active_program_mixers: int,
        probe_cache_entries: int,
        tmp_dir: Path | None = None,
    ) -> dict[str, Any]:
        now = self._clock()
        cutoff_5m = now - LATENCY_WINDOW_SECONDS
        cutoff_1m = now - 60.0

        latency_by_group: dict[str, dict[str, Any]] = {}
        for grp in ROUTE_GROUPS:
            samples = [ms for ts, ms in self._latencies[grp] if ts >= cutoff_5m]
            samples.sort()
            latency_by_group[grp] = {
                "count5m": len(samples),
                "total": self._request_counts[grp],
                "p50Ms": _percentile(samples, 50.0),
                "p95Ms": _percentile(samples, 95.0),
                "p99Ms": _percentile(samples, 99.0),
            }

        recent_5m = [st for ts, st in self._recent_requests if ts >= cutoff_5m]
        req_1m = sum(1 for ts, _ in self._recent_requests if ts >= cutoff_1m)
        err_5m = sum(1 for st in recent_5m if st >= 500)
        err_rate_5m = round((err_5m / len(recent_5m)) * 100.0, 2) if recent_5m else 0.0

        total_saved_bytes = int(hls_stats.get("bytesSaved", 0)) + int(vod_stats.get("bytesSaved", 0))
        egress_bytes = self.total_egress_bytes
        upstream_bytes_est = max(0, egress_bytes - total_saved_bytes)
        if egress_bytes > 0 and total_saved_bytes > 0:
            offload_factor = round(egress_bytes / max(1, upstream_bytes_est), 2)
            bandwidth_saved_pct = round(min(99.9, (total_saved_bytes / max(1, egress_bytes)) * 100.0), 1)
        else:
            offload_factor = 1.0
            bandwidth_saved_pct = 0.0

        def _hit_rate(hits: int, misses: int) -> float:
            tot = hits + misses
            return round((hits / tot) * 100.0, 1) if tot > 0 else 0.0

        sorted_errors = sorted(
            self._errors.values(),
            key=lambda e: e.last_seen_unix,
            reverse=True,
        )[:25]
        recent_errors = [
            {
                "source": e.source,
                "statusCode": e.status_code,
                "host": e.host,
                "message": e.message,
                "count": e.count,
                "firstSeenUnix": int(e.first_seen_unix),
                "lastSeenUnix": int(e.last_seen_unix),
            }
            for e in sorted_errors
        ]

        return {
            "live": {
                "activeStreams": self.active_streams,
                "sseClients": int(sse_clients),
                "activeTranscodes": int(active_transcodes),
                "activeProgramMixers": int(active_program_mixers),
                "requestsPerMin": req_1m,
                "totalRequests": self.total_requests,
                "errorRate5mPct": err_rate_5m,
                "egressMbps": self.current_egress_mbps(),
                "totalEgressBytes": egress_bytes,
                "totalSavedBytes": total_saved_bytes,
                "bandwidthSavedPct": bandwidth_saved_pct,
                "offloadFactor": offload_factor,
            },
            "statusCounts": dict(self._status_counts),
            "latency": latency_by_group,
            "caches": {
                "hls": {
                    **hls_stats,
                    "hitRatePct": _hit_rate(hls_stats.get("hits", 0), hls_stats.get("misses", 0)),
                },
                "vodRange": {
                    **vod_stats,
                    "hitRatePct": _hit_rate(vod_stats.get("hits", 0), vod_stats.get("misses", 0)),
                },
                "localSegments": {
                    **local_seg_stats,
                    "hitRatePct": _hit_rate(local_seg_stats.get("hits", 0), local_seg_stats.get("misses", 0)),
                },
                "radioFanout": dict(radio_hub_stats),
                "dns": {
                    **dns_stats,
                    "hitRatePct": _hit_rate(dns_stats.get("hits", 0), dns_stats.get("misses", 0)),
                },
                "json": {
                    **json_stats,
                    "hitRatePct": _hit_rate(json_stats.get("hits", 0), json_stats.get("misses", 0)),
                },
                "probeEntries": int(probe_cache_entries),
            },
            "system": self.collect_system_health(tmp_dir=tmp_dir),
            "recentErrors": recent_errors,
        }


# ---------------------------------------------------------------------------
# Pure-ASGI Middlewares (zero BaseHTTPMiddleware streaming overhead!)
# ---------------------------------------------------------------------------


class SelectiveGZipMiddleware:
    """Fast pure-ASGI GZip middleware that compresses ONLY text/JSON/M3U8 payloads at level 4.

    Never wastes CPU re-compressing video/audio/image streams or buffering SSE event streams.
    """

    def __init__(self, app: Any, *, minimum_size: int = 1024, compresslevel: int = 4) -> None:
        self.app = app
        self.minimum_size = max(256, int(minimum_size))
        self.compresslevel = max(1, min(9, int(compresslevel)))

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method") or "GET").upper()
        if method == "HEAD":
            await self.app(scope, receive, send)
            return

        accept_enc = ""
        for k, v in scope.get("headers") or ():
            if k.lower() == b"accept-encoding":
                accept_enc = v.decode("latin-1", errors="ignore").lower()
                break
        if "gzip" not in accept_enc:
            await self.app(scope, receive, send)
            return

        start_msg: dict[str, Any] | None = None
        should_compress = False
        buffered_chunks: list[bytes] = []

        async def _send_wrapper(message: dict[str, Any]) -> None:
            nonlocal start_msg, should_compress
            msg_type = message.get("type")

            if msg_type == "http.response.start":
                status = int(message.get("status", 200))
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers") or [])
                ct = ""
                has_ce = False
                declared_len: int | None = None
                for hk, hv in raw_headers:
                    hkl = hk.lower()
                    if hkl == b"content-type":
                        ct = hv.decode("latin-1", errors="ignore")
                    elif hkl == b"content-encoding":
                        has_ce = True
                    elif hkl == b"content-length":
                        try:
                            declared_len = int(hv.decode("latin-1").strip())
                        except ValueError:
                            declared_len = None

                if (
                    status not in (204, 304)
                    and not has_ce
                    and is_compressible_content_type(ct)
                    and (declared_len is None or declared_len >= self.minimum_size)
                ):
                    should_compress = True
                    start_msg = message
                    return

                should_compress = False
                await send(message)
                return

            if msg_type == "http.response.body" and should_compress and start_msg is not None:
                body = message.get("body") or b""
                more_body = bool(message.get("more_body", False))
                if body:
                    buffered_chunks.append(body)
                if more_body:
                    return

                full_body = b"".join(buffered_chunks)
                buffered_chunks.clear()
                orig_headers = list(start_msg.get("headers") or [])
                if len(full_body) < self.minimum_size:
                    await send(start_msg)
                    await send({"type": "http.response.body", "body": full_body, "more_body": False})
                    start_msg = None
                    return

                compressed = gzip.compress(full_body, compresslevel=self.compresslevel)
                new_headers: list[tuple[bytes, bytes]] = []
                has_vary = False
                for hk, hv in orig_headers:
                    hkl = hk.lower()
                    if hkl == b"content-length":
                        continue
                    if hkl == b"vary":
                        has_vary = True
                        val = hv.decode("latin-1", errors="ignore")
                        if "accept-encoding" not in val.lower():
                            hv = f"{val}, Accept-Encoding".encode("latin-1")
                    new_headers.append((hk, hv))
                new_headers.append((b"content-encoding", b"gzip"))
                new_headers.append((b"content-length", str(len(compressed)).encode("latin-1")))
                if not has_vary:
                    new_headers.append((b"vary", b"Accept-Encoding"))

                await send(
                    {
                        "type": "http.response.start",
                        "status": start_msg["status"],
                        "headers": new_headers,
                    }
                )
                await send({"type": "http.response.body", "body": compressed, "more_body": False})
                start_msg = None
                return

            await send(message)

        await self.app(scope, receive, _send_wrapper)


class TelemetryMiddleware:
    """Pure-ASGI zero-copy telemetry middleware tracking latencies, status codes, egress & active streams."""

    def __init__(self, app: Any, telemetry: ServerTelemetry) -> None:
        self.app = app
        self.telemetry = telemetry

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path") or "/")
        method = str(scope.get("method") or "GET").upper()
        group = classify_route_group(path)
        is_stream_group = group in ("hls_proxy", "media_resolve", "transcode")
        is_sse = path.endswith("/events")

        start_mono = time.monotonic()
        status_code = 500
        first_byte_recorded = False
        first_byte_ms = 0.0

        if is_stream_group:
            self.telemetry.active_streams += 1

        async def _send_wrapper(message: dict[str, Any]) -> None:
            nonlocal status_code, first_byte_recorded, first_byte_ms
            msg_type = message.get("type")
            if msg_type == "http.response.start":
                status_code = int(message.get("status", 200))
                if not first_byte_recorded:
                    first_byte_recorded = True
                    first_byte_ms = (time.monotonic() - start_mono) * 1000.0
            elif msg_type == "http.response.body":
                body = message.get("body")
                if body:
                    self.telemetry.record_egress_bytes(len(body))
            await send(message)

        try:
            await self.app(scope, receive, _send_wrapper)
        except Exception as exc:
            status_code = 500
            self.telemetry.record_error(
                source=group,
                status_code=500,
                message=f"Unhandled {type(exc).__name__}",
            )
            raise
        finally:
            if is_stream_group:
                self.telemetry.active_streams = max(0, self.telemetry.active_streams - 1)
            elapsed_ms = first_byte_ms if (is_stream_group or is_sse) and first_byte_recorded else (
                (time.monotonic() - start_mono) * 1000.0
            )
            self.telemetry.record_request(group, status_code, elapsed_ms)
            if status_code >= 500:
                logger.warning("HTTP %d %s %s (%.1fms)", status_code, method, path, elapsed_ms)
            elif not is_sse and not is_stream_group and elapsed_ms >= SLOW_REQUEST_LOG_THRESHOLD_MS:
                logger.info("Slow HTTP %d %s %s (%.1fms)", status_code, method, path, elapsed_ms)
