#!/usr/bin/env python3
"""Build a VCC/VPM package archive (.zip) and repository manifest (index.json)."""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = REPO_ROOT / "packages" / "com.vrvideo.player"


def build_vpm_repo(
    output_dir: Path,
    repo_url: str,
    repo_name: str = "VR-Video Official VPM Repository",
    repo_id: str = "com.vrvideo.vpm",
) -> dict:
    pkg_json_path = PACKAGE_DIR / "package.json"
    pkg_meta = json.loads(pkg_json_path.read_text(encoding="utf-8"))
    pkg_name = pkg_meta["name"]
    pkg_version = pkg_meta["version"]

    output_dir.mkdir(parents=True, exist_ok=True)
    zip_name = f"{pkg_name}-{pkg_version}.zip"
    zip_path = output_dir / zip_name

    # Deterministic zip creation
    all_files = sorted(
        p for p in PACKAGE_DIR.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    )
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in all_files:
            arcname = file_path.relative_to(PACKAGE_DIR).as_posix()
            zf.write(file_path, arcname)

    sha256_hash = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    clean_repo_url = repo_url.rstrip("/")

    pkg_entry = dict(pkg_meta)
    pkg_entry["url"] = f"{clean_repo_url}/{zip_name}"
    pkg_entry["zipSHA256"] = sha256_hash

    index = {
        "name": repo_name,
        "author": pkg_meta.get("author", {}).get("name", "VR-Video Project"),
        "url": f"{clean_repo_url}/index.json",
        "id": repo_id,
        "packages": {
            pkg_name: {
                "versions": {
                    pkg_version: pkg_entry,
                }
            }
        },
    }

    index_path = output_dir / "index.json"
    index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description="Build VPM zip archive and VCC index.json.")
    parser.add_argument("--output", default=str(REPO_ROOT / "dist" / "vpm"))
    parser.add_argument("--repo-url", default="https://generablack.github.io/VR-Video")
    args = parser.parse_args()

    index = build_vpm_repo(Path(args.output), args.repo_url)
    print(json.dumps({"ok": True, "packages": list(index["packages"].keys()), "output": args.output}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
