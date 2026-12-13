from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass
from urllib.parse import urlparse

from .models import DEFAULT_AUDIO_EXTENSIONS, MediaType, Platform, PlaylistEntrySource, ServerSettings
from .security import DnsResolver, validate_external_url_async
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)

DIRECT_VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm", ".m3u8")
MAX_CACHE_ENTRIES = 1024
MAX_CONCURRENT_EXTRACTIONS = 4


class ExtractionError(RuntimeError):
    """Raised when media resolution or playlist expansion fails."""


@dataclass
class ResolvedStream:
    stream_url: str
    media_type: MediaType
    content_type: str
    is_live: bool
    title: str
    expires_at: float
    http_headers: dict[str, str]


def detect_media_type_from_url(
    url: str, audio_extensions: list[str] | None = None
) -> MediaType | None:
    path = urlparse(url).path.lower()
    exts = tuple(audio_extensions or DEFAULT_AUDIO_EXTENSIONS)
    if any(path.endswith(ext) for ext in exts):
        return "audio"
    if path.endswith(".m3u8"):
        return "live"
    if any(path.endswith(ext) for ext in DIRECT_VIDEO_EXTENSIONS):
        return "video"
    return None


def is_direct_media_url(url: str, audio_extensions: list[str] | None = None) -> bool:
    return detect_media_type_from_url(url, audio_extensions) is not None


def select_format_expression(
    platform: Platform,
    *,
    audio_only: bool,
    max_height_pc: int = 1080,
    max_height_mobile: int = 720,
) -> str:
    """Return a VRChat-compatible yt-dlp format selector for the target platform.

    Note: yt-dlp reports HLS streams with protocol='m3u8' or 'm3u8_native' (never starting
    with 'https'), so HLS rules match `[protocol*=m3u8][url^=https]` and Python enforces
    HTTPS on the extracted stream URL for Android/Quest and iOS.
    """
    if audio_only:
        if platform in ("android", "ios"):
            return (
                "bestaudio[url^=https][ext=m4a]/"
                "bestaudio[url^=https][ext=mp3]/"
                "bestaudio[url^=https]/bestaudio"
            )
        return "bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio[ext=opus]/bestaudio"

    if platform == "android":
        return (
            f"best[url^=https][vcodec^=avc1][acodec^=mp4a][height<={max_height_mobile}]/"
            f"best[url^=https][ext=mp4][acodec!=none][vcodec!=none][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https]/"
            f"best[url^=https][height<={max_height_mobile}]/best[url^=https]"
        )
    if platform == "ios":
        return (
            f"best[url^=https][vcodec^=avc1][acodec^=mp4a][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https]/"
            f"best[url^=https][ext=mp4][height<={max_height_mobile}]/best[url^=https]"
        )
    return (
        f"best[vcodec^=avc1][acodec^=mp4a][height<={max_height_pc}]/"
        f"best[ext=mp4][acodec!=none][vcodec!=none][height<={max_height_pc}]/"
        f"best[protocol*=m3u8][height<={max_height_pc}]/"
        f"best[height<={max_height_pc}]/best"
    )


class MediaResolver:
    """Resolves media URLs & playlists via yt-dlp with bounded LRU TTL cache,
    singleflight task deduplication, and bounded subprocess concurrency."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        max_cache_entries: int = MAX_CACHE_ENTRIES,
        max_concurrent_extractions: int = MAX_CONCURRENT_EXTRACTIONS,
    ) -> None:
        self.updater = updater
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._max_cache_entries = max(16, max_cache_entries)
        self._cache: OrderedDict[tuple[str, Platform, bool], ResolvedStream] = OrderedDict()
        self._inflight: dict[tuple[str, Platform, bool], asyncio.Task[ResolvedStream]] = {}
        self._semaphore = asyncio.Semaphore(max(1, max_concurrent_extractions))

    def clear_cache(self) -> None:
        self._cache.clear()

    def _prune_cache(self, now: float) -> None:
        expired = [k for k, v in self._cache.items() if v.expires_at <= now]
        for k in expired:
            self._cache.pop(k, None)
        while len(self._cache) > self._max_cache_entries:
            self._cache.popitem(last=False)

    async def resolve_stream(
        self,
        source_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
        direct_passthrough: bool = False,
    ) -> ResolvedStream:
        require_https = platform in ("android", "ios")
        validated = await validate_external_url_async(
            source_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
            require_https=False,
        )

        # Direct media files (or direct Jellyfin/media-server streams) pass through cleanly without yt-dlp
        direct_type = detect_media_type_from_url(validated, settings.defaults.audioExtensions)
        if direct_type is None and direct_passthrough:
            direct_type = "audio" if audio_only else "video"
        if direct_type is not None:
            if require_https and not validated.lower().startswith("https://"):
                raise ExtractionError("Direct media URL must use HTTPS on Android/Quest and iOS.")
            content_type = (
                "audio/mpeg"
                if direct_type == "audio"
                else ("application/vnd.apple.mpegurl" if direct_type == "live" else "video/mp4")
            )
            return ResolvedStream(
                stream_url=validated,
                media_type="audio" if audio_only else direct_type,
                content_type=content_type,
                is_live=(direct_type == "live"),
                title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                expires_at=time.monotonic() + settings.streamCacheTtlSeconds,
                http_headers={},
            )

        cache_key = (validated, platform, audio_only)
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached.expires_at > now:
            self._cache.move_to_end(cache_key)
            return cached

        # Singleflight task map: 40 simultaneous VRChat clients await ONE yt-dlp extraction,
        # and the entry is always popped in `finally` (zero lock/memory leak).
        existing_task = self._inflight.get(cache_key)
        if existing_task is not None:
            return await asyncio.shield(existing_task)

        async def _run_and_store() -> ResolvedStream:
            async with self._semaphore:
                resolved = await self._extract_with_ytdlp(
                    validated, platform, settings, audio_only=audio_only
                )
            self._prune_cache(time.monotonic())
            self._cache[cache_key] = resolved
            self._cache.move_to_end(cache_key)
            return resolved

        task = asyncio.create_task(_run_and_store())
        self._inflight[cache_key] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(cache_key) is task:
                self._inflight.pop(cache_key, None)

    async def _run_ytdlp_json(self, args: list[str], timeout_s: float) -> dict:
        cmd, env = self.updater.build_ytdlp_command(args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
        except OSError as exc:
            raise ExtractionError("Failed to launch media extractor.") from exc

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            proc.kill()
            await proc.wait()
            if isinstance(exc, asyncio.TimeoutError):
                raise ExtractionError("Media extraction timed out.") from exc
            raise

        if proc.returncode != 0:
            err_lines = stderr.decode("utf-8", errors="replace").strip().splitlines()
            logger.warning("yt-dlp failed (rc=%s): %s", proc.returncode, err_lines[-1] if err_lines else "")
            raise ExtractionError("Upstream media extraction failed.")

        try:
            data = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ExtractionError("Media extractor returned malformed metadata.") from exc

        if not isinstance(data, dict):
            raise ExtractionError("Media extractor returned unexpected payload.")
        return data

    async def _extract_with_ytdlp(
        self,
        source_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool,
    ) -> ResolvedStream:
        fmt = select_format_expression(
            platform,
            audio_only=audio_only,
            max_height_pc=settings.maxVideoHeightPc,
            max_height_mobile=settings.maxVideoHeightMobile,
        )
        args = [
            "--no-config",
            "--no-warnings",
            "--no-playlist",
            "--skip-download",
            "--dump-single-json",
            "--socket-timeout",
            "15",
            "--proto",
            "http,https,m3u8,m3u8_native",
            "-f",
            fmt,
            "--",
            source_url,
        ]
        info = await self._run_ytdlp_json(args, timeout_s=30.0)

        stream_url = info.get("url")
        if not stream_url and info.get("requested_formats"):
            stream_url = info["requested_formats"][0].get("url")
        if not stream_url:
            raise ExtractionError("No playable stream URL found for target platform.")

        # Validate extracted upstream CDN URL against SSRF, blocked_domains, and mobile HTTPS rule
        await validate_external_url_async(
            str(stream_url),
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
            require_https=(platform in ("android", "ios")),
        )

        is_live = bool(info.get("is_live"))
        vcodec = str(info.get("vcodec") or "")
        ext = str(info.get("ext") or "")
        if audio_only or vcodec == "none":
            media_type: MediaType = "audio"
            content_type = "audio/mp4" if ext == "m4a" else "audio/mpeg"
        elif is_live:
            media_type = "live"
            content_type = "application/vnd.apple.mpegurl"
        else:
            media_type = "video"
            content_type = "video/mp4"

        ttl = min(settings.streamCacheTtlSeconds, 300 if is_live else settings.streamCacheTtlSeconds)
        raw_headers = info.get("http_headers") or {}
        headers = {str(k): str(v) for k, v in raw_headers.items()} if isinstance(raw_headers, dict) else {}

        return ResolvedStream(
            stream_url=str(stream_url),
            media_type=media_type,
            content_type=content_type,
            is_live=is_live,
            title=str(info.get("title") or source_url)[:160],
            expires_at=time.monotonic() + ttl,
            http_headers=headers,
        )

    async def expand_playlist(
        self,
        playlist_url: str,
        settings: ServerSettings,
        *,
        max_items: int = 50,
    ) -> list[PlaylistEntrySource]:
        validated = await validate_external_url_async(
            playlist_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
        )

        direct_type = detect_media_type_from_url(validated, settings.defaults.audioExtensions)
        if direct_type is not None:
            return [
                PlaylistEntrySource(
                    url=validated,
                    title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                    mediaType=direct_type,
                )
            ]

        args = [
            "--no-config",
            "--no-warnings",
            "--flat-playlist",
            "--dump-single-json",
            "--socket-timeout",
            "15",
            "--proto",
            "http,https,m3u8,m3u8_native",
            "--playlist-end",
            str(max(1, min(max_items, 256))),
            "--",
            validated,
        ]
        async with self._semaphore:
            data = await self._run_ytdlp_json(args, timeout_s=45.0)

        raw_entries = data.get("entries")
        if raw_entries is None:
            raw_entries = [data]

        results: list[PlaylistEntrySource] = []
        for entry in raw_entries[:max_items]:
            if not isinstance(entry, dict):
                continue
            item_url = entry.get("webpage_url") or entry.get("url")
            if not item_url:
                continue
            if not str(item_url).startswith(("http://", "https://")):
                ie_key = str(entry.get("ie_key") or "").lower()
                if ie_key.startswith("youtube") or "youtube" in validated.lower():
                    item_url = f"https://www.youtube.com/watch?v={item_url}"
                else:
                    continue
            duration_raw = entry.get("duration")
            duration = float(duration_raw) if isinstance(duration_raw, (int, float)) and duration_raw >= 0 else 0.0
            is_live = bool(entry.get("live_status") == "is_live" or entry.get("is_live"))
            detected: MediaType = (
                "live"
                if is_live
                else (detect_media_type_from_url(str(item_url), settings.defaults.audioExtensions) or "video")
            )
            results.append(
                PlaylistEntrySource(
                    url=str(item_url),
                    title=str(entry.get("title") or item_url)[:160],
                    artist=str(entry.get("uploader") or entry.get("channel") or "")[:120],
                    duration=duration,
                    mediaType=detected,
                )
            )
        return results
