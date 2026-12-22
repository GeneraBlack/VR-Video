from __future__ import annotations

import asyncio
import hashlib
import html
import json
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import quote, urljoin, urlsplit

import httpx
from pydantic import BaseModel, Field

from .community import sanitize_text
from .models import ServerSettings
from .search import LiveSearchService, SearchResultItem
from .security import DnsResolver, UnsafeUrlError, validate_external_url_async

logger = logging.getLogger(__name__)

SpotifyKind = Literal["track", "album", "playlist"]

SPOTIFY_ALLOWED_HOST = "open.spotify.com"
MAX_SPOTIFY_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB safety ceiling
MAX_SPOTIFY_TRACKS = 50
MAX_SPOTIFY_REDIRECTS = 2
SPOTIFY_TIMEOUT_SECONDS = 12.0
SPOTIFY_CACHE_TTL_SECONDS = 24 * 3600  # 24 hours
MAX_SPOTIFY_META_CACHE_ENTRIES = 512
MAX_SPOTIFY_MATCH_CACHE_ENTRIES = 1024
MAX_CONCURRENT_TRACK_MATCHES = 3

_SPOTIFY_ID_RE = re.compile(r"^[A-Za-z0-9]{8,32}$")
_SPOTIFY_URI_RE = re.compile(r"^spotify:(track|album|playlist):([A-Za-z0-9]{8,32})$", re.IGNORECASE)
_INTL_SEGMENT_RE = re.compile(r"^intl-[a-z]{2}(?:-[a-z]{2})?$", re.IGNORECASE)
_NEXT_DATA_RE = re.compile(
    r'<script[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_TOKEN_RE = re.compile(r"[a-z0-9]+")

_HEAVY_PENALTY_TERMS: tuple[str, ...] = (
    "1 hour",
    "10 hour",
    "10 hours",
    "1hr",
    "loop",
    "extended",
    "slowed",
    "reverb",
    "nightcore",
    "sped up",
    "speed up",
    "8d audio",
    "bass boosted",
)
_MEDIUM_PENALTY_TERMS: tuple[str, ...] = (
    "cover",
    "karaoke",
    "instrumental",
    "remix",
    "acoustic",
    "live",
    "concert",
    "reaction",
    "tutorial",
    "piano version",
)


class SpotifyBridgeError(RuntimeError):
    """Raised when a Spotify URL cannot be parsed or its public metadata cannot be fetched."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class SpotifyResolveRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)


@dataclass(frozen=True)
class SpotifyTrackMetadata:
    spotify_id: str
    title: str
    artist: str = ""
    duration: float = 0.0
    thumbnail_url: str = ""
    spotify_url: str = ""


@dataclass
class SpotifyCollectionMetadata:
    kind: SpotifyKind
    spotify_id: str
    title: str
    artist: str = ""
    thumbnail_url: str = ""
    spotify_url: str = ""
    tracks: list[SpotifyTrackMetadata] = field(default_factory=list)


def parse_spotify_url(raw_url: str) -> tuple[SpotifyKind, str] | None:
    """Parse public Spotify track/album/playlist URLs and spotify: URIs."""
    text = (raw_url or "").strip()
    if not text or len(text) > 2048:
        return None

    m_uri = _SPOTIFY_URI_RE.match(text)
    if m_uri:
        kind = m_uri.group(1).lower()
        return kind, m_uri.group(2)  # type: ignore[return-value]

    try:
        parts = urlsplit(text)
    except ValueError:
        return None

    if parts.scheme.lower() not in ("http", "https"):
        return None
    host = (parts.hostname or "").lower().rstrip(".")
    if host != SPOTIFY_ALLOWED_HOST:
        return None

    segments = [seg for seg in (parts.path or "").split("/") if seg]
    if segments and _INTL_SEGMENT_RE.match(segments[0]):
        segments = segments[1:]
    if segments and segments[0].lower() == "embed":
        segments = segments[1:]
    if len(segments) < 2:
        return None

    kind_raw = segments[0].lower()
    spotify_id = segments[1]
    if kind_raw not in ("track", "album", "playlist"):
        return None
    if not _SPOTIFY_ID_RE.match(spotify_id):
        return None
    return kind_raw, spotify_id  # type: ignore[return-value]


def is_spotify_url(raw_url: str) -> bool:
    return parse_spotify_url(raw_url) is not None


def _safe_http_url(raw: Any) -> str:
    val = str(raw or "").strip()
    if val.lower().startswith(("https://", "http://")):
        return val[:2048]
    return ""


def _parse_duration_seconds(raw: Any, *, force_ms: bool = False) -> float:
    if not isinstance(raw, (int, float)) or isinstance(raw, bool) or raw <= 0:
        return 0.0
    val = float(raw)
    if force_ms or val >= 1000.0:
        return round(val / 1000.0, 3)
    return round(val, 3)


def _extract_next_data_json(html_text: str) -> dict[str, Any] | None:
    m = _NEXT_DATA_RE.search(html_text or "")
    if not m:
        return None
    raw_json = m.group(1).strip()
    if not raw_json:
        return None
    try:
        parsed = json.loads(raw_json)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _extract_og_meta(html_text: str, prop: str) -> str:
    pattern = re.compile(
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(prop)}["\'][^>]+content=["\']([^"\']*)["\']',
        re.IGNORECASE,
    )
    m = pattern.search(html_text or "")
    if not m:
        alt_pattern = re.compile(
            rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(prop)}["\']',
            re.IGNORECASE,
        )
        m = alt_pattern.search(html_text or "")
    if not m:
        return ""
    return html.unescape(m.group(1)).strip()


def _find_spotify_entity(next_data: dict[str, Any]) -> dict[str, Any] | None:
    try:
        entity = next_data["props"]["pageProps"]["state"]["data"]["entity"]
        if isinstance(entity, dict):
            return entity
    except (KeyError, TypeError):
        pass

    queue: list[Any] = [next_data]
    visited = 0
    while queue and visited < 128:
        curr = queue.pop(0)
        visited += 1
        if isinstance(curr, dict):
            if "entity" in curr and isinstance(curr["entity"], dict):
                return curr["entity"]
            if "trackList" in curr and isinstance(curr["trackList"], list):
                return curr
            for v in curr.values():
                if isinstance(v, (dict, list)):
                    queue.append(v)
        elif isinstance(curr, list):
            for v in curr[:16]:
                if isinstance(v, (dict, list)):
                    queue.append(v)
    return None


def _extract_entity_thumbnail(entity: dict[str, Any]) -> str:
    vis = entity.get("visualIdentity")
    if isinstance(vis, dict):
        imgs = vis.get("image")
        if isinstance(imgs, list):
            for img in imgs:
                if isinstance(img, dict):
                    u = _safe_http_url(img.get("url"))
                    if u:
                        return u
    cover = entity.get("coverArt")
    if isinstance(cover, dict):
        sources = cover.get("sources")
        if isinstance(sources, list):
            for src in sources:
                if isinstance(src, dict):
                    u = _safe_http_url(src.get("url"))
                    if u:
                        return u
    images = entity.get("images")
    if isinstance(images, list):
        for img in images:
            if isinstance(img, dict):
                u = _safe_http_url(img.get("url"))
                if u:
                    return u
    return _safe_http_url(entity.get("thumbnail_url") or entity.get("image"))


def _extract_artists_text(obj: dict[str, Any]) -> str:
    raw_artists = obj.get("artists")
    if isinstance(raw_artists, list):
        names: list[str] = []
        for entry in raw_artists[:4]:
            if isinstance(entry, dict) and entry.get("name"):
                name = sanitize_text(str(entry["name"]), 60)
                if name:
                    names.append(name)
            elif isinstance(entry, str) and entry.strip():
                names.append(sanitize_text(entry, 60))
        if names:
            return sanitize_text(", ".join(names), 120)
    subtitle = obj.get("subtitle")
    if isinstance(subtitle, str) and subtitle.strip():
        return sanitize_text(subtitle, 120)
    owner = obj.get("owner")
    if isinstance(owner, dict) and owner.get("name"):
        return sanitize_text(str(owner["name"]), 120)
    return ""


async def _fetch_open_spotify_bounded(
    client: httpx.AsyncClient,
    url: str,
    *,
    accept: str,
    settings: ServerSettings,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
) -> tuple[int, bytes]:
    """Fetch a public open.spotify.com resource with strict host allowlist and 2 MB cap."""
    current_url = url
    for _hop in range(MAX_SPOTIFY_REDIRECTS + 1):
        try:
            await validate_external_url_async(
                current_url,
                allowed_domains=[SPOTIFY_ALLOWED_HOST],
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=dns_resolver,
                resolve_dns=resolve_dns,
                require_https=True,
            )
        except UnsafeUrlError as exc:
            raise SpotifyBridgeError(str(exc), status_code=400) from exc

        try:
            req = client.build_request(
                "GET",
                current_url,
                headers={
                    "Accept": accept,
                    "User-Agent": "Mozilla/5.0 (compatible; VRVideoNS8/1.8.0)",
                },
            )
            resp = await asyncio.wait_for(
                client.send(req, stream=True),
                timeout=SPOTIFY_TIMEOUT_SECONDS,
            )
        except (httpx.HTTPError, asyncio.TimeoutError) as exc:
            raise SpotifyBridgeError("Spotify public metadata service is unreachable.", status_code=502) from exc

        try:
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if not loc:
                    raise SpotifyBridgeError("Spotify redirect missing Location header.", status_code=502)
                current_url = urljoin(current_url, loc)
                continue

            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes(chunk_size=65536):
                total += len(chunk)
                if total > MAX_SPOTIFY_RESPONSE_BYTES:
                    raise SpotifyBridgeError(
                        "Spotify metadata response exceeds 2 MB safety limit.",
                        status_code=502,
                    )
                chunks.append(chunk)
            return resp.status_code, b"".join(chunks)
        finally:
            await resp.aclose()

    raise SpotifyBridgeError("Spotify metadata exceeded maximum redirects.", status_code=502)


async def fetch_spotify_metadata(
    kind: SpotifyKind,
    spotify_id: str,
    http_client: httpx.AsyncClient | None = None,
    *,
    settings: ServerSettings | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
) -> SpotifyCollectionMetadata:
    """Fetch public metadata only (oEmbed + embed __NEXT_DATA__) from open.spotify.com."""
    if kind not in ("track", "album", "playlist") or not _SPOTIFY_ID_RE.match(spotify_id or ""):
        raise SpotifyBridgeError("Invalid Spotify media identifier.", status_code=400)

    active_settings = settings or ServerSettings()
    if active_settings.allowedDomains:
        try:
            await validate_external_url_async(
                f"https://{SPOTIFY_ALLOWED_HOST}/{kind}/{spotify_id}",
                allowed_domains=active_settings.allowedDomains,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=dns_resolver,
                resolve_dns=False,
                require_https=True,
            )
        except UnsafeUrlError as exc:
            raise SpotifyBridgeError(str(exc), status_code=400) from exc

    canonical_url = f"https://{SPOTIFY_ALLOWED_HOST}/{kind}/{spotify_id}"
    embed_url = f"https://{SPOTIFY_ALLOWED_HOST}/embed/{kind}/{spotify_id}"
    oembed_url = f"https://{SPOTIFY_ALLOWED_HOST}/oembed?url={quote(canonical_url, safe='')}"

    own_client = http_client is None
    client = http_client or httpx.AsyncClient(
        follow_redirects=False,
        verify=False,
        timeout=httpx.Timeout(SPOTIFY_TIMEOUT_SECONDS, read=SPOTIFY_TIMEOUT_SECONDS),
    )

    try:
        embed_status = 0
        embed_html = ""
        try:
            embed_status, embed_bytes = await _fetch_open_spotify_bounded(
                client,
                embed_url,
                accept="text/html,application/xhtml+xml,*/*;q=0.8",
                settings=active_settings,
                dns_resolver=dns_resolver,
                resolve_dns=resolve_dns,
            )
            if embed_status == 200:
                embed_html = embed_bytes.decode("utf-8", errors="replace")
        except SpotifyBridgeError as exc:
            if exc.status_code == 400:
                raise
            logger.debug("Spotify embed fetch failed (falling back to oEmbed): %s", exc)

        title = ""
        artist = ""
        thumbnail_url = ""
        tracks: list[SpotifyTrackMetadata] = []

        if embed_html:
            next_data = _extract_next_data_json(embed_html)
            entity = _find_spotify_entity(next_data) if next_data else None
            if entity is not None:
                title = sanitize_text(str(entity.get("name") or entity.get("title") or ""), 160)
                artist = _extract_artists_text(entity)
                thumbnail_url = _extract_entity_thumbnail(entity)

                if kind == "track":
                    dur = (
                        _parse_duration_seconds(entity.get("duration_ms"), force_ms=True)
                        or _parse_duration_seconds(entity.get("duration"))
                    )
                    if title:
                        tracks.append(
                            SpotifyTrackMetadata(
                                spotify_id=spotify_id,
                                title=title,
                                artist=artist,
                                duration=dur,
                                thumbnail_url=thumbnail_url,
                                spotify_url=canonical_url,
                            )
                        )
                else:
                    raw_tracks = entity.get("trackList")
                    if isinstance(raw_tracks, list):
                        for item in raw_tracks[:MAX_SPOTIFY_TRACKS]:
                            if not isinstance(item, dict):
                                continue
                            t_title = sanitize_text(str(item.get("title") or item.get("name") or ""), 160)
                            if not t_title:
                                continue
                            t_artist = _extract_artists_text(item) or (artist if kind == "album" else "")
                            t_dur = (
                                _parse_duration_seconds(item.get("duration_ms"), force_ms=True)
                                or _parse_duration_seconds(item.get("duration"))
                            )
                            raw_uri = str(item.get("uri") or item.get("uid") or "").strip()
                            parsed_t = parse_spotify_url(raw_uri)
                            if parsed_t and parsed_t[0] == "track":
                                t_id = parsed_t[1]
                                t_url = f"https://{SPOTIFY_ALLOWED_HOST}/track/{t_id}"
                            elif _SPOTIFY_ID_RE.match(str(item.get("id") or "")):
                                t_id = str(item["id"])
                                t_url = f"https://{SPOTIFY_ALLOWED_HOST}/track/{t_id}"
                            else:
                                t_id = hashlib.sha256(f"{t_artist}|{t_title}".encode("utf-8")).hexdigest()[:16]
                                t_url = canonical_url
                            t_thumb = _extract_entity_thumbnail(item) or thumbnail_url
                            tracks.append(
                                SpotifyTrackMetadata(
                                    spotify_id=t_id,
                                    title=t_title,
                                    artist=t_artist,
                                    duration=t_dur,
                                    thumbnail_url=t_thumb,
                                    spotify_url=t_url,
                                )
                            )

            if not title:
                title = sanitize_text(_extract_og_meta(embed_html, "og:title"), 160)
            if not thumbnail_url:
                thumbnail_url = _safe_http_url(_extract_og_meta(embed_html, "og:image"))

        # Enrich or fall back via Spotify public oEmbed API (always lightweight JSON)
        if not title or not thumbnail_url or (kind == "track" and not tracks):
            try:
                o_status, o_bytes = await _fetch_open_spotify_bounded(
                    client,
                    oembed_url,
                    accept="application/json",
                    settings=active_settings,
                    dns_resolver=dns_resolver,
                    resolve_dns=resolve_dns,
                )
                if o_status == 200:
                    o_data = json.loads(o_bytes.decode("utf-8", errors="replace"))
                    if isinstance(o_data, dict):
                        if not title:
                            title = sanitize_text(str(o_data.get("title") or ""), 160)
                        if not thumbnail_url:
                            thumbnail_url = _safe_http_url(o_data.get("thumbnail_url"))
                        if not artist and o_data.get("author_name"):
                            artist = sanitize_text(str(o_data["author_name"]), 120)
            except (SpotifyBridgeError, ValueError) as exc:
                if isinstance(exc, SpotifyBridgeError) and exc.status_code == 400:
                    raise
                logger.debug("Spotify oEmbed lookup failed: %s", exc)

        if kind == "track" and not tracks and title:
            tracks.append(
                SpotifyTrackMetadata(
                    spotify_id=spotify_id,
                    title=title,
                    artist=artist,
                    duration=0.0,
                    thumbnail_url=thumbnail_url,
                    spotify_url=canonical_url,
                )
            )
        elif kind == "track" and tracks and thumbnail_url and not tracks[0].thumbnail_url:
            t0 = tracks[0]
            tracks[0] = SpotifyTrackMetadata(
                spotify_id=t0.spotify_id,
                title=t0.title,
                artist=t0.artist,
                duration=t0.duration,
                thumbnail_url=thumbnail_url,
                spotify_url=t0.spotify_url,
            )

        if not title and not tracks:
            raise SpotifyBridgeError("Could not read public metadata for this Spotify link.", status_code=502)

        return SpotifyCollectionMetadata(
            kind=kind,
            spotify_id=spotify_id,
            title=title or (tracks[0].title if tracks else f"Spotify {kind}"),
            artist=artist,
            thumbnail_url=thumbnail_url,
            spotify_url=canonical_url,
            tracks=tracks[:MAX_SPOTIFY_TRACKS],
        )
    finally:
        if own_client:
            await client.aclose()


def _tokenize(text: str) -> set[str]:
    return set(_TOKEN_RE.findall((text or "").lower()))


def score_match_candidate(track: SpotifyTrackMetadata, candidate: SearchResultItem) -> float:
    """Score a YouTube/SoundCloud search result against Spotify track metadata (higher is better)."""
    if candidate.mediaType == "live" or candidate.itemType == "live":
        return -100.0

    score = 0.0
    track_title_low = track.title.lower()
    track_artist_low = track.artist.lower()
    orig_combined = f"{track_title_low} {track_artist_low}"

    cand_title_low = candidate.title.lower()
    cand_artist_low = candidate.artist.lower()
    cand_combined = f"{cand_title_low} {cand_artist_low}"

    # 1. Title token overlap (up to +45)
    title_tokens = _tokenize(track.title)
    if title_tokens:
        cand_title_tokens = _tokenize(candidate.title)
        overlap = len(title_tokens & cand_title_tokens) / len(title_tokens)
        score += overlap * 45.0

    # 2. Artist token overlap (up to +25)
    artist_tokens = _tokenize(track.artist)
    if artist_tokens:
        cand_all_tokens = _tokenize(cand_combined)
        overlap_a = len(artist_tokens & cand_all_tokens) / len(artist_tokens)
        score += overlap_a * 25.0

    # 3. Duration proximity (when Spotify duration is known)
    if track.duration > 0.0 and candidate.duration > 0.0:
        diff = abs(candidate.duration - track.duration)
        if diff <= 3.0:
            score += 30.0
        elif diff <= 8.0:
            score += 22.0
        elif diff <= 15.0:
            score += 12.0
        elif diff <= 30.0:
            score += 4.0
        elif diff > 180.0:
            score -= 60.0
        elif diff > 60.0:
            score -= 25.0

    # 4. Studio/official audio quality signals
    if "official audio" in cand_title_low:
        score += 10.0
    if "- topic" in cand_artist_low or cand_artist_low.endswith(" topic"):
        score += 12.0
    if "official lyric" in cand_title_low:
        score += 5.0
    elif "official music video" in cand_title_low or "official video" in cand_title_low:
        score += 3.0

    # 5. Penalize loops/nightcore/covers/live versions unless explicitly in original Spotify title
    for term in _HEAVY_PENALTY_TERMS:
        if term in cand_title_low and term not in orig_combined:
            score -= 50.0
    for term in _MEDIUM_PENALTY_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", cand_title_low) and not re.search(
            rf"\b{re.escape(term)}\b", orig_combined
        ):
            score -= 25.0

    return round(score, 3)


async def match_track_to_playable(
    track: SpotifyTrackMetadata,
    search_service: LiveSearchService,
    settings: ServerSettings,
) -> dict[str, Any]:
    """Match a single Spotify track to its best playable YouTube (or SoundCloud) audio URL."""
    base_query = f"{track.artist} - {track.title}" if track.artist else track.title
    yt_query = f"{base_query} official audio"

    candidates: list[SearchResultItem] = []
    yt_resp = await search_service.search(
        yt_query,
        source="youtube",
        media_type="audio",
        limit=5,
        settings=settings,
    )
    candidates.extend(yt_resp.results)

    if not candidates:
        sc_resp = await search_service.search(
            base_query,
            source="soundcloud",
            media_type="audio",
            limit=3,
            settings=settings,
        )
        candidates.extend(sc_resp.results)

    scored = sorted(
        ((score_match_candidate(track, cand), idx, cand) for idx, cand in enumerate(candidates)),
        key=lambda tup: (-tup[0], tup[1]),
    )

    best: SearchResultItem | None = scored[0][2] if scored else None
    alternatives: list[dict[str, Any]] = [
        {
            "url": cand.url,
            "title": cand.title,
            "artist": cand.artist,
            "duration": cand.duration,
            "source": cand.source,
        }
        for _, _, cand in scored[1:3]
    ]

    return {
        "title": track.title,
        "artist": track.artist,
        "duration": round(track.duration, 2),
        "thumbnailUrl": track.thumbnail_url,
        "spotifyUrl": track.spotify_url,
        "matchedUrl": best.url if best else "",
        "matchedTitle": best.title if best else "",
        "matchSource": best.source if best else "",
        "mediaType": "audio",
        "alternatives": alternatives,
    }


class SpotifyBridgeService:
    """DRM-free Spotify public metadata bridge with 24h bounded LRU caches."""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        cache_ttl_seconds: float = SPOTIFY_CACHE_TTL_SECONDS,
        max_meta_cache_entries: int = MAX_SPOTIFY_META_CACHE_ENTRIES,
        max_match_cache_entries: int = MAX_SPOTIFY_MATCH_CACHE_ENTRIES,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http_client = http_client
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._cache_ttl_seconds = max(5.0, float(cache_ttl_seconds))
        self._max_meta_cache_entries = max(16, int(max_meta_cache_entries))
        self._max_match_cache_entries = max(16, int(max_match_cache_entries))
        self._clock = clock
        self._meta_cache: OrderedDict[str, tuple[float, SpotifyCollectionMetadata]] = OrderedDict()
        self._match_cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._match_semaphore = asyncio.Semaphore(MAX_CONCURRENT_TRACK_MATCHES)

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def clear_cache(self) -> None:
        self._meta_cache.clear()
        self._match_cache.clear()

    @staticmethod
    def _policy_fingerprint(settings: ServerSettings) -> str:
        allow = ",".join(sorted(d.strip().lower() for d in settings.allowedDomains if d.strip()))
        block = ",".join(sorted(d.strip().lower() for d in settings.blockedDomains if d.strip()))
        return hashlib.sha256(f"A:{allow}|B:{block}".encode("utf-8")).hexdigest()[:12]

    def _prune_meta_cache(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._meta_cache.items() if exp <= now]
        for k in expired:
            self._meta_cache.pop(k, None)
        while len(self._meta_cache) > self._max_meta_cache_entries:
            self._meta_cache.popitem(last=False)

    def _prune_match_cache(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._match_cache.items() if exp <= now]
        for k in expired:
            self._match_cache.pop(k, None)
        while len(self._match_cache) > self._max_match_cache_entries:
            self._match_cache.popitem(last=False)

    async def fetch_metadata(
        self,
        kind: SpotifyKind,
        spotify_id: str,
        *,
        settings: ServerSettings | None = None,
    ) -> SpotifyCollectionMetadata:
        active_settings = settings or ServerSettings()
        fp = self._policy_fingerprint(active_settings)
        cache_key = f"{kind}:{spotify_id}:{fp}"
        now = self._clock()
        self._prune_meta_cache(now)
        hit = self._meta_cache.get(cache_key)
        if hit is not None and hit[0] > now:
            self._meta_cache.move_to_end(cache_key)
            return hit[1]

        meta = await fetch_spotify_metadata(
            kind,
            spotify_id,
            self._http_client,
            settings=active_settings,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
        )
        self._prune_meta_cache(self._clock())
        self._meta_cache[cache_key] = (self._clock() + self._cache_ttl_seconds, meta)
        self._meta_cache.move_to_end(cache_key)
        return meta

    async def match_track(
        self,
        track: SpotifyTrackMetadata,
        *,
        search_service: LiveSearchService,
        settings: ServerSettings | None = None,
    ) -> dict[str, Any]:
        active_settings = settings or ServerSettings()
        fp = self._policy_fingerprint(active_settings)
        cache_key = f"{track.spotify_id or track.title.lower()}|{fp}"
        now = self._clock()
        self._prune_match_cache(now)
        hit = self._match_cache.get(cache_key)
        if hit is not None and hit[0] > now:
            self._match_cache.move_to_end(cache_key)
            return dict(hit[1])

        async with self._match_semaphore:
            matched = await match_track_to_playable(track, search_service, active_settings)

        if matched.get("matchedUrl"):
            self._prune_match_cache(self._clock())
            self._match_cache[cache_key] = (self._clock() + self._cache_ttl_seconds, matched)
            self._match_cache.move_to_end(cache_key)
        return dict(matched)

    async def resolve_url(
        self,
        raw_url: str,
        *,
        search_service: LiveSearchService,
        settings: ServerSettings | None = None,
    ) -> dict[str, Any]:
        parsed = parse_spotify_url(raw_url)
        if parsed is None:
            raise SpotifyBridgeError(
                "Unsupported Spotify URL. Expected a track, album, or playlist link on open.spotify.com or spotify: URI.",
                status_code=400,
            )
        kind, spotify_id = parsed
        active_settings = settings or ServerSettings()
        meta = await self.fetch_metadata(kind, spotify_id, settings=active_settings)

        async def _match_one(t: SpotifyTrackMetadata) -> dict[str, Any]:
            try:
                return await self.match_track(t, search_service=search_service, settings=active_settings)
            except Exception as exc:
                logger.warning("Spotify track match failed for %s: %s", t.title, exc)
                return {
                    "title": t.title,
                    "artist": t.artist,
                    "duration": round(t.duration, 2),
                    "thumbnailUrl": t.thumbnail_url,
                    "spotifyUrl": t.spotify_url,
                    "matchedUrl": "",
                    "matchedTitle": "",
                    "matchSource": "",
                    "mediaType": "audio",
                    "alternatives": [],
                }

        resolved_tracks = list(await asyncio.gather(*(_match_one(t) for t in meta.tracks[:MAX_SPOTIFY_TRACKS])))
        return {
            "ok": True,
            "kind": meta.kind,
            "title": meta.title,
            "artist": meta.artist,
            "thumbnailUrl": meta.thumbnail_url,
            "tracks": resolved_tracks,
        }

    async def resolve_track(
        self,
        spotify_id: str,
        *,
        search_service: LiveSearchService,
        settings: ServerSettings | None = None,
    ) -> dict[str, Any]:
        active_settings = settings or ServerSettings()
        meta = await self.fetch_metadata("track", spotify_id, settings=active_settings)
        if not meta.tracks:
            raise SpotifyBridgeError("No track metadata returned for Spotify track.", status_code=502)
        return await self.match_track(meta.tracks[0], search_service=search_service, settings=active_settings)
