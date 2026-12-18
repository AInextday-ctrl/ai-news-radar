/**
 * Self-contained Telegram Mini App Reader HTML & Client JS served directly from
 * each Cloudflare Worker (`/reader` & `/reader.js`), 100% isolated from the
 * public marketing website (`ainewsradar.xyz`).
 */

const READER_HTML = [
  '<!DOCTYPE html>',
  '<html lang="en">',
  '<head>',
  '  <meta charset="utf-8" />',
  '  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0, viewport-fit=cover" />',
  '  <meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex" />',
  '  <title>Telegram Reader</title>',
  '  <script src="https://telegram.org/js/telegram-web-app.js"></script>',
  '  <style>',
  '    :root {',
  '      --bg: #ffffff; --bg-elev: #f6f7f9; --bg-quote: #f2f5fb;',
  '      --text: #14171a; --text-soft: #4a5568; --muted: #6e7781;',
  '      --border: rgba(15, 23, 42, 0.09);',
  '      --accent: #2563eb; --accent-soft: rgba(37, 99, 235, 0.12);',
  '      --gold: #d97706; --gold-soft: rgba(217, 119, 6, 0.14);',
  '      --fin-accent: #0f766e; --fin-soft: rgba(15, 118, 110, 0.12);',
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
  '    }',
  '    * { box-sizing: border-box; }',
  '    html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; line-height: 1.65; }',
  '    body { padding-bottom: calc(88px + var(--safe-bottom)); }',
  '    .topbar { position: sticky; top: 0; z-index: 40; background: color-mix(in srgb, var(--bg) 90%, transparent); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px); border-bottom: 1px solid var(--border); padding-top: var(--safe-top); }',
  '    .topbar-inner { max-width: 720px; margin: 0 auto; padding: 10px 14px; display: flex; align-items: center; justify-content: space-between; gap: 8px; }',
  '    .topbar-left { display: flex; align-items: center; gap: 8px; min-width: 0; }',
  '    .icon-btn { appearance: none; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); border-radius: 10px; height: 34px; padding: 0 10px; font-size: 13px; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 5px; }',
  '    .icon-btn:active { transform: scale(0.96); }',
  '    .track-pill { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }',
  '    .track-pill.fin { background: var(--fin-soft); color: var(--fin-accent); }',
  '    .topbar-right { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }',
  '    .quota-chip { font-size: 12px; font-weight: 700; padding: 4px 9px; border-radius: 999px; background: var(--gold-soft); color: var(--gold); white-space: nowrap; }',
  '    .progress-rail { height: 2px; width: 100%; background: transparent; overflow: hidden; }',
  '    .progress-bar { height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent), #06b6d4); transition: width 0.08s linear; }',
  '    .progress-bar.fin { background: linear-gradient(90deg, var(--fin-accent), var(--gold)); }',
  '    .reader-wrap { max-width: 720px; margin: 0 auto; padding: 18px 18px 24px; }',
  '    .skel { border-radius: 10px; background: linear-gradient(90deg, var(--bg-elev) 25%, var(--border) 50%, var(--bg-elev) 75%); background-size: 200% 100%; animation: shimmer 1.2s infinite linear; }',
  '    @keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }',
  '    .skel-meta { height: 18px; width: 42%; margin-bottom: 14px; } .skel-title { height: 30px; width: 92%; margin-bottom: 10px; } .skel-title-2 { height: 30px; width: 68%; margin-bottom: 22px; } .skel-hero { height: 210px; width: 100%; margin-bottom: 22px; border-radius: 14px; } .skel-line { height: 16px; width: 100%; margin-bottom: 12px; } .skel-line.short { width: 76%; }',
  '    .meta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); margin-bottom: 10px; }',
  '    .badge-chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 6px; font-size: 12px; font-weight: 700; background: var(--bg-elev); color: var(--text); border: 1px solid var(--border); }',
  '    .badge-chip.score { background: var(--gold-soft); color: var(--gold); border-color: transparent; }',
  '    .article-title { font-size: clamp(22px, 5vw, 29px); line-height: 1.32; font-weight: 800; margin: 0 0 14px; color: var(--text); word-break: break-word; }',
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
  '    .gate-card { margin: 24px 0; padding: 22px 20px; border-radius: 16px; background: var(--bg-elev); border: 1px solid var(--border); }',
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
  '        <button id="btn-close-top" class="icon-btn" type="button" aria-label="Back to Telegram"><span>&larr;</span><span id="lbl-back-top">Back</span></button>',
  '        <span id="track-pill" class="track-pill">RADAR READER</span>',
  '      </div>',
  '      <div class="topbar-right">',
  '        <span id="quota-chip" class="quota-chip hidden"></span>',
  '        <button id="btn-font-dec" class="icon-btn" type="button">A-</button>',
  '        <button id="btn-font-inc" class="icon-btn" type="button">A+</button>',
  '        <button id="btn-theme" class="icon-btn" type="button">&#9680;</button>',
  '        <button id="btn-lang" class="icon-btn" type="button">&#127760;</button>',
  '      </div>',
  '    </div>',
  '    <div class="progress-rail"><div id="progress-bar" class="progress-bar"></div></div>',
  '  </header>',
  '  <main id="reader-root" class="reader-wrap">',
  '    <div id="skeleton-view">',
  '      <div class="skel skel-meta"></div><div class="skel skel-title"></div><div class="skel skel-title-2"></div>',
  '      <div class="skel skel-hero"></div><div class="skel skel-line"></div><div class="skel skel-line"></div><div class="skel skel-line short"></div>',
  '    </div>',
  '    <article id="article-view" class="hidden"></article>',
  '    <section id="gate-view" class="hidden"></section>',
  '  </main>',
  '  <footer id="bottom-dock" class="bottom-dock hidden"><div class="dock-inner" id="dock-actions"></div></footer>',
  '  <div id="lang-modal" class="modal-backdrop" role="dialog" aria-modal="true"><div class="modal-sheet"><div class="modal-header"><div id="lbl-lang-modal-title" class="modal-title">Switch Language (15)</div><button id="btn-close-lang" class="icon-btn" type="button">&times;</button></div><div id="lang-grid" class="lang-grid"></div></div></div>',
  '  <div id="lightbox" class="lightbox" role="dialog" aria-modal="true"><img id="lightbox-img" alt="Zoomed visual" /></div>',
  '  <div id="toast" class="toast"></div>',
  '  <script src="/reader.js?v=2"></script>',
  '</body>',
  '</html>',
].join('\n');

const READER_JS = String.raw`(function () {
  "use strict";

  var UI_I18N = {
    en: {
      back: "Back",
      aiTrack: "AI TECH RADAR",
      finTrack: "MACRO FINANCE",
      vipBadge: "VIP",
      creditsChip: "{left}/{max} pts",
      takeaways: "Key Takeaways & 5W1H",
      libraryBtn: "Open Library",
      returnBtn: "Return to Telegram",
      needCheckinTitle: "Daily Check-in (+{daily} Free Credits)",
      needCheckinDesc: "Claim today's {daily} free credits to unlock AI reports (1-2 pts) and Macro Finance reports (2 pts). Re-reading unlocked articles today costs 0 pts.",
      checkinBtn: "Claim +{daily} Credits Now",
      confirmSpendTitle: "Unlock Full Report for {cost} Credits?",
      confirmSpendDesc: "Current balance: {left}/{max} pts. After unlock: {after} pts. Same-day re-reads are free (0 pts). VIP subscribers read credit-free.",
      unlockBtn: "Unlock & Read (-{cost} pts)",
      vipUpgradeBtn: "Unlock Unlimited VIP (USDT)",
      bundleBtn: "30% OFF AI + Finance Dual",
      insufficientTitle: "Not Enough Daily Credits ({left}/{max} left)",
      insufficientDesc: "This report requires {cost} credits. Credits reset automatically every UTC day at 00:00, or upgrade to VIP for unlimited credit-free reading.",
      vipOnlyTitle: "VIP Exclusive Intelligence",
      vipOnlyDesc: "Silicon Valley X leader archives and 24h surging tool rankings are VIP exclusives (1 daily free sample available inside the Bot).",
      freeSampleBtn: "View Daily Free Sample",
      openInTgTitle: "Open Inside Telegram",
      openInTgDesc: "For subscriber security, this reader authenticates your Telegram session directly inside the Bot.",
      openBotBtn: "Open Telegram Bot",
      loadErrorTitle: "Unable to Load Report",
      retryBtn: "Retry",
      langModalTitle: "Choose Reading Language (15)",
      rereadBadge: "Unlocked today (0 pts)",
      sampleBadge: "Daily Free Sample",
      justSpentToast: "Unlocked (-{cost} pts · {left} pts left)",
      checkinToast: "+{daily} credits claimed!",
      langUpdatedToast: "Language updated"
    },
    "zh-hans": {
      back: "返回",
      aiTrack: "AI 前沿雷达",
      finTrack: "全球财经内参",
      vipBadge: "VIP",
      creditsChip: "余 {left}/{max} 分",
      takeaways: "5W1H 核心要点",
      libraryBtn: "返回资讯库",
      returnBtn: "返回电报",
      needCheckinTitle: "每日签到领 +{daily} 免费积分",
      needCheckinDesc: "每日零门槛领取 {daily} 积分，解锁付费财经报告（2分/篇）与前沿 AI 资讯（1-2分/篇）；当日复读同篇免费（0分）。",
      checkinBtn: "立即签到领取 +{daily} 积分",
      confirmSpendTitle: "确认消耗 {cost} 积分解锁全文？",
      confirmSpendDesc: "当前可用积分：{left}/{max} 分，解锁后剩余：{after} 分。同一自然日内重复阅读无需再扣分；开通 VIP 全库免积分畅读。",
      unlockBtn: "确认解锁并阅读 (-{cost} 分)",
      vipUpgradeBtn: "开通 VIP 免积分畅读 (USDT)",
      bundleBtn: "AI + 财经双料 7 折",
      insufficientTitle: "今日剩余积分不足（剩余 {left}/{max} 分）",
      insufficientDesc: "本文需要消耗 {cost} 积分。每日 00:00 UTC 自动重置积分，或开通 VIP 享受全部深度内参无限免积分畅读。",
      vipOnlyTitle: "VIP 会员专享栏目",
      vipOnlyDesc: "硅谷大 V 全量原声与 24h 工具榜属 VIP 专享栏目（Bot 每日提供 1 条免费样板试读）。",
      freeSampleBtn: "查看今日免费样板",
      openInTgTitle: "请在电报内打开阅读器",
      openInTgDesc: "为保障正版内容与会员权益，阅读器仅在 Telegram 机器人会话内鉴权启用。",
      openBotBtn: "前往 Telegram 机器人",
      loadErrorTitle: "内容加载失败",
      retryBtn: "重新加载",
      langModalTitle: "切换阅读语言（全球 15 语种）",
      rereadBadge: "今日已解锁 · 复读免扣分",
      sampleBadge: "每日免费样板",
      justSpentToast: "已解锁（-{cost} 积分 · 剩余 {left} 分）",
      checkinToast: "签到成功！+{daily} 积分",
      langUpdatedToast: "语言已切换"
    },
    "zh-hant": {
      back: "返回",
      aiTrack: "AI 前沿雷達",
      finTrack: "全球財經內參",
      vipBadge: "VIP",
      creditsChip: "餘 {left}/{max} 分",
      takeaways: "5W1H 核心要點",
      libraryBtn: "返回資訊庫",
      returnBtn: "返回電報",
      needCheckinTitle: "每日簽到領 +{daily} 免費積分",
      needCheckinDesc: "每日領取 {daily} 積分，解鎖付費財經報告（2分/篇）與 AI 資訊（1-2分/篇）；當日重讀免費。",
      checkinBtn: "立即簽到領取 +{daily} 積分",
      confirmSpendTitle: "確認消耗 {cost} 積分解鎖全文？",
      confirmSpendDesc: "目前剩餘：{left}/{max} 分，解鎖後剩餘：{after} 分。同日重讀免扣分；開通 VIP 無限暢讀。",
      unlockBtn: "確認解鎖並閱讀 (-{cost} 分)",
      vipUpgradeBtn: "開通 VIP 無限暢讀 (USDT)",
      bundleBtn: "AI + 財經雙料 7 折",
      insufficientTitle: "今日剩餘積分不足（剩餘 {left}/{max} 分）",
      insufficientDesc: "本文需消耗 {cost} 積分。每日 00:00 UTC 自動重置。",
      vipOnlyTitle: "VIP 會員專享欄目",
      vipOnlyDesc: "矽谷大 V 與 24h 工具榜為 VIP 專享內容。",
      freeSampleBtn: "查看免費樣板",
      openInTgTitle: "請於 Telegram 內開啟閱讀器",
      openInTgDesc: "此閱讀器僅於 Telegram 機器人工作階段內安全驗證。",
      openBotBtn: "前往 Telegram 機器人",
      loadErrorTitle: "內容載入失敗",
      retryBtn: "重試",
      langModalTitle: "切換閱讀語言（15 語種）",
      rereadBadge: "今日已解鎖 · 重讀免費",
      sampleBadge: "每日免費樣板",
      justSpentToast: "已解鎖（-{cost} 分 · 剩餘 {left} 分）",
      checkinToast: "簽到成功！+{daily} 積分",
      langUpdatedToast: "語言已更新"
    },
    ru: {
      back: "Назад",
      vipBadge: "VIP",
      creditsChip: "{left}/{max} б.",
      takeaways: "Главное (5W1H)",
      libraryBtn: "Архив",
      returnBtn: "Вернуться в Telegram",
      needCheckinTitle: "Отметка (+{daily} баллов)",
      checkinBtn: "Получить +{daily} баллов",
      confirmSpendTitle: "Открыть за {cost} б.?",
      unlockBtn: "Открыть (-{cost} б.)",
      vipUpgradeBtn: "Оформить VIP (USDT)"
    },
    ja: {
      back: "戻る",
      vipBadge: "VIP",
      creditsChip: "残 {left}/{max}",
      takeaways: "要点まとめ",
      libraryBtn: "アーカイブ",
      returnBtn: "Telegram に戻る",
      checkinBtn: "+{daily} pt を受け取る",
      confirmSpendTitle: "{cost} pt で開きますか？",
      unlockBtn: "開いて読む (-{cost} pt)",
      vipUpgradeBtn: "VIP プラン (USDT)"
    },
    ko: {
      back: "뒤로",
      vipBadge: "VIP",
      creditsChip: "{left}/{max} pt",
      takeaways: "핵심 요약",
      libraryBtn: "아카이브",
      returnBtn: "Telegram으로 돌아가기",
      checkinBtn: "+{daily} pt 받기",
      confirmSpendTitle: "{cost} pt로 여시겠습니까?",
      unlockBtn: "잠금 해제 (-{cost} pt)",
      vipUpgradeBtn: "VIP 구독 (USDT)"
    },
    es: {
      back: "Volver",
      takeaways: "Puntos clave",
      libraryBtn: "Archivo",
      returnBtn: "Volver a Telegram",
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
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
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
    lang: qs.get("lang") || detectClientLang((tg && tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code) || navigator.language),
    theme: localStorage.getItem("tg_reader_theme") || (tg && tg.colorScheme === "dark" ? "dark" : "light"),
    fontPx: Math.min(22, Math.max(14, parseInt(localStorage.getItem("tg_reader_font_px") || "17", 10) || 17)),
    lastResponse: null
  };

  function applyVisualPrefs() {
    document.documentElement.setAttribute("data-theme", state.theme === "dark" ? "dark" : "light");
    document.documentElement.style.setProperty("--reader-font-size", state.fontPx + "px");
    document.documentElement.dir = state.lang === "ar" || state.lang === "fa" ? "rtl" : "ltr";
    if (tg) {
      var bg = state.theme === "dark" ? "#0f1419" : "#ffffff";
      try { tg.setHeaderColor(bg); tg.setBackgroundColor(bg); } catch (e) {}
    }
    var backLbl = document.getElementById("lbl-back-top");
    if (backLbl) backLbl.textContent = getStr(state.lang, "back");
    var modalTitle = document.getElementById("lbl-lang-modal-title");
    if (modalTitle) modalTitle.textContent = getStr(state.lang, "langModalTitle");
  }

  function showToast(msg) {
    var el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._timer);
    el._timer = setTimeout(function () { el.classList.remove("show"); }, 2600);
  }

  function closeReaderToTelegram() {
    if (tg && typeof tg.close === "function") {
      tg.close();
      return;
    }
    if (window.history.length > 1) window.history.back();
  }

  function openTelegramDeepLink(url) {
    var s = String(url || "").trim();
    if (!/^https:\/\/t\.me\//i.test(s)) return;
    if (tg && typeof tg.openTelegramLink === "function") {
      tg.openTelegramLink(s);
    } else {
      window.location.href = s;
    }
  }

  function extractYouTubeEmbedUrl(url) {
    var s = String(url || "").trim();
    var m = s.match(/(?:youtube\.com\/(?:watch\?v=|embed\/|shorts\/)|youtu\.be\/)([A-Za-z0-9_-]{6,})/);
    if (m && m[1]) {
      return "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(m[1]) + "?playsinline=1&rel=0";
    }
    return "";
  }

  async function apiPost(path, payload) {
    var initData = (tg && tg.initData) || "";
    var resp = await fetch(window.location.origin + path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": initData
      },
      body: JSON.stringify(Object.assign({ initData: initData, articleId: queryId, startParam: startParam }, payload || {}))
    });
    var data = await resp.json().catch(function () { return { ok: false, error: "Invalid server response" }; });
    return { status: resp.status, data: data };
  }

  function updateHeaderBar(data) {
    var isFin = Boolean((data && data.article && data.article.isFin) || (data && data.gate && data.gate.isFin) || (data && data.track === "finance") || botTrack === "finance");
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
        quotaChip.classList.remove("hidden");
      } else if (data.quota) {
        quotaChip.textContent = getStr(state.lang, "creditsChip", { left: data.quota.pointsLeft, max: data.quota.dailyPoints });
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

  function renderParagraphsHtml(paragraphs, isFin, isCjk) {
    return (paragraphs || []).map(function (p, idx) {
      var text = String(p || "").trim();
      if (!text) return "";
      var isFirst = idx === 0 && (isCjk ? text.length >= 22 : text.length >= 42);
      var isSubhead = idx > 0 && ((isCjk && text.length <= 32 && !/[。！？!?；;：:]$/.test(text)) || (!isCjk && text.length <= 58 && !/[.!?:;]$/.test(text)));
      var cls = isFirst ? ("lead-para" + (isFin ? " fin" : "")) : isSubhead ? "subhead-para" : "";
      return "<p" + (cls ? ' class="' + cls + '"' : "") + ">" + escapeHtml(text) + "</p>";
    }).join("");
  }

  function renderBottomDock(data, _isUnlocked) {
    var dock = document.getElementById("bottom-dock");
    var inner = document.getElementById("dock-actions");
    if (!dock || !inner) return;
    var isFin = Boolean((data && data.article && data.article.isFin) || (data && data.gate && data.gate.isFin) || botTrack === "finance");
    var links = (data && data.botLinks) || {};
    var btns = [];
    if (links.libraryUrl) {
      btns.push('<button id="dock-library" class="dock-btn" type="button">📚 ' + escapeHtml(getStr(state.lang, "libraryBtn")) + '</button>');
    }
    btns.push('<button id="dock-close" class="dock-btn ' + (isFin ? "fin-primary" : "primary") + '" type="button">&larr; ' + escapeHtml(getStr(state.lang, "returnBtn")) + '</button>');
    inner.innerHTML = btns.join("");
    dock.classList.remove("hidden");

    var libBtn = document.getElementById("dock-library");
    if (libBtn && links.libraryUrl) libBtn.addEventListener("click", function () { openTelegramDeepLink(links.libraryUrl); });
    var closeBtn = document.getElementById("dock-close");
    if (closeBtn) closeBtn.addEventListener("click", closeReaderToTelegram);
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

  function renderUnlockedArticle(data) {
    var skel = document.getElementById("skeleton-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    if (skel) skel.classList.add("hidden");
    if (gateEl) gateEl.classList.add("hidden");
    if (!artEl) return;

    var a = data.article;
    var isFin = Boolean(a.isFin);
    var isCjk = ["zh-hans", "zh-hant", "ja", "ko"].indexOf(state.lang) >= 0;
    var score = Number(a.qualityScore || 0);
    var dateStr = String(a.publishedAt || "").replace("T", " ").slice(0, 16);

    var statusBadge = data.accessReason === "already_read_today"
      ? '<span class="badge-chip">♻️ ' + escapeHtml(getStr(state.lang, "rereadBadge")) + '</span>'
      : data.accessReason === "free_sample"
        ? '<span class="badge-chip">🎁 ' + escapeHtml(getStr(state.lang, "sampleBadge")) + '</span>'
        : "";

    var html = '<div class="meta-row">';
    html += '<span class="badge-chip">' + (isFin ? "🏦" : a.isPremium ? "💎" : "⚡") + " " + escapeHtml(a.sourceLocalized || a.source) + "</span>";
    if (score > 0) html += '<span class="badge-chip score">⭐ ' + Math.round(score) + "</span>";
    if (dateStr) html += "<span>" + escapeHtml(dateStr) + " UTC</span>";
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
    renderBottomDock(data, true);
  }

  function renderGateCard(data) {
    var skel = document.getElementById("skeleton-view");
    var artEl = document.getElementById("article-view");
    var gateEl = document.getElementById("gate-view");
    if (skel) skel.classList.add("hidden");
    if (artEl) artEl.classList.add("hidden");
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
      buttonsHtml = '<button id="gate-vip-btn" class="btn-primary gold" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + '</button><button id="gate-bundle-btn" class="btn-secondary" type="button">🔥 ' + escapeHtml(getStr(state.lang, "bundleBtn")) + "</button>";
    } else {
      title = getStr(state.lang, "vipOnlyTitle");
      desc = getStr(state.lang, "vipOnlyDesc");
      buttonsHtml = '<button id="gate-vip-btn" class="btn-primary gold" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + "</button>" + (links.sampleCelebUrl ? '<button id="gate-sample-btn" class="btn-secondary" type="button">🎁 ' + escapeHtml(getStr(state.lang, "freeSampleBtn")) + "</button>" : "");
    }

    gateEl.innerHTML = '<div class="meta-row"><span class="badge-chip">' + (isFin ? "🏦" : a.isPremium ? "💎" : "⚡") + " " + escapeHtml(a.sourceLocalized || a.source || "Radar") + "</span>" + (score > 0 ? '<span class="badge-chip score">⭐ ' + Math.round(score) + "</span>" : "") + "</div>" + (a.title ? '<h1 class="article-title">' + escapeHtml(a.title) + "</h1>" : "") + '<div class="gate-card"><div class="gate-badge">' + (g.cost ? "🎫 " + g.cost + " pts" : "👑 VIP") + '</div><h2 class="gate-title">' + escapeHtml(title) + '</h2><p class="gate-desc">' + escapeHtml(desc) + '</p><div class="btn-stack">' + buttonsHtml + "</div></div>";
    gateEl.classList.remove("hidden");

    var checkinBtn = document.getElementById("gate-checkin-btn");
    if (checkinBtn) {
      checkinBtn.addEventListener("click", async function () {
        checkinBtn.disabled = true;
        var res = await apiPost("/api/webapp/checkin", {});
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
        var res = await apiPost("/api/webapp/unlock", {});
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
    var bundleBtn = document.getElementById("gate-bundle-btn");
    if (bundleBtn && links.bundleUrl) bundleBtn.addEventListener("click", function () { openTelegramDeepLink(links.bundleUrl); });
    var sampleBtn = document.getElementById("gate-sample-btn");
    if (sampleBtn && links.sampleCelebUrl) sampleBtn.addEventListener("click", function () { openTelegramDeepLink(links.sampleCelebUrl); });
    renderBottomDock(data, false);
  }

  function renderSimpleNotice(title, desc, btnLabel, onClick) {
    var skel = document.getElementById("skeleton-view");
    var gateEl = document.getElementById("gate-view");
    if (skel) skel.classList.add("hidden");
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
    if (tg && tg.BackButton) tg.BackButton.hide();
  }

  function handleArticleResponse(data) {
    state.lastResponse = data;
    if (data.lang) state.lang = data.lang;
    applyVisualPrefs();
    updateHeaderBar(data);
    renderLanguageOptions(data.supportedLangs);

    if (data.actionRedirect && data.redirectUrl) {
      openTelegramDeepLink(data.redirectUrl);
      closeReaderToTelegram();
      return;
    }
    if (data.unlocked && data.article) {
      renderUnlockedArticle(data);
    } else if (data.gate) {
      renderGateCard(data);
    }
  }

  async function loadInitialArticle() {
    applyVisualPrefs();
    if (!tg || !tg.initData) {
      var targetPayload = startParam || (queryId ? "art_" + queryId : "");
      var deepUrl = targetPayload
        ? "https://t.me/" + defaultBot + "?start=" + encodeURIComponent(targetPayload)
        : "https://t.me/" + defaultBot;
      renderSimpleNotice(getStr(state.lang, "openInTgTitle"), getStr(state.lang, "openInTgDesc"), getStr(state.lang, "openBotBtn"), function () { openTelegramDeepLink(deepUrl); });
      return;
    }

    var res = await apiPost("/api/webapp/article", {});
    if (res.status === 401 || !res.data || !res.data.ok) {
      renderSimpleNotice(getStr(state.lang, "loadErrorTitle"), (res.data && res.data.error) || ("HTTP " + res.status), getStr(state.lang, "retryBtn"), function () { window.location.reload(); });
      return;
    }
    handleArticleResponse(res.data);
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
            else closeReaderToTelegram();
          });
        }
      } catch (e) {}
    }

    var closeTop = document.getElementById("btn-close-top");
    if (closeTop) closeTop.addEventListener("click", closeReaderToTelegram);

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
      var res = await apiPost("/api/webapp/lang", { lang: chosen });
      if (res.data && res.data.ok) {
        showToast(getStr(res.data.lang || chosen, "langUpdatedToast"));
        handleArticleResponse(res.data);
      } else {
        showToast((res.data && res.data.error) || "Failed to update language");
      }
    });

    var lightbox = document.getElementById("lightbox");
    if (lightbox) lightbox.addEventListener("click", closeLightbox);

    window.addEventListener("scroll", function () {
      var doc = document.documentElement;
      var maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
      var pct = Math.min(100, Math.max(0, (window.scrollY / maxScroll) * 100));
      var bar = document.getElementById("progress-bar");
      if (bar) bar.style.width = pct.toFixed(1) + "%";
    }, { passive: true });
  }

  document.addEventListener("DOMContentLoaded", function () {
    wireControls();
    loadInitialArticle();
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
