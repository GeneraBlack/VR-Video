from __future__ import annotations

import http.server
import json
import os
import socket
import socketserver
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from jsonschema import Draft7Validator

from app.main import create_app
from app.resolver import MediaResolver
from app.updater import YtdlpUpdater

NS8_ROOT = Path(__file__).resolve().parents[2]
IMAGEROOT = NS8_ROOT / "imageroot"

AGENT_SHIM_CODE = """
import json
import os
from pathlib import Path

_STATE = Path(os.environ["HOME"]) / ".config" / "state"
_ENV_FILE = _STATE / "environment"
_LOG_FILE = _STATE / "agent_events.jsonl"
_PENDING_ENV = {}

def _record(event, payload):
    _STATE.mkdir(parents=True, exist_ok=True)
    with _LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"event": event, "payload": payload}) + "\\n")

def set_env(key, value):
    _PENDING_ENV[str(key)] = str(value)

def dump_env():
    _STATE.mkdir(parents=True, exist_ok=True)
    existing = read_envfile("environment")
    existing.update(_PENDING_ENV)
    lines = [f"{k}={v}" for k, v in sorted(existing.items())]
    _ENV_FILE.write_text("\\n".join(lines) + "\\n", encoding="utf-8")
    _record("dump_env", dict(existing))

def read_envfile(name):
    p = _STATE / name
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out

def set_status(status):
    _record("set_status", status)

def http_route_in_use(domain=""):
    used = {d.strip().lower() for d in os.environ.get("MOCK_USED_DOMAINS", "").split(",") if d.strip()}
    return domain.strip().lower() in used

def resolve_agent_id(name):
    return "traefik1"

def assert_exp(cond):
    if not cond:
        raise AssertionError("agent.assert_exp failed")

class _Tasks:
    @staticmethod
    def run(agent_id, action, data=None):
        _record("task_run", {"agent_id": agent_id, "action": action, "data": data})
        return {"exit_code": 0, "output": {}}

tasks = _Tasks()
"""


def _run_action(
    tmp_home: Path,
    shim_dir: Path,
    action_rel_path: str,
    *,
    stdin_data: dict | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["HOME"] = str(tmp_home)
    env["USERPROFILE"] = str(tmp_home)
    env["MODULE_ID"] = "vrvideo1"
    env["TCP_PORT"] = "20015"
    env["PYTHONPATH"] = os.pathsep.join([str(shim_dir), str(IMAGEROOT / "pypkg")])

    # Load persisted environment file into process env just like NS8 agent runner does
    env_file = tmp_home / ".config" / "state" / "environment"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()

    if extra_env:
        env.update(extra_env)

    script = IMAGEROOT / "actions" / action_rel_path
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(stdin_data) if stdin_data is not None else "",
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def test_ns8_action_lifecycle_end_to_end_with_backend(tmp_path: Path) -> None:
    tmp_home = tmp_path / "home"
    shim_dir = tmp_path / "shim"
    agent_pkg = shim_dir / "agent"
    agent_pkg.mkdir(parents=True)
    (agent_pkg / "__init__.py").write_text(AGENT_SHIM_CODE, encoding="utf-8")
    (agent_pkg / "tasks.py").write_text("from . import tasks as _t\nrun = _t.run\n", encoding="utf-8")

    # 1. create-module/20initialize
    init_res = _run_action(tmp_home, shim_dir, "create-module/20initialize")
    assert init_res.returncode == 0, init_res.stderr
    env_file = tmp_home / ".config" / "state" / "environment"
    assert env_file.exists()
    assert "TRAEFIK_HTTP2HTTPS=True" in env_file.read_text(encoding="utf-8")

    # 2. configure-module/01hostname-validation — reject invalid FQDN & collision
    bad_fqdn = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/01hostname-validation",
        stdin_data={"host": "https://not-an-fqdn/path"},
    )
    assert bad_fqdn.returncode == 2
    assert json.loads(bad_fqdn.stdout)[0]["error"] == "host_invalid_fqdn"

    collision = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/01hostname-validation",
        stdin_data={"host": "taken.example.com"},
        extra_env={"MOCK_USED_DOMAINS": "taken.example.com"},
    )
    assert collision.returncode == 2
    assert json.loads(collision.stdout)[0]["error"] == "hostname_already_in_use"

    # 3. configure-module/01hostname-validation + 20configure — valid config + playlists
    valid_payload = {
        "host": "media.example.com",
        "lets_encrypt": True,
        "http2https": True,
        "notice": "NS8 Relay Ready",
        "relayEnabled": True,
        "proxyMode": False,
        "autoUpdateYtdlp": True,
        "ytdlpUpdateIntervalHours": 6,
        "playlists": [
            {
                "id": "demo-audio",
                "title": "Demo Audio & Video",
                "kind": "playlist",
                "entries": [
                    {
                        "url": "https://download.samplelib.com/mp3/sample-15s.mp3",
                        "title": "Demo MP3 Track",
                        "mediaType": "audio",
                    }
                ],
            }
        ],
    }
    ok_val = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/01hostname-validation",
        stdin_data=valid_payload,
    )
    assert ok_val.returncode == 0, ok_val.stderr

    cfg_res = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/20configure",
        stdin_data=valid_payload,
    )
    assert cfg_res.returncode == 0, cfg_res.stderr

    # Verify Traefik route targets strictly 127.0.0.1:TCP_PORT
    events = [
        json.loads(line)
        for line in (tmp_home / ".config" / "state" / "agent_events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    route_events = [e for e in events if e["event"] == "task_run" and e["payload"]["action"] == "set-route"]
    assert len(route_events) == 1
    assert route_events[0]["payload"]["data"]["url"] == "http://127.0.0.1:20015"
    assert route_events[0]["payload"]["data"]["host"] == "media.example.com"

    # 4. get-configuration/20read returns saved state accurately
    read_res = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_res.returncode == 0, read_res.stderr
    read_cfg = json.loads(read_res.stdout)
    assert read_cfg["host"] == "media.example.com"
    assert read_cfg["app_url"] == "https://media.example.com"
    assert read_cfg["lets_encrypt"] is True
    assert read_cfg["ytdlpUpdateIntervalHours"] == 6
    assert len(read_cfg["playlists"]) == 1

    # 5. Real FastAPI backend loads the exact files written by NS8 configure-module!
    data_dir = tmp_home / ".config" / "state" / "data"
    ytdlp_dir = tmp_home / ".config" / "state" / "ytdlp"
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
        cfg = client.get("/api/v1/config.json").json()
        assert cfg["notice"] == "NS8 Relay Ready"
        cat = client.get("/api/v1/catalog.json").json()
        assert cat["playlists"][0]["items"][0]["mediaType"] == "audio"
        redir = client.get("/api/v1/m/android/0", follow_redirects=False)
        assert redir.status_code == 302
        assert redir.headers["location"] == "https://download.samplelib.com/mp3/sample-15s.mp3"
        assert redir.headers["x-vrvideo-media-type"] == "audio"

    # 6. restore-module/06copyenv preserves host & calls dump_env
    rest_env = _run_action(tmp_home, shim_dir, "restore-module/06copyenv")
    assert rest_env.returncode == 0, rest_env.stderr
    assert "TRAEFIK_HOST=media.example.com" in env_file.read_text(encoding="utf-8")


def _setup_shim(tmp_path: Path) -> tuple[Path, Path]:
    tmp_home = tmp_path / "home"
    shim_dir = tmp_path / "shim"
    agent_pkg = shim_dir / "agent"
    agent_pkg.mkdir(parents=True, exist_ok=True)
    (agent_pkg / "__init__.py").write_text(AGENT_SHIM_CODE, encoding="utf-8")
    (agent_pkg / "tasks.py").write_text("from . import tasks as _t\nrun = _t.run\n", encoding="utf-8")
    return tmp_home, shim_dir


def test_validator_settings_roundtrip_and_clamping(tmp_path: Path) -> None:
    tmp_home, shim_dir = _setup_shim(tmp_path)

    init_res = _run_action(tmp_home, shim_dir, "create-module/20initialize")
    assert init_res.returncode == 0, init_res.stderr

    # 1. Defaults returned by get-configuration before explicit validator settings
    default_read = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert default_read.returncode == 0, default_read.stderr
    default_cfg = json.loads(default_read.stdout)
    assert default_cfg["validatorEnabled"] is True
    assert default_cfg["validatorWorkers"] == 2
    assert default_cfg["validatorHardTimeoutSeconds"] == 45
    assert default_cfg["validatorStallThresholdSeconds"] == 120
    assert default_cfg["validatorCheckDelayMs"] == 250

    # 2. Schema defines the 5 fields with expected draft-07 bounds
    schema = json.loads((IMAGEROOT / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8"))
    props = schema["properties"]
    assert props["validatorEnabled"] == {"type": "boolean"}
    assert props["validatorWorkers"] == {"type": "integer", "minimum": 1, "maximum": 8}
    assert props["validatorHardTimeoutSeconds"] == {"type": "integer", "minimum": 15, "maximum": 300}
    assert props["validatorStallThresholdSeconds"] == {"type": "integer", "minimum": 30, "maximum": 900}
    assert props["validatorCheckDelayMs"] == {"type": "integer", "minimum": 0, "maximum": 5000}

    # 3. Valid round-trip (including validatorCheckDelayMs=0 falsy zero preservation)
    valid_payload = {
        "host": "validator.example.com",
        "validatorEnabled": False,
        "validatorWorkers": 6,
        "validatorHardTimeoutSeconds": 90,
        "validatorStallThresholdSeconds": 300,
        "validatorCheckDelayMs": 0,
    }
    cfg_res = _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=valid_payload)
    assert cfg_res.returncode == 0, cfg_res.stderr

    read_res = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_res.returncode == 0, read_res.stderr
    read_cfg = json.loads(read_res.stdout)
    assert read_cfg["validatorEnabled"] is False
    assert read_cfg["validatorWorkers"] == 6
    assert read_cfg["validatorHardTimeoutSeconds"] == 90
    assert read_cfg["validatorStallThresholdSeconds"] == 300
    assert read_cfg["validatorCheckDelayMs"] == 0

    # 4. Out-of-range values are clamped low and high on configure
    low_payload = {
        "host": "validator.example.com",
        "validatorEnabled": True,
        "validatorWorkers": 0,
        "validatorHardTimeoutSeconds": 5,
        "validatorStallThresholdSeconds": 10,
        "validatorCheckDelayMs": -25,
    }
    assert _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=low_payload).returncode == 0
    low_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert low_cfg["validatorEnabled"] is True
    assert low_cfg["validatorWorkers"] == 1
    assert low_cfg["validatorHardTimeoutSeconds"] == 15
    assert low_cfg["validatorStallThresholdSeconds"] == 30
    assert low_cfg["validatorCheckDelayMs"] == 0

    high_payload = {
        "host": "validator.example.com",
        "validatorWorkers": 99,
        "validatorHardTimeoutSeconds": 999,
        "validatorStallThresholdSeconds": 5000,
        "validatorCheckDelayMs": 12000,
    }
    assert _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=high_payload).returncode == 0
    high_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert high_cfg["validatorWorkers"] == 8
    assert high_cfg["validatorHardTimeoutSeconds"] == 300
    assert high_cfg["validatorStallThresholdSeconds"] == 900
    assert high_cfg["validatorCheckDelayMs"] == 5000

    # 5. Out-of-range / invalid values on disk are also clamped by get-configuration/20read
    settings_file = tmp_home / ".config" / "state" / "data" / "settings.json"
    raw_settings = json.loads(settings_file.read_text(encoding="utf-8"))
    raw_settings["validatorWorkers"] = "bad"
    raw_settings["validatorHardTimeoutSeconds"] = 9999
    raw_settings["validatorStallThresholdSeconds"] = 1
    raw_settings["validatorCheckDelayMs"] = True
    settings_file.write_text(json.dumps(raw_settings), encoding="utf-8")

    clamped_read = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert clamped_read["validatorWorkers"] == 2
    assert clamped_read["validatorHardTimeoutSeconds"] == 300
    assert clamped_read["validatorStallThresholdSeconds"] == 30
    assert clamped_read["validatorCheckDelayMs"] == 250


class _ValidatorStubServer:
    """Minimal localhost HTTP stub for /api/v1/internal/validator."""

    def __init__(self, expected_token: str = "validator-secret-token") -> None:
        self.expected_token = expected_token
        self.requests: list[dict[str, Any]] = []
        self.forced_status: int | None = None
        self._server: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    def __enter__(self) -> _ValidatorStubServer:
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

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
                if parent.forced_status is not None:
                    body = json.dumps({"detail": "Forced error"}).encode("utf-8")
                    self.send_response(parent.forced_status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if token != parent.expected_token:
                    body = json.dumps({"detail": "Forbidden"}).encode("utf-8")
                    self.send_response(403)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path != "/api/v1/internal/validator":
                    self.send_response(404)
                    self.end_headers()
                    return
                resp_payload: dict[str, Any] = {
                    "ok": True,
                    "loopState": "paused" if parsed_body.get("action") == "pause" else "running",
                    "workers": 2,
                    "lastAction": parsed_body.get("action", "status"),
                }
                if parsed_body.get("action") == "export-report":
                    fmt = parsed_body.get("reportFormat", "markdown")
                    ext = "md" if fmt == "markdown" else fmt
                    mime_types = {
                        "markdown": "text/markdown",
                        "csv": "text/csv",
                        "json": "application/json",
                    }
                    resp_payload.update(
                        {
                            "listId": parsed_body.get("listId", "all"),
                            "status": parsed_body.get("reportStatus", "failed"),
                            "format": fmt,
                            "filename": f"vrvideo-validator-report.{ext}",
                            "mimeType": mime_types.get(fmt, "text/markdown"),
                            "content": f"mock-{fmt}-report",
                            "limit": parsed_body.get("limit", 1000),
                            "offset": parsed_body.get("offset", 0),
                            "truncated": False,
                        }
                    )
                resp_bytes = json.dumps(resp_payload).encode("utf-8")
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


def _unused_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_manage_validator_online_actions_and_offline_fail_open(tmp_path: Path) -> None:
    script_path = IMAGEROOT / "actions" / "manage-validator" / "10run"
    assert b"\r\n" not in script_path.read_bytes(), "manage-validator/10run must use LF line endings"

    tmp_home, shim_dir = _setup_shim(tmp_path)
    data_dir = tmp_home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Missing token -> fail-open offline=True, exit 0
    no_token_res = _run_action(tmp_home, shim_dir, "manage-validator/10run", stdin_data={"action": "status"})
    assert no_token_res.returncode == 0
    no_token_json = json.loads(no_token_res.stdout)
    assert no_token_json["ok"] is False
    assert no_token_json["offline"] is True

    # Write internal token
    (data_dir / ".internal-token").write_text("validator-secret-token\n", encoding="utf-8")

    # 2. Missing TCP_PORT -> fail-open offline=True, exit 0
    no_port_res = _run_action(
        tmp_home,
        shim_dir,
        "manage-validator/10run",
        stdin_data={"action": "status"},
        extra_env={"TCP_PORT": ""},
    )
    assert no_port_res.returncode == 0
    no_port_json = json.loads(no_port_res.stdout)
    assert no_port_json["ok"] is False
    assert no_port_json["offline"] is True

    # 3. Unreachable port -> fail-open offline=True, exit 0
    dead_port = _unused_local_port()
    dead_res = _run_action(
        tmp_home,
        shim_dir,
        "manage-validator/10run",
        stdin_data={"action": "status"},
        extra_env={"TCP_PORT": str(dead_port)},
    )
    assert dead_res.returncode == 0
    dead_json = json.loads(dead_res.stdout)
    assert dead_json["ok"] is False
    assert dead_json["offline"] is True
    assert dead_json["error"]

    # 4. Online stub tests for all actions
    with _ValidatorStubServer(expected_token="validator-secret-token") as stub:
        # Default empty stdin -> status GET
        status_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data=None,
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert status_res.returncode == 0, status_res.stderr
        status_json = json.loads(status_res.stdout)
        assert status_json["ok"] is True
        assert status_json["offline"] is False
        assert status_json["lastAction"] == "status"

        # pause / resume / restart
        for act in ("pause", "resume", "restart"):
            res = _run_action(
                tmp_home,
                shim_dir,
                "manage-validator/10run",
                stdin_data={"action": act},
                extra_env={"TCP_PORT": str(stub.port)},
            )
            assert res.returncode == 0, res.stderr
            body = json.loads(res.stdout)
            assert body["ok"] is True
            assert body["lastAction"] == act

        # sample with maxChecks (clamped to 200) and listId
        sample_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data={"action": "sample", "maxChecks": 500, "listId": "radio-1"},
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert sample_res.returncode == 0, sample_res.stderr
        assert json.loads(sample_res.stdout)["lastAction"] == "sample"

        # recheck-failed with listId
        recheck_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data={"action": "recheck-failed", "listId": "karamoe"},
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert recheck_res.returncode == 0, recheck_res.stderr
        assert json.loads(recheck_res.stdout)["lastAction"] == "recheck-failed"

        assert len(stub.requests) == 6
        assert all(req["token"] == "validator-secret-token" for req in stub.requests)
        assert all(req["path"] == "/api/v1/internal/validator" for req in stub.requests)
        assert stub.requests[0]["method"] == "GET"
        assert stub.requests[1]["method"] == "POST"
        assert stub.requests[1]["body"] == {"action": "pause"}
        assert stub.requests[2]["body"] == {"action": "resume"}
        assert stub.requests[3]["body"] == {"action": "restart"}
        assert stub.requests[4]["body"] == {"action": "sample", "maxChecks": 200, "listId": "radio-1"}
        assert stub.requests[5]["body"] == {"action": "recheck-failed", "listId": "karamoe"}

        # 503 -> offline=True, exit 0
        stub.forced_status = 503
        unavailable_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data={"action": "status"},
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert unavailable_res.returncode == 0
        unavailable_json = json.loads(unavailable_res.stdout)
        assert unavailable_json["ok"] is False
        assert unavailable_json["offline"] is True

    # Invalid action / invalid maxChecks return ok=False cleanly
    bad_action = _run_action(tmp_home, shim_dir, "manage-validator/10run", stdin_data={"action": "bogus"})
    assert bad_action.returncode == 0
    assert json.loads(bad_action.stdout)["ok"] is False

    bad_max = _run_action(tmp_home, shim_dir, "manage-validator/10run", stdin_data={"action": "sample", "maxChecks": True})
    assert bad_max.returncode == 0
    assert json.loads(bad_max.stdout)["ok"] is False


def test_manage_validator_export_report_e2e(tmp_path: Path) -> None:
    tmp_home, shim_dir = _setup_shim(tmp_path)
    data_dir = tmp_home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Offline fail-open without token
    no_token_res = _run_action(
        tmp_home,
        shim_dir,
        "manage-validator/10run",
        stdin_data={"action": "export-report", "reportFormat": "csv", "listId": "iptv-de"},
    )
    assert no_token_res.returncode == 0
    no_token_json = json.loads(no_token_res.stdout)
    assert no_token_json["ok"] is False
    assert no_token_json["offline"] is True

    (data_dir / ".internal-token").write_text("validator-secret-token\n", encoding="utf-8")

    # 2. Online export-report forwarding and payload round-trip
    with _ValidatorStubServer(expected_token="validator-secret-token") as stub:
        csv_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data={
                "action": "export-report",
                "reportFormat": "csv",
                "reportStatus": "failed",
                "listId": "iptv-de",
                "limit": 250,
                "offset": 10,
            },
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert csv_res.returncode == 0, csv_res.stderr
        csv_json = json.loads(csv_res.stdout)
        assert csv_json["ok"] is True
        assert csv_json["offline"] is False
        assert csv_json["lastAction"] == "export-report"
        assert csv_json["format"] == "csv"
        assert csv_json["status"] == "failed"
        assert csv_json["listId"] == "iptv-de"
        assert csv_json["filename"] == "vrvideo-validator-report.csv"
        assert csv_json["mimeType"] == "text/csv"
        assert csv_json["content"] == "mock-csv-report"
        assert csv_json["limit"] == 250
        assert csv_json["offset"] == 10
        assert csv_json["truncated"] is False

        # Clamping, normalization, and falsy offset=0 preservation
        clamped_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data={
                "action": "export-report",
                "reportFormat": " JSON ",
                "reportStatus": " ALL ",
                "listId": "all",
                "limit": 99999,
                "offset": -5,
            },
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert clamped_res.returncode == 0, clamped_res.stderr
        clamped_json = json.loads(clamped_res.stdout)
        assert clamped_json["ok"] is True
        assert clamped_json["format"] == "json"
        assert clamped_json["limit"] == 5000
        assert clamped_json["offset"] == 0

        min_limit_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-validator/10run",
            stdin_data={"action": "export-report", "limit": 0},
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert min_limit_res.returncode == 0, min_limit_res.stderr
        assert json.loads(min_limit_res.stdout)["limit"] == 1

        # Validation errors must fail cleanly before calling the backend
        invalid_cases = [
            {"action": "export-report", "reportFormat": "xml"},
            {"action": "export-report", "reportFormat": 123},
            {"action": "export-report", "reportFormat": ""},
            {"action": "export-report", "reportStatus": "unknown"},
            {"action": "export-report", "reportStatus": False},
            {"action": "export-report", "limit": True},
            {"action": "export-report", "limit": "abc"},
            {"action": "export-report", "limit": 1.5},
            {"action": "export-report", "offset": False},
            {"action": "export-report", "offset": "xyz"},
            {"action": "export-report", "offset": 2.5},
        ]
        for bad_payload in invalid_cases:
            bad_res = _run_action(
                tmp_home,
                shim_dir,
                "manage-validator/10run",
                stdin_data=bad_payload,
                extra_env={"TCP_PORT": str(stub.port)},
            )
            assert bad_res.returncode == 0
            bad_json = json.loads(bad_res.stdout)
            assert bad_json["ok"] is False
            assert bad_json["offline"] is False
            assert bad_json["error"]

        assert len(stub.requests) == 3
        assert all(req["method"] == "POST" for req in stub.requests)
        assert all(req["path"] == "/api/v1/internal/validator" for req in stub.requests)
        assert all(req["token"] == "validator-secret-token" for req in stub.requests)
        assert stub.requests[0]["body"] == {
            "action": "export-report",
            "listId": "iptv-de",
            "reportFormat": "csv",
            "reportStatus": "failed",
            "limit": 250,
            "offset": 10,
        }
        assert stub.requests[1]["body"] == {
            "action": "export-report",
            "listId": "all",
            "reportFormat": "json",
            "reportStatus": "all",
            "limit": 5000,
            "offset": 0,
        }
        assert stub.requests[2]["body"] == {
            "action": "export-report",
            "limit": 1,
        }


def test_validate_input_schema_accepts_all_12_server_list_kinds(tmp_path: Path) -> None:
    schema = json.loads(
        (IMAGEROOT / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8")
    )
    validator = Draft7Validator(schema)
    expected_kinds = [
        "jellyfin",
        "plex",
        "subsonic",
        "json_catalog",
        "m3u_catalog",
        "rss_feed",
        "archive_org",
        "http_index",
        "peertube",
        "funkwhale",
        "xtream",
        "manual",
    ]
    kind_enum = schema["properties"]["serverLists"]["items"]["properties"]["kind"]["enum"]
    assert kind_enum == expected_kinds

    payload = {
        "host": "lists.example.com",
        "serverLists": [
            {
                "id": f"list-{kind.replace('_', '-')}",
                "title": f"List {kind}",
                "kind": kind,
                "baseUrl": "https://srv.example.com" if kind in ("jellyfin", "plex", "subsonic", "xtream") else None,
                "sourceUrl": "https://src.example.com/feed" if kind in ("json_catalog", "m3u_catalog", "rss_feed", "archive_org", "http_index", "peertube", "funkwhale") else None,
                "username": "alice" if kind in ("subsonic", "xtream") else "",
                "apiKey": "secret" if kind in ("jellyfin", "plex", "subsonic", "xtream") else "",
                "itemTypes": "Live,VOD" if kind == "xtream" else "Movie",
                "maxItems": 250,
            }
            for kind in expected_kinds
        ],
    }
    errors = list(validator.iter_errors(payload))
    assert not errors, [e.message for e in errors]

    tmp_home, shim_dir = _setup_shim(tmp_path)
    assert _run_action(tmp_home, shim_dir, "create-module/20initialize").returncode == 0
    val_res = _run_action(tmp_home, shim_dir, "configure-module/01hostname-validation", stdin_data=payload)
    assert val_res.returncode == 0, f"01hostname-validation failed: {val_res.stdout} {val_res.stderr}"
    cfg_res = _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=payload)
    assert cfg_res.returncode == 0, cfg_res.stderr
    read_res = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert read_res.returncode == 0, read_res.stderr
    saved_lists = json.loads(read_res.stdout)["serverLists"]
    assert [sl["kind"] for sl in saved_lists] == expected_kinds

    bad_payload = {
        "host": "lists.example.com",
        "serverLists": [{"id": "bad-kind", "title": "Bad Kind", "kind": "unknown_kind"}],
    }
    bad_res = _run_action(tmp_home, shim_dir, "configure-module/01hostname-validation", stdin_data=bad_payload)
    assert bad_res.returncode == 2
    assert json.loads(bad_res.stdout)[0]["error"] == "server_lists_invalid"


def test_webremote_security_settings_roundtrip(tmp_path: Path) -> None:
    tmp_home, shim_dir = _setup_shim(tmp_path)

    init_res = _run_action(tmp_home, shim_dir, "create-module/20initialize")
    assert init_res.returncode == 0, init_res.stderr

    # 1. Defaults returned by get-configuration
    default_read = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert default_read.returncode == 0, default_read.stderr
    default_cfg = json.loads(default_read.stdout)
    assert default_cfg["requirePinForHostControls"] is False
    assert default_cfg["enableAudienceReactions"] is True

    # 2. Schema defines both boolean fields
    schema = json.loads(
        (IMAGEROOT / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8")
    )
    props = schema["properties"]
    assert props["requirePinForHostControls"] == {"type": "boolean"}
    assert props["enableAudienceReactions"] == {"type": "boolean"}
    validator = Draft7Validator(schema)
    payload_enable = {
        "host": "security.example.com",
        "requirePinForHostControls": True,
        "enableAudienceReactions": False,
    }
    assert list(validator.iter_errors(payload_enable)) == []

    # 3. Round-trip True / False
    cfg_res = _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=payload_enable)
    assert cfg_res.returncode == 0, cfg_res.stderr
    read_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert read_cfg["requirePinForHostControls"] is True
    assert read_cfg["enableAudienceReactions"] is False

    # 4. Omitting optional toggles preserves persisted values
    keep_res = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/20configure",
        stdin_data={"host": "security.example.com"},
    )
    assert keep_res.returncode == 0, keep_res.stderr
    kept_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert kept_cfg["requirePinForHostControls"] is True
    assert kept_cfg["enableAudienceReactions"] is False

    # 5. Round-trip back to False / True
    reset_payload = {
        "host": "security.example.com",
        "requirePinForHostControls": False,
        "enableAudienceReactions": True,
    }
    assert _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=reset_payload).returncode == 0
    reset_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert reset_cfg["requirePinForHostControls"] is False
    assert reset_cfg["enableAudienceReactions"] is True


class _CacheStubServer:
    """Minimal localhost HTTP stub for /api/v1/internal/cache."""

    def __init__(self, expected_token: str = "cache-secret-token") -> None:
        self.expected_token = expected_token
        self.requests: list[dict[str, Any]] = []
        self.forced_status: int | None = None
        self._server: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    def __enter__(self) -> _CacheStubServer:
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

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
                if parent.forced_status is not None:
                    body = json.dumps({"detail": "Forced error"}).encode("utf-8")
                    self.send_response(parent.forced_status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if token != parent.expected_token:
                    body = json.dumps({"detail": "Forbidden"}).encode("utf-8")
                    self.send_response(403)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path != "/api/v1/internal/cache":
                    self.send_response(404)
                    self.end_headers()
                    return

                if method == "GET":
                    resp_payload = {
                        "ok": True,
                        "action": "status",
                        "scope": "status",
                        "transcodeBytes": 1048576,
                        "transcodeFiles": 4,
                        "resolverEntries": 28,
                        "radioCacheBytes": 524288,
                        "serverListsBytes": 262144,
                        "validatorCacheBytes": 131072,
                        "totalBytes": 1966080,
                        "cleared": {
                            "transcodeBytes": 0,
                            "transcodeFiles": 0,
                            "resolverEntries": 0,
                        },
                    }
                else:
                    scope = str(parsed_body.get("scope", "all_non_validator"))
                    cleared_transcode_bytes = 1048576 if scope in ("transcode", "all_non_validator") else 0
                    cleared_transcode_files = 4 if scope in ("transcode", "all_non_validator") else 0
                    cleared_resolver = 28 if scope in ("resolver", "all_non_validator") else 0
                    rem_transcode_bytes = 1048576 - cleared_transcode_bytes
                    rem_transcode_files = 4 - cleared_transcode_files
                    rem_resolver = 28 - cleared_resolver
                    rem_radio = 0 if scope == "all_non_validator" else 524288
                    rem_lists = 0 if scope == "all_non_validator" else 262144
                    validator_bytes = 131072
                    resp_payload = {
                        "ok": True,
                        "action": "clear",
                        "scope": scope,
                        "transcodeBytes": rem_transcode_bytes,
                        "transcodeFiles": rem_transcode_files,
                        "resolverEntries": rem_resolver,
                        "radioCacheBytes": rem_radio,
                        "serverListsBytes": rem_lists,
                        "validatorCacheBytes": validator_bytes,
                        "totalBytes": rem_transcode_bytes + rem_radio + rem_lists + validator_bytes,
                        "cleared": {
                            "transcodeBytes": cleared_transcode_bytes,
                            "transcodeFiles": cleared_transcode_files,
                            "resolverEntries": cleared_resolver,
                        },
                    }

                resp_bytes = json.dumps(resp_payload).encode("utf-8")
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


def test_manage_cache_online_actions_and_offline_fail_open(tmp_path: Path) -> None:
    script_path = IMAGEROOT / "actions" / "manage-cache" / "10run"
    assert script_path.is_file()
    raw_bytes = script_path.read_bytes()
    assert b"\r\n" not in raw_bytes, "manage-cache/10run must use LF line endings"
    assert "from __future__ import annotations" in raw_bytes.decode("utf-8")

    tmp_home, shim_dir = _setup_shim(tmp_path)
    data_dir = tmp_home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Missing token -> fail-open offline=True, exit 0
    no_token_res = _run_action(tmp_home, shim_dir, "manage-cache/10run", stdin_data={"action": "status"})
    assert no_token_res.returncode == 0
    no_token_json = json.loads(no_token_res.stdout)
    assert no_token_json["ok"] is False
    assert no_token_json["offline"] is True

    (data_dir / ".internal-token").write_text("cache-secret-token\n", encoding="utf-8")

    # 2. Missing TCP_PORT -> fail-open offline=True, exit 0
    no_port_res = _run_action(
        tmp_home,
        shim_dir,
        "manage-cache/10run",
        stdin_data={"action": "status"},
        extra_env={"TCP_PORT": ""},
    )
    assert no_port_res.returncode == 0
    no_port_json = json.loads(no_port_res.stdout)
    assert no_port_json["ok"] is False
    assert no_port_json["offline"] is True

    # 3. Unreachable port -> fail-open offline=True, exit 0
    dead_port = _unused_local_port()
    dead_res = _run_action(
        tmp_home,
        shim_dir,
        "manage-cache/10run",
        stdin_data={"action": "status"},
        extra_env={"TCP_PORT": str(dead_port)},
    )
    assert dead_res.returncode == 0
    dead_json = json.loads(dead_res.stdout)
    assert dead_json["ok"] is False
    assert dead_json["offline"] is True
    assert dead_json["error"]

    # 4. Online stub tests for status & clear with scope forwarding + token
    with _CacheStubServer(expected_token="cache-secret-token") as stub:
        # Empty stdin -> GET status
        status_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-cache/10run",
            stdin_data=None,
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert status_res.returncode == 0, status_res.stderr
        status_json = json.loads(status_res.stdout)
        assert status_json["ok"] is True
        assert status_json["offline"] is False
        assert status_json["transcodeBytes"] == 1048576
        assert status_json["transcodeFiles"] == 4
        assert status_json["resolverEntries"] == 28
        assert status_json["validatorCacheBytes"] == 131072
        assert status_json["totalBytes"] == 1966080

        # Clear with omitted scope -> defaults to all_non_validator
        clear_default_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-cache/10run",
            stdin_data={"action": "clear"},
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert clear_default_res.returncode == 0, clear_default_res.stderr
        clear_default_json = json.loads(clear_default_res.stdout)
        assert clear_default_json["ok"] is True
        assert clear_default_json["scope"] == "all_non_validator"
        assert clear_default_json["validatorCacheBytes"] == 131072
        assert clear_default_json["cleared"]["transcodeFiles"] == 4

        # Clear with explicit transcode and resolver scopes
        for scope in ("transcode", "resolver"):
            res = _run_action(
                tmp_home,
                shim_dir,
                "manage-cache/10run",
                stdin_data={"action": "clear", "scope": f" {scope.upper()} "},
                extra_env={"TCP_PORT": str(stub.port)},
            )
            assert res.returncode == 0, res.stderr
            body = json.loads(res.stdout)
            assert body["ok"] is True
            assert body["scope"] == scope

        assert len(stub.requests) == 4
        assert all(req["token"] == "cache-secret-token" for req in stub.requests)
        assert all(req["path"] == "/api/v1/internal/cache" for req in stub.requests)
        assert stub.requests[0]["method"] == "GET"
        assert stub.requests[1]["method"] == "POST"
        assert stub.requests[1]["body"] == {"action": "clear", "scope": "all_non_validator"}
        assert stub.requests[2]["body"] == {"action": "clear", "scope": "transcode"}
        assert stub.requests[3]["body"] == {"action": "clear", "scope": "resolver"}

        # 503 -> offline=True, exit 0
        stub.forced_status = 503
        unavailable_res = _run_action(
            tmp_home,
            shim_dir,
            "manage-cache/10run",
            stdin_data={"action": "status"},
            extra_env={"TCP_PORT": str(stub.port)},
        )
        assert unavailable_res.returncode == 0
        unavailable_json = json.loads(unavailable_res.stdout)
        assert unavailable_json["ok"] is False
        assert unavailable_json["offline"] is True

    # Invalid action / invalid scope return ok=False, offline=False cleanly
    for bad_payload in (
        {"action": "bogus"},
        {"action": "clear", "scope": "validator"},
        {"action": "clear", "scope": 123},
    ):
        bad_res = _run_action(tmp_home, shim_dir, "manage-cache/10run", stdin_data=bad_payload)
        assert bad_res.returncode == 0
        bad_json = json.loads(bad_res.stdout)
        assert bad_json["ok"] is False
        assert bad_json["offline"] is False
        assert bad_json["error"]


def test_program_mixer_settings_roundtrip_and_clamping(tmp_path: Path) -> None:
    tmp_home, shim_dir = _setup_shim(tmp_path)

    init_res = _run_action(tmp_home, shim_dir, "create-module/20initialize")
    assert init_res.returncode == 0, init_res.stderr

    # 1. Defaults returned by get-configuration before explicit mixer settings
    default_read = _run_action(tmp_home, shim_dir, "get-configuration/20read")
    assert default_read.returncode == 0, default_read.stderr
    default_cfg = json.loads(default_read.stdout)
    assert default_cfg["enableProgramMixer"] is True
    assert default_cfg["maxProgramMixerRooms"] == 2

    # 2. Schema defines both fields with expected draft-07 bounds
    schema = json.loads(
        (IMAGEROOT / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8")
    )
    props = schema["properties"]
    assert props["enableProgramMixer"] == {"type": "boolean"}
    assert props["maxProgramMixerRooms"] == {"type": "integer", "minimum": 1, "maximum": 4}
    validator = Draft7Validator(schema)
    assert list(validator.iter_errors({"host": "mixer.example.com", "enableProgramMixer": False, "maxProgramMixerRooms": 4})) == []
    assert list(validator.iter_errors({"host": "mixer.example.com", "maxProgramMixerRooms": 0}))
    assert list(validator.iter_errors({"host": "mixer.example.com", "maxProgramMixerRooms": 9}))

    # 3. Valid round-trip (False / 4) and preservation when omitted
    valid_payload = {
        "host": "mixer.example.com",
        "enableProgramMixer": False,
        "maxProgramMixerRooms": 4,
    }
    cfg_res = _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=valid_payload)
    assert cfg_res.returncode == 0, cfg_res.stderr
    read_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert read_cfg["enableProgramMixer"] is False
    assert read_cfg["maxProgramMixerRooms"] == 4

    keep_res = _run_action(
        tmp_home,
        shim_dir,
        "configure-module/20configure",
        stdin_data={"host": "mixer.example.com"},
    )
    assert keep_res.returncode == 0, keep_res.stderr
    kept_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert kept_cfg["enableProgramMixer"] is False
    assert kept_cfg["maxProgramMixerRooms"] == 4

    # 4. Out-of-range values are clamped low (0 -> 1) and high (9 -> 4) on configure
    low_payload = {
        "host": "mixer.example.com",
        "enableProgramMixer": True,
        "maxProgramMixerRooms": 0,
    }
    assert _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=low_payload).returncode == 0
    low_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert low_cfg["enableProgramMixer"] is True
    assert low_cfg["maxProgramMixerRooms"] == 1

    high_payload = {
        "host": "mixer.example.com",
        "maxProgramMixerRooms": 9,
    }
    assert _run_action(tmp_home, shim_dir, "configure-module/20configure", stdin_data=high_payload).returncode == 0
    high_cfg = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
    assert high_cfg["enableProgramMixer"] is True
    assert high_cfg["maxProgramMixerRooms"] == 4

    # 5. Out-of-range / invalid values on disk are also clamped by get-configuration/20read
    settings_file = tmp_home / ".config" / "state" / "data" / "settings.json"
    for raw_val, expected in ((0, 1), (9, 4), ("bad", 2), (True, 2)):
        raw_settings = json.loads(settings_file.read_text(encoding="utf-8"))
        raw_settings["maxProgramMixerRooms"] = raw_val
        settings_file.write_text(json.dumps(raw_settings), encoding="utf-8")
        clamped_read = json.loads(_run_action(tmp_home, shim_dir, "get-configuration/20read").stdout)
        assert clamped_read["maxProgramMixerRooms"] == expected
