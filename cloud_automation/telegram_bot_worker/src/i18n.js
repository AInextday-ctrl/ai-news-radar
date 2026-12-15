/**
 * Global 15-language i18n engine for Telegram Bot (Default: English).
 * Covers ~95%+ of global Telegram active users:
 * en, zh-hans, zh-hant, ru, es, pt, ja, ko, fr, de, ar, fa, tr, id, vi
 */

export const SUPPORTED_LANGS = [
  { code: "en", label: "🇺🇸 English", nativeName: "English", tgCmdLang: "" },
  { code: "zh-hans", label: "🇨🇳 简体中文", nativeName: "简体中文", tgCmdLang: "zh" },
  { code: "zh-hant", label: "🇭🇰 繁體中文", nativeName: "繁體中文", tgCmdLang: "" },
  { code: "ru", label: "🇷🇺 Русский", nativeName: "Русский", tgCmdLang: "ru" },
  { code: "es", label: "🇪🇸 Español", nativeName: "Español", tgCmdLang: "es" },
  { code: "pt", label: "🇧🇷 Português", nativeName: "Português", tgCmdLang: "pt" },
  { code: "ja", label: "🇯🇵 日本語", nativeName: "日本語", tgCmdLang: "ja" },
  { code: "ko", label: "🇰🇷 한국어", nativeName: "한국어", tgCmdLang: "ko" },
  { code: "fr", label: "🇫🇷 Français", nativeName: "Français", tgCmdLang: "fr" },
  { code: "de", label: "🇩🇪 Deutsch", nativeName: "Deutsch", tgCmdLang: "de" },
  { code: "ar", label: "🇸🇦 العربية", nativeName: "العربية", tgCmdLang: "ar" },
  { code: "fa", label: "🇮🇷 فارسی", nativeName: "فارسی", tgCmdLang: "fa" },
  { code: "tr", label: "🇹🇷 Türkçe", nativeName: "Türkçe", tgCmdLang: "tr" },
  { code: "id", label: "🇮🇩 Bahasa Indonesia", nativeName: "Bahasa Indonesia", tgCmdLang: "id" },
  { code: "vi", label: "🇻🇳 Tiếng Việt", nativeName: "Tiếng Việt", tgCmdLang: "vi" },
];

const LANG_SET = new Set(SUPPORTED_LANGS.map((l) => l.code));

export function detectLanguage(tgLangCode = "") {
  const raw = String(tgLangCode || "").trim().toLowerCase().replace("_", "-");
  if (!raw) return "en";
  if (LANG_SET.has(raw)) return raw;
  if (raw.startsWith("zh")) {
    if (raw.includes("hant") || raw.includes("tw") || raw.includes("hk") || raw.includes("mo")) {
      return "zh-hant";
    }
    return "zh-hans";
  }
  const base = raw.split("-")[0];
  if (LANG_SET.has(base)) return base;
  if (base === "uk" || base === "be" || base === "kk") return "ru";
  if (base === "ms") return "id";
  return "en";
}

export function isCjkLang(lang) {
  return lang === "zh-hans" || lang === "zh-hant" || lang === "ja" || lang === "ko";
}

/**
 * Extracts ONLY the first 3-5 CJK characters (or 3-4 words) for server-side hard-masked teasers.
 */
export function extractTeaserPrefix(title = "", lang = "en") {
  const clean = String(title || "").replace(/\s+/g, " ").trim();
  if (!clean) return "";

  if (isCjkLang(lang)) {
    let out = "";
    let count = 0;
    let i = 0;
    while (i < clean.length && count < 5) {
      const ch = clean[i];
      if (/[A-Za-z0-9]/.test(ch)) {
        let word = "";
        while (i < clean.length && /[A-Za-z0-9._+-]/.test(clean[i])) {
          word += clean[i];
          i += 1;
        }
        out += word;
        count += 2;
      } else {
        out += ch;
        i += 1;
        if (!/\s/.test(ch)) count += 1;
      }
      if (out.length >= 14) break;
    }
    return out.trim();
  }

  const words = clean.split(" ");
  const picked = [];
  let charLen = 0;
  for (const w of words) {
    if (picked.length >= 4) break;
    if (picked.length >= 3 && charLen + w.length > 24) break;
    picked.push(w);
    charLen += w.length + 1;
  }
  return picked.join(" ");
}

/**
 * Server-side HARD title masking for non-VIP teasers.
 */
export function maskTitleForTeaser(title = "", lang = "en") {
  const prefix = extractTeaserPrefix(title, lang);
  return prefix ? `${prefix} ░░░░` : "░░░░";
}

const SOURCE_LOCALIZATION = {
  "zh-hans": {
    Bloomberg: "彭博社",
    "Wall Street Journal": "华尔街日报",
    WSJ: "华尔街日报",
    "Financial Times": "金融时报",
    FT: "金融时报",
    "New York Times": "纽约时报",
    "The New York Times": "纽约时报",
    "Washington Post": "华盛顿邮报",
    "The Washington Post": "华盛顿邮报",
    "The Economist": "经济学人",
    "MIT Technology Review": "MIT 科技评论",
    "Wired AI": "连线 Wired",
    WIRED: "连线 Wired",
    "Business Insider": "商业内幕",
    Fortune: "财富",
    Forbes: "福布斯",
    Reuters: "路透社",
  },
  "zh-hant": {
    Bloomberg: "彭博社",
    "Wall Street Journal": "華爾街日報",
    WSJ: "華爾街日報",
    "Financial Times": "金融時報",
    FT: "金融時報",
    "New York Times": "紐約時報",
    "The New York Times": "紐約時報",
    "Washington Post": "華盛頓郵報",
    "The Washington Post": "華盛頓郵報",
    "The Economist": "經濟學人",
    "MIT Technology Review": "MIT 科技評論",
    "Wired AI": "連線 Wired",
    WIRED: "連線 Wired",
    "Business Insider": "商業內幕",
    Fortune: "財富",
    Forbes: "富比士",
    Reuters: "路透社",
  },
  ja: {
    Bloomberg: "ブルームバーグ",
    "Wall Street Journal": "WSJ",
    "Financial Times": "フィナンシャル・タイムズ",
    "New York Times": "NYタイムズ",
    Reuters: "ロイター",
  },
  ko: {
    Bloomberg: "블룸버그",
    "Wall Street Journal": "월스트리트저널",
    "Financial Times": "파이낸셜타임스",
    Reuters: "로이터",
  },
};

export function localizeSource(source = "", lang = "en") {
  let s = String(source || "").trim();
  if (s) {
    s = s.replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X");
  }
  const map = SOURCE_LOCALIZATION[lang];
  if (map && map[s]) return map[s];
  return s || "AI Radar";
}

// Base English dictionary (every other language inherits missing keys cleanly from EN)
const EN = {
  appName: "AI News Radar",
  // Persistent bottom keyboard buttons (zero-command UX)
  kbCheckin: "📅 Daily Check-in",
  kbToday: "📰 Today 2+5",
  kbPremium: "💎 Paywall Deep",
  kbCelebs: "🗣️ AI Leaders",
  kbTools: "🔥 24h Surging Tools",
  kbFreebies: "🆓 Free Alts & Apps",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Language",

  // Inline buttons
  btnCheckin: "📅 Daily Check-in (Free 2+5)",
  btnToday: "📰 Today's AI Briefing",
  btnVip: "👑 Unlock VIP (USDT)",
  btnLang: "🌐 Switch Language",
  btnGuide: "❓ Quick Guide",
  btnSearch: "🔍 Search Archive",
  btnPaidCheck: "✅ I've Paid — Verify Now",
  btnSubmitTx: "📎 Submit TxHash",
  btnCancelOrder: "❌ Cancel Order",
  btnJoinVipGroup: "🚀 Join Private VIP Channel",
  btnToggleRealtimeOn: "🔔 Real-time Alerts: ON",
  btnToggleRealtimeOff: "🔕 Real-time Alerts: OFF",
  btnReadSource: "🔗 Original Source",
  btnPrev: "⬅️ Prev Page",
  btnNext: "Next Page ➡️",
  btnBackToday: "📋 Back to Today's List",

  // Welcome & pinned channel panel
  welcomeDm:
    "👋 Welcome to <b>AI News Radar</b>!\n\n" +
    "<i>1 channel replaces $1,500+/yr of Bloomberg, WSJ &amp; FT subscriptions — 100% AI signal, zero spam.</i>\n\n" +
    "• <b>Free Daily Check-in</b>: Unlock top <b>2 Paywalled AI reports</b> (Bloomberg / WSJ / FT) + <b>5 AI Headlines</b> with full images, 5W1H takeaways &amp; native translation.\n" +
    "• <b>VIP Members</b>: Skip paywalls on ALL 39 top AI sources, deduplicated priority alerts (with custom quiet hours), Silicon Valley X leader threads, 24h surging tools &amp; legal free alternatives, plus archive search.\n\n" +
    "👇 No commands to memorize — just tap the buttons below anytime!",
  pinnedGroupPanel:
    "📌 <b>AI News Radar — Channel Quick Navigation</b>\n" +
    "<i>1 Channel Replaces $1,500+/yr of Bloomberg/WSJ/FT · 100% AI Signal · Zero Duplicate Spam</i>\n\n" +
    "📅 <b>Daily Check-in</b>: Claim <b>2 Paywalled Reports</b> (Bloomberg/WSJ/FT) + <b>5 AI News</b> free every day\n" +
    "👆 <b>Direct Read</b>: Tap any headline in this channel to read full images, 5W1H facts &amp; native translation\n" +
    "👑 <b>VIP Pass</b>: Priority alerts + unlock all masked paywalled stories, X leaders, 24h tools &amp; <code>/search</code>",
  groupNewMemberWelcome:
    "👋 Welcome {name}! Tap any headline in this channel to read full AI news in your language, or use the buttons below (no commands needed):",

  // Guide
  guideText:
    "📖 <b>How to Use AI News Radar (Zero Commands Needed)</b>\n\n" +
    "1️⃣ <b>Tap Any Headline</b> in the channel or Bot list to open full text + 5W1H takeaways + images.\n" +
    "2️⃣ <b>Daily Check-in</b> (📅 button): Unlocks <b>2 Paywalled</b> (Bloomberg/WSJ/FT) + <b>5 Standard AI News</b> free every UTC day.\n" +
    "3️⃣ <b>Switch Language</b> (🌐 button): Supports 15 global languages with instant translation.\n" +
    "4️⃣ <b>VIP Membership</b> (👑 button): Replace $1,500+/yr media paywalls — deduplicated priority alerts + all Bloomberg/WSJ/FT stories + Silicon Valley X threads + 24h surging tools &amp; free alternatives + <code>/search keyword</code>.",

  // Language picker
  chooseLangTitle: "🌐 <b>Choose your preferred language</b>\n<i>Your choice applies to menus, daily briefings, and full article translations.</i>",
  langUpdated: "✅ Language switched to <b>{langName}</b>! All menus and articles will now appear in your chosen language.",

  // Check-in & Quotas
  checkinSuccess:
    "✅ <b>Daily Check-in Complete!</b> (Streak: <b>{streak}</b> day(s))\n" +
    "🎁 Today's free quota unlocked: <b>{premLeft}/{premMax}</b> Paywall Deep + <b>{stdLeft}/{stdMax}</b> AI Headlines.\n\n" +
    "👇 Tap any headline below to read full text & images:",
  checkinAlready:
    "📅 You already checked in today! (Streak: <b>{streak}</b> day(s))\n" +
    "Remaining today: <b>{premLeft}/{premMax}</b> Paywall Deep · <b>{stdLeft}/{stdMax}</b> AI Headlines.",
  needCheckinFirst:
    "📅 <b>Daily Check-in Required</b>\n\n" +
    "Tap the button below to claim today's free quota (<b>2 Paywalled Bloomberg/WSJ/FT + 5 AI News</b>) — this article will open immediately right after!",
  quotaReached:
    "🔒 <b>Today's Free Quota Used</b> ({used}/{max} {tierName})\n\n" +
    "{vipBanner}\n\n" +
    "⚡ Skip $1,500+/yr paywalls — upgrade to VIP with <b>USDT / USDC (Base or TRC20)</b> for auto-activation in ~10s, no KYC required!",
  vipOnlyFeature:
    "👑 <b>VIP Exclusive Intelligence</b>\n\n" +
    "Full Silicon Valley AI Leader threads, 24h Surging AI Tools, Verified Free Alternatives, and Archive Search are unlocked for VIP members.\n\n" +
    "{vipBanner}",

  // Tier names
  tierPremium: "Paywall Deep",
  tierStandard: "AI Headlines",

  // Digest & List formatting
  digestHeader: "<b>𝗔𝗜 𝗡𝗘𝗪𝗦 𝗥𝗔𝗗𝗔𝗥</b>  ·  <code>{slotLabel}</code>",
  sectionPremiumFree: "💎 <b>PAYWALL DEEP</b>  <i>Free {n}/day</i>",
  sectionStandardFree: "⚡ <b>AI HEADLINES</b>  <i>Free {n}/day</i>",
  sectionMaskedVip: "🔒 <b>VIP CLASSIFIED</b>  <i>Tap to unlock</i>",
  vipBannerHeader: "👑 <b>Unlock Full VIP · Skip $1,500+/yr Paywalls</b>",
  vipBannerPaywallLine: "<b>Paywall Deep</b>  <b>+{count}</b> more locked ({hours}h)\n{breakdown}",
  vipBannerExtrasLine: "<b>Included in 1 VIP Pass</b>\nDeduplicated Priority Alerts (Custom DND) · AI Leaders on X · 24h Surging Tools &amp; Free Alts · 15-Lang Full Text · Archive Search",
  vipBannerSimple: "• Replace Bloomberg / WSJ / FT paywalls + deduplicated AI alerts + AI Leaders, 24h Tools & Archive Search",
  vipRealtimeBadge: "🚨 <b>[VIP Priority AI Alert]</b>",
  publicFlashHeader: "⚡ <b>LIVE AI FLASH</b>  ·  <code>Just In</code>",
  publicFlashMoreHeader: "🔒 <b>More Just-In Reports</b>  <i>(VIP only — tap to unlock)</i>",
  realtimeVipOnlyNotice:
    "🔒 <b>Live Real-Time Report — VIP Exclusive</b>\n\n" +
    "Full details, 5W1H takeaways &amp; images of live channel flash alerts are unlocked exclusively for <b>VIP members</b>.\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>Tip: Free members can still tap 📅 Daily Check-in to read today's 2+5 curated briefing for free!</i>",
  vipLockedArticleNotice:
    "🔒 <b>VIP Exclusive Report</b>\n\n" +
    "This masked or extended report is locked for <b>VIP members</b>.\n" +
    "Free members who check in can read today's latest curated <b>2 Paywall Deep + 5 AI Headlines</b> in 📰 Today 2+5.\n\n" +
    "{vipBanner}",

  // Article detail
  keyTakeaways: "💡 <b>Key Takeaways</b>",
  translatingHint: "🌐 Translating into your language, one moment...",
  articleNotFound: "⚠️ Article not found or expired. Tap 📰 Today 2+5 for the latest news.",
  vipActiveBadge: "👑 VIP Active (expires: {date} UTC)",
  freeStatusBadge: "🆓 Free Member · Today: {premLeft}/{premMax} Paywall, {stdLeft}/{stdMax} AI News",

  // VIP & Payments
  vipMenuTitle:
    "👑 <b>AI News Radar VIP · Replace $1,500+/yr of Paywalls</b>\n\n" +
    "<i>Why pay $35–$75/mo per outlet and drown in off-topic finance noise?</i>\n" +
    "• <b>39 Top AI Sources Unlocked</b>: Full Bloomberg, WSJ, FT, NYT, Wired &amp; lab blogs — read directly in Telegram, zero paywall walls\n" +
    "• <b>100% AI Signal · Zero Duplicate Spam</b>: Authority-first deduplication + custom local DND quiet hours &amp; morning catch-up\n" +
    "• <b>Silicon Valley X &amp; 24h Tool Radar</b>: Original AI leader posts, 24h surging tools, legal free alternatives &amp; full <code>/search</code>\n" +
    "• <b>15 Languages Native Reading</b>: 5W1H executive takeaways + clean full-text translation in seconds\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>Anonymous Auto-Activation via USDT / USDC</b> (No KYC · Base fee &lt;$0.01 · activates in ~10s):",
  foundingOpenText: "🔥 <b>Founding Member Early-Bird:</b> <b>{left}/{limit}</b> discounted slots left!",
  foundingClosedText: "💎 <b>Standard VIP Plans</b>",
  planMonthBtn: "📅 30 Days — {price} USDT",
  planQuarterBtn: "🔥 90 Days — {price} USDT (${avg}/mo · Popular)",
  planYearBtn: "👑 365 Days — {price} USDT (${avg}/mo · Best Value)",
  chooseNetworkTitle:
    "💳 <b>Select Payment Network</b> ({planLabel} · <b>{price} USDT</b>)\n\n" +
    "• <b>Base (USDC / USDT)</b>: Gas fee &lt; $0.01, ~5s confirmation (<b>Recommended for fast low-fee payment</b>)\n" +
    "• <b>TRON (TRC20 USDT)</b>: Widely supported on all exchanges (~$1-$2 network fee)",
  orderCreated:
    "🧾 <b>VIP Payment Invoice</b> (Order <code>{orderId}</code>)\n\n" +
    "• Plan: <b>{planLabel}</b> ({days} days)\n" +
    "• Network: <b>{networkLabel}</b>\n" +
    "• Wallet Address (tap to copy):\n<code>{address}</code>\n\n" +
    "⚠️ <b>IMPORTANT — Send EXACT Amount:</b>\n" +
    "👉 <code>{payAmount}</code> <b>{symbol}</b>\n" +
    "<i>(The exact 4-decimal suffix uniquely identifies your order automatically.)</i>\n\n" +
    "⏳ Valid for <b>30 minutes</b>. After transferring, wait ~1 min for auto-activation or tap <b>Verify Now</b>.",
  orderPaidSuccess:
    "🎉 <b>Payment Confirmed! Welcome to VIP!</b>\n\n" +
    "• TxHash: <code>{txHash}</code>\n" +
    "• VIP Valid Until: <b>{vipUntil} UTC</b>\n\n" +
    "✅ You now have unlimited access to all paywalled reports, real-time alerts, AI leaders, tools, prompts, and <code>/search</code>!",
  orderStillPending:
    "⏳ Payment not detected on-chain yet for <code>{payAmount} {symbol}</code>.\n" +
    "If you just sent it, wait 15–30 seconds and tap Verify again. Sent a slightly different amount? Tap <b>Submit TxHash</b>.",
  askTxHashPrompt:
    "📎 Reply with your transaction hash (<b>TxHash</b>) in this chat (e.g. <code>0x...</code> for Base or 64-char hex for TRON) and I will verify it on-chain immediately.",
  txVerifyFailed: "❌ Could not match that TxHash to an unused transfer to our wallet. Please check the hash & network or contact support.",
  orderCancelled: "🗑️ Pending order cancelled. You can create a new order anytime from 👑 VIP.",
  walletNotConfigured: "⚠️ Payment wallet for this network is not configured yet. Please try another network or contact admin.",

  // Search & Extras
  searchPrompt: "🔍 Send <code>/search keyword</code> (e.g. <code>/search OpenAI</code> or <code>/search DeepSeek</code>) to search the full AI archive.",
  searchNoResults: "🔍 No results found for <b>{query}</b>.",
  searchResultsHeader: "🔍 <b>Archive Search: {query}</b> (tap any title to read):",
  btnToolsTab: "🔥 24h Surging",
  btnFreebiesTab: "🆓 Free Alts",
  btnConsumerTab: "✨ Instant AI",
  btnPlaybooksTab: "💰 Playbooks",
  btnCelebsTab: "🗣️ AI Leaders",
  btnPromptsTab: "🧠 Prompts",
  toolsRankHeader: "🔥 <b>24H GLOBAL SURGING AI TOOLS</b>  ·  <code>TOP 10</code>\n<i>Daily radar: GitHub Daily · Hugging Face · Product Hunt · Show HN</i>",
  toolsFreeSampleTitle: "🎁 <b>TOP 10 Free Daily Preview</b>  <i>(Only #10 revealed free — tap to inspect!)</i>",
  toolsUnlockLink: "🔒 Unlock Tool",
  freebiesHeader: "🆓 <b>100% LEGAL FREE ALTERNATIVES &amp; PERKS</b>\n<i>Replace expensive subscriptions ($10–$50/mo) legally — zero piracy risk</i>",
  freebiesSampleTitle: "🎁 <b>Free Sample Preview</b>  <i>(Tap to try this legal free alternative!)</i>",
  freebiesUnlockLink: "🔒 Unlock Free Alt",
  consumerHeader: "✨ <b>ZERO-CODE INSTANT AI APPS</b>\n<i>Open in browser &amp; use in 30s — zero coding or installation</i>",
  consumerSampleTitle: "🎁 <b>Free Sample Preview</b>  <i>(Tap to open this instant browser AI app!)</i>",
  consumerUnlockLink: "🔒 Unlock App",
  playbooksHeader: "💰 <b>AI PLAYBOOKS &amp; SIDE-HUSTLE TEMPLATES</b>\n<i>Copy-paste prompts for traffic, e-commerce, finance &amp; career</i>",
  playbooksSampleTitle: "🎁 <b>Free Sample Playbook</b>  <i>(Tap to copy this full prompt template!)</i>",
  playbooksUnlockLink: "🔒 Unlock Full Prompt",
  celebsHeader: "🗣️ <b>SILICON VALLEY AI LEADERS</b>  ·  <code>Live Feed</code>",
  promptsHeader: "🧠 <b>CURATED AI PROMPTS &amp; WORKFLOWS</b>",
  realtimeToggled: "✅ Real-time VIP push alerts are now: <b>{state}</b>.",

  // Expiry & Cron
  vipExpiringSoon:
    "⏰ <b>VIP Reminder:</b> Your AI News Radar VIP expires in <b>{daysLeft} day(s)</b> ({vipUntil} UTC).\n" +
    "Tap 👑 VIP below to renew seamlessly without losing real-time alerts!",
  vipExpiredNotice:
    "ℹ️ Your AI News Radar VIP membership has expired.\n" +
    "You can still use 📅 Daily Check-in for free 2+5 news, or tap 👑 VIP anytime to reactivate immediately!",
};

// Native localized overrides for key high-traffic Telegram languages
const ZH_HANS = {
  appName: "AI 情报雷达",
  kbCheckin: "📅 每日签到",
  kbToday: "📰 今日 2+5",
  kbPremium: "💎 付费墙深度",
  kbCelebs: "🗣️ 硅谷大V原声",
  kbTools: "🔥 24h 飙升工具",
  kbFreebies: "🆓 免费平替 & 神器",
  kbVip: "👑 VIP / 状态",
  kbLang: "🌐 切换语言",

  btnCheckin: "📅 每日签到 (免费领 2+5)",
  btnToday: "📰 今日 AI 精选",
  btnVip: "👑 开通 VIP (USDT 秒生效)",
  btnLang: "🌐 切换语言 / Language",
  btnGuide: "❓ 使用指南",
  btnSearch: "🔍 搜索全库归档",
  btnPaidCheck: "✅ 我已转账，立即核验",
  btnSubmitTx: "📎 提交交易哈希 (TxHash)",
  btnCancelOrder: "❌ 取消订单",
  btnJoinVipGroup: "🚀 加入 VIP 专属情报频道",
  btnToggleRealtimeOn: "🔔 实时突发推送：已开启",
  btnToggleRealtimeOff: "🔕 实时突发推送：已关闭",
  btnReadSource: "🔗 查看信源原文",
  btnPrev: "⬅️ 上一页",
  btnNext: "下一页 ➡️",
  btnBackToday: "📋 返回今日清单",

  welcomeDm:
    "👋 欢迎来到 <b>AI 情报雷达 (AI News Radar)</b>！\n\n" +
    "<i>1 个频道替代每年 $1,500+ 的彭博 / WSJ / FT 高价订阅 — 100% AI 垂直降噪，绝不跨源刷屏。</i>\n\n" +
    "• <b>每日免费签到</b>：每天免费领取 <b>2 篇顶级付费墙 AI 深度报道</b>（彭博社 / 华尔街日报 / 金融时报）＋ <b>5 篇实时 AI 快讯</b>完整图文与 5W1H 要点。\n" +
    "• <b>VIP 会员</b>：全量直读 39 家顶级信源免撞付费墙、同题去重优先快报（支持自定义免打扰）、硅谷大 V X 原声、24h 飙升工具与严选免费平替、全库检索。\n\n" +
    "👇 <b>无需记忆任何口令</b>，直接点击下方常驻菜单按钮即可使用！",
  pinnedGroupPanel:
    "📌 <b>AI 情报雷达 · 频道快捷导航面板</b>\n" +
    "<i>1 个频道替代 $1,500+/年 彭博/WSJ/FT · 100% AI 垂直降噪 · 同题不刷屏</i>\n\n" +
    "📅 <b>每日签到</b>：每天免费领 <b>2 篇付费深度（彭博/华尔街/FT）+ 5 篇 AI 快讯</b>\n" +
    "👆 <b>标题直点</b>：直接点击频道里任意蓝色标题，立即查看对应母语的完整图文与 5W1H 事实要点\n" +
    "👑 <b>VIP 会员</b>：同题去重优先快报 + 全量免墙直读 + 硅谷大 V X 原声 + 24h 工具榜与 <code>/search</code>",
  groupNewMemberWelcome:
    "👋 欢迎关注 AI 情报雷达！点击频道内任意标题即可查看完整图文，或直接点击下方按钮（无需记口令）：",

  guideText:
    "📖 <b>AI 情报雷达极速指南（零口令操作）</b>\n\n" +
    "1️⃣ <b>直接点标题</b>：点击频道或列表中的任意蓝色标题，立即展开高清配图＋5W1H 核心要点＋完整母语正文。\n" +
    "2️⃣ <b>每日签到</b>（点底部 📅）：每天免费解锁 <b>2 篇付费墙媒体 + 5 篇普通 AI 资讯</b>，当天重看同一篇不扣次数。\n" +
    "3️⃣ <b>随时切语言</b>（点 🌐）：支持全球 15 种电报主力语言实时切换。\n" +
    "4️⃣ <b>VIP 特权</b>（点 👑）：1 份订阅替代彭博/WSJ/FT 等高价外媒，享同题去重优先快报（可设免打扰）、硅谷大 V 原声、24h 飙升工具与免费平替，以及 <code>/search 关键词</code>。",

  chooseLangTitle: "🌐 <b>请选择你的对话与阅读语言</b>\n<i>切换后，菜单、每日推送与文章图文都将自动使用你选择的语言。</i>",
  langUpdated: "✅ 已将语言切换为 <b>{langName}</b>！后续菜单与资讯图文都将按此语言呈现。",

  checkinSuccess:
    "✅ <b>每日签到成功！</b>（已连续签到 <b>{streak}</b> 天）\n" +
    "🎁 今日免费阅读额度已到账：<b>{premLeft}/{premMax}</b> 篇付费墙深度 ＋ <b>{stdLeft}/{stdMax}</b> 篇 AI 快讯。\n\n" +
    "👇 直接点击下方任意标题阅读完整图文：",
  checkinAlready:
    "📅 你今天已经签到过啦！（已连续签到 <b>{streak}</b> 天）\n" +
    "今日剩余免费额度：<b>{premLeft}/{premMax}</b> 篇付费源 · <b>{stdLeft}/{stdMax}</b> 篇 AI 快讯。",
  needCheckinFirst:
    "📅 <b>请先一键免费签到</b>\n\n" +
    "点击下方按钮领取今日免费额度（<b>2 篇彭博/华尔街/FT 付费深度 + 5 篇 AI 快讯</b>），签到后将自动为你打开刚才点击的文章！",
  quotaReached:
    "🔒 <b>今日免费额度已用完</b>（已读 {used}/{max} 篇{tierName}）\n\n" +
    "{vipBanner}\n\n" +
    "⚡ 告别每年 $1,500+ 外媒高价订阅 —— 支持 <b>USDT / USDC (Base / TRC20)</b> 免实名自动核销，约 10 秒开通！",
  vipOnlyFeature:
    "👑 <b>VIP 专属情报板块</b>\n\n" +
    "硅谷 AI 大 V 完整图文/视频原声、24h 飙升 AI 工具榜、严选免费平替以及全库检索为 VIP 会员专享。\n\n" +
    "{vipBanner}",

  tierPremium: "付费墙深度",
  tierStandard: "AI 快讯",

  digestHeader: "<b>𝗔𝗜 情报雷达</b>  ·  <code>{slotLabel}</code>",
  sectionPremiumFree: "💎 <b>精选付费深度</b>  <i>签到免费看 {n} 篇</i>",
  sectionStandardFree: "⚡ <b>实时 AI 快讯</b>  <i>签到免费看 {n} 篇</i>",
  sectionMaskedVip: "🔒 <b>VIP 情报预告</b>  <i>点击任意条目解锁</i>",
  vipBannerHeader: "👑 <b>VIP 全量情报 · 免撞付费墙直读</b>",
  vipBannerPaywallLine: "<b>付费深度</b>  还有 <b>+{count}</b> 篇未解锁（近 {hours}h）\n{breakdown}",
  vipBannerExtrasLine: "<b>1 份 VIP 同步解锁</b>\n同题去重优先快报（支持免打扰）· 硅谷大 V X 原声 · 24h 飙升工具与免费平替 · 15 语直读 · 全库检索",
  vipBannerSimple: "• 替代彭博/WSJ/FT 高价订阅 + 同题去重优先快报 + 硅谷大 V 原声、24h 工具榜与全库检索",
  vipRealtimeBadge: "🚨 <b>【VIP 优先 AI 快报】</b>",
  publicFlashHeader: "⚡ <b>实时 AI 情报速递</b>  ·  <code>刚刚入库</code>",
  publicFlashMoreHeader: "🔒 <b>本轮更多快讯</b>  <i>（仅展示信源与前几字，VIP 解锁详情）</i>",
  realtimeVipOnlyNotice:
    "🔒 <b>实时快推详情为 VIP 会员专享</b>\n\n" +
    "频道内每轮实时快推的 5W1H 核心要点与深译正文仅对 <b>VIP 会员</b>开放直读。\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>提示：非会员仍可点击下方「📅 每日签到」免费阅读今日 2+5 精选图文！</i>",
  vipLockedArticleNotice:
    "🔒 <b>VIP 专属深度情报</b>\n\n" +
    "该条属于遮挡或进阶深度报道，仅限 <b>VIP 会员</b>免撞付费墙直接解锁完整图文与正文。\n" +
    "普通用户每日签到后，可查看 <b>📰 今日 2+5</b> 中当前最新整理的 <b>2 篇付费信源 + 5 篇快速资讯</b>，其余资讯保持 VIP 锁定。\n\n" +
    "{vipBanner}",

  keyTakeaways: "💡 <b>核心事实要点</b>",
  translatingHint: "🌐 正在为你实时翻译，请稍候...",
  articleNotFound: "⚠️ 未找到该资讯或已归档，请点击 📰 今日 2+5 查看最新内容。",
  vipActiveBadge: "👑 VIP 会员生效中（到期时间：{date} UTC）",
  freeStatusBadge: "🆓 免费用户 · 今日剩余：{premLeft}/{premMax} 篇付费源，{stdLeft}/{stdMax} 篇 AI 快讯",

  vipMenuTitle:
    "👑 <b>AI 情报雷达 VIP · 1 份订阅替代 $1,500+/年 付费外媒</b>\n\n" +
    "<i>单家外媒月费 $35–$75 且充斥非 AI 噪音，在这里 1 站直读：</i>\n" +
    "• <b>39 家顶级信源免墙直读</b>：全量解锁彭博社、WSJ、FT、纽约时报、Wired 完整图文与 5W1H 核心要点\n" +
    "• <b>100% AI 垂直降噪 · 同题不刷屏</b>：权威媒体优先主推、同事件自动去重，支持自定义免打扰与晨间汇总\n" +
    "• <b>硅谷大 V 原声 + 24h 工具库</b>：Altman/Karpathy/Musk 等 X 原声精译、24h 飙升榜、严选免费平替与 <code>/search</code> 全库检索\n" +
    "• <b>15 语母语秒懂</b>：告别英文金融长难句，10 秒抓住关键数据与产业影响\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>免实名 USDT / USDC 链上自动核销</b>（零 KYC · Base 手续费 &lt;$0.01 · 到账约 10 秒开通）：",
  foundingOpenText: "🔥 <b>创始早鸟特惠：</b>仅剩 <b>{left}/{limit}</b> 个优惠名额！",
  foundingClosedText: "💎 <b>标准 VIP 套餐</b>",
  planMonthBtn: "📅 月卡 30 天 — {price} USDT",
  planQuarterBtn: "🔥 季卡 90 天 — {price} USDT (折合 ${avg}/月 · 主推)",
  planYearBtn: "👑 年卡 365 天 — {price} USDT (折合 ${avg}/月 · 最划算)",
  chooseNetworkTitle:
    "💳 <b>请选择付款网络</b>（{planLabel} · <b>{price} USDT</b>）\n\n" +
    "• <b>Base (USDC / USDT)</b>：手续费 &lt; $0.01，约 5 秒确认（<b>小额强推</b>）\n" +
    "• <b>TRON (TRC20 USDT)</b>：各大交易所通用（网络费约 $1-$2，季/年卡更划算）",
  orderCreated:
    "🧾 <b>VIP 支付订单</b>（订单号 <code>{orderId}</code>）\n\n" +
    "• 套餐：<b>{planLabel}</b>（{days} 天）\n" +
    "• 网络：<b>{networkLabel}</b>\n" +
    "• 收款冷钱包地址（点击复制）：\n<code>{address}</code>\n\n" +
    "⚠️ <b>重要 — 请严格按精确尾数金额转账：</b>\n" +
    "👉 <code>{payAmount}</code> <b>{symbol}</b>\n" +
    "<i>（4 位小数尾数用于自动识别你的专属订单，请勿四舍五入）</i>\n\n" +
    "⏳ 订单 <b>30 分钟</b>内有效。转账后约 1 分钟自动激活，也可点击下方 <b>立即核验</b>。",
  orderPaidSuccess:
    "🎉 <b>链上核销成功！欢迎加入 VIP！</b>\n\n" +
    "• 交易哈希：<code>{txHash}</code>\n" +
    "• VIP 有效期至：<b>{vipUntil} UTC</b>\n\n" +
    "✅ 你现在已解锁全量付费深度报道、每小时优先快推、硅谷大 V/精选工具库以及 <code>/search</code> 全库检索！",
  orderStillPending:
    "⏳ 链上暂未检索到精确金额 <code>{payAmount} {symbol}</code> 的到账记录。\n" +
    "如刚发起转账，请等待 15–30 秒后再次点击核验；如忘填小数尾数，请点击 <b>提交交易哈希 (TxHash)</b>。",
  askTxHashPrompt:
    "📎 请直接在本对话框发送你的交易哈希（<b>TxHash</b>，Base 为 <code>0x...</code>，TRC20 为 64 位字符），系统将立即查链核销。",
  txVerifyFailed: "❌ 未在链上匹配到有效的未核销转账记录，请核对哈希与网络是否正确。",
  orderCancelled: "🗑️ 已取消待支付订单，随时可点击 👑 VIP 重新下单。",
  walletNotConfigured: "⚠️ 该网络收款地址暂未配置，请选择其他网络或联系管理员。",

  searchPrompt: "🔍 请发送 <code>/search 关键词</code>（例如 <code>/search OpenAI</code> 或 <code>/search DeepSeek</code>）检索全站 AI 归档。",
  searchNoResults: "🔍 未找到与 <b>{query}</b> 相关的归档内容。",
  searchResultsHeader: "🔍 <b>归档检索：{query}</b>（点击标题直接阅读）：",
  btnToolsTab: "🔥 24h 飙升榜",
  btnFreebiesTab: "🆓 免费平替",
  btnConsumerTab: "✨ 零门槛神器",
  btnPlaybooksTab: "💰 实战模板",
  btnCelebsTab: "🗣️ 硅谷大V",
  btnPromptsTab: "🧠 Prompt",
  toolsRankHeader: "🔥 <b>24 小时全球飙升 AI 工具榜</b>  ·  <code>TOP 10</code>\n<i>每日实时聚合 GitHub 日榜 · Hugging Face · Product Hunt · Show HN</i>",
  toolsFreeSampleTitle: "🎁 <b>TOP 10 今日免费样板</b>  <i>（仅开放第 10 名真名免费看图文与链接）</i>",
  toolsUnlockLink: "🔒 解锁工具名",
  freebiesHeader: "🆓 <b>免费正版平替 &amp; 官方羊毛榜</b>\n<i>100% 合法替代昂贵软件（每月立省 $10–$50+），远离盗版木马风险</i>",
  freebiesSampleTitle: "🎁 <b>免费样板体验</b>  <i>（开放末尾 1 款正版平替免费看官网与攻略）</i>",
  freebiesUnlockLink: "🔒 解锁平替名",
  consumerHeader: "✨ <b>零门槛消费级 AI 神器榜</b>\n<i>打开浏览器 30 秒出效果，完全免装环境、无需写一行代码</i>",
  consumerSampleTitle: "🎁 <b>免费样板体验</b>  <i>（开放末尾 1 款在线神器免费试用）</i>",
  consumerUnlockLink: "🔒 解锁神器名",
  playbooksHeader: "💰 <b>AI 搞钱与实战 Prompt 模板库</b>\n<i>复制粘贴即用：自媒体爆款、跨境电商、财报速读、简历面试与副业拆解</i>",
  playbooksSampleTitle: "🎁 <b>免费样板模板</b>  <i>（开放末尾 1 组完整指令免费复制）</i>",
  playbooksUnlockLink: "🔒 解锁完整模板",
  celebsHeader: "🗣️ <b>硅谷 AI 大 V 原声</b>  ·  <code>实时精译</code>",
  promptsHeader: "🧠 <b>精选实战 Prompt 与工作流</b>",
  realtimeToggled: "✅ VIP 实时突发推送已切换为：<b>{state}</b>。",

  vipExpiringSoon:
    "⏰ <b>VIP 到期提醒：</b>你的 AI 情报雷达 VIP 将在 <b>{daysLeft} 天后</b>（{vipUntil} UTC）到期。\n" +
    "点击下方 👑 VIP 即可一键续费，保持优先情报推送不中断！",
  vipExpiredNotice:
    "ℹ️ 你的 VIP 会员已到期。\n" +
    "你仍可继续使用 📅 每日签到免费看 2+5 资讯，随时点击 👑 VIP 即可重新激活全部特权！",
};

const ZH_HANT = {
  ...ZH_HANS,
  appName: "AI 情報雷達",
  kbCheckin: "📅 每日簽到",
  kbToday: "📰 今日 2+5",
  kbPremium: "💎 付費牆深度",
  kbExtras: "🗣️ 大V與工具",
  kbVip: "👑 VIP / 狀態",
  kbLang: "🌐 切換語言",
  btnCheckin: "📅 每日簽到 (免費領 2+5)",
  btnToday: "📰 今日 AI 精選",
  btnVip: "👑 開通 VIP (USDT 秒生效)",
  btnLang: "🌐 切換語言 / Language",
  btnGuide: "❓ 使用指南",
  chooseLangTitle: "🌐 <b>請選擇你的對話與閱讀語言</b>\n<i>切換後，選單、每日推送與文章圖文都將自動使用你的語言。</i>",
  langUpdated: "✅ 已將語言切換為 <b>{langName}</b>！",
  vipBannerHeader: "👑 <b>VIP 全量情報 · 免撞付費牆直讀</b>",
  vipBannerPaywallLine: "<b>付費深度</b>  還有 <b>+{count}</b> 篇未解鎖（近 {hours}h）\n{breakdown}",
  vipBannerExtrasLine: "<b>1 份 VIP 同步解鎖</b>\n同題去重優先快報（支援免打擾）· 矽谷大 V X 原聲 · 24h 飆升工具與免費平替 · 15 語直讀 · 全庫檢索",
  vipMenuTitle:
    "👑 <b>AI 情報雷達 VIP · 1 份訂閱替代 $1,500+/年 付費外媒</b>\n\n" +
    "<i>單家外媒月費 $35–$75 且充斥非 AI 噪音，在這裡 1 站直讀：</i>\n" +
    "• <b>39 家頂級信源免牆直讀</b>：全量解鎖彭博社、WSJ、FT、紐約時報、Wired 完整圖文與 5W1H 核心要點\n" +
    "• <b>100% AI 垂直降噪 · 同題不刷屏</b>：權威媒體優先主推、同事件自動去重，支援自訂免打擾與晨間彙整\n" +
    "• <b>矽谷大 V 原聲 + 24h 工具庫</b>：Altman/Karpathy/Musk 等 X 原聲精譯、24h 飆升榜、嚴選免費平替與 <code>/search</code>\n" +
    "• <b>15 語母語秒懂</b>：告別英文金融長難句，10 秒抓住關鍵數據與產業影響\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>免實名 USDT / USDC 鏈上自動核銷</b>（零 KYC · Base 手續費 &lt;$0.01 · 到帳約 10 秒開通）：",
  vipLockedArticleNotice:
    "🔒 <b>VIP 專屬深度情報</b>\n\n" +
    "該條屬於遮擋或進階深度報導，僅限 <b>VIP 會員</b>解鎖完整圖文與正文。\n" +
    "普通用戶每日簽到後，可查看 <b>📰 今日 2+5</b> 中當前最新整理的 <b>2 篇付費信源 + 5 篇快速資訊</b>，其餘資訊保持 VIP 鎖定。\n\n" +
    "{vipBanner}",
};

const RU = {
  kbCheckin: "📅 Отметка дня",
  kbToday: "📰 Сегодня 2+5",
  kbPremium: "💎 Платные СМИ",
  kbExtras: "🗣️ Лидеры и ИИ",
  kbVip: "👑 VIP / Статус",
  kbLang: "🌐 Язык",
  btnCheckin: "📅 Отметиться (Бесплатно 2+5)",
  btnToday: "📰 Дайджест ИИ",
  btnVip: "👑 Открыть VIP (USDT)",
  btnLang: "🌐 Сменить язык",
  btnGuide: "❓ Инструкция",
  welcomeDm:
    "👋 Добро пожаловать в <b>AI News Radar</b>!\n\n" +
    "• <b>Ежедневная отметка</b>: бесплатно <b>2 статьи Bloomberg/WSJ/FT</b> + <b>5 главных новостей ИИ</b> с фото и переводом.\n" +
    "• <b>VIP</b>: приоритетные сводки без дублей и пейволлов, все платные СМИ, посты лидеров ИИ, инструменты и поиск по архиву.\n\n" +
    "👇 Команды запоминать не нужно — пользуйтесь кнопками ниже!",
  pinnedGroupPanel:
    "📌 <b>AI News Radar — Навигация по каналу</b>\n<i>39 топ-СМИ ИИ без пейволлов и дублей · Нажмите кнопку ниже!</i>",
  chooseLangTitle: "🌐 <b>Выберите ваш язык</b>",
  langUpdated: "✅ Язык изменён на <b>{langName}</b>!",
  vipBannerHeader: "👑 <b>Полный доступ VIP</b>",
  vipBannerPaywallLine: "<b>Платные СМИ</b>  ещё <b>+{count}</b> статей ({hours}ч)\n{breakdown}",
};

const ES = {
  kbCheckin: "📅 Check-in",
  kbToday: "📰 Hoy 2+5",
  kbPremium: "💎 Prensa Pro",
  kbExtras: "🗣️ Líderes / Tools",
  kbVip: "👑 VIP / Estado",
  kbLang: "🌐 Idioma",
  btnCheckin: "📅 Check-in Diario (Gratis 2+5)",
  btnVip: "👑 Desbloquear VIP (USDT)",
  btnLang: "🌐 Cambiar Idioma",
  chooseLangTitle: "🌐 <b>Elige tu idioma preferido</b>",
  langUpdated: "✅ Idioma cambiado a <b>{langName}</b>!",
  vipBannerHeader: "👑 <b>Acceso Completo VIP</b>",
  vipBannerPaywallLine: "<b>Prensa Premium</b>  <b>+{count}</b> artículos más ({hours}h)\n{breakdown}",
};

const JA = {
  kbCheckin: "📅 毎日チェックイン",
  kbToday: "📰 本日の2+5",
  kbPremium: "💎 有料メディア",
  kbExtras: "🗣️ 識者＆ツール",
  kbVip: "👑 VIP / 状態",
  kbLang: "🌐 言語切替",
  btnCheckin: "📅 毎日チェックイン (無料 2+5)",
  btnVip: "👑 VIP登録 (USDT)",
  btnLang: "🌐 言語を切り替える",
  chooseLangTitle: "🌐 <b>表示・翻訳言語を選択してください</b>",
  langUpdated: "✅ 言語を <b>{langName}</b> に変更しました！",
  vipBannerHeader: "👑 <b>VIP フルアクセス解放</b>",
  vipBannerPaywallLine: "<b>有料メディア深掘り</b>  残り <b>+{count}</b> 本（{hours}h）\n{breakdown}",
};

const KO = {
  kbCheckin: "📅 출석 체크",
  kbToday: "📰 오늘 2+5",
  kbPremium: "💎 유료 매체",
  kbExtras: "🗣️ 리더 & 도구",
  kbVip: "👑 VIP / 상태",
  kbLang: "🌐 언어 변경",
  btnCheckin: "📅 매일 출석체크 (무료 2+5)",
  btnVip: "👑 VIP 업그레이드 (USDT)",
  btnLang: "🌐 언어 변경",
  chooseLangTitle: "🌐 <b>사용할 언어를 선택하세요</b>",
  langUpdated: "✅ 언어가 <b>{langName}</b>(으)로 변경되었습니다!",
  vipBannerHeader: "👑 <b>VIP 전체 인텔리전스 잠금 해제</b>",
  vipBannerPaywallLine: "<b>유료 매체 심층</b>  <b>+{count}</b>건 추가 잠김 ({hours}h)\n{breakdown}",
};

const PT = {
  kbCheckin: "📅 Check-in",
  kbToday: "📰 Hoje 2+5",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Idioma",
  btnCheckin: "📅 Check-in Diário (Grátis 2+5)",
  btnVip: "👑 Assinar VIP (USDT)",
  chooseLangTitle: "🌐 <b>Escolha seu idioma</b>",
  langUpdated: "✅ Idioma alterado para <b>{langName}</b>!",
};

const FR = {
  kbCheckin: "📅 Check-in",
  kbToday: "📰 Aujourd'hui 2+5",
  kbVip: "👑 VIP / Statut",
  kbLang: "🌐 Langue",
  btnCheckin: "📅 Check-in Quotidien (Gratuit 2+5)",
  btnVip: "👑 Passer VIP (USDT)",
  chooseLangTitle: "🌐 <b>Choisissez votre langue</b>",
  langUpdated: "✅ Langue changée en <b>{langName}</b> !",
};

const DE = {
  kbCheckin: "📅 Check-in",
  kbToday: "📰 Heute 2+5",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Sprache",
  btnCheckin: "📅 Täglicher Check-in (Gratis 2+5)",
  btnVip: "👑 VIP freischalten (USDT)",
  chooseLangTitle: "🌐 <b>Sprache auswählen</b>",
  langUpdated: "✅ Sprache geändert zu <b>{langName}</b>!",
};

const AR = {
  kbCheckin: "📅 تسجيل يومي",
  kbToday: "📰 أخبار اليوم 2+5",
  kbVip: "👑 عضوية VIP",
  kbLang: "🌐 اللغة",
  btnCheckin: "📅 تسجيل يومي (مجاني 2+5)",
  btnVip: "👑 تفعيل VIP (USDT)",
  chooseLangTitle: "🌐 <b>اختر لغتك المفضلة</b>",
  langUpdated: "✅ تم تغيير اللغة إلى <b>{langName}</b>!",
};

const FA = {
  kbCheckin: "📅 حضور روزانه",
  kbToday: "📰 اخبار امروز 2+5",
  kbVip: "👑 عضویت VIP",
  kbLang: "🌐 زبان",
  btnCheckin: "📅 حضور روزانه (رایگان 2+5)",
  btnVip: "👑 ارتقا به VIP (USDT)",
  chooseLangTitle: "🌐 <b>زبان مورد نظر خود را انتخاب کنید</b>",
  langUpdated: "✅ زبان به <b>{langName}</b> تغییر یافت!",
};

const TR = {
  kbCheckin: "📅 Günlük Giriş",
  kbToday: "📰 Bugün 2+5",
  kbVip: "👑 VIP / Durum",
  kbLang: "🌐 Dil",
  btnCheckin: "📅 Günlük Giriş (Ücretsiz 2+5)",
  btnVip: "👑 VIP Aç (USDT)",
  chooseLangTitle: "🌐 <b>Tercih ettiğiniz dili seçin</b>",
  langUpdated: "✅ Dil <b>{langName}</b> olarak güncellendi!",
};

const ID = {
  kbCheckin: "📅 Check-in Harian",
  kbToday: "📰 Hari Ini 2+5",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Bahasa",
  btnCheckin: "📅 Check-in Harian (Gratis 2+5)",
  btnVip: "👑 Upgrade VIP (USDT)",
  chooseLangTitle: "🌐 <b>Pilih bahasa Anda</b>",
  langUpdated: "✅ Bahasa diubah ke <b>{langName}</b>!",
};

const VI = {
  kbCheckin: "📅 Điểm danh",
  kbToday: "📰 Hôm nay 2+5",
  kbVip: "👑 VIP / Trạng thái",
  kbLang: "🌐 Ngôn ngữ",
  btnCheckin: "📅 Điểm danh (Miễn phí 2+5)",
  btnVip: "👑 Nâng cấp VIP (USDT)",
  chooseLangTitle: "🌐 <b>Chọn ngôn ngữ của bạn</b>",
  langUpdated: "✅ Đã chuyển ngôn ngữ sang <b>{langName}</b>!",
};

const DICTIONARIES = {
  en: EN,
  "zh-hans": ZH_HANS,
  "zh-hant": ZH_HANT,
  ru: RU,
  es: ES,
  pt: PT,
  ja: JA,
  ko: KO,
  fr: FR,
  de: DE,
  ar: AR,
  fa: FA,
  tr: TR,
  id: ID,
  vi: VI,
};

export function t(lang, key, vars = {}) {
  const dict = DICTIONARIES[lang] || EN;
  let str = dict[key] !== undefined ? dict[key] : EN[key] || key;
  for (const [k, v] of Object.entries(vars)) {
    str = str.replaceAll(`{${k}}`, String(v ?? ""));
  }
  return str;
}

export function getLangMeta(lang) {
  return SUPPORTED_LANGS.find((l) => l.code === lang) || SUPPORTED_LANGS[0];
}

/**
 * Maps any localized persistent keyboard button label back to an internal action,
 * so users in ANY of the 15 languages never need to type slash commands.
 */
const KB_KEY_TO_ACTION = {
  kbCheckin: "checkin",
  kbToday: "today",
  kbPremium: "premium",
  kbCelebs: "celebs",
  kbTools: "tools",
  kbFreebies: "freebies",
  kbVip: "vip",
  kbLang: "lang",
};

const KB_LABEL_MAP = new Map([
  ["🗣️ 大V与工具", "tools"],
  ["🗣️ Leaders & Tools", "tools"],
  ["🔥 飙升工具 & 大V", "tools"],
  ["🔥 24h Tools & Leaders", "tools"],
  ["🔥 24h 飙升榜 & 大V", "tools"],
  ["🔥 24h Surging & Leaders", "tools"],
  ["💰 实战与搞钱模板", "freebies"],
  ["💰 AI Playbooks", "freebies"],
]);
for (const dict of Object.values(DICTIONARIES)) {
  for (const [key, action] of Object.entries(KB_KEY_TO_ACTION)) {
    if (dict[key]) {
      KB_LABEL_MAP.set(dict[key], action);
    }
  }
}

export function matchKeyboardAction(text = "") {
  return KB_LABEL_MAP.get(String(text || "").trim()) || null;
}

export function buildPersistentKeyboard(lang) {
  return {
    keyboard: [
      [{ text: t(lang, "kbCheckin") }, { text: t(lang, "kbToday") }],
      [{ text: t(lang, "kbPremium") }, { text: t(lang, "kbCelebs") }],
      [{ text: t(lang, "kbTools") }, { text: t(lang, "kbFreebies") }],
      [{ text: t(lang, "kbVip") }, { text: t(lang, "kbLang") }],
    ],
    resize_keyboard: true,
    is_persistent: true,
  };
}

export function buildLanguageInlineKeyboard(isGroup = false) {
  const rows = [];
  for (let i = 0; i < SUPPORTED_LANGS.length; i += 3) {
    const chunk = SUPPORTED_LANGS.slice(i, i + 3);
    rows.push(
      chunk.map((item) => ({
        text: item.label,
        callback_data: `${isGroup ? "glang" : "lang"}:${item.code}`,
      }))
    );
  }
  return { inline_keyboard: rows };
}

export const LOCALIZED_COMMANDS = {
  "": [
    { command: "today", description: "📰 Today's AI Briefing (2+5)" },
    { command: "checkin", description: "📅 Daily Check-in (Free 2+5)" },
    { command: "vip", description: "👑 VIP Plans & Status (USDT)" },
    { command: "lang", description: "🌐 Switch Language (15 Languages)" },
    { command: "search", description: "🔍 Search AI Archive (VIP)" },
    { command: "help", description: "❓ Quick Guide" },
  ],
  zh: [
    { command: "today", description: "📰 今日 AI 精选 (2付费+5快讯)" },
    { command: "checkin", description: "📅 每日签到领免费额度" },
    { command: "vip", description: "👑 开通 VIP / 查看会员状态" },
    { command: "lang", description: "🌐 切换语言 (全球15语种)" },
    { command: "search", description: "🔍 搜索历史 AI 归档 (VIP)" },
    { command: "help", description: "❓ 零口令使用指南" },
  ],
  ru: [
    { command: "today", description: "📰 Главные новости ИИ (2+5)" },
    { command: "checkin", description: "📅 Ежедневная отметка" },
    { command: "vip", description: "👑 VIP подписка (USDT)" },
    { command: "lang", description: "🌐 Сменить язык" },
    { command: "search", description: "🔍 Поиск по архиву (VIP)" },
    { command: "help", description: "❓ Инструкция" },
  ],
  es: [
    { command: "today", description: "📰 Noticias IA de hoy (2+5)" },
    { command: "checkin", description: "📅 Check-in diario gratis" },
    { command: "vip", description: "👑 Planes VIP (USDT)" },
    { command: "lang", description: "🌐 Cambiar idioma" },
    { command: "search", description: "🔍 Buscar archivo (VIP)" },
    { command: "help", description: "❓ Guía rápida" },
  ],
  ja: [
    { command: "today", description: "📰 本日のAIニュース (2+5)" },
    { command: "checkin", description: "📅 毎日チェックイン" },
    { command: "vip", description: "👑 VIPプラン (USDT)" },
    { command: "lang", description: "🌐 言語を切り替え" },
    { command: "search", description: "🔍 アーカイブ検索 (VIP)" },
    { command: "help", description: "❓ 使い方ガイド" },
  ],
  ko: [
    { command: "today", description: "📰 오늘의 AI 뉴스 (2+5)" },
    { command: "checkin", description: "📅 매일 출석체크" },
    { command: "vip", description: "👑 VIP 멤버십 (USDT)" },
    { command: "lang", description: "🌐 언어 변경" },
    { command: "search", description: "🔍 아카이브 검색 (VIP)" },
    { command: "help", description: "❓ 사용 가이드" },
  ],
};
