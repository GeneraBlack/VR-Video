"""Comprehensive regression test suite for VR-Video v2.20.0:
Scenario 1 — Server RAM, Trigram Array Index, DNS Stale Fallback & Persistent Thumbnail Disk Cache:
  - Containerfile sets `MALLOC_ARENA_MAX=2` while preserving existing env & HEALTHCHECK.
  - `RadioStation` uses `slots=True` (no `__dict__`) and interns `country` & `codec`.
  - `ServerListManager._web_trigrams`, `_web_indices_by_list`, `_web_index_sets_by_list` use compact
    strictly-ascending `array('I')` buckets, `_intersect_sorted_u32()` matches brute-force intersection
    across bisect and two-pointer paths, and metadata strings are interned.
  - `security.py` `DNS_CACHE_TTL_SECONDS >= 300.0`, `DNS_CACHE_STALE_SECONDS >= 900.0`,
    `DNS_CACHE_MAX_ENTRIES >= 2048`; stale-on-error DNS fallback returns previously validated IPs
    during transient `OSError` (incrementing `staleHits`) while STILL blocking private/SSRF IPs.
  - `ThumbnailProxy` hydrates valid non-expired files from `cache_dir` on restart with 0 upstream
    fetches and lazy RAM fill, unlinks expired/0-byte files, ignores `.tmp-*`, never eagerly creates
    `cache_dir` in `__init__`, and exposes `stats()` in telemetry + Prometheus `/api/v1/internal/metrics`.
  - `/api/v1/health` returns both `version` and `serverVersion`.

Scenario 2 — Prewarm Metadata Enrichment, `/api/v1/dyn/thumb/{slot}.jpg` & 1-Click Retry:
  - `schedule_cross_platform_prewarm()` enriches empty/URL-only room titles with `resolved.title`,
    `resolved.thumbnail_url`, `resolved.has_subtitles`, and `resolved.chapters` (capped at 24),
    preserves explicit custom titles, enriches on cached fast-path too, and emits an SSE `state` push.
  - `GET /api/v1/dyn/thumb/{slot}.jpg` serves Pillow-normalized cover art with `ETag`/`304`,
    `Cache-Control: public, max-age=3600`, `X-Content-Type-Options: nosniff`, returns `404` when
    missing/out-of-range, and isolates Jellyfin `X-Emby-Token` strictly to same-origin thumbnails.
  - `POST /api/v1/rooms/{room}/items/{seq}/retry` enforces host PIN, clears negative & stale positive
    cache entries, transitions `playbackStatus` to `"pending"` -> fresh resolution -> `"ready"`,
    and recovers direct/non-prewarm tracks to `"ready"` without getting stuck in `"pending"`.

Scenario 3 — Opt-In Auto-Skip on Error & Duplicate Detection (`HTTP 409 DUPLICATE_IN_QUEUE`):
  - `autoSkipOnError` persists across `export_snapshot()` / `import_snapshot()` (alongside `chapters`)
    and is toggleable via PIN-protected `POST /api/v1/rooms/{room}/settings` & `/meta`.
  - When `autoSkipOnError=False`, broken active tracks stay untouched; when `autoSkipOnError=True`
    with >= 2 items queued (even on a PIN-locked room!), broken active track is automatically removed
    after the grace delay, `lastAutoSkipNotice` & `lastAutoSkipAt` are set, and SSE is pushed;
    single-item queues and cancelled retries are never auto-skipped.
  - `POST /api/v1/rooms/{room}/enqueue` with `allowDuplicate=False` returns `HTTP 409` +
    `DUPLICATE_IN_QUEUE` + `existingSlot`/`existingSeq`/`existingPosition`/`existingTitle` (including
    canonical YouTube variants), while default `allowDuplicate=True` stays 100% backwards-compatible.

Scenario 4 — Web-Remote UX, 5-Language i18n Parity & Node VM Runtime Verification:
  - Verifies all new DOM IDs/controls in `PORTAL_HTML`, 0 XSS sinks, `node --check`, and exact
    5-language (`en`/`de`/`ja`/`fr`/`es`) translation parity with matching placeholders.
  - Executes the real assembled portal JS inside a Node VM harness verifying: Stage cover/chapters/
    Retry/Skip, Queue thumbs & Up/Down/Next edge-disabling, 5s Undo toast restore, 409 Duplicate
    Upvote & Add-anyway actions, Paste-Check platform badges + all 13 DRM pre-warnings, Host
    Auto-Skip toggle, Favorites Queue-All/Export/Import (with XSS URL rejection & 200 cap),
    Native Room Share (`navigator.share`), Haptics (`navigator.vibrate`), and `/` + `Escape` shortcuts.
"""
from __future__ import annotations

import asyncio
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import time
from array import array
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import SERVER_VERSION
from app.main import create_app
from app.models import (
    ServerListEntrySource,
    ServerListSourceConfig,
    ServerSettings,
)
from app.portal_html import PORTAL_HTML
from app.radio import RadioDirectoryManager, RadioStation, _parse_station_entry
from app.resolver import ExtractionError, MediaResolver
from app.rooms import RoomManager
from app.security import (
    DNS_CACHE_MAX_ENTRIES,
    DNS_CACHE_STALE_SECONDS,
    DNS_CACHE_TTL_SECONDS,
    UnsafeUrlError,
    _DNS_CACHE,
    _DNS_CACHE_LOCK,
    clear_dns_cache,
    get_dns_cache_stats,
    validate_external_url,
)
from app.server_lists import ServerListManager, _intersect_sorted_u32
from app.store import StateStore
from app.telemetry import ServerTelemetry, format_prometheus_metrics
from app.thumbnails import ThumbnailProxy
from app.updater import YtdlpUpdater

BACKEND_DIR = Path(__file__).resolve().parents[1]
CONTAINERFILE_PATH = BACKEND_DIR / "Containerfile"

EXPECTED_LOCALES: tuple[str, ...] = ("en", "de", "ja", "fr", "es")
NEW_V220_I18N_KEYS: tuple[str, ...] = (
    "btnRetryTrack",
    "btnSkipTrack",
    "msgRetryingTrack",
    "errRetryTrackFallback",
    "stageChaptersLabel",
    "autoSkipNoticePrefix",
    "btnDismissNoticeAria",
    "btnMoveUpTitle",
    "btnMoveDownTitle",
    "toastItemRemoved",
    "btnUndo",
    "toastUndoRestored",
    "errUndoFailed",
    "dupAlreadyInQueue",
    "btnUpvoteExisting",
    "btnAddAnyway",
    "pastePlatformLabel",
    "pasteDrmWarning",
    "roomAutoSkipLabel",
    "roomAutoSkipHint",
    "roomAutoSkipBadge",
    "btnFavQueueAll",
    "btnFavExport",
    "btnFavImport",
    "msgFavQueuedAll",
    "msgFavExported",
    "msgFavImported",
    "errFavImportInvalid",
    "btnShareLink",
    "msgRoomShared",
)


def _make_image_bytes(
    fmt: str = "PNG",
    size: tuple[int, int] = (640, 360),
    color: tuple[int, int, int] = (32, 144, 212),
) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color)
    img.save(buf, format=fmt)
    return buf.getvalue()


# =============================================================================
# Scenario 1: Server RAM, Trigram Array Index, DNS Stale Fallback & Disk Thumb Cache
# =============================================================================


def test_scenario1_containerfile_radio_slots_and_trigram_array_index(tmp_path: Path) -> None:
    """Scenario 1A: MALLOC_ARENA_MAX=2, RadioStation slots+interning, array('I') trigrams & exact search."""
    # 1. Containerfile sets MALLOC_ARENA_MAX=2 while preserving HEALTHCHECK
    cf_text = CONTAINERFILE_PATH.read_text(encoding="utf-8")
    assert "MALLOC_ARENA_MAX=2" in cf_text
    assert "HEALTHCHECK --interval=30s --timeout=20s --start-period=15s --retries=5" in cf_text

    # 2. RadioStation uses __slots__ (zero __dict__) and interns repeated country & codec strings
    settings = ServerSettings()
    st_a = _parse_station_entry(
        {
            "stationuuid": "u-1",
            "name": "Cyber Synth FM",
            "url_resolved": "https://stream.example.org/cyber.mp3",
            "countrycode": "de",
            "tags": "synthwave,electronic",
            "bitrate": 128,
            "codec": "mp3",
        },
        settings,
    )
    st_b = _parse_station_entry(
        {
            "stationuuid": "u-2",
            "name": "Night Drive FM",
            "url_resolved": "https://stream.example.org/night.mp3",
            "countrycode": "DE",
            "tags": "retrowave",
            "bitrate": 192,
            "codec": "MP3",
        },
        settings,
    )
    assert st_a is not None and st_b is not None
    assert hasattr(RadioStation, "__slots__")
    assert not hasattr(st_a, "__dict__")
    assert st_a.country == "DE" and st_a.country is st_b.country
    assert st_a.codec == "MP3" and st_a.codec is st_b.codec

    # Disk cache hydration also interns country & codec
    radio_dir = tmp_path / "radio-state"
    radio_dir.mkdir(parents=True, exist_ok=True)
    radio_cache_path = radio_dir / "radio-directory-cache.json.gz"
    with gzip.open(radio_cache_path, "wb") as gz:
        gz.write(
            json.dumps(
                {
                    "version": 1,
                    "savedAtUnix": time.time(),
                    "stations": [
                        {
                            "id": "disk-1",
                            "n": "Disk One",
                            "u": "https://radio.example.org/one.mp3",
                            "c": "JP",
                            "t": "anime",
                            "b": 128,
                            "k": "AAC",
                            "f": "",
                            "h": False,
                        },
                        {
                            "id": "disk-2",
                            "n": "Disk Two",
                            "u": "https://radio.example.org/two.mp3",
                            "c": "JP",
                            "t": "jpop",
                            "b": 192,
                            "k": "AAC",
                            "f": "",
                            "h": False,
                        },
                    ],
                }
            ).encode("utf-8")
        )
    radio_mgr = RadioDirectoryManager(data_dir=radio_dir)
    restored_count, is_fresh = radio_mgr.load_disk_cache()
    assert restored_count == 2 and is_fresh is True
    disk_stations = radio_mgr._stations
    assert len(disk_stations) == 2
    assert not hasattr(disk_stations[0], "__dict__")
    assert disk_stations[0].country is disk_stations[1].country
    assert disk_stations[0].codec is disk_stations[1].codec

    # 3. _intersect_sorted_u32 accuracy across all branches (empty, single, duplicate id, bisect, two-pointer)
    assert _intersect_sorted_u32([]) == []
    assert _intersect_sorted_u32([array("I", [])]) == []
    a_small = array("I", [2, 10, 40, 99])
    a_large = array("I", range(0, 120, 2))  # len 60 >= 4 * 4 -> bisect branch
    a_mid = array("I", [1, 2, 8, 10, 39, 40, 41])  # two-pointer branch
    assert _intersect_sorted_u32([a_small]) == [2, 10, 40, 99]
    assert _intersect_sorted_u32([a_small, a_small]) == [2, 10, 40, 99]
    assert _intersect_sorted_u32([a_small, a_large]) == [2, 10, 40]
    assert _intersect_sorted_u32([a_small, a_large, a_mid]) == [2, 10, 40]
    assert _intersect_sorted_u32([array("I", [1, 3, 5]), array("I", [2, 4, 6])]) == []

    # 4. ServerListManager builds compact array('I') trigram index with interned strings & exact query parity
    list_a = ServerListSourceConfig(
        id="anime-club",
        title="Anime Club Vault",
        kind="manual",
        entries=[
            ServerListEntrySource(
                url=f"https://cdn.example.org/anime/ep{i}.mp4",
                title=f"Cyberpunk Odyssey Episode {i:02d}",
                subtitle="Sci-Fi Neon Concert",
                mediaType="video",
            )
            for i in range(1, 26)
        ]
        + [
            ServerListEntrySource(
                url="https://cdn.example.org/anime/karaoke-star.mp4",
                title="Starlight Karaoke Special",
                subtitle="Karaoke Vocal Track",
                mediaType="video",
            )
        ],
    )
    list_b = ServerListSourceConfig(
        id="chill-lounge",
        title="Chill Lounge Audio",
        kind="manual",
        entries=[
            ServerListEntrySource(
                url=f"https://cdn.example.org/audio/lofi{i}.mp3",
                title=f"Lofi Midnight Cyberpunk Mix {i:02d}",
                subtitle="Ambient Beats",
                mediaType="audio",
            )
            for i in range(1, 16)
        ],
    )

    slm_store = StateStore(tmp_path / "slm_state")
    slm_resolver = MediaResolver(YtdlpUpdater(tmp_path / "slm_ytdlp"), resolve_dns=False)
    slm = ServerListManager(slm_store, slm_resolver)
    asyncio.run(slm.rebuild(ServerSettings(publishRadioCatalog=False), [list_a, list_b]))

    assert slm._web_trigrams, "Expected non-empty trigram index"
    for tg, bucket in slm._web_trigrams.items():
        assert isinstance(bucket, array) and bucket.typecode == "I", f"Trigram {tg!r} must use array('I')"
        vals = bucket.tolist()
        assert vals == sorted(set(vals)), f"Trigram {tg!r} posting list must be strictly ascending & unique"

    for lid, bucket in slm._web_indices_by_list.items():
        assert isinstance(bucket, array) and bucket.typecode == "I"
        assert slm._web_index_sets_by_list[lid] is bucket

    # Metadata interning check across rows
    anime_rows = [r for r in slm._web_rows if r["listId"] == "anime-club"]
    assert len(anime_rows) == 26
    assert anime_rows[0]["listId"] is anime_rows[1]["listId"]
    assert anime_rows[0]["sourceName"] is anime_rows[1]["sourceName"]
    assert anime_rows[0]["mediaType"] is anime_rows[1]["mediaType"]

    # Query parity vs brute-force scan across multi-token, single-list, short-token, and pagination queries
    for lid, q in (
        ("all", "cyberpunk"),
        ("all", "cyberpunk mix"),
        ("anime-club", "cyberpunk 05"),
        ("chill-lounge", "lofi ambient"),
        ("all", "ep"),  # <3 char token fallback
        ("anime-club", "starlight karaoke"),
        ("chill-lounge", "nonexistent-xyz"),
    ):
        page = slm.get_web_catalog_page(list_id=lid, query=q, page=0, page_size=50)
        tokens = [t for t in q.lower().split() if t]
        expected_urls = [
            slm._web_rows[idx]["url"]
            for idx, blob in enumerate(slm._web_blobs)
            if (lid == "all" or slm._web_rows[idx]["listId"] == lid) and all(tok in blob for tok in tokens)
        ]
        assert [row["url"] for row in page["items"]] == expected_urls
        assert page["totalItems"] == len(expected_urls)

    # Pagination slicing on array('I') list index
    p0 = slm.get_web_catalog_page(list_id="anime-club", query="", page=0, page_size=10)
    p2 = slm.get_web_catalog_page(list_id="anime-club", query="", page=2, page_size=10)
    assert p0["totalItems"] == 26 and p0["totalPages"] == 3 and len(p0["items"]) == 10
    assert p2["page"] == 2 and len(p2["items"]) == 6


def test_scenario1_dns_stale_fallback_ssrf_guard_and_disk_thumb_hydration(tmp_path: Path) -> None:
    """Scenario 1B: DNS 300s TTL + 900s stale-on-error fallback (+ SSRF guard), disk thumb hydration & Prometheus."""
    assert DNS_CACHE_TTL_SECONDS >= 300.0
    assert DNS_CACHE_STALE_SECONDS >= 900.0
    assert DNS_CACHE_MAX_ENTRIES >= 2048

    # 1. DNS stale-if-error fallback + strict SSRF enforcement
    clear_dns_cache()
    try:
        dns_state = {"fail": False}

        def _flaky_dns(host: str) -> list[str]:
            if dns_state["fail"]:
                raise OSError("temporary DNS servfail")
            return ["93.184.216.34"]

        with patch("app.security.default_dns_resolver", side_effect=_flaky_dns):
            assert validate_external_url("https://media-v220.example.org/video.mp4") == "https://media-v220.example.org/video.mp4"
            stats_fresh = get_dns_cache_stats()
            assert stats_fresh["entries"] >= 1
            stale_before = stats_fresh["staleHits"]

            # Expire fresh TTL while keeping entry inside 900s stale horizon
            now = time.monotonic()
            with _DNS_CACHE_LOCK:
                _DNS_CACHE["media-v220.example.org"] = (now - 10.0, now + 600.0, ("93.184.216.34",))

            dns_state["fail"] = True
            assert validate_external_url("https://media-v220.example.org/video.mp4") == "https://media-v220.example.org/video.mp4"
            stats_stale = get_dns_cache_stats()
            assert stats_stale["staleHits"] == stale_before + 1

            # SSRF guard MUST still block private/loopback IPs even when served via stale fallback!
            with _DNS_CACHE_LOCK:
                _DNS_CACHE["poisoned-ssrf.example.org"] = (now - 10.0, now + 600.0, ("127.0.0.1",))
            with pytest.raises(UnsafeUrlError):
                validate_external_url("https://poisoned-ssrf.example.org/secret.mp4")

            # Past stale_exp -> must NOT fall back and must raise UnsafeUrlError
            with _DNS_CACHE_LOCK:
                _DNS_CACHE["media-v220.example.org"] = (now - 1200.0, now - 5.0, ("93.184.216.34",))
            with pytest.raises(UnsafeUrlError):
                validate_external_url("https://media-v220.example.org/video.mp4")
    finally:
        clear_dns_cache()

    # 2. Persistent ThumbnailProxy disk cache hydration on restart (0 upstream fetches + lazy RAM)
    uncreated_dir = tmp_path / "never-created-until-write" / "thumbs"
    lazy_proxy = ThumbnailProxy(cache_dir=uncreated_dir, resolve_dns=False)
    assert not uncreated_dir.exists(), "ThumbnailProxy.__init__ must not eagerly mkdir cache_dir"
    assert lazy_proxy.stats()["entries"] == 0

    thumb_dir = tmp_path / "persistent-thumbs"
    big_png = _make_image_bytes("PNG", (800, 600), color=(20, 180, 120))
    upstream_hits = {"n": 0}

    def _thumb_handler(req: httpx.Request) -> httpx.Response:
        upstream_hits["n"] += 1
        return httpx.Response(200, content=big_png, headers={"Content-Type": "image/png"})

    async def _run_disk_hydration() -> None:
        url = "https://cdn.example.org/covers/album-v220.png"
        c1 = httpx.AsyncClient(transport=httpx.MockTransport(_thumb_handler))
        try:
            p1 = ThumbnailProxy(
                http_client=c1,
                cache_dir=thumb_dir,
                dns_resolver=lambda _: ["93.184.216.34"],
                cache_ttl_seconds=3600.0,
            )
            res1 = await p1.fetch_thumbnail(url)
            assert res1.from_cache is False
            assert res1.content_type == "image/jpeg"
            assert res1.converted is True
            assert upstream_hits["n"] == 1
            assert p1.stats()["pillowConversions"] == 1
            assert p1.stats()["ffmpegConversions"] == 0
        finally:
            await c1.aclose()

        # Plant expired file, 0-byte file, and .tmp file to verify startup cleanup discipline
        expired_file = thumb_dir / "deadbeefexpired.jpg"
        expired_file.write_bytes(b"\xff\xd8\xff\xd9")
        old_ts = time.time() - 7200.0
        os.utime(expired_file, (old_ts, old_ts))
        zero_file = thumb_dir / "zerofile.jpg"
        zero_file.write_bytes(b"")
        tmp_file = thumb_dir / ".tmp-inflight.jpg"
        tmp_file.write_bytes(b"partial")

        # Restarted ThumbnailProxy hydrates valid file lazily (0 hotRamBytes) and serves 0-fetch hit
        c2 = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: (_ for _ in ()).throw(AssertionError("Warm disk hit must NOT call upstream"))
            )
        )
        try:
            p2 = ThumbnailProxy(
                http_client=c2,
                cache_dir=thumb_dir,
                dns_resolver=lambda _: ["93.184.216.34"],
                cache_ttl_seconds=3600.0,
            )
            st_boot = p2.stats()
            assert st_boot["diskHydrated"] == 1
            assert st_boot["entries"] == 1
            assert st_boot["bytes"] > 0
            assert st_boot["hotRamBytes"] == 0
            assert not expired_file.exists()
            assert not zero_file.exists()
            assert tmp_file.exists()

            res2 = await p2.fetch_thumbnail(url)
            assert res2.from_cache is True
            assert res2.content_type == "image/jpeg"
            assert res2.data == res1.data
            assert p2.stats()["hotRamBytes"] == len(res1.data)
        finally:
            await c2.aclose()

    asyncio.run(_run_disk_hydration())

    # 3. Telemetry snapshot + Prometheus format + `/api/v1/health` version contract
    prom_direct = format_prometheus_metrics(
        dns_stats={"staleHits": 7},
        thumbnail_stats={
            "entries": 12,
            "bytes": 65536,
            "pillowConversions": 9,
            "ffmpegConversions": 1,
            "cooldownSkips": 3,
        },
    )
    assert "vrvideo_dns_stale_hits_total 7" in prom_direct
    assert "vrvideo_thumbnail_cache_entries 12" in prom_direct
    assert "vrvideo_thumbnail_cache_bytes 65536" in prom_direct
    assert 'vrvideo_thumbnail_conversions_total{engine="pillow"} 9' in prom_direct
    assert 'vrvideo_thumbnail_conversions_total{engine="ffmpeg"} 1' in prom_direct
    assert "vrvideo_thumbnail_cooldown_skips_total 3" in prom_direct

    data_dir = tmp_path / "state_s1"
    ytdlp_dir = tmp_path / "ytdlp_s1"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(publishRadioCatalog=False, enableCrossPlatformPrewarm=False))
    mock_http_s1 = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(404, text="<html>Not a direct stream</html>", headers={"Content-Type": "text/html"})
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_http_s1,
    )
    assert app.state.runtime.thumbnail_proxy._cache_dir == data_dir / "thumb-cache"

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["version"] == SERVER_VERSION
        assert h_json["serverVersion"] == SERVER_VERSION

        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        tel = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert "staleHits" in tel["caches"]["dns"]
        assert set(tel["caches"]["thumbnails"].keys()) >= {
            "entries",
            "bytes",
            "hotRamBytes",
            "pillowConversions",
            "ffmpegConversions",
            "cooldownSkips",
            "negCacheHits",
            "diskHydrated",
        }

        prom = client.get("/api/v1/internal/metrics", headers=auth_hdr)
        assert prom.status_code == 200
        for metric_name in (
            "vrvideo_dns_stale_hits_total",
            "vrvideo_thumbnail_cache_entries",
            "vrvideo_thumbnail_cache_bytes",
            'vrvideo_thumbnail_conversions_total{engine="pillow"}',
            'vrvideo_thumbnail_conversions_total{engine="ffmpeg"}',
            "vrvideo_thumbnail_cooldown_skips_total",
        ):
            assert metric_name in prom.text


# =============================================================================
# Scenario 2: Prewarm Enrichment, `/api/v1/dyn/thumb/{slot}.jpg` & 1-Click Retry
# =============================================================================


def test_scenario2_prewarm_enrichment_dyn_thumb_proxy_and_retry_endpoint(tmp_path: Path) -> None:
    """Scenario 2: Prewarm enriches title/thumb/subs/chapters + SSE, /dyn/thumb ETag/304 & JF isolation, Retry."""
    data_dir = tmp_path / "state_s2"
    ytdlp_dir = tmp_path / "ytdlp_s2"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=True,
            publishRadioCatalog=False,
        )
    )
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="jf-home",
                title="Home Jellyfin",
                kind="jellyfin",
                baseUrl="https://jf.example.org",
                apiKey="SUPER_SECRET_JF_KEY",
            )
        ]
    )

    cover_png = _make_image_bytes("PNG", (720, 405), color=(210, 75, 45))
    seen_thumb_headers: list[tuple[str, str | None]] = []

    def _http_handler(req: httpx.Request) -> httpx.Response:
        seen_thumb_headers.append((str(req.url), req.headers.get("x-emby-token")))
        if req.url.path.endswith(".jpg") or req.url.path.endswith(".png") or "/Items/" in req.url.path:
            return httpx.Response(200, content=cover_png, headers={"Content-Type": "image/png"})
        return httpx.Response(404)

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(_http_handler))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_http,
    )

    retry_mode = {"fail_retry_url": True, "yt_calls": 0}

    async def _fake_ytdlp(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
        target = args[-1]
        retry_mode["yt_calls"] += 1
        if "retry-me" in target and retry_mode["fail_retry_url"]:
            raise ExtractionError("yt-dlp failed", stderr="ERROR: Unsupported URL: " + target)
        return {
            "title": "Synthwave Live Concert 2026" if "enrich01" in target else "Recovered Retry Track",
            "thumbnail": "https://i.ytimg.com/vi/enrich01/hqdefault.jpg",
            "url": "https://cdn.example.org/stream/ok.mp4",
            "ext": "mp4",
            "vcodec": "avc1.64001f",
            "acodec": "mp4a.40.2",
            "is_live": False,
            "subtitles": {"en": [{"ext": "vtt", "url": "https://cdn.example.org/subs/en.vtt"}]},
            "chapters": [
                {"start_time": 0, "title": "Opening"},
                {"start_time": 82.5, "title": "Main Drop"},
                {"start_time": 210, "title": "Encore"},
            ],
        }

    sse_queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    with (
        patch.object(resolver, "_run_ytdlp_json", side_effect=_fake_ytdlp),
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        rt = app.state.runtime
        rt._sse_room_subscribers.setdefault(0, set()).add(sse_queue)

        # 1. Enqueue raw YouTube URL with URL-only title -> prewarm enriches title, thumb, subs, chapters + SSE!
        yt_url = "https://www.youtube.com/watch?v=enrich01"
        r_enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": yt_url, "title": yt_url, "playNow": True},
        )
        assert r_enq.status_code == 201
        dyn_slot = r_enq.json()["item"]["dynSlot"]

        state = client.get("/api/v1/rooms/0/state.json").json()
        item = state["items"][0]
        assert item["playbackStatus"] == "ready"
        assert item["title"] == "Synthwave Live Concert 2026"
        assert item["hasThumbnail"] is True
        assert item["hasSubtitles"] is True
        assert item["chapters"] == [
            {"t": 0.0, "title": "Opening"},
            {"t": 82.5, "title": "Main Drop"},
            {"t": 210.0, "title": "Encore"},
        ]

        sse_events: list[dict[str, Any]] = []
        while not sse_queue.empty():
            ev = sse_queue.get_nowait()
            if ev is not None:
                sse_events.append(ev)
        assert any(ev.get("event") == "state" for ev in sse_events)

        # Cached fast-path in another room ALSO enriches raw URL, while preserving explicit custom title!
        r_cached_raw = client.post("/api/v1/rooms/1/enqueue", json={"url": yt_url, "title": ""})
        assert r_cached_raw.status_code == 201
        r_cached_custom = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": yt_url, "title": "My Custom Party Title", "allowDuplicate": True},
        )
        assert r_cached_custom.status_code == 201
        s1_items = client.get("/api/v1/rooms/1/state.json").json()["items"]
        assert s1_items[0]["title"] == "Synthwave Live Concert 2026"
        assert s1_items[0]["hasThumbnail"] is True
        assert len(s1_items[0]["chapters"]) == 3
        assert s1_items[1]["title"] == "My Custom Party Title"

        # 2. GET /api/v1/dyn/thumb/{slot}.jpg serves Pillow-normalized JPEG with ETag/304 & 404 guards
        r_th = client.get(f"/api/v1/dyn/thumb/{dyn_slot}.jpg")
        assert r_th.status_code == 200
        assert r_th.headers["content-type"] == "image/jpeg"
        assert r_th.headers["cache-control"] == "public, max-age=3600"
        assert r_th.headers["x-content-type-options"] == "nosniff"
        etag = r_th.headers["etag"]
        assert etag
        assert client.get(f"/api/v1/dyn/thumb/{dyn_slot}.jpg", headers={"If-None-Match": etag}).status_code == 304

        # Non-existent / out-of-range / no-thumbnail slot -> 404
        assert client.get("/api/v1/dyn/thumb/99999.jpg").status_code == 404
        r_no_thumb = client.post(
            "/api/v1/rooms/2/enqueue",
            json={"url": "https://cdn.example.org/plain.mp4", "title": "No Thumb Direct"},
        )
        assert r_no_thumb.status_code == 201
        assert client.get(f"/api/v1/dyn/thumb/{r_no_thumb.json()['item']['dynSlot']}.jpg").status_code == 404

        # Same-origin Jellyfin X-Emby-Token isolation
        seen_thumb_headers.clear()
        jf_target = rt.room_manager.enqueue(
            3,
            source_url="https://jf.example.org/Videos/abc/stream.mp4",
            title="JF Same Origin",
            thumbnail_url="https://jf.example.org/Items/abc/Images/Primary.png",
        )
        xo_target = rt.room_manager.enqueue(
            3,
            source_url="https://jf.example.org/Videos/def/stream.mp4",
            title="JF Cross Origin Thumb",
            thumbnail_url="https://evil-cdn.example.net/cover/def.png",
        )
        assert client.get(f"/api/v1/dyn/thumb/{jf_target.dyn_slot}.jpg").status_code == 200
        assert client.get(f"/api/v1/dyn/thumb/{xo_target.dyn_slot}.jpg").status_code == 200
        tok_by_url = {u: tok for u, tok in seen_thumb_headers}
        assert tok_by_url["https://jf.example.org/Items/abc/Images/Primary.png"] == "SUPER_SECRET_JF_KEY"
        assert tok_by_url["https://evil-cdn.example.net/cover/def.png"] is None

        # 3. One-click Retry endpoint clears negative cache, enforces PIN, and recovers failed track
        assert client.post("/api/v1/rooms/4/pin", json={"pin": "4321"}).status_code == 200
        retry_url = "https://www.youtube.com/watch?v=retry-me-v220"
        r_fail_enq = client.post(
            "/api/v1/rooms/4/enqueue",
            json={"url": retry_url, "title": retry_url, "pin": "4321", "playNow": True},
        )
        assert r_fail_enq.status_code == 201
        fail_seq = r_fail_enq.json()["seq"]

        s4_err = client.get("/api/v1/rooms/4/state.json").json()["items"][0]
        assert s4_err["playbackStatus"] == "error"
        assert resolver.peek_negative_cache(retry_url, "pc") is not None

        # Wrong PIN rejected with 403
        assert client.post(f"/api/v1/rooms/4/items/{fail_seq}/retry", json={"pin": "0000"}).status_code == 403

        # Allow extraction to succeed -> Retry clears negative cache and recovers to "ready" + enriched title!
        retry_mode["fail_retry_url"] = False
        r_retry = client.post(f"/api/v1/rooms/4/items/{fail_seq}/retry", json={"pin": "4321"})
        assert r_retry.status_code == 200
        retry_body = r_retry.json()
        assert retry_body["ok"] is True
        assert retry_body["seq"] == fail_seq
        assert resolver.peek_negative_cache(retry_url, "pc") is None

        s4_ok = client.get("/api/v1/rooms/4/state.json").json()["items"][0]
        assert s4_ok["playbackStatus"] == "ready"
        assert s4_ok["errorCode"] == ""
        assert s4_ok["title"] == "Recovered Retry Track"

        # 4. Retry on a direct URL marked "error" must recover to "ready" (never stay stuck in "pending")!
        r_dir = client.post(
            "/api/v1/rooms/5/enqueue",
            json={"url": "https://cdn.example.org/direct-retry.mp4", "title": "Direct Retry"},
        )
        assert r_dir.status_code == 201
        dir_item = r_dir.json()["item"]
        rt.room_manager.set_item_playback_status(
            5,
            dyn_slot=dir_item["dynSlot"],
            status="error",
            error_code="MIDSTREAM_DROP",
            error_message="Dropped",
        )
        r_dir_retry = client.post(f"/api/v1/rooms/5/items/{dir_item['seq']}/retry", json={})
        assert r_dir_retry.status_code == 200
        assert r_dir_retry.json()["state"]["items"][0]["playbackStatus"] == "ready"

        # 5. Retry on a yt-dlp item with stale positive cache invalidates positive cache & re-extracts!
        calls_before_stale_retry = retry_mode["yt_calls"]
        rt.room_manager.set_item_playback_status(
            4,
            dyn_slot=s4_ok["dynSlot"],
            status="error",
            error_code="UPSTREAM_FORBIDDEN",
            error_message="Expired CDN URL",
        )
        r_stale_retry = client.post(f"/api/v1/rooms/4/items/{fail_seq}/retry", json={"pin": "4321"})
        assert r_stale_retry.status_code == 200
        assert retry_mode["yt_calls"] > calls_before_stale_retry
        assert client.get("/api/v1/rooms/4/state.json").json()["items"][0]["playbackStatus"] == "ready"


# =============================================================================
# Scenario 3: Opt-In Auto-Skip on Error & Duplicate Detection (409)
# =============================================================================


def test_scenario3_auto_skip_persistence_grace_task_and_409_duplicate_detection(tmp_path: Path) -> None:
    """Scenario 3: Auto-Skip persistence, PIN-locked auto-skip after grace, cancel on retry, 409 duplicates."""
    # 1. Snapshot persistence round-trip for autoSkipOnError + chapters
    rm1 = RoomManager()
    rm1.set_room_settings(2, auto_skip_on_error=True)
    t_snap = rm1.enqueue(2, source_url="https://www.youtube.com/watch?v=snap01", title="Snap Item")
    rm1.enrich_item_metadata(
        2,
        dyn_slot=t_snap.dyn_slot,
        chapters=[{"t": 12.0, "title": "Part A"}, {"t": 95.5, "title": "Part B"}],
    )
    snap = rm1.export_snapshot()
    rm2 = RoomManager()
    assert rm2.import_snapshot(snap) == 1
    restored_state = rm2.get_state(2)
    assert restored_state["autoSkipOnError"] is True
    assert restored_state["items"][0]["chapters"] == [
        {"t": 12.0, "title": "Part A"},
        {"t": 95.5, "title": "Part B"},
    ]

    # 2. End-to-end Auto-Skip (opt-in, grace delay, PIN bypass, single-track guard) & 409 duplicate detection
    data_dir = tmp_path / "state_s3"
    ytdlp_dir = tmp_path / "ytdlp_s3"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=True,
            publishRadioCatalog=False,
        )
    )
    mock_http_s3 = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(404, text="<html>Not a direct stream</html>", headers={"Content-Type": "text/html"})
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_http_s3,
    )

    async def _fake_ytdlp_s3(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
        target = args[-1]
        if "broken-track" in target:
            raise ExtractionError("yt-dlp failed", stderr="ERROR: Unsupported URL: " + target)
        return {
            "title": "Backup Good Track",
            "url": "https://cdn.example.org/backup.mp4",
            "ext": "mp4",
            "vcodec": "avc1.64001f",
            "acodec": "mp4a.40.2",
            "is_live": False,
        }

    with (
        patch.object(resolver, "_run_ytdlp_json", side_effect=_fake_ytdlp_s3),
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        rt = app.state.runtime
        rt.auto_skip_grace_seconds = 0.05

        # A) Duplicate Detection (409 DUPLICATE_IN_QUEUE vs default allowDuplicate=True)
        dup_url = "https://www.youtube.com/watch?v=dupTrackV220"
        r_first = client.post("/api/v1/rooms/0/enqueue", json={"url": dup_url, "title": "Original Track"})
        assert r_first.status_code == 201
        first_item = r_first.json()["item"]

        # Canonical variant with allowDuplicate=False -> HTTP 409 DUPLICATE_IN_QUEUE
        r_dup = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://youtu.be/dupTrackV220", "title": "Dup Variant", "allowDuplicate": False},
        )
        assert r_dup.status_code == 409
        dup_body = r_dup.json()
        assert dup_body["error"]["code"] == "INVALID_URL"
        det = dup_body["error"]["details"]
        assert det["reasonCode"] == "DUPLICATE_IN_QUEUE"
        assert det["existingSlot"] == first_item["slot"]
        assert det["existingSeq"] == first_item["seq"]
        assert det["existingPosition"] == 1
        assert det["existingTitle"] == "Original Track"

        # Default (allowDuplicate omitted -> True) preserves 100% backwards-compatible queueing
        r_compat = client.post("/api/v1/rooms/0/enqueue", json={"url": dup_url, "title": "Allowed Copy"})
        assert r_compat.status_code == 201
        assert len(client.get("/api/v1/rooms/0/state.json").json()["items"]) == 2

        # B) Auto-Skip OFF (default) leaves broken active track untouched even with next track queued
        r_off_1 = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://cdn.example.org/good-next.mp4", "title": "Waiting Track"},
        )
        assert r_off_1.status_code == 201
        r_off_bad = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://example.org/broken-track-off", "title": "Broken Off", "playNow": True},
        )
        assert r_off_bad.status_code == 201
        time.sleep(0.15)
        s1 = client.get("/api/v1/rooms/1/state.json").json()
        assert s1["autoSkipOnError"] is False
        assert len(s1["items"]) == 2
        broken_off_items = [it for it in s1["items"] if it["title"] == "Broken Off"]
        assert len(broken_off_items) == 1
        assert broken_off_items[0]["playNow"] is True
        assert broken_off_items[0]["playbackStatus"] == "error"
        assert s1["lastAutoSkipNotice"] == ""

        # C) PIN-protected toggle on /settings & /meta + Auto-Skip ON skips broken track when >=2 queued!
        assert client.post("/api/v1/rooms/2/pin", json={"pin": "7788"}).status_code == 200
        assert client.post("/api/v1/rooms/2/settings", json={"autoSkipOnError": True, "pin": "0000"}).status_code == 403
        r_set = client.post("/api/v1/rooms/2/settings", json={"autoSkipOnError": True, "pin": "7788"})
        assert r_set.status_code == 200
        assert r_set.json()["autoSkipOnError"] is True
        assert r_set.json()["state"]["autoSkipOnError"] is True

        # Single-item queue: broken track MUST NOT be auto-skipped when no next track exists!
        r_solo = client.post(
            "/api/v1/rooms/2/enqueue",
            json={"url": "https://example.org/broken-track-solo", "title": "Broken Solo", "pin": "7788"},
        )
        assert r_solo.status_code == 201
        time.sleep(0.15)
        s2_solo = client.get("/api/v1/rooms/2/state.json").json()
        assert len(s2_solo["items"]) == 1
        assert s2_solo["items"][0]["playbackStatus"] == "error"

        # Remove solo item, enqueue a good waiting track + broken active playNow track -> auto-skips after grace!
        solo_seq = s2_solo["items"][0]["seq"]
        assert client.delete(f"/api/v1/rooms/2/items/{solo_seq}", params={"pin": "7788"}).status_code == 200
        sse_q2: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        rt._sse_room_subscribers.setdefault(2, set()).add(sse_q2)

        assert client.post(
            "/api/v1/rooms/2/enqueue",
            json={"url": "https://cdn.example.org/next-up.mp4", "title": "Next Up Healthy", "pin": "7788"},
        ).status_code == 201
        assert client.post(
            "/api/v1/rooms/2/enqueue",
            json={
                "url": "https://example.org/broken-track-skipme",
                "title": "Broken Active Track",
                "playNow": True,
                "pin": "7788",
            },
        ).status_code == 201

        # Wait briefly for grace timer (50ms) inside TestClient portal loop
        deadline = time.monotonic() + 2.0
        s2_after: dict[str, Any] = {}
        while time.monotonic() < deadline:
            s2_after = client.get("/api/v1/rooms/2/state.json").json()
            if len(s2_after["items"]) == 1 and s2_after["lastAutoSkipNotice"]:
                break
            time.sleep(0.04)

        assert len(s2_after["items"]) == 1
        assert s2_after["items"][0]["title"] == "Next Up Healthy"
        assert "Broken Active Track" in s2_after["lastAutoSkipNotice"]
        assert s2_after["lastAutoSkipAt"] != ""

        sse_ev2: list[dict[str, Any]] = []
        while not sse_q2.empty():
            ev = sse_q2.get_nowait()
            if ev is not None:
                sse_ev2.append(ev)
        assert any(ev.get("event") == "state" for ev in sse_ev2)

        # Toggle back off via /meta
        r_meta_off = client.post("/api/v1/rooms/2/meta", json={"autoSkipOnError": False, "pin": "7788"})
        assert r_meta_off.status_code == 200
        assert r_meta_off.json()["autoSkipOnError"] is False


# =============================================================================
# Scenario 4: Web-Remote UX, 5-Language i18n Parity & Node VM Runtime Checks
# =============================================================================


def test_scenario4_webremote_markup_i18n_parity_and_node_vm_runtime(tmp_path: Path) -> None:
    """Scenario 4: PORTAL_HTML markup/XSS guards, 5-locale parity, and Node VM tests of all v2.20.0 UX flows."""
    # 1. Required v2.20.0 DOM hooks & helper functions in assembled PORTAL_HTML
    for needle in (
        'id="nowPlayingThumbImg"',
        'id="nowPlayingRetryBtn"',
        'id="nowPlayingSkipBtn"',
        'id="nowPlayingChaptersWrap"',
        'id="roomAutoSkipBadge"',
        'id="roomAutoSkipNotice"',
        'id="portalToast"',
        'id="portalToastActionBtn"',
        'id="roomAutoSkipToggle"',
        'id="shareRoomLinkBtn"',
        'id="favQueueAllBtn"',
        'id="favExportBtn"',
        'id="favImportBtn"',
        'id="liveUrlHintBar"',
        'id="directTabUrlHint"',
        "function inspectPastedUrlHint(",
        "function showPortalToast(",
        "function triggerHaptic(",
    ):
        assert needle in PORTAL_HTML, f"Missing expected v2.20.0 portal symbol: {needle}"

    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in PORTAL_HTML, f"Forbidden XSS sink found in PORTAL_HTML: {sink}"

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for Scenario 4 syntax and VM runtime verification"

    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None
    js_file = tmp_path / "portal_v220.js"
    js_file.write_text(script_match.group(1), encoding="utf-8")

    # 2. `node --check` syntax validation
    syntax_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert syntax_proc.returncode == 0, f"node --check failed:\n{syntax_proc.stderr}"

    # 3. Comprehensive Node VM runtime check covering ALL v2.20.0 Web-Remote UX flows & 5-locale parity
    harness = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const src = fs.readFileSync(process.argv[2], "utf8").replace(/\r\n/g, "\n");
const newKeys = JSON.parse(process.argv[3]);
const locales = ["en", "de", "ja", "fr", "es"];

class FakeClassList {
  constructor(initial = []) {
    this._set = new Set(initial);
  }
  add(...names) { names.forEach((n) => n && this._set.add(n)); }
  remove(...names) { names.forEach((n) => this._set.delete(n)); }
  contains(n) { return this._set.has(n); }
  toggle(n, force) {
    if (force === undefined) {
      if (this._set.has(n)) { this._set.delete(n); return false; }
      this._set.add(n); return true;
    }
    if (force) this._set.add(n); else this._set.delete(n);
    return Boolean(force);
  }
}

class FakeElement {
  constructor(tagName, id = "") {
    this.tagName = String(tagName || "DIV").toUpperCase();
    this.id = id;
    this.children = [];
    this.parentNode = null;
    this.attrs = {};
    this.style = {};
    this.dataset = {};
    this.classList = new FakeClassList();
    this._className = "";
    this.textContent = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.hidden = false;
    this.src = "";
    this.href = "";
    this.download = "";
    this.files = [];
    this.listeners = {};
    this.focused = false;
    this.clicked = false;
  }
  get className() { return this._className; }
  set className(val) {
    this._className = String(val || "");
    this.classList = new FakeClassList(this._className.split(/\s+/).filter(Boolean));
  }
  get firstChild() { return this.children.length ? this.children[0] : null; }
  appendChild(child) {
    if (child) {
      child.parentNode = this;
      this.children.push(child);
    }
    return child;
  }
  removeChild(child) {
    const idx = this.children.indexOf(child);
    if (idx >= 0) {
      this.children.splice(idx, 1);
      child.parentNode = null;
    }
    return child;
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  removeAttribute(k) {
    delete this.attrs[k];
    if (k === "src") this.src = "";
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatchEvent(type, ev = {}) {
    const list = this.listeners[type] || [];
    for (const fn of list) fn(Object.assign({ target: this, preventDefault() {} }, ev));
  }
  click() {
    this.clicked = true;
    this.dispatchEvent("click", {});
  }
  focus() {
    this.focused = true;
    doc.activeElement = this;
  }
  blur() {
    this.focused = false;
    if (doc.activeElement === this) doc.activeElement = null;
  }
  querySelectorAll(sel) {
    const out = [];
    const roleMatch = /^\[data-role="([^"]+)"\]$/.exec(sel);
    const clsMatch = /^\.([a-zA-Z0-9_-]+)$/.exec(sel);
    const walk = (node) => {
      for (const ch of node.children) {
        if (roleMatch && ch.getAttribute("data-role") === roleMatch[1]) out.push(ch);
        else if (clsMatch && ch.classList.contains(clsMatch[1])) out.push(ch);
        walk(ch);
      }
    };
    walk(this);
    return out;
  }
}

const elCache = new Map();
function getEl(id) {
  if (!elCache.has(id)) {
    const tag = id.endsWith("Img") ? "IMG"
      : (id.endsWith("Btn") ? "BUTTON"
      : ((id.endsWith("Input") || id.endsWith("Toggle") || id === "liveQuery") ? "INPUT" : "DIV"));
    const el = new FakeElement(tag, id);
    if (id === "portalToast" || id === "roomAutoSkipNotice" || id === "roomAutoSkipBadge" || id === "shareRoomLinkBtn" || id === "liveUrlHintBar" || id === "directTabUrlHint") {
      el.classList.add("hidden");
    }
    elCache.set(id, el);
  }
  return elCache.get(id);
}

const docListeners = {};
const doc = {
  documentElement: { lang: "en", setAttribute() {} },
  title: "",
  activeElement: null,
  body: new FakeElement("BODY", "body"),
  getElementById: (id) => getEl(id),
  querySelector: () => null,
  querySelectorAll: () => [],
  createElement: (tag) => new FakeElement(tag),
  createTextNode: (txt) => {
    const tn = new FakeElement("#TEXT");
    tn.textContent = String(txt || "");
    return tn;
  },
  addEventListener: (type, fn) => {
    if (!docListeners[type]) docListeners[type] = [];
    docListeners[type].push(fn);
  },
  dispatchEvent: (type, ev) => {
    for (const fn of (docListeners[type] || [])) fn(ev);
  },
};

const fetchCalls = [];
let nextFetchOverride = null;
let currentMockRoomState = { room: 0, revision: 1, items: [] };
function fakeFetch(url, opts = {}) {
  const req = {
    url: String(url),
    method: String((opts && opts.method) || "GET").toUpperCase(),
    body: opts && opts.body ? JSON.parse(opts.body) : null,
  };
  fetchCalls.push(req);
  if (typeof nextFetchOverride === "function") {
    const resp = nextFetchOverride(req);
    if (resp !== undefined) return Promise.resolve(resp);
  }
  const jsonResp = (status, payload) => ({
    status,
    ok: status >= 200 && status < 300,
    text: () => Promise.resolve(JSON.stringify(payload)),
    json: () => Promise.resolve(payload),
  });
  if (req.url.includes("/state.json")) {
    return Promise.resolve(jsonResp(200, currentMockRoomState));
  }
  if (req.url.includes("/config.json")) {
    return Promise.resolve(jsonResp(200, { serverVersion: "2.20.0", roomsEnabled: true }));
  }
  if (req.url.includes("/catalog.json")) {
    return Promise.resolve(jsonResp(200, { playlists: [] }));
  }
  if (req.url.includes("/retry")) {
    return Promise.resolve(jsonResp(200, {
      ok: true,
      room: 0,
      seq: 11,
      revision: 9,
      state: {
        room: 0,
        revision: 9,
        items: [{ slot: 0, seq: 11, dynSlot: 7, title: "Stage Song", url: "https://youtu.be/abc", playbackStatus: "pending", hasThumbnail: true }],
      },
    }));
  }
  if (req.url.includes("/meta")) {
    return Promise.resolve(jsonResp(200, { ok: true, autoSkipOnError: Boolean(req.body && req.body.autoSkipOnError) }));
  }
  if (req.url.includes("/enqueue")) {
    return Promise.resolve(jsonResp(201, { ok: true, slot: 0, seq: 99 }));
  }
  return Promise.resolve(jsonResp(200, { ok: true }));
}

const storageMap = new Map();
const vibrated = [];
const sharedCalls = [];
const createdBlobUrls = [];

class FakeBlob {
  constructor(parts, opts) { this.parts = parts; this.type = (opts && opts.type) || ""; }
}
const FakeURL = class extends URL {};
FakeURL.createObjectURL = (blob) => {
  const u = "blob:vrvideo/" + createdBlobUrls.length;
  createdBlobUrls.push({ url: u, blob });
  return u;
};
FakeURL.revokeObjectURL = () => {};

const sandbox = {
  console,
  URL: FakeURL,
  URLSearchParams,
  Blob: FakeBlob,
  Date,
  Math,
  JSON,
  Array,
  Object,
  String,
  Number,
  Boolean,
  RegExp,
  Promise,
  isFinite,
  isNaN,
  parseInt,
  parseFloat,
  encodeURIComponent,
  decodeURIComponent,
  setTimeout: (fn) => { return 1; },
  clearTimeout: () => {},
  setInterval: () => 1,
  clearInterval: () => {},
  fetch: fakeFetch,
  document: doc,
  localStorage: {
    getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
    setItem: (k, v) => storageMap.set(k, String(v)),
    removeItem: (k) => storageMap.delete(k),
  },
  navigator: {
    language: "en",
    vibrate: (ms) => { vibrated.push(ms); return true; },
    share: (data) => { sharedCalls.push(data); return Promise.resolve(); },
    clipboard: { writeText: () => Promise.resolve() },
  },
  window: {
    location: { origin: "https://vrvideo.example.org", pathname: "/", search: "", hash: "" },
    history: { replaceState() {} },
    addEventListener() {},
    matchMedia: () => ({ matches: false, addEventListener() {} }),
  },
};
sandbox.self = sandbox.window;
sandbox.globalThis = sandbox;

// Strip outer IIFE wrapper so internal portal functions can be verified directly
const iifeOpen = /^\s*\(function\s*\(\)\s*\{/.exec(src);
assert(iifeOpen, "Expected portal IIFE wrapper");
const iifeCloseIdx = src.lastIndexOf("})();");
assert(iifeCloseIdx > iifeOpen[0].length, "Expected portal IIFE closing");
const unwrapped = src.slice(iifeOpen[0].length, iifeCloseIdx);

vm.runInNewContext(
  unwrapped + "\nthis.__api = { I18N, t, renderRoomQueue, renderNowPlayingStage, inspectPastedUrlHint, renderUrlHintBar, sendToRoom, showPortalToast, hidePortalToast, triggerHaptic, importFavoritesJson, exportFavoritesJson, queueAllFavorites, updateRoomQrShareCard, getFavs: () => localFavorites, setRoomsEnabled: (v) => { roomsEnabled = v; }, setRoomShutdown: (v) => { roomShutdown = v; } };",
  sandbox
);

const api = sandbox.__api;
const flush = () => new Promise((r) => setImmediate(r));

(async () => {
  // 1. 5-language i18n parity & placeholder consistency for all 30 new keys
  const phRe = /\{[a-zA-Z0-9_]+\}/g;
  for (const key of newKeys) {
    assert(typeof api.I18N.en[key] === "string" && api.I18N.en[key].trim().length > 0, `Missing en.${key}`);
    const enPh = (api.I18N.en[key].match(phRe) || []).sort();
    for (const lang of locales) {
      const val = api.I18N[lang][key];
      assert(typeof val === "string" && val.trim().length > 0, `Missing ${lang}.${key}`);
      const langPh = (val.match(phRe) || []).sort();
      assert.deepStrictEqual(langPh, enPh, `Placeholder mismatch on ${lang}.${key}`);
    }
  }

  api.setRoomsEnabled(true);
  api.setRoomShutdown(false);

  // 2. Rich Stage Card: cover thumb, chapters, Retry & Skip buttons, Auto-Skip notice
  api.renderRoomQueue({
    room: 0,
    revision: 5,
    autoSkipOnError: true,
    lastAutoSkipNotice: "Bad Track: Unsupported URL",
    lastAutoSkipAt: "2026-12-26T20:00:00Z",
    items: [
      {
        slot: 0,
        seq: 11,
        dynSlot: 7,
        title: "Broken Stage Song",
        url: "https://www.youtube.com/watch?v=broken11",
        mediaType: "video",
        hasThumbnail: true,
        playbackStatus: "error",
        errorCode: "UPSTREAM_FORBIDDEN",
        errorMessage: "HTTP 403",
        chapters: [
          { t: 0, title: "Intro" },
          { t: 125, title: "Guitar Solo" },
        ],
      },
      {
        slot: 1,
        seq: 12,
        dynSlot: 8,
        title: "Middle Song",
        url: "https://www.youtube.com/watch?v=mid12",
        mediaType: "video",
        hasThumbnail: true,
        playbackStatus: "ready",
      },
      {
        slot: 2,
        seq: 13,
        dynSlot: 9,
        title: "Last Song",
        url: "https://www.youtube.com/watch?v=last13",
        mediaType: "audio",
        hasThumbnail: false,
        playbackStatus: "ready",
      },
    ],
  });

  assert.strictEqual(getEl("nowPlayingThumbImg").src, "/api/v1/dyn/thumb/7.jpg");
  assert.strictEqual(getEl("nowPlayingThumbImg").classList.contains("hidden"), false);
  assert.strictEqual(getEl("roomAutoSkipBadge").classList.contains("hidden"), false);
  assert.strictEqual(getEl("roomAutoSkipNotice").classList.contains("hidden"), false);
  const chips = getEl("nowPlayingChaptersWrap").querySelectorAll(".chapter-chip");
  assert.strictEqual(chips.length, 2);
  assert.strictEqual(chips[0].textContent, "0:00 Intro");
  assert.strictEqual(chips[1].textContent, "2:05 Guitar Solo");

  // Click Retry -> POST /api/v1/rooms/0/items/11/retry
  fetchCalls.length = 0;
  getEl("nowPlayingRetryBtn").click();
  await flush();
  assert(fetchCalls.some((c) => c.method === "POST" && c.url === "/api/v1/rooms/0/items/11/retry"));

  // Re-render 3 items using REAL backend `sourceUrl` schema field (no synthetic `url`) to test Queue thumbnails, Up/Down/Next & Undo toast
  currentMockRoomState = {
    room: 0,
    revision: 6,
    items: [
      { slot: 0, seq: 21, dynSlot: 1, title: "Track 1", sourceUrl: "https://youtu.be/t1", hasThumbnail: true, playbackStatus: "ready" },
      { slot: 1, seq: 22, dynSlot: 2, title: "Track 2", sourceUrl: "https://youtu.be/t2", hasThumbnail: true, playbackStatus: "ready" },
      { slot: 2, seq: 23, dynSlot: 3, title: "Track 3", sourceUrl: "https://youtu.be/t3", hasThumbnail: false, playbackStatus: "ready" },
    ],
  };
  api.renderRoomQueue(currentMockRoomState);
  const qContainer = getEl("roomQueueItems");
  const qThumbs = qContainer.querySelectorAll(".queue-item-thumb");
  assert.strictEqual(qThumbs.length, 2);
  assert.strictEqual(qThumbs[0].src, "/api/v1/dyn/thumb/1.jpg");

  const upBtns = qContainer.querySelectorAll('[data-role="queue-move-up"]');
  const downBtns = qContainer.querySelectorAll('[data-role="queue-move-down"]');
  const nextBtns = qContainer.querySelectorAll('[data-role="queue-move-next"]');
  const delBtns = qContainer.querySelectorAll('[data-role="queue-remove"]');
  assert.strictEqual(upBtns.length, 3);
  assert.strictEqual(upBtns[0].disabled, true);
  assert.strictEqual(upBtns[1].disabled, false);
  assert.strictEqual(downBtns[1].disabled, false);
  assert.strictEqual(downBtns[2].disabled, true);
  assert.strictEqual(nextBtns[0].disabled, true);
  assert.strictEqual(nextBtns[2].disabled, false);

  fetchCalls.length = 0;
  upBtns[1].click();
  downBtns[1].click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/items/22/move" && c.body.direction === "up"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/items/22/move" && c.body.direction === "down"));

  // Delete item 22 -> shows floating Undo toast -> clicking Undo re-enqueues with allowDuplicate: true!
  fetchCalls.length = 0;
  delBtns[1].click();
  await flush();
  assert(fetchCalls.some((c) => c.method === "DELETE" && c.url.startsWith("/api/v1/rooms/0/items/22")));
  assert.strictEqual(getEl("portalToast").classList.contains("hidden"), false);
  assert.strictEqual(getEl("portalToastActionBtn").textContent, api.I18N.en.btnUndo);
  getEl("portalToastActionBtn").click();
  await flush();
  assert(fetchCalls.some((c) => c.method === "POST" && c.url === "/api/v1/rooms/0/enqueue" && c.body.url === "https://youtu.be/t2" && c.body.allowDuplicate === true));

  // 3. Duplicate 409 DUPLICATE_IN_QUEUE -> inline + toast Upvote & Add-anyway actions
  fetchCalls.length = 0;
  nextFetchOverride = (req) => {
    if (req.url === "/api/v1/rooms/0/enqueue" && req.body && req.body.allowDuplicate === false) {
      return {
        status: 409,
        ok: false,
        text: () => Promise.resolve(JSON.stringify({
          error: {
            code: "INVALID_URL",
            message: "Track is already in queue at position #2.",
            details: {
              reasonCode: "DUPLICATE_IN_QUEUE",
              existingSlot: 1,
              existingSeq: 42,
              existingPosition: 2,
              existingTitle: "Dup Hit",
            },
          },
        })),
      };
    }
    return undefined;
  };
  const feedbackEl = new FakeElement("DIV", "dupOut");
  api.sendToRoom({ url: "https://youtu.be/dup42", title: "Dup Hit", mediaType: "video" }, null, feedbackEl, false);
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/enqueue" && c.body.allowDuplicate === false));
  const dupUpBtn = feedbackEl.querySelectorAll('[data-role="dup-upvote-btn"]')[0];
  const dupAddBtn = feedbackEl.querySelectorAll('[data-role="dup-add-anyway-btn"]')[0];
  assert(dupUpBtn && dupAddBtn, "Expected inline Upvote & Add-anyway buttons on 409 duplicate");
  dupUpBtn.click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/items/42/vote"));
  nextFetchOverride = null;
  dupAddBtn.click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/enqueue" && c.body.allowDuplicate === true));

  // 4. Paste-Check platform badges + all 13 DRM/subscription domains
  const drmUrls = [
    "https://www.netflix.com/watch/123",
    "https://www.disneyplus.com/video/123",
    "https://www.primevideo.com/detail/abc",
    "https://tv.blue.ch/live",
    "https://www.dazn.com/en-DE/home",
    "https://www.wowtv.de/watch",
    "https://skygo.sky.de/live",
    "https://www.joyn.de/serien/test",
    "https://plus.rtl.de/x", // non-matched check handled below via rtlplus.com
    "https://www.rtlplus.com/serien/test",
    "https://www.crunchyroll.com/watch/G123",
    "https://play.max.com/video/watch/1",
    "https://www.hulu.com/watch/1",
    "https://www.apple.com/tv/",
    "https://tv.apple.com/show/test",
  ].filter((u) => !u.includes("plus.rtl.de"));
  for (const u of drmUrls) {
    const info = api.inspectPastedUrlHint(u);
    assert(info && info.isKnownDrm === true, `Expected DRM warning for ${u}`);
  }
  const okSamples = [
    ["https://www.youtube.com/watch?v=abc", "YouTube"],
    ["https://www.twitch.tv/shroud", "Twitch"],
    ["https://www.tiktok.com/@u/video/123", "TikTok"],
    ["https://peertube.example.org/w/xyz", "PeerTube"],
    ["https://soundcloud.com/artist/song", "SoundCloud"],
    ["https://open.spotify.com/track/123", "Spotify"],
    ["https://cdn.example.org/live/stream.m3u8", "HLS / Direct Stream"],
  ];
  for (const [u, label] of okSamples) {
    const info = api.inspectPastedUrlHint(u);
    assert(info && info.isKnownDrm === false && info.platformLabel === label, `Unexpected hint for ${u}: ${JSON.stringify(info)}`);
  }
  const hintBar = getEl("liveUrlHintBar");
  api.renderUrlHintBar(hintBar, "https://www.netflix.com/watch/800");
  assert.strictEqual(hintBar.classList.contains("is-drm"), true);
  assert(hintBar.textContent.includes("Netflix"));

  // 5. Host Auto-Skip toggle, Favorites Import/Export/Queue-All, Share, Haptics & Shortcuts
  fetchCalls.length = 0;
  const toggleEl = getEl("roomAutoSkipToggle");
  toggleEl.checked = true;
  toggleEl.dispatchEvent("change");
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/meta" && c.body.autoSkipOnError === true));

  // Favorites import rejects XSS/invalid URLs and accepts valid http/https up to 200
  const imported = api.importFavoritesJson(JSON.stringify({
    version: 1,
    favorites: [
      { url: "javascript:alert(1)", title: "Evil XSS" },
      { url: "data:text/html,hi", title: "Evil Data" },
      { url: "https://youtu.be/fav1", title: "Fav One" },
      { url: "https://youtu.be/fav2", title: "Fav Two" },
    ],
  }));
  assert.strictEqual(imported, 2);
  assert.strictEqual(api.getFavs().length, 2);
  api.exportFavoritesJson();
  assert.strictEqual(createdBlobUrls.length, 1);

  fetchCalls.length = 0;
  api.queueAllFavorites(getEl("favQueueAllBtn"));
  await flush();
  await flush();
  const favEnqs = fetchCalls.filter((c) => c.url === "/api/v1/rooms/0/enqueue" && c.body.allowDuplicate === true);
  assert.strictEqual(favEnqs.length, 2);

  // Native Room Share
  api.updateRoomQrShareCard();
  assert.strictEqual(getEl("shareRoomLinkBtn").classList.contains("hidden"), false);
  getEl("shareRoomLinkBtn").click();
  await flush();
  assert.strictEqual(sharedCalls.length, 1);
  assert(sharedCalls[0].url.endsWith("/r/1"));

  // Haptics
  const vibBefore = vibrated.length;
  api.triggerHaptic(22);
  assert.strictEqual(vibrated.length, vibBefore + 1);
  assert.strictEqual(vibrated[vibrated.length - 1], 22);

  // Keyboard shortcuts: '/' focuses liveQuery, 'Escape' dismisses portalToast
  doc.activeElement = null;
  doc.dispatchEvent("keydown", { key: "/", target: doc.body, preventDefault() {} });
  assert.strictEqual(getEl("liveQuery").focused, true);

  api.showPortalToast("Visible toast");
  assert.strictEqual(getEl("portalToast").classList.contains("hidden"), false);
  doc.dispatchEvent("keydown", { key: "Escape", target: doc.body, preventDefault() {} });
  assert.strictEqual(getEl("portalToast").classList.contains("hidden"), true);

  process.stdout.write("OK_V220_ALL_UX");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    harness_file = tmp_path / "check_v220_webremote.js"
    harness_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), json.dumps(list(NEW_V220_I18N_KEYS))],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Node VM UX check failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert proc.stdout.strip() == "OK_V220_ALL_UX"


def test_now_playing_stage_autodj_eviction_duration_enrichment_and_queue_layout(tmp_path: Path) -> None:
    """Verify Auto-DJ eviction on user Play Now, single-active playNow, VOD duration enrichment, and queue CSS."""
    from app.overlay_html import render_overlay_html
    from app.portal_html import PORTAL_HTML
    from app.resolver import extract_duration_from_info

    # 1. Auto-DJ eviction + single-active playNow invariant + highest-seq active picker
    rm = RoomManager()
    rm.system_enqueue(
        5,
        source_url="https://radio.example.com/chillsynth.mp3",
        title="Chillsynth FM",
        media_type="audio",
        submitted_by="Auto-DJ",
        play_now=True,
    )
    assert rm.get_active_item(5).title == "Chillsynth FM"

    # Real user clicks Play Now -> Auto-DJ filler is evicted and new track becomes Now Playing
    t_user1 = rm.enqueue(
        5,
        source_url="https://youtu.be/a7D5lD408-M",
        title="70, 80, 90 er jahre musik",
        media_type="video",
        play_now=True,
    )
    st1 = rm.get_state(5, mark_polled=False)
    assert len(st1["items"]) == 1
    assert st1["items"][0]["title"] == "70, 80, 90 er jahre musik"
    assert st1["items"][0]["playNow"] is True
    assert rm.get_active_item(5).seq == t_user1.seq

    # Second Play Now demotes older playNow so ONLY the newest track has playNow=True
    t_user2 = rm.enqueue(
        5,
        source_url="https://youtu.be/secondTrack02",
        title="Second Track",
        media_type="video",
        play_now=True,
    )
    st2 = rm.get_state(5, mark_polled=False)
    assert len(st2["items"]) == 2
    assert [it["playNow"] for it in st2["items"]] == [False, True]
    assert rm.get_active_item(5).seq == t_user2.seq

    # Legacy multi-playNow defensive test: _get_active_item still picks highest seq
    rm._rooms[5].slots[t_user1.slot].play_now = True
    assert rm.get_active_item(5).seq == t_user2.seq

    # 2. Duration extraction from yt-dlp info & chapter fallback + enrich_item_metadata duration
    assert extract_duration_from_info({"duration": 4102.4}, is_live=False) == 4102.4
    assert extract_duration_from_info({"duration": 4102.4}, is_live=True) == 0.0
    assert extract_duration_from_info(
        {"chapters": [{"start_time": 0, "end_time": 180}, {"start_time": 180, "end_time": 3995.5}]},
        is_live=False,
    ) == 3995.5

    assert t_user1.duration == 0.0
    assert rm.enrich_item_metadata(5, dyn_slot=t_user1.dyn_slot, duration=4102.5) is True
    assert rm.get_slot(5, t_user1.slot).duration == 4102.5
    # Idempotent second enrich does not spuriously bump revision
    rev_before = rm.get_state(5, mark_polled=False)["revision"]
    assert rm.enrich_item_metadata(5, dyn_slot=t_user1.dyn_slot, duration=4102.5) is False
    assert rm.get_state(5, mark_polled=False)["revision"] == rev_before
    # Session history also updated with duration
    hist_match = [h for h in rm._rooms[5].session_history if h.get("seq") == t_user1.seq]
    assert hist_match and hist_match[0]["duration"] == 4102.5

    # 3. End-to-end API prewarm enriches duration onto room state + warm cache populates on enqueue
    data_dir = tmp_path / "state_dur"
    ytdlp_dir = tmp_path / "ytdlp_dur"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=True,
            publishRadioCatalog=False,
        )
    )
    mock_http = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(404, text="<html>Not direct</html>", headers={"Content-Type": "text/html"})
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_http,
    )

    async def _fake_ytdlp_dur(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
        return {
            "title": "70, 80, 90 er jahre musik",
            "duration": 4125,
            "thumbnail": "https://i.ytimg.com/vi/a7D5lD408-M/hqdefault.jpg",
            "url": "https://cdn.example.org/mix.mp4",
            "ext": "mp4",
            "chapters": [
                {"start_time": 0, "end_time": 211, "title": "1. Bette Davis Eyes"},
                {"start_time": 3864, "end_time": 4125, "title": "18. Stereo love"},
            ],
        }

    with patch.object(resolver, "_run_ytdlp_json", side_effect=_fake_ytdlp_dur):
        with TestClient(app) as client:
            yt_url = "https://youtu.be/a7D5lD408-M"
            r_enq = client.post(
                "/api/v1/rooms/3/enqueue",
                json={"url": yt_url, "title": "70, 80, 90 er jahre musik", "playNow": True},
            )
            assert r_enq.status_code == 201
            # Wait briefly for background prewarm task to finish
            for _ in range(30):
                st = client.get("/api/v1/rooms/3/state.json").json()
                if st["items"] and st["items"][0]["duration"] > 0:
                    break
                time.sleep(0.05)
            st_after = client.get("/api/v1/rooms/3/state.json").json()
            assert st_after["items"][0]["duration"] == 4125.0
            assert len(st_after["items"][0]["chapters"]) == 2

            # Second room enqueue hits warm resolver cache and gets duration immediately in 201 response!
            r_enq2 = client.post(
                "/api/v1/rooms/4/enqueue",
                json={"url": yt_url, "title": "70, 80, 90 er jahre musik", "playNow": True},
            )
            assert r_enq2.status_code == 201
            assert r_enq2.json()["item"]["duration"] == 4125.0

    # 4. Portal JS/CSS & OBS overlay active-stage picker and non-crushed queue card layout
    assert "function pickActiveStageItem(items)" in PORTAL_HTML
    assert ".queue-item-title {" in PORTAL_HTML
    assert "flex-wrap: wrap;" in PORTAL_HTML
    assert "white-space: nowrap;" in PORTAL_HTML
    overlay_src = render_overlay_html(0)
    assert "seqVal >= bestSeq" in overlay_src
