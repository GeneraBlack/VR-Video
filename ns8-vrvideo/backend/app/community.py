from __future__ import annotations

import hashlib
import hmac
import secrets
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse

from . import COMMUNITY_DEFAULT_IN_WORLD_SLOTS, COMMUNITY_MAX_IN_WORLD_SLOTS
from .models import CommunitySubmission, PlaylistEntrySource, PlaylistSourceConfig
from .portal_html import PORTAL_HTML

PBKDF2_ITERATIONS = 210_000

__all__ = [
    "PBKDF2_ITERATIONS",
    "PORTAL_HTML",
    "build_community_playlist_source",
    "canonical_dedupe_key",
    "default_title_from_url",
    "effective_in_world_community_slots",
    "hash_passcode",
    "sanitize_text",
    "verify_passcode",
]


def hash_passcode(passcode: str) -> str:
    """Hash an optional community passcode using PBKDF2-HMAC-SHA256 with random 16-byte salt."""
    raw = passcode.strip()
    if not raw:
        return ""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_passcode(passcode: str, stored_hash: str) -> bool:
    """Verify a submitted passcode against a stored PBKDF2 hash in constant time."""
    if not stored_hash:
        return True
    try:
        algo, iter_str, salt_hex, digest_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        if iterations < 10_000 or iterations > 2_000_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac("sha256", (passcode or "").strip().encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def sanitize_text(value: str | None, max_len: int) -> str:
    """Strip control characters and collapse whitespace safely."""
    if not value:
        return ""
    cleaned = "".join(" " if (ord(ch) < 32 or ord(ch) == 127) else ch for ch in str(value))
    collapsed = " ".join(cleaned.split())
    return collapsed[:max_len]


def _canonical_clean_url(
    scheme: str,
    host: str,
    path: str,
    query: str,
    *,
    strip_query_keys: frozenset[str] = frozenset(),
) -> str:
    norm_path = path.rstrip("/") or "/"
    if query and strip_query_keys:
        kept_params = [
            (k, v)
            for k, v in parse_qsl(query, keep_blank_values=False)
            if k.lower() not in strip_query_keys and not k.lower().startswith("utm_")
        ]
        kept_params.sort()
        norm_query = f"?{urlencode(kept_params, doseq=True)}" if kept_params else ""
    elif query:
        norm_query = f"?{query}"
    else:
        norm_query = ""
    return f"{scheme}://{host}{norm_path}{norm_query}"


def canonical_dedupe_key(url: str) -> str:
    """Normalize a URL (including YouTube, SoundCloud, Bandcamp, Mixcloud, Archive, Rumble, Odysee, PeerTube) for deduplication."""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "https").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    path = parsed.path or ""

    if host in ("youtu.be", "www.youtu.be"):
        vid = path.lstrip("/").split("/", 1)[0]
        if 6 <= len(vid) <= 20:
            return f"yt:{vid}"
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        if path.startswith(("/shorts/", "/live/", "/embed/")):
            parts = path.strip("/").split("/")
            if len(parts) >= 2 and 6 <= len(parts[1]) <= 20:
                return f"yt:{parts[1]}"
        qs = parse_qs(parsed.query)
        v_vals = qs.get("v")
        if v_vals and 6 <= len(v_vals[0]) <= 20:
            return f"yt:{v_vals[0]}"

    if host in ("soundcloud.com", "www.soundcloud.com", "m.soundcloud.com", "on.soundcloud.com"):
        canon_host = "on.soundcloud.com" if host == "on.soundcloud.com" else "soundcloud.com"
        return _canonical_clean_url("https", canon_host, path, parsed.query, strip_query_keys=frozenset({"si", "ref"}))

    if host == "bandcamp.com" or host.endswith(".bandcamp.com"):
        return _canonical_clean_url("https", host, path, parsed.query, strip_query_keys=frozenset({"from", "ref", "search_item_id"}))

    if host in ("mixcloud.com", "www.mixcloud.com", "m.mixcloud.com"):
        return _canonical_clean_url("https", "mixcloud.com", path, parsed.query, strip_query_keys=frozenset({"si", "ref"}))

    if host in ("archive.org", "www.archive.org"):
        return _canonical_clean_url("https", "archive.org", path, parsed.query, strip_query_keys=frozenset({"ref"}))

    if host in ("rumble.com", "www.rumble.com"):
        return _canonical_clean_url("https", "rumble.com", path, parsed.query, strip_query_keys=frozenset({"ref", "e9s"}))

    if host in ("odysee.com", "www.odysee.com"):
        return _canonical_clean_url("https", "odysee.com", path, parsed.query, strip_query_keys=frozenset({"r", "ref"}))

    if (
        host in ("video.blender.org", "framatube.org", "peertube.tv", "tilvids.com")
        or host.startswith(("peertube.", "www."))
        or path.startswith(("/w/", "/videos/watch/"))
    ):
        canon_host = host[4:] if host.startswith("www.") and len(host) > 4 else host
        return _canonical_clean_url(scheme, canon_host, path, parsed.query, strip_query_keys=frozenset({"start", "ref"}))

    return _canonical_clean_url(scheme, host, path, parsed.query)


def default_title_from_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    tail = (parsed.path or "").rsplit("/", 1)[-1]
    if tail and len(tail) >= 3 and tail.lower() not in ("watch", "stream", "download"):
        return sanitize_text(tail, 120)
    return sanitize_text(f"{host}{parsed.path}", 120) or "Community Media"


def effective_in_world_community_slots(max_items: int) -> int:
    """Resolve how many newest community entries are mapped to VRChat Tab 1 VRCUrl slots.

    When ``max_items == 0`` (unlimited community catalog), only the newest
    ``COMMUNITY_DEFAULT_IN_WORLD_SLOTS`` entries are exposed in the in-world Tab 1 playlist
    so admin playlists never get starved out of the 256 static VRCUrl slots. All older entries
    remain searchable in Live Search and playable via the 512-slot dynamic room pool.
    """
    if max_items <= 0:
        return COMMUNITY_DEFAULT_IN_WORLD_SLOTS
    return max(1, min(int(max_items), COMMUNITY_MAX_IN_WORLD_SLOTS))


def build_community_playlist_source(
    entries: list[CommunitySubmission],
    title: str,
    max_items: int,
) -> PlaylistSourceConfig | None:
    if not entries:
        return None
    slot_cap = effective_in_world_community_slots(max_items)
    capped = entries[:slot_cap]
    playlist_entries = [
        PlaylistEntrySource(
            url=item.url,
            title=item.title,
            artist=item.artist or (f"by {item.submittedBy}" if item.submittedBy else ""),
            duration=0.0,
            mediaType=item.mediaType,
        )
        for item in capped
    ]
    return PlaylistSourceConfig(
        id="community",
        title=sanitize_text(title, 120) or "Community (Global)",
        kind="playlist",
        maxItems=slot_cap,
        entries=playlist_entries,
    )
