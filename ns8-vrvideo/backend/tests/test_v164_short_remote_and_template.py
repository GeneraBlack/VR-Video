from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from jsonschema import Draft7Validator, Draft202012Validator

from app import MAX_ROOMS, PROTOCOL_VERSION, SERVER_VERSION
from app.main import create_app
from app.models import PlaylistSourceConfig, ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver
from app.rooms import RoomManager, generate_room_qr_png
from app.store import StateStore
from app.updater import YtdlpUpdater

NS8_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _build_app(tmp_path: Path):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enableWebRemoteRooms=True, enablePublicSearch=True))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )


def test_server_version_is_1_7_0(tmp_path: Path) -> None:
    assert SERVER_VERSION == "1.7.0"
    assert PROTOCOL_VERSION == 1

    app = _build_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["serverVersion"] == "1.7.0"

        cfg = client.get("/api/v1/config.json")
        assert cfg.status_code == 200
        cfg_json = cfg.json()
        _validator("config").validate(cfg_json)
        assert cfg_json["serverVersion"] == "1.7.0"


def test_short_remote_routes_r_0_to_512_and_out_of_range_404(tmp_path: Path) -> None:
    app = _build_app(tmp_path)
    with TestClient(app) as client:
        # /r/0 through /r/512 all serve the portal HTML with security headers
        for room_num in (0, 1, 2, 15, 16, 17, 128, 256, 511, MAX_ROOMS):
            resp = client.get(f"/r/{room_num}")
            assert resp.status_code == 200, f"/r/{room_num} returned {resp.status_code}"
            assert "text/html" in resp.headers["content-type"]
            assert "VR-Video — Globaler Katalog" in resp.text
            assert "innerHTML" not in resp.text
            assert resp.headers["x-content-type-options"] == "nosniff"
            assert resp.headers["x-frame-options"] == "DENY"
            assert "frame-ancestors 'none'" in resp.headers["content-security-policy"]

        # Out-of-range values return 404 SLOT_NOT_FOUND
        for bad_room in (-1, MAX_ROOMS + 1, 999):
            resp = client.get(f"/r/{bad_room}")
            assert resp.status_code == 404, f"/r/{bad_room} returned {resp.status_code}"
            body = resp.json()
            assert body["error"]["code"] == "SLOT_NOT_FOUND"

        # Backwards compatibility: /remote/0..512 still works identically
        for legacy_room in (0, 1, 15, 16, 256, 511, MAX_ROOMS):
            resp = client.get(f"/remote/{legacy_room}")
            assert resp.status_code == 200
            assert "text/html" in resp.headers["content-type"]
        assert client.get("/remote/-1").status_code == 404
        assert client.get(f"/remote/{MAX_ROOMS + 1}").status_code == 404


def test_room_qr_png_encodes_short_one_based_r_url(tmp_path: Path) -> None:
    mgr = RoomManager()
    captured_urls: list[str] = []

    def _spy(url: str, *, scale: int = 8, border: int = 2) -> bytes:
        captured_urls.append(url)
        return generate_room_qr_png(url, scale=scale, border=border)

    with patch("app.rooms.generate_room_qr_png", side_effect=_spy):
        png_r0 = mgr.get_room_qr_png(0, "https://relay.example.com/")
        png_r15 = mgr.get_room_qr_png(15, "https://relay.example.com")

    assert captured_urls == [
        "https://relay.example.com/r/1",
        "https://relay.example.com/r/16",
    ]
    assert png_r0.startswith(b"\x89PNG\r\n\x1a\n")
    assert png_r15.startswith(b"\x89PNG\r\n\x1a\n")
    assert png_r0 == generate_room_qr_png("https://relay.example.com/r/1")
    assert png_r15 == generate_room_qr_png("https://relay.example.com/r/16")

    # Also verify HTTP endpoint /api/v1/rooms/0/qr.png encodes /r/1 for request base URL
    app = _build_app(tmp_path)
    with TestClient(app, base_url="https://relay.example.com") as client:
        qr_resp = client.get("/api/v1/rooms/0/qr.png")
        assert qr_resp.status_code == 200
        assert qr_resp.headers["content-type"] == "image/png"
        assert qr_resp.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert qr_resp.content == generate_room_qr_png("https://relay.example.com/r/1")


def test_portal_html_v164_short_route_url_prefill_and_node_runtime(tmp_path: Path) -> None:
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in PORTAL_HTML

    assert "/^\\/r\\/(\\d{1,3})\\/?$/i" in PORTAL_HTML
    assert "/^\\/remote\\/(\\d{1,3})\\/?$/i" in PORTAL_HTML
    assert "parseOneBasedRoomParam" in PORTAL_HTML
    assert "parsePrefillHttpUrl" in PORTAL_HTML
    assert 'params.has("url")' in PORTAL_HTML

    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    script_src = m.group(1)

    node_bin = shutil.which("node")
    if not node_bin:
        return

    # 1. Syntax check via node --check
    js_file = tmp_path / "portal_v164_check.js"
    js_file.write_text(script_src, encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    # 2. Functional DOM harness testing /r/1..16, /r/0, /remote/0..16, and ?url= prefill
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
  const el = {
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
    getAttribute(k) { return this.attrs[k] || null; },
    addEventListener() {},
    querySelectorAll() { return []; },
  };
  return el;
}

function runScenario(pathname, search) {
  const hiddenIds = new Set([
    "roomBadge", "roomBoundBanner", "roomsDisabledNotice", "pinRequiredNote",
    "searchDisabledNotice", "directUrlBar", "directTwitchBadge", "tabCatalog",
    "tabRelay", "disabledNotice", "passcodeWrap"
  ]);
  const elements = new Map();
  function getEl(id) {
    if (!elements.has(id)) elements.set(id, makeEl(id, hiddenIds.has(id)));
    return elements.get(id);
  }
  const sandbox = {
    URL,
    URLSearchParams,
    console,
    setTimeout: () => 0,
    clearTimeout: () => {},
    navigator: {},
    fetch: () => new Promise(() => {}),
    window: {
      location: {
        pathname,
        search,
        origin: "https://relay.example.com",
      },
    },
    document: {
      getElementById: getEl,
      createElement: (tag) => makeEl(tag, false),
      createTextNode: (txt) => ({ textContent: String(txt) }),
    },
  };
  vm.runInNewContext(scriptSrc, sandbox);
  return {
    roomInputValue: getEl("roomNumberInput").value,
    roomBoundVisible: !getEl("roomBoundBanner").classList.contains("hidden"),
    roomBadgeText: getEl("roomBadge").textContent,
    directPlayText: getEl("directPlayNowBtn").textContent,
    liveQuery: getEl("liveQuery").value,
    directBarVisible: !getEl("directUrlBar").classList.contains("hidden"),
    directPreview: getEl("directUrlPreview").textContent,
    directTwitchVisible: !getEl("directTwitchBadge").classList.contains("hidden"),
    remoteTabVisible: !getEl("tabRemote").classList.contains("hidden"),
  };
}

const cases = [
  ["/r/1", "", { roomInputValue: "1", roomBoundVisible: true, roomBadgeText: "Room 01", directBarVisible: false }],
  ["/r/0", "", { roomInputValue: "1", roomBoundVisible: true, roomBadgeText: "Room 01", directBarVisible: false }],
  ["/r/4", "", { roomInputValue: "4", roomBoundVisible: true, roomBadgeText: "Room 04", directPlayText: "Sofort in Room 04 abspielen" }],
  ["/r/16", "", { roomInputValue: "16", roomBoundVisible: true, roomBadgeText: "Room 16", directPlayText: "Sofort in Room 16 abspielen" }],
  ["/r/256", "", { roomInputValue: "256", roomBoundVisible: true, roomBadgeText: "Room 256", directPlayText: "Sofort in Room 256 abspielen" }],
  ["/r/512", "", { roomInputValue: "512", roomBoundVisible: true, roomBadgeText: "Room 512", directPlayText: "Sofort in Room 512 abspielen" }],
  ["/remote/0", "", { roomInputValue: "1", roomBoundVisible: true, roomBadgeText: "Room 01" }],
  ["/remote/4", "", { roomInputValue: "5", roomBoundVisible: true, roomBadgeText: "Room 05" }],
  ["/remote/16", "", { roomInputValue: "17", roomBoundVisible: true, roomBadgeText: "Room 17" }],
  ["/remote/511", "", { roomInputValue: "512", roomBoundVisible: true, roomBadgeText: "Room 512" }],
  ["/remote/512", "", { roomInputValue: "512", roomBoundVisible: true, roomBadgeText: "Room 512" }],
  ["/", "?url=" + encodeURIComponent("https://www.twitch.tv/bobross"), {
    roomInputValue: "1",
    roomBoundVisible: false,
    liveQuery: "https://www.twitch.tv/bobross",
    directBarVisible: true,
    directPreview: "https://www.twitch.tv/bobross",
    directTwitchVisible: true,
    remoteTabVisible: true,
  }],
  ["/r/3", "?url=" + encodeURIComponent("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), {
    roomInputValue: "3",
    roomBoundVisible: true,
    roomBadgeText: "Room 03",
    directPlayText: "Sofort in Room 03 abspielen",
    liveQuery: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    directBarVisible: true,
    directPreview: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    directTwitchVisible: false,
  }],
  ["/r/2", "?url=" + encodeURIComponent("javascript:alert(1)"), {
    roomInputValue: "2",
    roomBoundVisible: true,
    liveQuery: "",
    directBarVisible: false,
  }],
  ["/", "?url=" + encodeURIComponent("https://example.com/has space"), {
    liveQuery: "",
    directBarVisible: false,
  }],
];

for (const [path, search, expected] of cases) {
  const actual = runScenario(path, search);
  for (const [k, v] of Object.entries(expected)) {
    if (actual[k] !== v) {
      console.error("FAIL", path + search, k, "expected:", v, "actual:", actual[k]);
      process.exit(1);
    }
  }
}
console.log("OK");
"""
    harness_file = tmp_path / "portal_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file)],
        capture_output=True,
        text=True,
    )
    assert run_proc.returncode == 0, f"Portal JS runtime harness failed: {run_proc.stdout}\n{run_proc.stderr}"


def test_cockpit_settings_live_channels_template_and_i18n() -> None:
    ui_root = NS8_ROOT / "ui"
    settings_vue = (ui_root / "src" / "views" / "Settings.vue").read_text(encoding="utf-8")
    assert "insertLiveChannelsTemplate" in settings_vue
    assert 'kind="secondary"' in settings_vue
    assert 'type="button"' in settings_vue
    assert "settings.insert_live_channels_template" in settings_vue
    assert "settings.playlists_vr_hint" in settings_vue
    assert "https://www.twitch.tv/bobross" in settings_vue
    assert "https://www.youtube.com/@LofiGirl/live" in settings_vue

    en = json.loads((ui_root / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8"))
    de = json.loads((ui_root / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8"))
    assert en["settings"]["insert_live_channels_template"] == "Insert Live Channels Template (Twitch & YouTube)"
    assert de["settings"]["insert_live_channels_template"] == "Live-Kanäle-Vorlage (Twitch & YouTube) einfügen"
    assert "Tab 1" in en["settings"]["playlists_vr_hint"]
    assert "Tab 1" in de["settings"]["playlists_vr_hint"]

    # Validate the exact template payload against backend Pydantic model and NS8 configure-module schema
    template_playlist = {
        "id": "live-channels",
        "title": "Live Channels (Twitch & YouTube)",
        "kind": "live",
        "preferredBackend": "avpro",
        "entries": [
            {"url": "https://www.twitch.tv/bobross", "title": "Bob Ross 24/7 (Twitch Live)", "mediaType": "live"},
            {"url": "https://www.youtube.com/@LofiGirl/live", "title": "Lofi Girl Radio (YouTube Live)", "mediaType": "live"},
        ],
    }
    parsed = PlaylistSourceConfig.model_validate(template_playlist)
    assert parsed.id == "live-channels"
    assert parsed.kind == "live"
    assert parsed.preferredBackend == "avpro"
    assert len(parsed.entries) == 2

    action_schema = json.loads(
        (NS8_ROOT / "imageroot" / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8")
    )
    Draft7Validator(action_schema).validate({"host": "relay.example.com", "playlists": [template_playlist]})

    node_bin = shutil.which("node")
    if not node_bin:
        return

    method_match = re.search(
        r"(insertLiveChannelsTemplate\(\)\s*\{.*?\n    \}),\n    async saveSettings",
        settings_vue,
        re.S,
    )
    assert method_match is not None, "Could not locate insertLiveChannelsTemplate() in Settings.vue"
    node_code = (
        "const obj = { "
        + method_match.group(1)
        + " };\n"
        r"""
function makeCtx(initial) {
  return {
    playlistsJson: initial,
    error: { playlists: "" },
    $t: (k) => k,
    insert: obj.insertLiveChannelsTemplate,
  };
}

// 1. Empty/whitespace starts from [] and inserts live-channels
let c = makeCtx("   ");
c.insert();
let arr = JSON.parse(c.playlistsJson);
if (arr.length !== 1 || arr[0].id !== "live-channels" || c.error.playlists !== "") process.exit(11);

// 2. Calling again does not duplicate live-channels
c.insert();
arr = JSON.parse(c.playlistsJson);
if (arr.length !== 1 || arr[0].id !== "live-channels") process.exit(12);

// 3. Appends to existing playlist without removing it
c = makeCtx(JSON.stringify([{ id: "music", title: "Music", entries: [] }]));
c.insert();
arr = JSON.parse(c.playlistsJson);
if (arr.length !== 2 || arr[0].id !== "music" || arr[1].id !== "live-channels" || c.error.playlists !== "") process.exit(13);

// 4. Invalid JSON sets error.playlists and preserves user text
const broken = "{not valid json";
c = makeCtx(broken);
c.insert();
if (c.playlistsJson !== broken || c.error.playlists !== "settings.playlists_json_invalid") process.exit(14);

// 5. Non-array JSON sets error.playlists and preserves user text
const nonArr = '{"id":"foo"}';
c = makeCtx(nonArr);
c.insert();
if (c.playlistsJson !== nonArr || c.error.playlists !== "settings.playlists_json_invalid") process.exit(15);
"""
    )
    proc = subprocess.run([node_bin, "-e", node_code], capture_output=True, text=True)
    assert proc.returncode == 0, f"insertLiveChannelsTemplate JS test failed (rc={proc.returncode}): {proc.stderr}"
