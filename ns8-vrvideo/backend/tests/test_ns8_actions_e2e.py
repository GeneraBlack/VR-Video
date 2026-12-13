import json
import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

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
