var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// src/config.js
var PREMIUM_SOURCES = /* @__PURE__ */ new Set([
  "Bloomberg",
  "Wall Street Journal",
  "WSJ",
  "Financial Times",
  "FT",
  "New York Times",
  "The New York Times",
  "Washington Post",
  "The Washington Post",
  "The Economist",
  "The Information",
  "MIT Technology Review",
  "Wired AI",
  "WIRED",
  "Business Insider",
  "Fortune",
  "Barron's",
  "Nikkei Asia",
  "MarketWatch",
  "The Block",
  "Forbes"
]);
var SOURCE_AUTHORITY_SCORES = {
  bloomberg: 100,
  "wall street journal": 99,
  wsj: 99,
  "financial times": 98,
  ft: 98,
  reuters: 97,
  "the new york times": 96,
  "new york times": 96,
  nytimes: 96,
  "the economist": 95,
  economist: 95,
  "the information": 95,
  "barron's": 93,
  barrons: 93,
  "nikkei asia": 92,
  nikkei: 92,
  openai: 94,
  anthropic: 94,
  "google deepmind": 94,
  "deepmind institute": 94,
  "google blog": 92,
  google: 92,
  "meta ai": 92,
  "the washington post": 91,
  "washington post": 91,
  "associated press": 90,
  "ap news": 90,
  "bbc news": 89,
  bbc: 89,
  cnbc: 88,
  axios: 87,
  politico: 87,
  "the guardian": 86,
  guardian: 86,
  fortune: 86,
  forbes: 85,
  marketwatch: 88,
  "the block": 85,
  "mit technology review": 84,
  "mit tech review": 84,
  nature: 84,
  wired: 83,
  "wired ai": 83,
  techcrunch: 81,
  "the verge": 80,
  verge: 80,
  "ars technica": 79,
  semafor: 79,
  "business insider": 78,
  "venturebeat ai": 77,
  venturebeat: 77,
  "cbs news": 76,
  "the decoder": 75,
  decoder: 75,
  siliconangle: 74,
  "the register": 73,
  "tom's hardware": 72,
  toms: 72,
  "9to5mac": 71,
  coindesk: 71,
  "tech.eu": 70,
  bleepingcomputer: 70,
  ifixit: 70,
  "new york post": 66,
  "tech funding news": 65,
  ign: 62,
  "hacker news": 60,
  "yahoo finance": 60,
  slashdot: 55
};
var SORTED_AUTHORITY_KEYS = Object.keys(SOURCE_AUTHORITY_SCORES).sort((a, b) => b.length - a.length);
function getSourceAuthorityScore(source = "", isPremium = false) {
  const lower = String(source || "").trim().toLowerCase();
  if (lower) {
    if (lower in SOURCE_AUTHORITY_SCORES) {
      return SOURCE_AUTHORITY_SCORES[lower];
    }
    for (const key of SORTED_AUTHORITY_KEYS) {
      if (lower.includes(key)) {
        return SOURCE_AUTHORITY_SCORES[key];
      }
    }
  }
  return isPremium ? 75 : 50;
}
__name(getSourceAuthorityScore, "getSourceAuthorityScore");
var TOKEN_CONTRACTS = {
  trc20: {
    symbol: "USDT",
    networkLabel: "TRON (TRC20)",
    contract: "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
    decimals: 6,
    feeHint: "~$1-$2 network fee"
  },
  base_usdc: {
    symbol: "USDC",
    networkLabel: "Base (USDC)",
    contract: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    decimals: 6,
    feeHint: "<$0.01 fee (Recommended)"
  },
  base_usdt: {
    symbol: "USDT",
    networkLabel: "Base (USDT)",
    contract: "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2",
    decimals: 6,
    feeHint: "<$0.01 fee"
  }
};
var ERC20_TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";
function isPremiumSource(source = "", _isPaywalled = false) {
  const s = String(source || "").trim();
  if (!s) return false;
  if (PREMIUM_SOURCES.has(s)) return true;
  const lower = s.toLowerCase();
  return lower.includes("bloomberg") || lower.includes("wall street journal") || lower.includes("financial times") || lower.includes("new york times") || lower.includes("washington post") || lower.includes("economist") || lower.includes("the information") || lower.includes("mit technology review") || lower.includes("wired") || lower.includes("business insider") || lower.includes("fortune") || lower.includes("barron") || lower.includes("nikkei") || lower.includes("marketwatch") || lower.includes("the block") || lower.includes("forbes");
}
__name(isPremiumSource, "isPremiumSource");
function getQuotas(env) {
  const premium = Math.max(1, parseInt(env.FREE_PREMIUM_QUOTA || "2", 10) || 2);
  const standard = Math.max(1, parseInt(env.FREE_STANDARD_QUOTA || "5", 10) || 5);
  const finance = Math.max(1, parseInt(env.FINANCE_FREE_QUOTA || "5", 10) || 5);
  const dailyPoints = Math.max(1, parseInt(env.DAILY_CHECKIN_POINTS || "10", 10) || 10);
  return {
    premium,
    standard,
    finance,
    dailyPoints,
    costPremium: 2,
    costFinance: 2,
    costStandard: 1
  };
}
__name(getQuotas, "getQuotas");
function getArticlePointCost(article, quotas = null) {
  const q = quotas || { costPremium: 2, costFinance: 2, costStandard: 1 };
  if (article?.category === "finance") return q.costFinance;
  return Number(article?.is_premium || 0) === 1 ? q.costPremium : q.costStandard;
}
__name(getArticlePointCost, "getArticlePointCost");
function getQualityConfig(env = {}) {
  const finMin = parseFloat(env?.FINANCE_MIN_PUSH_SCORE || "68");
  const newsMin = parseFloat(env?.NEWS_MIN_PUSH_SCORE || "65");
  const finBreakMin = parseFloat(env?.FINANCE_BREAKING_MIN_SCORE || "88");
  const finBreakCooldown = Math.max(15, parseInt(env?.FINANCE_BREAKING_COOLDOWN_MINS || "90", 10) || 90);
  const finBreakDailyCap = Math.max(1, parseInt(env?.FINANCE_BREAKING_DAILY_CAP || "4", 10) || 4);
  return {
    financeMinPushScore: Number.isFinite(finMin) && finMin > 0 ? finMin : 68,
    newsMinPushScore: Number.isFinite(newsMin) && newsMin > 0 ? newsMin : 65,
    financeBreakingMinScore: Number.isFinite(finBreakMin) && finBreakMin > 0 ? finBreakMin : 88,
    financeBreakingCooldownMins: finBreakCooldown,
    financeBreakingDailyCap: finBreakDailyCap
  };
}
__name(getQualityConfig, "getQualityConfig");
function getWorkerTrackMode(env = {}) {
  const clean = String(env?.TRACK_MODE || "ai").toLowerCase().trim();
  return clean === "finance" || clean === "fin" ? "finance" : "ai";
}
__name(getWorkerTrackMode, "getWorkerTrackMode");
function getChannelProfile(env = {}) {
  const trackMode = getWorkerTrackMode(env);
  const siteBase = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  if (trackMode === "finance") {
    const title2 = env.CHANNEL_TITLE || "Macro & Finance Radar | Global Markets & Economy";
    const description2 = env.CHANNEL_DESCRIPTION || "Bloomberg\xB7WSJ\xB7FT\xB7Reuters | Central Banks, Rates, Markets & Macro Catalysts \u2014 15-Lang Bot Translation \xB7 Zero-KYC USDT (Base/TRC20) \u{1F449} @MacroFinanceRadarBot";
    const shortDescription2 = env.BOT_SHORT_DESCRIPTION || "Bloomberg\xB7WSJ\xB7FT\xB7Reuters Global Macro & Finance \xB7 15-Lang Bot Translation \xB7 Zero-KYC USDT";
    const botDescription2 = env.BOT_DESCRIPTION || "\u{1F4C8} Skip $1,500+/yr paywalls on Bloomberg, WSJ, FT & Reuters.\n\n\u2022 Global Macro & Finance Desk: Central banks, rates, equities, trade, commodities & market catalysts \u2014 quality-scored and deduplicated.\n\u2022 Scheduled Market Sessions + 88+ Tier-1 Breaking Wire Flashes across global opens.\n\u2022 Daily Check-in Credits (+10 pts): Unlock paid global finance reports in 15 languages.\n\u2022 Zero-KYC Crypto Payment: Auto-activates via USDT / USDC (Base <$0.01 or TRC20) \xB7 30% OFF AI + Finance Bundle.";
    const avatarUrl2 = env.CHANNEL_AVATAR_URL || `${siteBase}/images/tg-avatar-finance.jpg`;
    return { trackMode, title: title2, description: description2, shortDescription: shortDescription2, botDescription: botDescription2, avatarUrl: avatarUrl2 };
  }
  const title = env.CHANNEL_TITLE || "AI Tech Radar | Frontier AI \xB7 X Leaders \xB7 Tools";
  const description = env.CHANNEL_DESCRIPTION || "Bloomberg\xB7FT\xB7NYT\xB7The Information | Frontier AI, Chips, Silicon Valley X & 24h Tools \u2014 15-Lang Bot Translation \xB7 Zero-KYC USDT (Base/TRC20) \u{1F449} @AINewsRadarxyBot";
  const shortDescription = env.BOT_SHORT_DESCRIPTION || "Frontier AI, Chips, Silicon Valley X & 24h Tools \xB7 Bloomberg/FT \xB7 15-Lang Bot Translation \xB7 Zero-KYC USDT";
  const botDescription = env.BOT_DESCRIPTION || "\u{1F916} Skip $1,500+/yr paywalls on Bloomberg, FT, NYT & The Information.\n\n\u2022 Frontier AI Intelligence: Deduplicated priority AI news, Silicon Valley X leaders & 24h surging tools.\n\u2022 Daily Check-in Credits (+10 pts): Unlock curated AI articles (1-2 pts) daily in 15 languages.\n\u2022 Sister Channel: Global Macro & Finance at @GlobalMacroRadar (@MacroFinanceRadarBot).\n\u2022 Zero-KYC Crypto Payment: Auto-activates via USDT / USDC (Base <$0.01 fee or TRC20) \xB7 30% OFF Dual Bundle.";
  const avatarUrl = env.CHANNEL_AVATAR_URL || `${siteBase}/images/tg-avatar-ai.jpg`;
  return { trackMode, title, description, shortDescription, botDescription, avatarUrl };
}
__name(getChannelProfile, "getChannelProfile");
function normalizeProductLine(productLine = "ai") {
  const clean = String(productLine || "ai").toLowerCase().trim();
  if (clean === "finance" || clean === "fin") return "finance";
  if (clean === "bundle" || clean === "dual" || clean === "all") return "bundle";
  return "ai";
}
__name(normalizeProductLine, "normalizeProductLine");
function getPricingPlans(env, foundingSold = 0, productLine = "ai") {
  const track = normalizeProductLine(productLine);
  const foundingLimit = parseInt(env.FOUNDING_LIMIT || "100", 10) || 100;
  const isFoundingOpen = foundingSold < foundingLimit;
  const foundingLeft = Math.max(0, foundingLimit - foundingSold);
  const aiMonth = parseFloat(env.PRICE_MONTH_USDT || "6.9");
  const aiQuarterStd = parseFloat(env.PRICE_QUARTER_USDT || "16.9");
  const aiYearStd = parseFloat(env.PRICE_YEAR_USDT || "49.9");
  const aiQuarterFnd = parseFloat(env.FOUNDING_QUARTER_USDT || "12.9");
  const aiYearFnd = parseFloat(env.FOUNDING_YEAR_USDT || "39.9");
  const finMonth = parseFloat(env.FIN_PRICE_MONTH_USDT || env.PRICE_MONTH_USDT || "6.9");
  const finQuarterStd = parseFloat(env.FIN_PRICE_QUARTER_USDT || env.PRICE_QUARTER_USDT || "16.9");
  const finYearStd = parseFloat(env.FIN_PRICE_YEAR_USDT || env.PRICE_YEAR_USDT || "49.9");
  const finQuarterFnd = parseFloat(env.FIN_FOUNDING_QUARTER_USDT || env.FOUNDING_QUARTER_USDT || "12.9");
  const finYearFnd = parseFloat(env.FIN_FOUNDING_YEAR_USDT || env.FOUNDING_YEAR_USDT || "39.9");
  const rawDiscount = parseFloat(env.BUNDLE_DISCOUNT || "0.7");
  const bundleDiscount = Number.isFinite(rawDiscount) && rawDiscount > 0 && rawDiscount <= 1 ? rawDiscount : 0.7;
  const calc = /* @__PURE__ */ __name((aiAmt, finAmt) => {
    if (track === "finance") return finAmt;
    if (track === "bundle") return Math.round((aiAmt + finAmt) * bundleDiscount * 100) / 100;
    return aiAmt;
  }, "calc");
  const monthPrice = calc(aiMonth, finMonth);
  const monthStd = calc(aiMonth, finMonth);
  const quarterStandard = calc(aiQuarterStd, finQuarterStd);
  const yearStandard = calc(aiYearStd, finYearStd);
  const quarterFounding = calc(aiQuarterFnd, finQuarterFnd);
  const yearFounding = calc(aiYearFnd, finYearFnd);
  const quarterPrice = isFoundingOpen ? quarterFounding : quarterStandard;
  const yearPrice = isFoundingOpen ? yearFounding : yearStandard;
  const origSumMonth = +(aiMonth + finMonth).toFixed(2);
  const origSumQuarter = +(isFoundingOpen ? aiQuarterFnd + finQuarterFnd : aiQuarterStd + finQuarterStd).toFixed(2);
  const origSumYear = +(isFoundingOpen ? aiYearFnd + finYearFnd : aiYearStd + finYearStd).toFixed(2);
  return {
    productLine: track,
    bundleDiscount,
    isFoundingOpen,
    foundingLimit,
    foundingLeft,
    plans: {
      month: {
        code: "month",
        productLine: track,
        days: 30,
        price: monthPrice,
        standardPrice: monthStd,
        bundleOrigSum: origSumMonth,
        monthlyAvg: +(monthPrice / 1).toFixed(2)
      },
      quarter: {
        code: "quarter",
        productLine: track,
        days: 90,
        price: quarterPrice,
        standardPrice: quarterStandard,
        bundleOrigSum: origSumQuarter,
        monthlyAvg: +(quarterPrice / 3).toFixed(2),
        popular: true
      },
      year: {
        code: "year",
        productLine: track,
        days: 365,
        price: yearPrice,
        standardPrice: yearStandard,
        bundleOrigSum: origSumYear,
        monthlyAvg: +(yearPrice / 12).toFixed(2),
        bestValue: true
      }
    }
  };
}
__name(getPricingPlans, "getPricingPlans");
function getAdminIds(env) {
  return String(env.ADMIN_USER_IDS || "").split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => Number.isFinite(n) && n > 0);
}
__name(getAdminIds, "getAdminIds");
function isAdmin(env, userId) {
  return getAdminIds(env).includes(Number(userId));
}
__name(isAdmin, "isAdmin");
function getUtcDateStr(date = /* @__PURE__ */ new Date()) {
  return date.toISOString().slice(0, 10);
}
__name(getUtcDateStr, "getUtcDateStr");
function getMiniAppConfig(env = {}) {
  const track = getWorkerTrackMode(env);
  const defaultMiniAppBase = track === "finance" ? "https://macro-finance-radar-bot.ainewsradar.workers.dev" : "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev";
  const miniAppBase = String(env?.MINI_APP_BASE_URL || defaultMiniAppBase).replace(/\/+$/, "");
  const botUsername = String(
    env?.BOT_USERNAME || (track === "finance" ? "MacroFinanceRadarBot" : "AINewsRadarxyBot")
  ).replace(/^@/, "");
  const shortName = String(env?.TG_WEBAPP_SHORT_NAME || "").trim().replace(/[^A-Za-z0-9_]/g, "");
  const mainAppMode = String(env?.TG_MAIN_APP || "").trim().toLowerCase() === "true";
  return {
    miniAppBase,
    readerUrl: `${miniAppBase}/reader`,
    track,
    botUsername,
    shortName,
    mainAppMode
  };
}
__name(getMiniAppConfig, "getMiniAppConfig");
function buildMiniAppChannelDeepLink(env = {}, payload = "") {
  const cfg = getMiniAppConfig(env);
  const cleanPayload = String(payload || "").trim();
  if (!cleanPayload) return `https://t.me/${cfg.botUsername}`;
  if (cfg.shortName) {
    return `https://t.me/${cfg.botUsername}/${cfg.shortName}?startapp=${encodeURIComponent(cleanPayload)}`;
  }
  if (cfg.mainAppMode) {
    return `https://t.me/${cfg.botUsername}?startapp=${encodeURIComponent(cleanPayload)}`;
  }
  return `https://t.me/${cfg.botUsername}?start=${encodeURIComponent(cleanPayload)}`;
}
__name(buildMiniAppChannelDeepLink, "buildMiniAppChannelDeepLink");

// src/i18n.js
var SUPPORTED_LANGS = [
  { code: "en", label: "\u{1F1FA}\u{1F1F8} English", nativeName: "English", tgCmdLang: "" },
  { code: "zh-hans", label: "\u{1F1E8}\u{1F1F3} \u7B80\u4F53\u4E2D\u6587", nativeName: "\u7B80\u4F53\u4E2D\u6587", tgCmdLang: "zh" },
  { code: "zh-hant", label: "\u{1F1ED}\u{1F1F0} \u7E41\u9AD4\u4E2D\u6587", nativeName: "\u7E41\u9AD4\u4E2D\u6587", tgCmdLang: "" },
  { code: "ru", label: "\u{1F1F7}\u{1F1FA} \u0420\u0443\u0441\u0441\u043A\u0438\u0439", nativeName: "\u0420\u0443\u0441\u0441\u043A\u0438\u0439", tgCmdLang: "ru" },
  { code: "es", label: "\u{1F1EA}\u{1F1F8} Espa\xF1ol", nativeName: "Espa\xF1ol", tgCmdLang: "es" },
  { code: "pt", label: "\u{1F1E7}\u{1F1F7} Portugu\xEAs", nativeName: "Portugu\xEAs", tgCmdLang: "pt" },
  { code: "ja", label: "\u{1F1EF}\u{1F1F5} \u65E5\u672C\u8A9E", nativeName: "\u65E5\u672C\u8A9E", tgCmdLang: "ja" },
  { code: "ko", label: "\u{1F1F0}\u{1F1F7} \uD55C\uAD6D\uC5B4", nativeName: "\uD55C\uAD6D\uC5B4", tgCmdLang: "ko" },
  { code: "fr", label: "\u{1F1EB}\u{1F1F7} Fran\xE7ais", nativeName: "Fran\xE7ais", tgCmdLang: "fr" },
  { code: "de", label: "\u{1F1E9}\u{1F1EA} Deutsch", nativeName: "Deutsch", tgCmdLang: "de" },
  { code: "ar", label: "\u{1F1F8}\u{1F1E6} \u0627\u0644\u0639\u0631\u0628\u064A\u0629", nativeName: "\u0627\u0644\u0639\u0631\u0628\u064A\u0629", tgCmdLang: "ar" },
  { code: "fa", label: "\u{1F1EE}\u{1F1F7} \u0641\u0627\u0631\u0633\u06CC", nativeName: "\u0641\u0627\u0631\u0633\u06CC", tgCmdLang: "fa" },
  { code: "tr", label: "\u{1F1F9}\u{1F1F7} T\xFCrk\xE7e", nativeName: "T\xFCrk\xE7e", tgCmdLang: "tr" },
  { code: "id", label: "\u{1F1EE}\u{1F1E9} Bahasa Indonesia", nativeName: "Bahasa Indonesia", tgCmdLang: "id" },
  { code: "vi", label: "\u{1F1FB}\u{1F1F3} Ti\u1EBFng Vi\u1EC7t", nativeName: "Ti\u1EBFng Vi\u1EC7t", tgCmdLang: "vi" }
];
var LANG_SET = new Set(SUPPORTED_LANGS.map((l) => l.code));
function detectLanguage(tgLangCode = "") {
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
__name(detectLanguage, "detectLanguage");
function isCjkLang(lang) {
  return lang === "zh-hans" || lang === "zh-hant" || lang === "ja" || lang === "ko";
}
__name(isCjkLang, "isCjkLang");
function extractTeaserPrefix2(title = "", lang = "en") {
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
__name(extractTeaserPrefix2, "extractTeaserPrefix");
function maskTitleForTeaser(title = "", lang = "en") {
  const prefix = extractTeaserPrefix2(title, lang);
  return prefix ? `${prefix} \u2591\u2591\u2591\u2591` : "\u2591\u2591\u2591\u2591";
}
__name(maskTitleForTeaser, "maskTitleForTeaser");
var SOURCE_LOCALIZATION = {
  "zh-hans": {
    Bloomberg: "\u5F6D\u535A\u793E",
    "Wall Street Journal": "\u534E\u5C14\u8857\u65E5\u62A5",
    WSJ: "\u534E\u5C14\u8857\u65E5\u62A5",
    "Financial Times": "\u91D1\u878D\u65F6\u62A5",
    FT: "\u91D1\u878D\u65F6\u62A5",
    "New York Times": "\u7EBD\u7EA6\u65F6\u62A5",
    "The New York Times": "\u7EBD\u7EA6\u65F6\u62A5",
    "Washington Post": "\u534E\u76DB\u987F\u90AE\u62A5",
    "The Washington Post": "\u534E\u76DB\u987F\u90AE\u62A5",
    "The Economist": "\u7ECF\u6D4E\u5B66\u4EBA",
    "Barron's": "\u5DF4\u4F26\u5468\u520A",
    "Nikkei Asia": "\u65E5\u7ECF\u4E9A\u6D32",
    MarketWatch: "\u5E02\u573A\u89C2\u5BDF",
    "The Block": "The Block",
    "MIT Technology Review": "MIT \u79D1\u6280\u8BC4\u8BBA",
    "Wired AI": "\u8FDE\u7EBF Wired",
    WIRED: "\u8FDE\u7EBF Wired",
    "Business Insider": "\u5546\u4E1A\u5185\u5E55",
    Fortune: "\u8D22\u5BCC",
    Forbes: "\u798F\u5E03\u65AF",
    Reuters: "\u8DEF\u900F\u793E"
  },
  "zh-hant": {
    Bloomberg: "\u5F6D\u535A\u793E",
    "Wall Street Journal": "\u83EF\u723E\u8857\u65E5\u5831",
    WSJ: "\u83EF\u723E\u8857\u65E5\u5831",
    "Financial Times": "\u91D1\u878D\u6642\u5831",
    FT: "\u91D1\u878D\u6642\u5831",
    "New York Times": "\u7D10\u7D04\u6642\u5831",
    "The New York Times": "\u7D10\u7D04\u6642\u5831",
    "Washington Post": "\u83EF\u76DB\u9813\u90F5\u5831",
    "The Washington Post": "\u83EF\u76DB\u9813\u90F5\u5831",
    "The Economist": "\u7D93\u6FDF\u5B78\u4EBA",
    "Barron's": "\u5DF4\u502B\u9031\u520A",
    "Nikkei Asia": "\u65E5\u7D93\u4E9E\u6D32",
    MarketWatch: "\u5E02\u5834\u89C0\u5BDF",
    "The Block": "The Block",
    "MIT Technology Review": "MIT \u79D1\u6280\u8A55\u8AD6",
    "Wired AI": "\u9023\u7DDA Wired",
    WIRED: "\u9023\u7DDA Wired",
    "Business Insider": "\u5546\u696D\u5167\u5E55",
    Fortune: "\u8CA1\u5BCC",
    Forbes: "\u5BCC\u6BD4\u58EB",
    Reuters: "\u8DEF\u900F\u793E"
  },
  ja: {
    Bloomberg: "\u30D6\u30EB\u30FC\u30E0\u30D0\u30FC\u30B0",
    "Wall Street Journal": "WSJ",
    "Financial Times": "\u30D5\u30A3\u30CA\u30F3\u30B7\u30E3\u30EB\u30FB\u30BF\u30A4\u30E0\u30BA",
    "New York Times": "NY\u30BF\u30A4\u30E0\u30BA",
    "The Economist": "\u30A8\u30B3\u30CE\u30DF\u30B9\u30C8",
    "Barron's": "\u30D0\u30ED\u30F3\u30BA",
    "Nikkei Asia": "\u65E5\u7D4C\u30A2\u30B8\u30A2",
    Reuters: "\u30ED\u30A4\u30BF\u30FC"
  },
  ko: {
    Bloomberg: "\uBE14\uB8F8\uBC84\uADF8",
    "Wall Street Journal": "\uC6D4\uC2A4\uD2B8\uB9AC\uD2B8\uC800\uB110",
    "Financial Times": "\uD30C\uC774\uB0B8\uC15C\uD0C0\uC784\uC2A4",
    "The Economist": "\uC774\uCF54\uB178\uBBF8\uC2A4\uD2B8",
    "Nikkei Asia": "\uB2DB\uCF00\uC774 \uC544\uC2DC\uC544",
    Reuters: "\uB85C\uC774\uD130"
  }
};
function localizeSource(source = "", lang = "en") {
  let s = String(source || "").trim();
  if (s) {
    s = s.replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X");
  }
  const map = SOURCE_LOCALIZATION[lang];
  if (map && map[s]) return map[s];
  return s || "AI Radar";
}
__name(localizeSource, "localizeSource");
var EN = {
  appName: "AI News Radar",
  // Persistent bottom keyboard buttons (zero-command UX)
  kbCheckin: "\u{1F4C5} Check-in (+10 pts)",
  kbToday: "\u{1F916} Today's AI",
  kbFinance: "\u{1F4B9} Finance Desk",
  kbAiLib: "\u{1F4DA} AI Library",
  kbFinLib: "\u{1F3DB}\uFE0F Finance Library",
  kbPremium: "\u{1F48E} Paywall Deep",
  kbCelebs: "\u{1F5E3}\uFE0F AI Leaders",
  kbTools: "\u{1F525} 24h Surging Tools",
  kbFreebies: "\u{1F193} Free Alts & Apps",
  kbVip: "\u{1F451} VIP & Settings",
  kbLang: "\u{1F310} Language",
  // Inline buttons
  btnCheckin: "\u{1F4C5} Daily Check-in (+10 Credits)",
  btnToday: "\u{1F916} AI Briefing (1-2 pts)",
  btnFinanceToday: "\u{1F4B9} Finance Desk (2 pts)",
  btnFinanceCheckin: "\u{1F4C5} Check-in Finance (+10 pts)",
  btnFinanceVipDetail: "\u{1F451} Finance VIP",
  btnBundleSave: "\u{1F525} Dual Bundle (30% OFF)",
  btnPlanTrackAi: "\u{1F916} AI VIP",
  btnPlanTrackFin: "\u{1F4B9} Finance VIP",
  btnPlanTrackBundle: "\u{1F525} Dual Bundle (30% OFF)",
  trackAiName: "AI Intel VIP",
  trackFinName: "Macro Finance VIP",
  trackBundleName: "AI + Finance Dual Bundle (30% OFF)",
  trackSelectAiTab: "\u{1F916} AI Briefing (1-2 pts)",
  trackSelectFinTab: "\u{1F4B9} Finance Desk (2 pts)",
  btnAiLibrary: "\u{1F4DA} AI Library",
  btnFinLibrary: "\u{1F3DB}\uFE0F Finance Library",
  btnSearchAiLib: "\u{1F50D} Search AI",
  btnSearchFinLib: "\u{1F50D} Search Fin",
  btnExtrasShort: "\u{1F5E3}\uFE0F Leaders & Tools",
  btnLangShort: "\u{1F310} Lang",
  btnVipShort: "\u{1F451} VIP",
  btnFinVipShort: "\u{1F451} Fin VIP",
  btnBundleShort: "\u{1F525} -30% Dual",
  btnVip: "\u{1F451} Unlock VIP (USDT)",
  btnLang: "\u{1F310} Switch Language",
  btnChannelTranslate: "\u{1F310} EN \u2794 \u{1F916} Translate \xB7 \u{1F1EA}\u{1F1F8}\u{1F1F7}\u{1F1FA}\u{1F1EF}\u{1F1F5}\u{1F1F0}\u{1F1F7}\u{1F1E6}\u{1F1EA}\u{1F1EB}\u{1F1F7} (+9)",
  btnGuide: "\u2753 Quick Guide",
  btnSearch: "\u{1F50D} Search Archive",
  btnPaidCheck: "\u2705 I've Paid \u2014 Verify Now",
  btnSubmitTx: "\u{1F4CE} Submit TxHash",
  btnCancelOrder: "\u274C Cancel Order",
  btnJoinVipGroup: "\u{1F680} Join Private VIP Channel",
  btnToggleRealtimeOn: "\u{1F514} Real-time Alerts: ON",
  btnToggleRealtimeOff: "\u{1F515} Real-time Alerts: OFF",
  btnReadSource: "\u{1F517} Original Source",
  btnPrev: "\u2B05\uFE0F Prev Page",
  btnNext: "Next Page \u27A1\uFE0F",
  btnBackToday: "\u{1F4CB} Back to Today's List",
  // Welcome & pinned channel panel
  welcomeDm: "\u{1F44B} Welcome to <b>AI Tech Radar</b> (@AINewsRadarDaily)!\n\n<i>Dedicated Frontier AI Intelligence \u2014 Bloomberg, FT, NYT &amp; The Information + Silicon Valley X Leaders + 24h Surging Tools, deduplicated in 15 languages.</i>\n\n\u2022 <b>Daily Check-in Credits (+10 pts/day)</b>: Unlock curated AI reports (\u{1F48E} Paywall AI <b>2 pts</b> \xB7 \u26A1 AI Headlines <b>1 pt</b> \xB7 same-day re-reads <b>0 pts</b>).\n\u2022 <b>Flexible VIP Pass</b>: Subscribe to <b>AI VIP</b>, add sister channel <b>@GlobalMacroRadar</b> (<b>Macro Finance VIP</b>), or get the <b>Dual Bundle at 30% OFF</b>!\n\n\u{1F447} No commands to memorize \u2014 just tap the buttons below anytime!",
  welcomeFinDm: "\u{1F44B} Welcome to <b>Macro &amp; Finance Radar</b> (@GlobalMacroRadar)!\n\n<i>Skip $1,500+/yr paywalls on Bloomberg, WSJ, FT &amp; Reuters \u2014 Central Banks, Rates, Markets &amp; Global Macro Catalysts, quality-scored and deduplicated.</i>\n\n\u2022 <b>Daily Check-in Credits (+10 pts/day)</b>: Unlock paid Finance &amp; Macro briefings (\u{1F3E6} <b>2 pts/article</b> \xB7 same-day re-reads <b>0 pts</b>).\n\u2022 <b>Flexible VIP Pass</b>: Subscribe to <b>Macro Finance VIP</b> or bundle with <b>AI Tech (@AINewsRadarDaily)</b> at <b>30% OFF</b>!\n\n\u{1F447} No commands to memorize \u2014 just tap the buttons below anytime!",
  pinnedGroupPanel: "\u{1F4CC} <b>AI &amp; Macro Finance Radar \u2014 Channel Quick Navigation</b>\n<i>1 Channel Replaces $1,500+/yr of Bloomberg/WSJ/FT/Reuters \xB7 Frontier AI + Global Economy \xB7 Zero Spam</i>\n\n\u{1F4C5} <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to unlock AI (\u{1F48E} 2 pts / \u26A1 1 pt) or Paid Macro Finance (\u{1F48E} 2 pts)\n\u{1F446} <b>Direct Read</b>: Tap any headline or \u{1F310} button to read full paywalled reports &amp; 15-lang translation in DM\n\u{1FA99} <b>Zero-KYC USDT (Base / TRC20)</b>: AI &amp; Finance VIP sold separately or bundled at <b>30% OFF</b> (auto-activates in ~10s)",
  groupNewMemberWelcome: "\u{1F44B} Welcome {name}! Tap any AI or Finance headline in this channel to read in your language, or use the buttons below (no commands needed):",
  // Guide
  guideText: "\u{1F4D6} <b>How to Use AI &amp; Finance Radar (Zero Commands Needed)</b>\n\n1\uFE0F\u20E3 <b>Daily Check-in (+10 Credits)</b> (\u{1F4C5} button): Claim <b>10 free credits</b> every UTC day \u2014 unlock \u{1F48E} Paywall AI / Paid Finance (<b>2 pts</b>) or \u26A1 AI Headlines (<b>1 pt</b>); re-reading same day costs 0.\n2\uFE0F\u20E3 <b>Tap Any Headline</b> in the channel or Bot list to open full text + 5W1H takeaways + signals.\n3\uFE0F\u20E3 <b>Switch Language</b> (\u{1F310} button): Supports 15 global languages with instant 1-click translation.\n4\uFE0F\u20E3 <b>VIP Membership</b> (\u{1F451} button): Unlimited credit-free access to AI VIP, Macro Finance VIP, or <b>30% OFF Dual Bundle</b> with instant USDT auto-activation.",
  // Language picker
  chooseLangTitle: "\u{1F310} <b>Choose your preferred language \xB7 \u042F\u0437\u044B\u043A \xB7 Idioma \xB7 \u306B\u307B\u3093\u3054 \xB7 \u0627\u0644\u0644\u063A\u0629</b>\n<i>Tap any flag below \u2014 \u{1F916} Bot sends a 1:1 translation of that post &amp; all future briefings:</i>",
  langUpdated: "\u2705 Language switched to <b>{langName}</b>! All menus and articles will now appear in your chosen language.",
  channelTranslateReady: "\u{1F310} <b>1:1 Translated Channel Post ({langName})</b>\n<i>Exact translation of the English channel post \u2014 tap any headline below to unlock details, or \u{1F310} below to switch among 15 languages.</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>Auto-Translated Channel Mirror ({langName})</b>\n<i>Future channel updates arrive here automatically. Tap any headline to unlock, or tap \u{1F515} below to pause.</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>Auto-Translate Mirror is ON \u2014 future channel posts will arrive automatically in {langName}.</i>",
  btnMirrorOn: "\u{1F514} Auto-Translate: ON",
  btnMirrorOff: "\u{1F515} Auto-Translate: OFF",
  mirrorToggleNoticeOn: "\u{1F514} Auto-Translate enabled! Future channel posts will DM you in your selected language.",
  mirrorToggleNoticeOff: "\u{1F515} Auto-Translate paused. Tap \u{1F310} on any channel post anytime to resume.",
  // Check-in & Credits (Points)
  checkinSuccess: "\u2705 <b>Daily Check-in Complete!</b> (Streak: <b>{streak}</b> day(s))\n\u{1FA99} <b>+{dailyPoints} Credits Claimed</b> (Balance: <b>{pointsLeft}/{dailyPoints}</b>)\n\u2022 <b>Credit Rules:</b> ALL News &amp; Finance articles unlock with credits (\u{1F48E}/\u{1F3E6} <b>2 pts</b> \xB7 \u26A1 <b>1 pt</b> \xB7 0 pts re-read); Tweets &amp; Tools are <b>1 free sample + VIP only</b>\n\u2022 <b>Est. Remaining:</b> Up to <b>{finLeft}/{finMax}</b> Paid/Finance or <b>{pointsLeft}</b> Headlines",
  checkinAlready: "\u{1F4C5} You already checked in today! (Streak: <b>{streak}</b> day(s))\n\u{1FA99} <b>Credits Balance:</b> <b>{pointsLeft}/{dailyPoints}</b> (\u{1F48E}/\u{1F3E6} 2 pts \xB7 \u26A1 1 pt)\n\u2022 <b>Est. Remaining:</b> Up to <b>{finLeft}/{finMax}</b> Paid/Finance or <b>{pointsLeft}</b> Headlines (<b>{readCount}</b> unlocked today)",
  checkinPickPrompt: "\u{1F9ED} <b>Choose which feed to unlock with your credits:</b>\n<i>(Tap either track below \u2014 channel pushes &amp; archive libraries both support credit unlock!)</i>",
  needCheckinFirst: "\u{1F512} <b>Check-in Credits Required</b>\n\nUnlocking this article costs <b>{cost} credit(s)</b>, and your balance is currently <b>0</b>.\nTap <b>\u{1F4C5} Daily Check-in</b> below to claim <b>+{dailyPoints} free credits</b>, then confirm credit unlock!",
  needCheckinPointsGate: "\u{1F512} <b>Daily Check-in Required \xB7 Balance: 0 Credits</b>\n\nCheck in free today to claim <b>+{dailyPoints} Credits</b> and unlock News &amp; Finance full articles:\n\u2022 \u{1F48E} Paywall Deep AI / Paid Finance: <b>2 credits / article</b>\n\u2022 \u26A1 AI Headlines: <b>1 credit / article</b>\n\u2022 \u{1F5E3}\uFE0F X Leaders &amp; Tools: <b>1 free sample + VIP Only (credits cannot unlock)</b>\n\n\u{1F447} Tap below to claim credits, or unlock VIP for credit-free unlimited reading!",
  quotaReached: "\u{1F512} <b>Insufficient Credits</b> (Need <b>{cost} pt(s)</b> \xB7 Balance: <b>{pointsLeft}/{dailyPoints}</b> \xB7 Read today: {used})\n\n{vipBanner}\n\n\u26A1 Skip $1,500+/yr paywalls \u2014 upgrade via <b>USDT / USDC (Base or TRC20)</b> in ~10s, no KYC required!",
  creditConfirmCard: "\u{1FA99} <b>Confirm Credit Unlock</b>\n<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>\n{badge} <b>{sourceName}</b>{scoreTag}\n\u{1F4F0} <b>{title}</b>\n\n\u2022 <b>Unlock Cost:</b> <code>-{cost} pt(s)</code> <i>(VIP members read free)</i>\n\u2022 <b>Balance:</b> <b>{pointsLeft}/{dailyPoints}</b> \u2192 After unlock: <b>{afterPoints}/{dailyPoints}</b>\n\u2022 <b>Same-Day Re-Read:</b> <i>Free once unlocked today</i>",
  btnConfirmCreditUnlock: "\u{1FA99} Spend {cost} pt(s) to Unlock Full Text",
  creditUnlockReceipt: "\u2705 <b>Spent -{cost} credit(s) \xB7 Remaining: {pointsLeft}/{dailyPoints}</b>\n\u{1F4D6} <i>{title}</i> \u2014 unlocked (free same-day re-reads)",
  creditArticleFooter: "\u{1FA99} <i>Unlocked with -{cost} credit(s) \xB7 Balance: {pointsLeft}/{dailyPoints} (free same-day re-reads)</i>",
  creditRereadFooter: "\u2705 <i>Unlocked today (0 credit charge \xB7 Balance: {pointsLeft}/{dailyPoints})</i>",
  vipOnlyFeature: "\u{1F451} <b>Paid VIP Required (Credits Cannot Unlock)</b>\n\nSilicon Valley AI Leader threads (X) &amp; Surging AI Tools show <b>only 1 free sample</b>. Unlocking the full list &amp; details requires paid VIP membership and <b>cannot be unlocked with check-in credits</b>.\n\n{vipBanner}",
  // Tier names
  tierPremium: "Paywall Deep",
  tierStandard: "AI Headlines",
  tierFinance: "Paid Finance Desk",
  // Digest & List formatting (pure standard ASCII bold — never fancy math Unicode that renders as □□ tofu boxes!)
  digestHeader: "\u{1F4E1} <b>AI &amp; FINANCE RADAR</b>  \xB7  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>\u{1F535} <b>AI TECH TRACK</b>  \xB7  Frontier Models \xB7 Compute \xB7 X Leaders</blockquote>",
  finDigestHeader: "\u{1F4C8} <b>[MACRO FINANCE DESK]</b>  \xB7  <code>{slotLabel}</code>",
  finBreakingHeader: "\u{1F6A8}\u{1F4C8} <b>[MACRO FINANCE \xB7 BREAKING FLASH]</b>  \xB7  <code>Just In</code>",
  finTodayHeader: "\u{1F3E6} <b>[MACRO FINANCE TODAY]</b>  \xB7  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>\u{1F7E1} <b>MACRO &amp; FINANCE TRACK</b>  \xB7  19 Paid Global Outlets\n\u{1F4B9} Central Banks \xB7 Rates \xB7 Global Equities \xB7 Trade &amp; Commodities \xB7 Quality Scored</blockquote>",
  sectionPremiumFree: "\u{1F48E} <b>PAYWALL DEEP</b>  <i>Check-in 2 pts/art \xB7 {n}/day</i>",
  sectionStandardFree: "\u26A1 <b>AI HEADLINES</b>  <i>Check-in 1 pt/art \xB7 {n}/day</i>",
  sectionFinanceFree: "\u{1F48E} <b>PAID FINANCE DESK</b>  <i>Check-in 2 pts/art \xB7 {n}/day</i>",
  sectionFinanceAll: "\u{1F4F0} <b>Market Headlines ({total})</b>  <i>All titles clear \xB7 Unlock via Credits or VIP</i>",
  sectionFinanceTop5: "\u{1F4F0} <b>Top {visible} Market Headlines</b>  <i>(of {total} \xB7 Unlock via Credits or VIP)</i>",
  sectionFinanceMasked: "\u{1F513} <b>+{hidden} More Market Reports</b>  <i>Full titles \xB7 Unlock via Credits or VIP</i>",
  sectionMaskedVip: "\u{1F513} <b>MORE BRIEFINGS</b>  <i>Full titles \xB7 Unlock via Credits or VIP</i>",
  flashCelebSection: "\u{1F5E3}\uFE0F <b>AI Leader Insight</b>  <i>Latest 1 Sample (All = VIP Only)</i>",
  flashToolSection: "\u{1F6E0}\uFE0F <b>New AI Tool</b>  <i>Latest 1 Sample (All = VIP Only)</i>",
  flashMoreLockedTag: "<i>(+{n} more \u{1F512} VIP Only)</i>",
  vipBannerHeader: "\u{1F451} <b>Unlock Full VIP \xB7 Skip $1,500+/yr Paywalls</b>",
  vipBannerPaywallLine: "<b>Paywall Deep</b>  <b>+{count}</b> more locked ({hours}h)\n{breakdown}",
  vipBannerExtrasLine: "<b>Included in AI VIP</b>\nDeduplicated Priority Alerts (Custom DND) \xB7 AI Leaders on X \xB7 24h Surging Tools &amp; Free Alts \xB7 15-Lang Full Text \xB7 Archive Search",
  finVipBannerHeader: "\u{1F4B9} <b>Unlock Macro Finance VIP \xB7 Full Bloomberg/WSJ/FT Desk</b>",
  finVipBannerPaywallLine: "<b>Paid Finance Desk</b>  <b>+{count}</b> more reports ({hours}h)\n{breakdown}",
  finVipBannerExtrasLine: "<b>Included in Finance VIP</b>\n19 Paid Global Outlets (Bloomberg/WSJ/FT/Reuters/Economist/Barron's/Nikkei) \xB7 High-Score Dedup \xB7 Full Archive Library \xB7 Bundle 30% OFF",
  vipBannerSimple: "\u2022 Replace Bloomberg / WSJ / FT paywalls + deduplicated AI alerts + AI Leaders, 24h Tools & Archive Search",
  vipRealtimeBadge: "\u{1F6A8} <b>[VIP Priority AI Alert]</b>",
  publicFlashHeader: "\u{1F916}\u26A1 <b>[AI TECH \xB7 LIVE FLASH]</b>  \xB7  <code>Just In</code>",
  publicFlashMoreHeader: "\u{1F513} <b>More Just-In Reports</b>  <i>(Full titles \xB7 Unlock via Credits or VIP)</i>",
  realtimeVipOnlyNotice: "\u{1F512} <b>Live Real-Time Report \u2014 VIP Exclusive</b>\n\nFull details, 5W1H takeaways &amp; images of live channel flash alerts are unlocked exclusively for <b>VIP members</b>.\n\n{vipBanner}\n\n\u{1F4A1} <i>Tip: Free members can tap \u{1F4C5} Daily Check-in to claim +10 free credits and unlock today's curated briefings!</i>",
  vipLockedArticleNotice: "\u{1F512} <b>VIP Exclusive Report</b>\n\nFull text for this extended VIP report is reserved for <b>VIP members</b>.\nFree members can check in daily for <b>+10 credits</b> to unlock today's curated AI &amp; Finance briefings in Bot DM.\n\n{vipBanner}",
  finRealtimeVipOnlyNotice: "\u{1F512} <b>Market Briefing Detail \u2014 Finance VIP Only</b>\n\nFull Bloomberg / WSJ / FT / Reuters / Economist / Barron's text, verified hard data &amp; multi-image/video coverage from scheduled channel pushes are unlocked exclusively for <b>Finance VIP</b> or <b>AI + Finance Dual Bundle (30% OFF)</b> members.\n\n{vipBanner}\n\n\u{1F4A1} <i>Tip: Tap \u{1F4C5} Daily Check-in to claim +10 free credits (2 pts/report) and unlock curated Finance briefings in Bot DM!</i>",
  finVipLockedArticleNotice: "\u{1F512} <b>Finance VIP Exclusive Report</b>\n\nFull text for this extended financial report requires <b>Macro Finance VIP</b> or <b>Dual Bundle</b>.\nChecked-in free members can spend daily <b>check-in credits</b> (2 pts/report) on today's curated Finance briefings in Bot DM.\n\n{vipBanner}",
  // Article detail
  keyTakeaways: "\u{1F4A1} <b>Key Takeaways</b>",
  translatingHint: "\u{1F310} Translating into your language, one moment...",
  articleNotFound: "\u26A0\uFE0F Article not found or expired. Tap \u{1F4F0} Today's AI for the latest news.",
  vipActiveBadge: "\u{1F451} VIP Active (expires: {date} UTC)",
  vipMenuTitleFin: "\u{1F4B9} <b>Macro Finance VIP \xB7 19 Global Paid Economic &amp; Financial Outlets</b>\n\n<i>Built for macro readers &amp; global markets \u2014 zero off-topic noise, pure quality-scored journalism:</i>\n\u2022 <b>19 Paid Global Outlets</b>: Bloomberg, WSJ, FT, Reuters, The Economist, Barron's, Nikkei Asia, MarketWatch &amp; more full text + media\n\u2022 <b>Quality-Scored Push + Full Archive</b>: Only top-scoring #1 reports per topic are pushed; browse all same-topic versions anytime in <b>\u{1F3DB}\uFE0F Finance Library</b>\n\u2022 <b>Market-Timed Delivery</b>: Asia Open \xB7 London Open \xB7 US 08:30 ET Macro \xB7 FOMC \xB7 Wall St Close \u2014 clean, zero-spam rhythm\n\u2022 <b>Dual Bundle Perks</b>: Combine AI + Finance for <b>30% OFF</b> (save on both subscriptions)\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>Anonymous Auto-Activation via USDT / USDC</b> (No KYC \xB7 Base fee &lt;$0.01):",
  vipMenuTitleBundle: "\u{1F525} <b>AI + Finance Dual VIP \xB7 30% OFF Bundle (All-Access Pass)</b>\n\n<i>Unlock BOTH Frontier AI Intel &amp; Global Macro Finance together at 30% OFF regular single-track rates!</i>\n\u2022 <b>Full AI Pass</b>: All 39 AI outlets + Silicon Valley X Leaders + 24h Surging Tools + dedicated <b>\u{1F4DA} AI Library</b>\n\u2022 <b>Full Finance Pass</b>: All 19 paid finance outlets (Bloomberg/WSJ/FT/Reuters/Economist/Barron's/Nikkei) + dedicated <b>\u{1F3DB}\uFE0F Finance Library</b>\n\u2022 <b>30% Bundle Discount</b>: Both tracks combined at 0.7\xD7 sum (e.g. $9.66/mo instead of $13.80/mo)\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>Anonymous Auto-Activation via USDT / USDC</b> (No KYC \xB7 Base fee &lt;$0.01):",
  freeStatusBadge: "\u{1F193} Free \xB7 \u{1FA99} Credits: <b>{pointsLeft}/{dailyPoints}</b> (\u{1F48E} 2 pts \xB7 \u26A1 1 pt)",
  // VIP & Payments
  vipMenuTitle: "\u{1F451} <b>AI News Radar VIP \xB7 Replace $1,500+/yr of Paywalls</b>\n\n<i>Why pay $35\u2013$75/mo per outlet and drown in off-topic finance noise?</i>\n\u2022 <b>39 Top AI Sources Unlocked</b>: Full Bloomberg, WSJ, FT, NYT, Wired &amp; lab blogs \u2014 read directly in Telegram, zero paywall walls\n\u2022 <b>100% AI Signal \xB7 Zero Duplicate Spam</b>: Authority-first deduplication + custom local DND quiet hours &amp; morning catch-up\n\u2022 <b>Silicon Valley X &amp; 24h Tool Radar</b>: Original AI leader posts, 24h surging tools, legal free alternatives &amp; full <code>/search</code>\n\u2022 <b>15 Languages Native Reading</b>: 5W1H executive takeaways + clean full-text translation in seconds\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>Anonymous Auto-Activation via USDT / USDC</b> (No KYC \xB7 Base fee &lt;$0.01 \xB7 activates in ~10s):",
  foundingOpenText: "\u{1F525} <b>Founding Member Early-Bird:</b> <b>{left}/{limit}</b> discounted slots left!",
  foundingClosedText: "\u{1F48E} <b>Standard VIP Plans</b>",
  planMonthBtn: "\u{1F4C5} 30 Days \u2014 {price} USDT",
  planQuarterBtn: "\u{1F525} 90 Days \u2014 {price} USDT (${avg}/mo \xB7 Popular)",
  planYearBtn: "\u{1F451} 365 Days \u2014 {price} USDT (${avg}/mo \xB7 Best Value)",
  chooseNetworkTitle: "\u{1F4B3} <b>Select Payment Network</b> ({planLabel} \xB7 <b>{price} USDT</b>)\n\n\u2022 <b>Base (USDC / USDT)</b>: Gas fee &lt; $0.01, ~5s confirmation (<b>Recommended for fast low-fee payment</b>)\n\u2022 <b>TRON (TRC20 USDT)</b>: Widely supported on all exchanges (~$1-$2 network fee)",
  orderCreated: "\u{1F9FE} <b>VIP Payment Invoice</b> (Order <code>{orderId}</code>)\n\n\u2022 Plan: <b>{planLabel}</b> ({days} days)\n\u2022 Network: <b>{networkLabel}</b>\n\u2022 Wallet Address (tap to copy):\n<code>{address}</code>\n\n\u26A0\uFE0F <b>IMPORTANT \u2014 Send EXACT Amount:</b>\n\u{1F449} <code>{payAmount}</code> <b>{symbol}</b>\n<i>(The exact 4-decimal suffix uniquely identifies your order automatically.)</i>\n\n\u23F3 Valid for <b>30 minutes</b>. After transferring, wait ~1 min for auto-activation or tap <b>Verify Now</b>.",
  orderPaidSuccess: "\u{1F389} <b>Payment Confirmed! Welcome to {trackLabel}!</b>\n\n\u2022 TxHash: <code>{txHash}</code>\n\u2022 Valid Until: <b>{vipUntil} UTC</b>\n\n\u2705 Your full paywall-free access is now active! Tap a button below to start reading:",
  orderStillPending: "\u23F3 Payment not detected on-chain yet for <code>{payAmount} {symbol}</code>.\nIf you just sent it, wait 15\u201330 seconds and tap Verify again. Sent a slightly different amount? Tap <b>Submit TxHash</b>.",
  askTxHashPrompt: "\u{1F4CE} Reply with your transaction hash (<b>TxHash</b>) in this chat (e.g. <code>0x...</code> for Base or 64-char hex for TRON) and I will verify it on-chain immediately.",
  txVerifyFailed: "\u274C Could not match that TxHash to an unused transfer to our wallet. Please check the hash & network or contact support.",
  orderCancelled: "\u{1F5D1}\uFE0F Pending order cancelled. You can create a new order anytime from \u{1F451} VIP.",
  walletNotConfigured: "\u26A0\uFE0F Payment wallet for this network is not configured yet. Please try another network or contact admin.",
  // Search & Extras
  searchPrompt: "\u{1F50D} Send <code>/search keyword</code> (e.g. <code>/search OpenAI</code> or <code>/search DeepSeek</code>) to search the full AI archive.",
  searchNoResults: "\u{1F50D} No results found for <b>{query}</b>.",
  searchResultsHeader: "\u{1F50D} <b>Archive Search: {query}</b> (tap any title to read):",
  btnToolsTab: "\u{1F525} 24h Surging",
  btnFreebiesTab: "\u{1F193} Free Alts",
  btnConsumerTab: "\u2728 Instant AI",
  btnPlaybooksTab: "\u{1F4B0} Playbooks",
  btnCelebsTab: "\u{1F5E3}\uFE0F AI Leaders",
  btnPromptsTab: "\u{1F9E0} Prompts",
  toolsRankHeader: "\u{1F525} <b>24H GLOBAL SURGING AI TOOLS</b>  \xB7  <code>TOP 10</code>\n<i>Daily radar: GitHub Daily \xB7 Hugging Face \xB7 Product Hunt \xB7 Show HN</i>",
  toolsFreeSampleTitle: "\u{1F381} <b>TOP 10 Free Daily Preview</b>  <i>(Only #10 revealed free \u2014 tap to inspect!)</i>",
  toolsUnlockLink: "\u{1F512} Unlock Tool",
  freebiesHeader: "\u{1F193} <b>100% LEGAL FREE ALTERNATIVES &amp; PERKS</b>\n<i>Replace expensive subscriptions ($10\u2013$50/mo) legally \u2014 zero piracy risk</i>",
  freebiesSampleTitle: "\u{1F381} <b>Free Sample Preview</b>  <i>(Tap to try this legal free alternative!)</i>",
  freebiesUnlockLink: "\u{1F512} Unlock Free Alt",
  consumerHeader: "\u2728 <b>ZERO-CODE INSTANT AI APPS</b>\n<i>Open in browser &amp; use in 30s \u2014 zero coding or installation</i>",
  consumerSampleTitle: "\u{1F381} <b>Free Sample Preview</b>  <i>(Tap to open this instant browser AI app!)</i>",
  consumerUnlockLink: "\u{1F512} Unlock App",
  playbooksHeader: "\u{1F4B0} <b>AI PLAYBOOKS &amp; SIDE-HUSTLE TEMPLATES</b>\n<i>Copy-paste prompts for traffic, e-commerce, finance &amp; career</i>",
  playbooksSampleTitle: "\u{1F381} <b>Free Sample Playbook</b>  <i>(Tap to copy this full prompt template!)</i>",
  playbooksUnlockLink: "\u{1F512} Unlock Full Prompt",
  celebsHeader: "\u{1F5E3}\uFE0F <b>SILICON VALLEY AI LEADERS</b>  \xB7  <code>Live Feed</code>",
  promptsHeader: "\u{1F9E0} <b>CURATED AI PROMPTS &amp; WORKFLOWS</b>",
  realtimeToggled: "\u2705 Real-time VIP push alerts are now: <b>{state}</b>.",
  // Expiry & Cron
  vipExpiringSoon: "\u23F0 <b>VIP Reminder:</b> Your AI News Radar VIP expires in <b>{daysLeft} day(s)</b> ({vipUntil} UTC).\nTap \u{1F451} VIP below to renew seamlessly without losing real-time alerts!",
  vipExpiredNotice: "\u2139\uFE0F Your AI News Radar VIP membership has expired.\nYou can still use \u{1F4C5} Daily Check-in (+10 free credits/day), or tap \u{1F451} VIP anytime to reactivate immediately!"
};
var ZH_HANS = {
  appName: "AI & \u5168\u7403\u8D22\u7ECF\u96F7\u8FBE",
  kbCheckin: "\u{1F4C5} \u7B7E\u5230\u9886\u79EF\u5206",
  kbToday: "\u{1F916} \u4ECA\u65E5 AI",
  kbFinance: "\u{1F4B9} \u7ECF\u6D4E\u8D22\u7ECF",
  kbAiLib: "\u{1F4DA} AI \u8D44\u8BAF\u5E93",
  kbFinLib: "\u{1F3DB}\uFE0F \u8D22\u7ECF\u8D44\u8BAF\u5E93",
  kbPremium: "\u{1F48E} \u4ED8\u8D39\u5899\u6DF1\u5EA6",
  kbCelebs: "\u{1F5E3}\uFE0F \u7845\u8C37\u5927V\u539F\u58F0",
  kbTools: "\u{1F525} 24h \u98D9\u5347\u5DE5\u5177",
  kbFreebies: "\u{1F193} \u514D\u8D39\u5E73\u66FF & \u795E\u5668",
  kbVip: "\u{1F451} VIP / \u8BBE\u7F6E",
  kbLang: "\u{1F310} \u5207\u6362\u8BED\u8A00",
  btnCheckin: "\u{1F4C5} \u6BCF\u65E5\u7B7E\u5230\u9886 +10 \u79EF\u5206",
  btnToday: "\u{1F916} AI \u8D44\u8BAF (1-2\u5206/\u7BC7)",
  btnFinanceToday: "\u{1F4B9} \u7ECF\u6D4E\u8D22\u7ECF (2\u5206/\u7BC7)",
  btnFinanceCheckin: "\u{1F4C5} \u7B7E\u5230\u9886\u79EF\u5206 \xB7 \u8D22\u7ECF",
  btnFinanceVipDetail: "\u{1F451} \u5F00\u901A\u8D22\u7ECF VIP",
  btnBundleSave: "\u{1F525} \u53CC\u6599 7\u6298\u5408\u8D2D",
  btnPlanTrackAi: "\u{1F916} AI \u4E13\u4EAB",
  btnPlanTrackFin: "\u{1F4B9} \u8D22\u7ECF\u4E13\u4EAB",
  btnPlanTrackBundle: "\u{1F525} \u53CC\u6599 7\u6298",
  trackAiName: "AI \u60C5\u62A5 VIP",
  trackFinName: "\u7ECF\u6D4E\u8D22\u7ECF VIP",
  trackBundleName: "AI + \u8D22\u7ECF\u53CC\u6599 VIP (7\u6298)",
  trackSelectAiTab: "\u{1F916} AI \u8D44\u8BAF (1-2\u5206/\u7BC7)",
  trackSelectFinTab: "\u{1F4B9} \u7ECF\u6D4E\u8D22\u7ECF (2\u5206/\u7BC7)",
  btnAiLibrary: "\u{1F4DA} AI \u8D44\u8BAF\u5E93",
  btnFinLibrary: "\u{1F3DB}\uFE0F \u8D22\u7ECF\u8D44\u8BAF\u5E93",
  btnSearchAiLib: "\u{1F50D} \u641C AI \u5E93",
  btnSearchFinLib: "\u{1F50D} \u641C\u8D22\u7ECF\u5E93",
  btnExtrasShort: "\u{1F5E3}\uFE0F \u5927V & \u5DE5\u5177",
  btnLangShort: "\u{1F310} \u8BED\u8A00",
  btnVipShort: "\u{1F451} VIP",
  btnFinVipShort: "\u{1F451} \u8D22\u7ECFVIP",
  btnBundleShort: "\u{1F525} 7\u6298\u53CC\u6599",
  btnVip: "\u{1F451} \u5F00\u901A VIP (USDT \u79D2\u751F\u6548)",
  btnLang: "\u{1F310} \u5207\u6362\u8BED\u8A00 / Language",
  btnChannelTranslate: "\u{1F310} \u4E00\u952E\u7FFB\u8BD1 / Translate",
  btnGuide: "\u2753 \u4F7F\u7528\u6307\u5357",
  btnSearch: "\u{1F50D} \u641C\u7D22\u5168\u5E93\u5F52\u6863",
  btnPaidCheck: "\u2705 \u6211\u5DF2\u8F6C\u8D26\uFF0C\u7ACB\u5373\u6838\u9A8C",
  btnSubmitTx: "\u{1F4CE} \u63D0\u4EA4\u4EA4\u6613\u54C8\u5E0C (TxHash)",
  btnCancelOrder: "\u274C \u53D6\u6D88\u8BA2\u5355",
  btnJoinVipGroup: "\u{1F680} \u52A0\u5165 VIP \u4E13\u5C5E\u60C5\u62A5\u9891\u9053",
  btnToggleRealtimeOn: "\u{1F514} \u5B9E\u65F6\u7A81\u53D1\u63A8\u9001\uFF1A\u5DF2\u5F00\u542F",
  btnToggleRealtimeOff: "\u{1F515} \u5B9E\u65F6\u7A81\u53D1\u63A8\u9001\uFF1A\u5DF2\u5173\u95ED",
  btnReadSource: "\u{1F517} \u67E5\u770B\u4FE1\u6E90\u539F\u6587",
  btnPrev: "\u2B05\uFE0F \u4E0A\u4E00\u9875",
  btnNext: "\u4E0B\u4E00\u9875 \u27A1\uFE0F",
  btnBackToday: "\u{1F4CB} \u8FD4\u56DE\u4ECA\u65E5\u6E05\u5355",
  welcomeDm: "\u{1F44B} \u6B22\u8FCE\u6765\u5230 <b>AI Tech Radar \u524D\u6CBF AI \u96F7\u8FBE</b>\uFF08@AINewsRadarDaily\uFF09\uFF01\n\n<i>\u4E13\u6CE8\u524D\u6CBF AI \u79D1\u6280\u4E0E\u7B97\u529B\u60C5\u62A5\uFF08\u5F6D\u535A / FT / The Information + \u7845\u8C37\u5927V + 24h \u98D9\u5347\u5DE5\u5177\uFF09\uFF0C\u540C\u9898\u53BB\u91CD\u4E0D\u5237\u5C4F\u300115 \u8BED\u6BCD\u8BED\u76F4\u8BFB\u3002</i>\n\n\u2022 <b>\u6BCF\u65E5\u7B7E\u5230\u9886\u79EF\u5206\uFF08+10 \u79EF\u5206/\u5929\uFF09</b>\uFF1A\u672A\u7B7E\u5230\u4F59\u989D\u4E3A 0\uFF1B\u7B7E\u5230\u540E\u53EF\u89E3\u9501 AI \u7CBE\u9009\u6B63\u6587\uFF08\u{1F48E} \u4ED8\u8D39\u6DF1\u5EA6 AI <b>2 \u79EF\u5206/\u7BC7</b> \xB7 \u26A1 AI \u5FEB\u8BAF <b>1 \u79EF\u5206/\u7BC7</b> \xB7 \u5F53\u65E5\u91CD\u770B 0 \u79EF\u5206\uFF09\u3002\n\u2022 <b>\u59CA\u59B9\u8D22\u7ECF\u9891\u9053 &amp; \u53CC\u6599 7 \u6298</b>\uFF1A\u5168\u7403\u5B8F\u89C2\u8D22\u7ECF\u5DF2\u72EC\u7ACB\u5206\u9A7B <b>@GlobalMacroRadar</b>\uFF08@MacroFinanceRadarBot\uFF09\uFF1B\u53EF\u5355\u4E70 <b>AI VIP</b>\uFF0C\u6216 <b>AI + \u8D22\u7ECF\u53CC\u6599 7 \u6298\u5408\u8D2D</b>\u4E00\u6B21\u6253\u901A\uFF01\n\n\u{1F447} <b>\u65E0\u9700\u8BB0\u5FC6\u4EFB\u4F55\u53E3\u4EE4</b>\uFF0C\u70B9\u51FB\u4E0B\u65B9\u83DC\u5355\u5373\u53EF\u5F00\u59CB\uFF01",
  welcomeFinDm: "\u{1F44B} \u6B22\u8FCE\u6765\u5230 <b>Macro &amp; Finance Radar \u5168\u7403\u8D22\u7ECF\u96F7\u8FBE</b>\uFF08@GlobalMacroRadar\uFF09\uFF01\n\n<i>\u4E00\u7AD9\u76F4\u8BFB\u5F6D\u535A / WSJ / FT / \u8DEF\u900F\u5B8F\u89C2\u7ECF\u6D4E\u4E0E\u91D1\u878D\u5E02\u573A\u5185\u53C2\uFF0C\u9AD8\u5206\u4E3B\u62A5\u9053\u7CBE\u9009\u4E0D\u5237\u5C4F\uFF0C\u6309\u5168\u7403\u5F00\u76D8\u8282\u70B9\u5B9A\u65F6\u9001\u8FBE\uFF0B\u9AD8\u5206\u7A81\u53D1\u3002</i>\n\n\u2022 <b>\u6BCF\u65E5\u7B7E\u5230\u9886\u79EF\u5206\uFF08+10 \u79EF\u5206/\u5929\uFF09</b>\uFF1A\u672A\u7B7E\u5230\u4F59\u989D\u4E3A 0\uFF1B\u7B7E\u5230\u540E\u53EF\u89E3\u9501\u5168\u90E8\u4ED8\u8D39\u8D22\u7ECF\u62A5\u9053\uFF08\u{1F3E6} <b>2 \u79EF\u5206/\u7BC7</b> \xB7 \u5F53\u65E5\u91CD\u770B 0 \u79EF\u5206\uFF09\u3002\n\u2022 <b>\u72EC\u7ACB\u8BA2\u9605 &amp; \u53CC\u6599 7 \u6298</b>\uFF1A\u53EF\u5355\u72EC\u5F00\u901A <b>\u8D22\u7ECF VIP</b>\uFF0C\u6216\u4E0E\u59CA\u59B9\u9891\u9053 <b>@AINewsRadarDaily\uFF08AI \u60C5\u62A5\uFF09</b>\u53CC\u6599\u6574\u5408 <b>7 \u6298</b>\u4E00\u6B21\u6253\u901A\uFF01\n\n\u{1F447} <b>\u65E0\u9700\u8BB0\u5FC6\u4EFB\u4F55\u53E3\u4EE4</b>\uFF0C\u70B9\u51FB\u4E0B\u65B9\u83DC\u5355\u5373\u53EF\u5F00\u59CB\uFF01",
  pinnedGroupPanel: "\u{1F4CC} <b>AI &amp; \u5168\u7403\u7ECF\u6D4E\u8D22\u7ECF\u96F7\u8FBE\uFF5C\u9891\u9053\u5FEB\u6377\u5BFC\u822A</b>\n<i>1 \u4E2A\u9891\u9053\u66FF\u4EE3 $1,500+/\u5E74 \u5F6D\u535A/WSJ/FT/\u8DEF\u900F \xB7 \u524D\u6CBF AI \uFF0B \u5168\u7403\u5B8F\u89C2\u8D22\u7ECF \xB7 \u591A\u4FE1\u6E90\u4E0D\u624E\u5806</i>\n\n\u{1F4C5} <b>\u6BCF\u65E5\u7B7E\u5230\u9886 +10 \u79EF\u5206</b>\uFF1A\u7B7E\u5B8C\u5373\u5F97\u5F53\u65E5\u514D\u8D39\u79EF\u5206\uFF0C\u81EA\u7531\u89E3\u9501 <b>AI \u7CBE\u9009\uFF081\u20132 \u5206/\u7BC7\uFF09</b> \u6216 <b>\u4ED8\u8D39\u7ECF\u6D4E\u8D22\u7ECF\uFF082 \u5206/\u7BC7\uFF09</b>\n\u{1F446} <b>\u6807\u9898\u5168\u663E\u76F4\u70B9</b>\uFF1A\u70B9\u51FB\u9891\u9053\u5185\u4EFB\u610F\u6807\u9898\u6216 \u{1F310} \u6309\u94AE\uFF0C\u5373\u523B\u5728\u79C1\u804A\u9605\u8BFB\u5B8C\u6574\u6B63\u6587\u4E0E 15 \u8BED\u7FFB\u8BD1\n\u{1FA99} <b>\u514D KYC USDT \u76F4\u5F00\uFF08\u53CC\u6599 7 \u6298\uFF09</b>\uFF1A\u652F\u6301 Base/TRC20 \u94FE\u4E0A\u79D2\u6838\u9500\uFF0CVIP \u514D\u79EF\u5206\u5168\u91CF\u7545\u8BFB",
  groupNewMemberWelcome: "\u{1F44B} \u6B22\u8FCE\u5173\u6CE8 AI &amp; \u5168\u7403\u8D22\u7ECF\u96F7\u8FBE\uFF01\u6BCF\u65E5\u7B7E\u5230\u5373\u53EF\u9886\u53D6 10 \u79EF\u5206\u89E3\u9501\u7CBE\u9009\u5916\u5A92\u62A5\u9053\uFF0C\u70B9\u51FB\u4E0B\u65B9\u6309\u94AE\u7ACB\u5373\u4F53\u9A8C\uFF1A",
  guideText: "\u{1F4D6} <b>AI &amp; \u5168\u7403\u8D22\u7ECF\u96F7\u8FBE\u6781\u901F\u6307\u5357\uFF08\u79EF\u5206\u5236 \xB7 \u96F6\u53E3\u4EE4\uFF09</b>\n\n1\uFE0F\u20E3 <b>\u6BCF\u65E5\u7B7E\u5230\u9886 +10 \u79EF\u5206</b>\uFF08\u70B9\u5E95\u90E8 \u{1F4C5}\uFF09\uFF1A\u672A\u7B7E\u5230\u4E3A 0 \u79EF\u5206\uFF1B\u7B7E\u5230\u5373\u9886 <b>10 \u79EF\u5206</b>\uFF0C\u81EA\u7531\u89E3\u9501 \u{1F48E} \u4ED8\u8D39\u6DF1\u5EA6 / \u8D22\u7ECF\uFF08<b>2 \u79EF\u5206/\u7BC7</b>\uFF09\u6216 \u26A1 AI \u5FEB\u8BAF\uFF08<b>1 \u79EF\u5206/\u7BC7</b>\uFF09\uFF0C\u5F53\u65E5\u91CD\u770B\u514D\u6263\u3002\n2\uFE0F\u20E3 <b>\u76F4\u63A5\u70B9\u6807\u9898 / \u4E00\u952E\u7FFB\u8BD1</b>\uFF1A\u70B9\u51FB\u9891\u9053\u5185\u4EFB\u610F\u6807\u9898\u6216 \u{1F310} \u6309\u94AE\uFF0C\u7ACB\u5373\u5C55\u5F00\u6838\u5FC3\u8981\u70B9\u4E0E 15 \u8BED\u6BCD\u8BED\u6B63\u6587\u3002\n3\uFE0F\u20E3 <b>\u5B9E\u65F6\u5FEB\u62A5 \uFF0B \u5B9A\u65F6\u8D22\u7ECF</b>\uFF1AAI \u5B9E\u65F6\u5FEB\u62A5\u542B\u6743\u5A01\u5934\u6761\uFF0B\u5927V\u6D1E\u5BDF\uFF0B\u6700\u65B0\u5DE5\u5177\u4E14\u7EDD\u4E0D\u91CD\u590D\uFF1B\u8D22\u7ECF\u6309\u5168\u7403\u5F00\u76D8\u8282\u70B9\u5B9A\u65F6\u9001\u8FBE\uFF0CVIP \u6807\u9898\u5168\u663E\u3002\n4\uFE0F\u20E3 <b>\u72EC\u7ACB / \u53CC\u6599 7 \u6298 VIP</b>\uFF08\u70B9 \u{1F451}\uFF09\uFF1A\u514D\u79EF\u5206\u7545\u8BFB\u5168\u90E8\u4ED8\u8D39\u5916\u5A92\u3001\u5927V\u539F\u58F0\u4E0E\u5DE5\u5177\u5E93\uFF0C\u53CC\u6599\u5408\u8D2D\u76F4\u4EAB <b>7 \u6298</b>\u3002",
  chooseLangTitle: "\u{1F310} <b>\u8BF7\u9009\u62E9\u4F60\u7684\u5BF9\u8BDD\u4E0E\u9605\u8BFB\u8BED\u8A00</b>\n<i>\u5207\u6362\u540E\uFF0C\u83DC\u5355\u3001\u6BCF\u65E5\u63A8\u9001\u4E0E\u6587\u7AE0\u56FE\u6587\u90FD\u5C06\u81EA\u52A8\u4F7F\u7528\u4F60\u9009\u62E9\u7684\u8BED\u8A00\u3002</i>",
  langUpdated: "\u2705 \u5DF2\u5C06\u8BED\u8A00\u5207\u6362\u4E3A <b>{langName}</b>\uFF01\u540E\u7EED\u83DC\u5355\u4E0E\u8D44\u8BAF\u56FE\u6587\u90FD\u5C06\u6309\u6B64\u8BED\u8A00\u5448\u73B0\u3002",
  channelTranslateReady: "\u{1F310} <b>\u5DF2\u81EA\u52A8\u4E3A\u60A8\u7FFB\u8BD1\u4E3A {langName}\uFF08\u9891\u9053\u539F\u5E16 1:1 \u8BD1\u672C\uFF09</b>\n<i>\u70B9\u51FB\u4E0B\u65B9\u4EFB\u610F\u6807\u9898\u5373\u53EF\u7528\u79EF\u5206\u6216 VIP \u89E3\u9501\u5168\u6587\uFF0C\u6216\u70B9 \u{1F310} \u5207\u6362 15 \u79CD\u8BED\u8A00\u3002</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>\u9891\u9053\u5B9E\u65F6\u8F6C\u8BD1\u540C\u6B65\uFF08{langName}\uFF09</b>\n<i>\u672C\u9891\u9053\u6700\u65B0\u63A8\u9001\u5DF2\u81EA\u52A8\u540C\u6B65\u7FFB\u8BD1\u9001\u8FBE\uFF1B\u70B9\u51FB\u6807\u9898\u89E3\u9501\u8BE6\u60C5\uFF0C\u6216\u70B9\u4E0B\u65B9\u6309\u94AE\u968F\u65F6\u6682\u505C\u3002</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>\u5DF2\u4E3A\u60A8\u5F00\u542F\u300C\u9891\u9053\u81EA\u52A8\u8F6C\u8BD1\u300D\uFF1A\u540E\u7EED\u672C\u9891\u9053\u5B9E\u65F6\u5FEB\u8BAF\u4E0E\u65E9\u665A\u62A5\u90FD\u4F1A\u81EA\u52A8\u7FFB\u8BD1\u4E3A{langName}\u79C1\u4FE1\u53D1\u9001\uFF0C\u65E0\u9700\u6BCF\u6B21\u624B\u52A8\u70B9\u51FB\u3002</i>",
  btnMirrorOn: "\u{1F514} \u81EA\u52A8\u8F6C\u8BD1\uFF1A\u5DF2\u5F00\u542F",
  btnMirrorOff: "\u{1F515} \u81EA\u52A8\u8F6C\u8BD1\uFF1A\u5DF2\u5173\u95ED",
  mirrorToggleNoticeOn: "\u{1F514} \u5DF2\u5F00\u542F\u9891\u9053\u81EA\u52A8\u8F6C\u8BD1\uFF01\u540E\u7EED\u672C\u9891\u9053\u6BCF\u6761\u65B0\u63A8\u9001\u90FD\u4F1A\u81EA\u52A8\u7FFB\u8BD1\u79C1\u4FE1\u9001\u8FBE\u3002",
  mirrorToggleNoticeOff: "\u{1F515} \u5DF2\u6682\u505C\u9891\u9053\u81EA\u52A8\u8F6C\u8BD1\u3002\u70B9\u9891\u9053 \u{1F310} \u6216\u518D\u6B21\u70B9\u6B64\u6309\u94AE\u5373\u53EF\u968F\u65F6\u6062\u590D\u3002",
  checkinSuccess: "\u2705 <b>\u6BCF\u65E5\u7B7E\u5230\u6210\u529F\uFF01</b>\uFF08\u5DF2\u8FDE\u7EED\u7B7E\u5230 <b>{streak}</b> \u5929\uFF09\n\u{1FA99} <b>\u5DF2\u53D1\u653E +{dailyPoints} \u79EF\u5206</b>\uFF08\u5F53\u524D\u4F59\u989D\uFF1A<b>{pointsLeft}/{dailyPoints}</b> \u79EF\u5206\uFF09\n\u2022 <b>\u79EF\u5206\u89C4\u5219\uFF1A</b>\u5168\u90E8 AI / \u8D22\u7ECF\u8D44\u8BAF\u8BE6\u60C5\u5747\u53EF\u6D88\u8D39\u79EF\u5206\u89E3\u9501\uFF08\u{1F48E}/\u{1F3E6} <b>2 \u79EF\u5206/\u7BC7</b> \xB7 \u26A1 <b>1 \u79EF\u5206/\u7BC7</b> \xB7 \u5F53\u65E5\u590D\u770B\u514D\u6263\uFF09\n\u2022 <b>\u4ECA\u65E5\u53EF\u5151\uFF1A</b>\u6700\u591A <b>{finLeft}/{finMax}</b> \u7BC7\u4ED8\u8D39/\u8D22\u7ECF\uFF0C\u6216 <b>{pointsLeft}</b> \u7BC7\u5FEB\u8BAF\uFF08\u63A8\u6587\u4E0E\u5DE5\u5177\u4EC5 1 \u4E2A\u6837\u677F\uFF0C\u89E3\u9501\u5168\u90E8\u9700 VIP\uFF09",
  checkinAlready: "\u{1F4C5} \u4F60\u4ECA\u5929\u5DF2\u7ECF\u7B7E\u5230\u8FC7\u5566\uFF01\uFF08\u5DF2\u8FDE\u7EED\u7B7E\u5230 <b>{streak}</b> \u5929\uFF09\n\u{1FA99} <b>\u5F53\u524D\u79EF\u5206\u4F59\u989D\uFF1A</b><b>{pointsLeft}/{dailyPoints}</b> \u79EF\u5206\uFF08\u{1F48E}/\u{1F3E6} 2 \u79EF\u5206/\u7BC7 \xB7 \u26A1 1 \u79EF\u5206/\u7BC7\uFF09\n\u2022 <b>\u5269\u4F59\u53EF\u5151\uFF1A</b>\u6700\u591A\u7EA6 <b>{finLeft}/{finMax}</b> \u7BC7\u4ED8\u8D39/\u8D22\u7ECF\u6216 <b>{pointsLeft}</b> \u7BC7\u5FEB\u8BAF\uFF08\u4ECA\u65E5\u5DF2\u89E3\u9501 <b>{readCount}</b> \u7BC7\uFF09",
  checkinPickPrompt: "\u{1F9ED} <b>\u8BF7\u81EA\u9009\u8FDB\u5165\u54EA\u6761\u8D5B\u9053\u6D4F\u89C8\u5E76\u7528\u79EF\u5206\u89E3\u9501\uFF1A</b>\n<i>\uFF08\u9891\u9053\u63A8\u9001\u3001\u6BCF\u65E5\u7CBE\u9009\u4E0E\u72EC\u7ACB\u8D44\u8BAF\u5E93\u4E2D\u7684\u6240\u6709\u8D44\u8BAF\u6587\u7AE0\u5747\u652F\u6301\u6D88\u8017\u79EF\u5206\u89E3\u9501\uFF01\uFF09</i>",
  needCheckinFirst: "\u{1F512} <b>\u9700\u8981\u7B7E\u5230\u79EF\u5206\u65B9\u53EF\u89E3\u9501\u5168\u6587</b>\n\n\u89E3\u9501\u672C\u7BC7\u8D44\u8BAF\u8BE6\u60C5\u9700\u6D88\u8017 <b>{cost} \u79EF\u5206</b>\uFF0C\u60A8\u4ECA\u65E5\u5C1A\u672A\u7B7E\u5230\uFF08\u5F53\u524D\u4F59\u989D <b>0 \u79EF\u5206</b>\uFF09\u3002\n\u70B9\u51FB\u4E0B\u65B9\u300C\u{1F4C5} \u6BCF\u65E5\u7B7E\u5230\u300D\u9886\u53D6 <b>+{dailyPoints} \u79EF\u5206</b> \u540E\uFF0C\u5373\u53EF\u786E\u8BA4\u6263\u5206\u89E3\u9501\uFF01",
  needCheckinPointsGate: "\u{1F512} <b>\u4ECA\u65E5\u5C1A\u672A\u7B7E\u5230 \xB7 \u5F53\u524D\u79EF\u5206\u4F59\u989D\uFF1A0 \u79EF\u5206</b>\n\n\u6BCF\u65E5\u514D\u8D39\u7B7E\u5230\u9886\u53D6 <b>+{dailyPoints} \u79EF\u5206</b> \u540E\uFF0C\u5373\u53EF\u6D88\u8D39\u79EF\u5206\u89E3\u9501\u5168\u90E8 AI \u4E0E\u7ECF\u6D4E\u8D22\u7ECF\u62A5\u9053\u8BE6\u60C5\uFF1A\n\u2022 \u{1F48E} \u4ED8\u8D39\u6DF1\u5EA6 AI / \u{1F3E6} \u7ECF\u6D4E\u8D22\u7ECF\uFF1A<b>2 \u79EF\u5206 / \u7BC7</b>\n\u2022 \u26A1 AI \u70ED\u70B9\u5FEB\u8BAF\uFF1A<b>1 \u79EF\u5206 / \u7BC7</b>\n\u2022 \u{1F5E3}\uFE0F \u7845\u8C37\u5927 V \u63A8\u6587 &amp; \u{1F6E0}\uFE0F 24h \u5DE5\u5177\uFF1A<b>\u4EC5\u5F00\u653E 1 \u4E2A\u514D\u8D39\u6837\u677F\uFF0C\u89E3\u9501\u5168\u90E8\u9700\u5F00\u901A VIP\uFF08\u4E0D\u53EF\u6D88\u8017\u79EF\u5206\uFF09</b>\n\n\u{1F447} \u7ACB\u5373\u4E00\u952E\u7B7E\u5230\u9886\u79EF\u5206\uFF0C\u6216\u5F00\u901A VIP \u514D\u79EF\u5206\u5168\u91CF\u7545\u8BFB\uFF01",
  quotaReached: "\u{1F512} <b>\u5F53\u524D\u79EF\u5206\u4E0D\u8DB3</b>\uFF08\u89E3\u9501\u672C\u7BC7\u9700 <b>{cost} \u79EF\u5206</b> \xB7 \u4ECA\u65E5\u5269\u4F59 <b>{pointsLeft}/{dailyPoints}</b> \u79EF\u5206 \xB7 \u5DF2\u89E3\u9501 {used} \u7BC7\uFF09\n\n{vipBanner}\n\n\u26A1 \u544A\u522B\u6BCF\u5E74 $1,500+ \u5916\u5A92\u9AD8\u4EF7\u8BA2\u9605 \u2014\u2014 \u652F\u6301 <b>USDT / USDC (Base / TRC20)</b> \u514D\u5B9E\u540D\u81EA\u52A8\u6838\u9500\uFF0C\u7EA6 10 \u79D2\u5F00\u901A\uFF01",
  creditConfirmCard: "\u{1FA99} <b>\u786E\u8BA4\u6D88\u8017\u79EF\u5206\u89E3\u9501\u8D44\u8BAF\u8BE6\u60C5</b>\n<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>\n{badge} <b>{sourceName}</b>{scoreTag}\n\u{1F4F0} <b>{title}</b>\n\n\u2022 <b>\u672C\u6B21\u6D88\u8017\uFF1A</b><code>-{cost} \u79EF\u5206</code> <i>\uFF08VIP \u4F1A\u5458\u514D\u6263\u65E0\u9650\u8BFB\uFF09</i>\n\u2022 <b>\u79EF\u5206\u4F59\u989D\uFF1A</b><b>{pointsLeft}/{dailyPoints}</b> \u2192 \u89E3\u9501\u540E\u5269\u4F59 <b>{afterPoints}/{dailyPoints}</b> \u79EF\u5206\n\u2022 <b>\u5F53\u65E5\u590D\u770B\uFF1A</b><i>\u4ECA\u65E5\u89E3\u9501\u540E\u53EF\u65E0\u9650\u6B21\u514D\u8D39\u91CD\u770B</i>",
  btnConfirmCreditUnlock: "\u{1FA99} \u786E\u8BA4\u6D88\u8017 {cost} \u79EF\u5206\u89E3\u9501\u6B63\u6587",
  creditUnlockReceipt: "\u2705 <b>\u5DF2\u6263\u9664 -{cost} \u79EF\u5206 \xB7 \u4ECA\u65E5\u5269\u4F59 {pointsLeft}/{dailyPoints} \u79EF\u5206</b>\n\u{1F4D6} <i>{title}</i> \u5DF2\u6210\u529F\u89E3\u9501\uFF08\u5F53\u65E5\u590D\u770B\u514D\u6263\u5206\uFF09",
  creditArticleFooter: "\u{1FA99} <i>\u672C\u6B21\u6D88\u8017 {cost} \u79EF\u5206 \xB7 \u4ECA\u65E5\u5269\u4F59 {pointsLeft}/{dailyPoints} \u79EF\u5206\uFF08\u5F53\u65E5\u91CD\u770B\u514D\u6263\uFF09</i>",
  creditRereadFooter: "\u2705 <i>\u4ECA\u65E5\u5DF2\u89E3\u9501\u590D\u770B\uFF08\u514D\u6263\u5206 \xB7 \u5F53\u524D\u4F59\u989D {pointsLeft}/{dailyPoints} \u79EF\u5206\uFF09</i>",
  vipOnlyFeature: "\u{1F451} <b>VIP \u4ED8\u8D39\u4E13\u5C5E\uFF08\u65E0\u6CD5\u6D88\u8017\u79EF\u5206\u89E3\u9501\uFF09</b>\n\n\u7845\u8C37\u5927 V \u63A8\u6587\u539F\u58F0\u4E0E 24h \u98D9\u5347\u5DE5\u5177\u699C<b>\u4EC5\u5F00\u653E 1 \u4E2A\u514D\u8D39\u6837\u677F\u4F53\u9A8C</b>\uFF0C\u89E3\u9501\u5168\u90E8\u5185\u5BB9\u4E0E\u8BE6\u60C5\u5FC5\u987B\u52A0\u5165\u4ED8\u8D39 VIP\uFF08<b>\u4E0D\u652F\u6301\u4F7F\u7528\u6BCF\u65E5\u79EF\u5206\u5151\u6362</b>\uFF09\u3002\n\n{vipBanner}",
  tierPremium: "\u4ED8\u8D39\u5899\u6DF1\u5EA6",
  tierStandard: "AI \u5FEB\u8BAF",
  tierFinance: "\u4ED8\u8D39\u8D22\u7ECF\u7CBE\u9009",
  digestHeader: "\u{1F4E1} <b>AI &amp; \u8D22\u7ECF\u96F7\u8FBE</b>  \xB7  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>\u{1F535} <b>AI \u524D\u6CBF\u8D5B\u9053</b>  \xB7  \u5927\u6A21\u578B \xB7 \u82AF\u7247\u7B97\u529B \xB7 \u7845\u8C37\u5927V \xB7 24h \u5DE5\u5177</blockquote>",
  finDigestHeader: "\u{1F4C8} <b>\u3010\u5168\u7403\u7ECF\u6D4E\u8D22\u7ECF \xB7 \u5B9A\u65F6\u5185\u53C2\u3011</b>  \xB7  <code>{slotLabel}</code>",
  finBreakingHeader: "\u{1F6A8}\u{1F4C8} <b>\u3010\u5168\u7403\u8D22\u7ECF \xB7 \u9AD8\u5206\u7A81\u53D1\u5FEB\u62A5\u3011</b>  \xB7  <code>\u521A\u521A\u53D1\u751F</code>",
  finTodayHeader: "\u{1F3E6} <b>\u3010\u7ECF\u6D4E\u8D22\u7ECF\u7CBE\u9009 \xB7 \u4ECA\u65E5\u5FC5\u8BFB\u3011</b>  \xB7  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>\u{1F7E1} <b>\u5168\u7403\u7ECF\u6D4E\u8D22\u7ECF\u8D5B\u9053</b>  \xB7  19 \u5BB6\u5168\u7403\u4ED8\u8D39\u8D22\u7ECF\u5A92\u4F53\n\u{1F4B9} \u592E\u884C\u5229\u7387 \xB7 \u5B8F\u89C2\u7ECF\u6D4E \xB7 \u80A1\u5E02\u8D22\u62A5 \xB7 \u6C47\u7387\u5927\u5B97 \xB7 \u8BC4\u5206\u7CBE\u9009\u53BB\u91CD</blockquote>",
  sectionPremiumFree: "\u{1F48E} <b>\u7CBE\u9009\u4ED8\u8D39\u6DF1\u5EA6</b>  <i>\u7B7E\u5230 2 \u79EF\u5206/\u7BC7 \xB7 \u9650 {n} \u7BC7</i>",
  sectionStandardFree: "\u26A1 <b>\u5B9E\u65F6 AI \u5FEB\u8BAF</b>  <i>\u7B7E\u5230 1 \u79EF\u5206/\u7BC7 \xB7 \u9650 {n} \u7BC7</i>",
  sectionFinanceFree: "\u{1F48E} <b>\u5168\u4ED8\u8D39\u6E90\u8D22\u7ECF\u7CBE\u9009</b>  <i>\u7B7E\u5230 2 \u79EF\u5206/\u7BC7 \xB7 \u9650 {n} \u7BC7</i>",
  sectionFinanceAll: "\u{1F4F0} <b>\u672C\u671F\u8D22\u7ECF\u8981\u95FB\uFF08\u5171 {total} \u6761 \xB7 \u6807\u9898\u5168\u663E\uFF09</b>  <i>\u6D88\u8D39\u79EF\u5206\u6216 VIP \u5747\u53EF\u89E3\u9501\u8BE6\u60C5</i>",
  sectionFinanceTop5: "\u{1F4F0} <b>\u672C\u671F\u524D {visible} \u6761\u8D22\u7ECF\u6807\u9898</b>  <i>\uFF08\u5171 {total} \u6761 \xB7 \u652F\u6301\u79EF\u5206\u6216 VIP \u89E3\u9501\uFF09</i>",
  sectionFinanceMasked: "\u{1F513} <b>\u66F4\u591A\u91CD\u70B9\u8D22\u7ECF\u8981\u95FB\uFF08+{hidden} \u6761\uFF09</b>  <i>\u6807\u9898\u5168\u663E \xB7 \u652F\u6301\u79EF\u5206 / VIP \u89E3\u9501</i>",
  sectionMaskedVip: "\u{1F513} <b>\u66F4\u591A\u6DF1\u5EA6\u8D44\u8BAF\uFF08\u6807\u9898\u5168\u663E\uFF09</b>  <i>\u652F\u6301\u6D88\u8017\u79EF\u5206\u6216 VIP \u89E3\u9501\u6B63\u6587</i>",
  flashCelebSection: "\u{1F5E3}\uFE0F <b>\u5927V\u4EF7\u503C\u6D1E\u5BDF</b>  <i>\uFF08\u4EC5\u663E 1 \u6761 \xB7 \u89E3\u9501\u5168\u90E8\u9700\u4ED8\u8D39 VIP\uFF09</i>",
  flashToolSection: "\u{1F6E0}\uFE0F <b>\u6700\u65B0\u524D\u6CBF\u5DE5\u5177</b>  <i>\uFF08\u4EC5\u663E 1 \u6B3E \xB7 \u89E3\u9501\u5168\u90E8\u9700\u4ED8\u8D39 VIP\uFF09</i>",
  flashMoreLockedTag: "<i>\uFF08\u53E6\u6709 +{n} \u6761 \u{1F512} \u4EC5\u4ED8\u8D39 VIP\uFF09</i>",
  vipBannerHeader: "\u{1F451} <b>VIP \u5168\u91CF\u60C5\u62A5 \xB7 \u514D\u649E\u4ED8\u8D39\u5899\u76F4\u8BFB</b>",
  vipBannerPaywallLine: "<b>\u4ED8\u8D39\u6DF1\u5EA6</b>  \u8FD8\u6709 <b>+{count}</b> \u7BC7\u672A\u89E3\u9501\uFF08\u8FD1 {hours}h\uFF09\n{breakdown}",
  vipBannerExtrasLine: "<b>AI \u4F1A\u5458\u540C\u6B65\u89E3\u9501</b>\n\u540C\u9898\u53BB\u91CD\u4F18\u5148\u5FEB\u62A5\uFF08\u652F\u6301\u514D\u6253\u6270\uFF09\xB7 \u7845\u8C37\u5927 V X \u539F\u58F0 \xB7 24h \u98D9\u5347\u5DE5\u5177\u4E0E\u514D\u8D39\u5E73\u66FF \xB7 15 \u8BED\u76F4\u8BFB \xB7 \u5168\u5E93\u68C0\u7D22",
  finVipBannerHeader: "\u{1F4B9} <b>\u7ECF\u6D4E\u8D22\u7ECF VIP \xB7 \u514D\u5899\u76F4\u8BFB\u5F6D\u535A / WSJ / FT / \u8DEF\u900F\u5168\u6587</b>",
  finVipBannerPaywallLine: "<b>\u4ED8\u8D39\u8D22\u7ECF</b>  \u8FD8\u6709 <b>+{count}</b> \u7BC7\u6DF1\u5EA6\u62A5\u9053\uFF08\u8FD1 {hours}h\uFF09\n{breakdown}",
  finVipBannerExtrasLine: "<b>\u8D22\u7ECF\u4E13\u4EAB\u5305\u542B</b>\n19 \u5BB6\u5168\u7403\u4ED8\u8D39\u8D22\u7ECF\u5168\u91CF\u5168\u6587\uFF08\u5F6D\u535A/WSJ/FT/\u8DEF\u900F/\u7ECF\u6D4E\u5B66\u4EBA/\u5DF4\u4F26/\u65E5\u7ECF\uFF09\xB7 \u9AD8\u5206\u540C\u9898\u53BB\u91CD \xB7 \u72EC\u7ACB\u8D22\u7ECF\u8D44\u8BAF\u5E93\u5168\u5E93\u7FFB\u9605 \xB7 \u53CC\u6599 7 \u6298",
  vipBannerSimple: "\u2022 \u66FF\u4EE3\u5F6D\u535A/WSJ/FT \u9AD8\u4EF7\u8BA2\u9605 + \u540C\u9898\u53BB\u91CD\u4F18\u5148\u5FEB\u62A5 + \u7845\u8C37\u5927 V \u539F\u58F0\u300124h \u5DE5\u5177\u699C\u4E0E\u5168\u5E93\u68C0\u7D22",
  vipRealtimeBadge: "\u{1F6A8} <b>\u3010VIP \u4F18\u5148 AI \u5FEB\u62A5\u3011</b>",
  publicFlashHeader: "\u{1F916}\u26A1 <b>\u3010AI \u79D1\u6280 \xB7 \u5B9E\u65F6\u5FEB\u62A5\u3011</b>  \xB7  <code>\u521A\u521A\u66F4\u65B0</code>",
  publicFlashMoreHeader: "\u{1F513} <b>\u66F4\u591A\u5B9E\u65F6\u7126\u70B9\u62A5\u9053</b>  <i>\uFF08\u6807\u9898\u5168\u663E \xB7 \u6D88\u8D39\u79EF\u5206\u6216 VIP \u89E3\u9501\u6B63\u6587\uFF09</i>",
  realtimeVipOnlyNotice: "\u{1F512} <b>\u5B9E\u65F6\u5FEB\u63A8\u8BE6\u60C5\u4E3A VIP \u4F1A\u5458\u4E13\u4EAB</b>\n\n\u9891\u9053\u5185\u6BCF\u8F6E\u5B9E\u65F6\u5FEB\u63A8\uFF08\u542B\u7A81\u53D1\u5934\u6761\u3001\u5927V\u6D1E\u5BDF\u4E0E\u6700\u65B0\u5DE5\u5177\uFF09\u7684\u5B8C\u6574\u6B63\u6587\u4EC5\u5BF9 <b>VIP \u4F1A\u5458</b>\u5F00\u653E\u76F4\u8BFB\u3002\n\n{vipBanner}\n\n\u{1F4A1} <i>\u63D0\u793A\uFF1A\u975E\u4F1A\u5458\u70B9\u51FB\u4E0B\u65B9\u300C\u{1F4C5} \u6BCF\u65E5\u7B7E\u5230\u9886 +10 \u79EF\u5206\u300D\uFF0C\u5373\u53EF\u7528\u514D\u8D39\u79EF\u5206\u89E3\u9501\u4ECA\u65E5 AI / \u8D22\u7ECF\u7CBE\u9009\u6B63\u6587\uFF01</i>",
  vipLockedArticleNotice: "\u{1F512} <b>VIP \u4E13\u5C5E\u6DF1\u5EA6\u60C5\u62A5</b>\n\n\u8BE5\u7BC7\u8FDB\u9636\u6DF1\u5EA6\u62A5\u9053\u7684\u6B63\u6587\u4EC5\u9650 <b>VIP \u4F1A\u5458</b>\u514D\u79EF\u5206\u76F4\u63A5\u89E3\u9501\u9605\u8BFB\u3002\n\u666E\u901A\u7528\u6237\u6BCF\u65E5\u7B7E\u5230\u9886\u53D6 <b>+10 \u79EF\u5206</b> \u540E\uFF0C\u53EF\u5728 <b>\u{1F4F0} \u4ECA\u65E5\u8D44\u8BAF</b> \u4E2D\u6D88\u8017\u79EF\u5206\u89E3\u9501\u4ECA\u65E5\u7CBE\u9009\uFF08\u{1F48E} 2 \u5206/\u7BC7 \xB7 \u26A1 1 \u5206/\u7BC7\uFF09\u3002\n\n{vipBanner}",
  finRealtimeVipOnlyNotice: "\u{1F512} <b>\u8D22\u7ECF\u5B9A\u65F6\u5FEB\u62A5\u8BE6\u7EC6\u5185\u5BB9\u4E3A\u4F1A\u5458\u4E13\u4EAB</b>\n\n\u9891\u9053\u5B9A\u65F6\u63A8\u9001\u4E2D\u5F6D\u535A / WSJ / FT / \u8DEF\u900F / \u7ECF\u6D4E\u5B66\u4EBA / \u5DF4\u4F26\u5468\u520A\u7684\u5B8C\u6574\u56FE\u6587\u6B63\u6587\u4E0E\u53EF\u64AD\u653E\u89C6\u9891\uFF0C\u4EC5\u5BF9 <b>\u7ECF\u6D4E\u8D22\u7ECF VIP</b> \u6216 <b>AI+\u8D22\u7ECF\u53CC\u6599 VIP\uFF087\u6298\uFF09</b> \u5F00\u653E\u76F4\u8BFB\u3002\n\n{vipBanner}\n\n\u{1F4A1} <i>\u63D0\u793A\uFF1A\u666E\u901A\u7528\u6237\u6BCF\u65E5\u5B8C\u6210\u300C\u{1F4C5} \u6BCF\u65E5\u7B7E\u5230\u300D\u9886\u53D6 <b>+10 \u79EF\u5206</b>\uFF082 \u5206/\u7BC7\uFF09\uFF0C\u53EF\u5728\u79C1\u804A\u514D\u8D39\u89E3\u9501\u4ECA\u65E5\u4ED8\u8D39\u8D22\u7ECF\u7CBE\u9009\uFF01</i>",
  finVipLockedArticleNotice: "\u{1F512} <b>\u7ECF\u6D4E\u8D22\u7ECF VIP \u4E13\u5C5E\u60C5\u62A5</b>\n\n\u8BE5\u7BC7\u6269\u5C55\u8D22\u7ECF\u62A5\u9053\u7684\u6B63\u6587\u4EC5\u9650 <b>\u7ECF\u6D4E\u8D22\u7ECF VIP / \u53CC\u6599 VIP</b> \u514D\u79EF\u5206\u76F4\u8BFB\u3002\n\u666E\u901A\u7528\u6237\u6BCF\u65E5\u7B7E\u5230\u9886\u53D6 <b>+10 \u79EF\u5206</b> \u540E\uFF0C\u53EF\u5728\u79C1\u804A\u6D88\u8017\u79EF\u5206\uFF082 \u5206/\u7BC7\uFF09\u89E3\u9501\u4ECA\u65E5\u7CBE\u9009\u4ED8\u8D39\u8D22\u7ECF\u62A5\u9053\u3002\n\n{vipBanner}",
  keyTakeaways: "\u{1F4A1} <b>\u6838\u5FC3\u4E8B\u5B9E\u8981\u70B9</b>",
  translatingHint: "\u{1F310} \u6B63\u5728\u4E3A\u4F60\u5B9E\u65F6\u7FFB\u8BD1\uFF0C\u8BF7\u7A0D\u5019...",
  articleNotFound: "\u26A0\uFE0F \u672A\u627E\u5230\u8BE5\u8D44\u8BAF\u6216\u5DF2\u5F52\u6863\uFF0C\u8BF7\u70B9\u51FB \u{1F4F0} \u4ECA\u65E5\u8D44\u8BAF \u67E5\u770B\u6700\u65B0\u5185\u5BB9\u3002",
  vipActiveBadge: "\u{1F451} VIP \u4F1A\u5458\u751F\u6548\u4E2D\uFF08\u5230\u671F\u65F6\u95F4\uFF1A{date} UTC\uFF09",
  freeStatusBadge: "\u{1F193} \u514D\u8D39\u7528\u6237 \xB7 \u{1FA99} \u4ECA\u65E5\u79EF\u5206\u4F59\u989D\uFF1A<b>{pointsLeft}/{dailyPoints}</b>\uFF08\u{1F48E} \u4ED8\u8D39/\u8D22\u7ECF 2 \u5206 \xB7 \u26A1 \u5FEB\u8BAF 1 \u5206\uFF09",
  vipMenuTitle: "\u{1F451} <b>AI \u60C5\u62A5\u96F7\u8FBE VIP \xB7 1 \u4EFD\u8BA2\u9605\u66FF\u4EE3 $1,500+/\u5E74 \u4ED8\u8D39\u5916\u5A92</b>\n\n<i>\u5355\u5BB6\u5916\u5A92\u6708\u8D39 $35\u2013$75 \u4E14\u5145\u65A5\u975E AI \u566A\u97F3\uFF0C\u5728\u8FD9\u91CC 1 \u7AD9\u76F4\u8BFB\uFF1A</i>\n\u2022 <b>39 \u5BB6\u9876\u7EA7\u4FE1\u6E90\u514D\u5899\u76F4\u8BFB</b>\uFF1A\u5168\u91CF\u89E3\u9501\u5F6D\u535A\u793E\u3001WSJ\u3001FT\u3001\u7EBD\u7EA6\u65F6\u62A5\u3001Wired \u5B8C\u6574\u56FE\u6587\u4E0E 5W1H \u6838\u5FC3\u8981\u70B9\n\u2022 <b>100% AI \u5782\u76F4\u964D\u566A \xB7 \u540C\u9898\u4E0D\u5237\u5C4F</b>\uFF1A\u6743\u5A01\u5A92\u4F53\u4F18\u5148\u4E3B\u63A8\u3001\u540C\u4E8B\u4EF6\u81EA\u52A8\u53BB\u91CD\uFF0C\u652F\u6301\u81EA\u5B9A\u4E49\u514D\u6253\u6270\u4E0E\u6668\u95F4\u6C47\u603B\n\u2022 <b>\u7845\u8C37\u5927 V \u539F\u58F0 + 24h \u5DE5\u5177\u5E93</b>\uFF1AAltman/Karpathy/Musk \u7B49 X \u539F\u58F0\u7CBE\u8BD1\u300124h \u98D9\u5347\u699C\u3001\u4E25\u9009\u514D\u8D39\u5E73\u66FF\u4E0E <code>/search</code> \u5168\u5E93\u68C0\u7D22\n\u2022 <b>\u53CC\u6599\u6574\u5408 7 \u6298</b>\uFF1A\u5982\u9700\u540C\u6B65\u83B7\u53D6\u5F6D\u535A/WSJ/FT \u5168\u7403\u7ECF\u6D4E\u8D22\u7ECF\uFF0C\u5EFA\u8BAE\u76F4\u63A5\u5207\u6362\u300C\u{1F525} \u53CC\u6599 7 \u6298\u300D\u7701 30%\uFF01\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>\u514D\u5B9E\u540D USDT / USDC \u94FE\u4E0A\u81EA\u52A8\u6838\u9500</b>\uFF08\u96F6 KYC \xB7 Base \u624B\u7EED\u8D39 &lt;$0.01 \xB7 \u5230\u8D26\u7EA6 10 \u79D2\u5F00\u901A\uFF09\uFF1A",
  vipMenuTitleFin: "\u{1F4B9} <b>\u7ECF\u6D4E\u8D22\u7ECF VIP \xB7 \u514D\u5899\u76F4\u8BFB 19 \u5BB6\u5168\u7403\u4ED8\u8D39\u8D22\u7ECF\u5A92\u4F53</b>\n\n<i>\u4E13\u653B\u5B8F\u89C2\u653F\u7B56\u3001\u5168\u7403\u80A1\u5E02\u3001\u5229\u7387\u6C47\u7387\u3001\u8D38\u6613\u5927\u5B97\u4E0E\u4F01\u4E1A\u8D22\u62A5 \xB7 \u4E25\u683C\u53BB\u91CD\u9AD8\u5206\u63A8\u9001\uFF1A</i>\n\u2022 <b>19 \u5BB6\u5168\u7403\u4ED8\u8D39\u5916\u5A92\u514D\u5899\u76F4\u8BFB</b>\uFF1A\u5F6D\u535A\u793E\u3001WSJ\u3001FT\u3001\u8DEF\u900F\u793E\u3001\u7ECF\u6D4E\u5B66\u4EBA\u3001\u5DF4\u4F26\u5468\u520A\u3001\u65E5\u7ECF\u4E9A\u6D32\u3001MarketWatch \u7B49\u5168\u91CF\u56FE\u6587\u4E0E\u89C6\u9891\n\u2022 <b>\u7EAF\u65B0\u95FB\u8BC4\u5206\u7CBE\u9009 \uFF0B \u72EC\u7ACB\u8D22\u7ECF\u5168\u5E93</b>\uFF1A\u63A8\u9001\u53EA\u53D1\u540C\u9898\u6700\u9AD8\u5206\u62A5\u9053\uFF1B\u5176\u4F59\u540C\u9898\u591A\u4FE1\u6E90\u7248\u672C\u4FDD\u7559\u5728 <b>\u{1F3DB}\uFE0F \u8D22\u7ECF\u8D44\u8BAF\u5E93</b> \u968F\u65F6\u7FFB\u9605\u5BF9\u6BD4\n\u2022 <b>\u5F00\u76D8\u8282\u70B9\u5B9A\u65F6\u63A8\u9001</b>\uFF1A\u4E9A\u76D8\u5F00\u76D8 \xB7 \u4F26\u6566\u6B27\u76D8 \xB7 \u7F8E\u4E1C 08:30 \u5B8F\u89C2\u6570\u636E \xB7 FOMC \u51B3\u8BAE \xB7 \u7F8E\u80A1\u6536\u76D8\uFF0C\u8282\u62CD\u514B\u5236\u4E0D\u6253\u6270\n\u2022 <b>\u53CC\u6599\u5408\u8D2D 7 \u6298\u4F18\u60E0</b>\uFF1A\u82E5\u540C\u65F6\u9700\u8981 AI \u60C5\u62A5\uFF0C\u4E0A\u65B9\u5207\u81F3\u300C\u{1F525} \u53CC\u6599 7 \u6298\u300D\u7ACB\u7701 30%\uFF01\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>\u514D\u5B9E\u540D USDT / USDC \u94FE\u4E0A\u81EA\u52A8\u6838\u9500</b>\uFF08\u96F6 KYC \xB7 Base \u624B\u7EED\u8D39 &lt;$0.01\uFF09\uFF1A",
  vipMenuTitleBundle: "\u{1F525} <b>AI + \u7ECF\u6D4E\u8D22\u7ECF \u53CC\u6599 VIP \xB7 \u7ACB\u4EAB 7 \u6298\u6574\u5408\u7279\u60E0</b>\n\n<i>\u4E00\u6B21\u6253\u901A\u3010\u524D\u6CBF AI \u60C5\u62A5\u3011\uFF0B\u3010\u5168\u7403\u4ED8\u8D39\u8D22\u7ECF\u5185\u53C2\u3011\uFF0C\u53CC\u6599\u5408\u8BA1\u76F4\u6253 7 \u6298\uFF01</i>\n\u2022 <b>\u5305\u542B\u5168\u90E8 AI VIP</b>\uFF1A39 \u5BB6\u9876\u7EA7\u4FE1\u6E90\u514D\u5899\u76F4\u8BFB + \u4F18\u5148\u5FEB\u62A5\uFF08\u514D\u6253\u6270\uFF09+ \u7845\u8C37\u5927 V + 24h \u5DE5\u5177\u5E93 + \u514D\u8D39\u5E73\u66FF\n\u2022 <b>\u5305\u542B\u5168\u90E8\u8D22\u7ECF VIP</b>\uFF1A\u5F6D\u535A/WSJ/FT/\u8DEF\u900F\u7B49 11 \u5BB6\u5168\u7403\u4ED8\u8D39\u8D22\u7ECF\u5168\u6587 + \u60C5\u7EEA\u4E0E\u5173\u8054\u6807\u7684\u4FE1\u53F7 + \u5B9A\u65F6\u5F00\u76D8\u901F\u9012\n\u2022 <b>7 \u6298\u4E13\u5C5E\u4EF7\u5DEE</b>\uFF1A\u6708\u5361\u4EC5 <b>$9.66</b>\uFF08\u539F $13.80\uFF09\xB7 \u5B63\u5361 <b>$18.06</b>\uFF08\u65E9\u9E1F\uFF0C\u539F $25.80\uFF09\xB7 \u5E74\u5361 <b>$55.86</b>\uFF08\u65E9\u9E1F\uFF0C\u539F $79.80\uFF09\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>\u514D\u5B9E\u540D USDT / USDC \u94FE\u4E0A\u81EA\u52A8\u6838\u9500</b>\uFF08\u96F6 KYC \xB7 Base \u624B\u7EED\u8D39 &lt;$0.01 \xB7 \u5230\u8D26\u79D2\u53CC\u5F00\u901A\uFF09\uFF1A",
  foundingOpenText: "\u{1F525} <b>\u521B\u59CB\u65E9\u9E1F\u7279\u60E0\uFF1A</b>\u4EC5\u5269 <b>{left}/{limit}</b> \u4E2A\u4F18\u60E0\u540D\u989D\uFF01",
  foundingClosedText: "\u{1F48E} <b>\u6807\u51C6 VIP \u5957\u9910</b>",
  planMonthBtn: "\u{1F4C5} \u6708\u5361 30 \u5929 \u2014 {price} USDT",
  planQuarterBtn: "\u{1F525} \u5B63\u5361 90 \u5929 \u2014 {price} USDT (\u6298\u5408 ${avg}/\u6708 \xB7 \u4E3B\u63A8)",
  planYearBtn: "\u{1F451} \u5E74\u5361 365 \u5929 \u2014 {price} USDT (\u6298\u5408 ${avg}/\u6708 \xB7 \u6700\u5212\u7B97)",
  chooseNetworkTitle: "\u{1F4B3} <b>\u8BF7\u9009\u62E9\u4ED8\u6B3E\u7F51\u7EDC</b>\uFF08{planLabel} \xB7 <b>{price} USDT</b>\uFF09\n\n\u2022 <b>Base (USDC / USDT)</b>\uFF1A\u624B\u7EED\u8D39 &lt; $0.01\uFF0C\u7EA6 5 \u79D2\u786E\u8BA4\uFF08<b>\u5C0F\u989D\u5F3A\u63A8</b>\uFF09\n\u2022 <b>TRON (TRC20 USDT)</b>\uFF1A\u5404\u5927\u4EA4\u6613\u6240\u901A\u7528\uFF08\u7F51\u7EDC\u8D39\u7EA6 $1-$2\uFF0C\u5B63/\u5E74\u5361\u66F4\u5212\u7B97\uFF09",
  orderCreated: "\u{1F9FE} <b>VIP \u652F\u4ED8\u8BA2\u5355</b>\uFF08\u8BA2\u5355\u53F7 <code>{orderId}</code>\uFF09\n\n\u2022 \u5957\u9910\uFF1A<b>{planLabel}</b>\uFF08{days} \u5929\uFF09\n\u2022 \u7F51\u7EDC\uFF1A<b>{networkLabel}</b>\n\u2022 \u6536\u6B3E\u51B7\u94B1\u5305\u5730\u5740\uFF08\u70B9\u51FB\u590D\u5236\uFF09\uFF1A\n<code>{address}</code>\n\n\u26A0\uFE0F <b>\u91CD\u8981 \u2014 \u8BF7\u4E25\u683C\u6309\u7CBE\u786E\u5C3E\u6570\u91D1\u989D\u8F6C\u8D26\uFF1A</b>\n\u{1F449} <code>{payAmount}</code> <b>{symbol}</b>\n<i>\uFF084 \u4F4D\u5C0F\u6570\u5C3E\u6570\u7528\u4E8E\u81EA\u52A8\u8BC6\u522B\u4F60\u7684\u4E13\u5C5E\u8BA2\u5355\uFF0C\u8BF7\u52FF\u56DB\u820D\u4E94\u5165\uFF09</i>\n\n\u23F3 \u8BA2\u5355 <b>30 \u5206\u949F</b>\u5185\u6709\u6548\u3002\u8F6C\u8D26\u540E\u7EA6 1 \u5206\u949F\u81EA\u52A8\u6FC0\u6D3B\uFF0C\u4E5F\u53EF\u70B9\u51FB\u4E0B\u65B9 <b>\u7ACB\u5373\u6838\u9A8C</b>\u3002",
  orderPaidSuccess: "\u{1F389} <b>\u94FE\u4E0A\u6838\u9500\u6210\u529F\uFF01\u5DF2\u4E3A\u4F60\u5F00\u901A\u3010{trackLabel}\u3011\uFF01</b>\n\n\u2022 \u4EA4\u6613\u54C8\u5E0C\uFF1A<code>{txHash}</code>\n\u2022 \u6709\u6548\u671F\u81F3\uFF1A<b>{vipUntil} UTC</b>\n\n\u2705 \u5BF9\u5E94\u6743\u9650\u5DF2\u5373\u65F6\u751F\u6548\uFF0C\u70B9\u51FB\u4E0B\u65B9\u6309\u94AE\u7ACB\u5373\u76F4\u8BFB\u5168\u90E8\u6DF1\u5EA6\u62A5\u9053\u4E0E\u4FE1\u53F7\uFF1A",
  orderStillPending: "\u23F3 \u94FE\u4E0A\u6682\u672A\u68C0\u7D22\u5230\u7CBE\u786E\u91D1\u989D <code>{payAmount} {symbol}</code> \u7684\u5230\u8D26\u8BB0\u5F55\u3002\n\u5982\u521A\u53D1\u8D77\u8F6C\u8D26\uFF0C\u8BF7\u7B49\u5F85 15\u201330 \u79D2\u540E\u518D\u6B21\u70B9\u51FB\u6838\u9A8C\uFF1B\u5982\u5FD8\u586B\u5C0F\u6570\u5C3E\u6570\uFF0C\u8BF7\u70B9\u51FB <b>\u63D0\u4EA4\u4EA4\u6613\u54C8\u5E0C (TxHash)</b>\u3002",
  askTxHashPrompt: "\u{1F4CE} \u8BF7\u76F4\u63A5\u5728\u672C\u5BF9\u8BDD\u6846\u53D1\u9001\u4F60\u7684\u4EA4\u6613\u54C8\u5E0C\uFF08<b>TxHash</b>\uFF0CBase \u4E3A <code>0x...</code>\uFF0CTRC20 \u4E3A 64 \u4F4D\u5B57\u7B26\uFF09\uFF0C\u7CFB\u7EDF\u5C06\u7ACB\u5373\u67E5\u94FE\u6838\u9500\u3002",
  txVerifyFailed: "\u274C \u672A\u5728\u94FE\u4E0A\u5339\u914D\u5230\u6709\u6548\u7684\u672A\u6838\u9500\u8F6C\u8D26\u8BB0\u5F55\uFF0C\u8BF7\u6838\u5BF9\u54C8\u5E0C\u4E0E\u7F51\u7EDC\u662F\u5426\u6B63\u786E\u3002",
  orderCancelled: "\u{1F5D1}\uFE0F \u5DF2\u53D6\u6D88\u5F85\u652F\u4ED8\u8BA2\u5355\uFF0C\u968F\u65F6\u53EF\u70B9\u51FB \u{1F451} VIP \u91CD\u65B0\u4E0B\u5355\u3002",
  walletNotConfigured: "\u26A0\uFE0F \u8BE5\u7F51\u7EDC\u6536\u6B3E\u5730\u5740\u6682\u672A\u914D\u7F6E\uFF0C\u8BF7\u9009\u62E9\u5176\u4ED6\u7F51\u7EDC\u6216\u8054\u7CFB\u7BA1\u7406\u5458\u3002",
  searchPrompt: "\u{1F50D} \u8BF7\u53D1\u9001 <code>/search \u5173\u952E\u8BCD</code>\uFF08\u4F8B\u5982 <code>/search OpenAI</code> \u6216 <code>/search DeepSeek</code>\uFF09\u68C0\u7D22\u5168\u7AD9 AI \u5F52\u6863\u3002",
  searchNoResults: "\u{1F50D} \u672A\u627E\u5230\u4E0E <b>{query}</b> \u76F8\u5173\u7684\u5F52\u6863\u5185\u5BB9\u3002",
  searchResultsHeader: "\u{1F50D} <b>\u5F52\u6863\u68C0\u7D22\uFF1A{query}</b>\uFF08\u70B9\u51FB\u6807\u9898\u76F4\u63A5\u9605\u8BFB\uFF09\uFF1A",
  btnToolsTab: "\u{1F525} 24h \u98D9\u5347\u699C",
  btnFreebiesTab: "\u{1F193} \u514D\u8D39\u5E73\u66FF",
  btnConsumerTab: "\u2728 \u96F6\u95E8\u69DB\u795E\u5668",
  btnPlaybooksTab: "\u{1F4B0} \u5B9E\u6218\u6A21\u677F",
  btnCelebsTab: "\u{1F5E3}\uFE0F \u7845\u8C37\u5927V",
  btnPromptsTab: "\u{1F9E0} Prompt",
  toolsRankHeader: "\u{1F525} <b>24 \u5C0F\u65F6\u5168\u7403\u98D9\u5347 AI \u5DE5\u5177\u699C</b>  \xB7  <code>TOP 10</code>\n<i>\u6BCF\u65E5\u5B9E\u65F6\u805A\u5408 GitHub \u65E5\u699C \xB7 Hugging Face \xB7 Product Hunt \xB7 Show HN</i>",
  toolsFreeSampleTitle: "\u{1F381} <b>TOP 10 \u4ECA\u65E5\u514D\u8D39\u6837\u677F</b>  <i>\uFF08\u4EC5\u5F00\u653E\u7B2C 10 \u540D\u771F\u540D\u514D\u8D39\u770B\u56FE\u6587\u4E0E\u94FE\u63A5\uFF09</i>",
  toolsUnlockLink: "\u{1F512} \u89E3\u9501\u5DE5\u5177\u540D",
  freebiesHeader: "\u{1F193} <b>\u514D\u8D39\u6B63\u7248\u5E73\u66FF &amp; \u5B98\u65B9\u7F8A\u6BDB\u699C</b>\n<i>100% \u5408\u6CD5\u66FF\u4EE3\u6602\u8D35\u8F6F\u4EF6\uFF08\u6BCF\u6708\u7ACB\u7701 $10\u2013$50+\uFF09\uFF0C\u8FDC\u79BB\u76D7\u7248\u6728\u9A6C\u98CE\u9669</i>",
  freebiesSampleTitle: "\u{1F381} <b>\u514D\u8D39\u6837\u677F\u4F53\u9A8C</b>  <i>\uFF08\u5F00\u653E\u672B\u5C3E 1 \u6B3E\u6B63\u7248\u5E73\u66FF\u514D\u8D39\u770B\u5B98\u7F51\u4E0E\u653B\u7565\uFF09</i>",
  freebiesUnlockLink: "\u{1F512} \u89E3\u9501\u5E73\u66FF\u540D",
  consumerHeader: "\u2728 <b>\u96F6\u95E8\u69DB\u6D88\u8D39\u7EA7 AI \u795E\u5668\u699C</b>\n<i>\u6253\u5F00\u6D4F\u89C8\u5668 30 \u79D2\u51FA\u6548\u679C\uFF0C\u5B8C\u5168\u514D\u88C5\u73AF\u5883\u3001\u65E0\u9700\u5199\u4E00\u884C\u4EE3\u7801</i>",
  consumerSampleTitle: "\u{1F381} <b>\u514D\u8D39\u6837\u677F\u4F53\u9A8C</b>  <i>\uFF08\u5F00\u653E\u672B\u5C3E 1 \u6B3E\u5728\u7EBF\u795E\u5668\u514D\u8D39\u8BD5\u7528\uFF09</i>",
  consumerUnlockLink: "\u{1F512} \u89E3\u9501\u795E\u5668\u540D",
  playbooksHeader: "\u{1F4B0} <b>AI \u641E\u94B1\u4E0E\u5B9E\u6218 Prompt \u6A21\u677F\u5E93</b>\n<i>\u590D\u5236\u7C98\u8D34\u5373\u7528\uFF1A\u81EA\u5A92\u4F53\u7206\u6B3E\u3001\u8DE8\u5883\u7535\u5546\u3001\u8D22\u62A5\u901F\u8BFB\u3001\u7B80\u5386\u9762\u8BD5\u4E0E\u526F\u4E1A\u62C6\u89E3</i>",
  playbooksSampleTitle: "\u{1F381} <b>\u514D\u8D39\u6837\u677F\u6A21\u677F</b>  <i>\uFF08\u5F00\u653E\u672B\u5C3E 1 \u7EC4\u5B8C\u6574\u6307\u4EE4\u514D\u8D39\u590D\u5236\uFF09</i>",
  playbooksUnlockLink: "\u{1F512} \u89E3\u9501\u5B8C\u6574\u6A21\u677F",
  celebsHeader: "\u{1F5E3}\uFE0F <b>\u7845\u8C37 AI \u5927 V \u539F\u58F0</b>  \xB7  <code>\u5B9E\u65F6\u7CBE\u8BD1</code>",
  promptsHeader: "\u{1F9E0} <b>\u7CBE\u9009\u5B9E\u6218 Prompt \u4E0E\u5DE5\u4F5C\u6D41</b>",
  realtimeToggled: "\u2705 VIP \u5B9E\u65F6\u7A81\u53D1\u63A8\u9001\u5DF2\u5207\u6362\u4E3A\uFF1A<b>{state}</b>\u3002",
  vipExpiringSoon: "\u23F0 <b>VIP \u5230\u671F\u63D0\u9192\uFF1A</b>\u4F60\u7684 AI \u60C5\u62A5\u96F7\u8FBE VIP \u5C06\u5728 <b>{daysLeft} \u5929\u540E</b>\uFF08{vipUntil} UTC\uFF09\u5230\u671F\u3002\n\u70B9\u51FB\u4E0B\u65B9 \u{1F451} VIP \u5373\u53EF\u4E00\u952E\u7EED\u8D39\uFF0C\u4FDD\u6301\u4F18\u5148\u60C5\u62A5\u63A8\u9001\u4E0D\u4E2D\u65AD\uFF01",
  vipExpiredNotice: "\u2139\uFE0F \u4F60\u7684 VIP \u4F1A\u5458\u5DF2\u5230\u671F\u3002\n\u4F60\u4ECD\u53EF\u7EE7\u7EED\u4F7F\u7528 \u{1F4C5} \u6BCF\u65E5\u7B7E\u5230\u9886\u53D6 +10 \u79EF\u5206\u89E3\u9501\u7CBE\u9009\u8D44\u8BAF\uFF0C\u968F\u65F6\u70B9\u51FB \u{1F451} VIP \u5373\u53EF\u91CD\u65B0\u6FC0\u6D3B\u514D\u79EF\u5206\u7545\u8BFB\u7279\u6743\uFF01"
};
var ZH_HANT = {
  ...ZH_HANS,
  appName: "AI & \u5168\u7403\u8CA1\u7D93\u96F7\u9054",
  kbCheckin: "\u{1F4C5} \u7C3D\u5230\u9818\u7A4D\u5206",
  kbToday: "\u{1F916} \u4ECA\u65E5 AI",
  kbFinance: "\u{1F4B9} \u7D93\u6FDF\u8CA1\u7D93",
  kbAiLib: "\u{1F4DA} AI \u8CC7\u8A0A\u5EAB",
  kbFinLib: "\u{1F3DB}\uFE0F \u8CA1\u7D93\u8CC7\u8A0A\u5EAB",
  kbPremium: "\u{1F48E} \u4ED8\u8CBB\u7246\u6DF1\u5EA6",
  kbCelebs: "\u{1F5E3}\uFE0F \u5927V\u8207\u5DE5\u5177",
  kbTools: "\u{1F525} 24h \u98C6\u5347\u699C",
  kbFreebies: "\u{1F193} \u514D\u8CBB\u5E73\u66FF",
  kbVip: "\u{1F451} VIP / \u8A2D\u7F6E",
  kbLang: "\u{1F310} \u5207\u63DB\u8A9E\u8A00",
  btnCheckin: "\u{1F4C5} \u6BCF\u65E5\u7C3D\u5230\u9818 +10 \u7A4D\u5206",
  btnToday: "\u{1F916} AI \u8CC7\u8A0A (1-2\u5206/\u7BC7)",
  btnFinanceToday: "\u{1F4B9} \u7D93\u6FDF\u8CA1\u7D93 (2\u5206/\u7BC7)",
  btnFinanceCheckin: "\u{1F4C5} \u7C3D\u5230\u9818\u7A4D\u5206 \xB7 \u8CA1\u7D93",
  btnFinanceVipDetail: "\u{1F451} \u958B\u901A\u8CA1\u7D93 VIP",
  btnBundleSave: "\u{1F525} \u96D9\u6599 7\u6298\u5408\u8CFC",
  btnPlanTrackAi: "\u{1F916} AI \u5C08\u4EAB",
  btnPlanTrackFin: "\u{1F4B9} \u8CA1\u7D93\u5C08\u4EAB",
  btnPlanTrackBundle: "\u{1F525} \u96D9\u6599 7\u6298",
  trackAiName: "AI \u60C5\u5831 VIP",
  trackFinName: "\u7D93\u6FDF\u8CA1\u7D93 VIP",
  trackBundleName: "AI + \u8CA1\u7D93\u96D9\u6599 VIP (7\u6298)",
  trackSelectAiTab: "\u{1F916} AI \u8CC7\u8A0A (1-2\u5206/\u7BC7)",
  trackSelectFinTab: "\u{1F4B9} \u7D93\u6FDF\u8CA1\u7D93 (2\u5206/\u7BC7)",
  btnAiLibrary: "\u{1F4DA} AI \u8CC7\u8A0A\u5EAB",
  btnFinLibrary: "\u{1F3DB}\uFE0F \u8CA1\u7D93\u8CC7\u8A0A\u5EAB",
  btnSearchAiLib: "\u{1F50D} \u641C AI \u5EAB",
  btnSearchFinLib: "\u{1F50D} \u641C\u8CA1\u7D93\u5EAB",
  btnExtrasShort: "\u{1F5E3}\uFE0F \u5927V & \u5DE5\u5177",
  btnLangShort: "\u{1F310} \u8A9E\u8A00",
  btnVipShort: "\u{1F451} VIP",
  btnFinVipShort: "\u{1F451} \u8CA1\u7D93VIP",
  btnBundleShort: "\u{1F525} 7\u6298\u96D9\u6599",
  aiTrackQuote: "<blockquote>\u{1F535} <b>AI \u524D\u6CBF\u8CFD\u9053</b>  \xB7  \u5927\u6A21\u578B \xB7 \u6676\u7247\u7B97\u529B \xB7 \u77FD\u8C37\u5927V \xB7 24h \u5DE5\u5177</blockquote>",
  finDigestHeader: "\u{1F4C8} <b>\u3010\u5168\u7403\u7D93\u6FDF\u8CA1\u7D93 \xB7 \u5B9A\u6642\u5167\u53C3\u3011</b>  \xB7  <code>{slotLabel}</code>",
  finBreakingHeader: "\u{1F6A8}\u{1F4C8} <b>\u3010\u5168\u7403\u8CA1\u7D93 \xB7 \u9AD8\u5206\u7A81\u767C\u5FEB\u5831\u3011</b>  \xB7  <code>\u525B\u525B\u767C\u751F</code>",
  finTodayHeader: "\u{1F3E6} <b>\u3010\u7D93\u6FDF\u8CA1\u7D93\u7CBE\u9078 \xB7 \u4ECA\u65E5\u5FC5\u8B80\u3011</b>  \xB7  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>\u{1F7E1} <b>\u5168\u7403\u7D93\u6FDF\u8CA1\u7D93\u8CFD\u9053</b>  \xB7  19 \u5BB6\u5168\u7403\u4ED8\u8CBB\u8CA1\u7D93\u5A92\u9AD4\n\u{1F4B9} \u592E\u884C\u5229\u7387 \xB7 \u5B8F\u89C0\u7D93\u6FDF \xB7 \u80A1\u5E02\u8CA1\u5831 \xB7 \u532F\u7387\u5927\u5B97 \xB7 \u8A55\u5206\u7CBE\u9078\u53BB\u91CD</blockquote>",
  sectionFinanceFree: "\u{1F48E} <b>\u5168\u4ED8\u8CBB\u6E90\u8CA1\u7D93\u7CBE\u9078</b>  <i>\u7C3D\u5230 2 \u7A4D\u5206/\u7BC7 \xB7 \u9650 {n} \u7BC7</i>",
  sectionFinanceAll: "\u{1F4F0} <b>\u672C\u671F\u8CA1\u7D93\u8981\u805E\uFF08\u5171 {total} \u689D \xB7 \u6A19\u984C\u5168\u986F\uFF09</b>  <i>\u6D88\u8CBB\u7A4D\u5206\u6216 VIP \u5747\u53EF\u89E3\u9396\u8A73\u60C5</i>",
  sectionFinanceTop5: "\u{1F4F0} <b>\u672C\u671F\u524D {visible} \u689D\u8CA1\u7D93\u6A19\u984C</b>  <i>\uFF08\u5171 {total} \u689D \xB7 \u652F\u63F4\u7A4D\u5206\u6216 VIP \u89E3\u9396\uFF09</i>",
  sectionFinanceMasked: "\u{1F513} <b>\u66F4\u591A\u91CD\u9EDE\u8CA1\u7D93\u8981\u805E\uFF08+{hidden} \u689D\uFF09</b>  <i>\u6A19\u984C\u5168\u986F \xB7 \u652F\u63F4\u7A4D\u5206 / VIP \u89E3\u9396</i>",
  flashCelebSection: "\u{1F5E3}\uFE0F <b>\u5927V\u50F9\u503C\u6D1E\u5BDF</b>  <i>\uFF08\u50C5\u986F 1 \u689D \xB7 \u89E3\u9396\u5168\u90E8\u9700\u4ED8\u8CBB VIP\uFF09</i>",
  flashToolSection: "\u{1F6E0}\uFE0F <b>\u6700\u65B0\u524D\u6CBF\u5DE5\u5177</b>  <i>\uFF08\u50C5\u986F 1 \u6B3E \xB7 \u89E3\u9396\u5168\u90E8\u9700\u4ED8\u8CBB VIP\uFF09</i>",
  flashMoreLockedTag: "<i>\uFF08\u53E6\u6709 +{n} \u689D \u{1F512} \u50C5\u4ED8\u8CBB VIP\uFF09</i>",
  creditConfirmCard: "\u{1FA99} <b>\u78BA\u8A8D\u6D88\u8017\u7A4D\u5206\u89E3\u9396\u8CC7\u8A0A\u8A73\u60C5</b>\n<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>\n{badge} <b>{sourceName}</b>{scoreTag}\n\u{1F4F0} <b>{title}</b>\n\n\u2022 <b>\u672C\u6B21\u6D88\u8017\uFF1A</b><code>-{cost} \u7A4D\u5206</code> <i>\uFF08VIP \u6703\u54E1\u514D\u6263\u7121\u9650\u8B80\uFF09</i>\n\u2022 <b>\u7A4D\u5206\u9918\u984D\uFF1A</b><b>{pointsLeft}/{dailyPoints}</b> \u2192 \u89E3\u9396\u5F8C\u5269\u9918 <b>{afterPoints}/{dailyPoints}</b> \u7A4D\u5206\n\u2022 <b>\u7576\u65E5\u8907\u770B\uFF1A</b><i>\u4ECA\u65E5\u89E3\u9396\u5F8C\u53EF\u7121\u9650\u6B21\u514D\u8CBB\u91CD\u770B</i>",
  btnConfirmCreditUnlock: "\u{1FA99} \u78BA\u8A8D\u6D88\u8017 {cost} \u7A4D\u5206\u89E3\u9396\u6B63\u6587",
  creditUnlockReceipt: "\u2705 <b>\u5DF2\u6263\u9664 -{cost} \u7A4D\u5206 \xB7 \u4ECA\u65E5\u5269\u9918 {pointsLeft}/{dailyPoints} \u7A4D\u5206</b>\n\u{1F4D6} <i>{title}</i> \u5DF2\u6210\u529F\u89E3\u9396\uFF08\u7576\u65E5\u8907\u770B\u514D\u6263\u5206\uFF09",
  creditArticleFooter: "\u{1FA99} <i>\u672C\u6B21\u6D88\u8017 {cost} \u7A4D\u5206 \xB7 \u4ECA\u65E5\u5269\u9918 {pointsLeft}/{dailyPoints} \u7A4D\u5206\uFF08\u7576\u65E5\u91CD\u770B\u514D\u6263\uFF09</i>",
  creditRereadFooter: "\u2705 <i>\u4ECA\u65E5\u5DF2\u89E3\u9396\u8907\u770B\uFF08\u514D\u6263\u5206 \xB7 \u76EE\u524D\u9918\u984D {pointsLeft}/{dailyPoints} \u7A4D\u5206\uFF09</i>",
  vipOnlyFeature: "\u{1F451} <b>VIP \u4ED8\u8CBB\u5C08\u5C6C\uFF08\u7121\u6CD5\u6D88\u8017\u7A4D\u5206\u89E3\u9396\uFF09</b>\n\n\u77FD\u8C37\u5927 V \u63A8\u6587\u539F\u8072\u8207 24h \u98C6\u5347\u5DE5\u5177\u699C<b>\u50C5\u958B\u653E 1 \u500B\u514D\u8CBB\u6A23\u677F\u9AD4\u9A57</b>\uFF0C\u89E3\u9396\u5168\u90E8\u5167\u5BB9\u8207\u8A73\u60C5\u5FC5\u9808\u52A0\u5165\u4ED8\u8CBB VIP\uFF08<b>\u4E0D\u652F\u63F4\u4F7F\u7528\u6BCF\u65E5\u7A4D\u5206\u514C\u63DB</b>\uFF09\u3002\n\n{vipBanner}",
  needCheckinPointsGate: "\u{1F512} <b>\u4ECA\u65E5\u5C1A\u672A\u7C3D\u5230 \xB7 \u76EE\u524D\u7A4D\u5206\u9918\u984D\uFF1A0 \u7A4D\u5206</b>\n\n\u8ACB\u5148\u9EDE\u64CA\u4E0B\u65B9\u300C\u{1F4C5} \u6BCF\u65E5\u7C3D\u5230\u300D\u514D\u8CBB\u9818\u53D6 <b>+{dailyPoints} \u7A4D\u5206</b>\uFF0C\u5373\u53EF\u89E3\u9396\u4ECA\u65E5\u7CBE\u9078\u5167\u5BB9\uFF1A\n\u2022 \u{1F48E} \u4ED8\u8CBB\u6DF1\u5EA6 AI / \u5168\u4ED8\u8CBB\u6E90\u8CA1\u7D93\uFF1A<b>2 \u7A4D\u5206 / \u7BC7</b>\n\u2022 \u26A1 AI \u71B1\u9EDE\u5FEB\u8A0A\uFF1A<b>1 \u7A4D\u5206 / \u7BC7</b>",
  finVipBannerHeader: "\u{1F4B9} <b>\u7D93\u6FDF\u8CA1\u7D93 VIP \xB7 \u514D\u7246\u76F4\u8B80\u5F6D\u535A / WSJ / FT / \u8DEF\u900F\u5168\u6587</b>",
  finVipBannerPaywallLine: "<b>\u4ED8\u8CBB\u8CA1\u7D93</b>  \u9084\u6709 <b>+{count}</b> \u7BC7\u6DF1\u5EA6\u5831\u5C0E\uFF08\u8FD1 {hours}h\uFF09\n{breakdown}",
  finVipBannerExtrasLine: "<b>\u8CA1\u7D93\u5C08\u4EAB\u5305\u542B</b>\n\u5F6D\u535A/WSJ/FT/\u8DEF\u900F\u5168\u91CF\u5168\u6587 \xB7 \u5E02\u5834\u60C5\u7DD2\u8207\u52A0\u5BC6\u95DC\u806F\u4FE1\u865F \xB7 \u5168\u7403\u958B\u76E4\u5B9A\u6642\u901F\u905E \xB7 AI+\u8CA1\u7D93\u96D9\u6599 7 \u6298",
  finRealtimeVipOnlyNotice: "\u{1F512} <b>\u8CA1\u7D93\u5B9A\u6642\u5FEB\u5831\u8A73\u7D30\u5167\u5BB9\u70BA\u6703\u54E1\u5C08\u4EAB</b>\n\n\u983B\u9053\u5B9A\u6642\u63A8\u9001\u4E2D\u5F6D\u535A / WSJ / FT / \u8DEF\u900F\u7684\u5B8C\u6574\u6B63\u6587\u8207\u5E02\u5834\u5F71\u97FF\u4FE1\u865F\uFF0C\u50C5\u5C0D <b>\u7D93\u6FDF\u8CA1\u7D93 VIP</b> \u6216 <b>AI+\u8CA1\u7D93\u96D9\u6599 VIP\uFF087\u6298\uFF09</b> \u958B\u653E\u3002\n\n{vipBanner}\n\n\u{1F4A1} <i>\u63D0\u793A\uFF1A\u666E\u901A\u7528\u6236\u5B8C\u6210\u300C\u{1F4C5} \u6BCF\u65E5\u7C3D\u5230\u300D\u9818\u53D6 <b>+10 \u7A4D\u5206</b>\uFF082 \u5206/\u7BC7\uFF09\uFF0C\u5373\u53EF\u5728\u79C1\u804A\u89E3\u9396\u4ECA\u65E5\u7CBE\u9078\u4ED8\u8CBB\u8CA1\u7D93\u5831\u5C0E\uFF01</i>",
  finVipLockedArticleNotice: "\u{1F512} <b>\u7D93\u6FDF\u8CA1\u7D93 VIP \u5C08\u5C6C\u60C5\u5831</b>\n\n\u8A72\u7BC7\u64F4\u5C55\u8CA1\u7D93\u5831\u5C0E\u6B63\u6587\u50C5\u9650 <b>\u7D93\u6FDF\u8CA1\u7D93 VIP / \u96D9\u6599 VIP</b> \u514D\u7A4D\u5206\u76F4\u8B80\u3002\n\n{vipBanner}",
  freeStatusBadge: "\u{1F193} \u514D\u8CBB\u6703\u54E1 \xB7 \u{1FA99} \u4ECA\u65E5\u7A4D\u5206\u9918\u984D\uFF1A<b>{pointsLeft}/{dailyPoints}</b>\uFF08\u{1F48E} \u4ED8\u8CBB/\u8CA1\u7D93 2 \u5206 \xB7 \u26A1 \u5FEB\u8A0A 1 \u5206\uFF09",
  btnVip: "\u{1F451} \u958B\u901A VIP (USDT \u79D2\u751F\u6548)",
  btnLang: "\u{1F310} \u5207\u63DB\u8A9E\u8A00 / Language",
  btnChannelTranslate: "\u{1F310} \u4E00\u9375\u7FFB\u8B6F / Translate",
  btnGuide: "\u2753 \u4F7F\u7528\u6307\u5357",
  chooseLangTitle: "\u{1F310} <b>\u8ACB\u9078\u64C7\u4F60\u7684\u5C0D\u8A71\u8207\u95B1\u8B80\u8A9E\u8A00</b>\n<i>\u5207\u63DB\u5F8C\uFF0C\u9078\u55AE\u3001\u6BCF\u65E5\u63A8\u9001\u8207\u6587\u7AE0\u5716\u6587\u90FD\u5C07\u81EA\u52D5\u4F7F\u7528\u4F60\u7684\u8A9E\u8A00\u3002</i>",
  langUpdated: "\u2705 \u5DF2\u5C07\u8A9E\u8A00\u5207\u63DB\u70BA <b>{langName}</b>\uFF01",
  channelTranslateReady: "\u{1F310} <b>\u5DF2\u81EA\u52D5\u70BA\u60A8\u7FFB\u8B6F\u70BA {langName}\uFF08\u983B\u9053\u539F\u5E16 1:1 \u8B6F\u672C\uFF09</b>\n<i>\u9EDE\u64CA\u4E0B\u65B9\u4EFB\u610F\u6A19\u984C\u5373\u53EF\u89E3\u9396\u5168\u6587\uFF0C\u6216\u9EDE \u{1F310} \u5207\u63DB 15 \u7A2E\u8A9E\u8A00\u3002</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>\u983B\u9053\u5373\u6642\u8F49\u8B6F\u540C\u6B65\uFF08{langName}\uFF09</b>\n<i>\u672C\u983B\u9053\u6700\u65B0\u63A8\u64AD\u5DF2\u81EA\u52D5\u540C\u6B65\u7FFB\u8B6F\u9001\u9054\uFF1B\u9EDE\u64CA\u6A19\u984C\u89E3\u9396\u8A73\u60C5\uFF0C\u6216\u9EDE\u4E0B\u65B9\u6309\u9215\u96A8\u6642\u66AB\u505C\u3002</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>\u5DF2\u70BA\u60A8\u958B\u555F\u300C\u983B\u9053\u81EA\u52D5\u8F49\u8B6F\u300D\uFF1A\u5F8C\u7E8C\u672C\u983B\u9053\u5373\u6642\u5FEB\u8A0A\u8207\u65E9\u665A\u5831\u90FD\u6703\u81EA\u52D5\u7FFB\u8B6F\u70BA{langName}\u79C1\u8A0A\u767C\u9001\uFF0C\u7121\u9700\u6BCF\u6B21\u624B\u52D5\u9EDE\u64CA\u3002</i>",
  btnMirrorOn: "\u{1F514} \u81EA\u52D5\u8F49\u8B6F\uFF1A\u5DF2\u958B\u555F",
  btnMirrorOff: "\u{1F515} \u81EA\u52D5\u8F49\u8B6F\uFF1A\u5DF2\u95DC\u9589",
  mirrorToggleNoticeOn: "\u{1F514} \u5DF2\u958B\u555F\u983B\u9053\u81EA\u52D5\u8F49\u8B6F\uFF01\u5F8C\u7E8C\u672C\u983B\u9053\u6BCF\u5247\u65B0\u63A8\u64AD\u90FD\u6703\u81EA\u52D5\u7FFB\u8B6F\u79C1\u8A0A\u9001\u9054\u3002",
  mirrorToggleNoticeOff: "\u{1F515} \u5DF2\u66AB\u505C\u983B\u9053\u81EA\u52D5\u8F49\u8B6F\u3002\u9EDE\u983B\u9053 \u{1F310} \u6216\u518D\u6B21\u9EDE\u6B64\u6309\u9215\u5373\u53EF\u96A8\u6642\u6062\u5FA9\u3002",
  vipBannerHeader: "\u{1F451} <b>VIP \u5168\u91CF\u60C5\u5831 \xB7 \u514D\u649E\u4ED8\u8CBB\u7246\u76F4\u8B80</b>",
  vipBannerPaywallLine: "<b>\u4ED8\u8CBB\u6DF1\u5EA6</b>  \u9084\u6709 <b>+{count}</b> \u7BC7\u672A\u89E3\u9396\uFF08\u8FD1 {hours}h\uFF09\n{breakdown}",
  vipBannerExtrasLine: "<b>1 \u4EFD VIP \u540C\u6B65\u89E3\u9396</b>\n\u540C\u984C\u53BB\u91CD\u512A\u5148\u5FEB\u5831\uFF08\u652F\u63F4\u514D\u6253\u64FE\uFF09\xB7 \u77FD\u8C37\u5927 V X \u539F\u8072 \xB7 24h \u98C6\u5347\u5DE5\u5177\u8207\u514D\u8CBB\u5E73\u66FF \xB7 15 \u8A9E\u76F4\u8B80 \xB7 \u5168\u5EAB\u6AA2\u7D22",
  vipMenuTitle: "\u{1F451} <b>AI \u60C5\u5831\u96F7\u9054 VIP \xB7 1 \u4EFD\u8A02\u95B1\u66FF\u4EE3 $1,500+/\u5E74 \u4ED8\u8CBB\u5916\u5A92</b>\n\n<i>\u55AE\u5BB6\u5916\u5A92\u6708\u8CBB $35\u2013$75 \u4E14\u5145\u65A5\u975E AI \u566A\u97F3\uFF0C\u5728\u9019\u88E1 1 \u7AD9\u76F4\u8B80\uFF1A</i>\n\u2022 <b>39 \u5BB6\u9802\u7D1A\u4FE1\u6E90\u514D\u7246\u76F4\u8B80</b>\uFF1A\u5168\u91CF\u89E3\u9396\u5F6D\u535A\u793E\u3001WSJ\u3001FT\u3001\u7D10\u7D04\u6642\u5831\u3001Wired \u5B8C\u6574\u5716\u6587\u8207 5W1H \u6838\u5FC3\u8981\u9EDE\n\u2022 <b>100% AI \u5782\u76F4\u964D\u566A \xB7 \u540C\u984C\u4E0D\u5237\u5C4F</b>\uFF1A\u6B0A\u5A01\u5A92\u9AD4\u512A\u5148\u4E3B\u63A8\u3001\u540C\u4E8B\u4EF6\u81EA\u52D5\u53BB\u91CD\uFF0C\u652F\u63F4\u81EA\u8A02\u514D\u6253\u64FE\u8207\u6668\u9593\u5F59\u6574\n\u2022 <b>\u77FD\u8C37\u5927 V \u539F\u8072 + 24h \u5DE5\u5177\u5EAB</b>\uFF1AAltman/Karpathy/Musk \u7B49 X \u539F\u8072\u7CBE\u8B6F\u300124h \u98C6\u5347\u699C\u3001\u56B4\u9078\u514D\u8CBB\u5E73\u66FF\u8207 <code>/search</code>\n\u2022 <b>15 \u8A9E\u6BCD\u8A9E\u79D2\u61C2</b>\uFF1A\u544A\u5225\u82F1\u6587\u91D1\u878D\u9577\u96E3\u53E5\uFF0C10 \u79D2\u6293\u4F4F\u95DC\u9375\u6578\u64DA\u8207\u7522\u696D\u5F71\u97FF\n\n{foundingLine}\n{vipBanner}\n\n\u{1F4B3} <b>\u514D\u5BE6\u540D USDT / USDC \u93C8\u4E0A\u81EA\u52D5\u6838\u92B7</b>\uFF08\u96F6 KYC \xB7 Base \u624B\u7E8C\u8CBB &lt;$0.01 \xB7 \u5230\u5E33\u7D04 10 \u79D2\u958B\u901A\uFF09\uFF1A",
  vipLockedArticleNotice: "\u{1F512} <b>VIP \u5C08\u5C6C\u6DF1\u5EA6\u60C5\u5831</b>\n\n\u8A72\u7BC7\u9032\u968E\u6DF1\u5EA6\u5831\u5C0E\u6B63\u6587\u50C5\u9650 <b>VIP \u6703\u54E1</b>\u514D\u7A4D\u5206\u89E3\u9396\u95B1\u8B80\u3002\n\u666E\u901A\u7528\u6236\u6BCF\u65E5\u7C3D\u5230\u9818\u53D6 <b>+10 \u7A4D\u5206</b> \u5F8C\uFF0C\u53EF\u5728 <b>\u{1F4F0} \u4ECA\u65E5\u8CC7\u8A0A</b> \u6D88\u8017\u7A4D\u5206\u89E3\u9396\u4ECA\u65E5\u7CBE\u9078\uFF08\u{1F48E} 2 \u5206/\u7BC7 \xB7 \u26A1 1 \u5206/\u7BC7\uFF09\u3002\n\n{vipBanner}"
};
var RU = {
  kbCheckin: "\u{1F4C5} \u041E\u0442\u043C\u0435\u0442\u043A\u0430 (+10)",
  kbToday: "\u{1F4F0} \u041D\u043E\u0432\u043E\u0441\u0442\u0438 \u0418\u0418",
  kbPremium: "\u{1F48E} \u041F\u043B\u0430\u0442\u043D\u044B\u0435 \u0421\u041C\u0418",
  kbExtras: "\u{1F5E3}\uFE0F \u041B\u0438\u0434\u0435\u0440\u044B \u0438 \u0418\u0418",
  kbVip: "\u{1F451} VIP / \u0421\u0442\u0430\u0442\u0443\u0441",
  kbLang: "\u{1F310} \u042F\u0437\u044B\u043A",
  btnCheckin: "\u{1F4C5} \u041E\u0442\u043C\u0435\u0442\u043A\u0430 (+10 \u0431\u0430\u043B\u043B\u043E\u0432)",
  btnToday: "\u{1F916} \u0414\u0430\u0439\u0434\u0436\u0435\u0441\u0442 \u0418\u0418 (1-2\u0431)",
  btnVip: "\u{1F451} \u041E\u0442\u043A\u0440\u044B\u0442\u044C VIP (USDT)",
  btnLang: "\u{1F310} \u0421\u043C\u0435\u043D\u0438\u0442\u044C \u044F\u0437\u044B\u043A",
  btnChannelTranslate: "\u{1F310} \u041F\u0435\u0440\u0435\u0432\u043E\u0434 / Translate",
  btnGuide: "\u2753 \u0418\u043D\u0441\u0442\u0440\u0443\u043A\u0446\u0438\u044F",
  welcomeDm: "\u{1F44B} \u0414\u043E\u0431\u0440\u043E \u043F\u043E\u0436\u0430\u043B\u043E\u0432\u0430\u0442\u044C \u0432 <b>AI &amp; Macro Finance Radar</b>!\n\n\u2022 <b>\u0415\u0436\u0435\u0434\u043D\u0435\u0432\u043D\u0430\u044F \u043E\u0442\u043C\u0435\u0442\u043A\u0430 (+10 \u0431\u0430\u043B\u043B\u043E\u0432)</b>: \u043E\u0442\u043C\u0435\u0447\u0430\u0439\u0442\u0435\u0441\u044C \u0431\u0435\u0441\u043F\u043B\u0430\u0442\u043D\u043E \u043A\u0430\u0436\u0434\u044B\u0439 \u0434\u0435\u043D\u044C \u0438 \u043E\u0442\u043A\u0440\u044B\u0432\u0430\u0439\u0442\u0435 \u043F\u043E\u0434\u0431\u043E\u0440\u043A\u0438 \u0418\u0418 \u0438 \u0444\u0438\u043D\u0430\u043D\u0441\u043E\u0432 (\u{1F48E} \u043F\u043B\u0430\u0442\u043D\u044B\u0435 \u0421\u041C\u0418 <b>2 \u0431\u0430\u043B\u043B\u0430</b> \xB7 \u26A1 \u043D\u043E\u0432\u043E\u0441\u0442\u0438 \u0418\u0418 <b>1 \u0431\u0430\u043B\u043B</b>).\n\u2022 <b>VIP (USDT \u0431\u0435\u0437 KYC)</b>: \u0431\u0435\u0437\u043B\u0438\u043C\u0438\u0442\u043D\u044B\u0439 \u0434\u043E\u0441\u0442\u0443\u043F \u0431\u0435\u0437 \u0431\u0430\u043B\u043B\u043E\u0432 \u043A Bloomberg/WSJ/FT/Reuters, \u0441\u0432\u043E\u0434\u043A\u0430\u043C \u0418\u0418 \u0438 \u043A\u043E\u043C\u0431\u043E \u0441\u043E \u0441\u043A\u0438\u0434\u043A\u043E\u0439 30%.\n\n\u{1F447} \u041A\u043E\u043C\u0430\u043D\u0434\u044B \u0437\u0430\u043F\u043E\u043C\u0438\u043D\u0430\u0442\u044C \u043D\u0435 \u043D\u0443\u0436\u043D\u043E \u2014 \u043F\u043E\u043B\u044C\u0437\u0443\u0439\u0442\u0435\u0441\u044C \u043A\u043D\u043E\u043F\u043A\u0430\u043C\u0438 \u043D\u0438\u0436\u0435!",
  pinnedGroupPanel: "\u{1F4CC} <b>AI &amp; Macro Finance Radar \u2014 \u041D\u0430\u0432\u0438\u0433\u0430\u0446\u0438\u044F \u043F\u043E \u043A\u0430\u043D\u0430\u043B\u0443</b>\n<i>39+ \u0442\u043E\u043F-\u0421\u041C\u0418 (Bloomberg/WSJ/FT) \xB7 \u0418\u0418 \u0438 \u0433\u043B\u043E\u0431\u0430\u043B\u044C\u043D\u044B\u0435 \u0440\u044B\u043D\u043A\u0438 \u0431\u0435\u0437 \u0434\u0443\u0431\u043B\u0435\u0439 \xB7 USDT \u0431\u0435\u0437 KYC</i>",
  chooseLangTitle: "\u{1F310} <b>\u0412\u044B\u0431\u0435\u0440\u0438\u0442\u0435 \u0432\u0430\u0448 \u044F\u0437\u044B\u043A</b>",
  langUpdated: "\u2705 \u042F\u0437\u044B\u043A \u0438\u0437\u043C\u0435\u043D\u0451\u043D \u043D\u0430 <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>\u0422\u043E\u0447\u043D\u044B\u0439 \u043F\u0435\u0440\u0435\u0432\u043E\u0434 \u043F\u043E\u0441\u0442\u0430 \u043A\u0430\u043D\u0430\u043B\u0430 ({langName})</b>\n<i>\u041D\u0430\u0436\u043C\u0438\u0442\u0435 \u043D\u0430 \u043B\u044E\u0431\u043E\u0439 \u0437\u0430\u0433\u043E\u043B\u043E\u0432\u043E\u043A \u043D\u0438\u0436\u0435, \u0447\u0442\u043E\u0431\u044B \u043E\u0442\u043A\u0440\u044B\u0442\u044C \u043F\u043E\u043B\u043D\u044B\u0439 \u0442\u0435\u043A\u0441\u0442, \u0438\u043B\u0438 \u{1F310} \u0434\u043B\u044F \u0432\u044B\u0431\u043E\u0440\u0430 \u0438\u0437 15 \u044F\u0437\u044B\u043A\u043E\u0432.</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>\u0410\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434 \u043F\u043E\u0441\u0442\u0430 \u043A\u0430\u043D\u0430\u043B\u0430 ({langName})</b>\n<i>\u041D\u0430\u0436\u043C\u0438\u0442\u0435 \u043D\u0430 \u0437\u0430\u0433\u043E\u043B\u043E\u0432\u043E\u043A \u0434\u043B\u044F \u0447\u0442\u0435\u043D\u0438\u044F \u0438\u043B\u0438 \u{1F515} \u043D\u0438\u0436\u0435 \u0434\u043B\u044F \u043F\u0430\u0443\u0437\u044B \u0430\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434\u0430.</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>\u0410\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434 \u043A\u0430\u043D\u0430\u043B\u0430 \u0432\u043A\u043B\u044E\u0447\u0451\u043D \u2014 \u043D\u043E\u0432\u044B\u0435 \u043F\u043E\u0441\u0442\u044B \u0431\u0443\u0434\u0443\u0442 \u0430\u0432\u0442\u043E\u043C\u0430\u0442\u0438\u0447\u0435\u0441\u043A\u0438 \u043F\u0440\u0438\u0445\u043E\u0434\u0438\u0442\u044C \u043D\u0430 \u044F\u0437\u044B\u043A\u0435 {langName}.</i>",
  btnMirrorOn: "\u{1F514} \u0410\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434: \u0412\u041A\u041B",
  btnMirrorOff: "\u{1F515} \u0410\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434: \u0412\u042B\u041A\u041B",
  mirrorToggleNoticeOn: "\u{1F514} \u0410\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434 \u0432\u043A\u043B\u044E\u0447\u0451\u043D! \u041D\u043E\u0432\u044B\u0435 \u043F\u043E\u0441\u0442\u044B \u043A\u0430\u043D\u0430\u043B\u0430 \u0431\u0443\u0434\u0443\u0442 \u043F\u0440\u0438\u0445\u043E\u0434\u0438\u0442\u044C \u0430\u0432\u0442\u043E\u043C\u0430\u0442\u0438\u0447\u0435\u0441\u043A\u0438.",
  mirrorToggleNoticeOff: "\u{1F515} \u0410\u0432\u0442\u043E\u043F\u0435\u0440\u0435\u0432\u043E\u0434 \u043F\u0440\u0438\u043E\u0441\u0442\u0430\u043D\u043E\u0432\u043B\u0435\u043D. \u041D\u0430\u0436\u043C\u0438\u0442\u0435 \u{1F310} \u0432 \u043A\u0430\u043D\u0430\u043B\u0435 \u0434\u043B\u044F \u0432\u043E\u0437\u043E\u0431\u043D\u043E\u0432\u043B\u0435\u043D\u0438\u044F.",
  digestHeader: "\u{1F4E1} <b>AI &amp; FINANCE RADAR</b>  \xB7  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>\u{1F535} <b>\u0422\u0420\u0415\u041A \u0418\u0418 \u0418 \u0422\u0415\u0425\u041D\u041E\u041B\u041E\u0413\u0418\u0419</b>  \xB7  \u041C\u043E\u0434\u0435\u043B\u0438 \xB7 \u0427\u0438\u043F\u044B \xB7 \u041B\u0438\u0434\u0435\u0440\u044B \u0418\u0418</blockquote>",
  finDigestHeader: "\u{1F4C8} <b>[\u0413\u041B\u041E\u0411\u0410\u041B\u042C\u041D\u042B\u0415 \u0424\u0418\u041D\u0410\u041D\u0421\u042B]</b>  \xB7  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>\u{1F7E1} <b>\u041C\u0410\u041A\u0420\u041E\u042D\u041A\u041E\u041D\u041E\u041C\u0418\u041A\u0410 \u0418 \u0424\u0418\u041D\u0410\u041D\u0421\u042B</b>  \xB7  Bloomberg \xB7 WSJ \xB7 FT \xB7 Reuters\n\u{1F4B9} \u0421\u0442\u0430\u0432\u043A\u0438 \u0426\u0411 \xB7 \u0412\u0430\u043B\u044E\u0442\u044B \xB7 \u0421\u044B\u0440\u044C\u0451 \xB7 \u0420\u044B\u043D\u043A\u0438 \u0438 \u043A\u0440\u0438\u043F\u0442\u043E</blockquote>",
  sectionPremiumFree: "\u{1F48E} <b>\u041F\u041B\u0410\u0422\u041D\u0410\u042F \u041F\u0420\u0415\u0421\u0421\u0410</b>  <i>\u0411\u0435\u0441\u043F\u043B\u0430\u0442\u043D\u043E {n}/\u0434\u0435\u043D\u044C</i>",
  sectionStandardFree: "\u26A1 <b>\u0413\u041B\u0410\u0412\u041D\u041E\u0415 \u0412 \u0418\u0418</b>  <i>\u0411\u0435\u0441\u043F\u043B\u0430\u0442\u043D\u043E {n}/\u0434\u0435\u043D\u044C</i>",
  sectionFinanceFree: "\u{1F48E} <b>\u0424\u0418\u041D\u0410\u041D\u0421\u041E\u0412\u042B\u0419 \u041E\u0411\u0417\u041E\u0420</b>  <i>\u0411\u0435\u0441\u043F\u043B\u0430\u0442\u043D\u043E {n}/\u0434\u0435\u043D\u044C</i>",
  sectionFinanceAll: "\u{1F4F0} <b>\u0413\u043B\u0430\u0432\u043D\u043E\u0435 \u043D\u0430 \u0440\u044B\u043D\u043A\u0430\u0445 ({total})</b>  <i>\u0412\u0441\u0435 \u0437\u0430\u0433\u043E\u043B\u043E\u0432\u043A\u0438 \u0432\u0438\u0434\u043D\u044B \xB7 \u041F\u043E\u043B\u043D\u044B\u0439 \u0442\u0435\u043A\u0441\u0442 \u0434\u043B\u044F VIP</i>",
  sectionFinanceTop5: "\u{1F4F0} <b>\u0422\u043E\u043F-{visible} \u0433\u043B\u0430\u0432\u043D\u044B\u0445 \u043D\u043E\u0432\u043E\u0441\u0442\u0435\u0439 \u0440\u044B\u043D\u043A\u043E\u0432</b>  <i>(\u0438\u0437 {total} \xB7 \u0414\u0435\u0442\u0430\u043B\u0438 \u0434\u043B\u044F VIP)</i>",
  sectionFinanceMasked: "\u{1F512} <b>\u0415\u0449\u0451 {hidden} \u043E\u0442\u0447\u0451\u0442\u043E\u0432 Finance VIP</b>  <i>\u0417\u0430\u0433\u043E\u043B\u043E\u0432\u043A\u0438 \u043E\u0442\u043A\u0440\u044B\u0442\u044B \xB7 \u041F\u043E\u043B\u043D\u044B\u0439 \u0442\u0435\u043A\u0441\u0442 \u0434\u043B\u044F VIP</i>",
  sectionMaskedVip: "\u{1F512} <b>VIP \u0420\u0410\u0417\u0414\u0415\u041B</b>  <i>\u0417\u0430\u0433\u043E\u043B\u043E\u0432\u043A\u0438 \u043E\u0442\u043A\u0440\u044B\u0442\u044B \xB7 \u041D\u0430\u0436\u043C\u0438\u0442\u0435 \u0434\u043B\u044F \u0434\u043E\u0441\u0442\u0443\u043F\u0430</i>",
  flashCelebSection: "\u{1F5E3}\uFE0F <b>\u0418\u043D\u0441\u0430\u0439\u0442 \u043B\u0438\u0434\u0435\u0440\u0430 \u0418\u0418</b>  <i>1 \u0441\u0432\u0435\u0436\u0438\u0439 \u043F\u043E\u0441\u0442</i>",
  flashToolSection: "\u{1F6E0}\uFE0F <b>\u041D\u043E\u0432\u044B\u0439 \u0418\u0418-\u0438\u043D\u0441\u0442\u0440\u0443\u043C\u0435\u043D\u0442</b>  <i>1 \u043D\u043E\u0432\u0438\u043D\u043A\u0430</i>",
  flashMoreLockedTag: "<i>(\u0435\u0449\u0451 +{n} \u{1F512} VIP)</i>",
  vipBannerHeader: "\u{1F451} <b>\u041F\u043E\u043B\u043D\u044B\u0439 \u0434\u043E\u0441\u0442\u0443\u043F VIP</b>",
  vipBannerPaywallLine: "<b>\u041F\u043B\u0430\u0442\u043D\u044B\u0435 \u0421\u041C\u0418</b>  \u0435\u0449\u0451 <b>+{count}</b> \u0441\u0442\u0430\u0442\u0435\u0439 ({hours}\u0447)\n{breakdown}",
  vipBannerExtrasLine: "<b>\u0412\u043A\u043B\u044E\u0447\u0435\u043D\u043E \u0432 VIP</b>\n\u041F\u0440\u0438\u043E\u0440\u0438\u0442\u0435\u0442\u043D\u044B\u0435 \u0441\u0432\u043E\u0434\u043A\u0438 \u0418\u0418 \u0431\u0435\u0437 \u0434\u0443\u0431\u043B\u0435\u0439 \xB7 \u041B\u0438\u0434\u0435\u0440\u044B \u0418\u0418 \u0432 X \xB7 \u0422\u043E\u043F-\u0438\u043D\u0441\u0442\u0440\u0443\u043C\u0435\u043D\u0442\u044B 24\u0447 \xB7 \u041F\u0435\u0440\u0435\u0432\u043E\u0434 \u043D\u0430 15 \u044F\u0437\u044B\u043A\u043E\u0432 \xB7 \u041F\u043E\u0438\u0441\u043A \u043F\u043E \u0430\u0440\u0445\u0438\u0432\u0443",
  finVipBannerHeader: "\u{1F4B9} <b>Finance VIP \xB7 Bloomberg/WSJ/FT \u0431\u0435\u0437 \u043F\u0435\u0439\u0432\u043E\u043B\u043B\u043E\u0432</b>",
  finVipBannerPaywallLine: "<b>\u041F\u043B\u0430\u0442\u043D\u044B\u0435 \u0444\u0438\u043D\u0430\u043D\u0441\u044B</b>  \u0435\u0449\u0451 <b>+{count}</b> \u043E\u0442\u0447\u0451\u0442\u043E\u0432 ({hours}\u0447)\n{breakdown}",
  finVipBannerExtrasLine: "<b>\u0412\u043A\u043B\u044E\u0447\u0435\u043D\u043E \u0432 Finance VIP</b>\n\u041F\u043E\u043B\u043D\u044B\u0435 \u0441\u0442\u0430\u0442\u044C\u0438 Bloomberg \xB7 WSJ \xB7 FT \xB7 Reuters \xB7 \u0420\u044B\u043D\u043E\u0447\u043D\u044B\u0435 \u0441\u0438\u0433\u043D\u0430\u043B\u044B \xB7 \u0421\u043A\u0438\u0434\u043A\u0430 30% \u0432 \u043F\u0430\u043A\u0435\u0442\u0435 \u0418\u0418+\u0424\u0438\u043D\u0430\u043D\u0441\u044B (USDT \u0431\u0435\u0437 KYC)",
  btnFinanceToday: "\u{1F4B9} \u0424\u0438\u043D\u0430\u043D\u0441\u044B (2\u0431)",
  btnFinanceCheckin: "\u{1F4C5} \u041E\u0442\u043C\u0435\u0442\u043A\u0430: \u0424\u0438\u043D\u0430\u043D\u0441\u044B (+10)",
  btnFinanceVipDetail: "\u{1F451} Finance VIP",
  btnBundleSave: "\u{1F525} \u0414\u0443\u044D\u0442 -30%"
};
var ES = {
  kbCheckin: "\u{1F4C5} Check-in (+10)",
  kbToday: "\u{1F4F0} Noticias IA",
  kbPremium: "\u{1F48E} Prensa Pro",
  kbExtras: "\u{1F5E3}\uFE0F L\xEDderes / Tools",
  kbVip: "\u{1F451} VIP / Estado",
  kbLang: "\u{1F310} Idioma",
  btnCheckin: "\u{1F4C5} Check-in (+10 Cr\xE9ditos)",
  btnVip: "\u{1F451} Desbloquear VIP (USDT)",
  btnLang: "\u{1F310} Cambiar Idioma",
  btnChannelTranslate: "\u{1F310} Traducir / Translate",
  btnToday: "\u{1F916} Noticias IA (1-2pt)",
  btnFinanceToday: "\u{1F4B9} Finanzas (2pt)",
  btnFinanceCheckin: "\u{1F4C5} Check-in Finanzas (+10)",
  btnFinanceVipDetail: "\u{1F451} VIP Finanzas",
  btnBundleSave: "\u{1F525} D\xFAo -30%",
  chooseLangTitle: "\u{1F310} <b>Elige tu idioma preferido</b>",
  langUpdated: "\u2705 Idioma cambiado a <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>Traducci\xF3n 1:1 del canal ({langName})</b>\n<i>Toca cualquier titular abajo para leer el art\xEDculo completo, o \u{1F310} para elegir entre 15 idiomas.</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>Copia traducida autom\xE1tica ({langName})</b>\n<i>Toca cualquier titular para abrirlo o pulsa \u{1F515} abajo para pausar el autoenv\xEDo.</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>Auto-traducci\xF3n activada \u2014 los pr\xF3ximos env\xEDos del canal llegar\xE1n en {langName}.</i>",
  btnMirrorOn: "\u{1F514} Auto-traducci\xF3n: ON",
  btnMirrorOff: "\u{1F515} Auto-traducci\xF3n: OFF",
  mirrorToggleNoticeOn: "\u{1F514} \xA1Auto-traducci\xF3n activada! Recibir\xE1s los pr\xF3ximos env\xEDos en tu idioma.",
  mirrorToggleNoticeOff: "\u{1F515} Auto-traducci\xF3n pausada. Toca \u{1F310} en el canal para reanudarla.",
  digestHeader: "\u{1F4E1} <b>AI &amp; FINANCE RADAR</b>  \xB7  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>\u{1F535} <b>CANAL IA Y TECH</b>  \xB7  Modelos \xB7 Chips \xB7 L\xEDderes IA</blockquote>",
  finDigestHeader: "\u{1F4C8} <b>[FINANZAS GLOBALES]</b>  \xB7  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>\u{1F7E1} <b>MACROECONOM\xCDA Y FINANZAS</b>  \xB7  Bloomberg \xB7 WSJ \xB7 FT \xB7 Reuters\n\u{1F4B9} Bancos Centrales \xB7 Tipos \xB7 Divisas \xB7 Mercados y Cripto</blockquote>",
  sectionPremiumFree: "\u{1F48E} <b>PRENSA PREMIUM</b>  <i>Gratis {n}/d\xEDa</i>",
  sectionStandardFree: "\u26A1 <b>TITULARES DE IA</b>  <i>Gratis {n}/d\xEDa</i>",
  sectionFinanceFree: "\u{1F48E} <b>FINANZAS PRO</b>  <i>Gratis {n}/d\xEDa</i>",
  sectionFinanceAll: "\u{1F4F0} <b>Mercados ({total})</b>  <i>Todos visibles \xB7 An\xE1lisis completo solo VIP</i>",
  sectionFinanceTop5: "\u{1F4F0} <b>Top {visible} Noticias de Mercado</b>  <i>(de {total} \xB7 Solo VIP)</i>",
  sectionFinanceMasked: "\u{1F512} <b>+{hidden} Reportes VIP de Mercado</b>  <i>Titulares completos \xB7 Solo VIP</i>",
  sectionMaskedVip: "\u{1F512} <b>CONTENIDO VIP</b>  <i>Titulares completos \xB7 Toca para desbloquear</i>",
  flashCelebSection: "\u{1F5E3}\uFE0F <b>Opini\xF3n de L\xEDder IA</b>  <i>1 destacado</i>",
  flashToolSection: "\u{1F6E0}\uFE0F <b>Nueva Herramienta IA</b>  <i>1 novedad</i>",
  flashMoreLockedTag: "<i>(+{n} m\xE1s \u{1F512} VIP)</i>",
  vipBannerHeader: "\u{1F451} <b>Acceso Completo VIP</b>",
  vipBannerPaywallLine: "<b>Prensa Premium</b>  <b>+{count}</b> art\xEDculos m\xE1s ({hours}h)\n{breakdown}",
  vipBannerExtrasLine: "<b>Incluido en VIP</b>\nAlertas prioritarias sin duplicados \xB7 L\xEDderes IA en X \xB7 Herramientas 24h \xB7 Traducci\xF3n a 15 idiomas \xB7 Archivo",
  finVipBannerHeader: "\u{1F4B9} <b>Finance VIP \xB7 Bloomberg/WSJ/FT Sin Muros</b>",
  finVipBannerPaywallLine: "<b>Finanzas Pro</b>  <b>+{count}</b> reportes m\xE1s ({hours}h)\n{breakdown}",
  finVipBannerExtrasLine: "<b>Incluye Finance VIP</b>\nBloomberg \xB7 WSJ \xB7 FT \xB7 Reuters completos \xB7 Se\xF1ales macro \xB7 30% DTO paquete dual (USDT sin KYC)"
};
var JA = {
  kbCheckin: "\u{1F4C5} \u30C1\u30A7\u30C3\u30AF\u30A4\u30F3(+10)",
  kbToday: "\u{1F4F0} \u672C\u65E5\u306EAI",
  kbPremium: "\u{1F48E} \u6709\u6599\u30E1\u30C7\u30A3\u30A2",
  kbExtras: "\u{1F5E3}\uFE0F \u8B58\u8005\uFF06\u30C4\u30FC\u30EB",
  kbVip: "\u{1F451} VIP / \u72B6\u614B",
  kbLang: "\u{1F310} \u8A00\u8A9E\u5207\u66FF",
  btnCheckin: "\u{1F4C5} \u6BCE\u65E5\u30C1\u30A7\u30C3\u30AF\u30A4\u30F3 (+10pt)",
  btnVip: "\u{1F451} VIP\u767B\u9332 (USDT)",
  btnLang: "\u{1F310} \u8A00\u8A9E\u3092\u5207\u308A\u66FF\u3048\u308B",
  btnChannelTranslate: "\u{1F310} \u7FFB\u8A33 / Translate",
  btnToday: "\u{1F916} AI\u901F\u5831 (1-2pt)",
  btnFinanceToday: "\u{1F4B9} \u4E16\u754C\u91D1\u878D (2pt)",
  btnFinanceCheckin: "\u{1F4C5} \u91D1\u878D\u30C1\u30A7\u30C3\u30AF\u30A4\u30F3 (+10pt)",
  btnFinanceVipDetail: "\u{1F451} \u91D1\u878D VIP",
  btnBundleSave: "\u{1F525} \u30BB\u30C3\u30C8 30%OFF",
  chooseLangTitle: "\u{1F310} <b>\u8868\u793A\u30FB\u7FFB\u8A33\u8A00\u8A9E\u3092\u9078\u629E\u3057\u3066\u304F\u3060\u3055\u3044</b>",
  langUpdated: "\u2705 \u8A00\u8A9E\u3092 <b>{langName}</b> \u306B\u5909\u66F4\u3057\u307E\u3057\u305F\uFF01",
  channelTranslateReady: "\u{1F310} <b>\u30C1\u30E3\u30F3\u30CD\u30EB\u6295\u7A3F\u3092 {langName} \u306B1:1\u7FFB\u8A33\u3057\u307E\u3057\u305F</b>\n<i>\u4E0B\u306E\u898B\u51FA\u3057\u3092\u30BF\u30C3\u30D7\u3057\u3066\u5168\u6587\u3092\u8868\u793A\u3001\u307E\u305F\u306F \u{1F310} \u304B\u308915\u8A00\u8A9E\u3078\u5207\u66FF\u3067\u304D\u307E\u3059\u3002</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>\u30C1\u30E3\u30F3\u30CD\u30EB\u81EA\u52D5\u7FFB\u8A33\u30DF\u30E9\u30FC ({langName})</b>\n<i>\u898B\u51FA\u3057\u30BF\u30C3\u30D7\u3067\u5168\u6587\u3078\u3001\u4E0B\u306E \u{1F515} \u3067\u3044\u3064\u3067\u3082\u4E00\u6642\u505C\u6B62\u3067\u304D\u307E\u3059\u3002</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>\u81EA\u52D5\u7FFB\u8A33\u30DF\u30E9\u30FC\u304CON\u3067\u3059 \u2014 \u4ECA\u5F8C\u306E\u6295\u7A3F\u306F\u81EA\u52D5\u3067{langName}\u3067\u304A\u5C4A\u3051\u3057\u307E\u3059\u3002</i>",
  btnMirrorOn: "\u{1F514} \u81EA\u52D5\u7FFB\u8A33: ON",
  btnMirrorOff: "\u{1F515} \u81EA\u52D5\u7FFB\u8A33: OFF",
  mirrorToggleNoticeOn: "\u{1F514} \u81EA\u52D5\u7FFB\u8A33\u3092ON\u306B\u3057\u307E\u3057\u305F\uFF01\u4ECA\u5F8C\u306E\u30C1\u30E3\u30F3\u30CD\u30EB\u6295\u7A3F\u3092\u81EA\u52D5\u9001\u4FE1\u3057\u307E\u3059\u3002",
  mirrorToggleNoticeOff: "\u{1F515} \u81EA\u52D5\u7FFB\u8A33\u3092\u4E00\u6642\u505C\u6B62\u3057\u307E\u3057\u305F\u3002\u518D\u958B\u3059\u308B\u306B\u306F \u{1F310} \u3092\u62BC\u3057\u3066\u304F\u3060\u3055\u3044\u3002",
  digestHeader: "\u{1F4E1} <b>AI &amp; FINANCE RADAR</b>  \xB7  <code>{slotLabel}</code>",
  aiTrackQuote: "<blockquote>\u{1F535} <b>AI\u30C6\u30AF\u30CE\u30ED\u30B8\u30FC\u67A0</b>  \xB7  \u6700\u5148\u7AEFAI \xB7 \u534A\u5C0E\u4F53 \xB7 \u6709\u8B58\u8005\u52D5\u5411</blockquote>",
  finDigestHeader: "\u{1F4C8} <b>[\u30B0\u30ED\u30FC\u30D0\u30EB\u91D1\u878D\u30C7\u30B9\u30AF]</b>  \xB7  <code>{slotLabel}</code>",
  finTrackQuote: "<blockquote>\u{1F7E1} <b>\u30B0\u30ED\u30FC\u30D0\u30EB\u91D1\u878D\u30FB\u7D4C\u6E08\u67A0</b>  \xB7  Bloomberg \xB7 WSJ \xB7 FT \xB7 Reuters\n\u{1F4B9} \u4E2D\u592E\u9280\u884C\u30FB\u91D1\u5229 \xB7 \u70BA\u66FF\u30FB\u30B3\u30E2\u30C7\u30A3\u30C6\u30A3\u30FB\u682A\u5F0F\u3068\u6697\u53F7\u8CC7\u7523</blockquote>",
  sectionPremiumFree: "\u{1F48E} <b>\u6709\u6599\u30E1\u30C7\u30A3\u30A2\u6DF1\u6398\u308A</b>  <i>\u7121\u6599 {n}\u672C/\u65E5</i>",
  sectionStandardFree: "\u26A1 <b>\u4E3B\u8981AI\u30CB\u30E5\u30FC\u30B9</b>  <i>\u7121\u6599 {n}\u672C/\u65E5</i>",
  sectionFinanceFree: "\u{1F48E} <b>\u53B3\u9078\u6709\u6599\u91D1\u878D\u30CB\u30E5\u30FC\u30B9</b>  <i>\u7121\u6599 {n}\u672C/\u65E5</i>",
  sectionFinanceAll: "\u{1F4F0} <b>\u30DE\u30FC\u30B1\u30C3\u30C8\u901F\u5831 ({total}\u672C)</b>  <i>\u5168\u30BF\u30A4\u30C8\u30EB\u516C\u958B \xB7 \u672C\u6587\u306FVIP\u9650\u5B9A</i>",
  sectionFinanceTop5: "\u{1F4F0} <b>\u30C8\u30C3\u30D7 {visible} \u5E02\u5834\u30CB\u30E5\u30FC\u30B9</b>  <i>(\u5168{total}\u672C \xB7 \u8A73\u7D30\u306FVIP\u9650\u5B9A)</i>",
  sectionFinanceMasked: "\u{1F512} <b>\u3055\u3089\u306B {hidden} \u672C\u306E VIP \u91D1\u878D\u8A18\u4E8B</b>  <i>\u30BF\u30A4\u30C8\u30EB\u5168\u516C\u958B \xB7 \u672C\u6587\u306FVIP\u9650\u5B9A</i>",
  sectionMaskedVip: "\u{1F512} <b>VIP \u9650\u5B9A\u8A18\u4E8B</b>  <i>\u30BF\u30A4\u30C8\u30EB\u5168\u516C\u958B \xB7 \u30BF\u30C3\u30D7\u3067\u30ED\u30C3\u30AF\u89E3\u9664</i>",
  flashCelebSection: "\u{1F5E3}\uFE0F <b>AI\u30EA\u30FC\u30C0\u30FC\u6CE8\u76EE\u6295\u7A3F</b>  <i>\u6700\u65B01\u4EF6</i>",
  flashToolSection: "\u{1F6E0}\uFE0F <b>\u6700\u65B0AI\u30C4\u30FC\u30EB</b>  <i>\u6700\u65B01\u4EF6</i>",
  flashMoreLockedTag: "<i>(\u4ED6 +{n}\u4EF6 \u{1F512} VIP\u9650\u5B9A)</i>",
  vipBannerHeader: "\u{1F451} <b>VIP \u30D5\u30EB\u30A2\u30AF\u30BB\u30B9\u89E3\u653E</b>",
  vipBannerPaywallLine: "<b>\u6709\u6599\u30E1\u30C7\u30A3\u30A2\u6DF1\u6398\u308A</b>  \u6B8B\u308A <b>+{count}</b> \u672C\uFF08{hours}h\uFF09\n{breakdown}",
  vipBannerExtrasLine: "<b>VIP\u7279\u5178</b>\n\u91CD\u8907\u306A\u3057\u512A\u5148\u901F\u5831 \xB7 \u30B7\u30EA\u30B3\u30F3\u30D0\u30EC\u30FCX\u6295\u7A3F \xB7 24h\u6025\u4E0A\u6607\u30C4\u30FC\u30EB \xB7 15\u8A00\u8A9E\u7FFB\u8A33 \xB7 \u5168\u6587\u691C\u7D22",
  finVipBannerHeader: "\u{1F4B9} <b>\u91D1\u878DVIP \xB7 Bloomberg/WSJ/FT\u5168\u6587</b>",
  finVipBannerPaywallLine: "<b>\u6709\u6599\u91D1\u878D\u30EC\u30DD\u30FC\u30C8</b>  \u6B8B\u308A <b>+{count}</b> \u672C\uFF08{hours}h\uFF09\n{breakdown}",
  finVipBannerExtrasLine: "<b>\u91D1\u878DVIP\u7279\u5178</b>\nBloomberg\u30FBWSJ\u30FBFT\u30FBReuters\u5168\u6587 \xB7 \u30DE\u30AF\u30ED\u5F71\u97FF\u30B7\u30B0\u30CA\u30EB \xB7 AI+\u91D1\u878D\u30BB\u30C3\u30C830%OFF\uFF08KYC\u4E0D\u8981USDT\uFF09"
};
var KO = {
  kbCheckin: "\u{1F4C5} \uCD9C\uC11D (+10pt)",
  kbToday: "\u{1F4F0} \uC624\uB298\uC758 AI",
  kbPremium: "\u{1F48E} \uC720\uB8CC \uB9E4\uCCB4",
  kbExtras: "\u{1F5E3}\uFE0F \uB9AC\uB354 & \uB3C4\uAD6C",
  kbVip: "\u{1F451} VIP / \uC0C1\uD0DC",
  kbLang: "\u{1F310} \uC5B8\uC5B4 \uBCC0\uACBD",
  btnCheckin: "\u{1F4C5} \uCD9C\uC11D\uCCB4\uD06C (+10 \uD3EC\uC778\uD2B8)",
  btnVip: "\u{1F451} VIP \uC5C5\uADF8\uB808\uC774\uB4DC (USDT)",
  btnLang: "\u{1F310} \uC5B8\uC5B4 \uBCC0\uACBD",
  btnChannelTranslate: "\u{1F310} \uBC88\uC5ED / Translate",
  btnToday: "\u{1F916} AI \uB274\uC2A4 (1-2pt)",
  btnFinanceToday: "\u{1F4B9} \uAE00\uB85C\uBC8C \uAE08\uC735 (2pt)",
  btnFinanceCheckin: "\u{1F4C5} \uAE08\uC735 \uCD9C\uC11D (+10pt)",
  chooseLangTitle: "\u{1F310} <b>\uC0AC\uC6A9\uD560 \uC5B8\uC5B4\uB97C \uC120\uD0DD\uD558\uC138\uC694</b>",
  langUpdated: "\u2705 \uC5B8\uC5B4\uAC00 <b>{langName}</b>(\uC73C)\uB85C \uBCC0\uACBD\uB418\uC5C8\uC2B5\uB2C8\uB2E4!",
  channelTranslateReady: "\u{1F310} <b>\uCC44\uB110 \uAC8C\uC2DC\uBB3C\uC744 {langName}\uB85C 1:1 \uBC88\uC5ED\uD588\uC2B5\uB2C8\uB2E4</b>\n<i>\uC544\uB798 \uC81C\uBAA9\uC744 \uB20C\uB7EC \uC804\uCCB4 \uAE30\uC0AC\uB97C \uD655\uC778\uD558\uAC70\uB098 \u{1F310} \uC5D0\uC11C 15\uAC1C \uC5B8\uC5B4\uB85C \uC804\uD658\uD558\uC138\uC694.</i>",
  mirrorAutoPushHeader: "\u{1F514} <b>\uCC44\uB110 \uC790\uB3D9 \uBC88\uC5ED \uBBF8\uB7EC ({langName})</b>\n<i>\uC81C\uBAA9\uC744 \uB20C\uB7EC \uC5F4\uAC70\uB098 \uC544\uB798 \u{1F515} \uBC84\uD2BC\uC73C\uB85C \uC5B8\uC81C\uB4E0 \uC77C\uC2DC\uC911\uC9C0\uD560 \uC218 \uC788\uC2B5\uB2C8\uB2E4.</i>",
  mirrorAutoEnabledLine: "\u{1F514} <i>\uCC44\uB110 \uC790\uB3D9 \uBC88\uC5ED\uC774 \uCF1C\uC84C\uC2B5\uB2C8\uB2E4 \u2014 \uC55E\uC73C\uB85C \uAC8C\uC2DC\uBB3C\uC774 {langName}\uB85C \uC790\uB3D9 \uC804\uC1A1\uB429\uB2C8\uB2E4.</i>",
  btnMirrorOn: "\u{1F514} \uC790\uB3D9 \uBC88\uC5ED: ON",
  btnMirrorOff: "\u{1F515} \uC790\uB3D9 \uBC88\uC5ED: OFF",
  mirrorToggleNoticeOn: "\u{1F514} \uCC44\uB110 \uC790\uB3D9 \uBC88\uC5ED\uC774 \uCF1C\uC84C\uC2B5\uB2C8\uB2E4! \uC55E\uC73C\uB85C \uC0C8 \uC18C\uC2DD\uC744 \uC790\uB3D9 \uC804\uB2EC\uD569\uB2C8\uB2E4.",
  mirrorToggleNoticeOff: "\u{1F515} \uCC44\uB110 \uC790\uB3D9 \uBC88\uC5ED\uC774 \uC77C\uC2DC\uC911\uC9C0\uB418\uC5C8\uC2B5\uB2C8\uB2E4. \uCC44\uB110\uC758 \u{1F310} \uBC84\uD2BC\uC73C\uB85C \uB2E4\uC2DC \uCF24 \uC218 \uC788\uC2B5\uB2C8\uB2E4.",
  digestHeader: "\u{1F4E1} <b>AI &amp; FINANCE RADAR</b>  \xB7  <code>{slotLabel}</code>",
  sectionPremiumFree: "\u{1F48E} <b>\uC720\uB8CC \uB9E4\uCCB4 \uC2EC\uCE35</b>  <i>\uBB34\uB8CC {n}\uAC74/\uC77C</i>",
  sectionStandardFree: "\u26A1 <b>\uD575\uC2EC AI \uB274\uC2A4</b>  <i>\uBB34\uB8CC {n}\uAC74/\uC77C</i>",
  sectionMaskedVip: "\u{1F512} <b>VIP \uC804\uC6A9 \uB9AC\uD3EC\uD2B8</b>  <i>\uC7A0\uAE08 \uD574\uC81C\uD558\uAE30</i>",
  vipBannerHeader: "\u{1F451} <b>VIP \uC804\uCCB4 \uC778\uD154\uB9AC\uC804\uC2A4 \uC7A0\uAE08 \uD574\uC81C</b>",
  vipBannerPaywallLine: "<b>\uC720\uB8CC \uB9E4\uCCB4 \uC2EC\uCE35</b>  <b>+{count}</b>\uAC74 \uCD94\uAC00 \uC7A0\uAE40 ({hours}h)\n{breakdown}"
};
var PT = {
  kbCheckin: "\u{1F4C5} Check-in (+10)",
  kbToday: "\u{1F4F0} IA Hoje",
  kbVip: "\u{1F451} VIP / Status",
  kbLang: "\u{1F310} Idioma",
  btnCheckin: "\u{1F4C5} Check-in (+10 Cr\xE9ditos)",
  btnVip: "\u{1F451} Assinar VIP (USDT)",
  chooseLangTitle: "\u{1F310} <b>Escolha seu idioma</b>",
  langUpdated: "\u2705 Idioma alterado para <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>Tradu\xE7\xE3o 1:1 do canal ({langName})</b>\n<i>Toque em qualquer manchete abaixo para ler o artigo completo, ou \u{1F310} para trocar entre 15 idiomas.</i>"
};
var FR = {
  kbCheckin: "\u{1F4C5} Check-in (+10)",
  kbToday: "\u{1F4F0} Actus IA",
  kbVip: "\u{1F451} VIP / Statut",
  kbLang: "\u{1F310} Langue",
  btnCheckin: "\u{1F4C5} Check-in (+10 Cr\xE9dits)",
  btnVip: "\u{1F451} Passer VIP (USDT)",
  chooseLangTitle: "\u{1F310} <b>Choisissez votre langue</b>",
  langUpdated: "\u2705 Langue chang\xE9e en <b>{langName}</b> !",
  channelTranslateReady: "\u{1F310} <b>Traduction 1:1 du canal ({langName})</b>\n<i>Appuyez sur un titre ci-dessous pour lire l'article complet, ou \u{1F310} pour changer de langue.</i>"
};
var DE = {
  kbCheckin: "\u{1F4C5} Check-in (+10)",
  kbToday: "\u{1F4F0} KI Heute",
  kbVip: "\u{1F451} VIP / Status",
  kbLang: "\u{1F310} Sprache",
  btnCheckin: "\u{1F4C5} Check-in (+10 Punkte)",
  btnVip: "\u{1F451} VIP freischalten (USDT)",
  chooseLangTitle: "\u{1F310} <b>Sprache ausw\xE4hlen</b>",
  langUpdated: "\u2705 Sprache ge\xE4ndert zu <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>1:1-\xDCbersetzung des Kanalbeitrags ({langName})</b>\n<i>Tippen Sie unten auf eine Schlagzeile f\xFCr den Volltext, oder \u{1F310} f\xFCr 15 Sprachen.</i>"
};
var AR = {
  kbCheckin: "\u{1F4C5} \u062A\u0633\u062C\u064A\u0644 (+10)",
  kbToday: "\u{1F4F0} \u0623\u062E\u0628\u0627\u0631 \u0627\u0644\u064A\u0648\u0645",
  kbVip: "\u{1F451} \u0639\u0636\u0648\u064A\u0629 VIP",
  kbLang: "\u{1F310} \u0627\u0644\u0644\u063A\u0629",
  btnCheckin: "\u{1F4C5} \u062A\u0633\u062C\u064A\u0644 \u064A\u0648\u0645\u064A (+10 \u0646\u0642\u0627\u0637)",
  btnVip: "\u{1F451} \u062A\u0641\u0639\u064A\u0644 VIP (USDT)",
  chooseLangTitle: "\u{1F310} <b>\u0627\u062E\u062A\u0631 \u0644\u063A\u062A\u0643 \u0627\u0644\u0645\u0641\u0636\u0644\u0629</b>",
  langUpdated: "\u2705 \u062A\u0645 \u062A\u063A\u064A\u064A\u0631 \u0627\u0644\u0644\u063A\u0629 \u0625\u0644\u0649 <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>\u062A\u0631\u062C\u0645\u0629 1:1 \u0644\u0645\u0646\u0634\u0648\u0631 \u0627\u0644\u0642\u0646\u0627\u0629 ({langName})</b>\n<i>\u0627\u0636\u063A\u0637 \u0639\u0644\u0649 \u0623\u064A \u0639\u0646\u0648\u0627\u0646 \u0623\u062F\u0646\u0627\u0647 \u0644\u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u062A\u0642\u0631\u064A\u0631 \u0627\u0644\u0643\u0627\u0645\u0644\u060C \u0623\u0648 \u{1F310} \u0644\u062A\u0628\u062F\u064A\u0644 \u0627\u0644\u0644\u063A\u0629.</i>"
};
var FA = {
  kbCheckin: "\u{1F4C5} \u062D\u0636\u0648\u0631 (+10)",
  kbToday: "\u{1F4F0} \u0627\u062E\u0628\u0627\u0631 \u0627\u0645\u0631\u0648\u0632",
  kbVip: "\u{1F451} \u0639\u0636\u0648\u06CC\u062A VIP",
  kbLang: "\u{1F310} \u0632\u0628\u0627\u0646",
  btnCheckin: "\u{1F4C5} \u062D\u0636\u0648\u0631 \u0631\u0648\u0632\u0627\u0646\u0647 (+10 \u0627\u0645\u062A\u06CC\u0627\u0632)",
  btnVip: "\u{1F451} \u0627\u0631\u062A\u0642\u0627 \u0628\u0647 VIP (USDT)",
  chooseLangTitle: "\u{1F310} <b>\u0632\u0628\u0627\u0646 \u0645\u0648\u0631\u062F \u0646\u0638\u0631 \u062E\u0648\u062F \u0631\u0627 \u0627\u0646\u062A\u062E\u0627\u0628 \u06A9\u0646\u06CC\u062F</b>",
  langUpdated: "\u2705 \u0632\u0628\u0627\u0646 \u0628\u0647 <b>{langName}</b> \u062A\u063A\u06CC\u06CC\u0631 \u06CC\u0627\u0641\u062A!",
  channelTranslateReady: "\u{1F310} <b>\u062A\u0631\u062C\u0645\u0647 \u06F1:\u06F1 \u067E\u0633\u062A \u06A9\u0627\u0646\u0627\u0644 ({langName})</b>\n<i>\u0628\u0631\u0627\u06CC \u062E\u0648\u0627\u0646\u062F\u0646 \u0645\u062A\u0646 \u06A9\u0627\u0645\u0644 \u0631\u0648\u06CC \u0647\u0631 \u062A\u06CC\u062A\u0631 \u0628\u0632\u0646\u06CC\u062F \u06CC\u0627 \u0627\u0632 \u{1F310} \u0632\u0628\u0627\u0646 \u0631\u0627 \u062A\u063A\u06CC\u06CC\u0631 \u062F\u0647\u06CC\u062F.</i>"
};
var TR = {
  kbCheckin: "\u{1F4C5} Giri\u015F (+10)",
  kbToday: "\u{1F4F0} Bug\xFCn AI",
  kbVip: "\u{1F451} VIP / Durum",
  kbLang: "\u{1F310} Dil",
  btnCheckin: "\u{1F4C5} G\xFCnl\xFCk Giri\u015F (+10 Puan)",
  btnVip: "\u{1F451} VIP A\xE7 (USDT)",
  chooseLangTitle: "\u{1F310} <b>Tercih etti\u011Finiz dili se\xE7in</b>",
  langUpdated: "\u2705 Dil <b>{langName}</b> olarak g\xFCncellendi!",
  channelTranslateReady: "\u{1F310} <b>Kanal g\xF6nderisinin 1:1 \xE7evirisi ({langName})</b>\n<i>Tam metin i\xE7in a\u015Fa\u011F\u0131daki ba\u015Fl\u0131klara veya dil i\xE7in \u{1F310} simgesine dokunun.</i>"
};
var ID = {
  kbCheckin: "\u{1F4C5} Check-in (+10)",
  kbToday: "\u{1F4F0} Berita AI",
  kbVip: "\u{1F451} VIP / Status",
  kbLang: "\u{1F310} Bahasa",
  btnCheckin: "\u{1F4C5} Check-in (+10 Poin)",
  btnVip: "\u{1F451} Upgrade VIP (USDT)",
  chooseLangTitle: "\u{1F310} <b>Pilih bahasa Anda</b>",
  langUpdated: "\u2705 Bahasa diubah ke <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>Terjemahan 1:1 postingan kanal ({langName})</b>\n<i>Ketuk judul di bawah untuk baca lengkap, atau \u{1F310} untuk ganti bahasa.</i>"
};
var VI = {
  kbCheckin: "\u{1F4C5} \u0110i\u1EC3m danh (+10)",
  kbToday: "\u{1F4F0} Tin AI",
  kbVip: "\u{1F451} VIP / Tr\u1EA1ng th\xE1i",
  kbLang: "\u{1F310} Ng\xF4n ng\u1EEF",
  btnCheckin: "\u{1F4C5} \u0110i\u1EC3m danh (+10 \u0110i\u1EC3m)",
  btnVip: "\u{1F451} N\xE2ng c\u1EA5p VIP (USDT)",
  chooseLangTitle: "\u{1F310} <b>Ch\u1ECDn ng\xF4n ng\u1EEF c\u1EE7a b\u1EA1n</b>",
  langUpdated: "\u2705 \u0110\xE3 chuy\u1EC3n ng\xF4n ng\u1EEF sang <b>{langName}</b>!",
  channelTranslateReady: "\u{1F310} <b>B\u1EA3n d\u1ECBch 1:1 t\u1EEB k\xEAnh ({langName})</b>\n<i>Ch\u1EA1m v\xE0o ti\xEAu \u0111\u1EC1 b\xEAn d\u01B0\u1EDBi \u0111\u1EC3 xem to\xE0n v\u0103n, ho\u1EB7c \u{1F310} \u0111\u1EC3 \u0111\u1ED5i ng\xF4n ng\u1EEF.</i>"
};
var DICTIONARIES = {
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
  vi: VI
};
function t(lang, key, vars = {}) {
  const dict = DICTIONARIES[lang] || EN;
  let str = dict[key] !== void 0 ? dict[key] : EN[key] || key;
  for (const [k, v] of Object.entries(vars)) {
    str = str.replaceAll(`{${k}}`, String(v ?? ""));
  }
  return str;
}
__name(t, "t");
function getLangMeta(lang) {
  return SUPPORTED_LANGS.find((l) => l.code === lang) || SUPPORTED_LANGS[0];
}
__name(getLangMeta, "getLangMeta");
var KB_KEY_TO_ACTION = {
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
  kbLang: "lang"
};
var KB_LABEL_MAP = /* @__PURE__ */ new Map([
  ["\u{1F4F0} Today's AI", "today"],
  ["\u{1F4F0} \u4ECA\u65E5\u8D44\u8BAF", "today"],
  ["\u{1F4F0} \u4ECA\u65E5\u8CC7\u8A0A", "today"],
  ["\u{1F451} VIP / Status", "vip"],
  ["\u{1F451} VIP / \u72B6\u6001", "vip"],
  ["\u{1F451} VIP / \u72C0\u614B", "vip"],
  ["\u{1F5E3}\uFE0F \u5927V\u4E0E\u5DE5\u5177", "tools"],
  ["\u{1F5E3}\uFE0F Leaders & Tools", "tools"],
  ["\u{1F525} \u98D9\u5347\u5DE5\u5177 & \u5927V", "tools"],
  ["\u{1F525} 24h Tools & Leaders", "tools"],
  ["\u{1F525} 24h \u98D9\u5347\u699C & \u5927V", "tools"],
  ["\u{1F525} 24h Surging & Leaders", "tools"],
  ["\u{1F4B0} \u5B9E\u6218\u4E0E\u641E\u94B1\u6A21\u677F", "freebies"],
  ["\u{1F4B0} AI Playbooks", "freebies"],
  // Legacy persistent keyboard aliases preserved for existing user chats
  ["\u{1F4C5} Daily Check-in", "checkin"],
  ["\u{1F4C5} \u6BCF\u65E5\u7B7E\u5230", "checkin"],
  ["\u{1F4C5} \u6BCF\u65E5\u7C3D\u5230", "checkin"],
  ["\u{1F4C5} \u041E\u0442\u043C\u0435\u0442\u043A\u0430 \u0434\u043D\u044F", "checkin"],
  ["\u{1F4C5} Check-in", "checkin"],
  ["\u{1F4C5} \u6BCE\u65E5\u30C1\u30A7\u30C3\u30AF\u30A4\u30F3", "checkin"],
  ["\u{1F4C5} \uCD9C\uC11D \uCCB4\uD06C", "checkin"],
  ["\u{1F4C5} \u062A\u0633\u062C\u064A\u0644 \u064A\u0648\u0645\u064A", "checkin"],
  ["\u{1F4C5} \u062D\u0636\u0648\u0631 \u0631\u0648\u0632\u0627\u0646\u0647", "checkin"],
  ["\u{1F4C5} G\xFCnl\xFCk Giri\u015F", "checkin"],
  ["\u{1F4C5} Check-in Harian", "checkin"],
  ["\u{1F4C5} \u0110i\u1EC3m danh", "checkin"],
  ["\u{1F4F0} Today 2+5", "today"],
  ["\u{1F4F0} \u0421\u0435\u0433\u043E\u0434\u043D\u044F 2+5", "today"],
  ["\u{1F4F0} Hoy 2+5", "today"],
  ["\u{1F4F0} \u672C\u65E5\u306E2+5", "today"],
  ["\u{1F4F0} \uC624\uB298 2+5", "today"],
  ["\u{1F4F0} Hoje 2+5", "today"],
  ["\u{1F4F0} Aujourd'hui 2+5", "today"],
  ["\u{1F4F0} Heute 2+5", "today"],
  ["\u{1F4F0} \u0623\u062E\u0628\u0627\u0631 \u0627\u0644\u064A\u0648\u0645 2+5", "today"],
  ["\u{1F4F0} \u0627\u062E\u0628\u0627\u0631 \u0627\u0645\u0631\u0648\u0632 2+5", "today"],
  ["\u{1F4F0} Bug\xFCn 2+5", "today"],
  ["\u{1F4F0} Hari Ini 2+5", "today"],
  ["\u{1F4F0} H\xF4m nay 2+5", "today"]
]);
for (const dict of Object.values(DICTIONARIES)) {
  for (const [key, action] of Object.entries(KB_KEY_TO_ACTION)) {
    if (dict[key]) {
      KB_LABEL_MAP.set(dict[key], action);
    }
  }
}
function matchKeyboardAction(text = "") {
  return KB_LABEL_MAP.get(String(text || "").trim()) || null;
}
__name(matchKeyboardAction, "matchKeyboardAction");
function buildPersistentKeyboard(lang, trackMode = "ai") {
  const isFin = trackMode === "finance";
  return {
    keyboard: isFin ? [
      [{ text: t(lang, "kbFinance") }, { text: t(lang, "kbFinLib") }],
      [{ text: t(lang, "kbCheckin") }, { text: t(lang, "kbVip") }],
      [{ text: t(lang, "kbToday") }, { text: t(lang, "kbAiLib") }]
    ] : [
      [{ text: t(lang, "kbToday") }, { text: t(lang, "kbFinance") }],
      [{ text: t(lang, "kbAiLib") }, { text: t(lang, "kbFinLib") }],
      [{ text: t(lang, "kbCheckin") }, { text: t(lang, "kbVip") }]
    ],
    resize_keyboard: true,
    is_persistent: true
  };
}
__name(buildPersistentKeyboard, "buildPersistentKeyboard");
function buildLanguageInlineKeyboard(isGroup = false) {
  const rows = [];
  for (let i = 0; i < SUPPORTED_LANGS.length; i += 3) {
    const chunk = SUPPORTED_LANGS.slice(i, i + 3);
    rows.push(
      chunk.map((item) => ({
        text: item.label,
        callback_data: `${isGroup ? "glang" : "lang"}:${item.code}`
      }))
    );
  }
  return { inline_keyboard: rows };
}
__name(buildLanguageInlineKeyboard, "buildLanguageInlineKeyboard");
var LOCALIZED_COMMANDS = {
  "": [
    { command: "checkin", description: "\u{1F4C5} Daily Check-in (+10 Free Credits)" },
    { command: "today", description: "\u{1F916} Today's AI Briefing (1-2 pts/art)" },
    { command: "finance", description: "\u{1F4B9} Macro Finance Desk (2 pts/art)" },
    { command: "ai_lib", description: "\u{1F4DA} AI News Library (Full Archive)" },
    { command: "fin_lib", description: "\u{1F3DB}\uFE0F Finance Library (Full Archive)" },
    { command: "vip", description: "\u{1F451} AI / Finance / Dual 30% OFF VIP" },
    { command: "lang", description: "\u{1F310} Switch Language (15 Languages)" },
    { command: "help", description: "\u2753 Quick Guide" }
  ],
  zh: [
    { command: "checkin", description: "\u{1F4C5} \u6BCF\u65E5\u7B7E\u5230\u9886 +10 \u79EF\u5206" },
    { command: "today", description: "\u{1F916} \u4ECA\u65E5 AI \u7CBE\u9009 (1-2\u79EF\u5206/\u7BC7)" },
    { command: "finance", description: "\u{1F4B9} \u4ECA\u65E5\u7ECF\u6D4E\u8D22\u7ECF (2\u79EF\u5206/\u7BC7)" },
    { command: "ai_lib", description: "\u{1F4DA} AI \u8D44\u8BAF\u5E93\uFF08\u5168\u5E93\u7FFB\u9605/\u540C\u9898\u591A\u6E90\uFF09" },
    { command: "fin_lib", description: "\u{1F3DB}\uFE0F \u8D22\u7ECF\u8D44\u8BAF\u5E93\uFF08\u5168\u5E93\u7FFB\u9605/\u540C\u9898\u591A\u6E90\uFF09" },
    { command: "vip", description: "\u{1F451} AI / \u8D22\u7ECF / \u53CC\u65997\u6298 VIP" },
    { command: "lang", description: "\u{1F310} \u5207\u6362\u8BED\u8A00 (\u5168\u740315\u8BED\u79CD)" },
    { command: "help", description: "\u2753 \u96F6\u53E3\u4EE4\u4F7F\u7528\u6307\u5357" }
  ],
  ru: [
    { command: "checkin", description: "\u{1F4C5} \u0415\u0436\u0435\u0434\u043D\u0435\u0432\u043D\u0430\u044F \u043E\u0442\u043C\u0435\u0442\u043A\u0430 (+10 \u0431\u0430\u043B\u043B\u043E\u0432)" },
    { command: "today", description: "\u{1F4F0} \u0413\u043B\u0430\u0432\u043D\u044B\u0435 \u043D\u043E\u0432\u043E\u0441\u0442\u0438 \u0418\u0418 (1-2\u0431)" },
    { command: "finance", description: "\u{1F4B9} \u0413\u043B\u043E\u0431\u0430\u043B\u044C\u043D\u044B\u0435 \u0444\u0438\u043D\u0430\u043D\u0441\u044B (2\u0431)" },
    { command: "vip", description: "\u{1F451} VIP \u043F\u043E\u0434\u043F\u0438\u0441\u043A\u0430 (USDT)" },
    { command: "lang", description: "\u{1F310} \u0421\u043C\u0435\u043D\u0438\u0442\u044C \u044F\u0437\u044B\u043A" },
    { command: "search", description: "\u{1F50D} \u041F\u043E\u0438\u0441\u043A \u043F\u043E \u0430\u0440\u0445\u0438\u0432\u0443 (VIP)" },
    { command: "help", description: "\u2753 \u0418\u043D\u0441\u0442\u0440\u0443\u043A\u0446\u0438\u044F" }
  ],
  es: [
    { command: "checkin", description: "\u{1F4C5} Check-in diario (+10 cr\xE9ditos)" },
    { command: "today", description: "\u{1F4F0} Noticias IA de hoy (1-2pt)" },
    { command: "finance", description: "\u{1F4B9} Finanzas globales (2pt)" },
    { command: "vip", description: "\u{1F451} Planes VIP (USDT)" },
    { command: "lang", description: "\u{1F310} Cambiar idioma" },
    { command: "search", description: "\u{1F50D} Buscar archivo (VIP)" },
    { command: "help", description: "\u2753 Gu\xEDa r\xE1pida" }
  ],
  ja: [
    { command: "checkin", description: "\u{1F4C5} \u6BCE\u65E5\u30C1\u30A7\u30C3\u30AF\u30A4\u30F3 (+10pt)" },
    { command: "today", description: "\u{1F4F0} \u672C\u65E5\u306EAI\u30CB\u30E5\u30FC\u30B9 (1-2pt)" },
    { command: "finance", description: "\u{1F4B9} \u4E16\u754C\u7D4C\u6E08\u30FB\u91D1\u878D (2pt)" },
    { command: "vip", description: "\u{1F451} VIP\u30D7\u30E9\u30F3 (USDT)" },
    { command: "lang", description: "\u{1F310} \u8A00\u8A9E\u3092\u5207\u308A\u66FF\u3048" },
    { command: "search", description: "\u{1F50D} \u30A2\u30FC\u30AB\u30A4\u30D6\u691C\u7D22 (VIP)" },
    { command: "help", description: "\u2753 \u4F7F\u3044\u65B9\u30AC\u30A4\u30C9" }
  ],
  ko: [
    { command: "checkin", description: "\u{1F4C5} \uB9E4\uC77C \uCD9C\uC11D\uCCB4\uD06C (+10pt)" },
    { command: "today", description: "\u{1F4F0} \uC624\uB298\uC758 AI \uB274\uC2A4 (1-2pt)" },
    { command: "finance", description: "\u{1F4B9} \uAE00\uB85C\uBC8C \uACBD\uC81C\xB7\uAE08\uC735 (2pt)" },
    { command: "vip", description: "\u{1F451} VIP \uBA64\uBC84\uC2ED (USDT)" },
    { command: "lang", description: "\u{1F310} \uC5B8\uC5B4 \uBCC0\uACBD" },
    { command: "search", description: "\u{1F50D} \uC544\uCE74\uC774\uBE0C \uAC80\uC0C9 (VIP)" },
    { command: "help", description: "\u2753 \uC0AC\uC6A9 \uAC00\uC774\uB4DC" }
  ]
};

// src/ranker.js
var GENERIC_NEWS_STOPWORDS = /* @__PURE__ */ new Set([
  "ai",
  "artificial",
  "intelligence",
  "model",
  "models",
  "new",
  "tech",
  "technology",
  "company",
  "companies",
  "firm",
  "firms",
  "startup",
  "startups",
  "report",
  "reports",
  "reportedly",
  "says",
  "said",
  "data",
  "billion",
  "million",
  "first",
  "latest",
  "more",
  "with",
  "from",
  "after",
  "into",
  "over",
  "that",
  "this",
  "will",
  "would",
  "could",
  "about",
  "for",
  "and",
  "the",
  "are",
  "was",
  "were",
  "has",
  "have",
  "its",
  "their",
  "they",
  "on",
  "in",
  "of",
  "to",
  "by",
  "as",
  "at",
  "is",
  "an",
  "up",
  "using",
  "how",
  "why",
  "what",
  "when",
  "than",
  "also",
  "amid",
  "next",
  "year",
  "years",
  "global",
  "industry",
  "users"
]);
var ENTITY_PATTERNS = [
  ["deepseek", /\bdeepseek\b|深度求索/i],
  ["openai", /\bopenai\b|\bchatgpt\b/i],
  ["anthropic", /\banthropic\b|\bclaude\b/i],
  ["gemini", /\bgemini\b/i],
  ["google", /\bgoogle\b|\bdeepmind\b|\balphabet\b|谷歌/i],
  ["nvidia", /\bnvidia\b|英伟达/i],
  ["huawei", /\bhuawei\b|华为/i],
  ["meta", /\bmeta\b|\bllama\b/i],
  ["microsoft", /\bmicrosoft\b|\bcopilot\b|微软/i],
  ["apple", /\bapple\b|\bsiri\b|苹果/i],
  ["softbank", /\bsoftbank\b|软银/i],
  ["tsmc", /\btsmc\b|台积电/i],
  ["smic", /\bsmic\b|中芯/i],
  ["asml", /\basml\b/i],
  ["xai", /\bxai\b|\bgrok\b/i],
  ["mistral", /\bmistral\b/i],
  ["cursor", /\bcursor\b/i],
  ["whatsapp", /\bwhatsapp\b/i],
  ["instagram", /\binstagram\b/i],
  ["facebook", /\bfacebook\b/i],
  ["tiktok", /\btiktok\b|\bbytedance\b|字节/i],
  ["perplexity", /\bperplexity\b/i],
  ["alibaba", /\balibaba\b|\bqwen\b|通义|阿里/i],
  ["kimi", /\bkimi\b|\bmoonshot\b/i],
  ["minimax", /\bminimax\b/i],
  ["stepfun", /\bstepfun\b|阶跃/i],
  ["amazon", /\bamazon\b|\baws\b|亚马逊/i],
  ["tesla", /\btesla\b|特斯拉/i],
  ["intel", /\bintel\b|英特尔/i],
  ["amd", /\bamd\b/i],
  ["broadcom", /\bbroadcom\b/i],
  ["oracle", /\boracle\b/i],
  ["salesforce", /\bsalesforce\b/i],
  ["palantir", /\bpalantir\b/i],
  ["pentagon", /\bpentagon\b|五角大楼/i],
  ["ftc", /\bftc\b/i],
  ["doj", /\bdoj\b|\bjustice department\b/i],
  ["sec", /\bsec\b/i],
  ["sam altman", /\bsam altman\b|\baltman\b|奥特曼/i],
  ["jensen huang", /\bjensen huang\b|黄仁勋/i],
  ["musk", /\bmusk\b|马斯克/i],
  ["trump", /\btrump\b|特朗普/i],
  ["bessent", /\bbessent\b|贝森特/i],
  ["korea", /\bsouth korea\b|韩国/i],
  ["shanghai", /\bshanghai\b|上海/i],
  ["quanta", /\bquanta\b/i],
  ["black box", /\bblack box\b/i],
  ["slip robotics", /\bslip robotics\b/i],
  ["latentworlds", /\blatentworlds\b/i],
  ["ascertain", /\bascertain\b/i],
  ["sindlhauser", /\bsindlhauser\b/i],
  ["h3c", /\bh3c\b|新华三/i]
];
var ACTION_FAMILY_PATTERNS = [
  [
    "RELEASE",
    /\b(?:release[sd]?|launch(?:es|ed|ing)?|upgrade[sd]?|update[sd]?|unveil(?:s|ed|ing)?|debut(?:s|ed|ing)?|ship(?:s|ped|ping)?|rolls?\s+out|v\d+(?:\.\d+)*|gpt-\d|flash|opus|sonnet|astra|r1|r2)\b|发布|推出|升级|上线|更新/i
  ],
  [
    "FUNDING",
    /\b(?:raises?|raised|raising|funding|seed|series\s+[a-f]|valuation|invest(?:s|ed|ment|ing)?)\b|融资|领投|估值|种子轮|[A-F]轮/i
  ],
  [
    "OUTAGE",
    /\b(?:outage[sd]?|down|disruption[sd]?|offline|service\s+interruption)\b|中断|宕机|故障|瘫痪/i
  ],
  [
    "REGULATION",
    /\b(?:sues?|sued|lawsuit|antitrust|probe[sd]?|investigat(?:e|es|ed|ion|ing)|sanction[sd]?|bans?|banned|restrict(?:s|ed|ion|ions)?|audits?|regulator[sy]?|tariffs?|hearing)\b|监管|调查|起诉|反垄断|制裁|禁令|听证会|关税/i
  ],
  [
    "DEAL",
    /\b(?:acquires?|acquired|acquisition|merger|buyout|deal|contracts?|partner(?:s|ed|ship)?)\b|收购|并购|大单|合同|合作|签约/i
  ],
  [
    "SECURITY",
    /\b(?:hack(?:s|ed|ing)?|breach(?:es|ed)?|vulnerabilit(?:y|ies)|cracks?|exploits?|cyberattack[sd]?)\b|漏洞|破解|黑客|攻击|泄露/i
  ]
];
function tokenizeEn(text) {
  const words = String(text || "").toLowerCase().match(/[a-z0-9]{2,}/g);
  const out = /* @__PURE__ */ new Set();
  if (!words) return out;
  for (let w of words) {
    if (GENERIC_NEWS_STOPWORDS.has(w)) continue;
    if (/^\d{4}$/.test(w)) continue;
    if (w.length > 4 && w.endsWith("ing")) {
      w = w.slice(0, -3);
    } else if (w.length > 3 && w.endsWith("es") && !w.endsWith("ses")) {
      w = w.endsWith("ces") ? w.slice(0, -1) : w.slice(0, -2);
    } else if (w.length > 3 && w.endsWith("s") && !w.endsWith("ss")) {
      w = w.slice(0, -1);
    }
    if (w && !GENERIC_NEWS_STOPWORDS.has(w)) {
      out.add(w);
    }
  }
  return out;
}
__name(tokenizeEn, "tokenizeEn");
function extractZhBigrams(text) {
  const chars = String(text || "").match(/[\u4e00-\u9fa5]/g);
  const out = /* @__PURE__ */ new Set();
  if (!chars || chars.length < 6) return out;
  for (let i = 0; i < chars.length - 1; i += 1) {
    out.add(chars[i] + chars[i + 1]);
  }
  return out;
}
__name(extractZhBigrams, "extractZhBigrams");
function countOverlap(setA, setB) {
  if (!setA.size || !setB.size) return 0;
  let count = 0;
  const [small, large] = setA.size <= setB.size ? [setA, setB] : [setB, setA];
  for (const x of small) {
    if (large.has(x)) count += 1;
  }
  return count;
}
__name(countOverlap, "countOverlap");
function extractStorySignals(article) {
  const titleEn = String(article?.title_en || article?.title || "").trim();
  const titleZh = String(article?.title_zh || "").trim();
  if (!titleEn && !titleZh) {
    return { empty: true };
  }
  const summaryEn = String(article?.summary_en || article?.summary_zh || "").trim().slice(0, 240);
  const combined = `${titleEn} ${titleZh} ${summaryEn}`;
  const entities = /* @__PURE__ */ new Set();
  for (const [label, rx] of ENTITY_PATTERNS) {
    if (rx.test(combined)) {
      entities.add(label);
    }
  }
  const actionScope = `${titleEn} ${titleZh} ${summaryEn.slice(0, 200)}`;
  const actions = /* @__PURE__ */ new Set();
  for (const [fam, rx] of ACTION_FAMILY_PATTERNS) {
    if (rx.test(actionScope)) {
      actions.add(fam);
    }
  }
  const rawTs = article?.published_at ? Date.parse(String(article.published_at)) : NaN;
  return {
    empty: false,
    titleTokens: tokenizeEn(titleEn),
    sumTokens: tokenizeEn(`${titleEn} ${summaryEn}`),
    entities,
    actions,
    zhBigrams: extractZhBigrams(titleZh),
    ts: Number.isFinite(rawTs) ? rawTs : NaN
  };
}
__name(extractStorySignals, "extractStorySignals");
function areSameStory(articleA, articleB) {
  const sigA = articleA?.empty !== void 0 ? articleA : extractStorySignals(articleA);
  const sigB = articleB?.empty !== void 0 ? articleB : extractStorySignals(articleB);
  if (sigA.empty || sigB.empty) return false;
  if (Number.isFinite(sigA.ts) && Number.isFinite(sigB.ts)) {
    if (Math.abs(sigA.ts - sigB.ts) > 48 * 3600 * 1e3) {
      return false;
    }
  }
  const sharedTitle = countOverlap(sigA.titleTokens, sigB.titleTokens);
  if (sharedTitle >= 2 && sharedTitle / Math.min(sigA.titleTokens.size, sigB.titleTokens.size) >= 0.35) {
    return true;
  }
  const sharedEntities = countOverlap(sigA.entities, sigB.entities);
  const sharedActions = countOverlap(sigA.actions, sigB.actions);
  if (sharedEntities >= 1 && sharedActions >= 1) {
    return true;
  }
  const sharedSum = countOverlap(sigA.sumTokens, sigB.sumTokens);
  if (sharedEntities >= 1 && sharedSum >= 3 && sharedSum / Math.min(sigA.sumTokens.size, sigB.sumTokens.size) >= 0.28) {
    return true;
  }
  const sharedBi = countOverlap(sigA.zhBigrams, sigB.zhBigrams);
  if (sharedBi >= 3 && sharedBi / Math.min(sigA.zhBigrams.size, sigB.zhBigrams.size) >= 0.45) {
    return true;
  }
  return false;
}
__name(areSameStory, "areSameStory");
function normalizeSourceKey(source = "") {
  const raw = String(source || "").trim().toLowerCase();
  if (!raw) return "unknown";
  if (raw === "wsj" || raw.includes("wall street journal")) return "wall street journal";
  if (raw === "ft" || raw.includes("financial times")) return "financial times";
  if (raw.includes("bloomberg") || raw.includes("\u5F6D\u535A")) return "bloomberg";
  if (raw.includes("reuters") || raw.includes("\u8DEF\u900F")) return "reuters";
  if (raw === "nytimes" || raw.includes("new york times")) return "the new york times";
  if (raw.includes("wired")) return "wired";
  if (raw.includes("barron") || raw.includes("\u5DF4\u4F26") || raw.includes("\u5DF4\u502B")) return "barron's";
  if (raw.includes("nikkei") || raw.includes("\u65E5\u7ECF") || raw.includes("\u65E5\u7D93")) return "nikkei asia";
  if (raw.includes("economist") || raw.includes("\u7ECF\u6D4E\u5B66\u4EBA") || raw.includes("\u7D93\u6FDF\u5B78\u4EBA")) return "the economist";
  if (raw.includes("marketwatch") || raw.includes("\u5E02\u573A\u89C2\u5BDF") || raw.includes("\u5E02\u5834\u89C0\u5BDF")) return "marketwatch";
  if (raw.includes("the block")) return "the block";
  if (raw.includes("cnbc")) return "cnbc";
  if (raw.includes("axios")) return "axios";
  if (raw.includes("decoder")) return "the decoder";
  return raw;
}
__name(normalizeSourceKey, "normalizeSourceKey");
function interleaveBySource(items = [], { avoidFirstSource = "" } = {}) {
  const list = (Array.isArray(items) ? items : []).filter(Boolean);
  if (list.length <= 1) return [...list];
  const remaining = list.map((item, idx) => ({
    item,
    idx,
    src: normalizeSourceKey(item?.source)
  }));
  const remCounts = /* @__PURE__ */ new Map();
  for (const entry of remaining) {
    remCounts.set(entry.src, (remCounts.get(entry.src) || 0) + 1);
  }
  const picked = [];
  const usedCounts = /* @__PURE__ */ new Map();
  let lastSrc = avoidFirstSource ? normalizeSourceKey(avoidFirstSource) : "";
  while (remaining.length) {
    let dominantSrc = "";
    let maxRem = 0;
    for (const [src, cnt] of remCounts.entries()) {
      if (cnt > maxRem) {
        maxRem = cnt;
        dominantSrc = src;
      }
    }
    let bestPos = -1;
    if (maxRem * 2 >= remaining.length + 1 && dominantSrc && dominantSrc !== lastSrc) {
      bestPos = remaining.findIndex((e) => e.src === dominantSrc);
    }
    if (bestPos === -1) {
      let bestUsed = Infinity;
      for (let i = 0; i < remaining.length; i += 1) {
        const entry = remaining[i];
        if (entry.src === lastSrc) continue;
        const used = usedCounts.get(entry.src) || 0;
        if (used < bestUsed) {
          bestUsed = used;
          bestPos = i;
          if (used === 0) break;
        }
      }
    }
    if (bestPos === -1) {
      bestPos = 0;
    }
    const [chosen] = remaining.splice(bestPos, 1);
    picked.push(chosen.item);
    usedCounts.set(chosen.src, (usedCounts.get(chosen.src) || 0) + 1);
    const nextRem = (remCounts.get(chosen.src) || 1) - 1;
    if (nextRem <= 0) remCounts.delete(chosen.src);
    else remCounts.set(chosen.src, nextRem);
    lastSrc = chosen.src;
  }
  return picked;
}
__name(interleaveBySource, "interleaveBySource");
function compareWithinCluster(aMeta, bMeta) {
  const aHasQ = aMeta.qualityScore > 0;
  const bHasQ = bMeta.qualityScore > 0;
  if (aHasQ || bHasQ) {
    if (Math.abs(bMeta.qualityScore - aMeta.qualityScore) >= 3) {
      return bMeta.qualityScore - aMeta.qualityScore;
    }
  }
  if (bMeta.authority !== aMeta.authority) {
    return bMeta.authority - aMeta.authority;
  }
  const premDiff = Number(bMeta.article?.is_premium || 0) - Number(aMeta.article?.is_premium || 0);
  if (premDiff !== 0) return premDiff;
  return String(bMeta.article?.published_at || "").localeCompare(String(aMeta.article?.published_at || ""));
}
__name(compareWithinCluster, "compareWithinCluster");
function compareLeadClusters(aCluster, bCluster) {
  const aLead = aCluster[0];
  const bLead = bCluster[0];
  const premDiff = Number(bLead.article?.is_premium || 0) - Number(aLead.article?.is_premium || 0);
  if (premDiff !== 0) return premDiff;
  if (aLead.qualityScore > 0 && bLead.qualityScore > 0 && Math.abs(bLead.qualityScore - aLead.qualityScore) >= 6) {
    return bLead.qualityScore - aLead.qualityScore;
  }
  const pubDiff = String(bLead.article?.published_at || "").localeCompare(String(aLead.article?.published_at || ""));
  if (pubDiff !== 0) return pubDiff;
  return bLead.authority - aLead.authority;
}
__name(compareLeadClusters, "compareLeadClusters");
function rankAndDisperseNews(articles = [], {
  recentlyPushed = [],
  upgradeAuthorityDelta = 12,
  upgradeQualityDelta = 10,
  minQualityScore = 0,
  excludeFollowups = false
} = {}) {
  const valid = (Array.isArray(articles) ? articles : []).filter(Boolean);
  if (!valid.length) {
    return {
      ordered: [],
      primaryLeads: [],
      followups: [],
      belowThresholdLeads: [],
      suppressedSameTopic: [],
      clusters: []
    };
  }
  const metaList = valid.map((article) => ({
    article,
    authority: getSourceAuthorityScore(article.source, Boolean(article.is_premium)),
    qualityScore: Number(article?.quality_score || 0) || 0,
    signals: extractStorySignals(article)
  }));
  const recentMeta = (Array.isArray(recentlyPushed) ? recentlyPushed : []).filter(Boolean).map((prev) => ({
    id: prev?.id ? String(prev.id) : "",
    authority: getSourceAuthorityScore(prev?.source, Boolean(prev?.is_premium)),
    qualityScore: Number(prev?.quality_score || 0) || 0,
    signals: extractStorySignals(prev)
  }));
  const n = metaList.length;
  const visited = new Array(n).fill(false);
  const clusters = [];
  for (let i = 0; i < n; i += 1) {
    if (visited[i]) continue;
    visited[i] = true;
    const queue = [i];
    const comp = [metaList[i]];
    while (queue.length) {
      const curIdx = queue.shift();
      const curMeta = metaList[curIdx];
      for (let j = 0; j < n; j += 1) {
        if (visited[j]) continue;
        if (areSameStory(curMeta.signals, metaList[j].signals)) {
          visited[j] = true;
          queue.push(j);
          comp.push(metaList[j]);
        }
      }
    }
    comp.sort(compareWithinCluster);
    clusters.push(comp);
  }
  const freshClusters = [];
  const echoClusters = [];
  for (const comp of clusters) {
    const lead = comp[0];
    const leadId = lead.article?.id ? String(lead.article.id) : "";
    let isCoveredRecently = false;
    for (const prev of recentMeta) {
      if (leadId && prev.id && leadId === prev.id) {
        isCoveredRecently = true;
        break;
      }
      if (areSameStory(lead.signals, prev.signals)) {
        const bothScored = lead.qualityScore > 0 && prev.qualityScore > 0;
        const isUpgrade = bothScored ? lead.qualityScore >= prev.qualityScore + upgradeQualityDelta : lead.authority >= prev.authority + upgradeAuthorityDelta;
        if (!isUpgrade) {
          isCoveredRecently = true;
          break;
        }
      }
    }
    if (isCoveredRecently) {
      echoClusters.push(comp);
    } else {
      freshClusters.push(comp);
    }
  }
  freshClusters.sort(compareLeadClusters);
  const qualifiedClusters = [];
  const belowThresholdClusters = [];
  const minThreshold = Number(minQualityScore || 0) || 0;
  for (const comp of freshClusters) {
    const leadScore = comp[0].qualityScore;
    if (minThreshold > 0 && leadScore > 0 && leadScore < minThreshold) {
      belowThresholdClusters.push(comp);
    } else {
      qualifiedClusters.push(comp);
    }
  }
  const premLeadsRaw = qualifiedClusters.filter((c) => Number(c[0].article?.is_premium || 0) === 1).map((c) => c[0].article);
  const stdLeadsRaw = qualifiedClusters.filter((c) => Number(c[0].article?.is_premium || 0) !== 1).map((c) => c[0].article);
  const premLeads = interleaveBySource(premLeadsRaw);
  const lastPremSrc = premLeads.length ? premLeads[premLeads.length - 1]?.source || "" : "";
  const stdLeads = interleaveBySource(stdLeadsRaw, { avoidFirstSource: lastPremSrc });
  const primaryLeads = [...premLeads, ...stdLeads];
  const belowThresholdLeads = interleaveBySource(belowThresholdClusters.map((c) => c[0].article));
  const followups = [];
  const suppressedSameTopic = [];
  for (let i = qualifiedClusters.length - 1; i >= 0; i -= 1) {
    const secondaries = qualifiedClusters[i].slice(1);
    for (let k = secondaries.length - 1; k >= 0; k -= 1) {
      followups.push(secondaries[k].article);
      suppressedSameTopic.push(secondaries[k].article);
    }
  }
  if (echoClusters.length) {
    const echoItems = echoClusters.flat().sort((a, b) => a.authority - b.authority);
    for (const item of echoItems) {
      followups.push(item.article);
    }
  }
  return {
    ordered: excludeFollowups ? [...primaryLeads] : [...primaryLeads, ...followups],
    primaryLeads,
    followups,
    belowThresholdLeads,
    suppressedSameTopic,
    clusters: qualifiedClusters.map((c) => c.map((m) => m.article))
  };
}
__name(rankAndDisperseNews, "rankAndDisperseNews");

// src/db.js
var _migratedDbs = /* @__PURE__ */ new WeakSet();
async function ensureDualTrackSchema(env) {
  if (!env?.DB || typeof env.DB.prepare !== "function") return;
  if (_migratedDbs.has(env.DB)) return;
  _migratedDbs.add(env.DB);
  try {
    const userColsRes = await env.DB.prepare("PRAGMA table_info(users)").all();
    const userCols = (userColsRes?.results || []).map((c) => String(c.name || "").toLowerCase());
    if (userCols.length > 0 && !userCols.includes("fin_vip_until")) {
      await env.DB.prepare("ALTER TABLE users ADD COLUMN fin_vip_until TEXT DEFAULT NULL").run();
    }
    if (userCols.length > 0 && !userCols.includes("last_fin_morning_date")) {
      await env.DB.prepare("ALTER TABLE users ADD COLUMN last_fin_morning_date TEXT DEFAULT NULL").run();
    }
    let mirrorColsAdded = false;
    if (userCols.length > 0 && !userCols.includes("ai_mirror_enabled")) {
      await env.DB.prepare("ALTER TABLE users ADD COLUMN ai_mirror_enabled INTEGER NOT NULL DEFAULT 0").run();
      mirrorColsAdded = true;
    }
    if (userCols.length > 0 && !userCols.includes("fin_mirror_enabled")) {
      await env.DB.prepare("ALTER TABLE users ADD COLUMN fin_mirror_enabled INTEGER NOT NULL DEFAULT 0").run();
      mirrorColsAdded = true;
    }
    if (mirrorColsAdded) {
      await env.DB.prepare(
        "UPDATE users SET ai_mirror_enabled = 1, fin_mirror_enabled = 1 WHERE lang IS NOT NULL AND LOWER(lang) != 'en'"
      ).run();
    }
  } catch {
  }
  try {
    const orderColsRes = await env.DB.prepare("PRAGMA table_info(orders)").all();
    const orderCols = (orderColsRes?.results || []).map((c) => String(c.name || "").toLowerCase());
    if (orderCols.length > 0 && !orderCols.includes("product_line")) {
      await env.DB.prepare("ALTER TABLE orders ADD COLUMN product_line TEXT NOT NULL DEFAULT 'ai'").run();
    }
    if (orderCols.length > 0 && !orderCols.includes("bot_track")) {
      await env.DB.prepare("ALTER TABLE orders ADD COLUMN bot_track TEXT NOT NULL DEFAULT 'ai'").run();
    }
  } catch {
  }
  try {
    const artColsRes = await env.DB.prepare("PRAGMA table_info(articles)").all();
    const artCols = (artColsRes?.results || []).map((c) => String(c.name || "").toLowerCase());
    if (artCols.length > 0) {
      if (!artCols.includes("video_url")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN video_url TEXT DEFAULT ''").run();
      }
      if (!artCols.includes("inline_videos")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN inline_videos TEXT NOT NULL DEFAULT '[]'").run();
      }
      if (!artCols.includes("quality_score")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN quality_score REAL NOT NULL DEFAULT 0").run();
      }
      if (!artCols.includes("quality_grade")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN quality_grade TEXT NOT NULL DEFAULT ''").run();
      }
    }
  } catch {
  }
}
__name(ensureDualTrackSchema, "ensureDualTrackSchema");
function inferDefaultTzOffset(lang) {
  const map = {
    "zh-hans": 8,
    "zh-hant": 8,
    ja: 9,
    ko: 9,
    vi: 7,
    id: 7,
    hi: 5,
    ru: 3,
    tr: 3,
    ar: 3,
    de: 1,
    fr: 1,
    es: 1,
    it: 1,
    pt: -3,
    en: 0
  };
  return map[String(lang || "en").toLowerCase()] ?? 0;
}
__name(inferDefaultTzOffset, "inferDefaultTzOffset");
function getUserDndConfig(user) {
  const enabled = user?.dnd_enabled === void 0 || user?.dnd_enabled === null ? true : Boolean(Number(user.dnd_enabled));
  const startHour = Number.isInteger(Number(user?.dnd_start_hour)) && user?.dnd_start_hour !== null && user?.dnd_start_hour !== void 0 ? (Number(user.dnd_start_hour) % 24 + 24) % 24 : 23;
  const endHour = Number.isInteger(Number(user?.dnd_end_hour)) && user?.dnd_end_hour !== null && user?.dnd_end_hour !== void 0 ? (Number(user.dnd_end_hour) % 24 + 24) % 24 : 7;
  const tzOffset = user?.tz_offset !== null && user?.tz_offset !== void 0 ? Number(user.tz_offset) : inferDefaultTzOffset(user?.lang);
  return { enabled, startHour, endHour, tzOffset };
}
__name(getUserDndConfig, "getUserDndConfig");
function getUserLocalClock(user, now = /* @__PURE__ */ new Date()) {
  const { tzOffset } = getUserDndConfig(user);
  const localMs = now.getTime() + tzOffset * 3600 * 1e3;
  const d = new Date(localMs);
  return {
    hour: d.getUTCHours(),
    minute: d.getUTCMinutes(),
    dateStr: d.toISOString().slice(0, 10),
    tzOffset
  };
}
__name(getUserLocalClock, "getUserLocalClock");
function isUserInDndWindow(user, now = /* @__PURE__ */ new Date()) {
  const { enabled, startHour, endHour } = getUserDndConfig(user);
  if (!enabled || startHour === endHour) return false;
  const { hour } = getUserLocalClock(user, now);
  if (startHour > endHour) {
    return hour >= startHour || hour < endHour;
  }
  return hour >= startHour && hour < endHour;
}
__name(isUserInDndWindow, "isUserInDndWindow");
function formatDndWindowLabel(user) {
  const { enabled, startHour, endHour, tzOffset } = getUserDndConfig(user);
  const pad = /* @__PURE__ */ __name((h) => `${String(h).padStart(2, "0")}:00`, "pad");
  const tz = tzOffset >= 0 ? `UTC+${tzOffset}` : `UTC${tzOffset}`;
  return {
    enabled,
    range: `${pad(startHour)}\u2013${pad(endHour)}`,
    tz,
    startHour,
    endHour,
    tzOffset
  };
}
__name(formatDndWindowLabel, "formatDndWindowLabel");
async function setUserDndSettings(env, userId, { enabled, startHour, endHour, tzOffset } = {}) {
  const now = (/* @__PURE__ */ new Date()).toISOString();
  const sets = ["updated_at = ?"];
  const vals = [now];
  if (enabled !== void 0) {
    sets.push("dnd_enabled = ?");
    vals.push(enabled ? 1 : 0);
  }
  if (startHour !== void 0) {
    sets.push("dnd_start_hour = ?");
    vals.push((Number(startHour) % 24 + 24) % 24);
  }
  if (endHour !== void 0) {
    sets.push("dnd_end_hour = ?");
    vals.push((Number(endHour) % 24 + 24) % 24);
  }
  if (tzOffset !== void 0) {
    sets.push("tz_offset = ?");
    vals.push(Number(tzOffset));
  }
  vals.push(userId);
  await env.DB.prepare(`UPDATE users SET ${sets.join(", ")} WHERE user_id = ?`).bind(...vals).run();
}
__name(setUserDndSettings, "setUserDndSettings");
async function upsertUser(env, tgUser) {
  if (!tgUser || !tgUser.id) return null;
  await ensureDualTrackSchema(env);
  const now = (/* @__PURE__ */ new Date()).toISOString();
  const detectedLang = detectLanguage(tgUser.language_code || "");
  const existing = await env.DB.prepare("SELECT * FROM users WHERE user_id = ?").bind(tgUser.id).first();
  if (!existing) {
    const defaultTz = inferDefaultTzOffset(detectedLang);
    await env.DB.prepare(
      `INSERT INTO users (user_id, username, first_name, lang, lang_manual, realtime_enabled, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset, created_at, updated_at)
       VALUES (?, ?, ?, ?, 0, 1, 1, 23, 7, ?, ?, ?)`
    ).bind(
      tgUser.id,
      tgUser.username || "",
      tgUser.first_name || "",
      detectedLang,
      defaultTz,
      now,
      now
    ).run();
    return env.DB.prepare("SELECT * FROM users WHERE user_id = ?").bind(tgUser.id).first();
  }
  const nextLang = existing.lang_manual ? existing.lang : detectedLang;
  if (existing.username !== (tgUser.username || "") || existing.first_name !== (tgUser.first_name || "") || existing.lang !== nextLang) {
    await env.DB.prepare(
      "UPDATE users SET username = ?, first_name = ?, lang = ?, updated_at = ? WHERE user_id = ?"
    ).bind(tgUser.username || "", tgUser.first_name || "", nextLang, now, tgUser.id).run();
    existing.username = tgUser.username || "";
    existing.first_name = tgUser.first_name || "";
    existing.lang = nextLang;
  }
  return existing;
}
__name(upsertUser, "upsertUser");
async function setUserLanguage(env, userId, langCode) {
  const now = (/* @__PURE__ */ new Date()).toISOString();
  await env.DB.prepare(
    "UPDATE users SET lang = ?, lang_manual = 1, updated_at = ? WHERE user_id = ?"
  ).bind(langCode, now, userId).run();
}
__name(setUserLanguage, "setUserLanguage");
function isUserChannelMirrorEnabled(user, track = "ai") {
  const col = String(track || "").toLowerCase() === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
  return Boolean(user && Number(user[col] || 0) === 1);
}
__name(isUserChannelMirrorEnabled, "isUserChannelMirrorEnabled");
async function setUserChannelMirror(env, userId, track = "ai", enabled = true) {
  await ensureDualTrackSchema(env);
  const col = String(track || "").toLowerCase() === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
  const flag = enabled ? 1 : 0;
  const now = (/* @__PURE__ */ new Date()).toISOString();
  try {
    await env.DB.prepare(`UPDATE users SET ${col} = ?, updated_at = ? WHERE user_id = ?`).bind(flag, now, userId).run();
  } catch (e) {
    console.error("[DB] setUserChannelMirror failed:", e?.message || e);
  }
}
__name(setUserChannelMirror, "setUserChannelMirror");
async function getChannelMirrorSubscribers(env, track = "ai", limit = 28) {
  await ensureDualTrackSchema(env);
  const isFin = String(track || "").toLowerCase() === "finance";
  const col = isFin ? "fin_mirror_enabled" : "ai_mirror_enabled";
  const cap = Math.max(1, Math.min(50, Number(limit) || 28));
  try {
    const { results } = await env.DB.prepare(
      `SELECT user_id, username, first_name, lang, vip_until, fin_vip_until, ai_mirror_enabled, fin_mirror_enabled, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset
       FROM users
       WHERE COALESCE(${col}, 0) = 1
         AND lang IS NOT NULL
         AND LOWER(lang) != 'en'
       ORDER BY updated_at DESC
       LIMIT ?`
    ).bind(cap).all();
    return (results || []).filter(
      (u) => u && Number(u[col] || 0) === 1 && String(u.lang || "en").toLowerCase() !== "en"
    );
  } catch (e) {
    console.error("[DB] getChannelMirrorSubscribers failed:", e?.message || e);
    return [];
  }
}
__name(getChannelMirrorSubscribers, "getChannelMirrorSubscribers");
async function setPendingArticle(env, userId, articleId) {
  const now = (/* @__PURE__ */ new Date()).toISOString();
  await env.DB.prepare("UPDATE users SET pending_article_id = ?, updated_at = ? WHERE user_id = ?").bind(articleId || null, now, userId).run();
}
__name(setPendingArticle, "setPendingArticle");
function isUserAiVip(user) {
  if (!user || !user.vip_until) return false;
  return new Date(user.vip_until).getTime() > Date.now();
}
__name(isUserAiVip, "isUserAiVip");
function isUserFinVip(user) {
  if (!user || !user.fin_vip_until) return false;
  return new Date(user.fin_vip_until).getTime() > Date.now();
}
__name(isUserFinVip, "isUserFinVip");
function isUserAnyVip(user) {
  return isUserAiVip(user) || isUserFinVip(user);
}
__name(isUserAnyVip, "isUserAnyVip");
function isUserVip(user) {
  return isUserAiVip(user);
}
__name(isUserVip, "isUserVip");
function isUserVipForArticle(user, article) {
  if (normalizeProductLine(article?.category === "finance" ? "finance" : "ai") === "finance") {
    return isUserFinVip(user);
  }
  return isUserAiVip(user);
}
__name(isUserVipForArticle, "isUserVipForArticle");
async function performDailyCheckin(env, userId) {
  const today = getUtcDateStr();
  const existing = await env.DB.prepare(
    "SELECT streak_days FROM daily_checkins WHERE user_id = ? AND checkin_date = ?"
  ).bind(userId, today).first();
  if (existing) {
    return { alreadyCheckedIn: true, streak: existing.streak_days || 1 };
  }
  const yesterday = getUtcDateStr(new Date(Date.now() - 86400 * 1e3));
  const prev = await env.DB.prepare(
    "SELECT streak_days FROM daily_checkins WHERE user_id = ? AND checkin_date = ?"
  ).bind(userId, yesterday).first();
  const streak = prev ? (prev.streak_days || 0) + 1 : 1;
  const now = (/* @__PURE__ */ new Date()).toISOString();
  await env.DB.prepare(
    "INSERT OR IGNORE INTO daily_checkins (user_id, checkin_date, streak_days, created_at) VALUES (?, ?, ?, ?)"
  ).bind(userId, today, streak, now).run();
  return { alreadyCheckedIn: false, streak };
}
__name(performDailyCheckin, "performDailyCheckin");
async function getUserDailyQuotaState(env, userId) {
  const today = getUtcDateStr();
  const quotas = getQuotas(env);
  const checkin = await env.DB.prepare(
    "SELECT streak_days FROM daily_checkins WHERE user_id = ? AND checkin_date = ?"
  ).bind(userId, today).first();
  const readsRes = await env.DB.prepare(
    "SELECT article_id, tier FROM daily_reads WHERE user_id = ? AND read_date = ?"
  ).bind(userId, today).all();
  const reads = readsRes.results || [];
  let premUsed = 0;
  let stdUsed = 0;
  let finUsed = 0;
  const readIds = /* @__PURE__ */ new Set();
  for (const r of reads) {
    readIds.add(r.article_id);
    if (r.tier === "finance") finUsed += 1;
    else if (r.tier === "premium") premUsed += 1;
    else stdUsed += 1;
  }
  const dailyPoints = quotas.dailyPoints || 10;
  const pointsEarned = checkin ? dailyPoints : 0;
  const pointsUsed = premUsed * (quotas.costPremium || 2) + finUsed * (quotas.costFinance || 2) + stdUsed * (quotas.costStandard || 1);
  const pointsLeft = Math.max(0, pointsEarned - pointsUsed);
  return {
    today,
    checkedIn: Boolean(checkin),
    streak: checkin?.streak_days || 0,
    dailyPoints,
    pointsEarned,
    pointsUsed,
    pointsLeft,
    premUsed,
    stdUsed,
    finUsed,
    premMax: quotas.premium,
    stdMax: quotas.standard,
    finMax: quotas.finance,
    premLeft: Math.max(0, quotas.premium - premUsed),
    stdLeft: Math.max(0, quotas.standard - stdUsed),
    finLeft: Math.max(0, quotas.finance - finUsed),
    readIds
  };
}
__name(getUserDailyQuotaState, "getUserDailyQuotaState");
async function recordArticleRead(env, userId, articleId, isPremium, category = "news") {
  const today = getUtcDateStr();
  const now = (/* @__PURE__ */ new Date()).toISOString();
  const tier = category === "finance" ? "finance" : isPremium ? "premium" : "standard";
  await env.DB.prepare(
    "INSERT OR IGNORE INTO daily_reads (user_id, read_date, article_id, tier, created_at) VALUES (?, ?, ?, ?, ?)"
  ).bind(userId, today, articleId, tier, now).run();
}
__name(recordArticleRead, "recordArticleRead");
async function getTodayOrderedBriefing(env, { premiumLimit = 2, standardLimit = 5, teaserLimit = 6 } = {}) {
  const sinceIso = new Date(Date.now() - 48 * 3600 * 1e3).toISOString();
  const premRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE category = 'news' AND is_premium = 1 AND COALESCE(pushed_public, 0) = 0
     ORDER BY (CASE WHEN published_at >= ? THEN 1 ELSE 0 END) DESC, published_at DESC
     LIMIT 25`
  ).bind(sinceIso).all();
  const stdRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE category = 'news' AND is_premium = 0 AND COALESCE(pushed_public, 0) = 0
     ORDER BY (CASE WHEN published_at >= ? THEN 1 ELSE 0 END) DESC, published_at DESC
     LIMIT 25`
  ).bind(sinceIso).all();
  const allPrem = (premRes.results || []).filter((item) => Number(item?.pushed_public || 0) !== 1);
  const allStd = (stdRes.results || []).filter((item) => Number(item?.pushed_public || 0) !== 1);
  const { primaryLeads, followups } = rankAndDisperseNews([...allPrem, ...allStd]);
  const usedIds = /* @__PURE__ */ new Set();
  const premPool = interleaveBySource(
    [...primaryLeads, ...followups].filter((item) => Number(item.is_premium || 0) === 1)
  );
  const freePremium = [];
  for (const item of premPool) {
    if (freePremium.length >= premiumLimit) break;
    if (!usedIds.has(item.id)) {
      freePremium.push(item);
      usedIds.add(item.id);
    }
  }
  const lastPremSrc = freePremium.length ? freePremium[freePremium.length - 1]?.source || "" : "";
  const stdPrimaryPool = interleaveBySource(
    primaryLeads.filter(
      (item) => Number(item.is_premium || 0) === 0 && !usedIds.has(item.id) && !freePremium.some((p) => areSameStory(p, item))
    ),
    { avoidFirstSource: lastPremSrc }
  );
  const freeStandard = [];
  for (const item of stdPrimaryPool) {
    if (freeStandard.length >= standardLimit) break;
    if (!usedIds.has(item.id)) {
      freeStandard.push(item);
      usedIds.add(item.id);
    }
  }
  if (freeStandard.length < standardLimit) {
    const stdFallbackPool = interleaveBySource(
      [...primaryLeads, ...followups].filter((item) => Number(item.is_premium || 0) === 0 && !usedIds.has(item.id)),
      { avoidFirstSource: freeStandard.length ? freeStandard[freeStandard.length - 1]?.source || "" : lastPremSrc }
    );
    for (const item of stdFallbackPool) {
      if (freeStandard.length >= standardLimit) break;
      if (!usedIds.has(item.id)) {
        freeStandard.push(item);
        usedIds.add(item.id);
      }
    }
  }
  const remainingPrimary = primaryLeads.filter((item) => !usedIds.has(item.id));
  const remainingFollowups = followups.filter((item) => !usedIds.has(item.id));
  const lastStdSrc = freeStandard.length ? freeStandard[freeStandard.length - 1]?.source || "" : lastPremSrc;
  const interleavedVip = [
    ...interleaveBySource(remainingPrimary, { avoidFirstSource: lastStdSrc }),
    ...interleaveBySource(remainingFollowups)
  ];
  const maskedTeasers = [];
  for (const item of interleavedVip) {
    if (maskedTeasers.length >= teaserLimit) break;
    if (!usedIds.has(item.id)) {
      maskedTeasers.push(item);
      usedIds.add(item.id);
    }
  }
  return { freePremium, freeStandard, maskedTeasers };
}
__name(getTodayOrderedBriefing, "getTodayOrderedBriefing");
async function getTodayOrderedFinanceBriefing(env, { freeLimit = 5, teaserLimit = 8 } = {}) {
  const sinceIso = new Date(Date.now() - 48 * 3600 * 1e3).toISOString();
  const finRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0
     ORDER BY (CASE WHEN published_at >= ? THEN 1 ELSE 0 END) DESC, COALESCE(quality_score, 0) DESC, published_at DESC
     LIMIT 80`
  ).bind(sinceIso).all();
  const allFin = (finRes.results || []).filter((item) => Number(item?.pushed_public || 0) !== 1);
  if (!allFin.length) {
    return { freeFinance: [], maskedFinance: [], totalAvailable: 0 };
  }
  const { financeMinPushScore } = getQualityConfig(env);
  const { primaryLeads, belowThresholdLeads } = rankAndDisperseNews(allFin, {
    minQualityScore: financeMinPushScore,
    excludeFollowups: true
  });
  const usedIds = /* @__PURE__ */ new Set();
  const freeFinance = [];
  for (const item of interleaveBySource(primaryLeads)) {
    if (freeFinance.length >= freeLimit) break;
    if (!usedIds.has(item.id)) {
      freeFinance.push(item);
      usedIds.add(item.id);
    }
  }
  if (freeFinance.length < freeLimit && belowThresholdLeads.length) {
    const lastFreeSrc = freeFinance.length ? freeFinance[freeFinance.length - 1]?.source || "" : "";
    for (const item of interleaveBySource(belowThresholdLeads, { avoidFirstSource: lastFreeSrc })) {
      if (freeFinance.length >= freeLimit) break;
      if (!usedIds.has(item.id)) {
        freeFinance.push(item);
        usedIds.add(item.id);
      }
    }
  }
  const lastFinSrc = freeFinance.length ? freeFinance[freeFinance.length - 1]?.source || "" : "";
  const remFinPrimary = interleaveBySource(
    primaryLeads.filter((item) => !usedIds.has(item.id)),
    { avoidFirstSource: lastFinSrc }
  );
  const maskedFinance = [];
  for (const item of remFinPrimary) {
    if (maskedFinance.length >= teaserLimit) break;
    if (!usedIds.has(item.id)) {
      maskedFinance.push(item);
      usedIds.add(item.id);
    }
  }
  return { freeFinance, maskedFinance, totalAvailable: allFin.length };
}
__name(getTodayOrderedFinanceBriefing, "getTodayOrderedFinanceBriefing");
async function getTodayLockedFinanceStats(env, lang = "en") {
  const quotas = getQuotas(env);
  const since24h = new Date(Date.now() - 24 * 3600 * 1e3).toISOString();
  let windowHours = 24;
  let rows = (await env.DB.prepare(
    `SELECT source, COUNT(*) as cnt FROM articles
         WHERE category = 'finance' AND published_at >= ?
         GROUP BY source ORDER BY cnt DESC`
  ).bind(since24h).all()).results || [];
  let totalFin = rows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  if (totalFin <= quotas.finance) {
    windowHours = 48;
    const since48h = new Date(Date.now() - 48 * 3600 * 1e3).toISOString();
    rows = (await env.DB.prepare(
      `SELECT source, COUNT(*) as cnt FROM articles
           WHERE category = 'finance' AND published_at >= ?
           GROUP BY source ORDER BY cnt DESC`
    ).bind(since48h).all()).results || [];
    totalFin = rows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  }
  const lockedFinanceCount = Math.max(0, totalFin - quotas.finance);
  const breakdownParts = [];
  for (const row of rows.slice(0, 4)) {
    const cnt = Number(row.cnt || 0);
    if (cnt > 0) {
      breakdownParts.push(`${localizeSource(row.source, lang)} <code>${cnt}</code>`);
    }
  }
  return {
    windowHours,
    totalFinance: totalFin,
    lockedFinanceCount,
    breakdownText: breakdownParts.join(" \xB7 ")
  };
}
__name(getTodayLockedFinanceStats, "getTodayLockedFinanceStats");
async function getTodayLockedStats(env, lang = "en") {
  const quotas = getQuotas(env);
  const since24h = new Date(Date.now() - 24 * 3600 * 1e3).toISOString();
  let windowHours = 24;
  let premRows = (await env.DB.prepare(
    `SELECT source, COUNT(*) as cnt FROM articles
       WHERE category = 'news' AND is_premium = 1 AND published_at >= ?
       GROUP BY source ORDER BY cnt DESC`
  ).bind(since24h).all()).results || [];
  let totalPrem = premRows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  if (totalPrem <= quotas.premium) {
    windowHours = 48;
    const since48h = new Date(Date.now() - 48 * 3600 * 1e3).toISOString();
    premRows = (await env.DB.prepare(
      `SELECT source, COUNT(*) as cnt FROM articles
         WHERE category = 'news' AND is_premium = 1 AND published_at >= ?
         GROUP BY source ORDER BY cnt DESC`
    ).bind(since48h).all()).results || [];
    totalPrem = premRows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  }
  const lockedPremiumCount = Math.max(0, totalPrem - quotas.premium);
  const breakdownParts = [];
  for (const row of premRows.slice(0, 4)) {
    const cnt = Number(row.cnt || 0);
    if (cnt > 0) {
      breakdownParts.push(`${localizeSource(row.source, lang)} <code>${cnt}</code>`);
    }
  }
  return {
    windowHours,
    totalPremium: totalPrem,
    lockedPremiumCount,
    breakdownText: breakdownParts.join(" \xB7 ")
  };
}
__name(getTodayLockedStats, "getTodayLockedStats");
async function getSystemState(env, key, defaultVal = "") {
  const row = await env.DB.prepare("SELECT value FROM system_state WHERE key = ?").bind(key).first();
  return row ? row.value : defaultVal;
}
__name(getSystemState, "getSystemState");
async function setSystemState(env, key, value) {
  const now = (/* @__PURE__ */ new Date()).toISOString();
  await env.DB.prepare(
    `INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)
     ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at`
  ).bind(key, String(value), now).run();
}
__name(setSystemState, "setSystemState");
async function saveChannelWaveSnapshot(env, snapshot) {
  const waveId = String(snapshot?.waveId || "").replace(/[^A-Za-z0-9]/g, "");
  if (!env?.DB || !waveId) return false;
  try {
    const payload = JSON.stringify({ ...snapshot, waveId });
    await setSystemState(env, `ch_wave_${waveId}`, payload);
    const cutoffIso = new Date(Date.now() - 14 * 24 * 3600 * 1e3).toISOString();
    await env.DB.prepare("DELETE FROM system_state WHERE key LIKE 'ch_wave_%' AND updated_at < ?").bind(cutoffIso).run();
    return true;
  } catch {
    return false;
  }
}
__name(saveChannelWaveSnapshot, "saveChannelWaveSnapshot");
async function getChannelWaveSnapshot(env, waveId) {
  const cleanId = String(waveId || "").replace(/[^A-Za-z0-9]/g, "");
  if (!env?.DB || !cleanId) return null;
  try {
    const raw = await getSystemState(env, `ch_wave_${cleanId}`, "");
    if (!raw || raw[0] !== "{") return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || !parsed.kind) return null;
    return parsed;
  } catch {
    return null;
  }
}
__name(getChannelWaveSnapshot, "getChannelWaveSnapshot");
async function getArticlesByIds(env, ids = []) {
  if (!env?.DB || !Array.isArray(ids) || !ids.length) return [];
  const uniqueIds = [...new Set(ids.map((x) => String(x || "").trim()).filter(Boolean))].slice(0, 40);
  if (!uniqueIds.length) return [];
  const placeholders = uniqueIds.map(() => "?").join(", ");
  const res = await env.DB.prepare(`SELECT * FROM articles WHERE id IN (${placeholders})`).bind(...uniqueIds).all();
  const byId = new Map((res.results || []).map((row) => [String(row.id), row]));
  return uniqueIds.map((id) => byId.get(id)).filter(Boolean);
}
__name(getArticlesByIds, "getArticlesByIds");
async function getFoundingSoldCount(env) {
  const raw = await getSystemState(env, "founding_sold_count", "0");
  return parseInt(raw, 10) || 0;
}
__name(getFoundingSoldCount, "getFoundingSoldCount");
async function incrementFoundingSoldCount(env) {
  const current = await getFoundingSoldCount(env);
  await setSystemState(env, "founding_sold_count", String(current + 1));
  return current + 1;
}
__name(incrementFoundingSoldCount, "incrementFoundingSoldCount");
async function getArchiveLibraryPage(env, { track = "ai", page = 1, pageSize = 8, sort = "latest" } = {}) {
  const isFinance = track === "finance" || track === "fin";
  const safeTrack = isFinance ? "finance" : "ai";
  const whereSql = isFinance ? "category = 'finance'" : "category = 'news'";
  const safeSize = Math.min(12, Math.max(4, Number(pageSize) || 8));
  const countRow = await env.DB.prepare(`SELECT COUNT(*) as c FROM articles WHERE ${whereSql}`).first();
  const total = Number(countRow?.c || 0);
  const totalPages = Math.max(1, Math.ceil(total / safeSize));
  const safePage = Math.min(Math.max(1, Number(page) || 1), totalPages);
  const offset = (safePage - 1) * safeSize;
  const safeSort = sort === "score" ? "score" : "latest";
  const orderSql = safeSort === "score" ? "COALESCE(quality_score, 0) DESC, published_at DESC" : "published_at DESC, COALESCE(quality_score, 0) DESC";
  const rowsRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE ${whereSql}
     ORDER BY ${orderSql}
     LIMIT ? OFFSET ?`
  ).bind(safeSize, offset).all();
  return {
    track: safeTrack,
    sort: safeSort,
    page: safePage,
    pageSize: safeSize,
    total,
    totalPages,
    items: rowsRes.results || []
  };
}
__name(getArchiveLibraryPage, "getArchiveLibraryPage");
async function searchArticles(env, query, limit = 12, { trackFilter = "all" } = {}) {
  const q = `%${String(query || "").trim()}%`;
  let catClause = "";
  if (trackFilter === "finance") {
    catClause = "AND category = 'finance' ";
  } else if (trackFilter === "ai") {
    catClause = "AND category = 'news' ";
  }
  const res = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE (title_en LIKE ? OR title_zh LIKE ? OR summary_en LIKE ? OR summary_zh LIKE ? OR source LIKE ?)
     ${catClause}ORDER BY COALESCE(quality_score, 0) DESC, is_premium DESC, published_at DESC
     LIMIT ?`
  ).bind(q, q, q, q, q, limit).all();
  return res.results || [];
}
__name(searchArticles, "searchArticles");

// src/telegram.js
function escapeHtml(str = "") {
  return String(str || "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}
__name(escapeHtml, "escapeHtml");
async function tgCall(env, method, payload = {}) {
  const token = String(env.TG_BOT_TOKEN || "").trim();
  if (!token) {
    throw new Error("TG_BOT_TOKEN secret is not configured");
  }
  const url = `https://api.telegram.org/bot${token}/${method}`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const data = await res.json().catch(() => ({ ok: false, description: `HTTP ${res.status}` }));
  if (!data.ok) {
    console.error(`[Telegram API Error] ${method}:`, JSON.stringify(data));
  }
  return data;
}
__name(tgCall, "tgCall");
async function sendMessage(env, chatId, text, options = {}) {
  return tgCall(env, "sendMessage", {
    chat_id: chatId,
    text,
    parse_mode: "HTML",
    link_preview_options: { is_disabled: true },
    ...options
  });
}
__name(sendMessage, "sendMessage");
async function editMessageText(env, chatId, messageId, text, options = {}) {
  return tgCall(env, "editMessageText", {
    chat_id: chatId,
    message_id: messageId,
    text,
    parse_mode: "HTML",
    link_preview_options: { is_disabled: true },
    ...options
  });
}
__name(editMessageText, "editMessageText");
async function editMessageReplyMarkup(env, chatId, messageId, replyMarkup) {
  return tgCall(env, "editMessageReplyMarkup", {
    chat_id: chatId,
    message_id: messageId,
    reply_markup: replyMarkup
  });
}
__name(editMessageReplyMarkup, "editMessageReplyMarkup");
function getVisibleHtmlLength(html = "") {
  return String(html || "").replace(/<[^>]+>/g, "").replaceAll("&amp;", "&").replaceAll("&lt;", "<").replaceAll("&gt;", ">").replaceAll("&quot;", '"').replaceAll("&#39;", "'").length;
}
__name(getVisibleHtmlLength, "getVisibleHtmlLength");
function buildImageCdnCandidates(photoUrl = "") {
  const primary = String(photoUrl || "").trim();
  if (!primary) return [];
  const out = [primary];
  const imgMatch = primary.match(/\/images\/([A-Za-z0-9_.\-/]+?)(?:\?.*)?$/);
  if (imgMatch && imgMatch[1]) {
    const rel = imgMatch[1].replace(/^\/+/, "");
    out.push(`https://cdn.jsdelivr.net/gh/AInextday-ctrl/ai-news-radar@main/public/images/${rel}`);
    out.push(`https://raw.githubusercontent.com/AInextday-ctrl/ai-news-radar/main/public/images/${rel}`);
  }
  return [...new Set(out)];
}
__name(buildImageCdnCandidates, "buildImageCdnCandidates");
async function fetchImageBytesWithCdnFallback(photoUrl = "") {
  const candidates = buildImageCdnCandidates(photoUrl);
  let lastStatus = 0;
  for (const url of candidates) {
    try {
      const imgRes = await fetch(url, {
        headers: {
          Accept: "image/*",
          "User-Agent": "Mozilla/5.0 (compatible; AINewsRadarWorker/1.0)"
        }
      });
      lastStatus = Number(imgRes?.status || 0);
      const ctype = String(imgRes?.headers?.get?.("content-type") || "").toLowerCase();
      if (!imgRes?.ok || !ctype.startsWith("image/")) continue;
      const bytes = await imgRes.arrayBuffer();
      if (bytes && bytes.byteLength >= 1024) {
        return { bytes, contentType: ctype, url };
      }
    } catch {
    }
  }
  return { bytes: null, contentType: "", status: lastStatus };
}
__name(fetchImageBytesWithCdnFallback, "fetchImageBytesWithCdnFallback");
async function sendPhoto(env, chatId, photoUrl, caption = "", options = {}) {
  const token = String(env.TG_BOT_TOKEN || "").trim();
  const raw = String(caption || "");
  let safeCaption = raw;
  if (getVisibleHtmlLength(raw) > 1020) {
    const plain = raw.replace(/<[^>]+>/g, "");
    safeCaption = escapeHtml(plain.length > 1015 ? `${plain.slice(0, 1015)}...` : plain);
  }
  const res = await tgCall(env, "sendPhoto", {
    chat_id: chatId,
    photo: photoUrl,
    caption: safeCaption,
    parse_mode: "HTML",
    ...options
  });
  if (res?.ok || !/^https?:\/\//i.test(String(photoUrl || ""))) {
    return res;
  }
  try {
    const fetched = await fetchImageBytesWithCdnFallback(photoUrl);
    if (!fetched?.bytes || !token) {
      return res;
    }
    const form = new FormData();
    form.append("chat_id", String(chatId));
    form.append("caption", safeCaption);
    form.append("parse_mode", "HTML");
    for (const [k, v] of Object.entries(options || {})) {
      if (v === void 0 || v === null) continue;
      form.append(k, typeof v === "object" ? JSON.stringify(v) : String(v));
    }
    const ext = fetched.contentType.includes("png") ? "png" : fetched.contentType.includes("webp") ? "webp" : "jpg";
    form.append("photo", new Blob([fetched.bytes], { type: fetched.contentType }), `banner.${ext}`);
    const tgUrl = `https://api.telegram.org/bot${token}/sendPhoto`;
    const upRes = await fetch(tgUrl, { method: "POST", body: form });
    const upData = await upRes.json().catch(() => ({ ok: false, description: `HTTP ${upRes.status}` }));
    if (!upData.ok) {
      console.error("[Telegram API Error] sendPhoto(multipart):", JSON.stringify(upData));
    }
    return upData;
  } catch (err) {
    console.error("[Telegram sendPhoto multipart fallback error]:", err?.message || err);
    return res;
  }
}
__name(sendPhoto, "sendPhoto");
async function sendRichPhotoOrMessage(env, chatId, text, { photoUrl = "", fallbackPhotoUrl = "", ...options } = {}) {
  const candidates = [];
  for (const raw of [photoUrl, fallbackPhotoUrl]) {
    const u = String(raw || "").trim();
    if (/^https?:\/\//i.test(u) && !candidates.includes(u)) {
      candidates.push(u);
    }
  }
  const visibleLen = getVisibleHtmlLength(text);
  if (visibleLen <= 1010 && candidates.length > 0) {
    for (const url of candidates) {
      const res = await sendPhoto(env, chatId, url, text, options);
      if (res?.ok) return res;
    }
  }
  if (visibleLen > 1010 && candidates.length > 0) {
    const previewRes = await sendMessage(env, chatId, text, {
      ...options,
      link_preview_options: {
        is_disabled: false,
        url: candidates[0],
        prefer_large_media: true,
        show_above_text: true
      }
    });
    if (previewRes?.ok) return previewRes;
  }
  return sendMessage(env, chatId, text, options);
}
__name(sendRichPhotoOrMessage, "sendRichPhotoOrMessage");
async function sendVideo(env, chatId, videoUrl, caption = "", options = {}) {
  const safeCaption = caption.length > 1020 ? `${caption.slice(0, 1015)}...` : caption;
  return tgCall(env, "sendVideo", {
    chat_id: chatId,
    video: videoUrl,
    caption: safeCaption,
    parse_mode: "HTML",
    supports_streaming: true,
    ...options
  });
}
__name(sendVideo, "sendVideo");
async function sendMediaGroup(env, chatId, photoUrls = [], options = {}) {
  const media = photoUrls.slice(0, 6).map((url) => ({ type: "photo", media: url }));
  if (!media.length) return { ok: true };
  return tgCall(env, "sendMediaGroup", {
    chat_id: chatId,
    media,
    ...options
  });
}
__name(sendMediaGroup, "sendMediaGroup");
async function answerCallbackQuery(env, callbackQueryId, text = "", showAlert = false) {
  return tgCall(env, "answerCallbackQuery", {
    callback_query_id: callbackQueryId,
    text: text ? String(text).slice(0, 195) : void 0,
    show_alert: showAlert
  });
}
__name(answerCallbackQuery, "answerCallbackQuery");
async function pinChatMessage(env, chatId, messageId, disableNotification = true) {
  return tgCall(env, "pinChatMessage", {
    chat_id: chatId,
    message_id: messageId,
    disable_notification: disableNotification
  });
}
__name(pinChatMessage, "pinChatMessage");
async function createSingleUseInviteLink(env, chatId, name = "VIP Access") {
  return tgCall(env, "createChatInviteLink", {
    chat_id: chatId,
    name,
    creates_join_request: true,
    expire_date: Math.floor(Date.now() / 1e3) + 3600 * 24
  });
}
__name(createSingleUseInviteLink, "createSingleUseInviteLink");
async function approveJoinRequest(env, chatId, userId) {
  return tgCall(env, "approveChatJoinRequest", {
    chat_id: chatId,
    user_id: userId
  });
}
__name(approveJoinRequest, "approveJoinRequest");
async function declineJoinRequest(env, chatId, userId) {
  return tgCall(env, "declineChatJoinRequest", {
    chat_id: chatId,
    user_id: userId
  });
}
__name(declineJoinRequest, "declineJoinRequest");
async function kickWithoutPermanentBan(env, chatId, userId) {
  await tgCall(env, "banChatMember", { chat_id: chatId, user_id: userId });
  await tgCall(env, "unbanChatMember", { chat_id: chatId, user_id: userId, only_if_banned: true });
}
__name(kickWithoutPermanentBan, "kickWithoutPermanentBan");
async function registerBotMenuButton(env) {
  const cfg = getMiniAppConfig(env);
  const isFin = cfg.track === "finance";
  return tgCall(env, "setChatMenuButton", {
    menu_button: {
      type: "web_app",
      text: isFin ? "\u{1F3DB}\uFE0F Reading Hall" : "\u{1F4DA} Reading Hall",
      web_app: { url: `${cfg.readerUrl}?bot=${cfg.track}` }
    }
  });
}
__name(registerBotMenuButton, "registerBotMenuButton");
async function registerLocalizedBotCommands(env) {
  const results = [];
  for (const [langCode, commands] of Object.entries(LOCALIZED_COMMANDS)) {
    const payload = { commands };
    if (langCode) payload.language_code = langCode;
    results.push(await tgCall(env, "setMyCommands", payload));
  }
  return results;
}
__name(registerLocalizedBotCommands, "registerLocalizedBotCommands");
async function applyChannelAndBotBranding(env, { title, description, shortDescription, botDescription, avatarUrl } = {}) {
  const results = {};
  if (env.TG_PUBLIC_CHAT_ID && title) {
    results.chatTitle = await tgCall(env, "setChatTitle", {
      chat_id: env.TG_PUBLIC_CHAT_ID,
      title: String(title).slice(0, 128)
    });
  }
  if (env.TG_PUBLIC_CHAT_ID && description) {
    results.chatDescription = await tgCall(env, "setChatDescription", {
      chat_id: env.TG_PUBLIC_CHAT_ID,
      description: String(description).slice(0, 255)
    });
  }
  const token = String(env.TG_BOT_TOKEN || "").trim();
  if (env.TG_PUBLIC_CHAT_ID && avatarUrl && token) {
    try {
      const fetched = await fetchImageBytesWithCdnFallback(avatarUrl);
      if (fetched?.bytes) {
        const form = new FormData();
        form.append("chat_id", String(env.TG_PUBLIC_CHAT_ID));
        form.append("photo", new Blob([fetched.bytes], { type: fetched.contentType || "image/jpeg" }), "avatar.jpg");
        const tgResp = await fetch(`https://api.telegram.org/bot${token}/setChatPhoto`, {
          method: "POST",
          body: form
        });
        results.chatPhoto = await tgResp.json().catch(() => ({ ok: tgResp.ok }));
      } else {
        results.chatPhoto = { ok: false, status: fetched?.status || 0 };
      }
    } catch (err) {
      results.chatPhoto = { ok: false, error: err?.message || String(err) };
    }
  }
  if (shortDescription || description) {
    results.botShortDesc = await tgCall(env, "setMyShortDescription", {
      short_description: String(shortDescription || description).slice(0, 120)
    });
  }
  if (botDescription || description) {
    results.botDesc = await tgCall(env, "setMyDescription", {
      description: String(botDescription || description).slice(0, 512)
    });
  }
  return results;
}
__name(applyChannelAndBotBranding, "applyChannelAndBotBranding");

// src/formatter.js
function applyCjkSpacing(text = "") {
  let s = String(text || "");
  if (!s) return "";
  s = s.replace(/([\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af])([A-Za-z0-9])/g, "$1 $2");
  s = s.replace(/([A-Za-z0-9%$€£¥])([\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af])/g, "$1 $2");
  s = s.replace(/[ \t]{2,}/g, " ");
  return s.trim();
}
__name(applyCjkSpacing, "applyCjkSpacing");
function splitIntoAiryParagraphs(rawText = "", lang = "en") {
  const normalized = String(rawText || "").replace(/\r\n/g, "\n").replace(/\u3000/g, " ").trim();
  if (!normalized) return [];
  const cjk = isCjkLang(lang);
  const maxCharsPerPara = cjk ? 110 : 250;
  const initialBlocks = normalized.split(/\n+/).map((p) => {
    const cleaned = p.replace(/\s+/g, " ").trim();
    return cjk ? applyCjkSpacing(cleaned) : cleaned;
  }).filter(Boolean);
  const airy = [];
  for (const block of initialBlocks) {
    if (/^[•·▪▸\-*]\s+/.test(block) || block.length <= maxCharsPerPara) {
      airy.push(block);
      continue;
    }
    const sentences = cjk ? block.match(/[^。！？!?]+[。！？!?]*["”’」』）)]*/g) || [block] : block.match(/[^.!?]+[.!?]+["”’)\]]*\s*|[^.!?]+$/g) || [block];
    let buf = "";
    for (const rawSentence of sentences) {
      const s = rawSentence.trim();
      if (!s) continue;
      const sep = cjk ? "" : buf ? " " : "";
      if (buf && buf.length + sep.length + s.length > maxCharsPerPara) {
        airy.push(buf.trim());
        buf = s;
      } else {
        buf = `${buf}${sep}${s}`;
      }
    }
    if (buf.trim()) {
      airy.push(buf.trim());
    }
  }
  return airy;
}
__name(splitIntoAiryParagraphs, "splitIntoAiryParagraphs");
function formatSingleBulletHtml(rawBullet = "", lang = "en") {
  const cjk = isCjkLang(lang);
  const text = cjk ? applyCjkSpacing(rawBullet) : String(rawBullet || "").trim();
  if (!text) return "";
  const zhTag = text.match(/^【([^】]{2,12})】\s*(.+)$/);
  if (zhTag) {
    return `<b>${escapeHtml(zhTag[1])}</b>\uFF5C${escapeHtml(zhTag[2])}`;
  }
  const enBracket = text.match(/^\[([^\]]{2,22})\]\s*(.+)$/);
  if (enBracket) {
    return `<b>${escapeHtml(enBracket[1])}</b> \xB7 ${escapeHtml(enBracket[2])}`;
  }
  const colonTag = text.match(/^([^:：]{2,22})[:：]\s*(.+)$/);
  if (colonTag) {
    return `<b>${escapeHtml(colonTag[1])}</b>\uFF5C${escapeHtml(colonTag[2])}`;
  }
  return escapeHtml(text);
}
__name(formatSingleBulletHtml, "formatSingleBulletHtml");
function formatArticleCaptionHtml({
  badge = "\u26A1",
  sourceName = "",
  pubDate = "",
  title = "",
  bullets = [],
  takeawaysLabel = "\u{1F4A1} <b>Key Takeaways</b>",
  lang = "en",
  qualityScore = 0,
  readMinutes = 0
}) {
  const cjk = isCjkLang(lang);
  const cleanTitle = cjk ? applyCjkSpacing(title) : String(title || "").trim();
  const shortDate = String(pubDate || "").replace(/^\d{4}-/, "");
  const qNum = Number(qualityScore || 0);
  const qPill = qNum > 0 ? ` \xB7 \u2B50${Math.round(qNum)}` : "";
  const minNum = Number(readMinutes || 0);
  const readPill = minNum > 0 ? cjk ? ` \xB7 \u7EA6 ${minNum} \u5206\u949F` : ` \xB7 ${minNum}m read` : "";
  const header = `${badge} <b>${escapeHtml(sourceName)}</b><code>${escapeHtml(qPill)}${escapeHtml(readPill)} \xB7 ${escapeHtml(shortDate)} UTC</code>
<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>
<b>${escapeHtml(cleanTitle)}</b>`;
  if (!bullets || !bullets.length) {
    return header.slice(0, 1010);
  }
  const markers = ["\u2460", "\u2461", "\u2462"];
  const bulletLines = [];
  for (let i = 0; i < Math.min(3, bullets.length); i += 1) {
    const formatted = formatSingleBulletHtml(bullets[i], lang);
    if (!formatted) continue;
    const line = `${markers[i] || "\u25B8"} ${formatted}`;
    const candidate = `${header}

<blockquote>${takeawaysLabel}

${[...bulletLines, line].join("\n\n")}</blockquote>`;
    if (candidate.length <= 1005) {
      bulletLines.push(line);
    }
  }
  if (!bulletLines.length) {
    return header.slice(0, 1010);
  }
  return `${header}

<blockquote>${takeawaysLabel}

${bulletLines.join("\n\n")}</blockquote>`;
}
__name(formatArticleCaptionHtml, "formatArticleCaptionHtml");
function formatBodyParagraphHtml(p, { lang, isLead = false }) {
  const cjk = isCjkLang(lang);
  const clean = String(p || "").trim();
  if (!clean) return "";
  const bulletMatch = clean.match(/^[•·▪▸\-*]\s+(.+)$/);
  if (bulletMatch) {
    return `  \u2022 ${escapeHtml(bulletMatch[1])}`;
  }
  const maxHeadingLen = cjk ? 28 : 65;
  const endsWithSentencePunct = /[。！？.!?;；:：]$/.test(clean);
  if (!isLead && clean.length >= 4 && clean.length <= maxHeadingLen && !endsWithSentencePunct) {
    return `<b>\u25B8 ${escapeHtml(clean)}</b>`;
  }
  if (isLead) {
    return cjk ? `\u258E ${escapeHtml(clean)}` : `<i>${escapeHtml(clean)}</i>`;
  }
  return escapeHtml(clean);
}
__name(formatBodyParagraphHtml, "formatBodyParagraphHtml");
function paginateArticleBody({
  rawBody = "",
  lang = "en",
  sourceName = "",
  page = 1,
  includeHeaderHtml = ""
}) {
  const paragraphs = splitIntoAiryParagraphs(rawBody, lang);
  const cjk = isCjkLang(lang);
  const sectionTitle = cjk ? "<b>\u258D\u6DF1\u5EA6\u6B63\u6587</b>" : "<b>\u258DFULL REPORT</b>";
  if (!paragraphs.length) {
    return { html: includeHeaderHtml || "", page: 1, totalPages: 1 };
  }
  const pageCharBudget = cjk ? 3100 : 3300;
  const maxParagraphsPerPage = 28;
  const pages = [];
  let current = [];
  let currentLen = 0;
  for (let i = 0; i < paragraphs.length; i += 1) {
    const p = paragraphs[i];
    const pLen = p.length;
    if (current.length > 0 && (currentLen + pLen > pageCharBudget || current.length >= maxParagraphsPerPage)) {
      pages.push(current);
      current = [{ text: p, globalIdx: i }];
      currentLen = pLen;
    } else {
      current.push({ text: p, globalIdx: i });
      currentLen += pLen;
    }
  }
  if (current.length) pages.push(current);
  const totalPages = Math.max(1, pages.length);
  const safePage = Math.min(Math.max(1, Number(page) || 1), totalPages);
  const pageItems = pages[safePage - 1] || [];
  const pageBadge = totalPages > 1 ? `   <code>${safePage} / ${totalPages}</code>` : "";
  const headerBlock = includeHeaderHtml && safePage === 1 ? `${includeHeaderHtml}

<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>

${sectionTitle}${pageBadge}

` : `${sectionTitle}${pageBadge}

`;
  const renderedLines = [];
  for (let i = 0; i < pageItems.length; i += 1) {
    const item = pageItems[i];
    const isLead = item.globalIdx === 0 && paragraphs.length >= 2;
    const isBullet = /^[•·▪▸\-*]\s+/.test(item.text);
    const prevWasBullet = i > 0 && /^[•·▪▸\-*]\s+/.test(pageItems[i - 1].text);
    const htmlPara = formatBodyParagraphHtml(item.text, { lang, isLead });
    if (i > 0) {
      renderedLines.push(isBullet && prevWasBullet ? "\n" : "\n\n");
    }
    renderedLines.push(htmlPara);
  }
  const footer = sourceName ? `

<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>
<i>\u{1F4E1} AI News Radar \xB7 ${cjk ? "\u6765\u6E90" : "Source"}: ${escapeHtml(sourceName)}</i>` : "";
  const full = `${headerBlock}${renderedLines.join("")}${footer}`;
  return {
    html: full.length > 3950 ? `${full.slice(0, 3945)}...` : full,
    page: safePage,
    totalPages
  };
}
__name(paginateArticleBody, "paginateArticleBody");
function stripRedundantTweetPrefix(text = "", { name = "", handle = "" } = {}) {
  let out = String(text || "").replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X").trim();
  if (!out) return "";
  const bareHandle = String(handle || "").replace(/^@/, "").trim();
  const candidates = [String(name || "").trim(), String(handle || "").trim(), bareHandle].filter(Boolean);
  for (let pass = 0; pass < 2; pass += 1) {
    let changed = false;
    for (const c of candidates) {
      const escaped = c.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const re = new RegExp(`^${escaped}\\s*[:\uFF1A\\-\u2013\u2014\xB7]\\s*`, "i");
      if (re.test(out)) {
        out = out.replace(re, "").trim();
        changed = true;
      }
    }
    if (!changed) break;
  }
  return out;
}
__name(stripRedundantTweetPrefix, "stripRedundantTweetPrefix");
function formatTweetCardHtml({
  xMeta = {},
  body = "",
  pubDate = "",
  lang = "en",
  showOriginalEn = false,
  sampleBanner = "",
  hasCover = false,
  mediaCount = 0
} = {}) {
  const cjk = isCjkLang(lang);
  const name = String(xMeta.name || "AI Leader").replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X").trim();
  const handle = String(xMeta.handle || "").trim();
  const verifiedBadge = xMeta.verified ? " \u2611\uFE0F" : "";
  const handleHtml = handle ? `  <code>${escapeHtml(handle)}</code>` : "";
  const shortDate = String(pubDate || "").slice(5, 16).replace("T", " ").replace(/^\d{4}-/, "");
  const hasVideo = Boolean(xMeta.has_video || xMeta.video_url);
  const totalPhotos = Math.max(Number(mediaCount) || 0, hasCover ? 1 : 0);
  const rawBody = String(body || "");
  const isLaunchOrTech = /\b(release|launch|open[- ]source|github|benchmark|swe-bench|agent|weights|api|claude|gpt|gemini|deepseek)\b|开源|发布|上线|基准/i.test(rawBody);
  let modeLabel = cjk ? "\u{1F9E0} X \u524D\u6CBF\u6D1E\u5BDF" : "\u{1F9E0} X Leader Insight";
  if (showOriginalEn) {
    modeLabel = cjk ? "\u{1F524} X \u82F1\u6587\u539F\u6587" : "X Original";
  } else if (hasVideo) {
    modeLabel = cjk ? "\u{1F3AC} X \u89C6\u9891\u5B9E\u6D4B" : "\u{1F3AC} X Video Demo";
  } else if (totalPhotos > 1) {
    modeLabel = cjk ? `\u{1F5BC}\uFE0F X \u591A\u56FE\u62C6\u89E3 (${totalPhotos}P)` : `\u{1F5BC}\uFE0F X Visual Thread (${totalPhotos}P)`;
  } else if (totalPhotos === 1) {
    modeLabel = cjk ? "\u{1F4F8} X \u73B0\u573A\u56FE\u6587" : "\u{1F4F8} X Visual Post";
  } else if (isLaunchOrTech) {
    modeLabel = cjk ? "\u{1F680} X \u91CD\u78C5\u5B9E\u6218" : "\u{1F680} X Launch & Tech";
  }
  const datePart = shortDate ? ` \xB7 ${escapeHtml(shortDate)} UTC` : "";
  const headerHtml = `\u{1F5E3}\uFE0F <b>${escapeHtml(name)}</b>${verifiedBadge}${handleHtml}
<code>${modeLabel}${datePart}</code>`;
  const cleanedBody = stripRedundantTweetPrefix(body, { name, handle });
  const paras = splitIntoAiryParagraphs(cleanedBody, showOriginalEn ? "en" : lang);
  const bodyHtml = paras.length ? paras.map((p) => escapeHtml(p)).join("\n\n") : escapeHtml(cjk ? applyCjkSpacing(cleanedBody) : cleanedBody);
  const metricParts = [];
  if (xMeta.likes) metricParts.push(`\u2764\uFE0F ${escapeHtml(xMeta.likes)}`);
  if (xMeta.retweets) metricParts.push(`\u{1F501} ${escapeHtml(xMeta.retweets)}`);
  if (xMeta.comments) metricParts.push(`\u{1F4AC} ${escapeHtml(xMeta.comments)}`);
  if (xMeta.views) metricParts.push(`\u{1F441}\uFE0F ${escapeHtml(xMeta.views)}`);
  const metricsLine = metricParts.length ? `

<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>
${metricParts.join("   ")}` : "";
  const footerLine = `

<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>
<i>\u{1F4E1} AI News Radar \xB7 ${cjk ? "\u9AD8\u4EF7\u503C X \u7CBE\u9009" : "Curated X Voice"}${handle ? ` (${escapeHtml(handle)})` : ""}</i>`;
  const bannerHtml = sampleBanner ? `
${sampleBanner.trim()}` : "";
  const fullText = `${headerHtml}
<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>

${bodyHtml}${metricsLine}${bannerHtml}${footerLine}`;
  return {
    headerHtml,
    bodyHtml,
    metricsLine,
    footerLine,
    fullText: fullText.length > 3950 ? `${fullText.slice(0, 3945)}...` : fullText
  };
}
__name(formatTweetCardHtml, "formatTweetCardHtml");
var TRACK_DIVIDER_AI = "<code>\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0\u25B0</code>";
var TRACK_DIVIDER_FINANCE = "<code>\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550</code>";
function formatEditorialListItem({ index, sourceName, title, url, lang = "en", track = "" }) {
  const num = String(index).padStart(2, "0");
  const cleanTitle = isCjkLang(lang) ? applyCjkSpacing(title) : String(title || "").trim();
  const prefix = track === "finance" ? `\u{1F7E1} <b>[${num}]</b>` : track === "ai" ? `\u{1F539} <b>${num}</b>` : `<b>${num}</b>`;
  return `${prefix}  ${escapeHtml(sourceName)}
<a href="${url}">${escapeHtml(cleanTitle)}</a>`;
}
__name(formatEditorialListItem, "formatEditorialListItem");
function formatVipHeadlineItem({ sourceName, title, url, lang = "en", maxLen = 0 }) {
  const cjk = isCjkLang(lang);
  let cleanTitle = cjk ? applyCjkSpacing(title) : String(title || "").trim();
  if (maxLen > 0 && cleanTitle.length > maxLen) {
    cleanTitle = `${cleanTitle.slice(0, maxLen - 1).trim()}\u2026`;
  }
  return `\u{1F512} <b>${escapeHtml(sourceName)}</b> \xB7 <a href="${url}">${escapeHtml(cleanTitle)}</a>`;
}
__name(formatVipHeadlineItem, "formatVipHeadlineItem");
function parseJsonArray(raw) {
  try {
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}
__name(parseJsonArray, "parseJsonArray");
function normalizeArticleImageUrl(env, imgUrl) {
  const s = String(imgUrl || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://")) return s;
  const base = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  return `${base}${s.startsWith("/") ? "" : "/"}${s}`;
}
__name(normalizeArticleImageUrl, "normalizeArticleImageUrl");
function parseArticleToolMeta(article, fallbackRank = 1) {
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object") {
      return {
        ...parsed,
        rank: Number(parsed.rank) || fallbackRank,
        total: Number(parsed.total) || 0,
        platform: String(parsed.platform || article?.source || "AI Radar").replace(/^24h Surging ·\s*/i, ""),
        metric_en: String(parsed.metric_en || "24h Surging"),
        metric_zh: String(parsed.metric_zh || "24h \u98D9\u5347"),
        sector_en: String(parsed.sector_en || "AI Tool"),
        sector_zh: String(parsed.sector_zh || "AI \u5DE5\u5177")
      };
    }
  } catch {
  }
  return {
    rank: fallbackRank,
    total: 0,
    platform: String(article?.source || "GitHub").replace(/^24h Surging ·\s*/i, ""),
    metric_en: "24h Surging",
    metric_zh: "24h \u98D9\u5347",
    sector_en: "AI Tool",
    sector_zh: "AI \u5DE5\u5177"
  };
}
__name(parseArticleToolMeta, "parseArticleToolMeta");
function isFreeSampleItem(article) {
  if (!article) return false;
  const meta = parseArticleToolMeta(article, 1);
  if (article.category === "tools") return meta.rank === 10;
  if (["freebies", "consumer_ai"].includes(article.category)) {
    return meta.total > 0 && meta.rank === meta.total;
  }
  return false;
}
__name(isFreeSampleItem, "isFreeSampleItem");
function isCreditUnlockableCategory(category) {
  return category === "news" || category === "finance";
}
__name(isCreditUnlockableCategory, "isCreditUnlockableCategory");
function parseXArticleMeta(article) {
  const topVideoUrl = String(article?.video_url || "").trim();
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object" && (parsed.name || parsed.handle)) {
      const vid = String(parsed.video_url || topVideoUrl || "").trim();
      return {
        name: String(parsed.name || "AI Leader").replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X"),
        handle: String(parsed.handle || ""),
        verified: Boolean(parsed.verified),
        video_url: vid,
        has_video: Boolean(parsed.has_video || vid),
        likes: String(parsed.likes || ""),
        retweets: String(parsed.retweets || ""),
        comments: String(parsed.comments || ""),
        views: String(parsed.views || "")
      };
    }
  } catch {
  }
  const src = String(article?.source || "").replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X");
  const hm = src.match(/@[\w_]+/);
  const fallbackAuthor = String(article?.author || "").replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X").replace(/\uD835\uDD4F/g, "X").trim();
  return {
    name: fallbackAuthor || (hm ? hm[0].replace(/^@/, "") : "AI Leader"),
    handle: hm ? hm[0] : "",
    verified: true,
    video_url: topVideoUrl,
    has_video: Boolean(topVideoUrl),
    likes: "",
    retweets: "",
    comments: "",
    views: ""
  };
}
__name(parseXArticleMeta, "parseXArticleMeta");
function extractArticlePlayableVideos(article) {
  const out = [];
  const seen = /* @__PURE__ */ new Set();
  const pushVid = /* @__PURE__ */ __name((raw) => {
    if (!raw) return;
    let url = "";
    let type = "embed";
    let title = "";
    if (typeof raw === "string") {
      url = raw.trim();
    } else if (typeof raw === "object") {
      url = String(raw.url || "").trim();
      type = String(raw.type || "embed").trim().toLowerCase();
      title = String(raw.title || "").trim();
    }
    if (!url || !/^https?:\/\//i.test(url) || seen.has(url)) return;
    if (type !== "mp4" && /\.mp4(?:\?|$)/i.test(url)) type = "mp4";
    seen.add(url);
    out.push({ url, type, title });
  }, "pushVid");
  if (article?.video_url) pushVid(article.video_url);
  for (const v of parseJsonArray(article?.inline_videos)) {
    pushVid(v);
    if (out.length >= 6) break;
  }
  return out;
}
__name(extractArticlePlayableVideos, "extractArticlePlayableVideos");

// src/translator.js
function parseJsonArray2(raw) {
  try {
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}
__name(parseJsonArray2, "parseJsonArray");
function _stripJsonFences(raw = "") {
  const s = String(raw || "").trim();
  const fenced = s.match(/^```(?:json)?\s*([\s\S]*?)\s*```$/i);
  return fenced ? fenced[1].trim() : s;
}
__name(_stripJsonFences, "_stripJsonFences");
function _mapGtxLang(lang) {
  if (lang === "zh-hans") return "zh-CN";
  if (lang === "zh-hant") return "zh-TW";
  return String(lang || "en").split("-")[0] || "en";
}
__name(_mapGtxLang, "_mapGtxLang");
function getTranslateApiKeys(env) {
  const dedicatedRaw = String(env?.TELEGRAM_TRANSLATE_KEY || "").trim();
  const sourceRaw = dedicatedRaw || String(env?.GEMINI_API_KEY || "").trim();
  if (!sourceRaw) return [];
  const keys = sourceRaw.split(/[,\s]+/).map((k) => k.trim()).filter((k) => k && k !== "your_gemini_api_key_here");
  return [...new Set(keys)];
}
__name(getTranslateApiKeys, "getTranslateApiKeys");
async function _callGeminiJson(env, prompt, timeoutMs = 15e3) {
  const keys = getTranslateApiKeys(env);
  if (!keys.length) return null;
  const modelChain = [
    .../* @__PURE__ */ new Set([
      env.GEMINI_MODEL || "gemini-3.5-flash-lite",
      "gemini-3.5-flash-lite",
      "gemini-3.1-flash-lite",
      "gemini-flash-lite-latest",
      "gemini-3-flash-preview"
    ])
  ];
  const badKeys = /* @__PURE__ */ new Set();
  for (const model of modelChain) {
    for (const apiKey of keys) {
      if (badKeys.has(apiKey)) continue;
      const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(apiKey)}`;
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const res = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: {
              temperature: 0.2,
              responseMimeType: "application/json"
            }
          })
        });
        clearTimeout(timer);
        if (res.ok) {
          const data = await res.json();
          const rawText = data?.candidates?.[0]?.content?.parts?.[0]?.text || "";
          if (rawText) {
            return JSON.parse(_stripJsonFences(rawText));
          }
          continue;
        }
        if (res.status === 400 || res.status === 401 || res.status === 403) {
          badKeys.add(apiKey);
          continue;
        }
        if (res.status === 429) {
          continue;
        }
        break;
      } catch {
        clearTimeout(timer);
      }
    }
  }
  return null;
}
__name(_callGeminiJson, "_callGeminiJson");
async function _fallbackTranslateTitlesGtx(items, lang) {
  const results = /* @__PURE__ */ new Map();
  if (!items.length) return results;
  try {
    const tl = _mapGtxLang(lang);
    const sep = "\n[[[SEP]]]\n";
    const joined = items.map((x) => x.sourceTitle).join(sep);
    const url = `https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=${encodeURIComponent(tl)}&dt=t&q=${encodeURIComponent(joined)}`;
    const res = await fetch(url, { method: "GET" });
    if (!res.ok) return results;
    const data = await res.json();
    const fullText = Array.isArray(data?.[0]) ? data[0].map((seg) => seg?.[0] || "").join("") : "";
    const parts = fullText.split(/\s*\[\[\[SEP\]\]\]\s*/);
    if (parts.length === items.length) {
      for (let i = 0; i < items.length; i += 1) {
        const tr = String(parts[i] || "").trim();
        if (tr) results.set(items[i].id, tr);
      }
    }
  } catch {
  }
  return results;
}
__name(_fallbackTranslateTitlesGtx, "_fallbackTranslateTitlesGtx");
async function localizeArticlesBatch(env, articles = [], lang = "en") {
  const resultMap = /* @__PURE__ */ new Map();
  const list = (Array.isArray(articles) ? articles : []).filter((a) => a && a.id);
  if (!list.length) return resultMap;
  const hasTranslateKey = getTranslateApiKeys(env).length > 0;
  const missing = [];
  for (const a of list) {
    const id = String(a.id);
    const fallbackTitle = a.title_en || a.title_zh || "";
    if (lang === "en") {
      resultMap.set(id, { title: fallbackTitle });
      continue;
    }
    if (lang === "zh-hans") {
      const zhTitle = String(a.title_zh || "").trim();
      if (/[\u4e00-\u9fff]/.test(zhTitle) || !hasTranslateKey) {
        resultMap.set(id, { title: zhTitle || fallbackTitle });
        continue;
      }
    }
    resultMap.set(id, { title: fallbackTitle });
    if (fallbackTitle) {
      missing.push({ id, sourceTitle: fallbackTitle });
    }
  }
  if (!missing.length) return resultMap;
  const stillMissing = [];
  try {
    if (env?.DB && typeof env.DB.prepare === "function") {
      const ids = missing.map((m) => m.id);
      const placeholders = ids.map(() => "?").join(", ");
      const cachedRes = await env.DB.prepare(
        `SELECT article_id, title FROM article_translations WHERE lang = ? AND article_id IN (${placeholders})`
      ).bind(lang, ...ids).all();
      const cachedMap = /* @__PURE__ */ new Map();
      for (const row of cachedRes?.results || []) {
        if (row?.article_id && row?.title) {
          cachedMap.set(String(row.article_id), String(row.title).trim());
        }
      }
      for (const item of missing) {
        const hit = cachedMap.get(item.id);
        if (hit) {
          resultMap.set(item.id, { title: hit });
        } else {
          stillMissing.push(item);
        }
      }
    } else {
      stillMissing.push(...missing);
    }
  } catch {
    stillMissing.push(...missing);
  }
  if (!stillMissing.length || !hasTranslateKey) {
    return resultMap;
  }
  const targetName = getLangMeta(lang).nativeName;
  const newlyTranslated = [];
  const gtxFallbackQueue = [];
  for (let i = 0; i < stillMissing.length; i += 20) {
    const chunk = stillMissing.slice(i, i + 20);
    const inputObj = {};
    for (const m of chunk) {
      inputObj[m.id] = m.sourceTitle;
    }
    const prompt = `Translate every headline value in this JSON object into natural, concise journalistic ${targetName} (${lang}). Preserve company/model names and numbers accurately. Return ONLY a single valid JSON object mapping the exact same keys to their translated headline strings.

` + JSON.stringify(inputObj);
    const parsed = await _callGeminiJson(env, prompt, 18e3);
    for (const m of chunk) {
      const tr = parsed && typeof parsed === "object" && parsed[m.id] ? String(parsed[m.id]).trim() : "";
      if (tr) {
        resultMap.set(m.id, { title: tr });
        newlyTranslated.push({ id: m.id, title: tr, orig: m.sourceTitle });
      } else {
        gtxFallbackQueue.push(m);
      }
    }
  }
  if (gtxFallbackQueue.length) {
    const gtxMap = await _fallbackTranslateTitlesGtx(gtxFallbackQueue, lang);
    for (const m of gtxFallbackQueue) {
      const tr = gtxMap.get(m.id);
      if (tr) {
        resultMap.set(m.id, { title: tr });
        newlyTranslated.push({ id: m.id, title: tr, orig: m.sourceTitle });
      }
    }
  }
  if (newlyTranslated.length && env?.DB && typeof env.DB.prepare === "function") {
    const now = (/* @__PURE__ */ new Date()).toISOString();
    for (const row of newlyTranslated) {
      try {
        await env.DB.prepare(
          `INSERT INTO article_translations (article_id, lang, title, summary, bullets, body, created_at)
           VALUES (?, ?, ?, '', '[]', '', ?)
           ON CONFLICT(article_id, lang) DO UPDATE SET
             title = excluded.title`
        ).bind(row.id, lang, row.title, now).run();
      } catch {
      }
    }
  }
  return resultMap;
}
__name(localizeArticlesBatch, "localizeArticlesBatch");
async function getLocalizedArticle(env, article, lang = "en", { titleOnly = false } = {}) {
  if (!article) return null;
  if (lang === "en") {
    return {
      title: article.title_en || article.title_zh || "",
      summary: article.summary_en || article.summary_zh || "",
      bullets: parseJsonArray2(article.bullets_en),
      body: article.body_en || article.summary_en || ""
    };
  }
  const hasTranslateKey = getTranslateApiKeys(env).length > 0;
  if (lang === "zh-hans") {
    const rawTitleZh = String(article.title_zh || "").trim();
    const hasCjk = /[\u4e00-\u9fff]/.test(rawTitleZh);
    if (hasCjk || !hasTranslateKey) {
      return {
        title: rawTitleZh || article.title_en || "",
        summary: article.summary_zh || article.summary_en || "",
        bullets: parseJsonArray2(article.bullets_zh),
        body: article.body_zh || article.summary_zh || article.body_en || ""
      };
    }
  }
  const cached = await env.DB.prepare(
    "SELECT title, summary, bullets, body FROM article_translations WHERE article_id = ? AND lang = ?"
  ).bind(article.id, lang).first();
  if (cached && cached.title && (titleOnly || cached.body)) {
    return {
      title: cached.title,
      summary: cached.summary || "",
      bullets: parseJsonArray2(cached.bullets),
      body: cached.body || cached.summary || ""
    };
  }
  const fallback = {
    title: article.title_en || article.title_zh || "",
    summary: article.summary_en || article.summary_zh || "",
    bullets: parseJsonArray2(article.bullets_en),
    body: article.body_en || article.summary_en || ""
  };
  if (!hasTranslateKey) {
    return fallback;
  }
  try {
    const targetName = getLangMeta(lang).nativeName;
    const sourcePayload = {
      title: fallback.title,
      summary: titleOnly ? "" : fallback.summary,
      bullets: titleOnly ? [] : fallback.bullets.slice(0, 5),
      body: titleOnly ? "" : String(fallback.body || "").slice(0, 5e3)
    };
    const prompt = `Translate the following news JSON fields into natural, journalistic ${targetName} (${lang}). Preserve technical terms, company names, numbers, and paragraph breaks (\\n\\n). Return ONLY valid JSON with keys: title, summary, bullets (array of strings), body.

` + JSON.stringify(sourcePayload);
    const parsed = await _callGeminiJson(env, prompt, 18e3);
    if (!parsed || typeof parsed !== "object") {
      return fallback;
    }
    const translated = {
      title: String(parsed.title || fallback.title).trim(),
      summary: String(parsed.summary || fallback.summary).trim(),
      bullets: Array.isArray(parsed.bullets) && parsed.bullets.length ? parsed.bullets.map(String) : fallback.bullets,
      body: titleOnly ? cached?.body || "" : String(parsed.body || fallback.body).trim()
    };
    const now = (/* @__PURE__ */ new Date()).toISOString();
    await env.DB.prepare(
      `INSERT INTO article_translations (article_id, lang, title, summary, bullets, body, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(article_id, lang) DO UPDATE SET
         title = excluded.title,
         summary = excluded.summary,
         bullets = CASE WHEN excluded.bullets != '[]' THEN excluded.bullets ELSE article_translations.bullets END,
         body = CASE WHEN excluded.body != '' THEN excluded.body ELSE article_translations.body END`
    ).bind(
      article.id,
      lang,
      translated.title,
      translated.summary,
      JSON.stringify(translated.bullets),
      translated.body,
      now
    ).run();
    return {
      ...translated,
      body: translated.body || fallback.body
    };
  } catch (err) {
    console.error(`[Translator Error] article=${article.id} lang=${lang}:`, err?.message || err);
    return fallback;
  }
}
__name(getLocalizedArticle, "getLocalizedArticle");

// src/broadcaster.js
function getTrackBannerUrls(env = {}) {
  const base = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  return {
    aiBanner: `${base}/images/tg-banner-ai-v3.jpg`,
    financeBanner: `${base}/images/tg-banner-finance-v3.jpg`
  };
}
__name(getTrackBannerUrls, "getTrackBannerUrls");
function fitDigestLinesForPhoto(prefixLines = [], maskedHeaderLines = [], maskedItemLines = [], suffixLines = [], compactSuffixLines = null, maxVisible = 995) {
  const build = /* @__PURE__ */ __name((items, sfx) => {
    const mid = items.length ? [...maskedHeaderLines, ...items, ""] : [];
    return [...prefixLines, ...mid, ...sfx].join("\n");
  }, "build");
  let candidate = build(maskedItemLines, suffixLines);
  if (getVisibleHtmlLength(candidate) <= maxVisible) return candidate;
  for (let count = Math.min(maskedItemLines.length - 1, 3); count >= 2; count -= 1) {
    candidate = build(maskedItemLines.slice(0, count), suffixLines);
    if (getVisibleHtmlLength(candidate) <= maxVisible) return candidate;
  }
  const sfxList = Array.isArray(compactSuffixLines) ? compactSuffixLines : suffixLines;
  for (let count = Math.min(maskedItemLines.length, 3); count >= 0; count -= 1) {
    candidate = build(maskedItemLines.slice(0, count), sfxList);
    if (getVisibleHtmlLength(candidate) <= maxVisible) return candidate;
  }
  return candidate;
}
__name(fitDigestLinesForPhoto, "fitDigestLinesForPhoto");
function capDigestHeadline(title = "", maxLen = 0) {
  const raw = String(title || "").trim();
  if (!maxLen || maxLen <= 0 || raw.length <= maxLen) return raw;
  const cut = raw.slice(0, maxLen - 1).trim();
  const wsIdx = cut.lastIndexOf(" ");
  const clean = wsIdx >= Math.floor(maxLen * 0.55) ? cut.slice(0, wsIdx).trim() : cut;
  return `${clean}\u2026`;
}
__name(capDigestHeadline, "capDigestHeadline");
function fitTitledDigestForPhoto(buildPartsFn, { lang = "en", maxVisible = 995 } = {}) {
  const cjk = isCjkLang(lang);
  const caps = [0, cjk ? 44 : 74, cjk ? 36 : 62, cjk ? 30 : 52, cjk ? 24 : 42];
  let best = "";
  for (const cap of caps) {
    const {
      prefixLines,
      maskedHeaderLines = [],
      maskedItemLines = [],
      suffixLines = [],
      compactSuffixLines = null
    } = buildPartsFn(cap);
    const candidate = fitDigestLinesForPhoto(
      prefixLines,
      maskedHeaderLines,
      maskedItemLines,
      suffixLines,
      compactSuffixLines,
      maxVisible
    );
    best = candidate;
    if (getVisibleHtmlLength(candidate) <= maxVisible) {
      return candidate;
    }
  }
  return best;
}
__name(fitTitledDigestForPhoto, "fitTitledDigestForPhoto");
function buildArticleDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `art_${articleId}`);
}
__name(buildArticleDeepLink, "buildArticleDeepLink");
function buildRealtimeDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `rt_${articleId}`);
}
__name(buildRealtimeDeepLink, "buildRealtimeDeepLink");
function buildVipArticleDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `vip_${articleId}`);
}
__name(buildVipArticleDeepLink, "buildVipArticleDeepLink");
function buildFinanceArticleDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `fin_${articleId}`);
}
__name(buildFinanceArticleDeepLink, "buildFinanceArticleDeepLink");
function buildFinanceRealtimeDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `finrt_${articleId}`);
}
__name(buildFinanceRealtimeDeepLink, "buildFinanceRealtimeDeepLink");
function buildFinanceVipDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `finvip_${articleId}`);
}
__name(buildFinanceVipDeepLink, "buildFinanceVipDeepLink");
function createChannelWaveId() {
  const tsPart = Math.floor(Date.now() / 1e3).toString(36);
  const randPart = Math.random().toString(36).slice(2, 6).padEnd(4, "0");
  return `${tsPart}${randPart}`.replace(/[^A-Za-z0-9]/g, "").slice(0, 14);
}
__name(createChannelWaveId, "createChannelWaveId");
function buildTranslateDeepLink(env, track = "ai", sourceLang = "en", waveId = "") {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  const cleanTrack = track === "fin" || track === "flash" ? track : "ai";
  const cleanLang = String(sourceLang || "en").replace(/[^A-Za-z0-9-]/g, "") || "en";
  const cleanWave = String(waveId || "").replace(/[^A-Za-z0-9]/g, "").slice(0, 20);
  const waveSuffix = cleanWave ? `_${cleanWave}` : "";
  return `https://t.me/${bot}?start=tr_${cleanTrack}_${cleanLang}${waveSuffix}`;
}
__name(buildTranslateDeepLink, "buildTranslateDeepLink");
function buildActionDeepLink(env, payload) {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  return `https://t.me/${bot}?start=${payload}`;
}
__name(buildActionDeepLink, "buildActionDeepLink");
function getLocalizedShareLabel(lang, isFlash = false) {
  if (lang === "zh-hans" || lang === "zh-hant") return isFlash ? "\u{1F4E4} \u8F6C\u53D1\u5FEB\u8BAF" : "\u{1F4E4} \u8F6C\u53D1\u65E9\u62A5\u7ED9\u597D\u53CB";
  if (lang === "ru") return isFlash ? "\u{1F4E4} \u041F\u043E\u0434\u0435\u043B\u0438\u0442\u044C\u0441\u044F" : "\u{1F4E4} \u041F\u043E\u0434\u0435\u043B\u0438\u0442\u044C\u0441\u044F \u0434\u0430\u0439\u0434\u0436\u0435\u0441\u0442\u043E\u043C";
  if (lang === "es") return isFlash ? "\u{1F4E4} Compartir" : "\u{1F4E4} Compartir resumen";
  if (lang === "ja") return isFlash ? "\u{1F4E4} \u901F\u5831\u3092\u30B7\u30A7\u30A2" : "\u{1F4E4} \u30CB\u30E5\u30FC\u30B9\u3092\u30B7\u30A7\u30A2";
  return isFlash ? "\u{1F4E4} Share Flash" : "\u{1F4E4} Share Briefing";
}
__name(getLocalizedShareLabel, "getLocalizedShareLabel");
function buildShareGroupUrl(env, headlineHint = "", lang = "en") {
  const isFin = getWorkerTrackMode(env) === "finance";
  const defaultHandle = isFin ? "@GlobalMacroRadar" : "@AINewsRadarDaily";
  const pubHandle = String(env.TG_PUBLIC_CHAT_ID || defaultHandle).replace(/^@/, "");
  const groupUrl = `https://t.me/${pubHandle}`;
  const prefixMap = isFin ? {
    "zh-hans": "\u{1F4C8} Macro & Finance Radar\uFF5C\u514D\u5899\u76F4\u8BFB\u5F6D\u535A/WSJ/FT/\u8DEF\u900F\u5168\u7403\u5B8F\u89C2\u7ECF\u6D4E\u8D22\u7ECF\uFF08\u9AD8\u5206\u7B5B\u9009\u4E0D\u5237\u5C4F \xB7 \u6BCF\u65E5\u7B7E\u5230\u9886\u79EF\u5206 \xB7 \u514DKYC USDT\uFF09",
    "zh-hant": "\u{1F4C8} Macro & Finance Radar\uFF5C\u514D\u7246\u76F4\u8B80\u5F6D\u535A/WSJ/FT/\u8DEF\u900F\u5168\u7403\u5B8F\u89C0\u7D93\u6FDF\u8CA1\u7D93\uFF08\u9AD8\u5206\u7BE9\u9078\u4E0D\u5237\u5C4F \xB7 \u6BCF\u65E5\u7C3D\u5230\u9818\u7A4D\u5206 \xB7 \u514DKYC USDT\uFF09",
    ru: "\u{1F4C8} Macro & Finance Radar | Bloomberg/WSJ/FT/Reuters \u043F\u043E \u043C\u0430\u043A\u0440\u043E\u044D\u043A\u043E\u043D\u043E\u043C\u0438\u043A\u0435 \u0438 \u0440\u044B\u043D\u043A\u0430\u043C (\u0431\u0435\u0437 \u0434\u0443\u0431\u043B\u0435\u0439 \xB7 \u043E\u043F\u043B\u0430\u0442\u0430 USDT \u0431\u0435\u0437 KYC)",
    es: "\u{1F4C8} Macro & Finance Radar | Finanzas Globales y Mercados de Bloomberg/WSJ/FT (sin spam \xB7 VIP USDT sin KYC)",
    ja: "\u{1F4C8} \u30B0\u30ED\u30FC\u30D0\u30EB\u91D1\u878D\u30EC\u30FC\u30C0\u30FC\uFF5CBloomberg/WSJ/FT/Reuters\u306E\u4E16\u754C\u7D4C\u6E08\u30FB\u91D1\u878D\u30CB\u30E5\u30FC\u30B9\u309215\u8A00\u8A9E\u3067\u76F4\u8AAD\uFF08USDT\u533F\u540D\u6C7A\u6E08\uFF09"
  } : {
    "zh-hans": "\u{1F916} AI Tech Radar\uFF5C\u514D\u5899\u76F4\u8BFB\u5F6D\u535A/FT \u524D\u6CBFAI\u3001\u7845\u8C37\u5927V\u4E0E24h\u98D9\u5347\u5DE5\u5177\uFF08\u540C\u9898\u4E0D\u5237\u5C4F \xB7 \u6BCF\u65E5\u7B7E\u5230\u9886\u79EF\u5206 \xB7 \u514DKYC USDT\uFF09",
    "zh-hant": "\u{1F916} AI Tech Radar\uFF5C\u514D\u7246\u76F4\u8B80\u5F6D\u535A/FT \u524D\u6CBFAI\u3001\u77FD\u8C37\u5927V\u820724h\u98C6\u5347\u5DE5\u5177\uFF08\u540C\u984C\u4E0D\u5237\u5C4F \xB7 \u6BCF\u65E5\u7C3D\u5230\u9818\u7A4D\u5206 \xB7 \u514DKYC USDT\uFF09",
    ru: "\u{1F916} AI Tech Radar | Bloomberg/FT \u043E\u0431 \u0418\u0418, \u043B\u0438\u0434\u0435\u0440\u0430\u0445 \u041A\u0440\u0435\u043C\u043D\u0438\u0435\u0432\u043E\u0439 \u0434\u043E\u043B\u0438\u043D\u044B \u0438 \u0438\u043D\u0441\u0442\u0440\u0443\u043C\u0435\u043D\u0442\u0430\u0445 (\u0431\u0435\u0437 \u0434\u0443\u0431\u043B\u0435\u0439 \xB7 USDT \u0431\u0435\u0437 KYC)",
    es: "\u{1F916} AI Tech Radar | IA de frontera, l\xEDderes tech y herramientas de Bloomberg/FT (sin spam \xB7 USDT sin KYC)",
    ja: "\u{1F916} AI\u30C6\u30C3\u30AF\u30EC\u30FC\u30C0\u30FC\uFF5CBloomberg/FT\u306E\u6700\u5148\u7AEFAI\u30FBX\u30A4\u30F3\u30B5\u30A4\u30C8\u30FB\u5B9F\u7528\u30C4\u30FC\u30EB\u309215\u8A00\u8A9E\u3067\u76F4\u8AAD\uFF08USDT\u533F\u540D\u6C7A\u6E08\uFF09"
  };
  const fallbackEn = isFin ? "\u{1F4C8} Macro & Finance Radar | Skip $1,500+/yr Bloomberg/WSJ/FT Global Finance Paywalls (Zero-KYC USDT)" : "\u{1F916} AI Tech Radar | Skip $1,500+/yr Bloomberg/FT Frontier AI & Tool Paywalls (Zero-KYC USDT)";
  const prefix = prefixMap[lang] || fallbackEn;
  const cleanHint = String(headlineHint || "").replace(/\s+/g, " ").trim().slice(0, 68);
  const shareText = cleanHint ? `${prefix}
\u{1F525} ${cleanHint}` : prefix;
  return `https://t.me/share/url?url=${encodeURIComponent(groupUrl)}&text=${encodeURIComponent(shareText)}`;
}
__name(buildShareGroupUrl, "buildShareGroupUrl");
function buildMultilingualSeoHashtags(articles = []) {
  const hasFinance = Array.isArray(articles) && articles.some((a) => a?.category === "finance");
  const baseTags = hasFinance ? ["#GlobalFinance", "#Macro", "#Markets", "#Bloomberg", "#WSJ"] : ["#AINews", "#ArtificialIntelligence", "#Tech", "#AITools", "#SiliconValley"];
  const dynamic = /* @__PURE__ */ new Set();
  const joined = articles.map((a) => `${a.source || ""} ${a.title_en || ""}`).join(" ").toLowerCase();
  const entityMap = hasFinance ? [
    ["financial times", "#FinancialTimes"],
    ["reuters", "#Reuters"],
    ["fed", "#Fed"],
    ["fomc", "#FOMC"],
    ["treasury", "#Rates"],
    ["tariff", "#Trade"],
    ["bitcoin", "#Bitcoin"],
    ["crypto", "#Crypto"],
    ["nvidia", "#Nvidia"]
  ] : [
    ["bloomberg", "#Bloomberg"],
    ["wall street journal", "#WSJ"],
    ["financial times", "#FinancialTimes"],
    ["openai", "#OpenAI"],
    ["chatgpt", "#ChatGPT"],
    ["anthropic", "#Anthropic"],
    ["claude", "#Claude"],
    ["gemini", "#Gemini"],
    ["deepseek", "#DeepSeek"],
    ["nvidia", "#Nvidia"],
    ["xai", "#xAI"],
    ["meta", "#MetaAI"],
    ["agent", "#AIAgent"],
    ["open source", "#AITools"]
  ];
  for (const [kw, tag] of entityMap) {
    if (joined.includes(kw) && !baseTags.includes(tag) && dynamic.size < 4) {
      dynamic.add(tag);
    }
  }
  return [...baseTags, ...dynamic].join(" ");
}
__name(buildMultilingualSeoHashtags, "buildMultilingualSeoHashtags");
async function buildVipUnlockBannerHtml(env, lang = "en", { compact = false } = {}) {
  const stats = await getTodayLockedStats(env, lang);
  const blocks = [t(lang, "vipBannerHeader")];
  if (stats.lockedPremiumCount > 0 && stats.breakdownText) {
    blocks.push(
      t(lang, "vipBannerPaywallLine", {
        count: stats.lockedPremiumCount,
        hours: stats.windowHours,
        breakdown: stats.breakdownText
      })
    );
  }
  if (!compact) {
    blocks.push(t(lang, "vipBannerExtrasLine"));
  }
  return blocks.join("\n\n");
}
__name(buildVipUnlockBannerHtml, "buildVipUnlockBannerHtml");
async function buildFinVipUnlockBannerHtml(env, lang = "en", { compact = false } = {}) {
  const stats = await getTodayLockedFinanceStats(env, lang);
  const blocks = [t(lang, "finVipBannerHeader")];
  if (stats.lockedFinanceCount > 0 && stats.breakdownText) {
    blocks.push(
      t(lang, "finVipBannerPaywallLine", {
        count: stats.lockedFinanceCount,
        hours: stats.windowHours,
        breakdown: stats.breakdownText
      })
    );
  }
  if (!compact) {
    blocks.push(t(lang, "finVipBannerExtrasLine"));
  }
  return blocks.join("\n\n");
}
__name(buildFinVipUnlockBannerHtml, "buildFinVipUnlockBannerHtml");
async function buildPublicDigestMessage(env, { lang = "en", slotLabel = "Daily Briefing" } = {}) {
  const quotas = getQuotas(env);
  const { freePremium, freeStandard, maskedTeasers } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: quotas.standard,
    teaserLimit: 6
  });
  if (!freePremium.length && !freeStandard.length) {
    return null;
  }
  const titleMap = await localizeArticlesBatch(
    env,
    [...freePremium, ...freeStandard, ...maskedTeasers],
    lang
  );
  const titleOf = /* @__PURE__ */ __name((a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "titleOf");
  const vipTitleCap = isCjkLang(lang) ? 42 : 70;
  const maskedHeaderLines = maskedTeasers.length ? [t(lang, "sectionMaskedVip"), ""] : [];
  const maskedItemLines = maskedTeasers.map(
    (a) => formatVipHeadlineItem({
      sourceName: localizeSource(a.source, lang),
      title: titleOf(a),
      url: buildVipArticleDeepLink(env, a.id),
      lang,
      maxLen: vipTitleCap
    })
  );
  const seoTags = buildMultilingualSeoHashtags([...freePremium, ...freeStandard, ...maskedTeasers]);
  const suffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang),
    "",
    seoTags
  ];
  const compactSuffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    seoTags
  ];
  const buildAiParts = /* @__PURE__ */ __name((titleCap) => {
    const prefixLines = [
      t(lang, "digestHeader", { slotLabel: escapeHtml(slotLabel) }),
      TRACK_DIVIDER_AI,
      t(lang, "aiTrackQuote"),
      ""
    ];
    if (freePremium.length) {
      prefixLines.push(t(lang, "sectionPremiumFree", { n: quotas.premium }), "");
      for (let i = 0; i < freePremium.length; i += 1) {
        const a = freePremium[i];
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: localizeSource(a.source, lang),
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildArticleDeepLink(env, a.id),
            lang,
            track: "ai"
          }),
          ""
        );
      }
    }
    if (freeStandard.length) {
      prefixLines.push(t(lang, "sectionStandardFree", { n: quotas.standard }), "");
      for (let i = 0; i < freeStandard.length; i += 1) {
        const a = freeStandard[i];
        prefixLines.push(
          formatEditorialListItem({
            index: freePremium.length + i + 1,
            sourceName: localizeSource(a.source, lang),
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildArticleDeepLink(env, a.id),
            lang,
            track: "ai"
          }),
          ""
        );
      }
    }
    return { prefixLines, maskedHeaderLines, maskedItemLines, suffixLines, compactSuffixLines };
  }, "buildAiParts");
  const leadHint = freePremium[0] || freeStandard[0] ? (lang === "zh-hans" ? (freePremium[0] || freeStandard[0]).title_zh : (freePremium[0] || freeStandard[0]).title_en) || "" : "";
  const shareLabel = getLocalizedShareLabel(lang, false);
  const waveId = createChannelWaveId();
  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "ai", lang, waveId) }
      ],
      [
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin_ai") },
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") }
      ],
      [
        { text: t(lang, "btnAiLibrary"), url: buildActionDeepLink(env, "lib_ai") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) }
      ]
    ]
  };
  const { aiBanner } = getTrackBannerUrls(env);
  const text = fitTitledDigestForPhoto(buildAiParts, { lang });
  const surfacedVip = maskedTeasers.filter((a) => a?.id && text.includes(`vip_${a.id}`));
  const waveSnapshot = {
    v: 1,
    waveId,
    kind: "ai_digest",
    track: "ai",
    sourceLang: lang,
    slotLabel,
    leadIds: freePremium.map((a) => String(a.id)),
    stdIds: freeStandard.map((a) => String(a.id)),
    vipIds: surfacedVip.map((a) => String(a.id)),
    createdAt: (/* @__PURE__ */ new Date()).toISOString()
  };
  return { text, replyMarkup, photoUrl: aiBanner, fallbackPhotoUrl: "", waveId, waveSnapshot };
}
__name(buildPublicDigestMessage, "buildPublicDigestMessage");
async function pushPublicScheduledDigest(env, slotLabel = "Daily AI Briefing", langOverride = null, { now = /* @__PURE__ */ new Date() } = {}) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };
  const targetLang = langOverride || env.DEFAULT_LANG || "en";
  const built = await buildPublicDigestMessage(env, { lang: targetLang, slotLabel });
  if (!built) return { ok: false, skipped: "No articles available" };
  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok && built.waveSnapshot) {
    await saveChannelWaveSnapshot(env, built.waveSnapshot);
    mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, { now });
  }
  return { ok: Boolean(res?.ok), message_id: res?.result?.message_id, lang: targetLang, waveId: built.waveId, mirror };
}
__name(pushPublicScheduledDigest, "pushPublicScheduledDigest");
async function buildFinanceScheduledMessage(env, articles = null, { lang = "en", slotLabel = "Global Market Briefing", recentlyPushed = [] } = {}) {
  let pool = Array.isArray(articles) ? articles.filter((a) => a && a.category === "finance") : null;
  if (!pool) {
    const since24h = new Date(Date.now() - 24 * 3600 * 1e3).toISOString();
    const res = await env.DB.prepare(
      `SELECT * FROM articles
       WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
       ORDER BY COALESCE(quality_score, 0) DESC, is_premium DESC, published_at DESC
       LIMIT 60`
    ).bind(since24h).all();
    pool = res.results || [];
    if (!pool.length) {
      const since18h = new Date(Date.now() - 18 * 3600 * 1e3).toISOString();
      const recentIds = new Set((recentlyPushed || []).map((x) => String(x?.id || "")).filter(Boolean));
      const fbRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE category = 'finance' AND published_at >= ?
         ORDER BY COALESCE(quality_score, 0) DESC, is_premium DESC, published_at DESC
         LIMIT 50`
      ).bind(since18h).all();
      pool = (fbRes.results || []).filter((a) => !recentIds.has(String(a.id)));
    }
  }
  if (!pool.length) return null;
  const { financeMinPushScore } = getQualityConfig(env);
  const { primaryLeads, suppressedSameTopic, belowThresholdLeads } = rankAndDisperseNews(pool, {
    recentlyPushed,
    minQualityScore: financeMinPushScore,
    excludeFollowups: true
  });
  const combined = interleaveBySource(primaryLeads);
  if (!combined.length) return null;
  const visibleItems = combined.slice(0, 5);
  const lastVisSrc = visibleItems.length ? visibleItems[visibleItems.length - 1]?.source || "" : "";
  const maskedItems = combined.length > 5 ? interleaveBySource(combined.slice(5, 10), { avoidFirstSource: lastVisSrc }) : [];
  const allShown = [...visibleItems, ...maskedItems];
  const sectionKey = combined.length <= 5 ? "sectionFinanceAll" : "sectionFinanceTop5";
  const finTitleMap = await localizeArticlesBatch(env, allShown, lang);
  const finTitleOf = /* @__PURE__ */ __name((a) => finTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "finTitleOf");
  const finTitleCap = isCjkLang(lang) ? 42 : 70;
  const finMaskedHeaderLines = maskedItems.length ? [t(lang, "sectionFinanceMasked", { hidden: combined.length - visibleItems.length }), ""] : [];
  const finMaskedItemLines = maskedItems.map(
    (a) => formatVipHeadlineItem({
      sourceName: localizeSource(a.source, lang),
      title: finTitleOf(a),
      url: buildFinanceVipDeepLink(env, a.id),
      lang,
      maxLen: finTitleCap
    })
  );
  const finSeoTags = buildMultilingualSeoHashtags(allShown);
  const finSuffixLines = [
    TRACK_DIVIDER_FINANCE,
    await buildFinVipUnlockBannerHtml(env, lang),
    "",
    finSeoTags
  ];
  const finCompactSuffixLines = [
    TRACK_DIVIDER_FINANCE,
    await buildFinVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    finSeoTags
  ];
  const buildFinanceParts = /* @__PURE__ */ __name((titleCap) => {
    const prefixLines = [
      t(lang, "finDigestHeader", { slotLabel: escapeHtml(slotLabel) }),
      TRACK_DIVIDER_FINANCE,
      t(lang, "finTrackQuote"),
      "",
      t(lang, sectionKey, { visible: visibleItems.length, total: combined.length }),
      ""
    ];
    for (let i = 0; i < visibleItems.length; i += 1) {
      const a = visibleItems[i];
      const qScore = Number(a.quality_score || 0);
      const qTag = qScore > 0 ? ` \xB7 \u2B50${Math.round(qScore)}` : "";
      prefixLines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `\u{1F3E6} ${localizeSource(a.source, lang)}${qTag}`,
          title: capDigestHeadline(finTitleOf(a), titleCap),
          url: buildFinanceRealtimeDeepLink(env, a.id),
          lang,
          track: "finance"
        }),
        ""
      );
    }
    return {
      prefixLines,
      maskedHeaderLines: finMaskedHeaderLines,
      maskedItemLines: finMaskedItemLines,
      suffixLines: finSuffixLines,
      compactSuffixLines: finCompactSuffixLines
    };
  }, "buildFinanceParts");
  const leadHint = visibleItems[0] ? (lang.startsWith("zh") ? visibleItems[0].title_zh : visibleItems[0].title_en) || "" : "";
  const shareLabel = getLocalizedShareLabel(lang, false);
  const waveId = createChannelWaveId();
  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "fin", lang, waveId) }
      ],
      [
        { text: t(lang, "btnFinanceCheckin"), url: buildActionDeepLink(env, "checkin_fin") },
        { text: t(lang, "btnFinanceVipDetail"), url: buildActionDeepLink(env, "vip_finance") }
      ],
      [
        { text: t(lang, "btnFinLibrary"), url: buildActionDeepLink(env, "lib_fin") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) }
      ]
    ]
  };
  const { financeBanner } = getTrackBannerUrls(env);
  const text = fitTitledDigestForPhoto(buildFinanceParts, { lang });
  const surfacedMaskedIds = maskedItems.filter((a) => a?.id && text.includes(`finvip_${a.id}`)).map((a) => String(a.id));
  const waveSnapshot = {
    v: 1,
    waveId,
    kind: "fin_digest",
    track: "fin",
    sourceLang: lang,
    slotLabel,
    totalCount: combined.length,
    leadIds: visibleItems.map((a) => String(a.id)),
    vipIds: surfacedMaskedIds,
    createdAt: (/* @__PURE__ */ new Date()).toISOString()
  };
  return {
    text,
    replyMarkup,
    photoUrl: financeBanner,
    fallbackPhotoUrl: "",
    visibleItems,
    maskedItems,
    suppressedSameTopic,
    belowThresholdCount: belowThresholdLeads.length,
    totalCount: combined.length,
    waveId,
    waveSnapshot
  };
}
__name(buildFinanceScheduledMessage, "buildFinanceScheduledMessage");
async function pushFinanceScheduledDigest(env, slotLabel = "Global Market Briefing", langOverride = null, { now = /* @__PURE__ */ new Date() } = {}) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };
  const targetLang = langOverride || env.DEFAULT_LANG || "en";
  const recentFin = await _loadRecentPushedNewsMeta(env, "recent_pushed_finance_meta");
  const built = await buildFinanceScheduledMessage(env, null, {
    lang: targetLang,
    slotLabel,
    recentlyPushed: recentFin
  });
  if (!built) return { ok: false, skipped: "No new finance articles" };
  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok) {
    if (built.waveSnapshot) {
      await saveChannelWaveSnapshot(env, built.waveSnapshot);
    }
    const surfacedMasked = built.maskedItems.filter((a) => a?.id && built.text.includes(`finvip_${a.id}`));
    const pushedAll = [...built.visibleItems, ...surfacedMasked];
    await _saveRecentPushedNewsMeta(env, "recent_pushed_finance_meta", recentFin, pushedAll);
    await setSystemState(env, "last_finance_channel_push_at", (/* @__PURE__ */ new Date()).toISOString());
    const finIdSet = await _loadRecentPushedIds(env, "recent_pushed_finance_ids");
    await _saveRecentPushedIds(
      env,
      "recent_pushed_finance_ids",
      finIdSet,
      pushedAll.map((a) => a?.id).filter(Boolean)
    );
    for (const a of pushedAll) {
      if (a?.id) {
        await env.DB.prepare("UPDATE articles SET pushed_public = 1 WHERE id = ?").bind(a.id).run();
      }
    }
    if (built.waveSnapshot) {
      mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, { now });
    }
  }
  return {
    ok: Boolean(res?.ok),
    message_id: res?.result?.message_id,
    lang: targetLang,
    visible: built.visibleItems.length,
    masked: built.maskedItems.length,
    mirror
  };
}
__name(pushFinanceScheduledDigest, "pushFinanceScheduledDigest");
function isTier1FinanceWire(source = "") {
  const s = String(source || "").trim().toLowerCase();
  if (!s) return false;
  return s === "ft" || s === "wsj" || s.includes("bloomberg") || s.includes("wall street journal") || s.includes("financial times") || s.includes("reuters");
}
__name(isTier1FinanceWire, "isTier1FinanceWire");
async function buildFinanceBreakingFlashMessage(env, articles = [], { lang = "en", recentlyPushed = [], pushedIds = null, now = /* @__PURE__ */ new Date() } = {}) {
  const { financeBreakingMinScore } = getQualityConfig(env);
  const cutoffMs = (now instanceof Date ? now : new Date(now)).getTime() - 6 * 3600 * 1e3;
  const pushedIdSet = pushedIds instanceof Set ? pushedIds : new Set(Array.isArray(pushedIds) ? pushedIds.map((x) => String(x)) : []);
  const candidates = (Array.isArray(articles) ? articles : []).filter((a) => {
    if (!a || a.category !== "finance") return false;
    if (Number(a.pushed_public || 0) === 1) return false;
    if (a.id && pushedIdSet.has(String(a.id))) return false;
    if (!isTier1FinanceWire(a.source)) return false;
    if (Number(a.quality_score || 0) < financeBreakingMinScore) return false;
    const pubMs = Date.parse(String(a.published_at || ""));
    if (!Number.isFinite(pubMs) || pubMs < cutoffMs) return false;
    return true;
  });
  if (!candidates.length) return null;
  const { primaryLeads } = rankAndDisperseNews(candidates, {
    recentlyPushed,
    minQualityScore: financeBreakingMinScore,
    excludeFollowups: true
  });
  if (!primaryLeads.length) return null;
  const selected = interleaveBySource(primaryLeads).slice(0, 3);
  const titleMap = await localizeArticlesBatch(env, selected, lang);
  const titleOf = /* @__PURE__ */ __name((a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "titleOf");
  const seoTags = buildMultilingualSeoHashtags(selected);
  const suffixLines = [
    TRACK_DIVIDER_FINANCE,
    await buildFinVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    seoTags
  ];
  const buildParts = /* @__PURE__ */ __name((titleCap) => {
    const prefixLines = [
      t(lang, "finBreakingHeader"),
      TRACK_DIVIDER_FINANCE,
      t(lang, "finTrackQuote"),
      ""
    ];
    for (let i = 0; i < selected.length; i += 1) {
      const a = selected[i];
      const qTag = Number(a.quality_score || 0) > 0 ? ` \xB7 \u2B50${Math.round(Number(a.quality_score))}` : "";
      prefixLines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `\u{1F3E6} ${localizeSource(a.source, lang)}${qTag}`,
          title: capDigestHeadline(titleOf(a), titleCap),
          url: buildFinanceRealtimeDeepLink(env, a.id),
          lang,
          track: "finance"
        }),
        ""
      );
    }
    return { prefixLines, suffixLines, compactSuffixLines: suffixLines };
  }, "buildParts");
  const leadHint = selected[0] ? (lang.startsWith("zh") ? selected[0].title_zh : selected[0].title_en) || "" : "";
  const shareLabel = getLocalizedShareLabel(lang, false);
  const waveId = createChannelWaveId();
  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "fin", lang, waveId) }
      ],
      [
        { text: t(lang, "btnFinanceCheckin"), url: buildActionDeepLink(env, "checkin_fin") },
        { text: t(lang, "btnFinanceVipDetail"), url: buildActionDeepLink(env, "vip_finance") }
      ],
      [
        { text: t(lang, "btnFinLibrary"), url: buildActionDeepLink(env, "lib_fin") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) }
      ]
    ]
  };
  const { financeBanner } = getTrackBannerUrls(env);
  const text = fitTitledDigestForPhoto(buildParts, { lang });
  const leadIds = selected.map((a) => String(a.id)).filter(Boolean);
  const waveSnapshot = {
    v: 1,
    waveId,
    kind: "fin_breaking",
    track: "fin",
    sourceLang: lang,
    slotLabel: "BREAKING",
    leadIds,
    createdAt: (/* @__PURE__ */ new Date()).toISOString()
  };
  return {
    text,
    replyMarkup,
    photoUrl: financeBanner,
    fallbackPhotoUrl: "",
    leadArticles: selected,
    pushedIds: leadIds,
    waveId,
    waveSnapshot
  };
}
__name(buildFinanceBreakingFlashMessage, "buildFinanceBreakingFlashMessage");
async function pushFinanceBreakingFlash(env, newArticles = [], { now = /* @__PURE__ */ new Date(), excludeMirrorUserIds = [] } = {}) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };
  const nowObj = now instanceof Date ? now : new Date(now);
  const nowMs = nowObj.getTime();
  const todayStr = getUtcDateStr(nowObj);
  const { financeBreakingCooldownMins, financeBreakingDailyCap } = getQualityConfig(env);
  const rawDaily = await getSystemState(env, "finance_breaking_daily_count", "");
  const [savedDay, savedCountStr] = String(rawDaily || "").split(":");
  const dailyCount = savedDay === todayStr ? parseInt(savedCountStr || "0", 10) || 0 : 0;
  if (dailyCount >= financeBreakingDailyCap) {
    return { ok: false, skipped: `Daily cap (${financeBreakingDailyCap}) reached` };
  }
  const lastPushIso = await getSystemState(env, "last_finance_channel_push_at", "");
  if (lastPushIso) {
    const lastMs = Date.parse(lastPushIso);
    const cooldownMs = financeBreakingCooldownMins * 60 * 1e3;
    if (Number.isFinite(lastMs) && nowMs - lastMs < cooldownMs) {
      return { ok: false, skipped: `Cooldown active (${financeBreakingCooldownMins}m)` };
    }
  }
  const finIdSet = await _loadRecentPushedIds(env, "recent_pushed_finance_ids");
  const recentFin = await _loadRecentPushedNewsMeta(env, "recent_pushed_finance_meta");
  const targetLang = env.DEFAULT_LANG || "en";
  const built = await buildFinanceBreakingFlashMessage(env, newArticles, {
    lang: targetLang,
    recentlyPushed: recentFin,
    pushedIds: finIdSet,
    now: nowObj
  });
  if (!built) {
    return { ok: false, skipped: "No qualifying 88+ breaking finance items" };
  }
  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok) {
    if (built.waveSnapshot) {
      await saveChannelWaveSnapshot(env, built.waveSnapshot);
    }
    await _saveRecentPushedNewsMeta(env, "recent_pushed_finance_meta", recentFin, built.leadArticles);
    await _saveRecentPushedIds(env, "recent_pushed_finance_ids", finIdSet, built.pushedIds);
    await setSystemState(env, "last_finance_channel_push_at", nowObj.toISOString());
    await setSystemState(env, "finance_breaking_daily_count", `${todayStr}:${dailyCount + 1}`);
    if (env.DB) {
      for (const id of built.pushedIds) {
        try {
          await env.DB.prepare("UPDATE articles SET pushed_public = 1 WHERE id = ?").bind(id).run();
        } catch {
        }
      }
    }
    if (built.waveSnapshot) {
      mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, {
        excludeUserIds: excludeMirrorUserIds,
        now: nowObj
      });
    }
  }
  return {
    ok: Boolean(res?.ok),
    message_id: res?.result?.message_id,
    lang: targetLang,
    pushedCount: built.pushedIds.length,
    dailyCount: res?.ok ? dailyCount + 1 : dailyCount,
    mirror
  };
}
__name(pushFinanceBreakingFlash, "pushFinanceBreakingFlash");
async function _loadRecentPushedNewsMeta(env, stateKey) {
  if (!env?.DB) return [];
  try {
    const raw = await getSystemState(env, stateKey, "[]");
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const cutoff = Date.now() - 12 * 3600 * 1e3;
    return parsed.filter((x) => x && (!x.pushed_at || x.pushed_at >= cutoff));
  } catch {
    return [];
  }
}
__name(_loadRecentPushedNewsMeta, "_loadRecentPushedNewsMeta");
async function _saveRecentPushedNewsMeta(env, stateKey, existing = [], pushedArticles = []) {
  if (!env?.DB || !pushedArticles.length) return;
  try {
    const nowMs = Date.now();
    const cutoff = nowMs - 12 * 3600 * 1e3;
    const seenIds = /* @__PURE__ */ new Set();
    const fresh = [];
    for (const a of pushedArticles) {
      if (!a) continue;
      const aid = a.id ? String(a.id) : "";
      if (aid) seenIds.add(aid);
      fresh.push({
        id: aid,
        source: a.source || "",
        is_premium: Number(a.is_premium || 0),
        quality_score: Number(a.quality_score || 0) || 0,
        title_en: String(a.title_en || a.title || "").slice(0, 180),
        title_zh: String(a.title_zh || "").slice(0, 120),
        summary_en: String(a.summary_en || "").slice(0, 180),
        published_at: a.published_at || "",
        pushed_at: nowMs
      });
    }
    const merged = [...fresh];
    for (const prev of existing) {
      if (!prev || prev.pushed_at && prev.pushed_at < cutoff) continue;
      if (prev.id && seenIds.has(String(prev.id))) continue;
      merged.push(prev);
      if (merged.length >= 30) break;
    }
    await setSystemState(env, stateKey, JSON.stringify(merged.slice(0, 30)));
  } catch {
  }
}
__name(_saveRecentPushedNewsMeta, "_saveRecentPushedNewsMeta");
async function _loadRecentPushedIds(env, stateKey = "recent_pushed_public_ids") {
  if (!env?.DB) return /* @__PURE__ */ new Set();
  try {
    const raw = await getSystemState(env, stateKey, "[]");
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return /* @__PURE__ */ new Set();
    return new Set(parsed.map((x) => String(x)).filter(Boolean));
  } catch {
    return /* @__PURE__ */ new Set();
  }
}
__name(_loadRecentPushedIds, "_loadRecentPushedIds");
async function _saveRecentPushedIds(env, stateKey, existingSet, newIds = [], maxKeep = 600) {
  if (!env?.DB || !Array.isArray(newIds) || !newIds.length) return;
  try {
    const merged = existingSet instanceof Set ? new Set(existingSet) : /* @__PURE__ */ new Set();
    for (const id of newIds) {
      if (id) merged.add(String(id));
    }
    await setSystemState(env, stateKey, JSON.stringify([...merged].slice(-maxKeep)));
  } catch {
  }
}
__name(_saveRecentPushedIds, "_saveRecentPushedIds");
function _parseCelebXMeta(article) {
  let meta = {};
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object") meta = parsed;
  } catch {
  }
  let inlineImgs = [];
  try {
    const raw = typeof article?.inline_images === "string" ? JSON.parse(article.inline_images || "[]") : article?.inline_images;
    if (Array.isArray(raw)) inlineImgs = raw.filter(Boolean);
  } catch {
    inlineImgs = [];
  }
  return {
    handle: String(meta.handle || article?.source || "").toLowerCase(),
    videoUrl: String(article?.video_url || meta.video_url || "").trim(),
    hasVideo: Boolean(article?.video_url || meta.video_url || meta.has_video),
    coverImage: String(article?.cover_image || "").trim(),
    inlineCount: inlineImgs.length,
    likes: String(meta.likes || ""),
    retweets: String(meta.retweets || ""),
    views: String(meta.views || "")
  };
}
__name(_parseCelebXMeta, "_parseCelebXMeta");
function _parseMetricNum(raw) {
  const s = String(raw || "").trim().toLowerCase().replace(/,/g, "");
  if (!s) return 0;
  const mult = s.endsWith("m") ? 1e6 : s.endsWith("k") ? 1e3 : 1;
  const n = parseFloat(s.replace(/[mk]$/, ""));
  return Number.isFinite(n) ? n * mult : 0;
}
__name(_parseMetricNum, "_parseMetricNum");
var VIP_CELEB_HANDLE_RE = /^(?:@)?(sama|karpathy|ylecun|demishassabis|ilyasut|darioamodei|gdb|elonmusk|finkd|satyanadella|sundarpichai|andrewyng|drjimfan|jeffdean|drfeifei|aravsrinivas|arthurmensch|aidangomez|boztank|thsottiaux|polynoamial|officiallogank|swyx|danshipper|levelsio|amasad|fchollet|emollick|simonw|gergelyorosz|omarsar0|addyosmani|snowmaker|openai|openaidevs|anthropicai|claudeai|claudedevs|deepseek_ai|googledeepmind|googleai|googleaistudio|xai|mistralai|cursor_ai|huggingface|metaai|aiatmeta|msftresearch|nvidia|nvidiaai|bfl_ml|bfl_ai|arena|mercor|vercel|rauchg|perplexityai|perplexity_ai)$/i;
var SLOP_CELEB_HANDLE_RE = /(thelastrefuge2|adi_8xx|dummerspast39|averymonroe_1|hwaifu34|monicaanan59099|0sean__|aiden_tech_ai|retrochainer|ishanmkh|rox_ai|suinetwork|lineabuild|glennbeck|kick|albertaradios|latexbunny00|loneloom_|sanrotasu0216|mtslive|jam_etc_art|aftersell|heytoha|code_santrexai|manishkumar_dev|erkamyaman_ng|deitaone|kherah4|collinsmbaka|oglamozda|wisdomofpower1|alwitw2|diademutd|cyrilxbt|mtave0128|0xaminhajj|kengdaica|web3_tech_|blockstercom)/i;
var CELEB_DISCLOSED_AD_RE = /(?:^\s*(?:ad|advertisement|sponsored|promo)\s*[:：\-—]|(?:^|\s)(?:#ad|#sponsored|paid\s+partnership)\b)/im;
var CELEB_SAAS_PROMO_RE = /(?:\b(?:get|request|claim)\s+early\s+access\b|\b(?:book|schedule)\s+(?:a|your)\s+(?:demo|call|meeting)\b|\bjoin\s+(?:the\s+)?waitlist\b|\bstart\s+(?:your\s+)?free\s+trial\b|\buse\s+(?:promo\s+)?code\b|https?:\/\/[^\s]+\/(?:contact|demo|book-?a?-?demo|waitlist|free-?trial)\b|what\s+if\s+there\s+was\s+a\s+\w+\s+for\s+sales|\b(?:agentic\s+crm|revenue\s+agent|gtm\s+workflow|sort\s+sales\s+leads|shopify\s+upsell)\b|\bmigrate\s+off\s+(?:of\s+)?salesforce\b|\bgenerate\s+\$\d+[mb]\s+in\s+pipeline\b|\benterprise\s+accounts\s+by\s+eoq\b|\bturn\s+any\s+idea\s+into\s+a\s+funnel\b|\bintroducing\s+the\s+aftersell\b|\bsmart\s+ring\s+turn\s+into\b|\$\d+(?:\.\d+)?k\s*\/\s*(?:mo|month)\b.*(?:cheat\s+code|exposed)|\balready\s+pulling\s+\$\d+(?:\.\d+)?k\s+in\s+verified\s+revenue\b)/i;
function isLowValueCelebrityArticle(a) {
  if (!a || a.category !== "celebrity") return true;
  const meta = _parseCelebXMeta(a);
  if (SLOP_CELEB_HANDLE_RE.test(meta.handle)) {
    return true;
  }
  const bodyOrTitle = String(a.body_en || a.title_en || "").trim();
  const fullText = `${meta.handle} ${a.title_en || ""} ${a.title_zh || ""} ${a.body_en || ""} ${a.author || ""}`;
  if (/(giveaway|win\s+1\s+year|retweet\s+to\s+win|airdrop|memecoin|\$sol\b|\$eth\b|\$btc\b|\$xrp\b|\$pepe\b|tung\s+tung|brainrot|neuro\s+weapons|bieng\s+tortured|latex\s+fits|#sfxmakeup|#shtwt|\bbl4de\b|\bglobalist\b|\bonlyfans\b|\bll\.b\b|\bll\.m\b|#corporatelaw|#lawyer|no\s+brush\s+engine)/i.test(fullText)) {
    return true;
  }
  if (CELEB_DISCLOSED_AD_RE.test(bodyOrTitle)) {
    return true;
  }
  const cleanHandle = String(meta.handle || "").replace(/^x\s*·\s*/i, "").trim();
  const isVip = VIP_CELEB_HANDLE_RE.test(cleanHandle);
  if (!isVip) {
    if (/(?:\b(?:crypto|web3|blockchain|on[- ]?chain|tokenomics|memecoin|airdrop|presale|whitelist\s+mint|free\s+mint|pump\.fun|make\.fun)\b|\bgive\s+away\b.*\bnft\b|\bgenesis\s+(?:raffle|collection)\b|\b(?:sui\s+agent|suinetwork|mysten_labs|walrusprotocol)\b)/i.test(fullText)) {
      return true;
    }
    const isLongformNotes = bodyOrTitle.length >= 1600 && (bodyOrTitle.includes("00:00") || bodyOrTitle.includes("Timestamps:"));
    if (!isLongformNotes && CELEB_SAAS_PROMO_RE.test(bodyOrTitle)) {
      return true;
    }
    const views = _parseMetricNum(meta.views);
    const likes = _parseMetricNum(meta.likes);
    const isFake = (views === 186500 || views === 152e3) && (likes === 45800 || likes === 38200);
    if (!isFake && views >= 1e4 && likes > 0 && likes / views < 3e-3 && likes < 350) {
      return true;
    }
  }
  return false;
}
__name(isLowValueCelebrityArticle, "isLowValueCelebrityArticle");
function scoreCelebrityArticle(a, refMaxMs = 0) {
  if (!a) return -1e3;
  const meta = _parseCelebXMeta(a);
  const text = String(a.body_en || a.title_en || a.title_zh || a.summary_en || a.summary_zh || "").trim();
  const cleanHandle = String(meta.handle || "").replace(/^x\s*·\s*/i, "").trim();
  const isVip = VIP_CELEB_HANDLE_RE.test(cleanHandle);
  const isRt = /^RT\s+@/i.test(text);
  const isReply = text.startsWith("@");
  let score = isRt ? -50 : 40;
  if (isLowValueCelebrityArticle(a)) score -= 80;
  if (isVip) score += 18;
  if (meta.hasVideo) score += 45;
  if (meta.coverImage || meta.inlineCount > 0) score += 26 + Math.min(meta.inlineCount, 4) * 6;
  if (text.length >= 45) score += 20;
  else if (text.length >= 24) score += 10;
  if (text.length >= 140) score += 10;
  if (isReply && !meta.hasVideo && !meta.coverImage) score -= 22;
  if (/\b(model|agent|benchmark|open[- ]source|release|launch|gpu|chip|reasoning|paper|api|inference|training|claude|gpt|gemini|deepseek|llama)\b|模型|智能体|开源|发布|算力|芯片|推理|训练/i.test(text)) {
    score += 20;
  }
  const likes = _parseMetricNum(meta.likes);
  const rts = _parseMetricNum(meta.retweets);
  const views = _parseMetricNum(meta.views);
  const isFake = (views === 186500 || views === 152e3) && (likes === 45800 || likes === 38200);
  if (!isFake && (likes > 0 || views > 0)) {
    const cappedViews = Math.min(views, Math.max(likes, 1) * 120);
    score += Math.log10(1 + likes + rts * 2.5 + cappedViews * 0.015) * 14;
    if (!isVip && views >= 5e3 && likes / views < 4e-3) {
      score -= 45;
    }
  }
  if (refMaxMs > 0 && a.published_at) {
    const pubMs = Date.parse(a.published_at);
    if (Number.isFinite(pubMs)) {
      const ageHrs = Math.max(0, (refMaxMs - pubMs) / 36e5);
      if (ageHrs <= 24) score += 24;
      else if (ageHrs <= 48) score += 8;
    }
  }
  return score;
}
__name(scoreCelebrityArticle, "scoreCelebrityArticle");
function rankCelebrityFeedArticles(articles = []) {
  const valid = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && a.category === "celebrity" && !isLowValueCelebrityArticle(a)
  );
  let maxMs = 0;
  for (const a of valid) {
    const tMs = Date.parse(a.published_at || "");
    if (Number.isFinite(tMs) && tMs > maxMs) maxMs = tMs;
  }
  return valid.sort((a, b) => {
    const diff = scoreCelebrityArticle(b, maxMs) - scoreCelebrityArticle(a, maxMs);
    if (Math.abs(diff) >= 1) return diff;
    return String(b.published_at || "").localeCompare(String(a.published_at || ""));
  });
}
__name(rankCelebrityFeedArticles, "rankCelebrityFeedArticles");
function getCelebMediaPrefix(article) {
  const meta = _parseCelebXMeta(article);
  if (meta.hasVideo) return "\u{1F3AC} ";
  if (meta.coverImage || meta.inlineCount > 0) return "\u{1F5BC}\uFE0F ";
  return "";
}
__name(getCelebMediaPrefix, "getCelebMediaPrefix");
function pickValuableCelebForFlash(articles = [], pushedIdSet = /* @__PURE__ */ new Set()) {
  const candidates = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && a.category === "celebrity" && Number(a.pushed_public || 0) !== 1 && !(a.id && pushedIdSet.has(String(a.id))) && !isLowValueCelebrityArticle(a)
  );
  if (!candidates.length) return { pick: null, extraCount: 0 };
  let maxMs = 0;
  for (const a of candidates) {
    const tMs = Date.parse(a.published_at || "");
    if (Number.isFinite(tMs) && tMs > maxMs) maxMs = tMs;
  }
  candidates.sort((a, b) => {
    const diff = scoreCelebrityArticle(b, maxMs) - scoreCelebrityArticle(a, maxMs);
    if (Math.abs(diff) >= 1) return diff;
    return String(b.published_at || "").localeCompare(String(a.published_at || ""));
  });
  return {
    pick: candidates[0],
    extraCount: Math.max(0, candidates.length - 1)
  };
}
__name(pickValuableCelebForFlash, "pickValuableCelebForFlash");
function pickLatestToolForFlash(articles = [], pushedIdSet = /* @__PURE__ */ new Set()) {
  const priority = { tools: 0, freebies: 1, consumer_ai: 2 };
  const candidates = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && a.category in priority && Number(a.pushed_public || 0) !== 1 && !(a.id && pushedIdSet.has(String(a.id)))
  );
  if (!candidates.length) return { pick: null, extraCount: 0 };
  candidates.sort((a, b) => {
    const pDiff = (priority[a.category] ?? 9) - (priority[b.category] ?? 9);
    if (pDiff !== 0) return pDiff;
    return String(b.published_at || "").localeCompare(String(a.published_at || ""));
  });
  return {
    pick: candidates[0],
    extraCount: Math.max(0, candidates.length - 1)
  };
}
__name(pickLatestToolForFlash, "pickLatestToolForFlash");
async function buildPublicRealtimeFlashMessage(env, articles = [], { lang = "en", recentlyPushed = [], pushedIds = null } = {}) {
  const pushedIdSet = pushedIds instanceof Set ? pushedIds : new Set(Array.isArray(pushedIds) ? pushedIds.map((x) => String(x)) : []);
  const unpushedAll = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && Number(a.pushed_public || 0) !== 1 && !(a.id && pushedIdSet.has(String(a.id)))
  );
  const candidates = unpushedAll.filter((a) => a.category === "news");
  if (!candidates.length) return null;
  const { newsMinPushScore } = getQualityConfig(env);
  const { primaryLeads } = rankAndDisperseNews(candidates, {
    recentlyPushed,
    minQualityScore: newsMinPushScore,
    excludeFollowups: true
  });
  if (!primaryLeads.length) return null;
  const top3 = primaryLeads.slice(0, 3);
  const lastTopSrc = top3.length ? top3[top3.length - 1]?.source || "" : "";
  const rest = interleaveBySource(primaryLeads.slice(3), {
    avoidFirstSource: lastTopSrc
  }).slice(0, 5);
  const newsOnly = [...top3, ...rest];
  const { pick: celebPick, extraCount: extraCelebs } = pickValuableCelebForFlash(unpushedAll, pushedIdSet);
  const { pick: toolPick, extraCount: extraTools } = pickLatestToolForFlash(unpushedAll, pushedIdSet);
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const cjk = isCjkLang(lang);
  const lines = [
    t(lang, "publicFlashHeader"),
    TRACK_DIVIDER_AI,
    t(lang, "aiTrackQuote"),
    ""
  ];
  const allToLocalize = [...newsOnly, celebPick, toolPick].filter(Boolean);
  const flashTitleMap = await localizeArticlesBatch(env, allToLocalize, lang);
  const flashTitleOf = /* @__PURE__ */ __name((a) => flashTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "flashTitleOf");
  for (let i = 0; i < top3.length; i += 1) {
    const a = top3[i];
    const badge = a.is_premium ? "\u{1F48E} " : "";
    lines.push(
      formatEditorialListItem({
        index: i + 1,
        sourceName: `${badge}${localizeSource(a.source, lang)}`,
        title: flashTitleOf(a),
        url: buildRealtimeDeepLink(env, a.id),
        lang,
        track: "ai"
      }),
      ""
    );
  }
  if (celebPick) {
    const rawT = flashTitleOf(celebPick);
    const handle = escapeHtml(extractCelebHandleLabel(celebPick));
    const mediaTag = getCelebMediaPrefix(celebPick);
    const cleanTitle = stripRedundantTweetPrefix(rawT, {
      name: handle.replace(/^@/, ""),
      handle: handle.startsWith("@") ? handle : ""
    });
    const concise = escapeHtml(trimConciseHeadline(cleanTitle || rawT, cjk ? 44 : 74));
    const moreBadge = extraCelebs > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraCelebs })}` : "";
    lines.push(
      `${t(lang, "flashCelebSection")}${moreBadge}`,
      `\u203A <b>${handle}</b> \xB7 ${mediaTag}<a href="${buildVipArticleDeepLink(env, celebPick.id)}">${concise}</a>`,
      ""
    );
  }
  if (toolPick) {
    const rawT = flashTitleOf(toolPick);
    const badge = escapeHtml(getOtherCategoryBadge(toolPick.category, isZh));
    const concise = escapeHtml(trimConciseHeadline(rawT, cjk ? 42 : 70));
    const moreBadge = extraTools > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraTools })}` : "";
    lines.push(
      `${t(lang, "flashToolSection")}${moreBadge}`,
      `\u203A <b>${badge}</b> \xB7 <a href="${buildVipArticleDeepLink(env, toolPick.id)}">${concise}</a>`,
      ""
    );
  }
  const vipTitleCap = cjk ? 40 : 66;
  const moreHeaderLines = rest.length ? [t(lang, "publicFlashMoreHeader"), ""] : [];
  const moreItemLines = rest.map(
    (a) => formatVipHeadlineItem({
      sourceName: localizeSource(a.source, lang),
      title: flashTitleOf(a),
      url: buildRealtimeDeepLink(env, a.id),
      lang,
      maxLen: vipTitleCap
    })
  );
  const seoTags = buildMultilingualSeoHashtags(newsOnly);
  const suffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang),
    "",
    seoTags
  ];
  const compactSuffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    seoTags
  ];
  const flashHint = top3[0] ? (lang === "zh-hans" ? top3[0].title_zh : top3[0].title_en) || "" : "";
  const shareLabel = getLocalizedShareLabel(lang, true);
  const waveId = createChannelWaveId();
  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "flash", lang, waveId) }
      ],
      [
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin_ai") }
      ],
      [
        { text: shareLabel, url: buildShareGroupUrl(env, flashHint, lang) }
      ]
    ]
  };
  const text = fitDigestLinesForPhoto(lines, moreHeaderLines, moreItemLines, suffixLines, compactSuffixLines);
  const surfacedRest = rest.filter((a) => a?.id && text.includes(`rt_${a.id}`));
  const pushedOutIds = [
    ...top3.map((a) => a.id),
    ...surfacedRest.map((a) => a.id),
    ...celebPick?.id ? [celebPick.id] : [],
    ...toolPick?.id ? [toolPick.id] : []
  ].filter(Boolean).map((id) => String(id));
  const waveSnapshot = {
    v: 1,
    waveId,
    kind: "ai_flash",
    track: "flash",
    sourceLang: lang,
    leadIds: top3.map((a) => String(a.id)),
    celebId: celebPick?.id ? String(celebPick.id) : "",
    extraCelebs,
    toolId: toolPick?.id ? String(toolPick.id) : "",
    extraTools,
    restIds: surfacedRest.map((a) => String(a.id)),
    createdAt: (/* @__PURE__ */ new Date()).toISOString()
  };
  const { aiBanner } = getTrackBannerUrls(env);
  return {
    text,
    replyMarkup,
    photoUrl: aiBanner,
    fallbackPhotoUrl: "",
    count: newsOnly.length,
    leadArticles: top3,
    celebPick: celebPick || null,
    toolPick: toolPick || null,
    pushedIds: [...new Set(pushedOutIds)],
    waveId,
    waveSnapshot
  };
}
__name(buildPublicRealtimeFlashMessage, "buildPublicRealtimeFlashMessage");
async function pushPublicRealtimeFlash(env, newArticles = [], { now = /* @__PURE__ */ new Date(), excludeMirrorUserIds = [] } = {}) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };
  const pushedIdSet = await _loadRecentPushedIds(env, "recent_pushed_public_ids");
  const incoming = (Array.isArray(newArticles) ? newArticles : []).filter(
    (a) => a && Number(a.pushed_public || 0) !== 1 && !(a.id && pushedIdSet.has(String(a.id)))
  );
  const newsCandidates = incoming.filter((a) => a.category === "news");
  if (!newsCandidates.length) {
    return { ok: false, skipped: "No new news articles" };
  }
  const merged = [...incoming];
  const mergedIds = new Set(merged.map((a) => String(a.id)));
  const hasCeleb = merged.some((a) => a.category === "celebrity");
  const hasTool = merged.some((a) => a.category === "tools" || a.category === "freebies" || a.category === "consumer_ai");
  if (env.DB && (!hasCeleb || !hasTool)) {
    const since48h = new Date(Date.now() - 48 * 3600 * 1e3).toISOString();
    try {
      if (!hasCeleb) {
        const cRes = await env.DB.prepare(
          `SELECT * FROM articles
           WHERE category = 'celebrity' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
           ORDER BY published_at DESC LIMIT 12`
        ).bind(since48h).all();
        for (const r of cRes.results || []) {
          if (r?.id && !mergedIds.has(String(r.id)) && !pushedIdSet.has(String(r.id))) {
            merged.push(r);
            mergedIds.add(String(r.id));
          }
        }
      }
      if (!hasTool) {
        const tRes = await env.DB.prepare(
          `SELECT * FROM articles
           WHERE category IN ('tools', 'freebies', 'consumer_ai') AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
           ORDER BY published_at DESC LIMIT 12`
        ).bind(since48h).all();
        for (const r of tRes.results || []) {
          if (r?.id && !mergedIds.has(String(r.id)) && !pushedIdSet.has(String(r.id))) {
            merged.push(r);
            mergedIds.add(String(r.id));
          }
        }
      }
    } catch {
    }
  }
  const recentPublic = await _loadRecentPushedNewsMeta(env, "recent_pushed_public_news_meta");
  const lang = env.DEFAULT_LANG || "en";
  const built = await buildPublicRealtimeFlashMessage(env, merged, {
    lang,
    recentlyPushed: recentPublic,
    pushedIds: pushedIdSet
  });
  if (!built) return { ok: false, skipped: "Duplicate or empty flash" };
  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok) {
    if (built.waveSnapshot) {
      await saveChannelWaveSnapshot(env, built.waveSnapshot);
    }
    await _saveRecentPushedNewsMeta(
      env,
      "recent_pushed_public_news_meta",
      recentPublic,
      built.leadArticles || []
    );
    const idsToMark = built.pushedIds || [];
    await _saveRecentPushedIds(env, "recent_pushed_public_ids", pushedIdSet, idsToMark);
    if (env.DB) {
      for (const id of idsToMark) {
        try {
          await env.DB.prepare("UPDATE articles SET pushed_public = 1 WHERE id = ?").bind(id).run();
        } catch {
        }
      }
    }
    if (built.waveSnapshot) {
      mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, {
        excludeUserIds: excludeMirrorUserIds,
        now
      });
    }
  }
  return {
    ok: Boolean(res?.ok),
    message_id: res?.result?.message_id,
    count: built.count,
    hasCeleb: Boolean(built.celebPick),
    hasTool: Boolean(built.toolPick),
    pushedCount: (built.pushedIds || []).length,
    mirror
  };
}
__name(pushPublicRealtimeFlash, "pushPublicRealtimeFlash");
async function publishPinnedGroupPanel(env, chatId = env.TG_PUBLIC_CHAT_ID, { editExisting = false } = {}) {
  if (!chatId) return { ok: false, error: "chatId required" };
  const lang = env.DEFAULT_LANG || "en";
  const isFin = getWorkerTrackMode(env) === "finance";
  const sisterUrl = String(
    env.SISTER_CHANNEL_URL || (isFin ? "https://t.me/AINewsRadarDaily" : "https://t.me/GlobalMacroRadar")
  ).trim();
  let text;
  let replyMarkup;
  if (isFin) {
    const finBanner = await buildFinVipUnlockBannerHtml(env, lang);
    text = `\u{1F4CC} <b>Macro &amp; Finance Radar \u2014 Quick Navigation</b>
<i>Skip $1,500+/yr of Bloomberg \xB7 WSJ \xB7 FT \xB7 Reuters \xB7 Quality-Scored &amp; Deduplicated Global Finance</i>

\u{1F4C5} <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to read paid market briefings (\u{1F3E6} 2 pts/article)
\u{1F310} <b>15-Language Bot Translation</b>: Tap the \u{1F310} Translate button on any post for instant 1:1 translation (\u{1F1EA}\u{1F1F8} \u{1F1F7}\u{1F1FA} \u{1F1EF}\u{1F1F5} \u{1F1F0}\u{1F1F7} \u{1F1E6}\u{1F1EA} \u{1F1EB}\u{1F1F7} +9)
\u{1FA99} <b>Zero-KYC USDT (Base / TRC20)</b>: Unlimited Finance VIP or <b>30% OFF AI + Finance Dual Bundle</b>

${finBanner}

#GlobalFinance #Macro #Markets #Bloomberg #WSJ #FinancialTimes #Reuters`;
    replyMarkup = {
      inline_keyboard: [
        [
          { text: "\u{1F4C5} Check-in Finance (+10 pts)", url: buildActionDeepLink(env, "checkin_fin") }
        ],
        [
          { text: "\u{1F4B9} Finance Desk", url: buildActionDeepLink(env, "finance") },
          { text: "\u{1F3DB}\uFE0F Finance Library", url: buildActionDeepLink(env, "lib_fin") }
        ],
        [
          { text: "\u{1F451} Finance VIP & Dual -30%", url: buildActionDeepLink(env, "vip_finance") },
          { text: "\u{1F916} AI Tech Channel", url: sisterUrl }
        ],
        [
          { text: "\u{1F310} EN \u2794 \u{1F916} 15 Langs", url: buildActionDeepLink(env, "lang") },
          { text: "\u{1F4E4} Share", url: buildShareGroupUrl(env, "", "en") }
        ]
      ]
    };
  } else {
    const vipBanner = await buildVipUnlockBannerHtml(env, lang);
    text = `\u{1F4CC} <b>AI Tech Radar \u2014 Quick Navigation</b>
<i>Skip $1,500+/yr of Bloomberg \xB7 FT \xB7 NYT \xB7 The Information \xB7 Frontier AI + Silicon Valley X + 24h Tools</i>

\u{1F4C5} <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to read AI briefings (\u{1F48E} 2 pts \xB7 \u26A1 1 pt)
\u{1F310} <b>15-Language Bot Translation</b>: Tap the \u{1F310} Translate button on any post for instant 1:1 translation (\u{1F1EA}\u{1F1F8} \u{1F1F7}\u{1F1FA} \u{1F1EF}\u{1F1F5} \u{1F1F0}\u{1F1F7} \u{1F1E6}\u{1F1EA} \u{1F1EB}\u{1F1F7} +9)
\u{1FA99} <b>Zero-KYC USDT (Base / TRC20)</b>: Unlimited AI VIP or <b>30% OFF AI + Finance Dual Bundle</b>

${vipBanner}

#AINews #ArtificialIntelligence #OpenAI #Anthropic #Bloomberg #FinancialTimes`;
    replyMarkup = {
      inline_keyboard: [
        [
          { text: "\u{1F4C5} Check-in AI (+10 pts)", url: buildActionDeepLink(env, "checkin_ai") }
        ],
        [
          { text: "\u{1F916} AI Briefing", url: buildActionDeepLink(env, "today") },
          { text: "\u{1F4DA} AI Library", url: buildActionDeepLink(env, "lib_ai") }
        ],
        [
          { text: "\u{1F451} AI VIP & Dual -30%", url: buildActionDeepLink(env, "vip") },
          { text: "\u{1F4C8} Macro Finance Channel", url: sisterUrl }
        ],
        [
          { text: "\u{1F310} EN \u2794 \u{1F916} 15 Langs", url: buildActionDeepLink(env, "lang") },
          { text: "\u{1F4E4} Share", url: buildShareGroupUrl(env, "", "en") }
        ]
      ]
    };
  }
  const stateKey = `pinned_panel_${chatId}`;
  if (editExisting && env?.DB) {
    const existingIdRaw = await getSystemState(env, stateKey, "");
    const existingId = parseInt(String(existingIdRaw || ""), 10);
    if (Number.isFinite(existingId) && existingId > 0) {
      const edited = await editMessageText(env, chatId, existingId, text, { reply_markup: replyMarkup });
      const desc = String(edited?.description || "").toLowerCase();
      if (edited?.ok || desc.includes("message is not modified")) {
        return { ok: true, edited: true, message_id: existingId };
      }
    }
  }
  const sent = await sendMessage(env, chatId, text, { reply_markup: replyMarkup });
  if (sent?.ok && sent.result?.message_id) {
    await pinChatMessage(env, chatId, sent.result.message_id, true);
    await setSystemState(env, stateKey, String(sent.result.message_id));
  }
  return sent;
}
__name(publishPinnedGroupPanel, "publishPinnedGroupPanel");
function trimConciseHeadline(text, maxChars = 76) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= maxChars) return clean;
  return `${clean.slice(0, maxChars - 1).trim()}\u2026`;
}
__name(trimConciseHeadline, "trimConciseHeadline");
function getOtherCategoryBadge(cat, isZh) {
  if (cat === "tools") return isZh ? "\u{1F525} 24h \u98D9\u5347\u5DE5\u5177" : "\u{1F525} 24h Surging Tool";
  if (cat === "freebies") return isZh ? "\u{1F193} \u514D\u8D39\u5E73\u66FF" : "\u{1F193} Free Alternative";
  return isZh ? "\u2728 \u96F6\u95E8\u69DB\u795E\u5668" : "\u2728 Zero-Code AI";
}
__name(getOtherCategoryBadge, "getOtherCategoryBadge");
function extractCelebHandleLabel(article) {
  const rawAuthor = String(article?.author || "").trim();
  if (rawAuthor.startsWith("{")) {
    try {
      const meta = JSON.parse(rawAuthor);
      if (meta.handle) return meta.handle.startsWith("@") ? meta.handle : `@${meta.handle}`;
      if (meta.author_name) return meta.author_name;
    } catch {
    }
  }
  const src = String(article?.source || "").trim();
  const m = src.match(/@[A-Za-z0-9_]+/);
  if (m) return m[0];
  return src || "X";
}
__name(extractCelebHandleLabel, "extractCelebHandleLabel");
function curateVipBriefingSlice(articles = [], { recentlyPushed = [] } = {}) {
  const list = Array.isArray(articles) ? articles : [];
  const rawNews = list.filter((a) => a && a.category === "news");
  const { primaryLeads, followups } = rankAndDisperseNews(rawNews, { recentlyPushed });
  const rawCeleb = list.filter((a) => a && a.category === "celebrity");
  let maxCelebMs = 0;
  for (const a of rawCeleb) {
    const tMs = Date.parse(a.published_at || "");
    if (Number.isFinite(tMs) && tMs > maxCelebMs) maxCelebMs = tMs;
  }
  const celebAll = [...rawCeleb].sort((a, b) => {
    const diff = scoreCelebrityArticle(b, maxCelebMs) - scoreCelebrityArticle(a, maxCelebMs);
    if (Math.abs(diff) >= 1) return diff;
    return String(b.published_at || "").localeCompare(String(a.published_at || ""));
  });
  const otherPriority = { tools: 0, freebies: 1, consumer_ai: 2 };
  const otherAll = list.filter((a) => a && a.category in otherPriority).sort((a, b) => {
    const pDiff = (otherPriority[a.category] ?? 9) - (otherPriority[b.category] ?? 9);
    if (pDiff !== 0) return pDiff;
    return String(b.published_at || "").localeCompare(String(a.published_at || ""));
  });
  return {
    leadNews: primaryLeads.slice(0, 3),
    followupNews: followups,
    totalNews: rawNews.length,
    celebPick: celebAll[0] || null,
    totalCelebs: celebAll.length,
    otherPick: otherAll[0] || null,
    totalOthers: otherAll.length
  };
}
__name(curateVipBriefingSlice, "curateVipBriefingSlice");
async function buildVipBriefingCard(env, slice, lang = "en", { mode = "realtime", dndInfo = null, isChannel = false } = {}) {
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const header = mode === "morning" ? isZh ? "\u{1F916}\u2600\uFE0F <b>\u3010AI \u79D1\u6280 \xB7 VIP \u65E9\u5B89\u901F\u89C8\u3011</b> \xB7 <code>\u9694\u591C\u7CBE\u9009</code>" : "\u{1F916}\u2600\uFE0F <b>[AI TECH \xB7 MORNING BRIEF]</b> \xB7 <code>Overnight</code>" : isZh ? "\u{1F916} <b>\u3010AI \u79D1\u6280 \xB7 VIP \u7126\u70B9\u901F\u9012\u3011</b> \xB7 <code>\u521A\u521A\u66F4\u65B0</code>" : "\u{1F916} <b>[AI TECH \xB7 VIP BRIEFING]</b> \xB7 <code>Just Updated</code>";
  const cardTitleMap = await localizeArticlesBatch(
    env,
    [...slice.leadNews, slice.celebPick, slice.otherPick].filter(Boolean),
    lang
  );
  const cardTitleOf = /* @__PURE__ */ __name((a) => cardTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "cardTitleOf");
  const moreNewsTag = slice.totalNews > slice.leadNews.length ? isZh ? `  \xB7 \u672C\u6B21\u65B0\u8FDB +${slice.totalNews} \u6761` : `  \xB7 +${slice.totalNews} new` : "";
  const buildCardParts = /* @__PURE__ */ __name((titleCap) => {
    const lines = [header, TRACK_DIVIDER_AI, t(lang, "aiTrackQuote"), ""];
    if (slice.leadNews.length) {
      lines.push(isZh ? `\u{1F4A0} <b>AI \u5934\u6761\u8D44\u8BAF</b>${moreNewsTag}` : `\u{1F4A0} <b>Top AI News</b>${moreNewsTag}`, "");
      for (let i = 0; i < slice.leadNews.length; i += 1) {
        const a = slice.leadNews[i];
        const icon = a.is_premium ? "\u{1F48E}" : "\u26A1";
        lines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `${icon} ${localizeSource(a.source, lang)}`,
            title: capDigestHeadline(cardTitleOf(a), titleCap),
            url: buildVipArticleDeepLink(env, a.id),
            lang,
            track: "ai"
          }),
          ""
        );
      }
    }
    if (slice.celebPick) {
      const a = slice.celebPick;
      const rawT = cardTitleOf(a);
      const handle = escapeHtml(extractCelebHandleLabel(a));
      const mediaTag = getCelebMediaPrefix(a);
      const url = buildVipArticleDeepLink(env, a.id);
      const cleanTitle = stripRedundantTweetPrefix(rawT, {
        name: handle.replace(/^@/, ""),
        handle: handle.startsWith("@") ? handle : ""
      });
      const conciseTitle = escapeHtml(trimConciseHeadline(cleanTitle || rawT, titleCap > 0 ? Math.min(titleCap, isZh ? 50 : 72) : isZh ? 58 : 90));
      const moreTag = slice.totalCelebs > 1 ? isZh ? ` \xB7 \u5171 ${slice.totalCelebs} \u6761` : ` \xB7 ${slice.totalCelebs} new` : "";
      lines.push(
        isZh ? `\u{1F5E3}\uFE0F <b>\u9644 \xB7 \u5927V\u98CE\u5411 (1\u6761)</b>${moreTag}` : `\u{1F5E3}\uFE0F <b>AI Leader Pick \xB7 1 of ${slice.totalCelebs}</b>`,
        `\u203A <b>${handle}</b> \xB7 ${mediaTag}<a href="${url}">${conciseTitle}</a>`,
        ""
      );
    }
    if (slice.otherPick) {
      const a = slice.otherPick;
      const badge = getOtherCategoryBadge(a.category, isZh);
      const url = buildVipArticleDeepLink(env, a.id);
      const conciseTitle = escapeHtml(trimConciseHeadline(cardTitleOf(a), titleCap > 0 ? Math.min(titleCap, isZh ? 48 : 70) : isZh ? 56 : 86));
      lines.push(
        isZh ? `\u{1F6E0}\uFE0F <b>\u9644 \xB7 \u5B9E\u7528\u7CBE\u9009 (1\u6761)</b>` : `\u{1F6E0}\uFE0F <b>Practical Pick \xB7 1 Highlight</b>`,
        `\u203A <b>${badge}</b> \xB7 <a href="${url}">${conciseTitle}</a>`,
        ""
      );
    }
    lines.push(
      isZh ? "\u5176\u4F59\u66F4\u65B0\u5DF2\u81EA\u52A8\u6298\u53E0\uFF0C\u70B9\u51FB\u4E0B\u65B9\u6309\u94AE\u6309\u9700\u67E5\u770B \u{1F447}" : "<i>More updates folded below \u2014 tap a category to explore \u{1F447}</i>"
    );
    return { prefixLines: lines };
  }, "buildCardParts");
  const newsCountSuffix = slice.totalNews > 0 ? ` (${slice.totalNews})` : "";
  const celebCountSuffix = slice.totalCelebs > 0 ? ` (${slice.totalCelebs})` : "";
  const otherCountSuffix = slice.totalOthers > 0 ? ` (${slice.totalOthers})` : "";
  let inlineKeyboard;
  if (isChannel) {
    inlineKeyboard = [
      [
        {
          text: isZh ? `\u{1F4F0} \u67E5\u770B\u5168\u90E8\u66F4\u65B0\u8D44\u8BAF${newsCountSuffix}` : `\u{1F4F0} All New Headlines${newsCountSuffix}`,
          url: buildActionDeepLink(env, "today")
        }
      ],
      [
        {
          text: isZh ? `\u{1F5E3}\uFE0F \u5927V\u6700\u65B0\u52A8\u6001${celebCountSuffix}` : `\u{1F5E3}\uFE0F AI Leaders${celebCountSuffix}`,
          url: buildActionDeepLink(env, "extras")
        },
        {
          text: isZh ? `\u{1F6E0}\uFE0F \u98D9\u5347\u699C & \u5E73\u66FF${otherCountSuffix}` : `\u{1F6E0}\uFE0F Tools & Freebies${otherCountSuffix}`,
          url: buildActionDeepLink(env, "freebies")
        }
      ]
    ];
  } else {
    const dndText = dndInfo ? dndInfo.enabled ? isZh ? `\u{1F319} \u514D\u6253\u6270 ${dndInfo.range}` : `\u{1F319} DND ${dndInfo.range}` : isZh ? "\u{1F514} \u514D\u6253\u6270\uFF1A\u5DF2\u5173\u95ED" : "\u{1F514} DND: Off" : isZh ? "\u{1F319} \u514D\u6253\u6270\u8BBE\u7F6E" : "\u{1F319} Quiet Hours";
    inlineKeyboard = [
      [
        {
          text: isZh ? `\u{1F4F0} \u66F4\u591A\u66F4\u65B0\u8D44\u8BAF${newsCountSuffix}` : `\u{1F4F0} More News${newsCountSuffix}`,
          callback_data: "today"
        },
        {
          text: isZh ? `\u{1F5E3}\uFE0F \u5927V\u66F4\u65B0${celebCountSuffix}` : `\u{1F5E3}\uFE0F AI Leaders${celebCountSuffix}`,
          callback_data: "extras:celebrity"
        }
      ],
      [
        {
          text: isZh ? `\u{1F6E0}\uFE0F \u5DE5\u5177 & \u5E73\u66FF${otherCountSuffix}` : `\u{1F6E0}\uFE0F Tools & Freebies${otherCountSuffix}`,
          callback_data: slice.otherPick?.category === "freebies" ? "extras:freebies" : "extras:tools"
        },
        {
          text: dndText,
          callback_data: "menu:dnd"
        }
      ]
    ];
  }
  const { aiBanner } = getTrackBannerUrls(env);
  return {
    text: fitTitledDigestForPhoto(buildCardParts, { lang }),
    replyMarkup: { inline_keyboard: inlineKeyboard },
    photoUrl: aiBanner,
    fallbackPhotoUrl: ""
  };
}
__name(buildVipBriefingCard, "buildVipBriefingCard");
async function pushVipRealtimeAlerts(env, newArticles = [], { now = /* @__PURE__ */ new Date() } = {}) {
  if (!newArticles.length) return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoNews: true };
  const recentVip = await _loadRecentPushedNewsMeta(env, "recent_pushed_vip_news_meta");
  const slice = curateVipBriefingSlice(newArticles, { recentlyPushed: recentVip });
  if (!slice.leadNews.length) {
    return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoNews: true };
  }
  await _saveRecentPushedNewsMeta(env, "recent_pushed_vip_news_meta", recentVip, slice.leadNews);
  let sentVipGroup = 0;
  let sentVipDms = 0;
  let skippedDnd = 0;
  if (env.TG_VIP_CHAT_ID) {
    const chLang = env.DEFAULT_LANG || "en";
    const card = await buildVipBriefingCard(env, slice, chLang, { mode: "realtime", isChannel: true });
    const res = await sendRichPhotoOrMessage(env, env.TG_VIP_CHAT_ID, card.text, {
      photoUrl: card.photoUrl,
      fallbackPhotoUrl: card.fallbackPhotoUrl,
      reply_markup: card.replyMarkup,
      protect_content: true
    });
    if (res?.ok) sentVipGroup = 1;
  }
  const nowIso = now.toISOString();
  const vipUsersRes = await env.DB.prepare(
    `SELECT user_id, lang, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset
     FROM users
     WHERE vip_until IS NOT NULL AND vip_until > ? AND realtime_enabled = 1
     LIMIT 300`
  ).bind(nowIso).all();
  const vipUsers = vipUsersRes.results || [];
  const sentUserIds = [];
  if (vipUsers.length) {
    const cardCache = /* @__PURE__ */ new Map();
    for (const u of vipUsers) {
      if (isUserInDndWindow(u, now)) {
        skippedDnd += 1;
        continue;
      }
      const lang = u.lang || "en";
      const dndInfo = formatDndWindowLabel(u);
      const cacheKey = `${lang}|${dndInfo.enabled ? dndInfo.range : "off"}`;
      let cachedCard = cardCache.get(cacheKey);
      if (!cachedCard) {
        cachedCard = await buildVipBriefingCard(env, slice, lang, {
          mode: "realtime",
          dndInfo,
          isChannel: false
        });
        cardCache.set(cacheKey, cachedCard);
      }
      const res = await sendRichPhotoOrMessage(env, u.user_id, cachedCard.text, {
        photoUrl: cachedCard.photoUrl,
        fallbackPhotoUrl: cachedCard.fallbackPhotoUrl,
        reply_markup: cachedCard.replyMarkup,
        protect_content: true
      });
      if (res?.ok) {
        sentVipDms += 1;
        sentUserIds.push(String(u.user_id));
      }
    }
  }
  for (const a of newArticles) {
    if (a?.id && a.category !== "finance") {
      await env.DB.prepare("UPDATE articles SET pushed_vip = 1 WHERE id = ?").bind(a.id).run();
    }
  }
  return { sentVipGroup, sentVipDms, skippedDnd, sentUserIds };
}
__name(pushVipRealtimeAlerts, "pushVipRealtimeAlerts");
function curateFinanceVipSlice(env, articles = [], { recentlyPushed = [] } = {}) {
  const { financeMinPushScore } = getQualityConfig(env);
  const rawFin = (Array.isArray(articles) ? articles : []).filter((a) => a && a.category === "finance");
  if (!rawFin.length) return { leadFinance: [], followups: [], totalFinance: 0 };
  const { primaryLeads, followups } = rankAndDisperseNews(rawFin, {
    recentlyPushed,
    minQualityScore: financeMinPushScore,
    excludeFollowups: true
  });
  return {
    leadFinance: interleaveBySource(primaryLeads).slice(0, 3),
    followups,
    totalFinance: rawFin.length
  };
}
__name(curateFinanceVipSlice, "curateFinanceVipSlice");
async function buildFinanceVipBriefingCard(env, slice, lang = "en", { mode = "realtime", dndInfo = null, isChannel = false } = {}) {
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const header = mode === "morning" ? isZh ? "\u{1F4C8}\u2600\uFE0F <b>\u3010\u5168\u7403\u8D22\u7ECF \xB7 VIP \u65E9\u5B89\u5185\u53C2\u3011</b> \xB7 <code>\u9694\u591C\u7CBE\u9009</code>" : "\u{1F4C8}\u2600\uFE0F <b>[MACRO FINANCE \xB7 VIP MORNING]</b> \xB7 <code>Overnight</code>" : isZh ? "\u{1F4C8} <b>\u3010\u5168\u7403\u8D22\u7ECF \xB7 VIP \u7126\u70B9\u901F\u9012\u3011</b> \xB7 <code>\u521A\u521A\u66F4\u65B0</code>" : "\u{1F4C8} <b>[MACRO FINANCE \xB7 VIP BRIEFING]</b> \xB7 <code>Just Updated</code>";
  const cardTitleMap = await localizeArticlesBatch(env, slice.leadFinance || [], lang);
  const titleOf = /* @__PURE__ */ __name((a) => cardTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "titleOf");
  const moreTag = slice.totalFinance > slice.leadFinance.length ? isZh ? `  \xB7 \u672C\u6B21\u65B0\u8FDB +${slice.totalFinance} \u7BC7` : `  \xB7 +${slice.totalFinance} new` : "";
  const buildParts = /* @__PURE__ */ __name((titleCap) => {
    const lines = [header, TRACK_DIVIDER_FINANCE, t(lang, "finTrackQuote"), ""];
    if (slice.leadFinance.length) {
      lines.push(isZh ? `\u{1F3E6} <b>\u9AD8\u5206\u8D22\u7ECF\u7CBE\u9009</b>${moreTag}` : `\u{1F3E6} <b>Top Finance Leads</b>${moreTag}`, "");
      for (let i = 0; i < slice.leadFinance.length; i += 1) {
        const a = slice.leadFinance[i];
        const qScore = Number(a.quality_score || 0);
        const qTag = qScore > 0 ? ` \xB7 \u2B50${Math.round(qScore)}` : "";
        lines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `\u{1F3E6} ${localizeSource(a.source, lang)}${qTag}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildFinanceVipDeepLink(env, a.id),
            lang,
            track: "finance"
          }),
          ""
        );
      }
    }
    lines.push(
      isZh ? "\u5176\u4F59\u540C\u9898\u591A\u4FE1\u6E90\u62A5\u9053\u5DF2\u81EA\u52A8\u5F52\u6863\u81F3\u8D22\u7ECF\u5E93\uFF0C\u70B9\u51FB\u4E0B\u65B9\u6309\u94AE\u968F\u65F6\u7FFB\u9605 \u{1F447}" : "<i>Additional coverage &amp; multi-source comparisons archived below \u{1F447}</i>"
    );
    return { prefixLines: lines };
  }, "buildParts");
  let inlineKeyboard;
  if (isChannel) {
    inlineKeyboard = [
      [
        {
          text: isZh ? `\u{1F4B9} \u67E5\u770B\u5168\u90E8\u8D22\u7ECF\u7CBE\u9009` : `\u{1F4B9} All Finance Headlines`,
          url: buildActionDeepLink(env, "finance")
        },
        {
          text: t(lang, "btnFinLibrary"),
          url: buildActionDeepLink(env, "lib_fin")
        }
      ]
    ];
  } else {
    const dndText = dndInfo ? dndInfo.enabled ? isZh ? `\u{1F319} \u514D\u6253\u6270 ${dndInfo.range}` : `\u{1F319} DND ${dndInfo.range}` : isZh ? "\u{1F514} \u514D\u6253\u6270\uFF1A\u5DF2\u5173\u95ED" : "\u{1F514} DND: Off" : isZh ? "\u{1F319} \u514D\u6253\u6270\u8BBE\u7F6E" : "\u{1F319} Quiet Hours";
    inlineKeyboard = [
      [
        { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" },
        { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" }
      ],
      [
        { text: t(lang, "btnSearchFinLib"), callback_data: "libsearch:fin" },
        { text: dndText, callback_data: "menu:dnd" }
      ]
    ];
  }
  const { financeBanner } = getTrackBannerUrls(env);
  return {
    text: fitTitledDigestForPhoto(buildParts, { lang }),
    replyMarkup: { inline_keyboard: inlineKeyboard },
    photoUrl: financeBanner,
    fallbackPhotoUrl: ""
  };
}
__name(buildFinanceVipBriefingCard, "buildFinanceVipBriefingCard");
async function pushFinanceVipAlerts(env, newArticles = [], { now = /* @__PURE__ */ new Date() } = {}) {
  const finIncoming = (Array.isArray(newArticles) ? newArticles : []).filter((a) => a && a.category === "finance");
  if (!finIncoming.length) {
    return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoFinance: true };
  }
  const recentFinVip = await _loadRecentPushedNewsMeta(env, "recent_pushed_finance_vip_meta");
  const slice = curateFinanceVipSlice(env, finIncoming, { recentlyPushed: recentFinVip });
  if (!slice.leadFinance.length) {
    return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoFinance: true };
  }
  await _saveRecentPushedNewsMeta(env, "recent_pushed_finance_vip_meta", recentFinVip, slice.leadFinance);
  let sentVipGroup = 0;
  let sentVipDms = 0;
  let skippedDnd = 0;
  if (env.TG_VIP_CHAT_ID) {
    const chLang = env.DEFAULT_LANG || "en";
    const card = await buildFinanceVipBriefingCard(env, slice, chLang, { mode: "realtime", isChannel: true });
    const res = await sendRichPhotoOrMessage(env, env.TG_VIP_CHAT_ID, card.text, {
      photoUrl: card.photoUrl,
      fallbackPhotoUrl: card.fallbackPhotoUrl,
      reply_markup: card.replyMarkup,
      protect_content: true
    });
    if (res?.ok) sentVipGroup = 1;
  }
  const nowIso = now.toISOString();
  const finVipUsersRes = await env.DB.prepare(
    `SELECT user_id, lang, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset
     FROM users
     WHERE fin_vip_until IS NOT NULL AND fin_vip_until > ? AND realtime_enabled = 1
     LIMIT 300`
  ).bind(nowIso).all();
  const sentUserIds = [];
  const finVipUsers = finVipUsersRes.results || [];
  if (finVipUsers.length) {
    const cardCache = /* @__PURE__ */ new Map();
    for (const u of finVipUsers) {
      if (isUserInDndWindow(u, now)) {
        skippedDnd += 1;
        continue;
      }
      const lang = u.lang || "en";
      const dndInfo = formatDndWindowLabel(u);
      const cacheKey = `${lang}|${dndInfo.enabled ? dndInfo.range : "off"}`;
      let cachedCard = cardCache.get(cacheKey);
      if (!cachedCard) {
        cachedCard = await buildFinanceVipBriefingCard(env, slice, lang, {
          mode: "realtime",
          dndInfo,
          isChannel: false
        });
        cardCache.set(cacheKey, cachedCard);
      }
      const res = await sendRichPhotoOrMessage(env, u.user_id, cachedCard.text, {
        photoUrl: cachedCard.photoUrl,
        fallbackPhotoUrl: cachedCard.fallbackPhotoUrl,
        reply_markup: cachedCard.replyMarkup,
        protect_content: true
      });
      if (res?.ok) {
        sentVipDms += 1;
        sentUserIds.push(String(u.user_id));
      }
    }
  }
  for (const a of finIncoming) {
    if (a?.id) {
      await env.DB.prepare("UPDATE articles SET pushed_vip = 1 WHERE id = ?").bind(a.id).run();
    }
  }
  return { sentVipGroup, sentVipDms, skippedDnd, sentUserIds };
}
__name(pushFinanceVipAlerts, "pushFinanceVipAlerts");
function formatWaveSecondaryLine(article, { title, url, isTrackVip, lang, maxLen }) {
  const src = localizeSource(article.source, lang);
  if (isTrackVip) {
    const clipped = capDigestHeadline(title, maxLen);
    return `\u25B8 <b>${escapeHtml(src)}</b> \xB7 <a href="${url}">${escapeHtml(clipped)}</a>`;
  }
  return formatVipHeadlineItem({ sourceName: src, title, url, lang, maxLen });
}
__name(formatWaveSecondaryLine, "formatWaveSecondaryLine");
function buildWaveReplyMarkup(env, user, wave, { needCheckinAction = false } = {}) {
  const lang = user?.lang || "en";
  const isFin = wave?.track === "fin";
  const trackKey = isFin ? "fin" : "ai";
  const mirrorEnabled = isUserChannelMirrorEnabled(user, isFin ? "finance" : "ai");
  const rows = [
    ...needCheckinAction ? [[{ text: t(lang, "btnCheckin"), callback_data: `checkinw:${wave.waveId}` }]] : [],
    [
      {
        text: t(lang, mirrorEnabled ? "btnMirrorOn" : "btnMirrorOff"),
        callback_data: `mirror:toggle:${trackKey}:${wave.waveId}`
      }
    ],
    isFin ? [
      { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" },
      { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" }
    ] : [
      { text: t(lang, "btnToday"), callback_data: "today:ai" },
      { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" }
    ],
    [
      { text: t(lang, "btnLangShort"), callback_data: `menu:langw:${wave.waveId}` },
      { text: t(lang, "btnVipShort"), callback_data: isFin ? "vip:track:finance" : "menu:vip" }
    ]
  ];
  return { inline_keyboard: rows };
}
__name(buildWaveReplyMarkup, "buildWaveReplyMarkup");
async function buildChannelWaveDmPayload(env, user, wave, { introText = "", allowPreview = false, autoMirror = false, rowById = null, prelocalizedMap = null } = {}) {
  if (!wave || !wave.kind) return null;
  const orderedIds = [
    ...wave.leadIds || [],
    ...wave.stdIds || [],
    ...wave.vipIds || [],
    ...wave.restIds || [],
    wave.celebId,
    wave.toolId
  ].filter(Boolean);
  let resolvedRowById = rowById;
  if (!resolvedRowById) {
    const loadedRows = await getArticlesByIds(env, orderedIds);
    resolvedRowById = new Map(loadedRows.map((a) => [String(a.id), a]));
  }
  if (!resolvedRowById || !resolvedRowById.size) return null;
  const pickList = /* @__PURE__ */ __name((ids = []) => (Array.isArray(ids) ? ids : []).map((id) => resolvedRowById.get(String(id))).filter(Boolean), "pickList");
  const lang = user?.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const cjk = isCjkLang(lang);
  const isFin = wave.track === "fin";
  const isTrackVip = isFin ? isUserFinVip(user) : isUserAiVip(user);
  let effectiveIntro = introText;
  if (autoMirror && !effectiveIntro) {
    const meta = getLangMeta(lang);
    effectiveIntro = t(lang, "mirrorAutoPushHeader", { langName: meta.nativeName });
  }
  let needCheckinAction = false;
  if (!isTrackVip) {
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn && !allowPreview) {
      return { needCheckinGate: true, track: isFin ? "fin" : "ai" };
    }
    if (!qState.checkedIn) {
      needCheckinAction = true;
      const hint = isZh ? `\u{1FA99} <i>\u5C1A\u672A\u7B7E\u5230\uFF080/${qState.dailyPoints} \u79EF\u5206\uFF09\xB7 \u7B7E\u5230\u9886\u79EF\u5206\u540E\u5373\u53EF\u70B9\u51FB\u4E0B\u65B9\u6807\u9898\u89E3\u9501</i>` : `\u{1FA99} <i>Not checked in (0/${qState.dailyPoints} credits) \xB7 Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}
${hint}` : hint;
    } else if (autoMirror || !effectiveIntro) {
      const creditHint = isZh ? `\u{1FA99} <i>\u4ECA\u65E5\u5269\u4F59\u79EF\u5206\uFF1A<b>${qState.pointsLeft}/${qState.dailyPoints}</b>\uFF08\u70B9\u51FB\u4EFB\u610F\u65B0\u95FB\u6807\u9898\u786E\u8BA4\u89E3\u9501\uFF09</i>` : `\u{1FA99} <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (Tap any headline to confirm unlock)</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}
${creditHint}` : creditHint;
    }
  }
  const titleMap = prelocalizedMap || await localizeArticlesBatch(env, [...resolvedRowById.values()], lang);
  const titleOf = /* @__PURE__ */ __name((a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "titleOf");
  const divider = isFin ? TRACK_DIVIDER_FINANCE : TRACK_DIVIDER_AI;
  const suffixLines = isTrackVip ? [
    divider,
    isZh ? isFin ? "\u{1F3DB}\uFE0F <i>\u70B9\u4E0B\u65B9\u300C\u8D22\u7ECF\u8D44\u8BAF\u5E93\u300D\u7FFB\u9605\u5168\u5E93\u5B8F\u89C2\u62A5\u9053\u4E0E\u540C\u9898\u5BF9\u6BD4</i>" : "\u{1F4DA} <i>\u70B9\u4E0B\u65B9\u300CAI \u8D44\u8BAF\u5E93\u300D\u7FFB\u9605\u5168\u5E93\u62A5\u9053\u4E0E\u540C\u9898\u5BF9\u6BD4</i>" : isFin ? "\u{1F3DB}\uFE0F <i>Tap Finance Library below to browse all macro coverage</i>" : "\u{1F4DA} <i>Tap AI Library below to browse full coverage</i>"
  ] : [
    divider,
    isFin ? await buildFinVipUnlockBannerHtml(env, lang) : await buildVipUnlockBannerHtml(env, lang)
  ];
  const compactSuffixLines = isTrackVip ? suffixLines : [
    divider,
    isFin ? await buildFinVipUnlockBannerHtml(env, lang, { compact: true }) : await buildVipUnlockBannerHtml(env, lang, { compact: true })
  ];
  const todayLabel = (/* @__PURE__ */ new Date()).toISOString().slice(0, 10);
  const secCap = cjk ? 40 : 68;
  const leadItems = pickList(wave.leadIds);
  const buildWaveParts = /* @__PURE__ */ __name((titleCap) => {
    const prefixLines = [];
    let maskedHeaderLines = [];
    let maskedItemLines = [];
    if (wave.kind === "fin_breaking") {
      prefixLines.push(t(lang, "finBreakingHeader"), TRACK_DIVIDER_FINANCE, t(lang, "finTrackQuote"), "");
      if (effectiveIntro) prefixLines.push(effectiveIntro, "");
      leadItems.forEach((a, i) => {
        const qTag = Number(a.quality_score || 0) > 0 ? ` \xB7 \u2B50${Math.round(Number(a.quality_score))}` : "";
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `\u{1F3E6} ${localizeSource(a.source, lang)}${qTag}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildFinanceRealtimeDeepLink(env, a.id),
            lang,
            track: "finance"
          }),
          ""
        );
      });
    } else if (wave.kind === "fin_digest") {
      const slot = escapeHtml(wave.slotLabel || todayLabel);
      const total = Math.max(leadItems.length, Number(wave.totalCount || 0));
      prefixLines.push(
        t(lang, "finDigestHeader", { slotLabel: slot }),
        TRACK_DIVIDER_FINANCE,
        t(lang, "finTrackQuote"),
        ""
      );
      if (effectiveIntro) prefixLines.push(effectiveIntro, "");
      prefixLines.push(t(lang, total <= 5 ? "sectionFinanceAll" : "sectionFinanceTop5", { visible: leadItems.length, total }), "");
      leadItems.forEach((a, i) => {
        const qTag = Number(a.quality_score || 0) > 0 ? ` \xB7 \u2B50${Math.round(Number(a.quality_score))}` : "";
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `\u{1F3E6} ${localizeSource(a.source, lang)}${qTag}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildFinanceRealtimeDeepLink(env, a.id),
            lang,
            track: "finance"
          }),
          ""
        );
      });
      const vipItems = pickList(wave.vipIds);
      if (vipItems.length) {
        maskedHeaderLines = [
          t(lang, "sectionFinanceMasked", { hidden: Math.max(vipItems.length, total - leadItems.length) }),
          ""
        ];
        maskedItemLines = vipItems.map(
          (a) => formatWaveSecondaryLine(a, {
            title: titleOf(a),
            url: buildFinanceVipDeepLink(env, a.id),
            isTrackVip,
            lang,
            maxLen: secCap
          })
        );
      }
    } else if (wave.kind === "ai_flash") {
      prefixLines.push(t(lang, "publicFlashHeader"), TRACK_DIVIDER_AI, t(lang, "aiTrackQuote"), "");
      if (effectiveIntro) prefixLines.push(effectiveIntro, "");
      leadItems.forEach((a, i) => {
        const badge = a.is_premium ? "\u{1F48E} " : "";
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `${badge}${localizeSource(a.source, lang)}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildRealtimeDeepLink(env, a.id),
            lang,
            track: "ai"
          }),
          ""
        );
      });
      const celebPick = wave.celebId ? resolvedRowById.get(String(wave.celebId)) : null;
      if (celebPick) {
        const rawT = titleOf(celebPick);
        const handle = escapeHtml(extractCelebHandleLabel(celebPick));
        const mediaTag = getCelebMediaPrefix(celebPick);
        const cleanTitle = stripRedundantTweetPrefix(rawT, {
          name: handle.replace(/^@/, ""),
          handle: handle.startsWith("@") ? handle : ""
        });
        const concise = escapeHtml(trimConciseHeadline(cleanTitle || rawT, cjk ? 44 : 74));
        const extraCelebs = Number(wave.extraCelebs || 0);
        const moreBadge = extraCelebs > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraCelebs })}` : "";
        prefixLines.push(
          `${t(lang, "flashCelebSection")}${moreBadge}`,
          `\u203A <b>${handle}</b> \xB7 ${mediaTag}<a href="${buildVipArticleDeepLink(env, celebPick.id)}">${concise}</a>`,
          ""
        );
      }
      const toolPick = wave.toolId ? resolvedRowById.get(String(wave.toolId)) : null;
      if (toolPick) {
        const badge = escapeHtml(getOtherCategoryBadge(toolPick.category, isZh));
        const concise = escapeHtml(trimConciseHeadline(titleOf(toolPick), cjk ? 42 : 70));
        const extraTools = Number(wave.extraTools || 0);
        const moreBadge = extraTools > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraTools })}` : "";
        prefixLines.push(
          `${t(lang, "flashToolSection")}${moreBadge}`,
          `\u203A <b>${badge}</b> \xB7 <a href="${buildVipArticleDeepLink(env, toolPick.id)}">${concise}</a>`,
          ""
        );
      }
      const restItems = pickList(wave.restIds);
      if (restItems.length) {
        maskedHeaderLines = [t(lang, "publicFlashMoreHeader"), ""];
        maskedItemLines = restItems.map(
          (a) => formatWaveSecondaryLine(a, {
            title: titleOf(a),
            url: buildRealtimeDeepLink(env, a.id),
            isTrackVip,
            lang,
            maxLen: secCap
          })
        );
      }
    } else {
      const slot = escapeHtml(wave.slotLabel || todayLabel);
      prefixLines.push(t(lang, "digestHeader", { slotLabel: slot }), TRACK_DIVIDER_AI, t(lang, "aiTrackQuote"), "");
      if (effectiveIntro) prefixLines.push(effectiveIntro, "");
      if (leadItems.length) {
        prefixLines.push(t(lang, "sectionPremiumFree", { n: leadItems.length }), "");
        leadItems.forEach((a, i) => {
          prefixLines.push(
            formatEditorialListItem({
              index: i + 1,
              sourceName: localizeSource(a.source, lang),
              title: capDigestHeadline(titleOf(a), titleCap),
              url: buildArticleDeepLink(env, a.id),
              lang,
              track: "ai"
            }),
            ""
          );
        });
      }
      const stdItems = pickList(wave.stdIds);
      if (stdItems.length) {
        prefixLines.push(t(lang, "sectionStandardFree", { n: stdItems.length }), "");
        stdItems.forEach((a, i) => {
          prefixLines.push(
            formatEditorialListItem({
              index: leadItems.length + i + 1,
              sourceName: localizeSource(a.source, lang),
              title: capDigestHeadline(titleOf(a), titleCap),
              url: buildArticleDeepLink(env, a.id),
              lang,
              track: "ai"
            }),
            ""
          );
        });
      }
      const vipItems = pickList(wave.vipIds);
      if (vipItems.length) {
        maskedHeaderLines = [t(lang, "sectionMaskedVip"), ""];
        maskedItemLines = vipItems.map(
          (a) => formatWaveSecondaryLine(a, {
            title: titleOf(a),
            url: buildVipArticleDeepLink(env, a.id),
            isTrackVip,
            lang,
            maxLen: secCap
          })
        );
      }
    }
    return { prefixLines, maskedHeaderLines, maskedItemLines, suffixLines, compactSuffixLines };
  }, "buildWaveParts");
  const captionText = fitTitledDigestForPhoto(buildWaveParts, { lang });
  const replyMarkup = buildWaveReplyMarkup(env, user, wave, { needCheckinAction });
  const { aiBanner, financeBanner } = getTrackBannerUrls(env);
  return {
    text: captionText,
    replyMarkup,
    photoUrl: isFin ? financeBanner : aiBanner,
    fallbackPhotoUrl: "",
    needCheckinAction
  };
}
__name(buildChannelWaveDmPayload, "buildChannelWaveDmPayload");
async function broadcastChannelWaveMirror(env, wave, { excludeUserIds = [], now = /* @__PURE__ */ new Date(), limit = 20 } = {}) {
  if (!env?.DB || !wave?.waveId) return { sentMirror: 0, skippedMirror: 0 };
  const track = wave.track === "fin" ? "finance" : "ai";
  const subscribers = await getChannelMirrorSubscribers(env, track, limit);
  if (!subscribers.length) return { sentMirror: 0, skippedMirror: 0 };
  const excluded = new Set((Array.isArray(excludeUserIds) ? excludeUserIds : []).map((id) => String(id)));
  const orderedIds = [
    ...wave.leadIds || [],
    ...wave.stdIds || [],
    ...wave.vipIds || [],
    ...wave.restIds || [],
    wave.celebId,
    wave.toolId
  ].filter(Boolean);
  const loadedRows = await getArticlesByIds(env, orderedIds);
  const rowById = new Map(loadedRows.map((a) => [String(a.id), a]));
  if (!rowById.size) return { sentMirror: 0, skippedMirror: 0 };
  const titleMapByLang = /* @__PURE__ */ new Map();
  let sentMirror = 0;
  let skippedMirror = 0;
  for (const u of subscribers) {
    const uid = String(u?.user_id || "");
    if (!uid || excluded.has(uid)) {
      skippedMirror += 1;
      continue;
    }
    const lang = String(u.lang || "en");
    if (lang.toLowerCase() === "en" || isUserInDndWindow(u, now)) {
      skippedMirror += 1;
      continue;
    }
    let titleMap = titleMapByLang.get(lang);
    if (!titleMap) {
      titleMap = await localizeArticlesBatch(env, [...rowById.values()], lang);
      titleMapByLang.set(lang, titleMap);
    }
    const payload = await buildChannelWaveDmPayload(env, u, wave, {
      allowPreview: true,
      autoMirror: true,
      rowById,
      prelocalizedMap: titleMap
    });
    if (!payload || payload.needCheckinGate) {
      skippedMirror += 1;
      continue;
    }
    const res = await sendRichPhotoOrMessage(env, u.user_id, payload.text, {
      photoUrl: payload.photoUrl,
      fallbackPhotoUrl: payload.fallbackPhotoUrl,
      reply_markup: payload.replyMarkup
    });
    if (res?.ok) {
      sentMirror += 1;
    } else {
      skippedMirror += 1;
    }
  }
  return { sentMirror, skippedMirror };
}
__name(broadcastChannelWaveMirror, "broadcastChannelWaveMirror");
async function pushVipMorningCatchup(env, now = /* @__PURE__ */ new Date()) {
  const nowIso = now.toISOString();
  const modeFilter = env?.TRACK_MODE ? getWorkerTrackMode(env) : "dual";
  const vipRes = await env.DB.prepare(
    `SELECT user_id, lang, vip_until, fin_vip_until, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset, last_morning_digest_date, last_fin_morning_date
     FROM users
     WHERE ((vip_until IS NOT NULL AND vip_until > ?) OR (fin_vip_until IS NOT NULL AND fin_vip_until > ?))
       AND realtime_enabled = 1 AND COALESCE(dnd_enabled, 1) = 1
     LIMIT 300`
  ).bind(nowIso, nowIso).all();
  const users = vipRes.results || [];
  if (!users.length) return { sent: 0 };
  const dueUsers = [];
  for (const u of users) {
    const cfg = getUserDndConfig(u);
    if (!cfg.enabled || cfg.startHour === cfg.endHour) continue;
    const clock = getUserLocalClock(u, now);
    if (clock.hour !== cfg.endHour || clock.minute >= 15) continue;
    const rawAi = Boolean(u.vip_until && u.vip_until > nowIso);
    const rawFin = Boolean(u.fin_vip_until && u.fin_vip_until > nowIso);
    const wantAi = modeFilter === "finance" ? false : rawAi && u.last_morning_digest_date !== clock.dateStr;
    const wantFin = modeFilter === "ai" ? false : rawFin && (modeFilter === "finance" ? u.last_fin_morning_date !== clock.dateStr : u.last_morning_digest_date !== clock.dateStr);
    if (wantAi || wantFin) {
      dueUsers.push({
        user: u,
        dateStr: clock.dateStr,
        hasAi: wantAi,
        hasFin: wantFin
      });
    }
  }
  if (!dueUsers.length) return { sent: 0 };
  const since10h = new Date(now.getTime() - 10 * 3600 * 1e3).toISOString();
  const artRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE synced_at >= ? AND category IN ('news', 'finance', 'celebrity', 'tools', 'freebies', 'consumer_ai')
     ORDER BY is_premium DESC, COALESCE(quality_score, 0) DESC, published_at DESC
     LIMIT 90`
  ).bind(since10h).all();
  const overnight = artRes.results || [];
  const aiSlice = modeFilter === "finance" ? { leadNews: [] } : curateVipBriefingSlice(overnight);
  const finSlice = modeFilter === "ai" ? { leadFinance: [] } : curateFinanceVipSlice(env, overnight);
  if (!aiSlice.leadNews.length && !finSlice.leadFinance.length) {
    return { sent: 0, noOvernightNews: true };
  }
  let sent = 0;
  for (const { user: u, dateStr, hasAi, hasFin } of dueUsers) {
    const lang = u.lang || "en";
    const dndInfo = formatDndWindowLabel(u);
    let sentAiOk = false;
    let sentFinOk = false;
    if (hasAi && aiSlice.leadNews.length) {
      const card = await buildVipBriefingCard(env, aiSlice, lang, {
        mode: "morning",
        dndInfo,
        isChannel: false
      });
      const res = await sendRichPhotoOrMessage(env, u.user_id, card.text, {
        photoUrl: card.photoUrl,
        fallbackPhotoUrl: card.fallbackPhotoUrl,
        reply_markup: card.replyMarkup,
        protect_content: true
      });
      if (res?.ok) sentAiOk = true;
    }
    if (hasFin && finSlice.leadFinance.length) {
      const finCard = await buildFinanceVipBriefingCard(env, finSlice, lang, {
        mode: "morning",
        dndInfo,
        isChannel: false
      });
      const finRes = await sendRichPhotoOrMessage(env, u.user_id, finCard.text, {
        photoUrl: finCard.photoUrl,
        fallbackPhotoUrl: finCard.fallbackPhotoUrl,
        reply_markup: finCard.replyMarkup,
        protect_content: true
      });
      if (finRes?.ok) sentFinOk = true;
    }
    if (sentAiOk || sentFinOk) {
      sent += 1;
      if (modeFilter === "finance") {
        await env.DB.prepare("UPDATE users SET last_fin_morning_date = ? WHERE user_id = ?").bind(dateStr, u.user_id).run();
      } else {
        await env.DB.prepare("UPDATE users SET last_morning_digest_date = ? WHERE user_id = ?").bind(dateStr, u.user_id).run();
      }
    }
  }
  return { sent };
}
__name(pushVipMorningCatchup, "pushVipMorningCatchup");

// src/payment.js
function toMicroUnits(amountStr) {
  const num = typeof amountStr === "number" ? amountStr : parseFloat(String(amountStr || "0"));
  if (!Number.isFinite(num) || num <= 0) return 0n;
  return BigInt(Math.round(num * 1e6));
}
__name(toMicroUnits, "toMicroUnits");
function getWalletAddress(env, network) {
  if (network === "trc20") return String(env.WALLET_TRC20_ADDRESS || "").trim();
  if (network === "base_usdc" || network === "base_usdt") {
    return String(env.WALLET_BASE_ADDRESS || "").trim();
  }
  return "";
}
__name(getWalletAddress, "getWalletAddress");
function padEvmAddressTopic(address) {
  const clean = String(address || "").toLowerCase().replace(/^0x/, "");
  return `0x${clean.padStart(64, "0")}`;
}
__name(padEvmAddressTopic, "padEvmAddressTopic");
async function generateUniquePayAmount(env, network, basePrice) {
  const nowIso = (/* @__PURE__ */ new Date()).toISOString();
  const activeRes = await env.DB.prepare(
    "SELECT pay_amount FROM orders WHERE network = ? AND status = 'pending' AND expires_at > ?"
  ).bind(network, nowIso).all();
  const used = new Set((activeRes.results || []).map((r) => String(r.pay_amount)));
  const baseCents = Math.round(Number(basePrice) * 100) / 100;
  for (let attempt = 0; attempt < 80; attempt += 1) {
    const suffix = Math.floor(Math.random() * 989) + 11;
    const candidate = (baseCents + suffix / 1e4).toFixed(4);
    if (!used.has(candidate)) {
      return candidate;
    }
  }
  for (let s = 1; s < 9999; s += 1) {
    const candidate = (baseCents + s / 1e4).toFixed(4);
    if (!used.has(candidate)) return candidate;
  }
  throw new Error("Unable to allocate unique payment amount");
}
__name(generateUniquePayAmount, "generateUniquePayAmount");
async function createVipOrder(env, userId, planCode, network, productLine = "ai") {
  await ensureDualTrackSchema(env);
  const tokenInfo = TOKEN_CONTRACTS[network];
  if (!tokenInfo) throw new Error(`Unsupported network: ${network}`);
  const payAddress = getWalletAddress(env, network);
  if (!payAddress) {
    return { error: "wallet_not_configured" };
  }
  const track = normalizeProductLine(productLine);
  const foundingSold = await getFoundingSoldCount(env);
  const { plans } = getPricingPlans(env, foundingSold, track);
  const plan = plans[planCode];
  if (!plan) throw new Error(`Unsupported plan: ${planCode}`);
  await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE user_id = ? AND status = 'pending'").bind(userId).run();
  const payAmount = await generateUniquePayAmount(env, network, plan.price);
  const now = /* @__PURE__ */ new Date();
  const expires = new Date(now.getTime() + 30 * 60 * 1e3);
  const orderId = `VIP${Date.now().toString(36).toUpperCase()}${Math.floor(Math.random() * 90 + 10)}`;
  const botTrack = getWorkerTrackMode(env);
  await env.DB.prepare(
    `INSERT INTO orders
     (order_id, user_id, plan_code, product_line, bot_track, days, network, base_amount, pay_amount, pay_address, status, created_at, expires_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)`
  ).bind(
    orderId,
    userId,
    plan.code,
    track,
    botTrack,
    plan.days,
    network,
    plan.price,
    payAmount,
    payAddress,
    now.toISOString(),
    expires.toISOString()
  ).run();
  return {
    orderId,
    productLine: track,
    plan,
    tokenInfo,
    payAmount,
    payAddress,
    expiresAt: expires.toISOString()
  };
}
__name(createVipOrder, "createVipOrder");
async function fetchRecentTrc20Transfers(env, walletAddress) {
  const baseUrl = (env.TRONGRID_BASE_URL || "https://api.trongrid.io").replace(/\/$/, "");
  const contract = TOKEN_CONTRACTS.trc20.contract;
  const minTs = Date.now() - 45 * 60 * 1e3;
  const url = `${baseUrl}/v1/accounts/${encodeURIComponent(walletAddress)}/transactions/trc20?only_to=true&only_confirmed=true&limit=50&min_timestamp=${minTs}&contract_address=${contract}`;
  const headers = { Accept: "application/json" };
  if (env.TRONGRID_API_KEY) {
    headers["TRON-PRO-API-KEY"] = env.TRONGRID_API_KEY;
  }
  const res = await fetch(url, { headers });
  if (!res.ok) {
    console.error(`[TRC20 Scanner] HTTP ${res.status}`);
    return [];
  }
  const data = await res.json();
  const rows = Array.isArray(data?.data) ? data.data : [];
  return rows.map((tx) => ({
    txHash: String(tx.transaction_id || ""),
    to: String(tx.to || ""),
    amountMicro: BigInt(tx.value || "0"),
    timestampMs: Number(tx.block_timestamp || 0),
    network: "trc20"
  }));
}
__name(fetchRecentTrc20Transfers, "fetchRecentTrc20Transfers");
function getBaseRpcCandidates(env) {
  const configured = String(env.BASE_RPC_URL || "").trim();
  const list = [
    "https://base-rpc.publicnode.com",
    configured || "https://mainnet.base.org",
    "https://base.meowrpc.com"
  ].filter(Boolean);
  return [...new Set(list)];
}
__name(getBaseRpcCandidates, "getBaseRpcCandidates");
async function baseRpcCall(env, method, params) {
  const rpcs = getBaseRpcCandidates(env);
  for (const rpcUrl of rpcs) {
    try {
      const res = await fetch(rpcUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params })
      });
      if (!res.ok) continue;
      const json = await res.json().catch(() => null);
      if (json && !json.error && json.result !== void 0) {
        return json.result;
      }
    } catch {
    }
  }
  return null;
}
__name(baseRpcCall, "baseRpcCall");
async function fetchRecentBaseTransfers(env, walletAddress, network) {
  const tokenInfo = TOKEN_CONTRACTS[network];
  if (!tokenInfo) return [];
  const latestHex = await baseRpcCall(env, "eth_blockNumber", []);
  const latestBlock = parseInt(latestHex || "0x0", 16);
  if (!latestBlock) return [];
  const fromBlock = Math.max(0, latestBlock - 1200);
  const toTopic = padEvmAddressTopic(walletAddress);
  const logs = await baseRpcCall(env, "eth_getLogs", [
    {
      fromBlock: `0x${fromBlock.toString(16)}`,
      toBlock: `0x${latestBlock.toString(16)}`,
      address: tokenInfo.contract,
      topics: [ERC20_TRANSFER_TOPIC, null, toTopic]
    }
  ]);
  if (!Array.isArray(logs)) return [];
  return logs.map((log) => ({
    txHash: String(log.transactionHash || "").toLowerCase(),
    to: walletAddress.toLowerCase(),
    amountMicro: BigInt(log.data || "0x0"),
    // Approximate timestamp (all logs are within the last ~40 min window)
    timestampMs: Date.now() - (latestBlock - parseInt(log.blockNumber || "0x0", 16)) * 2e3,
    network
  }));
}
__name(fetchRecentBaseTransfers, "fetchRecentBaseTransfers");
async function isTxAlreadyUsed(env, txHash) {
  const row = await env.DB.prepare("SELECT tx_hash FROM used_tx_hashes WHERE tx_hash = ?").bind(txHash).first();
  return Boolean(row);
}
__name(isTxAlreadyUsed, "isTxAlreadyUsed");
async function finalizePaidOrder(env, order, txHash, verifiedAmountStr) {
  const now = /* @__PURE__ */ new Date();
  const nowIso = now.toISOString();
  try {
    await env.DB.prepare(
      "INSERT INTO used_tx_hashes (tx_hash, network, order_id, user_id, amount, created_at) VALUES (?, ?, ?, ?, ?, ?)"
    ).bind(txHash, order.network, order.order_id, order.user_id, verifiedAmountStr, nowIso).run();
  } catch {
    return { alreadyProcessed: true };
  }
  const updateRes = await env.DB.prepare(
    "UPDATE orders SET status = 'paid', tx_hash = ?, paid_at = ? WHERE order_id = ? AND status = 'pending'"
  ).bind(txHash, nowIso, order.order_id).run();
  if ((updateRes?.meta?.changes ?? 0) === 0) {
    return { alreadyProcessed: true };
  }
  const track = normalizeProductLine(order.product_line || "ai");
  const user = await env.DB.prepare("SELECT * FROM users WHERE user_id = ?").bind(order.user_id).first();
  const addMs = Number(order.days) * 86400 * 1e3;
  const aiBaseMs = Math.max(Date.now(), user?.vip_until ? new Date(user.vip_until).getTime() : 0);
  const finBaseMs = Math.max(Date.now(), user?.fin_vip_until ? new Date(user.fin_vip_until).getTime() : 0);
  const newAiIso = track === "ai" || track === "bundle" ? new Date(aiBaseMs + addMs).toISOString() : user?.vip_until || null;
  const newFinIso = track === "finance" || track === "bundle" ? new Date(finBaseMs + addMs).toISOString() : user?.fin_vip_until || null;
  await env.DB.prepare(
    "UPDATE users SET vip_until = ?, fin_vip_until = ?, last_reminded_day = NULL, updated_at = ? WHERE user_id = ?"
  ).bind(newAiIso, newFinIso, nowIso, order.user_id).run();
  await incrementFoundingSoldCount(env);
  const lang = user?.lang || "en";
  const buttons = [];
  const primaryUntilIso = track === "finance" ? newFinIso : newAiIso;
  const workerTrack = getWorkerTrackMode(env);
  if (env.TG_VIP_CHAT_ID && (workerTrack === "finance" ? track === "finance" || track === "bundle" : track === "ai" || track === "bundle")) {
    const invite = await createSingleUseInviteLink(
      env,
      env.TG_VIP_CHAT_ID,
      `VIP_${order.user_id}_${order.order_id}`
    );
    if (invite?.ok && invite.result?.invite_link) {
      buttons.push([{ text: t(lang, "btnJoinVipGroup"), url: invite.result.invite_link }]);
    }
  }
  const navRow = [];
  if (track === "ai" || track === "bundle") {
    navRow.push({ text: t(lang, "btnToday"), callback_data: "today:ai" });
  }
  if (track === "finance" || track === "bundle") {
    navRow.push({ text: t(lang, "btnFinanceToday"), callback_data: "today:finance" });
  }
  if (navRow.length) buttons.push(navRow);
  const sisterBot = String(env.SISTER_BOT_USERNAME || "").replace(/^@/, "");
  if (track === "bundle" && sisterBot) {
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    const sisterLabel = workerTrack === "finance" ? isZh ? "\u{1F916} \u524D\u5F80 AI \u96F7\u8FBE\u673A\u5668\u4EBA" : "\u{1F916} Open AI Radar Bot" : isZh ? "\u{1F4B9} \u524D\u5F80\u8D22\u7ECF\u96F7\u8FBE\u673A\u5668\u4EBA" : "\u{1F4B9} Open Finance Radar Bot";
    buttons.push([{ text: sisterLabel, url: `https://t.me/${sisterBot}?start=${workerTrack === "finance" ? "today" : "finance"}` }]);
  }
  const trackLabel = t(lang, track === "bundle" ? "trackBundleName" : track === "finance" ? "trackFinName" : "trackAiName");
  await sendMessage(
    env,
    order.user_id,
    t(lang, "orderPaidSuccess", {
      txHash,
      trackLabel,
      vipUntil: String(primaryUntilIso || nowIso).slice(0, 16).replace("T", " ")
    }),
    { reply_markup: { inline_keyboard: buttons } }
  );
  return { ok: true, productLine: track, vipUntil: newAiIso, finVipUntil: newFinIso };
}
__name(finalizePaidOrder, "finalizePaidOrder");
async function verifyPendingOrders(env) {
  await ensureDualTrackSchema(env);
  const nowIso = (/* @__PURE__ */ new Date()).toISOString();
  const hasTrackMode = Boolean(env?.TRACK_MODE);
  const botTrack = getWorkerTrackMode(env);
  if (hasTrackMode) {
    await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE status = 'pending' AND expires_at <= ? AND COALESCE(bot_track, 'ai') = ?").bind(nowIso, botTrack).run();
  } else {
    await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE status = 'pending' AND expires_at <= ?").bind(nowIso).run();
  }
  const pendingRes = hasTrackMode ? await env.DB.prepare(
    "SELECT * FROM orders WHERE status = 'pending' AND expires_at > ? AND COALESCE(bot_track, 'ai') = ? ORDER BY created_at ASC LIMIT 50"
  ).bind(nowIso, botTrack).all() : await env.DB.prepare(
    "SELECT * FROM orders WHERE status = 'pending' AND expires_at > ? ORDER BY created_at ASC LIMIT 50"
  ).bind(nowIso).all();
  const pending = pendingRes.results || [];
  if (!pending.length) return { checked: 0, paid: 0 };
  const networksNeeded = new Set(pending.map((o) => o.network));
  const transfersByNetwork = /* @__PURE__ */ new Map();
  for (const net of networksNeeded) {
    const addr = getWalletAddress(env, net);
    if (!addr) continue;
    try {
      if (net === "trc20") {
        transfersByNetwork.set(net, await fetchRecentTrc20Transfers(env, addr));
      } else if (net === "base_usdc" || net === "base_usdt") {
        transfersByNetwork.set(net, await fetchRecentBaseTransfers(env, addr, net));
      }
    } catch (err) {
      console.error(`[Payment Scanner] Error scanning ${net}:`, err?.message || err);
    }
  }
  let paidCount = 0;
  for (const order of pending) {
    const txs = transfersByNetwork.get(order.network) || [];
    const expectedMicro = toMicroUnits(order.pay_amount);
    const createdMs = new Date(order.created_at).getTime() - 12e4;
    for (const tx of txs) {
      if (tx.amountMicro !== expectedMicro) continue;
      if (tx.timestampMs && tx.timestampMs < createdMs) continue;
      if (await isTxAlreadyUsed(env, tx.txHash)) continue;
      const res = await finalizePaidOrder(env, order, tx.txHash, order.pay_amount);
      if (res?.ok) {
        paidCount += 1;
        break;
      }
    }
  }
  return { checked: pending.length, paid: paidCount };
}
__name(verifyPendingOrders, "verifyPendingOrders");
async function verifyManualTxHash(env, userId, rawTxHash) {
  const txHash = String(rawTxHash || "").trim();
  const isEvm = /^0x[0-9a-fA-F]{64}$/.test(txHash);
  const isTron = /^[0-9a-fA-F]{64}$/.test(txHash);
  if (!isEvm && !isTron) {
    return { ok: false, reason: "invalid_format" };
  }
  const normalizedHash = isEvm ? txHash.toLowerCase() : txHash;
  if (await isTxAlreadyUsed(env, normalizedHash)) {
    return { ok: false, reason: "already_used" };
  }
  const since2h = new Date(Date.now() - 2 * 3600 * 1e3).toISOString();
  const order = await env.DB.prepare(
    `SELECT * FROM orders
     WHERE user_id = ? AND status IN ('pending', 'expired') AND created_at >= ?
     ORDER BY created_at DESC LIMIT 1`
  ).bind(userId, since2h).first();
  if (!order) {
    return { ok: false, reason: "no_recent_order" };
  }
  const minAcceptedMicro = BigInt(Math.floor(Number(order.base_amount) * 0.98 * 1e6));
  if (isEvm && (order.network === "base_usdc" || order.network === "base_usdt")) {
    const receipt = await baseRpcCall(env, "eth_getTransactionReceipt", [normalizedHash]);
    if (!receipt || receipt.status !== "0x1") return { ok: false, reason: "tx_not_confirmed" };
    const expectedToTopic = padEvmAddressTopic(order.pay_address);
    const allowedContracts = /* @__PURE__ */ new Set([
      TOKEN_CONTRACTS.base_usdc.contract.toLowerCase(),
      TOKEN_CONTRACTS.base_usdt.contract.toLowerCase()
    ]);
    for (const log of receipt.logs || []) {
      if (allowedContracts.has(String(log.address || "").toLowerCase()) && log.topics?.[0]?.toLowerCase() === ERC20_TRANSFER_TOPIC && log.topics?.[2]?.toLowerCase() === expectedToTopic) {
        const amt = BigInt(log.data || "0x0");
        if (amt >= minAcceptedMicro) {
          await env.DB.prepare("UPDATE orders SET status = 'pending' WHERE order_id = ?").bind(order.order_id).run();
          const finalRes = await finalizePaidOrder(
            env,
            { ...order, status: "pending" },
            normalizedHash,
            (Number(amt) / 1e6).toFixed(4)
          );
          return { ok: Boolean(finalRes?.ok), txHash: normalizedHash };
        }
      }
    }
    return { ok: false, reason: "no_matching_transfer" };
  }
  if (isTron && order.network === "trc20") {
    const txs = await fetchRecentTrc20Transfers(env, order.pay_address);
    const hit = txs.find(
      (tx) => tx.txHash.toLowerCase() === normalizedHash.toLowerCase() && tx.amountMicro >= minAcceptedMicro
    );
    if (hit) {
      await env.DB.prepare("UPDATE orders SET status = 'pending' WHERE order_id = ?").bind(order.order_id).run();
      const finalRes = await finalizePaidOrder(
        env,
        { ...order, status: "pending" },
        hit.txHash,
        (Number(hit.amountMicro) / 1e6).toFixed(4)
      );
      return { ok: Boolean(finalRes?.ok), txHash: hit.txHash };
    }
  }
  return { ok: false, reason: "not_found" };
}
__name(verifyManualTxHash, "verifyManualTxHash");

// src/bot.js
function resolvePendingTranslationMeta(pendingId) {
  const s = String(pendingId || "");
  if (s === "__tr_fin__") return { track: "fin", rawTrack: "fin", waveId: "" };
  if (s === "__tr_ai__" || s === "__tr_flash__") return { track: "ai", rawTrack: "ai", waveId: "" };
  const m = s.match(/^__tr_(ai|fin|flash)_([A-Za-z0-9]+)__$/);
  if (m) {
    return {
      track: m[1] === "fin" ? "fin" : "ai",
      rawTrack: m[1],
      waveId: m[2]
    };
  }
  return null;
}
__name(resolvePendingTranslationMeta, "resolvePendingTranslationMeta");
function parseTranslateStartPayload(payload = "") {
  if (!String(payload).startsWith("tr_")) return null;
  const parts = String(payload).split("_");
  if (parts.length < 2 || parts[0] !== "tr") return null;
  const rawTrack = parts[1];
  if (rawTrack !== "ai" && rawTrack !== "fin" && rawTrack !== "flash") return null;
  const srcLangRaw = parts[2] || "";
  const waveId = parts[3] && /^[A-Za-z0-9]+$/.test(parts[3]) ? parts[3] : "";
  return {
    rawTrack,
    track: rawTrack === "fin" ? "fin" : "ai",
    srcLang: srcLangRaw ? detectLanguage(srcLangRaw) : "",
    waveId
  };
}
__name(parseTranslateStartPayload, "parseTranslateStartPayload");
async function sendChannelWaveTranslatedDm(env, user, waveId, { fallbackTrack = "ai", introText = "", allowPreview = false } = {}) {
  const wave = await getChannelWaveSnapshot(env, waveId);
  const payload = wave ? await buildChannelWaveDmPayload(env, user, wave, { introText, allowPreview }) : null;
  if (!payload) {
    return fallbackTrack === "fin" ? sendFinanceBriefingDm(env, user, { introText, allowPreview }) : sendTodayBriefingDm(env, user, { introText, allowPreview });
  }
  if (payload.needCheckinGate) {
    return sendCheckinPointsGateDm(env, user, payload.track);
  }
  await sendRichPhotoOrMessage(env, user.user_id, payload.text, {
    photoUrl: payload.photoUrl,
    fallbackPhotoUrl: payload.fallbackPhotoUrl,
    reply_markup: payload.replyMarkup
  });
}
__name(sendChannelWaveTranslatedDm, "sendChannelWaveTranslatedDm");
async function sendCheckinPointsGateDm(env, user, track = "ai") {
  const lang = user.lang || "en";
  const quotas = getQuotas(env);
  const checkinCb = track === "fin" ? "checkin:fin" : "checkin:ai";
  const vipCb = track === "fin" ? "vip:track:finance" : "vip:track:bundle";
  const langCb = track === "fin" ? "menu:lang:fin" : "menu:lang:ai";
  await sendMessage(
    env,
    user.user_id,
    t(lang, "needCheckinPointsGate", { dailyPoints: quotas.dailyPoints }),
    {
      reply_markup: {
        inline_keyboard: [
          [{ text: t(lang, "btnCheckin"), callback_data: checkinCb }],
          [
            { text: t(lang, "btnVip"), callback_data: vipCb },
            { text: t(lang, "btnLang"), callback_data: langCb }
          ]
        ]
      }
    }
  );
}
__name(sendCheckinPointsGateDm, "sendCheckinPointsGateDm");
async function dispatchTranslatedBriefingDm(env, user, track = "ai", { introText = "", allowPreview = false, waveId = "" } = {}) {
  if (waveId) {
    return sendChannelWaveTranslatedDm(env, user, waveId, {
      fallbackTrack: track,
      introText,
      allowPreview
    });
  }
  if (track === "fin") {
    return sendFinanceBriefingDm(env, user, { introText, allowPreview });
  }
  return sendTodayBriefingDm(env, user, { introText, allowPreview });
}
__name(dispatchTranslatedBriefingDm, "dispatchTranslatedBriefingDm");
async function sendTodayBriefingDm(env, user, { introText = "", allowPreview = false } = {}) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const quotas = getQuotas(env);
  let effectiveIntro = introText;
  let needCheckinAction = false;
  if (!vip) {
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn && !allowPreview) {
      return sendCheckinPointsGateDm(env, user, "ai");
    }
    const isZh2 = lang === "zh-hans" || lang === "zh-hant";
    if (!qState.checkedIn) {
      needCheckinAction = true;
      const hint = isZh2 ? `\u{1FA99} <i>\u5C1A\u672A\u7B7E\u5230\uFF080/${qState.dailyPoints} \u79EF\u5206\uFF09\xB7 \u7B7E\u5230\u9886\u79EF\u5206\u540E\u5373\u53EF\u70B9\u51FB\u4E0B\u65B9\u6807\u9898\u89E3\u9501</i>` : `\u{1FA99} <i>Not checked in (0/${qState.dailyPoints} credits) \xB7 Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}
${hint}` : hint;
    } else if (!effectiveIntro && qState.checkedIn) {
      effectiveIntro = isZh2 ? `\u{1FA99} <i>\u4ECA\u65E5\u5269\u4F59\u79EF\u5206\uFF1A<b>${qState.pointsLeft}/${qState.dailyPoints}</b>\uFF08\u{1F48E} \u4ED8\u8D39 2 \u5206 \xB7 \u26A1 \u5FEB\u8BAF 1 \u5206 \xB7 \u5168\u5E93/\u63A8\u9001\u7686\u53EF\u7528\u79EF\u5206\u89E3\u9501\uFF09</i>` : `\u{1FA99} <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (\u{1F48E} 2 pts \xB7 \u26A1 1 pt \xB7 Unlocks briefings, pushes &amp; archive)</i>`;
    }
  }
  const { freePremium, freeStandard, maskedTeasers } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: quotas.standard,
    teaserLimit: vip ? 5 : 4
  });
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const todayLabel = (/* @__PURE__ */ new Date()).toISOString().slice(0, 10);
  const lines = [
    t(lang, "digestHeader", { slotLabel: todayLabel }),
    TRACK_DIVIDER_AI,
    t(lang, "aiTrackQuote"),
    ""
  ];
  if (effectiveIntro) {
    lines.push(effectiveIntro, "");
  }
  const aiTitleMap = await localizeArticlesBatch(
    env,
    [...freePremium, ...freeStandard, ...maskedTeasers],
    lang
  );
  const aiTitleOf = /* @__PURE__ */ __name((a) => aiTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "aiTitleOf");
  if (freePremium.length) {
    lines.push(t(lang, "sectionPremiumFree", { n: quotas.premium }), "");
    for (let i = 0; i < freePremium.length; i += 1) {
      const a = freePremium[i];
      const qTag = Number(a.quality_score || 0) >= 68 ? ` \xB7 \u2B50${Math.round(Number(a.quality_score))}` : "";
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `${localizeSource(a.source, lang)}${qTag}`,
          title: aiTitleOf(a),
          url: buildArticleDeepLink(env, a.id),
          lang,
          track: "ai"
        }),
        ""
      );
    }
  }
  if (freeStandard.length) {
    lines.push(t(lang, "sectionStandardFree", { n: quotas.standard }), "");
    for (let i = 0; i < freeStandard.length; i += 1) {
      const a = freeStandard[i];
      const num = freePremium.length + i + 1;
      const qTag = Number(a.quality_score || 0) >= 68 ? ` \xB7 \u2B50${Math.round(Number(a.quality_score))}` : "";
      lines.push(
        formatEditorialListItem({
          index: num,
          sourceName: `${localizeSource(a.source, lang)}${qTag}`,
          title: aiTitleOf(a),
          url: buildArticleDeepLink(env, a.id),
          lang,
          track: "ai"
        }),
        ""
      );
    }
  }
  const vipHeaderLines = maskedTeasers.length ? [
    vip ? isZh ? "\u{1F525} <b>VIP \u6DF1\u5EA6\u589E\u8865</b>  <i>\u66F4\u591A\u9AD8\u5206\u62A5\u9053</i>" : "\u{1F525} <b>VIP Extended Feed</b>  <i>More Top Reports</i>" : t(lang, "sectionMaskedVip"),
    ""
  ] : [];
  const vipCap = isCjkLang(lang) ? 38 : 66;
  const vipItemLines = maskedTeasers.map((a) => {
    const tTitle = aiTitleOf(a);
    const src = localizeSource(a.source, lang);
    const url = buildVipArticleDeepLink(env, a.id);
    if (vip) {
      const cleanT = tTitle.length > vipCap ? `${tTitle.slice(0, vipCap - 1).trim()}\u2026` : tTitle;
      return `\u25B8 <b>${escapeHtml(src)}</b> \xB7 <a href="${url}">${escapeHtml(cleanT)}</a>`;
    }
    return formatVipHeadlineItem({ sourceName: src, title: tTitle, url, lang, maxLen: vipCap });
  });
  const suffixLines = vip ? [
    TRACK_DIVIDER_AI,
    isZh ? "\u{1F4DA} <i>\u70B9\u4E0B\u65B9\u300CAI \u8D44\u8BAF\u5E93\u300D\u7FFB\u9605\u5168\u5E93\u62A5\u9053\u53CA\u540C\u4E3B\u9898\u591A\u4FE1\u6E90\u5BF9\u6BD4</i>" : "\u{1F4DA} <i>Tap AI Library below to browse the full archive &amp; same-topic reports</i>"
  ] : [TRACK_DIVIDER_AI, await buildVipUnlockBannerHtml(env, lang)];
  const compactSuffixLines = vip ? suffixLines : [TRACK_DIVIDER_AI, await buildVipUnlockBannerHtml(env, lang, { compact: true })];
  const captionText = fitDigestLinesForPhoto(
    lines,
    vipHeaderLines,
    vipItemLines,
    suffixLines,
    compactSuffixLines
  );
  const rows = [
    ...needCheckinAction ? [[{ text: t(lang, "btnCheckin"), callback_data: "checkin:ai" }]] : [],
    [
      { text: `\u2713 ${t(lang, "trackSelectAiTab")}`, callback_data: "today:ai" },
      { text: t(lang, "trackSelectFinTab"), callback_data: "today:finance" }
    ],
    [
      { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
      { text: t(lang, "btnExtrasShort"), callback_data: "extras:celebrity" }
    ],
    [
      { text: t(lang, "btnSearchAiLib"), callback_data: "libsearch:ai" },
      { text: t(lang, "btnLangShort"), callback_data: "menu:lang:ai" },
      { text: t(lang, "btnVipShort"), callback_data: "menu:vip" }
    ]
  ];
  const { aiBanner } = getTrackBannerUrls(env);
  await sendRichPhotoOrMessage(env, user.user_id, captionText, {
    photoUrl: aiBanner,
    reply_markup: { inline_keyboard: rows }
  });
}
__name(sendTodayBriefingDm, "sendTodayBriefingDm");
async function sendFinanceBriefingDm(env, user, { introText = "", allowPreview = false } = {}) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const finVip = isUserFinVip(user);
  const quotas = getQuotas(env);
  let effectiveIntro = introText;
  let needCheckinAction = false;
  if (!finVip) {
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn && !allowPreview) {
      return sendCheckinPointsGateDm(env, user, "fin");
    }
    if (!qState.checkedIn) {
      needCheckinAction = true;
      const hint = isZh ? `\u{1FA99} <i>\u5C1A\u672A\u7B7E\u5230\uFF080/${qState.dailyPoints} \u79EF\u5206\uFF09\xB7 \u7B7E\u5230\u9886\u79EF\u5206\u540E\u5373\u53EF\u70B9\u51FB\u4E0B\u65B9\u6807\u9898\u89E3\u9501</i>` : `\u{1FA99} <i>Not checked in (0/${qState.dailyPoints} credits) \xB7 Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}
${hint}` : hint;
    } else if (!effectiveIntro && qState.checkedIn) {
      effectiveIntro = isZh ? `\u{1FA99} <i>\u4ECA\u65E5\u5269\u4F59\u79EF\u5206\uFF1A<b>${qState.pointsLeft}/${qState.dailyPoints}</b>\uFF08\u{1F3E6} \u8D22\u7ECF 2 \u5206/\u7BC7 \xB7 \u5B9A\u65F6\u5FEB\u62A5/\u5E93\u5185\u7686\u53EF\u79EF\u5206\u89E3\u9501\uFF09</i>` : `\u{1FA99} <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (\u{1F3E6} 2 pts \xB7 Unlocks briefings, pushes &amp; archive)</i>`;
    }
  }
  const { freeFinance, maskedFinance } = await getTodayOrderedFinanceBriefing(env, {
    freeLimit: quotas.finance,
    teaserLimit: finVip ? 5 : 4
  });
  const todayLabel = (/* @__PURE__ */ new Date()).toISOString().slice(0, 10);
  const lines = [
    t(lang, "finTodayHeader", { slotLabel: todayLabel }),
    TRACK_DIVIDER_FINANCE,
    t(lang, "finTrackQuote"),
    ""
  ];
  if (effectiveIntro) {
    lines.push(effectiveIntro, "");
  }
  const finDmTitleMap = await localizeArticlesBatch(env, [...freeFinance, ...maskedFinance], lang);
  const finDmTitleOf = /* @__PURE__ */ __name((a) => finDmTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "finDmTitleOf");
  if (freeFinance.length) {
    lines.push(t(lang, "sectionFinanceFree", { n: quotas.finance }), "");
    for (let i = 0; i < freeFinance.length; i += 1) {
      const a = freeFinance[i];
      const qTag = Number(a.quality_score || 0) >= 68 ? ` \xB7 \u2B50${Math.round(Number(a.quality_score))}` : "";
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `\u{1F3E6} ${localizeSource(a.source, lang)}${qTag}`,
          title: finDmTitleOf(a),
          url: buildFinanceArticleDeepLink(env, a.id),
          lang,
          track: "finance"
        }),
        ""
      );
    }
  } else {
    lines.push(t(lang, "articleNotFound"), "");
  }
  const finVipHeaderLines = maskedFinance.length ? [
    finVip ? isZh ? "\u{1F4B9} <b>\u8D22\u7ECF VIP \u589E\u8865</b>  <i>\u66F4\u591A\u9AD8\u5206\u5185\u53C2</i>" : "\u{1F4B9} <b>Finance VIP Extended</b>  <i>More Top Reports</i>" : t(lang, "sectionMaskedVip"),
    ""
  ] : [];
  const finCap = isCjkLang(lang) ? 38 : 66;
  const finVipItemLines = maskedFinance.map((a) => {
    const tTitle = finDmTitleOf(a);
    const src = localizeSource(a.source, lang);
    const url = buildFinanceVipDeepLink(env, a.id);
    if (finVip) {
      const cleanT = tTitle.length > finCap ? `${tTitle.slice(0, finCap - 1).trim()}\u2026` : tTitle;
      return `\u25B8 <b>${escapeHtml(src)}</b> \xB7 <a href="${url}">${escapeHtml(cleanT)}</a>`;
    }
    return formatVipHeadlineItem({ sourceName: src, title: tTitle, url, lang, maxLen: finCap });
  });
  const finSuffixLines = finVip ? [
    TRACK_DIVIDER_FINANCE,
    isZh ? "\u{1F3DB}\uFE0F <i>\u70B9\u4E0B\u65B9\u300C\u8D22\u7ECF\u8D44\u8BAF\u5E93\u300D\u7FFB\u9605\u5168\u90E8\u7ECF\u6D4E\u62A5\u9053\u4E0E\u540C\u9898\u591A\u4FE1\u6E90\u5BF9\u6BD4</i>" : "\u{1F3DB}\uFE0F <i>Tap Finance Library below to browse all macro reports &amp; multi-source coverage</i>"
  ] : [TRACK_DIVIDER_FINANCE, await buildFinVipUnlockBannerHtml(env, lang)];
  const finCompactSuffixLines = finVip ? finSuffixLines : [TRACK_DIVIDER_FINANCE, await buildFinVipUnlockBannerHtml(env, lang, { compact: true })];
  const finCaptionText = fitDigestLinesForPhoto(
    lines,
    finVipHeaderLines,
    finVipItemLines,
    finSuffixLines,
    finCompactSuffixLines
  );
  const rows = [
    ...needCheckinAction ? [[{ text: t(lang, "btnFinanceCheckin"), callback_data: "checkin:fin" }]] : [],
    [
      { text: t(lang, "trackSelectAiTab"), callback_data: "today:ai" },
      { text: `\u2713 ${t(lang, "trackSelectFinTab")}`, callback_data: "today:finance" }
    ],
    [
      { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
      { text: t(lang, "btnSearchFinLib"), callback_data: "libsearch:fin" }
    ],
    finVip ? [
      { text: t(lang, "btnLang"), callback_data: "menu:lang:fin" },
      { text: t(lang, "btnVipShort"), callback_data: "vip:track:finance" }
    ] : [
      { text: t(lang, "btnFinVipShort"), callback_data: "vip:track:finance" },
      { text: t(lang, "btnBundleShort"), callback_data: "vip:track:bundle" },
      { text: t(lang, "btnLangShort"), callback_data: "menu:lang:fin" }
    ]
  ];
  const { financeBanner } = getTrackBannerUrls(env);
  await sendRichPhotoOrMessage(env, user.user_id, finCaptionText, {
    photoUrl: financeBanner,
    reply_markup: { inline_keyboard: rows }
  });
}
__name(sendFinanceBriefingDm, "sendFinanceBriefingDm");
async function sendPremiumListDm(env, user) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const quotas = getQuotas(env);
  if (!vip) {
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn) {
      return sendCheckinPointsGateDm(env, user, "ai");
    }
  }
  const { freePremium } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: 0,
    teaserLimit: 0
  });
  const freePremIds = new Set(freePremium.map((a) => String(a.id)));
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = 'news' AND is_premium = 1
     ORDER BY published_at DESC LIMIT 25`
  ).all();
  const rankedExtras = rankAndDisperseNews(res.results || []).ordered.filter(
    (a) => !freePremIds.has(String(a.id))
  );
  const rows = [...freePremium, ...rankedExtras].slice(0, 12);
  const lines = [
    `\u{1F48E} <b>${t(lang, "tierPremium")}</b>  \xB7  <code>Bloomberg \xB7 WSJ \xB7 FT \xB7 Wired</code>`,
    "<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>",
    ""
  ];
  const premTitleMap = await localizeArticlesBatch(env, rows, lang);
  for (let i = 0; i < rows.length; i += 1) {
    const a = rows[i];
    const premTitle = premTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";
    const src = localizeSource(a.source, lang);
    const isCurrentFreePrem = freePremIds.has(String(a.id));
    const url = isCurrentFreePrem ? buildArticleDeepLink(env, a.id) : buildVipArticleDeepLink(env, a.id);
    const unlockedPreview = vip || isCurrentFreePrem;
    if (unlockedPreview) {
      lines.push(formatEditorialListItem({ index: i + 1, sourceName: src, title: premTitle, url, lang }), "");
    } else {
      lines.push(
        formatVipHeadlineItem({
          sourceName: src,
          title: premTitle,
          url,
          lang,
          maxLen: isCjkLang(lang) ? 44 : 74
        })
      );
    }
  }
  if (!vip) {
    lines.push("", "<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", await buildVipUnlockBannerHtml(env, lang));
  }
  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: {
      inline_keyboard: [
        [
          { text: t(lang, "btnBackToday"), callback_data: "today" },
          { text: t(lang, "btnVip"), callback_data: "menu:vip" }
        ]
      ]
    }
  });
}
__name(sendPremiumListDm, "sendPremiumListDm");
function buildExtrasTabKeyboard(lang, activeTab = "tools") {
  const mark = /* @__PURE__ */ __name((tab, key) => `${activeTab === tab ? "\u2022 " : ""}${t(lang, key)}`, "mark");
  return {
    inline_keyboard: [
      [
        { text: mark("tools", "btnToolsTab"), callback_data: "extras:tools" },
        { text: mark("freebies", "btnFreebiesTab"), callback_data: "extras:freebies" }
      ],
      [
        { text: mark("consumer_ai", "btnConsumerTab"), callback_data: "extras:consumer_ai" },
        { text: mark("celebrity", "btnCelebsTab"), callback_data: "extras:celebrity" }
      ],
      [
        { text: t(lang, "btnVip"), callback_data: "menu:vip" },
        { text: t(lang, "btnBackToday"), callback_data: "today" }
      ]
    ]
  };
}
__name(buildExtrasTabKeyboard, "buildExtrasTabKeyboard");
async function sendToolsRankDm(env, user) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = 'tools'
     ORDER BY published_at DESC LIMIT 12`
  ).all();
  const rows = (res.results || []).map((a, idx) => ({ a, meta: parseArticleToolMeta(a, idx + 1) })).sort((x, y) => x.meta.rank - y.meta.rank).slice(0, 10);
  const lines = [t(lang, "toolsRankHeader"), "<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", ""];
  const medals = { 1: "\u{1F947}", 2: "\u{1F948}", 3: "\u{1F949}" };
  let freeSampleRow = null;
  let freeSampleMeta = null;
  for (let i = 0; i < rows.length; i += 1) {
    const { a, meta } = rows[i];
    const rankNum = meta.rank;
    const rankStr = String(rankNum).padStart(2, "0");
    const prefix = medals[rankNum] ? `${medals[rankNum]} <b>TOP ${rankStr}</b>` : `<b>${rankStr}</b>`;
    const sector = cjk ? meta.sector_zh : meta.sector_en;
    const metric = cjk ? meta.metric_zh : meta.metric_en;
    const url = buildArticleDeepLink(env, a.id);
    if (vip) {
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(
        `${prefix}  ${escapeHtml(meta.platform)} \xB7 ${escapeHtml(sector)} \xB7 <code>${escapeHtml(metric)}</code>
<a href="${url}">${escapeHtml(loc.title)}</a>`,
        ""
      );
    } else if (rankNum === 10) {
      freeSampleRow = a;
      freeSampleMeta = { ...meta, rank: rankNum, sector, metric, url };
    } else {
      lines.push(
        `${prefix}  ${escapeHtml(meta.platform)} \xB7 ${escapeHtml(sector)} \xB7 <code>${escapeHtml(metric)}</code>
\u203A <a href="${url}">${escapeHtml(t(lang, "toolsUnlockLink"))}</a> <code>\u2591\u2591\u2591\u2591\u2591\u2591</code>`,
        ""
      );
    }
  }
  if (!vip && freeSampleRow && freeSampleMeta) {
    const loc = await getLocalizedArticle(env, freeSampleRow, lang, { titleOnly: true });
    lines.push("<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>");
    lines.push(t(lang, "toolsFreeSampleTitle"), "");
    lines.push(
      `<b>${String(freeSampleMeta.rank).padStart(2, "0")}</b>  ${escapeHtml(freeSampleMeta.platform)} \xB7 ${escapeHtml(freeSampleMeta.sector)} \xB7 <code>${escapeHtml(freeSampleMeta.metric)}</code>
<a href="${freeSampleMeta.url}">${escapeHtml(loc.title)}</a>`,
      ""
    );
  }
  if (!vip) {
    lines.push("<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", await buildVipUnlockBannerHtml(env, lang));
  }
  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: buildExtrasTabKeyboard(lang, "tools")
  });
}
__name(sendToolsRankDm, "sendToolsRankDm");
async function sendPracticalCategoryDm(env, user, category = "freebies") {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = ?
     ORDER BY published_at DESC LIMIT 12`
  ).bind(category).all();
  const rows = (res.results || []).map((a, idx) => ({ a, meta: parseArticleToolMeta(a, idx + 1) })).sort((x, y) => x.meta.rank - y.meta.rank);
  const headerKey = category === "freebies" ? "freebiesHeader" : category === "consumer_ai" ? "consumerHeader" : "playbooksHeader";
  const sampleTitleKey = category === "freebies" ? "freebiesSampleTitle" : category === "consumer_ai" ? "consumerSampleTitle" : "playbooksSampleTitle";
  const unlockKey = category === "freebies" ? "freebiesUnlockLink" : category === "consumer_ai" ? "consumerUnlockLink" : "playbooksUnlockLink";
  const lines = [t(lang, headerKey), "<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", ""];
  let freeSample = null;
  for (let i = 0; i < rows.length; i += 1) {
    const { a, meta } = rows[i];
    const rankStr = String(meta.rank).padStart(2, "0");
    const url = buildArticleDeepLink(env, a.id);
    const isLastSample = !vip && (isFreeSampleItem(a) || i === rows.length - 1);
    let subline = "";
    if (category === "freebies") {
      const rep = cjk ? meta.replaces_zh || meta.replaces_en : meta.replaces_en;
      const sav = cjk ? meta.savings_zh || meta.savings_en : meta.savings_en;
      subline = `${cjk ? "\u66FF\u4EE3" : "Replaces"} <b>${escapeHtml(rep || "Paid SaaS")}</b> \xB7 <code>${escapeHtml(sav || "Free")}</code>`;
    } else if (category === "consumer_ai") {
      const sec = cjk ? meta.sector_zh : meta.sector_en;
      const badge = cjk ? meta.badge_zh || meta.badge_en : meta.badge_en;
      subline = `${escapeHtml(sec)} \xB7 <code>${escapeHtml(badge || "Web App")}</code>`;
    } else {
      const sec = cjk ? meta.sector_zh : meta.sector_en;
      const model = cjk ? meta.model_zh || meta.model_en : meta.model_en;
      subline = `${escapeHtml(sec)} \xB7 <code>${escapeHtml(model || "Universal LLM")}</code>`;
    }
    if (vip) {
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(`<b>${rankStr}</b>  ${subline}
<a href="${url}">${escapeHtml(loc.title)}</a>`, "");
    } else if (isLastSample) {
      freeSample = { a, rankStr, subline, url };
    } else {
      lines.push(
        `<b>${rankStr}</b>  ${subline}
\u203A <a href="${url}">${escapeHtml(t(lang, unlockKey))}</a> <code>\u2591\u2591\u2591\u2591\u2591\u2591</code>`,
        ""
      );
    }
  }
  if (!vip && freeSample) {
    const loc = await getLocalizedArticle(env, freeSample.a, lang, { titleOnly: true });
    lines.push("<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>");
    lines.push(t(lang, sampleTitleKey), "");
    lines.push(
      `<b>${freeSample.rankStr}</b>  ${freeSample.subline}
<a href="${freeSample.url}">${escapeHtml(loc.title)}</a>`,
      ""
    );
  }
  if (!vip) {
    lines.push("<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", await buildVipUnlockBannerHtml(env, lang));
  }
  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: buildExtrasTabKeyboard(lang, category)
  });
}
__name(sendPracticalCategoryDm, "sendPracticalCategoryDm");
async function deliverTweetMediaAndCard(env, user, article, xMeta, card, replyMarkup, { showMediaAlbum = true, sampleBanner = "" } = {}) {
  const videoUrl = normalizeArticleImageUrl(env, xMeta.video_url || article?.video_url);
  const coverUrl = normalizeArticleImageUrl(env, article?.cover_image);
  const fitsCaption = card.fullText.length <= 1e3;
  let mediaSent = false;
  if (videoUrl) {
    const vRes = await sendVideo(
      env,
      user.user_id,
      videoUrl,
      fitsCaption ? card.fullText : card.headerHtml,
      {
        reply_markup: fitsCaption ? replyMarkup : void 0
      }
    );
    mediaSent = Boolean(vRes?.ok);
  }
  if (!mediaSent && coverUrl) {
    const pRes = await sendPhoto(
      env,
      user.user_id,
      coverUrl,
      fitsCaption ? card.fullText : card.headerHtml,
      {
        reply_markup: fitsCaption ? replyMarkup : void 0
      }
    );
    mediaSent = Boolean(pRes?.ok);
  }
  if (!mediaSent) {
    await sendMessage(env, user.user_id, card.fullText, {
      reply_markup: replyMarkup
    });
  } else if (!fitsCaption) {
    const restText = `${card.headerHtml}
<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>

${card.bodyHtml}${card.metricsLine}${sampleBanner ? `
${sampleBanner}` : ""}${card.footerLine}`;
    await sendMessage(env, user.user_id, restText.slice(0, 3950), {
      reply_markup: replyMarkup
    });
  }
  if (showMediaAlbum) {
    const inlineImgs = parseJsonArray(article?.inline_images).map((u) => normalizeArticleImageUrl(env, u)).filter((u) => u && u !== coverUrl).slice(0, 4);
    if (inlineImgs.length) {
      await sendMediaGroup(env, user.user_id, inlineImgs);
    }
  }
}
__name(deliverTweetMediaAndCard, "deliverTweetMediaAndCard");
async function sendXFeedCardDm(env, user, index = 0, { showOriginalEn = false } = {}) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = 'celebrity'
     ORDER BY published_at DESC LIMIT 50`
  ).all();
  const rawRows = res.results || [];
  const rankedRows = rankCelebrityFeedArticles(rawRows);
  const rows = rankedRows.length ? rankedRows : rawRows;
  if (!rows.length) {
    await sendMessage(env, user.user_id, t(lang, "articleNotFound"), {
      reply_markup: buildExtrasTabKeyboard(lang, "celebrity")
    });
    return;
  }
  const total = rows.length;
  const safeIdx = Math.min(Math.max(0, Number(index) || 0), total - 1);
  if (!vip && safeIdx > 0) {
    const vipBanner = await buildVipUnlockBannerHtml(env, lang);
    await sendMessage(env, user.user_id, t(lang, "vipOnlyFeature", { vipBanner }), {
      reply_markup: {
        inline_keyboard: [
          [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
          [{ text: cjk ? "\u2B05\uFE0F \u8FD4\u56DE\u7B2C 1 \u6761\u514D\u8D39\u6837\u677F" : "\u2B05\uFE0F Back to Free Sample #1", callback_data: "xfeed:0" }]
        ]
      }
    });
    return;
  }
  const article = rows[safeIdx];
  const xMeta = parseXArticleMeta(article);
  const targetLang = showOriginalEn ? "en" : lang;
  const loc = await getLocalizedArticle(env, article, targetLang, { titleOnly: false });
  const bodyRaw = (loc.body || loc.summary || loc.title || "").trim();
  const sampleBanner = !vip && safeIdx === 0 ? cjk ? `<i>\u{1F381} \u4ECA\u65E5\u9AD8\u4EF7\u503C\u7CBE\u9009 1 / ${total}\uFF08\u52A8\u6001\u4F18\u5148\u542B\u56FE\u89C6\u9891\uFF09\xB7 \u5F00\u901A VIP \u7545\u5237\u5168\u5E93</i>` : `<i>\u{1F381} Daily Value Pick 1 / ${total} \xB7 Upgrade to VIP for full visual X feed</i>` : "";
  const coverUrl = normalizeArticleImageUrl(env, article.cover_image);
  const inlineImgs = parseJsonArray(article.inline_images).map((u) => normalizeArticleImageUrl(env, u)).filter((u) => u && u !== coverUrl);
  const mediaCount = (coverUrl ? 1 : 0) + inlineImgs.length;
  const card = formatTweetCardHtml({
    xMeta,
    body: bodyRaw,
    pubDate: article.published_at,
    lang,
    showOriginalEn,
    sampleBanner,
    hasCover: Boolean(coverUrl),
    mediaCount
  });
  const kbRows = [];
  if (vip) {
    const navRow = [];
    if (safeIdx > 0) {
      navRow.push({ text: cjk ? "\u2B05\uFE0F \u4E0A\u4E00\u6761" : "\u2B05\uFE0F Prev", callback_data: `xfeed:${safeIdx - 1}` });
    }
    navRow.push({ text: `X \xB7 ${safeIdx + 1} / ${total}`, callback_data: "noop" });
    if (safeIdx < total - 1) {
      navRow.push({ text: cjk ? "\u4E0B\u4E00\u6761 \u27A1\uFE0F" : "Next \u27A1\uFE0F", callback_data: `xfeed:${safeIdx + 1}` });
    }
    kbRows.push(navRow);
  } else {
    kbRows.push([
      {
        text: cjk ? `\u{1F512} \u4E0B\u4E00\u6761\uFF08VIP \u89E3\u9501\u5176\u4F59 ${total - 1} \u6761\u5927 V \u539F\u58F0\uFF09` : `\u{1F512} Next (Unlock ${total - 1} more with VIP)`,
        callback_data: "xfeed:1"
      }
    ]);
  }
  const utilRow = [];
  const origSourceUrl = String(article.source_url || "").trim();
  if (origSourceUrl && /^https?:\/\//i.test(origSourceUrl) && !/ainewsradar\.xyz|ai-radar-news\.web\.app|pages\.dev/i.test(origSourceUrl)) {
    const linkLabel = xMeta.has_video || xMeta.video_url ? cjk ? "\u{1F3AC} \u89C2\u770B X \u539F\u89C6\u9891" : "\u{1F3AC} Watch on X" : cjk ? "\u{1F517} X \u539F\u63A8" : "\u{1F517} View on X";
    utilRow.push({ text: linkLabel, url: origSourceUrl });
  }
  if (lang !== "en") {
    utilRow.push({
      text: showOriginalEn ? cjk ? "\u{1F310} \u5207\u56DE\u4E2D\u6587" : "\u{1F310} Translated" : cjk ? "\u{1F524} \u770B\u82F1\u6587\u539F\u6587" : "\u{1F524} Original EN",
      callback_data: showOriginalEn ? `xfeed:${safeIdx}` : `xfeed:${safeIdx}:orig`
    });
  }
  if (utilRow.length) kbRows.push(utilRow);
  kbRows.push([
    { text: t(lang, "btnToolsTab"), callback_data: "extras:tools" },
    { text: t(lang, "btnConsumerTab"), callback_data: "extras:consumer_ai" },
    { text: t(lang, "btnFreebiesTab"), callback_data: "extras:freebies" }
  ]);
  kbRows.push([
    { text: t(lang, "btnVip"), callback_data: "menu:vip" },
    { text: t(lang, "btnBackToday"), callback_data: "today" }
  ]);
  const replyMarkup = { inline_keyboard: kbRows };
  await deliverTweetMediaAndCard(env, user, article, xMeta, card, replyMarkup, { showMediaAlbum: true, sampleBanner });
}
__name(sendXFeedCardDm, "sendXFeedCardDm");
async function sendSingleXArticleDm(env, user, article, { showOriginalEn = false, editMsg = null } = {}) {
  const lang = user.lang || "en";
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const xMeta = parseXArticleMeta(article);
  const targetLang = showOriginalEn ? "en" : lang;
  const loc = await getLocalizedArticle(env, article, targetLang, { titleOnly: false });
  const bodyRaw = (loc.body || loc.summary || loc.title || "").trim();
  const coverUrl = normalizeArticleImageUrl(env, article.cover_image);
  const inlineImgs = parseJsonArray(article.inline_images).map((u) => normalizeArticleImageUrl(env, u)).filter((u) => u && u !== coverUrl);
  const card = formatTweetCardHtml({
    xMeta,
    body: bodyRaw,
    pubDate: article.published_at,
    lang,
    showOriginalEn,
    hasCover: Boolean(coverUrl),
    mediaCount: (coverUrl ? 1 : 0) + inlineImgs.length
  });
  const kbRows = [];
  const utilRow = [];
  const origSourceUrl = String(article.source_url || "").trim();
  if (origSourceUrl && /^https?:\/\//i.test(origSourceUrl) && !/ainewsradar\.xyz|ai-radar-news\.web\.app|pages\.dev/i.test(origSourceUrl)) {
    const linkLabel = xMeta.has_video || xMeta.video_url ? cjk ? "\u{1F3AC} \u89C2\u770B X \u539F\u89C6\u9891" : "\u{1F3AC} Watch on X" : cjk ? "\u{1F517} \u67E5\u770B X \u539F\u63A8" : "\u{1F517} View on X";
    utilRow.push({ text: linkLabel, url: origSourceUrl });
  }
  if (lang !== "en") {
    utilRow.push({
      text: showOriginalEn ? cjk ? "\u{1F310} \u5207\u56DE\u4E2D\u6587" : "\u{1F310} Translated" : cjk ? "\u{1F524} \u770B\u82F1\u6587\u539F\u6587" : "\u{1F524} Original EN",
      callback_data: showOriginalEn ? `xart:${article.id}` : `xart:${article.id}:orig`
    });
  }
  if (utilRow.length) kbRows.push(utilRow);
  kbRows.push([
    { text: cjk ? "\u{1F5E3}\uFE0F \u66F4\u591A\u7845\u8C37\u5927V" : "\u{1F5E3}\uFE0F More AI Leaders", callback_data: "extras:celebrity" },
    { text: t(lang, "btnBackToday"), callback_data: "today" }
  ]);
  const replyMarkup = { inline_keyboard: kbRows };
  if (editMsg && editMsg.text && !editMsg.photo && !editMsg.video) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, card.fullText, {
      reply_markup: replyMarkup
    });
    return;
  }
  await deliverTweetMediaAndCard(env, user, article, xMeta, card, replyMarkup, { showMediaAlbum: !editMsg });
}
__name(sendSingleXArticleDm, "sendSingleXArticleDm");
async function sendCategoryExtrasDm(env, user, category = "celebrity") {
  if (category === "celebrity") {
    return sendXFeedCardDm(env, user, 0);
  }
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = ?
     ORDER BY published_at DESC LIMIT 8`
  ).bind(category).all();
  const rows = res.results || [];
  const header = category === "prompts" ? t(lang, "promptsHeader") : t(lang, "celebsHeader");
  const lines = [header, "<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", ""];
  for (let i = 0; i < rows.length; i += 1) {
    const a = rows[i];
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const src = localizeSource(a.source, lang);
    const url = buildArticleDeepLink(env, a.id);
    if (vip) {
      lines.push(formatEditorialListItem({ index: i + 1, sourceName: src, title: loc.title, url, lang }), "");
    } else {
      lines.push(
        formatMaskedTeaserItem({
          sourceName: src,
          visibleSnippet: extractTeaserPrefix(loc.title, lang),
          url,
          lang
        })
      );
    }
  }
  if (!vip) {
    lines.push("", "<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>", await buildVipUnlockBannerHtml(env, lang));
  }
  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: buildExtrasTabKeyboard(lang, category)
  });
}
__name(sendCategoryExtrasDm, "sendCategoryExtrasDm");
async function sendVipExtrasDm(env, user) {
  return sendToolsRankDm(env, user);
}
__name(sendVipExtrasDm, "sendVipExtrasDm");
function buildArticleActionKeyboard(article, lang, page, totalPages, { extraVideoLinks = [] } = {}) {
  const actionRows = [];
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  if (totalPages > 1) {
    const pageRow = [];
    if (page > 1) {
      pageRow.push({ text: t(lang, "btnPrev"), callback_data: `artpage:${article.id}:${page - 1}` });
    }
    pageRow.push({ text: `\u{1F4C4} ${page} / ${totalPages}`, callback_data: "noop" });
    if (page < totalPages) {
      pageRow.push({ text: t(lang, "btnNext"), callback_data: `artpage:${article.id}:${page + 1}` });
    }
    actionRows.push(pageRow);
  }
  const vids = Array.isArray(extraVideoLinks) ? extraVideoLinks.slice(0, 3) : [];
  if (vids.length) {
    for (let i = 0; i < vids.length; i += 1) {
      const v = vids[i];
      const lbl = vids.length > 1 ? isZh ? `\u{1F3AC} \u64AD\u653E\u76F8\u5173\u89C6\u9891 ${i + 1}` : `\u{1F3AC} Watch Video ${i + 1}` : isZh ? "\u{1F3AC} \u64AD\u653E\u76F8\u5173\u89C6\u9891" : "\u{1F3AC} Watch Related Video";
      actionRows.push([{ text: lbl, url: v.url }]);
    }
  }
  actionRows.push([{ text: t(lang, "btnLang"), callback_data: `langart:${article.id}` }]);
  const isFinArt = article.category === "finance";
  const backCallback = isFinArt ? "today:finance" : "today:ai";
  const libCallback = isFinArt ? "lib:fin:1:latest" : "lib:ai:1:latest";
  const libLabel = isFinArt ? t(lang, "btnFinLibrary") : t(lang, "btnAiLibrary");
  const backLabel = isFinArt ? isZh ? "\u{1F4B9} \u8FD4\u56DE\u8D22\u7ECF\u7CBE\u9009" : "\u{1F4B9} Finance Desk" : isZh ? "\u{1F916} \u8FD4\u56DE AI \u7CBE\u9009" : "\u{1F916} AI Briefing";
  actionRows.push([
    { text: libLabel, callback_data: libCallback },
    { text: backLabel, callback_data: backCallback }
  ]);
  return { inline_keyboard: actionRows };
}
__name(buildArticleActionKeyboard, "buildArticleActionKeyboard");
function getStrictVipButtons(lang, article = null) {
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const cat = String(article?.category || "");
  if (cat === "celebrity") {
    return [
      [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
      [{ text: isZh ? "\u{1F5E3}\uFE0F \u770B\u552F\u4E00\u514D\u8D39\u5927V\u6837\u677F" : "\u{1F5E3}\uFE0F View 1 Free Leader Sample", callback_data: "xfeed:0" }]
    ];
  }
  if (cat === "tools" || cat === "freebies" || cat === "consumer_ai" || cat === "playbooks" || cat === "prompts") {
    return [
      [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
      [{ text: isZh ? "\u{1F6E0}\uFE0F \u770B\u552F\u4E00\u514D\u8D39\u5DE5\u5177\u6837\u677F" : "\u{1F6E0}\uFE0F View 1 Free Tool Sample", callback_data: "extras:tools" }]
    ];
  }
  return [
    [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
    [{ text: t(lang, "btnBackToday"), callback_data: "today" }]
  ];
}
__name(getStrictVipButtons, "getStrictVipButtons");
async function sendStrictVipFeatureNotice(env, user, article = null) {
  const lang = user.lang || "en";
  const vipBanner = await buildVipUnlockBannerHtml(env, lang);
  await sendMessage(env, user.user_id, t(lang, "vipOnlyFeature", { vipBanner }), {
    reply_markup: { inline_keyboard: getStrictVipButtons(lang, article) }
  });
}
__name(sendStrictVipFeatureNotice, "sendStrictVipFeatureNotice");
async function sendInsufficientCreditsNotice(env, user, article, cost, qState) {
  const lang = user.lang || "en";
  const isFin = article.category === "finance";
  const vipBanner = isFin ? await buildFinVipUnlockBannerHtml(env, lang) : await buildVipUnlockBannerHtml(env, lang);
  const inlineKeyboard = isFin ? [
    [
      { text: t(lang, "btnFinanceVipDetail"), callback_data: "vip:track:finance" },
      { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" }
    ],
    [{ text: t(lang, "btnFinanceToday"), callback_data: "today:finance" }]
  ] : [
    [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
    [{ text: t(lang, "btnBackToday"), callback_data: "today:ai" }]
  ];
  await sendMessage(
    env,
    user.user_id,
    t(lang, "quotaReached", {
      cost,
      used: qState.readIds.size,
      max: qState.dailyPoints,
      pointsLeft: qState.pointsLeft,
      dailyPoints: qState.dailyPoints,
      tierName: t(lang, isFin ? "tierFinance" : article.is_premium ? "tierPremium" : "tierStandard"),
      vipBanner
    }),
    { reply_markup: { inline_keyboard: inlineKeyboard } }
  );
}
__name(sendInsufficientCreditsNotice, "sendInsufficientCreditsNotice");
async function sendCreditUnlockConfirmDm(env, user, article, cost, qState) {
  const lang = user.lang || "en";
  const isFin = article.category === "finance";
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: true });
  const badge = isFin ? "\u{1F3E6}" : Number(article.is_premium || 0) === 1 ? "\u{1F48E}" : "\u26A1";
  const srcName = localizeSource(article.source, lang);
  const qScore = Number(article.quality_score || 0);
  const scoreTag = qScore > 0 ? ` \xB7 \u2B50${Math.round(qScore)}` : "";
  const afterPoints = Math.max(0, qState.pointsLeft - cost);
  const msgText = t(lang, "creditConfirmCard", {
    badge,
    sourceName: escapeHtml(srcName),
    scoreTag,
    title: escapeHtml(loc.title || article.title_en || article.title_zh || ""),
    cost,
    pointsLeft: qState.pointsLeft,
    dailyPoints: qState.dailyPoints,
    afterPoints
  });
  const vipRow = isFin ? [
    { text: t(lang, "btnFinanceVipDetail"), callback_data: "vip:track:finance" },
    { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" }
  ] : [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }];
  const backRow = [
    { text: isFin ? t(lang, "btnFinanceToday") : t(lang, "btnBackToday"), callback_data: isFin ? "today:finance" : "today:ai" }
  ];
  await sendMessage(env, user.user_id, msgText, {
    reply_markup: {
      inline_keyboard: [
        [{ text: t(lang, "btnConfirmCreditUnlock", { cost }), callback_data: `unlock:${article.id}` }],
        vipRow,
        backRow
      ]
    }
  });
}
__name(sendCreditUnlockConfirmDm, "sendCreditUnlockConfirmDm");
async function deliverArticleContent(env, user, article, { creditFooterLine = "" } = {}) {
  const lang = user.lang || "en";
  if (article.category === "celebrity") {
    return sendSingleXArticleDm(env, user, article);
  }
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
  const srcName = localizeSource(article.source, lang);
  const badge = article.category === "finance" ? "\u{1F4C8}" : article.is_premium ? "\u{1F48E}" : article.category === "celebrity" ? "\u{1F5E3}\uFE0F" : article.category === "tools" ? "\u{1F6E0}\uFE0F" : "\u26A1";
  const pubDate = String(article.published_at || "").slice(0, 16).replace("T", " ");
  const bodyRaw = loc.body || loc.summary || "";
  const readMinutes = Math.max(1, Math.round(bodyRaw.length / (isCjkLang(lang) ? 420 : 1100)));
  const captionHtml = formatArticleCaptionHtml({
    badge,
    sourceName: srcName,
    pubDate,
    title: loc.title,
    bullets: loc.bullets,
    takeawaysLabel: t(lang, "keyTakeaways"),
    lang,
    qualityScore: Number(article.quality_score || 0),
    readMinutes
  });
  const coverUrl = normalizeArticleImageUrl(env, article.cover_image);
  let sentPhoto = false;
  if (coverUrl) {
    const photoRes = await sendPhoto(env, user.user_id, coverUrl, captionHtml, {
      protect_content: Boolean(article.is_premium)
    });
    sentPhoto = Boolean(photoRes?.ok);
  }
  const paginated = paginateArticleBody({
    rawBody: bodyRaw,
    lang,
    sourceName: srcName,
    page: 1,
    includeHeaderHtml: sentPhoto ? "" : captionHtml
  });
  const playableVideos = extractArticlePlayableVideos(article);
  const firstMp4 = playableVideos.find((v) => v.type === "mp4");
  let bodyHtml = paginated.html || captionHtml;
  if (creditFooterLine && bodyHtml.length + creditFooterLine.length + 12 <= 3950) {
    bodyHtml = `${bodyHtml}

${creditFooterLine}`;
  }
  await sendMessage(env, user.user_id, bodyHtml, {
    protect_content: Boolean(article.is_premium),
    disable_notification: sentPhoto,
    reply_markup: buildArticleActionKeyboard(article, lang, paginated.page, paginated.totalPages, {
      extraVideoLinks: playableVideos.filter((v) => !firstMp4 || v.url !== firstMp4.url)
    })
  });
  if (firstMp4) {
    const vidCap = `\u{1F3AC} <b>${escapeHtml(loc.title.slice(0, 120))}</b>`;
    const vRes = await sendVideo(env, user.user_id, firstMp4.url, vidCap, {
      protect_content: Boolean(article.is_premium),
      disable_notification: true
    });
    if (!vRes?.ok) {
      const isZh = lang === "zh-hans" || lang === "zh-hant";
      await sendMessage(
        env,
        user.user_id,
        isZh ? "\u{1F3AC} \u76F8\u5173\u89C6\u9891\u76F4\u94FE\uFF08\u70B9\u51FB\u64AD\u653E\uFF09\uFF1A" : "\u{1F3AC} Related playable video:",
        {
          disable_notification: true,
          reply_markup: {
            inline_keyboard: [[{ text: isZh ? "\u{1F3AC} \u7ACB\u5373\u64AD\u653E\u89C6\u9891" : "\u{1F3AC} Watch Video", url: firstMp4.url }]]
          }
        }
      );
    }
  }
  const inlineImgs = parseJsonArray(article.inline_images).map((u) => normalizeArticleImageUrl(env, typeof u === "object" && u ? u.url : u)).filter((u) => u && u !== coverUrl).slice(0, 10);
  if (inlineImgs.length) {
    await sendMediaGroup(env, user.user_id, inlineImgs, {
      protect_content: Boolean(article.is_premium),
      disable_notification: true
    });
  }
}
__name(deliverArticleContent, "deliverArticleContent");
async function openArticleForUser(env, user, articleId, { mode = "free", isVipLink = false, skipConfirm = false } = {}) {
  const lang = user.lang || "en";
  const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?").bind(articleId).first();
  if (!article) {
    await sendMessage(env, user.user_id, t(lang, "articleNotFound"), {
      reply_markup: {
        inline_keyboard: [
          [
            { text: t(lang, "btnToday"), callback_data: "today:ai" },
            { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" }
          ]
        ]
      }
    });
    return;
  }
  if (!isCreditUnlockableCategory(article.category)) {
    const aiVip = isUserAiVip(user);
    const vipOrigin = isVipLink || mode === "vip_ai" || mode === "vip_fin" || mode === "vip_fin_rt";
    const allowSample = !vipOrigin && isFreeSampleItem(article);
    if (!aiVip && !allowSample) {
      await sendStrictVipFeatureNotice(env, user, article);
      return;
    }
    return deliverArticleContent(env, user, article);
  }
  const isFin = article.category === "finance";
  if (isUserVipForArticle(user, article)) {
    return deliverArticleContent(env, user, article);
  }
  const qState = await getUserDailyQuotaState(env, user.user_id);
  const alreadyReadToday = qState.readIds.has(article.id);
  const cost = getArticlePointCost(article, getQuotas(env));
  if (alreadyReadToday) {
    const rereadFooter = t(lang, "creditRereadFooter", {
      pointsLeft: qState.pointsLeft,
      dailyPoints: qState.dailyPoints
    });
    return deliverArticleContent(env, user, article, { creditFooterLine: rereadFooter });
  }
  if (!qState.checkedIn) {
    await setPendingArticle(env, user.user_id, article.id);
    await sendMessage(
      env,
      user.user_id,
      t(lang, "needCheckinFirst", { cost, dailyPoints: qState.dailyPoints }),
      {
        reply_markup: {
          inline_keyboard: [
            [{ text: isFin ? t(lang, "btnFinanceCheckin") : t(lang, "btnCheckin"), callback_data: isFin ? "checkin:fin" : "checkin:ai" }],
            isFin ? [
              { text: t(lang, "btnFinanceVipDetail"), callback_data: "vip:track:finance" },
              { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" }
            ] : [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }]
          ]
        }
      }
    );
    return;
  }
  if (qState.pointsLeft < cost) {
    return sendInsufficientCreditsNotice(env, user, article, cost, qState);
  }
  if (!skipConfirm) {
    return sendCreditUnlockConfirmDm(env, user, article, cost, qState);
  }
  await recordArticleRead(env, user.user_id, article.id, Boolean(article.is_premium), article.category);
  const newPointsLeft = Math.max(0, qState.pointsLeft - cost);
  const creditFooterLine = t(lang, "creditArticleFooter", {
    cost,
    pointsLeft: newPointsLeft,
    dailyPoints: qState.dailyPoints
  });
  return deliverArticleContent(env, user, article, { creditFooterLine });
}
__name(openArticleForUser, "openArticleForUser");
async function sendVipMenuDm(env, user, selectedTrack = "bundle", editMsg = null) {
  const lang = user.lang || "en";
  const track = normalizeProductLine(selectedTrack || "bundle");
  const aiVip = isUserAiVip(user);
  const finVip = isUserFinVip(user);
  const anyVip = aiVip || finVip;
  const foundingSold = await getFoundingSoldCount(env);
  const { isFoundingOpen, foundingLimit, foundingLeft, bundleDiscount, plans } = getPricingPlans(
    env,
    foundingSold,
    track
  );
  const vipBanner = track === "finance" ? await buildFinVipUnlockBannerHtml(env, lang) : await buildVipUnlockBannerHtml(env, lang);
  const fmtDate = /* @__PURE__ */ __name((iso) => String(iso || "").slice(0, 16).replace("T", " "), "fmtDate");
  const isZhLang = lang === "zh-hans" || lang === "zh-hant";
  const creditTag = isZhLang ? "\u{1FA99} \u7B7E\u5230\u79EF\u5206" : "\u{1FA99} Credits";
  const aiStatus = aiVip ? `\u2705 ${fmtDate(user.vip_until)} UTC` : creditTag;
  const finStatus = finVip ? `\u2705 ${fmtDate(user.fin_vip_until)} UTC` : creditTag;
  let statusLine = "";
  if (anyVip) {
    statusLine = `\u{1F451} <b>AI VIP:</b> ${aiStatus}  |  <b>Finance VIP:</b> ${finStatus}

`;
  } else {
    const q = await getUserDailyQuotaState(env, user.user_id);
    statusLine = `${t(lang, "freeStatusBadge", {
      pointsLeft: q.pointsLeft,
      dailyPoints: q.dailyPoints,
      premLeft: q.premLeft,
      premMax: q.premMax,
      stdLeft: q.stdLeft,
      stdMax: q.stdMax,
      finLeft: q.finLeft,
      finMax: q.finMax
    })}

`;
  }
  const foundingLine = isFoundingOpen ? t(lang, "foundingOpenText", { left: foundingLeft, limit: foundingLimit }) : t(lang, "foundingClosedText");
  const titleKey = track === "finance" ? "vipMenuTitleFin" : track === "bundle" ? "vipMenuTitleBundle" : "vipMenuTitle";
  const text = statusLine + t(lang, titleKey, {
    foundingLine,
    vipBanner
  });
  const markTrack = /* @__PURE__ */ __name((candidate, key) => `${track === candidate ? "\u2022 " : ""}${t(lang, key)}`, "markTrack");
  const pctOff = Math.round((1 - (bundleDiscount || 0.7)) * 100) || 30;
  const bundleOrigTag = /* @__PURE__ */ __name((p) => track === "bundle" && p.bundleOrigSum ? ` (${pctOff}% OFF)` : "", "bundleOrigTag");
  const rows = [
    [
      { text: markTrack("ai", "btnPlanTrackAi"), callback_data: "vip:track:ai" },
      { text: markTrack("finance", "btnPlanTrackFin"), callback_data: "vip:track:finance" },
      { text: markTrack("bundle", "btnPlanTrackBundle"), callback_data: "vip:track:bundle" }
    ],
    [
      {
        text: t(lang, "planQuarterBtn", {
          price: plans.quarter.price,
          avg: plans.quarter.monthlyAvg
        }) + bundleOrigTag(plans.quarter),
        callback_data: `plan:${track}:quarter`
      }
    ],
    [
      {
        text: t(lang, "planYearBtn", {
          price: plans.year.price,
          avg: plans.year.monthlyAvg
        }) + bundleOrigTag(plans.year),
        callback_data: `plan:${track}:year`
      }
    ],
    [
      {
        text: t(lang, "planMonthBtn", { price: plans.month.price }) + bundleOrigTag(plans.month),
        callback_data: `plan:${track}:month`
      }
    ]
  ];
  if (anyVip) {
    const dnd = formatDndWindowLabel(user);
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    if (aiVip && env.TG_VIP_CHAT_ID) {
      rows.push([{ text: t(lang, "btnJoinVipGroup"), callback_data: "vip:invite" }]);
    }
    rows.push([
      {
        text: user.realtime_enabled ? t(lang, "btnToggleRealtimeOn") : t(lang, "btnToggleRealtimeOff"),
        callback_data: "toggle_rt"
      },
      {
        text: dnd.enabled ? isZh ? `\u{1F319} \u514D\u6253\u6270 ${dnd.range}` : `\u{1F319} DND ${dnd.range}` : isZh ? "\u{1F319} \u514D\u6253\u6270\uFF1A\u5DF2\u5173" : "\u{1F319} DND: Off",
        callback_data: "menu:dnd"
      }
    ]);
    rows.push([
      { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
      { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" }
    ]);
  }
  rows.push([{ text: t(lang, "btnLang"), callback_data: "menu:lang" }]);
  if (isAdmin(env, user.user_id)) {
    rows.push([{ text: "\u{1F6E0}\uFE0F \u7BA1\u7406\u5458\u9762\u677F\uFF08\u4E00\u952E\u5207\u6362 VIP / \u514D\u8D39\u89C6\u89D2\uFF09", callback_data: "admin:stats" }]);
  }
  if (editMsg) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, text, {
      reply_markup: { inline_keyboard: rows }
    });
  } else {
    await sendMessage(env, user.user_id, text, {
      reply_markup: { inline_keyboard: rows }
    });
  }
}
__name(sendVipMenuDm, "sendVipMenuDm");
async function handleCheckinAction(env, user, { targetTrack = "" } = {}) {
  const lang = user.lang || "en";
  const { alreadyCheckedIn, streak } = await performDailyCheckin(env, user.user_id);
  const q = await getUserDailyQuotaState(env, user.user_id);
  const quotasNow = getQuotas(env);
  const dynFinLeft = Math.max(0, Math.floor(q.pointsLeft / (quotasNow.costFinance || 2)));
  const summaryMsg = t(lang, alreadyCheckedIn ? "checkinAlready" : "checkinSuccess", {
    streak,
    dailyPoints: q.dailyPoints,
    pointsLeft: q.pointsLeft,
    premLeft: q.premLeft,
    premMax: q.premMax,
    stdLeft: q.stdLeft,
    stdMax: q.stdMax,
    finLeft: dynFinLeft,
    finMax: q.finMax,
    readCount: q.readIds.size
  });
  const kbMode = getWorkerTrackMode(env);
  if (user.pending_article_id) {
    const targetId = user.pending_article_id;
    await setPendingArticle(env, user.user_id, null);
    const trMeta = resolvePendingTranslationMeta(targetId);
    if (trMeta) {
      await sendMessage(env, user.user_id, summaryMsg, { reply_markup: buildPersistentKeyboard(lang, kbMode) });
      return dispatchTranslatedBriefingDm(env, user, trMeta.track, { waveId: trMeta.waveId });
    }
    if (!String(targetId).startsWith("__")) {
      await sendMessage(env, user.user_id, summaryMsg, { reply_markup: buildPersistentKeyboard(lang, kbMode) });
      await openArticleForUser(env, user, targetId);
      return;
    }
  }
  if (targetTrack === "fin" || targetTrack === "ai") {
    await sendMessage(env, user.user_id, summaryMsg, { reply_markup: buildPersistentKeyboard(lang, kbMode) });
    return dispatchTranslatedBriefingDm(env, user, targetTrack);
  }
  await sendMessage(env, user.user_id, `${summaryMsg}

${t(lang, "checkinPickPrompt")}`, {
    reply_markup: {
      inline_keyboard: [
        [
          { text: t(lang, "btnToday"), callback_data: "today:ai" },
          { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" }
        ],
        [
          { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
          { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" }
        ]
      ]
    }
  });
}
__name(handleCheckinAction, "handleCheckinAction");
async function sendArchiveLibraryDm(env, user, track = "ai", { page = 1, sort = "latest", editMsg = null } = {}) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const isFin = track === "finance" || track === "fin";
  const trackCode = isFin ? "fin" : "ai";
  const safeSort = sort === "score" ? "score" : "latest";
  const lib = await getArchiveLibraryPage(env, {
    track: isFin ? "finance" : "ai",
    page,
    pageSize: 8,
    sort: safeSort
  });
  const divider = isFin ? TRACK_DIVIDER_FINANCE : TRACK_DIVIDER_AI;
  const header = isFin ? isZh ? `\u{1F3DB}\uFE0F <b>\u3010\u7ECF\u6D4E\u8D22\u7ECF\u8D44\u8BAF\u5E93 \xB7 \u5168\u5E93\u6863\u6848\u3011</b>` : `\u{1F3DB}\uFE0F <b>[MACRO FINANCE LIBRARY \xB7 Full Archive]</b>` : isZh ? `\u{1F4DA} <b>\u3010AI \u8D44\u8BAF\u5E93 \xB7 \u5168\u5E93\u6863\u6848\u3011</b>` : `\u{1F4DA} <b>[AI NEWS LIBRARY \xB7 Full Archive]</b>`;
  const sortLabel = safeSort === "score" ? isZh ? "\u2B50 \u6309\u8BC4\u5206\u4F18\u5148" : "\u2B50 Top Score" : isZh ? "\u{1F552} \u6309\u6700\u65B0\u53D1\u5E03" : "\u{1F552} Latest First";
  const quoteNote = isFin ? isZh ? `<blockquote>\u{1F7E1} <b>\u72EC\u7ACB\u8D22\u7ECF\u5168\u5E93</b> \xB7 \u6536\u5F55\u5168\u90E8\u5DF2\u6293\u53D6\u7684\u7ECF\u6D4E\u8D22\u7ECF\u62A5\u9053\uFF08\u542B\u672A\u63A8\u9001\u7684\u540C\u9898\u591A\u4FE1\u6E90\u4E0E\u4F4E\u5206\u7A3F\uFF0C\u6C38\u4E0D\u5220\u9664\uFF09
\u{1F4CA} \u5171 <code>${lib.total}</code> \u7BC7  \xB7  ${sortLabel}  \xB7  \u7B2C <code>${lib.page}/${lib.totalPages}</code> \u9875</blockquote>` : `<blockquote>\u{1F7E1} <b>Dedicated Finance Archive</b> \xB7 All crawled macro/finance reports (including unpushed same-topic & lower-score reports, never deleted)
\u{1F4CA} <code>${lib.total}</code> items  \xB7  ${sortLabel}  \xB7  Page <code>${lib.page}/${lib.totalPages}</code></blockquote>` : isZh ? `<blockquote>\u{1F535} <b>\u72EC\u7ACB AI \u5168\u5E93</b> \xB7 \u6536\u5F55\u5168\u90E8\u5DF2\u6293\u53D6\u7684\u524D\u6CBF AI \u62A5\u9053\uFF08\u542B\u672A\u63A8\u9001\u7684\u540C\u9898\u591A\u4FE1\u6E90\u4E0E\u4F4E\u5206\u7A3F\uFF0C\u6C38\u4E0D\u5220\u9664\uFF09
\u{1F4CA} \u5171 <code>${lib.total}</code> \u7BC7  \xB7  ${sortLabel}  \xB7  \u7B2C <code>${lib.page}/${lib.totalPages}</code> \u9875</blockquote>` : `<blockquote>\u{1F535} <b>Dedicated AI Archive</b> \xB7 All crawled AI reports (including unpushed same-topic & lower-score reports, never deleted)
\u{1F4CA} <code>${lib.total}</code> items  \xB7  ${sortLabel}  \xB7  Page <code>${lib.page}/${lib.totalPages}</code></blockquote>`;
  const lines = [header, divider, quoteNote, ""];
  if (!lib.items.length) {
    lines.push(isZh ? "<i>\u8BE5\u8D44\u8BAF\u5E93\u6682\u65E0\u5DF2\u5165\u5E93\u6587\u7AE0\uFF0C\u8BF7\u7A0D\u540E\u5237\u65B0\u3002</i>" : "<i>No archived items in this library yet.</i>");
  } else {
    const titleMap = await localizeArticlesBatch(env, lib.items, lang);
    const titleOf = /* @__PURE__ */ __name((a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "", "titleOf");
    const offsetBase = (lib.page - 1) * lib.pageSize;
    for (let i = 0; i < lib.items.length; i += 1) {
      const a = lib.items[i];
      const qScore = Number(a.quality_score || 0);
      const qTag = qScore > 0 ? ` \xB7 \u2B50${Math.round(qScore)}` : "";
      const shortDay = String(a.published_at || "").slice(5, 10);
      const dayTag = shortDay ? ` \xB7 ${shortDay}` : "";
      const icon = isFin ? "\u{1F3E6}" : Number(a.is_premium || 0) === 1 ? "\u{1F48E}" : "\u26A1";
      const linkUrl = isFin ? buildFinanceVipDeepLink(env, a.id) : buildVipArticleDeepLink(env, a.id);
      lines.push(
        formatEditorialListItem({
          index: offsetBase + i + 1,
          sourceName: `${icon} ${localizeSource(a.source, lang)}${qTag}${dayTag}`,
          title: titleOf(a),
          url: linkUrl,
          lang,
          track: isFin ? "finance" : "ai"
        }),
        ""
      );
    }
  }
  const hasVipAccess = isFin ? isUserFinVip(user) : isUserAiVip(user);
  if (!hasVipAccess) {
    lines.push(
      divider,
      isZh ? `\u{1F4A1} <i>\u4EE5\u4E0A\u5C55\u793A\u5168\u5E93\u771F\u5B9E\u6807\u9898\u4E0E\u8BC4\u5206\uFF1B\u70B9\u51FB\u4EFB\u610F\u7BC7\u76EE\u5373\u53EF\u6D88\u8017\u7B7E\u5230\u79EF\u5206\u89E3\u9501\u8BE6\u60C5\uFF08\u{1F48E}/\u{1F3E6} 2 \u5206/\u7BC7 \xB7 \u26A1 1 \u5206/\u7BC7\uFF09\uFF0C\u5F00\u901A\u5BF9\u5E94 VIP \u514D\u79EF\u5206\u65E0\u9650\u7545\u8BFB\u3002</i>` : `\u{1F4A1} <i>Full archive headlines &amp; scores shown above; tap any report to unlock via check-in credits (\u{1F48E}/\u{1F3E6} 2 pts \xB7 \u26A1 1 pt) or VIP.</i>`
    );
  }
  const navRows = [];
  if (lib.totalPages > 1) {
    const pageRow = [];
    if (lib.page > 1) {
      pageRow.push({
        text: isZh ? "\u2B05\uFE0F \u4E0A\u4E00\u9875" : "\u2B05\uFE0F Prev",
        callback_data: `lib:${trackCode}:${lib.page - 1}:${safeSort}`
      });
    }
    pageRow.push({ text: `\u{1F4C4} ${lib.page} / ${lib.totalPages}`, callback_data: "noop" });
    if (lib.page < lib.totalPages) {
      pageRow.push({
        text: isZh ? "\u4E0B\u4E00\u9875 \u27A1\uFE0F" : "Next \u27A1\uFE0F",
        callback_data: `lib:${trackCode}:${lib.page + 1}:${safeSort}`
      });
    }
    navRows.push(pageRow);
  }
  const nextSort = safeSort === "latest" ? "score" : "latest";
  const sortToggleLabel = safeSort === "latest" ? isZh ? "\u2B50 \u5207\u4E3A\u6309\u8BC4\u5206\u6392\u5E8F" : "\u2B50 Sort by Score" : isZh ? "\u{1F552} \u5207\u4E3A\u6309\u6700\u65B0\u6392\u5E8F" : "\u{1F552} Sort by Latest";
  const searchBtnLabel = isFin ? isZh ? "\u{1F50D} \u641C\u8D22\u7ECF\u5E93" : "\u{1F50D} Search Finance" : isZh ? "\u{1F50D} \u641C AI \u5E93" : "\u{1F50D} Search AI";
  navRows.push([
    { text: sortToggleLabel, callback_data: `lib:${trackCode}:1:${nextSort}` },
    { text: searchBtnLabel, callback_data: `libsearch:${trackCode}` }
  ]);
  navRows.push(
    isFin ? [
      { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
      { text: isZh ? "\u{1F4B9} \u4ECA\u65E5\u8D22\u7ECF\u7CBE\u9009" : "\u{1F4B9} Finance Desk", callback_data: "today:finance" }
    ] : [
      { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
      { text: isZh ? "\u{1F916} \u4ECA\u65E5 AI \u7CBE\u9009" : "\u{1F916} AI Briefing", callback_data: "today:ai" }
    ]
  );
  if (!hasVipAccess) {
    navRows.push([
      {
        text: isFin ? t(lang, "btnFinanceVipDetail") : t(lang, "btnVip"),
        callback_data: isFin ? "vip:track:finance" : "menu:vip"
      },
      { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" }
    ]);
  }
  const text = lines.join("\n").slice(0, 3950);
  if (editMsg) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, text, {
      reply_markup: { inline_keyboard: navRows }
    });
  } else {
    await sendMessage(env, user.user_id, text, {
      reply_markup: { inline_keyboard: navRows }
    });
  }
}
__name(sendArchiveLibraryDm, "sendArchiveLibraryDm");
async function promptLibrarySearchDm(env, user, track = "ai") {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const isFin = track === "finance" || track === "fin";
  const trackCode = isFin ? "fin" : "ai";
  await setPendingArticle(env, user.user_id, isFin ? "__search_fin__" : "__search_ai__");
  const promptText = isFin ? isZh ? `\u{1F50D} <b>\u7ECF\u6D4E\u8D22\u7ECF\u8D44\u8BAF\u5E93 \xB7 \u4E00\u952E\u68C0\u7D22</b>

\u8BF7\u76F4\u63A5\u53D1\u9001\u4EFB\u610F\u5173\u952E\u8BCD\uFF08\u5982\uFF1A<code>\u7F8E\u8054\u50A8</code>\u3001<code>\u9EC4\u91D1</code>\u3001<code>\u5173\u7A0E</code>\u3001<code>WSJ</code>\uFF09\uFF0C\u7CFB\u7EDF\u5C06<b>\u4EC5\u5728\u8D22\u7ECF\u8D44\u8BAF\u5E93</b>\u5185\u68C0\u7D22\u5168\u90E8\u5DF2\u5165\u5E93\u62A5\u9053\uFF08\u542B\u672A\u63A8\u9001\u7684\u540C\u9898\u4F4E\u5206\u7A3F\uFF09\uFF1A` : `\u{1F50D} <b>Finance Library Search</b>

Reply with any keyword (e.g. <code>Fed</code>, <code>Gold</code>, <code>Tariff</code>, <code>WSJ</code>) to search <b>ONLY the Finance Library</b> (including unpushed same-topic reports):` : isZh ? `\u{1F50D} <b>AI \u8D44\u8BAF\u5E93 \xB7 \u4E00\u952E\u68C0\u7D22</b>

\u8BF7\u76F4\u63A5\u53D1\u9001\u4EFB\u610F\u5173\u952E\u8BCD\uFF08\u5982\uFF1A<code>OpenAI</code>\u3001<code>DeepSeek</code>\u3001<code>\u82F1\u4F1F\u8FBE</code>\u3001<code>Claude</code>\uFF09\uFF0C\u7CFB\u7EDF\u5C06<b>\u4EC5\u5728 AI \u8D44\u8BAF\u5E93</b>\u5185\u68C0\u7D22\u5168\u90E8\u5DF2\u5165\u5E93\u62A5\u9053\uFF08\u542B\u672A\u63A8\u9001\u7684\u540C\u9898\u4F4E\u5206\u7A3F\uFF09\uFF1A` : `\u{1F50D} <b>AI News Library Search</b>

Reply with any keyword (e.g. <code>OpenAI</code>, <code>DeepSeek</code>, <code>Nvidia</code>) to search <b>ONLY the AI Library</b> (including unpushed same-topic reports):`;
  await sendMessage(env, user.user_id, promptText, {
    reply_markup: {
      inline_keyboard: [
        [
          {
            text: isFin ? isZh ? "\u{1F3DB}\uFE0F \u8FD4\u56DE\u8D22\u7ECF\u8D44\u8BAF\u5E93" : "\u{1F3DB}\uFE0F Back to Finance Library" : isZh ? "\u{1F4DA} \u8FD4\u56DE AI \u8D44\u8BAF\u5E93" : "\u{1F4DA} Back to AI Library",
            callback_data: `lib:${trackCode}:1:latest`
          },
          { text: isZh ? "\u274C \u53D6\u6D88" : "\u274C Cancel", callback_data: "libsearch:cancel" }
        ]
      ]
    }
  });
}
__name(promptLibrarySearchDm, "promptLibrarySearchDm");
async function handleSearchCommand(env, user, query, { track = "" } = {}) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const aiVip = isUserAiVip(user);
  const finVip = isUserFinVip(user);
  const explicitTrack = track === "finance" || track === "fin" ? "finance" : track === "ai" ? "ai" : "";
  const q = String(query || "").trim();
  if (!q) {
    if (explicitTrack) {
      return promptLibrarySearchDm(env, user, explicitTrack);
    }
    await sendMessage(
      env,
      user.user_id,
      isZh ? `\u{1F50D} <b>\u8BF7\u9009\u62E9\u8981\u68C0\u7D22\u7684\u72EC\u7ACB\u8D44\u8BAF\u5E93</b>

AI \u8D44\u8BAF\u5E93\u4E0E\u7ECF\u6D4E\u8D22\u7ECF\u8D44\u8BAF\u5E93\u5B8C\u5168\u72EC\u7ACB\u5B58\u50A8\uFF0C\u70B9\u51FB\u4E0B\u65B9\u6309\u94AE\u5373\u53EF\u76F4\u63A5\u8F93\u5165\u5173\u952E\u8BCD\u68C0\u7D22\uFF1A` : `\u{1F50D} <b>Choose Which Library to Search</b>

AI and Finance libraries are strictly separated \u2014 pick a library below:`,
      {
        reply_markup: {
          inline_keyboard: [
            [
              { text: t(lang, "btnSearchAiLib"), callback_data: "libsearch:ai" },
              { text: t(lang, "btnSearchFinLib"), callback_data: "libsearch:fin" }
            ],
            [
              { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
              { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" }
            ]
          ]
        }
      }
    );
    return;
  }
  const trackFilter = explicitTrack || (finVip && !aiVip ? "finance" : "ai");
  const isFin = trackFilter === "finance";
  const results = await searchArticles(env, q, 12, { trackFilter });
  const trackTitle = isFin ? isZh ? "\u{1F3DB}\uFE0F \u8D22\u7ECF\u8D44\u8BAF\u5E93" : "\u{1F3DB}\uFE0F Finance Library" : isZh ? "\u{1F4DA} AI \u8D44\u8BAF\u5E93" : "\u{1F4DA} AI Library";
  if (!results.length) {
    await sendMessage(
      env,
      user.user_id,
      `${trackTitle} \xB7 ${t(lang, "searchNoResults", { query: escapeHtml(q) })}`,
      {
        reply_markup: {
          inline_keyboard: [
            [
              { text: isZh ? "\u{1F50D} \u6362\u8BCD\u518D\u641C" : "\u{1F50D} Try Another Keyword", callback_data: isFin ? "libsearch:fin" : "libsearch:ai" },
              {
                text: isFin ? t(lang, "btnAiLibrary") : t(lang, "btnFinLibrary"),
                callback_data: isFin ? "lib:ai:1:latest" : "lib:fin:1:latest"
              }
            ]
          ]
        }
      }
    );
    return;
  }
  const headerLine = isZh ? `${trackTitle} \xB7 \u641C\u7D22\u300C<b>${escapeHtml(q)}</b>\u300D\uFF08\u5171 ${results.length} \u7BC7\uFF0C\u6309\u8D28\u91CF\u5206\u6392\u5E8F\uFF09` : `${trackTitle} \xB7 Results for "<b>${escapeHtml(q)}</b>" (${results.length} items, ranked by score)`;
  const lines = [headerLine, isFin ? TRACK_DIVIDER_FINANCE : TRACK_DIVIDER_AI, ""];
  for (let i = 0; i < results.length; i += 1) {
    const a = results[i];
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const icon = isFin ? "\u{1F3E6}" : Number(a.is_premium || 0) === 1 ? "\u{1F48E}" : "\u26A1";
    const qScore = Number(a.quality_score || 0);
    const qTag = qScore > 0 ? ` \xB7 \u2B50${Math.round(qScore)}` : "";
    const linkUrl = isFin ? buildFinanceVipDeepLink(env, a.id) : buildVipArticleDeepLink(env, a.id);
    lines.push(
      formatEditorialListItem({
        index: i + 1,
        sourceName: `${icon} ${localizeSource(a.source, lang)}${qTag}`,
        title: loc.title,
        url: linkUrl,
        lang,
        track: isFin ? "finance" : "ai"
      }),
      ""
    );
  }
  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: {
      inline_keyboard: [
        [
          { text: isZh ? "\u{1F50D} \u7EE7\u7EED\u641C\u672C\u5E93" : "\u{1F50D} Search Again", callback_data: isFin ? "libsearch:fin" : "libsearch:ai" },
          {
            text: isFin ? t(lang, "btnFinLibrary") : t(lang, "btnAiLibrary"),
            callback_data: isFin ? "lib:fin:1:latest" : "lib:ai:1:latest"
          }
        ],
        [
          {
            text: isFin ? t(lang, "btnSearchAiLib") : t(lang, "btnSearchFinLib"),
            callback_data: isFin ? "libsearch:ai" : "libsearch:fin"
          }
        ]
      ]
    }
  });
}
__name(handleSearchCommand, "handleSearchCommand");
async function handleGroupMessage(env, msg) {
  const chatId = msg.chat.id;
  const text = String(msg.text || "").trim();
  if (/^\/chatid(?:@\w+)?\b/i.test(text) && isAdmin(env, msg.from?.id)) {
    const title = escapeHtml(msg.chat?.title || "Group");
    const cType = escapeHtml(msg.chat?.type || "group");
    await sendMessage(
      env,
      chatId,
      `\u{1F194} <b>\u7FA4\u7EC4 ID \u4FE1\u606F</b>
\u2022 \u7FA4\u540D\u79F0\uFF1A<b>${title}</b>
\u2022 \u7FA4\u7C7B\u578B\uFF1A<code>${cType}</code>
\u2022 Chat ID\uFF1A<code>${chatId}</code>

\u{1F4A1} <i>\u8BF7\u590D\u5236\u4E0A\u65B9\u6570\u5B57 ID\uFF08\u542B\u8D1F\u53F7\uFF09\uFF0C\u5728\u7EC8\u7AEF\u8FD0\u884C</i> <code>npx wrangler secret put TG_VIP_CHAT_ID</code> <i>\u7C98\u8D34\u5373\u53EF\u751F\u6548\u3002</i>`
    );
    return;
  }
  if (env.TG_VIP_CHAT_ID && String(chatId) === String(env.TG_VIP_CHAT_ID)) {
    return;
  }
  if (Array.isArray(msg.new_chat_members) && msg.new_chat_members.length) {
    for (const member of msg.new_chat_members) {
      if (member.is_bot) continue;
      const user = await upsertUser(env, member);
      const lang = user?.lang || "en";
      const name = escapeHtml(member.first_name || member.username || "Friend");
      await sendMessage(env, chatId, t(lang, "groupNewMemberWelcome", { name }), {
        reply_markup: {
          inline_keyboard: [
            [
              { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
              { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") }
            ],
            [
              { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
              { text: t(lang, "btnGuide"), url: buildActionDeepLink(env, "help") }
            ]
          ]
        }
      });
    }
    return;
  }
  if (text.startsWith("/pinpanel") && isAdmin(env, msg.from?.id)) {
    await publishPinnedGroupPanel(env, chatId);
    return;
  }
  if (text.startsWith("/pushdigest") && isAdmin(env, msg.from?.id)) {
    await pushPublicScheduledDigest(env, "Live AI Briefing");
    return;
  }
  if (text.startsWith("/pushfinance") && isAdmin(env, msg.from?.id)) {
    await pushFinanceScheduledDigest(env, "Global Market Briefing");
    return;
  }
  if (text.startsWith("/pushflash") && isAdmin(env, msg.from?.id)) {
    const latestRes = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'news' ORDER BY is_premium DESC, published_at DESC LIMIT 20"
    ).all();
    await pushPublicRealtimeFlash(env, latestRes.results || []);
    return;
  }
  if (/^\/(lang|checkin|vip|help|today|start)(@[\w_]+)?\b/i.test(text)) {
    const user = await upsertUser(env, msg.from);
    const lang = user?.lang || "en";
    if (text.toLowerCase().startsWith("/lang")) {
      await sendMessage(env, chatId, t(lang, "chooseLangTitle"), {
        reply_markup: buildLanguageInlineKeyboard(true)
      });
      return;
    }
    await sendMessage(env, chatId, t(lang, "pinnedGroupPanel"), {
      reply_markup: {
        inline_keyboard: [
          [
            { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
            { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") }
          ],
          [{ text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") }]
        ]
      }
    });
  }
}
__name(handleGroupMessage, "handleGroupMessage");
async function sendDndSettingsDm(env, user, editMsg = null) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const dnd = formatDndWindowLabel(user);
  const pad = /* @__PURE__ */ __name((h) => `${String(h).padStart(2, "0")}:00`, "pad");
  const statusText = dnd.enabled ? isZh ? `\u{1F319} <b>\u5DF2\u5F00\u542F</b> \xB7 <code>${dnd.range}</code>\uFF08<code>${dnd.tz}</code>\uFF09` : `\u{1F319} <b>Enabled</b> \xB7 <code>${dnd.range}</code> (<code>${dnd.tz}</code>)` : isZh ? `\u{1F514} <b>\u5DF2\u5173\u95ED</b> \xB7 \u5168\u5929 24 \u5C0F\u65F6\u5B9E\u65F6\u9001\u8FBE\uFF08<code>${dnd.tz}</code>\uFF09` : `\u{1F514} <b>Off</b> \xB7 24/7 real-time alerts (<code>${dnd.tz}</code>)`;
  const descText = isZh ? `\u2022 <b>\u9759\u97F3\u65F6\u6BB5</b>\uFF1A\u6BCF\u665A <code>${dnd.range}</code> \u6682\u505C\u5B9E\u65F6\u5FEB\u62A5\uFF0C\u4E0D\u6253\u6270\u4F11\u606F\u3002
\u2022 <b>\u65E9\u5B89\u901F\u89C8</b>\uFF1A\u7ED3\u675F\u6574\u70B9\uFF08<code>${pad(dnd.endHour)}</code>\uFF09\u81EA\u52A8\u53D1 1 \u6761 <b>\u2600\uFE0F VIP \u65E9\u5B89\u901F\u89C8</b>\uFF0C\u8865\u9F50\u6628\u591C\u8D44\u8BAF\u3002
\u2022 <b>\u81EA\u7531\u8BBE\u5B9A</b>\uFF1A\u53EF\u76F4\u63A5\u70B9\u4E0B\u65B9 \u2796/\u2795 \u4EFB\u610F\u8C03\u8D77\u6B62\u5C0F\u65F6\uFF0C\u6216\u76F4\u63A5\u53D1 <code>/dnd 22-8</code> \u81EA\u5B9A\u4E49\u3002` : `\u2022 <b>Quiet Window</b>: Pauses alerts during <code>${dnd.range}</code> local time.
\u2022 <b>Morning Catch-Up</b>: Sends 1 <b>\u2600\uFE0F VIP Morning Catch-Up</b> at <code>${pad(dnd.endHour)}</code>.
\u2022 <b>Custom Time</b>: Tap \u2796/\u2795 below to freely adjust any hour, or send <code>/dnd 22-8</code>.`;
  const text = (isZh ? `\u{1F319} <b>VIP \u63A8\u9001\u514D\u6253\u6270\u8BBE\u7F6E</b>
` : `\u{1F319} <b>VIP Quiet Hours (DND)</b>
`) + `<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>

${isZh ? "\u5F53\u524D\u72B6\u6001" : "Status"}\uFF1A${statusText}

${descText}`;
  const mark = /* @__PURE__ */ __name((cond) => cond ? "\u2713 " : "", "mark");
  const inlineKeyboard = [
    [
      { text: "\u2796 -1h", callback_data: "dnd:adj:start:-1" },
      {
        text: isZh ? `\u{1F319} \u5F00\u59CB\uFF1A${pad(dnd.startHour)}` : `\u{1F319} Start: ${pad(dnd.startHour)}`,
        callback_data: "dnd:noop"
      },
      { text: "\u2795 +1h", callback_data: "dnd:adj:start:1" }
    ],
    [
      { text: "\u2796 -1h", callback_data: "dnd:adj:end:-1" },
      {
        text: isZh ? `\u2600\uFE0F \u7ED3\u675F\uFF1A${pad(dnd.endHour)}` : `\u2600\uFE0F End: ${pad(dnd.endHour)}`,
        callback_data: "dnd:noop"
      },
      { text: "\u2795 +1h", callback_data: "dnd:adj:end:1" }
    ],
    [
      {
        text: dnd.enabled ? isZh ? "\u{1F515} \u6682\u505C\u514D\u6253\u6270\uFF08\u6539\u4E3A\u5168\u5929\uFF09" : "\u{1F514} Turn Off DND (24/7)" : isZh ? "\u{1F319} \u5F00\u542F\u514D\u6253\u6270" : "\u{1F319} Turn On DND",
        callback_data: "dnd:toggle"
      },
      {
        text: isZh ? "\u21BA \u9ED8\u8BA4 23:00\u201307:00" : "\u21BA Default 23\u201307",
        callback_data: "dnd:preset:1:23:7"
      }
    ],
    [
      { text: `${mark(dnd.tzOffset === 8)}UTC+8 \u5317\u4EAC`, callback_data: "dnd:tz:8" },
      { text: `${mark(dnd.tzOffset === 9)}UTC+9 \u4E1C\u4EAC`, callback_data: "dnd:tz:9" },
      { text: `${mark(dnd.tzOffset === 0)}UTC+0 \u4F26\u6566`, callback_data: "dnd:tz:0" }
    ],
    [
      { text: `${mark(dnd.tzOffset === 1)}UTC+1 \u4E2D\u6B27`, callback_data: "dnd:tz:1" },
      { text: `${mark(dnd.tzOffset === -5)}UTC-5 \u7F8E\u4E1C`, callback_data: "dnd:tz:-5" },
      { text: `${mark(dnd.tzOffset === -8)}UTC-8 \u7F8E\u897F`, callback_data: "dnd:tz:-8" }
    ],
    [{ text: isZh ? "\u25C0\uFE0F \u8FD4\u56DE VIP \u72B6\u6001" : "\u25C0\uFE0F Back to VIP", callback_data: "menu:vip" }]
  ];
  if (editMsg) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, text, {
      reply_markup: { inline_keyboard: inlineKeyboard }
    });
  } else {
    await sendMessage(env, user.user_id, text, {
      reply_markup: { inline_keyboard: inlineKeyboard }
    });
  }
}
__name(sendDndSettingsDm, "sendDndSettingsDm");
async function sendAdminPanelDm(env, user) {
  const aiVip = isUserAiVip(user);
  const finVip = isUserFinVip(user);
  const today = (/* @__PURE__ */ new Date()).toISOString().slice(0, 10);
  const nowIso = (/* @__PURE__ */ new Date()).toISOString();
  const adminIds = getAdminIds(env);
  const exclSql = adminIds.length ? `user_id NOT IN (${adminIds.map(() => "?").join(", ")})` : "1=1";
  const exclJoinSql = adminIds.length ? `u.user_id NOT IN (${adminIds.map(() => "?").join(", ")})` : "1=1";
  const totalUsers = (await env.DB.prepare(`SELECT COUNT(*) as c FROM users WHERE ${exclSql}`).bind(...adminIds).first())?.c || 0;
  const activeVips = (await env.DB.prepare(`SELECT COUNT(*) as c FROM users WHERE ${exclSql} AND vip_until IS NOT NULL AND vip_until > ?`).bind(...adminIds, nowIso).first())?.c || 0;
  const activeFinVips = (await env.DB.prepare(
    `SELECT COUNT(*) as c FROM users WHERE ${exclSql} AND fin_vip_until IS NOT NULL AND fin_vip_until > ?`
  ).bind(...adminIds, nowIso).first())?.c || 0;
  const todayCheckins = (await env.DB.prepare(`SELECT COUNT(*) as c FROM daily_checkins WHERE ${exclSql} AND checkin_date = ?`).bind(...adminIds, today).first())?.c || 0;
  const paidOrders = await env.DB.prepare(
    `SELECT COUNT(*) as c, COALESCE(SUM(base_amount), 0) as rev FROM orders WHERE ${exclSql} AND status = 'paid'`
  ).bind(...adminIds).first();
  const pendingOrders = (await env.DB.prepare(
    `SELECT COUNT(*) as c FROM orders WHERE ${exclSql} AND status = 'pending' AND expires_at > ?`
  ).bind(...adminIds, nowIso).first())?.c || 0;
  const langRows = (await env.DB.prepare(
    `SELECT u.lang, COUNT(*) as users, COALESCE(SUM(CASE WHEN dc.checkin_date IS NOT NULL THEN 1 ELSE 0 END), 0) as today_ck
         FROM users u
         LEFT JOIN daily_checkins dc ON u.user_id = dc.user_id AND dc.checkin_date = ?
         WHERE ${exclJoinSql}
         GROUP BY u.lang ORDER BY users DESC LIMIT 6`
  ).bind(today, ...adminIds).all())?.results || [];
  const totalArticles = (await env.DB.prepare("SELECT COUNT(*) as c FROM articles").first())?.c || 0;
  const totalFinance = (await env.DB.prepare("SELECT COUNT(*) as c FROM articles WHERE category = 'finance'").first())?.c || 0;
  const langBreakdown = langRows.length ? langRows.map((r) => `${escapeHtml(r.lang || "en")} <code>${Number(r.users || 0)}</code>(\u7B7E${Number(r.today_ck || 0)})`).join(" \xB7 ") : "\u6682\u65E0\u771F\u5B9E\u5916\u90E8\u7528\u6237";
  const viewLabel = aiVip && finVip ? "\u{1F525} \u53CC\u6599 VIP \u5168\u89E3\u9501\u89C6\u89D2" : aiVip ? "\u{1F916} AI VIP \u89C6\u89D2" : finVip ? "\u{1F4B9} \u8D22\u7ECF VIP \u89C6\u89D2" : "\u{1F193} \u514D\u8D39\u7528\u6237\u89C6\u89D2\uFF08\u53EF\u89C1\u906E\u853D\u4E0E\u9650\u989D\uFF09";
  const text = `\u{1F6E0}\uFE0F <b>\u7BA1\u7406\u5458\u63A7\u5236\u53F0 &amp; \u8FD0\u8425\u770B\u677F</b>
<code>\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500</code>

\u{1F464} \u5F53\u524D\u6D4B\u8BD5\u89C6\u89D2\uFF1A<b>${viewLabel}</b>

\u{1F4CA} <b>\u771F\u5B9E\u5916\u90E8\u7528\u6237\u8FD0\u8425\u6570\u636E</b><i>\uFF08\u5DF2\u81EA\u52A8\u6392\u9664 ${adminIds.length} \u4E2A\u6D4B\u8BD5/\u7BA1\u7406\u53F7\uFF09</i>
\u2022 \u771F\u5B9E\u7528\u6237\u6570\uFF1A<code>${totalUsers}</code>  |  \u4ECA\u65E5\u771F\u5B9E\u7B7E\u5230\uFF1A<code>${todayCheckins}</code>
\u2022 AI VIP\uFF1A<code>${activeVips}</code>  |  \u8D22\u7ECF VIP\uFF1A<code>${activeFinVips}</code>
\u2022 \u8BED\u79CD\u5206\u5E03\uFF1A${langBreakdown}
\u2022 \u603B\u8D44\u8BAF\uFF1A<code>${totalArticles}</code>  |  \u8D22\u7ECF\u4E13\u5E93\uFF1A<code>${totalFinance}</code>
\u2022 \u6210\u4EA4\u8BA2\u5355\uFF1A<code>${paidOrders?.c || 0}</code>  |  \u7D2F\u8BA1\u6536\u5165\uFF1A<code>$${Number(paidOrders?.rev || 0).toFixed(2)} USDT</code>
\u2022 \u5F85\u652F\u4ED8\u8BA2\u5355\uFF1A<code>${pendingOrders}</code>

\u{1F4A1} <i>\u624B\u52A8\u8D60\u6743\uFF1A</i><code>/grantvip \u7528\u6237ID \u5929\u6570 [ai|finance|bundle]</code>`;
  await sendMessage(env, user.user_id, text, {
    reply_markup: {
      inline_keyboard: [
        [
          { text: "\u{1F525} \u5207\u5230\u53CC\u6599 VIP \u89C6\u89D2", callback_data: "admin:bundle:on" },
          { text: "\u{1F193} \u5207\u56DE\u514D\u8D39\u89C6\u89D2", callback_data: "admin:vip:off" }
        ],
        [
          { text: "\u{1F916} \u4EC5 AI VIP \u89C6\u89D2", callback_data: "admin:vip:on" },
          { text: "\u{1F4B9} \u4EC5\u8D22\u7ECF VIP \u89C6\u89D2", callback_data: "admin:fin:on" }
        ],
        [
          { text: "\u{1F48E} \u9884\u89C8\u4ED8\u8D39\u5899\u6DF1\u5EA6", callback_data: "admin:preview:premium" },
          { text: "\u{1F4B9} \u9884\u89C8\u8D22\u7ECF 5 \u7BC7", callback_data: "admin:preview:finance" }
        ],
        [
          { text: "\u{1F5E3}\uFE0F \u9884\u89C8\u5927V\u4E0E\u5DE5\u5177", callback_data: "admin:preview:extras" },
          { text: "\u26A1 \u9884\u89C8 VIP \u7126\u70B9", callback_data: "admin:preview:vipbrief" }
        ],
        [
          { text: "\u{1F4E1} \u624B\u52A8\u63A8\u8D22\u7ECF\u5230\u9891\u9053", callback_data: "admin:pushfinance" },
          { text: "\u{1F504} \u5237\u65B0\u8FD0\u8425\u770B\u677F", callback_data: "admin:stats" }
        ]
      ]
    }
  });
}
__name(sendAdminPanelDm, "sendAdminPanelDm");
async function handlePrivateMessage(env, msg) {
  const user = await upsertUser(env, msg.from);
  if (!user) return;
  const lang = user.lang || "en";
  const text = String(msg.text || "").trim();
  const kbAction = matchKeyboardAction(text);
  if (kbAction === "checkin") return handleCheckinAction(env, user);
  if (kbAction === "today") return sendTodayBriefingDm(env, user);
  if (kbAction === "finance") return sendFinanceBriefingDm(env, user);
  if (kbAction === "lib_ai") return sendArchiveLibraryDm(env, user, "ai", { page: 1, sort: "latest" });
  if (kbAction === "lib_fin") return sendArchiveLibraryDm(env, user, "finance", { page: 1, sort: "latest" });
  if (kbAction === "premium") return sendPremiumListDm(env, user);
  if (kbAction === "celebs") return sendCategoryExtrasDm(env, user, "celebrity");
  if (kbAction === "tools" || kbAction === "extras") return sendToolsRankDm(env, user);
  if (kbAction === "freebies") return sendPracticalCategoryDm(env, user, "freebies");
  if (kbAction === "vip") return sendVipMenuDm(env, user, getWorkerTrackMode(env) === "finance" ? "finance" : "bundle");
  if (kbAction === "lang") {
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false)
    });
    return;
  }
  if (text.startsWith("/start")) {
    const payload = text.split(/\s+/)[1] || "";
    if (payload.startsWith("finrt_")) {
      return openArticleForUser(env, user, payload.slice(6), { mode: isUserFinVip(user) ? "vip_fin_rt" : "free_fin" });
    }
    if (payload.startsWith("finvip_")) {
      return openArticleForUser(env, user, payload.slice(7), { mode: isUserFinVip(user) ? "vip_fin" : "free_fin", isVipLink: true });
    }
    if (payload.startsWith("fin_")) {
      return openArticleForUser(env, user, payload.slice(4), { mode: "free_fin" });
    }
    if (payload.startsWith("rt_")) {
      return openArticleForUser(env, user, payload.slice(3), { mode: isUserAiVip(user) ? "vip_ai" : "free" });
    }
    if (payload.startsWith("vip_")) {
      const target = payload.slice(4);
      if (target === "finance" || target === "bundle" || target === "ai") {
        return sendVipMenuDm(env, user, target);
      }
      return openArticleForUser(env, user, target, { mode: isUserAiVip(user) ? "vip_ai" : "free", isVipLink: true });
    }
    if (payload.startsWith("art_")) {
      return openArticleForUser(env, user, payload.slice(4));
    }
    if (payload === "checkin_fin") return handleCheckinAction(env, user, { targetTrack: "fin" });
    if (payload === "checkin_ai") return handleCheckinAction(env, user, { targetTrack: "ai" });
    if (payload === "checkin") return handleCheckinAction(env, user);
    if (payload === "today") return sendTodayBriefingDm(env, user);
    if (payload === "finance") return sendFinanceBriefingDm(env, user);
    if (payload === "lib_ai") return sendArchiveLibraryDm(env, user, "ai", { page: 1, sort: "latest" });
    if (payload === "lib_fin") return sendArchiveLibraryDm(env, user, "finance", { page: 1, sort: "latest" });
    if (payload === "vip") return sendVipMenuDm(env, user, "bundle");
    if (payload === "extras") return sendCategoryExtrasDm(env, user, "celebrity");
    if (payload === "freebies") return sendPracticalCategoryDm(env, user, "freebies");
    if (payload === "dnd") return sendDndSettingsDm(env, user);
    if (payload.startsWith("tr_")) {
      const trParsed = parseTranslateStartPayload(payload);
      if (trParsed) {
        if (trParsed.srcLang && lang !== trParsed.srcLang) {
          const mirrorTrack = trParsed.track === "fin" ? "finance" : "ai";
          const mirrorCol = mirrorTrack === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
          await setUserChannelMirror(env, user.user_id, mirrorTrack, true);
          user[mirrorCol] = 1;
          await setPendingArticle(env, user.user_id, null);
          const meta = getLangMeta(lang);
          return dispatchTranslatedBriefingDm(env, user, trParsed.track, {
            introText: `${t(lang, "channelTranslateReady", { langName: meta.nativeName })}
${t(lang, "mirrorAutoEnabledLine", { langName: meta.nativeName })}`,
            allowPreview: true,
            waveId: trParsed.waveId
          });
        }
        const pendingVal = trParsed.waveId ? `__tr_${trParsed.rawTrack}_${trParsed.waveId}__` : trParsed.track === "fin" ? "__tr_fin__" : "__tr_ai__";
        await setPendingArticle(env, user.user_id, pendingVal);
        await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
          reply_markup: buildLanguageInlineKeyboard(false)
        });
        return;
      }
    }
    if (payload === "lang") {
      await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
        reply_markup: buildLanguageInlineKeyboard(false)
      });
      return;
    }
    if (payload === "help") {
      await sendMessage(env, user.user_id, t(lang, "guideText"), {
        reply_markup: buildPersistentKeyboard(lang, getWorkerTrackMode(env))
      });
      return;
    }
    const botTrackMode = getWorkerTrackMode(env);
    const isFinBot = botTrackMode === "finance";
    await sendMessage(env, user.user_id, t(lang, isFinBot ? "welcomeFinDm" : "welcomeDm"), {
      reply_markup: buildPersistentKeyboard(lang, botTrackMode)
    });
    if (isFinBot ? isUserFinVip(user) || isUserAiVip(user) : isUserAnyVip(user)) {
      return isFinBot ? sendFinanceBriefingDm(env, user) : sendTodayBriefingDm(env, user);
    }
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (qState.checkedIn) {
      return isFinBot ? sendFinanceBriefingDm(env, user) : sendTodayBriefingDm(env, user);
    }
    return sendCheckinPointsGateDm(env, user, isFinBot ? "fin" : "ai");
  }
  if (text.startsWith("/checkin")) return handleCheckinAction(env, user, { targetTrack: getWorkerTrackMode(env) === "finance" ? "fin" : "" });
  if (text.startsWith("/finance") || text.startsWith("/macro")) return sendFinanceBriefingDm(env, user);
  if (text.startsWith("/today")) return sendTodayBriefingDm(env, user);
  if (text.startsWith("/vip") || text.startsWith("/status")) {
    return sendVipMenuDm(env, user, getWorkerTrackMode(env) === "finance" ? "finance" : "bundle");
  }
  if (text.startsWith("/dnd") || text.startsWith("/quiet")) {
    const mCustom = text.match(/(\d{1,2})(?::\d{2})?\s*[-–—~到至]\s*(\d{1,2})(?::\d{2})?/);
    if (mCustom) {
      const sh = parseInt(mCustom[1], 10);
      const eh = parseInt(mCustom[2], 10);
      if (sh >= 0 && sh <= 23 && eh >= 0 && eh <= 23) {
        await setUserDndSettings(env, user.user_id, { enabled: true, startHour: sh, endHour: eh });
        user.dnd_enabled = 1;
        user.dnd_start_hour = sh;
        user.dnd_end_hour = eh;
      }
    } else if (/\b(?:off|0|关|关闭)\b/i.test(text)) {
      await setUserDndSettings(env, user.user_id, { enabled: false });
      user.dnd_enabled = 0;
    }
    return sendDndSettingsDm(env, user);
  }
  if (text.startsWith("/lang")) {
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false)
    });
    return;
  }
  if (text.startsWith("/help") || text.startsWith("/guide")) {
    await sendMessage(env, user.user_id, t(lang, "guideText"), {
      reply_markup: buildPersistentKeyboard(lang)
    });
    return;
  }
  if (text.startsWith("/ai_lib") || text.startsWith("/library_ai")) {
    return sendArchiveLibraryDm(env, user, "ai", { page: 1, sort: "latest" });
  }
  if (text.startsWith("/fin_lib") || text.startsWith("/library_fin")) {
    return sendArchiveLibraryDm(env, user, "finance", { page: 1, sort: "latest" });
  }
  if (text.startsWith("/search_ai")) {
    const query = text.replace(/^\/search_ai\s*/i, "").trim();
    return handleSearchCommand(env, user, query, { track: "ai" });
  }
  if (text.startsWith("/search_fin")) {
    const query = text.replace(/^\/search_fin\s*/i, "").trim();
    return handleSearchCommand(env, user, query, { track: "finance" });
  }
  if (text.startsWith("/search")) {
    const query = text.replace(/^\/search\s*/i, "").trim();
    return handleSearchCommand(env, user, query);
  }
  if (isAdmin(env, user.user_id)) {
    if (text.startsWith("/adminstats") || text === "/admin") {
      return sendAdminPanelDm(env, user);
    }
    if (text.startsWith("/adminvip")) {
      const arg = (text.split(/\s+/)[1] || "").toLowerCase();
      const nowIso = (/* @__PURE__ */ new Date()).toISOString();
      const until = new Date(Date.now() + 365 * 86400 * 1e3).toISOString();
      if (arg === "on" || arg === "ai") {
        await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, nowIso, user.user_id).run();
        user.vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "fin" || arg === "finance") {
        await env.DB.prepare("UPDATE users SET fin_vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, nowIso, user.user_id).run();
        user.fin_vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "bundle") {
        await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, until, nowIso, user.user_id).run();
        user.vip_until = until;
        user.fin_vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "off") {
        await env.DB.prepare("UPDATE users SET vip_until = NULL, fin_vip_until = NULL, updated_at = ? WHERE user_id = ?").bind(nowIso, user.user_id).run();
        user.vip_until = null;
        user.fin_vip_until = null;
        return sendAdminPanelDm(env, user);
      }
      return sendAdminPanelDm(env, user);
    }
    if (text.startsWith("/grantvip")) {
      const parts = text.split(/\s+/);
      const targetId = parseInt(parts[1] || "", 10);
      const days = Math.max(1, parseInt(parts[2] || "30", 10) || 30);
      const track = normalizeProductLine(parts[3] || "ai");
      if (Number.isFinite(targetId) && targetId > 0) {
        const until = new Date(Date.now() + days * 86400 * 1e3).toISOString();
        const nowIso = (/* @__PURE__ */ new Date()).toISOString();
        if (track === "bundle") {
          await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, until, nowIso, targetId).run();
        } else if (track === "finance") {
          await env.DB.prepare("UPDATE users SET fin_vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, nowIso, targetId).run();
        } else {
          await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, nowIso, targetId).run();
        }
        await sendMessage(
          env,
          user.user_id,
          `\u2705 \u5DF2\u4E3A\u7528\u6237 <code>${targetId}</code> \u5F00\u901A <b>${days} \u5929</b>\u3010${track.toUpperCase()}\u3011VIP\uFF08\u81F3 ${until.slice(0, 16).replace("T", " ")} UTC\uFF09`
        );
      } else {
        await sendMessage(env, user.user_id, "\u7528\u6CD5\uFF1A<code>/grantvip \u7528\u6237ID \u5929\u6570 [ai|finance|bundle]</code>");
      }
      return;
    }
  }
  if (/^(0x)?[0-9a-fA-F]{64}$/.test(text)) {
    const res = await verifyManualTxHash(env, user.user_id, text);
    if (!res.ok) {
      await sendMessage(env, user.user_id, t(lang, "txVerifyFailed"));
    }
    return;
  }
  if (text && !text.startsWith("/") && (user.pending_article_id === "__search_ai__" || user.pending_article_id === "__search_fin__")) {
    const targetTrack = user.pending_article_id === "__search_fin__" ? "finance" : "ai";
    await setPendingArticle(env, user.user_id, null);
    return handleSearchCommand(env, user, text, { track: targetTrack });
  }
  await sendMessage(env, user.user_id, t(lang, "guideText"), {
    reply_markup: buildPersistentKeyboard(lang)
  });
}
__name(handlePrivateMessage, "handlePrivateMessage");
async function handleCallbackQuery(env, cb) {
  const user = await upsertUser(env, cb.from);
  if (!user) return;
  const lang = user.lang || "en";
  const data = String(cb.data || "");
  if (data === "noop") {
    return answerCallbackQuery(env, cb.id);
  }
  if (data.startsWith("admin:") && isAdmin(env, user.user_id)) {
    const nowIso = (/* @__PURE__ */ new Date()).toISOString();
    const until = new Date(Date.now() + 365 * 86400 * 1e3).toISOString();
    if (data === "admin:bundle:on") {
      await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, until, nowIso, user.user_id).run();
      user.vip_until = until;
      user.fin_vip_until = until;
      await answerCallbackQuery(env, cb.id, "\u2705 \u5DF2\u5207\u6362\u81F3\u53CC\u6599 VIP \u89C6\u89D2", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:vip:on") {
      await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = NULL, updated_at = ? WHERE user_id = ?").bind(until, nowIso, user.user_id).run();
      user.vip_until = until;
      user.fin_vip_until = null;
      await answerCallbackQuery(env, cb.id, "\u2705 \u5DF2\u5207\u6362\u81F3 AI VIP \u89C6\u89D2", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:fin:on") {
      await env.DB.prepare("UPDATE users SET vip_until = NULL, fin_vip_until = ?, updated_at = ? WHERE user_id = ?").bind(until, nowIso, user.user_id).run();
      user.vip_until = null;
      user.fin_vip_until = until;
      await answerCallbackQuery(env, cb.id, "\u2705 \u5DF2\u5207\u6362\u81F3\u8D22\u7ECF VIP \u89C6\u89D2", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:vip:off") {
      await env.DB.prepare("UPDATE users SET vip_until = NULL, fin_vip_until = NULL, updated_at = ? WHERE user_id = ?").bind(nowIso, user.user_id).run();
      user.vip_until = null;
      user.fin_vip_until = null;
      await answerCallbackQuery(env, cb.id, "\u2705 \u5DF2\u5207\u56DE\u514D\u8D39\u7528\u6237\u89C6\u89D2", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:stats") {
      await answerCallbackQuery(env, cb.id, "\u{1F504} \u5DF2\u5237\u65B0");
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:preview:premium") {
      await answerCallbackQuery(env, cb.id);
      return sendPremiumListDm(env, user);
    }
    if (data === "admin:preview:finance") {
      await answerCallbackQuery(env, cb.id);
      return sendFinanceBriefingDm(env, user);
    }
    if (data === "admin:pushfinance") {
      await answerCallbackQuery(env, cb.id, "\u{1F4E1} \u63A8\u9001\u4E2D...");
      const pRes = await pushFinanceScheduledDigest(env, "Global Market Briefing (Manual)");
      await sendMessage(env, user.user_id, `\u{1F4E1} \u8D22\u7ECF\u5B9A\u65F6\u63A8\u9001\u7ED3\u679C\uFF1A<code>${escapeHtml(JSON.stringify(pRes))}</code>`);
      return;
    }
    if (data === "admin:preview:extras") {
      await answerCallbackQuery(env, cb.id);
      return sendVipExtrasDm(env, user);
    }
    if (data === "admin:preview:vipbrief") {
      await answerCallbackQuery(env, cb.id, "\u26A1 \u751F\u6210\u4E2D...");
      const recentRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE category IN ('news', 'celebrity', 'tools', 'freebies', 'consumer_ai')
         ORDER BY is_premium DESC, published_at DESC
         LIMIT 60`
      ).all();
      const slice = curateVipBriefingSlice(recentRes.results || []);
      const card = await buildVipBriefingCard(env, slice, lang, {
        mode: "realtime",
        dndInfo: formatDndWindowLabel(user),
        isChannel: false
      });
      await sendMessage(env, user.user_id, card.text, {
        reply_markup: card.replyMarkup,
        protect_content: true
      });
      return;
    }
  }
  if (data.startsWith("unlock:")) {
    const artId = data.slice(7);
    const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?").bind(artId).first();
    if (!article) {
      await answerCallbackQuery(env, cb.id, "Not found");
      return;
    }
    if (!isCreditUnlockableCategory(article.category)) {
      await answerCallbackQuery(env, cb.id, "VIP only", true);
      return sendStrictVipFeatureNotice(env, user, article);
    }
    if (isUserVipForArticle(user, article)) {
      await answerCallbackQuery(env, cb.id, "\u{1F451} VIP Free");
      return deliverArticleContent(env, user, article);
    }
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn) {
      await answerCallbackQuery(env, cb.id, "\u{1F4C5} Check-in first");
      return openArticleForUser(env, user, artId);
    }
    const cost = getArticlePointCost(article, getQuotas(env));
    if (qState.readIds.has(article.id)) {
      const isZh2 = lang === "zh-hans" || lang === "zh-hant";
      await answerCallbackQuery(env, cb.id, isZh2 ? "\u2705 \u4ECA\u65E5\u5DF2\u89E3\u9501\uFF080 \u6263\u5206\uFF09" : "\u2705 Unlocked today (0 pts)", false);
      const rereadFooter = t(lang, "creditRereadFooter", {
        pointsLeft: qState.pointsLeft,
        dailyPoints: qState.dailyPoints
      });
      return deliverArticleContent(env, user, article, { creditFooterLine: rereadFooter });
    }
    if (qState.pointsLeft < cost) {
      const isZh2 = lang === "zh-hans" || lang === "zh-hant";
      await answerCallbackQuery(env, cb.id, isZh2 ? "\u26A0\uFE0F \u79EF\u5206\u4E0D\u8DB3" : "\u26A0\uFE0F Insufficient credits", true);
      return sendInsufficientCreditsNotice(env, user, article, cost, qState);
    }
    await recordArticleRead(env, user.user_id, article.id, Boolean(article.is_premium), article.category);
    const newPointsLeft = Math.max(0, qState.pointsLeft - cost);
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    await answerCallbackQuery(
      env,
      cb.id,
      isZh ? `\u2705 \u5DF2\u6263\u9664 -${cost} \u79EF\u5206 \xB7 \u5269\u4F59 ${newPointsLeft}/${qState.dailyPoints}` : `\u2705 Spent -${cost} pt(s) \xB7 ${newPointsLeft}/${qState.dailyPoints} left`,
      false
    );
    const locTitle = await getLocalizedArticle(env, article, lang, { titleOnly: true });
    if (cb.message?.chat?.id && cb.message?.message_id) {
      const receiptHtml = t(lang, "creditUnlockReceipt", {
        cost,
        pointsLeft: newPointsLeft,
        dailyPoints: qState.dailyPoints,
        title: escapeHtml(locTitle.title || article.title_en || article.title_zh || "")
      });
      await editMessageText(env, cb.message.chat.id, cb.message.message_id, receiptHtml);
    }
    const footerLine = t(lang, "creditArticleFooter", {
      cost,
      pointsLeft: newPointsLeft,
      dailyPoints: qState.dailyPoints
    });
    return deliverArticleContent(env, user, article, { creditFooterLine: footerLine });
  }
  if (data.startsWith("artpage:")) {
    const [, artId, pageStr] = data.split(":");
    const targetPage = Math.max(1, parseInt(pageStr || "1", 10) || 1);
    const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?").bind(artId).first();
    if (!article || !cb.message) {
      return answerCallbackQuery(env, cb.id);
    }
    if (!isCreditUnlockableCategory(article.category)) {
      if (!isUserAiVip(user) && !isFreeSampleItem(article)) {
        await answerCallbackQuery(env, cb.id, "VIP only", true);
        return sendStrictVipFeatureNotice(env, user, article);
      }
    } else if (!isUserVipForArticle(user, article)) {
      const qState = await getUserDailyQuotaState(env, user.user_id);
      if (!qState.readIds.has(article.id)) {
        const isZh = lang === "zh-hans" || lang === "zh-hant";
        await answerCallbackQuery(env, cb.id, isZh ? "\u8BF7\u5148\u6D88\u8D39\u79EF\u5206\u89E3\u9501\u6B63\u6587" : "Unlock with credits first", true);
        return openArticleForUser(env, user, article.id);
      }
    }
    const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
    const srcName = localizeSource(article.source, lang);
    const paginated = paginateArticleBody({
      rawBody: loc.body || loc.summary || "",
      lang,
      sourceName: srcName,
      page: targetPage
    });
    const playableVideos = extractArticlePlayableVideos(article);
    const firstMp4 = playableVideos.find((v) => v.type === "mp4");
    await answerCallbackQuery(env, cb.id, `\u{1F4C4} ${paginated.page} / ${paginated.totalPages}`);
    await editMessageText(env, cb.message.chat.id, cb.message.message_id, paginated.html, {
      reply_markup: buildArticleActionKeyboard(article, lang, paginated.page, paginated.totalPages, {
        extraVideoLinks: playableVideos.filter((v) => !firstMp4 || v.url !== firstMp4.url)
      })
    });
    return;
  }
  if (data.startsWith("xfeed:")) {
    const parts = data.split(":");
    const idx = parseInt(parts[1] || "0", 10) || 0;
    const showOrig = parts[2] === "orig";
    await answerCallbackQuery(env, cb.id);
    return sendXFeedCardDm(env, user, idx, { showOriginalEn: showOrig });
  }
  if (data.startsWith("xart:")) {
    const parts = data.split(":");
    const artId = parts[1] || "";
    const showOrig = parts[2] === "orig";
    const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?").bind(artId).first();
    if (!article) {
      return answerCallbackQuery(env, cb.id, "Not found");
    }
    if (!isUserVip(user)) {
      await answerCallbackQuery(env, cb.id, "VIP only", true);
      return sendStrictVipFeatureNotice(env, user, article);
    }
    await answerCallbackQuery(env, cb.id);
    return sendSingleXArticleDm(env, user, article, { showOriginalEn: showOrig, editMsg: cb.message || null });
  }
  if (data === "extras:tools") {
    await answerCallbackQuery(env, cb.id);
    return sendToolsRankDm(env, user);
  }
  if (data === "extras:freebies" || data === "extras:consumer_ai") {
    await answerCallbackQuery(env, cb.id);
    return sendPracticalCategoryDm(env, user, data.slice(7));
  }
  if (data === "extras:playbooks" || data === "extras:prompts") {
    await answerCallbackQuery(env, cb.id);
    return sendPracticalCategoryDm(env, user, "freebies");
  }
  if (data === "extras:celebrity") {
    await answerCallbackQuery(env, cb.id);
    return sendCategoryExtrasDm(env, user, "celebrity");
  }
  if (data.startsWith("art:")) {
    await answerCallbackQuery(env, cb.id);
    return openArticleForUser(env, user, data.slice(4));
  }
  if (data === "checkin" || data === "checkin:ai" || data === "checkin:fin") {
    await answerCallbackQuery(env, cb.id);
    const targetTrack = data === "checkin:fin" ? "fin" : data === "checkin:ai" ? "ai" : "";
    return handleCheckinAction(env, user, { targetTrack });
  }
  if (data.startsWith("checkinw:")) {
    const waveId = data.slice(9).replace(/[^A-Za-z0-9]/g, "");
    await answerCallbackQuery(env, cb.id, "\u2705 +10");
    const { alreadyCheckedIn, streak } = await performDailyCheckin(env, user.user_id);
    const q = await getUserDailyQuotaState(env, user.user_id);
    const quotasNow = getQuotas(env);
    const dynFinLeft = Math.max(0, Math.floor(q.pointsLeft / (quotasNow.costFinance || 2)));
    const summaryMsg = t(lang, alreadyCheckedIn ? "checkinAlready" : "checkinSuccess", {
      streak,
      dailyPoints: q.dailyPoints,
      pointsLeft: q.pointsLeft,
      premLeft: q.premLeft,
      premMax: q.premMax,
      stdLeft: q.stdLeft,
      stdMax: q.stdMax,
      finLeft: dynFinLeft,
      finMax: q.finMax,
      readCount: q.readIds.size
    });
    return sendChannelWaveTranslatedDm(env, user, waveId, {
      fallbackTrack: getWorkerTrackMode(env) === "finance" ? "fin" : "ai",
      introText: summaryMsg,
      allowPreview: true
    });
  }
  if (data.startsWith("mirror:toggle:")) {
    const [, , trackKey, rawWaveId] = data.split(":");
    const targetTrack = trackKey === "fin" ? "finance" : "ai";
    const col = targetTrack === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
    const nextEnabled = !isUserChannelMirrorEnabled(user, targetTrack);
    await setUserChannelMirror(env, user.user_id, targetTrack, nextEnabled);
    user[col] = nextEnabled ? 1 : 0;
    await answerCallbackQuery(env, cb.id, t(lang, nextEnabled ? "mirrorToggleNoticeOn" : "mirrorToggleNoticeOff"), false);
    const waveId = String(rawWaveId || "").replace(/[^A-Za-z0-9]/g, "");
    if (cb.message && waveId) {
      const wave = await getChannelWaveSnapshot(env, waveId);
      if (wave) {
        const isTrackVip = targetTrack === "finance" ? isUserFinVip(user) : isUserAiVip(user);
        const qState = isTrackVip ? null : await getUserDailyQuotaState(env, user.user_id);
        const newMarkup = buildWaveReplyMarkup(env, user, wave, {
          needCheckinAction: Boolean(qState && !qState.checkedIn)
        });
        await editMessageReplyMarkup(env, cb.message.chat.id, cb.message.message_id, newMarkup);
      }
    }
    return;
  }
  if (data === "today" || data === "today:ai") {
    await answerCallbackQuery(env, cb.id);
    return sendTodayBriefingDm(env, user);
  }
  if (data === "today:finance") {
    await answerCallbackQuery(env, cb.id);
    return sendFinanceBriefingDm(env, user);
  }
  if (data === "menu:vip") {
    await answerCallbackQuery(env, cb.id);
    return sendVipMenuDm(env, user, getWorkerTrackMode(env) === "finance" ? "finance" : "bundle");
  }
  if (data.startsWith("vip:track:")) {
    const track = normalizeProductLine(data.slice(10));
    await answerCallbackQuery(env, cb.id);
    return sendVipMenuDm(env, user, track, cb.message || null);
  }
  if (data === "menu:lang" || data === "menu:lang:ai" || data === "menu:lang:fin") {
    await answerCallbackQuery(env, cb.id);
    if (data === "menu:lang:fin" || data === "menu:lang:ai") {
      await setPendingArticle(env, user.user_id, data === "menu:lang:fin" ? "__tr_fin__" : "__tr_ai__");
    }
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false)
    });
    return;
  }
  if (data.startsWith("menu:langw:")) {
    const waveId = data.slice(11).replace(/[^A-Za-z0-9]/g, "");
    await answerCallbackQuery(env, cb.id);
    const wave = waveId ? await getChannelWaveSnapshot(env, waveId) : null;
    const rawTrack = wave?.track === "fin" ? "fin" : wave?.track === "flash" ? "flash" : "ai";
    const pendingVal = waveId ? `__tr_${rawTrack}_${waveId}__` : rawTrack === "fin" ? "__tr_fin__" : "__tr_ai__";
    await setPendingArticle(env, user.user_id, pendingVal);
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false)
    });
    return;
  }
  if (data.startsWith("lib:")) {
    const [, trackCode, pageStr, sortMode] = data.split(":");
    const targetTrack = trackCode === "fin" || trackCode === "finance" ? "finance" : "ai";
    const targetPage = Math.max(1, parseInt(pageStr || "1", 10) || 1);
    const targetSort = sortMode === "score" ? "score" : "latest";
    await answerCallbackQuery(env, cb.id);
    return sendArchiveLibraryDm(env, user, targetTrack, {
      page: targetPage,
      sort: targetSort,
      editMsg: cb.message && !cb.message.photo ? cb.message : null
    });
  }
  if (data === "libsearch:ai" || data === "libsearch:fin") {
    await answerCallbackQuery(env, cb.id);
    return promptLibrarySearchDm(env, user, data === "libsearch:fin" ? "finance" : "ai");
  }
  if (data === "libsearch:cancel") {
    await setPendingArticle(env, user.user_id, null);
    await answerCallbackQuery(env, cb.id, "\u2705");
    if (cb.message) {
      await editMessageText(env, cb.message.chat.id, cb.message.message_id, "\u{1F44C} \u5DF2\u53D6\u6D88\u68C0\u7D22\u3002", {
        reply_markup: {
          inline_keyboard: [
            [
              { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
              { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" }
            ]
          ]
        }
      });
    }
    return;
  }
  if (data === "menu:search") {
    await answerCallbackQuery(env, cb.id);
    return handleSearchCommand(env, user, "");
  }
  if (data.startsWith("langart:")) {
    const artId = data.slice(8);
    await setPendingArticle(env, user.user_id, artId);
    await answerCallbackQuery(env, cb.id);
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false)
    });
    return;
  }
  if (data.startsWith("lang:") || data.startsWith("glang:")) {
    const isGroup = data.startsWith("glang:");
    const newLang = data.split(":")[1] || "en";
    await setUserLanguage(env, user.user_id, newLang);
    user.lang = newLang;
    const meta = getLangMeta(newLang);
    await answerCallbackQuery(env, cb.id, `\u2705 ${meta.nativeName}`, false);
    if (!isGroup) {
      const kbTrackMode = getWorkerTrackMode(env);
      const isFinBot = kbTrackMode === "finance";
      await sendMessage(
        env,
        user.user_id,
        t(newLang, "langUpdated", { langName: meta.label }),
        { reply_markup: buildPersistentKeyboard(newLang, kbTrackMode) }
      );
      if (user.pending_article_id) {
        const targetId = user.pending_article_id;
        await setPendingArticle(env, user.user_id, null);
        const trMeta = resolvePendingTranslationMeta(targetId);
        if (trMeta) {
          const mirrorTrack = trMeta.track === "fin" ? "finance" : "ai";
          const mirrorCol = mirrorTrack === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
          const enableMirror = newLang !== "en";
          await setUserChannelMirror(env, user.user_id, mirrorTrack, enableMirror);
          user[mirrorCol] = enableMirror ? 1 : 0;
          const introText = enableMirror ? `${t(newLang, "channelTranslateReady", { langName: meta.nativeName })}
${t(newLang, "mirrorAutoEnabledLine", { langName: meta.nativeName })}` : "";
          return dispatchTranslatedBriefingDm(env, user, trMeta.track, {
            introText,
            allowPreview: true,
            waveId: trMeta.waveId
          });
        }
        if (!String(targetId).startsWith("__")) {
          return openArticleForUser(env, user, targetId);
        }
      }
      if (isUserAnyVip(user)) {
        return isFinBot ? sendFinanceBriefingDm(env, user) : sendTodayBriefingDm(env, user);
      }
      const qState = await getUserDailyQuotaState(env, user.user_id);
      if (qState.checkedIn) {
        return isFinBot ? sendFinanceBriefingDm(env, user) : sendTodayBriefingDm(env, user);
      }
      return sendCheckinPointsGateDm(env, user, isFinBot ? "fin" : "ai");
    }
    return;
  }
  if (data.startsWith("plan:")) {
    const parts = data.split(":");
    const track = parts.length >= 3 ? normalizeProductLine(parts[1]) : "ai";
    const planCode = parts.length >= 3 ? parts[2] : parts[1];
    const foundingSold = await getFoundingSoldCount(env);
    const { plans } = getPricingPlans(env, foundingSold, track);
    const plan = plans[planCode];
    if (!plan) return answerCallbackQuery(env, cb.id, "Invalid plan");
    await answerCallbackQuery(env, cb.id);
    const trackTitle = t(lang, track === "bundle" ? "trackBundleName" : track === "finance" ? "trackFinName" : "trackAiName");
    const planLabel = `${trackTitle} \xB7 ${plan.days} Days`;
    await sendMessage(
      env,
      user.user_id,
      t(lang, "chooseNetworkTitle", { planLabel, price: plan.price }),
      {
        reply_markup: {
          inline_keyboard: [
            [{ text: "\u26A1 Base \u2014 USDC (<$0.01 fee \xB7 Recommended)", callback_data: `pay:${track}:${planCode}:base_usdc` }],
            [{ text: "\u26A1 Base \u2014 USDT (<$0.01 fee)", callback_data: `pay:${track}:${planCode}:base_usdt` }],
            [{ text: "\u{1F48E} TRON \u2014 USDT (TRC20)", callback_data: `pay:${track}:${planCode}:trc20` }],
            [{ text: t(lang, "btnBackToday"), callback_data: `vip:track:${track}` }]
          ]
        }
      }
    );
    return;
  }
  if (data.startsWith("pay:")) {
    const parts = data.split(":");
    const track = parts.length >= 4 ? normalizeProductLine(parts[1]) : "ai";
    const planCode = parts.length >= 4 ? parts[2] : parts[1];
    const network = parts.length >= 4 ? parts[3] : parts[2];
    await answerCallbackQuery(env, cb.id);
    const created = await createVipOrder(env, user.user_id, planCode, network, track);
    if (created.error === "wallet_not_configured") {
      await sendMessage(env, user.user_id, t(lang, "walletNotConfigured"));
      return;
    }
    const trackTitle = t(lang, track === "bundle" ? "trackBundleName" : track === "finance" ? "trackFinName" : "trackAiName");
    const planLabel = `${trackTitle} \xB7 ${created.plan.days} Days`;
    const msgText = t(lang, "orderCreated", {
      orderId: created.orderId,
      planLabel,
      days: created.plan.days,
      networkLabel: created.tokenInfo.networkLabel,
      address: created.payAddress,
      payAmount: created.payAmount,
      symbol: created.tokenInfo.symbol
    });
    await sendMessage(env, user.user_id, msgText, {
      reply_markup: {
        inline_keyboard: [
          [{ text: t(lang, "btnPaidCheck"), callback_data: `verify:${created.orderId}` }],
          [
            { text: t(lang, "btnSubmitTx"), callback_data: `txprompt:${created.orderId}` },
            { text: t(lang, "btnCancelOrder"), callback_data: `cancel:${created.orderId}` }
          ]
        ]
      }
    });
    return;
  }
  if (data.startsWith("verify:")) {
    const orderId = data.slice(7);
    await answerCallbackQuery(env, cb.id, "\u23F3 Checking blockchain...", false);
    await verifyPendingOrders(env);
    const order = await env.DB.prepare("SELECT * FROM orders WHERE order_id = ?").bind(orderId).first();
    if (order && order.status === "pending") {
      const tokenInfo = TOKEN_CONTRACTS[order.network] || { symbol: "USDT" };
      await sendMessage(
        env,
        user.user_id,
        t(lang, "orderStillPending", { payAmount: order.pay_amount, symbol: tokenInfo.symbol })
      );
    }
    return;
  }
  if (data.startsWith("txprompt:")) {
    await answerCallbackQuery(env, cb.id);
    await sendMessage(env, user.user_id, t(lang, "askTxHashPrompt"));
    return;
  }
  if (data.startsWith("cancel:")) {
    const orderId = data.slice(7);
    await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE order_id = ? AND user_id = ?").bind(orderId, user.user_id).run();
    await answerCallbackQuery(env, cb.id);
    await sendMessage(env, user.user_id, t(lang, "orderCancelled"));
    return;
  }
  if (data === "vip:invite") {
    if (!isUserVip(user)) {
      await answerCallbackQuery(env, cb.id, "VIP only", true);
      await sendVipMenuDm(env, user);
      return;
    }
    if (!env.TG_VIP_CHAT_ID) {
      await answerCallbackQuery(env, cb.id, "VIP group not enabled yet", true);
      return;
    }
    const invite = await createSingleUseInviteLink(
      env,
      env.TG_VIP_CHAT_ID,
      `VIP_${user.user_id}_${Date.now().toString(36)}`
    );
    if (invite?.ok && invite.result?.invite_link) {
      await answerCallbackQuery(env, cb.id, "\u2705");
      const isZh = lang === "zh-hans" || lang === "zh-hant";
      await sendMessage(
        env,
        user.user_id,
        isZh ? `\u{1F510} <b>VIP \u4E13\u5C5E\u79C1\u5BC6\u9891\u9053\u901A\u9053</b>

\u5DF2\u4E3A\u60A8\u751F\u6210\u4E00\u6B21\u6027\u4E13\u5C5E\u5BA1\u6279\u94FE\u63A5\uFF08\u70B9\u51FB\u540E\u7CFB\u7EDF\u5C06\u5728 1 \u79D2\u5185\u81EA\u52A8\u6821\u9A8C\u60A8\u7684 VIP \u8EAB\u4EFD\u5E76\u653E\u884C\uFF0C\u8F6C\u53D1\u7ED9\u975E\u4F1A\u5458\u65E0\u6548\uFF09\uFF1A` : `\u{1F510} <b>Private VIP Channel Access</b>

Your single-use approval link is ready (auto-approved for active VIPs; non-VIP requests are automatically declined):`,
        {
          reply_markup: {
            inline_keyboard: [[{ text: t(lang, "btnJoinVipGroup"), url: invite.result.invite_link }]]
          }
        }
      );
    } else {
      await answerCallbackQuery(env, cb.id, "Failed to create invite link (check Bot admin rights)", true);
    }
    return;
  }
  if (data === "menu:dnd") {
    await answerCallbackQuery(env, cb.id);
    return sendDndSettingsDm(env, user);
  }
  if (data === "dnd:noop") {
    return answerCallbackQuery(env, cb.id, "\u70B9\u51FB\u4E24\u4FA7 \u2796 / \u2795 \u81EA\u7531\u5FAE\u8C03\u5C0F\u65F6\uFF0C\u6216\u53D1 /dnd 22-8");
  }
  if (data === "dnd:toggle") {
    const cur = formatDndWindowLabel(user);
    const nextEnabled = !cur.enabled;
    await setUserDndSettings(env, user.user_id, { enabled: nextEnabled });
    user.dnd_enabled = nextEnabled ? 1 : 0;
    await answerCallbackQuery(env, cb.id, nextEnabled ? `\u{1F319} \u5DF2\u5F00\u542F ${cur.range}` : "\u{1F514} \u5DF2\u5173\u95ED\u514D\u6253\u6270");
    return sendDndSettingsDm(env, user, cb.message || null);
  }
  if (data.startsWith("dnd:adj:")) {
    const [, , which, deltaStr] = data.split(":");
    const delta = parseInt(deltaStr, 10) || 0;
    const cur = formatDndWindowLabel(user);
    const nextStart = which === "start" ? (cur.startHour + delta + 24) % 24 : cur.startHour;
    const nextEnd = which === "end" ? (cur.endHour + delta + 24) % 24 : cur.endHour;
    await setUserDndSettings(env, user.user_id, {
      enabled: true,
      startHour: nextStart,
      endHour: nextEnd
    });
    user.dnd_enabled = 1;
    user.dnd_start_hour = nextStart;
    user.dnd_end_hour = nextEnd;
    await answerCallbackQuery(
      env,
      cb.id,
      `\u{1F319} ${String(nextStart).padStart(2, "0")}:00\u2013${String(nextEnd).padStart(2, "0")}:00`
    );
    return sendDndSettingsDm(env, user, cb.message || null);
  }
  if (data.startsWith("dnd:preset:")) {
    const [, , enStr, stStr, endStr] = data.split(":");
    const enabled = enStr === "1";
    const startHour = parseInt(stStr, 10);
    const endHour = parseInt(endStr, 10);
    await setUserDndSettings(env, user.user_id, { enabled, startHour, endHour });
    user.dnd_enabled = enabled ? 1 : 0;
    user.dnd_start_hour = startHour;
    user.dnd_end_hour = endHour;
    await answerCallbackQuery(env, cb.id, enabled ? `\u{1F319} ${String(startHour).padStart(2, "0")}:00\u2013${String(endHour).padStart(2, "0")}:00` : "\u{1F514} 24/7");
    return sendDndSettingsDm(env, user, cb.message || null);
  }
  if (data.startsWith("dnd:tz:")) {
    const tzOffset = parseInt(data.slice(7), 10);
    if (Number.isFinite(tzOffset) && tzOffset >= -12 && tzOffset <= 14) {
      await setUserDndSettings(env, user.user_id, { tzOffset });
      user.tz_offset = tzOffset;
      await answerCallbackQuery(env, cb.id, tzOffset >= 0 ? `UTC+${tzOffset}` : `UTC${tzOffset}`);
      return sendDndSettingsDm(env, user, cb.message || null);
    }
    return answerCallbackQuery(env, cb.id);
  }
  if (data === "toggle_rt") {
    const nextVal = user.realtime_enabled ? 0 : 1;
    await env.DB.prepare("UPDATE users SET realtime_enabled = ?, updated_at = ? WHERE user_id = ?").bind(nextVal, (/* @__PURE__ */ new Date()).toISOString(), user.user_id).run();
    user.realtime_enabled = nextVal;
    await answerCallbackQuery(env, cb.id, nextVal ? "\u{1F514} ON" : "\u{1F515} OFF", false);
    await sendMessage(env, user.user_id, t(lang, "realtimeToggled", { state: nextVal ? "ON" : "OFF" }));
    return;
  }
  await answerCallbackQuery(env, cb.id);
}
__name(handleCallbackQuery, "handleCallbackQuery");
async function handleChatJoinRequest(env, joinReq) {
  const chatId = joinReq.chat?.id;
  const user = await upsertUser(env, joinReq.from);
  if (!user || !chatId) return;
  if (String(chatId) === String(env.TG_VIP_CHAT_ID || "")) {
    if (isUserVip(user)) {
      await approveJoinRequest(env, chatId, user.user_id);
    } else {
      await declineJoinRequest(env, chatId, user.user_id);
      await sendVipMenuDm(env, user);
    }
  }
}
__name(handleChatJoinRequest, "handleChatJoinRequest");
async function handleTelegramUpdate(env, update) {
  if (!update) return;
  if (update.chat_join_request) {
    return handleChatJoinRequest(env, update.chat_join_request);
  }
  if (update.callback_query) {
    return handleCallbackQuery(env, update.callback_query);
  }
  if (update.channel_post) {
    const post = update.channel_post;
    const text = String(post.text || "").trim();
    if (/^\/chatid(?:@\w+)?\b/i.test(text) && post.chat?.id) {
      const title = escapeHtml(post.chat?.title || "Channel");
      await sendMessage(
        env,
        post.chat.id,
        `\u{1F194} <b>\u9891\u9053 ID \u4FE1\u606F\uFF08Channel\uFF09</b>
\u2022 \u9891\u9053\u540D\u79F0\uFF1A<b>${title}</b>
\u2022 Chat ID\uFF1A<code>${post.chat.id}</code>

\u{1F4A1} <i>\u8BF7\u590D\u5236\u4E0A\u65B9\u6570\u5B57 ID\uFF08\u542B\u8D1F\u53F7\uFF09\uFF0C\u5728\u7EC8\u7AEF\u8FD0\u884C</i> <code>npx wrangler secret put TG_VIP_CHAT_ID</code> <i>\u7C98\u8D34\u540E\uFF0C\u5220\u6389\u8FD9\u4E24\u6761\u6D4B\u8BD5\u6D88\u606F\u5373\u53EF\u3002</i>`
      );
      return;
    }
    if (/^\/pinpanel(?:@\w+)?\b/i.test(text) && post.chat?.id) {
      await publishPinnedGroupPanel(env, post.chat.id);
      return;
    }
    if (/^\/pushdigest(?:@\w+)?\b/i.test(text) && post.chat?.id) {
      await pushPublicScheduledDigest(env, "Live AI Briefing");
      return;
    }
    if (/^\/pushfinance(?:@\w+)?\b/i.test(text) && post.chat?.id) {
      await pushFinanceScheduledDigest(env, "Global Market Briefing");
      return;
    }
    if (/^\/pushflash(?:@\w+)?\b/i.test(text) && post.chat?.id) {
      const latestRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE category IN ('news', 'celebrity', 'tools', 'freebies', 'consumer_ai')
           AND COALESCE(pushed_public, 0) = 0
         ORDER BY is_premium DESC, published_at DESC
         LIMIT 40`
      ).all();
      await pushPublicRealtimeFlash(env, latestRes.results || []);
      return;
    }
    return;
  }
  if (update.message) {
    const chatType = update.message.chat?.type;
    if (chatType === "private") {
      return handlePrivateMessage(env, update.message);
    }
    if (chatType === "group" || chatType === "supergroup") {
      return handleGroupMessage(env, update.message);
    }
  }
}
__name(handleTelegramUpdate, "handleTelegramUpdate");

// src/cron.js
async function processVipExpirations(env) {
  await ensureDualTrackSchema(env);
  const trackMode = getWorkerTrackMode(env);
  const isFinWorker = trackMode === "finance";
  const stateKey = isFinWorker ? "last_fin_expiry_check_date" : "last_expiry_check_date";
  const today = getUtcDateStr();
  const lastRun = await getSystemState(env, stateKey, "");
  if (lastRun === today) return { skipped: true, trackMode };
  const now = /* @__PURE__ */ new Date();
  const nowIso = now.toISOString();
  const in3DaysIso = new Date(now.getTime() + 3 * 86400 * 1e3).toISOString();
  const col = isFinWorker ? "fin_vip_until" : "vip_until";
  const soonRes = await env.DB.prepare(
    `SELECT user_id, lang, ${col} AS exp_ts, last_reminded_day FROM users
     WHERE ${col} IS NOT NULL AND ${col} > ? AND ${col} <= ?`
  ).bind(nowIso, in3DaysIso).all();
  let reminded = 0;
  for (const u of soonRes.results || []) {
    const nearest = u.exp_ts;
    if (!nearest) continue;
    const daysLeft = Math.max(1, Math.ceil((new Date(nearest).getTime() - now.getTime()) / 864e5));
    if ((daysLeft === 3 || daysLeft === 1) && u.last_reminded_day !== today) {
      const lang = u.lang || "en";
      await sendMessage(
        env,
        u.user_id,
        t(lang, "vipExpiringSoon", {
          daysLeft,
          vipUntil: String(nearest).slice(0, 16).replace("T", " ")
        }),
        {
          reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: isFinWorker ? "vip:track:finance" : "menu:vip" }]] }
        }
      );
      await env.DB.prepare("UPDATE users SET last_reminded_day = ? WHERE user_id = ?").bind(today, u.user_id).run();
      reminded += 1;
    }
  }
  const expiredRes = await env.DB.prepare(
    `SELECT user_id, lang, ${col} AS exp_ts FROM users
     WHERE ${col} IS NOT NULL AND ${col} <= ?`
  ).bind(nowIso).all();
  let removed = 0;
  for (const u of expiredRes.results || []) {
    if (env.TG_VIP_CHAT_ID) {
      await kickWithoutPermanentBan(env, env.TG_VIP_CHAT_ID, u.user_id);
    }
    const lang = u.lang || "en";
    await sendMessage(env, u.user_id, t(lang, "vipExpiredNotice"), {
      reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: isFinWorker ? "vip:track:finance" : "menu:vip" }]] }
    });
    await env.DB.prepare(
      `UPDATE users SET ${col} = NULL, updated_at = ? WHERE user_id = ?`
    ).bind(nowIso, u.user_id).run();
    removed += 1;
  }
  await setSystemState(env, stateKey, today);
  return { reminded, removed, trackMode };
}
__name(processVipExpirations, "processVipExpirations");
function pickDigestLangForSlot(_hmStr, defaultLang = "en") {
  return defaultLang || "en";
}
__name(pickDigestLangForSlot, "pickDigestLangForSlot");
var FINANCE_SLOT_PROFILES = {
  "00:35": { lang: "en", label: "Asia Open & US Overnight" },
  "07:35": { lang: "en", label: "London Open & Europe Macro" },
  "13:35": { lang: "en", label: "US 08:30 ET Macro & Pre-Market" },
  "19:00": { lang: "en", label: "Fed / FOMC & US Afternoon" },
  "22:45": { lang: "en", label: "Wall St Close & Flows" }
};
function pickFinanceProfileForSlot(hmStr, defaultLang = "en") {
  const prof = FINANCE_SLOT_PROFILES[hmStr];
  if (prof) return { lang: defaultLang || prof.lang || "en", label: prof.label };
  return { lang: defaultLang || "en", label: "Global Market Briefing" };
}
__name(pickFinanceProfileForSlot, "pickFinanceProfileForSlot");
function _parseHmMins(hmStr) {
  const [h, m] = String(hmStr || "").split(":").map((n) => parseInt(n, 10));
  if (!Number.isInteger(h) || !Number.isInteger(m)) return -1;
  return h * 60 + m;
}
__name(_parseHmMins, "_parseHmMins");
async function maybePushScheduledDigest(env, now = /* @__PURE__ */ new Date()) {
  const slots = String(env.DIGEST_UTC_SLOTS || "00:30,03:00,06:00,12:30,17:30").split(",").map((s) => s.trim()).filter(Boolean);
  const hh = String(now.getUTCHours()).padStart(2, "0");
  const mm = String(now.getUTCMinutes()).padStart(2, "0");
  const currentHm = `${hh}:${mm}`;
  if (!slots.includes(currentHm)) return { skipped: true };
  const slotKey = `${getUtcDateStr(now)}_${currentHm}`;
  const lastSlot = await getSystemState(env, "last_digest_slot", "");
  if (lastSlot === slotKey) return { skipped: true };
  const slotLang = pickDigestLangForSlot(currentHm, env.DEFAULT_LANG || "en");
  const res = await pushPublicScheduledDigest(env, `${getUtcDateStr(now)} \xB7 ${currentHm} UTC`, slotLang);
  if (res?.ok) {
    await setSystemState(env, "last_digest_slot", slotKey);
  }
  return res;
}
__name(maybePushScheduledDigest, "maybePushScheduledDigest");
async function maybePushFinanceDigest(env, now = /* @__PURE__ */ new Date()) {
  const slots = String(env.FINANCE_UTC_SLOTS || "00:35,07:35,13:35,19:00,22:45").split(",").map((s) => s.trim()).filter(Boolean);
  const curMins = now.getUTCHours() * 60 + now.getUTCMinutes();
  const matchedSlot = slots.find((s) => {
    const target = _parseHmMins(s);
    return target >= 0 && curMins >= target && curMins <= target + 3;
  });
  if (!matchedSlot) return { skipped: true };
  const slotKey = `${getUtcDateStr(now)}_${matchedSlot}`;
  const lastSlot = await getSystemState(env, "last_finance_digest_slot", "");
  if (lastSlot === slotKey) return { skipped: true };
  const profile = pickFinanceProfileForSlot(matchedSlot, env.DEFAULT_LANG || "en");
  const res = await pushFinanceScheduledDigest(
    env,
    `${profile.label} \xB7 ${matchedSlot} UTC`,
    profile.lang
  );
  if (res?.ok) {
    await setSystemState(env, "last_finance_digest_slot", slotKey);
  }
  return res;
}
__name(maybePushFinanceDigest, "maybePushFinanceDigest");
async function executeFinanceWaveTrigger(env, { skipRealtime = false, pushFinanceDigest = false, slotLabel = "Global Market Briefing" } = {}) {
  let finVipPush = { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0 };
  let financeBreaking = null;
  let financeDigestRes = null;
  if (!skipRealtime) {
    const since3h = new Date(Date.now() - 3 * 3600 * 1e3).toISOString();
    const finVipWaveRes = await env.DB.prepare(
      `SELECT * FROM articles
       WHERE pushed_vip = 0 AND synced_at >= ? AND category = 'finance'
       ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
       LIMIT 60`
    ).bind(since3h).all();
    const finVipWave = finVipWaveRes.results || [];
    if (finVipWave.length) {
      finVipPush = await pushFinanceVipAlerts(env, finVipWave);
    }
    if (!pushFinanceDigest) {
      const since6h = new Date(Date.now() - 6 * 3600 * 1e3).toISOString();
      const finWaveRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
         ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
         LIMIT 30`
      ).bind(since6h).all();
      const finWave = finWaveRes.results || [];
      if (finWave.length) {
        financeBreaking = await pushFinanceBreakingFlash(env, finWave, {
          excludeMirrorUserIds: finVipPush?.sentUserIds || []
        });
      }
    }
  }
  if (pushFinanceDigest) {
    financeDigestRes = await pushFinanceScheduledDigest(env, slotLabel);
  }
  return { finVipPush, financeBreaking, financeDigestRes };
}
__name(executeFinanceWaveTrigger, "executeFinanceWaveTrigger");
async function maybeConsumePendingFinanceTrigger(env) {
  if (getWorkerTrackMode(env) !== "finance" || !env?.DB) return { skipped: true };
  try {
    const raw = await getSystemState(env, "pending_finance_trigger", "");
    if (!raw || raw[0] !== "{") return { skipped: true };
    const parsed = JSON.parse(raw);
    await setSystemState(env, "pending_finance_trigger", "");
    return executeFinanceWaveTrigger(env, {
      skipRealtime: Boolean(parsed?.skipRealtime),
      pushFinanceDigest: Boolean(parsed?.pushDigest),
      slotLabel: String(parsed?.slotLabel || "Global Market Briefing")
    });
  } catch {
    return { skipped: true };
  }
}
__name(maybeConsumePendingFinanceTrigger, "maybeConsumePendingFinanceTrigger");
async function maybeAutoSyncBranding(env, now = /* @__PURE__ */ new Date()) {
  const tag = String(env?.AUTO_BRANDING_TAG || "").trim();
  if (!tag || !env?.TG_BOT_TOKEN || !env?.TG_PUBLIC_CHAT_ID || !env?.DB) return { skipped: true };
  const trackMode = getWorkerTrackMode(env);
  const stateKey = `branding_tag_${trackMode}`;
  const done = await getSystemState(env, stateKey, "");
  if (done === tag) return { skipped: true };
  if (done === `${tag}:pending_admin` && (now instanceof Date ? now : /* @__PURE__ */ new Date()).getUTCMinutes() % 2 !== 0) {
    return { skipped: true, waitingAdmin: true };
  }
  await setSystemState(env, stateKey, tag);
  try {
    const cmdRes = await registerLocalizedBotCommands(env);
    const menuRes = await registerBotMenuButton(env);
    const brandRes = await applyChannelAndBotBranding(env, getChannelProfile(env));
    const pinRes = await publishPinnedGroupPanel(env, env.TG_PUBLIC_CHAT_ID, { editExisting: true });
    const needsAdmin = Number(brandRes?.chatTitle?.error_code) === 403 || Number(pinRes?.error_code) === 403;
    if (needsAdmin) {
      await setSystemState(env, stateKey, `${tag}:pending_admin`);
    }
    await setSystemState(
      env,
      `branding_last_result_${trackMode}`,
      JSON.stringify({ tag, at: (/* @__PURE__ */ new Date()).toISOString(), needsAdmin, cmdCount: cmdRes.length, menuRes, brandRes, pinRes }).slice(0, 1500)
    );
    return { ok: !needsAdmin, needsAdmin, tag, brandRes, pinRes };
  } catch (err) {
    return { ok: false, error: err?.message || String(err) };
  }
}
__name(maybeAutoSyncBranding, "maybeAutoSyncBranding");
async function runScheduledTasks(env, now = /* @__PURE__ */ new Date()) {
  const trackMode = getWorkerTrackMode(env);
  const brandingStats = await maybeAutoSyncBranding(env, now);
  const financeHandoffStats = await maybeConsumePendingFinanceTrigger(env);
  const paymentStats = await verifyPendingOrders(env);
  const digestStats = trackMode === "ai" ? await maybePushScheduledDigest(env, now) : { skipped: true, trackMode };
  const financeDigestStats = trackMode === "finance" ? await maybePushFinanceDigest(env, now) : { skipped: true, trackMode };
  const morningStats = await pushVipMorningCatchup(env, now);
  let expiryStats = { skipped: true };
  if (now.getUTCHours() === 1 && now.getUTCMinutes() < 5) {
    expiryStats = await processVipExpirations(env);
  }
  return {
    trackMode,
    brandingStats,
    financeHandoffStats,
    paymentStats,
    digestStats,
    financeDigestStats,
    morningStats,
    expiryStats
  };
}
__name(runScheduledTasks, "runScheduledTasks");

// src/reader_page.js
var READER_HTML = [
  "<!DOCTYPE html>",
  '<html lang="en">',
  "<head>",
  '  <meta charset="utf-8" />',
  '  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0, viewport-fit=cover" />',
  '  <meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex" />',
  "  <title>Telegram Reading Hall</title>",
  '  <script src="https://telegram.org/js/telegram-web-app.js"><\/script>',
  "  <style>",
  "    :root {",
  "      --bg: #ffffff; --bg-elev: #f6f7f9; --bg-quote: #f2f5fb;",
  "      --text: #14171a; --text-soft: #4a5568; --muted: #6e7781;",
  "      --border: rgba(15, 23, 42, 0.09);",
  "      --accent: #2563eb; --accent-soft: rgba(37, 99, 235, 0.12);",
  "      --gold: #d97706; --gold-soft: rgba(217, 119, 6, 0.14);",
  "      --fin-accent: #0f766e; --fin-soft: rgba(15, 118, 110, 0.12);",
  "      --ok: #16a34a; --ok-soft: rgba(22, 163, 74, 0.12);",
  "      --reader-font-size: 17px;",
  "      --safe-top: env(safe-area-inset-top, 0px); --safe-bottom: env(safe-area-inset-bottom, 0px);",
  "    }",
  '    html[data-theme="dark"] {',
  "      --bg: #0f1419; --bg-elev: #171f27; --bg-quote: #182332;",
  "      --text: #f0f4f8; --text-soft: #cfd9e2; --muted: #8b98a5;",
  "      --border: rgba(240, 244, 248, 0.11);",
  "      --accent: #60a5fa; --accent-soft: rgba(96, 165, 250, 0.16);",
  "      --gold: #fbbf24; --gold-soft: rgba(251, 191, 36, 0.16);",
  "      --fin-accent: #2dd4bf; --fin-soft: rgba(45, 212, 191, 0.15);",
  "      --ok: #4ade80; --ok-soft: rgba(74, 222, 128, 0.15);",
  "    }",
  "    * { box-sizing: border-box; }",
  '    html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; line-height: 1.65; }',
  "    body { padding-bottom: calc(84px + var(--safe-bottom)); }",
  "    .topbar { position: sticky; top: 0; z-index: 40; background: color-mix(in srgb, var(--bg) 92%, transparent); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px); border-bottom: 1px solid var(--border); padding-top: var(--safe-top); }",
  "    .topbar-inner { max-width: 720px; margin: 0 auto; padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 6px; }",
  "    .topbar-left { display: flex; align-items: center; gap: 6px; min-width: 0; }",
  "    .icon-btn { appearance: none; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); border-radius: 10px; height: 33px; padding: 0 9px; font-size: 12.5px; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 4px; white-space: nowrap; }",
  "    .icon-btn:active { transform: scale(0.96); }",
  "    .track-pill { display: inline-flex; align-items: center; font-size: 11.5px; font-weight: 800; padding: 4px 9px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }",
  "    .track-pill.fin { background: var(--fin-soft); color: var(--fin-accent); }",
  "    .topbar-right { display: flex; align-items: center; gap: 5px; flex-shrink: 0; }",
  "    .quota-chip { appearance: none; border: 0; font-size: 12px; font-weight: 700; padding: 5px 10px; border-radius: 999px; background: var(--gold-soft); color: var(--gold); white-space: nowrap; cursor: pointer; }",
  "    .quota-chip.cta { background: linear-gradient(135deg, #2563eb, #1d4ed8); color: #fff; }",
  "    .progress-rail { height: 2px; width: 100%; background: transparent; overflow: hidden; }",
  "    .progress-bar { height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent), #06b6d4); transition: width 0.08s linear; }",
  "    .progress-bar.fin { background: linear-gradient(90deg, var(--fin-accent), var(--gold)); }",
  "    .reader-wrap { max-width: 720px; margin: 0 auto; padding: 14px 14px 24px; }",
  "    /* Hall tabs & controls */",
  "    .hall-tabs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-bottom: 12px; }",
  "    .hall-tab { appearance: none; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text-soft); border-radius: 11px; padding: 8px 4px; font-size: 12px; font-weight: 700; cursor: pointer; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }",
  "    .hall-tab.active { background: var(--accent); color: #fff; border-color: transparent; }",
  "    .hall-tab.active.fin { background: var(--fin-accent); color: #fff; }",
  "    .hall-toolbar { display: flex; gap: 7px; margin-bottom: 12px; }",
  "    .hall-search { flex: 1; min-width: 0; height: 36px; border-radius: 10px; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); padding: 0 11px; font-size: 13.5px; outline: none; }",
  "    .hall-list { display: flex; flex-direction: column; gap: 10px; }",
  "    .hall-card { display: flex; gap: 11px; align-items: stretch; padding: 12px; border-radius: 14px; background: var(--bg-elev); border: 1px solid var(--border); cursor: pointer; transition: transform 0.1s ease; }",
  "    .hall-card:active { transform: scale(0.99); }",
  "    .hall-card-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }",
  "    .hall-card-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11.5px; color: var(--muted); }",
  "    .hall-card-title { font-size: 15px; font-weight: 700; line-height: 1.42; color: var(--text); word-break: break-word; }",
  "    .hall-card-title.redacted { color: var(--muted); font-weight: 600; }",
  "    .hall-thumb { width: 68px; height: 68px; border-radius: 10px; object-fit: cover; flex-shrink: 0; background: var(--bg); }",
  "    .status-pill { padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700; }",
  "    .status-pill.ok { background: var(--ok-soft); color: var(--ok); }",
  "    .status-pill.cost { background: var(--gold-soft); color: var(--gold); }",
  "    .status-pill.vip { background: var(--accent-soft); color: var(--accent); }",
  "    .hall-pager { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 14px; }",
  "    .empty-msg { padding: 28px 16px; text-align: center; color: var(--muted); font-size: 14px; background: var(--bg-elev); border-radius: 14px; }",
  "    /* Skeleton */",
  "    .skel { border-radius: 10px; background: linear-gradient(90deg, var(--bg-elev) 25%, var(--border) 50%, var(--bg-elev) 75%); background-size: 200% 100%; animation: shimmer 1.2s infinite linear; }",
  "    @keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }",
  "    .skel-card { height: 84px; width: 100%; border-radius: 14px; margin-bottom: 10px; }",
  "    /* Article Detail */",
  "    .meta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); margin-bottom: 10px; }",
  "    .badge-chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 6px; font-size: 12px; font-weight: 700; background: var(--bg-elev); color: var(--text); border: 1px solid var(--border); }",
  "    .badge-chip.score { background: var(--gold-soft); color: var(--gold); border-color: transparent; }",
  "    .article-title { font-size: clamp(21px, 5vw, 28px); line-height: 1.32; font-weight: 800; margin: 0 0 14px; color: var(--text); word-break: break-word; }",
  "    .x-author-card { display: flex; padding: 12px 14px; background: var(--bg-elev); border: 1px solid var(--border); border-radius: 14px; margin-bottom: 16px; }",
  "    .x-author-main { display: flex; align-items: center; gap: 10px; }",
  "    .x-avatar { width: 40px; height: 40px; border-radius: 50%; background: linear-gradient(135deg, var(--accent), #0ea5e9); color: #fff; font-weight: 800; font-size: 16px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }",
  "    .x-name { font-weight: 700; font-size: 15px; line-height: 1.25; } .x-handle { font-size: 13px; color: var(--muted); }",
  "    .x-stats { display: flex; flex-wrap: wrap; gap: 12px; font-size: 12.5px; color: var(--muted); margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border); }",
  "    .media-box { margin: 14px 0 18px; border-radius: 14px; overflow: hidden; background: var(--bg-elev); border: 1px solid var(--border); }",
  "    .media-box img { display: block; width: 100%; max-height: 460px; object-fit: cover; cursor: zoom-in; }",
  "    .video-box { margin: 14px 0 18px; border-radius: 14px; overflow: hidden; background: #000; border: 1px solid var(--border); }",
  "    .video-box video { display: block; width: 100%; max-height: 440px; background: #000; }",
  "    .embed-frame { position: relative; width: 100%; padding-top: 56.25%; background: #000; } .embed-frame iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }",
  "    .takeaways-card { background: var(--bg-quote); border-left: 4px solid var(--accent); border-radius: 0 12px 12px 0; padding: 14px 16px; margin: 16px 0 22px; }",
  "    .takeaways-card.fin { border-left-color: var(--fin-accent); }",
  "    .takeaways-title { font-size: 13px; font-weight: 800; letter-spacing: 0.04em; color: var(--accent); margin-bottom: 8px; }",
  "    .takeaways-card.fin .takeaways-title { color: var(--fin-accent); }",
  "    .takeaways-list { margin: 0; padding-left: 20px; } .takeaways-list li { margin-bottom: 7px; font-size: calc(var(--reader-font-size) - 1.5px); line-height: 1.55; color: var(--text-soft); }",
  "    .article-body { font-size: var(--reader-font-size); line-height: 1.78; color: var(--text); word-break: break-word; }",
  "    .article-body p { margin: 0 0 18px; }",
  "    .article-body p.lead-para { font-weight: 500; border-left: 3px solid var(--accent); padding-left: 13px; }",
  "    .article-body p.lead-para.fin { border-left-color: var(--fin-accent); }",
  "    .article-body p.subhead-para { font-weight: 700; font-size: calc(var(--reader-font-size) + 2px); margin-top: 24px; margin-bottom: 10px; }",
  "    .gallery-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin: 20px 0; }",
  "    .gallery-grid .media-box { margin: 0; } .gallery-grid .media-box img { max-height: 280px; }",
  "    .gate-card { margin: 18px 0; padding: 20px 18px; border-radius: 16px; background: var(--bg-elev); border: 1px solid var(--border); }",
  "    .gate-badge { display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; background: var(--gold-soft); color: var(--gold); margin-bottom: 10px; }",
  "    .gate-title { font-size: 19px; font-weight: 800; margin: 0 0 8px; line-height: 1.35; }",
  "    .gate-desc { font-size: 14.5px; color: var(--text-soft); margin: 0 0 18px; line-height: 1.6; }",
  "    .btn-stack { display: flex; flex-direction: column; gap: 10px; }",
  "    .btn-primary { appearance: none; width: 100%; border: 0; border-radius: 12px; padding: 13px 16px; font-size: 15px; font-weight: 700; cursor: pointer; color: #fff; background: linear-gradient(135deg, #2563eb, #1d4ed8); display: inline-flex; align-items: center; justify-content: center; gap: 8px; }",
  "    .btn-primary.fin { background: linear-gradient(135deg, #0f766e, #0d9488); }",
  "    .btn-primary.gold { background: linear-gradient(135deg, #d97706, #b45309); }",
  "    .btn-secondary { appearance: none; width: 100%; border: 1px solid var(--border); background: var(--bg); color: var(--text); border-radius: 12px; padding: 12px 16px; font-size: 14.5px; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }",
  "    .btn-primary:disabled, .btn-secondary:disabled { opacity: 0.6; cursor: wait; }",
  "    .bottom-dock { position: fixed; left: 0; right: 0; bottom: 0; z-index: 35; background: color-mix(in srgb, var(--bg) 92%, transparent); backdrop-filter: blur(14px); border-top: 1px solid var(--border); padding: 10px 14px calc(10px + var(--safe-bottom)); }",
  "    .dock-inner { max-width: 720px; margin: 0 auto; display: flex; gap: 8px; }",
  "    .dock-btn { flex: 1; border-radius: 11px; padding: 10px; font-size: 13.5px; font-weight: 700; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 5px; white-space: nowrap; }",
  "    .dock-btn.primary { background: var(--accent); color: #fff; border-color: transparent; }",
  "    .dock-btn.fin-primary { background: var(--fin-accent); color: #fff; border-color: transparent; }",
  "    .modal-backdrop { position: fixed; inset: 0; z-index: 90; background: rgba(0, 0, 0, 0.56); display: none; align-items: flex-end; justify-content: center; padding: 14px; }",
  "    .modal-backdrop.open { display: flex; }",
  "    .modal-sheet { width: 100%; max-width: 560px; max-height: 78vh; overflow-y: auto; background: var(--bg); color: var(--text); border-radius: 18px; padding: 18px 16px calc(18px + var(--safe-bottom)); border: 1px solid var(--border); }",
  "    .modal-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; } .modal-title { font-size: 16px; font-weight: 800; }",
  "    .lang-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }",
  "    .lang-option { border: 1px solid var(--border); background: var(--bg-elev); color: var(--text); border-radius: 11px; padding: 10px 12px; font-size: 13.5px; font-weight: 600; text-align: left; cursor: pointer; }",
  "    .lang-option.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }",
  "    .lightbox { position: fixed; inset: 0; z-index: 100; background: rgba(0, 0, 0, 0.92); display: none; align-items: center; justify-content: center; padding: 16px; }",
  "    .lightbox.open { display: flex; } .lightbox img { max-width: 100%; max-height: 92vh; border-radius: 8px; object-fit: contain; }",
  "    .hidden { display: none !important; }",
  "    .toast { position: fixed; top: calc(58px + var(--safe-top)); left: 50%; transform: translateX(-50%); z-index: 95; background: rgba(15, 23, 42, 0.92); color: #fff; font-size: 13px; font-weight: 600; padding: 8px 14px; border-radius: 999px; opacity: 0; pointer-events: none; transition: opacity 0.2s ease; }",
  "    .toast.show { opacity: 1; }",
  "  </style>",
  "</head>",
  "<body>",
  '  <header class="topbar">',
  '    <div class="topbar-inner">',
  '      <div class="topbar-left">',
  '        <button id="btn-nav-left" class="icon-btn" type="button" aria-label="Navigation">&larr; <span id="lbl-nav-left">Close</span></button>',
  '        <span id="track-pill" class="track-pill">READING HALL</span>',
  "      </div>",
  '      <div class="topbar-right">',
  '        <button id="quota-chip" class="quota-chip hidden" type="button"></button>',
  '        <button id="btn-font-dec" class="icon-btn" type="button">A-</button>',
  '        <button id="btn-font-inc" class="icon-btn" type="button">A+</button>',
  '        <button id="btn-theme" class="icon-btn" type="button">&#9680;</button>',
  '        <button id="btn-lang" class="icon-btn" type="button">&#127760;</button>',
  "      </div>",
  "    </div>",
  '    <div class="progress-rail"><div id="progress-bar" class="progress-bar"></div></div>',
  "  </header>",
  '  <main id="reader-root" class="reader-wrap">',
  '    <div id="skeleton-view"><div class="skel skel-card"></div><div class="skel skel-card"></div><div class="skel skel-card"></div><div class="skel skel-card"></div></div>',
  '    <section id="hall-view" class="hidden">',
  '      <div class="hall-tabs" id="hall-tabs"></div>',
  '      <div class="hall-toolbar" id="hall-toolbar">',
  '        <input id="hall-search-input" class="hall-search" type="search" placeholder="Search keyword..." />',
  '        <button id="hall-search-btn" class="icon-btn" type="button">&#128269;</button>',
  '        <button id="hall-sort-btn" class="icon-btn" type="button">Latest</button>',
  "      </div>",
  '      <div id="hall-list" class="hall-list"></div>',
  '      <div id="hall-pager" class="hall-pager hidden"></div>',
  "    </section>",
  '    <article id="article-view" class="hidden"></article>',
  '    <section id="gate-view" class="hidden"></section>',
  "  </main>",
  '  <footer id="bottom-dock" class="bottom-dock hidden"><div class="dock-inner" id="dock-actions"></div></footer>',
  '  <div id="lang-modal" class="modal-backdrop" role="dialog" aria-modal="true"><div class="modal-sheet"><div class="modal-header"><div id="lbl-lang-modal-title" class="modal-title">Switch Language (15)</div><button id="btn-close-lang" class="icon-btn" type="button">&times;</button></div><div id="lang-grid" class="lang-grid"></div></div></div>',
  '  <div id="lightbox" class="lightbox" role="dialog" aria-modal="true"><img id="lightbox-img" alt="Zoomed visual" /></div>',
  '  <div id="toast" class="toast"></div>',
  '  <script src="/reader.js?v=3"><\/script>',
  "</body>",
  "</html>"
].join("\n");
var READER_JS = String.raw`(function () {
  "use strict";

  var UI_I18N = {
    en: {
      close: "Close",
      backHall: "Hall",
      hallTitle: "READING HALL",
      aiTrack: "AI TECH RADAR",
      finTrack: "MACRO FINANCE",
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
      vipPill: "VIP",
      vipBadge: "VIP",
      checkinHeader: "📅 +10 pts",
      creditsChip: "🎫 {left}/{max}",
      takeaways: "Key Takeaways & 5W1H",
      returnHallBtn: "← Back to Hall",
      returnBtn: "Close to Telegram",
      needCheckinTitle: "Daily Check-in (+{daily} Free Credits)",
      needCheckinDesc: "Claim today's {daily} free credits to unlock AI reports (1-2 pts) and Macro Finance reports (2 pts). Same-day re-reads cost 0 pts.",
      checkinBtn: "Claim +{daily} Credits Now",
      confirmSpendTitle: "Unlock Full Report for {cost} Credits?",
      confirmSpendDesc: "Current balance: {left}/{max} pts. After unlock: {after} pts. Same-day re-reads are free (0 pts).",
      unlockBtn: "Unlock & Read (-{cost} pts)",
      vipUpgradeBtn: "Unlock Unlimited VIP (USDT)",
      bundleBtn: "30% OFF AI + Finance Dual",
      insufficientTitle: "Not Enough Daily Credits ({left}/{max} left)",
      insufficientDesc: "This report requires {cost} credits. Reset at 00:00 UTC daily, or upgrade to VIP for unlimited reading.",
      vipOnlyTitle: "VIP Exclusive Intelligence",
      vipOnlyDesc: "Silicon Valley X leader archives and 24h surging tool rankings are VIP exclusives (#1 daily sample is free).",
      freeSampleBtn: "View Daily Free Sample",
      openInTgTitle: "Open Inside Telegram",
      openInTgDesc: "For subscriber security, this Reading Hall opens directly inside your Telegram Bot menu.",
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
      backHall: "大厅",
      hallTitle: "双轨阅读大厅",
      aiTrack: "AI 前沿雷达",
      finTrack: "全球财经内参",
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
      vipPill: "👑 VIP",
      vipBadge: "VIP",
      checkinHeader: "📅 领10分",
      creditsChip: "🎫 {left}/{max}",
      takeaways: "5W1H 核心要点",
      returnHallBtn: "← 返回阅读大厅",
      returnBtn: "退出回电报",
      needCheckinTitle: "每日签到领 +{daily} 免费积分",
      needCheckinDesc: "每日零门槛领取 {daily} 积分，解锁付费财经报告（2分/篇）与前沿 AI 资讯（1-2分/篇）；当日复读同篇免费（0分）。",
      checkinBtn: "立即签到领取 +{daily} 积分",
      confirmSpendTitle: "确认消耗 {cost} 积分解锁全文？",
      confirmSpendDesc: "当前可用积分：{left}/{max} 分，解锁后剩余：{after} 分。同一自然日内重复阅读无需再扣分。",
      unlockBtn: "确认解锁并阅读 (-{cost} 分)",
      vipUpgradeBtn: "开通 VIP 免积分畅读 (USDT)",
      bundleBtn: "AI + 财经双料 7 折",
      insufficientTitle: "今日剩余积分不足（剩余 {left}/{max} 分）",
      insufficientDesc: "本文需要消耗 {cost} 积分。每日 00:00 UTC 自动重置积分，或开通 VIP 无限免积分畅读。",
      vipOnlyTitle: "VIP 会员专享栏目",
      vipOnlyDesc: "硅谷大 V 全量原声与 24h 工具榜属 VIP 专享栏目（每日仅第 1 条 / #10 为免费样板）。",
      freeSampleBtn: "查看今日免费样板",
      openInTgTitle: "请在电报机器人内打开",
      openInTgDesc: "为保护正版与会员权益，阅读大厅仅通过 Telegram 机器人左下角菜单鉴权打开。",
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
      backHall: "大廳",
      hallTitle: "雙軌閱讀大廳",
      aiTrack: "AI 前沿雷達",
      finTrack: "全球財經內參",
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
      vipPill: "👑 VIP",
      vipBadge: "VIP",
      checkinHeader: "📅 領10分",
      creditsChip: "🎫 {left}/{max}",
      takeaways: "5W1H 核心要點",
      returnHallBtn: "← 返回閱讀大廳",
      returnBtn: "退出回電報",
      needCheckinTitle: "每日簽到領 +{daily} 免費積分",
      needCheckinDesc: "每日領取 {daily} 積分，解鎖財經與 AI 報告；同日重讀免費。",
      checkinBtn: "立即簽到 +{daily} 積分",
      confirmSpendTitle: "確認消耗 {cost} 積分解鎖全文？",
      confirmSpendDesc: "剩餘 {left}/{max} 分，解鎖後剩餘 {after} 分。",
      unlockBtn: "確認解鎖 (-{cost} 分)",
      vipUpgradeBtn: "開通 VIP 無限暢讀 (USDT)",
      bundleBtn: "AI + 財經雙料 7 折",
      insufficientTitle: "今日積分不足（餘 {left}/{max} 分）",
      insufficientDesc: "每日 00:00 UTC 自動重置，或開通 VIP 暢讀。",
      vipOnlyTitle: "VIP 會員專享欄目",
      vipOnlyDesc: "矽谷大 V 與 24h 工具榜為 VIP 專享內容。",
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
      vipPill: "👑 VIP",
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
      vipPill: "👑 VIP",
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
      vipPill: "👑 VIP",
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
      vipPill: "👑 VIP",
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
    var isFin = state.view === "hall"
      ? state.tab === "finance"
      : Boolean((data && data.article && data.article.isFin) || (data && data.gate && data.gate.isFin) || botTrack === "finance");
    var trackPill = document.getElementById("track-pill");
    var progBar = document.getElementById("progress-bar");
    if (trackPill) {
      trackPill.textContent = state.view === "hall"
        ? getStr(state.lang, isFin ? "finTrack" : state.tab === "news" ? "aiTrack" : "hallTitle")
        : getStr(state.lang, isFin ? "finTrack" : "aiTrack");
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
      var tabDefs = [
        { id: "news", key: "tabNews" },
        { id: "finance", key: "tabFinance" },
        { id: "celebrity", key: "tabCeleb" },
        { id: "tools", key: "tabTools" }
      ];
      tabsEl.innerHTML = tabDefs.map(function (td) {
        var active = state.tab === td.id;
        var cls = "hall-tab" + (active ? (" active" + (td.id === "finance" ? " fin" : "")) : "");
        return '<button class="' + cls + '" data-tab="' + td.id + '" type="button">' + escapeHtml(getStr(state.lang, td.key)) + "</button>";
      }).join("");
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
          var statusPill = it.unlocked
            ? '<span class="status-pill ok">' + escapeHtml(it.alreadyRead ? getStr(state.lang, "rereadShort") : getStr(state.lang, "freeBadge")) + "</span>"
            : it.vipRequired
              ? '<span class="status-pill vip">' + escapeHtml(getStr(state.lang, "vipPill")) + "</span>"
              : '<span class="status-pill cost">' + escapeHtml(getStr(state.lang, "costBadge", { cost: it.cost || 1 })) + "</span>";
          var scoreTag = it.qualityScore > 0 ? "<span>⭐ " + Math.round(it.qualityScore) + "</span>" : "";
          var thumbUrl = safeHttpUrl(it.thumb);
          var thumbHtml = thumbUrl ? '<img class="hall-thumb" src="' + escapeHtml(thumbUrl) + '" alt="" loading="lazy" />' : "";
          return '<div class="hall-card" data-id="' + escapeHtml(it.id) + '">' +
            '<div class="hall-card-body">' +
              '<div class="hall-card-meta"><span>' + badgeIcon + " " + escapeHtml(it.sourceLocalized) + "</span>" + scoreTag + statusPill + "</div>" +
              '<div class="hall-card-title' + (it.redacted ? " redacted" : "") + '">' + escapeHtml(it.title) + "</div>" +
              (it.xStats ? '<div class="hall-card-meta">' + escapeHtml(it.xStats) + "</div>" : "") +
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
      var text = String(p || "").trim();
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
    var dateStr = String(a.publishedAt || "").replace("T", " ").slice(0, 16);

    var statusBadge = data.accessReason === "already_read_today"
      ? '<span class="badge-chip">♻️ ' + escapeHtml(getStr(state.lang, "rereadBadge")) + "</span>"
      : data.accessReason === "free_sample"
        ? '<span class="badge-chip">🎁 ' + escapeHtml(getStr(state.lang, "sampleBadge")) + "</span>"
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
      buttonsHtml = '<button id="gate-vip-btn" class="btn-primary gold" type="button">👑 ' + escapeHtml(getStr(state.lang, "vipUpgradeBtn")) + '</button><button id="gate-bundle-btn" class="btn-secondary" type="button">🔥 ' + escapeHtml(getStr(state.lang, "bundleBtn")) + "</button>";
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
    var bundleBtn = document.getElementById("gate-bundle-btn");
    if (bundleBtn && links.bundleUrl) bundleBtn.addEventListener("click", function () { openTelegramDeepLink(links.bundleUrl); });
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
function serveReaderHtml() {
  return new Response(READER_HTML, {
    status: 200,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "X-Robots-Tag": "noindex, nofollow, noarchive",
      "Cache-Control": "no-store, no-cache, must-revalidate"
    }
  });
}
__name(serveReaderHtml, "serveReaderHtml");
function serveReaderJs() {
  return new Response(READER_JS, {
    status: 200,
    headers: {
      "Content-Type": "application/javascript; charset=utf-8",
      "X-Robots-Tag": "noindex, nofollow, noarchive",
      "Cache-Control": "no-store, no-cache, must-revalidate"
    }
  });
}
__name(serveReaderJs, "serveReaderJs");

// src/webapp.js
var enc = new TextEncoder();
var ALLOWED_WEBAPP_ORIGIN_RE = /^https:\/\/[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev$|^http:\/\/(?:localhost|127\.0\.0\.1)(?::\d+)?$/i;
function buildWebAppCorsHeaders(request, fallbackOrigin = "") {
  const origin = String(request?.headers?.get("Origin") || "").trim();
  const reqOrigin = fallbackOrigin || (() => {
    try {
      return request?.url ? new URL(request.url).origin : "";
    } catch {
      return "";
    }
  })();
  const allowedOrigin = ALLOWED_WEBAPP_ORIGIN_RE.test(origin) ? origin : reqOrigin || "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev";
  return {
    "Access-Control-Allow-Origin": allowedOrigin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-Telegram-Init-Data",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin"
  };
}
__name(buildWebAppCorsHeaders, "buildWebAppCorsHeaders");
function webAppJson(request, body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store, no-cache, must-revalidate",
      ...buildWebAppCorsHeaders(request)
    }
  });
}
__name(webAppJson, "webAppJson");
function toHex(buffer) {
  return [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
__name(toHex, "toHex");
function timingSafeHexEqual(a, b) {
  const sa = String(a || "").toLowerCase();
  const sb = String(b || "").toLowerCase();
  if (!sa || sa.length !== sb.length || sa.length !== 64) return false;
  let diff = 0;
  for (let i = 0; i < sa.length; i += 1) {
    diff |= sa.charCodeAt(i) ^ sb.charCodeAt(i);
  }
  return diff === 0;
}
__name(timingSafeHexEqual, "timingSafeHexEqual");
async function hmacSha256Raw(keyBytes, message) {
  const key = await crypto.subtle.importKey(
    "raw",
    keyBytes,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  return crypto.subtle.sign("HMAC", key, enc.encode(message));
}
__name(hmacSha256Raw, "hmacSha256Raw");
async function validateTelegramWebAppInitData(initDataRaw, botToken, { maxAgeSeconds = 86400, nowSec = Math.floor(Date.now() / 1e3) } = {}) {
  const raw = String(initDataRaw || "").trim();
  const token = String(botToken || "").trim();
  if (!raw || !token) {
    return { ok: false, error: "Missing initData or bot token" };
  }
  const params = new URLSearchParams(raw);
  const hash = params.get("hash") || "";
  if (!/^[a-fA-F0-9]{64}$/.test(hash)) {
    return { ok: false, error: "Invalid initData hash format" };
  }
  const pairs = [];
  for (const [k, v] of params.entries()) {
    if (k !== "hash") pairs.push([k, v]);
  }
  pairs.sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
  const dataCheckString = pairs.map(([k, v]) => `${k}=${v}`).join("\n");
  const secretKeyBuf = await hmacSha256Raw(enc.encode("WebAppData"), token);
  const sigBuf = await hmacSha256Raw(new Uint8Array(secretKeyBuf), dataCheckString);
  const expectedHex = toHex(sigBuf);
  if (!timingSafeHexEqual(hash, expectedHex)) {
    return { ok: false, error: "Signature mismatch" };
  }
  const authDate = Number(params.get("auth_date") || 0);
  if (maxAgeSeconds > 0) {
    if (!Number.isFinite(authDate) || authDate <= 0) {
      return { ok: false, error: "Missing auth_date" };
    }
    if (nowSec - authDate > maxAgeSeconds) {
      return { ok: false, error: "initData expired; please reopen the reader from Telegram" };
    }
    if (authDate - nowSec > 300) {
      return { ok: false, error: "Invalid future auth_date" };
    }
  }
  let tgUser = null;
  try {
    tgUser = JSON.parse(params.get("user") || "null");
  } catch {
    tgUser = null;
  }
  if (!tgUser || !tgUser.id) {
    return { ok: false, error: "Missing user in initData" };
  }
  return {
    ok: true,
    user: tgUser,
    authDate,
    startParam: params.get("start_param") || ""
  };
}
__name(validateTelegramWebAppInitData, "validateTelegramWebAppInitData");
function parseReaderTarget({ articleId = "", startParam = "" } = {}) {
  const explicitId = String(articleId || "").trim().slice(0, 140);
  if (explicitId) {
    return { articleId: explicitId, mode: "direct", isVipLink: false, actionRedirect: "" };
  }
  const payload = String(startParam || "").trim();
  if (!payload) {
    return { articleId: "", mode: "", isVipLink: false, actionRedirect: "" };
  }
  if (payload.startsWith("finrt_")) {
    return { articleId: payload.slice(6).trim().slice(0, 140), mode: "fin_rt", isVipLink: false, actionRedirect: "" };
  }
  if (payload.startsWith("finvip_")) {
    const rest = payload.slice(7).trim().slice(0, 140);
    return { articleId: rest, mode: "fin_vip", isVipLink: true, actionRedirect: "" };
  }
  if (payload.startsWith("fin_")) {
    return { articleId: payload.slice(4).trim().slice(0, 140), mode: "fin", isVipLink: false, actionRedirect: "" };
  }
  if (payload.startsWith("rt_")) {
    return { articleId: payload.slice(3).trim().slice(0, 140), mode: "ai_rt", isVipLink: false, actionRedirect: "" };
  }
  if (payload.startsWith("vip_")) {
    const rest = payload.slice(4).trim().slice(0, 140);
    if (["finance", "bundle", "ai"].includes(rest)) {
      return { articleId: "", mode: "action", isVipLink: true, actionRedirect: payload };
    }
    return { articleId: rest, mode: "ai_vip", isVipLink: true, actionRedirect: "" };
  }
  if (payload.startsWith("art_")) {
    return { articleId: payload.slice(4).trim().slice(0, 140), mode: "art", isVipLink: false, actionRedirect: "" };
  }
  if (payload.startsWith("xf_")) {
    return { articleId: payload.slice(3).trim().slice(0, 140), mode: "xf", isVipLink: false, actionRedirect: "" };
  }
  if (/^(?:checkin|today|finance|lib_ai|lib_fin|vip|extras|freebies|dnd|tr_)/.test(payload)) {
    return { articleId: "", mode: "action", isVipLink: false, actionRedirect: payload };
  }
  return { articleId: payload.slice(0, 140), mode: "direct", isVipLink: false, actionRedirect: "" };
}
__name(parseReaderTarget, "parseReaderTarget");
function serializeQuota(qState, quotas) {
  const dynFinLeft = Math.max(0, Math.floor((qState.pointsLeft || 0) / (quotas.costFinance || 2)));
  return {
    today: qState.today,
    checkedIn: Boolean(qState.checkedIn),
    streak: Number(qState.streak || 0),
    dailyPoints: Number(qState.dailyPoints || 10),
    pointsEarned: Number(qState.pointsEarned || 0),
    pointsUsed: Number(qState.pointsUsed || 0),
    pointsLeft: Number(qState.pointsLeft || 0),
    finLeft: dynFinLeft,
    readCount: qState.readIds instanceof Set ? qState.readIds.size : 0,
    costStandard: quotas.costStandard || 1,
    costPremium: quotas.costPremium || 2,
    costFinance: quotas.costFinance || 2
  };
}
__name(serializeQuota, "serializeQuota");
function serializeVipState(user) {
  return {
    aiVip: isUserAiVip(user),
    finVip: isUserFinVip(user),
    vipUntil: user?.vip_until || null,
    finVipUntil: user?.fin_vip_until || null
  };
}
__name(serializeVipState, "serializeVipState");
async function isDailyCelebritySample(env, article) {
  if (!article || article.category !== "celebrity") return false;
  try {
    const res = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'celebrity' ORDER BY published_at DESC LIMIT 50"
    ).all();
    const ranked = rankCelebrityFeedArticles(res?.results || []);
    return Boolean(ranked.length && String(ranked[0].id) === String(article.id));
  } catch {
    return false;
  }
}
__name(isDailyCelebritySample, "isDailyCelebritySample");
async function resolveAccessState(env, user, article) {
  const quotas = getQuotas(env);
  const qState = await getUserDailyQuotaState(env, user.user_id);
  const vipAccess = isUserVipForArticle(user, article);
  const cat = String(article.category || "news");
  const isFin = cat === "finance";
  const creditUnlockable = isCreditUnlockableCategory(cat);
  const cost = getArticlePointCost(article, quotas);
  const alreadyReadToday = Boolean(qState.readIds && qState.readIds.has(String(article.id)));
  if (!creditUnlockable) {
    let freeSample = false;
    if (!vipAccess) {
      if (cat === "celebrity") {
        freeSample = await isDailyCelebritySample(env, article);
      } else {
        freeSample = isFreeSampleItem(article);
      }
    }
    if (vipAccess || freeSample) {
      return {
        unlocked: true,
        accessReason: vipAccess ? "vip" : "free_sample",
        gate: null,
        cost: 0,
        qState,
        quotas
      };
    }
    return {
      unlocked: false,
      accessReason: "",
      gate: {
        type: "vip_required",
        isFin,
        category: cat,
        cost: 0
      },
      cost: 0,
      qState,
      quotas
    };
  }
  if (vipAccess) {
    return { unlocked: true, accessReason: "vip", gate: null, cost: 0, qState, quotas };
  }
  if (alreadyReadToday) {
    return { unlocked: true, accessReason: "already_read_today", gate: null, cost: 0, qState, quotas };
  }
  if (!qState.checkedIn) {
    return {
      unlocked: false,
      accessReason: "",
      gate: {
        type: "need_checkin",
        isFin,
        category: cat,
        cost,
        dailyPoints: quotas.dailyPoints || 10
      },
      cost,
      qState,
      quotas
    };
  }
  if (qState.pointsLeft < cost) {
    return {
      unlocked: false,
      accessReason: "",
      gate: {
        type: "insufficient_credits",
        isFin,
        category: cat,
        cost,
        pointsLeft: qState.pointsLeft,
        dailyPoints: qState.dailyPoints
      },
      cost,
      qState,
      quotas
    };
  }
  return {
    unlocked: false,
    accessReason: "",
    gate: {
      type: "confirm_spend",
      isFin,
      category: cat,
      cost,
      pointsLeft: qState.pointsLeft,
      dailyPoints: qState.dailyPoints
    },
    cost,
    qState,
    quotas
  };
}
__name(resolveAccessState, "resolveAccessState");
function buildSafeReaderMediaUrl(env, rawUrl) {
  const s = String(rawUrl || "").trim();
  if (!s) return "";
  const cfg = getMiniAppConfig(env);
  const localMatch = s.match(
    /^(?:https?:\/\/(?:(?:www\.)?ainewsradar\.xyz|ai-radar-news\.web\.app|[a-z0-9-]+\.pages\.dev))?\/?(images\/[^\s?#]+)$/i
  );
  if (localMatch && localMatch[1]) {
    const rel = localMatch[1].replace(/^\/+/, "");
    if (!rel.includes("..") && /^images\/[A-Za-z0-9_\/.-]+\.(?:jpg|jpeg|png|webp|gif|svg)$/i.test(rel)) {
      return `${cfg.miniAppBase}/api/webapp/img?p=${encodeURIComponent(rel)}`;
    }
    return "";
  }
  if (/^https?:\/\//i.test(s) && !/ainewsradar\.xyz|ai-radar-news\.web\.app|pages\.dev/i.test(s)) {
    return s;
  }
  return "";
}
__name(buildSafeReaderMediaUrl, "buildSafeReaderMediaUrl");
async function handleWebAppImageProxy(request) {
  const url = new URL(request.url);
  const rel = String(url.searchParams.get("p") || "").trim().replace(/^\/+/, "");
  if (!rel || rel.includes("..") || !/^images\/[A-Za-z0-9_\/.-]+\.(?:jpg|jpeg|png|webp|gif|svg)$/i.test(rel)) {
    return new Response("Invalid image path", { status: 400 });
  }
  const candidates = [
    `https://cdn.jsdelivr.net/gh/AInextday-ctrl/ai-news-radar@main/public/${rel}`,
    `https://raw.githubusercontent.com/AInextday-ctrl/ai-news-radar/main/public/${rel}`
  ];
  for (const target of candidates) {
    try {
      const resp = await fetch(target, { headers: { Accept: "image/*" } });
      if (resp.ok) {
        const ct = resp.headers.get("Content-Type") || (rel.endsWith(".png") ? "image/png" : rel.endsWith(".webp") ? "image/webp" : "image/jpeg");
        return new Response(resp.body, {
          status: 200,
          headers: {
            "Content-Type": ct,
            "Cache-Control": "public, max-age=86400",
            "X-Robots-Tag": "noindex, nofollow, noarchive"
          }
        });
      }
    } catch {
    }
  }
  return new Response("Image not found", { status: 404 });
}
__name(handleWebAppImageProxy, "handleWebAppImageProxy");
async function buildUnlockedArticleDto(env, article, lang) {
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
  const cat = String(article.category || "news");
  const isFin = cat === "finance";
  const isCeleb = cat === "celebrity";
  const isTool = cat === "tools";
  const bodyRaw = String(loc?.body || loc?.summary || loc?.title || "").trim();
  const paragraphs = splitIntoAiryParagraphs(bodyRaw, lang);
  const coverImage = buildSafeReaderMediaUrl(env, article.cover_image);
  const inlineImages = parseJsonArray(article.inline_images).map((u) => buildSafeReaderMediaUrl(env, u)).filter((u) => u && u !== coverImage).slice(0, 10);
  const videos = extractArticlePlayableVideos(article).map((v) => ({
    ...v,
    url: /^https?:\/\//i.test(String(v.url || "")) && !/ainewsradar\.xyz|ai-radar-news\.web\.app|pages\.dev/i.test(v.url) ? v.url : buildSafeReaderMediaUrl(env, v.url)
  })).filter((v) => v.url);
  let xMeta = null;
  if (isCeleb) {
    xMeta = parseXArticleMeta(article);
    const xVid = buildSafeReaderMediaUrl(env, xMeta.video_url);
    if (xVid && !videos.some((v) => v.url === xVid)) {
      videos.unshift({ url: xVid, type: /\.mp4(?:\?|$)/i.test(xVid) ? "mp4" : "embed", title: "" });
    }
  }
  const toolMeta = isTool ? parseArticleToolMeta(article, 1) : null;
  return {
    id: String(article.id),
    category: cat,
    isFin,
    isPremium: Number(article.is_premium || 0) === 1,
    source: String(article.source || ""),
    sourceLocalized: localizeSource(article.source, lang),
    publishedAt: article.published_at || "",
    qualityScore: Number(article.quality_score || 0),
    qualityGrade: String(article.quality_grade || ""),
    title: String(loc?.title || article.title_en || article.title_zh || ""),
    summary: String(loc?.summary || ""),
    bullets: Array.isArray(loc?.bullets) ? loc.bullets.slice(0, 6) : [],
    paragraphs,
    coverImage,
    inlineImages,
    videos,
    xMeta,
    toolMeta
  };
}
__name(buildUnlockedArticleDto, "buildUnlockedArticleDto");
async function buildLockedPreviewDto(env, article, lang, { isVipLink = false } = {}) {
  const locTitleOnly = await getLocalizedArticle(env, article, lang, { titleOnly: true });
  const rawTitle = String(locTitleOnly?.title || article.title_en || article.title_zh || "");
  const cat = String(article.category || "news");
  const isStrictVip = !isCreditUnlockableCategory(cat);
  const redacted = isStrictVip || isVipLink;
  const safeTitle = redacted ? `${extractTeaserPrefix2(rawTitle, lang)}\u2026` : rawTitle || maskTitleForTeaser(article.source || "AI News", lang);
  return {
    id: String(article.id),
    category: cat,
    isFin: cat === "finance",
    isPremium: Number(article.is_premium || 0) === 1,
    source: String(article.source || ""),
    sourceLocalized: localizeSource(article.source, lang),
    publishedAt: article.published_at || "",
    qualityScore: Number(article.quality_score || 0),
    qualityGrade: String(article.quality_grade || ""),
    title: safeTitle,
    redacted
  };
}
__name(buildLockedPreviewDto, "buildLockedPreviewDto");
function buildBotDeepLinks(cfg, isFin) {
  const base = `https://t.me/${cfg.botUsername}`;
  return {
    botBase: base,
    vipUrl: `${base}?start=${isFin ? "vip_finance" : "vip"}`,
    bundleUrl: `${base}?start=vip_bundle`,
    libraryUrl: `${base}?start=${isFin ? "lib_fin" : "lib_ai"}`,
    briefingUrl: `${base}?start=${isFin ? "finance" : "today"}`,
    sampleCelebUrl: `${base}?start=extras`
  };
}
__name(buildBotDeepLinks, "buildBotDeepLinks");
function formatReaderPayloadBase(env, user, lang) {
  const cfg = getMiniAppConfig(env);
  const meta = getLangMeta(lang);
  return {
    track: cfg.track,
    botUsername: cfg.botUsername,
    lang,
    langNative: meta.nativeName,
    supportedLangs: SUPPORTED_LANGS.map((l) => ({ code: l.code, label: l.label, nativeName: l.nativeName })),
    vip: serializeVipState(user),
    tierNames: {
      standard: t(lang, "tierStandard"),
      premium: t(lang, "tierPremium"),
      finance: t(lang, "tierFinance")
    }
  };
}
__name(formatReaderPayloadBase, "formatReaderPayloadBase");
async function handleWebAppRequest(request, env) {
  const url = new URL(request.url);
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: buildWebAppCorsHeaders(request) });
  }
  if (request.method === "GET" && url.pathname === "/api/webapp/img") {
    return handleWebAppImageProxy(request);
  }
  if (request.method !== "POST") {
    return webAppJson(request, { ok: false, error: "Method Not Allowed" }, 405);
  }
  const body = await request.json().catch(() => null);
  const initDataRaw = String(body?.initData || request.headers.get("X-Telegram-Init-Data") || "").trim();
  const auth = await validateTelegramWebAppInitData(initDataRaw, env.TG_BOT_TOKEN);
  if (!auth.ok) {
    return webAppJson(request, { ok: false, error: auth.error || "Unauthorized" }, 401);
  }
  const user = await upsertUser(env, auth.user);
  if (!user) {
    return webAppJson(request, { ok: false, error: "Unable to resolve Telegram user" }, 401);
  }
  const cfg = getMiniAppConfig(env);
  if (url.pathname === "/api/webapp/lang") {
    const requestedLang = String(body?.lang || "").trim();
    const nextLang = requestedLang ? detectLanguage(requestedLang) : user.lang || "en";
    await setUserLanguage(env, user.user_id, nextLang);
    user.lang = nextLang;
    user.lang_manual = 1;
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam
    });
    if (!target.articleId) {
      const qState = await getUserDailyQuotaState(env, user.user_id);
      return webAppJson(request, {
        ok: true,
        ...formatReaderPayloadBase(env, user, nextLang),
        quota: serializeQuota(qState, getQuotas(env))
      });
    }
    return buildArticleResponse(request, env, user, nextLang, target, cfg);
  }
  const lang = user.lang || "en";
  if (url.pathname === "/api/webapp/checkin") {
    const checkinRes = await performDailyCheckin(env, user.user_id);
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam
    });
    if (target.articleId) {
      const respData = await buildArticlePayloadData(env, user, lang, target, cfg);
      if (respData.status === 200) {
        return webAppJson(request, {
          ...respData.payload,
          checkinResult: checkinRes
        });
      }
    }
    const qState = await getUserDailyQuotaState(env, user.user_id);
    return webAppJson(request, {
      ok: true,
      ...formatReaderPayloadBase(env, user, lang),
      checkinResult: checkinRes,
      quota: serializeQuota(qState, getQuotas(env)),
      botLinks: buildBotDeepLinks(cfg, getWorkerTrackMode(env) === "finance")
    });
  }
  if (url.pathname === "/api/webapp/unlock") {
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam
    });
    if (!target.articleId) {
      return webAppJson(request, { ok: false, error: "Missing articleId" }, 400);
    }
    const rows = await getArticlesByIds(env, [target.articleId]);
    const article = rows[0];
    if (!article) {
      return webAppJson(request, { ok: false, error: "Article not found" }, 404);
    }
    const access = await resolveAccessState(env, user, article);
    if (access.unlocked) {
      const dto2 = await buildUnlockedArticleDto(env, article, lang);
      return webAppJson(request, {
        ok: true,
        ...formatReaderPayloadBase(env, user, lang),
        unlocked: true,
        accessReason: access.accessReason,
        spentCost: 0,
        gate: null,
        article: dto2,
        quota: serializeQuota(access.qState, access.quotas),
        botLinks: buildBotDeepLinks(cfg, dto2.isFin)
      });
    }
    if (!isCreditUnlockableCategory(article.category)) {
      return webAppJson(
        request,
        {
          ok: false,
          ...formatReaderPayloadBase(env, user, lang),
          unlocked: false,
          gate: access.gate,
          quota: serializeQuota(access.qState, access.quotas),
          botLinks: buildBotDeepLinks(cfg, article.category === "finance"),
          error: "VIP membership required for this category"
        },
        403
      );
    }
    if (access.gate?.type === "need_checkin" || access.gate?.type === "insufficient_credits") {
      return webAppJson(
        request,
        {
          ok: false,
          ...formatReaderPayloadBase(env, user, lang),
          unlocked: false,
          gate: access.gate,
          quota: serializeQuota(access.qState, access.quotas),
          botLinks: buildBotDeepLinks(cfg, article.category === "finance"),
          error: access.gate.type === "need_checkin" ? "Daily check-in required" : "Insufficient daily credits"
        },
        402
      );
    }
    await recordArticleRead(
      env,
      user.user_id,
      article.id,
      Number(article.is_premium || 0) === 1,
      article.category
    );
    const updatedQ = await getUserDailyQuotaState(env, user.user_id);
    const dto = await buildUnlockedArticleDto(env, article, lang);
    return webAppJson(request, {
      ok: true,
      ...formatReaderPayloadBase(env, user, lang),
      unlocked: true,
      accessReason: "credit_spent",
      spentCost: access.cost,
      gate: null,
      article: dto,
      quota: serializeQuota(updatedQ, access.quotas),
      botLinks: buildBotDeepLinks(cfg, dto.isFin)
    });
  }
  if (url.pathname === "/api/webapp/article") {
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam
    });
    if (target.actionRedirect) {
      const qState = await getUserDailyQuotaState(env, user.user_id);
      return webAppJson(request, {
        ok: true,
        ...formatReaderPayloadBase(env, user, lang),
        unlocked: false,
        actionRedirect: target.actionRedirect,
        redirectUrl: `https://t.me/${cfg.botUsername}?start=${encodeURIComponent(target.actionRedirect)}`,
        quota: serializeQuota(qState, getQuotas(env)),
        botLinks: buildBotDeepLinks(cfg, getWorkerTrackMode(env) === "finance")
      });
    }
    if (!target.articleId) {
      return webAppJson(request, { ok: false, error: "Missing articleId or startParam" }, 400);
    }
    return buildArticleResponse(request, env, user, lang, target, cfg);
  }
  if (url.pathname === "/api/webapp/feed") {
    return handleFeedRequest(request, env, user, lang, body || {}, cfg);
  }
  return webAppJson(request, { ok: false, error: "Unknown WebApp endpoint" }, 404);
}
__name(handleWebAppRequest, "handleWebAppRequest");
async function handleFeedRequest(request, env, user, lang, body, cfg) {
  const defaultTab = getWorkerTrackMode(env) === "finance" ? "finance" : "news";
  const rawTab = String(body?.tab || defaultTab).toLowerCase().trim();
  const tab = ["news", "finance", "celebrity", "tools"].includes(rawTab) ? rawTab : defaultTab;
  const page = Math.max(1, parseInt(String(body?.page || "1"), 10) || 1);
  const sort = String(body?.sort || "latest").toLowerCase() === "score" ? "score" : "latest";
  const query = String(body?.query || "").trim().slice(0, 80);
  const pageSize = 12;
  const quotas = getQuotas(env);
  const qState = await getUserDailyQuotaState(env, user.user_id);
  const aiVip = isUserAiVip(user);
  const finVip = isUserFinVip(user);
  const isCjk = ["zh-hans", "zh-hant", "ja", "ko"].includes(String(lang || "en").toLowerCase());
  let total = 0;
  let totalPages = 1;
  let safePage = 1;
  let itemsDto = [];
  if (tab === "news" || tab === "finance") {
    const isFin = tab === "finance";
    const hasVip = isFin ? finVip : aiVip;
    let pageItems = [];
    if (query) {
      const hits = await searchArticles(env, query, 24, { trackFilter: isFin ? "finance" : "ai" });
      total = hits.length;
      totalPages = Math.max(1, Math.ceil(total / pageSize));
      safePage = Math.min(page, totalPages);
      pageItems = hits.slice((safePage - 1) * pageSize, safePage * pageSize);
    } else {
      const lib = await getArchiveLibraryPage(env, {
        track: isFin ? "finance" : "ai",
        page,
        pageSize,
        sort
      });
      total = lib.total;
      totalPages = lib.totalPages;
      safePage = lib.page;
      pageItems = lib.items;
    }
    const titleMap = await localizeArticlesBatch(env, pageItems, lang);
    itemsDto = pageItems.map((a) => {
      const id = String(a.id);
      const alreadyRead = Boolean(qState.readIds && qState.readIds.has(id));
      const cost = getArticlePointCost(a, quotas);
      const unlocked = hasVip || alreadyRead;
      return {
        id,
        category: String(a.category || tab),
        isFin,
        isPremium: Number(a.is_premium || 0) === 1,
        sourceLocalized: localizeSource(a.source, lang),
        qualityScore: Number(a.quality_score || 0),
        publishedAt: a.published_at || "",
        title: titleMap.get(id)?.title || a.title_en || a.title_zh || "",
        cost: unlocked ? 0 : cost,
        unlocked,
        alreadyRead,
        vipRequired: false,
        redacted: false,
        thumb: buildSafeReaderMediaUrl(env, a.cover_image)
      };
    });
  } else if (tab === "celebrity") {
    const res = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'celebrity' ORDER BY published_at DESC LIMIT 50"
    ).all();
    const ranked = rankCelebrityFeedArticles(res?.results || []);
    const sampleId = ranked.length ? String(ranked[0].id) : "";
    const filtered = query ? ranked.filter((a) => {
      const ql = query.toLowerCase();
      return String(a.title_en || "").toLowerCase().includes(ql) || String(a.title_zh || "").toLowerCase().includes(ql) || String(a.source || "").toLowerCase().includes(ql) || String(a.author || "").toLowerCase().includes(ql);
    }) : ranked;
    total = filtered.length;
    totalPages = Math.max(1, Math.ceil(total / pageSize));
    safePage = Math.min(page, totalPages);
    const pageItems = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);
    const allowedForBatch = pageItems.filter((a) => aiVip || String(a.id) === sampleId);
    const titleMap = await localizeArticlesBatch(env, allowedForBatch, lang);
    itemsDto = pageItems.map((a) => {
      const id = String(a.id);
      const isSample = Boolean(sampleId && id === sampleId);
      const unlocked = aiVip || isSample;
      const xMeta = parseXArticleMeta(a);
      const rawTitle = a.title_en || a.title_zh || "";
      const safeTitle = unlocked ? titleMap.get(id)?.title || rawTitle : `${extractTeaserPrefix2(rawTitle, lang)}\u2026 \u2591\u2591\u2591\u2591`;
      return {
        id,
        category: "celebrity",
        isFin: false,
        isPremium: true,
        sourceLocalized: xMeta.handle ? `${xMeta.name} (${xMeta.handle})` : localizeSource(a.source, lang),
        qualityScore: 0,
        publishedAt: a.published_at || "",
        title: safeTitle,
        cost: 0,
        unlocked,
        isSample,
        vipRequired: !unlocked,
        redacted: !unlocked,
        thumb: unlocked ? buildSafeReaderMediaUrl(env, a.cover_image) : "",
        xStats: unlocked && xMeta.likes ? `\u2764\uFE0F ${xMeta.likes}${xMeta.views ? ` \xB7 \u{1F441} ${xMeta.views}` : ""}` : ""
      };
    });
  } else if (tab === "tools") {
    const res = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'tools' ORDER BY published_at DESC LIMIT 12"
    ).all();
    const sorted = (res?.results || []).map((a, idx) => ({ a, meta: parseArticleToolMeta(a, idx + 1) })).sort((x, y) => x.meta.rank - y.meta.rank).slice(0, 10);
    total = sorted.length;
    totalPages = 1;
    safePage = 1;
    const allowedTools = sorted.filter((r) => aiVip || isFreeSampleItem(r.a)).map((r) => r.a);
    const titleMap = await localizeArticlesBatch(env, allowedTools, lang);
    itemsDto = sorted.map(({ a, meta }) => {
      const id = String(a.id);
      const isSample = isFreeSampleItem(a);
      const unlocked = aiVip || isSample;
      const sector = isCjk ? meta.sector_zh : meta.sector_en;
      const metric = isCjk ? meta.metric_zh : meta.metric_en;
      const rankTag = `#${String(meta.rank).padStart(2, "0")} ${meta.platform}`;
      const safeTitle = unlocked ? titleMap.get(id)?.title || a.title_en || a.title_zh || "" : `${sector} \xB7 ${metric} \xB7 \u2591\u2591\u2591\u2591\u2591\u2591`;
      return {
        id,
        category: "tools",
        isFin: false,
        isPremium: true,
        sourceLocalized: `${rankTag} \xB7 ${metric}`,
        qualityScore: 0,
        publishedAt: a.published_at || "",
        title: safeTitle,
        cost: 0,
        unlocked,
        isSample,
        vipRequired: !unlocked,
        redacted: !unlocked,
        thumb: unlocked ? buildSafeReaderMediaUrl(env, a.cover_image) : ""
      };
    });
  }
  return webAppJson(request, {
    ok: true,
    ...formatReaderPayloadBase(env, user, lang),
    tab,
    page: safePage,
    totalPages,
    total,
    sort,
    query,
    items: itemsDto,
    quota: serializeQuota(qState, quotas),
    botLinks: buildBotDeepLinks(cfg, tab === "finance")
  });
}
__name(handleFeedRequest, "handleFeedRequest");
async function buildArticlePayloadData(env, user, lang, target, cfg) {
  const rows = await getArticlesByIds(env, [target.articleId]);
  const article = rows[0];
  if (!article) {
    return { status: 404, payload: { ok: false, error: "Article not found or archived" } };
  }
  const access = await resolveAccessState(env, user, article);
  const isFin = article.category === "finance";
  const botLinks = buildBotDeepLinks(cfg, isFin);
  if (access.unlocked) {
    const dto = await buildUnlockedArticleDto(env, article, lang);
    return {
      status: 200,
      payload: {
        ok: true,
        ...formatReaderPayloadBase(env, user, lang),
        unlocked: true,
        accessReason: access.accessReason,
        gate: null,
        article: dto,
        quota: serializeQuota(access.qState, access.quotas),
        botLinks
      }
    };
  }
  const previewDto = await buildLockedPreviewDto(env, article, lang, { isVipLink: target.isVipLink });
  return {
    status: 200,
    payload: {
      ok: true,
      ...formatReaderPayloadBase(env, user, lang),
      unlocked: false,
      accessReason: "",
      gate: access.gate,
      article: previewDto,
      quota: serializeQuota(access.qState, access.quotas),
      botLinks
    }
  };
}
__name(buildArticlePayloadData, "buildArticlePayloadData");
async function buildArticleResponse(request, env, user, lang, target, cfg) {
  const res = await buildArticlePayloadData(env, user, lang, target, cfg);
  return webAppJson(request, res.payload, res.status);
}
__name(buildArticleResponse, "buildArticleResponse");

// src/index.js
function jsonResp(body, status = 200) {
  return new Response(JSON.stringify(body, null, 2), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" }
  });
}
__name(jsonResp, "jsonResp");
function checkBearerSecret(request, expected) {
  if (!expected) return false;
  const auth = request.headers.get("Authorization") || "";
  return auth === `Bearer ${expected}`;
}
__name(checkBearerSecret, "checkBearerSecret");
async function handleArticleSync(request, env) {
  if (!checkBearerSecret(request, env.SYNC_SECRET)) {
    return jsonResp({ ok: false, error: "Unauthorized" }, 401);
  }
  await ensureDualTrackSchema(env);
  const body = await request.json().catch(() => null);
  const items = Array.isArray(body?.items) ? body.items : [];
  if (!items.length) {
    return jsonResp({ ok: true, inserted: 0, updated: 0 });
  }
  const nowIso = (/* @__PURE__ */ new Date()).toISOString();
  let pushedIdSet = /* @__PURE__ */ new Set();
  try {
    const rawSaved = await getSystemState(env, "recent_pushed_vip_ids", "[]");
    const arr = JSON.parse(rawSaved || "[]");
    if (Array.isArray(arr)) pushedIdSet = new Set(arr.map(String));
  } catch {
    pushedIdSet = /* @__PURE__ */ new Set();
  }
  const snapshotPushed = /* @__PURE__ */ __name(async (whereSql) => {
    const res = await env.DB.prepare(`SELECT id FROM articles WHERE ${whereSql} AND pushed_vip = 1`).all();
    for (const r of res.results || []) {
      if (r?.id) pushedIdSet.add(String(r.id));
    }
  }, "snapshotPushed");
  if (body?.replace_daily_tools) {
    await snapshotPushed("category = 'tools'");
    await env.DB.prepare("DELETE FROM articles WHERE category = 'tools'").run();
  }
  if (body?.replace_practical_hub) {
    await snapshotPushed("category IN ('freebies', 'consumer_ai', 'playbooks', 'prompts')");
    await env.DB.prepare("DELETE FROM articles WHERE category IN ('freebies', 'consumer_ai', 'playbooks', 'prompts')").run();
  }
  if (body?.replace_celebrity) {
    await snapshotPushed("category = 'celebrity'");
    await env.DB.prepare("DELETE FROM articles WHERE category = 'celebrity'").run();
  }
  if (body?.replace_daily_tools || body?.replace_practical_hub || body?.replace_celebrity) {
    await setSystemState(env, "recent_pushed_vip_ids", JSON.stringify([...pushedIdSet].slice(-500)));
  }
  const markSeeded = Boolean(body?.mark_seeded_pushed);
  const newlyAdded = [];
  let inserted = 0;
  let updated = 0;
  for (const item of items) {
    if (!item || !item.id) continue;
    const exists = await env.DB.prepare("SELECT id, pushed_vip FROM articles WHERE id = ?").bind(String(item.id)).first();
    const cat = String(item.category || "news");
    const isPrem = cat === "finance" || isPremiumSource(item.source, Boolean(item.is_paywalled || item.is_premium)) ? 1 : 0;
    const row = {
      id: String(item.id),
      category: cat,
      source: String(item.source || "AI Radar"),
      is_premium: isPrem,
      title_en: String(item.title_en || item.title || ""),
      title_zh: String(item.title_zh || item.title_en || item.title || ""),
      summary_en: String(item.summary_en || ""),
      summary_zh: String(item.summary_zh || ""),
      bullets_en: JSON.stringify(Array.isArray(item.bullets_en) ? item.bullets_en : []),
      bullets_zh: JSON.stringify(Array.isArray(item.bullets_zh) ? item.bullets_zh : []),
      body_en: String(item.body_en || ""),
      body_zh: String(item.body_zh || ""),
      cover_image: String(item.cover_image || ""),
      inline_images: JSON.stringify(Array.isArray(item.inline_images) ? item.inline_images : []),
      video_url: String(item.video_url || ""),
      inline_videos: JSON.stringify(Array.isArray(item.inline_videos) ? item.inline_videos : []),
      quality_score: Number(item.quality_score || 0) || 0,
      quality_grade: String(item.quality_grade || ""),
      source_url: String(item.source_url || ""),
      web_url: String(item.web_url || ""),
      author: String(item.author || ""),
      published_at: String(item.published_at || nowIso)
    };
    if (!exists) {
      const alreadyPushedBefore = markSeeded || pushedIdSet.has(row.id) ? 1 : 0;
      await env.DB.prepare(
        `INSERT INTO articles
         (id, category, source, is_premium, title_en, title_zh, summary_en, summary_zh,
          bullets_en, bullets_zh, body_en, body_zh, cover_image, inline_images,
          video_url, inline_videos, quality_score, quality_grade,
          source_url, web_url, author, published_at, synced_at, pushed_public, pushed_vip)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)`
      ).bind(
        row.id,
        row.category,
        row.source,
        row.is_premium,
        row.title_en,
        row.title_zh,
        row.summary_en,
        row.summary_zh,
        row.bullets_en,
        row.bullets_zh,
        row.body_en,
        row.body_zh,
        row.cover_image,
        row.inline_images,
        row.video_url,
        row.inline_videos,
        row.quality_score,
        row.quality_grade,
        row.source_url,
        row.web_url,
        row.author,
        row.published_at,
        nowIso,
        alreadyPushedBefore
      ).run();
      inserted += 1;
      if (!alreadyPushedBefore) {
        newlyAdded.push(row);
      }
    } else {
      await env.DB.prepare(
        `UPDATE articles SET
          source = ?, is_premium = ?, title_en = ?, title_zh = ?, summary_en = ?, summary_zh = ?,
          bullets_en = ?, bullets_zh = ?, body_en = ?, body_zh = ?, cover_image = ?, inline_images = ?,
          video_url = ?, inline_videos = ?, quality_score = ?, quality_grade = ?,
          source_url = ?, web_url = ?, author = ?, published_at = ?, synced_at = ?
         WHERE id = ?`
      ).bind(
        row.source,
        row.is_premium,
        row.title_en,
        row.title_zh,
        row.summary_en,
        row.summary_zh,
        row.bullets_en,
        row.bullets_zh,
        row.body_en,
        row.body_zh,
        row.cover_image,
        row.inline_images,
        row.video_url,
        row.inline_videos,
        row.quality_score,
        row.quality_grade,
        row.source_url,
        row.web_url,
        row.author,
        row.published_at,
        nowIso,
        row.id
      ).run();
      updated += 1;
    }
  }
  const trackMode = getWorkerTrackMode(env);
  const runAiTrack = trackMode === "ai";
  const runFinTrack = trackMode === "finance";
  let vipPush = { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0 };
  let finVipPush = { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0 };
  let publicFlash = null;
  let financeBreaking = null;
  if (body?.flush_realtime_push) {
    const since2h = new Date(Date.now() - 2 * 3600 * 1e3).toISOString();
    if (runAiTrack) {
      const waveRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE pushed_vip = 0 AND synced_at >= ? AND category != 'finance'
         ORDER BY is_premium DESC, published_at DESC
         LIMIT 80`
      ).bind(since2h).all();
      const waveItems = waveRes.results || [];
      if (waveItems.length) {
        vipPush = await pushVipRealtimeAlerts(env, waveItems);
        publicFlash = await pushPublicRealtimeFlash(env, waveItems, {
          excludeMirrorUserIds: vipPush?.sentUserIds || []
        });
        if (!vipPush?.skippedNoNews) {
          for (const w of waveItems) {
            if (w?.id) pushedIdSet.add(String(w.id));
          }
          await setSystemState(env, "recent_pushed_vip_ids", JSON.stringify([...pushedIdSet].slice(-500)));
        }
      }
    }
    if (runFinTrack) {
      const finVipWaveRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE pushed_vip = 0 AND synced_at >= ? AND category = 'finance'
         ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
         LIMIT 60`
      ).bind(since2h).all();
      const finVipWave = finVipWaveRes.results || [];
      if (finVipWave.length) {
        finVipPush = await pushFinanceVipAlerts(env, finVipWave);
      }
      if (!body?.push_finance_digest) {
        const since6h = new Date(Date.now() - 6 * 3600 * 1e3).toISOString();
        const finWaveRes = await env.DB.prepare(
          `SELECT * FROM articles
           WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
           ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
           LIMIT 30`
        ).bind(since6h).all();
        const finWave = finWaveRes.results || [];
        if (finWave.length) {
          financeBreaking = await pushFinanceBreakingFlash(env, finWave, {
            excludeMirrorUserIds: finVipPush?.sentUserIds || []
          });
        }
      }
    }
  } else if (newlyAdded.length && !body?.skip_realtime_push) {
    if (runAiTrack) {
      vipPush = await pushVipRealtimeAlerts(env, newlyAdded);
      publicFlash = await pushPublicRealtimeFlash(env, newlyAdded, {
        excludeMirrorUserIds: vipPush?.sentUserIds || []
      });
      if (!vipPush?.skippedNoNews) {
        for (const w of newlyAdded) {
          if (w?.id) pushedIdSet.add(String(w.id));
        }
        await setSystemState(env, "recent_pushed_vip_ids", JSON.stringify([...pushedIdSet].slice(-500)));
      }
    }
    if (runFinTrack && newlyAdded.some((a) => a.category === "finance")) {
      finVipPush = await pushFinanceVipAlerts(env, newlyAdded);
      if (!body?.push_finance_digest) {
        financeBreaking = await pushFinanceBreakingFlash(env, newlyAdded, {
          excludeMirrorUserIds: finVipPush?.sentUserIds || []
        });
      }
    }
  }
  let digestRes = null;
  if (runAiTrack && body?.push_public_digest) {
    digestRes = await pushPublicScheduledDigest(env, body.slot_label || "AI News Briefing");
  }
  let financeDigestRes = null;
  if (runFinTrack && body?.push_finance_digest) {
    financeDigestRes = await pushFinanceScheduledDigest(env, body.slot_label || "Global Market Briefing");
  }
  const hasFinanceBatch = items.some((x) => String(x?.category || "") === "finance");
  let financeHandoffQueued = false;
  if (runAiTrack && (body?.flush_realtime_push || body?.push_finance_digest || hasFinanceBatch && !body?.skip_realtime_push)) {
    await setSystemState(
      env,
      "pending_finance_trigger",
      JSON.stringify({
        skipRealtime: Boolean(body?.mark_seeded_pushed || body?.skip_realtime_push && !body?.flush_realtime_push),
        pushDigest: Boolean(body?.push_finance_digest),
        slotLabel: String(body?.slot_label || "Global Market Briefing"),
        at: nowIso
      })
    );
    financeHandoffQueued = true;
  }
  return jsonResp({
    ok: true,
    trackMode,
    inserted,
    updated,
    vipPush,
    finVipPush,
    publicFlash,
    financeBreaking,
    digestRes,
    financeDigestRes,
    financeHandoffQueued
  });
}
__name(handleArticleSync, "handleArticleSync");
async function handleFinanceTrigger(request, env) {
  if (!checkBearerSecret(request, env.SYNC_SECRET)) {
    return jsonResp({ ok: false, error: "Unauthorized" }, 401);
  }
  await ensureDualTrackSchema(env);
  const body = await request.json().catch(() => ({}));
  const { finVipPush, financeBreaking, financeDigestRes } = await executeFinanceWaveTrigger(env, {
    skipRealtime: Boolean(body?.skip_realtime_push),
    pushFinanceDigest: Boolean(body?.push_finance_digest),
    slotLabel: String(body?.slot_label || "Global Market Briefing")
  });
  return jsonResp({
    ok: true,
    trackMode: getWorkerTrackMode(env),
    finVipPush,
    financeBreaking,
    financeDigestRes
  });
}
__name(handleFinanceTrigger, "handleFinanceTrigger");
async function handleAdminSetup(request, env) {
  if (!checkBearerSecret(request, env.SYNC_SECRET)) {
    return jsonResp({ ok: false, error: "Unauthorized" }, 401);
  }
  await ensureDualTrackSchema(env);
  const url = new URL(request.url);
  const webhookUrl = `${url.origin}/webhook/telegram`;
  const webhookRes = await tgCall(env, "setWebhook", {
    url: webhookUrl,
    secret_token: env.TG_WEBHOOK_SECRET || void 0,
    allowed_updates: ["message", "channel_post", "callback_query", "chat_join_request"]
  });
  const cmdRes = await registerLocalizedBotCommands(env);
  const menuRes = await registerBotMenuButton(env);
  let brandRes = null;
  if ((url.searchParams.get("brand") === "1" || url.searchParams.get("pin") === "1") && env.TG_PUBLIC_CHAT_ID) {
    brandRes = await applyChannelAndBotBranding(env, getChannelProfile(env));
  }
  let pinRes = null;
  if (url.searchParams.get("pin") === "1" && env.TG_PUBLIC_CHAT_ID) {
    const editExisting = url.searchParams.get("edit") === "1";
    pinRes = await publishPinnedGroupPanel(env, env.TG_PUBLIC_CHAT_ID, { editExisting });
  }
  return jsonResp({
    ok: true,
    webhookUrl,
    webhookRes,
    localizedCommandsCount: cmdRes.length,
    menuRes,
    brandRes,
    pinRes
  });
}
__name(handleAdminSetup, "handleAdminSetup");
var index_default = {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/health") {
      return jsonResp({
        ok: true,
        service: getWorkerTrackMode(env) === "finance" ? "macro-finance-radar-bot" : "ai-news-radar-telegram-bot",
        trackMode: getWorkerTrackMode(env),
        botUsername: env.BOT_USERNAME || "",
        publicChatId: env.TG_PUBLIC_CHAT_ID || "",
        timestamp: (/* @__PURE__ */ new Date()).toISOString()
      });
    }
    if (request.method === "POST" && url.pathname === "/webhook/telegram") {
      if (env.TG_WEBHOOK_SECRET) {
        const hdr = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
        if (hdr !== env.TG_WEBHOOK_SECRET) {
          return jsonResp({ ok: false, error: "Forbidden" }, 403);
        }
      }
      const update = await request.json().catch(() => null);
      ctx.waitUntil(handleTelegramUpdate(env, update));
      return jsonResp({ ok: true });
    }
    if (request.method === "POST" && url.pathname === "/internal/sync") {
      return handleArticleSync(request, env);
    }
    if (request.method === "POST" && url.pathname === "/internal/trigger-finance") {
      return handleFinanceTrigger(request, env);
    }
    if (request.method === "POST" && url.pathname === "/admin/setup") {
      return handleAdminSetup(request, env);
    }
    if (request.method === "GET" && (url.pathname === "/reader" || url.pathname === "/reader/")) {
      return serveReaderHtml(request, env);
    }
    if (request.method === "GET" && url.pathname === "/reader.js") {
      return serveReaderJs(request, env);
    }
    if (url.pathname.startsWith("/api/webapp/")) {
      return handleWebAppRequest(request, env);
    }
    return jsonResp({ ok: false, error: "Not Found" }, 404);
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(runScheduledTasks(env, new Date(event.scheduledTime || Date.now())));
  }
};
export {
  index_default as default
};
//# sourceMappingURL=index.js.map
