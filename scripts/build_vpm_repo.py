#!/usr/bin/env python3
"""Build a VCC/VPM package archive (.zip), multi-version index.json, and Dark-Studio index.html."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = REPO_ROOT / "packages" / "com.vrvideo.player"

DEFAULT_REPO_URL = "https://generablack.github.io/VR-Video"
DEFAULT_REPO_NAME = "VR-Video Official VPM Repository"
DEFAULT_REPO_ID = "com.vrvideo.vpm"
DEFAULT_GITHUB_URL = "https://github.com/GeneraBlack/VR-Video"
DEFAULT_SHOWCASE_WORLD_URL = "https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7"

_SEMVER_RE = re.compile(
    r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)


def _semver_sort_key(version: str) -> tuple[int, tuple[int, int, int], int, tuple[tuple[int, int | str], ...], str]:
    """Return a deterministic sort key so newer SemVer versions sort higher."""
    match = _SEMVER_RE.match(version.strip())
    if not match:
        return (0, (0, 0, 0), 0, (), version)
    major = int(match.group(1) or 0)
    minor = int(match.group(2) or 0)
    patch = int(match.group(3) or 0)
    prerelease = match.group(4)
    if prerelease is None:
        return (1, (major, minor, patch), 1, (), version)
    pre_parts: list[tuple[int, int | str]] = []
    for part in prerelease.split("."):
        if part.isdigit():
            pre_parts.append((0, int(part)))
        else:
            pre_parts.append((1, part))
    return (1, (major, minor, patch), 0, tuple(pre_parts), version)


def _safe_href(url: str, *, allow_vcc: bool = False) -> str:
    """Allow only safe URL schemes (http/https/relative, or vcc:// when explicitly enabled)."""
    candidate = (url or "").strip()
    if not candidate:
        return "#"
    lower = candidate.lower()
    if lower.startswith(("https://", "http://")):
        return candidate
    if allow_vcc and lower.startswith("vcc://"):
        return candidate
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", candidate) and not candidate.startswith("//"):
        return candidate
    return "#"


def load_existing_index(existing_index_path: str | Path | None) -> dict[str, Any]:
    """Load an existing VPM index.json from a local file path or HTTP(S) URL.

    Always fails open: returns an empty dict on missing file, 404, network error,
    or malformed JSON so fresh builds and first-time GitHub Pages deploys succeed.
    """
    if existing_index_path is None:
        return {}
    raw_source = str(existing_index_path).strip()
    if not raw_source:
        return {}

    try:
        if raw_source.lower().startswith(("http://", "https://")):
            req = urllib.request.Request(
                raw_source,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "VR-Video-VPM-Builder/2.7",
                },
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                payload = resp.read().decode("utf-8")
        else:
            local_path = Path(raw_source)
            if not local_path.is_file():
                return {}
            payload = local_path.read_text(encoding="utf-8")

        data = json.loads(payload)
        if not isinstance(data, dict):
            return {}
        return data
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(
            f"[vpm] info: skipping existing index '{raw_source}' (fail-open): {exc}",
            file=sys.stderr,
        )
        return {}


def _merge_packages(
    existing_index: dict[str, Any],
    pkg_name: str,
    pkg_version: str,
    pkg_entry: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Merge existing packages/versions while inserting or updating the current package version."""
    merged_packages: dict[str, dict[str, Any]] = {}

    existing_packages = existing_index.get("packages")
    if isinstance(existing_packages, dict):
        for existing_pkg_name, existing_pkg_body in existing_packages.items():
            if not isinstance(existing_pkg_name, str) or not isinstance(existing_pkg_body, dict):
                continue
            raw_versions = existing_pkg_body.get("versions")
            if not isinstance(raw_versions, dict):
                continue
            clean_versions: dict[str, Any] = {}
            for ver_key, ver_val in raw_versions.items():
                if isinstance(ver_key, str) and isinstance(ver_val, dict):
                    clean_versions[ver_key] = dict(ver_val)
            if clean_versions:
                merged_packages[existing_pkg_name] = {"versions": clean_versions}

    target_versions = dict(merged_packages.get(pkg_name, {}).get("versions", {}))
    target_versions[pkg_version] = pkg_entry

    # Order versions newest-first so index.json and index.html surface the latest release first.
    sorted_target_versions = {
        ver: target_versions[ver]
        for ver in sorted(target_versions.keys(), key=_semver_sort_key, reverse=True)
    }
    merged_packages[pkg_name] = {"versions": sorted_target_versions}

    # Ensure the primary package appears first in the packages map.
    ordered_packages: dict[str, dict[str, Any]] = {pkg_name: merged_packages[pkg_name]}
    for other_name, other_body in merged_packages.items():
        if other_name == pkg_name:
            continue
        other_versions = other_body["versions"]
        ordered_packages[other_name] = {
            "versions": {
                ver: other_versions[ver]
                for ver in sorted(other_versions.keys(), key=_semver_sort_key, reverse=True)
            }
        }
    return ordered_packages


def render_vpm_index_html(
    index: dict[str, Any],
    *,
    primary_pkg_name: str,
    primary_pkg_version: str,
) -> str:
    """Render a standalone, zero-CDN Dark-Studio VCC/VPM listing page."""
    repo_name = str(index.get("name") or DEFAULT_REPO_NAME)
    repo_id = str(index.get("id") or DEFAULT_REPO_ID)
    author_name = str(index.get("author") or "VR-Video Project")
    index_url = str(index.get("url") or f"{DEFAULT_REPO_URL}/index.json").strip()
    vcc_add_url = f"vcc://vpm/addRepo?url={index_url}"

    pkg_versions = (
        index.get("packages", {})
        .get(primary_pkg_name, {})
        .get("versions", {})
    )
    ordered_versions = sorted(pkg_versions.keys(), key=_semver_sort_key, reverse=True)
    latest_version = ordered_versions[0] if ordered_versions else primary_pkg_version
    primary_meta = pkg_versions.get(primary_pkg_version) or pkg_versions.get(latest_version) or {}

    display_name = str(primary_meta.get("displayName") or primary_pkg_name)
    description = str(primary_meta.get("description") or "")
    unity_ver = str(primary_meta.get("unity") or "2022.3")
    raw_author = primary_meta.get("author")
    github_url = DEFAULT_GITHUB_URL
    if isinstance(raw_author, dict) and isinstance(raw_author.get("url"), str):
        candidate_url = _safe_href(raw_author["url"])
        if candidate_url != "#":
            github_url = candidate_url.rstrip("/")

    releases_url = f"{github_url}/releases"
    ns8_docs_url = f"{github_url}/blob/main/ns8-vrvideo/README.md"
    showcase_docs_url = f"{github_url}/blob/main/test-world/README.md"

    version_rows_html: list[str] = []
    for idx_pos, ver in enumerate(ordered_versions):
        entry = pkg_versions[ver]
        zip_url = _safe_href(str(entry.get("url") or ""))
        sha_full = str(entry.get("zipSHA256") or "").strip()
        sha_short = f"{sha_full[:16]}..." if len(sha_full) > 16 else (sha_full or "n/a")
        unity_badge = str(entry.get("unity") or unity_ver)
        is_latest = idx_pos == 0
        latest_pill = '<span class="badge badge-green">Latest</span>' if is_latest else ""
        sha_button = ""
        if sha_full:
            sha_button = (
                f'<button type="button" class="btn-chip copy-trigger" '
                f'data-copy="{html.escape(sha_full, quote=True)}" '
                f'title="Copy full SHA-256 checksum">Copy SHA-256</button>'
            )

        version_rows_html.append(
            "\n".join(
                [
                    '          <li class="version-row">',
                    '            <div class="version-main">',
                    '              <div class="version-head">',
                    f'                <span class="version-tag">v{html.escape(ver)}</span>',
                    f"                {latest_pill}",
                    f'                <span class="badge badge-muted">Unity {html.escape(unity_badge)}</span>',
                    "              </div>",
                    '              <div class="sha-line">',
                    f'                <code class="sha-code" title="{html.escape(sha_full, quote=True)}">SHA-256: {html.escape(sha_short)}</code>',
                    f"                {sha_button}",
                    "              </div>",
                    "            </div>",
                    '            <div class="version-actions">',
                    f'              <a class="btn btn-secondary btn-sm" href="{html.escape(zip_url, quote=True)}">Download .zip</a>',
                    "            </div>",
                    "          </li>",
                ]
            )
        )

    versions_block = "\n".join(version_rows_html) if version_rows_html else (
        '          <li class="version-row"><span class="muted">No package versions listed.</span></li>'
    )

    esc_repo_name = html.escape(repo_name)
    esc_repo_id = html.escape(repo_id)
    esc_author = html.escape(author_name)
    esc_display_name = html.escape(display_name)
    esc_pkg_name = html.escape(primary_pkg_name)
    esc_description = html.escape(description)
    esc_latest = html.escape(latest_version)
    esc_unity = html.escape(unity_ver)
    esc_index_url = html.escape(index_url, quote=True)
    esc_vcc_url = html.escape(_safe_href(vcc_add_url, allow_vcc=True), quote=True)
    esc_github_url = html.escape(_safe_href(github_url), quote=True)
    esc_releases_url = html.escape(_safe_href(releases_url), quote=True)
    esc_ns8_docs_url = html.escape(_safe_href(ns8_docs_url), quote=True)
    esc_showcase_url = html.escape(_safe_href(showcase_docs_url), quote=True)
    esc_showcase_world_url = html.escape(_safe_href(DEFAULT_SHOWCASE_WORLD_URL), quote=True)
    version_count = len(ordered_versions)

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover" />
  <meta name="description" content="{esc_display_name} ({esc_pkg_name}) — Official VRChat Creator Companion (VCC/VPM) repository." />
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%230b111e'/%3E%3Crect x='1' y='1' width='30' height='30' rx='7' fill='none' stroke='%2338bdf8' stroke-opacity='0.5' stroke-width='1.5'/%3E%3Cpolygon points='12,9 24,16 12,23' fill='%2338bdf8'/%3E%3C/svg%3E" />
  <title>{esc_display_name} — Official VCC/VPM Repository</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #0a0e17;
      --bg-glow-top: rgba(14, 165, 233, 0.16);
      --bg-glow-right: rgba(16, 185, 129, 0.10);
      --surface: #111827;
      --surface-glass: rgba(17, 24, 39, 0.88);
      --surface-elevated: #172133;
      --input-bg: #0b111e;
      --border: rgba(148, 163, 184, 0.16);
      --border-strong: rgba(148, 163, 184, 0.28);
      --border-focus: rgba(56, 189, 248, 0.78);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --subtle: #78889e;
      --accent: #0ea5e9;
      --accent-hover: #0284c7;
      --accent-text: #7dd3fc;
      --accent-soft: rgba(14, 165, 233, 0.14);
      --green: #10b981;
      --green-text: #34d399;
      --green-soft: rgba(16, 185, 129, 0.14);
      --radius-sm: 8px;
      --radius-md: 12px;
      --radius-lg: 16px;
      --shadow-card: 0 14px 36px rgba(2, 6, 23, 0.52), inset 0 1px 0 rgba(255, 255, 255, 0.04);
    }}

    *, *::before, *::after {{ box-sizing: border-box; }}

    html {{
      background: var(--bg);
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }}

    body {{
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
      background:
        radial-gradient(980px 500px at 14% -4%, var(--bg-glow-top), transparent 65%),
        radial-gradient(840px 460px at 88% -2%, var(--bg-glow-right), transparent 62%),
        var(--bg);
      background-repeat: no-repeat;
      color: var(--text);
      min-height: 100vh;
      padding: 28px 16px 64px;
      line-height: 1.52;
    }}

    .wrap {{
      width: 100%;
      max-width: 960px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}

    .card {{
      background: var(--surface-glass);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-card);
      padding: 24px;
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
    }}

    .hero {{
      display: flex;
      flex-direction: column;
      gap: 18px;
    }}

    .hero-top {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 16px;
    }}

    .brand {{
      display: flex;
      align-items: center;
      gap: 14px;
      min-width: 0;
    }}

    .brand-mark {{
      width: 48px;
      height: 48px;
      border-radius: 13px;
      background: linear-gradient(145deg, rgba(14, 165, 233, 0.25), rgba(16, 185, 129, 0.16));
      border: 1px solid rgba(56, 189, 248, 0.38);
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      color: var(--accent-text);
      box-shadow: 0 0 24px rgba(14, 165, 233, 0.18);
    }}

    h1 {{
      margin: 0;
      font-size: clamp(1.35rem, 2.5vw, 1.85rem);
      font-weight: 700;
      letter-spacing: -0.02em;
      line-height: 1.2;
    }}

    h2 {{
      margin: 0 0 12px;
      font-size: 1.05rem;
      font-weight: 650;
      letter-spacing: -0.01em;
    }}

    .subtitle {{
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 0.92rem;
    }}

    .badges {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}

    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
      border: 1px solid transparent;
      white-space: nowrap;
    }}

    .badge-accent {{
      background: var(--accent-soft);
      color: var(--accent-text);
      border-color: rgba(56, 189, 248, 0.32);
    }}

    .badge-green {{
      background: var(--green-soft);
      color: var(--green-text);
      border-color: rgba(16, 185, 129, 0.34);
    }}

    .badge-muted {{
      background: rgba(148, 163, 184, 0.10);
      color: var(--muted);
      border-color: var(--border);
    }}

    .description {{
      margin: 0;
      color: #cbd5e1;
      font-size: 0.96rem;
    }}

    .cta-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
    }}

    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 11px 18px;
      border-radius: var(--radius-md);
      font-size: 0.94rem;
      font-weight: 650;
      text-decoration: none;
      border: 1px solid transparent;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
    }}

    .btn:focus-visible, .btn-chip:focus-visible, input:focus-visible {{
      outline: 2px solid var(--border-focus);
      outline-offset: 2px;
    }}

    .btn-primary {{
      background: linear-gradient(135deg, var(--accent), #0284c7);
      color: #ffffff;
      border-color: rgba(125, 211, 252, 0.45);
      box-shadow: 0 8px 24px rgba(14, 165, 233, 0.28);
    }}

    .btn-primary:hover {{
      background: linear-gradient(135deg, #38bdf8, var(--accent));
      transform: translateY(-1px);
    }}

    .btn-live {{
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.22), rgba(14, 165, 233, 0.16));
      color: var(--green-text);
      border-color: rgba(16, 185, 129, 0.48);
    }}

    .btn-live:hover {{
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.32), rgba(14, 165, 233, 0.24));
      border-color: rgba(52, 211, 153, 0.72);
      transform: translateY(-1px);
    }}

    .btn-secondary {{
      background: var(--surface-elevated);
      color: var(--text);
      border-color: var(--border-strong);
    }}

    .btn-secondary:hover {{
      background: #1e2a40;
      border-color: rgba(125, 211, 252, 0.42);
    }}

    .btn-sm {{
      padding: 7px 13px;
      font-size: 0.84rem;
      border-radius: var(--radius-sm);
    }}

    .url-box {{
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding-top: 6px;
      border-top: 1px solid var(--border);
    }}

    .url-label {{
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--muted);
      letter-spacing: 0.02em;
      text-transform: uppercase;
    }}

    .url-input-row {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }}

    .url-input {{
      flex: 1 1 280px;
      min-width: 0;
      background: var(--input-bg);
      color: var(--accent-text);
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      padding: 10px 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.88rem;
    }}

    .copy-status {{
      font-size: 0.84rem;
      color: var(--green-text);
      min-height: 1.2em;
    }}

    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 14px;
    }}

    .feature-box {{
      background: rgba(11, 17, 30, 0.72);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 14px 16px;
    }}

    .feature-box-wide {{
      grid-column: 1 / -1;
    }}

    .feature-title {{
      font-weight: 650;
      font-size: 0.93rem;
      color: var(--text);
      margin-bottom: 4px;
    }}

    .feature-desc {{
      font-size: 0.85rem;
      color: var(--muted);
      margin: 0;
    }}

    .feature-desc code {{
      color: var(--accent-text);
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.81rem;
    }}

    .section-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 10px;
    }}

    .section-head h2 {{
      margin: 0;
    }}

    .section-intro {{
      margin: 0 0 16px;
      color: #cbd5e1;
      font-size: 0.9rem;
    }}

    .section-intro code {{
      color: var(--accent-text);
      background: var(--input-bg);
      border: 1px solid var(--border);
      padding: 1px 6px;
      border-radius: 5px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.82rem;
    }}

    .prefab-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 14px;
    }}

    .prefab-list {{
      list-style: none;
      margin: 10px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}

    .prefab-list li {{
      font-size: 0.85rem;
      color: var(--muted);
      padding-top: 8px;
      border-top: 1px solid var(--border);
    }}

    .prefab-list li:first-child {{
      padding-top: 0;
      border-top: none;
    }}

    .prefab-list code {{
      color: var(--accent-text);
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.81rem;
    }}

    .version-list {{
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}

    .version-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      padding: 14px 16px;
      border-radius: var(--radius-md);
      background: rgba(11, 17, 30, 0.72);
      border: 1px solid var(--border);
    }}

    .version-main {{
      display: flex;
      flex-direction: column;
      gap: 6px;
      min-width: 0;
    }}

    .version-head {{
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
    }}

    .version-tag {{
      font-weight: 700;
      font-size: 0.98rem;
      color: var(--text);
    }}

    .sha-line {{
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
    }}

    .sha-code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.78rem;
      color: var(--subtle);
      background: rgba(15, 23, 42, 0.85);
      border: 1px solid var(--border);
      padding: 3px 8px;
      border-radius: 6px;
    }}

    .btn-chip {{
      background: transparent;
      color: var(--accent-text);
      border: 1px solid rgba(56, 189, 248, 0.28);
      border-radius: 6px;
      padding: 3px 8px;
      font-size: 0.75rem;
      font-weight: 600;
      cursor: pointer;
    }}

    .btn-chip:hover {{
      background: var(--accent-soft);
    }}

    .steps {{
      margin: 0;
      padding-left: 20px;
      color: #cbd5e1;
      font-size: 0.92rem;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}

    .steps code {{
      background: var(--input-bg);
      border: 1px solid var(--border);
      padding: 1px 6px;
      border-radius: 5px;
      color: var(--accent-text);
      font-size: 0.85rem;
    }}

    .links-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }}

    .footer {{
      text-align: center;
      color: var(--subtle);
      font-size: 0.82rem;
      padding-top: 4px;
    }}

    .muted {{ color: var(--muted); }}
  </style>
</head>
<body>
  <main class="wrap">
    <section class="card hero">
      <div class="hero-top">
        <div class="brand">
          <div class="brand-mark" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
              <polygon points="8,5 20,12 8,19" fill="currentColor"></polygon>
            </svg>
          </div>
          <div>
            <h1>{esc_display_name}</h1>
            <p class="subtitle">{esc_repo_name} &middot; <code>{esc_pkg_name}</code></p>
          </div>
        </div>
        <div class="badges">
          <span class="badge badge-green">Latest v{esc_latest}</span>
          <span class="badge badge-accent">Unity {esc_unity}</span>
          <span class="badge badge-accent">16 3D Creator Prefabs</span>
          <span class="badge badge-green">Default Branding Studio</span>
          <span class="badge badge-green">Live Room Branding Atlas</span>
          <span class="badge badge-green">Club &amp; Disco Lightshow Suite</span>
          <span class="badge badge-muted">MIT License</span>
          <span class="badge badge-muted">VRChat Worlds SDK &ge; 3.7</span>
        </div>
      </div>

      <p class="description">{esc_description}</p>

      <div class="cta-row">
        <a id="vccAddBtn" class="btn btn-primary" href="{esc_vcc_url}">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"></path>
          </svg>
          Add to VRChat Creator Companion (VCC)
        </a>
        <a id="tryLiveVrcBtn" class="btn btn-live" href="{esc_showcase_world_url}" target="_blank" rel="noopener noreferrer">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <polygon points="8,5 19,12 8,19" fill="currentColor"></polygon>
          </svg>
          Try Live in VRChat
        </a>
        <a class="btn btn-secondary" href="{esc_index_url}">View index.json</a>
        <a class="btn btn-secondary" href="{esc_github_url}" target="_blank" rel="noopener noreferrer">GitHub Repository</a>
      </div>

      <div class="url-box">
        <label class="url-label" for="repoUrlInput">Manual VCC Repository URL</label>
        <div class="url-input-row">
          <input id="repoUrlInput" class="url-input" type="text" readonly value="{esc_index_url}" aria-label="VCC VPM Repository URL" />
          <button id="copyRepoUrlBtn" class="btn btn-secondary btn-sm copy-trigger" type="button" data-copy="{esc_index_url}">Copy URL</button>
        </div>
        <span id="copyStatus" class="copy-status" role="status" aria-live="polite"></span>
      </div>
    </section>

    <section class="card">
      <h2>Available Versions ({version_count})</h2>
      <ul class="version-list">
{versions_block}
      </ul>
    </section>

    <section class="card">
      <div class="section-head">
        <h2>v{esc_latest} &mdash; 22 Production-Grade 3D Creator Prefabs</h2>
        <div class="badges">
          <span class="badge badge-accent">27 Blender 5.3 PBR .fbx Models</span>
          <span class="badge badge-green">Remote Moderation &amp; Kill-Switch</span>
          <span class="badge badge-green">Default Branding Studio</span>
          <span class="badge badge-green">Live Room Branding Atlas</span>
          <span class="badge badge-green">Club &amp; Disco Lightshow Suite</span>
        </div>
      </div>
      <p class="section-intro">
        Sculpted in Blender 5.3 with clean beveled edges, lightmap UVs, 9 shared Unity built-in <code>Standard</code> PBR materials, <code>VRVideoBrandingSurface.shader</code> (<code>VRVideo/BrandingSurface</code>), and 4 Quest-safe Single-Pass Stereo GPU lightshow shaders &mdash; 100% MIT-licensed and Quest-safe. All <strong>4 Complete All-In-One Rigs</strong> ship <strong>pre-baked with the free public community relay (<code>https://vrvideo.bls-isp.net</code>)</strong> so QR Web Remote, 60-Second Event Studio, 24/7 Web Radio, Karaoke &amp; zero-reupload <code>yt-dlp</code> work immediately on drag-and-drop &mdash; or override with your own self-hosted NethServer 8 <code>v2.8.0</code> URL (100% Protocol <code>v1</code> compatible) or click <strong>Clear NS8 Endpoints</strong> for standalone-only mode in <code>VRVideoSetupWindow</code> (with <strong>1-Click Auto-Attach</strong>).
      </p>
      <div class="prefab-grid">
        <div class="feature-box">
          <div class="feature-title">4 Complete All-In-One Rigs</div>
          <ul class="prefab-list">
            <li><code>VRVideo_ModernGlass</code> &mdash; Ultra-slim beveled titanium &amp; smoked-glass 16:9 OLED frame, architectural soundbar, angled floor pedestal &amp; Ambilight.</li>
            <li><code>VRVideo_CinemaConsole</code> &mdash; Grand 21:9 walnut &amp; satin-brass proscenium frame, sloped cinema podium &amp; dual Studio Speaker Towers.</li>
            <li><code>VRVideo_ClubDJDeck</code> &mdash; Aluminum box-truss gantry, pro DJ booth with jog-wheels &amp; 4-channel mixer, dual sub stacks &amp; visualizer wings.</li>
            <li><code>VRVideo_WallMountTV</code> &mdash; Frameless 16:9 wall OLED (<code>Z = 0</code> wall pivot) with articulated VESA bracket &amp; low-profile wall control dock.</li>
          </ul>
        </div>
        <div class="feature-box">
          <div class="feature-title">4 Modular Plug-In Add-Ons (1-Click Auto-Attach)</div>
          <ul class="prefab-list">
            <li><code>VRVideo_PortableRemote</code> &mdash; Rounded unibody machined-aluminum tablet (<code>VRCPickup</code>) seated in a weighted Magnetic Charging Dock.</li>
            <li><code>VRVideo_SecondaryScreen_TV</code> &mdash; Beveled bar/lounge/DJ preview monitor with swivel yoke &amp; zero-copy Multi-Zone Secondary Screen feed.</li>
            <li><code>VRVideo_SpeakerTower_AudioLink</code> &mdash; Floor-standing 1.95m studio reference speaker tower with 3D <code>AudioSource</code> ready for <code>extraSpeakers[]</code>.</li>
            <li><code>VRVideo_QRStand_Tabletop</code> &mdash; Weighted anodized-aluminum &amp; glass tabletop QR tent driven by lightweight <code>VRVideoQrStand</code> UdonSharp listener.</li>
          </ul>
        </div>
        <div class="feature-box">
          <div class="feature-title">3 Live Branding &amp; Venue Theme Prefabs (v2.6.0 &mdash; 1-Click Auto-Attach)</div>
          <ul class="prefab-list">
            <li><code>VRVideo_EventBrand_WallSign</code> (<code>VRV_Brand_WallSign.fbx</code>) &mdash; Framed 1:1 Event Poster Sign (<code>VRVideo/BrandingSurface</code>) with brand-color neon rails &amp; live Event Title / Ticker display.</li>
            <li><code>VRVideo_EventBrand_StageBanner</code> (<code>VRV_Brand_StageBanner.fbx</code>) &mdash; Rigged 2:1 Overhead Stage/DJ Banner with flanking 1:1 Logo Badges, brand-color LEDs &amp; wide Banner surface.</li>
            <li><code>VRVideo_VenueTheme_Controller</code> (<code>VRV_Brand_VenueConsole.fbx</code> + <code>VRVideoVenueThemeDriver</code>) &mdash; Drop-In Live Theme &amp; <code>2048x2048</code> Atlas Router with 1-Click Auto-Attach!</li>
          </ul>
        </div>
        <div class="feature-box">
          <div class="feature-title">5 Club &amp; Disco Lightshow Prefabs (v2.5.0 &mdash; 1-Click Auto-Attach)</div>
          <ul class="prefab-list">
            <li><code>VRVideo_MovingHead_Beam</code> &mdash; Articulated Pan/Tilt Moving Head + Volumetric Fresnel Beam (<code>VRVideo/ClubLightBeam</code>, zero realtime spotlight shadows).</li>
            <li><code>VRVideo_LaserArray_Bar</code> &mdash; 1.80m 6-Aperture overhead Laser Bar + Dual-Plane Volumetric Laser Fan (<code>VRVideo/ClubLaserFan</code>).</li>
            <li><code>VRVideo_LED_StrobeBar</code> &mdash; 2.20m 16-Segment RGB Pixel Bar (<code>VRVideo/ClubLedPixelBar</code>) with spectrum VU, DMX chases &amp; Strobe-Safe comfort clamp.</li>
            <li><code>VRVideo_Dancefloor_Visualizer</code> &mdash; 4m &times; 4m tileable reactive Club LED glass deck (<code>VRVideo/ClubDancefloor</code>) with radial kick-drum shockwaves.</li>
            <li><code>VRVideo_ClubLightshow_TrussRig</code> &mdash; Complete 6m Overhead Box-Truss Rig (4 phased Moving Heads + 1 Center Laser Bar + 2 Flanking LED Strobe Bars + pre-wired <code>VRVideoClubLightshowDriver</code>).</li>
          </ul>
        </div>
        <div class="feature-box">
          <div class="feature-title">6 Remote Moderation &amp; Group Security Prefabs (v2.8.0 &mdash; 1-Click Auto-Attach)</div>
          <ul class="prefab-list">
            <li><code>VRVideo_Moderation_Core</code> &mdash; Central <code>VRVideoModerationManager</code> linked to <code>VRVideoPlayerCore</code> (3-tier Provider Staff Auto-Mod, <code>OnOwnershipRequest</code> guard &amp; unbypassable Kill-Switch).</li>
            <li><code>VRVideo_ModConsole_CheckInDesk</code> &amp; <code>VRVideo_ModConsole_ControlBooth</code> &mdash; Dedicated Guest Check-In / PIN Desk and full 27-action Host Control Booth consoles.</li>
            <li><code>VRVideo_Mod_HandheldAndWristband</code>, <code>VRVideo_Mod_ComicWarningRig</code> &amp; <code>VRVideo_Mod_StaffBarrier_And_Banner</code> &mdash; Local staff clipboard + left-wrist tracker, 2-tier Bonk/Ban Hammer VFX rig (<code>PROP_Mod_ComicHammers.fbx</code> + 2 WAV SFX), and scalable barrier + Lockdown/Broadcast banner.</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="card">
      <h2>Highlights &amp; Quick Setup</h2>
      <div class="grid-2" style="margin-bottom: 18px;">
        <div class="feature-box feature-box-wide">
          <div class="feature-title">Option C Remote Moderation Engine &amp; Creator Lobby Kill-Switch (New in v2.8.0)</div>
          <p class="feature-desc">3-tier <strong>Global Provider Staff &rarr; World Profile Defaults &rarr; Room PIN Overrides</strong> inheritance over additive Protocol <code>v1</code> fields with <strong>Dual-FNV-1a-32 Privacy Hash Mode</strong>, automatic Provider Staff Auto-Mod (<code>grantProviderStaffControl</code>), self-service 5-language PWA Event Moderation &amp; Live Broadcasts, Creator Blacklist (<code>blockedUsers[]</code>), and unbypassable NS8 Admin Lobby &amp; World Kill-Switch (<code>roomShutdown</code> / <code>worldShutdown</code>) paired with <strong>6 Drop-In Moderation Prefabs</strong>.</p>
        </div>
        <div class="feature-box feature-box-wide">
          <div class="feature-title">Global &amp; World Profile Default Branding Studio (v2.7.3)</div>
          <p class="feature-desc">Configure server-wide and per-World-Profile default branding directly in the <strong>NS8 Cockpit Global &amp; World Profile Default Branding Studio</strong> (<code>Settings &rarr; Global Default Branding Studio</code> &amp; per-Profile Studio Overrides): upload independent <strong>Logo + Poster + 2:1 Stage Banner</strong> slots into a persistent <code>2048x2048</code> atlas, set <strong>2 Brand Colors</strong>, <strong>Event Title &amp; Live Ticker</strong>, and a <strong>Default Venue Mode</strong> with automatic <strong>Global &rarr; Profile inheritance</strong> and Restic backup protection. Exposes strictly additive Protocol <code>v1</code> <code>config.json</code> defaults (<code>idleBrandingLayout</code>, <code>defaultVenueMode</code>, <code>defaultBrandColorA</code>, <code>defaultBrandColorB</code>, <code>defaultEventTitle</code>, <code>defaultEventTicker</code>) plus public slot previews (<code>/api/v1/branding/slot/{{slot}}</code> &amp; <code>/api/v1/profiles/{{slug}}/branding/slot/{{slot}}</code>), so rooms using <code>Global</code> branding launch straight into your branded theme with clean <code>Room &rarr; Profile/Global &rarr; Default</code> fallback.</p>
        </div>
        <div class="feature-box feature-box-wide">
          <div class="feature-title">Live Room Branding Atlas (2048x2048) &amp; Venue Theme Engine (v2.6.0)</div>
          <p class="feature-desc">Transform any VRChat world live from the Smartphone PWA <strong>60-Second Event Studio</strong>: upload independent <strong>Logo + Poster + 2:1 Stage Banner</strong> images into a single <code>2048x2048</code> atlas, pick <strong>2 Brand Colors</strong> (<code>brandColorA</code> / <code>brandColorB</code>), set an <strong>Event Title &amp; Live Ticker</strong>, and switch across <strong>6 Venue Modes</strong> (<code>Club / Bar / Cinema / Karaoke / Panel / Expo</code> + <code>Default</code>) over backwards-compatible Protocol <code>v1</code> <code>state.json</code> fields. Powered by Quest-safe Single-Pass Stereo <code>VRVideoBrandingSurface.shader</code> (<code>VRVideo/BrandingSurface</code>), <code>_IdleBrandingST</code> Poster crop on <code>VRVideoScreenVisualizer</code>, and <code>VRVideoVenueThemeDriver.cs</code> syncing neon rails, TMP displays, Ambilight &amp; <code>VRVideoClubLightshowDriver</code> presets.</p>
        </div>
        <div class="feature-box feature-box-wide">
          <div class="feature-title">Club &amp; Disco Lightshow Prefab Suite (Quest-Safe GPU, AudioLink + Standalone Fallback &amp; Strobe-Safe)</div>
          <p class="feature-desc">5 drop-in lightshow prefabs built from 8 sculpted Blender 5.3 PBR <code>.fbx</code> fixtures (26 models total across the suite) and 4 Single-Pass Stereo GPU shaders (<code>VRVideo/ClubLightBeam</code>, <code>VRVideo/ClubLaserFan</code>, <code>VRVideo/ClubLedPixelBar</code>, <code>VRVideo/ClubDancefloor</code>) with zero realtime spotlight shadows. Samples AudioLink <code>_AudioTexture</code> first with seamless <code>_UdonVRVBands</code> / <code>_UdonVRVSpectrum</code> standalone fallback, synced DMX presets (<code>Auto / Rave / Laser / Chill / Strobe / Off</code>) via <code>VRVideoClubLightshowDriver</code>, and local per-player <strong>Strobe-Safe</strong> comfort mode + Brightness (<code>100% / 60% / 25% / Off</code>).</p>
        </div>
        <div class="feature-box">
          <div class="feature-title">Fast Multiplayer Sync (&lt; 1&ndash;2s) &amp; Zero-Starvation Startup</div>
          <p class="feature-desc">Zero-starvation <code>VRCStringDownloader</code> bootstrap &amp; fair-yield scheduler loads Server Lists &amp; Web Radio in ~15s on join alongside ~90% smaller compact dynamic <code>[UdonSynced]</code> payloads, Owner Ready-Anchor, 1.2s post-start fast-converge, +0.25s AVPro seek compensation, instant zero-cooldown <code>ResyncNow()</code>, 5.5s room polling, and NethServer 8 <code>v2.8.0</code> Cross-Platform Cache Pre-Warming (&lt; 10 ms PC+Quest cache hits).</p>
        </div>
        <div class="feature-box">
          <div class="feature-title">Zero-Config Community Relay, Protocol v1 &amp; World Profiles</div>
          <p class="feature-desc">All 4 All-In-One Prefabs ship pre-baked with the free public community relay (<code>https://vrvideo.bls-isp.net</code>) for instant zero-server drag-and-drop, or override with your self-hosted NethServer 8 <code>v2.8.0</code> relay (100% Protocol <code>v1</code> compatible) or click <strong>Clear NS8 Endpoints</strong> for standalone Direct-First mode. Live <code>yt-dlp</code> updates, faster <code>2.0s</code>/<code>1.0s</code> sync defaults, auto-published <code>Web Radio (24/7)</code> catalog, playlists, Cockpit <strong>Global &amp; World Profile Default Branding Studio</strong>, <code>2048x2048</code> Per-Room Atlas Branding, and Multi-Tenant World Profiles roll out centrally without world re-uploads.</p>
        </div>
        <div class="feature-box">
          <div class="feature-title">Self-Hosted DJ Live-HLS Push &amp; 512 Rooms</div>
          <p class="feature-desc">Stream live DJ sets via HTTPS Push-HLS straight through Traefik (zero firewall config) or Pull channels, paired with 512 rooms, Host Mode, In-World PIN, and Watch-Party Event-Sync.</p>
        </div>
        <div class="feature-box">
          <div class="feature-title">5-Language PWA, 60s Event Studio &amp; 24/7 Auto-DJ</div>
          <p class="feature-desc">Install the Web Remote as a mobile PWA with Share-Target (&ldquo;Share &rarr; VR-Video&rdquo;), 60-Second Event Studio (Logo+Poster+Banner Atlas &amp; Venue Modes), dedicated Web Radio tab, Democratic Upvote Queue, 3-mode 24/7 Auto-DJ, and scheduled event timetables.</p>
        </div>
        <div class="feature-box">
          <div class="feature-title">22 3D Creator Prefabs, Event-API &amp; Venue/Lighting Drivers</div>
          <p class="feature-desc">Automate your world with the Public Creator Event-API, drop-in <code>VRVideoCinemaLightingHook</code>, <code>VRVideoClubLightshowDriver</code>, <code>VRVideoVenueThemeDriver</code>, and <code>VRVideoModerationManager</code>, plus 22 Quest-safe Blender 5.3 PBR <code>.fbx</code> prefabs (including <code>VRVideo_PortableRemote</code> + Charging Dock, <code>VRVideo_WallMountTV</code>, <code>VRVideo_QRStand_Tabletop</code>, 5 Club Lightshow prefabs, 3 Live Branding prefabs &amp; 6 Drop-In Moderation prefabs) and Multi-Zone Secondary Screens with 1-Click Auto-Attach.</p>
        </div>
        <div class="feature-box">
          <div class="feature-title">Audio DSP, Smooth Fades, Plex/Subsonic &amp; GPU Visuals</div>
          <p class="feature-desc">Opt-in server Audio DSP (<code>loudnorm</code>, 0.75x&ndash;1.5x speed, &plusmn;4 st Karaoke pitch-shift), client-side 0.6s smooth audio fades &amp; Audio Zones, synced 3-state Loop &amp; A-B Repeat, Jellyfin, Plex, and Subsonic/Navidrome libraries, 40k+ live radios, LRCLIB Karaoke Stage, 5 GPU visualizers, AudioLink, and 100% GPU Ambilight.</p>
        </div>
      </div>

      <ol class="steps">
        <li>Click <strong>Add to VRChat Creator Companion (VCC)</strong> above, or copy the <code>index.json</code> URL into VCC under <strong>Settings &rarr; Packages &rarr; Add Repository</strong>.</li>
        <li>Open your VRChat Worlds project in VCC and add <strong>{esc_display_name}</strong> (<code>{esc_pkg_name}</code>).</li>
        <li>Drag any of the 4 All-In-One Prefabs directly into your scene (pre-baked with <code>https://vrvideo.bls-isp.net</code> for instant QR Web Remote, 60-Second Event Studio, 24/7 Web Radio, Karaoke &amp; zero-reupload <code>yt-dlp</code>!), or open <code>Tools &rarr; VR-Video &rarr; Player Setup &amp; NS8 Baker</code> (<code>VRVideoSetupWindow</code>) to spawn rigs, 1-Click Auto-Attach the 4 Modular Add-Ons, 5 Club &amp; Disco Lightshow Prefabs, 3 Live Branding &amp; Venue Theme Prefabs, and 6 Drop-In Moderation Prefabs, override with your own NethServer 8 <code>v2.8.0</code> URL / World Profile slug, or click <strong>Clear NS8 Endpoints</strong> for standalone-only mode.</li>
      </ol>

      <div class="feature-box" style="margin-top: 16px;">
        <div class="feature-title">Publishing a Public VRChat World? (1-Domain Setup)</div>
        <p class="feature-desc">Creators only need <strong>ONE</strong> domain (<code>vrvideo.bls-isp.net</code> or your own self-hosted NethServer 8 domain) in <strong>Video Player Allowed Domains</strong> on <code>vrchat.com</code> &mdash; because all 40,000+ live internet radios, Jellyfin/Plex/Subsonic media servers, YouTube &amp; Twitch streams proxy cleanly through that single domain!</p>
      </div>
    </section>

    <section class="card">
      <h2>Documentation &amp; Ecosystem</h2>
      <div class="links-row">
        <a class="btn btn-live btn-sm" href="{esc_showcase_world_url}" target="_blank" rel="noopener noreferrer">Live VRChat Showcase World</a>
        <a class="btn btn-secondary btn-sm" href="{esc_github_url}" target="_blank" rel="noopener noreferrer">Project README &amp; Source</a>
        <a class="btn btn-secondary btn-sm" href="{esc_ns8_docs_url}" target="_blank" rel="noopener noreferrer">NethServer 8 Module Docs</a>
        <a class="btn btn-secondary btn-sm" href="{esc_showcase_url}" target="_blank" rel="noopener noreferrer">Showcase World Guide</a>
        <a class="btn btn-secondary btn-sm" href="{esc_releases_url}" target="_blank" rel="noopener noreferrer">GitHub Releases</a>
      </div>
    </section>

    <footer class="footer">
      Repository ID: <code>{esc_repo_id}</code> &middot; Maintained by {esc_author} &middot; Standalone Zero-CDN VPM Listing
    </footer>
  </main>

  <script>
    (function () {{
      var statusEl = document.getElementById("copyStatus");
      var urlInput = document.getElementById("repoUrlInput");
      var resetTimer = null;

      function announce(msg) {{
        if (!statusEl) return;
        statusEl.textContent = msg;
        if (resetTimer) {{
          window.clearTimeout(resetTimer);
        }}
        resetTimer = window.setTimeout(function () {{
          statusEl.textContent = "";
        }}, 2600);
      }}

      function fallbackCopy(text) {{
        var area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        var copied = false;
        try {{
          copied = document.execCommand("copy");
        }} catch (_err) {{
          copied = false;
        }}
        document.body.removeChild(area);
        return copied;
      }}

      function copyValue(text, btn) {{
        if (!text) return;
        var originalLabel = "";
        if (btn) {{
          originalLabel = btn.getAttribute("data-orig-label") || btn.textContent || "";
          if (!btn.getAttribute("data-orig-label")) {{
            btn.setAttribute("data-orig-label", originalLabel);
          }}
        }}
        function onSuccess() {{
          announce("Copied to clipboard: " + (text.length > 48 ? text.slice(0, 48) + "..." : text));
          if (btn) {{
            btn.textContent = "Copied!";
            if (btn._copyTimer) {{
              window.clearTimeout(btn._copyTimer);
            }}
            btn._copyTimer = window.setTimeout(function () {{
              btn.textContent = originalLabel;
              btn._copyTimer = null;
            }}, 1800);
          }}
        }}
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {{
          navigator.clipboard.writeText(text).then(onSuccess, function () {{
            if (fallbackCopy(text)) {{
              onSuccess();
            }} else {{
              announce("Select and copy the URL manually.");
            }}
          }});
        }} else if (fallbackCopy(text)) {{
          onSuccess();
        }} else {{
          announce("Select and copy the URL manually.");
        }}
      }}

      if (urlInput) {{
        urlInput.addEventListener("focus", function () {{
          urlInput.select();
        }});
      }}

      var buttons = document.querySelectorAll(".copy-trigger");
      for (var i = 0; i < buttons.length; i += 1) {{
        (function (btn) {{
          btn.addEventListener("click", function () {{
            var value = btn.getAttribute("data-copy") || (urlInput ? urlInput.value : "");
            copyValue(value, btn);
          }});
        }})(buttons[i]);
      }}
    }})();
  </script>
</body>
</html>
"""


def build_vpm_repo(
    output_dir: Path | str,
    repo_url: str,
    repo_name: str = DEFAULT_REPO_NAME,
    repo_id: str = DEFAULT_REPO_ID,
    existing_index_path: str | Path | None = None,
) -> dict[str, Any]:
    out_path = Path(output_dir)
    pkg_json_path = PACKAGE_DIR / "package.json"
    pkg_meta = json.loads(pkg_json_path.read_text(encoding="utf-8"))
    pkg_name = pkg_meta["name"]
    pkg_version = pkg_meta["version"]

    out_path.mkdir(parents=True, exist_ok=True)
    zip_name = f"{pkg_name}-{pkg_version}.zip"
    zip_path = out_path / zip_name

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

    existing_index = load_existing_index(existing_index_path)
    merged_packages = _merge_packages(existing_index, pkg_name, pkg_version, pkg_entry)

    index: dict[str, Any] = {
        "name": repo_name,
        "author": pkg_meta.get("author", {}).get("name", "VR-Video Project"),
        "url": f"{clean_repo_url}/index.json",
        "id": repo_id,
        "packages": merged_packages,
    }

    index_path = out_path / "index.json"
    index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")

    html_content = render_vpm_index_html(
        index,
        primary_pkg_name=pkg_name,
        primary_pkg_version=pkg_version,
    )
    html_path = out_path / "index.html"
    html_path.write_text(html_content, encoding="utf-8")

    return index


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build VPM zip archive, multi-version VCC index.json, and standalone index.html."
    )
    parser.add_argument("--output", default=str(REPO_ROOT / "dist" / "vpm"))
    parser.add_argument("--repo-url", default=DEFAULT_REPO_URL)
    parser.add_argument("--repo-name", default=DEFAULT_REPO_NAME)
    parser.add_argument("--repo-id", default=DEFAULT_REPO_ID)
    parser.add_argument(
        "--existing-index",
        default=None,
        help="Optional local path or http(s) URL to an existing index.json to preserve version history.",
    )
    args = parser.parse_args()

    index = build_vpm_repo(
        Path(args.output),
        args.repo_url,
        repo_name=args.repo_name,
        repo_id=args.repo_id,
        existing_index_path=args.existing_index,
    )
    pkg_names = list(index["packages"].keys())
    primary_versions = (
        list(index["packages"][pkg_names[0]]["versions"].keys()) if pkg_names else []
    )
    print(
        json.dumps(
            {
                "ok": True,
                "packages": pkg_names,
                "versions": primary_versions,
                "output": args.output,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
