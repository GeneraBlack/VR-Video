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

    assert "protocol^=https" in android_fmt
    assert "vcodec^=avc1" in android_fmt
    assert "height<=720" in android_fmt
    assert "protocol^=https" in ios_fmt
    assert "bestaudio[protocol^=https]" in audio_fmt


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
