import pytest

from app.security import UnsafeUrlError, validate_external_url, validate_external_url_async


def fake_public_dns(_host: str) -> list[str]:
    return ["93.184.216.34"]


def fake_private_dns(_host: str) -> list[str]:
    return ["192.168.1.10"]


def test_accepts_public_https_url() -> None:
    url = validate_external_url(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        dns_resolver=fake_public_dns,
    )
    assert url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "file:///etc/passwd",
        "ftp://example.com/file.mp3",
        "javascript:alert(1)",
        "https://user:pass@example.com/video.mp4",
        "http://localhost:8080/secret",
        "http://127.0.0.1/admin",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/router",
        "http://172.16.0.1/cluster",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.64.0.1/tailscale-cgnat",
        "http://198.18.0.1/benchmark",
        "http://[64:ff9b::192.168.1.1]/nat64",
        "http://[::1]/secret",
        "http://service.internal/api",
        "http://printer.local/stream",
    ],
)
def test_rejects_unsafe_schemes_and_internal_targets(bad_url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        validate_external_url(bad_url, dns_resolver=fake_public_dns)


def test_rejects_domain_resolving_to_private_ip() -> None:
    with pytest.raises(UnsafeUrlError):
        validate_external_url("https://rebind.example.com/video.mp4", dns_resolver=fake_private_dns)


def test_enforces_allowlist_and_blocklist() -> None:
    url = validate_external_url(
        "https://cdn.example.com/song.mp3",
        allowed_domains=["example.com"],
        dns_resolver=fake_public_dns,
    )
    assert url == "https://cdn.example.com/song.mp3"

    with pytest.raises(UnsafeUrlError):
        validate_external_url(
            "https://other.org/song.mp3",
            allowed_domains=["example.com"],
            dns_resolver=fake_public_dns,
        )

    with pytest.raises(UnsafeUrlError):
        validate_external_url(
            "https://bad.example.com/song.mp3",
            blocked_domains=["bad.example.com"],
            dns_resolver=fake_public_dns,
        )


@pytest.mark.parametrize(
    "live_url",
    [
        "rtsp://cam.example.com:554/live/stream1",
        "rtsps://cam.example.com:322/live/secure",
        "rtmp://ingest.example.com/live/streamkey123",
        "rtmps://ingest.example.com:443/live/streamkey123",
    ],
)
def test_live_schemes_require_explicit_opt_in_and_still_enforce_ssrf(live_url: str) -> None:
    import asyncio

    # Default allow_live_schemes=False keeps backwards-compatible HTTP/HTTPS restriction
    with pytest.raises(UnsafeUrlError):
        validate_external_url(live_url, dns_resolver=fake_public_dns)

    # Explicit opt-in accepts public RTSP/RTSPS/RTMP/RTMPS
    assert (
        validate_external_url(live_url, dns_resolver=fake_public_dns, allow_live_schemes=True)
        == live_url
    )
    assert (
        asyncio.run(
            validate_external_url_async(
                live_url, dns_resolver=fake_public_dns, allow_live_schemes=True
            )
        )
        == live_url
    )


@pytest.mark.parametrize(
    "bad_live_url",
    [
        "rtsp://admin:secret@cam.example.com/live",
        "rtmp://user:pass@ingest.example.com/live/key",
        "rtsp://127.0.0.1:554/live",
        "rtsp://192.168.1.50/cam",
        "rtmp://10.0.0.5/live/key",
        "rtsp://169.254.169.254/stream",
        "rtsp://[::1]/live",
        "rtsp://camera.local/stream",
        "rtmp://encoder.internal/live/key",
        "rtsp://localhost/live",
    ],
)
def test_live_schemes_block_credentials_private_ips_and_internal_hosts(bad_live_url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        validate_external_url(
            bad_live_url,
            dns_resolver=fake_public_dns,
            allow_live_schemes=True,
        )


def test_live_schemes_block_dns_rebinding_to_private_ip() -> None:
    with pytest.raises(UnsafeUrlError):
        validate_external_url(
            "rtsp://rebind.example.com/live",
            dns_resolver=fake_private_dns,
            allow_live_schemes=True,
        )
