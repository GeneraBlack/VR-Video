from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

from .models import utc_now_iso

try:
    import fcntl
except ImportError:  # Windows local test environment
    fcntl = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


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
        self._cached_version_mtime: float = -1.0
        self._cached_version_value: str = ""
        self.last_checked_at: str = ""
        self.last_status: str = "uninitialized"
        self._load_persisted_state()
        self.current_version: str = self.detect_version_sync()

    def ensure_dir(self) -> None:
        self.ytdlp_dir.mkdir(parents=True, exist_ok=True)

    def build_ytdlp_command(self, args: list[str]) -> tuple[list[str], dict[str, str]]:
        env = os.environ.copy()
        effective_args = list(args)
        if "--no-check-certificates" not in effective_args and "--no-check-certificate" not in effective_args:
            if "--" in effective_args:
                idx = effective_args.index("--")
                effective_args.insert(idx, "--no-check-certificates")
            else:
                effective_args.insert(0, "--no-check-certificates")
        if (self.site_dir / "yt_dlp").exists():
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{self.site_dir}{os.pathsep}{existing_pp}" if existing_pp else str(self.site_dir)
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
