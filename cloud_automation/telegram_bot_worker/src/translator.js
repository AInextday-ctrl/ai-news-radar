/**
 * Zero-waste article localization engine:
 * - 'en' and 'zh-hans' are served directly from D1 synced articles (0ms, $0).
 * - Other 13 global Telegram languages are translated ON DEMAND via Gemini Flash
 *   and cached permanently in D1 `article_translations(article_id, lang)`.
 */

import { getLangMeta } from "./i18n.js";

function parseJsonArray(raw) {
  try {
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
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

  if (lang === "zh-hans") {
    const rawTitleZh = String(article.title_zh || "").trim();
    const hasCjk = /[\u4e00-\u9fff]/.test(rawTitleZh);
    if (hasCjk || !env.GEMINI_API_KEY) {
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

  // Fallback to English cleanly if GEMINI_API_KEY is not configured
  const fallback = {
    title: article.title_en || article.title_zh || "",
    summary: article.summary_en || article.summary_zh || "",
    bullets: parseJsonArray(article.bullets_en),
    body: article.body_en || article.summary_en || "",
  };

  if (!env.GEMINI_API_KEY) {
    return fallback;
  }

  try {
    const targetName = getLangMeta(lang).nativeName;
    const sourcePayload = {
      title: fallback.title,
      summary: fallback.summary,
      bullets: titleOnly ? [] : fallback.bullets.slice(0, 5),
      body: titleOnly ? "" : String(fallback.body || "").slice(0, 5000),
    };

    const prompt =
      `Translate the following AI news JSON fields into natural, journalistic ${targetName} (${lang}). ` +
      `Preserve technical terms, company names, and paragraph breaks (\\n\\n). ` +
      `Return ONLY valid JSON with keys: title, summary, bullets (array of strings), body.\n\n` +
      JSON.stringify(sourcePayload);

    const modelChain = [
      ...new Set([
        env.GEMINI_MODEL || "gemini-3.5-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3-flash-preview",
      ]),
    ];

    let data = null;
    for (const model of modelChain) {
      const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(env.GEMINI_API_KEY)}`;
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 14000);
      try {
        const res = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: {
              temperature: 0.2,
              responseMimeType: "application/json",
            },
          }),
        });
        clearTimeout(timer);
        if (res.ok) {
          data = await res.json();
          break;
        }
        // Retry next fallback model on 404 (deprecated) / 429 (rate limit) / 503 (high demand)
        if (![404, 429, 500, 502, 503].includes(res.status)) {
          return fallback;
        }
      } catch {
        clearTimeout(timer);
      }
    }
    if (!data) {
      return fallback;
    }
    const rawText = data?.candidates?.[0]?.content?.parts?.[0]?.text || "";
    const parsed = JSON.parse(rawText);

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
