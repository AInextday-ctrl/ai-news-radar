/**
 * Scheduled Cloudflare Worker Cron orchestrator:
 * 1. Every minute: Verify pending USDT (TRC20) & Base (USDC/USDT) orders on-chain.
 * 2. Scheduled UTC slots: Push Public Group Digest (with clickable titles, hard-masked VIP teasers,
 *    dynamic locked Bloomberg/WSJ/FT breakdown, and multilingual Telegram SEO hashtags).
 * 3. Daily at 01:00 UTC: Send VIP T-3 / T-1 renewal reminders and remove expired VIPs from the private VIP group.
 */

import {
  pushFinanceScheduledDigest,
  pushPublicScheduledDigest,
  pushVipMorningCatchup,
} from "./broadcaster.js";
import { getUtcDateStr } from "./config.js";
import { ensureDualTrackSchema, getSystemState, setSystemState } from "./db.js";
import { t } from "./i18n.js";
import { verifyPendingOrders } from "./payment.js";
import { kickWithoutPermanentBan, sendMessage } from "./telegram.js";

async function processVipExpirations(env) {
  await ensureDualTrackSchema(env);
  const today = getUtcDateStr();
  const lastRun = await getSystemState(env, "last_expiry_check_date", "");
  if (lastRun === today) return { skipped: true };

  const now = new Date();
  const nowIso = now.toISOString();
  const in3DaysIso = new Date(now.getTime() + 3 * 86400 * 1000).toISOString();

  // 1. Remind AI or Finance VIP users expiring within 1 or 3 days
  const soonRes = await env.DB.prepare(
    `SELECT user_id, lang, vip_until, fin_vip_until, last_reminded_day FROM users
     WHERE (vip_until IS NOT NULL AND vip_until > ? AND vip_until <= ?)
        OR (fin_vip_until IS NOT NULL AND fin_vip_until > ? AND fin_vip_until <= ?)`
  )
    .bind(nowIso, in3DaysIso, nowIso, in3DaysIso)
    .all();

  let reminded = 0;
  for (const u of soonRes.results || []) {
    const candidates = [u.vip_until, u.fin_vip_until]
      .filter((ts) => ts && ts > nowIso && ts <= in3DaysIso)
      .sort();
    const nearest = candidates[0];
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
          reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: "menu:vip" }]] },
        }
      );
      await env.DB.prepare("UPDATE users SET last_reminded_day = ? WHERE user_id = ?")
        .bind(today, u.user_id)
        .run();
      reminded += 1;
    }
  }

  // 2. Handle expired AI VIP and Finance VIP tracks independently
  const expiredRes = await env.DB.prepare(
    `SELECT user_id, lang, vip_until, fin_vip_until FROM users
     WHERE (vip_until IS NOT NULL AND vip_until <= ?)
        OR (fin_vip_until IS NOT NULL AND fin_vip_until <= ?)`
  )
    .bind(nowIso, nowIso)
    .all();

  let removed = 0;
  for (const u of expiredRes.results || []) {
    const aiExpired = Boolean(u.vip_until && u.vip_until <= nowIso);
    const finExpired = Boolean(u.fin_vip_until && u.fin_vip_until <= nowIso);
    if (aiExpired && env.TG_VIP_CHAT_ID) {
      await kickWithoutPermanentBan(env, env.TG_VIP_CHAT_ID, u.user_id);
    }
    const lang = u.lang || "en";
    await sendMessage(env, u.user_id, t(lang, "vipExpiredNotice"), {
      reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: "menu:vip" }]] },
    });
    await env.DB.prepare(
      `UPDATE users
       SET vip_until = CASE WHEN ? THEN NULL ELSE vip_until END,
           fin_vip_until = CASE WHEN ? THEN NULL ELSE fin_vip_until END,
           updated_at = ?
       WHERE user_id = ?`
    )
      .bind(aiExpired ? 1 : 0, finExpired ? 1 : 0, nowIso, u.user_id)
      .run();
    removed += 1;
  }

  await setSystemState(env, "last_expiry_check_date", today);
  return { reminded, removed };
}

export function pickDigestLangForSlot(hmStr, defaultLang = "en") {
  const slotMap = {
    "00:30": "zh-hans",
    "03:00": "ja",
    "06:00": "ru",
    "12:30": "en",
    "17:30": "es",
  };
  return slotMap[hmStr] || defaultLang || "en";
}

const FINANCE_SLOT_PROFILES = {
  "00:35": { lang: "zh-hans", label: "Asia Open & US Overnight · 亚盘开盘" },
  "07:35": { lang: "en", label: "London Open & Europe Macro · 欧盘速递" },
  "13:35": { lang: "en", label: "US 08:30 ET Macro & Pre-Market" },
  "19:00": { lang: "zh-hans", label: "Fed / FOMC & US Afternoon · 美盘午后" },
  "22:45": { lang: "zh-hans", label: "Wall St Close & Crypto Flows · 美股收盘" },
};

export function pickFinanceProfileForSlot(hmStr, defaultLang = "en") {
  return FINANCE_SLOT_PROFILES[hmStr] || { lang: defaultLang || "en", label: "Global Market Briefing" };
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

export async function runScheduledTasks(env, now = new Date()) {
  const paymentStats = await verifyPendingOrders(env);
  const digestStats = await maybePushScheduledDigest(env, now);
  const financeDigestStats = await maybePushFinanceDigest(env, now);
  const morningStats = await pushVipMorningCatchup(env, now);

  let expiryStats = { skipped: true };
  if (now.getUTCHours() === 1 && now.getUTCMinutes() < 5) {
    expiryStats = await processVipExpirations(env);
  }

  return { paymentStats, digestStats, financeDigestStats, morningStats, expiryStats };
}
