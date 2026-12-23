/**
 * Self-contained Telegram Mini App One-Stop Reading Hall & Article Reader (`/reader` & `/reader.js`),
 * served directly from each Cloudflare Worker (`*.workers.dev`) and 100% isolated from the website.
 * - Opened once via Bot Menu Button (`setChatMenuButton`), users can browse AI, Finance, X Leaders,
 *   and 24h Tools continuously without triggering repeated Terms of Service popups.
 */

const READER_HTML = [
  '<!DOCTYPE html>',
  '<html lang="en">',
  '<head>',
  '  <meta charset="utf-8" />',
  '  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0, viewport-fit=cover" />',
  '  <meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex" />',
  '  <title>Radar Reader</title>',
  '  <script src="https://telegram.org/js/telegram-web-app.js"></script>',
  '  <style>',
  '    :root {',
  '      --bg: #ffffff; --bg-elev: #f6f7f9; --bg-quote: #f2f5fb;',
  '      --text: #14171a; --text-soft: #4a5568; --muted: #6e7781;',
  '      --border: rgba(15, 23, 42, 0.09);',
  '      --accent: #2563eb; --accent-soft: rgba(37, 99, 235, 0.12);',
  '      --gold: #d97706; --gold-soft: rgba(217, 119, 6, 0.14);',
  '      --fin-accent: #0f766e; --fin-soft: rgba(15, 118, 110, 0.12);',
  '      --ok: #16a34a; --ok-soft: rgba(22, 163, 74, 0.12);',
  '      --reader-font-size: 17px;',
  '      --safe-top: env(safe-area-inset-top, 0px); --safe-bottom: env(safe-area-inset-bottom, 0px);',
  '    }',
  '    html[data-theme="dark"] {',
  '      --bg: #0f1419; --bg-elev: #171f27; --bg-quote: #182332;',
  '      --text: #f0f4f8; --text-soft: #cfd9e2; --muted: #8b98a5;',
  '      --border: rgba(240, 244, 248, 0.11);',
  '      --accent: #60a5fa; --accent-soft: rgba(96, 165, 250, 0.16);',
  '      --gold: #fbbf24; --gold-soft: rgba(251, 191, 36, 0.16);',
  '      --fin-accent: #2dd4bf; --fin-soft: rgba(45, 212, 191, 0.15);',
  '      --ok: #4ade80; --ok-soft: rgba(74, 222, 128, 0.15);',
  '    }',
  '    * { box-sizing: border-box; }',
  '    html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; line-height: 1.65; }',
  '    body { padding-bottom: calc(84px + var(--safe-bottom)); }',
  '    .topbar { position: sticky; top: 0; z-index: 40; background: color-mix(in srgb, var(--bg) 92%, transparent); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px); border-bottom: 1px solid var(--border); padding-top: var(--safe-top); }',
  '    .topbar-inner { max-width: 720px; margin: 0 auto; padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 6px; }',
  '    .topbar-left { display: flex; align-items: center; gap: 6px; min-width: 0; }',
  '    .icon-btn { appearance: none; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); border-radius: 10px; height: 33px; padding: 0 9px; font-size: 12.5px; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 4px; white-space: nowrap; }',
  '    .icon-btn:active { transform: scale(0.96); }',
  '    .track-pill { display: inline-flex; align-items: center; font-size: 11.5px; font-weight: 800; padding: 4px 9px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }',
  '    .track-pill.fin { background: var(--fin-soft); color: var(--fin-accent); }',
  '    .topbar-right { display: flex; align-items: center; gap: 5px; flex-shrink: 0; }',
  '    .quota-chip { appearance: none; border: 0; font-size: 12px; font-weight: 700; padding: 5px 10px; border-radius: 999px; background: var(--gold-soft); color: var(--gold); white-space: nowrap; cursor: pointer; }',
  '    .quota-chip.cta { background: linear-gradient(135deg, #2563eb, #1d4ed8); color: #fff; }',
  '    .progress-rail { height: 2px; width: 100%; background: transparent; overflow: hidden; }',
  '    .progress-bar { height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent), #06b6d4); transition: width 0.08s linear; }',
  '    .progress-bar.fin { background: linear-gradient(90deg, var(--fin-accent), var(--gold)); }',
  '    .reader-wrap { max-width: 720px; margin: 0 auto; padding: 14px 14px 24px; }',
  '    /* Hall tabs & controls */',
  '    .hall-tabs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin-bottom: 12px; }',
  '    .hall-tab { appearance: none; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text-soft); border-radius: 11px; padding: 8px 4px; font-size: 12px; font-weight: 700; cursor: pointer; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }',
  '    .hall-tab.active { background: var(--accent); color: #fff; border-color: transparent; }',
  '    .hall-tab.active.fin { background: var(--fin-accent); color: #fff; }',
  '    .hall-toolbar { display: flex; gap: 7px; margin-bottom: 12px; }',
  '    .hall-search { flex: 1; min-width: 0; height: 36px; border-radius: 10px; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); padding: 0 11px; font-size: 13.5px; outline: none; }',
  '    .hall-list { display: flex; flex-direction: column; gap: 10px; }',
  '    .hall-card { display: flex; gap: 11px; align-items: stretch; padding: 12px; border-radius: 14px; background: var(--bg-elev); border: 1px solid var(--border); cursor: pointer; transition: transform 0.1s ease; }',
  '    .hall-card:active { transform: scale(0.99); }',
  '    .hall-card-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }',
  '    .hall-card-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11.5px; color: var(--muted); }',
  '    .hall-card-title { font-size: 15px; font-weight: 700; line-height: 1.42; color: var(--text); word-break: break-word; }',
  '    .hall-card-title.redacted { color: var(--muted); font-weight: 600; }',
  '    .hall-thumb { width: 68px; height: 68px; border-radius: 10px; object-fit: cover; flex-shrink: 0; background: var(--bg); }',
  '    .status-pill { padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700; }',
  '    .status-pill.ok { background: var(--ok-soft); color: var(--ok); }',
  '    .status-pill.cost { background: var(--gold-soft); color: var(--gold); }',
  '    .status-pill.vip { background: var(--accent-soft); color: var(--accent); }',
  '    .hall-pager { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 14px; }',
  '    .hall-card-time { font-size: 11.5px; color: var(--muted); font-variant-numeric: tabular-nums; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 2px; }',
  '    .hall-card-time .fresh { color: #16a34a; font-weight: 700; }',
  '    .empty-msg { padding: 28px 16px; text-align: center; color: var(--muted); font-size: 14px; background: var(--bg-elev); border-radius: 14px; }',
  '    /* Skeleton */',
  '    .skel { border-radius: 10px; background: linear-gradient(90deg, var(--bg-elev) 25%, var(--border) 50%, var(--bg-elev) 75%); background-size: 200% 100%; animation: shimmer 1.2s infinite linear; }',
  '    @keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }',
  '    .skel-card { height: 84px; width: 100%; border-radius: 14px; margin-bottom: 10px; }',
  '    /* Article Detail */',
  '    .meta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); margin-bottom: 10px; }',
  '    .badge-chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 6px; font-size: 12px; font-weight: 700; background: var(--bg-elev); color: var(--text); border: 1px solid var(--border); }',
  '    .badge-chip.score { background: var(--gold-soft); color: var(--gold); border-color: transparent; }',
  '    .article-title { font-size: clamp(21px, 5vw, 28px); line-height: 1.32; font-weight: 800; margin: 0 0 14px; color: var(--text); word-break: break-word; }',
  '    .x-author-card { display: flex; padding: 12px 14px; background: var(--bg-elev); border: 1px solid var(--border); border-radius: 14px; margin-bottom: 16px; }',
  '    .x-author-main { display: flex; align-items: center; gap: 10px; }',
  '    .x-avatar { width: 40px; height: 40px; border-radius: 50%; background: linear-gradient(135deg, var(--accent), #0ea5e9); color: #fff; font-weight: 800; font-size: 16px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }',
  '    .x-name { font-weight: 700; font-size: 15px; line-height: 1.25; } .x-handle { font-size: 13px; color: var(--muted); }',
  '    .x-stats { display: flex; flex-wrap: wrap; gap: 12px; font-size: 12.5px; color: var(--muted); margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border); }',
  '    .media-box { margin: 14px 0 18px; border-radius: 14px; overflow: hidden; background: var(--bg-elev); border: 1px solid var(--border); }',
  '    .media-box img { display: block; width: 100%; max-height: 460px; object-fit: cover; cursor: zoom-in; }',
  '    .video-box { margin: 14px 0 18px; border-radius: 14px; overflow: hidden; background: #000; border: 1px solid var(--border); }',
  '    .video-box video { display: block; width: 100%; max-height: 440px; background: #000; }',
  '    .embed-frame { position: relative; width: 100%; padding-top: 56.25%; background: #000; } .embed-frame iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }',
  '    .takeaways-card { background: var(--bg-quote); border-left: 4px solid var(--accent); border-radius: 0 12px 12px 0; padding: 14px 16px; margin: 16px 0 22px; }',
  '    .takeaways-card.fin { border-left-color: var(--fin-accent); }',
  '    .takeaways-title { font-size: 13px; font-weight: 800; letter-spacing: 0.04em; color: var(--accent); margin-bottom: 8px; }',
  '    .takeaways-card.fin .takeaways-title { color: var(--fin-accent); }',
  '    .takeaways-list { margin: 0; padding-left: 20px; } .takeaways-list li { margin-bottom: 7px; font-size: calc(var(--reader-font-size) - 1.5px); line-height: 1.55; color: var(--text-soft); }',
  '    .article-body { font-size: var(--reader-font-size); line-height: 1.78; color: var(--text); word-break: break-word; }',
  '    .article-body p { margin: 0 0 18px; }',
  '    .article-body p.lead-para { font-weight: 500; border-left: 3px solid var(--accent); padding-left: 13px; }',
  '    .article-body p.lead-para.fin { border-left-color: var(--fin-accent); }',
  '    .article-body p.subhead-para { font-weight: 700; font-size: calc(var(--reader-font-size) + 2px); margin-top: 24px; margin-bottom: 10px; }',
  '    .gallery-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin: 20px 0; }',
  '    .gallery-grid .media-box { margin: 0; } .gallery-grid .media-box img { max-height: 280px; }',
  '    .gate-card { margin: 18px 0; padding: 20px 18px; border-radius: 16px; background: var(--bg-elev); border: 1px solid var(--border); }',
  '    .gate-badge { display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; background: var(--gold-soft); color: var(--gold); margin-bottom: 10px; }',
  '    .gate-title { font-size: 19px; font-weight: 800; margin: 0 0 8px; line-height: 1.35; }',
  '    .gate-desc { font-size: 14.5px; color: var(--text-soft); margin: 0 0 18px; line-height: 1.6; }',
  '    .btn-stack { display: flex; flex-direction: column; gap: 10px; }',
  '    .btn-primary { appearance: none; width: 100%; border: 0; border-radius: 12px; padding: 13px 16px; font-size: 15px; font-weight: 700; cursor: pointer; color: #fff; background: linear-gradient(135deg, #2563eb, #1d4ed8); display: inline-flex; align-items: center; justify-content: center; gap: 8px; }',
  '    .btn-primary.fin { background: linear-gradient(135deg, #0f766e, #0d9488); }',
  '    .btn-primary.gold { background: linear-gradient(135deg, #d97706, #b45309); }',
  '    .btn-secondary { appearance: none; width: 100%; border: 1px solid var(--border); background: var(--bg); color: var(--text); border-radius: 12px; padding: 12px 16px; font-size: 14.5px; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }',
  '    .btn-primary:disabled, .btn-secondary:disabled { opacity: 0.6; cursor: wait; }',
  '    .bottom-dock { position: fixed; left: 0; right: 0; bottom: 0; z-index: 35; background: color-mix(in srgb, var(--bg) 92%, transparent); backdrop-filter: blur(14px); border-top: 1px solid var(--border); padding: 10px 14px calc(10px + var(--safe-bottom)); }',
  '    .dock-inner { max-width: 720px; margin: 0 auto; display: flex; gap: 8px; }',
  '    .dock-btn { flex: 1; border-radius: 11px; padding: 10px; font-size: 13.5px; font-weight: 700; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 5px; white-space: nowrap; }',
  '    .dock-btn.primary { background: var(--accent); color: #fff; border-color: transparent; }',
  '    .dock-btn.fin-primary { background: var(--fin-accent); color: #fff; border-color: transparent; }',
  '    .modal-backdrop { position: fixed; inset: 0; z-index: 90; background: rgba(0, 0, 0, 0.56); display: none; align-items: flex-end; justify-content: center; padding: 14px; }',
  '    .modal-backdrop.open { display: flex; }',
  '    .modal-sheet { width: 100%; max-width: 560px; max-height: 78vh; overflow-y: auto; background: var(--bg); color: var(--text); border-radius: 18px; padding: 18px 16px calc(18px + var(--safe-bottom)); border: 1px solid var(--border); }',
  '    .modal-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; } .modal-title { font-size: 16px; font-weight: 800; }',
  '    .lang-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }',
  '    .lang-option { border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); border-radius: 11px; padding: 10px 12px; font-size: 13.5px; font-weight: 600; text-align: left; cursor: pointer; }',
  '    .lang-option.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }',
  '    .lightbox { position: fixed; inset: 0; z-index: 100; background: rgba(0, 0, 0, 0.92); display: none; align-items: center; justify-content: center; padding: 16px; }',
  '    .lightbox.open { display: flex; } .lightbox img { max-width: 100%; max-height: 92vh; border-radius: 8px; object-fit: contain; }',
  '    .hidden { display: none !important; }',
  '    .toast { position: fixed; top: calc(58px + var(--safe-top)); left: 50%; transform: translateX(-50%); z-index: 95; background: rgba(15, 23, 42, 0.92); color: #fff; font-size: 13px; font-weight: 600; padding: 8px 14px; border-radius: 999px; opacity: 0; pointer-events: none; transition: opacity 0.2s ease; }',
  '    .toast.show { opacity: 1; }',
  '  </style>',
  '</head>',
  '<body>',
  '  <header class="topbar">',
  '    <div class="topbar-inner">',
  '      <div class="topbar-left">',
  '        <button id="btn-nav-left" class="icon-btn" type="button" aria-label="Navigation">&larr; <span id="lbl-nav-left">Close</span></button>',
  '        <span id="track-pill" class="track-pill">RADAR</span>',
  '      </div>',
  '      <div class="topbar-right">',
  '        <button id="quota-chip" class="quota-chip hidden" type="button"></button>',
  '        <button id="btn-font-dec" class="icon-btn" type="button">A-</button>',
  '        <button id="btn-font-inc" class="icon-btn" type="button">A+</button>',
  '        <button id="btn-theme" class="icon-btn" type="button">&#9680;</button>',
  '        <button id="btn-lang" class="icon-btn" type="button">&#127760;</button>',
  '      </div>',
  '    </div>',
  '    <div class="progress-rail"><div id="progress-bar" class="progress-bar"></div></div>',
  '  </header>',
  '  <main id="reader-root" class="reader-wrap">',
  '    <div id="skeleton-view"><div class="skel skel-card"></div><div class="skel skel-card"></div><div class="skel skel-card"></div><div class="skel skel-card"></div></div>',
  '    <section id="hall-view" class="hidden">',
  '      <div class="hall-tabs" id="hall-tabs"></div>',
  '      <div class="hall-toolbar" id="hall-toolbar">',
  '        <input id="hall-search-input" class="hall-search" type="search" placeholder="Search keyword..." />',
  '        <button id="hall-search-btn" class="icon-btn" type="button">&#128269;</button>',
  '        <button id="hall-sort-btn" class="icon-btn" type="button">Latest</button>',
  '      </div>',
  '      <div id="hall-list" class="hall-list"></div>',
  '      <div id="hall-pager" class="hall-pager hidden"></div>',
  '    </section>',
  '    <article id="article-view" class="hidden"></article>',
  '    <section id="gate-view" class="hidden"></section>',
  '  </main>',
  '  <footer id="bottom-dock" class="bottom-dock hidden"><div class="dock-inner" id="dock-actions"></div></footer>',
  '  <div id="lang-modal" class="modal-backdrop" role="dialog" aria-modal="true"><div class="modal-sheet"><div class="modal-header"><div id="lbl-lang-modal-title" class="modal-title">Switch Language (15)</div><button id="btn-close-lang" class="icon-btn" type="button">&times;</button></div><div id="lang-grid" class="lang-grid"></div></div></div>',
  '  <div id="lightbox" class="lightbox" role="dialog" aria-modal="true"><img id="lightbox-img" alt="Zoomed visual" /></div>',
  '  <div id="toast" class="toast"></div>',
  '  <script src="/reader.js?v=5"></script>',
  '</body>',
  '</html>',
].join('\n');

const READER_JS = String.raw`(function () {
  "use strict";

  var UI_I18N = {
    en: {
      close: "Close",
      backHall: "Hall",
      hallTitle: "AI RADAR",
      aiTrack: "AI RADAR",
      finTrack: "FINANCE",
      tabNews: "🤖 AI News",
      tabFinance: "💹 Finance",
      tabCeleb: "🗣️ Leaders",
      tabTools: "🛠️ Tools",
      searchPlaceholder: "Search headlines or source...",
      sortLatest: "🕒 Latest",
      sortScore: "⭐ Top Score",
      prevBtn: "← Prev",
      nextBtn: "Next →",
      emptyList: "No matching items found.",
      freeBadge: "Unlocked",
      rereadShort: "0 pts (Read)",
      costBadge: "{cost} pts",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 Sample",
      vipBadge: "VIP",
      checkinHeader: "📅 +10 pts",
      creditsChip: "🎫 {left}/{max}",
      takeaways: "Key Takeaways & 5W1H",
      returnHallBtn: "← Back to List",
      returnBtn: "Close to Telegram",
      needCheckinTitle: "Daily Check-in (+{daily} Free Credits)",
      needCheckinDesc: "Claim today's {daily} free credits to unlock full reports (1-2 pts). Same-day re-reads cost 0 pts.",
      checkinBtn: "Claim +{daily} Credits Now",
      confirmSpendTitle: "Unlock Full Report for {cost} Credits?",
      confirmSpendDesc: "Current balance: {left}/{max} pts. After unlock: {after} pts. Same-day re-reads are free (0 pts).",
      unlockBtn: "Unlock & Read (-{cost} pts)",
      vipUpgradeBtn: "Unlock Unlimited VIP (USDT)",
      insufficientTitle: "Not Enough Daily Credits ({left}/{max} left)",
      insufficientDesc: "This report requires {cost} credits. Reset at 00:00 UTC daily, or upgrade to VIP for unlimited reading.",
      vipOnlyTitle: "VIP Exclusive Intelligence",
      vipOnlyDesc: "Silicon Valley X leader archives and 24h surging tool rankings require active AI VIP membership (#1 daily sample is free).",
      freeSampleBtn: "View Daily Free Sample",
      openInTgTitle: "Open Inside Telegram",
      openInTgDesc: "For subscriber security, this reader opens directly inside your Telegram Bot menu.",
      openBotBtn: "Open Telegram Bot",
      loadErrorTitle: "Unable to Load",
      retryBtn: "Retry",
      langModalTitle: "Choose Reading Language (15)",
      rereadBadge: "Unlocked today (0 pts)",
      sampleBadge: "Daily Free Sample",
      justSpentToast: "Unlocked (-{cost} pts · {left} pts left)",
      checkinToast: "+{daily} credits claimed!",
      langUpdatedToast: "Language updated"
    },
    "zh-hans": {
      close: "关闭",
      backHall: "返回",
      hallTitle: "AI 雷达",
      aiTrack: "AI 雷达",
      finTrack: "宏观财经",
      tabNews: "🤖 AI 资讯",
      tabFinance: "💹 经济财经",
      tabCeleb: "🗣️ 硅谷大V",
      tabTools: "🛠️ 24h 工具",
      searchPlaceholder: "搜标题 / 机构 / 关键词...",
      sortLatest: "🕒 按最新",
      sortScore: "⭐ 按评分",
      prevBtn: "← 上页",
      nextBtn: "下页 →",
      emptyList: "当前筛选下暂无资讯。",
      freeBadge: "已畅读",
      rereadShort: "复读 0分",
      costBadge: "🎫 {cost} 分",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 样板",
      vipBadge: "VIP",
      checkinHeader: "📅 领10分",
      creditsChip: "🎫 {left}/{max}",
      takeaways: "5W1H 核心要点",
      returnHallBtn: "← 返回列表",
      returnBtn: "退出回电报",
      needCheckinTitle: "每日签到领 +{daily} 免费积分",
      needCheckinDesc: "每日零门槛领取 {daily} 积分，解锁本频道付费报道全文（1-2分/篇）；当日复读同篇免费（0分）。",
      checkinBtn: "立即签到领取 +{daily} 积分",
      confirmSpendTitle: "确认消耗 {cost} 积分解锁全文？",
      confirmSpendDesc: "当前可用积分：{left}/{max} 分，解锁后剩余：{after} 分。同一自然日内重复阅读无需再扣分。",
      unlockBtn: "确认解锁并阅读 (-{cost} 分)",
      vipUpgradeBtn: "开通 VIP 免积分畅读 (USDT)",
      insufficientTitle: "今日剩余积分不足（剩余 {left}/{max} 分）",
      insufficientDesc: "本文需要消耗 {cost} 积分。每日 00:00 UTC 自动重置积分，或开通 VIP 无限免积分畅读。",
      vipOnlyTitle: "AI VIP 会员专享栏目",
      vipOnlyDesc: "硅谷大 V 全量原声与 24h 工具榜须开通 AI VIP 解锁观看（每日仅第 1 条 / #10 为免费样板）。",
      freeSampleBtn: "查看今日免费样板",
      openInTgTitle: "请在电报机器人内打开",
      openInTgDesc: "为保护正版与会员权益，阅读器仅通过 Telegram 机器人左下角菜单鉴权打开。",
      openBotBtn: "前往 Telegram 机器人",
      loadErrorTitle: "加载失败",
      retryBtn: "重试",
      langModalTitle: "切换阅读语言（全球 15 语种）",
      rereadBadge: "今日已解锁 · 复读免扣分",
      sampleBadge: "每日免费样板",
      justSpentToast: "已解锁（-{cost} 分 · 余 {left} 分）",
      checkinToast: "签到成功！+{daily} 积分",
      langUpdatedToast: "语言已切换"
    },
    "zh-hant": {
      close: "關閉",
      backHall: "返回",
      hallTitle: "AI 雷達",
      aiTrack: "AI 雷達",
      finTrack: "宏觀財經",
      tabNews: "🤖 AI 資訊",
      tabFinance: "💹 經濟財經",
      tabCeleb: "🗣️ 矽谷大V",
      tabTools: "🛠️ 24h 工具",
      searchPlaceholder: "搜尋標題 / 機構...",
      sortLatest: "🕒 最新",
      sortScore: "⭐ 評分",
      prevBtn: "← 上頁",
      nextBtn: "下頁 →",
      emptyList: "目前無符合項目。",
      freeBadge: "已暢讀",
      rereadShort: "重讀 0分",
      costBadge: "🎫 {cost} 分",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 樣板",
      vipBadge: "VIP",
      checkinHeader: "📅 領10分",
      creditsChip: "🎫 {left}/{max}",
      takeaways: "5W1H 核心要點",
      returnHallBtn: "← 返回列表",
      returnBtn: "退出回電報",
      needCheckinTitle: "每日簽到領 +{daily} 免費積分",
      needCheckinDesc: "每日領取 {daily} 積分，解鎖本頻道付費報告；同日重讀免費。",
      checkinBtn: "立即簽到 +{daily} 積分",
      confirmSpendTitle: "確認消耗 {cost} 積分解鎖全文？",
      confirmSpendDesc: "剩餘 {left}/{max} 分，解鎖後剩餘 {after} 分。",
      unlockBtn: "確認解鎖 (-{cost} 分)",
      vipUpgradeBtn: "開通 VIP 無限暢讀 (USDT)",
      insufficientTitle: "今日積分不足（餘 {left}/{max} 分）",
      insufficientDesc: "每日 00:00 UTC 自動重置，或開通 VIP 暢讀。",
      vipOnlyTitle: "AI VIP 會員專享欄目",
      vipOnlyDesc: "矽谷大 V 與 24h 工具榜須開通 AI VIP 解鎖觀看（每日僅第 1 則 / #10 為免費樣板）。",
      openInTgTitle: "請於 Telegram 內開啟",
      openBotBtn: "前往 Telegram 機器人",
      loadErrorTitle: "載入失敗",
      retryBtn: "重試",
      langModalTitle: "切換語言（15 語種）",
      rereadBadge: "今日已解鎖 · 重讀免費",
      sampleBadge: "每日免費樣板",
      justSpentToast: "已解鎖（-{cost} 分 · 餘 {left} 分）",
      checkinToast: "簽到成功！+{daily} 積分",
      langUpdatedToast: "語言已更新"
    },
    ru: {
      close: "Закрыть",
      backHall: "Зал",
      tabNews: "🤖 ИИ Новости",
      tabFinance: "💹 Финансы",
      tabCeleb: "🗣️ X Лидеры",
      tabTools: "🛠️ Топ-10",
      searchPlaceholder: "Поиск...",
      returnHallBtn: "← В читальный зал",
      returnBtn: "Выйти в Telegram",
      checkinHeader: "📅 +10 б.",
      freeBadge: "Открыто",
      costBadge: "🎫 {cost} б.",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 Проба",
      checkinBtn: "Получить +{daily} б.",
      unlockBtn: "Открыть (-{cost} б.)",
      vipUpgradeBtn: "VIP (USDT)"
    },
    ja: {
      close: "閉じる",
      backHall: "一覧",
      tabNews: "🤖 AIニュース",
      tabFinance: "💹 金融経済",
      tabCeleb: "🗣️ X 賢人",
      tabTools: "🛠️ ツール",
      searchPlaceholder: "検索...",
      returnHallBtn: "← 一覧へ戻る",
      returnBtn: "Telegram に戻る",
      checkinHeader: "📅 +10 pt",
      freeBadge: "閲覧可",
      costBadge: "🎫 {cost} pt",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 試読",
      checkinBtn: "+{daily} pt 受取",
      unlockBtn: "開く (-{cost} pt)",
      vipUpgradeBtn: "VIP (USDT)"
    },
    ko: {
      close: "닫기",
      backHall: "홈",
      tabNews: "🤖 AI 뉴스",
      tabFinance: "💹 금융경제",
      tabCeleb: "🗣️ X 리더",
      tabTools: "🛠️ 툴 TOP10",
      searchPlaceholder: "검색...",
      returnHallBtn: "← 목록으로",
      returnBtn: "Telegram으로",
      checkinHeader: "📅 +10 pt",
      freeBadge: "열람 가능",
      costBadge: "🎫 {cost} pt",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 샘플",
      checkinBtn: "+{daily} pt 받기",
      unlockBtn: "잠금해제 (-{cost} pt)",
      vipUpgradeBtn: "VIP (USDT)"
    },
    es: {
      close: "Cerrar",
      backHall: "Inicio",
      tabNews: "🤖 IA Noticias",
      tabFinance: "💹 Finanzas",
      tabCeleb: "🗣️ Líderes X",
      tabTools: "🛠️ Top Tools",
      searchPlaceholder: "Buscar...",
      returnHallBtn: "← Volver a la sala",
      returnBtn: "Volver a Telegram",
      checkinHeader: "📅 +10 pts",
      freeBadge: "Abierto",
      costBadge: "🎫 {cost} pts",
      vipPill: "🔒 VIP",
      vipUnlockedBadge: "👑 VIP",
      sampleShortBadge: "🎁 Muestra",
      checkinBtn: "Reclamar +{daily} pts",
      unlockBtn: "Desbloquear (-{cost} pts)",
      vipUpgradeBtn: "VIP (USDT)"
    }
  };

  function getStr(lang, key, vars) {
    var clean = String(lang || "en").toLowerCase();
    var table = UI_I18N[clean] || UI_I18N.en;
    var template = table[key] || UI_I18N.en[key] || key;
    if (vars) {
      var ks = Object.keys(vars);
      for (var i = 0; i < ks.length; i += 1) {
        var k = ks[i];
        template = template.replace(new RegExp("\\{" + k + "\\}", "g"), String(vars[k]));
      }
    }
    return template;
  }

  function escapeHtml(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function safeHttpUrl(url) {
    var s = String(url || "").trim();
    if (/^https?:\/\//i.test(s) || s.indexOf("/api/webapp/img") === 0) return s;
    return "";
  }

  function detectClientLang(rawCode) {
    var c = String(rawCode || "en").trim().toLowerCase().replace("_", "-");
    if (c.indexOf("zh-hant") === 0 || c.indexOf("tw") >= 0 || c.indexOf("hk") >= 0 || c.indexOf("mo") >= 0) return "zh-hant";
    if (c.indexOf("zh") === 0) return "zh-hans";
    var base = c.split("-")[0];
    if (["en", "ru", "es", "pt", "ja", "ko", "fr", "de", "ar", "fa", "tr", "id", "vi"].indexOf(base) >= 0) return base;
    return "en";
  }

  var qs = new URLSearchParams(window.location.search);
  var tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
  var hostFin = window.location.hostname.indexOf("macro-finance") >= 0;
  var botTrack = (qs.get("bot") === "finance" || (!qs.get("bot") && hostFin)) ? "finance" : "ai";
  var defaultBot = botTrack === "finance" ? "MacroFinanceRadarBot" : "AINewsRadarxyBot";
  var queryId = qs.get("id") || "";
  var queryStartParam = qs.get("startapp") || qs.get("tgWebAppStartParam") || "";
  var startParam = (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || queryStartParam || "";

  var state = {
    view: (queryId || startParam) ? "article" : "hall",
    tab: botTrack === "finance" ? "finance" : "news",
    page: 1,
    sort: "latest",
    query: "",
    activeArticleId: queryId,
    activeStartParam: startParam,
    lang: qs.get("lang") || detectClientLang((tg && tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code) || navigator.language),
    theme: localStorage.getItem("tg_reader_theme") || (tg && tg.colorScheme === "dark" ? "dark" : "light"),
    fontPx: Math.min(22, Math.max(14, parseInt(localStorage.getItem("tg_reader_font_px") || "17", 10) || 17)),
    lastResponse: null,
    lastFeed: null,
    hallScrollY: 0
  };

  function applyVisualPrefs() {
    document.documentElement.setAttribute("data-theme", state.theme === "dark" ? "dark" : "light");
    document.documentElement.style.setProperty("--reader-font-size", state.fontPx + "px");
    document.documentElement.dir = state.lang === "ar" || state.lang === "fa" ? "rtl" : "ltr";
    document.title = botTrack === "finance" ? "Macro & Finance Radar" : "AI Tech Radar";
    if (tg) {
      var bg = state.theme === "dark" ? "#0f1419" : "#ffffff";
      try { tg.setHeaderColor(bg); tg.setBackgroundColor(bg); } catch (e) {}
    }
    var navLbl = document.getElementById("lbl-nav-left");
    if (navLbl) navLbl.textContent = getStr(state.lang, state.view === "article" ? "backHall" : "close");
    var searchInput = document.getElementById("hall-search-input");
    if (searchInput) searchInput.placeholder = getStr(state.lang, "searchPlaceholder");
    var sortBtn = document.getElementById("hall-sort-btn");
    if (sortBtn) sortBtn.textContent = getStr(state.lang, state.sort === "score" ? "sortScore" : "sortLatest");
    var modalTitle = document.getElementById("lbl-lang-modal-title");
    if (modalTitle) modalTitle.textContent = getStr(state.lang, "langModalTitle");
    if (tg && tg.BackButton) {
      var box = document.getElementById("lightbox");
      if (state.view === "article" || (box && box.classList.contains("open"))) tg.BackButton.show();
      else tg.BackButton.hide();
    }
  }

  function showToast(msg) {
    var el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._timer);
    el._timer = setTimeout(function () { el.classList.remove("show"); }, 2500);
  }

  function closeReaderToTelegram() {
    if (tg && typeof tg.close === "function") { tg.close(); return; }
    if (window.history.length > 1) window.history.back();
  }

  function openTelegramDeepLink(url) {
    var s = String(url || "").trim();
    if (!/^https:\/\/t\.me\//i.test(s)) return;
    if (tg && typeof tg.openTelegramLink === "function") tg.openTelegramLink(s);
    else window.location.href = s;
  }

  function formatCardTime(isoStr, lang) {
    var ms = Date.parse(String(isoStr || ""));
    if (!isFinite(ms)) return { text: "", isFresh: false };
    var d = new Date(ms);
    var pad = function (n) { return (n < 10 ? "0" : "") + n; };
    var stamp = pad(d.getMonth() + 1) + "-" + pad(d.getDate()) + " " + pad(d.getHours()) + ":" + pad(d.getMinutes());
    var diffMins = Math.floor((Date.now() - ms) / 60000);
    var isZh = String(lang || "").toLowerCase().indexOf("zh") === 0;
    var rel = "";
    var isFresh = false;
    if (diffMins >= 0 && diffMins < 60) {
      isFresh = true;
      var m = Math.max(1, diffMins);
      rel = isZh ? (m + "分钟前") : (m + "m ago");
    } else if (diffMins >= 60 && diffMins < 1440) {
      isFresh = diffMins < 180;
      var h = Math.floor(diffMins / 60);
      rel = isZh ? (h + "小时前") : (h + "h ago");
    } else if (diffMins >= 1440 && diffMins < 43200) {
      var days = Math.floor(diffMins / 1440);
      rel = isZh ? (days + "天前") : (days + "d ago");
    }
    return { text: rel ? (stamp + " · " + rel) : stamp, isFresh: isFresh };
  }

  function extractYouTubeEmbedUrl(url) {
    var s = String(url || "").trim();
    var m = s.match(/(?:youtube\.com\/(?:watch\?v=|embed\/|shorts\/)|youtu\.be\/)([A-Za-z0-9_-]{6,})/);
    if (m && m[1]) return "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(m[1]) + "?playsinline=1&rel=0";
    return "";
  }

  async function apiPost(path, payload) {
    var initData = (tg && tg.initData) || "";
    var resp = await fetch(window.location.origin + path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Telegram-Init-Data": initData },
      body: JSON.stringify(Object.assign({ initData: initData }, payload || {}))
    });
    var data = await resp.json().catch(function () { return { ok: false, error: "Invalid server response" }; });
    return { status: resp.status, data: data };
  }

  function updateHeaderBar(data) {
    var isFin = botTrack === "finance" || Boolean(data && data.track === "finance");
    var trackPill = document.getElementById("track-pill");
    var progBar = document.getElementById("progress-bar");
    if (trackPill) {
      trackPill.textContent = getStr(state.lang, isFin ? "finTrack" : "aiTrack");
      trackPill.classList.toggle("fin", isFin);
    }
    if (progBar) progBar.classList.toggle("fin", isFin);

    var quotaChip = document.getElementById("quota-chip");
    if (quotaChip && data) {
      var hasVip = isFin ? Boolean(data.vip && data.vip.finVip) : Boolean(data.vip && data.vip.aiVip);
      if (hasVip) {
        quotaChip.textContent = "👑 " + getStr(state.lang, "vipBadge");
        quotaChip.classList.remove("cta", "hidden");
      } else if (data.quota) {
        if (!data.quota.checkedIn) {
          quotaChip.textContent = getStr(state.lang, "checkinHeader");
          quotaChip.classList.add("cta");
        } else {
          quotaChip.textContent = getStr(state.lang, "creditsChip", { left: data.quota.pointsLeft, max: data.quota.dailyPoints });
          quotaChip.classList.remove("cta");
        }
        quotaChip.classList.remove("hidden");
      }
    }
  }

  function renderLanguageOptions(supportedLangs) {
    var grid = document.getElementById("lang-grid");
    if (!grid) return;
    var list = Array.isArray(supportedLangs) && supportedLangs.length ? supportedLangs : [
      { code: "en", label: "🇺🇸 English" }, { code: "zh-hans", label: "🇨🇳 简体中文" },
      { code: "zh-hant", label: "🇭🇰 繁體中文" }, { code: "ru", label: "🇷🇺 Русский" },
      { code: "ja", label: "🇯🇵 日本語" }, { code: "ko", label: "🇰🇷 한국어" },
      { code: "es", label: "🇪🇸 Español" }, { code: "fr", label: "🇫🇷 Français" },
      { code: "de", label: "🇩🇪 Deutsch" }, { code: "pt", label: "🇧🇷 Português" },
      { code: "ar", label: "🇸🇦 العربية" }, { code: "fa", label: "🇮🇷 فارسی" },
      { code: "tr", label: "🇹🇷 Türkçe" }, { code: "id", label: "🇮🇩 Bahasa Indonesia" },
      { code: "vi", label: "🇻🇳 Tiếng Việt" }
    ];
    grid.innerHTML = list.map(function (item) {
      return '<button class="lang-option ' + (item.code === state.lang ? "active" : "") + '" data-lang="' + escapeHtml(item.code) + '" type="button">' + escapeHtml(item.label) + '</button>';
    }).join("");
  }

  function wireMediaGuards(rootEl) {
    rootEl.querySelectorAll("img").forEach(function (img) {
      img.addEventListener("error", function () {
        var box = img.closest(".media-box");
        if (box) box.style.display = "none"; else img.style.display = "none";
      });
      var zoomSrc = img.getAttribute("data-zoom");
      if (zoomSrc) img.addEventListener("click", function () { openLightbox(zoomSrc); });
    });
  }

  function renderHallView(data) {
    state.lastFeed = data;
    state.lastResponse = data;
    state.view = "hall";
    if (data.lang) state.lang = data.lang;
    applyVisualPrefs();
    updateHeaderBar(data);
    renderLanguageOptions(data.supportedLangs);

    var skel = document.getElementById("skeleton-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    var hallEl = document.getElementById("hall-view");
    var dockEl = document.getElementById("bottom-dock");
    if (skel) skel.classList.add("hidden");
    if (artEl) artEl.classList.add("hidden");
    if (gateEl) gateEl.classList.add("hidden");
    if (dockEl) dockEl.classList.add("hidden");
    if (!hallEl) return;

    var tabsEl = document.getElementById("hall-tabs");
    if (tabsEl) {
      var isFinMode = botTrack === "finance" || data.track === "finance";
      if (isFinMode) {
        tabsEl.classList.add("hidden");
        tabsEl.innerHTML = "";
      } else {
        var tabDefs = [
          { id: "news", key: "tabNews" },
          { id: "celebrity", key: "tabCeleb" },
          { id: "tools", key: "tabTools" }
        ];
        tabsEl.classList.remove("hidden");
        tabsEl.innerHTML = tabDefs.map(function (td) {
          var active = state.tab === td.id;
          var cls = "hall-tab" + (active ? " active" : "");
          return '<button class="' + cls + '" data-tab="' + td.id + '" type="button">' + escapeHtml(getStr(state.lang, td.key)) + "</button>";
        }).join("");
      }
    }

    var toolbar = document.getElementById("hall-toolbar");
    if (toolbar) toolbar.classList.toggle("hidden", state.tab === "tools");
    var sortBtn = document.getElementById("hall-sort-btn");
    if (sortBtn) sortBtn.classList.toggle("hidden", state.tab === "celebrity" || state.tab === "tools");

    var listEl = document.getElementById("hall-list");
    var items = Array.isArray(data.items) ? data.items : [];
    if (listEl) {
      if (!items.length) {
        listEl.innerHTML = '<div class="empty-msg">' + escapeHtml(getStr(state.lang, "emptyList")) + "</div>";
      } else {
        listEl.innerHTML = items.map(function (it) {
          var badgeIcon = it.isFin ? "🏦" : it.category === "celebrity" ? "🗣️" : it.category === "tools" ? "🛠️" : it.isPremium ? "💎" : "⚡";
          var isVipCat = it.category === "celebrity" || it.category === "tools";
          var statusPill = isVipCat
            ? it.vipUnlocked
              ? '<span class="status-pill vip">' + escapeHtml(getStr(state.lang, "vipUnlockedBadge")) + "</span>"
              : it.isSample && it.unlocked
                ? '<span class="status-pill ok">' + escapeHtml(getStr(state.lang, "sampleShortBadge")) + "</span>"
                : '<span class="status-pill vip">' + escapeHtml(getStr(state.lang, "vipPill")) + "</span>"
            : it.unlocked
              ? '<span class="status-pill ok">' + escapeHtml(it.alreadyRead ? getStr(state.lang, "rereadShort") : getStr(state.lang, "freeBadge")) + "</span>"
              : it.vipRequired
                ? '<span class="status-pill vip">' + escapeHtml(getStr(state.lang, "vipPill")) + "</span>"
                : '<span class="status-pill cost">' + escapeHtml(getStr(state.lang, "costBadge", { cost: it.cost || 1 })) + "</span>";
          var scoreTag = it.qualityScore > 0 ? "<span>⭐ " + Math.round(it.qualityScore) + "</span>" : "";
          var timeInfo = formatCardTime(it.publishedAt, state.lang);
          var timeHtml = timeInfo.text
            ? '<span class="' + (timeInfo.isFresh ? "fresh" : "") + '">🕒 ' + escapeHtml(timeInfo.text) + "</span>"
            : "";
          var thumbUrl = safeHttpUrl(it.thumb);
          var thumbHtml = thumbUrl ? '<img class="hall-thumb" src="' + escapeHtml(thumbUrl) + '" alt="" loading="lazy" />' : "";
          return '<div class="hall-card" data-id="' + escapeHtml(it.id) + '">' +
            '<div class="hall-card-body">' +
              '<div class="hall-card-meta"><span>' + badgeIcon + " " + escapeHtml(it.sourceLocalized) + "</span>" + scoreTag + statusPill + "</div>" +
              '<div class="hall-card-title' + (it.redacted ? " redacted" : "") + '">' + escapeHtml(it.title) + "</div>" +
              ((timeHtml || it.xStats) ? '<div class="hall-card-time">' + timeHtml + (it.xStats ? "<span>" + escapeHtml(it.xStats) + "</span>" : "") + "</div>" : "") +
            "</div>" +
            thumbHtml +
          "</div>";
        }).join("");
        wireMediaGuards(listEl);
      }
    }

    var pagerEl = document.getElementById("hall-pager");
    if (pagerEl) {
      if ((data.totalPages || 1) > 1) {
        var prevDis = (data.page || 1) <= 1 ? " disabled" : "";
        var nextDis = (data.page || 1) >= data.totalPages ? " disabled" : "";
        pagerEl.innerHTML =
          '<button id="pager-prev" class="icon-btn"' + prevDis + ' type="button">' + escapeHtml(getStr(state.lang, "prevBtn")) + "</button>" +
          '<span style="font-size:13px;font-weight:700;color:var(--muted);">' + escapeHtml(data.page + " / " + data.totalPages) + "</span>" +
          '<button id="pager-next" class="icon-btn"' + nextDis + ' type="button">' + escapeHtml(getStr(state.lang, "nextBtn")) + "</button>";
        pagerEl.classList.remove("hidden");
        var prevB = document.getElementById("pager-prev");
        var nextB = document.getElementById("pager-next");
        if (prevB) prevB.addEventListener("click", function () { if (state.page > 1) { state.page -= 1; loadHallFeed(); } });
        if (nextB) nextB.addEventListener("click", function () { if (state.page < data.totalPages) { state.page += 1; loadHallFeed(); } });
      } else {
        pagerEl.classList.add("hidden");
      }
    }

    hallEl.classList.remove("hidden");
    window.scrollTo(0, state.hallScrollY || 0);
  }

  async function loadHallFeed() {
    var skel = document.getElementById("skeleton-view");
    var hallEl = document.getElementById("hall-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    if (artEl) artEl.classList.add("hidden");
    if (gateEl) gateEl.classList.add("hidden");
    if (hallEl) hallEl.classList.add("hidden");
    if (skel) skel.classList.remove("hidden");

    var res = await apiPost("/api/webapp/feed", {
      tab: state.tab,
      page: state.page,
      sort: state.sort,
      query: state.query
    });
    if (res.status === 401 || !res.data || !res.data.ok) {
      renderSimpleNotice(getStr(state.lang, "loadErrorTitle"), (res.data && res.data.error) || ("HTTP " + res.status), getStr(state.lang, "retryBtn"), loadHallFeed);
      return;
    }
    renderHallView(res.data);
  }

  async function openHallArticle(articleId, overrideStartParam) {
    state.hallScrollY = window.scrollY || 0;
    state.view = "article";
    state.activeArticleId = articleId || "";
    state.activeStartParam = overrideStartParam || "";
    applyVisualPrefs();

    var skel = document.getElementById("skeleton-view");
    var hallEl = document.getElementById("hall-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    if (hallEl) hallEl.classList.add("hidden");
    if (artEl) artEl.classList.add("hidden");
    if (gateEl) gateEl.classList.add("hidden");
    if (skel) skel.classList.remove("hidden");
    window.scrollTo(0, 0);

    var res = await apiPost("/api/webapp/article", {
      articleId: state.activeArticleId,
      startParam: state.activeStartParam
    });
    if (res.status === 401 || !res.data || !res.data.ok) {
      renderSimpleNotice(getStr(state.lang, "loadErrorTitle"), (res.data && res.data.error) || ("HTTP " + res.status), getStr(state.lang, "returnHallBtn"), returnToHall);
      return;
    }
    handleArticleResponse(res.data);
  }

  function returnToHall() {
    state.view = "hall";
    state.activeArticleId = "";
    state.activeStartParam = "";
    applyVisualPrefs();
    loadHallFeed();
  }

  function renderParagraphsHtml(paragraphs, isFin, isCjk) {
    return (paragraphs || []).map(function (p, idx) {
      var text = String(p || "")
        .replace(/\s*[\[\(（]\s*(?:(?:image|photo|picture|illustration)\s*(?:source|credit)|图片来源|图片说明|图片署名|图源|摄影)\s*[:：]\s*[^\]\)）]{2,90}?\s*[\]\)）]\s*/gi, " ")
        .replace(/(?:^|[\s.!?])(?:image|photo|picture|illustration)\s*(?:source|credit)\s*[:：]\s*[^.\n;!?]{2,90}?(?:\.|$)\s*/gi, " ")
        .replace(/\s*(?:图片来源|图片说明|图片署名|图源)\s*[:：]\s*[^。！？\n]{2,60}?(?:[。.]|$)\s*/g, " ")
        .replace(/\s*Missed\s+Nvidia\s+in\s+2009\?\s*This\s+Rare\s+Signal\s+Is\s+Flashing\s+Again[\s\S]*?(?:Continue\s*[»›]|$)/gi, " ")
        .replace(/\s*(?:2009\s*年错过了英伟达|错过了\s*2009\s*年的英伟达)[？?][\s\S]*?(?:继续阅读\s*[»›]|$)/gi, " ")
        .replace(/\s*(?:###\s*)?(?:Keep\s+reading\s+with\s+THE\s+DECODER\+|使用解码器\+继续阅读)[\s\S]*$/gi, " ")
        .replace(/\s{2,}/g, " ")
        .trim();
      if (!text) return "";
      var isFirst = idx === 0 && (isCjk ? text.length >= 22 : text.length >= 42);
      var isSubhead = idx > 0 && ((isCjk && text.length <= 32 && !/[。！？!?；;：:]$/.test(text)) || (!isCjk && text.length <= 58 && !/[.!?:;]$/.test(text)));
      var cls = isFirst ? ("lead-para" + (isFin ? " fin" : "")) : isSubhead ? "subhead-para" : "";
      return "<p" + (cls ? ' class="' + cls + '"' : "") + ">" + escapeHtml(text) + "</p>";
    }).join("");
  }

  function renderBottomDock(data) {
    var dock = document.getElementById("bottom-dock");
    var inner = document.getElementById("dock-actions");
    if (!dock || !inner) return;
    var isFin = Boolean((data && data.article && data.article.isFin) || (data && data.gate && data.gate.isFin) || botTrack === "finance");
    inner.innerHTML =
      '<button id="dock-hall" class="dock-btn" type="button">' + escapeHtml(getStr(state.lang, "returnHallBtn")) + "</button>" +
      '<button id="dock-close" class="dock-btn ' + (isFin ? "fin-primary" : "primary") + '" type="button">' + escapeHtml(getStr(state.lang, "returnBtn")) + "</button>";
    dock.classList.remove("hidden");

    var hallBtn = document.getElementById("dock-hall");
    if (hallBtn) hallBtn.addEventListener("click", returnToHall);
    var closeBtn = document.getElementById("dock-close");
    if (closeBtn) closeBtn.addEventListener("click", closeReaderToTelegram);
  }

  function renderUnlockedArticle(data) {
    var skel = document.getElementById("skeleton-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    var hallEl = document.getElementById("hall-view");
    if (skel) skel.classList.add("hidden");
    if (gateEl) gateEl.classList.add("hidden");
    if (hallEl) hallEl.classList.add("hidden");
    if (!artEl) return;

    var a = data.article;
    var isFin = Boolean(a.isFin);
    var isCjk = ["zh-hans", "zh-hant", "ja", "ko"].indexOf(state.lang) >= 0;
    var score = Number(a.qualityScore || 0);
    var detailTime = formatCardTime(a.publishedAt, state.lang);
    var dateStr = detailTime.text || String(a.publishedAt || "").replace("T", " ").slice(0, 16);

    var statusBadge = data.accessReason === "already_read_today"
      ? '<span class="badge-chip">♻️ ' + escapeHtml(getStr(state.lang, "rereadBadge")) + "</span>"
      : data.accessReason === "free_sample"
        ? '<span class="badge-chip">🎁 ' + escapeHtml(getStr(state.lang, "sampleBadge")) + "</span>"
        : "";

    var html = '<div class="meta-row">';
    html += '<span class="badge-chip">' + (isFin ? "🏦" : a.isPremium ? "💎" : "⚡") + " " + escapeHtml(a.sourceLocalized || a.source) + "</span>";
    if (score > 0) html += '<span class="badge-chip score">⭐ ' + Math.round(score) + "</span>";
    if (dateStr) html += "<span>🕒 " + escapeHtml(dateStr) + "</span>";
    if (statusBadge) html += statusBadge;
    html += "</div>";

    if (a.category === "celebrity" && a.xMeta) {
      var xm = a.xMeta;
      var initial = escapeHtml((xm.name || "X").slice(0, 1).toUpperCase());
      var stats = [
        xm.likes ? "❤️ " + escapeHtml(xm.likes) : "",
        xm.retweets ? "🔁 " + escapeHtml(xm.retweets) : "",
        xm.comments ? "💬 " + escapeHtml(xm.comments) : "",
        xm.views ? "👁 " + escapeHtml(xm.views) : ""
      ].filter(Boolean);
      html += '<div class="x-author-card"><div style="width:100%"><div class="x-author-main"><div class="x-avatar">' + initial + '</div><div><div class="x-name">' + escapeHtml(xm.name) + (xm.verified ? " ☑️" : "") + '</div><div class="x-handle">' + escapeHtml(xm.handle || "@X") + '</div></div></div>' + (stats.length ? '<div class="x-stats">' + stats.map(function (s) { return "<span>" + s + "</span>"; }).join("") + "</div>" : "") + "</div></div>";
    } else {
      html += '<h1 class="article-title">' + escapeHtml(a.title) + "</h1>";
    }

    var vids = Array.isArray(a.videos) ? a.videos : [];
    for (var i = 0; i < vids.length; i += 1) {
      var v = vids[i];
      var vUrl = safeHttpUrl(v.url);
      if (!vUrl) continue;
      if (v.type === "mp4") {
        var poster = safeHttpUrl(a.coverImage) ? ' poster="' + escapeHtml(a.coverImage) + '"' : "";
        html += '<div class="video-box"><video controls playsinline preload="metadata"' + poster + ' src="' + escapeHtml(vUrl) + '"></video></div>';
      } else {
        var ytEmbed = extractYouTubeEmbedUrl(vUrl);
        if (ytEmbed) {
          html += '<div class="video-box"><div class="embed-frame"><iframe src="' + escapeHtml(ytEmbed) + '" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div></div>';
        }
      }
    }

    var cover = safeHttpUrl(a.coverImage);
    if (cover) {
      html += '<div class="media-box"><img src="' + escapeHtml(cover) + '" alt="' + escapeHtml(a.title) + '" loading="eager" data-zoom="' + escapeHtml(cover) + '" /></div>';
    }

    var bullets = Array.isArray(a.bullets) ? a.bullets.filter(Boolean) : [];
    if (bullets.length) {
      html += '<div class="takeaways-card' + (isFin ? " fin" : "") + '"><div class="takeaways-title">💡 ' + escapeHtml(getStr(state.lang, "takeaways")) + '</div><ol class="takeaways-list">' + bullets.map(function (b) { return "<li>" + escapeHtml(b) + "</li>"; }).join("") + "</ol></div>";
    }

    html += '<div class="article-body">' + renderParagraphsHtml(a.paragraphs, isFin, isCjk) + "</div>";

    var gallery = Array.isArray(a.inlineImages) ? a.inlineImages.map(safeHttpUrl).filter(Boolean) : [];
    if (gallery.length) {
      html += '<div class="gallery-grid">' + gallery.map(function (u) {
        return '<div class="media-box"><img src="' + escapeHtml(u) + '" alt="Article visual" loading="lazy" data-zoom="' + escapeHtml(u) + '" /></div>';
      }).join("") + "</div>";
    }

    artEl.innerHTML = html;
    artEl.classList.remove("hidden");
    wireMediaGuards(artEl);
    renderBottomDock(data);
  }

  function renderGateCard(data) {
    var skel = document.getElementById("skeleton-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    var hallEl = document.getElementById("hall-view");
    if (skel) skel.classList.add("hidden");
    if (artEl) artEl.classList.add("hidden");
    if (hallEl) hallEl.classList.add("hidden");
    if (!gateEl) return;

    var g = data.gate || {};
    var a = data.article || {};
    var q = data.quota || {};
    var links = data.botLinks || {};
    var isFin = Boolean(a.isFin || g.isFin);
    var score = Number(a.qualityScore || 0);
    var title = "";
    var desc = "";
    var buttonsHtml = "";

    if (g.type === "need_checkin") {
      title = getStr(state.lang, "needCheckinTitle", { daily: g.dailyPoints || 10 });
      desc = getStr(state.lang, "needCheckinDesc", { daily: g.dailyPoints || 10 });
      buttonsHtml = '<button id="gate-checkin-btn" class="btn-primary' + (isFin ? " fin" : "") + '" type="button">📅 ' + escapeHtml(getStr(state.lang, "checkinBtn", { daily: g.dailyPoints || 10 })) + '</button><button id="gate-vip-btn" class="btn-secondary" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + "</button>";
    } else if (g.type === "confirm_spend") {
      var after = Math.max(0, Number(q.pointsLeft || 0) - Number(g.cost || 1));
      title = getStr(state.lang, "confirmSpendTitle", { cost: g.cost || 1 });
      desc = getStr(state.lang, "confirmSpendDesc", { left: q.pointsLeft || 0, max: q.dailyPoints || 10, after: after });
      buttonsHtml = '<button id="gate-unlock-btn" class="btn-primary' + (isFin ? " fin" : "") + '" type="button">🔓 ' + escapeHtml(getStr(state.lang, "unlockBtn", { cost: g.cost || 1 })) + '</button><button id="gate-vip-btn" class="btn-secondary" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + "</button>";
    } else if (g.type === "insufficient_credits") {
      title = getStr(state.lang, "insufficientTitle", { left: q.pointsLeft || 0, max: q.dailyPoints || 10 });
      desc = getStr(state.lang, "insufficientDesc", { cost: g.cost || 2 });
      buttonsHtml = '<button id="gate-vip-btn" class="btn-primary gold" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + "</button>";
    } else {
      title = getStr(state.lang, "vipOnlyTitle");
      desc = getStr(state.lang, "vipOnlyDesc");
      buttonsHtml = '<button id="gate-vip-btn" class="btn-primary gold" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + "</button>";
    }

    gateEl.innerHTML = '<div class="meta-row"><span class="badge-chip">' + (isFin ? "🏦" : a.isPremium ? "💎" : "⚡") + " " + escapeHtml(a.sourceLocalized || a.source || "Radar") + "</span>" + (score > 0 ? '<span class="badge-chip score">⭐ ' + Math.round(score) + "</span>" : "") + "</div>" + (a.title ? '<h1 class="article-title">' + escapeHtml(a.title) + "</h1>" : "") + '<div class="gate-card"><div class="gate-badge">' + (g.cost ? "🎫 " + g.cost + " pts" : "👑 VIP") + '</div><h2 class="gate-title">' + escapeHtml(title) + '</h2><p class="gate-desc">' + escapeHtml(desc) + '</p><div class="btn-stack">' + buttonsHtml + "</div></div>";
    gateEl.classList.remove("hidden");

    var checkinBtn = document.getElementById("gate-checkin-btn");
    if (checkinBtn) {
      checkinBtn.addEventListener("click", async function () {
        checkinBtn.disabled = true;
        var res = await apiPost("/api/webapp/checkin", { articleId: state.activeArticleId, startParam: state.activeStartParam });
        checkinBtn.disabled = false;
        if (res.data && res.data.ok) {
          showToast(getStr(state.lang, "checkinToast", { daily: (res.data.quota && res.data.quota.dailyPoints) || 10 }));
          handleArticleResponse(res.data);
        } else {
          showToast((res.data && res.data.error) || getStr(state.lang, "loadErrorTitle"));
        }
      });
    }

    var unlockBtn = document.getElementById("gate-unlock-btn");
    if (unlockBtn) {
      unlockBtn.addEventListener("click", async function () {
        unlockBtn.disabled = true;
        var res = await apiPost("/api/webapp/unlock", { articleId: state.activeArticleId, startParam: state.activeStartParam });
        unlockBtn.disabled = false;
        if (res.data && res.data.ok && res.data.unlocked) {
          showToast(getStr(state.lang, "justSpentToast", { cost: res.data.spentCost || g.cost || 1, left: (res.data.quota && res.data.quota.pointsLeft) || 0 }));
          handleArticleResponse(res.data);
        } else if (res.data && res.data.gate) {
          handleArticleResponse(res.data);
        } else {
          showToast((res.data && res.data.error) || getStr(state.lang, "loadErrorTitle"));
        }
      });
    }

    var vipBtn = document.getElementById("gate-vip-btn");
    if (vipBtn && links.vipUrl) vipBtn.addEventListener("click", function () { openTelegramDeepLink(links.vipUrl); });
    renderBottomDock(data);
  }

  function renderSimpleNotice(title, desc, btnLabel, onClick) {
    var skel = document.getElementById("skeleton-view");
    var hallEl = document.getElementById("hall-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    if (skel) skel.classList.add("hidden");
    if (hallEl) hallEl.classList.add("hidden");
    if (artEl) artEl.classList.add("hidden");
    if (!gateEl) return;
    gateEl.innerHTML = '<div class="gate-card"><h2 class="gate-title">' + escapeHtml(title) + '</h2><p class="gate-desc">' + escapeHtml(desc) + '</p><div class="btn-stack"><button id="notice-cta" class="btn-primary" type="button">' + escapeHtml(btnLabel) + "</button></div></div>";
    gateEl.classList.remove("hidden");
    var cta = document.getElementById("notice-cta");
    if (cta) cta.addEventListener("click", onClick);
  }

  function openLightbox(src) {
    var box = document.getElementById("lightbox");
    var img = document.getElementById("lightbox-img");
    if (!box || !img || !safeHttpUrl(src)) return;
    img.src = src;
    box.classList.add("open");
    if (tg && tg.BackButton) tg.BackButton.show();
  }

  function closeLightbox() {
    var box = document.getElementById("lightbox");
    if (box) box.classList.remove("open");
    applyVisualPrefs();
  }

  function handleArticleResponse(data) {
    state.lastResponse = data;
    state.view = "article";
    if (data.lang) state.lang = data.lang;
    applyVisualPrefs();
    updateHeaderBar(data);
    renderLanguageOptions(data.supportedLangs);

    if (data.actionRedirect && data.redirectUrl) {
      openTelegramDeepLink(data.redirectUrl);
      closeReaderToTelegram();
      return;
    }
    if (data.unlocked && data.article) renderUnlockedArticle(data);
    else if (data.gate) renderGateCard(data);
  }

  async function initApp() {
    applyVisualPrefs();
    if (!tg || !tg.initData) {
      var targetPayload = startParam || (queryId ? "art_" + queryId : "");
      var deepUrl = targetPayload
        ? "https://t.me/" + defaultBot + "?start=" + encodeURIComponent(targetPayload)
        : "https://t.me/" + defaultBot;
      renderSimpleNotice(getStr(state.lang, "openInTgTitle"), getStr(state.lang, "openInTgDesc"), getStr(state.lang, "openBotBtn"), function () { openTelegramDeepLink(deepUrl); });
      return;
    }

    if (state.view === "article") {
      await openHallArticle(state.activeArticleId, state.activeStartParam);
    } else {
      await loadHallFeed();
    }
  }

  function wireControls() {
    if (tg) {
      try {
        tg.ready();
        tg.expand();
        if (tg.BackButton) {
          tg.BackButton.onClick(function () {
            var box = document.getElementById("lightbox");
            if (box && box.classList.contains("open")) closeLightbox();
            else if (state.view === "article") returnToHall();
            else closeReaderToTelegram();
          });
        }
      } catch (e) {}
    }

    var navLeft = document.getElementById("btn-nav-left");
    if (navLeft) navLeft.addEventListener("click", function () {
      if (state.view === "article") returnToHall();
      else closeReaderToTelegram();
    });

    var quotaChip = document.getElementById("quota-chip");
    if (quotaChip) quotaChip.addEventListener("click", async function () {
      if (!quotaChip.classList.contains("cta")) return;
      var res = await apiPost("/api/webapp/checkin", state.view === "article" ? { articleId: state.activeArticleId, startParam: state.activeStartParam } : {});
      if (res.data && res.data.ok) {
        showToast(getStr(state.lang, "checkinToast", { daily: (res.data.quota && res.data.quota.dailyPoints) || 10 }));
        if (state.view === "article") handleArticleResponse(res.data);
        else loadHallFeed();
      }
    });

    var tabsEl = document.getElementById("hall-tabs");
    if (tabsEl) tabsEl.addEventListener("click", function (ev) {
      var btn = ev.target.closest(".hall-tab");
      if (!btn) return;
      var tId = btn.getAttribute("data-tab");
      if (!tId || tId === state.tab) return;
      state.tab = tId;
      state.page = 1;
      state.hallScrollY = 0;
      loadHallFeed();
    });

    var listEl = document.getElementById("hall-list");
    if (listEl) listEl.addEventListener("click", function (ev) {
      var card = ev.target.closest(".hall-card");
      if (!card) return;
      var id = card.getAttribute("data-id");
      if (id) openHallArticle(id, "");
    });

    var searchBtn = document.getElementById("hall-search-btn");
    var searchInput = document.getElementById("hall-search-input");
    if (searchBtn && searchInput) {
      searchBtn.addEventListener("click", function () {
        state.query = searchInput.value.trim();
        state.page = 1;
        state.hallScrollY = 0;
        loadHallFeed();
      });
      searchInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          state.query = searchInput.value.trim();
          state.page = 1;
          state.hallScrollY = 0;
          loadHallFeed();
        }
      });
    }

    var sortBtn = document.getElementById("hall-sort-btn");
    if (sortBtn) sortBtn.addEventListener("click", function () {
      state.sort = state.sort === "score" ? "latest" : "score";
      state.page = 1;
      state.hallScrollY = 0;
      loadHallFeed();
    });

    var fontDec = document.getElementById("btn-font-dec");
    if (fontDec) fontDec.addEventListener("click", function () {
      state.fontPx = Math.max(14, state.fontPx - 1);
      localStorage.setItem("tg_reader_font_px", String(state.fontPx));
      applyVisualPrefs();
    });

    var fontInc = document.getElementById("btn-font-inc");
    if (fontInc) fontInc.addEventListener("click", function () {
      state.fontPx = Math.min(22, state.fontPx + 1);
      localStorage.setItem("tg_reader_font_px", String(state.fontPx));
      applyVisualPrefs();
    });

    var themeBtn = document.getElementById("btn-theme");
    if (themeBtn) themeBtn.addEventListener("click", function () {
      state.theme = state.theme === "dark" ? "light" : "dark";
      localStorage.setItem("tg_reader_theme", state.theme);
      applyVisualPrefs();
    });

    var langModal = document.getElementById("lang-modal");
    var openLang = document.getElementById("btn-lang");
    var closeLang = document.getElementById("btn-close-lang");
    if (openLang && langModal) openLang.addEventListener("click", function () {
      renderLanguageOptions(state.lastResponse && state.lastResponse.supportedLangs);
      langModal.classList.add("open");
    });
    if (closeLang && langModal) closeLang.addEventListener("click", function () { langModal.classList.remove("open"); });
    if (langModal) langModal.addEventListener("click", function (ev) { if (ev.target === langModal) langModal.classList.remove("open"); });

    var langGrid = document.getElementById("lang-grid");
    if (langGrid) langGrid.addEventListener("click", async function (ev) {
      var btn = ev.target.closest(".lang-option");
      if (!btn) return;
      var chosen = btn.getAttribute("data-lang");
      if (!chosen) return;
      if (langModal) langModal.classList.remove("open");
      var payload = state.view === "article"
        ? { lang: chosen, articleId: state.activeArticleId, startParam: state.activeStartParam }
        : { lang: chosen };
      var res = await apiPost("/api/webapp/lang", payload);
      if (res.data && res.data.ok) {
        state.lang = res.data.lang || chosen;
        showToast(getStr(state.lang, "langUpdatedToast"));
        if (state.view === "article") handleArticleResponse(res.data);
        else loadHallFeed();
      } else {
        showToast((res.data && res.data.error) || "Failed to update language");
      }
    });

    var lightbox = document.getElementById("lightbox");
    if (lightbox) lightbox.addEventListener("click", closeLightbox);

    window.addEventListener("scroll", function () {
      if (state.view !== "article") {
        var bar0 = document.getElementById("progress-bar");
        if (bar0) bar0.style.width = "0%";
        return;
      }
      var doc = document.documentElement;
      var maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
      var pct = Math.min(100, Math.max(0, (window.scrollY / maxScroll) * 100));
      var bar = document.getElementById("progress-bar");
      if (bar) bar.style.width = pct.toFixed(1) + "%";
    }, { passive: true });
  }

  document.addEventListener("DOMContentLoaded", function () {
    wireControls();
    initApp();
  });
})();`;

export function serveReaderHtml() {
  return new Response(READER_HTML, {
    status: 200,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "X-Robots-Tag": "noindex, nofollow, noarchive",
      "Cache-Control": "no-store, no-cache, must-revalidate",
    },
  });
}

export function serveReaderJs() {
  return new Response(READER_JS, {
    status: 200,
    headers: {
      "Content-Type": "application/javascript; charset=utf-8",
      "X-Robots-Tag": "noindex, nofollow, noarchive",
      "Cache-Control": "no-store, no-cache, must-revalidate",
    },
  });
}
