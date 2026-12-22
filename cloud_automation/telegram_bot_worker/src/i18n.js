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
    "Barron's": "巴伦周刊",
    "Nikkei Asia": "日经亚洲",
    MarketWatch: "市场观察",
    "The Block": "The Block",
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
    "Barron's": "巴倫週刊",
    "Nikkei Asia": "日經亞洲",
    MarketWatch: "市場觀察",
    "The Block": "The Block",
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
    "The Economist": "エコノミスト",
    "Barron's": "バロンズ",
    "Nikkei Asia": "日経アジア",
    Reuters: "ロイター",
  },
  ko: {
    Bloomberg: "블룸버그",
    "Wall Street Journal": "월스트리트저널",
    "Financial Times": "파이낸셜타임스",
    "The Economist": "이코노미스트",
    "Nikkei Asia": "닛케이 아시아",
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
  kbCheckin: "📅 Check-in (+10 pts)",
  kbToday: "🤖 Today's AI",
  kbFinance: "💹 Finance Desk",
  kbAiLib: "📚 AI Library",
  kbFinLib: "🏛️ Finance Library",
  kbPremium: "💎 Paywall Deep",
  kbCelebs: "🗣️ AI Leaders",
  kbTools: "🔥 24h Surging Tools",
  kbFreebies: "🆓 Free Alts & Apps",
  kbVip: "👑 VIP & Settings",
  kbLang: "🌐 Language",

  // Inline buttons
  btnCheckin: "📅 Daily Check-in (+10 Credits)",
  btnToday: "🤖 AI Briefing (1-2 pts)",
  btnFinanceToday: "💹 Finance Desk (2 pts)",
  btnFinanceCheckin: "📅 Check-in Finance (+10 pts)",
  btnFinanceVipDetail: "👑 Finance VIP",
  btnBundleSave: "🔥 Dual Bundle (30% OFF)",
  btnPlanTrackAi: "🤖 AI VIP",
  btnPlanTrackFin: "💹 Finance VIP",
  btnPlanTrackBundle: "🔥 Dual Bundle (30% OFF)",
  trackAiName: "AI Intel VIP",
  trackFinName: "Macro Finance VIP",
  trackBundleName: "AI + Finance Dual Bundle (30% OFF)",
  trackSelectAiTab: "🤖 AI Briefing (1-2 pts)",
  trackSelectFinTab: "💹 Finance Desk (2 pts)",
  btnAiLibrary: "📚 AI Library",
  btnFinLibrary: "🏛️ Finance Library",
  btnSearchAiLib: "🔍 Search AI",
  btnSearchFinLib: "🔍 Search Fin",
  btnExtrasShort: "🗣️ Leaders & Tools",
  btnLangShort: "🌐 Lang",
  btnVipShort: "👑 VIP",
  btnFinVipShort: "👑 Fin VIP",
  btnBundleShort: "🔥 -30% Dual",
  btnVip: "👑 Unlock VIP (USDT)",
  btnLang: "🌐 Switch Language",
  btnChannelTranslate: "🌐 EN ➔ 🤖 Translate · 🇪🇸🇷🇺🇯🇵🇰🇷🇦🇪🇫🇷 (+9)",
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

  // Welcome & pinned channel panel (strictly separated per track)
  welcomeDm:
    "👋 Welcome to <b>AI Tech Radar</b> (@AINewsRadarDaily)!\n\n" +
    "<i>Dedicated Frontier AI Intelligence — Bloomberg, FT, NYT &amp; The Information + Silicon Valley X Leaders + 24h Surging Tools, deduplicated in 15 languages.</i>\n\n" +
    "• <b>Daily Check-in Credits (+10 pts/day)</b>: Unlock curated AI reports (💎 Paywall AI <b>2 pts</b> · ⚡ AI Headlines <b>1 pt</b> · same-day re-reads <b>0 pts</b>).\n" +
    "• <b>AI VIP Pass</b>: Unlimited credit-free reading across 39 AI sources, X Leaders &amp; 24h Tools (Zero-KYC USDT).\n\n" +
    "👇 No commands to memorize — just tap the buttons below anytime!",
  welcomeFinDm:
    "👋 Welcome to <b>Macro &amp; Finance Radar</b> (@GlobalMacroRadar)!\n\n" +
    "<i>Skip $1,500+/yr paywalls on Bloomberg, WSJ, FT &amp; Reuters — Central Banks, Rates, Markets &amp; Global Macro Catalysts, quality-scored and deduplicated.</i>\n\n" +
    "• <b>Daily Check-in Credits (+10 pts/day)</b>: Unlock paid Finance &amp; Macro briefings (🏦 <b>2 pts/article</b> · same-day re-reads <b>0 pts</b>).\n" +
    "• <b>Macro Finance VIP Pass</b>: Unlimited credit-free access to 19 global paid finance outlets (Zero-KYC USDT).\n\n" +
    "👇 No commands to memorize — just tap the buttons below anytime!",
  pinnedGroupPanel:
    "📌 <b>AI Tech Radar — Channel Quick Navigation</b>\n" +
    "<i>Skip $1,500+/yr of Bloomberg · FT · NYT · The Information · Frontier AI + Silicon Valley X + 24h Tools</i>\n\n" +
    "📅 <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to unlock AI reports (💎 2 pts / ⚡ 1 pt)\n" +
    "👆 <b>Direct Read</b>: Tap any headline or 🌐 button to read full paywalled reports &amp; 15-lang translation in DM\n" +
    "🪙 <b>Zero-KYC USDT (Base / TRC20)</b>: Unlimited credit-free AI VIP (auto-activates in ~10s)",
  pinnedGroupPanelFin:
    "📌 <b>Macro &amp; Finance Radar — Channel Quick Navigation</b>\n" +
    "<i>Skip $1,500+/yr of Bloomberg · WSJ · FT · Reuters · Quality-Scored Global Macro &amp; Markets</i>\n\n" +
    "📅 <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to unlock paid Macro Finance reports (🏦 2 pts/article)\n" +
    "👆 <b>Direct Read</b>: Tap any headline or 🌐 button to read full paywalled reports &amp; 15-lang translation in DM\n" +
    "🪙 <b>Zero-KYC USDT (Base / TRC20)</b>: Unlimited credit-free Macro Finance VIP (auto-activates in ~10s)",
  groupNewMemberWelcome:
    "👋 Welcome {name}! Tap any AI headline in this channel to read in your language, or use the buttons below (no commands needed):",
  groupNewMemberWelcomeFin:
    "👋 Welcome {name}! Tap any Macro Finance headline in this channel to read in your language, or use the buttons below (no commands needed):",

  // Guide
  guideText:
    "📖 <b>How to Use AI Tech Radar (Zero Commands Needed)</b>\n\n" +
    "1️⃣ <b>Daily Check-in (+10 Credits)</b> (📅 button): Claim <b>10 free credits</b> every UTC day — unlock 💎 Paywall AI (<b>2 pts</b>) or ⚡ AI Headlines (<b>1 pt</b>); re-reading same day costs 0.\n" +
    "2️⃣ <b>Tap Any Headline</b> in the channel or Bot list to open full text + 5W1H takeaways.\n" +
    "3️⃣ <b>Switch Language</b> (🌐 button): Supports 15 global languages with instant 1-click translation.\n" +
    "4️⃣ <b>AI VIP Membership</b> (👑 button): Unlimited credit-free access to AI reports, Silicon Valley X Leaders &amp; 24h Tools (USDT auto-activation).",
  guideTextFin:
    "📖 <b>How to Use Macro &amp; Finance Radar (Zero Commands Needed)</b>\n\n" +
    "1️⃣ <b>Daily Check-in (+10 Credits)</b> (📅 button): Claim <b>10 free credits</b> every UTC day — unlock 🏦 paid Macro Finance reports (<b>2 pts</b>); re-reading same day costs 0.\n" +
    "2️⃣ <b>Tap Any Headline</b> in the channel or Bot list to open full text + 5W1H takeaways.\n" +
    "3️⃣ <b>Switch Language</b> (🌐 button): Supports 15 global languages with instant 1-click translation.\n" +
    "4️⃣ <b>Macro Finance VIP</b> (👑 button): Unlimited credit-free access across 19 global finance outlets (USDT auto-activation).",

  // Language picker
  chooseLangTitle:
    "🌐 <b>Choose your preferred language · Язык · Idioma · にほんご · اللغة</b>\n" +
    "<i>Tap any flag below — 🤖 Bot sends a 1:1 translation of that post &amp; all future briefings:</i>",
  langUpdated: "✅ Language switched to <b>{langName}</b>! All menus and articles will now appear in your chosen language.",
  channelTranslateReady:
    "🌐 <b>1:1 Translated Channel Post ({langName})</b>\n" +
    "<i>Exact translation of the English channel post — tap any headline below to unlock details, or 🌐 below to switch among 15 languages.</i>",
  mirrorAutoPushHeader:
    "🔔 <b>Auto-Translated Channel Mirror ({langName})</b>\n" +
    "<i>Future channel updates arrive here automatically. Tap any headline to unlock, or tap 🔕 below to pause.</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>Auto-Translate Mirror is ON — future channel posts will arrive automatically in {langName}.</i>",
  btnMirrorOn: "🔔 Auto-Translate: ON",
  btnMirrorOff: "🔕 Auto-Translate: OFF",
  mirrorToggleNoticeOn: "🔔 Auto-Translate enabled! Future channel posts will DM you in your selected language.",
  mirrorToggleNoticeOff: "🔕 Auto-Translate paused. Tap 🌐 on any channel post anytime to resume.",

  // Check-in & Credits (Points)
  checkinSuccess:
    "✅ <b>Daily Check-in Complete!</b> (Streak: <b>{streak}</b> day(s))\n" +
    "🪙 <b>+{dailyPoints} Credits Claimed</b> (Balance: <b>{pointsLeft}/{dailyPoints}</b>)\n" +
    "• <b>Credit Rules:</b> Unlock this channel's full reports with credits (💎/🏦 <b>2 pts</b> · ⚡ <b>1 pt</b> · 0 pts re-read)\n" +
    "• <b>Est. Remaining:</b> Up to <b>{finLeft}/{finMax}</b> Paid (2 pts) or <b>{pointsLeft}</b> Headlines",
  checkinAlready:
    "📅 You already checked in today! (Streak: <b>{streak}</b> day(s))\n" +
    "🪙 <b>Credits Balance:</b> <b>{pointsLeft}/{dailyPoints}</b> (💎/🏦 2 pts · ⚡ 1 pt)\n" +
    "• <b>Est. Remaining:</b> Up to <b>{finLeft}/{finMax}</b> Paid (2 pts) or <b>{pointsLeft}</b> Headlines (<b>{readCount}</b> unlocked today)",
  checkinPickPrompt:
    "🧭 <b>Open today's briefing or full archive library to unlock with credits:</b>",
  needCheckinFirst:
    "🔒 <b>Check-in Credits Required</b>\n\n" +
    "Unlocking this article costs <b>{cost} credit(s)</b>, and your balance is currently <b>0</b>.\n" +
    "Tap <b>📅 Daily Check-in</b> below to claim <b>+{dailyPoints} free credits</b>, then confirm credit unlock!",
  needCheckinPointsGate:
    "🔒 <b>Daily Check-in Required · Balance: 0 Credits</b>\n\n" +
    "Check in free today to claim <b>+{dailyPoints} Credits</b> and unlock AI reports:\n" +
    "• 💎 Paywall Deep AI: <b>2 credits / article</b>\n" +
    "• ⚡ AI Headlines: <b>1 credit / article</b>\n" +
    "• 🗣️ X Leaders &amp; Tools: <b>1 free sample + AI VIP Only (credits cannot unlock)</b>\n\n" +
    "👇 Tap below to claim credits, or unlock AI VIP for credit-free unlimited reading!",
  needCheckinPointsGateFin:
    "🔒 <b>Daily Check-in Required · Balance: 0 Credits</b>\n\n" +
    "Check in free today to claim <b>+{dailyPoints} Credits</b> and unlock paid Macro &amp; Finance reports:\n" +
    "• 🏦 Bloomberg / WSJ / FT / Reuters Briefings: <b>2 credits / article</b>\n" +
    "• ♻️ Same-day re-reads: <b>0 credits</b>\n\n" +
    "👇 Tap below to claim credits, or unlock Finance VIP for credit-free unlimited reading!",
  quotaReached:
    "🔒 <b>Insufficient Credits</b> (Need <b>{cost} pt(s)</b> · Balance: <b>{pointsLeft}/{dailyPoints}</b> · Read today: {used})\n\n" +
    "{vipBanner}\n\n" +
    "⚡ Skip $1,500+/yr paywalls — upgrade via <b>USDT / USDC (Base or TRC20)</b> in ~10s, no KYC required!",
  creditConfirmCard:
    "🪙 <b>Confirm Credit Unlock</b>\n" +
    "<code>────────────────────────</code>\n" +
    "{badge} <b>{sourceName}</b>{scoreTag}\n" +
    "📰 <b>{title}</b>\n\n" +
    "• <b>Unlock Cost:</b> <code>-{cost} pt(s)</code> <i>(VIP members read free)</i>\n" +
    "• <b>Balance:</b> <b>{pointsLeft}/{dailyPoints}</b> → After unlock: <b>{afterPoints}/{dailyPoints}</b>\n" +
    "• <b>Same-Day Re-Read:</b> <i>Free once unlocked today</i>",
  btnConfirmCreditUnlock: "🪙 Spend {cost} pt(s) to Unlock Full Text",
  creditUnlockReceipt:
    "✅ <b>Spent -{cost} credit(s) · Remaining: {pointsLeft}/{dailyPoints}</b>\n" +
    "📖 <i>{title}</i> — unlocked (free same-day re-reads)",
  creditArticleFooter: "🪙 <i>Unlocked with -{cost} credit(s) · Balance: {pointsLeft}/{dailyPoints} (free same-day re-reads)</i>",
  creditRereadFooter: "✅ <i>Unlocked today (0 credit charge · Balance: {pointsLeft}/{dailyPoints})</i>",
  vipOnlyFeature:
    "👑 <b>Paid VIP Required (Credits Cannot Unlock)</b>\n\n" +
    "Silicon Valley AI Leader threads (X) &amp; Surging AI Tools show <b>only 1 free sample</b>. Unlocking the full list &amp; details requires paid VIP membership and <b>cannot be unlocked with check-in credits</b>.\n\n" +
    "{vipBanner}",

  // Tier names
  tierPremium: "Paywall Deep",
  tierStandard: "AI Headlines",
  tierFinance: "Paid Finance Desk",

  // Digest & List formatting (pure standard ASCII bold — never fancy math Unicode that renders as □□ tofu boxes!)
  digestHeader: "📡 <b>AI TECH RADAR</b>  ·  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>🔵 <b>AI TECH TRACK</b>  ·  Frontier Models · Compute · X Leaders</blockquote>",
  finDigestHeader: "📈 <b>[MACRO FINANCE DESK]</b>  ·  <code>{slotLabel}</code>",
  finBreakingHeader: "🚨📈 <b>[MACRO FINANCE · BREAKING FLASH]</b>  ·  <code>Just In</code>",
  finTodayHeader: "🏦 <b>[MACRO FINANCE TODAY]</b>  ·  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>🟡 <b>MACRO &amp; FINANCE TRACK</b>  ·  19 Paid Global Outlets\n💹 Central Banks · Rates · Global Equities · Trade &amp; Commodities · Quality Scored</blockquote>",
  sectionPremiumFree: "💎 <b>PAYWALL DEEP</b>  <i>Check-in 2 pts/art · {n}/day</i>",
  sectionStandardFree: "⚡ <b>AI HEADLINES</b>  <i>Check-in 1 pt/art · {n}/day</i>",
  sectionFinanceFree: "💎 <b>PAID FINANCE DESK</b>  <i>Check-in 2 pts/art · {n}/day</i>",
  sectionFinanceAll: "📰 <b>Market Headlines ({total})</b>  <i>All titles clear · Unlock via Credits or VIP</i>",
  sectionFinanceTop5: "📰 <b>Top {visible} Market Headlines</b>  <i>(of {total} · Unlock via Credits or VIP)</i>",
  sectionFinanceMasked: "🔓 <b>+{hidden} More Market Reports</b>  <i>Full titles · Unlock via Credits or VIP</i>",
  sectionMaskedVip: "🔓 <b>MORE BRIEFINGS</b>  <i>Full titles · Unlock via Credits or VIP</i>",
  flashCelebSection: "🗣️ <b>AI Leader Insight</b>  <i>Latest 1 Sample (All = VIP Only)</i>",
  flashToolSection: "🛠️ <b>New AI Tool</b>  <i>Latest 1 Sample (All = VIP Only)</i>",
  flashMoreLockedTag: "<i>(+{n} more 🔒 VIP Only)</i>",
  vipBannerHeader: "👑 <b>Unlock Full VIP · Skip $1,500+/yr Paywalls</b>",
  vipBannerPaywallLine: "<b>Paywall Deep</b>  <b>+{count}</b> more locked ({hours}h)\n{breakdown}",
  vipBannerExtrasLine: "<b>Included in AI VIP</b>\nDeduplicated Priority Alerts (Custom DND) · AI Leaders on X · 24h Surging Tools &amp; Free Alts · 15-Lang Full Text · Archive Search",
  finVipBannerHeader: "💹 <b>Unlock Macro Finance VIP · Full Bloomberg/WSJ/FT Desk</b>",
  finVipBannerPaywallLine: "<b>Paid Finance Desk</b>  <b>+{count}</b> more reports ({hours}h)\n{breakdown}",
  finVipBannerExtrasLine: "<b>Included in Finance VIP</b>\n19 Paid Global Outlets (Bloomberg/WSJ/FT/Reuters/Economist/Barron's/Nikkei) · High-Score Dedup · Full Archive Library",
  vipBannerSimple: "• Replace Bloomberg / WSJ / FT paywalls + deduplicated AI alerts + AI Leaders, 24h Tools & Archive Search",
  vipRealtimeBadge: "🚨 <b>[VIP Priority AI Alert]</b>",
  publicFlashHeader: "🤖⚡ <b>[AI TECH · LIVE FLASH]</b>  ·  <code>Just In</code>",
  publicFlashMoreHeader: "🔓 <b>More Just-In Reports</b>  <i>(Full titles · Unlock via Credits or VIP)</i>",
  realtimeVipOnlyNotice:
    "🔒 <b>Live Real-Time Report — VIP Exclusive</b>\n\n" +
    "Full details, 5W1H takeaways &amp; images of live channel flash alerts are unlocked exclusively for <b>VIP members</b>.\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>Tip: Free members can tap 📅 Daily Check-in to claim +10 free credits and unlock today's curated briefings!</i>",
  vipLockedArticleNotice:
    "🔒 <b>VIP Exclusive Report</b>\n\n" +
    "Full text for this extended VIP report is reserved for <b>VIP members</b>.\n" +
    "Free members can check in daily for <b>+10 credits</b> to unlock today's curated AI briefings in Bot DM.\n\n" +
    "{vipBanner}",
  finRealtimeVipOnlyNotice:
    "🔒 <b>Market Briefing Detail — Finance VIP Only</b>\n\n" +
    "Full Bloomberg / WSJ / FT / Reuters / Economist / Barron's text, verified hard data &amp; multi-image/video coverage from scheduled channel pushes are unlocked exclusively for <b>Finance VIP</b> members.\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>Tip: Tap 📅 Daily Check-in to claim +10 free credits (2 pts/report) and unlock curated Finance briefings in Bot DM!</i>",
  finVipLockedArticleNotice:
    "🔒 <b>Finance VIP Exclusive Report</b>\n\n" +
    "Full text for this extended financial report requires <b>Macro Finance VIP</b>.\n" +
    "Checked-in free members can spend daily <b>check-in credits</b> (2 pts/report) on today's curated Finance briefings in Bot DM.\n\n" +
    "{vipBanner}",

  // Article detail
  keyTakeaways: "💡 <b>Key Takeaways</b>",
  translatingHint: "🌐 Translating into your language, one moment...",
  articleNotFound: "⚠️ Article not found or expired. Tap 📰 Today's AI for the latest news.",
  vipActiveBadge: "👑 VIP Active (expires: {date} UTC)",
  vipMenuTitleFin:
    "💹 <b>Macro Finance VIP · 19 Global Paid Economic &amp; Financial Outlets</b>\n\n" +
    "<i>Built for macro readers &amp; global markets — zero off-topic noise, pure quality-scored journalism:</i>\n" +
    "• <b>19 Paid Global Outlets</b>: Bloomberg, WSJ, FT, Reuters, The Economist, Barron's, Nikkei Asia, MarketWatch &amp; more full text + media\n" +
    "• <b>Quality-Scored Push + Full Archive</b>: Only top-scoring #1 reports per topic are pushed; browse all same-topic versions anytime in <b>🏛️ Finance Library</b>\n" +
    "• <b>Market-Timed Delivery</b>: Asia Open · London Open · US 08:30 ET Macro · FOMC · Wall St Close — clean, zero-spam rhythm\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>Anonymous Auto-Activation via USDT / USDC</b> (No KYC · Base fee &lt;$0.01):",
  vipMenuTitleBundle:
    "🔥 <b>AI + Finance Dual VIP · 30% OFF Bundle (All-Access Pass)</b>\n\n" +
    "<i>Unlock BOTH Frontier AI Intel &amp; Global Macro Finance together at 30% OFF regular single-track rates!</i>\n" +
    "• <b>Full AI Pass</b>: All 39 AI outlets + Silicon Valley X Leaders + 24h Surging Tools + dedicated <b>📚 AI Library</b>\n" +
    "• <b>Full Finance Pass</b>: All 19 paid finance outlets (Bloomberg/WSJ/FT/Reuters/Economist/Barron's/Nikkei) + dedicated <b>🏛️ Finance Library</b>\n" +
    "• <b>30% Bundle Discount</b>: Both tracks combined at 0.7× sum (e.g. $9.66/mo instead of $13.80/mo)\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>Anonymous Auto-Activation via USDT / USDC</b> (No KYC · Base fee &lt;$0.01):",
  freeStatusBadge: "🆓 Free · 🪙 Credits: <b>{pointsLeft}/{dailyPoints}</b> (💎 2 pts · ⚡ 1 pt)",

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
    "🎉 <b>Payment Confirmed! Welcome to {trackLabel}!</b>\n\n" +
    "• TxHash: <code>{txHash}</code>\n" +
    "• Valid Until: <b>{vipUntil} UTC</b>\n\n" +
    "✅ Your full paywall-free access is now active! Tap a button below to start reading:",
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
    "You can still use 📅 Daily Check-in (+10 free credits/day), or tap 👑 VIP anytime to reactivate immediately!",
};

// Native localized overrides for key high-traffic Telegram languages
const ZH_HANS = {
  appName: "AI 前沿雷达",
  kbCheckin: "📅 签到领积分",
  kbToday: "🤖 今日 AI",
  kbFinance: "💹 经济财经",
  kbAiLib: "📚 AI 资讯库",
  kbFinLib: "🏛️ 财经资讯库",
  kbPremium: "💎 付费墙深度",
  kbCelebs: "🗣️ 硅谷大V原声",
  kbTools: "🔥 24h 飙升工具",
  kbFreebies: "🆓 免费平替 & 神器",
  kbVip: "👑 VIP / 设置",
  kbLang: "🌐 切换语言",

  btnCheckin: "📅 每日签到领 +10 积分",
  btnToday: "🤖 AI 资讯 (1-2分/篇)",
  btnFinanceToday: "💹 经济财经 (2分/篇)",
  btnFinanceCheckin: "📅 签到领积分 · 财经",
  btnFinanceVipDetail: "👑 开通财经 VIP",
  btnBundleSave: "🔥 双料 7折合购",
  btnPlanTrackAi: "🤖 AI 专享",
  btnPlanTrackFin: "💹 财经专享",
  btnPlanTrackBundle: "🔥 双料 7折",
  trackAiName: "AI 情报 VIP",
  trackFinName: "经济财经 VIP",
  trackBundleName: "AI + 财经双料 VIP (7折)",
  trackSelectAiTab: "🤖 AI 资讯 (1-2分/篇)",
  trackSelectFinTab: "💹 经济财经 (2分/篇)",
  btnAiLibrary: "📚 AI 资讯库",
  btnFinLibrary: "🏛️ 财经资讯库",
  btnSearchAiLib: "🔍 搜 AI 库",
  btnSearchFinLib: "🔍 搜财经库",
  btnExtrasShort: "🗣️ 大V & 工具",
  btnLangShort: "🌐 语言",
  btnVipShort: "👑 VIP",
  btnFinVipShort: "👑 财经VIP",
  btnBundleShort: "🔥 7折双料",
  btnVip: "👑 开通 VIP (USDT 秒生效)",
  btnLang: "🌐 切换语言 / Language",
  btnChannelTranslate: "🌐 一键翻译 / Translate",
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
    "👋 欢迎来到 <b>AI Tech Radar 前沿 AI 雷达</b>（@AINewsRadarDaily）！\n\n" +
    "<i>专注前沿 AI 科技与算力情报（彭博 / FT / NYT / The Information + 硅谷大V + 24h 飙升工具），同题去重不刷屏、15 语母语直读。</i>\n\n" +
    "• <b>每日签到领积分（+10 积分/天）</b>：未签到余额为 0；签到后可解锁 AI 精选正文（💎 付费深度 AI <b>2 积分/篇</b> · ⚡ AI 快讯 <b>1 积分/篇</b> · 当日重看 0 积分）。\n" +
    "• <b>AI VIP 专享</b>：免积分畅读 39 家顶级 AI 信源、硅谷大 V 全量原声与 24h 工具榜（免实名 USDT）。\n\n" +
    "👇 <b>无需记忆任何口令</b>，点击下方菜单即可开始！",
  welcomeFinDm:
    "👋 欢迎来到 <b>Macro &amp; Finance Radar 全球财经雷达</b>（@GlobalMacroRadar）！\n\n" +
    "<i>一站直读彭博 / WSJ / FT / 路透宏观经济与金融市场内参，高分主报道精选不刷屏，按全球开盘节点定时送达＋高分突发。</i>\n\n" +
    "• <b>每日签到领积分（+10 积分/天）</b>：未签到余额为 0；签到后可解锁全部付费财经报道（🏦 <b>2 积分/篇</b> · 当日重看 0 积分）。\n" +
    "• <b>财经 VIP 专享</b>：免积分畅读 19 家全球付费财经媒体全量全文与独立财经资讯库（免实名 USDT）。\n\n" +
    "👇 <b>无需记忆任何口令</b>，点击下方菜单即可开始！",
  pinnedGroupPanel:
    "📌 <b>AI Tech Radar 前沿 AI 雷达｜频道快捷导航</b>\n" +
    "<i>替代 $1,500+/年 彭博 / FT / NYT / The Information · 前沿 AI ＋ 硅谷大V ＋ 24h 工具</i>\n\n" +
    "📅 <b>每日签到领 +10 积分</b>：签完即得当日免费积分，自由解锁 <b>AI 精选（💎 2 分 · ⚡ 1 分）</b>\n" +
    "👆 <b>标题全显直点</b>：点击频道内任意标题或 🌐 按钮，即刻在私聊阅读完整正文与 15 语翻译\n" +
    "🪙 <b>免 KYC USDT 直开</b>：支持 Base/TRC20 链上秒核销，AI VIP 免积分全量畅读",
  pinnedGroupPanelFin:
    "📌 <b>Macro &amp; Finance Radar 全球财经雷达｜频道快捷导航</b>\n" +
    "<i>替代 $1,500+/年 彭博 / WSJ / FT / 路透 · 全球宏观与金融市场高分精选</i>\n\n" +
    "📅 <b>每日签到领 +10 积分</b>：签完即得当日免费积分，自由解锁 <b>付费经济财经（🏦 2 分/篇）</b>\n" +
    "👆 <b>标题全显直点</b>：点击频道内任意标题或 🌐 按钮，即刻在私聊阅读完整正文与 15 语翻译\n" +
    "🪙 <b>免 KYC USDT 直开</b>：支持 Base/TRC20 链上秒核销，财经 VIP 免积分全量畅读",
  groupNewMemberWelcome:
    "👋 欢迎关注 AI Tech Radar 前沿 AI 雷达！每日签到即可领取 10 积分解锁精选 AI 报道，点击下方按钮立即体验：",
  groupNewMemberWelcomeFin:
    "👋 欢迎关注 Macro &amp; Finance Radar 全球财经雷达！每日签到即可领取 10 积分解锁精选财经报道，点击下方按钮立即体验：",

  guideText:
    "📖 <b>AI Tech Radar 前沿 AI 雷达极速指南（积分制 · 零口令）</b>\n\n" +
    "1️⃣ <b>每日签到领 +10 积分</b>（点底部 📅）：未签到为 0 积分；签到即领 <b>10 积分</b>，自由解锁 💎 付费深度 AI（<b>2 积分/篇</b>）或 ⚡ AI 快讯（<b>1 积分/篇</b>），当日重看免扣。\n" +
    "2️⃣ <b>直接点标题 / 一键翻译</b>：点击频道内任意标题或 🌐 按钮，立即展开核心要点与 15 语母语正文。\n" +
    "3️⃣ <b>实时快报 ＋ 硅谷大V ＋ 工具榜</b>：频道实时推送权威头条＋1 条大V洞察＋1 款前沿工具且绝不重复；全部大V与工具榜需 AI VIP 解锁。\n" +
    "4️⃣ <b>AI VIP 会员</b>（点 👑）：免积分畅读本频道全部付费外媒、大V、工具与全库归档，支持 USDT 秒生效。",
  guideTextFin:
    "📖 <b>Macro &amp; Finance Radar 全球财经雷达极速指南（积分制 · 零口令）</b>\n\n" +
    "1️⃣ <b>每日签到领 +10 积分</b>（点底部 📅）：未签到为 0 积分；签到即领 <b>10 积分</b>，自由解锁 🏦 付费财经报道（<b>2 积分/篇</b>），当日重看免扣。\n" +
    "2️⃣ <b>直接点标题 / 一键翻译</b>：点击频道内任意标题或 🌐 按钮，立即展开核心要点与 15 语母语正文。\n" +
    "3️⃣ <b>开盘定时内参 ＋ 高分突发</b>：按亚盘/欧盘/美东宏观数据/FOMC/美股收盘定时送达，仅推同题最高分报道。\n" +
    "4️⃣ <b>财经 VIP 会员</b>（点 👑）：免积分畅读 19 家全球付费财经媒体与独立财经全库，支持 USDT 秒生效。",

  chooseLangTitle: "🌐 <b>请选择你的对话与阅读语言</b>\n<i>切换后，菜单、每日推送与文章图文都将自动使用你选择的语言。</i>",
  langUpdated: "✅ 已将语言切换为 <b>{langName}</b>！后续菜单与资讯图文都将按此语言呈现。",
  channelTranslateReady:
    "🌐 <b>已自动为您翻译为 {langName}（频道原帖 1:1 译本）</b>\n" +
    "<i>点击下方任意标题即可用积分或 VIP 解锁全文，或点 🌐 切换 15 种语言。</i>",
  mirrorAutoPushHeader:
    "🔔 <b>频道实时转译同步（{langName}）</b>\n" +
    "<i>本频道最新推送已自动同步翻译送达；点击标题解锁详情，或点下方按钮随时暂停。</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>已为您开启「频道自动转译」：后续本频道实时快讯与早晚报都会自动翻译为{langName}私信发送，无需每次手动点击。</i>",
  btnMirrorOn: "🔔 自动转译：已开启",
  btnMirrorOff: "🔕 自动转译：已关闭",
  mirrorToggleNoticeOn: "🔔 已开启频道自动转译！后续本频道每条新推送都会自动翻译私信送达。",
  mirrorToggleNoticeOff: "🔕 已暂停频道自动转译。点频道 🌐 或再次点此按钮即可随时恢复。",

  checkinSuccess:
    "✅ <b>每日签到成功！</b>（已连续签到 <b>{streak}</b> 天）\n" +
    "🪙 <b>已发放 +{dailyPoints} 积分</b>（当前余额：<b>{pointsLeft}/{dailyPoints}</b> 积分）\n" +
    "• <b>积分规则：</b>本频道资讯详情均可消费积分解锁（💎/🏦 <b>2 积分/篇</b> · ⚡ <b>1 积分/篇</b> · 当日复看免扣）\n" +
    "• <b>今日可兑：</b>最多 <b>{finLeft}/{finMax}</b> 篇付费深度，或 <b>{pointsLeft}</b> 篇快讯（大V与工具榜解锁全部需 VIP）",
  checkinAlready:
    "📅 你今天已经签到过啦！（已连续签到 <b>{streak}</b> 天）\n" +
    "🪙 <b>当前积分余额：</b><b>{pointsLeft}/{dailyPoints}</b> 积分（💎/🏦 2 积分/篇 · ⚡ 1 积分/篇）\n" +
    "• <b>剩余可兑：</b>最多约 <b>{finLeft}/{finMax}</b> 篇付费深度或 <b>{pointsLeft}</b> 篇快讯（今日已解锁 <b>{readCount}</b> 篇）",
  checkinPickPrompt:
    "🧭 <b>请直接进入今日精选或完整资讯库浏览并用积分解锁：</b>",
  needCheckinFirst:
    "🔒 <b>需要签到积分方可解锁全文</b>\n\n" +
    "解锁本篇资讯详情需消耗 <b>{cost} 积分</b>，您今日尚未签到（当前余额 <b>0 积分</b>）。\n" +
    "点击下方「📅 每日签到」领取 <b>+{dailyPoints} 积分</b> 后，即可确认扣分解锁！",
  needCheckinPointsGate:
    "🔒 <b>今日尚未签到 · 当前积分余额：0 积分</b>\n\n" +
    "每日免费签到领取 <b>+{dailyPoints} 积分</b> 后，即可消费积分解锁 AI 报道详情：\n" +
    "• 💎 付费深度 AI：<b>2 积分 / 篇</b>\n" +
    "• ⚡ AI 热点快讯：<b>1 积分 / 篇</b>\n" +
    "• 🗣️ 硅谷大 V 推文 &amp; 🛠️ 24h 工具：<b>仅开放 1 个免费样板，解锁全部需开通 AI VIP（不可消耗积分）</b>\n\n" +
    "👇 立即一键签到领积分，或开通 AI VIP 免积分全量畅读！",
  needCheckinPointsGateFin:
    "🔒 <b>今日尚未签到 · 当前积分余额：0 积分</b>\n\n" +
    "每日免费签到领取 <b>+{dailyPoints} 积分</b> 后，即可消费积分解锁付费经济财经报道详情：\n" +
    "• 🏦 彭博 / WSJ / FT / 路透财经内参：<b>2 积分 / 篇</b>\n" +
    "• ♻️ 同日重复阅读：<b>0 积分</b>\n\n" +
    "👇 立即一键签到领积分，或开通财经 VIP 免积分全量畅读！",
  quotaReached:
    "🔒 <b>当前积分不足</b>（解锁本篇需 <b>{cost} 积分</b> · 今日剩余 <b>{pointsLeft}/{dailyPoints}</b> 积分 · 已解锁 {used} 篇）\n\n" +
    "{vipBanner}\n\n" +
    "⚡ 告别每年 $1,500+ 外媒高价订阅 —— 支持 <b>USDT / USDC (Base / TRC20)</b> 免实名自动核销，约 10 秒开通！",
  creditConfirmCard:
    "🪙 <b>确认消耗积分解锁资讯详情</b>\n" +
    "<code>────────────────────────</code>\n" +
    "{badge} <b>{sourceName}</b>{scoreTag}\n" +
    "📰 <b>{title}</b>\n\n" +
    "• <b>本次消耗：</b><code>-{cost} 积分</code> <i>（VIP 会员免扣无限读）</i>\n" +
    "• <b>积分余额：</b><b>{pointsLeft}/{dailyPoints}</b> → 解锁后剩余 <b>{afterPoints}/{dailyPoints}</b> 积分\n" +
    "• <b>当日复看：</b><i>今日解锁后可无限次免费重看</i>",
  btnConfirmCreditUnlock: "🪙 确认消耗 {cost} 积分解锁正文",
  creditUnlockReceipt:
    "✅ <b>已扣除 -{cost} 积分 · 今日剩余 {pointsLeft}/{dailyPoints} 积分</b>\n" +
    "📖 <i>{title}</i> 已成功解锁（当日复看免扣分）",
  creditArticleFooter: "🪙 <i>本次消耗 {cost} 积分 · 今日剩余 {pointsLeft}/{dailyPoints} 积分（当日重看免扣）</i>",
  creditRereadFooter: "✅ <i>今日已解锁复看（免扣分 · 当前余额 {pointsLeft}/{dailyPoints} 积分）</i>",
  vipOnlyFeature:
    "👑 <b>VIP 付费专属（无法消耗积分解锁）</b>\n\n" +
    "硅谷大 V 推文原声与 24h 飙升工具榜<b>仅开放 1 个免费样板体验</b>，解锁全部内容与详情必须加入付费 VIP（<b>不支持使用每日积分兑换</b>）。\n\n" +
    "{vipBanner}",

  tierPremium: "付费墙深度",
  tierStandard: "AI 快讯",
  tierFinance: "付费财经精选",

  digestHeader: "📡 <b>AI 前沿雷达</b>  ·  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>🔵 <b>AI 前沿赛道</b>  ·  大模型 · 芯片算力 · 硅谷大V · 24h 工具</blockquote>",
  finDigestHeader: "📈 <b>【全球经济财经 · 定时内参】</b>  ·  <code>{slotLabel}</code>",
  finBreakingHeader: "🚨📈 <b>【全球财经 · 高分突发快报】</b>  ·  <code>刚刚发生</code>",
  finTodayHeader: "🏦 <b>【经济财经精选 · 今日必读】</b>  ·  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>🟡 <b>全球经济财经赛道</b>  ·  19 家全球付费财经媒体\n💹 央行利率 · 宏观经济 · 股市财报 · 汇率大宗 · 评分精选去重</blockquote>",
  sectionPremiumFree: "💎 <b>精选付费深度</b>  <i>签到 2 积分/篇 · 限 {n} 篇</i>",
  sectionStandardFree: "⚡ <b>实时 AI 快讯</b>  <i>签到 1 积分/篇 · 限 {n} 篇</i>",
  sectionFinanceFree: "💎 <b>全付费源财经精选</b>  <i>签到 2 积分/篇 · 限 {n} 篇</i>",
  sectionFinanceAll: "📰 <b>本期财经要闻（共 {total} 条 · 标题全显）</b>  <i>消费积分或 VIP 均可解锁详情</i>",
  sectionFinanceTop5: "📰 <b>本期前 {visible} 条财经标题</b>  <i>（共 {total} 条 · 支持积分或 VIP 解锁）</i>",
  sectionFinanceMasked: "🔓 <b>更多重点财经要闻（+{hidden} 条）</b>  <i>标题全显 · 支持积分 / VIP 解锁</i>",
  sectionMaskedVip: "🔓 <b>更多深度资讯（标题全显）</b>  <i>支持消耗积分或 VIP 解锁正文</i>",
  flashCelebSection: "🗣️ <b>大V价值洞察</b>  <i>（仅显 1 条 · 解锁全部需付费 VIP）</i>",
  flashToolSection: "🛠️ <b>最新前沿工具</b>  <i>（仅显 1 款 · 解锁全部需付费 VIP）</i>",
  flashMoreLockedTag: "<i>（另有 +{n} 条 🔒 仅付费 VIP）</i>",
  vipBannerHeader: "👑 <b>VIP 全量情报 · 免撞付费墙直读</b>",
  vipBannerPaywallLine: "<b>付费深度</b>  还有 <b>+{count}</b> 篇未解锁（近 {hours}h）\n{breakdown}",
  vipBannerExtrasLine: "<b>AI 会员同步解锁</b>\n同题去重优先快报（支持免打扰）· 硅谷大 V X 原声 · 24h 飙升工具与免费平替 · 15 语直读 · 全库检索",
  finVipBannerHeader: "💹 <b>经济财经 VIP · 免墙直读彭博 / WSJ / FT / 路透全文</b>",
  finVipBannerPaywallLine: "<b>付费财经</b>  还有 <b>+{count}</b> 篇深度报道（近 {hours}h）\n{breakdown}",
  finVipBannerExtrasLine: "<b>财经专享包含</b>\n19 家全球付费财经全量全文（彭博/WSJ/FT/路透/经济学人/巴伦/日经）· 高分同题去重 · 独立财经资讯库全库翻阅",
  vipBannerSimple: "• 替代彭博/WSJ/FT 高价订阅 + 同题去重优先快报 + 硅谷大 V 原声、24h 工具榜与全库检索",
  vipRealtimeBadge: "🚨 <b>【VIP 优先 AI 快报】</b>",
  publicFlashHeader: "🤖⚡ <b>【AI 科技 · 实时快报】</b>  ·  <code>刚刚更新</code>",
  publicFlashMoreHeader: "🔓 <b>更多实时焦点报道</b>  <i>（标题全显 · 消费积分或 VIP 解锁正文）</i>",
  realtimeVipOnlyNotice:
    "🔒 <b>实时快推详情为 VIP 会员专享</b>\n\n" +
    "频道内每轮实时快推（含突发头条、大V洞察与最新工具）的完整正文仅对 <b>VIP 会员</b>开放直读。\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>提示：非会员点击下方「📅 每日签到领 +10 积分」，即可用免费积分解锁今日 AI 精选正文！</i>",
  vipLockedArticleNotice:
    "🔒 <b>VIP 专属深度情报</b>\n\n" +
    "该篇进阶深度报道的正文仅限 <b>VIP 会员</b>免积分直接解锁阅读。\n" +
    "普通用户每日签到领取 <b>+10 积分</b> 后，可在 <b>📰 今日资讯</b> 中消耗积分解锁今日精选（💎 2 分/篇 · ⚡ 1 分/篇）。\n\n" +
    "{vipBanner}",
  finRealtimeVipOnlyNotice:
    "🔒 <b>财经定时快报详细内容为会员专享</b>\n\n" +
    "频道定时推送中彭博 / WSJ / FT / 路透 / 经济学人 / 巴伦周刊的完整图文正文与可播放视频，仅对 <b>经济财经 VIP</b> 开放直读。\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>提示：普通用户每日完成「📅 每日签到」领取 <b>+10 积分</b>（2 分/篇），可在私聊免费解锁今日付费财经精选！</i>",
  finVipLockedArticleNotice:
    "🔒 <b>经济财经 VIP 专属情报</b>\n\n" +
    "该篇扩展财经报道的正文仅限 <b>经济财经 VIP</b> 免积分直读。\n" +
    "普通用户每日签到领取 <b>+10 积分</b> 后，可在私聊消耗积分（2 分/篇）解锁今日精选付费财经报道。\n\n" +
    "{vipBanner}",

  keyTakeaways: "💡 <b>核心事实要点</b>",
  translatingHint: "🌐 正在为你实时翻译，请稍候...",
  articleNotFound: "⚠️ 未找到该资讯或已归档，请点击 📰 今日资讯 查看最新内容。",
  vipActiveBadge: "👑 VIP 会员生效中（到期时间：{date} UTC）",
  freeStatusBadge: "🆓 免费用户 · 🪙 今日积分余额：<b>{pointsLeft}/{dailyPoints}</b>（💎 付费深度 2 分 · ⚡ 快讯 1 分）",

  vipMenuTitle:
    "👑 <b>AI 情报雷达 VIP · 1 份订阅替代 $1,500+/年 付费外媒</b>\n\n" +
    "<i>单家外媒月费 $35–$75 且充斥非 AI 噪音，在这里 1 站直读：</i>\n" +
    "• <b>39 家顶级信源免墙直读</b>：全量解锁彭博社、WSJ、FT、纽约时报、Wired 完整图文与 5W1H 核心要点\n" +
    "• <b>100% AI 垂直降噪 · 同题不刷屏</b>：权威媒体优先主推、同事件自动去重，支持自定义免打扰与晨间汇总\n" +
    "• <b>硅谷大 V 原声 + 24h 工具库</b>：Altman/Karpathy/Musk 等 X 原声精译、24h 飙升榜、严选免费平替与 <code>/search</code> 全库检索\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>免实名 USDT / USDC 链上自动核销</b>（零 KYC · Base 手续费 &lt;$0.01 · 到账约 10 秒开通）：",
  vipMenuTitleFin:
    "💹 <b>经济财经 VIP · 免墙直读 19 家全球付费财经媒体</b>\n\n" +
    "<i>专攻宏观政策、全球股市、利率汇率、贸易大宗与企业财报 · 严格去重高分推送：</i>\n" +
    "• <b>19 家全球付费外媒免墙直读</b>：彭博社、WSJ、FT、路透社、经济学人、巴伦周刊、日经亚洲、MarketWatch 等全量图文与视频\n" +
    "• <b>纯新闻评分精选 ＋ 独立财经全库</b>：推送只发同题最高分报道；其余同题多信源版本保留在 <b>🏛️ 财经资讯库</b> 随时翻阅对比\n" +
    "• <b>开盘节点定时推送</b>：亚盘开盘 · 伦敦欧盘 · 美东 08:30 宏观数据 · FOMC 决议 · 美股收盘，节拍克制不打扰\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>免实名 USDT / USDC 链上自动核销</b>（零 KYC · Base 手续费 &lt;$0.01）：",
  vipMenuTitleBundle:
    "🔥 <b>AI + 经济财经 双料 VIP · 立享 7 折整合特惠</b>\n\n" +
    "<i>一次打通【前沿 AI 情报】＋【全球付费财经内参】，双料合计直打 7 折！</i>\n" +
    "• <b>包含全部 AI VIP</b>：39 家顶级信源免墙直读 + 优先快报（免打扰）+ 硅谷大 V + 24h 工具库 + 免费平替\n" +
    "• <b>包含全部财经 VIP</b>：彭博/WSJ/FT/路透等 11 家全球付费财经全文 + 情绪与关联标的信号 + 定时开盘速递\n" +
    "• <b>7 折专属价差</b>：月卡仅 <b>$9.66</b>（原 $13.80）· 季卡 <b>$18.06</b>（早鸟，原 $25.80）· 年卡 <b>$55.86</b>（早鸟，原 $79.80）\n\n" +
    "{foundingLine}\n" +
    "{vipBanner}\n\n" +
    "💳 <b>免实名 USDT / USDC 链上自动核销</b>（零 KYC · Base 手续费 &lt;$0.01 · 到账秒双开通）：",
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
    "🎉 <b>链上核销成功！已为你开通【{trackLabel}】！</b>\n\n" +
    "• 交易哈希：<code>{txHash}</code>\n" +
    "• 有效期至：<b>{vipUntil} UTC</b>\n\n" +
    "✅ 对应权限已即时生效，点击下方按钮立即直读全部深度报道与信号：",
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
    "你仍可继续使用 📅 每日签到领取 +10 积分解锁精选资讯，随时点击 👑 VIP 即可重新激活免积分畅读特权！",
};

const ZH_HANT = {
  ...ZH_HANS,
  appName: "AI 前沿雷達",
  digestHeader: "📡 <b>AI 前沿雷達</b>  ·  <code>{slotLabel}</code>",
  kbCheckin: "📅 簽到領積分",
  kbToday: "🤖 今日 AI",
  kbFinance: "💹 經濟財經",
  kbAiLib: "📚 AI 資訊庫",
  kbFinLib: "🏛️ 財經資訊庫",
  kbPremium: "💎 付費牆深度",
  kbCelebs: "🗣️ 大V與工具",
  kbTools: "🔥 24h 飆升榜",
  kbFreebies: "🆓 免費平替",
  kbVip: "👑 VIP / 設置",
  kbLang: "🌐 切換語言",
  btnCheckin: "📅 每日簽到領 +10 積分",
  btnToday: "🤖 AI 資訊 (1-2分/篇)",
  btnFinanceToday: "💹 經濟財經 (2分/篇)",
  btnFinanceCheckin: "📅 簽到領積分 · 財經",
  btnFinanceVipDetail: "👑 開通財經 VIP",
  btnBundleSave: "🔥 雙料 7折合購",
  btnPlanTrackAi: "🤖 AI 專享",
  btnPlanTrackFin: "💹 財經專享",
  btnPlanTrackBundle: "🔥 雙料 7折",
  trackAiName: "AI 情報 VIP",
  trackFinName: "經濟財經 VIP",
  trackBundleName: "AI + 財經雙料 VIP (7折)",
  trackSelectAiTab: "🤖 AI 資訊 (1-2分/篇)",
  trackSelectFinTab: "💹 經濟財經 (2分/篇)",
  btnAiLibrary: "📚 AI 資訊庫",
  btnFinLibrary: "🏛️ 財經資訊庫",
  btnSearchAiLib: "🔍 搜 AI 庫",
  btnSearchFinLib: "🔍 搜財經庫",
  btnExtrasShort: "🗣️ 大V & 工具",
  btnLangShort: "🌐 語言",
  btnVipShort: "👑 VIP",
  btnFinVipShort: "👑 財經VIP",
  btnBundleShort: "🔥 7折雙料",
  aiTrackQuote: "<blockquote>🔵 <b>AI 前沿賽道</b>  ·  大模型 · 晶片算力 · 矽谷大V · 24h 工具</blockquote>",
  finDigestHeader: "📈 <b>【全球經濟財經 · 定時內參】</b>  ·  <code>{slotLabel}</code>",
  finBreakingHeader: "🚨📈 <b>【全球財經 · 高分突發快報】</b>  ·  <code>剛剛發生</code>",
  finTodayHeader: "🏦 <b>【經濟財經精選 · 今日必讀】</b>  ·  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>🟡 <b>全球經濟財經賽道</b>  ·  19 家全球付費財經媒體\n💹 央行利率 · 宏觀經濟 · 股市財報 · 匯率大宗 · 評分精選去重</blockquote>",
  sectionFinanceFree: "💎 <b>全付費源財經精選</b>  <i>簽到 2 積分/篇 · 限 {n} 篇</i>",
  sectionFinanceAll: "📰 <b>本期財經要聞（共 {total} 條 · 標題全顯）</b>  <i>消費積分或 VIP 均可解鎖詳情</i>",
  sectionFinanceTop5: "📰 <b>本期前 {visible} 條財經標題</b>  <i>（共 {total} 條 · 支援積分或 VIP 解鎖）</i>",
  sectionFinanceMasked: "🔓 <b>更多重點財經要聞（+{hidden} 條）</b>  <i>標題全顯 · 支援積分 / VIP 解鎖</i>",
  flashCelebSection: "🗣️ <b>大V價值洞察</b>  <i>（僅顯 1 條 · 解鎖全部需付費 VIP）</i>",
  flashToolSection: "🛠️ <b>最新前沿工具</b>  <i>（僅顯 1 款 · 解鎖全部需付費 VIP）</i>",
  flashMoreLockedTag: "<i>（另有 +{n} 條 🔒 僅付費 VIP）</i>",
  creditConfirmCard:
    "🪙 <b>確認消耗積分解鎖資訊詳情</b>\n" +
    "<code>────────────────────────</code>\n" +
    "{badge} <b>{sourceName}</b>{scoreTag}\n" +
    "📰 <b>{title}</b>\n\n" +
    "• <b>本次消耗：</b><code>-{cost} 積分</code> <i>（VIP 會員免扣無限讀）</i>\n" +
    "• <b>積分餘額：</b><b>{pointsLeft}/{dailyPoints}</b> → 解鎖後剩餘 <b>{afterPoints}/{dailyPoints}</b> 積分\n" +
    "• <b>當日複看：</b><i>今日解鎖後可無限次免費重看</i>",
  btnConfirmCreditUnlock: "🪙 確認消耗 {cost} 積分解鎖正文",
  creditUnlockReceipt:
    "✅ <b>已扣除 -{cost} 積分 · 今日剩餘 {pointsLeft}/{dailyPoints} 積分</b>\n" +
    "📖 <i>{title}</i> 已成功解鎖（當日複看免扣分）",
  creditArticleFooter: "🪙 <i>本次消耗 {cost} 積分 · 今日剩餘 {pointsLeft}/{dailyPoints} 積分（當日重看免扣）</i>",
  creditRereadFooter: "✅ <i>今日已解鎖複看（免扣分 · 目前餘額 {pointsLeft}/{dailyPoints} 積分）</i>",
  vipOnlyFeature:
    "👑 <b>VIP 付費專屬（無法消耗積分解鎖）</b>\n\n" +
    "矽谷大 V 推文原聲與 24h 飆升工具榜<b>僅開放 1 個免費樣板體驗</b>，解鎖全部內容與詳情必須加入付費 VIP（<b>不支援使用每日積分兌換</b>）。\n\n" +
    "{vipBanner}",
  needCheckinPointsGate:
    "🔒 <b>今日尚未簽到 · 目前積分餘額：0 積分</b>\n\n" +
    "請先點擊下方「📅 每日簽到」免費領取 <b>+{dailyPoints} 積分</b>，即可解鎖今日 AI 精選內容：\n" +
    "• 💎 付費深度 AI：<b>2 積分 / 篇</b>\n" +
    "• ⚡ AI 熱點快訊：<b>1 積分 / 篇</b>\n" +
    "• 🗣️ 矽谷大 V &amp; 🛠️ 24h 工具：<b>僅 1 個免費樣板，其餘須 AI VIP</b>",
  needCheckinPointsGateFin:
    "🔒 <b>今日尚未簽到 · 目前積分餘額：0 積分</b>\n\n" +
    "請先點擊下方「📅 每日簽到」免費領取 <b>+{dailyPoints} 積分</b>，即可解鎖今日經濟財經報導：\n" +
    "• 🏦 全付費源財經內參：<b>2 積分 / 篇</b>\n" +
    "• ♻️ 同日重讀免費（<b>0 積分</b>）",
  finVipBannerHeader: "💹 <b>經濟財經 VIP · 免牆直讀彭博 / WSJ / FT / 路透全文</b>",
  finVipBannerPaywallLine: "<b>付費財經</b>  還有 <b>+{count}</b> 篇深度報導（近 {hours}h）\n{breakdown}",
  finVipBannerExtrasLine: "<b>財經專享包含</b>\n彭博/WSJ/FT/路透全量全文 · 市場情緒與加密關聯信號 · 全球開盤定時速遞",
  finRealtimeVipOnlyNotice:
    "🔒 <b>財經定時快報詳細內容為會員專享</b>\n\n" +
    "頻道定時推送中彭博 / WSJ / FT / 路透的完整正文與市場影響信號，僅對 <b>經濟財經 VIP</b> 開放。\n\n" +
    "{vipBanner}\n\n" +
    "💡 <i>提示：普通用戶完成「📅 每日簽到」領取 <b>+10 積分</b>（2 分/篇），即可在私聊解鎖今日精選付費財經報導！</i>",
  finVipLockedArticleNotice:
    "🔒 <b>經濟財經 VIP 專屬情報</b>\n\n" +
    "該篇擴展財經報導正文僅限 <b>經濟財經 VIP</b> 免積分直讀。\n\n" +
    "{vipBanner}",
  freeStatusBadge: "🆓 免費會員 · 🪙 今日積分餘額：<b>{pointsLeft}/{dailyPoints}</b>（💎 付費深度 2 分 · ⚡ 快訊 1 分）",
  btnVip: "👑 開通 VIP (USDT 秒生效)",
  btnLang: "🌐 切換語言 / Language",
  btnChannelTranslate: "🌐 一鍵翻譯 / Translate",
  btnGuide: "❓ 使用指南",
  chooseLangTitle: "🌐 <b>請選擇你的對話與閱讀語言</b>\n<i>切換後，選單、每日推送與文章圖文都將自動使用你的語言。</i>",
  langUpdated: "✅ 已將語言切換為 <b>{langName}</b>！",
  channelTranslateReady:
    "🌐 <b>已自動為您翻譯為 {langName}（頻道原帖 1:1 譯本）</b>\n" +
    "<i>點擊下方任意標題即可解鎖全文，或點 🌐 切換 15 種語言。</i>",
  mirrorAutoPushHeader:
    "🔔 <b>頻道即時轉譯同步（{langName}）</b>\n" +
    "<i>本頻道最新推播已自動同步翻譯送達；點擊標題解鎖詳情，或點下方按鈕隨時暫停。</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>已為您開啟「頻道自動轉譯」：後續本頻道即時快訊與早晚報都會自動翻譯為{langName}私訊發送，無需每次手動點擊。</i>",
  btnMirrorOn: "🔔 自動轉譯：已開啟",
  btnMirrorOff: "🔕 自動轉譯：已關閉",
  mirrorToggleNoticeOn: "🔔 已開啟頻道自動轉譯！後續本頻道每則新推播都會自動翻譯私訊送達。",
  mirrorToggleNoticeOff: "🔕 已暫停頻道自動轉譯。點頻道 🌐 或再次點此按鈕即可隨時恢復。",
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
    "該篇進階深度報導正文僅限 <b>VIP 會員</b>免積分解鎖閱讀。\n" +
    "普通用戶每日簽到領取 <b>+10 積分</b> 後，可在 <b>📰 今日資訊</b> 消耗積分解鎖今日精選（💎 2 分/篇 · ⚡ 1 分/篇）。\n\n" +
    "{vipBanner}",
};

const RU = {
  kbCheckin: "📅 Отметка (+10)",
  kbToday: "📰 Новости ИИ",
  kbPremium: "💎 Платные СМИ",
  kbExtras: "🗣️ Лидеры и ИИ",
  kbVip: "👑 VIP / Статус",
  kbLang: "🌐 Язык",
  btnCheckin: "📅 Отметка (+10 баллов)",
  btnToday: "🤖 Дайджест ИИ (1-2б)",
  btnVip: "👑 Открыть VIP (USDT)",
  btnLang: "🌐 Сменить язык",
  btnChannelTranslate: "🌐 Перевод / Translate",
  btnGuide: "❓ Инструкция",
  welcomeDm:
    "👋 Добро пожаловать в <b>AI Tech Radar</b> (@AINewsRadarDaily)!\n\n" +
    "• <b>Ежедневная отметка (+10 баллов)</b>: отмечайтесь бесплатно каждый день и открывайте подборки ИИ (💎 платные СМИ <b>2 балла</b> · ⚡ новости ИИ <b>1 балл</b>).\n" +
    "• <b>AI VIP (USDT без KYC)</b>: безлимитный доступ к 39 СМИ об ИИ, лидерам в X и инструментам 24ч.\n\n" +
    "👇 Команды запоминать не нужно — пользуйтесь кнопками ниже!",
  pinnedGroupPanel:
    "📌 <b>AI Tech Radar — Навигация по каналу</b>\n<i>39+ топ-СМИ (Bloomberg/FT/NYT) · ИИ, лидеры X и инструменты 24ч без дублей · USDT без KYC</i>",
  chooseLangTitle: "🌐 <b>Выберите ваш язык</b>",
  langUpdated: "✅ Язык изменён на <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>Точный перевод поста канала ({langName})</b>\n" +
    "<i>Нажмите на любой заголовок ниже, чтобы открыть полный текст, или 🌐 для выбора из 15 языков.</i>",
  mirrorAutoPushHeader:
    "🔔 <b>Автоперевод поста канала ({langName})</b>\n" +
    "<i>Нажмите на заголовок для чтения или 🔕 ниже для паузы автоперевода.</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>Автоперевод канала включён — новые посты будут автоматически приходить на языке {langName}.</i>",
  btnMirrorOn: "🔔 Автоперевод: ВКЛ",
  btnMirrorOff: "🔕 Автоперевод: ВЫКЛ",
  mirrorToggleNoticeOn: "🔔 Автоперевод включён! Новые посты канала будут приходить автоматически.",
  mirrorToggleNoticeOff: "🔕 Автоперевод приостановлен. Нажмите 🌐 в канале для возобновления.",
  digestHeader: "📡 <b>AI TECH RADAR</b>  ·  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>🔵 <b>ТРЕК ИИ И ТЕХНОЛОГИЙ</b>  ·  Модели · Чипы · Лидеры ИИ</blockquote>",
  finDigestHeader: "📈 <b>[ГЛОБАЛЬНЫЕ ФИНАНСЫ]</b>  ·  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>🟡 <b>МАКРОЭКОНОМИКА И ФИНАНСЫ</b>  ·  Bloomberg · WSJ · FT · Reuters\n💹 Ставки ЦБ · Валюты · Сырьё · Рынки и крипто</blockquote>",
  sectionPremiumFree: "💎 <b>ПЛАТНАЯ ПРЕССА</b>  <i>Бесплатно {n}/день</i>",
  sectionStandardFree: "⚡ <b>ГЛАВНОЕ В ИИ</b>  <i>Бесплатно {n}/день</i>",
  sectionFinanceFree: "💎 <b>ФИНАНСОВЫЙ ОБЗОР</b>  <i>Бесплатно {n}/день</i>",
  sectionFinanceAll: "📰 <b>Главное на рынках ({total})</b>  <i>Все заголовки видны · Полный текст для VIP</i>",
  sectionFinanceTop5: "📰 <b>Топ-{visible} главных новостей рынков</b>  <i>(из {total} · Детали для VIP)</i>",
  sectionFinanceMasked: "🔒 <b>Ещё {hidden} отчётов Finance VIP</b>  <i>Заголовки открыты · Полный текст для VIP</i>",
  sectionMaskedVip: "🔒 <b>VIP РАЗДЕЛ</b>  <i>Заголовки открыты · Нажмите для доступа</i>",
  flashCelebSection: "🗣️ <b>Инсайт лидера ИИ</b>  <i>1 свежий пост</i>",
  flashToolSection: "🛠️ <b>Новый ИИ-инструмент</b>  <i>1 новинка</i>",
  flashMoreLockedTag: "<i>(ещё +{n} 🔒 VIP)</i>",
  vipBannerHeader: "👑 <b>Полный доступ VIP</b>",
  vipBannerPaywallLine: "<b>Платные СМИ</b>  ещё <b>+{count}</b> статей ({hours}ч)\n{breakdown}",
  vipBannerExtrasLine: "<b>Включено в VIP</b>\nПриоритетные сводки ИИ без дублей · Лидеры ИИ в X · Топ-инструменты 24ч · Перевод на 15 языков · Поиск по архиву",
  finVipBannerHeader: "💹 <b>Finance VIP · Bloomberg/WSJ/FT без пейволлов</b>",
  finVipBannerPaywallLine: "<b>Платные финансы</b>  ещё <b>+{count}</b> отчётов ({hours}ч)\n{breakdown}",
  finVipBannerExtrasLine: "<b>Включено в Finance VIP</b>\nПолные статьи Bloomberg · WSJ · FT · Reuters · Макросигналы (USDT без KYC)",
  btnFinanceToday: "💹 Финансы (2б)",
  btnFinanceCheckin: "📅 Отметка: Финансы (+10)",
  btnFinanceVipDetail: "👑 Finance VIP",
  btnBundleSave: "🔥 Дуэт -30%",
};

const ES = {
  kbCheckin: "📅 Check-in (+10)",
  kbToday: "📰 Noticias IA",
  kbPremium: "💎 Prensa Pro",
  kbExtras: "🗣️ Líderes / Tools",
  kbVip: "👑 VIP / Estado",
  kbLang: "🌐 Idioma",
  btnCheckin: "📅 Check-in (+10 Créditos)",
  btnVip: "👑 Desbloquear VIP (USDT)",
  btnLang: "🌐 Cambiar Idioma",
  btnChannelTranslate: "🌐 Traducir / Translate",
  btnToday: "🤖 Noticias IA (1-2pt)",
  btnFinanceToday: "💹 Finanzas (2pt)",
  btnFinanceCheckin: "📅 Check-in Finanzas (+10)",
  btnFinanceVipDetail: "👑 VIP Finanzas",
  btnBundleSave: "🔥 Dúo -30%",
  chooseLangTitle: "🌐 <b>Elige tu idioma preferido</b>",
  langUpdated: "✅ Idioma cambiado a <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>Traducción 1:1 del canal ({langName})</b>\n" +
    "<i>Toca cualquier titular abajo para leer el artículo completo, o 🌐 para elegir entre 15 idiomas.</i>",
  mirrorAutoPushHeader:
    "🔔 <b>Copia traducida automática ({langName})</b>\n" +
    "<i>Toca cualquier titular para abrirlo o pulsa 🔕 abajo para pausar el autoenvío.</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>Auto-traducción activada — los próximos envíos del canal llegarán en {langName}.</i>",
  btnMirrorOn: "🔔 Auto-traducción: ON",
  btnMirrorOff: "🔕 Auto-traducción: OFF",
  mirrorToggleNoticeOn: "🔔 ¡Auto-traducción activada! Recibirás los próximos envíos en tu idioma.",
  mirrorToggleNoticeOff: "🔕 Auto-traducción pausada. Toca 🌐 en el canal para reanudarla.",
  digestHeader: "📡 <b>AI TECH RADAR</b>  ·  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>🔵 <b>CANAL IA Y TECH</b>  ·  Modelos · Chips · Líderes IA</blockquote>",
  finDigestHeader: "📈 <b>[FINANZAS GLOBALES]</b>  ·  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>🟡 <b>MACROECONOMÍA Y FINANZAS</b>  ·  Bloomberg · WSJ · FT · Reuters\n💹 Bancos Centrales · Tipos · Divisas · Mercados y Cripto</blockquote>",
  sectionPremiumFree: "💎 <b>PRENSA PREMIUM</b>  <i>Gratis {n}/día</i>",
  sectionStandardFree: "⚡ <b>TITULARES DE IA</b>  <i>Gratis {n}/día</i>",
  sectionFinanceFree: "💎 <b>FINANZAS PRO</b>  <i>Gratis {n}/día</i>",
  sectionFinanceAll: "📰 <b>Mercados ({total})</b>  <i>Todos visibles · Análisis completo solo VIP</i>",
  sectionFinanceTop5: "📰 <b>Top {visible} Noticias de Mercado</b>  <i>(de {total} · Solo VIP)</i>",
  sectionFinanceMasked: "🔒 <b>+{hidden} Reportes VIP de Mercado</b>  <i>Titulares completos · Solo VIP</i>",
  sectionMaskedVip: "🔒 <b>CONTENIDO VIP</b>  <i>Titulares completos · Toca para desbloquear</i>",
  flashCelebSection: "🗣️ <b>Opinión de Líder IA</b>  <i>1 destacado</i>",
  flashToolSection: "🛠️ <b>Nueva Herramienta IA</b>  <i>1 novedad</i>",
  flashMoreLockedTag: "<i>(+{n} más 🔒 VIP)</i>",
  vipBannerHeader: "👑 <b>Acceso Completo VIP</b>",
  vipBannerPaywallLine: "<b>Prensa Premium</b>  <b>+{count}</b> artículos más ({hours}h)\n{breakdown}",
  vipBannerExtrasLine: "<b>Incluido en VIP</b>\nAlertas prioritarias sin duplicados · Líderes IA en X · Herramientas 24h · Traducción a 15 idiomas · Archivo",
  finVipBannerHeader: "💹 <b>Finance VIP · Bloomberg/WSJ/FT Sin Muros</b>",
  finVipBannerPaywallLine: "<b>Finanzas Pro</b>  <b>+{count}</b> reportes más ({hours}h)\n{breakdown}",
  finVipBannerExtrasLine: "<b>Incluye Finance VIP</b>\nBloomberg · WSJ · FT · Reuters completos · Señales macro (USDT sin KYC)",
};

const JA = {
  kbCheckin: "📅 チェックイン(+10)",
  kbToday: "📰 本日のAI",
  kbPremium: "💎 有料メディア",
  kbExtras: "🗣️ 識者＆ツール",
  kbVip: "👑 VIP / 状態",
  kbLang: "🌐 言語切替",
  btnCheckin: "📅 毎日チェックイン (+10pt)",
  btnVip: "👑 VIP登録 (USDT)",
  btnLang: "🌐 言語を切り替える",
  btnChannelTranslate: "🌐 翻訳 / Translate",
  btnToday: "🤖 AI速報 (1-2pt)",
  btnFinanceToday: "💹 世界金融 (2pt)",
  btnFinanceCheckin: "📅 金融チェックイン (+10pt)",
  btnFinanceVipDetail: "👑 金融 VIP",
  btnBundleSave: "🔥 セット 30%OFF",
  chooseLangTitle: "🌐 <b>表示・翻訳言語を選択してください</b>",
  langUpdated: "✅ 言語を <b>{langName}</b> に変更しました！",
  channelTranslateReady:
    "🌐 <b>チャンネル投稿を {langName} に1:1翻訳しました</b>\n" +
    "<i>下の見出しをタップして全文を表示、または 🌐 から15言語へ切替できます。</i>",
  mirrorAutoPushHeader:
    "🔔 <b>チャンネル自動翻訳ミラー ({langName})</b>\n" +
    "<i>見出しタップで全文へ、下の 🔕 でいつでも一時停止できます。</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>自動翻訳ミラーがONです — 今後の投稿は自動で{langName}でお届けします。</i>",
  btnMirrorOn: "🔔 自動翻訳: ON",
  btnMirrorOff: "🔕 自動翻訳: OFF",
  mirrorToggleNoticeOn: "🔔 自動翻訳をONにしました！今後のチャンネル投稿を自動送信します。",
  mirrorToggleNoticeOff: "🔕 自動翻訳を一時停止しました。再開するには 🌐 を押してください。",
  digestHeader: "📡 <b>AI TECH RADAR</b>  ·  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>🔵 <b>AIテクノロジー枠</b>  ·  最先端AI · 半導体 · 有識者動向</blockquote>",
  finDigestHeader: "📈 <b>[グローバル金融デスク]</b>  ·  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>🟡 <b>グローバル金融・経済枠</b>  ·  Bloomberg · WSJ · FT · Reuters\n💹 中央銀行・金利 · 為替・コモディティ・株式と暗号資産</blockquote>",
  sectionPremiumFree: "💎 <b>有料メディア深掘り</b>  <i>無料 {n}本/日</i>",
  sectionStandardFree: "⚡ <b>主要AIニュース</b>  <i>無料 {n}本/日</i>",
  sectionFinanceFree: "💎 <b>厳選有料金融ニュース</b>  <i>無料 {n}本/日</i>",
  sectionFinanceAll: "📰 <b>マーケット速報 ({total}本)</b>  <i>全タイトル公開 · 本文はVIP限定</i>",
  sectionFinanceTop5: "📰 <b>トップ {visible} 市場ニュース</b>  <i>(全{total}本 · 詳細はVIP限定)</i>",
  sectionFinanceMasked: "🔒 <b>さらに {hidden} 本の VIP 金融記事</b>  <i>タイトル全公開 · 本文はVIP限定</i>",
  sectionMaskedVip: "🔒 <b>VIP 限定記事</b>  <i>タイトル全公開 · タップでロック解除</i>",
  flashCelebSection: "🗣️ <b>AIリーダー注目投稿</b>  <i>最新1件</i>",
  flashToolSection: "🛠️ <b>最新AIツール</b>  <i>最新1件</i>",
  flashMoreLockedTag: "<i>(他 +{n}件 🔒 VIP限定)</i>",
  vipBannerHeader: "👑 <b>VIP フルアクセス解放</b>",
  vipBannerPaywallLine: "<b>有料メディア深掘り</b>  残り <b>+{count}</b> 本（{hours}h）\n{breakdown}",
  vipBannerExtrasLine: "<b>VIP特典</b>\n重複なし優先速報 · シリコンバレーX投稿 · 24h急上昇ツール · 15言語翻訳 · 全文検索",
  finVipBannerHeader: "💹 <b>金融VIP · Bloomberg/WSJ/FT全文</b>",
  finVipBannerPaywallLine: "<b>有料金融レポート</b>  残り <b>+{count}</b> 本（{hours}h）\n{breakdown}",
  finVipBannerExtrasLine: "<b>金融VIP特典</b>\nBloomberg・WSJ・FT・Reuters全文 · マクロ影響シグナル（KYC不要USDT）",
};

const KO = {
  kbCheckin: "📅 출석 (+10pt)",
  kbToday: "📰 오늘의 AI",
  kbPremium: "💎 유료 매체",
  kbExtras: "🗣️ 리더 & 도구",
  kbVip: "👑 VIP / 상태",
  kbLang: "🌐 언어 변경",
  btnCheckin: "📅 출석체크 (+10 포인트)",
  btnVip: "👑 VIP 업그레이드 (USDT)",
  btnLang: "🌐 언어 변경",
  btnChannelTranslate: "🌐 번역 / Translate",
  btnToday: "🤖 AI 뉴스 (1-2pt)",
  btnFinanceToday: "💹 글로벌 금융 (2pt)",
  btnFinanceCheckin: "📅 금융 출석 (+10pt)",
  chooseLangTitle: "🌐 <b>사용할 언어를 선택하세요</b>",
  langUpdated: "✅ 언어가 <b>{langName}</b>(으)로 변경되었습니다!",
  channelTranslateReady:
    "🌐 <b>채널 게시물을 {langName}로 1:1 번역했습니다</b>\n" +
    "<i>아래 제목을 눌러 전체 기사를 확인하거나 🌐 에서 15개 언어로 전환하세요.</i>",
  mirrorAutoPushHeader:
    "🔔 <b>채널 자동 번역 미러 ({langName})</b>\n" +
    "<i>제목을 눌러 열거나 아래 🔕 버튼으로 언제든 일시중지할 수 있습니다.</i>",
  mirrorAutoEnabledLine:
    "🔔 <i>채널 자동 번역이 켜졌습니다 — 앞으로 게시물이 {langName}로 자동 전송됩니다.</i>",
  btnMirrorOn: "🔔 자동 번역: ON",
  btnMirrorOff: "🔕 자동 번역: OFF",
  mirrorToggleNoticeOn: "🔔 채널 자동 번역이 켜졌습니다! 앞으로 새 소식을 자동 전달합니다.",
  mirrorToggleNoticeOff: "🔕 채널 자동 번역이 일시중지되었습니다. 채널의 🌐 버튼으로 다시 켤 수 있습니다.",
  digestHeader: "📡 <b>AI TECH RADAR</b>  ·  <code>{slotLabel}</code>",
  sectionPremiumFree: "💎 <b>유료 매체 심층</b>  <i>무료 {n}건/일</i>",
  sectionStandardFree: "⚡ <b>핵심 AI 뉴스</b>  <i>무료 {n}건/일</i>",
  sectionMaskedVip: "🔒 <b>VIP 전용 리포트</b>  <i>잠금 해제하기</i>",
  vipBannerHeader: "👑 <b>VIP 전체 인텔리전스 잠금 해제</b>",
  vipBannerPaywallLine: "<b>유료 매체 심층</b>  <b>+{count}</b>건 추가 잠김 ({hours}h)\n{breakdown}",
};

const PT = {
  kbCheckin: "📅 Check-in (+10)",
  kbToday: "📰 IA Hoje",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Idioma",
  btnCheckin: "📅 Check-in (+10 Créditos)",
  btnVip: "👑 Assinar VIP (USDT)",
  chooseLangTitle: "🌐 <b>Escolha seu idioma</b>",
  langUpdated: "✅ Idioma alterado para <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>Tradução 1:1 do canal ({langName})</b>\n" +
    "<i>Toque em qualquer manchete abaixo para ler o artigo completo, ou 🌐 para trocar entre 15 idiomas.</i>",
};

const FR = {
  kbCheckin: "📅 Check-in (+10)",
  kbToday: "📰 Actus IA",
  kbVip: "👑 VIP / Statut",
  kbLang: "🌐 Langue",
  btnCheckin: "📅 Check-in (+10 Crédits)",
  btnVip: "👑 Passer VIP (USDT)",
  chooseLangTitle: "🌐 <b>Choisissez votre langue</b>",
  langUpdated: "✅ Langue changée en <b>{langName}</b> !",
  channelTranslateReady:
    "🌐 <b>Traduction 1:1 du canal ({langName})</b>\n" +
    "<i>Appuyez sur un titre ci-dessous pour lire l'article complet, ou 🌐 pour changer de langue.</i>",
};

const DE = {
  kbCheckin: "📅 Check-in (+10)",
  kbToday: "📰 KI Heute",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Sprache",
  btnCheckin: "📅 Check-in (+10 Punkte)",
  btnVip: "👑 VIP freischalten (USDT)",
  chooseLangTitle: "🌐 <b>Sprache auswählen</b>",
  langUpdated: "✅ Sprache geändert zu <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>1:1-Übersetzung des Kanalbeitrags ({langName})</b>\n" +
    "<i>Tippen Sie unten auf eine Schlagzeile für den Volltext, oder 🌐 für 15 Sprachen.</i>",
};

const AR = {
  kbCheckin: "📅 تسجيل (+10)",
  kbToday: "📰 أخبار اليوم",
  kbVip: "👑 عضوية VIP",
  kbLang: "🌐 اللغة",
  btnCheckin: "📅 تسجيل يومي (+10 نقاط)",
  btnVip: "👑 تفعيل VIP (USDT)",
  chooseLangTitle: "🌐 <b>اختر لغتك المفضلة</b>",
  langUpdated: "✅ تم تغيير اللغة إلى <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>ترجمة 1:1 لمنشور القناة ({langName})</b>\n" +
    "<i>اضغط على أي عنوان أدناه لقراءة التقرير الكامل، أو 🌐 لتبديل اللغة.</i>",
};

const FA = {
  kbCheckin: "📅 حضور (+10)",
  kbToday: "📰 اخبار امروز",
  kbVip: "👑 عضویت VIP",
  kbLang: "🌐 زبان",
  btnCheckin: "📅 حضور روزانه (+10 امتیاز)",
  btnVip: "👑 ارتقا به VIP (USDT)",
  chooseLangTitle: "🌐 <b>زبان مورد نظر خود را انتخاب کنید</b>",
  langUpdated: "✅ زبان به <b>{langName}</b> تغییر یافت!",
  channelTranslateReady:
    "🌐 <b>ترجمه ۱:۱ پست کانال ({langName})</b>\n" +
    "<i>برای خواندن متن کامل روی هر تیتر بزنید یا از 🌐 زبان را تغییر دهید.</i>",
};

const TR = {
  kbCheckin: "📅 Giriş (+10)",
  kbToday: "📰 Bugün AI",
  kbVip: "👑 VIP / Durum",
  kbLang: "🌐 Dil",
  btnCheckin: "📅 Günlük Giriş (+10 Puan)",
  btnVip: "👑 VIP Aç (USDT)",
  chooseLangTitle: "🌐 <b>Tercih ettiğiniz dili seçin</b>",
  langUpdated: "✅ Dil <b>{langName}</b> olarak güncellendi!",
  channelTranslateReady:
    "🌐 <b>Kanal gönderisinin 1:1 çevirisi ({langName})</b>\n" +
    "<i>Tam metin için aşağıdaki başlıklara veya dil için 🌐 simgesine dokunun.</i>",
};

const ID = {
  kbCheckin: "📅 Check-in (+10)",
  kbToday: "📰 Berita AI",
  kbVip: "👑 VIP / Status",
  kbLang: "🌐 Bahasa",
  btnCheckin: "📅 Check-in (+10 Poin)",
  btnVip: "👑 Upgrade VIP (USDT)",
  chooseLangTitle: "🌐 <b>Pilih bahasa Anda</b>",
  langUpdated: "✅ Bahasa diubah ke <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>Terjemahan 1:1 postingan kanal ({langName})</b>\n" +
    "<i>Ketuk judul di bawah untuk baca lengkap, atau 🌐 untuk ganti bahasa.</i>",
};

const VI = {
  kbCheckin: "📅 Điểm danh (+10)",
  kbToday: "📰 Tin AI",
  kbVip: "👑 VIP / Trạng thái",
  kbLang: "🌐 Ngôn ngữ",
  btnCheckin: "📅 Điểm danh (+10 Điểm)",
  btnVip: "👑 Nâng cấp VIP (USDT)",
  chooseLangTitle: "🌐 <b>Chọn ngôn ngữ của bạn</b>",
  langUpdated: "✅ Đã chuyển ngôn ngữ sang <b>{langName}</b>!",
  channelTranslateReady:
    "🌐 <b>Bản dịch 1:1 từ kênh ({langName})</b>\n" +
    "<i>Chạm vào tiêu đề bên dưới để xem toàn văn, hoặc 🌐 để đổi ngôn ngữ.</i>",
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
  kbFinance: "finance",
  kbAiLib: "lib_ai",
  kbFinLib: "lib_fin",
  kbPremium: "premium",
  kbCelebs: "celebs",
  kbTools: "tools",
  kbFreebies: "freebies",
  kbVip: "vip",
  kbLang: "lang",
};

const KB_LABEL_MAP = new Map([
  ["📰 Today's AI", "today"],
  ["📰 今日资讯", "today"],
  ["📰 今日資訊", "today"],
  ["👑 VIP / Status", "vip"],
  ["👑 VIP / 状态", "vip"],
  ["👑 VIP / 狀態", "vip"],
  ["🗣️ 大V与工具", "tools"],
  ["🗣️ Leaders & Tools", "tools"],
  ["🔥 飙升工具 & 大V", "tools"],
  ["🔥 24h Tools & Leaders", "tools"],
  ["🔥 24h 飙升榜 & 大V", "tools"],
  ["🔥 24h Surging & Leaders", "tools"],
  ["💰 实战与搞钱模板", "freebies"],
  ["💰 AI Playbooks", "freebies"],
  // Legacy persistent keyboard aliases preserved for existing user chats
  ["📅 Daily Check-in", "checkin"],
  ["📅 每日签到", "checkin"],
  ["📅 每日簽到", "checkin"],
  ["📅 Отметка дня", "checkin"],
  ["📅 Check-in", "checkin"],
  ["📅 毎日チェックイン", "checkin"],
  ["📅 출석 체크", "checkin"],
  ["📅 تسجيل يومي", "checkin"],
  ["📅 حضور روزانه", "checkin"],
  ["📅 Günlük Giriş", "checkin"],
  ["📅 Check-in Harian", "checkin"],
  ["📅 Điểm danh", "checkin"],
  ["📰 Today 2+5", "today"],
  ["📰 Сегодня 2+5", "today"],
  ["📰 Hoy 2+5", "today"],
  ["📰 本日の2+5", "today"],
  ["📰 오늘 2+5", "today"],
  ["📰 Hoje 2+5", "today"],
  ["📰 Aujourd'hui 2+5", "today"],
  ["📰 Heute 2+5", "today"],
  ["📰 أخبار اليوم 2+5", "today"],
  ["📰 اخبار امروز 2+5", "today"],
  ["📰 Bugün 2+5", "today"],
  ["📰 Hari Ini 2+5", "today"],
  ["📰 Hôm nay 2+5", "today"],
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

export function buildPersistentKeyboard(lang, trackMode = "ai") {
  const isFin = trackMode === "finance";
  return {
    keyboard: isFin
      ? [
          [{ text: t(lang, "kbFinance") }, { text: t(lang, "kbFinLib") }],
          [{ text: t(lang, "kbCheckin") }, { text: t(lang, "kbVip") }],
        ]
      : [
          [{ text: t(lang, "kbToday") }, { text: t(lang, "kbAiLib") }],
          [{ text: t(lang, "kbCelebs") }, { text: t(lang, "kbTools") }],
          [{ text: t(lang, "kbCheckin") }, { text: t(lang, "kbVip") }],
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
    { command: "checkin", description: "📅 Daily Check-in (+10 Free Credits)" },
    { command: "today", description: "🤖 Today's AI Briefing (1-2 pts/art)" },
    { command: "ai_lib", description: "📚 AI News Library (Full Archive)" },
    { command: "vip", description: "👑 AI VIP Plans (USDT)" },
    { command: "lang", description: "🌐 Switch Language (15 Languages)" },
    { command: "help", description: "❓ Quick Guide" },
  ],
  zh: [
    { command: "checkin", description: "📅 每日签到领 +10 积分" },
    { command: "today", description: "🤖 今日 AI 精选 (1-2积分/篇)" },
    { command: "ai_lib", description: "📚 AI 资讯库（全库翻阅/同题多源）" },
    { command: "vip", description: "👑 开通 AI VIP 会员 (USDT)" },
    { command: "lang", description: "🌐 切换语言 (全球15语种)" },
    { command: "help", description: "❓ 零口令使用指南" },
  ],
  ru: [
    { command: "checkin", description: "📅 Ежедневная отметка (+10 баллов)" },
    { command: "today", description: "📰 Главные новости ИИ (1-2б)" },
    { command: "vip", description: "👑 AI VIP подписка (USDT)" },
    { command: "lang", description: "🌐 Сменить язык" },
    { command: "search", description: "🔍 Поиск по архиву ИИ" },
    { command: "help", description: "❓ Инструкция" },
  ],
  es: [
    { command: "checkin", description: "📅 Check-in diario (+10 créditos)" },
    { command: "today", description: "📰 Noticias IA de hoy (1-2pt)" },
    { command: "vip", description: "👑 Planes AI VIP (USDT)" },
    { command: "lang", description: "🌐 Cambiar idioma" },
    { command: "search", description: "🔍 Buscar archivo IA" },
    { command: "help", description: "❓ Guía rápida" },
  ],
  ja: [
    { command: "checkin", description: "📅 毎日チェックイン (+10pt)" },
    { command: "today", description: "📰 本日のAIニュース (1-2pt)" },
    { command: "vip", description: "👑 AI VIPプラン (USDT)" },
    { command: "lang", description: "🌐 言語を切り替え" },
    { command: "search", description: "🔍 AIアーカイブ検索" },
    { command: "help", description: "❓ 使い方ガイド" },
  ],
  ko: [
    { command: "checkin", description: "📅 매일 출석체크 (+10pt)" },
    { command: "today", description: "📰 오늘의 AI 뉴스 (1-2pt)" },
    { command: "vip", description: "👑 AI VIP 멤버십 (USDT)" },
    { command: "lang", description: "🌐 언어 변경" },
    { command: "search", description: "🔍 AI 아카이브 검색" },
    { command: "help", description: "❓ 사용 가이드" },
  ],
};

export const LOCALIZED_COMMANDS_FIN = {
  "": [
    { command: "checkin", description: "📅 Daily Check-in (+10 Free Credits)" },
    { command: "finance", description: "💹 Macro Finance Desk (2 pts/art)" },
    { command: "fin_lib", description: "🏛️ Finance Library (Full Archive)" },
    { command: "vip", description: "👑 Finance VIP Plans (USDT)" },
    { command: "lang", description: "🌐 Switch Language (15 Languages)" },
    { command: "help", description: "❓ Quick Guide" },
  ],
  zh: [
    { command: "checkin", description: "📅 每日签到领 +10 积分" },
    { command: "finance", description: "💹 今日经济财经 (2积分/篇)" },
    { command: "fin_lib", description: "🏛️ 财经资讯库（全库翻阅/同题多源）" },
    { command: "vip", description: "👑 开通财经 VIP 会员 (USDT)" },
    { command: "lang", description: "🌐 切换语言 (全球15语种)" },
    { command: "help", description: "❓ 零口令使用指南" },
  ],
  ru: [
    { command: "checkin", description: "📅 Ежедневная отметка (+10 баллов)" },
    { command: "finance", description: "💹 Глобальные финансы (2б)" },
    { command: "vip", description: "👑 Finance VIP подписка (USDT)" },
    { command: "lang", description: "🌐 Сменить язык" },
    { command: "search", description: "🔍 Поиск по архиву финансов" },
    { command: "help", description: "❓ Инструкция" },
  ],
  es: [
    { command: "checkin", description: "📅 Check-in diario (+10 créditos)" },
    { command: "finance", description: "💹 Finanzas globales (2pt)" },
    { command: "vip", description: "👑 Planes Finance VIP (USDT)" },
    { command: "lang", description: "🌐 Cambiar idioma" },
    { command: "search", description: "🔍 Buscar archivo financiero" },
    { command: "help", description: "❓ Guía rápida" },
  ],
  ja: [
    { command: "checkin", description: "📅 毎日チェックイン (+10pt)" },
    { command: "finance", description: "💹 世界経済・金融 (2pt)" },
    { command: "vip", description: "👑 金融 VIPプラン (USDT)" },
    { command: "lang", description: "🌐 言語を切り替え" },
    { command: "search", description: "🔍 金融アーカイブ検索" },
    { command: "help", description: "❓ 使い方ガイド" },
  ],
  ko: [
    { command: "checkin", description: "📅 매일 출석체크 (+10pt)" },
    { command: "finance", description: "💹 글로벌 경제·금융 (2pt)" },
    { command: "vip", description: "👑 금융 VIP 멤버십 (USDT)" },
    { command: "lang", description: "🌐 언어 변경" },
    { command: "search", description: "🔍 금융 아카이브 검색" },
    { command: "help", description: "❓ 사용 가이드" },
  ],
};

export function getLocalizedCommandsForTrack(trackMode = "ai") {
  return String(trackMode || "").toLowerCase() === "finance" ? LOCALIZED_COMMANDS_FIN : LOCALIZED_COMMANDS;
}
