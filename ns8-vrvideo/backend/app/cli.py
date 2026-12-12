from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from .store import StateStore
from .updater import YtdlpUpdater


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("Usage: python -m app.cli <update-ytdlp|version|validate-state>", file=sys.stderr)
        return 2

    cmd = args[0]
    data_dir = Path(os.environ.get("VRVIDEO_DATA_DIR", "/data/state"))
    ytdlp_dir = Path(os.environ.get("VRVIDEO_YTDLP_DIR", "/data/ytdlp"))

    if cmd == "update-ytdlp":
        updater = YtdlpUpdater(ytdlp_dir)
        result = asyncio.run(updater.update_now())
        print(
            json.dumps(
                {
                    "ok": result.ok,
                    "previousVersion": result.previous_version,
                    "currentVersion": result.current_version,
                    "checkedAt": result.checked_at,
                    "message": result.message,
                }
            )
        )
        return 0 if result.ok else 1

    if cmd == "version":
        updater = YtdlpUpdater(ytdlp_dir)
        print(json.dumps({"ytdlpVersion": updater.detect_version_sync()}))
        return 0

    if cmd == "validate-state":
        store = StateStore(data_dir)
        settings = store.load_settings()
        playlists = store.load_playlist_sources()
        print(
            json.dumps(
                {
                    "ok": True,
                    "playlistCount": len(playlists),
                    "relayEnabled": settings.relayEnabled,
                }
            )
        )
        return 0

    print(f"Unknown command: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
