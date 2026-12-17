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

import {
  TOKEN_CONTRACTS,
  getAdminIds,
  getArticlePointCost,
  getPricingPlans,
  getQuotas,
  getWorkerTrackMode,
  isAdmin,
  normalizeProductLine,
} from "./config.js";
import {
  buildActionDeepLink,
  buildArticleDeepLink,
  buildFinanceArticleDeepLink,
  buildFinanceRealtimeDeepLink,
  buildFinanceVipDeepLink,
  buildFinVipUnlockBannerHtml,
  buildRealtimeDeepLink,
  buildVipArticleDeepLink,
  buildVipBriefingCard,
  buildVipUnlockBannerHtml,
  capDigestHeadline,
  curateVipBriefingSlice,
  extractCelebHandleLabel,
  fitDigestLinesForPhoto,
  fitTitledDigestForPhoto,
  getOtherCategoryBadge,
  getTrackBannerUrls,
  pickLeadAiPhoto,
  pickLeadFinancePhoto,
  publishPinnedGroupPanel,
  pushFinanceScheduledDigest,
  pushPublicRealtimeFlash,
  pushPublicScheduledDigest,
  trimConciseHeadline,
} from "./broadcaster.js";
import {
  formatDndWindowLabel,
  getArchiveLibraryPage,
  getArticlesByIds,
  getChannelWaveSnapshot,
  getFoundingSoldCount,
  getTodayOrderedBriefing,
  getTodayOrderedFinanceBriefing,
  getUserDailyQuotaState,
  isUserAiVip,
  isUserAnyVip,
  isUserFinVip,
  isUserVip,
  isUserVipForArticle,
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
  detectLanguage,
  getLangMeta,
  isCjkLang,
  localizeSource,
  matchKeyboardAction,
  t,
} from "./i18n.js";
import { createVipOrder, verifyManualTxHash, verifyPendingOrders } from "./payment.js";
import {
  applyCjkSpacing,
  formatArticleCaptionHtml,
  formatEditorialListItem,
  formatTweetCardHtml,
  formatVipHeadlineItem,
  paginateArticleBody,
  stripRedundantTweetPrefix,
  TRACK_DIVIDER_AI,
  TRACK_DIVIDER_FINANCE,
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
  sendRichPhotoOrMessage,
  sendVideo,
} from "./telegram.js";
import { rankAndDisperseNews } from "./ranker.js";
import { getLocalizedArticle, localizeArticlesBatch } from "./translator.js";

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

function resolvePendingTranslationMeta(pendingId) {
  const s = String(pendingId || "");
  if (s === "__tr_fin__") return { track: "fin", rawTrack: "fin", waveId: "" };
  if (s === "__tr_ai__" || s === "__tr_flash__") return { track: "ai", rawTrack: "ai", waveId: "" };
  const m = s.match(/^__tr_(ai|fin|flash)_([A-Za-z0-9]+)__$/);
  if (m) {
    return {
      track: m[1] === "fin" ? "fin" : "ai",
      rawTrack: m[1],
      waveId: m[2],
    };
  }
  return null;
}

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
    waveId,
  };
}

function formatWaveSecondaryLine(article, { title, url, isTrackVip, lang, maxLen }) {
  const src = localizeSource(article.source, lang);
  if (isTrackVip) {
    const clipped = capDigestHeadline(title, maxLen);
    return `▸ <b>${escapeHtml(src)}</b> · <a href="${url}">${escapeHtml(clipped)}</a>`;
  }
  return formatVipHeadlineItem({ sourceName: src, title, url, lang, maxLen });
}

async function sendChannelWaveTranslatedDm(
  env,
  user,
  waveId,
  { fallbackTrack = "ai", introText = "", allowPreview = false } = {}
) {
  const wave = await getChannelWaveSnapshot(env, waveId);
  if (!wave || !wave.kind) {
    return fallbackTrack === "fin"
      ? sendFinanceBriefingDm(env, user, { introText, allowPreview })
      : sendTodayBriefingDm(env, user, { introText, allowPreview });
  }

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
  if (!rowById.size) {
    return fallbackTrack === "fin"
      ? sendFinanceBriefingDm(env, user, { introText, allowPreview })
      : sendTodayBriefingDm(env, user, { introText, allowPreview });
  }

  const pickList = (ids = []) => (Array.isArray(ids) ? ids : []).map((id) => rowById.get(String(id))).filter(Boolean);
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const cjk = isCjkLang(lang);
  const isFin = wave.track === "fin";
  const isTrackVip = isFin ? isUserFinVip(user) : isUserAiVip(user);

  let effectiveIntro = introText;
  let needCheckinAction = false;
  if (!isTrackVip) {
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn && !allowPreview) {
      return sendCheckinPointsGateDm(env, user, isFin ? "fin" : "ai");
    }
    if (!qState.checkedIn) {
      needCheckinAction = true;
      const hint = isZh
        ? `🪙 <i>尚未签到（0/${qState.dailyPoints} 积分）· 签到领积分后即可点击下方标题解锁</i>`
        : `🪙 <i>Not checked in (0/${qState.dailyPoints} credits) · Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}\n${hint}` : hint;
    } else if (!effectiveIntro) {
      effectiveIntro = isZh
        ? `🪙 <i>今日剩余积分：<b>${qState.pointsLeft}/${qState.dailyPoints}</b>（点击任意新闻标题确认解锁）</i>`
        : `🪙 <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (Tap any headline to confirm unlock)</i>`;
    }
  }

  const titleMap = await localizeArticlesBatch(env, [...rowById.values()], lang);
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
      const celebPick = wave.celebId ? rowById.get(String(wave.celebId)) : null;
      if (celebPick) {
        const rawT = titleOf(celebPick);
        const handle = escapeHtml(extractCelebHandleLabel(celebPick));
        const cleanTitle = stripRedundantTweetPrefix(rawT, {
          name: handle.replace(/^@/, ""),
          handle: handle.startsWith("@") ? handle : "",
        });
        const concise = escapeHtml(trimConciseHeadline(cleanTitle || rawT, cjk ? 44 : 74));
        const extraCelebs = Number(wave.extraCelebs || 0);
        const moreBadge = extraCelebs > 0 ? ` ${t(lang, "flashMoreLockedTag", { n: extraCelebs })}` : "";
        prefixLines.push(
          `${t(lang, "flashCelebSection")}${moreBadge}`,
          `› <b>${handle}</b> · <a href="${buildVipArticleDeepLink(env, celebPick.id)}">${concise}</a>`,
          ""
        );
      }
      const toolPick = wave.toolId ? rowById.get(String(wave.toolId)) : null;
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
  const rows = [
    ...(needCheckinAction ? [[{ text: t(lang, "btnCheckin"), callback_data: `checkinw:${wave.waveId}` }]] : []),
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

  const { aiBanner, financeBanner } = getTrackBannerUrls(env);
  await sendRichPhotoOrMessage(env, user.user_id, captionText, {
    photoUrl: isFin ? financeBanner : aiBanner,
    reply_markup: { inline_keyboard: rows },
  });
}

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
            { text: t(lang, "btnLang"), callback_data: langCb },
          ],
        ],
      },
    }
  );
}

async function dispatchTranslatedBriefingDm(
  env,
  user,
  track = "ai",
  { introText = "", allowPreview = false, waveId = "" } = {}
) {
  if (waveId) {
    return sendChannelWaveTranslatedDm(env, user, waveId, {
      fallbackTrack: track,
      introText,
      allowPreview,
    });
  }
  if (track === "fin") {
    return sendFinanceBriefingDm(env, user, { introText, allowPreview });
  }
  return sendTodayBriefingDm(env, user, { introText, allowPreview });
}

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
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    if (!qState.checkedIn) {
      needCheckinAction = true;
      const hint = isZh
        ? `🪙 <i>尚未签到（0/${qState.dailyPoints} 积分）· 签到领积分后即可点击下方标题解锁</i>`
        : `🪙 <i>Not checked in (0/${qState.dailyPoints} credits) · Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}\n${hint}` : hint;
    } else if (!effectiveIntro && qState.checkedIn) {
      effectiveIntro = isZh
        ? `🪙 <i>今日剩余积分：<b>${qState.pointsLeft}/${qState.dailyPoints}</b>（💎 付费 2 分 · ⚡ 快讯 1 分 · 全库/推送皆可用积分解锁）</i>`
        : `🪙 <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (💎 2 pts · ⚡ 1 pt · Unlocks briefings, pushes &amp; archive)</i>`;
    }
  }
  const { freePremium, freeStandard, maskedTeasers } = await getTodayOrderedBriefing(env, {
    premiumLimit: quotas.premium,
    standardLimit: quotas.standard,
    teaserLimit: vip ? 5 : 4,
  });

  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const todayLabel = new Date().toISOString().slice(0, 10);
  const lines = [
    t(lang, "digestHeader", { slotLabel: todayLabel }),
    TRACK_DIVIDER_AI,
    t(lang, "aiTrackQuote"),
    "",
  ];
  if (effectiveIntro) {
    lines.push(effectiveIntro, "");
  }

  const aiTitleMap = await localizeArticlesBatch(
    env,
    [...freePremium, ...freeStandard, ...maskedTeasers],
    lang
  );
  const aiTitleOf = (a) => aiTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  if (freePremium.length) {
    lines.push(t(lang, "sectionPremiumFree", { n: quotas.premium }), "");
    for (let i = 0; i < freePremium.length; i += 1) {
      const a = freePremium[i];
      const qTag = Number(a.quality_score || 0) >= 68 ? ` · ⭐${Math.round(Number(a.quality_score))}` : "";
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `${localizeSource(a.source, lang)}${qTag}`,
          title: aiTitleOf(a),
          url: buildArticleDeepLink(env, a.id),
          lang,
          track: "ai",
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
      const qTag = Number(a.quality_score || 0) >= 68 ? ` · ⭐${Math.round(Number(a.quality_score))}` : "";
      lines.push(
        formatEditorialListItem({
          index: num,
          sourceName: `${localizeSource(a.source, lang)}${qTag}`,
          title: aiTitleOf(a),
          url: buildArticleDeepLink(env, a.id),
          lang,
          track: "ai",
        }),
        ""
      );
    }
  }

  const vipHeaderLines = maskedTeasers.length
    ? [
        vip
          ? isZh
            ? "🔥 <b>VIP 深度增补</b>  <i>更多高分报道</i>"
            : "🔥 <b>VIP Extended Feed</b>  <i>More Top Reports</i>"
          : t(lang, "sectionMaskedVip"),
        "",
      ]
    : [];
  const vipCap = isCjkLang(lang) ? 38 : 66;
  const vipItemLines = maskedTeasers.map((a) => {
    const tTitle = aiTitleOf(a);
    const src = localizeSource(a.source, lang);
    const url = buildVipArticleDeepLink(env, a.id);
    if (vip) {
      const cleanT = tTitle.length > vipCap ? `${tTitle.slice(0, vipCap - 1).trim()}…` : tTitle;
      return `▸ <b>${escapeHtml(src)}</b> · <a href="${url}">${escapeHtml(cleanT)}</a>`;
    }
    return formatVipHeadlineItem({ sourceName: src, title: tTitle, url, lang, maxLen: vipCap });
  });

  const suffixLines = vip
    ? [
        TRACK_DIVIDER_AI,
        isZh
          ? "📚 <i>点下方「AI 资讯库」翻阅全库报道及同主题多信源对比</i>"
          : "📚 <i>Tap AI Library below to browse the full archive &amp; same-topic reports</i>",
      ]
    : [TRACK_DIVIDER_AI, await buildVipUnlockBannerHtml(env, lang)];
  const compactSuffixLines = vip
    ? suffixLines
    : [TRACK_DIVIDER_AI, await buildVipUnlockBannerHtml(env, lang, { compact: true })];

  const captionText = fitDigestLinesForPhoto(
    lines,
    vipHeaderLines,
    vipItemLines,
    suffixLines,
    compactSuffixLines
  );

  // Mobile-crisp 3-row layout: Track Switch (2) -> AI Zone (2) -> Short Utilities (3, zero truncation!)
  const rows = [
    ...(needCheckinAction ? [[{ text: t(lang, "btnCheckin"), callback_data: "checkin:ai" }]] : []),
    [
      { text: `✓ ${t(lang, "trackSelectAiTab")}`, callback_data: "today:ai" },
      { text: t(lang, "trackSelectFinTab"), callback_data: "today:finance" },
    ],
    [
      { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
      { text: t(lang, "btnExtrasShort"), callback_data: "extras:celebrity" },
    ],
    [
      { text: t(lang, "btnSearchAiLib"), callback_data: "libsearch:ai" },
      { text: t(lang, "btnLangShort"), callback_data: "menu:lang:ai" },
      { text: t(lang, "btnVipShort"), callback_data: "menu:vip" },
    ],
  ];

  const { aiBanner } = getTrackBannerUrls(env);
  await sendRichPhotoOrMessage(env, user.user_id, captionText, {
    photoUrl: aiBanner,
    reply_markup: { inline_keyboard: rows },
  });
}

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
      const hint = isZh
        ? `🪙 <i>尚未签到（0/${qState.dailyPoints} 积分）· 签到领积分后即可点击下方标题解锁</i>`
        : `🪙 <i>Not checked in (0/${qState.dailyPoints} credits) · Tap Check-in below to unlock reading</i>`;
      effectiveIntro = effectiveIntro ? `${effectiveIntro}\n${hint}` : hint;
    } else if (!effectiveIntro && qState.checkedIn) {
      effectiveIntro = isZh
        ? `🪙 <i>今日剩余积分：<b>${qState.pointsLeft}/${qState.dailyPoints}</b>（🏦 财经 2 分/篇 · 定时快报/库内皆可积分解锁）</i>`
        : `🪙 <i>Credits: <b>${qState.pointsLeft}/${qState.dailyPoints}</b> (🏦 2 pts · Unlocks briefings, pushes &amp; archive)</i>`;
    }
  }
  const { freeFinance, maskedFinance } = await getTodayOrderedFinanceBriefing(env, {
    freeLimit: quotas.finance,
    teaserLimit: finVip ? 5 : 4,
  });

  const todayLabel = new Date().toISOString().slice(0, 10);
  const lines = [
    t(lang, "finTodayHeader", { slotLabel: todayLabel }),
    TRACK_DIVIDER_FINANCE,
    t(lang, "finTrackQuote"),
    "",
  ];
  if (effectiveIntro) {
    lines.push(effectiveIntro, "");
  }

  const finDmTitleMap = await localizeArticlesBatch(env, [...freeFinance, ...maskedFinance], lang);
  const finDmTitleOf = (a) => finDmTitleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";

  if (freeFinance.length) {
    lines.push(t(lang, "sectionFinanceFree", { n: quotas.finance }), "");
    for (let i = 0; i < freeFinance.length; i += 1) {
      const a = freeFinance[i];
      const qTag = Number(a.quality_score || 0) >= 68 ? ` · ⭐${Math.round(Number(a.quality_score))}` : "";
      lines.push(
        formatEditorialListItem({
          index: i + 1,
          sourceName: `🏦 ${localizeSource(a.source, lang)}${qTag}`,
          title: finDmTitleOf(a),
          url: buildFinanceArticleDeepLink(env, a.id),
          lang,
          track: "finance",
        }),
        ""
      );
    }
  } else {
    lines.push(t(lang, "articleNotFound"), "");
  }

  const finVipHeaderLines = maskedFinance.length
    ? [
        finVip
          ? isZh
            ? "💹 <b>财经 VIP 增补</b>  <i>更多高分内参</i>"
            : "💹 <b>Finance VIP Extended</b>  <i>More Top Reports</i>"
          : t(lang, "sectionMaskedVip"),
        "",
      ]
    : [];
  const finCap = isCjkLang(lang) ? 38 : 66;
  const finVipItemLines = maskedFinance.map((a) => {
    const tTitle = finDmTitleOf(a);
    const src = localizeSource(a.source, lang);
    const url = buildFinanceVipDeepLink(env, a.id);
    if (finVip) {
      const cleanT = tTitle.length > finCap ? `${tTitle.slice(0, finCap - 1).trim()}…` : tTitle;
      return `▸ <b>${escapeHtml(src)}</b> · <a href="${url}">${escapeHtml(cleanT)}</a>`;
    }
    return formatVipHeadlineItem({ sourceName: src, title: tTitle, url, lang, maxLen: finCap });
  });

  const finSuffixLines = finVip
    ? [
        TRACK_DIVIDER_FINANCE,
        isZh
          ? "🏛️ <i>点下方「财经资讯库」翻阅全部经济报道与同题多信源对比</i>"
          : "🏛️ <i>Tap Finance Library below to browse all macro reports &amp; multi-source coverage</i>",
      ]
    : [TRACK_DIVIDER_FINANCE, await buildFinVipUnlockBannerHtml(env, lang)];
  const finCompactSuffixLines = finVip
    ? finSuffixLines
    : [TRACK_DIVIDER_FINANCE, await buildFinVipUnlockBannerHtml(env, lang, { compact: true })];

  const finCaptionText = fitDigestLinesForPhoto(
    lines,
    finVipHeaderLines,
    finVipItemLines,
    finSuffixLines,
    finCompactSuffixLines
  );

  // Mobile-crisp 3-row layout: Track Switch (2) -> Finance Library & Search (2) -> Short Utilities (2-3, zero truncation!)
  const rows = [
    ...(needCheckinAction ? [[{ text: t(lang, "btnFinanceCheckin"), callback_data: "checkin:fin" }]] : []),
    [
      { text: t(lang, "trackSelectAiTab"), callback_data: "today:ai" },
      { text: `✓ ${t(lang, "trackSelectFinTab")}`, callback_data: "today:finance" },
    ],
    [
      { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
      { text: t(lang, "btnSearchFinLib"), callback_data: "libsearch:fin" },
    ],
    finVip
      ? [
          { text: t(lang, "btnLang"), callback_data: "menu:lang:fin" },
          { text: t(lang, "btnVipShort"), callback_data: "vip:track:finance" },
        ]
      : [
          { text: t(lang, "btnFinVipShort"), callback_data: "vip:track:finance" },
          { text: t(lang, "btnBundleShort"), callback_data: "vip:track:bundle" },
          { text: t(lang, "btnLangShort"), callback_data: "menu:lang:fin" },
        ],
  ];

  const { financeBanner } = getTrackBannerUrls(env);
  await sendRichPhotoOrMessage(env, user.user_id, finCaptionText, {
    photoUrl: financeBanner,
    reply_markup: { inline_keyboard: rows },
  });
}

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
          maxLen: isCjkLang(lang) ? 44 : 74,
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

function extractArticlePlayableVideos(article) {
  const out = [];
  const seen = new Set();
  const pushVid = (raw) => {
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
  };

  if (article?.video_url) pushVid(article.video_url);
  for (const v of parseJsonArray(article?.inline_videos)) {
    pushVid(v);
    if (out.length >= 6) break;
  }
  return out;
}

function buildArticleActionKeyboard(article, lang, page, totalPages, { extraVideoLinks = [] } = {}) {
  const actionRows = [];
  const isZh = lang === "zh-hans" || lang === "zh-hant";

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

  // Playable video links (YouTube/Vimeo/publisher embeds or fallback MP4 links)
  const vids = Array.isArray(extraVideoLinks) ? extraVideoLinks.slice(0, 3) : [];
  if (vids.length) {
    for (let i = 0; i < vids.length; i += 1) {
      const v = vids[i];
      const lbl =
        vids.length > 1
          ? isZh
            ? `🎬 播放相关视频 ${i + 1}`
            : `🎬 Watch Video ${i + 1}`
          : isZh
            ? "🎬 播放相关视频"
            : "🎬 Watch Related Video";
      actionRows.push([{ text: lbl, url: v.url }]);
    }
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

  const isFinArt = article.category === "finance";
  const backCallback = isFinArt ? "today:finance" : "today:ai";
  const libCallback = isFinArt ? "lib:fin:1:latest" : "lib:ai:1:latest";
  const libLabel = isFinArt ? t(lang, "btnFinLibrary") : t(lang, "btnAiLibrary");
  const backLabel = isFinArt
    ? isZh ? "💹 返回财经精选" : "💹 Finance Desk"
    : isZh ? "🤖 返回 AI 精选" : "🤖 AI Briefing";
  actionRows.push([
    { text: libLabel, callback_data: libCallback },
    { text: backLabel, callback_data: backCallback },
  ]);

  return { inline_keyboard: actionRows };
}

export function isArticleAllowedForFreeUser(
  articleId,
  { freePremium = [], freeStandard = [], freeFinance = [], readIds = new Set() } = {}
) {
  const id = String(articleId || "");
  if (!id) return false;
  if (readIds && typeof readIds.has === "function" && readIds.has(id)) {
    return true;
  }
  const allowedIds = new Set(
    [...freePremium, ...freeStandard, ...freeFinance].map((a) => String(a?.id || ""))
  );
  return allowedIds.has(id);
}

/**
 * Returns true if the article category participates in the daily check-in credit unlock system.
 * Tweets (`celebrity`) and tools/practical extras are strictly 1-free-sample + paid VIP only.
 */
function isCreditUnlockableCategory(category) {
  return category === "news" || category === "finance";
}

function getStrictVipButtons(lang, article = null) {
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const cat = String(article?.category || "");
  if (cat === "celebrity") {
    return [
      [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
      [{ text: isZh ? "🗣️ 看唯一免费大V样板" : "🗣️ View 1 Free Leader Sample", callback_data: "xfeed:0" }],
    ];
  }
  if (cat === "tools" || cat === "freebies" || cat === "consumer_ai" || cat === "playbooks" || cat === "prompts") {
    return [
      [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
      [{ text: isZh ? "🛠️ 看唯一免费工具样板" : "🛠️ View 1 Free Tool Sample", callback_data: "extras:tools" }],
    ];
  }
  return [
    [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
    [{ text: t(lang, "btnBackToday"), callback_data: "today" }],
  ];
}

async function sendStrictVipFeatureNotice(env, user, article = null) {
  const lang = user.lang || "en";
  const vipBanner = await buildVipUnlockBannerHtml(env, lang);
  await sendMessage(env, user.user_id, t(lang, "vipOnlyFeature", { vipBanner }), {
    reply_markup: { inline_keyboard: getStrictVipButtons(lang, article) },
  });
}

async function sendInsufficientCreditsNotice(env, user, article, cost, qState) {
  const lang = user.lang || "en";
  const isFin = article.category === "finance";
  const vipBanner = isFin ? await buildFinVipUnlockBannerHtml(env, lang) : await buildVipUnlockBannerHtml(env, lang);
  const inlineKeyboard = isFin
    ? [
        [
          { text: t(lang, "btnFinanceVipDetail"), callback_data: "vip:track:finance" },
          { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" },
        ],
        [{ text: t(lang, "btnFinanceToday"), callback_data: "today:finance" }],
      ]
    : [
        [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
        [{ text: t(lang, "btnBackToday"), callback_data: "today:ai" }],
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
      vipBanner,
    }),
    { reply_markup: { inline_keyboard: inlineKeyboard } }
  );
}

async function sendCreditUnlockConfirmDm(env, user, article, cost, qState) {
  const lang = user.lang || "en";
  const isFin = article.category === "finance";
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: true });
  const badge = isFin ? "🏦" : Number(article.is_premium || 0) === 1 ? "💎" : "⚡";
  const srcName = localizeSource(article.source, lang);
  const qScore = Number(article.quality_score || 0);
  const scoreTag = qScore > 0 ? ` · ⭐${Math.round(qScore)}` : "";
  const afterPoints = Math.max(0, qState.pointsLeft - cost);

  const msgText = t(lang, "creditConfirmCard", {
    badge,
    sourceName: escapeHtml(srcName),
    scoreTag,
    title: escapeHtml(loc.title || article.title_en || article.title_zh || ""),
    cost,
    pointsLeft: qState.pointsLeft,
    dailyPoints: qState.dailyPoints,
    afterPoints,
  });

  const vipRow = isFin
    ? [
        { text: t(lang, "btnFinanceVipDetail"), callback_data: "vip:track:finance" },
        { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" },
      ]
    : [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }];

  const backRow = [
    { text: isFin ? t(lang, "btnFinanceToday") : t(lang, "btnBackToday"), callback_data: isFin ? "today:finance" : "today:ai" },
  ];

  await sendMessage(env, user.user_id, msgText, {
    reply_markup: {
      inline_keyboard: [
        [{ text: t(lang, "btnConfirmCreditUnlock", { cost }), callback_data: `unlock:${article.id}` }],
        vipRow,
        backRow,
      ],
    },
  });
}

async function deliverArticleContent(env, user, article, { creditFooterLine = "" } = {}) {
  const lang = user.lang || "en";
  if (article.category === "celebrity") {
    return sendSingleXArticleDm(env, user, article);
  }

  // Fetch localized article (0ms for en / zh-hans / cached; lazy Gemini translate for other 13 langs)
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
  const srcName = localizeSource(article.source, lang);
  const badge =
    article.category === "finance"
      ? "📈"
      : article.is_premium
        ? "💎"
        : article.category === "celebrity"
          ? "🗣️"
          : article.category === "tools"
            ? "🛠️"
            : "⚡";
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
    readMinutes,
  });

  const coverUrl = normalizeImageUrl(env, article.cover_image);

  // Send Cover Photo + Title + Blockquote Key Takeaways card first (single alert tone)
  let sentPhoto = false;
  if (coverUrl) {
    const photoRes = await sendPhoto(env, user.user_id, coverUrl, captionHtml, {
      protect_content: Boolean(article.is_premium),
    });
    sentPhoto = Boolean(photoRes?.ok);
  }

  // Clean white-background Kindle-style pagination (NO pink blockquote wall for long text!)
  const paginated = paginateArticleBody({
    rawBody: bodyRaw,
    lang,
    sourceName: srcName,
    page: 1,
    includeHeaderHtml: sentPhoto ? "" : captionHtml,
  });

  const playableVideos = extractArticlePlayableVideos(article);
  const firstMp4 = playableVideos.find((v) => v.type === "mp4");
  let bodyHtml = paginated.html || captionHtml;
  if (creditFooterLine && bodyHtml.length + creditFooterLine.length + 12 <= 3950) {
    bodyHtml = `${bodyHtml}\n\n${creditFooterLine}`;
  }

  await sendMessage(env, user.user_id, bodyHtml, {
    protect_content: Boolean(article.is_premium),
    disable_notification: sentPhoto,
    reply_markup: buildArticleActionKeyboard(article, lang, paginated.page, paginated.totalPages, {
      extraVideoLinks: playableVideos.filter((v) => !firstMp4 || v.url !== firstMp4.url),
    }),
  });

  // Deliver playable MP4 natively inline (silent follow-up so phone chimes only once!)
  if (firstMp4) {
    const vidCap = `🎬 <b>${escapeHtml(loc.title.slice(0, 120))}</b>`;
    const vRes = await sendVideo(env, user.user_id, firstMp4.url, vidCap, {
      protect_content: Boolean(article.is_premium),
      disable_notification: true,
    });
    if (!vRes?.ok) {
      const isZh = lang === "zh-hans" || lang === "zh-hant";
      await sendMessage(
        env,
        user.user_id,
        isZh ? "🎬 相关视频直链（点击播放）：" : "🎬 Related playable video:",
        {
          disable_notification: true,
          reply_markup: {
            inline_keyboard: [[{ text: isZh ? "🎬 立即播放视频" : "🎬 Watch Video", url: firstMp4.url }]],
          },
        }
      );
    }
  }

  // Send ALL additional verified inline article images silently in one grouped album
  const inlineImgs = parseJsonArray(article.inline_images)
    .map((u) => normalizeImageUrl(env, typeof u === "object" && u ? u.url : u))
    .filter((u) => u && u !== coverUrl)
    .slice(0, 10);
  if (inlineImgs.length) {
    await sendMediaGroup(env, user.user_id, inlineImgs, {
      protect_content: Boolean(article.is_premium),
      disable_notification: true,
    });
  }
}

/**
 * Core article reader:
 * - News & Finance: Track VIPs read free unlimited; non-VIPs unlock ANY article via visible credit consumption (check-in + confirm + receipt).
 * - Tweets (`celebrity`) & Tools/Extras: strictly 1 free sample + paid VIP only (credits NEVER accepted).
 */
async function openArticleForUser(
  env,
  user,
  articleId,
  { mode = "free", isVipLink = false, skipConfirm = false } = {}
) {
  const lang = user.lang || "en";
  const article = await env.DB.prepare("SELECT * FROM articles WHERE id = ?")
    .bind(articleId)
    .first();

  if (!article) {
    await sendMessage(env, user.user_id, t(lang, "articleNotFound"), {
      reply_markup: {
        inline_keyboard: [
          [
            { text: t(lang, "btnToday"), callback_data: "today:ai" },
            { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" },
          ],
        ],
      },
    });
    return;
  }

  // 1. Tweets & Tools / Extras -> strictly 1 free sample + Paid VIP ONLY (NO credits allowed)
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

  // 2. News & Finance -> Track VIP reads free; Non-VIP consumes daily check-in credits transparently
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
      dailyPoints: qState.dailyPoints,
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
            isFin
              ? [
                  { text: t(lang, "btnFinanceVipDetail"), callback_data: "vip:track:finance" },
                  { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" },
                ]
              : [{ text: t(lang, "btnVip"), callback_data: "menu:vip" }],
          ],
        },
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
    dailyPoints: qState.dailyPoints,
  });
  return deliverArticleContent(env, user, article, { creditFooterLine });
}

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
  const vipBanner =
    track === "finance" ? await buildFinVipUnlockBannerHtml(env, lang) : await buildVipUnlockBannerHtml(env, lang);

  const fmtDate = (iso) => String(iso || "").slice(0, 16).replace("T", " ");
  const isZhLang = lang === "zh-hans" || lang === "zh-hant";
  const creditTag = isZhLang ? "🪙 签到积分" : "🪙 Credits";
  const aiStatus = aiVip ? `✅ ${fmtDate(user.vip_until)} UTC` : creditTag;
  const finStatus = finVip ? `✅ ${fmtDate(user.fin_vip_until)} UTC` : creditTag;
  let statusLine = "";
  if (anyVip) {
    statusLine = `👑 <b>AI VIP:</b> ${aiStatus}  |  <b>Finance VIP:</b> ${finStatus}\n\n`;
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
      finMax: q.finMax,
    })}\n\n`;
  }

  const foundingLine = isFoundingOpen
    ? t(lang, "foundingOpenText", { left: foundingLeft, limit: foundingLimit })
    : t(lang, "foundingClosedText");

  const titleKey =
    track === "finance" ? "vipMenuTitleFin" : track === "bundle" ? "vipMenuTitleBundle" : "vipMenuTitle";

  const text =
    statusLine +
    t(lang, titleKey, {
      foundingLine,
      vipBanner,
    });

  const markTrack = (candidate, key) => `${track === candidate ? "• " : ""}${t(lang, key)}`;
  const pctOff = Math.round((1 - (bundleDiscount || 0.7)) * 100) || 30;
  const bundleOrigTag = (p) => (track === "bundle" && p.bundleOrigSum ? ` (${pctOff}% OFF)` : "");

  const rows = [
    [
      { text: markTrack("ai", "btnPlanTrackAi"), callback_data: "vip:track:ai" },
      { text: markTrack("finance", "btnPlanTrackFin"), callback_data: "vip:track:finance" },
      { text: markTrack("bundle", "btnPlanTrackBundle"), callback_data: "vip:track:bundle" },
    ],
    [
      {
        text:
          t(lang, "planQuarterBtn", {
            price: plans.quarter.price,
            avg: plans.quarter.monthlyAvg,
          }) + bundleOrigTag(plans.quarter),
        callback_data: `plan:${track}:quarter`,
      },
    ],
    [
      {
        text:
          t(lang, "planYearBtn", {
            price: plans.year.price,
            avg: plans.year.monthlyAvg,
          }) + bundleOrigTag(plans.year),
        callback_data: `plan:${track}:year`,
      },
    ],
    [
      {
        text: t(lang, "planMonthBtn", { price: plans.month.price }) + bundleOrigTag(plans.month),
        callback_data: `plan:${track}:month`,
      },
    ],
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
    rows.push([
      { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
      { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
    ]);
  }
  rows.push([{ text: t(lang, "btnLang"), callback_data: "menu:lang" }]);

  if (isAdmin(env, user.user_id)) {
    rows.push([{ text: "🛠️ 管理员面板（一键切换 VIP / 免费视角）", callback_data: "admin:stats" }]);
  }

  if (editMsg) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, text, {
      reply_markup: { inline_keyboard: rows },
    });
  } else {
    await sendMessage(env, user.user_id, text, {
      reply_markup: { inline_keyboard: rows },
    });
  }
}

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
    readCount: q.readIds.size,
  });

  // Seamless UX: if user clicked a check-in-eligible headline or pending translation first, resume it right away!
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

  // One-step track check-in (e.g. clicking "📅 Check-in Finance" button on Finance card or gated Finance/AI DM)
  if (targetTrack === "fin" || targetTrack === "ai") {
    await sendMessage(env, user.user_id, summaryMsg, { reply_markup: buildPersistentKeyboard(lang, kbMode) });
    return dispatchTranslatedBriefingDm(env, user, targetTrack);
  }

  // Generic check-in: clean 2x2 self-selection between Daily Briefings & Separated Libraries
  await sendMessage(env, user.user_id, `${summaryMsg}\n\n${t(lang, "checkinPickPrompt")}`, {
    reply_markup: {
      inline_keyboard: [
        [
          { text: t(lang, "btnToday"), callback_data: "today:ai" },
          { text: t(lang, "btnFinanceToday"), callback_data: "today:finance" },
        ],
        [
          { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
          { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
        ],
      ],
    },
  });
}

/**
 * Strictly separated, interactive Full Archive Library for AI (`category='news'`)
 * and Economic/Finance (`category='finance'`).
 * Shows ALL stored reports — including unpushed same-topic multi-source versions
 * and lower-scoring articles — with in-place pagination, sort toggle & 1-step search.
 */
async function sendArchiveLibraryDm(
  env,
  user,
  track = "ai",
  { page = 1, sort = "latest", editMsg = null } = {}
) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const isFin = track === "finance" || track === "fin";
  const trackCode = isFin ? "fin" : "ai";
  const safeSort = sort === "score" ? "score" : "latest";

  const lib = await getArchiveLibraryPage(env, {
    track: isFin ? "finance" : "ai",
    page,
    pageSize: 8,
    sort: safeSort,
  });

  const divider = isFin ? TRACK_DIVIDER_FINANCE : TRACK_DIVIDER_AI;
  const header = isFin
    ? isZh
      ? `🏛️ <b>【经济财经资讯库 · 全库档案】</b>`
      : `🏛️ <b>[MACRO FINANCE LIBRARY · Full Archive]</b>`
    : isZh
      ? `📚 <b>【AI 资讯库 · 全库档案】</b>`
      : `📚 <b>[AI NEWS LIBRARY · Full Archive]</b>`;

  const sortLabel =
    safeSort === "score"
      ? isZh ? "⭐ 按评分优先" : "⭐ Top Score"
      : isZh ? "🕒 按最新发布" : "🕒 Latest First";

  const quoteNote = isFin
    ? isZh
      ? `<blockquote>🟡 <b>独立财经全库</b> · 收录全部已抓取的经济财经报道（含未推送的同题多信源与低分稿，永不删除）\n📊 共 <code>${lib.total}</code> 篇  ·  ${sortLabel}  ·  第 <code>${lib.page}/${lib.totalPages}</code> 页</blockquote>`
      : `<blockquote>🟡 <b>Dedicated Finance Archive</b> · All crawled macro/finance reports (including unpushed same-topic & lower-score reports, never deleted)\n📊 <code>${lib.total}</code> items  ·  ${sortLabel}  ·  Page <code>${lib.page}/${lib.totalPages}</code></blockquote>`
    : isZh
      ? `<blockquote>🔵 <b>独立 AI 全库</b> · 收录全部已抓取的前沿 AI 报道（含未推送的同题多信源与低分稿，永不删除）\n📊 共 <code>${lib.total}</code> 篇  ·  ${sortLabel}  ·  第 <code>${lib.page}/${lib.totalPages}</code> 页</blockquote>`
      : `<blockquote>🔵 <b>Dedicated AI Archive</b> · All crawled AI reports (including unpushed same-topic & lower-score reports, never deleted)\n📊 <code>${lib.total}</code> items  ·  ${sortLabel}  ·  Page <code>${lib.page}/${lib.totalPages}</code></blockquote>`;

  const lines = [header, divider, quoteNote, ""];

  if (!lib.items.length) {
    lines.push(isZh ? "<i>该资讯库暂无已入库文章，请稍后刷新。</i>" : "<i>No archived items in this library yet.</i>");
  } else {
    const titleMap = await localizeArticlesBatch(env, lib.items, lang);
    const titleOf = (a) => titleMap.get(String(a.id))?.title || a.title_en || a.title_zh || "";
    const offsetBase = (lib.page - 1) * lib.pageSize;
    for (let i = 0; i < lib.items.length; i += 1) {
      const a = lib.items[i];
      const qScore = Number(a.quality_score || 0);
      const qTag = qScore > 0 ? ` · ⭐${Math.round(qScore)}` : "";
      const shortDay = String(a.published_at || "").slice(5, 10);
      const dayTag = shortDay ? ` · ${shortDay}` : "";
      const icon = isFin ? "🏦" : Number(a.is_premium || 0) === 1 ? "💎" : "⚡";
      const linkUrl = isFin ? buildFinanceVipDeepLink(env, a.id) : buildVipArticleDeepLink(env, a.id);
      lines.push(
        formatEditorialListItem({
          index: offsetBase + i + 1,
          sourceName: `${icon} ${localizeSource(a.source, lang)}${qTag}${dayTag}`,
          title: titleOf(a),
          url: linkUrl,
          lang,
          track: isFin ? "finance" : "ai",
        }),
        ""
      );
    }
  }

  const hasVipAccess = isFin ? isUserFinVip(user) : isUserAiVip(user);
  if (!hasVipAccess) {
    lines.push(
      divider,
      isZh
        ? `💡 <i>以上展示全库真实标题与评分；点击任意篇目即可消耗签到积分解锁详情（💎/🏦 2 分/篇 · ⚡ 1 分/篇），开通对应 VIP 免积分无限畅读。</i>`
        : `💡 <i>Full archive headlines &amp; scores shown above; tap any report to unlock via check-in credits (💎/🏦 2 pts · ⚡ 1 pt) or VIP.</i>`
    );
  }

  // Clean 3-row functional controls (in-place pagination, sort+search, separated library switch)
  const navRows = [];
  if (lib.totalPages > 1) {
    const pageRow = [];
    if (lib.page > 1) {
      pageRow.push({
        text: isZh ? "⬅️ 上一页" : "⬅️ Prev",
        callback_data: `lib:${trackCode}:${lib.page - 1}:${safeSort}`,
      });
    }
    pageRow.push({ text: `📄 ${lib.page} / ${lib.totalPages}`, callback_data: "noop" });
    if (lib.page < lib.totalPages) {
      pageRow.push({
        text: isZh ? "下一页 ➡️" : "Next ➡️",
        callback_data: `lib:${trackCode}:${lib.page + 1}:${safeSort}`,
      });
    }
    navRows.push(pageRow);
  }

  const nextSort = safeSort === "latest" ? "score" : "latest";
  const sortToggleLabel =
    safeSort === "latest"
      ? isZh ? "⭐ 切为按评分排序" : "⭐ Sort by Score"
      : isZh ? "🕒 切为按最新排序" : "🕒 Sort by Latest";
  const searchBtnLabel = isFin
    ? isZh ? "🔍 搜财经库" : "🔍 Search Finance"
    : isZh ? "🔍 搜 AI 库" : "🔍 Search AI";
  navRows.push([
    { text: sortToggleLabel, callback_data: `lib:${trackCode}:1:${nextSort}` },
    { text: searchBtnLabel, callback_data: `libsearch:${trackCode}` },
  ]);

  navRows.push(
    isFin
      ? [
          { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
          { text: isZh ? "💹 今日财经精选" : "💹 Finance Desk", callback_data: "today:finance" },
        ]
      : [
          { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
          { text: isZh ? "🤖 今日 AI 精选" : "🤖 AI Briefing", callback_data: "today:ai" },
        ]
  );

  if (!hasVipAccess) {
    navRows.push([
      {
        text: isFin ? t(lang, "btnFinanceVipDetail") : t(lang, "btnVip"),
        callback_data: isFin ? "vip:track:finance" : "menu:vip",
      },
      { text: t(lang, "btnBundleSave"), callback_data: "vip:track:bundle" },
    ]);
  }

  const text = lines.join("\n").slice(0, 3950);
  if (editMsg) {
    await editMessageText(env, editMsg.chat.id, editMsg.message_id, text, {
      reply_markup: { inline_keyboard: navRows },
    });
  } else {
    await sendMessage(env, user.user_id, text, {
      reply_markup: { inline_keyboard: navRows },
    });
  }
}

async function promptLibrarySearchDm(env, user, track = "ai") {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const isFin = track === "finance" || track === "fin";
  const trackCode = isFin ? "fin" : "ai";
  await setPendingArticle(env, user.user_id, isFin ? "__search_fin__" : "__search_ai__");

  const promptText = isFin
    ? isZh
      ? `🔍 <b>经济财经资讯库 · 一键检索</b>\n\n请直接发送任意关键词（如：<code>美联储</code>、<code>黄金</code>、<code>关税</code>、<code>WSJ</code>），系统将<b>仅在财经资讯库</b>内检索全部已入库报道（含未推送的同题低分稿）：`
      : `🔍 <b>Finance Library Search</b>\n\nReply with any keyword (e.g. <code>Fed</code>, <code>Gold</code>, <code>Tariff</code>, <code>WSJ</code>) to search <b>ONLY the Finance Library</b> (including unpushed same-topic reports):`
    : isZh
      ? `🔍 <b>AI 资讯库 · 一键检索</b>\n\n请直接发送任意关键词（如：<code>OpenAI</code>、<code>DeepSeek</code>、<code>英伟达</code>、<code>Claude</code>），系统将<b>仅在 AI 资讯库</b>内检索全部已入库报道（含未推送的同题低分稿）：`
      : `🔍 <b>AI News Library Search</b>\n\nReply with any keyword (e.g. <code>OpenAI</code>, <code>DeepSeek</code>, <code>Nvidia</code>) to search <b>ONLY the AI Library</b> (including unpushed same-topic reports):`;

  await sendMessage(env, user.user_id, promptText, {
    reply_markup: {
      inline_keyboard: [
        [
          {
            text: isFin
              ? isZh ? "🏛️ 返回财经资讯库" : "🏛️ Back to Finance Library"
              : isZh ? "📚 返回 AI 资讯库" : "📚 Back to AI Library",
            callback_data: `lib:${trackCode}:1:latest`,
          },
          { text: isZh ? "❌ 取消" : "❌ Cancel", callback_data: "libsearch:cancel" },
        ],
      ],
    },
  });
}

async function handleSearchCommand(env, user, query, { track = "" } = {}) {
  const lang = user.lang || "en";
  const isZh = lang === "zh-hans" || lang === "zh-hant";
  const aiVip = isUserAiVip(user);
  const finVip = isUserFinVip(user);

  const explicitTrack = track === "finance" || track === "fin" ? "finance" : track === "ai" ? "ai" : "";
  const q = String(query || "").trim();

  // If no explicit track and no query -> show clean separated library picker!
  if (!q) {
    if (explicitTrack) {
      return promptLibrarySearchDm(env, user, explicitTrack);
    }
    await sendMessage(
      env,
      user.user_id,
      isZh
        ? `🔍 <b>请选择要检索的独立资讯库</b>\n\nAI 资讯库与经济财经资讯库完全独立存储，点击下方按钮即可直接输入关键词检索：`
        : `🔍 <b>Choose Which Library to Search</b>\n\nAI and Finance libraries are strictly separated — pick a library below:`,
      {
        reply_markup: {
          inline_keyboard: [
            [
              { text: t(lang, "btnSearchAiLib"), callback_data: "libsearch:ai" },
              { text: t(lang, "btnSearchFinLib"), callback_data: "libsearch:fin" },
            ],
            [
              { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
              { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
            ],
          ],
        },
      }
    );
    return;
  }

  // Strictly scope search per track (AI vs Finance never mixed!)
  const trackFilter = explicitTrack || (finVip && !aiVip ? "finance" : "ai");
  const isFin = trackFilter === "finance";
  const results = await searchArticles(env, q, 12, { trackFilter });
  const trackTitle = isFin
    ? isZh ? "🏛️ 财经资讯库" : "🏛️ Finance Library"
    : isZh ? "📚 AI 资讯库" : "📚 AI Library";

  if (!results.length) {
    await sendMessage(
      env,
      user.user_id,
      `${trackTitle} · ${t(lang, "searchNoResults", { query: escapeHtml(q) })}`,
      {
        reply_markup: {
          inline_keyboard: [
            [
              { text: isZh ? "🔍 换词再搜" : "🔍 Try Another Keyword", callback_data: isFin ? "libsearch:fin" : "libsearch:ai" },
              {
                text: isFin ? t(lang, "btnAiLibrary") : t(lang, "btnFinLibrary"),
                callback_data: isFin ? "lib:ai:1:latest" : "lib:fin:1:latest",
              },
            ],
          ],
        },
      }
    );
    return;
  }

  const headerLine = isZh
    ? `${trackTitle} · 搜索「<b>${escapeHtml(q)}</b>」（共 ${results.length} 篇，按质量分排序）`
    : `${trackTitle} · Results for "<b>${escapeHtml(q)}</b>" (${results.length} items, ranked by score)`;
  const lines = [headerLine, isFin ? TRACK_DIVIDER_FINANCE : TRACK_DIVIDER_AI, ""];
  for (let i = 0; i < results.length; i += 1) {
    const a = results[i];
    const loc = await getLocalizedArticle(env, a, lang, { titleOnly: true });
    const icon = isFin ? "🏦" : Number(a.is_premium || 0) === 1 ? "💎" : "⚡";
    const qScore = Number(a.quality_score || 0);
    const qTag = qScore > 0 ? ` · ⭐${Math.round(qScore)}` : "";
    const linkUrl = isFin ? buildFinanceVipDeepLink(env, a.id) : buildVipArticleDeepLink(env, a.id);
    lines.push(
      formatEditorialListItem({
        index: i + 1,
        sourceName: `${icon} ${localizeSource(a.source, lang)}${qTag}`,
        title: loc.title,
        url: linkUrl,
        lang,
        track: isFin ? "finance" : "ai",
      }),
      ""
    );
  }

  await sendMessage(env, user.user_id, lines.join("\n"), {
    reply_markup: {
      inline_keyboard: [
        [
          { text: isZh ? "🔍 继续搜本库" : "🔍 Search Again", callback_data: isFin ? "libsearch:fin" : "libsearch:ai" },
          {
            text: isFin ? t(lang, "btnFinLibrary") : t(lang, "btnAiLibrary"),
            callback_data: isFin ? "lib:fin:1:latest" : "lib:ai:1:latest",
          },
        ],
        [
          {
            text: isFin ? t(lang, "btnSearchAiLib") : t(lang, "btnSearchFinLib"),
            callback_data: isFin ? "libsearch:ai" : "libsearch:fin",
          },
        ],
      ],
    },
  });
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
  const aiVip = isUserAiVip(user);
  const finVip = isUserFinVip(user);
  const today = new Date().toISOString().slice(0, 10);
  const nowIso = new Date().toISOString();
  const adminIds = getAdminIds(env);
  const exclSql = adminIds.length ? `user_id NOT IN (${adminIds.map(() => "?").join(", ")})` : "1=1";
  const exclJoinSql = adminIds.length ? `u.user_id NOT IN (${adminIds.map(() => "?").join(", ")})` : "1=1";

  const totalUsers =
    (
      await env.DB.prepare(`SELECT COUNT(*) as c FROM users WHERE ${exclSql}`)
        .bind(...adminIds)
        .first()
    )?.c || 0;
  const activeVips =
    (
      await env.DB.prepare(`SELECT COUNT(*) as c FROM users WHERE ${exclSql} AND vip_until IS NOT NULL AND vip_until > ?`)
        .bind(...adminIds, nowIso)
        .first()
    )?.c || 0;
  const activeFinVips =
    (
      await env.DB.prepare(
        `SELECT COUNT(*) as c FROM users WHERE ${exclSql} AND fin_vip_until IS NOT NULL AND fin_vip_until > ?`
      )
        .bind(...adminIds, nowIso)
        .first()
    )?.c || 0;
  const todayCheckins =
    (
      await env.DB.prepare(`SELECT COUNT(*) as c FROM daily_checkins WHERE ${exclSql} AND checkin_date = ?`)
        .bind(...adminIds, today)
        .first()
    )?.c || 0;
  const paidOrders = await env.DB.prepare(
    `SELECT COUNT(*) as c, COALESCE(SUM(base_amount), 0) as rev FROM orders WHERE ${exclSql} AND status = 'paid'`
  )
    .bind(...adminIds)
    .first();
  const pendingOrders =
    (
      await env.DB.prepare(
        `SELECT COUNT(*) as c FROM orders WHERE ${exclSql} AND status = 'pending' AND expires_at > ?`
      )
        .bind(...adminIds, nowIso)
        .first()
    )?.c || 0;
  const langRows =
    (
      await env.DB.prepare(
        `SELECT u.lang, COUNT(*) as users, COALESCE(SUM(CASE WHEN dc.checkin_date IS NOT NULL THEN 1 ELSE 0 END), 0) as today_ck
         FROM users u
         LEFT JOIN daily_checkins dc ON u.user_id = dc.user_id AND dc.checkin_date = ?
         WHERE ${exclJoinSql}
         GROUP BY u.lang ORDER BY users DESC LIMIT 6`
      )
        .bind(today, ...adminIds)
        .all()
    )?.results || [];
  const totalArticles = (await env.DB.prepare("SELECT COUNT(*) as c FROM articles").first())?.c || 0;
  const totalFinance =
    (await env.DB.prepare("SELECT COUNT(*) as c FROM articles WHERE category = 'finance'").first())?.c || 0;

  const langBreakdown = langRows.length
    ? langRows.map((r) => `${escapeHtml(r.lang || "en")} <code>${Number(r.users || 0)}</code>(签${Number(r.today_ck || 0)})`).join(" · ")
    : "暂无真实外部用户";

  const viewLabel =
    aiVip && finVip
      ? "🔥 双料 VIP 全解锁视角"
      : aiVip
        ? "🤖 AI VIP 视角"
        : finVip
          ? "💹 财经 VIP 视角"
          : "🆓 免费用户视角（可见遮蔽与限额）";

  const text =
    `🛠️ <b>管理员控制台 &amp; 运营看板</b>\n` +
    `<code>────────────────────────</code>\n\n` +
    `👤 当前测试视角：<b>${viewLabel}</b>\n\n` +
    `📊 <b>真实外部用户运营数据</b><i>（已自动排除 ${adminIds.length} 个测试/管理号）</i>\n` +
    `• 真实用户数：<code>${totalUsers}</code>  |  今日真实签到：<code>${todayCheckins}</code>\n` +
    `• AI VIP：<code>${activeVips}</code>  |  财经 VIP：<code>${activeFinVips}</code>\n` +
    `• 语种分布：${langBreakdown}\n` +
    `• 总资讯：<code>${totalArticles}</code>  |  财经专库：<code>${totalFinance}</code>\n` +
    `• 成交订单：<code>${paidOrders?.c || 0}</code>  |  累计收入：<code>$${Number(paidOrders?.rev || 0).toFixed(2)} USDT</code>\n` +
    `• 待支付订单：<code>${pendingOrders}</code>\n\n` +
    `💡 <i>手动赠权：</i><code>/grantvip 用户ID 天数 [ai|finance|bundle]</code>`;

  await sendMessage(env, user.user_id, text, {
    reply_markup: {
      inline_keyboard: [
        [
          { text: "🔥 切到双料 VIP 视角", callback_data: "admin:bundle:on" },
          { text: "🆓 切回免费视角", callback_data: "admin:vip:off" },
        ],
        [
          { text: "🤖 仅 AI VIP 视角", callback_data: "admin:vip:on" },
          { text: "💹 仅财经 VIP 视角", callback_data: "admin:fin:on" },
        ],
        [
          { text: "💎 预览付费墙深度", callback_data: "admin:preview:premium" },
          { text: "💹 预览财经 5 篇", callback_data: "admin:preview:finance" },
        ],
        [
          { text: "🗣️ 预览大V与工具", callback_data: "admin:preview:extras" },
          { text: "⚡ 预览 VIP 焦点", callback_data: "admin:preview:vipbrief" },
        ],
        [
          { text: "📡 手动推财经到频道", callback_data: "admin:pushfinance" },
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
      reply_markup: buildLanguageInlineKeyboard(false),
    });
    return;
  }

  // 2. Deep-link `/start <payload>` handling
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
          await setPendingArticle(env, user.user_id, null);
          const meta = getLangMeta(lang);
          return dispatchTranslatedBriefingDm(env, user, trParsed.track, {
            introText: t(lang, "channelTranslateReady", { langName: meta.nativeName }),
            allowPreview: true,
            waveId: trParsed.waveId,
          });
        }
        const pendingVal = trParsed.waveId
          ? `__tr_${trParsed.rawTrack}_${trParsed.waveId}__`
          : trParsed.track === "fin"
            ? "__tr_fin__"
            : "__tr_ai__";
        await setPendingArticle(env, user.user_id, pendingVal);
        await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
          reply_markup: buildLanguageInlineKeyboard(false),
        });
        return;
      }
    }
    if (payload === "lang") {
      await sendMessage(env, user.user_id, t(lang, "chooseLangTitle"), {
        reply_markup: buildLanguageInlineKeyboard(false),
      });
      return;
    }
    if (payload === "help") {
      await sendMessage(env, user.user_id, t(lang, "guideText"), {
        reply_markup: buildPersistentKeyboard(lang, getWorkerTrackMode(env)),
      });
      return;
    }

    // Standard /start: welcome + track-matched briefing/gate; NEVER auto-dump 7 AI articles before check-in!
    const botTrackMode = getWorkerTrackMode(env);
    const isFinBot = botTrackMode === "finance";
    await sendMessage(env, user.user_id, t(lang, isFinBot ? "welcomeFinDm" : "welcomeDm"), {
      reply_markup: buildPersistentKeyboard(lang, botTrackMode),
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

  // 3. Slash commands fallback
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

  // 3.5 Admin-only preview toggle & live business dashboard
  if (isAdmin(env, user.user_id)) {
    if (text.startsWith("/adminstats") || text === "/admin") {
      return sendAdminPanelDm(env, user);
    }
    if (text.startsWith("/adminvip")) {
      const arg = (text.split(/\s+/)[1] || "").toLowerCase();
      const nowIso = new Date().toISOString();
      const until = new Date(Date.now() + 365 * 86400 * 1000).toISOString();
      if (arg === "on" || arg === "ai") {
        await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?")
          .bind(until, nowIso, user.user_id)
          .run();
        user.vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "fin" || arg === "finance") {
        await env.DB.prepare("UPDATE users SET fin_vip_until = ?, updated_at = ? WHERE user_id = ?")
          .bind(until, nowIso, user.user_id)
          .run();
        user.fin_vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "bundle") {
        await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = ?, updated_at = ? WHERE user_id = ?")
          .bind(until, until, nowIso, user.user_id)
          .run();
        user.vip_until = until;
        user.fin_vip_until = until;
        return sendAdminPanelDm(env, user);
      }
      if (arg === "off") {
        await env.DB.prepare("UPDATE users SET vip_until = NULL, fin_vip_until = NULL, updated_at = ? WHERE user_id = ?")
          .bind(nowIso, user.user_id)
          .run();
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
        const until = new Date(Date.now() + days * 86400 * 1000).toISOString();
        const nowIso = new Date().toISOString();
        if (track === "bundle") {
          await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = ?, updated_at = ? WHERE user_id = ?")
            .bind(until, until, nowIso, targetId)
            .run();
        } else if (track === "finance") {
          await env.DB.prepare("UPDATE users SET fin_vip_until = ?, updated_at = ? WHERE user_id = ?")
            .bind(until, nowIso, targetId)
            .run();
        } else {
          await env.DB.prepare("UPDATE users SET vip_until = ?, updated_at = ? WHERE user_id = ?")
            .bind(until, nowIso, targetId)
            .run();
        }
        await sendMessage(
          env,
          user.user_id,
          `✅ 已为用户 <code>${targetId}</code> 开通 <b>${days} 天</b>【${track.toUpperCase()}】VIP（至 ${until.slice(0, 16).replace("T", " ")} UTC）`
        );
      } else {
        await sendMessage(env, user.user_id, "用法：<code>/grantvip 用户ID 天数 [ai|finance|bundle]</code>");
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

  // 4.5 1-step pending library search (user tapped "🔍 搜 AI 库" or "🔍 搜财经库" and typed keyword directly!)
  if (
    text &&
    !text.startsWith("/") &&
    (user.pending_article_id === "__search_ai__" || user.pending_article_id === "__search_fin__")
  ) {
    const targetTrack = user.pending_article_id === "__search_fin__" ? "finance" : "ai";
    await setPendingArticle(env, user.user_id, null);
    return handleSearchCommand(env, user, text, { track: targetTrack });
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
    const until = new Date(Date.now() + 365 * 86400 * 1000).toISOString();
    if (data === "admin:bundle:on") {
      await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = ?, updated_at = ? WHERE user_id = ?")
        .bind(until, until, nowIso, user.user_id)
        .run();
      user.vip_until = until;
      user.fin_vip_until = until;
      await answerCallbackQuery(env, cb.id, "✅ 已切换至双料 VIP 视角", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:vip:on") {
      await env.DB.prepare("UPDATE users SET vip_until = ?, fin_vip_until = NULL, updated_at = ? WHERE user_id = ?")
        .bind(until, nowIso, user.user_id)
        .run();
      user.vip_until = until;
      user.fin_vip_until = null;
      await answerCallbackQuery(env, cb.id, "✅ 已切换至 AI VIP 视角", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:fin:on") {
      await env.DB.prepare("UPDATE users SET vip_until = NULL, fin_vip_until = ?, updated_at = ? WHERE user_id = ?")
        .bind(until, nowIso, user.user_id)
        .run();
      user.vip_until = null;
      user.fin_vip_until = until;
      await answerCallbackQuery(env, cb.id, "✅ 已切换至财经 VIP 视角", false);
      return sendAdminPanelDm(env, user);
    }
    if (data === "admin:vip:off") {
      await env.DB.prepare("UPDATE users SET vip_until = NULL, fin_vip_until = NULL, updated_at = ? WHERE user_id = ?")
        .bind(nowIso, user.user_id)
        .run();
      user.vip_until = null;
      user.fin_vip_until = null;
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
    if (data === "admin:preview:finance") {
      await answerCallbackQuery(env, cb.id);
      return sendFinanceBriefingDm(env, user);
    }
    if (data === "admin:pushfinance") {
      await answerCallbackQuery(env, cb.id, "📡 推送中...");
      const pRes = await pushFinanceScheduledDigest(env, "Global Market Briefing (Manual)");
      await sendMessage(env, user.user_id, `📡 财经定时推送结果：<code>${escapeHtml(JSON.stringify(pRes))}</code>`);
      return;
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
      await answerCallbackQuery(env, cb.id, "👑 VIP Free");
      return deliverArticleContent(env, user, article);
    }
    const qState = await getUserDailyQuotaState(env, user.user_id);
    if (!qState.checkedIn) {
      await answerCallbackQuery(env, cb.id, "📅 Check-in first");
      return openArticleForUser(env, user, artId);
    }
    const cost = getArticlePointCost(article, getQuotas(env));
    if (qState.readIds.has(article.id)) {
      const isZh = lang === "zh-hans" || lang === "zh-hant";
      await answerCallbackQuery(env, cb.id, isZh ? "✅ 今日已解锁（0 扣分）" : "✅ Unlocked today (0 pts)", false);
      const rereadFooter = t(lang, "creditRereadFooter", {
        pointsLeft: qState.pointsLeft,
        dailyPoints: qState.dailyPoints,
      });
      return deliverArticleContent(env, user, article, { creditFooterLine: rereadFooter });
    }
    if (qState.pointsLeft < cost) {
      const isZh = lang === "zh-hans" || lang === "zh-hant";
      await answerCallbackQuery(env, cb.id, isZh ? "⚠️ 积分不足" : "⚠️ Insufficient credits", true);
      return sendInsufficientCreditsNotice(env, user, article, cost, qState);
    }
    await recordArticleRead(env, user.user_id, article.id, Boolean(article.is_premium), article.category);
    const newPointsLeft = Math.max(0, qState.pointsLeft - cost);
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    await answerCallbackQuery(
      env,
      cb.id,
      isZh
        ? `✅ 已扣除 -${cost} 积分 · 剩余 ${newPointsLeft}/${qState.dailyPoints}`
        : `✅ Spent -${cost} pt(s) · ${newPointsLeft}/${qState.dailyPoints} left`,
      false
    );
    const locTitle = await getLocalizedArticle(env, article, lang, { titleOnly: true });
    if (cb.message?.chat?.id && cb.message?.message_id) {
      const receiptHtml = t(lang, "creditUnlockReceipt", {
        cost,
        pointsLeft: newPointsLeft,
        dailyPoints: qState.dailyPoints,
        title: escapeHtml(locTitle.title || article.title_en || article.title_zh || ""),
      });
      await editMessageText(env, cb.message.chat.id, cb.message.message_id, receiptHtml);
    }
    const footerLine = t(lang, "creditArticleFooter", {
      cost,
      pointsLeft: newPointsLeft,
      dailyPoints: qState.dailyPoints,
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
        await answerCallbackQuery(env, cb.id, isZh ? "请先消费积分解锁正文" : "Unlock with credits first", true);
        return openArticleForUser(env, user, article.id);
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
    const playableVideos = extractArticlePlayableVideos(article);
    const firstMp4 = playableVideos.find((v) => v.type === "mp4");
    await answerCallbackQuery(env, cb.id, `📄 ${paginated.page} / ${paginated.totalPages}`);
    await editMessageText(env, cb.message.chat.id, cb.message.message_id, paginated.html, {
      reply_markup: buildArticleActionKeyboard(article, lang, paginated.page, paginated.totalPages, {
        extraVideoLinks: playableVideos.filter((v) => !firstMp4 || v.url !== firstMp4.url),
      }),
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
    await answerCallbackQuery(env, cb.id, "✅ +10");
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
      readCount: q.readIds.size,
    });
    return sendChannelWaveTranslatedDm(env, user, waveId, {
      fallbackTrack: getWorkerTrackMode(env) === "finance" ? "fin" : "ai",
      introText: summaryMsg,
      allowPreview: true,
    });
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
      reply_markup: buildLanguageInlineKeyboard(false),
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
      reply_markup: buildLanguageInlineKeyboard(false),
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
      editMsg: cb.message && !cb.message.photo ? cb.message : null,
    });
  }

  if (data === "libsearch:ai" || data === "libsearch:fin") {
    await answerCallbackQuery(env, cb.id);
    return promptLibrarySearchDm(env, user, data === "libsearch:fin" ? "finance" : "ai");
  }

  if (data === "libsearch:cancel") {
    await setPendingArticle(env, user.user_id, null);
    await answerCallbackQuery(env, cb.id, "✅");
    if (cb.message) {
      await editMessageText(env, cb.message.chat.id, cb.message.message_id, "👌 已取消检索。", {
        reply_markup: {
          inline_keyboard: [
            [
              { text: t(lang, "btnAiLibrary"), callback_data: "lib:ai:1:latest" },
              { text: t(lang, "btnFinLibrary"), callback_data: "lib:fin:1:latest" },
            ],
          ],
        },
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
          return dispatchTranslatedBriefingDm(env, user, trMeta.track, {
            allowPreview: true,
            waveId: trMeta.waveId,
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
    // Supports `plan:<track>:<planCode>` and legacy `plan:<planCode>`
    const track = parts.length >= 3 ? normalizeProductLine(parts[1]) : "ai";
    const planCode = parts.length >= 3 ? parts[2] : parts[1];
    const foundingSold = await getFoundingSoldCount(env);
    const { plans } = getPricingPlans(env, foundingSold, track);
    const plan = plans[planCode];
    if (!plan) return answerCallbackQuery(env, cb.id, "Invalid plan");

    await answerCallbackQuery(env, cb.id);
    const trackTitle = t(lang, track === "bundle" ? "trackBundleName" : track === "finance" ? "trackFinName" : "trackAiName");
    const planLabel = `${trackTitle} · ${plan.days} Days`;
    await sendMessage(
      env,
      user.user_id,
      t(lang, "chooseNetworkTitle", { planLabel, price: plan.price }),
      {
        reply_markup: {
          inline_keyboard: [
            [{ text: "⚡ Base — USDC (<$0.01 fee · Recommended)", callback_data: `pay:${track}:${planCode}:base_usdc` }],
            [{ text: "⚡ Base — USDT (<$0.01 fee)", callback_data: `pay:${track}:${planCode}:base_usdt` }],
            [{ text: "💎 TRON — USDT (TRC20)", callback_data: `pay:${track}:${planCode}:trc20` }],
            [{ text: t(lang, "btnBackToday"), callback_data: `vip:track:${track}` }],
          ],
        },
      }
    );
    return;
  }

  if (data.startsWith("pay:")) {
    const parts = data.split(":");
    // Supports `pay:<track>:<planCode>:<network>` and legacy `pay:<planCode>:<network>`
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
    const planLabel = `${trackTitle} · ${created.plan.days} Days`;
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
