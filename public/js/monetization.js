/**
 * AI News Radar - Photo-First Context-Aware Amazon Associates & Partner Engine (v4.1)
 *
 * Features:
 *   - 289+ curated real AI hardware, digital gadgets, audio/wearables, GPUs,
 *     memory/storage, Macs/PCs, robotics kits, and AI engineering books
 *   - Self-hosted WebP product photography (/images/products/<id>.webp) + Partner SVG artwork
 *   - Differentiated homepage layouts: 6-col photo gallery shelf (mid) +
 *     3-col rich editorial showcase (bottom: ElevenLabs Voice AI + non-overlapping Amazon picks)
 *   - Real-time article tag & keyword relevance scoring (EN + ZH) + page-wide 0 duplicates
 */
(function () {
  'use strict';

  var AMAZON_TAG = 'purrpulse-20';

  function amzDp(asin) {
    return 'https://www.amazon.com/dp/' + encodeURIComponent(asin) + '?tag=' + AMAZON_TAG;
  }

  function amzSearch(query) {
    return 'https://www.amazon.com/s?k=' + encodeURIComponent(query) + '&tag=' + AMAZON_TAG;
  }

  // =========================================================================
  // 1. CURATED AI HARDWARE, EDGE, GEAR & ENGINEERING BOOKS POOL
  // =========================================================================
  var PRODUCT_POOL = [];

  var ELEVENLABS_PARTNER = {
    id: 'elevenlabs-voice',
    category: 'partner',
    isPartnerBanner: true,
    accent: 'indigo',
    url: 'https://try.elevenlabs.io/bwnugci42q5y',
    image: '/images/partners/elevenlabs_banner.svg',
    en: {
      badge: 'VOICE AGENT API',
      source: 'Official Partner',
      name: 'ElevenLabs Frontier Voice AI',
      tagline: 'Industry-leading real-time voice streaming, voice cloning, and multilingual speech synthesis.',
      cta: 'Try Voice AI Free',
      hint: 'Free 10,000 Credits/mo'
    },
    zh: {
      badge: '语音合成 & 声音克隆',
      source: '官方合作伙伴',
      name: 'ElevenLabs 全球领先 AI 语音与合成',
      tagline: '好莱坞级超逼真声音克隆、多语言实时语音合成与流式开发接口，注册送 10,000 免费额度。',
      cta: '免费体验语音 AI',
      hint: '每月免费领 10,000 额度'
    }
  };

  var SPONSOR_CARD = {
    en: {
      id: 'sponsor-direct-en',
      category: 'sponsor',
      iconType: 'spark',
      accent: 'amber',
      isAmazon: false,
      internal: true,
      url: '/contact#sponsor',
      badge: 'FEATURED PARTNER',
      name: 'Promote Your AI Product on AI News Radar',
      tagline: 'Reach frontier AI engineers, builders, and technical decision-makers across our daily intelligence briefings.',
      cta: 'Submit / Sponsor',
      hint: 'Direct Booking'
    },
    zh: {
      id: 'sponsor-direct-zh',
      category: 'sponsor',
      iconType: 'spark',
      accent: 'amber',
      isAmazon: false,
      internal: true,
      url: '/zh/contact#sponsor',
      badge: '品牌直投合作',
      name: '申请 AI 资讯雷达生态推广展位',
      tagline: '每日精准触达一线 AI 工程师、开源开发者与技术决策者，支持工具库置顶与专题合作。',
      cta: '申请合作',
      hint: '官方直投通道'
    }
  };

  // =========================================================================
  // 2. THEME, LANGUAGE & SAFE ESCAPING
  // =========================================================================
  function isZhPage() {
    var path = (window.location && window.location.pathname) || '';
    var lang = (document.documentElement && document.documentElement.lang) || '';
    return path.indexOf('/zh') === 0 || lang.toLowerCase().indexOf('zh') === 0;
  }

  function isDarkPage() {
    var html = document.documentElement;
    return !!(html && html.classList && html.classList.contains('dark'));
  }

  function esc(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  // =========================================================================
  // 3. CONTEXTUAL TAG SCORING & PAGE-WIDE DEDUPLICATION ENGINE
  // =========================================================================
  var usedIds = window.__AINR_USED_REC_IDS || {};
  window.__AINR_USED_REC_IDS = usedIds;

  var WEAK_GENERIC_TAGS = {
    amazon: 1, google: 1, apple: 1, samsung: 1, meta: 1, microsoft: 1,
    ai: 1, tech: 1, news: 1, digital: 1, smart: 1, pro: 1, video: 1,
    audio: 1, mobile: 1, voice: 1, desk: 1, travel: 1, creator: 1,
    gaming: 1, hardware: 1, office: 1, studio: 1, wireless: 1, usb: 1,
    github: 1, 'open source': 1, 'open-source': 1, startup: 1, app: 1,
    api: 1, eval: 1, engineering: 1, workflow: 1, gemini: 1, claude: 1,
    openai: 1, gpt: 1, anthropic: 1, deepseek: 1, llm: 1, llms: 1,
    agent: 1, agents: 1, rag: 1, coding: 1, developer: 1, programming: 1,
    nvidia: 1, mac: 1, linux: 1, windows: 1, python: 1, automation: 1,
    robot: 1, robotics: 1, security: 1, server: 1, cloud: 1, energy: 1,
    assistant: 1, wearable: 1, glasses: 1, laptop: 1, workstation: 1,
    model: 1, models: 1, inference: 1, training: 1,
    '智能': 1, '数码': 1, '科技': 1, '办公': 1, 'ai硬件': 1
  };

  function hashPath(str) {
    var h = 0;
    for (var i = 0; i < str.length; i++) {
      h = ((h << 5) - h + str.charCodeAt(i)) | 0;
    }
    return Math.abs(h);
  }

  function collectPageSignals() {
    var tagsMeta = document.querySelector('meta[name="ainr-tags"]');
    var descMeta = document.querySelector('meta[name="description"]');
    var h1El = document.querySelector('h1');
    var bodyParas = document.querySelectorAll('.article-body p, .article-body h2, .article-body h3');
    var bodyText = '';
    for (var i = 0; i < Math.min(16, bodyParas.length) && bodyText.length < 3000; i++) {
      bodyText += ' ' + (bodyParas[i].textContent || '');
    }
    return {
      tags: ((tagsMeta && tagsMeta.getAttribute('content')) || '').toLowerCase(),
      title: ((document.title || '') + ' ' + ((h1El && h1El.textContent) || '')).toLowerCase(),
      desc: ((descMeta && descMeta.getAttribute('content')) || '').toLowerCase(),
      body: bodyText.toLowerCase()
    };
  }

  function containsTag(haystack, tag) {
    if (!haystack || !tag) return false;
    // Direct substring only for CJK tokens; strict word boundary for all ASCII tokens
    if (/[\u4e00-\u9fff]/.test(tag)) {
      return haystack.indexOf(tag) !== -1;
    }
    var re = new RegExp('(^|[^a-z0-9])' + tag.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '($|[^a-z0-9])');
    return re.test(haystack);
  }

  function scoreProduct(prod, signals, seed) {
    var score = 0;
    var tags = prod.tags || [];
    var seenTag = {};
    for (var i = 0; i < tags.length; i++) {
      var t = String(tags[i] || '').trim().toLowerCase();
      if (!t || seenTag[t]) continue;
      seenTag[t] = 1;
      var w = WEAK_GENERIC_TAGS[t] ? 0.25 : 1.0;
      if (containsTag(signals.tags, t)) score += 12 * w;
      if (containsTag(signals.title, t)) score += 9 * w;
      if (containsTag(signals.desc, t)) score += 4 * w;
      if (containsTag(signals.body, t)) score += 2 * w;
    }
    var tie = (hashPath(prod.id + ':' + seed) % 100) / 1000.0;
    return score + tie;
  }

  function pickRelevantProducts(count, opts) {
    opts = opts || {};
    var signals = collectPageSignals();
    var seed = (window.location && window.location.pathname) || '/';
    var scored = [];

    for (var i = 0; i < PRODUCT_POOL.length; i++) {
      var prod = PRODUCT_POOL[i];
      if (usedIds[prod.id]) continue;
      if (!prod.image) continue;
      if (opts.filterCategory && prod.category !== opts.filterCategory) continue;
      var sc = scoreProduct(prod, signals, seed);
      if (opts.minScore && sc < opts.minScore) continue;
      scored.push({ item: prod, score: sc });
    }

    scored.sort(function (a, b) { return b.score - a.score; });

    var picked = [];
    var usedCategories = {};
    var relFloor = typeof opts.relevantThreshold === 'number' ? opts.relevantThreshold : 1.5;

    // 1. Prioritize category diversity ONLY among genuinely relevant matches (>= relFloor)
    if (opts.diverseCategories) {
      for (var j = 0; j < scored.length && picked.length < count; j++) {
        if (scored[j].score < relFloor) break;
        var cand = scored[j].item;
        if (!usedCategories[cand.category]) {
          picked.push(cand);
          usedCategories[cand.category] = true;
          usedIds[cand.id] = true;
        }
      }
    }

    // 2. Fill remaining slots with next highest-scoring relevant items before falling back
    for (var k = 0; k < scored.length && picked.length < count; k++) {
      if (scored[k].score < relFloor && opts.allowWeakFallback === false) break;
      if (scored[k].score < relFloor) break;
      var c2 = scored[k].item;
      if (!usedIds[c2.id]) {
        picked.push(c2);
        usedIds[c2.id] = true;
      }
    }

    // 3. Fallback to general showcase items only when allowed (e.g., homepage strips)
    if (opts.allowWeakFallback !== false) {
      for (var m = 0; m < scored.length && picked.length < count; m++) {
        var c3 = scored[m].item;
        if (!usedIds[c3.id]) {
          picked.push(c3);
          usedIds[c3.id] = true;
        }
      }
    }

    return picked;
  }

  // =========================================================================
  // 4. PHOTO-FIRST VISUAL GALLERY & IN-ARTICLE SPOTLIGHT RENDERERS
  // =========================================================================
  function injectStylesOnce() {
    if (document.getElementById('ainr-monetization-css')) return;
    var style = document.createElement('style');
    style.id = 'ainr-monetization-css';
    style.textContent = [
      '[data-ad-slot][data-ad-mounted="1"]{min-height:0!important;}',
      '.ainr-slot{box-sizing:border-box;width:100%;font-family:Inter,system-ui,-apple-system,sans-serif;}',
      '.ainr-showcase{border-radius:18px;padding:15px 18px;transition:background .25s ease,border-color .25s ease,box-shadow .25s ease;}',
      '.ainr-theme-light .ainr-showcase{background:hsla(0,0%,100%,0.88);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid rgba(226,232,240,0.92);box-shadow:0 4px 20px -4px rgba(15,23,42,0.05);}',
      '.ainr-theme-dark .ainr-showcase{background:rgba(13,19,34,0.82);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid hsla(0,0%,100%,0.08);box-shadow:0 10px 30px -10px rgba(0,0,0,0.55);}',

      '.ainr-meta-bar{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:13px;}',
      '.ainr-heading{display:inline-flex;align-items:center;gap:7px;font-size:12.5px;font-weight:700;letter-spacing:.01em;}',
      '.ainr-theme-light .ainr-heading{color:#334155;}',
      '.ainr-theme-dark .ainr-heading{color:#e2e8f0;}',
      '.ainr-dot{width:6px;height:6px;border-radius:999px;background:#6366f1;box-shadow:0 0 0 3px rgba(99,102,241,0.16);flex-shrink:0;}',
      '.ainr-theme-dark .ainr-dot{background:#818cf8;box-shadow:0 0 8px rgba(129,140,248,0.65);}',

      // Bottom & Home Multi-Card Photo Grid
      '.ainr-grid-6{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;}',
      '.ainr-grid-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;}',
      '.ainr-grid-2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;}',

      '.ainr-pcard{position:relative;display:flex;flex-direction:column;padding:0;border-radius:15px;text-decoration:none;min-width:0;overflow:hidden;transition:transform .22s cubic-bezier(0.16,1,0.3,1),border-color .22s ease,box-shadow .22s ease,background .22s ease;}',
      '.ainr-pcard:hover{transform:translateY(-2px);}',
      '.ainr-theme-light .ainr-pcard{background:#ffffff;border:1px solid rgba(226,232,240,0.92);color:#0f172a;box-shadow:0 2px 8px rgba(15,23,42,0.04);}',
      '.ainr-theme-light .ainr-pcard:hover{border-color:#6366f1;box-shadow:0 14px 28px -10px rgba(99,102,241,0.18),0 4px 10px -2px rgba(0,0,0,0.04);}',
      '.ainr-theme-dark .ainr-pcard{background:rgba(13,19,34,0.96);border:1px solid hsla(0,0%,100%,0.08);color:#f1f5f9;box-shadow:0 6px 18px -6px rgba(0,0,0,0.52);}',
      '.ainr-theme-dark .ainr-pcard:hover{border-color:rgba(129,140,248,0.55);box-shadow:0 14px 28px -8px rgba(0,0,0,0.68),0 0 22px -6px rgba(99,102,241,0.24);}',

      '.ainr-photo-wrap{position:relative;width:100%;aspect-ratio:4/3;display:flex;align-items:center;justify-content:center;padding:12px 14px;overflow:hidden;box-sizing:border-box;transition:background .25s ease;}',
      '.ainr-grid-3 .ainr-photo-wrap,.ainr-grid-2 .ainr-photo-wrap{aspect-ratio:16/10;padding:12px 18px;}',
      '.ainr-theme-light .ainr-photo-wrap,.ainr-theme-light .ainr-spot-imgwrap,.ainr-theme-light .ainr-bhero-stage{background:radial-gradient(circle at 50% 42%,#f8fafc 0%,#eef2f6 76%,#e4eaf2 100%);box-shadow:inset 0 -8px 14px -10px rgba(15,23,42,0.12);}',
      '.ainr-theme-dark .ainr-photo-wrap,.ainr-theme-dark .ainr-spot-imgwrap,.ainr-theme-dark .ainr-bhero-stage{background:radial-gradient(circle at 50% 42%,#c5d0de 0%,#aebbd0 70%,#99a8be 100%);box-shadow:inset 0 -14px 20px -12px rgba(13,19,34,0.38),inset 0 0 18px rgba(13,19,34,0.14);}',

      '.ainr-photo{max-width:100%;max-height:100%;width:auto;height:auto;object-fit:contain;display:block;border-radius:5px;mix-blend-mode:multiply;transition:transform .32s cubic-bezier(0.16,1,0.3,1);}',
      '.ainr-photo-book{mix-blend-mode:normal;border-radius:4px;box-shadow:0 8px 18px rgba(15,23,42,0.32);}',
      '.ainr-theme-dark .ainr-photo-book{filter:brightness(0.93) contrast(1.03);}',
      '.ainr-pcard:hover .ainr-photo,.ainr-spot:hover .ainr-photo,.ainr-bcard:hover .ainr-photo{transform:scale(1.06);}',

      '.ainr-pbody{display:flex;flex-direction:column;flex:1;padding:10px 12px 11px;}',
      '.ainr-pname{margin:0;font-size:12.5px;font-weight:600;line-height:1.38;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.76em;letter-spacing:-0.005em;}',
      '.ainr-pfoot{margin-top:8px;padding:7px 0 0;display:flex;align-items:center;justify-content:space-between;gap:6px;}',
      '.ainr-theme-light .ainr-pfoot,.ainr-theme-light .ainr-bfoot{border-top:1px solid rgba(148,163,184,0.18);}',
      '.ainr-theme-dark .ainr-pfoot,.ainr-theme-dark .ainr-bfoot{border-top:1px solid hsla(0,0%,100%,0.07);}',
      '.ainr-store{font-size:10.5px;font-weight:600;opacity:0.55;letter-spacing:.01em;}',
      '.ainr-go{font-size:11px;font-weight:650;white-space:nowrap;transition:transform .18s ease;}',
      '.ainr-theme-light .ainr-go{color:#4f46e5;}',
      '.ainr-theme-dark .ainr-go{color:#818cf8;}',
      '.ainr-pcard:hover .ainr-go{transform:translateX(2px);}',

      // Homepage Bottom 3-Column Rich Editorial Showcase (Unified ElevenLabs + Amazon Gear Cards)
      '.ainr-bgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;}',
      '.ainr-bcard{position:relative;display:flex;flex-direction:column;padding:0;border-radius:16px;text-decoration:none;min-width:0;overflow:hidden;transition:transform .22s cubic-bezier(0.16,1,0.3,1),border-color .22s ease,box-shadow .22s ease,background .22s ease;}',
      '.ainr-bcard:hover{transform:translateY(-2.5px);}',
      '.ainr-theme-light .ainr-bcard{background:#ffffff;border:1px solid rgba(203,213,225,0.9);color:#0f172a;box-shadow:0 4px 16px -6px rgba(15,23,42,0.06);}',
      '.ainr-theme-light .ainr-bcard:hover{border-color:#6366f1;box-shadow:0 16px 32px -12px rgba(79,70,229,0.2),0 4px 10px -2px rgba(0,0,0,0.04);}',
      '.ainr-theme-dark .ainr-bcard{background:linear-gradient(180deg,rgba(15,23,42,0.95) 0%,rgba(11,17,31,0.98) 100%);border:1px solid hsla(0,0%,100%,0.09);color:#f1f5f9;box-shadow:0 10px 26px -10px rgba(0,0,0,0.58);}',
      '.ainr-theme-dark .ainr-bcard:hover{border-color:rgba(129,140,248,0.55);box-shadow:0 18px 36px -10px rgba(0,0,0,0.72),0 0 24px -6px rgba(99,102,241,0.26);}',
      '.ainr-bhero{position:relative;width:100%;aspect-ratio:16/9;overflow:hidden;box-sizing:border-box;display:flex;align-items:center;justify-content:center;transition:background .25s ease;}',
      '.ainr-bhero-partner{padding:0;background:#0b0f19;}',
      '.ainr-theme-light .ainr-bhero-partner{border-bottom:1px solid rgba(15,23,42,0.08);}',
      '.ainr-bhero-partner img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .36s cubic-bezier(0.16,1,0.3,1);}',
      '.ainr-bcard:hover .ainr-bhero-partner img{transform:scale(1.04);}',
      '.ainr-bhero-stage{padding:16px 22px;}',
      '.ainr-bbody{display:flex;flex-direction:column;flex:1;padding:14px 16px 16px;}',
      '.ainr-bpill-row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:7px;}',
      '.ainr-bpill{display:inline-flex;align-items:center;gap:4px;font-size:10px;font-weight:800;padding:2px 8.5px;border-radius:999px;letter-spacing:.04em;text-transform:uppercase;line-height:1.35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:70%;}',
      '.ainr-theme-light .ainr-bpill-indigo{background:rgba(79,70,229,0.09);color:#4338ca;border:1px solid rgba(79,70,229,0.22);}',
      '.ainr-theme-dark .ainr-bpill-indigo{background:rgba(99,102,241,0.18);color:#a5b4fc;border:1px solid rgba(129,140,248,0.32);}',
      '.ainr-theme-light .ainr-bpill-sky{background:rgba(2,132,199,0.09);color:#0369a1;border:1px solid rgba(2,132,199,0.22);}',
      '.ainr-theme-dark .ainr-bpill-sky{background:rgba(14,165,233,0.16);color:#7dd3fc;border:1px solid rgba(56,189,248,0.3);}',
      '.ainr-theme-light .ainr-bpill-emerald{background:rgba(5,150,105,0.09);color:#047857;border:1px solid rgba(5,150,105,0.22);}',
      '.ainr-theme-dark .ainr-bpill-emerald{background:rgba(16,185,129,0.16);color:#6ee7b7;border:1px solid rgba(52,211,153,0.3);}',
      '.ainr-theme-light .ainr-bpill-violet{background:rgba(124,58,237,0.09);color:#6d28d9;border:1px solid rgba(124,58,237,0.22);}',
      '.ainr-theme-dark .ainr-bpill-violet{background:rgba(139,92,246,0.18);color:#c4b5fd;border:1px solid rgba(167,139,250,0.32);}',
      '.ainr-theme-light .ainr-bpill-amber{background:rgba(217,119,6,0.09);color:#b45309;border:1px solid rgba(217,119,6,0.22);}',
      '.ainr-theme-dark .ainr-bpill-amber{background:rgba(245,158,11,0.16);color:#fcd34d;border:1px solid rgba(251,191,36,0.3);}',
      '.ainr-theme-light .ainr-bpill-rose{background:rgba(225,29,72,0.09);color:#be123c;border:1px solid rgba(225,29,72,0.22);}',
      '.ainr-theme-dark .ainr-bpill-rose{background:rgba(244,63,94,0.16);color:#fda4af;border:1px solid rgba(251,113,133,0.3);}',
      '.ainr-bsrc{font-size:11px;font-weight:650;opacity:0.6;white-space:nowrap;flex-shrink:0;}',
      '.ainr-btitle{margin:0;font-size:15px;font-weight:750;line-height:1.38;letter-spacing:-0.01em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.76em;}',
      '.ainr-bdesc{margin:6px 0 0;font-size:12.5px;line-height:1.5;opacity:0.78;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;flex:1;min-height:3em;}',
      '.ainr-bfoot{margin-top:12px;padding-top:11px;display:flex;align-items:center;justify-content:space-between;gap:10px;}',
      '.ainr-bhint{font-size:11px;font-weight:600;opacity:0.66;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ainr-bcta{display:inline-flex;align-items:center;gap:4px;padding:6px 13px;border-radius:9px;font-size:11.5px;font-weight:700;white-space:nowrap;flex-shrink:0;transition:background .18s ease,color .18s ease,border-color .18s ease,transform .18s ease;}',
      '.ainr-theme-light .ainr-bcta{background:#4f46e5;color:#ffffff;box-shadow:0 2px 8px rgba(79,70,229,0.22);}',
      '.ainr-theme-light .ainr-bcard:hover .ainr-bcta{background:#4338ca;}',
      '.ainr-theme-dark .ainr-bcta{background:rgba(99,102,241,0.22);color:#e0e7ff;border:1px solid rgba(129,140,248,0.4);}',
      '.ainr-theme-dark .ainr-bcard:hover .ainr-bcta{background:#6366f1;color:#ffffff;border-color:#818cf8;}',

      // In-Article Distinct Editorial Horizontal Spotlight Card (Edge-to-Edge Studio Split)
      '.ainr-spot{display:flex;align-items:stretch;padding:0;border-radius:16px;text-decoration:none;overflow:hidden;transition:transform .22s cubic-bezier(0.16,1,0.3,1),border-color .22s ease,box-shadow .22s ease,background .22s ease;}',
      '.ainr-spot:hover{transform:translateY(-1.5px);}',
      '.ainr-theme-light .ainr-spot{background:#ffffff;border:1px solid rgba(203,213,225,0.88);border-left:3px solid #6366f1;color:#0f172a;box-shadow:0 6px 20px -10px rgba(15,23,42,0.1);}',
      '.ainr-theme-light .ainr-spot:hover{border-color:rgba(99,102,241,0.55);border-left-color:#4f46e5;box-shadow:0 12px 26px -12px rgba(79,70,229,0.22);}',
      '.ainr-theme-dark .ainr-spot{background:linear-gradient(135deg,rgba(13,19,34,0.96) 0%,rgba(22,31,53,0.9) 100%);border:1px solid hsla(0,0%,100%,0.09);border-left:3px solid #818cf8;color:#f1f5f9;box-shadow:0 10px 28px -10px rgba(0,0,0,0.6);}',
      '.ainr-theme-dark .ainr-spot:hover{border-color:rgba(129,140,248,0.55);box-shadow:0 14px 32px -10px rgba(0,0,0,0.7),0 0 20px -6px rgba(99,102,241,0.24);}',

      '.ainr-spot-imgwrap{width:162px;min-height:118px;flex-shrink:0;padding:12px 16px;display:flex;align-items:center;justify-content:center;overflow:hidden;box-sizing:border-box;}',
      '.ainr-spot-body{min-width:0;flex:1;padding:14px 18px;display:flex;flex-direction:column;justify-content:center;}',
      '.ainr-spot-top{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;}',
      '.ainr-spot-eyebrow{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:700;letter-spacing:.02em;opacity:0.82;}',
      '.ainr-spot-title{margin:5px 0 0;font-size:15px;font-weight:750;line-height:1.38;letter-spacing:-0.01em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}',
      '.ainr-spot-desc{margin:4px 0 0;font-size:12px;line-height:1.45;opacity:0.74;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden;}',
      '.ainr-spot-foot{margin-top:10px;display:flex;align-items:center;justify-content:space-between;gap:10px;}',
      '.ainr-spot-pill{display:inline-flex;align-items:center;gap:4px;padding:5px 13px;border-radius:999px;font-size:11.5px;font-weight:650;white-space:nowrap;transition:background .18s ease,color .18s ease;}',
      '.ainr-theme-light .ainr-spot-pill{background:rgba(79,70,229,0.08);color:#4f46e5;}',
      '.ainr-theme-light .ainr-spot:hover .ainr-spot-pill{background:#4f46e5;color:#ffffff;}',
      '.ainr-theme-dark .ainr-spot-pill{background:rgba(129,140,248,0.16);color:#a5b4fc;}',
      '.ainr-theme-dark .ainr-spot:hover .ainr-spot-pill{background:#6366f1;color:#ffffff;}',

      '@media (max-width:1279px){.ainr-grid-6{grid-template-columns:repeat(3,minmax(0,1fr));}}',
      '@media (max-width:1023px){.ainr-bgrid{grid-template-columns:1fr;gap:14px;}}',
      '@media (max-width:639px){',
        '.ainr-showcase{padding:13px 12px;border-radius:14px;}',
        '.ainr-grid-6{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;}',
        '.ainr-grid-3,.ainr-grid-2{grid-template-columns:1fr;gap:10px;}',
        '.ainr-grid-3 .ainr-pcard,.ainr-grid-2 .ainr-pcard{flex-direction:row;align-items:stretch;}',
        '.ainr-grid-3 .ainr-photo-wrap,.ainr-grid-2 .ainr-photo-wrap{width:112px;min-height:88px;aspect-ratio:4/3;flex-shrink:0;padding:8px 10px;}',
        '.ainr-grid-3 .ainr-pbody,.ainr-grid-2 .ainr-pbody{padding:10px 12px;justify-content:space-between;}',
        '.ainr-grid-3 .ainr-pfoot,.ainr-grid-2 .ainr-pfoot{margin-top:6px;padding-top:6px;}',
        '.ainr-pcard{border-radius:12px;}',
        '.ainr-photo-wrap{padding:10px;}',
        '.ainr-pbody{padding:8px 10px 9px;}',
        '.ainr-pname{font-size:12px;}',
        '.ainr-bcard{border-radius:14px;}',
        '.ainr-bbody{padding:12px 13px 13px;}',
        '.ainr-btitle{font-size:14px;}',
        '.ainr-bdesc{font-size:12px;}',
        '.ainr-spot{border-radius:14px;}',
        '.ainr-spot-imgwrap{width:108px;min-height:96px;padding:8px;}',
        '.ainr-spot-body{padding:11px 12px;}',
        '.ainr-spot-title{font-size:13.5px;}',
        '.ainr-spot-desc{-webkit-line-clamp:2;}',
        '.ainr-spot-foot{margin-top:7px;}',
        '.ainr-spot-pill{padding:4px 10px;font-size:11px;}',
      '}'
    ].join('');
    document.head.appendChild(style);
  }

  function getThemeClass(el) {
    if (el && el.getAttribute('data-ad-theme') === 'dark') return 'ainr-theme-dark';
    if (el && el.getAttribute('data-ad-theme') === 'light') return 'ainr-theme-light';
    return isDarkPage() ? 'ainr-theme-dark' : 'ainr-theme-light';
  }

  function linkAttrs(item) {
    if (item.internal) {
      return 'href="' + esc(item.url) + '"';
    }
    return 'href="' + esc(item.url) + '" target="_blank" rel="sponsored noopener noreferrer"';
  }

  function localizeItem(raw, lang) {
    if (raw.en && raw.zh) {
      var copy = lang === 'zh' ? raw.zh : raw.en;
      return {
        id: raw.id,
        category: raw.category,
        image: raw.image,
        internal: raw.internal,
        url: raw.url,
        name: copy.name
      };
    }
    return raw;
  }

  var PHOTO_VER = 'v5-f02c97f3';

  function photoUrl(p) {
    var base = p.image || ('/images/products/' + p.id + '.webp');
    return base + (base.indexOf('?') === -1 ? '?v=' + PHOTO_VER : '&v=' + PHOTO_VER);
  }

  function renderPhotoCard(raw, lang) {
    var p = localizeItem(raw, lang);
    var goLabel = lang === 'zh' ? '去看看 →' : 'View →';
    var imgSrc = photoUrl(p);
    var imgCls = p.category === 'book' ? 'ainr-photo ainr-photo-book' : 'ainr-photo';
    return (
      '<a class="ainr-pcard" ' + linkAttrs(p) + ' title="' + esc(p.name) + '">' +
        '<div class="ainr-photo-wrap">' +
          '<img class="' + imgCls + '" src="' + esc(imgSrc) + '" alt="' + esc(p.name) + '" decoding="async" onerror="var c=this.closest(\'a\');if(c)c.style.display=\'none\';">' +
        '</div>' +
        '<div class="ainr-pbody">' +
          '<h4 class="ainr-pname">' + esc(p.name) + '</h4>' +
          '<div class="ainr-pfoot">' +
            '<span class="ainr-store">Amazon</span>' +
            '<span class="ainr-go">' + goLabel + '</span>' +
          '</div>' +
        '</div>' +
      '</a>'
    );
  }

  function renderSpotlightCard(raw, lang) {
    var p = localizeRichItem(raw, lang);
    var eyebrow = lang === 'zh' ? '亚马逊好物精选' : 'Amazon Pick';
    var ctaLabel = lang === 'zh' ? '前往亚马逊查看 →' : 'View on Amazon →';
    var accentCls = 'ainr-bpill-' + (p.accent || 'indigo');
    var imgSrc = photoUrl(p);
    var imgCls = p.category === 'book' ? 'ainr-photo ainr-photo-book' : 'ainr-photo';
    return (
      '<a class="ainr-spot" ' + linkAttrs(p) + ' title="' + esc(p.name) + '">' +
        '<div class="ainr-spot-imgwrap">' +
          '<img class="' + imgCls + '" src="' + esc(imgSrc) + '" alt="' + esc(p.name) + '" decoding="async" onerror="var c=this.closest(\'a\');if(c)c.style.display=\'none\';">' +
        '</div>' +
        '<div class="ainr-spot-body">' +
          '<div class="ainr-spot-top">' +
            '<span class="ainr-spot-eyebrow"><span class="ainr-dot"></span><span>' + esc(eyebrow) + '</span></span>' +
            (p.badge ? '<span class="ainr-bpill ' + accentCls + '">' + esc(p.badge) + '</span>' : '') +
          '</div>' +
          '<h4 class="ainr-spot-title">' + esc(p.name) + '</h4>' +
          (p.tagline ? '<p class="ainr-spot-desc">' + esc(p.tagline) + '</p>' : '') +
          '<div class="ainr-spot-foot">' +
            '<span class="ainr-store">Amazon</span>' +
            '<span class="ainr-spot-pill">' + ctaLabel + '</span>' +
          '</div>' +
        '</div>' +
      '</a>'
    );
  }

  function localizeRichItem(raw, lang) {
    var copy = (raw.en && raw.zh) ? (lang === 'zh' ? raw.zh : raw.en) : raw;
    return {
      id: raw.id,
      category: raw.category,
      accent: raw.accent || 'indigo',
      isPartnerBanner: !!raw.isPartnerBanner,
      image: raw.image,
      internal: raw.internal,
      url: raw.url,
      badge: copy.badge || '',
      source: copy.source || 'Amazon',
      name: copy.name || '',
      tagline: copy.tagline || '',
      cta: copy.cta || (lang === 'zh' ? '去看看' : 'View'),
      hint: copy.hint || (lang === 'zh' ? '查看实时报价' : 'Check Live Price')
    };
  }

  function renderRichBottomCard(raw, lang) {
    var p = localizeRichItem(raw, lang);
    var accentCls = 'ainr-bpill-' + (p.accent || 'indigo');
    var heroHtml;
    if (p.isPartnerBanner) {
      heroHtml =
        '<div class="ainr-bhero ainr-bhero-partner">' +
          '<img src="' + esc(p.image) + '" alt="' + esc(p.name) + '" loading="lazy" decoding="async">' +
        '</div>';
    } else {
      var imgSrc = photoUrl(p);
      var imgCls = p.category === 'book' ? 'ainr-photo ainr-photo-book' : 'ainr-photo';
      heroHtml =
        '<div class="ainr-bhero ainr-bhero-stage">' +
          '<img class="' + imgCls + '" src="' + esc(imgSrc) + '" alt="' + esc(p.name) + '" loading="lazy" decoding="async" onerror="var c=this.closest(\'a\');if(c)c.style.display=\'none\';">' +
        '</div>';
    }
    return (
      '<a class="ainr-bcard" ' + linkAttrs(p) + ' title="' + esc(p.name) + '">' +
        heroHtml +
        '<div class="ainr-bbody">' +
          '<div class="ainr-bpill-row">' +
            '<span class="ainr-bpill ' + accentCls + '">✦ ' + esc(p.badge) + '</span>' +
            '<span class="ainr-bsrc">' + esc(p.source) + '</span>' +
          '</div>' +
          '<h4 class="ainr-btitle">' + esc(p.name) + '</h4>' +
          '<p class="ainr-bdesc">' + esc(p.tagline) + '</p>' +
          '<div class="ainr-bfoot">' +
            '<span class="ainr-bhint">' + esc(p.hint) + '</span>' +
            '<span class="ainr-bcta">' + esc(p.cta) + ' →</span>' +
          '</div>' +
        '</div>' +
      '</a>'
    );
  }

  function renderMetaBar(lang, labelEn, labelZh) {
    var leftText = lang === 'zh' ? labelZh : labelEn;
    return (
      '<div class="ainr-meta-bar">' +
        '<span class="ainr-heading"><span class="ainr-dot"></span><span>' + esc(leftText) + '</span></span>' +
      '</div>'
    );
  }

  // =========================================================================
  // 5. SLOT ROUTER & LAZY-LOAD OBSERVER
  // =========================================================================
  var _poolLoaded = false;
  var _poolPromise = null;

  function loadProductPool() {
    if (_poolLoaded || (Array.isArray(PRODUCT_POOL) && PRODUCT_POOL.length > 0)) {
      _poolLoaded = true;
      return Promise.resolve(PRODUCT_POOL);
    }
    if (_poolPromise) return _poolPromise;
    _poolPromise = fetch('/data/affiliate_products.json?v=48-f02c97f3', { cache: 'default' })
      .then(function (res) { return res.ok ? res.json() : []; })
      .then(function (items) {
        if (Array.isArray(items) && items.length) {
          PRODUCT_POOL = items;
        }
        _poolLoaded = true;
        return PRODUCT_POOL;
      })
      .catch(function () {
        _poolLoaded = true;
        return PRODUCT_POOL;
      });
    return _poolPromise;
  }

  function mountSlot(el) {
    if (!el || el.getAttribute('data-ad-mounted') === '1' || el.getAttribute('data-ad-pending') === '1') return;
    if (!_poolLoaded && (!Array.isArray(PRODUCT_POOL) || !PRODUCT_POOL.length)) {
      el.setAttribute('data-ad-pending', '1');
      loadProductPool().then(function () {
        el.removeAttribute('data-ad-pending');
        mountSlotInner(el);
      });
      return;
    }
    mountSlotInner(el);
  }

  function mountSlotInner(el) {
    if (!el || el.getAttribute('data-ad-mounted') === '1') return;
    el.setAttribute('data-ad-mounted', '1');

    var slotType = el.getAttribute('data-ad-slot') || 'article-native';
    var lang = isZhPage() ? 'zh' : 'en';
    var items;

    if (slotType === 'home-mid-leaderboard') {
      items = pickRelevantProducts(6, { diverseCategories: true });
      if (!items.length) return;
      el.innerHTML =
        '<div class="ainr-slot ' + getThemeClass(el) + '">' +
          '<div class="ainr-showcase">' +
            renderMetaBar(lang, 'AMAZON PICKS', '亚马逊好物精选') +
            '<div class="ainr-grid-6">' +
              items.map(function (it) { return renderPhotoCard(it, lang); }).join('') +
            '</div>' +
          '</div>' +
        '</div>';
      return;
    }

    if (slotType === 'home-bottom-native') {
      items = pickRelevantProducts(2, { diverseCategories: true });
      var showcaseCards = [ELEVENLABS_PARTNER].concat(items);
      el.innerHTML =
        '<div class="ainr-slot ' + getThemeClass(el) + '">' +
          '<div class="ainr-showcase">' +
            renderMetaBar(lang, 'FEATURED AI ECOSYSTEM & GEAR PICKS', '精选 AI 生态伙伴与硬件好物') +
            '<div class="ainr-bgrid">' +
              showcaseCards.map(function (it) { return renderRichBottomCard(it, lang); }).join('') +
            '</div>' +
          '</div>' +
        '</div>';
      return;
    }

    if (slotType === 'article-bottom' || slotType === 'tool-native') {
      items = pickRelevantProducts(3, {
        diverseCategories: true,
        minScore: slotType === 'tool-native' ? 1.5 : 8.0,
        allowWeakFallback: slotType === 'tool-native'
      });
      el.style.minHeight = '0';
      if (!items.length) {
        el.style.display = 'none';
        return;
      }
      if (items.length === 1) {
        el.innerHTML =
          '<div class="ainr-slot ' + getThemeClass(el) + '">' +
            '<div class="ainr-showcase">' +
              renderMetaBar(lang, 'RELEVANT AMAZON PICK', '相关好物推荐') +
              renderSpotlightCard(items[0], lang) +
            '</div>' +
          '</div>';
        return;
      }
      var gridCls = items.length === 2 ? 'ainr-grid-2' : 'ainr-grid-3';
      el.innerHTML =
        '<div class="ainr-slot ' + getThemeClass(el) + '">' +
          '<div class="ainr-showcase">' +
            renderMetaBar(lang, 'RELEVANT AMAZON PICKS', '相关好物推荐') +
            '<div class="' + gridCls + '">' +
              items.map(function (it) { return renderPhotoCard(it, lang); }).join('') +
            '</div>' +
          '</div>' +
        '</div>';
      return;
    }

    if (slotType === 'gateway-card' || slotType === 'mobile-feed-native') {
      items = pickRelevantProducts(2, { diverseCategories: true });
      if (!items.length) return;
      el.innerHTML =
        '<div class="ainr-slot ' + (slotType === 'gateway-card' ? 'ainr-theme-dark' : getThemeClass(el)) + '">' +
          '<div class="ainr-showcase">' +
            renderMetaBar(lang, 'AMAZON PICKS', '亚马逊好物精选') +
            '<div class="ainr-grid-2">' +
              items.map(function (it) { return renderPhotoCard(it, lang); }).join('') +
            '</div>' +
          '</div>' +
        '</div>';
      return;
    }

    // Default: article-native / daily-native -> 1 single horizontal editorial spotlight ONLY on long-form (> 10 paragraphs) & strong relevance
    var articleParas = document.querySelectorAll('.article-body p');
    if (articleParas.length <= 10) {
      el.style.display = 'none';
      el.style.minHeight = '0';
      return;
    }
    items = pickRelevantProducts(1, { minScore: 14, allowWeakFallback: false });
    if (!items.length) {
      el.style.display = 'none';
      el.style.minHeight = '0';
      return;
    }
    el.style.minHeight = '0';
    el.innerHTML =
      '<div class="ainr-slot ' + getThemeClass(el) + '">' +
        renderSpotlightCard(items[0], lang) +
      '</div>';
  }

  function observeThemeChanges() {
    if (typeof window !== 'undefined' && window.addEventListener) {
      window.addEventListener('storage', function (e) {
        if (!e || e.key !== 'theme') return;
        var mode = e.newValue || 'auto';
        if (typeof window.applyPageTheme === 'function') {
          window.applyPageTheme();
        } else if (typeof window.setTheme === 'function') {
          window.setTheme(mode);
        } else {
          var prefersDark = !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
          document.documentElement.classList.toggle('dark', mode === 'dark' || (mode === 'auto' && prefersDark));
        }
      });
    }
    if (typeof MutationObserver === 'undefined') return;
    var observer = new MutationObserver(function () {
      var dark = isDarkPage();
      var slots = document.querySelectorAll('.ainr-slot');
      for (var i = 0; i < slots.length; i++) {
        var parent = slots[i].parentElement;
        if (parent && parent.getAttribute('data-ad-theme')) continue;
        slots[i].classList.toggle('ainr-theme-dark', dark);
        slots[i].classList.toggle('ainr-theme-light', !dark);
      }
    });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  }

  function init() {
    if (typeof window !== 'undefined' && !window.PageLanguage && !document.getElementById('site-lang-container') && !document.getElementById('mobile-feed')) {
      if (!document.querySelector('script[src*="page_language.js"]')) {
        var plScript = document.createElement('script');
        plScript.src = '/js/page_language.js';
        plScript.defer = true;
        document.head.appendChild(plScript);
      }
    }

    injectStylesOnce();
    observeThemeChanges();

    var slots = document.querySelectorAll('[data-ad-slot]');
    if (!slots.length) return;

    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        for (var i = 0; i < entries.length; i++) {
          if (entries[i].isIntersecting) {
            mountSlot(entries[i].target);
            io.unobserve(entries[i].target);
          }
        }
      }, { rootMargin: '300px 0px' });

      for (var j = 0; j < slots.length; j++) {
        io.observe(slots[j]);
      }
    } else {
      for (var k = 0; k < slots.length; k++) {
        mountSlot(slots[k]);
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
