/**
 * Friendly, zero-command Telegram Bot interaction handler:
 * - Automatic client language detection (15 languages, default EN) + instant switching
 * - Persistent bottom menu buttons so users NEVER forget commands
 * - Direct clickable titles (with photo + bullets + full multi-paragraph details)
 * - Daily check-in (2 paywalled Bloomberg/WSJ/FT + 5 AI news free) with seamless pending-article open
 * - Dynamic today's locked paywall counter banner
 * - Hard-masked non-VIP previews ([Source] first 3-5 words + ██████)
 * - USDT (TRC20 / Base USDC & USDT) checkout & instant verification
 */

import { TOKEN_CONTRACTS, getPricingPlans, getQuotas, isAdmin } from "./config.js";
import {
  buildActionDeepLink,
  buildArticleDeepLink,
  buildVipArticleDeepLink,
  buildVipBriefingCard,
  buildVipUnlockBannerHtml,
  curateVipBriefingSlice,
  publishPinnedGroupPanel,
  pushPublicRealtimeFlash,
  pushPublicScheduledDigest,
} from "./broadcaster.js";
import {
  formatDndWindowLabel,
  getFoundingSoldCount,
  getTodayOrderedBriefing,
  getUserDailyQuotaState,
  isUserVip,
  performDailyCheckin,
  recordArticleRead,
  searchArticles,
  setPendingArticle,
  setUserDndSettings,
  setUserLanguage,
  upsertUser,
} from "./db.js";
import {
  buildLanguageInlineKeyboard,
  buildPersistentKeyboard,
  extractTeaserPrefix,
  getLangMeta,
  localizeSource,
  matchKeyboardAction,
  t,
} from "./i18n.js";
import { createVipOrder, verifyManualTxHash, verifyPendingOrders } from "./payment.js";
import {
  applyCjkSpacing,
  formatArticleCaptionHtml,
  formatEditorialListItem,
  formatMaskedTeaserItem,
  formatTweetCardHtml,
  paginateArticleBody,
  stripRedundantTweetPrefix,
} from "./formatter.js";
import {
  answerCallbackQuery,
  approveJoinRequest,
  createSingleUseInviteLink,
  declineJoinRequest,
  editMessageText,
  escapeHtml,
  sendMediaGroup,
  sendMessage,
  sendPhoto,
  sendVideo,
} from "./telegram.js";
import { rankAndDisperseNews } from "./ranker.js";
import { getLocalizedArticle } from "./translator.js";

function parseJsonArray(raw) {
  try {
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function normalizeImageUrl(env, imgUrl) {
  const s = String(imgUrl || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://")) return s;
  const base = String(env.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/$/, "");
  return `${base}${s.startsWith("/") ? "" : "/"}${s}`;
}

async function sendTodayBriefingDm(env, user, { introText = "" } = {}) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const quotas = getQuotas(env);
  const { freePremium, freeStandard, maskedTeasers } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: quotas.standard,
    teaserLimit: vip ? 8 : 5,
  });

  const todayLabel = new Date().toISOString().slice(0, 10);
  const lines = [
    t(lang, "digestHeader", { slotLabel: todayLabel }),
    "<code>────────────────────────</code>",
    "",
  ];
  if (introText) {
    lines.push(introText, "");
  }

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
      const num = freePremium.length + i + 1;
      lines.push(
        formatEditorialListItem({
          index: num,
          sourceName: localizeSource(a.source, lang),
          title: loc.title,
          url: buildArticleDeepLink(env, a.id),
          lang,
        }),
        ""
      );
    }
  }

  if (maskedTeasers.length) {
    lines.push(vip ? "🔥 <b>VIP FULL FEED</b>  <i>More Today</i>" : t(lang, "sectionMaskedVip"), "");
    for (const a of maskedTeasers) {
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      const src = localizeSource(a.source, lang);
      const url = buildVipArticleDeepLink(env, a.id);
      if (vip) {
        lines.push(`▸ <b>${escapeHtml(src)}</b> · <a href="${url}">${escapeHtml(loc.title)}</a>`);
      } else {
        lines.push(
          formatMaskedTeaserItem({
            sourceName: src,
            visibleSnippet: extractTeaserPrefix(loc.title, lang),
            url,
            lang,
          })
        );
      }
    }
    lines.push("");
  }

  if (!vip) {
    lines.push("<code>────────────────────────</code>", await buildVipUnlockBannerHtml(env, lang));
  }

  // Clean minimalist action bar (titles above are already directly clickable — no redundant 1..7 rows!)
  const rows = [
    [
      { text: t(lang, "btnLang"), callback_data: "menu:lang" },
      { text: t(lang, "btnVip"), callback_data: "menu:vip" },
    ],
  ];

  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: { inline_keyboard: rows },
  });
}

async function sendPremiumListDm(env, user) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const quotas = getQuotas(env);
  const { freePremium } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: 0,
    teaserLimit: 0,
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
    `💎 <b>${t(lang, "tierPremium")}</b>  ·  <code>Bloomberg · WSJ · FT · Wired</code>`,
    "<code>────────────────────────</code>",
    "",
  ];
  for (let i = 0; i < rows.length; i += 1) {
    const a = rows[i];
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const src = localizeSource(a.source, lang);
    const isCurrentFreePrem = freePremIds.has(String(a.id));
    const url = isCurrentFreePrem ? buildArticleDeepLink(env, a.id) : buildVipArticleDeepLink(env, a.id);
    const unlockedPreview = vip || isCurrentFreePrem;
    if (unlockedPreview) {
      lines.push(formatEditorialListItem({ index: i + 1, sourceName: src, title: loc.title, url, lang }), "");
    } else {
      lines.push(
        formatMaskedTeaserItem({
          sourceName: src,
          visibleSnippet: extractTeaserPrefix(loc.title, lang),
          url,
          lang,
        })
      );
    }
  }

  if (!vip) {
    lines.push("", "<code>────────────────────────</code>", await buildVipUnlockBannerHtml(env, lang));
  }

  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: {
      inline_keyboard: [
        [
          { text: t(lang, "btnBackToday"), callback_data: "today" },
          { text: t(lang, "btnVip"), callback_data: "menu:vip" },
        ],
      ],
    },
  });
}

function parseItemMeta(article, fallbackRank = 1) {
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object") {
      return {
        ...parsed,
        rank: Number(parsed.rank) || fallbackRank,
        total: Number(parsed.total) || 0,
        platform: String(parsed.platform || article?.source || "AI Radar").replace(/^24h Surging ·\s*/i, ""),
        metric_en: String(parsed.metric_en || "24h Surging"),
        metric_zh: String(parsed.metric_zh || "24h 飙升"),
        sector_en: String(parsed.sector_en || "AI Tool"),
        sector_zh: String(parsed.sector_zh || "AI 工具"),
      };
    }
  } catch {
    // ignore non-JSON author
  }
  return {
    rank: fallbackRank,
    total: 0,
    platform: String(article?.source || "GitHub").replace(/^24h Surging ·\s*/i, ""),
    metric_en: "24h Surging",
    metric_zh: "24h 飙升",
    sector_en: "AI Tool",
    sector_zh: "AI 工具",
  };
}

function isFreeSampleItem(article) {
  if (!article) return false;
  const meta = parseItemMeta(article, 1);
  if (article.category === "tools") return meta.rank === 10;
  if (["freebies", "consumer_ai"].includes(article.category)) {
    return meta.total > 0 && meta.rank === meta.total;
  }
  return false;
}

function buildExtrasTabKeyboard(lang, activeTab = "tools") {
  const mark = (tab, key) => `${activeTab === tab ? "• " : ""}${t(lang, key)}`;
  return {
    inline_keyboard: [
      [
        { text: mark("tools", "btnToolsTab"), callback_data: "extras:tools" },
        { text: mark("freebies", "btnFreebiesTab"), callback_data: "extras:freebies" },
      ],
      [
        { text: mark("consumer_ai", "btnConsumerTab"), callback_data: "extras:consumer_ai" },
        { text: mark("celebrity", "btnCelebsTab"), callback_data: "extras:celebrity" },
      ],
      [
        { text: t(lang, "btnVip"), callback_data: "menu:vip" },
        { text: t(lang, "btnBackToday"), callback_data: "today" },
      ],
    ],
  };
}

/**
 * 24-Hour Global Surging AI Tools Ranking (TOP 10):
 * - Free users: TOP 01-09 NEVER leak tool names (shows ONLY rank + platform + sector + 24h surge metric + redacted bar).
 *   ONLY TOP 10 reveals the real tool name as a free clickable sample!
 * - VIP users: Full TOP 01-10 unmasked with direct clickable details & official links.
 */
async function sendToolsRankDm(env, user) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = 'tools'
     ORDER BY published_at DESC LIMIT 12`
  ).all();
  // Always sort strictly by explicit rank 1 -> 10 (never trust timestamp order alone!)
  const rows = (res.results || [])
    .map((a, idx) => ({ a, meta: parseItemMeta(a, idx + 1) }))
    .sort((x, y) => x.meta.rank - y.meta.rank)
    .slice(0, 10);

  const lines = [t(lang, "toolsRankHeader"), "<code>────────────────────────</code>", ""];
  const medals = { 1: "🥇", 2: "🥈", 3: "🥉" };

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
        `${prefix}  ${escapeHtml(meta.platform)} · ${escapeHtml(sector)} · <code>${escapeHtml(metric)}</code>\n` +
          `<a href="${url}">${escapeHtml(loc.title)}</a>`,
        ""
      );
    } else if (rankNum === 10) {
      freeSampleRow = a;
      freeSampleMeta = { ...meta, rank: rankNum, sector, metric, url };
    } else {
      // Strictly mask TOP 01-09 tool names so free users CANNOT copy repo names!
      lines.push(
        `${prefix}  ${escapeHtml(meta.platform)} · ${escapeHtml(sector)} · <code>${escapeHtml(metric)}</code>\n` +
          `› <a href="${url}">${escapeHtml(t(lang, "toolsUnlockLink"))}</a> <code>░░░░░░</code>`,
        ""
      );
    }
  }

  // Reveal ONLY TOP 10 as a clickable free daily sample
  if (!vip && freeSampleRow && freeSampleMeta) {
    const loc = await getLocalizedArticle(env, freeSampleRow, lang, { titleOnly: true });
    lines.push("<code>────────────────────────</code>");
    lines.push(t(lang, "toolsFreeSampleTitle"), "");
    lines.push(
      `<b>${String(freeSampleMeta.rank).padStart(2, "0")}</b>  ${escapeHtml(freeSampleMeta.platform)} · ${escapeHtml(freeSampleMeta.sector)} · <code>${escapeHtml(freeSampleMeta.metric)}</code>\n` +
        `<a href="${freeSampleMeta.url}">${escapeHtml(loc.title)}</a>`,
      ""
    );
  }

  if (!vip) {
    lines.push("<code>────────────────────────</code>", await buildVipUnlockBannerHtml(env, lang));
  }

  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: buildExtrasTabKeyboard(lang, "tools"),
  });
}

/**
 * Renders the 3 zero-barrier practical categories (`freebies`, `consumer_ai`, `playbooks`):
 * - Free users: Top items NEVER leak tool/software names or full prompts (shows ONLY savings/scenario + redacted bar).
 *   ONLY the final item is unlocked free as a clickable sample so users immediately feel the quality!
 * - VIP users: 100% unmasked with direct links & copyable prompt templates.
 */
async function sendPracticalCategoryDm(env, user, category = "freebies") {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = ?
     ORDER BY published_at DESC LIMIT 12`
  )
    .bind(category)
    .all();

  const rows = (res.results || [])
    .map((a, idx) => ({ a, meta: parseItemMeta(a, idx + 1) }))
    .sort((x, y) => x.meta.rank - y.meta.rank);

  const headerKey =
    category === "freebies"
      ? "freebiesHeader"
      : category === "consumer_ai"
        ? "consumerHeader"
        : "playbooksHeader";
  const sampleTitleKey =
    category === "freebies"
      ? "freebiesSampleTitle"
      : category === "consumer_ai"
        ? "consumerSampleTitle"
        : "playbooksSampleTitle";
  const unlockKey =
    category === "freebies"
      ? "freebiesUnlockLink"
      : category === "consumer_ai"
        ? "consumerUnlockLink"
        : "playbooksUnlockLink";

  const lines = [t(lang, headerKey), "<code>────────────────────────</code>", ""];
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
      subline = `${cjk ? "替代" : "Replaces"} <b>${escapeHtml(rep || "Paid SaaS")}</b> · <code>${escapeHtml(sav || "Free")}</code>`;
    } else if (category === "consumer_ai") {
      const sec = cjk ? meta.sector_zh : meta.sector_en;
      const badge = cjk ? meta.badge_zh || meta.badge_en : meta.badge_en;
      subline = `${escapeHtml(sec)} · <code>${escapeHtml(badge || "Web App")}</code>`;
    } else {
      const sec = cjk ? meta.sector_zh : meta.sector_en;
      const model = cjk ? meta.model_zh || meta.model_en : meta.model_en;
      subline = `${escapeHtml(sec)} · <code>${escapeHtml(model || "Universal LLM")}</code>`;
    }

    if (vip) {
      const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
      lines.push(`<b>${rankStr}</b>  ${subline}\n<a href="${url}">${escapeHtml(loc.title)}</a>`, "");
    } else if (isLastSample) {
      freeSample = { a, rankStr, subline, url };
    } else {
      lines.push(
        `<b>${rankStr}</b>  ${subline}\n› <a href="${url}">${escapeHtml(t(lang, unlockKey))}</a> <code>░░░░░░</code>`,
        ""
      );
    }
  }

  if (!vip && freeSample) {
    const loc = await getLocalizedArticle(env, freeSample.a, lang, { titleOnly: true });
    lines.push("<code>────────────────────────</code>");
    lines.push(t(lang, sampleTitleKey), "");
    lines.push(
      `<b>${freeSample.rankStr}</b>  ${freeSample.subline}\n<a href="${freeSample.url}">${escapeHtml(loc.title)}</a>`,
      ""
    );
  }

  if (!vip) {
    lines.push("<code>────────────────────────</code>", await buildVipUnlockBannerHtml(env, lang));
  }

  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: buildExtrasTabKeyboard(lang, category),
  });
}

function parseXMeta(article) {
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object" && (parsed.name || parsed.handle)) {
      return {
        name: String(parsed.name || "AI Leader")
          .replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X")
          .replace(/\uD835\uDD4F/g, "X"),
        handle: String(parsed.handle || ""),
        verified: Boolean(parsed.verified),
        video_url: String(parsed.video_url || ""),
        likes: String(parsed.likes || ""),
        retweets: String(parsed.retweets || ""),
        comments: String(parsed.comments || ""),
        views: String(parsed.views || ""),
      };
    }
  } catch {
    // fallback for legacy plain-text author
  }
  const src = String(article?.source || "")
    .replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X")
    .replace(/\uD835\uDD4F/g, "X");
  const hm = src.match(/@[\w_]+/);
  const fallbackAuthor = String(article?.author || "")
    .replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X")
    .replace(/\uD835\uDD4F/g, "X")
    .trim();
  return {
    name: fallbackAuthor || (hm ? hm[0].replace(/^@/, "") : "AI Leader"),
    handle: hm ? hm[0] : "",
    verified: true,
    video_url: "",
    likes: "",
    retweets: "",
    comments: "",
    views: "",
  };
}

/**
 * X (Twitter)-style native feed card for Silicon Valley AI Leaders:
 * - Plays MP4 videos natively inline (`sendVideo`) or displays HD tweet photos (`sendPhoto`)
 * - Shows authentic X header (Name ☑️ @handle · timestamp), clean body, and ❤️/🔁/💬/👁️ engagement bar
 * - Free users get Tweet #1 as a live free preview; VIPs can swipe through the entire curated leader feed!
 */
async function sendXFeedCardDm(env, user, index = 0, { showOriginalEn = false } = {}) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const cjk = lang === "zh-hans" || lang === "zh-hant";

  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = 'celebrity'
     ORDER BY published_at DESC LIMIT 25`
  ).all();
  const rows = res.results || [];

  if (!rows.length) {
    await sendMessage(env, user.user_id, t(lang, "articleNotFound"), {
      reply_markup: buildExtrasTabKeyboard(lang, "celebrity"),
    });
    return;
  }

  const total = rows.length;
  const safeIdx = Math.min(Math.max(0, Number(index) || 0), total - 1);

  // Free user: index 0 is 100% free live X-card sample; index >= 1 triggers VIP unlock card
  if (!vip && safeIdx > 0) {
    const vipBanner = await buildVipUnlockBannerHtml(env, lang);
    await sendMessage(env, user.user_id, t(lang, "vipOnlyFeature", { vipBanner }), {
      reply_markup: {
        inline_keyboard: [
          [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
          [{ text: cjk ? "⬅️ 返回第 1 条免费样板" : "⬅️ Back to Free Sample #1", callback_data: "xfeed:0" }],
        ],
      },
    });
    return;
  }

  const article = rows[safeIdx];
  const xMeta = parseXMeta(article);
  const targetLang = showOriginalEn ? "en" : lang;
  const loc = await getLocalizedArticle(env, article, targetLang, { titleOnly: false });

  const bodyRaw = (loc.body || loc.summary || loc.title || "").trim();
  const sampleBanner =
    !vip && safeIdx === 0
      ? cjk
        ? `<i>🎁 免费体验第 1 / ${total} 条 · 开通 VIP 畅刷全部硅谷大 V 原声</i>`
        : `<i>🎁 Free preview 1 / ${total} · Upgrade to VIP to browse all leader posts</i>`
      : "";

  const card = formatTweetCardHtml({
    xMeta,
    body: bodyRaw,
    pubDate: article.published_at,
    lang,
    showOriginalEn,
    sampleBanner,
  });

  // Build X-style swipe navigation keyboard
  const kbRows = [];
  if (vip) {
    const navRow = [];
    if (safeIdx > 0) {
      navRow.push({ text: cjk ? "⬅️ 上一条" : "⬅️ Prev", callback_data: `xfeed:${safeIdx - 1}` });
    }
    navRow.push({ text: `X · ${safeIdx + 1} / ${total}`, callback_data: "noop" });
    if (safeIdx < total - 1) {
      navRow.push({ text: cjk ? "下一条 ➡️" : "Next ➡️", callback_data: `xfeed:${safeIdx + 1}` });
    }
    kbRows.push(navRow);
  } else {
    kbRows.push([
      {
        text: cjk ? `🔒 下一条（VIP 解锁其余 ${total - 1} 条大 V 原声）` : `🔒 Next (Unlock ${total - 1} more with VIP)`,
        callback_data: "xfeed:1",
      },
    ]);
  }

  const utilRow = [];
  const origSourceUrl = String(article.source_url || "").trim();
  if (origSourceUrl && /^https?:\/\//i.test(origSourceUrl)) {
    utilRow.push({ text: cjk ? "🔗 X 原推" : "🔗 View on X", url: origSourceUrl });
  }
  if (lang !== "en") {
    utilRow.push({
      text: showOriginalEn ? (cjk ? "🌐 切回中文" : "🌐 Translated") : cjk ? "🔤 看英文原文" : "🔤 Original EN",
      callback_data: showOriginalEn ? `xfeed:${safeIdx}` : `xfeed:${safeIdx}:orig`,
    });
  }
  if (utilRow.length) kbRows.push(utilRow);

  kbRows.push([
    { text: t(lang, "btnToolsTab"), callback_data: "extras:tools" },
    { text: t(lang, "btnConsumerTab"), callback_data: "extras:consumer_ai" },
    { text: t(lang, "btnFreebiesTab"), callback_data: "extras:freebies" },
  ]);
  kbRows.push([
    { text: t(lang, "btnVip"), callback_data: "menu:vip" },
    { text: t(lang, "btnBackToday"), callback_data: "today" },
  ]);

  const replyMarkup = { inline_keyboard: kbRows };
  const videoUrl = normalizeImageUrl(env, xMeta.video_url);
  const coverUrl = normalizeImageUrl(env, article.cover_image);
  const fitsCaption = card.fullText.length <= 1000;

  let mediaSent = false;

  // 1. Native inline MP4 video (falls back cleanly to thumbnail photo if TG rejects remote video)
  if (videoUrl) {
    const vRes = await sendVideo(
      env,
      user.user_id,
      videoUrl,
      fitsCaption ? card.fullText : card.headerHtml,
      {
        reply_markup: fitsCaption ? replyMarkup : undefined,
      }
    );
    mediaSent = Boolean(vRes?.ok);
  }

  // 2. HD Tweet Photo (or thumbnail fallback when video failed)
  if (!mediaSent && coverUrl) {
    const pRes = await sendPhoto(
      env,
      user.user_id,
      coverUrl,
      fitsCaption ? card.fullText : card.headerHtml,
      {
        reply_markup: fitsCaption ? replyMarkup : undefined,
      }
    );
    mediaSent = Boolean(pRes?.ok);
  }

  // 3. Long tweet continuation (or text-only tweet when no media)
  if (!mediaSent) {
    await sendMessage(env, user.user_id, card.fullText, {
      reply_markup: replyMarkup,
    });
  } else if (!fitsCaption) {
    const restText = `${card.headerHtml}\n<code>────────────────────</code>\n\n${card.bodyHtml}${card.metricsLine}${sampleBanner ? `\n${sampleBanner}` : ""}${card.footerLine}`;
    await sendMessage(env, user.user_id, restText.slice(0, 3950), {
      reply_markup: replyMarkup,
    });
  }
}

/**
 * Renders a single `celebrity` tweet opened via deep-link / search without `▍深度正文` or duplicated title+body.
 */
async function sendSingleXArticleDm(env, user, article, { showOriginalEn = false, editMsg = null } = {}) {
  const lang = user.lang || "en";
  const cjk = lang === "zh-hans" || lang === "zh-hant";
  const xMeta = parseXMeta(article);
  const targetLang = showOriginalEn ? "en" : lang;
  const loc = await getLocalizedArticle(env, article, targetLang, { titleOnly: false });
  const bodyRaw = (loc.body || loc.summary || loc.title || "").trim();

  const card = formatTweetCardHtml({
    xMeta,
    body: bodyRaw,
    pubDate: article.published_at,
    lang,
    showOriginalEn,
  });

  const kbRows = [];
  const utilRow = [];
  const origSourceUrl = String(article.source_url || "").trim();
  if (origSourceUrl && /^https?:\/\//i.test(origSourceUrl) && !/ainewsradar\.xyz|ai-radar-news\.web\.app/i.test(origSourceUrl)) {
    utilRow.push({ text: cjk ? "🔗 查看 X 原推" : "🔗 View on X", url: origSourceUrl });
  }
  if (lang !== "en") {
    utilRow.push({
      text: showOriginalEn ? (cjk ? "🌐 切回中文" : "🌐 Translated") : cjk ? "🔤 看英文原文" : "🔤 Original EN",
      callback_data: showOriginalEn ? `xart:${article.id}` : `xart:${article.id}:orig`,
    });
  }
  if (utilRow.length) kbRows.push(utilRow);
  kbRows.push([
    { text: cjk ? "🗣️ 更多硅谷大V" : "🗣️ More AI Leaders", callback_data: "extras:celebrity" },
    { text: t(lang, "btnBackToday"), callback_data: "today" },
  ]);
  const replyMarkup = { inline_keyboard: kbRows };

  if (editMsg && editMsg.text && !editMsg.photo && !editMsg.video) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, card.fullText, {
      reply_markup: replyMarkup,
    });
    return;
  }

  const videoUrl = normalizeImageUrl(env, xMeta.video_url);
  const coverUrl = normalizeImageUrl(env, article.cover_image);
  const fitsCaption = card.fullText.length <= 1000;

  let mediaSent = false;
  if (videoUrl) {
    const vRes = await sendVideo(env, user.user_id, videoUrl, fitsCaption ? card.fullText : card.headerHtml, {
      reply_markup: fitsCaption ? replyMarkup : undefined,
    });
    mediaSent = Boolean(vRes?.ok);
  }
  if (!mediaSent && coverUrl) {
    const pRes = await sendPhoto(env, user.user_id, coverUrl, fitsCaption ? card.fullText : card.headerHtml, {
      reply_markup: fitsCaption ? replyMarkup : undefined,
    });
    mediaSent = Boolean(pRes?.ok);
  }

  if (!mediaSent) {
    await sendMessage(env, user.user_id, card.fullText, {
      reply_markup: replyMarkup,
    });
  } else if (!fitsCaption) {
    const restText = `${card.headerHtml}\n<code>────────────────────</code>\n\n${card.bodyHtml}${card.metricsLine}${card.footerLine}`;
    await sendMessage(env, user.user_id, restText.slice(0, 3950), {
      reply_markup: replyMarkup,
    });
  }

  const inlineImgs = parseJsonArray(article.inline_images)
    .map((u) => normalizeImageUrl(env, u))
    .filter((u) => u && u !== coverUrl)
    .slice(0, 4);
  if (inlineImgs.length && !editMsg) {
    await sendMediaGroup(env, user.user_id, inlineImgs);
  }
}

async function sendCategoryExtrasDm(env, user, category = "celebrity") {
  if (category === "celebrity") {
    return sendXFeedCardDm(env, user, 0);
  }
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const res = await env.DB.prepare(
    `SELECT * FROM articles WHERE category = ?
     ORDER BY published_at DESC LIMIT 8`
  )
    .bind(category)
    .all();
  const rows = res.results || [];
  const header = category === "prompts" ? t(lang, "promptsHeader") : t(lang, "celebsHeader");
  const lines = [header, "<code>────────────────────────</code>", ""];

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
          lang,
        })
      );
    }
  }

  if (!vip) {
    lines.push("", "<code>────────────────────────</code>", await buildVipUnlockBannerHtml(env, lang));
  }

  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: buildExtrasTabKeyboard(lang, category),
  });
}

async function sendVipExtrasDm(env, user) {
  return sendToolsRankDm(env, user);
}

function buildArticleActionKeyboard(article, lang, page, totalPages) {
  const actionRows = [];

  // Clean Kindle-style in-place pagination row for multi-page deep reports
  if (totalPages > 1) {
    const pageRow = [];
    if (page > 1) {
      pageRow.push({ text: t(lang, "btnPrev"), callback_data: `artpage:${article.id}:${page - 1}` });
    }
    pageRow.push({ text: `📄 ${page} / ${totalPages}`, callback_data: "noop" });
    if (page < totalPages) {
      pageRow.push({ text: t(lang, "btnNext"), callback_data: `artpage:${article.id}:${page + 1}` });
    }
    actionRows.push(pageRow);
  }

  const navRow = [];
  const origSourceUrl = String(article.source_url || "").trim();
  if (
    origSourceUrl &&
    /^https?:\/\//i.test(origSourceUrl) &&
    !/ainewsradar\.xyz|ai-radar-news\.web\.app/i.test(origSourceUrl)
  ) {
    navRow.push({ text: t(lang, "btnReadSource"), url: origSourceUrl });
  }
  navRow.push({ text: t(lang, "btnLang"), callback_data: `langart:${article.id}` });
  actionRows.push(navRow);

  actionRows.push([
    { text: t(lang, "btnBackToday"), callback_data: "today" },
    { text: t(lang, "btnVip"), callback_data: "menu:vip" },
  ]);

  return { inline_keyboard: actionRows };
}

export function isArticleAllowedForFreeUser(
  articleId,
  { freePremium = [], freeStandard = [], readIds = new Set() } = {}
) {
  const id = String(articleId || "");
  if (!id) return false;
  if (readIds && typeof readIds.has === "function" && readIds.has(id)) {
    return true;
  }
  const allowedIds = new Set([...freePremium, ...freeStandard].map((a) => String(a?.id || "")));
  return allowedIds.has(id);
}

async function sendVipLockedNotice(env, user) {
  const lang = user.lang || "en";
  const vipBanner = await buildVipUnlockBannerHtml(env, lang);
  const qState = await getUserDailyQuotaState(env, user.user_id);
  const secondBtn = qState.checkedIn
    ? { text: t(lang, "btnBackToday"), callback_data: "today" }
    : { text: t(lang, "btnCheckin"), callback_data: "checkin" };
  await sendMessage(env, user.user_id, t(lang, "vipLockedArticleNotice", { vipBanner }), {
    reply_markup: {
      inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: "menu:vip" }], [secondBtn]],
    },
  });
}

/**
 * Core article reader with photo + bullets + clean white-background paginated full body.
 */
async function openArticleForUser(env, user, articleId) {
  const lang = user.lang || "en";
  const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?")
    .bind(articleId)
    .first();

  if (!article) {
    await sendMessage(env, user.user_id, t(lang, "articleNotFound"), {
      reply_markup: { inline_keyboard: [[{ text: t(lang, "btnToday"), callback_data: "today" }]] },
    });
    return;
  }

  const vip = isUserVip(user);
  const isFreeSample = isFreeSampleItem(article);
  const isVipOnlyCategory = article.category !== "news" && !isFreeSample;

  // 1. Access & Quota Enforcement for Free Users
  if (!vip && !isFreeSample) {
    if (isVipOnlyCategory) {
      const vipBanner = await buildVipUnlockBannerHtml(env, lang);
      await sendMessage(env, user.user_id, t(lang, "vipOnlyFeature", { vipBanner }), {
        reply_markup: {
          inline_keyboard: [
            [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
            [{ text: t(lang, "btnCheckin"), callback_data: "checkin" }],
          ],
        },
      });
      return;
    }

    const qState = await getUserDailyQuotaState(env, user.user_id);
    const alreadyReadToday = qState.readIds.has(article.id);
    if (!alreadyReadToday) {
      const quotas = getQuotas(env);
      const { freePremium, freeStandard } = await getTodayOrderedBriefing(env, {
        premiumLimit: quotas.premium,
        standardLimit: quotas.standard,
        teaserLimit: 0,
      });
      if (
        !isArticleAllowedForFreeUser(article.id, {
          freePremium,
          freeStandard,
          readIds: qState.readIds,
        })
      ) {
        await sendVipLockedNotice(env, user);
        return;
      }
    }

    if (!qState.checkedIn) {
      // Save this article so clicking "Daily Check-in" immediately opens it!
      await setPendingArticle(env, user.user_id, article.id);
      await sendMessage(env, user.user_id, t(lang, "needCheckinFirst"), {
        reply_markup: {
          inline_keyboard: [
            [{ text: t(lang, "btnCheckin"), callback_data: "checkin" }],
            [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
          ],
        },
      });
      return;
    }

    if (!alreadyReadToday) {
      const isPrem = Boolean(article.is_premium);
      const left = isPrem ? qState.premLeft : qState.stdLeft;
      if (left <= 0) {
        const vipBanner = await buildVipUnlockBannerHtml(env, lang);
        await sendMessage(
          env,
          user.user_id,
          t(lang, "quotaReached", {
            used: isPrem ? qState.premUsed : qState.stdUsed,
            max: isPrem ? qState.premMax : qState.stdMax,
            tierName: t(lang, isPrem ? "tierPremium" : "tierStandard"),
            vipBanner,
          }),
          {
            reply_markup: {
              inline_keyboard: [
                [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
                [{ text: t(lang, "btnBackToday"), callback_data: "today" }],
              ],
            },
          }
        );
        return;
      }
      await recordArticleRead(env, user.user_id, article.id, isPrem);
    }
  }

  // 1.5 Social leader posts (`celebrity`) render as native X cards (never `▍深度正文` or duplicate title+body)
  if (article.category === "celebrity") {
    return sendSingleXArticleDm(env, user, article);
  }

  // 2. Fetch localized article (0ms for en / zh-hans / cached; lazy Gemini translate for other 13 langs)
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
  const srcName = localizeSource(article.source, lang);
  const badge = article.is_premium ? "💎" : article.category === "celebrity" ? "🗣️" : article.category === "tools" ? "🛠️" : "⚡";
  const pubDate = String(article.published_at || "").slice(0, 16).replace("T", " ");

  const captionHtml = formatArticleCaptionHtml({
    badge,
    sourceName: srcName,
    pubDate,
    title: loc.title,
    bullets: loc.bullets,
    takeawaysLabel: t(lang, "keyTakeaways"),
    lang,
  });

  const coverUrl = normalizeImageUrl(env, article.cover_image);

  // Send Cover Photo + Title + Blockquote Key Takeaways card first
  let sentPhoto = false;
  if (coverUrl) {
    const photoRes = await sendPhoto(env, user.user_id, coverUrl, captionHtml, {
      protect_content: Boolean(article.is_premium),
    });
    sentPhoto = Boolean(photoRes?.ok);
  }

  // Clean white-background Kindle-style pagination (NO pink blockquote wall for long text!)
  const bodyRaw = loc.body || loc.summary || "";
  const paginated = paginateArticleBody({
    rawBody: bodyRaw,
    lang,
    sourceName: srcName,
    page: 1,
    includeHeaderHtml: sentPhoto ? "" : captionHtml,
  });

  await sendMessage(env, user.user_id, paginated.html || captionHtml, {
    protect_content: Boolean(article.is_premium),
    reply_markup: buildArticleActionKeyboard(article, lang, paginated.page, paginated.totalPages),
  });

  // Send additional inline article images (if any)
  const inlineImgs = parseJsonArray(article.inline_images)
    .map((u) => normalizeImageUrl(env, u))
    .filter((u) => u && u !== coverUrl)
    .slice(0, 4);
  if (inlineImgs.length) {
    await sendMediaGroup(env, user.user_id, inlineImgs, {
      protect_content: Boolean(article.is_premium),
    });
  }
}

async function sendVipMenuDm(env, user) {
  const lang = user.lang || "en";
  const vip = isUserVip(user);
  const foundingSold = await getFoundingSoldCount(env);
  const { isFoundingOpen, foundingLimit, foundingLeft, plans } = getPricingPlans(env, foundingSold);
  const vipBanner = await buildVipUnlockBannerHtml(env, lang);

  let statusLine = "";
  if (vip) {
    statusLine = `${t(lang, "vipActiveBadge", {
      date: String(user.vip_until).slice(0, 16).replace("T", " "),
    })}\n\n`;
  } else {
    const q = await getUserDailyQuotaState(env, user.user_id);
    statusLine = `${t(lang, "freeStatusBadge", {
      premLeft: q.premLeft,
      premMax: q.premMax,
      stdLeft: q.stdLeft,
      stdMax: q.stdMax,
    })}\n\n`;
  }

  const foundingLine = isFoundingOpen
    ? t(lang, "foundingOpenText", { left: foundingLeft, limit: foundingLimit })
    : t(lang, "foundingClosedText");

  const text =
    statusLine +
    t(lang, "vipMenuTitle", {
      foundingLine,
      vipBanner,
    });

  const rows = [
    [
      {
        text: t(lang, "planQuarterBtn", {
          price: plans.quarter.price,
          avg: plans.quarter.monthlyAvg,
        }),
        callback_data: "plan:quarter",
      },
    ],
    [
      {
        text: t(lang, "planYearBtn", {
          price: plans.year.price,
          avg: plans.year.monthlyAvg,
        }),
        callback_data: "plan:year",
      },
    ],
    [
      {
        text: t(lang, "planMonthBtn", { price: plans.month.price }),
        callback_data: "plan:month",
      },
    ],
  ];

  if (vip) {
    const dnd = formatDndWindowLabel(user);
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    if (env.TG_VIP_CHAT_ID) {
      rows.push([{ text: t(lang, "btnJoinVipGroup"), callback_data: "vip:invite" }]);
    }
    rows.push([
      {
        text: user.realtime_enabled ? t(lang, "btnToggleRealtimeOn") : t(lang, "btnToggleRealtimeOff"),
        callback_data: "toggle_rt",
      },
      {
        text: dnd.enabled
          ? isZh
            ? `🌙 免打扰 ${dnd.range}`
            : `🌙 DND ${dnd.range}`
          : isZh
            ? "🌙 免打扰：已关"
            : "🌙 DND: Off",
        callback_data: "menu:dnd",
      },
    ]);
    rows.push([{ text: t(lang, "btnSearch"), callback_data: "menu:search" }]);
  }

  if (isAdmin(env, user.user_id)) {
    rows.push([{ text: "🛠️ 管理员面板（一键切换 VIP / 免费视角）", callback_data: "admin:stats" }]);
  }

  await sendMessage(env, user.user_id, text, {
    reply_markup: { inline_keyboard: rows },
  });
}

async function handleCheckinAction(env, user) {
  const lang = user.lang || "en";
  const { alreadyCheckedIn, streak } = await performDailyCheckin(env, user.user_id);
  const q = await getUserDailyQuotaState(env, user.user_id);

  // Seamless UX: if user clicked a headline first and was asked to check in, open that article right away!
  if (user.pending_article_id) {
    const targetId = user.pending_article_id;
    await setPendingArticle(env, user.user_id, null);
    await sendMessage(
      env,
      user.user_id,
      t(lang, alreadyCheckedIn ? "checkinAlready" : "checkinSuccess", {
        streak,
        premLeft: q.premLeft,
        premMax: q.premMax,
        stdLeft: q.stdLeft,
        stdMax: q.stdMax,
      }),
      { reply_markup: buildPersistentKeyboard(lang) }
    );
    await openArticleForUser(env, user, targetId);
    return;
  }

  const intro = t(lang, alreadyCheckedIn ? "checkinAlready" : "checkinSuccess", {
    streak,
    premLeft: q.premLeft,
    premMax: q.premMax,
    stdLeft: q.stdLeft,
    stdMax: q.stdMax,
  });

  await sendTodayBriefingDm(env, user, { introText: intro });
}

async function handleSearchCommand(env, user, query) {
  const lang = user.lang || "en";
  if (!isUserVip(user)) {
    const vipBanner = await buildVipUnlockBannerHtml(env, lang);
    await sendMessage(env, user.user_id, t(lang, "vipOnlyFeature", { vipBanner }), {
      reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: "menu:vip" }]] },
    });
    return;
  }

  const q = String(query || "").trim();
  if (!q) {
    await sendMessage(env, user.user_id, t(lang, "searchPrompt"));
    return;
  }

  const results = await searchArticles(env, q, 8);
  if (!results.length) {
    await sendMessage(env, user.user_id, t(lang, "searchNoResults", { query: escapeHtml(q) }));
    return;
  }

  const lines = [t(lang, "searchResultsHeader", { query: escapeHtml(q) }), ""];
  for (let i = 0; i < results.length; i += 1) {
    const a = results[i];
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const icon = a.is_premium ? "💎" : a.category === "celebrity" ? "🗣️" : a.category === "tools" ? "🛠️" : "⚡";
    const xMeta = a.category === "celebrity" ? parseXMeta(a) : null;
    const cleanTitle = xMeta ? stripRedundantTweetPrefix(loc.title, xMeta) : loc.title;
    lines.push(
      formatEditorialListItem({
        index: i + 1,
        sourceName: `${icon} ${localizeSource(a.source, lang)}`,
        title: cleanTitle || loc.title,
        url: buildArticleDeepLink(env, a.id),
        lang,
      }),
      ""
    );
  }

  await sendMessage(env, user.user_id, lines.join("\n"));
}

async function handleGroupMessage(env, msg) {
  const chatId = msg.chat.id;
  const text = String(msg.text || "").trim();

  // Admin helper: send /chatid in any group to retrieve its exact -100... chat_id for TG_VIP_CHAT_ID
  if (/^\/chatid(?:@\w+)?\b/i.test(text) && isAdmin(env, msg.from?.id)) {
    const title = escapeHtml(msg.chat?.title || "Group");
    const cType = escapeHtml(msg.chat?.type || "group");
    await sendMessage(
      env,
      chatId,
      `🆔 <b>群组 ID 信息</b>\n` +
        `• 群名称：<b>${title}</b>\n` +
        `• 群类型：<code>${cType}</code>\n` +
        `• Chat ID：<code>${chatId}</code>\n\n` +
        `💡 <i>请复制上方数字 ID（含负号），在终端运行</i> <code>npx wrangler secret put TG_VIP_CHAT_ID</code> <i>粘贴即可生效。</i>`
    );
    return;
  }

  // Do not send public-group free check-in prompts inside the Private VIP Group
  if (env.TG_VIP_CHAT_ID && String(chatId) === String(env.TG_VIP_CHAT_ID)) {
    return;
  }

  // Welcome new members in their own Telegram client language with zero-command buttons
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
              { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") },
            ],
            [
              { text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") },
              { text: t(lang, "btnGuide"), url: buildActionDeepLink(env, "help") },
            ],
          ],
        },
      });
    }
    return;
  }

  // Admin utility commands inside group
  if (text.startsWith("/pinpanel") && isAdmin(env, msg.from?.id)) {
    await publishPinnedGroupPanel(env, chatId);
    return;
  }
  if (text.startsWith("/pushdigest") && isAdmin(env, msg.from?.id)) {
    await pushPublicScheduledDigest(env, "Live AI Briefing");
    return;
  }
  if (text.startsWith("/pushflash") && isAdmin(env, msg.from?.id)) {
    const latestRes = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'news' ORDER BY is_premium DESC, published_at DESC LIMIT 20"
    ).all();
    await pushPublicRealtimeFlash(env, latestRes.results || []);
    return;
  }

  // If a group member types /lang, /checkin, /vip, /help, /today -> show clean clickable deep-link buttons
  if (/^\/(lang|checkin|vip|help|today|start)(@[\w_]+)?\b/i.test(text)) {
    const user = await upsertUser(env, msg.from);
    const lang = user?.lang || "en";
    if (text.toLowerCase().startsWith("/lang")) {
      await sendMessage(env, chatId, t(lang, "chooseLangTitle"), {
        reply_markup: buildLanguageInlineKeyboard(true),
      });
      return;
    }
    await sendMessage(env, chatId, t(lang, "pinnedGroupPanel"), {
      reply_markup: {
        inline_keyboard: [
          [
            { text: t(lang, "btnCheckin"), url: buildActionDeepLink(env, "checkin") },
            { text: t(lang, "btnLang"), url: buildActionDeepLink(env, "lang") },
          ],
          [{ text: t(lang, "btnVip"), url: buildActionDeepLink(env, "vip") }],
        ],
      },
    });
  }
}

async function sendDndSettingsDm(env, user, editMsg = null) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const dnd = formatDndWindowLabel(user);
  const pad = (h) => `${String(h).padStart(2, "0")}:00`;

  const statusText = dnd.enabled
    ? isZh
      ? `🌙 <b>已开启</b> · <code>${dnd.range}</code>（<code>${dnd.tz}</code>）`
      : `🌙 <b>Enabled</b> · <code>${dnd.range}</code> (<code>${dnd.tz}</code>)`
    : isZh
      ? `🔔 <b>已关闭</b> · 全天 24 小时实时送达（<code>${dnd.tz}</code>）`
      : `🔔 <b>Off</b> · 24/7 real-time alerts (<code>${dnd.tz}</code>)`;

  const descText = isZh
    ? `• <b>静音时段</b>：每晚 <code>${dnd.range}</code> 暂停实时快报，不打扰休息。\n` +
      `• <b>早安速览</b>：结束整点（<code>${pad(dnd.endHour)}</code>）自动发 1 条 <b>☀️ VIP 早安速览</b>，补齐昨夜资讯。\n` +
      `• <b>自由设定</b>：可直接点下方 ➖/➕ 任意调起止小时，或直接发 <code>/dnd 22-8</code> 自定义。`
    : `• <b>Quiet Window</b>: Pauses alerts during <code>${dnd.range}</code> local time.\n` +
      `• <b>Morning Catch-Up</b>: Sends 1 <b>☀️ VIP Morning Catch-Up</b> at <code>${pad(dnd.endHour)}</code>.\n` +
      `• <b>Custom Time</b>: Tap ➖/➕ below to freely adjust any hour, or send <code>/dnd 22-8</code>.`;

  const text =
    (isZh ? `🌙 <b>VIP 推送免打扰设置</b>\n` : `🌙 <b>VIP Quiet Hours (DND)</b>\n`) +
    `<code>────────────────────────</code>\n\n` +
    `${isZh ? "当前状态" : "Status"}：${statusText}\n\n` +
    `${descText}`;

  const mark = (cond) => (cond ? "✓ " : "");
  const inlineKeyboard = [
    [
      { text: "➖ -1h", callback_data: "dnd:adj:start:-1" },
      {
        text: isZh ? `🌙 开始：${pad(dnd.startHour)}` : `🌙 Start: ${pad(dnd.startHour)}`,
        callback_data: "dnd:noop",
      },
      { text: "➕ +1h", callback_data: "dnd:adj:start:1" },
    ],
    [
      { text: "➖ -1h", callback_data: "dnd:adj:end:-1" },
      {
        text: isZh ? `☀️ 结束：${pad(dnd.endHour)}` : `☀️ End: ${pad(dnd.endHour)}`,
        callback_data: "dnd:noop",
      },
      { text: "➕ +1h", callback_data: "dnd:adj:end:1" },
    ],
    [
      {
        text: dnd.enabled
          ? isZh
            ? "🔕 暂停免打扰（改为全天）"
            : "🔔 Turn Off DND (24/7)"
          : isZh
            ? "🌙 开启免打扰"
            : "🌙 Turn On DND",
        callback_data: "dnd:toggle",
      },
      {
        text: isZh ? "↺ 默认 23:00–07:00" : "↺ Default 23–07",
        callback_data: "dnd:preset:1:23:7",
      },
    ],
    [
      { text: `${mark(dnd.tzOffset === 8)}UTC+8 北京`, callback_data: "dnd:tz:8" },
      { text: `${mark(dnd.tzOffset === 9)}UTC+9 东京`, callback_data: "dnd:tz:9" },
      { text: `${mark(dnd.tzOffset === 0)}UTC+0 伦敦`, callback_data: "dnd:tz:0" },
    ],
    [
      { text: `${mark(dnd.tzOffset === 1)}UTC+1 中欧`, callback_data: "dnd:tz:1" },
      { text: `${mark(dnd.tzOffset === -5)}UTC-5 美东`, callback_data: "dnd:tz:-5" },
      { text: `${mark(dnd.tzOffset === -8)}UTC-8 美西`, callback_data: "dnd:tz:-8" },
    ],
    [{ text: isZh ? "◀️ 返回 VIP 状态" : "◀️ Back to VIP", callback_data: "menu:vip" }],
  ];

  if (editMsg) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, text, {
      reply_markup: { inline_keyboard: inlineKeyboard },
    });
  } else {
    await sendMessage(env, user.user_id, text, {
      reply_markup: { inline_keyboard: inlineKeyboard },
    });
  }
}

async function sendAdminPanelDm(env, user) {
  const vip = isUserVip(user);
  const today = new Date().toISOString().slice(0, 10);
  const nowIso = new Date().toISOString();

  const totalUsers = (await env.DB.prepare("SELECT COUNT(*) as c FROM users").first())?.c || 0;
  const activeVips =
    (await env.DB.prepare("SELECT COUNT(*) as c FROM users WHERE vip_until IS NOT NULL AND vip_until > ?")
      .bind(nowIso)
      .first())?.c || 0;
  const todayCheckins =
    (await env.DB.prepare("SELECT COUNT(*) as c FROM daily_checkins WHERE checkin_date = ?")
      .bind(today)
      .first())?.c || 0;
  const paidOrders =
    await env.DB.prepare("SELECT COUNT(*) as c, COALESCE(SUM(base_amount), 0) as rev FROM orders WHERE status = 'paid'").first();
  const pendingOrders =
    (await env.DB.prepare("SELECT COUNT(*) as c FROM orders WHERE status = 'pending' AND expires_at > ?")
      .bind(nowIso)
      .first())?.c || 0;
  const totalArticles = (await env.DB.prepare("SELECT COUNT(*) as c FROM articles").first())?.c || 0;

  const text =
    `🛠️ <b>管理员控制台 &amp; 运营看板</b>\n` +
    `<code>────────────────────────</code>\n\n` +
    `👤 当前测试视角：<b>${vip ? "👑 VIP 会员视角（已解锁全部付费内容）" : "🆓 免费用户视角（可见遮蔽与限额）"}</b>\n\n` +
    `📊 <b>实时运营数据</b>\n` +
    `• 总用户数：<code>${totalUsers}</code>  |  今日签到：<code>${todayCheckins}</code>\n` +
    `• 有效 VIP：<code>${activeVips}</code>  |  已入库资讯：<code>${totalArticles}</code>\n` +
    `• 成交订单：<code>${paidOrders?.c || 0}</code>  |  累计收入：<code>$${Number(paidOrders?.rev || 0).toFixed(2)} USDT</code>\n` +
    `• 待支付订单：<code>${pendingOrders}</code>\n\n` +
    `💡 <i>手动赠送 VIP 命令：</i><code>/grantvip 用户ID 天数</code>`;

  await sendMessage(env, user.user_id, text, {
    reply_markup: {
      inline_keyboard: [
        [
          { text: "👑 切到 VIP 视角预览", callback_data: "admin:vip:on" },
          { text: "🆓 切回免费视角测试", callback_data: "admin:vip:off" },
        ],
        [
          { text: "💎 预览付费墙深度", callback_data: "admin:preview:premium" },
          { text: "🗣️ 预览大V与工具", callback_data: "admin:preview:extras" },
        ],
        [
          { text: "⚡ 预览新版 VIP 焦点快报", callback_data: "admin:preview:vipbrief" },
          { text: "🔄 刷新运营看板", callback_data: "admin:stats" },
        ],
      ],
    },
  });
}

async function handlePrivateMessage(env, msg) {
  const user = await upsertUser(env, msg.from);
  if (!user) return;
  const lang = user.lang || "en";
  const text = String(msg.text || "").trim();

  // 1. Check persistent bottom keyboard actions (works in ALL 15 languages!)
  const kbAction = matchKeyboardAction(text);
  if (kbAction === "checkin") return handleCheckinAction(env, user);
  if (kbAction === "today") return sendTodayBriefingDm(env, user);
  if (kbAction === "premium") return sendPremiumListDm(env, user);
  if (kbAction === "celebs") return sendCategoryExtrasDm(env, user, "celebrity");
  if (kbAction === "tools" || kbAction === "extras") return sendToolsRankDm(env, user);
  if (kbAction === "freebies") return sendPracticalCategoryDm(env, user, "freebies");
  if (kbAction === "vip") return sendVipMenuDm(env, user);
  if (kbAction === "lang") {
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false),
    });
    return;
  }

  // 2. Deep-link `/start <payload>` handling
  if (text.startsWith("/start")) {
    const payload = text.split(/\s+/)[1] || "";
    if (payload.startsWith("rt_")) {
      const artId = payload.slice(3);
      if (isUserVip(user)) {
        return openArticleForUser(env, user, artId);
      }
      const vipBanner = await buildVipUnlockBannerHtml(env, lang);
      await sendMessage(env, user.user_id, t(lang, "realtimeVipOnlyNotice", { vipBanner }), {
        reply_markup: {
          inline_keyboard: [
            [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
            [{ text: t(lang, "btnCheckin"), callback_data: "checkin" }],
          ],
        },
      });
      return;
    }
    if (payload.startsWith("vip_")) {
      const artId = payload.slice(4);
      if (isUserVip(user)) {
        return openArticleForUser(env, user, artId);
      }
      return sendVipLockedNotice(env, user);
    }
    if (payload.startsWith("art_")) {
      return openArticleForUser(env, user, payload.slice(4));
    }
    if (payload === "checkin") return handleCheckinAction(env, user);
    if (payload === "today") return sendTodayBriefingDm(env, user);
    if (payload === "vip") return sendVipMenuDm(env, user);
    if (payload === "extras") return sendCategoryExtrasDm(env, user, "celebrity");
    if (payload === "freebies") return sendPracticalCategoryDm(env, user, "freebies");
    if (payload === "dnd") return sendDndSettingsDm(env, user);
    if (payload === "lang") {
      await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
        reply_markup: buildLanguageInlineKeyboard(false),
      });
      return;
    }
    if (payload === "help") {
      await sendMessage(env, user.user_id, t(lang, "guideText"), {
        reply_markup: buildPersistentKeyboard(lang),
      });
      return;
    }

    // Standard /start: welcome + install persistent bottom menu buttons + show today's briefing
    await sendMessage(env, user.user_id, t(lang, "welcomeDm"), {
      reply_markup: buildPersistentKeyboard(lang),
    });
    return sendTodayBriefingDm(env, user);
  }

  // 3. Slash commands fallback
  if (text.startsWith("/checkin")) return handleCheckinAction(env, user);
  if (text.startsWith("/today")) return sendTodayBriefingDm(env, user);
  if (text.startsWith("/vip") || text.startsWith("/status")) return sendVipMenuDm(env, user);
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
      reply_markup: buildLanguageInlineKeyboard(false),
    });
    return;
  }
  if (text.startsWith("/help") || text.startsWith("/guide")) {
    await sendMessage(env, user.user_id, t(lang, "guideText"), {
      reply_markup: buildPersistentKeyboard(lang),
    });
    return;
  }
  if (text.startsWith("/search")) {
    const query = text.replace(/^\/search\s*/i, "").trim();
    return handleSearchCommand(env, user, query);
  }

  // 3.5 Admin-only preview toggle & live business dashboard
  if (isAdmin(env, user.user_id)) {
    if (text.startsWith("/adminstats") || text === "/admin") {
      return sendAdminPanelDm(env, user);
    }
    if (text.startsWith("/adminvip")) {
      const arg = (text.split(/\s+/)[1] || "").toLowerCase();
      const nowIso = new Date().toISOString();
      if (arg === "on") {
        const until = new Date(Date.now() + 365 * 86400 * 1000).toISOString();
        await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?")
          .bind(until, nowIso, user.user_id)
          .run();
        user.vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "off") {
        await env.DB.prepare("UPDATE users SET vip_until = NULL, updated_at = ? WHERE user_id = ?")
          .bind(nowIso, user.user_id)
          .run();
        user.vip_until = null;
        return sendAdminPanelDm(env, user);
      }
      return sendAdminPanelDm(env, user);
    }
    if (text.startsWith("/grantvip")) {
      const parts = text.split(/\s+/);
      const targetId = parseInt(parts[1] || "", 10);
      const days = Math.max(1, parseInt(parts[2] || "30", 10) || 30);
      if (Number.isFinite(targetId) && targetId > 0) {
        const until = new Date(Date.now() + days * 86400 * 1000).toISOString();
        await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?")
          .bind(until, new Date().toISOString(), targetId)
          .run();
        await sendMessage(
          env,
          user.user_id,
          `✅ 已为用户 <code>${targetId}</code> 开通 <b>${days} 天</b> VIP（至 ${until.slice(0, 16).replace("T", " ")} UTC）`
        );
      } else {
        await sendMessage(env, user.user_id, "用法：<code>/grantvip 用户ID 天数</code>");
      }
      return;
    }
  }

  // 4. Auto-detect raw TxHash submitted by user for instant fallback verification
  if (/^(0x)?[0-9a-fA-F]{64}$/.test(text)) {
    const res = await verifyManualTxHash(env, user.user_id, text);
    if (!res.ok) {
      await sendMessage(env, user.user_id, t(lang, "txVerifyFailed"));
    }
    return;
  }

  // 5. Any unknown message -> friendly persistent menu reminder instead of dead silence
  await sendMessage(env, user.user_id, t(lang, "guideText"), {
    reply_markup: buildPersistentKeyboard(lang),
  });
}

async function handleCallbackQuery(env, cb) {
  const user = await upsertUser(env, cb.from);
  if (!user) return;
  const lang = user.lang || "en";
  const data = String(cb.data || "");

  if (data === "noop") {
    return answerCallbackQuery(env, cb.id);
  }

  // Admin quick preview switch & live metrics buttons
  if (data.startsWith("admin:") && isAdmin(env, user.user_id)) {
    const nowIso = new Date().toISOString();
    if (data === "admin:vip:on") {
      const until = new Date(Date.now() + 365 * 86400 * 1000).toISOString();
      await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?")
        .bind(until, nowIso, user.user_id)
        .run();
      user.vip_until = until;
      await answerCallbackQuery(env, cb.id, "✅ 已切换至 VIP 会员视角", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:vip:off") {
      await env.DB.prepare("UPDATE users SET vip_until = NULL, updated_at = ? WHERE user_id = ?")
        .bind(nowIso, user.user_id)
        .run();
      user.vip_until = null;
      await answerCallbackQuery(env, cb.id, "✅ 已切回免费用户视角", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:stats") {
      await answerCallbackQuery(env, cb.id, "🔄 已刷新");
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:preview:premium") {
      await answerCallbackQuery(env, cb.id);
      return sendPremiumListDm(env, user);
    }
    if (data === "admin:preview:extras") {
      await answerCallbackQuery(env, cb.id);
      return sendVipExtrasDm(env, user);
    }
    if (data === "admin:preview:vipbrief") {
      await answerCallbackQuery(env, cb.id, "⚡ 生成中...");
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
        isChannel: false,
      });
      await sendMessage(env, user.user_id, card.text, {
        reply_markup: card.replyMarkup,
        protect_content: true,
      });
      return;
    }
  }

  if (data.startsWith("artpage:")) {
    const [, artId, pageStr] = data.split(":");
    const targetPage = Math.max(1, parseInt(pageStr || "1", 10) || 1);
    const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?").bind(artId).first();
    if (!article || !cb.message) {
      return answerCallbackQuery(env, cb.id);
    }
    if (!isUserVip(user) && !isFreeSampleItem(article)) {
      const qState = await getUserDailyQuotaState(env, user.user_id);
      if (!qState.readIds.has(article.id)) {
        await answerCallbackQuery(env, cb.id, "VIP only", true);
        return sendVipLockedNotice(env, user);
      }
    }
    const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
    const srcName = localizeSource(article.source, lang);
    const paginated = paginateArticleBody({
      rawBody: loc.body || loc.summary || "",
      lang,
      sourceName: srcName,
      page: targetPage,
    });
    await answerCallbackQuery(env, cb.id, `📄 ${paginated.page} / ${paginated.totalPages}`);
    await editMessageText(env, cb.message.chat.id, cb.message.message_id, paginated.html, {
      reply_markup: buildArticleActionKeyboard(article, lang, paginated.page, paginated.totalPages),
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
      return sendVipLockedNotice(env, user);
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

  if (data === "checkin") {
    await answerCallbackQuery(env, cb.id);
    return handleCheckinAction(env, user);
  }

  if (data === "today") {
    await answerCallbackQuery(env, cb.id);
    return sendTodayBriefingDm(env, user);
  }

  if (data === "menu:vip") {
    await answerCallbackQuery(env, cb.id);
    return sendVipMenuDm(env, user);
  }

  if (data === "menu:lang") {
    await answerCallbackQuery(env, cb.id);
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false),
    });
    return;
  }

  if (data === "menu:search") {
    await answerCallbackQuery(env, cb.id);
    await sendMessage(env, user.user_id, t(lang, "searchPrompt"));
    return;
  }

  if (data.startsWith("langart:")) {
    const artId = data.slice(8);
    await setPendingArticle(env, user.user_id, artId);
    await answerCallbackQuery(env, cb.id);
    await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
      reply_markup: buildLanguageInlineKeyboard(false),
    });
    return;
  }

  if (data.startsWith("lang:") || data.startsWith("glang:")) {
    const isGroup = data.startsWith("glang:");
    const newLang = data.split(":")[1] || "en";
    await setUserLanguage(env, user.user_id, newLang);
    user.lang = newLang;
    const meta = getLangMeta(newLang);
    await answerCallbackQuery(env, cb.id, `✅ ${meta.nativeName}`, false);

    if (!isGroup) {
      await sendMessage(
        env,
        user.user_id,
        t(newLang, "langUpdated", { langName: meta.label }),
        { reply_markup: buildPersistentKeyboard(newLang) }
      );
      if (user.pending_article_id) {
        const targetId = user.pending_article_id;
        await setPendingArticle(env, user.user_id, null);
        return openArticleForUser(env, user, targetId);
      }
      return sendTodayBriefingDm(env, user);
    }
    return;
  }

  if (data.startsWith("plan:")) {
    const planCode = data.slice(5);
    const foundingSold = await getFoundingSoldCount(env);
    const { plans } = getPricingPlans(env, foundingSold);
    const plan = plans[planCode];
    if (!plan) return answerCallbackQuery(env, cb.id, "Invalid plan");

    await answerCallbackQuery(env, cb.id);
    const planLabel = `${plan.days} Days VIP`;
    await sendMessage(
      env,
      user.user_id,
      t(lang, "chooseNetworkTitle", { planLabel, price: plan.price }),
      {
        reply_markup: {
          inline_keyboard: [
            [{ text: "⚡ Base — USDC (<$0.01 fee · Recommended)", callback_data: `pay:${planCode}:base_usdc` }],
            [{ text: "⚡ Base — USDT (<$0.01 fee)", callback_data: `pay:${planCode}:base_usdt` }],
            [{ text: "💎 TRON — USDT (TRC20)", callback_data: `pay:${planCode}:trc20` }],
            [{ text: t(lang, "btnBackToday"), callback_data: "menu:vip" }],
          ],
        },
      }
    );
    return;
  }

  if (data.startsWith("pay:")) {
    const [, planCode, network] = data.split(":");
    await answerCallbackQuery(env, cb.id);
    const created = await createVipOrder(env, user.user_id, planCode, network);
    if (created.error === "wallet_not_configured") {
      await sendMessage(env, user.user_id, t(lang, "walletNotConfigured"));
      return;
    }

    const planLabel = `${created.plan.days} Days VIP`;
    const msgText = t(lang, "orderCreated", {
      orderId: created.orderId,
      planLabel,
      days: created.plan.days,
      networkLabel: created.tokenInfo.networkLabel,
      address: created.payAddress,
      payAmount: created.payAmount,
      symbol: created.tokenInfo.symbol,
    });

    await sendMessage(env, user.user_id, msgText, {
      reply_markup: {
        inline_keyboard: [
          [{ text: t(lang, "btnPaidCheck"), callback_data: `verify:${created.orderId}` }],
          [
            { text: t(lang, "btnSubmitTx"), callback_data: `txprompt:${created.orderId}` },
            { text: t(lang, "btnCancelOrder"), callback_data: `cancel:${created.orderId}` },
          ],
        ],
      },
    });
    return;
  }

  if (data.startsWith("verify:")) {
    const orderId = data.slice(7);
    await answerCallbackQuery(env, cb.id, "⏳ Checking blockchain...", false);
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
    await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE order_id = ? AND user_id = ?")
      .bind(orderId, user.user_id)
      .run();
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
      await answerCallbackQuery(env, cb.id, "✅");
      const isZh = lang === "zh-hans" || lang === "zh-hant";
      await sendMessage(
        env,
        user.user_id,
        isZh
          ? `🔐 <b>VIP 专属私密频道通道</b>\n\n已为您生成一次性专属审批链接（点击后系统将在 1 秒内自动校验您的 VIP 身份并放行，转发给非会员无效）：`
          : `🔐 <b>Private VIP Channel Access</b>\n\nYour single-use approval link is ready (auto-approved for active VIPs; non-VIP requests are automatically declined):`,
        {
          reply_markup: {
            inline_keyboard: [[{ text: t(lang, "btnJoinVipGroup"), url: invite.result.invite_link }]],
          },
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
    return answerCallbackQuery(env, cb.id, "点击两侧 ➖ / ➕ 自由微调小时，或发 /dnd 22-8");
  }
  if (data === "dnd:toggle") {
    const cur = formatDndWindowLabel(user);
    const nextEnabled = !cur.enabled;
    await setUserDndSettings(env, user.user_id, { enabled: nextEnabled });
    user.dnd_enabled = nextEnabled ? 1 : 0;
    await answerCallbackQuery(env, cb.id, nextEnabled ? `🌙 已开启 ${cur.range}` : "🔔 已关闭免打扰");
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
      endHour: nextEnd,
    });
    user.dnd_enabled = 1;
    user.dnd_start_hour = nextStart;
    user.dnd_end_hour = nextEnd;
    await answerCallbackQuery(
      env,
      cb.id,
      `🌙 ${String(nextStart).padStart(2, "0")}:00–${String(nextEnd).padStart(2, "0")}:00`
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
    await answerCallbackQuery(env, cb.id, enabled ? `🌙 ${String(startHour).padStart(2, "0")}:00–${String(endHour).padStart(2, "0")}:00` : "🔔 24/7");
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
    await env.DB.prepare("UPDATE users SET realtime_enabled = ?, updated_at = ? WHERE user_id = ?")
      .bind(nextVal, new Date().toISOString(), user.user_id)
      .run();
    user.realtime_enabled = nextVal;
    await answerCallbackQuery(env, cb.id, nextVal ? "🔔 ON" : "🔕 OFF", false);
    await sendMessage(env, user.user_id, t(lang, "realtimeToggled", { state: nextVal ? "ON" : "OFF" }));
    return;
  }

  await answerCallbackQuery(env, cb.id);
}

async function handleChatJoinRequest(env, joinReq) {
  const chatId = joinReq.chat?.id;
  const user = await upsertUser(env, joinReq.from);
  if (!user || !chatId) return;

  // For the Private VIP Group, enforce active VIP subscription before approving
  if (String(chatId) === String(env.TG_VIP_CHAT_ID || "")) {
    if (isUserVip(user)) {
      await approveJoinRequest(env, chatId, user.user_id);
    } else {
      await declineJoinRequest(env, chatId, user.user_id);
      await sendVipMenuDm(env, user);
    }
  }
}

export async function handleTelegramUpdate(env, update) {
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
        `🆔 <b>频道 ID 信息（Channel）</b>\n` +
          `• 频道名称：<b>${title}</b>\n` +
          `• Chat ID：<code>${post.chat.id}</code>\n\n` +
          `💡 <i>请复制上方数字 ID（含负号），在终端运行</i> <code>npx wrangler secret put TG_VIP_CHAT_ID</code> <i>粘贴后，删掉这两条测试消息即可。</i>`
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
    if (/^\/pushflash(?:@\w+)?\b/i.test(text) && post.chat?.id) {
      const latestRes = await env.DB.prepare(
        "SELECT * FROM articles WHERE category = 'news' ORDER BY is_premium DESC, published_at DESC LIMIT 20"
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
