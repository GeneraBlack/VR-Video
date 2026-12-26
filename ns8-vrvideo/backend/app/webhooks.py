from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import deque
from collections.abc import Callable
from typing import Any, Literal
from urllib.parse import urlparse

import httpx

from .models import ServerSettings, utc_now_iso
from .security import DnsResolver, UnsafeUrlError, validate_external_url_async

logger = logging.getLogger(__name__)

WebhookCategory = Literal["events", "community", "alerts", "test", "now_playing"]

DISCORD_WEBHOOK_HOSTS: frozenset[str] = frozenset({"discord.com", "discordapp.com"})
_DISCORD_WEBHOOK_PATH_RE = re.compile(r"^/api/webhooks/[0-9]+/[A-Za-z0-9_.-]+$")
_DISCORD_WEBHOOK_REDACT_RE = re.compile(
    r"https?://(?:discord\.com|discordapp\.com)/api/webhooks/[^/\s\"']+/[^\s\"']+",
    re.IGNORECASE,
)

DEFAULT_DEBOUNCE_SECONDS: dict[str, float] = {
    "events": 30.0,
    "community": 10.0,
    "alerts": 300.0,
    "now_playing": 45.0,
}
YTDLP_ERROR_WINDOW_SECONDS = 900.0  # 15 minutes
YTDLP_ERROR_SPIKE_THRESHOLD = 5
WEBHOOK_HTTP_TIMEOUT_SECONDS = 5.0

_BOT_DETECTION_SIGNATURES: tuple[str, ...] = (
    "sign in to confirm",
    "not a bot",
    "bot check",
    "verification",
    "po token",
)


class WebhookError(RuntimeError):
    """Raised when Discord webhook URL validation fails."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def redact_webhook_url(text: str) -> str:
    """Redact any Discord webhook token from logs or diagnostics."""
    return _DISCORD_WEBHOOK_REDACT_RE.sub("https://discord.com/api/webhooks/***/***", text or "")


def validate_discord_webhook_url(raw_url: str) -> str:
    """Strictly validate that a webhook target is an HTTPS Discord webhook URL."""
    url = (raw_url or "").strip()
    if not url or len(url) > 2048:
        raise WebhookError("Discord webhook URL must be non-empty.", status_code=400)
    if any(ord(ch) < 32 or ch.isspace() for ch in url):
        raise WebhookError("Discord webhook URL contains invalid characters.", status_code=400)

    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise WebhookError("Discord webhook URL must use https://.", status_code=400)
    if parsed.username or parsed.password:
        raise WebhookError("Discord webhook URL must not contain embedded credentials.", status_code=400)

    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in DISCORD_WEBHOOK_HOSTS:
        raise WebhookError(
            "Discord webhook host must be discord.com or discordapp.com.",
            status_code=400,
        )
    if ".." in (parsed.path or "") or not _DISCORD_WEBHOOK_PATH_RE.match(parsed.path or ""):
        raise WebhookError(
            "Discord webhook URL must match https://discord.com/api/webhooks/<id>/<token>.",
            status_code=400,
        )
    return url


def _sanitize_embed_url(raw_url: str, *, require_https: bool = False) -> str:
    """Return a clean http(s) URL safe for Discord embeds, or empty string if invalid."""
    url = (raw_url or "").strip()
    if not url or len(url) > 2048:
        return ""
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in url):
        return ""
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if require_https:
        if scheme != "https":
            return ""
    elif scheme not in ("http", "https"):
        return ""
    if parsed.username or parsed.password or not parsed.hostname:
        return ""
    return url


class DiscordWebhookDispatcher:
    """Non-blocking, debounced Discord webhook notifier with 15-minute yt-dlp spike detection."""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        debounce_seconds: dict[str, float] | None = None,
        error_spike_threshold: int = YTDLP_ERROR_SPIKE_THRESHOLD,
        error_window_seconds: float = YTDLP_ERROR_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http_client = http_client
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._debounce = dict(DEFAULT_DEBOUNCE_SECONDS)
        if debounce_seconds:
            self._debounce.update(debounce_seconds)
        self._error_spike_threshold = max(1, int(error_spike_threshold))
        self._error_window_seconds = max(10.0, float(error_window_seconds))
        self._clock = clock
        self._last_sent: dict[str, float] = {}
        self._ytdlp_errors: deque[float] = deque()
        self._bg_tasks: set[asyncio.Task[Any]] = set()

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def _category_enabled(self, category: WebhookCategory, settings: ServerSettings) -> bool:
        if category == "test":
            return True
        if category in ("events", "now_playing"):
            return bool(settings.discordNotifyEvents)
        if category == "community":
            return bool(settings.discordNotifyCommunity)
        if category == "alerts":
            return bool(settings.discordNotifyAlerts)
        return False

    def _is_debounced(self, category: WebhookCategory, now: float) -> bool:
        if category == "test":
            return False
        window = self._debounce.get(category, 30.0)
        last = self._last_sent.get(category, -1e18)
        return (now - last) < window

    async def _post_embed(
        self,
        webhook_url: str,
        *,
        title: str,
        description: str,
        fields: list[dict[str, Any]] | None = None,
        color: int = 0x5865F2,
        thumbnail_url: str = "",
        embed_url: str = "",
    ) -> tuple[bool, int, str]:
        try:
            validated = validate_discord_webhook_url(webhook_url)
            validated = await validate_external_url_async(
                validated,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                require_https=True,
            )
        except (WebhookError, UnsafeUrlError) as exc:
            return False, 400, str(exc)

        embed: dict[str, Any] = {
            "title": str(title)[:256],
            "description": str(description)[:1024],
            "color": int(color),
            "timestamp": utc_now_iso(),
            "footer": {"text": "VR-Video NS8 Relay"},
        }
        safe_embed_url = _sanitize_embed_url(embed_url, require_https=False)
        if safe_embed_url:
            embed["url"] = safe_embed_url
        safe_thumb_url = _sanitize_embed_url(thumbnail_url, require_https=True)
        if safe_thumb_url:
            embed["thumbnail"] = {"url": safe_thumb_url}
        if fields:
            embed["fields"] = [
                {
                    "name": str(f.get("name") or "")[:128],
                    "value": str(f.get("value") or "-")[:512],
                    "inline": bool(f.get("inline", True)),
                }
                for f in fields[:8]
            ]

        payload = {
            "username": "VR-Video",
            "embeds": [embed],
        }

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            follow_redirects=False,
            timeout=httpx.Timeout(WEBHOOK_HTTP_TIMEOUT_SECONDS, read=WEBHOOK_HTTP_TIMEOUT_SECONDS),
        )
        try:
            resp = await asyncio.wait_for(
                client.post(validated, json=payload, headers={"Content-Type": "application/json"}),
                timeout=WEBHOOK_HTTP_TIMEOUT_SECONDS,
            )
            if 200 <= resp.status_code < 300:
                return True, resp.status_code, "Discord webhook delivered."
            return False, resp.status_code, f"Discord returned HTTP {resp.status_code}."
        except asyncio.TimeoutError:
            return False, 504, "Discord webhook request timed out."
        except httpx.HTTPError:
            return False, 502, "Discord webhook endpoint unreachable."
        except Exception as exc:
            logger.warning("Discord webhook dispatch error: %s", redact_webhook_url(str(exc)))
            return False, 502, "Discord webhook dispatch failed."
        finally:
            if own_client:
                await client.aclose()

    async def notify(
        self,
        category: WebhookCategory,
        *,
        title: str,
        description: str,
        settings: ServerSettings,
        fields: list[dict[str, Any]] | None = None,
        color: int = 0x5865F2,
        webhook_url_override: str = "",
        thumbnail_url: str = "",
        embed_url: str = "",
    ) -> bool:
        """Send a Discord webhook notification honoring category toggles & debounce."""
        target_url = (webhook_url_override or settings.discordWebhookUrl or "").strip()
        if not target_url:
            return False
        if not self._category_enabled(category, settings):
            return False
        now = self._clock()
        if self._is_debounced(category, now):
            return False

        self._last_sent[category] = now
        ok, status_code, msg = await self._post_embed(
            target_url,
            title=title,
            description=description,
            fields=fields,
            color=color,
            thumbnail_url=thumbnail_url,
            embed_url=embed_url,
        )
        if not ok:
            logger.warning("Discord webhook (%s) failed (status=%s): %s", category, status_code, msg)
        return ok

    def notify_background(
        self,
        category: WebhookCategory,
        *,
        title: str,
        description: str,
        settings: ServerSettings,
        fields: list[dict[str, Any]] | None = None,
        color: int = 0x5865F2,
        thumbnail_url: str = "",
        embed_url: str = "",
    ) -> bool:
        """Schedule non-blocking Discord dispatch on the running event loop."""
        target_url = (settings.discordWebhookUrl or "").strip()
        if not target_url or not self._category_enabled(category, settings):
            return False
        now = self._clock()
        if self._is_debounced(category, now):
            return False
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return False
        task = loop.create_task(
            self.notify(
                category,
                title=title,
                description=description,
                settings=settings,
                fields=fields,
                color=color,
                thumbnail_url=thumbnail_url,
                embed_url=embed_url,
            ),
            name=f"discord-webhook-{category}",
        )
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)
        return True

    def record_ytdlp_error(
        self,
        settings: ServerSettings,
        *,
        error_message: str = "",
        bot_suspected: bool = False,
    ) -> bool:
        """Track rolling 15-min yt-dlp errors and trigger a debounced alert on spike or bot check."""
        now = self._clock()
        cutoff = now - self._error_window_seconds
        while self._ytdlp_errors and self._ytdlp_errors[0] <= cutoff:
            self._ytdlp_errors.popleft()
        self._ytdlp_errors.append(now)

        low_msg = (error_message or "").lower()
        is_bot = bool(bot_suspected) or any(sig in low_msg for sig in _BOT_DETECTION_SIGNATURES)
        is_spike = len(self._ytdlp_errors) >= self._error_spike_threshold

        if not (is_bot or is_spike):
            return False

        reason = (
            "YouTube/upstream bot-detection check triggered."
            if is_bot
            else f"{len(self._ytdlp_errors)} yt-dlp extraction errors within the last 15 minutes."
        )
        return self.notify_background(
            "alerts",
            title="VR-Video Extraction Alert",
            description=reason,
            settings=settings,
            fields=[
                {"name": "Recent 15m Errors", "value": str(len(self._ytdlp_errors)), "inline": True},
                {"name": "Bot Check Suspected", "value": "Yes" if is_bot else "No", "inline": True},
            ],
            color=0xED4245,
        )

    async def send_test(
        self,
        settings: ServerSettings,
        *,
        webhook_url_override: str = "",
    ) -> dict[str, Any]:
        """Synchronously test webhook delivery for Cockpit admin diagnostics."""
        target_url = (webhook_url_override or settings.discordWebhookUrl or "").strip()
        if not target_url:
            return {
                "ok": False,
                "statusCode": 400,
                "message": "No Discord webhook URL configured.",
            }
        ok, status_code, message = await self._post_embed(
            target_url,
            title="VR-Video Webhook Test",
            description="Connection verified from your NethServer 8 VR-Video relay.",
            fields=[
                {"name": "Events", "value": "On" if settings.discordNotifyEvents else "Off", "inline": True},
                {"name": "Community", "value": "On" if settings.discordNotifyCommunity else "Off", "inline": True},
                {"name": "Alerts", "value": "On" if settings.discordNotifyAlerts else "Off", "inline": True},
            ],
            color=0x57F287,
        )
        return {
            "ok": ok,
            "statusCode": status_code,
            "message": message,
        }

    async def shutdown(self) -> None:
        tasks = list(self._bg_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._bg_tasks.clear()
