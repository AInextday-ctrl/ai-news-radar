/**
 * Cloudflare D1 persistence helpers for users, quotas, articles, and dynamic VIP lock stats.
 */

import { getQualityConfig, getQuotas, getUtcDateStr, normalizeProductLine } from "./config.js";
import { detectLanguage, localizeSource } from "./i18n.js";
import { areSameStory, interleaveBySource, rankAndDisperseNews } from "./ranker.js";

const _migratedDbs = new WeakSet();

/**
 * Idempotently ensures existing production D1 databases receive new columns
 * (`users.fin_vip_until`, `orders.product_line`) without failing cold boots.
 */
export async function ensureDualTrackSchema(env) {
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
    // non-fatal on mock/restricted DB handles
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
    // non-fatal on mock/restricted DB handles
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
      if (!artCols.includes("event_cluster_id")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN event_cluster_id TEXT NOT NULL DEFAULT ''").run();
      }
      if (!artCols.includes("evidence_tier")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN evidence_tier TEXT NOT NULL DEFAULT ''").run();
      }
      if (!artCols.includes("issuer_entity")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN issuer_entity TEXT NOT NULL DEFAULT ''").run();
      }
      if (!artCols.includes("event_time_utc")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN event_time_utc TEXT NOT NULL DEFAULT ''").run();
      }
      if (!artCols.includes("asset_sentiment")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN asset_sentiment TEXT NOT NULL DEFAULT '{}'").run();
      }
      if (!artCols.includes("is_price_stub")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN is_price_stub INTEGER NOT NULL DEFAULT 0").run();
      }
      if (!artCols.includes("is_opinion_or_video")) {
        await env.DB.prepare("ALTER TABLE articles ADD COLUMN is_opinion_or_video INTEGER NOT NULL DEFAULT 0").run();
      }
    }
  } catch {
    // non-fatal on mock/restricted DB handles
  }
}

export function inferDefaultTzOffset(lang) {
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
    en: 0,
  };
  return map[String(lang || "en").toLowerCase()] ?? 0;
}

export function getUserDndConfig(user) {
  const enabled = user?.dnd_enabled === undefined || user?.dnd_enabled === null ? true : Boolean(Number(user.dnd_enabled));
  const startHour = Number.isInteger(Number(user?.dnd_start_hour)) && user?.dnd_start_hour !== null && user?.dnd_start_hour !== undefined
    ? ((Number(user.dnd_start_hour) % 24) + 24) % 24
    : 23;
  const endHour = Number.isInteger(Number(user?.dnd_end_hour)) && user?.dnd_end_hour !== null && user?.dnd_end_hour !== undefined
    ? ((Number(user.dnd_end_hour) % 24) + 24) % 24
    : 7;
  const tzOffset = user?.tz_offset !== null && user?.tz_offset !== undefined
    ? Number(user.tz_offset)
    : inferDefaultTzOffset(user?.lang);
  return { enabled, startHour, endHour, tzOffset };
}

export function getUserLocalClock(user, now = new Date()) {
  const { tzOffset } = getUserDndConfig(user);
  const localMs = now.getTime() + tzOffset * 3600 * 1000;
  const d = new Date(localMs);
  return {
    hour: d.getUTCHours(),
    minute: d.getUTCMinutes(),
    dateStr: d.toISOString().slice(0, 10),
    tzOffset,
  };
}

export function isUserInDndWindow(user, now = new Date()) {
  const { enabled, startHour, endHour } = getUserDndConfig(user);
  if (!enabled || startHour === endHour) return false;
  const { hour } = getUserLocalClock(user, now);
  if (startHour > endHour) {
    // Overnight window e.g. 23:00 -> 07:00
    return hour >= startHour || hour < endHour;
  }
  // Same-day window e.g. 13:00 -> 15:00
  return hour >= startHour && hour < endHour;
}

export function formatDndWindowLabel(user) {
  const { enabled, startHour, endHour, tzOffset } = getUserDndConfig(user);
  const pad = (h) => `${String(h).padStart(2, "0")}:00`;
  const tz = tzOffset >= 0 ? `UTC+${tzOffset}` : `UTC${tzOffset}`;
  return {
    enabled,
    range: `${pad(startHour)}–${pad(endHour)}`,
    tz,
    startHour,
    endHour,
    tzOffset,
  };
}

export async function setUserDndSettings(env, userId, { enabled, startHour, endHour, tzOffset } = {}) {
  const now = new Date().toISOString();
  const sets = ["updated_at = ?"];
  const vals = [now];
  if (enabled !== undefined) {
    sets.push("dnd_enabled = ?");
    vals.push(enabled ? 1 : 0);
  }
  if (startHour !== undefined) {
    sets.push("dnd_start_hour = ?");
    vals.push(((Number(startHour) % 24) + 24) % 24);
  }
  if (endHour !== undefined) {
    sets.push("dnd_end_hour = ?");
    vals.push(((Number(endHour) % 24) + 24) % 24);
  }
  if (tzOffset !== undefined) {
    sets.push("tz_offset = ?");
    vals.push(Number(tzOffset));
  }
  vals.push(userId);
  await env.DB.prepare(`UPDATE users SET ${sets.join(", ")} WHERE user_id = ?`).bind(...vals).run();
}

export async function upsertUser(env, tgUser) {
  if (!tgUser || !tgUser.id) return null;
  await ensureDualTrackSchema(env);
  const now = new Date().toISOString();
  const detectedLang = detectLanguage(tgUser.language_code || "");
  const existing = await env.DB.prepare("SELECT * FROM users WHERE user_id = ?")
    .bind(tgUser.id)
    .first();

  if (!existing) {
    const defaultTz = inferDefaultTzOffset(detectedLang);
    await env.DB.prepare(
      `INSERT INTO users (user_id, username, first_name, lang, lang_manual, realtime_enabled, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset, created_at, updated_at)
       VALUES (?, ?, ?, ?, 0, 1, 1, 23, 7, ?, ?, ?)`
    )
      .bind(
        tgUser.id,
        tgUser.username || "",
        tgUser.first_name || "",
        detectedLang,
        defaultTz,
        now,
        now
      )
      .run();
    return env.DB.prepare("SELECT * FROM users WHERE user_id = ?").bind(tgUser.id).first();
  }

  // If user has NOT manually chosen a language, keep auto-syncing with their Telegram client language
  const nextLang = existing.lang_manual ? existing.lang : detectedLang;
  if (
    existing.username !== (tgUser.username || "") ||
    existing.first_name !== (tgUser.first_name || "") ||
    existing.lang !== nextLang
  ) {
    await env.DB.prepare(
      "UPDATE users SET username = ?, first_name = ?, lang = ?, updated_at = ? WHERE user_id = ?"
    )
      .bind(tgUser.username || "", tgUser.first_name || "", nextLang, now, tgUser.id)
      .run();
    existing.username = tgUser.username || "";
    existing.first_name = tgUser.first_name || "";
    existing.lang = nextLang;
  }
  return existing;
}

export async function setUserLanguage(env, userId, langCode) {
  const now = new Date().toISOString();
  await env.DB.prepare(
    "UPDATE users SET lang = ?, lang_manual = 1, updated_at = ? WHERE user_id = ?"
  )
    .bind(langCode, now, userId)
    .run();
}

export function isUserChannelMirrorEnabled(user, track = "ai") {
  const col = String(track || "").toLowerCase() === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
  return Boolean(user && Number(user[col] || 0) === 1);
}

export async function setUserChannelMirror(env, userId, track = "ai", enabled = true) {
  await ensureDualTrackSchema(env);
  const col = String(track || "").toLowerCase() === "finance" ? "fin_mirror_enabled" : "ai_mirror_enabled";
  const flag = enabled ? 1 : 0;
  const now = new Date().toISOString();
  try {
    await env.DB.prepare(`UPDATE users SET ${col} = ?, updated_at = ? WHERE user_id = ?`)
      .bind(flag, now, userId)
      .run();
  } catch (e) {
    console.error("[DB] setUserChannelMirror failed:", e?.message || e);
  }
}

export async function getChannelMirrorSubscribers(env, track = "ai", limit = 28) {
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
    )
      .bind(cap)
      .all();
    return (results || []).filter(
      (u) => u && Number(u[col] || 0) === 1 && String(u.lang || "en").toLowerCase() !== "en"
    );
  } catch (e) {
    console.error("[DB] getChannelMirrorSubscribers failed:", e?.message || e);
    return [];
  }
}

export async function setPendingArticle(env, userId, articleId) {
  const now = new Date().toISOString();
  await env.DB.prepare("UPDATE users SET pending_article_id = ?, updated_at = ? WHERE user_id = ?")
    .bind(articleId || null, now, userId)
    .run();
}

export function isUserAiVip(user) {
  if (!user || !user.vip_until) return false;
  return new Date(user.vip_until).getTime() > Date.now();
}

export function isUserFinVip(user) {
  if (!user || !user.fin_vip_until) return false;
  return new Date(user.fin_vip_until).getTime() > Date.now();
}

export function isUserAnyVip(user) {
  return isUserAiVip(user) || isUserFinVip(user);
}

export function isUserVip(user) {
  return isUserAiVip(user);
}

export function isUserVipForArticle(user, article) {
  if (normalizeProductLine(article?.category === "finance" ? "finance" : "ai") === "finance") {
    return isUserFinVip(user);
  }
  return isUserAiVip(user);
}

export async function performDailyCheckin(env, userId) {
  const today = getUtcDateStr();
  const existing = await env.DB.prepare(
    "SELECT streak_days FROM daily_checkins WHERE user_id = ? AND checkin_date = ?"
  )
    .bind(userId, today)
    .first();

  if (existing) {
    return { alreadyCheckedIn: true, streak: existing.streak_days || 1 };
  }

  const yesterday = getUtcDateStr(new Date(Date.now() - 86400 * 1000));
  const prev = await env.DB.prepare(
    "SELECT streak_days FROM daily_checkins WHERE user_id = ? AND checkin_date = ?"
  )
    .bind(userId, yesterday)
    .first();

  const streak = prev ? (prev.streak_days || 0) + 1 : 1;
  const now = new Date().toISOString();
  await env.DB.prepare(
    "INSERT OR IGNORE INTO daily_checkins (user_id, checkin_date, streak_days, created_at) VALUES (?, ?, ?, ?)"
  )
    .bind(userId, today, streak, now)
    .run();

  return { alreadyCheckedIn: false, streak };
}

export async function getUserDailyQuotaState(env, userId) {
  const today = getUtcDateStr();
  const quotas = getQuotas(env);
  const checkin = await env.DB.prepare(
    "SELECT streak_days FROM daily_checkins WHERE user_id = ? AND checkin_date = ?"
  )
    .bind(userId, today)
    .first();

  const readsRes = await env.DB.prepare(
    "SELECT article_id, tier FROM daily_reads WHERE user_id = ? AND read_date = ?"
  )
    .bind(userId, today)
    .all();

  const reads = readsRes.results || [];
  let premUsed = 0;
  let stdUsed = 0;
  let finUsed = 0;
  const readIds = new Set();
  for (const r of reads) {
    readIds.add(r.article_id);
    if (r.tier === "finance") finUsed += 1;
    else if (r.tier === "premium") premUsed += 1;
    else stdUsed += 1;
  }

  const dailyPoints = quotas.dailyPoints || 10;
  const pointsEarned = checkin ? dailyPoints : 0;
  const pointsUsed =
    premUsed * (quotas.costPremium || 2) +
    finUsed * (quotas.costFinance || 2) +
    stdUsed * (quotas.costStandard || 1);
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
    readIds,
  };
}

export async function recordArticleRead(env, userId, articleId, isPremium, category = "news") {
  const today = getUtcDateStr();
  const now = new Date().toISOString();
  const tier = category === "finance" ? "finance" : isPremium ? "premium" : "standard";
  await env.DB.prepare(
    "INSERT OR IGNORE INTO daily_reads (user_id, read_date, article_id, tier, created_at) VALUES (?, ?, ?, ?, ?)"
  )
    .bind(userId, today, articleId, tier, now)
    .run();
}

export async function getTodayOrderedBriefing(env, { premiumLimit = 2, standardLimit = 5, teaserLimit = 6 } = {}) {
  const sinceIso = new Date(Date.now() - 48 * 3600 * 1000).toISOString();

  const premRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE category = 'news' AND is_premium = 1 AND COALESCE(pushed_public, 0) = 0
     ORDER BY (CASE WHEN published_at >= ? THEN 1 ELSE 0 END) DESC, published_at DESC
     LIMIT 25`
  )
    .bind(sinceIso)
    .all();

  const stdRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE category = 'news' AND is_premium = 0 AND COALESCE(pushed_public, 0) = 0
     ORDER BY (CASE WHEN published_at >= ? THEN 1 ELSE 0 END) DESC, published_at DESC
     LIMIT 25`
  )
    .bind(sinceIso)
    .all();

  const allPrem = (premRes.results || []).filter((item) => Number(item?.pushed_public || 0) !== 1);
  const allStd = (stdRes.results || []).filter((item) => Number(item?.pushed_public || 0) !== 1);

  const { primaryLeads, followups } = rankAndDisperseNews([...allPrem, ...allStd]);
  const usedIds = new Set();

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

  // VIP headline list: prioritize remaining distinct leads with strict source interleaving (never clump same outlet!)
  const remainingPrimary = primaryLeads.filter((item) => !usedIds.has(item.id));
  const remainingFollowups = followups.filter((item) => !usedIds.has(item.id));
  const lastStdSrc = freeStandard.length ? freeStandard[freeStandard.length - 1]?.source || "" : lastPremSrc;
  const interleavedVip = [
    ...interleaveBySource(remainingPrimary, { avoidFirstSource: lastStdSrc }),
    ...interleaveBySource(remainingFollowups),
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

/**
 * Curates today's 5 free check-in Finance articles (all paid-source) + masked VIP queue.
 */
export async function getTodayOrderedFinanceBriefing(env, { freeLimit = 5, teaserLimit = 8 } = {}) {
  const sinceIso = new Date(Date.now() - 48 * 3600 * 1000).toISOString();
  const finRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0
     ORDER BY (CASE WHEN published_at >= ? THEN 1 ELSE 0 END) DESC, COALESCE(quality_score, 0) DESC, published_at DESC
     LIMIT 80`
  )
    .bind(sinceIso)
    .all();

  const allFin = (finRes.results || []).filter((item) => Number(item?.pushed_public || 0) !== 1);
  if (!allFin.length) {
    return { freeFinance: [], maskedFinance: [], totalAvailable: 0 };
  }

  const { financeMinPushScore } = getQualityConfig(env);
  // Push/feature ONLY #1 highest-scoring winner per topic (NEVER same-topic lower-scoring duplicates!).
  // Lower-scoring same-topic articles remain intact in D1 for library search (`/search`).
  const { primaryLeads, belowThresholdLeads } = rankAndDisperseNews(allFin, {
    minQualityScore: financeMinPushScore,
    excludeFollowups: true,
  });
  const usedIds = new Set();
  const freeFinance = [];

  for (const item of interleaveBySource(primaryLeads)) {
    if (freeFinance.length >= freeLimit) break;
    if (!usedIds.has(item.id)) {
      freeFinance.push(item);
      usedIds.add(item.id);
    }
  }
  // Quiet-day fallback ONLY from distinct topics (never same-topic duplicates)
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

export async function getTodayLockedFinanceStats(env, lang = "en") {
  const quotas = getQuotas(env);
  const since24h = new Date(Date.now() - 24 * 3600 * 1000).toISOString();
  let windowHours = 24;
  let rows =
    (
      await env.DB.prepare(
        `SELECT source, COUNT(*) as cnt FROM articles
         WHERE category = 'finance' AND published_at >= ?
         GROUP BY source ORDER BY cnt DESC`
      )
        .bind(since24h)
        .all()
    ).results || [];

  let totalFin = rows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  if (totalFin <= quotas.finance) {
    windowHours = 48;
    const since48h = new Date(Date.now() - 48 * 3600 * 1000).toISOString();
    rows =
      (
        await env.DB.prepare(
          `SELECT source, COUNT(*) as cnt FROM articles
           WHERE category = 'finance' AND published_at >= ?
           GROUP BY source ORDER BY cnt DESC`
        )
          .bind(since48h)
          .all()
      ).results || [];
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
    breakdownText: breakdownParts.join(" · "),
  };
}

/**
 * Computes HONEST, live publication-date counts of locked paywall media reports
 * strictly by `published_at` (never `synced_at`), with clean top-4 media pill badges.
 */
export async function getTodayLockedStats(env, lang = "en") {
  const quotas = getQuotas(env);
  const since24h = new Date(Date.now() - 24 * 3600 * 1000).toISOString();

  let windowHours = 24;
  let premRows = (
    await env.DB.prepare(
      `SELECT source, COUNT(*) as cnt FROM articles
       WHERE category = 'news' AND is_premium = 1 AND published_at >= ?
       GROUP BY source ORDER BY cnt DESC`
    )
      .bind(since24h)
      .all()
  ).results || [];

  let totalPrem = premRows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  if (totalPrem <= quotas.premium) {
    windowHours = 48;
    const since48h = new Date(Date.now() - 48 * 3600 * 1000).toISOString();
    premRows = (
      await env.DB.prepare(
        `SELECT source, COUNT(*) as cnt FROM articles
         WHERE category = 'news' AND is_premium = 1 AND published_at >= ?
         GROUP BY source ORDER BY cnt DESC`
      )
        .bind(since48h)
        .all()
    ).results || [];
    totalPrem = premRows.reduce((acc, r) => acc + Number(r.cnt || 0), 0);
  }

  const lockedPremiumCount = Math.max(0, totalPrem - quotas.premium);

  // Show top 4 outlets cleanly with monospace count pills so lines never wrap awkwardly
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
    breakdownText: breakdownParts.join(" · "),
  };
}

export async function getSystemState(env, key, defaultVal = "") {
  const row = await env.DB.prepare("SELECT value FROM system_state WHERE key = ?").bind(key).first();
  return row ? row.value : defaultVal;
}

export async function setSystemState(env, key, value) {
  const now = new Date().toISOString();
  await env.DB.prepare(
    `INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)
     ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at`
  )
    .bind(key, String(value), now)
    .run();
}

export async function saveChannelWaveSnapshot(env, snapshot) {
  const waveId = String(snapshot?.waveId || "").replace(/[^A-Za-z0-9]/g, "");
  if (!env?.DB || !waveId) return false;
  try {
    const payload = JSON.stringify({ ...snapshot, waveId });
    await setSystemState(env, `ch_wave_${waveId}`, payload);
    const cutoffIso = new Date(Date.now() - 14 * 24 * 3600 * 1000).toISOString();
    await env.DB.prepare("DELETE FROM system_state WHERE key LIKE 'ch_wave_%' AND updated_at < ?")
      .bind(cutoffIso)
      .run();
    return true;
  } catch {
    return false;
  }
}

export async function getChannelWaveSnapshot(env, waveId) {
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

export async function getArticlesByIds(env, ids = []) {
  if (!env?.DB || !Array.isArray(ids) || !ids.length) return [];
  const uniqueIds = [...new Set(ids.map((x) => String(x || "").trim()).filter(Boolean))].slice(0, 40);
  if (!uniqueIds.length) return [];
  const placeholders = uniqueIds.map(() => "?").join(", ");
  const res = await env.DB.prepare(`SELECT * FROM articles WHERE id IN (${placeholders})`)
    .bind(...uniqueIds)
    .all();
  const byId = new Map((res.results || []).map((row) => [String(row.id), row]));
  return uniqueIds.map((id) => byId.get(id)).filter(Boolean);
}

export async function getFoundingSoldCount(env) {
  const raw = await getSystemState(env, "founding_sold_count", "0");
  return parseInt(raw, 10) || 0;
}

export async function incrementFoundingSoldCount(env) {
  const current = await getFoundingSoldCount(env);
  await setSystemState(env, "founding_sold_count", String(current + 1));
  return current + 1;
}

export async function getArchiveLibraryPage(
  env,
  { track = "ai", page = 1, pageSize = 8, sort = "latest" } = {}
) {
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
  const orderSql =
    safeSort === "score"
      ? "COALESCE(quality_score, 0) DESC, published_at DESC"
      : "published_at DESC, COALESCE(quality_score, 0) DESC";

  const rowsRes = await env.DB.prepare(
    `SELECT * FROM articles
     WHERE ${whereSql}
     ORDER BY ${orderSql}
     LIMIT ? OFFSET ?`
  )
    .bind(safeSize, offset)
    .all();

  return {
    track: safeTrack,
    sort: safeSort,
    page: safePage,
    pageSize: safeSize,
    total,
    totalPages,
    items: rowsRes.results || [],
  };
}

export async function searchArticles(env, query, limit = 12, { trackFilter = "all" } = {}) {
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
  )
    .bind(q, q, q, q, q, limit)
    .all();
  return res.results || [];
}
