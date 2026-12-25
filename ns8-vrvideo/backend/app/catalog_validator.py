from __future__ import annotations

import asyncio
import csv
import gzip
import hashlib
import io
import json
import logging
import os
import re
import tempfile
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

try:
    import orjson as _orjson
except ImportError:  # pragma: no cover
    _orjson = None  # type: ignore[assignment]

from .models import MediaType, ServerSettings
from .resolver import (
    ExtractionError,
    MediaResolver,
    is_direct_media_url,
    redact_secrets,
)
from .security import UnsafeUrlError, validate_external_url_async
from .store import StateStore
from .transcoder import TranscodeError, TranscodeManager

logger = logging.getLogger(__name__)

VALIDATION_CACHE_FILENAME = "server-lists-validation-cache.json.gz"
VALIDATION_CACHE_VERSION = 1
VALIDATION_PASSED_RECHECK_SECONDS = 7 * 24 * 3600.0
VALIDATION_FAILED_RECHECK_SECONDS = 24 * 3600.0
VALIDATION_CHECK_CONCURRENCY = 2
VALIDATION_MAX_WORKERS = 8
VALIDATION_HARD_TIMEOUT_SECONDS = 45.0
VALIDATION_STALL_THRESHOLD_SECONDS = 120.0
VALIDATION_LOOP_IDLE_SLEEP_SECONDS = 30.0
VALIDATION_POLITE_DELAY_SECONDS = 0.25
VALIDATION_FLUSH_EVERY_N = 20
VALIDATION_FLUSH_INTERVAL_SECONDS = 45.0
VALIDATION_MAX_CACHE_ENTRIES = 150_000
VALIDATION_RESOLVE_TIMEOUT_SECONDS = 25.0
VALIDATION_RATE_WINDOW_SECONDS = 300.0
VALIDATION_LOG_EVERY_N = 50
VALIDATION_LOG_INTERVAL_SECONDS = 300.0
_REDACTED_QUERY_KEYS: frozenset[str] = frozenset(
    {"api_key", "apikey", "token", "x-emby-token", "x-plex-token", "password"}
)
_SUBSONIC_AUTH_KEYS: frozenset[str] = frozenset({"u", "t", "s", "p"})

SourceValidationStatus = Literal["waiting", "passed", "failed"]
VALID_REPORT_STATUSES: tuple[str, ...] = ("failed", "passed", "waiting", "all")
VALID_REPORT_FORMATS: tuple[str, ...] = ("markdown", "csv", "json")
_PRIVATE_SERVER_KINDS: frozenset[str] = frozenset({"jellyfin", "plex", "subsonic", "xtream"})
_STATUS_SORT_ORDER: dict[str, int] = {"failed": 0, "waiting": 1, "passed": 2}
_REPORT_MIME_TYPES: dict[str, str] = {
    "markdown": "text/markdown; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
}
_REPORT_EXTENSIONS: dict[str, str] = {
    "markdown": "md",
    "csv": "csv",
    "json": "json",
}


def _escape_markdown_cell(value: Any) -> str:
    """Sanitize text for single-line Markdown table cells with escaped pipes."""
    clean = str(value or "").replace("\r\n", " ").replace("\r", " ").replace("\n", " ").strip()
    return clean.replace("|", "\\|")


def _format_utc_iso(timestamp: float) -> str:
    """Format a Unix epoch timestamp as UTC ISO-8601 `YYYY-MM-DDTHH:MM:SSZ` (or empty string)."""
    if timestamp <= 0.0:
        return ""
    return datetime.fromtimestamp(float(timestamp), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_list_metadata_map(raw: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Normalize `{listId: {title, kind, sourceUrl}}` while stripping private server URLs and secrets."""
    normalized: dict[str, dict[str, str]] = {}
    for lid, meta in raw.items():
        clean_id = str(lid or "").strip()
        if not clean_id or not isinstance(meta, dict):
            continue
        kind = str(meta.get("kind") or "").strip().lower()
        title = str(meta.get("title") or "").strip()
        raw_url = str(meta.get("sourceUrl") or "").strip()
        source_url = "" if kind in _PRIVATE_SERVER_KINDS else (canonicalize_validation_url(raw_url) if raw_url else "")
        normalized[clean_id] = {
            "title": title,
            "kind": kind,
            "sourceUrl": source_url,
        }
    return normalized


def _write_validation_cache_atomic(cache_path: Path, payload: dict[str, Any]) -> None:
    """Serialize validation cache payload (orjson if available) and write gzipped file atomically."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if _orjson is not None:
        raw_json = _orjson.dumps(payload, option=_orjson.OPT_NON_STR_KEYS)
    else:
        raw_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        dir=str(cache_path.parent),
        prefix=".tmp-sl-val-",
        suffix=".json.gz",
    )
    fd_owned = True
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        fd_owned = False
        with os.fdopen(fd, "wb") as raw_handle:
            with gzip.GzipFile(fileobj=raw_handle, mode="wb", compresslevel=3) as gz:
                gz.write(raw_json)
        os.replace(tmp_name, cache_path)
    except Exception:
        if fd_owned:
            try:
                os.close(fd)
            except OSError:
                pass
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        raise


def _build_and_write_validation_cache(
    cache_path: Path,
    records_snapshot: dict[str, SourceValidationRecord],
    saved_at_unix: float,
) -> None:
    """Build compact validation cache payload from a shallow record snapshot and persist atomically."""
    payload: dict[str, Any] = {
        "version": VALIDATION_CACHE_VERSION,
        "savedAtUnix": saved_at_unix,
        "records": {key: rec.to_json_dict() for key, rec in records_snapshot.items()},
    }
    _write_validation_cache_atomic(cache_path, payload)


class _TransientValidationSkip(RuntimeError):
    """Raised when probing cannot execute cleanly right now (e.g., missing ffprobe or HTTP 429)."""

    def __init__(self, reason: str, *, cooldown_seconds: float = 300.0) -> None:
        super().__init__(reason)
        self.cooldown_seconds = max(10.0, float(cooldown_seconds))


def canonicalize_validation_url(url: str) -> str:
    """Return a secret-free canonical URL string stable across restarts and Subsonic salt rotations."""
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return raw[:2048]

    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path or ""
    query_str = ""
    if parts.query:
        params = parse_qsl(parts.query, keep_blank_values=True)
        lower_keys = {k.lower() for k, _ in params}
        is_subsonic_rest = "/rest/" in path.lower() and (
            "u" in lower_keys and ("t" in lower_keys or "p" in lower_keys)
        )
        has_user_pass_query = "username" in lower_keys and "password" in lower_keys
        redact_keys = (
            _REDACTED_QUERY_KEYS
            | (_SUBSONIC_AUTH_KEYS if is_subsonic_rest else frozenset())
            | ({"username"} if has_user_pass_query else frozenset())
        )
        kept = [(k, v) for k, v in params if k.lower() not in redact_keys]
        query_str = urlencode(kept, doseq=True)
    return urlunsplit((scheme, netloc, path, query_str, ""))[:2048]


def compute_validation_key(url: str) -> str:
    """Compute a stable 24-hex validation cache key from a canonicalized media URL."""
    canonical = canonicalize_validation_url(url)
    if not canonical:
        return ""
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True, slots=True)
class ValidationTarget:
    """One deduplicated catalog stream target scheduled for media probe validation."""

    key: str
    url: str
    title: str
    list_id: str
    media_type: MediaType
    source_kind: str


@dataclass(slots=True)
class SourceValidationRecord:
    """Persisted media validation verdict for one catalog stream."""

    status: Literal["passed", "failed"]
    checked_at: float
    has_video: bool = False
    has_audio: bool = False
    video_codec: str = ""
    audio_codec: str = ""
    reason: str = ""

    def to_json_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "s": 1 if self.status == "passed" else 0,
            "t": round(float(self.checked_at), 1),
            "v": 1 if self.has_video else 0,
            "a": 1 if self.has_audio else 0,
        }
        if self.video_codec:
            out["vc"] = self.video_codec[:24]
        if self.audio_codec:
            out["ac"] = self.audio_codec[:24]
        if self.reason:
            out["r"] = self.reason[:120]
        return out

    @classmethod
    def from_json_dict(cls, raw: dict[str, Any]) -> SourceValidationRecord | None:
        if not isinstance(raw, dict):
            return None
        s_raw = raw.get("s")
        if s_raw in (1, True, "passed"):
            status: Literal["passed", "failed"] = "passed"
        elif s_raw in (0, False, "failed"):
            status = "failed"
        else:
            return None
        try:
            checked_at = max(0.0, float(raw.get("t") or raw.get("checkedAt") or 0.0))
        except (TypeError, ValueError):
            checked_at = 0.0
        return cls(
            status=status,
            checked_at=checked_at,
            has_video=bool(raw.get("v") if "v" in raw else raw.get("hasVideo")),
            has_audio=bool(raw.get("a") if "a" in raw else raw.get("hasAudio")),
            video_codec=str(raw.get("vc") or raw.get("videoCodec") or "")[:24],
            audio_codec=str(raw.get("ac") or raw.get("audioCodec") or "")[:24],
            reason=str(raw.get("r") or raw.get("reason") or "")[:120],
        )


def evaluate_probe_streams(
    *,
    media_type: MediaType,
    video_codec: str,
    audio_codec: str,
) -> tuple[Literal["passed", "failed"], str]:
    """Verify required media tracks: audio-only needs audio; video/live needs both video and audio."""
    has_video = bool(str(video_codec or "").strip())
    has_audio = bool(str(audio_codec or "").strip())
    if media_type == "audio":
        if has_audio:
            return "passed", ""
        return "failed", "Missing audio stream"

    if has_video and has_audio:
        return "passed", ""
    if not has_video and not has_audio:
        return "failed", "No video or audio streams found"
    if not has_video:
        return "failed", "Missing video stream"
    return "failed", "Missing audio stream"


class CatalogSourceValidator:
    """Gentle, restart/update-safe background validator verifying that server-list streams deliver video & audio."""

    def __init__(
        self,
        store: StateStore,
        resolver: MediaResolver,
        transcode_manager: TranscodeManager,
        *,
        http_client: httpx.AsyncClient | None = None,
        passed_ttl_seconds: float = VALIDATION_PASSED_RECHECK_SECONDS,
        failed_ttl_seconds: float = VALIDATION_FAILED_RECHECK_SECONDS,
        check_delay_seconds: float = VALIDATION_POLITE_DELAY_SECONDS,
        max_concurrency: int = VALIDATION_CHECK_CONCURRENCY,
        hard_timeout_seconds: float = VALIDATION_HARD_TIMEOUT_SECONDS,
        stall_threshold_seconds: float = VALIDATION_STALL_THRESHOLD_SECONDS,
        enabled: bool = True,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.resolver = resolver
        self.transcode_manager = transcode_manager
        self._http_client = http_client
        self._passed_ttl_seconds = max(60.0, float(passed_ttl_seconds))
        self._failed_ttl_seconds = max(30.0, float(failed_ttl_seconds))
        self._check_delay_seconds = max(0.0, min(5.0, float(check_delay_seconds)))
        self._workers = max(1, min(int(max_concurrency), VALIDATION_MAX_WORKERS))
        self._max_concurrency = self._workers
        self._hard_timeout_seconds = max(0.05, float(hard_timeout_seconds))
        self._stall_threshold_seconds = max(0.05, float(stall_threshold_seconds))
        self._enabled = bool(enabled)
        self._paused = False
        self._clock = clock

        self._semaphore = asyncio.Semaphore(self._workers)
        self._records: dict[str, SourceValidationRecord] = {}
        self._passed_keys: set[str] = set()
        self._failed_keys: set[str] = set()

        self._targets_by_group: dict[str, list[ValidationTarget]] = {}
        self._targets_by_key: dict[str, ValidationTarget] = {}
        self._keys_by_list: dict[str, set[str]] = {}
        self._active_keys: set[str] = set()
        self._round_robin_keys: list[str] = []
        self._rr_cursor: int = 0

        self._inflight_keys: set[str] = set()
        self._active_items: dict[str, tuple[float, float, str, str]] = {}
        self._skip_until: dict[str, float] = {}
        self._dirty_count: int = 0
        self._last_flush_monotonic: float = time.monotonic()

        self._running: bool = False
        self._current_title: str = ""
        self._current_list_id: str = ""
        self._started_at: float = 0.0
        self._last_heartbeat_at: float = 0.0
        self._last_heartbeat_mono: float = 0.0
        self._last_completed_at: float = 0.0
        self._checked_this_session: int = 0
        self._watchdog_restarts: int = 0
        self._watchdog_timeouts: int = 0
        self._last_restart_at: float = 0.0
        self._last_restart_reason: str = ""
        self._last_error: str = ""

        self._recent_check_monos: deque[float] = deque()
        self._rate_window_start_mono: float = time.monotonic()
        self._last_progress_log_mono: float = time.monotonic()

        self._task_alive_getter: Callable[[], bool] | None = None
        self._list_titles: dict[str, str] = {}
        self._list_titles_getter: Callable[[], dict[str, str]] | None = None
        self._list_metadata: dict[str, dict[str, str]] = {}
        self._list_metadata_getter: Callable[[], dict[str, dict[str, Any]]] | None = None
        self._wakeup_event: asyncio.Event | None = None
        self._wakeup_loop: asyncio.AbstractEventLoop | None = None
        self._idle_waiters: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = set()
        self._flush_lock: asyncio.Lock | None = None
        self._flush_lock_loop: asyncio.AbstractEventLoop | None = None
        self._disk_write_lock = threading.Lock()
        self._pending_flush_task: asyncio.Task[bool] | None = None
        self._pending_flush_force: bool = False

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def set_task_alive_getter(self, getter: Callable[[], bool] | None) -> None:
        self._task_alive_getter = getter

    def set_list_titles_getter(self, getter: Callable[[], dict[str, str]] | None) -> None:
        self._list_titles_getter = getter

    def set_list_titles(self, titles: dict[str, str]) -> None:
        self._list_titles = {str(k): str(v) for k, v in titles.items() if k and v}

    def set_list_metadata_getter(self, getter: Callable[[], dict[str, dict[str, Any]]] | None) -> None:
        """Register a dynamic callback providing `{listId: {title, kind, sourceUrl}}` metadata."""
        self._list_metadata_getter = getter

    def set_list_metadata(self, metadata: dict[str, dict[str, Any]]) -> None:
        """Store normalized `{listId: {title, kind, sourceUrl}}` metadata (private URLs omitted, public URLs redacted)."""
        self._list_metadata = _normalize_list_metadata_map(metadata)

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def workers(self) -> int:
        return self._workers

    @property
    def hard_timeout_seconds(self) -> float:
        return self._hard_timeout_seconds

    @property
    def stall_threshold_seconds(self) -> float:
        return self._stall_threshold_seconds

    def _get_wakeup_event(self) -> asyncio.Event:
        loop = asyncio.get_running_loop()
        if self._wakeup_event is None or self._wakeup_loop is not loop:
            self._wakeup_event = asyncio.Event()
            self._wakeup_loop = loop
        return self._wakeup_event

    def _notify_wakeup(self) -> None:
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if self._wakeup_event is not None and self._wakeup_loop is not None:
            if running is self._wakeup_loop:
                self._wakeup_event.set()
            elif not self._wakeup_loop.is_closed():
                self._wakeup_loop.call_soon_threadsafe(self._wakeup_event.set)
        for loop, ev in list(self._idle_waiters):
            if loop.is_closed():
                continue
            if running is loop:
                ev.set()
            else:
                loop.call_soon_threadsafe(ev.set)

    async def _sleep_interruptible(self, timeout: float) -> None:
        loop = asyncio.get_running_loop()
        ev = asyncio.Event()
        entry = (loop, ev)
        self._idle_waiters.add(entry)
        try:
            await asyncio.wait_for(ev.wait(), timeout=max(0.01, float(timeout)))
        except asyncio.TimeoutError:
            pass
        finally:
            self._idle_waiters.discard(entry)

    def _touch_heartbeat(self) -> None:
        self._last_heartbeat_at = float(self._clock())
        self._last_heartbeat_mono = time.monotonic()

    def _refresh_current_item_fields(self) -> None:
        if not self._active_items:
            self._current_title = ""
            self._current_list_id = ""
            return
        oldest = min(self._active_items.values(), key=lambda item: item[1])
        self._current_title = oldest[2]
        self._current_list_id = oldest[3]

    def _record_check_timestamp(self) -> None:
        now_mono = time.monotonic()
        self._recent_check_monos.append(now_mono)
        cutoff = now_mono - VALIDATION_RATE_WINDOW_SECONDS
        while self._recent_check_monos and self._recent_check_monos[0] < cutoff:
            self._recent_check_monos.popleft()

    def _compute_rate_and_eta(self, waiting: int) -> tuple[float, int | None]:
        now_mono = time.monotonic()
        cutoff = now_mono - VALIDATION_RATE_WINDOW_SECONDS
        while self._recent_check_monos and self._recent_check_monos[0] < cutoff:
            self._recent_check_monos.popleft()
        if not self._recent_check_monos:
            return 0.0, None
        elapsed = min(VALIDATION_RATE_WINDOW_SECONDS, max(1.0, now_mono - self._rate_window_start_mono))
        rate = round(len(self._recent_check_monos) / (elapsed / 60.0), 1)
        if not self._enabled or self._paused or rate <= 0.0:
            return (0.0 if (not self._enabled or self._paused) else rate), None
        if waiting <= 0:
            return rate, 0
        eta_seconds = max(1, int(round((waiting / rate) * 60.0)))
        return rate, eta_seconds

    def apply_config(
        self,
        enabled: bool | None = None,
        workers: int | None = None,
        hard_timeout_seconds: float | None = None,
        stall_threshold_seconds: float | None = None,
        check_delay_ms: int | None = None,
    ) -> None:
        if enabled is not None:
            new_enabled = bool(enabled)
            if new_enabled and not self._enabled:
                self._rate_window_start_mono = time.monotonic()
                self._touch_heartbeat()
            self._enabled = new_enabled
        if workers is not None:
            self._workers = max(1, min(int(workers), VALIDATION_MAX_WORKERS))
            self._max_concurrency = self._workers
            if not self._active_items:
                self._semaphore = asyncio.Semaphore(self._workers)
        if hard_timeout_seconds is not None:
            self._hard_timeout_seconds = max(0.05, float(hard_timeout_seconds))
        if stall_threshold_seconds is not None:
            self._stall_threshold_seconds = max(0.05, float(stall_threshold_seconds))
        if check_delay_ms is not None:
            clamped_ms = max(0, min(int(check_delay_ms), 5000))
            self._check_delay_seconds = float(clamped_ms) / 1000.0
        self._notify_wakeup()

    configure = apply_config

    def apply_settings(self, settings: ServerSettings) -> None:
        self.apply_config(
            enabled=settings.validatorEnabled,
            workers=settings.validatorWorkers,
            hard_timeout_seconds=settings.validatorHardTimeoutSeconds,
            stall_threshold_seconds=settings.validatorStallThresholdSeconds,
            check_delay_ms=settings.validatorCheckDelayMs,
        )

    def pause(self) -> None:
        self._paused = True
        self._notify_wakeup()

    def resume(self) -> None:
        if self._paused:
            self._rate_window_start_mono = time.monotonic()
        self._paused = False
        self._touch_heartbeat()
        self._notify_wakeup()

    def record_error(self, message: str) -> None:
        clean = str(message or "").strip()
        if clean:
            self._last_error = clean[:200]

    def is_stalled(self, now: float | None = None) -> bool:
        if not self._enabled or self._paused:
            return False
        if not self._running and not self._active_items:
            return False
        if self._last_heartbeat_at <= 0.0:
            return False
        curr = float(self._clock()) if now is None else float(now)
        return (curr - self._last_heartbeat_at) > self._stall_threshold_seconds

    def handle_watchdog_restart(
        self,
        *,
        reason: str = "manual restart",
        cooldown_seconds: float = 3600.0,
    ) -> None:
        now = float(self._clock())
        for key in list(self._active_items.keys()) + list(self._inflight_keys):
            if key:
                self._skip_until[key] = now + max(10.0, float(cooldown_seconds))
        self._active_items.clear()
        self._inflight_keys.clear()
        self._running = False
        self._refresh_current_item_fields()
        self._watchdog_restarts += 1
        self._last_restart_at = now
        self._last_restart_reason = str(reason or "manual restart")[:200]
        self._touch_heartbeat()
        self._rate_window_start_mono = time.monotonic()
        self._schedule_background_flush(force=False)
        self._notify_wakeup()

    def _collect_failed_keys(self, list_id: str | None = None) -> list[str]:
        clean_list = str(list_id or "").strip()
        if clean_list and clean_list != "all":
            scope = self._keys_by_list.get(clean_list, set())
        else:
            scope = self._active_keys if self._active_keys else set(self._failed_keys)
        return [key for key in self._round_robin_keys if key in scope and key in self._failed_keys]

    def _reset_keys_to_waiting(self, keys: list[str], *, schedule_flush: bool = True) -> int:
        reset_count = 0
        for key in keys:
            removed = self._records.pop(key, None)
            self._failed_keys.discard(key)
            self._passed_keys.discard(key)
            self._skip_until.pop(key, None)
            if removed is not None:
                reset_count += 1
        if reset_count > 0:
            self._dirty_count += reset_count
            if schedule_flush:
                self._schedule_background_flush(force=False)
            self._notify_wakeup()
        return reset_count

    def reset_failed_to_waiting(self, list_id: str | None = None) -> int:
        """Reset failed verdicts back to `waiting` (optionally scoped to one `list_id`)."""
        clean_list = str(list_id or "").strip()
        if clean_list and clean_list != "all":
            scope = self._keys_by_list.get(clean_list, set())
            keys = [k for k in scope if k in self._failed_keys]
        else:
            keys = list(self._failed_keys)
        return self._reset_keys_to_waiting(keys)

    async def recheck_failed(
        self,
        settings: ServerSettings,
        *,
        max_checks: int = 25,
        list_id: str | None = None,
    ) -> dict[str, int]:
        """Reset failed entries to waiting and immediately re-probe up to `max_checks` of them."""
        failed_keys = self._collect_failed_keys(list_id)
        if not failed_keys:
            clean_list = str(list_id or "").strip()
            if clean_list and clean_list != "all":
                scope = self._keys_by_list.get(clean_list, set())
                failed_keys = [k for k in scope if k in self._failed_keys]
            else:
                failed_keys = list(self._failed_keys)
        reset_count = self._reset_keys_to_waiting(failed_keys, schedule_flush=False)
        if not failed_keys:
            return {"checked": 0, "passed": 0, "failed": 0, "skipped": 0, "reset": 0}
        report = await self.run_batch(
            settings,
            max_checks=max_checks,
            list_id=list_id,
            priority_keys=failed_keys,
        )
        if self._dirty_count > 0:
            await self.flush_to_disk_async(force=False)
        return {**report, "reset": reset_count}

    def _cache_file_path(self) -> Path:
        return self.store.data_dir / VALIDATION_CACHE_FILENAME

    def _set_record(self, key: str, rec: SourceValidationRecord) -> None:
        self._records[key] = rec
        if rec.status == "passed":
            self._passed_keys.add(key)
            self._failed_keys.discard(key)
        else:
            self._failed_keys.add(key)
            self._passed_keys.discard(key)

    def record_live_outcome(self, url: str, *, ok: bool, reason: str = "") -> bool:
        """Record an internal server-side resolve/proxy outcome for a known catalog target."""
        key = compute_validation_key(url)
        if not key or key not in self._targets_by_key:
            return False
        target = self._targets_by_key[key]
        now = float(self._clock())
        existing = self._records.get(key)
        safe_reason = ""
        if not ok:
            raw_reason = str(reason or "").replace("\r", " ").replace("\n", " ").strip()
            safe_reason = redact_secrets(raw_reason, ServerSettings())[:120]
            if not safe_reason:
                safe_reason = "Live stream playback failed"

        if ok:
            has_video = existing.has_video if existing is not None else (target.media_type != "audio")
            has_audio = existing.has_audio if existing is not None else True
            video_codec = existing.video_codec if existing is not None else ""
            audio_codec = existing.audio_codec if existing is not None else ""
        else:
            has_video = False
            has_audio = False
            video_codec = ""
            audio_codec = ""

        rec = SourceValidationRecord(
            status="passed" if ok else "failed",
            checked_at=now,
            has_video=has_video,
            has_audio=has_audio,
            video_codec=video_codec,
            audio_codec=audio_codec,
            reason=safe_reason,
        )
        self._set_record(key, rec)
        self._last_completed_at = now
        self._dirty_count += 1
        self._skip_until.pop(key, None)
        now_mono = time.monotonic()
        if (
            self._dirty_count >= VALIDATION_FLUSH_EVERY_N
            or (now_mono - self._last_flush_monotonic) >= VALIDATION_FLUSH_INTERVAL_SECONDS
        ):
            self._schedule_background_flush(force=False)
        return True

    def _trim_cache_if_needed(self) -> None:
        excess = len(self._records) - VALIDATION_MAX_CACHE_ENTRIES
        if excess <= 0:
            return
        inactive_oldest = sorted(
            ((rec.checked_at, key) for key, rec in self._records.items() if key not in self._active_keys),
            key=lambda pair: pair[0],
        )
        for _ts, key in inactive_oldest[:excess]:
            self._records.pop(key, None)
            self._passed_keys.discard(key)
            self._failed_keys.discard(key)
            excess -= 1
            if excess <= 0:
                return
        if excess > 0:
            oldest = sorted(
                ((rec.checked_at, key) for key, rec in self._records.items()),
                key=lambda pair: pair[0],
            )
            for _ts, key in oldest[:excess]:
                self._records.pop(key, None)
                self._passed_keys.discard(key)
                self._failed_keys.discard(key)

    def load_from_disk(self) -> int:
        """Restore persisted validation verdicts from gzipped JSON in `store.data_dir`."""
        cache_path = self._cache_file_path()
        if not cache_path.is_file():
            return 0
        try:
            with gzip.open(cache_path, "rb") as gz:
                raw_bytes = gz.read()
            if _orjson is not None:
                payload = _orjson.loads(raw_bytes)
            else:
                payload = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            logger.warning("Failed to read server-list validation cache: %s", exc)
            return 0

        if not isinstance(payload, dict) or payload.get("version") != VALIDATION_CACHE_VERSION:
            return 0
        raw_records = payload.get("records")
        if not isinstance(raw_records, dict):
            return 0

        restored = 0
        self._records.clear()
        self._passed_keys.clear()
        self._failed_keys.clear()
        for key, item in raw_records.items():
            if not isinstance(key, str) or not key:
                continue
            rec = SourceValidationRecord.from_json_dict(item)
            if rec is None:
                continue
            self._set_record(key, rec)
            restored += 1
        self._trim_cache_if_needed()
        self._dirty_count = 0
        self._last_flush_monotonic = time.monotonic()
        return restored

    def _get_flush_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        if self._flush_lock is None or self._flush_lock_loop is not loop:
            self._flush_lock = asyncio.Lock()
            self._flush_lock_loop = loop
        return self._flush_lock

    def _persist_snapshot_blocking(
        self,
        cache_path: Path,
        records_snapshot: dict[str, SourceValidationRecord],
        saved_at_unix: float,
    ) -> None:
        with self._disk_write_lock:
            _build_and_write_validation_cache(cache_path, records_snapshot, saved_at_unix)

    def flush_to_disk(self, *, force: bool = False) -> bool:
        """Atomically persist validation verdicts to `store.data_dir` if dirty (or forced)."""
        if not force and self._dirty_count <= 0:
            return False
        self._trim_cache_if_needed()
        cache_path = self._cache_file_path()
        records_snapshot = dict(self._records)
        saved_at_unix = round(float(self._clock()), 1)
        try:
            self._persist_snapshot_blocking(cache_path, records_snapshot, saved_at_unix)
            self._dirty_count = 0
            self._last_flush_monotonic = time.monotonic()
            return True
        except Exception as exc:
            logger.warning("Failed to persist server-list validation cache: %s", exc)
            return False

    async def flush_to_disk_async(self, *, force: bool = False) -> bool:
        """Persist validation verdicts off-loop via asyncio.to_thread without blocking the event loop."""
        lock = self._get_flush_lock()
        if not force and self._dirty_count <= 0 and not lock.locked():
            return False
        async with lock:
            if not force and self._dirty_count <= 0:
                return False
            self._trim_cache_if_needed()
            cache_path = self._cache_file_path()
            records_snapshot = dict(self._records)
            saved_at_unix = round(float(self._clock()), 1)
            flushed_dirty = self._dirty_count
            self._dirty_count = 0
            self._last_flush_monotonic = time.monotonic()
            try:
                await asyncio.to_thread(
                    self._persist_snapshot_blocking,
                    cache_path,
                    records_snapshot,
                    saved_at_unix,
                )
                return True
            except asyncio.CancelledError:
                self._dirty_count += flushed_dirty
                raise
            except Exception as exc:
                self._dirty_count += flushed_dirty
                logger.warning("Failed to persist server-list validation cache: %s", exc)
                return False

    def _schedule_background_flush(self, *, force: bool = False) -> bool:
        """Schedule an off-loop flush task when an event loop is running; fall back to sync otherwise."""
        if not force and self._dirty_count <= 0:
            return False
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return self.flush_to_disk(force=force)

        if loop.is_closed():
            return self.flush_to_disk(force=force)

        existing = self._pending_flush_task
        if existing is not None and not existing.done():
            try:
                same_loop = existing.get_loop() is loop
            except Exception:
                same_loop = False
            if same_loop:
                if force:
                    self._pending_flush_force = True
                return True

        async def _runner() -> bool:
            try:
                result = await self.flush_to_disk_async(force=force)
                if self._pending_flush_force:
                    self._pending_flush_force = False
                    result = await self.flush_to_disk_async(force=True) or result
                return result
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Background validation cache flush failed: %s", exc)
                return False
            finally:
                if self._pending_flush_task is asyncio.current_task():
                    self._pending_flush_task = None

        self._pending_flush_task = loop.create_task(
            _runner(),
            name="catalog-validator-flush",
        )
        return True

    def sync_source(self, group_name: str, targets: list[ValidationTarget]) -> None:
        """Register or replace one named source group (e.g. `server_lists` or `web_radio`) and re-interleave."""
        clean_group = str(group_name or "default").strip() or "default"
        self._targets_by_group[clean_group] = list(targets)
        self._rebuild_schedule()
        self._notify_wakeup()

    def sync_catalog(self, targets: list[ValidationTarget]) -> None:
        """Update server-list catalog targets while preserving other registered source groups."""
        self.sync_source("server_lists", targets)

    def _rebuild_schedule(self) -> None:
        """Rebuild combined lookup maps and interleaved round-robin queue across all source groups."""
        targets_by_key: dict[str, ValidationTarget] = {}
        keys_by_list: dict[str, set[str]] = {}
        ordered_by_list: dict[str, list[str]] = {}

        for group_targets in self._targets_by_group.values():
            for tgt in group_targets:
                if not tgt.key or not tgt.url:
                    continue
                bucket = keys_by_list.setdefault(tgt.list_id, set())
                if tgt.key not in bucket:
                    bucket.add(tgt.key)
                    ordered_by_list.setdefault(tgt.list_id, []).append(tgt.key)
                if tgt.key not in targets_by_key:
                    targets_by_key[tgt.key] = tgt

        round_robin: list[str] = []
        seen_global: set[str] = set()
        list_queues = list(ordered_by_list.values())
        idx = 0
        while True:
            progressed = False
            for q in list_queues:
                if idx < len(q):
                    progressed = True
                    k = q[idx]
                    if k not in seen_global:
                        seen_global.add(k)
                        round_robin.append(k)
            if not progressed:
                break
            idx += 1

        self._targets_by_key = targets_by_key
        self._keys_by_list = keys_by_list
        self._active_keys = set(targets_by_key.keys())
        self._round_robin_keys = round_robin
        if self._rr_cursor >= len(self._round_robin_keys):
            self._rr_cursor = 0

    def get_url_status(self, url: str) -> SourceValidationStatus:
        """Return cached validation status (`passed` | `failed` | `waiting`) for one URL."""
        key = compute_validation_key(url)
        rec = self._records.get(key) if key else None
        return rec.status if rec is not None else "waiting"

    def get_status(
        self,
        target_or_list_id: str | None = None,
        *,
        list_id: str | None = None,
        task_alive: bool | None = None,
        list_titles: dict[str, str] | None = None,
    ) -> Any:
        """Return dashboard status dict (`list_id="all"`), or single-URL verdict when given a URL."""
        if (
            list_id is None
            and target_or_list_id is not None
            and ("://" in target_or_list_id or target_or_list_id == "")
        ):
            return self.get_url_status(target_or_list_id)
        effective_list_id = list_id if list_id is not None else (target_or_list_id or "all")
        return self.get_summary(
            effective_list_id,
            task_alive=task_alive,
            list_titles=list_titles,
        )

    def get_item_fields(self, url: str) -> dict[str, Any]:
        """Return Web Remote status fields (`waiting` / `passed` / `failed`) for one stream URL."""
        key = compute_validation_key(url)
        rec = self._records.get(key) if key else None
        if rec is None:
            return {
                "validationStatus": "waiting",
                "validationCheckedAt": 0.0,
                "validationHasVideo": None,
                "validationHasAudio": None,
                "validationVideoCodec": "",
                "validationAudioCodec": "",
                "validationReason": "",
            }
        return {
            "validationStatus": rec.status,
            "validationCheckedAt": rec.checked_at,
            "validationHasVideo": rec.has_video,
            "validationHasAudio": rec.has_audio,
            "validationVideoCodec": rec.video_codec,
            "validationAudioCodec": rec.audio_codec,
            "validationReason": rec.reason,
        }

    def annotate_row(self, row: dict[str, Any], *, raw_url: str = "") -> dict[str, Any]:
        """Return a shallow copy of a catalog row enriched with cached validation status fields."""
        lookup_url = raw_url or str(row.get("url") or row.get("sourceUrl") or "")
        out = dict(row)
        out.update(self.get_item_fields(lookup_url))
        return out

    @staticmethod
    def _format_seconds_num(value: float) -> int | float:
        return int(value) if float(value).is_integer() else round(float(value), 2)

    def _build_lists_breakdown(self, titles: dict[str, str]) -> list[dict[str, Any]]:
        breakdown: list[dict[str, Any]] = []
        for lid in sorted(self._keys_by_list.keys()):
            keys = self._keys_by_list[lid]
            l_total = len(keys)
            l_passed = len(keys & self._passed_keys)
            l_failed = len(keys & self._failed_keys)
            l_waiting = max(0, l_total - l_passed - l_failed)
            default_title = "Web Radio (24/7)" if lid == "web-radio" else lid
            breakdown.append(
                {
                    "listId": lid,
                    "title": titles.get(lid) or default_title,
                    "total": l_total,
                    "passed": l_passed,
                    "failed": l_failed,
                    "waiting": l_waiting,
                }
            )
        breakdown.sort(key=lambda item: (-int(item["total"]), str(item["listId"])))
        return breakdown

    def get_summary(
        self,
        list_id: str = "all",
        *,
        task_alive: bool | None = None,
        list_titles: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Compute fast O(N) set-intersection counts and watchdog telemetry."""
        clean_list = str(list_id or "all").strip() or "all"
        scope = self._active_keys if clean_list == "all" else self._keys_by_list.get(clean_list, set())
        total = len(scope)
        passed = len(scope & self._passed_keys)
        failed = len(scope & self._failed_keys)
        waiting = max(0, total - passed - failed)

        active_workers = len(self._active_items)
        is_running = bool(self._running or active_workers > 0)
        stalled = self.is_stalled()

        if not self._enabled:
            loop_state = "disabled"
        elif self._paused:
            loop_state = "paused"
        elif stalled:
            loop_state = "stalled"
        elif is_running:
            loop_state = "running"
        else:
            loop_state = "idle"

        if task_alive is not None:
            resolved_task_alive = bool(task_alive)
        elif self._task_alive_getter is not None:
            resolved_task_alive = bool(self._task_alive_getter())
        else:
            resolved_task_alive = is_running

        if self._active_items:
            oldest = min(self._active_items.values(), key=lambda item: item[1])
            current_started_at = oldest[0]
            current_elapsed = round(max(0.0, time.monotonic() - oldest[1]), 2)
            current_title = oldest[2]
            current_list_id = oldest[3]
        else:
            current_started_at = 0.0
            current_elapsed = 0.0
            current_title = self._current_title
            current_list_id = self._current_list_id

        checks_per_min, eta_seconds = self._compute_rate_and_eta(waiting)

        merged_titles, _ = self._resolve_list_titles_and_metadata(list_titles)

        return {
            "ok": True,
            "listId": clean_list,
            "total": total,
            "passed": passed,
            "failed": failed,
            "waiting": waiting,
            "running": is_running,
            "taskAlive": resolved_task_alive,
            "enabled": self._enabled,
            "workers": self._workers,
            "activeWorkers": active_workers,
            "loopState": loop_state,
            "paused": self._paused,
            "stalled": stalled,
            "hardTimeoutSeconds": self._format_seconds_num(self._hard_timeout_seconds),
            "stallThresholdSeconds": self._format_seconds_num(self._stall_threshold_seconds),
            "checkDelayMs": int(round(self._check_delay_seconds * 1000)),
            "checksPerMinute": checks_per_min,
            "estimatedRemainingSeconds": eta_seconds,
            "currentTitle": current_title,
            "currentListId": current_list_id,
            "currentStartedAt": current_started_at,
            "currentElapsedSeconds": current_elapsed,
            "lastHeartbeatAt": self._last_heartbeat_at,
            "lastCompletedAt": self._last_completed_at,
            "checkedThisSession": self._checked_this_session,
            "cachedTotal": len(self._records),
            "watchdogRestarts": self._watchdog_restarts,
            "watchdogTimeouts": self._watchdog_timeouts,
            "lastRestartAt": self._last_restart_at,
            "lastRestartReason": self._last_restart_reason,
            "lastError": self._last_error,
            "listsBreakdown": self._build_lists_breakdown(merged_titles),
        }

    def _resolve_list_titles_and_metadata(
        self,
        list_titles: dict[str, str] | None = None,
    ) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
        """Merge static, getter-provided, and explicit list titles alongside sanitized list metadata."""
        merged_metadata = dict(self._list_metadata)
        if self._list_metadata_getter is not None:
            try:
                dynamic_meta = self._list_metadata_getter()
                if isinstance(dynamic_meta, dict):
                    merged_metadata.update(_normalize_list_metadata_map(dynamic_meta))
            except Exception:
                pass

        merged_titles = {
            lid: meta["title"]
            for lid, meta in merged_metadata.items()
            if meta.get("title")
        }
        merged_titles.update(self._list_titles)
        if self._list_titles_getter is not None:
            try:
                dynamic_titles = self._list_titles_getter()
                if isinstance(dynamic_titles, dict):
                    merged_titles.update({str(k): str(v) for k, v in dynamic_titles.items() if k and v})
            except Exception:
                pass
        if list_titles:
            merged_titles.update({str(k): str(v) for k, v in list_titles.items() if k and v})
        return merged_titles, merged_metadata

    @staticmethod
    def _render_markdown_report(
        *,
        list_id: str,
        list_title: str,
        source_url: str,
        generated_at: str,
        status_filter: str,
        summary: dict[str, int],
        reason_breakdown: list[dict[str, Any]],
        page: list[dict[str, Any]],
        total_matching: int,
        offset: int,
        limit: int,
        truncated: bool,
    ) -> str:
        """Render an issue-ready Markdown validation report."""
        lines: list[str] = [
            f"# VR-Video Catalog Validation Report — {_escape_markdown_cell(list_title)}",
            "",
            f"- **List ID:** `{_escape_markdown_cell(list_id)}`",
        ]
        if source_url:
            lines.append(f"- **Source URL:** {source_url}")
        lines.extend(
            [
                f"- **Generated (UTC):** {generated_at}",
                f"- **Status Filter:** `{status_filter}`",
                (
                    f"- **Summary:** {summary['total']} total | "
                    f"{summary['passed']} passed | "
                    f"{summary['failed']} failed | "
                    f"{summary['waiting']} waiting"
                ),
                f"- **Matching Entries:** {total_matching} (showing {len(page)} from offset {offset})",
                "",
            ]
        )

        if reason_breakdown and status_filter in ("failed", "all"):
            lines.append("## Failure Summary by Reason")
            lines.append("")
            for entry in reason_breakdown:
                lines.append(f"- `{_escape_markdown_cell(entry['reason'])}`: {entry['count']}")
            lines.append("")

        lines.append("## Entries")
        lines.append("")
        if page:
            lines.append("| # | List | Title | Media | Stream URL | Reason | Checked (UTC) |")
            lines.append("| ---: | --- | --- | --- | --- | --- | --- |")
            for idx, item in enumerate(page, start=offset + 1):
                list_cell = _escape_markdown_cell(item["listTitle"] or item["listId"])
                title_cell = _escape_markdown_cell(item["title"])
                media_cell = _escape_markdown_cell(item["mediaType"])
                url_cell = _escape_markdown_cell(item["url"])
                reason_cell = _escape_markdown_cell(item["reason"] or ("Waiting" if item["status"] == "waiting" else "OK"))
                checked_cell = _escape_markdown_cell(item["checkedAtIso"] or "-")
                lines.append(
                    f"| {idx} | {list_cell} | {title_cell} | {media_cell} | {url_cell} | {reason_cell} | {checked_cell} |"
                )
        else:
            lines.append("_No matching entries._")

        if truncated:
            next_offset = offset + len(page)
            lines.extend(
                [
                    "",
                    (
                        f"> **Note:** Output truncated ({len(page)} of {total_matching} matching entries shown; "
                        f"limit={limit}). Request `offset={next_offset}` to fetch the next page."
                    ),
                ]
            )
        lines.append("")
        return "\n".join(lines)

    @staticmethod
    def _render_csv_report(page: list[dict[str, Any]]) -> str:
        """Render an RFC-4180 CSV validation report."""
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, lineterminator="\r\n")
        writer.writerow(
            [
                "list_id",
                "list_title",
                "status",
                "media_type",
                "title",
                "url",
                "reason",
                "video_codec",
                "audio_codec",
                "checked_at_utc",
            ]
        )
        for item in page:
            writer.writerow(
                [
                    item["listId"],
                    item["listTitle"],
                    item["status"],
                    item["mediaType"],
                    item["title"],
                    item["url"],
                    item["reason"],
                    item["videoCodec"],
                    item["audioCodec"],
                    item["checkedAtIso"],
                ]
            )
        return buf.getvalue()

    def build_report(
        self,
        list_id: str = "all",
        *,
        status_filter: str = "failed",
        report_format: str = "markdown",
        limit: int = 1000,
        offset: int = 0,
        list_titles: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Build a sanitized, paginated per-list validation report in Markdown, CSV, or JSON format."""
        clean_list = str(list_id or "all").strip() or "all"
        clean_status = str(status_filter or "failed").strip().lower()
        if clean_status not in VALID_REPORT_STATUSES:
            raise ValueError(f"Invalid status filter: {status_filter}")

        clean_format = str(report_format or "markdown").strip().lower()
        if clean_format not in VALID_REPORT_FORMATS:
            raise ValueError(f"Invalid report format: {report_format}")

        if isinstance(limit, bool):
            raise ValueError("Invalid limit")
        clamped_limit = max(1, min(int(limit), 5000))

        if isinstance(offset, bool):
            raise ValueError("Invalid offset")
        clamped_offset = max(0, int(offset))

        merged_titles, merged_metadata = self._resolve_list_titles_and_metadata(list_titles)
        if clean_list == "all":
            list_title = "All Catalogs"
            source_url = ""
        else:
            list_title = merged_titles.get(clean_list) or (
                "Web Radio (24/7)" if clean_list == "web-radio" else clean_list
            )
            meta = merged_metadata.get(clean_list, {})
            kind = meta.get("kind", "")
            source_url = "" if kind in _PRIVATE_SERVER_KINDS else meta.get("sourceUrl", "")

        scope_keys = self._active_keys if clean_list == "all" else self._keys_by_list.get(clean_list, set())
        total = len(scope_keys)
        passed = len(scope_keys & self._passed_keys)
        failed = len(scope_keys & self._failed_keys)
        waiting = max(0, total - passed - failed)
        summary = {"total": total, "passed": passed, "failed": failed, "waiting": waiting}

        reason_counts: Counter[str] = Counter()
        entries: list[dict[str, Any]] = []
        for key in scope_keys:
            target = self._targets_by_key.get(key)
            if target is None:
                continue
            rec = self._records.get(key)
            entry_status = rec.status if rec is not None else "waiting"
            reason = rec.reason if rec is not None else ""
            if entry_status == "failed":
                reason_counts[reason or "Unknown error"] += 1
            if clean_status != "all" and entry_status != clean_status:
                continue

            entry_list_id = clean_list if clean_list != "all" else target.list_id
            entry_list_title = merged_titles.get(entry_list_id) or (
                "Web Radio (24/7)" if entry_list_id == "web-radio" else entry_list_id
            )
            checked_at = float(rec.checked_at) if rec is not None else 0.0
            if target.source_kind == "xtream":
                reported_url = ""
            else:
                reported_url = canonicalize_validation_url(target.url)
            entries.append(
                {
                    "listId": entry_list_id,
                    "listTitle": entry_list_title,
                    "title": target.title,
                    "url": reported_url,
                    "mediaType": target.media_type,
                    "sourceKind": target.source_kind,
                    "status": entry_status,
                    "reason": reason,
                    "videoCodec": rec.video_codec if rec is not None else "",
                    "audioCodec": rec.audio_codec if rec is not None else "",
                    "hasVideo": rec.has_video if rec is not None else False,
                    "hasAudio": rec.has_audio if rec is not None else False,
                    "checkedAt": checked_at,
                    "checkedAtIso": _format_utc_iso(checked_at),
                }
            )

        reason_breakdown = [
            {"reason": reason, "count": count}
            for reason, count in sorted(reason_counts.items(), key=lambda pair: (-pair[1], pair[0]))
        ]

        entries.sort(
            key=lambda item: (
                _STATUS_SORT_ORDER.get(item["status"], 9),
                item["listId"],
                item["reason"].lower(),
                item["title"].lower(),
                item["url"],
            )
        )

        total_matching = len(entries)
        page = entries[clamped_offset : clamped_offset + clamped_limit]
        returned_count = len(page)
        truncated = (clamped_offset + returned_count) < total_matching

        now_ts = float(self._clock())
        now_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        slug_list = re.sub(r"[^a-z0-9_-]+", "-", clean_list.lower()).strip("-") or "all"
        filename = f"vrvideo-validator-{slug_list}-{clean_status}-{now_dt.strftime('%Y%m%d')}.{_REPORT_EXTENSIONS[clean_format]}"
        mime_type = _REPORT_MIME_TYPES[clean_format]

        if clean_format == "markdown":
            content = self._render_markdown_report(
                list_id=clean_list,
                list_title=list_title,
                source_url=source_url,
                generated_at=now_iso,
                status_filter=clean_status,
                summary=summary,
                reason_breakdown=reason_breakdown,
                page=page,
                total_matching=total_matching,
                offset=clamped_offset,
                limit=clamped_limit,
                truncated=truncated,
            )
        elif clean_format == "csv":
            content = self._render_csv_report(page)
        else:
            json_doc = {
                "ok": True,
                "listId": clean_list,
                "listTitle": list_title,
                "sourceUrl": source_url,
                "status": clean_status,
                "format": clean_format,
                "generatedAt": now_iso,
                "summary": summary,
                "reasonBreakdown": reason_breakdown,
                "totalMatching": total_matching,
                "returnedCount": returned_count,
                "offset": clamped_offset,
                "limit": clamped_limit,
                "truncated": truncated,
                "items": page,
            }
            content = json.dumps(json_doc, indent=2, ensure_ascii=False)

        return {
            "ok": True,
            "listId": clean_list,
            "listTitle": list_title,
            "status": clean_status,
            "format": clean_format,
            "filename": filename,
            "mimeType": mime_type,
            "generatedAt": now_iso,
            "summary": summary,
            "reasonBreakdown": reason_breakdown,
            "totalMatching": total_matching,
            "returnedCount": returned_count,
            "offset": clamped_offset,
            "limit": clamped_limit,
            "truncated": truncated,
            "content": content,
            "items": page if clean_format == "json" else [],
        }

    def _is_eligible(
        self,
        key: str,
        now: float,
        *,
        include_list_keys: set[str] | None,
        exclude_keys: set[str] | None = None,
    ) -> bool:
        if exclude_keys is not None and key in exclude_keys:
            return False
        if include_list_keys is not None and key not in include_list_keys:
            return False
        if key in self._inflight_keys:
            return False
        if now < self._skip_until.get(key, 0.0):
            return False
        return True

    def pick_next_target(
        self,
        now: float | None = None,
        *,
        list_id: str | None = None,
        force_recheck_failed: bool = False,
        exclude_keys: set[str] | None = None,
    ) -> ValidationTarget | None:
        """Select the next untested (`waiting`) entry round-robin, or oldest stale entry when caught up."""
        total = len(self._round_robin_keys)
        if total == 0:
            return None

        curr = self._clock() if now is None else float(now)
        include_keys = (
            self._keys_by_list.get(list_id, set())
            if list_id and list_id != "all"
            else None
        )
        if include_keys is not None and not include_keys:
            return None

        # Priority 1: never-tested ("waiting") entries in fair round-robin order across lists
        start = self._rr_cursor % total
        for offset in range(total):
            pos = (start + offset) % total
            key = self._round_robin_keys[pos]
            if key not in self._records and self._is_eligible(
                key, curr, include_list_keys=include_keys, exclude_keys=exclude_keys
            ):
                self._rr_cursor = (pos + 1) % total
                return self._targets_by_key.get(key)

        # Priority 2: oldest stale record (failed > 24h, passed > 7d), or failed items if forced
        best_key = ""
        best_checked_at = float("inf")
        for key in self._round_robin_keys:
            if not self._is_eligible(
                key, curr, include_list_keys=include_keys, exclude_keys=exclude_keys
            ):
                continue
            rec = self._records.get(key)
            if rec is None:
                continue
            if force_recheck_failed and rec.status == "failed":
                due = True
            else:
                ttl = self._failed_ttl_seconds if rec.status == "failed" else self._passed_ttl_seconds
                due = (curr - rec.checked_at) >= ttl
            if due and rec.checked_at < best_checked_at:
                best_checked_at = rec.checked_at
                best_key = key

        return self._targets_by_key.get(best_key) if best_key else None

    def _pick_and_reserve_target(
        self,
        *,
        list_id: str | None = None,
        force_recheck_failed: bool = False,
        exclude_keys: set[str] | None = None,
    ) -> ValidationTarget | None:
        tgt = self.pick_next_target(
            list_id=list_id,
            force_recheck_failed=force_recheck_failed,
            exclude_keys=exclude_keys,
        )
        if tgt is not None:
            self._inflight_keys.add(tgt.key)
        return tgt

    async def _maybe_flush_and_log(self) -> None:
        now_mono = time.monotonic()
        if (
            self._dirty_count >= VALIDATION_FLUSH_EVERY_N
            or (now_mono - self._last_flush_monotonic) >= VALIDATION_FLUSH_INTERVAL_SECONDS
        ):
            await self.flush_to_disk_async(force=False)
        if (
            self._checked_this_session > 0
            and (
                self._checked_this_session % VALIDATION_LOG_EVERY_N == 0
                or (now_mono - self._last_progress_log_mono) >= VALIDATION_LOG_INTERVAL_SECONDS
            )
        ):
            self._last_progress_log_mono = now_mono
            total = len(self._active_keys)
            passed = len(self._active_keys & self._passed_keys)
            failed = len(self._active_keys & self._failed_keys)
            waiting = max(0, total - passed - failed)
            rate, _ = self._compute_rate_and_eta(waiting)
            logger.info(
                "Catalog validator progress: session=%d total=%d passed=%d failed=%d waiting=%d speed=%.1f/min workers=%d/%d timeouts=%d restarts=%d",
                self._checked_this_session,
                total,
                passed,
                failed,
                waiting,
                rate,
                len(self._active_items),
                self._workers,
                self._watchdog_timeouts,
                self._watchdog_restarts,
            )

    async def validate_target(
        self,
        target: ValidationTarget,
        settings: ServerSettings,
        *,
        use_semaphore: bool = True,
    ) -> SourceValidationRecord | None:
        """Resolve & ffprobe one catalog target under a hard per-item timeout."""
        self._inflight_keys.add(target.key)
        try:
            if use_semaphore:
                async with self._semaphore:
                    return await self._validate_target_inner(target, settings)
            return await self._validate_target_inner(target, settings)
        finally:
            self._inflight_keys.discard(target.key)

    async def _validate_target_inner(
        self,
        target: ValidationTarget,
        settings: ServerSettings,
    ) -> SourceValidationRecord | None:
        wall_now = float(self._clock())
        mono_now = time.monotonic()
        self._active_items[target.key] = (wall_now, mono_now, target.title[:80], target.list_id)
        self._refresh_current_item_fields()
        self._touch_heartbeat()
        hard_timeout = self._hard_timeout_seconds
        try:
            try:
                rec = await asyncio.wait_for(
                    self._probe_target_once(target, settings),
                    timeout=hard_timeout,
                )
            except asyncio.TimeoutError:
                self._watchdog_timeouts += 1
                timeout_label = self._format_seconds_num(hard_timeout)
                err_msg = f"validation timeout after {timeout_label}s"
                self._last_error = err_msg[:200]
                rec = SourceValidationRecord(
                    status="failed",
                    checked_at=float(self._clock()),
                    has_video=False,
                    has_audio=False,
                    reason=err_msg[:120],
                )
            except _TransientValidationSkip as skip_exc:
                self._skip_until[target.key] = float(self._clock()) + skip_exc.cooldown_seconds
                self._touch_heartbeat()
                return None
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                safe_msg = redact_secrets(str(exc), settings) or type(exc).__name__
                self._last_error = safe_msg[:200]
                self._touch_heartbeat()
                logger.warning("Unexpected validation error for %s: %s", target.title[:60], safe_msg)
                return None

            self._set_record(target.key, rec)
            self._last_completed_at = rec.checked_at
            self._touch_heartbeat()
            self._checked_this_session += 1
            self._record_check_timestamp()
            self._dirty_count += 1
            self._skip_until.pop(target.key, None)
            await self._maybe_flush_and_log()
            return rec
        finally:
            self._active_items.pop(target.key, None)
            self._refresh_current_item_fields()

    async def _probe_target_once(
        self,
        target: ValidationTarget,
        settings: ServerSettings,
    ) -> SourceValidationRecord:
        now = float(self._clock())
        try:
            validated = await validate_external_url_async(
                target.url,
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError:
            return SourceValidationRecord(
                status="failed",
                checked_at=now,
                has_video=False,
                has_audio=False,
                reason="URL blocked or invalid",
            )

        probe_target = validated
        probe_headers: dict[str, str] | None = None

        url_path_low = (urlsplit(validated).path or "").lower()
        is_media_server_direct = (
            "/rest/stream" in url_path_low
            or "/library/parts/" in url_path_low
            or ("/videos/" in url_path_low and "/stream" in url_path_low)
            or ("/audio/" in url_path_low and ("/universal" in url_path_low or "/stream" in url_path_low))
        )
        needs_resolve = (
            target.source_kind not in _PRIVATE_SERVER_KINDS
            and not is_direct_media_url(validated, settings.defaults.audioExtensions)
            and not is_media_server_direct
        )
        if needs_resolve:
            try:
                resolved = await asyncio.wait_for(
                    self.resolver.resolve_stream(
                        validated,
                        "pc",
                        settings,
                        audio_only=(target.media_type == "audio"),
                        direct_passthrough=False,
                        http_client=self._http_client,
                    ),
                    timeout=VALIDATION_RESOLVE_TIMEOUT_SECONDS,
                )
                probe_target = resolved.stream_url
                probe_headers = resolved.http_headers or None
            except UnsafeUrlError:
                return SourceValidationRecord(
                    status="failed",
                    checked_at=now,
                    reason="Resolved URL blocked or invalid",
                )
            except asyncio.TimeoutError:
                return SourceValidationRecord(
                    status="failed",
                    checked_at=now,
                    reason="Source extraction timed out",
                )
            except ExtractionError as exc:
                safe_msg = redact_secrets(str(exc), settings)
                low = safe_msg.lower()
                if "429" in low or "rate limit" in low or "too many requests" in low:
                    raise _TransientValidationSkip(safe_msg, cooldown_seconds=900.0) from exc
                return SourceValidationRecord(
                    status="failed",
                    checked_at=now,
                    reason=(safe_msg or "Source extraction failed")[:120],
                )

        try:
            probe = await self.transcode_manager.probe_url(
                probe_target,
                settings,
                allow_live_schemes=True,
                http_headers=probe_headers,
            )
        except TranscodeError as exc:
            if exc.status_code == 503:
                raise _TransientValidationSkip(str(exc), cooldown_seconds=300.0) from exc
            safe_msg = redact_secrets(str(exc), settings)
            if "429" in safe_msg or "too many requests" in safe_msg.lower():
                raise _TransientValidationSkip(safe_msg, cooldown_seconds=900.0) from exc
            return SourceValidationRecord(
                status="failed",
                checked_at=now,
                reason=(safe_msg or "Media probe failed")[:120],
            )

        status, reason = evaluate_probe_streams(
            media_type=target.media_type,
            video_codec=probe.video_codec,
            audio_codec=probe.audio_codec,
        )
        return SourceValidationRecord(
            status=status,
            checked_at=now,
            has_video=bool(probe.video_codec),
            has_audio=bool(probe.audio_codec),
            video_codec=probe.video_codec[:24],
            audio_codec=probe.audio_codec[:24],
            reason=reason[:120],
        )

    async def run_batch(
        self,
        settings: ServerSettings,
        *,
        max_checks: int = 25,
        list_id: str | None = None,
        force_recheck_failed: bool = False,
        priority_keys: list[str] | None = None,
    ) -> dict[str, int]:
        """Concurrently check up to `max_checks` catalog entries using configured worker count."""
        cap = max(0, min(int(max_checks), 500))
        if cap == 0:
            return {"checked": 0, "passed": 0, "failed": 0, "skipped": 0}

        checked = 0
        passed = 0
        failed = 0
        skipped = 0
        claimed = 0
        attempted_keys: set[str] = set()
        priority_queue = deque(priority_keys) if priority_keys is not None else None
        worker_count = max(1, min(self._workers, cap))

        self._running = True
        self._touch_heartbeat()

        async def _batch_worker() -> None:
            nonlocal claimed, checked, passed, failed, skipped
            while True:
                if claimed >= cap:
                    return
                tgt: ValidationTarget | None = None
                if priority_queue is not None:
                    while priority_queue:
                        cand_key = priority_queue.popleft()
                        if cand_key in attempted_keys or cand_key in self._inflight_keys:
                            continue
                        cand_tgt = self._targets_by_key.get(cand_key)
                        if cand_tgt is not None:
                            tgt = cand_tgt
                            break
                else:
                    tgt = self.pick_next_target(
                        list_id=list_id,
                        force_recheck_failed=force_recheck_failed,
                        exclude_keys=attempted_keys,
                    )
                if tgt is None:
                    return
                claimed += 1
                attempted_keys.add(tgt.key)
                self._inflight_keys.add(tgt.key)
                try:
                    res = await self.validate_target(tgt, settings, use_semaphore=False)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    res = None
                finally:
                    self._inflight_keys.discard(tgt.key)
                if isinstance(res, SourceValidationRecord):
                    checked += 1
                    if res.status == "passed":
                        passed += 1
                    else:
                        failed += 1
                else:
                    skipped += 1
                if claimed < cap and self._check_delay_seconds > 0.0:
                    await asyncio.sleep(self._check_delay_seconds)

        try:
            await asyncio.gather(*(_batch_worker() for _ in range(worker_count)))
            await self.flush_to_disk_async(force=False)
        finally:
            self._running = bool(self._active_items)
            self._refresh_current_item_fields()
        return {"checked": checked, "passed": passed, "failed": failed, "skipped": skipped}

    async def _worker_loop(self, settings_getter: Callable[[], ServerSettings]) -> None:
        while True:
            if not self._enabled or self._paused:
                return
            target = self._pick_and_reserve_target()
            if target is None:
                if not self._active_items:
                    self._running = False
                    self._touch_heartbeat()
                    await self.flush_to_disk_async(force=False)
                sleep_s = VALIDATION_LOOP_IDLE_SLEEP_SECONDS if not self._active_items else 0.5
                await self._sleep_interruptible(sleep_s)
                continue

            self._running = True
            self._touch_heartbeat()
            settings = settings_getter()
            try:
                res = await self.validate_target(target, settings, use_semaphore=False)
            finally:
                self._inflight_keys.discard(target.key)
            if not self._enabled or self._paused:
                return
            if res is None:
                await self._sleep_interruptible(min(2.0, max(0.05, self._check_delay_seconds)))
            elif self._check_delay_seconds > 0.0:
                await asyncio.sleep(self._check_delay_seconds)

    async def run_forever(
        self,
        settings_getter: Callable[[], ServerSettings],
        *,
        startup_delay: float = 5.0,
    ) -> None:
        """Continuous multi-worker background validation loop with live config reload & pause support."""
        self._started_at = float(self._clock())
        self._rate_window_start_mono = time.monotonic()
        self._touch_heartbeat()

        ev = self._get_wakeup_event()
        if startup_delay > 0.0:
            ev.clear()
            try:
                await asyncio.wait_for(ev.wait(), timeout=float(startup_delay))
            except asyncio.TimeoutError:
                pass

        worker_tasks: list[asyncio.Task[None]] = []

        async def _stop_workers() -> None:
            if not worker_tasks:
                return
            for task in worker_tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*worker_tasks, return_exceptions=True)
            worker_tasks.clear()

        try:
            while True:
                ev.clear()

                surviving: list[asyncio.Task[None]] = []
                for task in worker_tasks:
                    if task.done():
                        if not task.cancelled():
                            exc = task.exception()
                            if exc is not None:
                                self.record_error(str(exc))
                                logger.warning("Validator worker slot exited with error: %s", exc)
                    else:
                        surviving.append(task)
                worker_tasks = surviving

                if not self._enabled or self._paused:
                    await _stop_workers()
                    self._running = False
                    self._touch_heartbeat()
                    await self.flush_to_disk_async(force=False)
                    try:
                        await asyncio.wait_for(ev.wait(), timeout=VALIDATION_LOOP_IDLE_SLEEP_SECONDS)
                    except asyncio.TimeoutError:
                        pass
                    continue

                desired = max(1, min(self._workers, VALIDATION_MAX_WORKERS))
                if len(worker_tasks) > desired:
                    excess = worker_tasks[desired:]
                    worker_tasks = worker_tasks[:desired]
                    for task in excess:
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(*excess, return_exceptions=True)
                while len(worker_tasks) < desired:
                    idx = len(worker_tasks) + 1
                    worker_tasks.append(
                        asyncio.create_task(
                            self._worker_loop(settings_getter),
                            name=f"catalog-validator-worker-{idx}",
                        )
                    )

                try:
                    await asyncio.wait_for(ev.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            await _stop_workers()
            await self.flush_to_disk_async(force=False)
            raise
        finally:
            await _stop_workers()
            self._active_items.clear()
            self._running = False
            self._refresh_current_item_fields()
