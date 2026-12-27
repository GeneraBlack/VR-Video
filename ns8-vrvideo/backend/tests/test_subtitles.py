from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from jsonschema import Draft202012Validator

from app.models import ServerSettings
from app.subtitles import (
    MAX_SUBTITLE_CUES,
    MAX_SUBTITLE_JSON_BYTES,
    SubtitleError,
    SubtitleManager,
    parse_subtitles,
    sanitize_subtitle_text,
)
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _sub_validator() -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / "subtitles.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def test_parse_srt_and_vtt_and_sanitize_xss_and_tags() -> None:
    srt = (
        "\ufeff1\r\n"
        "00:00:01,250 --> 00:00:04,500\r\n"
        "<b>Hello</b> <script>alert('xss')</script>World &amp; Friends\r\n"
        "\r\n"
        "2\r\n"
        "00:00:05,000 --> 00:00:07,800\r\n"
        "{\\an8}&lt;script&gt;evil()&lt;/script&gt;<img src=x onerror=alert(1)>Second &#39;Line&#39;\r\n"
    )
    parsed = parse_subtitles(srt, lang="eng", source="direct")
    _sub_validator().validate(parsed)
    assert parsed["lang"] == "en"
    assert len(parsed["cues"]) == 2
    assert parsed["cues"][0] == [1.25, 4.5, "Hello World & Friends"]
    assert parsed["cues"][1] == [5.0, 7.8, "Second 'Line'"]
    assert "script" not in json.dumps(parsed).lower()
    assert "onerror" not in json.dumps(parsed).lower()

    # WebVTT with header, NOTE/STYLE blocks, short MM:SS timestamps, and inline timings
    vtt = """WEBVTT
Kind: captions
Language: de

NOTE this comment must be ignored

STYLE
::cue { color: yellow; }

00:01.000 --> 00:03.500 align:start position:0%
Hallo <00:01.500><c>Welt</c>

00:04.000 --> 00:06.250
<svg onload=alert(1)Zweite Zeile
"""
    parsed_vtt = parse_subtitles(vtt, lang="de-DE", source="ytdlp")
    _sub_validator().validate(parsed_vtt)
    assert parsed_vtt["lang"] == "de"
    assert parsed_vtt["cues"][0] == [1.0, 3.5, "Hallo Welt"]
    assert "<" not in parsed_vtt["cues"][1][2]


def test_deduplicate_overlapping_youtube_auto_subs() -> None:
    rolling_vtt = """WEBVTT

00:00:01.000 --> 00:00:03.000
Hello everyone

00:00:02.990 --> 00:00:03.010
Hello everyone

00:00:03.010 --> 00:00:05.500
Hello everyone
Welcome to the stream

00:00:05.500 --> 00:00:08.000
Welcome to the stream
Let us get started
"""
    parsed = parse_subtitles(rolling_vtt, lang="en", source="ytdlp")
    _sub_validator().validate(parsed)
    cues = parsed["cues"]
    assert len(cues) == 3
    assert [c[2] for c in cues] == [
        "Hello everyone",
        "Welcome to the stream",
        "Let us get started",
    ]
    # Strictly non-overlapping for deterministic binary search
    for prev, curr in zip(cues, cues[1:]):
        assert prev[1] <= curr[0]


def test_subtitle_cue_count_and_180kb_json_caps() -> None:
    # 1. Cap at 2500 cues
    many_blocks = [
        f"{i + 1}\n00:{i // 60:02d}:{i % 60:02d},000 --> 00:{i // 60:02d}:{i % 60:02d},800\nLine {i}\n"
        for i in range(2700)
    ]
    res_count = parse_subtitles("\n".join(many_blocks), lang="en")
    _sub_validator().validate(res_count)
    assert len(res_count["cues"]) == MAX_SUBTITLE_CUES
    assert res_count.get("truncated") is True

    # 2. Cap at 180 KB JSON payload when cue texts are long
    long_text = "A" * 240
    heavy_blocks = [
        f"{i + 1}\n00:{i // 60:02d}:{i % 60:02d},000 --> 00:{i // 60:02d}:{i % 60:02d},800\n{long_text} #{i}\n"
        for i in range(1200)
    ]
    res_bytes = parse_subtitles("\n".join(heavy_blocks), lang="de")
    _sub_validator().validate(res_bytes)
    encoded_len = len(json.dumps(res_bytes, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    assert encoded_len <= MAX_SUBTITLE_JSON_BYTES
    assert res_bytes.get("truncated") is True
    assert len(res_bytes["cues"]) > 0


def test_jellyfin_subtitle_fetcher_skips_bitmap_and_caches_6h(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [1000.0]
        vtt_fetches = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/Items/mov123":
                return httpx.Response(
                    200,
                    json={
                        "Id": "mov123",
                        "MediaSources": [
                            {
                                "Id": "ms_abc",
                                "MediaStreams": [
                                    {"Index": 0, "Type": "Video", "Codec": "h264"},
                                    {"Index": 2, "Type": "Subtitle", "Codec": "pgssub", "Language": "deu", "IsTextSubtitleStream": False},
                                    {"Index": 3, "Type": "Subtitle", "Codec": "subrip", "Language": "eng", "IsTextSubtitleStream": True, "DisplayTitle": "English"},
                                    {"Index": 4, "Type": "Subtitle", "Codec": "subrip", "Language": "deu", "IsTextSubtitleStream": True, "DisplayTitle": "Deutsch"},
                                ],
                            }
                        ],
                    },
                )
            if request.url.path == "/Videos/mov123/ms_abc/Subtitles/4/Stream.vtt":
                vtt_fetches["count"] += 1
                assert request.headers.get("x-emby-token") == "JF_TOKEN"
                return httpx.Response(
                    200,
                    text="WEBVTT\n\n00:00:02.000 --> 00:00:05.000\nHallo aus Jellyfin\n",
                    headers={"Content-Type": "text/vtt"},
                )
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        mgr = SubtitleManager(
            updater,
            http_client=client,
            dns_resolver=lambda _: ["93.184.216.34"],
            cache_ttl_seconds=6 * 3600,
            clock=lambda: now[0],
        )
        try:
            url = "https://media.public.example/Videos/mov123/stream.mp4?Static=true&api_key=JF_TOKEN"
            payload = await mgr.get_subtitles_for_url(url, preferred_lang="deu", settings=ServerSettings())
            _sub_validator().validate(payload)
            assert payload["lang"] == "de"
            assert payload["source"] == "jellyfin"
            assert payload["cues"] == [[2.0, 5.0, "Hallo aus Jellyfin"]]
            assert vtt_fetches["count"] == 1

            # Cached within 6h
            payload2 = await mgr.get_subtitles_for_url(url, preferred_lang="deu", settings=ServerSettings())
            assert payload2 == payload
            assert vtt_fetches["count"] == 1

            # Expired after 6h
            now[0] += 6 * 3600 + 2
            await mgr.get_subtitles_for_url(url, preferred_lang="deu", settings=ServerSettings())
            assert vtt_fetches["count"] == 2
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_ytdlp_subtitle_extractor_and_ssrf_protection(tmp_path: Path) -> None:
    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        mgr = SubtitleManager(updater, dns_resolver=lambda _: ["93.184.216.34"])

        # SSRF private URL rejected immediately
        with pytest.raises(SubtitleError) as exc_ssrf:
            await mgr.get_subtitles_for_url("http://127.0.0.1/video.mp4")
        assert exc_ssrf.value.status_code == 400

        class FakeSubProc:
            returncode = 0

            def __init__(self, out_dir: Path) -> None:
                self._out_dir = out_dir

            async def communicate(self):
                (self._out_dir / "sub.de.vtt").write_text(
                    "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nYouTube Untertitel\n",
                    encoding="utf-8",
                )
                return b"", b""

            def kill(self) -> None:
                pass

            async def wait(self) -> int:
                return 0

        async def fake_spawn(*cmd, **kwargs):
            assert "--skip-download" in cmd
            assert "--write-subs" in cmd
            assert "--write-auto-subs" in cmd
            o_idx = cmd.index("-o")
            out_dir = Path(cmd[o_idx + 1]).parent
            return FakeSubProc(out_dir)

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            payload = await mgr.get_subtitles_for_url(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                preferred_lang="de",
            )
            _sub_validator().validate(payload)
            assert payload["source"] == "ytdlp"
            assert payload["lang"] == "de"
            assert payload["cues"] == [[1.0, 3.0, "YouTube Untertitel"]]

    asyncio.run(_run())


def test_sanitize_subtitle_text_strips_control_chars_and_keeps_lines() -> None:
    cleaned = sanitize_subtitle_text("Line\x00 1\nLine 1\nLine 2\nLine 3\nLine 4")
    assert cleaned == "Line 1\nLine 2\nLine 3"


def test_jellyfin_subtitles_fallback_query_malformed_json_and_redirect_token_strip(tmp_path: Path) -> None:
    async def _run() -> None:
        seen_third_party_headers: dict[str, str] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/Items/badjson":
                return httpx.Response(200, text="not-json", headers={"Content-Type": "application/json"})
            if request.url.path == "/Items/fb1":
                return httpx.Response(404)
            if request.url.path == "/Items" and request.url.params.get("ids") == "fb1":
                return httpx.Response(
                    200,
                    json={
                        "Items": [
                            {
                                "Id": "fb1",
                                "MediaSources": [
                                    {
                                        "Id": "ms_fb1",
                                        "MediaStreams": [
                                            {"Index": 1, "Type": "Subtitle", "Codec": "vtt", "Language": "en", "IsTextSubtitleStream": True}
                                        ],
                                    }
                                ],
                            }
                        ]
                    },
                )
            if request.url.path == "/Videos/fb1/ms_fb1/Subtitles/1/Stream.vtt":
                return httpx.Response(302, headers={"Location": "https://cdn.thirdparty.example/sub.vtt"})
            if request.url.host == "cdn.thirdparty.example":
                seen_third_party_headers.update({k.lower(): v for k, v in request.headers.items()})
                return httpx.Response(200, text="WEBVTT\n\n00:00:01.000 --> 00:00:02.500\nFallback OK\n")
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        mgr = SubtitleManager(updater, http_client=client, dns_resolver=lambda _: ["93.184.216.34"])
        try:
            with pytest.raises(SubtitleError) as exc_bad:
                await mgr.fetch_jellyfin_subtitles("https://media.public.example", "badjson", api_key="JF_SECRET")
            assert exc_bad.value.status_code == 502

            res = await mgr.fetch_jellyfin_subtitles("https://media.public.example", "fb1", api_key="JF_SECRET")
            assert res["cues"] == [[1.0, 2.5, "Fallback OK"]]
            assert "x-emby-token" not in seen_third_party_headers
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_subtitles_skips_live_hls_and_caches_negative_404(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [1000.0]
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        mgr = SubtitleManager(
            updater,
            dns_resolver=lambda _: ["93.184.216.34"],
            clock=lambda: now[0],
        )

        # Live HLS (.m3u8) and media_type='live' must NEVER spawn yt-dlp --write-subs
        with patch("asyncio.create_subprocess_exec", side_effect=AssertionError("yt-dlp must not run on live HLS")):
            with pytest.raises(SubtitleError) as exc_hls:
                await mgr.get_subtitles_for_url(
                    "http://zdf-hls-15.akamaized.net/hls/live/2016498/de/veryhigh/master.m3u8",
                    media_type="live",
                )
            assert exc_hls.value.status_code == 404

            with pytest.raises(SubtitleError) as exc_hls2:
                await mgr.get_subtitles_for_url(
                    "https://zdf-hls-18.akamaized.net/hls/live/2016501/dach/veryhigh/master.m3u8",
                )
            assert exc_hls2.value.status_code == 404

        # Negative cache prevents repeated yt-dlp spawns on 404 VOD tracks within 120s
        calls = {"count": 0}

        async def _fake_missing(*args, **kwargs):
            calls["count"] += 1
            raise SubtitleError("No subtitles", status_code=404)

        with patch.object(mgr, "fetch_ytdlp_subtitles", side_effect=_fake_missing):
            with pytest.raises(SubtitleError):
                await mgr.get_subtitles_for_url("https://www.youtube.com/watch?v=nosubs12345")
            with pytest.raises(SubtitleError):
                await mgr.get_subtitles_for_url("https://www.youtube.com/watch?v=nosubs12345")
            assert calls["count"] == 1

            # After negative TTL expires, re-checks cleanly
            now[0] += 125.0
            with pytest.raises(SubtitleError):
                await mgr.get_subtitles_for_url("https://www.youtube.com/watch?v=nosubs12345")
            assert calls["count"] == 2

    asyncio.run(_run())
