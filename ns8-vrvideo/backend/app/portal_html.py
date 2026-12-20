"""Mobile-first, XSS-safe, multi-language Public Web Portal HTML for VR-Video NS8 Relay."""
from __future__ import annotations

PORTAL_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover" />
  <meta name="theme-color" content="#0b1020" />
  <link rel="manifest" href="/manifest.webmanifest" />
  <link rel="icon" type="image/png" href="/static/icon-192.png" />
  <link rel="apple-touch-icon" href="/static/icon-192.png" />
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%230b111e'/%3E%3Crect x='1' y='1' width='30' height='30' rx='7' fill='none' stroke='%2338bdf8' stroke-opacity='0.5' stroke-width='1.5'/%3E%3Cpolygon points='12,9 24,16 12,23' fill='%2338bdf8'/%3E%3C/svg%3E" />
  <title>VR-Video — Global Catalog &amp; Web Remote</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0a0e17;
      --bg-glow-top: rgba(14, 165, 233, 0.14);
      --bg-glow-right: rgba(16, 185, 129, 0.08);
      --surface: #111827;
      --surface-glass: rgba(17, 24, 39, 0.86);
      --surface-elevated: #172133;
      --surface-hover: #1e2a40;
      --input-bg: #0b111e;
      --border: rgba(148, 163, 184, 0.14);
      --border-strong: rgba(148, 163, 184, 0.26);
      --border-focus: rgba(56, 189, 248, 0.72);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --subtle: #78889e;
      --accent: #0ea5e9;
      --accent-hover: #0284c7;
      --accent-text: #7dd3fc;
      --accent-soft: rgba(14, 165, 233, 0.14);
      --green: #10b981;
      --green-hover: #059669;
      --green-text: #34d399;
      --green-soft: rgba(16, 185, 129, 0.14);
      --red-text: #fda4af;
      --red-soft: rgba(244, 63, 94, 0.14);
      --purple: #8b5cf6;
      --teal: #0d9488;
      --red: #e11d48;
      --warn: #fbbf24;
      --radius-sm: 8px;
      --radius-md: 12px;
      --radius-lg: 16px;
      --shadow-card: 0 12px 32px rgba(2, 6, 23, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.04);
      --shadow-btn: 0 2px 10px rgba(2, 6, 23, 0.35);
    }

    *, *::before, *::after { box-sizing: border-box; }

    html {
      background: var(--bg);
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }

    body {
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
      background:
        radial-gradient(960px 480px at 14% -4%, var(--bg-glow-top), transparent 65%),
        radial-gradient(820px 440px at 88% -2%, var(--bg-glow-right), transparent 62%),
        var(--bg);
      background-repeat: no-repeat;
      color: var(--text);
      min-height: 100vh;
      padding: 20px 16px 56px;
      line-height: 1.48;
      font-feature-settings: "cv02", "cv03", "cv04", "cv11";
    }

    .wrap {
      width: 100%;
      max-width: 1120px;
      margin: 0 auto;
    }

    /* ---- Top Brand Header ---- */
    .hero {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 14px;
      padding: 14px 18px;
      margin-bottom: 18px;
      border-radius: var(--radius-lg);
      background: var(--surface-glass);
      border: 1px solid var(--border);
      box-shadow: var(--shadow-card);
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
    }
    .hero-brand {
      display: flex;
      align-items: center;
      gap: 14px;
      min-width: 0;
    }
    .brand-mark {
      width: 42px;
      height: 42px;
      border-radius: 11px;
      background: linear-gradient(145deg, rgba(14, 165, 233, 0.24), rgba(16, 185, 129, 0.16));
      border: 1px solid rgba(56, 189, 248, 0.36);
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      color: var(--accent-text);
      box-shadow: 0 0 22px rgba(14, 165, 233, 0.18);
    }
    .hero-title {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }
    h1 {
      margin: 0;
      font-size: 1.28rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: #f8fafc;
      line-height: 1.2;
    }
    .hero-sub {
      margin: 0;
      font-size: 0.83rem;
      color: var(--muted);
      line-height: 1.35;
    }
    .hero-badges {
      display: flex;
      gap: 8px;
      align-items: center;
      flex-wrap: wrap;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 11px;
      border-radius: 999px;
      background: var(--green-soft);
      border: 1px solid rgba(52, 211, 153, 0.30);
      color: var(--green-text);
      font-weight: 600;
      font-size: 0.78rem;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
      line-height: 1.2;
    }
    .badge::before {
      content: "";
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: currentColor;
      flex-shrink: 0;
    }
    .badge.room {
      background: var(--accent-soft);
      border-color: rgba(56, 189, 248, 0.36);
      color: var(--accent-text);
    }
    .badge.off {
      background: rgba(148, 163, 184, 0.12);
      border-color: var(--border);
      color: var(--muted);
    }
    .donate-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border-radius: 999px;
      background: linear-gradient(135deg, rgba(255, 196, 57, 0.16), rgba(0, 112, 186, 0.22));
      border: 1px solid rgba(255, 196, 57, 0.45);
      color: #fde68a;
      font-weight: 700;
      font-size: 0.78rem;
      text-decoration: none;
      white-space: nowrap;
      line-height: 1.2;
      transition: transform 0.14s ease, border-color 0.16s ease, background 0.16s ease;
    }
    .donate-pill:hover {
      transform: translateY(-1px);
      border-color: rgba(255, 196, 57, 0.75);
      background: linear-gradient(135deg, rgba(255, 196, 57, 0.24), rgba(0, 112, 186, 0.30));
      color: #fef3c7;
    }
    .donate-pill:focus-visible {
      outline: 2px solid #fbbf24;
      outline-offset: 2px;
    }
    .lang-wrap {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 0 10px;
      min-height: 34px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      background: var(--surface-elevated);
      color: var(--muted);
      transition: border-color 0.16s ease, background 0.16s ease;
    }
    .lang-wrap:hover {
      border-color: var(--border-focus);
      background: var(--surface-hover);
      color: var(--text);
    }
    .lang-wrap svg { flex-shrink: 0; opacity: 0.85; }
    select.lang-select {
      width: auto;
      min-height: 32px;
      padding: 4px 2px 4px 0;
      border: 0;
      border-radius: 0;
      background: transparent;
      color: var(--text);
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      line-height: 1.2;
    }
    select.lang-select:focus { outline: none; }
    .lang-wrap:focus-within {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    select.lang-select option {
      background: #0f172a;
      color: var(--text);
    }

    /* ---- Segmented Navigation Bar ---- */
    .tabs {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 6px;
      padding: 5px;
      margin-bottom: 18px;
      border-radius: 14px;
      background: var(--surface);
      border: 1px solid var(--border);
      box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.35);
    }
    .tab-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      min-width: 0;
      background: transparent;
      color: var(--muted);
      border: 1px solid transparent;
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 44px;
      transition: background 0.16s ease, color 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
    }
    .tab-btn::before {
      content: "";
      width: 17px;
      height: 17px;
      flex-shrink: 0;
      background-color: currentColor;
      opacity: 0.82;
      -webkit-mask-position: center;
      mask-position: center;
      -webkit-mask-repeat: no-repeat;
      mask-repeat: no-repeat;
      -webkit-mask-size: contain;
      mask-size: contain;
    }
    #tabBtnRemote::before {
      -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3C/svg%3E");
      mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3C/svg%3E");
    }
    #tabBtnRadio::before {
      -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='12' cy='12' r='2'/%3E%3Cpath d='M16.24 7.76a6 6 0 0 1 0 8.49'/%3E%3Cpath d='M7.76 16.24a6 6 0 0 1 0-8.49'/%3E%3Cpath d='M19.07 4.93a10 10 0 0 1 0 14.14'/%3E%3Cpath d='M4.93 19.07a10 10 0 0 1 0-14.14'/%3E%3C/svg%3E");
      mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='12' cy='12' r='2'/%3E%3Cpath d='M16.24 7.76a6 6 0 0 1 0 8.49'/%3E%3Cpath d='M7.76 16.24a6 6 0 0 1 0-8.49'/%3E%3Cpath d='M19.07 4.93a10 10 0 0 1 0 14.14'/%3E%3Cpath d='M4.93 19.07a10 10 0 0 1 0-14.14'/%3E%3C/svg%3E");
    }
    #tabBtnLists::before {
      -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='4' width='18' height='6' rx='1.5'/%3E%3Crect x='3' y='14' width='18' height='6' rx='1.5'/%3E%3Ccircle cx='7' cy='7' r='1'/%3E%3Ccircle cx='7' cy='17' r='1'/%3E%3C/svg%3E");
      mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='4' width='18' height='6' rx='1.5'/%3E%3Crect x='3' y='14' width='18' height='6' rx='1.5'/%3E%3Ccircle cx='7' cy='7' r='1'/%3E%3Ccircle cx='7' cy='17' r='1'/%3E%3C/svg%3E");
    }
    #tabBtnCatalog::before {
      -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 6h16'/%3E%3Cpath d='M4 12h16'/%3E%3Cpath d='M4 18h10'/%3E%3C/svg%3E");
      mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 6h16'/%3E%3Cpath d='M4 12h16'/%3E%3Cpath d='M4 18h10'/%3E%3C/svg%3E");
    }
    #tabBtnRelay::before {
      -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71'/%3E%3Cpath d='M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71'/%3E%3C/svg%3E");
      mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71'/%3E%3Cpath d='M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71'/%3E%3C/svg%3E");
    }
    .tab-btn:hover {
      background: var(--surface-elevated);
      color: #f8fafc;
    }
    .tab-btn.active {
      background: linear-gradient(180deg, rgba(14, 165, 233, 0.24), rgba(14, 165, 233, 0.14));
      color: #f8fafc;
      border-color: rgba(56, 189, 248, 0.42);
      box-shadow: 0 4px 16px rgba(14, 165, 233, 0.16), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }
    .tab-btn.active::before {
      background-color: var(--accent-text);
      opacity: 1;
    }
    @media (max-width: 760px) {
      .tabs {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 5px;
        padding: 5px;
      }
      .tab-btn {
        padding: 9px 8px;
        font-size: 0.81rem;
        line-height: 1.22;
        text-align: center;
      }
    }
    @media (max-width: 340px) {
      .tabs { grid-template-columns: 1fr; }
      .tab-btn { font-size: 0.86rem; }
    }

    /* ---- Banners ---- */
    .info-banner {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 11px 16px;
      border-radius: var(--radius-md);
      background: linear-gradient(90deg, rgba(16, 185, 129, 0.11), rgba(14, 165, 233, 0.07));
      border: 1px solid rgba(52, 211, 153, 0.24);
      margin-bottom: 16px;
      font-size: 0.86rem;
      color: #dbe6f3;
      line-height: 1.48;
    }
    .info-banner-icon {
      width: 18px;
      height: 18px;
      margin-top: 2px;
      color: var(--green-text);
      flex-shrink: 0;
    }
    .info-banner strong { color: #f8fafc; font-weight: 600; }
    .info-banner code {
      background: rgba(2, 6, 23, 0.55);
      border: 1px solid var(--border);
      color: var(--accent-text);
      padding: 1px 6px;
      border-radius: 5px;
      font-size: 0.81rem;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      white-space: nowrap;
    }

    .room-banner {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      padding: 11px 16px;
      border-radius: var(--radius-md);
      background: linear-gradient(90deg, rgba(14, 165, 233, 0.18), rgba(14, 165, 233, 0.07));
      border: 1px solid rgba(56, 189, 248, 0.36);
      margin-bottom: 16px;
      font-size: 0.88rem;
    }
    .room-banner strong { color: var(--accent-text); font-variant-numeric: tabular-nums; }
    #roomBoundHint { color: var(--muted); font-size: 0.83rem; }

    .shared-banner {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      padding: 12px 16px;
      border-radius: var(--radius-md);
      background: linear-gradient(90deg, rgba(16, 185, 129, 0.20), rgba(14, 165, 233, 0.14));
      border: 1px solid rgba(52, 211, 153, 0.44);
      margin-bottom: 16px;
      font-size: 0.87rem;
      box-shadow: 0 6px 20px rgba(2, 6, 23, 0.35);
    }
    .shared-banner-info {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      flex: 1;
      min-width: 200px;
      word-break: break-word;
    }
    .shared-banner-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    /* ---- Self-Hosted Live DJ Channels Strip ---- */
    .live-channels-card {
      margin-bottom: 18px !important;
      padding: 14px 18px !important;
      background: linear-gradient(135deg, rgba(225, 29, 72, 0.10), rgba(17, 24, 39, 0.94));
      border-color: rgba(251, 113, 133, 0.28);
    }
    .live-channels-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
      flex-wrap: wrap;
    }
    .live-channels-strip {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
      gap: 10px;
    }
    .live-channel-chip {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
      padding: 11px 12px;
      border-radius: var(--radius-md);
      background: var(--input-bg);
      border: 1px solid var(--border);
    }
    .live-channel-chip.is-live {
      border-color: rgba(251, 113, 133, 0.45);
      box-shadow: 0 0 18px rgba(225, 29, 72, 0.14);
    }
    .live-channel-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .live-channel-title {
      font-weight: 600;
      font-size: 0.92rem;
      color: #f8fafc;
      word-break: break-word;
    }
    .pill.live-on-air {
      background: rgba(225, 29, 72, 0.28);
      border-color: rgba(251, 113, 133, 0.65);
      color: #ffe4e6;
      gap: 5px;
    }
    .pill.live-on-air::before {
      content: "";
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #fb7185;
      box-shadow: 0 0 8px rgba(251, 113, 133, 0.9);
      animation: vrLivePulse 1.5s ease-in-out infinite;
    }
    .pill.live-offline {
      background: rgba(148, 163, 184, 0.12);
      border-color: var(--border);
      color: var(--muted);
    }
    @keyframes vrLivePulse {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.4; transform: scale(0.82); }
    }

    /* ---- Tab 1 Desktop 2-Column Studio Grid ---- */
    .remote-workspace {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 356px;
      grid-template-areas: "search room";
      gap: 18px;
      align-items: start;
    }
    .remote-room-col {
      grid-area: room;
      position: sticky;
      top: 18px;
    }
    .remote-search-col {
      grid-area: search;
      min-width: 0;
    }
    @media (max-width: 960px) {
      .remote-workspace {
        grid-template-columns: 1fr;
        grid-template-areas:
          "room"
          "search";
      }
      .remote-room-col {
        position: static;
      }
    }

    /* ---- Cards & Typography ---- */
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 20px;
      box-shadow: var(--shadow-card);
      margin-bottom: 18px;
    }
    .remote-workspace .card { margin-bottom: 0; }
    @media (max-width: 620px) {
      .card { padding: 16px; border-radius: 14px; }
    }
    .card-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 8px;
    }
    .radio-head-badges {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
      max-width: 100%;
    }
    .card-title-row {
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
    }
    .card-icon {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      background: var(--accent-soft);
      border: 1px solid rgba(56, 189, 248, 0.25);
      color: var(--accent-text);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .card-icon.emerald {
      background: var(--green-soft);
      border-color: rgba(52, 211, 153, 0.26);
      color: var(--green-text);
    }
    .card-icon.teal {
      background: rgba(20, 184, 166, 0.18);
      border-color: rgba(45, 212, 191, 0.36);
      color: #5eead4;
    }
    .card h2 {
      margin: 0;
      font-size: 1.08rem;
      font-weight: 700;
      letter-spacing: -0.015em;
      color: #f8fafc;
    }
    p.sub {
      margin: 0 0 16px;
      color: var(--muted);
      line-height: 1.5;
      font-size: 0.89rem;
    }
    label {
      display: block;
      font-size: 0.8rem;
      font-weight: 600;
      color: var(--muted);
      margin: 12px 0 6px;
      letter-spacing: 0.01em;
    }

    /* ---- Inputs & Selects ---- */
    input[type="url"],
    input[type="text"],
    input[type="number"],
    input[type="search"],
    input[type="password"],
    select,
    textarea {
      width: 100%;
      padding: 10px 12px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border-strong);
      background: var(--input-bg);
      color: var(--text);
      font-size: 0.94rem;
      min-height: 44px;
      font-family: inherit;
      transition: border-color 0.16s ease, box-shadow 0.16s ease, background 0.16s ease;
    }
    textarea {
      resize: vertical;
      line-height: 1.4;
      font-size: 0.84rem;
      padding: 8px 10px;
    }
    input::placeholder,
    textarea::placeholder { color: var(--subtle); }
    input:hover:not(:focus):not(:disabled),
    select:hover:not(:focus):not(:disabled),
    textarea:hover:not(:focus):not(:disabled) {
      border-color: rgba(148, 163, 184, 0.42);
    }
    input:focus, select:focus, textarea:focus {
      outline: none;
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.22);
    }
    button:focus-visible {
      outline: 2px solid var(--accent-text);
      outline-offset: 2px;
    }

    /* ---- Room Sidebar Controls ---- */
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .row-3 {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .row-3 label { margin-top: 2px; }
    @media (max-width: 960px) and (min-width: 641px) {
      .row-3 {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 12px;
        align-items: end;
      }
      .row-3 .room-action-row {
        grid-column: 1 / -1;
      }
    }
    @media (max-width: 640px) {
      .row { grid-template-columns: 1fr; }
    }
    .room-picker {
      display: flex;
      gap: 6px;
      align-items: stretch;
    }
    .room-picker input[type="number"] {
      flex: 1;
      min-width: 72px;
      text-align: center;
      font-weight: 700;
      font-size: 1.06rem;
      font-variant-numeric: tabular-nums;
      letter-spacing: 0.02em;
    }
    .room-picker button {
      min-width: 44px;
      min-height: 44px;
      padding: 0 12px;
      font-weight: 700;
      font-size: 1rem;
    }
    .pin-group { display: flex; gap: 6px; align-items: stretch; }
    .pin-group input {
      flex: 1;
      min-width: 86px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      letter-spacing: 0.14em;
    }
    .pin-group input::placeholder {
      font-family: inherit;
      letter-spacing: normal;
    }
    .pin-group button { white-space: nowrap; min-height: 44px; }
    .label-group { display: flex; gap: 6px; align-items: stretch; }
    .label-group input { flex: 1; min-width: 0; }
    .label-group button { white-space: nowrap; min-height: 44px; }
    .room-status-strip {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 12px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--border);
    }
    .live-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 5px 11px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
      line-height: 1.2;
      font-variant-numeric: tabular-nums;
      border: 1px solid var(--border);
      background: rgba(148, 163, 184, 0.10);
      color: var(--muted);
    }
    .live-pill::before {
      content: "";
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: currentColor;
      flex-shrink: 0;
    }
    .live-pill.connected {
      background: var(--green-soft);
      border-color: rgba(52, 211, 153, 0.38);
      color: var(--green-text);
    }
    .live-pill.connected::before {
      box-shadow: 0 0 8px rgba(52, 211, 153, 0.75);
    }
    .live-pill.offline {
      background: rgba(148, 163, 184, 0.10);
      border-color: var(--border);
      color: var(--muted);
    }
    .room-label-tag {
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 600;
      background: var(--accent-soft);
      border: 1px solid rgba(56, 189, 248, 0.34);
      color: var(--accent-text);
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .room-label-tag.room-host-badge {
      background: rgba(245, 158, 11, 0.18);
      border-color: rgba(251, 191, 36, 0.42);
      color: #fde68a;
    }
    .room-label-tag.room-sync-badge {
      background: rgba(139, 92, 246, 0.20);
      border-color: rgba(167, 139, 250, 0.40);
      color: #ddd6fe;
    }
    .room-label-tag.room-upvote-badge {
      background: rgba(16, 185, 129, 0.18);
      border-color: rgba(52, 211, 153, 0.40);
      color: #6ee7b7;
    }
    .room-label-tag.room-autodj-badge {
      background: rgba(20, 184, 166, 0.22);
      border-color: rgba(45, 212, 191, 0.44);
      color: #99f6e4;
    }
    .room-label-tag.room-autodj-badge.is-off {
      background: rgba(148, 163, 184, 0.14);
      border-color: rgba(148, 163, 184, 0.30);
      color: var(--muted);
    }
    .room-autodj-wrap {
      margin-top: 4px;
      padding-top: 10px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .room-autodj-wrap label {
      margin: 2px 0 4px;
      font-size: 0.78rem;
    }
    .room-autodj-wrap select,
    .room-autodj-wrap input[type="url"],
    .room-autodj-wrap input[type="text"] {
      min-height: 38px;
      padding: 7px 10px;
      font-size: 0.84rem;
    }
    .room-autodj-custom-fields {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    button.radio-autodj-btn {
      border-color: rgba(45, 212, 191, 0.42);
      color: #99f6e4;
      background: rgba(20, 184, 166, 0.12);
    }
    button.radio-autodj-btn:hover:not(:disabled) {
      background: rgba(20, 184, 166, 0.24);
      border-color: rgba(45, 212, 191, 0.65);
      color: #f0fdfa;
    }
    .host-controls {
      margin-top: 12px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: rgba(11, 17, 30, 0.58);
      padding: 9px 11px;
    }
    .host-controls summary {
      cursor: pointer;
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--accent-text);
      user-select: none;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .host-controls-body {
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .check-row {
      display: flex;
      align-items: flex-start;
      gap: 8px;
      font-size: 0.82rem;
      color: var(--text);
      margin: 0;
      cursor: pointer;
      font-weight: 500;
      line-height: 1.38;
    }
    .check-row input[type="checkbox"] {
      width: 16px;
      height: 16px;
      margin: 2px 0 0;
      flex-shrink: 0;
      accent-color: var(--accent);
      cursor: pointer;
    }
    .host-limit-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .host-limit-row label {
      margin: 0;
      flex: 1;
      font-size: 0.8rem;
    }
    .host-limit-row input[type="number"] {
      width: 78px;
      min-height: 36px;
      padding: 6px 8px;
      text-align: center;
      font-weight: 600;
    }
    .room-branding-wrap {
      margin-top: 4px;
      padding-top: 10px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .room-branding-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .room-branding-title {
      font-size: 0.82rem;
      font-weight: 700;
      color: #f8fafc;
    }
    .room-branding-wrap label {
      margin: 2px 0 4px;
      font-size: 0.78rem;
    }
    .room-branding-wrap select {
      min-height: 38px;
      padding: 7px 10px;
      font-size: 0.84rem;
    }
    .room-branding-preview {
      width: 100%;
      aspect-ratio: 16 / 9;
      border-radius: var(--radius-sm);
      background: #060911;
      border: 1px solid var(--border);
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 8px;
    }
    .room-branding-preview.has-img {
      padding: 0;
    }
    .room-branding-preview-img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .room-branding-preview-empty {
      font-size: 0.78rem;
      color: var(--subtle);
      line-height: 1.35;
      padding: 4px 8px;
    }
    .room-branding-file {
      width: 100%;
      max-width: 100%;
      font-size: 0.78rem;
      color: var(--muted);
      background: var(--input-bg);
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      padding: 6px 8px;
    }
    .room-branding-actions {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
    @media (max-width: 360px) {
      .room-branding-actions {
        grid-template-columns: 1fr;
      }
    }
    .pill.branding-custom {
      background: rgba(139, 92, 246, 0.24);
      border-color: rgba(167, 139, 250, 0.48);
      color: #ddd6fe;
    }
    .pill.branding-none {
      background: rgba(148, 163, 184, 0.14);
      border-color: rgba(148, 163, 184, 0.30);
      color: var(--muted);
    }
    .room-branding-badges {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .pill.studio-layout-pill {
      background: rgba(14, 165, 233, 0.16);
      border-color: rgba(56, 189, 248, 0.42);
      color: var(--accent-text);
    }
    .studio-live-bar {
      margin-top: -2px;
      padding: 7px 9px;
      border-radius: var(--radius-sm);
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid var(--border-strong);
      border-left: 4px solid var(--accent);
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .studio-live-bar-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
    }
    .studio-live-title {
      font-size: 0.78rem;
      font-weight: 700;
      color: #f8fafc;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      min-width: 0;
    }
    .studio-live-venue {
      font-size: 0.68rem;
      flex-shrink: 0;
    }
    .studio-live-ticker {
      font-size: 0.71rem;
      color: var(--muted);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .studio-subhead {
      display: block;
      font-size: 0.73rem;
      font-weight: 700;
      color: var(--muted);
      letter-spacing: 0.02em;
      margin: 2px 0 4px;
    }
    .studio-atlas-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 6px;
    }
    .studio-tile {
      position: relative;
      display: flex;
      flex-direction: column;
      gap: 4px;
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 6px;
      min-width: 0;
    }
    .studio-tile.has-img {
      border-color: rgba(56, 189, 248, 0.45);
    }
    .studio-tile.is-pending {
      border-color: rgba(16, 185, 129, 0.72);
      box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.24);
    }
    .studio-tile-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 3px;
      min-height: 20px;
    }
    .studio-tile-label {
      font-size: 0.7rem;
      font-weight: 700;
      color: #e2e8f0;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      min-width: 0;
    }
    .studio-tile-clear {
      width: 20px;
      height: 20px;
      min-height: 20px;
      padding: 0;
      border-radius: 999px;
      font-size: 0.78rem;
      line-height: 1;
      background: rgba(244, 63, 94, 0.2);
      border: 1px solid rgba(251, 113, 133, 0.45);
      color: #fecdd3;
      cursor: pointer;
      flex-shrink: 0;
    }
    .studio-tile-clear:hover:not(:disabled) {
      background: rgba(244, 63, 94, 0.36);
    }
    .studio-tile-drop {
      position: relative;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 100%;
      aspect-ratio: 4 / 3;
      border-radius: 6px;
      background: #060911;
      border: 1px dashed var(--border-strong);
      overflow: hidden;
      cursor: pointer;
      text-align: center;
      margin: 0;
    }
    .studio-tile-drop:hover {
      border-color: var(--accent);
    }
    .studio-tile-img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .studio-tile-empty {
      font-size: 0.67rem;
      color: var(--subtle);
      padding: 2px 4px;
      line-height: 1.25;
    }
    .studio-tile-file {
      position: absolute;
      width: 1px;
      height: 1px;
      opacity: 0;
      overflow: hidden;
      pointer-events: none;
    }
    .studio-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
    }
    .chip.studio-venue-chip {
      padding: 4px 9px;
      font-size: 0.75rem;
      min-height: 30px;
    }
    .studio-color-row {
      display: grid;
      grid-template-columns: 1fr 1fr auto;
      gap: 6px;
      align-items: end;
    }
    .studio-color-picker {
      display: flex;
      flex-direction: column;
      gap: 3px;
      margin: 0;
      font-size: 0.74rem;
      color: var(--muted);
      min-width: 0;
    }
    .studio-color-ctrl {
      display: flex;
      align-items: center;
      gap: 6px;
      background: var(--input-bg);
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      padding: 4px 6px;
      min-height: 34px;
    }
    .studio-color-ctrl input[type="color"] {
      width: 26px;
      height: 24px;
      min-height: 24px;
      padding: 0;
      border: 0;
      background: transparent;
      cursor: pointer;
      flex-shrink: 0;
    }
    .studio-color-ctrl code {
      font-size: 0.71rem;
      color: #e2e8f0;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .studio-clear-colors-btn {
      min-height: 34px;
      padding: 5px 10px;
      font-size: 0.74rem;
    }
    .studio-palette-row {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-top: 6px;
    }
    .studio-palette-btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      background: var(--surface-elevated);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 4px 9px;
      font-size: 0.72rem;
      font-weight: 600;
      min-height: 28px;
      cursor: pointer;
    }
    .studio-palette-btn:hover:not(:disabled) {
      background: var(--surface-hover);
      border-color: var(--border-strong);
      color: #f8fafc;
    }
    .studio-palette-btn.active {
      background: var(--accent-soft);
      border-color: rgba(56, 189, 248, 0.6);
      color: #f8fafc;
    }
    .studio-swatch-pair {
      display: inline-flex;
      align-items: center;
      gap: 2px;
      flex-shrink: 0;
    }
    .studio-swatch {
      display: inline-block;
      width: 9px;
      height: 9px;
      border-radius: 999px;
      border: 1px solid rgba(255, 255, 255, 0.3);
    }
    .sw-cyber-a { background: #00E5FF; }
    .sw-cyber-b { background: #FF1FAD; }
    .sw-gala-a { background: #F59E0B; }
    .sw-gala-b { background: #FDE68A; }
    .sw-emerald-a { background: #10B981; }
    .sw-emerald-b { background: #06B6D4; }
    .sw-crimson-a { background: #E11D48; }
    .sw-crimson-b { background: #F59E0B; }
    .sw-arctic-a { background: #38BDF8; }
    .sw-arctic-b { background: #A855F7; }
    .studio-text-fields {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .studio-text-fields input[type="text"] {
      min-height: 36px;
      padding: 6px 10px;
      font-size: 0.82rem;
    }
    .studio-actions-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
    @media (max-width: 360px) {
      .studio-actions-grid {
        grid-template-columns: 1fr;
      }
    }
    button.studio-apply-pending {
      border-color: rgba(16, 185, 129, 0.68);
      background: rgba(16, 185, 129, 0.18);
      color: #d1fae5;
    }
    .studio-legacy-wrap {
      margin-top: 2px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 6px 8px;
      background: rgba(2, 6, 23, 0.35);
    }
    .studio-legacy-wrap summary {
      cursor: pointer;
      font-size: 0.74rem;
      color: var(--muted);
      font-weight: 600;
    }
    .studio-legacy-body {
      margin-top: 8px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .studio-reset-row {
      display: flex;
    }
    .studio-reset-btn {
      width: 100%;
    }
    .vocal-opt-bar {
      margin-top: 10px;
      padding: 8px 12px;
      border-radius: var(--radius-sm);
      background: rgba(168, 85, 247, 0.11);
      border: 1px solid rgba(192, 132, 252, 0.30);
    }
    .dsp-opt-bar {
      margin-top: 10px;
      padding: 9px 12px;
      border-radius: var(--radius-sm);
      background: rgba(14, 165, 233, 0.09);
      border: 1px solid rgba(56, 189, 248, 0.28);
    }
    .dsp-controls-row {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    .dsp-field {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 0.8rem;
      color: var(--muted);
      font-weight: 600;
    }
    .dsp-field label {
      margin: 0;
      font-size: 0.79rem;
      white-space: nowrap;
    }
    select.dsp-select {
      width: auto;
      min-height: 34px;
      padding: 4px 10px;
      font-size: 0.82rem;
      font-weight: 600;
    }
    .room-action-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 2px;
    }
    .pin-note {
      font-size: 0.8rem;
      color: var(--warn);
      margin-top: 8px;
      padding: 7px 10px;
      border-radius: 8px;
      background: rgba(251, 191, 36, 0.10);
      border: 1px solid rgba(251, 191, 36, 0.28);
    }
    .maintenance-banner {
      padding: 11px 14px;
      margin-bottom: 12px;
      border-radius: var(--radius-md);
      background: linear-gradient(135deg, rgba(245, 158, 11, 0.22), rgba(180, 83, 9, 0.18));
      border: 1px solid rgba(251, 191, 36, 0.68);
      color: #fef3c7;
    }
    .maintenance-banner-title {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      font-size: 0.9rem;
      font-weight: 700;
      color: #fffbeb;
      margin-bottom: 4px;
    }
    .maintenance-banner-badge {
      display: inline-flex;
      align-items: center;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 0.68rem;
      font-weight: 800;
      letter-spacing: 0.04em;
      background: rgba(245, 158, 11, 0.30);
      border: 1px solid rgba(251, 191, 36, 0.72);
      color: #fef3c7;
    }
    .maintenance-banner-message {
      font-size: 0.81rem;
      color: #fde68a;
      word-break: break-word;
      line-height: 1.4;
    }
    .maintenance-banner-reconnect {
      margin-top: 6px;
      font-size: 0.77rem;
      font-weight: 600;
      color: #fef08a;
    }
    .shutdown-banner {
      padding: 12px 14px;
      margin-bottom: 12px;
      border-radius: var(--radius-md);
      background: linear-gradient(135deg, rgba(225, 29, 72, 0.28), rgba(127, 29, 29, 0.24));
      border: 1px solid rgba(251, 113, 133, 0.72);
      color: #ffe4e6;
    }
    .shutdown-banner-title {
      font-size: 0.92rem;
      font-weight: 700;
      color: #ffffff;
      margin-bottom: 4px;
    }
    .shutdown-banner-reason {
      font-size: 0.82rem;
      color: #fecdd3;
      word-break: break-word;
    }
    .room-label-tag.room-shutdown-badge {
      background: rgba(225, 29, 72, 0.32);
      border-color: rgba(251, 113, 133, 0.75);
      color: #ffe4e6;
    }
    .room-label-tag.room-panic-badge {
      background: rgba(245, 158, 11, 0.26);
      border-color: rgba(251, 191, 36, 0.65);
      color: #fef3c7;
    }
    .mod-meta-strip {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .mod-toggles-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 8px;
    }
    .mod-toggles-grid select,
    #modGroupControlSelect {
      min-height: 38px;
      padding: 7px 10px;
      font-size: 0.84rem;
    }
    .mod-broadcast-wrap {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .mod-last-broadcast {
      font-size: 0.78rem;
      color: var(--accent-text);
      background: rgba(14, 165, 233, 0.10);
      border: 1px solid rgba(56, 189, 248, 0.28);
      border-radius: 6px;
      padding: 6px 8px;
      word-break: break-word;
    }
    .room-push-box {
      margin-top: 12px;
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid rgba(56, 189, 248, 0.34);
      background: linear-gradient(135deg, rgba(14, 165, 233, 0.10), rgba(168, 85, 247, 0.08));
      display: flex;
      flex-direction: column;
      gap: 7px;
    }
    .room-push-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .room-push-title {
      font-size: 0.85rem;
      font-weight: 700;
      color: var(--accent-text);
    }
    .room-push-hint {
      font-size: 0.75rem;
      color: var(--muted);
      line-height: 1.3;
    }
    .room-push-presets {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .room-push-chip {
      font-size: 0.72rem;
      padding: 3px 8px;
      border-radius: 999px;
      border: 1px solid rgba(56, 189, 248, 0.35);
      background: rgba(15, 23, 42, 0.55);
      color: var(--text);
      cursor: pointer;
    }
    .room-push-chip:hover:not(:disabled) {
      border-color: rgba(56, 189, 248, 0.8);
      background: rgba(14, 165, 233, 0.18);
    }
    .room-push-chip:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }
    .portal-push-toast {
      margin-bottom: 10px;
      padding: 9px 12px;
      border-radius: 10px;
      border: 1px solid rgba(56, 189, 248, 0.55);
      background: linear-gradient(135deg, rgba(14, 165, 233, 0.22), rgba(168, 85, 247, 0.18));
      color: #e0f2fe;
      font-size: 0.83rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    /* ---- Buttons ---- */
    .actions {
      display: flex;
      gap: 10px;
      margin-top: 16px;
      flex-wrap: wrap;
      align-items: center;
    }
    button.play-now,
    button.primary,
    button.sec {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      border-radius: var(--radius-sm);
      font-size: 0.89rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 42px;
      padding: 9px 15px;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.1s ease, box-shadow 0.15s ease;
    }
    button.play-now:active:not(:disabled),
    button.primary:active:not(:disabled),
    button.sec:active:not(:disabled) {
      transform: translateY(1px);
    }
    button.play-now {
      background: linear-gradient(180deg, #10b981, #059669);
      color: #ffffff;
      border: 1px solid rgba(52, 211, 153, 0.45);
      box-shadow: 0 4px 14px rgba(16, 185, 129, 0.24);
    }
    button.play-now:hover:not(:disabled) {
      background: linear-gradient(180deg, #14c98d, #059669);
      box-shadow: 0 6px 18px rgba(16, 185, 129, 0.34);
    }
    button.play-now:disabled { opacity: 0.5; cursor: not-allowed; box-shadow: none; }

    button.primary {
      background: linear-gradient(180deg, #0ea5e9, #0284c7);
      color: #ffffff;
      border: 1px solid rgba(56, 189, 248, 0.45);
      box-shadow: 0 4px 14px rgba(14, 165, 233, 0.22);
    }
    button.primary:hover:not(:disabled) {
      background: linear-gradient(180deg, #22b2f2, #0284c7);
      box-shadow: 0 6px 18px rgba(14, 165, 233, 0.32);
    }
    button.primary:disabled { opacity: 0.5; cursor: not-allowed; box-shadow: none; }

    button.sec {
      background: var(--surface-elevated);
      color: var(--text);
      border: 1px solid var(--border-strong);
      font-weight: 500;
      min-height: 40px;
    }
    button.sec:hover:not(:disabled) {
      background: var(--surface-hover);
      border-color: rgba(148, 163, 184, 0.44);
    }
    button.sec:disabled { opacity: 0.5; cursor: not-allowed; }
    button.sec.danger {
      color: var(--red-text);
      border-color: rgba(251, 113, 133, 0.34);
      background: rgba(244, 63, 94, 0.08);
    }
    button.sec.danger:hover:not(:disabled) {
      background: var(--red-soft);
      border-color: rgba(251, 113, 133, 0.54);
    }
    button.sm {
      padding: 7px 12px;
      font-size: 0.82rem;
      min-height: 36px;
    }

    /* ---- Spotlight Search Bar & Filter Pills ---- */
    .search-bar {
      display: flex;
      gap: 8px;
      align-items: center;
      padding: 5px 5px 5px 14px;
      border-radius: var(--radius-md);
      background: var(--input-bg);
      border: 1px solid var(--border-strong);
      transition: border-color 0.16s ease, box-shadow 0.16s ease;
    }
    .search-bar:focus-within {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.22);
    }
    .search-bar-icon {
      width: 18px;
      height: 18px;
      color: var(--subtle);
      flex-shrink: 0;
    }
    .search-bar input {
      flex: 1;
      min-width: 0;
      border: 0;
      background: transparent;
      padding: 8px 6px;
      min-height: 40px;
      box-shadow: none;
    }
    .search-bar input:focus {
      box-shadow: none;
      border: 0;
    }
    .search-bar button {
      min-height: 40px;
      padding: 8px 18px;
      flex-shrink: 0;
    }
    @media (max-width: 480px) {
      .search-bar {
        flex-wrap: wrap;
        padding: 8px 10px;
      }
      .search-bar button { width: 100%; }
    }

    .chips {
      display: flex;
      gap: 7px;
      flex-wrap: wrap;
      margin-top: 12px;
    }
    .chip {
      background: var(--surface-elevated);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 6px 14px;
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 34px;
      transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
    }
    .chip:hover {
      background: var(--surface-hover);
      border-color: var(--border-strong);
      color: #f8fafc;
    }
    .chip.active {
      background: var(--accent-soft);
      border-color: rgba(56, 189, 248, 0.55);
      color: var(--accent-text);
    }

    /* ---- Direct URL Action Bar ---- */
    .direct-bar {
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: var(--radius-md);
      background: linear-gradient(90deg, rgba(14, 165, 233, 0.12), rgba(16, 185, 129, 0.08));
      border: 1px solid rgba(56, 189, 248, 0.34);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }
    .direct-bar-text {
      font-size: 0.85rem;
      color: var(--muted);
      word-break: break-all;
      flex: 1;
      min-width: 180px;
    }
    .direct-bar-text strong { color: #f8fafc; }
    .m3u-import-panel {
      margin-top: 10px;
      padding: 12px 14px;
      border-radius: var(--radius-md);
      background: rgba(15, 23, 42, 0.72);
      border: 1px solid rgba(56, 189, 248, 0.24);
    }
    .m3u-textarea {
      width: 100%;
      min-height: 92px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.82rem;
      line-height: 1.4;
      resize: vertical;
    }
    .playlist-filter-bar {
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding: 10px 12px;
      border-radius: var(--radius-md);
      background: rgba(15, 23, 42, 0.68);
      border: 1px solid var(--border);
    }

    /* ---- Media Search Result Cards ---- */
    .results-grid {
      display: flex;
      flex-direction: column;
      gap: 10px;
      margin-top: 14px;
    }
    .result-card {
      display: flex;
      gap: 14px;
      padding: 12px;
      border-radius: var(--radius-md);
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      align-items: center;
      transition: border-color 0.16s ease, background 0.16s ease, transform 0.16s ease;
    }
    .result-card:hover {
      border-color: rgba(56, 189, 248, 0.34);
      background: #1a2539;
    }
    @media (max-width: 640px) {
      .result-card { flex-direction: column; align-items: stretch; }
    }
    .result-thumb {
      width: 148px;
      height: 84px;
      border-radius: 9px;
      background: linear-gradient(135deg, #162238, #0f172a);
      border: 1px solid var(--border);
      overflow: hidden;
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--accent-text);
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.08em;
    }
    .result-thumb.thumb-audio {
      background: linear-gradient(135deg, rgba(139, 92, 246, 0.28), rgba(14, 165, 233, 0.18));
      color: #ddd6fe;
    }
    .result-thumb.thumb-twitch {
      background: linear-gradient(135deg, rgba(145, 70, 255, 0.32), rgba(30, 27, 75, 0.9));
      color: #e9d5ff;
    }
    .result-thumb.thumb-youtube {
      background: linear-gradient(135deg, rgba(220, 38, 38, 0.30), rgba(30, 27, 45, 0.9));
      color: #fecaca;
    }
    .result-thumb.thumb-soundcloud {
      background: linear-gradient(135deg, rgba(249, 115, 22, 0.34), rgba(30, 20, 15, 0.92));
      color: #fed7aa;
    }
    .result-thumb.thumb-spotify {
      background: linear-gradient(135deg, rgba(29, 185, 84, 0.34), rgba(10, 28, 20, 0.92));
      color: #bbf7d0;
    }
    .result-thumb.thumb-karaoke {
      background: linear-gradient(135deg, rgba(217, 70, 239, 0.34), rgba(35, 16, 45, 0.92));
      color: #f5d0fe;
    }
    .lists-pager {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-top: 12px;
      flex-wrap: wrap;
    }
    .lists-page-info {
      font-size: 0.84rem;
      color: var(--muted);
      font-weight: 600;
    }
    .result-thumb.thumb-radio {
      background: linear-gradient(135deg, rgba(13, 148, 136, 0.38), rgba(10, 28, 30, 0.92));
      color: #99f6e4;
    }
    .result-thumb.thumb-series {
      background: linear-gradient(135deg, rgba(37, 99, 235, 0.30), rgba(15, 23, 42, 0.92));
      color: #bfdbfe;
    }
    @media (max-width: 640px) {
      .result-thumb { width: 100%; height: auto; aspect-ratio: 16 / 9; }
    }
    .result-thumb img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
      transition: transform 0.25s ease;
    }
    .result-card:hover .result-thumb img,
    .series-head:hover .result-thumb img {
      transform: scale(1.04);
    }
    .result-body { flex: 1; min-width: 0; }
    .result-title {
      font-weight: 600;
      font-size: 0.96rem;
      color: #f8fafc;
      word-break: break-word;
      margin-bottom: 4px;
      line-height: 1.32;
    }
    .result-sub {
      font-size: 0.82rem;
      color: var(--muted);
      word-break: break-word;
      margin-bottom: 8px;
    }
    .result-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .result-actions {
      display: flex;
      flex-direction: column;
      gap: 6px;
      flex-shrink: 0;
      min-width: 164px;
    }
    @media (max-width: 640px) {
      .result-actions {
        display: grid;
        grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
        gap: 7px;
        min-width: 0;
      }
      .result-actions button {
        min-width: 0;
      }
      .result-actions button.play-now {
        grid-column: 1 / -1;
      }
    }

    /* ---- Collapsible Series Cards ---- */
    .series-card {
      border-radius: var(--radius-md);
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      overflow: hidden;
      transition: border-color 0.16s ease;
    }
    .series-card:hover { border-color: rgba(56, 189, 248, 0.30); }
    .series-head {
      display: flex;
      gap: 14px;
      padding: 12px;
      align-items: center;
      width: 100%;
      background: transparent;
      border: 0;
      color: inherit;
      text-align: left;
      font: inherit;
      cursor: pointer;
      transition: background 0.15s ease;
    }
    .series-head:hover { background: var(--surface-hover); }
    .series-chevron {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      background: rgba(148, 163, 184, 0.08);
      border: 1px solid var(--border);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 1rem;
      color: var(--muted);
      flex-shrink: 0;
      user-select: none;
    }
    .series-body {
      padding: 0 14px 14px;
      border-top: 1px solid var(--border);
      background: rgba(10, 14, 23, 0.45);
    }
    .season-tabs {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      padding: 12px 0 8px;
    }
    .season-pill {
      background: var(--surface-elevated);
      color: var(--muted);
      border: 1px solid var(--border-strong);
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 0.79rem;
      font-weight: 600;
      cursor: pointer;
      min-height: 32px;
      transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
    }
    .season-pill:hover { border-color: var(--accent); color: #fff; }
    .season-pill.active {
      background: var(--accent-soft);
      border-color: rgba(56, 189, 248, 0.55);
      color: var(--accent-text);
    }
    .episode-list {
      display: flex;
      flex-direction: column;
      gap: 7px;
      margin-top: 8px;
    }
    .episode-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 10px 12px;
      border-radius: var(--radius-sm);
      background: var(--surface);
      border: 1px solid var(--border);
      flex-wrap: wrap;
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .episode-row:hover {
      border-color: rgba(56, 189, 248, 0.30);
      background: var(--surface-elevated);
    }
    .episode-info { flex: 1; min-width: 180px; }
    .episode-title {
      font-weight: 600;
      font-size: 0.89rem;
      color: #f1f5f9;
      word-break: break-word;
    }
    .episode-meta {
      font-size: 0.78rem;
      color: var(--subtle);
      margin-top: 3px;
      word-break: break-word;
      font-variant-numeric: tabular-nums;
    }
    .episode-actions {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      flex-shrink: 0;
    }
    @media (max-width: 640px) {
      .series-head { flex-wrap: wrap; }
      .episode-actions { width: 100%; }
      .episode-actions button { flex: 1; }
    }

    /* ---- Room Queue Tray ---- */
    .room-queue {
      margin-top: 14px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
    }
    .room-queue-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 10px;
      font-size: 0.83rem;
      font-weight: 600;
      color: var(--muted);
    }
    #roomRevText {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.74rem;
      padding: 2px 7px;
      border-radius: 999px;
      background: rgba(148, 163, 184, 0.10);
      border: 1px solid var(--border);
      color: var(--subtle);
    }
    .queue-chips { display: flex; flex-direction: column; gap: 7px; }
    .queue-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      border-radius: var(--radius-sm);
      background: var(--input-bg);
      border: 1px solid var(--border);
      font-size: 0.83rem;
      line-height: 1.35;
      word-break: break-word;
    }
    .queue-item-left {
      flex: 1;
      min-width: 0;
    }
    .queue-item-actions {
      display: inline-flex;
      gap: 4px;
      flex-shrink: 0;
      align-items: center;
    }
    button.queue-act-btn {
      min-width: 28px;
      min-height: 28px;
      padding: 2px 7px;
      font-size: 0.78rem;
      border-radius: 6px;
    }
    button.upvote-btn {
      font-variant-numeric: tabular-nums;
      gap: 4px;
      padding: 2px 8px;
      white-space: nowrap;
    }
    button.upvote-btn.voted {
      background: var(--green-soft);
      border-color: rgba(52, 211, 153, 0.55);
      color: var(--green-text);
      font-weight: 700;
    }
    .result-actions-subrow {
      display: flex;
      gap: 6px;
      align-items: stretch;
    }
    .result-actions-subrow button:first-child {
      flex: 1;
    }
    button.fav-btn {
      min-width: 38px;
      padding: 6px 10px;
      font-size: 0.96rem;
      line-height: 1;
    }
    button.fav-btn.fav-active {
      color: #fbbf24;
      border-color: rgba(251, 191, 36, 0.50);
      background: rgba(245, 158, 11, 0.14);
    }
    .personal-lib-card {
      margin-top: 18px !important;
    }
    .personal-lib-summary {
      cursor: pointer;
      list-style: none;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      user-select: none;
    }
    .personal-lib-summary-title {
      font-weight: 700;
      font-size: 1rem;
      color: #f8fafc;
    }
    .personal-lib-body {
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
    }
    .personal-lib-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .personal-lib-tabs {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
    }
    .personal-lib-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .personal-lib-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 9px 11px;
      border-radius: var(--radius-sm);
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      flex-wrap: wrap;
    }
    .catalog-controls {
      display: flex;
      gap: 8px;
      align-items: center;
      flex-wrap: wrap;
      max-width: 100%;
    }
    .catalog-controls .catalog-sort-select {
      width: auto;
      min-width: 148px;
      flex: 0 0 auto;
    }
    .catalog-controls input.search-box {
      width: 240px;
      max-width: 100%;
      flex: 1 1 200px;
    }
    @media (max-width: 520px) {
      .catalog-controls {
        width: 100%;
      }
      .catalog-controls .catalog-sort-select {
        flex: 1 1 130px;
      }
      .catalog-controls input.search-box {
        width: auto;
        flex: 1 1 160px;
      }
    }

    /* ---- Empty States & Loading Skeletons ---- */
    .empty-state {
      padding: 24px 18px;
      border-radius: var(--radius-md);
      border: 1px dashed var(--border-strong);
      background: rgba(11, 17, 30, 0.55);
      text-align: center;
      color: var(--muted);
      font-size: 0.88rem;
      line-height: 1.5;
      margin: 4px 0 0;
    }
    .queue-chips .empty-state {
      padding: 14px 12px;
      font-size: 0.82rem;
      text-align: left;
    }
    .skeleton-card {
      display: flex;
      gap: 14px;
      padding: 12px;
      border-radius: var(--radius-md);
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      align-items: center;
    }
    .skel-box {
      border-radius: 6px;
      background: linear-gradient(90deg, rgba(148, 163, 184, 0.08) 25%, rgba(148, 163, 184, 0.16) 50%, rgba(148, 163, 184, 0.08) 75%);
      background-size: 200% 100%;
      animation: vrShimmer 1.4s ease-in-out infinite;
    }
    .skel-thumb { width: 148px; height: 84px; border-radius: 9px; flex-shrink: 0; }
    .skel-lines { flex: 1; display: flex; flex-direction: column; gap: 9px; }
    .skel-line { height: 14px; width: 72%; }
    .skel-line.short { height: 11px; width: 42%; }
    @keyframes vrShimmer {
      0% { background-position: 200% 0; }
      100% { background-position: -200% 0; }
    }
    @media (prefers-reduced-motion: reduce) {
      .skel-box { animation: none; }
      .pill.live-on-air::before { animation: none; }
      .result-thumb img { transition: none; }
    }

    /* ---- Feedback Messages ---- */
    .msg {
      margin-top: 12px;
      font-size: 0.87rem;
      min-height: 1.3em;
      font-weight: 500;
    }
    .msg.ok { color: var(--green-text); }
    .msg.err { color: var(--red-text); }
    .msg.info { color: var(--accent-text); }
    .hidden { display: none !important; }

    /* ---- Community Catalog List ---- */
    .list-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 14px;
    }
    .list-head h2 { margin: 0; font-size: 1.08rem; }
    .count-chip {
      display: inline-block;
      margin-left: 6px;
      padding: 2px 9px;
      border-radius: 999px;
      background: var(--accent-soft);
      border: 1px solid rgba(56, 189, 248, 0.30);
      color: var(--accent-text);
      font-size: 0.78rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      vertical-align: middle;
    }
    .search-box { max-width: 280px; }
    .catalog-safety-meta {
      margin: -6px 0 12px;
      font-size: 0.78rem;
      color: var(--subtle);
      line-height: 1.45;
    }
    .load-more-wrap {
      display: flex;
      justify-content: center;
      margin-top: 8px;
    }
    .items { display: flex; flex-direction: column; gap: 9px; }
    .item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 12px 14px;
      border-radius: var(--radius-md);
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      flex-wrap: wrap;
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .item:hover {
      border-color: rgba(56, 189, 248, 0.30);
      background: #1a2539;
    }
    .item-main { min-width: 0; flex: 1; }
    .item-title {
      font-weight: 600;
      font-size: 0.94rem;
      color: #f8fafc;
      word-break: break-word;
    }
    .item-meta {
      font-size: 0.81rem;
      color: var(--subtle);
      margin-top: 4px;
      word-break: break-all;
    }
    .item-actions { display: flex; gap: 7px; flex-wrap: wrap; }

    /* ---- Refined Semantic Pills ---- */
    .pill {
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: 6px;
      font-size: 0.7rem;
      font-weight: 700;
      margin-right: 4px;
      background: rgba(148, 163, 184, 0.14);
      border: 1px solid rgba(148, 163, 184, 0.22);
      color: #e2e8f0;
      letter-spacing: 0.03em;
      font-variant-numeric: tabular-nums;
    }
    .pill.audio {
      background: rgba(139, 92, 246, 0.20);
      border-color: rgba(167, 139, 250, 0.36);
      color: #ddd6fe;
    }
    .pill.live {
      background: rgba(225, 29, 72, 0.22);
      border-color: rgba(251, 113, 133, 0.42);
      color: #fecdd3;
    }
    .pill.slot {
      background: rgba(13, 148, 136, 0.20);
      border-color: rgba(45, 212, 191, 0.34);
      color: #99f6e4;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }
    .pill.play-now {
      background: rgba(16, 185, 129, 0.22);
      border-color: rgba(52, 211, 153, 0.44);
      color: #6ee7b7;
    }
    .pill.youtube {
      background: rgba(220, 38, 38, 0.22);
      border-color: rgba(248, 113, 113, 0.38);
      color: #fecaca;
    }
    .pill.twitch {
      background: rgba(145, 70, 255, 0.24);
      border-color: rgba(192, 132, 252, 0.44);
      color: #f3e8ff;
    }
    .pill.jellyfin {
      background: rgba(37, 99, 235, 0.22);
      border-color: rgba(96, 165, 250, 0.40);
      color: #bfdbfe;
    }
    .pill.soundcloud {
      background: rgba(249, 115, 22, 0.22);
      border-color: rgba(251, 146, 60, 0.44);
      color: #fed7aa;
    }
    .pill.spotify {
      background: rgba(29, 185, 84, 0.22);
      border-color: rgba(74, 222, 128, 0.44);
      color: #bbf7d0;
    }
    .pill.karaoke {
      background: rgba(217, 70, 239, 0.22);
      border-color: rgba(232, 121, 249, 0.44);
      color: #f5d0fe;
    }
    .pill.radio {
      background: rgba(20, 184, 166, 0.22);
      border-color: rgba(45, 212, 191, 0.44);
      color: #99f6e4;
    }
    .pill.m3u {
      background: rgba(245, 158, 11, 0.22);
      border-color: rgba(251, 191, 36, 0.44);
      color: #fde68a;
    }
    .pill.web {
      background: rgba(14, 165, 233, 0.22);
      border-color: rgba(56, 189, 248, 0.44);
      color: #bae6fd;
    }
    .pill.vocal-reduce {
      background: rgba(168, 85, 247, 0.22);
      border-color: rgba(192, 132, 252, 0.44);
      color: #e9d5ff;
    }
    .pill.dsp-pitch {
      background: rgba(56, 189, 248, 0.20);
      border-color: rgba(125, 211, 252, 0.42);
      color: #bae6fd;
    }
    .pill.dsp-speed {
      background: rgba(245, 158, 11, 0.20);
      border-color: rgba(251, 191, 36, 0.42);
      color: #fde68a;
    }
    .pill.dsp-norm {
      background: rgba(16, 185, 129, 0.20);
      border-color: rgba(52, 211, 153, 0.42);
      color: #a7f3d0;
    }
    .pill.play-count {
      background: rgba(245, 158, 11, 0.16);
      border-color: rgba(251, 191, 36, 0.38);
      color: #fde68a;
    }
    .pill.singer {
      background: rgba(236, 72, 153, 0.18);
      border-color: rgba(244, 114, 182, 0.38);
      color: #fbcfe8;
    }
    .pill.duration {
      background: rgba(15, 23, 42, 0.7);
      border-color: var(--border);
      color: var(--muted);
    }
    .pill.source-test {
      gap: 5px;
    }
    .pill.source-test::before {
      content: "";
      width: 6px;
      height: 6px;
      border-radius: 50%;
      flex-shrink: 0;
    }
    .pill.source-test-waiting {
      background: rgba(245, 158, 11, 0.16);
      border-color: rgba(251, 191, 36, 0.36);
      color: #fde68a;
    }
    .pill.source-test-waiting::before {
      background: #fbbf24;
    }
    .pill.source-test-passed {
      background: rgba(16, 185, 129, 0.20);
      border-color: rgba(52, 211, 153, 0.44);
      color: #6ee7b7;
    }
    .pill.source-test-passed::before {
      background: #34d399;
    }
    .pill.source-test-failed {
      background: rgba(239, 68, 68, 0.20);
      border-color: rgba(248, 113, 113, 0.45);
      color: #fca5a5;
    }
    .pill.source-test-failed::before {
      background: #f87171;
    }
    .spotify-header-card {
      display: flex;
      gap: 14px;
      padding: 14px;
      border-radius: var(--radius-md);
      background: linear-gradient(120deg, rgba(29, 185, 84, 0.15), rgba(17, 24, 39, 0.92));
      border: 1px solid rgba(74, 222, 128, 0.36);
      align-items: center;
      flex-wrap: wrap;
    }
    .spotify-header-card .result-thumb {
      width: 96px;
      height: 96px;
    }
    @media (max-width: 640px) {
      .spotify-header-card { flex-direction: column; align-items: stretch; }
      .spotify-header-card .result-thumb { width: 100%; height: auto; aspect-ratio: 16 / 9; }
    }

    /* ---- Tab 3 Relay Card ---- */
    .relay-card { max-width: 760px; margin: 0 auto; }
    .out-wrap {
      margin-top: 16px;
      padding: 16px;
      border-radius: var(--radius-md);
      background: var(--input-bg);
      border: 1px solid rgba(56, 189, 248, 0.28);
    }
    .out-wrap input[readonly] {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.86rem;
      color: var(--accent-text);
    }

    /* ---- Footer ---- */
    .footer {
      margin-top: 22px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
      font-size: 0.81rem;
      color: var(--subtle);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      font-variant-numeric: tabular-nums;
    }
    .footer-donate {
      display: inline-flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
    }
    .footer-donate-link {
      color: #fde68a;
      font-weight: 700;
      text-decoration: none;
      border-bottom: 1px dashed rgba(253, 230, 138, 0.45);
    }
    .footer-donate-link:hover {
      color: #fef3c7;
      border-bottom-color: rgba(254, 243, 199, 0.85);
    }
  </style>
</head>
<body>
  <main class="wrap">
    <header class="hero">
      <div class="hero-brand">
        <div class="brand-mark" aria-hidden="true">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="4" width="20" height="14" rx="3" />
            <polygon points="10 8.5 15.5 11 10 13.5 10 8.5" fill="currentColor" stroke="none" />
            <path d="M7 21h10" />
          </svg>
        </div>
        <div class="hero-title">
          <h1 data-i18n="heroTitle">VR-Video — Global Catalog</h1>
          <p class="hero-sub" data-i18n="heroSub">Live search, smartphone remote for VRChat rooms &amp; community catalog</p>
        </div>
      </div>
      <div class="hero-badges">
        <div class="lang-wrap">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="10" />
            <line x1="2" y1="12" x2="22" y2="12" />
            <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
          </svg>
          <select id="langSelect" class="lang-select" aria-label="Language" data-i18n-aria="langSelectAria">
            <option value="en">EN (English)</option>
            <option value="de">DE (Deutsch)</option>
            <option value="ja">JA (日本語)</option>
            <option value="fr">FR (Fran&ccedil;ais)</option>
            <option value="es">ES (Espa&ntilde;ol)</option>
          </select>
        </div>
        <span class="badge room hidden" id="roomBadge">Room 01</span>
        <span class="badge" id="verBadge">NS8 Relay</span>
        <a
          id="donateLinkHeader"
          class="donate-pill"
          href="https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76"
          target="_blank"
          rel="noopener noreferrer"
          data-i18n-title="donateTooltip"
          title="Support server hosting &amp; ongoing VR-Video development via PayPal"
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z" />
          </svg>
          <span data-i18n="donateBtnLabel">Support / PayPal</span>
        </a>
      </div>
    </header>

    <nav class="tabs" role="tablist">
      <button type="button" class="tab-btn active" id="tabBtnRemote" role="tab" aria-selected="true" data-i18n="tabRemote">Live Search &amp; Remote</button>
      <button type="button" class="tab-btn" id="tabBtnRadio" role="tab" aria-selected="false" data-i18n="tabRadio">Web Radio</button>
      <button type="button" class="tab-btn" id="tabBtnLists" role="tab" aria-selected="false" data-i18n="tabLists">Server Catalogs</button>
      <button type="button" class="tab-btn" id="tabBtnCatalog" role="tab" aria-selected="false" data-i18n="tabCatalog">Global Catalog</button>
      <button type="button" class="tab-btn" id="tabBtnRelay" role="tab" aria-selected="false" data-i18n="tabRelay">Direct Fallback Link</button>
    </nav>

    <!-- TAB 1: Live Search & Web Remote -->
    <section id="tabRemote" role="tabpanel">
      <div id="universalInfoBanner" class="info-banner">
        <svg class="info-banner-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2L2 7l10 5 10-5-10-5z" /><path d="M2 17l10 5 10-5" /><path d="M2 12l10 5 10-5" /></svg>
        <div>
          <strong data-i18n="bannerUniversalLead">Universal for PC, Quest &amp; iOS:</strong>
          <span data-i18n="bannerUniversalMid1">Play</span>
          <strong data-i18n="bannerUniversalSources">YouTube VOD/Live &amp; Twitch Livestreams</strong>
          <span data-i18n="bannerUniversalMid2">and media server content directly in your VRChat room with 1 click — no local</span>
          <code>yt-dlp</code>
          <span data-i18n="bannerUniversalTail">needed on PC or headset.</span>
        </div>
      </div>

      <div id="roomBoundBanner" class="room-banner hidden">
        <span><span data-i18n="roomBoundPrefix">QR Remote active: connected to</span> <strong id="roomBoundLabel">Room 01</strong></span>
        <span id="roomBoundHint" data-i18n="roomBoundHint">Results arrive directly in your VRChat instance within seconds.</span>
      </div>

      <div id="sharedLinkBanner" class="shared-banner hidden" role="status">
        <div class="shared-banner-info">
          <span class="pill play-now" data-i18n="sharedLinkReadyBadge">Shared Link Ready</span>
          <strong id="sharedLinkPreview"></strong>
        </div>
        <div class="shared-banner-actions">
          <button id="sharedPlayNowBtn" type="button" class="play-now sm">Play Now in Room 01</button>
          <button id="sharedQueueBtn" type="button" class="primary sm">+ Queue in Room 01</button>
          <button id="sharedDismissBtn" type="button" class="sec sm queue-act-btn" aria-label="Dismiss shared link" data-i18n-aria="btnDismissSharedAria">&times;</button>
        </div>
      </div>

      <div class="remote-workspace">
        <aside class="remote-room-col">
          <div id="portalPushToast" class="portal-push-toast hidden" role="status" aria-live="polite">
            <span id="portalPushToastText"></span>
            <button id="portalPushToastCloseBtn" type="button" class="sec sm" aria-label="Dismiss">&times;</button>
          </div>
          <div id="roomMaintenanceBanner" class="maintenance-banner hidden" role="status" aria-live="polite">
            <div class="maintenance-banner-title">
              <span class="maintenance-banner-badge" data-i18n="roomMaintenanceBadge">MAINTENANCE</span>
              <span id="roomMaintenanceTitleText" data-i18n="roomMaintenanceTitle">Scheduled Maintenance</span>
            </div>
            <div id="roomMaintenanceMessageText" class="maintenance-banner-message"></div>
            <div id="roomMaintenanceReconnectText" class="maintenance-banner-reconnect hidden"></div>
          </div>
          <div class="card">
            <div id="roomsDisabledNotice" class="msg err hidden" data-i18n="roomsDisabledNotice">Web Remote rooms are currently disabled by the administrator.</div>
            <div id="roomShutdownBanner" class="shutdown-banner hidden" role="alert">
              <div class="shutdown-banner-title" data-i18n="roomShutdownTitle">Creator Lockdown Active</div>
              <div id="roomShutdownReasonText" class="shutdown-banner-reason"></div>
            </div>

            <div class="room-status-strip">
              <span id="roomLivePill" class="live-pill offline">No world connected</span>
              <span id="roomShutdownBadge" class="room-label-tag room-shutdown-badge hidden" data-i18n="roomShutdownBadge">LOCKDOWN</span>
              <span id="roomPanicBadge" class="room-label-tag room-panic-badge hidden" data-i18n="roomPanicBadge">Panic Lockdown</span>
              <span id="roomLabelTag" class="room-label-tag hidden"></span>
              <span id="roomHostBadge" class="room-label-tag room-host-badge hidden" data-i18n="roomHostModeBadge">Host Mode</span>
              <span id="roomEventSyncBadge" class="room-label-tag room-sync-badge hidden" data-i18n="roomEventSyncBadge">Event-Sync</span>
              <span id="roomUpvoteBadge" class="room-label-tag room-upvote-badge hidden" data-i18n="roomUpvoteBadge">Upvote Queue</span>
              <span id="roomAutoDjBadge" class="room-label-tag room-autodj-badge hidden"></span>
            </div>

            <div class="row-3">
              <div>
                <label for="roomNumberInput" data-i18n="roomTargetLabel">Target room in VRChat (Room 01&ndash;512)</label>
                <div class="room-picker">
                  <button id="roomPrevBtn" type="button" class="sec sm" aria-label="Previous room" data-i18n-aria="roomPrevAria">&lt;</button>
                  <input id="roomNumberInput" type="number" inputmode="numeric" min="1" max="512" value="1" aria-label="Room number 1 to 512" data-i18n-aria="roomNumberAria" />
                  <button id="roomNextBtn" type="button" class="sec sm" aria-label="Next room" data-i18n-aria="roomNextAria">&gt;</button>
                </div>
              </div>
              <div>
                <label for="roomPin" data-i18n="roomPinLabel">Room PIN (optional, 4 digits)</label>
                <div class="pin-group">
                  <input id="roomPin" type="password" inputmode="numeric" maxlength="4" pattern="[0-9]{0,4}" placeholder="e.g. 1234" data-i18n-placeholder="roomPinPlaceholder" autocomplete="off" />
                  <button id="setPinBtn" type="button" class="sec sm" title="Enter 4 digits to lock, leave empty to remove" data-i18n-title="setPinTitle" data-i18n="setPinBtn">Set / Remove PIN</button>
                </div>
              </div>
              <div>
                <label for="roomLabelInput" data-i18n="roomLabelFieldLabel">Room label (optional)</label>
                <div class="label-group">
                  <input id="roomLabelInput" type="text" maxlength="60" placeholder="e.g. Movie Night · Club" data-i18n-placeholder="roomLabelPlaceholder" autocomplete="off" />
                  <button id="saveRoomLabelBtn" type="button" class="sec sm" data-i18n="saveRoomLabelBtn">Save</button>
                </div>
              </div>
              <div>
                <label for="singerNameInput" data-i18n="singerNameLabel">Your Name / Singer (optional)</label>
                <input id="singerNameInput" type="text" maxlength="40" placeholder="e.g. Alice" data-i18n-placeholder="singerNamePlaceholder" autocomplete="nickname" />
              </div>
              <div class="room-action-row">
                <button id="refreshRoomBtn" type="button" class="sec sm" data-i18n="refreshRoomBtn">Refresh Room</button>
                <button id="clearRoomBtn" type="button" class="sec danger sm" disabled data-i18n="clearRoomBtn">Clear Queue</button>
              </div>
            </div>
            <div id="pinRequiredNote" class="pin-note hidden" data-i18n="pinRequiredNote">This room requires a 4-digit PIN from the in-world panel.</div>
            <div id="pinActionMsg" class="msg hidden" aria-live="polite"></div>

            <div id="roomPushBox" class="room-push-box">
              <div class="room-push-head">
                <span class="room-push-title" data-i18n="roomPushTitle">Lobby Push Notification (All Players)</span>
                <span id="roomPushSeqBadge" class="pill studio-layout-pill hidden"></span>
              </div>
              <div class="room-push-hint" data-i18n="roomPushHint">Appears on every player's VR HUD, screens &amp; plays a chime in this lobby.</div>
              <div class="label-group">
                <input id="roomPushInput" type="text" maxlength="120" placeholder="e.g. DJ set starts in 5 minutes!" data-i18n-placeholder="roomPushPlaceholder" autocomplete="off" />
                <button id="roomPushBtn" type="button" class="primary sm" data-i18n="roomPushBtn">Send Push</button>
              </div>
              <div class="room-push-presets">
                <button type="button" class="room-push-chip" data-push-preset-idx="0" data-i18n="roomPushPreset0">Show starts in 5 min!</button>
                <button type="button" class="room-push-chip" data-push-preset-idx="1" data-i18n="roomPushPreset1">Short break (5 min)</button>
                <button type="button" class="room-push-chip" data-push-preset-idx="2" data-i18n="roomPushPreset2">New DJ live on stage!</button>
              </div>
              <div id="roomPushLastBar" class="mod-last-broadcast hidden"></div>
              <div id="roomPushMsg" class="msg hidden" aria-live="polite"></div>
            </div>

            <details id="hostControlsWrap" class="host-controls">
              <summary data-i18n="hostControlsHeading">Host &amp; Event Controls</summary>
              <div class="host-controls-body">
                <label class="check-row" for="hostOnlyToggle">
                  <input id="hostOnlyToggle" type="checkbox" />
                  <span data-i18n="hostOnlyLabel">Host-Only Control (guests can queue only; requires Room PIN)</span>
                </label>
                <div class="host-limit-row">
                  <label for="guestMaxInput" data-i18n="guestMaxLabel">Guest Queue Limit (1&ndash;16)</label>
                  <input id="guestMaxInput" type="number" inputmode="numeric" min="1" max="16" value="2" />
                </div>
                <label class="check-row" for="eventSyncToggle">
                  <input id="eventSyncToggle" type="checkbox" />
                  <span data-i18n="eventSyncLabel">Watch-Party Event-Sync (syncs all VRChat instances)</span>
                </label>
                <label class="check-row" for="upvoteQueueToggle">
                  <input id="upvoteQueueToggle" type="checkbox" />
                  <span data-i18n="upvoteQueueLabel">Democratic Upvote Queue (guests vote upcoming tracks up)</span>
                </label>
                <button id="saveHostPolicyBtn" type="button" class="sec sm" data-i18n="saveHostPolicyBtn">Save Host &amp; Event Settings</button>
                <div id="roomAutoDjWrap" class="room-autodj-wrap">
                  <div class="room-branding-head">
                    <span class="room-branding-title" data-i18n="roomAutoDjHeading">24/7 Auto-DJ</span>
                    <span id="roomAutoDjStatePill" class="pill">STANDBY</span>
                  </div>
                  <div>
                    <label for="roomAutoDjModeSelect" data-i18n="roomAutoDjModeLabel">Auto-DJ mode</label>
                    <select id="roomAutoDjModeSelect" aria-label="Auto-DJ mode" data-i18n-aria="roomAutoDjModeLabel">
                      <option value="global" data-i18n="roomAutoDjOptGlobal">Global Default (Server)</option>
                      <option value="custom" data-i18n="roomAutoDjOptCustom">Custom Station / Stream</option>
                      <option value="off" data-i18n="roomAutoDjOptOff">Off (Disabled for this room)</option>
                    </select>
                  </div>
                  <div>
                    <label for="roomAutoDjPresetSelect" data-i18n="roomAutoDjPresetLabel">Quick Radio Preset</label>
                    <select id="roomAutoDjPresetSelect" aria-label="Quick Radio Preset" data-i18n-aria="roomAutoDjPresetLabel">
                      <option value="" data-i18n="roomAutoDjPresetPlaceholder">Choose a 24/7 radio preset&hellip;</option>
                    </select>
                  </div>
                  <div id="roomAutoDjCustomFields" class="room-autodj-custom-fields hidden">
                    <div>
                      <label for="roomAutoDjUrlInput" data-i18n="roomAutoDjUrlLabel">Custom stream URL</label>
                      <input id="roomAutoDjUrlInput" type="url" maxlength="2048" placeholder="https://stream.example.com/radio.mp3" data-i18n-placeholder="roomAutoDjUrlPlaceholder" autocomplete="off" />
                    </div>
                    <div>
                      <label for="roomAutoDjTitleInput" data-i18n="roomAutoDjTitleLabel">Station / track title</label>
                      <input id="roomAutoDjTitleInput" type="text" maxlength="160" placeholder="e.g. Nightride FM" data-i18n-placeholder="roomAutoDjTitlePlaceholder" autocomplete="off" />
                    </div>
                  </div>
                  <div class="room-branding-actions">
                    <button id="roomAutoDjSaveBtn" type="button" class="primary sm" data-i18n="roomAutoDjSaveBtn">Save &amp; Start Auto-DJ</button>
                    <button id="roomAutoDjOffBtn" type="button" class="sec danger sm" data-i18n="roomAutoDjOffBtn">Turn Off</button>
                  </div>
                  <div id="roomAutoDjMsg" class="msg hidden" aria-live="polite"></div>
                </div>
                <div id="roomBrandingWrap" class="room-branding-wrap">
                  <div class="room-branding-head">
                    <span class="room-branding-title" data-i18n="roomBrandingHeading">Event Studio (60s Branding)</span>
                    <span class="room-branding-badges">
                      <span id="studioLayoutBadge" class="pill studio-layout-pill hidden">Atlas 2048</span>
                      <span id="roomBrandingBadge" class="pill">Global</span>
                    </span>
                  </div>
                  <div>
                    <label for="roomBrandingModeSelect" data-i18n="roomBrandingModeLabel">Idle screen mode</label>
                    <select id="roomBrandingModeSelect" aria-label="Idle screen mode" data-i18n-aria="roomBrandingModeLabel">
                      <option value="global" data-i18n="roomBrandingOptGlobal">Global (Server Default)</option>
                      <option value="custom" data-i18n="roomBrandingOptCustom">Room Custom Poster</option>
                      <option value="none" data-i18n="roomBrandingOptNone">Hidden (Blank Idle Screen)</option>
                    </select>
                  </div>
                  <div id="roomBrandingPreviewBox" class="room-branding-preview">
                    <img id="roomBrandingPreviewImg" class="room-branding-preview-img hidden" alt="" />
                    <span id="roomBrandingPreviewEmpty" class="room-branding-preview-empty"></span>
                  </div>
                  <div id="studioLiveThemeBar" class="studio-live-bar hidden">
                    <div class="studio-live-bar-top">
                      <span id="studioLiveTitleText" class="studio-live-title"></span>
                      <span id="studioLiveVenuePill" class="pill studio-live-venue"></span>
                    </div>
                    <div id="studioLiveTickerText" class="studio-live-ticker hidden"></div>
                  </div>
                  <div id="studioAtlasWrap">
                    <span class="studio-subhead" data-i18n="studioAtlasHeading">Stage Atlas (Logo · Poster · Banner)</span>
                    <div id="studioAtlasGrid" class="studio-atlas-grid">
                      <div id="studioTileLogo" class="studio-tile" data-slot="logo">
                        <div class="studio-tile-top">
                          <span class="studio-tile-label" data-i18n="studioSlotLogo">Logo</span>
                          <button id="studioClearLogoBtn" type="button" class="studio-tile-clear hidden" data-slot="logo" title="Clear image slot" data-i18n-title="studioClearSlotTitle" aria-label="Clear logo slot" data-i18n-aria="studioClearLogoAria">&times;</button>
                        </div>
                        <label for="studioFileLogo" class="studio-tile-drop">
                          <img id="studioPreviewLogo" class="studio-tile-img hidden" alt="" />
                          <span id="studioEmptyLogo" class="studio-tile-empty" data-i18n="studioSlotLogoHint">PNG / JPG</span>
                        </label>
                        <input id="studioFileLogo" type="file" accept="image/png,image/jpeg" class="studio-tile-file" aria-label="Choose Logo image" data-i18n-aria="studioSlotLogoAria" />
                      </div>
                      <div id="studioTilePoster" class="studio-tile" data-slot="poster">
                        <div class="studio-tile-top">
                          <span class="studio-tile-label" data-i18n="studioSlotPoster">Poster</span>
                          <button id="studioClearPosterBtn" type="button" class="studio-tile-clear hidden" data-slot="poster" title="Clear image slot" data-i18n-title="studioClearSlotTitle" aria-label="Clear poster slot" data-i18n-aria="studioClearPosterAria">&times;</button>
                        </div>
                        <label for="studioFilePoster" class="studio-tile-drop">
                          <img id="studioPreviewPoster" class="studio-tile-img hidden" alt="" />
                          <span id="studioEmptyPoster" class="studio-tile-empty" data-i18n="studioSlotPosterHint">1:1 / 16:9</span>
                        </label>
                        <input id="studioFilePoster" type="file" accept="image/png,image/jpeg" class="studio-tile-file" aria-label="Choose Poster image" data-i18n-aria="studioSlotPosterAria" />
                      </div>
                      <div id="studioTileBanner" class="studio-tile" data-slot="banner">
                        <div class="studio-tile-top">
                          <span class="studio-tile-label" data-i18n="studioSlotBanner">Stage Banner</span>
                          <button id="studioClearBannerBtn" type="button" class="studio-tile-clear hidden" data-slot="banner" title="Clear image slot" data-i18n-title="studioClearSlotTitle" aria-label="Clear stage banner slot" data-i18n-aria="studioClearBannerAria">&times;</button>
                        </div>
                        <label for="studioFileBanner" class="studio-tile-drop">
                          <img id="studioPreviewBanner" class="studio-tile-img hidden" alt="" />
                          <span id="studioEmptyBanner" class="studio-tile-empty" data-i18n="studioSlotBannerHint">2:1 Banner</span>
                        </label>
                        <input id="studioFileBanner" type="file" accept="image/png,image/jpeg" class="studio-tile-file" aria-label="Choose Stage Banner image" data-i18n-aria="studioSlotBannerAria" />
                      </div>
                    </div>
                  </div>
                  <div id="studioVenueSection">
                    <span class="studio-subhead" data-i18n="studioVenueModeLabel">Venue Mode</span>
                    <div id="studioVenueChips" class="studio-chips" role="group" aria-label="Venue Mode" data-i18n-aria="studioVenueModeLabel">
                      <button type="button" class="chip studio-venue-chip active" data-venue-mode="default" aria-pressed="true" data-i18n="venueModeDefault">Default</button>
                      <button type="button" class="chip studio-venue-chip" data-venue-mode="club" aria-pressed="false" data-i18n="venueModeClub">Club</button>
                      <button type="button" class="chip studio-venue-chip" data-venue-mode="bar" aria-pressed="false" data-i18n="venueModeBar">Bar</button>
                      <button type="button" class="chip studio-venue-chip" data-venue-mode="cinema" aria-pressed="false" data-i18n="venueModeCinema">Cinema</button>
                      <button type="button" class="chip studio-venue-chip" data-venue-mode="karaoke" aria-pressed="false" data-i18n="venueModeKaraoke">Karaoke</button>
                      <button type="button" class="chip studio-venue-chip" data-venue-mode="panel" aria-pressed="false" data-i18n="venueModePanel">Panel</button>
                      <button type="button" class="chip studio-venue-chip" data-venue-mode="expo" aria-pressed="false" data-i18n="venueModeExpo">Expo</button>
                    </div>
                  </div>
                  <div id="studioColorSection">
                    <span class="studio-subhead" data-i18n="studioColorsLabel">Brand Colors &amp; Palettes</span>
                    <div class="studio-color-row">
                      <label class="studio-color-picker" for="studioColorAInput">
                        <span data-i18n="studioColorALabel">Color A</span>
                        <span class="studio-color-ctrl">
                          <input id="studioColorAInput" type="color" value="#00E5FF" />
                          <code id="studioColorAHex">Auto</code>
                        </span>
                      </label>
                      <label class="studio-color-picker" for="studioColorBInput">
                        <span data-i18n="studioColorBLabel">Color B</span>
                        <span class="studio-color-ctrl">
                          <input id="studioColorBInput" type="color" value="#FF1FAD" />
                          <code id="studioColorBHex">Auto</code>
                        </span>
                      </label>
                      <button id="studioClearColorsBtn" type="button" class="sec sm studio-clear-colors-btn" title="Reset brand colors to automatic" data-i18n-title="studioClearColorsTitle" data-i18n="studioClearColorsBtn">Auto</button>
                    </div>
                    <div id="studioPaletteChips" class="studio-palette-row">
                      <button type="button" class="studio-palette-btn" data-color-a="#00E5FF" data-color-b="#FF1FAD">
                        <span class="studio-swatch-pair" aria-hidden="true"><span class="studio-swatch sw-cyber-a"></span><span class="studio-swatch sw-cyber-b"></span></span>
                        <span data-i18n="paletteCyberNeon">Cyber Neon</span>
                      </button>
                      <button type="button" class="studio-palette-btn" data-color-a="#F59E0B" data-color-b="#FDE68A">
                        <span class="studio-swatch-pair" aria-hidden="true"><span class="studio-swatch sw-gala-a"></span><span class="studio-swatch sw-gala-b"></span></span>
                        <span data-i18n="paletteGoldGala">Gold Gala</span>
                      </button>
                      <button type="button" class="studio-palette-btn" data-color-a="#10B981" data-color-b="#06B6D4">
                        <span class="studio-swatch-pair" aria-hidden="true"><span class="studio-swatch sw-emerald-a"></span><span class="studio-swatch sw-emerald-b"></span></span>
                        <span data-i18n="paletteClubEmerald">Club Emerald</span>
                      </button>
                      <button type="button" class="studio-palette-btn" data-color-a="#E11D48" data-color-b="#F59E0B">
                        <span class="studio-swatch-pair" aria-hidden="true"><span class="studio-swatch sw-crimson-a"></span><span class="studio-swatch sw-crimson-b"></span></span>
                        <span data-i18n="paletteCrimsonTheater">Crimson Theater</span>
                      </button>
                      <button type="button" class="studio-palette-btn" data-color-a="#38BDF8" data-color-b="#A855F7">
                        <span class="studio-swatch-pair" aria-hidden="true"><span class="studio-swatch sw-arctic-a"></span><span class="studio-swatch sw-arctic-b"></span></span>
                        <span data-i18n="paletteArcticHolo">Arctic Holo</span>
                      </button>
                    </div>
                  </div>
                  <div class="studio-text-fields">
                    <div>
                      <label for="studioEventTitleInput" data-i18n="studioEventTitleLabel">Event Title (max 80)</label>
                      <input id="studioEventTitleInput" type="text" maxlength="80" placeholder="e.g. Midnight Rooftop Party" data-i18n-placeholder="studioEventTitlePlaceholder" autocomplete="off" />
                    </div>
                    <div>
                      <label for="studioEventTickerInput" data-i18n="studioEventTickerLabel">Live Ticker (max 160)</label>
                      <input id="studioEventTickerInput" type="text" maxlength="160" placeholder="e.g. DJ Sets 22:00 UTC · Song requests open!" data-i18n-placeholder="studioEventTickerPlaceholder" autocomplete="off" />
                    </div>
                  </div>
                  <div class="studio-actions-grid">
                    <button id="studioSaveThemeBtn" type="button" class="primary sm" data-i18n="studioSaveThemeBtn">Instant Theme Save</button>
                    <button id="studioApplyAtlasBtn" type="button" class="sec sm" data-i18n="studioApplyAtlasBtn">Apply Studio Atlas &amp; Theme</button>
                  </div>
                  <div class="studio-reset-row">
                    <button id="roomBrandingResetBtn" type="button" class="sec sm studio-reset-btn" data-i18n="roomBrandingResetBtn">Reset to Global</button>
                  </div>
                  <details id="roomBrandingLegacyWrap" class="studio-legacy-wrap">
                    <summary data-i18n="studioLegacySummary">Single Poster Quick Upload (Legacy)</summary>
                    <div class="studio-legacy-body">
                      <label for="roomBrandingFileInput" data-i18n="roomBrandingFileLabel">Room poster image (PNG / JPEG, max. 2 MB)</label>
                      <input id="roomBrandingFileInput" type="file" accept="image/png,image/jpeg" class="room-branding-file" />
                      <button id="roomBrandingUploadBtn" type="button" class="sec sm" data-i18n="roomBrandingUploadBtn">Upload Room Poster</button>
                    </div>
                  </details>
                  <div id="roomBrandingPinNote" class="pin-note hidden"></div>
                  <div id="roomBrandingMsg" class="msg hidden" aria-live="polite"></div>
                </div>
              </div>
            </details>

            <details id="roomDisplayStudioWrap" class="host-controls">
              <summary>
                <span data-i18n="roomDisplayHeading">Room Display &amp; Show Controls</span>
                <span id="roomDisplaySeqBadge" class="pill studio-layout-pill hidden"></span>
              </summary>
              <div class="host-controls-body">
                <div>
                  <span class="studio-subhead" data-i18n="displayVisLabel">Visualizer Style</span>
                  <div id="displayVisChips" class="studio-chips" role="group" aria-label="Visualizer Style" data-i18n-aria="displayVisLabel">
                    <button type="button" class="chip studio-venue-chip active" data-display-field="visualizerMode" data-display-val="inherit" aria-pressed="true" data-i18n="displayOptInherit">Keep In-World</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="visualizerMode" data-display-val="spectrum" aria-pressed="false" data-i18n="displayVisSpectrum">Spectrum</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="visualizerMode" data-display-val="radial" aria-pressed="false" data-i18n="displayVisRadial">Radial</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="visualizerMode" data-display-val="wave" aria-pressed="false" data-i18n="displayVisWave">Wave</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="visualizerMode" data-display-val="synthwave" aria-pressed="false" data-i18n="displayVisSynthwave">Synthwave</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="visualizerMode" data-display-val="plasma" aria-pressed="false" data-i18n="displayVisPlasma">Plasma</button>
                  </div>
                </div>
                <div>
                  <span class="studio-subhead" data-i18n="displayLightshowLabel">Club Lightshow DMX</span>
                  <div id="displayLightshowChips" class="studio-chips" role="group" aria-label="Club Lightshow DMX" data-i18n-aria="displayLightshowLabel">
                    <button type="button" class="chip studio-venue-chip active" data-display-field="lightshowPreset" data-display-val="inherit" aria-pressed="true" data-i18n="displayOptInherit">Keep In-World</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="lightshowPreset" data-display-val="auto" aria-pressed="false" data-i18n="displayLightAuto">Auto</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="lightshowPreset" data-display-val="rave" aria-pressed="false" data-i18n="displayLightRave">Rave</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="lightshowPreset" data-display-val="laser" aria-pressed="false" data-i18n="displayLightLaser">Laser</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="lightshowPreset" data-display-val="chill" aria-pressed="false" data-i18n="displayLightChill">Chill</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="lightshowPreset" data-display-val="strobe" aria-pressed="false" data-i18n="displayLightStrobe">Strobe</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="lightshowPreset" data-display-val="off" aria-pressed="false" data-i18n="displayLightOff">Off</button>
                  </div>
                </div>
                <div>
                  <span class="studio-subhead" data-i18n="displayAmbilightLabel">Screen Ambilight</span>
                  <div id="displayAmbilightChips" class="studio-chips" role="group" aria-label="Screen Ambilight" data-i18n-aria="displayAmbilightLabel">
                    <button type="button" class="chip studio-venue-chip active" data-display-field="ambilightPreset" data-display-val="inherit" aria-pressed="true" data-i18n="displayOptInherit">Keep In-World</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="ambilightPreset" data-display-val="off" aria-pressed="false" data-i18n="displayAmbiOff">Off</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="ambilightPreset" data-display-val="subtle" aria-pressed="false" data-i18n="displayAmbiSubtle">Subtle</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="ambilightPreset" data-display-val="vivid" aria-pressed="false" data-i18n="displayAmbiVivid">Vivid</button>
                  </div>
                </div>
                <div>
                  <span class="studio-subhead" data-i18n="displayStereoLabel">3D Stereo Mode</span>
                  <div id="displayStereoChips" class="studio-chips" role="group" aria-label="3D Stereo Mode" data-i18n-aria="displayStereoLabel">
                    <button type="button" class="chip studio-venue-chip active" data-display-field="stereoMode" data-display-val="inherit" aria-pressed="true" data-i18n="displayOptInherit">Keep In-World</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="stereoMode" data-display-val="2d" aria-pressed="false" data-i18n="displayStereo2d">2D</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="stereoMode" data-display-val="sbs" aria-pressed="false" data-i18n="displayStereoSbs">SBS</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="stereoMode" data-display-val="over_under" aria-pressed="false" data-i18n="displayStereoOu">Over-Under</button>
                  </div>
                </div>
                <div>
                  <span class="studio-subhead" data-i18n="displayAspectLabel">Aspect Ratio</span>
                  <div id="displayAspectChips" class="studio-chips" role="group" aria-label="Aspect Ratio" data-i18n-aria="displayAspectLabel">
                    <button type="button" class="chip studio-venue-chip active" data-display-field="aspectMode" data-display-val="inherit" aria-pressed="true" data-i18n="displayOptInherit">Keep In-World</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="aspectMode" data-display-val="auto" aria-pressed="false" data-i18n="displayAspectAuto">Auto</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="aspectMode" data-display-val="16:9" aria-pressed="false">16:9</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="aspectMode" data-display-val="21:9" aria-pressed="false">21:9</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="aspectMode" data-display-val="4:3" aria-pressed="false">4:3</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="aspectMode" data-display-val="9:16" aria-pressed="false">9:16</button>
                    <button type="button" class="chip studio-venue-chip" data-display-field="aspectMode" data-display-val="fill" aria-pressed="false" data-i18n="displayAspectFill">Fill</button>
                  </div>
                </div>
                <div class="studio-reset-row">
                  <button id="roomDisplayResetBtn" type="button" class="sec sm studio-reset-btn" data-i18n="roomDisplayResetBtn">Reset All to In-World</button>
                </div>
                <div id="roomDisplayPinNote" class="pin-note hidden"></div>
                <div id="roomDisplayMsg" class="msg hidden" aria-live="polite"></div>
              </div>
            </details>

            <details id="roomModerationWrap" class="host-controls">
              <summary>
                <span data-i18n="roomModHeading">Event Moderation &amp; Group Rights</span>
                <span id="roomModSeqBadge" class="pill studio-layout-pill hidden"></span>
              </summary>
              <div class="host-controls-body">
                <div class="mod-meta-strip">
                  <span id="roomModMatchBadge" class="pill">Hash</span>
                  <span id="roomModRosterCountBadge" class="pill hidden"></span>
                </div>
                <div>
                  <label for="modGroupControlSelect" data-i18n="modGroupControlLabel">Group Control Rights</label>
                  <select id="modGroupControlSelect" aria-label="Group Control Rights" data-i18n-aria="modGroupControlLabel">
                    <option value="inherit" data-i18n="modOptInherit">Inherit</option>
                    <option value="open" data-i18n="modGroupOpen">Everyone</option>
                    <option value="staff_only" data-i18n="modGroupStaffOnly">Staff Only</option>
                    <option value="lead_only" data-i18n="modGroupLeadOnly">Lead Staff Only</option>
                  </select>
                </div>
                <div class="mod-toggles-grid">
                  <div>
                    <label for="modSpawnProtectionSelect" data-i18n="modSpawnProtectionLabel">Spawn Protection</label>
                    <select id="modSpawnProtectionSelect" aria-label="Spawn Protection" data-i18n-aria="modSpawnProtectionLabel">
                      <option value="inherit" data-i18n="modOptInherit">Inherit</option>
                      <option value="on" data-i18n="modOptOn">ON</option>
                      <option value="off" data-i18n="modOptOff">OFF</option>
                    </select>
                  </div>
                  <div>
                    <label for="modControlBoothSelect" data-i18n="modControlBoothLabel">Control Booth Lock</label>
                    <select id="modControlBoothSelect" aria-label="Control Booth Lock" data-i18n-aria="modControlBoothLabel">
                      <option value="inherit" data-i18n="modOptInherit">Inherit</option>
                      <option value="on" data-i18n="modOptOn">ON</option>
                      <option value="off" data-i18n="modOptOff">OFF</option>
                    </select>
                  </div>
                  <div>
                    <label for="modPanicLockdownSelect" data-i18n="modPanicLockdownLabel">Panic Lockdown</label>
                    <select id="modPanicLockdownSelect" aria-label="Panic Lockdown" data-i18n-aria="modPanicLockdownLabel">
                      <option value="inherit" data-i18n="modOptInherit">Inherit</option>
                      <option value="on" data-i18n="modOptOn">ON</option>
                      <option value="off" data-i18n="modOptOff">OFF</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label for="modStaffInput" data-i18n="modStaffListLabel">Event Staff / Mods (1 DisplayName per line)</label>
                  <textarea id="modStaffInput" rows="3" maxlength="2048" placeholder="One VRChat DisplayName per line" data-i18n-placeholder="modNamesPlaceholder" autocomplete="off"></textarea>
                </div>
                <div>
                  <label for="modVipInput" data-i18n="modVipListLabel">VIP / DJ Guest List (1 DisplayName per line)</label>
                  <textarea id="modVipInput" rows="3" maxlength="2048" placeholder="One VRChat DisplayName per line" data-i18n-placeholder="modNamesPlaceholder" autocomplete="off"></textarea>
                </div>
                <div>
                  <label for="modBlockedInput" data-i18n="modBlockedListLabel">Room Blocklist (1 DisplayName per line)</label>
                  <textarea id="modBlockedInput" rows="3" maxlength="2048" placeholder="One VRChat DisplayName per line" data-i18n-placeholder="modNamesPlaceholder" autocomplete="off"></textarea>
                </div>
                <div class="mod-broadcast-wrap">
                  <label for="modBroadcastInput" data-i18n="modBroadcastLabel">Live World Broadcast (max 120 chars)</label>
                  <div class="label-group">
                    <input id="modBroadcastInput" type="text" maxlength="120" placeholder="e.g. DJ Set starts in 5 minutes!" data-i18n-placeholder="modBroadcastPlaceholder" autocomplete="off" />
                    <button id="modBroadcastBtn" type="button" class="primary sm" data-i18n="modBroadcastBtn">Send</button>
                  </div>
                  <div id="modLastBroadcastBar" class="mod-last-broadcast hidden"></div>
                </div>
                <div class="studio-actions-grid">
                  <button id="modSaveBtn" type="button" class="primary sm" data-i18n="modSaveBtn">Save Moderation</button>
                  <button id="modResetBtn" type="button" class="sec danger sm" data-i18n="modResetBtn">Reset Moderation</button>
                </div>
                <div id="modPinNote" class="pin-note hidden"></div>
                <div id="modMsg" class="msg hidden" aria-live="polite"></div>
              </div>
            </details>

            <div class="room-queue">
              <div class="room-queue-head">
                <span id="roomStatusText">Checking room status&hellip;</span>
                <span id="roomRevText"></span>
              </div>
              <div id="roomQueueItems" class="queue-chips"></div>
            </div>
          </div>
        </aside>

        <div class="remote-search-col">
          <div id="liveChannelsCard" class="card live-channels-card hidden">
            <div class="live-channels-head">
              <div class="card-title-row">
                <span class="pill live-on-air" aria-hidden="true">LIVE</span>
                <h2 data-i18n="liveChannelsHeading">Live DJ Channels</h2>
              </div>
              <button id="refreshLiveChannelsBtn" type="button" class="sec sm" data-i18n="liveChannelsRefreshBtn">Refresh</button>
            </div>
            <div id="liveChannelsList" class="live-channels-strip"></div>
          </div>

          <div class="card">
            <div class="card-head">
              <div class="card-title-row">
                <span class="card-icon" aria-hidden="true">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
                </span>
                <h2 data-i18n="liveSearchHeading">Live Search (Media Server, YouTube &amp; Twitch)</h2>
              </div>
            </div>
            <p class="sub" data-i18n="liveSearchDesc">Search connected Jellyfin/catalog libraries, YouTube and Twitch livestreams (channel name or twitch.tv/channel) directly from your phone or PC, and play results immediately in the selected VRChat room or add them to the queue.</p>

            <div id="searchDisabledNotice" class="msg err hidden" data-i18n="searchDisabledNotice">Public live search is currently disabled by the administrator.</div>

            <form id="liveSearchForm">
              <div class="search-bar">
                <svg class="search-bar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
                <input id="liveQuery" type="search" maxlength="2048" placeholder="Title, YouTube, Twitch or paste RTSP / RTMP / SRT / .mpd / .ts / .m3u / .pls / webstream URL&hellip;" data-i18n-placeholder="liveQueryPlaceholder" autocomplete="off" />
                <button id="liveSearchBtn" type="submit" class="primary" data-i18n="searchBtn">Search</button>
              </div>
              <div class="chips" role="group" aria-label="Search filters" data-i18n-aria="filterChipsAria" id="filterChips">
                <button type="button" class="chip active" data-filter="all" aria-pressed="true" data-i18n="filterAll">All</button>
                <button type="button" class="chip" data-filter="movies" aria-pressed="false" data-i18n="filterMovies">Movies</button>
                <button type="button" class="chip" data-filter="series" aria-pressed="false" data-i18n="filterSeries">Series</button>
                <button type="button" class="chip" data-filter="music" aria-pressed="false" data-i18n="filterMusic">Music</button>
                <button type="button" class="chip" data-filter="youtube" aria-pressed="false" data-i18n="filterYoutube">YouTube</button>
                <button type="button" class="chip" data-filter="twitch" aria-pressed="false" data-i18n="filterTwitch">Twitch</button>
                <button type="button" class="chip" data-filter="soundcloud" aria-pressed="false" data-i18n="filterSoundcloud">SoundCloud</button>
                <button type="button" class="chip" data-filter="karaoke" aria-pressed="false" data-i18n="filterKaraoke">Karaoke</button>
                <button type="button" class="chip" data-filter="karamoe" aria-pressed="false" data-i18n="filterKaramoe">Karaoke Catalog (24k+)</button>
                <button type="button" class="chip" id="filterChipRadio" data-filter="radio" aria-pressed="false" data-i18n="filterRadio">Radio</button>
                <button type="button" class="chip" id="m3uImportToggleBtn" aria-expanded="false" data-i18n="btnM3uImportChip">M3U / IPTV</button>
              </div>
              <div class="chips" role="group" aria-label="Source test status filter" data-i18n-aria="statusFilterChipsAria" id="searchValidationChips">
                <button type="button" class="chip active" data-search-status="all" aria-pressed="true" data-i18n="statusFilterAll">All Statuses</button>
                <button type="button" class="chip" data-search-status="passed" aria-pressed="false" data-i18n="statusFilterPassed">Passed</button>
                <button type="button" class="chip" data-search-status="failed" aria-pressed="false" data-i18n="statusFilterFailed">Failed / Broken</button>
                <button type="button" class="chip" data-search-status="waiting" aria-pressed="false" data-i18n="statusFilterWaiting">Waiting</button>
              </div>
            </form>

            <div id="vocalReduceWrap" class="vocal-opt-bar hidden">
              <label class="check-row" for="vocalReduceToggle">
                <input id="vocalReduceToggle" type="checkbox" />
                <span data-i18n="vocalReduceLabel">Instrumental (Beta) &mdash; reduce vocals on audio/karaoke tracks</span>
              </label>
            </div>

            <div id="audioDspWrap" class="dsp-opt-bar hidden">
              <div class="dsp-controls-row">
                <span class="pill dsp-pitch" data-i18n="dspControlsLabel">Audio DSP</span>
                <div class="dsp-field">
                  <label for="dspPitchSelect" data-i18n="dspPitchLabel">Pitch</label>
                  <select id="dspPitchSelect" class="dsp-select">
                    <option value="-4">-4 st</option>
                    <option value="-3">-3 st</option>
                    <option value="-2">-2 st</option>
                    <option value="-1">-1 st</option>
                    <option value="0" selected>0 st</option>
                    <option value="1">+1 st</option>
                    <option value="2">+2 st</option>
                    <option value="3">+3 st</option>
                    <option value="4">+4 st</option>
                  </select>
                </div>
                <div class="dsp-field">
                  <label for="dspSpeedSelect" data-i18n="dspSpeedLabel">Speed</label>
                  <select id="dspSpeedSelect" class="dsp-select">
                    <option value="0.75">0.75x</option>
                    <option value="1" selected>1.0x</option>
                    <option value="1.25">1.25x</option>
                    <option value="1.5">1.5x</option>
                  </select>
                </div>
                <label class="check-row" for="dspNormalizeToggle">
                  <input id="dspNormalizeToggle" type="checkbox" />
                  <span data-i18n="dspNormalizeLabel">Loudness Norm</span>
                </label>
              </div>
            </div>

            <div id="directUrlBar" class="direct-bar hidden">
              <div class="direct-bar-text"><span id="directTwitchBadge" class="pill twitch hidden">TWITCH LIVE</span><span id="directSoundcloudBadge" class="pill soundcloud hidden">SOUNDCLOUD</span><span id="directSpotifyBadge" class="pill spotify hidden">SPOTIFY</span><span id="directRtspBadge" class="pill live hidden">RTSP</span><span id="directRtmpBadge" class="pill live hidden">RTMP</span><span id="directTsBadge" class="pill live hidden">TS</span><span id="directM3uBadge" class="pill m3u hidden">M3U</span><span id="directWebBadge" class="pill web hidden">WEB</span><span id="directPlaylistBadge" class="pill youtube hidden" data-i18n="pillPlaylist">PLAYLIST</span><span data-i18n="directUrlDetected">Direct URL detected:</span> <strong id="directUrlPreview"></strong></div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <button id="directSpotifyResolveBtn" type="button" class="play-now sm hidden" data-i18n="btnResolveSpotify">Resolve / Import Spotify</button>
                <button id="directPlaylistResolveBtn" type="button" class="play-now sm hidden" data-i18n="btnImportPlaylist">Import Playlist</button>
                <button id="directPlayNowBtn" type="button" class="play-now sm">Play Now in Room 01</button>
                <button id="directSendRoomBtn" type="button" class="primary sm">+ Queue</button>
                <button id="directAddCatalogBtn" type="button" class="sec sm" data-i18n="btnAddCatalog">+ Catalog</button>
              </div>
            </div>

            <div id="m3uImportPanel" class="m3u-import-panel hidden">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
                <strong data-i18n="m3uImportTitle">M3U / IPTV Playlist Import</strong>
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                  <input id="m3uFileInput" type="file" accept=".m3u,.m3u8,.pls,.xspf,.asx,audio/x-mpegurl,application/vnd.apple.mpegurl,audio/x-scpls,application/xspf+xml,video/x-ms-asf" class="hidden" />
                  <button id="m3uFileBtn" type="button" class="sec sm" data-i18n="btnUploadM3uFile">Upload .m3u / .pls / .xspf / .asx</button>
                  <button id="m3uResolveTextBtn" type="button" class="play-now sm" data-i18n="btnImportM3uText">Import Playlist</button>
                  <button id="m3uClearTextBtn" type="button" class="sec sm" data-i18n="btnClear">Clear</button>
                </div>
              </div>
              <p class="sub" style="margin:0 0 8px 0;" data-i18n="m3uImportDesc">Paste an #EXTM3U, .pls, .xspf, or .asx playlist or upload a local .m3u / .m3u8 / .pls / .xspf / .asx file to browse channels and send them to your VRChat room.</p>
              <textarea id="m3uTextInput" class="m3u-textarea" rows="4" placeholder="#EXTM3U&#10;#EXTINF:-1 group-title=&quot;Live&quot;,Channel 1&#10;https://example.com/live.m3u8" data-i18n-placeholder="m3uTextPlaceholder"></textarea>
            </div>

            <div id="remoteMsg" class="msg" aria-live="polite"></div>
            <div id="searchResults" class="results-grid"></div>
          </div>

          <div id="personalLibraryCard" class="card personal-lib-card">
            <details id="personalLibraryDetails">
              <summary class="personal-lib-summary">
                <span class="card-title-row">
                  <span class="card-icon emerald" aria-hidden="true">&#9733;</span>
                  <span class="personal-lib-summary-title" data-i18n="personalLibHeading">Favorites &amp; History</span>
                </span>
                <span id="personalLibSummaryCount" class="count-chip">0</span>
              </summary>
              <div class="personal-lib-body">
                <div class="personal-lib-bar">
                  <div class="personal-lib-tabs" role="tablist">
                    <button type="button" id="libTabFavs" class="chip active" aria-pressed="true" data-i18n="personalLibFavsTab">Favorites</button>
                    <button type="button" id="libTabHist" class="chip" aria-pressed="false" data-i18n="personalLibHistTab">Recent History</button>
                  </div>
                  <button type="button" id="clearHistoryBtn" class="sec danger sm hidden" data-i18n="btnClearHistory">Clear History</button>
                </div>
                <div id="personalLibList" class="personal-lib-list"></div>
              </div>
            </details>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 2: Dedicated 24/7 Web Radio Browser -->
    <section id="tabRadio" class="hidden" role="tabpanel">
      <div class="card">
        <div class="card-head">
          <div class="card-title-row">
            <span class="card-icon teal" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2" /><path d="M16.24 7.76a6 6 0 0 1 0 8.49" /><path d="M7.76 16.24a6 6 0 0 1 0-8.49" /><path d="M19.07 4.93a10 10 0 0 1 0 14.14" /><path d="M4.93 19.07a10 10 0 0 1 0-14.14" /></svg>
            </span>
            <h2 data-i18n="radioTabHeading">24/7 Web Radio</h2>
          </div>
          <div class="radio-head-badges">
            <span id="radioInWorldBadge" class="pill radio">In-World Playlists: 24 stations</span>
            <span id="radioValidationBadge" class="pill source-test source-test-waiting hidden"></span>
            <span id="radioTargetRoomBadge" class="room-label-tag">Target: Room 01</span>
          </div>
        </div>
        <p class="sub" data-i18n="radioTabDesc">Browse curated 24/7 HTTPS stations and 40,000+ live streams. Play immediately in your VRChat room with automatic AudioLink &amp; GPU Visualizer, or set any station as your room's 24/7 Auto-DJ.</p>

        <form id="radioSearchForm">
          <div class="search-bar">
            <svg class="search-bar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
            <input id="radioSearchInput" type="search" maxlength="120" placeholder="Search 40,000+ radio stations (station name, genre, city)&hellip;" data-i18n-placeholder="radioSearchPlaceholder" autocomplete="off" />
            <button id="radioSearchBtn" type="submit" class="primary" data-i18n="radioSearchBtn">Search</button>
          </div>
          <div class="chips" role="group" aria-label="Radio genre filters" data-i18n-aria="radioGenreChipsAria" id="radioGenreChips">
            <button type="button" class="chip active" data-radio-genre="top" aria-pressed="true" data-i18n="radioGenreTop">Top</button>
            <button type="button" class="chip" data-radio-genre="lofi" aria-pressed="false" data-i18n="radioGenreLofi">Lo-Fi</button>
            <button type="button" class="chip" data-radio-genre="synthwave" aria-pressed="false" data-i18n="radioGenreSynthwave">Synthwave</button>
            <button type="button" class="chip" data-radio-genre="edm" aria-pressed="false" data-i18n="radioGenreEdm">EDM / Club</button>
            <button type="button" class="chip" data-radio-genre="chillout" aria-pressed="false" data-i18n="radioGenreChillout">Chillout</button>
            <button type="button" class="chip" data-radio-genre="pop" aria-pressed="false" data-i18n="radioGenrePop">Pop</button>
            <button type="button" class="chip" data-radio-genre="rock" aria-pressed="false" data-i18n="radioGenreRock">Rock</button>
            <button type="button" class="chip" data-radio-genre="jazz" aria-pressed="false" data-i18n="radioGenreJazz">Jazz</button>
            <button type="button" class="chip" data-radio-genre="anime" aria-pressed="false" data-i18n="radioGenreAnime">Anime / J-Pop</button>
            <button type="button" class="chip" data-radio-genre="german" aria-pressed="false" data-i18n="radioGenreGerman">German</button>
          </div>
          <div class="chips" role="group" aria-label="Source test status filter" data-i18n-aria="statusFilterChipsAria" id="radioValidationChips">
            <button type="button" class="chip active" data-radio-status="all" aria-pressed="true" data-i18n="statusFilterAll">All Statuses</button>
            <button type="button" class="chip" data-radio-status="passed" aria-pressed="false" data-i18n="statusFilterPassed">Passed</button>
            <button type="button" class="chip" data-radio-status="failed" aria-pressed="false" data-i18n="statusFilterFailed">Failed / Broken</button>
            <button type="button" class="chip" data-radio-status="waiting" aria-pressed="false" data-i18n="statusFilterWaiting">Waiting</button>
          </div>
        </form>

        <div id="radioMsg" class="msg" aria-live="polite"></div>
        <div id="radioResults" class="results-grid"></div>
        <div id="radioPager" class="lists-pager hidden">
          <button type="button" id="radioPrevBtn" class="sec sm" data-i18n="listsPrevPage">&lsaquo; Prev</button>
          <span id="radioPageInfo" class="lists-page-info">Page 1 / 1</span>
          <button type="button" id="radioNextBtn" class="sec sm" data-i18n="listsNextPage">Next &rsaquo;</button>
        </div>
      </div>
    </section>

    <!-- TAB 3: Configured Server Catalogs Browser -->
    <section id="tabLists" class="hidden" role="tabpanel">
      <div class="card">
        <div class="card-head">
          <div class="card-title-row">
            <span class="card-icon" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="6" rx="1.5" /><rect x="3" y="14" width="18" height="6" rx="1.5" /><circle cx="7" cy="7" r="1" /><circle cx="7" cy="17" r="1" /></svg>
            </span>
            <h2 data-i18n="listsTabHeading">Server Catalogs</h2>
          </div>
          <div class="radio-head-badges">
            <span id="listsCountBadge" class="pill jellyfin">0 items</span>
            <span id="listsValidationBadge" class="pill source-test source-test-waiting hidden"></span>
            <span id="listsTargetRoomBadge" class="room-label-tag">Target: Room 01</span>
          </div>
        </div>
        <p class="sub" data-i18n="listsTabDesc">Browse all media catalogs configured on this server (Karaoke Mugen, IPTV/M3U, Movies, Audio &amp; Jellyfin/Plex/Subsonic) directly from your phone.</p>

        <form id="listsSearchForm">
          <div class="search-bar">
            <svg class="search-bar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
            <input id="listsSearchInput" type="search" maxlength="120" placeholder="Filter server catalogs (title, channel, genre)&hellip;" data-i18n-placeholder="listsSearchPlaceholder" autocomplete="off" />
            <button id="listsSearchBtn" type="submit" class="primary" data-i18n="listsSearchBtn">Filter</button>
            <button id="listsRefreshBtn" type="button" class="sec" data-i18n="listsRefreshBtn">Refresh</button>
          </div>
          <div class="chips" role="group" aria-label="Server catalog selector" data-i18n-aria="listsSourceChipsAria" id="listsSourceChips"></div>
          <div class="chips" role="group" aria-label="Source test status filter" data-i18n-aria="statusFilterChipsAria" id="listsValidationChips">
            <button type="button" class="chip active" data-list-status="all" aria-pressed="true" data-i18n="statusFilterAll">All Statuses</button>
            <button type="button" class="chip" data-list-status="passed" aria-pressed="false" data-i18n="statusFilterPassed">Passed</button>
            <button type="button" class="chip" data-list-status="failed" aria-pressed="false" data-i18n="statusFilterFailed">Failed / Broken</button>
            <button type="button" class="chip" data-list-status="waiting" aria-pressed="false" data-i18n="statusFilterWaiting">Waiting</button>
          </div>
        </form>

        <div id="listsMsg" class="msg" aria-live="polite"></div>
        <div id="listsResults" class="results-grid"></div>
        <div id="listsPager" class="lists-pager hidden">
          <button type="button" id="listsPrevBtn" class="sec sm" data-i18n="listsPrevPage">&lsaquo; Prev</button>
          <span id="listsPageInfo" class="lists-page-info">Page 1 / 1</span>
          <button type="button" id="listsNextBtn" class="sec sm" data-i18n="listsNextPage">Next &rsaquo;</button>
        </div>
      </div>
    </section>

    <!-- TAB 4: Community Catalog Submission & Live Browser -->
    <section id="tabCatalog" class="hidden" role="tabpanel">
      <div class="card">
        <div class="card-head">
          <div class="card-title-row">
            <span class="card-icon emerald" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" /></svg>
            </span>
            <h2 data-i18n="submitBtn">Add to Global Catalog</h2>
          </div>
        </div>
        <p class="sub"><span data-i18n="catalogDescBefore">Add YouTube videos &amp; livestreams, Twitch livestreams (twitch.tv/channel), audio (MP3/OGG/WAV/FLAC with automatic visualizer) or video URLs here. Submitted links immediately appear in the global catalog and can be played in all VRChat worlds with the VR-Video Player (PC, Quest &amp; iOS) under</span> <strong><span data-i18n="catalogPlaylistsLabel">Playlists</span> &rarr; <span id="plTitleSpan">Community (Global)</span></strong><span data-i18n="catalogDescAfter">.</span></p>

        <div id="disabledNotice" class="msg err hidden" data-i18n="catalogDisabledNotice">Public submissions are currently disabled by the administrator.</div>

        <form id="submitForm">
          <label for="subUrl" data-i18n="subUrlLabel">Media URL (YouTube, Twitch livestream, MP3, MP4 &hellip;) *</label>
          <input id="subUrl" type="text" inputmode="url" required placeholder="https://www.youtube.com/watch?v=... or twitch.tv/channel or https://.../song.mp3" data-i18n-placeholder="subUrlPlaceholder" autocomplete="off" />

          <div class="row">
            <div>
              <label for="subTitle" data-i18n="subTitleLabel">Title (optional — derived from URL if omitted)</label>
              <input id="subTitle" type="text" maxlength="120" placeholder="e.g. Lo-Fi Beats Mix" data-i18n-placeholder="subTitlePlaceholder" />
            </div>
            <div>
              <label for="subArtist" data-i18n="subArtistLabel">Artist / Channel (optional)</label>
              <input id="subArtist" type="text" maxlength="80" placeholder="e.g. Synthwave Radio" data-i18n-placeholder="subArtistPlaceholder" />
            </div>
          </div>

          <div class="row">
            <div>
              <label for="subMedia" data-i18n="subMediaLabel">Media type</label>
              <select id="subMedia">
                <option value="auto" data-i18n="mediaOptAuto">Auto detect</option>
                <option value="video" data-i18n="mediaOptVideo">Video</option>
                <option value="audio" data-i18n="mediaOptAudio">Audio only (Screen Visualizer)</option>
                <option value="live" data-i18n="mediaOptLive">Livestream</option>
              </select>
            </div>
            <div>
              <label for="subBy" data-i18n="subByLabel">Your name / nickname (optional)</label>
              <input id="subBy" type="text" maxlength="40" placeholder="VRChat Name" data-i18n-placeholder="subByPlaceholder" />
            </div>
          </div>

          <div id="passcodeWrap" class="hidden">
            <label for="subPasscode" data-i18n="subPasscodeLabel">Community passcode *</label>
            <input id="subPasscode" type="password" maxlength="128" placeholder="Passcode from server admin" data-i18n-placeholder="subPasscodePlaceholder" autocomplete="off" />
          </div>

          <div class="actions">
            <button id="submitBtn" type="submit" class="primary" data-i18n="submitBtn">Add to Global Catalog</button>
            <button id="refreshBtn" type="button" class="sec" data-i18n="refreshCatalogBtn">Refresh Catalog</button>
          </div>
          <div id="subMsg" class="msg" aria-live="polite"></div>
        </form>
      </div>

      <div class="card">
        <div class="list-head">
          <h2><span data-i18n="catalogHeading">Current Community Catalog</span> <span class="count-chip"><span id="countSpan">0</span>/<span id="maxSpan">&infin;</span></span></h2>
          <div class="catalog-controls">
            <select id="catalogSortSelect" class="catalog-sort-select" aria-label="Sort catalog" data-i18n-aria="catalogSortAria">
              <option value="recent" data-i18n="catalogSortRecent">Newest</option>
              <option value="popular" data-i18n="catalogSortPopular">Top Charts</option>
            </select>
            <input id="searchBox" class="search-box" type="text" placeholder="Search..." data-i18n-placeholder="catalogSearchPlaceholder" />
          </div>
        </div>
        <div id="catalogSafetyInfo" class="catalog-safety-meta hidden"></div>
        <div id="itemsContainer" class="items"></div>
      </div>
    </section>

    <!-- TAB 3: Direct Ad-hoc Fallback Helper -->
    <section id="tabRelay" class="hidden" role="tabpanel">
      <div class="card relay-card">
        <div class="card-head">
          <div class="card-title-row">
            <span class="card-icon" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" /><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" /></svg>
            </span>
            <h2 data-i18n="tabRelay">Direct Fallback Link</h2>
          </div>
        </div>
        <p class="sub" data-i18n="relayDesc">For one-off links without adding to the global catalog: convert a YouTube, Twitch livestream or media URL into a direct VRChat fallback link and paste it straight into the player URL field.</p>

        <label for="srcUrl" data-i18n="relayUrlLabel">Media URL (YouTube, Twitch livestream, direct link)</label>
        <input id="srcUrl" type="text" inputmode="url" placeholder="https://www.youtube.com/watch?v=... or twitch.tv/channel" data-i18n-placeholder="relayUrlPlaceholder" autocomplete="off" />

        <div class="row">
          <div>
            <label for="platform" data-i18n="relayPlatformLabel">Target platform</label>
            <select id="platform">
              <option value="pc" data-i18n="platformPc">PC (Standard / 1080p)</option>
              <option value="android" data-i18n="platformAndroid">Quest / Android (HTTPS H.264)</option>
              <option value="ios" data-i18n="platformIos">iOS (HTTPS H.264 / HLS)</option>
            </select>
          </div>
          <div>
            <label for="media" data-i18n="relayModeLabel">Mode</label>
            <select id="media">
              <option value="auto" data-i18n="relayModeAuto">Auto (Video / Audio Visualizer)</option>
              <option value="audio" data-i18n="relayModeAudio">Audio only (Force Visualizer)</option>
            </select>
          </div>
        </div>

        <div class="out-wrap">
          <label for="outUrl" style="margin-top:0" data-i18n="relayOutputLabel">Ready VRChat Fallback Link</label>
          <input id="outUrl" type="text" readonly placeholder="Paste URL above..." data-i18n-placeholder="relayOutputPlaceholder" />
          <div class="actions">
            <button id="copyBtn" type="button" class="primary" data-i18n="btnCopyLink">Copy Link</button>
            <button id="clearBtn" type="button" class="sec" data-i18n="btnClear">Clear</button>
          </div>
          <div id="msg" class="msg" aria-live="polite"></div>
        </div>
      </div>
    </section>

    <footer class="footer">
      <span id="srvInfo">Checking server status&hellip;</span>
      <span id="donateFooterWrap" class="footer-donate">
        <span data-i18n="donateFooterHint">Support server hosting &amp; ongoing development:</span>
        <a
          id="donateLinkFooter"
          class="footer-donate-link"
          href="https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76"
          target="_blank"
          rel="noopener noreferrer"
          data-i18n="donateFooterLink"
        >Donate via PayPal</a>
      </span>
      <span data-i18n="footerTagline">Protocol v1 &middot; Syncs directly into VRChat</span>
    </footer>
  </main>

  <script>
    (function () {
      // ---- Multi-Language i18n (EN, DE, JA, FR, ES) ----
      var SUPPORTED_LANGS = ["en", "de", "ja", "fr", "es"];
      var LANG_STORAGE_KEY = "vrvideo_portal_lang";

      var I18N = {
        en: {
          pageTitle: "VR-Video — Global Catalog & Web Remote",
          heroTitle: "VR-Video — Global Catalog",
          heroSub: "Live search, smartphone remote for VRChat rooms & community catalog",
          langSelectAria: "Language",
          tabRemote: "Live Search & Remote",
          tabCatalog: "Global Catalog",
          tabRelay: "Direct Fallback Link",
          bannerUniversalLead: "Universal for PC, Quest & iOS:",
          bannerUniversalMid1: "Play",
          bannerUniversalSources: "YouTube VOD/Live, Twitch, SoundCloud, Spotify & Karaoke",
          bannerUniversalMid2: "and media server content directly in your VRChat room with 1 click — no local",
          bannerUniversalTail: "needed on PC or headset.",
          roomBoundPrefix: "QR Remote active: connected to",
          roomBoundHint: "Results arrive directly in your VRChat instance within seconds.",
          roomsDisabledNotice: "Web Remote rooms are currently disabled by the administrator.",
          roomLiveActiveAgo: "VRChat active ({seconds}s ago)",
          roomLiveActive: "VRChat active",
          roomLiveOffline: "No world connected",
          roomTargetLabel: "Target room in VRChat (Room 01–512)",
          roomPrevAria: "Previous room",
          roomNumberAria: "Room number 1 to 512",
          roomNextAria: "Next room",
          roomPinLabel: "Room PIN (optional, 4 digits)",
          roomPinPlaceholder: "e.g. 1234",
          setPinBtn: "Set / Remove PIN",
          setPinTitle: "Enter 4 digits to lock, leave empty to remove",
          roomLabelFieldLabel: "Room label (optional)",
          roomLabelPlaceholder: "e.g. Movie Night \u00b7 Club",
          saveRoomLabelBtn: "Save",
          roomLabelSaving: "Saving room label for {room}\u2026",
          roomLabelSaved: "Room label saved \u2713",
          roomLabelCleared: "Room label cleared",
          errRoomLabelSaveFallback: "Could not save room label for {room} (HTTP {status}).",
          errRoomLabelNetwork: "Network error while saving room label.",
          singerNameLabel: "Your Name / Singer (optional)",
          singerNamePlaceholder: "e.g. Alice",
          refreshRoomBtn: "Refresh Room",
          clearRoomBtn: "Clear Queue",
          confirmClearRoom: "Clear all queued items in {room}?",
          roomClearing: "Clearing queue in {room}\u2026",
          msgRoomCleared: "Cleared {room} ({count} removed).",
          errRoomClearFallback: "Could not clear {room} (HTTP {status}).",
          errRoomClearNetwork: "Network error while clearing room queue.",
          pinRequiredNote: "This room requires a 4-digit PIN from the in-world panel.",
          roomStatusChecking: "Checking room status\u2026",
          roomStatusLoading: "Loading {room}\u2026",
          roomStatusDisabled: "{room} disabled.",
          roomStatusCountOne: "{room} \u00b7 1 item in queue",
          roomStatusCountMany: "{room} \u00b7 {count} items in queue",
          roomStatusReady: "{room} ready.",
          roomStatusUnavailable: "{room} status currently unavailable.",
          roomRev: "Rev #{rev}",
          roomQueueEmpty: "No items in this room yet — search for media below and click \u201cPlay Now\u201d or \u201c+ Queue\u201d.",
          pillPlayNow: "NOW",
          defaultMediaTitle: "Media",
          liveSearchHeading: "Live Search (Media Server, YouTube, Twitch, SoundCloud & Karaoke)",
          liveSearchDesc: "Search connected Jellyfin/catalog libraries, YouTube, Twitch, SoundCloud and Karaoke directly from your phone or PC, or paste a Spotify/YouTube/Twitch/RTSP/RTMP/SRT/.mpd/.ts/.m3u/.pls/webstream link to play immediately in the selected VRChat room.",
          searchDisabledNotice: "Public live search is currently disabled by the administrator.",
          liveQueryPlaceholder: "Title, YouTube, Twitch or paste RTSP / RTMP / SRT / .mpd / .ts / .m3u / .pls / URL\u2026",
          searchBtn: "Search",
          filterChipsAria: "Search filters",
          statusFilterChipsAria: "Source test status filter",
          statusFilterAll: "All Statuses",
          statusFilterPassed: "Passed",
          statusFilterFailed: "Failed / Broken",
          statusFilterWaiting: "Waiting",
          filterAll: "All",
          filterMovies: "Movies",
          filterSeries: "Series",
          filterMusic: "Music",
          filterYoutube: "YouTube",
          filterTwitch: "Twitch",
          filterSoundcloud: "SoundCloud",
          filterKaraoke: "Karaoke",
          filterKaramoe: "Karaoke Catalog (24k+)",
          directUrlDetected: "Direct URL detected:",
          btnResolveSpotify: "Resolve / Import Spotify",
          btnResolving: "Resolving\u2026",
          msgResolvingSpotify: "Resolving Spotify metadata & matching playable audio\u2026",
          msgSpotifyResolvedOne: "Spotify track resolved and ready to play.",
          msgSpotifyResolvedMany: "Spotify resolved: {count} tracks matched.",
          spotifyTrackCountOne: "1 track",
          spotifyTrackCountMany: "{count} tracks",
          btnQueueAllInRoom: "Queue All in {room}",
          msgSpotifyQueueingAll: "Queueing Spotify tracks ({done}/{total})\u2026",
          msgSpotifyQueuedAll: "Added {count} tracks to {room}!",
          spotifyNoMatch: "No playable match",
          spotifyEmptyTracks: "No tracks found in this Spotify link.",
          errSpotifyResolveFallback: "Could not resolve Spotify link (HTTP {status}).",
          errSpotifyResolveNetwork: "Network error while resolving Spotify link.",
          errSpotifyQueueAllNone: "No matched tracks available to queue.",
          btnPlayNowInRoom: "Play Now in {room}",
          titlePlayNowInRoom: "Play now in {room}",
          btnPlayNow: "Play Now",
          btnQueue: "+ Queue",
          titleQueueInRoom: "Add to queue in {room}",
          btnAddCatalog: "+ Catalog",
          btnGlobalCatalog: "+ Global Catalog",
          errRoomsDisabled: "Web Remote rooms are disabled on this server.",
          errPinInvalid: "Room PIN must be exactly 4 digits (or leave empty to remove).",
          btnSaving: "Saving\u2026",
          pinSetting: "Setting PIN for {room}\u2026",
          pinRemoving: "Removing PIN for {room}\u2026",
          pinActive: "Room PIN active \u2713",
          pinRemoved: "Room PIN removed",
          errPinSaveFallback: "Could not save PIN for {room} (HTTP {status}).",
          errPinNetwork: "Network error while saving room PIN.",
          errNoPlayableUrl: "This result does not contain a playable URL.",
          btnStarting: "Starting\u2026",
          btnSending: "Sending\u2026",
          msgStartingNow: "Starting immediately in {room}\u2026",
          msgAddingToQueue: "Adding to queue in {room}\u2026",
          slotSuffix: " (Slot #{slot})",
          msgStartedNow: "Playing immediately in {room}{slot}...",
          msgQueued: "Added to queue in {room}{slot}...",
          btnStartedOk: "Starting \u2713",
          btnQueuedOk: "Queued \u2713",
          errSendRoomFallback: "Could not send to {room} (HTTP {status}).",
          errSendRoomNetwork: "Network error while sending to {room}.",
          errCatalogNoUrl: "No valid URL available for the catalog.",
          errCatalogPasscodeFirst: "Please enter the community passcode in the \u201cGlobal Catalog\u201d tab first.",
          msgAddingCatalog: "Adding to global catalog\u2026",
          msgAddedCatalog: "Added to global catalog{slot}.",
          btnInCatalogOk: "In Catalog \u2713",
          errAddCatalogFallback: "Could not add to catalog.",
          errAddCatalogNetwork: "Network error while saving to catalog.",
          defaultEpisodeTitle: "Episode",
          defaultSeriesName: "Series",
          defaultUnknownTitle: "Unknown Title",
          pillSeries: "SERIES",
          seasonLabel: "Season {n}",
          seasonSpecials: "Specials",
          seasonCountOne: "1 Season",
          seasonCountMany: "{n} Seasons",
          episodeCountOne: "1 Episode",
          episodeCountMany: "{n} Episodes",
          seasonsAria: "Seasons",
          seasonAll: "All",
          seriesEmptyQuery: "No series found for \u201c{query}\u201d.",
          seriesEmptyAll: "No series found in connected server lists.",
          searchEmptyQuery: "No results found for \u201c{query}\u201d.",
          searchEmptyHint: "Enter a search term above (e.g. movie title, series, song, YouTube query or Twitch channel name) or click \u201cSeries\u201d.",
          errSearchDisabled: "Public live search is currently disabled.",
          msgLoadingSeriesQuery: "Loading series for \u201c{query}\u201d\u2026",
          msgLoadingSeriesAll: "Loading all series\u2026",
          errSeriesDisabledFallback: "Series view is disabled on this server.",
          msgSeriesFoundOne: "1 series found.",
          msgSeriesFoundMany: "{count} series found.",
          errSeriesLoadFallback: "Could not load series (HTTP {status}).",
          errSeriesNetwork: "Network error while loading series.",
          msgSearchingQuery: "Searching for \u201c{query}\u201d\u2026",
          errSearchDisabledFallback: "Live search is disabled on this server.",
          msgResultsFoundOne: "1 result found.",
          msgResultsFoundMany: "{count} results found.",
          errSearchFallback: "Search failed (HTTP {status}).",
          errSearchNetwork: "Network error during live search.",
          catalogDescBefore: "Add YouTube videos & livestreams, Twitch livestreams (twitch.tv/channel), audio (MP3/OGG/WAV/FLAC with automatic visualizer) or video URLs here. Submitted links immediately appear in the global catalog and can be played in all VRChat worlds with the VR-Video Player (PC, Quest & iOS) under",
          catalogPlaylistsLabel: "Playlists",
          catalogDescAfter: ".",
          catalogDisabledNotice: "Public submissions are currently disabled by the administrator.",
          subUrlLabel: "Media URL (YouTube, Twitch livestream, MP3, MP4 \u2026) *",
          subUrlPlaceholder: "https://www.youtube.com/watch?v=... or twitch.tv/channel or https://.../song.mp3",
          subTitleLabel: "Title (optional — derived from URL if omitted)",
          subTitlePlaceholder: "e.g. Lo-Fi Beats Mix",
          subArtistLabel: "Artist / Channel (optional)",
          subArtistPlaceholder: "e.g. Synthwave Radio",
          subMediaLabel: "Media type",
          mediaOptAuto: "Auto detect",
          mediaOptVideo: "Video",
          mediaOptAudio: "Audio only (Screen Visualizer)",
          mediaOptLive: "Livestream",
          subByLabel: "Your name / nickname (optional)",
          subByPlaceholder: "VRChat Name",
          subPasscodeLabel: "Community passcode *",
          subPasscodePlaceholder: "Passcode from server admin",
          submitBtn: "Add to Global Catalog",
          refreshCatalogBtn: "Refresh Catalog",
          catalogHeading: "Current Community Catalog",
          catalogSearchPlaceholder: "Search...",
          catalogSafetyMeta: "Safety limits: {burst}/min & {perHour}/h per user \u00b7 {globalPerHour}/h global \u00b7 newest {inWorldSlots} synced to in-world playlist (all searchable & playable via rooms)",
          btnLoadMoreCatalog: "Show more ({remaining} remaining)",
          catalogEmptyFiltered: "No matching items found.",
          catalogEmptyAll: "No community entries yet — submit the first link above!",
          slotPill: "Slot #{slot}",
          submittedBy: "submitted by {name}",
          btnPlayNowRoomShort: "Play Now ({room})",
          btnCopyUrl: "Copy URL",
          msgSlotLinkCopied: "Slot link copied: {url}",
          errCatalogLoad: "Could not load community catalog.",
          errInvalidMediaUrl: "Please enter a valid http://, https://, rtsp:// or rtmp:// URL (or youtube.com / twitch.tv/channel).",
          msgCheckingSavingUrl: "Checking & saving URL...",
          msgCatalogAlreadyExisted: "URL was already in the catalog and moved to the top{slot}.",
          msgCatalogSaved: "Saved! Now available in the catalog across all VRChat worlds{slot}.",
          errSaveFallback: "Error while saving.",
          errSubmitNetwork: "Network error while submitting.",
          relayDesc: "For one-off links without adding to the global catalog: convert a YouTube, Twitch livestream or media URL into a direct VRChat fallback link and paste it straight into the player URL field.",
          relayUrlLabel: "Media URL (YouTube, Twitch, RTSP, RTMP, SRT, .mpd, .ts or webstream)",
          relayUrlPlaceholder: "https://www.youtube.com/watch?v=... or rtsp://... or srt://... or https://.../live.mpd",
          relayPlatformLabel: "Target platform",
          platformPc: "PC (Standard / 1080p)",
          platformAndroid: "Quest / Android (HTTPS H.264)",
          platformIos: "iOS (HTTPS H.264 / HLS)",
          relayModeLabel: "Mode",
          relayModeAuto: "Auto (Video / Audio Visualizer)",
          relayModeAudio: "Audio only (Force Visualizer)",
          relayOutputLabel: "Ready VRChat Fallback Link",
          relayOutputPlaceholder: "Paste URL above...",
          btnCopyLink: "Copy Link",
          btnClear: "Clear",
          errRelayInvalidUrl: "Please enter a complete http://, https://, rtsp:// or rtmp:// URL (or youtube.com / twitch.tv/channel).",
          msgFallbackLinkCopied: "Fallback link copied — paste it into your VRChat player now!",
          footerChecking: "Checking server status\u2026",
          footerHealthStatus: "yt-dlp {ytdlp} \u00b7 {catalog} catalog slots \u00b7 {serverList} server-list slots",
          footerUnreachable: "Server status unreachable",
          footerTagline: "Protocol v1 \u00b7 Syncs directly into VRChat",
          donateBtnLabel: "Support / PayPal",
          donateTooltip: "Support server hosting & ongoing VR-Video development via PayPal",
          donateFooterHint: "Support server hosting & ongoing development:",
          donateFooterLink: "Donate via PayPal",
          roomHostModeBadge: "Host Mode",
          roomEventSyncBadge: "Event-Sync",
          hostControlsHeading: "Host & Event Controls",
          hostOnlyLabel: "Host-Only Control (guests can queue only; requires Room PIN)",
          guestMaxLabel: "Guest Queue Limit (1–16)",
          eventSyncLabel: "Watch-Party Event-Sync (syncs all VRChat instances)",
          saveHostPolicyBtn: "Save Host & Event Settings",
          hostPolicySaving: "Saving host settings for {room}\u2026",
          hostPolicySaved: "Host & event settings saved \u2713",
          errHostPolicyFallback: "Could not save host settings for {room} (HTTP {status}).",
          errHostPolicyNetwork: "Network error while saving host settings.",
          btnPlayNextTitle: "Move to Play Next",
          btnRemoveItemTitle: "Remove from queue",
          msgItemMovedNext: "Moved track to Play Next \u2713",
          errItemMoveFallback: "Could not reorder queue item (HTTP {status}).",
          errItemMoveNetwork: "Network error while reordering queue.",
          msgItemRemoved: "Removed track from queue \u2713",
          errItemRemoveFallback: "Could not remove queue item (HTTP {status}).",
          errItemRemoveNetwork: "Network error while removing queue item.",
          pillVocalReduce: "INSTR",
          filterRadio: "Radio",
          msgLoadingRadioStations: "Loading live internet radio stations\u2026",
          vocalReduceLabel: "Instrumental (Beta) — reduce vocals on audio/karaoke tracks",
          pillPlaylist: "PLAYLIST",
          btnImportPlaylist: "Import Playlist",
          msgResolvingPlaylist: "Importing playlist tracks\u2026",
          msgPlaylistResolvedOne: "Playlist imported: 1 track ready.",
          msgPlaylistResolvedMany: "Playlist imported: {count} tracks ready.",
          playlistEmptyTracks: "No playable tracks found in this playlist.",
          errPlaylistResolveFallback: "Could not import playlist (HTTP {status}).",
          errPlaylistResolveNetwork: "Network error while importing playlist.",
          msgPlaylistQueueingAll: "Queueing playlist tracks ({done}/{total})\u2026",
          errPlaylistQueueAllNone: "No playable playlist tracks available to queue.",
          btnM3uImportChip: "M3U / IPTV",
          m3uImportTitle: "M3U / IPTV Playlist Import",
          m3uImportDesc: "Paste an #EXTM3U, .pls, .xspf, or .asx playlist or upload a local .m3u / .m3u8 / .pls / .xspf / .asx file to browse channels and send them to your VRChat room.",
          m3uTextPlaceholder: "#EXTM3U\n#EXTINF:-1 group-title=\"Live\",Channel 1\nhttps://example.com/live.m3u8",
          btnUploadM3uFile: "Upload .m3u / .pls / .xspf / .asx",
          btnImportM3uText: "Import Playlist",
          errM3uEmpty: "Please paste playlist text (#EXTM3U / PLS / XSPF / ASX) or choose a .m3u / .m3u8 / .pls / .xspf / .asx file first.",
          errM3uFileRead: "Could not read the selected playlist file.",
          m3uFilterPlaceholder: "Filter channels or groups\u2026",
          m3uGroupAll: "All Groups",
          m3uNoMatchingChannels: "No channels match your current filter.",
          btnFavAdd: "Add to local favorites",
          btnFavRemove: "Remove from local favorites",
          personalLibHeading: "Favorites & History",
          personalLibFavsTab: "Favorites",
          personalLibHistTab: "Recent History",
          btnClearHistory: "Clear History",
          personalLibFavsEmpty: "No favorites yet — tap \u2606 on any track to save it locally in your browser.",
          personalLibHistEmpty: "No recently played tracks yet.",
          btnRemoveFavTitle: "Remove item",
          catalogSortAria: "Sort catalog",
          catalogSortRecent: "Newest",
          catalogSortPopular: "Top Charts",
          playCountTitle: "{count} plays",
          sharedLinkReadyBadge: "Shared Link Ready",
          btnQueueInRoom: "+ Queue in {room}",
          btnDismissSharedAria: "Dismiss shared link",
          upvoteQueueLabel: "Democratic Upvote Queue (guests vote upcoming tracks up)",
          roomUpvoteBadge: "Upvote Queue",
          btnUpvoteItemTitle: "Upvote track in queue",
          btnUnvoteItemTitle: "Remove your upvote",
          msgVoteUpdated: "Vote updated ({votes}) \u2713",
          errVoteFallback: "Could not submit vote (HTTP {status}).",
          errVoteNetwork: "Network error while submitting vote.",
          liveChannelsHeading: "Live DJ Channels",
          liveChannelsRefreshBtn: "Refresh",
          liveStatusOnAir: "ON AIR",
          liveStatusOffline: "OFFLINE",
          btnSendLiveToRoom: "Send Live to {room}",
          dspControlsLabel: "Audio DSP",
          dspPitchLabel: "Pitch",
          dspSpeedLabel: "Speed",
          dspNormalizeLabel: "Loudness Norm",
          pillDspNorm: "NORM",
          roomBrandingHeading: "Event Studio (60s Branding)",
          studioLayoutAtlas: "Atlas 2048",
          studioLayoutTheme: "Theme",
          studioAtlasHeading: "Stage Atlas (Logo · Poster · Banner)",
          studioSlotLogo: "Logo",
          studioSlotPoster: "Poster",
          studioSlotBanner: "Stage Banner",
          studioSlotLogoHint: "PNG / JPG",
          studioSlotPosterHint: "1:1 / 16:9",
          studioSlotBannerHint: "2:1 Banner",
          studioSlotCleared: "Cleared (apply)",
          studioSlotMarkedClear: "Slot marked for removal — tap Apply Studio Atlas & Theme to update.",
          studioSlotLogoAria: "Choose Logo image",
          studioSlotPosterAria: "Choose Poster image",
          studioSlotBannerAria: "Choose Stage Banner image",
          studioClearSlotTitle: "Clear image slot",
          studioClearLogoAria: "Clear logo slot",
          studioClearPosterAria: "Clear poster slot",
          studioClearBannerAria: "Clear stage banner slot",
          studioVenueModeLabel: "Venue Mode",
          venueModeDefault: "Default",
          venueModeClub: "Club",
          venueModeBar: "Bar",
          venueModeCinema: "Cinema",
          venueModeKaraoke: "Karaoke",
          venueModePanel: "Panel",
          venueModeExpo: "Expo",
          studioColorsLabel: "Brand Colors & Palettes",
          studioColorALabel: "Color A",
          studioColorBLabel: "Color B",
          studioColorAuto: "Auto",
          studioClearColorsBtn: "Auto",
          studioClearColorsTitle: "Reset brand colors to automatic",
          paletteCyberNeon: "Cyber Neon",
          paletteGoldGala: "Gold Gala",
          paletteClubEmerald: "Club Emerald",
          paletteCrimsonTheater: "Crimson Theater",
          paletteArcticHolo: "Arctic Holo",
          studioEventTitleLabel: "Event Title (max 80)",
          studioEventTitlePlaceholder: "e.g. Midnight Rooftop Party",
          studioEventTickerLabel: "Live Ticker (max 160)",
          studioEventTickerPlaceholder: "e.g. DJ Sets 22:00 UTC · Song requests open!",
          studioSaveThemeBtn: "Instant Theme Save",
          studioApplyAtlasBtn: "Apply Studio Atlas & Theme",
          studioAtlasApplying: "Applying Studio\u2026",
          studioThemeSaving: "Saving room theme for {room}\u2026",
          studioThemeSavedOk: "Event theme & text updated \u2713",
          studioAtlasSaving: "Building 2048px Stage Atlas for {room}\u2026",
          studioAtlasAppliedOk: "Studio Atlas & Theme applied \u2713",
          errStudioThemeFallback: "Could not save room theme for {room} (HTTP {status}).",
          errStudioThemeNetwork: "Network error while saving room theme.",
          errStudioAtlasFallback: "Could not apply Studio Atlas for {room} (HTTP {status}).",
          errStudioAtlasNetwork: "Network error while uploading Studio Atlas.",
          studioResizingImage: "Optimizing large photo for fast VRChat upload\u2026",
          studioImageResizedOk: "Photo optimized & ready — tap Apply Studio Atlas & Theme.",
          studioImageReadyOk: "Image ready — tap Apply Studio Atlas & Theme.",
          studioLegacySummary: "Single Poster Quick Upload (Legacy)",
          roomBrandingBadgeGlobal: "Global",
          roomBrandingBadgeCustom: "Room Custom",
          roomBrandingBadgeNone: "Hidden",
          roomBrandingModeLabel: "Idle screen mode",
          roomBrandingOptGlobal: "Global (Server Default)",
          roomBrandingOptCustom: "Room Custom Poster",
          roomBrandingOptNone: "Hidden (Blank Idle Screen)",
          roomBrandingPreviewNone: "Default dark idle screen (no poster)",
          roomBrandingPreviewHidden: "Global branding hidden for this room",
          roomBrandingFileLabel: "Room poster image (PNG / JPEG, max. 2 MB)",
          roomBrandingUploadBtn: "Upload Room Poster",
          roomBrandingUploading: "Uploading\u2026",
          roomBrandingResetBtn: "Reset to Global",
          roomBrandingResetting: "Resetting\u2026",
          roomBrandingPinNotice: "Enter the 4-digit Room PIN above to change room branding.",
          roomBrandingPinRequiredAdmin: "This server requires a 4-digit Room PIN for room branding — set and enter a PIN above.",
          roomBrandingPickFilePrompt: "Select a PNG/JPEG image below and click Upload Room Poster.",
          roomBrandingModeSaving: "Updating branding mode for {room}\u2026",
          roomBrandingModeSaved: "Room branding mode updated \u2713",
          roomBrandingUploadedOk: "Custom room poster uploaded and active \u2713",
          roomBrandingResetOk: "Room branding reset to Global \u2713",
          errRoomBrandingDisabled: "Per-room idle branding is disabled on this server.",
          errRoomBrandingNoFile: "Please choose a PNG or JPEG image first.",
          errRoomBrandingType: "Only PNG or JPEG images are supported.",
          errRoomBrandingSize: "Image file exceeds the 2 MB limit.",
          errRoomBrandingRead: "Could not read the selected image file.",
          errRoomBrandingModeFallback: "Could not update branding mode for {room} (HTTP {status}).",
          errRoomBrandingModeNetwork: "Network error while updating room branding mode.",
          errRoomBrandingUploadFallback: "Could not upload room poster for {room} (HTTP {status}).",
          errRoomBrandingUploadNetwork: "Network error while uploading room poster.",
          errRoomBrandingResetFallback: "Could not reset room branding for {room} (HTTP {status}).",
          errRoomBrandingResetNetwork: "Network error while resetting room branding.",
          tabRadio: "Web Radio",
          tabLists: "Server Catalogs",
          listsTabHeading: "Server Catalogs",
          listsTabDesc: "Browse all media catalogs configured on this server (Karaoke Mugen, IPTV/M3U, Movies, Audio & Jellyfin/Plex/Subsonic) directly from your phone.",
          listsCountBadge: "{count} items",
          listsValidationSummary: "Source Testing: {passed} Passed \u00b7 {failed} Failed \u00b7 {waiting} Waiting",
          listsSearchPlaceholder: "Filter server catalogs (title, channel, genre)\u2026",
          listsSearchBtn: "Filter",
          listsRefreshBtn: "Refresh",
          listsSourceChipsAria: "Server catalog selector",
          listsAllChip: "All ({count})",
          listsLoading: "Loading server catalogs\u2026",
          listsEmptyNoCatalogs: "No server catalogs configured yet. Admins can add public CDN, Karaoke, IPTV, Jellyfin, Plex or Subsonic catalogs in the NethServer Cockpit.",
          listsEmptyFilter: "No matching entries found in the selected catalog.",
          listsSummaryPage: "Showing {count} items ({total} total).",
          listsSummarySearch: "Found {count} matching catalog item(s).",
          listsPrevPage: "\u2039 Prev",
          listsNextPage: "Next \u203a",
          listsPageOf: "Page {page} / {total}",
          errListsLoadFallback: "Could not load server catalogs (HTTP {status}).",
          errListsNetwork: "Network error while loading server catalogs.",
          radioTabHeading: "24/7 Web Radio",
          radioTabDesc: "Browse curated 24/7 HTTPS stations and 40,000+ live streams. Play immediately in your VRChat room with automatic AudioLink & GPU Visualizer, or set any station as your room's 24/7 Auto-DJ.",
          radioInWorldPublished: "In-World Playlists: {count} stations",
          radioInWorldOff: "In-World Playlists: Off",
          radioTargetRoom: "Target: {room}",
          radioSearchPlaceholder: "Search 40,000+ radio stations (station name, genre, city)\u2026",
          radioSearchBtn: "Search",
          radioGenreChipsAria: "Radio genre filters",
          radioGenreTop: "Top",
          radioGenreLofi: "Lo-Fi",
          radioGenreSynthwave: "Synthwave",
          radioGenreEdm: "EDM / Club",
          radioGenreChillout: "Chillout",
          radioGenrePop: "Pop",
          radioGenreRock: "Rock",
          radioGenreJazz: "Jazz",
          radioGenreAnime: "Anime / J-Pop",
          radioGenreGerman: "German",
          btnSetAutoDj: "\uD83D\uDCFB 24/7 Auto-DJ",
          titleSetAutoDjInRoom: "Set as 24/7 Auto-DJ in {room}",
          btnAutoDjOk: "Auto-DJ \u2713",
          msgRadioFoundOne: "1 radio station ready.",
          msgRadioFoundMany: "{count} radio stations ready.",
          msgRadioCuratedFallback: "Showing built-in curated 24/7 stations (live directory temporarily unavailable).",
          radioEmpty: "No matching radio stations found. Try another genre chip or search term.",
          errRadioLoadFallback: "Could not load radio stations (HTTP {status}).",
          errRadioNetwork: "Network error while loading radio stations.",
          roomAutoDjBadgeActive: "Auto-DJ: {title}",
          roomAutoDjBadgeOff: "Auto-DJ: Off",
          roomAutoDjHeading: "24/7 Auto-DJ",
          roomAutoDjModeLabel: "Auto-DJ mode",
          roomAutoDjOptGlobal: "Global Default (Server)",
          roomAutoDjOptCustom: "Custom Station / Stream",
          roomAutoDjOptOff: "Off (Disabled for this room)",
          roomAutoDjPresetLabel: "Quick Radio Preset",
          roomAutoDjPresetPlaceholder: "Choose a 24/7 radio preset\u2026",
          roomAutoDjUrlLabel: "Custom stream URL",
          roomAutoDjUrlPlaceholder: "https://stream.example.com/radio.mp3",
          roomAutoDjTitleLabel: "Station / track title",
          roomAutoDjTitlePlaceholder: "e.g. Nightride FM",
          roomAutoDjSaveBtn: "Save & Start Auto-DJ",
          roomAutoDjOffBtn: "Turn Off",
          roomAutoDjStateActive: "ACTIVE",
          roomAutoDjStateStandby: "STANDBY",
          roomAutoDjStateOff: "OFF",
          msgAutoDjSaving: "Updating 24/7 Auto-DJ for {room}\u2026",
          msgAutoDjSaved: "24/7 Auto-DJ active in {room}: {title} \u2713",
          msgAutoDjGlobalSaved: "{room} now uses the server's Global Auto-DJ setting \u2713",
          msgAutoDjTurnedOff: "24/7 Auto-DJ turned off for {room} \u2713",
          errAutoDjUrlRequired: "Please choose a radio preset or enter a valid http:// or https:// stream URL.",
          errAutoDjSaveFallback: "Could not update Auto-DJ for {room} (HTTP {status}).",
          errAutoDjNetwork: "Network error while updating room Auto-DJ.",
          roomDisplayHeading: "Room Display & Show Controls",
          roomDisplaySeqBadge: "Live #{seq}",
          displayVisLabel: "Visualizer Style",
          displayLightshowLabel: "Club Lightshow DMX",
          displayAmbilightLabel: "Screen Ambilight",
          displayStereoLabel: "3D Stereo Mode",
          displayAspectLabel: "Aspect Ratio",
          displayOptInherit: "Keep In-World",
          displayVisSpectrum: "Spectrum",
          displayVisRadial: "Radial",
          displayVisWave: "Wave",
          displayVisSynthwave: "Synthwave",
          displayVisPlasma: "Plasma",
          displayLightAuto: "Auto",
          displayLightRave: "Rave",
          displayLightLaser: "Laser",
          displayLightChill: "Chill",
          displayLightStrobe: "Strobe",
          displayLightOff: "Off",
          displayAmbiOff: "Off",
          displayAmbiSubtle: "Subtle",
          displayAmbiVivid: "Vivid",
          displayStereo2d: "2D",
          displayStereoSbs: "SBS",
          displayStereoOu: "Over-Under",
          displayAspectAuto: "Auto",
          displayAspectFill: "Fill",
          roomDisplayResetBtn: "Reset All to In-World",
          roomDisplayPinNotice: "Enter the 4-digit Room PIN above to change display & show controls.",
          roomDisplaySaving: "Updating display controls for {room}\u2026",
          roomDisplaySavedOk: "Room display & show controls updated \u2713",
          roomDisplayResetOk: "Display controls reset to In-World \u2713",
          errDisplaySaveFallback: "Could not update display controls for {room} (HTTP {status}).",
          errDisplayNetwork: "Network error while updating display controls.",
          roomShutdownBadge: "LOCKDOWN",
          roomShutdownTitle: "Creator Lockdown Active",
          roomMaintenanceBadge: "MAINTENANCE",
          roomMaintenanceTitle: "Scheduled Maintenance",
          roomShutdownDefaultReason: "This lobby has been locked by the creator or administrator.",
          errRoomShutdown: "This room is locked by the creator (Lockdown active).",
          roomPanicBadge: "Panic Lockdown",
          roomModHeading: "Event Moderation & Group Rights",
          roomModSeqBadge: "Mod #{seq}",
          roomModMatchHash: "Privacy Hash",
          roomModMatchPlain: "Plaintext",
          roomModRosterCounts: "Staff {staff} \u00b7 VIP {vip} \u00b7 Blocked {blocked}",
          modGroupControlLabel: "Group Control Rights",
          modOptInherit: "Inherit",
          modOptOn: "ON",
          modOptOff: "OFF",
          modGroupOpen: "Everyone",
          modGroupStaffOnly: "Staff Only",
          modGroupLeadOnly: "Lead Staff Only",
          modSpawnProtectionLabel: "Spawn Protection",
          modControlBoothLabel: "Control Booth Lock",
          modPanicLockdownLabel: "Panic Lockdown",
          modStaffListLabel: "Event Staff / Mods (1 DisplayName per line)",
          modVipListLabel: "VIP / DJ Guest List (1 DisplayName per line)",
          modBlockedListLabel: "Room Blocklist (1 DisplayName per line)",
          modNamesPlaceholder: "One VRChat DisplayName per line",
          modBroadcastLabel: "Live World Broadcast (max 120 chars)",
          modBroadcastPlaceholder: "e.g. DJ Set starts in 5 minutes!",
          modBroadcastBtn: "Send to World",
          modLastBroadcastPrefix: "Last broadcast: {text}",
          modSaveBtn: "Save Moderation",
          modResetBtn: "Reset Moderation",
          modPinNotice: "Enter the 4-digit Room PIN above to change event moderation & group rights.",
          modSaving: "Saving moderation settings for {room}\u2026",
          modSavedOk: "Event moderation & group rights saved \u2713",
          modBroadcastSending: "Sending live broadcast to {room}\u2026",
          modBroadcastSentOk: "Live broadcast sent to world \u2713",
          errModBroadcastEmpty: "Please enter a broadcast message first.",
          modResetting: "Resetting moderation for {room}\u2026",
          modResetOk: "Event moderation reset \u2713",
          errModSaveFallback: "Could not save moderation for {room} (HTTP {status}).",
          errModNetwork: "Network error while saving moderation settings.",
          errModResetFallback: "Could not reset moderation for {room} (HTTP {status}).",
          errModResetNetwork: "Network error while resetting moderation.",
          roomPushTitle: "Lobby Push Notification (All Players)",
          roomPushHint: "Appears on every player's VR HUD, screens & plays a chime in this lobby.",
          roomPushPlaceholder: "e.g. DJ set starts in 5 minutes!",
          roomPushBtn: "Send Push",
          roomPushPreset0: "Show starts in 5 min!",
          roomPushPreset1: "Short break (5 min)",
          roomPushPreset2: "New DJ live on stage!",
          roomPushLastPrefix: "Last lobby push #{seq}: {text}",
          roomPushLivePrefix: "Lobby Push #{seq}: {text}",
          roomPushSeqPill: "Push #{seq}",
          roomPushSending: "Sending push notification to {room}\u2026",
          roomPushSentOk: "Push notification sent to all players in lobby \u2713",
          errRoomPushEmpty: "Please enter a push notification message first."
        },
        de: {
          pageTitle: "VR-Video — Globaler Katalog & Web-Remote",
          heroTitle: "VR-Video — Globaler Katalog",
          heroSub: "Live-Suche, Smartphone-Remote für VRChat-Räume & Community-Katalog",
          langSelectAria: "Sprache",
          tabRemote: "Live-Suche & Remote",
          tabCatalog: "Globaler Katalog",
          tabRelay: "Direkt-Fallback-Link",
          bannerUniversalLead: "Universell für PC, Quest & iOS:",
          bannerUniversalMid1: "Spiele",
          bannerUniversalSources: "YouTube VOD/Live, Twitch, SoundCloud, Spotify & Karaoke",
          bannerUniversalMid2: "sowie Medienserver-Inhalte mit 1 Klick direkt im VRChat-Raum ab — ganz ohne lokales",
          bannerUniversalTail: "auf PC oder Headset.",
          roomBoundPrefix: "QR-Remote aktiv: verbunden mit",
          roomBoundHint: "Treffer landen in wenigen Sekunden direkt in deiner VRChat-Instanz.",
          roomsDisabledNotice: "Web-Remote-Räume sind vom Administrator aktuell deaktiviert.",
          roomLiveActiveAgo: "VRChat aktiv (vor {seconds}s)",
          roomLiveActive: "VRChat aktiv",
          roomLiveOffline: "Keine Welt verbunden",
          roomTargetLabel: "Ziel-Raum in VRChat (Room 01–512)",
          roomPrevAria: "Vorheriger Raum",
          roomNumberAria: "Raumnummer 1 bis 512",
          roomNextAria: "Nächster Raum",
          roomPinLabel: "Raum-PIN (optional, 4 Ziffern)",
          roomPinPlaceholder: "z. B. 1234",
          setPinBtn: "PIN setzen / entfernen",
          setPinTitle: "4 Ziffern zum Sperren eingeben, leer lassen zum Entfernen",
          roomLabelFieldLabel: "Raum-Label (optional)",
          roomLabelPlaceholder: "z. B. Kino-Abend \u00b7 Gruppe",
          saveRoomLabelBtn: "Speichern",
          roomLabelSaving: "Speichere Raum-Label für {room}\u2026",
          roomLabelSaved: "Raum-Label gespeichert \u2713",
          roomLabelCleared: "Raum-Label entfernt",
          errRoomLabelSaveFallback: "Raum-Label konnte für {room} nicht gespeichert werden (HTTP {status}).",
          errRoomLabelNetwork: "Netzwerkfehler beim Speichern des Raum-Labels.",
          singerNameLabel: "Dein Name / Sänger (optional)",
          singerNamePlaceholder: "z. B. Alice",
          refreshRoomBtn: "Raum aktualisieren",
          clearRoomBtn: "Queue leeren",
          confirmClearRoom: "Alle Einträge in der Warteschlange von {room} leeren?",
          roomClearing: "Leere Warteschlange in {room}\u2026",
          msgRoomCleared: "{room} geleert ({count} entfernt).",
          errRoomClearFallback: "{room} konnte nicht geleert werden (HTTP {status}).",
          errRoomClearNetwork: "Netzwerkfehler beim Leeren der Raum-Warteschlange.",
          pinRequiredNote: "Dieser Raum erfordert eine 4-stellige PIN aus dem In-World-Panel.",
          roomStatusChecking: "Raum-Status wird geprüft\u2026",
          roomStatusLoading: "Lade {room}\u2026",
          roomStatusDisabled: "{room} deaktiviert.",
          roomStatusCountOne: "{room} \u00b7 1 Eintrag in Warteschlange",
          roomStatusCountMany: "{room} \u00b7 {count} Einträge in Warteschlange",
          roomStatusReady: "{room} bereit.",
          roomStatusUnavailable: "{room} Status derzeit nicht verfügbar.",
          roomRev: "Rev #{rev}",
          roomQueueEmpty: "Noch keine Einträge in diesem Raum — suche unten nach Medien und klicke auf \u201eSofort abspielen\u201c oder \u201e+ Warteschlange\u201c.",
          pillPlayNow: "SOFORT",
          defaultMediaTitle: "Medium",
          liveSearchHeading: "Live-Suche (Medienserver, YouTube, Twitch, SoundCloud & Karaoke)",
          liveSearchDesc: "Durchsuche verbundene Jellyfin-/Katalog-Bibliotheken, YouTube, Twitch, SoundCloud und Karaoke direkt vom Smartphone oder PC — oder füge einen Spotify-/YouTube-/Twitch-/RTSP-/RTMP-/SRT-/.mpd-/.ts-/.m3u-/.pls-/Webstream-Link direkt ein.",
          searchDisabledNotice: "Die öffentliche Live-Suche ist vom Administrator aktuell deaktiviert.",
          liveQueryPlaceholder: "Titel, YouTube, Twitch oder RTSP / RTMP / SRT / .mpd / .ts / .m3u / .pls / URL\u2026",
          searchBtn: "Suchen",
          filterChipsAria: "Suchfilter",
          statusFilterChipsAria: "Status-Filter",
          statusFilterAll: "Alle Status",
          statusFilterPassed: "OK (Passed)",
          statusFilterFailed: "Defekt / Broken",
          statusFilterWaiting: "Ausstehend",
          filterAll: "Alle",
          filterMovies: "Filme",
          filterSeries: "Serien",
          filterMusic: "Musik",
          filterYoutube: "YouTube",
          filterTwitch: "Twitch",
          filterSoundcloud: "SoundCloud",
          filterKaraoke: "Karaoke",
          filterKaramoe: "Karaoke-Katalog (24k+)",
          directUrlDetected: "Direkte URL erkannt:",
          btnResolveSpotify: "Spotify laden / importieren",
          btnResolving: "Lade\u2026",
          msgResolvingSpotify: "Lade Spotify-Metadaten & suche passenden Audiostream\u2026",
          msgSpotifyResolvedOne: "Spotify-Titel aufgelöst und abspielbereit.",
          msgSpotifyResolvedMany: "Spotify geladen: {count} Titel gefunden.",
          spotifyTrackCountOne: "1 Titel",
          spotifyTrackCountMany: "{count} Titel",
          btnQueueAllInRoom: "Alle in {room} einreihen",
          msgSpotifyQueueingAll: "Reihe Spotify-Titel ein ({done}/{total})\u2026",
          msgSpotifyQueuedAll: "{count} Titel zu {room} hinzugefügt!",
          spotifyNoMatch: "Kein Stream-Treffer",
          spotifyEmptyTracks: "Keine Titel in diesem Spotify-Link gefunden.",
          errSpotifyResolveFallback: "Spotify-Link konnte nicht geladen werden (HTTP {status}).",
          errSpotifyResolveNetwork: "Netzwerkfehler beim Laden des Spotify-Links.",
          errSpotifyQueueAllNone: "Keine gematchten Titel zum Einreihen verfügbar.",
          btnPlayNowInRoom: "Sofort in {room} abspielen",
          titlePlayNowInRoom: "Sofort in {room} abspielen",
          btnPlayNow: "Sofort abspielen",
          btnQueue: "+ Warteschlange",
          titleQueueInRoom: "Zur Warteschlange in {room} hinzufügen",
          btnAddCatalog: "Zum Katalog",
          btnGlobalCatalog: "+ Globaler Katalog",
          errRoomsDisabled: "Web-Remote-Räume sind auf diesem Server deaktiviert.",
          errPinInvalid: "Raum-PIN muss genau 4 Ziffern haben (oder leer lassen zum Entfernen).",
          btnSaving: "Speichere\u2026",
          pinSetting: "Setze PIN für {room}\u2026",
          pinRemoving: "Entferne PIN für {room}\u2026",
          pinActive: "Raum-PIN aktiv \u2713",
          pinRemoved: "Raum-PIN entfernt",
          errPinSaveFallback: "PIN konnte für {room} nicht gespeichert werden (HTTP {status}).",
          errPinNetwork: "Netzwerkfehler beim Speichern der Raum-PIN.",
          errNoPlayableUrl: "Dieser Treffer enthält keine abspielbare URL.",
          btnStarting: "Starte\u2026",
          btnSending: "Sende\u2026",
          msgStartingNow: "Starte sofort in {room}\u2026",
          msgAddingToQueue: "Füge zur Warteschlange in {room} hinzu\u2026",
          slotSuffix: " (Slot #{slot})",
          msgStartedNow: "Startet sofort in {room}{slot}...",
          msgQueued: "Zur Warteschlange in {room} hinzugefügt{slot}...",
          btnStartedOk: "Startet \u2713",
          btnQueuedOk: "In Warteschlange \u2713",
          errSendRoomFallback: "Konnte nicht an {room} senden (HTTP {status}).",
          errSendRoomNetwork: "Netzwerkfehler beim Senden an {room}.",
          errCatalogNoUrl: "Keine gültige URL für den Katalog vorhanden.",
          errCatalogPasscodeFirst: "Bitte zuerst den Community-Passcode im Tab \u201eGlobaler Katalog\u201c eingeben.",
          msgAddingCatalog: "Füge zum globalen Katalog hinzu\u2026",
          msgAddedCatalog: "Zum globalen Katalog hinzugefügt{slot}.",
          btnInCatalogOk: "Im Katalog \u2713",
          errAddCatalogFallback: "Konnte nicht zum Katalog hinzufügen.",
          errAddCatalogNetwork: "Netzwerkfehler beim Speichern im Katalog.",
          defaultEpisodeTitle: "Episode",
          defaultSeriesName: "Serie",
          defaultUnknownTitle: "Unbekannter Titel",
          pillSeries: "SERIE",
          seasonLabel: "Staffel {n}",
          seasonSpecials: "Specials",
          seasonCountOne: "1 Staffel",
          seasonCountMany: "{n} Staffeln",
          episodeCountOne: "1 Episode",
          episodeCountMany: "{n} Episoden",
          seasonsAria: "Staffeln",
          seasonAll: "Alle",
          seriesEmptyQuery: "Keine Serien für \u201e{query}\u201c gefunden.",
          seriesEmptyAll: "Keine Serien in den verbundenen Server-Listen gefunden.",
          searchEmptyQuery: "Keine Treffer für \u201e{query}\u201c gefunden.",
          searchEmptyHint: "Gib oben einen Suchbegriff ein (z. B. Filmtitel, Serie, Song, YouTube-Suche oder Twitch-Kanalname) oder klicke auf \u201eSerien\u201c.",
          errSearchDisabled: "Die öffentliche Live-Suche ist aktuell deaktiviert.",
          msgLoadingSeriesQuery: "Lade Serien für \u201e{query}\u201c\u2026",
          msgLoadingSeriesAll: "Lade alle Serien\u2026",
          errSeriesDisabledFallback: "Serien-Ansicht ist auf diesem Server deaktiviert.",
          msgSeriesFoundOne: "1 Serie gefunden.",
          msgSeriesFoundMany: "{count} Serien gefunden.",
          errSeriesLoadFallback: "Serien konnten nicht geladen werden (HTTP {status}).",
          errSeriesNetwork: "Netzwerkfehler beim Laden der Serien.",
          msgSearchingQuery: "Suche nach \u201e{query}\u201c\u2026",
          errSearchDisabledFallback: "Live-Suche ist auf diesem Server deaktiviert.",
          msgResultsFoundOne: "1 Treffer gefunden.",
          msgResultsFoundMany: "{count} Treffer gefunden.",
          errSearchFallback: "Suche fehlgeschlagen (HTTP {status}).",
          errSearchNetwork: "Netzwerkfehler bei der Live-Suche.",
          catalogDescBefore: "Füge hier YouTube-Videos & -Livestreams, Twitch-Livestreams (twitch.tv/kanal), Audio- (MP3/OGG/WAV/FLAC mit automatischem Visualizer) oder Video-URLs hinzu. Eingereichte Links landen sofort im globalen Katalog und sind in allen VRChat-Welten mit dem VR-Video-Player (PC, Quest & iOS) unter",
          catalogPlaylistsLabel: "Playlists",
          catalogDescAfter: " abspielbar.",
          catalogDisabledNotice: "Das öffentliche Einreichen ist vom Administrator aktuell deaktiviert.",
          subUrlLabel: "Medien-URL (YouTube, Twitch-Livestream, MP3, MP4 \u2026) *",
          subUrlPlaceholder: "https://www.youtube.com/watch?v=... oder twitch.tv/kanal oder https://.../song.mp3",
          subTitleLabel: "Titel (optional — wird sonst aus der URL abgeleitet)",
          subTitlePlaceholder: "z. B. Lo-Fi Beats Mix",
          subArtistLabel: "Künstler / Kanal (optional)",
          subArtistPlaceholder: "z. B. Synthwave Radio",
          subMediaLabel: "Medientyp",
          mediaOptAuto: "Automatisch erkennen",
          mediaOptVideo: "Video",
          mediaOptAudio: "Nur Audio (Screen-Visualizer)",
          mediaOptLive: "Livestream",
          subByLabel: "Dein Name / Nickname (optional)",
          subByPlaceholder: "VRChat-Name",
          subPasscodeLabel: "Community-Passcode *",
          subPasscodePlaceholder: "Passcode vom Server-Admin",
          submitBtn: "Zum globalen Katalog hinzufügen",
          refreshCatalogBtn: "Katalog aktualisieren",
          catalogHeading: "Aktueller Community-Katalog",
          catalogSearchPlaceholder: "Suchen...",
          catalogSafetyMeta: "Schutzlimits: {burst}/Min. & {perHour}/Std. pro Nutzer \u00b7 {globalPerHour}/Std. global \u00b7 neueste {inWorldSlots} in In-World-Playlist (alle durchsuchbar & \u00fcber R\u00e4ume abspielbar)",
          btnLoadMoreCatalog: "Mehr anzeigen ({remaining} weitere)",
          catalogEmptyFiltered: "Keine passenden Einträge gefunden.",
          catalogEmptyAll: "Noch keine Community-Einträge vorhanden — reiche oben den ersten Link ein!",
          slotPill: "Slot #{slot}",
          submittedBy: "eingereicht von {name}",
          btnPlayNowRoomShort: "Sofort ({room})",
          btnCopyUrl: "URL kopieren",
          msgSlotLinkCopied: "Slot-Link kopiert: {url}",
          errCatalogLoad: "Community-Katalog konnte nicht geladen werden.",
          errInvalidMediaUrl: "Bitte eine gültige http://, https://, rtsp:// oder rtmp:// URL (oder youtube.com / twitch.tv/kanal) eingeben.",
          msgCheckingSavingUrl: "Prüfe & speichere URL...",
          msgCatalogAlreadyExisted: "URL war bereits im Katalog und wurde nach oben gerückt{slot}.",
          msgCatalogSaved: "Gespeichert! Jetzt in allen VRChat-Welten im Katalog verfügbar{slot}.",
          errSaveFallback: "Fehler beim Speichern.",
          errSubmitNetwork: "Netzwerkfehler beim Senden.",
          relayDesc: "Für einmalige Links ohne Eintrag im globalen Katalog: wandle hier eine YouTube-, Twitch-Livestream- oder Medien-URL in einen direkten VRChat-Fallback-Link um und füge ihn direkt in das URL-Feld im Player ein.",
          relayUrlLabel: "Medien-URL (YouTube, Twitch, RTSP, RTMP, SRT, .mpd, .ts oder Webstream)",
          relayUrlPlaceholder: "https://www.youtube.com/watch?v=... oder rtsp://... oder srt://... oder https://.../live.mpd",
          relayPlatformLabel: "Zielplattform",
          platformPc: "PC (Standard / 1080p)",
          platformAndroid: "Quest / Android (HTTPS H.264)",
          platformIos: "iOS (HTTPS H.264 / HLS)",
          relayModeLabel: "Modus",
          relayModeAuto: "Automatisch (Video / Audio-Visualizer)",
          relayModeAudio: "Nur Audio (Visualizer erzwingen)",
          relayOutputLabel: "Fertiger VRChat-Fallback-Link",
          relayOutputPlaceholder: "URL oben einfügen...",
          btnCopyLink: "Link kopieren",
          btnClear: "Leeren",
          errRelayInvalidUrl: "Bitte eine vollständige http://, https://, rtsp:// oder rtmp:// URL (oder youtube.com / twitch.tv/kanal) eingeben.",
          msgFallbackLinkCopied: "Fallback-Link kopiert — jetzt im VRChat-Player einfügen!",
          footerChecking: "Prüfe Serverstatus\u2026",
          footerHealthStatus: "yt-dlp {ytdlp} \u00b7 {catalog} Katalog-Slots \u00b7 {serverList} Server-Listen-Slots",
          footerUnreachable: "Serverstatus nicht erreichbar",
          footerTagline: "Protokoll v1 \u00b7 Direkt in VRChat syncbar",
          donateBtnLabel: "Spenden (PayPal)",
          donateTooltip: "Unterstütze Serverbetrieb & Weiterentwicklung von VR-Video per PayPal",
          donateFooterHint: "Unterstütze Betrieb & Weiterentwicklung:",
          donateFooterLink: "Per PayPal spenden",
          roomHostModeBadge: "Host-Modus",
          roomEventSyncBadge: "Event-Sync",
          hostControlsHeading: "Host- & Event-Optionen",
          hostOnlyLabel: "Host-Only-Kontrolle (Gäste dürfen nur einreihen; erfordert Raum-PIN)",
          guestMaxLabel: "Gast-Queue-Limit (1–16)",
          eventSyncLabel: "Watch-Party Event-Sync (synchronisiert alle VRChat-Instanzen)",
          saveHostPolicyBtn: "Host- & Event-Optionen speichern",
          hostPolicySaving: "Speichere Host-Optionen für {room}\u2026",
          hostPolicySaved: "Host- & Event-Optionen gespeichert \u2713",
          errHostPolicyFallback: "Host-Optionen konnten für {room} nicht gespeichert werden (HTTP {status}).",
          errHostPolicyNetwork: "Netzwerkfehler beim Speichern der Host-Optionen.",
          btnPlayNextTitle: "Als Nächstes abspielen",
          btnRemoveItemTitle: "Aus Warteschlange entfernen",
          msgItemMovedNext: "Titel nach oben („Als Nächstes“) verschoben \u2713",
          errItemMoveFallback: "Eintrag konnte nicht verschoben werden (HTTP {status}).",
          errItemMoveNetwork: "Netzwerkfehler beim Umsortieren der Warteschlange.",
          msgItemRemoved: "Titel aus der Warteschlange entfernt \u2713",
          errItemRemoveFallback: "Eintrag konnte nicht entfernt werden (HTTP {status}).",
          errItemRemoveNetwork: "Netzwerkfehler beim Entfernen des Eintrags.",
          pillVocalReduce: "INSTR",
          filterRadio: "Radio",
          msgLoadingRadioStations: "Lade Live-Internetradiosender\u2026",
          vocalReduceLabel: "Instrumental (Beta) — Gesang bei Audio-/Karaoke-Tracks absenken",
          pillPlaylist: "PLAYLIST",
          btnImportPlaylist: "Playlist importieren",
          msgResolvingPlaylist: "Importiere Playlist-Titel\u2026",
          msgPlaylistResolvedOne: "Playlist importiert: 1 Titel bereit.",
          msgPlaylistResolvedMany: "Playlist importiert: {count} Titel bereit.",
          playlistEmptyTracks: "Keine abspielbaren Titel in dieser Playlist gefunden.",
          errPlaylistResolveFallback: "Playlist konnte nicht importiert werden (HTTP {status}).",
          errPlaylistResolveNetwork: "Netzwerkfehler beim Importieren der Playlist.",
          msgPlaylistQueueingAll: "Reihe Playlist-Titel ein ({done}/{total})\u2026",
          errPlaylistQueueAllNone: "Keine abspielbaren Playlist-Titel zum Einreihen verfügbar.",
          btnM3uImportChip: "M3U / IPTV",
          m3uImportTitle: "M3U / IPTV-Playlist importieren",
          m3uImportDesc: "Füge eine #EXTM3U-, .pls-, .xspf- oder .asx-Playlist ein oder lade eine lokale .m3u- / .m3u8- / .pls- / .xspf- / .asx-Datei hoch, um Sender zu durchsuchen und in deinen VRChat-Raum zu senden.",
          m3uTextPlaceholder: "#EXTM3U\n#EXTINF:-1 group-title=\"Live\",Sender 1\nhttps://example.com/live.m3u8",
          btnUploadM3uFile: ".m3u / .pls / .xspf / .asx hochladen",
          btnImportM3uText: "Playlist importieren",
          errM3uEmpty: "Bitte zuerst Playlist-Text (#EXTM3U / PLS / XSPF / ASX) einfügen oder eine .m3u- / .m3u8- / .pls- / .xspf- / .asx-Datei wählen.",
          errM3uFileRead: "Die ausgewählte Playlist-Datei konnte nicht gelesen werden.",
          m3uFilterPlaceholder: "Sender oder Gruppe filtern\u2026",
          m3uGroupAll: "Alle Gruppen",
          m3uNoMatchingChannels: "Keine Sender entsprechen deinem aktuellen Filter.",
          btnFavAdd: "Zu lokalen Favoriten hinzufügen",
          btnFavRemove: "Aus lokalen Favoriten entfernen",
          personalLibHeading: "Favoriten & Verlauf",
          personalLibFavsTab: "Favoriten",
          personalLibHistTab: "Verlauf",
          btnClearHistory: "Verlauf leeren",
          personalLibFavsEmpty: "Noch keine Favoriten — tippe auf \u2606 bei einem Titel, um ihn lokal im Browser zu speichern.",
          personalLibHistEmpty: "Noch keine kürzlich gespielten Titel.",
          btnRemoveFavTitle: "Eintrag entfernen",
          catalogSortAria: "Katalog sortieren",
          catalogSortRecent: "Neueste",
          catalogSortPopular: "Top Charts",
          playCountTitle: "{count} Aufrufe",
          sharedLinkReadyBadge: "Geteilter Link bereit",
          btnQueueInRoom: "+ Warteschlange ({room})",
          btnDismissSharedAria: "Geteilten Link schließen",
          upvoteQueueLabel: "Demokratische Upvote-Queue (Gäste voten kommende Tracks hoch)",
          roomUpvoteBadge: "Upvote-Queue",
          btnUpvoteItemTitle: "Track in Warteschlange hochvoten",
          btnUnvoteItemTitle: "Eigene Stimme entfernen",
          msgVoteUpdated: "Stimme aktualisiert ({votes}) \u2713",
          errVoteFallback: "Stimme konnte nicht gesendet werden (HTTP {status}).",
          errVoteNetwork: "Netzwerkfehler beim Abstimmen.",
          liveChannelsHeading: "Live-DJ-Kanäle",
          liveChannelsRefreshBtn: "Aktualisieren",
          liveStatusOnAir: "ON AIR",
          liveStatusOffline: "OFFLINE",
          btnSendLiveToRoom: "Live an {room} senden",
          dspControlsLabel: "Audio-DSP",
          dspPitchLabel: "Tonhöhe",
          dspSpeedLabel: "Tempo",
          dspNormalizeLabel: "Lautstärke-Norm",
          pillDspNorm: "NORM",
          roomBrandingHeading: "Event-Studio (60s-Branding)",
          studioLayoutAtlas: "Atlas 2048",
          studioLayoutTheme: "Design",
          studioAtlasHeading: "Bühnen-Atlas (Logo · Poster · Banner)",
          studioSlotLogo: "Logo",
          studioSlotPoster: "Poster",
          studioSlotBanner: "Bühnen-Banner",
          studioSlotLogoHint: "PNG / JPG",
          studioSlotPosterHint: "1:1 / 16:9",
          studioSlotBannerHint: "2:1 Banner",
          studioSlotCleared: "Entfernt (anwenden)",
          studioSlotMarkedClear: "Slot zum Entfernen vorgemerkt — tippe auf „Studio-Atlas & Design anwenden“.",
          studioSlotLogoAria: "Logo-Bild auswählen",
          studioSlotPosterAria: "Poster-Bild auswählen",
          studioSlotBannerAria: "Bühnen-Banner-Bild auswählen",
          studioClearSlotTitle: "Bild-Slot leeren",
          studioClearLogoAria: "Logo-Slot leeren",
          studioClearPosterAria: "Poster-Slot leeren",
          studioClearBannerAria: "Banner-Slot leeren",
          studioVenueModeLabel: "Venue-Modus",
          venueModeDefault: "Standard",
          venueModeClub: "Club",
          venueModeBar: "Bar",
          venueModeCinema: "Kino",
          venueModeKaraoke: "Karaoke",
          venueModePanel: "Panel",
          venueModeExpo: "Expo",
          studioColorsLabel: "Markenfarben & Paletten",
          studioColorALabel: "Farbe A",
          studioColorBLabel: "Farbe B",
          studioColorAuto: "Auto",
          studioClearColorsBtn: "Auto",
          studioClearColorsTitle: "Markenfarben auf Automatik zurücksetzen",
          paletteCyberNeon: "Cyber-Neon",
          paletteGoldGala: "Gold-Gala",
          paletteClubEmerald: "Club-Smaragd",
          paletteCrimsonTheater: "Karmesin-Kino",
          paletteArcticHolo: "Arktis-Holo",
          studioEventTitleLabel: "Event-Titel (max. 80)",
          studioEventTitlePlaceholder: "z. B. Midnight Rooftop Party",
          studioEventTickerLabel: "Live-Ticker (max. 160)",
          studioEventTickerPlaceholder: "z. B. DJ-Sets ab 22:00 · Songwünsche offen!",
          studioSaveThemeBtn: "Design sofort speichern",
          studioApplyAtlasBtn: "Studio-Atlas & Design anwenden",
          studioAtlasApplying: "Wende Studio an\u2026",
          studioThemeSaving: "Speichere Raum-Design für {room}\u2026",
          studioThemeSavedOk: "Event-Design & Texte aktualisiert \u2713",
          studioAtlasSaving: "Erstelle 2048px-Bühnen-Atlas für {room}\u2026",
          studioAtlasAppliedOk: "Studio-Atlas & Design aktiv \u2713",
          errStudioThemeFallback: "Raum-Design für {room} konnte nicht gespeichert werden (HTTP {status}).",
          errStudioThemeNetwork: "Netzwerkfehler beim Speichern des Raum-Designs.",
          errStudioAtlasFallback: "Studio-Atlas für {room} konnte nicht angewendet werden (HTTP {status}).",
          errStudioAtlasNetwork: "Netzwerkfehler beim Hochladen des Studio-Atlas.",
          studioResizingImage: "Optimiere großes Foto für schnellen VRChat-Upload\u2026",
          studioImageResizedOk: "Foto optimiert & bereit — tippe auf „Studio-Atlas & Design anwenden“.",
          studioImageReadyOk: "Bild bereit — tippe auf „Studio-Atlas & Design anwenden“.",
          studioLegacySummary: "Einzel-Poster Schnell-Upload (Klassisch)",
          roomBrandingBadgeGlobal: "Global",
          roomBrandingBadgeCustom: "Eigenes Poster",
          roomBrandingBadgeNone: "Ausgeblendet",
          roomBrandingModeLabel: "Idle-Screen-Modus",
          roomBrandingOptGlobal: "Global (Server-Standard)",
          roomBrandingOptCustom: "Eigenes Raum-Poster",
          roomBrandingOptNone: "Ausgeblendet (Dunkler Idle-Screen)",
          roomBrandingPreviewNone: "Standard-Leerlaufbild (kein Poster)",
          roomBrandingPreviewHidden: "Globales Branding für diesen Raum ausgeblendet",
          roomBrandingFileLabel: "Raum-Poster-Bild (PNG / JPEG, max. 2 MB)",
          roomBrandingUploadBtn: "Raum-Poster hochladen",
          roomBrandingUploading: "Lade hoch\u2026",
          roomBrandingResetBtn: "Auf Global zurücksetzen",
          roomBrandingResetting: "Setze zurück\u2026",
          roomBrandingPinNotice: "Gib oben die 4-stellige Raum-PIN ein, um das Raum-Branding zu ändern.",
          roomBrandingPinRequiredAdmin: "Dieser Server verlangt eine 4-stellige Raum-PIN für Raum-Branding — setze und gib oben eine PIN ein.",
          roomBrandingPickFilePrompt: "Wähle unten ein PNG-/JPEG-Bild aus und klicke auf „Raum-Poster hochladen“.",
          roomBrandingModeSaving: "Aktualisiere Branding-Modus für {room}\u2026",
          roomBrandingModeSaved: "Raum-Branding-Modus aktualisiert \u2713",
          roomBrandingUploadedOk: "Eigenes Raum-Poster hochgeladen und aktiv \u2713",
          roomBrandingResetOk: "Raum-Branding auf Global zurückgesetzt \u2713",
          errRoomBrandingDisabled: "Raum-spezifisches Idle-Branding ist auf diesem Server deaktiviert.",
          errRoomBrandingNoFile: "Bitte zuerst eine PNG- oder JPEG-Bilddatei auswählen.",
          errRoomBrandingType: "Es werden nur PNG- oder JPEG-Bilder unterstützt.",
          errRoomBrandingSize: "Die Bilddatei überschreitet das Limit von 2 MB.",
          errRoomBrandingRead: "Die ausgewählte Bilddatei konnte nicht gelesen werden.",
          errRoomBrandingModeFallback: "Branding-Modus für {room} konnte nicht aktualisiert werden (HTTP {status}).",
          errRoomBrandingModeNetwork: "Netzwerkfehler beim Aktualisieren des Raum-Brandings.",
          errRoomBrandingUploadFallback: "Raum-Poster für {room} konnte nicht hochgeladen werden (HTTP {status}).",
          errRoomBrandingUploadNetwork: "Netzwerkfehler beim Hochladen des Raum-Posters.",
          errRoomBrandingResetFallback: "Raum-Branding für {room} konnte nicht zurückgesetzt werden (HTTP {status}).",
          errRoomBrandingResetNetwork: "Netzwerkfehler beim Zurücksetzen des Raum-Brandings.",
          tabRadio: "Web Radio",
          tabLists: "Server-Kataloge",
          listsTabHeading: "Server-Kataloge",
          listsTabDesc: "Durchsuche alle auf diesem Server eingerichteten Kataloge (Karaoke Mugen, IPTV/M3U, Filme, Audio & Jellyfin/Plex/Subsonic) direkt vom Smartphone aus.",
          listsCountBadge: "{count} Einträge",
          listsValidationSummary: "Quellprüfung: {passed} OK \u00b7 {failed} Fehler \u00b7 {waiting} Offen",
          listsSearchPlaceholder: "Server-Kataloge filtern (Titel, Sender, Genre)\u2026",
          listsSearchBtn: "Filtern",
          listsRefreshBtn: "Aktualisieren",
          listsSourceChipsAria: "Server-Katalog-Auswahl",
          listsAllChip: "Alle ({count})",
          listsLoading: "Lade Server-Kataloge\u2026",
          listsEmptyNoCatalogs: "Noch keine Server-Kataloge eingerichtet. Admins können im NethServer-Cockpit unter „Server-Listen“ öffentliche CDNs, Karaoke, IPTV, Jellyfin, Plex oder Subsonic hinzufügen.",
          listsEmptyFilter: "Keine passenden Einträge im gewählten Katalog gefunden.",
          listsSummaryPage: "Zeige {count} Einträge ({total} gesamt).",
          listsSummarySearch: "{count} passende Katalog-Einträge gefunden.",
          listsPrevPage: "\u2039 Zurück",
          listsNextPage: "Weiter \u203a",
          listsPageOf: "Seite {page} / {total}",
          errListsLoadFallback: "Server-Kataloge konnten nicht geladen werden (HTTP {status}).",
          errListsNetwork: "Netzwerkfehler beim Laden der Server-Kataloge.",
          radioTabHeading: "24/7 Web Radio",
          radioTabDesc: "Entdecke kuratierte 24/7-HTTPS-Sender und über 40.000 Live-Streams. Spiele sofort im VRChat-Raum mit automatischem AudioLink & GPU-Visualizer ab oder setze jeden Sender als 24/7 Auto-DJ.",
          radioInWorldPublished: "In-World-Playlists: {count} Sender",
          radioInWorldOff: "In-World-Playlists: Aus",
          radioTargetRoom: "Ziel: {room}",
          radioSearchPlaceholder: "40.000+ Radiosender durchsuchen (Sendername, Genre, Stadt)\u2026",
          radioSearchBtn: "Suchen",
          radioGenreChipsAria: "Radio-Genre-Filter",
          radioGenreTop: "Top",
          radioGenreLofi: "Lo-Fi",
          radioGenreSynthwave: "Synthwave",
          radioGenreEdm: "EDM / Club",
          radioGenreChillout: "Chillout",
          radioGenrePop: "Pop",
          radioGenreRock: "Rock",
          radioGenreJazz: "Jazz",
          radioGenreAnime: "Anime / J-Pop",
          radioGenreGerman: "Deutsch",
          btnSetAutoDj: "\uD83D\uDCFB 24/7 Auto-DJ",
          titleSetAutoDjInRoom: "Als 24/7 Auto-DJ in {room} setzen",
          btnAutoDjOk: "Auto-DJ \u2713",
          msgRadioFoundOne: "1 Radiosender bereit.",
          msgRadioFoundMany: "{count} Radiosender bereit.",
          msgRadioCuratedFallback: "Zeige kuratierte 24/7-Sender (Live-Verzeichnis vorübergehend nicht erreichbar).",
          radioEmpty: "Keine passenden Radiosender gefunden. Probiere einen anderen Genre-Chip oder Suchbegriff.",
          errRadioLoadFallback: "Radiosender konnten nicht geladen werden (HTTP {status}).",
          errRadioNetwork: "Netzwerkfehler beim Laden der Radiosender.",
          roomAutoDjBadgeActive: "Auto-DJ: {title}",
          roomAutoDjBadgeOff: "Auto-DJ: Aus",
          roomAutoDjHeading: "24/7 Auto-DJ",
          roomAutoDjModeLabel: "Auto-DJ-Modus",
          roomAutoDjOptGlobal: "Globaler Standard (Server)",
          roomAutoDjOptCustom: "Eigener Sender / Stream",
          roomAutoDjOptOff: "Aus (Für diesen Raum deaktiviert)",
          roomAutoDjPresetLabel: "Schnellauswahl Radio-Preset",
          roomAutoDjPresetPlaceholder: "24/7-Radio-Preset auswählen\u2026",
          roomAutoDjUrlLabel: "Eigene Stream-URL",
          roomAutoDjUrlPlaceholder: "https://stream.example.com/radio.mp3",
          roomAutoDjTitleLabel: "Sender- / Titelname",
          roomAutoDjTitlePlaceholder: "z. B. Nightride FM",
          roomAutoDjSaveBtn: "Speichern & Starten",
          roomAutoDjOffBtn: "Ausschalten",
          roomAutoDjStateActive: "AKTIV",
          roomAutoDjStateStandby: "BEREIT",
          roomAutoDjStateOff: "AUS",
          msgAutoDjSaving: "Aktualisiere 24/7 Auto-DJ für {room}\u2026",
          msgAutoDjSaved: "24/7 Auto-DJ in {room} aktiv: {title} \u2713",
          msgAutoDjGlobalSaved: "{room} nutzt jetzt die globale Server-Auto-DJ-Einstellung \u2713",
          msgAutoDjTurnedOff: "24/7 Auto-DJ für {room} ausgeschaltet \u2713",
          errAutoDjUrlRequired: "Bitte ein Radio-Preset wählen oder eine gültige http://- oder https://-Stream-URL eingeben.",
          errAutoDjSaveFallback: "Auto-DJ konnte für {room} nicht aktualisiert werden (HTTP {status}).",
          errAutoDjNetwork: "Netzwerkfehler beim Aktualisieren des Raum-Auto-DJ.",
          roomDisplayHeading: "Raum-Display & Show-Steuerung",
          roomDisplaySeqBadge: "Live #{seq}",
          displayVisLabel: "Visualizer-Stil",
          displayLightshowLabel: "Club-Lightshow DMX",
          displayAmbilightLabel: "Screen-Ambilight",
          displayStereoLabel: "3D-Stereo-Modus",
          displayAspectLabel: "Seitenverhältnis",
          displayOptInherit: "In-World beibehalten",
          displayVisSpectrum: "Spektrum",
          displayVisRadial: "Radial",
          displayVisWave: "Welle",
          displayVisSynthwave: "Synthwave",
          displayVisPlasma: "Plasma",
          displayLightAuto: "Auto",
          displayLightRave: "Rave",
          displayLightLaser: "Laser",
          displayLightChill: "Chill",
          displayLightStrobe: "Strobe",
          displayLightOff: "Aus",
          displayAmbiOff: "Aus",
          displayAmbiSubtle: "Dezent",
          displayAmbiVivid: "Intensiv",
          displayStereo2d: "2D",
          displayStereoSbs: "SBS",
          displayStereoOu: "Over-Under",
          displayAspectAuto: "Auto",
          displayAspectFill: "Füllen",
          roomDisplayResetBtn: "Alles auf In-World zurücksetzen",
          roomDisplayPinNotice: "Gib oben die 4-stellige Raum-PIN ein, um Display- & Show-Steuerung zu ändern.",
          roomDisplaySaving: "Aktualisiere Display-Steuerung für {room}\u2026",
          roomDisplaySavedOk: "Raum-Display & Show-Steuerung aktualisiert \u2713",
          roomDisplayResetOk: "Display-Steuerung auf In-World zurückgesetzt \u2713",
          errDisplaySaveFallback: "Display-Steuerung konnte für {room} nicht aktualisiert werden (HTTP {status}).",
          errDisplayNetwork: "Netzwerkfehler beim Aktualisieren der Display-Steuerung.",
          roomShutdownBadge: "GESPERRT",
          roomShutdownTitle: "Creator-Lockdown aktiv",
          roomMaintenanceBadge: "WARTUNG",
          roomMaintenanceTitle: "Geplante Wartung",
          roomShutdownDefaultReason: "Diese Lobby wurde durch den Creator oder Administrator gesperrt.",
          errRoomShutdown: "Dieser Raum wurde durch den Creator gesperrt (Lockdown aktiv).",
          roomPanicBadge: "Panic-Lockdown",
          roomModHeading: "Event-Moderation & Gruppen-Rechte",
          roomModSeqBadge: "Mod #{seq}",
          roomModMatchHash: "Privacy-Hash",
          roomModMatchPlain: "Klartext",
          roomModRosterCounts: "Staff {staff} \u00b7 VIP {vip} \u00b7 Gesperrt {blocked}",
          modGroupControlLabel: "Gruppen-Steuerungsrechte",
          modOptInherit: "Erben (Inherit)",
          modOptOn: "EIN",
          modOptOff: "AUS",
          modGroupOpen: "Alle",
          modGroupStaffOnly: "Nur Staff",
          modGroupLeadOnly: "Nur Lead Staff",
          modSpawnProtectionLabel: "Spawn-Schutz (Gate)",
          modControlBoothLabel: "Control-Booth-Sperre",
          modPanicLockdownLabel: "Panic-Lockdown",
          modStaffListLabel: "Event-Staff / Mods (1 DisplayName pro Zeile)",
          modVipListLabel: "VIP / DJ Gästeliste (1 DisplayName pro Zeile)",
          modBlockedListLabel: "Raum-Sperrliste (1 DisplayName pro Zeile)",
          modNamesPlaceholder: "Ein VRChat-DisplayName pro Zeile",
          modBroadcastLabel: "Live-Welt-Broadcast (max. 120 Zeichen)",
          modBroadcastPlaceholder: "z. B. DJ-Set startet in 5 Minuten!",
          modBroadcastBtn: "An Welt senden",
          modLastBroadcastPrefix: "Letzter Broadcast: {text}",
          modSaveBtn: "Moderation speichern",
          modResetBtn: "Moderation zurücksetzen",
          modPinNotice: "Gib oben die 4-stellige Raum-PIN ein, um Event-Moderation & Gruppen-Rechte zu ändern.",
          modSaving: "Speichere Moderation für {room}\u2026",
          modSavedOk: "Event-Moderation & Gruppen-Rechte gespeichert \u2713",
          modBroadcastSending: "Sende Live-Broadcast an {room}\u2026",
          modBroadcastSentOk: "Live-Broadcast an Welt gesendet \u2713",
          errModBroadcastEmpty: "Bitte zuerst eine Broadcast-Nachricht eingeben.",
          modResetting: "Setze Moderation für {room} zurück\u2026",
          modResetOk: "Event-Moderation zurückgesetzt \u2713",
          errModSaveFallback: "Moderation konnte für {room} nicht gespeichert werden (HTTP {status}).",
          errModNetwork: "Netzwerkfehler beim Speichern der Moderation.",
          errModResetFallback: "Moderation konnte für {room} nicht zurückgesetzt werden (HTTP {status}).",
          errModResetNetwork: "Netzwerkfehler beim Zurücksetzen der Moderation.",
          roomPushTitle: "Lobby Push-Benachrichtigung (Alle Spieler)",
          roomPushHint: "Erscheint auf dem VR-HUD & Screens aller Spieler in dieser Lobby inkl. Signalton.",
          roomPushPlaceholder: "z. B. DJ-Set startet in 5 Minuten!",
          roomPushBtn: "Push senden",
          roomPushPreset0: "Show startet in 5 Min!",
          roomPushPreset1: "Kurze Pause (5 Min)",
          roomPushPreset2: "Neuer DJ live auf der Stage!",
          roomPushLastPrefix: "Letzter Lobby-Push #{seq}: {text}",
          roomPushLivePrefix: "Lobby-Push #{seq}: {text}",
          roomPushSeqPill: "Push #{seq}",
          roomPushSending: "Sende Push-Benachrichtigung an {room}\u2026",
          roomPushSentOk: "Push-Benachrichtigung an alle Spieler in der Lobby gesendet \u2713",
          errRoomPushEmpty: "Bitte zuerst eine Push-Nachricht eingeben."
        },
        ja: {
          pageTitle: "VR-Video — グローバルカタログ＆Webリモート",
          heroTitle: "VR-Video — グローバルカタログ",
          heroSub: "ライブ検索・VRChatルーム用スマホリモート＆コミュニティカタログ",
          langSelectAria: "言語",
          tabRemote: "ライブ検索＆リモート",
          tabCatalog: "グローバルカタログ",
          tabRelay: "直接フォールバックリンク",
          bannerUniversalLead: "PC・Quest・iOS対応：",
          bannerUniversalMid1: "ワンクリックで",
          bannerUniversalSources: "YouTube・Twitch・SoundCloud・Spotify・カラオケ",
          bannerUniversalMid2: "やメディアサーバーのコンテンツをVRChatルームで直接再生 — ローカルの",
          bannerUniversalTail: "をPCやヘッドセットに入れる必要はありません。",
          roomBoundPrefix: "QRリモート接続中：",
          roomBoundHint: "選んだメディアは数秒でVRChatインスタンスに届きます。",
          roomsDisabledNotice: "Webリモートルームは現在管理者により無効化されています。",
          roomLiveActiveAgo: "VRChat 接続中（{seconds}秒前）",
          roomLiveActive: "VRChat 接続中",
          roomLiveOffline: "ワールド未接続",
          roomTargetLabel: "送信先のVRChatルーム（Room 01–512）",
          roomPrevAria: "前のルーム",
          roomNumberAria: "ルーム番号 1〜512",
          roomNextAria: "次のルーム",
          roomPinLabel: "ルームPIN（任意・4桁）",
          roomPinPlaceholder: "例: 1234",
          setPinBtn: "PIN設定 / 解除",
          setPinTitle: "4桁入力でロック、空欄で解除",
          roomLabelFieldLabel: "ルームラベル（任意）",
          roomLabelPlaceholder: "例: 映画ナイト・クラブ",
          saveRoomLabelBtn: "保存",
          roomLabelSaving: "{room} のルームラベルを保存中\u2026",
          roomLabelSaved: "ルームラベルを保存しました \u2713",
          roomLabelCleared: "ルームラベルを削除しました",
          errRoomLabelSaveFallback: "{room} のルームラベルを保存できませんでした（HTTP {status}）。",
          errRoomLabelNetwork: "ルームラベル保存中にネットワークエラーが発生しました。",
          singerNameLabel: "あなたの名前 / ボーカル（任意）",
          singerNamePlaceholder: "例: Alice",
          refreshRoomBtn: "ルームを更新",
          clearRoomBtn: "キューを空にする",
          confirmClearRoom: "{room} のキューをすべて削除しますか？",
          roomClearing: "{room} のキューをクリア中\u2026",
          msgRoomCleared: "{room} をクリアしました（{count}件削除）。",
          errRoomClearFallback: "{room} をクリアできませんでした（HTTP {status}）。",
          errRoomClearNetwork: "ルームキューのクリア中にネットワークエラーが発生しました。",
          pinRequiredNote: "このルームにはワールド内パネルの4桁PINが必要です。",
          roomStatusChecking: "ルーム状態を確認中\u2026",
          roomStatusLoading: "{room} を読み込み中\u2026",
          roomStatusDisabled: "{room} は無効です。",
          roomStatusCountOne: "{room} \u00b7 キューに1件",
          roomStatusCountMany: "{room} \u00b7 キューに{count}件",
          roomStatusReady: "{room} の準備ができました。",
          roomStatusUnavailable: "{room} の状態は現在取得できません。",
          roomRev: "Rev #{rev}",
          roomQueueEmpty: "このルームにはまだ項目がありません — 下からメディアを検索して「今すぐ再生」または「+ キュー」を押してください。",
          pillPlayNow: "今すぐ",
          defaultMediaTitle: "メディア",
          liveSearchHeading: "ライブ検索（メディアサーバー・YouTube・Twitch・SoundCloud・カラオケ）",
          liveSearchDesc: "接続済みのJellyfin・カタログ、YouTube、Twitch、SoundCloud、カラオケをスマホやPCから検索し、Spotify・RTSP・RTMP・SRT・.mpd・.ts・.m3u・.pls・Web配信URLを貼り付けてVRChatルームに即再生・キュー追加できます。",
          searchDisabledNotice: "公開ライブ検索は現在管理者により無効化されています。",
          liveQueryPlaceholder: "タイトル・YouTube・Twitch・RTSP / RTMP / SRT / .mpd / .ts / .m3u / .pls / URL\u2026",
          searchBtn: "検索",
          filterChipsAria: "検索フィルター",
          statusFilterChipsAria: "ソース検証ステータスフィルター",
          statusFilterAll: "すべて",
          statusFilterPassed: "合格 (Passed)",
          statusFilterFailed: "失敗 / 無効",
          statusFilterWaiting: "待機中",
          filterAll: "すべて",
          filterMovies: "映画",
          filterSeries: "シリーズ",
          filterMusic: "音楽",
          filterYoutube: "YouTube",
          filterTwitch: "Twitch",
          filterSoundcloud: "SoundCloud",
          filterKaraoke: "カラオケ",
          filterKaramoe: "カラオケカタログ (24k+)",
          directUrlDetected: "直接URLを検出：",
          btnResolveSpotify: "Spotify を解析 / インポート",
          btnResolving: "解析中\u2026",
          msgResolvingSpotify: "Spotifyのメタデータを取得し、再生可能な音源を検索中\u2026",
          msgSpotifyResolvedOne: "Spotifyの1曲を解析しました。再生できます。",
          msgSpotifyResolvedMany: "Spotify 解析完了：{count}曲マッチしました。",
          spotifyTrackCountOne: "1曲",
          spotifyTrackCountMany: "{count}曲",
          btnQueueAllInRoom: "すべてを {room} のキューに追加",
          msgSpotifyQueueingAll: "Spotifyの曲をキューに追加中（{done}/{total}）\u2026",
          msgSpotifyQueuedAll: "{room} に {count}曲を追加しました！",
          spotifyNoMatch: "再生候補なし",
          spotifyEmptyTracks: "このSpotifyリンクに曲が見つかりませんでした。",
          errSpotifyResolveFallback: "Spotifyリンクを解析できませんでした（HTTP {status}）。",
          errSpotifyResolveNetwork: "Spotifyリンク解析中にネットワークエラーが発生しました。",
          errSpotifyQueueAllNone: "キューに追加できるマッチ済みの曲がありません。",
          btnPlayNowInRoom: "{room} で今すぐ再生",
          titlePlayNowInRoom: "{room} で今すぐ再生",
          btnPlayNow: "今すぐ再生",
          btnQueue: "+ キュー",
          titleQueueInRoom: "{room} のキューに追加",
          btnAddCatalog: "+ カタログ",
          btnGlobalCatalog: "+ グローバルカタログ",
          errRoomsDisabled: "このサーバーではWebリモートルームが無効です。",
          errPinInvalid: "ルームPINは4桁の数字で入力してください（解除する場合は空欄）。",
          btnSaving: "保存中\u2026",
          pinSetting: "{room} のPINを設定中\u2026",
          pinRemoving: "{room} のPINを解除中\u2026",
          pinActive: "ルームPIN有効 \u2713",
          pinRemoved: "ルームPINを解除しました",
          errPinSaveFallback: "{room} のPINを保存できませんでした（HTTP {status}）。",
          errPinNetwork: "ルームPIN保存中にネットワークエラーが発生しました。",
          errNoPlayableUrl: "この結果には再生可能なURLが含まれていません。",
          btnStarting: "開始中\u2026",
          btnSending: "送信中\u2026",
          msgStartingNow: "{room} で今すぐ再生を開始中\u2026",
          msgAddingToQueue: "{room} のキューに追加中\u2026",
          slotSuffix: "（スロット #{slot}）",
          msgStartedNow: "{room} で再生を開始しました{slot}...",
          msgQueued: "{room} のキューに追加しました{slot}...",
          btnStartedOk: "再生開始 \u2713",
          btnQueuedOk: "追加済み \u2713",
          errSendRoomFallback: "{room} に送信できませんでした（HTTP {status}）。",
          errSendRoomNetwork: "{room} への送信中にネットワークエラーが発生しました。",
          errCatalogNoUrl: "カタログ用の有効なURLがありません。",
          errCatalogPasscodeFirst: "先に「グローバルカタログ」タブでコミュニティパスコードを入力してください。",
          msgAddingCatalog: "グローバルカタログに追加中\u2026",
          msgAddedCatalog: "グローバルカタログに追加しました{slot}。",
          btnInCatalogOk: "登録済み \u2713",
          errAddCatalogFallback: "カタログに追加できませんでした。",
          errAddCatalogNetwork: "カタログ保存中にネットワークエラーが発生しました。",
          defaultEpisodeTitle: "エピソード",
          defaultSeriesName: "シリーズ",
          defaultUnknownTitle: "タイトル不明",
          pillSeries: "シリーズ",
          seasonLabel: "シーズン {n}",
          seasonSpecials: "スペシャル",
          seasonCountOne: "1シーズン",
          seasonCountMany: "{n}シーズン",
          episodeCountOne: "1エピソード",
          episodeCountMany: "{n}エピソード",
          seasonsAria: "シーズン",
          seasonAll: "すべて",
          seriesEmptyQuery: "「{query}」に一致するシリーズは見つかりませんでした。",
          seriesEmptyAll: "接続済みのサーバーリストにシリーズが見つかりませんでした。",
          searchEmptyQuery: "「{query}」の検索結果はありません。",
          searchEmptyHint: "上に検索語（映画名・シリーズ・曲名・YouTube検索・Twitchチャンネル名など）を入力するか、「シリーズ」をクリックしてください。",
          errSearchDisabled: "公開ライブ検索は現在無効です。",
          msgLoadingSeriesQuery: "「{query}」のシリーズを読み込み中\u2026",
          msgLoadingSeriesAll: "すべてのシリーズを読み込み中\u2026",
          errSeriesDisabledFallback: "このサーバーではシリーズ表示が無効です。",
          msgSeriesFoundOne: "1件のシリーズが見つかりました。",
          msgSeriesFoundMany: "{count}件のシリーズが見つかりました。",
          errSeriesLoadFallback: "シリーズを読み込めませんでした（HTTP {status}）。",
          errSeriesNetwork: "シリーズ読み込み中にネットワークエラーが発生しました。",
          msgSearchingQuery: "「{query}」を検索中\u2026",
          errSearchDisabledFallback: "このサーバーではライブ検索が無効です。",
          msgResultsFoundOne: "1件見つかりました。",
          msgResultsFoundMany: "{count}件見つかりました。",
          errSearchFallback: "検索に失敗しました（HTTP {status}）。",
          errSearchNetwork: "ライブ検索中にネットワークエラーが発生しました。",
          catalogDescBefore: "YouTube動画・ライブ、Twitchライブ配信（twitch.tv/channel）、音声（MP3/OGG/WAV/FLAC・自動ビジュアライザー対応）、または動画URLをここに追加できます。登録されたリンクは即座にグローバルカタログに反映され、VR-Videoプレイヤー（PC・Quest・iOS）対応の全VRChatワールドで",
          catalogPlaylistsLabel: "プレイリスト",
          catalogDescAfter: " から再生できます。",
          catalogDisabledNotice: "公開投稿は現在管理者により無効化されています。",
          subUrlLabel: "メディアURL（YouTube・Twitchライブ・MP3・MP4 など）*",
          subUrlPlaceholder: "https://www.youtube.com/watch?v=... または twitch.tv/channel または https://.../song.mp3",
          subTitleLabel: "タイトル（任意 — 未入力時はURLから自動取得）",
          subTitlePlaceholder: "例: Lo-Fi Beats Mix",
          subArtistLabel: "アーティスト / チャンネル（任意）",
          subArtistPlaceholder: "例: Synthwave Radio",
          subMediaLabel: "メディア種別",
          mediaOptAuto: "自動判別",
          mediaOptVideo: "動画",
          mediaOptAudio: "音声のみ（画面ビジュアライザー）",
          mediaOptLive: "ライブ配信",
          subByLabel: "あなたの名前 / ニックネーム（任意）",
          subByPlaceholder: "VRChat名",
          subPasscodeLabel: "コミュニティパスコード *",
          subPasscodePlaceholder: "サーバー管理者のパスコード",
          submitBtn: "グローバルカタログに追加",
          refreshCatalogBtn: "カタログを更新",
          catalogHeading: "現在のコミュニティカタログ",
          catalogSearchPlaceholder: "検索...",
          catalogSafetyMeta: "安全制限：1人あたり {burst}件/分・{perHour}件/時 \u00b7 全体 {globalPerHour}件/時 \u00b7 最新{inWorldSlots}件をワールド内プレイリストに同期（全件検索＆ルーム再生対応）",
          btnLoadMoreCatalog: "さらに表示（残り{remaining}件）",
          catalogEmptyFiltered: "一致する項目が見つかりませんでした。",
          catalogEmptyAll: "まだコミュニティ項目がありません — 上から最初のリンクを登録しましょう！",
          slotPill: "スロット #{slot}",
          submittedBy: "投稿者: {name}",
          btnPlayNowRoomShort: "今すぐ再生 ({room})",
          btnCopyUrl: "URLをコピー",
          msgSlotLinkCopied: "スロットリンクをコピーしました: {url}",
          errCatalogLoad: "コミュニティカタログを読み込めませんでした。",
          errInvalidMediaUrl: "有効な http://、https://、rtsp://、rtmp:// URL（または youtube.com / twitch.tv/channel）を入力してください。",
          msgCheckingSavingUrl: "URLを確認して保存中...",
          msgCatalogAlreadyExisted: "このURLはすでにカタログにあり、先頭に移動しました{slot}。",
          msgCatalogSaved: "保存しました！すべてのVRChatワールドのカタログから利用できます{slot}。",
          errSaveFallback: "保存中にエラーが発生しました。",
          errSubmitNetwork: "送信中にネットワークエラーが発生しました。",
          relayDesc: "グローバルカタログに追加せず一度だけ再生したいリンク向け：YouTube・Twitchライブ配信・メディアURLを直接VRChat用フォールバックリンクに変換し、プレイヤーのURL欄に貼り付けられます。",
          relayUrlLabel: "メディアURL（YouTube・Twitch・RTSP・RTMP・SRT・.mpd・.ts・Web配信）",
          relayUrlPlaceholder: "https://www.youtube.com/watch?v=... または rtsp://... / srt://... / https://.../live.mpd",
          relayPlatformLabel: "対象プラットフォーム",
          platformPc: "PC（標準 / 1080p）",
          platformAndroid: "Quest / Android（HTTPS H.264）",
          platformIos: "iOS（HTTPS H.264 / HLS）",
          relayModeLabel: "モード",
          relayModeAuto: "自動（動画 / 音声ビジュアライザー）",
          relayModeAudio: "音声のみ（ビジュアライザー強制）",
          relayOutputLabel: "生成されたVRChatフォールバックリンク",
          relayOutputPlaceholder: "上にURLを貼り付けてください...",
          btnCopyLink: "リンクをコピー",
          btnClear: "クリア",
          errRelayInvalidUrl: "完全な http://、https://、rtsp://、rtmp:// URL（または youtube.com / twitch.tv/channel）を入力してください。",
          msgFallbackLinkCopied: "フォールバックリンクをコピーしました — VRChatプレイヤーに貼り付けてください！",
          footerChecking: "サーバーステータスを確認中\u2026",
          footerHealthStatus: "yt-dlp {ytdlp} \u00b7 カタログスロット {catalog} \u00b7 サーバーリストスロット {serverList}",
          footerUnreachable: "サーバーステータスに接続できません",
          footerTagline: "プロトコル v1 \u00b7 VRChatに直接同期",
          donateBtnLabel: "PayPal で支援",
          donateTooltip: "PayPal でサーバー運用と VR-Video の継続開発を支援",
          donateFooterHint: "サーバー運用と開発を支援する:",
          donateFooterLink: "PayPal で寄付",
          roomHostModeBadge: "ホストモード",
          roomEventSyncBadge: "イベント同期",
          hostControlsHeading: "ホスト＆イベント設定",
          hostOnlyLabel: "ホスト専用コントロール（ゲストはキュー追加のみ・ルームPIN必須）",
          guestMaxLabel: "ゲストキュー上限（1〜16）",
          eventSyncLabel: "ウォッチパーティー同期（全VRChatインスタンスを同期）",
          saveHostPolicyBtn: "ホスト＆イベント設定を保存",
          hostPolicySaving: "{room} のホスト設定を保存中\u2026",
          hostPolicySaved: "ホスト＆イベント設定を保存しました \u2713",
          errHostPolicyFallback: "{room} のホスト設定を保存できませんでした（HTTP {status}）。",
          errHostPolicyNetwork: "ホスト設定の保存中にネットワークエラーが発生しました。",
          btnPlayNextTitle: "次に再生へ移動",
          btnRemoveItemTitle: "キューから削除",
          msgItemMovedNext: "曲を「次に再生」に移動しました \u2713",
          errItemMoveFallback: "キューの並び替えに失敗しました（HTTP {status}）。",
          errItemMoveNetwork: "キューの並び替え中にネットワークエラーが発生しました。",
          msgItemRemoved: "キューから曲を削除しました \u2713",
          errItemRemoveFallback: "キュー項目の削除に失敗しました（HTTP {status}）。",
          errItemRemoveNetwork: "キュー項目の削除中にネットワークエラーが発生しました。",
          pillVocalReduce: "伴奏",
          filterRadio: "ラジオ",
          msgLoadingRadioStations: "ライブインターネットラジオ局を読み込み中\u2026",
          vocalReduceLabel: "インストゥルメンタル（Beta）— 音楽・カラオケ曲のボーカルを軽減",
          pillPlaylist: "プレイリスト",
          btnImportPlaylist: "プレイリストをインポート",
          msgResolvingPlaylist: "プレイリストの曲を読み込み中\u2026",
          msgPlaylistResolvedOne: "プレイリスト読込完了：1曲再生可能。",
          msgPlaylistResolvedMany: "プレイリスト読込完了：{count}曲再生可能。",
          playlistEmptyTracks: "このプレイリストに再生可能な曲が見つかりませんでした。",
          errPlaylistResolveFallback: "プレイリストを読み込めませんでした（HTTP {status}）。",
          errPlaylistResolveNetwork: "プレイリスト読込中にネットワークエラーが発生しました。",
          msgPlaylistQueueingAll: "プレイリスト曲をキューに追加中（{done}/{total}）\u2026",
          errPlaylistQueueAllNone: "キューに追加できるプレイリスト曲がありません。",
          btnM3uImportChip: "M3U / IPTV",
          m3uImportTitle: "M3U / IPTV プレイリスト読込",
          m3uImportDesc: "#EXTM3U・.pls・.xspf・.asx プレイリストを貼り付けるか、ローカルの .m3u / .m3u8 / .pls / .xspf / .asx ファイルを選択してチャンネルをVRChatルームに送信できます。",
          m3uTextPlaceholder: "#EXTM3U\n#EXTINF:-1 group-title=\"Live\",Channel 1\nhttps://example.com/live.m3u8",
          btnUploadM3uFile: ".m3u / .pls / .xspf / .asx をアップロード",
          btnImportM3uText: "プレイリストをインポート",
          errM3uEmpty: "先にプレイリスト（#EXTM3U / PLS / XSPF / ASX）を貼り付けるか、.m3u / .m3u8 / .pls / .xspf / .asx ファイルを選択してください。",
          errM3uFileRead: "選択したプレイリストファイルを読み込めませんでした。",
          m3uFilterPlaceholder: "チャンネル・グループで絞り込み\u2026",
          m3uGroupAll: "すべて",
          m3uNoMatchingChannels: "条件に一致するチャンネルがありません。",
          btnFavAdd: "ローカルお気に入りに追加",
          btnFavRemove: "ローカルお気に入りから削除",
          personalLibHeading: "お気に入り＆履歴",
          personalLibFavsTab: "お気に入り",
          personalLibHistTab: "最近の履歴",
          btnClearHistory: "履歴を消去",
          personalLibFavsEmpty: "お気に入りはまだありません — 曲の \u2606 を押すとブラウザに保存されます。",
          personalLibHistEmpty: "最近の再生履歴はまだありません。",
          btnRemoveFavTitle: "項目を削除",
          catalogSortAria: "カタログの並び替え",
          catalogSortRecent: "新着順",
          catalogSortPopular: "人気チャート",
          playCountTitle: "{count}回再生",
          sharedLinkReadyBadge: "共有リンクの準備完了",
          btnQueueInRoom: "{room} のキューに追加",
          btnDismissSharedAria: "共有リンクを閉じる",
          upvoteQueueLabel: "投票キュー（ゲストが次の曲を上位に投票可能）",
          roomUpvoteBadge: "投票キュー",
          btnUpvoteItemTitle: "この曲に投票する",
          btnUnvoteItemTitle: "投票を取り消す",
          msgVoteUpdated: "投票を更新しました（{votes}票）\u2713",
          errVoteFallback: "投票を送信できませんでした（HTTP {status}）。",
          errVoteNetwork: "投票中にネットワークエラーが発生しました。",
          liveChannelsHeading: "ライブDJチャンネル",
          liveChannelsRefreshBtn: "更新",
          liveStatusOnAir: "配信中",
          liveStatusOffline: "オフライン",
          btnSendLiveToRoom: "{room} にライブ送信",
          dspControlsLabel: "オーディオDSP",
          dspPitchLabel: "ピッチ",
          dspSpeedLabel: "速度",
          dspNormalizeLabel: "音量正規化",
          pillDspNorm: "NORM",
          roomBrandingHeading: "イベントスタジオ（60秒ブランディング）",
          studioLayoutAtlas: "アトラス 2048",
          studioLayoutTheme: "テーマ",
          studioAtlasHeading: "ステージアトラス（ロゴ・ポスター・バナー）",
          studioSlotLogo: "ロゴ",
          studioSlotPoster: "ポスター",
          studioSlotBanner: "ステージバナー",
          studioSlotLogoHint: "PNG / JPG",
          studioSlotPosterHint: "1:1 / 16:9",
          studioSlotBannerHint: "2:1 バナー",
          studioSlotCleared: "削除予定（適用で反映）",
          studioSlotMarkedClear: "スロットを削除予定にしました。「スタジオアトラス＆テーマを適用」を押してください。",
          studioSlotLogoAria: "ロゴ画像を選択",
          studioSlotPosterAria: "ポスター画像を選択",
          studioSlotBannerAria: "ステージバナー画像を選択",
          studioClearSlotTitle: "画像スロットをクリア",
          studioClearLogoAria: "ロゴスロットをクリア",
          studioClearPosterAria: "ポスタースロットをクリア",
          studioClearBannerAria: "ステージバナースロットをクリア",
          studioVenueModeLabel: "ベニューモード",
          venueModeDefault: "標準",
          venueModeClub: "クラブ",
          venueModeBar: "バー",
          venueModeCinema: "シネマ",
          venueModeKaraoke: "カラオケ",
          venueModePanel: "パネル",
          venueModeExpo: "エキスポ",
          studioColorsLabel: "ブランドカラー＆パレット",
          studioColorALabel: "カラー A",
          studioColorBLabel: "カラー B",
          studioColorAuto: "自動",
          studioClearColorsBtn: "自動",
          studioClearColorsTitle: "ブランドカラーを自動にリセット",
          paletteCyberNeon: "サイバーネオン",
          paletteGoldGala: "ゴールドガラ",
          paletteClubEmerald: "クラブエメラルド",
          paletteCrimsonTheater: "クリムゾンシアター",
          paletteArcticHolo: "アークティックホロ",
          studioEventTitleLabel: "イベントタイトル（最大80文字）",
          studioEventTitlePlaceholder: "例: ミッドナイト・パーティ",
          studioEventTickerLabel: "ライブティッカー（最大160文字）",
          studioEventTickerPlaceholder: "例: DJタイム 22:00〜 リクエスト受付中！",
          studioSaveThemeBtn: "テーマを即時保存",
          studioApplyAtlasBtn: "スタジオアトラス＆テーマを適用",
          studioAtlasApplying: "スタジオ適用中\u2026",
          studioThemeSaving: "{room} のテーマを保存中\u2026",
          studioThemeSavedOk: "イベントテーマとテキストを更新しました \u2713",
          studioAtlasSaving: "{room} の2048pxステージアトラスを作成中\u2026",
          studioAtlasAppliedOk: "スタジオアトラス＆テーマを適用しました \u2713",
          errStudioThemeFallback: "{room} のテーマを保存できませんでした（HTTP {status}）。",
          errStudioThemeNetwork: "テーマ保存中にネットワークエラーが発生しました。",
          errStudioAtlasFallback: "{room} のスタジオアトラスを適用できませんでした（HTTP {status}）。",
          errStudioAtlasNetwork: "スタジオアトラスの送信中にネットワークエラーが発生しました。",
          studioResizingImage: "大きな写真をVRChat用に最適化中\u2026",
          studioImageResizedOk: "写真を最適化しました — 「スタジオアトラス＆テーマを適用」を押してください。",
          studioImageReadyOk: "画像の準備完了 — 「スタジオアトラス＆テーマを適用」を押してください。",
          studioLegacySummary: "単体ポスター高速アップロード（従来）",
          roomBrandingBadgeGlobal: "グローバル",
          roomBrandingBadgeCustom: "カスタムポスター",
          roomBrandingBadgeNone: "非表示",
          roomBrandingModeLabel: "待機画面モード",
          roomBrandingOptGlobal: "グローバル（サーバー標準）",
          roomBrandingOptCustom: "ルーム専用カスタムポスター",
          roomBrandingOptNone: "非表示（暗い待機画面）",
          roomBrandingPreviewNone: "標準の暗い待機画面（ポスターなし）",
          roomBrandingPreviewHidden: "このルームではグローバル表示を非表示にしています",
          roomBrandingFileLabel: "ルームポスター画像（PNG / JPEG・最大 2 MB）",
          roomBrandingUploadBtn: "ポスターをアップロード",
          roomBrandingUploading: "アップロード中\u2026",
          roomBrandingResetBtn: "グローバルに戻す",
          roomBrandingResetting: "リセット中\u2026",
          roomBrandingPinNotice: "ルームブランディングを変更するには上で4桁のルームPINを入力してください。",
          roomBrandingPinRequiredAdmin: "このサーバーではルームブランディングに4桁のルームPINが必要です — 上でPINを設定・入力してください。",
          roomBrandingPickFilePrompt: "下でPNG/JPEG画像を選び、「ポスターをアップロード」を押してください。",
          roomBrandingModeSaving: "{room} のブランディングモードを更新中\u2026",
          roomBrandingModeSaved: "ルームブランディングモードを更新しました \u2713",
          roomBrandingUploadedOk: "カスタムルームポスターをアップロードしました \u2713",
          roomBrandingResetOk: "ルームブランディングをグローバルに戻しました \u2713",
          errRoomBrandingDisabled: "このサーバーではルーム別ブランディングが無効です。",
          errRoomBrandingNoFile: "先にPNGまたはJPEG画像を選択してください。",
          errRoomBrandingType: "PNGまたはJPEG画像のみ対応しています。",
          errRoomBrandingSize: "画像ファイルが2 MBの上限を超えています。",
          errRoomBrandingRead: "選択した画像ファイルを読み込めませんでした。",
          errRoomBrandingModeFallback: "{room} のブランディングモードを更新できませんでした（HTTP {status}）。",
          errRoomBrandingModeNetwork: "ブランディングモード更新中にネットワークエラーが発生しました。",
          errRoomBrandingUploadFallback: "{room} のポスターをアップロードできませんでした（HTTP {status}）。",
          errRoomBrandingUploadNetwork: "ポスターのアップロード中にネットワークエラーが発生しました。",
          errRoomBrandingResetFallback: "{room} のブランディングをリセットできませんでした（HTTP {status}）。",
          errRoomBrandingResetNetwork: "ブランディングのリセット中にネットワークエラーが発生しました。",
          tabRadio: "Webラジオ",
          tabLists: "サーバーカタログ",
          listsTabHeading: "サーバーカタログ",
          listsTabDesc: "このサーバーに設定されたメディアカタログ（Karaoke Mugen、IPTV/M3U、映画、音楽、Jellyfin/Plex/Subsonic）をスマホから直接ブラウズできます。",
          listsCountBadge: "{count}件",
          listsValidationSummary: "ソース検査: {passed} 合格 \u00b7 {failed} 失敗 \u00b7 {waiting} 待機",
          listsSearchPlaceholder: "カタログを検索（タイトル・チャンネル・ジャンル）\u2026",
          listsSearchBtn: "検索",
          listsRefreshBtn: "更新",
          listsSourceChipsAria: "サーバーカタログ選択",
          listsAllChip: "すべて ({count})",
          listsLoading: "サーバーカタログを読み込み中\u2026",
          listsEmptyNoCatalogs: "サーバーカタログはまだ設定されていません。管理者はNethServer管理画面からCDN・カラオケ・IPTV・Jellyfin等を追加できます。",
          listsEmptyFilter: "選択中のカタログに一致する項目がありません。",
          listsSummaryPage: "{count}件を表示中（全{total}件）。",
          listsSummarySearch: "{count}件のカタログ項目が見つかりました。",
          listsPrevPage: "\u2039 前へ",
          listsNextPage: "次へ \u203a",
          listsPageOf: "ページ {page} / {total}",
          errListsLoadFallback: "サーバーカタログを読み込めませんでした（HTTP {status}）。",
          errListsNetwork: "サーバーカタログ読み込み中にネットワークエラーが発生しました。",
          radioTabHeading: "24/7 Webラジオ",
          radioTabDesc: "厳選された24時間HTTPSラジオ局と40,000以上のライブ配信をブラウズ。AudioLink＆GPUビジュアライザー付きでVRChatルームに即再生、またはルームの24/7 Auto-DJに設定できます。",
          radioInWorldPublished: "ワールド内プレイリスト: {count}局",
          radioInWorldOff: "ワールド内プレイリスト: オフ",
          radioTargetRoom: "送信先: {room}",
          radioSearchPlaceholder: "40,000以上のラジオ局を検索（局名・ジャンル・都市）\u2026",
          radioSearchBtn: "検索",
          radioGenreChipsAria: "ラジオジャンルフィルター",
          radioGenreTop: "人気",
          radioGenreLofi: "Lo-Fi",
          radioGenreSynthwave: "シンセウェーブ",
          radioGenreEdm: "EDM / クラブ",
          radioGenreChillout: "チルアウト",
          radioGenrePop: "ポップ",
          radioGenreRock: "ロック",
          radioGenreJazz: "ジャズ",
          radioGenreAnime: "アニメ / J-POP",
          radioGenreGerman: "ドイツ語",
          btnSetAutoDj: "\uD83D\uDCFB 24/7 Auto-DJ",
          titleSetAutoDjInRoom: "{room} の24/7 Auto-DJに設定",
          btnAutoDjOk: "Auto-DJ \u2713",
          msgRadioFoundOne: "1局のラジオが見つかりました。",
          msgRadioFoundMany: "{count}局のラジオが見つかりました。",
          msgRadioCuratedFallback: "厳選された24/7ラジオ局を表示中（ライブディレクトリ一時利用不可）。",
          radioEmpty: "一致するラジオ局が見つかりませんでした。別のジャンルや検索語を試してください。",
          errRadioLoadFallback: "ラジオ局を読み込めませんでした（HTTP {status}）。",
          errRadioNetwork: "ラジオ局の読み込み中にネットワークエラーが発生しました。",
          roomAutoDjBadgeActive: "Auto-DJ: {title}",
          roomAutoDjBadgeOff: "Auto-DJ: オフ",
          roomAutoDjHeading: "24/7 Auto-DJ",
          roomAutoDjModeLabel: "Auto-DJ モード",
          roomAutoDjOptGlobal: "グローバル設定（サーバー）",
          roomAutoDjOptCustom: "カスタムラジオ / ストリーム",
          roomAutoDjOptOff: "オフ（このルームで無効）",
          roomAutoDjPresetLabel: "ラジオプリセット",
          roomAutoDjPresetPlaceholder: "24/7ラジオプリセットを選択\u2026",
          roomAutoDjUrlLabel: "カスタムストリームURL",
          roomAutoDjUrlPlaceholder: "https://stream.example.com/radio.mp3",
          roomAutoDjTitleLabel: "局名 / タイトル",
          roomAutoDjTitlePlaceholder: "例: Nightride FM",
          roomAutoDjSaveBtn: "保存してAuto-DJ開始",
          roomAutoDjOffBtn: "オフにする",
          roomAutoDjStateActive: "稼働中",
          roomAutoDjStateStandby: "待機",
          roomAutoDjStateOff: "オフ",
          msgAutoDjSaving: "{room} の24/7 Auto-DJを更新中\u2026",
          msgAutoDjSaved: "{room} の24/7 Auto-DJを有効化しました: {title} \u2713",
          msgAutoDjGlobalSaved: "{room} はサーバーのグローバルAuto-DJ設定を使用します \u2713",
          msgAutoDjTurnedOff: "{room} の24/7 Auto-DJをオフにしました \u2713",
          errAutoDjUrlRequired: "ラジオプリセットを選ぶか、有効な http:// または https:// ストリームURLを入力してください。",
          errAutoDjSaveFallback: "{room} のAuto-DJを更新できませんでした（HTTP {status}）。",
          errAutoDjNetwork: "ルームAuto-DJの更新中にネットワークエラーが発生しました。",
          roomDisplayHeading: "ルーム表示・ショー制御",
          roomDisplaySeqBadge: "Live #{seq}",
          displayVisLabel: "ビジュアライザー",
          displayLightshowLabel: "クラブライトショー DMX",
          displayAmbilightLabel: "スクリーンアンビライト",
          displayStereoLabel: "3Dステレオモード",
          displayAspectLabel: "アスペクト比",
          displayOptInherit: "ワールド側を維持",
          displayVisSpectrum: "スペクトラム",
          displayVisRadial: "ラジアル",
          displayVisWave: "ウェーブ",
          displayVisSynthwave: "シンセウェーブ",
          displayVisPlasma: "プラズマ",
          displayLightAuto: "自動",
          displayLightRave: "レイブ",
          displayLightLaser: "レーザー",
          displayLightChill: "チル",
          displayLightStrobe: "ストロボ",
          displayLightOff: "オフ",
          displayAmbiOff: "オフ",
          displayAmbiSubtle: "控えめ",
          displayAmbiVivid: "鮮やか",
          displayStereo2d: "2D",
          displayStereoSbs: "SBS",
          displayStereoOu: "上下 (OU)",
          displayAspectAuto: "自動",
          displayAspectFill: "画面いっぱい",
          roomDisplayResetBtn: "すべてワールド設定に戻す",
          roomDisplayPinNotice: "表示・ショー設定を変更するには上の4桁ルームPINを入力してください。",
          roomDisplaySaving: "{room} の表示設定を更新中\u2026",
          roomDisplaySavedOk: "ルーム表示・ショー設定を更新しました \u2713",
          roomDisplayResetOk: "表示設定をワールド設定に戻しました \u2713",
          errDisplaySaveFallback: "{room} の表示設定を更新できませんでした（HTTP {status}）。",
          errDisplayNetwork: "表示設定の更新中にネットワークエラーが発生しました。",
          roomShutdownBadge: "ロックダウン",
          roomShutdownTitle: "クリエイターロックダウン中",
          roomMaintenanceBadge: "メンテナンス",
          roomMaintenanceTitle: "定期メンテナンス中",
          roomShutdownDefaultReason: "このロビーは作成者または管理者によってロックされています。",
          errRoomShutdown: "このルームは作成者によりロックされています（ロックダウン中）。",
          roomPanicBadge: "緊急ロック",
          roomModHeading: "イベント管理＆グループ権限",
          roomModSeqBadge: "管理 #{seq}",
          roomModMatchHash: "プライバシーハッシュ",
          roomModMatchPlain: "平文",
          roomModRosterCounts: "スタッフ {staff} \u00b7 VIP {vip} \u00b7 ブロック {blocked}",
          modGroupControlLabel: "グループ操作権限",
          modOptInherit: "継承",
          modOptOn: "オン",
          modOptOff: "オフ",
          modGroupOpen: "全員",
          modGroupStaffOnly: "スタッフのみ",
          modGroupLeadOnly: "リードスタッフのみ",
          modSpawnProtectionLabel: "スポーン保護ゲート",
          modControlBoothLabel: "操作ブースロック",
          modPanicLockdownLabel: "パニックロックダウン",
          modStaffListLabel: "イベントスタッフ (1行に1DisplayName)",
          modVipListLabel: "VIP / DJゲストリスト (1行に1DisplayName)",
          modBlockedListLabel: "ルームブロックリスト (1行に1DisplayName)",
          modNamesPlaceholder: "1行に1つのVRChat表示名",
          modBroadcastLabel: "ワールド配信メッセージ (最大120文字)",
          modBroadcastPlaceholder: "例: 5分後にDJセットが始まります！",
          modBroadcastBtn: "ワールドへ送信",
          modLastBroadcastPrefix: "最新の通知: {text}",
          modSaveBtn: "管理設定を保存",
          modResetBtn: "管理設定をリセット",
          modPinNotice: "イベント管理・グループ権限を変更するには上の4桁ルームPINを入力してください。",
          modSaving: "{room} の管理設定を保存中\u2026",
          modSavedOk: "イベント管理＆グループ権限を保存しました \u2713",
          modBroadcastSending: "{room} へライブ通知を送信中\u2026",
          modBroadcastSentOk: "ライブ通知をワールドへ送信しました \u2713",
          errModBroadcastEmpty: "先に配信メッセージを入力してください。",
          modResetting: "{room} の管理設定をリセット中\u2026",
          modResetOk: "イベント管理設定をリセットしました \u2713",
          errModSaveFallback: "{room} の管理設定を保存できませんでした（HTTP {status}）。",
          errModNetwork: "管理設定の保存中にネットワークエラーが発生しました。",
          errModResetFallback: "{room} の管理設定をリセットできませんでした（HTTP {status}）。",
          errModResetNetwork: "管理設定のリセット中にネットワークエラーが発生しました。",
          roomPushTitle: "ロビープッシュ通知（全プレイヤー）",
          roomPushHint: "ロビー内の全プレイヤーのVR HUDとスクリーンに通知音付きで表示されます。",
          roomPushPlaceholder: "例: 5分後にDJセットが始まります！",
          roomPushBtn: "プッシュ送信",
          roomPushPreset0: "5分後にショー開始！",
          roomPushPreset1: "小休憩（5分）",
          roomPushPreset2: "新しいDJがステージに登場！",
          roomPushLastPrefix: "最新ロビー通知 #{seq}: {text}",
          roomPushLivePrefix: "ロビー通知 #{seq}: {text}",
          roomPushSeqPill: "通知 #{seq}",
          roomPushSending: "{room} へプッシュ通知を送信中\u2026",
          roomPushSentOk: "ロビー内の全プレイヤーへプッシュ通知を送信しました \u2713",
          errRoomPushEmpty: "先にプッシュ通知のメッセージを入力してください。"
        },
        fr: {
          pageTitle: "VR-Video — Catalogue mondial & Télécommande Web",
          heroTitle: "VR-Video — Catalogue mondial",
          heroSub: "Recherche en direct, télécommande mobile pour salles VRChat & catalogue communautaire",
          langSelectAria: "Langue",
          tabRemote: "Recherche & Télécommande",
          tabCatalog: "Catalogue mondial",
          tabRelay: "Lien direct de secours",
          bannerUniversalLead: "Universel pour PC, Quest & iOS :",
          bannerUniversalMid1: "Lancez",
          bannerUniversalSources: "YouTube, Twitch, SoundCloud, Spotify & Karaoké",
          bannerUniversalMid2: "ainsi que les contenus du serveur média en 1 clic dans votre salle VRChat — sans",
          bannerUniversalTail: "local sur PC ou casque.",
          roomBoundPrefix: "Télécommande QR active : connecté à",
          roomBoundHint: "Les résultats arrivent en quelques secondes dans votre instance VRChat.",
          roomsDisabledNotice: "Les salles de télécommande Web sont actuellement désactivées par l'administrateur.",
          roomLiveActiveAgo: "VRChat actif (il y a {seconds}s)",
          roomLiveActive: "VRChat actif",
          roomLiveOffline: "Aucun monde connecté",
          roomTargetLabel: "Salle cible dans VRChat (Room 01–512)",
          roomPrevAria: "Salle précédente",
          roomNumberAria: "Numéro de salle 1 à 512",
          roomNextAria: "Salle suivante",
          roomPinLabel: "PIN de salle (optionnel, 4 chiffres)",
          roomPinPlaceholder: "ex. 1234",
          setPinBtn: "Définir / Retirer le PIN",
          setPinTitle: "Saisissez 4 chiffres pour verrouiller, laissez vide pour retirer",
          roomLabelFieldLabel: "Nom de la salle (optionnel)",
          roomLabelPlaceholder: "ex. Soirée ciné \u00b7 Club",
          saveRoomLabelBtn: "Enregistrer",
          roomLabelSaving: "Enregistrement du nom pour {room}\u2026",
          roomLabelSaved: "Nom de la salle enregistré \u2713",
          roomLabelCleared: "Nom de la salle effacé",
          errRoomLabelSaveFallback: "Impossible d'enregistrer le nom pour {room} (HTTP {status}).",
          errRoomLabelNetwork: "Erreur réseau lors de l'enregistrement du nom de la salle.",
          singerNameLabel: "Votre nom / Chanteur (optionnel)",
          singerNamePlaceholder: "ex. Alice",
          refreshRoomBtn: "Actualiser la salle",
          clearRoomBtn: "Vider la file",
          confirmClearRoom: "Vider toute la file d'attente de {room} ?",
          roomClearing: "Vidage de la file dans {room}\u2026",
          msgRoomCleared: "{room} vidée ({count} supprimé(s)).",
          errRoomClearFallback: "Impossible de vider {room} (HTTP {status}).",
          errRoomClearNetwork: "Erreur réseau lors du vidage de la file.",
          pinRequiredNote: "Cette salle nécessite un PIN à 4 chiffres affiché dans le monde.",
          roomStatusChecking: "Vérification de la salle\u2026",
          roomStatusLoading: "Chargement de {room}\u2026",
          roomStatusDisabled: "{room} désactivée.",
          roomStatusCountOne: "{room} \u00b7 1 élément en file",
          roomStatusCountMany: "{room} \u00b7 {count} éléments en file",
          roomStatusReady: "{room} prête.",
          roomStatusUnavailable: "Statut de {room} indisponible.",
          roomRev: "Rév. #{rev}",
          roomQueueEmpty: "Aucun élément dans cette salle — recherchez un média ci-dessous et cliquez sur \u00ab Lire maintenant \u00bb ou \u00ab + File \u00bb.",
          pillPlayNow: "DIRECT",
          defaultMediaTitle: "Média",
          liveSearchHeading: "Recherche en direct (Serveur média, YouTube, Twitch, SoundCloud & Karaoké)",
          liveSearchDesc: "Recherchez dans les bibliothèques Jellyfin/catalogue, YouTube, Twitch, SoundCloud et Karaoké depuis votre téléphone ou PC, ou collez un lien Spotify/YouTube/Twitch/RTSP/RTMP/SRT/.mpd/.ts/.m3u/.pls/webstream pour le lancer dans votre salle VRChat.",
          searchDisabledNotice: "La recherche publique en direct est actuellement désactivée par l'administrateur.",
          liveQueryPlaceholder: "Titre, YouTube, Twitch ou coller RTSP / RTMP / SRT / .mpd / .ts / .m3u / .pls / URL\u2026",
          searchBtn: "Rechercher",
          filterChipsAria: "Filtres de recherche",
          statusFilterChipsAria: "Filtre de statut des sources",
          statusFilterAll: "Tous statuts",
          statusFilterPassed: "Valides",
          statusFilterFailed: "Échec / Cassés",
          statusFilterWaiting: "En attente",
          filterAll: "Tous",
          filterMovies: "Films",
          filterSeries: "Séries",
          filterMusic: "Musique",
          filterYoutube: "YouTube",
          filterTwitch: "Twitch",
          filterSoundcloud: "SoundCloud",
          filterKaraoke: "Karaoké",
          filterKaramoe: "Catalogue Karaoké (24k+)",
          directUrlDetected: "URL directe détectée :",
          btnResolveSpotify: "Importer depuis Spotify",
          btnResolving: "Chargement\u2026",
          msgResolvingSpotify: "Récupération des métadonnées Spotify et recherche audio\u2026",
          msgSpotifyResolvedOne: "Titre Spotify résolu et prêt à être lu.",
          msgSpotifyResolvedMany: "Spotify chargé : {count} titres trouvés.",
          spotifyTrackCountOne: "1 titre",
          spotifyTrackCountMany: "{count} titres",
          btnQueueAllInRoom: "Tout ajouter à {room}",
          msgSpotifyQueueingAll: "Ajout des titres Spotify ({done}/{total})\u2026",
          msgSpotifyQueuedAll: "{count} titres ajoutés à {room} !",
          spotifyNoMatch: "Aucune correspondance",
          spotifyEmptyTracks: "Aucun titre trouvé dans ce lien Spotify.",
          errSpotifyResolveFallback: "Impossible de résoudre le lien Spotify (HTTP {status}).",
          errSpotifyResolveNetwork: "Erreur réseau lors de la résolution du lien Spotify.",
          errSpotifyQueueAllNone: "Aucun titre correspondant disponible pour la file.",
          btnPlayNowInRoom: "Lire dans {room}",
          titlePlayNowInRoom: "Lire immédiatement dans {room}",
          btnPlayNow: "Lire maintenant",
          btnQueue: "+ File",
          titleQueueInRoom: "Ajouter à la file de {room}",
          btnAddCatalog: "+ Catalogue",
          btnGlobalCatalog: "+ Catalogue mondial",
          errRoomsDisabled: "Les salles de télécommande Web sont désactivées sur ce serveur.",
          errPinInvalid: "Le PIN de salle doit contenir exactement 4 chiffres (ou rester vide pour le retirer).",
          btnSaving: "Enregistrement\u2026",
          pinSetting: "Définition du PIN pour {room}\u2026",
          pinRemoving: "Suppression du PIN pour {room}\u2026",
          pinActive: "PIN de salle actif \u2713",
          pinRemoved: "PIN de salle retiré",
          errPinSaveFallback: "Impossible d'enregistrer le PIN pour {room} (HTTP {status}).",
          errPinNetwork: "Erreur réseau lors de l'enregistrement du PIN.",
          errNoPlayableUrl: "Ce résultat ne contient aucune URL lisible.",
          btnStarting: "Lancement\u2026",
          btnSending: "Envoi\u2026",
          msgStartingNow: "Lancement immédiat dans {room}\u2026",
          msgAddingToQueue: "Ajout à la file dans {room}\u2026",
          slotSuffix: " (Slot #{slot})",
          msgStartedNow: "Lecture immédiate dans {room}{slot}...",
          msgQueued: "Ajouté à la file dans {room}{slot}...",
          btnStartedOk: "Lancé \u2713",
          btnQueuedOk: "En file \u2713",
          errSendRoomFallback: "Impossible d'envoyer vers {room} (HTTP {status}).",
          errSendRoomNetwork: "Erreur réseau lors de l'envoi vers {room}.",
          errCatalogNoUrl: "Aucune URL valide pour le catalogue.",
          errCatalogPasscodeFirst: "Veuillez d'abord saisir le code communautaire dans l'onglet \u00ab Catalogue mondial \u00bb.",
          msgAddingCatalog: "Ajout au catalogue mondial\u2026",
          msgAddedCatalog: "Ajouté au catalogue mondial{slot}.",
          btnInCatalogOk: "Dans le catalogue \u2713",
          errAddCatalogFallback: "Impossible d'ajouter au catalogue.",
          errAddCatalogNetwork: "Erreur réseau lors de l'enregistrement dans le catalogue.",
          defaultEpisodeTitle: "Épisode",
          defaultSeriesName: "Série",
          defaultUnknownTitle: "Titre inconnu",
          pillSeries: "SÉRIE",
          seasonLabel: "Saison {n}",
          seasonSpecials: "Spéciaux",
          seasonCountOne: "1 saison",
          seasonCountMany: "{n} saisons",
          episodeCountOne: "1 épisode",
          episodeCountMany: "{n} épisodes",
          seasonsAria: "Saisons",
          seasonAll: "Toutes",
          seriesEmptyQuery: "Aucune série trouvée pour \u00ab {query} \u00bb.",
          seriesEmptyAll: "Aucune série trouvée dans les listes serveur connectées.",
          searchEmptyQuery: "Aucun résultat trouvé pour \u00ab {query} \u00bb.",
          searchEmptyHint: "Saisissez un terme ci-dessus (ex. film, série, chanson, recherche YouTube ou chaîne Twitch) ou cliquez sur \u00ab Séries \u00bb.",
          errSearchDisabled: "La recherche publique en direct est actuellement désactivée.",
          msgLoadingSeriesQuery: "Chargement des séries pour \u00ab {query} \u00bb\u2026",
          msgLoadingSeriesAll: "Chargement de toutes les séries\u2026",
          errSeriesDisabledFallback: "La vue séries est désactivée sur ce serveur.",
          msgSeriesFoundOne: "1 série trouvée.",
          msgSeriesFoundMany: "{count} séries trouvées.",
          errSeriesLoadFallback: "Impossible de charger les séries (HTTP {status}).",
          errSeriesNetwork: "Erreur réseau lors du chargement des séries.",
          msgSearchingQuery: "Recherche de \u00ab {query} \u00bb\u2026",
          errSearchDisabledFallback: "La recherche en direct est désactivée sur ce serveur.",
          msgResultsFoundOne: "1 résultat trouvé.",
          msgResultsFoundMany: "{count} résultats trouvés.",
          errSearchFallback: "Échec de la recherche (HTTP {status}).",
          errSearchNetwork: "Erreur réseau lors de la recherche en direct.",
          catalogDescBefore: "Ajoutez ici des vidéos et directs YouTube, des streams Twitch (twitch.tv/chaine), des URL audio (MP3/OGG/WAV/FLAC avec visualiseur automatique) ou vidéo. Les liens soumis apparaissent immédiatement dans le catalogue mondial et sont lisibles dans tous les mondes VRChat équipés du lecteur VR-Video (PC, Quest & iOS) dans",
          catalogPlaylistsLabel: "Playlists",
          catalogDescAfter: ".",
          catalogDisabledNotice: "Les soumissions publiques sont actuellement désactivées par l'administrateur.",
          subUrlLabel: "URL du média (YouTube, stream Twitch, MP3, MP4 \u2026) *",
          subUrlPlaceholder: "https://www.youtube.com/watch?v=... ou twitch.tv/chaine ou https://.../song.mp3",
          subTitleLabel: "Titre (optionnel — déduit de l'URL si vide)",
          subTitlePlaceholder: "ex. Lo-Fi Beats Mix",
          subArtistLabel: "Artiste / Chaîne (optionnel)",
          subArtistPlaceholder: "ex. Synthwave Radio",
          subMediaLabel: "Type de média",
          mediaOptAuto: "Détection automatique",
          mediaOptVideo: "Vidéo",
          mediaOptAudio: "Audio uniquement (Visualiseur d'écran)",
          mediaOptLive: "Direct",
          subByLabel: "Votre nom / pseudo (optionnel)",
          subByPlaceholder: "Nom VRChat",
          subPasscodeLabel: "Code communautaire *",
          subPasscodePlaceholder: "Code fourni par l'admin serveur",
          submitBtn: "Ajouter au catalogue mondial",
          refreshCatalogBtn: "Actualiser le catalogue",
          catalogHeading: "Catalogue communautaire actuel",
          catalogSearchPlaceholder: "Rechercher...",
          catalogSafetyMeta: "Limites de sécurité : {burst}/min et {perHour}/h par utilisateur \u00b7 {globalPerHour}/h global \u00b7 les {inWorldSlots} plus récents dans la playlist en jeu (tous recherchables et lisibles via les salles)",
          btnLoadMoreCatalog: "Afficher plus ({remaining} restants)",
          catalogEmptyFiltered: "Aucun élément correspondant trouvé.",
          catalogEmptyAll: "Aucune entrée communautaire pour le moment — soumettez le premier lien ci-dessus !",
          slotPill: "Slot #{slot}",
          submittedBy: "proposé par {name}",
          btnPlayNowRoomShort: "Lire ({room})",
          btnCopyUrl: "Copier l'URL",
          msgSlotLinkCopied: "Lien du slot copié : {url}",
          errCatalogLoad: "Impossible de charger le catalogue communautaire.",
          errInvalidMediaUrl: "Veuillez saisir une URL http://, https://, rtsp:// ou rtmp:// valide (ou youtube.com / twitch.tv/chaine).",
          msgCheckingSavingUrl: "Vérification et enregistrement de l'URL...",
          msgCatalogAlreadyExisted: "L'URL figurait déjà dans le catalogue et a été remontée en haut{slot}.",
          msgCatalogSaved: "Enregistré ! Désormais disponible dans le catalogue de tous les mondes VRChat{slot}.",
          errSaveFallback: "Erreur lors de l'enregistrement.",
          errSubmitNetwork: "Erreur réseau lors de l'envoi.",
          relayDesc: "Pour des liens ponctuels sans ajout au catalogue mondial : convertissez une URL YouTube, Twitch ou média en lien direct VRChat de secours et collez-le dans le champ URL du lecteur.",
          relayUrlLabel: "URL du média (YouTube, Twitch, RTSP, RTMP, SRT, .mpd, .ts ou webstream)",
          relayUrlPlaceholder: "https://www.youtube.com/watch?v=... ou rtsp://... / srt://... / https://.../live.mpd",
          relayPlatformLabel: "Plateforme cible",
          platformPc: "PC (Standard / 1080p)",
          platformAndroid: "Quest / Android (HTTPS H.264)",
          platformIos: "iOS (HTTPS H.264 / HLS)",
          relayModeLabel: "Mode",
          relayModeAuto: "Automatique (Vidéo / Visualiseur audio)",
          relayModeAudio: "Audio uniquement (Forcer le visualiseur)",
          relayOutputLabel: "Lien direct VRChat prêt",
          relayOutputPlaceholder: "Collez une URL ci-dessus...",
          btnCopyLink: "Copier le lien",
          btnClear: "Effacer",
          errRelayInvalidUrl: "Veuillez saisir une URL http://, https://, rtsp:// ou rtmp:// complète (ou youtube.com / twitch.tv/chaine).",
          msgFallbackLinkCopied: "Lien de secours copié — collez-le maintenant dans votre lecteur VRChat !",
          footerChecking: "Vérification du statut du serveur\u2026",
          footerHealthStatus: "yt-dlp {ytdlp} \u00b7 {catalog} slots catalogue \u00b7 {serverList} slots serveur",
          footerUnreachable: "Statut du serveur inaccessible",
          footerTagline: "Protocole v1 \u00b7 Synchronisé directement dans VRChat",
          donateBtnLabel: "Soutenir (PayPal)",
          donateTooltip: "Soutenir l'hébergement et le développement continu de VR-Video via PayPal",
          donateFooterHint: "Soutenir l'hébergement et le développement :",
          donateFooterLink: "Faire un don PayPal",
          roomHostModeBadge: "Mode Hôte",
          roomEventSyncBadge: "Event-Sync",
          hostControlsHeading: "Contrôles Hôte & Événement",
          hostOnlyLabel: "Contrôle Hôte uniquement (invités en file seulement ; PIN requis)",
          guestMaxLabel: "Limite de file par invité (1–16)",
          eventSyncLabel: "Watch-Party Event-Sync (synchronise toutes les instances VRChat)",
          saveHostPolicyBtn: "Enregistrer les options Hôte",
          hostPolicySaving: "Enregistrement des options hôte pour {room}\u2026",
          hostPolicySaved: "Options hôte et événement enregistrées \u2713",
          errHostPolicyFallback: "Impossible d'enregistrer les options hôte pour {room} (HTTP {status}).",
          errHostPolicyNetwork: "Erreur réseau lors de l'enregistrement des options hôte.",
          btnPlayNextTitle: "Lire ensuite",
          btnRemoveItemTitle: "Retirer de la file",
          msgItemMovedNext: "Titre déplacé en « Lire ensuite » \u2713",
          errItemMoveFallback: "Impossible de réordonner l'élément (HTTP {status}).",
          errItemMoveNetwork: "Erreur réseau lors du réordonnancement de la file.",
          msgItemRemoved: "Titre retiré de la file \u2713",
          errItemRemoveFallback: "Impossible de retirer l'élément (HTTP {status}).",
          errItemRemoveNetwork: "Erreur réseau lors de la suppression de l'élément.",
          pillVocalReduce: "INSTR",
          filterRadio: "Radio",
          msgLoadingRadioStations: "Chargement des stations de radio en direct\u2026",
          vocalReduceLabel: "Instrumental (Bêta) — réduire la voix sur les pistes audio/karaoké",
          pillPlaylist: "PLAYLIST",
          btnImportPlaylist: "Importer la playlist",
          msgResolvingPlaylist: "Importation des pistes de la playlist\u2026",
          msgPlaylistResolvedOne: "Playlist importée : 1 piste prête.",
          msgPlaylistResolvedMany: "Playlist importée : {count} pistes prêtes.",
          playlistEmptyTracks: "Aucune piste lisible trouvée dans cette playlist.",
          errPlaylistResolveFallback: "Impossible d'importer la playlist (HTTP {status}).",
          errPlaylistResolveNetwork: "Erreur réseau lors de l'importation de la playlist.",
          msgPlaylistQueueingAll: "Ajout des pistes de la playlist ({done}/{total})\u2026",
          errPlaylistQueueAllNone: "Aucune piste de playlist disponible pour la file.",
          btnM3uImportChip: "M3U / IPTV",
          m3uImportTitle: "Importer une playlist M3U / IPTV",
          m3uImportDesc: "Collez une playlist #EXTM3U, .pls, .xspf ou .asx ou importez un fichier local .m3u / .m3u8 / .pls / .xspf / .asx pour parcourir les chaînes et les envoyer dans votre salle VRChat.",
          m3uTextPlaceholder: "#EXTM3U\n#EXTINF:-1 group-title=\"Live\",Chaîne 1\nhttps://example.com/live.m3u8",
          btnUploadM3uFile: "Importer .m3u / .pls / .xspf / .asx",
          btnImportM3uText: "Importer la playlist",
          errM3uEmpty: "Veuillez d'abord coller une playlist (#EXTM3U / PLS / XSPF / ASX) ou choisir un fichier .m3u / .m3u8 / .pls / .xspf / .asx.",
          errM3uFileRead: "Impossible de lire le fichier playlist sélectionné.",
          m3uFilterPlaceholder: "Filtrer les chaînes ou groupes\u2026",
          m3uGroupAll: "Tous les groupes",
          m3uNoMatchingChannels: "Aucune chaîne ne correspond au filtre.",
          btnFavAdd: "Ajouter aux favoris locaux",
          btnFavRemove: "Retirer des favoris locaux",
          personalLibHeading: "Favoris & Historique",
          personalLibFavsTab: "Favoris",
          personalLibHistTab: "Historique récent",
          btnClearHistory: "Effacer l'historique",
          personalLibFavsEmpty: "Aucun favori pour le moment — appuyez sur \u2606 sur une piste pour l'enregistrer localement.",
          personalLibHistEmpty: "Aucune piste lue récemment.",
          btnRemoveFavTitle: "Supprimer l'élément",
          catalogSortAria: "Trier le catalogue",
          catalogSortRecent: "Plus récents",
          catalogSortPopular: "Top Charts",
          playCountTitle: "{count} lectures",
          sharedLinkReadyBadge: "Lien partagé prêt",
          btnQueueInRoom: "+ File dans {room}",
          btnDismissSharedAria: "Fermer le lien partagé",
          upvoteQueueLabel: "File par votes (les invités font monter les titres)",
          roomUpvoteBadge: "File votée",
          btnUpvoteItemTitle: "Voter pour cette piste",
          btnUnvoteItemTitle: "Retirer votre vote",
          msgVoteUpdated: "Vote mis à jour ({votes}) \u2713",
          errVoteFallback: "Impossible d'envoyer le vote (HTTP {status}).",
          errVoteNetwork: "Erreur réseau lors du vote.",
          liveChannelsHeading: "Chaînes DJ en direct",
          liveChannelsRefreshBtn: "Actualiser",
          liveStatusOnAir: "EN DIRECT",
          liveStatusOffline: "HORS LIGNE",
          btnSendLiveToRoom: "Envoyer en direct à {room}",
          dspControlsLabel: "DSP Audio",
          dspPitchLabel: "Tonalité",
          dspSpeedLabel: "Vitesse",
          dspNormalizeLabel: "Normalisation",
          pillDspNorm: "NORM",
          roomBrandingHeading: "Studio Événement (60s)",
          studioLayoutAtlas: "Atlas 2048",
          studioLayoutTheme: "Thème",
          studioAtlasHeading: "Atlas de scène (Logo · Affiche · Bannière)",
          studioSlotLogo: "Logo",
          studioSlotPoster: "Affiche",
          studioSlotBanner: "Bannière scène",
          studioSlotLogoHint: "PNG / JPG",
          studioSlotPosterHint: "1:1 / 16:9",
          studioSlotBannerHint: "Bannière 2:1",
          studioSlotCleared: "Effacé (appliquer)",
          studioSlotMarkedClear: "Emplacement marqué pour suppression — appuyez sur Appliquer Atlas & Thème.",
          studioSlotLogoAria: "Choisir l'image du logo",
          studioSlotPosterAria: "Choisir l'image de l'affiche",
          studioSlotBannerAria: "Choisir l'image de la bannière",
          studioClearSlotTitle: "Effacer l'emplacement",
          studioClearLogoAria: "Effacer le logo",
          studioClearPosterAria: "Effacer l'affiche",
          studioClearBannerAria: "Effacer la bannière",
          studioVenueModeLabel: "Mode de salle",
          venueModeDefault: "Défaut",
          venueModeClub: "Club",
          venueModeBar: "Bar",
          venueModeCinema: "Cinéma",
          venueModeKaraoke: "Karaoké",
          venueModePanel: "Conférence",
          venueModeExpo: "Expo",
          studioColorsLabel: "Couleurs & Palettes",
          studioColorALabel: "Couleur A",
          studioColorBLabel: "Couleur B",
          studioColorAuto: "Auto",
          studioClearColorsBtn: "Auto",
          studioClearColorsTitle: "Réinitialiser les couleurs sur Auto",
          paletteCyberNeon: "Néon Cyber",
          paletteGoldGala: "Gala Doré",
          paletteClubEmerald: "Émeraude Club",
          paletteCrimsonTheater: "Théâtre Carmin",
          paletteArcticHolo: "Holo Arctique",
          studioEventTitleLabel: "Titre de l'événement (max 80)",
          studioEventTitlePlaceholder: "ex. Soirée Rooftop Minuit",
          studioEventTickerLabel: "Bandeau Live (max 160)",
          studioEventTickerPlaceholder: "ex. DJ Set 22h00 · Demandes ouvertes !",
          studioSaveThemeBtn: "Enregistrer le thème",
          studioApplyAtlasBtn: "Appliquer Atlas & Thème",
          studioAtlasApplying: "Application\u2026",
          studioThemeSaving: "Enregistrement du thème pour {room}\u2026",
          studioThemeSavedOk: "Thème et textes mis à jour \u2713",
          studioAtlasSaving: "Création de l'Atlas 2048px pour {room}\u2026",
          studioAtlasAppliedOk: "Atlas & Thème appliqués \u2713",
          errStudioThemeFallback: "Impossible d'enregistrer le thème pour {room} (HTTP {status}).",
          errStudioThemeNetwork: "Erreur réseau lors de l'enregistrement du thème.",
          errStudioAtlasFallback: "Impossible d'appliquer l'Atlas pour {room} (HTTP {status}).",
          errStudioAtlasNetwork: "Erreur réseau lors de l'envoi de l'Atlas.",
          studioResizingImage: "Optimisation de la photo pour un envoi rapide\u2026",
          studioImageResizedOk: "Photo optimisée et prête — appuyez sur Appliquer Atlas & Thème.",
          studioImageReadyOk: "Image prête — appuyez sur Appliquer Atlas & Thème.",
          studioLegacySummary: "Envoi rapide d'affiche unique (Classique)",
          roomBrandingBadgeGlobal: "Global",
          roomBrandingBadgeCustom: "Affiche personnalisée",
          roomBrandingBadgeNone: "Masqué",
          roomBrandingModeLabel: "Mode d'écran d'attente",
          roomBrandingOptGlobal: "Global (Par défaut du serveur)",
          roomBrandingOptCustom: "Affiche personnalisée de salle",
          roomBrandingOptNone: "Masqué (Écran d'attente vide)",
          roomBrandingPreviewNone: "Écran d'attente sombre par défaut (aucune affiche)",
          roomBrandingPreviewHidden: "Habillage global masqué pour cette salle",
          roomBrandingFileLabel: "Affiche de salle (PNG / JPEG, max. 2 Mo)",
          roomBrandingUploadBtn: "Envoyer l'affiche",
          roomBrandingUploading: "Envoi\u2026",
          roomBrandingResetBtn: "Réinitialiser (Global)",
          roomBrandingResetting: "Réinitialisation\u2026",
          roomBrandingPinNotice: "Saisissez le PIN de salle à 4 chiffres ci-dessus pour modifier l'habillage.",
          roomBrandingPinRequiredAdmin: "Ce serveur exige un PIN de salle à 4 chiffres pour l'habillage — définissez et saisissez un PIN ci-dessus.",
          roomBrandingPickFilePrompt: "Sélectionnez une image PNG/JPEG ci-dessous puis cliquez sur « Envoyer l'affiche ».",
          roomBrandingModeSaving: "Mise à jour du mode d'habillage pour {room}\u2026",
          roomBrandingModeSaved: "Mode d'habillage de salle mis à jour \u2713",
          roomBrandingUploadedOk: "Affiche personnalisée envoyée et active \u2713",
          roomBrandingResetOk: "Habillage de la salle réinitialisé sur Global \u2713",
          errRoomBrandingDisabled: "L'habillage par salle est désactivé sur ce serveur.",
          errRoomBrandingNoFile: "Veuillez d'abord choisir une image PNG ou JPEG.",
          errRoomBrandingType: "Seules les images PNG ou JPEG sont prises en charge.",
          errRoomBrandingSize: "Le fichier image dépasse la limite de 2 Mo.",
          errRoomBrandingRead: "Impossible de lire le fichier image sélectionné.",
          errRoomBrandingModeFallback: "Impossible de mettre à jour le mode d'habillage pour {room} (HTTP {status}).",
          errRoomBrandingModeNetwork: "Erreur réseau lors de la mise à jour de l'habillage.",
          errRoomBrandingUploadFallback: "Impossible d'envoyer l'affiche pour {room} (HTTP {status}).",
          errRoomBrandingUploadNetwork: "Erreur réseau lors de l'envoi de l'affiche.",
          errRoomBrandingResetFallback: "Impossible de réinitialiser l'habillage pour {room} (HTTP {status}).",
          errRoomBrandingResetNetwork: "Erreur réseau lors de la réinitialisation de l'habillage.",
          tabRadio: "Web Radio",
          tabLists: "Catalogues serveur",
          listsTabHeading: "Catalogues serveur",
          listsTabDesc: "Parcourez tous les catalogues configurés sur ce serveur (Karaoke Mugen, IPTV/M3U, Films, Audio & Jellyfin/Plex/Subsonic) depuis votre téléphone.",
          listsCountBadge: "{count} éléments",
          listsValidationSummary: "Test sources : {passed} OK \u00b7 {failed} Échec \u00b7 {waiting} Attente",
          listsSearchPlaceholder: "Filtrer les catalogues (titre, chaîne, genre)\u2026",
          listsSearchBtn: "Filtrer",
          listsRefreshBtn: "Actualiser",
          listsSourceChipsAria: "Sélection du catalogue serveur",
          listsAllChip: "Tous ({count})",
          listsLoading: "Chargement des catalogues serveur\u2026",
          listsEmptyNoCatalogs: "Aucun catalogue serveur configuré pour le moment. Les admins peuvent en ajouter depuis le cockpit NethServer.",
          listsEmptyFilter: "Aucun élément correspondant dans le catalogue sélectionné.",
          listsSummaryPage: "Affichage de {count} éléments ({total} au total).",
          listsSummarySearch: "{count} élément(s) trouvé(s) dans les catalogues.",
          listsPrevPage: "\u2039 Préc.",
          listsNextPage: "Suiv. \u203a",
          listsPageOf: "Page {page} / {total}",
          errListsLoadFallback: "Impossible de charger les catalogues serveur (HTTP {status}).",
          errListsNetwork: "Erreur réseau lors du chargement des catalogues serveur.",
          radioTabHeading: "Web Radio 24/7",
          radioTabDesc: "Parcourez les stations HTTPS 24/7 sélectionnées et plus de 40 000 flux en direct. Lancez-les dans votre salle VRChat avec AudioLink & Visualiseur GPU, ou définissez une station en Auto-DJ 24/7.",
          radioInWorldPublished: "Playlists en jeu : {count} stations",
          radioInWorldOff: "Playlists en jeu : Désactivé",
          radioTargetRoom: "Cible : {room}",
          radioSearchPlaceholder: "Rechercher parmi 40 000+ radios (nom, genre, ville)\u2026",
          radioSearchBtn: "Rechercher",
          radioGenreChipsAria: "Filtres de genre radio",
          radioGenreTop: "Top",
          radioGenreLofi: "Lo-Fi",
          radioGenreSynthwave: "Synthwave",
          radioGenreEdm: "EDM / Club",
          radioGenreChillout: "Chillout",
          radioGenrePop: "Pop",
          radioGenreRock: "Rock",
          radioGenreJazz: "Jazz",
          radioGenreAnime: "Anime / J-Pop",
          radioGenreGerman: "Allemand",
          btnSetAutoDj: "\uD83D\uDCFB Auto-DJ 24/7",
          titleSetAutoDjInRoom: "Définir en Auto-DJ 24/7 dans {room}",
          btnAutoDjOk: "Auto-DJ \u2713",
          msgRadioFoundOne: "1 station radio prête.",
          msgRadioFoundMany: "{count} stations radio prêtes.",
          msgRadioCuratedFallback: "Stations 24/7 intégrées affichées (annuaire en direct temporairement indisponible).",
          radioEmpty: "Aucune station radio trouvée. Essayez un autre genre ou mot-clé.",
          errRadioLoadFallback: "Impossible de charger les stations radio (HTTP {status}).",
          errRadioNetwork: "Erreur réseau lors du chargement des stations radio.",
          roomAutoDjBadgeActive: "Auto-DJ : {title}",
          roomAutoDjBadgeOff: "Auto-DJ : Désactivé",
          roomAutoDjHeading: "Auto-DJ 24/7",
          roomAutoDjModeLabel: "Mode Auto-DJ",
          roomAutoDjOptGlobal: "Défaut global (Serveur)",
          roomAutoDjOptCustom: "Station / Flux personnalisé",
          roomAutoDjOptOff: "Désactivé (Pour cette salle)",
          roomAutoDjPresetLabel: "Préréglage radio rapide",
          roomAutoDjPresetPlaceholder: "Choisir une station 24/7\u2026",
          roomAutoDjUrlLabel: "URL du flux personnalisé",
          roomAutoDjUrlPlaceholder: "https://stream.example.com/radio.mp3",
          roomAutoDjTitleLabel: "Nom de la station / titre",
          roomAutoDjTitlePlaceholder: "ex. Nightride FM",
          roomAutoDjSaveBtn: "Enregistrer & Lancer",
          roomAutoDjOffBtn: "Désactiver",
          roomAutoDjStateActive: "ACTIF",
          roomAutoDjStateStandby: "VEILLE",
          roomAutoDjStateOff: "DÉSACTIVÉ",
          msgAutoDjSaving: "Mise à jour de l'Auto-DJ 24/7 pour {room}\u2026",
          msgAutoDjSaved: "Auto-DJ 24/7 actif dans {room} : {title} \u2713",
          msgAutoDjGlobalSaved: "{room} utilise désormais le réglage Auto-DJ global du serveur \u2713",
          msgAutoDjTurnedOff: "Auto-DJ 24/7 désactivé pour {room} \u2713",
          errAutoDjUrlRequired: "Veuillez choisir un préréglage radio ou saisir une URL http:// ou https:// valide.",
          errAutoDjSaveFallback: "Impossible de mettre à jour l'Auto-DJ pour {room} (HTTP {status}).",
          errAutoDjNetwork: "Erreur réseau lors de la mise à jour de l'Auto-DJ.",
          roomDisplayHeading: "Affichage & Contrôles Show",
          roomDisplaySeqBadge: "Live #{seq}",
          displayVisLabel: "Style du visualiseur",
          displayLightshowLabel: "Jeu de lumières Club DMX",
          displayAmbilightLabel: "Ambilight écran",
          displayStereoLabel: "Mode Stéréo 3D",
          displayAspectLabel: "Format d'image",
          displayOptInherit: "Garder en monde",
          displayVisSpectrum: "Spectre",
          displayVisRadial: "Radial",
          displayVisWave: "Onde",
          displayVisSynthwave: "Synthwave",
          displayVisPlasma: "Plasma",
          displayLightAuto: "Auto",
          displayLightRave: "Rave",
          displayLightLaser: "Laser",
          displayLightChill: "Chill",
          displayLightStrobe: "Strobe",
          displayLightOff: "Désactivé",
          displayAmbiOff: "Désactivé",
          displayAmbiSubtle: "Subtil",
          displayAmbiVivid: "Vif",
          displayStereo2d: "2D",
          displayStereoSbs: "SBS",
          displayStereoOu: "Dessus-Dessous",
          displayAspectAuto: "Auto",
          displayAspectFill: "Remplir",
          roomDisplayResetBtn: "Tout remettre sur En monde",
          roomDisplayPinNotice: "Saisissez le PIN à 4 chiffres ci-dessus pour modifier l'affichage du salon.",
          roomDisplaySaving: "Mise à jour de l'affichage pour {room}\u2026",
          roomDisplaySavedOk: "Affichage & contrôles show mis à jour \u2713",
          roomDisplayResetOk: "Contrôles d'affichage réinitialisés \u2713",
          errDisplaySaveFallback: "Impossible de mettre à jour l'affichage pour {room} (HTTP {status}).",
          errDisplayNetwork: "Erreur réseau lors de la mise à jour de l'affichage.",
          roomShutdownBadge: "VERROUILLÉ",
          roomShutdownTitle: "Verrouillage créateur actif",
          roomMaintenanceBadge: "MAINTENANCE",
          roomMaintenanceTitle: "Maintenance planifiée",
          roomShutdownDefaultReason: "Ce salon a été verrouillé par le créateur ou l'administrateur.",
          errRoomShutdown: "Ce salon est verrouillé par le créateur (verrouillage actif).",
          roomPanicBadge: "Verrou d'urgence",
          roomModHeading: "Modération d'événement & droits de groupe",
          roomModSeqBadge: "Mod #{seq}",
          roomModMatchHash: "Hachage privé",
          roomModMatchPlain: "Texte brut",
          roomModRosterCounts: "Staff {staff} \u00b7 VIP {vip} \u00b7 Bloqués {blocked}",
          modGroupControlLabel: "Droits de contrôle du groupe",
          modOptInherit: "Hériter",
          modOptOn: "ACTIVÉ",
          modOptOff: "DÉSACTIVÉ",
          modGroupOpen: "Tout le monde",
          modGroupStaffOnly: "Staff uniquement",
          modGroupLeadOnly: "Lead Staff uniquement",
          modSpawnProtectionLabel: "Protection d'apparition",
          modControlBoothLabel: "Verrouillage cabine",
          modPanicLockdownLabel: "Verrouillage panique",
          modStaffListLabel: "Staff / Modos événement (1 pseudo par ligne)",
          modVipListLabel: "Liste VIP / DJ (1 pseudo par ligne)",
          modBlockedListLabel: "Liste noire du salon (1 pseudo par ligne)",
          modNamesPlaceholder: "Un pseudo VRChat par ligne",
          modBroadcastLabel: "Annonce en direct dans le monde (max 120 car.)",
          modBroadcastPlaceholder: "ex. Le DJ set commence dans 5 minutes !",
          modBroadcastBtn: "Envoyer au monde",
          modLastBroadcastPrefix: "Dernière annonce : {text}",
          modSaveBtn: "Enregistrer la modération",
          modResetBtn: "Réinitialiser la modération",
          modPinNotice: "Saisissez le PIN à 4 chiffres ci-dessus pour modifier la modération et les droits.",
          modSaving: "Enregistrement de la modération pour {room}\u2026",
          modSavedOk: "Modération et droits de groupe enregistrés \u2713",
          modBroadcastSending: "Envoi de l'annonce à {room}\u2026",
          modBroadcastSentOk: "Annonce en direct envoyée au monde \u2713",
          errModBroadcastEmpty: "Veuillez d'abord saisir un message d'annonce.",
          modResetting: "Réinitialisation de la modération pour {room}\u2026",
          modResetOk: "Modération d'événement réinitialisée \u2713",
          errModSaveFallback: "Impossible d'enregistrer la modération pour {room} (HTTP {status}).",
          errModNetwork: "Erreur réseau lors de l'enregistrement de la modération.",
          errModResetFallback: "Impossible de réinitialiser la modération pour {room} (HTTP {status}).",
          errModResetNetwork: "Erreur réseau lors de la réinitialisation de la modération.",
          roomPushTitle: "Notification Push Lobby (Tous les joueurs)",
          roomPushHint: "S'affiche sur le HUD VR et les écrans de tous les joueurs avec un signal sonore.",
          roomPushPlaceholder: "ex. Le set DJ commence dans 5 minutes !",
          roomPushBtn: "Envoyer Push",
          roomPushPreset0: "Début du show dans 5 min !",
          roomPushPreset1: "Courte pause (5 min)",
          roomPushPreset2: "Nouveau DJ en direct sur scène !",
          roomPushLastPrefix: "Dernier push #{seq} : {text}",
          roomPushLivePrefix: "Push Lobby #{seq} : {text}",
          roomPushSeqPill: "Push #{seq}",
          roomPushSending: "Envoi de la notification push à {room}\u2026",
          roomPushSentOk: "Notification push envoyée à tout le lobby \u2713",
          errRoomPushEmpty: "Veuillez d'abord saisir un message push."
        },
        es: {
          pageTitle: "VR-Video — Catálogo global y control remoto web",
          heroTitle: "VR-Video — Catálogo global",
          heroSub: "Búsqueda en vivo, control remoto móvil para salas VRChat y catálogo comunitario",
          langSelectAria: "Idioma",
          tabRemote: "Búsqueda y Control Remoto",
          tabCatalog: "Catálogo global",
          tabRelay: "Enlace directo alternativo",
          bannerUniversalLead: "Universal para PC, Quest e iOS:",
          bannerUniversalMid1: "Reproduce",
          bannerUniversalSources: "YouTube, Twitch, SoundCloud, Spotify y Karaoke",
          bannerUniversalMid2: "así como contenido del servidor multimedia con 1 clic en tu sala de VRChat — sin",
          bannerUniversalTail: "local en PC o visor.",
          roomBoundPrefix: "Control remoto QR activo: conectado a",
          roomBoundHint: "Los resultados llegan en pocos segundos directamente a tu instancia de VRChat.",
          roomsDisabledNotice: "Las salas de control remoto web están desactivadas actualmente por el administrador.",
          roomLiveActiveAgo: "VRChat activo (hace {seconds}s)",
          roomLiveActive: "VRChat activo",
          roomLiveOffline: "Sin mundo conectado",
          roomTargetLabel: "Sala de destino en VRChat (Room 01–512)",
          roomPrevAria: "Sala anterior",
          roomNumberAria: "Número de sala 1 a 512",
          roomNextAria: "Sala siguiente",
          roomPinLabel: "PIN de sala (opcional, 4 dígitos)",
          roomPinPlaceholder: "ej. 1234",
          setPinBtn: "Fijar / Quitar PIN",
          setPinTitle: "Introduce 4 dígitos para bloquear, deja vacío para quitar",
          roomLabelFieldLabel: "Etiqueta de sala (opcional)",
          roomLabelPlaceholder: "ej. Noche de cine \u00b7 Club",
          saveRoomLabelBtn: "Guardar",
          roomLabelSaving: "Guardando etiqueta para {room}\u2026",
          roomLabelSaved: "Etiqueta de sala guardada \u2713",
          roomLabelCleared: "Etiqueta de sala eliminada",
          errRoomLabelSaveFallback: "No se pudo guardar la etiqueta para {room} (HTTP {status}).",
          errRoomLabelNetwork: "Error de red al guardar la etiqueta de la sala.",
          singerNameLabel: "Tu nombre / Cantante (opcional)",
          singerNamePlaceholder: "ej. Alice",
          refreshRoomBtn: "Actualizar sala",
          clearRoomBtn: "Vaciar cola",
          confirmClearRoom: "¿Vaciar todos los elementos en cola de {room}?",
          roomClearing: "Vaciando la cola en {room}\u2026",
          msgRoomCleared: "{room} vaciada ({count} eliminado(s)).",
          errRoomClearFallback: "No se pudo vaciar {room} (HTTP {status}).",
          errRoomClearNetwork: "Error de red al vaciar la cola de la sala.",
          pinRequiredNote: "Esta sala requiere un PIN de 4 dígitos del panel en el mundo.",
          roomStatusChecking: "Comprobando estado de la sala\u2026",
          roomStatusLoading: "Cargando {room}\u2026",
          roomStatusDisabled: "{room} desactivada.",
          roomStatusCountOne: "{room} \u00b7 1 elemento en cola",
          roomStatusCountMany: "{room} \u00b7 {count} elementos en cola",
          roomStatusReady: "{room} lista.",
          roomStatusUnavailable: "Estado de {room} no disponible.",
          roomRev: "Rev #{rev}",
          roomQueueEmpty: "Aún no hay elementos en esta sala — busca contenido abajo y pulsa \u00abReproducir ahora\u00bb o \u00ab+ Cola\u00bb.",
          pillPlayNow: "AHORA",
          defaultMediaTitle: "Medio",
          liveSearchHeading: "Búsqueda en vivo (Servidor multimedia, YouTube, Twitch, SoundCloud y Karaoke)",
          liveSearchDesc: "Busca en bibliotecas Jellyfin/catálogo, YouTube, Twitch, SoundCloud y Karaoke desde tu móvil o PC, o pega un enlace de Spotify/YouTube/Twitch/RTSP/RTMP/SRT/.mpd/.ts/.m3u/.pls/webstream para reproducirlo al instante en tu sala de VRChat.",
          searchDisabledNotice: "La búsqueda pública en vivo está desactivada actualmente por el administrador.",
          liveQueryPlaceholder: "Título, YouTube, Twitch o pega RTSP / RTMP / SRT / .mpd / .ts / .m3u / .pls / URL\u2026",
          searchBtn: "Buscar",
          filterChipsAria: "Filtros de búsqueda",
          statusFilterChipsAria: "Filtro de estado de fuentes",
          statusFilterAll: "Todos los estados",
          statusFilterPassed: "Válidos",
          statusFilterFailed: "Error / Rotos",
          statusFilterWaiting: "Pendiente",
          filterAll: "Todos",
          filterMovies: "Películas",
          filterSeries: "Series",
          filterMusic: "Música",
          filterYoutube: "YouTube",
          filterTwitch: "Twitch",
          filterSoundcloud: "SoundCloud",
          filterKaraoke: "Karaoke",
          filterKaramoe: "Catálogo Karaoke (24k+)",
          directUrlDetected: "URL directa detectada:",
          btnResolveSpotify: "Resolver / Importar Spotify",
          btnResolving: "Resolviendo\u2026",
          msgResolvingSpotify: "Obteniendo metadatos de Spotify y buscando audio compatible\u2026",
          msgSpotifyResolvedOne: "Pista de Spotify resuelta y lista para reproducir.",
          msgSpotifyResolvedMany: "Spotify resuelto: {count} pistas encontradas.",
          spotifyTrackCountOne: "1 pista",
          spotifyTrackCountMany: "{count} pistas",
          btnQueueAllInRoom: "Encolar todo en {room}",
          msgSpotifyQueueingAll: "Añadiendo pistas de Spotify ({done}/{total})\u2026",
          msgSpotifyQueuedAll: "¡{count} pistas añadidas a {room}!",
          spotifyNoMatch: "Sin coincidencia",
          spotifyEmptyTracks: "No se encontraron pistas en este enlace de Spotify.",
          errSpotifyResolveFallback: "No se pudo resolver el enlace de Spotify (HTTP {status}).",
          errSpotifyResolveNetwork: "Error de red al resolver el enlace de Spotify.",
          errSpotifyQueueAllNone: "No hay pistas emparejadas disponibles para encolar.",
          btnPlayNowInRoom: "Reproducir ahora en {room}",
          titlePlayNowInRoom: "Reproducir ahora en {room}",
          btnPlayNow: "Reproducir ahora",
          btnQueue: "+ Cola",
          titleQueueInRoom: "Añadir a la cola en {room}",
          btnAddCatalog: "+ Catálogo",
          btnGlobalCatalog: "+ Catálogo global",
          errRoomsDisabled: "Las salas de control remoto web están desactivadas en este servidor.",
          errPinInvalid: "El PIN de la sala debe tener exactamente 4 dígitos (o dejarse vacío para quitarlo).",
          btnSaving: "Guardando\u2026",
          pinSetting: "Estableciendo PIN para {room}\u2026",
          pinRemoving: "Eliminando PIN para {room}\u2026",
          pinActive: "PIN de sala activo \u2713",
          pinRemoved: "PIN de sala eliminado",
          errPinSaveFallback: "No se pudo guardar el PIN para {room} (HTTP {status}).",
          errPinNetwork: "Error de red al guardar el PIN de la sala.",
          errNoPlayableUrl: "Este resultado no contiene una URL reproducible.",
          btnStarting: "Iniciando\u2026",
          btnSending: "Enviando\u2026",
          msgStartingNow: "Iniciando al instante en {room}\u2026",
          msgAddingToQueue: "Añadiendo a la cola en {room}\u2026",
          slotSuffix: " (Slot #{slot})",
          msgStartedNow: "Reproduciendo ahora en {room}{slot}...",
          msgQueued: "Añadido a la cola en {room}{slot}...",
          btnStartedOk: "Iniciando \u2713",
          btnQueuedOk: "En cola \u2713",
          errSendRoomFallback: "No se pudo enviar a {room} (HTTP {status}).",
          errSendRoomNetwork: "Error de red al enviar a {room}.",
          errCatalogNoUrl: "No hay una URL válida para el catálogo.",
          errCatalogPasscodeFirst: "Introduce primero el código comunitario en la pestaña \u00abCatálogo global\u00bb.",
          msgAddingCatalog: "Añadiendo al catálogo global\u2026",
          msgAddedCatalog: "Añadido al catálogo global{slot}.",
          btnInCatalogOk: "En catálogo \u2713",
          errAddCatalogFallback: "No se pudo añadir al catálogo.",
          errAddCatalogNetwork: "Error de red al guardar en el catálogo.",
          defaultEpisodeTitle: "Episodio",
          defaultSeriesName: "Serie",
          defaultUnknownTitle: "Título desconocido",
          pillSeries: "SERIE",
          seasonLabel: "Temporada {n}",
          seasonSpecials: "Especiales",
          seasonCountOne: "1 temporada",
          seasonCountMany: "{n} temporadas",
          episodeCountOne: "1 episodio",
          episodeCountMany: "{n} episodios",
          seasonsAria: "Temporadas",
          seasonAll: "Todas",
          seriesEmptyQuery: "No se encontraron series para \u00ab{query}\u00bb.",
          seriesEmptyAll: "No se encontraron series en las listas del servidor conectadas.",
          searchEmptyQuery: "No se encontraron resultados para \u00ab{query}\u00bb.",
          searchEmptyHint: "Introduce un término arriba (ej. película, serie, canción, búsqueda de YouTube o canal de Twitch) o pulsa \u00abSeries\u00bb.",
          errSearchDisabled: "La búsqueda pública en vivo está desactivada actualmente.",
          msgLoadingSeriesQuery: "Cargando series para \u00ab{query}\u00bb\u2026",
          msgLoadingSeriesAll: "Cargando todas las series\u2026",
          errSeriesDisabledFallback: "La vista de series está desactivada en este servidor.",
          msgSeriesFoundOne: "1 serie encontrada.",
          msgSeriesFoundMany: "{count} series encontradas.",
          errSeriesLoadFallback: "No se pudieron cargar las series (HTTP {status}).",
          errSeriesNetwork: "Error de red al cargar las series.",
          msgSearchingQuery: "Buscando \u00ab{query}\u00bb\u2026",
          errSearchDisabledFallback: "La búsqueda en vivo está desactivada en este servidor.",
          msgResultsFoundOne: "1 resultado encontrado.",
          msgResultsFoundMany: "{count} resultados encontrados.",
          errSearchFallback: "Error en la búsqueda (HTTP {status}).",
          errSearchNetwork: "Error de red durante la búsqueda en vivo.",
          catalogDescBefore: "Añade aquí vídeos y directos de YouTube, directos de Twitch (twitch.tv/canal), audio (MP3/OGG/WAV/FLAC con visualizador automático) o URLs de vídeo. Los enlaces enviados aparecen al instante en el catálogo global y se pueden reproducir en todos los mundos de VRChat con el reproductor VR-Video (PC, Quest e iOS) en",
          catalogPlaylistsLabel: "Playlists",
          catalogDescAfter: ".",
          catalogDisabledNotice: "Los envíos públicos están desactivados actualmente por el administrador.",
          subUrlLabel: "URL multimedia (YouTube, directo de Twitch, MP3, MP4 \u2026) *",
          subUrlPlaceholder: "https://www.youtube.com/watch?v=... o twitch.tv/canal o https://.../song.mp3",
          subTitleLabel: "Título (opcional — se obtiene de la URL si se omite)",
          subTitlePlaceholder: "ej. Lo-Fi Beats Mix",
          subArtistLabel: "Artista / Canal (opcional)",
          subArtistPlaceholder: "ej. Synthwave Radio",
          subMediaLabel: "Tipo de medio",
          mediaOptAuto: "Detección automática",
          mediaOptVideo: "Vídeo",
          mediaOptAudio: "Solo audio (Visualizador de pantalla)",
          mediaOptLive: "Directo",
          subByLabel: "Tu nombre / apodo (opcional)",
          subByPlaceholder: "Nombre de VRChat",
          subPasscodeLabel: "Código comunitario *",
          subPasscodePlaceholder: "Código del administrador del servidor",
          submitBtn: "Añadir al catálogo global",
          refreshCatalogBtn: "Actualizar catálogo",
          catalogHeading: "Catálogo comunitario actual",
          catalogSearchPlaceholder: "Buscar...",
          catalogSafetyMeta: "Límites de seguridad: {burst}/min y {perHour}/h por usuario \u00b7 {globalPerHour}/h global \u00b7 los {inWorldSlots} más recientes en la lista del mundo (todos buscables y reproducibles por salas)",
          btnLoadMoreCatalog: "Mostrar más ({remaining} restantes)",
          catalogEmptyFiltered: "No se encontraron elementos coincidentes.",
          catalogEmptyAll: "Aún no hay entradas comunitarias — ¡envía el primer enlace arriba!",
          slotPill: "Slot #{slot}",
          submittedBy: "enviado por {name}",
          btnPlayNowRoomShort: "Reproducir ({room})",
          btnCopyUrl: "Copiar URL",
          msgSlotLinkCopied: "Enlace del slot copiado: {url}",
          errCatalogLoad: "No se pudo cargar el catálogo comunitario.",
          errInvalidMediaUrl: "Introduce una URL http://, https://, rtsp:// o rtmp:// válida (o youtube.com / twitch.tv/canal).",
          msgCheckingSavingUrl: "Comprobando y guardando URL...",
          msgCatalogAlreadyExisted: "La URL ya estaba en el catálogo y se movió al principio{slot}.",
          msgCatalogSaved: "¡Guardado! Ya disponible en el catálogo de todos los mundos de VRChat{slot}.",
          errSaveFallback: "Error al guardar.",
          errSubmitNetwork: "Error de red al enviar.",
          relayDesc: "Para enlaces puntuales sin añadirlos al catálogo global: convierte una URL de YouTube, directo de Twitch o multimedia en un enlace directo alternativo para VRChat y pégalo en el campo URL del reproductor.",
          relayUrlLabel: "URL multimedia (YouTube, Twitch, RTSP, RTMP, SRT, .mpd, .ts o webstream)",
          relayUrlPlaceholder: "https://www.youtube.com/watch?v=... o rtsp://... / srt://... / https://.../live.mpd",
          relayPlatformLabel: "Plataforma de destino",
          platformPc: "PC (Estándar / 1080p)",
          platformAndroid: "Quest / Android (HTTPS H.264)",
          platformIos: "iOS (HTTPS H.264 / HLS)",
          relayModeLabel: "Modo",
          relayModeAuto: "Automático (Vídeo / Visualizador de audio)",
          relayModeAudio: "Solo audio (Forzar visualizador)",
          relayOutputLabel: "Enlace directo VRChat listo",
          relayOutputPlaceholder: "Pega la URL arriba...",
          btnCopyLink: "Copiar enlace",
          btnClear: "Limpiar",
          errRelayInvalidUrl: "Introduce una URL http://, https://, rtsp:// o rtmp:// completa (o youtube.com / twitch.tv/canal).",
          msgFallbackLinkCopied: "Enlace alternativo copiado — ¡pégalo ahora en tu reproductor de VRChat!",
          footerChecking: "Comprobando estado del servidor\u2026",
          footerHealthStatus: "yt-dlp {ytdlp} \u00b7 {catalog} slots de catálogo \u00b7 {serverList} slots de listas",
          footerUnreachable: "Estado del servidor inaccesible",
          footerTagline: "Protocolo v1 \u00b7 Sincronizable directamente en VRChat",
          donateBtnLabel: "Apoyar (PayPal)",
          donateTooltip: "Apoya el alojamiento y el desarrollo continuo de VR-Video vía PayPal",
          donateFooterHint: "Apoya el servidor y el desarrollo:",
          donateFooterLink: "Donar con PayPal",
          roomHostModeBadge: "Modo Anfitrión",
          roomEventSyncBadge: "Event-Sync",
          hostControlsHeading: "Controles de Anfitrión y Evento",
          hostOnlyLabel: "Solo Anfitrión (invitados solo añaden a cola; requiere PIN de sala)",
          guestMaxLabel: "Límite de cola por invitado (1–16)",
          eventSyncLabel: "Watch-Party Event-Sync (sincroniza todas las instancias VRChat)",
          saveHostPolicyBtn: "Guardar opciones de Anfitrión",
          hostPolicySaving: "Guardando opciones de anfitrión para {room}\u2026",
          hostPolicySaved: "Opciones de anfitrión y evento guardadas \u2713",
          errHostPolicyFallback: "No se pudieron guardar las opciones para {room} (HTTP {status}).",
          errHostPolicyNetwork: "Error de red al guardar las opciones de anfitrión.",
          btnPlayNextTitle: "Mover a Siguiente",
          btnRemoveItemTitle: "Quitar de la cola",
          msgItemMovedNext: "Pista movida a Siguiente \u2713",
          errItemMoveFallback: "No se pudo reordenar el elemento (HTTP {status}).",
          errItemMoveNetwork: "Error de red al reordenar la cola.",
          msgItemRemoved: "Pista eliminada de la cola \u2713",
          errItemRemoveFallback: "No se pudo eliminar el elemento (HTTP {status}).",
          errItemRemoveNetwork: "Error de red al eliminar el elemento.",
          pillVocalReduce: "INSTR",
          filterRadio: "Radio",
          msgLoadingRadioStations: "Cargando emisoras de radio en directo\u2026",
          vocalReduceLabel: "Instrumental (Beta) — reducir voces en pistas de audio/karaoke",
          pillPlaylist: "PLAYLIST",
          btnImportPlaylist: "Importar playlist",
          msgResolvingPlaylist: "Importando pistas de la playlist\u2026",
          msgPlaylistResolvedOne: "Playlist importada: 1 pista lista.",
          msgPlaylistResolvedMany: "Playlist importada: {count} pistas listas.",
          playlistEmptyTracks: "No se encontraron pistas reproducibles en esta playlist.",
          errPlaylistResolveFallback: "No se pudo importar la playlist (HTTP {status}).",
          errPlaylistResolveNetwork: "Error de red al importar la playlist.",
          msgPlaylistQueueingAll: "Añadiendo pistas de la playlist ({done}/{total})\u2026",
          errPlaylistQueueAllNone: "No hay pistas de playlist disponibles para encolar.",
          btnM3uImportChip: "M3U / IPTV",
          m3uImportTitle: "Importar playlist M3U / IPTV",
          m3uImportDesc: "Pega una playlist #EXTM3U, .pls, .xspf o .asx o sube un archivo local .m3u / .m3u8 / .pls / .xspf / .asx para explorar canales y enviarlos a tu sala de VRChat.",
          m3uTextPlaceholder: "#EXTM3U\n#EXTINF:-1 group-title=\"Live\",Canal 1\nhttps://example.com/live.m3u8",
          btnUploadM3uFile: "Subir .m3u / .pls / .xspf / .asx",
          btnImportM3uText: "Importar playlist",
          errM3uEmpty: "Primero pega una playlist (#EXTM3U / PLS / XSPF / ASX) o elige un archivo .m3u / .m3u8 / .pls / .xspf / .asx.",
          errM3uFileRead: "No se pudo leer el archivo de playlist seleccionado.",
          m3uFilterPlaceholder: "Filtrar canales o grupos\u2026",
          m3uGroupAll: "Todos los grupos",
          m3uNoMatchingChannels: "Ningún canal coincide con el filtro actual.",
          btnFavAdd: "Añadir a favoritos locales",
          btnFavRemove: "Quitar de favoritos locales",
          personalLibHeading: "Favoritos e Historial",
          personalLibFavsTab: "Favoritos",
          personalLibHistTab: "Historial reciente",
          btnClearHistory: "Borrar historial",
          personalLibFavsEmpty: "Aún no tienes favoritos — pulsa \u2606 en cualquier pista para guardarla localmente en tu navegador.",
          personalLibHistEmpty: "Aún no hay pistas reproducidas recientemente.",
          btnRemoveFavTitle: "Eliminar elemento",
          catalogSortAria: "Ordenar catálogo",
          catalogSortRecent: "Más recientes",
          catalogSortPopular: "Top Charts",
          playCountTitle: "{count} reproducciones",
          sharedLinkReadyBadge: "Enlace compartido listo",
          btnQueueInRoom: "+ Cola en {room}",
          btnDismissSharedAria: "Cerrar enlace compartido",
          upvoteQueueLabel: "Cola democrática por votos (los invitados votan pistas)",
          roomUpvoteBadge: "Cola votada",
          btnUpvoteItemTitle: "Votar por esta pista",
          btnUnvoteItemTitle: "Quitar tu voto",
          msgVoteUpdated: "Voto actualizado ({votes}) \u2713",
          errVoteFallback: "No se pudo enviar el voto (HTTP {status}).",
          errVoteNetwork: "Error de red al enviar el voto.",
          liveChannelsHeading: "Canales DJ en vivo",
          liveChannelsRefreshBtn: "Actualizar",
          liveStatusOnAir: "AL AIRE",
          liveStatusOffline: "SIN SEÑAL",
          btnSendLiveToRoom: "Enviar en vivo a {room}",
          dspControlsLabel: "DSP de audio",
          dspPitchLabel: "Tono",
          dspSpeedLabel: "Velocidad",
          dspNormalizeLabel: "Norm. volumen",
          pillDspNorm: "NORM",
          roomBrandingHeading: "Estudio de Eventos (60s)",
          studioLayoutAtlas: "Atlas 2048",
          studioLayoutTheme: "Tema",
          studioAtlasHeading: "Atlas de escenario (Logo · Póster · Banner)",
          studioSlotLogo: "Logo",
          studioSlotPoster: "Póster",
          studioSlotBanner: "Banner escenario",
          studioSlotLogoHint: "PNG / JPG",
          studioSlotPosterHint: "1:1 / 16:9",
          studioSlotBannerHint: "Banner 2:1",
          studioSlotCleared: "Borrado (aplicar)",
          studioSlotMarkedClear: "Ranura marcada para borrar — pulsa Aplicar Atlas y Tema.",
          studioSlotLogoAria: "Elegir imagen de logo",
          studioSlotPosterAria: "Elegir imagen de póster",
          studioSlotBannerAria: "Elegir imagen de banner",
          studioClearSlotTitle: "Limpiar ranura",
          studioClearLogoAria: "Limpiar logo",
          studioClearPosterAria: "Limpiar póster",
          studioClearBannerAria: "Limpiar banner",
          studioVenueModeLabel: "Modo de sala",
          venueModeDefault: "Estándar",
          venueModeClub: "Club",
          venueModeBar: "Bar",
          venueModeCinema: "Cine",
          venueModeKaraoke: "Karaoke",
          venueModePanel: "Panel",
          venueModeExpo: "Expo",
          studioColorsLabel: "Colores y paletas",
          studioColorALabel: "Color A",
          studioColorBLabel: "Color B",
          studioColorAuto: "Auto",
          studioClearColorsBtn: "Auto",
          studioClearColorsTitle: "Restablecer colores a automático",
          paletteCyberNeon: "Neón Cyber",
          paletteGoldGala: "Gala Dorada",
          paletteClubEmerald: "Esmeralda Club",
          paletteCrimsonTheater: "Teatro Carmesí",
          paletteArcticHolo: "Holo Ártico",
          studioEventTitleLabel: "Título del evento (máx. 80)",
          studioEventTitlePlaceholder: "ej. Fiesta Nocturna VIP",
          studioEventTickerLabel: "Ticker en vivo (máx. 160)",
          studioEventTickerPlaceholder: "ej. DJ Sets 22:00 · ¡Pide tu canción!",
          studioSaveThemeBtn: "Guardar tema al instante",
          studioApplyAtlasBtn: "Aplicar Atlas y Tema",
          studioAtlasApplying: "Aplicando estudio\u2026",
          studioThemeSaving: "Guardando tema para {room}\u2026",
          studioThemeSavedOk: "Tema y textos del evento actualizados \u2713",
          studioAtlasSaving: "Creando Atlas 2048px para {room}\u2026",
          studioAtlasAppliedOk: "Atlas y tema del estudio aplicados \u2713",
          errStudioThemeFallback: "No se pudo guardar el tema para {room} (HTTP {status}).",
          errStudioThemeNetwork: "Error de red al guardar el tema de la sala.",
          errStudioAtlasFallback: "No se pudo aplicar el Atlas para {room} (HTTP {status}).",
          errStudioAtlasNetwork: "Error de red al subir el Atlas del estudio.",
          studioResizingImage: "Optimizando foto grande para subida rápida\u2026",
          studioImageResizedOk: "Foto optimizada y lista — pulsa Aplicar Atlas y Tema.",
          studioImageReadyOk: "Imagen lista — pulsa Aplicar Atlas y Tema.",
          studioLegacySummary: "Subida rápida de póster único (Clásico)",
          roomBrandingBadgeGlobal: "Global",
          roomBrandingBadgeCustom: "Póster de sala",
          roomBrandingBadgeNone: "Oculto",
          roomBrandingModeLabel: "Modo de pantalla en espera",
          roomBrandingOptGlobal: "Global (Predeterminado del servidor)",
          roomBrandingOptCustom: "Póster personalizado de sala",
          roomBrandingOptNone: "Oculto (Pantalla en espera oscura)",
          roomBrandingPreviewNone: "Pantalla oscura predeterminada (sin póster)",
          roomBrandingPreviewHidden: "Imagen global oculta para esta sala",
          roomBrandingFileLabel: "Póster de sala (PNG / JPEG, máx. 2 MB)",
          roomBrandingUploadBtn: "Subir póster de sala",
          roomBrandingUploading: "Subiendo\u2026",
          roomBrandingResetBtn: "Restablecer a Global",
          roomBrandingResetting: "Restableciendo\u2026",
          roomBrandingPinNotice: "Introduce arriba el PIN de sala de 4 dígitos para cambiar la imagen.",
          roomBrandingPinRequiredAdmin: "Este servidor requiere un PIN de sala de 4 dígitos para el póster — establece e introduce un PIN arriba.",
          roomBrandingPickFilePrompt: "Elige una imagen PNG/JPEG abajo y pulsa «Subir póster de sala».",
          roomBrandingModeSaving: "Actualizando modo de imagen para {room}\u2026",
          roomBrandingModeSaved: "Modo de imagen de sala actualizado \u2713",
          roomBrandingUploadedOk: "Póster personalizado de sala subido y activo \u2713",
          roomBrandingResetOk: "Imagen de sala restablecida a Global \u2713",
          errRoomBrandingDisabled: "La imagen en espera por sala está desactivada en este servidor.",
          errRoomBrandingNoFile: "Elige primero una imagen PNG o JPEG.",
          errRoomBrandingType: "Solo se admiten imágenes PNG o JPEG.",
          errRoomBrandingSize: "La imagen supera el límite de 2 MB.",
          errRoomBrandingRead: "No se pudo leer el archivo de imagen seleccionado.",
          errRoomBrandingModeFallback: "No se pudo actualizar el modo de imagen para {room} (HTTP {status}).",
          errRoomBrandingModeNetwork: "Error de red al actualizar el modo de imagen.",
          errRoomBrandingUploadFallback: "No se pudo subir el póster para {room} (HTTP {status}).",
          errRoomBrandingUploadNetwork: "Error de red al subir el póster de la sala.",
          errRoomBrandingResetFallback: "No se pudo restablecer la imagen para {room} (HTTP {status}).",
          errRoomBrandingResetNetwork: "Error de red al restablecer la imagen de la sala.",
          tabRadio: "Radio Web",
          tabLists: "Catálogos del servidor",
          listsTabHeading: "Catálogos del servidor",
          listsTabDesc: "Explora todos los catálogos configurados en este servidor (Karaoke Mugen, IPTV/M3U, Películas, Audio y Jellyfin/Plex/Subsonic) desde tu móvil.",
          listsCountBadge: "{count} elementos",
          listsValidationSummary: "Prueba fuentes: {passed} OK \u00b7 {failed} Error \u00b7 {waiting} Esp.",
          listsSearchPlaceholder: "Filtrar catálogos (título, canal, género)\u2026",
          listsSearchBtn: "Filtrar",
          listsRefreshBtn: "Actualizar",
          listsSourceChipsAria: "Selector de catálogo del servidor",
          listsAllChip: "Todos ({count})",
          listsLoading: "Cargando catálogos del servidor\u2026",
          listsEmptyNoCatalogs: "Aún no hay catálogos configurados. Los administradores pueden añadir listas CDN, Karaoke, IPTV, Jellyfin, Plex o Subsonic en NethServer.",
          listsEmptyFilter: "No se encontraron elementos en el catálogo seleccionado.",
          listsSummaryPage: "Mostrando {count} elementos ({total} en total).",
          listsSummarySearch: "Se encontraron {count} elemento(s) en los catálogos.",
          listsPrevPage: "\u2039 Ant.",
          listsNextPage: "Sig. \u203a",
          listsPageOf: "Página {page} / {total}",
          errListsLoadFallback: "No se pudieron cargar los catálogos del servidor (HTTP {status}).",
          errListsNetwork: "Error de red al cargar los catálogos del servidor.",
          radioTabHeading: "Radio Web 24/7",
          radioTabDesc: "Explora emisoras HTTPS 24/7 seleccionadas y más de 40.000 radios en directo. Reproduce al instante en tu sala de VRChat con AudioLink y visualizador GPU, o configura cualquiera como Auto-DJ 24/7.",
          radioInWorldPublished: "Playlists en VRChat: {count} emisoras",
          radioInWorldOff: "Playlists en VRChat: Desactivado",
          radioTargetRoom: "Destino: {room}",
          radioSearchPlaceholder: "Buscar entre 40.000+ emisoras (nombre, género, ciudad)\u2026",
          radioSearchBtn: "Buscar",
          radioGenreChipsAria: "Filtros de género de radio",
          radioGenreTop: "Top",
          radioGenreLofi: "Lo-Fi",
          radioGenreSynthwave: "Synthwave",
          radioGenreEdm: "EDM / Club",
          radioGenreChillout: "Chillout",
          radioGenrePop: "Pop",
          radioGenreRock: "Rock",
          radioGenreJazz: "Jazz",
          radioGenreAnime: "Anime / J-Pop",
          radioGenreGerman: "Alemán",
          btnSetAutoDj: "\uD83D\uDCFB Auto-DJ 24/7",
          titleSetAutoDjInRoom: "Configurar como Auto-DJ 24/7 en {room}",
          btnAutoDjOk: "Auto-DJ \u2713",
          msgRadioFoundOne: "1 emisora de radio lista.",
          msgRadioFoundMany: "{count} emisoras de radio listas.",
          msgRadioCuratedFallback: "Mostrando emisoras 24/7 seleccionadas (directorio en vivo temporalmente no disponible).",
          radioEmpty: "No se encontraron emisoras. Prueba otro género o término de búsqueda.",
          errRadioLoadFallback: "No se pudieron cargar las emisoras de radio (HTTP {status}).",
          errRadioNetwork: "Error de red al cargar las emisoras de radio.",
          roomAutoDjBadgeActive: "Auto-DJ: {title}",
          roomAutoDjBadgeOff: "Auto-DJ: Desactivado",
          roomAutoDjHeading: "Auto-DJ 24/7",
          roomAutoDjModeLabel: "Modo Auto-DJ",
          roomAutoDjOptGlobal: "Predeterminado global (Servidor)",
          roomAutoDjOptCustom: "Emisora / Stream personalizado",
          roomAutoDjOptOff: "Desactivado (Para esta sala)",
          roomAutoDjPresetLabel: "Preajuste de radio rápido",
          roomAutoDjPresetPlaceholder: "Elegir una emisora 24/7\u2026",
          roomAutoDjUrlLabel: "URL del stream personalizado",
          roomAutoDjUrlPlaceholder: "https://stream.example.com/radio.mp3",
          roomAutoDjTitleLabel: "Nombre de emisora / título",
          roomAutoDjTitlePlaceholder: "p. ej. Nightride FM",
          roomAutoDjSaveBtn: "Guardar e iniciar Auto-DJ",
          roomAutoDjOffBtn: "Desactivar",
          roomAutoDjStateActive: "ACTIVO",
          roomAutoDjStateStandby: "EN ESPERA",
          roomAutoDjStateOff: "APAGADO",
          msgAutoDjSaving: "Actualizando Auto-DJ 24/7 para {room}\u2026",
          msgAutoDjSaved: "Auto-DJ 24/7 activo en {room}: {title} \u2713",
          msgAutoDjGlobalSaved: "{room} ahora usa la configuración global de Auto-DJ del servidor \u2713",
          msgAutoDjTurnedOff: "Auto-DJ 24/7 desactivado para {room} \u2713",
          errAutoDjUrlRequired: "Elige un preajuste de radio o introduce una URL http:// o https:// válida.",
          errAutoDjSaveFallback: "No se pudo actualizar Auto-DJ para {room} (HTTP {status}).",
          errAutoDjNetwork: "Error de red al actualizar el Auto-DJ de la sala.",
          roomDisplayHeading: "Pantalla de Sala y Show",
          roomDisplaySeqBadge: "Live #{seq}",
          displayVisLabel: "Estilo de visualizador",
          displayLightshowLabel: "Espectáculo de Luces DMX",
          displayAmbilightLabel: "Ambilight de pantalla",
          displayStereoLabel: "Modo Estéreo 3D",
          displayAspectLabel: "Relación de aspecto",
          displayOptInherit: "Mantener en mundo",
          displayVisSpectrum: "Espectro",
          displayVisRadial: "Radial",
          displayVisWave: "Onda",
          displayVisSynthwave: "Synthwave",
          displayVisPlasma: "Plasma",
          displayLightAuto: "Auto",
          displayLightRave: "Rave",
          displayLightLaser: "Láser",
          displayLightChill: "Chill",
          displayLightStrobe: "Estrobo",
          displayLightOff: "Apagado",
          displayAmbiOff: "Apagado",
          displayAmbiSubtle: "Sutil",
          displayAmbiVivid: "Vívido",
          displayStereo2d: "2D",
          displayStereoSbs: "SBS",
          displayStereoOu: "Arriba-Abajo",
          displayAspectAuto: "Auto",
          displayAspectFill: "Rellenar",
          roomDisplayResetBtn: "Restablecer todo a En mundo",
          roomDisplayPinNotice: "Introduce el PIN de 4 dígitos arriba para cambiar pantalla y show.",
          roomDisplaySaving: "Actualizando pantalla y show para {room}\u2026",
          roomDisplaySavedOk: "Controles de pantalla y show actualizados \u2713",
          roomDisplayResetOk: "Controles de pantalla restablecidos \u2713",
          errDisplaySaveFallback: "No se pudo actualizar la pantalla para {room} (HTTP {status}).",
          errDisplayNetwork: "Error de red al actualizar los controles de pantalla.",
          roomShutdownBadge: "BLOQUEADO",
          roomShutdownTitle: "Bloqueo del creador activo",
          roomMaintenanceBadge: "MANTENIMIENTO",
          roomMaintenanceTitle: "Mantenimiento programado",
          roomShutdownDefaultReason: "Esta sala ha sido cerrada temporalmente por el creador o administrador.",
          errRoomShutdown: "Esta sala está bloqueada por el creador (bloqueo activo).",
          roomPanicBadge: "Bloqueo de pánico",
          roomModHeading: "Moderación del evento y derechos de grupo",
          roomModSeqBadge: "Mod #{seq}",
          roomModMatchHash: "Hash privado",
          roomModMatchPlain: "Texto plano",
          roomModRosterCounts: "Staff {staff} \u00b7 VIP {vip} \u00b7 Bloqueados {blocked}",
          modGroupControlLabel: "Control de grupo",
          modOptInherit: "Heredar",
          modOptOn: "ACTIVADO",
          modOptOff: "DESACTIVADO",
          modGroupOpen: "Todos",
          modGroupStaffOnly: "Solo Staff",
          modGroupLeadOnly: "Solo Lead Staff",
          modSpawnProtectionLabel: "Protección de spawn",
          modControlBoothLabel: "Bloqueo de cabina",
          modPanicLockdownLabel: "Bloqueo de pánico",
          modStaffListLabel: "Staff / Moderadores del evento (1 nombre por línea)",
          modVipListLabel: "Lista VIP / DJ (1 nombre por línea)",
          modBlockedListLabel: "Lista de bloqueo de sala (1 nombre por línea)",
          modNamesPlaceholder: "Un nombre de VRChat por línea",
          modBroadcastLabel: "Aviso en vivo al mundo (máx. 120 car.)",
          modBroadcastPlaceholder: "ej. ¡El set de DJ empieza en 5 minutos!",
          modBroadcastBtn: "Enviar al mundo",
          modLastBroadcastPrefix: "Último aviso: {text}",
          modSaveBtn: "Guardar moderación",
          modResetBtn: "Restablecer moderación",
          modPinNotice: "Introduce el PIN de 4 dígitos arriba para cambiar la moderación y los derechos.",
          modSaving: "Guardando moderación para {room}\u2026",
          modSavedOk: "Moderación del evento y derechos guardados \u2713",
          modBroadcastSending: "Enviando aviso en vivo a {room}\u2026",
          modBroadcastSentOk: "Aviso en vivo enviado al mundo \u2713",
          errModBroadcastEmpty: "Introduce primero un mensaje de aviso.",
          modResetting: "Restableciendo moderación para {room}\u2026",
          modResetOk: "Moderación del evento restablecida \u2713",
          errModSaveFallback: "No se pudo guardar la moderación para {room} (HTTP {status}).",
          errModNetwork: "Error de red al guardar la moderación.",
          errModResetFallback: "No se pudo restablecer la moderación para {room} (HTTP {status}).",
          errModResetNetwork: "Error de red al restablecer la moderación.",
          roomPushTitle: "Notificación Push al Lobby (Todos)",
          roomPushHint: "Se muestra en el HUD VR y pantallas de todos los jugadores con tono de aviso.",
          roomPushPlaceholder: "ej. ¡El set de DJ empieza en 5 minutos!",
          roomPushBtn: "Enviar Push",
          roomPushPreset0: "¡El show empieza en 5 min!",
          roomPushPreset1: "Pausa breve (5 min)",
          roomPushPreset2: "¡Nuevo DJ en vivo en el escenario!",
          roomPushLastPrefix: "Último push #{seq}: {text}",
          roomPushLivePrefix: "Push Lobby #{seq}: {text}",
          roomPushSeqPill: "Push #{seq}",
          roomPushSending: "Enviando notificación push a {room}\u2026",
          roomPushSentOk: "Notificación push enviada a todo el lobby \u2713",
          errRoomPushEmpty: "Introduce primero un mensaje push."
        }
      };

      var currentLang = "en";
      var langSelect = document.getElementById("langSelect");

      function normalizeLangCode(raw) {
        if (!raw || typeof raw !== "string") return "";
        var base = raw.trim().toLowerCase().replace(/_/g, "-").split("-")[0];
        return SUPPORTED_LANGS.indexOf(base) >= 0 ? base : "";
      }

      function getStorageSafe() {
        try {
          if (typeof localStorage !== "undefined" && localStorage) return localStorage;
        } catch (_e) {}
        try {
          if (typeof window !== "undefined" && window && window.localStorage) return window.localStorage;
        } catch (_e2) {}
        return null;
      }

      function readStoredLang() {
        try {
          var st = getStorageSafe();
          if (st && typeof st.getItem === "function") {
            return normalizeLangCode(st.getItem(LANG_STORAGE_KEY) || "");
          }
        } catch (_e) {}
        return "";
      }

      function writeStoredLang(lang) {
        try {
          var st = getStorageSafe();
          if (st && typeof st.setItem === "function") {
            st.setItem(LANG_STORAGE_KEY, lang);
          }
        } catch (_e) {}
      }

      function detectInitialLang() {
        // 1. URL query ?lang=<code> (supports 2-letter or BCP-47, case-insensitive; persists to localStorage)
        try {
          var searchStr = (typeof window !== "undefined" && window.location && window.location.search) || "";
          if (searchStr) {
            var params = new URLSearchParams(searchStr);
            if (params.has("lang")) {
              var qLang = normalizeLangCode(params.get("lang") || "");
              if (qLang) {
                writeStoredLang(qLang);
                return qLang;
              }
            }
          }
        } catch (_e) {}

        // 2. Persisted user choice in localStorage
        var stored = readStoredLang();
        if (stored) return stored;

        // 3. Browser language preference (navigator.languages / navigator.language)
        try {
          if (typeof navigator !== "undefined" && navigator) {
            if (Array.isArray(navigator.languages)) {
              for (var i = 0; i < navigator.languages.length; i++) {
                var matched = normalizeLangCode(navigator.languages[i]);
                if (matched) return matched;
              }
            }
            if (navigator.language) {
              var single = normalizeLangCode(navigator.language);
              if (single) return single;
            }
          }
        } catch (_e2) {}

        // 4. International VRChat default
        return "en";
      }

      function t(key, vars) {
        var dict = I18N[currentLang] || I18N.en;
        var str = Object.prototype.hasOwnProperty.call(dict, key)
          ? dict[key]
          : (Object.prototype.hasOwnProperty.call(I18N.en, key) ? I18N.en[key] : key);
        if (vars) {
          for (var vKey in vars) {
            if (Object.prototype.hasOwnProperty.call(vars, vKey)) {
              str = str.split("{" + vKey + "}").join(String(vars[vKey]));
            }
          }
        }
        return str;
      }

      function applyTranslations() {
        if (typeof document !== "undefined" && document) {
          if (document.documentElement) {
            document.documentElement.lang = currentLang;
          }
          document.title = t("pageTitle");
          if (typeof document.querySelectorAll === "function") {
            var textNodes = document.querySelectorAll("[data-i18n]");
            for (var i = 0; i < textNodes.length; i++) {
              var k = textNodes[i].getAttribute("data-i18n");
              if (k) textNodes[i].textContent = t(k);
            }
            var phNodes = document.querySelectorAll("[data-i18n-placeholder]");
            for (var j = 0; j < phNodes.length; j++) {
              var pk = phNodes[j].getAttribute("data-i18n-placeholder");
              if (pk) {
                var pv = t(pk);
                phNodes[j].placeholder = pv;
                if (typeof phNodes[j].setAttribute === "function") {
                  phNodes[j].setAttribute("placeholder", pv);
                }
              }
            }
            var titleNodes = document.querySelectorAll("[data-i18n-title]");
            for (var m = 0; m < titleNodes.length; m++) {
              var tk = titleNodes[m].getAttribute("data-i18n-title");
              if (tk) {
                var tv = t(tk);
                titleNodes[m].title = tv;
                if (typeof titleNodes[m].setAttribute === "function") {
                  titleNodes[m].setAttribute("title", tv);
                }
              }
            }
            var ariaNodes = document.querySelectorAll("[data-i18n-aria]");
            for (var a = 0; a < ariaNodes.length; a++) {
              var ak = ariaNodes[a].getAttribute("data-i18n-aria");
              if (ak && typeof ariaNodes[a].setAttribute === "function") {
                ariaNodes[a].setAttribute("aria-label", t(ak));
              }
            }
          }
        }
        if (langSelect) {
          langSelect.value = currentLang;
        }
      }

      var tabBtnRemote = document.getElementById("tabBtnRemote");
      var tabBtnRadio = document.getElementById("tabBtnRadio");
      var tabBtnLists = document.getElementById("tabBtnLists");
      var tabBtnCatalog = document.getElementById("tabBtnCatalog");
      var tabBtnRelay = document.getElementById("tabBtnRelay");
      var tabRemote = document.getElementById("tabRemote");
      var tabRadio = document.getElementById("tabRadio");
      var tabLists = document.getElementById("tabLists");
      var tabCatalog = document.getElementById("tabCatalog");
      var tabRelay = document.getElementById("tabRelay");

      function setTab(which) {
        var isRem = which === "remote";
        var isRad = which === "radio";
        var isLst = which === "lists";
        var isCat = which === "catalog";
        var isRel = which === "relay";
        tabBtnRemote.classList.toggle("active", isRem);
        if (tabBtnRadio) tabBtnRadio.classList.toggle("active", isRad);
        if (tabBtnLists) tabBtnLists.classList.toggle("active", isLst);
        tabBtnCatalog.classList.toggle("active", isCat);
        tabBtnRelay.classList.toggle("active", isRel);
        tabBtnRemote.setAttribute("aria-selected", isRem ? "true" : "false");
        if (tabBtnRadio) tabBtnRadio.setAttribute("aria-selected", isRad ? "true" : "false");
        if (tabBtnLists) tabBtnLists.setAttribute("aria-selected", isLst ? "true" : "false");
        tabBtnCatalog.setAttribute("aria-selected", isCat ? "true" : "false");
        tabBtnRelay.setAttribute("aria-selected", isRel ? "true" : "false");
        tabRemote.classList.toggle("hidden", !isRem);
        if (tabRadio) tabRadio.classList.toggle("hidden", !isRad);
        if (tabLists) tabLists.classList.toggle("hidden", !isLst);
        tabCatalog.classList.toggle("hidden", !isCat);
        tabRelay.classList.toggle("hidden", !isRel);
        if (isRad && !radioTabLoaded) {
          loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
        }
        if (isLst && !listsTabLoaded) {
          loadServerListsIndex(false);
        }
      }
      tabBtnRemote.addEventListener("click", function () { setTab("remote"); });
      if (tabBtnRadio) tabBtnRadio.addEventListener("click", function () { setTab("radio"); });
      if (tabBtnLists) tabBtnLists.addEventListener("click", function () { setTab("lists"); });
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

      function setPreviewImgSrc(imgEl, nextSrc) {
        if (!imgEl) return;
        var clean = String(nextSrc || "").trim();
        if (!clean) {
          if (imgEl.hasAttribute && imgEl.hasAttribute("src")) imgEl.removeAttribute("src");
          if (imgEl.hasAttribute && imgEl.hasAttribute("data-preview-src")) imgEl.removeAttribute("data-preview-src");
          return;
        }
        var prev = (imgEl.getAttribute && imgEl.getAttribute("data-preview-src")) || "";
        if (prev !== clean) {
          if (imgEl.setAttribute) imgEl.setAttribute("data-preview-src", clean);
          imgEl.src = clean;
        }
      }

      function createLoadMoreWrap(remaining, onLoadMore, roleName) {
        var wrap = document.createElement("div");
        wrap.className = "load-more-wrap";
        var moreBtn = document.createElement("button");
        moreBtn.type = "button";
        moreBtn.className = "sec";
        if (roleName) moreBtn.setAttribute("data-role", roleName);
        moreBtn.textContent = t("btnLoadMoreCatalog", { remaining: remaining });
        moreBtn.addEventListener("click", onLoadMore);
        wrap.appendChild(moreBtn);
        return wrap;
      }

      function normalizeMediaType(rawType) {
        var mt = String(rawType || "").toLowerCase().trim();
        if (mt === "audio" || mt === "music") return "audio";
        if (mt === "live" || mt === "livestream") return "live";
        if (mt === "video" || mt === "movie" || mt === "episode") return "video";
        return "auto";
      }

      function normalizeMediaUrl(raw) {
        var val = String(raw || "").trim();
        if (!val) return "";
        var spotifyUri = /^spotify:(track|album|playlist):([A-Za-z0-9]+)$/i.exec(val);
        if (spotifyUri) {
          return "https://open.spotify.com/" + spotifyUri[1].toLowerCase() + "/" + spotifyUri[2];
        }
        if (/^(?:https?|rtsps?|rtmps?|srt|udp|rtp|mmsh?):\/\/\S+$/i.test(val)) return val;
        if (/^(?:(?:www\.|m\.)?twitch\.tv|(?:www\.|m\.|music\.)?youtube\.com|youtu\.be|(?:www\.|m\.|on\.)?soundcloud\.com|open\.spotify\.com)\/\S+$/i.test(val)) {
          return "https://" + val;
        }
        return "";
      }

      function isRtspUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        return Boolean(norm && /^rtsps?:\/\/\S+$/i.test(norm));
      }

      function isRtmpUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        return Boolean(norm && /^rtmps?:\/\/\S+$/i.test(norm));
      }

      function isLiveProtocolUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        return Boolean(norm && /^(?:rtsps?|rtmps?|srt|udp|rtp|mmsh?):\/\/\S+$/i.test(norm));
      }

      function isMpegTsUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || isLiveProtocolUrl(norm)) return false;
        return /\.(?:ts|m2ts|mts)(?:[?#]|$)/i.test(norm);
      }

      function isDashUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || isLiveProtocolUrl(norm)) return false;
        return /\.mpd(?:[?#]|$)|\/manifest\(format=mpd/i.test(norm);
      }

      function isM3uPlaylistUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || isLiveProtocolUrl(norm)) return false;
        return /\.m3u(?:[?#]|$)/i.test(norm);
      }

      function isWrapperPlaylistUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || isLiveProtocolUrl(norm)) return false;
        return /\.(?:pls|xspf|asx)(?:[?#]|$)/i.test(norm);
      }

      function isM3u8Url(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || isLiveProtocolUrl(norm)) return false;
        return /\.m3u8(?:[?#]|$)/i.test(norm);
      }

      function isSoundCloudUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm) return false;
        return /^https?:\/\/(?:www\.|m\.|on\.)?soundcloud\.com\/\S+$/i.test(norm);
      }

      function isSpotifyUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm) return false;
        return /^https?:\/\/open\.spotify\.com\/(?:intl-[a-z0-9-]+\/)?(track|album|playlist)\/[A-Za-z0-9]+/i.test(norm);
      }

      function isYouTubeUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm) return false;
        return /^https?:\/\/(?:(?:www\.|m\.|music\.)?youtube\.com|youtu\.be)\//i.test(norm);
      }

      function isImportablePlaylistUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || isSpotifyUrl(norm) || isLiveProtocolUrl(norm)) return false;
        if (isM3uPlaylistUrl(norm) || isM3u8Url(norm) || isWrapperPlaylistUrl(norm)) return true;
        if (isSoundCloudUrl(norm)) {
          return /\/sets\/[^/?#]+/i.test(norm);
        }
        if (isYouTubeUrl(norm)) {
          return /\/playlist\b/i.test(norm) || /[?&]list=[^&#]+/i.test(norm);
        }
        return false;
      }

      function isWebStreamPreviewUrl(raw) {
        var norm = normalizeMediaUrl(raw);
        if (!norm || !/^https?:\/\//i.test(norm)) return false;
        if (
          isTwitchLiveUrl(norm) ||
          isSoundCloudUrl(norm) ||
          isSpotifyUrl(norm) ||
          isYouTubeUrl(norm) ||
          isM3uPlaylistUrl(norm) ||
          isWrapperPlaylistUrl(norm) ||
          isM3u8Url(norm) ||
          isDashUrl(norm) ||
          isMpegTsUrl(norm)
        ) {
          return false;
        }
        if (/\.(?:mp4|m4v|webm|mkv|mov|avi|flv|wmv|ogv|3gp|mp3|ogg|wav|flac|aac|m4a|opus|wma|alac|aiff|aif|mka)(?:[?#]|$)/i.test(norm)) {
          return false;
        }
        return true;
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
      var SINGER_STORAGE_KEY = "vrvideo_singer_name";
      var LAST_ROOM_STORAGE_KEY = "vrvideo_last_room";
      var FAVORITES_STORAGE_KEY = "vrvideo_favorites";
      var HISTORY_STORAGE_KEY = "vrvideo_history";
      var MAX_FAVORITES = 50;
      var MAX_HISTORY = 30;
      var roomPrevBtn = document.getElementById("roomPrevBtn");
      var roomNumberInput = document.getElementById("roomNumberInput");
      var roomNextBtn = document.getElementById("roomNextBtn");
      var roomPin = document.getElementById("roomPin");
      var setPinBtn = document.getElementById("setPinBtn");
      var roomLabelInput = document.getElementById("roomLabelInput");
      var saveRoomLabelBtn = document.getElementById("saveRoomLabelBtn");
      var roomLivePill = document.getElementById("roomLivePill");
      var roomLabelTag = document.getElementById("roomLabelTag");
      var roomHostBadge = document.getElementById("roomHostBadge");
      var roomEventSyncBadge = document.getElementById("roomEventSyncBadge");
      var roomUpvoteBadge = document.getElementById("roomUpvoteBadge");
      var roomAutoDjBadge = document.getElementById("roomAutoDjBadge");
      var hostOnlyToggle = document.getElementById("hostOnlyToggle");
      var guestMaxInput = document.getElementById("guestMaxInput");
      var eventSyncToggle = document.getElementById("eventSyncToggle");
      var upvoteQueueToggle = document.getElementById("upvoteQueueToggle");
      var saveHostPolicyBtn = document.getElementById("saveHostPolicyBtn");
      var roomAutoDjWrap = document.getElementById("roomAutoDjWrap");
      var roomAutoDjStatePill = document.getElementById("roomAutoDjStatePill");
      var roomAutoDjModeSelect = document.getElementById("roomAutoDjModeSelect");
      var roomAutoDjPresetSelect = document.getElementById("roomAutoDjPresetSelect");
      var roomAutoDjCustomFields = document.getElementById("roomAutoDjCustomFields");
      var roomAutoDjUrlInput = document.getElementById("roomAutoDjUrlInput");
      var roomAutoDjTitleInput = document.getElementById("roomAutoDjTitleInput");
      var roomAutoDjSaveBtn = document.getElementById("roomAutoDjSaveBtn");
      var roomAutoDjOffBtn = document.getElementById("roomAutoDjOffBtn");
      var roomAutoDjMsg = document.getElementById("roomAutoDjMsg");
      var radioInWorldBadge = document.getElementById("radioInWorldBadge");
      var radioValidationBadge = document.getElementById("radioValidationBadge");
      var radioTargetRoomBadge = document.getElementById("radioTargetRoomBadge");
      var radioSearchForm = document.getElementById("radioSearchForm");
      var radioSearchInput = document.getElementById("radioSearchInput");
      var radioSearchBtn = document.getElementById("radioSearchBtn");
      var radioGenreChips = document.getElementById("radioGenreChips");
      var radioValidationChips = document.getElementById("radioValidationChips");
      var radioMsg = document.getElementById("radioMsg");
      var radioResults = document.getElementById("radioResults");
      var radioPager = document.getElementById("radioPager");
      var radioPrevBtn = document.getElementById("radioPrevBtn");
      var radioPageInfo = document.getElementById("radioPageInfo");
      var radioNextBtn = document.getElementById("radioNextBtn");
      var searchValidationChips = document.getElementById("searchValidationChips");
      var listsCountBadge = document.getElementById("listsCountBadge");
      var listsValidationBadge = document.getElementById("listsValidationBadge");
      var listsTargetRoomBadge = document.getElementById("listsTargetRoomBadge");
      var listsSearchForm = document.getElementById("listsSearchForm");
      var listsSearchInput = document.getElementById("listsSearchInput");
      var listsSearchBtn = document.getElementById("listsSearchBtn");
      var listsRefreshBtn = document.getElementById("listsRefreshBtn");
      var listsSourceChips = document.getElementById("listsSourceChips");
      var listsValidationChips = document.getElementById("listsValidationChips");
      var listsMsg = document.getElementById("listsMsg");
      var listsResults = document.getElementById("listsResults");
      var listsPager = document.getElementById("listsPager");
      var listsPrevBtn = document.getElementById("listsPrevBtn");
      var listsPageInfo = document.getElementById("listsPageInfo");
      var listsNextBtn = document.getElementById("listsNextBtn");
      var roomBrandingWrap = document.getElementById("roomBrandingWrap");
      var roomBrandingBadge = document.getElementById("roomBrandingBadge");
      var studioLayoutBadge = document.getElementById("studioLayoutBadge");
      var roomBrandingModeSelect = document.getElementById("roomBrandingModeSelect");
      var roomBrandingPreviewBox = document.getElementById("roomBrandingPreviewBox");
      var roomBrandingPreviewImg = document.getElementById("roomBrandingPreviewImg");
      var roomBrandingPreviewEmpty = document.getElementById("roomBrandingPreviewEmpty");
      var studioLiveThemeBar = document.getElementById("studioLiveThemeBar");
      var studioLiveTitleText = document.getElementById("studioLiveTitleText");
      var studioLiveVenuePill = document.getElementById("studioLiveVenuePill");
      var studioLiveTickerText = document.getElementById("studioLiveTickerText");
      var studioTileLogo = document.getElementById("studioTileLogo");
      var studioTilePoster = document.getElementById("studioTilePoster");
      var studioTileBanner = document.getElementById("studioTileBanner");
      var studioPreviewLogo = document.getElementById("studioPreviewLogo");
      var studioPreviewPoster = document.getElementById("studioPreviewPoster");
      var studioPreviewBanner = document.getElementById("studioPreviewBanner");
      var studioEmptyLogo = document.getElementById("studioEmptyLogo");
      var studioEmptyPoster = document.getElementById("studioEmptyPoster");
      var studioEmptyBanner = document.getElementById("studioEmptyBanner");
      var studioFileLogo = document.getElementById("studioFileLogo");
      var studioFilePoster = document.getElementById("studioFilePoster");
      var studioFileBanner = document.getElementById("studioFileBanner");
      var studioClearLogoBtn = document.getElementById("studioClearLogoBtn");
      var studioClearPosterBtn = document.getElementById("studioClearPosterBtn");
      var studioClearBannerBtn = document.getElementById("studioClearBannerBtn");
      var studioVenueChips = document.getElementById("studioVenueChips");
      var studioColorAInput = document.getElementById("studioColorAInput");
      var studioColorBInput = document.getElementById("studioColorBInput");
      var studioColorAHex = document.getElementById("studioColorAHex");
      var studioColorBHex = document.getElementById("studioColorBHex");
      var studioClearColorsBtn = document.getElementById("studioClearColorsBtn");
      var studioPaletteChips = document.getElementById("studioPaletteChips");
      var studioEventTitleInput = document.getElementById("studioEventTitleInput");
      var studioEventTickerInput = document.getElementById("studioEventTickerInput");
      var studioSaveThemeBtn = document.getElementById("studioSaveThemeBtn");
      var studioApplyAtlasBtn = document.getElementById("studioApplyAtlasBtn");
      var roomBrandingFileInput = document.getElementById("roomBrandingFileInput");
      var roomBrandingUploadBtn = document.getElementById("roomBrandingUploadBtn");
      var roomBrandingResetBtn = document.getElementById("roomBrandingResetBtn");
      var roomBrandingPinNote = document.getElementById("roomBrandingPinNote");
      var roomBrandingMsg = document.getElementById("roomBrandingMsg");
      var roomDisplayStudioWrap = document.getElementById("roomDisplayStudioWrap");
      var roomDisplaySeqBadge = document.getElementById("roomDisplaySeqBadge");
      var displayVisChips = document.getElementById("displayVisChips");
      var displayLightshowChips = document.getElementById("displayLightshowChips");
      var displayAmbilightChips = document.getElementById("displayAmbilightChips");
      var displayStereoChips = document.getElementById("displayStereoChips");
      var displayAspectChips = document.getElementById("displayAspectChips");
      var roomDisplayResetBtn = document.getElementById("roomDisplayResetBtn");
      var roomDisplayPinNote = document.getElementById("roomDisplayPinNote");
      var roomDisplayMsg = document.getElementById("roomDisplayMsg");
      var roomMaintenanceBanner = document.getElementById("roomMaintenanceBanner");
      var roomMaintenanceMessageText = document.getElementById("roomMaintenanceMessageText");
      var roomMaintenanceReconnectText = document.getElementById("roomMaintenanceReconnectText");
      var roomShutdownBanner = document.getElementById("roomShutdownBanner");
      var roomShutdownReasonText = document.getElementById("roomShutdownReasonText");
      var roomShutdownBadge = document.getElementById("roomShutdownBadge");
      var roomPanicBadge = document.getElementById("roomPanicBadge");
      var roomModerationWrap = document.getElementById("roomModerationWrap");
      var roomModSeqBadge = document.getElementById("roomModSeqBadge");
      var roomModMatchBadge = document.getElementById("roomModMatchBadge");
      var roomModRosterCountBadge = document.getElementById("roomModRosterCountBadge");
      var modGroupControlSelect = document.getElementById("modGroupControlSelect");
      var modSpawnProtectionSelect = document.getElementById("modSpawnProtectionSelect");
      var modControlBoothSelect = document.getElementById("modControlBoothSelect");
      var modPanicLockdownSelect = document.getElementById("modPanicLockdownSelect");
      var modStaffInput = document.getElementById("modStaffInput");
      var modVipInput = document.getElementById("modVipInput");
      var modBlockedInput = document.getElementById("modBlockedInput");
      var modBroadcastInput = document.getElementById("modBroadcastInput");
      var modBroadcastBtn = document.getElementById("modBroadcastBtn");
      var modLastBroadcastBar = document.getElementById("modLastBroadcastBar");
      var roomPushBox = document.getElementById("roomPushBox");
      var roomPushInput = document.getElementById("roomPushInput");
      var roomPushBtn = document.getElementById("roomPushBtn");
      var roomPushSeqBadge = document.getElementById("roomPushSeqBadge");
      var roomPushLastBar = document.getElementById("roomPushLastBar");
      var roomPushMsg = document.getElementById("roomPushMsg");
      var portalPushToast = document.getElementById("portalPushToast");
      var portalPushToastText = document.getElementById("portalPushToastText");
      var portalPushToastCloseBtn = document.getElementById("portalPushToastCloseBtn");
      var modSaveBtn = document.getElementById("modSaveBtn");
      var modResetBtn = document.getElementById("modResetBtn");
      var modPinNote = document.getElementById("modPinNote");
      var modMsg = document.getElementById("modMsg");
      var singerNameInput = document.getElementById("singerNameInput");
      var clearRoomBtn = document.getElementById("clearRoomBtn");
      var pinActionMsg = document.getElementById("pinActionMsg");
      var roomBadge = document.getElementById("roomBadge");
      var roomBoundBanner = document.getElementById("roomBoundBanner");
      var roomBoundLabel = document.getElementById("roomBoundLabel");
      var sharedLinkBanner = document.getElementById("sharedLinkBanner");
      var sharedLinkPreview = document.getElementById("sharedLinkPreview");
      var sharedPlayNowBtn = document.getElementById("sharedPlayNowBtn");
      var sharedQueueBtn = document.getElementById("sharedQueueBtn");
      var sharedDismissBtn = document.getElementById("sharedDismissBtn");
      var liveChannelsCard = document.getElementById("liveChannelsCard");
      var liveChannelsList = document.getElementById("liveChannelsList");
      var refreshLiveChannelsBtn = document.getElementById("refreshLiveChannelsBtn");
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
      var filterChipRadio = document.getElementById("filterChipRadio");
      var vocalReduceWrap = document.getElementById("vocalReduceWrap");
      var vocalReduceToggle = document.getElementById("vocalReduceToggle");
      var audioDspWrap = document.getElementById("audioDspWrap");
      var dspPitchSelect = document.getElementById("dspPitchSelect");
      var dspSpeedSelect = document.getElementById("dspSpeedSelect");
      var dspNormalizeToggle = document.getElementById("dspNormalizeToggle");
      var directUrlBar = document.getElementById("directUrlBar");
      var directTwitchBadge = document.getElementById("directTwitchBadge");
      var directSoundcloudBadge = document.getElementById("directSoundcloudBadge");
      var directSpotifyBadge = document.getElementById("directSpotifyBadge");
      var directRtspBadge = document.getElementById("directRtspBadge");
      var directRtmpBadge = document.getElementById("directRtmpBadge");
      var directTsBadge = document.getElementById("directTsBadge");
      var directM3uBadge = document.getElementById("directM3uBadge");
      var directWebBadge = document.getElementById("directWebBadge");
      var directPlaylistBadge = document.getElementById("directPlaylistBadge");
      var directSpotifyResolveBtn = document.getElementById("directSpotifyResolveBtn");
      var directPlaylistResolveBtn = document.getElementById("directPlaylistResolveBtn");
      var directUrlPreview = document.getElementById("directUrlPreview");
      var directPlayNowBtn = document.getElementById("directPlayNowBtn");
      var directSendRoomBtn = document.getElementById("directSendRoomBtn");
      var directAddCatalogBtn = document.getElementById("directAddCatalogBtn");
      var m3uImportToggleBtn = document.getElementById("m3uImportToggleBtn");
      var m3uImportPanel = document.getElementById("m3uImportPanel");
      var m3uFileInput = document.getElementById("m3uFileInput");
      var m3uFileBtn = document.getElementById("m3uFileBtn");
      var m3uResolveTextBtn = document.getElementById("m3uResolveTextBtn");
      var m3uClearTextBtn = document.getElementById("m3uClearTextBtn");
      var m3uTextInput = document.getElementById("m3uTextInput");
      var remoteMsg = document.getElementById("remoteMsg");
      var searchResults = document.getElementById("searchResults");
      var personalLibSummaryCount = document.getElementById("personalLibSummaryCount");
      var libTabFavs = document.getElementById("libTabFavs");
      var libTabHist = document.getElementById("libTabHist");
      var clearHistoryBtn = document.getElementById("clearHistoryBtn");
      var personalLibList = document.getElementById("personalLibList");

      var activeFilter = "all";
      var activeSearchStatus = "all";
      var searchDebounceTimer = null;
      var lastSearchSeq = 0;
      var roomsEnabled = true;
      var searchEnabled = true;
      var radioDirectoryEnabled = true;
      var globalPublishRadioCatalog = true;
      var globalRadioCatalogCount = 0;
      var globalAutoDjEnabled = false;
      var globalAutoDjDefaultTitle = "24/7 Auto-DJ";
      var roomAutoDjMode = "global";
      var roomAutoDjUrl = "";
      var roomAutoDjTitle = "";
      var roomAutoDjActive = false;
      var roomAutoDjEffectiveTitle = "";
      var roomAutoDjBusy = false;
      var activeRadioGenre = "top";
      var activeRadioStatus = "all";
      var radioCurrentPage = 0;
      var radioLastPageIndex = 1;
      var radioLastPageTotal = 1;
      var radioValidationSummary = null;
      var radioStationsData = [];
      var radioCuratedPresets = [];
      var radioTabLoaded = false;
      var radioLastLiveAvailable = true;
      var radioLastSummaryKind = "none";
      var radioSearchSeq = 0;
      var radioSearchDebounceTimer = null;
      var vocalReductionAvailable = false;
      var liveIngestEnabled = true;
      var audioDspAvailable = false;
      var MAX_ROOM_BRANDING_BYTES = 2 * 1024 * 1024;
      var STUDIO_AUTO_RESIZE_THRESHOLD_BYTES = 1536 * 1024;
      var MAX_STUDIO_CLIENT_FILE_BYTES = 25 * 1024 * 1024;
      var STUDIO_SLOTS = ["logo", "poster", "banner"];
      var STUDIO_VENUE_MODES = ["default", "club", "bar", "cinema", "karaoke", "panel", "expo"];
      var STUDIO_SLOT_LIMITS = {
        logo: { maxW: 768, maxH: 768 },
        poster: { maxW: 1280, maxH: 1280 },
        banner: { maxW: 1600, maxH: 800 }
      };
      var roomBrandingEnabled = true;
      var roomBrandingRequirePin = false;
      var globalIdleBrandingAvailable = false;
      var roomBrandingMode = "global";
      var roomBrandingLayout = "single";
      var roomBrandingVersion = "";
      var roomHasCustomBranding = false;
      var roomBrandingBusy = false;
      var studioVenueMode = "default";
      var studioBrandColorA = "";
      var studioBrandColorB = "";
      var studioEventTitle = "";
      var studioEventTicker = "";
      var studioPendingSlots = { logo: "", poster: "", banner: "" };
      var studioPendingDataUrls = { logo: "", poster: "", banner: "" };
      var studioClearedSlots = { logo: false, poster: false, banner: false };
      var studioSlotBroken = { logo: false, poster: false, banner: false };
      var roomDisplayState = {
        visualizerMode: "inherit",
        lightshowPreset: "inherit",
        stereoMode: "inherit",
        aspectMode: "inherit",
        ambilightPreset: "inherit"
      };
      var roomDisplaySeq = 0;
      var roomDisplayBusy = false;
      var roomShutdown = false;
      var roomShutdownReason = "";
      var maintenanceActive = false;
      var maintenanceMessage = "";
      var maintenanceStartedAtUnix = 0;
      var maintenanceExpiresAtUnix = 0;
      var maintenanceReconnecting = false;
      var DEFAULT_MAINTENANCE_MESSAGE = "Scheduled maintenance: VR-Video backend is updating (~2-5 min brief interruption). Currently playing videos continue; new links will work again shortly.";
      var MAINTENANCE_RECONNECT_TEXT = "Backend is restarting during scheduled maintenance \u2014 reconnecting automatically\u2026";
      var roomModerationSeq = 0;
      var roomModMatchMode = "hash";
      var roomGroupControlMode = "inherit";
      var roomSpawnProtection = "inherit";
      var roomControlBoothLock = "inherit";
      var roomPanicLockdown = "inherit";
      var roomStaffCount = 0;
      var roomVipCount = 0;
      var roomBlockedCount = 0;
      var roomBroadcastSeq = 0;
      var roomBroadcastText = "";
      var lastSeenPushToastSeq = -1;
      var pushToastTimer = null;
      var roomModBusy = false;
      var modListTouched = { staff: false, vip: false, blocked: false };
      var studioThemeTouched = false;
      var communityPasscodeRequired = false;
      var activeRoomPin = "";
      var activeRoomLabel = "";
      var roomPinProtected = false;
      var roomHostOnlyControl = false;
      var roomEventSyncEnabled = false;
      var roomUpvoteQueueEnabled = false;
      var votedSeqsByRoom = {};
      var pendingSharedLink = null;
      var liveChannelsData = [];
      var activeQueueActionBtns = [];
      var activeSearchFavBtns = [];
      var activeCatalogFavBtns = [];
      var activePlaylistQueueAllBtns = [];
      var lastRoomStateData = null;
      var lastRoomStateStatus = "checking";
      var lastRoomStateFingerprint = "";
      var roomPollInFlight = false;
      var lastRoomFetchAtMs = 0;
      var ROOM_SYNC_POLL_INTERVAL_MS = 5000;
      var roomLivePollTimer = null;
      var lastSearchState = { mode: "flat", items: [], series: [], spotify: null, playlist: null, query: "" };
      var lastSearchSummary = { kind: "none", count: 0, warnings: [] };
      var activePersonalLibTab = "favorites";
      var localFavorites = [];
      var localHistory = [];

      function readStoredList(storageKey, maxLen) {
        try {
          var st = getStorageSafe();
          if (!st || typeof st.getItem !== "function") return [];
          var raw = st.getItem(storageKey);
          if (!raw) return [];
          var parsed = JSON.parse(raw);
          if (!Array.isArray(parsed)) return [];
          var out = [];
          for (var i = 0; i < parsed.length && out.length < maxLen; i++) {
            var it = parsed[i];
            if (!it || typeof it !== "object") continue;
            var u = String(it.url || "").trim();
            if (!u) continue;
            out.push({
              url: u,
              title: String(it.title || u).slice(0, 160),
              artist: String(it.artist || "").slice(0, 120),
              mediaType: normalizeMediaType(it.mediaType || "auto"),
              duration: Number(it.duration || 0) || 0,
              thumbnailUrl: String(it.thumbnailUrl || "").trim()
            });
          }
          return out;
        } catch (_e) {
          return [];
        }
      }

      function writeStoredList(storageKey, list, maxLen) {
        try {
          var st = getStorageSafe();
          if (st && typeof st.setItem === "function") {
            st.setItem(storageKey, JSON.stringify((list || []).slice(0, maxLen)));
          }
        } catch (_e) {}
      }

      function isFavoritedUrl(url) {
        var clean = String(url || "").trim();
        if (!clean) return false;
        for (var i = 0; i < localFavorites.length; i++) {
          if (localFavorites[i].url === clean) return true;
        }
        return false;
      }

      function updateFavButtonVisual(btn, url) {
        if (!btn) return;
        var fav = isFavoritedUrl(url);
        btn.textContent = fav ? "\u2605" : "\u2606";
        btn.classList.toggle("fav-active", fav);
        var lbl = fav ? t("btnFavRemove") : t("btnFavAdd");
        btn.title = lbl;
        if (typeof btn.setAttribute === "function") {
          btn.setAttribute("aria-label", lbl);
          btn.setAttribute("aria-pressed", fav ? "true" : "false");
        }
      }

      function syncAllFavoriteButtons() {
        for (var i = 0; i < activeSearchFavBtns.length; i++) {
          updateFavButtonVisual(activeSearchFavBtns[i].btn, activeSearchFavBtns[i].url);
        }
        for (var j = 0; j < activeCatalogFavBtns.length; j++) {
          updateFavButtonVisual(activeCatalogFavBtns[j].btn, activeCatalogFavBtns[j].url);
        }
      }

      function toggleFavoriteEntry(entry) {
        var cleanUrl = String((entry && entry.url) || "").trim();
        if (!cleanUrl) return;
        var next = [];
        var existed = false;
        for (var i = 0; i < localFavorites.length; i++) {
          if (localFavorites[i].url === cleanUrl) {
            existed = true;
          } else {
            next.push(localFavorites[i]);
          }
        }
        if (!existed) {
          next.unshift({
            url: cleanUrl,
            title: String((entry && entry.title) || cleanUrl).slice(0, 160),
            artist: String((entry && entry.artist) || "").slice(0, 120),
            mediaType: normalizeMediaType((entry && entry.mediaType) || "auto"),
            duration: Number((entry && entry.duration) || 0) || 0,
            thumbnailUrl: String((entry && entry.thumbnailUrl) || "").trim()
          });
        }
        localFavorites = next.slice(0, MAX_FAVORITES);
        writeStoredList(FAVORITES_STORAGE_KEY, localFavorites, MAX_FAVORITES);
        syncAllFavoriteButtons();
        renderPersonalLibrary();
      }

      function recordHistoryEntry(entry) {
        var cleanUrl = String((entry && entry.url) || "").trim();
        if (!cleanUrl) return;
        var next = [];
        for (var i = 0; i < localHistory.length; i++) {
          if (localHistory[i].url !== cleanUrl) {
            next.push(localHistory[i]);
          }
        }
        next.unshift({
          url: cleanUrl,
          title: String((entry && entry.title) || cleanUrl).slice(0, 160),
          artist: String((entry && entry.artist) || "").slice(0, 120),
          mediaType: normalizeMediaType((entry && entry.mediaType) || "auto"),
          duration: Number((entry && entry.duration) || 0) || 0,
          thumbnailUrl: String((entry && entry.thumbnailUrl) || "").trim()
        });
        localHistory = next.slice(0, MAX_HISTORY);
        writeStoredList(HISTORY_STORAGE_KEY, localHistory, MAX_HISTORY);
        renderPersonalLibrary();
      }

      function removePersonalEntry(kind, url) {
        var cleanUrl = String(url || "").trim();
        if (kind === "favorites") {
          localFavorites = localFavorites.filter(function (it) { return it.url !== cleanUrl; });
          writeStoredList(FAVORITES_STORAGE_KEY, localFavorites, MAX_FAVORITES);
          syncAllFavoriteButtons();
        } else {
          localHistory = localHistory.filter(function (it) { return it.url !== cleanUrl; });
          writeStoredList(HISTORY_STORAGE_KEY, localHistory, MAX_HISTORY);
        }
        renderPersonalLibrary();
      }

      function createFavoriteToggleButton(entryObj, scope) {
        var favBtn = document.createElement("button");
        favBtn.type = "button";
        favBtn.className = "sec sm fav-btn";
        favBtn.setAttribute("data-role", "fav-toggle");
        var entryUrl = String((entryObj && entryObj.url) || "").trim();
        favBtn.disabled = !entryUrl;
        updateFavButtonVisual(favBtn, entryUrl);
        favBtn.addEventListener("click", function () {
          toggleFavoriteEntry(entryObj);
        });
        if (scope === "catalog") {
          activeCatalogFavBtns.push({ btn: favBtn, url: entryUrl });
        } else {
          activeSearchFavBtns.push({ btn: favBtn, url: entryUrl });
        }
        return favBtn;
      }

      function renderPersonalLibrary() {
        if (personalLibSummaryCount) {
          personalLibSummaryCount.textContent = String(localFavorites.length) + " \u2605 \u00b7 " + String(localHistory.length);
        }
        var isFavTab = activePersonalLibTab === "favorites";
        if (libTabFavs) {
          libTabFavs.classList.toggle("active", isFavTab);
          libTabFavs.setAttribute("aria-pressed", isFavTab ? "true" : "false");
        }
        if (libTabHist) {
          libTabHist.classList.toggle("active", !isFavTab);
          libTabHist.setAttribute("aria-pressed", !isFavTab ? "true" : "false");
        }
        if (clearHistoryBtn) {
          clearHistoryBtn.classList.toggle("hidden", isFavTab || !localHistory.length);
        }
        if (!personalLibList) return;
        clearNode(personalLibList);
        var list = isFavTab ? localFavorites : localHistory;
        if (!list.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = isFavTab ? t("personalLibFavsEmpty") : t("personalLibHistEmpty");
          personalLibList.appendChild(empty);
          return;
        }
        var rLabel = formatRoomLabel(getSelectedRoom());
        for (var i = 0; i < list.length; i++) {
          (function (it) {
            var row = document.createElement("div");
            row.className = "personal-lib-row";

            var main = document.createElement("div");
            main.className = "item-main";

            var titleLine = document.createElement("div");
            titleLine.className = "item-title";
            var mt = String(it.mediaType || "auto").toLowerCase();
            if (mt !== "auto") {
              var tp = document.createElement("span");
              tp.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
              tp.textContent = mt.toUpperCase();
              titleLine.appendChild(tp);
            }
            titleLine.appendChild(document.createTextNode(it.title || it.url));
            main.appendChild(titleLine);

            if (it.artist) {
              var meta = document.createElement("div");
              meta.className = "item-meta";
              meta.textContent = it.artist;
              main.appendChild(meta);
            }
            row.appendChild(main);

            var acts = document.createElement("div");
            acts.className = "item-actions";

            var pBtn = document.createElement("button");
            pBtn.type = "button";
            pBtn.className = "play-now sm";
            pBtn.textContent = t("btnPlayNow");
            pBtn.title = t("titlePlayNowInRoom", { room: rLabel });
            pBtn.disabled = !roomsEnabled || roomShutdown;
            pBtn.addEventListener("click", function () {
              sendToRoom(it, pBtn, remoteMsg, true);
            });
            acts.appendChild(pBtn);

            var qBtn = document.createElement("button");
            qBtn.type = "button";
            qBtn.className = "primary sm";
            qBtn.textContent = t("btnQueue");
            qBtn.title = t("titleQueueInRoom", { room: rLabel });
            qBtn.disabled = !roomsEnabled || roomShutdown;
            qBtn.addEventListener("click", function () {
              sendToRoom(it, qBtn, remoteMsg, false);
            });
            acts.appendChild(qBtn);

            var rmBtn = document.createElement("button");
            rmBtn.type = "button";
            rmBtn.className = "sec danger sm queue-act-btn";
            rmBtn.textContent = "\u2715";
            rmBtn.title = t("btnRemoveFavTitle");
            rmBtn.setAttribute("aria-label", t("btnRemoveFavTitle"));
            rmBtn.addEventListener("click", function () {
              removePersonalEntry(isFavTab ? "favorites" : "history", it.url);
            });
            acts.appendChild(rmBtn);

            row.appendChild(acts);
            personalLibList.appendChild(row);
          })(list[i]);
        }
      }

      localFavorites = readStoredList(FAVORITES_STORAGE_KEY, MAX_FAVORITES);
      localHistory = readStoredList(HISTORY_STORAGE_KEY, MAX_HISTORY);

      if (libTabFavs) {
        libTabFavs.addEventListener("click", function () {
          activePersonalLibTab = "favorites";
          renderPersonalLibrary();
        });
      }
      if (libTabHist) {
        libTabHist.addEventListener("click", function () {
          activePersonalLibTab = "history";
          renderPersonalLibrary();
        });
      }
      if (clearHistoryBtn) {
        clearHistoryBtn.addEventListener("click", function () {
          localHistory = [];
          writeStoredList(HISTORY_STORAGE_KEY, localHistory, MAX_HISTORY);
          renderPersonalLibrary();
        });
      }

      function readStoredSingerName() {
        try {
          var st = getStorageSafe();
          if (st && typeof st.getItem === "function") {
            return String(st.getItem(SINGER_STORAGE_KEY) || "").trim().slice(0, 40);
          }
        } catch (_e) {}
        return "";
      }

      function writeStoredSingerName(name) {
        try {
          var st = getStorageSafe();
          if (st && typeof st.setItem === "function") {
            st.setItem(SINGER_STORAGE_KEY, String(name || "").trim().slice(0, 40));
          }
        } catch (_e) {}
      }

      function getActiveSubmittedBy() {
        var singerVal = ((singerNameInput && singerNameInput.value) || "").trim();
        if (singerVal) return singerVal.slice(0, 40);
        var subByEl = document.getElementById("subBy");
        return ((subByEl && subByEl.value) || "").trim().slice(0, 40);
      }

      if (singerNameInput) {
        var initialSinger = readStoredSingerName();
        if (initialSinger) {
          singerNameInput.value = initialSinger;
        }
        singerNameInput.addEventListener("input", function () {
          writeStoredSingerName(singerNameInput.value);
        });
      }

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

      function isRoomControlBlocked() {
        return !roomsEnabled || roomShutdown;
      }

      function updateQueueActionLockState() {
        var lockedByHostMode = roomHostOnlyControl && getCleanPin().length !== 4;
        for (var i = 0; i < activeQueueActionBtns.length; i++) {
          var rec = activeQueueActionBtns[i];
          rec.btn.disabled = isRoomControlBlocked() || rec.seq < 0 || lockedByHostMode;
        }
      }

      roomPin.addEventListener("input", function () {
        var cleaned = getCleanPin();
        if (roomPin.value !== cleaned) roomPin.value = cleaned;
        updateQueueActionLockState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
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

      function parsePrefillMediaUrl(rawVal) {
        var val = String(rawVal || "").trim();
        if (!val || val.length > 2048 || !/^(?:https?|rtsps?|rtmps?):\/\/\S+$/i.test(val)) return "";
        try {
          var parsed = new URL(val);
          if (
            (parsed.protocol === "http:" ||
              parsed.protocol === "https:" ||
              parsed.protocol === "rtsp:" ||
              parsed.protocol === "rtsps:" ||
              parsed.protocol === "rtmp:" ||
              parsed.protocol === "rtmps:") &&
            parsed.hostname
          ) {
            return val;
          }
        } catch (_e) {
          return "";
        }
        return "";
      }

      function extractFirstHttpUrl(rawText) {
        var text = String(rawText || "").trim();
        if (!text) return "";
        var match = /https?:\/\/[^\s<>"'`]+/i.exec(text);
        if (!match) return "";
        var candidate = match[0].replace(/[).,;!?]+$/, "");
        return parsePrefillHttpUrl(candidate);
      }

      function extractFirstMediaUrl(rawText) {
        var text = String(rawText || "").trim();
        if (!text) return "";
        var match = /(?:https?|rtsps?|rtmps?):\/\/[^\s<>"'`]+/i.exec(text);
        if (!match) return "";
        var candidate = match[0].replace(/[).,;!?]+$/, "");
        return parsePrefillMediaUrl(candidate);
      }

      function readStoredLastRoom() {
        try {
          var st = getStorageSafe();
          if (!st || typeof st.getItem !== "function") return null;
          var raw = st.getItem(LAST_ROOM_STORAGE_KEY);
          if (raw === null || raw === undefined || raw === "") return null;
          return parseRoomNumberParam(raw);
        } catch (_e) {
          return null;
        }
      }

      function writeStoredLastRoom(roomId) {
        try {
          var st = getStorageSafe();
          if (st && typeof st.setItem === "function") {
            var clamped = Math.max(0, Math.min(MAX_ROOMS - 1, Number(roomId) || 0));
            st.setItem(LAST_ROOM_STORAGE_KEY, String(clamped));
          }
        } catch (_e) {}
      }

      function updateSharedLinkBanner() {
        if (!sharedLinkBanner) return;
        if (!pendingSharedLink || !pendingSharedLink.url) {
          sharedLinkBanner.classList.add("hidden");
          return;
        }
        var rLabel = formatRoomLabel(getSelectedRoom());
        if (sharedLinkPreview) {
          sharedLinkPreview.textContent = pendingSharedLink.title
            ? (pendingSharedLink.title + " \u2014 " + pendingSharedLink.url)
            : pendingSharedLink.url;
        }
        if (sharedPlayNowBtn && !sharedPlayNowBtn.disabled) {
          sharedPlayNowBtn.textContent = t("btnPlayNowInRoom", { room: rLabel });
          sharedPlayNowBtn.title = t("titlePlayNowInRoom", { room: rLabel });
        }
        if (sharedQueueBtn && !sharedQueueBtn.disabled) {
          sharedQueueBtn.textContent = t("btnQueueInRoom", { room: rLabel });
          sharedQueueBtn.title = t("titleQueueInRoom", { room: rLabel });
        }
        sharedLinkBanner.classList.remove("hidden");
      }

      function updateRoomLabels() {
        var rLabel = formatRoomLabel(getSelectedRoom());
        roomBoundLabel.textContent = activeRoomLabel ? (rLabel + " \u00b7 " + activeRoomLabel) : rLabel;
        roomBadge.textContent = rLabel;
        if (roomLabelTag) {
          roomLabelTag.textContent = activeRoomLabel;
          roomLabelTag.classList.toggle("hidden", !activeRoomLabel);
        }
        if (!directPlayNowBtn.disabled) {
          directPlayNowBtn.textContent = t("btnPlayNowInRoom", { room: rLabel });
        }
        directPlayNowBtn.title = t("titlePlayNowInRoom", { room: rLabel });
        if (!directSendRoomBtn.disabled) {
          directSendRoomBtn.textContent = t("btnQueue");
        }
        directSendRoomBtn.title = t("titleQueueInRoom", { room: rLabel });
        if (radioTargetRoomBadge) {
          radioTargetRoomBadge.textContent = t("radioTargetRoom", { room: rLabel });
        }
        if (listsTargetRoomBadge) {
          listsTargetRoomBadge.textContent = t("radioTargetRoom", { room: rLabel });
        }
        updateSharedLinkBanner();
        renderLiveChannels();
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
          writeStoredLastRoom(boundRoom);
          roomBoundBanner.classList.remove("hidden");
          roomBadge.classList.remove("hidden");
          setTab("remote");
        } else {
          var storedLastRoom = readStoredLastRoom();
          if (storedLastRoom !== null) {
            roomNumberInput.value = String(storedLastRoom + 1);
          } else if (!roomNumberInput.value) {
            roomNumberInput.value = "1";
          }
          var tabParam = String(params.get("tab") || "").toLowerCase();
          if (tabParam === "radio") {
            setTab("radio");
          } else if (tabParam === "catalog") {
            setTab("catalog");
          } else if (tabParam === "relay") {
            setTab("relay");
          } else {
            setTab("remote");
          }
        }

        var sharedUrlParam = params.get("shared_url") || "";
        var sharedTextParam = params.get("shared_text") || "";
        var sharedTitleParam = String(params.get("shared_title") || "").trim().slice(0, 140);
        var hasSharedParams = params.has("shared_url") || params.has("shared_text") || params.has("shared_title");
        var extractedSharedUrl = extractFirstMediaUrl(sharedUrlParam) || extractFirstMediaUrl(sharedTextParam);

        if (extractedSharedUrl) {
          liveQuery.value = extractedSharedUrl;
          updateDirectUrlBar();
          pendingSharedLink = {
            url: extractedSharedUrl,
            title: sharedTitleParam
          };
          setTab("remote");
        } else if (params.has("url")) {
          var prefillUrl = parsePrefillMediaUrl(params.get("url"));
          if (prefillUrl) {
            liveQuery.value = prefillUrl;
            updateDirectUrlBar();
            if (boundRoom === null && !params.has("tab")) {
              setTab("remote");
            }
          }
        }

        if (hasSharedParams) {
          try {
            if (typeof window !== "undefined" && window.history && typeof window.history.replaceState === "function") {
              params.delete("shared_url");
              params.delete("shared_text");
              params.delete("shared_title");
              var cleanQuery = params.toString();
              var cleanPath = (window.location.pathname || "/")
                + (cleanQuery ? ("?" + cleanQuery) : "")
                + (window.location.hash || "");
              window.history.replaceState({}, "", cleanPath);
            }
          } catch (_histErr) {}
        }

        updateRoomLabels();
      }

      if (sharedPlayNowBtn) {
        sharedPlayNowBtn.addEventListener("click", function () {
          if (!pendingSharedLink || !pendingSharedLink.url) return;
          var mt = detectDirectMediaType(pendingSharedLink.url);
          sendToRoom(
            {
              url: pendingSharedLink.url,
              title: pendingSharedLink.title || "",
              artist: "",
              mediaType: mt,
              duration: 0,
              thumbnailUrl: ""
            },
            sharedPlayNowBtn,
            remoteMsg,
            true
          );
        });
      }

      if (sharedQueueBtn) {
        sharedQueueBtn.addEventListener("click", function () {
          if (!pendingSharedLink || !pendingSharedLink.url) return;
          var mt = detectDirectMediaType(pendingSharedLink.url);
          sendToRoom(
            {
              url: pendingSharedLink.url,
              title: pendingSharedLink.title || "",
              artist: "",
              mediaType: mt,
              duration: 0,
              thumbnailUrl: ""
            },
            sharedQueueBtn,
            remoteMsg,
            false
          );
        });
      }

      if (sharedDismissBtn) {
        sharedDismissBtn.addEventListener("click", function () {
          pendingSharedLink = null;
          updateSharedLinkBanner();
        });
      }

      function renderLiveChannels() {
        if (!liveChannelsCard || !liveChannelsList) return;
        if (!liveIngestEnabled || !Array.isArray(liveChannelsData) || !liveChannelsData.length) {
          liveChannelsCard.classList.add("hidden");
          clearNode(liveChannelsList);
          return;
        }
        var rLabel = formatRoomLabel(getSelectedRoom());
        clearNode(liveChannelsList);
        for (var i = 0; i < liveChannelsData.length; i++) {
          (function (ch) {
            if (!ch || typeof ch !== "object") return;
            var isLive = Boolean(ch.isLive);
            var rawPlayback = String(ch.playbackUrl || "").trim();
            var fullPlaybackUrl = rawPlayback;
            if (rawPlayback && rawPlayback.indexOf("/") === 0 && typeof window !== "undefined" && window.location && window.location.origin) {
              fullPlaybackUrl = window.location.origin + rawPlayback;
            }
            var chip = document.createElement("div");
            chip.className = "live-channel-chip" + (isLive ? " is-live" : "");

            var top = document.createElement("div");
            top.className = "live-channel-top";

            var titleEl = document.createElement("div");
            titleEl.className = "live-channel-title";
            titleEl.textContent = String(ch.title || ch.slug || "Live DJ");
            top.appendChild(titleEl);

            var statusPill = document.createElement("span");
            statusPill.className = "pill " + (isLive ? "live-on-air" : "live-offline");
            statusPill.textContent = isLive ? t("liveStatusOnAir") : t("liveStatusOffline");
            top.appendChild(statusPill);
            chip.appendChild(top);

            var sendLiveBtn = document.createElement("button");
            sendLiveBtn.type = "button";
            sendLiveBtn.className = (isLive ? "play-now" : "sec") + " sm";
            sendLiveBtn.setAttribute("data-role", "live-send-room");
            sendLiveBtn.textContent = t("btnSendLiveToRoom", { room: rLabel });
            sendLiveBtn.disabled = isRoomControlBlocked() || !fullPlaybackUrl;
            sendLiveBtn.addEventListener("click", function () {
              if (!fullPlaybackUrl) return;
              sendToRoom(
                {
                  url: fullPlaybackUrl,
                  title: String(ch.title || ch.slug || "Live DJ"),
                  artist: "",
                  mediaType: "live",
                  duration: 0,
                  thumbnailUrl: ""
                },
                sendLiveBtn,
                remoteMsg,
                true
              );
            });
            chip.appendChild(sendLiveBtn);
            liveChannelsList.appendChild(chip);
          })(liveChannelsData[i]);
        }
        liveChannelsCard.classList.remove("hidden");
      }

      function loadLiveChannels() {
        if (!liveIngestEnabled) {
          liveChannelsData = [];
          renderLiveChannels();
          return;
        }
        fetch("/api/v1/live/channels")
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300 && res.body && res.body.enabled !== false && Array.isArray(res.body.channels)) {
              liveChannelsData = res.body.channels;
            } else {
              liveChannelsData = [];
            }
            renderLiveChannels();
          })
          .catch(function () {
            liveChannelsData = [];
            renderLiveChannels();
          });
      }

      if (refreshLiveChannelsBtn) {
        refreshLiveChannelsBtn.addEventListener("click", loadLiveChannels);
      }

      function renderRoomLivePill(data) {
        if (!roomLivePill) return;
        var connected = Boolean(data && data.worldConnected);
        var ago = (data && typeof data.lastPollAgoSeconds === "number" && isFinite(data.lastPollAgoSeconds))
          ? Math.max(0, Math.round(data.lastPollAgoSeconds))
          : null;
        if (connected) {
          roomLivePill.className = "live-pill connected";
          roomLivePill.textContent = ago !== null
            ? t("roomLiveActiveAgo", { seconds: ago })
            : t("roomLiveActive");
        } else {
          roomLivePill.className = "live-pill offline";
          roomLivePill.textContent = t("roomLiveOffline");
        }
      }

      function moveRoomItem(seqNum, direction, triggerBtn) {
        var roomId = getSelectedRoom();
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        if (triggerBtn) triggerBtn.disabled = true;
        fetch("/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum)) + "/move", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ direction: direction, pin: getCleanPin() })
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300) {
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = t("msgItemMovedNext");
              loadRoomState();
            } else {
              if (triggerBtn) triggerBtn.disabled = false;
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errItemMoveFallback", { status: res.status })
              );
            }
          })
          .catch(function () {
            if (triggerBtn) triggerBtn.disabled = false;
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errItemMoveNetwork");
          });
      }

      function removeRoomItem(seqNum, triggerBtn) {
        var roomId = getSelectedRoom();
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        if (triggerBtn) triggerBtn.disabled = true;
        var pinVal = getCleanPin();
        var url = "/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum))
          + "?pin=" + encodeURIComponent(pinVal);
        fetch(url, { method: "DELETE" })
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300) {
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = t("msgItemRemoved");
              loadRoomState();
            } else {
              if (triggerBtn) triggerBtn.disabled = false;
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errItemRemoveFallback", { status: res.status })
              );
            }
          })
          .catch(function () {
            if (triggerBtn) triggerBtn.disabled = false;
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errItemRemoveNetwork");
          });
      }

      function toggleItemVote(seqNum, triggerBtn) {
        var roomId = getSelectedRoom();
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        var roomMap = votedSeqsByRoom[roomId] || {};
        var currentlyVoted = Boolean(roomMap[seqNum]);
        var nextVote = currentlyVoted ? 0 : 1;
        if (triggerBtn) triggerBtn.disabled = true;
        fetch("/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum)) + "/vote", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ vote: nextVote })
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300) {
              if (!votedSeqsByRoom[roomId]) votedSeqsByRoom[roomId] = {};
              var isNowVoted = (res.body && typeof res.body.voted === "boolean")
                ? res.body.voted
                : (nextVote === 1);
              votedSeqsByRoom[roomId][seqNum] = isNowVoted;
              var votesCount = (res.body && typeof res.body.votes === "number") ? res.body.votes : 0;
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = t("msgVoteUpdated", { votes: votesCount });
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                loadRoomState();
              }
            } else {
              if (triggerBtn) triggerBtn.disabled = false;
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errVoteFallback", { status: res.status })
              );
            }
          })
          .catch(function () {
            if (triggerBtn) triggerBtn.disabled = false;
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errVoteNetwork");
          });
      }

      function submitHostPolicy() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        var rawLimit = parseInt((guestMaxInput && guestMaxInput.value) || "2", 10);
        var guestLimit = isNaN(rawLimit) ? 2 : Math.max(1, Math.min(16, rawLimit));
        if (guestMaxInput) guestMaxInput.value = String(guestLimit);
        if (saveHostPolicyBtn) {
          saveHostPolicyBtn.disabled = true;
          saveHostPolicyBtn.textContent = t("btnSaving");
        }
        pinActionMsg.className = "msg info";
        pinActionMsg.textContent = t("hostPolicySaving", { room: rLabel });

        fetch("/api/v1/rooms/" + roomId + "/meta", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            hostOnlyControl: Boolean(hostOnlyToggle && hostOnlyToggle.checked),
            guestMaxItems: guestLimit,
            eventSyncEnabled: Boolean(eventSyncToggle && eventSyncToggle.checked),
            upvoteQueueEnabled: Boolean(upvoteQueueToggle && upvoteQueueToggle.checked),
            pin: getCleanPin()
          })
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (saveHostPolicyBtn) {
              saveHostPolicyBtn.disabled = false;
              saveHostPolicyBtn.textContent = t("saveHostPolicyBtn");
            }
            if (res.status >= 200 && res.status < 300) {
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = t("hostPolicySaved");
              loadRoomState();
            } else {
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errHostPolicyFallback", { room: rLabel, status: res.status })
              );
            }
          })
          .catch(function () {
            if (saveHostPolicyBtn) {
              saveHostPolicyBtn.disabled = false;
              saveHostPolicyBtn.textContent = t("saveHostPolicyBtn");
            }
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errHostPolicyNetwork");
          });
      }

      function normalizeAutoDjMode(raw) {
        var m = String(raw || "").toLowerCase().trim();
        if (m === "custom" || m === "off") return m;
        return "global";
      }

      function setRoomAutoDjMessage(kind, text) {
        if (!roomAutoDjMsg) return;
        if (!text) {
          roomAutoDjMsg.className = "msg hidden";
          roomAutoDjMsg.classList.add("hidden");
          roomAutoDjMsg.textContent = "";
          return;
        }
        roomAutoDjMsg.className = "msg " + (kind || "info");
        roomAutoDjMsg.classList.remove("hidden");
        roomAutoDjMsg.textContent = text;
      }

      function syncRoomAutoDjCustomVisibility() {
        if (!roomAutoDjCustomFields) return;
        var selectedMode = roomAutoDjModeSelect ? normalizeAutoDjMode(roomAutoDjModeSelect.value) : roomAutoDjMode;
        roomAutoDjCustomFields.classList.toggle("hidden", selectedMode !== "custom");
      }

      function populateAutoDjPresets() {
        if (!roomAutoDjPresetSelect) return;
        var prevVal = String(roomAutoDjPresetSelect.value || "");
        clearNode(roomAutoDjPresetSelect);
        var opt0 = document.createElement("option");
        opt0.value = "";
        opt0.textContent = t("roomAutoDjPresetPlaceholder");
        roomAutoDjPresetSelect.appendChild(opt0);
        for (var i = 0; i < radioCuratedPresets.length; i++) {
          var st = radioCuratedPresets[i];
          var stUrl = String((st && st.url) || "").trim();
          var stName = String((st && (st.name || st.title)) || "").trim();
          if (!stUrl || !stName) continue;
          var opt = document.createElement("option");
          opt.value = stUrl;
          var extra = String((st.genre || st.tags || "")).trim();
          opt.textContent = extra ? (stName + " (" + extra + ")") : stName;
          roomAutoDjPresetSelect.appendChild(opt);
        }
        if (prevVal) {
          roomAutoDjPresetSelect.value = prevVal;
        }
      }

      function computeEffectiveAutoDjActive() {
        if (roomAutoDjMode === "off") return false;
        if (roomAutoDjMode === "custom") return Boolean(roomAutoDjUrl);
        return Boolean(roomAutoDjActive || globalAutoDjEnabled);
      }

      function renderRoomAutoDjState() {
        var mode = normalizeAutoDjMode(roomAutoDjMode);
        var isActive = computeEffectiveAutoDjActive();
        var effectiveTitle = String(
          roomAutoDjEffectiveTitle
          || (mode === "custom" ? (roomAutoDjTitle || roomAutoDjUrl) : globalAutoDjDefaultTitle)
          || "24/7 Auto-DJ"
        ).trim();

        if (roomAutoDjBadge) {
          if (isActive) {
            roomAutoDjBadge.className = "room-label-tag room-autodj-badge";
            roomAutoDjBadge.classList.remove("hidden");
            roomAutoDjBadge.classList.remove("is-off");
            roomAutoDjBadge.textContent = t("roomAutoDjBadgeActive", { title: effectiveTitle });
          } else if (mode === "off") {
            roomAutoDjBadge.className = "room-label-tag room-autodj-badge is-off";
            roomAutoDjBadge.classList.remove("hidden");
            roomAutoDjBadge.classList.add("is-off");
            roomAutoDjBadge.textContent = t("roomAutoDjBadgeOff");
          } else {
            roomAutoDjBadge.className = "room-label-tag room-autodj-badge hidden";
            roomAutoDjBadge.classList.add("hidden");
            roomAutoDjBadge.classList.remove("is-off");
            roomAutoDjBadge.textContent = "";
          }
        }

        if (roomAutoDjStatePill) {
          if (isActive) {
            roomAutoDjStatePill.className = "pill radio";
            roomAutoDjStatePill.textContent = t("roomAutoDjStateActive");
          } else if (mode === "off") {
            roomAutoDjStatePill.className = "pill branding-none";
            roomAutoDjStatePill.textContent = t("roomAutoDjStateOff");
          } else {
            roomAutoDjStatePill.className = "pill";
            roomAutoDjStatePill.textContent = t("roomAutoDjStateStandby");
          }
        }

        if (roomAutoDjWrap) {
          roomAutoDjWrap.classList.toggle("hidden", !roomsEnabled);
        }
        var blocked = isRoomControlBlocked();
        if (roomAutoDjModeSelect && (!document.activeElement || document.activeElement !== roomAutoDjModeSelect)) {
          roomAutoDjModeSelect.value = mode;
        }
        if (roomAutoDjModeSelect) {
          roomAutoDjModeSelect.disabled = blocked || roomAutoDjBusy;
        }
        if (roomAutoDjPresetSelect) {
          roomAutoDjPresetSelect.disabled = blocked || roomAutoDjBusy;
        }
        if (roomAutoDjUrlInput && (!document.activeElement || document.activeElement !== roomAutoDjUrlInput)) {
          roomAutoDjUrlInput.value = roomAutoDjUrl;
        }
        if (roomAutoDjUrlInput) {
          roomAutoDjUrlInput.disabled = blocked || roomAutoDjBusy;
        }
        if (roomAutoDjTitleInput && (!document.activeElement || document.activeElement !== roomAutoDjTitleInput)) {
          roomAutoDjTitleInput.value = roomAutoDjTitle;
        }
        if (roomAutoDjTitleInput) {
          roomAutoDjTitleInput.disabled = blocked || roomAutoDjBusy;
        }
        if (roomAutoDjSaveBtn) {
          roomAutoDjSaveBtn.disabled = blocked || roomAutoDjBusy;
          if (!roomAutoDjBusy) {
            roomAutoDjSaveBtn.textContent = t("roomAutoDjSaveBtn");
          }
        }
        if (roomAutoDjOffBtn) {
          roomAutoDjOffBtn.disabled = blocked || roomAutoDjBusy || mode === "off";
          if (!roomAutoDjBusy) {
            roomAutoDjOffBtn.textContent = t("roomAutoDjOffBtn");
          }
        }
        syncRoomAutoDjCustomVisibility();
      }

      function applyAutoDjMetaUpdate(opts) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        var feedbackEl = (opts && opts.feedbackEl) || roomAutoDjMsg;
        var triggerBtn = (opts && opts.triggerBtn) || null;
        var nextMode = normalizeAutoDjMode(opts && opts.mode);
        var nextUrl = String((opts && opts.url) || "").trim();
        var nextTitle = String((opts && opts.title) || "").trim();
        var startNow = Boolean(opts && opts.startNow !== false);

        function showFeedback(kind, txt) {
          if (feedbackEl === roomAutoDjMsg) {
            setRoomAutoDjMessage(kind, txt);
          } else if (feedbackEl) {
            feedbackEl.className = "msg " + (kind || "info");
            feedbackEl.textContent = txt;
          }
        }

        if (!roomsEnabled) {
          showFeedback("err", t("errRoomsDisabled"));
          return;
        }
        if (roomShutdown) {
          showFeedback("err", t("errRoomShutdown"));
          return;
        }
        if (nextMode === "custom") {
          var normUrl = normalizeMediaUrl(nextUrl);
          if (!normUrl) {
            showFeedback("err", t("errAutoDjUrlRequired"));
            return;
          }
          nextUrl = normUrl;
        }

        var payload = {
          autoDjMode: nextMode,
          pin: getCleanPin()
        };
        if (nextMode === "custom") {
          payload.autoDjUrl = nextUrl;
          payload.autoDjTitle = nextTitle.slice(0, 160);
          payload.autoDjStartNow = startNow;
        } else if (nextMode === "global") {
          payload.autoDjUrl = "";
          payload.autoDjTitle = "";
          payload.autoDjStartNow = startNow;
        }

        roomAutoDjBusy = true;
        renderRoomAutoDjState();
        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = t("btnSaving");
        }
        showFeedback("info", t("msgAutoDjSaving", { room: rLabel }));

        function restoreRadioAutoDjBtn() {
          if (!triggerBtn) return;
          triggerBtn.disabled = false;
          var role = triggerBtn.getAttribute ? triggerBtn.getAttribute("data-role") : "";
          if (role === "radio-set-autodj") {
            triggerBtn.textContent = t("btnSetAutoDj");
          } else if (triggerBtn === roomAutoDjSaveBtn) {
            triggerBtn.textContent = t("roomAutoDjSaveBtn");
          } else if (triggerBtn === roomAutoDjOffBtn) {
            triggerBtn.textContent = t("roomAutoDjOffBtn");
          }
        }

        fetch("/api/v1/rooms/" + roomId + "/meta", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomAutoDjBusy = false;
            if (res.status >= 200 && res.status < 300) {
              var body = res.body || {};
              roomAutoDjMode = normalizeAutoDjMode(body.autoDjMode || nextMode);
              roomAutoDjUrl = String(body.autoDjUrl !== undefined ? body.autoDjUrl : (nextMode === "custom" ? nextUrl : "")).trim();
              roomAutoDjTitle = String(body.autoDjTitle !== undefined ? body.autoDjTitle : (nextMode === "custom" ? nextTitle : "")).trim();
              roomAutoDjActive = typeof body.autoDjActive === "boolean"
                ? body.autoDjActive
                : (roomAutoDjMode === "custom" ? Boolean(roomAutoDjUrl) : (roomAutoDjMode === "global" && globalAutoDjEnabled));
              roomAutoDjEffectiveTitle = String(
                body.autoDjEffectiveTitle
                || (roomAutoDjMode === "custom" ? (roomAutoDjTitle || roomAutoDjUrl) : globalAutoDjDefaultTitle)
                || "24/7 Auto-DJ"
              ).trim();

              if (roomAutoDjMode === "off") {
                showFeedback("ok", t("msgAutoDjTurnedOff", { room: rLabel }));
              } else if (roomAutoDjMode === "custom") {
                showFeedback("ok", t("msgAutoDjSaved", { room: rLabel, title: roomAutoDjEffectiveTitle }));
              } else {
                showFeedback("ok", t("msgAutoDjGlobalSaved", { room: rLabel }));
              }

              if (triggerBtn && triggerBtn.getAttribute && triggerBtn.getAttribute("data-role") === "radio-set-autodj") {
                triggerBtn.textContent = t("btnAutoDjOk");
                setTimeout(restoreRadioAutoDjBtn, 1800);
              } else {
                restoreRadioAutoDjBtn();
              }

              if (body.state) {
                renderRoomQueue(body.state);
              } else {
                renderRoomAutoDjState();
                loadRoomState();
              }
            } else {
              restoreRadioAutoDjBtn();
              renderRoomAutoDjState();
              showFeedback(
                "err",
                extractErrorMsg(res.body, t("errAutoDjSaveFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomAutoDjBusy = false;
            restoreRadioAutoDjBtn();
            renderRoomAutoDjState();
            showFeedback("err", t("errAutoDjNetwork"));
          });
      }

      if (roomAutoDjModeSelect) {
        roomAutoDjModeSelect.addEventListener("change", function () {
          setRoomAutoDjMessage("", "");
          syncRoomAutoDjCustomVisibility();
        });
      }
      if (roomAutoDjPresetSelect) {
        roomAutoDjPresetSelect.addEventListener("change", function () {
          var chosenUrl = String(roomAutoDjPresetSelect.value || "").trim();
          if (!chosenUrl) return;
          var matched = null;
          for (var i = 0; i < radioCuratedPresets.length; i++) {
            if (String((radioCuratedPresets[i] && radioCuratedPresets[i].url) || "").trim() === chosenUrl) {
              matched = radioCuratedPresets[i];
              break;
            }
          }
          if (roomAutoDjModeSelect) {
            roomAutoDjModeSelect.value = "custom";
          }
          if (roomAutoDjUrlInput) {
            roomAutoDjUrlInput.value = chosenUrl;
          }
          if (roomAutoDjTitleInput && matched) {
            roomAutoDjTitleInput.value = String(matched.name || matched.title || "").trim();
          }
          setRoomAutoDjMessage("", "");
          syncRoomAutoDjCustomVisibility();
        });
      }
      if (roomAutoDjSaveBtn) {
        roomAutoDjSaveBtn.addEventListener("click", function () {
          var chosenMode = roomAutoDjModeSelect ? normalizeAutoDjMode(roomAutoDjModeSelect.value) : "global";
          applyAutoDjMetaUpdate({
            mode: chosenMode,
            url: roomAutoDjUrlInput ? roomAutoDjUrlInput.value : "",
            title: roomAutoDjTitleInput ? roomAutoDjTitleInput.value : "",
            startNow: true,
            feedbackEl: roomAutoDjMsg,
            triggerBtn: roomAutoDjSaveBtn
          });
        });
      }
      if (roomAutoDjOffBtn) {
        roomAutoDjOffBtn.addEventListener("click", function () {
          applyAutoDjMetaUpdate({
            mode: "off",
            url: "",
            title: "",
            startNow: false,
            feedbackEl: roomAutoDjMsg,
            triggerBtn: roomAutoDjOffBtn
          });
        });
      }

      // ---- Tab 2: Dedicated 24/7 Web Radio Browser ----
      function renderRadioInWorldBadge() {
        if (!radioInWorldBadge) return;
        if (globalPublishRadioCatalog) {
          radioInWorldBadge.className = "pill radio";
          radioInWorldBadge.textContent = t("radioInWorldPublished", { count: globalRadioCatalogCount });
        } else {
          radioInWorldBadge.className = "pill branding-none";
          radioInWorldBadge.textContent = t("radioInWorldOff");
        }
      }

      function renderRadioSummaryMsg() {
        if (!radioMsg) return;
        if (radioLastSummaryKind === "loaded") {
          var cnt = radioStationsData.length;
          var base = cnt === 1 ? t("msgRadioFoundOne") : t("msgRadioFoundMany", { count: cnt });
          if (!radioLastLiveAvailable) {
            radioMsg.className = "msg info";
            radioMsg.textContent = base + " " + t("msgRadioCuratedFallback");
          } else {
            radioMsg.className = "msg";
            radioMsg.textContent = cnt > 0 ? base : "";
          }
        }
      }

      function buildRadioStationCard(st, rLabel) {
        var stUrl = String((st && st.url) || "").trim();
        var stName = String((st && (st.name || st.title)) || stUrl || t("defaultUnknownTitle")).trim();
        var stCountry = String((st && st.country) || "").trim();
        var stGenre = String((st && (st.genre || st.tags)) || "").trim();
        var stBitrate = Number((st && st.bitrate) || 0) || 0;
        var stCodec = String((st && st.codec) || "").trim();
        var stFavicon = String((st && (st.favicon || st.thumbnailUrl)) || "").trim();
        var stSubtitle = String((st && st.subtitle) || "").trim();
        if (!stSubtitle) {
          var subParts = [];
          if (stGenre) subParts.push(stGenre);
          if (stCountry) subParts.push(stCountry);
          if (stBitrate > 0) subParts.push(String(stBitrate) + " kbps");
          if (stCodec) subParts.push(stCodec.toUpperCase());
          stSubtitle = subParts.join(" \u00b7 ");
        }

        var card = document.createElement("article");
        card.className = "result-card";

        var thumbBox = document.createElement("div");
        thumbBox.className = "result-thumb thumb-radio";
        if (isSafeImageUrl(stFavicon)) {
          var img = document.createElement("img");
          img.src = stFavicon;
          img.alt = "";
          img.loading = "lazy";
          img.referrerPolicy = "no-referrer";
          img.addEventListener("error", function () {
            clearNode(thumbBox);
            thumbBox.textContent = "RADIO";
          });
          thumbBox.appendChild(img);
        } else {
          thumbBox.textContent = "RADIO";
        }
        card.appendChild(thumbBox);

        var body = document.createElement("div");
        body.className = "result-body";

        var titleEl = document.createElement("div");
        titleEl.className = "result-title";
        titleEl.textContent = stName;
        body.appendChild(titleEl);

        if (stSubtitle) {
          var subEl = document.createElement("div");
          subEl.className = "result-sub";
          subEl.textContent = stSubtitle;
          body.appendChild(subEl);
        }

        var badges = document.createElement("div");
        badges.className = "result-badges";

        var radPill = document.createElement("span");
        radPill.className = "pill radio";
        radPill.textContent = "RADIO";
        badges.appendChild(radPill);

        var audPill = document.createElement("span");
        audPill.className = "pill audio";
        audPill.textContent = "AUDIO";
        badges.appendChild(audPill);

        if (stBitrate > 0 || stCodec) {
          var brPill = document.createElement("span");
          brPill.className = "pill duration";
          brPill.textContent = stBitrate > 0 ? (String(stBitrate) + " kbps") : stCodec.toUpperCase();
          badges.appendChild(brPill);
        }
        if (stCountry) {
          var cPill = document.createElement("span");
          cPill.className = "pill";
          cPill.textContent = stCountry;
          badges.appendChild(cPill);
        }

        var stTestPill = buildSourceTestPillElement(st);
        if (stTestPill) {
          badges.appendChild(stTestPill);
        }

        body.appendChild(badges);
        card.appendChild(body);

        var actions = document.createElement("div");
        actions.className = "result-actions";

        var radioEntry = {
          url: stUrl,
          title: stName,
          artist: stSubtitle,
          mediaType: "audio",
          duration: 0,
          thumbnailUrl: stFavicon,
          sourceId: "",
          jellyfinItemId: ""
        };

        var playBtn = document.createElement("button");
        playBtn.type = "button";
        playBtn.className = "play-now sm";
        playBtn.setAttribute("data-role", "radio-play-now");
        playBtn.textContent = "\u25b6 " + t("btnPlayNow");
        playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
        playBtn.disabled = !stUrl || isRoomControlBlocked();
        playBtn.addEventListener("click", function () {
          sendToRoom(radioEntry, playBtn, radioMsg, true);
        });
        actions.appendChild(playBtn);

        var queueBtn = document.createElement("button");
        queueBtn.type = "button";
        queueBtn.className = "primary sm";
        queueBtn.setAttribute("data-role", "radio-queue");
        queueBtn.textContent = t("btnQueue");
        queueBtn.title = t("titleQueueInRoom", { room: rLabel });
        queueBtn.disabled = !stUrl || isRoomControlBlocked();
        queueBtn.addEventListener("click", function () {
          sendToRoom(radioEntry, queueBtn, radioMsg, false);
        });
        actions.appendChild(queueBtn);

        var autoDjBtn = document.createElement("button");
        autoDjBtn.type = "button";
        autoDjBtn.className = "sec sm radio-autodj-btn";
        autoDjBtn.setAttribute("data-role", "radio-set-autodj");
        autoDjBtn.textContent = t("btnSetAutoDj");
        autoDjBtn.title = t("titleSetAutoDjInRoom", { room: rLabel });
        autoDjBtn.disabled = !stUrl || isRoomControlBlocked();
        autoDjBtn.addEventListener("click", function () {
          applyAutoDjMetaUpdate({
            mode: "custom",
            url: stUrl,
            title: stName,
            startNow: true,
            feedbackEl: radioMsg,
            triggerBtn: autoDjBtn
          });
        });
        actions.appendChild(autoDjBtn);

        card.appendChild(actions);
        return card;
      }

      function renderRadioStations() {
        if (!radioResults) return;
        clearNode(radioResults);
        if (!radioStationsData.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = t("radioEmpty");
          radioResults.appendChild(empty);
          if (radioPager) radioPager.classList.add("hidden");
          return;
        }
        var rLabel = formatRoomLabel(getSelectedRoom());
        for (var i = 0; i < radioStationsData.length; i++) {
          radioResults.appendChild(buildRadioStationCard(radioStationsData[i], rLabel));
        }
        if (radioPager) {
          if (radioLastPageTotal <= 1) {
            radioPager.classList.add("hidden");
          } else {
            radioPager.classList.remove("hidden");
            if (radioPageInfo) {
              radioPageInfo.textContent = t("listsPageOf", { page: radioLastPageIndex, total: radioLastPageTotal });
            }
            if (radioPrevBtn) radioPrevBtn.disabled = radioLastPageIndex <= 1;
            if (radioNextBtn) radioNextBtn.disabled = radioLastPageIndex >= radioLastPageTotal;
          }
        }
      }

      function renderRadioLoadingSkeleton() {
        if (!radioResults) return;
        clearNode(radioResults);
        for (var k = 0; k < 3; k++) {
          var sk = document.createElement("div");
          sk.className = "skeleton-card";
          sk.setAttribute("aria-hidden", "true");
          var skThumb = document.createElement("div");
          skThumb.className = "skel-box skel-thumb";
          var skLines = document.createElement("div");
          skLines.className = "skel-lines";
          var skL1 = document.createElement("div");
          skL1.className = "skel-box skel-line";
          var skL2 = document.createElement("div");
          skL2.className = "skel-box skel-line short";
          skLines.appendChild(skL1);
          skLines.appendChild(skL2);
          sk.appendChild(skThumb);
          sk.appendChild(skLines);
          radioResults.appendChild(sk);
        }
      }

      function loadRadioStations(genre, query, presetsOnly) {
        var g = String(genre || "top").trim().toLowerCase() || "top";
        var q = String(query || "").trim();
        var reqStatus = presetsOnly ? "all" : (activeRadioStatus || "all");
        var reqPage = presetsOnly ? 0 : Math.max(0, radioCurrentPage);
        var endpoint = "/api/v1/radio/stations?genre=" + encodeURIComponent(g)
          + "&q=" + encodeURIComponent(q)
          + "&status=" + encodeURIComponent(reqStatus)
          + "&page=" + String(reqPage)
          + "&limit=24";

        var seq = presetsOnly ? 0 : ++radioSearchSeq;
        if (!presetsOnly) {
          radioLastSummaryKind = "none";
          if (radioSearchBtn) radioSearchBtn.disabled = true;
          if (radioMsg) {
            radioMsg.className = "msg info";
            radioMsg.textContent = t("msgLoadingRadioStations");
          }
          renderRadioLoadingSkeleton();
        }

        fetch(endpoint)
          .then(readJsonSafe)
          .then(function (res) {
            if (!presetsOnly && seq !== radioSearchSeq) return;
            if (!presetsOnly && radioSearchBtn) radioSearchBtn.disabled = false;
            if (res.status >= 200 && res.status < 300 && res.body && typeof res.body === "object") {
              if (Array.isArray(res.body.curated) && res.body.curated.length && ((g === "top" && !q) || !radioCuratedPresets.length)) {
                radioCuratedPresets = res.body.curated;
                populateAutoDjPresets();
              }
              if (typeof res.body.publishInWorldCatalog === "boolean") {
                globalPublishRadioCatalog = res.body.publishInWorldCatalog;
                if (!globalRadioCatalogCount && Array.isArray(res.body.curated)) {
                  globalRadioCatalogCount = res.body.curated.length;
                }
                renderRadioInWorldBadge();
      renderListsSummaryBadge();
              }
              if (res.body.validationSummary && typeof res.body.validationSummary === "object") {
                radioValidationSummary = res.body.validationSummary;
                renderValidationSummaryBadge(radioValidationBadge, radioValidationSummary);
              }
              if (!presetsOnly) {
                radioTabLoaded = true;
                radioStationsData = Array.isArray(res.body.stations)
                  ? res.body.stations
                  : (Array.isArray(res.body.curated) ? res.body.curated : []);
                var rTotPages = typeof res.body.totalPages === "number" ? Math.max(0, res.body.totalPages) : 0;
                var rCurPage = typeof res.body.page === "number" ? Math.max(0, res.body.page) : 0;
                radioCurrentPage = rCurPage;
                radioLastPageIndex = rTotPages > 0 ? (rCurPage + 1) : 1;
                radioLastPageTotal = Math.max(1, rTotPages);
                radioLastLiveAvailable = res.body.liveAvailable !== false;
                radioLastSummaryKind = "loaded";
                renderRadioSummaryMsg();
                renderRadioStations();
              }
            } else if (!presetsOnly) {
              radioLastSummaryKind = "none";
              if (radioMsg) {
                radioMsg.className = "msg err";
                radioMsg.textContent = extractErrorMsg(res.body, t("errRadioLoadFallback", { status: res.status }));
              }
              if (radioResults) clearNode(radioResults);
            }
          })
          .catch(function () {
            if (!presetsOnly && seq !== radioSearchSeq) return;
            if (!presetsOnly && radioSearchBtn) radioSearchBtn.disabled = false;
            if (!presetsOnly) {
              radioLastSummaryKind = "none";
              if (radioMsg) {
                radioMsg.className = "msg err";
                radioMsg.textContent = t("errRadioNetwork");
              }
            }
          });
      }

      if (radioGenreChips) {
        radioGenreChips.addEventListener("click", function (ev) {
          var btn = ev.target;
          if (!btn || !btn.getAttribute) return;
          var g = btn.getAttribute("data-radio-genre");
          if (!g) return;
          activeRadioGenre = g;
          var chips = radioGenreChips.querySelectorAll("button[data-radio-genre]");
          for (var i = 0; i < chips.length; i++) {
            var isAct = chips[i].getAttribute("data-radio-genre") === activeRadioGenre;
            chips[i].classList.toggle("active", isAct);
            chips[i].setAttribute("aria-pressed", isAct ? "true" : "false");
          }
          if (radioSearchDebounceTimer) {
            clearTimeout(radioSearchDebounceTimer);
            radioSearchDebounceTimer = null;
          }
          radioCurrentPage = 0;
          loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
        });
      }
      bindStatusChipGroup(radioValidationChips, "data-radio-status", function (stVal) {
        activeRadioStatus = stVal;
        radioCurrentPage = 0;
        loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
      });
      if (radioPrevBtn) {
        radioPrevBtn.addEventListener("click", function () {
          if (radioCurrentPage > 0) {
            radioCurrentPage -= 1;
            loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
          }
        });
      }
      if (radioNextBtn) {
        radioNextBtn.addEventListener("click", function () {
          if (radioCurrentPage + 1 < radioLastPageTotal) {
            radioCurrentPage += 1;
            loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
          }
        });
      }
      if (radioSearchForm) {
        radioSearchForm.addEventListener("submit", function (ev) {
          ev.preventDefault();
          if (radioSearchDebounceTimer) {
            clearTimeout(radioSearchDebounceTimer);
            radioSearchDebounceTimer = null;
          }
          radioCurrentPage = 0;
          loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
        });
      }
      if (radioSearchInput) {
        radioSearchInput.addEventListener("input", function () {
          if (radioSearchDebounceTimer) clearTimeout(radioSearchDebounceTimer);
          var qVal = (radioSearchInput.value || "").trim();
          radioSearchDebounceTimer = setTimeout(function () {
            radioCurrentPage = 0;
            loadRadioStations(activeRadioGenre, qVal, false);
          }, 400);
        });
      }

      function normalizeBrandingMode(raw) {
        var m = String(raw || "").toLowerCase().trim();
        if (m === "custom" || m === "none") return m;
        return "global";
      }

      function normalizeBrandingLayout(raw) {
        return String(raw || "").toLowerCase().trim() === "atlas2048" ? "atlas2048" : "single";
      }

      function normalizeVenueMode(raw) {
        var m = String(raw || "").toLowerCase().trim();
        for (var i = 0; i < STUDIO_VENUE_MODES.length; i++) {
          if (STUDIO_VENUE_MODES[i] === m) return m;
        }
        return "default";
      }

      function normalizeHexColor(raw) {
        var s = String(raw || "").trim();
        if (/^#[0-9a-fA-F]{6}$/.test(s)) return s.toUpperCase();
        return "";
      }

      function translateVenueMode(mode) {
        var m = normalizeVenueMode(mode);
        if (m === "club") return t("venueModeClub");
        if (m === "bar") return t("venueModeBar");
        if (m === "cinema") return t("venueModeCinema");
        if (m === "karaoke") return t("venueModeKaraoke");
        if (m === "panel") return t("venueModePanel");
        if (m === "expo") return t("venueModeExpo");
        return t("venueModeDefault");
      }

      function getStudioSlotHint(slot) {
        if (slot === "logo") return t("studioSlotLogoHint");
        if (slot === "banner") return t("studioSlotBannerHint");
        return t("studioSlotPosterHint");
      }

      function getStudioSlotEls(slot) {
        if (slot === "logo") {
          return {
            tile: studioTileLogo,
            img: studioPreviewLogo,
            empty: studioEmptyLogo,
            file: studioFileLogo,
            clearBtn: studioClearLogoBtn
          };
        }
        if (slot === "banner") {
          return {
            tile: studioTileBanner,
            img: studioPreviewBanner,
            empty: studioEmptyBanner,
            file: studioFileBanner,
            clearBtn: studioClearBannerBtn
          };
        }
        return {
          tile: studioTilePoster,
          img: studioPreviewPoster,
          empty: studioEmptyPoster,
          file: studioFilePoster,
          clearBtn: studioClearPosterBtn
        };
      }

      function hasStudioImageChanges() {
        for (var i = 0; i < STUDIO_SLOTS.length; i++) {
          var s = STUDIO_SLOTS[i];
          if (studioPendingSlots[s] || studioClearedSlots[s]) return true;
        }
        return false;
      }

      function resetStudioSlotDrafts() {
        studioPendingSlots = { logo: "", poster: "", banner: "" };
        studioPendingDataUrls = { logo: "", poster: "", banner: "" };
        studioClearedSlots = { logo: false, poster: false, banner: false };
        studioSlotBroken = { logo: false, poster: false, banner: false };
        for (var i = 0; i < STUDIO_SLOTS.length; i++) {
          var els = getStudioSlotEls(STUDIO_SLOTS[i]);
          if (els.file) {
            try { els.file.value = ""; } catch (_e) {}
          }
        }
      }

      function extractBase64FromDataUrl(dataUrl) {
        var result = String(dataUrl || "");
        var commaIdx = result.indexOf(",");
        return commaIdx >= 0 ? result.slice(commaIdx + 1).trim() : result.trim();
      }

      function estimateBase64Bytes(b64) {
        var len = String(b64 || "").length;
        return Math.floor(len * 0.75);
      }

      function isSupportedBrandingImageFile(file) {
        if (!file) return false;
        var mime = String(file.type || "").toLowerCase();
        var name = String(file.name || "").toLowerCase();
        return mime === "image/png"
          || mime === "image/jpeg"
          || /\.png$/i.test(name)
          || /\.jpe?g$/i.test(name);
      }

      function setRoomBrandingMessage(kind, text) {
        if (!roomBrandingMsg) return;
        if (!text) {
          roomBrandingMsg.className = "msg hidden";
          roomBrandingMsg.textContent = "";
          return;
        }
        roomBrandingMsg.className = "msg " + (kind || "info");
        roomBrandingMsg.textContent = text;
      }

      function clearRoomBrandingFileInput() {
        if (!roomBrandingFileInput) return;
        try {
          roomBrandingFileInput.value = "";
        } catch (_e) {}
      }

      function validateRoomBrandingFile(file) {
        if (!file) return t("errRoomBrandingNoFile");
        if (!isSupportedBrandingImageFile(file)) return t("errRoomBrandingType");
        if (typeof file.size === "number" && file.size > MAX_STUDIO_CLIENT_FILE_BYTES) {
          return t("errRoomBrandingSize");
        }
        return "";
      }

      function readAndPrepareStudioImage(file, slot, onReady, onError) {
        if (!file) {
          onError(t("errRoomBrandingNoFile"));
          return;
        }
        if (!isSupportedBrandingImageFile(file)) {
          onError(t("errRoomBrandingType"));
          return;
        }
        if (typeof file.size === "number" && file.size > MAX_STUDIO_CLIENT_FILE_BYTES) {
          onError(t("errRoomBrandingSize"));
          return;
        }
        if (typeof FileReader !== "function") {
          onError(t("errRoomBrandingRead"));
          return;
        }
        var mime = String(file.type || "").toLowerCase();
        var name = String(file.name || "").toLowerCase();
        var isPng = mime === "image/png" || /\.png$/i.test(name);
        var limits = STUDIO_SLOT_LIMITS[slot] || STUDIO_SLOT_LIMITS.poster;

        var reader = new FileReader();
        reader.onload = function () {
          var dataUrl = String(reader.result || "");
          var rawB64 = extractBase64FromDataUrl(dataUrl);
          if (!rawB64) {
            onError(t("errRoomBrandingRead"));
            return;
          }
          var estBytes = estimateBase64Bytes(rawB64);
          var rawFileOver = typeof file.size === "number" && file.size > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES;
          if (estBytes <= STUDIO_AUTO_RESIZE_THRESHOLD_BYTES && !rawFileOver) {
            onReady({ base64: rawB64, dataUrl: dataUrl, resized: false });
            return;
          }
          if (typeof Image !== "function" || typeof document === "undefined" || typeof document.createElement !== "function") {
            if (estBytes <= MAX_ROOM_BRANDING_BYTES) {
              onReady({ base64: rawB64, dataUrl: dataUrl, resized: false });
            } else {
              onError(t("errRoomBrandingSize"));
            }
            return;
          }

          setRoomBrandingMessage("info", t("studioResizingImage"));
          var img = new Image();
          img.onload = function () {
            try {
              var natW = Number(img.naturalWidth || img.width || 0);
              var natH = Number(img.naturalHeight || img.height || 0);
              if (natW <= 0 || natH <= 0) {
                onError(t("errRoomBrandingRead"));
                return;
              }
              var scale = Math.min(1, limits.maxW / natW, limits.maxH / natH);
              var targetW = Math.max(1, Math.round(natW * scale));
              var targetH = Math.max(1, Math.round(natH * scale));
              var canvas = document.createElement("canvas");
              if (!canvas || typeof canvas.getContext !== "function") {
                if (estBytes <= MAX_ROOM_BRANDING_BYTES) {
                  onReady({ base64: rawB64, dataUrl: dataUrl, resized: false });
                } else {
                  onError(t("errRoomBrandingSize"));
                }
                return;
              }
              canvas.width = targetW;
              canvas.height = targetH;
              var ctx = canvas.getContext("2d");
              if (!ctx) {
                onError(t("errRoomBrandingRead"));
                return;
              }
              var outUrl = "";
              var outB64 = "";
              if (slot === "logo" && isPng) {
                ctx.clearRect(0, 0, targetW, targetH);
                ctx.drawImage(img, 0, 0, targetW, targetH);
                outUrl = canvas.toDataURL("image/png");
                outB64 = extractBase64FromDataUrl(outUrl);
                if (estimateBase64Bytes(outB64) > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES) {
                  var smallW = Math.max(1, Math.round(targetW * 0.65));
                  var smallH = Math.max(1, Math.round(targetH * 0.65));
                  canvas.width = smallW;
                  canvas.height = smallH;
                  ctx.clearRect(0, 0, smallW, smallH);
                  ctx.drawImage(img, 0, 0, smallW, smallH);
                  outUrl = canvas.toDataURL("image/png");
                  outB64 = extractBase64FromDataUrl(outUrl);
                }
              }
              if (!outB64 || estimateBase64Bytes(outB64) > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES) {
                canvas.width = targetW;
                canvas.height = targetH;
                ctx.fillStyle = "#060911";
                ctx.fillRect(0, 0, targetW, targetH);
                ctx.drawImage(img, 0, 0, targetW, targetH);
                outUrl = canvas.toDataURL("image/jpeg", 0.86);
                outB64 = extractBase64FromDataUrl(outUrl);
                if (estimateBase64Bytes(outB64) > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES) {
                  outUrl = canvas.toDataURL("image/jpeg", 0.72);
                  outB64 = extractBase64FromDataUrl(outUrl);
                }
                if (estimateBase64Bytes(outB64) > MAX_ROOM_BRANDING_BYTES) {
                  var w2 = Math.max(1, Math.round(targetW * 0.6));
                  var h2 = Math.max(1, Math.round(targetH * 0.6));
                  canvas.width = w2;
                  canvas.height = h2;
                  ctx.fillStyle = "#060911";
                  ctx.fillRect(0, 0, w2, h2);
                  ctx.drawImage(img, 0, 0, w2, h2);
                  outUrl = canvas.toDataURL("image/jpeg", 0.70);
                  outB64 = extractBase64FromDataUrl(outUrl);
                }
              }
              if (!outB64 || estimateBase64Bytes(outB64) > MAX_ROOM_BRANDING_BYTES) {
                onError(t("errRoomBrandingSize"));
                return;
              }
              onReady({ base64: outB64, dataUrl: outUrl, resized: true });
            } catch (_canvasErr) {
              onError(t("errRoomBrandingRead"));
            }
          };
          img.onerror = function () {
            onError(t("errRoomBrandingRead"));
          };
          img.src = dataUrl;
        };
        reader.onerror = function () {
          onError(t("errRoomBrandingRead"));
        };
        reader.readAsDataURL(file);
      }

      function renderStudioLiveThemeBar() {
        if (!studioLiveThemeBar) return;
        var curVenue = normalizeVenueMode(studioVenueMode);
        var curColorA = normalizeHexColor(studioBrandColorA);
        var curColorB = normalizeHexColor(studioBrandColorB);
        var curTitle = (studioEventTitleInput && document.activeElement === studioEventTitleInput)
          ? String(studioEventTitleInput.value || "").trim().slice(0, 80)
          : studioEventTitle;
        var curTicker = (studioEventTickerInput && document.activeElement === studioEventTickerInput)
          ? String(studioEventTickerInput.value || "").trim().slice(0, 160)
          : studioEventTicker;
        var showBar = curVenue !== "default" || Boolean(curColorA || curColorB || curTitle || curTicker);
        studioLiveThemeBar.classList.toggle("hidden", !showBar);
        if (!showBar) return;
        if (studioLiveThemeBar.style) {
          studioLiveThemeBar.style.borderLeftColor = curColorA || "#38BDF8";
          if (curColorA && curColorB) {
            studioLiveThemeBar.style.backgroundImage = "linear-gradient(90deg, " + curColorA + "22, " + curColorB + "1A)";
          } else {
            studioLiveThemeBar.style.backgroundImage = "";
          }
        }
        if (studioLiveTitleText) {
          studioLiveTitleText.textContent = curTitle || translateVenueMode(curVenue);
        }
        if (studioLiveVenuePill) {
          studioLiveVenuePill.textContent = translateVenueMode(curVenue);
        }
        if (studioLiveTickerText) {
          studioLiveTickerText.textContent = curTicker;
          studioLiveTickerText.classList.toggle("hidden", !curTicker);
        }
      }

      function renderRoomBrandingState() {
        var enabled = roomsEnabled && !roomShutdown && roomBrandingEnabled;
        if (roomBrandingWrap) {
          roomBrandingWrap.classList.toggle("hidden", !roomBrandingEnabled);
        }
        var mode = normalizeBrandingMode(roomBrandingMode);
        var layout = normalizeBrandingLayout(roomBrandingLayout);
        var curVenue = normalizeVenueMode(studioVenueMode);
        var curColorA = normalizeHexColor(studioBrandColorA);
        var curColorB = normalizeHexColor(studioBrandColorB);
        var pendingImgChanges = hasStudioImageChanges();
        var hasThemeExtras = curVenue !== "default" || Boolean(curColorA || curColorB || studioEventTitle || studioEventTicker);

        if (studioLayoutBadge) {
          if (mode === "custom" && layout === "atlas2048") {
            studioLayoutBadge.classList.remove("hidden");
            studioLayoutBadge.textContent = t("studioLayoutAtlas");
          } else if (hasThemeExtras) {
            studioLayoutBadge.classList.remove("hidden");
            studioLayoutBadge.textContent = t("studioLayoutTheme");
          } else {
            studioLayoutBadge.classList.add("hidden");
            studioLayoutBadge.textContent = "";
          }
        }

        if (roomBrandingBadge) {
          if (mode === "custom") {
            roomBrandingBadge.className = "pill branding-custom";
            roomBrandingBadge.textContent = t("roomBrandingBadgeCustom");
          } else if (mode === "none") {
            roomBrandingBadge.className = "pill branding-none";
            roomBrandingBadge.textContent = t("roomBrandingBadgeNone");
          } else {
            roomBrandingBadge.className = "pill";
            roomBrandingBadge.textContent = t("roomBrandingBadgeGlobal");
          }
        }
        if (roomBrandingModeSelect) {
          roomBrandingModeSelect.value = mode;
          roomBrandingModeSelect.disabled = !enabled || roomBrandingBusy;
        }
        if (roomBrandingFileInput) {
          roomBrandingFileInput.disabled = !enabled || roomBrandingBusy;
        }
        if (roomBrandingUploadBtn) {
          roomBrandingUploadBtn.disabled = !enabled || roomBrandingBusy;
          if (!roomBrandingBusy) {
            roomBrandingUploadBtn.textContent = t("roomBrandingUploadBtn");
          }
        }
        var hasAnyRoomCustomization = mode !== "global"
          || roomHasCustomBranding
          || hasThemeExtras
          || pendingImgChanges;
        if (roomBrandingResetBtn) {
          roomBrandingResetBtn.disabled = !enabled || roomBrandingBusy || !hasAnyRoomCustomization;
          if (!roomBrandingBusy) {
            roomBrandingResetBtn.textContent = t("roomBrandingResetBtn");
          }
        }
        if (roomBrandingPinNote) {
          var showPinHint = roomBrandingRequirePin || roomPinProtected;
          roomBrandingPinNote.classList.toggle("hidden", !showPinHint);
          if (showPinHint) {
            roomBrandingPinNote.textContent = (roomBrandingRequirePin && !roomPinProtected)
              ? t("roomBrandingPinRequiredAdmin")
              : t("roomBrandingPinNotice");
          } else {
            roomBrandingPinNote.textContent = "";
          }
        }

        var roomId = getSelectedRoom();
        var previewUrl = "";
        if (mode === "custom" && roomBrandingVersion) {
          previewUrl = "/api/v1/rooms/" + roomId + "/branding/idle.jpg?v=" + encodeURIComponent(roomBrandingVersion);
        } else if (mode === "global" && globalIdleBrandingAvailable) {
          previewUrl = "/api/v1/branding/idle.jpg";
        }

        if (roomBrandingPreviewImg && roomBrandingPreviewEmpty) {
          if (previewUrl) {
            setPreviewImgSrc(roomBrandingPreviewImg, previewUrl);
            roomBrandingPreviewImg.classList.remove("hidden");
            roomBrandingPreviewEmpty.classList.add("hidden");
            if (roomBrandingPreviewBox) roomBrandingPreviewBox.classList.add("has-img");
          } else {
            setPreviewImgSrc(roomBrandingPreviewImg, "");
            roomBrandingPreviewImg.classList.add("hidden");
            roomBrandingPreviewEmpty.classList.remove("hidden");
            roomBrandingPreviewEmpty.textContent = mode === "none"
              ? t("roomBrandingPreviewHidden")
              : t("roomBrandingPreviewNone");
            if (roomBrandingPreviewBox) roomBrandingPreviewBox.classList.remove("has-img");
          }
        }

        for (var si = 0; si < STUDIO_SLOTS.length; si++) {
          var slot = STUDIO_SLOTS[si];
          var els = getStudioSlotEls(slot);
          var pendingUrl = studioPendingDataUrls[slot];
          var cleared = Boolean(studioClearedSlots[slot]);
          var serverSlotUrl = (!cleared && mode === "custom" && roomBrandingVersion && layout === "atlas2048" && !studioSlotBroken[slot])
            ? ("/api/v1/rooms/" + roomId + "/branding/slot/" + slot + "?v=" + encodeURIComponent(roomBrandingVersion))
            : "";
          var activeSlotSrc = pendingUrl || serverSlotUrl;

          if (els.file) els.file.disabled = !enabled || roomBrandingBusy;
          if (els.tile) {
            els.tile.classList.toggle("has-img", Boolean(activeSlotSrc));
            els.tile.classList.toggle("is-pending", Boolean(pendingUrl || cleared));
          }
          if (els.clearBtn) {
            els.clearBtn.classList.toggle("hidden", !activeSlotSrc);
            els.clearBtn.disabled = !enabled || roomBrandingBusy;
          }
          if (els.img && els.empty) {
            if (activeSlotSrc) {
              setPreviewImgSrc(els.img, activeSlotSrc);
              els.img.classList.remove("hidden");
              els.empty.classList.add("hidden");
            } else {
              setPreviewImgSrc(els.img, "");
              els.img.classList.add("hidden");
              els.empty.classList.remove("hidden");
              els.empty.textContent = cleared ? t("studioSlotCleared") : getStudioSlotHint(slot);
            }
          }
        }

        if (studioVenueChips && studioVenueChips.children) {
          for (var vi = 0; vi < studioVenueChips.children.length; vi++) {
            var vBtn = studioVenueChips.children[vi];
            if (!vBtn || !vBtn.getAttribute) continue;
            var vm = vBtn.getAttribute("data-venue-mode");
            if (!vm) continue;
            var isVAct = vm === curVenue;
            vBtn.classList.toggle("active", isVAct);
            if (typeof vBtn.setAttribute === "function") {
              vBtn.setAttribute("aria-pressed", isVAct ? "true" : "false");
            }
            vBtn.disabled = !enabled || roomBrandingBusy;
          }
        }

        if (studioColorAInput && (!document.activeElement || document.activeElement !== studioColorAInput)) {
          studioColorAInput.value = curColorA || "#00E5FF";
        }
        if (studioColorAInput) studioColorAInput.disabled = !enabled || roomBrandingBusy;
        if (studioColorAHex) studioColorAHex.textContent = curColorA || t("studioColorAuto");

        if (studioColorBInput && (!document.activeElement || document.activeElement !== studioColorBInput)) {
          studioColorBInput.value = curColorB || "#FF1FAD";
        }
        if (studioColorBInput) studioColorBInput.disabled = !enabled || roomBrandingBusy;
        if (studioColorBHex) studioColorBHex.textContent = curColorB || t("studioColorAuto");

        if (studioClearColorsBtn) {
          studioClearColorsBtn.disabled = !enabled || roomBrandingBusy || (!curColorA && !curColorB);
        }

        if (studioPaletteChips && studioPaletteChips.children) {
          for (var pi = 0; pi < studioPaletteChips.children.length; pi++) {
            var pBtn = studioPaletteChips.children[pi];
            if (!pBtn || !pBtn.getAttribute) continue;
            var pa = normalizeHexColor(pBtn.getAttribute("data-color-a"));
            var pb = normalizeHexColor(pBtn.getAttribute("data-color-b"));
            var isPAct = Boolean(curColorA && curColorB && curColorA === pa && curColorB === pb);
            pBtn.classList.toggle("active", isPAct);
            pBtn.disabled = !enabled || roomBrandingBusy;
          }
        }

        if (studioEventTitleInput && (!document.activeElement || document.activeElement !== studioEventTitleInput)) {
          studioEventTitleInput.value = studioEventTitle;
        }
        if (studioEventTitleInput) studioEventTitleInput.disabled = !enabled || roomBrandingBusy;

        if (studioEventTickerInput && (!document.activeElement || document.activeElement !== studioEventTickerInput)) {
          studioEventTickerInput.value = studioEventTicker;
        }
        if (studioEventTickerInput) studioEventTickerInput.disabled = !enabled || roomBrandingBusy;

        if (studioSaveThemeBtn) {
          studioSaveThemeBtn.disabled = !enabled || roomBrandingBusy;
          if (!roomBrandingBusy) {
            studioSaveThemeBtn.textContent = t("studioSaveThemeBtn");
          }
        }
        if (studioApplyAtlasBtn) {
          studioApplyAtlasBtn.disabled = !enabled || roomBrandingBusy;
          studioApplyAtlasBtn.classList.toggle("studio-apply-pending", pendingImgChanges);
          if (!roomBrandingBusy) {
            studioApplyAtlasBtn.textContent = t("studioApplyAtlasBtn");
          }
        }

        renderStudioLiveThemeBar();
      }

      if (roomBrandingPreviewImg) {
        roomBrandingPreviewImg.addEventListener("error", function () {
          setPreviewImgSrc(roomBrandingPreviewImg, "");
          roomBrandingPreviewImg.classList.add("hidden");
          if (roomBrandingPreviewBox) roomBrandingPreviewBox.classList.remove("has-img");
          if (roomBrandingPreviewEmpty) {
            roomBrandingPreviewEmpty.classList.remove("hidden");
            roomBrandingPreviewEmpty.textContent = normalizeBrandingMode(roomBrandingMode) === "none"
              ? t("roomBrandingPreviewHidden")
              : t("roomBrandingPreviewNone");
          }
        });
      }

      function submitRoomBrandingMode(nextMode) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        var desired = normalizeBrandingMode(nextMode);
        if (!roomsEnabled) {
          setRoomBrandingMessage("err", t("errRoomsDisabled"));
          renderRoomBrandingState();
          return;
        }
        if (roomShutdown) {
          setRoomBrandingMessage("err", t("errRoomShutdown"));
          renderRoomBrandingState();
          return;
        }
        if (!roomBrandingEnabled) {
          setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
          renderRoomBrandingState();
          return;
        }
        if (desired === "custom" && !roomHasCustomBranding) {
          setRoomBrandingMessage("info", t("roomBrandingPickFilePrompt"));
          return;
        }
        roomBrandingBusy = true;
        renderRoomBrandingState();
        if (roomBrandingModeSelect) roomBrandingModeSelect.value = desired;
        setRoomBrandingMessage("info", t("roomBrandingModeSaving", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/meta", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            brandingMode: desired,
            pin: getCleanPin()
          })
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomBrandingBusy = false;
            if (res.status >= 200 && res.status < 300) {
              roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || desired);
              if (res.body && typeof res.body.brandingVersion === "string") {
                roomBrandingVersion = res.body.brandingVersion;
              }
              if (res.body && typeof res.body.hasRoomBranding === "boolean") {
                roomHasCustomBranding = res.body.hasRoomBranding;
              }
              setRoomBrandingMessage("ok", t("roomBrandingModeSaved"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                renderRoomBrandingState();
                loadRoomState();
              }
            } else {
              setRoomBrandingMessage(
                "err",
                extractErrorMsg(res.body, t("errRoomBrandingModeFallback", { room: rLabel, status: res.status }))
              );
              renderRoomBrandingState();
            }
          })
          .catch(function () {
            roomBrandingBusy = false;
            setRoomBrandingMessage("err", t("errRoomBrandingModeNetwork"));
            renderRoomBrandingState();
          });
      }

      function uploadRoomBrandingPoster() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setRoomBrandingMessage("err", t("errRoomsDisabled"));
          return;
        }
        if (roomShutdown) {
          setRoomBrandingMessage("err", t("errRoomShutdown"));
          return;
        }
        if (!roomBrandingEnabled) {
          setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
          return;
        }
        var files = roomBrandingFileInput && roomBrandingFileInput.files;
        var file = files && files[0];
        readAndPrepareStudioImage(
          file,
          "poster",
          function (prepared) {
            roomBrandingBusy = true;
            renderRoomBrandingState();
            if (roomBrandingUploadBtn) {
              roomBrandingUploadBtn.textContent = t("roomBrandingUploading");
            }
            fetch("/api/v1/rooms/" + roomId + "/branding", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                imageBase64: prepared.base64,
                pin: getCleanPin()
              })
            })
              .then(readJsonSafe)
              .then(function (res) {
                roomBrandingBusy = false;
                if (res.status >= 200 && res.status < 300) {
                  studioThemeTouched = false;
              roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || "custom");
                  roomBrandingLayout = normalizeBrandingLayout((res.body && res.body.brandingLayout) || "single");
                  roomBrandingVersion = String((res.body && res.body.brandingVersion) || "");
                  roomHasCustomBranding = true;
                  clearRoomBrandingFileInput();
                  setRoomBrandingMessage("ok", t("roomBrandingUploadedOk"));
                  if (res.body && res.body.state) {
                    renderRoomQueue(res.body.state);
                  } else {
                    renderRoomBrandingState();
                    loadRoomState();
                  }
                } else {
                  renderRoomBrandingState();
                  setRoomBrandingMessage(
                    "err",
                    extractErrorMsg(res.body, t("errRoomBrandingUploadFallback", { room: rLabel, status: res.status }))
                  );
                }
              })
              .catch(function () {
                roomBrandingBusy = false;
                renderRoomBrandingState();
                setRoomBrandingMessage("err", t("errRoomBrandingUploadNetwork"));
              });
          },
          function (errMsg) {
            setRoomBrandingMessage("err", errMsg);
          }
        );
      }

      function buildStudioThemePayload() {
        var titleVal = studioEventTitleInput ? String(studioEventTitleInput.value || "").trim().slice(0, 80) : studioEventTitle;
        var tickerVal = studioEventTickerInput ? String(studioEventTickerInput.value || "").trim().slice(0, 160) : studioEventTicker;
        return {
          venueMode: normalizeVenueMode(studioVenueMode),
          brandColorA: normalizeHexColor(studioBrandColorA),
          brandColorB: normalizeHexColor(studioBrandColorB),
          eventTitle: titleVal,
          eventTicker: tickerVal,
          pin: getCleanPin()
        };
      }

      function saveStudioThemeMeta() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setRoomBrandingMessage("err", t("errRoomsDisabled"));
          return;
        }
        if (roomShutdown) {
          setRoomBrandingMessage("err", t("errRoomShutdown"));
          return;
        }
        if (!roomBrandingEnabled) {
          setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
          return;
        }
        var payload = buildStudioThemePayload();
        roomBrandingBusy = true;
        renderRoomBrandingState();
        if (studioSaveThemeBtn) {
          studioSaveThemeBtn.textContent = t("btnSaving");
        }
        setRoomBrandingMessage("info", t("studioThemeSaving", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/meta", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomBrandingBusy = false;
            if (res.status >= 200 && res.status < 300) {
              studioThemeTouched = false;
              studioVenueMode = normalizeVenueMode((res.body && res.body.venueMode) || payload.venueMode);
              studioBrandColorA = normalizeHexColor((res.body && res.body.brandColorA !== undefined) ? res.body.brandColorA : payload.brandColorA);
              studioBrandColorB = normalizeHexColor((res.body && res.body.brandColorB !== undefined) ? res.body.brandColorB : payload.brandColorB);
              studioEventTitle = String((res.body && res.body.eventTitle !== undefined) ? res.body.eventTitle : payload.eventTitle).slice(0, 80);
              studioEventTicker = String((res.body && res.body.eventTicker !== undefined) ? res.body.eventTicker : payload.eventTicker).slice(0, 160);
              setRoomBrandingMessage("ok", t("studioThemeSavedOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                renderRoomBrandingState();
                loadRoomState();
              }
            } else {
              renderRoomBrandingState();
              setRoomBrandingMessage(
                "err",
                extractErrorMsg(res.body, t("errStudioThemeFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomBrandingBusy = false;
            renderRoomBrandingState();
            setRoomBrandingMessage("err", t("errStudioThemeNetwork"));
          });
      }

      function applyStudioAtlasAndTheme() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setRoomBrandingMessage("err", t("errRoomsDisabled"));
          return;
        }
        if (roomShutdown) {
          setRoomBrandingMessage("err", t("errRoomShutdown"));
          return;
        }
        if (!roomBrandingEnabled) {
          setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
          return;
        }
        if (!hasStudioImageChanges()) {
          saveStudioThemeMeta();
          return;
        }
        var payload = buildStudioThemePayload();
        if (studioPendingSlots.logo) payload.logoBase64 = studioPendingSlots.logo;
        if (studioPendingSlots.poster) payload.posterBase64 = studioPendingSlots.poster;
        if (studioPendingSlots.banner) payload.bannerBase64 = studioPendingSlots.banner;
        var clears = [];
        for (var i = 0; i < STUDIO_SLOTS.length; i++) {
          var sl = STUDIO_SLOTS[i];
          if (studioClearedSlots[sl] && !studioPendingSlots[sl]) {
            clears.push(sl);
          }
        }
        if (clears.length) {
          payload.clearSlots = clears;
        }

        roomBrandingBusy = true;
        renderRoomBrandingState();
        if (studioApplyAtlasBtn) {
          studioApplyAtlasBtn.textContent = t("studioAtlasApplying");
        }
        setRoomBrandingMessage("info", t("studioAtlasSaving", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/branding/atlas", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomBrandingBusy = false;
            if (res.status >= 200 && res.status < 300) {
              studioThemeTouched = false;
              roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || "custom");
              roomBrandingLayout = normalizeBrandingLayout((res.body && res.body.brandingLayout) || "atlas2048");
              roomBrandingVersion = String((res.body && res.body.brandingVersion) || "");
              roomHasCustomBranding = roomBrandingMode === "custom" && Boolean(roomBrandingVersion);
              studioThemeTouched = false;
              studioVenueMode = normalizeVenueMode((res.body && res.body.venueMode) || payload.venueMode);
              studioBrandColorA = normalizeHexColor((res.body && res.body.brandColorA !== undefined) ? res.body.brandColorA : payload.brandColorA);
              studioBrandColorB = normalizeHexColor((res.body && res.body.brandColorB !== undefined) ? res.body.brandColorB : payload.brandColorB);
              studioEventTitle = String((res.body && res.body.eventTitle !== undefined) ? res.body.eventTitle : payload.eventTitle).slice(0, 80);
              studioEventTicker = String((res.body && res.body.eventTicker !== undefined) ? res.body.eventTicker : payload.eventTicker).slice(0, 160);
              resetStudioSlotDrafts();
              setRoomBrandingMessage("ok", t("studioAtlasAppliedOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                renderRoomBrandingState();
                loadRoomState();
              }
            } else {
              renderRoomBrandingState();
              setRoomBrandingMessage(
                "err",
                extractErrorMsg(res.body, t("errStudioAtlasFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomBrandingBusy = false;
            renderRoomBrandingState();
            setRoomBrandingMessage("err", t("errStudioAtlasNetwork"));
          });
      }

      function handleStudioSlotFilePick(slot) {
        var els = getStudioSlotEls(slot);
        var files = els.file && els.file.files;
        var file = files && files[0];
        if (!file) return;
        readAndPrepareStudioImage(
          file,
          slot,
          function (prepared) {
            studioPendingSlots[slot] = prepared.base64;
            studioPendingDataUrls[slot] = prepared.dataUrl;
            studioClearedSlots[slot] = false;
            studioSlotBroken[slot] = false;
            setRoomBrandingMessage("info", prepared.resized ? t("studioImageResizedOk") : t("studioImageReadyOk"));
            renderRoomBrandingState();
          },
          function (errMsg) {
            if (els.file) {
              try { els.file.value = ""; } catch (_e) {}
            }
            setRoomBrandingMessage("err", errMsg);
          }
        );
      }

      function clearStudioSlot(slot) {
        var els = getStudioSlotEls(slot);
        if (els.file) {
          try { els.file.value = ""; } catch (_e) {}
        }
        if (studioPendingSlots[slot]) {
          studioPendingSlots[slot] = "";
          studioPendingDataUrls[slot] = "";
          setRoomBrandingMessage("", "");
        } else if (normalizeBrandingMode(roomBrandingMode) === "custom" && normalizeBrandingLayout(roomBrandingLayout) === "atlas2048" && !studioSlotBroken[slot]) {
          studioClearedSlots[slot] = true;
          setRoomBrandingMessage("info", t("studioSlotMarkedClear"));
        }
        renderRoomBrandingState();
      }

      function resetRoomBrandingToGlobal() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setRoomBrandingMessage("err", t("errRoomsDisabled"));
          return;
        }
        if (roomShutdown) {
          setRoomBrandingMessage("err", t("errRoomShutdown"));
          return;
        }
        if (!roomBrandingEnabled) {
          setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
          return;
        }
        roomBrandingBusy = true;
        renderRoomBrandingState();
        if (roomBrandingResetBtn) {
          roomBrandingResetBtn.textContent = t("roomBrandingResetting");
        }

        var pinVal = getCleanPin();
        var delUrl = "/api/v1/rooms/" + roomId + "/branding?mode=global&pin=" + encodeURIComponent(pinVal);
        var headers = {};
        if (pinVal) {
          headers["X-Room-Pin"] = pinVal;
        }
        fetch(delUrl, {
          method: "DELETE",
          headers: headers
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomBrandingBusy = false;
            if (res.status >= 200 && res.status < 300) {
              studioThemeTouched = false;
              roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || "global");
              roomBrandingLayout = "single";
              roomBrandingVersion = String((res.body && res.body.brandingVersion) || "");
              roomHasCustomBranding = false;
              studioThemeTouched = false;
        lastRoomStateFingerprint = "";
        lastRoomFetchAtMs = 0;
        studioVenueMode = "default";
              studioBrandColorA = "";
              studioBrandColorB = "";
              studioEventTitle = "";
              studioEventTicker = "";
              if (studioEventTitleInput) studioEventTitleInput.value = "";
              if (studioEventTickerInput) studioEventTickerInput.value = "";
              resetStudioSlotDrafts();
              clearRoomBrandingFileInput();
              setRoomBrandingMessage("ok", t("roomBrandingResetOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                renderRoomBrandingState();
                loadRoomState();
              }
            } else {
              renderRoomBrandingState();
              setRoomBrandingMessage(
                "err",
                extractErrorMsg(res.body, t("errRoomBrandingResetFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomBrandingBusy = false;
            renderRoomBrandingState();
            setRoomBrandingMessage("err", t("errRoomBrandingResetNetwork"));
          });
      }

      if (roomBrandingModeSelect) {
        roomBrandingModeSelect.addEventListener("change", function () {
          submitRoomBrandingMode(roomBrandingModeSelect.value);
        });
      }
      if (roomBrandingFileInput) {
        roomBrandingFileInput.addEventListener("change", function () {
          var files = roomBrandingFileInput.files;
          var file = files && files[0];
          if (!file) {
            setRoomBrandingMessage("", "");
            return;
          }
          var err = validateRoomBrandingFile(file);
          if (err) {
            setRoomBrandingMessage("err", err);
          } else {
            setRoomBrandingMessage("", "");
          }
        });
      }
      if (roomBrandingUploadBtn) {
        roomBrandingUploadBtn.addEventListener("click", uploadRoomBrandingPoster);
      }
      if (roomBrandingResetBtn) {
        roomBrandingResetBtn.addEventListener("click", resetRoomBrandingToGlobal);
      }
      if (studioSaveThemeBtn) {
        studioSaveThemeBtn.addEventListener("click", saveStudioThemeMeta);
      }
      if (studioApplyAtlasBtn) {
        studioApplyAtlasBtn.addEventListener("click", applyStudioAtlasAndTheme);
      }
      if (studioFileLogo) {
        studioFileLogo.addEventListener("change", function () { handleStudioSlotFilePick("logo"); });
      }
      if (studioFilePoster) {
        studioFilePoster.addEventListener("change", function () { handleStudioSlotFilePick("poster"); });
      }
      if (studioFileBanner) {
        studioFileBanner.addEventListener("change", function () { handleStudioSlotFilePick("banner"); });
      }
      if (studioClearLogoBtn) {
        studioClearLogoBtn.addEventListener("click", function () { clearStudioSlot("logo"); });
      }
      if (studioClearPosterBtn) {
        studioClearPosterBtn.addEventListener("click", function () { clearStudioSlot("poster"); });
      }
      if (studioClearBannerBtn) {
        studioClearBannerBtn.addEventListener("click", function () { clearStudioSlot("banner"); });
      }
      function bindStudioSlotImgError(imgEl, slot) {
        if (!imgEl) return;
        imgEl.addEventListener("error", function () {
          var activePreview = (imgEl.getAttribute && imgEl.getAttribute("data-preview-src")) || "";
          setPreviewImgSrc(imgEl, "");
          if (!studioPendingDataUrls[slot] && activePreview && !studioSlotBroken[slot]) {
            studioSlotBroken[slot] = true;
            renderRoomBrandingState();
          }
        });
      }
      bindStudioSlotImgError(studioPreviewLogo, "logo");
      bindStudioSlotImgError(studioPreviewPoster, "poster");
      bindStudioSlotImgError(studioPreviewBanner, "banner");

      function normalizeDisplayEnum(field, raw) {
        var clean = String(raw || "").trim().toLowerCase();
        if (field === "visualizerMode") {
          if (clean === "spectrum" || clean === "radial" || clean === "wave" || clean === "synthwave" || clean === "plasma") return clean;
          return "inherit";
        }
        if (field === "lightshowPreset") {
          if (clean === "auto" || clean === "rave" || clean === "laser" || clean === "chill" || clean === "strobe" || clean === "off") return clean;
          return "inherit";
        }
        if (field === "stereoMode") {
          if (clean === "ou" || clean === "over-under" || clean === "overunder") clean = "over_under";
          if (clean === "2d" || clean === "sbs" || clean === "over_under") return clean;
          return "inherit";
        }
        if (field === "aspectMode") {
          if (clean === "16_9") clean = "16:9";
          else if (clean === "21_9") clean = "21:9";
          else if (clean === "4_3") clean = "4:3";
          else if (clean === "9_16") clean = "9:16";
          if (clean === "auto" || clean === "16:9" || clean === "21:9" || clean === "4:3" || clean === "9:16" || clean === "fill") return clean;
          return "inherit";
        }
        if (field === "ambilightPreset") {
          if (clean === "off" || clean === "subtle" || clean === "vivid") return clean;
          return "inherit";
        }
        return "inherit";
      }

      function setRoomDisplayMessage(kind, text) {
        if (!roomDisplayMsg) return;
        if (!text) {
          roomDisplayMsg.className = "msg hidden";
          roomDisplayMsg.textContent = "";
          return;
        }
        roomDisplayMsg.className = "msg " + kind;
        roomDisplayMsg.textContent = text;
      }

      function isDisplayControlLockedByPin() {
        return Boolean((roomPinProtected || roomHostOnlyControl) && getCleanPin().length !== 4);
      }

      function renderDisplayChipGroup(groupEl, field, activeVal, locked) {
        if (!groupEl || !groupEl.children) return;
        for (var i = 0; i < groupEl.children.length; i++) {
          var btn = groupEl.children[i];
          if (!btn || !btn.getAttribute) continue;
          var v = btn.getAttribute("data-display-val");
          if (!v) continue;
          var isAct = v === activeVal;
          btn.classList.toggle("active", isAct);
          btn.setAttribute("aria-pressed", isAct ? "true" : "false");
          btn.disabled = isRoomControlBlocked() || roomDisplayBusy || locked;
        }
      }

      function renderRoomDisplayControls() {
        if (roomDisplayStudioWrap) {
          roomDisplayStudioWrap.classList.toggle("hidden", !roomsEnabled);
        }
        var locked = isDisplayControlLockedByPin();
        if (roomDisplayPinNote) {
          roomDisplayPinNote.classList.toggle("hidden", !locked || roomShutdown);
          roomDisplayPinNote.textContent = (locked && !roomShutdown) ? t("roomDisplayPinNotice") : "";
        }
        var hasCustomDisplay = roomDisplayState.visualizerMode !== "inherit"
          || roomDisplayState.lightshowPreset !== "inherit"
          || roomDisplayState.stereoMode !== "inherit"
          || roomDisplayState.aspectMode !== "inherit"
          || roomDisplayState.ambilightPreset !== "inherit";
        if (roomDisplaySeqBadge) {
          if (roomDisplaySeq > 0 && hasCustomDisplay) {
            roomDisplaySeqBadge.classList.remove("hidden");
            roomDisplaySeqBadge.textContent = t("roomDisplaySeqBadge", { seq: roomDisplaySeq });
          } else {
            roomDisplaySeqBadge.classList.add("hidden");
            roomDisplaySeqBadge.textContent = "";
          }
        }
        renderDisplayChipGroup(displayVisChips, "visualizerMode", roomDisplayState.visualizerMode, locked);
        renderDisplayChipGroup(displayLightshowChips, "lightshowPreset", roomDisplayState.lightshowPreset, locked);
        renderDisplayChipGroup(displayAmbilightChips, "ambilightPreset", roomDisplayState.ambilightPreset, locked);
        renderDisplayChipGroup(displayStereoChips, "stereoMode", roomDisplayState.stereoMode, locked);
        renderDisplayChipGroup(displayAspectChips, "aspectMode", roomDisplayState.aspectMode, locked);
        if (roomDisplayResetBtn) {
          roomDisplayResetBtn.disabled = isRoomControlBlocked() || roomDisplayBusy || locked || !hasCustomDisplay;
          roomDisplayResetBtn.textContent = t("roomDisplayResetBtn");
        }
      }

      function submitRoomDisplayUpdate(patchObj, isReset) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setRoomDisplayMessage("err", t("errRoomsDisabled"));
          renderRoomDisplayControls();
          return;
        }
        if (roomShutdown) {
          setRoomDisplayMessage("err", t("errRoomShutdown"));
          renderRoomDisplayControls();
          return;
        }
        if (isDisplayControlLockedByPin()) {
          setRoomDisplayMessage("err", t("roomDisplayPinNotice"));
          renderRoomDisplayControls();
          return;
        }
        var payload = { pin: getCleanPin() };
        var keys = ["visualizerMode", "lightshowPreset", "stereoMode", "aspectMode", "ambilightPreset"];
        for (var i = 0; i < keys.length; i++) {
          var k = keys[i];
          if (Object.prototype.hasOwnProperty.call(patchObj, k)) {
            payload[k] = normalizeDisplayEnum(k, patchObj[k]);
          }
        }
        roomDisplayBusy = true;
        renderRoomDisplayControls();
        setRoomDisplayMessage("info", t("roomDisplaySaving", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/meta", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomDisplayBusy = false;
            if (res.status >= 200 && res.status < 300) {
              setRoomDisplayMessage("ok", isReset ? t("roomDisplayResetOk") : t("roomDisplaySavedOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                loadRoomState();
              }
            } else {
              renderRoomDisplayControls();
              setRoomDisplayMessage(
                "err",
                extractErrorMsg(res.body, t("errDisplaySaveFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomDisplayBusy = false;
            renderRoomDisplayControls();
            setRoomDisplayMessage("err", t("errDisplayNetwork"));
          });
      }

      function bindDisplayChipGroup(groupEl) {
        if (!groupEl) return;
        groupEl.addEventListener("click", function (ev) {
          var btn = ev && ev.target;
          while (btn && btn !== groupEl && (!btn.getAttribute || !btn.getAttribute("data-display-val"))) {
            btn = btn.parentNode;
          }
          if (!btn || btn === groupEl || !btn.getAttribute) return;
          var field = btn.getAttribute("data-display-field");
          var val = btn.getAttribute("data-display-val");
          if (!field || !val) return;
          var patch = {};
          patch[field] = val;
          submitRoomDisplayUpdate(patch, false);
        });
      }

      bindDisplayChipGroup(displayVisChips);
      bindDisplayChipGroup(displayLightshowChips);
      bindDisplayChipGroup(displayAmbilightChips);
      bindDisplayChipGroup(displayStereoChips);
      bindDisplayChipGroup(displayAspectChips);
      if (roomDisplayResetBtn) {
        roomDisplayResetBtn.addEventListener("click", function () {
          submitRoomDisplayUpdate({
            visualizerMode: "inherit",
            lightshowPreset: "inherit",
            stereoMode: "inherit",
            aspectMode: "inherit",
            ambilightPreset: "inherit"
          }, true);
        });
      }
      if (studioVenueChips) {
        studioVenueChips.addEventListener("click", function (ev) {
          var btn = ev && ev.target;
          while (btn && btn !== studioVenueChips && (!btn.getAttribute || !btn.getAttribute("data-venue-mode"))) {
            btn = btn.parentNode;
          }
          if (!btn || btn === studioVenueChips || !btn.getAttribute) return;
          var nextVm = btn.getAttribute("data-venue-mode");
          if (!nextVm) return;
          studioThemeTouched = true;
          studioVenueMode = normalizeVenueMode(nextVm);
          renderRoomBrandingState();
        });
      }
      if (studioPaletteChips) {
        studioPaletteChips.addEventListener("click", function (ev) {
          var btn = ev && ev.target;
          while (btn && btn !== studioPaletteChips && (!btn.getAttribute || !btn.getAttribute("data-color-a"))) {
            btn = btn.parentNode;
          }
          if (!btn || btn === studioPaletteChips || !btn.getAttribute) return;
          var ca = normalizeHexColor(btn.getAttribute("data-color-a"));
          var cb = normalizeHexColor(btn.getAttribute("data-color-b"));
          if (!ca || !cb) return;
          studioThemeTouched = true;
          studioBrandColorA = ca;
          studioBrandColorB = cb;
          if (studioColorAInput) studioColorAInput.value = ca;
          if (studioColorBInput) studioColorBInput.value = cb;
          renderRoomBrandingState();
        });
      }
      if (studioColorAInput) {
        studioColorAInput.addEventListener("input", function () {
          var hex = normalizeHexColor(studioColorAInput.value);
          if (hex) {
            studioThemeTouched = true;
            studioBrandColorA = hex;
            renderRoomBrandingState();
          }
        });
      }
      if (studioColorBInput) {
        studioColorBInput.addEventListener("input", function () {
          var hex = normalizeHexColor(studioColorBInput.value);
          if (hex) {
            studioThemeTouched = true;
            studioBrandColorB = hex;
            renderRoomBrandingState();
          }
        });
      }
      if (studioClearColorsBtn) {
        studioClearColorsBtn.addEventListener("click", function () {
          studioThemeTouched = true;
          studioBrandColorA = "";
          studioBrandColorB = "";
          renderRoomBrandingState();
        });
      }
      if (studioEventTitleInput) {
        studioEventTitleInput.addEventListener("input", function () {
          studioThemeTouched = true;
          studioEventTitle = String(studioEventTitleInput.value || "").slice(0, 80);
          renderStudioLiveThemeBar();
        });
      }
      if (studioEventTickerInput) {
        studioEventTickerInput.addEventListener("input", function () {
          studioThemeTouched = true;
          studioEventTicker = String(studioEventTickerInput.value || "").slice(0, 160);
          renderStudioLiveThemeBar();
        });
      }

      // ---- Creator Lockdown & Event Moderation / Group Rights ----
      function normalizeModToggle(raw) {
        var s = String(raw || "").toLowerCase().trim();
        if (s === "on" || s === "true" || s === "1") return "on";
        if (s === "off" || s === "false" || s === "0") return "off";
        return "inherit";
      }

      function normalizeGroupControlMode(raw) {
        var s = String(raw || "").toLowerCase().trim();
        if (s === "open" || s === "staff_only" || s === "lead_only") return s;
        return "inherit";
      }

      function parseModNameLines(rawText, maxCount) {
        var seen = {};
        var out = [];
        var lines = String(rawText || "").split(/\r?\n/);
        for (var i = 0; i < lines.length; i++) {
          var cleaned = String(lines[i] || "").trim().slice(0, 64);
          if (!cleaned) continue;
          var key = cleaned.toLowerCase();
          if (Object.prototype.hasOwnProperty.call(seen, key)) continue;
          seen[key] = true;
          out.push(cleaned);
          if (out.length >= maxCount) break;
        }
        return out;
      }

      function setModMessage(kind, text) {
        if (!modMsg) return;
        if (!text) {
          modMsg.className = "msg hidden";
          modMsg.textContent = "";
          return;
        }
        modMsg.className = "msg " + (kind || "info");
        modMsg.textContent = text;
      }

      function setRoomPushMessage(kind, text) {
        if (!roomPushMsg) return;
        if (!text) {
          roomPushMsg.className = "msg hidden";
          roomPushMsg.textContent = "";
          return;
        }
        roomPushMsg.className = "msg " + (kind || "info");
        roomPushMsg.textContent = text;
      }

      function showPortalPushToast(seq, text) {
        if (!portalPushToast || !portalPushToastText || !text) return;
        portalPushToastText.textContent = t("roomPushLivePrefix", { seq: seq, text: text });
        portalPushToast.classList.remove("hidden");
        if (pushToastTimer) clearTimeout(pushToastTimer);
        pushToastTimer = setTimeout(function () {
          if (portalPushToast) portalPushToast.classList.add("hidden");
        }, 12000);
      }

      if (portalPushToastCloseBtn) {
        portalPushToastCloseBtn.addEventListener("click", function () {
          if (pushToastTimer) {
            clearTimeout(pushToastTimer);
            pushToastTimer = null;
          }
          if (portalPushToast) portalPushToast.classList.add("hidden");
        });
      }

      function isModerationLockedByPin() {
        return Boolean((roomPinProtected || roomHostOnlyControl) && getCleanPin().length !== 4);
      }

      function applyMaintenanceFromPayload(data) {
        if (!data || typeof data !== "object") return;
        if (!Object.prototype.hasOwnProperty.call(data, "maintenanceActive")) return;
        maintenanceActive = Boolean(data.maintenanceActive);
        if (maintenanceActive) {
          var rawMsg = String(data.maintenanceMessage || "").trim().slice(0, 240);
          maintenanceMessage = rawMsg || DEFAULT_MAINTENANCE_MESSAGE;
          maintenanceStartedAtUnix = (typeof data.maintenanceStartedAtUnix === "number" && isFinite(data.maintenanceStartedAtUnix))
            ? Math.max(0, data.maintenanceStartedAtUnix)
            : 0;
          maintenanceExpiresAtUnix = (typeof data.maintenanceExpiresAtUnix === "number" && isFinite(data.maintenanceExpiresAtUnix))
            ? Math.max(0, data.maintenanceExpiresAtUnix)
            : 0;
        } else {
          maintenanceMessage = "";
          maintenanceStartedAtUnix = 0;
          maintenanceExpiresAtUnix = 0;
        }
      }

      function renderMaintenanceBanner() {
        var show = Boolean(maintenanceActive || maintenanceReconnecting);
        if (roomMaintenanceBanner) {
          roomMaintenanceBanner.classList.toggle("hidden", !show);
        }
        if (roomMaintenanceMessageText) {
          roomMaintenanceMessageText.textContent = maintenanceActive
            ? (maintenanceMessage || DEFAULT_MAINTENANCE_MESSAGE)
            : "";
        }
        if (roomMaintenanceReconnectText) {
          var showReconnect = Boolean(maintenanceReconnecting);
          roomMaintenanceReconnectText.classList.toggle("hidden", !showReconnect);
          roomMaintenanceReconnectText.textContent = showReconnect ? MAINTENANCE_RECONNECT_TEXT : "";
        }
      }

      function renderRoomShutdownState() {
        if (roomShutdownBanner) {
          roomShutdownBanner.classList.toggle("hidden", !roomShutdown);
        }
        if (roomShutdownBadge) {
          roomShutdownBadge.classList.toggle("hidden", !roomShutdown);
        }
        if (roomShutdownReasonText) {
          roomShutdownReasonText.textContent = roomShutdown
            ? (roomShutdownReason || t("roomShutdownDefaultReason"))
            : "";
        }
        var blocked = isRoomControlBlocked();
        if (setPinBtn) setPinBtn.disabled = blocked;
        if (roomLabelInput) roomLabelInput.disabled = blocked;
        if (saveRoomLabelBtn) saveRoomLabelBtn.disabled = blocked;
        if (hostOnlyToggle) hostOnlyToggle.disabled = blocked;
        if (guestMaxInput) guestMaxInput.disabled = blocked;
        if (eventSyncToggle) eventSyncToggle.disabled = blocked;
        if (upvoteQueueToggle) upvoteQueueToggle.disabled = blocked;
        if (saveHostPolicyBtn) saveHostPolicyBtn.disabled = blocked;
        if (directPlayNowBtn) directPlayNowBtn.disabled = blocked;
        if (directSendRoomBtn) directSendRoomBtn.disabled = blocked;
        if (sharedPlayNowBtn) sharedPlayNowBtn.disabled = blocked;
        if (sharedQueueBtn) sharedQueueBtn.disabled = blocked;
        if (clearRoomBtn) {
          var curCount = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
          clearRoomBtn.disabled = blocked || !curCount;
        }
        updateQueueActionLockState();
      }

      function renderRoomModerationControls() {
        if (roomModerationWrap) {
          roomModerationWrap.classList.toggle("hidden", !roomsEnabled);
        }
        if (roomPanicBadge) {
          roomPanicBadge.classList.toggle("hidden", roomPanicLockdown !== "on");
        }
        var locked = isModerationLockedByPin();
        if (modPinNote) {
          modPinNote.classList.toggle("hidden", !locked || roomShutdown);
          modPinNote.textContent = (locked && !roomShutdown) ? t("modPinNotice") : "";
        }
        if (roomModMatchBadge) {
          var isPlain = roomModMatchMode === "plain";
          roomModMatchBadge.textContent = isPlain ? t("roomModMatchPlain") : t("roomModMatchHash");
        }
        var totalRoster = roomStaffCount + roomVipCount + roomBlockedCount;
        if (roomModRosterCountBadge) {
          if (totalRoster > 0) {
            roomModRosterCountBadge.classList.remove("hidden");
            roomModRosterCountBadge.textContent = t("roomModRosterCounts", {
              staff: roomStaffCount,
              vip: roomVipCount,
              blocked: roomBlockedCount
            });
          } else {
            roomModRosterCountBadge.classList.add("hidden");
            roomModRosterCountBadge.textContent = "";
          }
        }
        var hasCustomMod = roomGroupControlMode !== "inherit"
          || roomSpawnProtection !== "inherit"
          || roomControlBoothLock !== "inherit"
          || roomPanicLockdown !== "inherit"
          || totalRoster > 0;
        if (roomModSeqBadge) {
          if (roomModerationSeq > 0 && hasCustomMod) {
            roomModSeqBadge.classList.remove("hidden");
            roomModSeqBadge.textContent = t("roomModSeqBadge", { seq: roomModerationSeq });
          } else {
            roomModSeqBadge.classList.add("hidden");
            roomModSeqBadge.textContent = "";
          }
        }
        if (modLastBroadcastBar) {
          if (roomBroadcastSeq > 0 && roomBroadcastText) {
            modLastBroadcastBar.classList.remove("hidden");
            modLastBroadcastBar.textContent = t("modLastBroadcastPrefix", { text: roomBroadcastText });
          } else {
            modLastBroadcastBar.classList.add("hidden");
            modLastBroadcastBar.textContent = "";
          }
        }
        if (modGroupControlSelect && (!document.activeElement || document.activeElement !== modGroupControlSelect)) {
          modGroupControlSelect.value = roomGroupControlMode;
        }
        if (modSpawnProtectionSelect && (!document.activeElement || document.activeElement !== modSpawnProtectionSelect)) {
          modSpawnProtectionSelect.value = roomSpawnProtection;
        }
        if (modControlBoothSelect && (!document.activeElement || document.activeElement !== modControlBoothSelect)) {
          modControlBoothSelect.value = roomControlBoothLock;
        }
        if (modPanicLockdownSelect && (!document.activeElement || document.activeElement !== modPanicLockdownSelect)) {
          modPanicLockdownSelect.value = roomPanicLockdown;
        }
        var ctrlDisabled = isRoomControlBlocked() || roomModBusy || locked;
        if (modGroupControlSelect) modGroupControlSelect.disabled = ctrlDisabled;
        if (modSpawnProtectionSelect) modSpawnProtectionSelect.disabled = ctrlDisabled;
        if (modControlBoothSelect) modControlBoothSelect.disabled = ctrlDisabled;
        if (modPanicLockdownSelect) modPanicLockdownSelect.disabled = ctrlDisabled;
        if (modStaffInput) modStaffInput.disabled = ctrlDisabled;
        if (modVipInput) modVipInput.disabled = ctrlDisabled;
        if (modBlockedInput) modBlockedInput.disabled = ctrlDisabled;
        if (modBroadcastInput) modBroadcastInput.disabled = ctrlDisabled;
        if (modBroadcastBtn) {
          modBroadcastBtn.disabled = ctrlDisabled;
          if (!roomModBusy) modBroadcastBtn.textContent = t("modBroadcastBtn");
        }
        if (roomPushBox) {
          roomPushBox.classList.toggle("hidden", !roomsEnabled);
        }
        if (roomPushSeqBadge) {
          if (roomBroadcastSeq > 0) {
            roomPushSeqBadge.classList.remove("hidden");
            roomPushSeqBadge.textContent = t("roomPushSeqPill", { seq: roomBroadcastSeq });
          } else {
            roomPushSeqBadge.classList.add("hidden");
            roomPushSeqBadge.textContent = "";
          }
        }
        if (roomPushLastBar) {
          if (roomBroadcastSeq > 0 && roomBroadcastText) {
            roomPushLastBar.classList.remove("hidden");
            roomPushLastBar.textContent = t("roomPushLastPrefix", { seq: roomBroadcastSeq, text: roomBroadcastText });
          } else {
            roomPushLastBar.classList.add("hidden");
            roomPushLastBar.textContent = "";
          }
        }
        if (roomPushInput) roomPushInput.disabled = ctrlDisabled;
        if (roomPushBtn) {
          roomPushBtn.disabled = ctrlDisabled;
          if (!roomModBusy) roomPushBtn.textContent = t("roomPushBtn");
        }
        var pushChips = roomPushBox ? roomPushBox.querySelectorAll(".room-push-chip") : [];
        for (var pcIdx = 0; pcIdx < pushChips.length; pcIdx++) {
          pushChips[pcIdx].disabled = ctrlDisabled;
        }
        if (modSaveBtn) {
          modSaveBtn.disabled = ctrlDisabled;
          if (!roomModBusy) modSaveBtn.textContent = t("modSaveBtn");
        }
        if (modResetBtn) {
          modResetBtn.disabled = ctrlDisabled;
          if (!roomModBusy) modResetBtn.textContent = t("modResetBtn");
        }
      }

      function submitRoomModeration(broadcastOnly) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setModMessage("err", t("errRoomsDisabled"));
          renderRoomModerationControls();
          return;
        }
        if (roomShutdown) {
          setModMessage("err", t("errRoomShutdown"));
          renderRoomModerationControls();
          return;
        }
        if (isModerationLockedByPin()) {
          setModMessage("err", t("modPinNotice"));
          renderRoomModerationControls();
          return;
        }
        var bText = modBroadcastInput ? String(modBroadcastInput.value || "").trim().slice(0, 120) : "";
        if (broadcastOnly && !bText) {
          setModMessage("err", t("errModBroadcastEmpty"));
          return;
        }
        var payload = { pin: getCleanPin() };
        if (broadcastOnly) {
          payload.broadcastText = bText;
        } else {
          payload.roomGroupControlMode = normalizeGroupControlMode(modGroupControlSelect ? modGroupControlSelect.value : "inherit");
          payload.roomSpawnProtection = normalizeModToggle(modSpawnProtectionSelect ? modSpawnProtectionSelect.value : "inherit");
          payload.roomControlBoothLock = normalizeModToggle(modControlBoothSelect ? modControlBoothSelect.value : "inherit");
          payload.roomPanicLockdown = normalizeModToggle(modPanicLockdownSelect ? modPanicLockdownSelect.value : "inherit");
          var staffVal = modStaffInput ? modStaffInput.value : "";
          var vipVal = modVipInput ? modVipInput.value : "";
          var blockedVal = modBlockedInput ? modBlockedInput.value : "";
          if (roomModMatchMode === "plain" || modListTouched.staff || String(staffVal || "").trim()) {
            payload.roomStaff = parseModNameLines(staffVal, 32);
          }
          if (roomModMatchMode === "plain" || modListTouched.vip || String(vipVal || "").trim()) {
            payload.roomVipAutoApprove = parseModNameLines(vipVal, 64);
          }
          if (roomModMatchMode === "plain" || modListTouched.blocked || String(blockedVal || "").trim()) {
            payload.roomBlockedUsers = parseModNameLines(blockedVal, 128);
          }
          if (bText) {
            payload.broadcastText = bText;
          }
        }
        roomModBusy = true;
        renderRoomModerationControls();
        if (broadcastOnly && modBroadcastBtn) {
          modBroadcastBtn.textContent = t("btnSending");
        } else if (!broadcastOnly && modSaveBtn) {
          modSaveBtn.textContent = t("btnSaving");
        }
        setModMessage("info", broadcastOnly ? t("modBroadcastSending", { room: rLabel }) : t("modSaving", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/moderation", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomModBusy = false;
            if (res.status >= 200 && res.status < 300) {
              if (!broadcastOnly) {
                modListTouched = { staff: false, vip: false, blocked: false };
              }
              if (bText && modBroadcastInput) {
                modBroadcastInput.value = "";
              }
              setModMessage("ok", broadcastOnly ? t("modBroadcastSentOk") : t("modSavedOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                loadRoomState();
              }
            } else {
              renderRoomModerationControls();
              setModMessage(
                "err",
                extractErrorMsg(res.body, t("errModSaveFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomModBusy = false;
            renderRoomModerationControls();
            setModMessage("err", t("errModNetwork"));
          });
      }

      function resetRoomModeration() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setModMessage("err", t("errRoomsDisabled"));
          renderRoomModerationControls();
          return;
        }
        if (roomShutdown) {
          setModMessage("err", t("errRoomShutdown"));
          renderRoomModerationControls();
          return;
        }
        if (isModerationLockedByPin()) {
          setModMessage("err", t("modPinNotice"));
          renderRoomModerationControls();
          return;
        }
        roomModBusy = true;
        renderRoomModerationControls();
        if (modResetBtn) modResetBtn.textContent = t("roomBrandingResetting");
        setModMessage("info", t("modResetting", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/moderation/clear", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pin: getCleanPin() })
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomModBusy = false;
            if (res.status >= 200 && res.status < 300) {
              if (modStaffInput) modStaffInput.value = "";
              if (modVipInput) modVipInput.value = "";
              if (modBlockedInput) modBlockedInput.value = "";
              if (modBroadcastInput) modBroadcastInput.value = "";
              modListTouched = { staff: false, vip: false, blocked: false };
              setModMessage("ok", t("modResetOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                loadRoomState();
              }
            } else {
              renderRoomModerationControls();
              setModMessage(
                "err",
                extractErrorMsg(res.body, t("errModResetFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomModBusy = false;
            renderRoomModerationControls();
            setModMessage("err", t("errModResetNetwork"));
          });
      }

      if (modStaffInput) {
        modStaffInput.addEventListener("input", function () { modListTouched.staff = true; });
      }
      if (modVipInput) {
        modVipInput.addEventListener("input", function () { modListTouched.vip = true; });
      }
      if (modBlockedInput) {
        modBlockedInput.addEventListener("input", function () { modListTouched.blocked = true; });
      }
      if (modSaveBtn) {
        modSaveBtn.addEventListener("click", function () { submitRoomModeration(false); });
      }
      if (modBroadcastBtn) {
        modBroadcastBtn.addEventListener("click", function () { submitRoomModeration(true); });
      }
      function sendRoomPushNotification(customText) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          setRoomPushMessage("err", t("errRoomsDisabled"));
          renderRoomModerationControls();
          return;
        }
        if (roomShutdown) {
          setRoomPushMessage("err", t("errRoomShutdown"));
          renderRoomModerationControls();
          return;
        }
        if (isModerationLockedByPin()) {
          setRoomPushMessage("err", t("modPinNotice"));
          renderRoomModerationControls();
          return;
        }
        var raw = (typeof customText === "string" ? customText : (roomPushInput ? roomPushInput.value : "")) || "";
        var pText = String(raw).trim().slice(0, 120);
        if (!pText) {
          setRoomPushMessage("err", t("errRoomPushEmpty"));
          return;
        }
        roomModBusy = true;
        renderRoomModerationControls();
        if (roomPushBtn) roomPushBtn.textContent = t("btnSending");
        setRoomPushMessage("info", t("roomPushSending", { room: rLabel }));

        fetch("/api/v1/rooms/" + roomId + "/moderation", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pin: getCleanPin(), broadcastText: pText })
        })
          .then(readJsonSafe)
          .then(function (res) {
            roomModBusy = false;
            if (res.status >= 200 && res.status < 300) {
              if (roomPushInput) roomPushInput.value = "";
              setRoomPushMessage("ok", t("roomPushSentOk"));
              if (res.body && res.body.state) {
                renderRoomQueue(res.body.state);
              } else {
                loadRoomState();
              }
            } else {
              renderRoomModerationControls();
              setRoomPushMessage(
                "err",
                extractErrorMsg(res.body, t("errModSaveFallback", { room: rLabel, status: res.status }))
              );
            }
          })
          .catch(function () {
            roomModBusy = false;
            renderRoomModerationControls();
            setRoomPushMessage("err", t("errModNetwork"));
          });
      }
      if (roomPushBtn) {
        roomPushBtn.addEventListener("click", function () { sendRoomPushNotification(); });
      }
      if (roomPushInput) {
        roomPushInput.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter") {
            ev.preventDefault();
            sendRoomPushNotification();
          }
        });
      }
      if (roomPushBox) {
        var pushPresetBtns = roomPushBox.querySelectorAll(".room-push-chip");
        for (var ppb = 0; ppb < pushPresetBtns.length; ppb++) {
          pushPresetBtns[ppb].addEventListener("click", function () {
            var idx = this.getAttribute("data-push-preset-idx");
            var presetMsg = idx === "0" ? t("roomPushPreset0") : (idx === "1" ? t("roomPushPreset1") : t("roomPushPreset2"));
            if (roomPushInput) {
              roomPushInput.value = presetMsg;
              roomPushInput.focus();
            }
          });
        }
      }
      if (modResetBtn) {
        modResetBtn.addEventListener("click", resetRoomModeration);
      }

      function buildRoomStateFingerprint(data) {
        if (!data || typeof data !== "object") return "";
        var items = Array.isArray(data.items) ? data.items : [];
        var itemSigs = [];
        for (var i = 0; i < items.length; i++) {
          var it = items[i] || {};
          itemSigs.push([
            it.seq !== undefined ? it.seq : i,
            it.slot !== undefined ? it.slot : "",
            it.votes !== undefined ? it.votes : 0,
            it.playNow ? 1 : 0,
            String(it.mediaType || ""),
            String(it.title || it.url || ""),
            it.vocalReduce ? 1 : 0,
            it.pitchSemitones || 0,
            it.playbackSpeed !== undefined ? it.playbackSpeed : 1,
            it.normalizeAudio ? 1 : 0,
            String(it.submittedBy || "")
          ].join(":"));
        }
        return JSON.stringify({
          r: data.revision || 0,
          ds: data.displaySeq || 0,
          ms: data.moderationSeq || 0,
          bs: data.roomBroadcastSeq || 0,
          bt: data.roomBroadcastText || "",
          sd: Boolean(data.roomShutdown),
          sdr: data.roomShutdownReason || "",
          ma: Boolean(data.maintenanceActive),
          mm: data.maintenanceMessage || "",
          pr: Boolean(data.pinProtected || data.pinRequired),
          rl: data.roomLabel || "",
          ho: Boolean(data.hostOnlyControl),
          es: Boolean(data.eventSyncEnabled),
          uq: Boolean(data.upvoteQueueEnabled),
          gm: data.guestMaxItems || 2,
          bm: data.brandingMode || "",
          bl: data.brandingLayout || "",
          bv: data.brandingVersion || "",
          vm: data.venueMode || "",
          ca: data.brandColorA || "",
          cb: data.brandColorB || "",
          et: data.eventTitle || "",
          ek: data.eventTicker || "",
          am: data.autoDjMode || "",
          au: data.autoDjUrl || "",
          at: data.autoDjTitle || "",
          aa: Boolean(data.autoDjActive),
          aet: data.autoDjEffectiveTitle || "",
          vi: data.visualizerMode || "",
          ls: data.lightshowPreset || "",
          st: data.stereoMode || "",
          ap: data.aspectMode || "",
          al: data.ambilightPreset || "",
          gc: data.roomGroupControlMode || "",
          sp: data.roomSpawnProtection || "",
          cbk: data.roomControlBoothLock || "",
          pl: data.roomPanicLockdown || "",
          mdm: data.moderationMatchMode || "",
          rs: Array.isArray(data.roomStaff) ? data.roomStaff.join(",") : "",
          rv: Array.isArray(data.roomVipAutoApprove) ? data.roomVipAutoApprove.join(",") : "",
          rb: Array.isArray(data.roomBlockedUsers) ? data.roomBlockedUsers.join(",") : "",
          wc: Boolean(data.worldConnected),
          items: itemSigs
        });
      }

      function renderRoomQueue(data, opts) {
        var silent = Boolean(opts && opts.silent);
        lastRoomStateData = data;
        lastRoomStateStatus = "loaded";
        lastRoomStateFingerprint = buildRoomStateFingerprint(data);
        clearNode(roomQueueItems);
        activeQueueActionBtns = [];
        var rLabel = formatRoomLabel(getSelectedRoom());
        var items = Array.isArray(data && data.items) ? data.items : [];
        var rev = typeof (data && data.revision) === "number" ? data.revision : 0;
        var pinReq = Boolean(data && (data.pinProtected || data.pinRequired));
        roomPinProtected = pinReq;
        if (!pinReq) {
          activeRoomPin = "";
        }
        pinRequiredNote.classList.toggle("hidden", !pinReq);

        roomHostOnlyControl = Boolean(data && data.hostOnlyControl);
        roomEventSyncEnabled = Boolean(data && data.eventSyncEnabled);
        roomUpvoteQueueEnabled = Boolean(data && data.upvoteQueueEnabled);
        if (roomHostBadge) {
          roomHostBadge.classList.toggle("hidden", !roomHostOnlyControl);
        }
        if (roomEventSyncBadge) {
          roomEventSyncBadge.classList.toggle("hidden", !roomEventSyncEnabled);
        }
        if (roomUpvoteBadge) {
          roomUpvoteBadge.classList.toggle("hidden", !roomUpvoteQueueEnabled);
        }
        if (hostOnlyToggle) {
          hostOnlyToggle.checked = roomHostOnlyControl;
        }
        if (eventSyncToggle) {
          eventSyncToggle.checked = roomEventSyncEnabled;
        }
        if (upvoteQueueToggle) {
          upvoteQueueToggle.checked = roomUpvoteQueueEnabled;
        }
        if (guestMaxInput && (!document.activeElement || document.activeElement !== guestMaxInput)) {
          var gm = Number(data && data.guestMaxItems);
          guestMaxInput.value = String((!isNaN(gm) && gm >= 1 && gm <= 16) ? Math.floor(gm) : 2);
        }

        activeRoomLabel = String((data && data.roomLabel) || "").trim();
        if (roomLabelInput && (!document.activeElement || document.activeElement !== roomLabelInput)) {
          roomLabelInput.value = activeRoomLabel;
        }
        var prevBrandingVersion = roomBrandingVersion;
        roomBrandingMode = normalizeBrandingMode(data && data.brandingMode);
        roomBrandingLayout = normalizeBrandingLayout(data && data.brandingLayout);
        roomBrandingVersion = String((data && data.brandingVersion) || "").trim();
        if (roomBrandingVersion !== prevBrandingVersion) {
          studioSlotBroken = { logo: false, poster: false, banner: false };
        }
        roomHasCustomBranding = Boolean(
          data && (data.hasRoomBranding || (roomBrandingMode === "custom" && roomBrandingVersion))
        );
        if (!silent || !studioThemeTouched) {
          studioVenueMode = normalizeVenueMode(data && data.venueMode);
          studioBrandColorA = normalizeHexColor(data && data.brandColorA);
          studioBrandColorB = normalizeHexColor(data && data.brandColorB);
          studioEventTitle = String((data && data.eventTitle) || "").slice(0, 80);
          studioEventTicker = String((data && data.eventTicker) || "").slice(0, 160);
        }
        roomAutoDjMode = normalizeAutoDjMode(data && data.autoDjMode);
        roomAutoDjUrl = String((data && data.autoDjUrl) || "").trim();
        roomAutoDjTitle = String((data && data.autoDjTitle) || "").trim();
        roomAutoDjActive = Boolean(data && data.autoDjActive);
        roomAutoDjEffectiveTitle = String((data && data.autoDjEffectiveTitle) || "").trim();
        roomDisplayState.visualizerMode = normalizeDisplayEnum("visualizerMode", data && data.visualizerMode);
        roomDisplayState.lightshowPreset = normalizeDisplayEnum("lightshowPreset", data && data.lightshowPreset);
        roomDisplayState.stereoMode = normalizeDisplayEnum("stereoMode", data && data.stereoMode);
        roomDisplayState.aspectMode = normalizeDisplayEnum("aspectMode", data && data.aspectMode);
        roomDisplayState.ambilightPreset = normalizeDisplayEnum("ambilightPreset", data && data.ambilightPreset);
        roomDisplaySeq = (data && typeof data.displaySeq === "number" && isFinite(data.displaySeq))
          ? Math.max(0, Math.floor(data.displaySeq))
          : 0;
        var prevRoomShutdown = roomShutdown;
        roomShutdown = Boolean(data && data.roomShutdown);
        roomShutdownReason = String((data && data.roomShutdownReason) || "").trim().slice(0, 160);
        roomModerationSeq = (data && typeof data.moderationSeq === "number" && isFinite(data.moderationSeq))
          ? Math.max(0, Math.floor(data.moderationSeq))
          : 0;
        roomModMatchMode = String((data && data.moderationMatchMode) || "hash").trim().toLowerCase() === "plain" ? "plain" : "hash";
        roomGroupControlMode = normalizeGroupControlMode(data && data.roomGroupControlMode);
        roomSpawnProtection = normalizeModToggle(data && data.roomSpawnProtection);
        roomControlBoothLock = normalizeModToggle(data && data.roomControlBoothLock);
        roomPanicLockdown = normalizeModToggle(data && data.roomPanicLockdown);
        var modStaffArr = Array.isArray(data && data.roomStaff) ? data.roomStaff : [];
        var modVipArr = Array.isArray(data && data.roomVipAutoApprove) ? data.roomVipAutoApprove : [];
        var modBlockedArr = Array.isArray(data && data.roomBlockedUsers) ? data.roomBlockedUsers : [];
        roomStaffCount = modStaffArr.length;
        roomVipCount = modVipArr.length;
        roomBlockedCount = modBlockedArr.length;
        if (roomModMatchMode === "plain") {
          if (modStaffInput && !modListTouched.staff && (!document.activeElement || document.activeElement !== modStaffInput)) {
            modStaffInput.value = modStaffArr.join("\n");
          }
          if (modVipInput && !modListTouched.vip && (!document.activeElement || document.activeElement !== modVipInput)) {
            modVipInput.value = modVipArr.join("\n");
          }
          if (modBlockedInput && !modListTouched.blocked && (!document.activeElement || document.activeElement !== modBlockedInput)) {
            modBlockedInput.value = modBlockedArr.join("\n");
          }
        }
        roomBroadcastSeq = (data && typeof data.roomBroadcastSeq === "number" && isFinite(data.roomBroadcastSeq))
          ? Math.max(0, Math.floor(data.roomBroadcastSeq))
          : 0;
        roomBroadcastText = String((data && data.roomBroadcastText) || "").trim().slice(0, 120);
        if (lastSeenPushToastSeq < 0) {
          lastSeenPushToastSeq = roomBroadcastSeq;
        } else if (roomBroadcastSeq > lastSeenPushToastSeq && roomBroadcastText) {
          lastSeenPushToastSeq = roomBroadcastSeq;
          showPortalPushToast(roomBroadcastSeq, roomBroadcastText);
        }
        updateRoomLabels();
        renderRoomLivePill(data);
        applyMaintenanceFromPayload(data);
        renderMaintenanceBanner();
        renderRoomShutdownState();
        renderRoomAutoDjState();
        renderRoomBrandingState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
        if (roomShutdown !== prevRoomShutdown) {
          reRenderSearchState();
          if (radioTabLoaded) renderRadioStations();
          renderPersonalLibrary();
          renderItems();
        }
        if (clearRoomBtn) {
          clearRoomBtn.disabled = isRoomControlBlocked() || !items.length;
        }

        var displayRoom = activeRoomLabel ? (rLabel + " (" + activeRoomLabel + ")") : rLabel;
        roomStatusText.textContent = items.length === 1
          ? t("roomStatusCountOne", { room: displayRoom })
          : t("roomStatusCountMany", { room: displayRoom, count: items.length });
        roomRevText.textContent = t("roomRev", { rev: rev });

        if (!items.length) {
          var empty = document.createElement("div");
          empty.className = "empty-state";
          empty.textContent = t("roomQueueEmpty");
          roomQueueItems.appendChild(empty);
          return;
        }

        var shown = items.slice(0, 16);
        var lockedByHostMode = roomHostOnlyControl && getCleanPin().length !== 4;
        shown.forEach(function (it) {
          var row = document.createElement("div");
          row.className = "queue-item";

          var left = document.createElement("span");
          left.className = "queue-item-left";
          if (typeof it.slot === "number") {
            var sp = document.createElement("span");
            sp.className = "pill slot";
            sp.textContent = "#" + it.slot;
            left.appendChild(sp);
          }
          if (it.playNow) {
            var pn = document.createElement("span");
            pn.className = "pill play-now";
            pn.textContent = t("pillPlayNow");
            left.appendChild(pn);
          }
          var tp = document.createElement("span");
          var mt = String(it.mediaType || "video").toLowerCase();
          tp.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
          tp.textContent = mt.toUpperCase();
          left.appendChild(tp);
          if (it.vocalReduce) {
            var vrPill = document.createElement("span");
            vrPill.className = "pill vocal-reduce";
            vrPill.textContent = t("pillVocalReduce");
            left.appendChild(vrPill);
          }
          if (typeof it.pitchSemitones === "number" && it.pitchSemitones !== 0) {
            var pitchPill = document.createElement("span");
            pitchPill.className = "pill dsp-pitch";
            pitchPill.textContent = (it.pitchSemitones > 0 ? "+" : "") + String(it.pitchSemitones) + "st";
            left.appendChild(pitchPill);
          }
          if (typeof it.playbackSpeed === "number" && isFinite(it.playbackSpeed) && Math.abs(it.playbackSpeed - 1) > 0.01) {
            var speedPill = document.createElement("span");
            speedPill.className = "pill dsp-speed";
            speedPill.textContent = String(it.playbackSpeed) + "x";
            left.appendChild(speedPill);
          }
          if (it.normalizeAudio) {
            var normPill = document.createElement("span");
            normPill.className = "pill dsp-norm";
            normPill.textContent = t("pillDspNorm");
            left.appendChild(normPill);
          }
          var singerName = String(it.submittedBy || "").trim();
          if (singerName) {
            var singerPill = document.createElement("span");
            singerPill.className = "pill singer";
            singerPill.textContent = "\uD83C\uDFA4 " + singerName;
            left.appendChild(singerPill);
          }
          left.appendChild(document.createTextNode(it.title || it.url || t("defaultMediaTitle")));
          row.appendChild(left);

          var itemSeq = (typeof it.seq === "number")
            ? it.seq
            : (typeof it.slot === "number" ? it.slot : -1);
          var actWrap = document.createElement("span");
          actWrap.className = "queue-item-actions";

          var curRoomId = getSelectedRoom();
          var votesCount = (typeof it.votes === "number" && isFinite(it.votes)) ? Math.max(0, Math.floor(it.votes)) : 0;
          var isVoted = Boolean(votedSeqsByRoom[curRoomId] && votedSeqsByRoom[curRoomId][itemSeq]);
          var voteBtn = document.createElement("button");
          voteBtn.type = "button";
          voteBtn.className = "sec queue-act-btn upvote-btn" + (isVoted ? " voted" : "");
          voteBtn.setAttribute("data-role", "queue-vote");
          voteBtn.textContent = "\uD83D\uDC4D " + String(votesCount);
          var voteTitle = isVoted ? t("btnUnvoteItemTitle") : t("btnUpvoteItemTitle");
          voteBtn.title = voteTitle;
          voteBtn.setAttribute("aria-label", voteTitle);
          voteBtn.setAttribute("aria-pressed", isVoted ? "true" : "false");
          voteBtn.disabled = isRoomControlBlocked() || itemSeq < 0;
          voteBtn.addEventListener("click", function () {
            if (itemSeq >= 0) toggleItemVote(itemSeq, voteBtn);
          });
          actWrap.appendChild(voteBtn);

          var moveBtn = document.createElement("button");
          moveBtn.type = "button";
          moveBtn.className = "sec queue-act-btn";
          moveBtn.setAttribute("data-role", "queue-move-next");
          moveBtn.textContent = "\u2191";
          moveBtn.title = t("btnPlayNextTitle");
          moveBtn.setAttribute("aria-label", t("btnPlayNextTitle"));
          moveBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode;
          moveBtn.addEventListener("click", function () {
            if (itemSeq >= 0) moveRoomItem(itemSeq, "next", moveBtn);
          });
          actWrap.appendChild(moveBtn);
          activeQueueActionBtns.push({ btn: moveBtn, seq: itemSeq });

          var remBtn = document.createElement("button");
          remBtn.type = "button";
          remBtn.className = "sec danger queue-act-btn";
          remBtn.setAttribute("data-role", "queue-remove");
          remBtn.textContent = "\u2715";
          remBtn.title = t("btnRemoveItemTitle");
          remBtn.setAttribute("aria-label", t("btnRemoveItemTitle"));
          remBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode;
          remBtn.addEventListener("click", function () {
            if (itemSeq >= 0) removeRoomItem(itemSeq, remBtn);
          });
          actWrap.appendChild(remBtn);
          activeQueueActionBtns.push({ btn: remBtn, seq: itemSeq });

          row.appendChild(actWrap);
          roomQueueItems.appendChild(row);
        });
      }

      function reRenderRoomState() {
        var rLabel = formatRoomLabel(getSelectedRoom());
        if (lastRoomStateStatus === "loaded" && lastRoomStateData) {
          renderRoomQueue(lastRoomStateData);
        } else {
          renderRoomLivePill(null);
          renderMaintenanceBanner();
          renderRoomShutdownState();
          renderRoomAutoDjState();
          renderRoomBrandingState();
          renderRoomDisplayControls();
          renderRoomModerationControls();
          if (lastRoomStateStatus === "loading") {
            roomStatusText.textContent = t("roomStatusLoading", { room: rLabel });
          } else if (lastRoomStateStatus === "disabled") {
            roomStatusText.textContent = t("roomStatusDisabled", { room: rLabel });
          } else if (lastRoomStateStatus === "ready") {
            roomStatusText.textContent = t("roomStatusReady", { room: rLabel });
          } else if (lastRoomStateStatus === "unavailable") {
            roomStatusText.textContent = t("roomStatusUnavailable", { room: rLabel });
          } else {
            roomStatusText.textContent = t("roomStatusChecking");
          }
        }
      }

      function loadRoomState(opts) {
        var silent = Boolean(opts && opts.silent);
        if (silent) {
          if (roomPollInFlight) return;
          if (typeof document !== "undefined" && document.hidden) return;
          if (Date.now() - lastRoomFetchAtMs < 2500) return;
        }
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        roomPollInFlight = true;
        lastRoomFetchAtMs = Date.now();
        if (!silent) {
          lastRoomStateStatus = "loading";
          roomStatusText.textContent = t("roomStatusLoading", { room: rLabel });
        }
        fetch("/api/v1/rooms/" + roomId + "/state.json?peek=1", { cache: "no-store" })
          .then(readJsonSafe)
          .then(function (res) {
            roomPollInFlight = false;
            lastRoomFetchAtMs = Date.now();
            if (roomId !== getSelectedRoom()) return;
            if (res.status === 403) {
              roomsEnabled = false;
              roomShutdown = false;
              roomShutdownReason = "";
              lastRoomStateData = null;
              lastRoomStateFingerprint = "";
              lastRoomStateStatus = "disabled";
              roomsDisabledNotice.classList.remove("hidden");
              roomStatusText.textContent = t("roomStatusDisabled", { room: rLabel });
              renderRoomLivePill(null);
              renderRoomShutdownState();
              renderRoomAutoDjState();
              renderRoomBrandingState();
              renderRoomDisplayControls();
              renderRoomModerationControls();
              if (clearRoomBtn) clearRoomBtn.disabled = true;
              clearNode(roomQueueItems);
              return;
            }
            if (res.status >= 200 && res.status < 300) {
              roomsEnabled = true;
              roomsDisabledNotice.classList.add("hidden");
              maintenanceReconnecting = false;
              applyMaintenanceFromPayload(res.body);
              renderMaintenanceBanner();
              var nextFp = buildRoomStateFingerprint(res.body);
              if (silent && lastRoomStateStatus === "loaded" && nextFp === lastRoomStateFingerprint) {
                lastRoomStateData = res.body;
                renderRoomLivePill(res.body);
                return;
              }
              renderRoomQueue(res.body, { silent: silent });
            } else if ((res.status === 502 || res.status === 503) && maintenanceActive) {
              maintenanceReconnecting = true;
              renderMaintenanceBanner();
              if (lastRoomStateStatus === "loaded") return;
            } else if (!silent || lastRoomStateStatus !== "loaded") {
              lastRoomStateData = null;
              lastRoomStateFingerprint = "";
              lastRoomStateStatus = "ready";
              roomStatusText.textContent = t("roomStatusReady", { room: rLabel });
              renderRoomLivePill(null);
              if (clearRoomBtn) clearRoomBtn.disabled = true;
              clearNode(roomQueueItems);
            }
          })
          .catch(function () {
            roomPollInFlight = false;
            if (roomId !== getSelectedRoom()) return;
            if (maintenanceActive) {
              maintenanceReconnecting = true;
              renderMaintenanceBanner();
              if (lastRoomStateStatus === "loaded") return;
            }
            if (silent && lastRoomStateStatus === "loaded") return;
            lastRoomStateData = null;
            lastRoomStateFingerprint = "";
            lastRoomStateStatus = "unavailable";
            roomStatusText.textContent = t("roomStatusUnavailable", { room: rLabel });
            renderRoomLivePill(null);
            if (clearRoomBtn) clearRoomBtn.disabled = true;
          });
      }

      function startRoomLiveSync() {
        if (roomLivePollTimer && typeof clearInterval === "function") {
          clearInterval(roomLivePollTimer);
        }
        if (typeof setInterval === "function") {
          roomLivePollTimer = setInterval(function () {
            loadRoomState({ silent: true });
          }, ROOM_SYNC_POLL_INTERVAL_MS);
        }
        if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
          document.addEventListener("visibilitychange", function () {
            if (!document.hidden) {
              loadRoomState({ silent: true });
            }
          });
        }
        if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
          window.addEventListener("focus", function () {
            loadRoomState({ silent: true });
          });
          window.addEventListener("online", function () {
            loadRoomState({ silent: true });
          });
        }
      }

      function syncCardRoomTitles() {
        var rLabel = formatRoomLabel(getSelectedRoom());
        var playBtns = searchResults.querySelectorAll("button[data-role='play-now-room']");
        for (var p = 0; p < playBtns.length; p++) {
          if (!playBtns[p].disabled) {
            playBtns[p].textContent = t("btnPlayNow");
          }
          playBtns[p].title = t("titlePlayNowInRoom", { room: rLabel });
        }
        var sendBtns = searchResults.querySelectorAll("button[data-role='send-room']");
        for (var i = 0; i < sendBtns.length; i++) {
          if (!sendBtns[i].disabled) {
            sendBtns[i].textContent = t("btnQueue");
          }
          sendBtns[i].title = t("titleQueueInRoom", { room: rLabel });
        }
        var spQueueAllBtns = searchResults.querySelectorAll("button[data-role='spotify-queue-all']");
        for (var s = 0; s < spQueueAllBtns.length; s++) {
          if (!spQueueAllBtns[s].disabled) {
            spQueueAllBtns[s].textContent = t("btnQueueAllInRoom", { room: rLabel });
          }
        }
        for (var pq = 0; pq < activePlaylistQueueAllBtns.length; pq++) {
          if (!activePlaylistQueueAllBtns[pq].disabled) {
            activePlaylistQueueAllBtns[pq].textContent = t("btnQueueAllInRoom", { room: rLabel });
          }
        }
      }

      function applyRoomSelection(nextRoomId) {
        var clamped = Math.max(0, Math.min(MAX_ROOMS - 1, Number(nextRoomId) || 0));
        roomNumberInput.value = String(clamped + 1);
        writeStoredLastRoom(clamped);
        activeRoomPin = "";
        activeRoomLabel = "";
        roomBrandingMode = "global";
        roomBrandingLayout = "single";
        roomBrandingVersion = "";
        roomHasCustomBranding = false;
        studioThemeTouched = false;
        lastRoomStateFingerprint = "";
        lastRoomFetchAtMs = 0;
        studioVenueMode = "default";
        studioBrandColorA = "";
        studioBrandColorB = "";
        studioEventTitle = "";
        studioEventTicker = "";
        if (studioEventTitleInput) studioEventTitleInput.value = "";
        if (studioEventTickerInput) studioEventTickerInput.value = "";
        resetStudioSlotDrafts();
        roomAutoDjMode = "global";
        roomAutoDjUrl = "";
        roomAutoDjTitle = "";
        roomAutoDjActive = false;
        roomAutoDjEffectiveTitle = "";
        roomDisplayState = {
          visualizerMode: "inherit",
          lightshowPreset: "inherit",
          stereoMode: "inherit",
          aspectMode: "inherit",
          ambilightPreset: "inherit"
        };
        roomDisplaySeq = 0;
        roomShutdown = false;
        roomShutdownReason = "";
        roomModerationSeq = 0;
        roomModMatchMode = "hash";
        roomGroupControlMode = "inherit";
        roomSpawnProtection = "inherit";
        roomControlBoothLock = "inherit";
        roomPanicLockdown = "inherit";
        roomStaffCount = 0;
        roomVipCount = 0;
        roomBlockedCount = 0;
        roomBroadcastSeq = 0;
        roomBroadcastText = "";
        lastSeenPushToastSeq = -1;
        if (pushToastTimer) {
          clearTimeout(pushToastTimer);
          pushToastTimer = null;
        }
        if (portalPushToast) portalPushToast.classList.add("hidden");
        modListTouched = { staff: false, vip: false, blocked: false };
        if (modStaffInput) modStaffInput.value = "";
        if (modVipInput) modVipInput.value = "";
        if (modBlockedInput) modBlockedInput.value = "";
        if (modBroadcastInput) modBroadcastInput.value = "";
        if (roomPushInput) roomPushInput.value = "";
        if (roomLabelInput) roomLabelInput.value = "";
        clearRoomBrandingFileInput();
        setRoomBrandingMessage("", "");
        setRoomDisplayMessage("", "");
        setRoomAutoDjMessage("", "");
        setRoomPushMessage("", "");
        setModMessage("", "");
        pinActionMsg.className = "msg hidden";
        pinActionMsg.textContent = "";
        updateRoomLabels();
        renderRoomShutdownState();
        renderRoomAutoDjState();
        renderRoomBrandingState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
        roomBadge.classList.remove("hidden");
        loadRoomState();
        syncCardRoomTitles();
        if (radioTabLoaded) renderRadioStations();
        renderPersonalLibrary();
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
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        var desiredPin = getCleanPin();
        if (desiredPin && desiredPin.length !== 4) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errPinInvalid");
          return;
        }
        setPinBtn.disabled = true;
        setPinBtn.textContent = t("btnSaving");
        pinActionMsg.className = "msg info";
        pinActionMsg.textContent = desiredPin
          ? t("pinSetting", { room: rLabel })
          : t("pinRemoving", { room: rLabel });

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
            setPinBtn.textContent = t("setPinBtn");
            if (res.status >= 200 && res.status < 300) {
              var isActive = Boolean(res.body && res.body.pinProtected);
              roomPinProtected = isActive;
              activeRoomPin = isActive ? desiredPin : "";
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = isActive
                ? t("pinActive")
                : t("pinRemoved");
              pinRequiredNote.classList.toggle("hidden", !isActive);
              renderRoomBrandingState();
              renderRoomDisplayControls();
              renderRoomModerationControls();
              loadRoomState();
            } else {
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errPinSaveFallback", { room: rLabel, status: res.status })
              );
            }
          })
          .catch(function () {
            setPinBtn.disabled = false;
            setPinBtn.textContent = t("setPinBtn");
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errPinNetwork");
          });
      }

      function submitRoomLabel() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        var desiredLabel = ((roomLabelInput && roomLabelInput.value) || "").trim().slice(0, 60);
        if (saveRoomLabelBtn) {
          saveRoomLabelBtn.disabled = true;
          saveRoomLabelBtn.textContent = t("btnSaving");
        }
        pinActionMsg.className = "msg info";
        pinActionMsg.textContent = t("roomLabelSaving", { room: rLabel });

        fetch("/api/v1/rooms/" + roomId + "/meta", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            label: desiredLabel,
            pin: getCleanPin()
          })
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (saveRoomLabelBtn) {
              saveRoomLabelBtn.disabled = false;
              saveRoomLabelBtn.textContent = t("saveRoomLabelBtn");
            }
            if (res.status >= 200 && res.status < 300) {
              activeRoomLabel = String((res.body && res.body.roomLabel) || "").trim();
              if (roomLabelInput) roomLabelInput.value = activeRoomLabel;
              updateRoomLabels();
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = activeRoomLabel
                ? t("roomLabelSaved")
                : t("roomLabelCleared");
              loadRoomState();
            } else {
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errRoomLabelSaveFallback", { room: rLabel, status: res.status })
              );
            }
          })
          .catch(function () {
            if (saveRoomLabelBtn) {
              saveRoomLabelBtn.disabled = false;
              saveRoomLabelBtn.textContent = t("saveRoomLabelBtn");
            }
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errRoomLabelNetwork");
          });
      }

      function clearRoomQueue() {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = t("errRoomShutdown");
          return;
        }
        if (typeof window !== "undefined" && typeof window.confirm === "function") {
          if (!window.confirm(t("confirmClearRoom", { room: rLabel }))) {
            return;
          }
        }
        if (clearRoomBtn) {
          clearRoomBtn.disabled = true;
        }
        pinActionMsg.className = "msg info";
        pinActionMsg.textContent = t("roomClearing", { room: rLabel });

        var pinVal = getCleanPin();
        var delUrl = "/api/v1/rooms/" + roomId + "?pin=" + encodeURIComponent(pinVal);
        fetch(delUrl, { method: "DELETE" })
          .then(readJsonSafe)
          .then(function (res) {
            if (res.status >= 200 && res.status < 300) {
              var clearedNum = (res.body && typeof res.body.cleared === "number") ? res.body.cleared : 0;
              pinActionMsg.className = "msg ok";
              pinActionMsg.textContent = t("msgRoomCleared", { room: rLabel, count: clearedNum });
              loadRoomState();
            } else {
              if (clearRoomBtn) {
                var curCount = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
                clearRoomBtn.disabled = !roomsEnabled || !curCount;
              }
              pinActionMsg.className = "msg err";
              pinActionMsg.textContent = extractErrorMsg(
                res.body,
                t("errRoomClearFallback", { room: rLabel, status: res.status })
              );
            }
          })
          .catch(function () {
            if (clearRoomBtn) {
              var curCount = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
              clearRoomBtn.disabled = !roomsEnabled || !curCount;
            }
            pinActionMsg.className = "msg err";
            pinActionMsg.textContent = t("errRoomClearNetwork");
          });
      }

      setPinBtn.addEventListener("click", submitRoomPin);
      if (saveRoomLabelBtn) saveRoomLabelBtn.addEventListener("click", submitRoomLabel);
      if (saveHostPolicyBtn) saveHostPolicyBtn.addEventListener("click", submitHostPolicy);
      if (clearRoomBtn) clearRoomBtn.addEventListener("click", clearRoomQueue);
      refreshRoomBtn.addEventListener("click", loadRoomState);

      function filterParams(filterName) {
        if (filterName === "movies") return { source: "all", mediaType: "movie" };
        if (filterName === "series") return { source: "all", mediaType: "episode" };
        if (filterName === "music") return { source: "all", mediaType: "audio" };
        if (filterName === "youtube") return { source: "youtube", mediaType: "all" };
        if (filterName === "twitch") return { source: "twitch", mediaType: "all" };
        if (filterName === "soundcloud") return { source: "soundcloud", mediaType: "all" };
        if (filterName === "karaoke") return { source: "karaoke", mediaType: "all" };
        if (filterName === "karamoe") return { source: "karamoe", mediaType: "all" };
        if (filterName === "radio") return { source: "radio", mediaType: "all" };
        return { source: "all", mediaType: "all" };
      }

      function shouldApplyVocalReduce(entry, normalizedType) {
        if (!vocalReductionAvailable || !vocalReduceToggle || !vocalReduceToggle.checked) {
          return false;
        }
        if (normalizedType === "live") return false;
        return normalizedType === "audio"
          || Boolean(entry && entry.isKaraoke)
          || activeFilter === "karaoke"
          || activeFilter === "karamoe"
          || activeFilter === "music"
          || activeFilter === "soundcloud";
      }

      function applyDspOptionsToPayload(payload, normalizedType) {
        if (!audioDspAvailable || normalizedType === "live") return;
        if (dspPitchSelect) {
          var pitchNum = parseInt(dspPitchSelect.value, 10);
          if (!isNaN(pitchNum) && pitchNum >= -4 && pitchNum <= 4 && pitchNum !== 0) {
            payload.pitchSemitones = pitchNum;
          }
        }
        if (dspSpeedSelect) {
          var speedNum = parseFloat(dspSpeedSelect.value);
          if (speedNum === 0.75 || speedNum === 1.25 || speedNum === 1.5) {
            payload.playbackSpeed = speedNum;
          }
        }
        if (dspNormalizeToggle && dspNormalizeToggle.checked) {
          payload.normalizeAudio = true;
        }
      }

      function sendToRoom(entry, triggerBtn, feedbackEl, playNow) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        var outEl = feedbackEl || remoteMsg;
        var immediate = Boolean(playNow);
        if (!roomsEnabled) {
          outEl.className = "msg err";
          outEl.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          outEl.className = "msg err";
          outEl.textContent = t("errRoomShutdown");
          return;
        }
        var targetUrl = String(entry.url || "").trim();
        if (!targetUrl) {
          outEl.className = "msg err";
          outEl.textContent = t("errNoPlayableUrl");
          return;
        }

        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = immediate ? t("btnStarting") : t("btnSending");
        }
        outEl.className = "msg info";
        outEl.textContent = immediate
          ? t("msgStartingNow", { room: rLabel })
          : t("msgAddingToQueue", { room: rLabel });

        var rawThumb = String(entry.thumbnailUrl || "").trim();
        var safeRemoteThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";

        var normMt = normalizeMediaType(entry.mediaType);
        var payload = {
          url: targetUrl,
          title: String(entry.title || "").slice(0, 160),
          artist: String(entry.artist || "").slice(0, 120),
          mediaType: normMt,
          pin: getCleanPin(),
          duration: Number(entry.duration || 0) || 0,
          thumbnailUrl: safeRemoteThumb,
          submittedBy: getActiveSubmittedBy(),
          sourceId: String(entry.sourceId || "").slice(0, 64),
          jellyfinItemId: String(entry.jellyfinItemId || "").slice(0, 128),
          playNow: immediate
        };
        if (shouldApplyVocalReduce(entry, normMt)) {
          payload.vocalReduce = true;
        }
        applyDspOptionsToPayload(payload, normMt);

        function restoreTriggerBtn() {
          if (!triggerBtn) return;
          triggerBtn.disabled = false;
          var curRoomLabel = formatRoomLabel(getSelectedRoom());
          var role = triggerBtn.getAttribute ? triggerBtn.getAttribute("data-role") : "";
          if (triggerBtn === directPlayNowBtn || triggerBtn === sharedPlayNowBtn) {
            triggerBtn.textContent = t("btnPlayNowInRoom", { room: curRoomLabel });
          } else if (triggerBtn === sharedQueueBtn) {
            triggerBtn.textContent = t("btnQueueInRoom", { room: curRoomLabel });
          } else if (role === "live-send-room") {
            triggerBtn.textContent = t("btnSendLiveToRoom", { room: curRoomLabel });
          } else if (role === "catalog-play-now") {
            triggerBtn.textContent = t("btnPlayNowRoomShort", { room: curRoomLabel });
          } else if (role === "radio-play-now") {
            triggerBtn.textContent = "\u25b6 " + t("btnPlayNow");
          } else {
            triggerBtn.textContent = immediate ? t("btnPlayNow") : t("btnQueue");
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
                ? t("slotSuffix", { slot: res.body.slot })
                : "";
              outEl.textContent = immediate
                ? t("msgStartedNow", { room: rLabel, slot: slotInfo })
                : t("msgQueued", { room: rLabel, slot: slotInfo });
              if (triggerBtn) {
                triggerBtn.textContent = immediate ? t("btnStartedOk") : t("btnQueuedOk");
                setTimeout(restoreTriggerBtn, 1600);
              }
              recordHistoryEntry({
                url: targetUrl,
                title: String((res.body && res.body.item && res.body.item.title) || entry.title || targetUrl),
                artist: String((res.body && res.body.item && res.body.item.artist) || entry.artist || ""),
                mediaType: normMt,
                duration: Number(entry.duration || 0) || 0,
                thumbnailUrl: safeRemoteThumb
              });
              loadRoomState();
            } else {
              restoreTriggerBtn();
              outEl.className = "msg err";
              outEl.textContent = extractErrorMsg(
                res.body,
                t("errSendRoomFallback", { room: rLabel, status: res.status })
              );
            }
          })
          .catch(function () {
            restoreTriggerBtn();
            outEl.className = "msg err";
            outEl.textContent = t("errSendRoomNetwork", { room: rLabel });
          });
      }

      function addSearchEntryToCatalog(entry, triggerBtn) {
        var targetUrl = String(entry.url || "").trim();
        if (!targetUrl) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errCatalogNoUrl");
          return;
        }
        var passcodeEl = document.getElementById("subPasscode");
        if (communityPasscodeRequired && !(passcodeEl.value || "").trim()) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errCatalogPasscodeFirst");
          return;
        }

        function restoreCatalogBtn() {
          if (!triggerBtn) return;
          triggerBtn.disabled = false;
          triggerBtn.textContent = triggerBtn === directAddCatalogBtn
            ? t("btnAddCatalog")
            : t("btnGlobalCatalog");
        }

        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = t("btnSaving");
        }
        remoteMsg.className = "msg info";
        remoteMsg.textContent = t("msgAddingCatalog");

        var payload = {
          url: targetUrl,
          title: String(entry.title || "").slice(0, 120),
          artist: String(entry.artist || "").slice(0, 80),
          mediaType: normalizeMediaType(entry.mediaType),
          submittedBy: getActiveSubmittedBy(),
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
                ? t("slotSuffix", { slot: res.body.slot })
                : "";
              remoteMsg.className = "msg ok";
              remoteMsg.textContent = t("msgAddedCatalog", { slot: slotTxt });
              if (triggerBtn) {
                triggerBtn.textContent = t("btnInCatalogOk");
                setTimeout(restoreCatalogBtn, 1600);
              }
              loadCommunity();
              loadHealth();
            } else {
              restoreCatalogBtn();
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, t("errAddCatalogFallback"));
            }
          })
          .catch(function () {
            restoreCatalogBtn();
            remoteMsg.className = "msg err";
            remoteMsg.textContent = t("errAddCatalogNetwork");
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
        return sn > 0 ? t("seasonLabel", { n: sn }) : t("seasonSpecials");
      }

      function formatSeriesCountSummary(seasonCount, episodeCount) {
        var sc = Math.max(1, Number(seasonCount) || 1);
        var ec = Math.max(0, Number(episodeCount) || 0);
        var sLbl = sc === 1 ? t("seasonCountOne") : t("seasonCountMany", { n: sc });
        var eLbl = ec === 1 ? t("episodeCountOne") : t("episodeCountMany", { n: ec });
        return sLbl + " \u00b7 " + eLbl;
      }

      function stripEpisodeTitlePrefix(fullTitle, seriesName) {
        var txt = String(fullTitle || "").trim();
        if (!txt) return t("defaultEpisodeTitle");
        var m = /\bS\d{1,2}E\d{1,3}\b\s*[-\u2013\u2014:]?\s*(.*)$/i.exec(txt);
        if (m && m[1] && m[1].trim()) {
          return m[1].trim();
        }
        var sn = String(seriesName || "").trim();
        if (sn && txt.toLowerCase().indexOf(sn.toLowerCase()) === 0) {
          var rest = txt.slice(sn.length).replace(/^[\s\-\u2013\u2014:]+/, "").trim();
          if (rest) return rest;
        }
        return txt;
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

        var fullTitle = String(ep.title || ep.url || t("defaultEpisodeTitle"));
        var displayTitle = code ? stripEpisodeTitlePrefix(fullTitle, seriesName) : fullTitle;
        titleLine.title = fullTitle;
        titleLine.appendChild(document.createTextNode(displayTitle));
        var epTestPill = buildSourceTestPillElement(ep);
        if (epTestPill) {
          titleLine.appendChild(document.createTextNode(" "));
          titleLine.appendChild(epTestPill);
        }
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
        playBtn.textContent = t("btnPlayNow");
        playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
        playBtn.disabled = isRoomControlBlocked();
        playBtn.addEventListener("click", function () {
          sendToRoom(epEntry, playBtn, remoteMsg, true);
        });
        actions.appendChild(playBtn);

        var queueBtn = document.createElement("button");
        queueBtn.type = "button";
        queueBtn.className = "primary sm";
        queueBtn.setAttribute("data-role", "send-room");
        queueBtn.textContent = t("btnQueue");
        queueBtn.title = t("titleQueueInRoom", { room: rLabel });
        queueBtn.disabled = isRoomControlBlocked();
        queueBtn.addEventListener("click", function () {
          sendToRoom(epEntry, queueBtn, remoteMsg, false);
        });
        actions.appendChild(queueBtn);

        row.appendChild(actions);
        return row;
      }

      function buildSeriesCardElement(seriesObj, autoExpand, lazyBody) {
        var seriesName = String(seriesObj.name || t("defaultSeriesName"));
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
        thumbBox.className = "result-thumb thumb-series";
        var seriesBadgeTxt = t("pillSeries");
        if (isSafeImageUrl(coverThumb)) {
          var img = document.createElement("img");
          img.src = coverThumb;
          img.alt = "";
          img.loading = "lazy";
          img.referrerPolicy = "no-referrer";
          img.addEventListener("error", function () {
            clearNode(thumbBox);
            thumbBox.textContent = t("pillSeries");
          });
          thumbBox.appendChild(img);
        } else {
          thumbBox.textContent = seriesBadgeTxt;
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
        sPill.textContent = seriesBadgeTxt;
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

        var SERIES_EP_PAGE_SIZE = 60;
        var bodyRendered = false;

        function ensureSeriesBodyRendered() {
          if (bodyRendered) return;
          bodyRendered = true;
          var epListEl = document.createElement("div");
          epListEl.className = "episode-list";
          var selectedSeason = "all";
          var visibleEpLimit = SERIES_EP_PAGE_SIZE;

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
            var shownLimit = Math.min(listToShow.length, visibleEpLimit);
            for (var j = 0; j < shownLimit; j++) {
              epListEl.appendChild(buildEpisodeRowElement(listToShow[j], seriesName));
            }
            if (listToShow.length > shownLimit) {
              epListEl.appendChild(
                createLoadMoreWrap(listToShow.length - shownLimit, function () {
                  visibleEpLimit += SERIES_EP_PAGE_SIZE;
                  renderEpisodesForSeason();
                }, "series-ep-load-more")
              );
            }
          }

          if (normalizedSeasons.length > 1) {
            var seasonTabs = document.createElement("div");
            seasonTabs.className = "season-tabs";
            seasonTabs.setAttribute("role", "group");
            seasonTabs.setAttribute("aria-label", t("seasonsAria"));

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
            allBtn.className = "season-pill active";
            allBtn.setAttribute("data-season-num", "all");
            allBtn.setAttribute("aria-pressed", "true");
            allBtn.textContent = t("seasonAll");
            allBtn.addEventListener("click", function () {
              selectedSeason = "all";
              visibleEpLimit = SERIES_EP_PAGE_SIZE;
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
                  visibleEpLimit = SERIES_EP_PAGE_SIZE;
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
        }

        if (autoExpand || !lazyBody) {
          ensureSeriesBodyRendered();
        }
        card.appendChild(bodyWrap);

        var isExpanded = Boolean(autoExpand);
        headBtn.addEventListener("click", function () {
          isExpanded = !isExpanded;
          if (isExpanded) {
            ensureSeriesBodyRendered();
          }
          headBtn.setAttribute("aria-expanded", isExpanded ? "true" : "false");
          bodyWrap.classList.toggle("hidden", !isExpanded);
          chevron.textContent = isExpanded ? "\u25be" : "\u25b8";
        });

        return card;
      }

      function renderLoadingSkeleton() {
        clearNode(searchResults);
        for (var k = 0; k < 3; k++) {
          var sk = document.createElement("div");
          sk.className = "skeleton-card";
          sk.setAttribute("aria-hidden", "true");
          var skThumb = document.createElement("div");
          skThumb.className = "skel-box skel-thumb";
          var skLines = document.createElement("div");
          skLines.className = "skel-lines";
          var skL1 = document.createElement("div");
          skL1.className = "skel-box skel-line";
          var skL2 = document.createElement("div");
          skL2.className = "skel-box skel-line short";
          skLines.appendChild(skL1);
          skLines.appendChild(skL2);
          sk.appendChild(skThumb);
          sk.appendChild(skLines);
          searchResults.appendChild(sk);
        }
      }

      var SERIES_PAGE_SIZE = 30;

      function renderSeriesCards(seriesList, queryText) {
        lastSearchState = { mode: "series", items: [], series: seriesList, spotify: null, playlist: null, query: queryText || "" };
        clearNode(searchResults);
        activeSearchFavBtns = [];
        activePlaylistQueueAllBtns = [];
        if (!seriesList.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = queryText
            ? t("seriesEmptyQuery", { query: queryText })
            : t("seriesEmptyAll");
          searchResults.appendChild(empty);
          return;
        }
        var autoExpand = seriesList.length === 1;
        var lazyBody = seriesList.length > 12;
        var visibleSeriesLimit = SERIES_PAGE_SIZE;

        function renderSeriesPage() {
          clearNode(searchResults);
          var limit = Math.min(seriesList.length, visibleSeriesLimit);
          for (var i = 0; i < limit; i++) {
            searchResults.appendChild(buildSeriesCardElement(seriesList[i], autoExpand, lazyBody));
          }
          if (seriesList.length > limit) {
            searchResults.appendChild(
              createLoadMoreWrap(seriesList.length - limit, function () {
                visibleSeriesLimit += SERIES_PAGE_SIZE;
                renderSeriesPage();
              }, "series-load-more")
            );
          }
        }
        renderSeriesPage();
      }

      function buildSourceTestPillElement(raw) {
        if (!raw || !raw.validationStatus) return null;
        var st = String(raw.validationStatus).toLowerCase();
        var cls = "pill source-test ";
        var label = "";
        if (st === "passed") {
          cls += "source-test-passed";
          label = "Passed Source Testing";
        } else if (st === "failed") {
          cls += "source-test-failed";
          label = "Failed Source Testing";
        } else if (st === "waiting") {
          cls += "source-test-waiting";
          label = "Waiting for Source Testing";
        } else {
          return null;
        }
        var pill = document.createElement("span");
        pill.className = cls;
        pill.textContent = label;
        var tip = label;
        var codecs = [];
        if (raw.validationVideoCodec) codecs.push(String(raw.validationVideoCodec));
        if (raw.validationAudioCodec) codecs.push(String(raw.validationAudioCodec));
        if (codecs.length) {
          tip += " (" + codecs.join(" / ") + ")";
        }
        if (st === "failed" && raw.validationReason) {
          tip += ": " + String(raw.validationReason);
        }
        pill.title = tip;
        return pill;
      }

      function buildFlatResultCardElement(raw, rLabel, feedbackEl) {
        var cardFeedbackEl = feedbackEl || remoteMsg;
        var itemUrl = raw.url || raw.streamUrl || raw.sourceUrl || "";
        var itemTitle = raw.title || raw.name || itemUrl || t("defaultUnknownTitle");
        var itemSub = raw.subtitle || raw.artist || raw.channel || raw.seriesName || "";
        var itemType = String(raw.mediaType || "video").toLowerCase();
        var displayType = String(raw.itemType || raw.mediaType || "video").toLowerCase();
        var itemSource = String(raw.source || "").toLowerCase();
        var sourceLabel = String(raw.sourceName || raw.source || "").trim();
        var itemThumb = raw.thumbnailUrl || raw.thumbUrl || raw.thumbnail || raw.imageUrl || "";
        var itemDuration = Number(raw.duration || 0) || 0;

        var card = document.createElement("article");
        card.className = "result-card";

        var isKaraokeItem = itemSource === "karaoke" || Boolean(raw.isKaraoke) || activeFilter === "karaoke";
        var thumbBox = document.createElement("div");
        var thumbVariant = itemSource === "radio"
          ? " thumb-radio"
          : (itemSource === "soundcloud"
            ? " thumb-soundcloud"
            : (itemSource === "spotify"
              ? " thumb-spotify"
              : (isKaraokeItem
                ? " thumb-karaoke"
                : (itemType === "audio"
                  ? " thumb-audio"
                  : (itemSource === "twitch" ? " thumb-twitch" : (itemSource === "youtube" ? " thumb-youtube" : ""))))));
        thumbBox.className = "result-thumb" + thumbVariant;
        var fallbackLabel = itemSource === "radio"
          ? "RADIO"
          : (itemSource === "soundcloud"
            ? "SOUNDCLOUD"
            : (itemSource === "spotify"
              ? "SPOTIFY"
              : (isKaraokeItem
                ? "KARAOKE"
                : (itemType === "audio"
                  ? "AUDIO"
                  : (itemSource === "twitch" ? "TWITCH" : (itemSource === "youtube" ? "YOUTUBE" : "VIDEO"))))));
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
            itemSource === "radio"
              ? "radio"
              : (itemSource === "youtube"
                ? "youtube"
                : (itemSource === "twitch"
                  ? "twitch"
                  : (itemSource === "soundcloud"
                    ? "soundcloud"
                    : (itemSource === "spotify"
                      ? "spotify"
                      : (itemSource === "karaoke"
                        ? "karaoke"
                        : (itemSource === "jellyfin" ? "jellyfin" : ""))))))
          );
          srcPill.textContent = sourceLabel.toUpperCase();
          badges.appendChild(srcPill);
        }

        if (isKaraokeItem && sourceLabel.toLowerCase() !== "karaoke") {
          var karPill = document.createElement("span");
          karPill.className = "pill karaoke";
          karPill.textContent = "KARAOKE";
          badges.appendChild(karPill);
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

        var sourceTestPill = buildSourceTestPillElement(raw);
        if (sourceTestPill) {
          badges.appendChild(sourceTestPill);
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
          jellyfinItemId: raw.jellyfinItemId || "",
          isKaraoke: isKaraokeItem
        };

        var playNowBtn = document.createElement("button");
        playNowBtn.type = "button";
        playNowBtn.className = "play-now sm";
        playNowBtn.setAttribute("data-role", "play-now-room");
        playNowBtn.textContent = t("btnPlayNow");
        playNowBtn.title = t("titlePlayNowInRoom", { room: rLabel });
        playNowBtn.disabled = isRoomControlBlocked();
        playNowBtn.addEventListener("click", function () {
          sendToRoom(entryObj, playNowBtn, cardFeedbackEl, true);
        });
        actions.appendChild(playNowBtn);

        var sendBtn = document.createElement("button");
        sendBtn.type = "button";
        sendBtn.className = "primary sm";
        sendBtn.setAttribute("data-role", "send-room");
        sendBtn.textContent = t("btnQueue");
        sendBtn.title = t("titleQueueInRoom", { room: rLabel });
        sendBtn.disabled = isRoomControlBlocked();
        sendBtn.addEventListener("click", function () {
          sendToRoom(entryObj, sendBtn, cardFeedbackEl, false);
        });
        actions.appendChild(sendBtn);

        var subActRow = document.createElement("div");
        subActRow.className = "result-actions-subrow";

        var catBtn = document.createElement("button");
        catBtn.type = "button";
        catBtn.className = "sec sm";
        catBtn.textContent = t("btnGlobalCatalog");
        catBtn.addEventListener("click", function () {
          addSearchEntryToCatalog(entryObj, catBtn);
        });
        subActRow.appendChild(catBtn);

        subActRow.appendChild(createFavoriteToggleButton(entryObj, "search"));
        actions.appendChild(subActRow);

        card.appendChild(actions);
        return card;
      }

      function renderSearchResults(items, queryText) {
        lastSearchState = { mode: "flat", items: items, series: [], spotify: null, playlist: null, query: queryText || "" };
        clearNode(searchResults);
        activeSearchFavBtns = [];
        activePlaylistQueueAllBtns = [];
        if (!items.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = queryText
            ? t("searchEmptyQuery", { query: queryText })
            : t("searchEmptyHint");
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
              title: raw.title || raw.name || raw.url || t("defaultEpisodeTitle"),
              subtitle: raw.subtitle || "",
              artist: raw.artist || rawSeries,
              duration: Number(raw.duration || 0) || 0,
              mediaType: String(raw.mediaType || "video").toLowerCase(),
              seasonNumber: rawSeason,
              episodeNumber: rawEp,
              url: raw.url || raw.streamUrl || raw.sourceUrl || "",
              thumbnailUrl: epThumb,
              sourceId: raw.sourceId || "",
              jellyfinItemId: raw.jellyfinItemId || "",
              validationStatus: raw.validationStatus || "",
              validationCheckedAt: Number(raw.validationCheckedAt || 0) || 0,
              validationHasVideo: raw.validationHasVideo,
              validationHasAudio: raw.validationHasAudio,
              validationVideoCodec: raw.validationVideoCodec || "",
              validationAudioCodec: raw.validationAudioCodec || "",
              validationReason: raw.validationReason || ""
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
                autoExpandSingleSeries,
                entries.length > 12
              )
            );
          } else {
            searchResults.appendChild(buildFlatResultCardElement(entry.raw, rLabel));
          }
        }
      }

      function queueAllSpotifyTracks(tracks, triggerBtn) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errRoomShutdown");
          return;
        }
        var playable = [];
        for (var i = 0; i < tracks.length; i++) {
          var tr = tracks[i];
          var u = String((tr && (tr.matchedUrl || tr.spotifyUrl)) || "").trim();
          if (u) playable.push({ track: tr, url: u });
        }
        if (!playable.length) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errSpotifyQueueAllNone");
          return;
        }
        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = t("btnSending");
        }
        var pinVal = getCleanPin();
        var singerVal = getActiveSubmittedBy();
        var queuedCount = 0;
        var idx = 0;

        function finishQueueAll(hadErrorMsg) {
          if (triggerBtn) {
            triggerBtn.disabled = false;
            triggerBtn.textContent = t("btnQueueAllInRoom", { room: formatRoomLabel(getSelectedRoom()) });
          }
          if (queuedCount > 0) {
            remoteMsg.className = "msg ok";
            remoteMsg.textContent = t("msgSpotifyQueuedAll", { count: queuedCount, room: rLabel });
            loadRoomState();
          } else if (hadErrorMsg) {
            remoteMsg.className = "msg err";
            remoteMsg.textContent = hadErrorMsg;
          }
        }

        function nextStep() {
          if (idx >= playable.length) {
            finishQueueAll("");
            return;
          }
          var cur = playable[idx];
          idx += 1;
          remoteMsg.className = "msg info";
          remoteMsg.textContent = t("msgSpotifyQueueingAll", { done: idx, total: playable.length });
          var rawThumb = String(cur.track.thumbnailUrl || "").trim();
          var safeThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";
          var trMt = normalizeMediaType(cur.track.mediaType || "audio");
          var payload = {
            url: cur.url,
            title: String(cur.track.title || "").slice(0, 160),
            artist: String(cur.track.artist || "").slice(0, 120),
            mediaType: trMt,
            pin: pinVal,
            duration: Number(cur.track.duration || 0) || 0,
            thumbnailUrl: safeThumb,
            submittedBy: singerVal,
            sourceId: "",
            jellyfinItemId: "",
            playNow: false
          };
          if (shouldApplyVocalReduce(cur.track, trMt)) {
            payload.vocalReduce = true;
          }
          applyDspOptionsToPayload(payload, trMt);
          fetch("/api/v1/rooms/" + roomId + "/enqueue", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          })
            .then(readJsonSafe)
            .then(function (res) {
              if (res.status >= 200 && res.status < 300) {
                queuedCount += 1;
                nextStep();
              } else if (res.status === 403 || res.status === 429) {
                finishQueueAll(
                  extractErrorMsg(res.body, t("errSendRoomFallback", { room: rLabel, status: res.status }))
                );
              } else {
                nextStep();
              }
            })
            .catch(function () {
              finishQueueAll(t("errSendRoomNetwork", { room: rLabel }));
            });
        }
        nextStep();
      }

      function renderSpotifyImport(spotifyData, rawUrl) {
        lastSearchState = { mode: "spotify", items: [], series: [], spotify: spotifyData, playlist: null, query: rawUrl || "" };
        clearNode(searchResults);
        activeSearchFavBtns = [];
        activePlaylistQueueAllBtns = [];
        var tracks = Array.isArray(spotifyData && spotifyData.tracks) ? spotifyData.tracks : [];
        var rLabel = formatRoomLabel(getSelectedRoom());
        var kindStr = String((spotifyData && spotifyData.kind) || "track").toLowerCase();

        var hdr = document.createElement("article");
        hdr.className = "spotify-header-card";

        var thumbBox = document.createElement("div");
        thumbBox.className = "result-thumb thumb-spotify";
        var hdrThumb = String((spotifyData && spotifyData.thumbnailUrl) || "");
        if (isSafeImageUrl(hdrThumb)) {
          var img = document.createElement("img");
          img.src = hdrThumb;
          img.alt = "";
          img.loading = "lazy";
          img.referrerPolicy = "no-referrer";
          img.addEventListener("error", function () {
            clearNode(thumbBox);
            thumbBox.textContent = "SPOTIFY";
          });
          thumbBox.appendChild(img);
        } else {
          thumbBox.textContent = "SPOTIFY";
        }
        hdr.appendChild(thumbBox);

        var body = document.createElement("div");
        body.className = "result-body";

        var titleEl = document.createElement("div");
        titleEl.className = "result-title";
        titleEl.textContent = String((spotifyData && spotifyData.title) || t("defaultUnknownTitle"));
        body.appendChild(titleEl);

        if (spotifyData && spotifyData.artist) {
          var subEl = document.createElement("div");
          subEl.className = "result-sub";
          subEl.textContent = String(spotifyData.artist);
          body.appendChild(subEl);
        }

        var badges = document.createElement("div");
        badges.className = "result-badges";
        var spPill = document.createElement("span");
        spPill.className = "pill spotify";
        spPill.textContent = "SPOTIFY " + kindStr.toUpperCase();
        badges.appendChild(spPill);

        var cntPill = document.createElement("span");
        cntPill.className = "pill duration";
        cntPill.textContent = tracks.length === 1
          ? t("spotifyTrackCountOne")
          : t("spotifyTrackCountMany", { count: tracks.length });
        badges.appendChild(cntPill);
        body.appendChild(badges);
        hdr.appendChild(body);

        if (kindStr === "playlist" || kindStr === "album" || tracks.length > 1) {
          var hdrActions = document.createElement("div");
          hdrActions.className = "result-actions";
          var queueAllBtn = document.createElement("button");
          queueAllBtn.type = "button";
          queueAllBtn.className = "play-now sm";
          queueAllBtn.setAttribute("data-role", "spotify-queue-all");
          queueAllBtn.textContent = t("btnQueueAllInRoom", { room: rLabel });
          queueAllBtn.disabled = isRoomControlBlocked();
          queueAllBtn.addEventListener("click", function () {
            queueAllSpotifyTracks(tracks, queueAllBtn);
          });
          hdrActions.appendChild(queueAllBtn);
          hdr.appendChild(hdrActions);
        }

        searchResults.appendChild(hdr);

        if (!tracks.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = t("spotifyEmptyTracks");
          searchResults.appendChild(empty);
          return;
        }

        for (var i = 0; i < tracks.length; i++) {
          (function (tr) {
            var matchedUrl = String(tr.matchedUrl || "").trim();
            var fallbackUrl = matchedUrl || String(tr.spotifyUrl || "").trim();
            var matchSrc = String(tr.matchSource || "").toLowerCase();
            var trThumb = String(tr.thumbnailUrl || hdrThumb || "");
            var trTitle = String(tr.title || t("defaultUnknownTitle"));
            var trArtist = String(tr.artist || "");
            var trDur = Number(tr.duration || 0) || 0;
            var trMediaType = normalizeMediaType(tr.mediaType || "audio");

            var card = document.createElement("article");
            card.className = "result-card";

            var tb = document.createElement("div");
            tb.className = "result-thumb thumb-spotify";
            if (isSafeImageUrl(trThumb)) {
              var tImg = document.createElement("img");
              tImg.src = trThumb;
              tImg.alt = "";
              tImg.loading = "lazy";
              tImg.referrerPolicy = "no-referrer";
              tImg.addEventListener("error", function () {
                clearNode(tb);
                tb.textContent = "SPOTIFY";
              });
              tb.appendChild(tImg);
            } else {
              tb.textContent = "SPOTIFY";
            }
            card.appendChild(tb);

            var tbBody = document.createElement("div");
            tbBody.className = "result-body";

            var tTitleEl = document.createElement("div");
            tTitleEl.className = "result-title";
            tTitleEl.textContent = trTitle;
            tbBody.appendChild(tTitleEl);

            if (trArtist) {
              var tSubEl = document.createElement("div");
              tSubEl.className = "result-sub";
              tSubEl.textContent = trArtist;
              tbBody.appendChild(tSubEl);
            }

            var tBadges = document.createElement("div");
            tBadges.className = "result-badges";

            var sPill = document.createElement("span");
            sPill.className = "pill spotify";
            sPill.textContent = "SPOTIFY";
            tBadges.appendChild(sPill);

            if (matchedUrl && matchSrc) {
              var mPill = document.createElement("span");
              mPill.className = "pill " + (
                matchSrc === "youtube" ? "youtube" : (matchSrc === "soundcloud" ? "soundcloud" : "")
              );
              mPill.textContent = matchSrc.toUpperCase();
              tBadges.appendChild(mPill);
            } else if (!matchedUrl) {
              var noPill = document.createElement("span");
              noPill.className = "pill";
              noPill.textContent = t("spotifyNoMatch");
              tBadges.appendChild(noPill);
            }

            var aPill = document.createElement("span");
            aPill.className = "pill " + (trMediaType === "audio" ? "audio" : "");
            aPill.textContent = trMediaType.toUpperCase();
            tBadges.appendChild(aPill);

            var dStr = formatDuration(trDur);
            if (dStr) {
              var dPill = document.createElement("span");
              dPill.className = "pill duration";
              dPill.textContent = dStr;
              tBadges.appendChild(dPill);
            }

            tbBody.appendChild(tBadges);
            card.appendChild(tbBody);

            var actions = document.createElement("div");
            actions.className = "result-actions";

            var entryObj = {
              url: fallbackUrl,
              title: trTitle,
              artist: trArtist,
              mediaType: trMediaType,
              duration: trDur,
              thumbnailUrl: trThumb,
              sourceId: "",
              jellyfinItemId: ""
            };

            var playBtn = document.createElement("button");
            playBtn.type = "button";
            playBtn.className = "play-now sm";
            playBtn.setAttribute("data-role", "play-now-room");
            playBtn.textContent = t("btnPlayNow");
            playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
            playBtn.disabled = !fallbackUrl || isRoomControlBlocked();
            playBtn.addEventListener("click", function () {
              sendToRoom(entryObj, playBtn, remoteMsg, true);
            });
            actions.appendChild(playBtn);

            var qBtn = document.createElement("button");
            qBtn.type = "button";
            qBtn.className = "primary sm";
            qBtn.setAttribute("data-role", "send-room");
            qBtn.textContent = t("btnQueue");
            qBtn.title = t("titleQueueInRoom", { room: rLabel });
            qBtn.disabled = !fallbackUrl || isRoomControlBlocked();
            qBtn.addEventListener("click", function () {
              sendToRoom(entryObj, qBtn, remoteMsg, false);
            });
            actions.appendChild(qBtn);

            var spSubRow = document.createElement("div");
            spSubRow.className = "result-actions-subrow";

            var cBtn = document.createElement("button");
            cBtn.type = "button";
            cBtn.className = "sec sm";
            cBtn.textContent = t("btnGlobalCatalog");
            cBtn.disabled = !fallbackUrl;
            cBtn.addEventListener("click", function () {
              addSearchEntryToCatalog(entryObj, cBtn);
            });
            spSubRow.appendChild(cBtn);

            spSubRow.appendChild(createFavoriteToggleButton(entryObj, "search"));
            actions.appendChild(spSubRow);

            card.appendChild(actions);
            searchResults.appendChild(card);
          })(tracks[i]);
        }
      }

      function queueAllPlaylistTracks(tracks, triggerBtn) {
        var roomId = getSelectedRoom();
        var rLabel = formatRoomLabel(roomId);
        if (!roomsEnabled) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errRoomsDisabled");
          return;
        }
        if (roomShutdown) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errRoomShutdown");
          return;
        }
        var playable = [];
        for (var i = 0; i < tracks.length; i++) {
          var tr = tracks[i];
          var u = String((tr && tr.url) || "").trim();
          if (u) playable.push({ track: tr, url: u });
        }
        if (!playable.length) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errPlaylistQueueAllNone");
          return;
        }
        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.textContent = t("btnSending");
        }
        var pinVal = getCleanPin();
        var singerVal = getActiveSubmittedBy();
        var queuedCount = 0;
        var idx = 0;

        function finishPlaylistQueue(hadErrorMsg) {
          if (triggerBtn) {
            triggerBtn.disabled = false;
            triggerBtn.textContent = t("btnQueueAllInRoom", { room: formatRoomLabel(getSelectedRoom()) });
          }
          if (queuedCount > 0) {
            remoteMsg.className = "msg ok";
            remoteMsg.textContent = t("msgSpotifyQueuedAll", { count: queuedCount, room: rLabel });
            loadRoomState();
          } else if (hadErrorMsg) {
            remoteMsg.className = "msg err";
            remoteMsg.textContent = hadErrorMsg;
          }
        }

        function nextStep() {
          if (idx >= playable.length) {
            finishPlaylistQueue("");
            return;
          }
          var cur = playable[idx];
          idx += 1;
          remoteMsg.className = "msg info";
          remoteMsg.textContent = t("msgPlaylistQueueingAll", { done: idx, total: playable.length });
          var rawThumb = String(cur.track.thumbnailUrl || "").trim();
          var safeThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";
          var trMt = normalizeMediaType(cur.track.mediaType || "auto");
          var payload = {
            url: cur.url,
            title: String(cur.track.title || "").slice(0, 160),
            artist: String(cur.track.artist || "").slice(0, 120),
            mediaType: trMt,
            pin: pinVal,
            duration: Number(cur.track.duration || 0) || 0,
            thumbnailUrl: safeThumb,
            submittedBy: singerVal,
            sourceId: "",
            jellyfinItemId: "",
            playNow: false
          };
          if (shouldApplyVocalReduce(cur.track, trMt)) {
            payload.vocalReduce = true;
          }
          applyDspOptionsToPayload(payload, trMt);
          fetch("/api/v1/rooms/" + roomId + "/enqueue", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          })
            .then(readJsonSafe)
            .then(function (res) {
              if (res.status >= 200 && res.status < 300) {
                queuedCount += 1;
                nextStep();
              } else if (res.status === 403 || res.status === 429) {
                finishPlaylistQueue(
                  extractErrorMsg(res.body, t("errSendRoomFallback", { room: rLabel, status: res.status }))
                );
              } else {
                nextStep();
              }
            })
            .catch(function () {
              finishPlaylistQueue(t("errSendRoomNetwork", { room: rLabel }));
            });
        }
        nextStep();
      }

      function renderPlaylistImport(playlistData, rawUrl) {
        lastSearchState = { mode: "playlist", items: [], series: [], spotify: null, playlist: playlistData, query: rawUrl || "" };
        clearNode(searchResults);
        activeSearchFavBtns = [];
        activePlaylistQueueAllBtns = [];
        var tracks = Array.isArray(playlistData && playlistData.tracks) ? playlistData.tracks : [];
        var rLabel = formatRoomLabel(getSelectedRoom());
        var isSc = isSoundCloudUrl(rawUrl || "");
        var st = playlistData && playlistData.sourceType ? String(playlistData.sourceType).toLowerCase() : "";
        var isM3u = Boolean(
          (st === "m3u" || st === "pls" || st === "xspf" || st === "asx") ||
          isM3uPlaylistUrl(rawUrl || "") ||
          isWrapperPlaylistUrl(rawUrl || "") ||
          isM3u8Url(rawUrl || "") ||
          String(rawUrl || "").indexOf("#EXTM3U") === 0
        );

        var hdr = document.createElement("article");
        hdr.className = "spotify-header-card";

        var thumbBox = document.createElement("div");
        thumbBox.className = "result-thumb " + (isSc ? "thumb-soundcloud" : (isM3u ? "thumb-radio" : "thumb-youtube"));
        var firstThumb = tracks.length && tracks[0] ? String(tracks[0].thumbnailUrl || "") : "";
        if (isSafeImageUrl(firstThumb)) {
          var img = document.createElement("img");
          img.src = firstThumb;
          img.alt = "";
          img.loading = "lazy";
          img.referrerPolicy = "no-referrer";
          img.addEventListener("error", function () {
            clearNode(thumbBox);
            thumbBox.textContent = t("pillPlaylist");
          });
          thumbBox.appendChild(img);
        } else {
          thumbBox.textContent = isM3u ? "M3U" : t("pillPlaylist");
        }
        hdr.appendChild(thumbBox);

        var body = document.createElement("div");
        body.className = "result-body";

        var titleEl = document.createElement("div");
        titleEl.className = "result-title";
        titleEl.textContent = String((playlistData && playlistData.title) || rawUrl || t("pillPlaylist"));
        body.appendChild(titleEl);

        var badges = document.createElement("div");
        badges.className = "result-badges";
        var srcPill = document.createElement("span");
        srcPill.className = "pill " + (isSc ? "soundcloud" : (isM3u ? "m3u" : "youtube"));
        srcPill.textContent = (isSc ? "SOUNDCLOUD " : (isM3u ? "M3U " : "YOUTUBE ")) + t("pillPlaylist");
        badges.appendChild(srcPill);

        var cntPill = document.createElement("span");
        cntPill.className = "pill duration";
        cntPill.textContent = tracks.length === 1
          ? t("spotifyTrackCountOne")
          : t("spotifyTrackCountMany", { count: tracks.length });
        badges.appendChild(cntPill);
        body.appendChild(badges);
        hdr.appendChild(body);

        var visibleTracks = tracks.slice();
        if (tracks.length > 0) {
          var hdrActions = document.createElement("div");
          hdrActions.className = "result-actions";
          var queueAllBtn = document.createElement("button");
          queueAllBtn.type = "button";
          queueAllBtn.className = "play-now sm";
          queueAllBtn.setAttribute("data-role", "playlist-queue-all");
          queueAllBtn.textContent = t("btnQueueAllInRoom", { room: rLabel });
          queueAllBtn.disabled = isRoomControlBlocked();
          queueAllBtn.addEventListener("click", function () {
            queueAllPlaylistTracks(visibleTracks, queueAllBtn);
          });
          hdrActions.appendChild(queueAllBtn);
          activePlaylistQueueAllBtns.push(queueAllBtn);
          hdr.appendChild(hdrActions);
        }

        searchResults.appendChild(hdr);

        if (!tracks.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = t("playlistEmptyTracks");
          searchResults.appendChild(empty);
          return;
        }

        var groups = [];
        var seenGroups = {};
        for (var g = 0; g < tracks.length; g++) {
          var gName = String((tracks[g] && (tracks[g].channelGroup || tracks[g].artist)) || "").trim();
          if (gName && !Object.prototype.hasOwnProperty.call(seenGroups, gName)) {
            seenGroups[gName] = true;
            groups.push(gName);
          }
        }

        var trackListWrap = document.createElement("div");
        trackListWrap.className = "results-grid";
        if (trackListWrap.style) trackListWrap.style.marginTop = "0";

        var PLAYLIST_PAGE_SIZE = 60;
        var selectedGroup = "";
        var filterQuery = "";
        var visiblePlaylistLimit = PLAYLIST_PAGE_SIZE;
        var playlistFilterDebounceTimer = null;

        function renderFilteredPlaylistTracks() {
          clearNode(trackListWrap);
          visibleTracks = [];
          var qLow = filterQuery.toLowerCase();
          for (var i = 0; i < tracks.length; i++) {
            var tr = tracks[i] || {};
            var trGroup = String(tr.channelGroup || tr.artist || "").trim();
            var trTitle = String(tr.title || tr.url || "");
            if (selectedGroup && trGroup !== selectedGroup) continue;
            if (qLow && trTitle.toLowerCase().indexOf(qLow) === -1 && trGroup.toLowerCase().indexOf(qLow) === -1) continue;
            visibleTracks.push(tr);
          }
          var renderLimit = Math.min(visibleTracks.length, visiblePlaylistLimit);
          for (var vi = 0; vi < renderLimit; vi++) {
            var vtr = visibleTracks[vi] || {};
            var vGroup = String(vtr.channelGroup || vtr.artist || "").trim();
            var vTitle = String(vtr.title || vtr.url || "");
            var rawDur = vtr.durationSeconds !== undefined ? vtr.durationSeconds : vtr.duration;
            var mapped = {
              url: vtr.url || "",
              title: vTitle || t("defaultUnknownTitle"),
              artist: vGroup,
              subtitle: vGroup,
              mediaType: vtr.mediaType || (isSc ? "audio" : (isM3u ? "live" : "video")),
              itemType: vtr.mediaType || (isSc ? "audio" : (isM3u ? "live" : "video")),
              duration: Number(rawDur || 0) || 0,
              thumbnailUrl: vtr.thumbnailUrl || "",
              source: isSc ? "soundcloud" : (isM3u ? "m3u" : "youtube"),
              sourceName: isSc ? "SoundCloud" : (isM3u ? (vGroup || "M3U") : "YouTube")
            };
            trackListWrap.appendChild(buildFlatResultCardElement(mapped, rLabel));
          }
          if (visibleTracks.length > renderLimit) {
            trackListWrap.appendChild(
              createLoadMoreWrap(visibleTracks.length - renderLimit, function () {
                visiblePlaylistLimit += PLAYLIST_PAGE_SIZE;
                renderFilteredPlaylistTracks();
              }, "playlist-load-more")
            );
          }
          cntPill.textContent = visibleTracks.length === 1
            ? t("spotifyTrackCountOne")
            : t("spotifyTrackCountMany", { count: visibleTracks.length });
          if (!visibleTracks.length) {
            var noMatch = document.createElement("p");
            noMatch.className = "empty-state";
            noMatch.textContent = t("m3uNoMatchingChannels");
            trackListWrap.appendChild(noMatch);
          }
        }

        if (isM3u || groups.length > 0 || tracks.length > 6) {
          var filterBar = document.createElement("div");
          filterBar.className = "playlist-filter-bar";

          var filterInput = document.createElement("input");
          filterInput.type = "search";
          filterInput.setAttribute("data-role", "playlist-filter-input");
          filterInput.placeholder = t("m3uFilterPlaceholder");
          filterInput.addEventListener("input", function () {
            filterQuery = String(filterInput.value || "").trim();
            visiblePlaylistLimit = PLAYLIST_PAGE_SIZE;
            if (playlistFilterDebounceTimer) clearTimeout(playlistFilterDebounceTimer);
            playlistFilterDebounceTimer = setTimeout(function () {
              playlistFilterDebounceTimer = null;
              renderFilteredPlaylistTracks();
            }, 120);
          });
          filterBar.appendChild(filterInput);

          if (groups.length > 0) {
            var chipWrap = document.createElement("div");
            chipWrap.className = "chips";
            chipWrap.style.marginTop = "0";
            var groupBtns = [];

            function makeGroupChip(label, val) {
              var cBtn = document.createElement("button");
              cBtn.type = "button";
              cBtn.className = "chip" + (val === "" ? " active" : "");
              cBtn.textContent = label;
              cBtn.addEventListener("click", function () {
                selectedGroup = val;
                visiblePlaylistLimit = PLAYLIST_PAGE_SIZE;
                for (var b = 0; b < groupBtns.length; b++) {
                  groupBtns[b].classList.toggle("active", groupBtns[b].getAttribute("data-group") === val);
                }
                renderFilteredPlaylistTracks();
              });
              cBtn.setAttribute("data-group", val);
              groupBtns.push(cBtn);
              chipWrap.appendChild(cBtn);
            }

            makeGroupChip(t("m3uGroupAll"), "");
            for (var gi = 0; gi < Math.min(groups.length, 24); gi++) {
              makeGroupChip(groups[gi], groups[gi]);
            }
            filterBar.appendChild(chipWrap);
          }

          searchResults.appendChild(filterBar);
        }

        searchResults.appendChild(trackListWrap);
        renderFilteredPlaylistTracks();
      }

      function executePlaylistResolveRequest(reqBody, displayLabel) {
        var seq = ++lastSearchSeq;
        if (directPlaylistResolveBtn) {
          directPlaylistResolveBtn.disabled = true;
          directPlaylistResolveBtn.textContent = t("btnResolving");
        }
        if (m3uResolveTextBtn) {
          m3uResolveTextBtn.disabled = true;
          m3uResolveTextBtn.textContent = t("btnResolving");
        }
        liveSearchBtn.disabled = true;
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg info";
        remoteMsg.textContent = t("msgResolvingPlaylist");
        renderLoadingSkeleton();

        fetch("/api/v1/playlist/resolve", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(reqBody)
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (directPlaylistResolveBtn) {
              directPlaylistResolveBtn.disabled = false;
              directPlaylistResolveBtn.textContent = t("btnImportPlaylist");
            }
            if (m3uResolveTextBtn) {
              m3uResolveTextBtn.disabled = false;
              m3uResolveTextBtn.textContent = t("btnImportM3uText");
            }
            if (res.status >= 200 && res.status < 300 && res.body) {
              var trList = Array.isArray(res.body.tracks) ? res.body.tracks : [];
              lastSearchSummary = { kind: "playlist", count: trList.length, warnings: [] };
              updateSearchSummaryMsg();
              renderPlaylistImport(res.body, displayLabel);
            } else {
              lastSearchSummary = { kind: "none", count: 0, warnings: [] };
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(
                res.body,
                t("errPlaylistResolveFallback", { status: res.status })
              );
              clearNode(searchResults);
            }
          })
          .catch(function () {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (directPlaylistResolveBtn) {
              directPlaylistResolveBtn.disabled = false;
              directPlaylistResolveBtn.textContent = t("btnImportPlaylist");
            }
            if (m3uResolveTextBtn) {
              m3uResolveTextBtn.disabled = false;
              m3uResolveTextBtn.textContent = t("btnImportM3uText");
            }
            lastSearchSummary = { kind: "none", count: 0, warnings: [] };
            remoteMsg.className = "msg err";
            remoteMsg.textContent = t("errPlaylistResolveNetwork");
          });
      }

      function resolvePlaylistUrl(playlistUrl) {
        executePlaylistResolveRequest({ url: playlistUrl }, playlistUrl);
      }

      function resolveM3uText(m3uText, sourceLabel) {
        var cleanText = String(m3uText || "").trim();
        if (!cleanText) {
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errM3uEmpty");
          return;
        }
        executePlaylistResolveRequest({ m3uText: cleanText }, sourceLabel || "#EXTM3U");
      }

      function resolveSpotifyUrl(spotifyUrl) {
        var seq = ++lastSearchSeq;
        if (directSpotifyResolveBtn) {
          directSpotifyResolveBtn.disabled = true;
          directSpotifyResolveBtn.textContent = t("btnResolving");
        }
        liveSearchBtn.disabled = true;
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg info";
        remoteMsg.textContent = t("msgResolvingSpotify");
        renderLoadingSkeleton();

        fetch("/api/v1/spotify/resolve", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: spotifyUrl })
        })
          .then(readJsonSafe)
          .then(function (res) {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (directSpotifyResolveBtn) {
              directSpotifyResolveBtn.disabled = false;
              directSpotifyResolveBtn.textContent = t("btnResolveSpotify");
            }
            if (res.status >= 200 && res.status < 300 && res.body) {
              var trList = Array.isArray(res.body.tracks) ? res.body.tracks : [];
              lastSearchSummary = { kind: "spotify", count: trList.length, warnings: [] };
              updateSearchSummaryMsg();
              renderSpotifyImport(res.body, spotifyUrl);
            } else {
              lastSearchSummary = { kind: "none", count: 0, warnings: [] };
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(
                res.body,
                t("errSpotifyResolveFallback", { status: res.status })
              );
              clearNode(searchResults);
            }
          })
          .catch(function () {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (directSpotifyResolveBtn) {
              directSpotifyResolveBtn.disabled = false;
              directSpotifyResolveBtn.textContent = t("btnResolveSpotify");
            }
            lastSearchSummary = { kind: "none", count: 0, warnings: [] };
            remoteMsg.className = "msg err";
            remoteMsg.textContent = t("errSpotifyResolveNetwork");
          });
      }

      function updateSearchSummaryMsg() {
        if (lastSearchSummary.kind === "series") {
          remoteMsg.className = "msg";
          remoteMsg.textContent = lastSearchSummary.count
            ? (lastSearchSummary.count === 1
                ? t("msgSeriesFoundOne")
                : t("msgSeriesFoundMany", { count: lastSearchSummary.count }))
            : "";
        } else if (lastSearchSummary.kind === "spotify") {
          remoteMsg.className = "msg ok";
          remoteMsg.textContent = lastSearchSummary.count === 1
            ? t("msgSpotifyResolvedOne")
            : t("msgSpotifyResolvedMany", { count: lastSearchSummary.count });
        } else if (lastSearchSummary.kind === "playlist") {
          remoteMsg.className = "msg ok";
          remoteMsg.textContent = lastSearchSummary.count === 1
            ? t("msgPlaylistResolvedOne")
            : t("msgPlaylistResolvedMany", { count: lastSearchSummary.count });
        } else if (lastSearchSummary.kind === "results") {
          var warns = lastSearchSummary.warnings || [];
          remoteMsg.className = warns.length ? "msg info" : "msg";
          var summary = lastSearchSummary.count
            ? (lastSearchSummary.count === 1
                ? t("msgResultsFoundOne")
                : t("msgResultsFoundMany", { count: lastSearchSummary.count }))
            : "";
          if (warns.length) {
            summary = (summary ? summary + " " : "") + "(" + warns.join("; ") + ")";
          }
          remoteMsg.textContent = summary;
        }
      }

      function reRenderSearchState() {
        if (!lastSearchState) return;
        if (lastSearchState.mode === "series") {
          renderSeriesCards(lastSearchState.series || [], lastSearchState.query || "");
        } else if (lastSearchState.mode === "spotify" && lastSearchState.spotify) {
          renderSpotifyImport(lastSearchState.spotify, lastSearchState.query || "");
        } else if (lastSearchState.mode === "playlist" && lastSearchState.playlist) {
          renderPlaylistImport(lastSearchState.playlist, lastSearchState.query || "");
        } else {
          renderSearchResults(lastSearchState.items || [], lastSearchState.query || "");
        }
        updateSearchSummaryMsg();
      }

      function executeSeriesBrowse() {
        var q = (liveQuery.value || "").trim();
        updateDirectUrlBar();
        if (!searchEnabled) {
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errSearchDisabled");
          return;
        }

        var seq = ++lastSearchSeq;
        var pageLimit = 500;
        var allSeries = [];

        function buildSeriesEndpoint(offsetVal) {
          var params = [];
          if (q) params.push("q=" + encodeURIComponent(q));
          params.push("limit=" + pageLimit);
          if (offsetVal > 0) params.push("offset=" + offsetVal);
          return "/api/v1/series?" + params.join("&");
        }

        liveSearchBtn.disabled = true;
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg info";
        remoteMsg.textContent = q ? t("msgLoadingSeriesQuery", { query: q }) : t("msgLoadingSeriesAll");
        renderLoadingSkeleton();

        function fetchSeriesPage(offsetVal) {
          return fetch(buildSeriesEndpoint(offsetVal))
            .then(readJsonSafe)
            .then(function (res) {
              if (seq !== lastSearchSeq) return;
              if (res.status === 403) {
                liveSearchBtn.disabled = false;
                searchEnabled = false;
                searchDisabledNotice.classList.remove("hidden");
                lastSearchSummary = { kind: "none", count: 0, warnings: [] };
                remoteMsg.className = "msg err";
                remoteMsg.textContent = extractErrorMsg(res.body, t("errSeriesDisabledFallback"));
                renderSeriesCards([], q);
                return;
              }
              if (res.status >= 200 && res.status < 300) {
                var body = res.body || {};
                var chunk = Array.isArray(body.series) ? body.series : [];
                for (var i = 0; i < chunk.length; i++) {
                  allSeries.push(chunk[i]);
                }
                var hasMore = Boolean(body.hasMore) && chunk.length > 0 && allSeries.length < 10000;
                if (hasMore) {
                  var nextOffset = (typeof body.offset === "number" ? body.offset : offsetVal) + chunk.length;
                  return fetchSeriesPage(nextOffset);
                }
                liveSearchBtn.disabled = false;
                lastSearchSummary = { kind: "series", count: allSeries.length, warnings: [] };
                updateSearchSummaryMsg();
                renderSeriesCards(allSeries, q);
              } else {
                liveSearchBtn.disabled = false;
                lastSearchSummary = { kind: "none", count: 0, warnings: [] };
                remoteMsg.className = "msg err";
                remoteMsg.textContent = extractErrorMsg(
                  res.body,
                  t("errSeriesLoadFallback", { status: res.status })
                );
                clearNode(searchResults);
              }
            });
        }

        fetchSeriesPage(0).catch(function () {
          if (seq !== lastSearchSeq) return;
          liveSearchBtn.disabled = false;
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errSeriesNetwork");
        });
      }

      function detectDirectMediaType(normUrl) {
        if (
          isTwitchLiveUrl(normUrl) ||
          isLiveProtocolUrl(normUrl) ||
          isMpegTsUrl(normUrl) ||
          isM3u8Url(normUrl) ||
          isDashUrl(normUrl)
        ) {
          return "live";
        }
        if (
          isSoundCloudUrl(normUrl) ||
          isSpotifyUrl(normUrl) ||
          /\.(?:mp3|ogg|wav|flac|aac|m4a|opus|wma|alac|aiff|aif|mka)(?:[?#]|$)/i.test(String(normUrl || ""))
        ) {
          return "audio";
        }
        return "auto";
      }

      function updateDirectUrlBar() {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (norm) {
          var twitchLive = isTwitchLiveUrl(norm);
          var soundcloud = isSoundCloudUrl(norm);
          var spotify = isSpotifyUrl(norm);
          var rtsp = isRtspUrl(norm);
          var rtmp = isRtmpUrl(norm);
          var mpegts = isMpegTsUrl(norm);
          var m3u = isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm);
          var webPreview = isWebStreamPreviewUrl(norm);
          var importablePlaylist = isImportablePlaylistUrl(norm);
          directTwitchBadge.classList.toggle("hidden", !twitchLive);
          if (directSoundcloudBadge) directSoundcloudBadge.classList.toggle("hidden", !soundcloud);
          if (directSpotifyBadge) directSpotifyBadge.classList.toggle("hidden", !spotify);
          if (directRtspBadge) directRtspBadge.classList.toggle("hidden", !rtsp);
          if (directRtmpBadge) directRtmpBadge.classList.toggle("hidden", !rtmp);
          if (directTsBadge) directTsBadge.classList.toggle("hidden", !mpegts);
          if (directM3uBadge) directM3uBadge.classList.toggle("hidden", !m3u);
          if (directWebBadge) directWebBadge.classList.toggle("hidden", !webPreview);
          if (directPlaylistBadge) directPlaylistBadge.classList.toggle("hidden", !importablePlaylist || m3u);
          if (directSpotifyResolveBtn) directSpotifyResolveBtn.classList.toggle("hidden", !spotify);
          if (directPlaylistResolveBtn) directPlaylistResolveBtn.classList.toggle("hidden", !importablePlaylist);
          directUrlPreview.textContent = norm;
          directUrlBar.classList.remove("hidden");
        } else {
          directTwitchBadge.classList.add("hidden");
          if (directSoundcloudBadge) directSoundcloudBadge.classList.add("hidden");
          if (directSpotifyBadge) directSpotifyBadge.classList.add("hidden");
          if (directRtspBadge) directRtspBadge.classList.add("hidden");
          if (directRtmpBadge) directRtmpBadge.classList.add("hidden");
          if (directTsBadge) directTsBadge.classList.add("hidden");
          if (directM3uBadge) directM3uBadge.classList.add("hidden");
          if (directWebBadge) directWebBadge.classList.add("hidden");
          if (directPlaylistBadge) directPlaylistBadge.classList.add("hidden");
          if (directSpotifyResolveBtn) directSpotifyResolveBtn.classList.add("hidden");
          if (directPlaylistResolveBtn) directPlaylistResolveBtn.classList.add("hidden");
          directUrlBar.classList.add("hidden");
        }
      }

      if (m3uImportToggleBtn && m3uImportPanel) {
        m3uImportToggleBtn.addEventListener("click", function () {
          var willShow = m3uImportPanel.classList.contains("hidden");
          m3uImportPanel.classList.toggle("hidden", !willShow);
          m3uImportToggleBtn.classList.toggle("active", willShow);
          m3uImportToggleBtn.setAttribute("aria-expanded", willShow ? "true" : "false");
        });
      }

      if (m3uFileBtn && m3uFileInput) {
        m3uFileBtn.addEventListener("click", function () {
          m3uFileInput.click();
        });
        m3uFileInput.addEventListener("change", function () {
          var file = m3uFileInput.files && m3uFileInput.files[0];
          if (!file || typeof FileReader === "undefined") return;
          var reader = new FileReader();
          reader.onload = function () {
            var content = String(reader.result || "");
            if (m3uTextInput) m3uTextInput.value = content;
            resolveM3uText(content, file.name || "#EXTM3U");
          };
          reader.onerror = function () {
            remoteMsg.className = "msg err";
            remoteMsg.textContent = t("errM3uFileRead");
          };
          reader.readAsText(file);
        });
      }

      if (m3uResolveTextBtn) {
        m3uResolveTextBtn.addEventListener("click", function () {
          resolveM3uText(m3uTextInput ? m3uTextInput.value : "", "#EXTM3U");
        });
      }

      if (m3uClearTextBtn) {
        m3uClearTextBtn.addEventListener("click", function () {
          if (m3uTextInput) m3uTextInput.value = "";
          if (m3uFileInput) m3uFileInput.value = "";
        });
      }

      if (directSpotifyResolveBtn) {
        directSpotifyResolveBtn.addEventListener("click", function () {
          var norm = normalizeMediaUrl(liveQuery.value);
          if (!norm || !isSpotifyUrl(norm)) return;
          resolveSpotifyUrl(norm);
        });
      }

      if (directPlaylistResolveBtn) {
        directPlaylistResolveBtn.addEventListener("click", function () {
          var norm = normalizeMediaUrl(liveQuery.value);
          if (!norm || !isImportablePlaylistUrl(norm)) return;
          resolvePlaylistUrl(norm);
        });
      }

      directPlayNowBtn.addEventListener("click", function () {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (!norm) return;
        if (isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm)) {
          resolvePlaylistUrl(norm);
          return;
        }
        var mt = detectDirectMediaType(norm);
        sendToRoom({ url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" }, directPlayNowBtn, remoteMsg, true);
      });

      directSendRoomBtn.addEventListener("click", function () {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (!norm) return;
        if (isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm)) {
          resolvePlaylistUrl(norm);
          return;
        }
        var mt = detectDirectMediaType(norm);
        sendToRoom({ url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" }, directSendRoomBtn, remoteMsg, false);
      });

      liveQuery.addEventListener("paste", function (ev) {
        var clip = ev && ev.clipboardData && typeof ev.clipboardData.getData === "function"
          ? String(ev.clipboardData.getData("text/plain") || "")
          : "";
        if (!clip) return;
        if (
          /^#EXTM3U\b/im.test(clip) ||
          (/^#EXTINF:/im.test(clip) && clip.indexOf("\n") !== -1) ||
          /^\s*\[playlist\]/im.test(clip) ||
          /<asx\b/i.test(clip) ||
          (/<playlist\b/i.test(clip) && /<tracklist\b/i.test(clip))
        ) {
          if (typeof ev.preventDefault === "function") ev.preventDefault();
          if (m3uImportPanel) m3uImportPanel.classList.remove("hidden");
          if (m3uImportToggleBtn) {
            m3uImportToggleBtn.classList.add("active");
            m3uImportToggleBtn.setAttribute("aria-expanded", "true");
          }
          if (m3uTextInput) m3uTextInput.value = clip;
          resolveM3uText(clip, "#EXTM3U");
        }
      });

      directAddCatalogBtn.addEventListener("click", function () {
        var norm = normalizeMediaUrl(liveQuery.value);
        if (!norm) return;
        var mt = detectDirectMediaType(norm);
        addSearchEntryToCatalog({ url: norm, title: "", artist: "", mediaType: mt }, directAddCatalogBtn);
      });

      function executeLiveSearch(forceImmediate) {
        var q = (liveQuery.value || "").trim();
        var normDirect = normalizeMediaUrl(q);
        updateDirectUrlBar();
        var isRadioBrowse = activeFilter === "radio";
        var hasStatusFilter = activeSearchStatus && activeSearchStatus !== "all";
        if (!q && !isRadioBrowse && !hasStatusFilter) {
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg";
          remoteMsg.textContent = "";
          renderSearchResults([], "");
          return;
        }
        if (normDirect && !forceImmediate) {
          return;
        }
        if (!searchEnabled) {
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg err";
          remoteMsg.textContent = t("errSearchDisabled");
          return;
        }

        var seq = ++lastSearchSeq;
        var fp = filterParams(activeFilter);
        var endpoint = "/api/v1/search?q=" + encodeURIComponent(q)
          + "&source=" + encodeURIComponent(fp.source)
          + "&mediaType=" + encodeURIComponent(fp.mediaType)
          + "&status=" + encodeURIComponent(activeSearchStatus || "all");

        liveSearchBtn.disabled = true;
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg info";
        remoteMsg.textContent = (!q && isRadioBrowse)
          ? t("msgLoadingRadioStations")
          : t("msgSearchingQuery", { query: q });
        renderLoadingSkeleton();

        fetch(endpoint)
          .then(readJsonSafe)
          .then(function (res) {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            if (res.status === 403) {
              searchEnabled = false;
              searchDisabledNotice.classList.remove("hidden");
              lastSearchSummary = { kind: "none", count: 0, warnings: [] };
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(res.body, t("errSearchDisabledFallback"));
              renderSearchResults([], q);
              return;
            }
            if (res.status >= 200 && res.status < 300) {
              var list = Array.isArray(res.body && res.body.items)
                ? res.body.items
                : (Array.isArray(res.body && res.body.results) ? res.body.results : []);
              var warns = Array.isArray(res.body && res.body.warnings) ? res.body.warnings.filter(Boolean) : [];
              lastSearchSummary = { kind: "results", count: list.length, warnings: warns };
              updateSearchSummaryMsg();
              renderSearchResults(list, q);
            } else {
              lastSearchSummary = { kind: "none", count: 0, warnings: [] };
              remoteMsg.className = "msg err";
              remoteMsg.textContent = extractErrorMsg(
                res.body,
                t("errSearchFallback", { status: res.status })
              );
              clearNode(searchResults);
            }
          })
          .catch(function () {
            if (seq !== lastSearchSeq) return;
            liveSearchBtn.disabled = false;
            lastSearchSummary = { kind: "none", count: 0, warnings: [] };
            remoteMsg.className = "msg err";
            remoteMsg.textContent = t("errSearchNetwork");
          });
      }

      liveSearchForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        if (searchDebounceTimer) {
          clearTimeout(searchDebounceTimer);
          searchDebounceTimer = null;
        }
        var normDirect = normalizeMediaUrl((liveQuery.value || "").trim());
        if (normDirect && isSpotifyUrl(normDirect)) {
          updateDirectUrlBar();
          resolveSpotifyUrl(normDirect);
        } else if (normDirect && isImportablePlaylistUrl(normDirect)) {
          updateDirectUrlBar();
          resolvePlaylistUrl(normDirect);
        } else if (activeFilter === "series" && !normDirect) {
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
        if (activeFilter === "radio") {
          if (normalizeMediaUrl(val)) return;
          if (!val) {
            executeLiveSearch(true);
            return;
          }
          searchDebounceTimer = setTimeout(function () {
            executeLiveSearch(false);
          }, 400);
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
        } else if (activeFilter === "radio" || activeSearchStatus !== "all") {
          executeLiveSearch(true);
        } else if ((liveQuery.value || "").trim().length >= 2) {
          executeLiveSearch(true);
        } else {
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg";
          remoteMsg.textContent = "";
          renderSearchResults([], "");
        }
      });

      bindStatusChipGroup(searchValidationChips, "data-search-status", function (stVal) {
        activeSearchStatus = stVal;
        if (activeFilter === "series") {
          executeSeriesBrowse();
        } else {
          executeLiveSearch(true);
        }
      });

      // ---- Tab 2: Community Catalog Logic (XSS-safe DOM creation via textContent only) ----
      var CATALOG_PAGE_SIZE = 50;
      var visibleCatalogLimit = CATALOG_PAGE_SIZE;
      var catalogSort = "recent";
      var lastCommunityMeta = null;
      var allItems = [];
      var itemsContainer = document.getElementById("itemsContainer");
      var catalogSafetyInfo = document.getElementById("catalogSafetyInfo");
      var catalogSortSelect = document.getElementById("catalogSortSelect");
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

      function renderCatalogSafetyInfo() {
        if (!catalogSafetyInfo) return;
        if (!lastCommunityMeta || !lastCommunityMeta.burst || !lastCommunityMeta.perHour) {
          catalogSafetyInfo.classList.add("hidden");
          catalogSafetyInfo.textContent = "";
          return;
        }
        catalogSafetyInfo.textContent = t("catalogSafetyMeta", {
          burst: lastCommunityMeta.burst,
          perHour: lastCommunityMeta.perHour,
          globalPerHour: lastCommunityMeta.globalPerHour,
          inWorldSlots: lastCommunityMeta.inWorldSlots
        });
        catalogSafetyInfo.classList.remove("hidden");
      }

      function renderItems() {
        var q = (searchBox.value || "").trim().toLowerCase();
        clearNode(itemsContainer);
        activeCatalogFavBtns = [];
        var filtered = allItems.filter(function (it) {
          if (!q) return true;
          return ((it.title || "") + " " + (it.artist || "") + " " + (it.submittedBy || "")).toLowerCase().indexOf(q) >= 0;
        });
        if (!filtered.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          empty.textContent = allItems.length ? t("catalogEmptyFiltered") : t("catalogEmptyAll");
          itemsContainer.appendChild(empty);
          return;
        }
        var rLabel = formatRoomLabel(getSelectedRoom());
        var visible = filtered.slice(0, visibleCatalogLimit);
        visible.forEach(function (it) {
          var row = document.createElement("div");
          row.className = "item";

          var main = document.createElement("div");
          main.className = "item-main";

          var titleRow = document.createElement("div");
          titleRow.className = "item-title";

          if (typeof it.slot === "number" && it.slot >= 0) {
            var slotPill = document.createElement("span");
            slotPill.className = "pill slot";
            slotPill.textContent = t("slotPill", { slot: it.slot });
            titleRow.appendChild(slotPill);
          }

          var typePill = document.createElement("span");
          var mt = it.mediaType || "video";
          typePill.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
          typePill.textContent = mt.toUpperCase();
          titleRow.appendChild(typePill);

          if (typeof it.playCount === "number" && it.playCount > 0) {
            var pcPill = document.createElement("span");
            pcPill.className = "pill play-count";
            pcPill.textContent = "\u25b6 " + String(it.playCount);
            pcPill.title = t("playCountTitle", { count: it.playCount });
            titleRow.appendChild(pcPill);
          }

          var titleTxt = document.createTextNode(it.title || it.url);
          titleRow.appendChild(titleTxt);
          main.appendChild(titleRow);

          var meta = document.createElement("div");
          meta.className = "item-meta";
          var parts = [];
          if (it.artist) parts.push(it.artist);
          if (it.submittedBy) parts.push(t("submittedBy", { name: it.submittedBy }));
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
          playNowCatBtn.setAttribute("data-role", "catalog-play-now");
          playNowCatBtn.textContent = t("btnPlayNowRoomShort", { room: rLabel });
          playNowCatBtn.disabled = isRoomControlBlocked();
          playNowCatBtn.addEventListener("click", function () {
            sendToRoom(catalogEntryObj, playNowCatBtn, subMsg, true);
          });
          btnGroup.appendChild(playNowCatBtn);

          var roomBtn = document.createElement("button");
          roomBtn.type = "button";
          roomBtn.className = "primary sm";
          roomBtn.textContent = t("btnQueue");
          roomBtn.disabled = isRoomControlBlocked();
          roomBtn.addEventListener("click", function () {
            sendToRoom(catalogEntryObj, roomBtn, subMsg, false);
          });
          btnGroup.appendChild(roomBtn);

          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "sec sm";
          btn.textContent = t("btnCopyUrl");
          btn.addEventListener("click", function () {
            var targetUrl = (typeof it.slot === "number" && it.slot >= 0)
              ? (window.location.origin + "/api/v1/m/pc/" + it.slot)
              : (it.url || "");
            copyText(targetUrl, subMsg, t("msgSlotLinkCopied", { url: targetUrl }));
          });
          btnGroup.appendChild(btn);

          btnGroup.appendChild(createFavoriteToggleButton(catalogEntryObj, "catalog"));

          row.appendChild(btnGroup);
          itemsContainer.appendChild(row);
        });
        if (filtered.length > visible.length) {
          var remaining = filtered.length - visible.length;
          var moreWrap = document.createElement("div");
          moreWrap.className = "load-more-wrap";
          var moreBtn = document.createElement("button");
          moreBtn.type = "button";
          moreBtn.className = "sec";
          moreBtn.setAttribute("data-role", "catalog-load-more");
          moreBtn.textContent = t("btnLoadMoreCatalog", { remaining: remaining });
          moreBtn.addEventListener("click", function () {
            visibleCatalogLimit += CATALOG_PAGE_SIZE;
            renderItems();
          });
          moreWrap.appendChild(moreBtn);
          itemsContainer.appendChild(moreWrap);
        }
      }

      function loadCommunity() {
        fetch("/api/v1/community?sort=" + encodeURIComponent(catalogSort))
          .then(function (r) { return r.json(); })
          .then(function (data) {
            plTitleSpan.textContent = data.playlistTitle || "Community (Global)";
            var totalVal = typeof data.totalCount === "number" ? data.totalCount : (data.count || 0);
            var maxVal = typeof data.maxEntries === "number" ? data.maxEntries : 0;
            var isUnlimited = Boolean(data.unlimited) || maxVal <= 0;
            countSpan.textContent = String(totalVal);
            maxSpan.textContent = isUnlimited ? "\u221e" : String(maxVal);
            if (typeof data.burstLimitPerMinute === "number" && typeof data.rateLimitPerHour === "number") {
              lastCommunityMeta = {
                burst: data.burstLimitPerMinute,
                perHour: data.rateLimitPerHour,
                globalPerHour: typeof data.globalRateLimitPerHour === "number" ? data.globalRateLimitPerHour : 120,
                inWorldSlots: typeof data.inWorldSlotLimit === "number" ? data.inWorldSlotLimit : 100
              };
            } else {
              lastCommunityMeta = null;
            }
            renderCatalogSafetyInfo();
            allItems = Array.isArray(data.items) ? data.items : [];
            visibleCatalogLimit = CATALOG_PAGE_SIZE;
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
            subMsg.textContent = t("errCatalogLoad");
          });
      }

      var catalogSearchDebounceTimer = null;
      searchBox.addEventListener("input", function () {
        visibleCatalogLimit = CATALOG_PAGE_SIZE;
        if (catalogSearchDebounceTimer) clearTimeout(catalogSearchDebounceTimer);
        catalogSearchDebounceTimer = setTimeout(function () {
          catalogSearchDebounceTimer = null;
          renderItems();
        }, 120);
      });
      if (catalogSortSelect) {
        catalogSortSelect.addEventListener("change", function () {
          catalogSort = catalogSortSelect.value === "popular" ? "popular" : "recent";
          loadCommunity();
        });
      }
      document.getElementById("refreshBtn").addEventListener("click", loadCommunity);

      subForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var normUrl = normalizeMediaUrl(subUrl.value);
        if (!normUrl) {
          subMsg.className = "msg err";
          subMsg.textContent = t("errInvalidMediaUrl");
          return;
        }
        subUrl.value = normUrl;
        subMsg.className = "msg";
        subMsg.textContent = t("msgCheckingSavingUrl");
        submitBtn.disabled = true;

        var chosenMedia = subMedia.value || "auto";
        if (chosenMedia === "auto") {
          chosenMedia = detectDirectMediaType(normUrl);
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
              var slotTxt = typeof res.body.slot === "number" && res.body.slot >= 0
                ? t("slotSuffix", { slot: res.body.slot })
                : "";
              subMsg.textContent = res.body.alreadyExisted
                ? t("msgCatalogAlreadyExisted", { slot: slotTxt })
                : t("msgCatalogSaved", { slot: slotTxt });
              subUrl.value = "";
              subTitle.value = "";
              subArtist.value = "";
              loadCommunity();
              loadHealth();
            } else {
              subMsg.className = "msg err";
              subMsg.textContent = extractErrorMsg(res.body, t("errSaveFallback"));
            }
          })
          .catch(function () {
            submitBtn.disabled = false;
            subMsg.className = "msg err";
            subMsg.textContent = t("errSubmitNetwork");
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
          msgEl.textContent = t("errRelayInvalidUrl");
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
        copyText(outEl.value, msgEl, t("msgFallbackLinkCopied"));
      });
      document.getElementById("clearBtn").addEventListener("click", function () {
        srcEl.value = ""; outEl.value = ""; msgEl.textContent = "";
      });

      // ---- Health & Init ----
      var srvEl = document.getElementById("srvInfo");
      var verEl = document.getElementById("verBadge");
      var donateHeaderEl = document.getElementById("donateLinkHeader");
      var donateFooterWrapEl = document.getElementById("donateFooterWrap");
      var donateFooterEl = document.getElementById("donateLinkFooter");
      var lastHealthData = null;
      var lastHealthFailed = false;

      function applyDonationUrl(rawUrl) {
        var clean = typeof rawUrl === "string" ? rawUrl.trim() : "";
        var valid = /^https:\/\/\S+$/i.test(clean);
        if (!valid) {
          if (donateHeaderEl) donateHeaderEl.classList.add("hidden");
          if (donateFooterWrapEl) donateFooterWrapEl.classList.add("hidden");
          return;
        }
        if (donateHeaderEl) {
          donateHeaderEl.setAttribute("href", clean);
          donateHeaderEl.classList.remove("hidden");
        }
        if (donateFooterEl) {
          donateFooterEl.setAttribute("href", clean);
        }
        if (donateFooterWrapEl) {
          donateFooterWrapEl.classList.remove("hidden");
        }
      }

      function renderHealthFooter() {
        if (lastHealthData) {
          srvEl.textContent = t("footerHealthStatus", {
            ytdlp: lastHealthData.ytdlpVersion || "?",
            catalog: lastHealthData.assignedSlots || 0,
            serverList: lastHealthData.serverListSlots || 0
          });
        } else if (lastHealthFailed) {
          srvEl.textContent = t("footerUnreachable");
        } else {
          srvEl.textContent = t("footerChecking");
        }
      }

      function loadHealth() {
        fetch("/api/v1/health")
          .then(function (r) {
            if (r && (r.ok === false || (typeof r.status === "number" && r.status >= 400))) {
              throw new Error("HTTP " + r.status);
            }
            return r.json();
          })
          .then(function (h) {
            lastHealthData = h;
            lastHealthFailed = false;
            maintenanceReconnecting = false;
            applyMaintenanceFromPayload(h);
            renderMaintenanceBanner();
            renderHealthFooter();
            verEl.textContent = "v" + (h.serverVersion || "1");
            if (typeof h.donationUrl === "string") {
              applyDonationUrl(h.donationUrl);
            }
            if (h.enablePublicSearch === false) {
              searchEnabled = false;
              searchDisabledNotice.classList.remove("hidden");
            }
            if (h.enableWebRemoteRooms === false) {
              roomsEnabled = false;
              roomsDisabledNotice.classList.remove("hidden");
            }
            radioDirectoryEnabled = h.radioDirectoryEnabled !== false;
            if (filterChipRadio) {
              filterChipRadio.classList.toggle("hidden", !radioDirectoryEnabled);
            }
            globalPublishRadioCatalog = h.publishRadioCatalog !== false;
            if (typeof h.radioCatalogCount === "number" && isFinite(h.radioCatalogCount)) {
              globalRadioCatalogCount = Math.max(0, Math.floor(h.radioCatalogCount));
            }
            globalAutoDjEnabled = Boolean(h.autoDjEnabled);
            if (h.autoDjDefaultTitle) {
              globalAutoDjDefaultTitle = String(h.autoDjDefaultTitle).trim() || "24/7 Auto-DJ";
            }
            renderRadioInWorldBadge();
            renderListsSummaryBadge();
            renderRoomAutoDjState();
            vocalReductionAvailable = Boolean(h.vocalReductionEnabled);
            if (vocalReduceWrap) {
              vocalReduceWrap.classList.toggle("hidden", !vocalReductionAvailable);
            }
            audioDspAvailable = Boolean(h.audioDspEnabled);
            if (audioDspWrap) {
              audioDspWrap.classList.toggle("hidden", !audioDspAvailable);
            }
            liveIngestEnabled = h.liveIngestEnabled !== false;
            roomBrandingEnabled = h.roomBrandingEnabled !== false;
            roomBrandingRequirePin = Boolean(h.roomBrandingRequirePin);
            globalIdleBrandingAvailable = Boolean(h.hasIdleBranding);
            renderRoomBrandingState();
            if (liveIngestEnabled) {
              loadLiveChannels();
            } else {
              liveChannelsData = [];
              renderLiveChannels();
            }
          })
          .catch(function () {
            lastHealthData = null;
            lastHealthFailed = true;
            if (maintenanceActive) {
              maintenanceReconnecting = true;
              renderMaintenanceBanner();
            }
            renderHealthFooter();
          });
      }

      var listsIndexData = null;
      var listsTabLoaded = false;
      var activeListId = "all";
      var activeListValidation = "all";
      var listsCurrentPage = 0;
      var listsPageCache = {};
      var listsSearchSeq = 0;
      var listsSearchDebounceTimer = null;
      var listsLastItems = [];
      var listsLastSummaryKind = "none";
      var listsLastSummaryCount = 0;
      var listsLastMatchedTotal = 0;
      var listsLastPageIndex = 1;
      var listsLastPageTotal = 1;

      function bindStatusChipGroup(containerEl, attrName, onSelect) {
        if (!containerEl) return;
        containerEl.addEventListener("click", function (ev) {
          var btn = ev.target;
          if (!btn || !btn.getAttribute) return;
          var val = btn.getAttribute(attrName);
          if (!val) return;
          var btns = containerEl.querySelectorAll("button[" + attrName + "]");
          for (var i = 0; i < btns.length; i++) {
            var isAct = btns[i].getAttribute(attrName) === val;
            btns[i].classList.toggle("active", isAct);
            btns[i].setAttribute("aria-pressed", isAct ? "true" : "false");
          }
          onSelect(val);
        });
      }

      function renderValidationSummaryBadge(badgeEl, vs) {
        if (!badgeEl) return;
        if (vs && typeof vs.total === "number" && vs.total > 0) {
          badgeEl.classList.remove("hidden", "source-test-passed", "source-test-failed", "source-test-waiting");
          if (vs.waiting === 0 && vs.failed === 0) {
            badgeEl.classList.add("source-test-passed");
          } else if (vs.failed > 0 && vs.passed === 0 && vs.waiting === 0) {
            badgeEl.classList.add("source-test-failed");
          } else {
            badgeEl.classList.add("source-test-waiting");
          }
          badgeEl.textContent = t("listsValidationSummary", {
            passed: Number(vs.passed || 0),
            failed: Number(vs.failed || 0),
            waiting: Number(vs.waiting || 0)
          });
        } else {
          badgeEl.classList.add("hidden");
        }
      }

      function getCatalogTotalCount() {
        if (!listsIndexData) return 0;
        if (typeof listsIndexData.totalCatalogItems === "number") return listsIndexData.totalCatalogItems;
        if (typeof listsIndexData.totalItems === "number") return listsIndexData.totalItems;
        return 0;
      }

      function renderListsSummaryBadge() {
        var total = getCatalogTotalCount();
        if (listsCountBadge) {
          listsCountBadge.textContent = t("listsCountBadge", { count: total });
        }
        renderValidationSummaryBadge(listsValidationBadge, listsIndexData && listsIndexData.validationSummary);
      }

      function renderListsSummaryMsg() {
        if (!listsMsg) return;
        if (listsLastSummaryKind === "page") {
          var total = listsLastMatchedTotal || getCatalogTotalCount();
          listsMsg.className = "msg ok";
          listsMsg.textContent = t("listsSummaryPage", { count: listsLastSummaryCount, total: total });
        } else if (listsLastSummaryKind === "search") {
          listsMsg.className = "msg ok";
          listsMsg.textContent = t("listsSummarySearch", { count: listsLastSummaryCount });
        }
      }

      function getSelectedListMeta() {
        if (!listsIndexData || !Array.isArray(listsIndexData.lists) || activeListId === "all") return null;
        for (var i = 0; i < listsIndexData.lists.length; i++) {
          if (listsIndexData.lists[i] && listsIndexData.lists[i].id === activeListId) {
            return listsIndexData.lists[i];
          }
        }
        return null;
      }

      function hasKaramoeCatalog() {
        if (!listsIndexData || !Array.isArray(listsIndexData.lists)) return false;
        for (var i = 0; i < listsIndexData.lists.length; i++) {
          var row = listsIndexData.lists[i];
          if (row && row.id && String(row.id).indexOf("karamoe") === 0) return true;
        }
        return false;
      }

      function renderListsChips() {
        if (!listsSourceChips) return;
        clearNode(listsSourceChips);
        var lists = (listsIndexData && Array.isArray(listsIndexData.lists)) ? listsIndexData.lists : [];
        var total = getCatalogTotalCount();

        var allBtn = document.createElement("button");
        allBtn.type = "button";
        allBtn.className = "chip" + (activeListId === "all" ? " active" : "");
        allBtn.setAttribute("data-server-list-id", "all");
        allBtn.setAttribute("aria-pressed", activeListId === "all" ? "true" : "false");
        allBtn.textContent = t("listsAllChip", { count: total });
        listsSourceChips.appendChild(allBtn);

        for (var i = 0; i < lists.length; i++) {
          var lst = lists[i];
          if (!lst || !lst.id) continue;
          var btn = document.createElement("button");
          btn.type = "button";
          var isAct = activeListId === lst.id;
          btn.className = "chip" + (isAct ? " active" : "");
          btn.setAttribute("data-server-list-id", lst.id);
          btn.setAttribute("aria-pressed", isAct ? "true" : "false");
          btn.textContent = String(lst.title || lst.id) + " (" + String(lst.itemCount || 0) + ")";
          listsSourceChips.appendChild(btn);
        }
      }

      function renderListsResultsGrid(items, isSearchMode) {
        if (!listsResults) return;
        clearNode(listsResults);
        if (!items.length) {
          var empty = document.createElement("p");
          empty.className = "empty-state";
          var total = getCatalogTotalCount();
          empty.textContent = (total <= 0 && !isSearchMode) ? t("listsEmptyNoCatalogs") : t("listsEmptyFilter");
          listsResults.appendChild(empty);
          if (listsPager) listsPager.classList.add("hidden");
          return;
        }
        var metaMap = {};
        var lists = (listsIndexData && Array.isArray(listsIndexData.lists)) ? listsIndexData.lists : [];
        for (var i = 0; i < lists.length; i++) {
          if (lists[i] && lists[i].id) metaMap[lists[i].id] = lists[i];
        }
        var rLabel = formatRoomLabel(getSelectedRoom());
        for (var j = 0; j < items.length; j++) {
          var it = items[j];
          if (!it) continue;
          var lstMeta = metaMap[it.listId || it.sourceId] || null;
          var isKm = (it.listId && String(it.listId).indexOf("karamoe") === 0)
            || (it.sourceId && String(it.sourceId).indexOf("karamoe") === 0)
            || String(it.subtitle || "").toLowerCase().indexOf("karaoke") >= 0
            || Boolean(it.isKaraoke);
          var mapped = it.url
            ? it
            : {
              url: it.sourceUrl || "",
              title: it.title || it.sourceUrl || t("defaultUnknownTitle"),
              subtitle: it.subtitle || "",
              mediaType: it.mediaType || "video",
              itemType: it.mediaType || "video",
              duration: Number(it.duration || 0) || 0,
              source: isKm ? "karaoke" : (lstMeta ? lstMeta.kind : "catalog"),
              sourceId: it.listId || "",
              sourceName: lstMeta ? lstMeta.title : (it.listId || "Catalog"),
              thumbnailUrl: it.thumbnailUrl || ((it.hasThumbnail && typeof it.slot === "number" && it.slot >= 0) ? ("/api/v1/server-lists/thumb/" + String(it.slot) + ".jpg") : ""),
              isKaraoke: isKm,
              validationStatus: it.validationStatus || "waiting",
              validationCheckedAt: Number(it.validationCheckedAt || 0) || 0,
              validationHasVideo: it.validationHasVideo,
              validationHasAudio: it.validationHasAudio,
              validationVideoCodec: it.validationVideoCodec || "",
              validationAudioCodec: it.validationAudioCodec || "",
              validationReason: it.validationReason || ""
            };
          listsResults.appendChild(buildFlatResultCardElement(mapped, rLabel, listsMsg));
        }
        if (listsPager) {
          if (listsLastPageTotal <= 1) {
            listsPager.classList.add("hidden");
          } else {
            listsPager.classList.remove("hidden");
            if (listsPageInfo) {
              listsPageInfo.textContent = t("listsPageOf", { page: listsLastPageIndex, total: listsLastPageTotal });
            }
            if (listsPrevBtn) listsPrevBtn.disabled = listsLastPageIndex <= 1;
            if (listsNextBtn) listsNextBtn.disabled = listsLastPageIndex >= listsLastPageTotal;
          }
        }
      }

      function applyCatalogPayload(body, q, seq) {
        if (seq !== listsSearchSeq) return;
        listsTabLoaded = true;
        listsIndexData = body;
        if (activeListId !== "all" && !getSelectedListMeta()) {
          activeListId = "all";
        }
        renderListsSummaryBadge();
        renderListsChips();

        var pageItems = Array.isArray(body && body.items) ? body.items : [];
        var totalPages = typeof body.totalPages === "number" ? Math.max(0, body.totalPages) : 0;
        var curPage = typeof body.page === "number" ? Math.max(0, body.page) : 0;
        var matchedTotal = typeof body.totalItems === "number" ? Math.max(0, body.totalItems) : pageItems.length;
        listsCurrentPage = curPage;
        listsLastPageIndex = totalPages > 0 ? (curPage + 1) : 1;
        listsLastPageTotal = Math.max(1, totalPages);
        listsLastMatchedTotal = matchedTotal;

        var finishRender = function (finalItems, isSearchMode) {
          if (seq !== listsSearchSeq) return;
          listsLastItems = finalItems;
          listsLastSummaryKind = isSearchMode ? "search" : (finalItems.length > 0 ? "page" : "none");
          listsLastSummaryCount = isSearchMode ? Math.max(matchedTotal, finalItems.length) : finalItems.length;
          if (!finalItems.length && listsMsg) {
            listsMsg.className = "msg";
            listsMsg.textContent = "";
          } else {
            renderListsSummaryMsg();
          }
          renderListsResultsGrid(finalItems, isSearchMode);
        };

        // When searching inside Karaoke Mugen (or All when Karaoke Mugen is configured) and local
        // cache has fewer than 12 hits, supplement from live kara.moe API (all 24k+ songs).
        if (
          q.length > 0
          && activeListValidation === "all"
          && pageItems.length < 12
          && curPage === 0
          && hasKaramoeCatalog()
          && (activeListId === "all" || activeListId.indexOf("karamoe") === 0)
        ) {
          fetch("/api/v1/search?q=" + encodeURIComponent(q) + "&source=karamoe&limit=36")
            .then(readJsonSafe)
            .then(function (liveRes) {
              if (seq !== listsSearchSeq) return;
              var merged = pageItems.slice();
              var seen = {};
              for (var s = 0; s < merged.length; s++) {
                var u = merged[s] && (merged[s].url || merged[s].sourceUrl);
                if (u) seen[u] = true;
              }
              if (liveRes.status >= 200 && liveRes.status < 300 && liveRes.body && Array.isArray(liveRes.body.results)) {
                var extra = liveRes.body.results;
                for (var k = 0; k < extra.length; k++) {
                  var row = extra[k];
                  if (row && row.url && !seen[row.url]) {
                    seen[row.url] = true;
                    merged.push(row);
                  }
                }
              }
              finishRender(merged, true);
            })
            .catch(function () {
              finishRender(pageItems, true);
            });
          return;
        }

        finishRender(pageItems, q.length > 0);
      }

      function loadServerListsContent() {
        var q = (listsSearchInput && listsSearchInput.value || "").trim();
        var seq = ++listsSearchSeq;
        var stFilter = activeListValidation || "all";
        var cacheKey = activeListId + "|" + stFilter + "|" + q + "|" + String(listsCurrentPage);
        if (listsMsg) {
          listsMsg.className = "msg info";
          listsMsg.textContent = t("listsLoading");
        }
        var cachedPage = listsPageCache[cacheKey];
        if (cachedPage && cachedPage.body && (Date.now() - cachedPage.ts) < 15000) {
          applyCatalogPayload(cachedPage.body, q, seq);
          return;
        }
        var url = "/api/v1/server-lists/catalog?listId=" + encodeURIComponent(activeListId)
          + "&q=" + encodeURIComponent(q)
          + "&status=" + encodeURIComponent(stFilter)
          + "&page=" + String(Math.max(0, listsCurrentPage))
          + "&limit=36";
        fetch(url)
          .then(readJsonSafe)
          .then(function (res) {
            if (seq !== listsSearchSeq) return;
            if (res.status >= 200 && res.status < 300 && res.body) {
              listsPageCache[cacheKey] = { ts: Date.now(), body: res.body };
              applyCatalogPayload(res.body, q, seq);
            } else {
              listsLastSummaryKind = "none";
              if (listsMsg) {
                listsMsg.className = "msg err";
                listsMsg.textContent = extractErrorMsg(res.body, t("errListsLoadFallback", { status: res.status }));
              }
              if (listsResults) clearNode(listsResults);
            }
          })
          .catch(function () {
            if (seq !== listsSearchSeq) return;
            listsLastSummaryKind = "none";
            if (listsMsg) {
              listsMsg.className = "msg err";
              listsMsg.textContent = t("errListsNetwork");
            }
          });
      }

      function loadServerListsIndex(forceRefresh) {
        if (forceRefresh) {
          listsPageCache = {};
        }
        listsCurrentPage = 0;
        loadServerListsContent();
      }

      if (listsSourceChips) {
        listsSourceChips.addEventListener("click", function (ev) {
          var btn = ev.target;
          if (!btn || !btn.getAttribute) return;
          var lid = btn.getAttribute("data-server-list-id");
          if (!lid) return;
          activeListId = lid;
          listsCurrentPage = 0;
          renderListsChips();
          loadServerListsContent();
        });
      }
      bindStatusChipGroup(listsValidationChips, "data-list-status", function (stVal) {
        activeListValidation = stVal;
        listsCurrentPage = 0;
        loadServerListsContent();
      });
      if (listsSearchForm) {
        listsSearchForm.addEventListener("submit", function (ev) {
          ev.preventDefault();
          if (listsSearchDebounceTimer) {
            clearTimeout(listsSearchDebounceTimer);
            listsSearchDebounceTimer = null;
          }
          listsCurrentPage = 0;
          loadServerListsContent();
        });
      }
      if (listsSearchInput) {
        listsSearchInput.addEventListener("input", function () {
          if (listsSearchDebounceTimer) clearTimeout(listsSearchDebounceTimer);
          listsSearchDebounceTimer = setTimeout(function () {
            listsCurrentPage = 0;
            loadServerListsContent();
          }, 350);
        });
      }
      if (listsRefreshBtn) {
        listsRefreshBtn.addEventListener("click", function () {
          loadServerListsIndex(true);
        });
      }
      if (listsPrevBtn) {
        listsPrevBtn.addEventListener("click", function () {
          if (listsCurrentPage > 0) {
            listsCurrentPage -= 1;
            loadServerListsContent();
          }
        });
      }
      if (listsNextBtn) {
        listsNextBtn.addEventListener("click", function () {
          if (listsCurrentPage + 1 < listsLastPageTotal) {
            listsCurrentPage += 1;
            loadServerListsContent();
          }
        });
      }

      function setLanguage(lang, persist) {
        var norm = normalizeLangCode(lang) || "en";
        currentLang = norm;
        if (persist) {
          writeStoredLang(norm);
        }
        applyTranslations();
        updateRoomLabels();
        populateAutoDjPresets();
        renderRadioInWorldBadge();
        renderValidationSummaryBadge(radioValidationBadge, radioValidationSummary);
        renderRadioSummaryMsg();
        if (radioTabLoaded) renderRadioStations();
        renderListsSummaryBadge();
        renderListsSummaryMsg();
        if (listsTabLoaded) {
          renderListsChips();
          renderListsResultsGrid(listsLastItems, listsLastSummaryKind === "search");
        }
        reRenderRoomState();
        reRenderSearchState();
        renderPersonalLibrary();
        renderCatalogSafetyInfo();
        renderItems();
        renderHealthFooter();
      }

      currentLang = detectInitialLang();
      if (langSelect) {
        langSelect.value = currentLang;
        if (typeof langSelect.addEventListener === "function") {
          langSelect.addEventListener("change", function () {
            var next = normalizeLangCode(langSelect.value);
            if (next) {
              setLanguage(next, true);
            }
          });
        }
      }

      applyTranslations();
      initRouteBinding();
      renderRadioInWorldBadge();
      renderListsSummaryBadge();
      renderMaintenanceBanner();
      renderRoomShutdownState();
      renderRoomAutoDjState();
      renderRoomBrandingState();
      renderRoomDisplayControls();
      renderRoomModerationControls();
      renderSearchResults([], "");
      renderPersonalLibrary();
      renderHealthFooter();
      loadHealth();
      loadRoomState();
      startRoomLiveSync();
      loadCommunity();
      loadRadioStations("top", "", true);

      try {
        if (typeof navigator !== "undefined" && navigator && "serviceWorker" in navigator && navigator.serviceWorker && typeof navigator.serviceWorker.register === "function") {
          navigator.serviceWorker.register("/sw.js").catch(function () {});
        }
      } catch (_swErr) {}
    })();
  </script>
</body>
</html>
"""
