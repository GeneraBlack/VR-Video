"""Tests for persistent server-list media source validator (video+audio probe) & Web Remote badges."""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.catalog_validator import (
    VALIDATION_CACHE_FILENAME,
    CatalogSourceValidator,
    ValidationTarget,
    canonicalize_validation_url,
    compute_validation_key,
    evaluate_probe_streams,
)
from app.main import create_app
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
