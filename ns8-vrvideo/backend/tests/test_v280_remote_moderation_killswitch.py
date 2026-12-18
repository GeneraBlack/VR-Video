"""v2.9.0 tests: Remote Moderation (Option C), Dual-FNV-1a-32 Parity, Admin Kill-Switch & NS8 Actions."""
from __future__ import annotations

import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, ValidationError

from app.main import create_app
from app.models import ServerSettings
from app.moderation_store import (
    DiskModerationStore,
    compute_moderation_identity_hash,
    resolve_effective_moderation,
)
from app.profiles import WorldProfile
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import RoomError, RoomManager, RoomPinError, compute_room_pin_tag
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
NS8_ROOT = REPO_ROOT / "ns8-vrvideo"
IMAGEROOT = NS8_ROOT / "imageroot"
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"
DOCS_DIR = REPO_ROOT / "docs"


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


def _run_action_script(
    tmp_home: Path,
    rel_path: str,
    *,
    stdin_data: dict[str, Any] | None = None,
    tcp_port: int = 0,
) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["HOME"] = str(tmp_home)
    env["USERPROFILE"] = str(tmp_home)
    env["PYTHONPATH"] = str(IMAGEROOT / "pypkg")
    if tcp_port > 0:
        env["TCP_PORT"] = str(tcp_port)
    else:
        env.pop("TCP_PORT", None)
    script = IMAGEROOT / "actions" / rel_path
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(stdin_data) if stdin_data is not None else "",
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


class _TestClientBridgeServer:
    """Expose a FastAPI TestClient over a real localhost HTTP port for subprocess action tests."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self._server: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    def __enter__(self) -> _TestClientBridgeServer:
        client = self.client

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _forward(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or "0")
                body = self.rfile.read(length) if length > 0 else b""
                headers = {
                    k: v
                    for k, v in self.headers.items()
                    if k.lower() not in ("host", "content-length", "connection")
                }
                resp = client.request(method, self.path, content=body, headers=headers)
                self.send_response(resp.status_code)
                for hk, hv in resp.headers.items():
                    if hk.lower() in ("transfer-encoding", "content-length", "connection"):
                        continue
                    self.send_header(hk, hv)
                self.send_header("Content-Length", str(len(resp.content)))
                self.end_headers()
                self.wfile.write(resp.content)

            def do_GET(self) -> None:
                self._forward("GET")

            def do_POST(self) -> None:
                self._forward("POST")

            def do_PUT(self) -> None:
                self._forward("PUT")

            def do_DELETE(self) -> None:
                self._forward("DELETE")

        class _ReusableHTTPServer(http.server.ThreadingHTTPServer):
            allow_reuse_address = True

        self._server = _ReusableHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


# ---------------------------------------------------------------------------
# 1. Handoff Docs & Protocol v1 Schema Tests
# ---------------------------------------------------------------------------


def test_handoff_docs_present_in_repo_docs_dir() -> None:
    assert (DOCS_DIR / "vrvideo_option_c_moderation_spec.md").is_file()
    assert (DOCS_DIR / "vrvideo_moderation_prefab_handoff.md").is_file()


def test_config_and_room_state_schemas_accept_v280_moderation_and_reject_invalid() -> None:
    cfg_val = _validator("config")
    base_cfg = json.loads(
        (REPO_ROOT / "protocol" / "v1" / "fixtures" / "config.valid.json").read_text(encoding="utf-8")
    )
    cfg_val.validate(base_cfg)

    valid_cfg = {
        **base_cfg,
        "features": {"remoteModerationEnabled": True},
        "moderation": {
            "revision": 4,
            "matchMode": "hash",
            "hashSalt": "fwc_9f3a21",
            "policy": {
                "spawnProtectionDefault": False,
                "controlBoothStaffOnlyDefault": True,
                "masterFallbackAllowed": False,
                "allowLocalPinUnlock": False,
                "worldShutdown": False,
                "shutdownMessage": "",
            },
            "leadStaff": ["a12c6ec3db1cda62"],
            "staff": ["2392602b72bcc250"],
            "vipAutoApprove": ["9339a1458c4ca274"],
            "blockedUsers": ["6699ac04fc68cfef"],
        },
    }
    cfg_val.validate(valid_cfg)

    for bad_mod in (
        {**valid_cfg["moderation"], "revision": -1},
        {**valid_cfg["moderation"], "matchMode": "sha256"},
        {**valid_cfg["moderation"], "leadStaff": ["a"] * 33},
        {**valid_cfg["moderation"], "staff": ["a"] * 65},
        {**valid_cfg["moderation"], "vipAutoApprove": ["a"] * 65},
        {**valid_cfg["moderation"], "blockedUsers": ["a"] * 129},
        {**valid_cfg["moderation"], "policy": {"shutdownMessage": "x" * 161}},
    ):
        with pytest.raises(ValidationError):
            cfg_val.validate({**valid_cfg, "moderation": bad_mod})

    room_val = _validator("room_state")
    base_state = {
        "protocolVersion": 1,
        "room": 0,
        "revision": 1,
        "updatedAt": "2026-12-16T18:00:00Z",
        "items": [],
    }
    room_val.validate(base_state)

    valid_state = {
        **base_state,
        "moderationSeq": 3,
        "moderationPinTag": "deadbeef",
        "moderationMatchMode": "hash",
        "moderationHashSalt": "room0_48a1",
        "roomSpawnProtection": "on",
        "roomControlBoothLock": "off",
        "roomPanicLockdown": "inherit",
        "roomGroupControlMode": "staff_only",
        "roomStaff": ["a12c6ec3db1cda62"],
        "roomVipAutoApprove": ["2392602b72bcc250"],
        "roomBlockedUsers": ["6699ac04fc68cfef"],
        "adminRoomStaff": ["751b2ed31037a6a4"],
        "roomBroadcastSeq": 2,
        "roomBroadcastText": "Welcome to Waterfall Cove!",
        "roomShutdown": True,
        "roomShutdownReason": "Creator emergency maintenance",
    }
    room_val.validate(valid_state)

    for bad_key, bad_val in (
        ("moderationSeq", -1),
        ("moderationMatchMode", "md5"),
        ("roomSpawnProtection", "yes"),
        ("roomControlBoothLock", "locked"),
        ("roomPanicLockdown", "1"),
        ("roomGroupControlMode", "admins_only"),
        ("roomBroadcastText", "b" * 121),
        ("roomShutdownReason", "r" * 161),
        ("adminRoomStaff", ["u"] * 33),
    ):
        with pytest.raises(ValidationError):
            room_val.validate({**valid_state, bad_key: bad_val})


# ---------------------------------------------------------------------------
# 2. Dual-FNV-1a-32 UTF-8 Hash Parity Vectors
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("display_name", "hash_salt", "expected_hex"),
    [
        ("GeneraBlack", "fwc_9f3a21", "a12c6ec3db1cda62"),
        ("  generablack  ", "fwc_9f3a21", "a12c6ec3db1cda62"),
        ("DJ_Mochi_VR", "vrv_salt01", "2392602b72bcc250"),
        ("KäseKuchen_99", "fwc_9f3a21", "9339a1458c4ca274"),
        ("Ümlaut ÖÄÜß", "sält_ü8", "9c8ad22846669b97"),
        ("日本語ユーザー", "fwc_9f3a21", "74b4dc2b4d7dbc20"),
        ("🦊Fox_Mod★", "room0_48a1", "751b2ed31037a6a4"),
        ("Host-One", "", "a585c8a661fb6945"),
        ("Café_Lune", "club-eu", "b0b477e996f9eb9a"),
        ("a", "b", "6699ac04fc68cfef"),
        ("Mod User Two", "vrv_salt01", "dc202890e64863c1"),
        ("   \t ", "fwc_9f3a21", ""),
    ],
)
def test_dual_fnv1a_32_utf8_parity_vectors(
    display_name: str,
    hash_salt: str,
    expected_hex: str,
) -> None:
    assert compute_moderation_identity_hash(display_name, hash_salt) == expected_hex


# ---------------------------------------------------------------------------
# 3. DiskModerationStore & 3-Tier Merge
# ---------------------------------------------------------------------------


def test_disk_moderation_store_three_tier_merge_and_hashing(tmp_path: Path) -> None:
    g_store = DiskModerationStore(tmp_path / "moderation.json", is_profile=False)
    p_store = DiskModerationStore(
        tmp_path / "profiles" / "furworld-cove" / "moderation.json",
        is_profile=True,
        default_salt_prefix="vrv_furworld",
    )

    # Save global provider staff & policies
    g_saved = g_store.save(
        match_mode="hash",
        hash_salt="g_salt1",
        policy={
            "spawnProtectionDefault": False,
            "controlBoothStaffOnlyDefault": True,
            "masterFallbackAllowed": False,
            "allowLocalPinUnlock": True,
        },
        lead_staff=["GeneraBlack", "  generablack "],
        staff=["GlobalMod1"],
        vip_auto_approve=["GlobalDJ"],
        blocked_users=["GlobalTroll"],
    )
    assert g_saved["revision"] == 1
    assert g_saved["leadStaff"] == ["GeneraBlack"]

    # Profile with inheritGlobal=True merges lists and inherits unspecified policies
    p_saved = p_store.save(
        inherit_global=True,
        match_mode="hash",
        hash_salt="fwc_9f3a21",
        policy={"allowLocalPinUnlock": False},
        lead_staff=["ClubLead"],
        staff=["GlobalMod1", "LocalMod2"],
        vip_auto_approve=["LocalVIP"],
        blocked_users=["LocalGriefer"],
    )
    assert p_saved["revision"] == 1
    assert p_saved["policy"]["spawnProtectionDefault"] is None

    admin_eff, pub_cfg = resolve_effective_moderation(g_store, p_store, profile_slug="furworld-cove")
    assert admin_eff["revision"] == 2
    assert admin_eff["policy"] == {
        "spawnProtectionDefault": False,
        "controlBoothStaffOnlyDefault": True,
        "masterFallbackAllowed": False,
        "allowLocalPinUnlock": False,
        "worldShutdown": False,
        "shutdownMessage": "",
    }
    assert admin_eff["leadStaff"] == ["GeneraBlack", "ClubLead"]
    assert admin_eff["staff"] == ["GlobalMod1", "LocalMod2"]
    assert admin_eff["vipAutoApprove"] == ["GlobalDJ", "LocalVIP"]
    assert admin_eff["blockedUsers"] == ["GlobalTroll", "LocalGriefer"]

    # Public config hashes all identities with profile salt fwc_9f3a21
    assert pub_cfg["matchMode"] == "hash"
    assert pub_cfg["hashSalt"] == "fwc_9f3a21"
    assert pub_cfg["leadStaff"] == [
        compute_moderation_identity_hash("GeneraBlack", "fwc_9f3a21"),
        compute_moderation_identity_hash("ClubLead", "fwc_9f3a21"),
    ]

    # Global worldShutdown propagates into inheriting profile
    g_store.save(policy={"worldShutdown": True, "shutdownMessage": "Provider maintenance"})
    _, pub_shut = resolve_effective_moderation(g_store, p_store, profile_slug="furworld-cove")
    assert pub_shut["policy"]["worldShutdown"] is True
    assert pub_shut["policy"]["shutdownMessage"] == "Provider maintenance"

    # Disabling inheritGlobal isolates profile from Global staff and Global shutdown
    p_store.save(inherit_global=False, match_mode="plain")
    admin_iso, pub_iso = resolve_effective_moderation(g_store, p_store, profile_slug="furworld-cove")
    assert admin_iso["leadStaff"] == ["ClubLead"]
    assert pub_iso["matchMode"] == "plain"
    assert pub_iso["hashSalt"] == ""
    assert pub_iso["leadStaff"] == ["ClubLead"]
    assert pub_iso["policy"]["masterFallbackAllowed"] is True  # safe default when not inheriting
    assert pub_iso["policy"]["worldShutdown"] is False


# ---------------------------------------------------------------------------
# 4. RoomManager & FastAPI Room Moderation + Kill-Switch Enforcement
# ---------------------------------------------------------------------------


def test_room_moderation_pin_tag_broadcast_and_clear(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    room_val = _validator("room_state")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        assert client.post("/api/v1/rooms/3/pin", json={"pin": "2468"}).status_code == 200

        # Wrong PIN -> 403
        bad = client.post(
            "/api/v1/rooms/3/moderation",
            json={"pin": "0000", "roomSpawnProtection": "on"},
        )
        assert bad.status_code == 403

        # Valid PIN -> sets overrides, rosters (hashed), and broadcast
        ok = client.post(
            "/api/v1/rooms/3/moderation",
            json={
                "pin": "2468",
                "roomSpawnProtection": "on",
                "roomControlBoothLock": "off",
                "roomPanicLockdown": "on",
                "roomGroupControlMode": "staff_only",
                "roomStaffNames": ["EventMod_A", "EventMod_B"],
                "roomVipNames": ["DJ_One"],
                "roomBlockedNames": ["BadActor"],
                "broadcastText": "Show starts now!",
            },
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["moderationSeq"] == 1
        assert body["moderationPinTag"] == compute_room_pin_tag(3, 1, "2468")
        assert body["roomBroadcastSeq"] == 1
        assert body["roomBroadcastText"] == "Show starts now!"
        assert body["roomStaffNames"] == ["EventMod_A", "EventMod_B"]

        st = body["state"]
        room_val.validate(st)
        salt = st["moderationHashSalt"]
        assert st["moderationMatchMode"] == "hash"
        assert salt != ""
        assert st["roomStaff"] == [
            compute_moderation_identity_hash("EventMod_A", salt),
            compute_moderation_identity_hash("EventMod_B", salt),
        ]
        assert st["roomVipAutoApprove"] == [compute_moderation_identity_hash("DJ_One", salt)]
        assert st["roomBlockedUsers"] == [compute_moderation_identity_hash("BadActor", salt)]
        assert st["roomGroupControlMode"] == "staff_only"

        # Partial update without broadcastText or roomStaff preserves them & does NOT bump roomBroadcastSeq
        ok2 = client.post(
            "/api/v1/rooms/3/moderation",
            json={"pin": "2468", "roomPanicLockdown": "off"},
        )
        assert ok2.status_code == 200
        st2 = ok2.json()["state"]
        assert st2["moderationSeq"] == 2
        assert st2["moderationPinTag"] == compute_room_pin_tag(3, 2, "2468")
        assert st2["roomPanicLockdown"] == "off"
        assert st2["roomBroadcastSeq"] == 1
        assert len(st2["roomStaff"]) == 2

        # Clear temporary room moderation (PIN-checked)
        bad_clr = client.post("/api/v1/rooms/3/moderation/clear", json={"pin": "9999"})
        assert bad_clr.status_code == 403

        clr = client.post("/api/v1/rooms/3/moderation/clear", json={"pin": "2468"})
        assert clr.status_code == 200
        st3 = clr.json()["state"]
        room_val.validate(st3)
        assert st3["moderationSeq"] == 3
        assert st3["roomSpawnProtection"] == "inherit"
        assert st3["roomControlBoothLock"] == "inherit"
        assert st3["roomPanicLockdown"] == "inherit"
        assert st3["roomGroupControlMode"] == "inherit"
        assert st3["roomStaff"] == []
        assert st3["roomVipAutoApprove"] == []
        assert st3["roomBlockedUsers"] == []
        assert st3["roomBroadcastText"] == ""


def test_admin_room_killswitch_blocks_public_writes_and_persists_until_reopen(tmp_path: Path) -> None:
    now = [100.0]
    mgr = RoomManager(clock=lambda: now[0], abandoned_clear_seconds=60.0)
    app, data_dir = _make_app(tmp_path, room_manager=mgr)

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        headers = {"X-VRVideo-Internal-Token": token}

        # Set room PIN & adminRoomStaff (no PIN needed by admin!)
        assert client.post("/api/v1/rooms/5/pin", json={"pin": "1111"}).status_code == 200
        staff_resp = client.post(
            "/api/v1/internal/rooms/5/staff",
            json={"staff": ["ProviderMod1"]},
            headers=headers,
        )
        assert staff_resp.status_code == 200
        assert len(staff_resp.json()["state"]["adminRoomStaff"]) == 1

        # Trigger Creator/Admin room shutdown
        shut = client.post(
            "/api/v1/internal/rooms/5/shutdown",
            json={"reason": "Abuse report - lobby closed"},
            headers=headers,
        )
        assert shut.status_code == 200
        assert shut.json()["roomShutdown"] is True
        assert shut.json()["roomShutdownReason"] == "Abuse report - lobby closed"

        # state.json & internal/rooms summary still expose roomShutdown
        st = client.get("/api/v1/rooms/5/state.json").json()
        assert st["roomShutdown"] is True
        assert st["roomShutdownReason"] == "Abuse report - lobby closed"

        summary = client.get("/api/v1/internal/rooms", headers=headers).json()["rooms"]
        r5 = [r for r in summary if r["room"] == 5][0]
        assert r5["roomShutdown"] is True
        assert r5["roomShutdownReason"] == "Abuse report - lobby closed"
        assert r5["adminRoomStaff"] == ["ProviderMod1"]

        # Room does NOT auto-expire even past abandoned_clear_seconds while roomShutdown is True
        now[0] += 5000.0
        mgr.cleanup_expired()
        assert mgr.is_room_shutdown(5) == (True, "Abuse report - lobby closed")

        # All public write endpoints return HTTP 403 even with valid Room PIN
        assert (
            client.post(
                "/api/v1/rooms/5/enqueue",
                json={"url": "https://cdn.example.com/video.mp4", "pin": "1111"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/rooms/5/meta",
                json={"label": "Bypass", "pin": "1111"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/rooms/5/moderation",
                json={"pin": "1111", "roomGroupControlMode": "open"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/rooms/5/moderation/clear",
                json={"pin": "1111"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/rooms/5/branding",
                json={"imageBase64": "AAAA", "pin": "1111"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/rooms/5/branding/atlas",
                json={"venueMode": "club", "pin": "1111"},
            ).status_code
            == 403
        )
        assert client.delete("/api/v1/rooms/5/branding?pin=1111").status_code == 403
        assert (
            client.post(
                "/api/v1/rooms/5/pin",
                json={"pin": "2222", "currentPin": "1111"},
            ).status_code
            == 403
        )
        assert client.delete("/api/v1/rooms/5?pin=1111").status_code == 403

        # Direct RoomManager.clear_room_moderation CANNOT lift roomShutdown either
        with pytest.raises(RoomError) as exc_info:
            mgr.clear_room_moderation(5, pin="1111")
        assert exc_info.value.status_code == 403
        assert mgr.is_room_shutdown(5)[0] is True

        # Reopen via internal API restores public writes & keeps adminRoomStaff
        reopen = client.post("/api/v1/internal/rooms/5/reopen", headers=headers)
        assert reopen.status_code == 200
        assert reopen.json()["roomShutdown"] is False
        assert len(reopen.json()["state"]["adminRoomStaff"]) == 1

        enq_ok = client.post(
            "/api/v1/rooms/5/enqueue",
            json={"url": "https://cdn.example.com/video.mp4", "pin": "1111"},
        )
        assert enq_ok.status_code == 201


# ---------------------------------------------------------------------------
# 5. Internal Moderation API + Imageroot Actions (manage-rooms & manage-moderation)
# ---------------------------------------------------------------------------


def test_imageroot_manage_moderation_and_manage_rooms_end_to_end(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    cfg_val = _validator("config")

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        headers = {"X-VRVideo-Internal-Token": token}

        # Create a world profile via internal API
        prof_res = client.post(
            "/api/v1/internal/profiles",
            json={"slug": "furworld-cove", "name": "FurWorld Cove"},
            headers=headers,
        )
        assert prof_res.status_code == 200

        tmp_home = tmp_path / "ns8_home"
        state_data = tmp_home / ".config" / "state" / "data"
        state_data.mkdir(parents=True, exist_ok=True)
        (state_data / ".internal-token").write_text(token + "\n", encoding="utf-8")

        with _TestClientBridgeServer(client) as bridge:
            # 1. manage-moderation: save Global provider staff
            g_save = _run_action_script(
                tmp_home,
                "manage-moderation/10run",
                stdin_data={
                    "action": "save",
                    "matchMode": "hash",
                    "hashSalt": "prov_salt1",
                    "policy": {
                        "spawnProtectionDefault": False,
                        "controlBoothStaffOnlyDefault": True,
                        "masterFallbackAllowed": False,
                        "allowLocalPinUnlock": False,
                    },
                    "leadStaff": ["ProviderLead"],
                    "staff": ["ProviderStaff"],
                    "blockedUsers": ["GlobalBanned"],
                },
                tcp_port=bridge.port,
            )
            assert g_save.returncode == 0, g_save.stderr
            g_out = json.loads(g_save.stdout)
            assert g_out["ok"] is True
            assert g_out["leadStaff"] == ["ProviderLead"]

            # 2. manage-moderation: save Profile staff + shutdown-profile + reopen-profile
            p_save = _run_action_script(
                tmp_home,
                "manage-moderation/10run",
                stdin_data={
                    "action": "save",
                    "slug": "furworld-cove",
                    "inheritGlobal": True,
                    "hashSalt": "fwc_9f3a21",
                    "staffNames": "LocalEventMod\nVIPHost",
                },
                tcp_port=bridge.port,
            )
            assert p_save.returncode == 0, p_save.stderr
            assert json.loads(p_save.stdout)["staff"] == ["LocalEventMod", "VIPHost"]

            shut_prof = _run_action_script(
                tmp_home,
                "manage-moderation/10run",
                stdin_data={
                    "action": "shutdown-profile",
                    "slug": "furworld-cove",
                    "shutdownMessage": "Profile lockdown test",
                },
                tcp_port=bridge.port,
            )
            assert shut_prof.returncode == 0
            assert json.loads(shut_prof.stdout)["effective"]["policy"]["worldShutdown"] is True

            # Verify public config endpoints validate against config.schema.json
            g_cfg = client.get("/api/v1/config.json").json()
            cfg_val.validate(g_cfg)
            assert g_cfg["features"]["remoteModerationEnabled"] is True
            assert g_cfg["moderation"]["policy"]["worldShutdown"] is False
            assert g_cfg["moderation"]["leadStaff"] == [
                compute_moderation_identity_hash("ProviderLead", "prov_salt1")
            ]

            p_cfg = client.get("/api/v1/profiles/furworld-cove/config.json").json()
            cfg_val.validate(p_cfg)
            assert p_cfg["moderation"]["policy"]["worldShutdown"] is True
            assert p_cfg["moderation"]["policy"]["shutdownMessage"] == "Profile lockdown test"
            assert len(p_cfg["moderation"]["staff"]) == 3  # ProviderStaff + LocalEventMod + VIPHost

            reopen_prof = _run_action_script(
                tmp_home,
                "manage-moderation/10run",
                stdin_data={"action": "reopen-profile", "slug": "furworld-cove"},
                tcp_port=bridge.port,
            )
            assert reopen_prof.returncode == 0
            assert json.loads(reopen_prof.stdout)["effective"]["policy"]["worldShutdown"] is False

            # 3. manage-rooms: staff, shutdown, list, reopen, clear
            r_staff = _run_action_script(
                tmp_home,
                "manage-rooms/10run",
                stdin_data={"action": "staff", "room": 2, "staff": "LobbyMod1\nLobbyMod2"},
                tcp_port=bridge.port,
            )
            assert r_staff.returncode == 0
            assert json.loads(r_staff.stdout)["adminRoomStaff"] == ["LobbyMod1", "LobbyMod2"]

            r_shut = _run_action_script(
                tmp_home,
                "manage-rooms/10run",
                stdin_data={"action": "shutdown", "room": 2, "reason": "Action shutdown"},
                tcp_port=bridge.port,
            )
            assert r_shut.returncode == 0
            assert json.loads(r_shut.stdout)["roomShutdown"] is True

            r_list = _run_action_script(
                tmp_home,
                "manage-rooms/10run",
                stdin_data={"action": "list"},
                tcp_port=bridge.port,
            )
            assert r_list.returncode == 0
            rooms = json.loads(r_list.stdout)["rooms"]
            assert any(r["room"] == 2 and r["roomShutdown"] is True for r in rooms)

            r_reopen = _run_action_script(
                tmp_home,
                "manage-rooms/10run",
                stdin_data={"action": "reopen", "room": 2},
                tcp_port=bridge.port,
            )
            assert r_reopen.returncode == 0
            assert json.loads(r_reopen.stdout)["roomShutdown"] is False

            # Clear moderation cleanly
            p_clr = _run_action_script(
                tmp_home,
                "manage-moderation/10run",
                stdin_data={"action": "clear", "slug": "furworld-cove"},
                tcp_port=bridge.port,
            )
            assert p_clr.returncode == 0
            assert json.loads(p_clr.stdout)["staff"] == []
