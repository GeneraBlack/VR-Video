from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from .models import utc_now_iso

try:
    import fcntl
except ImportError:  # Windows local test environment
    fcntl = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

MIN_RAM_DISK_FREE_BYTES = 150 * 1024 * 1024
DEFAULT_RAM_SITE_DIR_NAME = "vrvideo-ytdlp-site"
DEFAULT_POSIX_XDG_CACHE_HOME = "/tmp/ytdlp-cache"
LEGACY_DISK_XDG_CACHE_HOME = "/data/ytdlp/.cache"
_NATIVE_EXTENSION_SUFFIXES: frozenset[str] = frozenset({".so", ".pyd", ".dll"})


def _is_native_extension_file(path: Path) -> bool:
    """Return True if path's filename indicates a compiled shared library (.so/.pyd/.dll)."""
    suffixes = [s.lower() for s in path.suffixes]
    if not suffixes:
        return False
    if suffixes[-1] in _NATIVE_EXTENSION_SUFFIXES:
        return True
    if ".so" in suffixes:
        return True
    return False


def _entry_contains_native_extension(path: Path) -> bool:
    """Return True if path is a .so/.pyd/.dll file or a directory containing any."""
    try:
        if path.is_dir():
            for _root, _dirs, files in os.walk(path):
                for fname in files:
                    if _is_native_extension_file(Path(fname)):
                        return True
            return False
        if path.is_file() or path.is_symlink():
            return _is_native_extension_file(path)
    except OSError:
        return False
    return False


def _mirror_pure_python_site(src_dir: Path, staging_dir: Path) -> tuple[int, int]:
    """Selectively mirror only pure-Python top-level entries from src_dir into staging_dir.

    Skips `__pycache__`, any top-level entry containing native binaries (`.so`/`.pyd`/`.dll`),
    and `brotli.py` whenever a `_brotli*` native extension is present in `src_dir`, so `noexec`
    RAM disks (`/tmp`) never break native extensions supplied by system `site-packages`.
    """
    staging_dir.mkdir(parents=True, exist_ok=True)
    entries = list(src_dir.iterdir())
    has_native_brotli = any(
        entry.name.lower().startswith("_brotli") and _entry_contains_native_extension(entry)
        for entry in entries
    )

    copied = 0
    skipped_native = 0
    for entry in entries:
        name = entry.name
        if name == "__pycache__":
            continue
        if _entry_contains_native_extension(entry):
            skipped_native += 1
            continue
        if has_native_brotli and name.lower() == "brotli.py":
            skipped_native += 1
            continue

        dest = staging_dir / name
        if entry.is_dir():
            shutil.copytree(entry, dest, symlinks=False)
        elif entry.is_file():
            shutil.copy2(entry, dest)
        else:
            continue
        copied += 1

    return copied, skipped_native


@dataclass
class UpdateResult:
    ok: bool
    previous_version: str
    current_version: str
    checked_at: str
    message: str


class YtdlpUpdater:
    """Manages runtime auto-updates of yt-dlp into a persistent directory.

    Uses cross-process flock coordination (on Linux/NS8), unique versioned install
    directories swapped atomically via symlink, and mtime-cached version detection.
    """

    def __init__(self, ytdlp_dir: Path) -> None:
        self.ytdlp_dir = ytdlp_dir
        self.site_dir = ytdlp_dir / "site"
        self.state_file = ytdlp_dir / "updater-state.json"
        self.lock_file = ytdlp_dir / ".update.lock"
        self._lock = asyncio.Lock()
        self._ram_site_dir: Path | None = None
        self._cached_version_mtime: float = -1.0
        self._cached_version_value: str = ""
        self.last_checked_at: str = ""
        self.last_status: str = "uninitialized"
        self._load_persisted_state()
        self.current_version: str = self.detect_version_sync()

    def ensure_dir(self) -> None:
        self.ytdlp_dir.mkdir(parents=True, exist_ok=True)

    def sync_site_to_ram_cache(self, ram_root: Path | None = None) -> Path | None:
        """Atomically mirror `self.site_dir` into a RAM-disk directory to avoid host disk I/O stalls.

        Fails open cleanly (returns None and falls back to `self.site_dir`) if the source site
        package does not exist, free space is below 150 MB, or any filesystem error occurs.
        """
        if not (self.site_dir / "yt_dlp").exists():
            return None

        if ram_root is not None:
            target_dir = Path(ram_root)
        elif self._ram_site_dir is not None:
            target_dir = self._ram_site_dir
        elif os.name != "nt":
            target_dir = Path(tempfile.gettempdir()) / DEFAULT_RAM_SITE_DIR_NAME
        else:
            return None

        staging_dir: Path | None = None
        tmp_link: Path | None = None
        try:
            parent_dir = target_dir.parent
            parent_dir.mkdir(parents=True, exist_ok=True)
            usage = shutil.disk_usage(parent_dir)
            if usage.free < MIN_RAM_DISK_FREE_BYTES:
                logger.warning(
                    "Skipping yt-dlp RAM-disk mirror to %s: only %.1f MB free (< 150 MB).",
                    target_dir,
                    usage.free / (1024 * 1024),
                )
                return None

            src_dir = self.site_dir.resolve()
            copied_count = 0
            skipped_native_count = 0
            if os.name != "nt":
                staging_dir = parent_dir / f".{target_dir.name}-rel-{uuid.uuid4().hex[:8]}"
                copied_count, skipped_native_count = _mirror_pure_python_site(src_dir, staging_dir)
                if not (staging_dir / "yt_dlp").exists():
                    raise OSError("Staged RAM-disk mirror is missing yt_dlp package.")

                old_resolved: Path | None = None
                if target_dir.is_symlink():
                    try:
                        old_resolved = target_dir.resolve()
                    except OSError:
                        old_resolved = None
                elif target_dir.exists():
                    legacy = parent_dir / f".{target_dir.name}-old-{uuid.uuid4().hex[:8]}"
                    target_dir.rename(legacy)
                    old_resolved = legacy

                tmp_link = parent_dir / f".{target_dir.name}-link-{uuid.uuid4().hex[:8]}"
                os.symlink(staging_dir.name, tmp_link)
                os.replace(tmp_link, target_dir)
                tmp_link = None
                staging_dir = None

                if old_resolved is not None and old_resolved != src_dir and old_resolved.exists():
                    shutil.rmtree(old_resolved, ignore_errors=True)
            else:
                staging_dir = parent_dir / f".{target_dir.name}-stage-{uuid.uuid4().hex[:8]}"
                copied_count, skipped_native_count = _mirror_pure_python_site(src_dir, staging_dir)
                if not (staging_dir / "yt_dlp").exists():
                    raise OSError("Staged RAM-disk mirror is missing yt_dlp package.")

                backup_dir = parent_dir / f".{target_dir.name}-old-{uuid.uuid4().hex[:8]}"
                moved_old = False
                try:
                    if target_dir.exists():
                        target_dir.rename(backup_dir)
                        moved_old = True
                    staging_dir.rename(target_dir)
                    staging_dir = None
                except Exception:
                    if moved_old and backup_dir.exists() and not target_dir.exists():
                        try:
                            backup_dir.rename(target_dir)
                        except OSError:
                            pass
                    raise
                if moved_old and backup_dir.exists():
                    shutil.rmtree(backup_dir, ignore_errors=True)

            self._ram_site_dir = target_dir
            logger.info(
                "Mirrored yt-dlp pure-Python site to RAM cache: %s (copied=%d, skipped_native=%d)",
                target_dir,
                copied_count,
                skipped_native_count,
            )
            return target_dir
        except Exception as exc:
            logger.warning(
                "Failed to mirror yt-dlp site to RAM cache (falling back to %s): %s",
                self.site_dir,
                exc,
            )
            if tmp_link is not None:
                try:
                    tmp_link.unlink(missing_ok=True)
                except OSError:
                    pass
            if staging_dir is not None and staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            if self._ram_site_dir is not None and not (self._ram_site_dir / "yt_dlp").exists():
                self._ram_site_dir = None
            return None

    def build_ytdlp_command(self, args: list[str]) -> tuple[list[str], dict[str, str]]:
        env = os.environ.copy()
        xdg_cache = (env.get("XDG_CACHE_HOME") or "").strip()
        if xdg_cache.rstrip("/") == LEGACY_DISK_XDG_CACHE_HOME or (os.name != "nt" and not xdg_cache):
            env["XDG_CACHE_HOME"] = DEFAULT_POSIX_XDG_CACHE_HOME

        effective_args = list(args)
        if "--no-check-certificates" not in effective_args and "--no-check-certificate" not in effective_args:
            if "--" in effective_args:
                idx = effective_args.index("--")
                effective_args.insert(idx, "--no-check-certificates")
            else:
                effective_args.insert(0, "--no-check-certificates")

        active_site_dir: Path | None = None
        if self._ram_site_dir is not None and (self._ram_site_dir / "yt_dlp").exists():
            active_site_dir = self._ram_site_dir
        elif (self.site_dir / "yt_dlp").exists():
            active_site_dir = self.site_dir

        if active_site_dir is not None:
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{active_site_dir}{os.pathsep}{existing_pp}" if existing_pp else str(active_site_dir)
            )
            return [sys.executable, "-m", "yt_dlp", *effective_args], env
        exe = shutil.which("yt-dlp")
        if exe:
            return [exe, *effective_args], env
        return [sys.executable, "-m", "yt_dlp", *effective_args], env

    def detect_version_sync(self) -> str:
        """Read yt-dlp version with mtime caching to avoid disk reads on every HTTP request."""
        version_file = self.site_dir / "yt_dlp" / "version.py"
        try:
            if version_file.exists():
                mtime = version_file.stat().st_mtime
                if mtime == self._cached_version_mtime and self._cached_version_value:
                    return self._cached_version_value
                parsed = self._parse_version_file(version_file)
                if parsed:
                    self._cached_version_mtime = mtime
                    self._cached_version_value = parsed
                    self.current_version = parsed
                    return parsed
        except OSError:
            pass

        if self._cached_version_mtime == 0.0 and self._cached_version_value:
            return self._cached_version_value

        try:
            import yt_dlp.version  # type: ignore

            val = str(getattr(yt_dlp.version, "__version__", "unknown"))
            self._cached_version_mtime = 0.0
            self._cached_version_value = val
            self.current_version = val
            return val
        except Exception:
            return "unknown"

    def refresh_persisted_state(self) -> None:
        self._load_persisted_state()

    def _load_persisted_state(self) -> None:
        try:
            if not self.state_file.exists():
                return
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            self.last_checked_at = str(data.get("lastCheckedAt") or "")
            self.last_status = str(data.get("lastStatus") or "uninitialized")
        except (OSError, ValueError):
            pass

    def _save_persisted_state(self) -> None:
        tmp = self.ytdlp_dir / f".state-{uuid.uuid4().hex}.tmp"
        payload = {
            "lastCheckedAt": self.last_checked_at,
            "lastStatus": self.last_status,
            "currentVersion": self.current_version,
        }
        try:
            self.ensure_dir()
            tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, self.state_file)
        except OSError:
            if tmp.exists():
                tmp.unlink(missing_ok=True)

    @staticmethod
    def _parse_version_file(path: Path) -> str | None:
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("__version__"):
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        return parts[1].strip().strip("'\"")
        except OSError:
            return None
        return None

    async def update_now(self) -> UpdateResult:
        """Upgrade yt-dlp into a versioned directory and swap atomically."""
        async with self._lock:
            lock_fd = None
            try:
                self.ensure_dir()
                if fcntl is not None:
                    lock_fd = open(self.lock_file, "a+", encoding="utf-8")
                    await asyncio.to_thread(fcntl.flock, lock_fd.fileno(), fcntl.LOCK_EX)

                prev = self.detect_version_sync()
                release_dir = self.ytdlp_dir / f"release-{uuid.uuid4().hex[:12]}"
                release_dir.mkdir(parents=True, exist_ok=True)

                cmd = [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--no-cache-dir",
                    "--upgrade",
                    "--target",
                    str(release_dir),
                    "yt-dlp[default]",
                ]
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180.0)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    proc.kill()
                    await proc.wait()
                    shutil.rmtree(release_dir, ignore_errors=True)
                    raise

                if proc.returncode != 0:
                    err_text = stderr.decode("utf-8", errors="replace").strip()[-300:]
                    self.last_checked_at = utc_now_iso()
                    self.last_status = f"error: {err_text}"
                    self._save_persisted_state()
                    shutil.rmtree(release_dir, ignore_errors=True)
                    return UpdateResult(
                        ok=False,
                        previous_version=prev,
                        current_version=prev,
                        checked_at=self.last_checked_at,
                        message="yt-dlp upgrade failed.",
                    )

                old_target = self._swap_site_dir(release_dir)
                self._cached_version_mtime = -1.0
                curr = self.detect_version_sync()
                self.current_version = curr
                self.last_checked_at = utc_now_iso()
                self.last_status = "updated" if curr != prev else "up-to-date"
                self._save_persisted_state()

                if old_target is not None and old_target != release_dir and old_target.exists():
                    shutil.rmtree(old_target, ignore_errors=True)

                await asyncio.to_thread(self.sync_site_to_ram_cache)

                logger.info("yt-dlp update check complete: %s -> %s", prev, curr)
                return UpdateResult(
                    ok=True,
                    previous_version=prev,
                    current_version=curr,
                    checked_at=self.last_checked_at,
                    message=self.last_status,
                )
            except Exception as exc:
                self.last_checked_at = utc_now_iso()
                self.last_status = f"error: {exc}"
                self._save_persisted_state()
                return UpdateResult(
                    ok=False,
                    previous_version=self.current_version,
                    current_version=self.current_version,
                    checked_at=self.last_checked_at,
                    message="yt-dlp upgrade failed.",
                )
            finally:
                if lock_fd is not None:
                    try:
                        if fcntl is not None:
                            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
                    finally:
                        lock_fd.close()

    def _swap_site_dir(self, release_dir: Path) -> Path | None:
        """Atomically repoint `site` symlink on POSIX; safe swap with rollback on Windows."""
        old_resolved: Path | None = None
        if self.site_dir.is_symlink():
            try:
                old_resolved = self.site_dir.resolve()
            except OSError:
                old_resolved = None

        if os.name != "nt":
            tmp_link = self.ytdlp_dir / f".site-link-{uuid.uuid4().hex[:8]}"
            os.symlink(release_dir.name, tmp_link)
            if self.site_dir.exists() and not self.site_dir.is_symlink():
                # Migrate legacy plain directory once
                legacy = self.ytdlp_dir / f"legacy-{uuid.uuid4().hex[:8]}"
                self.site_dir.rename(legacy)
                old_resolved = legacy
            os.replace(tmp_link, self.site_dir)
            return old_resolved

        backup = self.ytdlp_dir / f"backup-{uuid.uuid4().hex[:8]}"
        moved_old = False
        try:
            if self.site_dir.exists():
                self.site_dir.rename(backup)
                moved_old = True
            release_dir.rename(self.site_dir)
            return backup if moved_old else None
        except Exception:
            if moved_old and backup.exists() and not self.site_dir.exists():
                backup.rename(self.site_dir)
            raise
