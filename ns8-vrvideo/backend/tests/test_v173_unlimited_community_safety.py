"""Tests for v1.7.3 Unlimited Community Catalog with Multi-Layer Safety Limiters."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import (
    COMMUNITY_DEFAULT_IN_WORLD_SLOTS,
    COMMUNITY_HARD_STORAGE_CAP,
    COMMUNITY_MAX_IN_WORLD_SLOTS,
    SERVER_VERSION,
)
from app.community import build_community_playlist_source, effective_in_world_community_slots
from app.main import create_app
from app.models import CommunitySubmission, PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
IMAGEROOT = Path(__file__).resolve().parents[2] / "imageroot"
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"


def _catalog_validator() -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / "catalog.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_app(
    tmp_path: Path,
    settings: ServerSettings,
    *,
    playlists: list[PlaylistSourceConfig] | None = None,
    entries: list[CommunitySubmission] | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(settings)
    if playlists:
        store.save_playlist_sources(playlists)
    if entries:
        store.save_community_entries(entries)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )


def test_v173_defaults_are_unlimited_with_safety_limiters() -> None:
    assert SERVER_VERSION == "2.13.3"
    defaults = ServerSettings()
    assert defaults.communityMaxEntries == 0
    assert defaults.communityBurstLimitPerMinute == 5
    assert defaults.communityRateLimitPerHour == 10
    assert defaults.communityGlobalRateLimitPerHour == 120
    assert effective_in_world_community_slots(0) == COMMUNITY_DEFAULT_IN_WORLD_SLOTS == 100
    assert effective_in_world_community_slots(50) == 50
    assert effective_in_world_community_slots(500) == COMMUNITY_MAX_IN_WORLD_SLOTS == 200
    assert COMMUNITY_HARD_STORAGE_CAP == 50_000


def test_unlimited_community_preserves_over_250_entries_while_protecting_in_world_slots(tmp_path: Path) -> None:
    admin_pl = PlaylistSourceConfig(
        id="featured",
        title="Featured Admin Playlist",
        kind="playlist",
        entries=[
            PlaylistEntrySource(
                url=f"https://cdn.example.com/admin-{i}.mp4",
                title=f"Admin Video {i}",
                mediaType="video",
            )
            for i in range(25)
        ],
    )
    seeded = [
        CommunitySubmission(
            id=f"c{i:04d}",
            url=f"https://cdn.example.com/community-{i}.mp3",
            title=f"Archive Track {i:03d}" + (" RareGem" if i == 195 else ""),
            artist=f"Artist {i}",
            mediaType="audio",
            submittedBy="Tester",
        )
        for i in range(260)
    ]

    app = _make_app(
        tmp_path,
        ServerSettings(communityEnabled=True, communityMaxEntries=0),
        playlists=[admin_pl],
        entries=seeded,
    )
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.13.3"
        assert health["communityCount"] == 260
        assert health["communityMaxEntries"] == 0
        assert health["communityUnlimited"] is True

        # Admin playlist (25) + newest 100 community items = 125 slots total (well under 256!)
        cat = client.get("/api/v1/catalog.json").json()
        _catalog_validator().validate(cat)
        by_id = {p["id"]: p for p in cat["playlists"]}
        assert len(by_id["featured"]["items"]) == 25
        assert len(by_id["community"]["items"]) == COMMUNITY_DEFAULT_IN_WORLD_SLOTS
        assert by_id["community"]["items"][0]["title"] == "Archive Track 000"
        assert by_id["community"]["items"][-1]["title"] == "Archive Track 099"

        # Full archive returned on /api/v1/community, plus server-side ?q & ?offset & ?limit
        listing = client.get("/api/v1/community").json()
        assert listing["unlimited"] is True
        assert listing["maxEntries"] == 0
        assert listing["totalCount"] == 260
        assert listing["count"] == 260
        assert listing["inWorldSlotLimit"] == 100
        assert listing["burstLimitPerMinute"] == 5
        assert listing["rateLimitPerHour"] == 10
        assert listing["globalRateLimitPerHour"] == 120
        assert listing["items"][0]["slot"] >= 0
        assert listing["items"][195]["slot"] == -1  # outside Tab 1 100-slot window, still archived!

        paged = client.get("/api/v1/community?offset=190&limit=10").json()
        assert paged["totalCount"] == 260
        assert paged["filteredCount"] == 260
        assert paged["count"] == 10
        assert paged["items"][5]["title"] == "Archive Track 195 RareGem"

        filtered = client.get("/api/v1/community?q=RareGem").json()
        assert filtered["totalCount"] == 260
        assert filtered["filteredCount"] == 1
        assert filtered["count"] == 1
        assert filtered["items"][0]["id"] == "c0195"

        # Older entry #195 (outside VRChat Tab 1 slots) IS searchable in Live Search AND playable in Room 12 via /dyn/!
        search_res = client.get("/api/v1/search?q=RareGem&source=catalog").json()
        assert search_res["count"] == 1
        hit = search_res["results"][0]
        assert hit["source"] == "catalog"
        assert hit["sourceId"] == "community"
        assert hit["url"] == "https://cdn.example.com/community-195.mp3"
        assert hit["mediaType"] == "audio"

        enq = client.post(
            "/api/v1/rooms/12/enqueue",
            json={
                "url": hit["url"],
                "title": hit["title"],
                "mediaType": hit["mediaType"],
                "playNow": True,
            },
        )
        assert enq.status_code == 201
        dyn_slot = enq.json()["dynSlot"]
        redir = client.get(f"/api/v1/dyn/android/{dyn_slot}", follow_redirects=False)
        assert redir.status_code == 302
        assert redir.headers["location"] == "https://cdn.example.com/community-195.mp3"
        assert redir.headers["x-vrvideo-media-type"] == "audio"


def test_multi_layer_safety_limiters_burst_ip_hourly_global_and_storage_ceiling(tmp_path: Path) -> None:
    # 1. Per-IP burst limiter (2/min) blocks burst without burning global slots for other IPs
    settings = ServerSettings(
        communityEnabled=True,
        communityMaxEntries=0,
        communityBurstLimitPerMinute=2,
        communityRateLimitPerHour=20,
        communityGlobalRateLimitPerHour=10,
    )
    app = _make_app(tmp_path / "burst", settings)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        for i in range(2):
            r = client.post(
                "/api/v1/community/submit",
                json={"url": f"https://cdn.example.com/a-{i}.mp3", "title": f"A {i}"},
                headers={"x-forwarded-for": "198.51.100.10"},
            )
            assert r.status_code == 201

        # 3rd submission in same minute from same IP trips burst limiter
        r_burst = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/a-2.mp3", "title": "A 2"},
            headers={"x-forwarded-for": "198.51.100.10"},
        )
        assert r_burst.status_code == 429
        assert r_burst.json()["error"]["code"] == "RATE_LIMITED"
        assert "per minute" in r_burst.json()["error"]["message"]

        # Another IP can still submit cleanly until global hourly cap (10) is reached
        # 2 already recorded globally; submit 8 more across distinct IPs (2 each = 4 IPs)
        for ip_idx in range(4):
            for j in range(2):
                r = client.post(
                    "/api/v1/community/submit",
                    json={"url": f"https://cdn.example.com/ip{ip_idx}-{j}.mp3"},
                    headers={"x-forwarded-for": f"198.51.100.{20 + ip_idx}"},
                )
                assert r.status_code == 201

        # 11th global submission from a brand-new IP must trip the global hourly flood limiter!
        r_global = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/flood-blocked.mp3"},
            headers={"x-forwarded-for": "198.51.100.99"},
        )
        assert r_global.status_code == 429
        assert r_global.json()["error"]["code"] == "RATE_LIMITED"
        assert "Global server submission limit" in r_global.json()["error"]["message"]

    # 2. Hard storage safety ceiling blocks new entries (HTTP 507) while still allowing dedup-bump of existing URLs
    app_cap = _make_app(
        tmp_path / "cap",
        ServerSettings(
            communityEnabled=True,
            communityMaxEntries=0,
            communityBurstLimitPerMinute=20,
            communityRateLimitPerHour=20,
            communityGlobalRateLimitPerHour=20,
        ),
    )
    app_cap.state.runtime.community_hard_storage_cap = 3
    with TestClient(app_cap) as client:
        for i in range(3):
            ok = client.post(
                "/api/v1/community/submit",
                json={"url": f"https://cdn.example.com/cap-{i}.mp3", "title": f"Cap {i}"},
            )
            assert ok.status_code == 201

        # Brand new URL at ceiling -> 507 safety ceiling
        overflow = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/cap-overflow.mp3", "title": "Overflow"},
        )
        assert overflow.status_code == 507
        assert overflow.json()["error"]["code"] == "RATE_LIMITED"
        assert "safety storage ceiling" in overflow.json()["error"]["message"]

        # Duplicate bump of existing URL is still permitted because storage size does not increase
        dedup_bump = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/cap-0.mp3", "title": "Cap 0 Bumped"},
        )
        assert dedup_bump.status_code == 201
        assert dedup_bump.json()["alreadyExisted"] is True
        listing = client.get("/api/v1/community").json()
        assert listing["totalCount"] == 3
        assert listing["items"][0]["title"] == "Cap 0 Bumped"


def test_build_community_playlist_source_unlimited_caps_in_world_playlist() -> None:
    entries = [
        CommunitySubmission(
            id=f"id{i:04d}",
            url=f"https://cdn.example.com/v{i}.mp4",
            title=f"Video {i}",
            mediaType="video",
        )
        for i in range(180)
    ]
    pl = build_community_playlist_source(entries, "Community (Global)", max_items=0)
    assert pl is not None
    assert pl.maxItems == COMMUNITY_DEFAULT_IN_WORLD_SLOTS
    assert len(pl.entries) == COMMUNITY_DEFAULT_IN_WORLD_SLOTS


def test_ns8_actions_persist_zero_unlimited_and_safety_limits_and_cap_get_config_preview(tmp_path: Path) -> None:
    from test_ns8_actions_e2e import AGENT_SHIM_CODE, _run_action

    tmp_home = tmp_path / "home"
    shim_dir = tmp_path / "shim"
    agent_pkg = shim_dir / "agent"
    agent_pkg.mkdir(parents=True)
    (agent_pkg / "__init__.py").write_text(AGENT_SHIM_CODE, encoding="utf-8")
    (agent_pkg / "tasks.py").write_text("from . import tasks as _t\nrun = _t.run\n", encoding="utf-8")

    # Validate against validate-input.json
    schema = json.loads(
        (IMAGEROOT / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8")
    )
    payload = {
        "host": "community.example.com",
        "lets_encrypt": True,
        "http2https": True,
        "communityEnabled": True,
        "communityPlaylistTitle": "Open Archive",
        "communityMaxEntries": 0,
        "communityBurstLimitPerMinute": 4,
        "communityRateLimitPerHour": 15,
        "communityGlobalRateLimitPerHour": 180,
    }
    Draft202012Validator(schema).validate(payload)

    assert _run_action(tmp_home, shim_dir, "create-module/20initialize").returncode == 0

    # Seed 310 community entries on disk after module creation (as submitted over time)
    data_dir = tmp_home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "community.json").write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "id": f"e{i:04d}",
                        "url": f"https://cdn.example.com/{i}.mp3",
                        "title": f"Song {i}",
                        "mediaType": "audio",
                    }
                    for i in range(310)
                ]
            }
        ),
        encoding="utf-8",
    )

    cfg_res = _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=payload)
    assert cfg_res.returncode == 0, cfg_res.stderr

    read_res = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_res.returncode == 0, read_res.stderr
    cfg = json.loads(read_res.stdout)
    assert cfg["communityMaxEntries"] == 0
    assert cfg["communityBurstLimitPerMinute"] == 4
    assert cfg["communityRateLimitPerHour"] == 15
    assert cfg["communityGlobalRateLimitPerHour"] == 180
    assert cfg["communityTotalEntries"] == 310
    assert len(cfg["communityEntries"]) == 250


def test_portal_unlimited_badge_safety_hint_and_load_more_pagination_in_node_vm(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for portal pagination & unlimited badge verification"

    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    js_file = tmp_path / "portal_v173.js"
    js_file.write_text(m.group(1), encoding="utf-8")

    harness = r"""
const fs = require("fs");
const vm = require("vm");
const scriptSrc = fs.readFileSync(process.argv[2], "utf8");

function assertEq(a, b, msg) {
  if (a !== b) {
    console.error("FAIL [" + msg + "]: expected " + JSON.stringify(b) + ", got " + JSON.stringify(a));
    process.exit(1);
  }
}

function makeClassList() {
  const s = new Set();
  return {
    add: (c) => s.add(c),
    remove: (c) => s.delete(c),
    toggle: (c, f) => { if (f === undefined) { s.has(c) ? s.delete(c) : s.add(c); } else if (f) s.add(c); else s.delete(c); },
    contains: (c) => s.has(c),
  };
}

function makeEl(id, tag) {
  const listeners = {};
  return {
    id: id || "",
    tagName: (tag || "div").toUpperCase(),
    value: "",
    textContent: "",
    className: "",
    classList: makeClassList(),
    children: [],
    attrs: {},
    firstChild: null,
    appendChild(c) { this.children.push(c); this.firstChild = this.children[0] || null; return c; },
    removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); this.firstChild = this.children[0] || null; return c; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    addEventListener(e, fn) { (listeners[e] = listeners[e] || []).push(fn); },
    dispatch(e, obj) { for (const fn of (listeners[e] || [])) fn(obj || { target: this, preventDefault() {} }); },
    querySelectorAll() { return []; },
  };
}

const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) elements.set(id, makeEl(id, "div"));
  return elements.get(id);
}

const mockItems = Array.from({ length: 120 }, (_, i) => ({
  id: "m" + i,
  slot: i < 100 ? i : -1,
  title: "Track #" + i,
  artist: "Artist",
  mediaType: "audio",
  submittedBy: "User",
  submittedAt: "2026-04-01T12:00:00Z",
  url: "https://cdn.example.com/" + i + ".mp3",
}));

const sandbox = {
  URL,
  URLSearchParams,
  console,
  setTimeout: () => 0,
  clearTimeout: () => {},
  navigator: { language: "de-DE" },
  window: { location: { pathname: "/", search: "", origin: "https://relay.example.com" } },
  document: {
    documentElement: { lang: "en" },
    title: "",
    getElementById: getEl,
    createElement: (tag) => makeEl("", tag),
    createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
    querySelectorAll: () => [],
  },
  fetch(url) {
    if (url.includes("/api/v1/community")) {
      return Promise.resolve({
        status: 200,
        json: () => Promise.resolve({
          enabled: true,
          passcodeRequired: false,
          playlistTitle: "Community (Global)",
          maxEntries: 0,
          unlimited: true,
          inWorldSlotLimit: 100,
          burstLimitPerMinute: 5,
          rateLimitPerHour: 10,
          globalRateLimitPerHour: 120,
          totalCount: 120,
          count: 120,
          items: mockItems,
        }),
      });
    }
    if (url.includes("/api/v1/health")) {
      return Promise.resolve({
        status: 200,
        json: () => Promise.resolve({ serverVersion: "1.8.0", ytdlpVersion: "2026.04.01", assignedSlots: 100, serverListSlots: 0 }),
      });
    }
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ protocolVersion: 1, room: 0, revision: 1, pinProtected: false, items: [] })),
    });
  },
};

vm.runInNewContext(scriptSrc, sandbox);

setTimeout(() => {
  assertEq(getEl("countSpan").textContent, "120", "countSpan shows 120");
  assertEq(getEl("maxSpan").textContent, "\u221e", "maxSpan shows infinity when unlimited");
  if (!getEl("catalogSafetyInfo").textContent.includes("5/Min.") || !getEl("catalogSafetyInfo").textContent.includes("120/Std.")) {
    console.error("FAIL: unexpected catalogSafetyInfo:", getEl("catalogSafetyInfo").textContent);
    process.exit(2);
  }
  // First page: 50 items + 1 load-more wrapper = 51 children
  const box = getEl("itemsContainer");
  assertEq(box.children.length, 51, "first page renders 50 items + load more");
  const loadMore1 = box.children[50].children[0];
  assertEq(loadMore1.textContent, "Mehr anzeigen (70 weitere)", "load more 1 text");
  loadMore1.dispatch("click");

  // Second page: 100 items + 1 load-more wrapper = 101 children
  assertEq(box.children.length, 101, "second page renders 100 items + load more");
  const loadMore2 = box.children[100].children[0];
  assertEq(loadMore2.textContent, "Mehr anzeigen (20 weitere)", "load more 2 text");
  loadMore2.dispatch("click");

  // Third page: all 120 items, no load-more wrapper
  assertEq(box.children.length, 120, "third page renders all 120 items without load more");
  console.log("OK");
}, 30);
"""
    runner = tmp_path / "run_v173_vm.js"
    runner.write_text(harness, encoding="utf-8")
    proc = subprocess.run([node_bin, str(runner), str(js_file)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, f"Portal v1.7.3 VM test failed: {proc.stderr}\n{proc.stdout}"
    assert "OK" in proc.stdout
