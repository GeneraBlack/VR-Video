from __future__ import annotations

import asyncio
import json
import logging
import math
from typing import Any
from urllib.parse import quote, urlencode

import httpx

from . import MAX_SERVER_LIST_PAGES, MAX_SERVER_LIST_SLOTS, SERVER_LIST_PAGE_SIZE
from .models import (
    MediaType,
    ResolvedServerListTarget,
    ServerListEntrySource,
    ServerListIndexPayload,
    ServerListItem,
    ServerListPagePayload,
    ServerListSourceConfig,
    ServerListSummary,
    ServerSettings,
    utc_now_iso,
)
from .resolver import MediaResolver, detect_media_type_from_url
from .security import validate_external_url_async
from .store import StateStore
from .subtitles import select_jellyfin_subtitle_stream
from .thumbnails import extract_jellyfin_thumbnail_url

logger = logging.getLogger(__name__)
MAX_REMOTE_CATALOG_BYTES = 16 * 1024 * 1024
JELLYFIN_PAGE_BATCH = 200
UI_ROW_ALIGNMENT = 8


def _format_duration_minutes(seconds: float) -> str:
    if seconds <= 0:
        return ""
    mins = int(round(seconds / 60.0))
    if mins <= 0:
        return ""
    if mins >= 60:
        return f"{mins // 60}h {mins % 60:02d}m"
    return f"{mins}m"


def parse_cdnbean_or_generic_items(
    raw_items: list[Any],
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
) -> list[ServerListEntrySource]:
    """Parse CDNBean JSON catalogs (movies/series episodes/audio) or generic entry arrays."""
    out: list[ServerListEntrySource] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        url = str(
            raw.get("url")
            or raw.get("StreamUrl")
            or raw.get("streamUrl")
            or raw.get("DownloadUrl")
            or raw.get("downloadUrl")
            or ""
        ).strip()
        if not url or not url.lower().startswith(("http://", "https://")):
            continue

        # CDNBean episode schema vs movie schema vs generic schema
        series_name = str(raw.get("SeriesName") or raw.get("seriesName") or "").strip()
        ep_title = str(raw.get("EpisodeTitle") or raw.get("episodeTitle") or "").strip()
        season_num = raw.get("SeasonNumber") if raw.get("SeasonNumber") is not None else raw.get("ParentIndexNumber")
        ep_num = raw.get("EpisodeNumber") if raw.get("EpisodeNumber") is not None else raw.get("IndexNumber")
        base_title = str(raw.get("title") or raw.get("Title") or raw.get("Name") or "").strip()
        year = raw.get("Year") or raw.get("ProductionYear")

        if series_name:
            code = ""
            if isinstance(season_num, int) and isinstance(ep_num, int):
                code = f" S{season_num:02d}E{ep_num:02d}"
            elif isinstance(ep_num, int):
                code = f" E{ep_num:02d}"
            label = f"{series_name}{code}"
            if ep_title and ep_title.lower() not in label.lower():
                label = f"{label} - {ep_title}"
            title = label
        else:
            title = base_title or url
            if isinstance(year, int) and year > 1800 and f"({year})" not in title:
                title = f"{title} ({year})"

        dur_seconds = 0.0
        if isinstance(raw.get("duration"), (int, float)) and raw["duration"] > 0:
            dur_seconds = float(raw["duration"])
        elif isinstance(raw.get("DurationMinutes"), (int, float)) and raw["DurationMinutes"] > 0:
            dur_seconds = float(raw["DurationMinutes"]) * 60.0
        elif isinstance(raw.get("RunTimeTicks"), (int, float)) and raw["RunTimeTicks"] > 0:
            dur_seconds = float(raw["RunTimeTicks"]) / 10_000_000.0

        subtitle = str(raw.get("subtitle") or "").strip()
        if not subtitle:
            parts: list[str] = []
            genres = raw.get("Genres") or raw.get("genres")
            if isinstance(genres, list):
                g_str = ", ".join(str(g).strip() for g in genres[:3] if str(g).strip())
                if g_str:
                    parts.append(g_str)
            elif isinstance(genres, str) and genres.strip():
                parts.append(genres.strip()[:70])
            artist = str(raw.get("artist") or raw.get("Artist") or "").strip()
            if artist:
                parts.append(artist[:60])
            dur_label = _format_duration_minutes(dur_seconds)
            if dur_label:
                parts.append(dur_label)
            subtitle = " · ".join(parts)

        raw_type = str(raw.get("mediaType") or raw.get("Type") or "").strip().lower()
        if raw_type in ("audio", "music", "track"):
            media_type: MediaType = "audio"
        elif raw_type == "live":
            media_type = "live"
        elif raw_type in ("video", "movie", "episode"):
            media_type = "video"
        elif default_media_type is not None:
            media_type = default_media_type
        else:
            media_type = detect_media_type_from_url(url, audio_extensions) or "video"

        pref_raw = str(raw.get("preferredBackend") or "auto").strip().lower()
        pref = pref_raw if pref_raw in ("auto", "avpro", "unity") else "auto"

        raw_thumb = str(
            raw.get("thumbnailUrl")
            or raw.get("ThumbnailUrl")
            or raw.get("ImageUrl")
            or raw.get("imageUrl")
            or raw.get("PosterUrl")
            or ""
        ).strip()
        thumb_url = raw_thumb[:2048] if raw_thumb.lower().startswith(("http://", "https://")) else ""
        has_subs = bool(raw.get("hasSubtitles") or raw.get("HasSubtitles"))
        jf_item_id = str(raw.get("jellyfinItemId") or "").strip()[:128]
        jf_base_url = str(raw.get("jellyfinBaseUrl") or "").strip()[:2048]
        jf_api_key = str(raw.get("jellyfinApiKey") or "").strip()[:256]
        media_source = raw.get("mediaSource") if isinstance(raw.get("mediaSource"), dict) else None

        out.append(
            ServerListEntrySource(
                url=url,
                title=title[:160],
                subtitle=subtitle[:160],
                duration=max(0.0, dur_seconds),
                mediaType=media_type,
                preferredBackend=pref,  # type: ignore[arg-type]
                thumbnailUrl=thumb_url,
                hasSubtitles=has_subs,
                jellyfinItemId=jf_item_id,
                jellyfinBaseUrl=jf_base_url,
                jellyfinApiKey=jf_api_key,
                mediaSource=media_source,
            )
        )
    return out


class ServerListManager:
    """Manages large server media lists (Jellyfin libraries, CDNBean/JSON catalogs,
    and manual URL lists) with compact 64-item pages (0..31) and 2,048 pre-baked slots."""

    def __init__(
        self,
        store: StateStore,
        resolver: MediaResolver,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.store = store
        self.resolver = resolver
        self._http_client = http_client
        self._lock = asyncio.Lock()
        self._revision: int = self.store.load_server_lists_revision()
        self._index: ServerListIndexPayload = ServerListIndexPayload(
            revision=self._revision,
            updatedAt=utc_now_iso(),
            pageSize=SERVER_LIST_PAGE_SIZE,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=0,
            totalPages=0,
            lists=[],
        )
        self._pages: dict[int, ServerListPagePayload] = {}
        self._slots: dict[int, ResolvedServerListTarget] = {}
        self._last_entries_by_id: dict[str, list[ServerListEntrySource]] = {}

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    @property
    def index(self) -> ServerListIndexPayload:
        return self._index

    @property
    def slot_count(self) -> int:
        return len(self._slots)

    def get_slot(self, slot: int) -> ResolvedServerListTarget | None:
        return self._slots.get(slot)

    def get_page(self, page: int) -> ServerListPagePayload:
        existing = self._pages.get(page)
        if existing is not None:
            return existing
        return ServerListPagePayload(
            revision=self._revision,
            page=page,
            pageSize=SERVER_LIST_PAGE_SIZE,
            totalPages=self._index.totalPages,
            items=[],
        )

    async def rebuild(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
    ) -> ServerListIndexPayload:
        async with self._lock:
            resolved_groups: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []

            for source in sources:
                entries: list[ServerListEntrySource] = list(source.entries)
                if source.kind == "jellyfin" and source.baseUrl:
                    try:
                        fetched = await self._fetch_jellyfin_items(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Jellyfin server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.baseUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "json_catalog" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_json_catalog(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch JSON server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))

                resolved_groups.append((source, entries[: source.maxItems]))

            new_slots: dict[int, ResolvedServerListTarget] = {}
            pages_items: dict[int, list[ServerListItem]] = {}
            summaries: list[ServerListSummary] = []

            cursor = 0
            total_items = 0

            for source, entries in resolved_groups:
                # Align every list's startSlot to a multiple of 8 (UI row page size) so every
                # 8-row UI page lives strictly inside one single 64-item server page.
                if cursor % UI_ROW_ALIGNMENT != 0:
                    cursor += UI_ROW_ALIGNMENT - (cursor % UI_ROW_ALIGNMENT)
                if cursor >= MAX_SERVER_LIST_SLOTS:
                    logger.warning("Reached maximum %d server-list slots; skipping list %s.", MAX_SERVER_LIST_SLOTS, source.id)
                    break

                start_slot = cursor
                count_for_list = 0

                for entry in entries:
                    if cursor >= MAX_SERVER_LIST_SLOTS:
                        break
                    url = entry.url.strip()
                    if not url:
                        continue

                    media_type = self._resolve_media_type(source, entry, settings)
                    preferred = entry.preferredBackend if entry.preferredBackend != "auto" else source.preferredBackend
                    title = (entry.title or url).strip()[:160]
                    subtitle = entry.subtitle.strip()[:160]
                    duration = max(0.0, float(entry.duration or 0.0))

                    public_url = self._strip_api_key(url) if source.apiKey else url
                    slot = cursor
                    cursor += 1
                    count_for_list += 1
                    total_items += 1

                    new_slots[slot] = ResolvedServerListTarget(
                        slot=slot,
                        listId=source.id,
                        sourceUrl=url,
                        publicSourceUrl=public_url[:2048],
                        title=title,
                        subtitle=subtitle,
                        duration=duration,
                        mediaType=media_type,
                        preferredBackend=preferred,
                        thumbnailUrl=entry.thumbnailUrl[:2048],
                        hasSubtitles=bool(entry.hasSubtitles),
                        jellyfinItemId=entry.jellyfinItemId,
                        jellyfinBaseUrl=entry.jellyfinBaseUrl,
                        jellyfinApiKey=entry.jellyfinApiKey,
                        mediaSource=entry.mediaSource,
                    )

                    page_idx = slot // SERVER_LIST_PAGE_SIZE
                    pages_items.setdefault(page_idx, []).append(
                        ServerListItem(
                            slot=slot,
                            listId=source.id,
                            title=title,
                            subtitle=subtitle,
                            duration=duration,
                            mediaType=media_type,
                            preferredBackend=preferred,
                            sourceUrl=public_url[:2048],
                            hasThumbnail=bool(entry.thumbnailUrl),
                            hasSubtitles=bool(entry.hasSubtitles),
                        )
                    )

                summaries.append(
                    ServerListSummary(
                        id=source.id,
                        title=source.title,
                        kind=source.kind,
                        startSlot=start_slot,
                        itemCount=count_for_list,
                    )
                )

            total_pages = min(MAX_SERVER_LIST_PAGES, math.ceil(cursor / SERVER_LIST_PAGE_SIZE)) if cursor > 0 else 0
            self._revision += 1
            self._slots = new_slots
            self._pages = {
                p: ServerListPagePayload(
                    revision=self._revision,
                    page=p,
                    pageSize=SERVER_LIST_PAGE_SIZE,
                    totalPages=total_pages,
                    items=pages_items.get(p, []),
                )
                for p in range(total_pages)
            }
            self._index = ServerListIndexPayload(
                revision=self._revision,
                updatedAt=utc_now_iso(),
                pageSize=SERVER_LIST_PAGE_SIZE,
                maxSlots=MAX_SERVER_LIST_SLOTS,
                totalItems=total_items,
                totalPages=total_pages,
                lists=summaries,
            )
            self.store.save_server_lists_revision(self._revision)
            return self._index

    async def _fetch_jellyfin_items(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.baseUrl is not None
        base = (
            await validate_external_url_async(
                source.baseUrl.strip().rstrip("/"),
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
            )
        ).rstrip("/")

        headers: dict[str, str] = {"Accept": "application/json"}
        if source.apiKey:
            headers["X-Emby-Token"] = source.apiKey

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        start_index = 0
        limit_cap = min(source.maxItems, MAX_SERVER_LIST_SLOTS)

        try:
            while len(results) < limit_cap:
                batch_limit = min(JELLYFIN_PAGE_BATCH, limit_cap - len(results))
                params: dict[str, str | int] = {
                    "recursive": "true",
                    "includeItemTypes": source.itemTypes or "Movie",
                    "sortBy": source.sortBy or "SortName",
                    "sortOrder": source.sortOrder or "Ascending",
                    "startIndex": start_index,
                    "limit": batch_limit,
                    "fields": "Genres,RunTimeTicks,ProductionYear,SeriesName,ParentIndexNumber,IndexNumber,Artists,ImageTags,MediaSources",
                }
                if source.parentId:
                    params["parentId"] = source.parentId
                if source.genres:
                    params["genres"] = source.genres
                if source.searchTerm:
                    params["searchTerm"] = source.searchTerm

                req_url = f"{base}/Items?{urlencode(params)}"
                resp = await client.get(req_url, headers=headers)
                if resp.status_code != 200:
                    raise RuntimeError(f"Jellyfin returned HTTP {resp.status_code}")

                payload = resp.json()
                raw_items = payload.get("Items") if isinstance(payload, dict) else None
                if not isinstance(raw_items, list) or not raw_items:
                    break

                for item in raw_items:
                    if not isinstance(item, dict):
                        continue
                    item_id = str(item.get("Id") or "").strip()
                    if not item_id:
                        continue
                    safe_id = quote(item_id, safe="")
                    item_type = str(item.get("Type") or "").strip()
                    is_audio = item_type.lower() == "audio" or source.mediaTypeOverride == "audio"
                    api_suffix = f"&api_key={quote(source.apiKey, safe='')}" if source.apiKey else ""

                    if is_audio:
                        stream_url = f"{base}/Audio/{safe_id}/stream?Static=true{api_suffix}"
                        media_type: MediaType = "audio"
                    else:
                        stream_url = f"{base}/Videos/{safe_id}/stream.mp4?Static=true{api_suffix}"
                        media_type = "video"

                    artists = item.get("Artists")
                    artist_str = ", ".join(str(a) for a in artists[:2]) if isinstance(artists, list) else ""

                    image_tags = item.get("ImageTags")
                    has_thumb = bool(
                        (isinstance(image_tags, dict) and image_tags.get("Primary"))
                        or item.get("PrimaryImageTag")
                        or item.get("SeriesPrimaryImageTag")
                    )
                    thumb_url = (
                        extract_jellyfin_thumbnail_url(base, item_id)
                        if has_thumb
                        else ""
                    )

                    media_sources = item.get("MediaSources")
                    primary_ms = (
                        media_sources[0]
                        if isinstance(media_sources, list) and media_sources and isinstance(media_sources[0], dict)
                        else None
                    )
                    ms_streams = primary_ms.get("MediaStreams") if primary_ms else None
                    has_subs = bool(
                        isinstance(ms_streams, list)
                        and select_jellyfin_subtitle_stream(ms_streams, preferred_lang=settings.preferredAudioLang) is not None
                    )

                    normalized = {
                        "url": stream_url,
                        "Name": item.get("Name", ""),
                        "SeriesName": item.get("SeriesName", ""),
                        "EpisodeTitle": item.get("Name", "") if item_type.lower() == "episode" else "",
                        "ParentIndexNumber": item.get("ParentIndexNumber"),
                        "IndexNumber": item.get("IndexNumber"),
                        "ProductionYear": item.get("ProductionYear"),
                        "Genres": item.get("Genres", []),
                        "RunTimeTicks": item.get("RunTimeTicks"),
                        "Artist": artist_str,
                        "mediaType": media_type,
                        "thumbnailUrl": thumb_url,
                        "hasSubtitles": has_subs,
                        "jellyfinItemId": item_id,
                        "jellyfinBaseUrl": base,
                        "jellyfinApiKey": source.apiKey,
                        "mediaSource": primary_ms,
                    }
                    parsed = parse_cdnbean_or_generic_items(
                        [normalized],
                        default_media_type=media_type,
                        audio_extensions=settings.defaults.audioExtensions,
                    )
                    results.extend(parsed)
                    if len(results) >= limit_cap:
                        break

                start_index += len(raw_items)
                total_record_count = payload.get("TotalRecordCount")
                if isinstance(total_record_count, int) and start_index >= total_record_count:
                    break
                if len(raw_items) < batch_limit:
                    break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    async def _fetch_json_catalog(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        validated = await validate_external_url_async(
            source.sourceUrl.strip(),
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(20.0, read=45.0))
        try:
            async with client.stream("GET", validated, headers={"Accept": "application/json"}) as resp:
                if resp.status_code != 200:
                    raise RuntimeError(f"JSON catalog returned HTTP {resp.status_code}")
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > MAX_REMOTE_CATALOG_BYTES:
                        raise RuntimeError("JSON catalog exceeds 16 MB safety limit.")
                    chunks.append(chunk)
                raw = json.loads(b"".join(chunks).decode("utf-8-sig"))
        finally:
            if own_client:
                await client.aclose()

        items_list: list[Any]
        if isinstance(raw, list):
            items_list = raw
        elif isinstance(raw, dict):
            items_list = raw.get("items") or raw.get("Items") or raw.get("entries") or []
        else:
            items_list = []

        return parse_cdnbean_or_generic_items(
            items_list,
            default_media_type=source.mediaTypeOverride,
            audio_extensions=settings.defaults.audioExtensions,
        )[: min(source.maxItems, MAX_SERVER_LIST_SLOTS)]

    @staticmethod
    def _strip_api_key(url: str) -> str:
        idx = url.find("api_key=")
        if idx < 0:
            return url
        prefix = url[:idx].rstrip("&?")
        rest = url[idx:]
        amp = rest.find("&")
        if amp >= 0:
            joiner = "&" if "?" in prefix else "?"
            return prefix + joiner + rest[amp + 1 :]
        return prefix

    @staticmethod
    def _resolve_media_type(
        source: ServerListSourceConfig,
        entry: ServerListEntrySource,
        settings: ServerSettings,
    ) -> MediaType:
        if source.mediaTypeOverride is not None:
            return source.mediaTypeOverride
        if entry.mediaType is not None:
            return entry.mediaType
        detected = detect_media_type_from_url(entry.url, settings.defaults.audioExtensions)
        return detected or "video"
