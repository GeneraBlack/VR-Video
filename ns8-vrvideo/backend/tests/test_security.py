import pytest

from app.security import UnsafeUrlError, validate_external_url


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
