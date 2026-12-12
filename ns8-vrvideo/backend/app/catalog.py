from __future__ import annotations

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
from .resolver import MediaResolver, detect_media_type_from_url
from .store import StateStore

logger = logging.getLogger(__name__)


def _source_id_for_url(url: str) -> str:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return f"src:{digest}"


class CatalogManager:
    """Expands configured playlists and maintains stable slot assignments (0..255)."""

    def __init__(self, store: StateStore, resolver: MediaResolver) -> None:
        self.store = store
        self.resolver = resolver
        self._revision: int = 0
        self._catalog: CatalogPayload = CatalogPayload(revision=0, updatedAt=utc_now_iso(), playlists=[])
        self._slots: dict[int, ResolvedSlotTarget] = {}

    @property
    def catalog(self) -> CatalogPayload:
        return self._catalog

    def get_slot(self, slot: int) -> ResolvedSlotTarget | None:
        return self._slots.get(slot)

    @property
    def slot_count(self) -> int:
        return len(self._slots)

    async def rebuild(self, settings: ServerSettings, sources: list[PlaylistSourceConfig]) -> CatalogPayload:
        """Rebuild catalog and slot assignments while preserving existing URL -> slot mappings."""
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
                except Exception as exc:
                    logger.warning("Failed to expand playlist %s (%s): %s", source.id, source.sourceUrl, exc)
            expanded_groups.append((source, entries[: source.maxItems]))

        # Collect unique URLs in declaration order
        ordered_urls: list[str] = []
        seen_urls: set[str] = set()
        for _, entries in expanded_groups:
            for entry in entries:
                url = entry.url.strip()
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    ordered_urls.append(url)

        # Preserve existing slot indices for URLs still present in the catalog
        url_to_slot: dict[str, int] = {}
        used_slots: set[int] = set()
        for url in ordered_urls:
            prev_slot = previous_map.get(url)
            if prev_slot is not None and 0 <= prev_slot < MAX_SLOTS and prev_slot not in used_slots:
                url_to_slot[url] = prev_slot
                used_slots.add(prev_slot)

        # Allocate remaining URLs to lowest available free slots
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

        # Build public CatalogPayload + internal slot table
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
                title = (entry.title or url).strip()[:160]
                artist = entry.artist.strip()[:120]
                source_id = _source_id_for_url(url)

                items_out.append(
                    CatalogItem(
                        slot=slot,
                        title=title,
                        artist=artist,
                        duration=max(0.0, float(entry.duration or 0.0)),
                        mediaType=media_type,
                        preferredBackend=preferred,
                        sourceId=source_id,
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
        detected = detect_media_type_from_url(entry.url, settings.defaults.audioExtensions)
        return detected or "video"
