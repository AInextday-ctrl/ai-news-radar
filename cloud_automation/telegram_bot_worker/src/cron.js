/**
 * Scheduled Cloudflare Worker Cron orchestrator:
 * 1. Every minute: Verify pending USDT (TRC20) & Base (USDC/USDT) orders on-chain.
 * 2. Scheduled UTC slots: Push Public Group Digest (with clickable titles, hard-masked VIP teasers,
 *    dynamic locked Bloomberg/WSJ/FT breakdown, and multilingual Telegram SEO hashtags).
 * 3. Daily at 01:00 UTC: Send VIP T-3 / T-1 renewal reminders and remove expired VIPs from the private VIP group.
 */

import { pushPublicScheduledDigest, pushVipMorningCatchup } from "./broadcaster.js";
import { getUtcDateStr } from "./config.js";
import { getSystemState, setSystemState } from "./db.js";
import { t } from "./i18n.js";
import { verifyPendingOrders } from "./payment.js";
import { kickWithoutPermanentBan, sendMessage } from "./telegram.js";

async function processVipExpirations(env) {
  const today = getUtcDateStr();
  const lastRun = await getSystemState(env, "last_expiry_check_date", "");
  if (lastRun === today) return { skipped: true };

  const now = new Date();
  const nowIso = now.toISOString();
  const in3DaysIso = new Date(now.getTime() + 3 * 86400 * 1000).toISOString();

  // 1. Remind users expiring within 1 or 3 days
  const soonRes = await env.DB.prepare(
    `SELECT user_id, lang, vip_until, last_reminded_day FROM users
     WHERE vip_until IS NOT NULL AND vip_until > ? AND vip_until <= ?`
  )
    .bind(nowIso, in3DaysIso)
    .all();

  let reminded = 0;
  for (const u of soonRes.results || []) {
    const daysLeft = Math.max(1, Math.ceil((new Date(u.vip_until).getTime() - now.getTime()) / 86400_000));
    if ((daysLeft === 3 || daysLeft === 1) && u.last_reminded_day !== today) {
      const lang = u.lang || "en";
      await sendMessage(
        env,
        u.user_id,
        t(lang, "vipExpiringSoon", {
          daysLeft,
          vipUntil: String(u.vip_until).slice(0, 16).replace("T", " "),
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

  // 2. Cleanly remove expired VIPs from optional Private VIP Group (ban + immediate unban so they can rejoin)
  const expiredRes = await env.DB.prepare(
    `SELECT user_id, lang FROM users
     WHERE vip_until IS NOT NULL AND vip_until <= ?`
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
      reply_markup: { inline_keyboard: [[{ text: t(lang, "btnVip"), callback_data: "menu:vip" }]] },
    });
    await env.DB.prepare("UPDATE users SET vip_until = NULL, updated_at = ? WHERE user_id = ?")
      .bind(nowIso, u.user_id)
      .run();
    removed += 1;
  }

  await setSystemState(env, "last_expiry_check_date", today);
  return { reminded, removed };
}

export function pickDigestLangForSlot(hmStr, defaultLang = "en") {
  // 5-language timezone rotation across global Telegram peak windows:
  // 00:30 UTC (08:30 Beijing) -> Chinese
  // 03:00 UTC (12:00 Tokyo)   -> Japanese
  // 06:00 UTC (09:00 Moscow)  -> Russian
  // 12:30 UTC (08:30 US East) -> English
  // 17:30 UTC (18:30 Madrid)  -> Spanish
  const slotMap = {
    "00:30": "zh-hans",
    "03:00": "ja",
    "06:00": "ru",
    "12:30": "en",
    "17:30": "es",
  };
  return slotMap[hmStr] || defaultLang || "en";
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

export async function runScheduledTasks(env, now = new Date()) {
  const paymentStats = await verifyPendingOrders(env);
  const digestStats = await maybePushScheduledDigest(env, now);
  const morningStats = await pushVipMorningCatchup(env, now);

  let expiryStats = { skipped: true };
  if (now.getUTCHours() === 1 && now.getUTCMinutes() < 5) {
    expiryStats = await processVipExpirations(env);
  }

  return { paymentStats, digestStats, morningStats, expiryStats };
}
