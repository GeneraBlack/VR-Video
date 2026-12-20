from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import os
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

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
VALIDATION_LOOP_IDLE_SLEEP_SECONDS = 30.0
VALIDATION_POLITE_DELAY_SECONDS = 0.25
VALIDATION_FLUSH_EVERY_N = 20
VALIDATION_FLUSH_INTERVAL_SECONDS = 45.0
VALIDATION_MAX_CACHE_ENTRIES = 150_000
VALIDATION_RESOLVE_TIMEOUT_SECONDS = 25.0
_REDACTED_QUERY_KEYS: frozenset[str] = frozenset(
    {"api_key", "apikey", "token", "x-emby-token", "x-plex-token", "password"}
)
_SUBSONIC_AUTH_KEYS: frozenset[str] = frozenset({"u", "t", "s", "p"})

SourceValidationStatus = Literal["waiting", "passed", "failed"]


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
        redact_keys = _REDACTED_QUERY_KEYS | (_SUBSONIC_AUTH_KEYS if is_subsonic_rest else frozenset())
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
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.resolver = resolver
        self.transcode_manager = transcode_manager
        self._http_client = http_client
        self._passed_ttl_seconds = max(60.0, float(passed_ttl_seconds))
        self._failed_ttl_seconds = max(30.0, float(failed_ttl_seconds))
        self._check_delay_seconds = max(0.0, float(check_delay_seconds))
        self._max_concurrency = max(1, min(int(max_concurrency), 4))
        self._clock = clock

        self._semaphore = asyncio.Semaphore(self._max_concurrency)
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
        self._skip_until: dict[str, float] = {}
        self._dirty_count: int = 0
        self._last_flush_monotonic: float = time.monotonic()

        self._running: bool = False
        self._current_title: str = ""
        self._current_list_id: str = ""
        self._last_completed_at: float = 0.0
        self._checked_this_session: int = 0

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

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
                payload = json.loads(gz.read().decode("utf-8"))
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

    def flush_to_disk(self, *, force: bool = False) -> bool:
        """Atomically persist validation verdicts to `store.data_dir` if dirty (or forced)."""
        if not force and self._dirty_count <= 0:
            return False
        self._trim_cache_if_needed()
        cache_path = self._cache_file_path()
        payload = {
            "version": VALIDATION_CACHE_VERSION,
            "savedAtUnix": round(float(self._clock()), 1),
            "records": {key: rec.to_json_dict() for key, rec in self._records.items()},
        }
        try:
            self.store.ensure_dir()
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.store.data_dir),
                prefix=".tmp-sl-val-",
                suffix=".json.gz",
            )
            try:
                if os.name == "posix":
                    os.fchmod(fd, 0o600)
                with os.fdopen(fd, "wb") as raw_handle:
                    with gzip.GzipFile(fileobj=raw_handle, mode="wb", compresslevel=6) as gz:
                        gz.write(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
                os.replace(tmp_name, cache_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
            self._dirty_count = 0
            self._last_flush_monotonic = time.monotonic()
            return True
        except Exception as exc:
            logger.warning("Failed to persist server-list validation cache: %s", exc)
            return False

    def sync_source(self, group_name: str, targets: list[ValidationTarget]) -> None:
        """Register or replace one named source group (e.g. `server_lists` or `web_radio`) and re-interleave."""
        clean_group = str(group_name or "default").strip() or "default"
        self._targets_by_group[clean_group] = list(targets)
        self._rebuild_schedule()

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

    def get_status(self, url: str) -> SourceValidationStatus:
        """Return cached validation status (`passed` | `failed` | `waiting`) for one URL."""
        key = compute_validation_key(url)
        rec = self._records.get(key) if key else None
        return rec.status if rec is not None else "waiting"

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

    def get_summary(self, list_id: str = "all") -> dict[str, Any]:
        """Compute fast O(N) set-intersection counts across active server-list targets."""
        clean_list = str(list_id or "all").strip() or "all"
        scope = self._active_keys if clean_list == "all" else self._keys_by_list.get(clean_list, set())
        total = len(scope)
        passed = len(scope & self._passed_keys)
        failed = len(scope & self._failed_keys)
        waiting = max(0, total - passed - failed)
        return {
            "listId": clean_list,
            "total": total,
            "passed": passed,
            "failed": failed,
            "waiting": waiting,
            "running": self._running,
            "currentTitle": self._current_title,
            "currentListId": self._current_list_id,
            "lastCompletedAt": self._last_completed_at,
            "checkedThisSession": self._checked_this_session,
            "cachedTotal": len(self._records),
        }

    def _is_eligible(self, key: str, now: float, *, include_list_keys: set[str] | None) -> bool:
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
            if key not in self._records and self._is_eligible(key, curr, include_list_keys=include_keys):
                self._rr_cursor = (pos + 1) % total
                return self._targets_by_key.get(key)

        # Priority 2: oldest stale record (failed > 24h, passed > 7d), or failed items if forced
        best_key = ""
        best_checked_at = float("inf")
        for key in self._round_robin_keys:
            if not self._is_eligible(key, curr, include_list_keys=include_keys):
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

    async def validate_target(
        self,
        target: ValidationTarget,
        settings: ServerSettings,
    ) -> SourceValidationRecord | None:
        """Resolve & ffprobe one catalog target to verify it delivers valid video & audio (or audio-only)."""
        self._inflight_keys.add(target.key)
        try:
            async with self._semaphore:
                self._current_title = target.title[:80]
                self._current_list_id = target.list_id
                try:
                    rec = await self._probe_target_once(target, settings)
                except _TransientValidationSkip as skip_exc:
                    self._skip_until[target.key] = self._clock() + skip_exc.cooldown_seconds
                    return None
                self._set_record(target.key, rec)
                self._last_completed_at = rec.checked_at
                self._checked_this_session += 1
                self._dirty_count += 1
                self._skip_until.pop(target.key, None)
                if (
                    self._dirty_count >= VALIDATION_FLUSH_EVERY_N
                    or (time.monotonic() - self._last_flush_monotonic) >= VALIDATION_FLUSH_INTERVAL_SECONDS
                ):
                    self.flush_to_disk(force=False)
                return rec
        finally:
            self._inflight_keys.discard(target.key)
            if self._current_title == target.title[:80]:
                self._current_title = ""
                self._current_list_id = ""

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
            target.source_kind not in ("jellyfin", "plex", "subsonic")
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
    ) -> dict[str, int]:
        """Synchronously check up to `max_checks` due catalog entries and persist the results."""
        cap = max(0, min(int(max_checks), 500))
        checked = 0
        passed = 0
        failed = 0
        skipped = 0
        self._running = True
        try:
            while checked + skipped < cap:
                batch_targets: list[ValidationTarget] = []
                remaining = cap - (checked + skipped)
                for _ in range(min(self._max_concurrency, remaining)):
                    tgt = self.pick_next_target(
                        list_id=list_id,
                        force_recheck_failed=force_recheck_failed and checked == 0 and len(batch_targets) == 0,
                    )
                    if tgt is None:
                        break
                    self._inflight_keys.add(tgt.key)
                    batch_targets.append(tgt)
                if not batch_targets:
                    break
                try:
                    results = await asyncio.gather(
                        *(self.validate_target(t, settings) for t in batch_targets),
                        return_exceptions=True,
                    )
                finally:
                    for tgt in batch_targets:
                        self._inflight_keys.discard(tgt.key)
                for res in results:
                    if isinstance(res, SourceValidationRecord):
                        checked += 1
                        if res.status == "passed":
                            passed += 1
                        else:
                            failed += 1
                    else:
                        skipped += 1
            self.flush_to_disk(force=False)
        finally:
            self._running = False
            self._current_title = ""
            self._current_list_id = ""
        return {"checked": checked, "passed": passed, "failed": failed, "skipped": skipped}

    async def run_forever(self, settings_getter: Callable[[], ServerSettings]) -> None:
        """Continuous low-priority background validation loop (interleaved across all catalogs)."""
        await asyncio.sleep(5.0)
        try:
            while True:
                target = self.pick_next_target()
                if target is None:
                    self._running = False
                    self.flush_to_disk(force=False)
                    await asyncio.sleep(VALIDATION_LOOP_IDLE_SLEEP_SECONDS)
                    continue

                self._running = True
                settings = settings_getter()
                res = await self.validate_target(target, settings)
                if res is None:
                    await asyncio.sleep(min(15.0, VALIDATION_LOOP_IDLE_SLEEP_SECONDS))
                elif self._check_delay_seconds > 0.0:
                    await asyncio.sleep(self._check_delay_seconds)
        except asyncio.CancelledError:
            self.flush_to_disk(force=False)
            raise
        finally:
            self._running = False
            self._current_title = ""
            self._current_list_id = ""
