from __future__ import annotations

import asyncio
import struct
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.thumbnails import (
    ThumbnailError,
    ThumbnailProxy,
    detect_image_magic,
    extract_image_dimensions,
    extract_jellyfin_thumbnail_url,
)


def _make_minimal_jpeg(width: int = 128, height: int = 128, pad_bytes: int = 32) -> bytes:
    """Build a synthetic JPEG header with valid magic bytes and SOF0 dimensions."""
    # SOI + SOF0 (precision=8, height, width, 1 component) + padding + EOI
    sof0_payload = struct.pack(">BHHBBBB", 8, height, width, 1, 1, 0x11, 0)
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + sof0 + (b"\x00" * pad_bytes) + b"\xff\xd9"


def _make_minimal_png(width: int = 64, height: int = 64, pad_bytes: int = 16) -> bytes:
    """Build a synthetic PNG header with valid signature and IHDR width/height."""
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + ihdr + (b"\x00" * pad_bytes)


def _make_minimal_webp(pad_bytes: int = 32) -> bytes:
    payload = b"VP8 " + (b"\x00" * pad_bytes)
    return b"RIFF" + struct.pack("<I", 4 + len(payload)) + b"WEBP" + payload


def test_magic_and_dimension_helpers() -> None:
    jpg = _make_minimal_jpeg(320, 180)
    assert detect_image_magic(jpg) == "image/jpeg"
    assert extract_image_dimensions(jpg, "image/jpeg") == (320, 180)

    png = _make_minimal_png(1024, 768)
    assert detect_image_magic(png) == "image/png"
    assert extract_image_dimensions(png, "image/png") == (1024, 768)

    webp = _make_minimal_webp()
    assert detect_image_magic(webp) == "image/webp"
    assert detect_image_magic(b"<html>bad</html>") is None


def test_extract_jellyfin_thumbnail_url() -> None:
    url = extract_jellyfin_thumbnail_url("https://media.example.com/", "item 123", max_width=512, quality=80)
    assert url == "https://media.example.com/Items/item%20123/Images/Primary?maxWidth=512&quality=80"


def test_ssrf_blocks_private_ip_and_private_redirect() -> None:
    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/redir-private":
                return httpx.Response(302, headers={"Location": "http://127.0.0.1/secret.jpg"})
            return httpx.Response(200, content=_make_minimal_jpeg(), headers={"Content-Type": "image/jpeg"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        proxy = ThumbnailProxy(http_client=client, dns_resolver=lambda _: ["93.184.216.34"])
        try:
            with pytest.raises(ThumbnailError) as exc1:
                await proxy.fetch_thumbnail("http://127.0.0.1/cover.jpg")
            assert exc1.value.status_code == 400

            with pytest.raises(ThumbnailError) as exc2:
                await proxy.fetch_thumbnail("file:///etc/passwd")
            assert exc2.value.status_code == 400

            with pytest.raises(ThumbnailError) as exc3:
                await proxy.fetch_thumbnail("https://cdn.example.com/redir-private")
            assert exc3.value.status_code == 400
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_content_type_whitelist_magic_validation_and_size_limit() -> None:
    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/html":
                return httpx.Response(200, content=b"<html>nope</html>", headers={"Content-Type": "text/html"})
            if request.url.path == "/svg":
                return httpx.Response(200, content=b"<svg/>", headers={"Content-Type": "image/svg+xml"})
            if request.url.path == "/spoof":
                return httpx.Response(200, content=b"<html>spoofed</html>", headers={"Content-Type": "image/jpeg"})
            if request.url.path == "/too-big-header":
                return httpx.Response(
                    200,
                    content=b"\xff\xd8\xff",
                    headers={"Content-Type": "image/jpeg", "Content-Length": str(5 * 1024 * 1024)},
                )
            if request.url.path == "/too-big-body":
                return httpx.Response(
                    200,
                    content=b"\xff\xd8\xff" + (b"\x00" * 5000),
                    headers={"Content-Type": "image/jpeg"},
                )
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        proxy = ThumbnailProxy(
            http_client=client,
            dns_resolver=lambda _: ["93.184.216.34"],
            max_upstream_bytes=4096,
            ffmpeg_path=None,
        )
        try:
            for path in ("/html", "/svg", "/spoof"):
                with pytest.raises(ThumbnailError) as exc:
                    await proxy.fetch_thumbnail(f"https://cdn.example.com{path}")
                assert exc.value.status_code == 415

            for path in ("/too-big-header", "/too-big-body"):
                with pytest.raises(ThumbnailError) as exc:
                    await proxy.fetch_thumbnail(f"https://cdn.example.com{path}")
                assert exc.value.status_code == 413
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_webp_and_oversized_png_convert_to_jpeg_via_ffmpeg_and_fallback_when_missing() -> None:
    async def _run() -> None:
        webp_bytes = _make_minimal_webp()
        big_png = _make_minimal_png(1920, 1080)
        small_jpg = _make_minimal_jpeg(256, 256)
        converted_jpg = _make_minimal_jpeg(512, 288)

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/cover.webp":
                return httpx.Response(200, content=webp_bytes, headers={"Content-Type": "image/webp"})
            if request.url.path == "/big.png":
                return httpx.Response(200, content=big_png, headers={"Content-Type": "image/png"})
            if request.url.path == "/small.jpg":
                return httpx.Response(200, content=small_jpg, headers={"Content-Type": "image/jpeg"})
            return httpx.Response(404)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            # 1. With ffmpeg present (mocked subprocess returning JPEG)
            proxy = ThumbnailProxy(
                http_client=client,
                dns_resolver=lambda _: ["93.184.216.34"],
                ffmpeg_path="/usr/bin/ffmpeg",
            )

            class FakeProc:
                returncode = 0

                async def communicate(self, input: bytes | None = None):
                    return converted_jpg, b""

                def kill(self) -> None:
                    pass

                async def wait(self) -> int:
                    return 0

            with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=FakeProc())) as mock_exec:
                res_small = await proxy.fetch_thumbnail("https://cdn.example.com/small.jpg")
                assert res_small.content_type == "image/jpeg"
                assert res_small.converted is False
                assert mock_exec.await_count == 0

                res_webp = await proxy.fetch_thumbnail("https://cdn.example.com/cover.webp")
                assert res_webp.content_type == "image/jpeg"
                assert res_webp.converted is True
                assert res_webp.data.startswith(b"\xff\xd8\xff")
                assert mock_exec.await_count == 1

                res_png = await proxy.fetch_thumbnail("https://cdn.example.com/big.png")
                assert res_png.content_type == "image/jpeg"
                assert res_png.converted is True
                assert mock_exec.await_count == 2

            # 2. Graceful fallback when ffmpeg is unavailable in test environment
            proxy_no_ffmpeg = ThumbnailProxy(
                http_client=client,
                dns_resolver=lambda _: ["93.184.216.34"],
                ffmpeg_path=None,
            )
            fb_png = await proxy_no_ffmpeg.fetch_thumbnail("https://cdn.example.com/big.png")
            assert fb_png.content_type == "image/png"
            assert fb_png.converted is False
            assert fb_png.data == big_png

            fb_webp = await proxy_no_ffmpeg.fetch_thumbnail("https://cdn.example.com/cover.webp")
            assert fb_webp.content_type == "image/webp"
            assert fb_webp.converted is False
            assert fb_webp.data == webp_bytes
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_lru_byte_eviction_and_12h_ttl_expiration(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [1000.0]
        hits = {"count": 0}
        img_a = _make_minimal_jpeg(100, 100, pad_bytes=500)
        img_b = _make_minimal_jpeg(100, 100, pad_bytes=500)
        img_c = _make_minimal_jpeg(100, 100, pad_bytes=500)

        def handler(request: httpx.Request) -> httpx.Response:
            hits["count"] += 1
            body = img_a if request.url.path == "/a.jpg" else (img_b if request.url.path == "/b.jpg" else img_c)
            return httpx.Response(200, content=body, headers={"Content-Type": "image/jpeg"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        # Cache fits 2 entries (~1100 bytes), evicts oldest when 3rd arrives
        proxy = ThumbnailProxy(
            http_client=client,
            dns_resolver=lambda _: ["93.184.216.34"],
            cache_dir=tmp_path / "thumbcache",
            cache_ttl_seconds=12 * 3600,
            max_cache_bytes=len(img_a) * 2 + 64,
            ffmpeg_path=None,
            clock=lambda: now[0],
        )
        try:
            r1 = await proxy.fetch_thumbnail("https://cdn.example.com/a.jpg")
            assert r1.from_cache is False
            r1_cached = await proxy.fetch_thumbnail("https://cdn.example.com/a.jpg")
            assert r1_cached.from_cache is True
            assert hits["count"] == 1

            await proxy.fetch_thumbnail("https://cdn.example.com/b.jpg")
            # Touch a.jpg so b.jpg becomes least recently used
            await proxy.fetch_thumbnail("https://cdn.example.com/a.jpg")
            # Adding c.jpg must evict b.jpg while keeping total bytes <= cap
            await proxy.fetch_thumbnail("https://cdn.example.com/c.jpg")
            assert proxy.cache_entries == 2
            assert proxy.cache_bytes <= len(img_a) * 2 + 64

            # Advance clock past 12h TTL -> cached entries must expire
            now[0] += 12 * 3600 + 5
            r_expired = await proxy.fetch_thumbnail("https://cdn.example.com/a.jpg")
            assert r_expired.from_cache is False
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_cross_origin_redirect_strips_emby_token_header() -> None:
    async def _run() -> None:
        seen_second_headers: dict[str, str] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "media.public.example":
                assert request.headers.get("x-emby-token") == "SECRET_JF_TOKEN"
                return httpx.Response(302, headers={"Location": "https://cdn.other.example/final.jpg"})
            seen_second_headers.update({k.lower(): v for k, v in request.headers.items()})
            return httpx.Response(200, content=_make_minimal_jpeg(128, 128), headers={"Content-Type": "image/jpeg"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        proxy = ThumbnailProxy(http_client=client, dns_resolver=lambda _: ["93.184.216.34"], ffmpeg_path=None)
        try:
            res = await proxy.fetch_thumbnail(
                "https://media.public.example/Items/1/Images/Primary",
                extra_headers={"X-Emby-Token": "SECRET_JF_TOKEN"},
            )
            assert res.content_type == "image/jpeg"
            assert "x-emby-token" not in seen_second_headers
        finally:
            await client.aclose()

    asyncio.run(_run())
