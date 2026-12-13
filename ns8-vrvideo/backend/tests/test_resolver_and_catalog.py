import asyncio
import json
import time
from pathlib import Path
from unittest.mock import patch

import pytest
import yt_dlp

from app.catalog import CatalogManager
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import (
    ExtractionError,
    MediaResolver,
    ResolvedStream,
    detect_media_type_from_url,
    select_format_expression,
    ytdlp_js_runtime_args,
)
from app.search import LiveSearchService
from app.store import StateStore
from app.subtitles import SubtitleManager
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


def _strip_ytdlp_prefix(cmd: tuple[str, ...]) -> list[str]:
    args = list(cmd)
    if len(args) >= 3 and args[1] == "-m" and args[2] == "yt_dlp":
        return args[3:]
    return args[1:]


class _FakeSubprocess:
    def __init__(self, *, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b"") -> None:
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self):
        return self._stdout, self._stderr

    def kill(self) -> None:
        pass

    async def wait(self) -> int:
        return self.returncode


def test_ytdlp_js_runtime_args_passed_and_parseable_by_ytdlp(tmp_path: Path) -> None:
    expected = ytdlp_js_runtime_args()
    assert expected == ["--js-runtimes", "deno", "--js-runtimes", "node", "--remote-components", "ejs:github"]

    parsed_base = yt_dlp.parse_options(expected)
    assert "deno" in (parsed_base.ydl_opts.get("js_runtimes") or {})
    assert "node" in (parsed_base.ydl_opts.get("js_runtimes") or {})
    assert "ejs:github" in (parsed_base.ydl_opts.get("remote_components") or [])

    captured_args: list[list[str]] = []

    async def fake_spawn(*cmd, **kwargs):
        cli_args = _strip_ytdlp_prefix(cmd)
        captured_args.append(cli_args)
        # Every yt-dlp invocation must parse cleanly (guards against invalid flags such as --proto)
        parsed = yt_dlp.parse_options(cli_args)
        assert "deno" in (parsed.ydl_opts.get("js_runtimes") or {})
        assert "node" in (parsed.ydl_opts.get("js_runtimes") or {})
        assert "ejs:github" in (parsed.ydl_opts.get("remote_components") or [])
        assert "--proto" not in cli_args

        if "--write-subs" in cli_args:
            o_idx = cli_args.index("-o")
            out_dir = Path(cli_args[o_idx + 1]).parent
            (out_dir / "sub.en.vtt").write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHi\n", encoding="utf-8")
            return _FakeSubprocess(returncode=0)
        if "--flat-playlist" in cli_args:
            payload = {"entries": [{"id": "aqz-KE-bpKQ", "url": "aqz-KE-bpKQ", "title": "BBB", "duration": 634}]}
            return _FakeSubprocess(returncode=0, stdout=json.dumps(payload).encode("utf-8"))
        payload = {
            "url": "https://cdn.example.com/stream.mp4",
            "title": "Big Buck Bunny",
            "ext": "mp4",
            "vcodec": "avc1.42001E",
            "acodec": "mp4a.40.2",
            "is_live": False,
        }
        return _FakeSubprocess(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
        search = LiveSearchService(updater, dns_resolver=lambda _: ["93.184.216.34"])
        subs = SubtitleManager(updater, dns_resolver=lambda _: ["93.184.216.34"])
        settings = ServerSettings(enableSponsorBlock=False)

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            stream = await resolver.resolve_stream("https://www.youtube.com/watch?v=aqz-KE-bpKQ", "pc", settings)
            assert stream.stream_url == "https://cdn.example.com/stream.mp4"

            entries = await resolver.expand_playlist("https://www.youtube.com/playlist?list=PLtest", settings)
            assert len(entries) == 1

            sr = await search.search("big buck bunny", source="youtube", settings=settings)
            assert sr.count == 1

            sub_payload = await subs.get_subtitles_for_url(
                "https://www.youtube.com/watch?v=aqz-KE-bpKQ", preferred_lang="en", settings=settings
            )
            assert len(sub_payload["cues"]) == 1

    asyncio.run(_run())
    assert len(captured_args) == 4


def test_fallback_selects_best_muxed_h264_https_when_primary_format_unavailable(tmp_path: Path) -> None:
    captured_args: list[list[str]] = []

    async def fake_spawn(*cmd, **kwargs):
        cli_args = _strip_ytdlp_prefix(cmd)
        captured_args.append(cli_args)
        yt_dlp.parse_options(cli_args)
        if "-f" in cli_args:
            return _FakeSubprocess(
                returncode=1,
                stderr=b"ERROR: [youtube] aqz-KE-bpKQ: Requested format is not available. Use --list-formats\n",
            )
        assert "-J" in cli_args
        assert "-f" not in cli_args
        payload = {
            "title": "Big Buck Bunny",
            "is_live": False,
            "formats": [
                {
                    "format_id": "248",
                    "url": "https://cdn.example.com/video_only_1080.webm",
                    "ext": "webm",
                    "height": 1080,
                    "vcodec": "vp9",
                    "acodec": "none",
                },
                {
                    "format_id": "18-http",
                    "url": "http://cdn.example.com/muxed_720_http.mp4",
                    "ext": "mp4",
                    "height": 720,
                    "vcodec": "avc1.64001F",
                    "acodec": "mp4a.40.2",
                },
                {
                    "format_id": "18",
                    "url": "https://cdn.example.com/muxed_360.mp4",
                    "ext": "mp4",
                    "height": 360,
                    "vcodec": "avc1.42001E",
                    "acodec": "mp4a.40.2",
                    "tbr": 500,
                },
                {
                    "format_id": "22",
                    "url": "https://cdn.example.com/muxed_720.mp4",
                    "ext": "mp4",
                    "height": 720,
                    "vcodec": "avc1.64001F",
                    "acodec": "mp4a.40.2",
                    "tbr": 1800,
                },
                {
                    "format_id": "37",
                    "url": "https://cdn.example.com/muxed_1080.mp4",
                    "ext": "mp4",
                    "height": 1080,
                    "vcodec": "avc1.640028",
                    "acodec": "mp4a.40.2",
                    "tbr": 4200,
                },
            ],
        }
        return _FakeSubprocess(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

    async def _run() -> ResolvedStream:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
        settings = ServerSettings(maxVideoHeightMobile=720)
        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            return await resolver.resolve_stream("https://www.youtube.com/watch?v=aqz-KE-bpKQ", "android", settings)

    resolved = asyncio.run(_run())
    assert len(captured_args) == 2
    assert resolved.stream_url == "https://cdn.example.com/muxed_720.mp4"
    assert resolved.media_type == "video"
    assert resolved.content_type == "video/mp4"


def test_fallback_selects_hls_manifest_when_no_muxed_format_available(tmp_path: Path) -> None:
    hls_master = "https://manifest.googlevideo.com/api/manifest/hls_variant/id/test/playlist/index.m3u8"

    async def fake_spawn(*cmd, **kwargs):
        cli_args = _strip_ytdlp_prefix(cmd)
        if "-f" in cli_args:
            return _FakeSubprocess(
                returncode=1,
                stderr=b"ERROR: [youtube] aqz-KE-bpKQ: Requested format is not available\n",
            )
        payload = {
            "title": "HLS Only Video",
            "is_live": False,
            "formats": [
                {
                    "format_id": "234",
                    "url": "https://manifest.googlevideo.com/audio.m3u8",
                    "manifest_url": hls_master,
                    "protocol": "m3u8_native",
                    "ext": "mp4",
                    "vcodec": "none",
                    "acodec": "mp4a.40.2",
                },
                {
                    "format_id": "270",
                    "url": "https://manifest.googlevideo.com/video_1080.m3u8",
                    "manifest_url": hls_master,
                    "protocol": "m3u8_native",
                    "ext": "mp4",
                    "height": 1080,
                    "vcodec": "avc1.640028",
                    "acodec": "none",
                },
            ],
        }
        return _FakeSubprocess(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

    async def _run() -> ResolvedStream:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            return await resolver.resolve_stream("https://www.youtube.com/watch?v=aqz-KE-bpKQ", "pc", ServerSettings())

    resolved = asyncio.run(_run())
    assert resolved.stream_url == hls_master
    assert resolved.media_type == "video"
    assert resolved.content_type == "application/vnd.apple.mpegurl"


def test_fallback_audio_only_and_no_retry_on_non_format_error(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    async def fake_spawn_audio(*cmd, **kwargs):
        cli_args = _strip_ytdlp_prefix(cmd)
        calls.append(cli_args)
        if "-f" in cli_args:
            return _FakeSubprocess(returncode=1, stderr=b"ERROR: Requested format is not available\n")
        payload = {
            "title": "Music Track",
            "is_live": False,
            "formats": [
                {
                    "format_id": "251",
                    "url": "https://cdn.example.com/audio.webm",
                    "ext": "webm",
                    "vcodec": "none",
                    "acodec": "opus",
                    "abr": 160,
                },
                {
                    "format_id": "140",
                    "url": "https://cdn.example.com/audio.m4a",
                    "ext": "m4a",
                    "vcodec": "none",
                    "acodec": "mp4a.40.2",
                    "abr": 128,
                },
            ],
        }
        return _FakeSubprocess(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

    async def fake_spawn_private(*cmd, **kwargs):
        calls.append(_strip_ytdlp_prefix(cmd))
        return _FakeSubprocess(returncode=1, stderr=b"ERROR: [youtube] priv123: Private video. Sign in.\n")

    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
        settings = ServerSettings()

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn_audio):
            audio = await resolver.resolve_stream(
                "https://www.youtube.com/watch?v=music123", "ios", settings, audio_only=True
            )
            assert audio.stream_url == "https://cdn.example.com/audio.m4a"
            assert audio.media_type == "audio"
            assert audio.content_type == "audio/mp4"
        assert len(calls) == 2

        calls.clear()
        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn_private):
            with pytest.raises(ExtractionError) as exc_info:
                await resolver.resolve_stream("https://www.youtube.com/watch?v=priv123", "pc", settings)
            assert "Private video" not in str(exc_info.value)
        # Non-format errors must NOT trigger a redundant -J retry
        assert len(calls) == 1

    asyncio.run(_run())


def test_updater_upgrades_ytdlp_default_with_ejs_deps(tmp_path: Path) -> None:
    seen_cmds: list[tuple[str, ...]] = []

    async def fake_pip(*cmd, **kwargs):
        seen_cmds.append(cmd)
        target_idx = cmd.index("--target")
        release_dir = Path(cmd[target_idx + 1])
        pkg_dir = release_dir / "yt_dlp"
        pkg_dir.mkdir(parents=True, exist_ok=True)
        (pkg_dir / "version.py").write_text("__version__ = '2026.12.99'\n", encoding="utf-8")
        return _FakeSubprocess(returncode=0)

    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        with patch("asyncio.create_subprocess_exec", side_effect=fake_pip):
            res = await updater.update_now()
            assert res.ok is True
            assert res.current_version == "2026.12.99"

    asyncio.run(_run())
    assert len(seen_cmds) == 1
    assert "yt-dlp[default]" in seen_cmds[0]
    assert "--no-deps" not in seen_cmds[0]
