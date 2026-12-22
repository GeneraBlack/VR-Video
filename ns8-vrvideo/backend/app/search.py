from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, Literal
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

import httpx
from pydantic import BaseModel, Field

from . import SERVER_VERSION
from .community import sanitize_text
from .models import CommunitySubmission, MediaType, ResolvedServerListTarget, ServerListSourceConfig, ServerSettings
from .radio import clear_radio_cache, search_radio_stations
from .resolver import ytdlp_js_runtime_args
from .security import DnsResolver, UnsafeUrlError, validate_external_url_async
from .server_lists import _extract_karamoe_fields, extract_series_episode_info
from .transcoder import build_jellyfin_audio_stream_url
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)

SearchSourceFilter = Literal["all", "jellyfin", "catalog", "youtube", "twitch", "soundcloud", "karaoke", "karamoe", "radio"]
SearchMediaTypeFilter = Literal["all", "movie", "episode", "audio", "video"]

DEFAULT_SEARCH_CACHE_TTL_SECONDS = 600.0  # 10 minutes
DEFAULT_MAX_CACHE_ENTRIES = 256
DEFAULT_MAX_CONCURRENT_YTDLP = 2
DEFAULT_JELLYFIN_LIMIT = 25
DEFAULT_YOUTUBE_LIMIT = 10
DEFAULT_SOUNDCLOUD_LIMIT = 10
MAX_SEARCH_QUERY_LENGTH = 120
YTDLP_SEARCH_TIMEOUT_SECONDS = 20.0
TWITCH_LOOKUP_TIMEOUT_SECONDS = 12.0

_REDACTED_QUERY_KEYS: frozenset[str] = frozenset({"api_key", "apikey", "token", "x-emby-token"})
_EPISODE_PATTERN = re.compile(r"\bS\d{1,2}E\d{1,3}\b", re.IGNORECASE)
_TWITCH_CHANNEL_RE = re.compile(r"^[A-Za-z0-9_]{2,25}$")
_TWITCH_RESERVED_SEGMENTS: frozenset[str] = frozenset(
    {"videos", "clip", "clips", "collections", "directory", "search", "settings", "downloads"}
)


class _YtdlpSearchError(RuntimeError):
    """Internal error carrying raw stderr for friendly classification without leaking secrets."""

    def __init__(self, message: str, *, stderr: str = "") -> None:
        super().__init__(message)
        self.stderr = stderr


def extract_twitch_channel(query: str, *, allow_bare: bool = False) -> str | None:
    """Extract a canonical lowercase Twitch channel handle from URLs, `twitch:<ch>`, or bare handles."""
    raw = (query or "").strip()
    if not raw:
        return None
    low = raw.lower()

    if low.startswith("twitch:"):
        cand = raw[7:].strip().lstrip("@/")
        if "/" in cand or "?" in cand or "#" in cand:
            return None
        if _TWITCH_CHANNEL_RE.match(cand) and cand.lower() not in _TWITCH_RESERVED_SEGMENTS:
            return cand.lower()
        return None

    url_candidate = ""
    if low.startswith(("http://", "https://")):
        url_candidate = raw
    elif low.startswith(("twitch.tv/", "www.twitch.tv/", "m.twitch.tv/")):
        url_candidate = f"https://{raw}"

    if url_candidate:
        try:
            parts = urlsplit(url_candidate)
        except ValueError:
            return None
        host = (parts.hostname or "").lower().rstrip(".")
        if host not in ("twitch.tv", "www.twitch.tv", "m.twitch.tv"):
            return None
        segments = [seg for seg in (parts.path or "").split("/") if seg]
        if len(segments) != 1:
            return None
        cand = segments[0]
        if cand.lower() in _TWITCH_RESERVED_SEGMENTS:
            return None
        if _TWITCH_CHANNEL_RE.match(cand):
            return cand.lower()
        return None

    if allow_bare and _TWITCH_CHANNEL_RE.match(raw) and low not in _TWITCH_RESERVED_SEGMENTS:
        return low
    return None


def redact_api_key(url: str) -> str:
    """Remove sensitive API key / token query parameters from any URL before returning it publicly."""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return ""
    if not parts.query:
        return raw
    kept = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in _REDACTED_QUERY_KEYS
    ]
    new_query = urlencode(kept, doseq=True)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def sanitize_search_query(raw_query: str) -> str:
    """Clean a user search query against control characters and excessive length."""
    cleaned = sanitize_text(raw_query, MAX_SEARCH_QUERY_LENGTH)
    return cleaned.strip()


def _format_duration_label(seconds: float) -> str:
    if seconds <= 0:
        return ""
    mins = int(round(seconds / 60.0))
    if mins <= 0:
        return f"{int(round(seconds))}s"
    if mins >= 60:
        return f"{mins // 60}h {mins % 60:02d}m"
    return f"{mins}m"


class SearchResultItem(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    source: Literal["jellyfin", "catalog", "youtube", "twitch", "soundcloud", "radio"]
    sourceId: str = Field(default="", max_length=64)
    sourceName: str = Field(default="", max_length=120)
    title: str = Field(min_length=1, max_length=160)
    subtitle: str = Field(default="", max_length=160)
    artist: str = Field(default="", max_length=120)
    duration: float = Field(default=0.0, ge=0.0)
    mediaType: MediaType = "video"
    itemType: Literal["movie", "episode", "audio", "video", "live"] = "video"
    url: str = Field(min_length=1, max_length=2048)
    thumbnailUrl: str = Field(default="", max_length=2048)
    hasThumbnail: bool = False
    isKaraoke: bool = False
    slot: int | None = None
    jellyfinItemId: str = Field(default="", max_length=128)
    seriesName: str = Field(default="", max_length=160)
    seasonNumber: int = Field(default=0, ge=0)
    episodeNumber: int = Field(default=0, ge=0)


class SearchResponsePayload(BaseModel):
    query: str
    source: str
    mediaType: str
    cached: bool = False
    count: int = 0
    results: list[SearchResultItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class LiveSearchService:
    """Live media search across Jellyfin libraries, cached JSON catalogs, and YouTube (yt-dlp)."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        http_client: httpx.AsyncClient | None = None,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        cache_ttl_seconds: float = DEFAULT_SEARCH_CACHE_TTL_SECONDS,
        max_cache_entries: int = DEFAULT_MAX_CACHE_ENTRIES,
        max_concurrent_ytdlp: int = DEFAULT_MAX_CONCURRENT_YTDLP,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.updater = updater
        self._http_client = http_client
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._cache_ttl_seconds = max(5.0, float(cache_ttl_seconds))
        self._max_cache_entries = max(16, int(max_cache_entries))
        self._yt_semaphore = asyncio.Semaphore(max(1, int(max_concurrent_ytdlp)))
        self._clock = clock
        self._cache: OrderedDict[str, tuple[float, SearchResponsePayload]] = OrderedDict()

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def clear_cache(self) -> None:
        self._cache.clear()
        clear_radio_cache()

    def _prune_cache(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._cache.items() if exp <= now]
        for k in expired:
            self._cache.pop(k, None)
        while len(self._cache) > self._max_cache_entries:
            self._cache.popitem(last=False)

    @staticmethod
    def _normalize_source_filter(source: str) -> SearchSourceFilter:
        val = (source or "all").strip().lower()
        if val in ("jellyfin", "youtube", "catalog", "twitch", "soundcloud", "karaoke", "karamoe", "radio", "all"):
            return val  # type: ignore[return-value]
        if val in ("karaoke_mugen", "karaoke-mugen", "kara.moe"):
            return "karamoe"
        if val in ("sc", "sound_cloud"):
            return "soundcloud"
        if val in ("lyrics", "sing"):
            return "karaoke"
        if val in ("webradio", "internetradio", "stations"):
            return "radio"
        if val in ("json_catalog", "m3u_catalog", "manual", "server_lists"):
            return "catalog"
        return "all"

    @staticmethod
    def _normalize_media_type(media_type: str) -> SearchMediaTypeFilter:
        val = (media_type or "all").strip().lower()
        if val in ("all", "movie", "episode", "audio", "video"):
            return val  # type: ignore[return-value]
        if val in ("movies", "film", "films"):
            return "movie"
        if val in ("series", "episodes", "show", "shows"):
            return "episode"
        if val in ("music", "track", "song"):
            return "audio"
        return "all"

    @staticmethod
    def _sources_fingerprint(
        sources: list[ServerListSourceConfig],
        cached_count: int,
        settings: ServerSettings | None = None,
        community_count: int = 0,
        community_head: str = "",
    ) -> str:
        parts = [f"{s.id}:{s.kind}:{(s.baseUrl or '')}:{s.parentId}" for s in sources]
        policy = ""
        if settings is not None:
            allow = ",".join(sorted(d.strip().lower() for d in settings.allowedDomains if d.strip()))
            block = ",".join(sorted(d.strip().lower() for d in settings.blockedDomains if d.strip()))
            policy = f"|A:{allow}|B:{block}|R:{int(settings.enableRadioDirectory)}"
        raw = "|".join(parts) + f"#{cached_count}|C:{community_count}:{community_head}{policy}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]

    async def search(
        self,
        query: str,
        *,
        source: str = "all",
        media_type: str = "all",
        limit: int = DEFAULT_JELLYFIN_LIMIT,
        settings: ServerSettings | None = None,
        server_list_sources: list[ServerListSourceConfig] | None = None,
        cached_entries: list[ResolvedServerListTarget] | None = None,
        community_entries: list[CommunitySubmission] | None = None,
        community_title: str = "Community (Global)",
    ) -> SearchResponsePayload:
        clean_query = sanitize_search_query(query)
        norm_source = self._normalize_source_filter(source)
        norm_media = self._normalize_media_type(media_type)
        capped_limit = max(1, min(int(limit), 50))
        active_settings = settings or ServerSettings()
        sources_list = list(server_list_sources or [])
        cached_list = list(cached_entries or [])
        community_list = list(community_entries or [])
        community_head = f"{community_list[0].id}:{community_list[0].submittedAt}" if community_list else ""

        if not clean_query and norm_source != "radio":
            return SearchResponsePayload(
                query="",
                source=norm_source,
                mediaType=norm_media,
                cached=False,
                count=0,
                results=[],
            )

        if norm_source == "radio" and not active_settings.enableRadioDirectory:
            return SearchResponsePayload(
                query=clean_query,
                source="radio",
                mediaType=norm_media,
                cached=False,
                count=0,
                results=[],
                warnings=["Radio directory is disabled on this server."],
            )

        fp = self._sources_fingerprint(
            sources_list,
            len(cached_list),
            active_settings,
            community_count=len(community_list),
            community_head=community_head,
        )
        cache_key = f"{clean_query.lower()}|{norm_source}|{norm_media}|{capped_limit}|{fp}"
        now = self._clock()
        self._prune_cache(now)
        hit = self._cache.get(cache_key)
        if hit is not None and hit[0] > now:
            self._cache.move_to_end(cache_key)
            return hit[1].model_copy(update={"cached": True})

        results: list[SearchResultItem] = []
        warnings: list[str] = []

        tasks: list[tuple[str, Any]] = []
        twitch_channel = extract_twitch_channel(clean_query, allow_bare=(norm_source == "twitch"))
        if norm_source == "twitch":
            if twitch_channel:
                tasks.append(("twitch", self._lookup_twitch_channel(twitch_channel, active_settings)))
            else:
                warnings.append("Enter a Twitch channel name or twitch.tv/<channel> URL")
        elif norm_source == "all" and twitch_channel:
            tasks.append(("twitch", self._lookup_twitch_channel(twitch_channel, active_settings)))

        if norm_source in ("all", "jellyfin"):
            tasks.append(
                (
                    "jellyfin",
                    self._search_jellyfin_sources(
                        clean_query,
                        sources_list,
                        active_settings,
                        media_type=norm_media,
                        limit=min(capped_limit, DEFAULT_JELLYFIN_LIMIT),
                    ),
                )
            )
        if norm_source in ("all", "youtube"):
            tasks.append(
                (
                    "youtube",
                    self._search_youtube(
                        clean_query,
                        active_settings,
                        media_type=norm_media,
                        limit=min(capped_limit, DEFAULT_YOUTUBE_LIMIT),
                    ),
                )
            )
        if norm_source == "karaoke":
            karaoke_query = f"{clean_query} karaoke lyrics instrumental"
            tasks.append(
                (
                    "karaoke",
                    self._search_youtube(
                        karaoke_query,
                        active_settings,
                        media_type=norm_media,
                        limit=min(capped_limit, DEFAULT_YOUTUBE_LIMIT),
                        is_karaoke=True,
                    ),
                )
            )
            if cached_list:
                kara_cached = [
                    e
                    for e in cached_list
                    if e.listId.startswith("karamoe")
                    or "karaoke" in (e.title or "").lower()
                    or "karaoke" in (e.subtitle or "").lower()
                ]
                if kara_cached:
                    results.extend(
                        self._search_cached_entries(
                            clean_query,
                            kara_cached,
                            sources_list,
                            media_type=norm_media,
                            limit=capped_limit,
                        )
                    )
        if norm_source == "karamoe":
            tasks.append(
                (
                    "karamoe",
                    self._search_kara_moe(
                        clean_query,
                        active_settings,
                        media_type=norm_media,
                        limit=min(capped_limit, DEFAULT_YOUTUBE_LIMIT),
                    ),
                )
            )
        if norm_source == "soundcloud":
            tasks.append(
                (
                    "soundcloud",
                    self._search_soundcloud(
                        clean_query,
                        active_settings,
                        limit=min(capped_limit, DEFAULT_SOUNDCLOUD_LIMIT),
                    ),
                )
            )
        if norm_source == "radio":
            tasks.append(
                (
                    "radio",
                    self._search_radio(
                        clean_query,
                        active_settings,
                        limit=capped_limit,
                    ),
                )
            )

        # Cached json_catalog / manual entries & community entries are searched synchronously in-memory
        if norm_source in ("all", "catalog") and cached_list:
            catalog_hits = self._search_cached_entries(
                clean_query,
                cached_list,
                sources_list,
                media_type=norm_media,
                limit=capped_limit,
            )
            results.extend(catalog_hits)
        if norm_source in ("all", "catalog") and community_list:
            community_hits = self._search_community_entries(
                clean_query,
                community_list,
                community_title=community_title,
                media_type=norm_media,
                limit=capped_limit,
            )
            results.extend(community_hits)

        if tasks:
            gathered = await asyncio.gather(*(t[1] for t in tasks), return_exceptions=True)
            for (label, _), outcome in zip(tasks, gathered):
                if isinstance(outcome, Exception):
                    logger.warning("Live search backend '%s' failed: %s", label, outcome)
                    warnings.append(f"{label} search temporarily unavailable")
                elif label == "twitch":
                    tw_items, tw_warning = outcome
                    results.extend(tw_items)
                    if tw_warning:
                        warnings.append(tw_warning)
                else:
                    results.extend(outcome)

        # Deduplicate results by canonical redacted URL and jellyfinItemId while preserving order
        deduped: list[SearchResultItem] = []
        seen_urls: set[str] = set()
        seen_jf_ids: set[str] = set()
        for item in results:
            key_url = item.url.strip()
            jf_id = item.jellyfinItemId.strip()
            if key_url in seen_urls:
                continue
            if jf_id and jf_id in seen_jf_ids:
                continue
            seen_urls.add(key_url)
            if jf_id:
                seen_jf_ids.add(jf_id)
            deduped.append(item)

        payload = SearchResponsePayload(
            query=clean_query,
            source=norm_source,
            mediaType=norm_media,
            cached=False,
            count=len(deduped),
            results=deduped,
            warnings=warnings,
        )
        # Only cache clean responses without upstream failure warnings
        if not warnings:
            self._prune_cache(self._clock())
            self._cache[cache_key] = (self._clock() + self._cache_ttl_seconds, payload)
            self._cache.move_to_end(cache_key)
        return payload

    async def _search_jellyfin_sources(
        self,
        query: str,
        sources: list[ServerListSourceConfig],
        settings: ServerSettings,
        *,
        media_type: SearchMediaTypeFilter,
        limit: int,
    ) -> list[SearchResultItem]:
        jf_sources = [s for s in sources if s.kind == "jellyfin" and s.baseUrl]
        if not jf_sources:
            return []

        if media_type == "movie":
            include_types = "Movie"
        elif media_type == "episode":
            include_types = "Episode"
        elif media_type == "audio":
            include_types = "Audio"
        elif media_type == "video":
            include_types = "Movie,Episode"
        else:
            include_types = "Movie,Episode,Audio"

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            timeout=httpx.Timeout(10.0, read=20.0),
        )
        items_out: list[SearchResultItem] = []
        queried_roots: set[tuple[str, str, str]] = set()
        seen_item_ids: set[str] = set()

        try:
            for src in jf_sources:
                assert src.baseUrl is not None
                raw_base = src.baseUrl.strip().rstrip("/")
                root_key = (raw_base.lower(), src.parentId.strip(), src.apiKey)
                if root_key in queried_roots:
                    continue
                queried_roots.add(root_key)

                try:
                    base = (
                        await validate_external_url_async(
                            raw_base,
                            allowed_domains=settings.allowedDomains or None,
                            blocked_domains=settings.blockedDomains or None,
                            dns_resolver=self._dns_resolver,
                            resolve_dns=self._resolve_dns,
                        )
                    ).rstrip("/")
                except UnsafeUrlError as exc:
                    logger.warning("Skipping unsafe Jellyfin source %s: %s", src.id, exc)
                    continue

                headers: dict[str, str] = {"Accept": "application/json"}
                if src.apiKey:
                    headers["X-Emby-Token"] = src.apiKey

                params: dict[str, str | int] = {
                    "searchTerm": query,
                    "recursive": "true",
                    "includeItemTypes": include_types,
                    "limit": max(1, min(limit, DEFAULT_JELLYFIN_LIMIT)),
                    "fields": "Genres,RunTimeTicks,ProductionYear,SeriesName,ParentIndexNumber,IndexNumber,Artists,ImageTags,MediaSources",
                }
                if media_type == "episode":
                    params["sortBy"] = "SeriesSortName,ParentIndexNumber,IndexNumber"
                    params["sortOrder"] = "Ascending"
                if src.parentId:
                    params["parentId"] = src.parentId

                req_url = f"{base}/Items?{urlencode(params)}"
                resp = await client.get(req_url, headers=headers)
                if resp.status_code != 200:
                    raise RuntimeError(f"Jellyfin search returned HTTP {resp.status_code}")

                data = resp.json()
                raw_items = data.get("Items") if isinstance(data, dict) else None
                if not isinstance(raw_items, list):
                    continue

                for raw in raw_items:
                    if not isinstance(raw, dict):
                        continue
                    item_id = sanitize_text(str(raw.get("Id") or ""), 128)
                    if not item_id or item_id in seen_item_ids:
                        continue
                    seen_item_ids.add(item_id)

                    safe_id = quote(item_id, safe="")
                    raw_type = str(raw.get("Type") or "").strip().lower()
                    raw_media_sources = raw.get("MediaSources")
                    primary_ms = (
                        raw_media_sources[0]
                        if isinstance(raw_media_sources, list)
                        and raw_media_sources
                        and isinstance(raw_media_sources[0], dict)
                        else None
                    )
                    if raw_type == "audio":
                        public_stream = redact_api_key(
                            build_jellyfin_audio_stream_url(base, item_id, primary_ms, api_key="")
                        )
                        mt: MediaType = "audio"
                        item_type: Literal["movie", "episode", "audio", "video", "live"] = "audio"
                    elif raw_type == "episode":
                        public_stream = redact_api_key(f"{base}/Videos/{safe_id}/stream.mp4?Static=true")
                        mt = "video"
                        item_type = "episode"
                    else:
                        public_stream = redact_api_key(f"{base}/Videos/{safe_id}/stream.mp4?Static=true")
                        mt = "video"
                        item_type = "movie" if raw_type == "movie" else "video"

                    series_name = sanitize_text(str(raw.get("SeriesName") or ""), 80)
                    base_name = sanitize_text(str(raw.get("Name") or ""), 120)
                    year = raw.get("ProductionYear")
                    season_num = raw.get("ParentIndexNumber")
                    ep_num = raw.get("IndexNumber")

                    if series_name and raw_type == "episode":
                        code = ""
                        if isinstance(season_num, int) and isinstance(ep_num, int):
                            code = f" S{season_num:02d}E{ep_num:02d}"
                        elif isinstance(ep_num, int):
                            code = f" E{ep_num:02d}"
                        title = f"{series_name}{code}"
                        if base_name and base_name.lower() not in title.lower():
                            title = f"{title} - {base_name}"
                    else:
                        title = base_name or item_id
                        if isinstance(year, int) and year > 1800 and f"({year})" not in title:
                            title = f"{title} ({year})"

                    if raw_type == "episode":
                        parsed_series, parsed_season, parsed_ep = extract_series_episode_info(
                            title,
                            series_name=series_name,
                            season_num=season_num,
                            ep_num=ep_num,
                        )
                        parsed_series = sanitize_text(parsed_series, 160)
                    else:
                        parsed_series, parsed_season, parsed_ep = "", 0, 0

                    ticks = raw.get("RunTimeTicks")
                    duration = float(ticks) / 10_000_000.0 if isinstance(ticks, (int, float)) and ticks > 0 else 0.0

                    artists = raw.get("Artists")
                    artist_str = (
                        sanitize_text(", ".join(str(a) for a in artists[:2]), 120)
                        if isinstance(artists, list)
                        else ""
                    )

                    sub_parts: list[str] = []
                    genres = raw.get("Genres")
                    if isinstance(genres, list):
                        g_str = sanitize_text(", ".join(str(g) for g in genres[:3]), 70)
                        if g_str:
                            sub_parts.append(g_str)
                    if artist_str:
                        sub_parts.append(artist_str[:60])
                    dur_lbl = _format_duration_label(duration)
                    if dur_lbl:
                        sub_parts.append(dur_lbl)

                    image_tags = raw.get("ImageTags")
                    has_thumb = bool(
                        (isinstance(image_tags, dict) and image_tags.get("Primary"))
                        or raw.get("PrimaryImageTag")
                        or raw.get("SeriesPrimaryImageTag")
                    )
                    # Redacted public thumbnail URL (never contains api_key!)
                    thumb_url = (
                        redact_api_key(f"{base}/Items/{safe_id}/Images/Primary?maxWidth=512&quality=80")
                        if has_thumb
                        else ""
                    )

                    items_out.append(
                        SearchResultItem(
                            id=f"jf:{src.id}:{item_id}"[:128],
                            source="jellyfin",
                            sourceId=src.id,
                            sourceName=sanitize_text(src.title, 120) or src.id,
                            title=sanitize_text(title, 160) or item_id,
                            subtitle=sanitize_text(" · ".join(sub_parts), 160),
                            artist=artist_str,
                            duration=max(0.0, duration),
                            mediaType=mt,
                            itemType=item_type,
                            url=public_stream[:2048],
                            thumbnailUrl=thumb_url[:2048],
                            hasThumbnail=has_thumb,
                            jellyfinItemId=item_id,
                            seriesName=parsed_series,
                            seasonNumber=parsed_season,
                            episodeNumber=parsed_ep,
                        )
                    )
        finally:
            if own_client:
                await client.aclose()

        return items_out[:limit]

    def _search_cached_entries(
        self,
        query: str,
        cached_entries: list[ResolvedServerListTarget],
        sources: list[ServerListSourceConfig],
        *,
        media_type: SearchMediaTypeFilter,
        limit: int,
    ) -> list[SearchResultItem]:
        source_by_id = {s.id: s for s in sources}
        tokens = [t for t in query.lower().split() if t]
        if not tokens:
            return []

        scored: list[tuple[int, SearchResultItem]] = []
        for entry in cached_entries:
            src = source_by_id.get(entry.listId)
            # Only search cached catalogs (json_catalog, m3u_catalog, manual, etc.); Jellyfin is queried live.
            if src is not None and src.kind == "jellyfin":
                continue

            parsed_series, parsed_season, parsed_ep = extract_series_episode_info(
                entry.title,
                series_name=entry.seriesName,
                season_num=entry.seasonNumber if entry.seasonNumber > 0 else None,
                ep_num=entry.episodeNumber if entry.episodeNumber > 0 else None,
            )
            parsed_series = sanitize_text(parsed_series, 160)

            title_low = entry.title.lower()
            haystack = f"{title_low} {parsed_series.lower()} {entry.subtitle.lower()} {entry.listId.lower()}"
            if not all(tok in haystack for tok in tokens):
                continue

            is_episode = bool(parsed_series) or bool(_EPISODE_PATTERN.search(entry.title))
            if media_type == "audio" and entry.mediaType != "audio":
                continue
            if media_type == "episode" and (entry.mediaType != "video" or not is_episode):
                continue
            if media_type == "movie" and (entry.mediaType != "video" or is_episode):
                continue
            if media_type == "video" and entry.mediaType != "video":
                continue

            public_url = redact_api_key(entry.publicSourceUrl or entry.sourceUrl)
            if not public_url.lower().startswith(("http://", "https://")):
                continue

            if entry.mediaType == "audio":
                itype: Literal["movie", "episode", "audio", "video", "live"] = "audio"
            elif entry.mediaType == "live":
                itype = "live"
            elif is_episode:
                itype = "episode"
            else:
                itype = "movie"

            has_thumb = bool(entry.thumbnailUrl) and entry.slot >= 0
            thumb_url = f"/api/v1/server-lists/thumb/{entry.slot}.jpg" if has_thumb else ""

            score = 0 if title_low.startswith(tokens[0]) else (1 if tokens[0] in title_low else 2)
            scored.append(
                (
                    score,
                    SearchResultItem(
                        id=f"cat:{entry.listId}:{entry.slot}"[:128],
                        source="catalog",
                        sourceId=entry.listId,
                        sourceName=sanitize_text(src.title, 120) if src else entry.listId,
                        title=sanitize_text(entry.title, 160) or public_url,
                        subtitle=sanitize_text(entry.subtitle, 160),
                        artist="",
                        duration=max(0.0, float(entry.duration or 0.0)),
                        mediaType=entry.mediaType,
                        itemType=itype,
                        url=public_url[:2048],
                        thumbnailUrl=thumb_url,
                        hasThumbnail=has_thumb,
                        slot=entry.slot,
                        jellyfinItemId=entry.jellyfinItemId,
                        seriesName=parsed_series,
                        seasonNumber=parsed_season,
                        episodeNumber=parsed_ep,
                    ),
                )
            )

        scored.sort(key=lambda pair: (pair[0], pair[1].title.lower()))
        return [item for _, item in scored[:limit]]

    def _search_community_entries(
        self,
        query: str,
        community_entries: list[CommunitySubmission],
        *,
        community_title: str,
        media_type: SearchMediaTypeFilter,
        limit: int,
    ) -> list[SearchResultItem]:
        tokens = [t for t in query.lower().split() if t]
        if not tokens:
            return []

        source_label = sanitize_text(community_title, 120) or "Community (Global)"
        scored: list[tuple[int, int, SearchResultItem]] = []
        for idx, entry in enumerate(community_entries):
            title_low = entry.title.lower()
            haystack = f"{title_low} {entry.artist.lower()} {entry.submittedBy.lower()} {entry.url.lower()}"
            if not all(tok in haystack for tok in tokens):
                continue

            is_episode = bool(_EPISODE_PATTERN.search(entry.title))
            if media_type == "audio" and entry.mediaType != "audio":
                continue
            if media_type == "episode" and (entry.mediaType != "video" or not is_episode):
                continue
            if media_type == "movie" and (entry.mediaType != "video" or is_episode):
                continue
            if media_type == "video" and entry.mediaType != "video":
                continue

            public_url = redact_api_key(entry.url)
            if not public_url.lower().startswith(("http://", "https://")):
                continue

            if entry.mediaType == "audio":
                itype: Literal["movie", "episode", "audio", "video", "live"] = "audio"
            elif entry.mediaType == "live":
                itype = "live"
            elif is_episode:
                itype = "episode"
            else:
                itype = "video"

            sub_parts: list[str] = []
            if entry.artist:
                sub_parts.append(entry.artist)
            if entry.submittedBy:
                sub_parts.append(f"by {entry.submittedBy}")

            score = 0 if title_low.startswith(tokens[0]) else (1 if tokens[0] in title_low else 2)
            scored.append(
                (
                    score,
                    idx,
                    SearchResultItem(
                        id=f"comm:{entry.id}"[:128],
                        source="catalog",
                        sourceId="community",
                        sourceName=source_label,
                        title=sanitize_text(entry.title, 160) or public_url,
                        subtitle=sanitize_text(" · ".join(sub_parts), 160),
                        artist=sanitize_text(entry.artist, 120),
                        duration=0.0,
                        mediaType=entry.mediaType,
                        itemType=itype,
                        url=public_url[:2048],
                        thumbnailUrl="",
                        hasThumbnail=False,
                    ),
                )
            )

        scored.sort(key=lambda triple: (triple[0], triple[1]))
        return [item for _, _, item in scored[:limit]]

    async def _search_youtube(
        self,
        query: str,
        settings: ServerSettings,
        *,
        media_type: SearchMediaTypeFilter,
        limit: int,
        is_karaoke: bool = False,
    ) -> list[SearchResultItem]:
        # Respect blockedDomains and allowedDomains policy for YouTube
        if settings.blockedDomains or settings.allowedDomains:
            try:
                await validate_external_url_async(
                    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                    allowed_domains=settings.allowedDomains or None,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=False,
                )
            except UnsafeUrlError:
                return []

        yt_limit = max(1, min(int(limit), DEFAULT_YOUTUBE_LIMIT))
        search_expr = f"ytsearch{yt_limit}:{query}"
        args = [
            "--no-config",
            "--no-warnings",
            "--no-check-certificates",
            "--flat-playlist",
            "--dump-single-json",
            *ytdlp_js_runtime_args(),
            "--socket-timeout",
            "12",
            "--",
            search_expr,
        ]

        async with self._yt_semaphore:
            data = await self._run_ytdlp_search_json(args)

        raw_entries = data.get("entries")
        if not isinstance(raw_entries, list):
            return []

        out: list[SearchResultItem] = []
        for entry in raw_entries[:yt_limit]:
            if not isinstance(entry, dict):
                continue
            vid_id = sanitize_text(str(entry.get("id") or ""), 32)
            raw_url = str(entry.get("webpage_url") or entry.get("url") or "").strip()
            if raw_url and not raw_url.lower().startswith(("http://", "https://")):
                if vid_id:
                    raw_url = f"https://www.youtube.com/watch?v={quote(vid_id, safe='')}"
                else:
                    raw_url = f"https://www.youtube.com/watch?v={quote(raw_url, safe='')}"
            elif not raw_url and vid_id:
                raw_url = f"https://www.youtube.com/watch?v={quote(vid_id, safe='')}"

            if not raw_url.lower().startswith(("http://", "https://")):
                continue

            is_live = bool(entry.get("live_status") == "is_live" or entry.get("is_live"))
            if media_type == "audio":
                mt: MediaType = "audio"
                itype: Literal["movie", "episode", "audio", "video", "live"] = "audio"
            elif is_live:
                mt = "live"
                itype = "live"
            else:
                mt = "video"
                itype = "video"

            title = sanitize_text(str(entry.get("title") or ""), 160) or raw_url
            channel = sanitize_text(str(entry.get("uploader") or entry.get("channel") or ""), 120)
            dur_raw = entry.get("duration")
            duration = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw >= 0 else 0.0

            sub_parts: list[str] = []
            if channel:
                sub_parts.append(channel[:80])
            dur_lbl = "LIVE" if is_live else _format_duration_label(duration)
            if dur_lbl:
                sub_parts.append(dur_lbl)

            thumb = ""
            raw_thumb = entry.get("thumbnail")
            if isinstance(raw_thumb, str) and raw_thumb.lower().startswith(("http://", "https://")):
                thumb = raw_thumb.strip()
            elif isinstance(entry.get("thumbnails"), list) and entry["thumbnails"]:
                for cand in reversed(entry["thumbnails"]):
                    if isinstance(cand, dict) and isinstance(cand.get("url"), str):
                        u = cand["url"].strip()
                        if u.lower().startswith(("http://", "https://")):
                            thumb = u
                            break

            out.append(
                SearchResultItem(
                    id=f"yt:{vid_id or hashlib.sha256(raw_url.encode('utf-8')).hexdigest()[:12]}"[:128],
                    source="youtube",
                    sourceId="karaoke" if is_karaoke else "youtube",
                    sourceName="YouTube Karaoke" if is_karaoke else "YouTube",
                    title=title,
                    subtitle=sanitize_text(" · ".join(sub_parts), 160),
                    artist=channel,
                    duration=duration,
                    mediaType=mt,
                    itemType=itype,
                    url=raw_url[:2048],
                    thumbnailUrl=thumb[:2048],
                    hasThumbnail=bool(thumb),
                    isKaraoke=is_karaoke,
                )
            )
        return out

    async def _search_kara_moe(
        self,
        query: str,
        settings: ServerSettings,
        *,
        media_type: SearchMediaTypeFilter,
        limit: int,
    ) -> list[SearchResultItem]:
        """Search the open Karaoke Mugen catalog (`kara.moe`, 24k+ hardsubbed karaoke tracks)."""
        target_url = "https://kara.moe/api/karas/search"
        try:
            await validate_external_url_async(
                target_url,
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=False,
            )
        except UnsafeUrlError:
            return []

        cap = max(1, min(int(limit), DEFAULT_YOUTUBE_LIMIT))
        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(3.5, read=5.0))
        try:
            resp = await client.get(
                target_url,
                params={"filter": query, "size": cap, "order": "played"},
                headers={"Accept": "application/json", "User-Agent": f"VR-Video/{SERVER_VERSION}"},
            )
            if resp.status_code != 200:
                return []
            payload = resp.json()
        finally:
            if own_client:
                await client.aclose()

        raw_rows = payload.get("content") if isinstance(payload, dict) else None
        if not isinstance(raw_rows, list):
            return []

        out: list[SearchResultItem] = []
        for row in raw_rows:
            if not isinstance(row, dict):
                continue
            parsed = _extract_karamoe_fields(row, "https://kara.moe", settings.defaults.audioExtensions)
            if parsed is None:
                continue
            k_url, k_title, k_sub, k_type, k_dur = parsed
            if media_type == "audio" and k_type != "audio":
                continue
            if media_type in ("movie", "video") and k_type != "video":
                continue
            kid = sanitize_text(str(row.get("kid") or ""), 64) or hashlib.sha256(k_url.encode("utf-8")).hexdigest()[:12]
            out.append(
                SearchResultItem(
                    id=f"karamoe:{kid}"[:128],
                    source="catalog",
                    sourceId="karamoe",
                    sourceName="Karaoke Mugen",
                    title=k_title,
                    subtitle=k_sub,
                    duration=k_dur,
                    mediaType=k_type,
                    itemType="video" if k_type == "video" else "audio",
                    url=k_url[:2048],
                    hasThumbnail=False,
                    isKaraoke=True,
                )
            )
            if len(out) >= cap:
                break
        return out

    async def _search_soundcloud(
        self,
        query: str,
        settings: ServerSettings,
        *,
        limit: int,
    ) -> list[SearchResultItem]:
        # Respect blockedDomains and allowedDomains policy for SoundCloud
        if settings.blockedDomains or settings.allowedDomains:
            try:
                await validate_external_url_async(
                    "https://soundcloud.com/discover",
                    allowed_domains=settings.allowedDomains or None,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=False,
                )
            except UnsafeUrlError:
                return []

        sc_limit = max(1, min(int(limit), DEFAULT_SOUNDCLOUD_LIMIT))
        search_expr = f"scsearch{sc_limit}:{query}"
        args = [
            "--no-config",
            "--no-warnings",
            "--no-check-certificates",
            "--flat-playlist",
            "--dump-single-json",
            *ytdlp_js_runtime_args(),
            "--socket-timeout",
            "12",
            "--",
            search_expr,
        ]

        async with self._yt_semaphore:
            data = await self._run_ytdlp_search_json(args)

        raw_entries = data.get("entries")
        if not isinstance(raw_entries, list):
            return []

        out: list[SearchResultItem] = []
        for entry in raw_entries[:sc_limit]:
            if not isinstance(entry, dict):
                continue
            track_id = sanitize_text(str(entry.get("id") or ""), 48)
            raw_url = str(entry.get("webpage_url") or entry.get("url") or "").strip()
            if raw_url.startswith("/"):
                raw_url = f"https://soundcloud.com{raw_url}"
            if not raw_url.lower().startswith(("http://", "https://")):
                continue

            title = sanitize_text(str(entry.get("title") or ""), 160) or raw_url
            artist = sanitize_text(str(entry.get("uploader") or entry.get("artist") or entry.get("channel") or ""), 120)
            dur_raw = entry.get("duration")
            duration = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw >= 0 else 0.0

            sub_parts: list[str] = []
            if artist:
                sub_parts.append(artist[:80])
            dur_lbl = _format_duration_label(duration)
            if dur_lbl:
                sub_parts.append(dur_lbl)

            thumb = ""
            raw_thumb = entry.get("thumbnail")
            if isinstance(raw_thumb, str) and raw_thumb.strip().lower().startswith(("http://", "https://")):
                thumb = raw_thumb.strip()
            elif isinstance(entry.get("thumbnails"), list) and entry["thumbnails"]:
                for cand in reversed(entry["thumbnails"]):
                    if isinstance(cand, dict) and isinstance(cand.get("url"), str):
                        u = cand["url"].strip()
                        if u.lower().startswith(("http://", "https://")):
                            thumb = u
                            break

            out.append(
                SearchResultItem(
                    id=f"sc:{track_id or hashlib.sha256(raw_url.encode('utf-8')).hexdigest()[:12]}"[:128],
                    source="soundcloud",
                    sourceId="soundcloud",
                    sourceName="SoundCloud",
                    title=title,
                    subtitle=sanitize_text(" · ".join(sub_parts), 160),
                    artist=artist,
                    duration=duration,
                    mediaType="audio",
                    itemType="audio",
                    url=raw_url[:2048],
                    thumbnailUrl=thumb[:2048],
                    hasThumbnail=bool(thumb),
                )
            )
        return out

    async def _search_radio(
        self,
        query: str,
        settings: ServerSettings,
        *,
        limit: int,
    ) -> list[SearchResultItem]:
        stations = await search_radio_stations(
            query,
            limit=limit,
            http_client=self._http_client,
            settings=settings,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
        )
        out: list[SearchResultItem] = []
        for st in stations:
            st_id = st.station_uuid or hashlib.sha256(st.url.encode("utf-8")).hexdigest()[:12]
            out.append(
                SearchResultItem(
                    id=f"radio:{st_id}"[:128],
                    source="radio",
                    sourceId="radio",
                    sourceName="Radio-Browser",
                    title=st.name,
                    subtitle=st.subtitle,
                    artist=st.country,
                    duration=0.0,
                    mediaType="audio",
                    itemType="live",
                    url=st.url[:2048],
                    thumbnailUrl=st.favicon[:2048],
                    hasThumbnail=bool(st.favicon),
                )
            )
        return out

    async def _lookup_twitch_channel(
        self,
        channel: str,
        settings: ServerSettings,
    ) -> tuple[list[SearchResultItem], str | None]:
        clean_channel = (channel or "").strip().lower()
        if not _TWITCH_CHANNEL_RE.match(clean_channel):
            return [], None

        channel_url = f"https://www.twitch.tv/{clean_channel}"
        try:
            await validate_external_url_async(
                channel_url,
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=False,
            )
        except UnsafeUrlError:
            return [], None

        args = [
            "--no-config",
            "--no-warnings",
            "--no-check-certificates",
            "--no-playlist",
            "--skip-download",
            "--dump-single-json",
            "--socket-timeout",
            "10",
            "--",
            channel_url,
        ]
        try:
            async with self._yt_semaphore:
                data = await self._run_ytdlp_search_json(args, timeout_s=TWITCH_LOOKUP_TIMEOUT_SECONDS)
        except _YtdlpSearchError as exc:
            low_err = f"{exc}\n{exc.stderr}".lower()
            if "not currently live" in low_err or "is offline" in low_err:
                return [], f"Twitch channel '{clean_channel}' is currently offline"
            raise

        is_live_val = data.get("is_live")
        live_status = str(data.get("live_status") or "").lower()
        if is_live_val is False or (live_status and live_status != "is_live"):
            return [], f"Twitch channel '{clean_channel}' is currently offline"

        display_name = sanitize_text(str(data.get("uploader") or data.get("channel") or clean_channel), 120) or clean_channel
        title = sanitize_text(str(data.get("title") or data.get("description") or display_name), 160) or display_name

        thumb = ""
        raw_thumb = data.get("thumbnail")
        if isinstance(raw_thumb, str) and raw_thumb.strip().lower().startswith(("http://", "https://")):
            thumb = raw_thumb.strip()
        elif isinstance(data.get("thumbnails"), list) and data["thumbnails"]:
            for cand in reversed(data["thumbnails"]):
                if isinstance(cand, dict) and isinstance(cand.get("url"), str):
                    u = cand["url"].strip()
                    if u.lower().startswith(("http://", "https://")):
                        thumb = u
                        break

        item = SearchResultItem(
            id=f"tw:{clean_channel}"[:128],
            source="twitch",
            sourceId="twitch",
            sourceName="Twitch",
            title=title,
            subtitle=sanitize_text(f"{clean_channel} · LIVE", 160),
            artist=display_name,
            duration=0.0,
            mediaType="live",
            itemType="live",
            url=channel_url,
            thumbnailUrl=thumb[:2048],
            hasThumbnail=bool(thumb),
        )
        return [item], None

    async def _run_ytdlp_search_json(
        self,
        args: list[str],
        *,
        timeout_s: float = YTDLP_SEARCH_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        cmd, env = self.updater.build_ytdlp_command(args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
        except OSError as exc:
            raise _YtdlpSearchError("Failed to spawn yt-dlp for live search.") from exc

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=timeout_s,
            )
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            proc.kill()
            await proc.wait()
            if isinstance(exc, asyncio.TimeoutError):
                raise _YtdlpSearchError("Live search timed out.") from exc
            raise

        if proc.returncode != 0:
            err_text = stderr.decode("utf-8", errors="replace").strip()
            err_tail = err_text.splitlines()
            raise _YtdlpSearchError(
                f"yt-dlp search failed: {err_tail[-1] if err_tail else proc.returncode}",
                stderr=err_text,
            )

        try:
            parsed = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise _YtdlpSearchError("yt-dlp returned malformed search JSON.") from exc

        if not isinstance(parsed, dict):
            raise _YtdlpSearchError("yt-dlp search returned unexpected payload.")
        return parsed

    @staticmethod
    def resolve_jellyfin_playable_url(
        source_id: str,
        item_id: str,
        media_type: MediaType,
        server_list_sources: list[ServerListSourceConfig],
    ) -> tuple[str, str] | None:
        """Re-construct an internal playable Jellyfin URL (with apiKey) and its redacted public URL."""
        clean_item_id = sanitize_text(item_id, 128)
        if not clean_item_id:
            return None
        for src in server_list_sources:
            if src.id == source_id and src.kind == "jellyfin" and src.baseUrl:
                base = src.baseUrl.strip().rstrip("/")
                safe_id = quote(clean_item_id, safe="")
                if media_type == "audio":
                    public_url = build_jellyfin_audio_stream_url(base, clean_item_id, None, api_key="")
                    internal_url = build_jellyfin_audio_stream_url(base, clean_item_id, None, api_key=src.apiKey)
                else:
                    public_url = f"{base}/Videos/{safe_id}/stream.mp4?Static=true"
                    if src.apiKey:
                        internal_url = f"{public_url}&api_key={quote(src.apiKey, safe='')}"
                    else:
                        internal_url = public_url
                return internal_url, redact_api_key(public_url)
        return None

    @staticmethod
    def attach_jellyfin_api_key(
        url: str,
        server_list_sources: list[ServerListSourceConfig],
    ) -> str:
        """If a public URL targets a configured Jellyfin server with an apiKey, re-attach it internally."""
        raw = (url or "").strip()
        if not raw:
            return raw
        try:
            target_parts = urlsplit(raw)
        except ValueError:
            return raw
        if target_parts.scheme.lower() not in ("http", "https") or not target_parts.netloc:
            return raw

        existing_params = parse_qsl(target_parts.query, keep_blank_values=True)
        if any(k.lower() in _REDACTED_QUERY_KEYS for k, _ in existing_params):
            return raw

        target_origin = (target_parts.scheme.lower(), target_parts.netloc.lower())
        target_path = target_parts.path or "/"

        for src in server_list_sources:
            if src.kind != "jellyfin" or not src.baseUrl or not src.apiKey:
                continue
            try:
                base_parts = urlsplit(src.baseUrl.strip())
            except ValueError:
                continue
            base_origin = (base_parts.scheme.lower(), base_parts.netloc.lower())
            base_path = (base_parts.path or "").rstrip("/")
            if target_origin != base_origin:
                continue
            if base_path and not (target_path == base_path or target_path.startswith(base_path + "/")):
                continue
            rel_path = target_path[len(base_path) :] if base_path else target_path
            if any(rel_path.startswith(seg) for seg in ("/Videos/", "/Audio/", "/Items/")):
                updated_params = [*existing_params, ("api_key", src.apiKey)]
                return urlunsplit(
                    (
                        target_parts.scheme,
                        target_parts.netloc,
                        target_parts.path,
                        urlencode(updated_params, doseq=True),
                        target_parts.fragment,
                    )
                )
        return raw
