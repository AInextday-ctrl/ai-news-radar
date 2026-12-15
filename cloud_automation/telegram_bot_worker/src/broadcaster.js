/**
 * Group digest broadcaster, Telegram Multi-Language SEO hashtag generator,
 * hard-masked VIP teaser builder, Pinned Navigation Panel, and VIP real-time push engine.
 */

import { getQuotas } from "./config.js";
import {
  formatDndWindowLabel,
  getSystemState,
  getTodayLockedStats,
  getTodayOrderedBriefing,
  getUserDndConfig,
  getUserLocalClock,
  isUserInDndWindow,
  setSystemState,
} from "./db.js";
import {
  formatEditorialListItem,
  formatMaskedTeaserItem,
  stripRedundantTweetPrefix,
} from "./formatter.js";
import { extractTeaserPrefix, localizeSource, t } from "./i18n.js";
import { rankAndDisperseNews } from "./ranker.js";
import { escapeHtml, pinChatMessage, sendMessage } from "./telegram.js";
import { getLocalizedArticle } from "./translator.js";

export function buildArticleDeepLink(env, articleId) {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  return `https://t.me/${bot}?start=art_${articleId}`;
}

export function buildRealtimeDeepLink(env, articleId) {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  return `https://t.me/${bot}?start=rt_${articleId}`;
}

export function buildVipArticleDeepLink(env, articleId) {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  return `https://t.me/${bot}?start=vip_${articleId}`;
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
  const pubHandle = String(env.TG_PUBLIC_CHAT_ID || "@AINewsRadarDaily").replace(/^@/, "");
  const groupUrl = `https://t.me/${pubHandle}`;
  const prefixMap = {
    "zh-hans": "📡 AI 情报雷达 · 免墙直读彭博/WSJ/FT 深度 + 硅谷大V + 24h工具榜（同题不刷屏 · 每日免费2+5）",
    "zh-hant": "📡 AI 情報雷達 · 免牆直讀彭博/WSJ/FT 深度 + 矽谷大V + 24h工具榜（同題不刷屏 · 每日免費2+5）",
    ru: "📡 AI News Radar · ИИ без пейволлов (Bloomberg/WSJ/FT) + Топ-инструменты 24ч",
    es: "📡 AI News Radar · IA sin muros de pago (Bloomberg/WSJ/FT) + Top herramientas 24h",
    ja: "📡 AI News Radar · 有料壁なしでAI速報（Bloomberg/WSJ/FT）＋24h急上昇ツール",
  };
  const prefix =
    prefixMap[lang] ||
    "📡 AI News Radar · Skip $1,500+/yr Bloomberg/WSJ/FT Paywalls · 100% AI Signal (Free Daily 2+5)";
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
  const baseTags = [
    "#AINews",
    "#AI资讯",
    "#НовостиИИ",
    "#NoticiasIA",
    "#AIニュース",
  ];
  const dynamic = new Set();
  const joined = articles
    .map((a) => `${a.source || ""} ${a.title_en || ""}`)
    .join(" ")
    .toLowerCase();

  const entityMap = [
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
    if (joined.includes(kw) && dynamic.size < 4) {
      dynamic.add(tag);
    }
  }
  return [...baseTags, ...dynamic].join(" ");
}

export async function buildVipUnlockBannerHtml(env, lang = "en") {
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
  blocks.push(t(lang, "vipBannerExtrasLine"));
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

  const lines = [
    t(lang, "digestHeader", { slotLabel: escapeHtml(slotLabel) }),
    "<code>────────────────────────</code>",
    "",
  ];

  if (freePremium.length) {
    lines.push(t(lang, "sectionPremiumFree", { n: quotas.premium }), "");
    for (let i = 0; i < freePremium.length; i += 1) {
      const a = freePremium[i];
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: localizeSource(a.source, lang),
          title: loc.title,
          url: buildArticleDeepLink(env, a.id),
          lang,
        }),
        ""
      );
    }
  }

  if (freeStandard.length) {
    lines.push(t(lang, "sectionStandardFree", { n: quotas.standard }), "");
    for (let i = 0; i < freeStandard.length; i += 1) {
      const a = freeStandard[i];
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(
        formatEditorialListItem({
          index: freePremium.length + i + 1,
          sourceName: localizeSource(a.source, lang),
          title: loc.title,
          url: buildArticleDeepLink(env, a.id),
          lang,
        }),
        ""
      );
    }
  }

  // Non-VIP masked preview block: neutral gray redacted bar (`<code>░░░░</code>`)
  if (maskedTeasers.length) {
    lines.push(t(lang, "sectionMaskedVip"), "");
    for (const a of maskedTeasers) {
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(
        formatMaskedTeaserItem({
          sourceName: localizeSource(a.source, lang),
          visibleSnippet: extractTeaserPrefix(loc.title, lang),
          url: buildVipArticleDeepLink(env, a.id),
          lang,
        })
      );
    }
    lines.push("");
  }

  lines.push("<code>────────────────────────</code>");
  lines.push(await buildVipUnlockBannerHtml(env, lang));
  lines.push("");
  lines.push(buildMultilingualSeoHashtags([...freePremium, ...freeStandard, ...maskedTeasers]));

  const leadHint = (freePremium[0] || freeStandard[0])
    ? (lang === "zh-hans" ? (freePremium[0] || freeStandard[0]).title_zh : (freePremium[0] || freeStandard[0]).title_en) || ""
    : "";
  const shareLabel = getLocalizedShareLabel(lang, false);

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
        { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") },
      ],
      [
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
        { text: shareLabel, url: buildShareGroupUrl(env, leadHint, lang) },
      ],
    ],
  };

  return { text: lines.join("\n"), replyMarkup };
}

export async function pushPublicScheduledDigest(env, slotLabel = "Daily AI Briefing", langOverride = null) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  const targetLang = langOverride || env.DEFAULT_LANG || "en";
  const built = await buildPublicDigestMessage(env, { lang: targetLang, slotLabel });
  if (!built) return { ok: false, skipped: "No articles available" };

  const res = await sendMessage(env, chatId, built.text, {
    reply_markup: built.replyMarkup,
  });
  return { ok: Boolean(res?.ok), message_id: res?.result?.message_id, lang: targetLang };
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

/**
 * Real-Time Public Group Flash (keeps the newly launched group active every sync wave!):
 * - Ranks stories by media authority and clusters identical breaking events
 * - First 3 items: strictly 3 DISTINCT stories led by the highest-authority outlet
 * - Items 4+: remaining stories + secondary outlets covering the same event in reverse order, hard-masked (`░░░░`)
 * - ALL links use `start=rt_<id>` so ONLY VIP members can view full details when clicking;
 *   non-VIPs are shown a clean VIP upgrade card (+ Free Daily 2+5 Check-in fallback).
 */
export async function buildPublicRealtimeFlashMessage(
  env,
  articles = [],
  { lang = "en", recentlyPushed = [] } = {}
) {
  const candidates = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && a.category === "news"
  );
  if (!candidates.length) return null;

  const { primaryLeads, followups } = rankAndDisperseNews(candidates, {
    recentlyPushed,
  });
  if (!primaryLeads.length) return null;

  const top3 = primaryLeads.slice(0, 3);
  const rest = [...primaryLeads.slice(3), ...followups].slice(0, 5);
  const newsOnly = [...top3, ...rest];

  const lines = [
    t(lang, "publicFlashHeader"),
    "<code>────────────────────────</code>",
    "",
  ];

  for (let i = 0; i < top3.length; i += 1) {
    const a = top3[i];
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const badge = a.is_premium ? "💎 " : "";
    lines.push(
      formatEditorialListItem({
        index: i + 1,
        sourceName: `${badge}${localizeSource(a.source, lang)}`,
        title: loc.title,
        url: buildRealtimeDeepLink(env, a.id),
        lang,
      }),
      ""
    );
  }

  if (rest.length) {
    lines.push(t(lang, "publicFlashMoreHeader"), "");
    for (const a of rest) {
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(
        formatMaskedTeaserItem({
          sourceName: localizeSource(a.source, lang),
          visibleSnippet: extractTeaserPrefix(loc.title, lang),
          url: buildRealtimeDeepLink(env, a.id),
          lang,
        })
      );
    }
    lines.push("");
  }

  lines.push("<code>────────────────────────</code>");
  lines.push(await buildVipUnlockBannerHtml(env, lang));
  lines.push("");
  lines.push(buildMultilingualSeoHashtags(newsOnly));

  const flashHint = top3[0] ? (lang === "zh-hans" ? top3[0].title_zh : top3[0].title_en) || "" : "";
  const shareLabel = getLocalizedShareLabel(lang, true);

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
      ],
      [
        { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") },
        { text: shareLabel, url: buildShareGroupUrl(env, flashHint, lang) },
      ],
    ],
  };

  return { text: lines.join("\n"), replyMarkup, count: newsOnly.length, leadArticles: top3 };
}

export async function pushPublicRealtimeFlash(env, newArticles = []) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  let candidates = newArticles.filter((a) => a && a.category === "news");
  if (!candidates.length) {
    return { ok: false, skipped: "No new news articles" };
  }

  const recentPublic = await _loadRecentPushedNewsMeta(env, "recent_pushed_public_news_meta");
  const lang = env.DEFAULT_LANG || "en";
  const built = await buildPublicRealtimeFlashMessage(env, candidates, {
    lang,
    recentlyPushed: recentPublic,
  });
  if (!built) return { ok: false, skipped: "Duplicate or empty flash" };

  const res = await sendMessage(env, chatId, built.text, {
    reply_markup: built.replyMarkup,
  });
  if (res?.ok) {
    await _saveRecentPushedNewsMeta(
      env,
      "recent_pushed_public_news_meta",
      recentPublic,
      built.leadArticles || []
    );
  }
  return { ok: Boolean(res?.ok), message_id: res?.result?.message_id, count: built.count };
}

/**
 * Publishes and pins a permanent zero-command Quick Navigation & Multilingual SEO Panel
 * in the public group so members NEVER forget how to check in, switch languages, or open VIP.
 */
export async function publishPinnedGroupPanel(env, chatId = env.TG_PUBLIC_CHAT_ID) {
  if (!chatId) return { ok: false, error: "chatId required" };
  const lang = env.DEFAULT_LANG || "en";
  const vipBanner = await buildVipUnlockBannerHtml(env, lang);

  const text =
    `${t(lang, "pinnedGroupPanel")}\n\n` +
    `🇨🇳 <b>中文：</b>1 个频道替代 <b>Bloomberg / WSJ / FT</b> 高价订阅｜同题不刷屏｜点下方按钮每日免费领 2+5 完整图文与 5W1H 要点。\n` +
    `🇷🇺 <b>Русский:</b> Один канал вместо платных Bloomberg/WSJ/FT — все новости ИИ без дублей, перевод на 15 языков и топ-инструменты.\n` +
    `🇪🇸 <b>Español:</b> Un canal en lugar de suscripciones a Bloomberg/WSJ/FT — solo IA sin ruido y lectura directa en tu idioma.\n` +
    `🇯🇵 <b>日本語：</b>Bloomberg/WSJ/FTの有料AI記事を壁なしで直読｜重複なし・15言語翻訳・毎日2+5無料。\n\n` +
    `${vipBanner}\n\n` +
    `#AINews #AI资讯 #НовостиИИ #NoticiasIA #AIニュース #Bloomberg #WSJ #OpenAI #AITools`;

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: "📅 Daily Check-in / 每日签到 (2+5)", url: buildActionDeepLink(env, "checkin") },
      ],
      [
        { text: "📰 Today 2+5 / 今日精选", url: buildActionDeepLink(env, "today") },
        { text: "🌐 Language / 切换语言", url: buildActionDeepLink(env, "lang") },
      ],
      [
        { text: "👑 Unlock VIP / 开通 VIP (USDT)", url: buildActionDeepLink(env, "vip") },
        { text: "📤 Share Channel / 分享频道", url: buildShareGroupUrl(env, "", "en") },
      ],
    ],
  };

  const sent = await sendMessage(env, chatId, text, { reply_markup: replyMarkup });
  if (sent?.ok && sent.result?.message_id) {
    await pinChatMessage(env, chatId, sent.result.message_id, true);
    await setSystemState(env, `pinned_panel_${chatId}`, String(sent.result.message_id));
  }
  return sent;
}

function trimConciseHeadline(text, maxChars = 76) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= maxChars) return clean;
  return `${clean.slice(0, maxChars - 1).trim()}…`;
}

function getOtherCategoryBadge(cat, isZh) {
  if (cat === "tools") return isZh ? "🔥 24h 飙升工具" : "🔥 24h Surging Tool";
  if (cat === "freebies") return isZh ? "🆓 免费平替" : "🆓 Free Alternative";
  return isZh ? "✨ 零门槛神器" : "✨ Zero-Code AI";
}

function extractCelebHandleLabel(article) {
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
export function curateVipBriefingSlice(articles = [], { recentlyPushed = [] } = {}) {
  const list = Array.isArray(articles) ? articles : [];

  const rawNews = list.filter((a) => a && a.category === "news");
  const { primaryLeads, followups } = rankAndDisperseNews(rawNews, { recentlyPushed });

  const celebAll = list
    .filter((a) => a && a.category === "celebrity")
    .sort((a, b) => {
      const aRt = /\bRT\s+@/i.test(String(a.title_en || a.title_zh || "")) ? 1 : 0;
      const bRt = /\bRT\s+@/i.test(String(b.title_en || b.title_zh || "")) ? 1 : 0;
      if (aRt !== bRt) return aRt - bRt;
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
    leadNews: primaryLeads.slice(0, 3),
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
        ? "☀️ <b>VIP 早安速览</b> · 隔夜更新精选"
        : "☀️ <b>VIP Morning Catch-Up</b> · Overnight Highlights"
      : isZh
        ? "⚡ <b>VIP 焦点速递</b> · 刚刚更新"
        : "⚡ <b>VIP Priority Briefing</b> · Just Updated";

  const lines = [header, "<code>────────────────────────</code>", ""];

  // 1. Primary Focus: News (up to 3 items, paywall first)
  if (slice.leadNews.length) {
    const moreNewsTag =
      slice.totalNews > slice.leadNews.length
        ? isZh
          ? `  · 本次新进 +${slice.totalNews} 条`
          : `  · +${slice.totalNews} new`
        : "";
    lines.push(isZh ? `📰 <b>头条资讯</b>${moreNewsTag}` : `📰 <b>Top AI News</b>${moreNewsTag}`, "");
    for (let i = 0; i < slice.leadNews.length; i += 1) {
      const a = slice.leadNews[i];
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      const icon = a.is_premium ? "💎" : "⚡";
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `${icon} ${localizeSource(a.source, lang)}`,
          title: loc.title,
          url: buildVipArticleDeepLink(env, a.id),
          lang,
        }),
        ""
      );
    }
  }

  // 2. Curated AI Leader (strictly 1 highlight, attached to news only)
  if (slice.celebPick) {
    const a = slice.celebPick;
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const handle = escapeHtml(extractCelebHandleLabel(a));
    const url = buildVipArticleDeepLink(env, a.id);
    const cleanTitle = stripRedundantTweetPrefix(loc.title, {
      name: handle.replace(/^@/, ""),
      handle: handle.startsWith("@") ? handle : "",
    });
    const conciseTitle = escapeHtml(trimConciseHeadline(cleanTitle || loc.title, isZh ? 58 : 90));
    const moreTag =
      slice.totalCelebs > 1
        ? isZh
          ? ` · 共 ${slice.totalCelebs} 条`
          : ` · ${slice.totalCelebs} new`
        : "";
    lines.push(
      isZh ? `🗣️ <b>附 · 大V风向 (1条)</b>${moreTag}` : `🗣️ <b>AI Leader Pick · 1 of ${slice.totalCelebs}</b>`,
      `› <b>${handle}</b> · <a href="${url}">${conciseTitle}</a>`,
      ""
    );
  }

  // 3. Curated Practical / Other Update (strictly 1 highlight, attached to news only)
  if (slice.otherPick) {
    const a = slice.otherPick;
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const badge = getOtherCategoryBadge(a.category, isZh);
    const url = buildVipArticleDeepLink(env, a.id);
    const conciseTitle = escapeHtml(trimConciseHeadline(loc.title, isZh ? 56 : 86));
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

  return {
    text: lines.join("\n"),
    replyMarkup: { inline_keyboard: inlineKeyboard },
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
export async function pushVipRealtimeAlerts(env, newArticles = [], { now = new Date() } = {}) {
  if (!newArticles.length) return { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0, skippedNoNews: true };

  const recentVip = await _loadRecentPushedNewsMeta(env, "recent_pushed_vip_news_meta");
  const slice = curateVipBriefingSlice(newArticles, { recentlyPushed: recentVip });
  if (!slice.leadNews.length) {
    // Do NOT actively push when only tools / freebies / tweets / duplicate echoes arrived.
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
    const res = await sendMessage(env, env.TG_VIP_CHAT_ID, card.text, {
      reply_markup: card.replyMarkup,
      protect_content: true,
    });
    if (res?.ok) sentVipGroup = 1;
  }

  // 2. Direct Real-Time Push to Active VIP Users (localized & DND-aware)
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
  if (vipUsers.length) {
    const textByLang = new Map();
    for (const u of vipUsers) {
      if (isUserInDndWindow(u, now)) {
        skippedDnd += 1;
        continue;
      }
      const lang = u.lang || "en";
      const dndInfo = formatDndWindowLabel(u);
      const card = await buildVipBriefingCard(env, slice, lang, {
        mode: "realtime",
        dndInfo,
        isChannel: false,
      });
      if (!textByLang.has(lang)) {
        textByLang.set(lang, card.text);
      }
      const res = await sendMessage(env, u.user_id, textByLang.get(lang), {
        reply_markup: card.replyMarkup,
        protect_content: true,
      });
      if (res?.ok) sentVipDms += 1;
    }
  }

  // Mark pushed_vip = 1 for ALL articles in this wave so folded items never re-trigger spam!
  for (const a of newArticles) {
    if (a?.id) {
      await env.DB.prepare("UPDATE articles SET pushed_vip = 1 WHERE id = ?").bind(a.id).run();
    }
  }

  return { sentVipGroup, sentVipDms, skippedDnd };
}

/**
 * Sends a single crisp Morning Catch-Up Digest when a VIP user's local DND quiet window ends
 * (e.g., at 07:00 local time), summarizing overnight updates that arrived while they slept.
 */
export async function pushVipMorningCatchup(env, now = new Date()) {
  const nowIso = now.toISOString();
  const vipRes = await env.DB.prepare(
    `SELECT user_id, lang, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset, last_morning_digest_date
     FROM users
     WHERE vip_until IS NOT NULL AND vip_until > ? AND realtime_enabled = 1 AND COALESCE(dnd_enabled, 1) = 1
     LIMIT 300`
  )
    .bind(nowIso)
    .all();

  const users = vipRes.results || [];
  if (!users.length) return { sent: 0 };

  const dueUsers = [];
  for (const u of users) {
    const cfg = getUserDndConfig(u);
    if (!cfg.enabled || cfg.startHour === cfg.endHour) continue;
    const clock = getUserLocalClock(u, now);
    if (clock.hour === cfg.endHour && clock.minute < 15 && u.last_morning_digest_date !== clock.dateStr) {
      dueUsers.push({ user: u, dateStr: clock.dateStr });
    }
  }
  if (!dueUsers.length) return { sent: 0 };

  const since10h = new Date(now.getTime() - 10 * 3600 * 1000).toISOString();
  const artRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE synced_at >= ? AND category IN ('news', 'celebrity', 'tools', 'freebies', 'consumer_ai')
     ORDER BY is_premium DESC, published_at DESC
     LIMIT 60`
  )
    .bind(since10h)
    .all();

  const overnight = artRes.results || [];
  const slice = curateVipBriefingSlice(overnight);
  if (!slice.leadNews.length) {
    return { sent: 0, noOvernightNews: true };
  }

  let sent = 0;
  for (const { user: u, dateStr } of dueUsers) {
    const lang = u.lang || "en";
    const dndInfo = formatDndWindowLabel(u);
    const card = await buildVipBriefingCard(env, slice, lang, {
      mode: "morning",
      dndInfo,
      isChannel: false,
    });
    const res = await sendMessage(env, u.user_id, card.text, {
      reply_markup: card.replyMarkup,
      protect_content: true,
    });
    if (res?.ok) {
      sent += 1;
      await env.DB.prepare("UPDATE users SET last_morning_digest_date = ? WHERE user_id = ?")
        .bind(dateStr, u.user_id)
        .run();
    }
  }

  return { sent };
}
