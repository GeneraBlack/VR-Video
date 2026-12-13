"""Mobile-first, XSS-safe Public Web Portal HTML for VR-Video NS8 Relay."""
from __future__ import annotations

PORTAL_HTML = r"""<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover" />
  <title>VR-Video — Globaler Katalog &amp; Web-Remote</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #161616;
      --surface: #262626;
      --surface-alt: #1e1e1e;
      --border: #393939;
      --border-strong: #525252;
      --text: #f4f4f4;
      --muted: #c6c6c6;
      --subtle: #a8a8a8;
      --accent: #0f62fe;
      --accent-hover: #0353e9;
      --green: #198038;
      --green-hover: #146c2e;
      --green-text: #42be65;
      --red-text: #ff8389;
      --purple: #8a3ffc;
      --teal: #005d5d;
      --red: #da1e28;
      --warn: #f1c21b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      padding: 18px 14px 48px;
      line-height: 1.4;
    }
    .wrap { width: 100%; max-width: 880px; margin: 0 auto; }
    .hero {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 16px;
    }
    .hero-title { display: flex; flex-direction: column; gap: 2px; }
    h1 { margin: 0; font-size: 1.45rem; letter-spacing: -0.01em; }
    .hero-sub { margin: 0; font-size: 0.84rem; color: var(--subtle); }
    .hero-badges { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .badge {
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--green);
      color: #fff;
      font-weight: 600;
      font-size: 0.78rem;
      white-space: nowrap;
    }
    .badge.room { background: var(--accent); }
    .badge.off { background: #6f6f6f; }

    .tabs {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
      margin-bottom: 16px;
    }
    @media (max-width: 640px) {
      .tabs { grid-template-columns: 1fr; }
    }
    .tab-btn {
      background: var(--surface);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 11px 14px;
      font-size: 0.92rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 44px;
      transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
    }
    .tab-btn:hover { background: #303030; color: #fff; }
    .tab-btn.active {
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
    }

    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 20px;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38);
      margin-bottom: 16px;
    }
    @media (max-width: 620px) {
      .card { padding: 16px; }
    }
    .card h2 { margin: 0 0 8px; font-size: 1.12rem; }
    p.sub { margin: 0 0 14px; color: var(--muted); line-height: 1.45; font-size: 0.92rem; }
    label { display: block; font-size: 0.83rem; color: var(--muted); margin: 10px 0 6px; }
    input[type="url"],
    input[type="text"],
    input[type="number"],
    input[type="search"],
    input[type="password"],
    select {
      width: 100%;
      padding: 11px 12px;
      border-radius: 6px;
      border: 1px solid var(--border-strong);
      background: var(--bg);
      color: var(--text);
      font-size: 0.96rem;
      min-height: 44px;
    }
    input:focus, select:focus, button:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .row-3 { display: grid; grid-template-columns: 0.95fr 1.35fr auto; gap: 10px; align-items: end; }
    @media (max-width: 640px) {
      .row, .row-3 { grid-template-columns: 1fr; }
    }
    .room-picker { display: flex; gap: 6px; align-items: stretch; }
    .room-picker input[type="number"] { flex: 1; min-width: 72px; text-align: center; font-weight: 600; }
    .room-picker button { min-width: 40px; min-height: 44px; padding: 0 12px; font-weight: 700; }
    .pin-group { display: flex; gap: 6px; align-items: stretch; }
    .pin-group input { flex: 1; min-width: 90px; }
    .pin-group button { white-space: nowrap; min-height: 44px; }

    .actions { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; align-items: center; }
    button.play-now {
      background: var(--green);
      color: #fff;
      border: 0;
      border-radius: 6px;
      padding: 10px 16px;
      font-size: 0.92rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 42px;
    }
    button.play-now:hover { background: var(--green-hover); }
    button.play-now:disabled { opacity: 0.55; cursor: not-allowed; }
    button.primary {
      background: var(--accent);
      color: #fff;
      border: 0;
      border-radius: 6px;
      padding: 10px 16px;
      font-size: 0.92rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 42px;
    }
    button.primary:hover { background: var(--accent-hover); }
    button.primary:disabled { opacity: 0.55; cursor: not-allowed; }
    button.sec {
      background: #393939;
      color: #fff;
      border: 1px solid #4c4c4c;
      border-radius: 6px;
      padding: 9px 14px;
      font-size: 0.88rem;
      font-weight: 500;
      cursor: pointer;
      min-height: 40px;
    }
    button.sec:hover { background: #4c4c4c; }
    button.sec:disabled { opacity: 0.55; cursor: not-allowed; }
    button.sm { padding: 8px 12px; font-size: 0.84rem; min-height: 36px; }

    .info-banner {
      padding: 10px 14px;
      border-radius: 8px;
      background: rgba(25, 128, 56, 0.14);
      border: 1px solid rgba(66, 190, 101, 0.42);
      margin-bottom: 14px;
      font-size: 0.87rem;
      color: var(--text);
      line-height: 1.45;
    }
    .info-banner strong { color: var(--green-text); }
    .info-banner code {
      background: rgba(0, 0, 0, 0.32);
      padding: 1px 5px;
      border-radius: 4px;
      font-size: 0.82rem;
    }

    .room-banner {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      padding: 10px 14px;
      border-radius: 8px;
      background: rgba(15, 98, 254, 0.16);
      border: 1px solid rgba(69, 137, 255, 0.45);
      margin-bottom: 14px;
      font-size: 0.9rem;
    }
    .room-banner strong { color: #78a9ff; }
    .pin-note { font-size: 0.8rem; color: var(--warn); margin-top: 6px; }

    .search-bar {
      display: flex;
      gap: 8px;
      align-items: stretch;
    }
    .search-bar input { flex: 1; min-width: 0; }
    @media (max-width: 480px) {
      .search-bar { flex-direction: column; }
    }

    .chips {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 12px;
    }
    .chip {
      background: var(--bg);
      color: var(--muted);
      border: 1px solid var(--border-strong);
      border-radius: 999px;
      padding: 7px 14px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 36px;
    }
    .chip:hover { border-color: #78a9ff; color: #fff; }
    .chip.active {
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
    }

    .direct-bar {
      margin-top: 12px;
      padding: 12px;
      border-radius: 8px;
      background: var(--surface-alt);
      border: 1px solid var(--border-strong);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }
    .direct-bar-text { font-size: 0.86rem; color: var(--muted); word-break: break-all; flex: 1; min-width: 180px; }

    .results-grid {
      display: flex;
      flex-direction: column;
      gap: 10px;
      margin-top: 12px;
    }
    .result-card {
      display: flex;
      gap: 12px;
      padding: 12px;
      border-radius: 8px;
      background: var(--bg);
      border: 1px solid var(--border);
      align-items: center;
    }
    @media (max-width: 620px) {
      .result-card { flex-direction: column; align-items: stretch; }
    }
    .result-thumb {
      width: 112px;
      height: 68px;
      border-radius: 6px;
      background: #1f1f1f;
      border: 1px solid var(--border);
      overflow: hidden;
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--subtle);
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.04em;
    }
    @media (max-width: 620px) {
      .result-thumb { width: 100%; height: 150px; }
    }
    .result-thumb img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .result-body { flex: 1; min-width: 0; }
    .result-title {
      font-weight: 600;
      font-size: 0.96rem;
      word-break: break-word;
      margin-bottom: 4px;
    }
    .result-sub {
      font-size: 0.83rem;
      color: var(--subtle);
      word-break: break-word;
      margin-bottom: 6px;
    }
    .result-badges { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
    .result-actions {
      display: flex;
      flex-direction: column;
      gap: 6px;
      flex-shrink: 0;
      min-width: 176px;
    }
    @media (max-width: 620px) {
      .result-actions { flex-direction: row; flex-wrap: wrap; min-width: 0; }
      .result-actions button { flex: 1; }
    }

    .series-card {
      border-radius: 10px;
      background: var(--bg);
      border: 1px solid var(--border);
      overflow: hidden;
    }
    .series-head {
      display: flex;
      gap: 12px;
      padding: 12px;
      align-items: center;
      width: 100%;
      background: transparent;
      border: 0;
      color: inherit;
      text-align: left;
      font: inherit;
      cursor: pointer;
    }
    .series-head:hover { background: var(--surface-alt); }
    .series-chevron {
      font-size: 1.15rem;
      color: var(--muted);
      padding: 0 6px;
      flex-shrink: 0;
      user-select: none;
    }
    .series-body {
      padding: 0 12px 12px;
      border-top: 1px solid var(--border);
    }
    .season-tabs {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      padding: 10px 0 8px;
    }
    .season-pill {
      background: var(--surface);
      color: var(--muted);
      border: 1px solid var(--border-strong);
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 32px;
    }
    .season-pill:hover { border-color: #78a9ff; color: #fff; }
    .season-pill.active {
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
    }
    .episode-list {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-top: 8px;
    }
    .episode-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 9px 10px;
      border-radius: 6px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      flex-wrap: wrap;
    }
    .episode-info { flex: 1; min-width: 180px; }
    .episode-title {
      font-weight: 600;
      font-size: 0.89rem;
      word-break: break-word;
    }
    .episode-meta {
      font-size: 0.78rem;
      color: var(--subtle);
      margin-top: 3px;
      word-break: break-word;
    }
    .episode-actions {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      flex-shrink: 0;
    }
    @media (max-width: 620px) {
      .series-head { flex-wrap: wrap; }
      .episode-actions { width: 100%; }
      .episode-actions button { flex: 1; }
    }

    .room-queue {
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
    }
    .room-queue-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 8px;
      font-size: 0.86rem;
      color: var(--muted);
    }
    .queue-chips { display: flex; flex-direction: column; gap: 6px; }
    .queue-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      padding: 7px 10px;
      border-radius: 6px;
      background: var(--bg);
      border: 1px solid var(--border);
      font-size: 0.84rem;
    }

    .msg { margin-top: 12px; font-size: 0.9rem; min-height: 1.3em; }
    .msg.ok { color: var(--green-text); }
    .msg.err { color: var(--red-text); }
    .msg.info { color: #78a9ff; }
    .hidden { display: none; }

    .list-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .list-head h2 { margin: 0; font-size: 1.1rem; }
    .search-box { max-width: 280px; }
    .items { display: flex; flex-direction: column; gap: 8px; }
    .item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 12px 14px;
      border-radius: 8px;
      background: var(--bg);
      border: 1px solid var(--border);
      flex-wrap: wrap;
    }
    .item-main { min-width: 0; flex: 1; }
    .item-title { font-weight: 600; font-size: 0.95rem; word-break: break-word; }
    .item-meta { font-size: 0.82rem; color: var(--subtle); margin-top: 4px; word-break: break-all; }
    .item-actions { display: flex; gap: 8px; flex-wrap: wrap; }

    .pill {
      display: inline-block;
      padding: 2px 7px;
      border-radius: 4px;
      font-size: 0.72rem;
      font-weight: 700;
      margin-right: 4px;
      background: #393939;
      color: var(--text);
      letter-spacing: 0.02em;
    }
    .pill.audio { background: var(--purple); }
    .pill.live { background: var(--red); }
    .pill.slot { background: var(--teal); }
    .pill.play-now { background: var(--green); color: #fff; }
    .pill.youtube { background: #a2191f; }
    .pill.twitch { background: #9146ff; color: #fff; }
    .pill.jellyfin { background: #0043ce; }
    .pill.duration { background: #2d2d2d; color: var(--muted); }

    .out-wrap {
      margin-top: 14px;
      padding: 14px;
      border-radius: 8px;
      background: var(--bg);
      border: 1px solid var(--border);
    }
    .footer {
      margin-top: 14px;
      font-size: 0.82rem;
      color: var(--subtle);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
    }
  </style>
</head>
<body>
  <main class="wrap">
    <div class="hero">
      <div class="hero-title">
        <h1>VR-Video — Globaler Katalog</h1>
        <p class="hero-sub">Live-Suche, Smartphone-Remote f&uuml;r VRChat-R&auml;ume &amp; Community-Katalog</p>
      </div>
      <div class="hero-badges">
        <span class="badge room hidden" id="roomBadge">Room 01</span>
        <span class="badge" id="verBadge">NS8 Relay</span>
      </div>
    </div>

    <div class="tabs" role="tablist">
      <button type="button" class="tab-btn active" id="tabBtnRemote" role="tab" aria-selected="true">Live-Suche &amp; Remote</button>
      <button type="button" class="tab-btn" id="tabBtnCatalog" role="tab" aria-selected="false">Globaler Katalog</button>
      <button type="button" class="tab-btn" id="tabBtnRelay" role="tab" aria-selected="false">Direkt-Fallback-Link</button>
    </div>

    <!-- TAB 1: Live Search & Web Remote -->
    <section id="tabRemote" role="tabpanel">
      <div class="card">
        <div id="universalInfoBanner" class="info-banner">
          <strong>Universell f&uuml;r PC, Quest &amp; iOS:</strong> Spiele <strong>YouTube VOD/Live &amp; Twitch Livestreams</strong> sowie Medienserver-Inhalte mit 1 Klick direkt im VRChat-Raum ab &mdash; ganz ohne lokales <code>yt-dlp</code> auf PC oder Headset.
        </div>

        <div id="roomBoundBanner" class="room-banner hidden">
          <span>QR-Remote aktiv: verbunden mit <strong id="roomBoundLabel">Room 01</strong></span>
          <span id="roomBoundHint">Treffer landen in wenigen Sekunden direkt in deiner VRChat-Instanz.</span>
        </div>

        <div id="roomsDisabledNotice" class="msg err hidden">Web-Remote-R&auml;ume sind vom Administrator aktuell deaktiviert.</div>

        <div class="row-3">
          <div>
            <label for="roomNumberInput">Ziel-Raum in VRChat (Room 01&ndash;512)</label>
            <div class="room-picker">
              <button id="roomPrevBtn" type="button" class="sec sm" aria-label="Vorheriger Raum">&lt;</button>
              <input id="roomNumberInput" type="number" inputmode="numeric" min="1" max="512" value="1" aria-label="Raumnummer 1 bis 512" />
              <button id="roomNextBtn" type="button" class="sec sm" aria-label="N&auml;chster Raum">&gt;</button>
            </div>
          </div>
          <div>
            <label for="roomPin">Raum-PIN (optional, 4 Ziffern)</label>
            <div class="pin-group">
              <input id="roomPin" type="password" inputmode="numeric" maxlength="4" pattern="[0-9]{0,4}" placeholder="z. B. 1234" autocomplete="off" />
              <button id="setPinBtn" type="button" class="sec sm" title="4 Ziffern zum Sperren eingeben, leer lassen zum Entfernen">PIN setzen / entfernen</button>
            </div>
          </div>
          <div>
            <button id="refreshRoomBtn" type="button" class="sec" style="width:100%">Raum aktualisieren</button>
          </div>
        </div>
        <div id="pinRequiredNote" class="pin-note hidden">Dieser Raum erfordert eine 4-stellige PIN aus dem In-World-Panel.</div>
        <div id="pinActionMsg" class="msg hidden"></div>

        <div class="room-queue">
          <div class="room-queue-head">
            <span id="roomStatusText">Raum-Status wird gepr&uuml;ft&hellip;</span>
            <span id="roomRevText"></span>
          </div>
          <div id="roomQueueItems" class="queue-chips"></div>
        </div>
      </div>

      <div class="card">
        <h2>Live-Suche (Medienserver, YouTube &amp; Twitch)</h2>
        <p class="sub">Durchsuche verbundene Jellyfin-/Katalog-Bibliotheken, YouTube und Twitch-Livestreams (Kanalname oder twitch.tv/kanal) direkt vom Smartphone oder PC und spiele Treffer mit einem Klick sofort im gew&auml;hlten VRChat-Raum ab oder f&uuml;ge sie zur Warteschlange hinzu.</p>

        <div id="searchDisabledNotice" class="msg err hidden">Die &ouml;ffentliche Live-Suche ist vom Administrator aktuell deaktiviert.</div>

        <form id="liveSearchForm">
          <div class="search-bar">
            <input id="liveQuery" type="search" maxlength="200" placeholder="Titel, Serie, YouTube, Twitch-Kanal oder URL (youtube.com / twitch.tv/...) einf&uuml;gen&hellip;" autocomplete="off" />
            <button id="liveSearchBtn" type="submit" class="primary">Suchen</button>
          </div>
          <div class="chips" role="group" aria-label="Suchfilter" id="filterChips">
            <button type="button" class="chip active" data-filter="all" aria-pressed="true">Alle</button>
            <button type="button" class="chip" data-filter="movies" aria-pressed="false">Filme</button>
            <button type="button" class="chip" data-filter="series" aria-pressed="false">Serien</button>
            <button type="button" class="chip" data-filter="music" aria-pressed="false">Musik</button>
            <button type="button" class="chip" data-filter="youtube" aria-pressed="false">YouTube</button>
            <button type="button" class="chip" data-filter="twitch" aria-pressed="false">Twitch</button>
          </div>
        </form>

        <div id="directUrlBar" class="direct-bar hidden">
          <div class="direct-bar-text"><span id="directTwitchBadge" class="pill twitch hidden">TWITCH LIVE</span>Direkte URL erkannt: <strong id="directUrlPreview"></strong></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="directPlayNowBtn" type="button" class="play-now sm">Sofort in Room 01 abspielen</button>
            <button id="directSendRoomBtn" type="button" class="primary sm">+ Warteschlange</button>
            <button id="directAddCatalogBtn" type="button" class="sec sm">Zum Katalog</button>
          </div>
        </div>

        <div id="remoteMsg" class="msg"></div>
        <div id="searchResults" class="results-grid"></div>
      </div>
    </section>

    <!-- TAB 2: Community Catalog Submission & Live Browser -->
    <section id="tabCatalog" class="hidden" role="tabpanel">
      <div class="card">
        <p class="sub">F&uuml;ge hier YouTube-Videos &amp; -Livestreams, Twitch-Livestreams (twitch.tv/kanal), Audio- (MP3/OGG/WAV/FLAC mit automatischem Visualizer) oder Video-URLs hinzu. Eingereichte Links landen sofort im globalen Katalog und sind in allen VRChat-Welten mit dem VR-Video-Player (PC, Quest &amp; iOS) unter <strong>Playlists &rarr; <span id="plTitleSpan">Community (Global)</span></strong> abspielbar.</p>

        <div id="disabledNotice" class="msg err hidden">Das &ouml;ffentliche Einreichen ist vom Administrator aktuell deaktiviert.</div>

        <form id="submitForm">
          <label for="subUrl">Medien-URL (YouTube, Twitch-Livestream, MP3, MP4 &hellip;) *</label>
          <input id="subUrl" type="text" inputmode="url" required placeholder="https://www.youtube.com/watch?v=... oder twitch.tv/kanal oder https://.../song.mp3" autocomplete="off" />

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

    <!-- TAB 3: Direct Ad-hoc Fallback Helper -->
    <section id="tabRelay" class="hidden" role="tabpanel">
      <div class="card">
        <p class="sub">F&uuml;r einmalige Links ohne Eintrag im globalen Katalog: wandle hier eine YouTube-, Twitch-Livestream- oder Medien-URL in einen direkten VRChat-Fallback-Link um und f&uuml;ge ihn direkt in das URL-Feld im Player ein.</p>

        <label for="srcUrl">Medien-URL (YouTube, Twitch-Livestream, Direkt-Link)</label>
        <input id="srcUrl" type="text" inputmode="url" placeholder="https://www.youtube.com/watch?v=... oder twitch.tv/kanal" autocomplete="off" />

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
      var tabBtnRemote = document.getElementById("tabBtnRemote");
      var tabBtnCatalog = document.getElementById("tabBtnCatalog");
      var tabBtnRelay = document.getElementById("tabBtnRelay");
      var tabRemote = document.getElementById("tabRemote");
      var tabCatalog = document.getElementById("tabCatalog");
      var tabRelay = document.getElementById("tabRelay");

      function setTab(which) {
        var isRem = which === "remote";
        var isCat = which === "catalog";
        var isRel = which === "relay";
        tabBtnRemote.classList.toggle("active", isRem);
        tabBtnCatalog.classList.toggle("active", isCat);
        tabBtnRelay.classList.toggle("active", isRel);
        tabBtnRemote.setAttribute("aria-selected", isRem ? "true" : "false");
        tabBtnCatalog.setAttribute("aria-selected", isCat ? "true" : "false");
        tabBtnRelay.setAttribute("aria-selected", isRel ? "true" : "false");
        tabRemote.classList.toggle("hidden", !isRem);
        tabCatalog.classList.toggle("hidden", !isCat);
        tabRelay.classList.toggle("hidden", !isRel);
      }
      tabBtnRemote.addEventListener("click", function () { setTab("remote"); });
      tabBtnCatalog.addEventListener("click", function () { setTab("catalog"); });
      tabBtnRelay.addEventListener("click", function () { setTab("relay"); });

      // ---- Shared Helpers (strictly DOM-safe, textContent only) ----
      var MAX_ROOMS = 512;

      function pad2(n) {
        return n < 10 ? "0" + String(n) : String(n);
      }

      function formatRoomLabel(roomId) {
        var n = Math.max(0, Math.min(MAX_ROOMS - 1, Number(roomId) || 0));
        return "Room " + pad2(n + 1);
      }

      function clearNode(node) {
        while (node.firstChild) {
          node.removeChild(node.firstChild);
        }
      }

      function formatDuration(seconds) {
        var s = Math.floor(Number(seconds) || 0);
        if (s <= 0) return "";
        var hrs = Math.floor(s / 3600);
        var mins = Math.floor((s % 3600) / 60);
        var secs = s % 60;
        if (hrs > 0) {
          return String(hrs) + ":" + pad2(mins) + ":" + pad2(secs);
        }
        return String(mins) + ":" + pad2(secs);
      }

      function isSafeImageUrl(url) {
        if (!url || typeof url !== "string") return false;
        var trimmed = url.trim();
        if (trimmed.indexOf("/") === 0 && trimmed.indexOf("//") !== 0) return true;
        return /^https?:\/\//i.test(trimmed);
      }

      function normalizeMediaType(rawType) {
        var t = String(rawType || "").toLowerCase().trim();
        if (t === "audio" || t === "music") return "audio";
        if (t === "live" || t === "livestream") return "live";
        if (t === "video" || t === "movie" || t === "episode") return "video";
        return "auto";
      }

      function normalizeMediaUrl(raw) {
        var val = String(raw || "").trim();
        if (!val) return "";
        if (/^https?:\/\/\S+$/i.test(val)) return val;
        if (/^(?:(?:www\.|m\.)?twitch\.tv|(?:www\.|m\.)?youtube\.com|youtu\.be)\/\S+$/i.test(val)) {
          return "https://" + val;
        }
        return "";
      }

      function isTwitchLiveUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm) return false;
        var m = /^https?:\/\/(?:www\.|m\.)?twitch\.tv\/([^/?#]+)(?:\/([^/?#]*))?/i.exec(norm);
        if (!m) return false;
        var seg1 = String(m[1] || "").toLowerCase();
        var seg2 = String(m[2] || "").toLowerCase();
        if (!seg1) return false;
        if (
          seg1 === "videos" ||
          seg1 === "clip" ||
          seg1 === "clips" ||
          seg1 === "collections" ||
          seg1 === "directory" ||
          seg1 === "search" ||
          seg1 === "settings" ||
          seg1 === "downloads"
        ) {
          return false;
        }
        if (seg2 === "clip" || seg2 === "clips" || seg2 === "video" || seg2 === "videos") {
          return false;
        }
        return true;
      }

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

      function readJsonSafe(response) {
        return response.text().then(function (txt) {
          var body = {};
          if (txt) {
            try {
              body = JSON.parse(txt);
            } catch (_e) {
              body = {};
            }
          }
          return { status: response.status, body: body };
        });
      }

      function extractErrorMsg(body, fallback) {
        if (body && body.error && body.error.message) return String(body.error.message);
        if (body && typeof body.detail === "string") return body.detail;
        return fallback;
      }

      // ---- Tab 1: Live Search & Web Remote ----
      var roomPrevBtn = document.getElementById("roomPrevBtn");
      var roomNumberInput = document.getElementById("roomNumberInput");
      var roomNextBtn = document.getElementById("roomNextBtn");
      var roomPin = document.getElementById("roomPin");
      var setPinBtn = document.getElementById("setPinBtn");
      var pinActionMsg = document.getElementById("pinActionMsg");
      var roomBadge = document.getElementById("roomBadge");
      var roomBoundBanner = document.getElementById("roomBoundBanner");
      var roomBoundLabel = document.getElementById("roomBoundLabel");
      var pinRequiredNote = document.getElementById("pinRequiredNote");
      var roomsDisabledNotice = document.getElementById("roomsDisabledNotice");
      var searchDisabledNotice = document.getElementById("searchDisabledNotice");
      var roomStatusText = document.getElementById("roomStatusText");
      var roomRevText = document.getElementById("roomRevText");
      var roomQueueItems = document.getElementById("roomQueueItems");
      var refreshRoomBtn = document.getElementById("refreshRoomBtn");
      var liveSearchForm = document.getElementById("liveSearchForm");
      var liveQuery = document.getElementById("liveQuery");
      var liveSearchBtn = document.getElementById("liveSearchBtn");
      var filterChips = document.getElementById("filterChips");
      var directUrlBar = document.getElementById("directUrlBar");
      var directTwitchBadge = document.getElementById("directTwitchBadge");
      var directUrlPreview = document.getElementById("directUrlPreview");
      var directPlayNowBtn = document.getElementById("directPlayNowBtn");
      var directSendRoomBtn = document.getElementById("directSendRoomBtn");
      var directAddCatalogBtn = document.getElementById("directAddCatalogBtn");
      var remoteMsg = document.getElementById("remoteMsg");
      var searchResults = document.getElementById("searchResults");

      var activeFilter = "all";
      var searchDebounceTimer = null;
      var lastSearchSeq = 0;
      var roomsEnabled = true;
      var searchEnabled = true;
      var communityPasscodeRequired = false;
      var activeRoomPin = "";
      var roomPinProtected = false;

      if (!roomNumberInput.value) {
        roomNumberInput.value = "1";
      }

      function getSelectedRoom() {
        var parsed = parseInt(roomNumberInput.value, 10);
        if (isNaN(parsed) || parsed < 1) return 0;
        if (parsed > MAX_ROOMS) return MAX_ROOMS - 1;
        return parsed - 1;
      }

      function getCleanPin() {
        return String(roomPin.value || "").replace(/\D+/g, "").slice(0, 4);
      }

      roomPin.addEventListener("input", function () {
        var cleaned = getCleanPin();
        if (roomPin.value !== cleaned) roomPin.value = cleaned;
      });

      function parseRoomNumberParam(rawVal) {
        if (rawVal === null || rawVal === undefined) return null;
        var s = String(rawVal).trim();
        if (!/^\d{1,3}$/.test(s)) return null;
        var n = parseInt(s, 10);
        if (n === MAX_ROOMS) return MAX_ROOMS - 1;
        if (n >= 0 && n <= MAX_ROOMS - 1) return n;
        return null;
      }

      function parseOneBasedRoomParam(rawVal) {
        if (rawVal === null || rawVal === undefined) return null;
        var s = String(rawVal).trim();
        if (!/^\d{1,3}$/.test(s)) return null;
        var n = parseInt(s, 10);
        if (n === 0) return 0;
        if (n >= 1 && n <= MAX_ROOMS) return n - 1;
        return null;
      }

      function parsePrefillHttpUrl(rawVal) {
        var val = String(rawVal || "").trim();
        if (!val || val.length > 2048 || !/^https?:\/\/\S+$/i.test(val)) return "";
        try {
          var parsed = new URL(val);
          if ((parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.hostname) {
            return val;
          }
        } catch (_e) {
          return "";
        }
        return "";
      }

      function updateRoomLabels() {
        var rLabel = formatRoomLabel(getSelectedRoom());
        roomBoundLabel.textContent = rLabel;
        roomBadge.textContent = rLabel;
        if (!directPlayNowBtn.disabled) {
          directPlayNowBtn.textContent = "Sofort in " + rLabel + " abspielen";
        }
        directPlayNowBtn.title = "Sofort in " + rLabel + " abspielen";
        if (!directSendRoomBtn.disabled) {
          directSendRoomBtn.textContent = "+ Warteschlange";
        }
        directSendRoomBtn.title = "Zur Warteschlange in " + rLabel + " hinzuf\u00fcgen";
      }

      function initRouteBinding() {
        var boundRoom = null;
        var pathname = window.location.pathname || "";
        var shortMatch = /^\/r\/(\d{1,3})\/?$/i.exec(pathname);
        var remoteMatch = /^\/remote\/(\d{1,3})\/?$/i.exec(pathname);
        if (shortMatch) {
          boundRoom = parseOneBasedRoomParam(shortMatch[1]);
        } else if (remoteMatch) {
          boundRoom = parseRoomNumberParam(remoteMatch[1]);
        }
        var params = new URLSearchParams(window.location.search || "");
        if (boundRoom === null && params.has("room")) {
          boundRoom = parseRoomNumberParam(params.get("room"));
        }
        if (params.has("pin")) {
          var initPin = String(params.get("pin") || "").replace(/\D+/g, "").slice(0, 4);
          roomPin.value = initPin;
          if (initPin.length === 4) {
            activeRoomPin = initPin;
          }
        }

        if (boundRoom !== null) {
          roomNumberInput.value = String(boundRoom + 1);
          roomBoundBanner.classList.remove("hidden");
          roomBadge.classList.remove("hidden");
          setTab("remote");
        } else {
          if (!roomNumberInput.value) {
            roomNumberInput.value = "1";
          }
          var tabParam = String(params.get("tab") || "").toLowerCase();
          if (tabParam === "catalog") {
            setTab("catalog");
          } else if (tabParam === "relay") {
            setTab("relay");
          } else {
            setTab("remote");
          }
        }
        updateRoomLabels();

        if (params.has("url")) {
          var prefillUrl = parsePrefillHttpUrl(params.get("url"));
          if (prefillUrl) {
            liveQuery.value = prefillUrl;
            updateDirectUrlBar();
            if (boundRoom === null && !params.has("tab")) {
              setTab("remote");
            }
          }
        }
      }

      function renderRoomQueue(data) {
        clearNode(roomQueueItems);
        var rLabel = formatRoomLabel(getSelectedRoom());
        var items = Array.isArray(data && data.items) ? data.items : [];
        var rev = typeof (data && data.revision) === "number" ? data.revision : 0;
        var pinReq = Boolean(data && (data.pinProtected || data.pinRequired));
        roomPinProtected = pinReq;
        if (!pinReq) {
          activeRoomPin = "";
        }
        pinRequiredNote.classList.toggle("hidden", !pinReq);

        roomStatusText.textContent = rLabel + " \u00b7 " + items.length + " Eintr\u00e4ge in Warteschlange";
        roomRevText.textContent = "Rev #" + rev;

        if (!items.length) {
          var empty = document.createElement("div");
          empty.className = "item-meta";
          empty.textContent = "Noch keine Eintr\u00e4ge in diesem Raum — suche unten nach Medien und klicke auf \u201eSofort abspielen\u201c oder \u201e+ Warteschlange\u201c.";
          roomQueueItems.appendChild(empty);
          return;
        }

        var shown = items.slice(-4).reverse();
        shown.forEach(function (it) {
          var row = document.createElement("div");
          row.className = "queue-item";

          var left = document.createElement("span");
          if (typeof it.slot === "number") {
            var sp = document.createElement("span");
            sp.className = "pill slot";
            sp.textContent = "#" + it.slot;
            left.appendChild(sp);
          }
          if (it.playNow) {
            var pn = document.createElement("span");
            pn.className = "pill play-now";
            pn.textContent = "SOFORT";
            left.appendChild(pn);
          }
          var tp = document.createElement("span");
          var mt = String(it.mediaType || "video").toLowerCase();
          tp.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
          tp.textContent = mt.toUpperCase();
          left.appendChild(tp);
          left.appendChild(document.createTextNode(it.title || it.url || "Medium"));
          row.appendChild(left);

          roomQueueItems.appendChild(row);
        });
      }

      function loadRoomState() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        roomStatusText.textContent = "Lade " + rLabel + "\u2026";
        fetch("/api/v1/rooms/" + roomId + "/state.json?peek=1")
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status === 403) {
              roomsEnabled = false;
              roomsDisabledNotice.classList.remove("hidden");
              roomStatusText.textContent = rLabel + " deaktiviert.";
              clearNode(roomQueueItems);
              return;
            }
            if (res.status >= 200 && res.status < 300) {
              roomsEnabled = true;
              roomsDisabledNotice.classList.add("hidden");
              renderRoomQueue(res.body);
            } else {
              roomStatusText.textContent = rLabel + " bereit.";
              clearNode(roomQueueItems);
            }
          })
          .catch(function () {
            roomStatusText.textContent = rLabel + " Status derzeit nicht verf\u00fcgbar.";
          });
      }

      function syncCardRoomTitles() {
        var rLabel = formatRoomLabel(getSelectedRoom());
        var playBtns = searchResults.querySelectorAll("button[data-role='play-now-room']");
        for (var p = 0; p < playBtns.length; p++) {
          if (!playBtns[p].disabled) {
            playBtns[p].textContent = "Sofort abspielen";
          }
          playBtns[p].title = "Sofort in " + rLabel + " abspielen";
        }
        var sendBtns = searchResults.querySelectorAll("button[data-role='send-room']");
        for (var i = 0; i < sendBtns.length; i++) {
          if (!sendBtns[i].disabled) {
            sendBtns[i].textContent = "+ Warteschlange";
          }
          sendBtns[i].title = "Zur Warteschlange in " + rLabel + " hinzuf\u00fcgen";
        }
      }

      function applyRoomSelection(nextRoomId) {
        var clamped = Math.max(0, Math.min(MAX_ROOMS - 1, Number(nextRoomId) || 0));
        roomNumberInput.value = String(clamped + 1);
        activeRoomPin = "";
        pinActionMsg.className = "msg hidden";
        pinActionMsg.textContent = "";
        updateRoomLabels();
        roomBadge.classList.remove("hidden");
        loadRoomState();
        syncCardRoomTitles();
        renderItems();
      }

      roomPrevBtn.addEventListener("click", function () {
        applyRoomSelection((getSelectedRoom() - 1 + MAX_ROOMS) % MAX_ROOMS);
      });

      roomNextBtn.addEventListener("click", function () {
        applyRoomSelection((getSelectedRoom() + 1) % MAX_ROOMS);
      });

      roomNumberInput.addEventListener("input", function () {
        var parsed = parseInt(roomNumberInput.value, 10);
        if (!isNaN(parsed) && parsed >= 1 && parsed <= MAX_ROOMS) {
          updateRoomLabels();
        }
      });

      roomNumberInput.addEventListener("change", function () {
        applyRoomSelection(getSelectedRoom());
      });

      function submitRoomPin() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = "Web-Remote-R\u00e4ume sind auf diesem Server deaktiviert.";
          return;
        }
        var desiredPin = getCleanPin();
        if (desiredPin && desiredPin.length !== 4) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = "Raum-PIN muss genau 4 Ziffern haben (oder leer lassen zum Entfernen).";
          return;
        }
        var prevBtnText = setPinBtn.textContent;
        setPinBtn.disabled = true;
        setPinBtn.textContent = "Speichere\u2026";
        pinActionMsg.className = "msg info";
        pinActionMsg.textContent = desiredPin
          ? ("Setze PIN f\u00fcr " + rLabel + "\u2026")
          : ("Entferne PIN f\u00fcr " + rLabel + "\u2026");

        fetch("/api/v1/rooms/" + roomId + "/pin", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            pin: desiredPin,
            currentPin: activeRoomPin
          })
        })
          .then(readJsonSafe)
          .then(function (res) {
            setPinBtn.disabled = false;
            setPinBtn.textContent = prevBtnText;
            if (res.status >= 200 && res.status < 300) {
              var isActive = Boolean(res.body && res.body.pinProtected);
              roomPinProtected = isActive;
              activeRoomPin = isActive ? desiredPin : "";
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = isActive
                ? "Raum-PIN aktiv \u2713"
                : "Raum-PIN entfernt";
              pinRequiredNote.classList.toggle("hidden", !isActive);
              loadRoomState();
            } else {
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                "PIN konnte f\u00fcr " + rLabel + " nicht gespeichert werden (HTTP " + res.status + ")."
              );
            }
          })
          .catch(function () {
            setPinBtn.disabled = false;
            setPinBtn.textContent = prevBtnText;
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = "Netzwerkfehler beim Speichern der Raum-PIN.";
          });
      }

      setPinBtn.addEventListener("click", submitRoomPin);
      refreshRoomBtn.addEventListener("click", loadRoomState);

      function filterParams(filterName) {
        if (filterName === "movies") return { source: "all", mediaType: "movie" };
        if (filterName === "series") return { source: "all", mediaType: "episode" };
        if (filterName === "music") return { source: "all", mediaType: "audio" };
        if (filterName === "youtube") return { source: "youtube", mediaType: "all" };
        if (filterName === "twitch") return { source: "twitch", mediaType: "all" };
        return { source: "all", mediaType: "all" };
      }

      function sendToRoom(entry, triggerBtn, feedbackEl, playNow) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        var outEl = feedbackEl || remoteMsg;
        var immediate = Boolean(playNow);
        if (!roomsEnabled) {
          outEl.className = "msg err";
          outEl.textContent = "Web-Remote-R\u00e4ume sind auf diesem Server deaktiviert.";
          return;
        }
        var targetUrl = String(entry.url || "").trim();
        if (!targetUrl) {
          outEl.className = "msg err";
          outEl.textContent = "Dieser Treffer enth\u00e4lt keine abspielbare URL.";
          return;
        }

        var prevText = triggerBtn ? triggerBtn.textContent : "";
        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = immediate ? "Starte\u2026" : "Sende\u2026";
        }
        outEl.className = "msg info";
        outEl.textContent = immediate
          ? ("Starte sofort in " + rLabel + "\u2026")
          : ("F\u00fcge zur Warteschlange in " + rLabel + " hinzu\u2026");

        var rawThumb = String(entry.thumbnailUrl || "").trim();
        var safeRemoteThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";

        var payload = {
          url: targetUrl,
          title: String(entry.title || "").slice(0, 160),
          artist: String(entry.artist || "").slice(0, 120),
          mediaType: normalizeMediaType(entry.mediaType),
          pin: getCleanPin(),
          duration: Number(entry.duration || 0) || 0,
          thumbnailUrl: safeRemoteThumb,
          submittedBy: (document.getElementById("subBy").value || "").trim(),
          sourceId: String(entry.sourceId || "").slice(0, 64),
          jellyfinItemId: String(entry.jellyfinItemId || "").slice(0, 128),
          playNow: immediate
        };

        function restoreTriggerBtn() {
          if (!triggerBtn) return;
          triggerBtn.disabled = false;
          if (triggerBtn === directPlayNowBtn) {
            triggerBtn.textContent = "Sofort in " + formatRoomLabel(getSelectedRoom()) + " abspielen";
          } else {
            triggerBtn.textContent = prevText || (immediate ? "Sofort abspielen" : "+ Warteschlange");
          }
        }

        fetch("/api/v1/rooms/" + roomId + "/enqueue", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300) {
              if (roomPinProtected && payload.pin && payload.pin.length === 4) {
                activeRoomPin = payload.pin;
              }
              outEl.className = "msg ok";
              var slotInfo = (res.body && typeof res.body.slot === "number")
                ? (" (Slot #" + res.body.slot + ")")
                : "";
              outEl.textContent = immediate
                ? ("Startet sofort in " + rLabel + slotInfo + "...")
                : ("Zur Warteschlange in " + rLabel + " hinzugef\u00fcgt" + slotInfo + "...");
              if (triggerBtn) {
                triggerBtn.textContent = immediate ? "Startet \u2713" : "In Warteschlange \u2713";
                setTimeout(restoreTriggerBtn, 1600);
              }
              loadRoomState();
            } else {
              restoreTriggerBtn();
              outEl.className = "msg err";
              outEl.textContent = extractErrorMsg(res.body, "Konnte nicht an " + rLabel + " senden (HTTP " + res.status + ").");
            }
          })
          .catch(function () {
            restoreTriggerBtn();
            outEl.className = "msg err";
            outEl.textContent = "Netzwerkfehler beim Senden an " + rLabel + ".";
          });
      }

      function addSearchEntryToCatalog(entry, triggerBtn) {
        var targetUrl = String(entry.url || "").trim();
        if (!targetUrl) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = "Keine g\u00fcltige URL f\u00fcr den Katalog vorhanden.";
          return;
        }
        var passcodeEl = document.getElementById("subPasscode");
        if (communityPasscodeRequired && !(passcodeEl.value || "").trim()) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = "Bitte zuerst den Community-Passcode im Tab \u201eGlobaler Katalog\u201c eingeben.";
          return;
        }

        var prevText = triggerBtn ? triggerBtn.textContent : "";
        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = "Speichere\u2026";
        }
        remoteMsg.className = "msg info";
        remoteMsg.textContent = "F\u00fcge zum globalen Katalog hinzu\u2026";

        var payload = {
          url: targetUrl,
          title: String(entry.title || "").slice(0, 120),
          artist: String(entry.artist || "").slice(0, 80),
          mediaType: normalizeMediaType(entry.mediaType),
          submittedBy: (document.getElementById("subBy").value || "").trim(),
          passcode: passcodeEl.value || ""
        };

        fetch("/api/v1/community/submit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300) {
              var slotTxt = (res.body && typeof res.body.slot === "number" && res.body.slot >= 0)
                ? (" (Slot #" + res.body.slot + ")")
                : "";
              remoteMsg.className = "msg ok";
              remoteMsg.textContent = "Zum globalen Katalog hinzugef\u00fcgt" + slotTxt + ".";
              if (triggerBtn) {
                triggerBtn.textContent = "Im Katalog \u2713";
                setTimeout(function () {
                  triggerBtn.disabled = false;
                  triggerBtn.textContent = prevText;
                }, 1600);
              }
              loadCommunity();
              loadHealth();
            } else {
              if (triggerBtn) {
                triggerBtn.disabled = false;
                triggerBtn.textContent = prevText;
              }
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, "Konnte nicht zum Katalog hinzuf\u00fcgen.");
            }
          })
          .catch(function () {
            if (triggerBtn) {
              triggerBtn.disabled = false;
              triggerBtn.textContent = prevText;
            }
            remoteMsg.className = "msg err";
            remoteMsg.textContent = "Netzwerkfehler beim Speichern im Katalog.";
          });
      }

      function parseSeriesEpisodeFromTitle(title) {
        var s = String(title || "").trim();
        var m = /^(.*?)\s+S(\d{1,2})E(\d{1,3})\b/i.exec(s);
        if (!m) return { seriesName: "", seasonNumber: 0, episodeNumber: 0 };
        var name = String(m[1] || "").trim().replace(/[-\u2013\u2014]+$/, "").trim();
        if (!name) return { seriesName: "", seasonNumber: 0, episodeNumber: 0 };
        return {
          seriesName: name,
          seasonNumber: parseInt(m[2], 10) || 0,
          episodeNumber: parseInt(m[3], 10) || 0
        };
      }

      function formatEpisodeCode(seasonNum, epNum) {
        var sn = Math.max(0, Number(seasonNum) || 0);
        var en = Math.max(0, Number(epNum) || 0);
        if (sn > 0 && en > 0) return "S" + pad2(sn) + "E" + pad2(en);
        if (en > 0) return "E" + pad2(en);
        return "";
      }

      function formatSeasonLabel(seasonNum) {
        var sn = Math.max(0, Number(seasonNum) || 0);
        return sn > 0 ? ("Staffel " + String(sn)) : "Specials";
      }

      function formatSeriesCountSummary(seasonCount, episodeCount) {
        var sc = Math.max(1, Number(seasonCount) || 1);
        var ec = Math.max(0, Number(episodeCount) || 0);
        var sLbl = sc === 1 ? "1 Staffel" : (String(sc) + " Staffeln");
        var eLbl = ec === 1 ? "1 Episode" : (String(ec) + " Episoden");
        return sLbl + " \u00b7 " + eLbl;
      }

      function stripEpisodeTitlePrefix(fullTitle, seriesName) {
        var t = String(fullTitle || "").trim();
        if (!t) return "Episode";
        var m = /\bS\d{1,2}E\d{1,3}\b\s*[-\u2013\u2014:]?\s*(.*)$/i.exec(t);
        if (m && m[1] && m[1].trim()) {
          return m[1].trim();
        }
        var sn = String(seriesName || "").trim();
        if (sn && t.toLowerCase().indexOf(sn.toLowerCase()) === 0) {
          var rest = t.slice(sn.length).replace(/^[\s\-\u2013\u2014:]+/, "").trim();
          if (rest) return rest;
        }
        return t;
      }

      function sortEpisodesAsc(a, b) {
        var sa = Number(a.seasonNumber || 0) || 0;
        var sb = Number(b.seasonNumber || 0) || 0;
        if (sa !== sb) return sa - sb;
        var ea = Number(a.episodeNumber || 0) || 0;
        var eb = Number(b.episodeNumber || 0) || 0;
        if (ea !== eb) return ea - eb;
        var ta = String(a.title || "").toLowerCase();
        var tb = String(b.title || "").toLowerCase();
        if (ta < tb) return -1;
        if (ta > tb) return 1;
        return (Number(a.slot || 0) || 0) - (Number(b.slot || 0) || 0);
      }

      function buildEpisodeRowElement(ep, seriesName) {
        var rLabel = formatRoomLabel(getSelectedRoom());
        var row = document.createElement("div");
        row.className = "episode-row";

        var info = document.createElement("div");
        info.className = "episode-info";

        var titleLine = document.createElement("div");
        titleLine.className = "episode-title";

        var code = formatEpisodeCode(ep.seasonNumber, ep.episodeNumber);
        if (code) {
          var codePill = document.createElement("span");
          codePill.className = "pill slot";
          codePill.textContent = code;
          titleLine.appendChild(codePill);
        }

        var fullTitle = String(ep.title || ep.url || "Episode");
        var displayTitle = code ? stripEpisodeTitlePrefix(fullTitle, seriesName) : fullTitle;
        titleLine.title = fullTitle;
        titleLine.appendChild(document.createTextNode(displayTitle));
        info.appendChild(titleLine);

        var metaParts = [];
        var durStr = formatDuration(ep.duration);
        if (durStr) metaParts.push(durStr);
        if (ep.subtitle) metaParts.push(String(ep.subtitle));
        if (metaParts.length) {
          var metaEl = document.createElement("div");
          metaEl.className = "episode-meta";
          metaEl.textContent = metaParts.join(" \u00b7 ");
          info.appendChild(metaEl);
        }
        row.appendChild(info);

        var actions = document.createElement("div");
        actions.className = "episode-actions";

        var epEntry = {
          url: ep.url || ep.sourceUrl || "",
          title: fullTitle,
          artist: seriesName || ep.artist || "",
          mediaType: String(ep.mediaType || "video").toLowerCase(),
          duration: Number(ep.duration || 0) || 0,
          thumbnailUrl: ep.thumbnailUrl || "",
          sourceId: ep.sourceId || ep.listId || "",
          jellyfinItemId: ep.jellyfinItemId || ""
        };

        var playBtn = document.createElement("button");
        playBtn.type = "button";
        playBtn.className = "play-now sm";
        playBtn.setAttribute("data-role", "play-now-room");
        playBtn.textContent = "Sofort abspielen";
        playBtn.title = "Sofort in " + rLabel + " abspielen";
        playBtn.addEventListener("click", function () {
          sendToRoom(epEntry, playBtn, remoteMsg, true);
        });
        actions.appendChild(playBtn);

        var queueBtn = document.createElement("button");
        queueBtn.type = "button";
        queueBtn.className = "primary sm";
        queueBtn.setAttribute("data-role", "send-room");
        queueBtn.textContent = "+ Warteschlange";
        queueBtn.title = "Zur Warteschlange in " + rLabel + " hinzuf\u00fcgen";
        queueBtn.addEventListener("click", function () {
          sendToRoom(epEntry, queueBtn, remoteMsg, false);
        });
        actions.appendChild(queueBtn);

        row.appendChild(actions);
        return row;
      }

      function buildSeriesCardElement(seriesObj, autoExpand) {
        var seriesName = String(seriesObj.name || "Serie");
        var rawSeasons = Array.isArray(seriesObj.seasons) ? seriesObj.seasons.slice() : [];
        rawSeasons.sort(function (a, b) {
          return (Number(a.seasonNumber || 0) || 0) - (Number(b.seasonNumber || 0) || 0);
        });

        var normalizedSeasons = [];
        var allEpisodes = [];
        var coverThumb = String(seriesObj.thumbnailUrl || "");

        for (var si = 0; si < rawSeasons.length; si++) {
          var sObj = rawSeasons[si];
          var sNum = Math.max(0, Number(sObj.seasonNumber || 0) || 0);
          var sEps = Array.isArray(sObj.episodes) ? sObj.episodes.slice() : [];
          sEps.sort(sortEpisodesAsc);
          if (!sEps.length) continue;
          for (var ei = 0; ei < sEps.length; ei++) {
            if (!coverThumb && sEps[ei].thumbnailUrl && isSafeImageUrl(sEps[ei].thumbnailUrl)) {
              coverThumb = String(sEps[ei].thumbnailUrl);
            }
            allEpisodes.push(sEps[ei]);
          }
          normalizedSeasons.push({ seasonNumber: sNum, episodes: sEps });
        }

        var seasonCount = Math.max(1, normalizedSeasons.length);
        var episodeCount = allEpisodes.length;

        var card = document.createElement("article");
        card.className = "series-card";
        card.setAttribute("data-series-name", seriesName);

        var headBtn = document.createElement("button");
        headBtn.type = "button";
        headBtn.className = "series-head";
        headBtn.setAttribute("aria-expanded", autoExpand ? "true" : "false");

        var thumbBox = document.createElement("div");
        thumbBox.className = "result-thumb";
        if (isSafeImageUrl(coverThumb)) {
          var img = document.createElement("img");
          img.src = coverThumb;
          img.alt = "";
          img.loading = "lazy";
          img.referrerPolicy = "no-referrer";
          img.addEventListener("error", function () {
            clearNode(thumbBox);
            thumbBox.textContent = "SERIE";
          });
          thumbBox.appendChild(img);
        } else {
          thumbBox.textContent = "SERIE";
        }
        headBtn.appendChild(thumbBox);

        var headBody = document.createElement("div");
        headBody.className = "result-body";

        var titleEl = document.createElement("div");
        titleEl.className = "result-title";
        titleEl.textContent = seriesName;
        headBody.appendChild(titleEl);

        var subEl = document.createElement("div");
        subEl.className = "result-sub";
        subEl.textContent = formatSeriesCountSummary(seasonCount, episodeCount);
        headBody.appendChild(subEl);

        var badges = document.createElement("div");
        badges.className = "result-badges";
        var sPill = document.createElement("span");
        sPill.className = "pill jellyfin";
        sPill.textContent = "SERIE";
        badges.appendChild(sPill);
        headBody.appendChild(badges);

        headBtn.appendChild(headBody);

        var chevron = document.createElement("span");
        chevron.className = "series-chevron";
        chevron.setAttribute("aria-hidden", "true");
        chevron.textContent = autoExpand ? "\u25be" : "\u25b8";
        headBtn.appendChild(chevron);

        card.appendChild(headBtn);

        var bodyWrap = document.createElement("div");
        bodyWrap.className = "series-body";
        if (!autoExpand) {
          bodyWrap.classList.add("hidden");
        }

        var epListEl = document.createElement("div");
        epListEl.className = "episode-list";

        var selectedSeason = "all";

        function renderEpisodesForSeason() {
          clearNode(epListEl);
          var listToShow = allEpisodes;
          if (selectedSeason !== "all") {
            listToShow = [];
            for (var k = 0; k < normalizedSeasons.length; k++) {
              if (normalizedSeasons[k].seasonNumber === selectedSeason) {
                listToShow = normalizedSeasons[k].episodes;
                break;
              }
            }
          }
          for (var j = 0; j < listToShow.length; j++) {
            epListEl.appendChild(buildEpisodeRowElement(listToShow[j], seriesName));
          }
        }

        if (normalizedSeasons.length > 1) {
          var seasonTabs = document.createElement("div");
          seasonTabs.className = "season-tabs";
          seasonTabs.setAttribute("role", "group");
          seasonTabs.setAttribute("aria-label", "Staffeln");

          var tabButtons = [];

          function updateSeasonTabsUI() {
            for (var tb = 0; tb < tabButtons.length; tb++) {
              var isAct = tabButtons[tb].key === selectedSeason;
              tabButtons[tb].el.classList.toggle("active", isAct);
              tabButtons[tb].el.setAttribute("aria-pressed", isAct ? "true" : "false");
            }
            renderEpisodesForSeason();
          }

          var allBtn = document.createElement("button");
          allBtn.type = "button";
          allBtn.className = "season-pill";
          allBtn.classList.add("active");
          allBtn.setAttribute("data-season-num", "all");
          allBtn.setAttribute("aria-pressed", "true");
          allBtn.textContent = "Alle";
          allBtn.addEventListener("click", function () {
            selectedSeason = "all";
            updateSeasonTabsUI();
          });
          seasonTabs.appendChild(allBtn);
          tabButtons.push({ key: "all", el: allBtn });

          for (var snIdx = 0; snIdx < normalizedSeasons.length; snIdx++) {
            (function (seasonEntry) {
              var pill = document.createElement("button");
              pill.type = "button";
              pill.className = "season-pill";
              pill.setAttribute("data-season-num", String(seasonEntry.seasonNumber));
              pill.setAttribute("aria-pressed", "false");
              pill.textContent = formatSeasonLabel(seasonEntry.seasonNumber);
              pill.addEventListener("click", function () {
                selectedSeason = seasonEntry.seasonNumber;
                updateSeasonTabsUI();
              });
              seasonTabs.appendChild(pill);
              tabButtons.push({ key: seasonEntry.seasonNumber, el: pill });
            })(normalizedSeasons[snIdx]);
          }

          bodyWrap.appendChild(seasonTabs);
        }

        renderEpisodesForSeason();
        bodyWrap.appendChild(epListEl);
        card.appendChild(bodyWrap);

        var isExpanded = Boolean(autoExpand);
        headBtn.addEventListener("click", function () {
          isExpanded = !isExpanded;
          headBtn.setAttribute("aria-expanded", isExpanded ? "true" : "false");
          bodyWrap.classList.toggle("hidden", !isExpanded);
          chevron.textContent = isExpanded ? "\u25be" : "\u25b8";
        });

        return card;
      }

      function renderSeriesCards(seriesList, queryText) {
        clearNode(searchResults);
        if (!seriesList.length) {
          var empty = document.createElement("p");
          empty.className = "sub";
          empty.textContent = queryText
            ? "Keine Serien f\u00fcr \u201e" + queryText + "\u201c gefunden."
            : "Keine Serien in den verbundenen Server-Listen gefunden.";
          searchResults.appendChild(empty);
          return;
        }
        var autoExpand = seriesList.length === 1;
        for (var i = 0; i < seriesList.length; i++) {
          searchResults.appendChild(buildSeriesCardElement(seriesList[i], autoExpand));
        }
      }

      function buildFlatResultCardElement(raw, rLabel) {
        var itemUrl = raw.url || raw.streamUrl || raw.sourceUrl || "";
        var itemTitle = raw.title || raw.name || itemUrl || "Unbekannter Titel";
        var itemSub = raw.subtitle || raw.artist || raw.channel || raw.seriesName || "";
        var itemType = String(raw.mediaType || "video").toLowerCase();
        var displayType = String(raw.itemType || raw.mediaType || "video").toLowerCase();
        var itemSource = String(raw.source || "").toLowerCase();
        var sourceLabel = String(raw.sourceName || raw.source || "").trim();
        var itemThumb = raw.thumbnailUrl || raw.thumbUrl || raw.thumbnail || raw.imageUrl || "";
        var itemDuration = Number(raw.duration || 0) || 0;

        var card = document.createElement("article");
        card.className = "result-card";

        var thumbBox = document.createElement("div");
        thumbBox.className = "result-thumb";
        var fallbackLabel = itemType === "audio"
          ? "AUDIO"
          : (itemSource === "twitch" ? "TWITCH" : (itemSource === "youtube" ? "YOUTUBE" : "VIDEO"));
        if (isSafeImageUrl(itemThumb)) {
          var img = document.createElement("img");
          img.src = itemThumb;
          img.alt = "";
          img.loading = "lazy";
          img.referrerPolicy = "no-referrer";
          img.addEventListener("error", function () {
            clearNode(thumbBox);
            thumbBox.textContent = fallbackLabel;
          });
          thumbBox.appendChild(img);
        } else {
          thumbBox.textContent = fallbackLabel;
        }
        card.appendChild(thumbBox);

        var body = document.createElement("div");
        body.className = "result-body";

        var titleEl = document.createElement("div");
        titleEl.className = "result-title";
        titleEl.textContent = itemTitle;
        body.appendChild(titleEl);

        if (itemSub) {
          var subEl = document.createElement("div");
          subEl.className = "result-sub";
          subEl.textContent = itemSub;
          body.appendChild(subEl);
        }

        var badges = document.createElement("div");
        badges.className = "result-badges";

        if (sourceLabel) {
          var srcPill = document.createElement("span");
          srcPill.className = "pill " + (
            itemSource === "youtube"
              ? "youtube"
              : (itemSource === "twitch" ? "twitch" : (itemSource === "jellyfin" ? "jellyfin" : ""))
          );
          srcPill.textContent = sourceLabel.toUpperCase();
          badges.appendChild(srcPill);
        }

        var typePill = document.createElement("span");
        typePill.className = "pill " + (itemType === "audio" ? "audio" : (itemType === "live" ? "live" : ""));
        typePill.textContent = displayType.toUpperCase();
        badges.appendChild(typePill);

        var durStr = formatDuration(itemDuration);
        if (durStr) {
          var durPill = document.createElement("span");
          durPill.className = "pill duration";
          durPill.textContent = durStr;
          badges.appendChild(durPill);
        }

        body.appendChild(badges);
        card.appendChild(body);

        var actions = document.createElement("div");
        actions.className = "result-actions";

        var entryObj = {
          url: itemUrl,
          title: itemTitle,
          artist: raw.artist || itemSub,
          mediaType: itemType,
          duration: itemDuration,
          thumbnailUrl: itemThumb,
          sourceId: raw.sourceId || "",
          jellyfinItemId: raw.jellyfinItemId || ""
        };

        var playNowBtn = document.createElement("button");
        playNowBtn.type = "button";
        playNowBtn.className = "play-now sm";
        playNowBtn.setAttribute("data-role", "play-now-room");
        playNowBtn.textContent = "Sofort abspielen";
        playNowBtn.title = "Sofort in " + rLabel + " abspielen";
        playNowBtn.addEventListener("click", function () {
          sendToRoom(entryObj, playNowBtn, remoteMsg, true);
        });
        actions.appendChild(playNowBtn);

        var sendBtn = document.createElement("button");
        sendBtn.type = "button";
        sendBtn.className = "primary sm";
        sendBtn.setAttribute("data-role", "send-room");
        sendBtn.textContent = "+ Warteschlange";
        sendBtn.title = "Zur Warteschlange in " + rLabel + " hinzuf\u00fcgen";
        sendBtn.addEventListener("click", function () {
          sendToRoom(entryObj, sendBtn, remoteMsg, false);
        });
        actions.appendChild(sendBtn);

        var catBtn = document.createElement("button");
        catBtn.type = "button";
        catBtn.className = "sec sm";
        catBtn.textContent = "+ Globaler Katalog";
        catBtn.addEventListener("click", function () {
          addSearchEntryToCatalog(entryObj, catBtn);
        });
        actions.appendChild(catBtn);

        card.appendChild(actions);
        return card;
      }

      function renderSearchResults(items, queryText) {
        clearNode(searchResults);
        if (!items.length) {
          var empty = document.createElement("p");
          empty.className = "sub";
          empty.textContent = queryText
            ? "Keine Treffer f\u00fcr \u201e" + queryText + "\u201c gefunden."
            : "Gib oben einen Suchbegriff ein (z. B. Filmtitel, Serie, Song, YouTube-Suche oder Twitch-Kanalname) oder klicke auf \u201eSerien\u201c.";
          searchResults.appendChild(empty);
          return;
        }

        var rLabel = formatRoomLabel(getSelectedRoom());
        var entries = [];
        var seriesByKey = {};

        for (var i = 0; i < items.length; i++) {
          var raw = items[i];
          var rawSeries = String(raw.seriesName || "").trim();
          var rawSeason = Math.max(0, Number(raw.seasonNumber || 0) || 0);
          var rawEp = Math.max(0, Number(raw.episodeNumber || 0) || 0);
          var isEpType = String(raw.itemType || "").toLowerCase() === "episode";

          if (!rawSeries && (isEpType || /\bS\d{1,2}E\d{1,3}\b/i.test(String(raw.title || "")))) {
            var parsed = parseSeriesEpisodeFromTitle(raw.title || raw.name || "");
            if (parsed.seriesName) {
              rawSeries = parsed.seriesName;
              if (!rawSeason) rawSeason = parsed.seasonNumber;
              if (!rawEp) rawEp = parsed.episodeNumber;
            }
          }

          if (rawSeries) {
            var sKey = rawSeries.toLowerCase();
            var grp = seriesByKey[sKey];
            if (!grp) {
              grp = {
                name: rawSeries,
                thumbnailUrl: "",
                seasonsMap: {}
              };
              seriesByKey[sKey] = grp;
              entries.push({ kind: "series", group: grp });
            }
            var epThumb = raw.thumbnailUrl || raw.thumbUrl || raw.thumbnail || raw.imageUrl || "";
            if (!grp.thumbnailUrl && isSafeImageUrl(epThumb)) {
              grp.thumbnailUrl = epThumb;
            }
            var seasonKey = String(rawSeason);
            if (!grp.seasonsMap[seasonKey]) {
              grp.seasonsMap[seasonKey] = { seasonNumber: rawSeason, episodes: [] };
            }
            grp.seasonsMap[seasonKey].episodes.push({
              slot: typeof raw.slot === "number" ? raw.slot : 0,
              title: raw.title || raw.name || raw.url || "Episode",
              subtitle: raw.subtitle || "",
              artist: raw.artist || rawSeries,
              duration: Number(raw.duration || 0) || 0,
              mediaType: String(raw.mediaType || "video").toLowerCase(),
              seasonNumber: rawSeason,
              episodeNumber: rawEp,
              url: raw.url || raw.streamUrl || raw.sourceUrl || "",
              thumbnailUrl: epThumb,
              sourceId: raw.sourceId || "",
              jellyfinItemId: raw.jellyfinItemId || ""
            });
          } else {
            entries.push({ kind: "item", raw: raw });
          }
        }

        var autoExpandSingleSeries = entries.length === 1 && entries[0].kind === "series";
        for (var eIdx = 0; eIdx < entries.length; eIdx++) {
          var entry = entries[eIdx];
          if (entry.kind === "series") {
            var seasonKeys = Object.keys(entry.group.seasonsMap);
            var seasonsArr = [];
            for (var sk = 0; sk < seasonKeys.length; sk++) {
              seasonsArr.push(entry.group.seasonsMap[seasonKeys[sk]]);
            }
            searchResults.appendChild(
              buildSeriesCardElement(
                {
                  name: entry.group.name,
                  thumbnailUrl: entry.group.thumbnailUrl,
                  seasons: seasonsArr
                },
                autoExpandSingleSeries
              )
            );
          } else {
            searchResults.appendChild(buildFlatResultCardElement(entry.raw, rLabel));
          }
        }
      }

      function executeSeriesBrowse() {
        var q = (liveQuery.value || "").trim();
        updateDirectUrlBar();
        if (!searchEnabled) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = "Die \u00f6ffentliche Live-Suche ist aktuell deaktiviert.";
          return;
        }

        var seq = ++lastSearchSeq;
        var endpoint = q ? ("/api/v1/series?q=" + encodeURIComponent(q)) : "/api/v1/series";

        liveSearchBtn.disabled = true;
        remoteMsg.className = "msg info";
        remoteMsg.textContent = q ? ("Lade Serien f\u00fcr \u201e" + q + "\u201c\u2026") : "Lade alle Serien\u2026";

        fetch(endpoint)
          .then(readJsonSafe)
          .then(function (res) {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (res.status === 403) {
              searchEnabled = false;
              searchDisabledNotice.classList.remove("hidden");
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, "Serien-Ansicht ist auf diesem Server deaktiviert.");
              renderSeriesCards([], q);
              return;
            }
            if (res.status >= 200 && res.status < 300) {
              var list = Array.isArray(res.body && res.body.series) ? res.body.series : [];
              remoteMsg.className = "msg";
              remoteMsg.textContent = list.length
                ? (list.length === 1 ? "1 Serie gefunden." : (String(list.length) + " Serien gefunden."))
                : "";
              renderSeriesCards(list, q);
            } else {
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, "Serien konnten nicht geladen werden (HTTP " + res.status + ").");
              clearNode(searchResults);
            }
          })
          .catch(function () {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            remoteMsg.className = "msg err";
            remoteMsg.textContent = "Netzwerkfehler beim Laden der Serien.";
          });
      }

      function updateDirectUrlBar() {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (norm) {
          var twitchLive = isTwitchLiveUrl(norm);
          directTwitchBadge.classList.toggle("hidden", !twitchLive);
          directUrlPreview.textContent = norm;
          directUrlBar.classList.remove("hidden");
        } else {
          directTwitchBadge.classList.add("hidden");
          directUrlBar.classList.add("hidden");
        }
      }

      directPlayNowBtn.addEventListener("click", function () {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (!norm) return;
        var mt = isTwitchLiveUrl(norm) ? "live" : "auto";
        sendToRoom({ url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" }, directPlayNowBtn, remoteMsg, true);
      });

      directSendRoomBtn.addEventListener("click", function () {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (!norm) return;
        var mt = isTwitchLiveUrl(norm) ? "live" : "auto";
        sendToRoom({ url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" }, directSendRoomBtn, remoteMsg, false);
      });

      directAddCatalogBtn.addEventListener("click", function () {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (!norm) return;
        var mt = isTwitchLiveUrl(norm) ? "live" : "auto";
        addSearchEntryToCatalog({ url: norm, title: "", artist: "", mediaType: mt }, directAddCatalogBtn);
      });

      function executeLiveSearch(forceImmediate) {
        var q = (liveQuery.value || "").trim();
        var normDirect = normalizeMediaUrl(q);
        updateDirectUrlBar();
        if (!q) {
          remoteMsg.className = "msg";
          remoteMsg.textContent = "";
          renderSearchResults([], "");
          return;
        }
        if (normDirect && !forceImmediate) {
          return;
        }
        if (!searchEnabled) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = "Die \u00f6ffentliche Live-Suche ist aktuell deaktiviert.";
          return;
        }

        var seq = ++lastSearchSeq;
        var fp = filterParams(activeFilter);
        var endpoint = "/api/v1/search?q=" + encodeURIComponent(q)
          + "&source=" + encodeURIComponent(fp.source)
          + "&mediaType=" + encodeURIComponent(fp.mediaType);

        liveSearchBtn.disabled = true;
        remoteMsg.className = "msg info";
        remoteMsg.textContent = "Suche nach \u201e" + q + "\u201c\u2026";

        fetch(endpoint)
          .then(readJsonSafe)
          .then(function (res) {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (res.status === 403) {
              searchEnabled = false;
              searchDisabledNotice.classList.remove("hidden");
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, "Live-Suche ist auf diesem Server deaktiviert.");
              renderSearchResults([], q);
              return;
            }
            if (res.status >= 200 && res.status < 300) {
              var list = Array.isArray(res.body && res.body.items)
                ? res.body.items
                : (Array.isArray(res.body && res.body.results) ? res.body.results : []);
              var warns = Array.isArray(res.body && res.body.warnings) ? res.body.warnings.filter(Boolean) : [];
              remoteMsg.className = warns.length ? "msg info" : "msg";
              var summary = list.length ? (String(list.length) + " Treffer gefunden.") : "";
              if (warns.length) {
                summary = (summary ? summary + " " : "") + "(" + warns.join("; ") + ")";
              }
              remoteMsg.textContent = summary;
              renderSearchResults(list, q);
            } else {
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, "Suche fehlgeschlagen (HTTP " + res.status + ").");
              clearNode(searchResults);
            }
          })
          .catch(function () {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            remoteMsg.className = "msg err";
            remoteMsg.textContent = "Netzwerkfehler bei der Live-Suche.";
          });
      }

      liveSearchForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        if (searchDebounceTimer) {
          clearTimeout(searchDebounceTimer);
          searchDebounceTimer = null;
        }
        if (activeFilter === "series" && !normalizeMediaUrl((liveQuery.value || "").trim())) {
          executeSeriesBrowse();
        } else {
          executeLiveSearch(true);
        }
      });

      liveQuery.addEventListener("input", function () {
        updateDirectUrlBar();
        if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
        var val = (liveQuery.value || "").trim();
        if (activeFilter === "series") {
          if (normalizeMediaUrl(val)) return;
          if (!val) {
            executeSeriesBrowse();
            return;
          }
          searchDebounceTimer = setTimeout(function () {
            executeSeriesBrowse();
          }, 350);
          return;
        }
        if (!val) {
          executeLiveSearch(false);
          return;
        }
        if (normalizeMediaUrl(val) || val.length < 2) return;
        searchDebounceTimer = setTimeout(function () {
          executeLiveSearch(false);
        }, 450);
      });

      filterChips.addEventListener("click", function (ev) {
        var btn = ev.target;
        if (!btn || !btn.getAttribute) return;
        var f = btn.getAttribute("data-filter");
        if (!f) return;
        activeFilter = f;
        var allBtns = filterChips.querySelectorAll("button[data-filter]");
        for (var i = 0; i < allBtns.length; i++) {
          var isAct = allBtns[i].getAttribute("data-filter") === activeFilter;
          allBtns[i].classList.toggle("active", isAct);
          allBtns[i].setAttribute("aria-pressed", isAct ? "true" : "false");
        }
        if (searchDebounceTimer) {
          clearTimeout(searchDebounceTimer);
          searchDebounceTimer = null;
        }
        if (activeFilter === "series") {
          executeSeriesBrowse();
        } else if ((liveQuery.value || "").trim().length >= 2) {
          executeLiveSearch(true);
        } else {
          remoteMsg.className = "msg";
          remoteMsg.textContent = "";
          renderSearchResults([], "");
        }
      });

      // ---- Tab 2: Community Catalog Logic (XSS-safe DOM creation via textContent only) ----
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

      function renderItems() {
        var q = (searchBox.value || "").trim().toLowerCase();
        clearNode(itemsContainer);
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
        var rLabel = formatRoomLabel(getSelectedRoom());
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

          var btnGroup = document.createElement("div");
          btnGroup.className = "item-actions";

          var catalogEntryObj = {
            url: it.url || "",
            title: it.title || "",
            artist: it.artist || "",
            mediaType: it.mediaType || "video",
            duration: 0,
            thumbnailUrl: ""
          };

          var playNowCatBtn = document.createElement("button");
          playNowCatBtn.type = "button";
          playNowCatBtn.className = "play-now sm";
          playNowCatBtn.textContent = "Sofort (" + rLabel + ")";
          playNowCatBtn.addEventListener("click", function () {
            sendToRoom(catalogEntryObj, playNowCatBtn, subMsg, true);
          });
          btnGroup.appendChild(playNowCatBtn);

          var roomBtn = document.createElement("button");
          roomBtn.type = "button";
          roomBtn.className = "primary sm";
          roomBtn.textContent = "+ Warteschlange";
          roomBtn.addEventListener("click", function () {
            sendToRoom(catalogEntryObj, roomBtn, subMsg, false);
          });
          btnGroup.appendChild(roomBtn);

          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "sec sm";
          btn.textContent = "URL kopieren";
          btn.addEventListener("click", function () {
            var targetUrl = (typeof it.slot === "number" && it.slot >= 0)
              ? (window.location.origin + "/api/v1/m/pc/" + it.slot)
              : (it.url || "");
            copyText(targetUrl, subMsg, "Slot-Link kopiert: " + targetUrl);
          });
          btnGroup.appendChild(btn);

          row.appendChild(btnGroup);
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
            communityPasscodeRequired = Boolean(data.passcodeRequired);
            passcodeWrap.classList.toggle("hidden", !communityPasscodeRequired);
            subPasscode.required = communityPasscodeRequired;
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
        var normUrl = normalizeMediaUrl(subUrl.value);
        if (!normUrl) {
          subMsg.className = "msg err";
          subMsg.textContent = "Bitte eine g\u00fcltige http:// oder https:// URL (oder youtube.com / twitch.tv/kanal) eingeben.";
          return;
        }
        subUrl.value = normUrl;
        subMsg.className = "msg";
        subMsg.textContent = "Pr\u00fcfe & speichere URL...";
        submitBtn.disabled = true;

        var chosenMedia = subMedia.value || "auto";
        if (chosenMedia === "auto" && isTwitchLiveUrl(normUrl)) {
          chosenMedia = "live";
        }
        var payload = {
          url: normUrl,
          title: (subTitle.value || "").trim(),
          artist: (subArtist.value || "").trim(),
          mediaType: chosenMedia,
          submittedBy: (subBy.value || "").trim(),
          passcode: subPasscode.value || ""
        };

        fetch("/api/v1/community/submit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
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
              subMsg.textContent = extractErrorMsg(res.body, "Fehler beim Speichern.");
            }
          })
          .catch(function () {
            submitBtn.disabled = false;
            subMsg.className = "msg err";
            subMsg.textContent = "Netzwerkfehler beim Senden.";
          });
      });

      // ---- Tab 3: Relay Fallback Helper ----
      var srcEl = document.getElementById("srcUrl");
      var platEl = document.getElementById("platform");
      var mediaEl = document.getElementById("media");
      var outEl = document.getElementById("outUrl");
      var msgEl = document.getElementById("msg");

      function rebuild() {
        msgEl.textContent = "";
        var raw = (srcEl.value || "").trim();
        if (!raw) { outEl.value = ""; return; }
        var norm = normalizeMediaUrl(raw);
        if (!norm) {
          outEl.value = "";
          msgEl.className = "msg err";
          msgEl.textContent = "Bitte eine vollst\u00e4ndige http:// oder https:// URL (oder youtube.com / twitch.tv/kanal) eingeben.";
          return;
        }
        var base = window.location.origin + "/api/v1/r/" + encodeURIComponent(platEl.value) + "?u=" + encodeURIComponent(norm);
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

      // ---- Health & Init ----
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
            if (h.enablePublicSearch === false) {
              searchEnabled = false;
              searchDisabledNotice.classList.remove("hidden");
            }
            if (h.enableWebRemoteRooms === false) {
              roomsEnabled = false;
              roomsDisabledNotice.classList.remove("hidden");
            }
          })
          .catch(function () {
            srvEl.textContent = "Serverstatus nicht erreichbar";
          });
      }

      initRouteBinding();
      renderSearchResults([], "");
      loadHealth();
      loadRoomState();
      loadCommunity();
    })();
  </script>
</body>
</html>
"""
