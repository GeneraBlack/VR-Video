"""Mobile-first, XSS-safe, multi-language Public Web Portal HTML assembler for VR-Video NS8 Relay."""
from __future__ import annotations

import hashlib
from pathlib import Path

_PORTAL_SRC_DIR = Path(__file__).resolve().parent / "portal_src"

_JS_FILES = (
    "01_i18n_core.js",
    "02_state_sse.js",
    "03_queue_stage.js",
    "04_discover.js",
    "05_host_studio.js",
    "06_direct_boot.js",
)

_SVG_FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Crect width='32' height='32' rx='8' fill='%230b111e'/%3E"
    "%3Crect x='1' y='1' width='30' height='30' rx='7' fill='none' stroke='%2338bdf8' "
    "stroke-opacity='0.5' stroke-width='1.5'/%3E"
    "%3Cpolygon points='12,9 24,16 12,23' fill='%2338bdf8'/%3E%3C/svg%3E"
)


def _load_portal_asset(filename: str) -> str:
    return (_PORTAL_SRC_DIR / filename).read_text(encoding="utf-8")


def _build_portal_html() -> str:
    css = _load_portal_asset("portal.css").strip()
    body = _load_portal_asset("portal_body.html").strip()
    script_parts = [_load_portal_asset(name).strip() for name in _JS_FILES]
    script_body = "\n".join(script_parts)
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8" />\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover" />\n'
        '  <meta name="theme-color" content="#0b1020" />\n'
        '  <link rel="manifest" href="/manifest.webmanifest" />\n'
        '  <link rel="icon" type="image/png" href="/static/icon-192.png" />\n'
        '  <link rel="apple-touch-icon" href="/static/icon-192.png" />\n'
        f'  <link rel="icon" type="image/svg+xml" href="{_SVG_FAVICON}" />\n'
        "  <title>VR-Video — Global Catalog &amp; Web Remote</title>\n"
        "  <style>\n"
        f"{css}\n"
        "  </style>\n"
        "</head>\n"
        '<body data-nav="stage">\n'
        f"{body}\n"
        "  <script>\n"
        f"{script_body}\n"
        "  </script>\n"
        "</body>\n"
        "</html>\n"
    )


PORTAL_HTML: str = _build_portal_html()
PORTAL_ETAG: str = hashlib.sha256(PORTAL_HTML.encode("utf-8")).hexdigest()[:16]


def get_portal_html() -> str:
    """Return the pre-assembled Web-Remote portal HTML document."""
    return PORTAL_HTML


__all__ = ["PORTAL_HTML", "PORTAL_ETAG", "get_portal_html"]
