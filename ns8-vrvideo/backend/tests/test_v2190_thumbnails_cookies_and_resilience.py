"""Comprehensive regression test suite for VR-Video v2.19.0:
Scenario 1 — Thumbnail Proxy Overhaul:
  - Policy-compliant default `VR-Video/<ver>` User-Agent (+ extra_headers override).
  - Canonical Wikimedia raw `.svg` -> `500px-*.svg.png` rewrite (preserving %-encoding)
    while generic `image/svg+xml` from other hosts still returns HTTP 415.
  - `application/octet-stream` / empty Content-Type magic-byte sniffing (valid PNG ok, HTML -> 415)
    + GIF89a magic detection and conversion to JPEG.
  - Real oversized PNG & WebP resize via in-process Pillow (<=512px JPEG) with ZERO `ffmpeg` subprocess forks.
  - Per-host concurrency cap (`MAX_CONCURRENT_PER_HOST = 2`), `HTTP 429` `upstream_status=429`,
    short `Retry-After` inline retry, per-host `429` cooldown, per-URL negative caching (123 dupes -> 1 hit),
    and `upstreamStatus=429` + `durationMs > 0` telemetry propagation on thumbnail routes.
Scenario 2 — `noexec /tmp` Native `.so` Exclusion (`updater.py`):
  - `sync_site_to_ram_cache()` mirrors pure-Python `yt_dlp`, `yt_dlp_ejs`, `requests`, while excluding
    all `.so`/`.pyd`/`.dll` entries (`charset_normalizer`, `_brotli*.so`, `Cryptodome`, `websockets`, etc.)
    and `brotli.py`, leaving 0 native binaries in RAM target and `PYTHONPATH == str(ram_target)`.
Scenario 3 — TikTok Scoped Cookies + Cloudflare `generic:impersonate` + `Unsupported URL` Negative Cache:
  - Domain/Path/Secure-scoped cookie extraction (`_extract_scoped_cookie_header`) across primary, fallback,
    and fan-out extraction paths; `sanitize_hls_headers` (2048 cap for Cookie, CRLF rejection);
    cross-origin stripping via `strip_cross_origin_auth_headers` & `rewrite_hls_manifest`;
    full Cookie/`tt_chain_token`/`sid_tt`/`sessionid` redaction + `RequestsDependencyWarning` stripping in `telemetry.py`.
  - Automatic 1x Cloudflare `--extractor-args generic:impersonate` retry (`25s` timeout), no infinite retry loop.
  - `Unsupported URL` / `No video formats found` / Cloudflare negative cache (`45s` TTL, `from_negative_cache=True`),
    timeouts/429/5xx STILL never negatively cached, and `from_negative_cache` flood guard preventing duplicate telemetry/webhooks.
Scenario 4 — Unified Multi-Resume VOD Proxy + Real `durationMs` & Diagnostic Hints:
  - Both `body_iter()` (full/open-ended) AND `_pt_iter()` (oversized bounded Range) transparently resume up to 4x
    across sequential `RemoteProtocolError` drops with progressive backoff `(0.15, 0.30, 0.50, 0.75)`, exact bytes,
    0 duplication, and 0 errors; resume rejection (e.g. HTTP 403) reports `upstreamStatus=403` and aborts cleanly
    without HTTP 500; zero-progress drop stops immediately.
  - Real `durationMs > 0`, `upstreamStatus`, AST check that all `telemetry.record_error()` sites pass `duration_ms`,
    and dedicated hints for `Unsupported URL`, Cloudflare, Thumbnail `429`, and Thumbnail `415`.
Scenario 5 — Real-Time Web-Remote User Error Feedback & 5-Language i18n:
  - `classify_user_media_error()` exact 12 reason codes with zero leaked secrets.
  - `rooms.py` `to_state_item()` camelCase status fields + `set_item_playback_status()` revision discipline.
  - Immediate `HTTP 422` + `reasonCode` pre-check on `POST /api/v1/rooms/{room}/enqueue` when URL is in negative cache.
  - Background prewarm & live `/api/v1/dyn/pc/{slot}` transitions (`pending -> error` / `ready`) pushing SSE state events.
  - `PORTAL_HTML` `#nowPlayingErrorBanner`, `formatReasonCodeMessage`, 0 XSS sinks, exact 12 reason codes x 5 locales,
    and Node VM verification of `extractErrorMsg` unwrapping `ErrorEnvelope` `error.details.reasonCode`.
"""
from __future__ import annotations

import ast
import asyncio
import io
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, AsyncIterator
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import SERVER_VERSION
from app.hls_proxy import (
    HlsProxyStore,
    rewrite_hls_manifest,
    sanitize_hls_headers,
    strip_cross_origin_auth_headers,
)
from app.main import (
    MAX_MIDSTREAM_VOD_RESUMES,
    MIDSTREAM_VOD_RESUME_BACKOFFS,
    create_app,
)
from app.models import (
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerSettings,
)
from app.portal_html import PORTAL_HTML
from app.resolver import (
    DEFAULT_NEGATIVE_CACHE_TTL_SECONDS,
    ExtractionError,
    MediaResolver,
    _extract_scoped_cookie_header,
    _is_cacheable_negative_error,
    _needs_generic_impersonate_retry,
    _select_fallback_stream,
    classify_user_media_error,
)
from app.rooms import RoomManager
from app.store import StateStore
from app.telemetry import (
    _infer_error_hint,
    sanitize_diagnostic_text,
    sanitize_diagnostic_url,
)
from app.thumbnails import (
    DEFAULT_THUMBNAIL_USER_AGENT,
    MAX_CONCURRENT_PER_HOST,
    ThumbnailError,
    ThumbnailProxy,
    _rewrite_wikimedia_svg_url,
    detect_image_magic,
    extract_image_dimensions,
)
from app.updater import YtdlpUpdater, _entry_contains_native_extension

BACKEND_DIR = Path(__file__).resolve().parents[1]
MAIN_PY_PATH = BACKEND_DIR / "app" / "main.py"

ALL_12_REASON_CODES: tuple[str, ...] = (
    "CLOUDFLARE_BLOCKED",
    "UNSUPPORTED_URL",
    "BOT_CHECK",
    "OFFLINE",
    "PRIVATE_OR_UNAVAILABLE",
    "GEO_BLOCKED",
    "UPSTREAM_FORBIDDEN",
    "UPSTREAM_AUTH_REQUIRED",
    "UPSTREAM_RATE_LIMITED",
    "TIMEOUT",
    "MIDSTREAM_DROP",
    "EXTRACTION_FAILED",
)


class _ChunkedByteStream(httpx.AsyncByteStream):
    def __init__(self, chunks: list[bytes], *, drop_exc: Exception | None = None) -> None:
        self._chunks = chunks
        self._drop_exc = drop_exc

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for ch in self._chunks:
            yield ch
        if self._drop_exc is not None:
            raise self._drop_exc

    async def aclose(self) -> None:
        return None


def _make_real_image_bytes(
    fmt: str,
    size: tuple[int, int] = (128, 96),
    *,
    mode: str = "RGB",
    color: tuple[int, ...] = (40, 120, 200),
) -> bytes:
    buf = io.BytesIO()
    img = Image.new(mode, size, color)
    img.save(buf, format=fmt)
    return buf.getvalue()


# =============================================================================
# Scenario 1: Thumbnail Proxy Overhaul (`thumbnails.py` + `main.py`)
# =============================================================================


def test_scenario1_thumbnail_ua_wikimedia_svg_octet_stream_and_pillow_no_ffmpeg(tmp_path: Path) -> None:
    """Scenario 1A: UA policy, Wikimedia .svg->500px PNG rewrite, octet-stream magic, GIF & Pillow (0 ffmpeg forks)."""
    assert DEFAULT_THUMBNAIL_USER_AGENT == f"VR-Video/{SERVER_VERSION} (+https://github.com/GeneraBlack/VR-Video)"

    raw_wiki_svg = "https://upload.wikimedia.org/wikipedia/commons/a/ab/AXN_White_logo_%282015%29.svg"
    expected_wiki_png = (
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/"
        "AXN_White_logo_%282015%29.svg/500px-AXN_White_logo_%282015%29.svg.png"
    )
    assert _rewrite_wikimedia_svg_url(raw_wiki_svg) == expected_wiki_png
    # Already under /thumb/ or non-Wikimedia URLs must remain untouched
    assert _rewrite_wikimedia_svg_url(expected_wiki_png) == expected_wiki_png
    assert _rewrite_wikimedia_svg_url("https://cdn.example.com/logo.svg") == "https://cdn.example.com/logo.svg"
    assert (
        _rewrite_wikimedia_svg_url("http://upload.wikimedia.org/wikipedia/commons/a/ab/Logo.svg")
        == "http://upload.wikimedia.org/wikipedia/commons/a/ab/Logo.svg"
    )

    small_png = _make_real_image_bytes("PNG", (240, 140), mode="RGBA", color=(255, 64, 64, 180))
    big_png = _make_real_image_bytes("PNG", (1200, 800), mode="RGBA", color=(10, 200, 140, 200))
    real_webp = _make_real_image_bytes("WEBP", (640, 480), mode="RGB", color=(180, 90, 20))
    real_gif = _make_real_image_bytes("GIF", (180, 120), mode="P", color=12)
    assert detect_image_magic(real_gif) == "image/gif"

    seen_requests: list[tuple[str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen_requests.append((url, req.headers.get("user-agent", "")))
        if url == expected_wiki_png:
            return httpx.Response(200, content=small_png, headers={"Content-Type": "image/png"})
        if url == "https://cdn.example.com/logo.svg":
            return httpx.Response(200, content=b"<svg xmlns='http://www.w3.org/2000/svg'/>", headers={"Content-Type": "image/svg+xml"})
        if url == "https://xstreamcp-assets-msp.streamready.in/thumb/valid.jpg":
            return httpx.Response(200, content=small_png, headers={"Content-Type": "application/octet-stream"})
        if url == "https://xstreamcp-assets-msp.streamready.in/thumb/emptyct.jpg":
            return httpx.Response(200, content=small_png, headers={})
        if url == "https://xstreamcp-assets-msp.streamready.in/thumb/html-in-octet.jpg":
            return httpx.Response(
                200,
                content=b"<!doctype html><html><body>blocked</body></html>",
                headers={"Content-Type": "application/octet-stream"},
            )
        if url == "https://cdn.clawsucht.eu/cover/big.png":
            return httpx.Response(200, content=big_png, headers={"Content-Type": "image/png"})
        if url == "https://cdn.clawsucht.eu/cover/photo.webp":
            return httpx.Response(200, content=real_webp, headers={"Content-Type": "image/webp"})
        if url == "https://cdn.clawsucht.eu/cover/anim.gif":
            return httpx.Response(200, content=real_gif, headers={"Content-Type": "image/gif"})
        return httpx.Response(404)

    async def _run() -> None:
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        proxy = ThumbnailProxy(
            http_client=client,
            cache_dir=tmp_path / "thumbs",
            dns_resolver=lambda _: ["93.184.216.34"],
            ffmpeg_path="/usr/bin/ffmpeg",
        )
        subproc_mock = AsyncMock(side_effect=AssertionError("ffmpeg must NOT be spawned when Pillow succeeds"))
        try:
            with patch("asyncio.create_subprocess_exec", subproc_mock):
                # 1. Wikimedia raw .svg rewritten to 500px PNG + default policy-compliant User-Agent
                wiki_res = await proxy.fetch_thumbnail(raw_wiki_svg)
                assert wiki_res.content_type == "image/png"
                assert wiki_res.converted is False
                assert seen_requests[0] == (expected_wiki_png, DEFAULT_THUMBNAIL_USER_AGENT)

                # 2. Generic /svg from arbitrary host STILL rejected with HTTP 415 (XSS/XXE guard)
                with pytest.raises(ThumbnailError) as svg_exc:
                    await proxy.fetch_thumbnail("https://cdn.example.com/logo.svg")
                assert svg_exc.value.status_code == 415

                # 3. application/octet-stream & empty CT with real PNG magic succeed; HTML payload -> 415
                oct_ok = await proxy.fetch_thumbnail("https://xstreamcp-assets-msp.streamready.in/thumb/valid.jpg")
                assert oct_ok.content_type == "image/png"

                empty_ok = await proxy.fetch_thumbnail(
                    "https://xstreamcp-assets-msp.streamready.in/thumb/emptyct.jpg",
                    extra_headers={"User-Agent": "CustomAgent/1.0"},
                )
                assert empty_ok.content_type == "image/png"
                assert seen_requests[-1][1] == "CustomAgent/1.0"

                with pytest.raises(ThumbnailError) as html_exc:
                    await proxy.fetch_thumbnail("https://xstreamcp-assets-msp.streamready.in/thumb/html-in-octet.jpg")
                assert html_exc.value.status_code == 415

                # 4. Oversized PNG, WebP, and GIF all convert cleanly via Pillow with ZERO ffmpeg forks!
                big_res = await proxy.fetch_thumbnail("https://cdn.clawsucht.eu/cover/big.png")
                assert big_res.content_type == "image/jpeg"
                assert big_res.converted is True
                assert detect_image_magic(big_res.data) == "image/jpeg"
                dims = extract_image_dimensions(big_res.data, "image/jpeg")
                assert dims is not None and max(dims) <= 512

                webp_res = await proxy.fetch_thumbnail("https://cdn.clawsucht.eu/cover/photo.webp")
                assert webp_res.content_type == "image/jpeg"
                assert webp_res.converted is True
                dims_w = extract_image_dimensions(webp_res.data, "image/jpeg")
                assert dims_w is not None and max(dims_w) <= 512

                gif_res = await proxy.fetch_thumbnail("https://cdn.clawsucht.eu/cover/anim.gif")
                assert gif_res.content_type == "image/jpeg"
                assert gif_res.converted is True

                assert subproc_mock.await_count == 0
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_scenario1_thumbnail_concurrency_cap_429_cooldown_neg_cache_and_telemetry(tmp_path: Path) -> None:
    """Scenario 1B: Per-host cap=2, 429 Retry-After/cooldown, 123 dupes -> 1 upstream hit, telemetry upstreamStatus=429."""
    assert MAX_CONCURRENT_PER_HOST == 2
    small_png = _make_real_image_bytes("PNG", (64, 64))

    async def _run_proxy_controls() -> None:
        now = [1000.0]
        active = 0
        max_seen = 0
        hit_counts: dict[str, int] = {}

        class _RateLimitTransport(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
                nonlocal active, max_seen
                url = str(request.url)
                hit_counts[url] = hit_counts.get(url, 0) + 1
                if request.url.host == "burst.example.com":
                    active += 1
                    max_seen = max(max_seen, active)
                    try:
                        await asyncio.sleep(0.04)
                    finally:
                        active -= 1
                    return httpx.Response(200, content=small_png, headers={"Content-Type": "image/png"})
                if request.url.path == "/short-retry.png":
                    if hit_counts[url] == 1:
                        return httpx.Response(429, headers={"Retry-After": "0"})
                    return httpx.Response(200, content=small_png, headers={"Content-Type": "image/png"})
                if request.url.host == "upload.wikimedia.org":
                    return httpx.Response(429, headers={"Retry-After": "30"})
                if request.url.path == "/missing-logo.png":
                    return httpx.Response(404)
                return httpx.Response(200, content=small_png, headers={"Content-Type": "image/png"})

        client = httpx.AsyncClient(transport=_RateLimitTransport())
        proxy = ThumbnailProxy(
            http_client=client,
            dns_resolver=lambda _: ["93.184.216.34"],
            clock=lambda: now[0],
        )
        try:
            # 1. Per-host concurrency cap: 6 parallel requests to same host never exceed MAX_CONCURRENT_PER_HOST (2)
            results = await asyncio.gather(
                *(proxy.fetch_thumbnail(f"https://burst.example.com/img-{i}.png") for i in range(6))
            )
            assert len(results) == 6
            assert max_seen == 2

            # 2. Short Retry-After (<=2s) retries once inline and succeeds
            ok_after_retry = await proxy.fetch_thumbnail("https://retry.example.com/short-retry.png")
            assert ok_after_retry.content_type == "image/png"
            assert hit_counts["https://retry.example.com/short-retry.png"] == 2

            # 3. 429 with Retry-After: 30 sets upstream_status=429 + per-host cooldown + per-URL negative cache
            wiki_url_a = "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/LogoA.png/500px-LogoA.png"
            wiki_url_b = "https://upload.wikimedia.org/wikipedia/commons/thumb/b/bc/LogoB.png/500px-LogoB.png"
            for _ in range(123):
                with pytest.raises(ThumbnailError) as exc_429:
                    await proxy.fetch_thumbnail(wiki_url_a)
                assert exc_429.value.status_code == 502
                assert exc_429.value.upstream_status == 429
            # 123 duplicate requests -> strictly 1 upstream hit!
            assert hit_counts[wiki_url_a] == 1

            # Different URL on the SAME rate-limited host fails fast during active cooldown without hitting upstream!
            with pytest.raises(ThumbnailError) as exc_cool:
                await proxy.fetch_thumbnail(wiki_url_b)
            assert exc_cool.value.status_code == 502
            assert exc_cool.value.upstream_status == 429
            assert hit_counts.get(wiki_url_b, 0) == 0

            # 4. 404 per-URL negative cache: 20 duplicate requests -> 1 upstream hit
            missing_url = "https://missing.example.com/missing-logo.png"
            for _ in range(20):
                with pytest.raises(ThumbnailError) as exc_404:
                    await proxy.fetch_thumbnail(missing_url)
                assert exc_404.value.status_code == 502
                assert exc_404.value.upstream_status == 404
            assert hit_counts[missing_url] == 1

            # Advancing past cooldown/neg-cache TTL allows retry again
            now[0] += 65.0
            with pytest.raises(ThumbnailError):
                await proxy.fetch_thumbnail(missing_url)
            assert hit_counts[missing_url] == 2
        finally:
            await client.aclose()

    asyncio.run(_run_proxy_controls())

    # End-to-end route test: `/api/v1/thumb/{slot}.jpg` propagates upstreamStatus=429, durationMs > 0, and 429 hint
    data_dir = tmp_path / "state_thumb_tel"
    ytdlp_dir = tmp_path / "ytdlp_thumb_tel"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(publishRadioCatalog=False, enableCrossPlatformPrewarm=False))
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="thumb-list",
                title="Thumb 429 List",
                entries=[
                    PlaylistEntrySource(
                        url="https://cdn.example.com/video.mp4",
                        title="Wiki 429 Cover",
                        mediaType="video",
                        thumbnailUrl="https://upload.wikimedia.org/wikipedia/commons/thumb/1/12/Test.png/500px-Test.png",
                    )
                ],
            )
        ]
    )

    def _thumb_429_handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "20"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_thumb_429_handler))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        r = client.get("/api/v1/thumb/0.jpg")
        assert r.status_code == 502
        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        tel = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert len(tel["recentErrors"]) == 1
        err = tel["recentErrors"][0]
        assert err["source"] == "thumbnail"
        assert err["statusCode"] == 502
        assert err["upstreamStatus"] == 429
        assert err["durationMs"] > 0
        assert "429" in err["hint"] and "cooldown" in err["hint"].lower()


# =============================================================================
# Scenario 2: `noexec /tmp` Native `.so` Exclusion (`updater.py`)
# =============================================================================


def test_scenario2_noexec_tmp_ram_cache_excludes_all_native_extensions_and_brotli(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 2: sync_site_to_ram_cache mirrors pure-Python packages only, 0 .so/.pyd/.dll in RAM target."""
    ytdlp_root = tmp_path / "ytdlp"
    site_dir = ytdlp_root / "site"
    ram_target = tmp_path / "ram" / "vrvideo-ytdlp-site"

    # Pure-Python packages that MUST be mirrored into RAM cache
    (site_dir / "yt_dlp").mkdir(parents=True)
    (site_dir / "yt_dlp" / "__init__.py").write_text("# yt_dlp\n", encoding="utf-8")
    (site_dir / "yt_dlp" / "version.py").write_text("__version__ = '2026.12.26'\n", encoding="utf-8")
    (site_dir / "yt_dlp_ejs").mkdir(parents=True)
    (site_dir / "yt_dlp_ejs" / "__init__.py").write_text("# ejs\n", encoding="utf-8")
    (site_dir / "requests").mkdir(parents=True)
    (site_dir / "requests" / "__init__.py").write_text("# requests\n", encoding="utf-8")
    (site_dir / "__pycache__").mkdir(parents=True)
    (site_dir / "__pycache__" / "stale.pyc").write_bytes(b"\x00\x00")

    # Native packages & wrappers that MUST be excluded from noexec RAM cache
    (site_dir / "charset_normalizer").mkdir(parents=True)
    (site_dir / "charset_normalizer" / "__init__.py").write_text("# cn\n", encoding="utf-8")
    (site_dir / "charset_normalizer" / "md.cpython-312-x86_64-linux-gnu.so").write_bytes(b"\x7fELF")

    (site_dir / "_brotli.cpython-312-x86_64-linux-gnu.so").write_bytes(b"\x7fELF")
    (site_dir / "brotli.py").write_text("import _brotli\n", encoding="utf-8")

    (site_dir / "Cryptodome" / "Cipher").mkdir(parents=True)
    (site_dir / "Cryptodome" / "__init__.py").write_text("", encoding="utf-8")
    (site_dir / "Cryptodome" / "Cipher" / "_raw_aes.abi3.so").write_bytes(b"\x7fELF")

    (site_dir / "websockets").mkdir(parents=True)
    (site_dir / "websockets" / "__init__.py").write_text("", encoding="utf-8")
    (site_dir / "websockets" / "speedups.cpython-312-x86_64-linux-gnu.so").write_bytes(b"\x7fELF")

    (site_dir / "winmod").mkdir(parents=True)
    (site_dir / "winmod" / "native.pyd").write_bytes(b"MZ")
    (site_dir / "helper.dll").write_bytes(b"MZ")

    assert _entry_contains_native_extension(site_dir / "charset_normalizer") is True
    assert _entry_contains_native_extension(site_dir / "yt_dlp") is False

    updater = YtdlpUpdater(ytdlp_root)
    mirrored = updater.sync_site_to_ram_cache(ram_root=ram_target)
    assert mirrored == ram_target

    # Pure-Python packages copied
    assert (ram_target / "yt_dlp" / "version.py").is_file()
    assert (ram_target / "yt_dlp_ejs" / "__init__.py").is_file()
    assert (ram_target / "requests" / "__init__.py").is_file()

    # Native packages, brotli.py, and __pycache__ skipped
    for forbidden in (
        "charset_normalizer",
        "_brotli.cpython-312-x86_64-linux-gnu.so",
        "brotli.py",
        "Cryptodome",
        "websockets",
        "winmod",
        "helper.dll",
        "__pycache__",
    ):
        assert not (ram_target / forbidden).exists(), f"{forbidden} must be excluded from RAM mirror"

    # Zero native binaries anywhere under ram_target
    native_leftovers = [
        p
        for p in ram_target.rglob("*")
        if p.is_file() and (".so" in [s.lower() for s in p.suffixes] or p.suffix.lower() in (".pyd", ".dll"))
    ]
    assert native_leftovers == []

    # PYTHONPATH stays cleanly equal to str(ram_target) when env had no PYTHONPATH
    monkeypatch.delenv("PYTHONPATH", raising=False)
    cmd, env = updater.build_ytdlp_command(["--version"])
    assert "-m" in cmd and "yt_dlp" in cmd
    assert env["PYTHONPATH"] == str(ram_target)


# =============================================================================
# Scenario 3: TikTok Scoped Cookies + Cloudflare Retry + Negative Cache
# =============================================================================


def test_scenario3_scoped_cookies_hls_stripping_and_telemetry_redaction(tmp_path: Path) -> None:
    """Scenario 3A: Domain-scoped Cookie extraction across primary/fallback/fanout, HLS cross-origin strip, redaction."""
    raw_cookies = (
        "tt_chain_token=SECRET_TT_TOKEN_999==; Domain=.tiktok.com; Path=/; Secure; HttpOnly; "
        "msToken=MS_TOK_123; Domain=.tiktok.com; Path=/video; Secure; "
        "evil_cookie=LEAK_OTHER; Domain=.othercdn.com; Path=/; "
        "spoof_domain=LEAK_SPOOF; Domain=eviltiktok.com; Path=/; "
        "admin_only=LEAK_PATH; Domain=.tiktok.com; Path=/admin; "
        "crlf_bad=val\r\nX-Inject: 1; Domain=.tiktok.com; Path=/"
    )

    # Matching HTTPS TikTok video URL gets tt_chain_token + msToken ONLY
    hdr = _extract_scoped_cookie_header(
        raw_cookies,
        "https://v19-webapp-prime.tiktok.com/video/tos/clip.mp4",
    )
    assert hdr == "tt_chain_token=SECRET_TT_TOKEN_999==; msToken=MS_TOK_123"

    # Path mismatch drops msToken; Secure cookie rejected on cleartext http://
    hdr_root = _extract_scoped_cookie_header(raw_cookies, "https://v19-webapp-prime.tiktok.com/other/clip.mp4")
    assert hdr_root == "tt_chain_token=SECRET_TT_TOKEN_999=="
    assert _extract_scoped_cookie_header(raw_cookies, "http://v19-webapp-prime.tiktok.com/video/tos/clip.mp4") == ""
    assert _extract_scoped_cookie_header(raw_cookies, "https://eviltiktok.com/video/tos/clip.mp4") == "spoof_domain=LEAK_SPOOF"
    assert _extract_scoped_cookie_header(raw_cookies, "https://unrelated.example.org/video.mp4") == ""

    # sanitize_hls_headers allows Cookie up to 2048 chars (others capped at 512) and rejects CRLF
    long_cookie = "tt_chain_token=" + ("a" * 1800)
    san = sanitize_hls_headers(
        {
            "Cookie": long_cookie,
            "User-Agent": "U" * 700,
            "Referer": "https://www.tiktok.com/",
            "Authorization": "Bearer DROPME",
            "Origin": "https://bad.example\r\nEvil: 1",
        }
    )
    assert san["Cookie"] == long_cookie
    assert len(san["Cookie"]) == 1815
    assert len(san["User-Agent"]) == 512
    assert "Authorization" not in san
    assert "Origin" not in san
    assert sanitize_hls_headers({"Cookie": "a=1\r\nX-Bad: 1"}) == {}

    # Cross-origin stripping on redirect & inside HLS manifest rewriting
    same_hdrs = strip_cross_origin_auth_headers(
        san,
        "https://v19-webapp-prime.tiktok.com/video/index.m3u8",
        "https://v19-webapp-prime.tiktok.com/video/seg0.ts",
    )
    assert same_hdrs["Cookie"] == long_cookie
    cross_hdrs = strip_cross_origin_auth_headers(
        san,
        "https://v19-webapp-prime.tiktok.com/video/index.m3u8",
        "https://cdn-other.example.net/video/seg0.ts",
    )
    assert "Cookie" not in cross_hdrs
    assert cross_hdrs["Referer"] == "https://www.tiktok.com/"

    hls_store = HlsProxyStore()
    manifest = (
        "#EXTM3U\n"
        "#EXTINF:4.0,\n"
        "seg0.ts\n"
        "#EXTINF:4.0,\n"
        "https://cdn-other.example.net/cross_seg1.ts\n"
    )
    rewritten = rewrite_hls_manifest(
        manifest,
        "https://v19-webapp-prime.tiktok.com/video/index.m3u8",
        "https://vrvideo.example.org",
        hls_store,
        headers={"Cookie": "tt_chain_token=SECRET_TT_TOKEN_999==", "Referer": "https://www.tiktok.com/"},
    )
    tokens = re.findall(r"/api/v1/hls/([A-Za-z0-9_-]+)\.ts", rewritten)
    assert len(tokens) == 2
    same_seg_entry = hls_store.get(tokens[0])
    cross_seg_entry = hls_store.get(tokens[1])
    assert same_seg_entry is not None and same_seg_entry.headers.get("Cookie") == "tt_chain_token=SECRET_TT_TOKEN_999=="
    assert cross_seg_entry is not None and "Cookie" not in cross_seg_entry.headers

    # Primary + Fallback + Fan-out cookie attachment in MediaResolver
    tiktok_info = {
        "id": "741234567890",
        "title": "TikTok Scoped Cookie Demo",
        "webpage_url": "https://www.tiktok.com/@demo/video/741234567890",
        "is_live": False,
        "url": "https://v19-webapp-prime.tiktok.com/video/tos/1080p.mp4",
        "ext": "mp4",
        "vcodec": "avc1.640028",
        "acodec": "mp4a.40.2",
        "height": 1080,
        "http_headers": {"User-Agent": "Mozilla/5.0", "Referer": "https://www.tiktok.com/"},
        "cookies": raw_cookies,
        "formats": [
            {
                "format_id": "h264_720",
                "url": "https://v19-webapp-prime.tiktok.com/video/tos/720p.mp4",
                "ext": "mp4",
                "vcodec": "avc1.64001f",
                "acodec": "mp4a.40.2",
                "height": 720,
                "protocol": "https",
                "cookies": raw_cookies,
            }
        ],
    }

    # Direct fallback check
    fb_url, _fb_ct, fb_hdrs, _fb_audio = _select_fallback_stream(
        tiktok_info,
        "android",
        ServerSettings(),
        audio_only=False,
        source_url="https://www.tiktok.com/@demo/video/741234567890",
    )
    assert fb_url == "https://v19-webapp-prime.tiktok.com/video/tos/720p.mp4"
    assert fb_hdrs["Cookie"] == "tt_chain_token=SECRET_TT_TOKEN_999==; msToken=MS_TOK_123"

    async def _run_resolver() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp_cookie")
        resolver = MediaResolver(updater, resolve_dns=False)
        with patch.object(resolver, "_run_ytdlp_json", AsyncMock(return_value=tiktok_info)):
            pc_stream = await resolver.resolve_stream(
                "https://www.tiktok.com/@demo/video/741234567890",
                "pc",
                ServerSettings(),
            )
            assert pc_stream.http_headers["Cookie"] == "tt_chain_token=SECRET_TT_TOKEN_999==; msToken=MS_TOK_123"
            # Fan-out sibling platform (android) must ALSO carry scoped Cookie from cache!
            android_stream = await resolver.resolve_stream(
                "https://www.tiktok.com/@demo/video/741234567890",
                "android",
                ServerSettings(),
            )
            assert android_stream.from_cache is True
            assert android_stream.http_headers["Cookie"] == "tt_chain_token=SECRET_TT_TOKEN_999==; msToken=MS_TOK_123"

    asyncio.run(_run_resolver())

    # Telemetry redaction: Cookie header, dict repr, tt_chain_token/sid_tt/sessionid, RequestsDependencyWarning strip
    noisy_secret_text = (
        "/usr/local/lib/python3.12/site-packages/requests/__init__.py:113: "
        "RequestsDependencyWarning: urllib3 (2.6.3) or chardet (None)/charset_normalizer (3.4.4) doesn't match!\n"
        "  warnings.warn(\n"
        "Failed headers={'Cookie': 'tt_chain_token=SUPERSECRET_TT; sid_tt=SIDSECRET', 'User-Agent': 'VRVideo'}\n"
        "Cookie: tt_chain_token=RAW_SECRET_999; sessionid=SESS_SECRET_888\n"
        "tt_chain_token=BARE_SECRET_777"
    )
    sanitized_txt = sanitize_diagnostic_text(noisy_secret_text)
    assert "RequestsDependencyWarning" not in sanitized_txt
    for secret in ("SUPERSECRET_TT", "SIDSECRET", "RAW_SECRET_999", "SESS_SECRET_888", "BARE_SECRET_777"):
        assert secret not in sanitized_txt
    assert "'User-Agent': 'VRVideo'" in sanitized_txt

    sanitized_url = sanitize_diagnostic_url(
        "https://v19.tiktok.com/video.mp4?tt_chain_token=URL_TT_SECRET&sid_tt=URL_SID&sessionid=URL_SESS&ok=1"
    )
    for secret in ("URL_TT_SECRET", "URL_SID", "URL_SESS"):
        assert secret not in sanitized_url
    assert "ok=1" in sanitized_url


def test_scenario3_cloudflare_impersonate_retry_and_unsupported_url_negative_cache(tmp_path: Path) -> None:
    """Scenario 3B: 1x generic:impersonate Cloudflare retry, 45s Unsupported URL neg-cache + flood guard."""
    assert DEFAULT_NEGATIVE_CACHE_TTL_SECONDS == 45.0

    # Permanent vs non-cacheable negative patterns
    assert _is_cacheable_negative_error(ExtractionError("yt-dlp failed", stderr="ERROR: Unsupported URL: https://tv.blue.ch/")) is True
    assert _is_cacheable_negative_error(ExtractionError("yt-dlp failed", stderr="ERROR: No video formats found!")) is True
    assert _is_cacheable_negative_error(ExtractionError("yt-dlp failed", stderr="Got HTTP Error 403 caused by Cloudflare anti-bot challenge")) is True
    # Transients MUST remain non-cacheable
    assert _is_cacheable_negative_error(ExtractionError("Media extraction timed out.")) is False
    assert _is_cacheable_negative_error(ExtractionError("HTTP Error 429: Too Many Requests")) is False
    assert _is_cacheable_negative_error(ExtractionError("HTTP Error 503: Service Unavailable")) is False

    cf_exc = ExtractionError(
        "yt-dlp failed",
        stderr="ERROR: [generic] clip: Got HTTP Error 403 caused by Cloudflare anti-bot challenge; try again with --extractor-args generic:impersonate",
    )
    assert _needs_generic_impersonate_retry(cf_exc) is True

    async def _run_resolver_cases() -> None:
        now = [2000.0]
        updater = YtdlpUpdater(tmp_path / "ytdlp_cf")
        resolver = MediaResolver(updater, resolve_dns=False, clock=lambda: now[0])
        settings = ServerSettings()
        mock_http = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    403,
                    text="<html><title>Just a moment...</title>Cloudflare Turnstile</html>",
                    headers={"Content-Type": "text/html"},
                )
            )
        )
        try:
            # 1. Cloudflare 403 -> automatic 1x retry with --extractor-args generic:impersonate (timeout_s=25.0) succeeds!
            cf_calls: list[tuple[list[str], float]] = []

            async def _cf_then_ok(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
                cf_calls.append((list(args), timeout_s))
                if len(cf_calls) == 1:
                    raise cf_exc
                return {
                    "title": "TLS Cloudflare Unlocked",
                    "url": "https://cdn.example.org/unlocked.mp4",
                    "ext": "mp4",
                    "vcodec": "avc1.64001f",
                    "acodec": "mp4a.40.2",
                    "is_live": False,
                }

            with patch.object(resolver, "_run_ytdlp_json", side_effect=_cf_then_ok):
                resolved = await resolver.resolve_stream(
                    "https://tls-only.example.org/watch/1",
                    "pc",
                    settings,
                    http_client=mock_http,
                )
            assert resolved.stream_url == "https://cdn.example.org/unlocked.mp4"
            assert len(cf_calls) == 2
            retry_args, retry_timeout = cf_calls[1]
            assert "--extractor-args" in retry_args
            assert retry_args[retry_args.index("--extractor-args") + 1] == "generic:impersonate"
            assert retry_timeout == 25.0

            # 2. Interactive Turnstile (impersonate retry ALSO fails) -> stops after 2 calls & negatively caches!
            turnstile_calls = {"n": 0}

            async def _cf_always_fail(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
                turnstile_calls["n"] += 1
                raise cf_exc

            with patch.object(resolver, "_run_ytdlp_json", side_effect=_cf_always_fail):
                with pytest.raises(ExtractionError) as first_cf:
                    await resolver.resolve_stream(
                        "https://pixabay.com/videos/id-104/",
                        "pc",
                        settings,
                        http_client=mock_http,
                    )
                assert first_cf.value.from_negative_cache is False
                assert turnstile_calls["n"] == 2  # 1 primary + 1 generic:impersonate retry, zero looping!

                # Repeat hit inside 45s TTL comes from negative cache with 0 yt-dlp calls
                with pytest.raises(ExtractionError) as cached_cf:
                    await resolver.resolve_stream(
                        "https://pixabay.com/videos/id-104/",
                        "pc",
                        settings,
                        http_client=mock_http,
                    )
                assert cached_cf.value.from_negative_cache is True
                assert turnstile_calls["n"] == 2
                assert resolver.peek_negative_cache("https://pixabay.com/videos/id-104/", "pc") is not None

            # 3. Unsupported URL -> cached 45s, repeat sets from_negative_cache=True without spawning yt-dlp
            unsup_calls = {"n": 0}

            async def _unsup_fail(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
                unsup_calls["n"] += 1
                raise ExtractionError("yt-dlp failed", stderr="ERROR: Unsupported URL: https://tv.blue.ch/live")

            with patch.object(resolver, "_run_ytdlp_json", side_effect=_unsup_fail):
                with pytest.raises(ExtractionError) as e1:
                    await resolver.resolve_stream(
                        "https://tv.blue.ch/live",
                        "pc",
                        settings,
                        http_client=mock_http,
                    )
                assert e1.value.from_negative_cache is False
                assert unsup_calls["n"] == 1

                now[0] += 30.0  # Still inside 45s TTL
                with pytest.raises(ExtractionError) as e2:
                    await resolver.resolve_stream(
                        "https://tv.blue.ch/live",
                        "pc",
                        settings,
                        http_client=mock_http,
                    )
                assert e2.value.from_negative_cache is True
                assert unsup_calls["n"] == 1

                now[0] += 20.0  # Past 45s TTL -> expires cleanly
                assert resolver.peek_negative_cache("https://tv.blue.ch/live", "pc") is None
        finally:
            await mock_http.aclose()

    asyncio.run(_run_resolver_cases())

    # End-to-end flood guard via `/api/v1/r/pc`: 5 retries on Unsupported URL -> ONLY 1 telemetry error & 1 webhook!
    data_dir = tmp_path / "state_flood"
    ytdlp_dir = tmp_path / "ytdlp_flood"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(relayEnabled=True, publishRadioCatalog=False, enableCrossPlatformPrewarm=False))
    mock_relay_http = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(404, text="<html>Not a direct stream</html>", headers={"Content-Type": "text/html"})
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_relay_http,
    )

    ytdlp_fail = AsyncMock(
        side_effect=ExtractionError("yt-dlp failed", stderr="ERROR: Unsupported URL: https://serienstream.si/demo")
    )
    with (
        patch.object(resolver, "_run_ytdlp_json", ytdlp_fail),
        patch.object(app.state.runtime.webhook_dispatcher, "record_ytdlp_error") as webhook_mock,
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        for _ in range(5):
            r = client.get("/api/v1/r/pc", params={"u": "https://serienstream.si/demo"})
            assert r.status_code == 502
            assert r.json()["error"]["code"] == "EXTRACTION_FAILED"

        assert ytdlp_fail.await_count == 1
        assert webhook_mock.call_count == 1
        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        tel = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert len(tel["errorEvents"]) == 1
        assert tel["errorEvents"][0]["durationMs"] > 0
        assert "drm" in tel["errorEvents"][0]["hint"].lower() or "unsupported" in tel["errorEvents"][0]["detail"].lower()


# =============================================================================
# Scenario 4: Unified Multi-Resume VOD Proxy + Real `durationMs` & Hints
# =============================================================================


def test_scenario4_unified_4x_vod_resume_body_iter_and_pt_iter_plus_403_and_hints(tmp_path: Path) -> None:
    """Scenario 4: 4x forward-progress resume on BOTH body_iter & _pt_iter, 403 resume status, durationMs & hints."""
    assert MAX_MIDSTREAM_VOD_RESUMES == 4
    assert MIDSTREAM_VOD_RESUME_BACKOFFS == (0.15, 0.30, 0.50, 0.75)

    # AST audit: EVERY runtime.telemetry.record_error(...) call in main.py passes duration_ms
    tree = ast.parse(MAIN_PY_PATH.read_text(encoding="utf-8"))
    record_error_calls = 0
    missing_duration: list[int] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "record_error"
            and isinstance(node.func.value, ast.Attribute)
            and node.func.value.attr == "telemetry"
        ):
            record_error_calls += 1
            kw_names = {kw.arg for kw in node.keywords if kw.arg}
            if "duration_ms" not in kw_names:
                missing_duration.append(node.lineno)
    assert record_error_calls >= 25
    assert missing_duration == [], f"record_error() missing duration_ms at lines: {missing_duration}"

    # Verify new diagnostic hints in telemetry.py
    assert "drm" in _infer_error_hint(
        source="yt-dlp",
        status_code=502,
        upstream_status=0,
        message="ERROR: Unsupported URL: https://tv.blue.ch",
        detail="",
        target_url="https://tv.blue.ch",
    ).lower()
    assert "cloudflare" in _infer_error_hint(
        source="yt-dlp",
        status_code=502,
        upstream_status=0,
        message="Got HTTP 403 Cloudflare generic:impersonate",
        detail="",
        target_url="https://pixabay.com/videos/id-104/",
    ).lower()
    assert "429" in _infer_error_hint(
        source="thumbnail",
        status_code=502,
        upstream_status=429,
        message="Upstream 429",
        detail="",
        target_url="https://upload.wikimedia.org/logo.png",
    )
    assert "415" in _infer_error_hint(
        source="thumbnail",
        status_code=415,
        upstream_status=0,
        message="Unsupported SVG",
        detail="",
        target_url="https://cdn.example.com/logo.svg",
    )

    data_dir = tmp_path / "state_vod_v219"
    ytdlp_dir = tmp_path / "ytdlp_vod_v219"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="vod-v219",
                title="Multi-Resume VODs",
                entries=[
                    PlaylistEntrySource(
                        url="https://media.esa.int/videos/full-4x.mp4",
                        title="Full Stream 4x Resume",
                        mediaType="video",
                    ),
                    PlaylistEntrySource(
                        url="https://media.esa.int/videos/pt-4x.mp4",
                        title="Oversized Range Passthrough 4x Resume",
                        mediaType="video",
                    ),
                    PlaylistEntrySource(
                        url="https://media.esa.int/videos/resume-403.mp4",
                        title="Resume Rejected 403",
                        mediaType="video",
                    ),
                    PlaylistEntrySource(
                        url="https://media.esa.int/videos/zero-progress.mp4",
                        title="Zero Progress Drop",
                        mediaType="video",
                    ),
                ],
            )
        ]
    )

    payload = bytes((i * 41 + 13) % 256 for i in range(2560))  # 5 x 512-byte segments
    full_ranges_seen: list[str | None] = []
    pt_ranges_seen: list[str | None] = []
    zero_prog_calls = {"n": 0}

    class _MultiResumeTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            path = request.url.path
            rng = request.headers.get("range")

            if path.endswith("/full-4x.mp4"):
                full_ranges_seen.append(rng)
                idx = len(full_ranges_seen) - 1  # 0..4
                start = idx * 512
                chunk = payload[start : start + 512]
                drop = httpx.RemoteProtocolError(f"drop #{idx + 1}") if idx < 4 else None
                if idx == 0:
                    return httpx.Response(
                        200,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(payload)),
                            "Accept-Ranges": "bytes",
                        },
                        stream=_ChunkedByteStream([chunk], drop_exc=drop),
                    )
                assert rng == f"bytes={start}-"
                return httpx.Response(
                    206,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(payload) - start),
                        "Content-Range": f"bytes {start}-{len(payload) - 1}/{len(payload)}",
                        "Accept-Ranges": "bytes",
                    },
                    stream=_ChunkedByteStream([chunk], drop_exc=drop),
                )

            if path.endswith("/pt-4x.mp4"):
                pt_ranges_seen.append(rng)
                idx = len(pt_ranges_seen) - 1  # 0..4
                start = idx * 512
                end = len(payload) - 1
                chunk = payload[start : start + 512]
                drop = httpx.RemoteProtocolError(f"pt drop #{idx + 1}") if idx < 4 else None
                assert rng == f"bytes={start}-{end}"
                return httpx.Response(
                    206,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(end - start + 1),
                        "Content-Range": f"bytes {start}-{end}/{len(payload) * 2}",
                        "Accept-Ranges": "bytes",
                    },
                    stream=_ChunkedByteStream([chunk], drop_exc=drop),
                )

            if path.endswith("/resume-403.mp4"):
                if rng is None:
                    return httpx.Response(
                        200,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(payload)),
                            "Accept-Ranges": "bytes",
                        },
                        stream=_ChunkedByteStream(
                            [payload[:512]],
                            drop_exc=httpx.RemoteProtocolError("esa dropped at 512"),
                        ),
                    )
                return httpx.Response(403, text="Rate limited on resume")

            if path.endswith("/zero-progress.mp4"):
                zero_prog_calls["n"] += 1
                if zero_prog_calls["n"] == 1:
                    return httpx.Response(
                        200,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(payload)),
                            "Accept-Ranges": "bytes",
                        },
                        stream=_ChunkedByteStream(
                            [payload[:512]],
                            drop_exc=httpx.RemoteProtocolError("drop after 512"),
                        ),
                    )
                # Resume returns 206 but immediately drops with 0 bytes delivered -> MUST NOT loop!
                return httpx.Response(
                    206,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(payload) - 512),
                        "Content-Range": f"bytes 512-{len(payload) - 1}/{len(payload)}",
                        "Accept-Ranges": "bytes",
                    },
                    stream=_ChunkedByteStream(
                        [],
                        drop_exc=httpx.RemoteProtocolError("immediate zero-progress drop"),
                    ),
                )

            return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=_MultiResumeTransport(), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    # Force bounded Range bytes=0-2559 (2560 B) through oversized `_pt_iter` passthrough path!
    app.state.runtime.vod_range_cache.max_entry_bytes = 512

    sleep_delays: list[float] = []

    async def _fast_sleep(delay: float) -> None:
        sleep_delays.append(delay)

    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with (
        patch("app.main.asyncio.sleep", side_effect=_fast_sleep),
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}

        # 1. `body_iter` full stream recovers across ALL 4 sequential drops with progressive backoff
        r_full = client.get("/api/v1/m/pc/0", headers=traefik)
        assert r_full.status_code == 200
        assert r_full.content == payload
        assert full_ranges_seen == [None, "bytes=512-", "bytes=1024-", "bytes=1536-", "bytes=2048-"]
        assert sleep_delays == [0.15, 0.30, 0.50, 0.75]

        # 2. `_pt_iter` oversized bounded Range recovers across ALL 4 sequential drops with exact end bound
        sleep_delays.clear()
        r_pt = client.get("/api/v1/m/pc/1", headers={**traefik, "Range": "bytes=0-2559"})
        assert r_pt.status_code == 206
        assert r_pt.content == payload
        assert pt_ranges_seen == [
            "bytes=0-2559",
            "bytes=512-2559",
            "bytes=1024-2559",
            "bytes=1536-2559",
            "bytes=2048-2559",
        ]
        assert sleep_delays == [0.15, 0.30, 0.50, 0.75]

        tel_clean = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert tel_clean["recentErrors"] == []

        # 3. Resume rejected with HTTP 403 -> aborts cleanly (0 HTTP 500), records upstreamStatus=403 & durationMs > 0
        r_403 = client.get("/api/v1/m/pc/2", headers=traefik)
        assert r_403.status_code == 200
        assert r_403.content == payload[:512]
        tel_403 = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert len(tel_403["recentErrors"]) == 1
        err_403 = tel_403["recentErrors"][0]
        assert err_403["statusCode"] == 502
        assert err_403["upstreamStatus"] == 403
        assert err_403["durationMs"] > 0
        assert "resume HTTP 403" in err_403["detail"]

        # 4. Zero-progress drop stops immediately after 1 resume (does NOT burn 4 attempts)
        r_zp = client.get("/api/v1/m/pc/3", headers=traefik)
        assert r_zp.status_code == 200
        assert r_zp.content == payload[:512]
        assert zero_prog_calls["n"] == 2


# =============================================================================
# Scenario 5: Real-Time Web-Remote User Error Feedback & 5-Language i18n
# =============================================================================


def test_scenario5_error_classifier_and_room_status_transitions() -> None:
    """Scenario 5A: All 12 classify_user_media_error() codes (0 secret leaks) + RoomManager status transitions."""
    cases: list[tuple[dict[str, Any], str]] = [
        ({"error_text": "Got HTTP Error 403 caused by Cloudflare anti-bot (generic:impersonate) token=SECRET1"}, "CLOUDFLARE_BLOCKED"),
        ({"error_text": "ERROR: Unsupported URL: https://tv.blue.ch/?api_key=SECRET2"}, "UNSUPPORTED_URL"),
        ({"error_text": "Sign in to confirm you're not a bot. Use --cookies"}, "BOT_CHECK"),
        ({"error_text": "ERROR: [twitch] channel is offline right now"}, "OFFLINE"),
        ({"error_text": "Private video. This video is unavailable", "upstream_status": 404}, "PRIVATE_OR_UNAVAILABLE"),
        ({"error_text": "The uploader has not made this video available in your country (geo-blocked)"}, "GEO_BLOCKED"),
        ({"error_text": "Upstream returned HTTP 403 Forbidden", "upstream_status": 403}, "UPSTREAM_FORBIDDEN"),
        ({"error_text": "Upstream returned HTTP 401 Unauthorized", "upstream_status": 401}, "UPSTREAM_AUTH_REQUIRED"),
        ({"error_text": "Too Many Requests", "upstream_status": 429}, "UPSTREAM_RATE_LIMITED"),
        ({"error_text": "Media extraction timed out", "status_code": 504}, "TIMEOUT"),
        ({"error_text": "Mid-stream RemoteProtocolError: peer closed connection"}, "MIDSTREAM_DROP"),
        ({"error_text": "Unknown opaque failure xyz"}, "EXTRACTION_FAILED"),
    ]
    seen_codes: set[str] = set()
    for kwargs, expected_code in cases:
        code, msg = classify_user_media_error(**kwargs)
        assert code == expected_code
        assert isinstance(msg, str) and 10 <= len(msg) <= 160
        assert "SECRET1" not in msg and "SECRET2" not in msg
        seen_codes.add(code)
    assert seen_codes == set(ALL_12_REASON_CODES)

    # RoomManager camelCase fields & idempotent revision discipline
    rm = RoomManager()
    item = rm.enqueue(
        1,
        source_url="https://example.org/watch/abc",
        title="Pending Test",
        initial_playback_status="pending",
    )
    d_pending = item.to_state_item()
    assert d_pending["playbackStatus"] == "pending"
    assert d_pending["errorCode"] == ""
    assert d_pending["errorMessage"] == ""
    assert d_pending["errorAt"] == ""

    rev_before = rm.get_state(1)["revision"]
    # Transition pending -> error bumps revision once
    assert rm.set_item_playback_status(
        1,
        dyn_slot=item.dyn_slot,
        status="error",
        error_code="CLOUDFLARE_BLOCKED",
        error_message="Blocked by Cloudflare",
    ) is True
    rev_err = rm.get_state(1)["revision"]
    assert rev_err == rev_before + 1
    d_err = item.to_state_item()
    assert d_err["playbackStatus"] == "error"
    assert d_err["errorCode"] == "CLOUDFLARE_BLOCKED"
    assert d_err["errorMessage"] == "Blocked by Cloudflare"
    assert d_err["errorAt"] != ""

    # Duplicate identical error update is a no-op (prevents SSE churn!)
    assert rm.set_item_playback_status(
        1,
        dyn_slot=item.dyn_slot,
        status="error",
        error_code="CLOUDFLARE_BLOCKED",
        error_message="Blocked by Cloudflare",
    ) is False
    assert rm.get_state(1)["revision"] == rev_err

    # Transition error -> ready clears error fields & bumps revision
    assert rm.set_item_playback_status(1, dyn_slot=item.dyn_slot, status="ready") is True
    d_ready = item.to_state_item()
    assert d_ready["playbackStatus"] == "ready"
    assert d_ready["errorCode"] == ""
    assert d_ready["errorMessage"] == ""
    assert d_ready["errorAt"] == ""


def test_scenario5_enqueue_422_precheck_prewarm_and_dyn_sse_error_push(tmp_path: Path) -> None:
    """Scenario 5B: 422 neg-cache pre-check, prewarm failure -> SSE error, /api/v1/dyn failure & recovery -> SSE."""
    data_dir = tmp_path / "state_webremote_v219"
    ytdlp_dir = tmp_path / "ytdlp_webremote_v219"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=True,
            publishRadioCatalog=False,
        )
    )

    mp4_bytes = b"\x00\x00\x00\x18ftypmp42" + (b"OK_MP4_STREAM___" * 16)

    def _http_handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/forbidden.mp4":
            return httpx.Response(403, text="Forbidden CDN")
        if req.url.path == "/good.mp4":
            return httpx.Response(
                200,
                content=mp4_bytes,
                headers={"Content-Type": "video/mp4", "Content-Length": str(len(mp4_bytes))},
            )
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_http_handler))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    async def _fake_ytdlp(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict[str, Any]:
        target = args[-1]
        if "tv.blue.ch" in target:
            raise ExtractionError("yt-dlp failed", stderr="ERROR: Unsupported URL: https://tv.blue.ch/live")
        if "pixabay.com" in target:
            raise ExtractionError(
                "yt-dlp failed",
                stderr="ERROR: Got HTTP Error 403 caused by Cloudflare anti-bot challenge",
            )
        return {
            "title": "Working Stream",
            "url": "https://cdn.example.org/good.mp4",
            "ext": "mp4",
            "vcodec": "avc1.64001f",
            "acodec": "mp4a.40.2",
            "is_live": False,
        }

    # Subscribe to SSE queue for room 1 directly on runtime
    sse_queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    with (
        patch.object(resolver, "_run_ytdlp_json", side_effect=_fake_ytdlp) as ytdlp_spy,
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        app.state.runtime._sse_room_subscribers.setdefault(1, set()).add(sse_queue)

        # 1. Enqueue unknown unsupported URL -> 201 Created, background prewarm fails -> playbackStatus='error' + SSE!
        r_enq1 = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://tv.blue.ch/live", "title": "Blue TV DRM", "playNow": True},
        )
        assert r_enq1.status_code == 201
        state1 = client.get("/api/v1/rooms/1/state.json").json()
        assert len(state1["items"]) == 1
        item1 = state1["items"][0]
        assert item1["playbackStatus"] == "error"
        assert item1["errorCode"] == "UNSUPPORTED_URL"
        assert item1["errorMessage"] != ""
        assert item1["errorAt"] != ""

        sse_events_1: list[dict[str, Any]] = []
        while not sse_queue.empty():
            ev = sse_queue.get_nowait()
            if ev is not None:
                sse_events_1.append(ev)
        assert any(ev.get("event") == "state" for ev in sse_events_1)

        # 2. Re-submitting the SAME known-bad URL hits peek_negative_cache -> immediate HTTP 422 + reasonCode!
        calls_before_422 = ytdlp_spy.call_count
        r_422 = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://tv.blue.ch/live", "title": "Blue TV Retry", "playNow": True},
        )
        assert r_422.status_code == 422
        body_422 = r_422.json()
        assert body_422["error"]["code"] == "EXTRACTION_FAILED"
        assert body_422["error"]["details"]["reasonCode"] == "UNSUPPORTED_URL"
        assert ytdlp_spy.call_count == calls_before_422

        # 3. Direct URL returning HTTP 403 on `/api/v1/dyn/pc/{dynSlot}` marks item error + pushes SSE!
        while not sse_queue.empty():
            sse_queue.get_nowait()
        r_enq_403 = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://cdn.example.org/forbidden.mp4", "title": "Forbidden Direct", "playNow": True},
        )
        assert r_enq_403.status_code == 201
        dyn_slot_403 = r_enq_403.json()["item"]["dynSlot"]

        # Drain enqueue SSE, then trigger live playback failure on /api/v1/dyn/pc/{dyn_slot}
        while not sse_queue.empty():
            sse_queue.get_nowait()
        r_dyn_403 = client.get(f"/api/v1/dyn/pc/{dyn_slot_403}")
        assert r_dyn_403.status_code == 502

        state_after_403 = client.get("/api/v1/rooms/1/state.json").json()
        matching_403 = [it for it in state_after_403["items"] if it["dynSlot"] == dyn_slot_403]
        assert len(matching_403) == 1
        assert matching_403[0]["playbackStatus"] == "error"
        assert matching_403[0]["errorCode"] == "UPSTREAM_FORBIDDEN"

        sse_events_403: list[dict[str, Any]] = []
        while not sse_queue.empty():
            ev = sse_queue.get_nowait()
            if ev is not None:
                sse_events_403.append(ev)
        assert any(ev.get("event") == "state" for ev in sse_events_403)

        # 4. Working URL via `/api/v1/dyn/pc/{dynSlot}` returns 200 and keeps playbackStatus='ready'
        r_enq_ok = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://cdn.example.org/good.mp4", "title": "Good Direct", "playNow": True},
        )
        assert r_enq_ok.status_code == 201
        dyn_slot_ok = r_enq_ok.json()["item"]["dynSlot"]
        r_dyn_ok = client.get(f"/api/v1/dyn/pc/{dyn_slot_ok}")
        assert r_dyn_ok.status_code == 200
        assert r_dyn_ok.content == mp4_bytes
        state_ok = client.get("/api/v1/rooms/1/state.json").json()
        matching_ok = [it for it in state_ok["items"] if it["dynSlot"] == dyn_slot_ok]
        assert matching_ok[0]["playbackStatus"] == "ready"
        assert matching_ok[0]["errorCode"] == ""


def test_scenario5_portal_html_banner_12_codes_5_locales_and_extract_error_msg(tmp_path: Path) -> None:
    """Scenario 5C: PORTAL_HTML banner/XSS guards + Node VM check of all 12 reasonCodes x 5 locales & 422 envelope."""
    assert 'id="nowPlayingErrorBanner"' in PORTAL_HTML
    assert 'role="alert"' in PORTAL_HTML
    assert "function formatReasonCodeMessage(" in PORTAL_HTML
    assert "stagePlaybackErrorTitle" in PORTAL_HTML

    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in PORTAL_HTML

    for code in ALL_12_REASON_CODES:
        assert f'"{code}"' in PORTAL_HTML, f"Missing reasonCode mapping in PORTAL_HTML: {code}"

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to validate PORTAL_HTML error localization"
    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None

    js_file = tmp_path / "portal_v219_script.js"
    js_file.write_text(script_match.group(1), encoding="utf-8")
    syntax_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert syntax_proc.returncode == 0, f"node --check failed:\n{syntax_proc.stderr}"

    harness = r"""
const fs = require("fs");
const vm = require("vm");
const src = fs.readFileSync(process.argv[2], "utf8").replace(/\r\n/g, "\n");
const codes = JSON.parse(process.argv[3]);
const locales = ["en", "de", "ja", "fr", "es"];

// Extract I18N, t, formatReasonCodeMessage, extractErrorMsg cleanly via sandbox
const sandbox = {
  console,
  window: { location: { origin: "https://vrvideo.example.org", search: "", hash: "" } },
  document: {
    documentElement: { lang: "en" },
    title: "",
    getElementById: () => null,
    querySelectorAll: () => [],
  },
  localStorage: { getItem: () => null, setItem: () => {} },
  navigator: { language: "en" },
};
// Evaluate only the i18n & core helper slice up to end of extractErrorMsg (stripping outer IIFE opener)
const iifeMatch = /^\s*\(function\s*\(\)\s*\{/.exec(src);
const bodyStart = iifeMatch ? iifeMatch[0].length : 0;
const endIdx = src.indexOf("function extractErrorMsg(");
if (endIdx < 0) process.exit(10);
const closeIdx = src.indexOf("\n}\n", endIdx);
const sliceEnd = closeIdx >= 0 ? closeIdx + 3 : src.length;
vm.runInNewContext(src.slice(bodyStart, sliceEnd) + "\nthis.__exports = { I18N, t, formatReasonCodeMessage, extractErrorMsg, setLang: (l) => { currentLang = l; } };", sandbox);

const { I18N, formatReasonCodeMessage, extractErrorMsg, setLang } = sandbox.__exports;

for (const lang of locales) {
  setLang(lang);
  const seenMsgs = new Set();
  for (const code of codes) {
    const msg = formatReasonCodeMessage(code, "FALLBACK_SHOULD_NOT_BE_USED");
    if (!msg || msg === "FALLBACK_SHOULD_NOT_BE_USED" || msg.startsWith("errReason")) {
      console.error("Bad localized message for", lang, code, msg);
      process.exit(11);
    }
    seenMsgs.add(msg);
  }
  if (seenMsgs.size !== codes.length) {
    console.error("Duplicate reason messages in locale", lang, seenMsgs.size, codes.length);
    process.exit(12);
  }
  // Verify exact FastAPI v1 ErrorEnvelope 422 shape: { error: { code: "EXTRACTION_FAILED", message: "...", details: { reasonCode: "UNSUPPORTED_URL" } } }
  const env422 = {
    error: {
      code: "EXTRACTION_FAILED",
      message: "English fallback",
      details: { reasonCode: "UNSUPPORTED_URL" },
    },
  };
  const extracted = extractErrorMsg(env422, "generic");
  if (extracted !== I18N[lang].errReasonUnsupportedUrl) {
    console.error("422 ErrorEnvelope unwrap mismatch for", lang, extracted);
    process.exit(13);
  }
  // Also verify flat body.reasonCode shape
  const flat422 = { reasonCode: "CLOUDFLARE_BLOCKED", error: "English fallback" };
  if (extractErrorMsg(flat422, "generic") !== I18N[lang].errReasonCloudflare) {
    console.error("Flat reasonCode unwrap mismatch for", lang);
    process.exit(14);
  }
}
process.stdout.write("OK_12x5");
"""
    harness_file = tmp_path / "check_v219_i18n.js"
    harness_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), json.dumps(list(ALL_12_REASON_CODES))],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Node VM check failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert proc.stdout.strip() == "OK_12x5"
