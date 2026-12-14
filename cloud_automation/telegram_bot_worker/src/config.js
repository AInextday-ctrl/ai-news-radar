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
  "barron's": 85,
  barrons: 85,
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
    lower.includes("forbes")
  );
}

export function getQuotas(env) {
  return {
    premium: Math.max(1, parseInt(env.FREE_PREMIUM_QUOTA || "2", 10) || 2),
    standard: Math.max(1, parseInt(env.FREE_STANDARD_QUOTA || "5", 10) || 5),
  };
}

export function getPricingPlans(env, foundingSold = 0) {
  const foundingLimit = parseInt(env.FOUNDING_LIMIT || "100", 10) || 100;
  const isFoundingOpen = foundingSold < foundingLimit;
  const foundingLeft = Math.max(0, foundingLimit - foundingSold);

  const monthPrice = parseFloat(env.PRICE_MONTH_USDT || "6.9");
  const quarterStandard = parseFloat(env.PRICE_QUARTER_USDT || "16.9");
  const yearStandard = parseFloat(env.PRICE_YEAR_USDT || "49.9");
  const quarterFounding = parseFloat(env.FOUNDING_QUARTER_USDT || "12.9");
  const yearFounding = parseFloat(env.FOUNDING_YEAR_USDT || "39.9");

  return {
    isFoundingOpen,
    foundingLimit,
    foundingLeft,
    plans: {
      month: {
        code: "month",
        days: 30,
        price: monthPrice,
        standardPrice: monthPrice,
        monthlyAvg: +(monthPrice / 1).toFixed(2),
      },
      quarter: {
        code: "quarter",
        days: 90,
        price: isFoundingOpen ? quarterFounding : quarterStandard,
        standardPrice: quarterStandard,
        monthlyAvg: +((isFoundingOpen ? quarterFounding : quarterStandard) / 3).toFixed(2),
        popular: true,
      },
      year: {
        code: "year",
        days: 365,
        price: isFoundingOpen ? yearFounding : yearStandard,
        standardPrice: yearStandard,
        monthlyAvg: +((isFoundingOpen ? yearFounding : yearStandard) / 12).toFixed(2),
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
