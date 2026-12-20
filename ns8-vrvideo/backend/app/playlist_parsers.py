from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Literal
from urllib.parse import urljoin, urlparse

from .models import MediaType, ServerListEntrySource
from .security import DnsResolver, UnsafeUrlError, validate_external_url

MAX_PLAYLIST_BYTES = 4 * 1024 * 1024
MAX_PLAYLIST_ENTRIES = 50_000

PlaylistFormat = Literal["m3u", "pls", "xspf", "asx", "unknown"]

_XXE_DECL_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_PLS_HEADER_RE = re.compile(r"^\s*\[playlist\]\s*$", re.IGNORECASE | re.MULTILINE)
_PLS_KEY_RE = re.compile(r"^(file|title|length)(\d+)$", re.IGNORECASE)
_PLS_ANY_FILE_RE = re.compile(r"^\s*file\d+\s*=", re.IGNORECASE | re.MULTILINE)


def _check_playlist_size(text: str, *, label: str = "Playlist") -> str:
    if not isinstance(text, str):
        raise ValueError(f"{label} payload must be a string.")
    if len(text.encode("utf-8", errors="replace")) > MAX_PLAYLIST_BYTES:
        raise ValueError(f"{label} payload exceeds {MAX_PLAYLIST_BYTES} byte limit.")
    return text.lstrip("\ufeff")


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.lower()


def _child_text(parent: ET.Element, *names: str) -> str:
    targets = {n.lower() for n in names}
    for child in parent:
        if _local_name(child.tag) in targets and child.text:
            clean = child.text.strip()
            if clean:
                return clean
    return ""


def _parse_asx_duration(raw: str) -> float:
    clean = (raw or "").strip()
    if not clean:
        return 0.0
    parts = clean.split(":")
    try:
        if len(parts) == 3:
            val = int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
        elif len(parts) == 2:
            val = int(parts[0]) * 60.0 + float(parts[1])
        else:
            val = float(clean)
    except ValueError:
        return 0.0
    return round(val, 3) if val > 0.0 else 0.0


def safe_parse_xml(text: str) -> ET.Element:
    """Parse XML safely with a 4 MB cap and strict DOCTYPE/ENTITY (XXE) rejection."""
    cleaned = _check_playlist_size(text, label="XML").strip()
    if not cleaned:
        raise ValueError("XML payload is empty.")
    if _XXE_DECL_RE.search(cleaned):
        raise ValueError("XML DOCTYPE and ENTITY declarations are forbidden.")
    try:
        return ET.fromstring(cleaned)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed XML document: {exc}") from exc


def detect_playlist_format(
    url_or_ct: str,
    body: str = "",
) -> Literal["m3u", "pls", "xspf", "asx", "unknown"]:
    """Detect playlist wrapper format (`m3u`, `pls`, `xspf`, `asx`, or `unknown`) from URL/Content-Type or body."""
    hint = (url_or_ct or "").strip().lower()
    if hint:
        ct = hint.split(";", 1)[0].strip()
        if ct in ("audio/x-scpls", "audio/scpls", "application/pls+xml"):
            return "pls"
        if ct == "application/xspf+xml":
            return "xspf"
        if ct in (
            "video/x-ms-asf",
            "video/x-ms-asx",
            "audio/x-ms-wax",
            "video/x-ms-wvx",
            "application/x-ms-asx",
        ):
            return "asx"
        if ct in (
            "audio/x-mpegurl",
            "audio/mpegurl",
            "application/vnd.apple.mpegurl",
            "application/x-mpegurl",
        ):
            return "m3u"

        path = urlparse(hint).path.lower() if "://" in hint else hint.split("?", 1)[0].split("#", 1)[0].lower()
        if path.endswith(".pls"):
            return "pls"
        if path.endswith(".xspf"):
            return "xspf"
        if path.endswith((".asx", ".wax", ".wvx")):
            return "asx"
        if path.endswith((".m3u", ".m3u8")):
            return "m3u"

    head = (body or "").lstrip("\ufeff").strip()[:4096].lower()
    if not head:
        return "unknown"
    if head.startswith("#extm3u") or "\n#extm3u" in head or "\n#extinf:" in head:
        return "m3u"
    if _PLS_HEADER_RE.search(head) or ("[playlist]" in head and _PLS_ANY_FILE_RE.search(head)):
        return "pls"
    if "<playlist" in head and ("xspf.org" in head or "<tracklist" in head):
        return "xspf"
    if "<asx" in head:
        return "asx"
    return "unknown"


def _resolve_entry_media_type(
    url: str,
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
) -> MediaType:
    if default_media_type is not None:
        return default_media_type
    from .resolver import detect_media_type_from_url

    detected = detect_media_type_from_url(url, audio_extensions)
    if detected is not None:
        return detected
    return "live"


def _validate_entry_url(
    raw_url: str,
    *,
    base_url: str,
    allow_live_schemes: bool,
    resolve_dns: bool,
    dns_resolver: DnsResolver | None,
    allowed_domains: list[str] | None,
    blocked_domains: list[str] | None,
) -> str | None:
    cand = (raw_url or "").strip()
    if not cand:
        return None
    if base_url and "://" not in cand:
        cand = urljoin(base_url, cand)
    try:
        return validate_external_url(
            cand,
            allowed_domains=allowed_domains,
            blocked_domains=blocked_domains,
            dns_resolver=dns_resolver,
            resolve_dns=resolve_dns,
            allow_live_schemes=allow_live_schemes,
        )
    except UnsafeUrlError:
        return None


def _validate_thumb_url(
    raw_thumb: str,
    *,
    base_url: str,
    blocked_domains: list[str] | None,
) -> str:
    cand = (raw_thumb or "").strip()
    if not cand:
        return ""
    if base_url and "://" not in cand:
        cand = urljoin(base_url, cand)
    try:
        return validate_external_url(
            cand,
            blocked_domains=blocked_domains,
            resolve_dns=False,
            allow_live_schemes=False,
        )
    except UnsafeUrlError:
        return ""


def _build_entry(
    url: str,
    *,
    title: str,
    subtitle: str,
    duration: float,
    thumbnail_url: str,
    default_media_type: MediaType | None,
    audio_extensions: list[str] | None,
) -> ServerListEntrySource:
    clean_title = (title or url).strip()[:160] or url[:160]
    clean_sub = (subtitle or "").strip()[:160]
    media_type = _resolve_entry_media_type(
        url,
        default_media_type=default_media_type,
        audio_extensions=audio_extensions,
    )
    return ServerListEntrySource(
        url=url,
        title=clean_title,
        subtitle=clean_sub,
        duration=max(0.0, float(duration)),
        mediaType=media_type,
        preferredBackend="auto",
        thumbnailUrl=thumbnail_url,
        hasSubtitles=False,
    )


def parse_pls_entries(
    text: str,
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_PLAYLIST_ENTRIES,
    allow_live_schemes: bool = True,
    base_url: str = "",
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
) -> list[ServerListEntrySource]:
    """Parse a `.pls` (`[playlist]` / `FileN=` / `TitleN=` / `LengthN=`) playlist into validated entries."""
    cleaned = _check_playlist_size(text, label="PLS")
    cap = max(1, min(int(max_items), MAX_PLAYLIST_ENTRIES))
    clean_base = (base_url or "").strip()

    files: dict[int, str] = {}
    titles: dict[int, str] = {}
    lengths: dict[int, str] = {}
    in_playlist = False

    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line or line.startswith((";", "#")):
            continue
        if line.startswith("[") and line.endswith("]"):
            in_playlist = line.lower() == "[playlist]"
            continue
        if not in_playlist:
            continue
        key, sep, val = line.partition("=")
        if not sep:
            continue
        match = _PLS_KEY_RE.match(key.strip())
        if match is None:
            continue
        field_name = match.group(1).lower()
        idx = int(match.group(2))
        val_clean = val.strip()
        if field_name == "file":
            files[idx] = val_clean
        elif field_name == "title":
            titles[idx] = val_clean
        elif field_name == "length":
            lengths[idx] = val_clean

    out: list[ServerListEntrySource] = []
    seen_urls: set[str] = set()
    for idx in sorted(files.keys()):
        valid_url = _validate_entry_url(
            files[idx],
            base_url=clean_base,
            allow_live_schemes=allow_live_schemes,
            resolve_dns=resolve_dns,
            dns_resolver=dns_resolver,
            allowed_domains=allowed_domains,
            blocked_domains=blocked_domains,
        )
        if not valid_url or valid_url in seen_urls:
            continue
        seen_urls.add(valid_url)

        dur = 0.0
        raw_len = lengths.get(idx, "")
        if raw_len:
            try:
                parsed_len = float(raw_len)
                if parsed_len > 0.0:
                    dur = round(parsed_len, 3)
            except ValueError:
                dur = 0.0

        out.append(
            _build_entry(
                valid_url,
                title=titles.get(idx, ""),
                subtitle="",
                duration=dur,
                thumbnail_url="",
                default_media_type=default_media_type,
                audio_extensions=audio_extensions,
            )
        )
        if len(out) >= cap:
            break
    return out


def parse_xspf_entries(
    text: str,
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_PLAYLIST_ENTRIES,
    allow_live_schemes: bool = True,
    base_url: str = "",
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
) -> list[ServerListEntrySource]:
    """Parse an XSPF XML (`<playlist>/<trackList>/<track>`) playlist into validated entries."""
    root = safe_parse_xml(text)
    if _local_name(root.tag) != "playlist":
        raise ValueError("Invalid XSPF document: root element must be <playlist>.")

    cap = max(1, min(int(max_items), MAX_PLAYLIST_ENTRIES))
    clean_base = (base_url or "").strip()

    track_lists = [el for el in root.iter() if _local_name(el.tag) == "tracklist"]
    tracks: list[ET.Element] = []
    for tl in track_lists:
        tracks.extend(child for child in tl if _local_name(child.tag) == "track")

    out: list[ServerListEntrySource] = []
    seen_urls: set[str] = set()
    for track in tracks:
        locations = [
            (child.text or "").strip()
            for child in track
            if _local_name(child.tag) == "location" and (child.text or "").strip()
        ]
        valid_url: str | None = None
        for loc in locations:
            cand = _validate_entry_url(
                loc,
                base_url=clean_base,
                allow_live_schemes=allow_live_schemes,
                resolve_dns=resolve_dns,
                dns_resolver=dns_resolver,
                allowed_domains=allowed_domains,
                blocked_domains=blocked_domains,
            )
            if cand and cand not in seen_urls:
                valid_url = cand
                break
        if not valid_url:
            continue
        seen_urls.add(valid_url)

        title = _child_text(track, "title")
        creator = _child_text(track, "creator", "album")
        raw_image = _child_text(track, "image")
        thumb_url = _validate_thumb_url(
            raw_image,
            base_url=clean_base,
            blocked_domains=blocked_domains,
        )

        dur = 0.0
        raw_dur = _child_text(track, "duration")
        if raw_dur:
            try:
                dur_ms = float(raw_dur)
                if dur_ms > 0.0:
                    dur = round(dur_ms / 1000.0, 3)
            except ValueError:
                dur = 0.0

        out.append(
            _build_entry(
                valid_url,
                title=title,
                subtitle=creator,
                duration=dur,
                thumbnail_url=thumb_url,
                default_media_type=default_media_type,
                audio_extensions=audio_extensions,
            )
        )
        if len(out) >= cap:
            break
    return out


def parse_asx_entries(
    text: str,
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_PLAYLIST_ENTRIES,
    allow_live_schemes: bool = True,
    base_url: str = "",
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
) -> list[ServerListEntrySource]:
    """Parse an ASX XML (`<asx>/<entry>/<ref href="..."/>`) playlist into validated entries."""
    root = safe_parse_xml(text)
    if _local_name(root.tag) != "asx":
        raise ValueError("Invalid ASX document: root element must be <asx>.")

    cap = max(1, min(int(max_items), MAX_PLAYLIST_ENTRIES))
    clean_base = (base_url or "").strip()

    out: list[ServerListEntrySource] = []
    seen_urls: set[str] = set()
    for elem in root:
        if _local_name(elem.tag) != "entry":
            continue
        refs: list[str] = []
        raw_dur = ""
        for child in elem:
            cname = _local_name(child.tag)
            if cname == "ref":
                attrs_low = {k.lower(): v for k, v in child.attrib.items()}
                href = (attrs_low.get("href") or "").strip()
                if href:
                    refs.append(href)
            elif cname == "duration" and not raw_dur:
                attrs_low = {k.lower(): v for k, v in child.attrib.items()}
                raw_dur = (attrs_low.get("value") or child.text or "").strip()

        valid_url: str | None = None
        for href in refs:
            cand = _validate_entry_url(
                href,
                base_url=clean_base,
                allow_live_schemes=allow_live_schemes,
                resolve_dns=resolve_dns,
                dns_resolver=dns_resolver,
                allowed_domains=allowed_domains,
                blocked_domains=blocked_domains,
            )
            if cand and cand not in seen_urls:
                valid_url = cand
                break
        if not valid_url:
            continue
        seen_urls.add(valid_url)

        title = _child_text(elem, "title")
        author = _child_text(elem, "author")
        dur = _parse_asx_duration(raw_dur)

        out.append(
            _build_entry(
                valid_url,
                title=title,
                subtitle=author,
                duration=dur,
                thumbnail_url="",
                default_media_type=default_media_type,
                audio_extensions=audio_extensions,
            )
        )
        if len(out) >= cap:
            break
    return out
