from __future__ import annotations

import asyncio
import logging
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .models import utc_now_iso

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

    Priority for invoking yt-dlp:
    1. Updated standalone package in `<ytdlp_dir>/site` (installed via pip --target)
    2. Bundled `yt-dlp` executable / Python module in the container image
    """

    def __init__(self, ytdlp_dir: Path) -> None:
        self.ytdlp_dir = ytdlp_dir
        self.site_dir = ytdlp_dir / "site"
        self.ytdlp_dir.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()
        self.last_checked_at: str = ""
        self.last_status: str = "uninitialized"
        self.current_version: str = self.detect_version_sync()

    def build_ytdlp_command(self, args: list[str]) -> tuple[list[str], dict[str, str]]:
        env = os.environ.copy()
        if (self.site_dir / "yt_dlp").exists():
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{self.site_dir}{os.pathsep}{existing_pp}" if existing_pp else str(self.site_dir)
            )
            return [sys.executable, "-m", "yt_dlp", *args], env
        exe = shutil.which("yt-dlp")
        if exe:
            return [exe, *args], env
        return [sys.executable, "-m", "yt_dlp", *args], env

    def detect_version_sync(self) -> str:
        """Read yt-dlp version directly from Python module without spawning a subprocess."""
        version_file = self.site_dir / "yt_dlp" / "version.py"
        if version_file.exists():
            parsed = self._parse_version_file(version_file)
            if parsed:
                return parsed
        try:
            import yt_dlp.version  # type: ignore

            return str(getattr(yt_dlp.version, "__version__", "unknown"))
        except Exception:
            return "unknown"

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
        """Upgrade yt-dlp into the persistent site directory safely and atomically."""
        async with self._lock:
            prev = self.detect_version_sync()
            staging_dir = self.ytdlp_dir / "site-staging"
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            staging_dir.mkdir(parents=True, exist_ok=True)

            cmd = [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--no-deps",
                "--upgrade",
                "--target",
                str(staging_dir),
                "yt-dlp",
            ]
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180.0)
                if proc.returncode != 0:
                    err_text = stderr.decode("utf-8", errors="replace").strip()[-400:]
                    self.last_checked_at = utc_now_iso()
                    self.last_status = f"error: {err_text}"
                    shutil.rmtree(staging_dir, ignore_errors=True)
                    return UpdateResult(
                        ok=False,
                        previous_version=prev,
                        current_version=prev,
                        checked_at=self.last_checked_at,
                        message=f"yt-dlp upgrade failed: {err_text}",
                    )

                # Atomic directory swap
                backup_dir = self.ytdlp_dir / "site-prev"
                if backup_dir.exists():
                    shutil.rmtree(backup_dir, ignore_errors=True)
                if self.site_dir.exists():
                    self.site_dir.rename(backup_dir)
                staging_dir.rename(self.site_dir)
                shutil.rmtree(backup_dir, ignore_errors=True)

                curr = self.detect_version_sync()
                self.current_version = curr
                self.last_checked_at = utc_now_iso()
                self.last_status = "updated" if curr != prev else "up-to-date"
                logger.info("yt-dlp update check complete: %s -> %s", prev, curr)
                return UpdateResult(
                    ok=True,
                    previous_version=prev,
                    current_version=curr,
                    checked_at=self.last_checked_at,
                    message=self.last_status,
                )
            except Exception as exc:
                shutil.rmtree(staging_dir, ignore_errors=True)
                self.last_checked_at = utc_now_iso()
                self.last_status = f"error: {exc}"
                return UpdateResult(
                    ok=False,
                    previous_version=prev,
                    current_version=prev,
                    checked_at=self.last_checked_at,
                    message=str(exc),
                )
