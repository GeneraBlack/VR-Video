from __future__ import annotations

import json

VALID_OVERLAY_THEMES: frozenset[str] = frozenset({"glass", "dark", "neon"})
VALID_OVERLAY_ALIGNS: frozenset[str] = frozenset({"left", "right"})


def render_overlay_html(
    room_id: int,
    *,
    theme: str = "glass",
    compact: bool = False,
    align: str = "left",
    branded: bool = True,
) -> str:
    """Render a zero-dependency transparent OBS/Twitch Browser-Source HTML page.

    All dynamic DOM updates use strictly textContent and safe attribute setters.
    """
    safe_room_id = max(0, min(511, int(room_id)))
    safe_room_num = safe_room_id + 1
    clean_theme = (theme or "glass").strip().lower()
    if clean_theme not in VALID_OVERLAY_THEMES:
        clean_theme = "glass"
    clean_align = (align or "left").strip().lower()
    if clean_align not in VALID_OVERLAY_ALIGNS:
        clean_align = "left"
    is_compact = bool(compact)
    is_branded = bool(branded)

    body_classes = [
        f"theme-{clean_theme}",
        f"align-{clean_align}",
    ]
    if is_compact:
        body_classes.append("is-compact")
    body_class_attr = " ".join(body_classes)

    cfg_json = json.dumps(
        {
            "roomId": safe_room_id,
            "roomNum": safe_room_num,
            "theme": clean_theme,
            "compact": is_compact,
            "align": clean_align,
            "branded": is_branded,
        },
        separators=(",", ":"),
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>VR-Video Overlay — Room {safe_room_num}</title>
<style>
  :root {{
    --brand-a: #38bdf8;
    --brand-b: #a855f7;
    --brand-a-rgb: 56, 189, 248;
    --brand-b-rgb: 168, 85, 247;
    --brand-badge-text: #7dd3fc;
  }}
  *, *::before, *::after {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100%;
    background: transparent !important;
    overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, Helvetica, Arial, sans-serif;
    color: #f8fafc;
    -webkit-font-smoothing: antialiased;
  }}
  body {{
    display: flex;
    align-items: flex-end;
    padding: 20px;
  }}
  body.align-left {{ justify-content: flex-start; }}
  body.align-right {{ justify-content: flex-end; }}

  .overlay-card {{
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    width: 460px;
    max-width: calc(100vw - 40px);
    padding: 14px 16px;
    border-radius: 18px;
    opacity: 1;
    transform: translateY(0);
    transition: opacity 0.4s ease, transform 0.4s ease, border-color 0.35s ease, box-shadow 0.35s ease;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
  }}
  .overlay-main {{
    display: flex;
    align-items: center;
    gap: 14px;
    min-width: 0;
  }}
  .overlay-brand-strip {{
    display: flex;
    align-items: center;
    gap: 8px;
    padding-bottom: 8px;
    border-bottom: 1px solid rgba(var(--brand-a-rgb), 0.28);
    min-width: 0;
  }}
  .overlay-brand-logo {{
    width: 22px;
    height: 22px;
    border-radius: 6px;
    object-fit: contain;
    flex-shrink: 0;
    background: rgba(15, 23, 42, 0.65);
    border: 1px solid rgba(var(--brand-a-rgb), 0.4);
    padding: 1px;
    display: block;
  }}
  .overlay-brand-title {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--brand-badge-text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex: 1 1 auto;
    min-width: 0;
  }}
  .overlay-card.is-idle {{
    opacity: 0;
    transform: translateY(14px);
    pointer-events: none;
  }}

  body.theme-glass .overlay-card {{
    background: rgba(15, 23, 42, 0.72);
    backdrop-filter: blur(18px) saturate(140%);
    -webkit-backdrop-filter: blur(18px) saturate(140%);
    border: 1px solid rgba(148, 163, 184, 0.28);
  }}
  body.theme-dark .overlay-card {{
    background: rgba(9, 11, 18, 0.94);
    border: 1px solid rgba(100, 116, 139, 0.35);
  }}
  body.theme-neon .overlay-card {{
    background: linear-gradient(135deg, rgba(16, 10, 36, 0.88), rgba(10, 26, 48, 0.88));
    border: 1px solid rgba(56, 189, 248, 0.72);
    box-shadow: 0 0 26px rgba(56, 189, 248, 0.32), 0 0 52px rgba(232, 121, 249, 0.2);
  }}
  .overlay-card.is-branded {{
    border-color: rgba(var(--brand-a-rgb), 0.65);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.44), 0 0 24px rgba(var(--brand-a-rgb), 0.22);
  }}
  body.theme-neon .overlay-card.is-branded {{
    border-color: rgba(var(--brand-a-rgb), 0.8);
    box-shadow: 0 0 26px rgba(var(--brand-a-rgb), 0.36), 0 0 52px rgba(var(--brand-b-rgb), 0.24);
  }}
  .overlay-card.is-branded .progress-fill {{
    background: linear-gradient(90deg, var(--brand-a), var(--brand-b));
  }}
  .overlay-card.is-branded .badge:not(.is-live):not(.is-paused) {{
    background: rgba(var(--brand-a-rgb), 0.22);
    border-color: rgba(var(--brand-a-rgb), 0.52);
    color: var(--brand-badge-text);
  }}

  body.is-compact .overlay-card {{
    width: 360px;
    padding: 10px 12px;
    gap: 8px;
    border-radius: 14px;
  }}
  body.is-compact .overlay-main {{
    gap: 10px;
  }}
  body.is-compact .overlay-brand-strip {{
    padding-bottom: 6px;
    gap: 6px;
  }}
  body.is-compact .overlay-brand-logo {{
    width: 18px;
    height: 18px;
  }}

  .cover-wrap {{
    position: relative;
    flex: 0 0 84px;
    width: 84px;
    height: 84px;
    border-radius: 12px;
    overflow: hidden;
    background: linear-gradient(135deg, #1e293b, #0f172a);
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1px solid rgba(255, 255, 255, 0.12);
  }}
  body.is-compact .cover-wrap {{
    flex: 0 0 58px;
    width: 58px;
    height: 58px;
    border-radius: 10px;
  }}
  .cover-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}
  .cover-fallback {{
    font-size: 28px;
    opacity: 0.75;
    user-select: none;
  }}

  .meta {{
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}
  .top-row {{
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }}
  .badge {{
    display: inline-flex;
    align-items: center;
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    background: rgba(56, 189, 248, 0.22);
    color: #7dd3fc;
    border: 1px solid rgba(56, 189, 248, 0.4);
    flex-shrink: 0;
  }}
  .badge.is-live {{
    background: rgba(239, 68, 68, 0.26);
    color: #fca5a5;
    border-color: rgba(248, 113, 113, 0.55);
  }}
  .badge.is-paused {{
    background: rgba(245, 158, 11, 0.22);
    color: #fcd34d;
    border-color: rgba(251, 191, 36, 0.45);
  }}
  .requested-by {{
    font-size: 11px;
    color: #cbd5e1;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .title {{
    font-size: 16px;
    font-weight: 700;
    line-height: 1.25;
    color: #ffffff;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  body.is-compact .title {{ font-size: 14px; }}
  .artist {{
    font-size: 13px;
    color: #94a3b8;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  body.is-compact .artist {{ font-size: 12px; }}

  .dedication {{
    font-size: 12px;
    color: #fde68a;
    background: rgba(251, 191, 36, 0.14);
    border-left: 2px solid #f59e0b;
    padding: 3px 8px;
    border-radius: 6px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}

  .progress-wrap {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 2px;
  }}
  .progress-track {{
    flex: 1 1 auto;
    height: 5px;
    border-radius: 999px;
    background: rgba(148, 163, 184, 0.28);
    overflow: hidden;
  }}
  .progress-fill {{
    height: 100%;
    width: 0%;
    border-radius: 999px;
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    transition: width 0.4s linear;
  }}
  body.theme-neon .progress-fill {{
    background: linear-gradient(90deg, #22d3ee, #e879f9);
  }}
  .progress-time {{
    font-size: 11px;
    font-variant-numeric: tabular-nums;
    color: #cbd5e1;
    flex-shrink: 0;
  }}

  .up-next {{
    font-size: 11px;
    color: #94a3b8;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-top: 2px;
    border-top: 1px solid rgba(148, 163, 184, 0.16);
  }}
  body.is-compact .up-next {{ display: none; }}

  .hidden {{ display: none !important; }}
</style>
</head>
<body class="{body_class_attr}">
  <div id="overlayCard" class="overlay-card is-idle" role="region" aria-label="Now Playing Overlay">
    <div id="overlayBrandStrip" class="overlay-brand-strip hidden">
      <img id="overlayBrandLogo" class="overlay-brand-logo hidden" alt="" />
      <span id="overlayBrandTitle" class="overlay-brand-title"></span>
    </div>
    <div class="overlay-main">
      <div class="cover-wrap">
        <img id="overlayCover" class="cover-img hidden" alt="" />
        <span id="overlayCoverFallback" class="cover-fallback" aria-hidden="true">&#9835;</span>
      </div>
      <div class="meta">
        <div class="top-row">
          <span id="overlayBadge" class="badge">VIDEO</span>
          <span id="overlayRequestedBy" class="requested-by hidden"></span>
        </div>
        <div id="overlayTitle" class="title"></div>
        <div id="overlayArtist" class="artist hidden"></div>
        <div id="overlayDedication" class="dedication hidden"></div>
        <div id="overlayProgressWrap" class="progress-wrap hidden">
          <div class="progress-track"><div id="overlayProgressFill" class="progress-fill"></div></div>
          <span id="overlayProgressTime" class="progress-time">00:00 / 00:00</span>
        </div>
        <div id="overlayUpNext" class="up-next hidden"></div>
      </div>
    </div>
  </div>

<script>
(function () {{
  "use strict";
  var CFG = {cfg_json};
  var isBranded = CFG.branded !== false;
  try {{
    var qs = new URLSearchParams(window.location.search || "");
    if (qs.has("branded")) {{
      var bv = String(qs.get("branded") || "").trim().toLowerCase();
      if (bv === "0" || bv === "false" || bv === "no" || bv === "off") {{
        isBranded = false;
      }} else if (bv === "1" || bv === "true" || bv === "yes" || bv === "on") {{
        isBranded = true;
      }}
    }}
  }} catch (_qsErr) {{}}

  var card = document.getElementById("overlayCard");
  var brandStrip = document.getElementById("overlayBrandStrip");
  var brandLogoImg = document.getElementById("overlayBrandLogo");
  var brandTitleEl = document.getElementById("overlayBrandTitle");
  var coverImg = document.getElementById("overlayCover");
  var coverFallback = document.getElementById("overlayCoverFallback");
  var badgeEl = document.getElementById("overlayBadge");
  var reqEl = document.getElementById("overlayRequestedBy");
  var titleEl = document.getElementById("overlayTitle");
  var artistEl = document.getElementById("overlayArtist");
  var dedicationEl = document.getElementById("overlayDedication");
  var progressWrap = document.getElementById("overlayProgressWrap");
  var progressFill = document.getElementById("overlayProgressFill");
  var progressTime = document.getElementById("overlayProgressTime");
  var upNextEl = document.getElementById("overlayUpNext");

  var latestState = null;
  var serverClockOffsetSec = 0;
  var lastCoverUrl = "";
  var lastBrandLogoUrl = "";
  var brandLogoBroken = false;
  var sse = null;
  var sseConnected = false;
  var reconnectDelayMs = 2000;
  var reconnectTimer = null;

  coverImg.addEventListener("error", function () {{
    coverImg.classList.add("hidden");
    coverFallback.classList.remove("hidden");
  }});

  if (brandLogoImg) {{
    brandLogoImg.addEventListener("error", function () {{
      brandLogoBroken = true;
      brandLogoImg.removeAttribute("src");
      brandLogoImg.classList.add("hidden");
      if (brandStrip && brandTitleEl && !String(brandTitleEl.textContent || "").trim()) {{
        brandStrip.classList.add("hidden");
      }}
    }});
  }}

  function parseBrandHex(raw) {{
    var s = String(raw || "").trim();
    return /^#[0-9a-fA-F]{{6}}$/.test(s) ? s.toUpperCase() : "";
  }}

  function hexToRgb(hex) {{
    if (!hex) return null;
    return {{
      r: parseInt(hex.slice(1, 3), 16),
      g: parseInt(hex.slice(3, 5), 16),
      b: parseInt(hex.slice(5, 7), 16)
    }};
  }}

  function ensureReadableBadgeHex(rgb) {{
    if (!rgb) return "#7dd3fc";
    function toLin(c) {{
      var v = c / 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    }}
    var r = rgb.r, g = rgb.g, b = rgb.b;
    for (var step = 0; step < 6; step++) {{
      var lum = 0.2126 * toLin(r) + 0.7152 * toLin(g) + 0.0722 * toLin(b);
      if (lum >= 0.40) break;
      r = Math.round(r + (255 - r) * 0.28);
      g = Math.round(g + (255 - g) * 0.28);
      b = Math.round(b + (255 - b) * 0.28);
    }}
    function h2(n) {{
      var s = Math.max(0, Math.min(255, n)).toString(16);
      return s.length < 2 ? ("0" + s) : s;
    }}
    return "#" + h2(r) + h2(g) + h2(b);
  }}

  function clearOverlayBranding() {{
    var rootStyle = document.documentElement && document.documentElement.style;
    if (rootStyle && typeof rootStyle.removeProperty === "function") {{
      rootStyle.removeProperty("--brand-a");
      rootStyle.removeProperty("--brand-b");
      rootStyle.removeProperty("--brand-a-rgb");
      rootStyle.removeProperty("--brand-b-rgb");
      rootStyle.removeProperty("--brand-badge-text");
    }}
    if (card) card.classList.remove("is-branded");
    lastBrandLogoUrl = "";
    brandLogoBroken = false;
    if (brandLogoImg) {{
      brandLogoImg.removeAttribute("src");
      brandLogoImg.classList.add("hidden");
    }}
    if (brandTitleEl) brandTitleEl.textContent = "";
    if (brandStrip) brandStrip.classList.add("hidden");
  }}

  function applyBranding(state) {{
    if (!isBranded || !state || typeof state !== "object") {{
      clearOverlayBranding();
      return;
    }}
    var bMode = String(state.brandingMode || "global").trim().toLowerCase();
    if (bMode === "none") {{
      clearOverlayBranding();
      return;
    }}

    var colA = parseBrandHex(state.brandColorA);
    var colB = parseBrandHex(state.brandColorB);
    var rootStyle = document.documentElement && document.documentElement.style;
    if (colA || colB) {{
      var effA = colA || colB;
      var effB = colB || colA;
      var rgbA = hexToRgb(effA);
      var rgbB = hexToRgb(effB);
      if (rootStyle && typeof rootStyle.setProperty === "function" && rgbA && rgbB) {{
        rootStyle.setProperty("--brand-a", effA);
        rootStyle.setProperty("--brand-b", effB);
        rootStyle.setProperty("--brand-a-rgb", rgbA.r + ", " + rgbA.g + ", " + rgbA.b);
        rootStyle.setProperty("--brand-b-rgb", rgbB.r + ", " + rgbB.g + ", " + rgbB.b);
        rootStyle.setProperty("--brand-badge-text", ensureReadableBadgeHex(rgbA));
      }}
      if (card) card.classList.add("is-branded");
    }} else {{
      if (rootStyle && typeof rootStyle.removeProperty === "function") {{
        rootStyle.removeProperty("--brand-a");
        rootStyle.removeProperty("--brand-b");
        rootStyle.removeProperty("--brand-a-rgb");
        rootStyle.removeProperty("--brand-b-rgb");
        rootStyle.removeProperty("--brand-badge-text");
      }}
      if (card) card.classList.remove("is-branded");
    }}

    var bLayout = String(state.brandingLayout || "").trim().toLowerCase();
    var bVer = String(state.brandingVersion || "").trim();
    var nextLogoUrl = (bMode === "custom" && bLayout === "atlas2048" && bVer)
      ? ("/api/v1/rooms/" + String(CFG.roomId) + "/branding/slot/logo?v=" + encodeURIComponent(bVer))
      : "";
    if (nextLogoUrl !== lastBrandLogoUrl) {{
      lastBrandLogoUrl = nextLogoUrl;
      brandLogoBroken = false;
      if (brandLogoImg) {{
        if (nextLogoUrl) {{
          brandLogoImg.setAttribute("src", nextLogoUrl);
        }} else {{
          brandLogoImg.removeAttribute("src");
        }}
      }}
    }}
    var showLogo = Boolean(nextLogoUrl && !brandLogoBroken);
    if (brandLogoImg) {{
      brandLogoImg.classList.toggle("hidden", !showLogo);
    }}

    var evTitle = String(state.eventTitle || "").trim().slice(0, 80);
    if (brandTitleEl) {{
      brandTitleEl.textContent = evTitle;
    }}
    if (brandStrip) {{
      brandStrip.classList.toggle("hidden", !showLogo && !evTitle);
    }}
  }}

  function fmtTime(sec) {{
    var s = Math.max(0, Math.floor(Number(sec) || 0));
    var h = Math.floor(s / 3600);
    var m = Math.floor((s % 3600) / 60);
    var r = s % 60;
    var mm = (m < 10 ? "0" : "") + String(m);
    var ss = (r < 10 ? "0" : "") + String(r);
    return h > 0 ? (String(h) + ":" + mm + ":" + ss) : (mm + ":" + ss);
  }}

  function pickActiveAndNext(items) {{
    if (!Array.isArray(items) || items.length === 0) {{
      return {{ active: null, next: null }};
    }}
    var activeIdx = -1;
    var bestSeq = -Infinity;
    for (var i = 0; i < items.length; i++) {{
      if (items[i] && items[i].playNow) {{
        var seqVal = (typeof items[i].seq === "number" && isFinite(items[i].seq)) ? items[i].seq : i;
        if (activeIdx < 0 || seqVal >= bestSeq) {{
          activeIdx = i;
          bestSeq = seqVal;
        }}
      }}
    }}
    if (activeIdx < 0) {{
      activeIdx = 0;
    }}
    var active = items[activeIdx] || null;
    var next = null;
    for (var j = 0; j < items.length; j++) {{
      if (j !== activeIdx && items[j]) {{
        next = items[j];
        break;
      }}
    }}
    return {{ active: active, next: next }};
  }}

  function computePosition(state, active) {{
    if (!state || !active) return 0;
    var basePos = Number(state.transportPositionSec);
    if (!isFinite(basePos) || basePos < 0) basePos = 0;
    var paused = Boolean(state.transportPaused);
    var updatedAt = Number(state.transportUpdatedAtUnix);
    var pos = basePos;
    if (!paused && isFinite(updatedAt) && updatedAt > 0) {{
      var estServerNow = (Date.now() / 1000) - serverClockOffsetSec;
      pos = basePos + Math.max(0, estServerNow - updatedAt);
    }}
    var dur = Number(active.duration);
    if (isFinite(dur) && dur > 0) {{
      pos = Math.min(pos, dur);
    }}
    return Math.max(0, pos);
  }}

  function renderProgress() {{
    if (!latestState) return;
    var pair = pickActiveAndNext(latestState.items);
    var active = pair.active;
    if (!active) {{
      progressWrap.classList.add("hidden");
      return;
    }}
    var dur = Number(active.duration);
    var isLive = String(active.mediaType || "").toLowerCase() === "live";
    if (isLive || !isFinite(dur) || dur <= 0) {{
      progressWrap.classList.add("hidden");
      return;
    }}
    var cur = computePosition(latestState, active);
    var pct = Math.max(0, Math.min(100, (cur / dur) * 100));
    progressFill.style.width = pct.toFixed(2) + "%";
    progressTime.textContent = fmtTime(cur) + " / " + fmtTime(dur);
    progressWrap.classList.remove("hidden");
  }}

  function applyState(raw) {{
    var state = (raw && raw.state && typeof raw.state === "object") ? raw.state : raw;
    if (!state || typeof state !== "object") return;
    if (typeof state.serverNowUnix === "number" && isFinite(state.serverNowUnix) && state.serverNowUnix > 0) {{
      serverClockOffsetSec = (Date.now() / 1000) - state.serverNowUnix;
    }}
    latestState = state;
    applyBranding(state);

    var pair = pickActiveAndNext(state.items);
    var active = pair.active;
    var next = pair.next;
    if (!active) {{
      card.classList.add("is-idle");
      return;
    }}

    card.classList.remove("is-idle");
    titleEl.textContent = String(active.title || active.sourceUrl || "Now Playing");

    var artistText = String(active.artist || "").trim();
    if (artistText) {{
      artistEl.textContent = artistText;
      artistEl.classList.remove("hidden");
    }} else {{
      artistEl.textContent = "";
      artistEl.classList.add("hidden");
    }}

    var mtype = String(active.mediaType || "video").toLowerCase();
    var isLive = mtype === "live";
    var isPaused = Boolean(state.transportPaused);
    badgeEl.classList.remove("is-live", "is-paused");
    if (isPaused) {{
      badgeEl.classList.add("is-paused");
      badgeEl.textContent = "PAUSED";
    }} else if (isLive) {{
      badgeEl.classList.add("is-live");
      badgeEl.textContent = "LIVE";
    }} else if (mtype === "audio") {{
      badgeEl.textContent = "AUDIO";
    }} else {{
      badgeEl.textContent = "VIDEO";
    }}

    var reqBy = String(active.submittedBy || "").trim();
    if (reqBy) {{
      reqEl.textContent = "Requested by " + reqBy;
      reqEl.classList.remove("hidden");
    }} else {{
      reqEl.textContent = "";
      reqEl.classList.add("hidden");
    }}

    var ded = String(active.dedication || "").trim();
    if (ded) {{
      dedicationEl.textContent = "\\uD83D\\uDC8C " + ded;
      dedicationEl.classList.remove("hidden");
    }} else {{
      dedicationEl.textContent = "";
      dedicationEl.classList.add("hidden");
    }}

    var hasThumb = Boolean(active.hasThumbnail && typeof active.dynSlot === "number" && active.dynSlot >= 0);
    if (hasThumb) {{
      var nextThumbUrl = "/api/v1/dyn/thumb/" + String(active.dynSlot) + ".jpg";
      if (nextThumbUrl !== lastCoverUrl) {{
        lastCoverUrl = nextThumbUrl;
        coverImg.setAttribute("src", nextThumbUrl);
      }}
      coverImg.classList.remove("hidden");
      coverFallback.classList.add("hidden");
    }} else {{
      lastCoverUrl = "";
      coverImg.removeAttribute("src");
      coverImg.classList.add("hidden");
      coverFallback.classList.remove("hidden");
    }}

    if (next && next.title) {{
      upNextEl.textContent = "Up Next: " + String(next.title);
      upNextEl.classList.remove("hidden");
    }} else {{
      upNextEl.textContent = "";
      upNextEl.classList.add("hidden");
    }}

    renderProgress();
  }}

  function pollState() {{
    fetch("/api/v1/rooms/" + String(CFG.roomId) + "/state.json?peek=1", {{ cache: "no-store" }})
      .then(function (resp) {{ return resp.ok ? resp.json() : null; }})
      .then(function (data) {{ if (data) applyState(data); }})
      .catch(function () {{}});
  }}

  function scheduleReconnect() {{
    if (reconnectTimer) return;
    var delay = reconnectDelayMs;
    reconnectDelayMs = Math.min(15000, Math.round(reconnectDelayMs * 1.6));
    reconnectTimer = setTimeout(function () {{
      reconnectTimer = null;
      connectSse();
    }}, delay);
  }}

  function handleSsePayload(ev) {{
    if (!ev || !ev.data) return;
    try {{
      var parsed = JSON.parse(ev.data);
      applyState(parsed);
    }} catch (_e) {{}}
  }}

  function connectSse() {{
    if (typeof EventSource === "undefined") {{
      return;
    }}
    if (sse) {{
      try {{ sse.close(); }} catch (_e) {{}}
      sse = null;
    }}
    try {{
      sse = new EventSource("/api/v1/rooms/" + String(CFG.roomId) + "/events");
      sse.onopen = function () {{
        sseConnected = true;
        reconnectDelayMs = 2000;
      }};
      sse.addEventListener("state", handleSsePayload);
      sse.addEventListener("branding", handleSsePayload);
      sse.addEventListener("show", handleSsePayload);
      sse.addEventListener("reaction", handleSsePayload);
      sse.onmessage = handleSsePayload;
      sse.onerror = function () {{
        sseConnected = false;
        try {{ sse.close(); }} catch (_e) {{}}
        sse = null;
        pollState();
        scheduleReconnect();
      }};
    }} catch (_e) {{
      sseConnected = false;
      scheduleReconnect();
    }}
  }}

  pollState();
  connectSse();
  setInterval(renderProgress, 500);
  setInterval(function () {{
    if (!sseConnected) pollState();
  }}, 10000);
}})();
</script>
</body>
</html>
"""
