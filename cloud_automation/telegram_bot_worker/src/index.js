/**
 * Cloudflare Worker Entrypoint for AI News Radar Telegram Bot & Paid Subscription Engine.
 */

import { handleTelegramUpdate } from "./bot.js";
import {
  publishPinnedGroupPanel,
  pushFinanceBreakingFlash,
  pushFinanceScheduledDigest,
  pushFinanceVipAlerts,
  pushPublicRealtimeFlash,
  pushPublicScheduledDigest,
  pushVipRealtimeAlerts,
} from "./broadcaster.js";
import { getChannelProfile, getWorkerTrackMode, isPremiumSource } from "./config.js";
import { executeFinanceWaveTrigger, runScheduledTasks } from "./cron.js";
import { ensureDualTrackSchema, getSystemState, setSystemState } from "./db.js";
import { serveReaderHtml, serveReaderJs } from "./reader_page.js";
import {
  applyChannelAndBotBranding,
  registerBotMenuButton,
  registerLocalizedBotCommands,
  tgCall,
} from "./telegram.js";
import { handleWebAppRequest } from "./webapp.js";

function jsonResp(body, status = 200) {
  return new Response(JSON.stringify(body, null, 2), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

function checkBearerSecret(request, expected) {
  if (!expected) return false;
  const auth = request.headers.get("Authorization") || "";
  return auth === `Bearer ${expected}`;
}

async function handleArticleSync(request, env) {
  if (!checkBearerSecret(request, env.SYNC_SECRET)) {
    return jsonResp({ ok: false, error: "Unauthorized" }, 401);
  }
  await ensureDualTrackSchema(env);
  const body = await request.json().catch(() => null);

  // Persist daily-probed Gemini model chain into shared D1 so both Workers auto-adapt without redeploy
  let geminiModelsSynced = false;
  const gm = body?.gemini_models;
  if (gm && Array.isArray(gm.active_chain)) {
    const cleanChain = gm.active_chain
      .map((m) => String(m || "").trim())
      .filter((m) => /^gemini-[a-z0-9.-]+$/i.test(m))
      .slice(0, 8);
    if (cleanChain.length) {
      const cleanRetired = (Array.isArray(gm.retired_models) ? gm.retired_models : [])
        .map((m) => String(m || "").trim())
        .filter((m) => /^gemini-[a-z0-9.-]+$/i.test(m));
      const cleanQuotaZero = (Array.isArray(gm.quota_zero_models) ? gm.quota_zero_models : [])
        .map((m) => String(m || "").trim())
        .filter((m) => /^gemini-[a-z0-9.-]+$/i.test(m));
      await setSystemState(
        env,
        "gemini_model_config",
        JSON.stringify({
          checked_at: String(gm.checked_at || new Date().toISOString()),
          active_chain: cleanChain,
          retired_models: cleanRetired,
          quota_zero_models: cleanQuotaZero,
        })
      );
      geminiModelsSynced = true;
    }
  }

  const items = Array.isArray(body?.items) ? body.items : [];
  if (!items.length) {
    return jsonResp({ ok: true, inserted: 0, updated: 0, geminiModelsSynced });
  }

  const nowIso = new Date().toISOString();

  // Preserve previously pushed IDs across replace_* refreshes so refreshed tweets/tools never re-spam VIPs!
  let pushedIdSet = new Set();
  try {
    const rawSaved = await getSystemState(env, "recent_pushed_vip_ids", "[]");
    const arr = JSON.parse(rawSaved || "[]");
    if (Array.isArray(arr)) pushedIdSet = new Set(arr.map(String));
  } catch {
    pushedIdSet = new Set();
  }

  const snapshotPushed = async (whereSql) => {
    const res = await env.DB.prepare(`SELECT id FROM articles WHERE ${whereSql} AND pushed_vip = 1`).all();
    for (const r of res.results || []) {
      if (r?.id) pushedIdSet.add(String(r.id));
    }
  };

  if (body?.replace_daily_tools) {
    await snapshotPushed("category = 'tools'");
    await env.DB.prepare("DELETE FROM articles WHERE category = 'tools'").run();
  }
  if (body?.replace_practical_hub) {
    await snapshotPushed("category IN ('freebies', 'consumer_ai', 'playbooks', 'prompts')");
    await env.DB.prepare("DELETE FROM articles WHERE category IN ('freebies', 'consumer_ai', 'playbooks', 'prompts')").run();
  }
  if (body?.replace_celebrity) {
    await snapshotPushed("category = 'celebrity'");
    await env.DB.prepare("DELETE FROM articles WHERE category = 'celebrity'").run();
  }
  if (body?.replace_daily_tools || body?.replace_practical_hub || body?.replace_celebrity) {
    await setSystemState(env, "recent_pushed_vip_ids", JSON.stringify([...pushedIdSet].slice(-500)));
  }

  const markSeeded = Boolean(body?.mark_seeded_pushed);
  const newlyAdded = [];
  let inserted = 0;
  let updated = 0;

  for (const item of items) {
    if (!item || !item.id) continue;
    const exists = await env.DB.prepare("SELECT id, pushed_vip FROM articles WHERE id = ?")
      .bind(String(item.id))
      .first();

    const cat = String(item.category || "news");
    if ((cat === "finance" || cat === "news") && (item.summary_mismatch_blocked || item.url_slug_conflict)) {
      continue;
    }
    const isPrem = cat === "finance" || isPremiumSource(item.source, Boolean(item.is_paywalled || item.is_premium)) ? 1 : 0;
    const assetSentJson =
      item.asset_sentiment && typeof item.asset_sentiment === "object"
        ? JSON.stringify(item.asset_sentiment)
        : "{}";
    const row = {
      id: String(item.id),
      category: cat,
      source: String(item.source || "AI Radar"),
      is_premium: isPrem,
      title_en: String(item.title_en || item.title || ""),
      title_zh: String(item.title_zh || item.title_en || item.title || ""),
      summary_en: String(item.summary_en || ""),
      summary_zh: String(item.summary_zh || ""),
      bullets_en: JSON.stringify(Array.isArray(item.bullets_en) ? item.bullets_en : []),
      bullets_zh: JSON.stringify(Array.isArray(item.bullets_zh) ? item.bullets_zh : []),
      body_en: String(item.body_en || ""),
      body_zh: String(item.body_zh || ""),
      cover_image: String(item.cover_image || ""),
      inline_images: JSON.stringify(Array.isArray(item.inline_images) ? item.inline_images : []),
      video_url: String(item.video_url || ""),
      inline_videos: JSON.stringify(Array.isArray(item.inline_videos) ? item.inline_videos : []),
      quality_score: Number(item.quality_score || 0) || 0,
      quality_grade: String(item.quality_grade || ""),
      event_cluster_id: String(item.event_cluster_id || ""),
      evidence_tier: String(item.evidence_tier || ""),
      issuer_entity: String(item.issuer_entity || ""),
      event_time_utc: String(item.event_time_utc || ""),
      asset_sentiment: assetSentJson,
      is_price_stub: item.is_price_stub ? 1 : 0,
      is_opinion_or_video: item.is_opinion_or_video ? 1 : 0,
      source_url: String(item.source_url || ""),
      web_url: String(item.web_url || ""),
      author: String(item.author || ""),
      published_at: String(item.published_at || nowIso),
    };

    if (!exists) {
      const alreadyPushedBefore = markSeeded || pushedIdSet.has(row.id) ? 1 : 0;
      await env.DB.prepare(
        `INSERT INTO articles
         (id, category, source, is_premium, title_en, title_zh, summary_en, summary_zh,
          bullets_en, bullets_zh, body_en, body_zh, cover_image, inline_images,
          video_url, inline_videos, quality_score, quality_grade,
          event_cluster_id, evidence_tier, issuer_entity, event_time_utc, asset_sentiment, is_price_stub, is_opinion_or_video,
          source_url, web_url, author, published_at, synced_at, pushed_public, pushed_vip)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)`
      )
        .bind(
          row.id,
          row.category,
          row.source,
          row.is_premium,
          row.title_en,
          row.title_zh,
          row.summary_en,
          row.summary_zh,
          row.bullets_en,
          row.bullets_zh,
          row.body_en,
          row.body_zh,
          row.cover_image,
          row.inline_images,
          row.video_url,
          row.inline_videos,
          row.quality_score,
          row.quality_grade,
          row.event_cluster_id,
          row.evidence_tier,
          row.issuer_entity,
          row.event_time_utc,
          row.asset_sentiment,
          row.is_price_stub,
          row.is_opinion_or_video,
          row.source_url,
          row.web_url,
          row.author,
          row.published_at,
          nowIso,
          alreadyPushedBefore
        )
        .run();
      inserted += 1;
      if (!alreadyPushedBefore) {
        newlyAdded.push(row);
      }
    } else {
      await env.DB.prepare(
        `UPDATE articles SET
          source = ?, is_premium = ?, title_en = ?, title_zh = ?, summary_en = ?, summary_zh = ?,
          bullets_en = ?, bullets_zh = ?, body_en = ?, body_zh = ?, cover_image = ?, inline_images = ?,
          video_url = ?, inline_videos = ?, quality_score = ?, quality_grade = ?,
          event_cluster_id = ?, evidence_tier = ?, issuer_entity = ?, event_time_utc = ?, asset_sentiment = ?, is_price_stub = ?, is_opinion_or_video = ?,
          source_url = ?, web_url = ?, author = ?, published_at = ?, synced_at = ?
         WHERE id = ?`
      )
        .bind(
          row.source,
          row.is_premium,
          row.title_en,
          row.title_zh,
          row.summary_en,
          row.summary_zh,
          row.bullets_en,
          row.bullets_zh,
          row.body_en,
          row.body_zh,
          row.cover_image,
          row.inline_images,
          row.video_url,
          row.inline_videos,
          row.quality_score,
          row.quality_grade,
          row.event_cluster_id,
          row.evidence_tier,
          row.issuer_entity,
          row.event_time_utc,
          row.asset_sentiment,
          row.is_price_stub,
          row.is_opinion_or_video,
          row.source_url,
          row.web_url,
          row.author,
          row.published_at,
          nowIso,
          row.id
        )
        .run();
      updated += 1;
    }
  }

  const trackMode = getWorkerTrackMode(env);
  const runAiTrack = trackMode === "ai";
  const runFinTrack = trackMode === "finance";

  // Single consolidated VIP briefing & public live flash per sync wave, strictly scoped to this Worker's track
  let vipPush = { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0 };
  let finVipPush = { sentVipGroup: 0, sentVipDms: 0, skippedDnd: 0 };
  let publicFlash = null;
  let financeBreaking = null;
  if (body?.flush_realtime_push) {
    const since2h = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
    if (runAiTrack) {
      const waveRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE pushed_vip = 0 AND synced_at >= ? AND category != 'finance'
         ORDER BY is_premium DESC, published_at DESC
         LIMIT 80`
      )
        .bind(since2h)
        .all();
      const waveItems = waveRes.results || [];
      if (waveItems.length) {
        vipPush = await pushVipRealtimeAlerts(env, waveItems);
        publicFlash = await pushPublicRealtimeFlash(env, waveItems, {
          excludeMirrorUserIds: vipPush?.sentUserIds || [],
        });
        if (!vipPush?.skippedNoNews && !vipPush?.skippedCooldown) {
          for (const w of waveItems) {
            if (w?.id) pushedIdSet.add(String(w.id));
          }
          await setSystemState(env, "recent_pushed_vip_ids", JSON.stringify([...pushedIdSet].slice(-500)));
        }
      }
    }

    if (runFinTrack) {
      const finVipWaveRes = await env.DB.prepare(
        `SELECT * FROM articles
         WHERE pushed_vip = 0 AND synced_at >= ? AND category = 'finance'
         ORDER BY COALESCE(quality_score, 0) DESC, published_at DESC
         LIMIT 60`
      )
        .bind(since2h)
        .all();
      const finVipWave = finVipWaveRes.results || [];
      if (finVipWave.length) {
        finVipPush = await pushFinanceVipAlerts(env, finVipWave);
      }

      if (!body?.push_finance_digest) {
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
  } else if (newlyAdded.length && !body?.skip_realtime_push) {
    if (runAiTrack) {
      vipPush = await pushVipRealtimeAlerts(env, newlyAdded);
      publicFlash = await pushPublicRealtimeFlash(env, newlyAdded, {
        excludeMirrorUserIds: vipPush?.sentUserIds || [],
      });
      if (!vipPush?.skippedNoNews && !vipPush?.skippedCooldown) {
        for (const w of newlyAdded) {
          if (w?.id) pushedIdSet.add(String(w.id));
        }
        await setSystemState(env, "recent_pushed_vip_ids", JSON.stringify([...pushedIdSet].slice(-500)));
      }
    }
    if (runFinTrack && newlyAdded.some((a) => a.category === "finance")) {
      finVipPush = await pushFinanceVipAlerts(env, newlyAdded);
      if (!body?.push_finance_digest) {
        financeBreaking = await pushFinanceBreakingFlash(env, newlyAdded, {
          excludeMirrorUserIds: finVipPush?.sentUserIds || [],
        });
      }
    }
  }

  let digestRes = null;
  if (runAiTrack && body?.push_public_digest) {
    digestRes = await pushPublicScheduledDigest(env, body.slot_label || "AI News Briefing");
  }

  let financeDigestRes = null;
  if (runFinTrack && body?.push_finance_digest) {
    financeDigestRes = await pushFinanceScheduledDigest(env, body.slot_label || "Global Market Briefing");
  }

  // Cross-worker D1 handoff: allow Finance Worker Cron to pick up newly synced finance items within 60s
  // without requiring shared GitHub/Worker SYNC_SECRET alignment.
  const hasFinanceBatch = items.some((x) => String(x?.category || "") === "finance");
  let financeHandoffQueued = false;
  if (runAiTrack && (body?.flush_realtime_push || body?.push_finance_digest || (hasFinanceBatch && !body?.skip_realtime_push))) {
    await setSystemState(
      env,
      "pending_finance_trigger",
      JSON.stringify({
        skipRealtime: Boolean(body?.mark_seeded_pushed || (body?.skip_realtime_push && !body?.flush_realtime_push)),
        pushDigest: Boolean(body?.push_finance_digest),
        slotLabel: String(body?.slot_label || "Global Market Briefing"),
        at: nowIso,
      })
    );
    financeHandoffQueued = true;
  }

  return jsonResp({
    ok: true,
    trackMode,
    inserted,
    updated,
    vipPush,
    finVipPush,
    publicFlash,
    financeBreaking,
    digestRes,
    financeDigestRes,
    financeHandoffQueued,
  });
}

async function handleFinanceTrigger(request, env) {
  if (!checkBearerSecret(request, env.SYNC_SECRET)) {
    return jsonResp({ ok: false, error: "Unauthorized" }, 401);
  }
  await ensureDualTrackSchema(env);
  const body = await request.json().catch(() => ({}));
  const { finVipPush, financeBreaking, financeDigestRes } = await executeFinanceWaveTrigger(env, {
    skipRealtime: Boolean(body?.skip_realtime_push),
    pushFinanceDigest: Boolean(body?.push_finance_digest),
    slotLabel: String(body?.slot_label || "Global Market Briefing"),
  });

  return jsonResp({
    ok: true,
    trackMode: getWorkerTrackMode(env),
    finVipPush,
    financeBreaking,
    financeDigestRes,
  });
}

async function handleAdminSetup(request, env) {
  if (!checkBearerSecret(request, env.SYNC_SECRET)) {
    return jsonResp({ ok: false, error: "Unauthorized" }, 401);
  }
  await ensureDualTrackSchema(env);
  const url = new URL(request.url);
  const webhookUrl = `${url.origin}/webhook/telegram`;

  const webhookRes = await tgCall(env, "setWebhook", {
    url: webhookUrl,
    secret_token: env.TG_WEBHOOK_SECRET || undefined,
    allowed_updates: ["message", "channel_post", "callback_query", "chat_join_request"],
  });

  const cmdRes = await registerLocalizedBotCommands(env);
  const menuRes = await registerBotMenuButton(env);

  let brandRes = null;
  if ((url.searchParams.get("brand") === "1" || url.searchParams.get("pin") === "1") && env.TG_PUBLIC_CHAT_ID) {
    brandRes = await applyChannelAndBotBranding(env, getChannelProfile(env));
  }

  let pinRes = null;
  if (url.searchParams.get("pin") === "1" && env.TG_PUBLIC_CHAT_ID) {
    const editExisting = url.searchParams.get("edit") === "1";
    pinRes = await publishPinnedGroupPanel(env, env.TG_PUBLIC_CHAT_ID, { editExisting });
  }

  return jsonResp({
    ok: true,
    webhookUrl,
    webhookRes,
    localizedCommandsCount: cmdRes.length,
    menuRes,
    brandRes,
    pinRes,
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return jsonResp({
        ok: true,
        service: getWorkerTrackMode(env) === "finance" ? "macro-finance-radar-bot" : "ai-news-radar-telegram-bot",
        trackMode: getWorkerTrackMode(env),
        botUsername: env.BOT_USERNAME || "",
        publicChatId: env.TG_PUBLIC_CHAT_ID || "",
        timestamp: new Date().toISOString(),
      });
    }

    if (request.method === "POST" && url.pathname === "/webhook/telegram") {
      if (env.TG_WEBHOOK_SECRET) {
        const hdr = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
        if (hdr !== env.TG_WEBHOOK_SECRET) {
          return jsonResp({ ok: false, error: "Forbidden" }, 403);
        }
      }
      const update = await request.json().catch(() => null);
      ctx.waitUntil(handleTelegramUpdate(env, update));
      return jsonResp({ ok: true });
    }

    if (request.method === "POST" && url.pathname === "/internal/sync") {
      return handleArticleSync(request, env);
    }

    if (request.method === "POST" && url.pathname === "/internal/trigger-finance") {
      return handleFinanceTrigger(request, env);
    }

    if (request.method === "POST" && url.pathname === "/admin/setup") {
      return handleAdminSetup(request, env);
    }

    if (request.method === "GET" && (url.pathname === "/reader" || url.pathname === "/reader/")) {
      return serveReaderHtml(request, env);
    }

    if (request.method === "GET" && url.pathname === "/reader.js") {
      return serveReaderJs(request, env);
    }

    if (url.pathname.startsWith("/api/webapp/")) {
      return handleWebAppRequest(request, env);
    }

    return jsonResp({ ok: false, error: "Not Found" }, 404);
  },

  async scheduled(event, env, ctx) {
    ctx.waitUntil(runScheduledTasks(env, new Date(event.scheduledTime || Date.now())));
  },
};
