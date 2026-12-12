from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from urllib.parse import urlparse

from .models import DEFAULT_AUDIO_EXTENSIONS, MediaType, Platform, PlaylistEntrySource, ServerSettings
from .security import DnsResolver, validate_external_url
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)

DIRECT_VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm", ".m3u8")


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
    """Return a VRChat-compatible yt-dlp format selector for the target platform."""
    if audio_only:
        if platform in ("android", "ios"):
            return "bestaudio[protocol^=https][ext=m4a]/bestaudio[protocol^=https][ext=mp3]/bestaudio[protocol^=https]/bestaudio"
        return "bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio[ext=opus]/bestaudio"

    if platform == "android":
        # Meta Quest / Android: strictly HTTPS H.264 + AAC progressive MP4 or HTTPS HLS
        return (
            f"best[protocol^=https][vcodec^=avc1][acodec^=mp4a][height<={max_height_mobile}]/"
            f"best[protocol^=https][ext=mp4][acodec!=none][vcodec!=none][height<={max_height_mobile}]/"
            f"best[protocol^=https][protocol*=m3u8][height<={max_height_mobile}]/"
            f"best[protocol^=https][height<={max_height_mobile}]/best[protocol^=https]"
        )
    if platform == "ios":
        # iOS AVFoundation: strictly HTTPS H.264 + AAC progressive MP4 or HLS
        return (
            f"best[protocol^=https][vcodec^=avc1][acodec^=mp4a][height<={max_height_mobile}]/"
            f"best[protocol^=https][protocol*=m3u8][height<={max_height_mobile}]/"
            f"best[protocol^=https][ext=mp4][height<={max_height_mobile}]/best[protocol^=https]"
        )
    # PC (Windows): AVPro / UnityVideo support MP4, HLS, and higher resolutions
    return (
        f"best[vcodec^=avc1][acodec^=mp4a][height<={max_height_pc}]/"
        f"best[ext=mp4][acodec!=none][vcodec!=none][height<={max_height_pc}]/"
        f"best[height<={max_height_pc}]/best"
    )


class MediaResolver:
    """Resolves media URLs and playlists via yt-dlp with singleflight deduplication and TTL cache."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
    ) -> None:
        self.updater = updater
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._cache: dict[tuple[str, Platform, bool], ResolvedStream] = {}
        self._inflight_locks: dict[tuple[str, Platform, bool], asyncio.Lock] = {}

    def clear_cache(self) -> None:
        self._cache.clear()

    async def resolve_stream(
        self,
        source_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
    ) -> ResolvedStream:
        validated = validate_external_url(
            source_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
        )

        # Direct media files pass through cleanly without spawning yt-dlp
        direct_type = detect_media_type_from_url(validated, settings.defaults.audioExtensions)
        if direct_type is not None:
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
            return cached

        # Singleflight lock: 40 simultaneous VRChat clients trigger only 1 yt-dlp call
        lock = self._inflight_locks.setdefault(cache_key, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            cached = self._cache.get(cache_key)
            if cached and cached.expires_at > now:
                return cached

            resolved = await self._extract_with_ytdlp(validated, platform, settings, audio_only=audio_only)
            self._cache[cache_key] = resolved
            return resolved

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
            "--no-warnings",
            "--no-playlist",
            "--skip-download",
            "--dump-single-json",
            "-f",
            fmt,
            source_url,
        ]
        cmd, env = self.updater.build_ytdlp_command(args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30.0)
        except asyncio.TimeoutError as exc:
            raise ExtractionError("Media extraction timed out.") from exc
        except OSError as exc:
            raise ExtractionError(f"Failed to launch yt-dlp: {exc}") from exc

        if proc.returncode != 0:
            err = stderr.decode("utf-8", errors="replace").strip().splitlines()
            msg = err[-1] if err else "Unknown extraction error"
            raise ExtractionError(f"yt-dlp failed: {msg}")

        try:
            info = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ExtractionError("yt-dlp returned malformed JSON.") from exc

        stream_url = info.get("url")
        if not stream_url and info.get("requested_formats"):
            stream_url = info["requested_formats"][0].get("url")
        if not stream_url:
            raise ExtractionError("No playable stream URL found for target platform.")

        # Validate the extracted upstream CDN URL as well (prevents SSRF via redirects/playlists)
        validate_external_url(
            stream_url,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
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
            stream_url=stream_url,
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
        validated = validate_external_url(
            playlist_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
        )

        # Single direct media file treated as a 1-item playlist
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
            "--no-warnings",
            "--flat-playlist",
            "--dump-single-json",
            "--playlist-end",
            str(max(1, min(max_items, 256))),
            validated,
        ]
        cmd, env = self.updater.build_ytdlp_command(args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=45.0)
        except asyncio.TimeoutError as exc:
            raise ExtractionError("Playlist expansion timed out.") from exc
        except OSError as exc:
            raise ExtractionError(f"Failed to launch yt-dlp: {exc}") from exc

        if proc.returncode != 0:
            err = stderr.decode("utf-8", errors="replace").strip().splitlines()
            msg = err[-1] if err else "Unknown playlist extraction error"
            raise ExtractionError(f"Playlist expansion failed: {msg}")

        data = json.loads(stdout.decode("utf-8"))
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
                # YouTube flat-playlist entries sometimes contain raw video IDs
                if entry.get("ie_key", "").lower().startswith("youtube") or "youtube" in validated.lower():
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
