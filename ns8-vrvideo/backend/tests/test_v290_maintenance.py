"""v2.9.0 tests: 1-Click Maintenance Mode schemas, backend API, auto-expire, notice preservation, and Web Remote banner."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, ValidationError

from app.main import create_app
from app.models import (
    DEFAULT_MAINTENANCE_MESSAGE,
    InternalMaintenanceRequest,
    MaintenanceConfigPayload,
    RemoteConfigPayload,
    ServerSettings,
)
from app.portal_html import PORTAL_HTML
from app.profiles import WorldProfile
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import RoomManager
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"
FIXTURES_DIR = REPO_ROOT / "protocol" / "v1" / "fixtures"
EXPECTED_LOCALES = ("en", "de", "ja", "fr", "es")
FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Stub Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    room_manager: RoomManager | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        room_manager=room_manager,
        enable_background_tasks=False,
    )
    return app, data_dir


def _extract_portal_script() -> str:
    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None, "PORTAL_HTML must contain an inline <script> block"
    return m.group(1)


class _PortalCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.attrs_by_id: dict[str, dict[str, str]] = {}
        self.i18n_elements: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        el_id = attr_map.get("id", "")
        if el_id:
            self.ids.add(el_id)
            self.attrs_by_id[el_id] = attr_map
        i18n_attrs = {
            k: v
            for k, v in attr_map.items()
            if k in ("data-i18n", "data-i18n-placeholder", "data-i18n-title", "data-i18n-aria")
        }
        if i18n_attrs:
            self.i18n_elements.append({"tag": tag, "id": el_id, "attrs": i18n_attrs})


# ---------------------------------------------------------------------------
# 1. Schema & Model Tests
# ---------------------------------------------------------------------------


def test_v290_config_and_room_state_schemas_accept_and_reject_maintenance() -> None:
    cfg_val = _validator("config")
    base_cfg = json.loads((FIXTURES_DIR / "config.valid.json").read_text(encoding="utf-8"))
    cfg_val.validate(base_cfg)

    with_maint = dict(
        base_cfg,
        maintenance={
            "active": True,
            "message": "Server restarting for 2 minutes.",
            "startedAtUnix": 1700000000.5,
            "expiresAtUnix": 1700001800.5,
            "autoClearOnUpdate": True,
            "futureExtraField": "allowed",
        },
    )
    cfg_val.validate(with_maint)

    for bad_maint in (
        {"active": "yes"},
        {"message": "x" * 241},
        {"startedAtUnix": -1},
        {"expiresAtUnix": -0.5},
        {"autoClearOnUpdate": 1},
    ):
        with pytest.raises(ValidationError):
            cfg_val.validate(dict(base_cfg, maintenance=bad_maint))

    rs_val = _validator("room_state")
    base_rs = {
        "protocolVersion": 1,
        "room": 0,
        "revision": 1,
        "updatedAt": "2026-12-18T12:00:00Z",
        "items": [],
    }
    rs_val.validate(base_rs)

    rs_val.validate(
        dict(
            base_rs,
            maintenanceActive=True,
            maintenanceMessage="Updating VR-Video backend.",
            maintenanceStartedAtUnix=1700000000.0,
            maintenanceExpiresAtUnix=1700001800.0,
        )
    )

    for bad_rs_patch in (
        {"maintenanceActive": "true"},
        {"maintenanceMessage": "m" * 241},
        {"maintenanceStartedAtUnix": -5},
        {"maintenanceExpiresAtUnix": -0.1},
    ):
        with pytest.raises(ValidationError):
            rs_val.validate(dict(base_rs, **bad_rs_patch))


def test_v290_models_and_room_manager_injection() -> None:
    s = ServerSettings()
    assert s.maintenanceActive is False
    assert s.maintenanceMessage == DEFAULT_MAINTENANCE_MESSAGE
    assert s.maintenanceStartedAtUnix == 0.0
    assert s.maintenanceExpiresAtUnix == 0.0
    assert s.maintenanceAutoClearOnUpdate is True
    assert s.maintenanceAutoExpireMinutes == 30

    cfg = RemoteConfigPayload(serverVersion="2.9.0")
    assert isinstance(cfg.maintenance, MaintenanceConfigPayload)
    assert cfg.maintenance.active is False

    req = InternalMaintenanceRequest(
        action="start",
        message="Updating now",
        autoClearOnUpdate=False,
        autoExpireMinutes=60,
    )
    assert req.action == "start"

    rm = RoomManager()
    rs_val = _validator("room_state")
    default_state = rm.get_state(0, mark_polled=False)
    assert default_state["maintenanceActive"] is False
    assert default_state["maintenanceMessage"] == ""
    assert default_state["maintenanceStartedAtUnix"] == 0.0
    assert default_state["maintenanceExpiresAtUnix"] == 0.0
    rs_val.validate(default_state)

    active_state = rm.get_state(
        0,
        mark_polled=False,
        maintenance_state={
            "active": True,
            "message": "Planned upgrade",
            "startedAtUnix": 100.0,
            "expiresAtUnix": 1900.0,
        },
    )
    assert active_state["maintenanceActive"] is True
    assert active_state["maintenanceMessage"] == "Planned upgrade"
    assert active_state["maintenanceStartedAtUnix"] == 100.0
    assert active_state["maintenanceExpiresAtUnix"] == 1900.0
    rs_val.validate(active_state)


# ---------------------------------------------------------------------------
# 2. Internal API, Notice Preservation, Cache-Control & Auto-Expire Tests
# ---------------------------------------------------------------------------


def test_v290_internal_maintenance_api_lifecycle_and_auth(tmp_path: Path) -> None:
    app, data_dir = _make_app(
        tmp_path,
        settings=ServerSettings(
            notice="Regular server notice",
            enableWebRemoteRooms=False,
        ),
    )
    cfg_val = _validator("config")
    rs_val = _validator("room_state")

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        headers = {"X-VRVideo-Internal-Token": token}

        # Auth required on all methods
        assert client.get("/api/v1/internal/maintenance").status_code == 403
        assert client.post("/api/v1/internal/maintenance", json={"action": "start"}).status_code == 403
        assert client.put("/api/v1/internal/maintenance", json={"action": "start"}).status_code == 403
        assert client.delete("/api/v1/internal/maintenance").status_code == 403
        assert (
            client.get(
                "/api/v1/internal/maintenance",
                headers={"X-VRVideo-Internal-Token": "wrong"},
            ).status_code
            == 403
        )

        # Inactive baseline config has public cache when rooms disabled & not worldShutdown
        cfg_off = client.get("/api/v1/config.json")
        assert cfg_off.status_code == 200
        assert cfg_off.headers["cache-control"] == "public, max-age=30"
        cfg_off_json = cfg_off.json()
        cfg_val.validate(cfg_off_json)
        assert cfg_off_json["notice"] == "Regular server notice"
        assert cfg_off_json["maintenance"]["active"] is False

        # GET internal baseline
        g0 = client.get("/api/v1/internal/maintenance", headers=headers)
        assert g0.status_code == 200
        g0_json = g0.json()
        assert g0_json["maintenanceActive"] is False
        assert g0_json["maintenanceAutoClearOnUpdate"] is True
        assert g0_json["maintenanceAutoExpireMinutes"] == 30

        # POST start with custom message & 15 min auto-expire
        p_start = client.post(
            "/api/v1/internal/maintenance",
            headers=headers,
            json={
                "action": "start",
                "message": "Maintenance: upgrading yt-dlp (~2 min).",
                "autoClearOnUpdate": True,
                "autoExpireMinutes": 15,
            },
        )
        assert p_start.status_code == 200
        started = p_start.json()
        assert started["ok"] is True
        assert started["maintenanceActive"] is True
        assert started["maintenanceMessage"] == "Maintenance: upgrading yt-dlp (~2 min)."
        assert started["maintenanceStartedAtUnix"] > 0
        assert started["maintenanceExpiresAtUnix"] > started["maintenanceStartedAtUnix"]
        assert started["maintenanceAutoClearOnUpdate"] is True
        assert started["maintenanceAutoExpireMinutes"] == 15

        # Persisted immediately to settings.json without mutating settings.json["notice"]
        disk_settings = json.loads((data_dir / "settings.json").read_text(encoding="utf-8"))
        assert disk_settings["maintenanceActive"] is True
        assert disk_settings["maintenanceMessage"] == "Maintenance: upgrading yt-dlp (~2 min)."
        assert disk_settings["notice"] == "Regular server notice"

        # /api/v1/config.json now serves no-store and effective notice = maintenance message
        cfg_on = client.get("/api/v1/config.json")
        assert cfg_on.status_code == 200
        assert cfg_on.headers["cache-control"] == "no-store"
        cfg_on_json = cfg_on.json()
        cfg_val.validate(cfg_on_json)
        assert cfg_on_json["notice"] == "Maintenance: upgrading yt-dlp (~2 min)."
        assert cfg_on_json["maintenance"]["active"] is True
        assert cfg_on_json["maintenance"]["message"] == "Maintenance: upgrading yt-dlp (~2 min)."

        # /api/v1/health reflects live maintenance
        h_on = client.get("/api/v1/health")
        assert h_on.status_code == 200
        h_json = h_on.json()
        assert h_json["maintenanceActive"] is True
        assert h_json["maintenanceMessage"] == "Maintenance: upgrading yt-dlp (~2 min)."
        assert h_json["maintenanceStartedAtUnix"] == started["maintenanceStartedAtUnix"]
        assert h_json["maintenanceExpiresAtUnix"] == started["maintenanceExpiresAtUnix"]

        # PUT update with blank message -> falls back to English default, keeps active
        p_upd = client.put(
            "/api/v1/internal/maintenance",
            headers=headers,
            json={"action": "update", "message": "   ", "autoExpireMinutes": 0},
        )
        assert p_upd.status_code == 200
        upd = p_upd.json()
        assert upd["maintenanceActive"] is True
        assert upd["maintenanceMessage"] == DEFAULT_MAINTENANCE_MESSAGE
        assert upd["maintenanceExpiresAtUnix"] == 0.0
        assert upd["maintenanceAutoExpireMinutes"] == 0

        # DELETE stops maintenance and restores original notice
        p_del = client.delete("/api/v1/internal/maintenance", headers=headers)
        assert p_del.status_code == 200
        stopped = p_del.json()
        assert stopped["maintenanceActive"] is False
        assert stopped["maintenanceStartedAtUnix"] == 0.0
        assert stopped["maintenanceExpiresAtUnix"] == 0.0

        cfg_after = client.get("/api/v1/config.json")
        assert cfg_after.status_code == 200
        assert cfg_after.headers["cache-control"] == "public, max-age=30"
        assert cfg_after.json()["notice"] == "Regular server notice"
        assert cfg_after.json()["maintenance"]["active"] is False

        # Re-enable rooms and verify room_state.json + POST stop
        app.state.runtime.settings.enableWebRemoteRooms = True
        client.post(
            "/api/v1/internal/maintenance",
            headers=headers,
            json={"action": "start", "message": "Quick restart"},
        )
        rs_on = client.get("/api/v1/rooms/0/state.json?peek=1")
        assert rs_on.status_code == 200
        rs_on_json = rs_on.json()
        rs_val.validate(rs_on_json)
        assert rs_on_json["maintenanceActive"] is True
        assert rs_on_json["maintenanceMessage"] == "Quick restart"

        p_stop = client.post(
            "/api/v1/internal/maintenance",
            headers=headers,
            json={"action": "stop"},
        )
        assert p_stop.status_code == 200
        assert p_stop.json()["maintenanceActive"] is False
        rs_off_json = client.get("/api/v1/rooms/0/state.json?peek=1").json()
        rs_val.validate(rs_off_json)
        assert rs_off_json["maintenanceActive"] is False
        assert rs_off_json["maintenanceMessage"] == ""


def test_v290_profile_config_notice_override_and_cache_control(tmp_path: Path) -> None:
    app, data_dir = _make_app(
        tmp_path,
        settings=ServerSettings(
            notice="Global notice",
            enableWebRemoteRooms=False,
        ),
    )
    cfg_val = _validator("config")

    with TestClient(app) as client:
        runtime = app.state.runtime
        runtime.profile_manager.upsert_profile(
            WorldProfile(slug="club-alpha", name="Club Alpha", notice="")
        )
        runtime.profile_manager.upsert_profile(
            WorldProfile(slug="club-custom", name="Club Custom", notice="Profile event tonight!")
        )

        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        headers = {"X-VRVideo-Internal-Token": token}

        # Inactive profile config -> public cache
        r0 = client.get("/api/v1/profiles/club-alpha/config.json")
        assert r0.status_code == 200
        assert r0.headers["cache-control"] == "public, max-age=30"
        assert r0.json()["notice"] == "Global notice"

        # Start maintenance
        client.post(
            "/api/v1/internal/maintenance",
            headers=headers,
            json={"action": "start", "message": "Scheduled backend update (~3 min)."},
        )

        r_alpha = client.get("/api/v1/profiles/club-alpha/config.json")
        assert r_alpha.status_code == 200
        assert r_alpha.headers["cache-control"] == "no-store"
        alpha_json = r_alpha.json()
        cfg_val.validate(alpha_json)
        assert alpha_json["notice"] == "Scheduled backend update (~3 min)."
        assert alpha_json["maintenance"]["active"] is True

        r_custom = client.get("/api/v1/profiles/club-custom/config.json")
        assert r_custom.status_code == 200
        assert r_custom.headers["cache-control"] == "no-store"
        custom_json = r_custom.json()
        cfg_val.validate(custom_json)
        assert custom_json["notice"] == "Profile event tonight!"
        assert custom_json["maintenance"]["active"] is True


def test_v290_maintenance_auto_expires_and_persists_reset(tmp_path: Path) -> None:
    past = time.time() - 60.0
    app, data_dir = _make_app(
        tmp_path,
        settings=ServerSettings(
            notice="Keep my global notice",
            maintenanceActive=True,
            maintenanceMessage="Temporary maintenance",
            maintenanceStartedAtUnix=past - 600.0,
            maintenanceExpiresAtUnix=past,
            enableWebRemoteRooms=True,
        ),
    )

    with TestClient(app) as client:
        h = client.get("/api/v1/health").json()
        assert h["maintenanceActive"] is False
        assert h["maintenanceMessage"] == ""
        assert h["maintenanceStartedAtUnix"] == 0.0
        assert h["maintenanceExpiresAtUnix"] == 0.0

        cfg = client.get("/api/v1/config.json").json()
        assert cfg["notice"] == "Keep my global notice"
        assert cfg["maintenance"]["active"] is False

        rs = client.get("/api/v1/rooms/0/state.json?peek=1").json()
        assert rs["maintenanceActive"] is False
        assert rs["maintenanceMessage"] == ""

        disk = json.loads((data_dir / "settings.json").read_text(encoding="utf-8"))
        assert disk["maintenanceActive"] is False
        assert disk["maintenanceStartedAtUnix"] == 0.0
        assert disk["maintenanceExpiresAtUnix"] == 0.0
        assert disk["notice"] == "Keep my global notice"


# ---------------------------------------------------------------------------
# 3. Portal HTML, i18n Parity & Node VM Tests
# ---------------------------------------------------------------------------


def test_v290_portal_maintenance_markup_i18n_and_node_check(tmp_path: Path) -> None:
    for sink in FORBIDDEN_XSS_SINKS:
        assert sink not in PORTAL_HTML, f"Forbidden XSS sink found in PORTAL_HTML: {sink}"

    collector = _PortalCollector()
    collector.feed(PORTAL_HTML)
    assert "roomMaintenanceBanner" in collector.ids
    assert "roomMaintenanceMessageText" in collector.ids
    assert "roomMaintenanceReconnectText" in collector.ids

    banner_attrs = collector.attrs_by_id["roomMaintenanceBanner"]
    assert banner_attrs.get("aria-live") == "polite"
    assert "hidden" in banner_attrs.get("class", "").split()

    # Must appear before the room status card / shutdown banner and be distinct
    idx_maint = PORTAL_HTML.index('id="roomMaintenanceBanner"')
    idx_room_col = PORTAL_HTML.index('class="remote-room-col"')
    idx_shutdown = PORTAL_HTML.index('id="roomShutdownBanner"')
    assert idx_room_col < idx_maint < idx_shutdown

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for JS syntax and i18n verification"

    script_src = _extract_portal_script()
    js_file = tmp_path / "portal_v290_syntax.js"
    js_file.write_text(script_src, encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    m = re.search(r"var\s+I18N\s*=\s*(\{.*?\n\s*\});", script_src, re.S)
    assert m is not None
    extract_js = tmp_path / "extract_i18n_v290.js"
    extract_js.write_text(
        f"const I18N = {m.group(1)};\nprocess.stdout.write(JSON.stringify(I18N));\n",
        encoding="utf-8",
    )
    i18n_proc = subprocess.run([node_bin, str(extract_js)], capture_output=True, text=True, encoding="utf-8")
    assert i18n_proc.returncode == 0, i18n_proc.stderr
    i18n = json.loads(i18n_proc.stdout)
    assert set(i18n.keys()) == set(EXPECTED_LOCALES)
    en_keys = set(i18n["en"].keys())
    for lang in EXPECTED_LOCALES:
        assert set(i18n[lang].keys()) == en_keys
        for k in ("roomMaintenanceBadge", "roomMaintenanceTitle"):
            assert i18n[lang][k].strip() != ""


def test_v290_portal_maintenance_banner_and_reconnect_node_vm(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for Node VM execution"

    script_src = _extract_portal_script()
    js_file = tmp_path / "portal_v290_runtime.js"
    js_file.write_text(script_src, encoding="utf-8")

    collector = _PortalCollector()
    collector.feed(PORTAL_HTML)
    desc_file = tmp_path / "v290_dom_descriptors.json"
    desc_file.write_text(json.dumps(collector.i18n_elements), encoding="utf-8")

    harness = r"""
const fs = require("fs");
const vm = require("vm");

const scriptSrc = fs.readFileSync(process.argv[2], "utf8");
const i18nDescriptors = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));

function assertEq(actual, expected, label) {
  if (actual !== expected) {
    console.error("FAIL [" + label + "]: expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual));
    process.exit(1);
  }
}

function assertTrue(cond, label) {
  if (!cond) {
    console.error("FAIL [" + label + "]: expected truthy");
    process.exit(2);
  }
}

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

function makeEl(id, tag, hidden) {
  const listeners = {};
  const el = {
    id: id || "",
    tagName: (tag || "div").toUpperCase(),
    value: "",
    textContent: "",
    placeholder: "",
    title: "",
    src: "",
    disabled: false,
    checked: false,
    style: {},
    className: "",
    classList: makeClassList(hidden ? ["hidden"] : []),
    children: [],
    parentNode: null,
    attrs: {},
    firstChild: null,
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      child.parentNode = null;
      this.firstChild = this.children[0] || null;
      return child;
    },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    querySelectorAll() { return []; },
  };
  return el;
}

const elements = new Map();
const allDomNodes = [];
const hiddenDefaults = new Set([
  "roomMaintenanceBanner", "roomMaintenanceReconnectText",
  "roomShutdownBanner", "roomShutdownBadge", "roomPanicBadge",
  "roomsDisabledNotice", "searchDisabledNotice", "roomBadge", "roomBoundBanner"
]);

function getEl(id) {
  if (!elements.has(id)) {
    const node = makeEl(id, "div", hiddenDefaults.has(id));
    elements.set(id, node);
    allDomNodes.push(node);
  }
  return elements.get(id);
}

for (const desc of i18nDescriptors) {
  const node = desc.id ? getEl(desc.id) : makeEl("", desc.tag, false);
  if (!desc.id) allDomNodes.push(node);
  for (const [ak, av] of Object.entries(desc.attrs)) {
    node.setAttribute(ak, av);
  }
}

let healthResponse = {
  status: 200,
  ok: true,
  body: {
    serverVersion: "2.9.0",
    enablePublicSearch: true,
    enableWebRemoteRooms: true,
    maintenanceActive: false,
    maintenanceMessage: "",
    maintenanceStartedAtUnix: 0,
    maintenanceExpiresAtUnix: 0,
  },
};

let stateMode = "ok"; // "ok" | "502" | "503" | "network"
let statePayload = {
  protocolVersion: 1,
  room: 0,
  revision: 3,
  pinProtected: false,
  hostOnlyControl: false,
  roomShutdown: false,
  roomShutdownReason: "",
  maintenanceActive: false,
  maintenanceMessage: "",
  maintenanceStartedAtUnix: 0,
  maintenanceExpiresAtUnix: 0,
  items: [{ slot: 0, seq: 1, title: "Active Song", mediaType: "audio", url: "https://example.com/1.mp3" }],
};

const fakeFetch = (url) => {
  if (url.includes("/api/v1/health")) {
    return Promise.resolve({
      status: healthResponse.status,
      ok: healthResponse.ok,
      json: () => Promise.resolve(healthResponse.body),
    });
  }
  if (url.includes("/state.json")) {
    if (stateMode === "network") {
      return Promise.reject(new Error("ECONNREFUSED"));
    }
    if (stateMode === "502" || stateMode === "503") {
      const code = Number(stateMode);
      return Promise.resolve({
        status: code,
        ok: false,
        text: () => Promise.resolve("Bad Gateway"),
      });
    }
    return Promise.resolve({
      status: 200,
      ok: true,
      text: () => Promise.resolve(JSON.stringify(statePayload)),
    });
  }
  return Promise.resolve({ status: 200, ok: true, json: () => Promise.resolve({}), text: () => Promise.resolve("{}") });
};

let fakeNowMs = 1700000000000;
const FakeDate = class extends Date {
  static now() { return fakeNowMs; }
};
const intervalHandlers = [];

const documentObj = {
  documentElement: { lang: "en" },
  title: "",
  hidden: false,
  activeElement: null,
  getElementById: getEl,
  createElement: (tag) => makeEl("", tag, false),
  createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
  addEventListener() {},
  querySelectorAll(selector) {
    const m = /^\[([a-zA-Z0-9_-]+)\]$/.exec(selector);
    if (!m) return [];
    const attrName = m[1];
    return allDomNodes.filter((n) => n.getAttribute(attrName) !== null);
  },
};

const ctx = {
  console,
  Date: FakeDate,
  setTimeout,
  clearTimeout,
  setInterval: (fn, ms) => { intervalHandlers.push({ fn, ms }); return intervalHandlers.length; },
  clearInterval: () => {},
  URLSearchParams,
  fetch: fakeFetch,
  navigator: { language: "en-US", languages: ["en-US"] },
  document: documentObj,
  window: {
    location: { pathname: "/r/1", search: "" },
    localStorage: { getItem: () => null, setItem: () => {} },
    addEventListener() {},
  },
};
ctx.window.document = documentObj;
vm.createContext(ctx);
vm.runInContext(scriptSrc, ctx);

async function tick(ms = 25) {
  await new Promise((r) => setTimeout(r, ms));
}

async function main() {
  await tick();

  const banner = getEl("roomMaintenanceBanner");
  const msgEl = getEl("roomMaintenanceMessageText");
  const recEl = getEl("roomMaintenanceReconnectText");
  const queueEl = getEl("roomQueueItems");

  // 1. Initially hidden when maintenanceActive is false; queue rendered
  assertTrue(banner.classList.contains("hidden"), "maintenance banner hidden initially");
  assertTrue(recEl.classList.contains("hidden"), "reconnect line hidden initially");
  assertEq(queueEl.children.length, 1, "initial queue has 1 item");

  // 2. Maintenance starts via silent 5s poll (fingerprint must detect maintenanceActive/Message!)
  fakeNowMs += 5000;
  statePayload = Object.assign({}, statePayload, {
    maintenanceActive: true,
    maintenanceMessage: "Scheduled update in progress (~3 min).",
    maintenanceStartedAtUnix: 1700000005,
    maintenanceExpiresAtUnix: 1700001805,
  });
  intervalHandlers[0].fn();
  await tick();
  assertTrue(!banner.classList.contains("hidden"), "banner visible on silent state poll");
  assertEq(msgEl.textContent, "Scheduled update in progress (~3 min).", "message updated");
  assertTrue(recEl.classList.contains("hidden"), "reconnect hidden while poll succeeds");
  assertEq(getEl("directSendRoomBtn").disabled, false, "controls remain non-blocking during maintenance");

  // 3. Transient 502 while maintenanceActive was true -> shows English reconnecting status, preserves queue
  fakeNowMs += 5000;
  stateMode = "502";
  intervalHandlers[0].fn();
  await tick();
  assertTrue(!banner.classList.contains("hidden"), "banner stays visible on 502");
  assertTrue(!recEl.classList.contains("hidden"), "reconnect text visible on 502");
  assertTrue(recEl.textContent.toLowerCase().includes("reconnect"), "reconnect text in English");
  assertEq(queueEl.children.length, 1, "queue preserved on 502");

  // 4. Transient 503 & network error preserve queue & keep reconnecting
  fakeNowMs += 5000;
  stateMode = "503";
  intervalHandlers[0].fn();
  await tick();
  assertTrue(!recEl.classList.contains("hidden"), "reconnect text visible on 503");
  assertEq(queueEl.children.length, 1, "queue preserved on 503");

  fakeNowMs += 5000;
  stateMode = "network";
  intervalHandlers[0].fn();
  await tick();
  assertTrue(!recEl.classList.contains("hidden"), "reconnect text visible on network error");
  assertEq(queueEl.children.length, 1, "queue preserved on network error");

  // 5. Normal response resumes with maintenance still active -> reconnect auto-dismisses, message stays
  fakeNowMs += 5000;
  stateMode = "ok";
  intervalHandlers[0].fn();
  await tick();
  assertTrue(!banner.classList.contains("hidden"), "banner remains visible while maintenanceActive is true");
  assertTrue(recEl.classList.contains("hidden"), "reconnect auto-dismissed on healthy response");

  // 6. Maintenance ends (e.g. autoClearOnUpdate after restart) -> banner hides automatically
  fakeNowMs += 5000;
  statePayload = Object.assign({}, statePayload, {
    maintenanceActive: false,
    maintenanceMessage: "",
    maintenanceStartedAtUnix: 0,
    maintenanceExpiresAtUnix: 0,
  });
  intervalHandlers[0].fn();
  await tick();
  assertTrue(banner.classList.contains("hidden"), "banner auto-hidden when maintenance ends");
  assertEq(queueEl.children.length, 1, "queue still intact");

  // 7. loadHealth() can also trigger maintenance banner on startup (separate VM run)
  const elements2 = new Map();
  const allDomNodes2 = [];
  function getEl2(id) {
    if (!elements2.has(id)) {
      const node = makeEl(id, "div", hiddenDefaults.has(id));
      elements2.set(id, node);
      allDomNodes2.push(node);
    }
    return elements2.get(id);
  }
  for (const desc of i18nDescriptors) {
    const node = desc.id ? getEl2(desc.id) : makeEl("", desc.tag, false);
    if (!desc.id) allDomNodes2.push(node);
    for (const [ak, av] of Object.entries(desc.attrs)) node.setAttribute(ak, av);
  }
  const doc2 = {
    documentElement: { lang: "en" },
    title: "",
    hidden: false,
    activeElement: null,
    getElementById: getEl2,
    createElement: (tag) => makeEl("", tag, false),
    createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
    addEventListener() {},
    querySelectorAll(selector) {
      const m = /^\[([a-zA-Z0-9_-]+)\]$/.exec(selector);
      if (!m) return [];
      const attrName = m[1];
      return allDomNodes2.filter((n) => n.getAttribute(attrName) !== null);
    },
  };
  const ctx2 = {
    console,
    Date: FakeDate,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    URLSearchParams,
    fetch: (url) => {
      if (url.includes("/api/v1/health")) {
        return Promise.resolve({
          status: 200,
          ok: true,
          json: () => Promise.resolve({
            serverVersion: "2.9.0",
            enablePublicSearch: true,
            enableWebRemoteRooms: true,
            maintenanceActive: true,
            maintenanceMessage: "Health endpoint maintenance notice",
            maintenanceStartedAtUnix: 1700000010,
            maintenanceExpiresAtUnix: 1700001810,
          }),
        });
      }
      return Promise.resolve({ status: 503, ok: false, json: () => Promise.resolve({}), text: () => Promise.resolve("") });
    },
    navigator: { language: "en-US", languages: ["en-US"] },
    document: doc2,
    window: {
      location: { pathname: "/r/1", search: "" },
      localStorage: { getItem: () => null, setItem: () => {} },
      addEventListener() {},
    },
  };
  ctx2.window.document = doc2;
  vm.createContext(ctx2);
  vm.runInContext(scriptSrc, ctx2);
  await tick();
  assertTrue(!getEl2("roomMaintenanceBanner").classList.contains("hidden"), "banner shown via loadHealth()");
  assertEq(getEl2("roomMaintenanceMessageText").textContent, "Health endpoint maintenance notice", "health message displayed");

  console.log("ALL_V290_PORTAL_MAINTENANCE_VM_TESTS_PASSED");
}

main().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "run_v290_vm.js"
    harness_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), str(desc_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Node VM test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "ALL_V290_PORTAL_MAINTENANCE_VM_TESTS_PASSED" in proc.stdout
