from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import math
import os
import re
import secrets
import tempfile
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit, urlunsplit

import httpx

from . import MAX_SERVER_LIST_PAGES, MAX_SERVER_LIST_SLOTS, SERVER_LIST_PAGE_SIZE, SERVER_VERSION
from .catalog_validator import CatalogSourceValidator, ValidationTarget, compute_validation_key
from .models import (
    MediaType,
    ResolvedServerListTarget,
    ServerListEntrySource,
    ServerListGroupSummary,
    ServerListIndexPayload,
    ServerListItem,
    ServerListPagePayload,
    ServerListSearchIndexPayload,
    ServerListSourceConfig,
    ServerListSummary,
    ServerSettings,
    utc_now_iso,
)
from .resolver import MediaResolver, detect_media_type_from_url
from .security import DnsResolver, UnsafeUrlError, validate_external_url, validate_external_url_async
from .store import StateStore
from .subtitles import select_jellyfin_subtitle_stream
from .thumbnails import extract_jellyfin_thumbnail_url
from .transcoder import build_jellyfin_audio_stream_url

logger = logging.getLogger(__name__)
MAX_REMOTE_CATALOG_BYTES = 16 * 1024 * 1024
MAX_WEB_CATALOG_PER_LIST = 50000
MAX_WEB_QUERY_CACHE = 256
SERVER_LISTS_CACHE_FILENAME = "server-lists-cache.json.gz"
_TRIGRAM_TOKEN_RE = re.compile(r"[a-z0-9]+")
_MAX_TRIGRAMS_PER_ITEM = 48
JELLYFIN_PAGE_BATCH = 200
UI_ROW_ALIGNMENT = 8
_SERIES_EPISODE_RE = re.compile(r"^(.*?)\s+S(\d{1,2})E(\d{1,3})\b", re.IGNORECASE)
_SEASON_EPISODE_CODE_RE = re.compile(r"\bS(\d{1,2})E(\d{1,3})\b", re.IGNORECASE)
_M3U_ATTR_RE = re.compile(r'([A-Za-z0-9_-]+)\s*=\s*"([^"]*)"')
_SOMAFM_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
_CATALOG_FETCH_HEADERS: dict[str, str] = {
    "User-Agent": f"VR-Video/{SERVER_VERSION}",
}
_MEDIA_TYPE_TO_INT: dict[str, int] = {
    "video": 0,
    "audio": 1,
    "live": 2,
}
_REDACTED_QUERY_KEYS: frozenset[str] = frozenset(
    {"api_key", "apikey", "token", "x-emby-token", "x-plex-token", "password"}
)
_SUBSONIC_AUTH_KEYS: frozenset[str] = frozenset({"u", "t", "s", "p"})


def _coerce_nonneg_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return max(0, val)
    if isinstance(val, float):
        return max(0, int(val))
    if isinstance(val, str):
        s = val.strip()
        if s.isdigit():
            return max(0, int(s))
    return None


def extract_series_episode_info(
    title: str,
    series_name: str = "",
    season_num: Any = None,
    ep_num: Any = None,
) -> tuple[str, int, int]:
    """Extract normalized (seriesName, seasonNumber, episodeNumber) with SxxEyy title fallback."""
    clean_title = str(title or "").strip()
    clean_series = str(series_name or "").strip()
    season = _coerce_nonneg_int(season_num)
    episode = _coerce_nonneg_int(ep_num)

    if not clean_series and clean_title:
        match = _SERIES_EPISODE_RE.match(clean_title)
        if match:
            candidate = match.group(1).strip().rstrip("-\u2013\u2014").strip()
            if candidate:
                clean_series = candidate
                if season is None:
                    season = int(match.group(2))
                if episode is None:
                    episode = int(match.group(3))
    elif clean_series and (season is None or episode is None) and clean_title:
        code_match = _SEASON_EPISODE_CODE_RE.search(clean_title)
        if code_match:
            if season is None:
                season = int(code_match.group(1))
            if episode is None:
                episode = int(code_match.group(2))

    if not clean_series:
        return "", 0, 0
    return clean_series[:160], season if season is not None else 0, episode if episode is not None else 0


def _format_duration_minutes(seconds: float) -> str:
    if seconds <= 0:
        return ""
    mins = int(round(seconds / 60.0))
    if mins <= 0:
        return ""
    if mins >= 60:
        return f"{mins // 60}h {mins % 60:02d}m"
    return f"{mins}m"


def _origin_from_url(url: str) -> str:
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return ""
    if parts.scheme in ("http", "https") and parts.netloc:
        return f"{parts.scheme}://{parts.netloc}"
    return ""


def _resolve_catalog_thumb_url(raw_thumb: str, source_origin: str = "") -> str:
    clean = str(raw_thumb or "").strip()
    if not clean:
        return ""
    low = clean.lower()
    if low.startswith(("http://", "https://")):
        return clean[:2048]
    if clean.startswith("/") and source_origin:
        return f"{source_origin}{clean}"[:2048]
    return ""


def _split_extinf_meta_and_title(extinf_payload: str) -> tuple[str, str]:
    """Split `#EXTINF:...` metadata from the trailing channel title, ignoring commas inside quotes."""
    in_quotes = False
    split_idx = -1
    for idx, ch in enumerate(extinf_payload):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == "," and not in_quotes:
            split_idx = idx
    if split_idx >= 0:
        return extinf_payload[:split_idx], extinf_payload[split_idx + 1 :].strip()
    return extinf_payload, ""


_HLS_MANIFEST_TAGS: tuple[str, ...] = (
    "#EXT-X-TARGETDURATION",
    "#EXT-X-STREAM-INF",
    "#EXT-X-MEDIA-SEQUENCE",
    "#EXT-X-KEY",
    "#EXT-X-PLAYLIST-TYPE",
    "#EXT-X-VERSION",
    "#EXT-X-ENDLIST",
    "#EXT-X-INDEPENDENT-SEGMENTS",
    "#EXT-X-MAP",
)


def is_hls_media_manifest(body: str) -> bool:
    """Return True if *body* is an HLS media/master manifest rather than an IPTV M3U playlist."""
    if not isinstance(body, str) or not body.strip():
        return False
    for raw_line in body.splitlines():
        line = raw_line.strip().upper()
        if not line:
            continue
        if any(line.startswith(tag) for tag in _HLS_MANIFEST_TAGS):
            return True
    return False


def parse_m3u_catalog(
    text: str,
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_WEB_CATALOG_PER_LIST,
    allow_live_schemes: bool = True,
    base_url: str = "",
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
) -> list[ServerListEntrySource]:
    """Parse M3U / M3U8 IPTV and radio playlists (`#EXTM3U`, `#EXTINF`, `#EXTGRP`) into server-list entries."""
    out: list[ServerListEntrySource] = []
    seen_urls: set[str] = set()
    pending_title = ""
    pending_group = ""
    pending_country = ""
    pending_logo = ""
    pending_duration = 0.0
    pending_radio = False
    cap = max(1, min(int(max_items), MAX_WEB_CATALOG_PER_LIST))
    clean_base = (base_url or "").strip()
    source_origin = _origin_from_url(clean_base)

    def _reset_pending() -> None:
        nonlocal pending_title, pending_group, pending_country, pending_logo, pending_duration, pending_radio
        pending_title = ""
        pending_group = ""
        pending_country = ""
        pending_logo = ""
        pending_duration = 0.0
        pending_radio = False

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            upper = line.upper()
            if upper.startswith("#EXTINF:"):
                payload = line[8:].strip()
                meta_part, display_title = _split_extinf_meta_and_title(payload)
                attrs = {k.lower(): v.strip() for k, v in _M3U_ATTR_RE.findall(meta_part)}

                # Leading duration token before attributes/spaces (e.g. `-1`, `0`, `120`)
                dur_token = meta_part.split(None, 1)[0].strip() if meta_part.strip() else ""
                try:
                    dur_val = float(dur_token)
                    pending_duration = dur_val if dur_val > 0 else 0.0
                except ValueError:
                    pending_duration = 0.0

                pending_logo = attrs.get("tvg-logo", "") or attrs.get("logo", "")
                pending_group = attrs.get("group-title", "") or pending_group
                pending_country = attrs.get("tvg-country", "")
                pending_radio = attrs.get("radio", "").lower() in ("true", "1", "yes")
                pending_title = display_title or attrs.get("tvg-name", "") or attrs.get("tvg-id", "")
            elif upper.startswith("#EXTGRP:"):
                grp = line[8:].strip()
                if grp:
                    pending_group = grp
            continue

        candidate_url = urljoin(clean_base, line) if (clean_base and "://" not in line) else line
        try:
            url = validate_external_url(
                candidate_url,
                allow_live_schemes=allow_live_schemes,
                resolve_dns=resolve_dns,
                dns_resolver=dns_resolver,
            )
        except UnsafeUrlError:
            _reset_pending()
            continue

        if url in seen_urls:
            _reset_pending()
            continue
        seen_urls.add(url)

        title = (pending_title or url).strip()[:160]
        sub_parts = [p for p in (pending_group[:80], pending_country[:24]) if p]
        subtitle = " · ".join(sub_parts)[:160]
        thumb_url = _resolve_catalog_thumb_url(pending_logo, source_origin)

        if default_media_type is not None:
            media_type: MediaType = default_media_type
        elif pending_radio:
            media_type = "audio"
        else:
            detected = detect_media_type_from_url(url, audio_extensions)
            path_low = urlsplit(url).path.lower()
            if detected == "audio":
                media_type = "audio"
            elif detected == "live":
                media_type = "live"
            elif path_low.endswith((".mp4", ".m4v", ".webm", ".mkv", ".mov")):
                media_type = "video"
            else:
                media_type = "live"

        out.append(
            ServerListEntrySource(
                url=url,
                title=title,
                subtitle=subtitle,
                duration=pending_duration,
                mediaType=media_type,
                preferredBackend="auto",
                thumbnailUrl=thumb_url,
                hasSubtitles=False,
            )
        )

        _reset_pending()
        if len(out) >= cap:
            break

    return out


def _extract_somafm_entry_url(raw: dict[str, Any]) -> tuple[str, bool]:
    """Resolve a direct playable SomaFM MP3 stream URL from a SomaFM `channels.json` item."""
    playlists = raw.get("playlists")
    if not isinstance(playlists, list):
        return "", False
    cid = str(raw.get("id") or "").strip().lower()
    pls_fallback = ""
    for pl in playlists:
        if not isinstance(pl, dict):
            continue
        u = str(pl.get("url") or "").strip()
        if not u.lower().startswith(("http://", "https://")):
            continue
        fmt = str(pl.get("format") or "").strip().lower()
        if not u.lower().endswith((".pls", ".m3u")) and fmt in ("mp3", "aac", "aacp"):
            return u, True
        if fmt == "mp3" and not pls_fallback:
            pls_fallback = u
    if _SOMAFM_ID_RE.match(cid) and "somafm.com" in pls_fallback.lower():
        return f"https://ice6.somafm.com/{cid}-128-mp3", True
    return pls_fallback, bool(pls_fallback)


def _extract_karamoe_fields(
    raw: dict[str, Any],
    source_origin: str,
    audio_extensions: list[str] | None,
) -> tuple[str, str, str, MediaType, float] | None:
    """Resolve direct playable hardsubbed MP4/media URL & metadata from a Karaoke Mugen API row."""
    kid = str(raw.get("kid") or "").strip()
    hmf = str(raw.get("hardsubbed_mediafile") or "").strip()
    mf = str(raw.get("mediafile") or "").strip()
    if not kid or (not hmf and not mf):
        return None
    origin = source_origin or "https://kara.moe"
    if hmf:
        url = f"{origin}/hardsubs/{quote(hmf, safe='')}"
        media_type: MediaType = "video"
    else:
        url = f"{origin}/downloads/medias/{quote(mf, safe='')}"
        media_type = detect_media_type_from_url(url, audio_extensions) or "video"

    title = str(raw.get("songname") or "").strip()
    if not title and isinstance(raw.get("titles"), dict):
        titles = raw["titles"]
        def_lang = str(raw.get("titles_default_language") or "").strip()
        if def_lang and titles.get(def_lang):
            title = str(titles[def_lang]).strip()
        else:
            for val in titles.values():
                if str(val or "").strip():
                    title = str(val).strip()
                    break
    if not title:
        title = kid

    dur_raw = raw.get("duration")
    dur_seconds = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw > 0 else 0.0
    parts: list[str] = ["Karaoke Mugen"]
    year = raw.get("year")
    if isinstance(year, int) and year > 1900:
        parts.append(str(year))
    dur_lbl = _format_duration_minutes(dur_seconds)
    if dur_lbl:
        parts.append(dur_lbl)
    return url, title[:160], " · ".join(parts)[:160], media_type, dur_seconds


def parse_cdnbean_or_generic_items(
    raw_items: list[Any],
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    source_url: str = "",
) -> list[ServerListEntrySource]:
    """Parse CDNBean, PeerTube (`data[]`), SomaFM (`channels[]`), iptv-org (`streams`), or generic JSON arrays."""
    out: list[ServerListEntrySource] = []
    source_origin = _origin_from_url(source_url)
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        karamoe = _extract_karamoe_fields(raw, source_origin, audio_extensions)
        if karamoe is not None:
            k_url, k_title, k_sub, k_type, k_dur = karamoe
            out.append(
                ServerListEntrySource(
                    url=k_url,
                    title=k_title,
                    subtitle=k_sub,
                    duration=k_dur,
                    mediaType=default_media_type or k_type,
                    preferredBackend="auto",
                    thumbnailUrl="",
                    hasSubtitles=False,
                )
            )
            continue
        url = str(
            raw.get("url")
            or raw.get("StreamUrl")
            or raw.get("streamUrl")
            or raw.get("DownloadUrl")
            or raw.get("downloadUrl")
            or ""
        ).strip()
        is_somafm_channel = False
        if not url:
            url, is_somafm_channel = _extract_somafm_entry_url(raw)
        if not url or not url.lower().startswith(("http://", "https://")):
            continue

        # CDNBean episode schema vs movie schema vs PeerTube / SomaFM / iptv-org schema
        series_name = str(raw.get("SeriesName") or raw.get("seriesName") or "").strip()
        ep_title = str(raw.get("EpisodeTitle") or raw.get("episodeTitle") or "").strip()
        season_num = (
            raw.get("SeasonNumber")
            if raw.get("SeasonNumber") is not None
            else (
                raw.get("seasonNumber")
                if raw.get("seasonNumber") is not None
                else raw.get("ParentIndexNumber")
            )
        )
        ep_num = (
            raw.get("EpisodeNumber")
            if raw.get("EpisodeNumber") is not None
            else (
                raw.get("episodeNumber")
                if raw.get("episodeNumber") is not None
                else raw.get("IndexNumber")
            )
        )
        iptv_channel = str(raw.get("channel") or "").strip()
        base_title = str(
            raw.get("title")
            or raw.get("Title")
            or raw.get("Name")
            or raw.get("name")
            or (iptv_channel.split("@", 1)[0] if iptv_channel else "")
            or ""
        ).strip()
        year = raw.get("Year") or raw.get("ProductionYear")

        c_season = _coerce_nonneg_int(season_num)
        c_ep = _coerce_nonneg_int(ep_num)
        if series_name:
            code = ""
            if c_season is not None and c_ep is not None:
                code = f" S{c_season:02d}E{c_ep:02d}"
            elif c_ep is not None:
                code = f" E{c_ep:02d}"
            label = f"{series_name}{code}"
            if ep_title and ep_title.lower() not in label.lower():
                label = f"{label} - {ep_title}"
            title = label
        else:
            title = base_title or url
            if isinstance(year, int) and year > 1800 and f"({year})" not in title:
                title = f"{title} ({year})"

        parsed_series, parsed_season, parsed_ep = extract_series_episode_info(
            title,
            series_name=series_name,
            season_num=season_num,
            ep_num=ep_num,
        )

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
            genres = raw.get("Genres") or raw.get("genres") or raw.get("genre")
            if isinstance(genres, list):
                g_str = ", ".join(str(g).strip() for g in genres[:3] if str(g).strip())
                if g_str:
                    parts.append(g_str)
            elif isinstance(genres, str) and genres.strip():
                parts.append(genres.strip()[:70])
            elif isinstance(raw.get("category"), dict):
                cat_lbl = str(raw["category"].get("label") or "").strip()
                if cat_lbl and cat_lbl.lower() != "unknown":
                    parts.append(cat_lbl[:60])
            artist = str(raw.get("artist") or raw.get("Artist") or raw.get("dj") or "").strip()
            if artist:
                parts.append(artist[:60])
            if not parts and iptv_channel and raw.get("quality"):
                parts.append(str(raw.get("quality")).strip()[:24])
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
        elif is_somafm_channel:
            media_type = "audio"
        elif iptv_channel:
            media_type = "live"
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
            or raw.get("xlimage")
            or raw.get("largeimage")
            or raw.get("image")
            or raw.get("thumbnailPath")
            or ""
        ).strip()
        thumb_url = _resolve_catalog_thumb_url(raw_thumb, source_origin)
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
                seriesName=parsed_series,
                seasonNumber=parsed_season,
                episodeNumber=parsed_ep,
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
        validator: CatalogSourceValidator | None = None,
    ) -> None:
        self.store = store
        self.resolver = resolver
        self._http_client = http_client
        self._validator = validator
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
        self._search_index: ServerListSearchIndexPayload = ServerListSearchIndexPayload(
            revision=self._revision,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=0,
            titles=[],
            mediaTypes=[],
        )
        self._last_entries_by_id: dict[str, list[ServerListEntrySource]] = {}
        self._catalog_entries: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []
        self._catalog_slot_by_obj_id: dict[int, int] = {}
        self._catalog_slot_by_key: dict[tuple[str, str, str], int] = {}
        self._catalog_resolved_media_types: dict[int, MediaType] = {}
        self._web_rows: list[dict[str, Any]] = []
        self._web_blobs: list[str] = []
        self._web_search_targets: list[ResolvedServerListTarget] = []
        self._web_indices_by_list: dict[str, list[int]] = {}
        self._web_index_sets_by_list: dict[str, set[int]] = {}
        self._web_lists_meta: list[dict[str, Any]] = []
        self._web_source_kinds_by_id: dict[str, str] = {}
        self._web_total_catalog_items: int = 0
        self._web_trigrams: dict[str, set[int]] = {}
        self._web_query_cache: OrderedDict[tuple[str, str], list[int]] = OrderedDict()

    @staticmethod
    def _extract_search_trigrams(blob: str) -> set[str]:
        out: set[str] = set()
        for tok in _TRIGRAM_TOKEN_RE.findall(blob):
            if len(tok) < 3:
                continue
            for i in range(len(tok) - 2):
                out.add(tok[i : i + 3])
                if len(out) >= _MAX_TRIGRAMS_PER_ITEM:
                    return out
        return out

    @staticmethod
    def _sources_signature(
        sources: list[ServerListSourceConfig],
        settings: ServerSettings,
    ) -> str:
        payload = {
            "audioExtensions": [str(ext).lower() for ext in settings.defaults.audioExtensions],
            "sources": [src.model_dump(mode="json") for src in sources],
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def set_validator(self, validator: CatalogSourceValidator | None) -> None:
        self._validator = validator
        if validator is not None and self._web_search_targets:
            self._sync_validation_targets()

    def _sync_validation_targets(self) -> None:
        if self._validator is None:
            return
        targets: list[ValidationTarget] = []
        for target in self._web_search_targets:
            raw_url = target.sourceUrl or target.publicSourceUrl
            key = compute_validation_key(raw_url)
            if not key or not raw_url:
                continue
            targets.append(
                ValidationTarget(
                    key=key,
                    url=raw_url,
                    title=target.title,
                    list_id=target.listId,
                    media_type=target.mediaType,
                    source_kind=self._web_source_kinds_by_id.get(target.listId, ""),
                )
            )
        self._validator.sync_catalog(targets)

    @property
    def index(self) -> ServerListIndexPayload:
        return self._index

    @property
    def search_index(self) -> ServerListSearchIndexPayload:
        return self._search_index

    @property
    def slot_count(self) -> int:
        return len(self._slots)

    def get_slot(self, slot: int) -> ResolvedServerListTarget | None:
        return self._slots.get(slot)

    def _build_grouped_series(self, query: str = "") -> list[dict[str, Any]]:
        """Aggregate grouped Series -> Seasons -> Episodes across the full web catalog."""
        clean_q = str(query or "").strip().lower()
        tokens = [t for t in clean_q.split() if t]

        buckets: dict[str, dict[str, Any]] = {}

        def _add_episode(
            *,
            slot: int,
            list_id: str,
            title: str,
            subtitle: str,
            duration: float,
            media_type: MediaType,
            safe_public_url: str,
            has_thumb_source: bool,
            has_subtitles: bool,
            jellyfin_item_id: str,
            s_name: str,
            s_season: int,
            s_ep: int,
        ) -> None:
            key = s_name.lower()
            bucket = buckets.get(key)
            if bucket is None:
                bucket = {
                    "name": s_name,
                    "listId": list_id,
                    "startSlot": slot,
                    "thumbnailUrl": "",
                    "hasThumbnail": False,
                    "episodes": [],
                }
                buckets[key] = bucket
            elif slot >= 0 and (bucket["startSlot"] < 0 or slot < bucket["startSlot"]):
                bucket["startSlot"] = slot

            ep_has_thumb = slot >= 0 and has_thumb_source
            ep_thumb_url = f"/api/v1/server-lists/thumb/{slot}.jpg" if ep_has_thumb else ""
            if ep_has_thumb and not bucket["thumbnailUrl"]:
                bucket["thumbnailUrl"] = ep_thumb_url
                bucket["hasThumbnail"] = True

            ep_dict: dict[str, Any] = {
                "slot": slot,
                "listId": list_id,
                "sourceId": list_id,
                "title": title,
                "subtitle": subtitle,
                "duration": max(0.0, float(duration or 0.0)),
                "mediaType": media_type,
                "seriesName": s_name,
                "seasonNumber": s_season,
                "episodeNumber": s_ep,
                "url": safe_public_url,
                "sourceUrl": safe_public_url,
                "hasThumbnail": ep_has_thumb,
                "thumbnailUrl": ep_thumb_url,
                "hasSubtitles": has_subtitles,
                "jellyfinItemId": jellyfin_item_id,
            }
            if self._validator is not None:
                ep_dict.update(self._validator.get_item_fields(safe_public_url))
            bucket["episodes"].append(ep_dict)

        if self._catalog_entries:
            for source, entries in self._catalog_entries:
                for entry in entries:
                    url = entry.url.strip()
                    if not url:
                        continue
                    title = (entry.title or url).strip()[:160]
                    s_name = entry.seriesName.strip()
                    s_season = max(0, int(entry.seasonNumber or 0))
                    s_ep = max(0, int(entry.episodeNumber or 0))
                    if not s_name or (s_season == 0 and s_ep == 0):
                        s_name, s_season, s_ep = extract_series_episode_info(
                            title,
                            series_name=s_name,
                            season_num=s_season if s_season > 0 else None,
                            ep_num=s_ep if s_ep > 0 else None,
                        )
                    if not s_name:
                        continue

                    safe_public_url = self._strip_api_key(url)[:2048]
                    slot = self._catalog_slot_by_obj_id.get(id(entry), -1)
                    if slot < 0:
                        slot = self._catalog_slot_by_key.get((source.id, safe_public_url, title), -1)
                    media_type: MediaType = (
                        self._catalog_resolved_media_types.get(id(entry))
                        or entry.mediaType
                        or source.mediaTypeOverride
                        or detect_media_type_from_url(url)
                        or "video"
                    )
                    _add_episode(
                        slot=slot,
                        list_id=source.id,
                        title=title,
                        subtitle=entry.subtitle.strip()[:160],
                        duration=max(0.0, float(entry.duration or 0.0)),
                        media_type=media_type,
                        safe_public_url=safe_public_url,
                        has_thumb_source=bool(entry.thumbnailUrl),
                        has_subtitles=bool(entry.hasSubtitles),
                        jellyfin_item_id=entry.jellyfinItemId,
                        s_name=s_name,
                        s_season=s_season,
                        s_ep=s_ep,
                    )
        else:
            for slot in sorted(self._slots):
                target = self._slots[slot]
                s_name = target.seriesName.strip()
                s_season = max(0, int(target.seasonNumber or 0))
                s_ep = max(0, int(target.episodeNumber or 0))
                if not s_name:
                    s_name, s_season, s_ep = extract_series_episode_info(target.title)
                if not s_name:
                    continue
                safe_public_url = self._strip_api_key(target.publicSourceUrl or target.sourceUrl)[:2048]
                _add_episode(
                    slot=slot,
                    list_id=target.listId,
                    title=target.title,
                    subtitle=target.subtitle,
                    duration=max(0.0, float(target.duration or 0.0)),
                    media_type=target.mediaType,
                    safe_public_url=safe_public_url,
                    has_thumb_source=bool(target.thumbnailUrl),
                    has_subtitles=bool(target.hasSubtitles),
                    jellyfin_item_id=target.jellyfinItemId,
                    s_name=s_name,
                    s_season=s_season,
                    s_ep=s_ep,
                )

        out: list[dict[str, Any]] = []
        for bucket in sorted(buckets.values(), key=lambda b: str(b["name"]).lower()):
            name_low = str(bucket["name"]).lower()
            eps: list[dict[str, Any]] = bucket["episodes"]
            if tokens:
                if all(tok in name_low for tok in tokens):
                    matched_eps = eps
                else:
                    matched_eps = [
                        ep
                        for ep in eps
                        if all(
                            tok in f"{name_low} {str(ep['title']).lower()} {str(ep['subtitle']).lower()}"
                            for tok in tokens
                        )
                    ]
                    if not matched_eps:
                        continue
            else:
                matched_eps = eps

            seasons_map: dict[int, list[dict[str, Any]]] = {}
            for ep in matched_eps:
                seasons_map.setdefault(int(ep["seasonNumber"]), []).append(ep)

            seasons_list: list[dict[str, Any]] = []
            for s_num in sorted(seasons_map):
                s_eps = sorted(
                    seasons_map[s_num],
                    key=lambda e: (int(e["episodeNumber"]), str(e["title"]).lower(), int(e["slot"])),
                )
                seasons_list.append(
                    {
                        "seasonNumber": s_num,
                        "episodeCount": len(s_eps),
                        "episodes": s_eps,
                    }
                )

            out.append(
                {
                    "name": bucket["name"],
                    "listId": bucket["listId"],
                    "startSlot": bucket["startSlot"],
                    "seasonCount": max(1, len(seasons_list)),
                    "episodeCount": len(matched_eps),
                    "hasThumbnail": bool(bucket["hasThumbnail"]),
                    "thumbnailUrl": bucket["thumbnailUrl"],
                    "seasons": seasons_list,
                }
            )

        return out

    def get_grouped_series_page(
        self,
        query: str = "",
        limit: int = 500,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return a paginated slice of grouped series plus total matching series count."""
        capped_limit = max(1, min(int(limit), 2000))
        safe_offset = max(0, int(offset))
        all_series = self._build_grouped_series(query=query)
        total_count = len(all_series)
        return all_series[safe_offset : safe_offset + capped_limit], total_count

    def get_grouped_series(self, query: str = "", limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        """Return grouped Series -> Seasons -> Episodes using strictly redacted/proxy URLs."""
        page, _ = self.get_grouped_series_page(query=query, limit=limit, offset=offset)
        return page

    @staticmethod
    def _allocate_in_world_list_budgets(
        avail_counts: list[int],
        max_slots: int = MAX_SERVER_LIST_SLOTS,
        align: int = UI_ROW_ALIGNMENT,
    ) -> list[int]:
        """Fair water-filling allocator across non-empty lists respecting 8-slot row alignment."""
        if not avail_counts or max_slots <= 0:
            return [0] * len(avail_counts)

        cursor = 0
        fits_all = True
        for count in avail_counts:
            if count <= 0:
                continue
            if cursor % align != 0:
                cursor += align - (cursor % align)
            if cursor + count > max_slots:
                fits_all = False
                break
            cursor += count
        if fits_all:
            return list(avail_counts)

        total_blocks = max_slots // align
        non_empty = [i for i, c in enumerate(avail_counts) if c > 0]
        if total_blocks <= 0 or not non_empty:
            return [0] * len(avail_counts)

        if len(non_empty) > total_blocks:
            out = [0] * len(avail_counts)
            for idx in non_empty[:total_blocks]:
                out[idx] = min(avail_counts[idx], align)
            return out

        max_blocks = {i: math.ceil(avail_counts[i] / align) for i in non_empty}
        blocks = {i: 0 for i in non_empty}
        remaining = total_blocks
        while remaining > 0:
            active = [i for i in non_empty if blocks[i] < max_blocks[i]]
            if not active:
                break
            if remaining >= len(active):
                min_headroom = min(max_blocks[i] - blocks[i] for i in active)
                step = min(remaining // len(active), min_headroom)
                for i in active:
                    blocks[i] += step
                remaining -= step * len(active)
            else:
                for i in active[:remaining]:
                    blocks[i] += 1
                remaining = 0

        return [min(avail_counts[i], blocks.get(i, 0) * align) for i in range(len(avail_counts))]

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

    def _build_web_catalog_index(self) -> None:
        """Pre-compute API payloads, per-list index slices, and an inverted trigram search index."""
        summary_by_id = {s.id: s for s in self._index.lists}
        lists_meta: list[dict[str, Any]] = []
        source_kinds_by_id: dict[str, str] = {}
        web_rows: list[dict[str, Any]] = []
        web_blobs: list[str] = []
        web_targets: list[ResolvedServerListTarget] = []
        indices_by_list: dict[str, list[int]] = {}
        index_sets_by_list: dict[str, set[int]] = {}
        trigrams: dict[str, set[int]] = {}
        total_catalog_items = 0

        for source, entries in self._catalog_entries:
            total_catalog_items += len(entries)
            source_kinds_by_id[source.id] = source.kind
            sm = summary_by_id.get(source.id)
            lists_meta.append(
                {
                    "id": source.id,
                    "title": source.title,
                    "kind": source.kind,
                    "itemCount": len(entries),
                    "inWorldCount": sm.itemCount if sm is not None else 0,
                    "truncated": len(entries) > (sm.itemCount if sm is not None else 0),
                }
            )
            list_bucket: list[int] = []
            list_set: set[int] = set()
            source_title_low = source.title.lower()
            source_id_low = source.id.lower()

            for entry in entries:
                raw_url = entry.url.strip()
                if not raw_url:
                    continue
                title = (entry.title or raw_url).strip()[:160]
                subtitle = entry.subtitle.strip()[:160]
                series_name = entry.seriesName.strip()[:120]
                duration = max(0.0, float(entry.duration or 0.0))

                slot = self._catalog_slot_by_obj_id.get(id(entry), -1)
                public_url = self._strip_api_key(raw_url)[:2048]
                if slot < 0:
                    slot = self._catalog_slot_by_key.get((source.id, public_url, title), -1)

                media_type = self._catalog_resolved_media_types.get(id(entry)) or entry.mediaType or "video"
                preferred = entry.preferredBackend if entry.preferredBackend != "auto" else source.preferredBackend
                has_thumb = False
                thumb_url = ""
                if slot >= 0 and entry.thumbnailUrl:
                    has_thumb = True
                    thumb_url = f"/api/v1/server-lists/thumb/{slot}.jpg"
                elif (
                    entry.thumbnailUrl
                    and source.kind in ("json_catalog", "m3u_catalog")
                    and entry.thumbnailUrl.lower().startswith("https://")
                    and "api_key=" not in entry.thumbnailUrl.lower()
                    and "x-plex-token=" not in entry.thumbnailUrl.lower()
                ):
                    has_thumb = True
                    thumb_url = entry.thumbnailUrl[:2048]

                is_karaoke = source.id.startswith("karamoe") or ("karaoke" in subtitle.lower())
                row_idx = len(web_rows)
                web_rows.append(
                    {
                        "slot": slot,
                        "listId": source.id,
                        "sourceId": source.id,
                        "sourceName": source.title,
                        "source": "karaoke" if is_karaoke else source.kind,
                        "title": title or public_url,
                        "subtitle": subtitle,
                        "duration": duration,
                        "mediaType": media_type,
                        "itemType": media_type,
                        "preferredBackend": preferred,
                        "url": public_url,
                        "sourceUrl": public_url,
                        "hasThumbnail": has_thumb,
                        "thumbnailUrl": thumb_url,
                        "hasSubtitles": bool(entry.hasSubtitles),
                        "isKaraoke": is_karaoke,
                    }
                )
                web_targets.append(
                    ResolvedServerListTarget(
                        slot=slot,
                        listId=source.id,
                        sourceUrl=raw_url,
                        publicSourceUrl=public_url,
                        title=title or public_url,
                        subtitle=subtitle,
                        duration=duration,
                        mediaType=media_type,
                        preferredBackend=preferred,
                        thumbnailUrl=entry.thumbnailUrl[:2048] if (slot >= 0 or source.kind in ("json_catalog", "m3u_catalog")) else "",
                        hasSubtitles=bool(entry.hasSubtitles),
                        jellyfinItemId=entry.jellyfinItemId,
                        jellyfinBaseUrl=entry.jellyfinBaseUrl,
                        jellyfinApiKey=entry.jellyfinApiKey,
                        mediaSource=entry.mediaSource,
                        seriesName=series_name,
                        seasonNumber=max(0, int(entry.seasonNumber or 0)),
                        episodeNumber=max(0, int(entry.episodeNumber or 0)),
                    )
                )
                blob = f"{title} {subtitle} {series_name} {source_title_low} {source_id_low}".lower()
                web_blobs.append(blob)
                list_bucket.append(row_idx)
                list_set.add(row_idx)
                for tg in self._extract_search_trigrams(blob):
                    bucket = trigrams.get(tg)
                    if bucket is None:
                        trigrams[tg] = {row_idx}
                    else:
                        bucket.add(row_idx)

            indices_by_list[source.id] = list_bucket
            index_sets_by_list[source.id] = list_set

        self._web_rows = web_rows
        self._web_blobs = web_blobs
        self._web_search_targets = web_targets
        self._web_indices_by_list = indices_by_list
        self._web_index_sets_by_list = index_sets_by_list
        self._web_lists_meta = lists_meta
        self._web_source_kinds_by_id = source_kinds_by_id
        self._web_total_catalog_items = total_catalog_items
        self._web_trigrams = trigrams
        self._web_query_cache.clear()
        self._sync_validation_targets()

    def _query_matching_indices(self, list_id: str, clean_q: str) -> list[int]:
        clean_list = str(list_id or "all").strip() or "all"
        if not clean_q:
            if clean_list == "all":
                return list(range(len(self._web_rows)))
            return self._web_indices_by_list.get(clean_list, [])

        cache_key = (clean_list, clean_q)
        cached = self._web_query_cache.get(cache_key)
        if cached is not None:
            self._web_query_cache.move_to_end(cache_key)
            return cached

        tokens = [t for t in clean_q.split() if t]
        if not tokens:
            return []

        candidate_sets: list[set[int]] = []
        if clean_list != "all":
            list_set = self._web_index_sets_by_list.get(clean_list)
            if not list_set:
                self._web_query_cache[cache_key] = []
                return []
            candidate_sets.append(list_set)

        for tok in tokens:
            for sub in _TRIGRAM_TOKEN_RE.findall(tok):
                if len(sub) < 3:
                    continue
                for i in range(len(sub) - 2):
                    tg = sub[i : i + 3]
                    posting = self._web_trigrams.get(tg)
                    if not posting:
                        self._web_query_cache[cache_key] = []
                        return []
                    candidate_sets.append(posting)

        blobs = self._web_blobs
        if candidate_sets:
            candidate_sets.sort(key=len)
            narrowed = candidate_sets[0]
            if len(candidate_sets) > 1:
                narrowed = narrowed.intersection(*candidate_sets[1:])
            matched = [idx for idx in sorted(narrowed) if all(tok in blobs[idx] for tok in tokens)]
        else:
            base_indices = range(len(blobs)) if clean_list == "all" else self._web_indices_by_list.get(clean_list, [])
            matched = [idx for idx in base_indices if all(tok in blobs[idx] for tok in tokens)]

        self._web_query_cache[cache_key] = matched
        while len(self._web_query_cache) > MAX_WEB_QUERY_CACHE:
            self._web_query_cache.popitem(last=False)
        return matched

    def search_targets(
        self,
        query: str,
        *,
        list_id: str = "all",
        limit: int = 120,
    ) -> list[ResolvedServerListTarget]:
        """Fast trigram-indexed lookup across ALL cached entries (including items > 2,048)."""
        clean_q = str(query or "").strip().lower()
        if not clean_q or not self._web_search_targets:
            return []
        cap = max(1, min(int(limit), 500))
        indices = self._query_matching_indices(list_id, clean_q)
        return [self._web_search_targets[idx] for idx in indices[:cap]]

    def get_web_catalog_page(
        self,
        *,
        list_id: str = "all",
        query: str = "",
        page: int = 0,
        page_size: int = 36,
        status_filter: str = "all",
    ) -> dict[str, Any]:
        """Return a fast O(1)/trigram-indexed paginated slice across all cached entries (up to 50k/list)."""
        clean_list_id = str(list_id or "all").strip() or "all"
        clean_q = str(query or "").strip().lower()
        clean_status = str(status_filter or "all").strip().lower()
        if clean_status not in ("all", "passed", "failed", "waiting"):
            clean_status = "all"
        safe_limit = max(1, min(int(page_size), 100))
        safe_page = max(0, int(page))

        if clean_status != "all" and self._validator is not None:
            if not clean_q:
                if clean_list_id == "all":
                    base_indices: list[int] | range = range(len(self._web_rows))
                else:
                    base_indices = self._web_indices_by_list.get(clean_list_id, [])
            else:
                base_indices = self._query_matching_indices(clean_list_id, clean_q)
            matching = [
                idx
                for idx in base_indices
                if self._validator.get_status(
                    self._web_search_targets[idx].sourceUrl
                    if idx < len(self._web_search_targets)
                    else str(self._web_rows[idx].get("url") or "")
                )
                == clean_status
            ]
            total_items = len(matching)
            total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
            if total_pages > 0 and safe_page >= total_pages:
                safe_page = total_pages - 1
            start = safe_page * safe_limit
            slice_indices = list(matching[start : start + safe_limit])
        elif not clean_q:
            if clean_list_id == "all":
                total_items = len(self._web_rows)
                total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
                if total_pages > 0 and safe_page >= total_pages:
                    safe_page = total_pages - 1
                start = safe_page * safe_limit
                slice_indices = list(range(start, min(total_items, start + safe_limit)))
            else:
                list_indices = self._web_indices_by_list.get(clean_list_id, [])
                total_items = len(list_indices)
                total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
                if total_pages > 0 and safe_page >= total_pages:
                    safe_page = total_pages - 1
                start = safe_page * safe_limit
                slice_indices = list(list_indices[start : start + safe_limit])
        else:
            matching = self._query_matching_indices(clean_list_id, clean_q)
            total_items = len(matching)
            total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
            if total_pages > 0 and safe_page >= total_pages:
                safe_page = total_pages - 1
            start = safe_page * safe_limit
            slice_indices = list(matching[start : start + safe_limit])

        if self._validator is not None:
            page_rows = [
                self._validator.annotate_row(
                    self._web_rows[idx],
                    raw_url=self._web_search_targets[idx].sourceUrl if idx < len(self._web_search_targets) else "",
                )
                for idx in slice_indices
            ]
            validation_summary: dict[str, Any] | None = self._validator.get_summary(clean_list_id)
        else:
            page_rows = [self._web_rows[idx] for idx in slice_indices]
            validation_summary = None

        out: dict[str, Any] = {
            "revision": self._revision,
            "page": safe_page,
            "pageSize": safe_limit,
            "totalItems": total_items,
            "totalPages": total_pages,
            "totalCatalogItems": self._web_total_catalog_items,
            "statusFilter": clean_status,
            "lists": self._web_lists_meta,
            "items": page_rows,
        }
        if validation_summary is not None:
            out["validationSummary"] = validation_summary
        return out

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
                elif source.kind == "plex" and source.baseUrl:
                    try:
                        fetched = await self._fetch_plex_items(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Plex server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.baseUrl),
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "subsonic" and source.baseUrl:
                    try:
                        fetched = await self._fetch_subsonic_items(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Subsonic server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.baseUrl),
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
                elif source.kind == "m3u_catalog" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_m3u_catalog(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch M3U server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))

                resolved_groups.append((source, entries[: min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)]))
            index = self._commit_resolved_groups(settings, resolved_groups)
            self._save_disk_cache(settings, sources, time.time())
            return index

    def _commit_resolved_groups(
        self,
        settings: ServerSettings,
        resolved_groups: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]],
    ) -> ServerListIndexPayload:

        prepared_by_list: list[tuple[ServerListSourceConfig, list[tuple[ServerListEntrySource, str, int, int]]]] = []
        catalog_entries: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []
        resolved_media_types: dict[int, MediaType] = {}

        for source, entries in resolved_groups:
            prepared: list[tuple[ServerListEntrySource, str, int, int]] = []
            for entry in entries:
                url = entry.url.strip()
                if not url:
                    continue
                s_name = entry.seriesName.strip()
                s_season = max(0, int(entry.seasonNumber or 0))
                s_ep = max(0, int(entry.episodeNumber or 0))
                if not s_name or (s_season == 0 and s_ep == 0):
                    s_name, s_season, s_ep = extract_series_episode_info(
                        entry.title,
                        series_name=s_name,
                        season_num=s_season if s_season > 0 else None,
                        ep_num=s_ep if s_ep > 0 else None,
                    )
                resolved_media_types[id(entry)] = self._resolve_media_type(source, entry, settings)
                prepared.append((entry, s_name, s_season, s_ep))

            if any(s_name for _, s_name, _, _ in prepared):
                prepared.sort(
                    key=lambda tup: (
                        0 if tup[1] else 1,
                        tup[1].lower() if tup[1] else "\uffff" + tup[0].title.lower(),
                        tup[2],
                        tup[3],
                        tup[0].title.lower(),
                    )
                )
            prepared_by_list.append((source, prepared))
            catalog_entries.append((source, [tup[0] for tup in prepared]))

        budgets = self._allocate_in_world_list_budgets(
            [len(p) for _, p in prepared_by_list],
            max_slots=MAX_SERVER_LIST_SLOTS,
            align=UI_ROW_ALIGNMENT,
        )

        new_slots: dict[int, ResolvedServerListTarget] = {}
        pages_items: dict[int, list[ServerListItem]] = {}
        summaries: list[ServerListSummary] = []
        slot_by_obj_id: dict[int, int] = {}
        slot_by_key: dict[tuple[str, str, str], int] = {}

        cursor = 0
        total_items = 0

        for list_idx, (source, prepared) in enumerate(prepared_by_list):
            avail_count = len(prepared)
            budget = budgets[list_idx]

            if budget <= 0:
                aligned_cursor = cursor
                if aligned_cursor % UI_ROW_ALIGNMENT != 0:
                    aligned_cursor += UI_ROW_ALIGNMENT - (aligned_cursor % UI_ROW_ALIGNMENT)
                if aligned_cursor >= MAX_SERVER_LIST_SLOTS:
                    if avail_count > 0:
                        logger.warning(
                            "Reached maximum %d server-list slots; skipping list %s.",
                            MAX_SERVER_LIST_SLOTS,
                            source.id,
                        )
                    continue
                summaries.append(
                    ServerListSummary(
                        id=source.id,
                        title=source.title,
                        kind=source.kind,
                        startSlot=aligned_cursor,
                        itemCount=0,
                        totalAvailableItems=avail_count,
                        truncated=avail_count > 0,
                        groups=[],
                    )
                )
                continue

            # Align every list's startSlot to a multiple of 8 (UI row page size) so every
            # 8-row UI page lives strictly inside one single 64-item server page.
            if cursor % UI_ROW_ALIGNMENT != 0:
                cursor += UI_ROW_ALIGNMENT - (cursor % UI_ROW_ALIGNMENT)
            if cursor >= MAX_SERVER_LIST_SLOTS:
                logger.warning("Reached maximum %d server-list slots; skipping list %s.", MAX_SERVER_LIST_SLOTS, source.id)
                break

            start_slot = cursor
            count_for_list = 0

            list_groups: list[ServerListGroupSummary] = []
            cur_group_key = ""
            cur_group_name = ""
            cur_group_start = 0
            cur_group_count = 0
            cur_group_seasons: set[int] = set()

            def _flush_group() -> None:
                nonlocal cur_group_key, cur_group_name, cur_group_start, cur_group_count, cur_group_seasons
                if cur_group_key and cur_group_count > 0:
                    list_groups.append(
                        ServerListGroupSummary(
                            name=cur_group_name,
                            startSlot=cur_group_start,
                            itemCount=cur_group_count,
                            seasonCount=max(1, len(cur_group_seasons)),
                        )
                    )
                cur_group_key = ""
                cur_group_name = ""
                cur_group_start = 0
                cur_group_count = 0
                cur_group_seasons = set()

            for entry, s_name, s_season, s_ep in prepared[:budget]:
                if cursor >= MAX_SERVER_LIST_SLOTS:
                    break
                url = entry.url.strip()

                media_type = resolved_media_types.get(id(entry)) or self._resolve_media_type(source, entry, settings)
                preferred = entry.preferredBackend if entry.preferredBackend != "auto" else source.preferredBackend
                title = (entry.title or url).strip()[:160]
                subtitle = entry.subtitle.strip()[:160]
                duration = max(0.0, float(entry.duration or 0.0))

                public_url = self._strip_api_key(url)
                slot = cursor
                cursor += 1
                count_for_list += 1
                total_items += 1

                slot_by_obj_id[id(entry)] = slot
                slot_by_key.setdefault((source.id, public_url[:2048], title), slot)

                g_key = s_name.lower() if s_name else ""
                if g_key:
                    if g_key == cur_group_key:
                        cur_group_count += 1
                        if s_season > 0:
                            cur_group_seasons.add(s_season)
                    else:
                        _flush_group()
                        cur_group_key = g_key
                        cur_group_name = s_name
                        cur_group_start = slot
                        cur_group_count = 1
                        cur_group_seasons = {s_season} if s_season > 0 else set()
                else:
                    _flush_group()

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
                    seriesName=s_name,
                    seasonNumber=s_season,
                    episodeNumber=s_ep,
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
                        seriesName=s_name,
                        seasonNumber=s_season,
                        episodeNumber=s_ep,
                    )
                )

            _flush_group()

            summaries.append(
                ServerListSummary(
                    id=source.id,
                    title=source.title,
                    kind=source.kind,
                    startSlot=start_slot,
                    itemCount=count_for_list,
                    totalAvailableItems=avail_count,
                    truncated=count_for_list < avail_count,
                    groups=list_groups,
                )
            )

        total_pages = min(MAX_SERVER_LIST_PAGES, math.ceil(cursor / SERVER_LIST_PAGE_SIZE)) if cursor > 0 else 0
        self._revision += 1
        self._catalog_entries = catalog_entries
        self._catalog_slot_by_obj_id = slot_by_obj_id
        self._catalog_slot_by_key = slot_by_key
        self._catalog_resolved_media_types = resolved_media_types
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
        index_titles: list[str] = [""] * cursor
        index_media_types: list[int] = [0] * cursor
        for slot_idx, target in new_slots.items():
            if 0 <= slot_idx < cursor:
                index_titles[slot_idx] = target.title
                index_media_types[slot_idx] = _MEDIA_TYPE_TO_INT.get(target.mediaType, 0)
        self._search_index = ServerListSearchIndexPayload(
            protocolVersion=1,
            revision=self._revision,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=total_items,
            titles=index_titles,
            mediaTypes=index_media_types,
        )
        self.store.save_server_lists_revision(self._revision)
        self._build_web_catalog_index()
        return self._index

    def _cache_file_path(self) -> Path:
        return self.store.data_dir / SERVER_LISTS_CACHE_FILENAME

    def _save_disk_cache(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
        saved_at_unix: float,
    ) -> None:
        cache_path = self._cache_file_path()
        if not sources:
            try:
                cache_path.unlink(missing_ok=True)
            except OSError:
                pass
            return

        payload = {
            "version": 1,
            "sourcesSignature": self._sources_signature(sources, settings),
            "savedAtUnix": float(saved_at_unix),
            "entriesById": {
                sid: [entry.model_dump(mode="json") for entry in entries]
                for sid, entries in self._last_entries_by_id.items()
            },
        }
        try:
            self.store.ensure_dir()
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.store.data_dir),
                prefix=".tmp-sl-cache-",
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
        except Exception as exc:
            logger.warning("Failed to persist server lists disk cache: %s", exc)

    def load_disk_cache(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
        *,
        max_age_s: float = 1800.0,
    ) -> tuple[bool, bool]:
        """Restore server-list catalogs and web search index from gzipped disk cache without network calls."""
        if not sources:
            return False, False
        cache_path = self._cache_file_path()
        if not cache_path.is_file():
            return False, False
        try:
            with gzip.open(cache_path, "rb") as gz:
                payload = json.loads(gz.read().decode("utf-8"))
        except Exception:
            return False, False

        if not isinstance(payload, dict) or payload.get("version") != 1:
            return False, False
        expected_sig = self._sources_signature(sources, settings)
        if payload.get("sourcesSignature") != expected_sig:
            return False, False

        raw_by_id = payload.get("entriesById")
        if not isinstance(raw_by_id, dict):
            return False, False

        restored_by_id: dict[str, list[ServerListEntrySource]] = {}
        resolved_groups: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []
        for source in sources:
            entries: list[ServerListEntrySource] = list(source.entries)
            raw_list = raw_by_id.get(source.id)
            if isinstance(raw_list, list):
                parsed_remote: list[ServerListEntrySource] = []
                for item in raw_list:
                    try:
                        parsed_remote.append(ServerListEntrySource.model_validate(item))
                    except Exception:
                        continue
                restored_by_id[source.id] = parsed_remote
                entries.extend(parsed_remote)
            resolved_groups.append((source, entries[: min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)]))

        self._last_entries_by_id = restored_by_id
        self._commit_resolved_groups(settings, resolved_groups)
        try:
            saved_at = float(payload.get("savedAtUnix") or 0.0)
        except (TypeError, ValueError):
            saved_at = 0.0
        is_fresh = saved_at > 0.0 and (time.time() - saved_at) < max(60.0, float(max_age_s))
        return True, is_fresh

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
        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)

        try:
            while len(results) < limit_cap:
                batch_limit = min(JELLYFIN_PAGE_BATCH, limit_cap - len(results))
                item_types_val = source.itemTypes or "Movie"
                sort_by_val = source.sortBy or "SortName"
                if "episode" in item_types_val.lower() and sort_by_val == "SortName":
                    sort_by_val = "SeriesSortName,ParentIndexNumber,IndexNumber"
                params: dict[str, str | int] = {
                    "recursive": "true",
                    "includeItemTypes": item_types_val,
                    "sortBy": sort_by_val,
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

                    media_sources = item.get("MediaSources")
                    primary_ms = (
                        media_sources[0]
                        if isinstance(media_sources, list) and media_sources and isinstance(media_sources[0], dict)
                        else None
                    )

                    if is_audio:
                        stream_url = build_jellyfin_audio_stream_url(
                            base,
                            item_id,
                            primary_ms,
                            api_key=source.apiKey,
                        )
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

    async def _fetch_remote_catalog_text(
        self,
        source_url: str,
        settings: ServerSettings,
        *,
        accept: str,
        label: str,
        http_client: httpx.AsyncClient | None = None,
    ) -> tuple[str, str]:
        validated = await validate_external_url_async(
            source_url.strip(),
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )

        provided_client = http_client or self._http_client
        own_client = provided_client is None
        client = provided_client or httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(20.0, read=45.0))
        headers = {**_CATALOG_FETCH_HEADERS, "Accept": accept}
        try:
            async with client.stream("GET", validated, headers=headers) as resp:
                if resp.status_code != 200:
                    raise RuntimeError(f"{label} returned HTTP {resp.status_code}")
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > MAX_REMOTE_CATALOG_BYTES:
                        raise RuntimeError(f"{label} exceeds 16 MB safety limit.")
                    chunks.append(chunk)
                return validated, b"".join(chunks).decode("utf-8-sig", errors="replace")
        finally:
            if own_client:
                await client.aclose()

    async def _fetch_json_catalog(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        target_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        own_client = self._http_client is None
        shared_client = self._http_client or httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(20.0, read=45.0))
        try:
            validated, body = await self._fetch_remote_catalog_text(
                source.sourceUrl,
                settings,
                accept="application/json",
                label="JSON catalog",
                http_client=shared_client,
            )
            raw = json.loads(body)

            items_list: list[Any]
            if isinstance(raw, list):
                items_list = raw
            elif isinstance(raw, dict):
                items_list = (
                    raw.get("items")
                    or raw.get("Items")
                    or raw.get("entries")
                    or raw.get("data")
                    or raw.get("channels")
                    or raw.get("streams")
                    or raw.get("content")
                    or []
                )
            else:
                items_list = []

            parsed = parse_cdnbean_or_generic_items(
                items_list,
                default_media_type=source.mediaTypeOverride,
                audio_extensions=settings.defaults.audioExtensions,
                source_url=validated,
            )

            # Auto-paginate Karaoke Mugen (/api/karas/search) in <=1,000-item chunks using bounded
            # concurrency so the full 24k+ catalog loads quickly while staying well under 16 MB/page.
            parsed_url = urlsplit(validated)
            is_karamoe_search = (
                (parsed_url.hostname or "").lower().rstrip(".").endswith("kara.moe")
                and "/api/karas/search" in parsed_url.path.lower()
                and isinstance(raw, dict)
                and isinstance(raw.get("content"), list)
            )
            if is_karamoe_search and len(parsed) < target_cap and len(raw["content"]) > 0:
                infos = raw.get("infos") if isinstance(raw.get("infos"), dict) else {}
                try:
                    api_total = int(infos.get("count") or 0)
                except (TypeError, ValueError):
                    api_total = 0
                try:
                    initial_from = max(0, int(infos.get("from") or 0))
                except (TypeError, ValueError):
                    initial_from = 0

                existing_params = dict(parse_qsl(parsed_url.query, keep_blank_values=True))
                seen_urls = {entry.url for entry in parsed}
                first_step = len(raw["content"])
                cursor_from = initial_from + first_step

                if api_total > 0:
                    end_limit = min(api_total, initial_from + target_cap)
                    offsets: list[int] = []
                    pos = cursor_from
                    while pos < end_limit and len(offsets) < 60:
                        offsets.append(pos)
                        pos += 1000

                    if offsets:
                        sem = asyncio.Semaphore(4)

                        async def _fetch_chunk(off: int) -> list[ServerListEntrySource]:
                            chunk_size = min(1000, max(1, end_limit - off))
                            page_params = dict(existing_params)
                            page_params["from"] = str(off)
                            page_params["size"] = str(chunk_size)
                            next_url = urlunsplit(
                                (
                                    parsed_url.scheme,
                                    parsed_url.netloc,
                                    parsed_url.path,
                                    urlencode(page_params),
                                    parsed_url.fragment,
                                )
                            )
                            async with sem:
                                _, next_body = await self._fetch_remote_catalog_text(
                                    next_url,
                                    settings,
                                    accept="application/json",
                                    label="JSON catalog",
                                    http_client=shared_client,
                                )
                            next_raw = json.loads(next_body)
                            next_rows = next_raw.get("content") if isinstance(next_raw, dict) else None
                            if not isinstance(next_rows, list) or not next_rows:
                                return []
                            return parse_cdnbean_or_generic_items(
                                next_rows,
                                default_media_type=source.mediaTypeOverride,
                                audio_extensions=settings.defaults.audioExtensions,
                                source_url=next_url,
                            )

                        batches = await asyncio.gather(*(_fetch_chunk(off) for off in offsets))
                        for batch_entries in batches:
                            for entry in batch_entries:
                                if entry.url not in seen_urls:
                                    seen_urls.add(entry.url)
                                    parsed.append(entry)
                else:
                    for _page_hop in range(60):
                        if len(parsed) >= target_cap:
                            break
                        chunk_size = min(1000, max(1, target_cap - len(parsed)))
                        page_params = dict(existing_params)
                        page_params["from"] = str(cursor_from)
                        page_params["size"] = str(chunk_size)
                        next_url = urlunsplit(
                            (
                                parsed_url.scheme,
                                parsed_url.netloc,
                                parsed_url.path,
                                urlencode(page_params),
                                parsed_url.fragment,
                            )
                        )
                        _, next_body = await self._fetch_remote_catalog_text(
                            next_url,
                            settings,
                            accept="application/json",
                            label="JSON catalog",
                            http_client=shared_client,
                        )
                        next_raw = json.loads(next_body)
                        next_rows = next_raw.get("content") if isinstance(next_raw, dict) else None
                        if not isinstance(next_rows, list) or not next_rows:
                            break
                        next_parsed = parse_cdnbean_or_generic_items(
                            next_rows,
                            default_media_type=source.mediaTypeOverride,
                            audio_extensions=settings.defaults.audioExtensions,
                            source_url=next_url,
                        )
                        for entry in next_parsed:
                            if entry.url not in seen_urls:
                                seen_urls.add(entry.url)
                                parsed.append(entry)
                        cursor_from += len(next_rows)
                        if len(next_rows) < chunk_size:
                            break

            return parsed[:target_cap]
        finally:
            if own_client:
                await shared_client.aclose()

    async def _fetch_m3u_catalog(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        _validated, body = await self._fetch_remote_catalog_text(
            source.sourceUrl,
            settings,
            accept="application/vnd.apple.mpegurl, audio/x-mpegurl, text/plain, */*",
            label="M3U catalog",
        )
        return parse_m3u_catalog(
            body,
            default_media_type=source.mediaTypeOverride,
            audio_extensions=settings.defaults.audioExtensions,
            max_items=min(source.maxItems, MAX_WEB_CATALOG_PER_LIST),
            allow_live_schemes=True,
            base_url=_validated,
        )

    async def _fetch_plex_items(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        """Fetch movies, episodes (with series grouping), or music tracks from Plex Media Server."""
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
            headers["X-Plex-Token"] = source.apiKey

        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        section_id = (source.sectionId or source.parentId or "").strip()
        if section_id:
            endpoint = f"{base}/library/sections/{quote(section_id, safe='')}/all"
        else:
            endpoint = f"{base}/library/recentlyAdded"

        params = {
            "X-Plex-Container-Start": 0,
            "X-Plex-Container-Size": limit_cap,
        }
        req_url = f"{endpoint}?{urlencode(params)}"

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(20.0, read=45.0))
        try:
            resp = await client.get(req_url, headers=headers)
            if resp.status_code != 200:
                raise RuntimeError(f"Plex returned HTTP {resp.status_code}")
            payload = resp.json()
        finally:
            if own_client:
                await client.aclose()

        container = payload.get("MediaContainer") if isinstance(payload, dict) else None
        raw_items = container.get("Metadata") if isinstance(container, dict) else None
        if not isinstance(raw_items, list):
            return []

        token_qs = f"X-Plex-Token={quote(source.apiKey, safe='')}" if source.apiKey else ""
        results: list[ServerListEntrySource] = []

        for item in raw_items:
            if not isinstance(item, dict):
                continue
            media_list = item.get("Media")
            part_key = ""
            if isinstance(media_list, list) and media_list and isinstance(media_list[0], dict):
                parts = media_list[0].get("Part")
                if isinstance(parts, list) and parts and isinstance(parts[0], dict):
                    part_key = str(parts[0].get("key") or "").strip()
            if not part_key:
                continue

            if not part_key.startswith("/"):
                part_key = "/" + part_key
            stream_url = f"{base}{part_key}"
            if token_qs:
                sep = "&" if "?" in stream_url else "?"
                stream_url = f"{stream_url}{sep}{token_qs}"

            raw_type = str(item.get("type") or "").strip().lower()
            raw_title = str(item.get("title") or "").strip()
            gp_title = str(item.get("grandparentTitle") or "").strip()
            parent_title = str(item.get("parentTitle") or "").strip()
            year = item.get("year")
            dur_ms = item.get("duration")
            dur_seconds = float(dur_ms) / 1000.0 if isinstance(dur_ms, (int, float)) and dur_ms > 0 else 0.0

            series_name = ""
            season_num = 0
            episode_num = 0
            subtitle = ""

            if raw_type == "track" or source.mediaTypeOverride == "audio":
                media_type: MediaType = "audio"
                artist = gp_title or str(item.get("originalTitle") or "").strip()
                title = raw_title or part_key
                sub_parts = [p for p in (artist[:60], parent_title[:60], _format_duration_minutes(dur_seconds)) if p]
                subtitle = " · ".join(sub_parts)
            elif raw_type == "episode":
                media_type = "video"
                s_idx = _coerce_nonneg_int(item.get("parentIndex"))
                e_idx = _coerce_nonneg_int(item.get("index"))
                if gp_title:
                    code = ""
                    if s_idx is not None and e_idx is not None:
                        code = f" S{s_idx:02d}E{e_idx:02d}"
                    elif e_idx is not None:
                        code = f" E{e_idx:02d}"
                    title = f"{gp_title}{code}"
                    if raw_title and raw_title.lower() not in title.lower():
                        title = f"{title} - {raw_title}"
                else:
                    title = raw_title or part_key
                series_name, season_num, episode_num = extract_series_episode_info(
                    title,
                    series_name=gp_title,
                    season_num=s_idx,
                    ep_num=e_idx,
                )
                sub_parts = [p for p in (parent_title[:60], _format_duration_minutes(dur_seconds)) if p]
                subtitle = " · ".join(sub_parts)
            else:
                media_type = "video"
                title = raw_title or part_key
                if isinstance(year, int) and year > 1800 and f"({year})" not in title:
                    title = f"{title} ({year})"
                genres_raw = item.get("Genre")
                genre_names: list[str] = []
                if isinstance(genres_raw, list):
                    for g in genres_raw[:3]:
                        if isinstance(g, dict) and g.get("tag"):
                            genre_names.append(str(g["tag"]).strip())
                sub_parts = [p for p in (", ".join(genre_names), _format_duration_minutes(dur_seconds)) if p]
                subtitle = " · ".join(sub_parts)

            thumb_path = str(
                item.get("thumb") or item.get("parentThumb") or item.get("grandparentThumb") or ""
            ).strip()
            thumb_url = ""
            if thumb_path:
                transcode_params: dict[str, str | int] = {
                    "width": 512,
                    "height": 512,
                    "minSize": 1,
                    "url": thumb_path,
                }
                if source.apiKey:
                    transcode_params["X-Plex-Token"] = source.apiKey
                thumb_url = f"{base}/photo/:/transcode?{urlencode(transcode_params)}"

            results.append(
                ServerListEntrySource(
                    url=stream_url,
                    title=title[:160],
                    subtitle=subtitle[:160],
                    duration=max(0.0, dur_seconds),
                    mediaType=media_type,
                    preferredBackend=source.preferredBackend,
                    thumbnailUrl=thumb_url[:2048],
                    hasSubtitles=False,
                    seriesName=series_name,
                    seasonNumber=season_num,
                    episodeNumber=episode_num,
                )
            )
            if len(results) >= limit_cap:
                break

        return results[:limit_cap]

    @staticmethod
    def _build_subsonic_auth_params(username: str, password: str) -> dict[str, str]:
        """Build OpenSubsonic salted MD5 authentication query parameters (`u/t/s/v/c/f`)."""
        salt = secrets.token_hex(8)
        token = hashlib.md5(f"{password}{salt}".encode("utf-8")).hexdigest()
        return {
            "u": username,
            "t": token,
            "s": salt,
            "v": "1.16.1",
            "c": "vrvideo",
            "f": "json",
        }

    async def _fetch_subsonic_items(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        """Fetch albums & tracks from Subsonic / Navidrome / OpenSubsonic servers as audio items."""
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

        username = (source.username or "").strip()
        password = source.apiKey or ""
        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        album_offset = 0
        album_batch_size = 50
        max_album_pages = 200

        try:
            for _page in range(max_album_pages):
                if len(results) >= limit_cap:
                    break
                list_auth = self._build_subsonic_auth_params(username, password)
                list_params = {
                    "type": "alphabeticalByName",
                    "size": album_batch_size,
                    "offset": album_offset,
                    **list_auth,
                }
                list_resp = await client.get(
                    f"{base}/rest/getAlbumList2?{urlencode(list_params)}",
                    headers={"Accept": "application/json"},
                )
                if list_resp.status_code != 200:
                    raise RuntimeError(f"Subsonic getAlbumList2 returned HTTP {list_resp.status_code}")

                list_json = list_resp.json()
                sub_resp = list_json.get("subsonic-response") if isinstance(list_json, dict) else None
                if not isinstance(sub_resp, dict) or str(sub_resp.get("status") or "").lower() != "ok":
                    raise RuntimeError("Subsonic getAlbumList2 returned non-ok status")

                album_list2 = sub_resp.get("albumList2")
                albums = album_list2.get("album") if isinstance(album_list2, dict) else None
                if not isinstance(albums, list) or not albums:
                    break

                for album in albums:
                    if len(results) >= limit_cap:
                        break
                    if not isinstance(album, dict):
                        continue
                    album_id = str(album.get("id") or "").strip()
                    if not album_id:
                        continue
                    album_name = str(album.get("name") or album.get("title") or "").strip()
                    album_artist = str(album.get("artist") or "").strip()
                    album_cover = str(album.get("coverArt") or "").strip()

                    alb_auth = self._build_subsonic_auth_params(username, password)
                    alb_resp = await client.get(
                        f"{base}/rest/getAlbum?{urlencode({'id': album_id, **alb_auth})}",
                        headers={"Accept": "application/json"},
                    )
                    if alb_resp.status_code != 200:
                        continue
                    alb_json = alb_resp.json()
                    alb_sub = alb_json.get("subsonic-response") if isinstance(alb_json, dict) else None
                    alb_obj = alb_sub.get("album") if isinstance(alb_sub, dict) else None
                    songs = alb_obj.get("song") if isinstance(alb_obj, dict) else None
                    if not isinstance(songs, list):
                        continue

                    for song in songs:
                        if len(results) >= limit_cap:
                            break
                        if not isinstance(song, dict):
                            continue
                        song_id = str(song.get("id") or "").strip()
                        if not song_id:
                            continue

                        stream_auth = self._build_subsonic_auth_params(username, password)
                        stream_url = f"{base}/rest/stream?{urlencode({'id': song_id, **stream_auth})}"

                        cover_id = str(song.get("coverArt") or album_cover).strip()
                        thumb_url = ""
                        if cover_id:
                            cover_auth = self._build_subsonic_auth_params(username, password)
                            thumb_url = f"{base}/rest/getCoverArt?{urlencode({'id': cover_id, 'size': 512, **cover_auth})}"

                        song_title = str(song.get("title") or song_id).strip()
                        song_artist = str(song.get("artist") or album_artist).strip()
                        song_album = str(song.get("album") or album_name).strip()
                        dur_raw = song.get("duration")
                        dur_seconds = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw > 0 else 0.0
                        sub_parts = [p for p in (song_artist[:60], song_album[:60], _format_duration_minutes(dur_seconds)) if p]

                        results.append(
                            ServerListEntrySource(
                                url=stream_url,
                                title=song_title[:160],
                                subtitle=" · ".join(sub_parts)[:160],
                                duration=max(0.0, dur_seconds),
                                mediaType="audio",
                                preferredBackend=source.preferredBackend,
                                thumbnailUrl=thumb_url[:2048],
                                hasSubtitles=False,
                            )
                        )

                album_offset += len(albums)
                if len(albums) < album_batch_size:
                    break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    @staticmethod
    def _strip_api_key(url: str) -> str:
        raw = (url or "").strip()
        if not raw:
            return ""
        try:
            parts = urlsplit(raw)
        except ValueError:
            return raw
        if not parts.query:
            return raw
        params = parse_qsl(parts.query, keep_blank_values=True)
        lower_keys = {k.lower() for k, _ in params}
        is_subsonic_rest = "/rest/" in (parts.path or "").lower() and (
            "u" in lower_keys and ("t" in lower_keys or "p" in lower_keys)
        )
        redact_keys = _REDACTED_QUERY_KEYS | (_SUBSONIC_AUTH_KEYS if is_subsonic_rest else frozenset())
        if not any(k.lower() in redact_keys for k, _ in params):
            return raw
        kept = [(k, v) for k, v in params if k.lower() not in redact_keys]
        new_query = urlencode(kept, doseq=True)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))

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
