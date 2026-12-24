(function () {
  'use strict';

  const PAGE_SIZE = 24;
  let deskLang = localStorage.getItem('fin_desk_lang') || 'zh';
  let wireData = null;
  let filteredItems = [];
  let currentPage = 1;
  let activeSector = 'all';
  let activeSource = 'all';
  let activeSignalFilter = 'all';
  let searchQuery = '';
  let activeModalItem = null;
  let modalBodyLang = deskLang;
  let modalExpanded = false;

  const I18N = {
    zh: {
      brandTitle: '全球经济财经内参',
      brandSub: '付费权威财经穿透 · 宏观利率 · 加密流动性 · OKX 交易信号同步',
      searchPlaceholder: '搜索美联储、CPI、BTC、Bloomberg...',
      langBtn: '🌐 中文 / EN',
      pulseTotal: '实盘财经快讯总数',
      pulseHigh: '高影响宏观/异动',
      pulseCrypto: '加密资产高关联',
      pulseSent: '综合市场情绪均值',
      streamTitle: '💹 全球经济与金融市场快讯',
      streamBadge: '付费信源直连',
      allSectors: '全部板块',
      allSources: '全部付费信源',
      allSignals: '全部信号',
      highImpactOnly: '🔥 高影响事件',
      cryptoOnly: '₿ 加密强相关',
      bullishOnly: '🟢 偏多 Bullish',
      bearishOnly: '🔴 偏空 Bearish',
      prevPage: '← 上一页',
      nextPage: '下一页 →',
      emptyState: '暂无符合筛选条件的财经资讯',
      openBriefing: '点击查看速读与信号研判',
      origReport: '原文直达',
      todayTag: '今日',
      breakingTag: '24h 重大财经头条',
      modalBadge: '经济财经深度简报',
      briefingTitle: '事件脉络速览',
      bulletsTitle: '📌 核心事实与量化数据',
      impactTitle: '📊 市场传导与 OKX 交易研判',
      originalTitle: '深度报道原文实录',
      btnZh: '中文精读',
      btnEn: 'English',
      expandMore: '展开阅读全文 ▼',
      collapseLess: '收起长文 ▲',
      copyJson: '复制 OKX 信号 JSON',
      copiedJson: '已复制 JSON ✓',
      origSource: '源站公报 ↗',
      sentimentMap: { bullish: '利多', bearish: '利空', neutral: '中性', mixed: '多空交织' },
      impactMap: { high: '高影响', medium: '中影响', low: '低影响' },
      sectorMap: {
        macro: '宏观央行',
        crypto: '加密数字资产',
        markets: '股市与大类资产',
        rates_fx: '美债与外汇利率',
        commodities: '能源与大宗商品',
        deals: '并购财报与资本'
      }
    },
    en: {
      brandTitle: 'Global Finance Wire Desk',
      brandSub: 'Premium Paywalled Sources · Macro Rates · Crypto Liquidity · OKX Signal Feed',
      searchPlaceholder: 'Search Fed, CPI, BTC, Bloomberg...',
      langBtn: '🌐 EN / 中文',
      pulseTotal: 'WIRE ARTICLES',
      pulseHigh: 'HIGH IMPACT ALERTS',
      pulseCrypto: 'CRYPTO RELEVANT',
      pulseSent: 'MACRO SENTIMENT AVG',
      streamTitle: '💹 Global Economic & Financial Wire',
      streamBadge: 'PREMIUM SOURCES',
      allSectors: 'All Sectors',
      allSources: 'All Paid Sources',
      allSignals: 'All Signals',
      highImpactOnly: '🔥 High Impact',
      cryptoOnly: '₿ Crypto Relevant',
      bullishOnly: '🟢 Bullish',
      bearishOnly: '🔴 Bearish',
      prevPage: '← Prev',
      nextPage: 'Next →',
      emptyState: 'No matching financial news found',
      openBriefing: 'Click for Briefing & Signal',
      origReport: 'Source Report',
      todayTag: 'TODAY',
      breakingTag: '24h Major Financial Headline',
      modalBadge: 'Financial Wire Briefing',
      briefingTitle: 'Executive Briefing',
      bulletsTitle: '📌 Key Facts & Metrics',
      impactTitle: '📊 Market & OKX Trading Impact',
      originalTitle: 'Full Substantive Coverage',
      btnZh: '中文精读',
      btnEn: 'English',
      expandMore: 'Expand Full Text ▼',
      collapseLess: 'Collapse ▲',
      copyJson: 'Copy OKX Signal JSON',
      copiedJson: 'Copied JSON ✓',
      origSource: 'Original Source ↗',
      sentimentMap: { bullish: 'Bullish', bearish: 'Bearish', neutral: 'Neutral', mixed: 'Mixed' },
      impactMap: { high: 'HIGH', medium: 'MED', low: 'LOW' },
      sectorMap: {
        macro: 'Macro & Central Banks',
        crypto: 'Crypto & Digital Assets',
        markets: 'Equities & Markets',
        rates_fx: 'Rates, Bonds & FX',
        commodities: 'Energy & Commodities',
        deals: 'Deals & Earnings'
      }
    }
  };

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatTime(isoStr) {
    if (!isoStr) return { relative: '--', display: '--', isToday: false };
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return { relative: '--', display: '--', isToday: false };
    const diffMs = Date.now() - dt.getTime();
    const diffMin = Math.max(0, Math.floor(diffMs / 60000));
    const isToday = diffMs >= 0 && diffMs < 86400000;
    let rel = '';
    if (deskLang === 'zh') {
      if (diffMin < 60) rel = `${Math.max(1, diffMin)} 分钟前`;
      else if (diffMin < 1440) rel = `${Math.floor(diffMin / 60)} 小时前`;
      else rel = `${Math.floor(diffMin / 1440)} 天前`;
    } else {
      if (diffMin < 60) rel = `${Math.max(1, diffMin)}m ago`;
      else if (diffMin < 1440) rel = `${Math.floor(diffMin / 60)}h ago`;
      else rel = `${Math.floor(diffMin / 1440)}d ago`;
    }
    return {
      relative: rel,
      display: dt.toISOString().replace('T', ' ').slice(0, 16) + ' UTC',
      isToday
    };
  }

  function isValidImage(url) {
    if (!url || typeof url !== 'string') return false;
    const u = url.trim().toLowerCase();
    return u && u !== '/images/og-default.jpg' && !u.includes('wsrv.nl') && !u.includes('avatar');
  }

  function applyStaticLabels() {
    const t = I18N[deskLang];
    document.documentElement.lang = deskLang === 'zh' ? 'zh-CN' : 'en';
    document.title = t.brandTitle;
    const setTxt = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    setTxt('desk-brand-title', t.brandTitle);
    setTxt('desk-brand-sub', t.brandSub);
    setTxt('fin-lang-toggle', t.langBtn);
    setTxt('pulse-lbl-total', t.pulseTotal);
    setTxt('pulse-lbl-high', t.pulseHigh);
    setTxt('pulse-lbl-crypto', t.pulseCrypto);
    setTxt('pulse-lbl-sent', t.pulseSent);
    setTxt('desk-stream-title', t.streamTitle);
    setTxt('desk-stream-badge', t.streamBadge);
    setTxt('fin-prev-page', t.prevPage);
    setTxt('fin-next-page', t.nextPage);
    const inp = document.getElementById('fin-search-input');
    if (inp) inp.placeholder = t.searchPlaceholder;
  }

  function renderPulse() {
    const t = I18N[deskLang];
    const pulse = (wireData && wireData.market_pulse) || {};
    const setTxt = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    setTxt('pulse-val-total', String(pulse.total_items || 0));
    setTxt('pulse-updated-at', wireData && wireData.updated_at ? formatTime(wireData.updated_at).relative : '--');
    setTxt('pulse-val-high', String(pulse.high_impact_count || 0));
    const srcCount = Object.keys(pulse.sources_breakdown || {}).length;
    setTxt('pulse-val-sources', `${srcCount} ${deskLang === 'zh' ? '家付费信源' : 'sources'}`);
    setTxt('pulse-val-crypto', String(pulse.crypto_relevant_count || 0));
    const cSent = Number(pulse.crypto_sentiment_avg || 0);
    setTxt('pulse-val-crypto-sent', `Crypto ${(cSent >= 0 ? '+' : '') + cSent.toFixed(2)}`);
    const mSent = Number(pulse.sentiment_avg || 0);
    const sentEl = document.getElementById('pulse-val-sent');
    if (sentEl) {
      sentEl.textContent = (mSent >= 0 ? '+' : '') + mSent.toFixed(2);
      sentEl.className = `text-xl sm:text-2xl font-black font-mono ${mSent > 0.05 ? 'text-emerald-600 dark:text-emerald-400' : (mSent < -0.05 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-700 dark:text-slate-200')}`;
    }
    setTxt('pulse-val-assets', (pulse.top_assets || []).slice(0, 5).join(' · ') || '--');
  }

  function renderFilters() {
    const t = I18N[deskLang];
    const items = (wireData && wireData.items) || [];
    const pillCls = (active) => active
      ? 'px-2.5 py-1 rounded-xl text-xs font-bold bg-indigo-600 text-white shadow-sm cursor-pointer transition-all whitespace-nowrap'
      : 'px-2.5 py-1 rounded-xl text-xs font-medium bg-slate-100 hover:bg-slate-200 dark:bg-slate-800/80 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 cursor-pointer transition-all whitespace-nowrap';

    const secWrap = document.getElementById('fin-sector-filters');
    if (secWrap) {
      const sectors = ['all', 'macro', 'crypto', 'markets', 'rates_fx', 'commodities', 'deals'];
      secWrap.innerHTML = sectors.map((sec) => {
        const label = sec === 'all' ? t.allSectors : (t.sectorMap[sec] || sec);
        return `<button type="button" onclick="setDeskFilter('sector','${sec}')" class="${pillCls(activeSector === sec)}">${escapeHtml(label)}</button>`;
      }).join('');
    }

    const srcWrap = document.getElementById('fin-source-filters');
    if (srcWrap) {
      const sources = ['all', ...Array.from(new Set(items.map((x) => x.source).filter(Boolean))).sort()];
      srcWrap.innerHTML = sources.map((src) => {
        const label = src === 'all' ? t.allSources : src;
        return `<button type="button" onclick="setDeskFilter('source','${escapeHtml(src)}')" class="${pillCls(activeSource === src)}">${escapeHtml(label)}</button>`;
      }).join('');
    }

    const sigWrap = document.getElementById('fin-signal-filters');
    if (sigWrap) {
      const sigBtns = [
        ['all', t.allSignals],
        ['high', t.highImpactOnly],
        ['crypto', t.cryptoOnly],
        ['bullish', t.bullishOnly],
        ['bearish', t.bearishOnly]
      ];
      sigWrap.innerHTML = sigBtns.map(([k, lbl]) =>
        `<button type="button" onclick="setDeskFilter('signal','${k}')" class="${pillCls(activeSignalFilter === k)}">${escapeHtml(lbl)}</button>`
      ).join('');
    }
  }

  function applyFilters() {
    const items = (wireData && wireData.items) || [];
    const q = searchQuery.trim().toLowerCase();
    filteredItems = items.filter((it) => {
      if (it.summary_mismatch_blocked || it.url_slug_conflict) return false;
      if (activeSector !== 'all' && it.sector !== activeSector) return false;
      if (activeSource !== 'all' && it.source !== activeSource) return false;
      const sig = it.trading_signals || {};
      if (activeSignalFilter === 'high' && sig.impact_level !== 'high') return false;
      if (activeSignalFilter === 'crypto' && Number(sig.crypto_relevance || 0) < 0.4 && it.sector !== 'crypto') return false;
      if (activeSignalFilter === 'bullish' && sig.sentiment !== 'bullish') return false;
      if (activeSignalFilter === 'bearish' && sig.sentiment !== 'bearish') return false;
      if (q) {
        const hay = [
          it.title_zh, it.title_en, it.summary_zh, it.summary_en,
          it.source, it.issuer_entity, it.evidence_tier,
          (sig.related_assets || []).join(' '), (sig.macro_events || []).join(' ')
        ].join(' ').toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    currentPage = 1;
    renderGrid();
  }

  function buildQualityBadge(item) {
    const q = Number(item.quality_score || 0);
    if (q <= 0) return '';
    const grade = item.quality_grade || (q >= 80 ? 'S' : q >= 68 ? 'A' : q >= 50 ? 'B' : 'C');
    const cls = q >= 80
      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/35'
      : (q >= 68
        ? 'bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/35'
        : 'bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30');
    return `<span class="text-[9px] font-mono font-extrabold px-1.5 py-0.5 rounded border ${cls}">⭐ ${escapeHtml(grade)} ${Math.round(q)}</span>`;
  }

  function buildEvidenceBadge(item) {
    const tier = String(item.evidence_tier || '').toUpperCase();
    if (!tier) return '';
    const labelsZh = {
      HARD_FACT: '官方事实',
      POLICY_GUIDANCE: '政策表态',
      DEVELOPING_REPORT: '消息报道',
      ANALYST_CALL: '机构观点',
      PRICE_RECAP: '行情播报',
      NOISE: '观点/杂讯'
    };
    const labelsEn = {
      HARD_FACT: 'FACT',
      POLICY_GUIDANCE: 'POLICY',
      DEVELOPING_REPORT: 'REPORT',
      ANALYST_CALL: 'ANALYST',
      PRICE_RECAP: 'RECAP',
      NOISE: 'NOISE'
    };
    const clsMap = {
      HARD_FACT: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
      POLICY_GUIDANCE: 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/30',
      DEVELOPING_REPORT: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/30',
      ANALYST_CALL: 'bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/30',
      PRICE_RECAP: 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-500/25',
      NOISE: 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/25'
    };
    const lbl = (deskLang === 'zh' ? labelsZh[tier] : labelsEn[tier]) || tier;
    const issuer = String(item.issuer_entity || '').trim();
    const showIssuer = issuer && issuer.toLowerCase() !== String(item.source || '').trim().toLowerCase() && (tier === 'ANALYST_CALL' || tier === 'POLICY_GUIDANCE');
    const suffix = showIssuer ? ` · ${issuer.replace(/Goldman Sachs Asset Management/i, 'GSAM').slice(0, 18)}` : '';
    return `<span class="text-[9px] font-bold px-1.5 py-0.5 rounded border ${clsMap[tier] || clsMap.DEVELOPING_REPORT}">${escapeHtml(lbl + suffix)}</span>`;
  }

  function buildSignalBadges(item) {
    const t = I18N[deskLang];
    const sig = item.trading_signals || {};
    const qBadge = buildQualityBadge(item);
    const evBadge = buildEvidenceBadge(item);
    const srcCnt = Number(item.source_count || 1);
    const clusterBadge = srcCnt > 1
      ? `<span class="text-[9px] font-mono font-bold px-1.5 py-0.5 rounded border bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border-indigo-500/25">🔗 ${srcCnt}${deskLang === 'zh' ? '源' : 'x'}</span>`
      : '';
    const hasVid = Boolean(item.video_url || (Array.isArray(item.inline_videos) && item.inline_videos.length));
    const vidBadge = hasVid
      ? '<span class="text-[9px] font-bold px-1.5 py-0.5 rounded border bg-purple-500/15 text-purple-700 dark:text-purple-300 border-purple-500/30">🎬 VIDEO</span>'
      : '';
    const sent = sig.sentiment || 'neutral';
    const sentClass = sent === 'bullish'
      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
      : (sent === 'bearish'
        ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30'
        : 'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30');
    const sentLabel = `${t.sentimentMap[sent] || sent} ${(Number(sig.sentiment_score || 0) >= 0 ? '+' : '') + Number(sig.sentiment_score || 0).toFixed(2)}`;
    const imp = sig.impact_level || 'low';
    const impClass = imp === 'high'
      ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30'
      : 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border-indigo-500/25';

    // Per-asset directional pills when Schema 1.1 `asset_sentiment` has non-zero entries
    const asObj = item.asset_sentiment && typeof item.asset_sentiment === 'object' ? item.asset_sentiment : null;
    const asEntries = asObj
      ? Object.entries(asObj).filter(([, v]) => Math.abs(Number(v || 0)) >= 0.1).sort((a, b) => Math.abs(Number(b[1])) - Math.abs(Number(a[1]))).slice(0, 4)
      : [];
    const assetsHtml = asEntries.length
      ? asEntries.map(([sym, val]) => {
        const n = Number(val);
        const cls = n > 0
          ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
          : 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/30';
        const arrow = n > 0 ? '▲+' : '▼';
        return `<span class="text-[9px] font-mono font-bold px-1.5 py-0.5 rounded border ${cls}">${escapeHtml(sym)} ${arrow}${n.toFixed(2)}</span>`;
      }).join('')
      : (sig.related_assets || []).slice(0, 3).map((a) =>
        `<span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950/70 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-500/30">${escapeHtml(a)}</span>`
      ).join('');
    return `
      <div class="flex items-center gap-1.5 flex-wrap pt-1">
        ${qBadge}
        ${evBadge}
        ${clusterBadge}
        ${vidBadge}
        <span class="text-[9px] font-bold px-1.5 py-0.5 rounded border ${sentClass}">${escapeHtml(sentLabel)}</span>
        <span class="text-[9px] font-bold px-1.5 py-0.5 rounded border ${impClass}">${escapeHtml(t.impactMap[imp] || imp)}</span>
        ${assetsHtml}
      </div>
    `;
  }

  function renderCard(item, idxOnPage) {
    const t = I18N[deskLang];
    const isZh = deskLang === 'zh';
    const title = escapeHtml((isZh ? (item.title_zh || item.title_en) : (item.title_en || item.title_zh)) || item.title);
    const summary = escapeHtml((isZh ? (item.summary_zh || item.summary_en) : (item.summary_en || item.summary_zh)) || '');
    const timeObj = formatTime(item.raw_published_at);
    const todayBadge = timeObj.isToday
      ? `<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30 text-[9px] font-bold">${t.todayTag}</span>`
      : '';
    const hasImg = isValidImage(item.image_url);
    const sectorLbl = t.sectorMap[item.sector] || item.sector || '';
    const isHero = currentPage === 1 && idxOnPage === 0 && (item.is_major_breaking || (item.trading_signals && item.trading_signals.impact_level === 'high'));
    const sigHtml = buildSignalBadges(item);

    if (isHero) {
      return `
        <article class="glass-card rounded-2xl p-4 sm:p-5 flex flex-col justify-between group border-2 border-amber-500/60 dark:border-amber-400/50 hover:border-amber-500 transition-all cursor-pointer shadow-md hover:shadow-xl bg-gradient-to-br from-amber-500/5 via-white to-orange-500/5 dark:from-slate-900 dark:via-slate-900/95 dark:to-amber-950/25 col-span-full relative" onclick="openFinanceModal('${escapeHtml(item.id)}')">
          <div class="flex items-center justify-between gap-2 flex-wrap mb-3 pb-2.5 border-b border-amber-200/60 dark:border-amber-900/40">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-gradient-to-r from-amber-500 via-orange-500 to-rose-500 text-white text-[11px] font-black shadow-sm">
                <span>👑</span>
                <span>${escapeHtml(t.breakingTag)}</span>
              </span>
              <span class="font-extrabold text-[10px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30">⚡ ${escapeHtml(item.source)}</span>
              <span class="text-[10px] px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-semibold">${escapeHtml(sectorLbl)}</span>
              ${todayBadge}
            </div>
            <span class="text-[11px] text-slate-500 dark:text-slate-400 font-mono whitespace-nowrap ml-auto" title="${escapeHtml(timeObj.display)}">🕒 ${escapeHtml(timeObj.relative)}</span>
          </div>
          <div class="flex flex-col sm:flex-row gap-3.5 sm:gap-5 justify-between flex-1 min-w-0">
            ${hasImg ? `
              <div class="w-full sm:w-48 md:w-56 h-36 sm:h-32 rounded-xl overflow-hidden bg-slate-950 border border-amber-500/30 relative shrink-0">
                <img src="${escapeHtml(item.image_url)}" alt="${title}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" loading="eager" onerror="this.onerror=null;var p=this.parentElement;if(p)p.style.display='none';">
              </div>` : ''}
            <div class="flex-1 flex flex-col justify-between space-y-2 min-w-0">
              <div>
                <h3 class="font-black text-sm sm:text-base md:text-lg text-slate-900 dark:text-slate-50 group-hover:text-amber-600 dark:group-hover:text-amber-400 transition-colors leading-snug line-clamp-2">${title}</h3>
                ${sigHtml}
                <p class="text-xs text-slate-600 dark:text-slate-300 line-clamp-2 sm:line-clamp-3 mt-1.5 leading-relaxed">${summary}</p>
              </div>
              <div class="flex items-center justify-between text-xs pt-2 mt-auto border-t border-amber-200/50 dark:border-amber-900/40 text-slate-500 dark:text-slate-400">
                <span class="text-[11px] font-mono text-amber-600 dark:text-amber-400 font-bold group-hover:underline">⚡ ${escapeHtml(t.openBriefing)}</span>
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-xs text-amber-700 dark:text-amber-400 hover:underline font-bold">${escapeHtml(t.origReport)} ↗</a>
              </div>
            </div>
          </div>
        </article>
      `;
    }

    const isLowTier = Boolean(item.is_price_stub || item.is_opinion_or_video || item.evidence_tier === 'PRICE_RECAP' || item.evidence_tier === 'NOISE');
    const dimCls = isLowTier ? ' opacity-70' : '';
    return `
      <article class="glass-card feed-card feed-card-news rounded-2xl p-3.5 sm:p-4 flex flex-row gap-3 sm:gap-3.5 group border border-slate-200/80 dark:border-slate-800/80 border-l-4 border-l-indigo-500/80 hover:border-indigo-500/60 transition-all cursor-pointer shadow-sm hover:shadow-lg hover:-translate-y-0.5 bg-white/95 dark:bg-slate-900/90 h-auto${dimCls}" style="min-height: 156px;" onclick="openFinanceModal('${escapeHtml(item.id)}')">
        ${hasImg ? `
          <div class="w-20 h-20 sm:w-24 sm:h-24 md:w-28 md:h-24 rounded-xl overflow-hidden bg-slate-950 border border-slate-200/80 dark:border-slate-800/80 relative shrink-0 self-start shadow-xs">
            <img src="${escapeHtml(item.image_url)}" alt="${title}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" loading="lazy" decoding="async" onerror="this.onerror=null;var p=this.closest('a')||this.parentElement;if(p)p.style.display='none';">
          </div>` : ''}
        <div class="flex-1 flex flex-col justify-between min-w-0">
          <div>
            <div class="flex items-center justify-between text-xs mb-1 gap-2 flex-wrap">
              <div class="flex items-center space-x-1.5 flex-wrap gap-y-1">
                <span class="font-bold text-[10px] px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-500/25 font-mono">⚡ ${escapeHtml(item.source)}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-medium">${escapeHtml(sectorLbl)}</span>
                ${todayBadge}
              </div>
              <span class="text-[10px] text-slate-500 dark:text-slate-400 font-mono whitespace-nowrap ml-auto" title="${escapeHtml(timeObj.display)}">🕒 ${escapeHtml(timeObj.relative)}</span>
            </div>
            <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors leading-snug line-clamp-2 tracking-tight">${title}</h3>
            ${sigHtml}
            <p class="text-[11px] sm:text-xs text-slate-600 dark:text-slate-400 line-clamp-2 mt-1 leading-relaxed">${summary}</p>
          </div>
          <div class="flex items-center justify-between text-[10px] pt-2 mt-auto border-t border-slate-100 dark:border-slate-800/60 text-slate-500 dark:text-slate-400">
            <span class="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-bold group-hover:underline">⚡ ${escapeHtml(t.openBriefing)}</span>
            <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-[11px] text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 font-semibold">${escapeHtml(t.origReport)} ↗</a>
          </div>
        </div>
      </article>
    `;
  }

  function renderGrid() {
    const t = I18N[deskLang];
    const grid = document.getElementById('fin-stream-grid');
    const countEl = document.getElementById('desk-result-count');
    if (countEl) countEl.textContent = `${filteredItems.length} ${deskLang === 'zh' ? '条' : 'items'}`;
    if (!grid) return;

    if (!filteredItems.length) {
      grid.innerHTML = `<div class="col-span-full py-12 text-center text-sm text-slate-500 dark:text-slate-400">${escapeHtml(t.emptyState)}</div>`;
      const pag = document.getElementById('fin-pagination');
      if (pag) pag.classList.add('hidden');
      return;
    }

    const totalPages = Math.max(1, Math.ceil(filteredItems.length / PAGE_SIZE));
    if (currentPage > totalPages) currentPage = totalPages;
    const start = (currentPage - 1) * PAGE_SIZE;
    const pageItems = filteredItems.slice(start, start + PAGE_SIZE);
    grid.innerHTML = pageItems.map((it, idx) => renderCard(it, idx)).join('');

    const pag = document.getElementById('fin-pagination');
    const info = document.getElementById('fin-page-info');
    const prevBtn = document.getElementById('fin-prev-page');
    const nextBtn = document.getElementById('fin-next-page');
    if (pag && info && prevBtn && nextBtn) {
      if (totalPages > 1) {
        pag.classList.remove('hidden');
        info.textContent = `${currentPage} / ${totalPages}`;
        prevBtn.disabled = currentPage <= 1;
        nextBtn.disabled = currentPage >= totalPages;
      } else {
        pag.classList.add('hidden');
      }
    }
  }

  function renderModalBody() {
    if (!activeModalItem) return;
    const t = I18N[deskLang];
    const card = document.getElementById('fin-modal-original-card');
    const textEl = document.getElementById('fin-modal-original-text');
    const expWrap = document.getElementById('fin-modal-expand-wrap');
    const expBtn = document.getElementById('fin-modal-expand-btn');
    const btnZh = document.getElementById('fin-modal-btn-zh');
    const btnEn = document.getElementById('fin-modal-btn-en');

    const parasZh = activeModalItem.paragraphs_zh || [];
    const parasEn = activeModalItem.paragraphs || [];
    const activeParas = (modalBodyLang === 'zh' && parasZh.length) ? parasZh : parasEn;

    if (!activeParas.length) {
      if (card) card.classList.add('hidden');
      return;
    }
    if (card) card.classList.remove('hidden');

    if (btnZh && btnEn) {
      const actCls = 'px-2 py-0.5 rounded-md bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-xs font-bold cursor-pointer';
      const inactCls = 'px-2 py-0.5 rounded-md text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 cursor-pointer';
      btnZh.className = modalBodyLang === 'zh' ? actCls : inactCls;
      btnEn.className = modalBodyLang === 'en' ? actCls : inactCls;
      btnZh.textContent = t.btnZh;
      btnEn.textContent = t.btnEn;
      btnZh.style.display = parasZh.length ? '' : 'none';
    }

    const stripInlineCredits = (s) => String(s || '')
      .replace(/\s*[\[\(（]\s*(?:(?:image|photo|picture|illustration)\s*(?:source|credit)|图片来源|图片说明|图片署名|图源|摄影)\s*[:：]\s*[^\]\)）]{2,90}?\s*[\]\)）]\s*/gi, ' ')
      .replace(/(?:^|(?<=[\s.!?]))(?:image|photo|picture|illustration)\s*(?:source|credit)\s*[:：]\s*[^.\n;!?]{2,90}?(?:\.|(?=$))\s*/gi, ' ')
      .replace(/\s*(?:图片来源|图片说明|图片署名|图源)\s*[:：]\s*[^。！？\n]{2,60}?(?:[。.]|(?=$))\s*/g, ' ')
      .replace(/\s{2,}/g, ' ')
      .trim();
    const visibleParas = (modalExpanded ? activeParas : activeParas.slice(0, 4))
      .map((p) => stripInlineCredits(p))
      .filter((p) => p && !/missed\s+nvidia\s+in\s+2009\?|2009\s*年错过了英伟达/i.test(p));
    if (textEl) {
      textEl.innerHTML = visibleParas.map((p) => `<p>${escapeHtml(p)}</p>`).join('');
    }
    if (expWrap && expBtn) {
      if (activeParas.length > 4) {
        expWrap.classList.remove('hidden');
        expBtn.textContent = modalExpanded ? t.collapseLess : `${t.expandMore} (${activeParas.length})`;
      } else {
        expWrap.classList.add('hidden');
      }
    }
  }

  window.openFinanceModal = function (newsId) {
    const items = (wireData && wireData.items) || [];
    const item = items.find((x) => String(x.id) === String(newsId));
    if (!item) return;
    activeModalItem = item;
    modalExpanded = false;
    modalBodyLang = (deskLang === 'zh' && (item.paragraphs_zh || []).length) ? 'zh' : 'en';

    const t = I18N[deskLang];
    const isZh = deskLang === 'zh';
    const setTxt = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    setTxt('fin-modal-badge', t.modalBadge);
    setTxt('fin-modal-source', item.source || 'Wire');
    setTxt('fin-modal-time', `🕒 ${formatTime(item.raw_published_at).display}`);
    setTxt('fin-modal-title', (isZh ? (item.title_zh || item.title_en) : (item.title_en || item.title_zh)) || '');
    setTxt('fin-modal-briefing-title', t.briefingTitle);
    setTxt('fin-modal-bullets-title', t.bulletsTitle);
    setTxt('fin-modal-impact-title', t.impactTitle);
    setTxt('fin-modal-original-title', t.originalTitle);
    setTxt('fin-modal-copy-json', t.copyJson);

    const sigBar = document.getElementById('fin-modal-signals-bar');
    if (sigBar) sigBar.innerHTML = buildSignalBadges(item);

    const imgWrap = document.getElementById('fin-modal-image-wrap');
    const imgEl = document.getElementById('fin-modal-image');
    const imgCapEl = document.getElementById('fin-modal-image-caption');
    if (imgWrap && imgEl) {
      if (isValidImage(item.image_url)) {
        imgEl.src = item.image_url;
        imgWrap.classList.remove('hidden');
        if (imgCapEl) {
          let coverCap = String((isZh ? (item.image_caption_zh || item.image_caption) : item.image_caption) || '').trim();
          if (!coverCap) {
            const probeParas = (isZh ? (item.paragraphs_zh || []).concat(item.paragraphs || []) : (item.paragraphs || []));
            for (const pp of probeParas) {
              const mm = String(pp || '').match(/(?:[\[\(（]\s*)?((?:image|photo|picture|illustration)\s*(?:source|credit)|图片来源|图片说明|图片署名|图源)\s*[:：]\s*([^\]\)）。！？\n.]{2,80})/i);
              if (mm) {
                coverCap = `${mm[1].trim()}${/[\u4e00-\u9fa5]/.test(mm[1]) ? '：' : ': '}${mm[2].trim().replace(/[.,;。；]+$/, '')}`;
                break;
              }
            }
          }
          if (coverCap && !/^(?:field scene|article image|image|photo|现场图景|配图|资讯原文配图)$/i.test(coverCap)) {
            imgCapEl.textContent = `📷 ${coverCap}`;
            imgCapEl.classList.remove('hidden');
          } else {
            imgCapEl.textContent = '';
            imgCapEl.classList.add('hidden');
          }
        }
      } else {
        imgWrap.classList.add('hidden');
        if (imgCapEl) {
          imgCapEl.textContent = '';
          imgCapEl.classList.add('hidden');
        }
      }
    }

    const mediaGallery = document.getElementById('fin-modal-media-gallery');
    if (mediaGallery) {
      const blocks = [];
      const vids = Array.isArray(item.inline_videos) && item.inline_videos.length
        ? item.inline_videos
        : (item.video_url ? [{ url: item.video_url, type: /\.mp4(\?|$)/i.test(item.video_url) ? 'mp4' : 'embed' }] : []);
      for (const v of vids.slice(0, 4)) {
        const vu = typeof v === 'string' ? v : (v && v.url) || '';
        if (!vu) continue;
        const vType = (v && v.type) || (/\.mp4(\?|$)/i.test(vu) ? 'mp4' : 'embed');
        if (vType === 'mp4') {
          blocks.push(`
            <div class="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-black">
              <video controls playsinline preload="metadata" class="w-full max-h-[360px]" ${v && v.poster ? `poster="${escapeHtml(v.poster)}"` : ''}>
                <source src="${escapeHtml(vu)}" type="video/mp4">
              </video>
            </div>
          `);
        } else {
          const embedSrc = (v && v.embed_url) || vu;
          const canIframe = /youtube\.com\/embed\/|youtube-nocookie\.com\/embed\/|player\.vimeo\.com\/video\//i.test(embedSrc);
          if (canIframe) {
            blocks.push(`
              <div class="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-black aspect-video">
                <iframe src="${escapeHtml(embedSrc)}" class="w-full h-full" allowfullscreen loading="lazy" referrerpolicy="no-referrer"></iframe>
              </div>
            `);
          } else {
            blocks.push(`
              <a href="${escapeHtml(vu)}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-2 px-3 py-2 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 text-purple-700 dark:text-purple-300 border border-purple-500/30 text-xs font-bold">
                <span>🎬</span><span>${isZh ? '打开播放相关视频 ↗' : 'Watch Related Video ↗'}</span>
              </a>
            `);
          }
        }
      }
      const inImgs = (Array.isArray(item.inline_images) ? item.inline_images : [])
        .map((x) => (typeof x === 'string' ? { url: x, caption: '' } : x))
        .filter((x) => x && isValidImage(x.url) && x.url !== item.image_url)
        .slice(0, 8);
      if (inImgs.length) {
        blocks.push(`
          <div class="grid grid-cols-2 gap-2">
            ${inImgs.map((im) => `
              <div class="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-900/80">
                <img src="${escapeHtml(im.url)}" alt="${escapeHtml(im.caption || 'Article Image')}" class="w-full h-36 object-cover cursor-zoom-in" loading="lazy" onclick="window.open(this.src, '_blank')" onerror="this.onerror=null;this.parentElement.style.display='none';">
              </div>
            `).join('')}
          </div>
        `);
      }
      if (blocks.length) {
        mediaGallery.innerHTML = blocks.join('');
        mediaGallery.classList.remove('hidden');
      } else {
        mediaGallery.innerHTML = '';
        mediaGallery.classList.add('hidden');
      }
    }

    const ai = item.ai_analysis || {};
    const summaryText = isZh
      ? (ai.briefing_zh || item.summary_zh || item.summary_en || '')
      : (ai.briefing_en || item.summary_en || '');
    setTxt('fin-modal-summary', summaryText);

    const bulletsWrap = document.getElementById('fin-modal-bullets-wrap');
    const bulletsList = document.getElementById('fin-modal-bullets-list');
    const bullets = isZh ? (item.fact_bullets_zh || item.fact_bullets_en || []) : (item.fact_bullets_en || []);
    if (bulletsWrap && bulletsList) {
      if (bullets.length) {
        bulletsList.innerHTML = bullets.map((b) => `<li class="flex items-start gap-2"><span class="text-indigo-500 font-bold">•</span><span>${escapeHtml(b)}</span></li>`).join('');
        bulletsWrap.classList.remove('hidden');
      } else {
        bulletsWrap.classList.add('hidden');
      }
    }

    const impactText = isZh
      ? (ai.market_impact_zh || ai.market_impact_en || '')
      : (ai.market_impact_en || '');
    setTxt('fin-modal-impact-text', impactText || '--');

    const srcLink = document.getElementById('fin-modal-source-link');
    if (srcLink) {
      srcLink.href = item.url || '#';
      srcLink.textContent = t.origSource;
    }

    renderModalBody();
    const modal = document.getElementById('fin-news-modal');
    if (modal) {
      modal.classList.remove('hidden');
      document.body.style.overflow = 'hidden';
    }
  };

  window.closeFinanceModal = function () {
    const modal = document.getElementById('fin-news-modal');
    if (modal) modal.classList.add('hidden');
    document.body.style.overflow = '';
  };

  window.setModalBodyLang = function (lang) {
    modalBodyLang = lang === 'zh' ? 'zh' : 'en';
    renderModalBody();
  };

  window.toggleModalExpand = function () {
    modalExpanded = !modalExpanded;
    renderModalBody();
  };

  window.copyCurrentSignalJson = function () {
    if (!activeModalItem) return;
    const t = I18N[deskLang];
    const sig = activeModalItem.trading_signals || {};
    const ai = activeModalItem.ai_analysis || {};
    const payload = {
      id: activeModalItem.id,
      published_at: activeModalItem.raw_published_at,
      event_time_utc: activeModalItem.event_time_utc || '',
      source: activeModalItem.source,
      issuer_entity: activeModalItem.issuer_entity || '',
      evidence_tier: activeModalItem.evidence_tier || '',
      sector: activeModalItem.sector,
      title_en: activeModalItem.title_en,
      sentiment: sig.sentiment,
      sentiment_score: sig.sentiment_score,
      asset_sentiment: activeModalItem.asset_sentiment || {},
      impact_level: sig.impact_level,
      crypto_relevance: sig.crypto_relevance,
      related_assets: sig.related_assets,
      macro_events: sig.macro_events,
      event_cluster_id: activeModalItem.event_cluster_id || '',
      source_count: activeModalItem.source_count || 1,
      is_price_stub: Boolean(activeModalItem.is_price_stub),
      is_opinion_or_video: Boolean(activeModalItem.is_opinion_or_video),
      url_slug_conflict: Boolean(activeModalItem.url_slug_conflict),
      integrity_flags: activeModalItem.integrity_flags || [],
      market_impact_en: ai.market_impact_en || '',
      url: activeModalItem.url
    };
    const btn = document.getElementById('fin-modal-copy-json');
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(JSON.stringify(payload, null, 2)).then(() => {
        if (btn) {
          btn.textContent = t.copiedJson;
          setTimeout(() => { btn.textContent = t.copyJson; }, 1600);
        }
      });
    }
  };

  window.setDeskFilter = function (kind, value) {
    if (kind === 'sector') activeSector = value;
    if (kind === 'source') activeSource = value;
    if (kind === 'signal') activeSignalFilter = value;
    renderFilters();
    applyFilters();
  };

  window.changeDeskPage = function (delta) {
    currentPage = Math.max(1, currentPage + delta);
    renderGrid();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  window.toggleDeskLang = function () {
    deskLang = deskLang === 'zh' ? 'en' : 'zh';
    localStorage.setItem('fin_desk_lang', deskLang);
    applyStaticLabels();
    renderPulse();
    renderFilters();
    renderGrid();
  };

  window.loadFinanceWire = async function (forceBust) {
    const bucket = forceBust ? Date.now() : Math.floor(Date.now() / 60000);
    const urls = [
      `/fin-desk-9k4x7m/data/latest_finance_news.json?t=${bucket}`,
      `./data/latest_finance_news.json?t=${bucket}`
    ];
    for (const u of urls) {
      try {
        const resp = await fetch(u, { cache: 'no-store' });
        if (resp.ok) {
          wireData = await resp.json();
          renderPulse();
          renderFilters();
          applyFilters();
          return;
        }
      } catch (e) {}
    }
    const grid = document.getElementById('fin-stream-grid');
    if (grid) {
      grid.innerHTML = `<div class="col-span-full py-12 text-center text-sm text-rose-500">Failed to load finance wire data.</div>`;
    }
  };

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeFinanceModal();
  });

  document.addEventListener('DOMContentLoaded', function () {
    applyStaticLabels();
    const inp = document.getElementById('fin-search-input');
    if (inp) {
      inp.addEventListener('input', function (e) {
        searchQuery = e.target.value || '';
        applyFilters();
      });
    }
    loadFinanceWire(false);
  });
})();
