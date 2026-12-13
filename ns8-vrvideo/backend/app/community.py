from __future__ import annotations

import hashlib
import hmac
import secrets
from urllib.parse import parse_qs, urlparse

from .models import CommunitySubmission, PlaylistEntrySource, PlaylistSourceConfig

PBKDF2_ITERATIONS = 210_000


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


def canonical_dedupe_key(url: str) -> str:
    """Normalize a URL (including YouTube ID variants) for deduplication."""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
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

    norm_path = path.rstrip("/") or "/"
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{parsed.scheme.lower()}://{host}{norm_path}{query}"


def default_title_from_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    tail = (parsed.path or "").rsplit("/", 1)[-1]
    if tail and len(tail) >= 3 and tail.lower() not in ("watch", "stream", "download"):
        return sanitize_text(tail, 120)
    return sanitize_text(f"{host}{parsed.path}", 120) or "Community Media"


def build_community_playlist_source(
    entries: list[CommunitySubmission],
    title: str,
    max_items: int,
) -> PlaylistSourceConfig | None:
    if not entries:
        return None
    capped = entries[: max(1, min(max_items, 200))]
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
        maxItems=max(1, min(max_items, 200)),
        entries=playlist_entries,
    )


PORTAL_HTML = r"""<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>VR-Video — Globaler Katalog &amp; Fallback Relay</title>
  <style>
    :root { color-scheme: dark; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: #161616; color: #f4f4f4; min-height: 100vh; padding: 24px 16px 48px; }
    .wrap { width: 100%; max-width: 820px; margin: 0 auto; }
    .hero { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 18px; }
    h1 { margin: 0; font-size: 1.6rem; }
    .badge { padding: 4px 10px; border-radius: 999px; background: #198038; color: #fff; font-weight: 600; font-size: 0.78rem; }
    .badge.off { background: #6f6f6f; }
    .tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
    .tab-btn { background: #262626; color: #c6c6c6; border: 1px solid #393939; border-radius: 8px; padding: 10px 18px; font-size: 0.95rem; font-weight: 600; cursor: pointer; }
    .tab-btn.active { background: #0f62fe; color: #fff; border-color: #0f62fe; }
    .card { background: #262626; border: 1px solid #393939; border-radius: 10px; padding: 24px; box-shadow: 0 10px 28px rgba(0,0,0,0.4); margin-bottom: 18px; }
    p.sub { margin: 0 0 18px; color: #c6c6c6; line-height: 1.45; font-size: 0.94rem; }
    label { display: block; font-size: 0.84rem; color: #c6c6c6; margin: 12px 0 6px; }
    input[type="url"], input[type="text"], input[type="password"], select { width: 100%; padding: 11px 12px; border-radius: 6px; border: 1px solid #525252; background: #161616; color: #f4f4f4; font-size: 0.95rem; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    @media (max-width: 620px) { .row { grid-template-columns: 1fr; } }
    .actions { display: flex; gap: 10px; margin-top: 16px; flex-wrap: wrap; align-items: center; }
    button.primary { background: #0f62fe; color: #fff; border: 0; border-radius: 6px; padding: 11px 18px; font-size: 0.95rem; font-weight: 600; cursor: pointer; }
    button.primary:hover { background: #0353e9; }
    button.primary:disabled { opacity: 0.55; cursor: not-allowed; }
    button.sec { background: #393939; color: #fff; border: 0; border-radius: 6px; padding: 10px 15px; font-size: 0.9rem; cursor: pointer; }
    button.sec:hover { background: #4c4c4c; }
    .msg { margin-top: 12px; font-size: 0.9rem; min-height: 1.3em; }
    .msg.ok { color: #42be65; }
    .msg.err { color: #ff8389; }
    .hidden { display: none; }
    .list-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
    .list-head h2 { margin: 0; font-size: 1.15rem; }
    .search-box { max-width: 280px; }
    .items { display: flex; flex-direction: column; gap: 8px; }
    .item { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 8px; background: #161616; border: 1px solid #393939; flex-wrap: wrap; }
    .item-main { min-width: 0; flex: 1; }
    .item-title { font-weight: 600; font-size: 0.96rem; word-break: break-word; }
    .item-meta { font-size: 0.82rem; color: #a8a8a8; margin-top: 4px; word-break: break-all; }
    .pill { display: inline-block; padding: 2px 7px; border-radius: 4px; font-size: 0.72rem; font-weight: 700; margin-right: 6px; background: #393939; color: #f4f4f4; }
    .pill.audio { background: #8a3ffc; }
    .pill.live { background: #da1e28; }
    .pill.slot { background: #005d5d; }
    .out-wrap { margin-top: 16px; padding: 14px; border-radius: 8px; background: #161616; border: 1px solid #393939; }
    .footer { margin-top: 14px; font-size: 0.82rem; color: #a8a8a8; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
  </style>
</head>
<body>
  <main class="wrap">
    <div class="hero">
      <div>
        <h1>VR-Video — Globaler Katalog</h1>
      </div>
      <span class="badge" id="verBadge">NS8 Relay</span>
    </div>

    <div class="tabs">
      <button type="button" class="tab-btn active" id="tabBtnCatalog">Globaler Katalog (URL einreichen)</button>
      <button type="button" class="tab-btn" id="tabBtnRelay">Direkt-Fallback-Link</button>
    </div>

    <!-- TAB 1: Community Catalog Submission & Live Browser -->
    <section id="tabCatalog">
      <div class="card">
        <p class="sub">F&uuml;ge hier YouTube-, Audio- (MP3/OGG/WAV/FLAC mit automatischem Visualizer), Video- oder Stream-URLs hinzu. Eingereichte Links landen sofort im globalen Katalog und sind in allen VRChat-Welten mit dem VR-Video-Player (PC, Quest &amp; iOS) unter <strong>Playlists &rarr; <span id="plTitleSpan">Community (Global)</span></strong> abspielbar.</p>

        <div id="disabledNotice" class="msg err hidden">Das &ouml;ffentliche Einreichen ist vom Administrator aktuell deaktiviert.</div>

        <form id="submitForm">
          <label for="subUrl">Medien-URL (YouTube, MP3, MP4, Stream &hellip;) *</label>
          <input id="subUrl" type="url" required placeholder="https://www.youtube.com/watch?v=... oder https://.../song.mp3" autocomplete="off" />

          <div class="row">
            <div>
              <label for="subTitle">Titel (optional — wird sonst aus der URL abgeleitet)</label>
              <input id="subTitle" type="text" maxlength="120" placeholder="z. B. Lo-Fi Beats Mix" />
            </div>
            <div>
              <label for="subArtist">K&uuml;nstler / Kanal (optional)</label>
              <input id="subArtist" type="text" maxlength="80" placeholder="z. B. Synthwave Radio" />
            </div>
          </div>

          <div class="row">
            <div>
              <label for="subMedia">Medientyp</label>
              <select id="subMedia">
                <option value="auto">Automatisch erkennen</option>
                <option value="video">Video</option>
                <option value="audio">Nur Audio (Screen-Visualizer)</option>
                <option value="live">Livestream</option>
              </select>
            </div>
            <div>
              <label for="subBy">Dein Name / Nickname (optional)</label>
              <input id="subBy" type="text" maxlength="40" placeholder="VRChat-Name" />
            </div>
          </div>

          <div id="passcodeWrap" class="hidden">
            <label for="subPasscode">Community-Passcode *</label>
            <input id="subPasscode" type="password" maxlength="128" placeholder="Passcode vom Server-Admin" autocomplete="off" />
          </div>

          <div class="actions">
            <button id="submitBtn" type="submit" class="primary">Zum globalen Katalog hinzuf&uuml;gen</button>
            <button id="refreshBtn" type="button" class="sec">Katalog aktualisieren</button>
          </div>
          <div id="subMsg" class="msg"></div>
        </form>
      </div>

      <div class="card">
        <div class="list-head">
          <h2>Aktueller Community-Katalog (<span id="countSpan">0</span>/<span id="maxSpan">100</span>)</h2>
          <input id="searchBox" class="search-box" type="text" placeholder="Suchen..." />
        </div>
        <div id="itemsContainer" class="items"></div>
      </div>
    </section>

    <!-- TAB 2: Direct Ad-hoc Fallback Helper -->
    <section id="tabRelay" class="hidden">
      <div class="card">
        <p class="sub">F&uuml;r einmalige Links ohne Eintrag im globalen Katalog: wandle hier eine URL in einen direkten VRChat-Fallback-Link um und f&uuml;ge ihn direkt in das URL-Feld im Player ein.</p>

        <label for="srcUrl">Medien-URL</label>
        <input id="srcUrl" type="url" placeholder="https://www.youtube.com/watch?v=..." autocomplete="off" />

        <div class="row">
          <div>
            <label for="platform">Zielplattform</label>
            <select id="platform">
              <option value="pc">PC (Standard / 1080p)</option>
              <option value="android">Quest / Android (HTTPS H.264)</option>
              <option value="ios">iOS (HTTPS H.264 / HLS)</option>
            </select>
          </div>
          <div>
            <label for="media">Modus</label>
            <select id="media">
              <option value="auto">Automatisch (Video / Audio-Visualizer)</option>
              <option value="audio">Nur Audio (Visualizer erzwingen)</option>
            </select>
          </div>
        </div>

        <div class="out-wrap">
          <label for="outUrl" style="margin-top:0">Fertiger VRChat-Fallback-Link</label>
          <input id="outUrl" type="text" readonly placeholder="URL oben einf&uuml;gen..." />
          <div class="actions">
            <button id="copyBtn" type="button" class="primary">Link kopieren</button>
            <button id="clearBtn" type="button" class="sec">Leeren</button>
          </div>
          <div id="msg" class="msg"></div>
        </div>
      </div>
    </section>

    <div class="footer">
      <span id="srvInfo">Pr&uuml;fe Serverstatus&hellip;</span>
      <span>Protokoll v1 &middot; Direkt in VRChat syncbar</span>
    </div>
  </main>

  <script>
    (function () {
      var tabBtnCatalog = document.getElementById("tabBtnCatalog");
      var tabBtnRelay = document.getElementById("tabBtnRelay");
      var tabCatalog = document.getElementById("tabCatalog");
      var tabRelay = document.getElementById("tabRelay");

      function setTab(which) {
        var isCat = which === "catalog";
        tabBtnCatalog.classList.toggle("active", isCat);
        tabBtnRelay.classList.toggle("active", !isCat);
        tabCatalog.classList.toggle("hidden", !isCat);
        tabRelay.classList.toggle("hidden", isCat);
      }
      tabBtnCatalog.addEventListener("click", function () { setTab("catalog"); });
      tabBtnRelay.addEventListener("click", function () { setTab("relay"); });

      // ---- Community Catalog Logic (XSS-safe DOM creation via textContent only) ----
      var allItems = [];
      var itemsContainer = document.getElementById("itemsContainer");
      var searchBox = document.getElementById("searchBox");
      var subForm = document.getElementById("submitForm");
      var subUrl = document.getElementById("subUrl");
      var subTitle = document.getElementById("subTitle");
      var subArtist = document.getElementById("subArtist");
      var subMedia = document.getElementById("subMedia");
      var subBy = document.getElementById("subBy");
      var subPasscode = document.getElementById("subPasscode");
      var passcodeWrap = document.getElementById("passcodeWrap");
      var disabledNotice = document.getElementById("disabledNotice");
      var submitBtn = document.getElementById("submitBtn");
      var subMsg = document.getElementById("subMsg");
      var plTitleSpan = document.getElementById("plTitleSpan");
      var countSpan = document.getElementById("countSpan");
      var maxSpan = document.getElementById("maxSpan");

      function copyText(text, feedbackEl, okText) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            if (feedbackEl) {
              feedbackEl.className = "msg ok";
              feedbackEl.textContent = okText;
            }
          }).catch(function () {});
        }
      }

      function renderItems() {
        var q = (searchBox.value || "").trim().toLowerCase();
        while (itemsContainer.firstChild) {
          itemsContainer.removeChild(itemsContainer.firstChild);
        }
        var filtered = allItems.filter(function (it) {
          if (!q) return true;
          return ((it.title || "") + " " + (it.artist || "") + " " + (it.submittedBy || "")).toLowerCase().indexOf(q) >= 0;
        });
        if (!filtered.length) {
          var empty = document.createElement("p");
          empty.className = "sub";
          empty.textContent = allItems.length ? "Keine passenden Eintr\u00e4ge gefunden." : "Noch keine Community-Eintr\u00e4ge vorhanden — reiche oben den ersten Link ein!";
          itemsContainer.appendChild(empty);
          return;
        }
        filtered.forEach(function (it) {
          var row = document.createElement("div");
          row.className = "item";

          var main = document.createElement("div");
          main.className = "item-main";

          var titleRow = document.createElement("div");
          titleRow.className = "item-title";

          if (typeof it.slot === "number" && it.slot >= 0) {
            var slotPill = document.createElement("span");
            slotPill.className = "pill slot";
            slotPill.textContent = "Slot #" + it.slot;
            titleRow.appendChild(slotPill);
          }

          var typePill = document.createElement("span");
          var mt = it.mediaType || "video";
          typePill.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
          typePill.textContent = mt.toUpperCase();
          titleRow.appendChild(typePill);

          var titleTxt = document.createTextNode(it.title || it.url);
          titleRow.appendChild(titleTxt);
          main.appendChild(titleRow);

          var meta = document.createElement("div");
          meta.className = "item-meta";
          var parts = [];
          if (it.artist) parts.push(it.artist);
          if (it.submittedBy) parts.push("eingereicht von " + it.submittedBy);
          if (it.submittedAt) parts.push(it.submittedAt.replace("T", " ").replace("Z", " UTC"));
          meta.textContent = parts.join(" \u00b7 ");
          main.appendChild(meta);

          row.appendChild(main);

          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "sec";
          btn.textContent = "URL kopieren";
          btn.addEventListener("click", function () {
            var targetUrl = (typeof it.slot === "number" && it.slot >= 0)
              ? (window.location.origin + "/api/v1/m/pc/" + it.slot)
              : (it.url || "");
            copyText(targetUrl, subMsg, "Slot-Link kopiert: " + targetUrl);
          });
          row.appendChild(btn);

          itemsContainer.appendChild(row);
        });
      }

      function loadCommunity() {
        fetch("/api/v1/community")
          .then(function (r) { return r.json(); })
          .then(function (data) {
            plTitleSpan.textContent = data.playlistTitle || "Community (Global)";
            countSpan.textContent = String(data.count || 0);
            maxSpan.textContent = String(data.maxEntries || 100);
            allItems = Array.isArray(data.items) ? data.items : [];
            passcodeWrap.classList.toggle("hidden", !data.passcodeRequired);
            subPasscode.required = Boolean(data.passcodeRequired);
            var enabled = Boolean(data.enabled);
            disabledNotice.classList.toggle("hidden", enabled);
            submitBtn.disabled = !enabled;
            renderItems();
          })
          .catch(function () {
            subMsg.className = "msg err";
            subMsg.textContent = "Community-Katalog konnte nicht geladen werden.";
          });
      }

      searchBox.addEventListener("input", renderItems);
      document.getElementById("refreshBtn").addEventListener("click", loadCommunity);

      subForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        subMsg.className = "msg";
        subMsg.textContent = "Pr\u00fcfe & speichere URL...";
        submitBtn.disabled = true;

        var payload = {
          url: (subUrl.value || "").trim(),
          title: (subTitle.value || "").trim(),
          artist: (subArtist.value || "").trim(),
          mediaType: subMedia.value || "auto",
          submittedBy: (subBy.value || "").trim(),
          passcode: subPasscode.value || ""
        };

        fetch("/api/v1/community/submit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(function (r) {
            return r.json().then(function (body) { return { status: r.status, body: body }; });
          })
          .then(function (res) {
            submitBtn.disabled = false;
            if (res.status >= 200 && res.status < 300) {
              subMsg.className = "msg ok";
              var slotTxt = typeof res.body.slot === "number" && res.body.slot >= 0 ? (" (Slot #" + res.body.slot + ")") : "";
              subMsg.textContent = res.body.alreadyExisted
                ? "URL war bereits im Katalog und wurde nach oben ger\u00fcckt" + slotTxt + "."
                : "Gespeichert! Jetzt in allen VRChat-Welten im Katalog verf\u00fcgbar" + slotTxt + ".";
              subUrl.value = "";
              subTitle.value = "";
              subArtist.value = "";
              loadCommunity();
              loadHealth();
            } else {
              subMsg.className = "msg err";
              var errMsg = (res.body && res.body.error && res.body.error.message) || "Fehler beim Speichern.";
              subMsg.textContent = errMsg;
            }
          })
          .catch(function () {
            submitBtn.disabled = false;
            subMsg.className = "msg err";
            subMsg.textContent = "Netzwerkfehler beim Senden.";
          });
      });

      // ---- Relay Fallback Helper Tab ----
      var srcEl = document.getElementById("srcUrl");
      var platEl = document.getElementById("platform");
      var mediaEl = document.getElementById("media");
      var outEl = document.getElementById("outUrl");
      var msgEl = document.getElementById("msg");

      function rebuild() {
        msgEl.textContent = "";
        var raw = (srcEl.value || "").trim();
        if (!raw) { outEl.value = ""; return; }
        if (!/^https?:\/\//i.test(raw)) {
          outEl.value = "";
          msgEl.className = "msg err";
          msgEl.textContent = "Bitte eine vollst\u00e4ndige http:// oder https:// URL eingeben.";
          return;
        }
        var base = window.location.origin + "/api/v1/r/" + encodeURIComponent(platEl.value) + "?u=" + encodeURIComponent(raw);
        if (mediaEl.value === "audio") { base += "&media=audio"; }
        outEl.value = base;
      }
      srcEl.addEventListener("input", rebuild);
      platEl.addEventListener("change", rebuild);
      mediaEl.addEventListener("change", rebuild);
      document.getElementById("copyBtn").addEventListener("click", function () {
        rebuild();
        if (!outEl.value) return;
        copyText(outEl.value, msgEl, "Fallback-Link kopiert — jetzt im VRChat-Player einf\u00fcgen!");
      });
      document.getElementById("clearBtn").addEventListener("click", function () {
        srcEl.value = ""; outEl.value = ""; msgEl.textContent = "";
      });

      // ---- Health ----
      var srvEl = document.getElementById("srvInfo");
      var verEl = document.getElementById("verBadge");
      function loadHealth() {
        fetch("/api/v1/health")
          .then(function (r) { return r.json(); })
          .then(function (h) {
            srvEl.textContent =
              "yt-dlp " + (h.ytdlpVersion || "?") +
              " \u00b7 " + (h.assignedSlots || 0) + " Katalog-Slots" +
              " \u00b7 " + (h.serverListSlots || 0) + " Server-Listen-Slots";
            verEl.textContent = "v" + (h.serverVersion || "1");
          })
          .catch(function () {
            srvEl.textContent = "Serverstatus nicht erreichbar";
          });
      }

      loadHealth();
      loadCommunity();
    })();
  </script>
</body>
</html>
"""
