from __future__ import annotations

import asyncio
import base64
import binascii
import ctypes
import functools
import gc
import hashlib
import hmac
import inspect
import io
import ipaddress
import json
import logging
import math
import os
import re
import secrets
import shutil
import struct
import tempfile
import time
import uuid
import zlib
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import replace as dc_replace
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, urljoin, urlparse

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import (
    COMMUNITY_HARD_STORAGE_CAP,
    DEFAULT_RELAY_USER_AGENT,
    MAX_COOKIES_BYTES,
    MAX_DYNAMIC_SLOTS,
    MAX_LIVE_CHANNELS,
    MAX_ROOM_SLOTS,
    MAX_ROOMS,
    MAX_SCHEDULE_ENTRIES,
    MAX_SERVER_LIST_PAGES,
    MAX_SERVER_LIST_SLOTS,
    MAX_SLOTS,
    MAX_WORLD_PROFILES,
    PROTOCOL_VERSION,
    ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN,
    SERVER_VERSION,
)
from .analytics import AnalyticsTracker, classify_media_source
from .brand_kits import (
    MAX_BRAND_KITS,
    MAX_IMPORT_BUNDLE_BYTES,
    BrandKitError,
    DiskBrandKitStore,
)
from .branding_atlas import (
    ALL_BRANDING_SLOTS,
    BRANDING_EXTRAS_DEFAULT,
    BRANDING_FX_DEFAULT,
    BrandingAtlasError,
    compose_branding_atlas,
    detect_atlas_media_type,
    extract_dominant_palette,
    normalize_atlas_slot_image,
    normalize_branding_studio_config,
)
from .branding_stinger import (
    MAX_STINGER_JINGLE_BYTES,
    BrandStingerError,
    BrandStingerManager,
    decode_base64_audio_payload,
)
from .branding_store import DiskBrandingStore
from .catalog import CatalogManager
from .catalog_validator import (
    _PRIVATE_SERVER_KINDS,
    VALID_REPORT_FORMATS,
    VALID_REPORT_STATUSES,
    VALIDATION_CACHE_FILENAME,
    CatalogSourceValidator,
    ValidationTarget,
    canonicalize_validation_url,
    compute_validation_key,
)
from .community import (
    build_community_playlist_source,
    canonical_dedupe_key,
    default_title_from_url,
    effective_in_world_community_slots,
    sanitize_text,
    verify_passcode,
)
from .hls_proxy import (
    ALLOWED_HLS_EXTENSIONS,
    MAX_HLS_MANIFEST_BYTES,
    HlsProxyEntry,
    HlsProxyStore,
    is_hls_resolved,
    is_ip_bound_stream_url,
    rewrite_hls_manifest,
    sanitize_hls_headers,
    sanitize_hls_segment_content_type,
    select_matching_hls_variant_url,
    strip_cross_origin_auth_headers,
    url_origin,
)
from .link_checker import check_community_links
from .live_ingest import (
    MAX_SEGMENT_BYTES,
    LiveChannelManager,
    LiveIngestError,
    live_content_type_for_filename,
)
from .media_cache import (
    CachedHlsAsset,
    CachedVodChunk,
    HlsAssetRamCache,
    LiveAudioFanoutHub,
    LiveFanoutOpenError,
    LocalSegmentRamCache,
    SerializedJsonCache,
    VodRangeBlockCache,
    auth_headers_fingerprint,
    matches_if_none_match,
    parse_single_byte_range,
)
from .models import (
    DEFAULT_MAINTENANCE_MESSAGE,
    BrandDropRequest,
    BrandKitSaveRequest,
    BrandStingerJingleRequest,
    BrandStingerPlayRequest,
    CommunitySubmission,
    CommunitySubmitRequest,
    DefaultBrandingAtlasRequest,
    DefaultBrandingMetaRequest,
    ErrorCode,
    ErrorDetail,
    ErrorEnvelope,
    InternalMaintenanceRequest,
    MaintenanceConfigPayload,
    MediaType,
    ModerationConfigPayload,
    Platform,
    PreferredBackend,
    RemoteConfigPayload,
    RoomBrandingMode,
    ServerListSourceConfig,
    ServerSettings,
    VenueMode,
    normalize_scene_layer_labels,
    sanitize_donation_url,
    utc_now_iso,
)
from .moderation_store import (
    _UNSET,
    DiskModerationStore,
    ModerationError,
    resolve_effective_moderation,
)
from .overlay_html import render_overlay_html
from .playlist_parsers import detect_playlist_format
from . import portal_html as _portal_html_mod
from .portal_html import PORTAL_HTML
from .profiles import ProfileError, WorldProfile, WorldProfileManager
from .program_mixer import (
    ProgramMixerCapacityError,
    ProgramMixerError,
    ProgramMixerManager,
    normalize_deck_id,
)
from .radio import (
    CURATED_RADIO_STATIONS,
    RADIO_DIRECTORY_CACHE_FILENAME,
    RadioDirectoryManager,
    browse_radio_stations,
    build_radio_playlist_source,
    is_radio_audio_stream_url,
    serialize_radio_station,
)
from .resolver import (
    ExtractionError,
    MediaResolver,
    ResolvedStream,
    classify_user_media_error,
    infer_media_type_hint,
    is_dash_url,
    is_direct_media_url,
    is_live_protocol_url,
    is_m3u_playlist_url,
    is_mpegts_url,
    is_playlist_wrapper_url,
    redact_secrets,
    validate_netscape_cookies,
)
from .rooms import (
    ALLOWED_REACTIONS,
    RoomEnqueueRequest,
    RoomError,
    RoomManager,
    RoomMetaRequest,
    RoomModerationClearRequest,
    RoomModerationRequest,
    RoomMoveItemRequest,
    RoomNotFoundError,
    RoomPinError,
    RoomPinRequest,
    RoomPollCreateRequest,
    RoomPollVoteRequest,
    RoomSetlistSaveRequest,
    RoomShowRequest,
    RoomSlotNotFoundError,
    RoomTransportRequest,
    RoomVoteRequest,
)
from .scheduler import EventScheduler, ScheduleEntry, ScheduleError
from .search import LiveSearchService, redact_api_key, sanitize_search_query
from .security import (
    UnsafeUrlError,
    clear_dns_cache,
    get_dns_cache_stats,
    validate_external_url_async,
)
from .server_lists import SERVER_LISTS_CACHE_FILENAME, ServerListManager, parse_playlist_catalog
from .spotify_bridge import (
    SpotifyBridgeError,
    SpotifyBridgeService,
    SpotifyResolveRequest,
    parse_spotify_url,
)
from .store import StateStore
from .subtitles import SubtitleError, SubtitleManager
from .telemetry import SelectiveGZipMiddleware, ServerTelemetry, TelemetryMiddleware
from .thumbnails import ThumbnailError, ThumbnailProxy, detect_image_magic
from .transcoder import (
    TranscodeBusyError,
    TranscodeError,
    TranscodeManager,
    build_jellyfin_audio_stream_url,
    decide_jellyfin_mobile_strategy,
)
from .updater import YtdlpUpdater
from .v2_stream import (
    MAX_CONCURRENT_V2_STREAMS,
    V2_PROTOCOL_VERSION,
    V2RoomStreamHub,
    build_v2_heartbeat_payload,
    build_v2_world_payload,
    encode_v2_data_png,
    serialize_v2_json_bytes,
)
from .webhooks import DiscordWebhookDispatcher, WebhookError, validate_discord_webhook_url

logger = logging.getLogger(__name__)
VALID_PLATFORMS: set[str] = {"pc", "android", "ios"}
MAX_PROXY_REDIRECTS = 5
MAX_MIDSTREAM_VOD_RESUMES = 4
MIDSTREAM_VOD_RESUME_BACKOFFS: tuple[float, ...] = (0.15, 0.30, 0.50, 0.75)
_ROOM_ERROR_UPSTREAM_STATUSES: frozenset[int] = frozenset(
    {401, 403, 404, 410, 429, 500, 502, 503, 504}
)
MAX_CONCURRENT_PREWARMS = 2
MAX_QUEUED_PREWARM_TASKS = 32
AUTO_SKIP_GRACE_SECONDS = 4.0
PLAYLIST_RESOLVE_CACHE_TTL_SECONDS = 600.0  # 10 minutes
MAX_PLAYLIST_CACHE_ENTRIES = 128
MAX_PLAYLIST_RESOLVE_ITEMS = 30
MAX_M3U_RESOLVE_ITEMS = 256
MAX_LIVE_RESTREAM_TRACKED_KEYS = 2048
MAX_BRANDING_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB decoded ceiling
MAX_BRANDING_WIDTH = 1920
MAX_BRANDING_HEIGHT = 1080
BRANDING_FFMPEG_TIMEOUT_SECONDS = 15.0
PLAYCOUNT_FLUSH_INTERVAL_SECONDS = 30.0
SAFE_PROXY_CONTENT_TYPES: tuple[str, ...] = (
    "video/",
    "audio/",
    "application/vnd.apple.mpegurl",
    "application/x-mpegurl",
    "application/dash+xml",
    "application/octet-stream",
)
_CONTENT_RANGE_TOTAL_RE = re.compile(r"^bytes\s+\d+-\d+/(\d+)$", re.IGNORECASE)
_CONTENT_RANGE_SPAN_RE = re.compile(r"^bytes\s+(\d+)-(\d+)/(\d+|\*)$", re.IGNORECASE)
_DATA_URI_IMAGE_RE = re.compile(r"^data:image/[a-z0-9.+-]+;base64,", re.IGNORECASE)
MAX_SSE_STREAMS_PER_IP = 4
MAX_SSE_STREAMS_PER_ROOM = 120
EGRESS_IP_CHECK_INTERVAL_SECONDS = 45.0
EGRESS_IP_PROBE_TIMEOUT_SECONDS = 3.0
NETWORK_RECOVERY_DEBOUNCE_SECONDS = 5.0
EGRESS_IP_PROBE_URLS: tuple[str, ...] = (
    "https://1.1.1.1/cdn-cgi/trace",
    "https://api.ipify.org",
    "https://icanhazip.com",
)


def _parse_egress_ip_response(raw_text: str) -> str:
    """Extract and validate a public IPv4/IPv6 address from Cloudflare trace or plain-text IP echo."""
    text = (raw_text or "").strip()
    if not text:
        return ""
    candidate = ""
    if "ip=" in text:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("ip="):
                candidate = stripped.split("=", 1)[1].strip()
                break
    else:
        first_line = text.splitlines()[0].strip()
        if len(first_line) <= 64:
            candidate = first_line
    if not candidate:
        return ""
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return ""
SSE_KEEPALIVE_SECONDS = 15.0
MAX_CONCURRENT_LONG_POLLS = 512
LONG_POLL_RECENT_WINDOW_SECONDS = 12.0
LONG_POLL_COALESCE_SECONDS = 0.05
HLS_PREFETCH_SEGMENTS_PER_MANIFEST = 2
PRE_END_PREWARM_LEAD_SECONDS = 25.0
PORTAL_ETAG = (
    str(getattr(_portal_html_mod, "PORTAL_ETAG", "") or "").strip('"')
    or hashlib.sha256(PORTAL_HTML.encode("utf-8")).hexdigest()[:16]
)


class PlaylistResolveRequest(BaseModel):
    url: str | None = Field(default=None, max_length=2048)
    m3uText: str | None = Field(default=None, max_length=512_000)
    playlistText: str | None = Field(default=None, max_length=512_000)


class BrandingUploadRequest(BaseModel):
    imageBase64: str = Field(min_length=1)


class RoomBrandingUploadRequest(BaseModel):
    imageBase64: str = Field(min_length=1)
    pin: str = Field(default="", max_length=16)


class RoomBrandingAtlasRequest(BaseModel):
    logoBase64: str | None = None
    posterBase64: str | None = None
    bannerBase64: str | None = None
    partner1Base64: str | None = None
    partner2Base64: str | None = None
    partner3Base64: str | None = None
    slide1Base64: str | None = None
    slide2Base64: str | None = None
    slide3Base64: str | None = None
    slide4Base64: str | None = None
    clearSlots: list[str] = Field(default_factory=list, max_length=10)
    venueMode: VenueMode | None = None
    brandColorA: str | None = Field(default=None, max_length=7)
    brandColorB: str | None = Field(default=None, max_length=7)
    brandColorSurface: str | None = Field(default=None, max_length=7)
    eventTitle: str | None = Field(default=None, max_length=80)
    eventTicker: str | None = Field(default=None, max_length=160)
    brandingStudio: dict[str, Any] | None = None
    pin: str = Field(default="", max_length=16)


class ExtractBrandColorsRequest(BaseModel):
    imageBase64: str | None = None
    useServerLogo: bool = False
    slot: str = Field(default="logo", max_length=16)
    profileSlug: str = Field(default="", max_length=32)


class BrandKitApplyRequest(BaseModel):
    pin: str = Field(default="", max_length=16)


class InternalBrandKitSaveRequest(BaseModel):
    id: str | None = Field(default=None, max_length=48)
    kitId: str | None = Field(default=None, max_length=48)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=160)
    fromGlobal: bool = False
    roomId: int | None = Field(default=None, ge=0, le=511)
    venueMode: VenueMode | None = None
    brandColorA: str | None = Field(default=None, max_length=7)
    brandColorB: str | None = Field(default=None, max_length=7)
    brandColorSurface: str | None = Field(default=None, max_length=7)
    eventTitle: str | None = Field(default=None, max_length=80)
    eventTicker: str | None = Field(default=None, max_length=160)
    brandingStudio: dict[str, Any] | None = None
    logoBase64: str | None = None
    posterBase64: str | None = None
    bannerBase64: str | None = None
    partner1Base64: str | None = None
    partner2Base64: str | None = None
    partner3Base64: str | None = None
    slide1Base64: str | None = None
    slide2Base64: str | None = None
    slide3Base64: str | None = None
    slide4Base64: str | None = None
    clearSlots: list[str] = Field(default_factory=list, max_length=10)
    jingleBase64: str | None = None
    clearJingle: bool = False


_SLOT_B64_ATTRS: tuple[tuple[str, str], ...] = (
    ("logo", "logoBase64"),
    ("poster", "posterBase64"),
    ("banner", "bannerBase64"),
    ("partner1", "partner1Base64"),
    ("partner2", "partner2Base64"),
    ("partner3", "partner3Base64"),
    ("slide1", "slide1Base64"),
    ("slide2", "slide2Base64"),
    ("slide3", "slide3Base64"),
    ("slide4", "slide4Base64"),
)


def _extract_slot_b64_map(model_obj: Any) -> dict[str, str | None]:
    return {slot_name: getattr(model_obj, attr_name, None) for slot_name, attr_name in _SLOT_B64_ATTRS}


class LiveChannelCreateRequest(BaseModel):
    slug: str = Field(min_length=2, max_length=32)
    title: str = Field(default="", max_length=120)
    pullUrl: str = Field(default="", max_length=2048)
    publicBaseUrl: str = Field(default="", max_length=512)


class LiveChannelRotateRequest(BaseModel):
    publicBaseUrl: str = Field(default="", max_length=512)


class YtdlpCookiesUploadRequest(BaseModel):
    cookies: str = Field(default="")
    cookiesText: str = Field(default="")
    content: str = Field(default="")


class YtdlpTestRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)


class WebhookTestRequest(BaseModel):
    webhookUrl: str = Field(default="", max_length=2048)


class RoomShutdownRequest(BaseModel):
    reason: str = Field(default="", max_length=160)


class RoomAdminStaffRequest(BaseModel):
    staff: list[str] | str | None = None
    adminRoomStaff: list[str] | str | None = None


class RoomReactionRequest(BaseModel):
    kind: str = Field(min_length=1, max_length=24)
    by: str = Field(default="", max_length=40)
    senderName: str = Field(default="", max_length=40)
    pin: str = Field(default="", max_length=16)


class RoomMixerRequest(BaseModel):
    action: Literal["status", "enable", "disable", "preload", "transition", "mix"]
    pin: str = Field(default="", max_length=16)
    deck: Literal["A", "B"] | None = None
    targetDeck: Literal["A", "B"] | None = None
    url: str | None = Field(default=None, max_length=2048)
    title: str | None = Field(default=None, max_length=160)
    mediaType: Literal["auto", "video", "audio", "live"] = "auto"
    style: Literal["cut", "crossfade", "dip"] | None = None
    duration: float | None = None
    mixRatio: float | None = None
    mixMode: Literal["fade", "pip_br", "pip_bl", "split"] | None = None
    afv: bool | None = None
    audioGainA: float | None = None
    audioGainB: float | None = None
    muteA: bool | None = None
    muteB: bool | None = None
    micDucking: bool | None = None


class InternalCacheRequest(BaseModel):
    action: Literal["status", "clear"] = "status"
    scope: Literal[
        "status",
        "transcode",
        "resolver",
        "all_non_validator",
        "errors",
        "dns",
        "negative",
        "thumbnails",
        "trim_heap",
    ] = "all_non_validator"


class _SseLimitError(RuntimeError):
    def __init__(self, status_code: int, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class ModerationUpdateRequest(BaseModel):
    inheritGlobal: bool | None = None
    matchMode: str | None = None
    hashSalt: str | None = None
    policy: dict[str, Any] | None = None
    leadStaff: list[str] | str | None = None
    leadStaffNames: list[str] | str | None = None
    staff: list[str] | str | None = None
    staffNames: list[str] | str | None = None
    vipAutoApprove: list[str] | str | None = None
    vipNames: list[str] | str | None = None
    blockedUsers: list[str] | str | None = None
    blockedNames: list[str] | str | None = None
    worldShutdown: bool | None = None
    shutdownMessage: str | None = None
    reason: str | None = None


_PWA_SERVICE_WORKER_JS = """/* VR-Video v3.0.8 Offline Shell Service Worker */
const CACHE_NAME = 'vrvideo-shell-v2132';
const SHELL_URLS = ['/', '/manifest.webmanifest', '/static/icon-192.png', '/static/icon-512.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)).catch(() => undefined)
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(fetch(req));
    return;
  }
  if (url.pathname.startsWith('/static/') || url.pathname === '/manifest.webmanifest') {
    event.respondWith(
      caches.match(req).then((cached) => cached || fetch(req).then((resp) => {
        if (resp && resp.ok) {
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, clone)).catch(() => undefined);
        }
        return resp;
      }))
    );
    return;
  }
  event.respondWith(
    fetch(req).catch(() => caches.match('/'))
  );
});
"""


@functools.lru_cache(maxsize=4)
def _generate_pwa_icon_png(size: int) -> bytes:
    """Deterministically generate a valid crisp VR-Video RGB PNG icon using pure stdlib."""
    dim = max(32, min(int(size), 512))

    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    bg_rgb = b"\x0b\x10\x20"
    card_rgb = b"\x16\x21\x3e"
    ring_rgb = b"\x38\xbd\xf8"
    play_rgb = b"\xf8\xfa\xfc"

    margin = max(4, dim // 12)
    ring_w = max(2, dim // 32)
    tri_left = int(dim * 0.38)
    tri_right = int(dim * 0.72)
    tri_top = int(dim * 0.28)
    tri_bot = int(dim * 0.72)
    tri_mid = dim / 2.0
    tri_half_h = (tri_bot - tri_top) / 2.0
    tri_w = max(1, tri_right - tri_left)

    rows: list[bytes] = []
    for y in range(dim):
        in_y_outer = margin <= y < (dim - margin)
        in_y_inner = (margin + ring_w) <= y < (dim - margin - ring_w)
        row_pixels = bytearray(1 + dim * 3)
        row_pixels[0] = 0  # PNG filter type None
        dy_from_mid = abs(y - tri_mid)
        tri_max_x = (
            tri_left + int((1.0 - (dy_from_mid / tri_half_h)) * tri_w)
            if (tri_top <= y <= tri_bot and tri_half_h > 0)
            else -1
        )
        for x in range(dim):
            offset = 1 + x * 3
            if tri_left <= x <= tri_max_x:
                row_pixels[offset : offset + 3] = play_rgb
            elif in_y_inner and (margin + ring_w) <= x < (dim - margin - ring_w):
                row_pixels[offset : offset + 3] = card_rgb
            elif in_y_outer and margin <= x < (dim - margin):
                row_pixels[offset : offset + 3] = ring_rgb
            else:
                row_pixels[offset : offset + 3] = bg_rgb
        rows.append(bytes(row_pixels))

    ihdr = struct.pack(">IIBBBBB", dim, dim, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"".join(rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _extract_bearer_or_query_key(request: Request, query_key: str) -> str:
    auth = (request.headers.get("authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        if tok:
            return tok
    return (query_key or "").strip()


class _BrandingValidationError(RuntimeError):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _decode_base64_image_payload(raw_value: str) -> bytes:
    """Decode and size-check a raw or data-URI base64 image payload (<= 2 MB)."""
    raw_b64 = re.sub(r"\s+", "", _DATA_URI_IMAGE_RE.sub("", (raw_value or "").strip()))
    if not raw_b64:
        raise _BrandingValidationError("Invalid base64 image payload.", status_code=400)
    if len(raw_b64) > int(MAX_BRANDING_IMAGE_BYTES * 4 / 3) + 64:
        raise _BrandingValidationError("Image exceeds the 2 MB maximum size limit.", status_code=413)
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise _BrandingValidationError("Invalid base64 image payload.", status_code=400) from exc
    if len(decoded) > MAX_BRANDING_IMAGE_BYTES:
        raise _BrandingValidationError("Image exceeds the 2 MB maximum size limit.", status_code=413)
    return decoded


async def _normalize_branding_image_to_jpeg(
    raw_bytes: bytes,
    *,
    ffmpeg_path: str | None = "auto",
) -> bytes:
    """Validate JPEG/PNG magic bytes and re-encode to <=1920x1080 JPEG safely."""
    if not raw_bytes:
        raise _BrandingValidationError("Image payload is empty.", status_code=400)
    if len(raw_bytes) > MAX_BRANDING_IMAGE_BYTES:
        raise _BrandingValidationError("Image exceeds the 2 MB maximum size limit.", status_code=413)

    detected = detect_image_magic(raw_bytes)
    if detected not in ("image/jpeg", "image/png"):
        raise _BrandingValidationError(
            "Unsupported image format. Only JPEG and PNG images are accepted.",
            status_code=400,
        )

    # 1. Prefer Pillow if installed
    try:
        from PIL import Image  # type: ignore[import-not-found]
    except ImportError:
        Image = None

    if Image is not None:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img.load()
                if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                    bg = Image.new("RGB", img.size, (12, 14, 20))
                    rgba = img.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    rgb_img = bg
                else:
                    rgb_img = img.convert("RGB")
                rgb_img.thumbnail((MAX_BRANDING_WIDTH, MAX_BRANDING_HEIGHT))
                out_buf = io.BytesIO()
                rgb_img.save(out_buf, format="JPEG", quality=85, optimize=True)
                out_bytes = out_buf.getvalue()
                if out_bytes.startswith(b"\xff\xd8\xff"):
                    return out_bytes
        except Exception as exc:
            raise _BrandingValidationError("Invalid or corrupt image file.", status_code=400) from exc

    # 2. Fallback to ffmpeg scaling <=1920x1080 -> JPEG
    resolved_ffmpeg = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
    if resolved_ffmpeg:
        vf = (
            f"scale='min({MAX_BRANDING_WIDTH},iw)':'min({MAX_BRANDING_HEIGHT},ih)'"
            ":force_original_aspect_ratio=decrease"
        )
        cmd = [
            resolved_ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-q:v",
            "3",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "pipe:1",
        ]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _stderr = await asyncio.wait_for(
                proc.communicate(input=raw_bytes),
                timeout=BRANDING_FFMPEG_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError as exc:
            proc.kill()
            await proc.wait()
            raise _BrandingValidationError("Image processing timed out.", status_code=504) from exc
        except OSError:
            stdout = b""
            proc = None  # type: ignore[assignment]

        if proc is not None:
            if proc.returncode == 0 and stdout and stdout.startswith(b"\xff\xd8\xff"):
                return stdout
            raise _BrandingValidationError("Invalid or corrupt image payload.", status_code=400)

    # 3. Minimal environment without Pillow or ffmpeg: clean JPEG passthrough only
    if detected == "image/jpeg":
        return raw_bytes
    raise _BrandingValidationError(
        "PNG conversion requires Pillow or ffmpeg on this server; upload a JPEG image instead.",
        status_code=400,
    )


class _UpstreamStaleError(Exception):
    """Internal signal that a cached upstream URL returned 403/404/410 and should be re-resolved once."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"Upstream returned stale HTTP {status_code}")
        self.status_code = status_code


_TRUSTED_PROXY_IPV4_NETWORKS: tuple[ipaddress.IPv4Network, ...] = (
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("169.254.0.0/16"),
)
_TRUSTED_PROXY_IPV6_NETWORKS: tuple[ipaddress.IPv6Network, ...] = (
    ipaddress.IPv6Network("::1/128"),
    ipaddress.IPv6Network("fc00::/7"),
    ipaddress.IPv6Network("fe80::/10"),
)


def _is_trusted_proxy_peer(peer: str) -> bool:
    """Return True when peer is a local loopback, RFC1918/ULA private, or link-local reverse proxy.

    Explicitly checks trusted local/bridge CIDRs (handling IPv4-mapped IPv6 such as ``::ffff:10.0.2.2``)
    so NS8 rootless Podman/Traefik bridge peers (``10.0.2.2``, ``10.88.0.1``, ``169.254.x.x``) are
    trusted while public or documentation IPs (e.g. ``203.0.113.5``) are rejected.
    """
    raw = (peer or "").strip()
    if not raw:
        return False
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if isinstance(ip, ipaddress.IPv4Address):
        return any(ip in net for net in _TRUSTED_PROXY_IPV4_NETWORKS)
    return any(ip in net for net in _TRUSTED_PROXY_IPV6_NETWORKS)


def _get_client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if _is_trusted_proxy_peer(peer):
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            first = xff.split(",", 1)[0].strip()
            if first:
                return first
    return peer


def _get_public_base_url(request: Request) -> str:
    peer = request.client.host if request.client else ""
    if _is_trusted_proxy_peer(peer):
        xf_proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
        raw_xf_host = request.headers.get("x-forwarded-host", "")
        xf_host = (
            raw_xf_host.split(",", 1)[0].strip()
            if raw_xf_host
            else request.headers.get("host", "").split(",", 1)[0].strip()
        )
        if (
            xf_proto in ("http", "https")
            and xf_host
            and not any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() or ch in "/\\@" for ch in xf_host)
        ):
            return f"{xf_proto}://{xf_host}"
    return str(request.base_url).rstrip("/")


_LOCAL_M3U8_URI_ATTR_RE = re.compile(r'(?<![A-Za-z0-9_-])URI="([^"]*)"')


def _rewrite_local_m3u8_to_absolute(m3u8_text: str, base_dir_url: str) -> str:
    """Rewrite relative URIs in a local HLS playlist to full absolute URLs.

    Windows MediaFoundation (AVPro / WMFSDK) resolves relative HLS segment paths against the
    pre-redirect request URL (e.g. /api/v1/dyn/pc/3) after a 302 redirect, causing HTTP 404.
    """
    clean_base = base_dir_url if base_dir_url.endswith("/") else f"{base_dir_url}/"
    trailing_newline = "\n" if m3u8_text.endswith(("\n", "\r")) else ""
    out_lines: list[str] = []

    def _replace_uri_attr(match: re.Match[str]) -> str:
        raw_uri = match.group(1).strip()
        if not raw_uri or raw_uri.lower().startswith(("http://", "https://")):
            return match.group(0)
        return f'URI="{urljoin(clean_base, raw_uri)}"'

    for line in m3u8_text.splitlines():
        stripped = line.strip()
        if not stripped:
            out_lines.append("")
        elif stripped.startswith("#"):
            out_lines.append(_LOCAL_M3U8_URI_ATTR_RE.sub(_replace_uri_attr, stripped))
        elif stripped.lower().startswith(("http://", "https://")):
            out_lines.append(stripped)
        else:
            out_lines.append(urljoin(clean_base, stripped))

    return "\n".join(out_lines) + trailing_newline


def _portal_html_response(request: Request | None = None) -> Response:
    etag = f'"{PORTAL_ETAG}"'
    headers = {
        "ETag": etag,
        "Cache-Control": "public, max-age=60",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' https: data:; "
            "frame-ancestors 'none'"
        ),
    }
    if request is not None:
        inm = (request.headers.get("if-none-match") or "").strip()
        if inm:
            tokens = [t.strip() for t in inm.split(",")]
            if "*" in tokens or etag in tokens or f"W/{etag}" in tokens:
                return Response(status_code=304, headers=headers)
    return HTMLResponse(content=PORTAL_HTML, headers=headers)


def _error_response(status_code: int, code: ErrorCode, message: str, details: object = None) -> JSONResponse:
    envelope = ErrorEnvelope(error=ErrorDetail(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=envelope.model_dump(exclude_none=True))


def _verify_internal_token(request: Request, runtime: AppRuntime) -> bool:
    expected = runtime.internal_token
    provided = (request.headers.get("x-vrvideo-internal-token") or "").strip()
    return bool(expected and provided and hmac.compare_digest(provided, expected))


def _serve_branding_bytes(
    request: Request,
    *,
    data: bytes | None = None,
    file_path: Path | None = None,
    version: str,
    media_type: str = "auto",
    cache_control: str = "public, max-age=300",
    not_found_detail: str = "Branding image unavailable.",
) -> Response:
    etag = f'"{version}"'
    headers = {
        "ETag": etag,
        "Cache-Control": cache_control,
        "X-Content-Type-Options": "nosniff",
    }
    inm = (request.headers.get("if-none-match") or "").strip()
    if inm and (inm == etag or inm == f"W/{etag}"):
        return Response(status_code=304, headers=headers)
    if file_path is not None:
        try:
            if request.method == "HEAD":
                size = file_path.stat().st_size
                eff_media = media_type
                if not eff_media or eff_media == "auto":
                    with file_path.open("rb") as fh:
                        eff_media = detect_atlas_media_type(fh.read(16))
                return Response(
                    status_code=200,
                    media_type=eff_media,
                    headers={**headers, "Content-Length": str(size)},
                )
            raw = file_path.read_bytes()
        except OSError:
            return _error_response(404, "SLOT_NOT_FOUND", not_found_detail)
        eff_media = detect_atlas_media_type(raw) if (not media_type or media_type == "auto") else media_type
        return Response(content=raw, media_type=eff_media, headers=headers)
    if data is None:
        return _error_response(404, "SLOT_NOT_FOUND", not_found_detail)
    eff_media = detect_atlas_media_type(data) if (not media_type or media_type == "auto") else media_type
    if request.method == "HEAD":
        return Response(
            status_code=200,
            media_type=eff_media,
            headers={**headers, "Content-Length": str(len(data))},
        )
    return Response(content=data, media_type=eff_media, headers=headers)


def _sanitize_proxy_content_type(raw_ct: str | None, fallback: str) -> str:
    ct = (raw_ct or "").split(";", 1)[0].strip().lower()
    if any(ct.startswith(prefix) for prefix in SAFE_PROXY_CONTENT_TYPES):
        return ct
    fb = fallback.split(";", 1)[0].strip().lower()
    if any(fb.startswith(prefix) for prefix in SAFE_PROXY_CONTENT_TYPES):
        return fb
    return "application/octet-stream"


class SimpleRateLimiter:
    """Bounded per-IP sliding-window rate limiter for ad-hoc relay requests."""

    def __init__(self, max_requests: int = 30, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}

    def is_limited(self, key: str, *, max_requests: int | None = None) -> bool:
        limit = self.max_requests if max_requests is None else max_requests
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits.get(key)
        if not bucket:
            return False
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return len(bucket) >= limit

    def record(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        if len(self._hits) > 2048:
            self._hits.clear()
        bucket = self._hits.setdefault(key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        bucket.append(now)

    def allow(self, key: str, *, max_requests: int | None = None) -> bool:
        limit = self.max_requests if max_requests is None else max_requests
        now = time.monotonic()
        cutoff = now - self.window_seconds
        if len(self._hits) > 2048:
            self._hits.clear()
        bucket = self._hits.setdefault(key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def _read_process_rss_bytes() -> int:
    """Read current process RSS bytes across Linux cgroup/procfs and Windows."""
    try:
        rss_bytes, _ = ServerTelemetry._read_linux_memory()
        if rss_bytes > 0:
            return int(rss_bytes)
    except Exception:
        pass
    if os.name == "nt":
        try:
            class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return int(counters.WorkingSetSize)
        except Exception:
            pass
    return 0


def _release_process_heap() -> None:
    """Reclaim unreachable Python objects and nudge glibc to return free heap pages to the OS."""
    try:
        gc.collect()
    except Exception:
        pass
    if os.name == "posix":
        try:
            libc = ctypes.CDLL("libc.so.6")
            libc.malloc_trim(0)
        except Exception:
            pass


class AppRuntime:
    """Holds mutable runtime dependencies so tests and production share identical logic."""

    def __init__(
        self,
        data_dir: Path,
        ytdlp_dir: Path,
        *,
        resolver: MediaResolver | None = None,
        updater: YtdlpUpdater | None = None,
        enable_background_tasks: bool = True,
        enable_room_long_poll: bool | None = None,
        http_client: httpx.AsyncClient | None = None,
        relay_rate_limit_per_min: int = 90,
        search_rate_limit_per_min: int = 10,
        room_rate_limit_per_min: int = 20,
        room_branding_rate_limit_per_10min: int = ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN,
        stinger_rate_limit_per_5min: int = 4,
        color_extract_rate_limit_per_min: int = 30,
        thumbnail_proxy: ThumbnailProxy | None = None,
        search_service: LiveSearchService | None = None,
        room_manager: RoomManager | None = None,
        subtitle_manager: SubtitleManager | None = None,
        transcode_manager: TranscodeManager | None = None,
        hls_proxy: HlsProxyStore | None = None,
        spotify_bridge: SpotifyBridgeService | None = None,
        analytics: AnalyticsTracker | None = None,
        live_manager: LiveChannelManager | None = None,
        scheduler: EventScheduler | None = None,
        webhook_dispatcher: DiscordWebhookDispatcher | None = None,
        profile_manager: WorldProfileManager | None = None,
        catalog_validator: CatalogSourceValidator | None = None,
        radio_directory: RadioDirectoryManager | None = None,
        program_mixer: ProgramMixerManager | None = None,
        brand_kit_store: DiskBrandKitStore | None = None,
        stinger_manager: BrandStingerManager | None = None,
    ) -> None:
        self.store = StateStore(data_dir)
        self.data_dir: Path = self.store.data_dir
        self.updater = updater or YtdlpUpdater(ytdlp_dir)
        self.resolver = resolver or MediaResolver(self.updater, http_client=http_client, data_dir=self.store.data_dir)
        if self.resolver._data_dir is None:
            self.resolver.set_data_dir(self.store.data_dir)
        self.catalog_manager = CatalogManager(self.store, self.resolver)
        self.server_list_manager = ServerListManager(self.store, self.resolver, http_client=http_client)
        self.settings: ServerSettings = self.store.load_settings()
        self.server_list_sources: list[ServerListSourceConfig] = []
        self.thumbnail_proxy = thumbnail_proxy or ThumbnailProxy(
            http_client=http_client,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
            cache_dir=self.store.data_dir / "thumb-cache",
        )
        self.search_service = search_service or LiveSearchService(
            self.updater,
            http_client=http_client,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        self.room_manager = room_manager or RoomManager(
            max_rooms=MAX_ROOMS,
            slots_per_room=MAX_ROOM_SLOTS,
            max_dynamic_slots=MAX_DYNAMIC_SLOTS,
        )
        self.subtitle_manager = subtitle_manager or SubtitleManager(
            self.updater,
            http_client=http_client,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        self.transcode_manager = transcode_manager or TranscodeManager(
            max_concurrent_transcodes=self.settings.maxConcurrentTranscodes,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
            probe_cache_path=self.store.data_dir / "ffprobe-cache.json.gz",
        )
        self.catalog_validator = catalog_validator or CatalogSourceValidator(
            self.store,
            self.resolver,
            self.transcode_manager,
            http_client=http_client,
            max_concurrency=self.settings.validatorWorkers,
            check_delay_seconds=self.settings.validatorCheckDelayMs / 1000.0,
            hard_timeout_seconds=self.settings.validatorHardTimeoutSeconds,
            stall_threshold_seconds=self.settings.validatorStallThresholdSeconds,
            enabled=self.settings.validatorEnabled,
        )
        self.catalog_validator.set_task_alive_getter(self.is_validator_task_alive)
        self.catalog_validator.set_list_titles_getter(self._get_validator_list_titles)
        self.catalog_validator.set_list_metadata_getter(self._get_validator_list_metadata)
        self.radio_directory = radio_directory or RadioDirectoryManager(
            self.store.data_dir,
            http_client=http_client,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        self.server_list_manager.set_validator(self.catalog_validator)
        self.hls_proxy = hls_proxy or HlsProxyStore()
        self.hls_ram_cache = HlsAssetRamCache()
        self.live_audio_hub = LiveAudioFanoutHub()
        self.vod_range_cache = VodRangeBlockCache()
        self.json_cache = SerializedJsonCache()
        self.local_seg_cache = LocalSegmentRamCache()
        self.telemetry = ServerTelemetry()
        self.enable_hls_prefetch: bool = bool(enable_background_tasks)
        self.enable_room_long_poll: bool = (
            bool(enable_background_tasks)
            if enable_room_long_poll is None
            else bool(enable_room_long_poll)
        )
        self.hls_retry_delay_seconds: float = 0.15
        self._hls_prefetch_sem: asyncio.Semaphore = asyncio.Semaphore(4)
        self._hls_prefetch_keys: set[str] = set()
        self._hls_prefetch_tasks: set[asyncio.Task[None]] = set()
        self._hls_url_prewarm_keys: set[str] = set()
        self._hls_url_prewarm_tasks: set[asyncio.Task[None]] = set()
        self._pre_end_prewarmed_seqs: dict[int, int] = {}
        self._long_poll_shutdown_event: asyncio.Event | None = None
        self._room_long_poll_waiters: dict[int, asyncio.Event] = {}
        self._room_last_world_fp: dict[int, tuple[Any, ...]] = {}
        self._room_last_owner_poll_mono: dict[int, float] = {}
        self._long_poll_active: int = 0
        self._long_poll_total: int = 0
        self._long_poll_wakeups: int = 0
        self._long_poll_timeouts: int = 0
        self._long_poll_wait_ms_sum: float = 0.0
        self.v2_hub: V2RoomStreamHub = V2RoomStreamHub(max_concurrent=MAX_CONCURRENT_V2_STREAMS)
        self._connect_autodj_tasks: dict[int, asyncio.Task[None]] = {}
        self.connect_auto_dj_delay_seconds: float = 5.5
        self._last_rooms_snap_fp: tuple[int, int, int] = (0, 0, 0)
        self._last_hls_snap_count: int = 0
        self._last_resolver_snap_fp: tuple[int, str] = (0, "")
        self._thumb_prewarm_tasks: set[asyncio.Task[None]] = set()
        self._thumb_prewarm_urls: set[str] = set()
        self._last_discord_now_playing: dict[int, tuple[int, str]] = {}
        self._public_base_url_hint: str = ""
        self._sse_presence_last_notify: dict[int, float] = {}
        self.spotify_bridge = spotify_bridge or SpotifyBridgeService(
            http_client=http_client,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        self.analytics = analytics or AnalyticsTracker(self.store.data_dir / "analytics.json")
        self.live_manager = live_manager or LiveChannelManager(self.store.data_dir)
        self.scheduler = scheduler or EventScheduler(self.store.data_dir)
        self.webhook_dispatcher = webhook_dispatcher or DiscordWebhookDispatcher(
            http_client=http_client,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        self.profile_manager = profile_manager or WorldProfileManager(self.store.data_dir)
        self.program_mixer = program_mixer or ProgramMixerManager(
            max_rooms=self.settings.maxProgramMixerRooms,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        self.internal_token: str = ""
        self._client_key_salt: str = secrets.token_hex(16)
        self.global_branding = DiskBrandingStore(
            self.store.data_dir / "branding",
            image_path=self.store.data_dir / "idle-branding.jpg",
            allow_inherit_venue=False,
        )
        self.brand_kit_store = brand_kit_store or DiskBrandKitStore(
            self.store.data_dir / "brand-kits"
        )
        self.stinger_manager = stinger_manager or BrandStingerManager(
            ffmpeg_path=self.transcode_manager._ffmpeg_path,
        )
        self.global_moderation = DiskModerationStore(
            self.store.data_dir / "moderation.json",
            is_profile=False,
            default_salt_prefix="vrv",
        )
        self.idle_branding_path: Path = self.global_branding.image_path
        self._playlist_cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._live_restream_job_keys: OrderedDict[str, None] = OrderedDict()
        self._community_playcount_dirty: bool = False
        self._last_playcount_flush_mono: float = time.monotonic()
        self.enable_background_tasks = enable_background_tasks
        self.rate_limiter = SimpleRateLimiter(max_requests=relay_rate_limit_per_min, window_seconds=60.0)
        self.search_rate_limiter = SimpleRateLimiter(max_requests=search_rate_limit_per_min, window_seconds=60.0)
        self.radio_browse_limiter = SimpleRateLimiter(
            max_requests=max(30, search_rate_limit_per_min),
            window_seconds=60.0,
        )
        self.room_enqueue_limiter = SimpleRateLimiter(max_requests=room_rate_limit_per_min, window_seconds=60.0)
        self.room_branding_upload_limiter = SimpleRateLimiter(
            max_requests=room_branding_rate_limit_per_10min,
            window_seconds=600.0,
        )
        self.stinger_render_limiter = SimpleRateLimiter(
            max_requests=max(1, int(stinger_rate_limit_per_5min)),
            window_seconds=300.0,
        )
        self.color_extract_limiter = SimpleRateLimiter(
            max_requests=max(1, int(color_extract_rate_limit_per_min)),
            window_seconds=60.0,
        )
        self.room_pin_fail_limiter = SimpleRateLimiter(max_requests=5, window_seconds=900.0)
        self.mixer_preview_limiter = SimpleRateLimiter(max_requests=60, window_seconds=60.0)
        self.reaction_client_limiter = SimpleRateLimiter(max_requests=1, window_seconds=3.0)
        self.reaction_ip_limiter = SimpleRateLimiter(max_requests=12, window_seconds=60.0)
        self._sse_room_subscribers: dict[int, set[asyncio.Queue[dict[str, Any] | None]]] = {}
        self._sse_ip_counts: dict[str, int] = {}
        self._sse_keepalive_seconds: float = SSE_KEEPALIVE_SECONDS
        self._sse_shutdown: bool = False
        self.community_burst_limiter = SimpleRateLimiter(max_requests=5, window_seconds=60.0)
        self.community_submit_limiter = SimpleRateLimiter(max_requests=10, window_seconds=3600.0)
        self.community_global_limiter = SimpleRateLimiter(max_requests=120, window_seconds=3600.0)
        self.community_auth_fail_limiter = SimpleRateLimiter(max_requests=5, window_seconds=900.0)
        self.community_hard_storage_cap: int = COMMUNITY_HARD_STORAGE_CAP
        self.community_lock = asyncio.Lock()
        self.community_entries: list[CommunitySubmission] = []
        self._tasks: list[asyncio.Task[None]] = []
        self._validator_task: asyncio.Task[None] | None = None
        self._validator_watchdog_task: asyncio.Task[None] | None = None
        self._validator_watchdog_interval_seconds: float = 30.0
        self._last_validator_stats_log_mono: float = time.monotonic()
        self._prewarm_semaphore: asyncio.Semaphore = asyncio.Semaphore(MAX_CONCURRENT_PREWARMS)
        self._active_prewarm_keys: set[tuple[str, str]] = set()
        self._prewarm_tasks: set[asyncio.Task[None]] = set()
        self._prewarm_pc_events: dict[tuple[str, bool], asyncio.Event] = {}
        self._prewarm_room_targets: dict[tuple[str, bool], list[tuple[int, int]]] = {}
        self.auto_skip_grace_seconds: float = AUTO_SKIP_GRACE_SECONDS
        self._auto_skip_tasks: dict[tuple[int, int], asyncio.Task[None]] = {}
        self._external_http_client = http_client is not None
        self._http_client: httpx.AsyncClient | None = http_client
        self._last_ytdlp_version: str = self.updater.detect_version_sync()
        try:
            env_egress_interval = float(
                os.environ.get("VRVIDEO_EGRESS_IP_CHECK_INTERVAL_SECONDS", EGRESS_IP_CHECK_INTERVAL_SECONDS)
            )
        except (TypeError, ValueError):
            env_egress_interval = EGRESS_IP_CHECK_INTERVAL_SECONDS
        self.egress_ip_check_interval_seconds: float = max(0.0, env_egress_interval)
        self._egress_ip_probe_fn: Callable[[], Awaitable[str]] | None = None
        self._last_egress_ip: str = ""
        self._egress_probe_failures: int = 0
        self._network_recovery_lock: asyncio.Lock = asyncio.Lock()
        self._last_network_recovery_mono: float = -1e9
        self._last_network_recovery_at: str = ""
        self._last_network_recovery_reason: str = ""
        self._network_recovery_count: int = 0
        self._hls_self_heal_count: int = 0
        self._hls_heal_locks: dict[tuple[str, str, bool], asyncio.Lock] = {}
        self.sync_room_auto_dj_defaults()

    def register_live_restream_job_key(self, job_key: str) -> None:
        if not job_key:
            return
        self._live_restream_job_keys[job_key] = None
        self._live_restream_job_keys.move_to_end(job_key)
        while len(self._live_restream_job_keys) > MAX_LIVE_RESTREAM_TRACKED_KEYS:
            self._live_restream_job_keys.popitem(last=False)

    def sync_room_auto_dj_defaults(self) -> None:
        self.room_manager.configure_global_auto_dj(
            enabled=self.settings.enableAutoDj,
            default_url=self.settings.autoDjDefaultUrl,
            default_title=self.settings.autoDjDefaultTitle,
        )

    def _persist_settings_sync(self) -> None:
        self.store.save_settings(self.settings)
        try:
            self.store._last_mtimes[self.store.settings_path] = (
                self.store.settings_path.stat().st_mtime
                if self.store.settings_path.exists()
                else 0.0
            )
        except OSError:
            pass
        self.wake_all_room_long_polls()

    def compute_config_revision(self) -> int:
        """Deterministic positive 31-bit revision covering stable config, branding, moderation & maintenance."""
        s = self.settings
        g_state = self.global_branding.get_state()
        _, mod_state = resolve_effective_moderation(self.global_moderation)
        maint = self.get_effective_maintenance()
        payload = (
            s.notice,
            bool(s.enableWebRemoteRooms),
            bool(s.enableSubtitles),
            bool(s.enableSponsorBlock),
            bool(s.enableMobileTranscode),
            s.preferredAudioLang,
            bool(s.enableRoomBranding),
            bool(s.roomBrandingRequirePin),
            bool(s.enableRoomBrandKits),
            bool(s.enableBrandStinger),
            bool(s.requirePinForHostControls),
            bool(s.enableAudienceReactions),
            bool(s.enableLiveIngest),
            bool(s.enableAudioDsp),
            bool(s.enableProgramMixer),
            int(s.maxProgramMixerRooms),
            tuple(sorted(s.domainBackendOverrides.items())),
            s.defaults.model_dump_json(),
            bool(g_state.get("hasIdleBranding")),
            str(g_state.get("idleBrandingVersion") or ""),
            str(g_state.get("brandingLayout") or ""),
            str(g_state.get("venueMode") or ""),
            str(g_state.get("brandColorA") or ""),
            str(g_state.get("brandColorB") or ""),
            str(g_state.get("brandColorSurface") or ""),
            str(g_state.get("eventTitle") or ""),
            str(g_state.get("eventTicker") or ""),
            int(g_state.get("brandingFxPacked", 134217664) or 0),
            int(g_state.get("brandingExtrasPacked", 0) or 0),
            int(mod_state.get("revision", 0) or 0),
            bool(maint.get("active")),
            str(maint.get("message") or ""),
        )
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        rev = zlib.crc32(raw) & 0x7FFFFFFF
        return rev if rev > 0 else 1

    def get_meta_revs(self) -> dict[str, int]:
        cat_rev = int(getattr(self.catalog_manager.catalog, "revision", 0) or 0)
        sl_rev = int(getattr(self.server_list_manager.index, "revision", 0) or 0)
        _, mod_state = resolve_effective_moderation(self.global_moderation)
        mod_rev = int(mod_state.get("revision", 0) or 0)
        return {
            "configRev": self.compute_config_revision(),
            "catalogRev": cat_rev,
            "serverListsRev": sl_rev,
            "moderationRev": mod_rev,
        }

    def wake_room_long_poll(self, room_id: int) -> bool:
        ev = self._room_long_poll_waiters.get(room_id)
        if ev is not None:
            ev.set()
            return True
        return False

    def wake_all_room_long_polls(self) -> int:
        woken = 0
        for ev in list(self._room_long_poll_waiters.values()):
            ev.set()
            woken += 1
        woken += self.v2_hub.notify_all()
        return woken

    def get_long_poll_stats(self) -> dict[str, Any]:
        avg_ms = (
            round(self._long_poll_wait_ms_sum / float(self._long_poll_total), 1)
            if self._long_poll_total > 0
            else 0.0
        )
        return {
            "active": int(self._long_poll_active),
            "total": int(self._long_poll_total),
            "wakeups": int(self._long_poll_wakeups),
            "timeouts": int(self._long_poll_timeouts),
            "avgWaitMs": avg_ms,
        }

    def get_effective_maintenance(self) -> dict[str, Any]:
        active = bool(self.settings.maintenanceActive)
        started_at = max(0.0, float(self.settings.maintenanceStartedAtUnix or 0.0))
        expires_at = max(0.0, float(self.settings.maintenanceExpiresAtUnix or 0.0))
        if active and expires_at > 0.0 and time.time() >= expires_at:
            self.settings.maintenanceActive = False
            self.settings.maintenanceStartedAtUnix = 0.0
            self.settings.maintenanceExpiresAtUnix = 0.0
            try:
                self._persist_settings_sync()
            except OSError as exc:
                logger.warning("Failed to persist auto-expired maintenance reset: %s", exc)
            active = False
            started_at = 0.0
            expires_at = 0.0
        msg = ""
        if active:
            msg = sanitize_text(self.settings.maintenanceMessage, 240) or DEFAULT_MAINTENANCE_MESSAGE
        return {
            "active": active,
            "message": msg,
            "startedAtUnix": started_at if active else 0.0,
            "expiresAtUnix": expires_at if active else 0.0,
            "autoClearOnUpdate": bool(self.settings.maintenanceAutoClearOnUpdate),
        }

    def get_internal_maintenance_state(self) -> dict[str, Any]:
        maint = self.get_effective_maintenance()
        configured_msg = sanitize_text(self.settings.maintenanceMessage, 240) or DEFAULT_MAINTENANCE_MESSAGE
        effective_msg = maint["message"] if maint["active"] else configured_msg
        return {
            "ok": True,
            "active": maint["active"],
            "message": effective_msg,
            "startedAtUnix": maint["startedAtUnix"],
            "expiresAtUnix": maint["expiresAtUnix"],
            "autoClearOnUpdate": bool(self.settings.maintenanceAutoClearOnUpdate),
            "autoExpireMinutes": int(self.settings.maintenanceAutoExpireMinutes),
            "maintenanceActive": maint["active"],
            "maintenanceMessage": effective_msg,
            "maintenanceStartedAtUnix": maint["startedAtUnix"],
            "maintenanceExpiresAtUnix": maint["expiresAtUnix"],
            "maintenanceAutoClearOnUpdate": bool(self.settings.maintenanceAutoClearOnUpdate),
            "maintenanceAutoExpireMinutes": int(self.settings.maintenanceAutoExpireMinutes),
        }

    def apply_maintenance_action(
        self,
        action: Literal["start", "stop", "update"],
        *,
        message: str | None = None,
        auto_clear_on_update: bool | None = None,
        auto_expire_minutes: int | None = None,
    ) -> dict[str, Any]:
        self.get_effective_maintenance()
        if message is not None:
            clean_msg = sanitize_text(message, 240)
            self.settings.maintenanceMessage = clean_msg or DEFAULT_MAINTENANCE_MESSAGE
        elif not sanitize_text(self.settings.maintenanceMessage, 240):
            self.settings.maintenanceMessage = DEFAULT_MAINTENANCE_MESSAGE

        if auto_clear_on_update is not None:
            self.settings.maintenanceAutoClearOnUpdate = bool(auto_clear_on_update)
        if auto_expire_minutes is not None:
            self.settings.maintenanceAutoExpireMinutes = max(0, min(240, int(auto_expire_minutes)))

        now = round(time.time(), 3)
        expire_mins = max(0, min(240, int(self.settings.maintenanceAutoExpireMinutes)))
        if action == "start":
            self.settings.maintenanceActive = True
            self.settings.maintenanceStartedAtUnix = now
            self.settings.maintenanceExpiresAtUnix = round(now + expire_mins * 60.0, 3) if expire_mins > 0 else 0.0
        elif action == "stop":
            self.settings.maintenanceActive = False
            self.settings.maintenanceStartedAtUnix = 0.0
            self.settings.maintenanceExpiresAtUnix = 0.0
        elif action == "update":
            if self.settings.maintenanceActive and auto_expire_minutes is not None:
                self.settings.maintenanceExpiresAtUnix = (
                    round(now + expire_mins * 60.0, 3) if expire_mins > 0 else 0.0
                )

        self._persist_settings_sync()
        return self.get_internal_maintenance_state()

    def get_room_state(self, room_id: int, *, mark_polled: bool = True) -> dict[str, Any]:
        active_listeners = len(self._sse_room_subscribers.get(room_id, ()))
        return self.room_manager.get_state(
            room_id,
            mark_polled=mark_polled,
            maintenance_state=self.get_effective_maintenance(),
            global_reactions_enabled=self.settings.enableAudienceReactions,
            active_listeners=active_listeners,
            scene_layer_labels=self.settings.defaultSceneLayerLabels,
            meta_revs=self.get_meta_revs(),
        )

    def _notify_sse_presence_change(
        self,
        room_id: int,
        *,
        exclude_queue: asyncio.Queue[dict[str, Any] | None] | None = None,
    ) -> None:
        subs = self._sse_room_subscribers.get(room_id)
        if not subs:
            return
        targets = [q for q in list(subs) if q is not exclude_queue]
        if not targets:
            return
        now = time.monotonic()
        last = self._sse_presence_last_notify.get(room_id, -1e9)
        if len(subs) > 16 and (now - last) < 0.5:
            return
        self._sse_presence_last_notify[room_id] = now
        try:
            payload = self.get_room_state(room_id, mark_polled=False)
        except RoomNotFoundError:
            return
        msg: dict[str, Any] = {"event": "state", "data": payload}
        for q in targets:
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                pass

    def subscribe_room_events(
        self,
        room_id: int,
        client_ip: str,
    ) -> asyncio.Queue[dict[str, Any] | None]:
        if self._sse_ip_counts.get(client_ip, 0) >= MAX_SSE_STREAMS_PER_IP:
            raise _SseLimitError(
                429,
                "RATE_LIMITED",
                f"Maximum concurrent SSE event streams ({MAX_SSE_STREAMS_PER_IP}) reached for this IP.",
            )
        subs = self._sse_room_subscribers.setdefault(room_id, set())
        if len(subs) >= MAX_SSE_STREAMS_PER_ROOM:
            raise _SseLimitError(
                503,
                "RATE_LIMITED",
                f"Room {room_id} SSE subscriber capacity reached.",
            )
        q: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=64)
        subs.add(q)
        self._sse_ip_counts[client_ip] = self._sse_ip_counts.get(client_ip, 0) + 1
        self._notify_sse_presence_change(room_id, exclude_queue=q)
        return q

    def unsubscribe_room_events(
        self,
        room_id: int,
        client_ip: str,
        q: asyncio.Queue[dict[str, Any] | None],
    ) -> None:
        subs = self._sse_room_subscribers.get(room_id)
        removed = False
        if subs is not None:
            if q in subs:
                subs.discard(q)
                removed = True
            if not subs:
                self._sse_room_subscribers.pop(room_id, None)
                self._sse_presence_last_notify.pop(room_id, None)
        remaining = self._sse_ip_counts.get(client_ip, 0) - 1
        if remaining > 0:
            self._sse_ip_counts[client_ip] = remaining
        else:
            self._sse_ip_counts.pop(client_ip, None)
        if removed:
            self._notify_sse_presence_change(room_id)

    def notify_room_event(
        self,
        room_id: int,
        event_type: str = "state",
        data: dict[str, Any] | None = None,
    ) -> int:
        # Always wake any waiting VRChat Owner long-poll (v1 + v2) BEFORE checking SSE subscribers!
        self.wake_room_long_poll(room_id)
        self.v2_hub.notify_room(room_id)
        subs = self._sse_room_subscribers.get(room_id)
        if not subs:
            return 0
        try:
            payload = data if data is not None else self.get_room_state(room_id, mark_polled=False)
        except RoomNotFoundError:
            return 0
        msg: dict[str, Any] = {"event": event_type, "data": payload}
        delivered = 0
        for q in list(subs):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(msg)
                delivered += 1
            except asyncio.QueueFull:
                pass
        return delivered

    def handle_scheduled_event(self, rule: ScheduleEntry, rooms: list[int]) -> None:
        has_autopilot = any(
            [
                bool(rule.venueMode),
                bool(rule.lightshowPreset),
                bool(rule.brandColorA),
                bool(rule.brandColorB),
                bool(rule.eventTitle),
                bool(rule.eventTicker),
                bool(rule.broadcastText),
            ]
        )
        for rid in rooms:
            if has_autopilot:
                try:
                    self.room_manager.system_apply_autopilot(
                        rid,
                        venue_mode=rule.venueMode,
                        lightshow_preset=rule.lightshowPreset,
                        brand_color_a=rule.brandColorA,
                        brand_color_b=rule.brandColorB,
                        event_title=rule.eventTitle,
                        event_ticker=rule.eventTicker,
                        broadcast_text=rule.broadcastText,
                    )
                except Exception as exc:
                    logger.warning("Scheduled autopilot failed for room %s: %s", rid, exc)
            self.notify_room_event(rid, "state")

        self.webhook_dispatcher.notify_background(
            "events",
            title=f"Scheduled Event Started: {rule.name}",
            description=rule.title or rule.name,
            settings=self.settings,
            fields=[
                {"name": "Rooms", "value": ", ".join(str(r + 1) for r in rooms[:8]), "inline": True},
                {"name": "Event-Sync", "value": "On" if rule.enableEventSync else "Off", "inline": True},
            ],
            color=0x5865F2,
        )

    @staticmethod
    def _measure_dir_bytes_and_files(directory: Path) -> tuple[int, int]:
        total_bytes = 0
        total_files = 0
        if not directory.exists():
            return (0, 0)
        try:
            for item in directory.rglob("*"):
                try:
                    if item.is_file():
                        total_files += 1
                        total_bytes += int(item.stat().st_size)
                except OSError:
                    continue
        except OSError:
            pass
        return (total_bytes, total_files)

    @staticmethod
    def _safe_file_size(path: Path) -> int:
        try:
            return int(path.stat().st_size) if path.is_file() else 0
        except OSError:
            return 0

    def inspect_or_clear_caches(
        self,
        *,
        action: Literal["status", "clear"] = "status",
        scope: Literal[
            "status",
            "transcode",
            "resolver",
            "all_non_validator",
            "errors",
            "dns",
            "negative",
            "thumbnails",
            "trim_heap",
        ] = "status",
    ) -> dict[str, Any]:
        work_dir = self.transcode_manager.work_dir
        radio_cache_path = self.store.data_dir / RADIO_DIRECTORY_CACHE_FILENAME
        server_lists_cache_path = self.store.data_dir / SERVER_LISTS_CACHE_FILENAME
        validator_cache_path = self.catalog_validator._cache_file_path()

        cleared_transcode_bytes = 0
        cleared_transcode_files = 0
        cleared_resolver_entries = 0
        cleared_errors = 0
        cleared_dns_entries = 0
        cleared_negative_entries = 0
        cleared_thumbnail_entries = 0
        cleared_thumbnail_bytes = 0
        rss_before_bytes: int | None = None
        rss_after_bytes: int | None = None
        freed_bytes: int | None = None

        if action == "clear":
            if scope == "errors":
                cleared_errors = self.telemetry.clear_errors()
            if scope == "dns":
                cleared_dns_entries = clear_dns_cache()
            if scope == "negative":
                if hasattr(self.resolver, "clear_negative_cache"):
                    cleared_negative_entries = int(self.resolver.clear_negative_cache())
            if scope == "thumbnails":
                t_before = (
                    self.thumbnail_proxy.stats()
                    if hasattr(self.thumbnail_proxy, "stats")
                    else {"entries": 0, "bytes": 0}
                )
                cleared_thumbnail_entries = int(t_before.get("entries", 0))
                cleared_thumbnail_bytes = int(t_before.get("bytes", 0))
                self.thumbnail_proxy.clear_cache()
            if scope == "trim_heap":
                rss_before_bytes = _read_process_rss_bytes()
                _release_process_heap()
                rss_after_bytes = _read_process_rss_bytes()
                freed_bytes = max(0, rss_before_bytes - rss_after_bytes)
            if scope in ("transcode", "all_non_validator"):
                active_keys = {
                    k
                    for k, proc in self.transcode_manager._active_procs.items()
                    if proc.returncode is None
                }
                if work_dir.exists():
                    try:
                        entries = list(work_dir.iterdir())
                    except OSError:
                        entries = []
                    for entry in entries:
                        if entry.is_dir() and entry.name in active_keys:
                            continue
                        if entry.is_dir():
                            b, f = self._measure_dir_bytes_and_files(entry)
                            shutil.rmtree(entry, ignore_errors=True)
                            cleared_transcode_bytes += b
                            cleared_transcode_files += f
                        else:
                            sz = self._safe_file_size(entry)
                            try:
                                entry.unlink(missing_ok=True)
                                cleared_transcode_bytes += sz
                                cleared_transcode_files += 1
                            except OSError:
                                pass
                for job_key in list(self.transcode_manager._jobs.keys()):
                    if job_key not in active_keys:
                        self.transcode_manager._jobs.pop(job_key, None)
                self.transcode_manager.clear_probe_cache()

            if scope in ("resolver", "all_non_validator"):
                cleared_resolver_entries = len(self.resolver._cache)
                if hasattr(self.resolver, "negative_cache_stats"):
                    cleared_negative_entries = int(self.resolver.negative_cache_stats().get("entries", 0))
                self.resolver.clear_cache()
                self._playlist_cache.clear()
                self.search_service.clear_cache()
                self.spotify_bridge.clear_cache()
                self.transcode_manager.clear_probe_cache()
                self.hls_ram_cache.clear()
                self.vod_range_cache.clear()
                self.local_seg_cache.clear()
                self.json_cache.clear()
                cleared_dns_entries = clear_dns_cache()

            if scope == "all_non_validator":
                t_before = (
                    self.thumbnail_proxy.stats()
                    if hasattr(self.thumbnail_proxy, "stats")
                    else {"entries": 0, "bytes": 0}
                )
                cleared_thumbnail_entries = int(t_before.get("entries", 0))
                cleared_thumbnail_bytes = int(t_before.get("bytes", 0))
                self.thumbnail_proxy.clear_cache()
                for cache_file in (radio_cache_path, server_lists_cache_path):
                    try:
                        cache_file.unlink(missing_ok=True)
                    except OSError:
                        pass

        transcode_bytes, transcode_files = self._measure_dir_bytes_and_files(work_dir)
        resolver_entries = len(self.resolver._cache)
        radio_cache_bytes = self._safe_file_size(radio_cache_path)
        server_lists_bytes = self._safe_file_size(server_lists_cache_path)
        validator_cache_bytes = self._safe_file_size(validator_cache_path)
        total_bytes = transcode_bytes + radio_cache_bytes + server_lists_bytes + validator_cache_bytes
        hls_stats = self.hls_ram_cache.stats()
        vod_stats = self.vod_range_cache.stats()
        local_seg_stats = self.local_seg_cache.stats()
        radio_hub_stats = self.live_audio_hub.stats()
        dns_stats = get_dns_cache_stats()
        json_stats = self.json_cache.stats()
        thumb_stats = (
            self.thumbnail_proxy.stats()
            if hasattr(self.thumbnail_proxy, "stats")
            else {
                "entries": 0,
                "bytes": 0,
                "hotRamBytes": 0,
                "pillowConversions": 0,
                "ffmpegConversions": 0,
                "cooldownSkips": 0,
                "negCacheHits": 0,
                "diskHydrated": 0,
            }
        )
        neg_stats = (
            self.resolver.negative_cache_stats()
            if hasattr(self.resolver, "negative_cache_stats")
            else {"entries": 0, "hits": 0}
        )

        out: dict[str, Any] = {
            "ok": True,
            "action": action,
            "scope": scope if action == "clear" else "status",
            "transcodeBytes": transcode_bytes,
            "transcodeFiles": transcode_files,
            "resolverEntries": resolver_entries,
            "resolverNegativeCacheEntries": neg_stats["entries"],
            "resolverNegativeCacheHits": neg_stats["hits"],
            "radioCacheBytes": radio_cache_bytes,
            "serverListsBytes": server_lists_bytes,
            "validatorCacheBytes": validator_cache_bytes,
            "totalBytes": total_bytes,
            "hlsRamBytes": hls_stats["bytes"],
            "hlsRamEntries": hls_stats["entries"],
            "hlsRamHits": hls_stats["hits"],
            "hlsRamCoalesced": hls_stats["coalesced"],
            "hlsStaleServed": hls_stats.get("staleServed", 0),
            "vodRangeBytes": vod_stats["bytes"],
            "vodRangeEntries": vod_stats["entries"],
            "vodRangeHits": vod_stats["hits"],
            "localSegBytes": local_seg_stats["bytes"],
            "radioFanoutChannels": radio_hub_stats["activeChannels"],
            "radioFanoutSharedJoins": radio_hub_stats["sharedJoins"],
            "radioFanoutReconnects": radio_hub_stats.get("reconnects", 0),
            "dnsCacheEntries": dns_stats["entries"],
            "dnsCacheHits": dns_stats["hits"],
            "dnsStats": dns_stats,
            "thumbnailStats": thumb_stats,
            "probeCacheEntries": len(self.transcode_manager._probe_cache),
            "jsonCacheEntries": json_stats["entries"],
            "jsonCacheHits": json_stats["hits"],
            "cleared": {
                "transcodeBytes": cleared_transcode_bytes,
                "transcodeFiles": cleared_transcode_files,
                "resolverEntries": cleared_resolver_entries,
                "errors": cleared_errors,
                "dnsEntries": cleared_dns_entries,
                "negativeEntries": cleared_negative_entries,
                "thumbnailEntries": cleared_thumbnail_entries,
                "thumbnailBytes": cleared_thumbnail_bytes,
            },
        }
        if rss_before_bytes is not None and rss_after_bytes is not None and freed_bytes is not None:
            out["rssBeforeBytes"] = rss_before_bytes
            out["rssAfterBytes"] = rss_after_bytes
            out["freedBytes"] = freed_bytes
        return out

    def build_live_telemetry(self) -> dict[str, Any]:
        sse_clients = sum(len(subs) for subs in self._sse_room_subscribers.values())
        active_transcodes = sum(
            1 for proc in self.transcode_manager._active_procs.values() if proc.returncode is None
        )
        thumb_stats = (
            self.thumbnail_proxy.stats()
            if hasattr(self.thumbnail_proxy, "stats")
            else None
        )
        snap_kwargs: dict[str, Any] = {
            "hls_stats": self.hls_ram_cache.stats(),
            "vod_stats": self.vod_range_cache.stats(),
            "local_seg_stats": self.local_seg_cache.stats(),
            "radio_hub_stats": self.live_audio_hub.stats(),
            "dns_stats": get_dns_cache_stats(),
            "json_stats": self.json_cache.stats(),
            "sse_clients": sse_clients,
            "active_transcodes": active_transcodes,
            "active_program_mixers": self.program_mixer.active_room_count(),
            "probe_cache_entries": len(self.transcode_manager._probe_cache),
            "tmp_dir": self.transcode_manager.work_dir,
        }
        if "thumbnail_stats" in inspect.signature(self.telemetry.snapshot).parameters:
            snap_kwargs["thumbnail_stats"] = thumb_stats
        snap = self.telemetry.snapshot(**snap_kwargs)
        snap["longPoll"] = self.get_long_poll_stats()
        snap["v2Stream"] = self.v2_hub.get_stats()
        return snap

    def schedule_hls_url_prewarm(
        self,
        stream_url: str,
        *,
        headers: dict[str, str] | None = None,
        platform: Platform = "pc",
        catalog_url: str = "",
        public_base: str = "",
    ) -> bool:
        """Warm an HLS manifest + up to 2 start/live-edge segments into RAM before VRChat requests it."""
        if not self.enable_hls_prefetch or self._http_client is None:
            return False
        clean_url = (stream_url or "").strip()
        if not clean_url or not clean_url.lower().startswith(("http://", "https://")):
            return False
        parsed_path = (urlparse(clean_url).path or "").lower()
        if ".m3u8" not in parsed_path and "format=m3u8" not in clean_url.lower():
            return False
        if not self.settings.proxyMode:
            return False
        eff_public_base = (public_base or self._public_base_url_hint or "").rstrip("/")
        if not eff_public_base:
            return False
        if clean_url in self._hls_url_prewarm_keys or len(self._hls_url_prewarm_tasks) >= 6:
            return False
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return False

        self._hls_url_prewarm_keys.add(clean_url)

        async def _prewarm_hls() -> None:
            try:
                async with self._hls_prefetch_sem:
                    client = self._http_client
                    if client is None:
                        return
                    try:
                        entry = self.hls_proxy.register(
                            clean_url,
                            kind="playlist",
                            ext="m3u8",
                            headers=headers or {},
                            platform=platform,
                            catalog_url=catalog_url,
                            source_url=catalog_url or clean_url,
                            is_root_playlist=True,
                        )
                    except UnsafeUrlError:
                        return

                    async def _fetch_and_cache_playlist(pl_entry: Any) -> str:
                        m_key = ("m3u8", pl_entry.token)
                        cached = self.hls_ram_cache.get(m_key)
                        if cached is not None:
                            return cached.data.decode("utf-8", errors="replace")
                        req_headers = _build_upstream_proxy_headers(pl_entry.headers)
                        up_resp, f_url, up_err = await _fetch_upstream_with_redirects(
                            client,
                            pl_entry.url,
                            method="GET",
                            headers=req_headers,
                            runtime=self,
                            platform=pl_entry.platform,
                            stream=True,
                            enforce_allowlist=False,
                        )
                        if up_err is not None or up_resp is None:
                            return ""
                        try:
                            if up_resp.status_code != 200:
                                return ""
                            chunks: list[bytes] = []
                            total = 0
                            async for ch in up_resp.aiter_bytes(chunk_size=32768):
                                total += len(ch)
                                if total > MAX_HLS_MANIFEST_BYTES:
                                    return ""
                                chunks.append(ch)
                        finally:
                            try:
                                await up_resp.aclose()
                            except (httpx.HTTPError, OSError):
                                pass
                        raw_text = b"".join(chunks).decode("utf-8", errors="replace")
                        if not raw_text:
                            return ""
                        try:
                            rewritten = rewrite_hls_manifest(
                                raw_text,
                                base_url=f_url,
                                public_base=eff_public_base,
                                store=self.hls_proxy,
                                headers=pl_entry.headers,
                                platform=pl_entry.platform,
                                catalog_url=pl_entry.catalog_url,
                                source_url=pl_entry.source_url,
                                audio_only=pl_entry.audio_only,
                                parent_token=pl_entry.token,
                            )
                        except UnsafeUrlError:
                            return ""
                        self.hls_ram_cache.put(
                            m_key,
                            CachedHlsAsset(
                                data=rewritten.encode("utf-8"),
                                content_type="application/vnd.apple.mpegurl",
                                expires_at=time.monotonic() + self.hls_ram_cache.manifest_ttl_seconds,
                            ),
                        )
                        return rewritten

                    rewritten_top = await _fetch_and_cache_playlist(entry)
                    if not rewritten_top:
                        return
                    media_manifest = rewritten_top
                    # If this is a master playlist, follow the first variant playlist once
                    if "#EXT-X-STREAM-INF:" in rewritten_top and "#EXTINF:" not in rewritten_top:
                        for line in rewritten_top.splitlines():
                            m_var = re.search(r"/api/v1/hls/([A-Za-z0-9_-]+)\.m3u8(?:\s|$)", line)
                            if m_var:
                                var_entry = self.hls_proxy.get(m_var.group(1))
                                if var_entry is not None:
                                    media_manifest = await _fetch_and_cache_playlist(var_entry)
                                break
                    if media_manifest and "#EXTINF:" in media_manifest:
                        is_vod_pl = "#EXT-X-ENDLIST" in media_manifest
                        seg_lines = media_manifest.splitlines()
                        scan_iter = seg_lines if is_vod_pl else reversed(seg_lines)
                        prefetched = 0
                        for seg_line in scan_iter:
                            if "/api/v1/hls/" not in seg_line:
                                continue
                            m_seg = re.search(
                                r"/api/v1/hls/([A-Za-z0-9_-]+)\.(ts|m4s|mp4|aac)(?:\s|$)",
                                seg_line,
                            )
                            if m_seg:
                                self.schedule_hls_segment_prefetch(m_seg.group(1), m_seg.group(2))
                                prefetched += 1
                                if prefetched >= HLS_PREFETCH_SEGMENTS_PER_MANIFEST:
                                    break
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.debug("HLS playNow prewarm skipped for %s: %s", clean_url, exc)
            finally:
                self._hls_url_prewarm_keys.discard(clean_url)

        task = loop.create_task(_prewarm_hls(), name=f"hls-url-prewarm-{len(self._hls_url_prewarm_tasks)}")
        self._hls_url_prewarm_tasks.add(task)

        def _done_url(t: asyncio.Task[None], u: str = clean_url) -> None:
            self._hls_url_prewarm_tasks.discard(t)
            self._hls_url_prewarm_keys.discard(u)

        task.add_done_callback(_done_url)
        return True

    def check_pre_end_room_prewarm(self) -> int:
        """Proactively re-warm the upcoming track for VOD rooms within 25s of finishing."""
        if not self.settings.enableCrossPlatformPrewarm or not self.settings.relayEnabled:
            return 0
        nearing = self.room_manager.get_rooms_nearing_end(lead_seconds=PRE_END_PREWARM_LEAD_SECONDS)
        if not nearing:
            return 0
        scheduled = 0
        active_rids = {rid for rid, _ in nearing}
        for stale_rid in [r for r in self._pre_end_prewarmed_seqs if r not in active_rids]:
            self._pre_end_prewarmed_seqs.pop(stale_rid, None)
        for rid, active_seq in nearing:
            if self._pre_end_prewarmed_seqs.get(rid) == active_seq:
                continue
            self._pre_end_prewarmed_seqs[rid] = active_seq
            scheduled += self.prewarm_room_next_slot(rid)
        return scheduled

    def schedule_hls_segment_prefetch(self, token: str, ext: str) -> bool:
        """Prefetch the next/latest rewritten HLS segment into RAM so even the 1st client gets a cache hit."""
        if not self.enable_hls_prefetch or self._http_client is None:
            return False
        ext_low = (ext or "").lower()
        if ext_low not in ("ts", "m4s", "mp4", "aac") or not token:
            return False
        seg_key = ("seg", token, ext_low)
        if self.hls_ram_cache.get(seg_key) is not None:
            return False
        if token in self._hls_prefetch_keys or len(self._hls_prefetch_tasks) >= 12:
            return False
        entry = self.hls_proxy.get(token)
        if entry is None or entry.kind != "segment":
            return False
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return False

        self._hls_prefetch_keys.add(token)

        async def _prefetch() -> None:
            try:
                async with self._hls_prefetch_sem:
                    client = self._http_client
                    if client is None or self.hls_ram_cache.get(seg_key) is not None:
                        return
                    req_headers = _build_upstream_proxy_headers(entry.headers)
                    up_resp, _furl, up_err = await _fetch_upstream_with_redirects(
                        client,
                        entry.url,
                        method="GET",
                        headers=req_headers,
                        runtime=self,
                        platform=entry.platform,
                        stream=True,
                        enforce_allowlist=False,
                    )
                    if up_err is not None or up_resp is None:
                        return
                    try:
                        if up_resp.status_code not in (200, 206):
                            return
                        if up_resp.headers.get("content-encoding"):
                            return
                        cl_s = (up_resp.headers.get("content-length") or "").strip()
                        max_seg = self.hls_ram_cache.max_item_bytes
                        if cl_s.isdigit() and int(cl_s) > max_seg:
                            return
                        chunks: list[bytes] = []
                        total = 0
                        async for ch in up_resp.aiter_bytes(chunk_size=65536):
                            total += len(ch)
                            if total > max_seg:
                                return
                            chunks.append(ch)
                        if chunks:
                            seg_ct = sanitize_hls_segment_content_type(
                                up_resp.headers.get("content-type"), ext_low
                            )
                            self.hls_ram_cache.put(
                                seg_key,
                                CachedHlsAsset(
                                    data=b"".join(chunks),
                                    content_type=seg_ct,
                                    expires_at=time.monotonic() + self.hls_ram_cache.segment_ttl_seconds,
                                    status_code=up_resp.status_code,
                                    accept_ranges=up_resp.headers.get("accept-ranges") or "bytes",
                                ),
                            )
                    finally:
                        await up_resp.aclose()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.debug("HLS prefetch skipped for %s: %s", token, exc)
            finally:
                self._hls_prefetch_keys.discard(token)

        task = loop.create_task(_prefetch(), name=f"hls-prefetch-{token[:8]}")
        self._hls_prefetch_tasks.add(task)

        def _done(t: asyncio.Task[None], tok: str = token) -> None:
            self._hls_prefetch_tasks.discard(t)
            self._hls_prefetch_keys.discard(tok)

        task.add_done_callback(_done)
        return True

    def build_prometheus_metrics(self) -> str:
        rooms_active = int(self.room_manager.active_room_count())
        transcodes_active = sum(
            1 for proc in self.transcode_manager._active_procs.values() if proc.returncode is None
        )
        val_status = self.catalog_validator.get_status()
        val_passed = int(val_status.get("passed", 0) or 0)
        val_failed = int(val_status.get("failed", 0) or 0)
        val_checked = max(
            int(val_status.get("checkedThisSession", 0) or 0),
            val_passed + val_failed,
        )
        val_restarts = int(val_status.get("watchdogRestarts", 0) or 0)
        analytics_summary = self.analytics.summary()
        last7 = analytics_summary.get("last7Days", {})
        resolves_total = int(last7.get("totalResolves", 0) or 0)
        cache_hits_total = int(last7.get("cacheHits", 0) or 0)

        hls_stats = self.hls_ram_cache.stats()
        vod_stats = self.vod_range_cache.stats()
        radio_hub_stats = self.live_audio_hub.stats()
        dns_stats = get_dns_cache_stats()
        tel = self.build_live_telemetry()
        live_t = tel["live"]
        sys_t = tel["system"]
        st_counts = tel["statusCounts"]

        lines = [
            "# HELP vrvideo_rooms_active Number of rooms with active queued items.",
            "# TYPE vrvideo_rooms_active gauge",
            f"vrvideo_rooms_active {rooms_active}",
            "# HELP vrvideo_transcodes_active Number of currently running ffmpeg transcode processes.",
            "# TYPE vrvideo_transcodes_active gauge",
            f"vrvideo_transcodes_active {transcodes_active}",
            "# HELP vrvideo_validator_checked Number of catalog targets checked by the validator.",
            "# TYPE vrvideo_validator_checked gauge",
            f"vrvideo_validator_checked {val_checked}",
            "# HELP vrvideo_validator_passed Number of catalog targets currently marked passed.",
            "# TYPE vrvideo_validator_passed gauge",
            f"vrvideo_validator_passed {val_passed}",
            "# HELP vrvideo_validator_failed Number of catalog targets currently marked failed.",
            "# TYPE vrvideo_validator_failed gauge",
            f"vrvideo_validator_failed {val_failed}",
            "# HELP vrvideo_validator_restarts_total Total catalog validator watchdog restarts.",
            "# TYPE vrvideo_validator_restarts_total counter",
            f"vrvideo_validator_restarts_total {val_restarts}",
            "# HELP vrvideo_analytics_resolves_total Total media stream resolves recorded in the retention window.",
            "# TYPE vrvideo_analytics_resolves_total counter",
            f"vrvideo_analytics_resolves_total {resolves_total}",
            "# HELP vrvideo_analytics_cache_hits_total Total resolver cache hits recorded in the retention window.",
            "# TYPE vrvideo_analytics_cache_hits_total counter",
            f"vrvideo_analytics_cache_hits_total {cache_hits_total}",
            "# HELP vrvideo_hls_cache_hits_total Total shared HLS RAM cache hits (including singleflight coalesced hits).",
            "# TYPE vrvideo_hls_cache_hits_total counter",
            f"vrvideo_hls_cache_hits_total {hls_stats['hits']}",
            "# HELP vrvideo_hls_cache_bytes Current RAM bytes stored in the shared HLS cache.",
            "# TYPE vrvideo_hls_cache_bytes gauge",
            f"vrvideo_hls_cache_bytes {hls_stats['bytes']}",
            "# HELP vrvideo_hls_cache_stale_served_total Live HLS manifests served from stale-if-error grace during upstream blips.",
            "# TYPE vrvideo_hls_cache_stale_served_total counter",
            f"vrvideo_hls_cache_stale_served_total {hls_stats.get('staleServed', 0)}",
            "# HELP vrvideo_vod_cache_hits_total Total shared VOD Range block cache hits.",
            "# TYPE vrvideo_vod_cache_hits_total counter",
            f"vrvideo_vod_cache_hits_total {vod_stats['hits']}",
            "# HELP vrvideo_radio_fanout_channels Active shared live-audio upstream fan-out channels.",
            "# TYPE vrvideo_radio_fanout_channels gauge",
            f"vrvideo_radio_fanout_channels {radio_hub_stats['activeChannels']}",
            "# HELP vrvideo_radio_fanout_shared_joins_total Total clients attached to an already-open live-audio upstream.",
            "# TYPE vrvideo_radio_fanout_shared_joins_total counter",
            f"vrvideo_radio_fanout_shared_joins_total {radio_hub_stats['sharedJoins']}",
            "# HELP vrvideo_radio_fanout_reconnects_total Seamless upstream reconnects performed by the live-audio fan-out hub.",
            "# TYPE vrvideo_radio_fanout_reconnects_total counter",
            f"vrvideo_radio_fanout_reconnects_total {radio_hub_stats.get('reconnects', 0)}",
            "# HELP vrvideo_radio_fanout_stall_recoveries_total Stalled live-audio channels recovered after silent network drop.",
            "# TYPE vrvideo_radio_fanout_stall_recoveries_total counter",
            f"vrvideo_radio_fanout_stall_recoveries_total {radio_hub_stats.get('stallRecoveries', 0)}",
            "# HELP vrvideo_network_recoveries_total Automatic or manual WAN IP / network recovery cycles.",
            "# TYPE vrvideo_network_recoveries_total counter",
            f"vrvideo_network_recoveries_total {int(self._network_recovery_count)}",
            "# HELP vrvideo_hls_self_heals_total In-place stale HLS playlist self-heal re-resolves.",
            "# TYPE vrvideo_hls_self_heals_total counter",
            f"vrvideo_hls_self_heals_total {int(self._hls_self_heal_count)}",
            "# HELP vrvideo_resolver_negative_cache_hits_total Repeated failed stream resolutions short-circuited by negative cooldown cache.",
            "# TYPE vrvideo_resolver_negative_cache_hits_total counter",
            f"vrvideo_resolver_negative_cache_hits_total {getattr(self.resolver, 'negative_cache_hits', 0)}",
            "# HELP vrvideo_dns_cache_hits_total Total SSRF DNS TTL cache hits.",
            "# TYPE vrvideo_dns_cache_hits_total counter",
            f"vrvideo_dns_cache_hits_total {dns_stats['hits']}",
            "# HELP vrvideo_active_streams Currently active in-flight media proxy and HLS HTTP streams.",
            "# TYPE vrvideo_active_streams gauge",
            f"vrvideo_active_streams {live_t['activeStreams']}",
            "# HELP vrvideo_sse_clients Active Web-Remote SSE subscribers across all rooms.",
            "# TYPE vrvideo_sse_clients gauge",
            f"vrvideo_sse_clients {live_t['sseClients']}",
            "# HELP vrvideo_egress_bytes_total Total response bytes sent to VRChat and Web-Remote clients.",
            "# TYPE vrvideo_egress_bytes_total counter",
            f"vrvideo_egress_bytes_total {live_t['totalEgressBytes']}",
            "# HELP vrvideo_cache_saved_bytes_total Total upstream bytes avoided via HLS and VOD RAM caches.",
            "# TYPE vrvideo_cache_saved_bytes_total counter",
            f"vrvideo_cache_saved_bytes_total {live_t['totalSavedBytes']}",
            "# HELP vrvideo_egress_mbps Rolling 10-second outbound throughput in megabits per second.",
            "# TYPE vrvideo_egress_mbps gauge",
            f"vrvideo_egress_mbps {live_t['egressMbps']}",
            "# HELP vrvideo_http_requests_total Total HTTP requests handled since startup.",
            "# TYPE vrvideo_http_requests_total counter",
            f"vrvideo_http_requests_total {live_t['totalRequests']}",
            "# HELP vrvideo_http_status_total HTTP responses partitioned by status class.",
            "# TYPE vrvideo_http_status_total counter",
            f'vrvideo_http_status_total{{code_class="2xx"}} {st_counts["2xx"]}',
            f'vrvideo_http_status_total{{code_class="304"}} {st_counts["304"]}',
            f'vrvideo_http_status_total{{code_class="3xx"}} {st_counts["3xx"]}',
            f'vrvideo_http_status_total{{code_class="4xx"}} {st_counts["4xx"]}',
            f'vrvideo_http_status_total{{code_class="5xx"}} {st_counts["5xx"]}',
            "# HELP vrvideo_event_loop_lag_ms Measured asyncio event-loop scheduling lag in milliseconds.",
            "# TYPE vrvideo_event_loop_lag_ms gauge",
            f"vrvideo_event_loop_lag_ms {sys_t['eventLoopLagMs']}",
            "# HELP vrvideo_process_memory_bytes Current process or cgroup memory usage in bytes.",
            "# TYPE vrvideo_process_memory_bytes gauge",
            f"vrvideo_process_memory_bytes {sys_t['memoryBytes']}",
            "# HELP vrvideo_process_open_fds Number of open file descriptors in the relay process.",
            "# TYPE vrvideo_process_open_fds gauge",
            f"vrvideo_process_open_fds {sys_t['openFds']}",
            "# HELP vrvideo_recent_errors_distinct Distinct grouped upstream/server errors currently in the ringbuffer.",
            "# TYPE vrvideo_recent_errors_distinct gauge",
            f"vrvideo_recent_errors_distinct {len(tel['recentErrors'])}",
            "# HELP vrvideo_room_long_poll_active Currently active waiting VRChat room state long-poll connections.",
            "# TYPE vrvideo_room_long_poll_active gauge",
            f"vrvideo_room_long_poll_active {self._long_poll_active}",
            "# HELP vrvideo_room_long_poll_wakeups_total Total room state long-polls woken immediately by a room event.",
            "# TYPE vrvideo_room_long_poll_wakeups_total counter",
            f"vrvideo_room_long_poll_wakeups_total {self._long_poll_wakeups}",
            "# HELP vrvideo_room_long_poll_timeouts_total Total room state long-polls returning unchanged after wait window.",
            "# TYPE vrvideo_room_long_poll_timeouts_total counter",
            f"vrvideo_room_long_poll_timeouts_total {self._long_poll_timeouts}",
            "# HELP vrvideo_v2_streams_active Currently active waiting API v2 real-time stream connections.",
            "# TYPE vrvideo_v2_streams_active gauge",
            f"vrvideo_v2_streams_active {tel['v2Stream']['active']}",
            "# HELP vrvideo_v2_wakeups_total Total API v2 stream connections woken immediately by a room or global event.",
            "# TYPE vrvideo_v2_wakeups_total counter",
            f"vrvideo_v2_wakeups_total {tel['v2Stream']['wakeups']}",
            "# HELP vrvideo_v2_heartbeats_total Total API v2 stream heartbeat responses returned after idle wait.",
            "# TYPE vrvideo_v2_heartbeats_total counter",
            f"vrvideo_v2_heartbeats_total {tel['v2Stream']['heartbeats']}",
        ]
        for grp, lat in tel["latency"].items():
            lines.append(f'vrvideo_request_latency_p50_ms{{group="{grp}"}} {lat["p50Ms"]}')
            lines.append(f'vrvideo_request_latency_p95_ms{{group="{grp}"}} {lat["p95Ms"]}')
        thumb_stats = (
            self.thumbnail_proxy.stats()
            if hasattr(self.thumbnail_proxy, "stats")
            else None
        )
        if hasattr(self.telemetry, "format_prometheus_metrics"):
            extra_prom = self.telemetry.format_prometheus_metrics(
                tel,
                dns_stats=dns_stats,
                thumbnail_stats=thumb_stats,
            )
            if extra_prom:
                lines.extend(line for line in extra_prom.splitlines() if line)
        else:
            ts_fb = thumb_stats or (
                tel.get("caches", {}).get("thumbnails") if isinstance(tel.get("caches"), dict) else None
            ) or {}
            lines.extend(
                [
                    "# HELP vrvideo_dns_stale_hits_total Total SSRF DNS stale-on-error fallback hits.",
                    "# TYPE vrvideo_dns_stale_hits_total counter",
                    f"vrvideo_dns_stale_hits_total {int(dns_stats.get('staleHits', 0))}",
                    "# HELP vrvideo_thumbnail_cache_entries Number of cached thumbnails tracked by ThumbnailProxy.",
                    "# TYPE vrvideo_thumbnail_cache_entries gauge",
                    f"vrvideo_thumbnail_cache_entries {int(ts_fb.get('entries', 0))}",
                    "# HELP vrvideo_thumbnail_cache_bytes Total bytes stored across cached thumbnails.",
                    "# TYPE vrvideo_thumbnail_cache_bytes gauge",
                    f"vrvideo_thumbnail_cache_bytes {int(ts_fb.get('bytes', 0))}",
                    "# HELP vrvideo_thumbnail_conversions_total Thumbnail resize/re-encode conversions partitioned by engine.",
                    "# TYPE vrvideo_thumbnail_conversions_total counter",
                    f'vrvideo_thumbnail_conversions_total{{engine="pillow"}} {int(ts_fb.get("pillowConversions", 0))}',
                    f'vrvideo_thumbnail_conversions_total{{engine="ffmpeg"}} {int(ts_fb.get("ffmpegConversions", 0))}',
                    "# HELP vrvideo_thumbnail_cooldown_skips_total Thumbnail requests short-circuited by per-host 429 cooldown.",
                    "# TYPE vrvideo_thumbnail_cooldown_skips_total counter",
                    f"vrvideo_thumbnail_cooldown_skips_total {int(ts_fb.get('cooldownSkips', 0))}",
                ]
            )
        return "\n".join(lines) + "\n"

    def get_radio_catalog_count(self) -> int:
        for pl in self.catalog_manager.catalog.playlists:
            if pl.id == "web-radio":
                return len(pl.items)
        return 0

    def schedule_cross_platform_prewarm(
        self,
        url: str,
        platforms: tuple[Platform, ...],
        *,
        media_type_hint: MediaType | None = None,
        room_id: int | None = None,
        dyn_slot: int | None = None,
    ) -> int:
        """Schedule bounded, non-blocking background cache pre-warming for target platforms.

        When `"pc"` is scheduled (or already in flight for the same URL), sibling platforms
        (`"android"`, `"ios"`) wait for `"pc"` to complete first and skip redundant extraction
        whenever `"pc"`'s multi-platform fan-out has already warmed their cache.
        """
        if not self.settings.enableCrossPlatformPrewarm or not self.settings.relayEnabled:
            return 0
        clean_url = (url or "").strip()
        if not clean_url or not clean_url.lower().startswith(("http://", "https://")):
            return 0
        if is_direct_media_url(clean_url, self.settings.defaults.audioExtensions):
            return 0
        if any(
            marker in clean_url
            for marker in ("/Videos/", "/Audio/", "/Items/", "/library/parts/", "/rest/stream")
        ):
            return 0
        known_radio_urls = {st.url.strip().lower() for st in self.settings.radioCustomStations}
        if is_radio_audio_stream_url(clean_url, known_radio_urls=known_radio_urls):
            return 0

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return 0

        audio_only = media_type_hint == "audio"
        ordered_platforms: list[Platform] = []
        seen_plats: set[str] = set()
        if "pc" in platforms:
            ordered_platforms.append("pc")
            seen_plats.add("pc")
        for plat in platforms:
            if plat in VALID_PLATFORMS and plat not in seen_plats:
                ordered_platforms.append(plat)
                seen_plats.add(plat)

        pc_event_key = (clean_url, audio_only)
        room_ctx: tuple[int, int] | None = (
            (int(room_id), int(dyn_slot))
            if (room_id is not None and dyn_slot is not None)
            else None
        )
        scheduled = 0
        for plat in ordered_platforms:
            if len(self._prewarm_tasks) >= MAX_QUEUED_PREWARM_TASKS:
                break
            if self.resolver.has_fresh_cache(clean_url, plat, audio_only=audio_only):
                if plat == "pc" and room_ctx is not None:
                    cached_resolved = (
                        self.resolver.peek_fresh_cache(clean_url, plat, audio_only=audio_only)
                        if hasattr(self.resolver, "peek_fresh_cache")
                        else None
                    )
                    _mark_room_item_ready(self, room_ctx, resolved=cached_resolved)
                continue
            dedupe_key = (clean_url, plat)
            if dedupe_key in self._active_prewarm_keys:
                if plat == "pc" and room_ctx is not None:
                    targets_list = self._prewarm_room_targets.setdefault(pc_event_key, [])
                    if room_ctx not in targets_list:
                        targets_list.append(room_ctx)
                continue
            self._active_prewarm_keys.add(dedupe_key)

            wait_for_pc_event: asyncio.Event | None = None
            signal_pc_event: asyncio.Event | None = None
            if plat == "pc":
                signal_pc_event = asyncio.Event()
                self._prewarm_pc_events[pc_event_key] = signal_pc_event
                if room_ctx is not None:
                    targets_list = self._prewarm_room_targets.setdefault(pc_event_key, [])
                    if room_ctx not in targets_list:
                        targets_list.append(room_ctx)
            else:
                wait_for_pc_event = self._prewarm_pc_events.get(pc_event_key)

            async def _run_prewarm(
                target_url: str = clean_url,
                target_platform: Platform = plat,
                target_audio_only: bool = audio_only,
                key: tuple[str, str] = dedupe_key,
                wait_event: asyncio.Event | None = wait_for_pc_event,
                sig_event: asyncio.Event | None = signal_pc_event,
                ev_key: tuple[str, bool] = pc_event_key,
            ) -> None:
                try:
                    if wait_event is not None:
                        await wait_event.wait()
                        if not self.settings.enableCrossPlatformPrewarm or not self.settings.relayEnabled:
                            return
                        if self.resolver.has_fresh_cache(
                            target_url, target_platform, audio_only=target_audio_only
                        ):
                            return
                    async with self._prewarm_semaphore:
                        if not self.settings.enableCrossPlatformPrewarm or not self.settings.relayEnabled:
                            return
                        if self.resolver.has_fresh_cache(
                            target_url, target_platform, audio_only=target_audio_only
                        ):
                            if target_platform == "pc":
                                cached_resolved = (
                                    self.resolver.peek_fresh_cache(
                                        target_url, target_platform, audio_only=target_audio_only
                                    )
                                    if hasattr(self.resolver, "peek_fresh_cache")
                                    else None
                                )
                                for ctx in self._prewarm_room_targets.pop(ev_key, []):
                                    _mark_room_item_ready(self, ctx, resolved=cached_resolved)
                            return
                        resolved = await self.resolver.resolve_stream(
                            target_url,
                            target_platform,
                            self.settings,
                            audio_only=target_audio_only,
                        )
                        if target_platform == "pc":
                            for ctx in self._prewarm_room_targets.pop(ev_key, []):
                                _mark_room_item_ready(self, ctx, resolved=resolved)
                except asyncio.CancelledError:
                    raise
                except ExtractionError as exc:
                    if target_platform == "pc":
                        err_blob = f"{exc}\n{exc.stderr}"
                        for ctx in self._prewarm_room_targets.pop(ev_key, []):
                            _mark_room_item_error(self, ctx, error_text=err_blob, status_code=502)
                    logger.debug(
                        "Cross-platform pre-warm skipped/failed (fail-open) for %s (%s): %s",
                        target_url,
                        target_platform,
                        exc,
                    )
                except UnsafeUrlError as exc:
                    if target_platform == "pc":
                        for ctx in self._prewarm_room_targets.pop(ev_key, []):
                            _mark_room_item_error(self, ctx, error_text=str(exc), status_code=400)
                    logger.debug(
                        "Cross-platform pre-warm skipped/failed (fail-open) for %s (%s): %s",
                        target_url,
                        target_platform,
                        exc,
                    )
                except Exception as exc:
                    logger.debug(
                        "Cross-platform pre-warm skipped/failed (fail-open) for %s (%s): %s",
                        target_url,
                        target_platform,
                        exc,
                    )
                finally:
                    if sig_event is not None:
                        sig_event.set()
                        if self._prewarm_pc_events.get(ev_key) is sig_event:
                            self._prewarm_pc_events.pop(ev_key, None)
                            self._prewarm_room_targets.pop(ev_key, None)
                    self._active_prewarm_keys.discard(key)

            task = loop.create_task(_run_prewarm(), name=f"prewarm-{plat}")
            self._prewarm_tasks.add(task)

            def _on_prewarm_done(
                done_task: asyncio.Task[None],
                key: tuple[str, str] = dedupe_key,
                sig_event: asyncio.Event | None = signal_pc_event,
                ev_key: tuple[str, bool] = pc_event_key,
            ) -> None:
                self._prewarm_tasks.discard(done_task)
                self._active_prewarm_keys.discard(key)
                if sig_event is not None:
                    sig_event.set()
                    if self._prewarm_pc_events.get(ev_key) is sig_event:
                        self._prewarm_pc_events.pop(ev_key, None)
                        self._prewarm_room_targets.pop(ev_key, None)

            task.add_done_callback(_on_prewarm_done)
            scheduled += 1
        return scheduled

    def _prewarm_thumbnail_bg(self, url: str) -> bool:
        """Schedule fail-open background thumbnail fetch/conversion into ThumbnailProxy cache."""
        clean_url = (url or "").strip()
        if not clean_url or not clean_url.lower().startswith(("http://", "https://")):
            return False
        if clean_url in self._thumb_prewarm_urls or len(self._thumb_prewarm_tasks) >= 8:
            return False
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return False
        self._thumb_prewarm_urls.add(clean_url)

        async def _run_thumb_prewarm(target_url: str = clean_url) -> None:
            try:
                await self.thumbnail_proxy.fetch_thumbnail(target_url, self.settings)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.debug("Background thumbnail prewarm skipped (fail-open) for %s: %s", target_url, exc)
            finally:
                self._thumb_prewarm_urls.discard(target_url)

        task = loop.create_task(_run_thumb_prewarm(), name="prewarm-thumb")
        self._thumb_prewarm_tasks.add(task)

        def _done_cb(done_task: asyncio.Task[None], target_url: str = clean_url) -> None:
            self._thumb_prewarm_tasks.discard(done_task)
            self._thumb_prewarm_urls.discard(target_url)

        task.add_done_callback(_done_cb)
        return True

    def maybe_notify_now_playing(self, room_id: int, *, base_url: str = "") -> bool:
        """Dispatch debounced 'now_playing' Discord embed when room.discord_notify_now_playing is enabled."""
        if base_url:
            self._public_base_url_hint = base_url.strip().rstrip("/")
        try:
            if not self.room_manager.is_discord_now_playing_enabled(room_id):
                return False
            active = self.room_manager.get_active_item(room_id)
        except RoomNotFoundError:
            return False
        if active is None or active.playback_status == "error":
            return False
        title = (active.title or "").strip()
        if not title:
            return False
        sig = (active.seq, title)
        if self._last_discord_now_playing.get(room_id) == sig:
            return False

        desc = f"**{title}**"
        if active.artist:
            desc += f" — {active.artist}"
        if active.dedication:
            desc += f'\n💌 "{active.dedication}"'

        fields: list[dict[str, Any]] = [
            {"name": "Room", "value": f"#{room_id + 1}", "inline": True},
        ]
        if active.artist:
            fields.append({"name": "Artist", "value": active.artist, "inline": True})
        if active.submitted_by:
            fields.append({"name": "Requested By", "value": active.submitted_by, "inline": True})
        if active.dedication:
            fields.append({"name": "Dedication", "value": active.dedication, "inline": False})

        eff_base = (base_url or self._public_base_url_hint or "").strip().rstrip("/")
        embed_url = f"{eff_base}/r/{room_id + 1}" if eff_base else ""
        thumb_url = active.thumbnail_url if active.thumbnail_url.lower().startswith("https://") else ""

        scheduled = self.webhook_dispatcher.notify_background(
            "now_playing",
            title=f"Now Playing in Room {room_id + 1}",
            description=desc,
            settings=self.settings,
            fields=fields,
            color=0x1DB954,
            thumbnail_url=thumb_url,
            embed_url=embed_url,
        )
        if scheduled:
            self._last_discord_now_playing[room_id] = sig
        return scheduled

    def prewarm_room_next_slot(self, room_id: int) -> int:
        """Schedule async background prewarm for up to 2 upcoming queue slots + their thumbnails."""
        try:
            upcoming = self.room_manager.get_upcoming_slot_targets(room_id, limit=2)
        except RoomNotFoundError:
            return 0
        if not upcoming:
            return 0
        total_scheduled = 0
        for nxt in upcoming:
            total_scheduled += self.schedule_cross_platform_prewarm(
                nxt.source_url,
                ("pc", "android"),
                media_type_hint=nxt.media_type,
                room_id=nxt.room,
                dyn_slot=nxt.dyn_slot,
            )
            if nxt.thumbnail_url:
                self._prewarm_thumbnail_bg(nxt.thumbnail_url)
        return total_scheduled

    def _init_internal_token(self) -> str:
        """Generate and persist a 32-byte hex loopback admin token with 0600 permissions on POSIX."""
        token = secrets.token_hex(32)
        self.store.ensure_dir()
        token_path = self.store.data_dir / ".internal-token"
        fd, tmp_name = tempfile.mkstemp(dir=str(self.store.data_dir), prefix=".tmp-tok-")
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(token + "\n")
            os.replace(tmp_name, token_path)
            if os.name == "posix":
                os.chmod(token_path, 0o600)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        self.internal_token = token
        return token

    async def startup(self) -> None:
        self._sse_shutdown = False
        self._long_poll_shutdown_event = asyncio.Event()
        self.v2_hub.reset_shutdown()
        self.store.ensure_dir()
        self.updater.ensure_dir()
        if hasattr(self.updater, "sync_site_to_ram_cache"):
            try:
                await asyncio.to_thread(self.updater.sync_site_to_ram_cache)
            except Exception as exc:
                logger.warning("Failed to sync yt-dlp site mirror to RAM cache: %s", exc)
        self._init_internal_token()
        if self._http_client is None:
            self._http_client = self._create_managed_http_client()
        self._bind_http_client(self._http_client)
        self.transcode_manager.load_probe_cache_from_disk()
        self.catalog_validator.load_from_disk()
        await self.reload_from_disk(use_disk_cache=True)
        restored_rooms = self.room_manager.load_snapshot(self.store.data_dir / "rooms-snapshot.json")
        restored_hls = self.hls_proxy.load_snapshot(self.store.data_dir / "hls-tokens-snapshot.json")
        restored_resolver = (
            self.resolver.load_snapshot(self.store.data_dir / "resolver-cache-snapshot.json")
            if hasattr(self.resolver, "load_snapshot")
            else 0
        )
        self._last_rooms_snap_fp = self.room_manager.state_fingerprint()
        self._last_hls_snap_count = len(self.hls_proxy)
        self._last_resolver_snap_fp = self._resolver_cache_fingerprint()
        if restored_rooms or restored_hls or restored_resolver:
            logger.info(
                "Restored restart-resilient state: %d active room(s), %d HLS proxy token(s), %d resolver cache entry(s).",
                restored_rooms,
                restored_hls,
                restored_resolver,
            )
        await asyncio.to_thread(_release_process_heap)
        if self.enable_background_tasks:
            self._tasks.append(asyncio.create_task(self._config_watch_loop(), name="config-watch"))
            self._tasks.append(asyncio.create_task(self._playlist_refresh_loop(), name="playlist-refresh"))
            self._tasks.append(asyncio.create_task(self._room_cleanup_loop(), name="room-cleanup"))
            self._tasks.append(asyncio.create_task(self._ytdlp_update_loop(), name="ytdlp-auto-update"))
            self._tasks.append(asyncio.create_task(self._scheduler_loop(), name="event-scheduler"))
            self._tasks.append(asyncio.create_task(self._event_loop_lag_loop(), name="event-loop-lag"))
            if self.egress_ip_check_interval_seconds > 0.0:
                self._tasks.append(asyncio.create_task(self._egress_ip_watch_loop(), name="egress-ip-watch"))
            self._spawn_validator_task(startup_delay=5.0)
            self._validator_watchdog_task = asyncio.create_task(
                self._validator_watchdog_loop(),
                name="validator-watchdog",
            )

    @staticmethod
    def _create_managed_http_client() -> httpx.AsyncClient:
        # Never auto-follow redirects — every redirect hop is SSRF-validated manually.
        # Always send a browser-standard User-Agent, ignore upstream source TLS cert errors,
        # use HTTP/1.1 keep-alive pooling (http2=False) so one paused VRChat video stream
        # cannot collapse a shared HTTP/2 socket across sibling streams/thumbnails,
        # and allow a 180s read timeout for paused VRChat video players.
        return httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            http2=False,
            timeout=httpx.Timeout(connect=15.0, read=180.0, write=30.0, pool=15.0),
            limits=httpx.Limits(
                max_connections=300,
                max_keepalive_connections=100,
                keepalive_expiry=30.0,
            ),
            headers={"User-Agent": DEFAULT_RELAY_USER_AGENT},
        )

    def _bind_http_client(self, client: httpx.AsyncClient | None) -> None:
        self.resolver.set_http_client(client)
        self.server_list_manager.set_http_client(client)
        self.catalog_validator.set_http_client(client)
        self.radio_directory.set_http_client(client)
        self.thumbnail_proxy.set_http_client(client)
        self.search_service.set_http_client(client)
        self.subtitle_manager.set_http_client(client)
        self.spotify_bridge.set_http_client(client)
        self.webhook_dispatcher.set_http_client(client)

    async def probe_egress_ip(self) -> str:
        """Probe current public outbound WAN IP via an isolated non-pooled short-timeout HTTP request."""
        if self._egress_ip_probe_fn is not None:
            try:
                return _parse_egress_ip_response(await self._egress_ip_probe_fn())
            except Exception as exc:
                logger.debug("Custom egress IP probe failed: %s", exc)
                return ""
        timeout = httpx.Timeout(
            connect=min(2.5, EGRESS_IP_PROBE_TIMEOUT_SECONDS),
            read=EGRESS_IP_PROBE_TIMEOUT_SECONDS,
            write=2.5,
            pool=2.5,
        )
        try:
            async with httpx.AsyncClient(
                follow_redirects=False,
                http2=False,
                timeout=timeout,
                limits=httpx.Limits(max_connections=2, max_keepalive_connections=0),
                headers={"User-Agent": DEFAULT_RELAY_USER_AGENT},
            ) as probe_client:
                for probe_url in EGRESS_IP_PROBE_URLS:
                    try:
                        resp = await probe_client.get(probe_url)
                        if resp.status_code == 200:
                            parsed_ip = _parse_egress_ip_response(resp.text)
                            if parsed_ip:
                                return parsed_ip
                    except (httpx.HTTPError, OSError):
                        continue
        except Exception as exc:
            logger.debug("Egress IP probe failed: %s", exc)
        return ""

    async def check_egress_ip_once(self) -> dict[str, Any]:
        """Run one egress WAN IP check and trigger automatic network recovery on IP change or outage recovery."""
        new_ip = await self.probe_egress_ip()
        if not new_ip:
            self._egress_probe_failures += 1
            return {
                "ok": False,
                "recovered": False,
                "egressIp": self._last_egress_ip,
                "failures": self._egress_probe_failures,
            }

        prev_ip = self._last_egress_ip
        had_outage = self._egress_probe_failures >= 1
        self._egress_probe_failures = 0
        self._last_egress_ip = new_ip

        if prev_ip and new_ip != prev_ip:
            logger.warning(
                "Detected public WAN egress IP change (%s -> %s); running automatic stream & socket recovery.",
                prev_ip,
                new_ip,
            )
            report = await self.handle_network_recovery(
                reason="wan_ip_changed",
                old_ip=prev_ip,
                new_ip=new_ip,
                force=True,
            )
            return {"ok": True, "recovered": True, "egressIp": new_ip, "report": report}

        if prev_ip and had_outage:
            logger.warning(
                "Detected WAN connectivity recovery on IP %s after outage; refreshing sockets and live streams.",
                new_ip,
            )
            report = await self.handle_network_recovery(
                reason="wan_outage_recovered",
                old_ip=prev_ip,
                new_ip=new_ip,
                force=True,
            )
            return {"ok": True, "recovered": True, "egressIp": new_ip, "report": report}

        return {"ok": True, "recovered": False, "egressIp": new_ip, "failures": 0}

    async def _egress_ip_watch_loop(self) -> None:
        await asyncio.sleep(3.0)
        try:
            await self.check_egress_ip_once()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("Initial egress IP check skipped: %s", exc)
        while True:
            interval = max(5.0, float(self.egress_ip_check_interval_seconds or EGRESS_IP_CHECK_INTERVAL_SECONDS))
            await asyncio.sleep(interval)
            try:
                await self.check_egress_ip_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Error in egress IP watchdog loop: %s", exc)

    async def handle_network_recovery(
        self,
        *,
        reason: str = "manual",
        old_ip: str = "",
        new_ip: str = "",
        force: bool = False,
    ) -> dict[str, Any]:
        """Self-heal all IP-bound caches, keep-alive pools, radio fan-out channels, and live FFmpeg encoders."""
        async with self._network_recovery_lock:
            now_mono = time.monotonic()
            if not force and (now_mono - self._last_network_recovery_mono) < NETWORK_RECOVERY_DEBOUNCE_SECONDS:
                return {
                    "ok": True,
                    "debounced": True,
                    "reason": reason,
                    "networkRecoveryCount": self._network_recovery_count,
                    "lastNetworkRecoveryAt": self._last_network_recovery_at,
                    "egressIp": self._last_egress_ip,
                }

            recycled_http_pool = False
            if not self._external_http_client:
                old_client = self._http_client
                fresh_client = self._create_managed_http_client()
                self._http_client = fresh_client
                self._bind_http_client(fresh_client)
                recycled_http_pool = True
                if old_client is not None:
                    try:
                        await old_client.aclose()
                    except Exception as exc:
                        logger.debug("Closing previous HTTP pool during network recovery failed: %s", exc)

            cleared_dns = clear_dns_cache()
            cleared_resolver = len(getattr(self.resolver, "_cache", ()))
            self.resolver.clear_cache()

            cleared_hls_tokens = len(self.hls_proxy)
            self.hls_proxy.clear()
            cleared_hls_ram = self.hls_ram_cache.clear()
            cleared_vod_ram = self.vod_range_cache.clear()
            self.local_seg_cache.clear()

            for snap_name in ("hls-tokens-snapshot.json", "resolver-cache-snapshot.json"):
                try:
                    (self.store.data_dir / snap_name).unlink(missing_ok=True)
                except OSError:
                    pass
            self._last_hls_snap_count = 0
            self._last_resolver_snap_fp = (0, "")

            reset_radio_channels = 0
            try:
                reset_radio_channels = await self.live_audio_hub.reset_all_channels()
            except Exception as exc:
                logger.warning("Failed resetting live audio hub during network recovery: %s", exc)

            reset_live_transcodes = 0
            try:
                reset_live_transcodes = await self.transcode_manager.reset_live_jobs()
            except Exception as exc:
                logger.warning("Failed resetting live FFmpeg jobs during network recovery: %s", exc)

            reset_program_mixers = 0
            try:
                reset_program_mixers = await self.program_mixer.reset_active_rooms(settings=self.settings)
            except Exception as exc:
                logger.warning("Failed resetting program mixer rooms during network recovery: %s", exc)

            active_rooms = self.room_manager.reset_transient_errors_for_network_recovery()
            prewarmed_rooms = 0
            for rid, active_item in active_rooms:
                if active_item.source_url:
                    scheduled = self.schedule_cross_platform_prewarm(
                        active_item.source_url,
                        ("pc", "android"),
                        media_type_hint=active_item.media_type,
                        room_id=rid,
                        dyn_slot=active_item.dyn_slot if active_item.dyn_slot >= 0 else None,
                    )
                    if scheduled > 0:
                        prewarmed_rooms += 1
                self.notify_room_event(rid, "state")
            self.wake_all_room_long_polls()

            self._last_network_recovery_mono = time.monotonic()
            self._last_network_recovery_at = utc_now_iso()
            self._last_network_recovery_reason = reason
            self._network_recovery_count += 1
            if new_ip:
                self._last_egress_ip = new_ip

            logger.warning(
                "Network recovery #%d complete (reason=%s, ip=%s->%s): pool=%s dns=%d resolver=%d hlsTokens=%d hlsRam=%d vodRam=%d radio=%d liveJobs=%d mixers=%d activeRooms=%d prewarmed=%d",
                self._network_recovery_count,
                reason,
                old_ip or "-",
                new_ip or self._last_egress_ip or "-",
                "recycled" if recycled_http_pool else "external",
                cleared_dns,
                cleared_resolver,
                cleared_hls_tokens,
                cleared_hls_ram,
                cleared_vod_ram,
                reset_radio_channels,
                reset_live_transcodes,
                reset_program_mixers,
                len(active_rooms),
                prewarmed_rooms,
            )
            return {
                "ok": True,
                "debounced": False,
                "reason": reason,
                "oldIp": old_ip,
                "newIp": new_ip or self._last_egress_ip,
                "egressIp": self._last_egress_ip,
                "networkRecoveryCount": self._network_recovery_count,
                "lastNetworkRecoveryAt": self._last_network_recovery_at,
                "recycledHttpPool": recycled_http_pool,
                "clearedDnsEntries": cleared_dns,
                "clearedResolverEntries": cleared_resolver,
                "clearedHlsTokens": cleared_hls_tokens,
                "clearedHlsRamEntries": cleared_hls_ram,
                "clearedVodRamEntries": cleared_vod_ram,
                "resetRadioChannels": reset_radio_channels,
                "resetLiveTranscodes": reset_live_transcodes,
                "resetProgramMixers": reset_program_mixers,
                "notifiedActiveRooms": len(active_rooms),
                "prewarmedRooms": prewarmed_rooms,
            }

    def is_validator_task_alive(self) -> bool:
        return self._validator_task is not None and not self._validator_task.done()

    def _get_validator_list_titles(self) -> dict[str, str]:
        titles: dict[str, str] = {
            "web-radio": self.settings.radioCatalogTitle or "Web Radio (24/7)",
        }
        for src in self.server_list_sources:
            if src.id and src.title:
                titles[src.id] = src.title
        for item in self.server_list_manager.index.lists:
            if item.id and item.title:
                titles[item.id] = item.title
        return titles

    def _get_validator_list_metadata(self) -> dict[str, dict[str, str]]:
        metadata: dict[str, dict[str, str]] = {
            "web-radio": {
                "title": self.settings.radioCatalogTitle or "Web Radio (24/7)",
                "kind": "radio",
                "sourceUrl": "",
            },
        }
        for src in self.server_list_sources:
            if not src.id:
                continue
            kind = str(src.kind or "").strip().lower()
            safe_source_url = (
                ""
                if kind in _PRIVATE_SERVER_KINDS
                else canonicalize_validation_url(src.sourceUrl or "")
            )
            metadata[src.id] = {
                "title": src.title or src.id,
                "kind": kind,
                "sourceUrl": safe_source_url,
            }
        for item in self.server_list_manager.index.lists:
            if not item.id:
                continue
            existing = metadata.get(item.id)
            if existing is None:
                metadata[item.id] = {
                    "title": item.title or item.id,
                    "kind": str(item.kind or "").strip().lower(),
                    "sourceUrl": "",
                }
            elif item.title and not existing.get("title"):
                existing["title"] = item.title
        return metadata

    def _spawn_validator_task(self, *, startup_delay: float = 5.0) -> asyncio.Task[None]:
        self._validator_task = asyncio.create_task(
            self.catalog_validator.run_forever(
                lambda: self.settings,
                startup_delay=startup_delay,
            ),
            name="catalog-validator",
        )
        return self._validator_task

    async def restart_validator_worker(
        self,
        *,
        reason: str = "manual restart",
        spawn_if_disabled: bool = False,
    ) -> None:
        old_task = self._validator_task
        if old_task is not None and not old_task.done():
            old_task.cancel()
            try:
                await asyncio.wait_for(
                    asyncio.gather(old_task, return_exceptions=True),
                    timeout=2.0,
                )
            except asyncio.TimeoutError:
                logger.warning("Timed out waiting for cancelled catalog-validator task to exit.")
        self._validator_task = None
        self.catalog_validator.handle_watchdog_restart(reason=reason)
        if self.enable_background_tasks or spawn_if_disabled:
            self._spawn_validator_task(startup_delay=0.0)

    async def _validator_watchdog_step(self) -> bool:
        task = self._validator_task
        if task is None or task.done():
            if task is None:
                reason = "validator task missing"
            elif task.cancelled():
                reason = "validator task cancelled unexpectedly"
            else:
                exc = task.exception()
                reason = f"validator task crashed: {exc}" if exc else "validator task exited unexpectedly"
                if exc is not None:
                    self.catalog_validator.record_error(reason)
            logger.warning("Validator watchdog restarting task (%s).", reason)
            await self.restart_validator_worker(reason=reason, spawn_if_disabled=True)
            return True

        if self.catalog_validator.is_stalled():
            reason = f"stalled heartbeat (> {int(self.catalog_validator.stall_threshold_seconds)}s)"
            logger.warning("Validator watchdog detected stall (%s); cancelling and respawning worker.", reason)
            await self.restart_validator_worker(reason=reason, spawn_if_disabled=True)
            return True

        now_mono = time.monotonic()
        if (now_mono - self._last_validator_stats_log_mono) >= 300.0:
            summary = self.catalog_validator.get_status()
            if summary["loopState"] == "running":
                self._last_validator_stats_log_mono = now_mono
                logger.info(
                    "Validator watchdog heartbeat: state=%s workers=%d/%d checked=%d passed=%d failed=%d waiting=%d speed=%.1f/min restarts=%d timeouts=%d",
                    summary["loopState"],
                    summary["activeWorkers"],
                    summary["workers"],
                    summary["checkedThisSession"],
                    summary["passed"],
                    summary["failed"],
                    summary["waiting"],
                    summary["checksPerMinute"],
                    summary["watchdogRestarts"],
                    summary["watchdogTimeouts"],
                )
        return False

    async def _validator_watchdog_loop(self) -> None:
        while True:
            await asyncio.sleep(max(0.02, float(self._validator_watchdog_interval_seconds)))
            try:
                await self._validator_watchdog_step()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Error in validator watchdog loop: %s", exc)

    def make_client_key(self, client_ip: str) -> str:
        """Compute an ephemeral salted RAM-only short hash of client IP (never persisted or exposed)."""
        raw = f"{self._client_key_salt}:{(client_ip or 'unknown').strip()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def get_idle_branding_info(self) -> tuple[bool, str]:
        """Return (hasIdleBranding, shortVersionHash) for data_dir/idle-branding.jpg."""
        return self.global_branding.get_info()

    def save_idle_branding_bytes(self, jpeg_bytes: bytes) -> str:
        """Atomically persist idle-branding.jpg as single 16:9 poster and return its short version hash."""
        self.store.ensure_dir()
        ver = self.global_branding.save_single_image(jpeg_bytes)
        self.wake_all_room_long_polls()
        return ver

    def delete_idle_branding(self) -> None:
        self.global_branding.clear_all(keep_theme=False)
        self.wake_all_room_long_polls()

    def save_ytdlp_cookies(self, raw_text: str) -> tuple[int, int]:
        """Validate and atomically persist Netscape yt-dlp cookies with 0600 permissions."""
        normalized, cookie_count = validate_netscape_cookies(raw_text)
        encoded = normalized.encode("utf-8")
        self.store.ensure_dir()
        target = self.store.data_dir / "ytdlp-cookies.txt"
        fd, tmp_name = tempfile.mkstemp(dir=str(self.store.data_dir), prefix=".tmp-cookies-", suffix=".txt")
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
            os.replace(tmp_name, target)
            if os.name == "posix":
                os.chmod(target, 0o600)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        self.resolver.clear_cache()
        return len(encoded), cookie_count

    def delete_ytdlp_cookies(self) -> None:
        target = self.store.data_dir / "ytdlp-cookies.txt"
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        self.resolver.clear_cache()

    def increment_community_play_count(self, url: str) -> bool:
        """Increment playCount in-memory for a matching community entry without blocking the hot path."""
        clean = (url or "").strip()
        if not clean or not self.community_entries:
            return False
        target_key = canonical_dedupe_key(clean)
        matched = False
        for entry in self.community_entries:
            if canonical_dedupe_key(entry.url) == target_key:
                entry.playCount += 1
                matched = True
                break
        if matched:
            self._community_playcount_dirty = True
        return matched

    def flush_community_play_counts(self, *, force: bool = False) -> bool:
        """Atomically flush updated community playCounts to disk on debounce or shutdown."""
        if not self._community_playcount_dirty:
            return False
        now = time.monotonic()
        if not force and (now - self._last_playcount_flush_mono) < PLAYCOUNT_FLUSH_INTERVAL_SECONDS:
            return False
        try:
            self.store.save_community_entries(list(self.community_entries))
            self.store.has_config_changed()
            self._community_playcount_dirty = False
            self._last_playcount_flush_mono = now
            return True
        except OSError as exc:
            logger.warning("Failed to flush community play counts: %s", exc)
            return False

    def _resolver_cache_fingerprint(self) -> tuple[int, str]:
        cache = getattr(self.resolver, "_cache", None)
        if not cache:
            return (0, "")
        try:
            last_key = next(reversed(cache))
            return (len(cache), f"{last_key[0]}:{last_key[1]}:{last_key[2]}")
        except Exception:
            return (len(cache), "")

    def flush_runtime_snapshots(self, *, force: bool = False) -> tuple[int, int, int]:
        """Atomically persist active rooms, live HLS tokens, and positive resolver cache."""
        saved_rooms = 0
        saved_hls = 0
        saved_resolver = 0
        rooms_path = self.store.data_dir / "rooms-snapshot.json"
        hls_path = self.store.data_dir / "hls-tokens-snapshot.json"
        resolver_path = self.store.data_dir / "resolver-cache-snapshot.json"
        try:
            cur_fp = self.room_manager.state_fingerprint()
            if force or cur_fp != self._last_rooms_snap_fp:
                saved_rooms = self.room_manager.save_snapshot_atomic(rooms_path)
                self._last_rooms_snap_fp = cur_fp
        except Exception as exc:
            logger.warning("Failed to persist rooms snapshot: %s", exc)
        try:
            cur_hls_cnt = len(self.hls_proxy)
            if force or cur_hls_cnt != self._last_hls_snap_count:
                saved_hls = self.hls_proxy.save_snapshot_atomic(hls_path)
                self._last_hls_snap_count = cur_hls_cnt
        except Exception as exc:
            logger.warning("Failed to persist HLS token snapshot: %s", exc)
        try:
            if hasattr(self.resolver, "save_snapshot_atomic"):
                cur_res_fp = self._resolver_cache_fingerprint()
                if force or cur_res_fp != self._last_resolver_snap_fp:
                    saved_resolver = self.resolver.save_snapshot_atomic(resolver_path)
                    self._last_resolver_snap_fp = cur_res_fp
        except Exception as exc:
            logger.warning("Failed to persist resolver cache snapshot: %s", exc)
        return saved_rooms, saved_hls, saved_resolver

    async def shutdown(self) -> None:
        self._sse_shutdown = True
        if self._long_poll_shutdown_event is not None:
            self._long_poll_shutdown_event.set()
        self.v2_hub.shutdown()
        self.wake_all_room_long_polls()
        for subs in list(self._sse_room_subscribers.values()):
            for q in list(subs):
                try:
                    q.put_nowait(None)
                except asyncio.QueueFull:
                    pass
        bg_tasks = list(self._tasks)
        if self._validator_watchdog_task is not None:
            bg_tasks.append(self._validator_watchdog_task)
        if self._validator_task is not None:
            bg_tasks.append(self._validator_task)
        for task in bg_tasks:
            task.cancel()
        if bg_tasks:
            await asyncio.gather(*bg_tasks, return_exceptions=True)
        self._tasks.clear()
        self._validator_watchdog_task = None
        self._validator_task = None
        pending_prewarms = [
            *self._prewarm_tasks,
            *self._thumb_prewarm_tasks,
            *self._hls_prefetch_tasks,
            *self._hls_url_prewarm_tasks,
            *self._auto_skip_tasks.values(),
            *self._connect_autodj_tasks.values(),
        ]
        for prewarm_task in pending_prewarms:
            prewarm_task.cancel()
        if pending_prewarms:
            await asyncio.gather(*pending_prewarms, return_exceptions=True)
        self._prewarm_tasks.clear()
        self._thumb_prewarm_tasks.clear()
        self._thumb_prewarm_urls.clear()
        self._active_prewarm_keys.clear()
        self._prewarm_pc_events.clear()
        self._prewarm_room_targets.clear()
        self._hls_prefetch_tasks.clear()
        self._hls_prefetch_keys.clear()
        self._hls_url_prewarm_tasks.clear()
        self._hls_url_prewarm_keys.clear()
        self._auto_skip_tasks.clear()
        self._connect_autodj_tasks.clear()
        if hasattr(self.resolver, "shutdown"):
            await self.resolver.shutdown()
        self.flush_community_play_counts(force=True)
        self.flush_runtime_snapshots(force=True)
        self.analytics.flush(force=True)
        if hasattr(self.catalog_validator, "flush_to_disk_async"):
            await self.catalog_validator.flush_to_disk_async(force=False)
        else:
            self.catalog_validator.flush_to_disk(force=False)
        await self.live_audio_hub.shutdown()
        await self.webhook_dispatcher.shutdown()
        await self.program_mixer.shutdown()
        await self.transcode_manager.shutdown()
        if self._http_client is not None and not self._external_http_client:
            await self._http_client.aclose()
            self._http_client = None

    async def rebuild_catalog_with_community(self) -> None:
        sources = self.store.load_playlist_sources()
        if self.settings.communityEnabled:
            comm_pl = build_community_playlist_source(
                self.community_entries,
                self.settings.communityPlaylistTitle,
                self.settings.communityMaxEntries,
            )
            if comm_pl is not None:
                sources = [s for s in sources if s.id != "community"] + [comm_pl]
        if self.settings.publishRadioCatalog:
            radio_pl = build_radio_playlist_source(self.settings)
            if radio_pl is not None:
                sources = [s for s in sources if s.id != "web-radio"] + [radio_pl]
        await self.catalog_manager.rebuild(self.settings, sources)
        self.wake_all_room_long_polls()

    def sync_radio_validation_targets(self) -> None:
        """Sync curated, custom, and cached 40k+ web-radio stations into the source validator."""
        if not self.settings.enableRadioDirectory and not self.settings.publishRadioCatalog:
            self.catalog_validator.sync_source("web_radio", [])
            return
        targets: list[ValidationTarget] = []
        for st in self.radio_directory.get_all_for_validation(self.settings):
            key = compute_validation_key(st.url)
            if not key or not st.url:
                continue
            targets.append(
                ValidationTarget(
                    key=key,
                    url=st.url,
                    title=st.name or st.url,
                    list_id="web-radio",
                    media_type="audio",
                    source_kind="radio",
                )
            )
        self.catalog_validator.sync_source("web_radio", targets)

    async def _rebuild_server_lists_and_trim(self) -> None:
        await self.server_list_manager.rebuild(self.settings, self.server_list_sources)
        self.wake_all_room_long_polls()
        await asyncio.to_thread(_release_process_heap)

    async def _warm_refresh_radio_directory(self) -> None:
        try:
            count = await self.radio_directory.refresh_directory(self.settings)
            if count > 0:
                self.sync_radio_validation_targets()
                logger.info("Refreshed cached Web Radio directory (%d stations).", count)
            await asyncio.to_thread(_release_process_heap)
        except Exception as exc:
            logger.debug("Background Web Radio directory refresh skipped: %s", exc)

    async def reload_from_disk(self, *, use_disk_cache: bool = False) -> None:
        self.settings = self.store.load_settings()
        self.transcode_manager.configure_concurrency(self.settings.maxConcurrentTranscodes)
        self.program_mixer.configure_max_rooms(self.settings.maxProgramMixerRooms)
        self.room_manager.configure_abandoned_clear_minutes(self.settings.abandonedRoomClearMinutes)
        self.sync_room_auto_dj_defaults()
        self.catalog_validator.apply_settings(self.settings)
        loaded_community = self.store.load_community_entries()
        if self.settings.communityMaxEntries > 0:
            cap = min(self.settings.communityMaxEntries, self.community_hard_storage_cap)
        else:
            cap = self.community_hard_storage_cap
        self.community_entries = loaded_community[:cap]
        self.server_list_sources = self.store.load_server_list_sources()
        self.catalog_validator.set_list_titles(self._get_validator_list_titles())
        self.catalog_validator.set_list_metadata(self._get_validator_list_metadata())
        self.search_service.clear_cache()
        self.spotify_bridge.clear_cache()
        self._playlist_cache.clear()
        self.store.has_config_changed()
        await self.rebuild_catalog_with_community()
        if use_disk_cache:
            _radio_cnt, radio_fresh = self.radio_directory.load_disk_cache()
            if (not radio_fresh) and self.enable_background_tasks and self.settings.enableRadioDirectory:
                self._tasks.append(
                    asyncio.create_task(
                        self._warm_refresh_radio_directory(),
                        name="radio-directory-warm-refresh",
                    )
                )
        self.sync_radio_validation_targets()
        if use_disk_cache:
            refresh_ttl = max(300, self.settings.playlistRefreshMinutes * 60)
            loaded, is_fresh = await self.server_list_manager.load_disk_cache_async(
                self.settings,
                self.server_list_sources,
                max_age_s=refresh_ttl,
            )
            if loaded:
                if not is_fresh:
                    if self.enable_background_tasks:
                        self._tasks.append(
                            asyncio.create_task(
                                self._rebuild_server_lists_and_trim(),
                                name="server-lists-warm-refresh",
                            )
                        )
                    else:
                        await self._rebuild_server_lists_and_trim()
                return
        await self._rebuild_server_lists_and_trim()

    async def _config_watch_loop(self) -> None:
        def _poll_disk_state() -> tuple[str, bool]:
            self.updater.refresh_persisted_state()
            curr_ver = self.updater.detect_version_sync()
            cfg_changed = self.store.has_config_changed()
            return curr_ver, cfg_changed

        while True:
            await asyncio.sleep(5.0)
            try:
                curr_ver, cfg_changed = await asyncio.to_thread(_poll_disk_state)
                if curr_ver != self._last_ytdlp_version:
                    logger.info(
                        "Detected yt-dlp upgrade (%s -> %s); clearing stream cache.",
                        self._last_ytdlp_version,
                        curr_ver,
                    )
                    self._last_ytdlp_version = curr_ver
                    if hasattr(self.updater, "sync_site_to_ram_cache"):
                        try:
                            await asyncio.to_thread(self.updater.sync_site_to_ram_cache)
                        except Exception as sync_exc:
                            logger.warning("Failed to refresh yt-dlp RAM-disk mirror: %s", sync_exc)
                    self.resolver.clear_cache()

                if cfg_changed:
                    logger.info("Detected NS8 configuration update on disk; reloading catalog.")
                    self.resolver.clear_cache()
                    await self.reload_from_disk()
                self.check_pre_end_room_prewarm()
            except Exception as exc:
                logger.exception("Error reloading configuration: %s", exc)

    async def _playlist_refresh_loop(self) -> None:
        while True:
            interval_s = max(300, self.settings.playlistRefreshMinutes * 60)
            await asyncio.sleep(interval_s)
            try:
                self.server_list_sources = self.store.load_server_list_sources()
                await self.rebuild_catalog_with_community()
                await self._rebuild_server_lists_and_trim()
                if self.settings.enableRadioDirectory and self.radio_directory.is_stale():
                    await self._warm_refresh_radio_directory()
                else:
                    self.sync_radio_validation_targets()
                self.room_manager.cleanup_expired()
            except Exception as exc:
                logger.exception("Error refreshing playlists: %s", exc)

    async def _room_cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(60.0)
            try:
                expired = self.room_manager.cleanup_expired()
                if expired:
                    logger.info("Auto-cleared %d abandoned/inactive rooms.", len(expired))
                    for rid in expired:
                        await self.program_mixer.disable_room(rid)
                reaped_mixers = await self.program_mixer.reap_idle_rooms()
                for rid in reaped_mixers:
                    try:
                        self.room_manager.set_program_mixer_status(rid, enabled=False, url="")
                    except RoomNotFoundError:
                        pass
                await asyncio.to_thread(self.flush_community_play_counts, force=False)
                await asyncio.to_thread(self.flush_runtime_snapshots, force=False)
                await asyncio.to_thread(self.analytics.flush, force=False)
            except Exception as exc:
                logger.exception("Error cleaning up abandoned rooms: %s", exc)

    async def _ytdlp_update_loop(self) -> None:
        while True:
            interval_s = max(3600, self.settings.ytdlpUpdateIntervalHours * 3600)
            await asyncio.sleep(interval_s)
            if not self.settings.autoUpdateYtdlp:
                continue
            try:
                res = await self.updater.update_now()
                if res.ok and hasattr(self.updater, "sync_site_to_ram_cache"):
                    try:
                        await asyncio.to_thread(self.updater.sync_site_to_ram_cache)
                    except Exception as sync_exc:
                        logger.warning("Failed to refresh yt-dlp RAM-disk mirror after update: %s", sync_exc)
                if res.ok and res.current_version != res.previous_version:
                    self._last_ytdlp_version = res.current_version
                    self.resolver.clear_cache()
            except Exception as exc:
                logger.exception("Scheduled yt-dlp auto-update failed: %s", exc)

    async def _event_loop_lag_loop(self) -> None:
        interval = 2.0
        while True:
            t0 = time.monotonic()
            await asyncio.sleep(interval)
            lag_ms = max(0.0, (time.monotonic() - t0 - interval) * 1000.0)
            self.telemetry.record_loop_lag(lag_ms)

    def run_scheduler_tick(self, now_utc: datetime | None = None) -> dict[str, Any]:
        """Run one scheduler + Auto-DJ tick and immediately wake v2/v1 waiters & SSE on Auto-DJ starts."""
        self.sync_room_auto_dj_defaults()
        result = self.scheduler.tick_once(
            now_utc,
            settings=self.settings,
            room_manager=self.room_manager,
            on_scheduled_event=self.handle_scheduled_event,
            on_enqueued=lambda src_url, mt: self.schedule_cross_platform_prewarm(
                src_url,
                ("pc", "android"),
                media_type_hint=mt,
            ),
        )
        for entry in result.get("autoDjTriggered") or ():
            try:
                rid = int(entry["room"])
            except (KeyError, TypeError, ValueError):
                continue
            self.notify_room_event(rid, "state")
        return result

    def schedule_connect_auto_dj_kickoff(self, room_id: int) -> bool:
        """Schedule a short post-connect Auto-DJ kickoff when a fresh world joins an empty room.

        Waits `connect_auto_dj_delay_seconds` (default 5.5s) so Poll #1 baseline (rev 0) completes
        on both older and newer world builds before waking Poll #2 at 0ms via `notify_room_event`.
        """
        if not self.enable_background_tasks or self._sse_shutdown or not self.settings.enableWebRemoteRooms:
            return False
        rid = int(room_id)
        existing = self._connect_autodj_tasks.get(rid)
        if existing is not None and not existing.done():
            return False

        async def _run() -> None:
            try:
                delay = max(0.0, float(self.connect_auto_dj_delay_seconds))
                if delay > 0.0:
                    await asyncio.sleep(delay)
                if self._sse_shutdown or not self.settings.enableWebRemoteRooms:
                    return
                if not self.room_manager.is_room_connected(rid):
                    return
                self.sync_room_auto_dj_defaults()
                triggered = self.scheduler.trigger_room_auto_dj_if_idle(
                    rid,
                    settings=self.settings,
                    room_manager=self.room_manager,
                    respect_cooldown=True,
                )
                if triggered is not None:
                    self.schedule_cross_platform_prewarm(
                        str(triggered.get("sourceUrl") or ""),
                        ("pc", "android"),
                        media_type_hint=triggered.get("mediaType"),
                    )
                    self.notify_room_event(rid, "state")
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.debug("Post-connect Auto-DJ kickoff failed for room %s: %s", rid, exc)
            finally:
                if self._connect_autodj_tasks.get(rid) is task:
                    self._connect_autodj_tasks.pop(rid, None)

        try:
            task = asyncio.create_task(_run(), name=f"connect-autodj-{rid}")
        except RuntimeError:
            return False
        self._connect_autodj_tasks[rid] = task
        return True

    async def _scheduler_loop(self) -> None:
        while True:
            await asyncio.sleep(30.0)
            try:
                self.run_scheduler_tick()
            except Exception as exc:
                logger.exception("Error running event scheduler / Auto-DJ tick: %s", exc)


async def _empty_head_body() -> AsyncIterator[bytes]:
    if False:
        yield b""


def _head_response(
    status_code: int,
    *,
    media_type: str,
    headers: dict[str, str],
) -> Response:
    """Return a HEAD response without synthesizing Content-Length: 0 for unknown-length streams.

    Windows MediaFoundation / AVPro / ExoPlayer treat `Content-Length: 0` on HEAD as an empty
    0-byte file and fail with PlayerError on live radio, Jellyfin transcoded MP3, and HLS playlists.
    """
    has_content_length = any(k.lower() == "content-length" and str(v).strip() for k, v in headers.items())
    if has_content_length:
        return Response(status_code=status_code, media_type=media_type, headers=headers)
    return StreamingResponse(
        _empty_head_body(),
        status_code=status_code,
        media_type=media_type,
        headers=headers,
    )


def _extract_jellyfin_api_key_from_url(url: str) -> str:
    """Extract api_key query param when a URL targets Jellyfin media endpoints."""
    raw = (url or "").strip()
    if not raw or not any(marker in raw for marker in ("/Videos/", "/Audio/", "/Items/")):
        return ""
    parsed = urlparse(raw)
    if not parsed.query:
        return ""
    for k, v in parse_qsl(parsed.query, keep_blank_values=False):
        if k.lower() in ("api_key", "apikey") and v.strip():
            return v.strip()
    return ""


def _attach_same_origin_jellyfin_token(
    resolved: ResolvedStream,
    *,
    source_url: str,
    jellyfin_token: str,
) -> ResolvedStream:
    """Attach X-Emby-Token for outbound same-origin Jellyfin fetches without mutating cached entries."""
    token = (jellyfin_token or "").strip()
    if not token:
        return resolved
    if url_origin(resolved.stream_url) != url_origin(source_url):
        return resolved
    if any(k.lower() == "x-emby-token" for k in resolved.http_headers):
        return resolved
    return dc_replace(
        resolved,
        http_headers={**resolved.http_headers, "X-Emby-Token": token},
    )


def _build_upstream_proxy_headers(
    extra_headers: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build safe outbound stream proxy headers with a browser-standard default User-Agent."""
    req_headers: dict[str, str] = {"Accept-Encoding": "identity"}
    clean_extra = sanitize_hls_headers(extra_headers)
    req_headers.update(clean_extra)
    if not any(k.lower() == "user-agent" for k in req_headers):
        req_headers["User-Agent"] = DEFAULT_RELAY_USER_AGENT
    return req_headers


async def _fetch_upstream_with_redirects(
    client: httpx.AsyncClient,
    url: str,
    *,
    method: Literal["GET", "HEAD"],
    headers: dict[str, str],
    runtime: AppRuntime,
    platform: Platform,
    stream: bool,
    enforce_allowlist: bool = True,
    transient_retries: int = 0,
    retry_delay_s: float = 0.15,
) -> tuple[httpx.Response | None, str, Response | None]:
    """Fetch an upstream URL following up to MAX_PROXY_REDIRECTS hops with per-hop SSRF validation."""
    effective_headers = dict(headers)
    if not any(k.lower() == "user-agent" for k in effective_headers):
        effective_headers["User-Agent"] = DEFAULT_RELAY_USER_AGENT
    # Icecast/Shoutcast servers (e.g. SomaFM) advertise `Connection: keep-alive` on HEAD
    # and then immediately close the socket, poisoning httpx's pool for the next GET.
    if method == "HEAD" and not any(k.lower() == "connection" for k in effective_headers):
        effective_headers["Connection"] = "close"
    current_url = url
    initial_is_https = (url or "").strip().lower().startswith("https://")
    extra_transient_attempts = max(0, int(transient_retries)) if method == "GET" else 0
    for _hop in range(MAX_PROXY_REDIRECTS + 1):
        try:
            await validate_external_url_async(
                current_url,
                allowed_domains=(runtime.settings.allowedDomains or None) if enforce_allowlist else None,
                blocked_domains=runtime.settings.blockedDomains or None,
                dns_resolver=runtime.resolver._dns_resolver,
                resolve_dns=runtime.resolver._resolve_dns,
                # Clients connect to NS8 over HTTPS when proxied, so server-side proxy hops may
                # safely fetch configured http:// broadcast upstreams (e.g. ZDF Akamai HLS) on Quest/iOS,
                # while still blocking HTTPS -> HTTP downgrade redirects on mobile platforms.
                require_https=(
                    platform in ("android", "ios")
                    and (not runtime.settings.proxyMode or (_hop > 0 and initial_is_https))
                ),
            )
        except UnsafeUrlError as exc:
            return None, current_url, _error_response(400, "INVALID_URL", str(exc))

        upstream_resp: httpx.Response | None = None
        max_attempts = max(2, 1 + extra_transient_attempts)
        for attempt in range(max_attempts):
            attempt_headers = (
                effective_headers
                if attempt == 0
                else {**effective_headers, "Connection": "close"}
            )
            try:
                upstream_req = client.build_request(method, current_url, headers=attempt_headers)
                upstream_resp = await client.send(upstream_req, stream=stream)
                if (
                    extra_transient_attempts > 0
                    and attempt < extra_transient_attempts
                    and upstream_resp.status_code in (502, 503, 504)
                ):
                    await upstream_resp.aclose()
                    upstream_resp = None
                    if retry_delay_s > 0.0:
                        await asyncio.sleep(retry_delay_s)
                    continue
                break
            except (httpx.RemoteProtocolError, httpx.ReadError, httpx.WriteError):
                if attempt + 1 < max_attempts:
                    if attempt > 0 and retry_delay_s > 0.0:
                        await asyncio.sleep(retry_delay_s)
                    continue
                return None, current_url, _error_response(
                    502, "UPSTREAM_UNAVAILABLE", "Upstream media source is unreachable."
                )
            except (httpx.TimeoutException, httpx.ConnectError):
                if extra_transient_attempts > 0 and attempt < extra_transient_attempts:
                    if retry_delay_s > 0.0:
                        await asyncio.sleep(retry_delay_s)
                    continue
                return None, current_url, _error_response(
                    502, "UPSTREAM_UNAVAILABLE", "Upstream media source is unreachable."
                )
            except httpx.HTTPError:
                return None, current_url, _error_response(
                    502, "UPSTREAM_UNAVAILABLE", "Upstream media source is unreachable."
                )
        if upstream_resp is None:
            return None, current_url, _error_response(
                502, "UPSTREAM_UNAVAILABLE", "Upstream media source is unreachable."
            )

        if upstream_resp.status_code in (301, 302, 303, 307, 308):
            location = upstream_resp.headers.get("location")
            await upstream_resp.aclose()
            if not location:
                return None, current_url, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream redirect missing Location header.")
            next_url = urljoin(current_url, location)
            effective_headers = strip_cross_origin_auth_headers(effective_headers, current_url, next_url)
            current_url = next_url
            continue
        return upstream_resp, current_url, None

    return None, current_url, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream exceeded maximum redirect hops.")


_VRCHAT_TRUSTED_HLS_DOMAINS: tuple[str, ...] = (
    "ttvnw.net",
    "twitch.tv",
    "googlevideo.com",
    "youtube.com",
    "vimeo.com",
    "vimeocdn.com",
)


def _is_vrchat_trusted_hls_host(url: str) -> bool:
    """Return True when url's host is on VRChat's globally-trusted video CDN list."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        return False
    return any(host == domain or host.endswith(f".{domain}") for domain in _VRCHAT_TRUSTED_HLS_DOMAINS)


def _respond_hls_stream(
    runtime: AppRuntime,
    request: Request,
    resolved: ResolvedStream,
    *,
    platform: Platform,
    mode: Literal["auto", "redirect", "proxy"],
    transcode_tag: str = "",
    catalog_url: str = "",
    source_url: str = "",
    audio_only: bool = False,
) -> Response:
    """Route HLS streams: direct 302 for non-IP-bound VRChat-trusted hosts (e.g. Twitch), token proxy otherwise when proxyMode is enabled."""
    out_headers: dict[str, str] = {
        "Cache-Control": "no-store",
        "X-VRVideo-Media-Type": resolved.media_type,
    }
    if transcode_tag:
        out_headers["X-VRVideo-Transcode"] = transcode_tag

    is_cleartext_http = resolved.stream_url.lower().startswith("http://")
    if mode == "redirect":
        if platform in ("android", "ios") and is_cleartext_http:
            return _error_response(400, "INVALID_URL", "Direct media URL must use HTTPS on Android/Quest and iOS.")
        return RedirectResponse(url=resolved.stream_url, status_code=302, headers=out_headers)

    should_proxy = runtime.settings.proxyMode and (
        mode == "proxy"
        or is_cleartext_http
        or is_ip_bound_stream_url(resolved.stream_url)
        or not _is_vrchat_trusted_hls_host(resolved.stream_url)
    )
    if should_proxy:
        try:
            entry = runtime.hls_proxy.register(
                resolved.stream_url,
                kind="playlist",
                ext="m3u8",
                headers=resolved.http_headers,
                platform=platform,
                catalog_url=catalog_url,
                source_url=source_url or catalog_url or resolved.stream_url,
                audio_only=bool(audio_only),
                is_root_playlist=True,
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))
        hls_proxy_url = f"{_get_public_base_url(request)}/api/v1/hls/{entry.token}.m3u8"
        return RedirectResponse(url=hls_proxy_url, status_code=302, headers=out_headers)

    if platform in ("android", "ios") and is_cleartext_http:
        return _error_response(400, "INVALID_URL", "Direct media URL must use HTTPS on Android/Quest and iOS.")
    return RedirectResponse(url=resolved.stream_url, status_code=302, headers=out_headers)


async def _try_self_heal_hls_playlist_entry(
    runtime: AppRuntime,
    entry: HlsProxyEntry,
) -> tuple[bool, dict[str, str]]:
    """Evict stale IP-bound/expired HLS URL from resolver cache, re-resolve fresh, and update token in-place."""
    if entry.kind != "playlist" or not entry.source_url:
        return False, {}
    lock_key = (entry.source_url, entry.platform, bool(entry.audio_only))
    lock = runtime._hls_heal_locks.get(lock_key)
    if lock is None:
        if len(runtime._hls_heal_locks) >= 256:
            stale_keys = [k for k, lk in runtime._hls_heal_locks.items() if not lk.locked()]
            for k in stale_keys[:128]:
                runtime._hls_heal_locks.pop(k, None)
        lock = asyncio.Lock()
        runtime._hls_heal_locks[lock_key] = lock

    stale_url = entry.url
    async with lock:
        current_entry = runtime.hls_proxy.get(entry.token)
        if current_entry is None:
            return False, {}
        if current_entry.url != stale_url:
            return True, _build_upstream_proxy_headers(current_entry.headers)

        runtime.resolver.evict_cache(entry.source_url, entry.platform, audio_only=entry.audio_only)
        try:
            fresh = await runtime.resolver.resolve_stream(
                entry.source_url,
                entry.platform,
                runtime.settings,
                audio_only=entry.audio_only,
            )
        except Exception as exc:
            logger.warning(
                "HLS self-heal re-resolve failed for %s (%s): %s",
                entry.source_url,
                entry.platform,
                exc,
            )
            return False, {}

        target_url = (fresh.stream_url or "").strip()
        target_headers = dict(fresh.http_headers or {})
        if not target_url:
            return False, {}

        # Child variant playlists need the matching variant URL inside a fresh master playlist
        if not entry.is_root_playlist and runtime._http_client is not None:
            master_headers = _build_upstream_proxy_headers(target_headers)
            m_resp, m_final_url, m_err = await _fetch_upstream_with_redirects(
                runtime._http_client,
                target_url,
                method="GET",
                headers=master_headers,
                runtime=runtime,
                platform=entry.platform,
                stream=True,
                enforce_allowlist=False,
            )
            if m_err is None and m_resp is not None:
                try:
                    if m_resp.status_code == 200:
                        m_chunks: list[bytes] = []
                        m_total = 0
                        async for ch in m_resp.aiter_bytes(chunk_size=32768):
                            m_total += len(ch)
                            if m_total > MAX_HLS_MANIFEST_BYTES:
                                break
                            m_chunks.append(ch)
                        master_text = b"".join(m_chunks).decode("utf-8", errors="replace")
                        matched_variant = select_matching_hls_variant_url(
                            master_text,
                            m_final_url,
                            variant_hint=entry.variant_hint,
                            audio_only=entry.audio_only,
                        )
                        if matched_variant:
                            target_headers = strip_cross_origin_auth_headers(
                                target_headers,
                                m_final_url,
                                matched_variant,
                            )
                            target_url = matched_variant
                except (httpx.HTTPError, OSError, UnsafeUrlError):
                    pass
                finally:
                    try:
                        await m_resp.aclose()
                    except (httpx.HTTPError, OSError):
                        pass

        try:
            updated = runtime.hls_proxy.update_entry_target(
                entry.token,
                target_url,
                headers=target_headers,
            )
        except UnsafeUrlError:
            return False, {}
        if updated is None:
            return False, {}
        runtime.hls_ram_cache.invalidate_token(entry.token)
        runtime._hls_self_heal_count += 1
        logger.info(
            "Self-healed stale HLS playlist token %s (%s, root=%s) via fresh re-resolve.",
            entry.token,
            entry.platform,
            entry.is_root_playlist,
        )
        return True, _build_upstream_proxy_headers(updated.headers)


def _elapsed_ms(started_at: float) -> float:
    return max(0.1, (time.monotonic() - started_at) * 1000.0)


def _matches_resume_content_range(
    raw_cr: str,
    resume_start: int,
    range_end: int | None,
) -> bool:
    cr = (raw_cr or "").strip()
    if not cr:
        return False
    m = _CONTENT_RANGE_SPAN_RE.match(cr)
    if not m:
        return cr.lower().startswith(f"bytes {resume_start}-")
    if int(m.group(1)) != resume_start:
        return False
    if range_end is not None and int(m.group(2)) != range_end:
        return False
    return True


def _resolve_jellyfin_token_for_thumbnail(
    source_url: str,
    thumb_url: str,
    server_list_sources: list[ServerListSourceConfig],
) -> str:
    """Return Jellyfin X-Emby-Token only when `thumb_url` shares origin with a Jellyfin item/source."""
    thumb_origin = url_origin(thumb_url)
    if not thumb_origin:
        return ""
    tok = _extract_jellyfin_api_key_from_url(thumb_url)
    if tok:
        return tok
    src_tok = _extract_jellyfin_api_key_from_url(source_url)
    if src_tok and url_origin(source_url) == thumb_origin:
        return src_tok
    for src in server_list_sources:
        if src.kind != "jellyfin" or not src.baseUrl or not src.apiKey:
            continue
        if url_origin(src.baseUrl.strip()) == thumb_origin:
            return src.apiKey.strip()
    return ""


def _cancel_auto_skip_task(runtime: AppRuntime, room_id: int, seq: int) -> None:
    task = runtime._auto_skip_tasks.pop((room_id, seq), None)
    if task is not None and not task.done():
        task.cancel()


def _maybe_schedule_auto_skip(
    runtime: AppRuntime,
    room_id: int,
    dyn_slot: int,
    reason_code: str,
    *,
    fallback_msg: str = "",
) -> bool:
    """Schedule a deduplicated grace-period auto-skip when the active Stage item fails."""
    try:
        if not runtime.room_manager.is_auto_skip_enabled(room_id):
            return False
        ordered = runtime.room_manager.get_ordered_items(room_id)
    except RoomNotFoundError:
        return False
    if len(ordered) <= 1:
        return False
    active = runtime.room_manager.get_active_item(room_id)
    if active is None or active.dyn_slot != dyn_slot or active.playback_status != "error":
        return False

    target_seq = active.seq
    task_key = (room_id, target_seq)
    existing = runtime._auto_skip_tasks.get(task_key)
    if existing is not None and not existing.done():
        return False

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return False

    async def _run_auto_skip() -> None:
        try:
            grace = max(0.0, float(runtime.auto_skip_grace_seconds))
            if grace > 0.0:
                await asyncio.sleep(grace)
            if not runtime.room_manager.is_auto_skip_enabled(room_id):
                return
            ordered_now = runtime.room_manager.get_ordered_items(room_id)
            if len(ordered_now) <= 1:
                return
            active_now = runtime.room_manager.get_active_item(room_id)
            if active_now is None or active_now.seq != target_seq or active_now.playback_status != "error":
                return
            removed = runtime.room_manager.system_remove_item(room_id, target_seq)
            if removed is None:
                return
            reason_text = sanitize_text(removed.error_message or fallback_msg or reason_code, 120)
            notice = f"{removed.title}: {reason_text}" if reason_text else removed.title
            runtime.room_manager.set_auto_skip_notice(room_id, notice)
            runtime.prewarm_room_next_slot(room_id)
            runtime.maybe_notify_now_playing(room_id)
            runtime.notify_room_event(room_id, "state")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("Auto-skip task skipped for room %s seq %s: %s", room_id, target_seq, exc)
        finally:
            if runtime._auto_skip_tasks.get(task_key) is asyncio.current_task():
                runtime._auto_skip_tasks.pop(task_key, None)

    task = loop.create_task(_run_auto_skip(), name=f"auto-skip-r{room_id}-s{target_seq}")
    runtime._auto_skip_tasks[task_key] = task
    return True


def _mark_room_item_ready(
    runtime: AppRuntime,
    room_context: tuple[int, int] | None,
    *,
    resolved: ResolvedStream | None = None,
) -> None:
    if room_context is None:
        return
    room_id, dyn_slot = room_context
    try:
        target_now = runtime.room_manager.get_dynamic_slot(dyn_slot)
        if target_now is not None and target_now.room == room_id:
            _cancel_auto_skip_task(runtime, room_id, target_now.seq)
    except RoomSlotNotFoundError:
        pass
    enriched = False
    if resolved is not None:
        raw_chapters = getattr(resolved, "chapters", None) or []
        chapters: list[dict[str, Any]] = []
        for ch in raw_chapters[:24]:
            if isinstance(ch, dict):
                chapters.append({"t": ch.get("t", 0.0), "title": ch.get("title", "")})
            else:
                chapters.append({"t": getattr(ch, "t", 0.0), "title": getattr(ch, "title", "")})
        enriched = runtime.room_manager.enrich_item_metadata(
            room_id,
            dyn_slot=dyn_slot,
            title=getattr(resolved, "title", "") or "",
            thumbnail_url=getattr(resolved, "thumbnail_url", "") or "",
            has_subtitles=bool(getattr(resolved, "has_subtitles", False)),
            chapters=chapters,
            duration=float(getattr(resolved, "duration", 0.0) or 0.0),
        )
    status_changed = runtime.room_manager.set_item_playback_status(
        room_id,
        dyn_slot=dyn_slot,
        status="ready",
    )
    if resolved is not None and getattr(resolved, "thumbnail_url", ""):
        runtime._prewarm_thumbnail_bg(str(resolved.thumbnail_url))
    if resolved is not None and is_hls_resolved(resolved):
        runtime.schedule_hls_url_prewarm(
            resolved.stream_url,
            headers=getattr(resolved, "http_headers", None) or {},
            platform="pc",
            catalog_url="",
        )
    if enriched or status_changed:
        runtime.maybe_notify_now_playing(room_id)
        runtime.notify_room_event(room_id, "state")


def _mark_room_item_error(
    runtime: AppRuntime,
    room_context: tuple[int, int] | None,
    *,
    error_text: str = "",
    status_code: int = 0,
    upstream_status: int = 0,
) -> None:
    if room_context is None:
        return
    room_id, dyn_slot = room_context
    reason_code, fallback_msg = classify_user_media_error(
        error_text=error_text,
        status_code=status_code,
        upstream_status=upstream_status,
    )
    if runtime.room_manager.set_item_playback_status(
        room_id,
        dyn_slot=dyn_slot,
        status="error",
        error_code=reason_code,
        error_message=fallback_msg,
    ):
        runtime.notify_room_event(room_id, "state")
    _maybe_schedule_auto_skip(runtime, room_id, dyn_slot, reason_code, fallback_msg=fallback_msg)


async def _maybe_live_restream_response(
    runtime: AppRuntime,
    request: Request,
    *,
    stream_url: str,
    content_type: str = "",
    media_type: MediaType = "live",
    platform: Platform = "pc",
) -> Response | None:
    """Route RTSP/RTMP/SRT/UDP/RTP/MMS, MPEG-TS, FLV, and MPEG-DASH streams through ffmpeg HLS restreamer when required."""
    t0 = time.monotonic()
    ct_clean = (content_type or "").split(";", 1)[0].strip().lower()
    is_live_proto = is_live_protocol_url(stream_url)
    is_ts_source = is_mpegts_url(stream_url) or ct_clean == "video/mp2t"
    is_flv_live = ct_clean == "video/x-flv"
    is_dash_source = is_dash_url(stream_url) or ct_clean == "application/dash+xml"
    if not (is_live_proto or is_ts_source or is_flv_live or is_dash_source):
        return None

    if not runtime.settings.enableLiveRestream:
        return _error_response(
            400,
            "INVALID_URL",
            "Live restreaming (RTSP/RTMP/SRT/MPEG-TS/DASH) is disabled on this server.",
        )

    target_h = (
        runtime.settings.maxVideoHeightMobile
        if platform in ("android", "ios")
        else min(1080, runtime.settings.maxVideoHeightPc)
    )
    try:
        job = await runtime.transcode_manager.ensure_live_restream_job(
            stream_url,
            target_height=target_h,
            is_ts_source=is_ts_source,
            is_dash_source=is_dash_source,
            settings=runtime.settings,
        )
    except TranscodeBusyError as exc:
        runtime.telemetry.record_error(
            source="transcode",
            status_code=503,
            upstream_status=0,
            message=str(exc) or "Transcode capacity reached.",
            url_or_host=stream_url,
            route=request.url.path,
            method=request.method,
            platform=platform,
            error_type=type(exc).__name__,
            detail=f"Live restream busy: {exc}",
            duration_ms=_elapsed_ms(t0),
        )
        return _error_response(503, "RATE_LIMITED", str(exc))
    except TranscodeError as exc:
        code: ErrorCode = "INVALID_URL" if exc.status_code == 400 else "UPSTREAM_UNAVAILABLE"
        redacted_tc = redact_secrets(str(exc), runtime.settings) or "Live restream failed."
        runtime.telemetry.record_error(
            source="transcode",
            status_code=exc.status_code,
            upstream_status=0,
            message=redacted_tc,
            url_or_host=stream_url,
            route=request.url.path,
            method=request.method,
            platform=platform,
            error_type=type(exc).__name__,
            detail=redacted_tc,
            duration_ms=_elapsed_ms(t0),
        )
        return _error_response(exc.status_code, code, str(exc))

    runtime.register_live_restream_job_key(job.job_key)
    runtime.analytics.record_transcode(vocal_reduce=False)
    live_hls_url = f"{_get_public_base_url(request)}/api/v1/transcode/{job.job_key}/index.m3u8"
    resp_media_type: MediaType = (
        "live" if job.is_live else ("audio" if media_type == "audio" else "video")
    )
    return RedirectResponse(
        url=live_hls_url,
        status_code=302,
        headers={
            "Cache-Control": "no-store",
            "X-VRVideo-Media-Type": resp_media_type,
            "X-VRVideo-Transcode": "live-hls",
        },
    )


async def _iter_resumable_vod_body(
    initial_resp: httpx.Response,
    *,
    client: httpx.AsyncClient,
    runtime: AppRuntime,
    resolved: ResolvedStream,
    request: Request,
    platform: Platform,
    req_headers: dict[str, str],
    expected_content_length: int,
    start_offset: int,
    range_end: int | None,
    supports_ranges: bool,
    started_at: float,
    room_context: tuple[int, int] | None = None,
    stream_label: str = "Upstream media stream",
) -> AsyncIterator[bytes]:
    """Stream a proxied media body with up to MAX_MIDSTREAM_VOD_RESUMES forward-progress Range resumes."""
    current_resp: httpx.Response | None = initial_resp
    bytes_sent = 0
    resume_attempts = 0
    last_resume_http_status = 0
    try:
        while current_resp is not None:
            bytes_since_last_resume = 0
            try:
                async for chunk in current_resp.aiter_bytes():
                    if chunk:
                        chunk_len = len(chunk)
                        bytes_sent += chunk_len
                        bytes_since_last_resume += chunk_len
                        yield chunk
                break
            except (httpx.HTTPError, OSError) as exc:
                try:
                    await current_resp.aclose()
                except (httpx.HTTPError, OSError):
                    pass
                current_resp = None

                can_resume = (
                    (not resolved.is_live)
                    and supports_ranges
                    and bytes_since_last_resume > 0
                    and resume_attempts < MAX_MIDSTREAM_VOD_RESUMES
                    and (expected_content_length == 0 or bytes_sent < expected_content_length)
                )
                resume_start = start_offset + bytes_sent
                if can_resume and range_end is not None and resume_start > range_end:
                    can_resume = False

                if can_resume:
                    backoff_idx = min(resume_attempts, len(MIDSTREAM_VOD_RESUME_BACKOFFS) - 1)
                    backoff_s = MIDSTREAM_VOD_RESUME_BACKOFFS[backoff_idx]
                    resume_attempts += 1
                    if backoff_s > 0:
                        await asyncio.sleep(backoff_s)

                    resume_range = (
                        f"bytes={resume_start}-{range_end}"
                        if range_end is not None
                        else f"bytes={resume_start}-"
                    )
                    resume_headers = {
                        k: v
                        for k, v in req_headers.items()
                        if k.lower() not in ("range", "connection")
                    }
                    resume_headers["Range"] = resume_range
                    resume_headers["Connection"] = "close"
                    next_resp, _next_url, err_r = await _fetch_upstream_with_redirects(
                        client,
                        resolved.stream_url,
                        method="GET",
                        headers=resume_headers,
                        runtime=runtime,
                        platform=platform,
                        stream=True,
                        enforce_allowlist=True,
                    )
                    next_cr = (
                        (next_resp.headers.get("content-range") or "").strip()
                        if next_resp is not None
                        else ""
                    )
                    if (
                        err_r is None
                        and next_resp is not None
                        and next_resp.status_code == 206
                        and _matches_resume_content_range(next_cr, resume_start, range_end)
                    ):
                        last_resume_http_status = 0
                        logger.info(
                            "Resumed mid-stream VOD drop #%d/%d (%s) at byte %d/%d (%s)",
                            resume_attempts,
                            MAX_MIDSTREAM_VOD_RESUMES,
                            type(exc).__name__,
                            resume_start,
                            expected_content_length,
                            resume_range,
                        )
                        current_resp = next_resp
                        continue
                    if next_resp is not None:
                        if next_resp.status_code != 206:
                            last_resume_http_status = int(next_resp.status_code)
                        try:
                            await next_resp.aclose()
                        except (httpx.HTTPError, OSError):
                            pass

                request.scope["_vrvideo_stream_aborted"] = True
                if last_resume_http_status > 0:
                    resume_suffix = f", resume HTTP {last_resume_http_status}"
                elif resume_attempts > 0:
                    resume_suffix = f", after {resume_attempts} resume attempt(s)"
                else:
                    resume_suffix = ""
                logger.warning(
                    "%s closed/timed out mid-transfer (%s) after %d/%d bytes%s: %s",
                    stream_label,
                    type(exc).__name__,
                    bytes_sent,
                    expected_content_length,
                    resume_suffix,
                    exc,
                )
                detail_msg = (
                    f"{exc} (received {bytes_sent} / {expected_content_length} bytes"
                    f"{resume_suffix})"
                )
                runtime.telemetry.record_error(
                    source="stream-proxy",
                    status_code=502,
                    upstream_status=last_resume_http_status,
                    message=f"Mid-stream {type(exc).__name__}",
                    url_or_host=resolved.stream_url,
                    route=request.url.path,
                    method=request.method,
                    platform=platform,
                    error_type=type(exc).__name__,
                    detail=detail_msg,
                    duration_ms=_elapsed_ms(started_at),
                )
                _mark_room_item_error(
                    runtime,
                    room_context,
                    error_text=f"Mid-stream {type(exc).__name__}: {detail_msg}",
                    status_code=502,
                    upstream_status=last_resume_http_status,
                )
                return
    finally:
        if current_resp is not None:
            try:
                await current_resp.aclose()
            except (httpx.HTTPError, OSError):
                pass


async def _proxy_stream_response(
    runtime: AppRuntime,
    resolved: ResolvedStream,
    request: Request,
    *,
    platform: Platform,
    head_only: bool = False,
    raise_on_stale: bool = False,
    catalog_url: str = "",
    room_context: tuple[int, int] | None = None,
) -> Response:
    t0 = time.monotonic()
    client = runtime._http_client
    if client is None:
        return _error_response(502, "UPSTREAM_UNAVAILABLE", "Proxy HTTP client unavailable.")

    req_headers = _build_upstream_proxy_headers(resolved.http_headers)
    range_header = request.headers.get("range")
    if range_header and not head_only:
        req_headers["Range"] = range_header

    auth_fp = auth_headers_fingerprint(req_headers)

    # 1. Shared Live-Audio Fan-Out Hub: collapse N concurrent VRChat listeners (SomaFM/Icecast/Shoutcast)
    # onto ONE upstream TCP/TLS stream with an instant-start ringbuffer.
    if not head_only and resolved.is_live and resolved.media_type == "audio" and not range_header:
        fanout_key = (resolved.stream_url, auth_fp)
        if runtime.live_audio_hub.has_capacity(fanout_key):
            initial_open = [True]

            async def _open_live_upstream() -> tuple[httpx.Response, str]:
                is_first = initial_open[0]
                initial_open[0] = False
                active_client = runtime._http_client
                if active_client is None:
                    raise LiveFanoutOpenError(
                        _error_response(502, "UPSTREAM_UNAVAILABLE", "Proxy HTTP client unavailable.")
                    )
                up_resp, _furl, up_err = await _fetch_upstream_with_redirects(
                    active_client,
                    resolved.stream_url,
                    method="GET",
                    headers=req_headers,
                    runtime=runtime,
                    platform=platform,
                    stream=True,
                    enforce_allowlist=True,
                )
                if up_err is not None:
                    if is_first and raise_on_stale and up_err.status_code in (502, 504):
                        raise _UpstreamStaleError(up_err.status_code)
                    if catalog_url and up_err.status_code >= 500:
                        runtime.catalog_validator.record_live_outcome(
                            catalog_url,
                            ok=False,
                            reason="UPSTREAM_UNAVAILABLE",
                        )
                    runtime.telemetry.record_error(
                        source="live-audio-fanout",
                        status_code=up_err.status_code,
                        upstream_status=0,
                        message="Live audio upstream unavailable.",
                        url_or_host=resolved.stream_url,
                        route=request.url.path,
                        method=request.method,
                        platform=platform,
                        error_type="UpstreamUnavailable",
                        detail=f"Live audio upstream request failed with HTTP {up_err.status_code}.",
                        duration_ms=_elapsed_ms(t0),
                    )
                    if up_err.status_code >= 500:
                        _mark_room_item_error(
                            runtime,
                            room_context,
                            error_text="Live audio upstream unreachable.",
                            status_code=up_err.status_code,
                        )
                    raise LiveFanoutOpenError(up_err)
                assert up_resp is not None
                if up_resp.status_code not in (200, 206):
                    st = up_resp.status_code
                    await up_resp.aclose()
                    if is_first and raise_on_stale and st in (403, 404, 410):
                        raise _UpstreamStaleError(st)
                    if catalog_url and st in (404, 410, 500, 502, 503, 504):
                        runtime.catalog_validator.record_live_outcome(
                            catalog_url,
                            ok=False,
                            reason=f"HTTP {st}",
                        )
                    runtime.telemetry.record_error(
                        source="live-audio-fanout",
                        status_code=502,
                        upstream_status=st,
                        message=f"Live audio upstream returned HTTP {st}.",
                        url_or_host=resolved.stream_url,
                        route=request.url.path,
                        method=request.method,
                        platform=platform,
                        error_type="UpstreamHttpError",
                        detail=f"Live audio upstream returned HTTP {st}.",
                        duration_ms=_elapsed_ms(t0),
                    )
                    if st in _ROOM_ERROR_UPSTREAM_STATUSES:
                        _mark_room_item_error(
                            runtime,
                            room_context,
                            error_text=f"Upstream returned HTTP {st}.",
                            status_code=502,
                            upstream_status=st,
                        )
                    raise LiveFanoutOpenError(
                        _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream returned HTTP {st}.")
                    )
                if catalog_url:
                    runtime.catalog_validator.record_live_outcome(catalog_url, ok=True)
                ct = _sanitize_proxy_content_type(up_resp.headers.get("content-type"), resolved.content_type)
                return up_resp, ct

            try:
                safe_ct, live_iter = await runtime.live_audio_hub.subscribe(fanout_key, _open_live_upstream)
                _mark_room_item_ready(runtime, room_context, resolved=resolved)
                return StreamingResponse(
                    live_iter,
                    status_code=200,
                    media_type=safe_ct,
                    headers={
                        "Cache-Control": "no-store",
                        "X-VRVideo-Media-Type": resolved.media_type,
                        "X-Content-Type-Options": "nosniff",
                        "Content-Security-Policy": "default-src 'none'; sandbox",
                        "X-VRVideo-Fanout": "1",
                    },
                )
            except LiveFanoutOpenError as exc:
                return exc.response

    # 2. Shared VOD Byte-Range Block Cache + Singleflight: collapses simultaneous MP4/Jellyfin moov &
    # startup Range requests across 40+ clients onto ONE upstream read served from RAM.
    if (
        not head_only
        and not resolved.is_live
        and range_header
        and runtime.vod_range_cache.is_cacheable_range_request(range_header)
    ):
        vod_key = (resolved.stream_url, range_header.strip(), auth_fp)

        async def _fetch_vod_range() -> tuple[CachedVodChunk | None, Response | None]:
            active_client = runtime._http_client or client
            up_resp, _furl, up_err = await _fetch_upstream_with_redirects(
                active_client,
                resolved.stream_url,
                method="GET",
                headers=req_headers,
                runtime=runtime,
                platform=platform,
                stream=True,
                enforce_allowlist=True,
            )
            if up_err is not None:
                if raise_on_stale and up_err.status_code in (502, 504):
                    raise _UpstreamStaleError(up_err.status_code)
                if catalog_url and up_err.status_code >= 500:
                    runtime.catalog_validator.record_live_outcome(
                        catalog_url,
                        ok=False,
                        reason="UPSTREAM_UNAVAILABLE",
                    )
                runtime.telemetry.record_error(
                    source="vod-range-proxy",
                    status_code=up_err.status_code,
                    upstream_status=0,
                    message="VOD range upstream unavailable.",
                    url_or_host=resolved.stream_url,
                    route=request.url.path,
                    method=request.method,
                    platform=platform,
                    error_type="UpstreamUnavailable",
                    detail=f"VOD range upstream request failed with HTTP {up_err.status_code} (Range: {range_header}).",
                    duration_ms=_elapsed_ms(t0),
                )
                if up_err.status_code >= 500:
                    _mark_room_item_error(
                        runtime,
                        room_context,
                        error_text="VOD range upstream unreachable.",
                        status_code=up_err.status_code,
                    )
                return None, up_err
            assert up_resp is not None
            if up_resp.status_code not in (200, 206):
                st = up_resp.status_code
                await up_resp.aclose()
                if raise_on_stale and st in (403, 404, 410):
                    raise _UpstreamStaleError(st)
                if catalog_url and st in (404, 410, 500, 502, 503, 504):
                    runtime.catalog_validator.record_live_outcome(
                        catalog_url,
                        ok=False,
                        reason=f"HTTP {st}",
                    )
                runtime.telemetry.record_error(
                    source="vod-range-proxy",
                    status_code=502,
                    upstream_status=st,
                    message=f"VOD range upstream returned HTTP {st}.",
                    url_or_host=resolved.stream_url,
                    route=request.url.path,
                    method=request.method,
                    platform=platform,
                    error_type="UpstreamHttpError",
                    detail=f"VOD range upstream returned HTTP {st} (Range: {range_header}).",
                    duration_ms=_elapsed_ms(t0),
                )
                if st in _ROOM_ERROR_UPSTREAM_STATUSES:
                    _mark_room_item_error(
                        runtime,
                        room_context,
                        error_text=f"Upstream returned HTTP {st}.",
                        status_code=502,
                        upstream_status=st,
                    )
                return None, _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream returned HTTP {st}.")

            if catalog_url:
                runtime.catalog_validator.record_live_outcome(catalog_url, ok=True)

            safe_ct_vod = _sanitize_proxy_content_type(up_resp.headers.get("content-type"), resolved.content_type)
            has_enc = bool(up_resp.headers.get("content-encoding"))
            cl_str = (up_resp.headers.get("content-length") or "").strip()
            declared_len = int(cl_str) if cl_str.isdigit() else 0
            cap = (
                runtime.vod_range_cache.max_entry_bytes
                if up_resp.status_code == 206
                else runtime.vod_range_cache.max_full_entry_bytes
            )
            if has_enc or (declared_len > cap) or (up_resp.status_code == 200 and declared_len == 0):
                # Too large or unknown length -> stream directly without RAM buffering
                passthrough_headers: dict[str, str] = {
                    "Cache-Control": "no-store",
                    "X-VRVideo-Media-Type": resolved.media_type,
                    "X-Content-Type-Options": "nosniff",
                    "Content-Security-Policy": "default-src 'none'; sandbox",
                }
                for h in ("content-range", "accept-ranges"):
                    val = up_resp.headers.get(h)
                    if val:
                        passthrough_headers[h.title()] = val
                if not has_enc and declared_len > 0:
                    passthrough_headers["Content-Length"] = str(declared_len)

                pt_expected_len = declared_len if (not has_enc and declared_len > 0) else 0
                pt_start_offset = 0
                pt_range_end: int | None = None
                pt_cr_raw = (up_resp.headers.get("content-range") or "").strip()
                if pt_cr_raw:
                    m_pt_span = _CONTENT_RANGE_SPAN_RE.match(pt_cr_raw)
                    if m_pt_span:
                        pt_start_offset = int(m_pt_span.group(1))
                        pt_range_end = int(m_pt_span.group(2))
                pt_supports_ranges = (not has_enc) and (
                    (up_resp.status_code == 206)
                    or ("bytes" in (up_resp.headers.get("accept-ranges") or "").lower())
                )

                _mark_room_item_ready(runtime, room_context, resolved=resolved)
                return None, StreamingResponse(
                    _iter_resumable_vod_body(
                        up_resp,
                        client=client,
                        runtime=runtime,
                        resolved=resolved,
                        request=request,
                        platform=platform,
                        req_headers=req_headers,
                        expected_content_length=pt_expected_len,
                        start_offset=pt_start_offset,
                        range_end=pt_range_end,
                        supports_ranges=pt_supports_ranges,
                        started_at=t0,
                        room_context=room_context,
                        stream_label="Upstream VOD passthrough",
                    ),
                    status_code=up_resp.status_code,
                    media_type=safe_ct_vod,
                    headers=passthrough_headers,
                )

            buf: list[bytes] = []
            total = 0
            overflow = False
            try:
                async for ch in up_resp.aiter_bytes(chunk_size=65536):
                    total += len(ch)
                    if total > cap:
                        overflow = True
                        break
                    buf.append(ch)
            except (httpx.HTTPError, OSError) as exc:
                logger.warning(
                    "Upstream VOD range read failed (%s): %s",
                    type(exc).__name__,
                    exc,
                )
                detail_vod_read = (
                    f"{exc} (received {total} / {declared_len} bytes, Range: {range_header})"
                )
                runtime.telemetry.record_error(
                    source="stream-proxy",
                    status_code=502,
                    upstream_status=0,
                    message=f"Mid-stream {type(exc).__name__}",
                    url_or_host=resolved.stream_url,
                    route=request.url.path,
                    method=request.method,
                    platform=platform,
                    error_type=type(exc).__name__,
                    detail=detail_vod_read,
                    duration_ms=_elapsed_ms(t0),
                )
                _mark_room_item_error(
                    runtime,
                    room_context,
                    error_text=f"Mid-stream {type(exc).__name__}: {detail_vod_read}",
                    status_code=502,
                )
                return None, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream VOD range stream failed.")
            finally:
                if not overflow:
                    try:
                        await up_resp.aclose()
                    except (httpx.HTTPError, OSError):
                        pass

            if overflow:
                await up_resp.aclose()
                return None, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream Range payload exceeded limit.")

            cached_chunk = CachedVodChunk(
                data=b"".join(buf),
                status_code=up_resp.status_code,
                content_type=safe_ct_vod,
                content_range=up_resp.headers.get("content-range") or "",
                accept_ranges=up_resp.headers.get("accept-ranges") or ("bytes" if up_resp.status_code == 206 else ""),
                expires_at=time.monotonic() + runtime.vod_range_cache.ttl_seconds,
            )
            return cached_chunk, None

        cached_chunk, passthrough_resp, from_cache = await runtime.vod_range_cache.get_or_fetch(
            vod_key,
            _fetch_vod_range,
        )
        if passthrough_resp is not None:
            return passthrough_resp
        assert cached_chunk is not None
        vod_headers: dict[str, str] = {
            "Cache-Control": "no-store",
            "X-VRVideo-Media-Type": resolved.media_type,
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Content-Length": str(len(cached_chunk.data)),
            "X-VRVideo-Cache": "HIT" if from_cache else "MISS",
        }
        if cached_chunk.content_range:
            vod_headers["Content-Range"] = cached_chunk.content_range
        if cached_chunk.accept_ranges:
            vod_headers["Accept-Ranges"] = cached_chunk.accept_ranges
        _mark_room_item_ready(runtime, room_context, resolved=resolved)
        return Response(
            content=cached_chunk.data,
            status_code=cached_chunk.status_code,
            media_type=cached_chunk.content_type,
            headers=vod_headers,
        )

    method: Literal["GET", "HEAD"] = "HEAD" if head_only else "GET"
    upstream_resp, _final_url, err_resp = await _fetch_upstream_with_redirects(
        client,
        resolved.stream_url,
        method=method,
        headers=req_headers,
        runtime=runtime,
        platform=platform,
        stream=not head_only,
        enforce_allowlist=True,
    )
    # Icecast/Shoutcast live streams (e.g. SomaFM) can drop connections or return 416 when clients
    # send a probe Range header like `Range: bytes=0-0`; retry once without Range on live streams.
    if (
        resolved.is_live
        and "Range" in req_headers
        and (
            (err_resp is not None and err_resp.status_code >= 500)
            or (upstream_resp is not None and upstream_resp.status_code == 416)
        )
    ):
        if upstream_resp is not None:
            await upstream_resp.aclose()
        no_range_headers = {k: v for k, v in req_headers.items() if k.lower() != "range"}
        upstream_resp, _final_url, err_resp = await _fetch_upstream_with_redirects(
            client,
            resolved.stream_url,
            method=method,
            headers=no_range_headers,
            runtime=runtime,
            platform=platform,
            stream=not head_only,
            enforce_allowlist=True,
        )
    if err_resp is not None:
        if raise_on_stale and err_resp.status_code in (502, 504):
            raise _UpstreamStaleError(err_resp.status_code)
        if err_resp.status_code >= 500:
            if catalog_url:
                runtime.catalog_validator.record_live_outcome(
                    catalog_url,
                    ok=False,
                    reason="UPSTREAM_UNAVAILABLE",
                )
            runtime.telemetry.record_error(
                source="stream-proxy",
                status_code=err_resp.status_code,
                upstream_status=0,
                message="Upstream media source unreachable.",
                url_or_host=resolved.stream_url,
                route=request.url.path,
                method=request.method,
                platform=platform,
                error_type="UpstreamUnavailable",
                detail=f"Upstream media {method} request failed with HTTP {err_resp.status_code}.",
                duration_ms=_elapsed_ms(t0),
            )
            _mark_room_item_error(
                runtime,
                room_context,
                error_text="Upstream media source unreachable.",
                status_code=err_resp.status_code,
            )
        return err_resp
    assert upstream_resp is not None

    used_head_range_fallback = False
    if head_only and upstream_resp.status_code in (400, 403, 405, 501):
        await upstream_resp.aclose()
        fallback_headers = dict(req_headers) if resolved.is_live else {**req_headers, "Range": "bytes=0-0"}
        upstream_resp, _final_url, err_resp = await _fetch_upstream_with_redirects(
            client,
            resolved.stream_url,
            method="GET",
            headers=fallback_headers,
            runtime=runtime,
            platform=platform,
            stream=True,
            enforce_allowlist=True,
        )
        if err_resp is not None and "Range" in fallback_headers and err_resp.status_code >= 500:
            no_range_fallback = {k: v for k, v in fallback_headers.items() if k.lower() != "range"}
            upstream_resp, _final_url, err_resp = await _fetch_upstream_with_redirects(
                client,
                resolved.stream_url,
                method="GET",
                headers=no_range_fallback,
                runtime=runtime,
                platform=platform,
                stream=True,
                enforce_allowlist=True,
            )
        if err_resp is not None:
            if err_resp.status_code >= 500:
                if catalog_url:
                    runtime.catalog_validator.record_live_outcome(
                        catalog_url,
                        ok=False,
                        reason="UPSTREAM_UNAVAILABLE",
                    )
                runtime.telemetry.record_error(
                    source="stream-proxy",
                    status_code=err_resp.status_code,
                    upstream_status=0,
                    message="Upstream media source unreachable.",
                    url_or_host=resolved.stream_url,
                    route=request.url.path,
                    method=request.method,
                    platform=platform,
                    error_type="UpstreamUnavailable",
                    detail=f"Upstream media HEAD->GET fallback failed with HTTP {err_resp.status_code}.",
                    duration_ms=_elapsed_ms(t0),
                )
                _mark_room_item_error(
                    runtime,
                    room_context,
                    error_text="Upstream media source unreachable.",
                    status_code=err_resp.status_code,
                )
            return err_resp
        assert upstream_resp is not None
        used_head_range_fallback = True

    if upstream_resp.status_code not in (200, 206):
        status = upstream_resp.status_code
        await upstream_resp.aclose()
        if raise_on_stale and status in (403, 404, 410):
            raise _UpstreamStaleError(status)
        if catalog_url and status in (404, 410, 500, 502, 503, 504):
            runtime.catalog_validator.record_live_outcome(
                catalog_url,
                ok=False,
                reason=f"HTTP {status}",
            )
        runtime.telemetry.record_error(
            source="stream-proxy",
            status_code=502,
            upstream_status=status,
            message=f"Upstream returned HTTP {status}.",
            url_or_host=resolved.stream_url,
            route=request.url.path,
            method=request.method,
            platform=platform,
            error_type="UpstreamHttpError",
            detail=f"Upstream media stream returned HTTP {status}.",
            duration_ms=_elapsed_ms(t0),
        )
        if status in _ROOM_ERROR_UPSTREAM_STATUSES:
            _mark_room_item_error(
                runtime,
                room_context,
                error_text=f"Upstream returned HTTP {status}.",
                status_code=502,
                upstream_status=status,
            )
        return _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream returned HTTP {status}.")

    if catalog_url:
        runtime.catalog_validator.record_live_outcome(catalog_url, ok=True)

    safe_ct = _sanitize_proxy_content_type(upstream_resp.headers.get("content-type"), resolved.content_type)
    out_headers: dict[str, str] = {
        "Cache-Control": "no-store",
        "X-VRVideo-Media-Type": resolved.media_type,
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
    }
    has_encoding = bool(upstream_resp.headers.get("content-encoding"))

    if used_head_range_fallback:
        accept_ranges = upstream_resp.headers.get("accept-ranges")
        if accept_ranges:
            out_headers["Accept-Ranges"] = accept_ranges
        elif upstream_resp.status_code == 206:
            out_headers["Accept-Ranges"] = "bytes"
        cr = upstream_resp.headers.get("content-range", "")
        m_cr = _CONTENT_RANGE_TOTAL_RE.match(cr.strip())
        if m_cr:
            out_headers["Content-Length"] = m_cr.group(1)
        elif upstream_resp.status_code == 200 and not has_encoding:
            cl = (upstream_resp.headers.get("content-length") or "").strip()
            if cl.isdigit() and int(cl) > 0:
                out_headers["Content-Length"] = cl
        await upstream_resp.aclose()
        _mark_room_item_ready(runtime, room_context, resolved=resolved)
        return _head_response(200, media_type=safe_ct, headers=out_headers)

    for h in ("content-range", "accept-ranges"):
        val = upstream_resp.headers.get(h)
        if val:
            out_headers[h.title()] = val
    if not has_encoding:
        cl = (upstream_resp.headers.get("content-length") or "").strip()
        if cl.isdigit() and int(cl) > 0:
            out_headers["Content-Length"] = cl

    if head_only:
        await upstream_resp.aclose()
        _mark_room_item_ready(runtime, room_context, resolved=resolved)
        return _head_response(upstream_resp.status_code, media_type=safe_ct, headers=out_headers)

    cl_out = (out_headers.get("Content-Length") or "").strip()
    expected_content_length = int(cl_out) if cl_out.isdigit() else 0
    start_offset = 0
    range_end: int | None = None
    cr_raw = (upstream_resp.headers.get("content-range") or "").strip()
    if cr_raw:
        m_span = _CONTENT_RANGE_SPAN_RE.match(cr_raw)
        if m_span:
            start_offset = int(m_span.group(1))
            range_end = int(m_span.group(2))
    supports_ranges = (not has_encoding) and (
        (upstream_resp.status_code == 206)
        or ("bytes" in (upstream_resp.headers.get("accept-ranges") or "").lower())
    )

    _mark_room_item_ready(runtime, room_context, resolved=resolved)
    return StreamingResponse(
        _iter_resumable_vod_body(
            upstream_resp,
            client=client,
            runtime=runtime,
            resolved=resolved,
            request=request,
            platform=platform,
            req_headers=req_headers,
            expected_content_length=expected_content_length,
            start_offset=start_offset,
            range_end=range_end,
            supports_ranges=supports_ranges,
            started_at=t0,
            room_context=room_context,
            stream_label="Upstream media stream",
        ),
        status_code=upstream_resp.status_code,
        media_type=safe_ct,
        headers=out_headers,
    )


async def _resolve_and_respond_media(
    runtime: AppRuntime,
    request: Request,
    *,
    source_url: str,
    title: str,
    media_type: MediaType,
    platform: Platform,
    mode: Literal["auto", "redirect", "proxy"],
    audio_lang: str = "auto",
    direct_passthrough: bool = False,
    jellyfin_base_url: str = "",
    jellyfin_item_id: str = "",
    jellyfin_api_key: str = "",
    media_source: dict[str, object] | None = None,
    vocal_reduce: bool = False,
    pitch_semitones: int = 0,
    playback_speed: float = 1.0,
    normalize_audio: bool = False,
    server_list_kind: str = "",
    room_context: tuple[int, int] | None = None,
) -> Response:
    t0 = time.monotonic()
    eff_lang = audio_lang if audio_lang and audio_lang != "auto" else runtime.settings.preferredAudioLang
    eff_jf_token = (jellyfin_api_key or "").strip() or _extract_jellyfin_api_key_from_url(source_url)
    transcode_tag = ""
    resolved: ResolvedStream | None = None
    analytics_source = classify_media_source(
        source_url,
        jellyfin_base_url=jellyfin_base_url,
        server_list_kind=server_list_kind,
    )

    # Normalize Jellyfin audio streams (FLAC/lossless/unknown -> 320kbps stereo MP3; MP3/M4A/AAC -> Static)
    if media_type == "audio" and jellyfin_base_url and jellyfin_item_id:
        source_url = build_jellyfin_audio_stream_url(
            jellyfin_base_url,
            jellyfin_item_id,
            media_source,
            api_key=jellyfin_api_key,
        )

    # Stage 1 (0% NS8 CPU): Jellyfin native HLS transcode / AudioStreamIndex selection
    # Anonymous public Jellyfin servers without an apiKey (e.g. cdn.clawsucht.eu) reject
    # server-side HLS transcoding (/main.m3u8) with HTTP 401; skip Stage 1 when eff_jf_token
    # is empty so streams fall cleanly through to Direct-Play or Stage 2 (NS8 FFmpeg HLS).
    if (
        media_type != "audio"
        and media_source is not None
        and jellyfin_base_url
        and jellyfin_item_id
        and eff_jf_token
    ):
        jf_decision = decide_jellyfin_mobile_strategy(
            jellyfin_base_url,
            jellyfin_item_id,
            media_source,
            platform=platform,
            preferred_audio_lang=eff_lang,
            max_height=runtime.settings.maxVideoHeightMobile,
            api_key=jellyfin_api_key,
        )
        if jf_decision.use_hls and jf_decision.hls_url:
            try:
                validated_hls = await validate_external_url_async(
                    jf_decision.hls_url,
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                    require_https=(platform in ("android", "ios")),
                )
            except UnsafeUrlError as exc:
                _mark_room_item_error(runtime, room_context, error_text=str(exc), status_code=400)
                return _error_response(400, "INVALID_URL", str(exc))
            resolved = ResolvedStream(
                stream_url=validated_hls,
                media_type="video",
                content_type="application/vnd.apple.mpegurl",
                is_live=False,
                title=title,
                expires_at=time.monotonic() + runtime.settings.streamCacheTtlSeconds,
                http_headers=({"X-Emby-Token": eff_jf_token} if eff_jf_token else {}),
            )
            transcode_tag = "jellyfin-hls"
            runtime.analytics.record_resolve(source="jellyfin", cache_hit=False, ytdlp_error=False)

    if resolved is None:
        try:
            resolved = await runtime.resolver.resolve_stream(
                source_url,
                platform,
                runtime.settings,
                audio_only=(media_type == "audio"),
                direct_passthrough=direct_passthrough,
            )
            if eff_jf_token:
                resolved = _attach_same_origin_jellyfin_token(
                    resolved,
                    source_url=source_url,
                    jellyfin_token=eff_jf_token,
                )
            runtime.analytics.record_resolve(
                source=analytics_source,
                cache_hit=resolved.from_cache,
                ytdlp_error=False,
            )
            if not direct_passthrough:
                opposite_platform: Platform = "android" if platform == "pc" else "pc"
                runtime.schedule_cross_platform_prewarm(
                    source_url,
                    (opposite_platform,),
                    media_type_hint=media_type,
                )
        except UnsafeUrlError as exc:
            _mark_room_item_error(runtime, room_context, error_text=str(exc), status_code=400)
            return _error_response(400, "INVALID_URL", str(exc))
        except ExtractionError as exc:
            runtime.analytics.record_resolve(
                source=analytics_source,
                cache_hit=False,
                ytdlp_error=True,
            )
            _mark_room_item_error(
                runtime,
                room_context,
                error_text=f"{exc}\n{exc.stderr}",
                status_code=502,
            )
            if not getattr(exc, "from_negative_cache", False):
                runtime.webhook_dispatcher.record_ytdlp_error(
                    runtime.settings,
                    error_message=f"{exc}\n{exc.stderr}",
                )
                redacted_exc = redact_secrets(str(exc), runtime.settings) or "EXTRACTION_FAILED"
                redacted_stderr = redact_secrets(exc.stderr or "", runtime.settings)
                detail_text = f"{redacted_exc}\n{redacted_stderr}".strip() if redacted_stderr else redacted_exc
                runtime.catalog_validator.record_live_outcome(
                    source_url,
                    ok=False,
                    reason=redacted_exc,
                )
                runtime.telemetry.record_error(
                    source="yt-dlp",
                    status_code=502,
                    upstream_status=0,
                    message=redacted_exc,
                    url_or_host=source_url,
                    route=request.url.path,
                    method=request.method,
                    platform=platform,
                    error_type=type(exc).__name__,
                    detail=detail_text,
                    duration_ms=_elapsed_ms(t0),
                )
            return _error_response(502, "EXTRACTION_FAILED", str(exc))

    # Live Restream (RTSP / RTMP / MPEG-TS / HTTP-TS / FLV -> HLS for PC, Quest & iOS)
    live_restream_resp = await _maybe_live_restream_response(
        runtime,
        request,
        stream_url=resolved.stream_url,
        content_type=resolved.content_type,
        media_type=resolved.media_type,
        platform=platform,
    )
    if live_restream_resp is not None:
        if live_restream_resp.status_code in (200, 206, 302):
            _mark_room_item_ready(runtime, room_context, resolved=resolved)
        elif live_restream_resp.status_code >= 400:
            _mark_room_item_error(
                runtime,
                room_context,
                error_text=f"Live restream returned HTTP {live_restream_resp.status_code}.",
                status_code=live_restream_resp.status_code,
            )
        return live_restream_resp

    # Opt-in Karaoke Vocal Reduction & Audio DSP (pitch, playback speed, loudnorm; fail-open on error)
    if not resolved.is_live:
        want_vocal = bool(vocal_reduce) and (
            runtime.settings.enableVocalReduction or runtime.settings.enableAudioDsp
        )
        want_pitch = int(pitch_semitones) if runtime.settings.enableAudioDsp else 0
        want_speed = float(playback_speed) if runtime.settings.enableAudioDsp else 1.0
        want_norm = (bool(normalize_audio) and runtime.settings.enableAudioDsp) or bool(
            runtime.settings.enableAutoLoudnessNorm
        )

        if want_vocal and want_pitch == 0 and abs(want_speed - 1.0) < 1e-6 and not want_norm:
            try:
                vr_job = await runtime.transcode_manager.ensure_vocal_reduced_audio_job(
                    resolved.stream_url,
                    settings=runtime.settings,
                )
                runtime.analytics.record_transcode(vocal_reduce=True)
                vr_hls_url = f"{_get_public_base_url(request)}/api/v1/transcode/{vr_job.job_key}/index.m3u8"
                _mark_room_item_ready(runtime, room_context, resolved=resolved)
                return RedirectResponse(
                    url=vr_hls_url,
                    status_code=302,
                    headers={
                        "Cache-Control": "no-store",
                        "X-VRVideo-Media-Type": "audio",
                        "X-VRVideo-Transcode": "vocal-reduce",
                    },
                )
            except TranscodeError as exc:
                logger.warning("Vocal reduction skipped (fail-open): %s", exc)
        elif want_vocal or want_pitch != 0 or abs(want_speed - 1.0) >= 1e-6 or want_norm:
            dsp_is_video = resolved.media_type == "video" and not want_vocal
            try:
                dsp_job = await runtime.transcode_manager.ensure_audio_dsp_job(
                    resolved.stream_url,
                    vocal_reduce=want_vocal,
                    pitch_semitones=want_pitch,
                    playback_speed=want_speed,
                    normalize_audio=want_norm,
                    is_video=dsp_is_video,
                    settings=runtime.settings,
                )
                runtime.analytics.record_transcode(vocal_reduce=want_vocal)
                dsp_hls_url = f"{_get_public_base_url(request)}/api/v1/transcode/{dsp_job.job_key}/index.m3u8"
                _mark_room_item_ready(runtime, room_context, resolved=resolved)
                return RedirectResponse(
                    url=dsp_hls_url,
                    status_code=302,
                    headers={
                        "Cache-Control": "no-store",
                        "X-VRVideo-Media-Type": "video" if dsp_is_video else "audio",
                        "X-VRVideo-Transcode": "audio-dsp",
                    },
                )
            except TranscodeError as exc:
                logger.warning("Audio DSP transcode skipped (fail-open): %s", exc)

    # Stage 2 (opt-in NS8 ffmpeg HLS): only for mobile platforms & incompatible non-HLS video
    if (
        not transcode_tag
        and runtime.settings.enableMobileTranscode
        and platform in ("android", "ios")
        and resolved.media_type == "video"
        and not resolved.is_live
        and not resolved.stream_url.lower().split("?", 1)[0].endswith(".m3u8")
    ):
        try:
            tc_decision = await runtime.transcode_manager.evaluate_mobile_stream(
                resolved.stream_url,
                platform=platform,
                enable_mobile_transcode=True,
                preferred_audio_lang=eff_lang,
                max_height=runtime.settings.maxVideoHeightMobile,
                settings=runtime.settings,
            )
            if tc_decision.needs_transcode:
                job = await runtime.transcode_manager.ensure_hls_job(
                    resolved.stream_url,
                    target_height=runtime.settings.maxVideoHeightMobile,
                    audio_lang=eff_lang,
                    audio_stream_index=tc_decision.audio_stream_index,
                    settings=runtime.settings,
                )
                runtime.analytics.record_transcode(vocal_reduce=False)
                hls_url = f"{_get_public_base_url(request)}/api/v1/transcode/{job.job_key}/index.m3u8"
                _mark_room_item_ready(runtime, room_context, resolved=resolved)
                return RedirectResponse(
                    url=hls_url,
                    status_code=302,
                    headers={
                        "Cache-Control": "no-store",
                        "X-VRVideo-Media-Type": "video",
                        "X-VRVideo-Transcode": "ffmpeg-hls",
                    },
                )
        except TranscodeBusyError as exc:
            runtime.telemetry.record_error(
                source="transcode",
                status_code=503,
                upstream_status=0,
                message=str(exc) or "Transcode capacity reached.",
                url_or_host=resolved.stream_url,
                route=request.url.path,
                method=request.method,
                platform=platform,
                error_type=type(exc).__name__,
                detail=f"Mobile HLS transcode busy: {exc}",
                duration_ms=_elapsed_ms(t0),
            )
            _mark_room_item_error(runtime, room_context, error_text=str(exc), status_code=503)
            return _error_response(503, "RATE_LIMITED", str(exc))
        except TranscodeError as exc:
            logger.warning("Mobile transcode probe/start skipped (fail-open): %s", exc)

    if is_hls_resolved(resolved):
        hls_resp = _respond_hls_stream(
            runtime,
            request,
            resolved,
            platform=platform,
            mode=mode,
            transcode_tag=transcode_tag,
            catalog_url=source_url,
            source_url=source_url,
            audio_only=(media_type == "audio"),
        )
        if hls_resp.status_code in (200, 206, 302):
            _mark_room_item_ready(runtime, room_context, resolved=resolved)
        elif hls_resp.status_code >= 400:
            _mark_room_item_error(runtime, room_context, status_code=hls_resp.status_code)
        return hls_resp

    use_proxy = runtime.settings.proxyMode and mode != "redirect"
    if use_proxy:
        try:
            return await _proxy_stream_response(
                runtime,
                resolved,
                request,
                platform=platform,
                head_only=(request.method == "HEAD"),
                raise_on_stale=resolved.from_cache,
                catalog_url=source_url,
                room_context=room_context,
            )
        except _UpstreamStaleError as stale_exc:
            logger.info(
                "Upstream returned HTTP %s for cached stream (%s); evicting cache and re-resolving once.",
                stale_exc.status_code,
                platform,
            )
            runtime.resolver.evict_cache(source_url, platform, audio_only=(media_type == "audio"))
            try:
                resolved = await runtime.resolver.resolve_stream(
                    source_url,
                    platform,
                    runtime.settings,
                    audio_only=(media_type == "audio"),
                    direct_passthrough=direct_passthrough,
                )
                if eff_jf_token:
                    resolved = _attach_same_origin_jellyfin_token(
                        resolved,
                        source_url=source_url,
                        jellyfin_token=eff_jf_token,
                    )
            except UnsafeUrlError as exc:
                _mark_room_item_error(runtime, room_context, error_text=str(exc), status_code=400)
                return _error_response(400, "INVALID_URL", str(exc))
            except ExtractionError as exc:
                _mark_room_item_error(
                    runtime,
                    room_context,
                    error_text=f"{exc}\n{exc.stderr}",
                    status_code=502,
                )
                if not getattr(exc, "from_negative_cache", False):
                    redacted_exc = redact_secrets(str(exc), runtime.settings) or "EXTRACTION_FAILED"
                    redacted_stderr = redact_secrets(exc.stderr or "", runtime.settings)
                    detail_text = f"{redacted_exc}\n{redacted_stderr}".strip() if redacted_stderr else redacted_exc
                    runtime.catalog_validator.record_live_outcome(
                        source_url,
                        ok=False,
                        reason=redacted_exc,
                    )
                    runtime.telemetry.record_error(
                        source="yt-dlp",
                        status_code=502,
                        upstream_status=0,
                        message=redacted_exc,
                        url_or_host=source_url,
                        route=request.url.path,
                        method=request.method,
                        platform=platform,
                        error_type=type(exc).__name__,
                        detail=f"Re-resolve after stale upstream failed: {detail_text}",
                        duration_ms=_elapsed_ms(t0),
                    )
                return _error_response(502, "EXTRACTION_FAILED", str(exc))
            if is_hls_resolved(resolved):
                hls_resp_retry = _respond_hls_stream(
                    runtime,
                    request,
                    resolved,
                    platform=platform,
                    mode=mode,
                    transcode_tag=transcode_tag,
                    catalog_url=source_url,
                    source_url=source_url,
                    audio_only=(media_type == "audio"),
                )
                if hls_resp_retry.status_code in (200, 206, 302):
                    _mark_room_item_ready(runtime, room_context, resolved=resolved)
                elif hls_resp_retry.status_code >= 400:
                    _mark_room_item_error(runtime, room_context, status_code=hls_resp_retry.status_code)
                return hls_resp_retry
            return await _proxy_stream_response(
                runtime,
                resolved,
                request,
                platform=platform,
                head_only=(request.method == "HEAD"),
                raise_on_stale=False,
                catalog_url=source_url,
                room_context=room_context,
            )

    if platform in ("android", "ios") and resolved.stream_url.lower().startswith("http://"):
        _mark_room_item_error(
            runtime,
            room_context,
            error_text="Direct media URL must use HTTPS on Android/Quest and iOS.",
            status_code=400,
        )
        return _error_response(400, "INVALID_URL", "Direct media URL must use HTTPS on Android/Quest and iOS.")
    out_headers: dict[str, str] = {
        "Cache-Control": "no-store",
        "X-VRVideo-Media-Type": resolved.media_type,
    }
    if transcode_tag:
        out_headers["X-VRVideo-Transcode"] = transcode_tag
    _mark_room_item_ready(runtime, room_context, resolved=resolved)
    return RedirectResponse(url=resolved.stream_url, status_code=302, headers=out_headers)


def create_app(
    *,
    data_dir: Path | None = None,
    ytdlp_dir: Path | None = None,
    resolver: MediaResolver | None = None,
    updater: YtdlpUpdater | None = None,
    enable_background_tasks: bool = True,
    enable_room_long_poll: bool | None = None,
    http_client: httpx.AsyncClient | None = None,
    relay_rate_limit_per_min: int = 90,
    search_rate_limit_per_min: int = 10,
    room_rate_limit_per_min: int = 20,
    room_branding_rate_limit_per_10min: int = ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN,
    stinger_rate_limit_per_5min: int = 4,
    color_extract_rate_limit_per_min: int = 30,
    thumbnail_proxy: ThumbnailProxy | None = None,
    search_service: LiveSearchService | None = None,
    room_manager: RoomManager | None = None,
    subtitle_manager: SubtitleManager | None = None,
    transcode_manager: TranscodeManager | None = None,
    hls_proxy: HlsProxyStore | None = None,
    spotify_bridge: SpotifyBridgeService | None = None,
    analytics: AnalyticsTracker | None = None,
    live_manager: LiveChannelManager | None = None,
    scheduler: EventScheduler | None = None,
    webhook_dispatcher: DiscordWebhookDispatcher | None = None,
    profile_manager: WorldProfileManager | None = None,
    catalog_validator: CatalogSourceValidator | None = None,
    radio_directory: RadioDirectoryManager | None = None,
    program_mixer: ProgramMixerManager | None = None,
    brand_kit_store: DiskBrandKitStore | None = None,
    stinger_manager: BrandStingerManager | None = None,
) -> FastAPI:
    resolved_data = data_dir or Path(os.environ.get("VRVIDEO_DATA_DIR", "/data/state"))
    resolved_ytdlp = ytdlp_dir or Path(os.environ.get("VRVIDEO_YTDLP_DIR", "/data/ytdlp"))
    runtime = AppRuntime(
        resolved_data,
        resolved_ytdlp,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=enable_background_tasks,
        enable_room_long_poll=enable_room_long_poll,
        http_client=http_client,
        relay_rate_limit_per_min=relay_rate_limit_per_min,
        search_rate_limit_per_min=search_rate_limit_per_min,
        room_rate_limit_per_min=room_rate_limit_per_min,
        room_branding_rate_limit_per_10min=room_branding_rate_limit_per_10min,
        stinger_rate_limit_per_5min=stinger_rate_limit_per_5min,
        color_extract_rate_limit_per_min=color_extract_rate_limit_per_min,
        thumbnail_proxy=thumbnail_proxy,
        search_service=search_service,
        room_manager=room_manager,
        subtitle_manager=subtitle_manager,
        transcode_manager=transcode_manager,
        hls_proxy=hls_proxy,
        spotify_bridge=spotify_bridge,
        analytics=analytics,
        live_manager=live_manager,
        scheduler=scheduler,
        webhook_dispatcher=webhook_dispatcher,
        profile_manager=profile_manager,
        catalog_validator=catalog_validator,
        radio_directory=radio_directory,
        program_mixer=program_mixer,
        brand_kit_store=brand_kit_store,
        stinger_manager=stinger_manager,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await runtime.startup()
        try:
            yield
        finally:
            await runtime.shutdown()

    app = FastAPI(
        title="VR-Video NS8 Media Relay",
        version=SERVER_VERSION,
        lifespan=lifespan,
    )
    app.add_middleware(SelectiveGZipMiddleware, minimum_size=1024, compresslevel=4)
    app.add_middleware(TelemetryMiddleware, telemetry=runtime.telemetry)
    app.state.runtime = runtime

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return _error_response(400, "INVALID_URL", "Invalid or missing request parameters.")

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_exc(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
        return _error_response(exc.status_code, code, str(exc.detail or "Request error."))

    @app.exception_handler(Exception)
    async def _handle_unhandled(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error in VR-Video backend: %s", exc)
        return _error_response(500, "INTERNAL_ERROR", "Internal server error.")

    @app.get("/", response_class=HTMLResponse)
    async def get_public_portal(request: Request) -> Response:
        return _portal_html_response(request)

    @app.get("/manifest.webmanifest")
    async def get_pwa_manifest() -> Response:
        manifest = {
            "name": "VR-Video Remote",
            "short_name": "VR-Video",
            "description": "VRChat Media Relay & Web-Remote Portal",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "background_color": "#0b1020",
            "theme_color": "#0b1020",
            "icons": [
                {
                    "src": "/static/icon-192.png",
                    "sizes": "192x192",
                    "type": "image/png",
                    "purpose": "any maskable",
                },
                {
                    "src": "/static/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "any maskable",
                },
            ],
            "share_target": {
                "action": "/",
                "method": "GET",
                "enctype": "application/x-www-form-urlencoded",
                "params": {
                    "title": "shared_title",
                    "text": "shared_text",
                    "url": "shared_url",
                },
            },
        }
        return JSONResponse(
            content=manifest,
            media_type="application/manifest+json",
            headers={
                "Cache-Control": "public, max-age=3600",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/sw.js")
    async def get_pwa_service_worker() -> Response:
        return Response(
            content=_PWA_SERVICE_WORKER_JS,
            media_type="application/javascript",
            headers={
                "Cache-Control": "no-cache",
                "Service-Worker-Allowed": "/",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.api_route("/static/icon-192.png", methods=["GET", "HEAD"])
    async def get_pwa_icon_192(request: Request) -> Response:
        headers = {
            "Cache-Control": "public, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        }
        if request.method == "HEAD":
            return Response(status_code=200, media_type="image/png", headers=headers)
        return Response(content=_generate_pwa_icon_png(192), media_type="image/png", headers=headers)

    @app.api_route("/static/icon-512.png", methods=["GET", "HEAD"])
    async def get_pwa_icon_512(request: Request) -> Response:
        headers = {
            "Cache-Control": "public, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        }
        if request.method == "HEAD":
            return Response(status_code=200, media_type="image/png", headers=headers)
        return Response(content=_generate_pwa_icon_png(512), media_type="image/png", headers=headers)

    @app.get("/remote/{room}", response_class=HTMLResponse)
    async def get_remote_room_portal(room: int, request: Request) -> Response:
        if room < 0 or room > MAX_ROOMS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Remote room {room} is out of valid range 0..{MAX_ROOMS - 1}.",
                details={"room": room},
            )
        return _portal_html_response(request)

    @app.get("/r/{room_num}", response_class=HTMLResponse)
    async def get_short_remote_room_portal(room_num: int, request: Request) -> Response:
        if room_num < 0 or room_num > MAX_ROOMS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Remote room {room_num} is out of valid range 1..{MAX_ROOMS}.",
                details={"room": room_num},
            )
        return _portal_html_response(request)

    @app.get("/overlay/{room_num}", response_class=HTMLResponse)
    async def get_room_obs_overlay(
        room_num: int,
        theme: str = Query(default="glass", max_length=16),
        compact: str = Query(default="0", max_length=8),
        align: str = Query(default="left", max_length=16),
        branded: str = Query(default="1", max_length=8),
    ) -> Response:
        if room_num < 1 or room_num > MAX_ROOMS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Overlay room {room_num} is out of valid range 1..{MAX_ROOMS}.",
                details={"room": room_num},
            )
        is_compact = (compact or "").strip().lower() in ("1", "true", "yes", "on")
        is_branded = (branded or "1").strip().lower() not in ("0", "false", "no", "off")
        html_doc = render_overlay_html(
            room_num - 1,
            theme=theme,
            compact=is_compact,
            align=align,
            branded=is_branded,
        )
        return HTMLResponse(
            content=html_doc,
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": (
                    "default-src 'self'; "
                    "script-src 'self' 'unsafe-inline'; "
                    "style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data:"
                ),
            },
        )

    @app.get("/api/v1/quick-start")
    async def get_quick_start_bundles(request: Request) -> Response:
        bucket_60s = int(time.monotonic() // 60)
        fp = (
            bucket_60s,
            runtime.catalog_manager.catalog.revision,
            runtime.server_list_manager._revision,
            len(runtime.community_entries),
            bool(runtime.settings.communityEnabled),
            bool(runtime.settings.enableRadioDirectory),
            len(runtime.settings.radioCustomStations),
        )

        def _make_quick_item(
            *,
            url: str,
            title: str,
            artist: str = "",
            media_type: str = "video",
            duration: float = 0.0,
            thumbnail_url: str = "",
        ) -> dict[str, Any] | None:
            safe_url = redact_api_key((url or "").strip())
            if not safe_url or not safe_url.lower().startswith(("http://", "https://")):
                return None
            clean_mt = (media_type or "video").strip().lower()
            if clean_mt not in ("video", "audio", "live"):
                clean_mt = "video"
            safe_thumb = redact_api_key((thumbnail_url or "").strip())[:2048]
            if safe_thumb and not safe_thumb.lower().startswith(("http://", "https://")):
                safe_thumb = ""
            return {
                "url": safe_url[:2048],
                "title": sanitize_text(title, 160) or default_title_from_url(safe_url),
                "artist": sanitize_text(artist, 120),
                "mediaType": clean_mt,
                "duration": round(max(0.0, float(duration or 0.0)), 2),
                "thumbnailUrl": safe_thumb,
            }

        def _build_quick_start() -> dict[str, Any]:
            top_charts: list[dict[str, Any]] = []
            seen_charts: set[str] = set()
            if runtime.settings.communityEnabled and runtime.community_entries:
                ranked = [
                    entry
                    for _, entry in sorted(
                        enumerate(runtime.community_entries),
                        key=lambda pair: (-pair[1].playCount, pair[0]),
                    )
                ]
                for entry in ranked:
                    item = _make_quick_item(
                        url=entry.url,
                        title=entry.title,
                        artist=entry.artist,
                        media_type=entry.mediaType,
                        duration=float(getattr(entry, "duration", 0.0) or 0.0),
                        thumbnail_url=str(getattr(entry, "thumbnailUrl", "") or ""),
                    )
                    if item is None:
                        continue
                    key = canonical_dedupe_key(item["url"]) or item["url"].lower()
                    if key in seen_charts:
                        continue
                    seen_charts.add(key)
                    top_charts.append(item)
                    if len(top_charts) >= 10:
                        break
            if len(top_charts) < 8:
                for pl in runtime.catalog_manager.catalog.playlists:
                    if pl.id == "web-radio":
                        continue
                    for cat_item in pl.items:
                        slot_tgt = runtime.catalog_manager.get_slot(cat_item.slot)
                        src_url = cat_item.sourceUrl or (slot_tgt.sourceUrl if slot_tgt else "")
                        thumb_url = slot_tgt.thumbnailUrl if slot_tgt else ""
                        item = _make_quick_item(
                            url=src_url,
                            title=cat_item.title,
                            artist=cat_item.artist,
                            media_type=cat_item.mediaType,
                            duration=cat_item.duration,
                            thumbnail_url=thumb_url,
                        )
                        if item is None:
                            continue
                        key = canonical_dedupe_key(item["url"]) or item["url"].lower()
                        if key in seen_charts:
                            continue
                        seen_charts.add(key)
                        top_charts.append(item)
                        if len(top_charts) >= 10:
                            break
                    if len(top_charts) >= 10:
                        break

            radios: list[dict[str, Any]] = []
            seen_radios: set[str] = set()
            if runtime.settings.enableRadioDirectory:
                for custom_st in runtime.settings.radioCustomStations:
                    item = _make_quick_item(
                        url=custom_st.url,
                        title=custom_st.name,
                        artist=custom_st.country or custom_st.genre,
                        media_type="audio",
                        duration=0.0,
                        thumbnail_url=custom_st.favicon,
                    )
                    if item is None:
                        continue
                    k = item["url"].lower()
                    if k not in seen_radios:
                        seen_radios.add(k)
                        radios.append(item)
                    if len(radios) >= 10:
                        break
                for st in CURATED_RADIO_STATIONS:
                    if len(radios) >= 10:
                        break
                    item = _make_quick_item(
                        url=st.url,
                        title=st.name,
                        artist=st.country or st.tags,
                        media_type="audio",
                        duration=0.0,
                        thumbnail_url=st.favicon,
                    )
                    if item is None:
                        continue
                    k = item["url"].lower()
                    if k not in seen_radios:
                        seen_radios.add(k)
                        radios.append(item)

            karaoke: list[dict[str, Any]] = []
            seen_karaoke: set[str] = set()
            catalog_highlights: list[dict[str, Any]] = []
            seen_highlights: set[str] = set()
            web_rows = getattr(runtime.server_list_manager, "_web_rows", ()) or ()
            for row in web_rows:
                if not isinstance(row, dict):
                    continue
                is_kara = bool(row.get("isKaraoke")) or str(row.get("source") or "").lower() == "karaoke"
                item = _make_quick_item(
                    url=str(row.get("url") or ""),
                    title=str(row.get("title") or ""),
                    artist=str(row.get("artist") or row.get("subtitle") or ""),
                    media_type=str(row.get("mediaType") or "video"),
                    duration=float(row.get("duration") or 0.0),
                    thumbnail_url=str(row.get("thumbnailUrl") or ""),
                )
                if item is None:
                    continue
                key = canonical_dedupe_key(item["url"]) or item["url"].lower()
                if is_kara:
                    if len(karaoke) < 10 and key not in seen_karaoke:
                        seen_karaoke.add(key)
                        karaoke.append(item)
                else:
                    if len(catalog_highlights) < 10 and key not in seen_highlights:
                        seen_highlights.add(key)
                        catalog_highlights.append(item)
                if len(karaoke) >= 10 and len(catalog_highlights) >= 10:
                    break

            return {
                "topCharts": top_charts,
                "radios": radios,
                "karaoke": karaoke,
                "catalogHighlights": catalog_highlights,
            }

        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            "api/v1/quick-start",
            fp,
            _build_quick_start,
        )
        return _serve_serialized_json(request, raw_bytes, gz_bytes, etag, cache_control="public, max-age=60")

    @app.get("/api/v1/community")
    async def list_community_catalog(
        q: str = Query(default="", max_length=120),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=0, ge=0, le=500),
        sort: Literal["recent", "popular"] = Query(default="recent"),
    ) -> JSONResponse:
        # Map live slot assignments from catalog.json community playlist
        url_to_slot: dict[str, int] = {}
        for pl in runtime.catalog_manager.catalog.playlists:
            if pl.id == "community":
                for it in pl.items:
                    if it.sourceUrl:
                        url_to_slot[it.sourceUrl] = it.slot

        clean_q = sanitize_search_query(q).lower()
        entries_pool = list(runtime.community_entries)
        if clean_q:
            tokens = [tok for tok in clean_q.split() if tok]
            entries_pool = [
                entry
                for entry in entries_pool
                if all(
                    tok in f"{entry.title.lower()} {entry.artist.lower()} {entry.submittedBy.lower()} {entry.url.lower()}"
                    for tok in tokens
                )
            ]

        if sort == "popular":
            entries_pool = [
                entry
                for _, entry in sorted(
                    enumerate(entries_pool),
                    key=lambda pair: (-pair[1].playCount, pair[0]),
                )
            ]

        total_count = len(runtime.community_entries)
        filtered_count = len(entries_pool)
        if offset > 0 or limit > 0:
            end_idx = (offset + limit) if limit > 0 else None
            page_entries = entries_pool[offset:end_idx]
        else:
            page_entries = entries_pool

        items = [
            {
                "id": entry.id,
                "slot": url_to_slot.get(entry.url, -1),
                "url": entry.url,
                "title": entry.title,
                "artist": entry.artist,
                "mediaType": entry.mediaType,
                "submittedBy": entry.submittedBy,
                "submittedAt": entry.submittedAt,
                "playCount": entry.playCount,
                "linkStatus": entry.linkStatus,
                "lastCheckedAt": entry.lastCheckedAt,
            }
            for entry in page_entries
        ]
        in_world_limit = effective_in_world_community_slots(runtime.settings.communityMaxEntries)
        return JSONResponse(
            content={
                "enabled": runtime.settings.communityEnabled,
                "passcodeRequired": bool(runtime.settings.communityPasscodeHash),
                "playlistTitle": runtime.settings.communityPlaylistTitle,
                "maxEntries": runtime.settings.communityMaxEntries,
                "unlimited": runtime.settings.communityMaxEntries == 0,
                "hardStorageCap": runtime.community_hard_storage_cap,
                "inWorldSlotLimit": in_world_limit,
                "rateLimitPerHour": runtime.settings.communityRateLimitPerHour,
                "burstLimitPerMinute": runtime.settings.communityBurstLimitPerMinute,
                "globalRateLimitPerHour": runtime.settings.communityGlobalRateLimitPerHour,
                "totalCount": total_count,
                "filteredCount": filtered_count,
                "count": len(items),
                "items": items,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/community/submit")
    async def submit_community_url(body: CommunitySubmitRequest, request: Request) -> JSONResponse:
        if not runtime.settings.communityEnabled:
            return _error_response(403, "INVALID_URL", "Community catalog submissions are disabled on this server.")

        client_ip = _get_client_ip(request)

        if runtime.settings.communityPasscodeHash:
            if runtime.community_auth_fail_limiter.is_limited(client_ip):
                return _error_response(429, "RATE_LIMITED", "Too many failed passcode attempts. Try again later.")
            if not verify_passcode(body.passcode, runtime.settings.communityPasscodeHash):
                runtime.community_auth_fail_limiter.record(client_ip)
                return _error_response(403, "INVALID_URL", "Invalid community passcode.")

        # Multi-layer safety rate limits: check all layers before recording so a rejected layer never burns other buckets.
        burst_limit = runtime.settings.communityBurstLimitPerMinute
        ip_hourly_limit = runtime.settings.communityRateLimitPerHour
        global_hourly_limit = runtime.settings.communityGlobalRateLimitPerHour

        if runtime.community_burst_limiter.is_limited(client_ip, max_requests=burst_limit):
            return _error_response(
                429,
                "RATE_LIMITED",
                f"Too many rapid submissions (max {burst_limit} per minute). Please wait a moment.",
            )
        if runtime.community_submit_limiter.is_limited(client_ip, max_requests=ip_hourly_limit):
            return _error_response(
                429,
                "RATE_LIMITED",
                f"Submission rate limit exceeded (max {ip_hourly_limit} per hour). Please try again later.",
            )
        if runtime.community_global_limiter.is_limited("__global__", max_requests=global_hourly_limit):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Global server submission limit reached for this hour. Please try again later.",
            )

        runtime.community_burst_limiter.record(client_ip)
        runtime.community_submit_limiter.record(client_ip)
        runtime.community_global_limiter.record("__global__")

        raw_submit_url = body.url.strip()
        sp_title = ""
        sp_artist = ""
        spotify_bridged = False
        parsed_sp = parse_spotify_url(raw_submit_url)
        if parsed_sp is not None:
            if not runtime.settings.enableSpotifyBridge:
                return _error_response(403, "INVALID_URL", "Spotify metadata bridge is disabled on this server.")
            if parsed_sp[0] != "track":
                return _error_response(
                    400,
                    "INVALID_URL",
                    "Only individual Spotify track links can be submitted directly to Community; use /api/v1/spotify/resolve for playlists or albums.",
                )
            try:
                sp_matched = await runtime.spotify_bridge.resolve_track(
                    parsed_sp[1],
                    search_service=runtime.search_service,
                    settings=runtime.settings,
                )
            except SpotifyBridgeError as exc:
                err_code: ErrorCode = "INVALID_URL" if exc.status_code == 400 else "UPSTREAM_UNAVAILABLE"
                return _error_response(exc.status_code, err_code, str(exc))
            if not sp_matched.get("matchedUrl"):
                return _error_response(
                    502,
                    "EXTRACTION_FAILED",
                    "No playable audio match found for this Spotify track.",
                )
            raw_submit_url = str(sp_matched["matchedUrl"])
            sp_title = str(sp_matched.get("title") or "")
            sp_artist = str(sp_matched.get("artist") or "")
            spotify_bridged = True

        try:
            validated_url = await validate_external_url_async(
                raw_submit_url,
                allowed_domains=runtime.settings.allowedDomains or None,
                blocked_domains=runtime.settings.blockedDomains or None,
                dns_resolver=runtime.resolver._dns_resolver,
                resolve_dns=runtime.resolver._resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))

        if body.mediaType == "auto":
            if spotify_bridged:
                detected: MediaType = "audio"
            else:
                detected = infer_media_type_hint(
                    validated_url, runtime.settings.defaults.audioExtensions
                )
        else:
            detected = body.mediaType

        clean_title = sanitize_text(body.title or sp_title, 120) or default_title_from_url(validated_url)
        clean_artist = sanitize_text(body.artist or sp_artist, 80)
        clean_by = sanitize_text(body.submittedBy, 40)
        dedupe_key = canonical_dedupe_key(validated_url)

        async with runtime.community_lock:
            current = list(runtime.community_entries)
            existing_idx = -1
            for idx, item in enumerate(current):
                if canonical_dedupe_key(item.url) == dedupe_key:
                    existing_idx = idx
                    break

            already_existed = existing_idx >= 0
            if (
                not already_existed
                and runtime.settings.communityMaxEntries == 0
                and len(current) >= runtime.community_hard_storage_cap
            ):
                return _error_response(
                    507,
                    "RATE_LIMITED",
                    (
                        f"Community catalog reached the server safety storage ceiling "
                        f"({runtime.community_hard_storage_cap} entries). Ask an administrator to moderate old entries."
                    ),
                )

            if already_existed:
                existing = current.pop(existing_idx)
                entry = CommunitySubmission(
                    id=existing.id,
                    url=existing.url,
                    title=sanitize_text(body.title, 120) or existing.title,
                    artist=clean_artist or existing.artist,
                    mediaType=detected if body.mediaType != "auto" else existing.mediaType,
                    submittedBy=clean_by or existing.submittedBy,
                    submittedAt=utc_now_iso(),
                    playCount=existing.playCount,
                    linkStatus=existing.linkStatus,
                    lastCheckedAt=existing.lastCheckedAt,
                )
            else:
                entry = CommunitySubmission(
                    id=uuid.uuid4().hex[:12],
                    url=validated_url,
                    title=clean_title,
                    artist=clean_artist,
                    mediaType=detected,
                    submittedBy=clean_by,
                    submittedAt=utc_now_iso(),
                )

            if runtime.settings.communityMaxEntries > 0:
                max_cap = min(runtime.settings.communityMaxEntries, runtime.community_hard_storage_cap)
                updated = [entry, *current][:max_cap]
            else:
                updated = [entry, *current][: runtime.community_hard_storage_cap]
            runtime.community_entries = updated
            runtime.store.save_community_entries(updated)
            runtime.store.has_config_changed()
            runtime.search_service.clear_cache()
            await runtime.rebuild_catalog_with_community()

        assigned_slot = -1
        for pl in runtime.catalog_manager.catalog.playlists:
            if pl.id == "community":
                for it in pl.items:
                    if it.sourceUrl == entry.url:
                        assigned_slot = it.slot
                        break

        if not already_existed:
            runtime.webhook_dispatcher.notify_background(
                "community",
                title="New Community Track Submitted",
                description=entry.title,
                settings=runtime.settings,
                fields=[
                    {"name": "Type", "value": entry.mediaType, "inline": True},
                    {"name": "Submitted By", "value": entry.submittedBy or "Anonymous", "inline": True},
                ],
                color=0x38BDF8,
            )

        return JSONResponse(
            status_code=201,
            content={
                "ok": True,
                "alreadyExisted": already_existed,
                "slot": assigned_slot,
                "entry": entry.model_dump(mode="json"),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/health")
    async def get_health() -> dict[str, object]:
        has_branding, _ = runtime.get_idle_branding_info()
        maint = runtime.get_effective_maintenance()
        return {
            "status": "ok",
            "protocolVersion": PROTOCOL_VERSION,
            "version": SERVER_VERSION,
            "serverVersion": SERVER_VERSION,
            "ytdlpVersion": runtime.updater.detect_version_sync(),
            "ytdlpLastCheckedAt": runtime.updater.last_checked_at,
            "ytdlpStatus": runtime.updater.last_status,
            "assignedSlots": runtime.catalog_manager.slot_count,
            "playlistCount": len(runtime.catalog_manager.catalog.playlists),
            "serverListCount": len(runtime.server_list_manager.index.lists),
            "serverListSlots": runtime.server_list_manager.slot_count,
            "communityEnabled": runtime.settings.communityEnabled,
            "communityCount": len(runtime.community_entries),
            "communityMaxEntries": runtime.settings.communityMaxEntries,
            "communityUnlimited": runtime.settings.communityMaxEntries == 0,
            "enablePublicSearch": runtime.settings.enablePublicSearch,
            "enableWebRemoteRooms": runtime.settings.enableWebRemoteRooms,
            "requirePinForHostControls": runtime.settings.requirePinForHostControls,
            "enableAudienceReactions": runtime.settings.enableAudienceReactions,
            "maxRooms": MAX_ROOMS,
            "dynamicSlots": MAX_DYNAMIC_SLOTS,
            "activeRooms": runtime.room_manager.active_room_count(),
            "polledRooms": runtime.room_manager.active_polled_room_count(),
            "subtitlesEnabled": runtime.settings.enableSubtitles,
            "sponsorBlockEnabled": runtime.settings.enableSponsorBlock,
            "mobileTranscodeEnabled": runtime.settings.enableMobileTranscode,
            "liveRestreamEnabled": runtime.settings.enableLiveRestream,
            "abandonedRoomClearMinutes": runtime.settings.abandonedRoomClearMinutes,
            "enableSpotifyBridge": runtime.settings.enableSpotifyBridge,
            "enableKaraokeLyrics": runtime.settings.enableKaraokeLyrics,
            "twitchPreferMasterHls": runtime.settings.twitchPreferMasterHls,
            "radioDirectoryEnabled": runtime.settings.enableRadioDirectory,
            "publishRadioCatalog": runtime.settings.publishRadioCatalog,
            "radioCatalogTitle": sanitize_text(runtime.settings.radioCatalogTitle, 120) or "Web Radio (24/7)",
            "radioCatalogCount": runtime.get_radio_catalog_count(),
            "vocalReductionEnabled": runtime.settings.enableVocalReduction,
            "hasIdleBranding": has_branding,
            "roomBrandingEnabled": runtime.settings.enableRoomBranding,
            "roomBrandingRequirePin": runtime.settings.roomBrandingRequirePin,
            "enableRoomBrandKits": runtime.settings.enableRoomBrandKits,
            "enableBrandStinger": runtime.settings.enableBrandStinger,
            "liveIngestEnabled": runtime.settings.enableLiveIngest,
            "audioDspEnabled": runtime.settings.enableAudioDsp,
            "autoLoudnessNormEnabled": runtime.settings.enableAutoLoudnessNorm,
            "crossPlatformPrewarmEnabled": runtime.settings.enableCrossPlatformPrewarm,
            "enableProgramMixer": runtime.settings.enableProgramMixer,
            "maxProgramMixerRooms": runtime.settings.maxProgramMixerRooms,
            "activeProgramMixers": runtime.program_mixer.active_room_count(),
            "autoDjEnabled": runtime.settings.enableAutoDj,
            "autoDjDefaultTitle": sanitize_text(runtime.settings.autoDjDefaultTitle, 160) or "24/7 Auto-DJ",
            "hasYtdlpCookies": runtime.resolver.has_valid_cookies(),
            "hasDiscordWebhook": bool(runtime.settings.discordWebhookUrl.strip()),
            "donationUrl": sanitize_donation_url(runtime.settings.donationUrl),
            "maintenanceActive": maint["active"],
            "maintenanceMessage": maint["message"],
            "maintenanceStartedAtUnix": maint["startedAtUnix"],
            "maintenanceExpiresAtUnix": maint["expiresAtUnix"],
            "networkRecoveryCount": runtime._network_recovery_count,
            "lastNetworkRecoveryAt": runtime._last_network_recovery_at,
            "hlsSelfHealCount": runtime._hls_self_heal_count,
        }

    def _build_remote_config_payload(
        *,
        notice_override: str = "",
        world_profile_slug: str = "",
        profile_default_server_list_id: str = "",
        branding_bundle: dict[str, Any] | None = None,
        moderation_bundle: dict[str, Any] | None = None,
    ) -> RemoteConfigPayload:
        rooms_on = runtime.settings.enableWebRemoteRooms
        if branding_bundle is not None:
            has_branding = bool(branding_bundle["hasIdleBranding"])
            branding_version = str(branding_bundle["idleBrandingVersion"])
            branding_layout = branding_bundle["idleBrandingLayout"]
            default_venue_mode = branding_bundle["defaultVenueMode"]
            default_color_a = branding_bundle["defaultBrandColorA"]
            default_color_b = branding_bundle["defaultBrandColorB"]
            default_color_surface = str(branding_bundle.get("defaultBrandColorSurface") or "")
            default_event_title = branding_bundle["defaultEventTitle"]
            default_event_ticker = branding_bundle["defaultEventTicker"]
            default_fx_packed = int(branding_bundle.get("defaultBrandingFxPacked", 134217664))
            default_extras_packed = int(branding_bundle.get("defaultBrandingExtrasPacked", 0))
            scene_layer_labels = normalize_scene_layer_labels(
                branding_bundle.get("sceneLayerLabels"),
                fallback_to_defaults=True,
            )
        else:
            g_state = runtime.global_branding.get_state()
            has_branding = bool(g_state["hasIdleBranding"])
            branding_version = str(g_state["idleBrandingVersion"])
            branding_layout = g_state["brandingLayout"]
            default_venue_mode = g_state["venueMode"] or "default"
            default_color_a = g_state["brandColorA"]
            default_color_b = g_state["brandColorB"]
            default_color_surface = str(g_state.get("brandColorSurface") or "")
            default_event_title = g_state["eventTitle"]
            default_event_ticker = g_state["eventTicker"]
            default_fx_packed = int(g_state.get("brandingFxPacked", 134217664))
            default_extras_packed = int(g_state.get("brandingExtrasPacked", 0))
            scene_layer_labels = normalize_scene_layer_labels(
                runtime.settings.defaultSceneLayerLabels,
                fallback_to_defaults=True,
            )
        if moderation_bundle is None:
            _, moderation_bundle = resolve_effective_moderation(runtime.global_moderation)
        maint = runtime.get_effective_maintenance()
        if maint["active"]:
            effective_notice = (notice_override or maint["message"] or runtime.settings.notice)[:240]
        else:
            effective_notice = (notice_override or runtime.settings.notice)[:240]
        return RemoteConfigPayload(
            configRev=runtime.compute_config_revision(),
            serverVersion=SERVER_VERSION,
            ytdlpVersion=runtime.updater.detect_version_sync(),
            updatedAt=utc_now_iso(),
            slotCount=MAX_SLOTS,
            notice=effective_notice,
            defaults=runtime.settings.defaults,
            domainBackendOverrides=runtime.settings.domainBackendOverrides,
            remoteRoomsCount=MAX_ROOMS if rooms_on else 0,
            dynamicSlotCount=MAX_DYNAMIC_SLOTS if rooms_on else 0,
            suggestedFreeRooms=runtime.room_manager.suggest_free_rooms(8) if rooms_on else [],
            subtitlesEnabled=runtime.settings.enableSubtitles,
            sponsorBlockEnabled=runtime.settings.enableSponsorBlock,
            mobileTranscodeEnabled=runtime.settings.enableMobileTranscode,
            preferredAudioLang=runtime.settings.preferredAudioLang,
            hasIdleBranding=has_branding,
            idleBrandingVersion=branding_version,
            idleBrandingLayout=branding_layout,
            defaultVenueMode=default_venue_mode,
            defaultBrandColorA=default_color_a,
            defaultBrandColorB=default_color_b,
            defaultBrandColorSurface=default_color_surface,
            defaultEventTitle=default_event_title,
            defaultEventTicker=default_event_ticker,
            defaultBrandingFxPacked=default_fx_packed,
            defaultBrandingExtrasPacked=default_extras_packed,
            sceneLayerLabels=scene_layer_labels,
            roomBrandingEnabled=runtime.settings.enableRoomBranding,
            roomBrandingRequirePin=runtime.settings.roomBrandingRequirePin,
            enableRoomBrandKits=runtime.settings.enableRoomBrandKits,
            enableBrandStinger=runtime.settings.enableBrandStinger,
            requirePinForHostControls=runtime.settings.requirePinForHostControls,
            enableAudienceReactions=runtime.settings.enableAudienceReactions,
            radioDirectoryEnabled=runtime.settings.enableRadioDirectory,
            publishRadioCatalog=runtime.settings.publishRadioCatalog,
            radioCatalogTitle=sanitize_text(runtime.settings.radioCatalogTitle, 120) or "Web Radio (24/7)",
            radioCatalogCount=runtime.get_radio_catalog_count(),
            autoDjEnabled=runtime.settings.enableAutoDj,
            autoDjDefaultTitle=sanitize_text(runtime.settings.autoDjDefaultTitle, 160) or "24/7 Auto-DJ",
            vocalReductionEnabled=runtime.settings.enableVocalReduction,
            liveIngestEnabled=runtime.settings.enableLiveIngest,
            audioDspEnabled=runtime.settings.enableAudioDsp,
            crossPlatformPrewarmEnabled=runtime.settings.enableCrossPlatformPrewarm,
            programMixerEnabled=runtime.settings.enableProgramMixer,
            maxProgramMixerRooms=runtime.settings.maxProgramMixerRooms,
            worldProfileSlug=world_profile_slug,
            profileDefaultServerListId=profile_default_server_list_id,
            features={"remoteModerationEnabled": True},
            maintenance=MaintenanceConfigPayload.model_validate(maint),
            moderation=ModerationConfigPayload.model_validate(moderation_bundle),
        )

    def _serve_cached_config(
        request: Request,
        *,
        cache_key: str,
        notice_override: str = "",
        world_profile_slug: str = "",
        profile_default_server_list_id: str = "",
        branding_bundle: dict[str, Any] | None = None,
        moderation_bundle: dict[str, Any] | None = None,
    ) -> Response:
        s = runtime.settings
        rooms_on = s.enableWebRemoteRooms
        g_state = branding_bundle if branding_bundle is not None else runtime.global_branding.get_state()
        if moderation_bundle is None:
            _, mod_eff = resolve_effective_moderation(runtime.global_moderation)
        else:
            mod_eff = moderation_bundle
        maint = runtime.get_effective_maintenance()
        ytdlp_ver = runtime.updater.detect_version_sync()
        radio_cnt = runtime.get_radio_catalog_count()
        mod_policy = mod_eff.get("policy") or {}
        no_store = bool(rooms_on or mod_policy.get("worldShutdown") or maint.get("active"))
        d = s.defaults
        fp = (
            s.notice,
            rooms_on,
            s.enableSubtitles,
            s.enableSponsorBlock,
            s.enableMobileTranscode,
            s.preferredAudioLang,
            s.enableRoomBranding,
            s.roomBrandingRequirePin,
            s.enableRoomBrandKits,
            s.enableBrandStinger,
            tuple(s.defaultSceneLayerLabels),
            s.requirePinForHostControls,
            s.enableAudienceReactions,
            s.enableRadioDirectory,
            s.publishRadioCatalog,
            s.radioCatalogTitle,
            s.enableAutoDj,
            s.autoDjDefaultTitle,
            s.enableVocalReduction,
            s.enableLiveIngest,
            s.enableAudioDsp,
            s.enableCrossPlatformPrewarm,
            s.enableProgramMixer,
            s.maxProgramMixerRooms,
            tuple(sorted(s.domainBackendOverrides.items())),
            d.model_dump_json(),
            notice_override,
            world_profile_slug,
            profile_default_server_list_id,
            ytdlp_ver,
            radio_cnt,
            (
                bool(g_state.get("hasIdleBranding")),
                str(g_state.get("idleBrandingVersion") or ""),
                str(g_state.get("idleBrandingLayout") or g_state.get("brandingLayout") or ""),
                str(g_state.get("idleBrandingMediaType") or g_state.get("brandingMediaType") or ""),
                str(g_state.get("defaultVenueMode") or g_state.get("venueMode") or ""),
                str(g_state.get("defaultBrandColorA") or g_state.get("brandColorA") or ""),
                str(g_state.get("defaultBrandColorB") or g_state.get("brandColorB") or ""),
                str(g_state.get("defaultBrandColorSurface") or g_state.get("brandColorSurface") or ""),
                str(g_state.get("defaultEventTitle") or g_state.get("eventTitle") or ""),
                str(g_state.get("defaultEventTicker") or g_state.get("eventTicker") or ""),
                int(
                    g_state.get("defaultBrandingFxPacked")
                    if g_state.get("defaultBrandingFxPacked") is not None
                    else g_state.get("brandingFxPacked", 134217664)
                ),
                int(
                    g_state.get("defaultBrandingExtrasPacked")
                    if g_state.get("defaultBrandingExtrasPacked") is not None
                    else g_state.get("brandingExtrasPacked", 0)
                ),
                tuple(g_state.get("sceneLayerLabels") or ()),
            ),
            (
                bool(maint.get("active")),
                str(maint.get("message") or ""),
                float(maint.get("startedAtUnix") or 0.0),
                float(maint.get("expiresAtUnix") or 0.0),
            ),
            json.dumps(mod_eff, sort_keys=True, separators=(",", ":")),
            (runtime.room_manager.config_busy_fingerprint(), int(time.monotonic() // 2)) if rooms_on else (),
        )
        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            cache_key,
            fp,
            lambda: _build_remote_config_payload(
                notice_override=notice_override,
                world_profile_slug=world_profile_slug,
                profile_default_server_list_id=profile_default_server_list_id,
                branding_bundle=branding_bundle,
                moderation_bundle=mod_eff,
            ).model_dump(mode="json"),
        )
        return _serve_serialized_json(
            request,
            raw_bytes,
            gz_bytes,
            etag,
            cache_control="no-store" if no_store else "public, max-age=30",
        )

    @app.get("/api/v1/config.json")
    async def get_config(request: Request) -> Response:
        return _serve_cached_config(request, cache_key="config.json")

    def _serve_cached_bootstrap(
        request: Request,
        *,
        cache_key: str,
        notice_override: str = "",
        world_profile_slug: str = "",
        profile_default_server_list_id: str = "",
        branding_bundle: dict[str, Any] | None = None,
        moderation_bundle: dict[str, Any] | None = None,
        protocol_version: int = PROTOCOL_VERSION,
    ) -> Response:
        s = runtime.settings
        rooms_on = s.enableWebRemoteRooms
        if moderation_bundle is None:
            _, mod_eff = resolve_effective_moderation(runtime.global_moderation)
        else:
            mod_eff = moderation_bundle
        maint = runtime.get_effective_maintenance()
        mod_policy = mod_eff.get("policy") or {}
        no_store = bool(rooms_on or mod_policy.get("worldShutdown") or maint.get("active"))
        cat_obj = runtime.catalog_manager.catalog
        idx_obj = runtime.server_list_manager.index
        cfg_rev = runtime.compute_config_revision()
        is_v2 = protocol_version == V2_PROTOCOL_VERSION
        fp = (
            protocol_version,
            float(s.roomV2LongPollSeconds) if is_v2 else 0.0,
            cfg_rev,
            world_profile_slug,
            notice_override,
            profile_default_server_list_id,
            id(cat_obj),
            getattr(cat_obj, "revision", 0),
            getattr(cat_obj, "updatedAt", ""),
            id(idx_obj),
            getattr(idx_obj, "revision", 0),
            getattr(idx_obj, "updatedAt", ""),
            (runtime.room_manager.config_busy_fingerprint(), int(time.monotonic() // 2)) if rooms_on else (),
        )

        def _build_bootstrap_dict() -> dict[str, Any]:
            cfg_dump = _build_remote_config_payload(
                notice_override=notice_override,
                world_profile_slug=world_profile_slug,
                profile_default_server_list_id=profile_default_server_list_id,
                branding_bundle=branding_bundle,
                moderation_bundle=mod_eff,
            ).model_dump(mode="json")
            cat_dump = cat_obj.model_dump(mode="json")
            idx_dump = idx_obj.model_dump(mode="json")
            if is_v2:
                return {
                    "protocolVersion": V2_PROTOCOL_VERSION,
                    "v2StreamEnabled": True,
                    "v2LongPollSeconds": float(s.roomV2LongPollSeconds),
                    "config": cfg_dump,
                    "catalog": cat_dump,
                    "serverListsIndex": idx_dump,
                }
            return {
                "protocolVersion": PROTOCOL_VERSION,
                "config": cfg_dump,
                "catalog": cat_dump,
                "serverListsIndex": idx_dump,
            }

        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            cache_key,
            fp,
            _build_bootstrap_dict,
        )
        return _serve_serialized_json(
            request,
            raw_bytes,
            gz_bytes,
            etag,
            cache_control="no-store" if no_store else "public, max-age=30",
        )

    @app.get("/api/v1/bootstrap.json")
    async def get_bootstrap(request: Request) -> Response:
        return _serve_cached_bootstrap(request, cache_key="bootstrap.json")

    @app.get("/api/v2/bootstrap.json")
    async def get_v2_bootstrap(request: Request) -> Response:
        return _serve_cached_bootstrap(
            request,
            cache_key="v2:bootstrap.json",
            protocol_version=V2_PROTOCOL_VERSION,
        )

    def _serve_serialized_json(
        request: Request,
        raw_bytes: bytes,
        gzip_bytes: bytes | None,
        etag: str,
        *,
        cache_control: str,
    ) -> Response:
        headers = {"Cache-Control": cache_control, "ETag": etag, "Vary": "Accept-Encoding"}
        if matches_if_none_match(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers=headers)
        accept_enc = (request.headers.get("accept-encoding") or "").lower()
        if gzip_bytes is not None and "gzip" in accept_enc:
            headers["Content-Encoding"] = "gzip"
            return Response(content=gzip_bytes, media_type="application/json", headers=headers)
        return Response(content=raw_bytes, media_type="application/json", headers=headers)

    @app.get("/api/v1/catalog.json")
    async def get_catalog(request: Request) -> Response:
        cat_obj = runtime.catalog_manager.catalog
        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            "catalog.json",
            (id(cat_obj), getattr(cat_obj, "revision", 0), getattr(cat_obj, "updatedAt", "")),
            lambda: cat_obj.model_dump(mode="json"),
        )
        return _serve_serialized_json(request, raw_bytes, gz_bytes, etag, cache_control="public, max-age=30")

    @app.get("/api/v1/server-lists/index.json")
    async def get_server_lists_index(request: Request) -> Response:
        idx_obj = runtime.server_list_manager.index
        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            "server-lists/index.json",
            (id(idx_obj), getattr(idx_obj, "revision", 0), getattr(idx_obj, "updatedAt", "")),
            lambda: idx_obj.model_dump(mode="json"),
        )
        return _serve_serialized_json(request, raw_bytes, gz_bytes, etag, cache_control="public, max-age=30")

    @app.get("/api/v1/server-lists/search-index.json")
    async def get_server_lists_search_index(request: Request) -> Response:
        si_obj = runtime.server_list_manager.search_index
        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            "server-lists/search-index.json",
            (id(si_obj), getattr(si_obj, "revision", 0), getattr(si_obj, "totalItems", 0)),
            lambda: si_obj.model_dump(mode="json"),
        )
        return _serve_serialized_json(request, raw_bytes, gz_bytes, etag, cache_control="public, max-age=30")

    @app.get("/api/v1/server-lists/catalog")
    async def get_server_lists_web_catalog(
        listId: str = Query(default="all", max_length=64),
        q: str = Query(default="", max_length=120),
        page: int = Query(default=0, ge=0, le=5000),
        limit: int = Query(default=36, ge=1, le=100),
        status: Literal["all", "passed", "failed", "waiting"] = Query(default="all"),
    ) -> JSONResponse:
        return JSONResponse(
            content=runtime.server_list_manager.get_web_catalog_page(
                list_id=listId,
                query=q,
                page=page,
                page_size=limit,
                status_filter=status,
            ),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/server-lists/validation-status")
    async def get_server_lists_validation_status(
        listId: str = Query(default="all", max_length=64),
    ) -> JSONResponse:
        return JSONResponse(
            content=runtime.catalog_validator.get_summary(list_id=listId),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/server-lists/p/{page}.json")
    async def get_server_lists_page(page: int, request: Request) -> Response:
        if page < 0 or page >= MAX_SERVER_LIST_PAGES:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Server list page {page} is out of valid range 0..{MAX_SERVER_LIST_PAGES - 1}.",
                details={"page": page},
            )
        idx_obj = runtime.server_list_manager.index
        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            f"server-lists/p/{page}.json",
            (page, id(idx_obj), getattr(idx_obj, "revision", 0), getattr(idx_obj, "updatedAt", "")),
            lambda: runtime.server_list_manager.get_page(page).model_dump(mode="json"),
        )
        return _serve_serialized_json(request, raw_bytes, gz_bytes, etag, cache_control="public, max-age=30")

    @app.api_route("/api/v1/s/{platform}/{slot}", methods=["GET", "HEAD"])
    async def resolve_server_list_media(
        platform: str,
        slot: int,
        request: Request,
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
        audioLang: str = Query(default="auto", max_length=16),
    ):
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )
        if slot < 0 or slot >= MAX_SERVER_LIST_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Server list slot {slot} is out of valid range 0..{MAX_SERVER_LIST_SLOTS - 1}.",
                details={"slot": slot},
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")

        target = runtime.server_list_manager.get_slot(slot)
        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Server list slot {slot} is not assigned to any active item.",
                details={"slot": slot},
            )

        typed_platform: Platform = platform  # type: ignore[assignment]
        is_direct_server_stream = any(
            marker in target.sourceUrl
            for marker in ("/Videos/", "/Audio/", "/Items/", "/library/parts/", "/rest/stream")
        )
        list_kind = next(
            (s.kind for s in runtime.server_list_sources if s.id == target.listId),
            "",
        )
        return await _resolve_and_respond_media(
            runtime,
            request,
            source_url=target.sourceUrl,
            title=target.title,
            media_type=target.mediaType,
            platform=typed_platform,
            mode=mode,
            audio_lang=audioLang,
            direct_passthrough=is_direct_server_stream,
            jellyfin_base_url=target.jellyfinBaseUrl,
            jellyfin_item_id=target.jellyfinItemId,
            jellyfin_api_key=target.jellyfinApiKey,
            media_source=target.mediaSource,
            server_list_kind=list_kind,
        )

    @app.api_route("/api/v1/m/{platform}/{slot}", methods=["GET", "HEAD"])
    async def resolve_slot_media(
        platform: str,
        slot: int,
        request: Request,
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
        audioLang: str = Query(default="auto", max_length=16),
    ):
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )
        if slot < 0 or slot >= MAX_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Slot {slot} is out of valid range 0..{MAX_SLOTS - 1}.",
                details={"slot": slot},
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")

        target = runtime.catalog_manager.get_slot(slot)
        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Slot {slot} is not assigned to any active playlist item.",
                details={"slot": slot},
            )

        typed_platform: Platform = platform  # type: ignore[assignment]
        if request.method == "GET":
            runtime.increment_community_play_count(target.sourceUrl)
        return await _resolve_and_respond_media(
            runtime,
            request,
            source_url=target.sourceUrl,
            title=target.title,
            media_type=target.mediaType,
            platform=typed_platform,
            mode=mode,
            audio_lang=audioLang,
            jellyfin_base_url=target.jellyfinBaseUrl,
            jellyfin_item_id=target.jellyfinItemId,
            jellyfin_api_key=target.jellyfinApiKey,
            media_source=target.mediaSource,
        )

    # ------------------------------------------------------------------
    # Thumbnails (v1.3): SSRF-safe <=512x512 JPEG proxy
    # ------------------------------------------------------------------

    @app.get("/api/v1/thumb/{slot}.jpg")
    async def get_catalog_thumbnail(slot: int, request: Request) -> Response:
        t0 = time.monotonic()
        if slot < 0 or slot >= MAX_SLOTS:
            return _error_response(404, "SLOT_NOT_FOUND", f"Slot {slot} is out of valid range 0..{MAX_SLOTS - 1}.")
        target = runtime.catalog_manager.get_slot(slot)
        if target is None or not target.thumbnailUrl:
            return _error_response(404, "SLOT_NOT_FOUND", f"No thumbnail available for catalog slot {slot}.")
        try:
            res = await runtime.thumbnail_proxy.fetch_thumbnail(
                target.thumbnailUrl,
                runtime.settings,
                extra_headers={"X-Emby-Token": target.jellyfinApiKey} if target.jellyfinApiKey else None,
            )
        except ThumbnailError as exc:
            code: ErrorCode = "INVALID_URL" if exc.status_code in (400, 413, 415) else "UPSTREAM_UNAVAILABLE"
            redacted_th = redact_secrets(str(exc), runtime.settings) or "Thumbnail fetch failed."
            runtime.telemetry.record_error(
                source="thumbnail",
                status_code=exc.status_code,
                upstream_status=getattr(exc, "upstream_status", 0),
                message=redacted_th,
                url_or_host=target.thumbnailUrl,
                route=request.url.path,
                method=request.method,
                platform="",
                error_type=type(exc).__name__,
                detail=redacted_th,
                duration_ms=_elapsed_ms(t0),
            )
            return _error_response(exc.status_code, code, str(exc))
        headers = {
            "Cache-Control": "public, max-age=3600",
            "ETag": res.etag,
            "X-Content-Type-Options": "nosniff",
        }
        if matches_if_none_match(request.headers.get("if-none-match"), res.etag):
            return Response(status_code=304, headers=headers)
        return Response(
            content=res.data,
            media_type=res.content_type,
            headers=headers,
        )

    @app.get("/api/v1/server-lists/thumb/{slot}.jpg")
    async def get_server_list_thumbnail(slot: int, request: Request) -> Response:
        t0 = time.monotonic()
        if slot < 0 or slot >= MAX_SERVER_LIST_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Server list slot {slot} is out of valid range 0..{MAX_SERVER_LIST_SLOTS - 1}.",
            )
        target = runtime.server_list_manager.get_slot(slot)
        if target is None or not target.thumbnailUrl:
            return _error_response(404, "SLOT_NOT_FOUND", f"No thumbnail available for server-list slot {slot}.")
        try:
            res = await runtime.thumbnail_proxy.fetch_thumbnail(
                target.thumbnailUrl,
                runtime.settings,
                extra_headers={"X-Emby-Token": target.jellyfinApiKey} if target.jellyfinApiKey else None,
            )
        except ThumbnailError as exc:
            code: ErrorCode = "INVALID_URL" if exc.status_code in (400, 413, 415) else "UPSTREAM_UNAVAILABLE"
            redacted_th = redact_secrets(str(exc), runtime.settings) or "Thumbnail fetch failed."
            runtime.telemetry.record_error(
                source="thumbnail",
                status_code=exc.status_code,
                upstream_status=getattr(exc, "upstream_status", 0),
                message=redacted_th,
                url_or_host=target.thumbnailUrl,
                route=request.url.path,
                method=request.method,
                platform="",
                error_type=type(exc).__name__,
                detail=redacted_th,
                duration_ms=_elapsed_ms(t0),
            )
            return _error_response(exc.status_code, code, str(exc))
        headers = {
            "Cache-Control": "public, max-age=3600",
            "ETag": res.etag,
            "X-Content-Type-Options": "nosniff",
        }
        if matches_if_none_match(request.headers.get("if-none-match"), res.etag):
            return Response(status_code=304, headers=headers)
        return Response(
            content=res.data,
            media_type=res.content_type,
            headers=headers,
        )

    @app.get("/api/v1/dyn/thumb/{slot}.jpg")
    async def get_dynamic_slot_thumbnail(slot: int, request: Request) -> Response:
        t0 = time.monotonic()
        if slot < 0 or slot >= MAX_DYNAMIC_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Dynamic slot {slot} is out of valid range 0..{MAX_DYNAMIC_SLOTS - 1}.",
            )
        try:
            target = runtime.room_manager.get_dynamic_slot(slot)
        except RoomSlotNotFoundError:
            target = None
        if target is None or not target.thumbnail_url:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"No thumbnail available for dynamic slot {slot}.",
            )
        jf_token = _resolve_jellyfin_token_for_thumbnail(
            target.source_url,
            target.thumbnail_url,
            runtime.server_list_sources,
        )
        try:
            res = await runtime.thumbnail_proxy.fetch_thumbnail(
                target.thumbnail_url,
                runtime.settings,
                extra_headers={"X-Emby-Token": jf_token} if jf_token else None,
            )
        except ThumbnailError as exc:
            code: ErrorCode = "INVALID_URL" if exc.status_code in (400, 413, 415) else "UPSTREAM_UNAVAILABLE"
            redacted_th = redact_secrets(str(exc), runtime.settings) or "Thumbnail fetch failed."
            runtime.telemetry.record_error(
                source="thumbnail",
                status_code=exc.status_code,
                upstream_status=getattr(exc, "upstream_status", 0),
                message=redacted_th,
                url_or_host=target.thumbnail_url,
                route=request.url.path,
                method=request.method,
                platform="",
                error_type=type(exc).__name__,
                detail=redacted_th,
                duration_ms=_elapsed_ms(t0),
            )
            return _error_response(exc.status_code, code, str(exc))
        headers = {
            "Cache-Control": "public, max-age=3600",
            "ETag": res.etag,
            "X-Content-Type-Options": "nosniff",
        }
        if matches_if_none_match(request.headers.get("if-none-match"), res.etag):
            return Response(status_code=304, headers=headers)
        return Response(
            content=res.data,
            media_type=res.content_type,
            headers=headers,
        )

    # ------------------------------------------------------------------
    # Subtitles (v1.5): Compact JSON cues (<=2500 cues, <=180KB)
    # ------------------------------------------------------------------

    async def _resolve_slot_subtitles(
        *,
        source_url: str,
        eff_lang: str,
        cache_key: str,
        jellyfin_api_key: str = "",
        jellyfin_item_id: str = "",
        title: str = "",
        artist: str = "",
        duration: float = 0.0,
        media_type: str = "",
        explicit_subtitle_url: str = "",
        item_subtitle_url: str = "",
    ) -> dict[str, Any]:
        explicit_sidecar = explicit_subtitle_url.strip()
        item_sidecar = item_subtitle_url.strip()

        if explicit_sidecar:
            try:
                return await runtime.subtitle_manager.extract_from_sidecar_url(
                    explicit_sidecar,
                    runtime.settings,
                    preferred_lang=eff_lang,
                    label=title,
                    source="sidecar",
                )
            except SubtitleError as exc:
                if exc.status_code in (400, 413):
                    raise

        if item_sidecar and not jellyfin_item_id:
            try:
                return await runtime.subtitle_manager.extract_from_sidecar_url(
                    item_sidecar,
                    runtime.settings,
                    preferred_lang=eff_lang,
                    label=title,
                    source="sidecar",
                )
            except SubtitleError as exc:
                if exc.status_code in (400, 413):
                    raise

        try:
            return await runtime.subtitle_manager.get_subtitles_for_url(
                source_url,
                preferred_lang=eff_lang,
                settings=runtime.settings,
                cache_key=cache_key,
                jellyfin_api_key=jellyfin_api_key,
                title=title,
                artist=artist,
                duration=duration,
                media_type=media_type,
            )
        except SubtitleError as exc:
            if exc.status_code not in (400, 413) and item_sidecar and jellyfin_item_id:
                return await runtime.subtitle_manager.extract_from_sidecar_url(
                    item_sidecar,
                    runtime.settings,
                    preferred_lang=eff_lang,
                    label=title,
                    source="sidecar",
                )
            raise

    @app.get("/api/v1/subs/{slot}.json")
    async def get_catalog_subtitles(
        slot: int,
        lang: str = Query(default="auto", max_length=16),
        subtitleUrl: str = Query(default="", max_length=2048),
    ) -> JSONResponse:
        if not runtime.settings.enableSubtitles:
            return _error_response(403, "INVALID_URL", "Subtitles are disabled on this server.")
        if slot < 0 or slot >= MAX_SLOTS:
            return _error_response(404, "SLOT_NOT_FOUND", f"Slot {slot} is out of valid range 0..{MAX_SLOTS - 1}.")
        target = runtime.catalog_manager.get_slot(slot)
        if target is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"Slot {slot} is not assigned.")
        eff_lang = lang if lang and lang != "auto" else runtime.settings.preferredAudioLang
        try:
            payload = await _resolve_slot_subtitles(
                source_url=target.sourceUrl,
                eff_lang=eff_lang,
                cache_key=f"cat:{slot}:{target.sourceId}",
                jellyfin_api_key=target.jellyfinApiKey,
                jellyfin_item_id=target.jellyfinItemId,
                title=target.title,
                artist=target.artist,
                duration=target.duration,
                media_type=target.mediaType,
                explicit_subtitle_url=subtitleUrl,
                item_subtitle_url=target.subtitleUrl,
            )
        except SubtitleError as exc:
            code: ErrorCode = (
                "SLOT_NOT_FOUND"
                if exc.status_code == 404
                else ("INVALID_URL" if exc.status_code in (400, 413) else "UPSTREAM_UNAVAILABLE")
            )
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(content=payload, headers={"Cache-Control": "public, max-age=1800"})

    @app.get("/api/v1/server-lists/subs/{slot}.json")
    async def get_server_list_subtitles(
        slot: int,
        lang: str = Query(default="auto", max_length=16),
        subtitleUrl: str = Query(default="", max_length=2048),
    ) -> JSONResponse:
        if not runtime.settings.enableSubtitles:
            return _error_response(403, "INVALID_URL", "Subtitles are disabled on this server.")
        if slot < 0 or slot >= MAX_SERVER_LIST_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Server list slot {slot} is out of valid range 0..{MAX_SERVER_LIST_SLOTS - 1}.",
            )
        target = runtime.server_list_manager.get_slot(slot)
        if target is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"Server list slot {slot} is not assigned.")
        eff_lang = lang if lang and lang != "auto" else runtime.settings.preferredAudioLang
        try:
            payload = await _resolve_slot_subtitles(
                source_url=target.sourceUrl,
                eff_lang=eff_lang,
                cache_key=f"sl:{slot}:{target.listId}:{target.jellyfinItemId}",
                jellyfin_api_key=target.jellyfinApiKey,
                jellyfin_item_id=target.jellyfinItemId,
                title=target.title,
                artist=target.subtitle if target.mediaType == "audio" else "",
                duration=target.duration,
                media_type=target.mediaType,
                explicit_subtitle_url=subtitleUrl,
                item_subtitle_url=target.subtitleUrl,
            )
        except SubtitleError as exc:
            code: ErrorCode = (
                "SLOT_NOT_FOUND"
                if exc.status_code == 404
                else ("INVALID_URL" if exc.status_code in (400, 413) else "UPSTREAM_UNAVAILABLE")
            )
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(content=payload, headers={"Cache-Control": "public, max-age=1800"})

    @app.get("/api/v1/dyn/subs/{slot}.json")
    async def get_dynamic_slot_subtitles(
        slot: int,
        lang: str = Query(default="auto", max_length=16),
        subtitleUrl: str = Query(default="", max_length=2048),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableSubtitles:
            return _error_response(403, "INVALID_URL", "Subtitles are disabled on this server.")
        if slot < 0 or slot >= MAX_DYNAMIC_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Dynamic slot {slot} is out of valid range 0..{MAX_DYNAMIC_SLOTS - 1}.",
                details={"slot": slot},
            )
        try:
            target = runtime.room_manager.get_dynamic_slot(slot)
        except (RoomNotFoundError, RoomSlotNotFoundError) as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Dynamic slot {slot} is not assigned.",
                details={"slot": slot},
            )
        eff_lang = lang if lang and lang != "auto" else runtime.settings.preferredAudioLang
        try:
            payload = await _resolve_slot_subtitles(
                source_url=target.source_url,
                eff_lang=eff_lang,
                cache_key=f"dyn:{slot}:{target.room}:{target.seq}",
                title=target.title,
                artist=target.artist,
                duration=target.duration,
                media_type=target.media_type,
                explicit_subtitle_url=subtitleUrl,
            )
        except SubtitleError as exc:
            code: ErrorCode = (
                "SLOT_NOT_FOUND"
                if exc.status_code == 404
                else ("INVALID_URL" if exc.status_code in (400, 413) else "UPSTREAM_UNAVAILABLE")
            )
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------
    # Spotify Public Metadata Bridge (v1.8): DRM-free track/album/playlist matching
    # ------------------------------------------------------------------

    @app.post("/api/v1/spotify/resolve")
    async def resolve_spotify_metadata(body: SpotifyResolveRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableSpotifyBridge:
            return _error_response(403, "INVALID_URL", "Spotify metadata bridge is disabled on this server.")
        client_ip = _get_client_ip(request)
        if not runtime.search_rate_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Spotify resolve rate limit exceeded. Please retry shortly.")
        try:
            payload = await runtime.spotify_bridge.resolve_url(
                body.url,
                search_service=runtime.search_service,
                settings=runtime.settings,
            )
        except SpotifyBridgeError as exc:
            code: ErrorCode = "INVALID_URL" if exc.status_code == 400 else "UPSTREAM_UNAVAILABLE"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------
    # Playlist Import (v1.9): YouTube Playlists & SoundCloud Sets
    # ------------------------------------------------------------------

    @app.post("/api/v1/playlist/resolve")
    async def resolve_playlist_tracks(body: PlaylistResolveRequest, request: Request) -> JSONResponse:
        client_ip = _get_client_ip(request)
        if not runtime.search_rate_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Playlist resolve rate limit exceeded. Please retry shortly.")

        raw_url = (body.url or "").strip()
        raw_m3u = (body.m3uText or body.playlistText or "").strip()
        if not raw_url and not raw_m3u:
            return _error_response(400, "INVALID_URL", "Either 'url' or 'm3uText' must be provided.")

        validated_url = ""
        if raw_url:
            try:
                validated_url = await validate_external_url_async(
                    raw_url,
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                    allow_live_schemes=True,
                )
            except UnsafeUrlError as exc:
                return _error_response(400, "INVALID_URL", str(exc))

        allow_fp = ",".join(sorted(d.strip().lower() for d in runtime.settings.allowedDomains if d.strip()))
        block_fp = ",".join(sorted(d.strip().lower() for d in runtime.settings.blockedDomains if d.strip()))
        if raw_m3u:
            m3u_hash = hashlib.sha256(raw_m3u.encode("utf-8")).hexdigest()
            cache_key = f"m3u:{m3u_hash}|base:{validated_url}|A:{allow_fp}|B:{block_fp}"
        else:
            cache_key = f"{validated_url}|A:{allow_fp}|B:{block_fp}"

        now_mono = time.monotonic()
        expired_keys = [k for k, (exp, _) in runtime._playlist_cache.items() if exp <= now_mono]
        for k in expired_keys:
            runtime._playlist_cache.pop(k, None)

        cached = runtime._playlist_cache.get(cache_key)
        if cached is not None and cached[0] > now_mono:
            runtime._playlist_cache.move_to_end(cache_key)
            return JSONResponse(content=cached[1], headers={"Cache-Control": "no-store"})

        is_wrapper_or_m3u_url = bool(
            validated_url
            and (
                is_m3u_playlist_url(validated_url)
                or is_playlist_wrapper_url(validated_url)
                or (urlparse(validated_url).path or "").lower().endswith(".m3u8")
            )
        )
        max_items = MAX_M3U_RESOLVE_ITEMS if (raw_m3u or is_wrapper_or_m3u_url) else MAX_PLAYLIST_RESOLVE_ITEMS
        detected_fmt = detect_playlist_format(validated_url, raw_m3u)

        try:
            if raw_m3u:
                if detected_fmt in ("pls", "xspf", "asx"):
                    from .models import PlaylistEntrySource

                    try:
                        parsed_wrapper = parse_playlist_catalog(
                            raw_m3u,
                            url_or_ct=validated_url,
                            audio_extensions=runtime.settings.defaults.audioExtensions,
                            max_items=max_items,
                            allow_live_schemes=True,
                            base_url=validated_url,
                            resolve_dns=runtime.resolver._resolve_dns,
                            dns_resolver=runtime.resolver._dns_resolver,
                            allowed_domains=runtime.settings.allowedDomains or None,
                            blocked_domains=runtime.settings.blockedDomains or None,
                        )
                    except ValueError as exc:
                        return _error_response(400, "INVALID_URL", str(exc))
                    entries = [
                        PlaylistEntrySource(
                            url=e.url,
                            title=e.title,
                            artist=e.subtitle,
                            duration=e.duration,
                            mediaType=e.mediaType,
                            preferredBackend=e.preferredBackend,
                            thumbnailUrl=e.thumbnailUrl,
                            hasSubtitles=e.hasSubtitles,
                        )
                        for e in parsed_wrapper
                    ]
                else:
                    entries = await runtime.resolver.expand_m3u_playlist_text(
                        raw_m3u,
                        runtime.settings,
                        base_url=validated_url,
                        max_items=max_items,
                    )
            else:
                entries = await runtime.resolver.expand_playlist(
                    validated_url,
                    runtime.settings,
                    max_items=max_items,
                )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))
        except ExtractionError as exc:
            return _error_response(502, "EXTRACTION_FAILED", str(exc))

        tracks = []
        for entry in entries[:max_items]:
            dur = round(float(entry.duration or 0.0), 2)
            grp = (entry.artist or "").strip()
            tracks.append(
                {
                    "url": entry.url,
                    "title": entry.title,
                    "artist": entry.artist,
                    "channelGroup": grp,
                    "duration": dur,
                    "durationSeconds": dur,
                    "mediaType": entry.mediaType or "video",
                    "thumbnailUrl": entry.thumbnailUrl,
                }
            )
        if detected_fmt in ("pls", "xspf", "asx"):
            source_type = detected_fmt
        elif raw_m3u or is_m3u_playlist_url(validated_url) or (is_wrapper_or_m3u_url and len(tracks) > 1):
            source_type = "m3u"
        else:
            source_type = "playlist"
        response_payload: dict[str, Any] = {
            "ok": True,
            "url": validated_url,
            "sourceType": source_type,
            "count": len(tracks),
            "tracks": tracks,
        }
        while len(runtime._playlist_cache) >= MAX_PLAYLIST_CACHE_ENTRIES:
            runtime._playlist_cache.popitem(last=False)
        runtime._playlist_cache[cache_key] = (
            time.monotonic() + PLAYLIST_RESOLVE_CACHE_TTL_SECONDS,
            response_payload,
        )
        runtime._playlist_cache.move_to_end(cache_key)
        return JSONResponse(content=response_payload, headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------
    # Live Search (v1.4/v1.9): Jellyfin + Catalog + YouTube + Twitch + SoundCloud + Radio
    # ------------------------------------------------------------------

    @app.get("/api/v1/search")
    async def live_search(
        request: Request,
        q: str = Query(default="", max_length=200),
        source: str = Query(default="all", max_length=32),
        mediaType: str = Query(default="all", max_length=32),
        limit: int = Query(default=25, ge=1, le=50),
        status: Literal["all", "passed", "failed", "waiting"] = Query(default="all"),
    ) -> JSONResponse:
        if not runtime.settings.enablePublicSearch:
            return _error_response(403, "INVALID_URL", "Public live search is disabled on this server.")
        norm_source = LiveSearchService._normalize_source_filter(source)
        if norm_source == "radio" and not runtime.settings.enableRadioDirectory:
            return _error_response(403, "INVALID_URL", "Radio directory is disabled on this server.")
        client_ip = _get_client_ip(request)
        if not runtime.search_rate_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Search rate limit exceeded. Please retry shortly.")

        clean_q = sanitize_search_query(q)
        if not clean_q and status != "all":
            collected_rows: list[dict[str, Any]] = []
            if norm_source in ("all", "catalog", "karamoe", "jellyfin"):
                list_slice = runtime.server_list_manager.get_web_catalog_page(
                    list_id="all",
                    query="",
                    page=0,
                    page_size=limit,
                    status_filter=status,
                )
                for r in list_slice.get("items") or []:
                    if isinstance(r, dict):
                        collected_rows.append(r)
            if norm_source in ("all", "radio") and runtime.settings.enableRadioDirectory and len(collected_rows) < limit:
                for st in runtime.radio_directory.search_cached(genre="top", query="", settings=runtime.settings):
                    ann = runtime.catalog_validator.annotate_row(st)
                    if ann.get("validationStatus") == status:
                        collected_rows.append(
                            {
                                "id": f"radio:{st.get('stationUuid') or ''}"[:128],
                                "source": "radio",
                                "sourceId": "radio",
                                "sourceName": "Web Radio",
                                "title": st.get("name") or st.get("url") or "",
                                "subtitle": st.get("subtitle") or "",
                                "artist": st.get("country") or "",
                                "duration": 0.0,
                                "mediaType": "audio",
                                "itemType": "live",
                                "url": st.get("url") or "",
                                "thumbnailUrl": st.get("favicon") or "",
                                "hasThumbnail": bool(st.get("favicon")),
                                "isKaraoke": False,
                                **{k: v for k, v in ann.items() if k.startswith("validation")},
                            }
                        )
                        if len(collected_rows) >= limit:
                            break
            return JSONResponse(
                content={
                    "query": "",
                    "source": norm_source,
                    "mediaType": LiveSearchService._normalize_media_type(mediaType),
                    "cached": False,
                    "count": len(collected_rows[:limit]),
                    "results": collected_rows[:limit],
                    "warnings": [],
                },
                headers={"Cache-Control": "no-store"},
            )

        fetch_limit = min(50, max(limit * 2, 40)) if status != "all" else limit
        payload = await runtime.search_service.search(
            q,
            source=source,
            media_type=mediaType,
            limit=fetch_limit,
            settings=runtime.settings,
            server_list_sources=runtime.server_list_sources,
            cached_entries=runtime.server_list_manager.search_targets(q, limit=max(fetch_limit * 4, 100)),
            community_entries=runtime.community_entries if runtime.settings.communityEnabled else [],
            community_title=runtime.settings.communityPlaylistTitle,
        )
        data = payload.model_dump(mode="json")
        server_list_ids = {s.id for s in runtime.server_list_sources}
        results_rows: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for row in data.get("results") or []:
            if not isinstance(row, dict):
                continue
            row_src = str(row.get("source") or "").lower()
            row_sid = str(row.get("sourceId") or "")
            if (
                row_src in ("catalog", "jellyfin", "radio")
                or row_sid in server_list_ids
                or row_sid.startswith("karamoe")
            ):
                row = runtime.catalog_validator.annotate_row(row)
            u_low = str(row.get("url") or "").strip().lower()
            if u_low:
                seen_urls.add(u_low)
            results_rows.append(row)

        if (
            norm_source in ("all", "radio")
            and runtime.settings.enableRadioDirectory
            and runtime.radio_directory.station_count > 0
            and len(results_rows) < fetch_limit
        ):
            cached_radios = runtime.radio_directory.search_cached(
                genre="top",
                query=clean_q,
                settings=runtime.settings,
                limit=fetch_limit * 2 if status != "all" else fetch_limit,
            )
            for st in cached_radios:
                u_low = str(st.get("url") or "").strip().lower()
                if not u_low or u_low in seen_urls:
                    continue
                seen_urls.add(u_low)
                ann = runtime.catalog_validator.annotate_row(st)
                results_rows.append(
                    {
                        "id": f"radio:{st.get('stationUuid') or ''}"[:128],
                        "source": "radio",
                        "sourceId": "radio",
                        "sourceName": "Web Radio",
                        "title": st.get("name") or st.get("url") or "",
                        "subtitle": st.get("subtitle") or "",
                        "artist": st.get("country") or "",
                        "duration": 0.0,
                        "mediaType": "audio",
                        "itemType": "live",
                        "url": st.get("url") or "",
                        "thumbnailUrl": st.get("favicon") or "",
                        "hasThumbnail": bool(st.get("favicon")),
                        "isKaraoke": False,
                        **{k: v for k, v in ann.items() if k.startswith("validation")},
                    }
                )
                if len(results_rows) >= fetch_limit and status == "all":
                    break

        if status != "all":
            results_rows = [r for r in results_rows if r.get("validationStatus") == status]

        data["results"] = results_rows[:limit]
        data["count"] = len(data["results"])
        return JSONResponse(content=data, headers={"Cache-Control": "no-store"})

    @app.get("/api/v1/radio/stations")
    async def list_radio_stations(
        request: Request,
        genre: str = Query(default="", max_length=32),
        q: str = Query(default="", max_length=120),
        limit: int = Query(default=24, ge=1, le=50),
        page: int = Query(default=0, ge=0, le=5000),
        status: Literal["all", "passed", "failed", "waiting"] = Query(default="all"),
    ) -> JSONResponse:
        client_ip = _get_client_ip(request)
        if not runtime.radio_browse_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Radio directory rate limit exceeded. Please retry shortly.")
        has_cached_dir = runtime.radio_directory.station_count > 0
        payload = await browse_radio_stations(
            genre=genre,
            query=q,
            settings=runtime.settings,
            limit=limit,
            client=runtime._http_client,
            dns_resolver=runtime.resolver._dns_resolver,
            resolve_dns=runtime.resolver._resolve_dns,
        )
        curated_annotated = [
            runtime.catalog_validator.annotate_row(row)
            for row in (payload.get("curated") or [])
            if isinstance(row, dict)
        ]
        payload["curated"] = curated_annotated

        merged_pool: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        if has_cached_dir:
            for st in runtime.radio_directory.search_cached(genre=genre or "top", query=q, settings=runtime.settings):
                u_key = str(st.get("url") or "").strip().lower()
                if not u_key or u_key in seen_urls:
                    continue
                seen_urls.add(u_key)
                merged_pool.append(runtime.catalog_validator.annotate_row(st))
            for st in payload.get("stations") or []:
                if not isinstance(st, dict):
                    continue
                u_key = str(st.get("url") or "").strip().lower()
                if not u_key or u_key in seen_urls:
                    continue
                seen_urls.add(u_key)
                merged_pool.append(runtime.catalog_validator.annotate_row(st))
        else:
            for st in payload.get("stations") or []:
                if isinstance(st, dict):
                    merged_pool.append(runtime.catalog_validator.annotate_row(st))

        if status != "all":
            merged_pool = [st for st in merged_pool if st.get("validationStatus") == status]

        total_items = len(merged_pool)
        total_pages = math.ceil(total_items / limit) if total_items > 0 else 0
        safe_page = min(max(0, page), total_pages - 1) if total_pages > 0 else 0
        start = safe_page * limit
        payload["stations"] = merged_pool[start : start + limit]
        payload["page"] = safe_page
        payload["pageSize"] = limit
        payload["totalItems"] = total_items
        payload["totalPages"] = total_pages
        payload["statusFilter"] = status
        payload["directoryCachedCount"] = runtime.radio_directory.station_count
        payload["validationSummary"] = runtime.catalog_validator.get_summary("web-radio")
        return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})

    @app.get("/api/v1/series")
    async def list_grouped_series(
        request: Request,
        q: str = Query(default="", max_length=120),
        limit: int = Query(default=500, ge=1, le=2000),
        offset: int = Query(default=0, ge=0),
    ) -> JSONResponse:
        if not runtime.settings.enablePublicSearch:
            return _error_response(403, "INVALID_URL", "Public live search is disabled on this server.")
        client_ip = _get_client_ip(request)
        if not runtime.search_rate_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Search rate limit exceeded. Please retry shortly.")
        clean_q = sanitize_search_query(q)
        series, total_count = runtime.server_list_manager.get_grouped_series_page(
            clean_q,
            limit=limit,
            offset=offset,
        )
        has_more = (offset + len(series)) < total_count
        return JSONResponse(
            content={
                "protocolVersion": PROTOCOL_VERSION,
                "query": clean_q,
                "count": len(series),
                "totalCount": total_count,
                "offset": offset,
                "hasMore": has_more,
                "series": series,
            },
            headers={"Cache-Control": "no-store"},
        )

    # ------------------------------------------------------------------
    # Web-Remote Rooms (v1.4/v1.7): 512 isolated channels + 512 shared dynamic slots + QR codes
    # ------------------------------------------------------------------

    def _room_shutdown_error_response(room: int) -> JSONResponse | None:
        try:
            is_shut, reason = runtime.room_manager.is_room_shutdown(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        if not is_shut:
            return None
        msg = f"Room {room} is shut down by server administrator."
        if reason:
            msg = f"{msg} Reason: {reason}"
        return _error_response(
            403,
            "INVALID_URL",
            msg,
            details={"roomShutdown": True, "roomShutdownReason": reason},
        )

    def _extract_room_pin(request: Request, raw_pin: str = "") -> str:
        return (
            (raw_pin or "").strip()
            or (request.headers.get("x-vrvideo-room-pin") or "").strip()
            or (request.headers.get("x-room-pin") or "").strip()
        )

    async def _extract_delete_pin(request: Request, query_pin: str = "") -> str:
        eff = _extract_room_pin(request, query_pin)
        if eff:
            return eff
        raw = await request.body()
        if raw and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and isinstance(parsed.get("pin"), str):
                    return parsed["pin"].strip()
            except ValueError:
                pass
        return ""

    def _compute_world_state_fp(room_id: int, st: dict[str, Any]) -> tuple[Any, ...]:
        """Fingerprint of fields actually consumed by VRChat worlds (excludes browser activeListeners)."""
        meta_revs = st.get("metaRevs") or {}
        items = st.get("items") or ()
        item_sigs = tuple(
            (
                it.get("slot"),
                it.get("dynSlot"),
                it.get("seq"),
                it.get("playNow"),
                it.get("playbackStatus"),
                it.get("votes"),
                it.get("pitchSemitones"),
                it.get("playbackSpeed"),
                it.get("vocalReduce"),
                it.get("pinTag"),
            )
            for it in items
            if isinstance(it, dict)
        )
        return (
            room_id,
            st.get("revision"),
            st.get("pinProtected"),
            st.get("hostOnlyControl"),
            st.get("eventSyncEnabled"),
            st.get("upvoteQueueEnabled"),
            st.get("eventStartedAtUnix"),
            st.get("brandingMode"),
            st.get("brandingLayout"),
            st.get("brandingVersion"),
            st.get("brandingSeq"),
            st.get("brandingPinTag"),
            st.get("venueMode"),
            st.get("brandColorA"),
            st.get("brandColorB"),
            st.get("brandColorSurface"),
            st.get("eventTitle"),
            st.get("eventTicker"),
            st.get("brandingFxPacked"),
            st.get("brandingExtrasPacked"),
            st.get("brandDropSeq"),
            st.get("displaySeq"),
            st.get("displayPinTag"),
            st.get("moderationSeq"),
            st.get("moderationPinTag"),
            st.get("roomBroadcastSeq"),
            st.get("roomShutdown"),
            st.get("roomShutdownReason"),
            st.get("reactionSeq"),
            st.get("reactionPinTag"),
            st.get("cueSeq"),
            st.get("cuePinTag"),
            st.get("transportSeq"),
            st.get("transportPinTag"),
            st.get("transportPaused"),
            st.get("transportPositionSec"),
            st.get("transportUpdatedAtUnix"),
            st.get("transportSeekSeq"),
            st.get("transportVolume"),
            st.get("programMixerEnabled"),
            st.get("programMixerUrl"),
            bool(st.get("maintenanceActive")),
            st.get("maintenanceMessage"),
            (
                meta_revs.get("configRev"),
                meta_revs.get("catalogRev"),
                meta_revs.get("serverListsRev"),
                meta_revs.get("moderationRev"),
            ),
            item_sigs,
        )

    @app.get("/api/v1/rooms/{room}/state.json")
    async def get_room_state(
        room: int,
        request: Request,
        peek: bool = Query(default=False),
        wait: float | None = Query(default=None, ge=0.0, le=4.2),
    ) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        runtime.sync_room_auto_dj_defaults()
        now_mono = time.monotonic()
        try:
            was_connected = False if peek else runtime.room_manager.is_room_connected(room)
            state = runtime.get_room_state(room, mark_polled=not peek)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        if not peek and not was_connected and state.get("autoDjActive") and not state.get("items"):
            runtime.schedule_connect_auto_dj_kickoff(room)

        if not peek:
            world_fp = _compute_world_state_fp(room, state)
            prev_fp = runtime._room_last_world_fp.get(room)
            prev_poll = runtime._room_last_owner_poll_mono.get(room)
            runtime._room_last_owner_poll_mono[room] = now_mono

            # If an older waiter is still open for this room, wake it so sockets never accumulate
            old_waiter = runtime._room_long_poll_waiters.get(room)
            if old_waiter is not None:
                old_waiter.set()

            if wait is not None:
                effective_wait = float(wait)
            elif runtime.enable_room_long_poll:
                effective_wait = float(runtime.settings.roomLongPollSeconds)
            else:
                effective_wait = 0.0

            is_recent_poller = (
                prev_poll is not None and (now_mono - prev_poll) <= LONG_POLL_RECENT_WINDOW_SECONDS
            )
            should_hold = (
                effective_wait > 0.0
                and prev_fp is not None
                and world_fp == prev_fp
                and is_recent_poller
                and not runtime._sse_shutdown
                and runtime._long_poll_active < MAX_CONCURRENT_LONG_POLLS
            )
            if should_hold:
                wait_started = time.monotonic()
                waiter = asyncio.Event()
                runtime._room_long_poll_waiters[room] = waiter
                runtime._long_poll_active += 1
                runtime._long_poll_total += 1
                woke_by_event = False
                try:
                    shutdown_ev = runtime._long_poll_shutdown_event
                    if shutdown_ev is not None and not shutdown_ev.is_set():
                        w_task = asyncio.create_task(waiter.wait())
                        s_task = asyncio.create_task(shutdown_ev.wait())
                        try:
                            done, pending = await asyncio.wait(
                                {w_task, s_task},
                                timeout=effective_wait,
                                return_when=asyncio.FIRST_COMPLETED,
                            )
                            for p in pending:
                                p.cancel()
                            if pending:
                                await asyncio.gather(*pending, return_exceptions=True)
                            woke_by_event = w_task in done and waiter.is_set()
                        except BaseException:
                            w_task.cancel()
                            s_task.cancel()
                            raise
                    else:
                        try:
                            await asyncio.wait_for(waiter.wait(), timeout=effective_wait)
                            woke_by_event = waiter.is_set()
                        except asyncio.TimeoutError:
                            woke_by_event = False

                    is_still_current = runtime._room_long_poll_waiters.get(room) is waiter
                    if woke_by_event and is_still_current and not runtime._sse_shutdown:
                        if LONG_POLL_COALESCE_SECONDS > 0.0:
                            await asyncio.sleep(LONG_POLL_COALESCE_SECONDS)
                        runtime._long_poll_wakeups += 1
                    elif not is_still_current:
                        # Replaced by a newer poll on the same room; return immediately
                        pass
                    else:
                        runtime._long_poll_timeouts += 1
                finally:
                    if runtime._room_long_poll_waiters.get(room) is waiter:
                        runtime._room_long_poll_waiters.pop(room, None)
                    runtime._long_poll_active = max(0, runtime._long_poll_active - 1)
                    waited_ms = max(0.0, (time.monotonic() - wait_started) * 1000.0)
                    runtime._long_poll_wait_ms_sum += waited_ms
                    request.scope["_vrvideo_long_poll_wait_ms"] = waited_ms

                state = runtime.get_room_state(room, mark_polled=True)
                world_fp = _compute_world_state_fp(room, state)

            runtime._room_last_world_fp[room] = world_fp

        poll_obj = state.get("activePoll")
        meta_revs = state.get("metaRevs") or {}
        fp = (
            room,
            state.get("revision"),
            state.get("updatedAt"),
            state.get("activeItemSeq"),
            state.get("latestReactionSeq"),
            state.get("reactionSeq"),
            state.get("reactionPinTag"),
            state.get("cueSeq"),
            state.get("cuePinTag"),
            state.get("transportSeq"),
            state.get("transportPinTag"),
            state.get("displayPinTag"),
            state.get("moderationPinTag"),
            state.get("brandingPinTag"),
            state.get("transportPaused"),
            state.get("transportPositionSec"),
            state.get("transportUpdatedAtUnix"),
            state.get("transportSeekSeq"),
            state.get("transportVolume"),
            state.get("activeListeners"),
            state.get("voteSkipThreshold"),
            state.get("repeatQueue"),
            state.get("discordNotifyNowPlaying"),
            len(state.get("savedSetlists") or ()),
            (poll_obj.get("id"), poll_obj.get("totalVotes")) if isinstance(poll_obj, dict) else None,
            state.get("reactionsEnabled"),
            state.get("roomShutdown"),
            state.get("roomShutdownReason"),
            state.get("autoDjEnabled"),
            state.get("autoDjUrl"),
            state.get("autoDjTitle"),
            state.get("programMixerEnabled"),
            state.get("programMixerUrl"),
            state.get("brandingVersion"),
            state.get("brandingMode"),
            state.get("brandingSeq"),
            state.get("brandColorSurface"),
            state.get("brandingFxPacked"),
            state.get("brandingExtrasPacked"),
            state.get("brandDropSeq"),
            state.get("brandDropKind"),
            state.get("brandingMediaType"),
            state.get("hasStingerJingle"),
            tuple(state.get("sceneLayerLabels") or ()),
            json.dumps(state.get("brandingStudio") or {}, sort_keys=True, separators=(",", ":")),
            bool(state.get("maintenanceActive")),
            state.get("maintenanceMessage"),
            state.get("maintenanceStartedAtUnix"),
            state.get("maintenanceExpiresAtUnix"),
            (
                meta_revs.get("configRev"),
                meta_revs.get("catalogRev"),
                meta_revs.get("serverListsRev"),
                meta_revs.get("moderationRev"),
            ),
            len(state.get("items") or ()),
        )
        raw_bytes, gz_bytes, etag, _ = runtime.json_cache.get_or_serialize_with_gzip(
            f"rooms/{room}/state.json",
            fp,
            lambda: state,
        )
        return _serve_serialized_json(request, raw_bytes, gz_bytes, etag, cache_control="no-store")

    async def _serve_v2_room_stream(
        room: int,
        channel: str,
        is_png: bool,
        request: Request,
        peek: bool,
        wait: float | None,
    ) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        runtime.sync_room_auto_dj_defaults()
        try:
            was_connected = False if peek else runtime.room_manager.is_room_connected(room)
            state = runtime.get_room_state(room, mark_polled=not peek)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        if not peek and not was_connected and state.get("autoDjActive") and not state.get("items"):
            runtime.schedule_connect_auto_dj_kickoff(room)

        is_heartbeat = False
        if not peek:
            world_fp = _compute_world_state_fp(room, state)
            if wait is not None:
                effective_wait = float(wait)
            elif runtime.enable_room_long_poll:
                effective_wait = float(runtime.settings.roomV2LongPollSeconds)
            else:
                effective_wait = 0.0

            outcome = await runtime.v2_hub.wait_for_change(
                room,
                channel,
                world_fp,
                effective_wait=effective_wait,
            )
            if outcome.waited_ms > 0.0:
                request.scope["_vrvideo_long_poll_wait_ms"] = outcome.waited_ms

            if outcome.held:
                state = runtime.get_room_state(room, mark_polled=True)
                fresh_fp = _compute_world_state_fp(room, state)
                last_delivered_fp = runtime.v2_hub.get_last_world_fp(room)
                if outcome.woke_by_event or (
                    not runtime.v2_hub.is_shutting_down and fresh_fp != last_delivered_fp
                ):
                    runtime.v2_hub.record_delivered_fp(room, fresh_fp)
                    is_heartbeat = False
                else:
                    runtime.v2_hub.record_heartbeat(room)
                    is_heartbeat = True

        if is_png:
            if is_heartbeat:
                png_bytes = encode_v2_data_png(b"", is_heartbeat=True)
            else:
                json_bytes = serialize_v2_json_bytes(build_v2_world_payload(state))
                try:
                    png_bytes = encode_v2_data_png(json_bytes, is_heartbeat=False)
                except ValueError as exc:
                    return _error_response(500, "INTERNAL_ERROR", str(exc))
            return Response(
                content=png_bytes,
                media_type="image/png",
                headers={
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                },
            )

        if is_heartbeat:
            hb_payload = build_v2_heartbeat_payload(
                room,
                int(state.get("revision", 0) or 0),
                float(state.get("serverNowUnix", 0.0) or 0.0),
            )
            raw_json = serialize_v2_json_bytes(hb_payload)
        else:
            raw_json = serialize_v2_json_bytes(build_v2_world_payload(state))

        return Response(
            content=raw_json,
            media_type="application/json",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v2/rooms/{room}/a.json")
    async def get_v2_room_stream_a_json(
        room: int,
        request: Request,
        peek: bool = Query(default=False),
        wait: float | None = Query(default=None, ge=0.0, le=4.3),
    ) -> Response:
        return await _serve_v2_room_stream(room, "a.json", False, request, peek, wait)

    @app.get("/api/v2/rooms/{room}/a.png")
    async def get_v2_room_stream_a_png(
        room: int,
        request: Request,
        peek: bool = Query(default=False),
        wait: float | None = Query(default=None, ge=0.0, le=4.3),
    ) -> Response:
        return await _serve_v2_room_stream(room, "a.png", True, request, peek, wait)

    @app.get("/api/v2/rooms/{room}/b.json")
    async def get_v2_room_stream_b_json(
        room: int,
        request: Request,
        peek: bool = Query(default=False),
        wait: float | None = Query(default=None, ge=0.0, le=4.3),
    ) -> Response:
        return await _serve_v2_room_stream(room, "b.json", False, request, peek, wait)

    @app.get("/api/v2/rooms/{room}/b.png")
    async def get_v2_room_stream_b_png(
        room: int,
        request: Request,
        peek: bool = Query(default=False),
        wait: float | None = Query(default=None, ge=0.0, le=4.3),
    ) -> Response:
        return await _serve_v2_room_stream(room, "b.png", True, request, peek, wait)

    @app.get("/api/v1/rooms/{room}/qr.png")
    async def get_room_qr(room: int, request: Request) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        try:
            png = runtime.room_manager.get_room_qr_png(room, _get_public_base_url(request))
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        return Response(
            content=png,
            media_type="image/png",
            headers={
                "Cache-Control": "public, max-age=3600",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.post("/api/v1/rooms/{room}/enqueue")
    async def enqueue_room_item(room: int, body: RoomEnqueueRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room enqueue rate limit exceeded. Please retry shortly.")

        try:
            runtime.room_manager.validate_room_id(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        eff_pin = _extract_room_pin(request, body.pin)
        pin_ok = runtime.room_manager.verify_pin(room, eff_pin)
        if not pin_ok:
            if not runtime.room_manager.is_host_only_control(room):
                runtime.room_pin_fail_limiter.record(client_ip)
                return _error_response(403, "INVALID_URL", "Invalid room PIN.")
            if eff_pin:
                runtime.room_pin_fail_limiter.record(client_ip)
            if body.playNow:
                return _error_response(
                    403,
                    "INVALID_URL",
                    "Host mode active: guests can only add to the queue.",
                )

        enq_title = body.title
        enq_artist = body.artist
        enq_duration = body.duration
        enq_thumb = body.thumbnailUrl.strip()
        enq_thumb_from_spotify = False
        enq_has_subs = body.hasSubtitles
        raw_input_url = body.url.strip()
        spotify_bridged = False

        parsed_sp = parse_spotify_url(raw_input_url)
        if parsed_sp is not None:
            if not runtime.settings.enableSpotifyBridge:
                return _error_response(403, "INVALID_URL", "Spotify metadata bridge is disabled on this server.")
            if parsed_sp[0] != "track":
                return _error_response(
                    400,
                    "INVALID_URL",
                    "Spotify albums and playlists must be resolved via /api/v1/spotify/resolve first.",
                )
            try:
                sp_matched = await runtime.spotify_bridge.resolve_track(
                    parsed_sp[1],
                    search_service=runtime.search_service,
                    settings=runtime.settings,
                )
            except SpotifyBridgeError as exc:
                err_code: ErrorCode = "INVALID_URL" if exc.status_code == 400 else "UPSTREAM_UNAVAILABLE"
                return _error_response(exc.status_code, err_code, str(exc))
            if not sp_matched.get("matchedUrl"):
                return _error_response(
                    502,
                    "EXTRACTION_FAILED",
                    "No playable audio match found for this Spotify track.",
                )
            raw_input_url = str(sp_matched["matchedUrl"])
            enq_title = enq_title or str(sp_matched.get("title") or "")
            enq_artist = enq_artist or str(sp_matched.get("artist") or "")
            if enq_duration <= 0.0:
                enq_duration = float(sp_matched.get("duration") or 0.0)
            if not enq_thumb and sp_matched.get("thumbnailUrl"):
                enq_thumb = str(sp_matched["thumbnailUrl"]).strip()
                enq_thumb_from_spotify = True
            enq_has_subs = enq_has_subs or (
                runtime.settings.enableSubtitles and runtime.settings.enableKaraokeLyrics
            )
            spotify_bridged = True

        detected_type: MediaType
        if spotify_bridged and body.mediaType == "auto":
            detected_type = "audio"
        elif body.mediaType == "auto":
            detected_type = infer_media_type_hint(
                raw_input_url, runtime.settings.defaults.audioExtensions
            )
        else:
            detected_type = body.mediaType

        internal_url = ""
        public_url = ""
        if body.jellyfinItemId and body.sourceId and not spotify_bridged:
            resolved_jf = LiveSearchService.resolve_jellyfin_playable_url(
                body.sourceId,
                body.jellyfinItemId,
                detected_type,
                runtime.server_list_sources,
            )
            if resolved_jf is not None:
                internal_url, public_url = resolved_jf

        if not internal_url:
            public_url = redact_api_key(raw_input_url)
            internal_url = LiveSearchService.attach_jellyfin_api_key(raw_input_url, runtime.server_list_sources)

        try:
            validated_internal = await validate_external_url_async(
                internal_url,
                allowed_domains=runtime.settings.allowedDomains or None,
                blocked_domains=runtime.settings.blockedDomains or None,
                dns_resolver=runtime.resolver._dns_resolver,
                resolve_dns=runtime.resolver._resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))

        validated_thumb = ""
        if enq_thumb:
            try:
                validated_thumb = await validate_external_url_async(
                    enq_thumb,
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                )
            except UnsafeUrlError as exc:
                if enq_thumb_from_spotify:
                    validated_thumb = ""
                else:
                    return _error_response(400, "INVALID_URL", str(exc))

        if body.mediaType == "auto" and not spotify_bridged:
            detected_type = infer_media_type_hint(
                validated_internal, runtime.settings.defaults.audioExtensions
            )
            if detected_type == "video":
                known_radio_urls = {st.url.strip().lower() for st in CURATED_RADIO_STATIONS}
                known_radio_urls.update(
                    st.url.strip().lower() for st in runtime.settings.radioCustomStations
                )
                if is_radio_audio_stream_url(validated_internal, known_radio_urls=known_radio_urls):
                    detected_type = "audio"

        preferred_backend: PreferredBackend = (
            "avpro" if (detected_type == "live" and body.preferredBackend == "auto") else body.preferredBackend
        )

        if not body.allowDuplicate:
            dup = runtime.room_manager.find_duplicate_item(room, public_url or validated_internal)
            if dup is not None:
                pos, existing = dup
                return _error_response(
                    409,
                    "INVALID_URL",
                    f"Track is already in queue at position #{pos}.",
                    details={
                        "reasonCode": "DUPLICATE_IN_QUEUE",
                        "existingSlot": existing.slot,
                        "existingSeq": existing.seq,
                        "existingPosition": pos,
                        "existingTitle": existing.title,
                    },
                )

        neg_hit = runtime.resolver.peek_negative_cache(
            validated_internal,
            "pc",
            audio_only=(detected_type == "audio"),
        )
        if neg_hit is not None:
            neg_msg, neg_stderr = neg_hit
            reason_code, fallback_msg = classify_user_media_error(
                error_text=f"{neg_msg}\n{neg_stderr}",
            )
            return _error_response(
                422,
                "EXTRACTION_FAILED",
                fallback_msg,
                details={"reasonCode": reason_code},
            )

        is_http_url = validated_internal.lower().startswith(("http://", "https://"))
        known_radio_custom = {
            st.url.strip().lower() for st in runtime.settings.radioCustomStations
        }
        needs_extract = (
            is_http_url
            and (not is_direct_media_url(validated_internal, runtime.settings.defaults.audioExtensions))
            and (
                not any(
                    m in validated_internal
                    for m in ("/Videos/", "/Audio/", "/Items/", "/library/parts/", "/rest/stream")
                )
            )
            and (not is_radio_audio_stream_url(validated_internal, known_radio_urls=known_radio_custom))
            and (
                not runtime.resolver.has_fresh_cache(
                    validated_internal,
                    "pc",
                    audio_only=(detected_type == "audio"),
                )
            )
        )
        initial_playback_status: Literal["pending", "ready"] = (
            "pending"
            if (
                needs_extract
                and runtime.settings.enableCrossPlatformPrewarm
                and runtime.settings.relayEnabled
            )
            else "ready"
        )

        cached_hit = (
            runtime.resolver.peek_fresh_cache(
                validated_internal,
                "pc",
                audio_only=(detected_type == "audio"),
            )
            if hasattr(runtime.resolver, "peek_fresh_cache")
            else None
        )
        if cached_hit is not None:
            if enq_duration <= 0.0 and detected_type != "live" and getattr(cached_hit, "duration", 0.0) > 0.0:
                enq_duration = float(cached_hit.duration)
            if not validated_thumb and getattr(cached_hit, "thumbnail_url", ""):
                cand_thumb = str(cached_hit.thumbnail_url).strip()
                if cand_thumb.lower().startswith(("http://", "https://")):
                    validated_thumb = cand_thumb
            if getattr(cached_hit, "has_subtitles", False):
                enq_has_subs = True

        runtime.sync_room_auto_dj_defaults()
        client_key = runtime.make_client_key(client_ip)
        try:
            target = runtime.room_manager.enqueue(
                room,
                source_url=validated_internal,
                public_source_url=public_url,
                title=enq_title,
                artist=enq_artist,
                duration=enq_duration,
                media_type=detected_type,
                preferred_backend=preferred_backend,
                submitted_by=body.submittedBy,
                pin=eff_pin,
                thumbnail_url=validated_thumb,
                has_subtitles=enq_has_subs,
                play_now=body.playNow,
                vocal_reduce=bool(body.vocalReduce),
                pitch_semitones=int(body.pitchSemitones),
                playback_speed=float(body.playbackSpeed),
                normalize_audio=bool(body.normalizeAudio),
                client_key=client_key,
                dedication=body.dedication,
                initial_playback_status=initial_playback_status,
            )
        except RoomPinError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomError as exc:
            err_code_room: ErrorCode = "RATE_LIMITED" if exc.status_code == 429 else "INVALID_URL"
            return _error_response(exc.status_code, err_code_room, str(exc))

        runtime.increment_community_play_count(public_url or validated_internal)
        runtime.analytics.record_room_enqueue(source="spotify" if spotify_bridged else "")
        prewarm_scheduled = runtime.schedule_cross_platform_prewarm(
            validated_internal,
            ("pc", "android"),
            media_type_hint=detected_type,
            room_id=target.room,
            dyn_slot=target.dyn_slot,
        )
        if (
            initial_playback_status == "pending"
            and prewarm_scheduled == 0
            and (validated_internal, "pc") not in runtime._active_prewarm_keys
        ):
            runtime.room_manager.set_item_playback_status(
                target.room,
                dyn_slot=target.dyn_slot,
                status="ready",
            )
        if target.thumbnail_url:
            runtime._prewarm_thumbnail_bg(target.thumbnail_url)
        pub_base = _get_public_base_url(request)
        if pub_base:
            runtime._public_base_url_hint = pub_base
        if body.playNow:
            hls_cand_url = ""
            hls_cand_headers: dict[str, str] = {}
            if cached_hit is not None and is_hls_resolved(cached_hit):
                hls_cand_url = cached_hit.stream_url
                hls_cand_headers = dict(getattr(cached_hit, "http_headers", None) or {})
            elif ".m3u8" in (urlparse(validated_internal).path or "").lower():
                hls_cand_url = validated_internal
            if hls_cand_url:
                runtime.schedule_hls_url_prewarm(
                    hls_cand_url,
                    headers=hls_cand_headers,
                    platform="pc",
                    catalog_url=public_url or validated_internal,
                    public_base=pub_base,
                )
        runtime.prewarm_room_next_slot(room)
        runtime.maybe_notify_now_playing(room, base_url=pub_base)

        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            status_code=201,
            content={
                "ok": True,
                "room": target.room,
                "slot": target.slot,
                "globalSlot": target.global_slot,
                "dynSlot": target.dyn_slot,
                "seq": target.seq,
                "revision": state["revision"],
                "item": target.to_state_item(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/unlock")
    async def unlock_room_host(room: int, body: RoomPinRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = _extract_room_pin(request, body.pin)
        try:
            has_pin = runtime.room_manager.has_pin(room)
            pin_ok = runtime.room_manager.verify_room_pin(
                room,
                eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        if not pin_ok:
            if has_pin:
                runtime.room_pin_fail_limiter.record(client_ip)
                return _error_response(403, "INVALID_URL", "Invalid room PIN.")
            return _error_response(
                403,
                "INVALID_URL",
                "Room PIN must be set before unlocking host controls.",
            )
        return JSONResponse(
            content={
                "ok": True,
                "hostUnlocked": True,
                "hasPin": has_pin,
                "requirePinForHostControls": bool(runtime.settings.requirePinForHostControls),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/react")
    async def react_to_room(room: int, body: RoomReactionRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableAudienceReactions:
            return _error_response(403, "INVALID_URL", "Audience reactions are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        try:
            runtime.room_manager.validate_room_id(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        clean_kind = (body.kind or "").strip().lower()
        if clean_kind not in ALLOWED_REACTIONS:
            return _error_response(
                400,
                "INVALID_URL",
                f"Reaction kind must be one of: {', '.join(ALLOWED_REACTIONS)}.",
            )

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        client_key = runtime.make_client_key(client_ip)
        if runtime.reaction_ip_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many reactions from this IP. Please slow down.")
        if runtime.reaction_client_limiter.is_limited(client_key):
            return _error_response(429, "RATE_LIMITED", "Reaction cooldown active. Please wait a moment.")

        eff_pin = _extract_room_pin(request, body.pin)
        sender = body.by or body.senderName
        try:
            res = runtime.room_manager.add_reaction(
                room,
                clean_kind,
                sender_name=sender,
                pin=eff_pin,
                global_enabled=runtime.settings.enableAudienceReactions,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.reaction_ip_limiter.record(client_ip)
        runtime.reaction_client_limiter.record(client_key)
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(
            room,
            "reaction",
            {
                "room": room,
                "reactionSeq": res["reactionSeq"],
                "kind": res["kind"],
                "by": res["by"],
                "at": res["at"],
                "revision": res["revision"],
                "state": state,
            },
        )
        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "reactionSeq": res["reactionSeq"],
                "kind": res["kind"],
                "by": res["by"],
                "revision": res["revision"],
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/rooms/{room}/events")
    async def stream_room_events(room: int, request: Request) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        try:
            runtime.room_manager.validate_room_id(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        client_ip = _get_client_ip(request)
        try:
            queue = runtime.subscribe_room_events(room, client_ip)
        except _SseLimitError as exc:
            return _error_response(exc.status_code, exc.code, exc.message)

        initial_state = runtime.get_room_state(room, mark_polled=False)

        async def event_stream() -> AsyncIterator[str]:
            try:
                yield f"event: state\ndata: {json.dumps(initial_state, separators=(',', ':'), ensure_ascii=False)}\n\n"
                while not runtime._sse_shutdown:
                    if await request.is_disconnected():
                        break
                    try:
                        item = await asyncio.wait_for(
                            queue.get(),
                            timeout=max(0.1, float(runtime._sse_keepalive_seconds)),
                        )
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
                        continue
                    if item is None:
                        break
                    ev_name = str(item.get("event") or "state")
                    ev_data = json.dumps(item.get("data") or {}, separators=(",", ":"), ensure_ascii=False)
                    yield f"event: {ev_name}\ndata: {ev_data}\n\n"
            finally:
                runtime.unsubscribe_room_events(room, client_ip, queue)

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/api/v1/rooms/{room}/setlist.m3u")
    async def export_room_setlist_m3u(
        room: int,
        request: Request,
        pin: str = Query(default="", max_length=16),
    ) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        eff_pin = (
            (request.headers.get("x-vrvideo-room-pin") or "").strip()
            or (request.headers.get("x-room-pin") or "").strip()
            or (pin or "").strip()
        )
        try:
            exported = runtime.room_manager.export_session_setlist(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        return Response(
            content=exported["m3u"],
            media_type="audio/x-mpegurl; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="vrvideo-room-{room + 1}-setlist.m3u"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.delete("/api/v1/rooms/{room}/items/{seq}")
    async def delete_room_queue_item(
        room: int,
        seq: int,
        request: Request,
        pin: str = Query(default="", max_length=16),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = await _extract_delete_pin(request, pin)
        try:
            removed = runtime.room_manager.remove_item(
                room,
                seq,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not removed:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Queue item seq {seq} not found in room {room}.",
                details={"room": room, "seq": seq},
            )
        runtime.prewarm_room_next_slot(room)
        runtime.notify_room_event(room, "state")
        return JSONResponse(
            content={"ok": True, "room": room, "seq": seq, "removed": True},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/items/{seq}/move")
    async def move_room_queue_item(
        room: int,
        seq: int,
        body: RoomMoveItemRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room queue rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = _extract_room_pin(request, body.pin)
        try:
            moved = runtime.room_manager.move_item(
                room,
                seq,
                body.direction,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not moved:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Queue item seq {seq} not found in room {room}.",
                details={"room": room, "seq": seq},
            )
        runtime.prewarm_room_next_slot(room)
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, "room": room, "seq": seq, "revision": state["revision"]},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/items/{seq}/retry")
    async def retry_room_queue_item(
        room: int,
        seq: int,
        request: Request,
        body: RoomPinRequest | None = None,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room queue rate limit exceeded. Please retry shortly.")
        raw_pin = body.pin if body is not None else ""
        pin_err = _verify_room_host_pin_or_error(room, request, raw_pin, action_label="track retry")
        if pin_err is not None:
            return pin_err

        item = runtime.room_manager.get_item_by_seq(room, seq)
        if item is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Queue item seq {seq} not found in room {room}.",
                details={"room": room, "seq": seq},
            )

        _cancel_auto_skip_task(runtime, room, seq)
        runtime.resolver.clear_negative_cache_entry(item.source_url)
        retry_audio_only = item.media_type == "audio"
        for retry_plat in ("pc", "android", "ios"):
            runtime.resolver.evict_cache(item.source_url, retry_plat, audio_only=retry_audio_only)
        runtime.room_manager.set_item_playback_status(
            room,
            dyn_slot=item.dyn_slot,
            status="pending",
        )
        prewarm_scheduled = runtime.schedule_cross_platform_prewarm(
            item.source_url,
            ("pc", "android"),
            media_type_hint=item.media_type,
            room_id=room,
            dyn_slot=item.dyn_slot,
        )
        clean_retry_src = (item.source_url or "").strip()
        if (
            prewarm_scheduled == 0
            and (clean_retry_src, "pc") not in runtime._active_prewarm_keys
        ):
            runtime.room_manager.set_item_playback_status(
                room,
                dyn_slot=item.dyn_slot,
                status="ready",
            )
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            status_code=200,
            content={
                "ok": True,
                "room": room,
                "seq": seq,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/items/{seq}/vote")
    async def vote_room_queue_item(
        room: int,
        seq: int,
        body: RoomVoteRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room vote rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = _extract_room_pin(request, body.pin)
        client_key = runtime.make_client_key(client_ip)
        runtime.sync_room_auto_dj_defaults()
        try:
            result = runtime.room_manager.toggle_item_vote(
                room,
                seq,
                client_key,
                int(body.vote),
                pin=eff_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if result is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Queue item seq {seq} not found in room {room}.",
                details={"room": room, "seq": seq},
            )
        runtime.notify_room_event(room, "state", result["state"])
        return JSONResponse(
            content={
                "ok": True,
                "seq": result["seq"],
                "votes": result["votes"],
                "voted": result["voted"],
                "revision": result["revision"],
                "state": result["state"],
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/meta")
    @app.post("/api/v1/rooms/{room}/settings")
    async def set_room_meta(room: int, body: RoomMetaRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room metadata rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        validated_auto_dj_url: str | None = body.autoDjUrl
        if validated_auto_dj_url is not None and validated_auto_dj_url.strip():
            try:
                validated_auto_dj_url = await validate_external_url_async(
                    validated_auto_dj_url.strip(),
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                )
            except UnsafeUrlError as exc:
                return _error_response(400, "INVALID_URL", str(exc))

        if body.brandingMode is not None and not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")

        runtime.sync_room_auto_dj_defaults()
        prev_event_sync = False
        try:
            prev_state = runtime.get_room_state(room, mark_polled=False)
            prev_event_sync = bool(prev_state.get("eventSyncEnabled"))
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        eff_pin = _extract_room_pin(request, body.pin)
        require_host_pin = bool(runtime.settings.requirePinForHostControls)
        require_branding_pin = bool(runtime.settings.roomBrandingRequirePin or require_host_pin)
        try:
            has_policy_fields = (
                body.hostOnlyControl is not None
                or body.guestMaxItems is not None
                or body.eventSyncEnabled is not None
                or body.upvoteQueueEnabled is not None
                or body.autoSkipOnError is not None
                or body.autoDjMode is not None
                or validated_auto_dj_url is not None
                or body.autoDjTitle is not None
                or body.reactionsEnabled is not None
                or body.guestDspAllowed is not None
                or body.repeatQueue is not None
                or body.discordNotifyNowPlaying is not None
                or body.voteSkipThreshold is not None
            )
            has_theme_fields = (
                body.venueMode is not None
                or body.brandColorA is not None
                or body.brandColorB is not None
                or body.brandColorSurface is not None
                or body.eventTitle is not None
                or body.eventTicker is not None
                or body.brandingStudio is not None
            )
            has_display_fields = (
                body.visualizerMode is not None
                or body.lightshowPreset is not None
                or body.stereoMode is not None
                or body.aspectMode is not None
                or body.ambilightPreset is not None
            )
            if body.brandingMode is not None or has_theme_fields:
                runtime.room_manager.check_branding_pin(
                    room,
                    eff_pin,
                    require_pin=require_branding_pin,
                )
            if body.brandingMode == "custom" and not prev_state.get("hasRoomBranding"):
                raise RoomError("No custom room branding uploaded yet.", status_code=400)
            if has_policy_fields:
                runtime.room_manager.configure_room_policy(
                    room,
                    host_only_control=body.hostOnlyControl,
                    guest_max_items=body.guestMaxItems,
                    event_sync_enabled=body.eventSyncEnabled,
                    upvote_queue_enabled=body.upvoteQueueEnabled,
                    auto_skip_on_error=body.autoSkipOnError,
                    auto_dj_mode=body.autoDjMode,
                    auto_dj_url=validated_auto_dj_url,
                    auto_dj_title=body.autoDjTitle,
                    reactions_enabled=body.reactionsEnabled,
                    guest_dsp_allowed=body.guestDspAllowed,
                    repeat_queue=body.repeatQueue,
                    discord_notify_now_playing=body.discordNotifyNowPlaying,
                    vote_skip_threshold=body.voteSkipThreshold,
                    pin=eff_pin,
                    require_pin_for_host_controls=require_host_pin,
                )
            if body.label is not None:
                runtime.room_manager.set_room_label(
                    room,
                    body.label,
                    pin=eff_pin,
                    require_pin_for_host_controls=require_host_pin,
                )
            if body.brandingMode is not None:
                runtime.room_manager.set_room_branding_mode(
                    room,
                    body.brandingMode,
                    pin=eff_pin,
                    clear_image=False,
                    require_pin=require_branding_pin,
                )
            if has_theme_fields:
                runtime.room_manager.set_room_venue_theme(
                    room,
                    venue_mode=body.venueMode,
                    brand_color_a=body.brandColorA,
                    brand_color_b=body.brandColorB,
                    brand_color_surface=body.brandColorSurface,
                    event_title=body.eventTitle,
                    event_ticker=body.eventTicker,
                    branding_studio=body.brandingStudio,
                    pin=eff_pin,
                    require_pin=require_branding_pin,
                    bump_branding_seq=(body.brandingMode is None),
                )
                snap_after = runtime.room_manager.get_room_branding_snapshot(room)
                if (
                    snap_after["brandingLayout"] == "atlas2048"
                    and (snap_after["hasRoomBranding"] or snap_after["slots"])
                    and snap_after["brandingMode"] != "none"
                ):
                    recomposed_atlas = await asyncio.to_thread(
                        compose_branding_atlas,
                        slots=snap_after["slots"],
                        venue_mode=snap_after["venueMode"],
                        brand_color_a=snap_after["brandColorA"],
                        brand_color_b=snap_after["brandColorB"],
                        brand_color_surface=snap_after["brandColorSurface"],
                        event_title=snap_after["eventTitle"],
                        event_ticker=snap_after["eventTicker"],
                        branding_studio=snap_after["brandingStudio"],
                        ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
                    )
                    runtime.room_manager.update_room_branding_atlas_bytes(room, recomposed_atlas)
            if has_display_fields:
                runtime.room_manager.set_room_display_controls(
                    room,
                    visualizer_mode=body.visualizerMode,
                    lightshow_preset=body.lightshowPreset,
                    stereo_mode=body.stereoMode,
                    aspect_mode=body.aspectMode,
                    ambilight_preset=body.ambilightPreset,
                    pin=eff_pin,
                    require_pin_for_host_controls=require_host_pin,
                )
            if (
                not has_policy_fields
                and body.label is None
                and body.brandingMode is None
                and not has_theme_fields
                and not has_display_fields
            ):
                # Validate room ID and PIN even on empty meta payload
                runtime.room_manager.configure_room_policy(
                    room,
                    pin=eff_pin,
                    require_pin_for_host_controls=require_host_pin,
                )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        auto_dj_started_now = False
        touched_auto_dj = (
            body.autoDjMode is not None
            or validated_auto_dj_url is not None
            or body.autoDjTitle is not None
            or "autoDjStartNow" in body.model_fields_set
        )
        if body.autoDjStartNow and touched_auto_dj:
            triggered = runtime.scheduler.trigger_room_auto_dj_if_idle(
                room,
                settings=runtime.settings,
                room_manager=runtime.room_manager,
            )
            auto_dj_started_now = triggered is not None
            if triggered is not None:
                runtime.schedule_cross_platform_prewarm(
                    str(triggered.get("sourceUrl") or ""),
                    ("pc", "android"),
                    media_type_hint=triggered.get("mediaType"),
                )

        state = runtime.get_room_state(room, mark_polled=False)
        if not prev_event_sync and state.get("eventSyncEnabled"):
            room_name = state.get("roomLabel") or f"Room {room + 1}"
            runtime.webhook_dispatcher.notify_background(
                "events",
                title=f"Event-Sync Activated: {room_name}",
                description=f"Watch-Party Event-Sync is now live in Room {room + 1}.",
                settings=runtime.settings,
                fields=[{"name": "Room", "value": f"#{room + 1}", "inline": True}],
                color=0x5865F2,
            )
        response_content: dict[str, Any] = {
            "ok": True,
            "room": room,
            "roomLabel": state["roomLabel"],
            "hostOnlyControl": state["hostOnlyControl"],
            "guestMaxItems": state["guestMaxItems"],
            "eventSyncEnabled": state["eventSyncEnabled"],
            "upvoteQueueEnabled": state["upvoteQueueEnabled"],
            "autoDjMode": state["autoDjMode"],
            "autoDjUrl": state["autoDjUrl"],
            "autoDjTitle": state["autoDjTitle"],
            "autoDjActive": state["autoDjActive"],
            "autoDjEffectiveTitle": state["autoDjEffectiveTitle"],
            "autoDjStartedNow": auto_dj_started_now,
            "brandingMode": state["brandingMode"],
            "brandingLayout": state["brandingLayout"],
            "brandingVersion": state["brandingVersion"],
            "brandingSeq": state["brandingSeq"],
            "brandingPinTag": state["brandingPinTag"],
            "hasRoomBranding": state["hasRoomBranding"],
            "venueMode": state["venueMode"],
            "brandColorA": state["brandColorA"],
            "brandColorB": state["brandColorB"],
            "eventTitle": state["eventTitle"],
            "eventTicker": state["eventTicker"],
        }
        has_branding_v2_fields = (
            body.brandColorSurface is not None
            or body.brandingStudio is not None
            or bool(state["brandColorSurface"])
            or state["brandingFxPacked"] != BRANDING_FX_DEFAULT
            or state["brandingExtrasPacked"] != BRANDING_EXTRAS_DEFAULT
            or state["brandDropSeq"] > 0
            or state["brandingMediaType"] != "image/jpeg"
            or bool(state["hasStingerJingle"])
        )
        if has_branding_v2_fields:
            response_content.update(
                {
                    "brandingMediaType": state["brandingMediaType"],
                    "brandColorSurface": state["brandColorSurface"],
                    "brandingFxPacked": state["brandingFxPacked"],
                    "brandingExtrasPacked": state["brandingExtrasPacked"],
                    "brandDropSeq": state["brandDropSeq"],
                    "brandDropKind": state["brandDropKind"],
                    "brandingStudio": state["brandingStudio"],
                    "hasStingerJingle": state["hasStingerJingle"],
                }
            )
        if (
            body.autoSkipOnError is not None
            or bool(state["autoSkipOnError"])
            or request.url.path.endswith("/settings")
        ):
            response_content["autoSkipOnError"] = state["autoSkipOnError"]
        if (
            body.repeatQueue is not None
            or body.discordNotifyNowPlaying is not None
            or body.voteSkipThreshold is not None
            or bool(state["repeatQueue"])
            or bool(state["discordNotifyNowPlaying"])
            or int(state["voteSkipThreshold"]) > 0
            or request.url.path.endswith("/settings")
        ):
            response_content.update(
                {
                    "repeatQueue": state["repeatQueue"],
                    "discordNotifyNowPlaying": state["discordNotifyNowPlaying"],
                    "voteSkipThreshold": state["voteSkipThreshold"],
                }
            )
        has_room_extras = (
            body.reactionsEnabled is not None
            or body.guestDspAllowed is not None
            or (not state["reactionsEnabled"])
            or (not state["guestDspAllowed"])
        )
        if has_room_extras:
            response_content.update(
                {
                    "reactionsEnabled": state["reactionsEnabled"],
                    "guestDspAllowed": state["guestDspAllowed"],
                }
            )
        if has_display_fields or state["displaySeq"] > 0:
            response_content.update(
                {
                    "visualizerMode": state["visualizerMode"],
                    "lightshowPreset": state["lightshowPreset"],
                    "stereoMode": state["stereoMode"],
                    "aspectMode": state["aspectMode"],
                    "ambilightPreset": state["ambilightPreset"],
                    "displaySeq": state["displaySeq"],
                    "displayPinTag": state["displayPinTag"],
                }
            )
        response_content["state"] = state
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content=response_content,
            headers={"Cache-Control": "no-store"},
        )

    def _verify_room_host_pin_or_error(
        room: int,
        request: Request,
        raw_pin: str = "",
        *,
        action_label: str = "host controls",
    ) -> JSONResponse | None:
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = _extract_room_pin(request, raw_pin)
        try:
            runtime.room_manager.check_host_pin(
                room,
                eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
                action_label=action_label,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        return None

    @app.post("/api/v1/rooms/{room}/show")
    async def set_room_show_state(room: int, body: RoomShowRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room show rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = _extract_room_pin(request, body.pin)
        try:
            show_res = runtime.room_manager.set_show_state(
                room,
                active_cue_name=body.activeCueName,
                fade_seconds=body.fadeSeconds,
                light_intensity=body.lightIntensity,
                light_speed=body.lightSpeed,
                show_bpm=body.showBpm,
                fixture_mask=body.fixtureMask,
                blackout_active=body.blackoutActive,
                curtain_active=body.curtainActive,
                screen_brightness=body.screenBrightness,
                audio_ducking=body.audioDucking,
                countdown_title=body.countdownTitle,
                countdown_until_unix=body.countdownUntilUnix,
                countdown_seconds=body.countdownSeconds,
                cues=body.cues,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        if body.audioDucking is not None and runtime.program_mixer.is_room_enabled(room):
            try:
                await runtime.program_mixer.set_manual_mix(
                    room,
                    mic_ducking=bool(body.audioDucking),
                    start_encoder=False,
                )
            except ProgramMixerError:
                pass

        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "show", state)
        return JSONResponse(
            content={"ok": True, **show_res, "state": state},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/transport")
    async def apply_room_transport(room: int, body: RoomTransportRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room transport rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = _extract_room_pin(request, body.pin)
        try:
            transport_res = runtime.room_manager.apply_transport_command(
                room,
                body.action,
                position_sec=body.positionSec,
                volume=body.volume,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        if body.action in ("play", "skip", "restart"):
            runtime.prewarm_room_next_slot(room)
        if body.action == "skip":
            runtime.maybe_notify_now_playing(room, base_url=_get_public_base_url(request))

        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, **transport_res, "revision": state["revision"], "state": state},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/skip-vote")
    async def vote_skip_room_track(room: int, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room skip-vote rate limit exceeded. Please retry shortly.")
        client_key = runtime.make_client_key(client_ip)
        try:
            res = runtime.room_manager.toggle_skip_vote(room, client_key=client_key)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        if res["triggered"]:
            runtime.prewarm_room_next_slot(room)
            runtime.maybe_notify_now_playing(room, base_url=_get_public_base_url(request))

        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "voted": res["voted"],
                "skipVotes": res["skipVotes"],
                "threshold": res["threshold"],
                "triggered": res["triggered"],
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/shuffle")
    async def shuffle_room_queue(
        room: int,
        request: Request,
        body: RoomPinRequest | None = None,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room queue rate limit exceeded. Please retry shortly.")
        eff_pin = _extract_room_pin(request, body.pin if body is not None else "")
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="shuffling the queue")
        if pin_err is not None:
            return pin_err
        try:
            res = runtime.room_manager.shuffle_queue(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        runtime.prewarm_room_next_slot(room)
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "shuffled": res["shuffled"],
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/clear-errors")
    async def clear_room_error_items(
        room: int,
        request: Request,
        body: RoomPinRequest | None = None,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room queue rate limit exceeded. Please retry shortly.")
        eff_pin = _extract_room_pin(request, body.pin if body is not None else "")
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="clearing error items")
        if pin_err is not None:
            return pin_err
        try:
            res = runtime.room_manager.remove_error_items(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        runtime.prewarm_room_next_slot(room)
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "removed": res["removed"],
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/advance")
    async def advance_room_queue(
        room: int,
        request: Request,
        body: RoomPinRequest | None = None,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room queue rate limit exceeded. Please retry shortly.")
        eff_pin = _extract_room_pin(request, body.pin if body is not None else "")
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="advancing the queue")
        if pin_err is not None:
            return pin_err
        try:
            res = runtime.room_manager.advance_queue(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        runtime.prewarm_room_next_slot(room)
        runtime.maybe_notify_now_playing(room, base_url=_get_public_base_url(request))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "repeated": res["repeated"],
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/setlists")
    async def save_room_setlist(
        room: int,
        body: RoomSetlistSaveRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room setlist rate limit exceeded. Please retry shortly.")
        eff_pin = _extract_room_pin(request, body.pin)
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="saving setlists")
        if pin_err is not None:
            return pin_err
        try:
            preset = runtime.room_manager.save_setlist(
                room,
                body.name,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            status_code=201,
            content={
                "ok": True,
                "preset": preset,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/setlists/{preset_id}/load")
    async def load_room_setlist(
        room: int,
        preset_id: str,
        request: Request,
        body: RoomPinRequest | None = None,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room setlist rate limit exceeded. Please retry shortly.")
        eff_pin = _extract_room_pin(request, body.pin if body is not None else "")
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="loading setlists")
        if pin_err is not None:
            return pin_err
        try:
            _summary, items = runtime.room_manager.get_setlist_items(
                room,
                preset_id,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        loaded = 0
        client_key = runtime.make_client_key(client_ip)
        max_load = min(len(items), runtime.room_manager.slots_per_room)
        for item in items[:max_load]:
            raw_url = str(item.get("url") or "").strip()
            if not raw_url:
                continue
            internal_url = LiveSearchService.attach_jellyfin_api_key(raw_url, runtime.server_list_sources)
            try:
                validated_url = await validate_external_url_async(
                    internal_url,
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                    allow_live_schemes=True,
                )
            except UnsafeUrlError:
                continue
            validated_thumb = ""
            raw_thumb = str(item.get("thumbnailUrl") or "").strip()
            if raw_thumb:
                try:
                    validated_thumb = await validate_external_url_async(
                        raw_thumb,
                        allowed_domains=runtime.settings.allowedDomains or None,
                        blocked_domains=runtime.settings.blockedDomains or None,
                        dns_resolver=runtime.resolver._dns_resolver,
                        resolve_dns=runtime.resolver._resolve_dns,
                    )
                except UnsafeUrlError:
                    validated_thumb = ""
            raw_mt = str(item.get("mediaType") or "video").strip().lower()
            eff_mt: MediaType = raw_mt if raw_mt in ("video", "audio", "live") else "video"  # type: ignore[assignment]
            raw_pb = str(item.get("preferredBackend") or "auto").strip().lower()
            eff_pb: PreferredBackend = raw_pb if raw_pb in ("auto", "avpro", "unity") else "auto"  # type: ignore[assignment]
            try:
                runtime.room_manager.enqueue(
                    room,
                    source_url=validated_url,
                    public_source_url=redact_api_key(raw_url),
                    title=str(item.get("title") or ""),
                    artist=str(item.get("artist") or ""),
                    duration=float(item.get("duration") or 0.0),
                    media_type=eff_mt,
                    preferred_backend=eff_pb,
                    pin=eff_pin,
                    thumbnail_url=validated_thumb,
                    has_subtitles=bool(item.get("hasSubtitles", False)),
                    play_now=False,
                    client_key=client_key,
                    dedication=str(item.get("dedication") or ""),
                )
                loaded += 1
            except RoomError:
                continue

        runtime.prewarm_room_next_slot(room)
        runtime.maybe_notify_now_playing(room, base_url=_get_public_base_url(request))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "loaded": loaded,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/rooms/{room}/setlists/{preset_id}")
    async def delete_room_setlist(
        room: int,
        preset_id: str,
        request: Request,
        pin: str = Query(default="", max_length=16),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        eff_pin = await _extract_delete_pin(request, pin)
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="deleting setlists")
        if pin_err is not None:
            return pin_err
        try:
            deleted = runtime.room_manager.delete_setlist(
                room,
                preset_id,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not deleted:
            return _error_response(404, "SLOT_NOT_FOUND", f"Saved setlist '{preset_id}' not found.")
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/poll")
    async def create_room_poll(
        room: int,
        body: RoomPollCreateRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room poll rate limit exceeded. Please retry shortly.")
        eff_pin = _extract_room_pin(request, body.pin)
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="creating a poll")
        if pin_err is not None:
            return pin_err
        try:
            poll = runtime.room_manager.create_poll(
                room,
                body.question,
                body.options,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            status_code=201,
            content={
                "ok": True,
                "poll": poll,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/poll/vote")
    async def vote_room_poll(
        room: int,
        body: RoomPollVoteRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room poll vote rate limit exceeded. Please retry shortly.")
        client_key = runtime.make_client_key(client_ip)
        try:
            poll = runtime.room_manager.vote_poll(room, body.optionIndex, client_key=client_key)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "poll": poll,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/rooms/{room}/poll")
    async def delete_room_poll(
        room: int,
        request: Request,
        pin: str = Query(default="", max_length=16),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        eff_pin = await _extract_delete_pin(request, pin)
        pin_err = _verify_room_host_pin_or_error(room, request, eff_pin, action_label="closing the poll")
        if pin_err is not None:
            return pin_err
        try:
            runtime.room_manager.close_poll(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={
                "ok": True,
                "revision": state["revision"],
                "state": state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/mixer")
    async def control_room_program_mixer(room: int, body: RoomMixerRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room mixer rate limit exceeded. Please retry shortly.")

        pin_err = _verify_room_host_pin_or_error(room, request, body.pin, action_label="program mixer")
        if pin_err is not None:
            return pin_err

        if body.action not in ("status", "disable") and not runtime.settings.enableProgramMixer:
            return _error_response(403, "INVALID_URL", "Server-side Program Mixer is disabled on this server.")

        program_url = f"{_get_public_base_url(request)}/api/v1/rooms/{room}/program.m3u8"
        broadcast_state = False
        broadcast_mixer = body.action != "status"

        try:
            if body.action == "status":
                mixer_state = runtime.program_mixer.get_state_dict(room)
            elif body.action == "enable":
                mixer_state = runtime.program_mixer.enable_room(room)
                runtime.room_manager.set_program_mixer_status(room, enabled=True, url=program_url)
                broadcast_state = True
            elif body.action == "disable":
                mixer_state = await runtime.program_mixer.disable_room(room)
                runtime.room_manager.set_program_mixer_status(room, enabled=False, url="")
                broadcast_state = True
            elif body.action == "preload":
                if not body.deck:
                    return _error_response(400, "INVALID_URL", "deck ('A' or 'B') is required for preload.")
                raw_url = (body.url or "").strip()
                if not raw_url:
                    return _error_response(400, "INVALID_URL", "url is required for preload.")
                eff_media_type = (
                    infer_media_type_hint(raw_url, runtime.settings.defaults.audioExtensions)
                    if body.mediaType == "auto"
                    else body.mediaType
                )

                async def _resolve_for_deck(target_url: str, s: ServerSettings) -> tuple[str, str, str, dict[str, str]]:
                    resolved = await runtime.resolver.resolve_stream(
                        target_url,
                        "pc",
                        s,
                        audio_only=(eff_media_type == "audio"),
                    )
                    return (
                        resolved.stream_url,
                        resolved.title,
                        resolved.media_type,
                        dict(resolved.http_headers or {}),
                    )

                probe_cb = None
                if runtime.program_mixer._probe_fn is None and runtime.transcode_manager._ffprobe_path:
                    probe_cb = lambda u, s: runtime.transcode_manager.probe_url(  # noqa: E731
                        u,
                        settings=s,
                        allow_live_schemes=True,
                    )

                mixer_state = await runtime.program_mixer.preload_deck(
                    room,
                    body.deck,
                    raw_url,
                    title=body.title or "",
                    media_type=eff_media_type,
                    settings=runtime.settings,
                    resolver_fn=_resolve_for_deck,
                    probe_fn=probe_cb,
                )
            elif body.action == "transition":
                target = body.targetDeck or body.deck
                if not target:
                    return _error_response(400, "INVALID_URL", "targetDeck ('A' or 'B') is required for transition.")
                mixer_state = await runtime.program_mixer.transition_to(
                    room,
                    target,
                    style=body.style,
                    duration=body.duration,
                )
            elif body.action == "mix":
                mixer_state = await runtime.program_mixer.set_manual_mix(
                    room,
                    mix_ratio=body.mixRatio,
                    mix_mode=body.mixMode,
                    afv=body.afv,
                    audio_gain_a=body.audioGainA,
                    audio_gain_b=body.audioGainB,
                    mute_a=body.muteA,
                    mute_b=body.muteB,
                    mic_ducking=body.micDucking,
                )
            else:
                return _error_response(400, "INVALID_URL", "Unsupported mixer action.")
        except ProgramMixerCapacityError as exc:
            return _error_response(503, "RATE_LIMITED", str(exc))
        except ProgramMixerError as exc:
            err_code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, err_code, str(exc))

        if broadcast_mixer:
            runtime.notify_room_event(room, "mixer", mixer_state)
        if broadcast_state:
            runtime.notify_room_event(room, "state", runtime.get_room_state(room, mark_polled=False))

        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "action": body.action,
                "programUrl": program_url if mixer_state.get("enabled") else "",
                "mixer": mixer_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/rooms/{room}/mixer/preview.jpg")
    async def get_room_mixer_preview_jpeg(
        room: int,
        request: Request,
        deck: str = Query(default="A", max_length=4),
        pin: str = Query(default="", max_length=16),
    ) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.mixer_preview_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Mixer preview rate limit exceeded. Please slow down.")
        pin_err = _verify_room_host_pin_or_error(room, request, pin, action_label="mixer preview")
        if pin_err is not None:
            return pin_err
        if not runtime.settings.enableProgramMixer:
            return _error_response(403, "INVALID_URL", "Server-side Program Mixer is disabled on this server.")
        try:
            norm_deck = normalize_deck_id(deck)
            jpeg_bytes = await runtime.program_mixer.capture_preview_jpeg(
                room,
                deck=norm_deck,
                settings=runtime.settings,
            )
        except ProgramMixerError as exc:
            err_code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, err_code, str(exc))
        return Response(
            content=jpeg_bytes,
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/api/v1/rooms/{room}/mixer/pfl/{deck}")
    async def get_room_mixer_pfl(
        room: int,
        deck: str,
        request: Request,
        pin: str = Query(default="", max_length=16),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        pin_err = _verify_room_host_pin_or_error(room, request, pin, action_label="mixer PFL")
        if pin_err is not None:
            return pin_err
        if not runtime.settings.enableProgramMixer:
            return _error_response(403, "INVALID_URL", "Server-side Program Mixer is disabled on this server.")
        try:
            norm_deck = normalize_deck_id(deck)
        except ProgramMixerError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        mixer_dict = runtime.program_mixer.get_state_dict(room)
        deck_data = mixer_dict["deckA"] if norm_deck == "A" else mixer_dict["deckB"]
        eff_url = str(deck_data.get("resolvedUrl") or deck_data.get("url") or "").strip()
        if not eff_url:
            return _error_response(404, "SLOT_NOT_FOUND", f"Deck {norm_deck} has no loaded stream.")

        pfl_url = eff_url
        if runtime.settings.proxyMode and ".m3u8" in eff_url.lower().split("?", 1)[0]:
            try:
                entry = runtime.hls_proxy.register(eff_url, kind="playlist", ext="m3u8", headers={}, platform="pc")
                pfl_url = f"{_get_public_base_url(request)}/api/v1/hls/{entry.token}.m3u8"
            except UnsafeUrlError:
                pass

        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "deck": norm_deck,
                "pflUrl": pfl_url,
                "streamUrl": pfl_url,
                **deck_data,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/rooms/{room}/program.m3u8", methods=["GET", "HEAD"])
    async def get_room_program_playlist(room: int, request: Request) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableProgramMixer:
            return _error_response(403, "INVALID_URL", "Server-side Program Mixer is disabled on this server.")
        try:
            runtime.room_manager.validate_room_id(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        playlist_text = runtime.program_mixer.get_program_playlist(room)
        if playlist_text is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"Room {room} program playlist is not ready.")

        base_dir_url = f"{_get_public_base_url(request)}/api/v1/rooms/{room}/program/"
        rewritten_bytes = _rewrite_local_m3u8_to_absolute(playlist_text, base_dir_url).encode("utf-8")
        headers = {
            "Cache-Control": "no-store, max-age=0",
            "X-Content-Type-Options": "nosniff",
            "Content-Length": str(len(rewritten_bytes)),
        }
        if request.method == "HEAD":
            return Response(status_code=200, media_type="application/vnd.apple.mpegurl", headers=headers)
        return Response(content=rewritten_bytes, media_type="application/vnd.apple.mpegurl", headers=headers)

    @app.api_route("/api/v1/rooms/{room}/program/{segment}", methods=["GET", "HEAD"])
    async def get_room_program_segment(room: int, segment: str, request: Request) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableProgramMixer:
            return _error_response(403, "INVALID_URL", "Server-side Program Mixer is disabled on this server.")
        try:
            runtime.room_manager.validate_room_id(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        seg_path = runtime.program_mixer.get_program_segment(room, segment)
        if seg_path is None:
            return _error_response(404, "SLOT_NOT_FOUND", "Program mixer segment not found.")
        headers = {
            "Cache-Control": "public, max-age=60",
            "X-Content-Type-Options": "nosniff",
        }
        if request.method == "HEAD":
            try:
                headers["Content-Length"] = str(seg_path.stat().st_size)
            except OSError:
                return _error_response(404, "SLOT_NOT_FOUND", "Program mixer segment not found.")
            return Response(status_code=200, media_type="video/mp2t", headers=headers)
        try:
            data = await runtime.local_seg_cache.read_segment(seg_path)
        except OSError:
            return _error_response(404, "SLOT_NOT_FOUND", "Program mixer segment not found.")
        headers["Content-Length"] = str(len(data))
        return Response(content=data, media_type="video/mp2t", headers=headers)

    @app.post("/api/v1/rooms/{room}/moderation")
    async def set_room_moderation(
        room: int,
        body: RoomModerationRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Room moderation rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        staff_arg = body.roomStaff if body.roomStaff is not None else body.roomStaffNames
        vip_arg = body.roomVipAutoApprove if body.roomVipAutoApprove is not None else body.roomVipNames
        blocked_arg = body.roomBlockedUsers if body.roomBlockedUsers is not None else body.roomBlockedNames

        eff_pin = _extract_room_pin(request, body.pin)
        try:
            res = runtime.room_manager.set_room_moderation(
                room,
                match_mode=body.matchMode,
                room_spawn_protection=body.roomSpawnProtection,
                room_control_booth_lock=body.roomControlBoothLock,
                room_panic_lockdown=body.roomPanicLockdown,
                room_group_control_mode=body.roomGroupControlMode,
                room_staff=staff_arg,
                room_vip_auto_approve=vip_arg,
                room_blocked_users=blocked_arg,
                broadcast_text=body.broadcastText,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.sync_room_auto_dj_defaults()
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, **res, "state": state},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/moderation/clear")
    async def clear_room_moderation(
        room: int,
        request: Request,
        pin: str = Query(default="", max_length=16),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        eff_pin = _extract_room_pin(request, pin)
        raw_body = await request.body()
        if raw_body and raw_body.strip():
            try:
                parsed = json.loads(raw_body)
            except ValueError:
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            if not isinstance(parsed, dict):
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            body_pin = parsed.get("pin")
            if body_pin is not None:
                if not isinstance(body_pin, str) or len(body_pin) > 16:
                    return _error_response(400, "INVALID_URL", "Invalid room PIN parameter.")
                if not eff_pin:
                    eff_pin = body_pin.strip()

        try:
            res = runtime.room_manager.clear_room_moderation(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.sync_room_auto_dj_defaults()
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, **res, "state": state},
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/rooms/{room}/branding/idle.jpg", methods=["GET", "HEAD"])
    @app.api_route("/api/v1/rooms/{room}/branding/atlas.jpg", methods=["GET", "HEAD"])
    async def get_room_idle_branding_image(room: int, request: Request) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(404, "SLOT_NOT_FOUND", "Per-room idle branding is disabled on this server.")
        try:
            branding = runtime.room_manager.get_room_branding(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        if branding is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"No custom idle branding configured for room {room}.")
        img_bytes, version = branding
        media_type = detect_atlas_media_type(img_bytes)
        etag = f'"{version}"'
        headers = {
            "ETag": etag,
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
        }
        inm = (request.headers.get("if-none-match") or "").strip()
        if inm and (inm == etag or inm == f"W/{etag}"):
            return Response(status_code=304, headers=headers)
        if request.method == "HEAD":
            return Response(
                status_code=200,
                media_type=media_type,
                headers={**headers, "Content-Length": str(len(img_bytes))},
            )
        return Response(content=img_bytes, media_type=media_type, headers=headers)

    @app.api_route("/api/v1/rooms/{room}/branding/slot/{slot}", methods=["GET", "HEAD"])
    async def get_room_branding_slot_image(room: int, slot: str, request: Request) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(404, "SLOT_NOT_FOUND", "Per-room idle branding is disabled on this server.")
        try:
            found = runtime.room_manager.get_room_branding_slot(room, slot)
        except (RoomNotFoundError, RoomError) as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        if found is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"No branding slot '{slot}' cached for room {room}.",
            )
        slot_bytes, version, media_type = found
        etag = f'"{version}"'
        headers = {
            "ETag": etag,
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
        }
        inm = (request.headers.get("if-none-match") or "").strip()
        if inm and (inm == etag or inm == f"W/{etag}"):
            return Response(status_code=304, headers=headers)
        if request.method == "HEAD":
            return Response(
                status_code=200,
                media_type=media_type,
                headers={**headers, "Content-Length": str(len(slot_bytes))},
            )
        return Response(content=slot_bytes, media_type=media_type, headers=headers)

    @app.post("/api/v1/rooms/{room}/branding/atlas")
    async def upload_room_branding_atlas(
        room: int,
        body: RoomBrandingAtlasRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        if runtime.room_branding_upload_limiter.is_limited(client_ip):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Room branding upload rate limit exceeded. Please try again later.",
            )

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            runtime.room_manager.check_branding_pin(
                room,
                eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.room_branding_upload_limiter.record(client_ip)

        slot_inputs = tuple(_extract_slot_b64_map(body).items())
        normalized_slots: dict[str, bytes] = {}
        for slot_name, raw_val in slot_inputs:
            if raw_val is None or not raw_val.strip():
                continue
            try:
                decoded = _decode_base64_image_payload(raw_val)
                normalized_slots[slot_name] = await asyncio.to_thread(
                    normalize_atlas_slot_image,
                    decoded,
                    slot_name,
                    ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
                )
            except (_BrandingValidationError, BrandingAtlasError) as exc:
                return _error_response(exc.status_code, "INVALID_URL", str(exc))

        try:
            prepared = runtime.room_manager.prepare_room_branding_atlas(
                room,
                slot_updates=normalized_slots,
                clear_slots=body.clearSlots,
                venue_mode=body.venueMode,
                brand_color_a=body.brandColorA,
                brand_color_b=body.brandColorB,
                brand_color_surface=body.brandColorSurface,
                event_title=body.eventTitle,
                event_ticker=body.eventTicker,
                branding_studio=body.brandingStudio,
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
            atlas_bytes = await asyncio.to_thread(
                compose_branding_atlas,
                slots=prepared["slots"],
                venue_mode=prepared["venue_mode"],
                brand_color_a=prepared["brand_color_a"],
                brand_color_b=prepared["brand_color_b"],
                brand_color_surface=prepared["brand_color_surface"],
                event_title=prepared["event_title"],
                event_ticker=prepared["event_ticker"],
                branding_studio=prepared["branding_studio"],
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
            res = runtime.room_manager.set_room_branding_atlas(
                room,
                slot_updates=normalized_slots,
                clear_slots=body.clearSlots,
                venue_mode=body.venueMode,
                brand_color_a=body.brandColorA,
                brand_color_b=body.brandColorB,
                brand_color_surface=body.brandColorSurface,
                event_title=body.eventTitle,
                event_ticker=body.eventTicker,
                branding_studio=body.brandingStudio,
                compose_fn=lambda **_kw: atlas_bytes,
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.sync_room_auto_dj_defaults()
        atlas_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", atlas_state)
        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "brandingMode": res["brandingMode"],
                "brandingLayout": res["brandingLayout"],
                "brandingMediaType": res["brandingMediaType"],
                "brandingVersion": res["brandingVersion"],
                "brandingSeq": res["brandingSeq"],
                "sizeBytes": res["sizeBytes"],
                "venueMode": res["venueMode"],
                "brandColorA": res["brandColorA"],
                "brandColorB": res["brandColorB"],
                "brandColorSurface": res["brandColorSurface"],
                "eventTitle": res["eventTitle"],
                "eventTicker": res["eventTicker"],
                "brandingFxPacked": res["brandingFxPacked"],
                "brandingExtrasPacked": res["brandingExtrasPacked"],
                "brandingStudio": res["brandingStudio"],
                "slots": res["slots"],
                "brandingUrl": f"/api/v1/rooms/{room}/branding/idle.jpg",
                "state": atlas_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/branding/kits/{kit_id}/apply")
    async def apply_brand_kit_to_room_endpoint(
        room: int,
        kit_id: str,
        body: BrandKitApplyRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        if runtime.room_branding_upload_limiter.is_limited(client_ip):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Room branding upload rate limit exceeded. Please try again later.",
            )

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            runtime.room_manager.check_branding_pin(room, eff_pin, require_pin=require_branding_pin)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        kit_payload = runtime.brand_kit_store.get_kit_payload(kit_id)
        if kit_payload is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"Brand-Kit '{kit_id}' not found.")

        runtime.room_branding_upload_limiter.record(client_ip)
        try:
            atlas_bytes = await asyncio.to_thread(
                compose_branding_atlas,
                slots=kit_payload.get("slotBytes") or {},
                venue_mode=kit_payload["venueMode"],
                brand_color_a=kit_payload["brandColorA"],
                brand_color_b=kit_payload["brandColorB"],
                brand_color_surface=kit_payload["brandColorSurface"],
                event_title=kit_payload["eventTitle"],
                event_ticker=kit_payload["eventTicker"],
                branding_studio=kit_payload["brandingStudio"],
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
            res = runtime.room_manager.apply_brand_kit_to_room(
                room,
                kit_payload,
                atlas_bytes,
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError, BrandKitError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.sync_room_auto_dj_defaults()
        applied_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", applied_state)
        return JSONResponse(
            content={
                "ok": True,
                **res,
                "brandingUrl": f"/api/v1/rooms/{room}/branding/idle.jpg",
                "state": applied_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/branding/drop")
    async def trigger_room_brand_drop_endpoint(
        room: int,
        body: BrandDropRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if not runtime.room_enqueue_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Brand-Drop rate limit exceeded. Please retry shortly.")
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            res = runtime.room_manager.trigger_room_brand_drop(
                room,
                kind=body.kind,
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except RoomError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        drop_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", drop_state)
        runtime.notify_room_event(room, "show", drop_state)
        return JSONResponse(
            content={"ok": True, **res, "state": drop_state},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/branding/stinger/jingle")
    async def set_room_stinger_jingle_endpoint(
        room: int,
        body: BrandStingerJingleRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        if not runtime.settings.enableBrandStinger:
            return _error_response(403, "INVALID_URL", "HD Brand Intro Stinger is disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        if runtime.room_branding_upload_limiter.is_limited(client_ip):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Room branding upload rate limit exceeded. Please try again later.",
            )

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            runtime.room_manager.check_branding_pin(room, eff_pin, require_pin=require_branding_pin)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        duration_sec = 0.0
        jingle_bytes = b""
        jingle_media_type = ""
        if not body.clear and body.audioBase64 and body.audioBase64.strip():
            runtime.room_branding_upload_limiter.record(client_ip)
            try:
                decoded_audio = decode_base64_audio_payload(
                    body.audioBase64, max_bytes=MAX_STINGER_JINGLE_BYTES
                )
                jingle_bytes, jingle_media_type, duration_sec = await asyncio.to_thread(
                    runtime.stinger_manager.validate_jingle,
                    decoded_audio,
                )
            except BrandStingerError as exc:
                return _error_response(exc.status_code, "INVALID_URL", str(exc))
        elif not body.clear:
            return _error_response(400, "INVALID_URL", "audioBase64 is required unless clear=true.")

        try:
            res = runtime.room_manager.set_room_stinger_jingle(
                room,
                jingle_bytes,
                media_type=jingle_media_type,
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except RoomError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        jingle_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", jingle_state)
        return JSONResponse(
            content={
                "ok": True,
                **res,
                "durationSeconds": duration_sec,
                "state": jingle_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/branding/stinger/play")
    async def play_room_brand_stinger_endpoint(
        room: int,
        body: BrandStingerPlayRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        if not runtime.settings.enableBrandStinger:
            return _error_response(403, "INVALID_URL", "HD Brand Intro Stinger is disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            runtime.room_manager.check_branding_pin(room, eff_pin, require_pin=require_branding_pin)
            snap = runtime.room_manager.get_room_branding_snapshot(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        if not runtime.stinger_render_limiter.allow(client_ip):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Brand Intro Stinger rate limit exceeded (max 4 per 5 minutes). Please retry later.",
            )

        logo_bytes: bytes | None = snap["slots"].get("logo")
        jingle_bytes: bytes | None = snap["jingleBytes"] or None
        venue_mode = snap["venueMode"]
        color_a = snap["brandColorA"]
        color_b = snap["brandColorB"]
        color_surface = snap["brandColorSurface"]
        event_title = snap["eventTitle"]
        event_ticker = snap["eventTicker"]
        font_style = str((snap["brandingStudio"] or {}).get("fontStyle") or "modern")

        # When room inherits global branding, fall back gracefully to global studio defaults
        if snap["brandingMode"] == "global":
            g_state = runtime.global_branding.get_state()
            if logo_bytes is None:
                g_logo = runtime.global_branding.get_slot("logo")
                if g_logo is not None:
                    logo_bytes = g_logo[0]
            if jingle_bytes is None:
                g_jingle = runtime.global_branding.get_jingle()
                if g_jingle is not None:
                    jingle_bytes = g_jingle[0]
            if venue_mode == "default" and g_state.get("venueMode"):
                venue_mode = g_state["venueMode"]
            color_a = color_a or g_state.get("brandColorA", "")
            color_b = color_b or g_state.get("brandColorB", "")
            color_surface = color_surface or g_state.get("brandColorSurface", "")
            event_title = event_title or g_state.get("eventTitle", "")
            event_ticker = event_ticker or g_state.get("eventTicker", "")
            if font_style == "modern" and isinstance(g_state.get("brandingStudio"), dict):
                font_style = str(g_state["brandingStudio"].get("fontStyle") or "modern")

        try:
            render_res = await asyncio.to_thread(
                runtime.stinger_manager.get_or_render,
                logo_bytes=logo_bytes,
                brand_color_a=color_a,
                brand_color_b=color_b,
                brand_color_surface=color_surface,
                venue_mode=venue_mode,
                event_title=event_title,
                event_ticker=event_ticker,
                font_style=font_style,
                jingle_bytes=jingle_bytes,
            )
        except BrandStingerError as exc:
            err_code: ErrorCode = "UPSTREAM_UNAVAILABLE" if exc.status_code == 503 else "INTERNAL_ERROR"
            if exc.status_code < 500:
                err_code = "INVALID_URL"
            return _error_response(exc.status_code, err_code, str(exc))

        stinger_hash = str(render_res["hash"])
        public_stinger_url = (
            f"{_get_public_base_url(request)}/api/v1/rooms/{room}/branding/stinger.mp4?h={stinger_hash}"
        )
        intro_title = f"{event_title} — Intro" if event_title else "Brand Intro"
        try:
            target = runtime.room_manager.enqueue_room_stinger(
                room,
                stinger_url=public_stinger_url,
                stinger_hash=stinger_hash,
                title=intro_title,
                duration=float(render_res.get("durationSeconds") or 6.0),
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except RoomError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        stinger_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", stinger_state)
        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "hash": stinger_hash,
                "cached": bool(render_res["cached"]),
                "sizeBytes": int(render_res["sizeBytes"]),
                "durationSeconds": float(render_res["durationSeconds"]),
                "stingerUrl": f"/api/v1/rooms/{room}/branding/stinger.mp4?h={stinger_hash}",
                "item": target.to_state_item(),
                "state": stinger_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/rooms/{room}/branding/stinger.mp4", methods=["GET", "HEAD"])
    async def stream_room_brand_stinger_mp4(
        room: int,
        request: Request,
        h: str = Query(default="", max_length=32),
    ) -> Response:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableBrandStinger:
            return _error_response(404, "SLOT_NOT_FOUND", "HD Brand Intro Stinger is disabled on this server.")
        try:
            room_hash = runtime.room_manager.get_room_stinger_hash(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        eff_hash = (h or "").strip().lower() or room_hash
        if not eff_hash:
            return _error_response(404, "SLOT_NOT_FOUND", f"No brand stinger rendered for room {room}.")

        cached = runtime.stinger_manager.get_cached(eff_hash)
        if cached is None:
            return _error_response(404, "SLOT_NOT_FOUND", "Brand stinger clip is not cached.")

        mp4_path, total_size, etag = cached
        base_headers = {
            "ETag": etag,
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=300",
            "X-Content-Type-Options": "nosniff",
        }
        if matches_if_none_match(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers=base_headers)

        range_header = (request.headers.get("range") or "").strip()
        if range_header:
            parsed_range = parse_single_byte_range(range_header, total_size)
            if parsed_range is None:
                return Response(
                    status_code=416,
                    headers={**base_headers, "Content-Range": f"bytes */{total_size}"},
                )
            start, end = parsed_range
            chunk_len = end - start + 1
            range_headers = {
                **base_headers,
                "Content-Range": f"bytes {start}-{end}/{total_size}",
                "Content-Length": str(chunk_len),
            }
            if request.method == "HEAD":
                return Response(status_code=206, media_type="video/mp4", headers=range_headers)
            try:
                def _read_slice() -> bytes:
                    with mp4_path.open("rb") as fh:
                        fh.seek(start)
                        return fh.read(chunk_len)

                slice_bytes = await asyncio.to_thread(_read_slice)
            except OSError:
                return _error_response(404, "SLOT_NOT_FOUND", "Brand stinger clip is no longer available.")
            return Response(
                content=slice_bytes,
                status_code=206,
                media_type="video/mp4",
                headers=range_headers,
            )

        full_headers = {**base_headers, "Content-Length": str(total_size)}
        if request.method == "HEAD":
            return Response(status_code=200, media_type="video/mp4", headers=full_headers)
        try:
            full_bytes = await asyncio.to_thread(mp4_path.read_bytes)
        except OSError:
            return _error_response(404, "SLOT_NOT_FOUND", "Brand stinger clip is no longer available.")
        return Response(
            content=full_bytes,
            status_code=200,
            media_type="video/mp4",
            headers=full_headers,
        )

    @app.post("/api/v1/rooms/{room}/branding")
    async def upload_room_idle_branding(
        room: int,
        body: RoomBrandingUploadRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        if runtime.room_branding_upload_limiter.is_limited(client_ip):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Room branding upload rate limit exceeded. Please try again later.",
            )

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            runtime.room_manager.check_branding_pin(
                room,
                eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.room_branding_upload_limiter.record(client_ip)

        try:
            decoded = _decode_base64_image_payload(body.imageBase64)
            jpeg_bytes = await _normalize_branding_image_to_jpeg(
                decoded,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except _BrandingValidationError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        try:
            res = runtime.room_manager.set_room_branding_image(
                room,
                jpeg_bytes,
                pin=eff_pin,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.sync_room_auto_dj_defaults()
        branding_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", branding_state)
        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "brandingMode": "custom",
                "brandingVersion": res["brandingVersion"],
                "brandingSeq": res["brandingSeq"],
                "sizeBytes": len(jpeg_bytes),
                "brandingUrl": f"/api/v1/rooms/{room}/branding/idle.jpg",
                "state": branding_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/rooms/{room}/branding")
    async def delete_room_idle_branding(
        room: int,
        request: Request,
        mode: str | None = Query(default=None, max_length=16),
        pin: str = Query(default="", max_length=16),
        resetTheme: bool = Query(default=False),
    ) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp

        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        body_data: dict[str, Any] = {}
        raw_body = await request.body()
        if raw_body and raw_body.strip():
            try:
                parsed = json.loads(raw_body)
            except ValueError:
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            if not isinstance(parsed, dict):
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            body_data = parsed

        body_pin_raw = body_data.get("pin")
        if body_pin_raw is not None and not isinstance(body_pin_raw, str):
            return _error_response(400, "INVALID_URL", "Invalid room PIN parameter.")
        eff_pin = _extract_room_pin(request, pin) or (body_pin_raw or "").strip()
        if len(eff_pin) > 16:
            return _error_response(400, "INVALID_URL", "Invalid room PIN parameter.")

        body_mode_raw = body_data.get("mode")
        if body_mode_raw is not None and not isinstance(body_mode_raw, str):
            return _error_response(400, "INVALID_URL", "mode must be 'global' or 'none'.")
        raw_mode = mode if mode is not None else (body_mode_raw if body_mode_raw is not None else "global")
        eff_mode = raw_mode.strip().lower()
        if eff_mode not in ("global", "none"):
            return _error_response(400, "INVALID_URL", "mode must be 'global' or 'none'.")
        typed_mode: RoomBrandingMode = eff_mode  # type: ignore[assignment]

        body_reset_raw = body_data.get("resetTheme")
        if body_reset_raw is not None and not isinstance(body_reset_raw, bool):
            return _error_response(400, "INVALID_URL", "resetTheme must be a boolean.")
        eff_reset_theme = bool(resetTheme or body_reset_raw)

        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        try:
            res = runtime.room_manager.set_room_branding_mode(
                room,
                typed_mode,
                pin=eff_pin,
                clear_image=True,
                reset_theme=eff_reset_theme,
                require_pin=require_branding_pin,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        runtime.sync_room_auto_dj_defaults()
        cleared_state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", cleared_state)
        return JSONResponse(
            content={
                "ok": True,
                "room": room,
                "brandingMode": res["brandingMode"],
                "brandingLayout": res["brandingLayout"],
                "brandingVersion": "",
                "brandingSeq": res["brandingSeq"],
                "state": cleared_state,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/maintenance")
    async def internal_get_maintenance(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content=runtime.get_internal_maintenance_state(),
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/internal/maintenance", methods=["POST", "PUT"])
    async def internal_update_maintenance(
        body: InternalMaintenanceRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        state = runtime.apply_maintenance_action(
            body.action,
            message=body.message,
            auto_clear_on_update=body.autoClearOnUpdate,
            auto_expire_minutes=body.autoExpireMinutes,
        )
        return JSONResponse(content=state, headers={"Cache-Control": "no-store"})

    @app.delete("/api/v1/internal/maintenance")
    async def internal_delete_maintenance(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        state = runtime.apply_maintenance_action("stop")
        return JSONResponse(content=state, headers={"Cache-Control": "no-store"})

    @app.get("/api/v1/internal/rooms")
    async def internal_list_active_rooms(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        runtime.sync_room_auto_dj_defaults()
        rooms = runtime.room_manager.list_active_rooms_summary()
        return JSONResponse(content={"rooms": rooms}, headers={"Cache-Control": "no-store"})

    @app.post("/api/v1/internal/rooms/{room}/clear")
    async def internal_clear_room(room: int, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            cleared = runtime.room_manager.admin_clear_room(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        runtime.notify_room_event(room, "state")
        return JSONResponse(
            content={"ok": True, "room": room, "cleared": cleared},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/rooms/{room}/shutdown")
    async def internal_shutdown_room(room: int, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        reason = ""
        raw_body = await request.body()
        if raw_body and raw_body.strip():
            try:
                parsed = json.loads(raw_body)
            except ValueError:
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            if not isinstance(parsed, dict):
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            reason = str(parsed.get("reason") or parsed.get("shutdownMessage") or "")
        try:
            res = runtime.room_manager.admin_shutdown_room(room, reason=reason)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, **res, "state": state},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/rooms/{room}/reopen")
    async def internal_reopen_room(room: int, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            res = runtime.room_manager.admin_reopen_room(room)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, **res, "state": state},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/rooms/{room}/staff")
    async def internal_set_room_admin_staff(
        room: int,
        body: RoomAdminStaffRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        staff_arg = body.staff if body.staff is not None else body.adminRoomStaff
        if staff_arg is None:
            staff_arg = []
        try:
            res = runtime.room_manager.admin_set_room_staff(room, staff_arg)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        state = runtime.get_room_state(room, mark_polled=False)
        runtime.notify_room_event(room, "state", state)
        return JSONResponse(
            content={"ok": True, **res, "state": state},
            headers={"Cache-Control": "no-store"},
        )

    def _build_moderation_save_kwargs(body: ModerationUpdateRequest) -> dict[str, Any]:
        fields = body.model_fields_set
        policy_patch: dict[str, Any] | None = dict(body.policy) if body.policy is not None else None
        if body.worldShutdown is not None or body.shutdownMessage is not None or body.reason is not None:
            if policy_patch is None:
                policy_patch = {}
            if body.worldShutdown is not None:
                policy_patch["worldShutdown"] = body.worldShutdown
            if body.shutdownMessage is not None:
                policy_patch["shutdownMessage"] = body.shutdownMessage
            elif body.reason is not None and "shutdownMessage" not in policy_patch:
                policy_patch["shutdownMessage"] = body.reason

        lead_arg: Any = _UNSET
        if "leadStaff" in fields:
            lead_arg = body.leadStaff
        elif "leadStaffNames" in fields:
            lead_arg = body.leadStaffNames

        staff_arg: Any = _UNSET
        if "staff" in fields:
            staff_arg = body.staff
        elif "staffNames" in fields:
            staff_arg = body.staffNames

        vip_arg: Any = _UNSET
        if "vipAutoApprove" in fields:
            vip_arg = body.vipAutoApprove
        elif "vipNames" in fields:
            vip_arg = body.vipNames

        blocked_arg: Any = _UNSET
        if "blockedUsers" in fields:
            blocked_arg = body.blockedUsers
        elif "blockedNames" in fields:
            blocked_arg = body.blockedNames

        return {
            "inherit_global": body.inheritGlobal if "inheritGlobal" in fields else None,
            "match_mode": body.matchMode if "matchMode" in fields else _UNSET,
            "hash_salt": body.hashSalt if "hashSalt" in fields else _UNSET,
            "policy": policy_patch,
            "lead_staff": lead_arg,
            "staff": staff_arg,
            "vip_auto_approve": vip_arg,
            "blocked_users": blocked_arg,
        }

    @app.get("/api/v1/internal/moderation")
    async def internal_get_global_moderation(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        admin_state = runtime.global_moderation.get_admin_state()
        _, eff_public = resolve_effective_moderation(runtime.global_moderation)
        return JSONResponse(
            content={"ok": True, "slug": "", **admin_state, "effective": eff_public},
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/internal/moderation", methods=["PUT", "POST"])
    async def internal_save_global_moderation(
        body: ModerationUpdateRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            kwargs = _build_moderation_save_kwargs(body)
            admin_state = runtime.global_moderation.save(**kwargs)
        except ModerationError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        _, eff_public = resolve_effective_moderation(runtime.global_moderation)
        runtime.wake_all_room_long_polls()
        return JSONResponse(
            content={"ok": True, "slug": "", **admin_state, "effective": eff_public},
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/moderation")
    async def internal_clear_global_moderation(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        admin_state = runtime.global_moderation.clear()
        _, eff_public = resolve_effective_moderation(runtime.global_moderation)
        runtime.wake_all_room_long_polls()
        return JSONResponse(
            content={"ok": True, "slug": "", **admin_state, "effective": eff_public},
            headers={"Cache-Control": "no-store"},
        )

    # ------------------------------------------------------------------
    # Privacy-Safe Analytics, Dead-Link Checker & Idle Branding (v1.9)
    # ------------------------------------------------------------------

    @app.get("/api/v1/internal/analytics")
    async def internal_get_analytics(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        summary = runtime.analytics.summary()
        summary["telemetry"] = runtime.build_live_telemetry()
        return JSONResponse(
            content=summary,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/telemetry")
    async def internal_get_telemetry(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content=runtime.build_live_telemetry(),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/cache")
    async def internal_get_cache_status(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content=runtime.inspect_or_clear_caches(action="status", scope="status"),
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/cache")
    async def internal_manage_cache(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        raw_body = await request.body()
        if raw_body and raw_body.strip():
            try:
                parsed = json.loads(raw_body)
            except ValueError:
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            if not isinstance(parsed, dict):
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            try:
                req = InternalCacheRequest.model_validate(parsed)
            except Exception as exc:
                return _error_response(400, "INVALID_URL", f"Invalid cache request: {exc}")
        else:
            req = InternalCacheRequest()

        if req.action == "clear" and req.scope == "status":
            return _error_response(
                400,
                "INVALID_URL",
                "Clear action requires a valid scope ('transcode', 'resolver', 'all_non_validator', 'errors', 'dns', 'negative', 'thumbnails', or 'trim_heap').",
            )
        return JSONResponse(
            content=runtime.inspect_or_clear_caches(action=req.action, scope=req.scope),
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/network-recovery")
    async def internal_trigger_network_recovery(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        reason = "manual_internal_hook"
        force = True
        raw_body = await request.body()
        if raw_body and raw_body.strip():
            try:
                parsed = json.loads(raw_body)
                if isinstance(parsed, dict):
                    if isinstance(parsed.get("reason"), str) and parsed["reason"].strip():
                        reason = sanitize_text(parsed["reason"], 64) or reason
                    if "force" in parsed:
                        force = bool(parsed["force"])
            except ValueError:
                pass
        report = await runtime.handle_network_recovery(reason=reason, force=force)
        return JSONResponse(
            content=report,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/metrics")
    async def internal_prometheus_metrics(request: Request) -> Response:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return Response(
            content=runtime.build_prometheus_metrics(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/community/check-links")
    async def internal_check_community_links(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        snapshot = [entry.model_copy() for entry in runtime.community_entries]
        report = await check_community_links(
            snapshot,
            settings=runtime.settings,
            http_client=runtime._http_client,
            max_check=200,
            dns_resolver=runtime.resolver._dns_resolver,
            resolve_dns=runtime.resolver._resolve_dns,
        )
        updates_by_id = {entry.id: (entry.linkStatus, entry.lastCheckedAt) for entry in snapshot}
        async with runtime.community_lock:
            for item in runtime.community_entries:
                upd = updates_by_id.get(item.id)
                if upd is not None:
                    item.linkStatus, item.lastCheckedAt = upd
            runtime.store.save_community_entries(runtime.community_entries)
            runtime.store.has_config_changed()
            runtime._community_playcount_dirty = False
        return JSONResponse(
            content={
                "ok": True,
                "checked": report["checked"],
                "alive": report["alive"],
                "dead": report["dead"],
                "unknown": report["unknown"],
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/validator")
    async def internal_get_validator_status(
        request: Request,
        listId: str = Query(default="all", max_length=64),
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content=runtime.catalog_validator.get_status(list_id=listId),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/validator/report")
    async def internal_get_validator_report(
        request: Request,
        listId: str = Query(default="all", max_length=64),
        status: str = Query(default="failed", max_length=16),
        format: str = Query(default="markdown", max_length=16),
        limit: int = Query(default=1000, ge=1, le=5000),
        offset: int = Query(default=0, ge=0),
        download: bool = Query(default=False),
    ) -> Response:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        clean_status = status.strip().lower() or "failed"
        if clean_status not in VALID_REPORT_STATUSES:
            return _error_response(400, "INVALID_URL", f"Invalid reportStatus parameter: {status}")
        clean_format = format.strip().lower() or "markdown"
        if clean_format not in VALID_REPORT_FORMATS:
            return _error_response(400, "INVALID_URL", f"Invalid reportFormat parameter: {format}")
        clean_list_id = listId.strip()[:64] or "all"
        report = runtime.catalog_validator.build_report(
            list_id=clean_list_id,
            status_filter=clean_status,
            report_format=clean_format,
            limit=limit,
            offset=offset,
        )
        if download and clean_format in ("markdown", "csv"):
            return Response(
                content=report["content"],
                media_type=report["mimeType"],
                headers={
                    "Content-Disposition": f'attachment; filename="{report["filename"]}"',
                    "Cache-Control": "no-store",
                },
            )
        return JSONResponse(content=report, headers={"Cache-Control": "no-store"})

    @app.post("/api/v1/internal/validator")
    async def internal_manage_validator(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")

        action = "status"
        max_checks = 25
        list_id = "all"
        report_status = "failed"
        report_format = "markdown"
        report_limit = 1000
        report_offset = 0
        def _parse_int_field(raw: Any, name: str) -> int:
            if isinstance(raw, bool):
                raise ValueError(f"Invalid {name} parameter.")
            if isinstance(raw, int):
                return raw
            try:
                return int(raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid {name} parameter.") from exc

        try:
            raw_body = await request.body()
            if raw_body.strip():
                body = json.loads(raw_body)
                if not isinstance(body, dict):
                    return _error_response(400, "INVALID_URL", "Invalid JSON body.")
                if body.get("action") is not None:
                    action = str(body["action"]).strip().lower()
                raw_max = body.get("maxChecks")
                if raw_max is not None and not isinstance(raw_max, bool):
                    max_checks = max(1, min(_parse_int_field(raw_max, "maxChecks"), 200))
                if isinstance(body.get("listId"), str) and body["listId"].strip():
                    list_id = body["listId"].strip()[:64]
                if body.get("reportStatus") is not None:
                    report_status = str(body["reportStatus"]).strip().lower()
                    if report_status not in VALID_REPORT_STATUSES:
                        return _error_response(
                            400, "INVALID_URL", f"Invalid reportStatus parameter: {body['reportStatus']}"
                        )
                if body.get("reportFormat") is not None:
                    report_format = str(body["reportFormat"]).strip().lower()
                    if report_format not in VALID_REPORT_FORMATS:
                        return _error_response(
                            400, "INVALID_URL", f"Invalid reportFormat parameter: {body['reportFormat']}"
                        )
                if body.get("limit") is not None:
                    report_limit = max(1, min(_parse_int_field(body["limit"], "limit"), 5000))
                if body.get("offset") is not None:
                    report_offset = max(0, _parse_int_field(body["offset"], "offset"))
        except json.JSONDecodeError:
            return _error_response(400, "INVALID_URL", "Invalid JSON body.")
        except ValueError as exc:
            return _error_response(400, "INVALID_URL", str(exc) or "Invalid JSON body.")

        if action not in ("status", "pause", "resume", "restart", "sample", "recheck-failed", "export-report"):
            return _error_response(400, "INVALID_URL", f"Unsupported validator action: {action}")

        if action == "export-report":
            report = runtime.catalog_validator.build_report(
                list_id=list_id,
                status_filter=report_status,
                report_format=report_format,
                limit=report_limit,
                offset=report_offset,
            )
            return JSONResponse(
                content={**report, "action": "export-report"},
                headers={"Cache-Control": "no-store"},
            )

        batch_report: dict[str, int] | None = None
        scoped_list = None if list_id == "all" else list_id
        if action == "pause":
            runtime.catalog_validator.pause()
        elif action == "resume":
            runtime.catalog_validator.resume()
        elif action == "restart":
            await runtime.restart_validator_worker(reason="manual restart")
        elif action == "sample":
            batch_report = await runtime.catalog_validator.run_batch(
                runtime.settings,
                max_checks=max_checks,
                list_id=scoped_list,
            )
        elif action == "recheck-failed":
            batch_report = await runtime.catalog_validator.recheck_failed(
                runtime.settings,
                max_checks=max_checks,
                list_id=scoped_list,
            )

        payload: dict[str, Any] = {
            **runtime.catalog_validator.get_status(list_id=list_id),
            "ok": True,
            "action": action,
        }
        if batch_report is not None:
            payload["batchReport"] = batch_report
        return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})

    @app.post("/api/v1/internal/server-lists/validate")
    async def internal_validate_server_lists(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        max_checks = 25
        list_id: str | None = None
        force_recheck_failed = False
        try:
            raw_body = await request.body()
            if raw_body.strip():
                body = json.loads(raw_body)
                if isinstance(body, dict):
                    if isinstance(body.get("maxChecks"), int):
                        max_checks = max(1, min(int(body["maxChecks"]), 200))
                    if isinstance(body.get("listId"), str) and body["listId"].strip():
                        list_id = body["listId"].strip()[:64]
                    if isinstance(body.get("forceRecheckFailed"), bool):
                        force_recheck_failed = body["forceRecheckFailed"]
        except ValueError:
            return _error_response(400, "INVALID_URL", "Invalid JSON body.")

        report = await runtime.catalog_validator.run_batch(
            runtime.settings,
            max_checks=max_checks,
            list_id=list_id,
            force_recheck_failed=force_recheck_failed,
        )
        return JSONResponse(
            content={
                "ok": True,
                **report,
                "summary": runtime.catalog_validator.get_summary(list_id or "all"),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/community/prune-dead")
    async def internal_prune_dead_community_links(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        async with runtime.community_lock:
            before = len(runtime.community_entries)
            kept = [item for item in runtime.community_entries if item.linkStatus != "dead"]
            removed = before - len(kept)
            runtime.community_entries = kept
            runtime.store.save_community_entries(kept)
            runtime.store.has_config_changed()
            runtime._community_playcount_dirty = False
            runtime.search_service.clear_cache()
            await runtime.rebuild_catalog_with_community()
        return JSONResponse(
            content={"ok": True, "removed": removed, "remaining": len(kept)},
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/branding/idle.jpg", methods=["GET", "HEAD"])
    async def get_idle_branding_image(request: Request) -> Response:
        has_branding, version = runtime.get_idle_branding_info()
        if not has_branding:
            return _error_response(404, "SLOT_NOT_FOUND", "No custom idle branding image configured.")
        return _serve_branding_bytes(
            request,
            file_path=runtime.idle_branding_path,
            version=version,
            media_type=runtime.global_branding.get_media_type(),
            cache_control="public, max-age=300",
            not_found_detail="Idle branding image is no longer available.",
        )

    @app.api_route("/api/v1/branding/slot/{slot}", methods=["GET", "HEAD"])
    async def get_global_branding_slot(slot: str, request: Request) -> Response:
        try:
            found = runtime.global_branding.get_slot(slot)
        except BrandingAtlasError as exc:
            return _error_response(exc.status_code, "SLOT_NOT_FOUND", str(exc))
        if found is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"No global branding slot '{slot}' configured.")
        slot_bytes, version, media_type = found
        return _serve_branding_bytes(
            request,
            data=slot_bytes,
            version=version,
            media_type=media_type,
            cache_control="no-cache",
            not_found_detail="Global branding slot unavailable.",
        )

    @app.post("/api/v1/branding/extract-colors")
    async def extract_branding_colors_endpoint(
        body: ExtractBrandColorsRequest,
        request: Request,
    ) -> JSONResponse:
        client_ip = _get_client_ip(request)
        if not _verify_internal_token(request, runtime) and not runtime.color_extract_limiter.allow(client_ip):
            return _error_response(
                429,
                "RATE_LIMITED",
                "Color extraction rate limit exceeded. Please retry shortly.",
            )

        raw_image_bytes: bytes | None = None
        if body.imageBase64 and body.imageBase64.strip():
            try:
                raw_image_bytes = _decode_base64_image_payload(body.imageBase64)
            except _BrandingValidationError as exc:
                return _error_response(exc.status_code, "INVALID_URL", str(exc))
        elif body.useServerLogo:
            slot_key = (body.slot or "logo").strip().lower()
            if slot_key not in ALL_BRANDING_SLOTS:
                slot_key = "logo"
            slug = (body.profileSlug or "").strip().lower()
            found_slot: tuple[bytes, str, str] | None = None
            if slug:
                profile = runtime.profile_manager.get_profile(slug)
                if profile is not None:
                    try:
                        found_slot = runtime.profile_manager.get_branding_slot(profile.slug, slot_key)
                    except (ProfileError, BrandingAtlasError):
                        found_slot = None
            if found_slot is None:
                try:
                    found_slot = runtime.global_branding.get_slot(slot_key)
                except BrandingAtlasError:
                    found_slot = None
            if found_slot is None:
                return _error_response(
                    404,
                    "SLOT_NOT_FOUND",
                    f"No server branding image found in slot '{slot_key}'.",
                )
            raw_image_bytes = found_slot[0]
        else:
            return _error_response(
                400,
                "INVALID_URL",
                "Provide imageBase64 or set useServerLogo=true.",
            )

        try:
            palette = await asyncio.to_thread(extract_dominant_palette, raw_image_bytes)
        except BrandingAtlasError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        return JSONResponse(
            content={"ok": True, **palette},
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/branding/kits")
    async def list_public_brand_kits() -> JSONResponse:
        if not runtime.settings.enableRoomBrandKits:
            return JSONResponse(
                content={
                    "ok": True,
                    "enabled": False,
                    "maxKits": runtime.brand_kit_store.max_kits,
                    "kits": [],
                },
                headers={"Cache-Control": "no-store"},
            )
        return JSONResponse(
            content={
                "ok": True,
                "enabled": True,
                "maxKits": runtime.brand_kit_store.max_kits,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/branding/kits")
    async def save_public_brand_kit(
        body: BrandKitSaveRequest,
        request: Request,
    ) -> JSONResponse:
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")

        client_ip = _get_client_ip(request)
        is_internal = _verify_internal_token(request, runtime)
        if not is_internal:
            if runtime.room_pin_fail_limiter.is_limited(client_ip):
                return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
            if runtime.room_branding_upload_limiter.is_limited(client_ip):
                return _error_response(
                    429,
                    "RATE_LIMITED",
                    "Brand-Kit save rate limit exceeded. Please try again later.",
                )

        eff_pin = _extract_room_pin(request, body.pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )

        room_snap: dict[str, Any] | None = None
        if body.roomId is not None:
            shut_resp = _room_shutdown_error_response(body.roomId)
            if shut_resp is not None:
                return shut_resp
            try:
                if not is_internal:
                    runtime.room_manager.check_branding_pin(
                        body.roomId, eff_pin, require_pin=require_branding_pin
                    )
                room_snap = runtime.room_manager.get_room_branding_snapshot(body.roomId)
            except RoomNotFoundError as exc:
                return _error_response(404, "SLOT_NOT_FOUND", str(exc))
            except RoomPinError as exc:
                if exc.status_code == 403 and runtime.room_manager.has_pin(body.roomId):
                    runtime.room_pin_fail_limiter.record(client_ip)
                return _error_response(exc.status_code, "INVALID_URL", str(exc))
        elif require_branding_pin and not is_internal:
            return _error_response(403, "INVALID_URL", "Room PIN required to save Brand-Kits.")

        if not is_internal:
            runtime.room_branding_upload_limiter.record(client_ip)

        explicit_slots = _extract_slot_b64_map(body)
        merged_slots: dict[str, bytes | str | None] = (
            dict(room_snap["slots"]) if room_snap is not None else {}
        )
        for slot_k, raw_v in explicit_slots.items():
            if raw_v is not None and raw_v.strip():
                merged_slots[slot_k] = raw_v

        venue_mode = (
            body.venueMode
            if body.venueMode is not None
            else (room_snap["venueMode"] if room_snap is not None else "default")
        )
        color_a = (
            body.brandColorA
            if body.brandColorA is not None
            else (room_snap["brandColorA"] if room_snap is not None else "")
        )
        color_b = (
            body.brandColorB
            if body.brandColorB is not None
            else (room_snap["brandColorB"] if room_snap is not None else "")
        )
        color_surface = (
            body.brandColorSurface
            if body.brandColorSurface is not None
            else (room_snap["brandColorSurface"] if room_snap is not None else "")
        )
        event_title = (
            body.eventTitle
            if body.eventTitle is not None
            else (room_snap["eventTitle"] if room_snap is not None else "")
        )
        event_ticker = (
            body.eventTicker
            if body.eventTicker is not None
            else (room_snap["eventTicker"] if room_snap is not None else "")
        )
        if body.brandingStudio is not None:
            studio_cfg = normalize_branding_studio_config(
                body.brandingStudio,
                base=(room_snap["brandingStudio"] if room_snap is not None else None),
            )
        elif room_snap is not None:
            studio_cfg = room_snap["brandingStudio"]
        else:
            studio_cfg = None

        jingle_payload: bytes | str | None = None
        if not body.clearJingle:
            if body.jingleBase64 and body.jingleBase64.strip():
                jingle_payload = body.jingleBase64
            elif room_snap is not None and room_snap["jingleBytes"]:
                jingle_payload = room_snap["jingleBytes"]

        try:
            saved = await asyncio.to_thread(
                runtime.brand_kit_store.save_kit,
                name=body.name,
                description=body.description,
                kit_id=body.kitId,
                overwrite=bool(body.kitId),
                venue_mode=venue_mode,
                brand_color_a=color_a,
                brand_color_b=color_b,
                brand_color_surface=color_surface,
                event_title=event_title,
                event_ticker=event_ticker,
                branding_studio=studio_cfg,
                slots=merged_slots,
                replace_slots=True,
                jingle_bytes=jingle_payload,
                clear_jingle=bool(body.clearJingle or jingle_payload is None),
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except BrandKitError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        return JSONResponse(
            content={
                "ok": True,
                "kit": saved,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/branding/kits/import")
    async def import_public_brand_kit(request: Request) -> JSONResponse:
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")

        client_ip = _get_client_ip(request)
        is_internal = _verify_internal_token(request, runtime)
        if not is_internal:
            if runtime.room_pin_fail_limiter.is_limited(client_ip):
                return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
            if runtime.room_branding_upload_limiter.is_limited(client_ip):
                return _error_response(
                    429,
                    "RATE_LIMITED",
                    "Brand-Kit import rate limit exceeded. Please try again later.",
                )

        cl_hdr = request.headers.get("content-length")
        if cl_hdr:
            try:
                if int(cl_hdr) > MAX_IMPORT_BUNDLE_BYTES + 65536:
                    return _error_response(
                        413,
                        "INVALID_URL",
                        "Brand-Kit bundle exceeds the 6 MB maximum size limit.",
                    )
            except ValueError:
                pass

        raw_body = await request.body()
        if len(raw_body) > MAX_IMPORT_BUNDLE_BYTES + 65536:
            return _error_response(
                413,
                "INVALID_URL",
                "Brand-Kit bundle exceeds the 6 MB maximum size limit.",
            )
        try:
            parsed = json.loads(raw_body.decode("utf-8-sig")) if raw_body else None
        except (UnicodeDecodeError, ValueError):
            return _error_response(400, "INVALID_URL", "Invalid JSON in Brand-Kit import payload.")
        if not isinstance(parsed, dict):
            return _error_response(400, "INVALID_URL", "Brand-Kit import payload must be a JSON object.")

        if "bundle" in parsed and isinstance(parsed["bundle"], dict):
            bundle_obj = parsed["bundle"]
            name_override = str(parsed.get("name") or "").strip() or None
            raw_room_id = parsed.get("roomId")
            body_pin = str(parsed.get("pin") or "").strip()
        else:
            bundle_obj = parsed
            name_override = None
            raw_room_id = request.query_params.get("roomId")
            body_pin = request.query_params.get("pin", "")

        eff_pin = _extract_room_pin(request, body_pin)
        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )

        if raw_room_id is not None and str(raw_room_id).strip() != "":
            try:
                rid = int(raw_room_id)
            except (TypeError, ValueError):
                return _error_response(400, "INVALID_URL", "Invalid roomId parameter.")
            shut_resp = _room_shutdown_error_response(rid)
            if shut_resp is not None:
                return shut_resp
            try:
                if not is_internal:
                    runtime.room_manager.check_branding_pin(rid, eff_pin, require_pin=require_branding_pin)
            except RoomNotFoundError as exc:
                return _error_response(404, "SLOT_NOT_FOUND", str(exc))
            except RoomPinError as exc:
                if exc.status_code == 403 and runtime.room_manager.has_pin(rid):
                    runtime.room_pin_fail_limiter.record(client_ip)
                return _error_response(exc.status_code, "INVALID_URL", str(exc))
        elif require_branding_pin and not is_internal:
            return _error_response(403, "INVALID_URL", "Room PIN required to import Brand-Kits.")

        if not is_internal:
            runtime.room_branding_upload_limiter.record(client_ip)

        try:
            saved = await asyncio.to_thread(
                runtime.brand_kit_store.import_kit,
                bundle_obj,
                name_override=name_override,
                overwrite=False,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except BrandKitError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        return JSONResponse(
            content={
                "ok": True,
                "kit": saved,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/branding/kits/{kit_id}")
    async def get_public_brand_kit(kit_id: str) -> JSONResponse:
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")
        kit = runtime.brand_kit_store.get_kit(kit_id)
        if kit is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"Brand-Kit '{kit_id}' not found.")
        return JSONResponse(
            content={"ok": True, "kit": kit},
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/branding/kits/{kit_id}/slot/{slot}", methods=["GET", "HEAD"])
    async def get_public_brand_kit_slot(kit_id: str, slot: str, request: Request) -> Response:
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")
        try:
            found = runtime.brand_kit_store.get_kit_slot(kit_id, slot)
        except BrandKitError as exc:
            return _error_response(exc.status_code, "SLOT_NOT_FOUND", str(exc))
        if found is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"No slot '{slot}' found in Brand-Kit '{kit_id}'.",
            )
        slot_bytes, version, media_type = found
        return _serve_branding_bytes(
            request,
            data=slot_bytes,
            version=version,
            media_type=media_type,
            cache_control="no-cache",
            not_found_detail="Brand-Kit slot unavailable.",
        )

    @app.get("/api/v1/branding/kits/{kit_id}/export")
    async def export_public_brand_kit(kit_id: str) -> Response:
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")
        try:
            bundle = await asyncio.to_thread(runtime.brand_kit_store.export_kit, kit_id)
        except BrandKitError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        safe_id = bundle["kit"]["id"]
        return JSONResponse(
            content=bundle,
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": f'attachment; filename="{safe_id}.vrbrand.json"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.delete("/api/v1/branding/kits/{kit_id}")
    async def delete_public_brand_kit(
        kit_id: str,
        request: Request,
        roomId: int | None = Query(default=None, ge=0, le=511),
        pin: str = Query(default="", max_length=16),
    ) -> JSONResponse:
        if not runtime.settings.enableRoomBranding:
            return _error_response(403, "INVALID_URL", "Per-room idle branding is disabled on this server.")
        if not runtime.settings.enableRoomBrandKits:
            return _error_response(403, "INVALID_URL", "Group Brand-Kits are disabled on this server.")

        client_ip = _get_client_ip(request)
        is_internal = _verify_internal_token(request, runtime)
        if not is_internal and runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")

        body_data: dict[str, Any] = {}
        raw_body = await request.body()
        if raw_body and raw_body.strip():
            try:
                parsed = json.loads(raw_body)
            except ValueError:
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            if not isinstance(parsed, dict):
                return _error_response(400, "INVALID_URL", "Invalid JSON body.")
            body_data = parsed

        body_pin = str(body_data.get("pin") or "").strip() if isinstance(body_data.get("pin"), str) else ""
        eff_pin = _extract_room_pin(request, (pin or "").strip() or body_pin)
        eff_room_id = roomId
        if eff_room_id is None and body_data.get("roomId") is not None:
            try:
                eff_room_id = int(body_data["roomId"])
            except (TypeError, ValueError):
                return _error_response(400, "INVALID_URL", "Invalid roomId parameter.")

        require_branding_pin = bool(
            runtime.settings.roomBrandingRequirePin or runtime.settings.requirePinForHostControls
        )
        if eff_room_id is not None:
            shut_resp = _room_shutdown_error_response(eff_room_id)
            if shut_resp is not None:
                return shut_resp
            try:
                if not is_internal:
                    runtime.room_manager.check_branding_pin(
                        eff_room_id, eff_pin, require_pin=require_branding_pin
                    )
            except RoomNotFoundError as exc:
                return _error_response(404, "SLOT_NOT_FOUND", str(exc))
            except RoomPinError as exc:
                if exc.status_code == 403 and runtime.room_manager.has_pin(eff_room_id):
                    runtime.room_pin_fail_limiter.record(client_ip)
                return _error_response(exc.status_code, "INVALID_URL", str(exc))
        elif require_branding_pin and not is_internal:
            return _error_response(403, "INVALID_URL", "Room PIN required to delete Brand-Kits.")

        try:
            deleted = runtime.brand_kit_store.delete_kit(kit_id)
        except BrandKitError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not deleted:
            return _error_response(404, "SLOT_NOT_FOUND", f"Brand-Kit '{kit_id}' not found.")

        return JSONResponse(
            content={
                "ok": True,
                "kitId": kit_id.strip().lower(),
                "deleted": True,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/branding")
    async def internal_get_branding_state(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content={
                "ok": True,
                **runtime.global_branding.get_state(),
                "sceneLayerLabels": list(runtime.settings.defaultSceneLayerLabels),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/branding/atlas")
    @app.post("/api/v1/internal/branding/studio")
    async def internal_save_global_branding_atlas(
        body: DefaultBrandingAtlasRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            state = await asyncio.to_thread(
                runtime.global_branding.save_atlas,
                slot_updates=_extract_slot_b64_map(body),
                clear_slots=body.clearSlots,
                venue_mode=body.venueMode,
                brand_color_a=body.brandColorA,
                brand_color_b=body.brandColorB,
                brand_color_surface=body.brandColorSurface,
                event_title=body.eventTitle,
                event_ticker=body.eventTicker,
                branding_studio=body.brandingStudio,
                jingle_bytes=body.stingerJingleBase64,
                clear_jingle=body.clearStingerJingle,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except BrandingAtlasError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if body.sceneLayerLabels is not None:
            runtime.settings.defaultSceneLayerLabels = normalize_scene_layer_labels(
                body.sceneLayerLabels, fallback_to_defaults=True
            )
            try:
                runtime._persist_settings_sync()
            except OSError as exc:
                logger.warning("Failed to persist defaultSceneLayerLabels: %s", exc)
        runtime.wake_all_room_long_polls()
        return JSONResponse(
            content={
                "ok": True,
                **state,
                "sceneLayerLabels": list(runtime.settings.defaultSceneLayerLabels),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/branding/meta")
    async def internal_save_global_branding_meta(
        body: DefaultBrandingMetaRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            state = await asyncio.to_thread(
                runtime.global_branding.save_meta,
                venue_mode=body.venueMode,
                brand_color_a=body.brandColorA,
                brand_color_b=body.brandColorB,
                brand_color_surface=body.brandColorSurface,
                event_title=body.eventTitle,
                event_ticker=body.eventTicker,
                branding_studio=body.brandingStudio,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except BrandingAtlasError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if body.sceneLayerLabels is not None:
            runtime.settings.defaultSceneLayerLabels = normalize_scene_layer_labels(
                body.sceneLayerLabels, fallback_to_defaults=True
            )
            try:
                runtime._persist_settings_sync()
            except OSError as exc:
                logger.warning("Failed to persist defaultSceneLayerLabels: %s", exc)
        runtime.wake_all_room_long_polls()
        return JSONResponse(
            content={
                "ok": True,
                **state,
                "sceneLayerLabels": list(runtime.settings.defaultSceneLayerLabels),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/branding/kits")
    async def internal_list_brand_kits(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content={
                "ok": True,
                "maxKits": runtime.brand_kit_store.max_kits,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/branding/kits")
    async def internal_save_brand_kit(
        body: InternalBrandKitSaveRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")

        base_state: dict[str, Any] = {}
        base_slots: dict[str, bytes] = {}
        base_jingle: bytes | None = None
        if body.roomId is not None:
            try:
                snap = runtime.room_manager.get_room_branding_snapshot(body.roomId)
            except RoomNotFoundError as exc:
                return _error_response(404, "SLOT_NOT_FOUND", str(exc))
            base_state = snap
            base_slots = dict(snap["slots"])
            base_jingle = snap["jingleBytes"] or None
        elif body.fromGlobal:
            base_state = runtime.global_branding.get_state()
            base_slots = runtime.global_branding.get_all_slots()
            g_jingle = runtime.global_branding.get_jingle()
            base_jingle = g_jingle[0] if g_jingle is not None else None

        merged_slots: dict[str, bytes | str | None] = dict(base_slots)
        for clear_k in body.clearSlots:
            merged_slots.pop(str(clear_k or "").strip().lower(), None)
        for slot_k, raw_v in _extract_slot_b64_map(body).items():
            if raw_v is not None and raw_v.strip():
                merged_slots[slot_k] = raw_v

        venue_mode = body.venueMode if body.venueMode is not None else (base_state.get("venueMode") or "default")
        color_a = body.brandColorA if body.brandColorA is not None else str(base_state.get("brandColorA") or "")
        color_b = body.brandColorB if body.brandColorB is not None else str(base_state.get("brandColorB") or "")
        color_surface = (
            body.brandColorSurface
            if body.brandColorSurface is not None
            else str(base_state.get("brandColorSurface") or "")
        )
        event_title = body.eventTitle if body.eventTitle is not None else str(base_state.get("eventTitle") or "")
        event_ticker = body.eventTicker if body.eventTicker is not None else str(base_state.get("eventTicker") or "")
        if body.brandingStudio is not None:
            studio_cfg = normalize_branding_studio_config(
                body.brandingStudio,
                base=base_state.get("brandingStudio") if isinstance(base_state.get("brandingStudio"), dict) else None,
            )
        else:
            studio_cfg = (
                base_state.get("brandingStudio")
                if isinstance(base_state.get("brandingStudio"), dict)
                else None
            )

        jingle_payload: bytes | str | None = None
        if not body.clearJingle:
            if body.jingleBase64 and body.jingleBase64.strip():
                jingle_payload = body.jingleBase64
            elif base_jingle:
                jingle_payload = base_jingle

        target_kit_id = body.kitId or body.id
        try:
            saved = await asyncio.to_thread(
                runtime.brand_kit_store.save_kit,
                name=body.name,
                description=body.description,
                kit_id=target_kit_id,
                overwrite=bool(target_kit_id),
                venue_mode=venue_mode,
                brand_color_a=color_a,
                brand_color_b=color_b,
                brand_color_surface=color_surface,
                event_title=event_title,
                event_ticker=event_ticker,
                branding_studio=studio_cfg,
                slots=merged_slots,
                replace_slots=True,
                jingle_bytes=jingle_payload,
                clear_jingle=bool(body.clearJingle or jingle_payload is None),
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except BrandKitError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        return JSONResponse(
            content={
                "ok": True,
                "kit": saved,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/branding/kits/import")
    async def internal_import_brand_kit(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        raw_body = await request.body()
        if len(raw_body) > MAX_IMPORT_BUNDLE_BYTES + 65536:
            return _error_response(413, "INVALID_URL", "Brand-Kit bundle exceeds the 6 MB maximum size limit.")
        try:
            parsed = json.loads(raw_body.decode("utf-8-sig")) if raw_body else None
        except (UnicodeDecodeError, ValueError):
            return _error_response(400, "INVALID_URL", "Invalid JSON in Brand-Kit import payload.")
        if not isinstance(parsed, dict):
            return _error_response(400, "INVALID_URL", "Brand-Kit import payload must be a JSON object.")

        if "bundle" in parsed and isinstance(parsed["bundle"], dict):
            bundle_obj = parsed["bundle"]
            name_override = str(parsed.get("name") or "").strip() or None
        else:
            bundle_obj = parsed
            name_override = None

        try:
            saved = await asyncio.to_thread(
                runtime.brand_kit_store.import_kit,
                bundle_obj,
                name_override=name_override,
                overwrite=False,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except BrandKitError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        return JSONResponse(
            content={
                "ok": True,
                "kit": saved,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/branding/kits/{kit_id}/export")
    async def internal_export_brand_kit(kit_id: str, request: Request) -> Response:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            bundle = await asyncio.to_thread(runtime.brand_kit_store.export_kit, kit_id)
        except BrandKitError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(content=bundle, headers={"Cache-Control": "no-store"})

    @app.delete("/api/v1/internal/branding/kits/{kit_id}")
    async def internal_delete_brand_kit(kit_id: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            deleted = runtime.brand_kit_store.delete_kit(kit_id)
        except BrandKitError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not deleted:
            return _error_response(404, "SLOT_NOT_FOUND", f"Brand-Kit '{kit_id}' not found.")
        return JSONResponse(
            content={
                "ok": True,
                "kitId": kit_id.strip().lower(),
                "deleted": True,
                "kits": runtime.brand_kit_store.list_kits(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/branding/idle")
    async def internal_upload_idle_branding(body: BrandingUploadRequest, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        raw_b64 = re.sub(r"\s+", "", _DATA_URI_IMAGE_RE.sub("", body.imageBase64.strip()))
        # Quick upper-bound check before base64 decoding to reject huge payloads early with 413
        if not raw_b64:
            return _error_response(400, "INVALID_URL", "Invalid base64 image payload.")
        if len(raw_b64) > int(MAX_BRANDING_IMAGE_BYTES * 4 / 3) + 64:
            return _error_response(413, "INVALID_URL", "Image exceeds the 2 MB maximum size limit.")
        try:
            decoded = base64.b64decode(raw_b64, validate=True)
        except (binascii.Error, ValueError):
            return _error_response(400, "INVALID_URL", "Invalid base64 image payload.")
        if len(decoded) > MAX_BRANDING_IMAGE_BYTES:
            return _error_response(413, "INVALID_URL", "Image exceeds the 2 MB maximum size limit.")

        try:
            jpeg_bytes = await _normalize_branding_image_to_jpeg(
                decoded,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except _BrandingValidationError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        version = runtime.save_idle_branding_bytes(jpeg_bytes)
        return JSONResponse(
            content={
                "ok": True,
                "hasIdleBranding": True,
                "idleBrandingVersion": version,
                "brandingLayout": "single",
                "sizeBytes": len(jpeg_bytes),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/branding/idle")
    async def internal_delete_idle_branding(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        runtime.delete_idle_branding()
        return JSONResponse(
            content={"ok": True, "hasIdleBranding": False},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/rooms/{room}/pin")
    async def set_room_pin(room: int, body: RoomPinRequest, request: Request) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_current_pin = _extract_room_pin(request, body.currentPin)
        try:
            active = runtime.room_manager.set_pin(room, body.pin, current_pin=eff_current_pin)
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403:
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        runtime.notify_room_event(room, "state")
        return JSONResponse(
            content={"ok": True, "room": room, "pinProtected": active},
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/rooms/{room}")
    async def clear_room(room: int, request: Request, pin: str = Query(default="", max_length=16)) -> JSONResponse:
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        shut_resp = _room_shutdown_error_response(room)
        if shut_resp is not None:
            return shut_resp
        client_ip = _get_client_ip(request)
        if runtime.room_pin_fail_limiter.is_limited(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many failed room PIN attempts. Try again later.")
        eff_pin = (
            (request.headers.get("x-vrvideo-room-pin") or "").strip()
            or (request.headers.get("x-room-pin") or "").strip()
            or (pin or "").strip()
        )
        try:
            cleared = runtime.room_manager.clear_room(
                room,
                pin=eff_pin,
                require_pin_for_host_controls=runtime.settings.requirePinForHostControls,
            )
        except RoomNotFoundError as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))
        except RoomPinError as exc:
            if exc.status_code == 403 and runtime.room_manager.has_pin(room):
                runtime.room_pin_fail_limiter.record(client_ip)
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        except (RoomError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        runtime.notify_room_event(room, "state")
        return JSONResponse(
            content={"ok": True, "room": room, "cleared": cleared},
            headers={"Cache-Control": "no-store"},
        )

    def _try_self_hosted_stinger_redirect(request: Request, target: Any) -> RedirectResponse | None:
        stinger_hash = str(getattr(target, "stinger_hash", "") or "").strip().lower()
        if not stinger_hash or not runtime.settings.enableBrandStinger:
            return None
        if runtime.stinger_manager.get_cached(stinger_hash) is None:
            return None
        stinger_url = (
            f"{_get_public_base_url(request)}/api/v1/rooms/{target.room}/branding/stinger.mp4?h={stinger_hash}"
        )
        return RedirectResponse(
            url=stinger_url,
            status_code=302,
            headers={"Cache-Control": "no-store", "X-VRVideo-Brand-Stinger": "1"},
        )

    @app.api_route("/api/v1/dyn/{platform}/{slot}", methods=["GET", "HEAD"])
    async def resolve_dynamic_slot_media(
        platform: str,
        slot: int,
        request: Request,
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
        audioLang: str = Query(default="auto", max_length=16),
    ):
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )
        if slot < 0 or slot >= MAX_DYNAMIC_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Dynamic slot {slot} is out of valid range 0..{MAX_DYNAMIC_SLOTS - 1}.",
                details={"slot": slot},
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")

        try:
            target = runtime.room_manager.get_dynamic_slot(slot)
        except (RoomNotFoundError, RoomSlotNotFoundError) as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Dynamic slot {slot} is not assigned.",
                details={"slot": slot},
            )

        if (
            runtime.settings.enableProgramMixer
            and runtime.room_manager.is_program_mixer_enabled(target.room)
            and runtime.program_mixer.is_room_enabled(target.room)
        ):
            program_url = f"{_get_public_base_url(request)}/api/v1/rooms/{target.room}/program.m3u8"
            return RedirectResponse(
                url=program_url,
                status_code=302,
                headers={"Cache-Control": "no-store", "X-VRVideo-Program-Mixer": "1"},
            )

        stinger_redir = _try_self_hosted_stinger_redirect(request, target)
        if stinger_redir is not None:
            return stinger_redir

        typed_platform: Platform = platform  # type: ignore[assignment]
        is_direct_server_stream = any(
            marker in target.source_url
            for marker in ("/Videos/", "/Audio/", "/Items/", "/library/parts/", "/rest/stream")
        )
        return await _resolve_and_respond_media(
            runtime,
            request,
            source_url=target.source_url,
            title=target.title,
            media_type=target.media_type,
            platform=typed_platform,
            mode=mode,
            audio_lang=audioLang,
            direct_passthrough=is_direct_server_stream,
            vocal_reduce=target.vocal_reduce,
            pitch_semitones=target.pitch_semitones,
            playback_speed=target.playback_speed,
            normalize_audio=target.normalize_audio,
            room_context=(target.room, target.dyn_slot),
        )

    @app.api_route("/api/v1/rooms/{room}/s/{slot}", methods=["GET", "HEAD"])
    async def resolve_room_slot_short_media(
        room: int,
        slot: int,
        request: Request,
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
        audioLang: str = Query(default="auto", max_length=16),
    ):
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")
        try:
            runtime.room_manager.validate_room_id(room)
            runtime.room_manager.validate_slot(room, slot)
        except (RoomNotFoundError, RoomSlotNotFoundError) as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        if (
            runtime.settings.enableProgramMixer
            and runtime.room_manager.is_program_mixer_enabled(room)
            and runtime.program_mixer.is_room_enabled(room)
        ):
            program_url = f"{_get_public_base_url(request)}/api/v1/rooms/{room}/program.m3u8"
            return RedirectResponse(
                url=program_url,
                status_code=302,
                headers={"Cache-Control": "no-store", "X-VRVideo-Program-Mixer": "1"},
            )

        target = runtime.room_manager.get_slot(room, slot)
        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Room {room} slot {slot} is not assigned.",
                details={"room": room, "slot": slot},
            )
        stinger_redir = _try_self_hosted_stinger_redirect(request, target)
        if stinger_redir is not None:
            return stinger_redir
        is_direct_server_stream = any(
            marker in target.source_url
            for marker in ("/Videos/", "/Audio/", "/Items/", "/library/parts/", "/rest/stream")
        )
        return await _resolve_and_respond_media(
            runtime,
            request,
            source_url=target.source_url,
            title=target.title,
            media_type=target.media_type,
            platform="pc",
            mode=mode,
            audio_lang=audioLang,
            direct_passthrough=is_direct_server_stream,
            vocal_reduce=target.vocal_reduce,
            pitch_semitones=target.pitch_semitones,
            playback_speed=target.playback_speed,
            normalize_audio=target.normalize_audio,
            room_context=(target.room, target.dyn_slot),
        )

    @app.api_route("/api/v1/rooms/{room}/{platform}/{slot}", methods=["GET", "HEAD"])
    async def resolve_room_slot_media(
        room: int,
        platform: str,
        slot: int,
        request: Request,
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
        audioLang: str = Query(default="auto", max_length=16),
    ):
        if not runtime.settings.enableWebRemoteRooms:
            return _error_response(403, "INVALID_URL", "Web-Remote rooms are disabled on this server.")
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")

        try:
            runtime.room_manager.validate_room_id(room)
            runtime.room_manager.validate_slot(room, slot)
        except (RoomNotFoundError, RoomSlotNotFoundError) as exc:
            return _error_response(404, "SLOT_NOT_FOUND", str(exc))

        if (
            runtime.settings.enableProgramMixer
            and runtime.room_manager.is_program_mixer_enabled(room)
            and runtime.program_mixer.is_room_enabled(room)
        ):
            program_url = f"{_get_public_base_url(request)}/api/v1/rooms/{room}/program.m3u8"
            return RedirectResponse(
                url=program_url,
                status_code=302,
                headers={"Cache-Control": "no-store", "X-VRVideo-Program-Mixer": "1"},
            )

        target = runtime.room_manager.get_slot(room, slot)

        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Room {room} slot {slot} is not assigned.",
                details={"room": room, "slot": slot},
            )

        stinger_redir = _try_self_hosted_stinger_redirect(request, target)
        if stinger_redir is not None:
            return stinger_redir

        typed_platform: Platform = platform  # type: ignore[assignment]
        is_direct_server_stream = any(
            marker in target.source_url
            for marker in ("/Videos/", "/Audio/", "/Items/", "/library/parts/", "/rest/stream")
        )
        return await _resolve_and_respond_media(
            runtime,
            request,
            source_url=target.source_url,
            title=target.title,
            media_type=target.media_type,
            platform=typed_platform,
            mode=mode,
            audio_lang=audioLang,
            direct_passthrough=is_direct_server_stream,
            vocal_reduce=target.vocal_reduce,
            pitch_semitones=target.pitch_semitones,
            playback_speed=target.playback_speed,
            normalize_audio=target.normalize_audio,
            room_context=(target.room, target.dyn_slot),
        )

    # ------------------------------------------------------------------
    # Stage 2 Mobile HLS, Vocal-Reduction & Audio DSP Output (opt-in)
    # ------------------------------------------------------------------

    @app.api_route("/api/v1/transcode/{job_key}/{filename}", methods=["GET", "HEAD"])
    async def serve_transcoded_hls_asset(job_key: str, filename: str, request: Request) -> Response:
        job = runtime.transcode_manager._jobs.get(job_key)
        is_live_restream_job = bool(
            (job is not None and job.is_live)
            or (job_key in runtime._live_restream_job_keys)
        )
        if is_live_restream_job:
            if not runtime.settings.enableLiveRestream:
                return _error_response(403, "INVALID_URL", "Live restreaming is disabled on this server.")
        elif not (
            runtime.settings.enableMobileTranscode
            or runtime.settings.enableVocalReduction
            or runtime.settings.enableAudioDsp
            or runtime.settings.enableAutoLoudnessNorm
        ):
            return _error_response(403, "INVALID_URL", "Transcoding is disabled on this server.")
        file_path = runtime.transcode_manager.get_hls_file(job_key, filename)
        if file_path is None:
            return _error_response(404, "SLOT_NOT_FOUND", "Transcoded HLS asset not found.")

        is_playlist = filename.endswith(".m3u8")
        media_type = "application/vnd.apple.mpegurl" if is_playlist else "video/mp2t"
        headers = {
            "Cache-Control": "no-store" if is_playlist else "public, max-age=300",
            "X-Content-Type-Options": "nosniff",
        }
        if is_playlist:
            try:
                raw_bytes_pl = await asyncio.to_thread(file_path.read_bytes)
                raw_text = raw_bytes_pl.decode("utf-8-sig", errors="replace")
            except OSError:
                return _error_response(404, "SLOT_NOT_FOUND", "Transcoded HLS asset is no longer available.")
            base_dir_url = f"{_get_public_base_url(request)}/api/v1/transcode/{job_key}/"
            rewritten_bytes = _rewrite_local_m3u8_to_absolute(raw_text, base_dir_url).encode("utf-8")
            headers["Content-Length"] = str(len(rewritten_bytes))
            if request.method == "HEAD":
                return Response(status_code=200, media_type=media_type, headers=headers)
            return Response(content=rewritten_bytes, media_type=media_type, headers=headers)

        if request.method == "HEAD":
            try:
                st = await asyncio.to_thread(file_path.stat)
                headers["Content-Length"] = str(st.st_size)
            except OSError:
                return _error_response(404, "SLOT_NOT_FOUND", "Transcoded HLS asset is no longer available.")
            return Response(status_code=200, media_type=media_type, headers=headers)
        try:
            data = await runtime.local_seg_cache.read_segment(file_path)
        except OSError:
            return _error_response(404, "SLOT_NOT_FOUND", "Transcoded HLS asset is no longer available.")
        headers["Content-Length"] = str(len(data))
        return Response(content=data, media_type=media_type, headers=headers)

    # ------------------------------------------------------------------
    # Opaque-Token HLS Live & IP-Bound Stream Proxy (v1.6.2)
    # ------------------------------------------------------------------

    @app.api_route("/api/v1/hls/{token}.{ext}", methods=["GET", "HEAD"])
    async def proxy_hls_asset(token: str, ext: str, request: Request) -> Response:
        t0 = time.monotonic()
        ext_low = ext.lower()
        if ext_low not in ALLOWED_HLS_EXTENSIONS:
            return _error_response(404, "SLOT_NOT_FOUND", "Unsupported HLS asset extension.")
        entry = runtime.hls_proxy.get(token)
        if entry is None:
            return _error_response(404, "SLOT_NOT_FOUND", "HLS proxy token not found or expired.")
        if (ext_low == "m3u8") != (entry.kind == "playlist"):
            return _error_response(404, "SLOT_NOT_FOUND", "HLS proxy token type mismatch.")

        client = runtime._http_client
        if client is None:
            return _error_response(502, "UPSTREAM_UNAVAILABLE", "Proxy HTTP client unavailable.")

        head_only = request.method == "HEAD"
        req_headers = _build_upstream_proxy_headers(entry.headers)
        range_header = ""
        if ext_low != "m3u8" and not head_only:
            range_header = (request.headers.get("range") or "").strip()
            if range_header:
                req_headers["Range"] = range_header

        # Fast-path shared HLS RAM cache + singleflight for GET requests (collapses 40+ clients -> 1 upstream fetch)
        if not head_only and ext_low == "m3u8":
            public_base = _get_public_base_url(request)
            m3u8_key = ("m3u8", entry.token, public_base)

            async def _fetch_m3u8_cached() -> tuple[CachedHlsAsset | None, Response | None]:
                eff_client = runtime._http_client or client
                eff_headers = req_headers
                up_resp, f_url, up_err = await _fetch_upstream_with_redirects(
                    eff_client,
                    entry.url,
                    method="GET",
                    headers=eff_headers,
                    runtime=runtime,
                    platform=entry.platform,
                    stream=True,
                    enforce_allowlist=False,
                    transient_retries=1,
                    retry_delay_s=runtime.hls_retry_delay_seconds,
                )

                # In-place HLS self-healing for IP-bound / expired CDN URLs (e.g. YouTube/ZDF/ARD after WAN IP change)
                needs_heal = False
                if up_err is not None and up_err.status_code >= 500:
                    needs_heal = bool(entry.source_url) and entry.source_url != entry.url
                elif up_resp is not None and up_resp.status_code in (403, 404, 410):
                    needs_heal = bool(entry.source_url)

                if needs_heal:
                    if up_resp is not None:
                        try:
                            await up_resp.aclose()
                        except (httpx.HTTPError, OSError):
                            pass
                        up_resp = None
                    healed, fresh_headers = await _try_self_heal_hls_playlist_entry(runtime, entry)
                    if healed:
                        eff_client = runtime._http_client or eff_client
                        eff_headers = fresh_headers
                        up_resp, f_url, up_err = await _fetch_upstream_with_redirects(
                            eff_client,
                            entry.url,
                            method="GET",
                            headers=eff_headers,
                            runtime=runtime,
                            platform=entry.platform,
                            stream=True,
                            enforce_allowlist=False,
                            transient_retries=1,
                            retry_delay_s=runtime.hls_retry_delay_seconds,
                        )
                    else:
                        if up_err is None:
                            # Restore original 403/404/410 failure response cleanly when self-heal could not refresh
                            runtime.hls_ram_cache.invalidate_token(entry.token)
                            return None, _error_response(
                                502,
                                "UPSTREAM_UNAVAILABLE",
                                "Upstream HLS manifest expired and re-resolve failed.",
                            )

                if up_err is not None:
                    if up_err.status_code >= 500:
                        if entry.catalog_url:
                            runtime.catalog_validator.record_live_outcome(
                                entry.catalog_url,
                                ok=False,
                                reason="UPSTREAM_UNAVAILABLE",
                            )
                        runtime.telemetry.record_error(
                            source="hls-proxy",
                            status_code=up_err.status_code,
                            upstream_status=0,
                            message="Upstream HLS manifest unavailable.",
                            url_or_host=entry.url,
                            route=request.url.path,
                            method=request.method,
                            platform=entry.platform,
                            error_type="UpstreamUnavailable",
                            detail=f"Upstream HLS manifest fetch failed with HTTP {up_err.status_code}.",
                            duration_ms=_elapsed_ms(t0),
                        )
                    return None, up_err
                assert up_resp is not None
                if up_resp.status_code not in (200, 206):
                    st = up_resp.status_code
                    await up_resp.aclose()
                    if st in (403, 410):
                        runtime.hls_ram_cache.invalidate_token(entry.token)
                    if entry.catalog_url and st in (404, 410, 500, 502, 503, 504):
                        runtime.catalog_validator.record_live_outcome(
                            entry.catalog_url,
                            ok=False,
                            reason=f"HTTP {st}",
                        )
                    runtime.telemetry.record_error(
                        source="hls-proxy",
                        status_code=502,
                        upstream_status=st,
                        message=f"Upstream HLS returned HTTP {st}.",
                        url_or_host=entry.url,
                        route=request.url.path,
                        method=request.method,
                        platform=entry.platform,
                        error_type="UpstreamHttpError",
                        detail=f"Upstream HLS manifest returned HTTP {st}.",
                        duration_ms=_elapsed_ms(t0),
                    )
                    return None, _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream HLS returned HTTP {st}.")
                if entry.catalog_url:
                    runtime.catalog_validator.record_live_outcome(entry.catalog_url, ok=True)

                chunks_m: list[bytes] = []
                total_m = 0
                try:
                    async for ch in up_resp.aiter_bytes(chunk_size=32768):
                        total_m += len(ch)
                        if total_m > MAX_HLS_MANIFEST_BYTES:
                            return None, _error_response(
                                502,
                                "UPSTREAM_UNAVAILABLE",
                                "Upstream HLS manifest exceeds maximum allowed size.",
                            )
                        chunks_m.append(ch)
                except (httpx.HTTPError, OSError) as exc:
                    logger.warning(
                        "Upstream HLS manifest read failed (%s): %s",
                        type(exc).__name__,
                        exc,
                    )
                    runtime.telemetry.record_error(
                        source="hls-proxy",
                        status_code=502,
                        upstream_status=0,
                        message=f"Mid-stream HLS manifest {type(exc).__name__}",
                        url_or_host=entry.url,
                        route=request.url.path,
                        method=request.method,
                        platform=entry.platform,
                        error_type=type(exc).__name__,
                        detail=f"{exc} (received {total_m} bytes)",
                        duration_ms=_elapsed_ms(t0),
                    )
                    return None, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream HLS manifest stream failed.")
                finally:
                    try:
                        await up_resp.aclose()
                    except (httpx.HTTPError, OSError):
                        pass

                manifest_text = b"".join(chunks_m).decode("utf-8", errors="replace")
                try:
                    rewritten = rewrite_hls_manifest(
                        manifest_text,
                        base_url=f_url,
                        public_base=public_base,
                        store=runtime.hls_proxy,
                        headers=entry.headers,
                        platform=entry.platform,
                        catalog_url=entry.catalog_url,
                        source_url=entry.source_url,
                        audio_only=entry.audio_only,
                        parent_token=entry.token,
                    )
                except UnsafeUrlError as exc:
                    return None, _error_response(400, "INVALID_URL", str(exc))

                asset = CachedHlsAsset(
                    data=rewritten.encode("utf-8"),
                    content_type="application/vnd.apple.mpegurl",
                    expires_at=time.monotonic() + runtime.hls_ram_cache.manifest_ttl_seconds,
                )
                # Background HLS prefetch: pre-load up to 2 VOD start or latest live-edge segments into RAM
                if runtime.enable_hls_prefetch and "#EXTINF:" in rewritten:
                    is_vod_pl = "#EXT-X-ENDLIST" in rewritten
                    seg_lines = rewritten.splitlines()
                    scan_iter = seg_lines if is_vod_pl else reversed(seg_lines)
                    prefetched_cnt = 0
                    for seg_line in scan_iter:
                        if "/api/v1/hls/" not in seg_line:
                            continue
                        m_seg = re.search(r"/api/v1/hls/([A-Za-z0-9_-]+)\.(ts|m4s|mp4|aac)(?:\s|$)", seg_line)
                        if m_seg:
                            runtime.schedule_hls_segment_prefetch(m_seg.group(1), m_seg.group(2))
                            prefetched_cnt += 1
                            if prefetched_cnt >= HLS_PREFETCH_SEGMENTS_PER_MANIFEST:
                                break
                return asset, None

            cached_m3u8, err_m3u8, cache_state_m = await runtime.hls_ram_cache.get_or_fetch_with_stale(
                m3u8_key,
                _fetch_m3u8_cached,
            )
            if err_m3u8 is not None:
                return err_m3u8
            assert cached_m3u8 is not None
            return Response(
                content=cached_m3u8.data,
                media_type="application/vnd.apple.mpegurl",
                headers={
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                    "X-VRVideo-Cache": cache_state_m,
                },
            )

        if not head_only and ext_low != "m3u8":
            seg_key = ("seg", entry.token, ext_low)
            if range_header:
                cached_full = runtime.hls_ram_cache.get(seg_key)
                if cached_full is not None:
                    span = parse_single_byte_range(range_header, len(cached_full.data))
                    if span is not None:
                        start_b, end_b = span
                        sliced = cached_full.data[start_b : end_b + 1]
                        runtime.hls_ram_cache.hits += 1
                        runtime.hls_ram_cache.bytes_saved += len(sliced)
                        return Response(
                            content=sliced,
                            status_code=206,
                            media_type=cached_full.content_type,
                            headers={
                                "Cache-Control": "no-store",
                                "X-Content-Type-Options": "nosniff",
                                "Content-Security-Policy": "default-src 'none'; sandbox",
                                "Accept-Ranges": "bytes",
                                "Content-Range": f"bytes {start_b}-{end_b}/{len(cached_full.data)}",
                                "Content-Length": str(len(sliced)),
                                "X-VRVideo-Cache": "HIT",
                            },
                        )
            else:
                async def _fetch_seg_cached() -> tuple[CachedHlsAsset | None, Response | None]:
                    up_resp, _f_url, up_err = await _fetch_upstream_with_redirects(
                        client,
                        entry.url,
                        method="GET",
                        headers=req_headers,
                        runtime=runtime,
                        platform=entry.platform,
                        stream=True,
                        enforce_allowlist=False,
                        transient_retries=1,
                        retry_delay_s=runtime.hls_retry_delay_seconds,
                    )
                    if up_err is not None:
                        if up_err.status_code >= 500:
                            if entry.catalog_url:
                                runtime.catalog_validator.record_live_outcome(
                                    entry.catalog_url,
                                    ok=False,
                                    reason="UPSTREAM_UNAVAILABLE",
                                )
                            runtime.telemetry.record_error(
                                source="hls-proxy",
                                status_code=up_err.status_code,
                                upstream_status=0,
                                message="Upstream HLS segment unavailable.",
                                url_or_host=entry.url,
                                route=request.url.path,
                                method=request.method,
                                platform=entry.platform,
                                error_type="UpstreamUnavailable",
                                detail=f"Upstream HLS segment (.{ext_low}) fetch failed with HTTP {up_err.status_code}.",
                                duration_ms=_elapsed_ms(t0),
                            )
                        return None, up_err
                    assert up_resp is not None
                    if up_resp.status_code not in (200, 206):
                        st = up_resp.status_code
                        await up_resp.aclose()
                        if st in (403, 410) and entry.parent_token:
                            runtime.hls_ram_cache.invalidate_token(entry.parent_token)
                        if entry.catalog_url and st in (404, 410, 500, 502, 503, 504):
                            runtime.catalog_validator.record_live_outcome(
                                entry.catalog_url,
                                ok=False,
                                reason=f"HTTP {st}",
                            )
                        runtime.telemetry.record_error(
                            source="hls-proxy",
                            status_code=502,
                            upstream_status=st,
                            message=f"Upstream HLS segment returned HTTP {st}.",
                            url_or_host=entry.url,
                            route=request.url.path,
                            method=request.method,
                            platform=entry.platform,
                            error_type="UpstreamHttpError",
                            detail=f"Upstream HLS segment (.{ext_low}) returned HTTP {st}.",
                            duration_ms=_elapsed_ms(t0),
                        )
                        return None, _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream HLS returned HTTP {st}.")

                    seg_ct = sanitize_hls_segment_content_type(up_resp.headers.get("content-type"), ext_low)
                    has_enc = bool(up_resp.headers.get("content-encoding"))
                    cl_s = (up_resp.headers.get("content-length") or "").strip()
                    declared = int(cl_s) if cl_s.isdigit() else 0
                    max_seg = runtime.hls_ram_cache.max_item_bytes
                    if has_enc or (declared > max_seg):
                        pt_headers: dict[str, str] = {
                            "Cache-Control": "no-store",
                            "X-Content-Type-Options": "nosniff",
                            "Content-Security-Policy": "default-src 'none'; sandbox",
                        }
                        if not has_enc and declared > 0:
                            pt_headers["Content-Length"] = str(declared)

                        async def _big_seg_iter() -> AsyncIterator[bytes]:
                            big_bytes_sent = 0
                            try:
                                async for ch in up_resp.aiter_bytes():
                                    if ch:
                                        big_bytes_sent += len(ch)
                                        yield ch
                            except (httpx.HTTPError, OSError) as exc:
                                request.scope["_vrvideo_stream_aborted"] = True
                                logger.warning(
                                    "Upstream HLS segment closed/timed out mid-transfer (%s) after %d/%d bytes: %s",
                                    type(exc).__name__,
                                    big_bytes_sent,
                                    declared,
                                    exc,
                                )
                                runtime.telemetry.record_error(
                                    source="stream-proxy",
                                    status_code=502,
                                    upstream_status=0,
                                    message=f"Mid-stream HLS segment {type(exc).__name__}",
                                    url_or_host=entry.url,
                                    route=request.url.path,
                                    method=request.method,
                                    platform=entry.platform,
                                    error_type=type(exc).__name__,
                                    detail=f"{exc} (received {big_bytes_sent} / {declared} bytes)",
                                    duration_ms=_elapsed_ms(t0),
                                )
                            finally:
                                try:
                                    await up_resp.aclose()
                                except (httpx.HTTPError, OSError):
                                    pass

                        return None, StreamingResponse(
                            _big_seg_iter(),
                            status_code=up_resp.status_code,
                            media_type=seg_ct,
                            headers=pt_headers,
                        )

                    seg_chunks: list[bytes] = []
                    seg_total = 0
                    overflowed = False
                    try:
                        async for ch in up_resp.aiter_bytes(chunk_size=65536):
                            seg_total += len(ch)
                            seg_chunks.append(ch)
                            if seg_total > max_seg:
                                overflowed = True
                                break
                    except (httpx.HTTPError, OSError) as exc:
                        logger.warning(
                            "Upstream HLS segment read failed (%s): %s",
                            type(exc).__name__,
                            exc,
                        )
                        runtime.telemetry.record_error(
                            source="stream-proxy",
                            status_code=502,
                            upstream_status=0,
                            message=f"Mid-stream HLS segment {type(exc).__name__}",
                            url_or_host=entry.url,
                            route=request.url.path,
                            method=request.method,
                            platform=entry.platform,
                            error_type=type(exc).__name__,
                            detail=f"{exc} (received {seg_total} / {declared} bytes)",
                            duration_ms=_elapsed_ms(t0),
                        )
                        try:
                            await up_resp.aclose()
                        except (httpx.HTTPError, OSError):
                            pass
                        return None, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream HLS segment stream failed.")
                    except Exception:
                        try:
                            await up_resp.aclose()
                        except (httpx.HTTPError, OSError):
                            pass
                        return None, _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream HLS segment stream failed.")

                    if overflowed:
                        # Stream prefix + remaining upstream bytes directly without dropping request
                        async def _overflow_iter() -> AsyncIterator[bytes]:
                            ovf_bytes_sent = 0
                            try:
                                for prev in seg_chunks:
                                    if prev:
                                        ovf_bytes_sent += len(prev)
                                        yield prev
                                async for rest in up_resp.aiter_bytes():
                                    if rest:
                                        ovf_bytes_sent += len(rest)
                                        yield rest
                            except (httpx.HTTPError, OSError) as exc:
                                request.scope["_vrvideo_stream_aborted"] = True
                                logger.warning(
                                    "Upstream HLS overflow segment closed/timed out mid-transfer (%s) after %d bytes: %s",
                                    type(exc).__name__,
                                    ovf_bytes_sent,
                                    exc,
                                )
                                runtime.telemetry.record_error(
                                    source="stream-proxy",
                                    status_code=502,
                                    upstream_status=0,
                                    message=f"Mid-stream HLS segment {type(exc).__name__}",
                                    url_or_host=entry.url,
                                    route=request.url.path,
                                    method=request.method,
                                    platform=entry.platform,
                                    error_type=type(exc).__name__,
                                    detail=f"{exc} (received {ovf_bytes_sent} bytes)",
                                    duration_ms=_elapsed_ms(t0),
                                )
                            finally:
                                try:
                                    await up_resp.aclose()
                                except (httpx.HTTPError, OSError):
                                    pass

                        return None, StreamingResponse(
                            _overflow_iter(),
                            status_code=up_resp.status_code,
                            media_type=seg_ct,
                            headers={
                                "Cache-Control": "no-store",
                                "X-Content-Type-Options": "nosniff",
                                "Content-Security-Policy": "default-src 'none'; sandbox",
                            },
                        )

                    await up_resp.aclose()
                    asset = CachedHlsAsset(
                        data=b"".join(seg_chunks),
                        content_type=seg_ct,
                        expires_at=time.monotonic() + runtime.hls_ram_cache.segment_ttl_seconds,
                        status_code=up_resp.status_code,
                        accept_ranges=up_resp.headers.get("accept-ranges") or "bytes",
                    )
                    return asset, None

                cached_seg, passthrough_seg, from_cache_s = await runtime.hls_ram_cache.get_or_fetch(
                    seg_key,
                    _fetch_seg_cached,
                )
                if passthrough_seg is not None:
                    return passthrough_seg
                assert cached_seg is not None
                return Response(
                    content=cached_seg.data,
                    status_code=cached_seg.status_code,
                    media_type=cached_seg.content_type,
                    headers={
                        "Cache-Control": "no-store",
                        "X-Content-Type-Options": "nosniff",
                        "Content-Security-Policy": "default-src 'none'; sandbox",
                        "Accept-Ranges": cached_seg.accept_ranges or "bytes",
                        "Content-Length": str(len(cached_seg.data)),
                        "X-VRVideo-Cache": "HIT" if from_cache_s else "MISS",
                    },
                )

        method: Literal["GET", "HEAD"] = "HEAD" if head_only else "GET"
        eff_direct_client = runtime._http_client or client
        eff_direct_headers = req_headers
        upstream_resp, final_url, err_resp = await _fetch_upstream_with_redirects(
            eff_direct_client,
            entry.url,
            method=method,
            headers=eff_direct_headers,
            runtime=runtime,
            platform=entry.platform,
            stream=not head_only,
            enforce_allowlist=False,
        )
        if ext_low == "m3u8" and entry.source_url and (
            (err_resp is not None and err_resp.status_code >= 500 and entry.source_url != entry.url)
            or (upstream_resp is not None and upstream_resp.status_code in (403, 404, 410))
        ):
            if upstream_resp is not None:
                try:
                    await upstream_resp.aclose()
                except (httpx.HTTPError, OSError):
                    pass
                upstream_resp = None
            healed_h, fresh_h = await _try_self_heal_hls_playlist_entry(runtime, entry)
            if healed_h:
                eff_direct_client = runtime._http_client or eff_direct_client
                eff_direct_headers = fresh_h
                upstream_resp, final_url, err_resp = await _fetch_upstream_with_redirects(
                    eff_direct_client,
                    entry.url,
                    method=method,
                    headers=eff_direct_headers,
                    runtime=runtime,
                    platform=entry.platform,
                    stream=not head_only,
                    enforce_allowlist=False,
                )
            elif err_resp is None:
                return _error_response(
                    502,
                    "UPSTREAM_UNAVAILABLE",
                    "Upstream HLS manifest expired and re-resolve failed.",
                )
        if err_resp is not None:
            if entry.catalog_url and err_resp.status_code >= 500:
                runtime.catalog_validator.record_live_outcome(
                    entry.catalog_url,
                    ok=False,
                    reason="UPSTREAM_UNAVAILABLE",
                )
            return err_resp
        assert upstream_resp is not None

        used_head_range_fallback = False
        if head_only and upstream_resp.status_code in (400, 403, 405, 501):
            await upstream_resp.aclose()
            fallback_headers = {**eff_direct_headers, "Range": "bytes=0-0"}
            upstream_resp, final_url, err_resp = await _fetch_upstream_with_redirects(
                eff_direct_client,
                entry.url,
                method="GET",
                headers=fallback_headers,
                runtime=runtime,
                platform=entry.platform,
                stream=True,
                enforce_allowlist=False,
            )
            if err_resp is not None:
                if entry.catalog_url and err_resp.status_code >= 500:
                    runtime.catalog_validator.record_live_outcome(
                        entry.catalog_url,
                        ok=False,
                        reason="UPSTREAM_UNAVAILABLE",
                    )
                return err_resp
            assert upstream_resp is not None
            used_head_range_fallback = True

        if upstream_resp.status_code not in (200, 206):
            status = upstream_resp.status_code
            await upstream_resp.aclose()
            if entry.catalog_url and status in (404, 410, 500, 502, 503, 504):
                runtime.catalog_validator.record_live_outcome(
                    entry.catalog_url,
                    ok=False,
                    reason=f"HTTP {status}",
                )
            runtime.telemetry.record_error(
                source="hls-proxy",
                status_code=502,
                upstream_status=status,
                message=f"Upstream HLS returned HTTP {status}.",
                url_or_host=entry.url,
                route=request.url.path,
                method=request.method,
                platform=entry.platform,
                error_type="UpstreamHttpError",
                detail=f"Upstream HLS (.{ext_low}) returned HTTP {status}.",
                duration_ms=_elapsed_ms(t0),
            )
            return _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream HLS returned HTTP {status}.")

        if ext_low == "m3u8":
            if entry.catalog_url:
                runtime.catalog_validator.record_live_outcome(entry.catalog_url, ok=True)
            if head_only:
                await upstream_resp.aclose()
                return _head_response(
                    200,
                    media_type="application/vnd.apple.mpegurl",
                    headers={
                        "Cache-Control": "no-store",
                        "X-Content-Type-Options": "nosniff",
                    },
                )
            chunks: list[bytes] = []
            total_bytes = 0
            try:
                async for chunk in upstream_resp.aiter_bytes(chunk_size=32768):
                    total_bytes += len(chunk)
                    if total_bytes > MAX_HLS_MANIFEST_BYTES:
                        return _error_response(
                            502,
                            "UPSTREAM_UNAVAILABLE",
                            "Upstream HLS manifest exceeds maximum allowed size.",
                        )
                    chunks.append(chunk)
            except (httpx.HTTPError, OSError) as exc:
                logger.warning(
                    "Upstream HLS manifest read failed (%s): %s",
                    type(exc).__name__,
                    exc,
                )
                runtime.telemetry.record_error(
                    source="hls-proxy",
                    status_code=502,
                    upstream_status=0,
                    message=f"Mid-stream HLS manifest {type(exc).__name__}",
                    url_or_host=entry.url,
                    route=request.url.path,
                    method=request.method,
                    platform=entry.platform,
                    error_type=type(exc).__name__,
                    detail=f"{exc} (received {total_bytes} bytes)",
                    duration_ms=_elapsed_ms(t0),
                )
                return _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream HLS manifest stream failed.")
            finally:
                try:
                    await upstream_resp.aclose()
                except (httpx.HTTPError, OSError):
                    pass

            manifest_text = b"".join(chunks).decode("utf-8", errors="replace")
            try:
                rewritten = rewrite_hls_manifest(
                    manifest_text,
                    base_url=final_url,
                    public_base=_get_public_base_url(request),
                    store=runtime.hls_proxy,
                    headers=entry.headers,
                    platform=entry.platform,
                    catalog_url=entry.catalog_url,
                    source_url=entry.source_url,
                    audio_only=entry.audio_only,
                    parent_token=entry.token,
                )
            except UnsafeUrlError as exc:
                return _error_response(400, "INVALID_URL", str(exc))
            return Response(
                content=rewritten,
                media_type="application/vnd.apple.mpegurl",
                headers={
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                },
            )

        safe_ct = sanitize_hls_segment_content_type(upstream_resp.headers.get("content-type"), ext_low)
        out_headers: dict[str, str] = {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        }
        has_encoding = bool(upstream_resp.headers.get("content-encoding"))

        if used_head_range_fallback:
            accept_ranges = upstream_resp.headers.get("accept-ranges")
            if accept_ranges:
                out_headers["Accept-Ranges"] = accept_ranges
            elif upstream_resp.status_code == 206:
                out_headers["Accept-Ranges"] = "bytes"
            cr = upstream_resp.headers.get("content-range", "")
            m_cr = _CONTENT_RANGE_TOTAL_RE.match(cr.strip())
            if m_cr:
                out_headers["Content-Length"] = m_cr.group(1)
            elif upstream_resp.status_code == 200 and not has_encoding:
                cl = (upstream_resp.headers.get("content-length") or "").strip()
                if cl.isdigit() and int(cl) > 0:
                    out_headers["Content-Length"] = cl
            await upstream_resp.aclose()
            return _head_response(200, media_type=safe_ct, headers=out_headers)

        for h in ("content-range", "accept-ranges"):
            val = upstream_resp.headers.get(h)
            if val:
                out_headers[h.title()] = val
        if not has_encoding:
            cl = (upstream_resp.headers.get("content-length") or "").strip()
            if cl.isdigit() and int(cl) > 0:
                out_headers["Content-Length"] = cl

        if head_only:
            await upstream_resp.aclose()
            return _head_response(upstream_resp.status_code, media_type=safe_ct, headers=out_headers)

        seg_cl_out = (out_headers.get("Content-Length") or "").strip()
        seg_expected_len = int(seg_cl_out) if seg_cl_out.isdigit() else 0

        async def seg_iter() -> AsyncIterator[bytes]:
            seg_bytes_sent = 0
            try:
                async for chunk in upstream_resp.aiter_bytes():
                    if chunk:
                        seg_bytes_sent += len(chunk)
                        yield chunk
            except (httpx.HTTPError, OSError) as exc:
                request.scope["_vrvideo_stream_aborted"] = True
                logger.warning(
                    "Upstream HLS segment closed/timed out mid-transfer (%s) after %d/%d bytes: %s",
                    type(exc).__name__,
                    seg_bytes_sent,
                    seg_expected_len,
                    exc,
                )
                runtime.telemetry.record_error(
                    source="stream-proxy",
                    status_code=502,
                    upstream_status=0,
                    message=f"Mid-stream HLS segment {type(exc).__name__}",
                    url_or_host=entry.url,
                    route=request.url.path,
                    method=request.method,
                    platform=entry.platform,
                    error_type=type(exc).__name__,
                    detail=f"{exc} (received {seg_bytes_sent} / {seg_expected_len} bytes)",
                    duration_ms=_elapsed_ms(t0),
                )
            finally:
                try:
                    await upstream_resp.aclose()
                except (httpx.HTTPError, OSError):
                    pass

        return StreamingResponse(
            seg_iter(),
            status_code=upstream_resp.status_code,
            media_type=safe_ct,
            headers=out_headers,
        )

    @app.api_route("/api/v1/r", methods=["GET", "HEAD"])
    @app.api_route("/api/v1/r/{platform}", methods=["GET", "HEAD"])
    async def relay_adhoc_url(
        request: Request,
        platform: str = "pc",
        u: str = Query(..., min_length=1, max_length=2048),
        media: Literal["auto", "audio", "video"] = Query(default="auto"),
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
    ):
        t0 = time.monotonic()
        if not runtime.settings.relayEnabled:
            return _error_response(
                403,
                "INVALID_URL",
                "On-demand relay endpoint is disabled on this server.",
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )

        client_ip = _get_client_ip(request)
        if not runtime.rate_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many relay requests. Please try again shortly.")

        typed_platform: Platform = platform  # type: ignore[assignment]
        relay_source = classify_media_source(u)
        try:
            resolved = await runtime.resolver.resolve_stream(
                u,
                typed_platform,
                runtime.settings,
                audio_only=(media == "audio"),
            )
            runtime.analytics.record_resolve(
                source=relay_source,
                cache_hit=resolved.from_cache,
                ytdlp_error=False,
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))
        except ExtractionError as exc:
            runtime.analytics.record_resolve(
                source=relay_source,
                cache_hit=False,
                ytdlp_error=True,
            )
            if not getattr(exc, "from_negative_cache", False):
                runtime.webhook_dispatcher.record_ytdlp_error(
                    runtime.settings,
                    error_message=f"{exc}\n{exc.stderr}",
                )
                redacted_exc = redact_secrets(str(exc), runtime.settings) or "EXTRACTION_FAILED"
                redacted_stderr = redact_secrets(exc.stderr or "", runtime.settings)
                detail_text = f"{redacted_exc}\n{redacted_stderr}".strip() if redacted_stderr else redacted_exc
                runtime.catalog_validator.record_live_outcome(
                    u,
                    ok=False,
                    reason=redacted_exc,
                )
                runtime.telemetry.record_error(
                    source=f"resolver:{relay_source}",
                    status_code=502,
                    upstream_status=0,
                    message=redacted_exc,
                    url_or_host=u,
                    route=request.url.path,
                    method=request.method,
                    platform=typed_platform,
                    error_type=type(exc).__name__,
                    detail=detail_text,
                    duration_ms=_elapsed_ms(t0),
                )
            return _error_response(502, "EXTRACTION_FAILED", str(exc))

        live_restream_resp = await _maybe_live_restream_response(
            runtime,
            request,
            stream_url=resolved.stream_url,
            content_type=resolved.content_type,
            media_type=resolved.media_type,
            platform=typed_platform,
        )
        if live_restream_resp is not None:
            return live_restream_resp

        if is_hls_resolved(resolved):
            return _respond_hls_stream(
                runtime,
                request,
                resolved,
                platform=typed_platform,
                mode=mode,
                source_url=u,
                audio_only=(media == "audio"),
            )

        use_proxy = runtime.settings.proxyMode and mode != "redirect"
        if use_proxy:
            try:
                return await _proxy_stream_response(
                    runtime,
                    resolved,
                    request,
                    platform=typed_platform,
                    head_only=(request.method == "HEAD"),
                    raise_on_stale=resolved.from_cache,
                    catalog_url=u,
                )
            except _UpstreamStaleError as stale_exc:
                logger.info(
                    "Upstream returned HTTP %s for cached relay stream (%s); evicting cache and re-resolving once.",
                    stale_exc.status_code,
                    typed_platform,
                )
                runtime.resolver.evict_cache(u, typed_platform, audio_only=(media == "audio"))
                try:
                    resolved = await runtime.resolver.resolve_stream(
                        u,
                        typed_platform,
                        runtime.settings,
                        audio_only=(media == "audio"),
                    )
                except UnsafeUrlError as exc:
                    return _error_response(400, "INVALID_URL", str(exc))
                except ExtractionError as exc:
                    if not getattr(exc, "from_negative_cache", False):
                        redacted_exc = redact_secrets(str(exc), runtime.settings) or "EXTRACTION_FAILED"
                        redacted_stderr = redact_secrets(exc.stderr or "", runtime.settings)
                        detail_text = f"{redacted_exc}\n{redacted_stderr}".strip() if redacted_stderr else redacted_exc
                        runtime.catalog_validator.record_live_outcome(
                            u,
                            ok=False,
                            reason=redacted_exc,
                        )
                        runtime.telemetry.record_error(
                            source=f"resolver:{relay_source}",
                            status_code=502,
                            upstream_status=0,
                            message=redacted_exc,
                            url_or_host=u,
                            route=request.url.path,
                            method=request.method,
                            platform=typed_platform,
                            error_type=type(exc).__name__,
                            detail=f"Re-resolve after stale upstream failed: {detail_text}",
                            duration_ms=_elapsed_ms(t0),
                        )
                    return _error_response(502, "EXTRACTION_FAILED", str(exc))
                if is_hls_resolved(resolved):
                    return _respond_hls_stream(
                        runtime,
                        request,
                        resolved,
                        platform=typed_platform,
                        mode=mode,
                        source_url=u,
                        audio_only=(media == "audio"),
                    )
                return await _proxy_stream_response(
                    runtime,
                    resolved,
                    request,
                    platform=typed_platform,
                    head_only=(request.method == "HEAD"),
                    raise_on_stale=False,
                    catalog_url=u,
                )

        return RedirectResponse(
            url=resolved.stream_url,
            status_code=302,
            headers={
                "Cache-Control": "no-store",
                "X-VRVideo-Media-Type": resolved.media_type,
            },
        )

    # ------------------------------------------------------------------
    # Self-Hosted DJ Live-HLS Ingest & Pull Channels (v2.0.0)
    # ------------------------------------------------------------------

    @app.get("/api/v1/live/channels")
    async def list_public_live_channels(request: Request) -> JSONResponse:
        if not runtime.settings.enableLiveIngest:
            return JSONResponse(
                content={"enabled": False, "channels": []},
                headers={"Cache-Control": "no-store"},
            )
        base_url = _get_public_base_url(request)
        channels = runtime.live_manager.list_public_channels(base_url)
        return JSONResponse(
            content={"enabled": True, "channels": channels},
            headers={"Cache-Control": "no-store"},
        )

    @app.put("/api/v1/live/ingest/{slug}/{filename}")
    async def ingest_live_hls_asset(
        slug: str,
        filename: str,
        request: Request,
        key: str = Query(default="", max_length=128),
    ) -> JSONResponse:
        if not runtime.settings.enableLiveIngest:
            return _error_response(403, "INVALID_URL", "Live DJ ingest is disabled on this server.")

        provided_key = _extract_bearer_or_query_key(request, key)
        if not provided_key:
            return _error_response(401, "INVALID_URL", "Missing live stream key.")

        rec = runtime.live_manager.get_channel(slug)
        if rec is None or not runtime.live_manager.verify_key(slug, provided_key):
            return _error_response(403, "INVALID_URL", "Invalid live channel or stream key.")

        cl_hdr = request.headers.get("content-length")
        if cl_hdr:
            try:
                if int(cl_hdr) > MAX_SEGMENT_BYTES:
                    return _error_response(
                        413,
                        "INVALID_URL",
                        f"Uploaded HLS asset exceeds maximum {MAX_SEGMENT_BYTES} byte limit.",
                    )
            except ValueError:
                pass

        chunks: list[bytes] = []
        total_len = 0
        async for chunk in request.stream():
            if not chunk:
                continue
            total_len += len(chunk)
            if total_len > MAX_SEGMENT_BYTES:
                return _error_response(
                    413,
                    "INVALID_URL",
                    f"Uploaded HLS asset exceeds maximum {MAX_SEGMENT_BYTES} byte limit.",
                )
            chunks.append(chunk)
        body_bytes = b"".join(chunks)

        try:
            result = runtime.live_manager.ingest_asset(slug, filename, body_bytes)
        except LiveIngestError as exc:
            err_code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, err_code, str(exc))

        if result.get("becameLive"):
            playback_url = f"{_get_public_base_url(request)}/api/v1/live/{result['slug']}/index.m3u8"
            runtime.webhook_dispatcher.notify_background(
                "events",
                title=f"Live DJ Channel ON AIR: {result['title']}",
                description=f"Channel `{result['slug']}` started broadcasting.",
                settings=runtime.settings,
                fields=[{"name": "Playback URL", "value": playback_url, "inline": False}],
                color=0xEF4444,
            )

        return JSONResponse(
            content={
                "ok": True,
                "slug": result["slug"],
                "filename": result["filename"],
                "sizeBytes": result["sizeBytes"],
                "isLive": result["isLive"],
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/live/{slug}/index.m3u8", methods=["GET", "HEAD"])
    async def get_live_channel_playlist(slug: str, request: Request) -> Response:
        if not runtime.settings.enableLiveIngest:
            return _error_response(403, "INVALID_URL", "Live DJ ingest is disabled on this server.")
        rec = runtime.live_manager.get_channel(slug)
        if rec is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"Live channel '{slug}' not found.")

        # Prefer active push ring-buffer if a DJ is pushing, otherwise fall back to pullUrl
        push_file = runtime.live_manager.get_playback_file(rec.slug, "index.m3u8")
        if push_file is not None:
            try:
                raw_text = push_file.read_bytes().decode("utf-8-sig", errors="replace")
            except OSError:
                return _error_response(404, "SLOT_NOT_FOUND", "Live playlist is temporarily unavailable.")
            base_dir_url = f"{_get_public_base_url(request)}/api/v1/live/{rec.slug}/"
            rewritten_bytes = _rewrite_local_m3u8_to_absolute(raw_text, base_dir_url).encode("utf-8")
            headers = {
                "Cache-Control": "no-store, max-age=0",
                "X-Content-Type-Options": "nosniff",
                "Content-Length": str(len(rewritten_bytes)),
            }
            if request.method == "HEAD":
                return Response(status_code=200, media_type="application/vnd.apple.mpegurl", headers=headers)
            return Response(content=rewritten_bytes, media_type="application/vnd.apple.mpegurl", headers=headers)

        if rec.pull_url:
            try:
                validated_pull = await validate_external_url_async(
                    rec.pull_url,
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                    allow_live_schemes=True,
                )
            except UnsafeUrlError as exc:
                return _error_response(400, "INVALID_URL", str(exc))

            live_restream_resp = await _maybe_live_restream_response(
                runtime,
                request,
                stream_url=validated_pull,
                media_type="live",
                platform="android",
            )
            if live_restream_resp is not None:
                return live_restream_resp

            out_headers = {
                "Cache-Control": "no-store, max-age=0",
                "X-VRVideo-Media-Type": "live",
            }
            if runtime.settings.proxyMode and ".m3u8" in validated_pull.lower().split("?", 1)[0]:
                try:
                    entry = runtime.hls_proxy.register(
                        validated_pull,
                        kind="playlist",
                        ext="m3u8",
                        headers={},
                        platform="pc",
                    )
                except UnsafeUrlError as exc:
                    return _error_response(400, "INVALID_URL", str(exc))
                proxy_url = f"{_get_public_base_url(request)}/api/v1/hls/{entry.token}.m3u8"
                return RedirectResponse(url=proxy_url, status_code=302, headers=out_headers)
            return RedirectResponse(url=validated_pull, status_code=302, headers=out_headers)

        return _error_response(404, "SLOT_NOT_FOUND", f"Live channel '{rec.slug}' is currently offline.")

    @app.api_route("/api/v1/live/{slug}/{segment}", methods=["GET", "HEAD"])
    async def get_live_channel_segment(slug: str, segment: str, request: Request) -> Response:
        if not runtime.settings.enableLiveIngest:
            return _error_response(403, "INVALID_URL", "Live DJ ingest is disabled on this server.")
        file_path = runtime.live_manager.get_playback_file(slug, segment)
        if file_path is None:
            return _error_response(404, "SLOT_NOT_FOUND", "Live HLS segment not found or channel offline.")
        media_type = live_content_type_for_filename(segment)
        headers = {
            "Cache-Control": "no-store, max-age=0",
            "X-Content-Type-Options": "nosniff",
        }
        if request.method == "HEAD":
            try:
                headers["Content-Length"] = str(file_path.stat().st_size)
            except OSError:
                return _error_response(404, "SLOT_NOT_FOUND", "Live HLS segment is no longer available.")
            return Response(status_code=200, media_type=media_type, headers=headers)
        try:
            data = file_path.read_bytes()
        except OSError:
            return _error_response(404, "SLOT_NOT_FOUND", "Live HLS segment is no longer available.")
        headers["Content-Length"] = str(len(data))
        return Response(content=data, media_type=media_type, headers=headers)

    @app.get("/api/v1/internal/live/channels")
    async def internal_list_live_channels(
        request: Request,
        publicBaseUrl: str = Query(default="", max_length=512),
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        base = publicBaseUrl.strip().rstrip("/") or _get_public_base_url(request)
        channels = runtime.live_manager.list_admin_channels(base)
        return JSONResponse(
            content={
                "ok": True,
                "enabled": runtime.settings.enableLiveIngest,
                "maxChannels": MAX_LIVE_CHANNELS,
                "channels": channels,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/live/channels")
    async def internal_create_live_channel(body: LiveChannelCreateRequest, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        validated_pull = ""
        if body.pullUrl.strip():
            try:
                validated_pull = await validate_external_url_async(
                    body.pullUrl.strip(),
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                    allow_live_schemes=True,
                )
            except UnsafeUrlError as exc:
                return _error_response(400, "INVALID_URL", str(exc))

        base = body.publicBaseUrl.strip().rstrip("/") or _get_public_base_url(request)
        try:
            channel, stream_key, ffmpeg_cmd = runtime.live_manager.create_channel(
                slug=body.slug,
                title=body.title or body.slug,
                pull_url=validated_pull,
                base_url=base,
            )
        except LiveIngestError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        return JSONResponse(
            status_code=201,
            content={
                "ok": True,
                "channel": channel,
                "streamKey": stream_key,
                "ffmpegPushCommand": ffmpeg_cmd,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/live/channels/{slug}/rotate")
    async def internal_rotate_live_channel_key(
        slug: str,
        request: Request,
        body: LiveChannelRotateRequest | None = None,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        base = (body.publicBaseUrl.strip().rstrip("/") if body else "") or _get_public_base_url(request)
        try:
            channel, new_key, ffmpeg_cmd = runtime.live_manager.rotate_key(slug, base_url=base)
        except LiveIngestError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(
            content={
                "ok": True,
                "slug": channel["slug"],
                "streamKey": new_key,
                "ffmpegPushCommand": ffmpeg_cmd,
                "channel": channel,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/live/channels/{slug}")
    async def internal_delete_live_channel(slug: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            deleted = runtime.live_manager.delete_channel(slug)
        except LiveIngestError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not deleted:
            return _error_response(404, "SLOT_NOT_FOUND", f"Live channel '{slug}' not found.")
        return JSONResponse(
            content={"ok": True, "slug": slug.strip().lower(), "deleted": True},
            headers={"Cache-Control": "no-store"},
        )

    # ------------------------------------------------------------------
    # Event Timetable / Schedules (v2.0.0)
    # ------------------------------------------------------------------

    @app.get("/api/v1/internal/schedules")
    async def internal_list_schedules(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content={
                "ok": True,
                "maxSchedules": MAX_SCHEDULE_ENTRIES,
                "schedules": runtime.scheduler.list_schedules(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/schedules")
    async def internal_upsert_schedule(body: ScheduleEntry, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            validated_url = await validate_external_url_async(
                body.sourceUrl,
                allowed_domains=runtime.settings.allowedDomains or None,
                blocked_domains=runtime.settings.blockedDomains or None,
                dns_resolver=runtime.resolver._dns_resolver,
                resolve_dns=runtime.resolver._resolve_dns,
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))

        try:
            saved = runtime.scheduler.upsert_schedule(body.model_copy(update={"sourceUrl": validated_url}))
        except ScheduleError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        return JSONResponse(
            content={
                "ok": True,
                "schedule": saved.model_dump(mode="json"),
                "schedules": runtime.scheduler.list_schedules(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/schedules/{schedule_id}")
    async def internal_delete_schedule(schedule_id: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        deleted = runtime.scheduler.delete_schedule(schedule_id)
        if not deleted:
            return _error_response(404, "SLOT_NOT_FOUND", f"Schedule '{schedule_id}' not found.")
        return JSONResponse(
            content={"ok": True, "id": schedule_id, "deleted": True},
            headers={"Cache-Control": "no-store"},
        )

    # ------------------------------------------------------------------
    # YouTube Anti-Bot Diagnostics, Cookies & PO-Token Admin (v2.0.0)
    # ------------------------------------------------------------------

    @app.post("/api/v1/internal/ytdlp/cookies")
    async def internal_upload_ytdlp_cookies(body: YtdlpCookiesUploadRequest, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        raw_text = body.cookies or body.cookiesText or body.content
        if not raw_text.strip():
            return _error_response(400, "INVALID_URL", "Cookies content must not be empty.")
        if len(raw_text.encode("utf-8")) > MAX_COOKIES_BYTES:
            return _error_response(413, "INVALID_URL", f"Cookies file exceeds the {MAX_COOKIES_BYTES} byte limit.")
        try:
            size_bytes, cookie_count = runtime.save_ytdlp_cookies(raw_text)
        except ValueError as exc:
            status = 413 if "exceeds" in str(exc).lower() else 400
            return _error_response(status, "INVALID_URL", str(exc))
        return JSONResponse(
            content={
                "ok": True,
                "hasYtdlpCookies": True,
                "sizeBytes": size_bytes,
                "cookieCount": cookie_count,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/ytdlp/cookies")
    async def internal_delete_ytdlp_cookies(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        runtime.delete_ytdlp_cookies()
        return JSONResponse(
            content={"ok": True, "hasYtdlpCookies": False},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/ytdlp/test")
    async def internal_test_ytdlp_extraction(body: YtdlpTestRequest, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            result = await runtime.resolver.run_diagnostic_probe(body.url, runtime.settings)
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))
        return JSONResponse(content=result, headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------
    # Discord Webhooks Test Endpoint (v2.0.0)
    # ------------------------------------------------------------------

    @app.post("/api/v1/internal/webhooks/test")
    async def internal_test_discord_webhook(
        request: Request,
        body: WebhookTestRequest | None = None,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        override_url = body.webhookUrl.strip() if body else ""
        if override_url:
            try:
                validate_discord_webhook_url(override_url)
            except WebhookError as exc:
                return _error_response(400, "INVALID_URL", str(exc))
        result = await runtime.webhook_dispatcher.send_test(
            runtime.settings,
            webhook_url_override=override_url,
        )
        return JSONResponse(content=result, headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------
    # Multi-Tenant World Profiles & Per-Profile Branding (v2.0.0)
    # ------------------------------------------------------------------

    @app.get("/api/v1/profiles/{slug}/config.json")
    async def get_world_profile_config(slug: str, request: Request) -> Response:
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        bundle = runtime.profile_manager.get_effective_branding_bundle(
            profile.slug,
            runtime.global_branding,
            global_scene_layer_labels=runtime.settings.defaultSceneLayerLabels,
        )
        _, mod_bundle = runtime.profile_manager.get_effective_moderation_bundle(
            profile.slug,
            runtime.global_moderation,
        )
        return _serve_cached_config(
            request,
            cache_key=f"profile-config:{profile.slug}",
            notice_override=profile.notice,
            world_profile_slug=profile.slug,
            profile_default_server_list_id=profile.defaultServerListId,
            branding_bundle=bundle,
            moderation_bundle=mod_bundle,
        )

    @app.get("/api/v1/profiles/{slug}/bootstrap.json")
    async def get_world_profile_bootstrap(slug: str, request: Request) -> Response:
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        bundle = runtime.profile_manager.get_effective_branding_bundle(
            profile.slug,
            runtime.global_branding,
            global_scene_layer_labels=runtime.settings.defaultSceneLayerLabels,
        )
        _, mod_bundle = runtime.profile_manager.get_effective_moderation_bundle(
            profile.slug,
            runtime.global_moderation,
        )
        return _serve_cached_bootstrap(
            request,
            cache_key=f"profile-bootstrap:{profile.slug}",
            notice_override=profile.notice,
            world_profile_slug=profile.slug,
            profile_default_server_list_id=profile.defaultServerListId,
            branding_bundle=bundle,
            moderation_bundle=mod_bundle,
        )

    @app.get("/api/v2/profiles/{slug}/bootstrap.json")
    async def get_v2_world_profile_bootstrap(slug: str, request: Request) -> Response:
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        bundle = runtime.profile_manager.get_effective_branding_bundle(
            profile.slug,
            runtime.global_branding,
            global_scene_layer_labels=runtime.settings.defaultSceneLayerLabels,
        )
        _, mod_bundle = runtime.profile_manager.get_effective_moderation_bundle(
            profile.slug,
            runtime.global_moderation,
        )
        return _serve_cached_bootstrap(
            request,
            cache_key=f"v2:profile-bootstrap:{profile.slug}",
            notice_override=profile.notice,
            world_profile_slug=profile.slug,
            profile_default_server_list_id=profile.defaultServerListId,
            branding_bundle=bundle,
            moderation_bundle=mod_bundle,
            protocol_version=V2_PROTOCOL_VERSION,
        )

    @app.api_route("/api/v1/profiles/{slug}/branding/idle.jpg", methods=["GET", "HEAD"])
    async def get_world_profile_idle_branding(slug: str, request: Request) -> Response:
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        bundle = runtime.profile_manager.get_effective_branding_bundle(
            profile.slug,
            runtime.global_branding,
            global_scene_layer_labels=runtime.settings.defaultSceneLayerLabels,
        )
        img_path = bundle["imagePath"]
        if not bundle["hasIdleBranding"] or img_path is None:
            return _error_response(404, "SLOT_NOT_FOUND", "No idle branding image configured for this profile.")
        return _serve_branding_bytes(
            request,
            file_path=img_path,
            version=bundle["idleBrandingVersion"],
            media_type=str(bundle.get("idleBrandingMediaType") or "auto"),
            cache_control="public, max-age=300",
            not_found_detail="Idle branding image is no longer available.",
        )

    @app.api_route("/api/v1/profiles/{slug}/branding/slot/{slot}", methods=["GET", "HEAD"])
    async def get_world_profile_branding_slot(
        slug: str,
        slot: str,
        request: Request,
        own: bool = False,
    ) -> Response:
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        try:
            found = runtime.profile_manager.get_branding_slot(profile.slug, slot)
            if found is None and not own:
                prof_state = runtime.profile_manager.get_branding_state(profile.slug)
                if not prof_state["hasIdleBranding"]:
                    found = runtime.global_branding.get_slot(slot)
        except (ProfileError, BrandingAtlasError) as exc:
            return _error_response(exc.status_code, "SLOT_NOT_FOUND", str(exc))
        if found is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"No branding slot '{slot}' configured for profile '{profile.slug}'.",
            )
        slot_bytes, version, media_type = found
        return _serve_branding_bytes(
            request,
            data=slot_bytes,
            version=version,
            media_type=media_type,
            cache_control="no-cache",
            not_found_detail="Profile branding slot unavailable.",
        )

    @app.get("/api/v1/internal/profiles")
    async def internal_list_world_profiles(request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        return JSONResponse(
            content={
                "ok": True,
                "maxProfiles": MAX_WORLD_PROFILES,
                "profiles": runtime.profile_manager.list_profiles(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/profiles")
    async def internal_upsert_world_profile(body: WorldProfile, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        validated_dj = ""
        if body.autoDjUrl.strip():
            try:
                validated_dj = await validate_external_url_async(
                    body.autoDjUrl.strip(),
                    allowed_domains=runtime.settings.allowedDomains or None,
                    blocked_domains=runtime.settings.blockedDomains or None,
                    dns_resolver=runtime.resolver._dns_resolver,
                    resolve_dns=runtime.resolver._resolve_dns,
                )
            except UnsafeUrlError as exc:
                return _error_response(400, "INVALID_URL", str(exc))

        try:
            saved = runtime.profile_manager.upsert_profile(body.model_copy(update={"autoDjUrl": validated_dj}))
        except ProfileError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        return JSONResponse(
            content={
                "ok": True,
                "profile": saved,
                "profiles": runtime.profile_manager.list_profiles(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/profiles/{slug}")
    async def internal_delete_world_profile(slug: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            deleted = runtime.profile_manager.delete_profile(slug)
        except ProfileError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        if not deleted:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        return JSONResponse(
            content={"ok": True, "slug": slug.strip().lower(), "deleted": True},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/profiles/{slug}/branding/atlas")
    @app.post("/api/v1/internal/profiles/{slug}/branding/studio")
    async def internal_save_profile_branding_atlas(
        slug: str,
        body: DefaultBrandingAtlasRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        try:
            state = await asyncio.to_thread(
                runtime.profile_manager.save_branding_atlas,
                profile.slug,
                slot_updates=_extract_slot_b64_map(body),
                clear_slots=body.clearSlots,
                venue_mode=body.venueMode,
                brand_color_a=body.brandColorA,
                brand_color_b=body.brandColorB,
                brand_color_surface=body.brandColorSurface,
                event_title=body.eventTitle,
                event_ticker=body.eventTicker,
                branding_studio=body.brandingStudio,
                jingle_bytes=body.stingerJingleBase64,
                clear_jingle=body.clearStingerJingle,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
            if body.sceneLayerLabels is not None:
                runtime.profile_manager.upsert_profile(
                    profile.model_copy(update={"sceneLayerLabels": body.sceneLayerLabels})
                )
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        except BrandingAtlasError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        eff_labels = runtime.profile_manager.get_effective_scene_layer_labels(
            profile.slug, global_labels=runtime.settings.defaultSceneLayerLabels
        )
        return JSONResponse(
            content={"ok": True, "slug": profile.slug, **state, "sceneLayerLabels": eff_labels},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/profiles/{slug}/branding/meta")
    async def internal_save_profile_branding_meta(
        slug: str,
        body: DefaultBrandingMetaRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        profile = runtime.profile_manager.get_profile(slug)
        if profile is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")
        try:
            state = await asyncio.to_thread(
                runtime.profile_manager.save_branding_meta,
                profile.slug,
                venue_mode=body.venueMode,
                brand_color_a=body.brandColorA,
                brand_color_b=body.brandColorB,
                brand_color_surface=body.brandColorSurface,
                event_title=body.eventTitle,
                event_ticker=body.eventTicker,
                branding_studio=body.brandingStudio,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
            if body.sceneLayerLabels is not None:
                runtime.profile_manager.upsert_profile(
                    profile.model_copy(update={"sceneLayerLabels": body.sceneLayerLabels})
                )
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        except BrandingAtlasError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))
        eff_labels = runtime.profile_manager.get_effective_scene_layer_labels(
            profile.slug, global_labels=runtime.settings.defaultSceneLayerLabels
        )
        return JSONResponse(
            content={"ok": True, "slug": profile.slug, **state, "sceneLayerLabels": eff_labels},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/v1/internal/profiles/{slug}/branding")
    async def internal_upload_profile_branding(
        slug: str,
        body: BrandingUploadRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        if runtime.profile_manager.get_profile(slug) is None:
            return _error_response(404, "SLOT_NOT_FOUND", f"World profile '{slug}' not found.")

        try:
            decoded = _decode_base64_image_payload(body.imageBase64)
            jpeg_bytes = await _normalize_branding_image_to_jpeg(
                decoded,
                ffmpeg_path=runtime.transcode_manager._ffmpeg_path,
            )
        except _BrandingValidationError as exc:
            return _error_response(exc.status_code, "INVALID_URL", str(exc))

        try:
            version = runtime.profile_manager.save_branding_bytes(slug, jpeg_bytes)
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))

        return JSONResponse(
            content={
                "ok": True,
                "slug": slug.strip().lower(),
                "hasIdleBranding": True,
                "idleBrandingVersion": version,
                "brandingLayout": "single",
                "sizeBytes": len(jpeg_bytes),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/profiles/{slug}/branding")
    async def internal_delete_profile_branding(slug: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            runtime.profile_manager.delete_branding(slug)
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(
            content={"ok": True, "slug": slug.strip().lower(), "hasIdleBranding": False},
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/internal/profiles/{slug}/moderation")
    async def internal_get_profile_moderation(slug: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            clean_slug = slug.strip().lower()
            admin_state = runtime.profile_manager.get_moderation_state(clean_slug)
            _, eff_public = runtime.profile_manager.get_effective_moderation_bundle(
                clean_slug,
                runtime.global_moderation,
            )
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(
            content={"ok": True, "slug": clean_slug, **admin_state, "effective": eff_public},
            headers={"Cache-Control": "no-store"},
        )

    @app.api_route("/api/v1/internal/profiles/{slug}/moderation", methods=["PUT", "POST"])
    async def internal_save_profile_moderation(
        slug: str,
        body: ModerationUpdateRequest,
        request: Request,
    ) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            clean_slug = slug.strip().lower()
            kwargs = _build_moderation_save_kwargs(body)
            admin_state = runtime.profile_manager.save_moderation(clean_slug, **kwargs)
            _, eff_public = runtime.profile_manager.get_effective_moderation_bundle(
                clean_slug,
                runtime.global_moderation,
            )
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(
            content={"ok": True, "slug": clean_slug, **admin_state, "effective": eff_public},
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/v1/internal/profiles/{slug}/moderation")
    async def internal_clear_profile_moderation(slug: str, request: Request) -> JSONResponse:
        if not _verify_internal_token(request, runtime):
            return _error_response(403, "INVALID_URL", "Forbidden: valid internal token required.")
        try:
            clean_slug = slug.strip().lower()
            admin_state = runtime.profile_manager.clear_moderation(clean_slug)
            _, eff_public = runtime.profile_manager.get_effective_moderation_bundle(
                clean_slug,
                runtime.global_moderation,
            )
        except ProfileError as exc:
            code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
            return _error_response(exc.status_code, code, str(exc))
        return JSONResponse(
            content={"ok": True, "slug": clean_slug, **admin_state, "effective": eff_public},
            headers={"Cache-Control": "no-store"},
        )

    return app


app = create_app()
