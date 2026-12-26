"""Comprehensive regression test suite for VR-Video v2.21.0:
Scenario 1 — Resolver Cache Snapshot, 2-Slot Lookahead & Now-Playing Discord:
  - `MediaResolver.clear_negative_cache()` returns cleared count and empties negative cache.
  - `export_snapshot()` / `import_snapshot()` / `save_snapshot_atomic()` / `load_snapshot()`
    enforce `0600` POSIX permissions, strip `Cookie` / `X-Emby-Token` / `X-Plex-Token` /
    `Authorization`, deduct offline downtime from TTL, skip expired entries, and persist across
    `AppRuntime` shutdown -> startup via `resolver-cache-snapshot.json`.
  - `prewarm_room_next_slot()` prewarms up to 2 upcoming queue slots (`get_upcoming_slot_targets`)
    plus fail-open background thumbnail prewarm (`_prewarm_thumbnail_bg`).
  - Opt-in `"now_playing"` Discord webhook (45s default debounce, gated by `discordNotifyEvents`
    and room `discordNotifyNowPlaying=True`) attaches `embed["url"]` (`/r/{room+1}`),
    `embed["thumbnail"]["url"]` (strict `https://`), artist, requested-by, and dedication.

Scenario 2 — Party Engine, Live Presence, Vote-to-Skip, Dedications & Spotify-Connect Transport:
  - `activeListeners` reflects anonymous SSE subscriber count (0 IPs exposed) and triggers
    presence push on subscribe/unsubscribe.
  - `POST /api/v1/rooms/{room}/transport` supports `play`, `pause`, `toggle`, `seek`, `volume`,
    `restart`, `skip`, enforces room PIN, resets transport clock on track change, and exports all
    7 exact `transport*` JSON keys (`transportSeq`, `transportPaused`, `transportPositionSec`,
    `transportUpdatedAtUnix`, `transportSeekSeq`, `transportVolume`, `transportPinTag` matching
    C# `VRVideoRules.ComputeTransportPinTag`).
  - `POST /api/v1/rooms/{room}/skip-vote` toggles per-client skip vote and automatically advances
    on democratic `voteSkipThreshold` (`2..10`) even on PIN-locked rooms.
  - `dedication` (sanitized <= 80 chars), `POST /shuffle` (keeps active Stage track untouched),
    `POST /clear-errors`, `POST /advance` with `repeatQueue`, Saved Setlists CRUD (max 3/room,
    snapshot-persisted), Live Quick Polls CRUD + voting (RAM-only, not persisted), `recentPlayed`,
    and `GET /api/v1/quick-start` (60s cached + ETag/304).

Scenario 3 — OBS Overlay `/overlay/{room}`, Showcase Web-Remote UX & 5-Language i18n Parity:
  - `GET /overlay/{room_num}` (`1..512`, `404` out-of-range, `Cache-Control: no-store`, transparent
    CSS, CSP, SSE + `state.json?peek=1`, 0 `innerHTML`/XSS sinks, valid JS syntax).
  - `PORTAL_HTML` 0 XSS sinks, 0 `.src = ""`, `node --check`, 5-language (`en`/`de`/`ja`/`fr`/`es`)
    parity across all 89 new keys with matching placeholders.
  - Node VM runtime verification of ALL Showcase UX flows: Live Pre-Listen mini-player (incl.
    `renderSpotifyImport` & `buildRadioStationCard` smoke with 0 ReferenceError), Transport Deck
    (play/pause/restart/next/seek/volume + clickable chapters), Ambient Cover-Glow, Quick-Start
    carousel, `activeListeners` pill, Floating Emoji Reactions (+ `prefers-reduced-motion`),
    Vote-to-Skip, Dedication strip, Karaoke/Subtitles Teleprompter with REAL Protocol v1 tuple
    cues `[[start, end, text], ...]`, Live Quick Polls, Queue duration + ETA + Shuffle +
    Clear-Errors, Multi-Link Bulk-Paste, Host Setlists & settings, and OBS overlay URL copy.

Scenario 4 — NS8 `manage-cache` Scopes, Cockpit `Status.vue` & `ServerLists.vue`:
  - `manage-cache/10run` strict Unix LF (0 `\\r` bytes), all 8 `VALID_SCOPES`, and E2E dispatch
    of `dns`, `negative`, `thumbnails`, `trim_heap`.
  - Backend `POST /api/v1/internal/cache` handles `status` (`thumbnailStats` + `dnsStats`) and
    `clear` for `dns`, `negative`, `thumbnails`, and `trim_heap` (returning RSS delta).
  - `Status.vue` has 0 `createSuccessNotificationForApp`, registers `Clean20` in `data()`, wires
    Thumbnails KPI + DNS `staleHits` + all 4 new ops buttons, and `de`/`en` `translation.json`
    have 100% key parity including all 12 new v2.21.0 keys.
  - `ServerLists.vue` updates `peertube-blender` to `/c/blender_open_movies` and adds optional
    `peertube-tilvids` and `peertube-framatube` presets (`recommended: false`).
"""
from __future__ import annotations

import asyncio
import http.server
import io
import json
import os
import re
import shutil
import socketserver
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from app.models import (
    CommunitySubmission,
    CustomRadioStation,
    ServerListEntrySource,
    ServerListSourceConfig,
    ServerSettings,
)
from app.overlay_html import render_overlay_html
from app.portal_html import PORTAL_HTML
from app.resolver import ChapterItem, MediaResolver, ResolvedStream
from app.rooms import RoomManager, compute_room_pin_tag
from app.security import _DNS_CACHE, _DNS_CACHE_LOCK, clear_dns_cache, get_dns_cache_stats
from app.store import StateStore
from app.updater import YtdlpUpdater
from app.webhooks import DEFAULT_DEBOUNCE_SECONDS, DiscordWebhookDispatcher

BACKEND_DIR = Path(__file__).resolve().parents[1]
NS8_ROOT = BACKEND_DIR.parent
IMAGEROOT = NS8_ROOT / "imageroot"
UI_ROOT = NS8_ROOT / "ui"

EXPECTED_LOCALES: tuple[str, ...] = ("en", "de", "ja", "fr", "es")

NEW_V221_PORTAL_I18N_KEYS: tuple[str, ...] = (
    "previewDrawerAria",
    "previewBadge",
    "previewSendStageBtn",
    "previewCloseAria",
    "btnPreviewTitle",
    "transportSeekAria",
    "transportPlayPauseTitle",
    "transportNextTitle",
    "transportVolumeAria",
    "msgAdvanceDone",
    "errAdvanceFallback",
    "chapterSeekTitle",
    "quickStartHeading",
    "quickStartTabsAria",
    "quickStartTabCharts",
    "quickStartTabRadios",
    "quickStartTabKaraoke",
    "quickStartTabCatalog",
    "quickStartTabRecent",
    "quickStartEmpty",
    "quickStartRecentEmpty",
    "roomListenersLive",
    "btnVoteSkipTitle",
    "btnVoteSkipCount",
    "msgVoteSkipUpdated",
    "msgVoteSkipTriggered",
    "errVoteSkipFallback",
    "dedicationLabel",
    "dedicationPlaceholder",
    "btnLyricsToggle",
    "lyricsHeading",
    "lyricsLangAria",
    "lyricsLangAuto",
    "lyricsLoading",
    "lyricsEmptyUnavailable",
    "pollCardAria",
    "pollLiveBadge",
    "pollTotalVotes",
    "msgPollVoted",
    "errPollVoteFallback",
    "hostPollHeading",
    "hostPollActiveBadge",
    "hostPollQuestionLabel",
    "hostPollQuestionPlaceholder",
    "hostPollOptPlaceholder1",
    "hostPollOptPlaceholder2",
    "hostPollOptPlaceholder3",
    "hostPollOptPlaceholder4",
    "hostPollStartBtn",
    "hostPollCloseBtn",
    "msgPollStarted",
    "msgPollClosed",
    "errPollInvalid",
    "errPollFallback",
    "queueTotalDurationOne",
    "queueTotalDurationMany",
    "queueEtaMins",
    "btnShuffleQueue",
    "shuffleQueueTitle",
    "msgQueueShuffled",
    "errQueueShuffleFallback",
    "btnClearErrors",
    "clearErrorsTitle",
    "msgErrorsCleared",
    "errClearErrorsFallback",
    "bulkUrlsDetected",
    "msgBulkQueueing",
    "msgBulkQueuedDone",
    "roomRepeatBadge",
    "roomRepeatQueueLabel",
    "roomDiscordNowPlayingLabel",
    "roomVoteSkipLabel",
    "voteSkipOptOff",
    "hostSetlistsHeading",
    "hostSetlistNamePlaceholder",
    "hostSetlistSaveBtn",
    "hostSetlistEmpty",
    "setlistTrackCount",
    "btnSetlistLoad",
    "btnSetlistDelete",
    "msgSetlistSaved",
    "msgSetlistLoaded",
    "msgSetlistDeleted",
    "errSetlistNameRequired",
    "errSetlistFallback",
    "obsOverlayUrlLabel",
    "obsOverlayUrlAria",
    "btnCopyOverlayLink",
    "msgOverlayLinkCopied",
)

NEW_V221_COCKPIT_I18N_KEYS: tuple[str, ...] = (
    "status.cache_trim_heap_btn",
    "status.cache_clear_dns_btn",
    "status.cache_clear_negative_btn",
    "status.cache_clear_thumbnails_btn",
    "status.cache_trim_heap_feedback_rss",
    "status.cache_trim_heap_feedback",
    "status.cache_cleared_dns_feedback",
    "status.cache_cleared_negative_feedback",
    "status.cache_cleared_thumbnails_feedback",
    "status.tel_dns_stale_hits",
    "status.tel_thumbnails_label",
    "status.tel_thumbnails_sub",
)


def _make_png_bytes(size: tuple[int, int] = (320, 180), color: tuple[int, int, int] = (24, 160, 220)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _flatten_json_keys(obj: dict[str, Any], prefix: str = "") -> set[str]:
    out: set[str] = set()
    for k, v in obj.items():
        nk = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out |= _flatten_json_keys(v, nk)
        else:
            out.add(nk)
    return out


# =============================================================================
# Scenario 1: Resolver Snapshot, 2-Slot Lookahead & Now-Playing Discord
# =============================================================================


def test_scenario1_resolver_snapshot_lookahead_and_now_playing_discord(tmp_path: Path) -> None:
    """Scenario 1: Resolver snapshot (0600, header strip, TTL deduction), 2-slot + thumb prewarm & Discord embed."""
    # 1. MediaResolver negative cache clear + positive snapshot save/load + header stripping + downtime TTL deduction
    clock = {"mono": 1000.0, "wall": 1_750_000_000.0}
    updater = YtdlpUpdater(tmp_path / "ytdlp_s1")
    r1 = MediaResolver(updater, resolve_dns=False, clock=lambda: clock["mono"])

    r1._neg_cache[("https://example.org/bad1", "pc", False)] = (clock["mono"] + 60.0, "fail1", "")
    r1._neg_cache[("https://example.org/bad2", "android", False)] = (clock["mono"] + 60.0, "fail2", "")
    assert r1.clear_negative_cache() == 2
    assert r1.clear_negative_cache() == 0

    r1._cache[("https://www.youtube.com/watch?v=keepSnap1", "pc", False)] = ResolvedStream(
        stream_url="https://cdn.example.org/keep1.mp4",
        media_type="video",
        content_type="video/mp4",
        is_live=False,
        title="Keep Snapshot Track",
        expires_at=clock["mono"] + 300.0,
        http_headers={
            "User-Agent": "VRVideoTest/2.21",
            "Referer": "https://www.youtube.com/",
            "Cookie": "SID=TOP_SECRET_COOKIE",
            "X-Emby-Token": "SECRET_JELLYFIN_TOKEN",
            "X-Plex-Token": "SECRET_PLEX_TOKEN",
            "Authorization": "Bearer TOP_SECRET",
        },
        thumbnail_url="https://i.ytimg.com/vi/keepSnap1/hqdefault.jpg",
        has_subtitles=True,
        chapters=[ChapterItem(t=0.0, title="Intro"), ChapterItem(t=90.5, title="Drop")],
        ttl_seconds=600.0,
    )
    r1._cache[("https://www.youtube.com/watch?v=shortSnap2", "pc", False)] = ResolvedStream(
        stream_url="https://cdn.example.org/short2.mp4",
        media_type="video",
        content_type="video/mp4",
        is_live=False,
        title="Soon Expiring Track",
        expires_at=clock["mono"] + 40.0,
        http_headers={},
        ttl_seconds=40.0,
    )

    snap_path = tmp_path / "resolver-cache-snapshot.json"
    saved_n = r1.save_snapshot_atomic(snap_path, wall_clock=lambda: clock["wall"])
    assert saved_n == 2
    assert snap_path.is_file()
    if os.name == "posix":
        assert stat.S_IMODE(snap_path.stat().st_mode) == 0o600

    raw_snap_text = snap_path.read_text(encoding="utf-8")
    for secret in ("TOP_SECRET_COOKIE", "SECRET_JELLYFIN_TOKEN", "SECRET_PLEX_TOKEN", "Bearer TOP_SECRET"):
        assert secret not in raw_snap_text, f"Sensitive header leaked into snapshot: {secret}"
    assert "VRVideoTest/2.21" in raw_snap_text

    # Simulate 60 seconds of server downtime: shortSnap2 (40s remaining) expires, keepSnap1 keeps ~240s
    clock["mono"] += 60.0
    clock["wall"] += 60.0
    r2 = MediaResolver(updater, resolve_dns=False, clock=lambda: clock["mono"])
    restored_n = r2.load_snapshot(snap_path, wall_clock=lambda: clock["wall"])
    assert restored_n == 1
    restored_entry = r2._cache.get(("https://www.youtube.com/watch?v=keepSnap1", "pc", False))
    assert restored_entry is not None
    assert restored_entry.title == "Keep Snapshot Track"
    assert restored_entry.has_subtitles is True
    assert len(restored_entry.chapters) == 2
    assert restored_entry.http_headers == {
        "User-Agent": "VRVideoTest/2.21",
        "Referer": "https://www.youtube.com/",
    }
    rem_after = restored_entry.expires_at - clock["mono"]
    assert 235.0 <= rem_after <= 245.0
    assert r2._cache.get(("https://www.youtube.com/watch?v=shortSnap2", "pc", False)) is None

    # Saving when empty removes stale snapshot file cleanly
    r2.clear_cache()
    assert r2.save_snapshot_atomic(snap_path, wall_clock=lambda: clock["wall"]) == 0
    assert not snap_path.exists()

    # 2. DiscordWebhookDispatcher "now_playing" category (45s debounce, thumbnail_url https-only, embed_url)
    assert DEFAULT_DEBOUNCE_SECONDS["now_playing"] == 45.0
    posted_payloads: list[dict[str, Any]] = []

    def _discord_handler(req: httpx.Request) -> httpx.Response:
        posted_payloads.append(json.loads(req.content.decode("utf-8")))
        return httpx.Response(204)

    async def _verify_webhook_unit() -> None:
        wclock = {"t": 100.0}
        async with httpx.AsyncClient(transport=httpx.MockTransport(_discord_handler)) as hc:
            disp = DiscordWebhookDispatcher(
                http_client=hc,
                dns_resolver=lambda _: ["162.159.135.232"],
                clock=lambda: wclock["t"],
            )
            cfg_off = ServerSettings(
                discordWebhookUrl="https://discord.com/api/webhooks/123456/tok_abc",
                discordNotifyEvents=False,
            )
            cfg_on = ServerSettings(
                discordWebhookUrl="https://discord.com/api/webhooks/123456/tok_abc",
                discordNotifyEvents=True,
            )
            # Disabled when discordNotifyEvents=False
            assert await disp.notify("now_playing", title="Skip", description="Off", settings=cfg_off) is False
            assert len(posted_payloads) == 0

            # Enabled -> dispatches embed with https thumbnail & room URL
            ok1 = await disp.notify(
                "now_playing",
                title="Now Playing in Room 1",
                description="**Neon Dreams**",
                settings=cfg_on,
                fields=[{"name": "Dedication", "value": "Happy Birthday Max!", "inline": False}],
                thumbnail_url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
                embed_url="https://vr.example.org/r/1",
            )
            assert ok1 is True
            assert len(posted_payloads) == 1
            emb = posted_payloads[0]["embeds"][0]
            assert emb["url"] == "https://vr.example.org/r/1"
            assert emb["thumbnail"] == {"url": "https://i.ytimg.com/vi/abc/hqdefault.jpg"}

            # Debounced inside 45s window
            wclock["t"] += 20.0
            assert await disp.notify("now_playing", title="Too Soon", description="Debounced", settings=cfg_on) is False
            assert len(posted_payloads) == 1

            # Allowed after 45s; insecure http:// thumbnail stripped while embed_url kept
            wclock["t"] += 30.0
            ok2 = await disp.notify(
                "now_playing",
                title="Now Playing #2",
                description="Second Track",
                settings=cfg_on,
                thumbnail_url="http://insecure.example.org/cover.jpg",
                embed_url="https://vr.example.org/r/2",
            )
            assert ok2 is True
            assert len(posted_payloads) == 2
            emb2 = posted_payloads[1]["embeds"][0]
            assert emb2["url"] == "https://vr.example.org/r/2"
            assert "thumbnail" not in emb2

    asyncio.run(_verify_webhook_unit())

    # 3. Full AppRuntime integration: startup/shutdown snapshot + 2-slot lookahead + thumb prewarm + Now-Playing Discord
    data_dir = tmp_path / "state_s1_app"
    ytdlp_dir = tmp_path / "ytdlp_s1_app"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=True,
            publishRadioCatalog=False,
            discordWebhookUrl="https://discord.com/api/webhooks/999000/test_tok",
            discordNotifyEvents=True,
        )
    )

    cover_png = _make_png_bytes()
    discord_calls: list[dict[str, Any]] = []
    fetched_thumbs: list[str] = []

    def _app_http_handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "discord.com":
            discord_calls.append(json.loads(req.content.decode("utf-8")))
            return httpx.Response(204)
        if req.url.path.endswith(".jpg") or req.url.path.endswith(".png"):
            fetched_thumbs.append(str(req.url))
            return httpx.Response(200, content=cover_png, headers={"Content-Type": "image/png"})
        return httpx.Response(404)

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(_app_http_handler))
    app_updater = YtdlpUpdater(ytdlp_dir)
    app_resolver = MediaResolver(app_updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=app_resolver,
        updater=app_updater,
        enable_background_tasks=False,
        http_client=mock_http,
    )
    app.state.runtime.webhook_dispatcher._resolve_dns = False
    app.state.runtime.thumbnail_proxy._resolve_dns = False

    resolved_targets: list[str] = []

    async def _fake_ytdlp_lookahead(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
        target = args[-1]
        resolved_targets.append(target)
        vid = target.split("v=")[-1]
        return {
            "title": f"Track {vid}",
            "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "url": f"https://cdn.example.org/{vid}.mp4",
            "ext": "mp4",
            "vcodec": "avc1.64001f",
            "acodec": "mp4a.40.2",
            "is_live": False,
        }

    with (
        patch.object(app_resolver, "_run_ytdlp_json", side_effect=_fake_ytdlp_lookahead),
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        # Enable opt-in Now-Playing Discord on room 0
        r_set = client.post("/api/v1/rooms/0/settings", json={"discordNotifyNowPlaying": True})
        assert r_set.status_code == 200
        assert r_set.json()["discordNotifyNowPlaying"] is True

        # Enqueue 4 tracks (slot 0 active + slots 1, 2, 3 upcoming)
        for idx in range(4):
            r_e = client.post(
                "/api/v1/rooms/0/enqueue",
                json={
                    "url": f"https://www.youtube.com/watch?v=look{idx}",
                    "title": f"Party Track {idx}",
                    "artist": f"DJ {idx}",
                    "thumbnailUrl": f"https://i.ytimg.com/vi/look{idx}/hqdefault.jpg",
                    "submittedBy": "Alice",
                    "dedication": "Happy Birthday Max!" if idx == 0 else "",
                    "playNow": idx == 0,
                },
            )
            assert r_e.status_code == 201

        # Explicitly trigger 2-slot lookahead prewarm on room 0 after clearing resolver cache
        app_resolver.clear_cache()
        resolved_targets.clear()
        fetched_thumbs.clear()
        app.state.runtime._thumb_prewarm_urls.clear()
        app.state.runtime.thumbnail_proxy.clear_cache()

        # Run prewarm via advance or direct room state check: trigger via POST /transport restart
        r_rst = client.post("/api/v1/rooms/0/transport", json={"action": "restart"})
        assert r_rst.status_code == 200
        # Wait briefly for background lookahead + thumbnail prewarm + Discord task
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if (
                any("look1" in u for u in resolved_targets)
                and any("look2" in u for u in resolved_targets)
                and len(fetched_thumbs) >= 2
                and len(discord_calls) >= 1
            ):
                break
            time.sleep(0.03)

        # Lookahead prewarms slots 1 AND 2 (NOT slot 3!) and warms their thumbnails
        assert any("look1" in u for u in resolved_targets), f"Expected slot 1 prewarmed, got {resolved_targets}"
        assert any("look2" in u for u in resolved_targets), f"Expected slot 2 prewarmed, got {resolved_targets}"
        assert not any("look3" in u for u in resolved_targets), f"Slot 3 must not be lookahead-prewarmed: {resolved_targets}"
        assert any("look1" in u for u in fetched_thumbs) and any("look2" in u for u in fetched_thumbs)

        # Now-Playing Discord embed sent with dedication, thumbnail & /r/1 link
        assert len(discord_calls) >= 1
        np_embed = discord_calls[0]["embeds"][0]
        assert "Party Track 0" in np_embed["description"]
        assert "Happy Birthday Max!" in np_embed["description"]
        assert np_embed["url"].endswith("/r/1")
        assert np_embed["thumbnail"]["url"] == "https://i.ytimg.com/vi/look0/hqdefault.jpg"

    # Shutdown persisted resolver-cache-snapshot.json -> fresh restart hydrates it!
    res_snap_file = data_dir / "resolver-cache-snapshot.json"
    assert res_snap_file.is_file()

    app_resolver_2 = MediaResolver(app_updater, resolve_dns=False)
    app2 = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=app_resolver_2,
        updater=app_updater,
        enable_background_tasks=False,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(404))),
    )
    with TestClient(app2, client=("10.88.0.1", 40000)):
        assert app_resolver_2._cache.get(("https://www.youtube.com/watch?v=look1", "pc", False)) is not None
        assert app_resolver_2._cache.get(("https://www.youtube.com/watch?v=look2", "pc", False)) is not None


# =============================================================================
# Scenario 2: Party Engine, Presence, Vote-to-Skip, Dedications & Transport API
# =============================================================================


def test_scenario2_party_engine_transport_presence_vote_skip_setlists_polls_and_quickstart(
    tmp_path: Path,
) -> None:
    """Scenario 2: End-to-end verification of all v2.21.0 Party, Transport, Setlist, Poll & Quick-Start APIs."""
    # Cross-language PIN tag bit-for-bit parity with C# VRVideoRules.ComputeTransportPinTag(7, 14, "Host2026")
    assert compute_room_pin_tag(7, 14, "Host2026") == "e3adc619"

    data_dir = tmp_path / "state_s2"
    ytdlp_dir = tmp_path / "ytdlp_s2"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=False,
            publishRadioCatalog=False,
            enableRadioDirectory=True,
            radioCustomStations=[
                CustomRadioStation(
                    name="Custom Empty-Country FM",
                    url="https://radio.example.org/custom.mp3",
                    genre="synthwave",
                    country="",
                )
            ],
            communityEnabled=True,
        )
    )
    store.save_community_entries(
        [
            CommunitySubmission(
                id="c-top-1",
                url="https://cdn.example.org/charts/hit1.mp4",
                title="Chart Topper 1",
                artist="Synth Artist",
                mediaType="video",
                playCount=42,
            )
        ]
    )
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="party-karaoke",
                title="Party Karaoke",
                kind="manual",
                entries=[
                    ServerListEntrySource(
                        url="https://cdn.example.org/karaoke/song1.mp4",
                        title="Neon Karaoke Hit",
                        subtitle="Karaoke Vocal",
                        mediaType="video",
                    ),
                    ServerListEntrySource(
                        url="https://cdn.example.org/movies/cinema1.mp4",
                        title="Open Cinema Film",
                        subtitle="Sci-Fi Feature",
                        mediaType="video",
                    ),
                ],
            )
        ]
    )

    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(404))),
    )

    with TestClient(app, client=("10.88.0.10", 41000)) as client:
        rt = app.state.runtime
        rt.room_enqueue_limiter.max_requests = 200
        # 1. Live Presence (`activeListeners`) — strictly anonymous count + SSE push on join/leave
        q1 = rt.subscribe_room_events(0, "10.88.0.10")
        assert client.get("/api/v1/rooms/0/state.json?peek=1").json()["activeListeners"] == 1
        q2 = rt.subscribe_room_events(0, "10.88.0.11")
        assert client.get("/api/v1/rooms/0/state.json?peek=1").json()["activeListeners"] == 2
        ev_join = q1.get_nowait()
        assert ev_join is not None and ev_join["event"] == "state" and ev_join["data"]["activeListeners"] == 2
        rt.unsubscribe_room_events(0, "10.88.0.11", q2)
        ev_leave = q1.get_nowait()
        assert ev_leave is not None and ev_leave["data"]["activeListeners"] == 1
        rt.unsubscribe_room_events(0, "10.88.0.10", q1)
        assert client.get("/api/v1/rooms/0/state.json?peek=1").json()["activeListeners"] == 0

        # 2. Enqueue with dedication sanitization (<=80 chars, control chars stripped) & PIN lock
        assert client.post("/api/v1/rooms/0/pin", json={"pin": "2468"}).status_code == 200
        long_ded = "Happy Birthday\x07 Max! " + ("X" * 90)
        r_enq1 = client.post(
            "/api/v1/rooms/0/enqueue",
            json={
                "url": "https://cdn.example.org/stage1.mp4",
                "title": "Stage Song 1",
                "artist": "Band One",
                "duration": 240.0,
                "dedication": long_ded,
                "pin": "2468",
                "playNow": True,
            },
        )
        assert r_enq1.status_code == 201
        item1 = r_enq1.json()["item"]
        assert "\x07" not in item1["dedication"]
        assert len(item1["dedication"]) <= 80
        assert item1["dedication"].startswith("Happy Birthday")
        assert item1["skipVotes"] == 0

        # 3. Spotify-Connect Transport Deck API + PIN enforcement + all 7 transport* keys
        # Wrong PIN -> 403
        assert client.post("/api/v1/rooms/0/transport", json={"action": "pause", "pin": "0000"}).status_code == 403

        # Pause
        r_pause = client.post("/api/v1/rooms/0/transport", json={"action": "pause", "pin": "2468"})
        assert r_pause.status_code == 200
        st_p = r_pause.json()["state"]
        assert st_p["transportSeq"] == 1
        assert st_p["transportPaused"] is True
        assert st_p["transportSeekSeq"] == 0
        assert st_p["transportVolume"] == -1.0
        assert st_p["transportPinTag"] == compute_room_pin_tag(0, 1, "2468")
        assert st_p["transportUpdatedAtUnix"] > 0

        # Toggle -> resumes
        r_tog = client.post("/api/v1/rooms/0/transport", json={"action": "toggle", "pin": "2468"})
        assert r_tog.status_code == 200
        assert r_tog.json()["state"]["transportPaused"] is False
        assert r_tog.json()["state"]["transportSeq"] == 2

        # Seek (clamped to duration 240)
        r_seek = client.post("/api/v1/rooms/0/transport", json={"action": "seek", "positionSec": 95.5, "pin": "2468"})
        assert r_seek.status_code == 200
        st_s = r_seek.json()["state"]
        assert st_s["transportPositionSec"] == 95.5
        assert st_s["transportSeekSeq"] == 1
        assert st_s["transportPinTag"] == compute_room_pin_tag(0, st_s["transportSeq"], "2468")

        r_seek_hi = client.post("/api/v1/rooms/0/transport", json={"action": "seek", "positionSec": 9999.0, "pin": "2468"})
        assert r_seek_hi.status_code == 200
        assert r_seek_hi.json()["state"]["transportPositionSec"] == 240.0

        # Volume (0..1 clamp & -1 inherit)
        r_vol = client.post("/api/v1/rooms/0/transport", json={"action": "volume", "volume": 0.65, "pin": "2468"})
        assert r_vol.status_code == 200
        assert r_vol.json()["state"]["transportVolume"] == 0.65
        r_vol_inh = client.post("/api/v1/rooms/0/transport", json={"action": "volume", "volume": -0.5, "pin": "2468"})
        assert r_vol_inh.status_code == 200
        assert r_vol_inh.json()["state"]["transportVolume"] == -1.0

        # Restart -> resets position to 0, unpaused, increments seekSeq
        r_rst = client.post("/api/v1/rooms/0/transport", json={"action": "restart", "pin": "2468"})
        assert r_rst.status_code == 200
        st_r = r_rst.json()["state"]
        assert st_r["transportPositionSec"] == 0.0
        assert st_r["transportPaused"] is False
        assert st_r["transportSeekSeq"] == 3

        # 4. Settings validation (`voteSkipThreshold` rejects 1, accepts 2..10 & 0) + Democratic Vote-to-Skip
        assert client.post("/api/v1/rooms/0/settings", json={"voteSkipThreshold": 1, "pin": "2468"}).status_code == 400
        r_vs_set = client.post(
            "/api/v1/rooms/0/settings",
            json={"voteSkipThreshold": 2, "repeatQueue": False, "pin": "2468"},
        )
        assert r_vs_set.status_code == 200
        assert r_vs_set.json()["voteSkipThreshold"] == 2

        # Queue 3 more tracks so we have 4 total (active = Stage Song 1)
        for i in (2, 3, 4):
            assert client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": f"https://cdn.example.org/stage{i}.mp4", "title": f"Stage Song {i}", "duration": 180.0, "pin": "2468"},
            ).status_code == 201

        # Guest 1 votes to skip -> 1/2, toggles off -> 0/2, toggles on -> 1/2
        r_v1 = client.post("/api/v1/rooms/0/skip-vote")
        assert r_v1.status_code == 200
        assert r_v1.json()["voted"] is True and r_v1.json()["skipVotes"] == 1 and r_v1.json()["triggered"] is False
        r_v1_off = client.post("/api/v1/rooms/0/skip-vote")
        assert r_v1_off.json()["voted"] is False and r_v1_off.json()["skipVotes"] == 0
        assert client.post("/api/v1/rooms/0/skip-vote").json()["skipVotes"] == 1

        # Guest 2 (different IP, NO PIN!) hits threshold 2/2 -> auto-advances PIN-locked room!
        guest2 = TestClient(app, client=("10.88.0.22", 41001))
        r_v2 = guest2.post("/api/v1/rooms/0/skip-vote")
        assert r_v2.status_code == 200
        assert r_v2.json()["triggered"] is True
        st_after_skip = r_v2.json()["state"]
        assert st_after_skip["items"][0]["title"] == "Stage Song 2"
        assert st_after_skip["transportPaused"] is False
        assert st_after_skip["transportPositionSec"] == 0.0

        # 5. Shuffle (keeps active Stage item fixed) & Clear-Errors
        for i in (5, 6):
            assert client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": f"https://cdn.example.org/stage{i}.mp4", "title": f"Stage Song {i}", "pin": "2468"},
            ).status_code == 201
        assert client.post("/api/v1/rooms/0/shuffle", json={"pin": "0000"}).status_code == 403
        r_shuf = client.post("/api/v1/rooms/0/shuffle", json={"pin": "2468"})
        assert r_shuf.status_code == 200
        assert r_shuf.json()["shuffled"] >= 3
        assert r_shuf.json()["state"]["items"][0]["title"] == "Stage Song 2"

        # Mark one queued item as error -> clear-errors removes only the errored track
        err_dyn = r_shuf.json()["state"]["items"][-1]["dynSlot"]
        rt.room_manager.set_item_playback_status(0, dyn_slot=err_dyn, status="error", error_code="BROKEN", error_message="404")
        assert client.post("/api/v1/rooms/0/clear-errors", json={"pin": "0000"}).status_code == 403
        r_clr = client.post("/api/v1/rooms/0/clear-errors", json={"pin": "2468"})
        assert r_clr.status_code == 200
        assert r_clr.json()["removed"] == 1
        assert all(it["playbackStatus"] != "error" for it in r_clr.json()["state"]["items"])

        # 6. Advance with repeatQueue=True re-appends valid active track to tail
        assert client.post("/api/v1/rooms/0/settings", json={"repeatQueue": True, "pin": "2468"}).status_code == 200
        active_title_before = client.get("/api/v1/rooms/0/state.json").json()["items"][0]["title"]
        r_adv = client.post("/api/v1/rooms/0/advance", json={"pin": "2468"})
        assert r_adv.status_code == 200
        assert r_adv.json()["repeated"] is True
        adv_items = r_adv.json()["state"]["items"]
        assert adv_items[-1]["title"] == active_title_before
        assert adv_items[0]["title"] != active_title_before

        # 7. Saved Setlists CRUD (max 3/room, snapshot persistence)
        p_ids: list[str] = []
        for idx, pname in enumerate(("Warmup Set", "Peak Hour", "Afterparty")):
            r_sl = client.post("/api/v1/rooms/0/setlists", json={"name": pname, "pin": "2468"})
            assert r_sl.status_code == 201
            p_ids.append(r_sl.json()["preset"]["id"])
        # 4th distinct preset rejected with 400
        assert client.post("/api/v1/rooms/0/setlists", json={"name": "Overflow Set", "pin": "2468"}).status_code == 400

        # Snapshot persistence: savedSetlists & dedication & repeatQueue & voteSkipThreshold survive; activePoll does NOT!
        r_poll = client.post(
            "/api/v1/rooms/0/poll",
            json={"question": "Next genre?", "options": ["Synthwave", "Rock", "J-Pop"], "pin": "2468"},
        )
        assert r_poll.status_code == 201
        assert r_poll.json()["poll"]["question"] == "Next genre?"

        # Guest votes on poll & switches vote
        r_pv1 = client.post("/api/v1/rooms/0/poll/vote", json={"optionIndex": 0})
        assert r_pv1.status_code == 200
        assert r_pv1.json()["poll"]["totalVotes"] == 1
        assert r_pv1.json()["poll"]["options"][0]["votes"] == 1
        r_pv2 = client.post("/api/v1/rooms/0/poll/vote", json={"optionIndex": 2})
        assert r_pv2.json()["poll"]["totalVotes"] == 1
        assert r_pv2.json()["poll"]["options"][0]["votes"] == 0
        assert r_pv2.json()["poll"]["options"][2]["votes"] == 1

        # Verify RoomManager snapshot export/import preserves setlists & party settings, drops RAM-only poll
        snap = rt.room_manager.export_snapshot()
        rm_restored = RoomManager()
        assert rm_restored.import_snapshot(snap) >= 1
        st_restored = rm_restored.get_state(0)
        assert st_restored["voteSkipThreshold"] == 2
        assert st_restored["repeatQueue"] is True
        assert len(st_restored["savedSetlists"]) == 3
        assert st_restored["activePoll"] is None

        # Close poll (host PIN required)
        assert client.delete("/api/v1/rooms/0/poll", params={"pin": "0000"}).status_code == 403
        r_pclose = client.delete("/api/v1/rooms/0/poll", params={"pin": "2468"})
        assert r_pclose.status_code == 200
        assert r_pclose.json()["state"]["activePoll"] is None

        # Clear queue, load saved setlist preset, then delete preset
        assert client.delete("/api/v1/rooms/0", params={"pin": "2468"}).status_code == 200
        r_load = client.post(f"/api/v1/rooms/0/setlists/{p_ids[0]}/load", json={"pin": "2468"})
        assert r_load.status_code == 200
        assert r_load.json()["loaded"] >= 3
        assert len(r_load.json()["state"]["items"]) >= 3

        r_del_sl = client.delete(f"/api/v1/rooms/0/setlists/{p_ids[2]}", params={"pin": "2468"})
        assert r_del_sl.status_code == 200
        assert len(r_del_sl.json()["state"]["savedSetlists"]) == 2

        # 8. recentPlayed populated from session history & GET /api/v1/quick-start (cached + ETag/304)
        st_final = client.get("/api/v1/rooms/0/state.json").json()
        assert len(st_final["recentPlayed"]) >= 1
        assert len(st_final["recentPlayed"]) <= 8

        r_qs = client.get("/api/v1/quick-start")
        assert r_qs.status_code == 200
        assert "max-age=60" in r_qs.headers.get("cache-control", "")
        qs_etag = r_qs.headers.get("etag", "")
        assert qs_etag
        assert client.get("/api/v1/quick-start", headers={"If-None-Match": qs_etag}).status_code == 304
        qs_body = r_qs.json()
        assert len(qs_body["topCharts"]) >= 1 and qs_body["topCharts"][0]["title"] == "Chart Topper 1"
        assert len(qs_body["radios"]) >= 1
        assert any(it["title"] == "Neon Karaoke Hit" for it in qs_body["karaoke"])
        assert any(it["title"] == "Open Cinema Film" for it in qs_body["catalogHighlights"])


# =============================================================================
# Scenario 3: OBS Overlay, Showcase Web-Remote UX & 5-Language i18n Parity
# =============================================================================


def test_scenario3_obs_overlay_and_showcase_webremote_node_vm_runtime(tmp_path: Path) -> None:
    """Scenario 3: /overlay/{room_num} security/SSE + PORTAL_HTML i18n parity + Node VM E2E Showcase UX."""
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for Scenario 3 syntax and VM runtime checks"

    # 1. OBS Overlay HTTP endpoint & rendering checks
    data_dir = tmp_path / "state_s3"
    ytdlp_dir = tmp_path / "ytdlp_s3"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(404))),
    )
    with TestClient(app) as client:
        assert client.get("/overlay/0").status_code == 404
        assert client.get("/overlay/513").status_code == 404

        r_ov = client.get("/overlay/1?theme=neon&compact=1&align=right")
        assert r_ov.status_code == 200
        assert r_ov.headers.get("cache-control") == "no-store"
        assert r_ov.headers.get("x-content-type-options") == "nosniff"
        ov_html = r_ov.text
        assert "background: transparent" in ov_html
        assert 'class="theme-neon align-right is-compact"' in ov_html
        assert "/api/v1/rooms/" in ov_html and "/events" in ov_html
        assert "/state.json?peek=1" in ov_html
        assert "/api/v1/dyn/thumb/" in ov_html
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
            assert sink not in ov_html, f"Forbidden XSS sink in overlay HTML: {sink}"

        ov_script = re.search(r"<script>(.*?)</script>", ov_html, re.S)
        assert ov_script is not None
        ov_js = tmp_path / "overlay_v221.js"
        ov_js.write_text(ov_script.group(1), encoding="utf-8")
        ov_chk = subprocess.run([node_bin, "--check", str(ov_js)], capture_output=True, text=True)
        assert ov_chk.returncode == 0, f"Overlay JS syntax error:\n{ov_chk.stderr}"

    # Invalid theme/align sanitize safely to defaults
    ov_safe = render_overlay_html(0, theme="evil<script>", align="center")
    assert 'class="theme-glass align-left"' in ov_safe
    assert "evil<script>" not in ov_safe

    # 2. PORTAL_HTML markup, XSS, `.src = ""` guard & JS syntax check
    for needle in (
        'id="previewDrawer"',
        'id="previewMediaEl"',
        'id="previewSendStageBtn"',
        'id="stageTransportDeck"',
        'id="transportSeekRange"',
        'id="transportPlayPauseBtn"',
        'id="transportVolumeRange"',
        'id="voteSkipBtn"',
        'id="nowPlayingLyricsBtn"',
        'id="nowPlayingLyricsPanel"',
        'id="nowPlayingDedication"',
        'id="quickStartStrip"',
        'id="roomListenersPill"',
        'id="floatingReactionsLayer"',
        'id="roomPollCard"',
        'id="roomQueueDuration"',
        'id="shuffleQueueBtn"',
        'id="clearErrorItemsBtn"',
        'id="dedicationInput"',
        'id="directBulkBadge"',
        'id="roomOverlayUrlInput"',
        'id="roomRepeatQueueToggle"',
        'id="roomDiscordNowPlayingToggle"',
        'id="roomVoteSkipSelect"',
        'id="hostSetlistNameInput"',
        'id="hostPollQuestionInput"',
    ):
        assert needle in PORTAL_HTML, f"Missing expected v2.21.0 portal element: {needle}"

    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in PORTAL_HTML, f"Forbidden XSS sink in PORTAL_HTML: {sink}"
    assert '.src = ""' not in PORTAL_HTML

    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None
    js_file = tmp_path / "portal_v221.js"
    js_file.write_text(script_match.group(1), encoding="utf-8")
    chk_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert chk_proc.returncode == 0, f"Portal JS syntax error:\n{chk_proc.stderr}"

    # 3. Node VM E2E runtime verification of ALL v2.21.0 Showcase UX flows + 5-locale parity
    harness = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const src = fs.readFileSync(process.argv[2], "utf8").replace(/\r\n/g, "\n");
const newKeys = JSON.parse(process.argv[3]);
const locales = ["en", "de", "ja", "fr", "es"];

class FakeClassList {
  constructor(initial = []) { this._set = new Set(initial); }
  add(...names) { names.forEach((n) => n && this._set.add(n)); }
  remove(...names) { names.forEach((n) => n && this._set.delete(n)); }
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

class FakeStyle {
  setProperty(k, v) { this[k] = String(v); }
  removeProperty(k) { delete this[k]; }
}

class FakeElement {
  constructor(tagName, id = "") {
    this.tagName = String(tagName || "DIV").toUpperCase();
    this.id = id;
    this.children = [];
    this.parentNode = null;
    this.attrs = {};
    this.style = new FakeStyle();
    this.dataset = {};
    this.classList = new FakeClassList();
    this._className = "";
    this.textContent = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.hidden = false;
    this.src = "";
    this.max = "";
    this.rows = 2;
    this.listeners = {};
    this.pausedCalled = 0;
    this.playCalled = 0;
    this.loadCalled = 0;
  }
  get className() { return this._className; }
  set className(val) {
    this._className = String(val || "");
    this.classList = new FakeClassList(this._className.split(/\s+/).filter(Boolean));
  }
  get firstChild() { return this.children.length ? this.children[0] : null; }
  appendChild(child) {
    if (child) { child.parentNode = this; this.children.push(child); }
    return child;
  }
  removeChild(child) {
    const idx = this.children.indexOf(child);
    if (idx >= 0) { this.children.splice(idx, 1); child.parentNode = null; }
    return child;
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  removeAttribute(k) { delete this.attrs[k]; if (k === "src") this.src = ""; }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatchEvent(type, ev = {}) {
    const list = this.listeners[type] || [];
    for (const fn of list) fn(Object.assign({ target: this, preventDefault() {} }, ev));
  }
  click() { this.dispatchEvent("click", {}); }
  pause() { this.pausedCalled += 1; }
  play() { this.playCalled += 1; return Promise.resolve(); }
  load() { this.loadCalled += 1; }
  scrollIntoView() {}
  getContext(kind) {
    if (this.tagName === "CANVAS" && kind === "2d") {
      return {
        drawImage() {},
        getImageData() {
          const arr = new Uint8ClampedArray(8 * 8 * 4);
          for (let i = 0; i < arr.length; i += 4) {
            arr[i] = 220; arr[i + 1] = 40; arr[i + 2] = 140; arr[i + 3] = 255;
          }
          return { data: arr };
        },
      };
    }
    return null;
  }
  querySelectorAll(sel) {
    const out = [];
    const roleMatch = /^\[data-role="([^"]+)"\]$/.exec(sel);
    const clsMatch = /^\.([a-zA-Z0-9_-]+)$/.exec(sel);
    const qsTabMatch = /^button\[data-qs-tab\]$/.exec(sel);
    const walk = (node) => {
      for (const ch of node.children) {
        if (roleMatch && ch.getAttribute("data-role") === roleMatch[1]) out.push(ch);
        else if (clsMatch && ch.classList.contains(clsMatch[1])) out.push(ch);
        else if (qsTabMatch && ch.tagName === "BUTTON" && ch.hasAttribute("data-qs-tab")) out.push(ch);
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
      : (id === "previewMediaEl" ? "VIDEO"
      : (id === "directTabUrlInput" ? "TEXTAREA"
      : ((id.endsWith("Select")) ? "SELECT"
      : ((id.endsWith("Input") || id.endsWith("Toggle") || id.endsWith("Range") || id === "liveQuery") ? "INPUT" : "DIV")))));
    const el = new FakeElement(tag, id);
    if (
      id === "previewDrawer" ||
      id === "stageTransportDeck" ||
      id === "nowPlayingLyricsPanel" ||
      id === "nowPlayingDedication" ||
      id === "roomListenersPill" ||
      id === "voteSkipBtn" ||
      id === "roomPollCard" ||
      id === "clearErrorItemsBtn" ||
      id === "directBulkBadge" ||
      id === "portalToast" ||
      id === "roomRepeatBadge"
    ) {
      el.classList.add("hidden");
    }
    if (id === "quickStartTabs") {
      for (const tabKey of ["topCharts", "radios", "karaoke", "catalogHighlights", "recentPlayed"]) {
        const tb = new FakeElement("BUTTON");
        tb.setAttribute("data-qs-tab", tabKey);
        el.appendChild(tb);
      }
    }
    if (id === "lyricsLangSelect") el.value = "auto";
    if (id === "roomVoteSkipSelect") el.value = "0";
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
  createTextNode: (txt) => { const tn = new FakeElement("#TEXT"); tn.textContent = String(txt || ""); return tn; },
  addEventListener: (type, fn) => {
    if (!docListeners[type]) docListeners[type] = [];
    docListeners[type].push(fn);
  },
  dispatchEvent: (type, ev) => {
    for (const fn of (docListeners[type] || [])) fn(ev);
  },
};

let reducedMotion = false;
const clipboardWrites = [];
const fetchCalls = [];
let subsMode = "tuples";
let currentStatePayload = { room: 0, revision: 1, items: [] };

function jsonResp(status, payload) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: () => Promise.resolve(JSON.stringify(payload)),
    json: () => Promise.resolve(payload),
  };
}

function fakeFetch(url, opts = {}) {
  const req = {
    url: String(url),
    method: String((opts && opts.method) || "GET").toUpperCase(),
    body: opts && opts.body ? JSON.parse(opts.body) : null,
  };
  fetchCalls.push(req);
  if (req.url === "/api/v1/quick-start") {
    return Promise.resolve(jsonResp(200, {
      topCharts: [{ url: "https://youtu.be/chart1", title: "Top Hit 1", artist: "Artist 1", mediaType: "video", duration: 200, thumbnailUrl: "https://i.ytimg.com/vi/chart1/hqdefault.jpg" }],
      radios: [{ url: "https://radio.example.org/stream.mp3", title: "Synth FM", artist: "DE", mediaType: "audio", duration: 0, thumbnailUrl: "" }],
      karaoke: [{ url: "https://youtu.be/kara1", title: "Karaoke Anthem", artist: "Singer", mediaType: "video", duration: 210, thumbnailUrl: "" }],
      catalogHighlights: [{ url: "https://cdn.example.org/movie.mp4", title: "Blender Movie", artist: "Studio", mediaType: "video", duration: 600, thumbnailUrl: "" }],
    }));
  }
  if (req.url.startsWith("/api/v1/dyn/subs/")) {
    if (subsMode === "404") return Promise.resolve(jsonResp(404, { error: { code: "SLOT_NOT_FOUND", message: "No subs" } }));
    // REAL Protocol v1 subtitles.py tuple format: [[start, end, text], ...]
    return Promise.resolve(jsonResp(200, {
      protocolVersion: 1,
      lang: "en",
      source: "lrclib",
      isLyrics: true,
      cues: [
        [0.0, 4.5, "Welcome to the neon stage"],
        [4.5, 10.0, "Sing along in VRChat tonight"],
        [10.0, 16.0, "Final chorus rising high"],
      ],
    }));
  }
  if (req.url.endsWith("/skip-vote")) {
    return Promise.resolve(jsonResp(200, { ok: true, voted: true, skipVotes: 2, threshold: 3, triggered: false }));
  }
  if (req.url.endsWith("/shuffle")) {
    return Promise.resolve(jsonResp(200, { ok: true, shuffled: 2 }));
  }
  if (req.url.endsWith("/clear-errors")) {
    return Promise.resolve(jsonResp(200, { ok: true, removed: 1 }));
  }
  if (req.url.endsWith("/advance")) {
    return Promise.resolve(jsonResp(200, { ok: true, repeated: false }));
  }
  if (req.url.endsWith("/poll/vote")) {
    return Promise.resolve(jsonResp(200, {
      ok: true,
      poll: {
        id: "poll1",
        question: "Next vibe?",
        totalVotes: 3,
        options: [
          { index: 0, label: "Synthwave", votes: 2 },
          { index: 1, label: "Rock", votes: 1 },
        ],
      },
    }));
  }
  if (req.url.endsWith("/setlists")) {
    return Promise.resolve(jsonResp(201, { ok: true, preset: { id: "sl1", name: "Friday Mix", count: 2 } }));
  }
  if (req.url.includes("/setlists/") && req.url.endsWith("/load")) {
    return Promise.resolve(jsonResp(200, { ok: true, loaded: 2 }));
  }
  if (req.url.endsWith("/enqueue")) {
    return Promise.resolve(jsonResp(201, { ok: true, slot: 0, seq: 10 }));
  }
  if (req.url.includes("/state.json")) {
    return Promise.resolve(jsonResp(200, currentStatePayload));
  }
  return Promise.resolve(jsonResp(200, { ok: true }));
}

const storageMap = new Map();
const sandbox = {
  console,
  URL,
  URLSearchParams,
  Uint8ClampedArray,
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
  setTimeout: () => 1,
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
    vibrate: () => true,
    clipboard: { writeText: (txt) => { clipboardWrites.push(String(txt)); return Promise.resolve(); } },
  },
  window: {
    location: { origin: "https://vrvideo.example.org", pathname: "/", search: "", hash: "" },
    history: { replaceState() {} },
    addEventListener() {},
    matchMedia: (q) => ({ matches: q.includes("prefers-reduced-motion") ? reducedMotion : false, addEventListener() {} }),
  },
};
sandbox.self = sandbox.window;
sandbox.globalThis = sandbox;

const iifeOpen = /^\s*\(function\s*\(\)\s*\{/.exec(src);
assert(iifeOpen, "Expected portal IIFE wrapper");
const iifeCloseIdx = src.lastIndexOf("})();");
assert(iifeCloseIdx > iifeOpen[0].length, "Expected portal IIFE closing");
const unwrapped = src.slice(iifeOpen[0].length, iifeCloseIdx);

vm.runInNewContext(
  unwrapped + "\nthis.__api = { I18N, renderRoomQueue, renderSpotifyImport, buildRadioStationCard, openMediaPreview, closeMediaPreview, sampleStageAmbientGlow, loadQuickStart, renderQuickStartStrip, showReactionBurst, sendToRoom, sendDirectTabUrl, updateDirectBulkBadge, updateRoomQrShareCard, setRoomsEnabled: (v) => { roomsEnabled = v; }, setRoomShutdown: (v) => { roomShutdown = v; } };",
  sandbox
);

const api = sandbox.__api;
const flush = () => new Promise((r) => setImmediate(r));

(async () => {
  // 1. 5-language i18n parity & matching placeholders for all 89 new keys
  const phRe = /\{[a-zA-Z0-9_]+\}/g;
  for (const key of newKeys) {
    assert(typeof api.I18N.en[key] === "string" && api.I18N.en[key].trim().length > 0, `Missing en.${key}`);
    const enPh = (api.I18N.en[key].match(phRe) || []).sort();
    for (const lang of locales) {
      const val = api.I18N[lang][key];
      assert(typeof val === "string" && val.trim().length > 0, `Missing ${lang}.${key}`);
      assert.deepStrictEqual((val.match(phRe) || []).sort(), enPh, `Placeholder mismatch on ${lang}.${key}`);
    }
  }

  api.setRoomsEnabled(true);
  api.setRoomShutdown(false);

  // 2. Regression check: renderSpotifyImport & buildRadioStationCard MUST NOT throw ReferenceError (epEntry bug)
  api.renderSpotifyImport({
    title: "Neon Playlist",
    tracks: [{ title: "Track SP1", artist: "Artist SP1", duration: 195, fallbackUrl: "https://youtu.be/sp1" }],
  }, "https://open.spotify.com/playlist/123");
  assert(getEl("searchResults").querySelectorAll('[data-role="preview-media"]').length >= 1, "Spotify preview btn missing");

  const radioCard = api.buildRadioStationCard({
    name: "Cyber Radio FM",
    url: "https://radio.example.org/cyber.mp3",
    country: "DE",
    tags: "synthwave",
    codec: "MP3",
    bitrate: 192,
  }, "Room 1");
  assert(radioCard.querySelectorAll('[data-role="preview-media"]').length === 1, "Radio card should have exactly 1 preview btn");

  // 3. Live Pre-Listen Mini-Player Drawer
  api.openMediaPreview({ url: "https://radio.example.org/cyber.mp3", title: "Cyber Radio FM", mediaType: "audio" });
  assert.strictEqual(getEl("previewDrawer").classList.contains("hidden"), false);
  assert.strictEqual(getEl("previewTitle").textContent, "Cyber Radio FM");
  assert.strictEqual(getEl("previewMediaEl").src, "/api/v1/r/pc?u=" + encodeURIComponent("https://radio.example.org/cyber.mp3") + "&media=audio");
  // Escape dismisses drawer & cleans src without assigning ""
  doc.dispatchEvent("keydown", { key: "Escape", target: doc.body, preventDefault() {} });
  assert.strictEqual(getEl("previewDrawer").classList.contains("hidden"), true);
  assert.strictEqual(getEl("previewMediaEl").src, "");
  assert(getEl("previewMediaEl").pausedCalled >= 1);

  // Send to Stage from Preview drawer
  fetchCalls.length = 0;
  api.openMediaPreview({ url: "https://youtu.be/prev1", title: "Preview Track", mediaType: "video" });
  getEl("previewSendStageBtn").click();
  await flush();
  assert.strictEqual(getEl("previewDrawer").classList.contains("hidden"), true);
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/enqueue" && c.body.url === "https://youtu.be/prev1" && c.body.playNow === true));

  // 4. Render rich room state: Listeners, Repeat badge, Dedication, Transport Deck, Clickable Chapters, Vote-Skip, Queue ETA/Shuffle/Clear-Errors, Poll, Setlists
  const nowUnix = Date.now() / 1000;
  currentStatePayload = {
    room: 0,
    revision: 12,
    serverNowUnix: nowUnix,
    activeListeners: 12,
    voteSkipThreshold: 3,
    repeatQueue: true,
    discordNotifyNowPlaying: true,
    transportSeq: 4,
    transportPaused: false,
    transportPositionSec: 6.0,
    transportUpdatedAtUnix: nowUnix,
    transportSeekSeq: 1,
    transportVolume: 0.72,
    savedSetlists: [{ id: "sl1", name: "Friday Mix", count: 3 }],
    activePoll: {
      id: "poll1",
      question: "Next vibe?",
      totalVotes: 2,
      options: [
        { index: 0, label: "Synthwave", votes: 1 },
        { index: 1, label: "Rock", votes: 1 },
      ],
    },
    recentPlayed: [{ url: "https://youtu.be/rec1", title: "Recent Hit", artist: "DJ Rec", mediaType: "video", duration: 180, thumbnailUrl: "" }],
    items: [
      {
        slot: 0, seq: 1, dynSlot: 5, title: "Active Neon Song", sourceUrl: "https://youtu.be/act1",
        mediaType: "video", duration: 240, hasThumbnail: true, hasSubtitles: true,
        dedication: "Happy Birthday Max!", skipVotes: 1, playbackStatus: "ready",
        chapters: [{ t: 0, title: "Intro" }, { t: 75, title: "Chorus" }],
      },
      {
        slot: 1, seq: 2, dynSlot: 6, title: "Next Song", sourceUrl: "https://youtu.be/next2",
        mediaType: "video", duration: 300, hasThumbnail: false, playbackStatus: "ready",
      },
      {
        slot: 2, seq: 3, dynSlot: 7, title: "Broken Track", sourceUrl: "https://youtu.be/err3",
        mediaType: "video", duration: 180, hasThumbnail: false, playbackStatus: "error",
      },
    ],
  };
  api.renderRoomQueue(currentStatePayload);

  assert.strictEqual(getEl("roomListenersPill").classList.contains("hidden"), false);
  assert(getEl("roomListenersPill").textContent.includes("12"));
  assert.strictEqual(getEl("roomRepeatBadge").classList.contains("hidden"), false);
  assert.strictEqual(getEl("nowPlayingDedication").classList.contains("hidden"), false);
  assert(getEl("nowPlayingDedication").textContent.includes("Happy Birthday Max!"));
  assert.strictEqual(getEl("stageTransportDeck").classList.contains("hidden"), false);
  assert.strictEqual(getEl("transportVolumeRange").value, "72");
  assert.strictEqual(getEl("voteSkipBtn").classList.contains("hidden"), false);
  assert(getEl("voteSkipBtn").textContent.includes("1/3"));
  assert.strictEqual(getEl("roomQueueDuration").classList.contains("hidden"), false);
  assert.strictEqual(getEl("clearErrorItemsBtn").classList.contains("hidden"), false);
  assert(getEl("roomQueueItems").querySelectorAll(".queue-eta-pill").length >= 1, "Expected ETA pill on upcoming row");

  // Ambient cover glow sampler on thumb load
  getEl("nowPlayingThumbImg").dispatchEvent("load");
  assert.strictEqual(getEl("nowPlayingCard").classList.contains("has-ambient-glow"), true);
  assert(Boolean(getEl("nowPlayingCard").style["--stage-glow-rgb"]), "Expected --stage-glow-rgb CSS var");

  // Transport Deck actions: Restart, Play/Pause, Next, Seek, Volume, Clickable Chapter
  fetchCalls.length = 0;
  getEl("transportRestartBtn").click();
  getEl("transportPlayPauseBtn").click();
  getEl("transportNextBtn").click();
  getEl("transportSeekRange").value = "120";
  getEl("transportSeekRange").dispatchEvent("change");
  getEl("transportVolumeRange").value = "55";
  getEl("transportVolumeRange").dispatchEvent("change");
  const chBtns = getEl("nowPlayingChaptersWrap").querySelectorAll(".chapter-chip");
  assert.strictEqual(chBtns.length, 2);
  chBtns[1].click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/transport" && c.body.action === "restart"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/transport" && c.body.action === "toggle"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/advance"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/transport" && c.body.action === "seek" && c.body.positionSec === 120));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/transport" && c.body.action === "volume" && c.body.volume === 0.55));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/transport" && c.body.action === "seek" && c.body.positionSec === 75));

  // 5. Karaoke / Subtitles Teleprompter against REAL Protocol v1 tuple cues [[start, end, text], ...]
  fetchCalls.length = 0;
  getEl("nowPlayingLyricsBtn").click();
  await flush();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/dyn/subs/5.json?lang=auto"));
  const cueRows = getEl("nowPlayingLyricsBody").querySelectorAll(".lyrics-cue-row");
  assert.strictEqual(cueRows.length, 3, `Expected 3 rendered tuple lyrics cues, got ${cueRows.length}`);
  assert(cueRows[1].children[1].textContent.includes("Sing along in VRChat tonight"));
  assert.strictEqual(cueRows[1].classList.contains("is-active"), true, "Expected cue #2 (4.5..10s) highlighted at 6s");
  // Clicking cue #3 seeks to 10s
  cueRows[2].click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/transport" && c.body.action === "seek" && c.body.positionSec === 10));
  // 404 subtitles shows clean empty state
  subsMode = "404";
  getEl("lyricsLangSelect").value = "ja";
  getEl("lyricsLangSelect").dispatchEvent("change");
  await flush();
  await flush();
  assert.strictEqual(getEl("nowPlayingLyricsBody").querySelectorAll(".lyrics-empty").length, 1);

  // 6. Floating Reactions (normal vs prefers-reduced-motion)
  api.showReactionBurst("fire", "Max");
  assert.strictEqual(getEl("floatingReactionsLayer").children.length, 4);
  reducedMotion = true;
  api.showReactionBurst("heart", "Max");
  assert.strictEqual(getEl("floatingReactionsLayer").children.length, 4, "Reduced motion must not spawn new particles");
  reducedMotion = false;

  // 7. Vote-to-Skip, Shuffle, Clear-Errors & Poll Voting
  fetchCalls.length = 0;
  getEl("voteSkipBtn").click();
  getEl("shuffleQueueBtn").click();
  getEl("clearErrorItemsBtn").click();
  const pollOptBtns = getEl("roomPollOptions").querySelectorAll('[data-role="poll-vote-option"]');
  assert.strictEqual(pollOptBtns.length, 2);
  pollOptBtns[0].click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/skip-vote"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/shuffle"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/clear-errors"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/poll/vote" && c.body.optionIndex === 0));

  // 8. Dedication input included on sendToRoom & cleared after submit
  fetchCalls.length = 0;
  getEl("dedicationInput").value = "Cheers everyone!";
  api.sendToRoom({ url: "https://youtu.be/ded1", title: "Ded Song", mediaType: "video" }, null, new FakeElement("DIV"), true);
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/enqueue" && c.body.dedication === "Cheers everyone!"));
  assert.strictEqual(getEl("dedicationInput").value, "");

  // 9. Multi-Link Bulk-Paste (3 URLs)
  fetchCalls.length = 0;
  getEl("directTabUrlInput").value = "https://youtu.be/b1\nhttps://youtu.be/b2\nhttps://youtu.be/b3";
  api.updateDirectBulkBadge();
  assert.strictEqual(getEl("directBulkBadge").classList.contains("hidden"), false);
  assert(getEl("directBulkBadge").textContent.includes("3"));
  api.sendDirectTabUrl(true);
  for (let w = 0; w < 6; w++) await flush();
  const bulkPosts = fetchCalls.filter((c) => c.url === "/api/v1/rooms/0/enqueue");
  assert.strictEqual(bulkPosts.length, 3);
  assert.strictEqual(bulkPosts[0].body.playNow, true);
  assert.strictEqual(bulkPosts[1].body.playNow, false);

  // 10. Quick-Start Carousel + Tab Switching
  await api.loadQuickStart();
  await flush();
  assert(getEl("quickStartCards").querySelectorAll('[data-role="qs-play-now"]').length >= 1);
  const recentTabBtn = getEl("quickStartTabs").querySelectorAll("button[data-qs-tab]").find((b) => b.getAttribute("data-qs-tab") === "recentPlayed");
  getEl("quickStartTabs").dispatchEvent("click", { target: recentTabBtn });
  assert(getEl("quickStartCards").textContent.includes("Recent Hit") || getEl("quickStartCards").querySelectorAll(".quick-start-card-title")[0].textContent === "Recent Hit");

  // 11. Host Studio: Setlists, Poll Creator, Settings Toggles & OBS Overlay URL Copy
  fetchCalls.length = 0;
  getEl("roomRepeatQueueToggle").checked = false;
  getEl("roomRepeatQueueToggle").dispatchEvent("change");
  getEl("roomDiscordNowPlayingToggle").checked = true;
  getEl("roomDiscordNowPlayingToggle").dispatchEvent("change");
  getEl("roomVoteSkipSelect").value = "4";
  getEl("roomVoteSkipSelect").dispatchEvent("change");
  getEl("hostSetlistNameInput").value = "Weekend Mix";
  getEl("hostSetlistSaveBtn").click();
  getEl("hostSetlistList").querySelectorAll('[data-role="setlist-load"]')[0].click();
  getEl("hostSetlistList").querySelectorAll('[data-role="setlist-delete"]')[0].click();
  getEl("hostPollQuestionInput").value = "Encore?";
  getEl("hostPollOpt0").value = "Yes";
  getEl("hostPollOpt1").value = "No";
  getEl("hostPollStartBtn").click();
  getEl("hostPollCloseBtn").click();
  await flush();
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/settings" && c.body.repeatQueue === false));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/settings" && c.body.discordNotifyNowPlaying === true));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/settings" && c.body.voteSkipThreshold === 4));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/setlists" && c.body.name === "Weekend Mix"));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/setlists/sl1/load"));
  assert(fetchCalls.some((c) => c.method === "DELETE" && c.url.startsWith("/api/v1/rooms/0/setlists/sl1")));
  assert(fetchCalls.some((c) => c.url === "/api/v1/rooms/0/poll" && c.body.question === "Encore?"));
  assert(fetchCalls.some((c) => c.method === "DELETE" && c.url.startsWith("/api/v1/rooms/0/poll")));

  api.updateRoomQrShareCard();
  assert.strictEqual(getEl("roomOverlayUrlInput").value, "https://vrvideo.example.org/overlay/1");
  getEl("copyRoomOverlayLinkBtn").click();
  await flush();
  assert(clipboardWrites.includes("https://vrvideo.example.org/overlay/1"));

  process.stdout.write("OK_V221_ALL_SHOWCASE_UX");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    harness_file = tmp_path / "check_v221_webremote.js"
    harness_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), json.dumps(list(NEW_V221_PORTAL_I18N_KEYS))],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Node VM Showcase UX check failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert proc.stdout.strip() == "OK_V221_ALL_SHOWCASE_UX"


# =============================================================================
# Scenario 4: NS8 manage-cache Scopes, Status.vue & ServerLists.vue
# =============================================================================


def test_scenario4_manage_cache_scopes_status_vue_and_peertube_presets(tmp_path: Path) -> None:
    """Scenario 4: manage-cache LF + 4 new scopes, internal cache API, Status.vue rules/i18n & PeerTube presets."""
    # 1. manage-cache/10run strict Unix LF check & VALID_SCOPES verification
    action_script = IMAGEROOT / "actions" / "manage-cache" / "10run"
    raw_bytes = action_script.read_bytes()
    assert b"\r" not in raw_bytes, "manage-cache/10run MUST strictly use Unix LF line endings"
    action_text = raw_bytes.decode("utf-8")
    for scope_name in ("transcode", "resolver", "all_non_validator", "errors", "dns", "negative", "thumbnails", "trim_heap"):
        assert f'"{scope_name}"' in action_text

    # 2. Backend POST /api/v1/internal/cache for status + all 4 new clear scopes
    data_dir = tmp_path / "state_s4"
    ytdlp_dir = tmp_path / "ytdlp_s4"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, content=_make_png_bytes(), headers={"Content-Type": "image/png"})
            )
        ),
    )
    app.state.runtime.thumbnail_proxy._resolve_dns = False

    with TestClient(app, client=("127.0.0.1", 40000)) as client:
        rt = app.state.runtime
        hdr = {"X-VRVideo-Internal-Token": rt.internal_token}

        # Seed DNS cache, negative resolver cache, and thumbnail cache
        clear_dns_cache()
        now_m = time.monotonic()
        with _DNS_CACHE_LOCK:
            _DNS_CACHE["ops-test.example.org"] = (now_m + 300.0, now_m + 900.0, ("93.184.216.34",))
        rt.resolver._neg_cache[("https://example.org/neg-ops", "pc", False)] = (now_m + 120.0, "err", "")
        asyncio.run(rt.thumbnail_proxy.fetch_thumbnail("https://cdn.example.org/ops-thumb.png"))

        # status includes thumbnailStats & dnsStats
        r_st = client.post("/api/v1/internal/cache", headers=hdr, json={"action": "status", "scope": "status"})
        assert r_st.status_code == 200
        st_json = r_st.json()
        assert st_json["thumbnailStats"]["entries"] == 1
        assert st_json["dnsStats"]["entries"] >= 1

        # clear scope=dns
        r_dns = client.post("/api/v1/internal/cache", headers=hdr, json={"action": "clear", "scope": "dns"})
        assert r_dns.status_code == 200
        assert r_dns.json()["cleared"]["dnsEntries"] >= 1
        assert get_dns_cache_stats()["entries"] == 0

        # clear scope=negative
        r_neg = client.post("/api/v1/internal/cache", headers=hdr, json={"action": "clear", "scope": "negative"})
        assert r_neg.status_code == 200
        assert r_neg.json()["cleared"]["negativeEntries"] == 1
        assert len(rt.resolver._neg_cache) == 0

        # clear scope=thumbnails
        r_th = client.post("/api/v1/internal/cache", headers=hdr, json={"action": "clear", "scope": "thumbnails"})
        assert r_th.status_code == 200
        assert r_th.json()["cleared"]["thumbnailEntries"] == 1
        assert rt.thumbnail_proxy.stats()["entries"] == 0

        # clear scope=trim_heap returns RSS fields
        r_heap = client.post("/api/v1/internal/cache", headers=hdr, json={"action": "clear", "scope": "trim_heap"})
        assert r_heap.status_code == 200
        heap_json = r_heap.json()
        assert isinstance(heap_json["rssBeforeBytes"], int) and heap_json["rssBeforeBytes"] >= 0
        assert isinstance(heap_json["rssAfterBytes"], int) and heap_json["rssAfterBytes"] >= 0
        assert isinstance(heap_json["freedBytes"], int) and heap_json["freedBytes"] >= 0

    # 3. E2E subprocess invocation of manage-cache/10run against a loopback HTTP stub for all 4 new scopes
    received_reqs: list[dict[str, Any]] = []

    class _StubHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            received_reqs.append({"path": self.path, "token": self.headers.get("X-VRVideo-Internal-Token"), "body": body})
            resp = json.dumps({"ok": True, "action": body["action"], "scope": body["scope"]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

    tmp_home = tmp_path / "ns8_home"
    state_data = tmp_home / ".config" / "state" / "data"
    state_data.mkdir(parents=True, exist_ok=True)
    (state_data / ".internal-token").write_text("stub-token-v221", encoding="utf-8")

    with socketserver.TCPServer(("127.0.0.1", 0), _StubHandler) as httpd:
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            env = os.environ.copy()
            env["HOME"] = str(tmp_home)
            env["USERPROFILE"] = str(tmp_home)
            env["TCP_PORT"] = str(port)
            for sc in ("dns", "negative", "thumbnails", "trim_heap"):
                res = subprocess.run(
                    [sys.executable, str(action_script)],
                    input=json.dumps({"action": "clear", "scope": sc}),
                    text=True,
                    capture_output=True,
                    env=env,
                    check=False,
                )
                assert res.returncode == 0, f"manage-cache failed for {sc}: {res.stderr}"
                parsed = json.loads(res.stdout)
                assert parsed["ok"] is True and parsed["scope"] == sc
        finally:
            httpd.shutdown()

    assert [r["body"]["scope"] for r in received_reqs] == ["dns", "negative", "thumbnails", "trim_heap"]
    assert all(r["token"] == "stub-token-v221" for r in received_reqs)

    # 4. Cockpit Status.vue contract & DE/EN i18n parity
    status_vue = (UI_ROOT / "src" / "views" / "Status.vue").read_text(encoding="utf-8")
    assert "createSuccessNotificationForApp" not in status_vue
    assert 'import Clean20 from "@carbon/icons-vue/es/clean/20";' in status_vue
    assert re.search(r"data\(\)\s*\{.*?Clean20.*?computed:", status_vue, re.S) is not None
    for needle in (
        "telemetryThumbnails",
        "telemetryDnsStaleHits",
        "clearCache('trim_heap')",
        "clearCache('dns')",
        "clearCache('negative')",
        "clearCache('thumbnails')",
        "status.tel_thumbnails_label",
        "status.tel_dns_stale_hits",
    ):
        assert needle in status_vue, f"Missing expected Status.vue contract: {needle}"

    de_json = json.loads((UI_ROOT / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8"))
    en_json = json.loads((UI_ROOT / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8"))
    de_keys = _flatten_json_keys(de_json)
    en_keys = _flatten_json_keys(en_json)
    assert de_keys == en_keys, f"Cockpit DE/EN i18n key mismatch: {de_keys ^ en_keys}"
    for key in NEW_V221_COCKPIT_I18N_KEYS:
        assert key in de_keys and key in en_keys, f"Missing Cockpit i18n key: {key}"

    # 5. ServerLists.vue PeerTube presets cleanup
    server_lists_vue = (UI_ROOT / "src" / "views" / "ServerLists.vue").read_text(encoding="utf-8")
    assert '"https://video.blender.org/c/blender_open_movies"' in server_lists_vue
    assert '"peertube-tilvids"' in server_lists_vue and '"https://tilvids.com"' in server_lists_vue
    assert '"peertube-framatube"' in server_lists_vue and '"https://framatube.org"' in server_lists_vue
    for preset_id in ("peertube-blender", "peertube-tilvids", "peertube-framatube"):
        m = re.search(rf'id:\s*"{preset_id}".*?recommended:\s*(true|false)', server_lists_vue, re.S)
        assert m is not None and m.group(1) == "false", f"{preset_id} must be recommended: false"
