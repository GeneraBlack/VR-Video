from __future__ import annotations

import asyncio
import json
import struct
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from jsonschema import Draft202012Validator

from app.models import ResolvedServerListTarget, ServerListSourceConfig, ServerSettings
from app.rooms import (
    RoomManager,
    RoomNotFoundError,
    RoomPinError,
    generate_room_qr_png,
)
from app.search import LiveSearchService, redact_api_key
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _room_state_validator() -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / "room_state.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


# ---------------------------------------------------------------------------
# LiveSearchService tests
# ---------------------------------------------------------------------------


def test_redact_api_key_strips_sensitive_params() -> None:
    raw = "https://media.example.com/Videos/abc/stream.mp4?Static=true&api_key=TOPSECRET&foo=bar"
    cleaned = redact_api_key(raw)
    assert "TOPSECRET" not in cleaned
    assert "api_key" not in cleaned.lower()
    assert "Static=true" in cleaned and "foo=bar" in cleaned


def test_jellyfin_live_search_filters_and_redacts_api_key(tmp_path: Path) -> None:
    async def _run() -> None:
        seen_requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen_requests.append(request)
            assert request.headers.get("x-emby-token") == "SUPER_SECRET_JF_KEY"
            assert request.url.params.get("searchTerm") == "Star"
            assert int(request.url.params.get("limit", "0")) <= 25
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "mov42",
                            "Name": "Star Voyager",
                            "Type": "Movie",
                            "ProductionYear": 2023,
                            "Genres": ["Sci-Fi"],
                            "RunTimeTicks": 60_000_000_000,
                            "ImageTags": {"Primary": "tag1"},
                        },
                        {
                            "Id": "ep99",
                            "Name": "The Beacon",
                            "SeriesName": "Star Chronicles",
                            "ParentIndexNumber": 2,
                            "IndexNumber": 5,
                            "Type": "Episode",
                            "RunTimeTicks": 27_000_000_000,
                        },
                        {
                            "Id": "aud7",
                            "Name": "Star Theme",
                            "Type": "Audio",
                            "Artists": ["Orchestra"],
                            "RunTimeTicks": 1_800_000_000,
                        },
                    ]
                },
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, http_client=client, dns_resolver=lambda _: ["93.184.216.34"])

        sources = [
            ServerListSourceConfig(
                id="jf-main",
                title="Main Library",
                kind="jellyfin",
                baseUrl="https://media.public.example",
                apiKey="SUPER_SECRET_JF_KEY",
            ),
            # Private IP source must be skipped safely by SSRF validation
            ServerListSourceConfig(
                id="jf-private",
                title="Internal",
                kind="jellyfin",
                baseUrl="http://127.0.0.1:8096",
                apiKey="INTERNAL_SECRET",
            ),
        ]

        try:
            resp = await svc.search(
                "Star",
                source="jellyfin",
                media_type="all",
                server_list_sources=sources,
                settings=ServerSettings(),
            )
            assert resp.count == 3
            assert resp.cached is False
            serialized = resp.model_dump_json()
            assert "SUPER_SECRET_JF_KEY" not in serialized
            assert "INTERNAL_SECRET" not in serialized
            assert len(seen_requests) == 1
            assert seen_requests[0].url.params.get("includeItemTypes") == "Movie,Episode,Audio"

            types = {r.itemType for r in resp.results}
            assert types == {"movie", "episode", "audio"}
            movie = next(r for r in resp.results if r.itemType == "movie")
            assert movie.hasThumbnail is True
            assert movie.title == "Star Voyager (2023)"

            # Helper reconstructs internal playable URL with apiKey without exposing it publicly
            internal_url, public_url = svc.resolve_jellyfin_playable_url("jf-main", "mov42", "video", sources) or ("", "")
            assert "api_key=SUPER_SECRET_JF_KEY" in internal_url
            assert "SUPER_SECRET_JF_KEY" not in public_url
            assert "api_key=SUPER_SECRET_JF_KEY" in svc.attach_jellyfin_api_key(public_url, sources)
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_cached_json_catalog_search_and_media_filters(tmp_path: Path) -> None:
    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, dns_resolver=lambda _: ["93.184.216.34"])
        sources = [
            ServerListSourceConfig(id="json-cat", title="Archive", kind="json_catalog", sourceUrl="https://cdn.example.com/list.json")
        ]
        entries = [
            ResolvedServerListTarget(
                slot=0,
                listId="json-cat",
                sourceUrl="https://cdn.example.com/movie.mp4?api_key=HIDDEN",
                publicSourceUrl="https://cdn.example.com/movie.mp4",
                title="Cosmic Odyssey (2022)",
                subtitle="Sci-Fi · 2h 00m",
                duration=7200,
                mediaType="video",
            ),
            ResolvedServerListTarget(
                slot=1,
                listId="json-cat",
                sourceUrl="https://cdn.example.com/ep.mp4",
                publicSourceUrl="https://cdn.example.com/ep.mp4",
                title="Cosmic Show S01E03 - Pilot",
                subtitle="Drama · 45m",
                duration=2700,
                mediaType="video",
            ),
            ResolvedServerListTarget(
                slot=2,
                listId="json-cat",
                sourceUrl="https://cdn.example.com/song.mp3",
                publicSourceUrl="https://cdn.example.com/song.mp3",
                title="Cosmic Beats",
                subtitle="Synthwave · 3m",
                duration=180,
                mediaType="audio",
            ),
        ]

        res_all = await svc.search("cosmic", source="catalog", media_type="all", server_list_sources=sources, cached_entries=entries)
        assert res_all.count == 3
        assert "HIDDEN" not in res_all.model_dump_json()

        res_ep = await svc.search("cosmic", source="catalog", media_type="episode", server_list_sources=sources, cached_entries=entries)
        assert res_ep.count == 1
        assert res_ep.results[0].itemType == "episode"

        res_audio = await svc.search("cosmic", source="catalog", media_type="audio", server_list_sources=sources, cached_entries=entries)
        assert res_audio.count == 1
        assert res_audio.results[0].mediaType == "audio"

    asyncio.run(_run())


def test_youtube_live_search_concurrency_cap_sanitization_and_10min_cache(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [500.0]
        active = 0
        max_active = 0
        calls = 0

        class FakeYtProc:
            returncode = 0

            def __init__(self, query_arg: str) -> None:
                self._q = query_arg

            async def communicate(self):
                nonlocal active, max_active, calls
                calls += 1
                active += 1
                max_active = max(max_active, active)
                await asyncio.sleep(0.05)
                active -= 1
                payload = {
                    "entries": [
                        {
                            "id": "abc123XYZ00",
                            "title": f"Result\x00\x07 for   {self._q}",
                            "uploader": "Channel\tName",
                            "duration": 245,
                            "thumbnail": "https://img.example.com/thumb.jpg",
                        }
                    ]
                }
                return json.dumps(payload).encode("utf-8"), b""

            def kill(self) -> None:
                pass

            async def wait(self) -> int:
                return 0

        async def fake_spawn(*cmd, **kwargs):
            # Ensure `--` separator precedes ytsearch expression to block flag injection
            assert "--" in cmd
            dash_idx = cmd.index("--")
            expr = cmd[dash_idx + 1]
            assert expr.startswith("ytsearch")
            return FakeYtProc(expr)

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(
            updater,
            dns_resolver=lambda _: ["93.184.216.34"],
            cache_ttl_seconds=600.0,
            max_concurrent_ytdlp=2,
            clock=lambda: now[0],
        )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            # 4 concurrent distinct queries must obey Semaphore(2)
            results = await asyncio.gather(
                svc.search("query one", source="youtube"),
                svc.search("query two", source="youtube"),
                svc.search("query three", source="youtube"),
                svc.search("query four", source="youtube"),
            )
            assert max_active <= 2
            assert calls == 4
            first = results[0].results[0]
            assert "\x00" not in first.title and "\x07" not in first.title
            assert first.url == "https://www.youtube.com/watch?v=abc123XYZ00"

            # Repeat query within 10-minute TTL -> served from cache
            cached_resp = await svc.search("query one", source="youtube")
            assert cached_resp.cached is True
            assert calls == 4

            # Advance clock past 10 minutes -> re-queries yt-dlp
            now[0] += 601.0
            fresh_resp = await svc.search("query one", source="youtube")
            assert fresh_resp.cached is False
            assert calls == 5

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# RoomManager & QR Code tests
# ---------------------------------------------------------------------------


def test_rooms_isolation_slot_rotation_and_schema_validation() -> None:
    mgr = RoomManager()
    validator = _room_state_validator()

    with pytest.raises(RoomNotFoundError):
        mgr.get_state(-1)
    with pytest.raises(RoomNotFoundError):
        mgr.get_state(512)

    # Room 16 and Room 511 are now valid in 512-room v1.7.0 architecture
    validator.validate(mgr.get_state(16))
    validator.validate(mgr.get_state(511))

    # Empty initial state validates cleanly
    empty_state = mgr.get_state(0)
    validator.validate(empty_state)
    assert empty_state["revision"] == 0
    assert empty_state["items"] == []

    # Enqueue 20 items into room 2 -> slots rotate 0..15 cleanly
    for i in range(1, 21):
        target = mgr.enqueue(
            2,
            source_url=f"https://media.example.com/Videos/v{i}/stream.mp4?Static=true&api_key=SECRET_{i}",
            title=f"Track {i}",
            media_type="audio" if i % 2 == 0 else "video",
            submitted_by="Tester",
        )
        assert target.seq == i
        assert target.slot == (i - 1) % 16
        assert target.global_slot == 2 * 16 + target.slot

    state2 = mgr.get_state(2)
    validator.validate(state2)
    assert state2["revision"] == 20
    assert len(state2["items"]) == 16
    assert [it["seq"] for it in state2["items"]] == list(range(5, 21))
    # API keys must NEVER leak in room state JSON
    assert "SECRET_" not in json.dumps(state2)

    # Slot 0 of room 2 now holds item #17, and internal source_url retains original URL
    slot0 = mgr.get_slot(2, 0)
    assert slot0 is not None
    assert slot0.seq == 17
    assert "api_key=SECRET_17" in slot0.source_url
    assert "SECRET_17" not in slot0.public_source_url
    assert mgr.get_global_slot(2 * 16 + 0) is slot0

    # Room 5 stays completely isolated
    state5 = mgr.get_state(5)
    assert state5["revision"] == 0
    assert state5["items"] == []


def test_rooms_pin_protection_and_12h_inactivity_expiry() -> None:
    now = [100.0]
    mgr = RoomManager(inactivity_ttl_seconds=12 * 3600, clock=lambda: now[0])

    # Invalid PIN format rejected (non-alphanumeric / wrong length)
    with pytest.raises(RoomPinError) as exc_bad:
        mgr.set_pin(3, "12$4")
    assert exc_bad.value.status_code == 400
    with pytest.raises(RoomPinError) as exc_short:
        mgr.set_pin(3, "abc")
    assert exc_short.value.status_code == 400
    with pytest.raises(RoomPinError) as exc_long:
        mgr.set_pin(3, "abcd12345")
    assert exc_long.value.status_code == 400

    # 4..8 alphanumeric PINs are accepted
    assert mgr.set_pin(3, "Ab12Xy78") is True
    assert mgr.verify_pin(3, "Ab12Xy78") is True
    assert mgr.set_pin(3, "4829", current_pin="Ab12Xy78") is True
    state_locked = mgr.get_state(3)
    assert state_locked["pinProtected"] is True
    assert "4829" not in json.dumps(state_locked)

    # Enqueue without PIN rejected
    with pytest.raises(RoomPinError) as exc_wrong:
        mgr.enqueue(3, source_url="https://cdn.example.com/a.mp4", pin="0000")
    assert exc_wrong.value.status_code == 403

    # Enqueue with valid PIN succeeds
    tgt = mgr.enqueue(3, source_url="https://cdn.example.com/a.mp4", title="Locked Item", pin="4829")
    assert tgt.slot == 0
    assert mgr.active_room_count() == 1

    # Advance clock past 12h inactivity -> room items & PIN expire cleanly
    now[0] += 12 * 3600 + 1
    expired = mgr.cleanup_expired()
    assert 3 in expired
    state_after = mgr.get_state(3)
    assert state_after["items"] == []
    assert state_after["pinProtected"] is False
    assert mgr.get_slot(3, 0) is None
    assert mgr.active_room_count() == 0


def test_room_qr_code_png_generation() -> None:
    mgr = RoomManager()
    png = mgr.get_room_qr_png(4, "https://relay.example.com")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert png[12:16] == b"IHDR"
    width, height = struct.unpack(">II", png[16:24])
    bit_depth, color_type = png[24], png[25]
    assert width == height
    assert 100 <= width <= 512
    # Must be 8-bit Truecolor RGB (color_type=2), never 1-bit grayscale (Unity R8 red-QR bug)
    assert bit_depth == 8
    assert color_type == 2

    # Second call returns identical cached bytes
    assert mgr.get_room_qr_png(4, "https://relay.example.com") == png
    # Room 4 (Room 05) encodes short 1-based /r/5 URL
    assert png == generate_room_qr_png("https://relay.example.com/r/5")
    assert mgr.get_room_qr_png(0, "https://relay.example.com") == generate_room_qr_png(
        "https://relay.example.com/r/1"
    )

    # Direct helper rejects invalid scheme
    with pytest.raises(Exception):
        generate_room_qr_png("javascript:alert(1)")


def test_verifier_14_search_allowlist_fragment_and_room_scheme_guards(tmp_path: Path) -> None:
    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, dns_resolver=lambda _: ["93.184.216.34"])

        # Allowlist excluding youtube.com must block YouTube live search without spawning yt-dlp
        with patch("asyncio.create_subprocess_exec", side_effect=AssertionError("yt-dlp must not run")):
            resp = await svc.search(
                "synthwave",
                source="youtube",
                settings=ServerSettings(allowedDomains=["media.public.example"]),
            )
            assert resp.count == 0

        # attach_jellyfin_api_key must preserve fragments and match normalized origin/path
        sources = [
            ServerListSourceConfig(
                id="jf",
                title="JF",
                kind="jellyfin",
                baseUrl="https://media.public.example/jf",
                apiKey="MYKEY",
            )
        ]
        attached = svc.attach_jellyfin_api_key(
            "https://media.public.example/jf/Videos/123/stream.mp4?Static=true#t=10",
            sources,
        )
        assert "api_key=MYKEY" in attached
        assert attached.endswith("#t=10")
        # Different host prefix trick must NOT attach key
        unmatched = svc.attach_jellyfin_api_key(
            "https://media.public.example.evil.test/jf/Videos/123/stream.mp4",
            sources,
        )
        assert "MYKEY" not in unmatched

    asyncio.run(_run())

    # RoomManager.enqueue rejects non-http(s) URLs & thumbnail URLs
    mgr = RoomManager()
    with pytest.raises(Exception):
        mgr.enqueue(0, source_url="file:///etc/passwd")
    with pytest.raises(Exception):
        mgr.enqueue(0, source_url="https://cdn.example.com/a.mp4", thumbnail_url="javascript:alert(1)")
