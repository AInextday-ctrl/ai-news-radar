/**
 * Scheduled Cloudflare Worker Cron orchestrator:
 * 1. Every minute: Verify pending USDT (TRC20) & Base (USDC/USDT) orders on-chain.
 * 2. Scheduled UTC slots: Push Public Group Digest (with clickable titles, hard-masked VIP teasers,
 *    dynamic locked Bloomberg/WSJ/FT breakdown, and multilingual Telegram SEO hashtags).
 * 3. Daily at 01:00 UTC: Send VIP T-3 / T-1 renewal reminders and remove expired VIPs from the private VIP group.
 */

import {
  publishPinnedGroupPanel,
  pushFinanceBreakingFlash,
  pushFinanceScheduledDigest,
  pushFinanceVipAlerts,
  pushPublicRealtimeFlash,
  pushPublicScheduledDigest,
  pushVipMorningCatchup,
  pushVipRealtimeAlerts,
} from "./broadcaster.js";
import { getChannelProfile, getUtcDateStr, getWorkerTrackMode } from "./config.js";
import { ensureDualTrackSchema, getSystemState, setSystemState } from "./db.js";
import { t } from "./i18n.js";
import { verifyPendingOrders } from "./payment.js";
import {
  applyChannelAndBotBranding,
  kickWithoutPermanentBan,
  registerBotMenuButton,
  registerLocalizedBotCommands,
  sendMessage,
} from "./telegram.js";

async function processVipExpirations(env) {
  await ensureDualTrackSchema(env);
  const trackMode = getWorkerTrackMode(env);
  const isFinWorker = trackMode === "finance";
  const stateKey = isFinWorker ? "last_fin_expiry_check_date" : "last_expiry_check_date";
  const today = getUtcDateStr();
  const lastRun = await getSystemState(env, stateKey, "");
  if (lastRun === today) return { skipped: true, trackMode };

  const now = new Date();
  const nowIso = now.toISOString();
  const in3DaysIso = new Date(now.getTime() + 3 * 86400 * 1000).toISOString();

  // 1. Remind expiring VIP users on THIS bot's own track so reminders come from the matching bot
  const col = isFinWorker ? "fin_vip_until" : "vip_until";
  const soonRes = await env.DB.prepare(
    `SELECT user_id, lang, ${col} AS exp_ts, last_reminded_day FROM users
     WHERE ${col} IS NOT NULL AND ${col} > ? AND ${col} <= ?`
  )
    .bind(nowIso, in3DaysIso)
    .all();

  let reminded = 0;
  for (const u of soonRes.results || []) {
    const nearest = u.exp_ts;
    if (!nearest) continue;
    const daysLeft = Math.max(1, Math.ceil((new Date(nearest).getTime() - now.getTime()) / 86400_000));
    if ((daysLeft === 3 || daysLeft === 1) && u.last_reminded_day !== today) {
      const lang = u.lang || "en";
      await sendMessage(
        env,
        u.user_id,
        t(lang, "vipExpiringSoon", {
          daysLeft,
          vipUntil: String(nearest).slice(0, 16).replace("T", " "),
        }),
        {
          reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: isFinWorker ? "vip:track:finance" : "menu:vip" }]] },
        }
      );
      await env.DB.prepare("UPDATE users SET last_reminded_day = ? WHERE user_id = ?")
        .bind(today, u.user_id)
        .run();
      reminded += 1;
    }
  }

  // 2. Handle expired VIP on THIS worker's own track only
  const expiredRes = await env.DB.prepare(
    `SELECT user_id, lang, ${col} AS exp_ts FROM users
     WHERE ${col} IS NOT NULL AND ${col} <= ?`
  )
    .bind(nowIso)
    .all();

  let removed = 0;
  for (const u of expiredRes.results || []) {
    if (env.TG_VIP_CHAT_ID) {
      await kickWithoutPermanentBan(env, env.TG_VIP_CHAT_ID, u.user_id);
    }
    const lang = u.lang || "en";
    await sendMessage(env, u.user_id, t(lang, "vipExpiredNotice"), {
      reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: isFinWorker ? "vip:track:finance" : "menu:vip" }]] },
    });
    await env.DB.prepare(
      `UPDATE users SET ${col} = NULL, updated_at = ? WHERE user_id = ?`
    )
      .bind(nowIso, u.user_id)
      .run();
    removed += 1;
  }

  await setSystemState(env, stateKey, today);
  return { reminded, removed, trackMode };
}

export function pickDigestLangForSlot(_hmStr, defaultLang = "en") {
  return defaultLang || "en";
}

const FINANCE_SLOT_PROFILES = {
  "00:35": { lang: "en", label: "Asia Open & US Overnight" },
  "07:35": { lang: "en", label: "London Open & Europe Macro" },
  "13:35": { lang: "en", label: "US 08:30 ET Macro & Pre-Market" },
  "19:00": { lang: "en", label: "Fed / FOMC & US Afternoon" },
  "22:45": { lang: "en", label: "Wall St Close & Flows" },
};

export function pickFinanceProfileForSlot(hmStr, defaultLang = "en") {
  const prof = FINANCE_SLOT_PROFILES[hmStr];
  if (prof) return { lang: defaultLang || prof.lang || "en", label: prof.label };
  return { lang: defaultLang || "en", label: "Global Market Briefing" };
}

function _parseHmMins(hmStr) {
  const [h, m] = String(hmStr || "").split(":").map((n) => parseInt(n, 10));
  if (!Number.isInteger(h) || !Number.isInteger(m)) return -1;
  return h * 60 + m;
}

async function maybePushScheduledDigest(env, now = new Date()) {
  const slots = String(env.DIGEST_UTC_SLOTS || "00:30,03:00,06:00,12:30,17:30")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  const hh = String(now.getUTCHours()).padStart(2, "0");
  const mm = String(now.getUTCMinutes()).padStart(2, "0");
  const currentHm = `${hh}:${mm}`;
  if (!slots.includes(currentHm)) return { skipped: true };

  const slotKey = `${getUtcDateStr(now)}_${currentHm}`;
  const lastSlot = await getSystemState(env, "last_digest_slot", "");
  if (lastSlot === slotKey) return { skipped: true };

  const slotLang = pickDigestLangForSlot(currentHm, env.DEFAULT_LANG || "en");
  const res = await pushPublicScheduledDigest(env, `${getUtcDateStr(now)} · ${currentHm} UTC`, slotLang);
  if (res?.ok) {
    await setSystemState(env, "last_digest_slot", slotKey);
  }
  return res;
}

export async function maybePushFinanceDigest(env, now = new Date()) {
  const slots = String(env.FINANCE_UTC_SLOTS || "00:35,07:35,13:35,19:00,22:45")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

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
    `${profile.label} · ${matchedSlot} UTC`,
    profile.lang
  );
  if (res?.ok) {
    await setSystemState(env, "last_finance_digest_slot", slotKey);
  }
  return res;
}

/**
 * Executes Finance track alerts/breaking flashes or scheduled digest cleanly.
 * Shared by `/internal/trigger-finance` HTTP endpoint AND shared-D1 Cron handoff.
 */
export async function executeFinanceWaveTrigger(env, { skipRealtime = false, pushFinanceDigest = false, slotLabel = "Global Market Briefing" } = {}) {
  let finVipPush = { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0 };
  let financeBreaking = null;
  let financeDigestRes = null;

  if (!skipRealtime) {
    const since3h = new Date(Date.now() - 3 * 3600 * 1000).toISOString();
    const finVipWaveRes = await env.DB.prepare(
      `SELECT * FROM articles
       WHERE pushed_vip = 0 AND synced_at >= ? AND category = 'finance'
       ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
       LIMIT 60`
    )
      .bind(since3h)
      .all();
    const finVipWave = finVipWaveRes.results || [];
    if (finVipWave.length) {
      finVipPush = await pushFinanceVipAlerts(env, finVipWave);
    }

    if (!pushFinanceDigest) {
      const since6h = new Date(Date.now() - 6 * 3600 * 1000).toISOString();
      const finWaveRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE category = 'finance' AND COALESCE(pushed_public, 0) = 0 AND published_at >= ?
         ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
         LIMIT 30`
      )
        .bind(since6h)
        .all();
      const finWave = finWaveRes.results || [];
      if (finWave.length) {
        financeBreaking = await pushFinanceBreakingFlash(env, finWave, {
          excludeMirrorUserIds: finVipPush?.sentUserIds || [],
        });
      }
    }
  }

  if (pushFinanceDigest) {
    financeDigestRes = await pushFinanceScheduledDigest(env, slotLabel);
  }

  return { finVipPush, financeBreaking, financeDigestRes };
}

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
      slotLabel: String(parsed?.slotLabel || "Global Market Briefing"),
    });
  } catch {
    return { skipped: true };
  }
}

async function maybeAutoSyncBranding(env, now = new Date()) {
  const tag = String(env?.AUTO_BRANDING_TAG || "").trim();
  if (!tag || !env?.TG_BOT_TOKEN || !env?.TG_PUBLIC_CHAT_ID || !env?.DB) return { skipped: true };
  const trackMode = getWorkerTrackMode(env);
  const stateKey = `branding_tag_${trackMode}`;
  const done = await getSystemState(env, stateKey, "");
  if (done === tag) return { skipped: true };
  if (done === `${tag}:pending_admin` && (now instanceof Date ? now : new Date()).getUTCMinutes() % 2 !== 0) {
    return { skipped: true, waitingAdmin: true };
  }

  // Record tag immediately; downgrade to throttled retry only if bot still lacks channel admin rights (403)
  await setSystemState(env, stateKey, tag);
  try {
    const cmdRes = await registerLocalizedBotCommands(env);
    const menuRes = await registerBotMenuButton(env);
    const brandRes = await applyChannelAndBotBranding(env, getChannelProfile(env));
    const pinRes = await publishPinnedGroupPanel(env, env.TG_PUBLIC_CHAT_ID, { editExisting: true });
    const needsAdmin =
      Number(brandRes?.chatTitle?.error_code) === 403 || Number(pinRes?.error_code) === 403;
    if (needsAdmin) {
      await setSystemState(env, stateKey, `${tag}:pending_admin`);
    }
    await setSystemState(
      env,
      `branding_last_result_${trackMode}`,
      JSON.stringify({ tag, at: new Date().toISOString(), needsAdmin, cmdCount: cmdRes.length, menuRes, brandRes, pinRes }).slice(0, 1500)
    );
    return { ok: !needsAdmin, needsAdmin, tag, brandRes, pinRes };
  } catch (err) {
    return { ok: false, error: err?.message || String(err) };
  }
}

export async function runScheduledTasks(env, now = new Date()) {
  const trackMode = getWorkerTrackMode(env);
  const brandingStats = await maybeAutoSyncBranding(env, now);
  const financeHandoffStats = await maybeConsumePendingFinanceTrigger(env);
  const paymentStats = await verifyPendingOrders(env);
  const digestStats =
    trackMode === "ai" ? await maybePushScheduledDigest(env, now) : { skipped: true, trackMode };
  const financeDigestStats =
    trackMode === "finance" ? await maybePushFinanceDigest(env, now) : { skipped: true, trackMode };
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
    expiryStats,
  };
}
