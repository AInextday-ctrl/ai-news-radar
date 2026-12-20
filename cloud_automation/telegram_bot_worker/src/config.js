/**
 * Central configuration, premium source taxonomy, and pricing plans.
 * All monetary amounts and quotas can be overridden via Wrangler environment variables.
 */

export const PREMIUM_SOURCES = new Set([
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
  "Forbes",
]);

export const SOURCE_AUTHORITY_SCORES = {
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
  slashdot: 55,
};

const SORTED_AUTHORITY_KEYS = Object.keys(SOURCE_AUTHORITY_SCORES).sort((a, b) => b.length - a.length);

export function getSourceAuthorityScore(source = "", isPremium = false) {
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

export const TOKEN_CONTRACTS = {
  trc20: {
    symbol: "USDT",
    networkLabel: "TRON (TRC20)",
    contract: "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
    decimals: 6,
    feeHint: "~$1-$2 network fee",
  },
  base_usdc: {
    symbol: "USDC",
    networkLabel: "Base (USDC)",
    contract: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    decimals: 6,
    feeHint: "<$0.01 fee (Recommended)",
  },
  base_usdt: {
    symbol: "USDT",
    networkLabel: "Base (USDT)",
    contract: "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2",
    decimals: 6,
    feeHint: "<$0.01 fee",
  },
};

export const ERC20_TRANSFER_TOPIC =
  "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";

export function isPremiumSource(source = "", _isPaywalled = false) {
  const s = String(source || "").trim();
  if (!s) return false;
  if (PREMIUM_SOURCES.has(s)) return true;
  const lower = s.toLowerCase();
  return (
    lower.includes("bloomberg") ||
    lower.includes("wall street journal") ||
    lower.includes("financial times") ||
    lower.includes("new york times") ||
    lower.includes("washington post") ||
    lower.includes("economist") ||
    lower.includes("the information") ||
    lower.includes("mit technology review") ||
    lower.includes("wired") ||
    lower.includes("business insider") ||
    lower.includes("fortune") ||
    lower.includes("barron") ||
    lower.includes("nikkei") ||
    lower.includes("marketwatch") ||
    lower.includes("the block") ||
    lower.includes("forbes")
  );
}

export function getQuotas(env) {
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
    costStandard: 1,
  };
}

export function getArticlePointCost(article, quotas = null) {
  const q = quotas || { costPremium: 2, costFinance: 2, costStandard: 1 };
  if (article?.category === "finance") return q.costFinance;
  return Number(article?.is_premium || 0) === 1 ? q.costPremium : q.costStandard;
}

export function getQualityConfig(env = {}) {
  const finMin = parseFloat(env?.FINANCE_MIN_PUSH_SCORE || "68");
  const newsMin = parseFloat(env?.NEWS_MIN_PUSH_SCORE || "65");
  const finBreakMin = parseFloat(env?.FINANCE_BREAKING_MIN_SCORE || "88");
  // Hard minimum 30-minute Telegram anti-spam floor across ALL push channels (decoupled from 10m trading wire)
  const aiPublicFlashCooldownMins = Math.max(30, parseInt(env?.AI_PUBLIC_FLASH_COOLDOWN_MINS || "60", 10) || 60);
  const aiVipCooldownMins = Math.max(30, parseInt(env?.AI_VIP_COOLDOWN_MINS || "45", 10) || 45);
  const finBreakCooldown = Math.max(30, parseInt(env?.FINANCE_BREAKING_COOLDOWN_MINS || "90", 10) || 90);
  const finVipCooldownMins = Math.max(30, parseInt(env?.FINANCE_VIP_COOLDOWN_MINS || "45", 10) || 45);
  const finBreakDailyCap = Math.max(1, parseInt(env?.FINANCE_BREAKING_DAILY_CAP || "4", 10) || 4);
  return {
    financeMinPushScore: Number.isFinite(finMin) && finMin > 0 ? finMin : 68,
    newsMinPushScore: Number.isFinite(newsMin) && newsMin > 0 ? newsMin : 65,
    financeBreakingMinScore: Number.isFinite(finBreakMin) && finBreakMin > 0 ? finBreakMin : 88,
    aiPublicFlashCooldownMins,
    aiVipCooldownMins,
    financeBreakingCooldownMins: finBreakCooldown,
    financeVipCooldownMins: finVipCooldownMins,
    financeBreakingDailyCap: finBreakDailyCap,
  };
}

export function getWorkerTrackMode(env = {}) {
  const clean = String(env?.TRACK_MODE || "ai").toLowerCase().trim();
  return clean === "finance" || clean === "fin" ? "finance" : "ai";
}

export function getChannelProfile(env = {}) {
  const trackMode = getWorkerTrackMode(env);
  const siteBase = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  if (trackMode === "finance") {
    const title = env.CHANNEL_TITLE || "Macro & Finance Radar | Global Markets & Economy";
    const description =
      env.CHANNEL_DESCRIPTION ||
      "Bloomberg·WSJ·FT·Reuters | Central Banks, Rates, Markets & Macro Catalysts — 15-Lang Bot Translation · Zero-KYC USDT (Base/TRC20) 👉 @MacroFinanceRadarBot";
    const shortDescription =
      env.BOT_SHORT_DESCRIPTION ||
      "Bloomberg·WSJ·FT·Reuters Global Macro & Finance · 15-Lang Bot Translation · Zero-KYC USDT";
    const botDescription =
      env.BOT_DESCRIPTION ||
      "📈 Skip $1,500+/yr paywalls on Bloomberg, WSJ, FT & Reuters.\n\n" +
        "• Global Macro & Finance Desk: Central banks, rates, equities, trade, commodities & market catalysts — quality-scored and deduplicated.\n" +
        "• Scheduled Market Sessions + 88+ Tier-1 Breaking Wire Flashes across global opens.\n" +
        "• Daily Check-in Credits (+10 pts): Unlock paid global finance reports in 15 languages.\n" +
        "• Zero-KYC Crypto Payment: Auto-activates via USDT / USDC (Base <$0.01 or TRC20).";
    const avatarUrl = env.CHANNEL_AVATAR_URL || `${siteBase}/images/tg-avatar-finance.jpg`;
    return { trackMode, title, description, shortDescription, botDescription, avatarUrl };
  }

  const title = env.CHANNEL_TITLE || "AI Tech Radar | Frontier AI · X Leaders · Tools";
  const description =
    env.CHANNEL_DESCRIPTION ||
    "Bloomberg·FT·NYT·The Information | Frontier AI, Chips, Silicon Valley X & 24h Tools — 15-Lang Bot Translation · Zero-KYC USDT (Base/TRC20) 👉 @AINewsRadarxyBot";
  const shortDescription =
    env.BOT_SHORT_DESCRIPTION ||
    "Frontier AI, Chips, Silicon Valley X & 24h Tools · Bloomberg/FT · 15-Lang Bot Translation · Zero-KYC USDT";
  const botDescription =
    env.BOT_DESCRIPTION ||
    "🤖 Skip $1,500+/yr paywalls on Bloomberg, FT, NYT & The Information.\n\n" +
      "• Frontier AI Intelligence: Deduplicated priority AI news, Silicon Valley X leaders & 24h surging tools.\n" +
      "• Daily Check-in Credits (+10 pts): Unlock curated AI articles (1-2 pts) daily in 15 languages.\n" +
      "• Sister Channel: Global Macro & Finance at @GlobalMacroRadar (@MacroFinanceRadarBot).\n" +
      "• Zero-KYC Crypto Payment: Auto-activates via USDT / USDC (Base <$0.01 fee or TRC20).";
  const avatarUrl = env.CHANNEL_AVATAR_URL || `${siteBase}/images/tg-avatar-ai.jpg`;
  return { trackMode, title, description, shortDescription, botDescription, avatarUrl };
}

export function normalizeProductLine(productLine = "ai") {
  const clean = String(productLine || "ai").toLowerCase().trim();
  if (clean === "finance" || clean === "fin") return "finance";
  if (clean === "bundle" || clean === "dual" || clean === "all") return "bundle";
  return "ai";
}

export function getPricingPlans(env, foundingSold = 0, productLine = "ai") {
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

  const calc = (aiAmt, finAmt) => {
    if (track === "finance") return finAmt;
    if (track === "bundle") return Math.round((aiAmt + finAmt) * bundleDiscount * 100) / 100;
    return aiAmt;
  };

  const monthPrice = calc(aiMonth, finMonth);
  const monthStd = calc(aiMonth, finMonth);
  const quarterStandard = calc(aiQuarterStd, finQuarterStd);
  const yearStandard = calc(aiYearStd, finYearStd);
  const quarterFounding = calc(aiQuarterFnd, finQuarterFnd);
  const yearFounding = calc(aiYearFnd, finYearFnd);

  const quarterPrice = isFoundingOpen ? quarterFounding : quarterStandard;
  const yearPrice = isFoundingOpen ? yearFounding : yearStandard;

  const origSumMonth = +(aiMonth + finMonth).toFixed(2);
  const origSumQuarter = +((isFoundingOpen ? aiQuarterFnd + finQuarterFnd : aiQuarterStd + finQuarterStd)).toFixed(2);
  const origSumYear = +((isFoundingOpen ? aiYearFnd + finYearFnd : aiYearStd + finYearStd)).toFixed(2);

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
        monthlyAvg: +(monthPrice / 1).toFixed(2),
      },
      quarter: {
        code: "quarter",
        productLine: track,
        days: 90,
        price: quarterPrice,
        standardPrice: quarterStandard,
        bundleOrigSum: origSumQuarter,
        monthlyAvg: +(quarterPrice / 3).toFixed(2),
        popular: true,
      },
      year: {
        code: "year",
        productLine: track,
        days: 365,
        price: yearPrice,
        standardPrice: yearStandard,
        bundleOrigSum: origSumYear,
        monthlyAvg: +(yearPrice / 12).toFixed(2),
        bestValue: true,
      },
    },
  };
}

export function getAdminIds(env) {
  return String(env.ADMIN_USER_IDS || "")
    .split(",")
    .map((x) => parseInt(x.trim(), 10))
    .filter((n) => Number.isFinite(n) && n > 0);
}

export function isAdmin(env, userId) {
  return getAdminIds(env).includes(Number(userId));
}

export function getUtcDateStr(date = new Date()) {
  return date.toISOString().slice(0, 10);
}

export function getMiniAppConfig(env = {}) {
  const track = getWorkerTrackMode(env);
  const defaultMiniAppBase =
    track === "finance"
      ? "https://macro-finance-radar-bot.ainewsradar.workers.dev"
      : "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev";
  const miniAppBase = String(env?.MINI_APP_BASE_URL || defaultMiniAppBase).replace(/\/+$/, "");
  const botUsername = String(
    env?.BOT_USERNAME || (track === "finance" ? "MacroFinanceRadarBot" : "AINewsRadarxyBot")
  ).replace(/^@/, "");
  const shortName = String(env?.TG_WEBAPP_SHORT_NAME || "")
    .trim()
    .replace(/[^A-Za-z0-9_]/g, "");
  const mainAppMode = String(env?.TG_MAIN_APP || "").trim().toLowerCase() === "true";
  return {
    miniAppBase,
    readerUrl: `${miniAppBase}/reader`,
    track,
    botUsername,
    shortName,
    mainAppMode,
  };
}

/**
 * Builds the `web_app.url` for private DM inline keyboards.
 * Always passes the active Worker's `track` (`bot=ai|finance`) so Telegram WebApp `initData`
 * is verified against the exact host bot token that opened the Mini App.
 */
export function buildWebAppReaderUrl(
  env = {},
  { articleId = "", startParam = "", lang = "" } = {}
) {
  const cfg = getMiniAppConfig(env);
  const params = new URLSearchParams();
  params.set("bot", cfg.track);
  const cleanId = String(articleId || "").trim();
  if (cleanId) params.set("id", cleanId);
  const cleanStart = String(startParam || "").trim();
  if (cleanStart) params.set("startapp", cleanStart);
  const cleanLang = String(lang || "").trim();
  if (cleanLang) params.set("lang", cleanLang);
  return `${cfg.readerUrl}?${params.toString()}`;
}

/**
 * Builds a public-channel article link:
 * - If `TG_WEBAPP_SHORT_NAME` is configured via @BotFather `/newapp`, emits a Direct Link Mini App URL (`t.me/<bot>/<short>?startapp=...`).
 * - Else if `TG_MAIN_APP="true"`, emits a Main Mini App URL (`t.me/<bot>?startapp=...`).
 * - Otherwise preserves `?start=...` DM deep links cleanly without dead Mini App errors.
 */
export function buildMiniAppChannelDeepLink(env = {}, payload = "") {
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
