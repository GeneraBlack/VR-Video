from __future__ import annotations

import asyncio
import json
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
import pytest

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.main import MAX_CONCURRENT_PREWARMS, AppRuntime, create_app
from app.models import (
    ClientDefaults,
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerListEntrySource,
    ServerListSourceConfig,
    ServerSettings,
)
from app.resolver import ExtractionError, MediaResolver, ResolvedStream
from app.rooms import RoomManager
from app.scheduler import EventScheduler, ScheduleEntry
from app.store import StateStore
from app.updater import YtdlpUpdater

NS8_ROOT = Path(__file__).resolve().parents[2]
IMAGEROOT = NS8_ROOT / "imageroot"
UI_ROOT = NS8_ROOT / "ui"
SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


class _TrackingResolver(MediaResolver):
    """Controllable mock resolver tracking extraction calls, concurrency, and optional gates/errors."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        delay_seconds: float = 0.0,
        gate: asyncio.Event | None = None,
        fail_substr: str = "",
    ) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
        self.delay_seconds = delay_seconds
        self.gate = gate
        self.fail_substr = fail_substr
        self.calls: list[tuple[str, str, bool]] = []
        self.active_extractions: int = 0
        self.max_seen_concurrent: int = 0

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        self.calls.append((source_url, platform, bool(audio_only)))
        self.active_extractions += 1
        self.max_seen_concurrent = max(self.max_seen_concurrent, self.active_extractions)
        try:
            if self.gate is not None:
                await self.gate.wait()
            if self.delay_seconds > 0:
                await asyncio.sleep(self.delay_seconds)
            if self.fail_substr and self.fail_substr in source_url:
                raise ExtractionError("Simulated background extraction failure")
            return ResolvedStream(
                stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
                media_type="audio" if audio_only else "video",
                content_type="audio/mpeg" if audio_only else "video/mp4",
                is_live=False,
                title="Resolved Test Stream",
                expires_at=time.monotonic() + settings.streamCacheTtlSeconds,
                http_headers={},
            )
        finally:
            self.active_extractions -= 1


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    playlists: list[PlaylistSourceConfig] | None = None,
    server_lists: list[ServerListSourceConfig] | None = None,
    resolver: MediaResolver | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    if settings is not None:
        store.save_settings(settings)
    if playlists is not None:
        store.save_playlist_sources(playlists)
    if server_lists is not None:
        store.save_server_list_sources(server_lists)
    updater = YtdlpUpdater(ytdlp_dir)
    res = resolver or _TrackingResolver(updater)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=res,
        updater=updater,
        enable_background_tasks=False,
        room_rate_limit_per_min=1000,
    )
    return app, res


# ---------------------------------------------------------------------------
# 1. Version, Tighter 2.0s / 1.0s Live Sync Defaults, Health, Config & SW
# ---------------------------------------------------------------------------


def test_v240_version_fast_sync_defaults_health_config_and_sw(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.13.6"
    assert PROTOCOL_VERSION == 1
    assert MAX_CONCURRENT_PREWARMS == 2

    defaults = ClientDefaults()
    assert defaults.syncIntervalSeconds == 2.0
    assert defaults.syncDriftThresholdSeconds == 1.0

    # Lower bound 0.4s is valid; < 0.4s is rejected
    tight = ClientDefaults(syncIntervalSeconds=1.0, syncDriftThresholdSeconds=0.4)
    assert tight.syncIntervalSeconds == 1.0
    assert tight.syncDriftThresholdSeconds == 0.4
    with pytest.raises(Exception):
        ClientDefaults(syncDriftThresholdSeconds=0.39)

    # Backwards-compatible legacy settings.json without v2.4.0 fields
    legacy = ServerSettings.model_validate({"notice": "v2.2 legacy"})
    assert legacy.enableCrossPlatformPrewarm is True
    assert legacy.defaults.syncIntervalSeconds == 2.0
    assert legacy.defaults.syncDriftThresholdSeconds == 1.0

    app, _ = _make_app(tmp_path, settings=ServerSettings(notice="Fast Sync v2.4.0"))
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.13.6"
        assert health["protocolVersion"] == 1
        assert health["crossPlatformPrewarmEnabled"] is True

        cfg = client.get("/api/v1/config.json").json()
        _validator("config").validate(cfg)
        assert cfg["serverVersion"] == "2.13.6"
        assert cfg["defaults"]["syncIntervalSeconds"] == 2.0
        assert cfg["defaults"]["syncDriftThresholdSeconds"] == 1.0
        assert cfg["crossPlatformPrewarmEnabled"] is True

        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "vrvideo-shell-v2132" in sw.text

    # Disabled pre-warm reflects accurately in both health and config.json
    app_off, _ = _make_app(
        tmp_path / "off",
        settings=ServerSettings(enableCrossPlatformPrewarm=False),
    )
    with TestClient(app_off) as client:
        assert client.get("/api/v1/health").json()["crossPlatformPrewarmEnabled"] is False
        cfg_off = client.get("/api/v1/config.json").json()
        _validator("config").validate(cfg_off)
        assert cfg_off["crossPlatformPrewarmEnabled"] is False


# ---------------------------------------------------------------------------
# 2. MediaResolver.has_fresh_cache Helper
# ---------------------------------------------------------------------------


def test_resolver_has_fresh_cache_lifecycle(tmp_path: Path) -> None:
    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = _TrackingResolver(updater)
        settings = ServerSettings(streamCacheTtlSeconds=300)
        url = "https://www.youtube.com/watch?v=v240cache1"

        assert resolver.has_fresh_cache(url, "pc") is False
        assert resolver.has_fresh_cache(url, "android") is False
        assert resolver.has_fresh_cache("", "pc") is False

        await resolver.resolve_stream(url, "pc", settings, audio_only=False)
        assert resolver.has_fresh_cache(url, "pc") is True
        assert resolver.has_fresh_cache(url, "pc", audio_only=True) is False
        assert resolver.has_fresh_cache(url, "android") is False

        # Evict -> no longer fresh
        assert resolver.evict_cache(url, "pc", audio_only=False) is True
        assert resolver.has_fresh_cache(url, "pc") is False

        # Expired entry -> returns False
        await resolver.resolve_stream(url, "android", settings, audio_only=False)
        assert resolver.has_fresh_cache(url, "android") is True
        key = (url, "android", False)
        resolver._cache[key].expires_at = time.monotonic() - 1.0
        assert resolver.has_fresh_cache(url, "android") is False

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 3. Enqueue Non-Blocking Cross-Platform Pre-Warm (PC + Android)
# ---------------------------------------------------------------------------


def test_room_enqueue_prewarms_pc_and_android_non_blocking_and_hits_cache(tmp_path: Path) -> None:
    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        gate = asyncio.Event()
        resolver = _TrackingResolver(updater, gate=gate)
        runtime = AppRuntime(
            tmp_path / "state",
            tmp_path / "ytdlp",
            resolver=resolver,
            updater=updater,
            enable_background_tasks=False,
        )
        await runtime.startup()
        try:
            url = "https://www.youtube.com/watch?v=v240enq1"
            # Non-blocking schedule returns immediately even while gate is locked
            scheduled = runtime.schedule_cross_platform_prewarm(
                url, ("pc", "android"), media_type_hint="video"
            )
            assert scheduled == 2
            assert len(runtime._prewarm_tasks) == 2
            assert (url, "pc") in runtime._active_prewarm_keys
            assert (url, "android") in runtime._active_prewarm_keys

            # Duplicate call while in-flight is deduplicated to 0
            dup = runtime.schedule_cross_platform_prewarm(
                url, ("pc", "android"), media_type_hint="video"
            )
            assert dup == 0

            # Release gate -> both platforms warm up cleanly
            gate.set()
            await asyncio.gather(*list(runtime._prewarm_tasks))
            assert runtime.resolver.has_fresh_cache(url, "pc") is True
            assert runtime.resolver.has_fresh_cache(url, "android") is True
            assert len(runtime._active_prewarm_keys) == 0
            assert len(resolver.calls) == 2

            # Subsequent resolve_stream calls for BOTH platforms hit cache (0 new extractions)
            r_pc = await runtime.resolver.resolve_stream(url, "pc", runtime.settings)
            r_and = await runtime.resolver.resolve_stream(url, "android", runtime.settings)
            assert r_pc.from_cache is True
            assert r_and.from_cache is True
            assert len(resolver.calls) == 2

            # Already freshly cached -> schedule skips without creating tasks
            assert (
                runtime.schedule_cross_platform_prewarm(
                    url, ("pc", "android"), media_type_hint="video"
                )
                == 0
            )
        finally:
            await runtime.shutdown()

    asyncio.run(_run())


def test_http_room_enqueue_prewarms_both_platforms_and_direct_urls_skip(tmp_path: Path) -> None:
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = _TrackingResolver(updater, delay_seconds=0.01)
    app, _ = _make_app(tmp_path, resolver=resolver)

    with TestClient(app) as client:
        # 1. Enqueue YouTube URL -> immediate 201 + background pre-warm of pc & android
        resp = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://www.youtube.com/watch?v=v240http1", "title": "YT Party"},
        )
        assert resp.status_code == 201
        dyn_slot = resp.json()["dynSlot"]

        # Wait briefly for background pre-warm tasks inside TestClient loop
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if (
                resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240http1", "pc")
                and resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240http1", "android")
            ):
                break
            time.sleep(0.02)

        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240http1", "pc") is True
        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240http1", "android") is True
        calls_before_play = len(resolver.calls)
        assert calls_before_play == 2

        # Both PC and Quest VRChat clients hit warm cache (< 10ms, zero new extractions)
        r_pc = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
        r_and = client.get(f"/api/v1/dyn/android/{dyn_slot}", follow_redirects=False)
        assert r_pc.status_code == 302
        assert r_and.status_code == 302
        assert len(resolver.calls) == calls_before_play

        # 2. Enqueue direct MP4, MP3 & Icecast radio -> ZERO pre-warm extraction calls!
        for direct_url in (
            "https://cdn.example.com/movie.mp4",
            "https://cdn.example.com/song.mp3",
            "https://ice1.somafm.com/groovesalad-128-mp3",
        ):
            r_dir = client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": direct_url, "title": "Direct"},
            )
            assert r_dir.status_code == 201
        time.sleep(0.05)
        assert len(resolver.calls) == calls_before_play


# ---------------------------------------------------------------------------
# 4. Opposite-Platform Pre-Warm on /m/, /s/, /dyn/, /rooms/ & Disable Toggle
# ---------------------------------------------------------------------------


def test_opposite_platform_prewarm_on_media_endpoints_and_disable_flag(tmp_path: Path) -> None:
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = _TrackingResolver(updater, delay_seconds=0.01)
    playlists = [
        PlaylistSourceConfig(
            id="mix",
            title="Mix",
            kind="playlist",
            entries=[
                PlaylistEntrySource(url="https://www.youtube.com/watch?v=v240pcfirst", title="PC First"),
                PlaylistEntrySource(url="https://www.youtube.com/watch?v=v240andfirst", title="Android First"),
                PlaylistEntrySource(url="https://cdn.example.com/direct.mp3", title="Direct MP3", mediaType="audio"),
            ],
        )
    ]
    server_lists = [
        ServerListSourceConfig(
            id="manual-yt",
            title="Manual YT",
            kind="manual",
            entries=[
                ServerListEntrySource(url="https://www.youtube.com/watch?v=v240sl1", title="SL YT"),
                ServerListEntrySource(
                    url="https://media.example.com/Videos/abc123/stream.mp4?Static=true",
                    title="Direct Jellyfin",
                ),
            ],
        )
    ]
    app, _ = _make_app(tmp_path, playlists=playlists, server_lists=server_lists, resolver=resolver)

    with TestClient(app) as client:
        # PC hits /api/v1/m/pc/0 -> background pre-warms android
        r0 = client.get("/api/v1/m/pc/0", follow_redirects=False)
        assert r0.status_code == 302
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not resolver.has_fresh_cache(
            "https://www.youtube.com/watch?v=v240pcfirst", "android"
        ):
            time.sleep(0.02)
        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240pcfirst", "android") is True

        # Android hits /api/v1/m/android/1 -> background pre-warms pc
        r1 = client.get("/api/v1/m/android/1", follow_redirects=False)
        assert r1.status_code == 302
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not resolver.has_fresh_cache(
            "https://www.youtube.com/watch?v=v240andfirst", "pc"
        ):
            time.sleep(0.02)
        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240andfirst", "pc") is True

        # Non-direct server-list item on /api/v1/s/pc/0 -> background pre-warms android
        r_sl = client.get("/api/v1/s/pc/0", follow_redirects=False)
        assert r_sl.status_code == 302
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not resolver.has_fresh_cache(
            "https://www.youtube.com/watch?v=v240sl1", "android"
        ):
            time.sleep(0.02)
        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240sl1", "android") is True

        # Direct Jellyfin server-list item & direct MP3 NEVER trigger yt-dlp pre-warm
        calls_snapshot = len(resolver.calls)
        assert client.get("/api/v1/m/pc/2", follow_redirects=False).status_code == 302
        assert client.get("/api/v1/s/pc/1", follow_redirects=False).status_code == 302
        time.sleep(0.05)
        assert len(resolver.calls) == calls_snapshot

        # /api/v1/rooms/{room}/{platform}/{slot} also warms opposite platform if cache was cold
        enq_r = client.post(
            "/api/v1/rooms/4/enqueue",
            json={"url": "https://www.youtube.com/watch?v=v240roomslot", "title": "Room Slot"},
        )
        assert enq_r.status_code == 201
        r_slot = enq_r.json()["slot"]
        # Wait for enqueue pre-warm to finish, then evict android and hit /api/v1/rooms/4/pc/{slot}
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not (
            resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240roomslot", "pc")
            and resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240roomslot", "android")
        ):
            time.sleep(0.02)
        resolver.evict_cache("https://www.youtube.com/watch?v=v240roomslot", "android")
        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240roomslot", "android") is False
        assert client.get(f"/api/v1/rooms/4/pc/{r_slot}", follow_redirects=False).status_code == 302
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not resolver.has_fresh_cache(
            "https://www.youtube.com/watch?v=v240roomslot", "android"
        ):
            time.sleep(0.02)
        assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=v240roomslot", "android") is True

    # With enableCrossPlatformPrewarm=False, ZERO opposite-platform or enqueue pre-warm occurs
    resolver_off = _TrackingResolver(YtdlpUpdater(tmp_path / "off" / "ytdlp"))
    app_off, _ = _make_app(
        tmp_path / "off",
        settings=ServerSettings(enableCrossPlatformPrewarm=False),
        playlists=playlists,
        resolver=resolver_off,
    )
    with TestClient(app_off) as client:
        assert client.get("/api/v1/m/pc/0", follow_redirects=False).status_code == 302
        assert (
            client.post(
                "/api/v1/rooms/2/enqueue",
                json={"url": "https://www.youtube.com/watch?v=v240disabled", "title": "Off"},
            ).status_code
            == 201
        )
        time.sleep(0.05)
        assert resolver_off.calls == [("https://www.youtube.com/watch?v=v240pcfirst", "pc", False)]
        assert resolver_off.has_fresh_cache("https://www.youtube.com/watch?v=v240pcfirst", "android") is False
        assert resolver_off.has_fresh_cache("https://www.youtube.com/watch?v=v240disabled", "pc") is False


# ---------------------------------------------------------------------------
# 5. Bounded Semaphore Concurrency (<=2), Fail-Open Swallowing & Clean Shutdown
# ---------------------------------------------------------------------------


def test_prewarm_bounded_concurrency_fail_open_and_clean_shutdown(tmp_path: Path) -> None:
    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = _TrackingResolver(updater, delay_seconds=0.05, fail_substr="broken-vid")
        runtime = AppRuntime(
            tmp_path / "state",
            tmp_path / "ytdlp",
            resolver=resolver,
            updater=updater,
            enable_background_tasks=False,
        )
        await runtime.startup()
        try:
            # Schedule 4 URLs x 2 platforms = 8 pre-warms (including 1 that raises ExtractionError)
            for idx in range(3):
                runtime.schedule_cross_platform_prewarm(
                    f"https://www.youtube.com/watch?v=batch_{idx}",
                    ("pc", "android"),
                )
            runtime.schedule_cross_platform_prewarm(
                "https://www.youtube.com/watch?v=broken-vid",
                ("pc", "android"),
            )

            await asyncio.gather(*list(runtime._prewarm_tasks))
            assert resolver.max_seen_concurrent <= MAX_CONCURRENT_PREWARMS
            assert resolver.max_seen_concurrent >= 2
            # Fail-open error swallowed cleanly, dedupe set & tasks set completely empty
            assert len(runtime._active_prewarm_keys) == 0
            assert len(runtime._prewarm_tasks) == 0
            assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=batch_0", "pc") is True
            assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=batch_0", "android") is True
            assert resolver.has_fresh_cache("https://www.youtube.com/watch?v=broken-vid", "pc") is False
        finally:
            await runtime.shutdown()

    asyncio.run(_run())


def test_shutdown_cancels_pending_prewarm_tasks_without_warnings(tmp_path: Path) -> None:
    async def _run() -> None:
        never_set_gate = asyncio.Event()
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = _TrackingResolver(updater, gate=never_set_gate)
        runtime = AppRuntime(
            tmp_path / "state",
            tmp_path / "ytdlp",
            resolver=resolver,
            updater=updater,
            enable_background_tasks=False,
        )
        await runtime.startup()

        scheduled = runtime.schedule_cross_platform_prewarm(
            "https://www.youtube.com/watch?v=stuck_prewarm",
            ("pc", "android"),
        )
        assert scheduled == 2
        # Let tasks start and enter the blocked resolver gate
        await asyncio.sleep(0.02)
        assert len(runtime._prewarm_tasks) == 2

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            await runtime.shutdown()
            await asyncio.sleep(0)

        assert len(runtime._prewarm_tasks) == 0
        assert len(runtime._active_prewarm_keys) == 0
        assert len(resolver._inflight_tasks) == 0
        runtime_warnings = [w for w in caught if issubclass(w.category, RuntimeWarning)]
        assert runtime_warnings == []

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 6. Scheduler & Auto-DJ Pre-Warm Hooks
# ---------------------------------------------------------------------------


def test_scheduler_and_autodj_trigger_prewarm_callbacks(tmp_path: Path) -> None:
    # 1. EventScheduler.tick_once fires on_enqueued for both scheduled events and Auto-DJ
    sched = EventScheduler(tmp_path / "sched")
    sched.upsert_schedule(
        ScheduleEntry(
            id="fri-set",
            name="Friday YT Set",
            dayOfWeek=4,
            startTime="20:00",
            roomId=0,
            sourceUrl="https://www.youtube.com/watch?v=sched_yt_1",
            title="Scheduled YT",
            mediaType="video",
        )
    )
    rm = RoomManager()
    rm.get_state(1, mark_polled=True)  # Room 1 connected & idle -> Auto-DJ fires
    enqueued_events: list[tuple[str, str]] = []
    settings = ServerSettings(
        enableWebRemoteRooms=True,
        enableAutoDj=True,
        autoDjDefaultUrl="https://www.youtube.com/watch?v=autodj_yt_247",
        autoDjDefaultTitle="24/7 Lo-Fi YT",
    )
    res = sched.tick_once(
        now_utc=datetime(2026, 12, 18, 20, 0, tzinfo=timezone.utc),  # Friday
        settings=settings,
        room_manager=rm,
        on_enqueued=lambda url, mt: enqueued_events.append((url, mt)),
    )
    assert len(res["scheduledTriggered"]) == 1
    assert len(res["autoDjTriggered"]) == 1
    assert ("https://www.youtube.com/watch?v=sched_yt_1", "video") in enqueued_events
    assert ("https://www.youtube.com/watch?v=autodj_yt_247", "video") in enqueued_events

    # 2. Immediate Auto-DJ kickoff via POST /api/v1/rooms/{room}/meta pre-warms PC & Android
    resolver = _TrackingResolver(YtdlpUpdater(tmp_path / "meta" / "ytdlp"), delay_seconds=0.01)
    app, _ = _make_app(tmp_path / "meta", resolver=resolver)
    with TestClient(app) as client:
        dj_url = "https://www.youtube.com/watch?v=v240autodjnow"
        resp = client.post(
            "/api/v1/rooms/3/meta",
            json={
                "autoDjMode": "custom",
                "autoDjUrl": dj_url,
                "autoDjTitle": "Custom Live DJ",
                "autoDjStartNow": True,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["autoDjStartedNow"] is True

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not (
            resolver.has_fresh_cache(dj_url, "pc")
            and resolver.has_fresh_cache(dj_url, "android")
        ):
            time.sleep(0.02)
        assert resolver.has_fresh_cache(dj_url, "pc") is True
        assert resolver.has_fresh_cache(dj_url, "android") is True


# ---------------------------------------------------------------------------
# 7. NS8 Imageroot Config, Strict LF Line Endings & Cockpit EN/DE UI Parity
# ---------------------------------------------------------------------------


def test_v240_imageroot_lf_and_cockpit_ui_i18n_parity(tmp_path: Path) -> None:
    from test_ns8_actions_e2e import AGENT_SHIM_CODE, _run_action

    # 1. Strict LF across all imageroot files (0 CRLF bytes!)
    for path in IMAGEROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in NS8 imageroot file: {path}"

    # 2. Imageroot config & schema include enableCrossPlatformPrewarm + action round-trip
    schema = json.loads(
        (IMAGEROOT / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8")
    )
    assert schema["properties"]["enableCrossPlatformPrewarm"] == {"type": "boolean"}
    cfg_script = (IMAGEROOT / "actions" / "configure-module" / "20configure").read_text(encoding="utf-8")
    assert '"enableCrossPlatformPrewarm"' in cfg_script
    read_script = (IMAGEROOT / "actions" / "get-configuration" / "20read").read_text(encoding="utf-8")
    assert '"enableCrossPlatformPrewarm"' in read_script
    pypkg = (IMAGEROOT / "pypkg" / "vrvideo_config.py").read_text(encoding="utf-8")
    assert '"enableCrossPlatformPrewarm": True' in pypkg

    tmp_home = tmp_path / "ns8_home"
    shim_dir = tmp_path / "ns8_shim"
    agent_pkg = shim_dir / "agent"
    agent_pkg.mkdir(parents=True)
    (agent_pkg / "__init__.py").write_text(AGENT_SHIM_CODE, encoding="utf-8")
    (agent_pkg / "tasks.py").write_text("from . import tasks as _t\nrun = _t.run\n", encoding="utf-8")

    assert _run_action(tmp_home, shim_dir, "create-module/20initialize").returncode == 0
    read_default = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_default.returncode == 0, read_default.stderr
    assert json.loads(read_default.stdout)["enableCrossPlatformPrewarm"] is True

    cfg_off = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/20configure",
        stdin_data={"host": "relay.example.com", "enableCrossPlatformPrewarm": False},
    )
    assert cfg_off.returncode == 0, cfg_off.stderr
    read_off = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_off.returncode == 0, read_off.stderr
    assert json.loads(read_off.stdout)["enableCrossPlatformPrewarm"] is False

    cfg_on = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/20configure",
        stdin_data={"host": "relay.example.com", "enableCrossPlatformPrewarm": True},
    )
    assert cfg_on.returncode == 0, cfg_on.stderr
    read_on = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_on.returncode == 0, read_on.stderr
    assert json.loads(read_on.stdout)["enableCrossPlatformPrewarm"] is True

    # 3. Cockpit Settings.vue wires enableCrossPlatformPrewarm & EN/DE 100% key parity
    settings_vue = (UI_ROOT / "src" / "views" / "Settings.vue").read_text(encoding="utf-8")
    assert "enableCrossPlatformPrewarm" in settings_vue
    assert "settings.enable_cross_platform_prewarm" in settings_vue

    en_i18n = json.loads((UI_ROOT / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8"))
    de_i18n = json.loads((UI_ROOT / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8"))

    def _flatten_keys(d: dict, prefix: str = "") -> set[str]:
        out: set[str] = set()
        for k, v in d.items():
            full = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                out.update(_flatten_keys(v, full))
            else:
                out.add(full)
        return out

    assert _flatten_keys(en_i18n) == _flatten_keys(de_i18n)
    assert "enable_cross_platform_prewarm" in en_i18n["settings"]
    assert "enable_cross_platform_prewarm_hint" in en_i18n["settings"]
