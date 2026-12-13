import asyncio
import time
from pathlib import Path

import pytest

from app.catalog import CatalogManager
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import (
    MediaResolver,
    ResolvedStream,
    detect_media_type_from_url,
    select_format_expression,
)
from app.store import StateStore
from app.updater import YtdlpUpdater


def test_detect_media_type_for_audio_video_and_live() -> None:
    assert detect_media_type_from_url("https://cdn.example.com/track.mp3") == "audio"
    assert detect_media_type_from_url("https://cdn.example.com/track.OGG?token=1") == "audio"
    assert detect_media_type_from_url("https://cdn.example.com/clip.mp4") == "video"
    assert detect_media_type_from_url("https://cdn.example.com/stream.m3u8") == "live"
    assert detect_media_type_from_url("https://www.youtube.com/watch?v=abc") is None


def test_platform_format_selectors_enforce_https_h264_on_mobile() -> None:
    android_fmt = select_format_expression("android", audio_only=False, max_height_mobile=720)
    ios_fmt = select_format_expression("ios", audio_only=False, max_height_mobile=720)
    audio_fmt = select_format_expression("android", audio_only=True)

    # yt-dlp HLS reports protocol=m3u8/m3u8_native, so never combine protocol^=https with protocol*=m3u8
    assert "[protocol^=https][protocol*=m3u8]" not in android_fmt
    assert "[protocol^=https][protocol*=m3u8]" not in ios_fmt
    assert "[protocol*=m3u8][url^=https]" in android_fmt
    assert "[protocol*=m3u8][url^=https]" in ios_fmt
    assert "vcodec^=avc1" in android_fmt
    assert "height<=720" in android_fmt
    assert "bestaudio[url^=https]" in audio_fmt


def test_catalog_revision_persists_across_restarts_and_survives_transient_errors(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")

    class FlakyResolver(MediaResolver):
        def __init__(self) -> None:
            super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
            self.should_fail = False

        async def expand_playlist(self, playlist_url, settings, *, max_items=50):
            if self.should_fail:
                raise RuntimeError("transient youtube outage")
            return [
                PlaylistEntrySource(url="https://cdn.example.com/keep.mp3", title="Keep Track"),
            ]

    resolver = FlakyResolver()
    settings = ServerSettings()
    sources = [PlaylistSourceConfig(id="yt", title="YT", kind="playlist", sourceUrl="https://www.youtube.com/playlist?list=PL1")]

    mgr1 = CatalogManager(store, resolver)
    cat1 = asyncio.run(mgr1.rebuild(settings, sources))
    assert cat1.revision == 1
    original_slot = cat1.playlists[0].items[0].slot

    # Transient upstream failure must preserve existing entries and slot stability
    resolver.should_fail = True
    cat2 = asyncio.run(mgr1.rebuild(settings, sources))
    assert cat2.revision == 2
    assert len(cat2.playlists[0].items) == 1
    assert cat2.playlists[0].items[0].slot == original_slot

    # Simulated container restart: new CatalogManager must continue monotonically from persisted revision
    mgr2 = CatalogManager(store, resolver)
    resolver.should_fail = False
    cat3 = asyncio.run(mgr2.rebuild(settings, sources))
    assert cat3.revision == 3
    assert cat3.playlists[0].items[0].slot == original_slot


def test_store_reads_utf8_bom_encoded_json_files(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state")
    store.ensure_dir()
    store.settings_path.write_text('{"notice": "BOM Safe"}', encoding="utf-8-sig")
    store.playlists_path.write_text(
        '{"playlists": [{"id": "bom-mix", "title": "BOM Mix", "kind": "playlist", "entries": []}]}',
        encoding="utf-8-sig",
    )
    assert store.load_settings().notice == "BOM Safe"
    loaded = store.load_playlist_sources()
    assert len(loaded) == 1
    assert loaded[0].id == "bom-mix"


def test_singleflight_deduplicates_concurrent_extractions(tmp_path: Path) -> None:
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    call_count = 0

    class CountingResolver(MediaResolver):
        async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.05)
            return ResolvedStream(
                stream_url="https://cdn.example.com/resolved.mp4",
                media_type="audio" if audio_only else "video",
                content_type="video/mp4",
                is_live=False,
                title="Resolved",
                expires_at=time.monotonic() + 600,
                http_headers={},
            )

    resolver = CountingResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    settings = ServerSettings()

    async def run() -> list[ResolvedStream]:
        return await asyncio.gather(
            *[
                resolver.resolve_stream("https://www.youtube.com/watch?v=same123", "pc", settings)
                for _ in range(10)
            ]
        )

    results = asyncio.run(run())
    assert len(results) == 10
    assert all(r.stream_url == "https://cdn.example.com/resolved.mp4" for r in results)
    assert call_count == 1


def test_catalog_preserves_existing_slots_across_refresh(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    manager = CatalogManager(store, resolver)
    settings = ServerSettings()

    initial_sources = [
        PlaylistSourceConfig(
            id="mix",
            title="Mix",
            kind="playlist",
            entries=[
                PlaylistEntrySource(url="https://cdn.example.com/a.mp3", title="Song A"),
                PlaylistEntrySource(url="https://cdn.example.com/b.mp4", title="Video B"),
            ],
        )
    ]
    cat1 = asyncio.run(manager.rebuild(settings, initial_sources))
    slot_a = cat1.playlists[0].items[0].slot
    slot_b = cat1.playlists[0].items[1].slot
    assert cat1.playlists[0].items[0].mediaType == "audio"
    assert cat1.playlists[0].items[1].mediaType == "video"

    # Reorder and insert a new song at index 0; Song A and Video B MUST keep their original slots
    updated_sources = [
        PlaylistSourceConfig(
            id="mix",
            title="Mix",
            kind="playlist",
            entries=[
                PlaylistEntrySource(url="https://cdn.example.com/new.mp3", title="New Song"),
                PlaylistEntrySource(url="https://cdn.example.com/b.mp4", title="Video B"),
                PlaylistEntrySource(url="https://cdn.example.com/a.mp3", title="Song A"),
            ],
        )
    ]
    cat2 = asyncio.run(manager.rebuild(settings, updated_sources))
    items_by_title = {item.title: item.slot for item in cat2.playlists[0].items}
    assert items_by_title["Song A"] == slot_a
    assert items_by_title["Video B"] == slot_b
    assert items_by_title["New Song"] not in (slot_a, slot_b)
    assert cat2.revision == cat1.revision + 1
