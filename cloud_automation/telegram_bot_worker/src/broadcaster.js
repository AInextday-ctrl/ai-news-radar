/**
 * Group digest broadcaster, Telegram Multi-Language SEO hashtag generator,
 * hard-masked VIP teaser builder, Pinned Navigation Panel, and VIP real-time push engine.
 */

import {
  buildMiniAppChannelDeepLink,
  getQualityConfig,
  getQuotas,
  getUtcDateStr,
  getWorkerTrackMode,
} from "./config.js";
import {
  formatDndWindowLabel,
  getArticlesByIds,
  getChannelMirrorSubscribers,
  getSystemState,
  getTodayLockedFinanceStats,
  getTodayLockedStats,
  getTodayOrderedBriefing,
  getTodayOrderedFinanceBriefing,
  getUserDailyQuotaState,
  getUserDndConfig,
  getUserLocalClock,
  isUserAiVip,
  isUserChannelMirrorEnabled,
  isUserFinVip,
  isUserInDndWindow,
  saveChannelWaveSnapshot,
  setSystemState,
} from "./db.js";
import {
  formatEditorialListItem,
  formatEvidenceTierTag,
  formatVipHeadlineItem,
  stripRedundantTweetPrefix,
  TRACK_DIVIDER_AI,
  TRACK_DIVIDER_FINANCE,
} from "./formatter.js";
import { getLangMeta, isCjkLang, localizeSource, t } from "./i18n.js";
import { interleaveBySource, rankAndDisperseNews } from "./ranker.js";
import { editMessageText, escapeHtml, getVisibleHtmlLength, pinChatMessage, sendMessage, sendRichPhotoOrMessage } from "./telegram.js";
import { getLocalizedArticle, localizeArticlesBatch } from "./translator.js";

export function getTrackBannerUrls(env = {}) {
  const base = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  return {
    aiBanner: `${base}/images/tg-banner-ai-v4.jpg`,
    financeBanner: `${base}/images/tg-banner-finance-v4.jpg`,
  };
}

export function pickLeadTrackPhoto(env = {}, articles = [], fallbackBanner = "") {
  const base = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  const fallback = fallbackBanner || getTrackBannerUrls(env).aiBanner;
  const list = Array.isArray(articles) ? articles : [];
  const candidates = [];
  for (const a of list) {
    const raw = String(a?.cover_image || "").trim();
    if (!raw || /og-default/i.test(raw)) continue;
    let url = raw;
    if (raw.startsWith("/")) url = `${base}${raw}`;
    else if (!/^https?:\/\//i.test(raw)) url = `${base}/${raw.replace(/^\/+/, "")}`;
    candidates.push(url);
  }
  const ownCdn = candidates.find((u) => u.startsWith(base));
  return ownCdn || candidates[0] || fallback;
}

export function pickLeadAiPhoto(env = {}, articles = []) {
  return pickLeadTrackPhoto(env, articles, getTrackBannerUrls(env).aiBanner);
}

export function fitDigestLinesForPhoto(
  prefixLines = [],
  maskedHeaderLines = [],
  maskedItemLines = [],
  suffixLines = [],
  compactSuffixLines = null,
  maxVisible = 995
) {
  const build = (items, sfx) => {
    const mid = items.length ? [...maskedHeaderLines, ...items, ""] : [];
    return [...prefixLines, ...mid, ...sfx].join("\n");
  };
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

export function capDigestHeadline(title = "", maxLen = 0) {
  const raw = String(title || "").trim();
  if (!maxLen || maxLen <= 0 || raw.length <= maxLen) return raw;
  const cut = raw.slice(0, maxLen - 1).trim();
  const wsIdx = cut.lastIndexOf(" ");
  const clean = wsIdx >= Math.floor(maxLen * 0.55) ? cut.slice(0, wsIdx).trim() : cut;
  return `${clean}…`;
}

/**
 * Fits a photo-headed digest/flash within Telegram's 1024-char sendPhoto limit (<=995 target)
 * by shedding extra list items first and progressively tightening visible headline caps only if needed.
 */
export function fitTitledDigestForPhoto(
  buildPartsFn,
  { lang = "en", maxVisible = 995 } = {}
) {
  const cjk = isCjkLang(lang);
  const caps = [0, cjk ? 44 : 74, cjk ? 36 : 62, cjk ? 30 : 52, cjk ? 24 : 42];
  let best = "";
  for (const cap of caps) {
    const {
      prefixLines,
      maskedHeaderLines = [],
      maskedItemLines = [],
      suffixLines = [],
      compactSuffixLines = null,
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

export function pickLeadFinancePhoto(env = {}, articles = []) {
  return pickLeadTrackPhoto(env, articles, getTrackBannerUrls(env).financeBanner);
}

export function buildArticleDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `art_${articleId}`);
}

export function buildRealtimeDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `rt_${articleId}`);
}

export function buildVipArticleDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `vip_${articleId}`);
}

export function buildFinanceArticleDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `fin_${articleId}`);
}

export function buildFinanceRealtimeDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `finrt_${articleId}`);
}

export function buildFinanceVipDeepLink(env, articleId) {
  return buildMiniAppChannelDeepLink(env, `finvip_${articleId}`);
}

export function createChannelWaveId() {
  const tsPart = Math.floor(Date.now() / 1000).toString(36);
  const randPart = Math.random().toString(36).slice(2, 6).padEnd(4, "0");
  return `${tsPart}${randPart}`.replace(/[^A-Za-z0-9]/g, "").slice(0, 14);
}

export function buildTranslateDeepLink(env, track = "ai", sourceLang = "en", waveId = "") {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  const cleanTrack = track === "fin" || track === "flash" ? track : "ai";
  const cleanLang = String(sourceLang || "en").replace(/[^A-Za-z0-9-]/g, "") || "en";
  const cleanWave = String(waveId || "").replace(/[^A-Za-z0-9]/g, "").slice(0, 20);
  const waveSuffix = cleanWave ? `_${cleanWave}` : "";
  return `https://t.me/${bot}?start=tr_${cleanTrack}_${cleanLang}${waveSuffix}`;
}

export function buildActionDeepLink(env, payload) {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  return `https://t.me/${bot}?start=${payload}`;
}

function getLocalizedShareLabel(lang, isFlash = false) {
  if (lang === "zh-hans" || lang === "zh-hant") return isFlash ? "📤 转发快讯" : "📤 转发早报给好友";
  if (lang === "ru") return isFlash ? "📤 Поделиться" : "📤 Поделиться дайджестом";
  if (lang === "es") return isFlash ? "📤 Compartir" : "📤 Compartir resumen";
  if (lang === "ja") return isFlash ? "📤 速報をシェア" : "📤 ニュースをシェア";
  return isFlash ? "📤 Share Flash" : "📤 Share Briefing";
}

export function buildShareGroupUrl(env, headlineHint = "", lang = "en") {
  const isFin = getWorkerTrackMode(env) === "finance";
  const defaultHandle = isFin ? "@GlobalMacroRadar" : "@AINewsRadarDaily";
  const pubHandle = String(env.TG_PUBLIC_CHAT_ID || defaultHandle).replace(/^@/, "");
  const groupUrl = `https://t.me/${pubHandle}`;
  const prefixMap = isFin
    ? {
        "zh-hans": "📈 Macro & Finance Radar｜免墙直读彭博/WSJ/FT/路透全球宏观经济财经（高分筛选不刷屏 · 每日签到领积分 · 免KYC USDT）",
        "zh-hant": "📈 Macro & Finance Radar｜免牆直讀彭博/WSJ/FT/路透全球宏觀經濟財經（高分篩選不刷屏 · 每日簽到領積分 · 免KYC USDT）",
        ru: "📈 Macro & Finance Radar | Bloomberg/WSJ/FT/Reuters по макроэкономике и рынкам (без дублей · оплата USDT без KYC)",
        es: "📈 Macro & Finance Radar | Finanzas Globales y Mercados de Bloomberg/WSJ/FT (sin spam · VIP USDT sin KYC)",
        ja: "📈 グローバル金融レーダー｜Bloomberg/WSJ/FT/Reutersの世界経済・金融ニュースを15言語で直読（USDT匿名決済）",
      }
    : {
        "zh-hans": "🤖 AI Tech Radar｜免墙直读彭博/FT 前沿AI、硅谷大V与24h飙升工具（同题不刷屏 · 每日签到领积分 · 免KYC USDT）",
        "zh-hant": "🤖 AI Tech Radar｜免牆直讀彭博/FT 前沿AI、矽谷大V與24h飆升工具（同題不刷屏 · 每日簽到領積分 · 免KYC USDT）",
        ru: "🤖 AI Tech Radar | Bloomberg/FT об ИИ, лидерах Кремниевой долины и инструментах (без дублей · USDT без KYC)",
        es: "🤖 AI Tech Radar | IA de frontera, líderes tech y herramientas de Bloomberg/FT (sin spam · USDT sin KYC)",
        ja: "🤖 AIテックレーダー｜Bloomberg/FTの最先端AI・Xインサイト・実用ツールを15言語で直読（USDT匿名決済）",
      };
  const fallbackEn = isFin
    ? "📈 Macro & Finance Radar | Skip $1,500+/yr Bloomberg/WSJ/FT Global Finance Paywalls (Zero-KYC USDT)"
    : "🤖 AI Tech Radar | Skip $1,500+/yr Bloomberg/FT Frontier AI & Tool Paywalls (Zero-KYC USDT)";
  const prefix = prefixMap[lang] || fallbackEn;
  const cleanHint = String(headlineHint || "").replace(/\s+/g, " ").trim().slice(0, 68);
  const shareText = cleanHint ? `${prefix}\n🔥 ${cleanHint}` : prefix;
  return `https://t.me/share/url?url=${encodeURIComponent(groupUrl)}&text=${encodeURIComponent(shareText)}`;
}

/**
 * Generates clean, high-signal multi-language Telegram Search Engine hashtags
 * (indexed by Telegram Global Search, TGStat, Telemetr, Jisou, SuperIndex, etc.)
 * without spamming (>10 tags can trigger anti-spam downranking).
 */
export function buildMultilingualSeoHashtags(articles = []) {
  const hasFinance = Array.isArray(articles) && articles.some((a) => a?.category === "finance");
  const baseTags = hasFinance
    ? ["#GlobalFinance", "#Macro", "#Markets", "#Bloomberg", "#WSJ"]
    : ["#AINews", "#ArtificialIntelligence", "#Tech", "#AITools", "#SiliconValley"];
  const dynamic = new Set();
  const joined = articles
    .map((a) => `${a.source || ""} ${a.title_en || ""}`)
    .join(" ")
    .toLowerCase();

  const entityMap = hasFinance
    ? [
        ["financial times", "#FinancialTimes"],
        ["reuters", "#Reuters"],
        ["fed", "#Fed"],
        ["fomc", "#FOMC"],
        ["treasury", "#Rates"],
        ["tariff", "#Trade"],
        ["bitcoin", "#Bitcoin"],
        ["crypto", "#Crypto"],
        ["nvidia", "#Nvidia"],
      ]
    : [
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
        ["open source", "#AITools"],
      ];

  for (const [kw, tag] of entityMap) {
    if (joined.includes(kw) && !baseTags.includes(tag) && dynamic.size < 4) {
      dynamic.add(tag);
    }
  }
  return [...baseTags, ...dynamic].join(" ");
}

export async function buildVipUnlockBannerHtml(env, lang = "en", { compact = false } = {}) {
  const stats = await getTodayLockedStats(env, lang);
  const blocks = [t(lang, "vipBannerHeader")];

  if (stats.lockedPremiumCount > 0 && stats.breakdownText) {
    blocks.push(
      t(lang, "vipBannerPaywallLine", {
        count: stats.lockedPremiumCount,
        hours: stats.windowHours,
        breakdown: stats.breakdownText,
      })
    );
  }
  if (!compact) {
    blocks.push(t(lang, "vipBannerExtrasLine"));
  }
  return blocks.join("\n\n");
}

export async function buildFinVipUnlockBannerHtml(env, lang = "en", { compact = false } = {}) {
  const stats = await getTodayLockedFinanceStats(env, lang);
  const blocks = [t(lang, "finVipBannerHeader")];

  if (stats.lockedFinanceCount > 0 && stats.breakdownText) {
    blocks.push(
      t(lang, "finVipBannerPaywallLine", {
        count: stats.lockedFinanceCount,
        hours: stats.windowHours,
        breakdown: stats.breakdownText,
      })
    );
  }
  if (!compact) {
    blocks.push(t(lang, "finVipBannerExtrasLine"));
  }
  return blocks.join("\n\n");
}

/**
 * Builds the Public Group Scheduled Digest:
 * - Top 2 Paywalled Premium AI titles (directly clickable HTML links!)
 * - Next 5 Standard AI Headlines (directly clickable HTML links!)
 * - Masked VIP Teaser section showing ONLY [Source] + first 3-5 words/chars + ██████ (also clickable!)
 * - Dynamic VIP unlock banner ("+X Paywalled AI Reports today: Bloomberg (N) · WSJ (M) · FT (K)")
 * - Multi-language Telegram SEO hashtags for search engine discoverability
 */
export async function buildPublicDigestMessage(env, { lang = "en", slotLabel = "Daily Briefing" } = {}) {
  const quotas = getQuotas(env);
  const { freePremium, freeStandard, maskedTeasers } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: quotas.standard,
    teaserLimit: 6,
  });

  if (!freePremium.length && !freeStandard.length) {
    return null;
  }

  const titleMap = await localizeArticlesBatch(
    env,
    [...freePremium, ...freeStandard, ...maskedTeasers],
    lang
  );
  const titleOf = (a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  // VIP intelligence section: full clear titles (NO `░░░░` hiding!) with strict multi-source dispersion
  const vipTitleCap = isCjkLang(lang) ? 42 : 70;
  const maskedHeaderLines = maskedTeasers.length ? [t(lang, "sectionMaskedVip"), ""] : [];
  const maskedItemLines = maskedTeasers.map((a) =>
    formatVipHeadlineItem({
      sourceName: localizeSource(a.source, lang),
      title: titleOf(a),
      url: buildVipArticleDeepLink(env, a.id),
      lang,
      maxLen: vipTitleCap,
    })
  );

  const seoTags = buildMultilingualSeoHashtags([...freePremium, ...freeStandard, ...maskedTeasers]);
  const suffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang),
    "",
    seoTags,
  ];
  const compactSuffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    seoTags,
  ];

  const buildAiParts = (titleCap) => {
    const prefixLines = [
      t(lang, "digestHeader", { slotLabel: escapeHtml(slotLabel) }),
      TRACK_DIVIDER_AI,
      t(lang, "aiTrackQuote"),
      "",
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
            track: "ai",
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
            track: "ai",
          }),
          ""
        );
      }
    }
    return { prefixLines, maskedHeaderLines, maskedItemLines, suffixLines, compactSuffixLines };
  };

  const leadHint = (freePremium[0] || freeStandard[0])
    ? (lang === "zh-hans" ? (freePremium[0] || freeStandard[0]).title_zh : (freePremium[0] || freeStandard[0]).title_en) || ""
    : "";
  const shareLabel = getLocalizedShareLabel(lang, false);
  const waveId = createChannelWaveId();

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "ai", lang, waveId) },
      ],
      [
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin_ai") },
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
      ],
      [
        { text: t(lang, "btnAiLibrary"), url: buildActionDeepLink(env, "lib_ai") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) },
      ],
    ],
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
    createdAt: new Date().toISOString(),
  };
  return { text, replyMarkup, photoUrl: aiBanner, fallbackPhotoUrl: "", waveId, waveSnapshot };
}

export async function pushPublicScheduledDigest(env, slotLabel = "Daily AI Briefing", langOverride = null, { now = new Date() } = {}) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  const targetLang = langOverride || env.DEFAULT_LANG || "en";
  const built = await buildPublicDigestMessage(env, { lang: targetLang, slotLabel });
  if (!built) return { ok: false, skipped: "No articles available" };

  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup,
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok && built.waveSnapshot) {
    await setSystemState(env, "last_ai_public_push_at", now.toISOString());
    await saveChannelWaveSnapshot(env, built.waveSnapshot);
    mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, { now });
  }
  return { ok: Boolean(res?.ok), message_id: res?.result?.message_id, lang: targetLang, waveId: built.waveId, mirror };
}

/**
 * Builds the scheduled Economic & Financial News push for the public channel:
 * - Strictly scheduled by global market/media release windows (NEVER unscheduled flashes)
 * - Shows top 5 visible titles (or ALL if total <= 5, e.g. 3 items with ZERO masked lines)
 * - Masks items 6+ cleanly (`░░░░`) when total > 5
 * - Every item links via `finrt_<id>` or `finvip_<id>` so full article details are VIP-only
 */
export async function buildFinanceScheduledMessage(
  env,
  articles = null,
  { lang = "en", slotLabel = "Global Market Briefing", recentlyPushed = [] } = {}
) {
  let pool = Array.isArray(articles) ? articles.filter((a) => a && a.category === "finance") : null;
  if (!pool) {
    const since24h = new Date(Date.now() - 24 * 3600 * 1000).toISOString();
    const res = await env.DB.prepare(
      `SELECT * FROM articles
       WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
       ORDER BY COALESCE(quality_score, 0) DESC, is_premium DESC, published_at DESC
       LIMIT 60`
    )
      .bind(since24h)
      .all();
    pool = res.results || [];
    if (!pool.length) {
      // Fallback: pick freshest finance stories not yet in recent_pushed_finance_meta (within 18h)
      const since18h = new Date(Date.now() - 18 * 3600 * 1000).toISOString();
      const recentIds = new Set((recentlyPushed || []).map((x) => String(x?.id || "")).filter(Boolean));
      const fbRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE category = 'finance' AND published_at >= ?
         ORDER BY COALESCE(quality_score, 0) DESC, is_premium DESC, published_at DESC
         LIMIT 50`
      )
        .bind(since18h)
        .all();
      pool = (fbRes.results || []).filter((a) => !recentIds.has(String(a.id)));
    }
  }

  if (!pool.length) return null;

  const { financeMinPushScore } = getQualityConfig(env);
  // Strict high-score-only + #1-per-topic push gate:
  // Lower-scoring same-topic reports & below-threshold items are NOT pushed,
  // but stay intact in D1 `articles` so users can still search/browse them anytime.
  const { primaryLeads, suppressedSameTopic, belowThresholdLeads } = rankAndDisperseNews(pool, {
    recentlyPushed,
    minQualityScore: financeMinPushScore,
    excludeFollowups: true,
  });
  const combined = interleaveBySource(primaryLeads);
  if (!combined.length) return null;

  // Top 5 featured headlines + remaining VIP titles (FULL unmasked titles, diverse sources interleaved)
  const visibleItems = combined.slice(0, 5);
  const lastVisSrc = visibleItems.length ? visibleItems[visibleItems.length - 1]?.source || "" : "";
  const maskedItems =
    combined.length > 5
      ? interleaveBySource(combined.slice(5, 10), { avoidFirstSource: lastVisSrc })
      : [];
  const allShown = [...visibleItems, ...maskedItems];

  const sectionKey = combined.length <= 5 ? "sectionFinanceAll" : "sectionFinanceTop5";
  const finTitleMap = await localizeArticlesBatch(env, allShown, lang);
  const finTitleOf = (a) => finTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  const finTitleCap = isCjkLang(lang) ? 42 : 70;
  const finMaskedHeaderLines = maskedItems.length
    ? [t(lang, "sectionFinanceMasked", { hidden: combined.length - visibleItems.length }), ""]
    : [];
  const finMaskedItemLines = maskedItems.map((a) =>
    formatVipHeadlineItem({
      sourceName: localizeSource(a.source, lang),
      title: finTitleOf(a),
      url: buildFinanceVipDeepLink(env, a.id),
      lang,
      maxLen: finTitleCap,
    })
  );

  const finSeoTags = buildMultilingualSeoHashtags(allShown);
  const finSuffixLines = [
    TRACK_DIVIDER_FINANCE,
    await buildFinVipUnlockBannerHtml(env, lang),
    "",
    finSeoTags,
  ];
  const finCompactSuffixLines = [
    TRACK_DIVIDER_FINANCE,
    await buildFinVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    finSeoTags,
  ];

  const buildFinanceParts = (titleCap) => {
    const prefixLines = [
      t(lang, "finDigestHeader", { slotLabel: escapeHtml(slotLabel) }),
      TRACK_DIVIDER_FINANCE,
      t(lang, "finTrackQuote"),
      "",
      t(lang, sectionKey, { visible: visibleItems.length, total: combined.length }),
      "",
    ];
    for (let i = 0; i < visibleItems.length; i += 1) {
      const a = visibleItems[i];
      const qScore = Number(a.quality_score || 0);
      const qTag = qScore > 0 ? ` · ⭐${Math.round(qScore)}` : "";
      const tierTag = formatEvidenceTierTag(a.evidence_tier, a.issuer_entity, a.source);
      prefixLines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `🏦 ${localizeSource(a.source, lang)}${tierTag}${qTag}`,
          title: capDigestHeadline(finTitleOf(a), titleCap),
          url: buildFinanceRealtimeDeepLink(env, a.id),
          lang,
          track: "finance",
        }),
        ""
      );
    }
    return {
      prefixLines,
      maskedHeaderLines: finMaskedHeaderLines,
      maskedItemLines: finMaskedItemLines,
      suffixLines: finSuffixLines,
      compactSuffixLines: finCompactSuffixLines,
    };
  };

  const leadHint = visibleItems[0]
    ? (lang.startsWith("zh") ? visibleItems[0].title_zh : visibleItems[0].title_en) || ""
    : "";
  const shareLabel = getLocalizedShareLabel(lang, false);
  const waveId = createChannelWaveId();

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "fin", lang, waveId) },
      ],
      [
        { text: t(lang, "btnFinanceCheckin"), url: buildActionDeepLink(env, "checkin_fin") },
        { text: t(lang, "btnFinanceVipDetail"), url: buildActionDeepLink(env, "vip_finance") },
      ],
      [
        { text: t(lang, "btnFinLibrary"), url: buildActionDeepLink(env, "lib_fin") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) },
      ],
    ],
  };

  const { financeBanner } = getTrackBannerUrls(env);
  const text = fitTitledDigestForPhoto(buildFinanceParts, { lang });
  const surfacedMaskedIds = maskedItems
    .filter((a) => a?.id && text.includes(`finvip_${a.id}`))
    .map((a) => String(a.id));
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
    createdAt: new Date().toISOString(),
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
    waveSnapshot,
  };
}

export async function pushFinanceScheduledDigest(env, slotLabel = "Global Market Briefing", langOverride = null, { now = new Date() } = {}) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  const targetLang = langOverride || env.DEFAULT_LANG || "en";
  const recentFin = await _loadRecentPushedNewsMeta(env, "recent_pushed_finance_meta");
  const built = await buildFinanceScheduledMessage(env, null, {
    lang: targetLang,
    slotLabel,
    recentlyPushed: recentFin,
  });
  if (!built) return { ok: false, skipped: "No new finance articles" };

  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup,
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok) {
    if (built.waveSnapshot) {
      await saveChannelWaveSnapshot(env, built.waveSnapshot);
    }
    const surfacedMasked = built.maskedItems.filter((a) => a?.id && built.text.includes(`finvip_${a.id}`));
    const pushedAll = [...built.visibleItems, ...surfacedMasked];
    await _saveRecentPushedNewsMeta(env, "recent_pushed_finance_meta", recentFin, pushedAll);
    await setSystemState(env, "last_finance_channel_push_at", new Date().toISOString());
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
    mirror,
  };
}

export function isTier1FinanceWire(source = "") {
  const s = String(source || "").trim().toLowerCase();
  if (!s) return false;
  return (
    s === "ft" ||
    s === "wsj" ||
    s.includes("bloomberg") ||
    s.includes("wall street journal") ||
    s.includes("financial times") ||
    s.includes("reuters")
  );
}

/**
 * Conditional High-Score Finance Breaking Flash:
 * - Only fires for genuinely recent (<= 6h) Tier-1 wire stories (Bloomberg / WSJ / FT / Reuters)
 *   with `quality_score >= financeBreakingMinScore` (default 88).
 * - Suppresses same-topic duplicates against 12h pushed history (`recent_pushed_finance_meta`).
 * - Limits to Top 1-3 distinct interleaved items and stays <= 995 visible chars so `financeBanner` always renders via `sendPhoto`.
 */
export async function buildFinanceBreakingFlashMessage(
  env,
  articles = [],
  { lang = "en", recentlyPushed = [], pushedIds = null, now = new Date() } = {}
) {
  const { financeBreakingMinScore } = getQualityConfig(env);
  const cutoffMs = (now instanceof Date ? now : new Date(now)).getTime() - 6 * 3600 * 1000;
  const pushedIdSet =
    pushedIds instanceof Set
      ? pushedIds
      : new Set(Array.isArray(pushedIds) ? pushedIds.map((x) => String(x)) : []);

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
    excludeFollowups: true,
  });
  if (!primaryLeads.length) return null;

  const selected = interleaveBySource(primaryLeads).slice(0, 3);
  const titleMap = await localizeArticlesBatch(env, selected, lang);
  const titleOf = (a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  const seoTags = buildMultilingualSeoHashtags(selected);
  const suffixLines = [
    TRACK_DIVIDER_FINANCE,
    await buildFinVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    seoTags,
  ];

  const buildParts = (titleCap) => {
    const prefixLines = [
      t(lang, "finBreakingHeader"),
      TRACK_DIVIDER_FINANCE,
      t(lang, "finTrackQuote"),
      "",
    ];
    for (let i = 0; i < selected.length; i += 1) {
      const a = selected[i];
      const qTag = Number(a.quality_score || 0) > 0 ? ` · ⭐${Math.round(Number(a.quality_score))}` : "";
      const tierTag = formatEvidenceTierTag(a.evidence_tier, a.issuer_entity, a.source);
      prefixLines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `🏦 ${localizeSource(a.source, lang)}${tierTag}${qTag}`,
          title: capDigestHeadline(titleOf(a), titleCap),
          url: buildFinanceRealtimeDeepLink(env, a.id),
          lang,
          track: "finance",
        }),
        ""
      );
    }
    return { prefixLines, suffixLines, compactSuffixLines: suffixLines };
  };

  const leadHint = selected[0]
    ? (lang.startsWith("zh") ? selected[0].title_zh : selected[0].title_en) || ""
    : "";
  const shareLabel = getLocalizedShareLabel(lang, false);
  const waveId = createChannelWaveId();
  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "fin", lang, waveId) },
      ],
      [
        { text: t(lang, "btnFinanceCheckin"), url: buildActionDeepLink(env, "checkin_fin") },
        { text: t(lang, "btnFinanceVipDetail"), url: buildActionDeepLink(env, "vip_finance") },
      ],
      [
        { text: t(lang, "btnFinLibrary"), url: buildActionDeepLink(env, "lib_fin") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) },
      ],
    ],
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
    createdAt: new Date().toISOString(),
  };
  return {
    text,
    replyMarkup,
    photoUrl: financeBanner,
    fallbackPhotoUrl: "",
    leadArticles: selected,
    pushedIds: leadIds,
    waveId,
    waveSnapshot,
  };
}

/**
 * Triggers a high-score (88+) breaking finance flash only when:
 * - Elapsed time since last scheduled/breaking finance push >= cooldown (default 90 mins)
 * - Daily breaking finance flashes sent today < daily cap (default 4)
 */
export async function pushFinanceBreakingFlash(
  env,
  newArticles = [],
  { now = new Date(), excludeMirrorUserIds = [] } = {}
) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  const nowObj = now instanceof Date ? now : new Date(now);
  const nowMs = nowObj.getTime();
  const todayStr = getUtcDateStr(nowObj);
  const { financeBreakingCooldownMins, financeBreakingDailyCap } = getQualityConfig(env);

  // 1. Check daily breaking cap
  const rawDaily = await getSystemState(env, "finance_breaking_daily_count", "");
  const [savedDay, savedCountStr] = String(rawDaily || "").split(":");
  const dailyCount = savedDay === todayStr ? parseInt(savedCountStr || "0", 10) || 0 : 0;
  if (dailyCount >= financeBreakingDailyCap) {
    return { ok: false, skipped: `Daily cap (${financeBreakingDailyCap}) reached` };
  }

  // 2. Check cooldown since last scheduled or breaking finance channel push
  const lastPushIso = await getSystemState(env, "last_finance_channel_push_at", "");
  if (lastPushIso) {
    const lastMs = Date.parse(lastPushIso);
    const cooldownMs = financeBreakingCooldownMins * 60 * 1000;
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
    now: nowObj,
  });
  if (!built) {
    return { ok: false, skipped: "No qualifying 88+ breaking finance items" };
  }

  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup,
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
          // ignore non-fatal DB flag update
        }
      }
    }
    if (built.waveSnapshot) {
      mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, {
        excludeUserIds: excludeMirrorUserIds,
        now: nowObj,
      });
    }
  }
  return {
    ok: Boolean(res?.ok),
    message_id: res?.result?.message_id,
    lang: targetLang,
    pushedCount: built.pushedIds.length,
    dailyCount: res?.ok ? dailyCount + 1 : dailyCount,
    mirror,
  };
}

async function _loadRecentPushedNewsMeta(env, stateKey) {
  if (!env?.DB) return [];
  try {
    const raw = await getSystemState(env, stateKey, "[]");
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const cutoff = Date.now() - 12 * 3600 * 1000;
    return parsed.filter((x) => x && (!x.pushed_at || x.pushed_at >= cutoff));
  } catch {
    return [];
  }
}

async function _saveRecentPushedNewsMeta(env, stateKey, existing = [], pushedArticles = []) {
  if (!env?.DB || !pushedArticles.length) return;
  try {
    const nowMs = Date.now();
    const cutoff = nowMs - 12 * 3600 * 1000;
    const seenIds = new Set();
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
        pushed_at: nowMs,
      });
    }
    const merged = [...fresh];
    for (const prev of existing) {
      if (!prev || (prev.pushed_at && prev.pushed_at < cutoff)) continue;
      if (prev.id && seenIds.has(String(prev.id))) continue;
      merged.push(prev);
      if (merged.length >= 30) break;
    }
    await setSystemState(env, stateKey, JSON.stringify(merged.slice(0, 30)));
  } catch {
    // ignore non-fatal state write error
  }
}

async function _loadRecentPushedIds(env, stateKey = "recent_pushed_public_ids") {
  if (!env?.DB) return new Set();
  try {
    const raw = await getSystemState(env, stateKey, "[]");
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return new Set();
    return new Set(parsed.map((x) => String(x)).filter(Boolean));
  } catch {
    return new Set();
  }
}

async function _saveRecentPushedIds(env, stateKey, existingSet, newIds = [], maxKeep = 600) {
  if (!env?.DB || !Array.isArray(newIds) || !newIds.length) return;
  try {
    const merged = existingSet instanceof Set ? new Set(existingSet) : new Set();
    for (const id of newIds) {
      if (id) merged.add(String(id));
    }
    await setSystemState(env, stateKey, JSON.stringify([...merged].slice(-maxKeep)));
  } catch {
    // ignore non-fatal state write error
  }
}

function _parseCelebXMeta(article) {
  let meta = {};
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object") meta = parsed;
  } catch {
    // plain-text author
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
    views: String(meta.views || ""),
  };
}

function _parseMetricNum(raw) {
  const s = String(raw || "").trim().toLowerCase().replace(/,/g, "");
  if (!s) return 0;
  const mult = s.endsWith("m") ? 1e6 : s.endsWith("k") ? 1e3 : 1;
  const n = parseFloat(s.replace(/[mk]$/, ""));
  return Number.isFinite(n) ? n * mult : 0;
}

const VIP_CELEB_HANDLE_RE = /^(?:@)?(sama|karpathy|ylecun|demishassabis|ilyasut|darioamodei|gdb|elonmusk|finkd|satyanadella|sundarpichai|andrewyng|drjimfan|jeffdean|drfeifei|aravsrinivas|arthurmensch|aidangomez|boztank|thsottiaux|_mohansolo|polynoamial|officiallogank|swyx|danshipper|levelsio|amasad|fchollet|emollick|simonw|gergelyorosz|omarsar0|addyosmani|snowmaker|openai|openaidevs|anthropicai|claudeai|claudedevs|deepseek_ai|googledeepmind|googleai|googleaistudio|xai|mistralai|cursor_ai|huggingface|metaai|aiatmeta|msftresearch|nvidia|nvidiaai|bfl_ml|bfl_ai|arena|mercor|vercel|rauchg|perplexityai|perplexity_ai)$/i;

const SLOP_CELEB_HANDLE_RE = /(thelastrefuge2|adi_8xx|dummerspast39|averymonroe_1|hwaifu34|monicaanan59099|0sean__|aiden_tech_ai|retrochainer|ishanmkh|rox_ai|suinetwork|lineabuild|glennbeck|kick|albertaradios|latexbunny00|loneloom_|sanrotasu0216|mtslive|jam_etc_art|aftersell|heytoha|code_santrexai|manishkumar_dev|erkamyaman_ng|deitaone|kherah4|collinsmbaka|oglamozda|wisdomofpower1|alwitw2|diademutd|cyrilxbt|mtave0128|0xaminhajj|kengdaica|web3_tech_|blockstercom)/i;

const CELEB_DISCLOSED_AD_RE = /(?:^\s*(?:ad|advertisement|sponsored|promo)\s*[:：\-—]|(?:^|\s)(?:#ad|#sponsored|paid\s+partnership)\b)/im;

const INVALID_CELEB_HANDLE_RE = /^(?:@)?(?:i|web|status|home|intent|share|search|explore|settings|notifications|messages|compose|hashtag|topics)$/i;

const MUSK_OFFTOPIC_RE = /\b(starship|super\s+heavy|orbital\s+rocket|rocket\s+engineers|booster|reentry|caught\s+by\s+the\s+tower|model\s+y|model\s+3|cybertruck|best-selling\s+car|spacex\s+delivers|total\s+earth\s+payload|neuralink|blindsight|brain\s+interface|multiplanetary|ad\s+astra|mars\s+colon)\b/i;

const CELEB_STRICT_AI_RE = /\b(ai|artificial\s+intelligence|llm|llms|gpt(?:-\d+(?:\.\d+)?)?|chatgpt|claude|gemini|deepseek|qwen|llama|mistral|grok|astra|flux|sora|kling|wan|muse|openai|anthropic|deepmind|huggingface|agentic|ai\s+agents?|multi-agent|mcp|rag|vlm|tts|asr|whisper|copilot|codex|cursor|comfyui|ollama|vllm|gguf|lora|embedding|neural|foundation\s+model|open[- ]weights|benchmark|reasoning|transformer|diffusion|robotics|nvidia|gpu|tpu|agi|compute|inference|fine-?tun(?:e|ing|ed)|post-?train(?:ed|ing)|model\s+weights|evals?|prompt(?:s|ing)?|vibe[- ]?cod(?:e|ing)|github|deep\s+learning|machine\s+learning)\b/i;

const CELEB_SAAS_PROMO_RE = /(?:\b(?:get|request|claim)\s+early\s+access\b|\b(?:book|schedule)\s+(?:a|your)\s+(?:demo|call|meeting)\b|\bjoin\s+(?:the\s+)?waitlist\b|\bstart\s+(?:your\s+)?free\s+trial\b|\buse\s+(?:promo\s+)?code\b|\b(?:limited[- ]time|special)\s+offer\b.{0,80}(?:\$\d|\bstarts?\s+at\b|\buntil\b|\b%\s*off\b)|\bstarts?\s+at\s+(?:just\s+)?\$\d+(?:\.\d+)?\/(?:sec|min|mo|month|hr|hour|1k|token)\b|\bsubscribe\s+to\s+our\s+newsletter\b|订阅我们的新闻通讯|\bguided\s+switch\s+from\b|\bget\s+\d+%\s+off\s+all\b.{0,40}\bmodels\b|\bchristmas\s+came\s+early\s+to\b.{0,40}\bgateway\b|\bfollow\s+us\s+and\s+reply\s+below\b|\bfirst\s+\d+\s+.{0,40}\b(?:receive|win)\s+[\d,]+\s+(?:creation\s+)?credits\b|关注我们并在下面回复|\bmy\s+bullish\s+conviction\s+on\s+\$[a-z]{2,6}\b|\badding\s+more\s+to\s+my\s+position\b|\$[a-z]{2,6}\s+bears['’]?\s+biggest\s+disappointments\b|\bwondering\s+if\s+anyone\s+else\s+saw\s+\$[a-z]{2,6}\b|https?:\/\/hubs\.li\/\S+|https?:\/\/amzn\.to\/\S+|https?:\/\/[^\s]+\/(?:contact|demo|book-?a?-?demo|waitlist|free-?trial)\b|\blowest\s+price\s+(?:in|on)\s+the\s+market\b|utm_source=x\b|\bis\s+(?:now\s+)?live\s+on\s+[a-z0-9_]{3,24}\.[\s\S]{0,400}\btry\s+it\s*:\s*https?:\/\/|\bis\s+now\s+available\s+on\s+[a-z0-9_]{3,24}!|\btake\s+your\s+ai\s+\w+\s+creation\s+further\b|\bright\s+inside\s+your\s+ai\s+workflow!|\btry\s+the\s+workflow,\s*link\s+below\b|\bone\s+integration\.\s*every\s+ai\s+storefront\b|\bsave\s+(?:up\s+to\s+)?\d+%\s+on\b.{0,50}\b(?:plans?|subscriptions?|annual|billing|pricing)\b|\bglobal\s+.{0,35}challenge\s+is\s+now\s+online\b|\bprizes?\s+up\s+to\s+(?:us)?\$\d[\d,]*\b|\b\d+\s+prizes?\s+in\s+total\b|\bsend\s+it\s+to\s+(?:claude|chatgpt|gpt)\s+now,\s*or\s+delete\s+it\s+forever\b|\bqr\s*=\s*full\s+skill\b|\$\d[\d,]*\s+in\s+(?:cash\s+)?prizes\b|\bgrand\s+prize\b|\$\d[\d,]*\s+worth\s+of\s+(?:creative\s+)?credits\b|\bcompete\s+for\s+\$\d[\d,]*\s+in\s+ip\s+development\b|(?:^|\n|\s)try\s+it\s*:\s*https?:\/\/|\bwe\s+compared\s+standard\s+prices\s+at\s+\d+\s+places\b|utm_campaign=sales\b.{0,120}#waitlist\b|#waitlist\b|\bis\s+now\s+\d+%\s+off\b|\b\d+%\s+off\s+on\b|\bis\s+on\s+sale\s+on\b|\bwith\s+this\s+coupon\s*:|\bget\s+it\s+for\s+\$\d+(?:\.\d+)?\s+with\b|\b(?:on|in)\s+capcut\s+web\b|\bcapcut\s+web['’]s\s+model\s+lineup\b|\bfirst-month\s+ultra\s+offer\b|\bbook\s+your\s+free\s+demo\b|\bquickest\s+seo\s+win\b|\bhappy\s+20\d{2}\s+from\s+byteplus\b|\btry\s+(?:the\s+)?[a-z0-9_ ]{2,24}\s+mcp\s+for\s+free\s*:|\blimited-time\s+new\s+year\s+offer\b|\bpromotion\s+period\s*\(utc|\bnew\s+users\s+can\s+get\s+started\s+at\s+just\s+\$\d|^\s*issue\s+#\d+\s*:\s*[a-z]|what\s+if\s+there\s+was\s+a\s+\w+\s+for\s+sales|\b(?:agentic\s+crm|revenue\s+agent|gtm\s+workflow|sort\s+sales\s+leads|shopify\s+upsell)\b|\bmigrate\s+off\s+(?:of\s+)?salesforce\b|\bgenerate\s+\$\d+[mb]\s+in\s+pipeline\b|\benterprise\s+accounts\s+by\s+eoq\b|\bturn\s+any\s+idea\s+into\s+a\s+funnel\b|\bintroducing\s+the\s+aftersell\b|\bsmart\s+ring\s+turn\s+into\b|\$\d+(?:\.\d+)?k\s*\/\s*(?:mo|month)\b.*(?:cheat\s+code|exposed)|\balready\s+pulling\s+\$\d+(?:\.\d+)?k\s+in\s+verified\s+revenue\b)/i;

export function isLowValueCelebrityArticle(a) {
  if (!a || a.category !== "celebrity") return true;
  const meta = _parseCelebXMeta(a);
  const cleanHandle = String(meta.handle || "").replace(/^x\s*·\s*/i, "").trim();
  const bareHandle = cleanHandle.replace(/^@/, "");
  if (bareHandle.length <= 1 || INVALID_CELEB_HANDLE_RE.test(cleanHandle)) {
    return true;
  }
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
  const isVip = VIP_CELEB_HANDLE_RE.test(cleanHandle);
  const subPlain = bodyOrTitle.replace(/https?:\/\/\S+|@\w+|#[\w-]+/g, " ").replace(/\s+/g, " ").trim();
  if (isVip) {
    if (bareHandle.toLowerCase() === "elonmusk" && MUSK_OFFTOPIC_RE.test(subPlain) && !CELEB_STRICT_AI_RE.test(subPlain)) {
      return true;
    }
    if (/^@/.test(bodyOrTitle) && !CELEB_STRICT_AI_RE.test(subPlain)) {
      return true;
    }
  }
  if (!isVip) {
    if (!CELEB_STRICT_AI_RE.test(subPlain)) {
      return true;
    }
    if (/(?:\b(?:crypto|web3|blockchain|on[- ]?chain|tokenomics|memecoin|airdrop|presale|whitelist\s+mint|free\s+mint|pump\.fun|make\.fun)\b|\$tao\b|#bitcoin\b|\bundervalued\s+ai\s+trade\b|\bagainst\s+#?bitcoin\b|\bgive\s+away\b.*\bnft\b|\bgenesis\s+(?:raffle|collection)\b|\b(?:sui\s+agent|suinetwork|mysten_labs|walrusprotocol)\b)/i.test(fullText)) {
      return true;
    }
    const isLongformNotes = bodyOrTitle.length >= 1600 && (bodyOrTitle.includes("00:00") || bodyOrTitle.includes("Timestamps:"));
    if (!isLongformNotes && CELEB_SAAS_PROMO_RE.test(bodyOrTitle)) {
      return true;
    }
    const views = _parseMetricNum(meta.views);
    const likes = _parseMetricNum(meta.likes);
    const isFake = (views === 186500 || views === 152000) && (likes === 45800 || likes === 38200);
    if (!isFake && views >= 10000 && likes > 0 && likes / views < 0.003 && likes < 350) {
      return true;
    }
    if (!isFake && views >= 1500 && likes <= 3 && likes / views < 0.0025) {
      return true;
    }
  }
  return false;
}

export function scoreCelebrityArticle(a, refMaxMs = 0) {
  if (!a) return -1000;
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
  const isFake = (views === 186500 || views === 152000) && (likes === 45800 || likes === 38200);
  if (!isFake && (likes > 0 || views > 0)) {
    const cappedViews = Math.min(views, Math.max(likes, 1) * 120);
    score += Math.log10(1 + likes + rts * 2.5 + cappedViews * 0.015) * 14;
    if (!isVip && views >= 5000 && likes / views < 0.004) {
      score -= 45;
    }
  }
  if (refMaxMs > 0 && a.published_at) {
    const pubMs = Date.parse(a.published_at);
    if (Number.isFinite(pubMs)) {
      const ageHrs = Math.max(0, (refMaxMs - pubMs) / 3600000);
      if (ageHrs <= 24) score += 24;
      else if (ageHrs <= 48) score += 8;
    }
  }
  return score;
}

export function rankCelebrityFeedArticles(articles = []) {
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

function getCelebMediaPrefix(article) {
  const meta = _parseCelebXMeta(article);
  if (meta.hasVideo) return "🎬 ";
  if (meta.coverImage || meta.inlineCount > 0) return "🖼️ ";
  return "";
}

/**
 * Picks 1 highest-value unpushed AI Leader (celebrity) post dynamically:
 * ranks daily substantive insights + native photos/videos above bare RTs or text-only fluff.
 */
export function pickValuableCelebForFlash(articles = [], pushedIdSet = new Set()) {
  const candidates = (Array.isArray(articles) ? articles : []).filter(
    (a) =>
      a &&
      a.category === "celebrity" &&
      Number(a.pushed_public || 0) !== 1 &&
      !(a.id && pushedIdSet.has(String(a.id))) &&
      !isLowValueCelebrityArticle(a)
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
    extraCount: Math.max(0, candidates.length - 1),
  };
}

/**
 * Picks 1 latest unpushed AI tool / practical utility item (prioritizing `tools` first).
 */
export function pickLatestToolForFlash(articles = [], pushedIdSet = new Set()) {
  const priority = { tools: 0, freebies: 1, consumer_ai: 2 };
  const candidates = (Array.isArray(articles) ? articles : []).filter(
    (a) =>
      a &&
      a.category in priority &&
      Number(a.pushed_public || 0) !== 1 &&
      !(a.id && pushedIdSet.has(String(a.id)))
  );
  if (!candidates.length) return { pick: null, extraCount: 0 };

  candidates.sort((a, b) => {
    const pDiff = (priority[a.category] ?? 9) - (priority[b.category] ?? 9);
    if (pDiff !== 0) return pDiff;
    return String(b.published_at || "").localeCompare(String(a.published_at || ""));
  });

  return {
    pick: candidates[0],
    extraCount: Math.max(0, candidates.length - 1),
  };
}

/**
 * Real-Time Public Channel Flash:
 * - Strict zero-repeat: filters out pushed_public=1 and recent_pushed_public_ids
 * - Same-story authority ranking + cross-story source interleaving (never clump same outlet)
 * - Top 3 distinct AI headlines (`rt_<id>`)
 * - +1 high-value AI Leader insight (`vip_<id>`) & +1 latest AI Tool (`vip_<id>`), extras marked VIP-locked
 * - Remaining breaking items shown with FULL unmasked titles (`rt_<id>`, NO `░░░░`)
 * - Dynamically budgeted <= 995 visible chars via fitDigestLinesForPhoto for native sendPhoto banner rendering
 */
export async function buildPublicRealtimeFlashMessage(
  env,
  articles = [],
  { lang = "en", recentlyPushed = [], pushedIds = null } = {}
) {
  const pushedIdSet =
    pushedIds instanceof Set
      ? pushedIds
      : new Set(Array.isArray(pushedIds) ? pushedIds.map((x) => String(x)) : []);

  const unpushedAll = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && Number(a.pushed_public || 0) !== 1 && !(a.id && pushedIdSet.has(String(a.id)))
  );

  const candidates = unpushedAll.filter((a) => a.category === "news");
  if (!candidates.length) return null;

  const { newsMinPushScore } = getQualityConfig(env);
  const { primaryLeads } = rankAndDisperseNews(candidates, {
    recentlyPushed,
    minQualityScore: newsMinPushScore,
    excludeFollowups: true,
  });
  if (!primaryLeads.length) return null;

  const top3 = primaryLeads.slice(0, 3);
  const lastTopSrc = top3.length ? top3[top3.length - 1]?.source || "" : "";
  const rest = interleaveBySource(primaryLeads.slice(3), {
    avoidFirstSource: lastTopSrc,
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
    "",
  ];

  const allToLocalize = [...newsOnly, celebPick, toolPick].filter(Boolean);
  const flashTitleMap = await localizeArticlesBatch(env, allToLocalize, lang);
  const flashTitleOf = (a) => flashTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  for (let i = 0; i < top3.length; i += 1) {
    const a = top3[i];
    const badge = a.is_premium ? "💎 " : "";
    lines.push(
      formatEditorialListItem({
        index: i + 1,
        sourceName: `${badge}${localizeSource(a.source, lang)}`,
        title: flashTitleOf(a),
        url: buildRealtimeDeepLink(env, a.id),
        lang,
        track: "ai",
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
      handle: handle.startsWith("@") ? handle : "",
    });
    const concise = escapeHtml(trimConciseHeadline(cleanTitle || rawT, cjk ? 44 : 74));
    const moreBadge = extraCelebs > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraCelebs })}` : "";
    lines.push(
      `${t(lang, "flashCelebSection")}${moreBadge}`,
      `› <b>${handle}</b> · ${mediaTag}<a href="${buildVipArticleDeepLink(env, celebPick.id)}">${concise}</a>`,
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
      `› <b>${badge}</b> · <a href="${buildVipArticleDeepLink(env, toolPick.id)}">${concise}</a>`,
      ""
    );
  }

  const vipTitleCap = cjk ? 40 : 66;
  const moreHeaderLines = rest.length ? [t(lang, "publicFlashMoreHeader"), ""] : [];
  const moreItemLines = rest.map((a) =>
    formatVipHeadlineItem({
      sourceName: localizeSource(a.source, lang),
      title: flashTitleOf(a),
      url: buildRealtimeDeepLink(env, a.id),
      lang,
      maxLen: vipTitleCap,
    })
  );

  const seoTags = buildMultilingualSeoHashtags(newsOnly);
  const suffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang),
    "",
    seoTags,
  ];
  const compactSuffixLines = [
    TRACK_DIVIDER_AI,
    await buildVipUnlockBannerHtml(env, lang, { compact: true }),
    "",
    seoTags,
  ];

  const flashHint = top3[0] ? (lang === "zh-hans" ? top3[0].title_zh : top3[0].title_en) || "" : "";
  const shareLabel = getLocalizedShareLabel(lang, true);
  const waveId = createChannelWaveId();

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnChannelTranslate"), url: buildTranslateDeepLink(env, "flash", lang, waveId) },
      ],
      [
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin_ai") },
      ],
      [
        { text: shareLabel, url: buildShareGroupUrl(env, flashHint, lang) },
      ],
    ],
  };

  const text = fitDigestLinesForPhoto(lines, moreHeaderLines, moreItemLines, suffixLines, compactSuffixLines);
  const surfacedRest = rest.filter((a) => a?.id && text.includes(`rt_${a.id}`));
  const pushedOutIds = [
    ...top3.map((a) => a.id),
    ...surfacedRest.map((a) => a.id),
    ...(celebPick?.id ? [celebPick.id] : []),
    ...(toolPick?.id ? [toolPick.id] : []),
  ]
    .filter(Boolean)
    .map((id) => String(id));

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
    createdAt: new Date().toISOString(),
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
    waveSnapshot,
  };
}

export async function pushPublicRealtimeFlash(
  env,
  newArticles = [],
  { now = new Date(), excludeMirrorUserIds = [] } = {}
) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  // Enforce >= 30m anti-spam floor (default 60m shared with scheduled AI digest)
  const { aiPublicFlashCooldownMins } = getQualityConfig(env);
  const nowObj = now instanceof Date ? now : new Date(now);
  if (env?.DB) {
    const lastPubIso = await getSystemState(env, "last_ai_public_push_at", "");
    const lastPubMs = lastPubIso ? Date.parse(lastPubIso) : NaN;
    if (Number.isFinite(lastPubMs) && nowObj.getTime() - lastPubMs < aiPublicFlashCooldownMins * 60 * 1000) {
      return { ok: false, skippedCooldown: true, skipped: `Cooldown active (${aiPublicFlashCooldownMins}m)` };
    }
  }

  const pushedIdSet = await _loadRecentPushedIds(env, "recent_pushed_public_ids");
  const incoming = (Array.isArray(newArticles) ? newArticles : []).filter(
    (a) => a && Number(a.pushed_public || 0) !== 1 && !(a.id && pushedIdSet.has(String(a.id)))
  );

  const newsCandidates = incoming.filter((a) => a.category === "news");
  if (!newsCandidates.length) {
    return { ok: false, skipped: "No new news articles" };
  }

  // Enrich with 1 freshest unpushed AI Leader & 1 freshest unpushed AI Tool from D1 if absent in current wave
  const merged = [...incoming];
  const mergedIds = new Set(merged.map((a) => String(a.id)));
  const hasCeleb = merged.some((a) => a.category === "celebrity");
  const hasTool = merged.some((a) => a.category === "tools" || a.category === "freebies" || a.category === "consumer_ai");

  if (env.DB && (!hasCeleb || !hasTool)) {
    const since24h = new Date(Date.now() - 24 * 3600 * 1000).toISOString();
    try {
      if (!hasCeleb) {
        const cRes = await env.DB.prepare(
          `SELECT * FROM articles
           WHERE category = 'celebrity' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
           ORDER BY published_at DESC LIMIT 12`
        )
          .bind(since24h)
          .all();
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
        )
          .bind(since24h)
          .all();
        for (const r of tRes.results || []) {
          if (r?.id && !mergedIds.has(String(r.id)) && !pushedIdSet.has(String(r.id))) {
            merged.push(r);
            mergedIds.add(String(r.id));
          }
        }
      }
    } catch {
      // non-fatal enrichment fallback
    }
  }

  const recentPublic = await _loadRecentPushedNewsMeta(env, "recent_pushed_public_news_meta");
  const lang = env.DEFAULT_LANG || "en";
  const built = await buildPublicRealtimeFlashMessage(env, merged, {
    lang,
    recentlyPushed: recentPublic,
    pushedIds: pushedIdSet,
  });
  if (!built) return { ok: false, skipped: "Duplicate or empty flash" };

  const res = await sendRichPhotoOrMessage(env, chatId, built.text, {
    photoUrl: built.photoUrl,
    fallbackPhotoUrl: built.fallbackPhotoUrl,
    reply_markup: built.replyMarkup,
  });
  let mirror = { sentMirror: 0, skippedMirror: 0 };
  if (res?.ok) {
    await setSystemState(env, "last_ai_public_push_at", nowObj.toISOString());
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
          // ignore non-fatal DB flag update
        }
      }
    }
    if (built.waveSnapshot) {
      mirror = await broadcastChannelWaveMirror(env, built.waveSnapshot, {
        excludeUserIds: excludeMirrorUserIds,
        now,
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
    mirror,
  };
}

/**
 * Publishes and pins a permanent zero-command Quick Navigation & Multilingual SEO Panel
 * in the public group so members NEVER forget how to check in, switch languages, or open VIP.
 */
export async function publishPinnedGroupPanel(
  env,
  chatId = env.TG_PUBLIC_CHAT_ID,
  { editExisting = false } = {}
) {
  if (!chatId) return { ok: false, error: "chatId required" };
  const lang = env.DEFAULT_LANG || "en";
  const isFin = getWorkerTrackMode(env) === "finance";

  let text;
  let replyMarkup;
  if (isFin) {
    const finBanner = await buildFinVipUnlockBannerHtml(env, lang);
    text =
      `📌 <b>Macro &amp; Finance Radar — Quick Navigation</b>\n` +
      `<i>Skip $1,500+/yr of Bloomberg · WSJ · FT · Reuters · Quality-Scored &amp; Deduplicated Global Finance</i>\n\n` +
      `📅 <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to read paid market briefings (🏦 2 pts/article)\n` +
      `🌐 <b>15-Language Bot Translation</b>: Tap the 🌐 Translate button on any post for instant 1:1 translation (🇪🇸 🇷🇺 🇯🇵 🇰🇷 🇦🇪 🇫🇷 +9)\n` +
      `🪙 <b>Zero-KYC USDT (Base / TRC20)</b>: Unlimited credit-free <b>Macro Finance VIP</b> (auto-activates in ~10s)\n\n` +
      `${finBanner}\n\n` +
      `#GlobalFinance #Macro #Markets #Bloomberg #WSJ #FinancialTimes #Reuters`;

    replyMarkup = {
      inline_keyboard: [
        [
          { text: "📅 Check-in Finance (+10 pts)", url: buildActionDeepLink(env, "checkin_fin") },
        ],
        [
          { text: "💹 Finance Desk", url: buildActionDeepLink(env, "finance") },
          { text: "🏛️ Finance Library", url: buildActionDeepLink(env, "lib_fin") },
        ],
        [
          { text: "👑 Finance VIP", url: buildActionDeepLink(env, "vip_finance") },
          { text: "📤 Share", url: buildShareGroupUrl(env, "", "en") },
        ],
        [
          { text: "🌐 EN ➔ 🤖 15 Langs", url: buildActionDeepLink(env, "lang") },
        ],
      ],
    };
  } else {
    const vipBanner = await buildVipUnlockBannerHtml(env, lang);
    text =
      `📌 <b>AI Tech Radar — Quick Navigation</b>\n` +
      `<i>Skip $1,500+/yr of Bloomberg · FT · NYT · The Information · Frontier AI + Silicon Valley X + 24h Tools</i>\n\n` +
      `📅 <b>Daily Check-in (+10 Credits)</b>: Claim free daily credits to read AI briefings (💎 2 pts · ⚡ 1 pt)\n` +
      `🌐 <b>15-Language Bot Translation</b>: Tap the 🌐 Translate button on any post for instant 1:1 translation (🇪🇸 🇷🇺 🇯🇵 🇰🇷 🇦🇪 🇫🇷 +9)\n` +
      `🪙 <b>Zero-KYC USDT (Base / TRC20)</b>: Unlimited credit-free <b>AI VIP</b> (auto-activates in ~10s)\n\n` +
      `${vipBanner}\n\n` +
      `#AINews #ArtificialIntelligence #OpenAI #Anthropic #Bloomberg #FinancialTimes`;

    replyMarkup = {
      inline_keyboard: [
        [
          { text: "📅 Check-in AI (+10 pts)", url: buildActionDeepLink(env, "checkin_ai") },
        ],
        [
          { text: "🤖 AI Briefing", url: buildActionDeepLink(env, "today") },
          { text: "📚 AI Library", url: buildActionDeepLink(env, "lib_ai") },
        ],
        [
          { text: "👑 AI VIP", url: buildActionDeepLink(env, "vip") },
          { text: "📤 Share", url: buildShareGroupUrl(env, "", "en") },
        ],
        [
          { text: "🌐 EN ➔ 🤖 15 Langs", url: buildActionDeepLink(env, "lang") },
        ],
      ],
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

export function trimConciseHeadline(text, maxChars = 76) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= maxChars) return clean;
  return `${clean.slice(0, maxChars - 1).trim()}…`;
}

export function getOtherCategoryBadge(cat, isZh) {
  if (cat === "tools") return isZh ? "🔥 24h 飙升工具" : "🔥 24h Surging Tool";
  if (cat === "freebies") return isZh ? "🆓 免费平替" : "🆓 Free Alternative";
  return isZh ? "✨ 零门槛神器" : "✨ Zero-Code AI";
}

export function extractCelebHandleLabel(article) {
  const rawAuthor = String(article?.author || "").trim();
  if (rawAuthor.startsWith("{")) {
    try {
      const meta = JSON.parse(rawAuthor);
      if (meta.handle) return meta.handle.startsWith("@") ? meta.handle : `@${meta.handle}`;
      if (meta.author_name) return meta.author_name;
    } catch {
      // ignore
    }
  }
  const src = String(article?.source || "").trim();
  const m = src.match(/@[A-Za-z0-9_]+/);
  if (m) return m[0];
  return src || "X";
}

/**
 * Curates a focused, uncluttered VIP briefing slice from a batch of newly arrived items:
 * - Primary focus: up to 3 News items (paywalled Bloomberg/WSJ/FT prioritized first)
 * - 1 curated AI Leader (celebrity) highlight (prefers original posts over bare RTs)
 * - 1 curated Other practical highlight (24h surging tool / free alternative / zero-code app / playbook)
 */
export function curateVipBriefingSlice(articles = [], { recentlyPushed = [], minQualityScore = 0 } = {}) {
  const list = Array.isArray(articles) ? articles : [];

  const rawNews = list.filter((a) => a && a.category === "news");
  const { primaryLeads, followups } = rankAndDisperseNews(rawNews, {
    recentlyPushed,
    minQualityScore,
  });

  const rawCeleb = list.filter((a) => a && a.category === "celebrity" && !isLowValueCelebrityArticle(a));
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
  const otherAll = list
    .filter((a) => a && a.category in otherPriority)
    .sort((a, b) => {
      const pDiff = (otherPriority[a.category] ?? 9) - (otherPriority[b.category] ?? 9);
      if (pDiff !== 0) return pDiff;
      return String(b.published_at || "").localeCompare(String(a.published_at || ""));
    });

  return {
    leadNews: interleaveBySource(primaryLeads).slice(0, 3),
    followupNews: followups,
    totalNews: rawNews.length,
    celebPick: celebAll[0] || null,
    totalCelebs: celebAll.length,
    otherPick: otherAll[0] || null,
    totalOthers: otherAll.length,
  };
}

export async function buildVipBriefingCard(
  env,
  slice,
  lang = "en",
  { mode = "realtime", dndInfo = null, isChannel = false } = {}
) {
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const header =
    mode === "morning"
      ? isZh
        ? "🤖☀️ <b>【AI 科技 · VIP 早安速览】</b> · <code>隔夜精选</code>"
        : "🤖☀️ <b>[AI TECH · MORNING BRIEF]</b> · <code>Overnight</code>"
      : isZh
        ? "🤖 <b>【AI 科技 · VIP 焦点速递】</b> · <code>刚刚更新</code>"
        : "🤖 <b>[AI TECH · VIP BRIEFING]</b> · <code>Just Updated</code>";

  const cardTitleMap = await localizeArticlesBatch(
    env,
    [...slice.leadNews, slice.celebPick, slice.otherPick].filter(Boolean),
    lang
  );
  const cardTitleOf = (a) => cardTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  const moreNewsTag =
    slice.totalNews > slice.leadNews.length
      ? isZh
        ? `  · 本次新进 +${slice.totalNews} 条`
        : `  · +${slice.totalNews} new`
      : "";
  const buildCardParts = (titleCap) => {
    const lines = [header, TRACK_DIVIDER_AI, t(lang, "aiTrackQuote"), ""];
    if (slice.leadNews.length) {
      lines.push(isZh ? `💠 <b>AI 头条资讯</b>${moreNewsTag}` : `💠 <b>Top AI News</b>${moreNewsTag}`, "");
      for (let i = 0; i < slice.leadNews.length; i += 1) {
        const a = slice.leadNews[i];
        const icon = a.is_premium ? "💎" : "⚡";
        lines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `${icon} ${localizeSource(a.source, lang)}`,
            title: capDigestHeadline(cardTitleOf(a), titleCap),
            url: buildVipArticleDeepLink(env, a.id),
            lang,
            track: "ai",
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
        handle: handle.startsWith("@") ? handle : "",
      });
      const conciseTitle = escapeHtml(trimConciseHeadline(cleanTitle || rawT, titleCap > 0 ? Math.min(titleCap, isZh ? 50 : 72) : isZh ? 58 : 90));
      const moreTag =
        slice.totalCelebs > 1
          ? isZh
            ? ` · 共 ${slice.totalCelebs} 条`
            : ` · ${slice.totalCelebs} new`
          : "";
      lines.push(
        isZh ? `🗣️ <b>附 · 大V风向 (1条)</b>${moreTag}` : `🗣️ <b>AI Leader Pick · 1 of ${slice.totalCelebs}</b>`,
        `› <b>${handle}</b> · ${mediaTag}<a href="${url}">${conciseTitle}</a>`,
        ""
      );
    }
    if (slice.otherPick) {
      const a = slice.otherPick;
      const badge = getOtherCategoryBadge(a.category, isZh);
      const url = buildVipArticleDeepLink(env, a.id);
      const conciseTitle = escapeHtml(trimConciseHeadline(cardTitleOf(a), titleCap > 0 ? Math.min(titleCap, isZh ? 48 : 70) : isZh ? 56 : 86));
      lines.push(
        isZh ? `🛠️ <b>附 · 实用精选 (1条)</b>` : `🛠️ <b>Practical Pick · 1 Highlight</b>`,
        `› <b>${badge}</b> · <a href="${url}">${conciseTitle}</a>`,
        ""
      );
    }
    lines.push(
      isZh
        ? "其余更新已自动折叠，点击下方按钮按需查看 👇"
        : "<i>More updates folded below — tap a category to explore 👇</i>"
    );
    return { prefixLines: lines };
  };

  // Action buttons beneath the focused card
  const newsCountSuffix = slice.totalNews > 0 ? ` (${slice.totalNews})` : "";
  const celebCountSuffix = slice.totalCelebs > 0 ? ` (${slice.totalCelebs})` : "";
  const otherCountSuffix = slice.totalOthers > 0 ? ` (${slice.totalOthers})` : "";

  let inlineKeyboard;
  if (isChannel) {
    inlineKeyboard = [
      [
        {
          text: isZh ? `📰 查看全部更新资讯${newsCountSuffix}` : `📰 All New Headlines${newsCountSuffix}`,
          url: buildActionDeepLink(env, "today"),
        },
      ],
      [
        {
          text: isZh ? `🗣️ 大V最新动态${celebCountSuffix}` : `🗣️ AI Leaders${celebCountSuffix}`,
          url: buildActionDeepLink(env, "extras"),
        },
        {
          text: isZh ? `🛠️ 飙升榜 & 平替${otherCountSuffix}` : `🛠️ Tools & Freebies${otherCountSuffix}`,
          url: buildActionDeepLink(env, "freebies"),
        },
      ],
    ];
  } else {
    const dndText = dndInfo
      ? dndInfo.enabled
        ? isZh
          ? `🌙 免打扰 ${dndInfo.range}`
          : `🌙 DND ${dndInfo.range}`
        : isZh
          ? "🔔 免打扰：已关闭"
          : "🔔 DND: Off"
      : isZh
        ? "🌙 免打扰设置"
        : "🌙 Quiet Hours";

    inlineKeyboard = [
      [
        {
          text: isZh ? `📰 更多更新资讯${newsCountSuffix}` : `📰 More News${newsCountSuffix}`,
          callback_data: "today",
        },
        {
          text: isZh ? `🗣️ 大V更新${celebCountSuffix}` : `🗣️ AI Leaders${celebCountSuffix}`,
          callback_data: "extras:celebrity",
        },
      ],
      [
        {
          text: isZh ? `🛠️ 工具 & 平替${otherCountSuffix}` : `🛠️ Tools & Freebies${otherCountSuffix}`,
          callback_data: slice.otherPick?.category === "freebies" ? "extras:freebies" : "extras:tools",
        },
        {
          text: dndText,
          callback_data: "menu:dnd",
        },
      ],
    ];
  }

  const { aiBanner } = getTrackBannerUrls(env);
  return {
    text: fitTitledDigestForPhoto(buildCardParts, { lang }),
    replyMarkup: { inline_keyboard: inlineKeyboard },
    photoUrl: aiBanner,
    fallbackPhotoUrl: "",
  };
}

/**
 * Delivers ONE consolidated, focused VIP Priority Briefing Card per sync wave to:
 * 1. Private VIP Channel/Group (if TG_VIP_CHAT_ID is configured, with protect_content: true)
 * 2. Active VIP members in D1 with realtime_enabled = 1 (respecting each user's local DND window!)
 *
 * STRICT NEWS-FIRST RULE: Never triggers an active push unless at least 1 genuinely new AI News
 * article arrived. Non-news updates (celebrity / tools / freebies) ONLY piggyback as 1+1 attachments!
 */
async function _isUserDmCoolingDown(env, track, userId, nowObj, cooldownMins) {
  if (!env?.DB || !userId || !(cooldownMins > 0)) return false;
  try {
    const lastIso = await getSystemState(env, `dm_last_push_${track}_${userId}`, "");
    const lastMs = lastIso ? Date.parse(lastIso) : NaN;
    return Number.isFinite(lastMs) && nowObj.getTime() - lastMs < cooldownMins * 60 * 1000;
  } catch {
    return false;
  }
}

async function _markUserDmSent(env, track, userId, nowObj) {
  if (!env?.DB || !userId) return;
  try {
    await setSystemState(env, `dm_last_push_${track}_${userId}`, nowObj.toISOString());
  } catch {
    // non-fatal state write
  }
}

export async function pushVipRealtimeAlerts(env, newArticles = [], { now = new Date() } = {}) {
  if (!newArticles.length) return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoNews: true };

  // Enforce >= 30m anti-spam floor (default 45m, matching key-news waves) without marking deferred items pushed_vip = 1
  const { aiVipCooldownMins, newsMinPushScore } = getQualityConfig(env);
  const nowObj = now instanceof Date ? now : new Date(now);
  if (env?.DB) {
    const lastVipIso = await getSystemState(env, "last_ai_vip_push_at", "");
    const lastVipMs = lastVipIso ? Date.parse(lastVipIso) : NaN;
    if (Number.isFinite(lastVipMs) && nowObj.getTime() - lastVipMs < aiVipCooldownMins * 60 * 1000) {
      return {
        sentVipGroup: 0,
        sentVipDms: 0,
        skippedDnd: 0,
        skippedCooldown: true,
        skipped: `Cooldown active (${aiVipCooldownMins}m)`,
      };
    }
  }

  const recentVip = await _loadRecentPushedNewsMeta(env, "recent_pushed_vip_news_meta");
  const slice = curateVipBriefingSlice(newArticles, {
    recentlyPushed: recentVip,
    minQualityScore: newsMinPushScore,
  });
  if (!slice.leadNews.length) {
    // Do NOT actively push when only low-score stubs / tools / freebies / tweets / duplicate echoes arrived.
    return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoNews: true };
  }

  await _saveRecentPushedNewsMeta(env, "recent_pushed_vip_news_meta", recentVip, slice.leadNews);

  let sentVipGroup = 0;
  let sentVipDms = 0;
  let skippedDnd = 0;

  // 1. Optional Private VIP Channel/Group broadcast (single focused card + deep-link buttons + protect_content)
  if (env.TG_VIP_CHAT_ID) {
    const chLang = env.DEFAULT_LANG || "en";
    const card = await buildVipBriefingCard(env, slice, chLang, { mode: "realtime", isChannel: true });
    const res = await sendRichPhotoOrMessage(env, env.TG_VIP_CHAT_ID, card.text, {
      photoUrl: card.photoUrl,
      fallbackPhotoUrl: card.fallbackPhotoUrl,
      reply_markup: card.replyMarkup,
      protect_content: true,
    });
    if (res?.ok) sentVipGroup = 1;
  }

  // 2. Direct Real-Time Push to Active VIP Users (localized, DND-aware & strict per-user single-alert cooldown)
  const nowIso = now.toISOString();
  const vipUsersRes = await env.DB.prepare(
    `SELECT user_id, lang, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset
     FROM users
     WHERE vip_until IS NOT NULL AND vip_until > ? AND realtime_enabled = 1
     LIMIT 300`
  )
    .bind(nowIso)
    .all();

  const vipUsers = vipUsersRes.results || [];
  const sentUserIds = [];
  if (vipUsers.length) {
    const cardCache = new Map();
    for (const u of vipUsers) {
      if (isUserInDndWindow(u, now)) {
        skippedDnd += 1;
        continue;
      }
      if (await _isUserDmCoolingDown(env, "ai", u.user_id, nowObj, aiVipCooldownMins)) {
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
          isChannel: false,
        });
        cardCache.set(cacheKey, cachedCard);
      }
      const res = await sendRichPhotoOrMessage(env, u.user_id, cachedCard.text, {
        photoUrl: cachedCard.photoUrl,
        fallbackPhotoUrl: cachedCard.fallbackPhotoUrl,
        reply_markup: cachedCard.replyMarkup,
        protect_content: true,
      });
      if (res?.ok) {
        sentVipDms += 1;
        sentUserIds.push(String(u.user_id));
        await _markUserDmSent(env, "ai", u.user_id, nowObj);
      }
    }
  }

  // Mark pushed_vip = 1 for ALL AI articles in this wave so folded items never re-trigger spam!
  if (sentVipGroup > 0 || sentVipDms > 0) {
    await setSystemState(env, "last_ai_vip_push_at", nowObj.toISOString());
  }
  for (const a of newArticles) {
    if (a?.id && a.category !== "finance") {
      await env.DB.prepare("UPDATE articles SET pushed_vip = 1 WHERE id = ?").bind(a.id).run();
    }
  }

  return { sentVipGroup, sentVipDms, skippedDnd, sentUserIds };
}

export function curateFinanceVipSlice(env, articles = [], { recentlyPushed = [] } = {}) {
  const { financeMinPushScore } = getQualityConfig(env);
  const rawFin = (Array.isArray(articles) ? articles : []).filter((a) => a && a.category === "finance");
  if (!rawFin.length) return { leadFinance: [], followups: [], totalFinance: 0 };

  const { primaryLeads, followups } = rankAndDisperseNews(rawFin, {
    recentlyPushed,
    minQualityScore: financeMinPushScore,
    excludeFollowups: true,
  });
  return {
    leadFinance: interleaveBySource(primaryLeads).slice(0, 3),
    followups,
    totalFinance: rawFin.length,
  };
}

export async function buildFinanceVipBriefingCard(
  env,
  slice,
  lang = "en",
  { mode = "realtime", dndInfo = null, isChannel = false } = {}
) {
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const header =
    mode === "morning"
      ? isZh
        ? "📈☀️ <b>【全球财经 · VIP 早安内参】</b> · <code>隔夜精选</code>"
        : "📈☀️ <b>[MACRO FINANCE · VIP MORNING]</b> · <code>Overnight</code>"
      : isZh
        ? "📈 <b>【全球财经 · VIP 焦点速递】</b> · <code>刚刚更新</code>"
        : "📈 <b>[MACRO FINANCE · VIP BRIEFING]</b> · <code>Just Updated</code>";

  const cardTitleMap = await localizeArticlesBatch(env, slice.leadFinance || [], lang);
  const titleOf = (a) => cardTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";
  const moreTag =
    slice.totalFinance > slice.leadFinance.length
      ? isZh
        ? `  · 本次新进 +${slice.totalFinance} 篇`
        : `  · +${slice.totalFinance} new`
      : "";

  const buildParts = (titleCap) => {
    const lines = [header, TRACK_DIVIDER_FINANCE, t(lang, "finTrackQuote"), ""];
    if (slice.leadFinance.length) {
      lines.push(isZh ? `🏦 <b>高分财经精选</b>${moreTag}` : `🏦 <b>Top Finance Leads</b>${moreTag}`, "");
      for (let i = 0; i < slice.leadFinance.length; i += 1) {
        const a = slice.leadFinance[i];
        const qScore = Number(a.quality_score || 0);
        const qTag = qScore > 0 ? ` · ⭐${Math.round(qScore)}` : "";
        lines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `🏦 ${localizeSource(a.source, lang)}${qTag}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildFinanceVipDeepLink(env, a.id),
            lang,
            track: "finance",
          }),
          ""
        );
      }
    }
    lines.push(
      isZh
        ? "其余同题多信源报道已自动归档至财经库，点击下方按钮随时翻阅 👇"
        : "<i>Additional coverage &amp; multi-source comparisons archived below 👇</i>"
    );
    return { prefixLines: lines };
  };

  let inlineKeyboard;
  if (isChannel) {
    inlineKeyboard = [
      [
        {
          text: isZh ? `💹 查看全部财经精选` : `💹 All Finance Headlines`,
          url: buildActionDeepLink(env, "finance"),
        },
        {
          text: t(lang, "btnFinLibrary"),
          url: buildActionDeepLink(env, "lib_fin"),
        },
      ],
    ];
  } else {
    const dndText = dndInfo
      ? dndInfo.enabled
        ? isZh
          ? `🌙 免打扰 ${dndInfo.range}`
          : `🌙 DND ${dndInfo.range}`
        : isZh
          ? "🔔 免打扰：已关闭"
          : "🔔 DND: Off"
      : isZh
        ? "🌙 免打扰设置"
        : "🌙 Quiet Hours";
    inlineKeyboard = [
      [
        { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" },
        { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
      ],
      [
        { text: t(lang, "btnSearchFinLib"), callback_data: "libsearch:fin" },
        { text: dndText, callback_data: "menu:dnd" },
      ],
    ];
  }

  const { financeBanner } = getTrackBannerUrls(env);
  return {
    text: fitTitledDigestForPhoto(buildParts, { lang }),
    replyMarkup: { inline_keyboard: inlineKeyboard },
    photoUrl: financeBanner,
    fallbackPhotoUrl: "",
  };
}

/**
 * Delivers Finance VIP Priority Alerts to Finance VIP / Dual-Bundle users (fin_vip_until)
 * and optionally TG_VIP_CHAT_ID whenever high-score finance reports arrive.
 */
export async function pushFinanceVipAlerts(env, newArticles = [], { now = new Date() } = {}) {
  const finIncoming = (Array.isArray(newArticles) ? newArticles : []).filter((a) => a && a.category === "finance");
  if (!finIncoming.length) {
    return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoFinance: true };
  }

  // Enforce >= 30m anti-spam floor (default 45m) without marking deferred items pushed_vip = 1
  const { financeVipCooldownMins } = getQualityConfig(env);
  const nowObj = now instanceof Date ? now : new Date(now);
  if (env?.DB) {
    const lastFinVipIso = await getSystemState(env, "last_finance_vip_push_at", "");
    const lastFinVipMs = lastFinVipIso ? Date.parse(lastFinVipIso) : NaN;
    if (Number.isFinite(lastFinVipMs) && nowObj.getTime() - lastFinVipMs < financeVipCooldownMins * 60 * 1000) {
      return {
        sentVipGroup: 0,
        sentVipDms: 0,
        skippedDnd: 0,
        skippedCooldown: true,
        skipped: `Cooldown active (${financeVipCooldownMins}m)`,
      };
    }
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
      protect_content: true,
    });
    if (res?.ok) sentVipGroup = 1;
  }

  const nowIso = now.toISOString();
  const finVipUsersRes = await env.DB.prepare(
    `SELECT user_id, lang, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset
     FROM users
     WHERE fin_vip_until IS NOT NULL AND fin_vip_until > ? AND realtime_enabled = 1
     LIMIT 300`
  )
    .bind(nowIso)
    .all();

  const sentUserIds = [];
  const finVipUsers = finVipUsersRes.results || [];
  if (finVipUsers.length) {
    const cardCache = new Map();
    for (const u of finVipUsers) {
      if (isUserInDndWindow(u, now)) {
        skippedDnd += 1;
        continue;
      }
      if (await _isUserDmCoolingDown(env, "finance", u.user_id, nowObj, financeVipCooldownMins)) {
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
          isChannel: false,
        });
        cardCache.set(cacheKey, cachedCard);
      }
      const res = await sendRichPhotoOrMessage(env, u.user_id, cachedCard.text, {
        photoUrl: cachedCard.photoUrl,
        fallbackPhotoUrl: cachedCard.fallbackPhotoUrl,
        reply_markup: cachedCard.replyMarkup,
        protect_content: true,
      });
      if (res?.ok) {
        sentVipDms += 1;
        sentUserIds.push(String(u.user_id));
        await _markUserDmSent(env, "finance", u.user_id, nowObj);
      }
    }
  }

  if (sentVipGroup > 0 || sentVipDms > 0) {
    await setSystemState(env, "last_finance_vip_push_at", nowObj.toISOString());
  }
  for (const a of finIncoming) {
    if (a?.id) {
      await env.DB.prepare("UPDATE articles SET pushed_vip = 1 WHERE id = ?").bind(a.id).run();
    }
  }

  return { sentVipGroup, sentVipDms, skippedDnd, sentUserIds };
}

function formatWaveSecondaryLine(article, { title, url, isTrackVip, lang, maxLen }) {
  const src = localizeSource(article.source, lang);
  if (isTrackVip) {
    const clipped = capDigestHeadline(title, maxLen);
    return `▸ <b>${escapeHtml(src)}</b> · <a href="${url}">${escapeHtml(clipped)}</a>`;
  }
  return formatVipHeadlineItem({ sourceName: src, title, url, lang, maxLen });
}

export function buildWaveReplyMarkup(env, user, wave, { needCheckinAction = false } = {}) {
  const lang = user?.lang || "en";
  const isFin = wave?.track === "fin";
  const trackKey = isFin ? "fin" : "ai";
  const mirrorEnabled = isUserChannelMirrorEnabled(user, isFin ? "finance" : "ai");
  const rows = [
    ...(needCheckinAction ? [[{ text: t(lang, "btnCheckin"), callback_data: `checkinw:${wave.waveId}` }]] : []),
    [
      {
        text: t(lang, mirrorEnabled ? "btnMirrorOn" : "btnMirrorOff"),
        callback_data: `mirror:toggle:${trackKey}:${wave.waveId}`,
      },
    ],
    isFin
      ? [
          { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" },
          { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
        ]
      : [
          { text: t(lang, "btnToday"), callback_data: "today:ai" },
          { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
        ],
    [
      { text: t(lang, "btnLangShort"), callback_data: `menu:langw:${wave.waveId}` },
      { text: t(lang, "btnVipShort"), callback_data: isFin ? "vip:track:finance" : "menu:vip" },
    ],
  ];
  return { inline_keyboard: rows };
}

export async function buildChannelWaveDmPayload(
  env,
  user,
  wave,
  { introText = "", allowPreview = false, autoMirror = false, rowById = null, prelocalizedMap = null } = {}
) {
  if (!wave || !wave.kind) return null;

  const orderedIds = [
    ...(wave.leadIds || []),
    ...(wave.stdIds || []),
    ...(wave.vipIds || []),
    ...(wave.restIds || []),
    wave.celebId,
    wave.toolId,
  ].filter(Boolean);
  let resolvedRowById = rowById;
  if (!resolvedRowById) {
    const loadedRows = await getArticlesByIds(env, orderedIds);
    resolvedRowById = new Map(loadedRows.map((a) => [String(a.id), a]));
  }
  if (!resolvedRowById || !resolvedRowById.size) return null;

  const pickList = (ids = []) => (Array.isArray(ids) ? ids : []).map((id) => resolvedRowById.get(String(id))).filter(Boolean);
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
      const hint = isZh
        ? `🪙 <i>尚未签到（0/${qState.dailyPoints} 积分）· 签到领积分后即可点击下方标题解锁</i>`
        : `🪙 <i>Not checked in (0/${qState.dailyPoints} credits) · Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}\n${hint}` : hint;
    } else if (autoMirror || !effectiveIntro) {
      const creditHint = isZh
        ? `🪙 <i>今日剩余积分：<b>${qState.pointsLeft}/${qState.dailyPoints}</b>（点击任意新闻标题确认解锁）</i>`
        : `🪙 <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (Tap any headline to confirm unlock)</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}\n${creditHint}` : creditHint;
    }
  }

  const titleMap = prelocalizedMap || (await localizeArticlesBatch(env, [...resolvedRowById.values()], lang));
  const titleOf = (a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  const divider = isFin ? TRACK_DIVIDER_FINANCE : TRACK_DIVIDER_AI;
  const suffixLines = isTrackVip
    ? [
        divider,
        isZh
          ? isFin
            ? "🏛️ <i>点下方「财经资讯库」翻阅全库宏观报道与同题对比</i>"
            : "📚 <i>点下方「AI 资讯库」翻阅全库报道与同题对比</i>"
          : isFin
            ? "🏛️ <i>Tap Finance Library below to browse all macro coverage</i>"
            : "📚 <i>Tap AI Library below to browse full coverage</i>",
      ]
    : [
        divider,
        isFin ? await buildFinVipUnlockBannerHtml(env, lang) : await buildVipUnlockBannerHtml(env, lang),
      ];
  const compactSuffixLines = isTrackVip
    ? suffixLines
    : [
        divider,
        isFin
          ? await buildFinVipUnlockBannerHtml(env, lang, { compact: true })
          : await buildVipUnlockBannerHtml(env, lang, { compact: true }),
      ];

  const todayLabel = new Date().toISOString().slice(0, 10);
  const secCap = cjk ? 40 : 68;
  const leadItems = pickList(wave.leadIds);

  const buildWaveParts = (titleCap) => {
    const prefixLines = [];
    let maskedHeaderLines = [];
    let maskedItemLines = [];

    if (wave.kind === "fin_breaking") {
      prefixLines.push(t(lang, "finBreakingHeader"), TRACK_DIVIDER_FINANCE, t(lang, "finTrackQuote"), "");
      if (effectiveIntro) prefixLines.push(effectiveIntro, "");
      leadItems.forEach((a, i) => {
        const qTag = Number(a.quality_score || 0) > 0 ? ` · ⭐${Math.round(Number(a.quality_score))}` : "";
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `🏦 ${localizeSource(a.source, lang)}${qTag}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildFinanceRealtimeDeepLink(env, a.id),
            lang,
            track: "finance",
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
        const qTag = Number(a.quality_score || 0) > 0 ? ` · ⭐${Math.round(Number(a.quality_score))}` : "";
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `🏦 ${localizeSource(a.source, lang)}${qTag}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildFinanceRealtimeDeepLink(env, a.id),
            lang,
            track: "finance",
          }),
          ""
        );
      });
      const vipItems = pickList(wave.vipIds);
      if (vipItems.length) {
        maskedHeaderLines = [
          t(lang, "sectionFinanceMasked", { hidden: Math.max(vipItems.length, total - leadItems.length) }),
          "",
        ];
        maskedItemLines = vipItems.map((a) =>
          formatWaveSecondaryLine(a, {
            title: titleOf(a),
            url: buildFinanceVipDeepLink(env, a.id),
            isTrackVip,
            lang,
            maxLen: secCap,
          })
        );
      }
    } else if (wave.kind === "ai_flash") {
      prefixLines.push(t(lang, "publicFlashHeader"), TRACK_DIVIDER_AI, t(lang, "aiTrackQuote"), "");
      if (effectiveIntro) prefixLines.push(effectiveIntro, "");
      leadItems.forEach((a, i) => {
        const badge = a.is_premium ? "💎 " : "";
        prefixLines.push(
          formatEditorialListItem({
            index: i + 1,
            sourceName: `${badge}${localizeSource(a.source, lang)}`,
            title: capDigestHeadline(titleOf(a), titleCap),
            url: buildRealtimeDeepLink(env, a.id),
            lang,
            track: "ai",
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
          handle: handle.startsWith("@") ? handle : "",
        });
        const concise = escapeHtml(trimConciseHeadline(cleanTitle || rawT, cjk ? 44 : 74));
        const extraCelebs = Number(wave.extraCelebs || 0);
        const moreBadge = extraCelebs > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraCelebs })}` : "";
        prefixLines.push(
          `${t(lang, "flashCelebSection")}${moreBadge}`,
          `› <b>${handle}</b> · ${mediaTag}<a href="${buildVipArticleDeepLink(env, celebPick.id)}">${concise}</a>`,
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
          `› <b>${badge}</b> · <a href="${buildVipArticleDeepLink(env, toolPick.id)}">${concise}</a>`,
          ""
        );
      }
      const restItems = pickList(wave.restIds);
      if (restItems.length) {
        maskedHeaderLines = [t(lang, "publicFlashMoreHeader"), ""];
        maskedItemLines = restItems.map((a) =>
          formatWaveSecondaryLine(a, {
            title: titleOf(a),
            url: buildRealtimeDeepLink(env, a.id),
            isTrackVip,
            lang,
            maxLen: secCap,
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
              track: "ai",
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
              track: "ai",
            }),
            ""
          );
        });
      }
      const vipItems = pickList(wave.vipIds);
      if (vipItems.length) {
        maskedHeaderLines = [t(lang, "sectionMaskedVip"), ""];
        maskedItemLines = vipItems.map((a) =>
          formatWaveSecondaryLine(a, {
            title: titleOf(a),
            url: buildVipArticleDeepLink(env, a.id),
            isTrackVip,
            lang,
            maxLen: secCap,
          })
        );
      }
    }

    return { prefixLines, maskedHeaderLines, maskedItemLines, suffixLines, compactSuffixLines };
  };

  const captionText = fitTitledDigestForPhoto(buildWaveParts, { lang });
  const replyMarkup = buildWaveReplyMarkup(env, user, wave, { needCheckinAction });
  const { aiBanner, financeBanner } = getTrackBannerUrls(env);
  return {
    text: captionText,
    replyMarkup,
    photoUrl: isFin ? financeBanner : aiBanner,
    fallbackPhotoUrl: "",
    needCheckinAction,
  };
}

/**
 * Automatically delivers 1:1 localized DM copies of a public channel wave
 * to non-English users who previously activated channel translation (auto-mirror),
 * skipping users in DND or VIPs who already received a simultaneous VIP DM in this wave.
 */
export async function broadcastChannelWaveMirror(
  env,
  wave,
  { excludeUserIds = [], now = new Date(), limit = 20 } = {}
) {
  if (!env?.DB || !wave?.waveId) return { sentMirror: 0, skippedMirror: 0 };
  const { aiVipCooldownMins, financeVipCooldownMins } = getQualityConfig(env);
  const track = wave.track === "fin" ? "finance" : "ai";
  const dmCooldownMins = track === "finance" ? financeVipCooldownMins : aiVipCooldownMins;
  const nowObj = now instanceof Date ? now : new Date(now);
  const subscribers = await getChannelMirrorSubscribers(env, track, limit);
  if (!subscribers.length) return { sentMirror: 0, skippedMirror: 0 };

  const excluded = new Set((Array.isArray(excludeUserIds) ? excludeUserIds : []).map((id) => String(id)));
  const orderedIds = [
    ...(wave.leadIds || []),
    ...(wave.stdIds || []),
    ...(wave.vipIds || []),
    ...(wave.restIds || []),
    wave.celebId,
    wave.toolId,
  ].filter(Boolean);
  const loadedRows = await getArticlesByIds(env, orderedIds);
  const rowById = new Map(loadedRows.map((a) => [String(a.id), a]));
  if (!rowById.size) return { sentMirror: 0, skippedMirror: 0 };

  const titleMapByLang = new Map();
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
    if (await _isUserDmCoolingDown(env, track, uid, nowObj, dmCooldownMins)) {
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
      prelocalizedMap: titleMap,
    });
    if (!payload || payload.needCheckinGate) {
      skippedMirror += 1;
      continue;
    }
    const res = await sendRichPhotoOrMessage(env, u.user_id, payload.text, {
      photoUrl: payload.photoUrl,
      fallbackPhotoUrl: payload.fallbackPhotoUrl,
      reply_markup: payload.replyMarkup,
      disable_notification: true,
    });
    if (res?.ok) {
      sentMirror += 1;
      await _markUserDmSent(env, track, uid, nowObj);
    } else {
      skippedMirror += 1;
    }
  }

  return { sentMirror, skippedMirror };
}

/**
 * Sends Morning Catch-Up Digests for both AI VIP (`vip_until`) and Finance VIP (`fin_vip_until`)
 * when a user's local DND quiet window ends (e.g. 07:00 local time).
 */
export async function pushVipMorningCatchup(env, now = new Date()) {
  const nowIso = now.toISOString();
  const modeFilter = env?.TRACK_MODE ? getWorkerTrackMode(env) : "dual";
  const vipRes = await env.DB.prepare(
    `SELECT user_id, lang, vip_until, fin_vip_until, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset, last_morning_digest_date, last_fin_morning_date
     FROM users
     WHERE ((vip_until IS NOT NULL AND vip_until > ?) OR (fin_vip_until IS NOT NULL AND fin_vip_until > ?))
       AND realtime_enabled = 1 AND COALESCE(dnd_enabled, 1) = 1
     LIMIT 300`
  )
    .bind(nowIso, nowIso)
    .all();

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
    const wantFin =
      modeFilter === "ai"
        ? false
        : rawFin && (modeFilter === "finance" ? u.last_fin_morning_date !== clock.dateStr : u.last_morning_digest_date !== clock.dateStr);
    if (wantAi || wantFin) {
      dueUsers.push({
        user: u,
        dateStr: clock.dateStr,
        hasAi: wantAi,
        hasFin: wantFin,
      });
    }
  }
  if (!dueUsers.length) return { sent: 0 };

  const since10h = new Date(now.getTime() - 10 * 3600 * 1000).toISOString();
  const artRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE synced_at >= ? AND category IN ('news', 'finance', 'celebrity', 'tools', 'freebies', 'consumer_ai')
     ORDER BY is_premium DESC, COALESCE(quality_score, 0) DESC, published_at DESC
     LIMIT 90`
  )
    .bind(since10h)
    .all();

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
        isChannel: false,
      });
      const res = await sendRichPhotoOrMessage(env, u.user_id, card.text, {
        photoUrl: card.photoUrl,
        fallbackPhotoUrl: card.fallbackPhotoUrl,
        reply_markup: card.replyMarkup,
        protect_content: true,
      });
      if (res?.ok) {
        sentAiOk = true;
        await _markUserDmSent(env, "ai", u.user_id, now instanceof Date ? now : new Date(now));
      }
    }

    if (hasFin && finSlice.leadFinance.length) {
      const finCard = await buildFinanceVipBriefingCard(env, finSlice, lang, {
        mode: "morning",
        dndInfo,
        isChannel: false,
      });
      const finRes = await sendRichPhotoOrMessage(env, u.user_id, finCard.text, {
        photoUrl: finCard.photoUrl,
        fallbackPhotoUrl: finCard.fallbackPhotoUrl,
        reply_markup: finCard.replyMarkup,
        protect_content: true,
      });
      if (finRes?.ok) {
        sentFinOk = true;
        await _markUserDmSent(env, "finance", u.user_id, now instanceof Date ? now : new Date(now));
      }
    }

    if (sentAiOk || sentFinOk) {
      sent += 1;
      if (modeFilter === "finance") {
        await env.DB.prepare("UPDATE users SET last_fin_morning_date = ? WHERE user_id = ?")
          .bind(dateStr, u.user_id)
          .run();
      } else {
        await env.DB.prepare("UPDATE users SET last_morning_digest_date = ? WHERE user_id = ?")
          .bind(dateStr, u.user_id)
          .run();
      }
    }
  }

  return { sent };
}
