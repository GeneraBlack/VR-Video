from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.main import create_app
from app.models import ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver
from app.rooms import RoomManager
from app.store import StateStore
from app.updater import YtdlpUpdater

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


def test_server_version_bumped_to_1_7_1(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.16.0"
    assert PROTOCOL_VERSION == 1

    app = _build_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["serverVersion"] == "2.16.0"
        assert health.json()["protocolVersion"] == 1

        cfg = client.get("/api/v1/config.json")
        assert cfg.status_code == 200
        cfg_json = cfg.json()
        _validator("config").validate(cfg_json)
        assert cfg_json["serverVersion"] == "2.16.0"


def test_room_manager_play_now_default_and_explicit_flags() -> None:
    mgr = RoomManager()
    validator = _validator("room_state")

    t_default = mgr.enqueue(
        1,
        source_url="https://www.youtube.com/watch?v=default0001",
        title="Default Queue Track",
    )
    t_now = mgr.enqueue(
        1,
        source_url="https://www.youtube.com/watch?v=playnow0002",
        title="Immediate Play Track",
        play_now=True,
    )
    t_false = mgr.enqueue(
        1,
        source_url="https://www.twitch.tv/monstercat",
        title="Queued Live Stream",
        media_type="live",
        preferred_backend="avpro",
        play_now=False,
    )

    assert t_default.play_now is False
    assert t_now.play_now is True
    assert t_false.play_now is False

    state = mgr.get_state(1)
    validator.validate(state)
    items = state["items"]
    assert len(items) == 3
    assert [it["playNow"] for it in items] == [False, True, False]
    assert [it["title"] for it in items] == [
        "Default Queue Track",
        "Immediate Play Track",
        "Queued Live Stream",
    ]


def test_room_enqueue_api_play_now_true_false_and_omitted_default(tmp_path: Path) -> None:
    app = _build_app(tmp_path)
    validator = _validator("room_state")

    with TestClient(app) as client:
        # 1. Omitted playNow -> defaults to False (Protocol v1 backwards compatibility)
        r_default = client.post(
            "/api/v1/rooms/2/enqueue",
            json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "title": "Backwards Compat Item",
                "mediaType": "video",
            },
        )
        assert r_default.status_code == 201
        body_default = r_default.json()
        assert body_default["ok"] is True
        assert body_default["item"]["playNow"] is False

        # 2. Explicit playNow: true (Twitch live auto-detect also preserved)
        r_play_now = client.post(
            "/api/v1/rooms/2/enqueue",
            json={
                "url": "https://www.twitch.tv/lofi_stream",
                "title": "Twitch Instant Play",
                "mediaType": "auto",
                "preferredBackend": "auto",
                "playNow": True,
            },
        )
        assert r_play_now.status_code == 201
        body_now = r_play_now.json()
        assert body_now["ok"] is True
        assert body_now["item"]["playNow"] is True
        assert body_now["item"]["mediaType"] == "live"
        assert body_now["item"]["preferredBackend"] == "avpro"

        # 3. Explicit playNow: false
        r_queue = client.post(
            "/api/v1/rooms/2/enqueue",
            json={
                "url": "https://cdn.example.com/chill.mp3",
                "title": "Explicit Queue Track",
                "mediaType": "audio",
                "playNow": False,
            },
        )
        assert r_queue.status_code == 201
        body_queue = r_queue.json()
        assert body_queue["ok"] is True
        assert body_queue["item"]["playNow"] is False

        # Verify state.json exposes exact playNow flags and conforms to room_state.schema.json
        st = client.get("/api/v1/rooms/2/state.json")
        assert st.status_code == 200
        state_json = st.json()
        validator.validate(state_json)
        assert state_json["protocolVersion"] == 1
        assert state_json["room"] == 2
        assert state_json["revision"] == 3
        items = state_json["items"]
        assert len(items) == 3
        assert items[0]["title"] == "Backwards Compat Item"
        assert items[0]["playNow"] is False
        assert items[1]["title"] == "Twitch Instant Play"
        assert items[1]["playNow"] is True
        assert items[2]["title"] == "Explicit Queue Track"
        assert items[2]["playNow"] is False


def test_portal_html_v163_play_now_ux_banner_and_strict_xss_safety(tmp_path: Path) -> None:
    # Strict XSS-safety guarantees (DOM APIs only)
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in PORTAL_HTML

    # Universal PC/Quest/iOS + YouTube/Twitch info banner at top of Tab 1
    assert 'id="universalInfoBanner"' in PORTAL_HTML
    assert "PC, Quest &amp; iOS" in PORTAL_HTML
    assert "YouTube VOD/Live &amp; Twitch Livestreams" in PORTAL_HTML
    assert "yt-dlp" in PORTAL_HTML

    # 1-click "Play Now" / "Sofort abspielen" & "+ Queue" / "+ Warteschlange" on direct bar & search cards
    assert "Play Now" in PORTAL_HTML
    assert "Play Now in Room 01" in PORTAL_HTML
    assert "Sofort abspielen" in PORTAL_HTML
    assert "Sofort in {room} abspielen" in PORTAL_HTML
    assert "+ Queue" in PORTAL_HTML
    assert "+ Warteschlange" in PORTAL_HTML
    assert "+ Global Catalog" in PORTAL_HTML
    assert "+ Globaler Katalog" in PORTAL_HTML
    assert 'id="directPlayNowBtn"' in PORTAL_HTML
    assert 'id="directSendRoomBtn"' in PORTAL_HTML
    assert "play-now-room" in PORTAL_HTML
    assert "send-room" in PORTAL_HTML
    assert "playNow" in PORTAL_HTML
    assert "Startet sofort in " in PORTAL_HTML
    assert "Zur Warteschlange in " in PORTAL_HTML

    # Verify served cleanly via / and /remote/0 with CSP and security headers
    app = _build_app(tmp_path)
    with TestClient(app) as client:
        for path in ("/", "/remote/0"):
            resp = client.get(path)
            assert resp.status_code == 200
            assert "Sofort abspielen" in resp.text
            assert "playNow" in resp.text
            assert "innerHTML" not in resp.text
            assert resp.headers["x-content-type-options"] == "nosniff"
            assert resp.headers["x-frame-options"] == "DENY"

    # If Node.js is available, syntax-check the embedded <script> block
    node_bin = shutil.which("node")
    if node_bin:
        m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
        assert m is not None
        js_file = tmp_path / "portal_check.js"
        js_file.write_text(m.group(1), encoding="utf-8")
        proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
        assert proc.returncode == 0, f"node --check failed: {proc.stderr}"
