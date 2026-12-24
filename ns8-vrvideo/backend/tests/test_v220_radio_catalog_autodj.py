from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import (
    DEFAULT_RADIO_CATALOG_MAX_ITEMS,
    MAX_CUSTOM_RADIO_STATIONS,
    MAX_RADIO_CATALOG_ITEMS,
    PROTOCOL_VERSION,
    SERVER_VERSION,
)
from app.main import create_app
from app.models import (
    CommunitySubmission,
    CustomRadioStation,
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerSettings,
)
from app.radio import (
    CURATED_RADIO_STATIONS,
    RADIO_GENRE_PRESETS,
    RadioStation,
    browse_radio_stations,
    build_radio_playlist_source,
    clear_radio_cache,
    is_radio_audio_stream_url,
)
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import RoomError, RoomManager
from app.scheduler import EventScheduler, infer_auto_dj_media_type
from app.store import StateStore
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


class _MockResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url=source_url,
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Resolved Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    playlists: list[PlaylistSourceConfig] | None = None,
    community: list[CommunitySubmission] | None = None,
    http_client: httpx.AsyncClient | None = None,
    room_manager: RoomManager | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    if settings is not None:
        store.save_settings(settings)
    if playlists is not None:
        store.save_playlist_sources(playlists)
    if community is not None:
        store.save_community_entries(community)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        http_client=http_client,
        room_manager=room_manager,
        enable_background_tasks=False,
    )


# ---------------------------------------------------------------------------
# 1. Version, Constants, Models, Health, Config & Service Worker (v2.2.0)
# ---------------------------------------------------------------------------


def test_v220_version_constants_settings_health_config_and_sw(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.14.0"
    assert PROTOCOL_VERSION == 1
    assert DEFAULT_RADIO_CATALOG_MAX_ITEMS == 24
    assert MAX_RADIO_CATALOG_ITEMS == 48
    assert MAX_CUSTOM_RADIO_STATIONS == 32

    # Backwards-compatible settings loading from pre-v2.2 JSON
    legacy = ServerSettings.model_validate({"notice": "v2.1 legacy"})
    assert legacy.publishRadioCatalog is True
    assert legacy.radioCatalogTitle == "Web Radio (24/7)"
    assert legacy.radioCatalogMaxItems == 24
    assert legacy.radioCustomStations == []
    assert legacy.enableAutoDj is False
    assert legacy.autoDjDefaultTitle == "24/7 Auto-DJ"

    # Bounds and schema validation on CustomRadioStation & radioCatalogMaxItems
    st = CustomRadioStation(
        name="  Club Synth FM  ",
        url="  https://stream.example.com/synth.mp3  ",
        genre=" synthwave ",
        country=" DE ",
        favicon="javascript:alert(1)",
    )
    assert st.name == "Club Synth FM"
    assert st.url == "https://stream.example.com/synth.mp3"
    assert st.genre == "synthwave"
    assert st.country == "DE"
    assert st.favicon == ""

    # 48-char country matches Cockpit/imageroot schema without silently resetting ServerSettings
    long_country = "Federal Republic of Germany - Berlin Broadcast"
    assert len(long_country) == 46
    st_long = CustomRadioStation(
        name="Long Country FM",
        url="https://stream.example.com/long.mp3",
        genre="x" * 60,
        country=long_country,
    )
    assert st_long.country == long_country
    assert len(st_long.genre) == 48
    loaded_settings = ServerSettings.model_validate(
        {
            "notice": "Kept intact",
            "radioCustomStations": [
                {
                    "name": "Long Country FM",
                    "url": "https://stream.example.com/long.mp3",
                    "genre": "synthwave",
                    "country": "A" * 48,
                }
            ],
        }
    )
    assert loaded_settings.notice == "Kept intact"
    assert len(loaded_settings.radioCustomStations) == 1
    assert len(loaded_settings.radioCustomStations[0].country) == 48

    with pytest.raises(Exception):
        CustomRadioStation(name="Bad Scheme", url="ftp://stream.example.com/a.mp3")
    with pytest.raises(Exception):
        CustomRadioStation(name="   ", url="https://stream.example.com/a.mp3")
    with pytest.raises(Exception):
        ServerSettings(radioCatalogMaxItems=7)
    with pytest.raises(Exception):
        ServerSettings(radioCatalogMaxItems=49)

    app = _make_app(
        tmp_path,
        settings=ServerSettings(
            publishRadioCatalog=True,
            radioCatalogTitle="Club Radio 24/7",
            enableAutoDj=True,
            autoDjDefaultUrl="https://stream.nightride.fm/nightride.mp3",
            autoDjDefaultTitle="Nightride 24/7",
        ),
    )
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.14.0"
        assert health["publishRadioCatalog"] is True
        assert health["radioCatalogTitle"] == "Club Radio 24/7"
        assert health["radioCatalogCount"] == len(CURATED_RADIO_STATIONS)
        assert health["autoDjEnabled"] is True
        assert health["autoDjDefaultTitle"] == "Nightride 24/7"

        cfg = client.get("/api/v1/config.json").json()
        _validator("config").validate(cfg)
        assert cfg["serverVersion"] == "2.14.0"
        assert cfg["publishRadioCatalog"] is True
        assert cfg["radioCatalogTitle"] == "Club Radio 24/7"
        assert cfg["radioCatalogCount"] == len(CURATED_RADIO_STATIONS)
        assert cfg["autoDjEnabled"] is True
        assert cfg["autoDjDefaultTitle"] == "Nightride 24/7"

        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "vrvideo-shell-v2132" in sw.text


# ---------------------------------------------------------------------------
# 2. Curated Radio Presets & Offline-Safe Catalog Builder
# ---------------------------------------------------------------------------


def test_curated_presets_all_ten_genres_and_offline_catalog_builder() -> None:
    expected_genres = [
        "top",
        "lofi",
        "synthwave",
        "edm",
        "chillout",
        "pop",
        "rock",
        "jazz",
        "anime",
        "german",
    ]
    assert [g["id"] for g in RADIO_GENRE_PRESETS] == expected_genres
    assert len(CURATED_RADIO_STATIONS) >= 18

    seen_urls: set[str] = set()
    for st in CURATED_RADIO_STATIONS:
        assert st.url.startswith("https://")
        assert st.name
        assert st.subtitle
        low = st.url.lower()
        assert low not in seen_urls
        seen_urls.add(low)

    # Every single genre preset MUST match >= 1 curated station completely offline
    offline_settings = ServerSettings(enableRadioDirectory=False)
    for genre_id in expected_genres:
        res = asyncio.run(browse_radio_stations(genre=genre_id, settings=offline_settings))
        assert res["liveAvailable"] is False
        assert len(res["curated"]) >= 1, f"Genre '{genre_id}' had 0 curated stations"
        assert len(res["stations"]) >= 1

    # Disabled catalog returns None
    assert build_radio_playlist_source(ServerSettings(publishRadioCatalog=False)) is None

    # Custom stations appear FIRST, deduped, capped by radioCatalogMaxItems, SSRF rejected
    custom_settings = ServerSettings(
        publishRadioCatalog=True,
        radioCatalogTitle="My Radio Mix",
        radioCatalogMaxItems=8,
        radioCustomStations=[
            CustomRadioStation(
                name="My Custom Synth",
                url="https://radio.example.com/synth-live",
                genre="synthwave",
                country="DE",
            ),
            CustomRadioStation(
                name="Blocked Loopback",
                url="http://127.0.0.1:8000/secret.mp3",
                genre="test",
            ),
            CustomRadioStation(
                name="Duplicate Nightride",
                url="https://stream.nightride.fm/nightride.mp3",
                genre="synthwave",
            ),
        ],
    )
    extra = [
        RadioStation(
            station_uuid="extra-1",
            name="Extra Station",
            url="https://extra.example.com/stream.mp3",
            country="US",
            tags="pop",
            bitrate=128,
            codec="MP3",
            subtitle="US · pop · 128 kbps",
        )
    ]
    pl = build_radio_playlist_source(custom_settings, extra_stations=extra)
    assert pl is not None
    assert pl.id == "web-radio"
    assert pl.title == "My Radio Mix"
    assert pl.kind == "radio"
    assert pl.mediaTypeOverride == "audio"
    assert len(pl.entries) == 8
    assert pl.entries[0].title == "My Custom Synth"
    assert pl.entries[1].title == "Duplicate Nightride"
    assert all("127.0.0.1" not in e.url for e in pl.entries)
    assert len({e.url.lower() for e in pl.entries}) == 8
    assert all(e.mediaType == "audio" for e in pl.entries)

    # Domain allowlist & blocklist enforcement
    only_soma = build_radio_playlist_source(ServerSettings(allowedDomains=["somafm.com"]))
    assert only_soma is not None
    assert len(only_soma.entries) >= 8
    assert all("somafm.com" in e.url for e in only_soma.entries)

    no_nightride = build_radio_playlist_source(ServerSettings(blockedDomains=["nightride.fm"]))
    assert no_nightride is not None
    assert all("nightride.fm" not in e.url for e in no_nightride.entries)


# ---------------------------------------------------------------------------
# 3. Auto-Published `web-radio` Playlist in `/api/v1/catalog.json`
# ---------------------------------------------------------------------------


def test_auto_published_web_radio_catalog_slot_stability_and_toggle(tmp_path: Path) -> None:
    admin_pl = PlaylistSourceConfig(
        id="featured",
        title="Featured Videos",
        kind="playlist",
        entries=[
            PlaylistEntrySource(url="https://cdn.example.com/a.mp4", title="Admin A", mediaType="video"),
            PlaylistEntrySource(url="https://cdn.example.com/b.mp4", title="Admin B", mediaType="video"),
        ],
    )
    comm = [
        CommunitySubmission(
            id="comm01",
            url="https://cdn.example.com/comm1.mp3",
            title="Community Song",
            mediaType="audio",
        )
    ]
    settings = ServerSettings(
        publishRadioCatalog=True,
        radioCustomStations=[
            CustomRadioStation(
                name="VIP Custom Radio",
                url="https://radio.example.org/vip-stream",
                genre="chillout",
                country="DE",
            )
        ],
    )
    app = _make_app(tmp_path, settings=settings, playlists=[admin_pl], community=comm)

    with TestClient(app) as client:
        cat = client.get("/api/v1/catalog.json").json()
        _validator("catalog").validate(cat)
        assert [p["id"] for p in cat["playlists"]] == ["featured", "community", "web-radio"]

        # Admin slots 0..1 are NEVER displaced by web-radio
        assert [it["slot"] for it in cat["playlists"][0]["items"]] == [0, 1]
        assert cat["playlists"][1]["items"][0]["slot"] == 2

        radio_pl = cat["playlists"][2]
        assert radio_pl["kind"] == "radio"
        assert radio_pl["title"] == "Web Radio (24/7)"
        assert radio_pl["items"][0]["title"] == "VIP Custom Radio"
        assert all(it["mediaType"] == "audio" for it in radio_pl["items"])
        slots_before = {it["sourceUrl"]: it["slot"] for it in radio_pl["items"]}

        # Rebuild preserves every single URL -> slot mapping
        asyncio.run(app.state.runtime.rebuild_catalog_with_community())
        cat2 = client.get("/api/v1/catalog.json").json()
        slots_after = {it["sourceUrl"]: it["slot"] for it in cat2["playlists"][2]["items"]}
        assert slots_after == slots_before

        # Disabling publishRadioCatalog hides `web-radio` cleanly
        app.state.runtime.settings.publishRadioCatalog = False
        asyncio.run(app.state.runtime.rebuild_catalog_with_community())
        cat_off = client.get("/api/v1/catalog.json").json()
        assert [p["id"] for p in cat_off["playlists"]] == ["featured", "community"]
        health_off = client.get("/api/v1/health").json()
        assert health_off["publishRadioCatalog"] is False
        assert health_off["radioCatalogCount"] == 0
        cfg_off = client.get("/api/v1/config.json").json()
        assert cfg_off["publishRadioCatalog"] is False
        assert cfg_off["radioCatalogCount"] == 0


# ---------------------------------------------------------------------------
# 4. `GET /api/v1/radio/stations` Browse Endpoint (Fail-Open Offline + Live)
# ---------------------------------------------------------------------------


def test_radio_stations_endpoint_fail_open_genres_live_merge_and_policy(tmp_path: Path) -> None:
    clear_radio_cache()
    fail_mode = [True]
    seen_queries: list[str] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        seen_queries.append(str(request.url))
        if fail_mode[0]:
            return httpx.Response(503, text="Upstream down")
        return httpx.Response(
            200,
            json=[
                {
                    "stationuuid": "live-rb-1",
                    "name": "Live Tokyo Lo-Fi",
                    "url_resolved": "https://live-lofi.example.com/stream.mp3",
                    "countrycode": "JP",
                    "tags": "lofi, chill",
                    "bitrate": 192,
                    "codec": "MP3",
                    "lastcheckok": 1,
                    "hls": 0,
                },
                {
                    "stationuuid": "live-rb-dup",
                    "name": "Nightride Duplicate",
                    "url_resolved": "https://stream.nightride.fm/nightride.mp3",
                    "countrycode": "US",
                    "tags": "synthwave",
                    "bitrate": 192,
                    "codec": "MP3",
                    "lastcheckok": 1,
                    "hls": 0,
                },
            ],
        )

    transport = httpx.MockTransport(_handler)
    async_client = httpx.AsyncClient(transport=transport)
    try:
        app = _make_app(
            tmp_path,
            settings=ServerSettings(
                enableRadioDirectory=True,
                radioCustomStations=[
                    CustomRadioStation(
                        name="House Lo-Fi Station",
                        url="https://my-lofi.example.com/live",
                        genre="lofi",
                        country="DE",
                    )
                ],
            ),
            http_client=async_client,
        )
        with TestClient(app) as client:
            # Offline Radio-Browser -> fail-open curated fallback with liveAvailable=False
            r_offline = client.get("/api/v1/radio/stations?genre=lofi&limit=12")
            assert r_offline.status_code == 200
            body_off = r_offline.json()
            assert body_off["enabled"] is True
            assert body_off["publishInWorldCatalog"] is True
            assert body_off["genre"] == "lofi"
            assert body_off["liveAvailable"] is False
            assert len(body_off["genres"]) == 10
            assert len(body_off["curated"]) >= 18
            assert body_off["curated"][0]["name"] == "House Lo-Fi Station"
            assert body_off["curated"][0]["isCustom"] is True
            assert len(body_off["stations"]) >= 2
            assert len(body_off["stations"]) < len(body_off["curated"])

            # Filtered genre query still returns full curated preset list (>=18) + filtered stations
            r_synth = client.get("/api/v1/radio/stations?genre=synthwave&limit=24")
            assert r_synth.status_code == 200
            body_synth = r_synth.json()
            assert len(body_synth["genres"]) == 10
            assert len(body_synth["curated"]) >= 18
            assert len(body_synth["stations"]) >= 3
            assert any(s["name"] == "Nightride FM" for s in body_synth["stations"])

            # Query filtering works offline
            r_q = client.get("/api/v1/radio/stations?q=nightride")
            assert r_q.status_code == 200
            q_names = [s["name"] for s in r_q.json()["stations"]]
            assert "Nightride FM" in q_names

            # Live Radio-Browser online -> merges live hits after curated, dedupes Nightride
            clear_radio_cache()
            fail_mode[0] = False
            r_live = client.get("/api/v1/radio/stations?genre=top&limit=25")
            assert r_live.status_code == 200
            body_live = r_live.json()
            assert body_live["liveAvailable"] is True
            urls = [s["url"].lower() for s in body_live["stations"]]
            assert "https://live-lofi.example.com/stream.mp3" in urls
            assert urls.count("https://stream.nightride.fm/nightride.mp3") == 1
            assert body_live["stations"][0]["name"] == "House Lo-Fi Station"

            # Respects blockedDomains
            clear_radio_cache()
            app.state.runtime.settings.blockedDomains = ["somafm.com", "live-lofi.example.com"]
            r_blocked = client.get("/api/v1/radio/stations?genre=top")
            assert r_blocked.status_code == 200
            for st in r_blocked.json()["stations"]:
                assert "somafm.com" not in st["url"]
                assert "live-lofi.example.com" not in st["url"]

            # When enableRadioDirectory=False -> no external requests, curated still works
            before_calls = len(seen_queries)
            app.state.runtime.settings.blockedDomains = []
            app.state.runtime.settings.enableRadioDirectory = False
            r_disabled = client.get("/api/v1/radio/stations?genre=synthwave")
            assert r_disabled.status_code == 200
            assert len(seen_queries) == before_calls
            assert r_disabled.json()["enabled"] is False
            assert r_disabled.json()["liveAvailable"] is False
            assert any("Nightride FM" == s["name"] for s in r_disabled.json()["stations"])
    finally:
        asyncio.run(async_client.aclose())
        clear_radio_cache()


# ---------------------------------------------------------------------------
# 5. Radio Stream Audio Detection & Auto-DJ MediaType Inference
# ---------------------------------------------------------------------------


def test_is_radio_audio_stream_url_and_infer_auto_dj_media_type() -> None:
    settings = ServerSettings(
        radioCustomStations=[
            CustomRadioStation(
                name="Custom Feed",
                url="https://custom-host.example.org/channel42",
                genre="chillout",
            )
        ]
    )

    # Icecast / Shoutcast / curated / custom URLs WITHOUT .mp3 suffix -> audio!
    assert is_radio_audio_stream_url("https://ice1.somafm.com/groovesalad-128-mp3") is True
    assert is_radio_audio_stream_url("https://stream.radioparadise.com/aac-128") is True
    assert is_radio_audio_stream_url("https://radio.example.com:8000/mount") is True
    assert is_radio_audio_stream_url("https://example.org/listen/1") is True
    assert (
        is_radio_audio_stream_url(
            "https://custom-host.example.org/channel42",
            known_radio_urls={"https://custom-host.example.org/channel42"},
        )
        is True
    )

    assert is_radio_audio_stream_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ") is False
    assert is_radio_audio_stream_url("https://www.twitch.tv/monstercat") is False
    assert is_radio_audio_stream_url("https://cdn.example.com/movie.mp4") is False
    assert is_radio_audio_stream_url("https://cdn.example.com/channel/index.m3u8") is False

    # infer_auto_dj_media_type
    assert infer_auto_dj_media_type("https://ice1.somafm.com/groovesalad-128-mp3", settings) == "audio"
    assert infer_auto_dj_media_type("https://stream.radioparadise.com/aac-128", settings) == "audio"
    assert infer_auto_dj_media_type("https://unknown-host.example.net/feed", settings) == "audio"
    assert infer_auto_dj_media_type("https://custom-host.example.org/channel42", settings) == "audio"
    assert infer_auto_dj_media_type("https://www.youtube.com/watch?v=dQw4w9WgXcQ", settings) == "video"
    assert infer_auto_dj_media_type("https://www.youtube.com/@LofiGirl/live", settings) == "live"
    assert infer_auto_dj_media_type("https://www.twitch.tv/monstercat", settings) == "live"
    assert infer_auto_dj_media_type("https://kick.com/djset", settings) == "live"
    assert infer_auto_dj_media_type("https://vimeo.com/123456789", settings) == "video"
    assert infer_auto_dj_media_type("https://cdn.example.com/loop.mp4", settings) == "video"
    assert infer_auto_dj_media_type("https://cdn.example.com/loop.m4v", settings) == "video"
    assert infer_auto_dj_media_type("https://cdn.example.com/loop.webm", settings) == "video"


# ---------------------------------------------------------------------------
# 6. 3-Mode 24/7 Auto-DJ (`global` / `custom` / `off`) in RoomManager & Scheduler
# ---------------------------------------------------------------------------


def test_three_mode_auto_dj_room_manager_and_scheduler(tmp_path: Path) -> None:
    mono = [100.0]
    wall = [1760000000.0]
    rm = RoomManager(max_rooms=16, clock=lambda: mono[0], wall_clock=lambda: wall[0])
    sched = EventScheduler(tmp_path / "sched", auto_dj_cooldown_seconds=60.0)

    # Custom mode without URL -> RoomError 400
    with pytest.raises(RoomError) as exc_info:
        rm.configure_room_policy(1, auto_dj_mode="custom")
    assert exc_info.value.status_code == 400

    # Setting auto_dj_url without explicit auto_dj_mode automatically sets mode="custom"
    res_auto = rm.configure_room_policy(
        1,
        auto_dj_url="https://ice1.somafm.com/groovesalad-128-mp3",
        auto_dj_title="Groove Salad",
    )
    assert res_auto["autoDjMode"] == "custom"
    assert res_auto["autoDjActive"] is True
    assert res_auto["autoDjEffectiveTitle"] == "Groove Salad"

    # Room 2 explicitly set to "off"
    rm.configure_room_policy(2, auto_dj_mode="off")

    # Poll rooms 0, 1, 2 so all three are connected
    rm.get_state(0, mark_polled=True)
    rm.get_state(1, mark_polled=True)
    rm.get_state(2, mark_polled=True)

    # Case A: Global enableAutoDj=False -> ONLY Room 1 (custom) fires!
    settings_off = ServerSettings(
        enableAutoDj=False,
        autoDjDefaultUrl="https://stream.nightride.fm/nightride.mp3",
        autoDjDefaultTitle="Global Nightride",
    )
    rm.configure_global_auto_dj(
        enabled=settings_off.enableAutoDj,
        default_url=settings_off.autoDjDefaultUrl,
        default_title=settings_off.autoDjDefaultTitle,
    )
    assert rm.get_state(0, mark_polled=False)["autoDjActive"] is False
    assert rm.get_state(1, mark_polled=False)["autoDjActive"] is True
    assert rm.get_state(2, mark_polled=False)["autoDjActive"] is False

    t1 = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)
    tick1 = sched.tick_once(t1, settings=settings_off, room_manager=rm)
    assert [e["room"] for e in tick1["autoDjTriggered"]] == [1]
    st1 = rm.get_state(1, mark_polled=False)
    assert len(st1["items"]) == 1
    assert st1["items"][0]["mediaType"] == "audio"
    assert st1["items"][0]["submittedBy"] == "Auto-DJ"
    assert len(rm.get_state(0, mark_polled=False)["items"]) == 0
    assert len(rm.get_state(2, mark_polled=False)["items"]) == 0

    # Case B: Global enableAutoDj=True -> Room 0 (global) fires, Room 2 (off) STILL skipped!
    settings_on = ServerSettings(
        enableAutoDj=True,
        autoDjDefaultUrl="https://stream.radioparadise.com/aac-128",
        autoDjDefaultTitle="Radio Paradise Global",
    )
    rm.configure_global_auto_dj(
        enabled=settings_on.enableAutoDj,
        default_url=settings_on.autoDjDefaultUrl,
        default_title=settings_on.autoDjDefaultTitle,
    )
    assert rm.get_state(0, mark_polled=False)["autoDjActive"] is True
    assert rm.get_state(0, mark_polled=False)["autoDjEffectiveTitle"] == "Radio Paradise Global"
    assert rm.get_state(2, mark_polled=False)["autoDjMode"] == "off"
    assert rm.get_state(2, mark_polled=False)["autoDjActive"] is False
    assert rm.get_state(2, mark_polled=False)["autoDjEffectiveTitle"] == ""

    t2 = datetime(2026, 12, 14, 12, 2, 0, tzinfo=timezone.utc)
    tick2 = sched.tick_once(t2, settings=settings_on, room_manager=rm)
    assert [e["room"] for e in tick2["autoDjTriggered"]] == [0]
    st0 = rm.get_state(0, mark_polled=False)
    assert len(st0["items"]) == 1
    assert st0["items"][0]["mediaType"] == "audio"
    assert st0["items"][0]["title"] == "Radio Paradise Global"
    assert len(rm.get_state(2, mark_polled=False)["items"]) == 0

    # Switching Room 1 from custom -> global clears auto_dj_url & auto_dj_title
    rm.configure_room_policy(1, auto_dj_mode="global")
    st1_global = rm.get_state(1, mark_polled=False)
    assert st1_global["autoDjMode"] == "global"
    assert st1_global["autoDjUrl"] == ""
    assert st1_global["autoDjTitle"] == ""
    assert st1_global["autoDjActive"] is True
    assert st1_global["autoDjEffectiveTitle"] == "Radio Paradise Global"

    # clear_room resets auto_dj_mode back to "global"
    rm.clear_room(2)
    assert rm.get_state(2, mark_polled=False)["autoDjMode"] == "global"


# ---------------------------------------------------------------------------
# 7. HTTP `POST /meta` Instant Idle Kickoff, SSRF, PIN & `/internal/rooms`
# ---------------------------------------------------------------------------


def test_room_meta_immediate_auto_dj_kickoff_ssrf_pin_and_internal_rooms(tmp_path: Path) -> None:
    app = _make_app(
        tmp_path,
        settings=ServerSettings(
            enableAutoDj=True,
            autoDjDefaultUrl="https://stream.nightride.fm/nightride.mp3",
            autoDjDefaultTitle="Nightride Global",
        ),
    )
    room_validator = _validator("room_state")

    with TestClient(app) as client:
        token = (tmp_path / "state" / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Custom mode without URL -> 400
        assert client.post("/api/v1/rooms/4/meta", json={"autoDjMode": "custom"}).status_code == 400

        # SSRF URL on custom Auto-DJ -> 400
        assert (
            client.post(
                "/api/v1/rooms/4/meta",
                json={"autoDjMode": "custom", "autoDjUrl": "http://127.0.0.1:8000/live"},
            ).status_code
            == 400
        )

        # Empty room + autoDjStartNow=True -> starts immediately with audio mediaType!
        r_start = client.post(
            "/api/v1/rooms/4/meta",
            json={
                "autoDjMode": "custom",
                "autoDjUrl": "https://ice1.somafm.com/groovesalad-128-mp3",
                "autoDjTitle": "SomaFM: Groove Salad",
                "autoDjStartNow": True,
            },
        )
        assert r_start.status_code == 200
        body = r_start.json()
        assert body["autoDjMode"] == "custom"
        assert body["autoDjActive"] is True
        assert body["autoDjEffectiveTitle"] == "SomaFM: Groove Salad"
        assert body["autoDjStartedNow"] is True

        st4 = client.get("/api/v1/rooms/4/state.json?peek=true").json()
        room_validator.validate(st4)
        assert st4["autoDjMode"] == "custom"
        assert st4["autoDjActive"] is True
        assert st4["autoDjEffectiveTitle"] == "SomaFM: Groove Salad"
        assert len(st4["items"]) == 1
        assert st4["items"][0]["mediaType"] == "audio"
        assert st4["items"][0]["submittedBy"] == "Auto-DJ"
        assert st4["items"][0]["playNow"] is True
        assert st4["items"][0]["title"] == "SomaFM: Groove Salad"

        # Non-empty room + autoDjStartNow=True does NOT overwrite/append to busy queue
        r_busy = client.post(
            "/api/v1/rooms/4/meta",
            json={
                "autoDjMode": "custom",
                "autoDjUrl": "https://stream.radioparadise.com/aac-128",
                "autoDjTitle": "Radio Paradise",
                "autoDjStartNow": True,
            },
        )
        assert r_busy.status_code == 200
        assert r_busy.json()["autoDjStartedNow"] is False
        assert len(client.get("/api/v1/rooms/4/state.json?peek=true").json()["items"]) == 1

        # Empty room + autoDjStartNow=False saves config without immediate enqueue
        r_defer = client.post(
            "/api/v1/rooms/5/meta",
            json={
                "autoDjMode": "custom",
                "autoDjUrl": "https://stream.nightride.fm/chillsynth.mp3",
                "autoDjTitle": "Chillsynth FM",
                "autoDjStartNow": False,
            },
        )
        assert r_defer.status_code == 200
        assert r_defer.json()["autoDjStartedNow"] is False
        assert client.get("/api/v1/rooms/5/state.json?peek=true").json()["items"] == []

        # Room 6 switched to "off" -> inactive even when global Auto-DJ is ON
        r_off = client.post("/api/v1/rooms/6/meta", json={"autoDjMode": "off"})
        assert r_off.status_code == 200
        assert r_off.json()["autoDjMode"] == "off"
        assert r_off.json()["autoDjActive"] is False
        assert r_off.json()["autoDjEffectiveTitle"] == ""
        assert r_off.json()["autoDjStartedNow"] is False

        # Internal rooms admin summary reflects all 3 modes accurately
        internal_rooms = client.get("/api/v1/internal/rooms", headers=auth).json()["rooms"]
        by_room = {r["room"]: r for r in internal_rooms}
        assert by_room[4]["autoDjMode"] == "custom"
        assert by_room[4]["autoDjActive"] is True
        assert by_room[4]["autoDjEffectiveTitle"] == "Radio Paradise"
        assert by_room[6]["autoDjMode"] == "off"
        assert by_room[6]["autoDjActive"] is False

        # PIN enforcement on Auto-DJ changes
        assert client.post("/api/v1/rooms/4/pin", json={"pin": "1357"}).status_code == 200
        assert client.post("/api/v1/rooms/4/meta", json={"autoDjMode": "off"}).status_code == 403
        assert (
            client.post("/api/v1/rooms/4/meta", json={"autoDjMode": "off", "pin": "9999"}).status_code
            == 403
        )
        r_pin_ok = client.post("/api/v1/rooms/4/meta", json={"autoDjMode": "off", "pin": "1357"})
        assert r_pin_ok.status_code == 200
        assert r_pin_ok.json()["autoDjMode"] == "off"
        assert r_pin_ok.json()["autoDjActive"] is False

        # Manual enqueue of an Icecast URL without .mp3 with mediaType="auto" detects "audio"
        r_enq = client.post(
            "/api/v1/rooms/7/enqueue",
            json={
                "url": "https://ice1.somafm.com/dronezone-128-mp3",
                "title": "Drone Zone",
                "mediaType": "auto",
            },
        )
        assert r_enq.status_code == 201
        assert r_enq.json()["item"]["mediaType"] == "audio"
