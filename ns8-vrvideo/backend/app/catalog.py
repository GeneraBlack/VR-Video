from __future__ import annotations

import asyncio
import hashlib
import logging

from . import MAX_SLOTS
from .models import (
    CatalogItem,
    CatalogPayload,
    CatalogPlaylist,
    MediaType,
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ResolvedSlotTarget,
    ServerSettings,
    utc_now_iso,
)
from .resolver import (
    MAX_CHAPTERS_PER_TRACK,
    MAX_SKIP_SEGMENTS_PER_TRACK,
    MediaResolver,
    extract_youtube_video_id,
    infer_media_type_hint,
)
from .store import StateStore

logger = logging.getLogger(__name__)


def _source_id_for_url(url: str) -> str:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return f"src:{digest}"


class CatalogManager:
    """Expands configured playlists and maintains persistent monotonic revisions
    and stable slot assignments (0..255) across refreshes and restarts."""

    def __init__(self, store: StateStore, resolver: MediaResolver) -> None:
        self.store = store
        self.resolver = resolver
        self._lock = asyncio.Lock()
        self._revision: int = self.store.load_catalog_revision()
        self._catalog: CatalogPayload = CatalogPayload(
            revision=self._revision,
            updatedAt=utc_now_iso(),
            playlists=[],
        )
        self._slots: dict[int, ResolvedSlotTarget] = {}
        self._last_expanded_by_id: dict[str, list[PlaylistEntrySource]] = {}

    @property
    def catalog(self) -> CatalogPayload:
        return self._catalog

    def get_slot(self, slot: int) -> ResolvedSlotTarget | None:
        return self._slots.get(slot)

    @property
    def slot_count(self) -> int:
        return len(self._slots)

    async def rebuild(self, settings: ServerSettings, sources: list[PlaylistSourceConfig]) -> CatalogPayload:
        """Rebuild catalog and slot assignments while preserving existing URL -> slot mappings.

        If a remote playlist fails transiently, retains the last known good entries for that
        playlist so active worlds and slot mappings are never wiped.
        """
        async with self._lock:
            previous_map = self.store.load_slot_assignments()
            expanded_groups: list[tuple[PlaylistSourceConfig, list[PlaylistEntrySource]]] = []

            for source in sources:
                entries: list[PlaylistEntrySource] = list(source.entries)
                if source.sourceUrl:
                    try:
                        fetched = await self.resolver.expand_playlist(
                            source.sourceUrl,
                            settings,
                            max_items=source.maxItems,
                        )
                        entries.extend(fetched)
                        self._last_expanded_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to expand playlist %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_expanded_by_id.get(source.id, []))
                expanded_groups.append((source, entries[: source.maxItems]))

            ordered_urls: list[str] = []
            seen_urls: set[str] = set()
            for _, entries in expanded_groups:
                for entry in entries:
                    url = entry.url.strip()
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        ordered_urls.append(url)

            url_to_slot: dict[str, int] = {}
            used_slots: set[int] = set()
            for url in ordered_urls:
                prev_slot = previous_map.get(url)
                if prev_slot is not None and 0 <= prev_slot < MAX_SLOTS and prev_slot not in used_slots:
                    url_to_slot[url] = prev_slot
                    used_slots.add(prev_slot)

            next_free = 0
            for url in ordered_urls:
                if url in url_to_slot:
                    continue
                while next_free in used_slots and next_free < MAX_SLOTS:
                    next_free += 1
                if next_free >= MAX_SLOTS:
                    logger.warning("Reached maximum %d VRChat VRCUrl slots; truncating extra tracks.", MAX_SLOTS)
                    break
                url_to_slot[url] = next_free
                used_slots.add(next_free)
                next_free += 1

            new_slots: dict[int, ResolvedSlotTarget] = {}
            playlists_out: list[CatalogPlaylist] = []

            for source, entries in expanded_groups:
                items_out: list[CatalogItem] = []
                for entry in entries:
                    url = entry.url.strip()
                    slot = url_to_slot.get(url)
                    if slot is None:
                        continue
                    media_type = self._resolve_media_type(source, entry, settings)
                    preferred = entry.preferredBackend if entry.preferredBackend != "auto" else source.preferredBackend
                    if media_type == "live" and preferred == "auto":
                        preferred = "avpro"
                    title = (entry.title or url).strip()[:160]
                    artist = entry.artist.strip()[:120]
                    source_id = _source_id_for_url(url)

                    thumb_url = (entry.thumbnailUrl or "").strip()[:2048]
                    yt_vid = extract_youtube_video_id(url)
                    if not thumb_url and yt_vid:
                        thumb_url = f"https://i.ytimg.com/vi/{yt_vid}/hqdefault.jpg"
                    has_subs = bool(entry.hasSubtitles) or (
                        settings.enableSubtitles and yt_vid is not None
                    )
                    chapters = list(entry.chapters[:MAX_CHAPTERS_PER_TRACK])
                    skip_segs = list(entry.skipSegments[:MAX_SKIP_SEGMENTS_PER_TRACK])
                    if not skip_segs and settings.enableSponsorBlock and yt_vid:
                        skip_segs = await self.resolver.fetch_sponsorblock_segments(yt_vid)

                    items_out.append(
                        CatalogItem(
                            slot=slot,
                            title=title,
                            artist=artist,
                            duration=max(0.0, float(entry.duration or 0.0)),
                            mediaType=media_type,
                            preferredBackend=preferred,
                            sourceId=source_id,
                            sourceUrl=url[:2048],
                            hasThumbnail=bool(thumb_url),
                            hasSubtitles=has_subs,
                            chapters=chapters,
                            skipSegments=skip_segs,
                        )
                    )
                    if slot not in new_slots:
                        new_slots[slot] = ResolvedSlotTarget(
                            slot=slot,
                            sourceUrl=url,
                            title=title,
                            artist=artist,
                            duration=max(0.0, float(entry.duration or 0.0)),
                            mediaType=media_type,
                            preferredBackend=preferred,
                            sourceId=source_id,
                            thumbnailUrl=thumb_url,
                            hasSubtitles=has_subs,
                        )
                playlists_out.append(
                    CatalogPlaylist(
                        id=source.id,
                        title=source.title,
                        kind=source.kind,
                        items=items_out,
                    )
                )

            self._slots = new_slots
            self._revision += 1
            self._catalog = CatalogPayload(
                revision=self._revision,
                updatedAt=utc_now_iso(),
                playlists=playlists_out,
            )
            self.store.save_slot_assignments(url_to_slot)
            self.store.save_catalog_revision(self._revision)
            return self._catalog

    @staticmethod
    def _resolve_media_type(
        source: PlaylistSourceConfig,
        entry: PlaylistEntrySource,
        settings: ServerSettings,
    ) -> MediaType:
        if source.mediaTypeOverride is not None:
            return source.mediaTypeOverride
        if entry.mediaType is not None:
            return entry.mediaType
        if source.kind == "radio":
            return "audio"
        if source.kind == "live":
            return "live"
        return infer_media_type_hint(entry.url, settings.defaults.audioExtensions)
