/**
 * Editorial / Magazine-grade Telegram HTML typography & pagination formatter.
 * Features:
 * - Automatic CJK-Latin/Digit spacing (Pangu spacing)
 * - Clean white-background Kindle-style pagination (NO pink blockquote wall for long text!)
 * - Crisp non-italic CJK rendering (avoids blurry Windows/mobile Chinese faux-italics)
 * - Automatic short-subheading & bullet-list formatting inside article bodies
 * - Structured <blockquote> Executive Brief reserved ONLY for the 3-bullet summary
 * - Neutral gray redacted teaser bars (`<code>░░░░</code>`)
 */

import { isCjkLang } from "./i18n.js";
import { escapeHtml } from "./telegram.js";

/**
 * Adds clean typographic spacing between CJK characters and Latin words/numbers
 * (e.g. "公司Beacon获2000万美元" -> "公司 Beacon 获 2000 万美元").
 */
export function applyCjkSpacing(text = "") {
  let s = String(text || "");
  if (!s) return "";
  s = s.replace(/([\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af])([A-Za-z0-9])/g, "$1 $2");
  s = s.replace(/([A-Za-z0-9%$€£¥])([\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af])/g, "$1 $2");
  s = s.replace(/[ \t]{2,}/g, " ");
  return s.trim();
}

/**
 * Strips inline image source/credit attributions (EN & ZH) and leaked advertorial/paywall blocks
 * so Telegram channels, DMs, and paginated cards never show photo credits inside article prose.
 */
export function stripInlineImageCreditsAndNoise(text = "") {
  let s = String(text || "");
  if (!s) return "";
  s = s
    .replace(/\s*[\[\(（]\s*(?:(?:image|photo|picture|illustration)\s*(?:source|credit)|图片来源|图片说明|图片署名|图源|摄影)\s*[:：]\s*[^\]\)）]{2,90}?\s*[\]\)）]\s*/gi, " ")
    .replace(/(?:^|(?<=[\s.!?]))(?:image|photo|picture|illustration)\s*(?:source|credit)\s*[:：]\s*[^.\n;!?]{2,90}?(?:\.|(?=$))\s*/gi, " ")
    .replace(/\s*(?:图片来源|图片说明|图片署名|图源)\s*[:：]\s*[^。！？\n]{2,60}?(?:[。.]|(?=$))\s*/g, " ")
    .replace(/\s*Missed\s+Nvidia\s+in\s+2009\?\s*This\s+Rare\s+Signal\s+Is\s+Flashing\s+Again\.?.*?(?:Continue\s*[»›]|$)/gis, " ")
    .replace(/\s*(?:2009\s*年错过了英伟达|错过了\s*2009\s*年的英伟达)[？?].*?(?:继续阅读\s*[»›]|$)/gis, " ")
    .replace(/\s*(?:###\s*)?(?:Keep\s+reading\s+with\s+THE\s+DECODER\+|使用解码器\+继续阅读)[\s\S]*$/gi, " ")
    .replace(/\s*在\s*X\s*平台上关注[^。]{2,60}并在\s*Instagram\s*上关注[。.]?\s*/gi, " ")
    .replace(/\s{2,}/g, " ")
    .trim();
  return s;
}

/**
 * Splits overly dense paragraphs into airy 2-3 sentence blocks.
 */
export function splitIntoAiryParagraphs(rawText = "", lang = "en") {
  const normalized = String(rawText || "")
    .replace(/\r\n/g, "\n")
    .replace(/\u3000/g, " ")
    .replace(/\s*(?:###\s*)?(?:Keep\s+reading\s+with\s+THE\s+DECODER\+|使用解码器\+继续阅读)[\s\S]*$/gi, "")
    .trim();

  if (!normalized) return [];

  const cjk = isCjkLang(lang);
  const maxCharsPerPara = cjk ? 110 : 250;

  const initialBlocks = normalized
    .split(/\n+/)
    .map((p) => {
      const cleaned = stripInlineImageCreditsAndNoise(p.replace(/\s+/g, " ").trim());
      return cjk ? applyCjkSpacing(cleaned) : cleaned;
    })
    .filter(Boolean);

  const airy = [];

  for (const block of initialBlocks) {
    // Keep bullet points and short headings intact
    if (/^[•·▪▸\-*]\s+/.test(block) || block.length <= maxCharsPerPara) {
      airy.push(block);
      continue;
    }

    const sentences = cjk
      ? block.match(/[^。！？!?]+[。！？!?]*["”’」』）)]*/g) || [block]
      : block.match(/[^.!?]+[.!?]+["”’)\]]*\s*|[^.!?]+$/g) || [block];

    let buf = "";
    for (const rawSentence of sentences) {
      const s = rawSentence.trim();
      if (!s) continue;
      const sep = cjk ? "" : buf ? " " : "";
      if (buf && buf.length + sep.length + s.length > maxCharsPerPara) {
        airy.push(buf.trim());
        buf = s;
      } else {
        buf = `${buf}${sep}${s}`;
      }
    }
    if (buf.trim()) {
      airy.push(buf.trim());
    }
  }

  return airy;
}

/**
 * Polishes structured bullet strings (e.g. "【核心事件】..." -> "<b>核心事件</b>｜...").
 */
export function formatSingleBulletHtml(rawBullet = "", lang = "en") {
  const cjk = isCjkLang(lang);
  const text = cjk ? applyCjkSpacing(rawBullet) : String(rawBullet || "").trim();
  if (!text) return "";

  const zhTag = text.match(/^【([^】]{2,12})】\s*(.+)$/);
  if (zhTag) {
    return `<b>${escapeHtml(zhTag[1])}</b>｜${escapeHtml(zhTag[2])}`;
  }
  const enBracket = text.match(/^\[([^\]]{2,22})\]\s*(.+)$/);
  if (enBracket) {
    return `<b>${escapeHtml(enBracket[1])}</b> · ${escapeHtml(enBracket[2])}`;
  }
  const colonTag = text.match(/^([^:：]{2,22})[:：]\s*(.+)$/);
  if (colonTag) {
    return `<b>${escapeHtml(colonTag[1])}</b>｜${escapeHtml(colonTag[2])}`;
  }
  return escapeHtml(text);
}

/**
 * Formats a concise pure-English evidence tier pill for finance channel headers
 * (e.g. ANALYST_CALL + GSAM -> " · ANALYST:GSAM", POLICY_GUIDANCE -> " · POLICY").
 */
export function formatEvidenceTierTag(evidenceTier = "", issuerEntity = "", sourceName = "") {
  const tier = String(evidenceTier || "").trim().toUpperCase();
  if (!tier || tier === "HARD_FACT") return "";
  const issuer = String(issuerEntity || "").trim();
  if (tier === "ANALYST_CALL") {
    const shortIss = issuer && issuer.toLowerCase() !== String(sourceName || "").trim().toLowerCase()
      ? issuer.replace(/Goldman Sachs Asset Management/i, "GSAM").slice(0, 14)
      : "";
    return shortIss ? ` · ${shortIss}` : " · CALL";
  }
  if (tier === "POLICY_GUIDANCE") return " · POLICY";
  if (tier === "DEVELOPING_REPORT") return " · REPORT";
  if (tier === "PRICE_RECAP") return " · RECAP";
  return "";
}

/**
 * Formats an article's cover photo caption (<= 1010 chars) with editorial hierarchy.
 */
export function formatArticleCaptionHtml({
  badge = "⚡",
  sourceName = "",
  pubDate = "",
  title = "",
  bullets = [],
  takeawaysLabel = "💡 <b>Key Takeaways</b>",
  lang = "en",
  qualityScore = 0,
  readMinutes = 0,
}) {
  const cjk = isCjkLang(lang);
  const cleanTitle = cjk ? applyCjkSpacing(title) : String(title || "").trim();
  const shortDate = String(pubDate || "").replace(/^\d{4}-/, "");
  const qNum = Number(qualityScore || 0);
  const qPill = qNum > 0 ? ` · ⭐${Math.round(qNum)}` : "";
  const minNum = Number(readMinutes || 0);
  const readPill = minNum > 0 ? (cjk ? ` · 约 ${minNum} 分钟` : ` · ${minNum}m read`) : "";

  const header =
    `${badge} <b>${escapeHtml(sourceName)}</b><code>${escapeHtml(qPill)}${escapeHtml(readPill)} · ${escapeHtml(shortDate)} UTC</code>\n` +
    `<code>────────────────────</code>\n` +
    `<b>${escapeHtml(cleanTitle)}</b>`;

  if (!bullets || !bullets.length) {
    return header.slice(0, 1010);
  }

  const markers = ["①", "②", "③"];
  const bulletLines = [];
  for (let i = 0; i < Math.min(3, bullets.length); i += 1) {
    const formatted = formatSingleBulletHtml(bullets[i], lang);
    if (!formatted) continue;
    const line = `${markers[i] || "▸"} ${formatted}`;
    const candidate =
      `${header}\n\n` +
      `<blockquote>${takeawaysLabel}\n\n` +
      `${[...bulletLines, line].join("\n\n")}</blockquote>`;
    if (candidate.length <= 1005) {
      bulletLines.push(line);
    }
  }

  if (!bulletLines.length) {
    return header.slice(0, 1010);
  }

  return `${header}\n\n<blockquote>${takeawaysLabel}\n\n${bulletLines.join("\n\n")}</blockquote>`;
}

function formatBodyParagraphHtml(p, { lang, isLead = false }) {
  const cjk = isCjkLang(lang);
  const clean = String(p || "").trim();
  if (!clean) return "";

  // Bullet item inside body
  const bulletMatch = clean.match(/^[•·▪▸\-*]\s+(.+)$/);
  if (bulletMatch) {
    return `  • ${escapeHtml(bulletMatch[1])}`;
  }

  // Short standalone subheading (no ending sentence punctuation, concise length)
  const maxHeadingLen = cjk ? 28 : 65;
  const endsWithSentencePunct = /[。！？.!?;；:：]$/.test(clean);
  if (!isLead && clean.length >= 4 && clean.length <= maxHeadingLen && !endsWithSentencePunct) {
    return `<b>▸ ${escapeHtml(clean)}</b>`;
  }

  // Clean lead accent WITHOUT blurry Chinese faux-italics
  if (isLead) {
    return cjk ? `▎ ${escapeHtml(clean)}` : `<i>${escapeHtml(clean)}</i>`;
  }

  return escapeHtml(clean);
}

/**
 * Paginates long article bodies onto clean white-background Telegram cards
 * (~480 CJK chars or ~1100 EN chars per page) with in-place Next/Prev page flipping.
 */
export function paginateArticleBody({
  rawBody = "",
  lang = "en",
  sourceName = "",
  page = 1,
  includeHeaderHtml = "",
  track = "ai",
}) {
  const paragraphs = splitIntoAiryParagraphs(rawBody, lang);
  const cjk = isCjkLang(lang);
  const sectionTitle = cjk ? "<b>▍深度正文</b>" : "<b>▍FULL REPORT</b>";

  if (!paragraphs.length) {
    return { html: includeHeaderHtml || "", page: 1, totalPages: 1 };
  }

  // Scheme A chat fallback: maximize single-message readability (~3,100 CJK / ~3,300 EN chars)
  // before splitting into paginated chunks, minimizing forced Next-Page clicks.
  const pageCharBudget = cjk ? 3100 : 3300;
  const maxParagraphsPerPage = 28;
  const pages = [];
  let current = [];
  let currentLen = 0;

  for (let i = 0; i < paragraphs.length; i += 1) {
    const p = paragraphs[i];
    const pLen = p.length;
    if (current.length > 0 && (currentLen + pLen > pageCharBudget || current.length >= maxParagraphsPerPage)) {
      pages.push(current);
      current = [{ text: p, globalIdx: i }];
      currentLen = pLen;
    } else {
      current.push({ text: p, globalIdx: i });
      currentLen += pLen;
    }
  }
  if (current.length) pages.push(current);

  const totalPages = Math.max(1, pages.length);
  const safePage = Math.min(Math.max(1, Number(page) || 1), totalPages);
  const pageItems = pages[safePage - 1] || [];

  const pageBadge = totalPages > 1 ? `   <code>${safePage} / ${totalPages}</code>` : "";
  const headerBlock =
    includeHeaderHtml && safePage === 1
      ? `${includeHeaderHtml}\n\n<code>────────────────────</code>\n\n${sectionTitle}${pageBadge}\n\n`
      : `${sectionTitle}${pageBadge}\n\n`;

  // Join bullets tightly with single newline, normal paragraphs with airy double newline
  const renderedLines = [];
  for (let i = 0; i < pageItems.length; i += 1) {
    const item = pageItems[i];
    const isLead = item.globalIdx === 0 && paragraphs.length >= 2;
    const isBullet = /^[•·▪▸\-*]\s+/.test(item.text);
    const prevWasBullet = i > 0 && /^[•·▪▸\-*]\s+/.test(pageItems[i - 1].text);
    const htmlPara = formatBodyParagraphHtml(item.text, { lang, isLead });
    if (i > 0) {
      renderedLines.push(isBullet && prevWasBullet ? "\n" : "\n\n");
    }
    renderedLines.push(htmlPara);
  }

  const brandName = track === "finance" ? "Macro & Finance Radar" : "AI Tech Radar";
  const footer = sourceName
    ? `\n\n<code>────────────────────</code>\n<i>📡 ${brandName} · ${cjk ? "来源" : "Source"}: ${escapeHtml(sourceName)}</i>`
    : "";

  const full = `${headerBlock}${renderedLines.join("")}${footer}`;
  return {
    html: full.length > 3950 ? `${full.slice(0, 3945)}...` : full,
    page: safePage,
    totalPages,
  };
}

/**
 * Strips redundant leading "Author:", "@handle:", or "X:" prefixes from tweet text/headlines
 * so the X-style header never repeats the author's name twice.
 */
export function stripRedundantTweetPrefix(text = "", { name = "", handle = "" } = {}) {
  let out = String(text || "")
    .replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X")
    .replace(/\uD835\uDD4F/g, "X")
    .trim();
  if (!out) return "";
  const bareHandle = String(handle || "").replace(/^@/, "").trim();
  const candidates = [String(name || "").trim(), String(handle || "").trim(), bareHandle].filter(Boolean);
  for (let pass = 0; pass < 2; pass += 1) {
    let changed = false;
    for (const c of candidates) {
      const escaped = c.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const re = new RegExp(`^${escaped}\\s*[:：\\-–—·]\\s*`, "i");
      if (re.test(out)) {
        out = out.replace(re, "").trim();
        changed = true;
      }
    }
    if (!changed) break;
  }
  return out;
}

/**
 * Formats an authentic X (Twitter) native-feel adaptive post card:
 * - Adapts header badge dynamically to real media & content type (Video Demo / Multi-Photo / Visual / Launch / Insight)
 * - NEVER emits "▍深度正文" / "▍FULL REPORT", duplicate title+body repetition, or broken tofu 𝕏 glyphs.
 */
export function formatTweetCardHtml({
  xMeta = {},
  body = "",
  pubDate = "",
  lang = "en",
  showOriginalEn = false,
  sampleBanner = "",
  hasCover = false,
  mediaCount = 0,
} = {}) {
  const cjk = isCjkLang(lang);
  const name = String(xMeta.name || "AI Leader")
    .replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X")
    .replace(/\uD835\uDD4F/g, "X")
    .trim();
  const handle = String(xMeta.handle || "").trim();
  const verifiedBadge = xMeta.verified ? " ☑️" : "";
  const handleHtml = handle ? `  <code>${escapeHtml(handle)}</code>` : "";
  const shortDate = String(pubDate || "").slice(5, 16).replace("T", " ").replace(/^\d{4}-/, "");

  const hasVideo = Boolean(xMeta.has_video || xMeta.video_url);
  const totalPhotos = Math.max(Number(mediaCount) || 0, hasCover ? 1 : 0);
  const rawBody = String(body || "");
  const isLaunchOrTech = /\b(release|launch|open[- ]source|github|benchmark|swe-bench|agent|weights|api|claude|gpt|gemini|deepseek)\b|开源|发布|上线|基准/i.test(rawBody);

  let modeLabel = cjk ? "🧠 X 前沿洞察" : "🧠 X Leader Insight";
  if (showOriginalEn) {
    modeLabel = cjk ? "🔤 X 英文原文" : "X Original";
  } else if (hasVideo) {
    modeLabel = cjk ? "🎬 X 视频实测" : "🎬 X Video Demo";
  } else if (totalPhotos > 1) {
    modeLabel = cjk ? `🖼️ X 多图拆解 (${totalPhotos}P)` : `🖼️ X Visual Thread (${totalPhotos}P)`;
  } else if (totalPhotos === 1) {
    modeLabel = cjk ? "📸 X 现场图文" : "📸 X Visual Post";
  } else if (isLaunchOrTech) {
    modeLabel = cjk ? "🚀 X 重磅实战" : "🚀 X Launch & Tech";
  }
  const datePart = shortDate ? ` · ${escapeHtml(shortDate)} UTC` : "";

  const headerHtml =
    `🗣️ <b>${escapeHtml(name)}</b>${verifiedBadge}${handleHtml}\n` +
    `<code>${modeLabel}${datePart}</code>`;

  const cleanedBody = stripRedundantTweetPrefix(body, { name, handle });
  const paras = splitIntoAiryParagraphs(cleanedBody, showOriginalEn ? "en" : lang);
  const bodyHtml = paras.length
    ? paras.map((p) => escapeHtml(p)).join("\n\n")
    : escapeHtml(cjk ? applyCjkSpacing(cleanedBody) : cleanedBody);

  const metricParts = [];
  if (xMeta.likes) metricParts.push(`❤️ ${escapeHtml(xMeta.likes)}`);
  if (xMeta.retweets) metricParts.push(`🔁 ${escapeHtml(xMeta.retweets)}`);
  if (xMeta.comments) metricParts.push(`💬 ${escapeHtml(xMeta.comments)}`);
  if (xMeta.views) metricParts.push(`👁️ ${escapeHtml(xMeta.views)}`);
  const metricsLine = metricParts.length ? `\n\n<code>────────────────────</code>\n${metricParts.join("   ")}` : "";

  const footerLine = `\n\n<code>────────────────────</code>\n<i>📡 AI Tech Radar · ${cjk ? "高价值 X 精选" : "Curated X Voice"}${handle ? ` (${escapeHtml(handle)})` : ""}</i>`;
  const bannerHtml = sampleBanner ? `\n${sampleBanner.trim()}` : "";

  const fullText = `${headerHtml}\n<code>────────────────────</code>\n\n${bodyHtml}${metricsLine}${bannerHtml}${footerLine}`;
  return {
    headerHtml,
    bodyHtml,
    metricsLine,
    footerLine,
    fullText: fullText.length > 3950 ? `${fullText.slice(0, 3945)}...` : fullText,
  };
}

export const TRACK_DIVIDER_AI = "<code>▰▰▰▰▰▰▰▰▰▰▰▰</code>";
export const TRACK_DIVIDER_FINANCE = "<code>════════════════════</code>";

/**
 * Clean Swiss-editorial list entry with track-specific visual color markers:
 * - AI track:      🔹 <b>01</b>  Source
 * - Finance track: 🟡 <b>[01]</b>  Source
 */
export function formatEditorialListItem({ index, sourceName, title, url, lang = "en", track = "" }) {
  const num = String(index).padStart(2, "0");
  const cleanTitle = isCjkLang(lang) ? applyCjkSpacing(title) : String(title || "").trim();
  const prefix =
    track === "finance"
      ? `🟡 <b>[${num}]</b>`
      : track === "ai"
        ? `🔹 <b>${num}</b>`
        : `<b>${num}</b>`;
  return `${prefix}  ${escapeHtml(sourceName)}\n<a href="${url}">${escapeHtml(cleanTitle)}</a>`;
}

/**
 * Full, unmasked VIP headline entry (NO `░░░░` redaction) — clear title + lock badge,
 * linking straight to VIP unlock/reader deep link.
 */
export function formatVipHeadlineItem({ sourceName, title, url, lang = "en", maxLen = 0 }) {
  const cjk = isCjkLang(lang);
  let cleanTitle = cjk ? applyCjkSpacing(title) : String(title || "").trim();
  if (maxLen > 0 && cleanTitle.length > maxLen) {
    cleanTitle = `${cleanTitle.slice(0, maxLen - 1).trim()}…`;
  }
  return `🔒 <b>${escapeHtml(sourceName)}</b> · <a href="${url}">${escapeHtml(cleanTitle)}</a>`;
}

/**
 * Classified redacted teaser line with crisp chevron and neutral gray monospace bar (`<code>░░░░</code>`).
 */
export function formatMaskedTeaserItem({ sourceName, visibleSnippet, url, lang = "en" }) {
  const cleanSnippet = isCjkLang(lang)
    ? applyCjkSpacing(visibleSnippet)
    : String(visibleSnippet || "").trim();
  return `› <b>${escapeHtml(sourceName)}</b> · <a href="${url}">${escapeHtml(cleanSnippet)}…</a> <code>░░░░</code>`;
}

export function parseJsonArray(raw) {
  try {
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function normalizeArticleImageUrl(env, imgUrl) {
  const s = String(imgUrl || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://")) return s;
  const base = String(env?.SITE_BASE_URL || "https://ainewsradar.xyz").replace(/\/+$/, "");
  return `${base}${s.startsWith("/") ? "" : "/"}${s}`;
}

export function parseArticleToolMeta(article, fallbackRank = 1) {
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

export function isFreeSampleItem(article) {
  if (!article) return false;
  const meta = parseArticleToolMeta(article, 1);
  if (article.category === "tools") return meta.rank === 10;
  if (["freebies", "consumer_ai"].includes(article.category)) {
    return meta.total > 0 && meta.rank === meta.total;
  }
  return false;
}

export function isCreditUnlockableCategory(category) {
  return category === "news" || category === "finance";
}

export function parseXArticleMeta(article) {
  const topVideoUrl = String(article?.video_url || "").trim();
  try {
    const parsed = JSON.parse(article?.author || "{}");
    if (parsed && typeof parsed === "object" && (parsed.name || parsed.handle)) {
      const vid = String(parsed.video_url || topVideoUrl || "").trim();
      return {
        name: String(parsed.name || "AI Leader")
          .replace(/\uD835\uDD4F\s*\(Twitter\)/gi, "X")
          .replace(/\uD835\uDD4F/g, "X"),
        handle: String(parsed.handle || ""),
        verified: Boolean(parsed.verified),
        video_url: vid,
        has_video: Boolean(parsed.has_video || vid),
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
    video_url: topVideoUrl,
    has_video: Boolean(topVideoUrl),
    likes: "",
    retweets: "",
    comments: "",
    views: "",
  };
}

export function extractArticlePlayableVideos(article) {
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
