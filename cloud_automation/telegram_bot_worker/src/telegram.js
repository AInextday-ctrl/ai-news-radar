/**
 * Lightweight Telegram Bot API client for Cloudflare Workers.
 */

import { getMiniAppConfig } from "./config.js";
import { getLocalizedCommandsForTrack, LOCALIZED_COMMANDS } from "./i18n.js";

export function escapeHtml(str = "") {
  return String(str || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export async function tgCall(env, method, payload = {}) {
  const token = String(env.TG_BOT_TOKEN || "").trim();
  if (!token) {
    throw new Error("TG_BOT_TOKEN secret is not configured");
  }
  const url = `https://api.telegram.org/bot${token}/${method}`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({ ok: false, description: `HTTP ${res.status}` }));
  if (!data.ok) {
    console.error(`[Telegram API Error] ${method}:`, JSON.stringify(data));
  }
  return data;
}

export async function sendMessage(env, chatId, text, options = {}) {
  return tgCall(env, "sendMessage", {
    chat_id: chatId,
    text,
    parse_mode: "HTML",
    link_preview_options: { is_disabled: true },
    ...options,
  });
}

export async function editMessageText(env, chatId, messageId, text, options = {}) {
  return tgCall(env, "editMessageText", {
    chat_id: chatId,
    message_id: messageId,
    text,
    parse_mode: "HTML",
    link_preview_options: { is_disabled: true },
    ...options,
  });
}

export async function editMessageReplyMarkup(env, chatId, messageId, replyMarkup) {
  return tgCall(env, "editMessageReplyMarkup", {
    chat_id: chatId,
    message_id: messageId,
    reply_markup: replyMarkup,
  });
}

export function getVisibleHtmlLength(html = "") {
  return String(html || "")
    .replace(/<[^>]+>/g, "")
    .replaceAll("&amp;", "&")
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&quot;", '"')
    .replaceAll("&#39;", "'")
    .length;
}

function buildImageCdnCandidates(photoUrl = "") {
  const primary = String(photoUrl || "").trim();
  if (!primary) return [];
  const out = [primary];
  const imgMatch = primary.match(/\/images\/([A-Za-z0-9_.\-/]+?)(?:\?.*)?$/);
  if (imgMatch && imgMatch[1]) {
    const rel = imgMatch[1].replace(/^\/+/, "");
    out.push(`https://cdn.jsdelivr.net/gh/AInextday-ctrl/ai-news-radar@main/public/images/${rel}`);
    out.push(`https://raw.githubusercontent.com/AInextday-ctrl/ai-news-radar/main/public/images/${rel}`);
  }
  return [...new Set(out)];
}

async function fetchImageBytesWithCdnFallback(photoUrl = "") {
  const candidates = buildImageCdnCandidates(photoUrl);
  let lastStatus = 0;
  for (const url of candidates) {
    try {
      const imgRes = await fetch(url, {
        headers: {
          Accept: "image/*",
          "User-Agent": "Mozilla/5.0 (compatible; AINewsRadarWorker/1.0)",
        },
      });
      lastStatus = Number(imgRes?.status || 0);
      const ctype = String(imgRes?.headers?.get?.("content-type") || "").toLowerCase();
      if (!imgRes?.ok || !ctype.startsWith("image/")) continue;
      const bytes = await imgRes.arrayBuffer();
      if (bytes && bytes.byteLength >= 1024) {
        return { bytes, contentType: ctype, url };
      }
    } catch {
      // try next CDN mirror
    }
  }
  return { bytes: null, contentType: "", status: lastStatus };
}

export async function sendPhoto(env, chatId, photoUrl, caption = "", options = {}) {
  const token = String(env.TG_BOT_TOKEN || "").trim();
  const raw = String(caption || "");
  let safeCaption = raw;
  if (getVisibleHtmlLength(raw) > 1020) {
    const plain = raw.replace(/<[^>]+>/g, "");
    safeCaption = escapeHtml(plain.length > 1015 ? `${plain.slice(0, 1015)}...` : plain);
  }
  const res = await tgCall(env, "sendPhoto", {
    chat_id: chatId,
    photo: photoUrl,
    caption: safeCaption,
    parse_mode: "HTML",
    ...options,
  });
  if (res?.ok || !/^https?:\/\//i.test(String(photoUrl || ""))) {
    return res;
  }

  // Fallback: fetch image bytes inside Worker (with jsDelivr/GitHub raw mirror fallback on CDN 403)
  // and upload via multipart/form-data so Telegram never fails on external URL fetch.
  try {
    const fetched = await fetchImageBytesWithCdnFallback(photoUrl);
    if (!fetched?.bytes || !token) {
      return res;
    }

    const form = new FormData();
    form.append("chat_id", String(chatId));
    form.append("caption", safeCaption);
    form.append("parse_mode", "HTML");
    for (const [k, v] of Object.entries(options || {})) {
      if (v === undefined || v === null) continue;
      form.append(k, typeof v === "object" ? JSON.stringify(v) : String(v));
    }
    const ext = fetched.contentType.includes("png") ? "png" : fetched.contentType.includes("webp") ? "webp" : "jpg";
    form.append("photo", new Blob([fetched.bytes], { type: fetched.contentType }), `banner.${ext}`);

    const tgUrl = `https://api.telegram.org/bot${token}/sendPhoto`;
    const upRes = await fetch(tgUrl, { method: "POST", body: form });
    const upData = await upRes.json().catch(() => ({ ok: false, description: `HTTP ${upRes.status}` }));
    if (!upData.ok) {
      console.error("[Telegram API Error] sendPhoto(multipart):", JSON.stringify(upData));
    }
    return upData;
  } catch (err) {
    console.error("[Telegram sendPhoto multipart fallback error]:", err?.message || err);
    return res;
  }
}

/**
 * Sends a visual photo-header card whenever visible text fits Telegram's 1024-char
 * sendPhoto caption budget, automatically trying fallbackPhotoUrl and finally falling
 * back to sendMessage (with large above-text media preview if >1024 visible chars).
 */
export async function sendRichPhotoOrMessage(
  env,
  chatId,
  text,
  { photoUrl = "", fallbackPhotoUrl = "", ...options } = {}
) {
  const candidates = [];
  for (const raw of [photoUrl, fallbackPhotoUrl]) {
    const u = String(raw || "").trim();
    if (/^https?:\/\//i.test(u) && !candidates.includes(u)) {
      candidates.push(u);
    }
  }

  const visibleLen = getVisibleHtmlLength(text);
  if (visibleLen <= 1010 && candidates.length > 0) {
    for (const url of candidates) {
      const res = await sendPhoto(env, chatId, url, text, options);
      if (res?.ok) return res;
    }
  }

  if (visibleLen > 1010 && candidates.length > 0) {
    const previewRes = await sendMessage(env, chatId, text, {
      ...options,
      link_preview_options: {
        is_disabled: false,
        url: candidates[0],
        prefer_large_media: true,
        show_above_text: true,
      },
    });
    if (previewRes?.ok) return previewRes;
  }

  return sendMessage(env, chatId, text, options);
}

export async function sendVideo(env, chatId, videoUrl, caption = "", options = {}) {
  const safeCaption = caption.length > 1020 ? `${caption.slice(0, 1015)}...` : caption;
  return tgCall(env, "sendVideo", {
    chat_id: chatId,
    video: videoUrl,
    caption: safeCaption,
    parse_mode: "HTML",
    supports_streaming: true,
    ...options,
  });
}

export async function sendMediaGroup(env, chatId, photoUrls = [], options = {}) {
  const media = photoUrls.slice(0, 6).map((url) => ({ type: "photo", media: url }));
  if (!media.length) return { ok: true };
  return tgCall(env, "sendMediaGroup", {
    chat_id: chatId,
    media,
    ...options,
  });
}

export async function answerCallbackQuery(env, callbackQueryId, text = "", showAlert = false) {
  return tgCall(env, "answerCallbackQuery", {
    callback_query_id: callbackQueryId,
    text: text ? String(text).slice(0, 195) : undefined,
    show_alert: showAlert,
  });
}

export async function deleteMessage(env, chatId, messageId) {
  return tgCall(env, "deleteMessage", {
    chat_id: chatId,
    message_id: messageId,
  });
}

export async function pinChatMessage(env, chatId, messageId, disableNotification = true) {
  return tgCall(env, "pinChatMessage", {
    chat_id: chatId,
    message_id: messageId,
    disable_notification: disableNotification,
  });
}

export async function createSingleUseInviteLink(env, chatId, name = "VIP Access") {
  return tgCall(env, "createChatInviteLink", {
    chat_id: chatId,
    name,
    creates_join_request: true,
    expire_date: Math.floor(Date.now() / 1000) + 3600 * 24,
  });
}

export async function approveJoinRequest(env, chatId, userId) {
  return tgCall(env, "approveChatJoinRequest", {
    chat_id: chatId,
    user_id: userId,
  });
}

export async function declineJoinRequest(env, chatId, userId) {
  return tgCall(env, "declineChatJoinRequest", {
    chat_id: chatId,
    user_id: userId,
  });
}

/**
 * Cleanly removes an expired VIP from the private group WITHOUT permanently banning them,
 * so they can immediately rejoin after renewing.
 */
export async function kickWithoutPermanentBan(env, chatId, userId) {
  await tgCall(env, "banChatMember", { chat_id: chatId, user_id: userId });
  await tgCall(env, "unbanChatMember", { chat_id: chatId, user_id: userId, only_if_banned: true });
}

export async function registerBotMenuButton(env) {
  const cfg = getMiniAppConfig(env);
  const isFin = cfg.track === "finance";
  return tgCall(env, "setChatMenuButton", {
    menu_button: {
      type: "web_app",
      text: isFin ? "🏛️ Finance Reader" : "📚 AI Reader",
      web_app: { url: `${cfg.readerUrl}?bot=${cfg.track}` },
    },
  });
}

export async function registerLocalizedBotCommands(env) {
  const trackMode = getMiniAppConfig(env).track;
  const map = typeof getLocalizedCommandsForTrack === "function" ? getLocalizedCommandsForTrack(trackMode) : LOCALIZED_COMMANDS;
  const results = [];
  for (const [langCode, commands] of Object.entries(map)) {
    const payload = { commands };
    if (langCode) payload.language_code = langCode;
    results.push(await tgCall(env, "setMyCommands", payload));
  }
  return results;
}

/**
 * Safely updates public channel title/bio (requires bot admin `can_change_info`)
 * and bot profile description/short description for dual-track AI + Finance positioning.
 */
export async function applyChannelAndBotBranding(
  env,
  { title, description, shortDescription, botDescription, avatarUrl } = {}
) {
  const results = {};
  if (env.TG_PUBLIC_CHAT_ID && title) {
    results.chatTitle = await tgCall(env, "setChatTitle", {
      chat_id: env.TG_PUBLIC_CHAT_ID,
      title: String(title).slice(0, 128),
    });
  }
  if (env.TG_PUBLIC_CHAT_ID && description) {
    results.chatDescription = await tgCall(env, "setChatDescription", {
      chat_id: env.TG_PUBLIC_CHAT_ID,
      description: String(description).slice(0, 255),
    });
  }
  const token = String(env.TG_BOT_TOKEN || "").trim();
  if (env.TG_PUBLIC_CHAT_ID && avatarUrl && token) {
    try {
      const fetched = await fetchImageBytesWithCdnFallback(avatarUrl);
      if (fetched?.bytes) {
        const form = new FormData();
        form.append("chat_id", String(env.TG_PUBLIC_CHAT_ID));
        form.append("photo", new Blob([fetched.bytes], { type: fetched.contentType || "image/jpeg" }), "avatar.jpg");
        const tgResp = await fetch(`https://api.telegram.org/bot${token}/setChatPhoto`, {
          method: "POST",
          body: form,
        });
        results.chatPhoto = await tgResp.json().catch(() => ({ ok: tgResp.ok }));
      } else {
        results.chatPhoto = { ok: false, status: fetched?.status || 0 };
      }
    } catch (err) {
      results.chatPhoto = { ok: false, error: err?.message || String(err) };
    }
  }
  if (shortDescription || description) {
    results.botShortDesc = await tgCall(env, "setMyShortDescription", {
      short_description: String(shortDescription || description).slice(0, 120),
    });
  }
  if (botDescription || description) {
    results.botDesc = await tgCall(env, "setMyDescription", {
      description: String(botDescription || description).slice(0, 512),
    });
  }
  return results;
}

/**
 * Splits long HTML-safe text into chunks under Telegram's 4096-character message limit.
 */
export function chunkTextForTelegram(text = "", maxLen = 3800) {
  const clean = String(text || "").trim();
  if (!clean) return [];
  if (clean.length <= maxLen) return [clean];

  const paragraphs = clean.split(/\n{2,}/);
  const chunks = [];
  let current = "";
  for (const p of paragraphs) {
    if ((current ? current.length + 2 : 0) + p.length > maxLen) {
      if (current) {
        chunks.push(current);
        current = "";
      }
      if (p.length > maxLen) {
        for (let i = 0; i < p.length; i += maxLen) {
          chunks.push(p.slice(i, i + maxLen));
        }
      } else {
        current = p;
      }
    } else {
      current = current ? `${current}\n\n${p}` : p;
    }
  }
  if (current) chunks.push(current);
  return chunks;
}
