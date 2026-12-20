from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from app.analytics import ALLOWED_SOURCES, AnalyticsTracker, classify_media_source
from app.catalog_validator import (
    _PRIVATE_SERVER_KINDS,
    CatalogSourceValidator,
    SourceValidationRecord,
    ValidationTarget,
    canonicalize_validation_url,
    compute_validation_key,
)
from app.models import (
    DEFAULT_AUDIO_EXTENSIONS,
    DEFAULT_SUBTITLE_EXTENSIONS,
    ResolvedServerListTarget,
    ServerListEntrySource,
    ServerListItem,
    ServerListSourceConfig,
    ServerSettings,
)
from app.playlist_parsers import (
    MAX_PLAYLIST_BYTES,
    detect_playlist_format,
    parse_asx_entries,
    parse_pls_entries,
    parse_xspf_entries,
    safe_parse_xml,
)
from app.resolver import (
    EXTENDED_VIDEO_EXTENSIONS,
    MediaResolver,
    _is_known_ytdlp_host,
    _should_peek_http,
    detect_media_type_from_url,
    extract_webstream_from_html,
    infer_media_type_hint,
    is_dash_url,
    is_live_protocol_url,
    is_mms_url,
    is_playlist_wrapper_url,
    is_srt_url,
    is_udp_rtp_url,
)
from app.security import LIVE_STREAM_SCHEMES, UnsafeUrlError, validate_external_url
from app.store import StateStore
from app.subtitles import MAX_RAW_SUBTITLE_BYTES, SubtitleError, SubtitleManager
from app.transcoder import (
    INCOMPATIBLE_AUDIO_CODECS,
    INCOMPATIBLE_CONTAINERS,
    SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST,
    MediaProbeResult,
    TranscodeManager,
    is_mobile_compatible_probe,
)
from app.updater import YtdlpUpdater


def test_security_live_stream_schemes_and_ssrf_guards() -> None:
    assert LIVE_STREAM_SCHEMES == (
        "rtsp",
        "rtsps",
        "rtmp",
        "rtmps",
        "srt",
        "udp",
        "rtp",
        "mms",
        "mmsh",
    )

    public_dns = lambda _host: ["93.184.216.34"]
    for url in (
        "srt://ingest.example.com:9000?streamid=live",
        "udp://relay.example.com:5000",
        "rtp://relay.example.com:5004",
        "mms://radio.example.com/stream",
        "mmsh://radio.example.com/stream",
    ):
        assert validate_external_url(url, allow_live_schemes=True, dns_resolver=public_dns) == url
        with pytest.raises(UnsafeUrlError):
            validate_external_url(url, allow_live_schemes=False, dns_resolver=public_dns)
        with pytest.raises(UnsafeUrlError):
            validate_external_url(url, allow_live_schemes=True, require_https=True, dns_resolver=public_dns)

    for bad_url in (
        "srt://127.0.0.1:9000",
        "udp://224.0.0.1:5000",
        "rtp://239.255.0.1:5004",
        "mms://192.168.1.10/live",
        "mmsh://169.254.169.254/live",
        "srt://100.64.0.1:9000",
        "srt://user:secret@stream.example.com:9000",
        "rtp://box.local:5004",
        "udp://[::1]:5000",
        "rtp://[ff02::1]:5004",
    ):
        with pytest.raises(UnsafeUrlError):
            validate_external_url(bad_url, allow_live_schemes=True, dns_resolver=public_dns)


def test_models_extensions_subtitle_fields_and_server_list_kinds() -> None:
    for ext in (".mp3", ".ogg", ".wav", ".flac", ".aac", ".m4a", ".opus", ".wma", ".alac", ".aiff", ".aif", ".mka"):
        assert ext in DEFAULT_AUDIO_EXTENSIONS
    assert DEFAULT_SUBTITLE_EXTENSIONS == (".vtt", ".srt", ".ass", ".ssa")

    entry = ServerListEntrySource(url="https://cdn.example.com/video.mkv")
    assert entry.subtitleUrl == ""
    assert entry.hasSubtitles is False

    item = ServerListItem(slot=0, listId="demo", title="Demo", subtitleUrl="https://cdn.example.com/demo.vtt", hasSubtitles=True)
    assert item.subtitleUrl == "https://cdn.example.com/demo.vtt"
    assert item.hasSubtitles is True

    target = ResolvedServerListTarget(slot=0, listId="demo", sourceUrl="https://cdn.example.com/v.mp4", title="Demo")
    assert target.subtitleUrl == ""
    assert target.hasSubtitles is False

    for kind in ("rss_feed", "archive_org", "http_index", "peertube", "funkwhale", "xtream"):
        cfg = ServerListSourceConfig(id="test-list", title="Test", kind=kind)
        assert cfg.kind == kind


def test_playlist_parsers_formats_xxe_and_limits() -> None:
    assert detect_playlist_format("https://radio.example.com/listen.pls?q=1") == "pls"
    assert detect_playlist_format("audio/x-scpls; charset=utf-8") == "pls"
    assert detect_playlist_format("https://cdn.example.com/list.xspf") == "xspf"
    assert detect_playlist_format("application/xspf+xml") == "xspf"
    assert detect_playlist_format("https://cdn.example.com/live.asx") == "asx"
    assert detect_playlist_format("video/x-ms-asf") == "asx"
    assert detect_playlist_format("application/xml", '<playlist version="1" xmlns="http://xspf.org/ns/0/"><trackList/></playlist>') == "xspf"
    assert detect_playlist_format("text/plain", "[playlist]\nFile1=https://stream.example.com/live\n") == "pls"
    assert detect_playlist_format("text/xml", "<asx version='3.0'></asx>") == "asx"
    assert detect_playlist_format("text/plain", "#EXTM3U\n#EXTINF:-1,Stream\nhttps://a.example/s.mp3\n") == "m3u"
    assert detect_playlist_format("text/plain", "not a playlist") == "unknown"

    with pytest.raises(ValueError, match="DOCTYPE"):
        safe_parse_xml('<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><asx/>')
    with pytest.raises(ValueError, match="DOCTYPE|ENTITY"):
        safe_parse_xml("<!doctype html><html></html>")
    with pytest.raises(ValueError, match="ENTITY"):
        safe_parse_xml("<!entity foo 'bar'><playlist/>")
    with pytest.raises(ValueError, match="limit"):
        safe_parse_xml("<asx>" + ("a" * (MAX_PLAYLIST_BYTES + 16)) + "</asx>")

    pls_text = """
    [playlist]
    File10=https://radio.example.com/ten.mp3
    Title10=Station Ten
    Length10=300
    File1=https://radio.example.com/one
    Title1=Station One
    Length1=-1
    File2=http://127.0.0.1/blocked.mp3
    Title2=Blocked Loopback
    File3=srt://stream.example.com:9000
    Title3=SRT Live
    NumberOfEntries=4
    Version=2
    """
    pls_entries = parse_pls_entries(pls_text)
    assert [e.url for e in pls_entries] == [
        "https://radio.example.com/one",
        "srt://stream.example.com:9000",
        "https://radio.example.com/ten.mp3",
    ]
    assert pls_entries[0].title == "Station One"
    assert pls_entries[0].duration == 0.0
    assert pls_entries[0].mediaType == "live"
    assert pls_entries[2].duration == 300.0
    assert pls_entries[2].mediaType == "audio"

    xspf_text = """<?xml version="1.0" encoding="UTF-8"?>
    <playlist version="1" xmlns="http://xspf.org/ns/0/">
      <trackList>
        <track>
          <location>http://192.168.1.5/private.mp4</location>
          <location>https://cdn.example.com/movie.mkv</location>
          <title>Blender Movie</title>
          <creator>Blender Studio</creator>
          <image>https://cdn.example.com/thumb.jpg</image>
          <duration>125500</duration>
        </track>
        <track>
          <location>https://cdn.example.com/track.wma</location>
          <title>Audio Track</title>
          <image>http://10.0.0.1/internal.png</image>
        </track>
      </trackList>
    </playlist>
    """
    xspf_entries = parse_xspf_entries(xspf_text)
    assert len(xspf_entries) == 2
    assert xspf_entries[0].url == "https://cdn.example.com/movie.mkv"
    assert xspf_entries[0].title == "Blender Movie"
    assert xspf_entries[0].subtitle == "Blender Studio"
    assert xspf_entries[0].duration == 125.5
    assert xspf_entries[0].mediaType == "video"
    assert xspf_entries[0].thumbnailUrl == "https://cdn.example.com/thumb.jpg"
    assert xspf_entries[1].mediaType == "audio"
    assert xspf_entries[1].thumbnailUrl == ""

    asx_text = """
    <ASX version="3.0">
      <ENTRY>
        <TITLE>MMS Radio</TITLE>
        <AUTHOR>NetFM</AUTHOR>
        <DURATION VALUE="00:02:30.5" />
        <REF HREF="http://127.0.0.1/bad" />
        <REF HREF="mmsh://radio.example.com/live" />
      </ENTRY>
    </ASX>
    """
    asx_entries = parse_asx_entries(asx_text)
    assert len(asx_entries) == 1
    assert asx_entries[0].url == "mmsh://radio.example.com/live"
    assert asx_entries[0].title == "MMS Radio"
    assert asx_entries[0].subtitle == "NetFM"
    assert asx_entries[0].duration == 150.5
    assert asx_entries[0].mediaType == "live"


def test_resolver_protocols_extensions_dash_and_html_extraction(tmp_path: Path) -> None:
    for ext in (".mp4", ".m4v", ".webm", ".mkv", ".mov", ".avi", ".flv", ".wmv", ".ogv", ".3gp", ".m3u8", ".mpd"):
        assert ext in EXTENDED_VIDEO_EXTENSIONS

    assert is_srt_url("srt://stream.example.com:9000")
    assert is_udp_rtp_url("udp://stream.example.com:5000")
    assert is_udp_rtp_url("rtp://stream.example.com:5004")
    assert is_mms_url("mms://radio.example.com/live")
    assert is_mms_url("mmsh://radio.example.com/live")
    assert is_dash_url("https://cdn.example.com/dash/stream.mpd?token=abc")
    assert is_dash_url("https://cdn.example.com/video.ism/Manifest(format=mpd-time-csf)")
    assert is_playlist_wrapper_url("https://radio.example.com/stream.pls")
    assert is_playlist_wrapper_url("https://radio.example.com/stream.xspf")
    assert is_playlist_wrapper_url("https://radio.example.com/stream.asx")

    for live_u in (
        "rtsp://cam.example.com/1",
        "rtmp://ingest.example.com/live",
        "srt://srt.example.com:9000",
        "udp://udp.example.com:5000",
        "rtp://rtp.example.com:5004",
        "mms://mms.example.com/stream",
        "mmsh://mmsh.example.com/stream",
    ):
        assert is_live_protocol_url(live_u)
        assert detect_media_type_from_url(live_u) == "live"

    assert detect_media_type_from_url("https://cdn.example.com/live.mpd") == "live"
    for v_ext in (".mkv", ".mov", ".avi", ".flv", ".wmv", ".ogv", ".3gp"):
        assert detect_media_type_from_url(f"https://cdn.example.com/movie{v_ext}") == "video"
    for a_ext in (".wma", ".alac", ".aiff", ".aif", ".mka"):
        assert detect_media_type_from_url(f"https://cdn.example.com/song{a_ext}") == "audio"

    # Skip-peek platform domains vs direct archive.org downloads
    assert _should_peek_http("https://artist.bandcamp.com/track/demo") is False
    assert _should_peek_http("https://www.mixcloud.com/dj/set/") is False
    assert _should_peek_http("https://rumble.com/v12345-test.html") is False
    assert _should_peek_http("https://odysee.com/@user:1/video:2") is False
    assert _should_peek_http("https://www.dailymotion.com/video/x8abcde") is False
    assert _is_known_ytdlp_host("https://archive.org/details/feature_films") is True
    assert _is_known_ytdlp_host("https://archive.org/download/feature_films/movie.mp4") is False
    assert _should_peek_http("https://archive.org/details/feature_films") is False
    assert _should_peek_http("https://archive.org/download/feature_films/movie.mp4") is False
    assert infer_media_type_hint("https://artist.bandcamp.com/track/demo") == "audio"
    assert infer_media_type_hint("https://www.mixcloud.com/dj/set/") == "audio"

    # HTML extraction supports .mpd, .mkv, .wma, .mka, srt://
    html_dash = '<html><head><title>DASH Demo</title></head><body><script>var manifestUrl = "https://cdn.example.com/vod/manifest.mpd";</script></body></html>'
    ext_dash = extract_webstream_from_html(html_dash, "https://player.example.com/watch")
    assert ext_dash is not None
    assert ext_dash.stream_url == "https://cdn.example.com/vod/manifest.mpd"
    assert ext_dash.content_type == "application/dash+xml"
    assert ext_dash.is_live is True

    html_mkv = '<html><body><video src="/media/clip.mkv"></video></body></html>'
    ext_mkv = extract_webstream_from_html(html_mkv, "https://files.example.com/view")
    assert ext_mkv is not None
    assert ext_mkv.stream_url == "https://files.example.com/media/clip.mkv"
    assert ext_mkv.content_type == "video/x-matroska"
    assert ext_mkv.media_type == "video"

    html_srt = '<html><body><script>const stream = "srt://ingest.example.com:9000";</script></body></html>'
    ext_srt = extract_webstream_from_html(html_srt, "https://live.example.com/")
    assert ext_srt is not None
    assert ext_srt.stream_url == "srt://ingest.example.com:9000"
    assert ext_srt.content_type == "application/x-srt"
    assert ext_srt.is_live is True


def test_resolver_dash_peek_and_playlist_wrapper_resolution(tmp_path: Path) -> None:
    async def _run() -> None:
        pls_body = "[playlist]\nFile1=https://stream.example.com/live.mp3\nTitle1=Chill Radio\nLength1=-1\n"
        xspf_body = '<playlist version="1" xmlns="http://xspf.org/ns/0/"><trackList><track><location>https://stream.example.com/live</location><title>Icecast Mount</title></track></trackList></playlist>'
        asx_body = '<asx version="3.0"><entry><title>ASX Stream</title><ref href="https://cdn.example.com/video.mkv"/></entry></asx>'

        def handler(request: httpx.Request) -> httpx.Response:
            p = request.url.path
            if p == "/dash-endpoint":
                return httpx.Response(200, headers={"content-type": "application/dash+xml"}, content=b"<MPD/>")
            if p == "/mkv-endpoint":
                return httpx.Response(200, headers={"content-type": "video/x-matroska"}, content=b"")
            if p == "/radio.pls":
                return httpx.Response(200, headers={"content-type": "audio/x-scpls"}, text=pls_body)
            if p == "/radio.xspf":
                return httpx.Response(200, headers={"content-type": "application/xspf+xml"}, text=xspf_body)
            if p == "/movie.asx":
                return httpx.Response(200, headers={"content-type": "video/x-ms-asf"}, text=asx_body)
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        resolver = MediaResolver(
            YtdlpUpdater(tmp_path / "ytdlp"),
            dns_resolver=lambda _: ["93.184.216.34"],
            http_client=client,
        )
        settings = ServerSettings()
        try:
            dash_direct = await resolver.resolve_stream("http://cdn.example.com/live.mpd", "android", settings)
            assert dash_direct.media_type == "live"
            assert dash_direct.content_type == "application/dash+xml"

            dash_peek = await resolver.resolve_stream("https://cdn.example.com/dash-endpoint", "pc", settings)
            assert dash_peek.media_type == "live"
            assert dash_peek.content_type == "application/dash+xml"

            mkv_peek = await resolver.resolve_stream("https://cdn.example.com/mkv-endpoint", "pc", settings)
            assert mkv_peek.media_type == "video"
            assert mkv_peek.content_type == "video/x-matroska"

            pls_res = await resolver.resolve_stream("https://radio.example.com/radio.pls", "android", settings)
            assert pls_res.stream_url == "https://stream.example.com/live.mp3"
            assert pls_res.media_type == "audio"
            assert pls_res.title == "Chill Radio"

            xspf_res = await resolver.resolve_stream("https://radio.example.com/radio.xspf", "pc", settings)
            assert xspf_res.stream_url == "https://stream.example.com/live"
            assert xspf_res.media_type == "live"
            assert xspf_res.title == "Icecast Mount"

            asx_res = await resolver.resolve_stream("https://cdn.example.com/movie.asx", "pc", settings)
            assert asx_res.stream_url == "https://cdn.example.com/video.mkv"
            assert asx_res.media_type == "video"
            assert asx_res.content_type == "video/x-matroska"
            assert asx_res.title == "ASX Stream"

            expanded = await resolver.expand_playlist("https://radio.example.com/radio.pls", settings)
            assert len(expanded) == 1
            assert expanded[0].url == "https://stream.example.com/live.mp3"
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_transcoder_dash_vod_protocols_and_incompatible_codecs(tmp_path: Path) -> None:
    assert (
        SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST
        == "http,https,rtmp,rtmps,rtmpt,rtmpts,rtsp,rtsps,srt,mms,mmsh,rtp,udp,tcp,tls,crypto"
    )
    for c in ("3gp", "mka", "wma", "aiff"):
        assert c in INCOMPATIBLE_CONTAINERS
    for ac in ("wmav1", "wmav2", "wmalossless", "wmavoice", "alac", "pcm_s16be", "pcm_s24be"):
        assert ac in INCOMPATIBLE_AUDIO_CODECS

    assert is_mobile_compatible_probe(
        MediaProbeResult("mov,mp4,m4a,3gp,3g2,mj2", "h264", "Main", "yuv420p", 1280, 720, "aac", 2)
    ) is True
    assert is_mobile_compatible_probe(
        MediaProbeResult("3gp", "h264", "Main", "yuv420p", 1280, 720, "aac", 2)
    ) is False
    assert is_mobile_compatible_probe(
        MediaProbeResult("matroska,webm", "", "", "", 0, 0, "flac", 2)
    ) is False
    assert is_mobile_compatible_probe(
        MediaProbeResult("asf", "", "", "", 0, 0, "wmav2", 2)
    ) is False
    assert is_mobile_compatible_probe(
        MediaProbeResult("aiff", "", "", "", 0, 0, "pcm_s16be", 2)
    ) is False
    assert is_mobile_compatible_probe(
        MediaProbeResult("mov", "", "", "", 0, 0, "alac", 2)
    ) is False

    async def _run() -> None:
        spawned_cmds: list[tuple[str, ...]] = []

        class FakeProc:
            def __init__(self, playlist: Path | None, stdout_bytes: bytes = b"") -> None:
                self.returncode: int | None = None if playlist else 0
                self._playlist = playlist
                self._stdout = stdout_bytes
                self._done = asyncio.Event()

            async def communicate(self):
                if self._playlist is None:
                    return self._stdout, b""
                self._playlist.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:4\n", encoding="utf-8")
                await self._done.wait()
                return b"", b""

            def terminate(self) -> None:
                self.returncode = -15
                self._done.set()

            def kill(self) -> None:
                self.returncode = -9
                self._done.set()

            async def wait(self) -> int:
                return self.returncode if self.returncode is not None else -9

        def probe_json(duration: str) -> bytes:
            return json.dumps(
                {
                    "format": {"format_name": "dash", "duration": duration},
                    "streams": [
                        {"index": 0, "codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p", "height": 720},
                        {"index": 1, "codec_type": "audio", "codec_name": "aac", "channels": 2},
                    ],
                }
            ).encode("utf-8")

        async def fake_spawn(*args, **kwargs):
            spawned_cmds.append(args)
            if "ffprobe" in args[0]:
                url = args[-1]
                dur = "240.0" if "vod.mpd" in url else "0"
                return FakeProc(None, probe_json(dur))
            return FakeProc(Path(args[-1]))

        mgr = TranscodeManager(
            work_dir=tmp_path / "tc",
            max_concurrent_transcodes=2,
            dns_resolver=lambda _: ["93.184.216.34"],
            ffprobe_path="/usr/bin/ffprobe",
            ffmpeg_path="/usr/bin/ffmpeg",
        )
        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            dash_vod_job = await mgr.ensure_live_restream_job(
                "https://cdn.example.com/vod.mpd",
                is_dash_source=True,
                wait_for_playlist_seconds=2.0,
            )
            assert dash_vod_job.is_live is False

            srt_live_job = await mgr.ensure_live_restream_job(
                "srt://ingest.example.com:9000",
                wait_for_playlist_seconds=2.0,
            )
            assert srt_live_job.is_live is True
            await mgr.shutdown()

        ffmpeg_vod_cmd = next(
            cmd for cmd in spawned_cmds if "ffmpeg" in cmd[0] and any("vod.mpd" in part for part in cmd)
        )
        assert "-hls_playlist_type" in ffmpeg_vod_cmd
        assert ffmpeg_vod_cmd[ffmpeg_vod_cmd.index("-hls_playlist_type") + 1] == "vod"

        ffmpeg_srt_cmd = next(
            cmd
            for cmd in spawned_cmds
            if "ffmpeg" in cmd[0] and any("srt://ingest.example.com:9000" in part for part in cmd)
        )
        assert ffmpeg_srt_cmd[ffmpeg_srt_cmd.index("-protocol_whitelist") + 1] == SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST
        assert "-hls_flags" in ffmpeg_srt_cmd

    asyncio.run(_run())


def test_subtitles_sidecar_vtt_srt_ass_and_safety(tmp_path: Path) -> None:
    vtt_body = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nHallo Welt\n"
    srt_body = "1\n00:00:02,000 --> 00:00:04,500\nHello <b>World</b>\n"
    ass_body = (
        "[Script Info]\nTitle: Test\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.50,0:00:03.75,Default,,0,0,0,,{\\i1}First\\NSecond{\\i0}\n"
    )

    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            p = request.url.path
            if p == "/subs/movie.de.vtt":
                return httpx.Response(200, text=vtt_body)
            if p == "/subs/movie.en.srt":
                return httpx.Response(200, text=srt_body)
            if p == "/subs/movie.ass":
                return httpx.Response(200, text=ass_body)
            if p == "/subs/redirect-ssrf":
                return httpx.Response(302, headers={"location": "http://127.0.0.1/secret.vtt"})
            if p == "/subs/huge.vtt":
                return httpx.Response(200, content=b"WEBVTT\n\n" + b"x" * (MAX_RAW_SUBTITLE_BYTES + 128))
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        mgr = SubtitleManager(
            YtdlpUpdater(tmp_path / "ytdlp"),
            http_client=client,
            dns_resolver=lambda _: ["93.184.216.34"],
        )
        settings = ServerSettings()
        try:
            res_vtt = await mgr.extract_from_sidecar_url("https://cdn.example.com/subs/movie.de.vtt", settings)
            assert res_vtt["lang"] == "de"
            assert res_vtt["cues"] == [[1.0, 3.0, "Hallo Welt"]]

            res_srt = await mgr.extract_from_sidecar_url("https://cdn.example.com/subs/movie.en.srt", settings)
            assert res_srt["lang"] == "en"
            assert res_srt["cues"] == [[2.0, 4.5, "Hello World"]]

            res_ass = await mgr.extract_from_sidecar_url("https://cdn.example.com/subs/movie.ass", settings)
            assert res_ass["cues"] == [[1.5, 3.75, "First\nSecond"]]

            with pytest.raises(SubtitleError) as exc_ssrf:
                await mgr.extract_from_sidecar_url("https://cdn.example.com/subs/redirect-ssrf", settings)
            assert exc_ssrf.value.status_code == 400

            with pytest.raises(SubtitleError) as exc_big:
                await mgr.extract_from_sidecar_url("https://cdn.example.com/subs/huge.vtt", settings)
            assert exc_big.value.status_code == 413
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_analytics_sources_backwards_compat_and_validator_xtream_privacy(tmp_path: Path) -> None:
    assert ALLOWED_SOURCES[:7] == ("youtube", "twitch", "jellyfin", "soundcloud", "spotify", "radio", "direct")
    for extra in ("peertube", "bandcamp", "mixcloud", "archive_org", "podcast", "kick", "live_restream"):
        assert extra in ALLOWED_SOURCES

    assert classify_media_source("https://video.blender.org/w/abc12345") == "peertube"
    assert classify_media_source("https://artist.bandcamp.com/track/demo") == "bandcamp"
    assert classify_media_source("https://www.mixcloud.com/dj/mix/") == "mixcloud"
    assert classify_media_source("https://archive.org/details/feature_films") == "archive_org"
    assert classify_media_source("https://feeds.simplecast.com/episode.mp3") == "podcast"
    assert classify_media_source("https://example.org/show/feed.xml") == "podcast"
    assert classify_media_source("https://kick.com/streamer") == "kick"
    assert classify_media_source("srt://ingest.example.com:9000") == "live_restream"
    assert classify_media_source("https://cdn.example.com/stream.mpd") == "live_restream"
    assert classify_media_source("https://cdn.example.com/video.mp4") == "direct"

    # Legacy 7-source analytics.json loads cleanly with 0 for new keys
    analytics_file = tmp_path / "analytics.json"
    analytics_file.write_text(
        json.dumps(
            {
                "version": 1,
                "days": {
                    "2026-12-20": {
                        "totalResolves": 3,
                        "cacheHits": 1,
                        "cacheMisses": 2,
                        "ytdlpErrors": 0,
                        "transcodeJobs": 0,
                        "vocalReduceJobs": 0,
                        "roomEnqueues": 0,
                        "sources": {"youtube": 2, "direct": 1},
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    tracker = AnalyticsTracker(analytics_file, date_provider=lambda: "2026-12-20")
    tracker.record_resolve(source="peertube")
    summary = tracker.summary()
    assert summary["today"]["sources"]["youtube"] == 2
    assert summary["today"]["sources"]["peertube"] == 1
    assert summary["today"]["sources"]["bandcamp"] == 0
    assert summary["today"]["sources"]["live_restream"] == 0

    # Validator privacy for xtream
    assert "xtream" in _PRIVATE_SERVER_KINDS
    assert (
        canonicalize_validation_url("https://xtream.example.com/player_api.php?username=alice&password=pw123&action=get_live_streams")
        == "https://xtream.example.com/player_api.php?action=get_live_streams"
    )

    store = StateStore(tmp_path / "state")
    resolver = MediaResolver(YtdlpUpdater(tmp_path / "ytdlp"))
    transcoder = TranscodeManager(work_dir=tmp_path / "tc")
    validator = CatalogSourceValidator(store, resolver, transcoder, clock=lambda: 1766188800.0)
    validator.set_list_metadata(
        {
            "my-xtream": {
                "title": "Private IPTV",
                "kind": "xtream",
                "sourceUrl": "https://secret-xtream.example.com:8080/player_api.php?username=alice&password=pw123",
            }
        }
    )
    xtream_url = "https://secret-xtream.example.com:8080/live/alice/pw123/42.m3u8"
    key = compute_validation_key(xtream_url)
    validator.sync_catalog(
        [
            ValidationTarget(
                key=key,
                url=xtream_url,
                title="Channel 42",
                list_id="my-xtream",
                media_type="live",
                source_kind="xtream",
            )
        ]
    )
    validator._set_record(
        key,
        SourceValidationRecord(
            status="failed",
            checked_at=1766188800.0,
            reason="Stream unreachable",
        ),
    )

    for fmt in ("markdown", "csv", "json"):
        rep = validator.build_report("my-xtream", status_filter="failed", report_format=fmt)
        serialized = json.dumps(rep)
        assert "secret-xtream.example.com" not in serialized
        assert "alice" not in serialized
        assert "pw123" not in serialized
