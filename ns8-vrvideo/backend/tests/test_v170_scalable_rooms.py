from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import (
    MAX_DYNAMIC_SLOTS,
    MAX_ROOM_SLOTS,
    MAX_ROOMS,
    PROTOCOL_VERSION,
    SERVER_VERSION,
)
from app.main import create_app
from app.models import ServerListSourceConfig, ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import (
    DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
    RoomManager,
    RoomNotFoundError,
    RoomSlotNotFoundError,
    generate_room_qr_png,
)
from app.store import StateStore
from app.updater import YtdlpUpdater

PROTOCOL_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1"
SCHEMAS_DIR = PROTOCOL_DIR / "schemas"
FIXTURES_DIR = PROTOCOL_DIR / "fixtures"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


class _V170Resolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater, http_client: httpx.AsyncClient | None = None) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=http_client)

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        if "twitch.tv/" in source_url:
            return ResolvedStream(
                stream_url="https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_v170.m3u8",
                media_type="live",
                content_type="application/vnd.apple.mpegurl",
                is_live=True,
                title="Twitch Live",
                expires_at=time.monotonic() + 60,
                http_headers={},
            )
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/yt_v170.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="YouTube VOD",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _build_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    server_list_sources: list[ServerListSourceConfig] | None = None,
    room_manager: RoomManager | None = None,
    http_client: httpx.AsyncClient | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(settings or ServerSettings(enableWebRemoteRooms=True, enablePublicSearch=True))
    if server_list_sources is not None:
        store.save_server_list_sources(server_list_sources)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _V170Resolver(updater, http_client=http_client)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        room_manager=room_manager,
        http_client=http_client,
        enable_background_tasks=False,
        room_rate_limit_per_min=1000,
    )


def test_v170_constants_and_protocol_v1_fixtures() -> None:
    assert SERVER_VERSION == "2.13.0"
    assert PROTOCOL_VERSION == 1
    assert MAX_ROOMS == 512
    assert MAX_ROOM_SLOTS == 16
    assert MAX_DYNAMIC_SLOTS == 512

    cfg_validator = _validator("config")
    for fixture_name in ("config.valid.json", "config.forward_compat.json"):
        fixture_data = json.loads((FIXTURES_DIR / fixture_name).read_text(encoding="utf-8"))
        cfg_validator.validate(fixture_data)


def test_512_rooms_routes_state_qr_and_health(tmp_path: Path) -> None:
    app = _build_app(tmp_path)
    room_validator = _validator("room_state")

    with TestClient(app, base_url="https://relay.example.com") as client:
        # Short /r/1..512 and legacy /remote/0..512 routes
        for ok_path in ("/r/0", "/r/1", "/r/256", "/r/512", "/remote/0", "/remote/256", "/remote/511", "/remote/512"):
            r = client.get(ok_path)
            assert r.status_code == 200, f"{ok_path} returned {r.status_code}"
            assert "text/html" in r.headers["content-type"]

        for bad_path in ("/r/-1", "/r/513", "/remote/-1", "/remote/513"):
            r = client.get(bad_path)
            assert r.status_code == 404, f"{bad_path} returned {r.status_code}"
            assert r.json()["error"]["code"] == "SLOT_NOT_FOUND"

        # Room 511 (Room 512) state, enqueue, QR code, and out-of-range Room 512 -> 404
        assert client.get("/api/v1/rooms/512/state.json").status_code == 404
        assert client.get("/api/v1/rooms/-1/state.json").status_code == 404

        enq = client.post(
            "/api/v1/rooms/511/enqueue",
            json={
                "url": "https://www.youtube.com/watch?v=highRoom511",
                "title": "High Room Track",
                "mediaType": "video",
                "playNow": True,
            },
        )
        assert enq.status_code == 201
        enq_body = enq.json()
        assert enq_body["room"] == 511
        assert enq_body["slot"] == 0
        assert enq_body["globalSlot"] == 511 * 16
        assert enq_body["dynSlot"] == 0
        assert enq_body["item"]["dynSlot"] == 0

        st_resp = client.get("/api/v1/rooms/511/state.json")
        assert st_resp.status_code == 200
        st = st_resp.json()
        room_validator.validate(st)
        assert st["room"] == 511
        assert len(st["items"]) == 1
        assert st["items"][0]["dynSlot"] == 0
        assert st["items"][0]["globalSlot"] == 511 * 16

        qr = client.get("/api/v1/rooms/511/qr.png")
        assert qr.status_code == 200
        assert qr.headers["content-type"] == "image/png"
        assert qr.content == generate_room_qr_png("https://relay.example.com/r/512")

        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.13.0"
        assert health["maxRooms"] == 512
        assert health["dynamicSlots"] == 512
        assert health["activeRooms"] == 1
        assert health["polledRooms"] == 1


def test_dynamic_pool_lru_eviction_reclamation_and_expiry() -> None:
    now = [100.0]
    mgr = RoomManager(
        max_rooms=8,
        slots_per_room=16,
        max_dynamic_slots=4,
        inactivity_ttl_seconds=3600.0,
        clock=lambda: now[0],
    )

    # Out-of-range and bool validation on get_dynamic_slot
    for bad in (-1, 4, 512, True):
        with pytest.raises(RoomSlotNotFoundError):
            mgr.get_dynamic_slot(bad)  # type: ignore[arg-type]
    assert mgr.get_dynamic_slot(0) is None

    # Fill all 4 dynamic slots across rooms 0..3 at t=100, 110, 120, 130
    targets = []
    for rid in range(4):
        tgt = mgr.enqueue(rid, source_url=f"https://cdn.example.com/r{rid}.mp4", title=f"R{rid}")
        targets.append(tgt)
        now[0] += 10.0

    assert [t.dyn_slot for t in targets] == [0, 1, 2, 3]
    assert [t.enqueued_mono for t in targets] == [100.0, 110.0, 120.0, 130.0]

    # Clear room 1 -> frees dyn_slot 1 immediately
    assert mgr.clear_room(1) == 1
    assert mgr.get_dynamic_slot(1) is None

    # Next enqueue reuses freed empty slot 1 before evicting any occupied slot!
    now[0] = 150.0
    t_reused = mgr.enqueue(4, source_url="https://cdn.example.com/r4.mp4", title="R4")
    assert t_reused.dyn_slot == 1
    assert mgr.get_dynamic_slot(1) is t_reused

    # Pool is now full: {0: t=100, 1: t=150, 2: t=120, 3: t=130}.
    # Next enqueue at t=160 MUST evict oldest (slot 0, t=100), NOT slot 2!
    now[0] = 160.0
    t_lru1 = mgr.enqueue(5, source_url="https://cdn.example.com/r5.mp4", title="R5")
    assert t_lru1.dyn_slot == 0
    assert mgr.get_dynamic_slot(0) is t_lru1
    assert mgr.get_dynamic_slot(1) is t_reused
    assert mgr.get_dynamic_slot(2) is targets[2]
    assert mgr.get_dynamic_slot(3) is targets[3]

    # Next enqueue at t=170 MUST evict slot 2 (t=120), keeping 3 (t=130), 1 (t=150), 0 (t=160) alive!
    now[0] = 170.0
    t_lru2 = mgr.enqueue(6, source_url="https://cdn.example.com/r6.mp4", title="R6")
    assert t_lru2.dyn_slot == 2
    assert mgr.get_dynamic_slot(2) is t_lru2
    assert mgr.get_dynamic_slot(3) is targets[3]

    # Expire room 3 past inactivity TTL -> get_dynamic_slot(3) expires & returns None
    now[0] = 130.0 + 3600.0 + 1.0
    assert mgr.get_dynamic_slot(3) is None


def test_dynamic_slot_endpoint_playback_and_legacy_compat(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/Items":
            return httpx.Response(200, json={"Items": [], "TotalRecordCount": 0})
        if request.url.path.startswith("/Audio/"):
            return httpx.Response(
                200,
                content=b"ID3\x03\x00\x00\x00FAKE_MP3",
                headers={"Content-Type": "audio/mpeg", "Accept-Ranges": "bytes"},
            )
        return httpx.Response(404)

    sources = [
        ServerListSourceConfig(
            id="jf-music",
            title="Music",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="DYN_SECRET_KEY",
            itemTypes="Audio",
        )
    ]
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    app = _build_app(tmp_path, server_list_sources=sources, http_client=http_client)

    with TestClient(app) as client:
        # Unassigned, out-of-range, and bad platform error contracts
        assert client.get("/api/v1/dyn/pc/0").status_code == 404
        assert client.get("/api/v1/dyn/pc/512").status_code == 404
        assert client.get("/api/v1/dyn/pc/-1").status_code == 404
        bad_plat = client.get("/api/v1/dyn/switch/0")
        assert bad_plat.status_code == 400
        assert bad_plat.json()["error"]["code"] == "UNSUPPORTED_PLATFORM"

        # 1. Enqueue YouTube VOD into room 200 -> dynSlot 0
        e_yt = client.post(
            "/api/v1/rooms/200/enqueue",
            json={"url": "https://www.youtube.com/watch?v=dynYt001", "title": "YT VOD"},
        )
        assert e_yt.status_code == 201
        ds_yt = e_yt.json()["dynSlot"]
        assert ds_yt == 0

        # 2. Enqueue Twitch Live into room 350 -> dynSlot 1
        e_tw = client.post(
            "/api/v1/rooms/350/enqueue",
            json={"url": "https://www.twitch.tv/bobross", "title": "Bob Ross Live"},
        )
        assert e_tw.status_code == 201
        ds_tw = e_tw.json()["dynSlot"]
        assert ds_tw == 1

        # 3. Enqueue Jellyfin FLAC audio into room 500 -> dynSlot 2 (auto MP3 transcode + api_key)
        e_jf = client.post(
            "/api/v1/rooms/500/enqueue",
            json={
                "url": "https://media.public.example/Audio/flac99/stream.mp3?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2",
                "title": "Lossless Track",
                "mediaType": "audio",
                "sourceId": "jf-music",
                "jellyfinItemId": "flac99",
            },
        )
        assert e_jf.status_code == 201
        assert "DYN_SECRET_KEY" not in e_jf.text
        ds_jf = e_jf.json()["dynSlot"]
        assert ds_jf == 2

        # Playback via /api/v1/dyn/{platform}/{slot} (GET & HEAD)
        r_yt = client.get(f"/api/v1/dyn/android/{ds_yt}", follow_redirects=False)
        assert r_yt.status_code == 302
        assert r_yt.headers["location"] == "https://cdn.example.com/android/yt_v170.mp4"

        r_yt_head = client.head(f"/api/v1/dyn/pc/{ds_yt}", follow_redirects=False)
        assert r_yt_head.status_code == 302

        r_tw = client.get(f"/api/v1/dyn/ios/{ds_tw}", follow_redirects=False)
        assert r_tw.status_code == 302
        assert r_tw.headers["location"] == "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_v170.m3u8"
        assert r_tw.headers["x-vrvideo-media-type"] == "live"

        r_jf = client.get(f"/api/v1/dyn/pc/{ds_jf}", follow_redirects=False)
        assert r_jf.status_code == 302
        assert r_jf.headers["x-vrvideo-media-type"] == "audio"
        assert (
            r_jf.headers["location"]
            == "https://media.public.example/Audio/flac99/stream.mp3"
            "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2&api_key=DYN_SECRET_KEY"
        )

        # Proxy policy enforced on /api/v1/dyn
        assert client.get(f"/api/v1/dyn/pc/{ds_jf}?mode=proxy").status_code == 403
        app.state.runtime.settings.proxyMode = True
        r_proxy = client.get(f"/api/v1/dyn/pc/{ds_jf}?mode=proxy")
        assert r_proxy.status_code == 200
        assert r_proxy.headers["content-type"].startswith("audio/mpeg")
        assert r_proxy.content.startswith(b"ID3")
        app.state.runtime.settings.proxyMode = False

        # Legacy /api/v1/rooms/{room}/{platform}/{slot} backwards compatibility
        r_legacy = client.get("/api/v1/rooms/200/pc/0", follow_redirects=False)
        assert r_legacy.status_code == 302
        assert r_legacy.headers["location"] == "https://cdn.example.com/pc/yt_v170.mp4"

        # Clear room 200 -> dynSlot 0 becomes 404 SLOT_NOT_FOUND
        assert client.delete("/api/v1/rooms/200").status_code == 200
        assert client.get(f"/api/v1/dyn/pc/{ds_yt}").status_code == 404

    # Disabled enableWebRemoteRooms -> 403 on /api/v1/dyn
    app_off = _build_app(tmp_path / "off", settings=ServerSettings(enableWebRemoteRooms=False))
    with TestClient(app_off) as client:
        assert client.get("/api/v1/dyn/pc/0").status_code == 403


def test_suggested_free_rooms_broker_peek_and_config_cache_control(tmp_path: Path) -> None:
    now = [1000.0]
    mgr = RoomManager(
        max_rooms=6,
        slots_per_room=16,
        max_dynamic_slots=16,
        clock=lambda: now[0],
    )
    app = _build_app(tmp_path, room_manager=mgr)
    cfg_validator = _validator("config")

    with TestClient(app) as client:
        # Room 0: actively polled by VRChat world (no ?peek=1)
        assert client.get("/api/v1/rooms/0/state.json").status_code == 200
        assert mgr.is_room_busy(0) is True
        assert mgr.active_polled_room_count() == 1

        # Room 1: peeked by Web Portal (?peek=1) -> MUST NOT be marked polled or busy!
        assert client.get("/api/v1/rooms/1/state.json?peek=1").status_code == 200
        assert mgr.is_room_busy(1) is False
        assert mgr.active_polled_room_count() == 1

        # Room 2: occupied with an enqueued item (not polled) -> busy!
        assert client.post(
            "/api/v1/rooms/2/enqueue",
            json={"url": "https://cdn.example.com/track.mp3", "title": "Occupied"},
        ).status_code == 201
        assert mgr.is_room_busy(2) is True
        assert mgr.active_polled_room_count() == 1  # enqueue does not count as VRChat poll

        # Room 3: PIN-locked -> busy!
        assert client.post("/api/v1/rooms/3/pin", json={"pin": "1234"}).status_code == 200
        assert mgr.is_room_busy(3) is True

        # Only rooms {1, 4, 5} are completely free right now!
        free_3 = mgr.suggest_free_rooms(3)
        assert sorted(free_3) == [1, 4, 5]

        # Asking for 5 rooms pads with unpolled busy rooms (2, 3) BEFORE actively polled room (0)!
        padded_5 = mgr.suggest_free_rooms(5)
        assert len(padded_5) == 5
        assert set(padded_5[:3]) == {1, 4, 5}
        assert set(padded_5[3:5]) == {2, 3}
        assert 0 not in padded_5

        # Asking for all 6 rooms appends actively polled room 0 last
        padded_6 = mgr.suggest_free_rooms(6)
        assert padded_6[-1] == 0

        # /api/v1/config.json uses Cache-Control: no-store and validates against config.schema.json
        cfg_resp = client.get("/api/v1/config.json")
        assert cfg_resp.status_code == 200
        assert cfg_resp.headers["cache-control"] == "no-store"
        cfg = cfg_resp.json()
        cfg_validator.validate(cfg)
        assert cfg["remoteRoomsCount"] == 512
        assert cfg["dynamicSlotCount"] == 512
        assert len(cfg["suggestedFreeRooms"]) == 6
        assert set(cfg["suggestedFreeRooms"][:3]) == {1, 4, 5}

        # Advance clock past active poll window -> room 0 becomes free again!
        now[0] += DEFAULT_ACTIVE_POLL_WINDOW_SECONDS + 1.0
        assert mgr.is_room_busy(0) is False
        assert mgr.active_polled_room_count() == 0
        assert sorted(mgr.suggest_free_rooms(4)) == [0, 1, 4, 5]

    # Full 512-room default app returns 8 unique free rooms in config.json
    full_app = _build_app(tmp_path / "full")
    with TestClient(full_app) as client:
        cfg_full = client.get("/api/v1/config.json")
        assert cfg_full.status_code == 200
        assert cfg_full.headers["cache-control"] == "no-store"
        data = cfg_full.json()
        cfg_validator.validate(data)
        assert data["remoteRoomsCount"] == 512
        assert data["dynamicSlotCount"] == 512
        assert len(data["suggestedFreeRooms"]) == 8
        assert len(set(data["suggestedFreeRooms"])) == 8
        assert all(0 <= r < 512 for r in data["suggestedFreeRooms"])

    # When enableWebRemoteRooms=False: counts=0, suggestedFreeRooms=[], public cache allowed
    off_app = _build_app(tmp_path / "disabled", settings=ServerSettings(enableWebRemoteRooms=False))
    with TestClient(off_app) as client:
        cfg_off = client.get("/api/v1/config.json")
        assert cfg_off.status_code == 200
        assert "max-age=30" in cfg_off.headers["cache-control"]
        data_off = cfg_off.json()
        cfg_validator.validate(data_off)
        assert data_off["remoteRoomsCount"] == 0
        assert data_off["dynamicSlotCount"] == 0
        assert data_off["suggestedFreeRooms"] == []


def test_portal_html_v170_512_rooms_peek_pin_lock_and_xss_safety(tmp_path: Path) -> None:
    # Strict XSS-safety guarantees (DOM APIs only)
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in PORTAL_HTML

    assert 'id="roomNumberInput"' in PORTAL_HTML
    assert 'id="roomPrevBtn"' in PORTAL_HTML
    assert 'id="roomNextBtn"' in PORTAL_HTML
    assert 'id="setPinBtn"' in PORTAL_HTML
    assert 'id="roomSelect"' not in PORTAL_HTML
    assert 'state.json?peek=1' in PORTAL_HTML
    assert "Raum-PIN aktiv" in PORTAL_HTML
    assert "Raum-PIN entfernt" in PORTAL_HTML

    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    script_src = m.group(1)

    node_bin = shutil.which("node")
    if not node_bin:
        return

    js_file = tmp_path / "portal_v170_check.js"
    js_file.write_text(script_src, encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    harness = r"""
const fs = require("fs");
const vm = require("vm");
const scriptSrc = fs.readFileSync(process.argv[2], "utf8");

function makeClassList(initial) {
  const set = new Set(initial || []);
  return {
    add: (c) => set.add(c),
    remove: (c) => set.delete(c),
    toggle: (c, force) => {
      if (force === undefined) {
        if (set.has(c)) set.delete(c); else set.add(c);
      } else if (force) {
        set.add(c);
      } else {
        set.delete(c);
      }
    },
    contains: (c) => set.has(c),
  };
}

function makeEl(id, hidden) {
  const listeners = {};
  return {
    id,
    value: "",
    textContent: "",
    title: "",
    disabled: false,
    required: false,
    className: "",
    classList: makeClassList(hidden ? ["hidden"] : []),
    children: [],
    attrs: {},
    firstChild: null,
    appendChild(child) {
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      this.firstChild = this.children[0] || null;
      return child;
    },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    dispatch(evt, evObj) {
      for (const fn of (listeners[evt] || [])) fn(evObj || { target: this, preventDefault() {} });
    },
    querySelectorAll() { return []; },
  };
}

const hiddenIds = new Set([
  "roomBadge", "roomBoundBanner", "roomsDisabledNotice", "pinRequiredNote",
  "pinActionMsg", "searchDisabledNotice", "directUrlBar", "directTwitchBadge",
  "tabCatalog", "tabRelay", "disabledNotice", "passcodeWrap"
]);
const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) elements.set(id, makeEl(id, hiddenIds.has(id)));
  return elements.get(id);
}

const fetchCalls = [];
let serverPin = "";

function fakeFetch(url, opts) {
  const method = (opts && opts.method) || "GET";
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url, method, body });

  if (url.includes("/pin") && method === "POST") {
    if (serverPin && body.currentPin !== serverPin) {
      return Promise.resolve({
        status: 403,
        text: () => Promise.resolve(JSON.stringify({ error: { message: "Invalid current room PIN." } })),
      });
    }
    serverPin = body.pin || "";
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, room: 511, pinProtected: Boolean(serverPin) })),
    });
  }
  if (url.includes("/state.json")) {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        protocolVersion: 1,
        room: 511,
        revision: 1,
        pinProtected: Boolean(serverPin),
        items: [],
      })),
    });
  }
  if (url.includes("/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({ serverVersion: "1.8.0", enablePublicSearch: true, enableWebRemoteRooms: true }),
    });
  }
  if (url.includes("/community")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({ enabled: true, items: [], count: 0, maxEntries: 100 }),
    });
  }
  return Promise.resolve({ status: 200, text: () => Promise.resolve("{}") });
}

const sandbox = {
  URL,
  URLSearchParams,
  console,
  setTimeout: () => 0,
  clearTimeout: () => {},
  navigator: {},
  fetch: fakeFetch,
  window: { location: { pathname: "/r/512", search: "", origin: "https://relay.example.com" } },
  document: {
    getElementById: getEl,
    createElement: (tag) => makeEl(tag, false),
    createTextNode: (txt) => ({ textContent: String(txt) }),
  },
};

vm.runInNewContext(scriptSrc, sandbox);

(async () => {
  const flush = () => new Promise((r) => setTimeout(r, 25));
  await flush();

  // 1. Bound to /r/512 -> roomNumberInput "512", Room 512, fetched state with ?peek=1
  if (getEl("roomNumberInput").value !== "512" || getEl("roomBadge").textContent !== "Room 512") {
    console.error("FAIL initial room 512:", getEl("roomNumberInput").value, getEl("roomBadge").textContent);
    process.exit(1);
  }
  if (!fetchCalls.some((c) => c.url === "/api/v1/rooms/511/state.json?peek=1")) {
    console.error("FAIL missing ?peek=1 state fetch:", fetchCalls);
    process.exit(2);
  }

  // 2. Next wraps 512 -> 1 (Room 01), Prev wraps 1 -> 512 (Room 512)
  getEl("roomNextBtn").dispatch("click");
  await flush();
  if (getEl("roomNumberInput").value !== "1" || getEl("roomBadge").textContent !== "Room 01") {
    console.error("FAIL wrap next 512->1:", getEl("roomNumberInput").value, getEl("roomBadge").textContent);
    process.exit(3);
  }
  if (!fetchCalls.some((c) => c.url === "/api/v1/rooms/0/state.json?peek=1")) {
    console.error("FAIL missing room 0 ?peek=1 fetch");
    process.exit(4);
  }
  getEl("roomPrevBtn").dispatch("click");
  await flush();
  if (getEl("roomNumberInput").value !== "512" || getEl("roomBadge").textContent !== "Room 512") {
    console.error("FAIL wrap prev 1->512:", getEl("roomNumberInput").value, getEl("roomBadge").textContent);
    process.exit(5);
  }

  // 3. Inline PIN lock: set 4829 -> POST /api/v1/rooms/511/pin -> "Room PIN active ✓"
  getEl("roomPin").value = "4829";
  getEl("setPinBtn").dispatch("click");
  await flush();
  const pinSetCall = fetchCalls.find((c) => c.url === "/api/v1/rooms/511/pin" && c.body && c.body.pin === "4829");
  if (!pinSetCall || pinSetCall.body.currentPin !== "") {
    console.error("FAIL PIN set call:", pinSetCall);
    process.exit(6);
  }
  if (getEl("pinActionMsg").textContent !== "Room PIN active \u2713") {
    console.error("FAIL PIN set feedback:", getEl("pinActionMsg").textContent);
    process.exit(7);
  }

  // 4. Inline PIN removal: clear input -> POST /api/v1/rooms/511/pin with currentPin="4829" -> "Room PIN removed"
  getEl("roomPin").value = "";
  getEl("setPinBtn").dispatch("click");
  await flush();
  const pinClearCall = fetchCalls.find((c) => c.url === "/api/v1/rooms/511/pin" && c.body && c.body.pin === "");
  if (!pinClearCall || pinClearCall.body.currentPin !== "4829") {
    console.error("FAIL PIN remove call:", pinClearCall);
    process.exit(8);
  }
  if (getEl("pinActionMsg").textContent !== "Room PIN removed") {
    console.error("FAIL PIN remove feedback:", getEl("pinActionMsg").textContent);
    process.exit(9);
  }

  console.log("OK");
})().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "portal_v170_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file)],
        capture_output=True,
        text=True,
    )
    assert run_proc.returncode == 0, (
        f"Portal v1.7.0 JS runtime harness failed (rc={run_proc.returncode}): "
        f"{run_proc.stdout}\n{run_proc.stderr}"
    )
