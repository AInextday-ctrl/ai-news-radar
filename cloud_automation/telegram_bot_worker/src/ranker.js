/**
 * Media-authority ranking, same-story event clustering, tail-reverse dispersion,
 * and cross-wave anti-repetition for Telegram real-time & briefing delivery.
 */

import { getSourceAuthorityScore } from "./config.js";

const GENERIC_NEWS_STOPWORDS = new Set([
  "ai",
  "artificial",
  "intelligence",
  "model",
  "models",
  "new",
  "tech",
  "technology",
  "company",
  "companies",
  "firm",
  "firms",
  "startup",
  "startups",
  "report",
  "reports",
  "reportedly",
  "says",
  "said",
  "data",
  "billion",
  "million",
  "first",
  "latest",
  "more",
  "with",
  "from",
  "after",
  "into",
  "over",
  "that",
  "this",
  "will",
  "would",
  "could",
  "about",
  "for",
  "and",
  "the",
  "are",
  "was",
  "were",
  "has",
  "have",
  "its",
  "their",
  "they",
  "on",
  "in",
  "of",
  "to",
  "by",
  "as",
  "at",
  "is",
  "an",
  "up",
  "using",
  "how",
  "why",
  "what",
  "when",
  "than",
  "also",
  "amid",
  "next",
  "year",
  "years",
  "global",
  "industry",
  "users",
]);

const ENTITY_PATTERNS = [
  ["deepseek", /\bdeepseek\b|深度求索/i],
  ["openai", /\bopenai\b|\bchatgpt\b/i],
  ["anthropic", /\banthropic\b|\bclaude\b/i],
  ["gemini", /\bgemini\b/i],
  ["google", /\bgoogle\b|\bdeepmind\b|\balphabet\b|谷歌/i],
  ["nvidia", /\bnvidia\b|英伟达/i],
  ["huawei", /\bhuawei\b|华为/i],
  ["meta", /\bmeta\b|\bllama\b/i],
  ["microsoft", /\bmicrosoft\b|\bcopilot\b|微软/i],
  ["apple", /\bapple\b|\bsiri\b|苹果/i],
  ["softbank", /\bsoftbank\b|软银/i],
  ["tsmc", /\btsmc\b|台积电/i],
  ["smic", /\bsmic\b|中芯/i],
  ["asml", /\basml\b/i],
  ["xai", /\bxai\b|\bgrok\b/i],
  ["mistral", /\bmistral\b/i],
  ["cursor", /\bcursor\b/i],
  ["whatsapp", /\bwhatsapp\b/i],
  ["instagram", /\binstagram\b/i],
  ["facebook", /\bfacebook\b/i],
  ["tiktok", /\btiktok\b|\bbytedance\b|字节/i],
  ["perplexity", /\bperplexity\b/i],
  ["alibaba", /\balibaba\b|\bqwen\b|通义|阿里/i],
  ["kimi", /\bkimi\b|\bmoonshot\b/i],
  ["minimax", /\bminimax\b/i],
  ["stepfun", /\bstepfun\b|阶跃/i],
  ["amazon", /\bamazon\b|\baws\b|亚马逊/i],
  ["tesla", /\btesla\b|特斯拉/i],
  ["intel", /\bintel\b|英特尔/i],
  ["amd", /\bamd\b/i],
  ["broadcom", /\bbroadcom\b/i],
  ["oracle", /\boracle\b/i],
  ["salesforce", /\bsalesforce\b/i],
  ["palantir", /\bpalantir\b/i],
  ["pentagon", /\bpentagon\b|五角大楼/i],
  ["ftc", /\bftc\b/i],
  ["doj", /\bdoj\b|\bjustice department\b/i],
  ["sec", /\bsec\b/i],
  ["sam altman", /\bsam altman\b|\baltman\b|奥特曼/i],
  ["jensen huang", /\bjensen huang\b|黄仁勋/i],
  ["musk", /\bmusk\b|马斯克/i],
  ["trump", /\btrump\b|特朗普/i],
  ["bessent", /\bbessent\b|贝森特/i],
  ["korea", /\bsouth korea\b|韩国/i],
  ["shanghai", /\bshanghai\b|上海/i],
  ["quanta", /\bquanta\b/i],
  ["black box", /\bblack box\b/i],
  ["slip robotics", /\bslip robotics\b/i],
  ["latentworlds", /\blatentworlds\b/i],
  ["ascertain", /\bascertain\b/i],
  ["sindlhauser", /\bsindlhauser\b/i],
  ["h3c", /\bh3c\b|新华三/i],
];

const ACTION_FAMILY_PATTERNS = [
  [
    "RELEASE",
    /\b(?:release[sd]?|launch(?:es|ed|ing)?|upgrade[sd]?|update[sd]?|unveil(?:s|ed|ing)?|debut(?:s|ed|ing)?|ship(?:s|ped|ping)?|rolls?\s+out|v\d+(?:\.\d+)*|gpt-\d|flash|opus|sonnet|astra|r1|r2)\b|发布|推出|升级|上线|更新/i,
  ],
  [
    "FUNDING",
    /\b(?:raises?|raised|raising|funding|seed|series\s+[a-f]|valuation|invest(?:s|ed|ment|ing)?)\b|融资|领投|估值|种子轮|[A-F]轮/i,
  ],
  [
    "OUTAGE",
    /\b(?:outage[sd]?|down|disruption[sd]?|offline|service\s+interruption)\b|中断|宕机|故障|瘫痪/i,
  ],
  [
    "REGULATION",
    /\b(?:sues?|sued|lawsuit|antitrust|probe[sd]?|investigat(?:e|es|ed|ion|ing)|sanction[sd]?|bans?|banned|restrict(?:s|ed|ion|ions)?|audits?|regulator[sy]?|tariffs?|hearing)\b|监管|调查|起诉|反垄断|制裁|禁令|听证会|关税/i,
  ],
  [
    "DEAL",
    /\b(?:acquires?|acquired|acquisition|merger|buyout|deal|contracts?|partner(?:s|ed|ship)?)\b|收购|并购|大单|合同|合作|签约/i,
  ],
  [
    "SECURITY",
    /\b(?:hack(?:s|ed|ing)?|breach(?:es|ed)?|vulnerabilit(?:y|ies)|cracks?|exploits?|cyberattack[sd]?)\b|漏洞|破解|黑客|攻击|泄露/i,
  ],
];

function tokenizeEn(text) {
  const words = String(text || "")
    .toLowerCase()
    .match(/[a-z0-9]{2,}/g);
  const out = new Set();
  if (!words) return out;
  for (let w of words) {
    if (GENERIC_NEWS_STOPWORDS.has(w)) continue;
    if (/^\d{4}$/.test(w)) continue;
    if (w.length > 4 && w.endsWith("ing")) {
      w = w.slice(0, -3);
    } else if (w.length > 3 && w.endsWith("es") && !w.endsWith("ses")) {
      w = w.endsWith("ces") ? w.slice(0, -1) : w.slice(0, -2);
    } else if (w.length > 3 && w.endsWith("s") && !w.endsWith("ss")) {
      w = w.slice(0, -1);
    }
    if (w && !GENERIC_NEWS_STOPWORDS.has(w)) {
      out.add(w);
    }
  }
  return out;
}

function extractZhBigrams(text) {
  const chars = String(text || "").match(/[\u4e00-\u9fa5]/g);
  const out = new Set();
  if (!chars || chars.length < 6) return out;
  for (let i = 0; i < chars.length - 1; i += 1) {
    out.add(chars[i] + chars[i + 1]);
  }
  return out;
}

function countOverlap(setA, setB) {
  if (!setA.size || !setB.size) return 0;
  let count = 0;
  const [small, large] = setA.size <= setB.size ? [setA, setB] : [setB, setA];
  for (const x of small) {
    if (large.has(x)) count += 1;
  }
  return count;
}

export function extractStorySignals(article) {
  const titleEn = String(article?.title_en || article?.title || "").trim();
  const titleZh = String(article?.title_zh || "").trim();
  if (!titleEn && !titleZh) {
    return { empty: true };
  }

  const summaryEn = String(article?.summary_en || article?.summary_zh || "").trim().slice(0, 240);
  const combined = `${titleEn} ${titleZh} ${summaryEn}`;
  const entities = new Set();
  for (const [label, rx] of ENTITY_PATTERNS) {
    if (rx.test(combined)) {
      entities.add(label);
    }
  }

  const actionScope = `${titleEn} ${titleZh} ${summaryEn.slice(0, 200)}`;
  const actions = new Set();
  for (const [fam, rx] of ACTION_FAMILY_PATTERNS) {
    if (rx.test(actionScope)) {
      actions.add(fam);
    }
  }

  const rawTs = article?.published_at ? Date.parse(String(article.published_at)) : NaN;
  const rawCluster = String(article?.event_cluster_id || "").trim();
  const clusterId = rawCluster && !rawCluster.startsWith("singleton_") ? rawCluster : "";
  return {
    empty: false,
    clusterId,
    titleTokens: tokenizeEn(titleEn),
    sumTokens: tokenizeEn(`${titleEn} ${summaryEn}`),
    entities,
    actions,
    zhBigrams: extractZhBigrams(titleZh),
    ts: Number.isFinite(rawTs) ? rawTs : NaN,
  };
}

export function areSameStory(articleA, articleB) {
  const sigA = articleA?.empty !== undefined ? articleA : extractStorySignals(articleA);
  const sigB = articleB?.empty !== undefined ? articleB : extractStorySignals(articleB);

  if (sigA.empty || sigB.empty) return false;
  if (sigA.clusterId && sigB.clusterId && sigA.clusterId === sigB.clusterId) {
    return true;
  }
  if (Number.isFinite(sigA.ts) && Number.isFinite(sigB.ts)) {
    if (Math.abs(sigA.ts - sigB.ts) > 48 * 3600 * 1000) {
      return false;
    }
  }

  const sharedTitle = countOverlap(sigA.titleTokens, sigB.titleTokens);
  if (
    sharedTitle >= 2 &&
    sharedTitle / Math.min(sigA.titleTokens.size, sigB.titleTokens.size) >= 0.35
  ) {
    return true;
  }

  const sharedEntities = countOverlap(sigA.entities, sigB.entities);
  const sharedActions = countOverlap(sigA.actions, sigB.actions);
  if (sharedEntities >= 1 && sharedActions >= 1) {
    return true;
  }

  const sharedSum = countOverlap(sigA.sumTokens, sigB.sumTokens);
  if (
    sharedEntities >= 1 &&
    sharedSum >= 3 &&
    sharedSum / Math.min(sigA.sumTokens.size, sigB.sumTokens.size) >= 0.28
  ) {
    return true;
  }

  const sharedBi = countOverlap(sigA.zhBigrams, sigB.zhBigrams);
  if (
    sharedBi >= 3 &&
    sharedBi / Math.min(sigA.zhBigrams.size, sigB.zhBigrams.size) >= 0.45
  ) {
    return true;
  }

  return false;
}

export function normalizeSourceKey(source = "") {
  const raw = String(source || "").trim().toLowerCase();
  if (!raw) return "unknown";
  if (raw === "wsj" || raw.includes("wall street journal")) return "wall street journal";
  if (raw === "ft" || raw.includes("financial times")) return "financial times";
  if (raw.includes("bloomberg") || raw.includes("彭博")) return "bloomberg";
  if (raw.includes("reuters") || raw.includes("路透")) return "reuters";
  if (raw === "nytimes" || raw.includes("new york times")) return "the new york times";
  if (raw.includes("wired")) return "wired";
  if (raw.includes("barron") || raw.includes("巴伦") || raw.includes("巴倫")) return "barron's";
  if (raw.includes("nikkei") || raw.includes("日经") || raw.includes("日經")) return "nikkei asia";
  if (raw.includes("economist") || raw.includes("经济学人") || raw.includes("經濟學人")) return "the economist";
  if (raw.includes("marketwatch") || raw.includes("市场观察") || raw.includes("市場觀察")) return "marketwatch";
  if (raw.includes("the block")) return "the block";
  if (raw.includes("cnbc")) return "cnbc";
  if (raw.includes("axios")) return "axios";
  if (raw.includes("decoder")) return "the decoder";
  return raw;
}

/**
 * Interleaves unrelated items so identical news sources are NEVER placed adjacent
 * whenever another distinct source is available, while preserving relative recency
 * and balancing representation across outlets (round-robin diversity).
 */
export function interleaveBySource(items = [], { avoidFirstSource = "" } = {}) {
  const list = (Array.isArray(items) ? items : []).filter(Boolean);
  if (list.length <= 1) return [...list];

  const remaining = list.map((item, idx) => ({
    item,
    idx,
    src: normalizeSourceKey(item?.source),
  }));
  const remCounts = new Map();
  for (const entry of remaining) {
    remCounts.set(entry.src, (remCounts.get(entry.src) || 0) + 1);
  }

  const picked = [];
  const usedCounts = new Map();
  let lastSrc = avoidFirstSource ? normalizeSourceKey(avoidFirstSource) : "";

  while (remaining.length) {
    // Check pigeonhole threshold: if any source has >= ceil(remaining.length / 2) items left
    // and isn't blocked by lastSrc, schedule it now so tail collisions never happen.
    let dominantSrc = "";
    let maxRem = 0;
    for (const [src, cnt] of remCounts.entries()) {
      if (cnt > maxRem) {
        maxRem = cnt;
        dominantSrc = src;
      }
    }

    let bestPos = -1;
    if (maxRem * 2 >= remaining.length + 1 && dominantSrc && dominantSrc !== lastSrc) {
      bestPos = remaining.findIndex((e) => e.src === dominantSrc);
    }

    if (bestPos === -1) {
      let bestUsed = Infinity;
      for (let i = 0; i < remaining.length; i += 1) {
        const entry = remaining[i];
        if (entry.src === lastSrc) continue;
        const used = usedCounts.get(entry.src) || 0;
        if (used < bestUsed) {
          bestUsed = used;
          bestPos = i;
          if (used === 0) break;
        }
      }
    }

    if (bestPos === -1) {
      bestPos = 0;
    }

    const [chosen] = remaining.splice(bestPos, 1);
    picked.push(chosen.item);
    usedCounts.set(chosen.src, (usedCounts.get(chosen.src) || 0) + 1);
    const nextRem = (remCounts.get(chosen.src) || 1) - 1;
    if (nextRem <= 0) remCounts.delete(chosen.src);
    else remCounts.set(chosen.src, nextRem);
    lastSrc = chosen.src;
  }

  return picked;
}

function compareWithinCluster(aMeta, bMeta) {
  const aHasQ = aMeta.qualityScore > 0;
  const bHasQ = bMeta.qualityScore > 0;
  if (aHasQ || bHasQ) {
    // Pure journalism quality score leads within same-topic clusters;
    // when within 3 pts (tie band), source authority breaks the tie.
    if (Math.abs(bMeta.qualityScore - aMeta.qualityScore) >= 3) {
      return bMeta.qualityScore - aMeta.qualityScore;
    }
  }
  if (bMeta.authority !== aMeta.authority) {
    return bMeta.authority - aMeta.authority;
  }
  const premDiff = Number(bMeta.article?.is_premium || 0) - Number(aMeta.article?.is_premium || 0);
  if (premDiff !== 0) return premDiff;
  return String(bMeta.article?.published_at || "").localeCompare(String(aMeta.article?.published_at || ""));
}

function compareLeadClusters(aCluster, bCluster) {
  const aLead = aCluster[0];
  const bLead = bCluster[0];
  const premDiff = Number(bLead.article?.is_premium || 0) - Number(aLead.article?.is_premium || 0);
  if (premDiff !== 0) return premDiff;
  // When both leads carry quality scores and differ meaningfully (>= 6 pts), prefer the higher-quality story first.
  if (aLead.qualityScore > 0 && bLead.qualityScore > 0 && Math.abs(bLead.qualityScore - aLead.qualityScore) >= 6) {
    return bLead.qualityScore - aLead.qualityScore;
  }
  // Across DIFFERENT stories, rank by recency first (NOT global source authority) so one outlet never dominates all slots.
  const pubDiff = String(bLead.article?.published_at || "").localeCompare(String(aLead.article?.published_at || ""));
  if (pubDiff !== 0) return pubDiff;
  return bLead.authority - aLead.authority;
}

/**
 * Clusters duplicate/same-event news reports, picks the highest-quality (or highest-authority)
 * report as each cluster's lead headline, enforces optional high-score push gating (`minQualityScore`),
 * and keeps lower-scoring same-topic duplicates out of `primaryLeads` (never deleting them from DB).
 */
export function rankAndDisperseNews(
  articles = [],
  {
    recentlyPushed = [],
    upgradeAuthorityDelta = 12,
    upgradeQualityDelta = 10,
    minQualityScore = 0,
    excludeFollowups = false,
  } = {}
) {
  const valid = (Array.isArray(articles) ? articles : []).filter(
    (a) => a && !a.summary_mismatch_blocked && !a.url_slug_conflict && !Number(a.is_price_stub || 0)
  );
  if (!valid.length) {
    return {
      ordered: [],
      primaryLeads: [],
      followups: [],
      belowThresholdLeads: [],
      suppressedSameTopic: [],
      clusters: [],
    };
  }

  const metaList = valid.map((article) => ({
    article,
    authority: getSourceAuthorityScore(article.source, Boolean(article.is_premium)),
    qualityScore: Number(article?.quality_score || 0) || 0,
    signals: extractStorySignals(article),
  }));

  const recentMeta = (Array.isArray(recentlyPushed) ? recentlyPushed : [])
    .filter(Boolean)
    .map((prev) => ({
      id: prev?.id ? String(prev.id) : "",
      authority: getSourceAuthorityScore(prev?.source, Boolean(prev?.is_premium)),
      qualityScore: Number(prev?.quality_score || 0) || 0,
      signals: extractStorySignals(prev),
    }));

  // Connected-component clustering via areSameStory
  const n = metaList.length;
  const visited = new Array(n).fill(false);
  const clusters = [];

  for (let i = 0; i < n; i += 1) {
    if (visited[i]) continue;
    visited[i] = true;
    const queue = [i];
    const comp = [metaList[i]];
    while (queue.length) {
      const curIdx = queue.shift();
      const curMeta = metaList[curIdx];
      for (let j = 0; j < n; j += 1) {
        if (visited[j]) continue;
        if (areSameStory(curMeta.signals, metaList[j].signals)) {
          visited[j] = true;
          queue.push(j);
          comp.push(metaList[j]);
        }
      }
    }
    comp.sort(compareWithinCluster);
    clusters.push(comp);
  }

  const freshClusters = [];
  const echoClusters = [];

  for (const comp of clusters) {
    const lead = comp[0];
    const leadId = lead.article?.id ? String(lead.article.id) : "";
    let isCoveredRecently = false;
    for (const prev of recentMeta) {
      if (leadId && prev.id && leadId === prev.id) {
        isCoveredRecently = true;
        break;
      }
      if (areSameStory(lead.signals, prev.signals)) {
        const bothScored = lead.qualityScore > 0 && prev.qualityScore > 0;
        const isUpgrade = bothScored
          ? lead.qualityScore >= prev.qualityScore + upgradeQualityDelta
          : lead.authority >= prev.authority + upgradeAuthorityDelta;
        if (!isUpgrade) {
          isCoveredRecently = true;
          break;
        }
      }
    }
    if (isCoveredRecently) {
      echoClusters.push(comp);
    } else {
      freshClusters.push(comp);
    }
  }

  freshClusters.sort(compareLeadClusters);

  // Separate high-score push-eligible topic winners from below-threshold topics
  const qualifiedClusters = [];
  const belowThresholdClusters = [];
  const minThreshold = Number(minQualityScore || 0) || 0;
  for (const comp of freshClusters) {
    const leadScore = comp[0].qualityScore;
    if (minThreshold > 0 && leadScore > 0 && leadScore < minThreshold) {
      belowThresholdClusters.push(comp);
    } else {
      qualifiedClusters.push(comp);
    }
  }

  const premLeadsRaw = qualifiedClusters.filter((c) => Number(c[0].article?.is_premium || 0) === 1).map((c) => c[0].article);
  const stdLeadsRaw = qualifiedClusters.filter((c) => Number(c[0].article?.is_premium || 0) !== 1).map((c) => c[0].article);
  const premLeads = interleaveBySource(premLeadsRaw);
  const lastPremSrc = premLeads.length ? premLeads[premLeads.length - 1]?.source || "" : "";
  const stdLeads = interleaveBySource(stdLeadsRaw, { avoidFirstSource: lastPremSrc });
  const primaryLeads = [...premLeads, ...stdLeads];

  const belowThresholdLeads = interleaveBySource(belowThresholdClusters.map((c) => c[0].article));

  // Secondary outlets covering fresh clusters are dispersed to the tail (or held out of push when excludeFollowups=true)
  const followups = [];
  const suppressedSameTopic = [];
  for (let i = qualifiedClusters.length - 1; i >= 0; i -= 1) {
    const secondaries = qualifiedClusters[i].slice(1);
    for (let k = secondaries.length - 1; k >= 0; k -= 1) {
      followups.push(secondaries[k].article);
      suppressedSameTopic.push(secondaries[k].article);
    }
  }

  if (echoClusters.length) {
    const echoItems = echoClusters.flat().sort((a, b) => a.authority - b.authority);
    for (const item of echoItems) {
      followups.push(item.article);
    }
  }

  return {
    ordered: excludeFollowups ? [...primaryLeads] : [...primaryLeads, ...followups],
    primaryLeads,
    followups,
    belowThresholdLeads,
    suppressedSameTopic,
    clusters: qualifiedClusters.map((c) => c.map((m) => m.article)),
  };
}
