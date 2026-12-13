import ast
import json
from pathlib import Path

NS8_ROOT = Path(__file__).resolve().parents[2]
IMAGEROOT = NS8_ROOT / "imageroot"
UI_ROOT = NS8_ROOT / "ui"


def _iter_source_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        yield path


def test_never_overrides_core_get_status() -> None:
    assert not (IMAGEROOT / "actions" / "get-status").exists()


def test_every_set_env_script_calls_dump_env() -> None:
    for path in _iter_source_files(IMAGEROOT / "actions"):
        text = path.read_text(encoding="utf-8")
        if "agent.set_env(" in text:
            assert "agent.dump_env()" in text, f"{path} calls agent.set_env without agent.dump_env()"


def test_all_python_imageroot_scripts_compile() -> None:
    python_files = list((IMAGEROOT / "pypkg").glob("*.py"))
    for path in list(_iter_source_files(IMAGEROOT / "actions")) + list(_iter_source_files(IMAGEROOT / "update-module.d")):
        first_line = path.read_text(encoding="utf-8").splitlines()[0]
        if "python" in first_line:
            python_files.append(path)
    assert len(python_files) >= 10
    for py_file in python_files:
        ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))


def test_systemd_unit_uses_localhost_binding_and_pull_missing() -> None:
    unit = (IMAGEROOT / "systemd" / "user" / "vrvideo.service").read_text(encoding="utf-8")
    assert "--pull=always" not in unit
    assert "--pull=missing" in unit
    assert "127.0.0.1:${TCP_PORT}:8080" in unit
    assert "EnvironmentFile=%E/state/environment" in unit
    assert "WorkingDirectory=%E/state" in unit
    assert "%E/state/data:/data/state:Z" in unit
    assert "%E/state/ytdlp:/data/ytdlp:Z" in unit
    assert "%S/state" not in unit


def test_backup_restore_clone_files_exist() -> None:
    required = [
        IMAGEROOT / "etc" / "state-include.conf",
        IMAGEROOT / "bin" / "module-dump-state",
        IMAGEROOT / "bin" / "module-cleanup-state",
        IMAGEROOT / "actions" / "restore-module" / "06copyenv",
        IMAGEROOT / "actions" / "restore-module" / "50configure",
        IMAGEROOT / "actions" / "clone-module" / "50configure",
        IMAGEROOT / "actions" / "configure-module" / "01hostname-validation",
        IMAGEROOT / "actions" / "configure-module" / "validate-input.json",
        IMAGEROOT / "update-module.d" / "20pull_images",
        IMAGEROOT / "update-module.d" / "30restart",
        UI_ROOT / "public" / "index.html",
        UI_ROOT / "src" / "store" / "index.js",
        UI_ROOT / "src" / "router" / "index.js",
    ]
    for path in required:
        assert path.exists(), f"Missing required NS8 file: {path}"


def test_no_unprivileged_redis_writes_in_actions() -> None:
    for path in _iter_source_files(IMAGEROOT / "actions"):
        content = path.read_text(encoding="utf-8")
        assert "rdb.set(" not in content, f"{path} writes to unprivileged Redis connection"


def test_cockpit_views_handle_task_aborts() -> None:
    for view in list((UI_ROOT / "src" / "views").glob("*.vue")) + [UI_ROOT / "src" / "App.vue"]:
        content = view.read_text(encoding="utf-8")
        if "createModuleTaskForApp(" in content or "createClusterTaskForApp(" in content:
            assert "-aborted-${eventId}" in content, f"{view} missing -aborted- listener"
            assert "this.core.$root.$once(" in content, f"{view} must listen on this.core.$root.$once"
            assert "this.$root.$once(" not in content, f"{view} listens on iframe $root instead of core.$root"
            assert "mapState" in content, f"{view} missing Vuex mapState for instanceName/core"


def test_cockpit_ui_uses_official_ns8_core_shell_and_axios() -> None:
    index_html = (UI_ROOT / "public" / "index.html").read_text(encoding="utf-8")
    assert '/cluster-admin/css/core.css' in index_html
    assert 'id="ns8-app"' in index_html

    main_js = (UI_ROOT / "src" / "main.js").read_text(encoding="utf-8")
    assert "VueAxios" in main_js and "axios" in main_js
    assert "Filters" in main_js
    assert "carbon-components/css/carbon-components" not in main_js
    assert '$mount("#ns8-app")' in main_js

    app_vue = (UI_ROOT / "src" / "App.vue").read_text(encoding="utf-8")
    assert "window.parent.location.hash" in app_vue
    assert "<AppSideMenu" in app_vue
    assert "<AppMobileSideMenu" in app_vue
    assert '"changeRoute"' in app_vue

    assert (UI_ROOT / "src" / "components" / "AppSideMenu.vue").exists()
    assert (UI_ROOT / "src" / "components" / "AppMobileSideMenu.vue").exists()
    assert (UI_ROOT / "src" / "views" / "About.vue").exists()


def test_dockerfile_strips_crlf_and_sets_executable_bits() -> None:
    dockerfile = (NS8_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "sed -i 's/\\r$//'" in dockerfile
    assert "chmod +x /imageroot/actions/*/[0-9]*" in dockerfile
    assert "org.nethserver.images" in dockerfile
    assert 'org.nethserver.rootfull="0"' in dockerfile


def test_cockpit_ui_i18n_and_notification_rules() -> None:
    required_keys = [
        ("action", "list-installed-modules"),
        ("task", "cannot_create_task"),
        ("error", "cannot_retrieve_installed_modules"),
        ("error", "cannot_retrieve_module_info"),
    ]
    for locale in ("en", "de"):
        data = json.loads((UI_ROOT / "public" / "i18n" / locale / "translation.json").read_text(encoding="utf-8"))
        for section, key in required_keys:
            assert key in data.get(section, {}), f"Missing {section}.{key} in {locale} translation"

    for vue_or_js in (UI_ROOT / "src").rglob("*"):
        if vue_or_js.is_file() and vue_or_js.suffix in (".vue", ".js", ".ts"):
            content = vue_or_js.read_text(encoding="utf-8")
            assert "createSuccessNotificationForApp" not in content

    logo = UI_ROOT / "src" / "assets" / "module_default_logo.png"
    assert logo.exists(), "Missing 256x256 PNG logo at ui/src/assets/module_default_logo.png"
    assert logo.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
