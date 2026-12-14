/**
 * Group digest broadcaster, Telegram Multi-Language SEO hashtag generator,
 * hard-masked VIP teaser builder, Pinned Navigation Panel, and VIP real-time push engine.
 */

import { getQuotas } from "./config.js";
import { getTodayLockedStats, getTodayOrderedBriefing, setSystemState } from "./db.js";
import {
  formatEditorialListItem,
  formatMaskedTeaserItem,
} from "./formatter.js";
import { extractTeaserPrefix, localizeSource, t } from "./i18n.js";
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

export function buildActionDeepLink(env, payload) {
  const bot = String(env.BOT_USERNAME || "AINewsRadarBot").replace(/^@/, "");
  return `https://t.me/${bot}?start=${payload}`;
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
    ["anthropic", "#Anthropic"],
    ["claude", "#Claude"],
    ["gemini", "#Gemini"],
    ["deepseek", "#DeepSeek"],
    ["nvidia", "#Nvidia"],
    ["xai", "#xAI"],
    ["meta", "#MetaAI"],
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
          url: buildArticleDeepLink(env, a.id),
          lang,
        })
      );
    }
    lines.push("");
  }

  lines.push("<code>────────────────────────</code>");
  lines.push(await buildVipUnlockBannerHtml(env, lang));
  lines.push("");
  lines.push(`<i>${buildMultilingualSeoHashtags([...freePremium, ...freeStandard, ...maskedTeasers])}</i>`);

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
        { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") },
      ],
      [
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
        { text: t(lang, "btnGuide"), url: buildActionDeepLink(env, "help") },
      ],
    ],
  };

  return { text: lines.join("\n"), replyMarkup };
}

export async function pushPublicScheduledDigest(env, slotLabel = "Daily AI Briefing") {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  const defaultLang = env.DEFAULT_LANG || "en";
  const built = await buildPublicDigestMessage(env, { lang: defaultLang, slotLabel });
  if (!built) return { ok: false, skipped: "No articles available" };

  const res = await sendMessage(env, chatId, built.text, {
    reply_markup: built.replyMarkup,
  });
  return { ok: Boolean(res?.ok), message_id: res?.result?.message_id };
}

/**
 * Real-Time Public Group Flash (keeps the newly launched group active every sync wave!):
 * - First 3 items: full source + full clickable headline (paywall media ranked first!)
 * - Items 4+: hard-masked to ONLY source + first 3-5 words/chars + `░░░░`
 * - ALL links use `start=rt_<id>` so ONLY VIP members can view full details when clicking;
 *   non-VIPs are shown a clean VIP upgrade card (+ Free Daily 2+5 Check-in fallback).
 */
export async function buildPublicRealtimeFlashMessage(env, articles = [], { lang = "en" } = {}) {
  const newsOnly = [...articles]
    .filter((a) => a && a.category === "news")
    .sort((a, b) => {
      const pDiff = Number(b.is_premium || 0) - Number(a.is_premium || 0);
      if (pDiff !== 0) return pDiff;
      return String(b.published_at || "").localeCompare(String(a.published_at || ""));
    })
    .slice(0, 8);

  if (!newsOnly.length) return null;

  const top3 = newsOnly.slice(0, 3);
  const rest = newsOnly.slice(3);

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
  lines.push(`<i>${buildMultilingualSeoHashtags(newsOnly)}</i>`);

  const replyMarkup = {
    inline_keyboard: [
      [
        { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
        { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
      ],
    ],
  };

  return { text: lines.join("\n"), replyMarkup, count: newsOnly.length };
}

export async function pushPublicRealtimeFlash(env, newArticles = []) {
  const chatId = env.TG_PUBLIC_CHAT_ID;
  if (!chatId) return { ok: false, skipped: "TG_PUBLIC_CHAT_ID not set" };

  let candidates = newArticles.filter((a) => a && a.category === "news");
  if (!candidates.length) {
    return { ok: false, skipped: "No new news articles" };
  }

  const lang = env.DEFAULT_LANG || "en";
  const built = await buildPublicRealtimeFlashMessage(env, candidates, { lang });
  if (!built) return { ok: false, skipped: "Empty flash" };

  const res = await sendMessage(env, chatId, built.text, {
    reply_markup: built.replyMarkup,
  });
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
    `🇨🇳 <b>中文提示：</b>无需记任何口令！点下方按钮即可 <b>每日签到领 2+5 免费图文</b> / <b>切换语言</b> / <b>开通 VIP 优先快推</b>；直接点击群内蓝色标题即可阅读完整图文。\n` +
    `🇷🇺 <b>Русский:</b> Команды не нужны — нажмите кнопки ниже или любой заголовок!\n\n` +
    `${vipBanner}\n\n` +
    `#AINews #AI资讯 #人工智能 #НовостиИИ #NoticiasIA #Bloomberg #WSJ #FinancialTimes #AITools`;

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
        { text: "👑 Unlock VIP Priority (USDT)", url: buildActionDeepLink(env, "vip") },
        { text: "❓ Guide / 指南", url: buildActionDeepLink(env, "help") },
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

/**
 * Delivers priority unmasked AI alerts right after each sync cycle to:
 * 1. Private VIP Group (if TG_VIP_CHAT_ID is configured, with protect_content: true)
 * 2. Every active VIP member in D1 with realtime_enabled = 1 (localized to EACH VIP's chosen language!)
 */
export async function pushVipRealtimeAlerts(env, newArticles = []) {
  if (!newArticles.length) return { sentVipGroup: 0, sentVipDms: 0 };

  // Prioritize paywalled premium reports first, cap at 5 per sync wave to avoid flood
  const sorted = [...newArticles]
    .filter((a) => a.category === "news" || a.category === "celebrity")
    .sort((a, b) => Number(b.is_premium || 0) - Number(a.is_premium || 0))
    .slice(0, 5);

  if (!sorted.length) return { sentVipGroup: 0, sentVipDms: 0 };

  let sentVipGroup = 0;
  let sentVipDms = 0;

  // 1. Optional Private VIP Channel/Group broadcast (unmasked Swiss-editorial full titles + direct links + protect_content)
  if (env.TG_VIP_CHAT_ID) {
    const lang = env.DEFAULT_LANG || "en";
    const lines = [t(lang, "vipRealtimeBadge"), "<code>────────────────────────</code>", ""];
    for (let i = 0; i < sorted.length; i += 1) {
      const a = sorted[i];
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      const icon = a.is_premium ? "💎" : a.category === "celebrity" ? "🗣️" : "⚡";
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `${icon} ${localizeSource(a.source, lang)}`,
          title: loc.title,
          url: buildArticleDeepLink(env, a.id),
          lang,
        }),
        ""
      );
    }
    const res = await sendMessage(env, env.TG_VIP_CHAT_ID, lines.join("\n"), {
      protect_content: true,
    });
    if (res?.ok) sentVipGroup = 1;
  }

  // 2. Direct Real-Time Push to Active VIP Users in their OWN language
  const nowIso = new Date().toISOString();
  const vipUsersRes = await env.DB.prepare(
    "SELECT user_id, lang FROM users WHERE vip_until IS NOT NULL AND vip_until > ? AND realtime_enabled = 1 LIMIT 200"
  )
    .bind(nowIso)
    .all();

  const vipUsers = vipUsersRes.results || [];
  if (vipUsers.length) {
    // Group by language so translation happens at most once per language
    const msgByLang = new Map();
    for (const u of vipUsers) {
      const lang = u.lang || "en";
      if (!msgByLang.has(lang)) {
        const lines = [t(lang, "vipRealtimeBadge"), "<code>────────────────────────</code>", ""];
        for (let i = 0; i < sorted.length; i += 1) {
          const a = sorted[i];
          const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
          const icon = a.is_premium ? "💎" : a.category === "celebrity" ? "🗣️" : "⚡";
          lines.push(
            formatEditorialListItem({
              index: i + 1,
              sourceName: `${icon} ${localizeSource(a.source, lang)}`,
              title: loc.title,
              url: buildArticleDeepLink(env, a.id),
              lang,
            }),
            ""
          );
        }
        msgByLang.set(lang, {
          text: lines.join("\n"),
          replyMarkup: undefined,
        });
      }

      const payload = msgByLang.get(lang);
      const res = await sendMessage(env, u.user_id, payload.text, {
        reply_markup: payload.replyMarkup,
        protect_content: true,
      });
      if (res?.ok) sentVipDms += 1;
    }
  }

  // Mark pushed_vip = 1 for these articles
  for (const a of sorted) {
    await env.DB.prepare("UPDATE articles SET pushed_vip = 1 WHERE id = ?").bind(a.id).run();
  }

  return { sentVipGroup, sentVipDms };
}
