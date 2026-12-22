/**
 * Telegram Mini App (Scheme B Reader) authenticated HTTP API for AI & Finance Workers.
 * - Verifies `Telegram.WebApp.initData` using HMAC-SHA256 with `env.TG_BOT_TOKEN`.
 * - Enforces exact credit / check-in / VIP paywall parity with DM bot flows (no client bypass).
 */

import { getArticlePointCost, getMiniAppConfig, getQuotas, getWorkerTrackMode } from "./config.js";
import {
  getArchiveLibraryPage,
  getArticlesByIds,
  getUserDailyQuotaState,
  isUserAiVip,
  isUserFinVip,
  isUserVipForArticle,
  performDailyCheckin,
  recordArticleRead,
  searchArticles,
  setUserLanguage,
  upsertUser,
} from "./db.js";
import {
  detectLanguage,
  extractTeaserPrefix,
  getLangMeta,
  localizeSource,
  maskTitleForTeaser,
  SUPPORTED_LANGS,
  t,
} from "./i18n.js";
import {
  extractArticlePlayableVideos,
  isCreditUnlockableCategory,
  isFreeSampleItem,
  parseArticleToolMeta,
  parseJsonArray,
  parseXArticleMeta,
  splitIntoAiryParagraphs,
} from "./formatter.js";
import { rankCelebrityFeedArticles } from "./broadcaster.js";
import { getLocalizedArticle, localizeArticlesBatch } from "./translator.js";

const enc = new TextEncoder();

const ALLOWED_WEBAPP_ORIGIN_RE =
  /^https:\/\/[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev$|^http:\/\/(?:localhost|127\.0\.0\.1)(?::\d+)?$/i;

export function buildWebAppCorsHeaders(request, fallbackOrigin = "") {
  const origin = String(request?.headers?.get("Origin") || "").trim();
  const reqOrigin = fallbackOrigin || (() => {
    try {
      return request?.url ? new URL(request.url).origin : "";
    } catch {
      return "";
    }
  })();
  const allowedOrigin = ALLOWED_WEBAPP_ORIGIN_RE.test(origin)
    ? origin
    : reqOrigin || "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev";
  return {
    "Access-Control-Allow-Origin": allowedOrigin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-Telegram-Init-Data",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

function webAppJson(request, body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store, no-cache, must-revalidate",
      ...buildWebAppCorsHeaders(request),
    },
  });
}

function toHex(buffer) {
  return [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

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

/**
 * Validates Telegram Mini App `initData` query string against `botToken` per official spec:
 * secret_key = HMAC_SHA256("WebAppData", bot_token)
 * hash       = hex(HMAC_SHA256(secret_key, sorted_k_eq_v_joined_with_newline))
 */
export async function validateTelegramWebAppInitData(
  initDataRaw,
  botToken,
  { maxAgeSeconds = 86400, nowSec = Math.floor(Date.now() / 1000) } = {}
) {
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
  pairs.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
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
    startParam: params.get("start_param") || "",
  };
}

/**
 * Parses either raw `articleId` or channel `startapp` payload (`art_...`, `rt_...`, `vip_...`,
 * `fin_...`, `finrt_...`, `finvip_...`, `xf_...`).
 */
export function parseReaderTarget({ articleId = "", startParam = "" } = {}) {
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
    costFinance: quotas.costFinance || 2,
  };
}

function serializeVipState(user) {
  return {
    aiVip: isUserAiVip(user),
    finVip: isUserFinVip(user),
    vipUntil: user?.vip_until || null,
    finVipUntil: user?.fin_vip_until || null,
  };
}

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
        quotas,
      };
    }
    return {
      unlocked: false,
      accessReason: "",
      gate: {
        type: "vip_required",
        isFin,
        category: cat,
        cost: 0,
      },
      cost: 0,
      qState,
      quotas,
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
        dailyPoints: quotas.dailyPoints || 10,
      },
      cost,
      qState,
      quotas,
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
        dailyPoints: qState.dailyPoints,
      },
      cost,
      qState,
      quotas,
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
      dailyPoints: qState.dailyPoints,
    },
    cost,
    qState,
    quotas,
  };
}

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

async function handleWebAppImageProxy(request) {
  const url = new URL(request.url);
  const rel = String(url.searchParams.get("p") || "")
    .trim()
    .replace(/^\/+/, "");
  if (!rel || rel.includes("..") || !/^images\/[A-Za-z0-9_\/.-]+\.(?:jpg|jpeg|png|webp|gif|svg)$/i.test(rel)) {
    return new Response("Invalid image path", { status: 400 });
  }
  const candidates = [
    `https://cdn.jsdelivr.net/gh/AInextday-ctrl/ai-news-radar@main/public/${rel}`,
    `https://raw.githubusercontent.com/AInextday-ctrl/ai-news-radar/main/public/${rel}`,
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
            "X-Robots-Tag": "noindex, nofollow, noarchive",
          },
        });
      }
    } catch {
      // fallback to next CDN mirror
    }
  }
  return new Response("Image not found", { status: 404 });
}

async function buildUnlockedArticleDto(env, article, lang) {
  const loc = await getLocalizedArticle(env, article, lang, { titleOnly: false });
  const cat = String(article.category || "news");
  const isFin = cat === "finance";
  const isCeleb = cat === "celebrity";
  const isTool = cat === "tools";

  const bodyRaw = String(loc?.body || loc?.summary || loc?.title || "").trim();
  const paragraphs = splitIntoAiryParagraphs(bodyRaw, lang);
  const coverImage = buildSafeReaderMediaUrl(env, article.cover_image);
  const inlineImages = parseJsonArray(article.inline_images)
    .map((u) => buildSafeReaderMediaUrl(env, u))
    .filter((u) => u && u !== coverImage)
    .slice(0, 10);

  const videos = extractArticlePlayableVideos(article)
    .map((v) => ({
      ...v,
      url: /^https?:\/\//i.test(String(v.url || "")) && !/ainewsradar\.xyz|ai-radar-news\.web\.app|pages\.dev/i.test(v.url)
        ? v.url
        : buildSafeReaderMediaUrl(env, v.url),
    }))
    .filter((v) => v.url);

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
    toolMeta,
  };
}

async function buildLockedPreviewDto(env, article, lang, { isVipLink = false } = {}) {
  const locTitleOnly = await getLocalizedArticle(env, article, lang, { titleOnly: true });
  const rawTitle = String(locTitleOnly?.title || article.title_en || article.title_zh || "");
  const cat = String(article.category || "news");
  const isStrictVip = !isCreditUnlockableCategory(cat);
  const redacted = isStrictVip || isVipLink;
  const safeTitle = redacted
    ? `${extractTeaserPrefix(rawTitle, lang)}…`
    : rawTitle || maskTitleForTeaser(article.source || "AI News", lang);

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
    redacted,
  };
}

function buildBotDeepLinks(cfg, isFin) {
  const base = `https://t.me/${cfg.botUsername}`;
  return {
    botBase: base,
    vipUrl: `${base}?start=${isFin ? "vip_finance" : "vip"}`,
    libraryUrl: `${base}?start=${isFin ? "lib_fin" : "lib_ai"}`,
    briefingUrl: `${base}?start=${isFin ? "finance" : "today"}`,
    sampleCelebUrl: `${base}?start=extras`,
  };
}

function formatReaderPayloadBase(env, user, lang) {
  const cfg = getMiniAppConfig(env);
  const meta = getLangMeta(lang);
  const allowedTabs = cfg.track === "finance" ? ["finance"] : ["news", "celebrity", "tools"];
  return {
    track: cfg.track,
    allowedTabs,
    botUsername: cfg.botUsername,
    lang,
    langNative: meta.nativeName,
    supportedLangs: SUPPORTED_LANGS.map((l) => ({ code: l.code, label: l.label, nativeName: l.nativeName })),
    vip: serializeVipState(user),
    tierNames: {
      standard: t(lang, "tierStandard"),
      premium: t(lang, "tierPremium"),
      finance: t(lang, "tierFinance"),
    },
  };
}

function isArticleAllowedForWorkerTrack(env, article) {
  const workerTrack = getWorkerTrackMode(env);
  const isFinArt = String(article?.category || "") === "finance";
  return workerTrack === "finance" ? isFinArt : !isFinArt;
}

export async function handleWebAppRequest(request, env) {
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

  // 1. Language change endpoint (`POST /api/webapp/lang`)
  if (url.pathname === "/api/webapp/lang") {
    const requestedLang = String(body?.lang || "").trim();
    const nextLang = requestedLang ? detectLanguage(requestedLang) : user.lang || "en";
    await setUserLanguage(env, user.user_id, nextLang);
    user.lang = nextLang;
    user.lang_manual = 1;

    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam,
    });
    if (!target.articleId) {
      const qState = await getUserDailyQuotaState(env, user.user_id);
      return webAppJson(request, {
        ok: true,
        ...formatReaderPayloadBase(env, user, nextLang),
        quota: serializeQuota(qState, getQuotas(env)),
      });
    }
    return buildArticleResponse(request, env, user, nextLang, target, cfg);
  }

  const lang = user.lang || "en";

  // 2. Daily check-in endpoint (`POST /api/webapp/checkin`)
  if (url.pathname === "/api/webapp/checkin") {
    const checkinRes = await performDailyCheckin(env, user.user_id);
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam,
    });
    if (target.articleId) {
      const respData = await buildArticlePayloadData(env, user, lang, target, cfg);
      if (respData.status === 200) {
        return webAppJson(request, {
          ...respData.payload,
          checkinResult: checkinRes,
        });
      }
    }
    const qState = await getUserDailyQuotaState(env, user.user_id);
    return webAppJson(request, {
      ok: true,
      ...formatReaderPayloadBase(env, user, lang),
      checkinResult: checkinRes,
      quota: serializeQuota(qState, getQuotas(env)),
      botLinks: buildBotDeepLinks(cfg, getWorkerTrackMode(env) === "finance"),
    });
  }

  // 3. Explicit credit unlock spend (`POST /api/webapp/unlock`)
  if (url.pathname === "/api/webapp/unlock") {
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam,
    });
    if (!target.articleId) {
      return webAppJson(request, { ok: false, error: "Missing articleId" }, 400);
    }
    const rows = await getArticlesByIds(env, [target.articleId]);
    const article = rows[0];
    if (!article) {
      return webAppJson(request, { ok: false, error: "Article not found" }, 404);
    }
    if (!isArticleAllowedForWorkerTrack(env, article)) {
      return webAppJson(request, { ok: false, error: "Article belongs to a different channel" }, 403);
    }

    const access = await resolveAccessState(env, user, article);
    if (access.unlocked) {
      const dto = await buildUnlockedArticleDto(env, article, lang);
      return webAppJson(request, {
        ok: true,
        ...formatReaderPayloadBase(env, user, lang),
        unlocked: true,
        accessReason: access.accessReason,
        spentCost: 0,
        gate: null,
        article: dto,
        quota: serializeQuota(access.qState, access.quotas),
        botLinks: buildBotDeepLinks(cfg, dto.isFin),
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
          error: "VIP membership required for this category",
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
          error: access.gate.type === "need_checkin" ? "Daily check-in required" : "Insufficient daily credits",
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
      botLinks: buildBotDeepLinks(cfg, dto.isFin),
    });
  }

  // 4. Fetch & gate check (`POST /api/webapp/article`)
  if (url.pathname === "/api/webapp/article") {
    const target = parseReaderTarget({
      articleId: body?.articleId,
      startParam: body?.startParam || auth.startParam,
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
        botLinks: buildBotDeepLinks(cfg, getWorkerTrackMode(env) === "finance"),
      });
    }
    if (!target.articleId) {
      return webAppJson(request, { ok: false, error: "Missing articleId or startParam" }, 400);
    }
    return buildArticleResponse(request, env, user, lang, target, cfg);
  }

  // 5. Persistent Reading Hall catalog (`POST /api/webapp/feed`)
  if (url.pathname === "/api/webapp/feed") {
    return handleFeedRequest(request, env, user, lang, body || {}, cfg);
  }

  return webAppJson(request, { ok: false, error: "Unknown WebApp endpoint" }, 404);
}

async function handleFeedRequest(request, env, user, lang, body, cfg) {
  const workerTrack = getWorkerTrackMode(env);
  const allowedTabs = workerTrack === "finance" ? ["finance"] : ["news", "celebrity", "tools"];
  const defaultTab = workerTrack === "finance" ? "finance" : "news";
  const rawTab = String(body?.tab || defaultTab).toLowerCase().trim();
  const tab = allowedTabs.includes(rawTab) ? rawTab : defaultTab;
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
        sort,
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
        thumb: buildSafeReaderMediaUrl(env, a.cover_image),
      };
    });
  } else if (tab === "celebrity") {
    const res = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'celebrity' ORDER BY published_at DESC LIMIT 50"
    ).all();
    const ranked = rankCelebrityFeedArticles(res?.results || []);
    const sampleId = ranked.length ? String(ranked[0].id) : "";
    const filtered = query
      ? ranked.filter((a) => {
          const ql = query.toLowerCase();
          return (
            String(a.title_en || "").toLowerCase().includes(ql) ||
            String(a.title_zh || "").toLowerCase().includes(ql) ||
            String(a.source || "").toLowerCase().includes(ql) ||
            String(a.author || "").toLowerCase().includes(ql)
          );
        })
      : ranked;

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
      const safeTitle = unlocked
        ? titleMap.get(id)?.title || rawTitle
        : `${extractTeaserPrefix(rawTitle, lang)}… ░░░░`;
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
        vipUnlocked: Boolean(aiVip),
        vipRequired: !unlocked,
        redacted: !unlocked,
        thumb: unlocked ? buildSafeReaderMediaUrl(env, a.cover_image) : "",
        xStats: unlocked && xMeta.likes ? `❤️ ${xMeta.likes}${xMeta.views ? ` · 👁 ${xMeta.views}` : ""}` : "",
      };
    });
  } else if (tab === "tools") {
    const res = await env.DB.prepare(
      "SELECT * FROM articles WHERE category = 'tools' ORDER BY published_at DESC LIMIT 12"
    ).all();
    const sorted = (res?.results || [])
      .map((a, idx) => ({ a, meta: parseArticleToolMeta(a, idx + 1) }))
      .sort((x, y) => x.meta.rank - y.meta.rank)
      .slice(0, 10);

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
      const safeTitle = unlocked
        ? titleMap.get(id)?.title || a.title_en || a.title_zh || ""
        : `${sector} · ${metric} · ░░░░░░`;
      return {
        id,
        category: "tools",
        isFin: false,
        isPremium: true,
        sourceLocalized: `${rankTag} · ${metric}`,
        qualityScore: 0,
        publishedAt: a.published_at || "",
        title: safeTitle,
        cost: 0,
        unlocked,
        isSample,
        vipUnlocked: Boolean(aiVip),
        vipRequired: !unlocked,
        redacted: !unlocked,
        thumb: unlocked ? buildSafeReaderMediaUrl(env, a.cover_image) : "",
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
    botLinks: buildBotDeepLinks(cfg, tab === "finance"),
  });
}

async function buildArticlePayloadData(env, user, lang, target, cfg) {
  const rows = await getArticlesByIds(env, [target.articleId]);
  const article = rows[0];
  if (!article) {
    return { status: 404, payload: { ok: false, error: "Article not found or archived" } };
  }
  if (!isArticleAllowedForWorkerTrack(env, article)) {
    return { status: 403, payload: { ok: false, error: "Article belongs to a different channel" } };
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
        botLinks,
      },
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
      botLinks,
    },
  };
}

async function buildArticleResponse(request, env, user, lang, target, cfg) {
  const res = await buildArticlePayloadData(env, user, lang, target, cfg);
  return webAppJson(request, res.payload, res.status);
}
