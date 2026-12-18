from __future__ import annotations

import asyncio
import json
import os
import stat
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import yt_dlp
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.community import canonical_dedupe_key
from app.main import create_app
from app.models import ServerSettings
from app.resolver import (
    MediaResolver,
    _select_fallback_stream,
    detect_media_type_from_url,
    infer_media_type_hint,
    is_soundcloud_url,
    is_twitch_url,
    select_format_expression,
)
from app.rooms import RoomManager, compute_room_pin_tag, fnv1a_32
from app.search import LiveSearchService, SearchResponsePayload, SearchResultItem
from app.spotify_bridge import (
    MAX_SPOTIFY_RESPONSE_BYTES,
    MAX_SPOTIFY_TRACKS,
    SpotifyBridgeError,
    SpotifyBridgeService,
    SpotifyTrackMetadata,
    fetch_spotify_metadata,
    parse_spotify_url,
    score_match_candidate,
)
from app.store import StateStore
from app.subtitles import (
    SubtitleManager,
    clean_song_metadata_for_lyrics,
    parse_lrc_lyrics,
)
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


class _FakeProc:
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


def _strip_ytdlp_prefix(cmd: tuple[str, ...]) -> list[str]:
    args = list(cmd)
    if len(args) >= 3 and args[1] == "-m" and args[2] == "yt_dlp":
        return args[3:]
    return args[1:]


# ---------------------------------------------------------------------------
# 1. Version & ServerSettings v1.8.0 defaults
# ---------------------------------------------------------------------------


def test_v180_version_and_server_settings_defaults(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.11.0"
    assert PROTOCOL_VERSION == 1

    defaults = ServerSettings()
    assert defaults.abandonedRoomClearMinutes == 15
    assert defaults.enableSpotifyBridge is True
    assert defaults.enableKaraokeLyrics is True
    assert defaults.twitchPreferMasterHls is False

    # Bounds validation on abandonedRoomClearMinutes (5..720)
    assert ServerSettings(abandonedRoomClearMinutes=5).abandonedRoomClearMinutes == 5
    assert ServerSettings(abandonedRoomClearMinutes=720).abandonedRoomClearMinutes == 720
    with pytest.raises(Exception):
        ServerSettings(abandonedRoomClearMinutes=4)
    with pytest.raises(Exception):
        ServerSettings(abandonedRoomClearMinutes=721)

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(defaults)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.11.0"
        assert health["abandonedRoomClearMinutes"] == 15
        assert health["enableSpotifyBridge"] is True
        assert health["enableKaraokeLyrics"] is True
        assert health["twitchPreferMasterHls"] is False


# ---------------------------------------------------------------------------
# 2. Shared pinTag parity vectors & zero raw-PIN leak
# ---------------------------------------------------------------------------


def test_room_pin_tag_vectors_and_inworld_pin_without_server_pin(tmp_path: Path) -> None:
    assert fnv1a_32("") == 0x811C9DC5
    assert fnv1a_32("hello") == 0x4F9F2CAB

    # Exact cross-language parity vectors (shared with C# VRVideoRules.ComputeRoomPinTag)
    assert compute_room_pin_tag(0, 1, "4829") == "bcb8dd9c"
    assert compute_room_pin_tag(3, 1, "4829") == "64988f3b"
    assert compute_room_pin_tag(12, 7, "0000") == "411415a7"
    assert compute_room_pin_tag(511, 42, "9999") == "5c435602"
    assert compute_room_pin_tag(5, 1, " 4829 ") == "62b22b65"
    assert compute_room_pin_tag(5, 1, "4829") == "62b22b65"
    assert compute_room_pin_tag(0, 1, "") == ""
    assert compute_room_pin_tag(0, 1, "   ") == ""

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    room_validator = _validator("room_state")
    with TestClient(app) as client:
        # Room 0 has NO server-side PIN set, yet user supplies World PIN "4829"
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={
                "url": "https://cdn.example.com/song.mp3",
                "title": "World PIN Song",
                "pin": "4829",
            },
        )
        assert enq.status_code == 201
        enq_json = enq.json()
        assert enq_json["item"]["pinTag"] == "bcb8dd9c"
        assert "4829" not in enq.text

        st = client.get("/api/v1/rooms/0/state.json?peek=1").json()
        room_validator.validate(st)
        assert st["pinProtected"] is False
        assert st["items"][0]["pinTag"] == "bcb8dd9c"
        assert "4829" not in json.dumps(st)

        # Item without PIN gets empty pinTag
        enq2 = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://cdn.example.com/song2.mp3", "title": "No PIN"},
        )
        assert enq2.status_code == 201
        assert enq2.json()["item"]["pinTag"] == ""


# ---------------------------------------------------------------------------
# 3. Abandoned-Room Auto-Clear, Live Status, Room Label & Internal Admin API
# ---------------------------------------------------------------------------


def test_abandoned_room_auto_clear_keep_alive_and_web_only_edge_cases() -> None:
    now = [1000.0]
    mgr = RoomManager(
        max_rooms=16,
        slots_per_room=16,
        max_dynamic_slots=16,
        inactivity_ttl_seconds=12 * 3600,
        clock=lambda: now[0],
    )
    validator = _validator("room_state")

    # Initial unpolled state
    st0 = mgr.get_state(2, mark_polled=False)
    validator.validate(st0)
    assert st0["worldConnected"] is False
    assert st0["lastPollAgoSeconds"] is None
    assert st0["roomLabel"] == ""
    assert st0["abandonedClearMinutes"] == 15

    # World starts polling room 2, host sets label, PIN, and queues a track
    st_poll = mgr.get_state(2, mark_polled=True)
    assert st_poll["worldConnected"] is True
    assert st_poll["lastPollAgoSeconds"] == 0
    mgr.set_pin(2, "1357")
    mgr.set_room_label(2, "Movie Night", pin="1357")
    tgt = mgr.enqueue(2, source_url="https://cdn.example.com/film.mp4", title="Film", pin="1357")
    ds = tgt.dyn_slot
    assert mgr.get_dynamic_slot(ds) is tgt

    # Active polling every 60s for 14 hours keeps the room alive indefinitely!
    for _ in range(14 * 60):
        now[0] += 60.0
        st_alive = mgr.get_state(2, mark_polled=True)
        assert st_alive["worldConnected"] is True
        assert len(st_alive["items"]) == 1
        assert st_alive["roomLabel"] == "Movie Night"
        assert st_alive["pinProtected"] is True
    assert mgr.cleanup_expired() == []

    # World stops polling: after 120s -> offline, still in grace period
    now[0] += 120.0
    st_grace = mgr.get_state(2, mark_polled=False)
    validator.validate(st_grace)
    assert st_grace["worldConnected"] is False
    assert st_grace["lastPollAgoSeconds"] == 120
    assert len(st_grace["items"]) == 1

    # Admin summary exposes abandoned auto-clear remaining countdown (900 - 120 = 780s)
    summary_grace = mgr.list_active_rooms_summary()
    assert len(summary_grace) == 1
    assert summary_grace[0]["room"] == 2
    assert summary_grace[0]["worldConnected"] is False
    assert summary_grace[0]["everPolled"] is True
    assert summary_grace[0]["autoClearReason"] == "abandoned"
    assert summary_grace[0]["autoClearInSeconds"] == 780
    assert summary_grace[0]["abandonedClearMinutes"] == 15

    # After 15 minutes (900s total since last poll) -> auto-clears everything!
    now[0] += 780.0
    expired = mgr.cleanup_expired()
    assert expired == [2]
    st_cleared = mgr.get_state(2, mark_polled=False)
    validator.validate(st_cleared)
    assert st_cleared["items"] == []
    assert st_cleared["pinProtected"] is False
    assert st_cleared["roomLabel"] == ""
    assert st_cleared["worldConnected"] is False
    assert st_cleared["lastPollAgoSeconds"] is None
    assert mgr.get_dynamic_slot(ds) is None

    # Configurable abandoned clear timeout (5 minutes)
    mgr.configure_abandoned_clear_minutes(5)
    assert mgr.get_state(4, mark_polled=False)["abandonedClearMinutes"] == 5
    mgr.get_state(4, mark_polled=True)
    mgr.enqueue(4, source_url="https://cdn.example.com/a.mp3", title="Track")
    now[0] += 299.0
    assert mgr.cleanup_expired() == []
    now[0] += 2.0
    assert mgr.cleanup_expired() == [4]

    # Edge case: world polled an EMPTY room, left for 20m, then web enqueues -> MUST stay alive!
    mgr.get_state(6, mark_polled=True)
    now[0] += 1200.0
    mgr.enqueue(6, source_url="https://cdn.example.com/web.mp3", title="Web Only After Old Poll")
    st6 = mgr.get_state(6, mark_polled=False)
    assert len(st6["items"]) == 1
    assert st6["worldConnected"] is False

    # Pure web-only room (never polled) stays alive past 5m abandoned window until 12h TTL
    mgr.enqueue(7, source_url="https://cdn.example.com/webonly.mp3", title="Web Only")
    now[0] += 3600.0
    assert mgr.cleanup_expired() == []
    assert len(mgr.get_state(7, mark_polled=False)["items"]) == 1
    web_summary = {entry["room"]: entry for entry in mgr.list_active_rooms_summary()}
    assert web_summary[7]["everPolled"] is False
    assert web_summary[7]["autoClearReason"] == "web_only"
    assert web_summary[7]["autoClearInSeconds"] == (12 * 3600 - 3600)


def test_room_meta_endpoint_and_zero_trust_internal_admin_api(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(ServerSettings(abandonedRoomClearMinutes=10))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        token_path = data_dir / ".internal-token"
        assert token_path.exists()
        token = token_path.read_text(encoding="utf-8").strip()
        assert len(token) == 64
        if os.name == "posix":
            mode = stat.S_IMODE(token_path.stat().st_mode)
            assert mode == 0o600

        # Room meta: set label (sanitized to 60 chars, strips control chars)
        r_meta = client.post(
            "/api/v1/rooms/5/meta",
            json={"label": "  Karaoke\x00 Night · Group A  "},
        )
        assert r_meta.status_code == 200
        meta_json = r_meta.json()
        assert isinstance(meta_json.get("state"), dict)
        assert {k: v for k, v in meta_json.items() if k != "state"} == {
            "ok": True,
            "room": 5,
            "roomLabel": "Karaoke Night · Group A",
            "hostOnlyControl": False,
            "guestMaxItems": 2,
            "eventSyncEnabled": False,
            "upvoteQueueEnabled": False,
            "autoDjMode": "global",
            "autoDjUrl": "",
            "autoDjTitle": "",
            "autoDjActive": False,
            "autoDjEffectiveTitle": "",
            "autoDjStartedNow": False,
            "brandingMode": "global",
            "brandingLayout": "single",
            "brandingVersion": "",
            "brandingSeq": 0,
            "brandingPinTag": "",
            "hasRoomBranding": False,
            "venueMode": "default",
            "brandColorA": "",
            "brandColorB": "",
            "eventTitle": "",
            "eventTicker": "",
        }

        # Lock room 5 with PIN -> meta requires valid PIN
        assert client.post("/api/v1/rooms/5/pin", json={"pin": "2468"}).status_code == 200
        assert client.post("/api/v1/rooms/5/meta", json={"label": "Hacked", "pin": "0000"}).status_code == 403
        r_meta_ok = client.post("/api/v1/rooms/5/meta", json={"label": "Host Lounge", "pin": "2468"})
        assert r_meta_ok.status_code == 200
        assert r_meta_ok.json()["roomLabel"] == "Host Lounge"

        # Enqueue item & simulate VRChat poll
        enq = client.post(
            "/api/v1/rooms/5/enqueue",
            json={"url": "https://cdn.example.com/song.mp3", "title": "Lounge Track", "pin": "2468"},
        )
        assert enq.status_code == 201
        ds = enq.json()["dynSlot"]
        st5 = client.get("/api/v1/rooms/5/state.json").json()
        assert st5["worldConnected"] is True
        assert st5["roomLabel"] == "Host Lounge"
        assert st5["abandonedClearMinutes"] == 10

        # Internal admin API rejects missing or invalid tokens with 403
        assert client.get("/api/v1/internal/rooms").status_code == 403
        assert client.get("/api/v1/internal/rooms", headers={"X-VRVideo-Internal-Token": "wrong"}).status_code == 403
        assert client.post("/api/v1/internal/rooms/5/clear").status_code == 403
        assert (
            client.post("/api/v1/internal/rooms/5/clear", headers={"X-VRVideo-Internal-Token": "wrong"}).status_code
            == 403
        )

        # Valid token lists active rooms summary without leaking raw PIN
        headers = {"X-VRVideo-Internal-Token": token}
        r_list = client.get("/api/v1/internal/rooms", headers=headers)
        assert r_list.status_code == 200
        rooms = r_list.json()["rooms"]
        assert len(rooms) == 1
        assert rooms[0]["room"] == 5
        assert rooms[0]["displayNumber"] == 6
        assert rooms[0]["roomLabel"] == "Host Lounge"
        assert rooms[0]["worldConnected"] is True
        assert rooms[0]["everPolled"] is True
        assert rooms[0]["autoClearReason"] == "connected"
        assert rooms[0]["abandonedClearMinutes"] == 10
        assert rooms[0]["autoClearInSeconds"] > 0
        assert rooms[0]["queueCount"] == 1
        assert rooms[0]["pinProtected"] is True
        assert "2468" not in r_list.text

        # Valid token admin-clears PIN-locked room without needing the room PIN
        r_clear = client.post("/api/v1/internal/rooms/5/clear", headers=headers)
        assert r_clear.status_code == 200
        assert r_clear.json() == {"ok": True, "room": 5, "cleared": 1}

        # Room 5 is now completely free and dynamic slot released
        assert client.get("/api/v1/internal/rooms", headers=headers).json()["rooms"] == []
        assert client.get(f"/api/v1/dyn/pc/{ds}").status_code == 404
        assert client.post("/api/v1/internal/rooms/999/clear", headers=headers).status_code == 404


# ---------------------------------------------------------------------------
# 4. SoundCloud Native Support (detection, progressive MP3/M4A, dedupe, sets, scsearch)
# ---------------------------------------------------------------------------


def test_soundcloud_detection_format_selection_dedupe_and_playlist(tmp_path: Path) -> None:
    for sc_url in (
        "https://soundcloud.com/artist/track-1",
        "https://www.soundcloud.com/artist/track-1",
        "https://m.soundcloud.com/artist/track-1",
        "https://on.soundcloud.com/AbCdEf123",
    ):
        assert is_soundcloud_url(sc_url) is True
        assert detect_media_type_from_url(sc_url) is None  # must go through yt-dlp
        assert infer_media_type_hint(sc_url) == "audio"

    assert is_soundcloud_url("https://soundcloud.com.evil.example/artist/track") is False

    # Deduplication strips tracking params & normalizes www./m. hosts
    k1 = canonical_dedupe_key("https://soundcloud.com/artist/track?si=xyz123&utm_source=web&utm_medium=share&ref=app")
    k2 = canonical_dedupe_key("https://m.soundcloud.com/artist/track/")
    k3 = canonical_dedupe_key("https://www.soundcloud.com/artist/track?utm_campaign=foo")
    assert k1 == k2 == k3 == "https://soundcloud.com/artist/track"

    # Format selectors for audio_only prefer progressive HTTP/HTTPS mp3/m4a and parse in yt-dlp
    for plat in ("pc", "android", "ios"):
        expr = select_format_expression(plat, audio_only=True)
        yt_dlp.parse_options(["-f", expr])
        assert "bestaudio[protocol^=http]" in expr
        assert "[ext=mp3]" in expr
        assert "[ext=m4a]" in expr

    # Fallback stream selector prefers progressive HTTPS MP3 over HLS-Opus and HLS-MP3
    sc_info = {
        "title": "Chill Synthwave",
        "formats": [
            {
                "format_id": "hls_opus_64",
                "url": "https://cf-hls-opus-media.sndcdn.com/playlist/track.m3u8",
                "protocol": "m3u8_native",
                "ext": "opus",
                "vcodec": "none",
                "acodec": "opus",
                "abr": 64,
            },
            {
                "format_id": "hls_mp3_128",
                "url": "https://cf-hls-media.sndcdn.com/playlist/track.m3u8",
                "protocol": "m3u8_native",
                "ext": "mp3",
                "vcodec": "none",
                "acodec": "mp3",
                "abr": 128,
            },
            {
                "format_id": "http_mp3_128",
                "url": "https://cf-media.sndcdn.com/progressive/track.mp3",
                "protocol": "https",
                "ext": "mp3",
                "vcodec": "none",
                "acodec": "mp3",
                "abr": 128,
            },
        ],
    }
    for plat in ("pc", "android", "ios"):
        url, ct, _, is_audio = _select_fallback_stream(sc_info, plat, ServerSettings(), audio_only=True)
        assert url == "https://cf-media.sndcdn.com/progressive/track.mp3"
        assert ct == "audio/mpeg"
        assert is_audio is True

    # SoundCloud /sets/ playlist expansion sets mediaType="audio" and carries thumbnails
    async def _run() -> None:
        set_payload = {
            "title": "Night Drive Set",
            "thumbnail": "https://i1.sndcdn.com/artworks-set-t500x500.jpg",
            "entries": [
                {
                    "id": "111",
                    "webpage_url": "https://soundcloud.com/dj/track-a",
                    "title": "Track A",
                    "uploader": "DJ Synth",
                    "duration": 210,
                    "thumbnail": "https://i1.sndcdn.com/artworks-a-t500x500.jpg",
                },
                {
                    "id": "222",
                    "url": "/dj/track-b",
                    "title": "Track B",
                    "uploader": "DJ Synth",
                    "duration": 185,
                },
            ],
        }

        async def fake_spawn(*cmd, **kwargs):
            return _FakeProc(returncode=0, stdout=json.dumps(set_payload).encode("utf-8"))

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            entries = await resolver.expand_playlist(
                "https://soundcloud.com/dj/sets/night-drive",
                ServerSettings(enableSponsorBlock=False),
            )
        assert len(entries) == 2
        assert entries[0].mediaType == "audio"
        assert entries[0].thumbnailUrl == "https://i1.sndcdn.com/artworks-a-t500x500.jpg"
        assert entries[1].url == "https://soundcloud.com/dj/track-b"
        assert entries[1].mediaType == "audio"
        assert entries[1].thumbnailUrl == "https://i1.sndcdn.com/artworks-set-t500x500.jpg"

    asyncio.run(_run())


def test_soundcloud_live_search_and_domain_policy(tmp_path: Path) -> None:
    async def _run() -> None:
        seen_exprs: list[str] = []

        async def fake_spawn(*cmd, **kwargs):
            cli = _strip_ytdlp_prefix(cmd)
            yt_dlp.parse_options(cli)
            expr = cli[cli.index("--") + 1]
            seen_exprs.append(expr)
            payload = {
                "entries": [
                    {
                        "id": "998877",
                        "webpage_url": "https://soundcloud.com/lofi/midnight-rain",
                        "title": "Midnight Rain",
                        "uploader": "Lofi Beats",
                        "duration": 195,
                        "thumbnail": "https://i1.sndcdn.com/artworks-998877.jpg",
                    }
                ]
            }
            return _FakeProc(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, dns_resolver=lambda _: ["93.184.216.34"])

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            res = await svc.search("midnight rain", source="soundcloud", limit=5)
        assert res.source == "soundcloud"
        assert res.count == 1
        assert seen_exprs == ["scsearch5:midnight rain"]
        item = res.results[0]
        assert item.source == "soundcloud"
        assert item.mediaType == "audio"
        assert item.itemType == "audio"
        assert item.hasThumbnail is True
        assert item.artist == "Lofi Beats"

        # Blocked domain prevents spawning yt-dlp
        with patch("asyncio.create_subprocess_exec", side_effect=AssertionError("must not spawn")):
            blocked = await svc.search(
                "midnight rain",
                source="soundcloud",
                settings=ServerSettings(blockedDomains=["soundcloud.com"]),
            )
            assert blocked.count == 0

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 5. Spotify Public Metadata Bridge (DRM-free) + Transparent Auto-Bridge
# ---------------------------------------------------------------------------


def test_spotify_url_parser_metadata_ssrf_cap_and_scoring() -> None:
    assert parse_spotify_url("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT?si=abc") == (
        "track",
        "4cOdK2wGLETKBW3PvgPWqT",
    )
    assert parse_spotify_url("https://open.spotify.com/intl-de/album/1ATL5GLyefJaxhQzSPVrLX") == (
        "album",
        "1ATL5GLyefJaxhQzSPVrLX",
    )
    assert parse_spotify_url("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M") == (
        "playlist",
        "37i9dQZF1DXcBWIGoYBM5M",
    )
    assert parse_spotify_url("spotify:track:4cOdK2wGLETKBW3PvgPWqT") == ("track", "4cOdK2wGLETKBW3PvgPWqT")
    assert parse_spotify_url("spotify:playlist:37i9dQZF1DXcBWIGoYBM5M") == ("playlist", "37i9dQZF1DXcBWIGoYBM5M")
    assert parse_spotify_url("https://open.spotify.com.evil.test/track/4cOdK2wGLETKBW3PvgPWqT") is None
    assert parse_spotify_url("https://open.spotify.com/user/someone") is None

    # Smart scoring prefers official audio / Topic matching duration over loops/nightcore/covers
    sp_track = SpotifyTrackMetadata(
        spotify_id="4cOdK2wGLETKBW3PvgPWqT",
        title="Blinding Lights",
        artist="The Weeknd",
        duration=200.0,
    )
    studio = SearchResultItem(
        id="yt:1",
        source="youtube",
        title="The Weeknd - Blinding Lights (Official Audio)",
        artist="The Weeknd - Topic",
        duration=201.0,
        mediaType="audio",
        itemType="audio",
        url="https://www.youtube.com/watch?v=studio12345",
    )
    one_hour = SearchResultItem(
        id="yt:2",
        source="youtube",
        title="The Weeknd - Blinding Lights (1 Hour Loop)",
        artist="Loops Channel",
        duration=3600.0,
        mediaType="audio",
        itemType="audio",
        url="https://www.youtube.com/watch?v=loop1234567",
    )
    nightcore = SearchResultItem(
        id="yt:3",
        source="youtube",
        title="Blinding Lights (Nightcore Cover)",
        artist="NC Fan",
        duration=175.0,
        mediaType="audio",
        itemType="audio",
        url="https://www.youtube.com/watch?v=nc123456789",
    )
    assert score_match_candidate(sp_track, studio) > score_match_candidate(sp_track, nightcore)
    assert score_match_candidate(sp_track, studio) > score_match_candidate(sp_track, one_hour)

    # Fetch metadata: playlist 60 tracks capped at 50, SSRF redirect rejected, 2MB cap enforced
    async def _run() -> None:
        playlist_tracks = [
            {
                "title": f"Song {i}",
                "subtitle": f"Artist {i}",
                "duration": 180000 + i * 1000,
                "uri": f"spotify:track:trackid{i:010d}",
            }
            for i in range(60)
        ]
        next_data_pl = {
            "props": {
                "pageProps": {
                    "state": {
                        "data": {
                            "entity": {
                                "type": "playlist",
                                "name": "Mega Party Mix",
                                "subtitle": "Curator",
                                "coverArt": {"sources": [{"url": "https://i.scdn.co/image/cover123"}]},
                                "trackList": playlist_tracks,
                            }
                        }
                    }
                }
            }
        }
        pl_html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data_pl)}</script></html>'

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/embed/playlist/pl1234567890":
                return httpx.Response(200, text=pl_html, headers={"Content-Type": "text/html"})
            if request.url.path == "/embed/track/redirectevil1":
                return httpx.Response(302, headers={"Location": "http://127.0.0.1/secret"})
            if request.url.path == "/embed/track/hugepayload1":
                return httpx.Response(200, content=b"X" * (MAX_SPOTIFY_RESPONSE_BYTES + 2048))
            if request.url.path == "/oembed":
                return httpx.Response(404)
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
        try:
            meta = await fetch_spotify_metadata(
                "playlist",
                "pl1234567890",
                client,
                dns_resolver=lambda _: ["93.184.216.34"],
            )
            assert meta.title == "Mega Party Mix"
            assert meta.thumbnail_url == "https://i.scdn.co/image/cover123"
            assert len(meta.tracks) == MAX_SPOTIFY_TRACKS == 50
            assert meta.tracks[0].duration == 180.0
            assert meta.tracks[0].spotify_url == "https://open.spotify.com/track/trackid0000000000"

            with pytest.raises(SpotifyBridgeError) as exc_ssrf:
                await fetch_spotify_metadata(
                    "track",
                    "redirectevil1",
                    client,
                    dns_resolver=lambda _: ["93.184.216.34"],
                )
            assert exc_ssrf.value.status_code == 400

            with pytest.raises(SpotifyBridgeError) as exc_huge:
                await fetch_spotify_metadata(
                    "track",
                    "hugepayload1",
                    client,
                    dns_resolver=lambda _: ["93.184.216.34"],
                )
            assert exc_huge.value.status_code == 502
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_spotify_resolve_endpoint_and_transparent_room_and_community_bridge(tmp_path: Path) -> None:
    track_next_data = {
        "props": {
            "pageProps": {
                "state": {
                    "data": {
                        "entity": {
                            "type": "track",
                            "name": "Midnight City",
                            "artists": [{"name": "M83"}],
                            "duration": 243000,
                            "coverArt": {"sources": [{"url": "https://i.scdn.co/image/m83cover"}]},
                        }
                    }
                }
            }
        }
    }
    track_html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(track_next_data)}</script></html>'
    http_hits = {"embed": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "open.spotify.com" and request.url.path == "/embed/track/6GyFP1nfCDB8lbD2bG0Hq9":
            http_hits["embed"] += 1
            return httpx.Response(200, text=track_html, headers={"Content-Type": "text/html"})
        return httpx.Response(404)

    class _MockSpotifySearch(LiveSearchService):
        def __init__(self, updater: YtdlpUpdater) -> None:
            super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
            self.queries: list[str] = []

        async def search(self, query: str, **kwargs) -> SearchResponsePayload:
            self.queries.append(query)
            return SearchResponsePayload(
                query=query,
                source="youtube",
                mediaType="audio",
                count=2,
                results=[
                    SearchResultItem(
                        id="yt:loop",
                        source="youtube",
                        title="M83 - Midnight City (1 Hour Extended Loop)",
                        artist="Loops",
                        duration=3600.0,
                        mediaType="audio",
                        itemType="audio",
                        url="https://www.youtube.com/watch?v=loopBad1234",
                    ),
                    SearchResultItem(
                        id="yt:good",
                        source="youtube",
                        title="M83 - Midnight City (Official Audio)",
                        artist="M83 - Topic",
                        duration=244.0,
                        mediaType="audio",
                        itemType="audio",
                        url="https://www.youtube.com/watch?v=dX3k_QDnzHE",
                    ),
                ],
            )

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=mock_http)
    search_svc = _MockSpotifySearch(updater)
    bridge = SpotifyBridgeService(http_client=mock_http, dns_resolver=lambda _: ["93.184.216.34"])

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        search_service=search_svc,
        spotify_bridge=bridge,
        http_client=mock_http,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        # 1. POST /api/v1/spotify/resolve
        r_sp = client.post(
            "/api/v1/spotify/resolve",
            json={"url": "https://open.spotify.com/intl-de/track/6GyFP1nfCDB8lbD2bG0Hq9?si=abc"},
        )
        assert r_sp.status_code == 200
        body = r_sp.json()
        assert body["ok"] is True
        assert body["kind"] == "track"
        assert body["title"] == "Midnight City"
        assert body["artist"] == "M83"
        assert body["thumbnailUrl"] == "https://i.scdn.co/image/m83cover"
        assert len(body["tracks"]) == 1
        t0 = body["tracks"][0]
        assert t0["matchedUrl"] == "https://www.youtube.com/watch?v=dX3k_QDnzHE"
        assert t0["matchSource"] == "youtube"
        assert t0["mediaType"] == "audio"
        assert http_hits["embed"] == 1

        # 2. Transparent auto-bridge in POST /api/v1/rooms/3/enqueue (also hits 24h cache!)
        enq = client.post(
            "/api/v1/rooms/3/enqueue",
            json={"url": "spotify:track:6GyFP1nfCDB8lbD2bG0Hq9", "submittedBy": "DJ Anna"},
        )
        assert enq.status_code == 201
        item = enq.json()["item"]
        assert item["title"] == "Midnight City"
        assert item["artist"] == "M83"
        assert item["mediaType"] == "audio"
        assert item["hasThumbnail"] is True
        assert item["sourceUrl"] == "https://www.youtube.com/watch?v=dX3k_QDnzHE"
        assert item["submittedBy"] == "DJ Anna"
        assert http_hits["embed"] == 1  # served from 24h metadata cache!

        # 3. Transparent auto-bridge in POST /api/v1/community/submit
        sub = client.post(
            "/api/v1/community/submit",
            json={"url": "https://open.spotify.com/track/6GyFP1nfCDB8lbD2bG0Hq9", "submittedBy": "Host"},
        )
        assert sub.status_code == 201
        entry = sub.json()["entry"]
        assert entry["url"] == "https://www.youtube.com/watch?v=dX3k_QDnzHE"
        assert entry["title"] == "Midnight City"
        assert entry["artist"] == "M83"
        assert entry["mediaType"] == "audio"

        # 4. Disabling enableSpotifyBridge returns 403
        app.state.runtime.settings.enableSpotifyBridge = False
        assert (
            client.post(
                "/api/v1/spotify/resolve",
                json={"url": "https://open.spotify.com/track/6GyFP1nfCDB8lbD2bG0Hq9"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/rooms/3/enqueue",
                json={"url": "https://open.spotify.com/track/6GyFP1nfCDB8lbD2bG0Hq9"},
            ).status_code
            == 403
        )


# ---------------------------------------------------------------------------
# 6. Karaoke Stage A: Karaoke search, LRC parser, LRCLIB fallback & /dyn/subs/
# ---------------------------------------------------------------------------


def test_karaoke_search_and_lrc_parser_xss_and_multi_timestamps(tmp_path: Path) -> None:
    # LRC parser: multi-timestamps, XSS tags, instrumental pause, +6s max duration
    raw_lrc = """[ar:Test Band]
[ti:Karaoke Anthem]
[00:05.00][00:25.00]<b>Sing</b> <script>alert(1)</script>along &amp; cheer
[00:09.50]<img src=x onerror=evil()>Second line <00:10.00>now
[00:12.00]
[00:20.00]Bridge line before chorus
"""
    parsed = parse_lrc_lyrics(raw_lrc, duration_hint=40.0)
    _validator("subtitles").validate(parsed)
    assert parsed["protocolVersion"] == 1
    assert parsed["source"] == "lrclib"
    assert parsed["isLyrics"] is True
    assert "script" not in json.dumps(parsed).lower()
    assert "onerror" not in json.dumps(parsed).lower()
    cues = parsed["cues"]
    assert len(cues) == 4
    assert cues[0] == [5.0, 9.5, "Sing along & cheer"]
    assert cues[1] == [9.5, 12.0, "Second line now"]  # cut cleanly by instrumental [00:12.00]!
    assert cues[2] == [20.0, 25.0, "Bridge line before chorus"]
    assert cues[3] == [25.0, 31.0, "Sing along & cheer"]  # capped at +6.0s from 25.0!
    for prev, curr in zip(cues, cues[1:]):
        assert prev[1] <= curr[0]

    # Song metadata cleaner
    t, a = clean_song_metadata_for_lyrics("Queen - Bohemian Rhapsody (Official Video) [HD] ft. Choir", "")
    assert a == "Queen"
    assert t == "Bohemian Rhapsody"
    t2, a2 = clean_song_metadata_for_lyrics("Blinding Lights (Official Audio)", "The Weeknd - Topic")
    assert a2 == "The Weeknd"
    assert t2 == "Blinding Lights"

    # Karaoke search runs YouTube search with "karaoke lyrics instrumental"
    async def _run() -> None:
        seen_exprs: list[str] = []

        async def fake_spawn(*cmd, **kwargs):
            cli = _strip_ytdlp_prefix(cmd)
            expr = cli[cli.index("--") + 1]
            seen_exprs.append(expr)
            payload = {
                "entries": [
                    {
                        "id": "kar12345678",
                        "title": "Bohemian Rhapsody Karaoke Version",
                        "uploader": "Sing King",
                        "duration": 355,
                    }
                ]
            }
            return _FakeProc(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, dns_resolver=lambda _: ["93.184.216.34"])
        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            res = await svc.search("bohemian rhapsody", source="karaoke", limit=5)
        assert res.source == "karaoke"
        assert res.count == 1
        assert seen_exprs == ["ytsearch5:bohemian rhapsody karaoke lyrics instrumental"]
        assert res.results[0].source == "youtube"
        assert res.results[0].isKaraoke is True
        assert res.results[0].sourceName == "YouTube Karaoke"

    asyncio.run(_run())


def test_lrclib_fallback_caching_fail_open_and_dyn_subs_endpoint(tmp_path: Path) -> None:
    lrc_hits = {"get": 0, "search": 0}
    sample_lrc = "[00:01.00]First lyric line\n[00:04.50]Second lyric line\n"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "lrclib.net" and request.url.path == "/api/get":
            lrc_hits["get"] += 1
            if request.url.params.get("track_name") == "Midnight Rain":
                return httpx.Response(200, json={"syncedLyrics": sample_lrc, "duration": 180})
            return httpx.Response(404)
        if request.url.host == "lrclib.net" and request.url.path == "/api/search":
            lrc_hits["search"] += 1
            if "Starlight" in (request.url.params.get("track_name") or request.url.params.get("q") or ""):
                return httpx.Response(
                    200,
                    json=[
                        {"artistName": "Muse", "trackName": "Starlight", "duration": 240, "syncedLyrics": sample_lrc}
                    ],
                )
            return httpx.Response(500)
        return httpx.Response(404)

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=mock_http)
    sub_mgr = SubtitleManager(updater, http_client=mock_http, dns_resolver=lambda _: ["93.184.216.34"])

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        subtitle_manager=sub_mgr,
        http_client=mock_http,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        # Unassigned dyn slot -> 404
        assert client.get("/api/v1/dyn/subs/0.json").status_code == 404
        assert client.get("/api/v1/dyn/subs/512.json").status_code == 404

        # Enqueue a SoundCloud audio track -> GET /api/v1/dyn/subs/{slot}.json resolves LRCLIB directly!
        enq_sc = client.post(
            "/api/v1/rooms/1/enqueue",
            json={
                "url": "https://soundcloud.com/lofi/midnight-rain",
                "title": "Midnight Rain (Official Audio)",
                "artist": "Lofi Beats",
                "duration": 180,
            },
        )
        assert enq_sc.status_code == 201
        ds_sc = enq_sc.json()["dynSlot"]

        r_sub = client.get(f"/api/v1/dyn/subs/{ds_sc}.json")
        assert r_sub.status_code == 200
        sub_json = r_sub.json()
        _validator("subtitles").validate(sub_json)
        assert sub_json["source"] == "lrclib"
        assert sub_json["isLyrics"] is True
        assert sub_json["cues"][0][2] == "First lyric line"
        assert lrc_hits["get"] == 1

        # Second call served from cache
        assert client.get(f"/api/v1/dyn/subs/{ds_sc}.json").status_code == 200
        assert lrc_hits["get"] == 1

        # Enqueue YouTube track with no embedded subs -> yt-dlp yields none -> automatic LRCLIB /api/search fallback!
        enq_yt = client.post(
            "/api/v1/rooms/1/enqueue",
            json={
                "url": "https://www.youtube.com/watch?v=nosubs12345",
                "title": "Muse - Starlight (Official Video)",
                "duration": 240,
            },
        )
        assert enq_yt.status_code == 201
        ds_yt = enq_yt.json()["dynSlot"]

        async def fake_yt_no_subs(*cmd, **kwargs):
            return _FakeProc(returncode=0, stdout=b"", stderr=b"")

        with patch("asyncio.create_subprocess_exec", side_effect=fake_yt_no_subs):
            r_yt_sub = client.get(f"/api/v1/dyn/subs/{ds_yt}.json")
        assert r_yt_sub.status_code == 200
        yt_sub_json = r_yt_sub.json()
        _validator("subtitles").validate(yt_sub_json)
        assert yt_sub_json["source"] == "lrclib"
        assert yt_sub_json["isLyrics"] is True
        assert lrc_hits["search"] == 1

        # Unknown track fails open cleanly (404, never 500)
        enq_unk = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://cdn.example.com/unknown.mp3", "title": "Totally Unknown Song"},
        )
        ds_unk = enq_unk.json()["dynSlot"]
        assert client.get(f"/api/v1/dyn/subs/{ds_unk}.json").status_code == 404

        # Disabled subtitles -> 403
        app.state.runtime.settings.enableSubtitles = False
        assert client.get(f"/api/v1/dyn/subs/{ds_sc}.json").status_code == 403


# ---------------------------------------------------------------------------
# 7. Twitch Format Selection Refinement & Optional twitchPreferMasterHls
# ---------------------------------------------------------------------------


def test_twitch_format_selection_and_master_hls_toggle(tmp_path: Path) -> None:
    tw_url = "https://www.twitch.tv/bobross"
    assert is_twitch_url(tw_url) is True
    assert is_twitch_url("https://usher.ttvnw.net/api/channel/hls/bobross.m3u8") is True
    assert is_twitch_url("https://www.youtube.com/watch?v=abc") is False

    # Every Twitch format branch forbids audio_only (vcodec!=none / vcodec^=avc1) and parses cleanly
    for plat in ("pc", "android", "ios"):
        expr = select_format_expression(plat, audio_only=False, source_url=tw_url)
        yt_dlp.parse_options(["-f", expr])
        for branch in expr.split("/"):
            assert "vcodec" in branch, f"Twitch branch lacks vcodec filter: {branch}"

    # Fallback stream picks 1080p60 on PC and 720p60 on mobile (never audio_only)
    twitch_info = {
        "webpage_url": tw_url,
        "is_live": True,
        "manifest_url": "https://usher.ttvnw.net/api/channel/hls/bobross.m3u8?sig=master",
        "formats": [
            {
                "format_id": "audio_only",
                "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/audio_only.m3u8",
                "protocol": "m3u8_native",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "abr": 160,
            },
            {
                "format_id": "480p",
                "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/480p.m3u8",
                "protocol": "m3u8_native",
                "height": 480,
                "fps": 30,
                "vcodec": "avc1.4D401F",
                "acodec": "mp4a.40.2",
                "tbr": 1400,
            },
            {
                "format_id": "720p60",
                "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/720p60.m3u8",
                "protocol": "m3u8_native",
                "height": 720,
                "fps": 60,
                "vcodec": "avc1.4D4020",
                "acodec": "mp4a.40.2",
                "tbr": 3200,
            },
            {
                "format_id": "936p60",
                "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/936p60.m3u8",
                "protocol": "m3u8_native",
                "height": 936,
                "fps": 60,
                "vcodec": "avc1.640029",
                "acodec": "mp4a.40.2",
                "tbr": 5800,
            },
            {
                "format_id": "1080p60",
                "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/1080p60.m3u8",
                "protocol": "m3u8_native",
                "height": 1080,
                "fps": 60,
                "vcodec": "avc1.64002A",
                "acodec": "mp4a.40.2",
                "tbr": 6500,
            },
        ],
    }

    url_pc, _, _, is_aud_pc = _select_fallback_stream(
        twitch_info, "pc", ServerSettings(twitchPreferMasterHls=False), audio_only=False, source_url=tw_url
    )
    assert url_pc.endswith("/1080p60.m3u8")
    assert is_aud_pc is False

    url_mob, _, _, is_aud_mob = _select_fallback_stream(
        twitch_info, "android", ServerSettings(twitchPreferMasterHls=False), audio_only=False, source_url=tw_url
    )
    assert url_mob.endswith("/720p60.m3u8")
    assert is_aud_mob is False

    # When twitchPreferMasterHls=True, returns adaptive master manifest_url on Twitch!
    async def _run() -> None:
        ytdlp_info = {
            "title": "Bob Ross Live",
            "is_live": True,
            "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/1080p60.m3u8",
            "manifest_url": "https://usher.ttvnw.net/api/channel/hls/bobross.m3u8?sig=master",
            "vcodec": "avc1.64002A",
            "acodec": "mp4a.40.2",
            "protocol": "m3u8_native",
        }

        async def fake_spawn(*cmd, **kwargs):
            return _FakeProc(returncode=0, stdout=json.dumps(ytdlp_info).encode("utf-8"))

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            fixed = await resolver.resolve_stream(tw_url, "pc", ServerSettings(twitchPreferMasterHls=False))
            assert fixed.stream_url.endswith("/1080p60.m3u8")
            assert fixed.media_type == "live"

            resolver.clear_cache()
            master = await resolver.resolve_stream(tw_url, "pc", ServerSettings(twitchPreferMasterHls=True))
            assert master.stream_url == "https://usher.ttvnw.net/api/channel/hls/bobross.m3u8?sig=master"
            assert master.content_type == "application/vnd.apple.mpegurl"
            assert master.media_type == "live"

    asyncio.run(_run())
