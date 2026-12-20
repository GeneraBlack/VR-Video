"""Tests for persistent server-list media source validator (video+audio probe) & Web Remote badges."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.catalog_validator import (
    VALIDATION_CACHE_FILENAME,
    CatalogSourceValidator,
    SourceValidationRecord,
    ValidationTarget,
    canonicalize_validation_url,
    compute_validation_key,
    evaluate_probe_streams,
)
from app.main import AppRuntime, create_app
from app.models import (
    CustomRadioStation,
    ServerListEntrySource,
    ServerListSourceConfig,
    ServerSettings,
)
from app.portal_html import PORTAL_HTML
from app.radio import RADIO_DIRECTORY_CACHE_FILENAME, RadioDirectoryManager, RadioStation
from app.resolver import ExtractionError, MediaResolver, ResolvedStream
from app.store import StateStore
from app.transcoder import AudioTrackInfo, MediaProbeResult, TranscodeError, TranscodeManager
from app.updater import YtdlpUpdater

FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater, extracted_map: dict[str, str] | None = None) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
        self._extracted_map = extracted_map or {}

    async def resolve_stream(
        self,
        source_url: str,
        platform: Any,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
        direct_passthrough: bool = False,
        http_client: httpx.AsyncClient | None = None,
    ) -> ResolvedStream:
        if source_url in self._extracted_map:
            mapped = self._extracted_map[source_url]
            if mapped.startswith("ERR:"):
                raise ExtractionError(mapped[4:])
            return ResolvedStream(
                stream_url=mapped,
                media_type="live" if mapped.endswith(".m3u8") else ("audio" if audio_only else "video"),
                content_type="application/vnd.apple.mpegurl" if mapped.endswith(".m3u8") else "video/mp4",
                is_live=mapped.endswith(".m3u8"),
                title="Resolved",
                expires_at=9e18,
                http_headers={"Referer": source_url},
            )
        return await super().resolve_stream(
            source_url,
            platform,
            settings,
            audio_only=audio_only,
            direct_passthrough=direct_passthrough,
            http_client=http_client,
        )


class _StubTranscodeManager(TranscodeManager):
    def __init__(self, work_dir: Path, probes_by_url: dict[str, MediaProbeResult | Exception]) -> None:
        super().__init__(
            work_dir=work_dir,
            ffprobe_path="ffprobe",
            ffmpeg_path="ffmpeg",
            dns_resolver=lambda _: ["93.184.216.34"],
        )
        self.probes_by_url = probes_by_url
        self.probe_calls: list[tuple[str, dict[str, str] | None]] = []

    async def probe_url(
        self,
        url: str,
        settings: ServerSettings | None = None,
        *,
        allow_live_schemes: bool = False,
        http_headers: dict[str, str] | None = None,
    ) -> MediaProbeResult:
        self.probe_calls.append((url, http_headers))
        outcome = self.probes_by_url.get(url)
        if outcome is None:
            raise TranscodeError("ffprobe failed (rc=1): HTTP 404 Not Found", status_code=502)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_validation_key_strips_transient_subsonic_and_api_tokens() -> None:
    jf_a = "https://jf.example.com/Videos/abc123/stream.mp4?Static=true&api_key=secretA"
    jf_b = "https://jf.example.com/Videos/abc123/stream.mp4?Static=true&api_key=secretB"
    assert canonicalize_validation_url(jf_a) == canonicalize_validation_url(jf_b)
    assert "secret" not in canonicalize_validation_url(jf_a)
    assert compute_validation_key(jf_a) == compute_validation_key(jf_b)

    sub_a = "https://music.example.com/rest/stream?id=42&u=alice&t=aaa&s=salt1&v=1.16.1&c=vrvideo&f=json"
    sub_b = "https://music.example.com/rest/stream?id=42&u=alice&t=bbb&s=salt2&v=1.16.1&c=vrvideo&f=json"
    assert compute_validation_key(sub_a) == compute_validation_key(sub_b)


def test_evaluate_probe_streams_requires_video_and_audio_for_video_and_live() -> None:
    assert evaluate_probe_streams(media_type="video", video_codec="h264", audio_codec="aac") == ("passed", "")
    assert evaluate_probe_streams(media_type="live", video_codec="h264", audio_codec="aac") == ("passed", "")

    st_no_audio, msg_no_audio = evaluate_probe_streams(media_type="video", video_codec="h264", audio_codec="")
    assert st_no_audio == "failed"
    assert "audio" in msg_no_audio.lower()

    st_no_video, msg_no_video = evaluate_probe_streams(media_type="live", video_codec="", audio_codec="aac")
    assert st_no_video == "failed"
    assert "video" in msg_no_video.lower()

    assert evaluate_probe_streams(media_type="audio", video_codec="", audio_codec="mp3") == ("passed", "")
    st_silent_audio, _ = evaluate_probe_streams(media_type="audio", video_codec="", audio_codec="")
    assert st_silent_audio == "failed"


def test_round_robin_picks_waiting_items_fairly_across_lists(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = _StubResolver(updater)
    tc = _StubTranscodeManager(tmp_path / "tc", {})
    now = 1_700_000_000.0
    validator = CatalogSourceValidator(
        store,
        resolver,
        tc,
        passed_ttl_seconds=600.0,
        failed_ttl_seconds=120.0,
        check_delay_seconds=0.0,
        clock=lambda: now,
    )

    targets = [
        ValidationTarget(key="a1", url="https://cdn.example.com/a1.mp4", title="A1", list_id="list-a", media_type="video", source_kind="json_catalog"),
        ValidationTarget(key="a2", url="https://cdn.example.com/a2.mp4", title="A2", list_id="list-a", media_type="video", source_kind="json_catalog"),
        ValidationTarget(key="b1", url="https://cdn.example.com/b1.m3u8", title="B1", list_id="list-b", media_type="live", source_kind="m3u_catalog"),
    ]
    validator.sync_catalog(targets)

    picked = [
        validator.pick_next_target(),
        validator.pick_next_target(),
        validator.pick_next_target(),
    ]
    assert [p.key for p in picked if p is not None] == ["a1", "b1", "a2"]


def test_end_to_end_validation_persistence_across_restart_and_web_remote(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enablePublicSearch=True, enableWebRemoteRooms=True))
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="mixed-catalog",
                title="Mixed Test Catalog",
                kind="manual",
                maxItems=100,
                entries=[
                    ServerListEntrySource(
                        url="https://cdn.example.com/ok-video.mp4",
                        title="Valid Video + Audio",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.com/no-audio.mp4",
                        title="Video Without Audio",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.com/dead-404.mp4",
                        title="Dead Stream 404",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.com/ok-audio.mp3",
                        title="Valid Audio Only",
                        mediaType="audio",
                    ),
                    ServerListEntrySource(
                        url="https://panel.example.com/preview/live1",
                        title="Resolved Webstream Live",
                        mediaType="live",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.com/untested-queued.mp4",
                        title="Still Waiting Item",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://music.example.com/rest/stream?id=77&u=bob&t=tok1&s=salt1&v=1.16.1&c=vrvideo&f=json",
                        title="Subsonic Track",
                        mediaType="audio",
                    ),
                ],
            )
        ]
    )

    def _probe_res(
        *,
        container: str = "mp4",
        video_codec: str = "",
        audio_codec: str = "",
        width: int = 0,
        height: int = 0,
        audio_channels: int = 0,
        duration: float = 0.0,
    ) -> MediaProbeResult:
        streams = (
            (AudioTrackInfo(index=0, codec=audio_codec, lang="en", is_default=True),)
            if audio_codec
            else ()
        )
        return MediaProbeResult(
            container=container,
            video_codec=video_codec,
            video_profile="High" if video_codec else "",
            pix_fmt="yuv420p" if video_codec else "",
            width=width,
            height=height,
            audio_codec=audio_codec,
            audio_channels=audio_channels,
            duration=duration,
            audio_streams=streams,
        )

    probes: dict[str, MediaProbeResult | Exception] = {
        "https://cdn.example.com/ok-video.mp4": _probe_res(
            container="mp4",
            video_codec="h264",
            audio_codec="aac",
            audio_channels=2,
            width=1920,
            height=1080,
            duration=120.0,
        ),
        "https://cdn.example.com/no-audio.mp4": _probe_res(
            container="mp4",
            video_codec="h264",
            audio_codec="",
            width=1280,
            height=720,
            duration=60.0,
        ),
        "https://cdn.example.com/dead-404.mp4": TranscodeError("ffprobe failed (rc=1): 404", status_code=502),
        "https://cdn.example.com/ok-audio.mp3": _probe_res(
            container="mp3",
            video_codec="",
            audio_codec="mp3",
            audio_channels=2,
            duration=180.0,
        ),
        "https://cdn.example.com/live/extracted.m3u8": _probe_res(
            container="hls",
            video_codec="h264",
            audio_codec="aac",
            audio_channels=2,
            width=1280,
            height=720,
        ),
        "https://cdn.example.com/untested-queued.mp4": TranscodeError("ffprobe binary missing", status_code=503),
        "https://music.example.com/rest/stream?id=77&u=bob&t=tok1&s=salt1&v=1.16.1&c=vrvideo&f=json": _probe_res(
            container="flac",
            video_codec="",
            audio_codec="flac",
            audio_channels=2,
            duration=210.0,
        ),
    }

    updater = YtdlpUpdater(ytdlp_dir)
    resolver1 = _StubResolver(
        updater,
        extracted_map={"https://panel.example.com/preview/live1": "https://cdn.example.com/live/extracted.m3u8"},
    )
    tc1 = _StubTranscodeManager(tmp_path / "tc1", probes)
    validator1 = CatalogSourceValidator(
        store,
        resolver1,
        tc1,
        check_delay_seconds=0.0,
        max_concurrency=1,
    )
    app1 = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver1,
        updater=updater,
        transcode_manager=tc1,
        catalog_validator=validator1,
        enable_background_tasks=False,
    )

    with TestClient(app1, base_url="https://relay.example.com") as client1:
        # Initially every entry is Waiting for Source Testing
        cat0 = client1.get("/api/v1/server-lists/catalog?listId=mixed-catalog&page=0&limit=36")
        assert cat0.status_code == 200
        body0 = cat0.json()
        assert body0["validationSummary"]["total"] == 7
        assert body0["validationSummary"]["waiting"] == 7
        assert all(row["validationStatus"] == "waiting" for row in body0["items"])

        tok = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        # Run 7 checks: 1..5, 6 (503 transient skip!), 7 (Subsonic passes!)
        val_resp = client1.post(
            "/api/v1/internal/server-lists/validate",
            headers={"X-VRVideo-Internal-Token": tok},
            json={"maxChecks": 10, "listId": "mixed-catalog"},
        )
        assert val_resp.status_code == 200
        vdata = val_resp.json()
        assert vdata["ok"] is True
        assert vdata["passed"] == 4
        assert vdata["failed"] == 2
        assert vdata["skipped"] >= 1

        # Verify extracted webstream received Referer header during ffprobe
        live_calls = [hdrs for url, hdrs in tc1.probe_calls if url == "https://cdn.example.com/live/extracted.m3u8"]
        assert live_calls and live_calls[0] == {"Referer": "https://panel.example.com/preview/live1"}

        cat1 = client1.get("/api/v1/server-lists/catalog?listId=mixed-catalog&page=0&limit=36").json()
        by_title = {row["title"]: row for row in cat1["items"]}
        assert by_title["Valid Video + Audio"]["validationStatus"] == "passed"
        assert by_title["Valid Video + Audio"]["validationVideoCodec"] == "h264"
        assert by_title["Valid Video + Audio"]["validationAudioCodec"] == "aac"
        assert by_title["Video Without Audio"]["validationStatus"] == "failed"
        assert "audio" in by_title["Video Without Audio"]["validationReason"].lower()
        assert by_title["Dead Stream 404"]["validationStatus"] == "failed"
        assert by_title["Valid Audio Only"]["validationStatus"] == "passed"
        assert by_title["Resolved Webstream Live"]["validationStatus"] == "passed"
        assert by_title["Still Waiting Item"]["validationStatus"] == "waiting"
        assert by_title["Subsonic Track"]["validationStatus"] == "passed"

        # Search endpoint also includes validation status for server-list catalog items
        srch = client1.get("/api/v1/search?q=Audio&source=catalog").json()
        srch_by_title = {row["title"]: row for row in srch["results"]}
        assert srch_by_title["Video Without Audio"]["validationStatus"] == "failed"
        assert srch_by_title["Valid Audio Only"]["validationStatus"] == "passed"

        # Read-only status endpoint
        st_resp = client1.get("/api/v1/server-lists/validation-status?listId=mixed-catalog")
        assert st_resp.status_code == 200
        assert st_resp.json()["passed"] == 4
        assert st_resp.json()["failed"] == 2
        assert st_resp.json()["waiting"] == 1

    # Persisted cache file must exist on disk inside data_dir
    assert (data_dir / VALIDATION_CACHE_FILENAME).is_file()

    # Rotate Subsonic salt/token (simulating a catalog refresh after an NS8 module update / restart)
    cfg = store.load_server_list_sources()
    cfg[0].entries[-1].url = "https://music.example.com/rest/stream?id=77&u=bob&t=tok999&s=salt999&v=1.16.1&c=vrvideo&f=json"
    store.save_server_list_sources(cfg)

    # Boot a brand-new AppRuntime against the same persistent data_dir (zero probing done!)
    resolver2 = _StubResolver(updater)
    tc2 = _StubTranscodeManager(tmp_path / "tc2", {})
    app2 = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver2,
        updater=updater,
        transcode_manager=tc2,
        enable_background_tasks=False,
    )
    with TestClient(app2, base_url="https://relay.example.com") as client2:
        cat2 = client2.get("/api/v1/server-lists/catalog?listId=mixed-catalog&page=0&limit=36").json()
        by_title2 = {row["title"]: row for row in cat2["items"]}
        assert by_title2["Valid Video + Audio"]["validationStatus"] == "passed"
        assert by_title2["Video Without Audio"]["validationStatus"] == "failed"
        assert by_title2["Dead Stream 404"]["validationStatus"] == "failed"
        assert by_title2["Still Waiting Item"]["validationStatus"] == "waiting"
        assert by_title2["Subsonic Track"]["validationStatus"] == "passed"
        assert cat2["validationSummary"]["passed"] == 4
        assert cat2["validationSummary"]["failed"] == 2
        assert cat2["validationSummary"]["waiting"] == 1
        assert tc2.probe_calls == []


def test_radio_directory_validation_persistence_and_status_filtering(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    settings = ServerSettings(
        enablePublicSearch=True,
        enableWebRemoteRooms=True,
        enableRadioDirectory=True,
        allowedDomains=["dir.example.com", "cdn.example.com", "api.radio-browser.info"],
        radioCustomStations=[
            CustomRadioStation(name="Custom Broken Radio", url="https://dir.example.com/custom-dead.mp3", genre="synthwave"),
        ],
    )
    store.save_settings(settings)
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="vod-list",
                title="VOD Catalog",
                kind="manual",
                maxItems=50,
                entries=[
                    ServerListEntrySource(
                        url="https://cdn.example.com/broken-movie.mp4",
                        title="Broken Movie Entry",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.com/working-movie.mp4",
                        title="Working Movie Entry",
                        mediaType="video",
                    ),
                ],
            )
        ]
    )

    page_payloads = [
        [
            {
                "stationuuid": "rb-1",
                "name": "Directory OK FM",
                "url_resolved": "https://dir.example.com/ok-radio.mp3",
                "countrycode": "DE",
                "tags": "lofi,chill",
                "bitrate": 128,
                "codec": "MP3",
            },
            {
                "stationuuid": "rb-2",
                "name": "Directory Broken FM",
                "url_resolved": "https://dir.example.com/broken-radio.mp3",
                "countrycode": "DE",
                "tags": "rock,classic",
                "bitrate": 192,
                "codec": "MP3",
            },
        ],
        [
            {
                "stationuuid": "rb-3",
                "name": "Directory Waiting FM",
                "url_resolved": "https://dir.example.com/waiting-radio.mp3",
                "countrycode": "US",
                "tags": "jazz",
                "bitrate": 128,
                "codec": "AAC",
            }
        ],
    ]

    def _radio_handler(request: httpx.Request) -> httpx.Response:
        if "offset=" in str(request.url):
            off = int(dict(request.url.params).get("offset", "0"))
            idx = 0 if off == 0 else 1
            return httpx.Response(200, json=page_payloads[idx] if idx < len(page_payloads) else [])
        return httpx.Response(200, json=[])

    radio_transport = httpx.MockTransport(_radio_handler)
    radio_http = httpx.AsyncClient(transport=radio_transport)
    radio_dir = RadioDirectoryManager(
        data_dir,
        http_client=radio_http,
        dns_resolver=lambda _: ["93.184.216.34"],
        resolve_dns=False,
    )
    fetched_count = asyncio.run(
        radio_dir.refresh_directory(
            settings,
            servers=("https://de1.api.radio-browser.info",),
            page_size=2,
            max_stations=50,
        )
    )
    assert fetched_count == 3
    assert (data_dir / RADIO_DIRECTORY_CACHE_FILENAME).is_file()

    def _audio_res(codec: str = "mp3") -> MediaProbeResult:
        return MediaProbeResult(
            container=codec,
            video_codec="",
            video_profile="",
            pix_fmt="",
            width=0,
            height=0,
            audio_codec=codec,
            audio_channels=2,
            duration=0.0,
            audio_streams=(AudioTrackInfo(index=0, codec=codec, lang="und", is_default=True),),
        )

    def _video_res() -> MediaProbeResult:
        return MediaProbeResult(
            container="mp4",
            video_codec="h264",
            video_profile="High",
            pix_fmt="yuv420p",
            width=1280,
            height=720,
            audio_codec="aac",
            audio_channels=2,
            duration=90.0,
            audio_streams=(AudioTrackInfo(index=1, codec="aac", lang="en", is_default=True),),
        )

    probes: dict[str, MediaProbeResult | Exception] = {
        "https://cdn.example.com/broken-movie.mp4": TranscodeError("404 Not Found", status_code=502),
        "https://cdn.example.com/working-movie.mp4": _video_res(),
        "https://dir.example.com/custom-dead.mp3": TranscodeError("Connection timed out", status_code=504),
        "https://dir.example.com/ok-radio.mp3": _audio_res("mp3"),
        "https://dir.example.com/broken-radio.mp3": TranscodeError("404 Not Found", status_code=502),
        "https://dir.example.com/waiting-radio.mp3": TranscodeError("ffprobe unavailable", status_code=503),
    }

    updater = YtdlpUpdater(ytdlp_dir)
    resolver1 = _StubResolver(updater)
    tc1 = _StubTranscodeManager(tmp_path / "tc_radio_1", probes)
    validator1 = CatalogSourceValidator(store, resolver1, tc1, check_delay_seconds=0.0, max_concurrency=1)
    app1 = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver1,
        updater=updater,
        transcode_manager=tc1,
        catalog_validator=validator1,
        http_client=radio_http,
        enable_background_tasks=False,
    )

    with TestClient(app1, base_url="https://relay.example.com") as client1:
        tok = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        # Validate both server lists AND web-radio entries
        val_resp = client1.post(
            "/api/v1/internal/server-lists/validate",
            headers={"X-VRVideo-Internal-Token": tok},
            json={"maxChecks": 10},
        )
        assert val_resp.status_code == 200
        assert val_resp.json()["ok"] is True

        # 1. Server Catalog status filtering (failed vs passed vs all)
        cat_failed = client1.get("/api/v1/server-lists/catalog?listId=vod-list&status=failed").json()
        assert cat_failed["totalItems"] == 1
        assert [row["title"] for row in cat_failed["items"]] == ["Broken Movie Entry"]
        assert cat_failed["items"][0]["validationStatus"] == "failed"

        cat_passed = client1.get("/api/v1/server-lists/catalog?listId=vod-list&q=Movie&status=passed").json()
        assert cat_passed["totalItems"] == 1
        assert [row["title"] for row in cat_passed["items"]] == ["Working Movie Entry"]

        # 2. Web Radio directory validation + status filtering
        rad_all = client1.get("/api/v1/radio/stations?genre=top&limit=24").json()
        assert rad_all["directoryCachedCount"] == 3
        assert rad_all["validationSummary"]["total"] == 4
        assert rad_all["validationSummary"]["passed"] >= 1
        assert rad_all["validationSummary"]["failed"] >= 2

        rad_failed = client1.get("/api/v1/radio/stations?genre=top&status=failed&limit=24").json()
        failed_names = {s["name"] for s in rad_failed["stations"]}
        assert failed_names == {"Custom Broken Radio", "Directory Broken FM"}
        assert all(s["validationStatus"] == "failed" for s in rad_failed["stations"])

        rad_passed = client1.get("/api/v1/radio/stations?genre=top&status=passed&limit=24").json()
        assert {s["name"] for s in rad_passed["stations"]} == {"Directory OK FM"}

        rad_wait = client1.get("/api/v1/radio/stations?genre=top&status=waiting&limit=24").json()
        assert {s["name"] for s in rad_wait["stations"]} == {"Directory Waiting FM"}

        # 3. Global search supports status=failed even with empty or keyword query (checks broken catalog + radio entries)
        srch_broken_all = client1.get("/api/v1/search?q=&source=all&status=failed").json()
        broken_titles = {row["title"] for row in srch_broken_all["results"]}
        assert "Broken Movie Entry" in broken_titles
        assert "Custom Broken Radio" in broken_titles or "Directory Broken FM" in broken_titles

        srch_broken_fm = client1.get("/api/v1/search?q=Broken%20FM&source=radio&status=failed").json()
        assert [r["title"] for r in srch_broken_fm["results"]] == ["Directory Broken FM"]
        assert srch_broken_fm["results"][0]["validationStatus"] == "failed"

    # Restart against same persistent data_dir: radio directory + validation verdicts remain intact without probing
    resolver2 = _StubResolver(updater)
    tc2 = _StubTranscodeManager(tmp_path / "tc_radio_2", {})
    app2 = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver2,
        updater=updater,
        transcode_manager=tc2,
        http_client=radio_http,
        enable_background_tasks=False,
    )
    with TestClient(app2, base_url="https://relay.example.com") as client2:
        rad_after = client2.get("/api/v1/radio/stations?genre=top&status=failed").json()
        assert {s["name"] for s in rad_after["stations"]} == {"Custom Broken Radio", "Directory Broken FM"}
        assert tc2.probe_calls == []


def test_portal_html_renders_source_test_statuses_safely() -> None:
    for phrase in (
        "Waiting for Source Testing",
        "Passed Source Testing",
        "Failed Source Testing",
    ):
        assert phrase in PORTAL_HTML
    for elem_id in (
        "listsValidationBadge",
        "radioValidationBadge",
        "searchValidationChips",
        "radioValidationChips",
        "listsValidationChips",
        "radioPager",
        "buildSourceTestPillElement",
        "renderValidationSummaryBadge",
        "bindStatusChipGroup",
    ):
        assert elem_id in PORTAL_HTML
    for sink in FORBIDDEN_XSS_SINKS:
        assert sink not in PORTAL_HTML

    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    node_exe = shutil.which("node")
    if node_exe:
        proc = subprocess.run(
            [node_exe, "--check", "-"],
            input=m.group(1),
            text=True,
            capture_output=True,
            check=False,
        )
        assert proc.returncode == 0, f"Portal JS syntax error: {proc.stderr}"


def test_server_settings_validator_defaults_and_bounds() -> None:
    defaults = ServerSettings()
    assert defaults.validatorEnabled is True
    assert defaults.validatorWorkers == 2
    assert defaults.validatorHardTimeoutSeconds == 45
    assert defaults.validatorStallThresholdSeconds == 120
    assert defaults.validatorCheckDelayMs == 250

    custom = ServerSettings(
        validatorEnabled=False,
        validatorWorkers=8,
        validatorHardTimeoutSeconds=300,
        validatorStallThresholdSeconds=900,
        validatorCheckDelayMs=5000,
    )
    assert custom.validatorEnabled is False
    assert custom.validatorWorkers == 8

    for bad_kwargs in (
        {"validatorWorkers": 0},
        {"validatorWorkers": 9},
        {"validatorHardTimeoutSeconds": 14},
        {"validatorHardTimeoutSeconds": 301},
        {"validatorStallThresholdSeconds": 29},
        {"validatorStallThresholdSeconds": 901},
        {"validatorCheckDelayMs": -1},
        {"validatorCheckDelayMs": 5001},
    ):
        with pytest.raises(ValidationError):
            ServerSettings(**bad_kwargs)


def test_hard_per_stream_timeout_marks_failed_and_increments_watchdog_timeouts(tmp_path: Path) -> None:
    class _SlowProbeTranscodeManager(TranscodeManager):
        def __init__(self, work_dir: Path) -> None:
            super().__init__(
                work_dir=work_dir,
                ffprobe_path="ffprobe",
                ffmpeg_path="ffmpeg",
                dns_resolver=lambda _: ["93.184.216.34"],
            )

        async def probe_url(
            self,
            url: str,
            settings: ServerSettings | None = None,
            *,
            allow_live_schemes: bool = False,
            http_headers: dict[str, str] | None = None,
        ) -> MediaProbeResult:
            await asyncio.sleep(5.0)
            raise AssertionError("Should have timed out before returning")

    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = _StubResolver(updater)
    tc = _SlowProbeTranscodeManager(tmp_path / "tc")
    validator = CatalogSourceValidator(
        store,
        resolver,
        tc,
        check_delay_seconds=0.0,
        max_concurrency=1,
        hard_timeout_seconds=0.1,
    )
    settings = ServerSettings(allowedDomains=["cdn.example.com"])
    target = ValidationTarget(
        key=compute_validation_key("https://cdn.example.com/hung.mp4"),
        url="https://cdn.example.com/hung.mp4",
        title="Hung Stream",
        list_id="vod-list",
        media_type="video",
        source_kind="manual",
    )
    validator.sync_catalog([target])

    report = asyncio.run(validator.run_batch(settings, max_checks=5))
    assert report == {"checked": 1, "passed": 0, "failed": 1, "skipped": 0}

    fields = validator.get_item_fields("https://cdn.example.com/hung.mp4")
    assert fields["validationStatus"] == "failed"
    assert fields["validationReason"] == "validation timeout after 0.1s"

    status = validator.get_status("all")
    assert status["watchdogTimeouts"] == 1
    assert status["lastError"] == "validation timeout after 0.1s"
    assert status["lastHeartbeatAt"] > 0.0
    assert status["lastCompletedAt"] > 0.0
    assert status["activeWorkers"] == 0


def test_parallel_workers_run_concurrently_without_duplicate_items(tmp_path: Path) -> None:
    class _ConcurrentProbeTranscodeManager(TranscodeManager):
        def __init__(self, work_dir: Path) -> None:
            super().__init__(
                work_dir=work_dir,
                ffprobe_path="ffprobe",
                ffmpeg_path="ffmpeg",
                dns_resolver=lambda _: ["93.184.216.34"],
            )
            self.in_flight = 0
            self.max_in_flight = 0
            self.probed_urls: list[str] = []
            self.observed_active_workers: list[int] = []
            self.validator_ref: CatalogSourceValidator | None = None

        async def probe_url(
            self,
            url: str,
            settings: ServerSettings | None = None,
            *,
            allow_live_schemes: bool = False,
            http_headers: dict[str, str] | None = None,
        ) -> MediaProbeResult:
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
            self.probed_urls.append(url)
            if self.validator_ref is not None:
                self.observed_active_workers.append(self.validator_ref.get_status()["activeWorkers"])
            try:
                await asyncio.sleep(0.06)
                return MediaProbeResult(
                    container="mp4",
                    video_codec="h264",
                    video_profile="High",
                    pix_fmt="yuv420p",
                    width=1280,
                    height=720,
                    audio_codec="aac",
                    audio_channels=2,
                    duration=30.0,
                    audio_streams=(AudioTrackInfo(index=0, codec="aac", lang="en", is_default=True),),
                )
            finally:
                self.in_flight -= 1

    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = _StubResolver(updater)
    tc = _ConcurrentProbeTranscodeManager(tmp_path / "tc")
    validator = CatalogSourceValidator(
        store,
        resolver,
        tc,
        check_delay_seconds=0.0,
        max_concurrency=3,
    )
    tc.validator_ref = validator
    settings = ServerSettings(allowedDomains=["cdn.example.com"], validatorWorkers=3, validatorCheckDelayMs=0)

    targets = [
        ValidationTarget(
            key=compute_validation_key(f"https://cdn.example.com/item-{i}.mp4"),
            url=f"https://cdn.example.com/item-{i}.mp4",
            title=f"Item {i}",
            list_id="parallel-list",
            media_type="video",
            source_kind="manual",
        )
        for i in range(6)
    ]
    validator.sync_catalog(targets)

    report = asyncio.run(validator.run_batch(settings, max_checks=6))
    assert report == {"checked": 6, "passed": 6, "failed": 0, "skipped": 0}
    assert tc.max_in_flight == 3
    assert max(tc.observed_active_workers) == 3
    assert len(tc.probed_urls) == 6
    assert len(set(tc.probed_urls)) == 6

    # Also verify run_forever with live apply_config scaling to 4 workers
    tc2 = _ConcurrentProbeTranscodeManager(tmp_path / "tc2")
    validator2 = CatalogSourceValidator(store, resolver, tc2, check_delay_seconds=0.0, max_concurrency=1)
    tc2.validator_ref = validator2
    more_targets = [
        ValidationTarget(
            key=compute_validation_key(f"https://cdn.example.com/forever-{i}.mp4"),
            url=f"https://cdn.example.com/forever-{i}.mp4",
            title=f"Forever {i}",
            list_id="parallel-list",
            media_type="video",
            source_kind="manual",
        )
        for i in range(8)
    ]
    validator2.sync_catalog(more_targets)
    validator2.apply_config(workers=4, check_delay_ms=0)

    async def _run_forever_briefly() -> None:
        task = asyncio.create_task(validator2.run_forever(lambda: settings, startup_delay=0.0))
        try:
            deadline = time.monotonic() + 3.0
            while len(tc2.probed_urls) < 8 and time.monotonic() < deadline:
                await asyncio.sleep(0.02)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(_run_forever_briefly())
    assert len(tc2.probed_urls) == 8
    assert len(set(tc2.probed_urls)) == 8
    assert tc2.max_in_flight >= 2


def test_watchdog_supervisor_restarts_crashed_and_stalled_tasks(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(validatorWorkers=2, validatorStallThresholdSeconds=30, validatorCheckDelayMs=0))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _StubResolver(updater)
    tc = _StubTranscodeManager(tmp_path / "tc", {})

    async def _exercise_watchdog() -> None:
        runtime = AppRuntime(
            data_dir,
            ytdlp_dir,
            resolver=resolver,
            updater=updater,
            transcode_manager=tc,
            enable_background_tasks=False,
        )
        await runtime.startup()
        try:
            # 1. Crash respawn
            async def _crashing_worker() -> None:
                raise RuntimeError("boom-worker-crash")

            runtime._validator_task = asyncio.create_task(_crashing_worker(), name="crashed-validator")
            await asyncio.sleep(0.02)
            assert runtime._validator_task.done()

            restarted = await runtime._validator_watchdog_step()
            assert restarted is True
            assert runtime.is_validator_task_alive() is True
            st1 = runtime.catalog_validator.get_status()
            assert st1["watchdogRestarts"] == 1
            assert "boom-worker-crash" in st1["lastRestartReason"]
            assert "boom-worker-crash" in st1["lastError"]
            assert st1["lastRestartAt"] > 0.0

            # 2. Stalled heartbeat respawn
            runtime.catalog_validator.apply_config(stall_threshold_seconds=0.1, hard_timeout_seconds=10.0)
            stuck_target = ValidationTarget(
                key="stuck-key-1",
                url="https://cdn.example.com/stuck.mp4",
                title="Stuck Video",
                list_id="vod-list",
                media_type="video",
                source_kind="manual",
            )
            runtime.catalog_validator.sync_catalog([stuck_target])
            runtime.catalog_validator._running = True
            runtime.catalog_validator._active_items["stuck-key-1"] = (
                time.time() - 5.0,
                time.monotonic() - 5.0,
                "Stuck Video",
                "vod-list",
            )
            runtime.catalog_validator._last_heartbeat_at = time.time() - 5.0
            assert runtime.catalog_validator.is_stalled() is True
            assert runtime.catalog_validator.get_status()["loopState"] == "stalled"

            restarted2 = await runtime._validator_watchdog_step()
            assert restarted2 is True
            assert runtime.is_validator_task_alive() is True
            st2 = runtime.catalog_validator.get_status()
            assert st2["watchdogRestarts"] == 2
            assert "stalled" in st2["lastRestartReason"].lower()
            assert st2["stalled"] is False
            assert runtime.catalog_validator._skip_until.get("stuck-key-1", 0.0) > time.time()
        finally:
            await runtime.shutdown()

    asyncio.run(_exercise_watchdog())


def test_internal_validator_api_auth_actions_pause_disabled_and_eta(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            allowedDomains=["cdn.example.com"],
            validatorEnabled=True,
            validatorWorkers=2,
            validatorHardTimeoutSeconds=45,
            validatorStallThresholdSeconds=120,
            validatorCheckDelayMs=0,
        )
    )
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="vod-alpha",
                title="Alpha Catalog",
                kind="manual",
                maxItems=50,
                entries=[
                    ServerListEntrySource(url="https://cdn.example.com/v1.mp4", title="V1", mediaType="video"),
                    ServerListEntrySource(url="https://cdn.example.com/v2.mp4", title="V2", mediaType="video"),
                    ServerListEntrySource(url="https://cdn.example.com/v3.mp4", title="V3", mediaType="video"),
                    ServerListEntrySource(url="https://cdn.example.com/v4.mp4", title="V4", mediaType="video"),
                ],
            )
        ]
    )

    ok_probe = MediaProbeResult(
        container="mp4",
        video_codec="h264",
        video_profile="High",
        pix_fmt="yuv420p",
        width=1280,
        height=720,
        audio_codec="aac",
        audio_channels=2,
        duration=60.0,
        audio_streams=(AudioTrackInfo(index=0, codec="aac", lang="en", is_default=True),),
    )
    probes: dict[str, MediaProbeResult | Exception] = {
        "https://cdn.example.com/v1.mp4": ok_probe,
        "https://cdn.example.com/v2.mp4": TranscodeError("502 Bad Gateway", status_code=502),
        "https://cdn.example.com/v3.mp4": ok_probe,
        "https://cdn.example.com/v4.mp4": ok_probe,
    }

    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _StubResolver(updater)
    tc = _StubTranscodeManager(tmp_path / "tc", probes)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        transcode_manager=tc,
        enable_background_tasks=False,
    )

    expected_keys = {
        "ok",
        "listId",
        "total",
        "passed",
        "failed",
        "waiting",
        "running",
        "taskAlive",
        "enabled",
        "workers",
        "activeWorkers",
        "loopState",
        "paused",
        "stalled",
        "hardTimeoutSeconds",
        "stallThresholdSeconds",
        "checkDelayMs",
        "checksPerMinute",
        "estimatedRemainingSeconds",
        "currentTitle",
        "currentListId",
        "currentStartedAt",
        "currentElapsedSeconds",
        "lastHeartbeatAt",
        "lastCompletedAt",
        "checkedThisSession",
        "cachedTotal",
        "watchdogRestarts",
        "watchdogTimeouts",
        "lastRestartAt",
        "lastRestartReason",
        "lastError",
        "listsBreakdown",
    }

    with TestClient(app, base_url="https://relay.example.com") as client:
        tok = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        hdrs = {"X-VRVideo-Internal-Token": tok}

        # Auth check
        assert client.get("/api/v1/internal/validator").status_code == 403
        assert client.get("/api/v1/internal/validator", headers={"X-VRVideo-Internal-Token": "wrong"}).status_code == 403
        assert client.post("/api/v1/internal/validator", json={"action": "status"}).status_code == 403

        # Unsupported action -> 400
        bad = client.post("/api/v1/internal/validator", headers=hdrs, json={"action": "bogus"})
        assert bad.status_code == 400

        # GET status & contract keys
        st0 = client.get("/api/v1/internal/validator", headers=hdrs)
        assert st0.status_code == 200
        d0 = st0.json()
        assert expected_keys.issubset(d0.keys())
        assert d0["ok"] is True
        assert d0["total"] == 4
        assert d0["waiting"] == 4
        assert d0["loopState"] == "idle"
        assert d0["checksPerMinute"] == 0.0
        assert d0["estimatedRemainingSeconds"] is None
        assert any(row["listId"] == "vod-alpha" and row["title"] == "Alpha Catalog" for row in d0["listsBreakdown"])

        # Sample 2 items -> 1 passed, 1 failed, 2 waiting, non-zero speed & ETA
        smp = client.post(
            "/api/v1/internal/validator",
            headers=hdrs,
            json={"action": "sample", "maxChecks": 2, "listId": "vod-alpha"},
        )
        assert smp.status_code == 200
        sd = smp.json()
        assert sd["ok"] is True
        assert sd["action"] == "sample"
        assert sd["batchReport"] == {"checked": 2, "passed": 1, "failed": 1, "skipped": 0}
        assert sd["passed"] == 1
        assert sd["failed"] == 1
        assert sd["waiting"] == 2
        assert sd["checksPerMinute"] > 0.0
        assert isinstance(sd["estimatedRemainingSeconds"], int)
        assert sd["estimatedRemainingSeconds"] >= 1

        # Pause -> loopState == "paused", estimatedRemainingSeconds is None
        p_resp = client.post("/api/v1/internal/validator", headers=hdrs, json={"action": "pause"})
        assert p_resp.status_code == 200
        pd = p_resp.json()
        assert pd["paused"] is True
        assert pd["loopState"] == "paused"
        assert pd["estimatedRemainingSeconds"] is None

        # Resume
        r_resp = client.post("/api/v1/internal/validator", headers=hdrs, json={"action": "resume"})
        assert r_resp.status_code == 200
        rd = r_resp.json()
        assert rd["paused"] is False
        assert rd["loopState"] == "idle"

        # Recheck-failed: fix v2.mp4 upstream and verify it re-probes specifically the failed item
        probes["https://cdn.example.com/v2.mp4"] = ok_probe
        rc_resp = client.post(
            "/api/v1/internal/validator",
            headers=hdrs,
            json={"action": "recheck-failed", "maxChecks": 25, "listId": "vod-alpha"},
        )
        assert rc_resp.status_code == 200
        rcd = rc_resp.json()
        assert rcd["action"] == "recheck-failed"
        assert rcd["batchReport"]["checked"] == 1
        assert rcd["batchReport"]["passed"] == 1
        assert rcd["batchReport"]["failed"] == 0
        assert rcd["passed"] == 2
        assert rcd["failed"] == 0
        assert rcd["waiting"] == 2

        # Manual restart
        rst = client.post("/api/v1/internal/validator", headers=hdrs, json={"action": "restart"})
        assert rst.status_code == 200
        rstd = rst.json()
        assert rstd["watchdogRestarts"] == 1
        assert rstd["lastRestartReason"] == "manual restart"

        # Disabled state via settings hot-reload
        store.save_settings(
            ServerSettings(
                allowedDomains=["cdn.example.com"],
                validatorEnabled=False,
                validatorWorkers=5,
                validatorHardTimeoutSeconds=60,
                validatorStallThresholdSeconds=180,
                validatorCheckDelayMs=500,
            )
        )
        asyncio.run(app.state.runtime.reload_from_disk())
        dis = client.post("/api/v1/internal/validator", headers=hdrs, json={"action": "status"}).json()
        assert dis["enabled"] is False
        assert dis["loopState"] == "disabled"
        assert dis["workers"] == 5
        assert dis["hardTimeoutSeconds"] == 60
        assert dis["stallThresholdSeconds"] == 180
        assert dis["checkDelayMs"] == 500
        assert dis["estimatedRemainingSeconds"] is None


def test_build_report_formats_redaction_escaping_and_pagination(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = _StubResolver(updater)
    tc = _StubTranscodeManager(tmp_path / "tc", {})
    fixed_now = 1_766_243_500.0  # 2025-12-20T15:11:40Z
    validator = CatalogSourceValidator(
        store,
        resolver,
        tc,
        check_delay_seconds=0.0,
        clock=lambda: fixed_now,
    )
    validator.set_list_metadata(
        {
            "iptv-de": {
                "title": "IPTV Germany",
                "kind": "m3u_catalog",
                "sourceUrl": "https://lists.example.com/de.m3u?token=public-secret-123&format=m3u",
            },
            "private-jf": {
                "title": "Private Jellyfin",
                "kind": "jellyfin",
                "sourceUrl": "https://jf.internal.example.com/Items?api_key=jf-super-secret",
            },
        }
    )

    t1_url = "https://cdn.example.com/live/ch1.m3u8?api_key=secret-key-1"
    t2_url = "https://music.example.com/rest/stream?id=99&u=alice&t=tok1&s=salt1&v=1.16.1&c=vrvideo"
    t3_url = "https://cdn.example.com/live/ch3.m3u8"
    t4_url = "https://cdn.example.com/live/ch4.m3u8"
    t5_url = "https://jf.internal.example.com/Videos/55/stream.mp4?api_key=jf-stream-secret"

    targets = [
        ValidationTarget(
            key=compute_validation_key(t1_url),
            url=t1_url,
            title="Channel | One\nHD",
            list_id="iptv-de",
            media_type="live",
            source_kind="m3u_catalog",
        ),
        ValidationTarget(
            key=compute_validation_key(t2_url),
            url=t2_url,
            title='Radio, "Two"',
            list_id="iptv-de",
            media_type="audio",
            source_kind="subsonic",
        ),
        ValidationTarget(
            key=compute_validation_key(t3_url),
            url=t3_url,
            title="Channel Three",
            list_id="iptv-de",
            media_type="live",
            source_kind="m3u_catalog",
        ),
        ValidationTarget(
            key=compute_validation_key(t4_url),
            url=t4_url,
            title="Channel Four Waiting",
            list_id="iptv-de",
            media_type="live",
            source_kind="m3u_catalog",
        ),
        ValidationTarget(
            key=compute_validation_key(t5_url),
            url=t5_url,
            title="Private Movie",
            list_id="private-jf",
            media_type="video",
            source_kind="jellyfin",
        ),
    ]
    validator.sync_catalog(targets)

    validator._set_record(
        targets[0].key,
        SourceValidationRecord(
            status="failed",
            checked_at=fixed_now - 60,
            has_video=False,
            has_audio=False,
            reason="HTTP 404 | Not Found\nUpstream",
        ),
    )
    validator._set_record(
        targets[1].key,
        SourceValidationRecord(
            status="failed",
            checked_at=fixed_now - 30,
            has_video=False,
            has_audio=False,
            reason="validation timeout after 45s",
        ),
    )
    validator._set_record(
        targets[2].key,
        SourceValidationRecord(
            status="passed",
            checked_at=fixed_now - 10,
            has_video=True,
            has_audio=True,
            video_codec="h264",
            audio_codec="aac",
            reason="",
        ),
    )
    validator._set_record(
        targets[4].key,
        SourceValidationRecord(
            status="failed",
            checked_at=fixed_now - 20,
            has_video=True,
            has_audio=False,
            video_codec="h264",
            reason="Missing audio stream",
        ),
    )

    # 1. Per-list Markdown report: escapes pipes/newlines, redacts secrets, shows public sourceUrl, omits items
    md_rep = validator.build_report("iptv-de", status_filter="failed", report_format="markdown")
    assert md_rep["ok"] is True
    assert md_rep["listId"] == "iptv-de"
    assert md_rep["listTitle"] == "IPTV Germany"
    assert md_rep["status"] == "failed"
    assert md_rep["format"] == "markdown"
    assert md_rep["filename"] == "vrvideo-validator-iptv-de-failed-20251220.md"
    assert md_rep["mimeType"] == "text/markdown; charset=utf-8"
    assert md_rep["summary"] == {"total": 4, "passed": 1, "failed": 2, "waiting": 1}
    assert md_rep["totalMatching"] == 2
    assert md_rep["returnedCount"] == 2
    assert md_rep["truncated"] is False
    assert md_rep["items"] == []
    assert md_rep["reasonBreakdown"] == [
        {"reason": "HTTP 404 | Not Found\nUpstream", "count": 1},
        {"reason": "validation timeout after 45s", "count": 1},
    ]

    md_text = md_rep["content"]
    assert "# VR-Video Catalog Validation Report — IPTV Germany" in md_text
    assert "- **Source URL:** https://lists.example.com/de.m3u?format=m3u" in md_text
    assert "public-secret-123" not in md_text
    assert "secret-key-1" not in md_text
    assert "tok1" not in md_text
    assert "salt1" not in md_text
    assert "alice" not in md_text
    assert "## Failure Summary by Reason" in md_text
    assert "Channel \\| One HD" in md_text
    assert "HTTP 404 \\| Not Found Upstream" in md_text

    # 2. Private server metadata must never leak sourceUrl or api_key
    jf_md = validator.build_report("private-jf", status_filter="failed", report_format="markdown")
    assert "**Source URL:**" not in jf_md["content"]
    assert "jf.internal.example.com/Items" not in jf_md["content"]
    assert "jf-super-secret" not in jf_md["content"]
    assert "jf-stream-secret" not in jf_md["content"]
    assert "https://jf.internal.example.com/videos/55/stream.mp4" in jf_md["content"].lower()

    # 3. CSV report across "all" lists & status="all"
    csv_rep = validator.build_report("all", status_filter="all", report_format="csv")
    assert csv_rep["mimeType"] == "text/csv; charset=utf-8"
    assert csv_rep["filename"] == "vrvideo-validator-all-all-20251220.csv"
    assert csv_rep["summary"] == {"total": 5, "passed": 1, "failed": 3, "waiting": 1}
    assert csv_rep["items"] == []
    rows = list(csv.reader(io.StringIO(csv_rep["content"])))
    assert rows[0] == [
        "list_id",
        "list_title",
        "status",
        "media_type",
        "title",
        "url",
        "reason",
        "video_codec",
        "audio_codec",
        "checked_at_utc",
    ]
    assert len(rows) == 6
    # Deterministic order: failed first (sorted by listId, reason, title), then waiting, then passed
    assert [r[2] for r in rows[1:]] == ["failed", "failed", "failed", "waiting", "passed"]
    assert any(r[4] == 'Radio, "Two"' for r in rows[1:])

    # 4. Status filters passed / waiting
    passed_rep = validator.build_report("iptv-de", status_filter="passed", report_format="json")
    assert passed_rep["totalMatching"] == 1
    assert [item["title"] for item in passed_rep["items"]] == ["Channel Three"]
    assert passed_rep["items"][0]["videoCodec"] == "h264"
    assert passed_rep["items"][0]["audioCodec"] == "aac"

    waiting_rep = validator.build_report("iptv-de", status_filter="waiting", report_format="json")
    assert waiting_rep["totalMatching"] == 1
    assert [item["title"] for item in waiting_rep["items"]] == ["Channel Four Waiting"]
    assert waiting_rep["items"][0]["checkedAtIso"] == ""

    # 5. JSON pagination (limit / offset / truncated) + Markdown truncation notice
    page1 = validator.build_report("all", status_filter="failed", report_format="json", limit=2, offset=0)
    assert page1["totalMatching"] == 3
    assert page1["returnedCount"] == 2
    assert page1["truncated"] is True
    assert len(page1["items"]) == 2
    parsed_json = json.loads(page1["content"])
    assert parsed_json["totalMatching"] == 3
    assert len(parsed_json["items"]) == 2

    page2 = validator.build_report("all", status_filter="failed", report_format="json", limit=2, offset=2)
    assert page2["totalMatching"] == 3
    assert page2["returnedCount"] == 1
    assert page2["truncated"] is False
    assert len(page2["items"]) == 1

    md_trunc = validator.build_report("all", status_filter="failed", report_format="markdown", limit=2, offset=0)
    assert md_trunc["truncated"] is True
    assert "offset=2" in md_trunc["content"]

    # 6. Invalid status_filter / report_format raise ValueError
    with pytest.raises(ValueError):
        validator.build_report("all", status_filter="bogus")
    with pytest.raises(ValueError):
        validator.build_report("all", report_format="xml")


def test_internal_validator_report_endpoints(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(allowedDomains=["cdn.example.com", "lists.example.com"]))
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="public-m3u",
                title="Public M3U",
                kind="m3u_catalog",
                sourceUrl="https://lists.example.com/public.m3u?token=list-secret-999&region=eu",
                maxItems=50,
                entries=[],
            ),
            ServerListSourceConfig(
                id="manual-vod",
                title="Manual VOD",
                kind="manual",
                maxItems=50,
                entries=[
                    ServerListEntrySource(
                        url="https://cdn.example.com/ok.mp4",
                        title="OK Video",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.com/broken.mp4?api_key=leak-me-not",
                        title="Broken | Video",
                        mediaType="video",
                    ),
                ],
            ),
        ]
    )

    ok_probe = MediaProbeResult(
        container="mp4",
        video_codec="h264",
        video_profile="High",
        pix_fmt="yuv420p",
        width=1280,
        height=720,
        audio_codec="aac",
        audio_channels=2,
        duration=60.0,
        audio_streams=(AudioTrackInfo(index=0, codec="aac", lang="en", is_default=True),),
    )
    probes: dict[str, MediaProbeResult | Exception] = {
        "https://cdn.example.com/ok.mp4": ok_probe,
        "https://cdn.example.com/broken.mp4?api_key=leak-me-not": TranscodeError("502 Bad Gateway", status_code=502),
    }

    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _StubResolver(updater)
    tc = _StubTranscodeManager(tmp_path / "tc", probes)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        transcode_manager=tc,
        enable_background_tasks=False,
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        tok = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        hdrs = {"X-VRVideo-Internal-Token": tok}

        # Populate validation records
        val_resp = client.post(
            "/api/v1/internal/validator",
            headers=hdrs,
            json={"action": "sample", "maxChecks": 10, "listId": "manual-vod"},
        )
        assert val_resp.status_code == 200
        assert val_resp.json()["failed"] == 1

        # 1. GET /api/v1/internal/validator/report requires internal token
        assert client.get("/api/v1/internal/validator/report").status_code == 403
        assert (
            client.get(
                "/api/v1/internal/validator/report",
                headers={"X-VRVideo-Internal-Token": "wrong"},
            ).status_code
            == 403
        )

        # 2. Invalid format / status -> 400
        bad_post = client.post(
            "/api/v1/internal/validator",
            headers=hdrs,
            json={"action": "export-report", "reportFormat": "yaml"},
        )
        assert bad_post.status_code == 400

        bad_status_post = client.post(
            "/api/v1/internal/validator",
            headers=hdrs,
            json={"action": "export-report", "reportStatus": "unknown"},
        )
        assert bad_status_post.status_code == 400

        bad_get = client.get(
            "/api/v1/internal/validator/report?format=yaml",
            headers=hdrs,
        )
        assert bad_get.status_code == 400

        # 3. POST export-report (markdown)
        post_rep = client.post(
            "/api/v1/internal/validator",
            headers=hdrs,
            json={
                "action": "export-report",
                "listId": "manual-vod",
                "reportStatus": "failed",
                "reportFormat": "markdown",
                "limit": 100,
                "offset": 0,
            },
        )
        assert post_rep.status_code == 200
        assert post_rep.headers.get("cache-control") == "no-store"
        pdata = post_rep.json()
        assert pdata["ok"] is True
        assert pdata["action"] == "export-report"
        assert pdata["listId"] == "manual-vod"
        assert pdata["listTitle"] == "Manual VOD"
        assert pdata["totalMatching"] == 1
        assert pdata["items"] == []
        assert "leak-me-not" not in pdata["content"]
        assert "Broken \\| Video" in pdata["content"]

        # 4. GET JSON metadata response (download=false) and public sourceUrl redaction
        get_json = client.get(
            "/api/v1/internal/validator/report?listId=manual-vod&status=all&format=json",
            headers=hdrs,
        )
        assert get_json.status_code == 200
        assert get_json.headers.get("cache-control") == "no-store"
        gdata = get_json.json()
        assert gdata["format"] == "json"
        assert gdata["totalMatching"] == 2
        assert len(gdata["items"]) == 2
        assert all("leak-me-not" not in item["url"] for item in gdata["items"])

        pub_md = client.get(
            "/api/v1/internal/validator/report?listId=public-m3u&status=all&format=markdown",
            headers=hdrs,
        )
        assert pub_md.status_code == 200
        pub_content = pub_md.json()["content"]
        assert "https://lists.example.com/public.m3u?region=eu" in pub_content
        assert "list-secret-999" not in pub_content

        # 5. GET attachment download for markdown & csv
        dl_md = client.get(
            "/api/v1/internal/validator/report?listId=manual-vod&status=failed&format=markdown&download=true",
            headers=hdrs,
        )
        assert dl_md.status_code == 200
        assert dl_md.headers["content-type"].startswith("text/markdown")
        assert dl_md.headers["content-disposition"].startswith('attachment; filename="vrvideo-validator-manual-vod-failed-')
        assert dl_md.headers.get("cache-control") == "no-store"
        assert "Broken \\| Video" in dl_md.text

        dl_csv = client.get(
            "/api/v1/internal/validator/report?listId=manual-vod&status=failed&format=csv&download=true",
            headers=hdrs,
        )
        assert dl_csv.status_code == 200
        assert dl_csv.headers["content-type"].startswith("text/csv")
        assert dl_csv.headers["content-disposition"].endswith('.csv"')
        csv_rows = list(csv.reader(io.StringIO(dl_csv.text)))
        assert len(csv_rows) == 2
        assert csv_rows[1][4] == "Broken | Video"
