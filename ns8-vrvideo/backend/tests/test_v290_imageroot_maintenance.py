"""v2.9.0 tests: NS8 Imageroot maintenance config, manage-maintenance action, 30restart auto-clear, and UI i18n parity."""
from __future__ import annotations

import http.server
import json
import os
import runpy
import socket
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
NS8_ROOT = REPO_ROOT / "ns8-vrvideo"
IMAGEROOT = NS8_ROOT / "imageroot"
UI_ROOT = NS8_ROOT / "ui"

if str(IMAGEROOT / "pypkg") not in sys.path:
    sys.path.insert(0, str(IMAGEROOT / "pypkg"))

import vrvideo_config  # noqa: E402


def _run_manage_maintenance(
    tmp_home: Path,
    stdin_data: dict[str, Any] | str | None = None,
    *,
    tcp_port: int = 0,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HOME"] = str(tmp_home)
    env["USERPROFILE"] = str(tmp_home)
    env["PYTHONPATH"] = str(IMAGEROOT / "pypkg")
    if tcp_port > 0:
        env["TCP_PORT"] = str(tcp_port)
    else:
        env.pop("TCP_PORT", None)
    script = IMAGEROOT / "actions" / "manage-maintenance" / "10run"
    raw_input = (
        stdin_data
        if isinstance(stdin_data, str)
        else (json.dumps(stdin_data) if stdin_data is not None else "")
    )
    return subprocess.run(
        [sys.executable, str(script)],
        input=raw_input,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def _unused_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _MaintenanceStubServer:
    """Minimal localhost HTTP stub for /api/v1/internal/maintenance."""

    def __init__(self, expected_token: str = "test-secret-token") -> None:
        self.expected_token = expected_token
        self.requests: list[dict[str, Any]] = []
        self.state: dict[str, Any] = {
            "maintenanceActive": False,
            "maintenanceMessage": vrvideo_config.DEFAULT_SETTINGS["maintenanceMessage"],
            "maintenanceStartedAtUnix": 0.0,
            "maintenanceExpiresAtUnix": 0.0,
            "maintenanceAutoClearOnUpdate": True,
            "maintenanceAutoExpireMinutes": 30,
        }
        self._server: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    def __enter__(self) -> _MaintenanceStubServer:
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

            def do_PUT(self) -> None:
                self._handle("PUT")

            def _handle(self, method: str) -> None:
                token = self.headers.get("X-VRVideo-Internal-Token", "")
                length = int(self.headers.get("Content-Length") or 0)
                raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else ""
                parsed_body = json.loads(raw_body) if raw_body.strip() else {}
                parent.requests.append(
                    {
                        "method": method,
                        "path": self.path,
                        "token": token,
                        "body": parsed_body,
                    }
                )
                if token != parent.expected_token:
                    body = json.dumps({"detail": "Invalid internal token"}).encode("utf-8")
                    self.send_response(403)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if self.path != "/api/v1/internal/maintenance":
                    self.send_response(404)
                    self.end_headers()
                    return

                if method in ("POST", "PUT"):
                    act = str(parsed_body.get("action", "")).lower()
                    if "message" in parsed_body and str(parsed_body["message"]).strip():
                        parent.state["maintenanceMessage"] = str(parsed_body["message"]).strip()[:240]
                    if "autoClearOnUpdate" in parsed_body:
                        parent.state["maintenanceAutoClearOnUpdate"] = bool(parsed_body["autoClearOnUpdate"])
                    if "autoExpireMinutes" in parsed_body:
                        parent.state["maintenanceAutoExpireMinutes"] = int(parsed_body["autoExpireMinutes"])
                    if act == "start":
                        now = time.time()
                        mins = int(parent.state["maintenanceAutoExpireMinutes"])
                        parent.state["maintenanceActive"] = True
                        parent.state["maintenanceStartedAtUnix"] = now
                        parent.state["maintenanceExpiresAtUnix"] = (now + mins * 60.0) if mins > 0 else 0.0
                    elif act == "stop":
                        parent.state["maintenanceActive"] = False
                        parent.state["maintenanceStartedAtUnix"] = 0.0
                        parent.state["maintenanceExpiresAtUnix"] = 0.0

                resp_bytes = json.dumps(parent.state).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp_bytes)))
                self.end_headers()
                self.wfile.write(resp_bytes)

            def log_message(self, format: str, *args: object) -> None:
                return

        class ReusableServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
            allow_reuse_address = True

        self._server = ReusableServer(("127.0.0.1", 0), Handler)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


def test_default_settings_include_maintenance_fields() -> None:
    defaults = vrvideo_config.DEFAULT_SETTINGS
    assert defaults["maintenanceActive"] is False
    assert "Scheduled maintenance:" in defaults["maintenanceMessage"]
    assert defaults["maintenanceStartedAtUnix"] == 0.0
    assert defaults["maintenanceExpiresAtUnix"] == 0.0
    assert defaults["maintenanceAutoClearOnUpdate"] is True
    assert defaults["maintenanceAutoExpireMinutes"] == 30


def test_clear_maintenance_on_update_clears_when_enabled_and_preserves_notice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(vrvideo_config, "SETTINGS_FILE", settings_path)

    # Missing file -> returns False, does not create file
    assert vrvideo_config.clear_maintenance_on_update() is False
    assert not settings_path.exists()

    # Inactive -> returns False
    vrvideo_config.atomic_write_json(
        settings_path,
        {
            "notice": "Friday Club Night 22:00 UTC",
            "maintenanceActive": False,
            "maintenanceAutoClearOnUpdate": True,
        },
    )
    assert vrvideo_config.clear_maintenance_on_update() is False

    # Active + auto-clear enabled -> clears active/timestamps, preserves notice & message
    vrvideo_config.atomic_write_json(
        settings_path,
        {
            "notice": "Friday Club Night 22:00 UTC",
            "maintenanceActive": True,
            "maintenanceMessage": "Updating NS8 module...",
            "maintenanceStartedAtUnix": 1700000000.0,
            "maintenanceExpiresAtUnix": 1700001800.0,
            "maintenanceAutoClearOnUpdate": True,
            "relayEnabled": True,
        },
    )
    assert vrvideo_config.clear_maintenance_on_update() is True
    saved = json.loads(settings_path.read_text(encoding="utf-8"))
    assert saved["maintenanceActive"] is False
    assert saved["maintenanceStartedAtUnix"] == 0.0
    assert saved["maintenanceExpiresAtUnix"] == 0.0
    assert saved["maintenanceMessage"] == "Updating NS8 module..."
    assert saved["notice"] == "Friday Club Night 22:00 UTC"
    assert saved["relayEnabled"] is True


def test_clear_maintenance_on_update_respects_disabled_flag_and_corrupt_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(vrvideo_config, "SETTINGS_FILE", settings_path)

    vrvideo_config.atomic_write_json(
        settings_path,
        {
            "notice": "Regular banner",
            "maintenanceActive": True,
            "maintenanceStartedAtUnix": 1234.0,
            "maintenanceExpiresAtUnix": 3034.0,
            "maintenanceAutoClearOnUpdate": False,
        },
    )
    assert vrvideo_config.clear_maintenance_on_update() is False
    saved = json.loads(settings_path.read_text(encoding="utf-8"))
    assert saved["maintenanceActive"] is True
    assert saved["maintenanceStartedAtUnix"] == 1234.0
    assert saved["notice"] == "Regular banner"

    # Corrupt JSON fails closed/safe without raising
    settings_path.write_text("{not-valid-json", encoding="utf-8")
    assert vrvideo_config.clear_maintenance_on_update() is False


def test_manage_maintenance_offline_fallback_lifecycle_preserves_notice(tmp_path: Path) -> None:
    home = tmp_path / "home"
    data_dir = home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True)
    settings_file = data_dir / "settings.json"
    settings_file.write_text(
        json.dumps({"notice": "Keep this event notice intact!"}),
        encoding="utf-8",
    )
    dead_port = _unused_local_port()
    (data_dir / ".internal-token").write_text("tok", encoding="utf-8")

    # 1. get (backend unreachable -> offline fallback)
    res_get = _run_manage_maintenance(home, {"action": "get"}, tcp_port=dead_port)
    assert res_get.returncode == 0, res_get.stderr
    out_get = json.loads(res_get.stdout)
    assert out_get["ok"] is True
    assert out_get["offlineFallback"] is True
    assert out_get["maintenanceActive"] is False
    assert out_get["maintenanceAutoClearOnUpdate"] is True
    assert out_get["maintenanceAutoExpireMinutes"] == 30

    # 2. start (writes SETTINGS_FILE, sets active + timestamps, preserves notice)
    res_start = _run_manage_maintenance(
        home,
        {
            "action": "start",
            "message": "Custom English maintenance notice",
            "autoClearOnUpdate": True,
            "autoExpireMinutes": 15,
        },
        tcp_port=dead_port,
    )
    assert res_start.returncode == 0, res_start.stderr
    out_start = json.loads(res_start.stdout)
    assert out_start["ok"] is True
    assert out_start["offlineFallback"] is True
    assert out_start["maintenanceActive"] is True
    assert out_start["maintenanceMessage"] == "Custom English maintenance notice"
    assert out_start["maintenanceStartedAtUnix"] > 0
    assert out_start["maintenanceExpiresAtUnix"] > out_start["maintenanceStartedAtUnix"]
    assert out_start["maintenanceAutoExpireMinutes"] == 15

    on_disk = json.loads(settings_file.read_text(encoding="utf-8"))
    assert on_disk["notice"] == "Keep this event notice intact!"
    assert on_disk["maintenanceActive"] is True

    # 3. update (switches to manual-only and updates message)
    res_upd = _run_manage_maintenance(
        home,
        {
            "action": "update",
            "message": "Updated maintenance text",
            "autoClearOnUpdate": False,
            "autoExpireMinutes": 0,
        },
    )
    assert res_upd.returncode == 0, res_upd.stderr
    out_upd = json.loads(res_upd.stdout)
    assert out_upd["ok"] is True
    assert out_upd["maintenanceActive"] is True
    assert out_upd["maintenanceMessage"] == "Updated maintenance text"
    assert out_upd["maintenanceAutoClearOnUpdate"] is False
    assert out_upd["maintenanceAutoExpireMinutes"] == 0
    assert out_upd["maintenanceExpiresAtUnix"] == 0.0

    # 4. stop (deactivates without touching notice)
    res_stop = _run_manage_maintenance(home, {"action": "stop"})
    assert res_stop.returncode == 0, res_stop.stderr
    out_stop = json.loads(res_stop.stdout)
    assert out_stop["ok"] is True
    assert out_stop["maintenanceActive"] is False
    assert out_stop["maintenanceStartedAtUnix"] == 0.0
    assert out_stop["maintenanceExpiresAtUnix"] == 0.0

    on_disk_after = json.loads(settings_file.read_text(encoding="utf-8"))
    assert on_disk_after["notice"] == "Keep this event notice intact!"
    assert on_disk_after["maintenanceActive"] is False


def test_manage_maintenance_offline_get_auto_expires_past_timestamp(tmp_path: Path) -> None:
    home = tmp_path / "home"
    data_dir = home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True)
    settings_file = data_dir / "settings.json"
    settings_file.write_text(
        json.dumps(
            {
                "notice": "Regular banner",
                "maintenanceActive": True,
                "maintenanceStartedAtUnix": 1000.0,
                "maintenanceExpiresAtUnix": time.time() - 60.0,
            }
        ),
        encoding="utf-8",
    )
    res = _run_manage_maintenance(home, {"action": "get"})
    assert res.returncode == 0
    out = json.loads(res.stdout)
    assert out["ok"] is True
    assert out["maintenanceActive"] is False
    assert out["maintenanceExpiresAtUnix"] == 0.0
    on_disk = json.loads(settings_file.read_text(encoding="utf-8"))
    assert on_disk["maintenanceActive"] is False
    assert on_disk["notice"] == "Regular banner"


def test_manage_maintenance_online_internal_api_calls_and_errors(tmp_path: Path) -> None:
    home = tmp_path / "home"
    data_dir = home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True)
    (data_dir / ".internal-token").write_text("live-token-123", encoding="utf-8")

    with _MaintenanceStubServer(expected_token="live-token-123") as stub:
        res_start = _run_manage_maintenance(
            home,
            {
                "action": "start",
                "message": "Live update test",
                "autoClearOnUpdate": True,
                "autoExpireMinutes": 60,
            },
            tcp_port=stub.port,
        )
        assert res_start.returncode == 0, res_start.stderr
        out_start = json.loads(res_start.stdout)
        assert out_start["ok"] is True
        assert out_start["maintenanceActive"] is True
        assert out_start["maintenanceMessage"] == "Live update test"
        assert out_start["maintenanceAutoExpireMinutes"] == 60
        assert "offlineFallback" not in out_start

        res_get = _run_manage_maintenance(home, {"action": "get"}, tcp_port=stub.port)
        assert res_get.returncode == 0
        out_get = json.loads(res_get.stdout)
        assert out_get["ok"] is True
        assert out_get["maintenanceActive"] is True

        res_stop = _run_manage_maintenance(home, {"action": "stop"}, tcp_port=stub.port)
        assert res_stop.returncode == 0
        out_stop = json.loads(res_stop.stdout)
        assert out_stop["ok"] is True
        assert out_stop["maintenanceActive"] is False

        assert [r["method"] for r in stub.requests] == ["POST", "GET", "POST"]
        assert all(r["token"] == "live-token-123" for r in stub.requests)
        assert stub.requests[0]["body"]["action"] == "start"
        assert stub.requests[2]["body"]["action"] == "stop"

        # Token mismatch (HTTP 403) surfaces non-offline error cleanly
        (data_dir / ".internal-token").write_text("wrong-token", encoding="utf-8")
        res_err = _run_manage_maintenance(home, {"action": "get"}, tcp_port=stub.port)
        out_err = json.loads(res_err.stdout)
        assert out_err["ok"] is False
        assert out_err["offline"] is False

    # Validation edge cases
    bad_action = _run_manage_maintenance(home, {"action": "bogus"})
    assert json.loads(bad_action.stdout)["ok"] is False

    bad_json = _run_manage_maintenance(home, "{bad")
    assert json.loads(bad_json.stdout)["ok"] is False

    bad_mins = _run_manage_maintenance(home, {"action": "start", "autoExpireMinutes": True})
    assert json.loads(bad_mins.stdout)["ok"] is False


def test_update_module_30restart_clears_maintenance_before_restart_and_fails_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(vrvideo_config, "SETTINGS_FILE", settings_path)
    vrvideo_config.atomic_write_json(
        settings_path,
        {
            "notice": "Evening DJ Set",
            "maintenanceActive": True,
            "maintenanceStartedAtUnix": 1700000000.0,
            "maintenanceExpiresAtUnix": 1700001800.0,
            "maintenanceAutoClearOnUpdate": True,
        },
    )

    recorded_cmds: list[tuple[list[str], bool]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        active_at_call = json.loads(settings_path.read_text(encoding="utf-8"))["maintenanceActive"]
        recorded_cmds.append((list(cmd), bool(active_at_call)))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    script_30restart = IMAGEROOT / "update-module.d" / "30restart"

    with pytest.raises(SystemExit) as exc_info:
        runpy.run_path(str(script_30restart), run_name="__main__")
    assert exc_info.value.code == 0

    assert recorded_cmds == [
        (["systemctl", "--user", "daemon-reload"], False),
        (["systemctl", "--user", "try-restart", "vrvideo.service"], False),
    ]
    saved = json.loads(settings_path.read_text(encoding="utf-8"))
    assert saved["notice"] == "Evening DJ Set"
    assert saved["maintenanceActive"] is False

    # Fail-open: if clear_maintenance_on_update raises, 30restart logs warning and still restarts service
    recorded_cmds.clear()

    def boom() -> bool:
        raise RuntimeError("disk permission denied")

    monkeypatch.setattr(vrvideo_config, "clear_maintenance_on_update", boom)

    def fake_run_failopen(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        recorded_cmds.append((list(cmd), False))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", fake_run_failopen)

    with pytest.raises(SystemExit) as exc_info2:
        runpy.run_path(str(script_30restart), run_name="__main__")
    assert exc_info2.value.code == 0
    assert [c for c, _ in recorded_cmds] == [
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "try-restart", "vrvideo.service"],
    ]
    captured = capsys.readouterr()
    assert "warning: failed to auto-clear maintenance flag on update" in captured.err


def test_cockpit_status_ui_and_i18n_have_maintenance_controls() -> None:
    en = json.loads((UI_ROOT / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8"))
    de = json.loads((UI_ROOT / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8"))

    assert "manage-maintenance" in en["action"]
    assert "manage-maintenance" in de["action"]

    en_maint = {k for k in en["status"] if k.startswith("maint_")}
    de_maint = {k for k in de["status"] if k.startswith("maint_")}
    assert en_maint == de_maint
    assert len(en_maint) >= 20

    status_vue = (UI_ROOT / "src" / "views" / "Status.vue").read_text(encoding="utf-8")
    assert "manage-maintenance" in status_vue
    assert "announceMaintenance" in status_vue
    assert "endMaintenance" in status_vue
    assert "status.maint_announce_btn" in status_vue
    assert "status.maint_end_btn" in status_vue
    assert "status.maint_active_pill" in status_vue
    assert "createSuccessNotificationForApp" not in status_vue
