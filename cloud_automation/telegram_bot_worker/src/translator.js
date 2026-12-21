/**
 * Zero-waste article localization engine:
 * - 'en' and 'zh-hans' are served directly from D1 synced articles (0ms, $0).
 * - Other 13 global Telegram languages are translated ON DEMAND via Gemini Flash
 *   and cached permanently in D1 `article_translations(article_id, lang)`.
 */

import { getSystemState } from "./db.js";
import { getLangMeta } from "./i18n.js";

const DEFAULT_GEMINI_MODEL_CHAIN = [
  "gemini-3.5-flash-lite",
  "gemini-3.1-flash-lite",
  "gemini-helium",
  "gemini-3.6-flash",
];
const BLOCKED_GEMINI_MODELS = new Set([
  "gemini-2.5-flash",
  "gemini-2.5-flash-lite",
  "gemini-flash-latest",
  "gemini-flash-lite-latest",
  "gemini-3-flash-preview",
  "gemini-3.5-flash",
  "gemini-3.7-flash",
  "gemini-3.8-flash",
  "gemini-4-argon",
]);
const MODEL_CONFIG_TTL_MS = 5 * 60 * 1000;
let _modelConfigCache = { fetchedAt: 0, chain: [], retired: new Set() };
const _runtimeDeadModels = new Set();

export async function getGeminiModelChain(env) {
  const now = Date.now();
  let dynamicChain = _modelConfigCache.chain;
  let dynamicRetired = _modelConfigCache.retired;

  if (env?.DB && typeof env.DB.prepare === "function" && now - _modelConfigCache.fetchedAt > MODEL_CONFIG_TTL_MS) {
    try {
      const raw = await getSystemState(env, "gemini_model_config", "");
      if (raw) {
        const parsed = JSON.parse(raw);
        dynamicChain = Array.isArray(parsed?.active_chain)
          ? parsed.active_chain.map((m) => String(m || "").trim()).filter((m) => /^gemini-[a-z0-9.-]+$/i.test(m))
          : [];
        const retiredArr = [
          ...(Array.isArray(parsed?.retired_models) ? parsed.retired_models : []),
          ...(Array.isArray(parsed?.quota_zero_models) ? parsed.quota_zero_models : []),
        ];
        dynamicRetired = new Set(retiredArr.map((m) => String(m || "").trim()).filter(Boolean));
      } else {
        dynamicChain = [];
        dynamicRetired = new Set();
      }
      _modelConfigCache = { fetchedAt: now, chain: dynamicChain, retired: dynamicRetired };
    } catch {
      // non-fatal on mock/restricted DB handles
    }
  }

  const blocked = new Set([...BLOCKED_GEMINI_MODELS, ...dynamicRetired, ..._runtimeDeadModels]);
  const envPref = String(env?.GEMINI_MODEL || "").trim();
  const candidates = [
    ...(envPref && envPref.toLowerCase() !== "auto" && !blocked.has(envPref) ? [envPref] : []),
    ...dynamicChain,
    ...DEFAULT_GEMINI_MODEL_CHAIN,
  ];
  const ordered = [];
  for (const m of candidates) {
    if (m && !ordered.includes(m) && !blocked.has(m)) {
      ordered.push(m);
    }
  }
  return ordered.length ? ordered : [...DEFAULT_GEMINI_MODEL_CHAIN];
}

export function resetGeminiModelCacheForTests() {
  _modelConfigCache = { fetchedAt: 0, chain: [], retired: new Set() };
  _runtimeDeadModels.clear();
}

function parseJsonArray(raw) {
  try {
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function _stripJsonFences(raw = "") {
  const s = String(raw || "").trim();
  const fenced = s.match(/^```(?:json)?\s*([\s\S]*?)\s*```$/i);
  return fenced ? fenced[1].trim() : s;
}

function _mapGtxLang(lang) {
  if (lang === "zh-hans") return "zh-CN";
  if (lang === "zh-hant") return "zh-TW";
  return String(lang || "en").split("-")[0] || "en";
}

/**
 * Extracts dedicated Telegram translation API keys from `TELEGRAM_TRANSLATE_KEY`
 * (comma-separated supported), falling back to `GEMINI_API_KEY` only when unset.
 */
export function getTranslateApiKeys(env) {
  const dedicatedRaw = String(env?.TELEGRAM_TRANSLATE_KEY || "").trim();
  const sourceRaw = dedicatedRaw || String(env?.GEMINI_API_KEY || "").trim();
  if (!sourceRaw) return [];
  const keys = sourceRaw
    .split(/[,\s]+/)
    .map((k) => k.trim())
    .filter((k) => k && k !== "your_gemini_api_key_here");
  return [...new Set(keys)];
}

function _extractInteractionText(data) {
  if (!data || typeof data !== "object") return "";
  if (typeof data.output_text === "string" && data.output_text.trim()) {
    return data.output_text.trim();
  }
  const parts = [];
  for (const step of Array.isArray(data.steps) ? data.steps : []) {
    if (step?.type === "model_output") {
      for (const c of Array.isArray(step.content) ? step.content : []) {
        if (c?.type === "text" && c.text) {
          parts.push(String(c.text));
        }
      }
    }
  }
  if (parts.length) return parts.join("").trim();
  return String(data?.candidates?.[0]?.content?.parts?.[0]?.text || "").trim();
}

async function _callGeminiJson(env, prompt, timeoutMs = 22000) {
  const keys = getTranslateApiKeys(env);
  if (!keys.length) return null;

  const modelChain = await getGeminiModelChain(env);
  const endpoint = "https://generativelanguage.googleapis.com/v1/interactions";

  const badKeys = new Set();
  for (const model of modelChain) {
    let modelNotFound = false;
    for (const apiKey of keys) {
      if (badKeys.has(apiKey)) continue;
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const res = await fetch(endpoint, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "x-goog-api-key": apiKey,
            "Api-Revision": "2026-05-20",
          },
          signal: controller.signal,
          body: JSON.stringify({
            model,
            input: prompt,
            response_format: [{ type: "text", mime_type: "application/json" }],
            store: false,
          }),
        });
        clearTimeout(timer);
        if (res.ok) {
          const data = await res.json();
          const rawText = _extractInteractionText(data);
          if (rawText) {
            return JSON.parse(_stripJsonFences(rawText));
          }
          continue;
        }
        // Invalid/blocked key -> permanently skip this key for remaining models & try next key
        if (res.status === 400 || res.status === 401 || res.status === 403) {
          badKeys.add(apiKey);
          continue;
        }
        // Retired/missing model (404) -> circuit-break in this isolate and move to next model
        if (res.status === 404) {
          _runtimeDeadModels.add(model);
          modelNotFound = true;
          break;
        }
        // Rate-limited (429) on this key's GCP project -> try next key, unless free-tier limit: 0
        if (res.status === 429) {
          const errTxt = await res.text().catch(() => "");
          if (/limit:\s*0\b/i.test(errTxt)) {
            break;
          }
          continue;
        }
        // Model-level issue (500/502/503) -> move to next model in fallback chain
        break;
      } catch {
        clearTimeout(timer);
      }
    }
    if (modelNotFound) continue;
  }
  return null;
}

async function _fallbackTranslateTitlesGtx(items, lang) {
  const results = new Map();
  if (!items.length) return results;
  try {
    const tl = _mapGtxLang(lang);
    const sep = "\n[[[SEP]]]\n";
    const joined = items.map((x) => x.sourceTitle).join(sep);
    const url =
      `https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=${encodeURIComponent(tl)}` +
      `&dt=t&q=${encodeURIComponent(joined)}`;
    const res = await fetch(url, { method: "GET" });
    if (!res.ok) return results;
    const data = await res.json();
    const fullText = Array.isArray(data?.[0]) ? data[0].map((seg) => seg?.[0] || "").join("") : "";
    const parts = fullText.split(/\s*\[\[\[SEP\]\]\]\s*/);
    if (parts.length === items.length) {
      for (let i = 0; i < items.length; i += 1) {
        const tr = String(parts[i] || "").trim();
        if (tr) results.set(items[i].id, tr);
      }
    }
  } catch {
    // non-fatal
  }
  return results;
}

/**
 * Translates all headline titles for a digest/briefing in ONE D1 query + ONE Gemini batch call
 * (down from 13-52 sequential subrequests and ~46s latency to ~1.5s, staying well below CF limits).
 */
export async function localizeArticlesBatch(env, articles = [], lang = "en") {
  const resultMap = new Map();
  const list = (Array.isArray(articles) ? articles : []).filter((a) => a && a.id);
  if (!list.length) return resultMap;

  const hasTranslateKey = getTranslateApiKeys(env).length > 0;
  const missing = [];
  for (const a of list) {
    const id = String(a.id);
    const fallbackTitle = a.title_en || a.title_zh || "";
    if (lang === "en") {
      resultMap.set(id, { title: fallbackTitle });
      continue;
    }
    if (lang === "zh-hans") {
      const zhTitle = String(a.title_zh || "").trim();
      if (/[\u4e00-\u9fff]/.test(zhTitle) || !hasTranslateKey) {
        resultMap.set(id, { title: zhTitle || fallbackTitle });
        continue;
      }
    }
    resultMap.set(id, { title: fallbackTitle });
    if (fallbackTitle) {
      missing.push({ id, sourceTitle: fallbackTitle });
    }
  }

  if (!missing.length) return resultMap;

  // 1. Single batch lookup in D1 `article_translations`
  const stillMissing = [];
  try {
    if (env?.DB && typeof env.DB.prepare === "function") {
      const ids = missing.map((m) => m.id);
      const placeholders = ids.map(() => "?").join(", ");
      const cachedRes = await env.DB.prepare(
        `SELECT article_id, title FROM article_translations WHERE lang = ? AND article_id IN (${placeholders})`
      )
        .bind(lang, ...ids)
        .all();
      const cachedMap = new Map();
      for (const row of cachedRes?.results || []) {
        if (row?.article_id && row?.title) {
          cachedMap.set(String(row.article_id), String(row.title).trim());
        }
      }
      for (const item of missing) {
        const hit = cachedMap.get(item.id);
        if (hit) {
          resultMap.set(item.id, { title: hit });
        } else {
          stillMissing.push(item);
        }
      }
    } else {
      stillMissing.push(...missing);
    }
  } catch {
    stillMissing.push(...missing);
  }

  if (!stillMissing.length || !hasTranslateKey) {
    return resultMap;
  }

  // 2. Single batch Gemini translation (chunked by 20 max)
  const targetName = getLangMeta(lang).nativeName;
  const newlyTranslated = [];
  const gtxFallbackQueue = [];

  for (let i = 0; i < stillMissing.length; i += 20) {
    const chunk = stillMissing.slice(i, i + 20);
    const inputObj = {};
    for (const m of chunk) {
      inputObj[m.id] = m.sourceTitle;
    }
    const prompt =
      `Translate every headline value in this JSON object into natural, concise journalistic ${targetName} (${lang}). ` +
      `Preserve company/model names and numbers accurately. ` +
      `Return ONLY a single valid JSON object mapping the exact same keys to their translated headline strings.\n\n` +
      JSON.stringify(inputObj);

    const parsed = await _callGeminiJson(env, prompt, 18000);
    for (const m of chunk) {
      const tr = parsed && typeof parsed === "object" && parsed[m.id] ? String(parsed[m.id]).trim() : "";
      if (tr) {
        resultMap.set(m.id, { title: tr });
        newlyTranslated.push({ id: m.id, title: tr, orig: m.sourceTitle });
      } else {
        gtxFallbackQueue.push(m);
      }
    }
  }

  // 3. Last-resort fallback if Gemini hit 429/503 quota during digest slot
  if (gtxFallbackQueue.length) {
    const gtxMap = await _fallbackTranslateTitlesGtx(gtxFallbackQueue, lang);
    for (const m of gtxFallbackQueue) {
      const tr = gtxMap.get(m.id);
      if (tr) {
        resultMap.set(m.id, { title: tr });
        newlyTranslated.push({ id: m.id, title: tr, orig: m.sourceTitle });
      }
    }
  }

  // 4. Persist all batch translations back into D1 cache (preserving any full body)
  if (newlyTranslated.length && env?.DB && typeof env.DB.prepare === "function") {
    const now = new Date().toISOString();
    for (const row of newlyTranslated) {
      try {
        await env.DB.prepare(
          `INSERT INTO article_translations (article_id, lang, title, summary, bullets, body, created_at)
           VALUES (?, ?, ?, '', '[]', '', ?)
           ON CONFLICT(article_id, lang) DO UPDATE SET
             title = excluded.title`
        )
          .bind(row.id, lang, row.title, now)
          .run();
      } catch {
        // non-fatal cache write
      }
    }
  }

  return resultMap;
}

export async function getLocalizedArticle(env, article, lang = "en", { titleOnly = false } = {}) {
  if (!article) return null;

  if (lang === "en") {
    return {
      title: article.title_en || article.title_zh || "",
      summary: article.summary_en || article.summary_zh || "",
      bullets: parseJsonArray(article.bullets_en),
      body: article.body_en || article.summary_en || "",
    };
  }

  const hasTranslateKey = getTranslateApiKeys(env).length > 0;

  if (lang === "zh-hans") {
    const rawTitleZh = String(article.title_zh || "").trim();
    const hasCjk = /[\u4e00-\u9fff]/.test(rawTitleZh);
    if (hasCjk || !hasTranslateKey) {
      return {
        title: rawTitleZh || article.title_en || "",
        summary: article.summary_zh || article.summary_en || "",
        bullets: parseJsonArray(article.bullets_zh),
        body: article.body_zh || article.summary_zh || article.body_en || "",
      };
    }
    // title_zh fell back to pure English (e.g. fresh 24h tool); fall through to cached Gemini translation!
  }

  // Check D1 permanent translation cache first
  const cached = await env.DB.prepare(
    "SELECT title, summary, bullets, body FROM article_translations WHERE article_id = ? AND lang = ?"
  )
    .bind(article.id, lang)
    .first();

  if (cached && cached.title && (titleOnly || cached.body)) {
    return {
      title: cached.title,
      summary: cached.summary || "",
      bullets: parseJsonArray(cached.bullets),
      body: cached.body || cached.summary || "",
    };
  }

  // Fallback to English cleanly if translation keys are not configured
  const fallback = {
    title: article.title_en || article.title_zh || "",
    summary: article.summary_en || article.summary_zh || "",
    bullets: parseJsonArray(article.bullets_en),
    body: article.body_en || article.summary_en || "",
  };

  if (!hasTranslateKey) {
    return fallback;
  }

  try {
    const targetName = getLangMeta(lang).nativeName;
    const sourcePayload = {
      title: fallback.title,
      summary: titleOnly ? "" : fallback.summary,
      bullets: titleOnly ? [] : fallback.bullets.slice(0, 5),
      body: titleOnly ? "" : String(fallback.body || "").slice(0, 5000),
    };

    const prompt =
      `Translate the following news JSON fields into natural, journalistic ${targetName} (${lang}). ` +
      `Preserve technical terms, company names, numbers, and paragraph breaks (\\n\\n). ` +
      `Return ONLY valid JSON with keys: title, summary, bullets (array of strings), body.\n\n` +
      JSON.stringify(sourcePayload);

    const parsed = await _callGeminiJson(env, prompt, 18000);
    if (!parsed || typeof parsed !== "object") {
      return fallback;
    }

    const translated = {
      title: String(parsed.title || fallback.title).trim(),
      summary: String(parsed.summary || fallback.summary).trim(),
      bullets: Array.isArray(parsed.bullets) && parsed.bullets.length ? parsed.bullets.map(String) : fallback.bullets,
      body: titleOnly ? (cached?.body || "") : String(parsed.body || fallback.body).trim(),
    };

    const now = new Date().toISOString();
    await env.DB.prepare(
      `INSERT INTO article_translations (article_id, lang, title, summary, bullets, body, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(article_id, lang) DO UPDATE SET
         title = excluded.title,
         summary = excluded.summary,
         bullets = CASE WHEN excluded.bullets != '[]' THEN excluded.bullets ELSE article_translations.bullets END,
         body = CASE WHEN excluded.body != '' THEN excluded.body ELSE article_translations.body END`
    )
      .bind(
        article.id,
        lang,
        translated.title,
        translated.summary,
        JSON.stringify(translated.bullets),
        translated.body,
        now
      )
      .run();

    return {
      ...translated,
      body: translated.body || fallback.body,
    };
  } catch (err) {
    console.error(`[Translator Error] article=${article.id} lang=${lang}:`, err?.message || err);
    return fallback;
  }
}
