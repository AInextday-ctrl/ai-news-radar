#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
"""
Site-wide Editorial Purity Filter
=================================
Rejects low-value link-roundup newsletters (e.g. MIT Tech Review's
"The Download"), subscriber promo hubs ("Research Reports", "Roundtables"),
paid sponsored advertorials ("tag-sponsored", "produced by ... not written by"),
and shopping/cyber-sale deal listicles so only authentic, original reporting
enters or remains in the AI News Radar pipeline.
"""

import re
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, Union

BLOCKED_SYNDICATION_DOMAINS: Tuple[str, ...] = (
    "tradersunion.com",
    "seekingalpha.com",
    "investing.com",
    "benzinga.com",
    "fool.com",
    "motleyfool.com",
    "fool.co.uk",
    "fool.com.au",
    "247wallst.com",
    "streetinsider.com",
    "finviz.com",
    "zacks.com",
    "luxtimes.lu",
    "ceo.com.pl",
    "cryptopotato.com",
    "coingape.com",
    "ambcrypto.com",
    "newsbtc.com",
    "watcher.guru",
    "finbold.com",
    "coinpedia.org",
    "securities.io",
    "livemint.com",
    "insidermonkey.com",
    "kitco.com",
    "economictimes.indiatimes.com",
    "scroll.in",
    "bgnes.com",
    "bgnes.eu",
    "etmarkets.com",
    "investify.pk",
    "kalkine.com",
    "kalkinemedia.com",
    "kalkine.com.au",
    "kalkine.co.uk",
    "kalkine.co.nz",
    "kalkine.ca",
    "fairobserver.com",
    "newsquawk.com",
    # 2026-12-31 audit hardening: checkout wall, wrong author bio, B2B promo wire
    "theaustralian.com.au",
    "clb.org.hk",
    "bnamericas.com",
)

BLOCKED_SYNDICATION_SOURCES: Tuple[str, ...] = (
    "tradersunion",
    "traders union",
    "seeking alpha",
    "seekingalpha",
    "investing.com",
    "benzinga",
    "motley fool",
    "24/7 wall st",
    "streetinsider",
    "finviz",
    "zacks",
    "luxtimes",
    "cryptopotato",
    "coingape",
    "ambcrypto",
    "newsbtc",
    "watcher.guru",
    "finbold",
    "coinpedia",
    "securities.io",
    "livemint",
    "mint premium",
    "insider monkey",
    "kitco",
    "economic times",
    "etmarkets",
    "scroll.in",
    "bgnes",
    "investify",
    "kalkine",
    "fair observer",
    "newsquawk",
    "the australian",
    "clb.org.hk",
    "bnamericas",
)


def is_blocked_syndication_target(url: str = "", source_name: str = "") -> bool:
    """Return True if a syndication URL or source name belongs to a noisy broker/promo site."""
    low_u = str(url or "").strip().lower()
    low_s = str(source_name or "").strip().lower()
    if low_u and any(dom in low_u for dom in BLOCKED_SYNDICATION_DOMAINS):
        return True
    if low_s and any(src in low_s for src in BLOCKED_SYNDICATION_SOURCES):
        return True
    return False


# Zero-Trust Tier-2 Allowlist: paywall-bypass syndication lookups may ONLY fetch
# from these vetted wire partners & open-reporting newsrooms. Unknown domains are
# denied by default (eliminates recurring whack-a-mole leaks from random blogs,
# checkout walls, author bios, and homepage carousels).
TRUSTED_TIER2_SYNDICATION_DOMAINS: Tuple[str, ...] = (
    # Licensed wire & financial syndication partners
    "finance.yahoo.com",
    "yahoo.com",
    "msn.com",
    "morningstar.com",
    "marketscreener.com",
    "zonebourse.com",
    "tradingview.com",
    "aol.com",
    "bnnbloomberg.ca",
    "businesstimes.com.sg",
    "straitstimes.com",
    "business-standard.com",
    "jpost.com",
    "japantimes.co.jp",
    "thestar.com.my",
    "channelnewsasia.com",
    "scmp.com",
    "pbs.org",
    "npr.org",
    "abcnews.go.com",
    "cbsnews.com",
    # Tier-1 open-reporting journalism & vetted tech/crypto desks
    "reuters.com",
    "apnews.com",
    "cnbc.com",
    "bbc.com",
    "bbc.co.uk",
    "theguardian.com",
    "fortune.com",
    "forbes.com",
    "techcrunch.com",
    "theverge.com",
    "arstechnica.com",
    "axios.com",
    "politico.com",
    "semafor.com",
    "theregister.com",
    "siliconangle.com",
    "venturebeat.com",
    "the-decoder.com",
    "tomshardware.com",
    "pymnts.com",
    "explainx.ai",
    "crunchbase.com",
    "coindesk.com",
    "theblock.co",
    "decrypt.co",
    "cointelegraph.com",
    "aljazeera.com",
    "dw.com",
    "france24.com",
    "time.com",
    "newsweek.com",
    "usatoday.com",
)


def is_trusted_tier2_syndication_url(url: str = "", source_name: str = "") -> bool:
    """Return True ONLY if a decoded Tier-2 syndication URL belongs to the vetted allowlist."""
    if not url or not isinstance(url, str):
        return False
    if is_blocked_syndication_target(url, source_name):
        return False
    from urllib.parse import urlparse as _up
    try:
        host = (_up(url.strip()).netloc or "").lower().split(":")[0].removeprefix("www.")
    except Exception:
        return False
    if not host or "." not in host:
        return False
    return any(host == dom or host.endswith("." + dom) for dom in TRUSTED_TIER2_SYNDICATION_DOMAINS)


def _trim_to_complete_sentence(text: str, max_len: int = 280) -> str:
    """Trim text within max_len cleanly without leaving hanging ellipses or clipped words."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t:
        return ""
    was_ellipsis = bool(re.search(r"(?:\.\.\.|…)\s*$", t))
    if not was_ellipsis and len(t) <= max_len:
        return t
    cand = re.sub(r"(?:\.\.\.|…)+\s*$", "", t[:max_len] if len(t) > max_len else t).strip()
    # Prefer cutting at the final sentence boundary past 40 chars
    best_end = -1
    for m in re.finditer(r"[。！？\.!\?](?=[\s\"”’\)]|$)", cand):
        if m.end() >= 40:
            best_end = m.end()
    if best_end >= 40:
        return cand[:best_end].strip()
    if len(cand) >= max_len - 5 and " " in cand and not re.search(r"[\u4e00-\u9fff]$", cand):
        cand = cand.rsplit(" ", 1)[0].strip()
    cand = re.sub(r"[\s,;:\-–—]+$", "", cand).strip()
    cand = re.sub(
        r"\s+(?:such as|including|and other|or|and|with|for|of|in|on|at|to|from|by)$",
        "",
        cand,
        flags=re.I,
    ).strip(" ,;:-–—")
    if cand and cand[-1] not in ".!?。！？\"”’)]":
        cand += "。" if re.search(r"[\u4e00-\u9fff]", cand) else "."
    return cand


def sanitize_editorial_text_fields(item: Dict[str, Any], clean_lead: str = "") -> bool:
    """Scrub promo/disclaimer/caption/glued-prefix/truncation leaks across item text fields."""
    if not isinstance(item, dict):
        return False
    changed = False
    cat = str(item.get("category") or "news").strip().lower()

    def _clean_line(raw: str, is_zh: bool = False) -> str:
        t = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", str(raw or "").replace("\U0001d54f", "X"))
        if is_zh:
            t = re.sub(r"𝕏\s*\(Twitter\)", "X", t, flags=re.I).replace("𝕏", "X")
        t = strip_glued_editorial_prefixes(t)
        t = re.sub(r"([。！？]){2,}", r"\1", t)
        return t.strip()

    def _is_noise_para(t: str) -> bool:
        if not t:
            return True
        return bool(
            is_reversed_antiscrape_text(t)
            or _NEWSLETTER_PROMO_UNION.search(t)
            or _PAYWALL_LOGIN_UNION.search(t)
            or _WATERMARK_CLI_UNION.search(t)
            or any(rx.search(t) for rx in PHOTO_CAPTION_INDICATORS)
        )

    # 1. Clean English & Chinese paragraph arrays (migrating inline image credits out of body -> cover caption)
    def _capture_cover_credit(raw_text: str, is_zh_cap: bool = False) -> str:
        nonlocal changed
        cleaned_txt, found_credits = extract_and_strip_image_credits(raw_text)
        if found_credits:
            cap_key = "image_caption_zh" if is_zh_cap else "image_caption"
            existing = str(item.get(cap_key) or "").strip()
            if not existing:
                item[cap_key] = found_credits[0]
            changed = True
        return cleaned_txt

    clean_en_paras: List[str] = []
    if isinstance(item.get("paragraphs"), list):
        orig_en = list(item["paragraphs"])
        tmp_en: List[str] = []
        for idx_p, p in enumerate(orig_en):
            cp = _clean_line(_capture_cover_credit(str(p), is_zh_cap=False))
            if _is_noise_para(cp):
                continue
            if is_truncated_paragraph(cp) and idx_p >= max(0, len(orig_en) - 2):
                continue
            tmp_en.append(cp)
        clean_en_paras = tmp_en
        if tmp_en != orig_en:
            item["paragraphs"] = tmp_en
            if tmp_en:
                item["article_content"] = "\n\n".join(tmp_en)
                if "article_content_en" in item:
                    item["article_content_en"] = item["article_content"]
                item["lead_paragraph"] = tmp_en[0]
            changed = True

    clean_zh_paras: List[str] = []
    if isinstance(item.get("paragraphs_zh"), list):
        orig_zh = list(item["paragraphs_zh"])
        tmp_zh: List[str] = []
        for idx_p, p in enumerate(orig_zh):
            cp = _clean_line(_capture_cover_credit(str(p), is_zh_cap=True), is_zh=True)
            if _is_noise_para(cp):
                continue
            if is_truncated_paragraph(cp) and idx_p >= max(0, len(orig_zh) - 2):
                continue
            tmp_zh.append(cp)
        clean_zh_paras = tmp_zh
        if tmp_zh != orig_zh:
            item["paragraphs_zh"] = tmp_zh
            if tmp_zh:
                item["article_content_zh"] = "\n\n".join(tmp_zh)
            changed = True

    # Also clean block body strings when list paragraphs aren't authoritative or still contain noise
    for body_key, is_zh_k in (
        ("article_content", False),
        ("article_content_en", False),
        ("article_content_zh", True),
        ("full_text", False),
        ("full_text_en", False),
        ("full_text_zh", True),
    ):
        raw_b = item.get(body_key)
        if isinstance(raw_b, str) and raw_b.strip():
            kept_b: List[str] = []
            parts_b = [ln.strip() for ln in re.split(r"\n{2,}|\n", raw_b) if ln.strip()]
            for ln in parts_b:
                cln = _clean_line(_capture_cover_credit(ln, is_zh_cap=is_zh_k), is_zh=is_zh_k)
                if not _is_noise_para(cln):
                    kept_b.append(cln)
            rebuilt_b = "\n\n".join(kept_b)
            if rebuilt_b != raw_b:
                item[body_key] = rebuilt_b
                changed = True

    effective_lead = (clean_en_paras[0] if clean_en_paras else clean_lead) or ""
    effective_zh_lead = clean_zh_paras[0] if clean_zh_paras else ""

    # 2. Clean titles
    for tk, is_zh_t in (("title", False), ("title_en", False), ("title_zh", True)):
        tv = item.get(tk)
        if isinstance(tv, str) and tv.strip():
            ctv = _clean_line(tv, is_zh=is_zh_t)
            if ctv != tv:
                item[tk] = ctv
                changed = True

    # 3. Clean summaries & snippet
    for sk, is_zh_s in (("content_snippet", False), ("summary_en", False), ("summary_zh", True), ("lead_paragraph", False)):
        sv = item.get(sk)
        if not isinstance(sv, str) or not sv.strip():
            continue
        csv = _clean_line(sv, is_zh=is_zh_s)
        if cat == "videos":
            csv = re.sub(r"https?://\S+", "", csv)
            csv = re.sub(
                r"(?:分享人工智能的最新新闻和进展\s*)?(?:发现更多|🛠️?\s*探索人工智能工具和新闻|📰?\s*每周通讯|社交|Weekly\s+Newsletter|Follow\s+me)\s*[:：]?.*$",
                "",
                csv,
                flags=re.I | re.S,
            ).strip()
            csv = re.sub(
                r"(?:免费下载\s+.{0,40}?\s*)?(?:GitHub\s*[:：]\s*)?(?:在\s*Twitter\s*上关注我\s*[-–—]?\s*)?订阅我\s*$",
                "",
                csv,
                flags=re.I,
            ).strip()
            if len(csv) < 12 and is_zh_s:
                author = str(item.get("author") or "YouTube").strip()
                csv = f"{author} 深度实操拆解：全方位演示前沿技术架构、代码实测与核心工作流落地指南。"
        bad_trunc = bool(re.search(r"(?:\.\.\.|…)\s*$", csv)) or is_truncated_paragraph(csv)
        is_caption_summary = bool(re.search(r"\bREUTERS/[A-Z][A-Za-z\s.\-']+/(?:File\s+Photo|Illustration|File)\b", sv, re.I))
        if is_caption_summary or _is_bad_editorial_text(csv) or _is_noise_para(csv):
            fb = effective_zh_lead if is_zh_s else effective_lead
            csv = _trim_to_complete_sentence(fb, 280) if fb else ""
        elif bad_trunc:
            fb = (effective_zh_lead if is_zh_s else effective_lead)
            if fb and not bool(re.search(r"(?:\.\.\.|…)\s*$", fb)) and len(fb) >= 40:
                csv = _trim_to_complete_sentence(fb, 280)
            else:
                csv = _trim_to_complete_sentence(csv, 280)
        if csv != sv:
            item[sk] = csv
            changed = True

    # 4. Clean bullets & ai_analysis
    for bk, is_zh_b in (("fact_bullets_en", False), ("fact_bullets_zh", True)):
        blist = item.get(bk)
        if isinstance(blist, list):
            new_b: List[str] = []
            for b in blist:
                cb = _clean_line(str(b), is_zh=is_zh_b)
                if cb and not _is_noise_para(cb):
                    new_b.append(cb)
            if new_b != blist:
                item[bk] = new_b
                changed = True

    ana = item.get("ai_analysis")
    if isinstance(ana, dict):
        for ak, is_zh_a in (("briefing_en", False), ("briefing_zh", True), ("insight_en", False), ("insight_zh", True), ("digest_en", False), ("digest_zh", True)):
            av = ana.get(ak)
            if isinstance(av, str) and av.strip():
                cav = _clean_line(av, is_zh=is_zh_a)
                if _is_bad_editorial_text(cav) or _is_noise_para(cav):
                    fb = effective_zh_lead if is_zh_a else effective_lead
                    cav = _trim_to_complete_sentence(fb, 280) if (ak.startswith("briefing") and fb) else ""
                elif re.search(r"(?:\.\.\.|…)\s*$", cav):
                    cav = _trim_to_complete_sentence(cav, 280)
                if cav != av:
                    ana[ak] = cav
                    changed = True

    return changed


ROUNDUP_TITLE_RES = [
    re.compile(r"^\s*https?://\S+", re.I),
    re.compile(r"\b(?:news_sitemap|sitemap)\.xml\b", re.I),
    re.compile(r"\b(?:pornhub|porn\s+king|aylo\s+defaults)\b", re.I),
    re.compile(r"^\s*ask\s+hn\s*:.*\b(?:non[- ]?ai\s+frontpage|when\s+was\s+(?:the\s+)?last\s+time|how\s+are\s+you\s+hoping\s+to\s+build\s+a\s+business|where\s+did\s+you\s+move\s+to\s+from|stop\s+using\s+claude\s+at\s+work|lead\s+us\s+to\s+a\s+dystopia|what\s+is\s+your\s+experience\s+with)\b", re.I),
    re.compile(r"^\s*the\s+download\s*:", re.I),
    re.compile(r"^\s*roundtables?\s*:", re.I),
    re.compile(r"^\s*research\s+reports?\s*$", re.I),
    re.compile(r"^\s*(?:morning|evening|daily|weekly)\s+(?:briefing|digest|roundup|wrap|links)\s*:", re.I),
    re.compile(r"^\s*(?:firstft|morning\s+bid|need\s+to\s+know|term\s+sheet|strictlyvc|axios\s+(?:ai\+|pro\s+rata)|the\s+information\s+briefing)\s*:", re.I),
    re.compile(r"^\s*also\s+in\s+today[’']s\s+newsletter\s*:", re.I),
    re.compile(r"\b(?:daily|weekly|weekend)\s+(?:link\s+)?(?:roundup|digest|briefing|wrap-?up)\b", re.I),
    re.compile(r"\b(?:what\s+we['’]re\s+reading|the\s+must-?reads|links?\s+we\s+love)\b", re.I),
    re.compile(r"^\s*(?:sponsored|partner\s+content|paid\s+post|advertorial|webinar|live\s+event)\s*:", re.I),
    re.compile(r"\b(?:cyber\s+(?:monday|sale)|black\s+friday|prime\s+day)\b.*\b(?:deal|deals|sale|save|off|discount)\b", re.I),
    re.compile(r"^\s*best\s+.{0,60}\bdeals?\b", re.I),
    re.compile(r"\bevent,\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}\s+in\s+[A-Z]", re.I),
    re.compile(r"\bmost\s+popular\s+stories\s+of\s+20\d{2}\b", re.I),
    re.compile(r"\b(?:top\s+global\s+enterprise\s+ai\s+leaders|annual\s+summit)\b.{0,60}\bannual\s+summit\b", re.I),
    # 2026-12-29 audit hardening: newsroom job postings & non-English German decoder duplicates
    re.compile(r"^\s*(?:senior|staff|lead|principal|associate|deputy|managing|chief)?\s*(?:reporter|writer|editor|correspondent|producer|engineer|product\s+manager|designer|researcher)\s*,\s+[A-Z]", re.I),
    re.compile(r"\b(?:now\s+hiring|job\s+opening|join\s+our\s+team|we['’]re\s+hiring)\b", re.I),
    re.compile(r"\b(?:forscher|warum\s+erst|umkrempeln|k[öo]nnte\s+die\s+wirtschaft|k[üu]nstliche\s+intelligenz)\b", re.I),
    # 2026-12-31 audit hardening: Barron's ETF/Stock overview quote cards, commercial risk ratings & holiday-hours FAQ stubs
    re.compile(r"\betf\s+overview\s*\([a-z0-9.\-]{2,10}\)\s*$", re.I),
    re.compile(r"\bstock\s+overview\s*\([^)]{2,25}\)\s*$", re.I),
    re.compile(r"\brisk\s+rating\s*:\s*grade\s+[a-f][+-]?\s*$", re.I),
    re.compile(r"^\s*is\s+the\s+stock\s+market\s+open\s+on\b", re.I),
    # 2027-01-02 accuracy audit hardening: old throwback essays (e.g. HN "(2024)") & paid investor conference PRs
    re.compile(r"\((?:19\d{2}|20[01]\d|202[0-4])\)\s*$"),
    re.compile(r"\b(?:meet\s+investors\s+at\s+the\s+\d+(?:st|nd|rd|th)\s+annual|annual\s+.{2,35}\s+discovery\s+conference)\b", re.I),
]

ROUNDUP_URL_RES = [
    re.compile(r"/the-download-", re.I),
    re.compile(r"/roundtables?-", re.I),
    re.compile(r"/research-reports/?$", re.I),
    re.compile(r"/pricing/?$", re.I),
    re.compile(r"/(?:sponsored|partner-content|brand-studio|paid-post|advertorial|webinars?|deals)/", re.I),
    re.compile(r"theblock\.co/newsletters/", re.I),
    re.compile(r"/convert/[a-z0-9-]+(?:/|$)", re.I),
    re.compile(r"/news-release/", re.I),
    re.compile(r"/news/newsletters?/|/newsletters/20\d{2}/", re.I),
    re.compile(r"/news_sitemap\.xml|pornhub", re.I),
    re.compile(r"technologyreview\.com/2026/11/16/(?:1148565|1146070)/", re.I),
    # 2026-12-29 audit hardening: job postings & German duplicate slugs on the-decoder.com
    re.compile(r"/(?:careers?|jobs?|open-positions?|senior-reporter-|staff-writer-)(?:/|$|-)", re.I),
    re.compile(r"the-decoder\.com/[^/]*(?:forscher|warum|koordination|umkrempeln|k[öo]nnte|k[üu]nstliche)", re.I),
    # 2026-12-31 audit hardening: Barron's ETF quote/fund overview pages
    re.compile(r"/market-data/funds/", re.I),
]

ROUNDUP_BODY_RES = [
    re.compile(r"this\s+is\s+today['’]s\s+edition\s+of\s+the\s+download", re.I),
    re.compile(r"i['’]ve\s+combed\s+the\s+internet\s+to\s+find\s+you", re.I),
    re.compile(r"this\s+content\s+was\s+produced\s+by\b.{0,160}\bnot\s+written\s+by\b", re.I | re.S),
    re.compile(r"\bnot\s+written\s+by\s+.{0,60}editorial\s+staff\b", re.I),
    re.compile(r"only\s+available\s+to\s+mit\s+technology\s+review\s+subscribers\.\s*$", re.I),
    re.compile(r"\b(?:sponsored\s+content|paid\s+post|partner\s+content)\b.{0,80}\b(?:produced\s+by|advertiser|brand\s+studio)\b", re.I),
    re.compile(r"\ball\s+claude\s+features,\s*plus\s+more\s+usage\s+than\s+pro\b", re.I),
    re.compile(r"\bthis\s+is\s+a\s+paid\s+press\s+release\b", re.I),
    re.compile(r"\bcontact\s+the\s+press\s+release\s+distributor\s+directly\b", re.I),
    re.compile(r"\b(?:this\s+is\s+the\s+(?:title|headline)\s+(?:of|for)\s+(?:a|the)\s+native\s+ad|这是原生广告的标题)\b", re.I),
    re.compile(r"\bwe\s+may\s+earn\s+revenue\s+from\s+the\s+products\s+available\s+on\s+this\s+page\b", re.I),
    re.compile(r"\bshould\s+you\s+buy\s+stock\s+in\s+.{2,80}\s+right\s+now\?", re.I),
    re.compile(r"\bthe\s+motley\s+fool\s+stock\s+advisor\s+analyst\s+team\b", re.I),
    re.compile(r"\bits\s+full\s+text\s+sits\s+behind\s+a\s+paywall\b|\bcould\s+not\s+be\s+read\s+for\s+this\s+piece\b", re.I),
    re.compile(r"\byou\s+are\s+reading\s+a\s+free\s+article\s+with\s+opinions\s+that\s+may\s+differ\s+from\b", re.I),
    re.compile(r"\bthis\s+page\s+is\s+investify['’]s\s+own\s+summary\b|\blog\s+in\s+to\s+read\s+the\s+full\s+article\s+in\s+the\s+investify\s+reader\b", re.I),
    re.compile(r"--\s*\(\s*(?:BUSINESS\s+WIRE|PR\s+NEWSWIRE|GLOBENEWSWIRE|ACCESSWIRE)\s*\)\s*--", re.I),
    re.compile(r"\bthis\s+press\s+release\s+features\s+multimedia\.\s*view\s+the\s+full\s+release\s+here\b", re.I),
    re.compile(r"\bview\s+source\s+version\s+on\s+(?:businesswire|prnewswire|globenewswire)\.com\b", re.I),
    re.compile(r"\bhello\s+and\s+welcome\s+to\s+the\s+newsletter,\s+a\s+grab\s+bag\s+of\s+daily\s+content\b", re.I),
    re.compile(r"\bin\s+our\s+subscriber-only\s+series,\s*roundtables\b", re.I),
    re.compile(r"\bthis\s+article\s+originally\s+appeared\s+on\s+moneywise\.com\b", re.I),
    re.compile(r"^\s*the\s+morning\s+bull\s*[-–—]\s*[a-z\s]{0,20}market\s+morning\s+update\b", re.I),
    re.compile(r"\bthis\s+score\s+is\s+generated\s+through\s+ai-driven\s+analysis\b", re.I),
    # 2027-01-02 accuracy audit hardening: B2i Digital / paid microcap investor conference PR releases
    re.compile(r"\bb2i\s+digital,\s*inc\.\s+announces\b|\bview\s+the\s+conference\s+page\s+and\s+company\s+profiles\s+at\s*:|\binstitutional\s+and\s+high\s+net\s+worth\s+individual\s+investors\s+can\s+apply\s+to\s+attend\b", re.I),
]

BLOCKED_TAXONOMY_CLASSES = {
    "category-download-newsletter",
    "tag-sponsored",
    "category-sponsored",
    "category-partner-content",
    "category-brand-studio",
    "tag-roundtables",
    "tag-subscriber-only",
}

# Strict link-roundup citation marker (e.g. "(Bloomberg $)", "(Reuters $)", "(Wired $)") used by aggregator newsletters
PAYWALL_DOLLAR_CITE_RE = re.compile(
    r"\((AP|Reuters|Bloomberg|CNBC|Verge|The Verge|Wired|NYT|New York Times|WSJ|FT|Financial Times|Guardian|The Guardian|Nature|TechCrunch|MIT Technology Review|Axios|BBC|CNN)\s+\$\)"
)

MULTI_OUTLET_BULLET_RE = re.compile(
    r"(?:^|\n|\+)\s*[^\n]{15,240}\((AP|Reuters|Bloomberg|CNBC|Verge|The Verge|Wired|NYT|New York Times|WSJ|FT|Financial Times|Guardian|The Guardian|Nature|TechCrunch|MIT Technology Review|Axios|BBC|CNN)(?:\s+\$)?\)"
)


def detect_low_value_roundup_or_promo(
    title: str = "",
    url: str = "",
    body: str = "",
    summary: str = "",
    classes: Optional[Iterable[str]] = None,
) -> Tuple[bool, str]:
    """
    Returns (True, reason) if the article is a link-roundup digest,
    subscriber promo hub, event teaser, deals listicle, or sponsored advertorial.
    """
    t = (title or "").strip()
    u = (url or "").strip()
    b = (body or "").strip()
    s = (summary or "").strip()

    if classes:
        cls_low = {str(c).strip().lower() for c in classes if c}
        hit_cls = cls_low.intersection(BLOCKED_TAXONOMY_CLASSES)
        if hit_cls:
            return True, f"taxonomy:{sorted(hit_cls)[0]}"

    for rx in ROUNDUP_TITLE_RES:
        if t and rx.search(t):
            return True, f"title:{rx.pattern}"

    for rx in ROUNDUP_URL_RES:
        if u and rx.search(u):
            return True, f"url:{rx.pattern}"

    combined_text = f"{s}\n{b}"
    for rx in ROUNDUP_BODY_RES:
        if combined_text and rx.search(combined_text):
            return True, f"body:{rx.pattern}"

    # Multi-outlet link-aggregation bullet check: >=3 DISTINCT news outlets cited in newsletter bullet/paywall-dollar style
    # (Never triggers on a single-publisher investigative article URL unless it has >=2 paywall-dollar roundup markers like `(Bloomberg $)` `(Reuters $)`)
    if b:
        dollar_outlets = {m.group(1).lower() for m in PAYWALL_DOLLAR_CITE_RE.finditer(b)}
        if len(dollar_outlets) >= 2:
            return True, f"multi_outlet_dollar_roundup:{len(dollar_outlets)}"
        bullet_outlets = {m.group(1).lower() for m in MULTI_OUTLET_BULLET_RE.finditer(b)}
        if len(bullet_outlets) >= 4 and not re.search(r"/(?:news/)?articles/", u, re.I):
            return True, f"multi_outlet_roundup:{len(bullet_outlets)}"

    return False, ""


def is_low_value_roundup_or_promo(
    title: str = "",
    url: str = "",
    body: str = "",
    summary: str = "",
    classes: Optional[Iterable[str]] = None,
) -> bool:
    flagged, _ = detect_low_value_roundup_or_promo(
        title=title, url=url, body=body, summary=summary, classes=classes
    )
    return flagged


# =========================================================================
# Photo Caption, Credit & Newsletter Boilerplate Pure Filters
# =========================================================================

PHOTO_CAPTION_INDICATORS = [
    re.compile(r"^(?:view image in fullscreen|photograph:|photo:|credit:|image:|illustration:|source:|caption:)\s*", re.I),
    re.compile(r"\b(?:photograph|photo|credit|image|illustration):\s*[A-Za-z0-9\s,\./\-]{3,60}$", re.I),
    re.compile(r"\b(?:in a|in this)\s+(?:company\s+)?(?:handout\s+)?(?:portrait|photo(?:graph)?)\s+released by\b", re.I),
    re.compile(r"^(?:file photo|archive photo|handout photo|editorial image|stock photo):?\s*", re.I),
    re.compile(r"^(?:photo\s+by|image\s+courtesy\s+of|courtesy\s+of)\s+[A-Za-z0-9\s,\./\-]{3,60}$", re.I),
    re.compile(r"\b(?:image|photo|illustration|chart|graphic)\s+courtesy\s+of\b", re.I),
    re.compile(r"\bREUTERS/[A-Z][A-Za-z\s,\.\-]{2,40}(?:/(?:File\s+Photo|Illustration|File))?(?:\s*\([^)]{0,160}\))?\s*$", re.I),
    re.compile(r"\bREUTERS/[A-Z][A-Za-z\s.\-']+/(?:File\s+Photo|Illustration)\b", re.I),
    re.compile(r"\|\s*(?:Bloomberg|Reuters|Getty Images|AP Photo)\b(?:\s+By\s+[A-Za-z\s,\.\-&]{3,60})?$", re.I),
    re.compile(r",?\s*in a (?:company\s+)?(?:handout\s+)?portrait released by the company(?:\s+in\s+\d{4})?(?:\.|$)", re.I),
    re.compile(r",?\s*in a (?:company\s+)?(?:handout\s+)?photo(?:graph)?(?:\s+released by\s+.*?)?(?:\.|$)", re.I),
    re.compile(r"^\s*shown (?:here\s+)?(?:in|at|during)\s+.*?(?:\.|$)", re.I),
    # Chinese photo credit / caption indicators
    re.compile(r"(?:公司\d{4}年发布的肖像照|资料照片|资料图片|新华社发|法新社图|视觉中国供图|路透社图|封面配图|正文配图)"),
    re.compile(r"[（\(](?:资料图片|资料照片|供图|视觉中国|新华社发|法新社|路透社|Getty Images)[）\)]\s*$", re.I),
    re.compile(r"^(?:摄影|供图|来源|制图|图源)[：:]\s*"),
    re.compile(r"^(?:图为|图说|配图|照片显示|肖像照|插图)[：:\s]"),
    re.compile(r"^(?:全屏查看图片|全屏查看图像|查看全屏图片)"),
    re.compile(r"^\s*[（\(]?\s*(?:图片来源|摄影|图据)\s*[:：].{2,80}[）\)]?\s*$"),
    re.compile(r"^\s*[（\(]?[^()（）]{2,50}/\s*(?:AFP|Getty Images|Bloomberg|Reuters|AP Photo|Shutterstock|EPA|EyePress|NurPhoto)[^()（）]{0,40}[）\)]\s*$", re.I),
    re.compile(r"^\s*FROM\s+LEFT\s+TO\s+RIGHT\s*:", re.I),
    re.compile(r"official\s+logo\s*\(\s*public\s+domain[^)]*\)\s*[—–\-]\s*.{2,40}brand\s+treatment", re.I),
    # 2027-01-02 accuracy audit hardening: Reuters slideshow counter+byline headers & Guardian inline Photograph: captions
    re.compile(r"\b\d+\s*/\s*\d+\b.{0,220}\bREUTERS/[A-Za-z\s.\-']+.*?\b\d+\s+min\s+read\b", re.I),
    re.compile(r"\bPhotograph\s*:\s*[A-Za-z\s.\-']+\s*/\s*(?:ISNA|AFP|Getty|Reuters|AP|Bloomberg|Shutterstock|EPA|PA)\b", re.I),
]

NEWSLETTER_PROMO_INDICATORS = [
    re.compile(r"^(?:get the most important|sign up for|subscribe to|read more about|listen to|follow us on).*?(?:inbox|newsletter|podcast|updates)", re.I),
    re.compile(r"^welcome to\s+.{2,60},\s*a\s+(?:daily|weekly|biweekly|monthly)\s+newsletter\s+by\b", re.I),
    re.compile(r"\bsign up for our newsletters?\s+with\s+product\s+updates\b", re.I),
    re.compile(r"\bin your inbox each week\.?$", re.I),
    re.compile(r"^(?:to receive this newsletter in your inbox|delivered directly to your inbox)", re.I),
    re.compile(r"^(?:sign up for the \w+ newsletter|get our newsletter|for all daily .{0,60} subscribe to\b)", re.I),
    re.compile(r"^(?:this article was originally published on|read the original article on)", re.I),
    re.compile(r"\bstay updated with notifications for breaking news\b", re.I),
    re.compile(r"\bjoin our channel for the top reads\b", re.I),
    re.compile(r"\bmore from\s+ndtv\s+profit\b", re.I),
    re.compile(r"\bthe\s+week['’]s\s+biggest\s+stories\s+in\s+tech,\s*gaming\s+and\s+security,\s*in\s+one\s+email\b", re.I),
    re.compile(r"\bin a time of both misinformation and too much information.{0,80}subscrib", re.I),
    re.compile(r"\bthis\s+is\s+a\s+paid\s+press\s+release\b", re.I),
    re.compile(r"\bcontact\s+the\s+press\s+release\s+distributor\s+directly\b", re.I),
    re.compile(r"\bthe\s+above\s+button\s+links\s+to\s+coinbase\b", re.I),
    re.compile(r"\bcoinbase\s+pays\s+us\s+for\s+certain\s+activity\b", re.I),
    re.compile(r"\bprices\s+displayed\s+are\s+informational\b", re.I),
    re.compile(r"\byahoo\s+finance\s+is\s+not\s+a\s+broker-?dealer\b", re.I),
    re.compile(r"\bour\s+ai\s+stock\s+portfolio\s+is\s+beating\s+the\s+s&p\s*500\b", re.I),
    re.compile(r"\bexclusive\s+for\s+yahoo\b", re.I),
    re.compile(r"\bstop\s+chasing\s+stocks\s+after\s+they['’]ve\s+already\s+rallied\b", re.I),
    re.compile(r"\byahoo!?\s*finance\s+readers\s+get\s+an\s+extra\b", re.I),
    re.compile(r"\bfind\s+your\s+next\s+investment\s+opportunity\s+with\s+ai\s+stock\s+picks\b", re.I),
    re.compile(r"^\s*(?:additional\s+)?reporting\s+by\b.{0,180}\bediting\s+by\b", re.I),
    re.compile(r"^\s*write\s+to\s+[^@\n]{2,60}\s+at\s+[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I),
    re.compile(r"^\s*(?:watch\s+now|also\s+read|read\s+more|related\s+stories|recommended\s+for\s+you)\s*[:：]\s*.{0,180}$", re.I),
    re.compile(r"^(?:每周在您的收件箱中获取|订阅我们的通讯|点击订阅|更多报道请关注|本文最初发表于|阅读原文请访问|第一时间获取突发新闻通知|加入我们的频道获取每日精选)"),
    re.compile(r"we respect your privacy[.\s]+unsubscribe anytime\.?", re.I),
    re.compile(r"^\s*disclosure\s*:\s*this article was edited by\b", re.I),
    re.compile(r"for more information on how we create and review content,?\s*see our editorial policy", re.I),
    re.compile(r"(?:click here to stay updated|want more\s+.{2,60}?\s+stories\?\s*click here|get the latest\s+.{2,50}?\s+in your inbox)", re.I),
    re.compile(r"tradersunion\.com|traders\s*union\s*\(tradersunion", re.I),
    re.compile(r"(?:seeking\s*alpha|motley\s*fool)\s*(?:provides content for informational purposes|does not provide|网站上的信息仅供参考|提供的内容仅供信息参考|不构成投资)", re.I),
    re.compile(r"(?:forex market,?\s*cfd and cryptocurrency trading involves high risks|all the services on the tradersunion\.com website are free|trading in the forex and cfd market)", re.I),
    re.compile(r"(?:^|[。！？\.\n]\s*)(?:免责声明|disclaimer)\s*[:：]\s*(?:seeking alpha|tradersunion|我们建议投资者|the information on|for informational purposes)", re.I),
    re.compile(r"\balso in today[’']s newsletter\s*:", re.I),
    re.compile(r"if you want to subscribe for free to get every episode,\s*here[’']s how\s*:?", re.I),
    re.compile(r"agree to .{1,40}(?:terms of service|user agreement)\s+and\s+privacy\s+policy\s+including\s+receiving\s+email\s+updates", re.I),
    re.compile(r"^\s*(?:read more from google\.?|继续阅读|查看更多推荐)\s*$", re.I),
    re.compile(r"^\s*(?:weekly\s+newsletter|explore\s+ai\s+tools|每周通讯|探索人工智能工具和新闻)\s*[:：]\s*https?://", re.I),
    re.compile(r"^\s*(?:world\s+china\s+japan|世界\s+中国\s+日本)", re.I),
    re.compile(r"world\s+china\s+japan\s+india\s+south\s+korea(?:\s+indonesia|\s+taiwan)?\b", re.I),
    re.compile(r"世界\s+中国\s+日本\s+印度\s+韩国\s+(?:印尼|印度尼西亚)"),
    # 2026-12-20 hardened ad / commission / newsletter / stock-tip / syndication rules
    re.compile(r"\bmay\s+earn\s+commission\s+or\s+revenue\s+on\s+some\s+items\b", re.I),
    re.compile(r"\bbenzinga\s+and\s+yahoo\s+finance\b", re.I),
    re.compile(r"\b(?:should\s+you\s+buy\s+stock\s+in\b.{0,80}\bright\s+now\?|before\s+you\s+buy\s+stock\s+in\b|the\s+motley\s+fool\s+stock\s+advisor\b)", re.I),
    re.compile(r"\b(?:explore\s+kitco.{0,60}sponsored\s+by|click\s+here\s+to\s+read\s+more\.?\s*[（\(]sponsored[）\)]|点击此处阅读更多[。.]?\s*[（\(]赞助[）\)])\b", re.I),
    re.compile(r"(?:这是原生广告的标题|最重要新闻的免费每日摘要|免费将\s*stocktwits\s*每日速递发送至您的收件箱|您现在可以订阅我们的.{0,30}whatsapp\s*频道|追踪\s*sensex\s*和\s*nifty)", re.I),
    re.compile(r"\bfor\s+more\s+information,?\s*contact\s+sales@[\w.-]+\b", re.I),
    re.compile(r"\bdelivered\s+to\s+your\s+inbox(?:\s+each\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|day|week)|\.\s*free\b)", re.I),
    re.compile(r"\bby\s+signing\s+up,?\s+you\s+will\s+receive\b", re.I),
    re.compile(r"\bagree\s+to\s+our\s+terms\s+and\s+conditions\s*(?:&|and)\s*privacy\s+policy\b", re.I),
    re.compile(r"\bsubscribe\s+to\s+(?:get\s+.{0,40}\s+newsletter|our\s+.{0,35}\s+whatsapp\s+channel)\b", re.I),
    re.compile(r"\bthe\s+block\s+newsletters\s+here\b", re.I),
    re.compile(r"\bfollow\s+[A-Z][a-zA-Z\s]{1,35}\s+on\s+x\s+(?:at\s+@[\w_]+|for\s+more\s+updates)\b", re.I),
    re.compile(r"\bthis\s+story\s+was\s+originally\s+published\b", re.I),
    re.compile(r"\bthis\s+blog\s+post\s+was\s+written\s+by\b", re.I),
    re.compile(r"\bwritten\s+by\s+our\s+analysts\.\s*both\s+market-?open\s+notes\b", re.I),
    re.compile(r"\bget\s+the\s+admissions\s+edge\s+with\b", re.I),
    re.compile(r"\bphoto\s+by\s+[^.\n]{2,60}\s+photography\.\s*visit\s+(?:his|her|their)\s+personal\s+website\b", re.I),
    re.compile(r"\bcourtesy\s+of\s+[^.\n]{2,60}\.\s*screengrab\s+from\b", re.I),
    re.compile(r"\bmissed\s+nvidia\s+in\s+2009\?\s*this\s+rare\s+signal\s+is\s+flashing\s+again\b", re.I),
    re.compile(r"2009\s*年错过了英伟达[？?]\s*这个罕见的信号再次闪现|错过了\s*2009\s*年的英伟达[？?]", re.I),
    re.compile(r"\bfor\s+the\s+first\s+time\s+in\s+years,\s*that\s+same\s+[“\"']total\s+conviction[”\"']\s+signal\b", re.I),
    re.compile(r"在\s*X\s*平台上关注\s*[^。，,\n]{2,50}?\s*(?:，|,)?\s*并在\s*Instagram\s*上关注", re.I),
    re.compile(r"^\s*follow\s+[^.\n]{2,60}\s+on\s+x\s+@[\w_]+\s+and\s+on\s+instagram\.?\s*$", re.I),
    # 2026-12-21 live crawl audit hardening: native ads, Mint Premium gift, newsletter/email/telegram promos, AI disclaimers, bios & comments headers
    re.compile(r"\bthis\s+is\s+the\s+title\s+for\s+the\s+native\s+ad\b", re.I),
    re.compile(r"\ba\s+free\s+daily\s+digest\s+of\s+the\s+news\s+that\s+matters\s+most\b", re.I),
    re.compile(r"\bthis\s+is\s+a\s+mint\s+premium\s+article\s+gifted\s+to\s+you\b|\bsubscribe\s+to\s+enjoy\s+similar\s+stories\b", re.I),
    re.compile(r"这是赠送给您的\s*mint\s*premium\s*文章|订阅以享受类似的故事", re.I),
    re.compile(r"\bthe\s+following\s+article\s+is\s+adapted\s+from\s+the\s+block['’]s\s+newsletter\b", re.I),
    re.compile(r"^\s*in\s+today['’]s\s+newsletter,\s+", re.I),
    re.compile(r"^\s*happy\s+(?:monday|tuesday|wednesday|thursday|friday)!\s+.{0,80}(?:trading|bitcoin|ether|market)", re.I),
    re.compile(r"\bsubscribe\s+to\s+the\s+[\w\s\-]{2,30}\s+email\s+briefing\b", re.I),
    re.compile(r"\bquestions\s+or\s+comments\?\s*hit\s+us\s+up\s+at\b|\bwe\s+really\s+do\s+read\s+every\s+email!\b", re.I),
    re.compile(r"\bspotted\s+something\s+we\s+should\s+include\s+next\s+week\?\s*let\s+us\s+know\s+at\b", re.I),
    re.compile(r"\bthis\s+is\s+an\s+edition\s+of\s+[^.\n]{3,90}\s+newsletter\.\s*read\s+previous\s+newsletters\s+here\b", re.I),
    re.compile(r"\bfor\s+all\s+the\s+latest\s+headlines,?\s*follow\s+our\s+google\s+news\s+channel\b", re.I),
    re.compile(r"获取最新头条新闻[，,]\s*请在线或通过应用程序关注我们的谷歌新闻频道"),
    re.compile(r"\bsubscribe\s+to\s+our\s+telegram\s+feeds\b|\betmarkets\.com\s+is\s+now\s+on\s+telegram\b|\bsubscribe\s+to\s+et\s+prime\b|\blisten\s+to\s+this\s+article\s+in\s+summarized\s+format\b", re.I),
    re.compile(r"阅读全文\s*→\s*免费阅读|每个工作日提供欧盟和美国市场开盘简报"),
    re.compile(r"\bare\s+ai-generated\s+and\s+reviewed\s+by\s+[^.\n]{2,40}\s+editorial\s+team\b|\bfor\s+educational\s+purposes\s+and\s+does\s+not\s+constitute\s+investment\s+advice\b", re.I),
    re.compile(r"由\s*ai\s*生成并由[^。]{2,35}编辑团队审核|内容仅供教育目的[，,]并不构成投资建议", re.I),
    re.compile(r"\binsider\s+monkey['’]s\s+quarterly\s+newsletter\s+strategy\b", re.I),
    re.compile(r"^\s*sponsored\s+by\s+[A-Z]", re.I),
    re.compile(r"\bwe\s+may\s+earn\s+revenue\s+from\s+the\s+products\s+available\s+on\s+this\s+page\b", re.I),
    re.compile(r"加入我们的\s*whatsapp\s*频道", re.I),
    re.compile(r"^\s*###\s*comments\s+on\s+", re.I),
    re.compile(r"\bmore\s+than\s+\d+\s+years\s+of\s+experience\s+in\s+tech\s+journalism\b", re.I),
    re.compile(r"\bread\s+everything\s+else\s+i\s+have\s+written\b", re.I),
    re.compile(r"\b(?:technology|senior|executive|managing)\s+(?:editor|writer|reporter)\s+(?:for|of|at)\s+[^.\n]{2,40},\s*based\s+in\s+(?:san\s+francisco|new\s+york|nyc|london|berlin)\.", re.I),
    # 2026-12-22 48h audit hardening: Axios footer, WSJ Read Next/native ads, donation begs, Investify/Kalkine/Newsquawk, CNA games, YouTube cookie nag, VB guest post
    re.compile(r"\bexplore\s+axios\s+newsletters\b|\bsms\s*\(opens\s+in\s+new\s+window\)\s+facebook\s*\(opens\s+in\s+new\s+window\)", re.I),
    re.compile(r"关于\s*axios\s+与我们一起做广告|axios\s+media\s+inc\.?[，,]?\s*20\d{2}", re.I),
    re.compile(r"^\s*read\s+next\s*:\s*.{0,220}$", re.I),
    re.compile(r"\bsubscribe\s+to\s+our\s+chief\s+editor['’]s\s+week\s+in\s+review\b", re.I),
    re.compile(r"\bno\s+account\s+needed\.\s*unsubscribe\s+any\s*time\b|\byou\s+can\s+update\s+your\s+preferences\s+or\s+unsubscribe\s+at\s+any\s+time\b", re.I),
    re.compile(r"\bplease\s+read\s+our\s+commenting\s+guidelines\s+before\s+commenting\b", re.I),
    re.compile(r"\bwe\s+do\s+not\s+have\s+paywalls,\s*advertisers\s+or\s+owners\b|\bwe\s+rely\s+on\s+your\s+support\s+for\s+our\s+independence\b|\bfair\s+observer\s+has\s+been\s+free,\s*fair\s+and\s+independent\b|\bnonprofit\s+journalism\s+takes\s+guts\b", re.I),
    re.compile(r"\bwelcome\s+to\s+the\s+venturebeat\s+community\b|\bour\s+guest\s+posting\s+program\s+is\s+where\b|\bread\s+more\s+from\s+our\s+guest\s+post\s+program\b", re.I),
    re.compile(r"\bwelcome\s+to\s+kalkine\b|\bstart\s+your\s+7-days\s+free\s+trial\b|\bexplore\s+3\s+stock\s+ideas\s*&\s*industry\s+insights\b|\bdownload\s+free\s+report\b|\bbecome\s+a\s+kalkine\s+member\s+today\b|\brejoined\s+kalkine\s+in\b|\bkalkine\s+in\s+its\s+paid\s+research\s+reports\b", re.I),
    re.compile(r"\bget\s+psx\s+news\s+and\s+live\s+prices\s+on\s+the\s+investify\s+app\b|\binvestify\s+summarizes\s+pakistan\s+stock\s+exchange\b|\bthis\s+page\s+is\s+investify['’]s\s+own\s+summary\b", re.I),
    re.compile(r"\bfor\s+accredited\s+investors\s+looking\s+beyond\s+stocks\s+and\s+bonds\b|\bfarmtogether\s+offers\s+direct\s+access\b|\bequitymultiple\s+provides\s+access\b|\bfundrise\s+offers\s+access\s+to\s+diversified\s+private\s+real\s+estate\b|\bqnetic\s+is\s+developing\s+a\s+kinetic\s+energy\s+storage\b", re.I),
    re.compile(r"\b(?:this\s+audio\s+is\s+generated\s+by\s+an\s+ai\s+tool|cna\s+games\s+guess\s+word|spot\s+as\s+many\s+words\s+as\s+you\s+can\s+show\s+more\s+show\s+less)\b", re.I),
    re.compile(r"\bto\s+display\s+this\s+content\s+from\s+youtube,\s*you\s+must\s+enable\s+advertisement\s+tracking\b|\bone\s+of\s+your\s+browser\s+extensions\s+seems\s+to\s+be\s+blocking\s+the\s+video\s+player\b", re.I),
    re.compile(r"^\s*issued\s+on\s*:\s*\d{2}/\d{2}/\d{4}\s*-\s*\d{2}:\d{2}", re.I),
    re.compile(r"^\s*(?:newsquawk\s+staff|business\s+recorder)\s*[·•]\s*\d{1,2}\s+[A-Za-z]+\s+\d{4}", re.I),
    re.compile(r"^\s*(?:us|eu|asia)\s+market\s+open,\s*\d{1,2}\s+[A-Za-z]+,\s*\d{2}:\d{2}\s+utc\s*[·•]\s*what\s+it\s+led\s+with", re.I),
    re.compile(r"\b(?:it\s+is\s+not\s+financial\s+advice|all\s+investments\s+involve\s+risk[—–\-]\s*consider\s+independent)\b", re.I),
    re.compile(r"\bwe\s+publish\s+[\d,]+\+\s+voices\s+from\s+\d+\+\s+countries\b|\bin\s+the\s+post-truth\s+era\s+of\s+fake\s+news,\s*echo\s+chambers\b", re.I),
    re.compile(r"\b(?:both\s+market-open\s+notes,\s*eu\s+and\s+us|subscribe\s+to\s+our\s+weekly\s+briefing)\b", re.I),
    re.compile(r"\bto\s+preview\s+your\s+campaign,\s*send\s+a\s+test\s+email\b|\bdonate\s+to\s+fair\s+observer\b|\bgo\s+to\s+benevity\s+or\s+any\s+other\s+portal\b", re.I),
    re.compile(r"^\s*(?:1\.\s*be\s+respectful:\s*please\s+be\s+polite|2\.\s*comment\s+thoughtfully:|3\.\s*contribute\s+usefully:|please\s+agree\s+to\s+the\s+guidelines\s+before\s+proceeding)", re.I),
    # 2026-12-23 24h audit hardening: Business Wire/PR releases, Odd Lots/Algorithm/Roundtables/LBC/FT gift/My Alerts/U.S. News/Moneywise/UA.News/Seeking Alpha/Future commission/Reuters widget tails
    re.compile(r"--\s*\(\s*(?:BUSINESS\s+WIRE|PR\s+NEWSWIRE|GLOBENEWSWIRE|ACCESSWIRE)\s*\)\s*--|\bthis\s+press\s+release\s+features\s+multimedia\b|\bview\s+source\s+version\s+on\s+(?:businesswire|prnewswire|globenewswire)\.com\b", re.I),
    re.compile(r"\bhello\s+and\s+welcome\s+to\s+the\s+newsletter,\s+a\s+grab\s+bag\s+of\s+daily\s+content\b", re.I),
    re.compile(r"\bthis\s+story\s+originally\s+appeared\s+in\s+the\s+algorithm,\s+our\s+weekly\s+newsletter\b|\bto\s+get\s+stories\s+like\s+this\s+in\s+your\s+inbox\s+first,\s*sign\s+up\s+here\b", re.I),
    re.compile(r"\bin\s+our\s+subscriber-only\s+series,\s*roundtables\b", re.I),
    re.compile(r"\bgift\s+articles\s+to\s+anyone\s+you\s+choose\s+each\s+month\s+when\s+you\s+subscribe\b", re.I),
    re.compile(r"\bsubscribe\s+to\s+lbc\s+catch\s+up\s+plus\b", re.I),
    re.compile(r"\bsign\s+in\s+to\s+manage\s+your\s+newsletters\b|\bu\.s\.\s+news\s+staff\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", re.I),
    re.compile(r"\bua\.news\s+telegram\s+channel\b", re.I),
    re.compile(r"\bwhen\s+you\s+buy\s+through\s+links\s+on\s+our\s+articles,?.{0,80}\bmay\s+earn\s+a\s+commission\b", re.I),
    re.compile(r"\bthis\s+article\s+is\s+for\s+informational\s+purposes\s+only\s+and\s+does\s+not\s+constitute\s+investment\s+advice\b", re.I),
    re.compile(r"\bseeking\s+alpha\s+is\s+intended\s+for\s+information\s+purposes\s+only\b", re.I),
    re.compile(r"\bthis\s+article\s+originally\s+appeared\s+on\s+moneywise\.com\b", re.I),
    re.compile(r"\bsorry,\s+there\s+are\s+no\s+recent\s+results\s+for\s+popular\s+(?:images|videos|commented\s+articles)\b", re.I),
    re.compile(r"^\s*additional\s+reporting\s+by\b.{0,220}\.$", re.I),
    # 2026-12-25 24h audit hardening: The Block banner bleed, off-topic lifestyle/deal subheadings, Bloomberg sidebars
    re.compile(r"^\s*reporting\s+the\s+ai\s+industry\s+as\s+it\s+is\s+built\.?\s*$", re.I),
    re.compile(r"\bfor\s+an\s+interview\s+story,\s*click\s+here\.?\s*$", re.I),
    re.compile(r"^\s*#{1,4}\s*why\s+black\s+men\s+love\s+the\s+coach\b", re.I),
    re.compile(r"^\s*most\s+read\s+from\s+bloomberg(?:\s+businessweek)?\s*$", re.I),
    re.compile(r"^\s*--?\s*with\s+assistance\s+from\b.{0,140}\.?$", re.I),
    re.compile(r"^\s*#{1,4}\s*.*?\$\d+\.\d{2}\s*\([^)]*(?:playstation|xbox|switch|pc|steam)[^)]*\)\s*$", re.I),
    re.compile(r"^\s*#{1,4}\s*\d+\s+(?:horrific|craziest|shocking|best|worst)\s+.{0,45}\b(?:crimes|movies|gifts|deals)\b", re.I),
    re.compile(r"\bto\s+view\s+this\s+video\s+please\s+enable\s+javascript\b", re.I),
    # 2026-12-29 audit hardening: Zerohedge Durden Dispatch, WaPo inline signup, BI reporter tip-line
    re.compile(r"\bthe\s+durden\s+dispatch\s+lands\s+every\s+morning\b", re.I),
    re.compile(r"^\s*the\s+move\s+happened\s+while\s+you\s+weren['’]t\s+looking\.?\s*$", re.I),
    re.compile(r"\bfree\.\s*one\s+email\s+a\s+day\.\s*unsubscribe\s+anytime\.?", re.I),
    re.compile(r"\bsign\s+up\s+now\s+and\s+get\s+a\s+curated\s+daily\s+recap\b", re.I),
    re.compile(r"\byou['’]ve\s+enjoyed\s+several\s+articles\s+so\s+far\.\s*clearly\s+we\s+must\s+be\s+doing\s+something\s+right\b", re.I),
    re.compile(r"\bthe\s+next\s+one\s+lands\s+in\s+your\s+inbox\s+tomorrow\s+morning\b", re.I),
    re.compile(r"\b(?:news\s+and\s+advice|advice\s+and\s+tips|briefing\s+and\s+analysis)\.\s*sign\s+up\s+for\s+free\.?\s*$", re.I),
    re.compile(r"^\s*have\s+a\s+tip\?\s*contact\s+(?:this\s+reporter|our\s+reporters|us)\b", re.I),
    re.compile(r"\bover\s+text,\s*signal,\s*telegram,\s*or\s+whatsapp\s+at\s+\d{3}[\s\-]\d{3}[\s\-]\d{4}\b", re.I),
    # 2026-12-31 audit hardening: CLB bio (EN/ZH — no \b because CJK chars match \w), BNamericas promo, syndicated disclaimer, Signal tip-line, ZDNET/Reuters slogans
    re.compile(r"\beditor\s+in\s+chief\s+overseeing\s+clb\.org\.hk|clb\.org\.hk", re.I),
    re.compile(r"\bsubscribe\s+to\s+(?:the\s+leading\s+business\s+intelligence\s+platform|latin\s+america['’]s\s+most\s+trusted|bnamericas)\b", re.I),
    re.compile(r"^\s*disclaimer\s*:\s*the\s+content\s+of\s+this\s+article\s+is\s+syndicated\b", re.I),
    re.compile(r"\bfact-?checks?\s+our\s+cryptocurrency\b|\bis\s+for\s+information\s+only\s+and\s+is\s+not\s+financial\s+advice\b", re.I),
    re.compile(r"\bif\s+you\s+have\s+a\s+tip\s+you['’]d\s+like\s+to\s+share\b|\bcan\s+be\s+reached\s+on\s+signal\s+at\b", re.I),
    re.compile(r"^\s*the\s+leading\s+source\s+of\s+global\s+news\s+and\s+info\s+for\s+more\s+than\s+\d+\s+years\.?\s*$", re.I),
    re.compile(r"\bfollow\s+zdnet\s+on\s+youtube,\s*tiktok,\s*and\s+instagram\b|^\s*also:\s*\d+\s+cheap\s+gadgets\b", re.I),
    # 2026-12-31 post-Plan-A audit: Business Insider newsletter opener & subscriber boilerplate
    re.compile(r"^\s*you['’]re\s+reading\s+the\s+.{2,60}\s+edition\s+of\b", re.I),
    re.compile(r"\bsign\s+up\s+to\s+get\s+this\s+newsletter\s+in\s+your\s+inbox\b|\bsubscribers\s+get\s+the\s+full\s+edition\s+(?:daily|weekly)\b", re.I),
    # 2027-01-02 accuracy audit hardening: AP template header, CNBC newsletter origin, WaPo curated signup, podcast show-notes, wire editorial notes
    re.compile(r"updated\s+\[hour\]:\[minute\]|leer\s+en\s+espa[ñn]ol\s*-->|add\s+ap\s+news\s+(?:on\s+google|as\s+your\s+preferred\s+source)", re.I),
    re.compile(r"^\s*a\s+version\s+of\s+this\s+article\s+first\s+appeared\s+in\s+the\s+cnbc\s+.{2,40}\s+newsletter\b", re.I),
    re.compile(r"\bcurated\s+by\s+washington\s+post\s+editors\.\s*sign\s+up\s+for\s+free\b", re.I),
    re.compile(r"^\s*beyond\s+the\s+pilot\s+podcast\s*$", re.I),
    re.compile(r"^\s*\d{2}:\d{2}\s+\d+\s+[a-z].{0,80}\b(?:lift|accuracy|availability|intro|outro)\s*$", re.I),
    re.compile(r"\(ATTN:\s*(?:ADDS|UPDATES|CHANGES|CORRECTS|RECASTS)\b", re.I),
    re.compile(r"^\s*[A-Z]{3,},\s+[A-Z][a-z]+\.?\s+\d{1,2}\s*\((?:Yonhap|Kyodo|Xinhua)\)\s*--"),
]

PAYWALL_LOGIN_NOISE_INDICATORS = [
    re.compile(r"\b(?:bloomberg law|law\.com)\s+provides\s+trusted\s+coverage\b", re.I),
    re.compile(r"^\s*(?:log\s*in|sign\s*in)\s+to\s+(?:keep\s+reading|continue|access)\b", re.I),
    re.compile(r"^\s*(?:subscribe|join\s+now)\s+to\s+(?:keep\s+reading|continue|access|read)\b", re.I),
    re.compile(r"^\s*to\s+continue\s+reading,?\s*(?:please\s+)?(?:log\s*in|subscribe|sign\s*in)\b", re.I),
    re.compile(r"(?:continue|keep)\s+reading\s+with\s+the\s+decoder\+?", re.I),
    re.compile(r"^\s*(?:finish\s+this\s+article\s+and\s+get\s+full\s+access|use\s+ask\s+ai\s+to\s+explore\s+different\s+perspectives|join\s+the\s+discussion\s+in\s+the\s+comments|prices\s+are\s+in\s+usd\s+before\s+tax|six\s+issues\s+of\s+frontier\s+radar\s+a\s+year)\b", re.I),
    re.compile(r"(?:使用解码器\+继续阅读|完成本文并获得对\s*Plus\s*存档的完全访问权限|前沿雷达[：:]?\s*每年\s*六\s*期|前沿雷达[：:]?\s*每年\s*\d+\s*次深潜|使用\s*Ask\s*AI\s*探索不同的观点|价格以税前美元计算)", re.I),
    re.compile(r"^\s*every\s+plus\s+article\s+and\s+the\s+full\s+archive\b", re.I),
    re.compile(r"^\s*frontier\s+radar:\s*\d+\s+deep\s+dives\s+a\s+year\b", re.I),
    re.compile(r"^(?:#{1,4}\s*)?(?:(?:continue|keep)\s+reading\s+with|unlock\s+this\s+article|become\s+a\s+member\s+to\s+read)\b", re.I),
    re.compile(r"\b(?:already a subscriber|already have an account)\??\s+(?:log\s*in|sign\s*in)\b", re.I),
    re.compile(r"\byou have reached your maximum number of saved items\b", re.I),
    re.compile(r"\b(?:you have reached your|reached your)\s+(?:free\s+)?(?:article|reading)\s+limit\b", re.I),
    re.compile(r"\bfree articles? remaining\b", re.I),
    re.compile(r"\byou['’]ve\s+read\s+\d+\s+of\s+\d+\s+free\b.*?\barticles?\b", re.I),
    re.compile(r"^\s*unlimited\s+reading\s+access\s+every\s+story\.?\s*$", re.I),
    re.compile(r"^\s*(?:register|create a free account)\s+to\s+(?:continue|keep)\s+reading\b", re.I),
    re.compile(r"\bto continue,?\s*please\s+click\s+the\s+box\s+below\b", re.I),
    re.compile(r"\bplease\s+(?:verify|confirm)\s+(?:you\s+are|that\s+you['’]?re)\s+(?:a\s+)?human\b", re.I),
    re.compile(r"\bplease\s+enable\s+(?:js|javascript)\s+and\s+(?:disable\s+any\s+ad\s+blocker|cookies)\b", re.I),
    re.compile(r"\bthis\s+check\s+is\s+automatic\s+and\s+usually\s+takes\s+a\s+few\s+seconds\b", re.I),
    re.compile(r"\bkeep\s+out\s+automated\s+programs\s+that\s+scrape\b", re.I),
    re.compile(r"\byou\s+will\s+be\s+taken\s+there\s+when\s+it\s+finishes\b", re.I),
    re.compile(r"\bwhy\s+did\s+this\s+happen\b.*\bmake\s+sure\s+your\s+browser\s+supports\s+javascript\b", re.I | re.S),
    re.compile(r"\bthen\s+[\$£€]\d+(?:\.\d+)?\s+per\s+month\b", re.I),
    re.compile(r"\b(?:complete|essential)\s+digital\s+access\s+to\s+quality\s+ft\s+journalism\b", re.I),
    re.compile(r"\bpay\s+a\s+year\s+upfront\s+and\s+save\s+\d+%", re.I),
    re.compile(r"\bcancel\s+or\s+change\s+your\s+plan\s+anytime\s+during\s+your\s+trial\b", re.I),
    re.compile(r"\bcheck\s+whether\s+you\s+already\s+have\s+(?:free\s+)?access\s+via\s+your\s+university\s+or\s+organi[sz]ation\b", re.I),
    re.compile(r"\bdigital\s+access\s+for\s+organi[sz]ations\.\s*includes\s+exclusive\s+features\s+and\s+content\b", re.I),
    re.compile(r"(?:然后每月\s*\d+(?:\.\d+)?\s*美元|在任何设备上以数字方式(?:完整访问|获取)(?:高质量|优质)的?《?金融时报》?新闻|在试用期间随时取消或更改您的计划|预付一年费用可节省\s*\d+%|检查您是否已经可以通过您的大学或组织免费访问|组织的数字访问[。.]\s*包括独家功能和内容)"),
    re.compile(r"^(?:彭博法律提供可信的时事报道|登录以继续阅读|订阅以继续阅读|付费订阅以解锁|登录或注册以继续|成为会员以阅读|立即登录继续阅读|您已达到保存条目数量上限|继续阅读\s*THE\s*DECODER)"),
    re.compile(r"\blog\s+in\s+to\s+read\s+the\s+full\s+article\b", re.I),
    re.compile(r"\bits\s+full\s+text\s+sits\s+behind\s+a\s+paywall\b|\bcould\s+not\s+be\s+read\s+for\s+this\s+piece\b|\bnot\s+established:\s+any\b.*?\bwithout\s+the\s+paywalled\s+text\b", re.I),
    re.compile(r"\bmy\s+alerts\s+is\s+a\s+service\s+for\s+subscribers\b|\bplease\s+login\s+or\s+subscribe\s+in\s+order\s+to\s+use\s+my\s+alerts\b", re.I),
    # 2026-12-29 audit hardening: Bloomberg cookie consent gate leaked into body
    re.compile(r"^\s*some\s+features\s+on\s+this\s+page\s+require\s+cookie\s+consent\s+to\s+load\.?\s*$", re.I),
    re.compile(r"^\s*please\s+update\s+your\s+cookie\s+preferences\s+to\s+continue\.?\s*$", re.I),
    # 2026-12-31 audit hardening: The Australian checkout wall leaked into FT/WSJ fallback
    re.compile(r"\bno\s+lock-in\s+contract\b.{0,160}\b(?:first\s+month|charged\s+monthly|read\s+the\s+fine\s+print)\b", re.I | re.S),
    re.compile(r"\bthe\s+australian\s+digital\s+subscription\s+costs\b|\bview\s+offer\s+your\s+selection\s*:\s*\$\d+\b", re.I),
    re.compile(r"\bsorry,\s*we\s+are\s+unable\s+to\s+process\s+your\s+request\s+at\s+this\s+time\b.{0,80}\bterms\s+and\s+conditions\b", re.I),
    # 2026-12-31 post-Plan-A audit: trailing "... Subscribe" cross-article teaser & FT active-subscription notice
    re.compile(r"(?:…|\.\.\.)\s*subscribe\s*$", re.I),
    re.compile(r"\bplease\s+note\s*:\s*only\s+individuals\s+with\s+an\s+active\s+subscription\b", re.I),
]

WATERMARK_OR_CLI_NOISE_INDICATORS = [
    re.compile(r"(?:™|©|\bTM\b).*?(?:\bcopyright\b|\btrademark\s+of\b|\ball\s+rights\s+reserved\b)", re.I),
    re.compile(r"\b(?:is\s+a\s+trademark|are\s+trademarks)\s+of\b", re.I),
    re.compile(r"^\s*(?:©\s*\d{4}|copyright\s*©?\s*\d{4})\b", re.I),
    re.compile(r"^\s*(?:@article\{|curl\s+-fsSL\s+https?://|irm\s+https?://|git\s+clone\s+https?://|Fetch\s+\.torrent\b|Link:\s*https?://)", re.I),
    re.compile(r"\bSHARE/SAVE\s+(?:X|Twitter|Facebook|LinkedIn|Reddit)\b", re.I),
    re.compile(r"\bWelcome\s+to\s+[^.]{2,60},\s*a\s+(?:daily|weekly|biweekly|monthly)\s+newsletter\s+by\b", re.I),
    # Inline JS / ad-slot config JSON blobs leaked from paywalled pages (e.g. Barron's AD_NATIVEFLOW)
    re.compile(r"(?:\(\s*function\s*\(\s*\)\s*\{\s*var\s+adOptions\b|\"adId\"\s*:\s*\"AD_|\"adSizeMap\"\s*:|\"adRequestOnRemount\"\s*:|window\.__[A-Z_]+\s*=|googletag\.cmd\.push\(|dataLayer\.push\()", re.I),
]

TRUNCATION_INDICATORS = [
    re.compile(r"(?:\.\.\.|…|……)\s*$", re.I),
    re.compile(r"\b(?:such as|including|and other)\s*(?:\.\.\.|…|……)?\s*$", re.I),
    re.compile(r"^\s*(?:such as|including)\s*\.{2,}\s*$", re.I),
]


def is_paywall_or_login_noise(text: str) -> bool:
    """Detects paywall prompts, subscription walls, or login gates."""
    if not text:
        return False
    return bool(_PAYWALL_LOGIN_UNION.search(text.strip()))


def is_truncated_paragraph(text: str) -> bool:
    """Detects hanging, mid-sentence truncated text ending in ellipses or trailing prepositions."""
    if not text:
        return False
    t = text.strip()
    # In verbatim podcast or interview transcripts, conversational speaker lines ("Speaker: ...") may reflect vocal pauses
    if re.match(r'^[A-Z][a-zA-Z\s]{1,30}:', t):
        return False
    return any(rx.search(t) for rx in TRUNCATION_INDICATORS)


def has_paywall_or_truncation_noise(paragraphs: Iterable[Any]) -> bool:
    """
    Returns True if any paragraph in the candidate list is a paywall gate,
    login prompt, or cut-off hanging ellipsis.
    """
    if not paragraphs:
        return True
    for p in paragraphs:
        p_str = str(p or "").strip()
        if not p_str:
            continue
        if is_paywall_or_login_noise(p_str):
            return True
        if is_truncated_paragraph(p_str):
            return True
    return False



def clean_guardian_fullscreen_prefix(text: str) -> str:
    """
    Cleans Guardian-style glued image captions like:
    'View image in fullscreen <Caption text>. Photograph: <Credit><Real sentence...>'
    Returns stripped substantive text or empty string if it was purely a caption.
    """
    if not text:
        return ""
    t = text.strip()
    if re.search(r"^view image in fullscreen", t, re.I):
        cleaned = re.sub(
            r"^view image in fullscreen\s*.*?(?:photograph|photo|credit):\s*[A-Za-z0-9\s,\./\-]+(?:\.|\s*—|\s*-\s*|(?=[A-Z\u4e00-\u9fa5]))",
            "",
            t,
            flags=re.I
        ).strip()
        if len(cleaned) < 30:
            return ""
        return cleaned
    return t


_GLUED_PREFIX_SUBS: Tuple[Tuple[re.Pattern, str, Optional[str]], ...] = (
    (re.compile(r"^[A-Z][a-zA-Z\.\-']+(?:\s+[A-Z][a-zA-Z\.\-']+){0,4}\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+\d{1,2}\s+[A-Za-z]+\s+\d{4}.*?Prefer\s+the\s+Guardian\s+on\s+Google\s*", re.I), "", "guardian"),
    (re.compile(r"\s*\.cls-\d+\s*\{.*$", re.I), "", ".cls-"),
    (re.compile(r"^\s*(?:\.[a-z0-9_-]+\s*\{[^}]{0,200}\}\s*)+", re.I), "", "{"),
    (re.compile(r"[（\(]\s*网站分类导航及背景信息略\s*[）\)]\s*"), "", "网站分类导航"),
    (re.compile(r"^.*?Last\s+modified\s+on\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun).*?Prefer\s+the\s+Guardian\s+on\s+Google\s*", re.I), "", "guardian"),
    (re.compile(r"^Prefer\s+the\s+Guardian\s+on\s+Google\s*", re.I), "", "guardian"),
    (re.compile(r"^(?:(?:[A-Za-z0-9=\.\-\^/]{2,14}\s+(?:[A-Za-z0-9=\.\-\^/]{2,14}\s+)?(?:[+-]?\d+(?:\.\d+)?%\s+)?){0,8})[Ii]nvesting\.com\s*[-–—:]+\s*"), "", "investing.com"),
    (re.compile(r"^(?:[Ss]hare\s+[Rr]esize\s+[Rr]eprints\s+)?[Ii]n\s+[Tt]his\s+[Aa]rticle\s+(?:[A-Z0-9\.\-]{2,10}\s+){1,12}"), "", "in this article"),
    (re.compile(r"^(?:By\s+[^()\n]{2,60}\s*\((?:Reuters|Bloomberg|AP|Dow\s+Jones|AFP)\)\s*[-–—:]+|[A-Z][A-Z\s,/.]{1,35}\((?:Reuters|Bloomberg|AP|Dow\s+Jones|AFP)\)\s*[-–—:]+|\((?:Reuters|Bloomberg|Dow\s+Jones|MarketWatch)\)\s*[-–—:]+)\s*"), "", "("),
    (re.compile(r"^(?:[A-Z0-9.=^\-]{2,10}\s+[+-]?\d+(?:\.\d+)?%\s+|.{0,260}\b\d+\s+min\s+(?:de\s+lectura|read)\s+)\((?:Reuters|Bloomberg|Dow\s+Jones|AP)\)\s*[-–—:]+\s*", re.I), "", "("),
    (re.compile(r"\s*sms\s*\(opens\s+in\s+new\s+window\)\s+facebook\s*\(opens\s+in\s+new\s+window\).*$", re.I | re.S), "", "opens in new window"),
    (re.compile(r"^(?:分享\s*调整\s*重印\s*)?本文中的\s*(?:[A-Z0-9\.\-]{2,10}\s+){1,12}"), "", "本文中的"),
    (re.compile(r"^(?:[A-Za-z\u4e00-\u9fff·\-\s]{1,24}/(?:Forbes|福布斯)\s*[:：]\s*)?(?:Source|资料来源)\s*[:：]\s*", re.I), "", None),
    (re.compile(r"^据\s*(?:\U0001d54f|X)\s*(?:\(Twitter\)\s*)?报道(?:（技术焦点：[^）]+）)?\s*[:：]\s*"), "", "报道"),
    (re.compile(r"[,，]?\s*更多技术实测(?:与行业影响持续跟踪)?[。.]?\s*$"), "", "更多技术实测"),
    (re.compile(r"^Welcome\s+to\s+[^.]{3,60},\s*a\s+(?:daily|weekly|biweekly|monthly)\s+newsletter\s+by\s+[^.]+\.\s*", re.I), "", "newsletter"),
    (re.compile(r"^(?:By\s+[A-Za-z\s\.\-]{3,40}\s+)?(?:Bloomberg|Reuters)?\s*(?:SHARE)?/SAVE\s+(?:X|Twitter|Facebook|LinkedIn|Reddit|Red|Bluesky|Threads|Email|Print|Bookmark(?:\s+story)?|Copy\s+link|\s)+", re.I), "", "/save"),
    (re.compile(r"^.{5,220}?\s*\|\s*(?:Bloomberg|Reuters|Getty Images|AP)\b(?:\s+By\s+[A-Za-z\s,\.\-&]{3,80})?(?:\s+BLOOMBERG(?:\s+NEWS)?)?(?:\s+(?:SHARE)?/SAVE\s+(?:X|Twitter|Facebook|LinkedIn|Reddit|Bluesky|Threads|Email|Print|Bookmark(?:\s+story)?|Copy\s+link|\s)*)?\s*", re.I), "", "|"),
    (re.compile(r"^.{0,220}?\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},\s+\d{4}(?:\s+at\s+\d{1,2}:\d{2}\s*(?:AM|PM)(?:\s+[A-Z]{2,5})?)?\s+\d{1,2}\s+min\s+read\b(?:\s+[A-Z0-9\.\-\^]{1,10}\s*[+-]?\d+(?:\.\d+)?%)*\s*", re.I), "", "min read"),
    (re.compile(r"^\d{1,2}\s+min\s+read\b(?:\s+[A-Z0-9\.\-\^]{1,10}\s*[+-]?\d+(?:\.\d+)?%)*\s*", re.I), "", "min read"),
    (re.compile(r"^Trading\s+disclosure\s+The\s+above\s+button\s+links\s+to\s+Coinbase\.\s*Yahoo\s+Finance\s+is\s+not\s+a\s+broker-?dealer[^.]*(?:\.[^.]*(?:compensation|advice|endorse|broker|transactions)[^.]*)*\.?\s*", re.I), "", "coinbase"),
    (re.compile(r"^Key\s+Highlights\s*[:：]?\s*(?=[A-Z\u4e00-\u9fa5])"), "", "key highlights"),
    (re.compile(r"\[([^\]]{2,80})\]\(https?://[^)\s]+\)"), r"\1", "]("),
    (re.compile(r"\s*Photograph\s*:\s*[^.\n]{2,90}?\s*View\s+image\s+in\s+fullscreen\s*", re.I), " ", "fullscreen"),
    (re.compile(r"\s*[（\(]\s*(?:图片来源|摄影|Credit|Image|Photo)\s*[:：]\s*[^()（）]{2,90}?[）\)]\s*", re.I), " ", None),
    (re.compile(r"\s*[（\(][^()（）]{2,70}?/\s*(?:AFP(?:\s+via\s+Getty\s+Images)?|Getty\s+Images|Bloomberg(?:/Getty\s+Images)?|Reuters|AP\s+Photo|Shutterstock|EPA|NurPhoto)[^()（）]{0,40}?[）\)]\s*", re.I), " ", "/"),
    (re.compile(r"\s*We respect your privacy\.?\s*Unsubscribe anytime\.?\s*$", re.I), "", "unsubscribe"),
    (re.compile(r"\s*Disclosure:\s*This article was edited by\b.*$", re.I), "", "disclosure:"),
    (re.compile(r"\s*Disclaimer:\s*Seeking Alpha provides content.*$", re.I), "", "seeking alpha"),
    (re.compile(r"\s*(?:Read more from Google\.?|(?:（根据机构意见）\s*)?免责声明[:：]\s*(?:Seeking Alpha|TradersUnion|我们建议投资者).*)$", re.I), "", None),
    (re.compile(r"\s*Also in today[’']s newsletter\s*:.*$", re.I), "", "newsletter"),
    (re.compile(r"^Benzinga\s+and\s+Yahoo\s+Finance\s+LLC\s+may\s+earn\s+commission\s+or\s+revenue[^.]*\.\s*", re.I), "", "benzinga"),
    (re.compile(r"^Benzinga\s*和\s*Yahoo\s*Finance\s*LLC\s*可能会通过[^。]*。\s*", re.I), "", "benzinga"),
    (re.compile(r"\s*This\s+story\s+was\s+originally\s+published\s+[A-Z][a-z]+\s+\d{1,2},\s*20\d{2}(?:\s+at\s+\d{1,2}:\d{2}\s*(?:AM|PM)(?:\s+[A-Z]{2,5})?)?\.?\s*$", re.I), "", "originally published"),
    (re.compile(r"\s*Follow\s+[A-Z][a-zA-Z\s]{1,35}\s+on\s+X\s+at\s+@[\w_]+.*$", re.I), "", "on x at @"),
    (re.compile(r"\s*Also,\s*follow\s+The\s+Block(?:\s+and\s+[\w\s]+)?\s+on\s+X\s+for\s+more\s+updates\.?\s*", re.I), " ", "the block"),
    (re.compile(r"\s*The\s+Block\s+newsletters\s+here\s*\.?\s*", re.I), " ", "newsletters here"),
    (re.compile(r"\s*(?:###?\s*)?Should\s+you\s+buy\s+stock\s+in\s+.*$", re.I | re.S), "", "buy stock in"),
    (re.compile(r"\s*The\s+Motley\s+Fool\s+Stock\s+Advisor\s+analyst\s+team\s+just\s+identified.*$", re.I | re.S), "", "motley fool"),
    (re.compile(r"\s*\(AP\s+Photo/[^)]{2,80}\)\s*", re.I), " ", "ap photo/"),
    (re.compile(r"\s*Photo\s+by\s+[^.\n]{2,60}\s+Photography\.\s*Visit\s+(?:his|her|their)\s+personal\s+website[^.]*\.?\s*$", re.I), "", "photography"),
    (re.compile(r"\s*Courtesy\s+of\s+[^.\n]{2,60}\.\s*Screengrab\s+from[^.]*\.?\s*$", re.I), "", "screengrab"),
    (re.compile(r"\s*这是原生广告的标题[。.]?\s*"), " ", "原生广告"),
    (re.compile(r"\s*Missed\s+Nvidia\s+in\s+2009\?\s*This\s+Rare\s+Signal\s+Is\s+Flashing\s+Again\.?.*?(?:Continue\s*[»›]|$)", re.I | re.S), " ", "missed nvidia"),
    (re.compile(r"\s*(?:2009\s*年错过了英伟达|错过了\s*2009\s*年的英伟达)[？?].*?(?:继续阅读\s*[»›]|$)", re.I | re.S), " ", "错过了"),
    (re.compile(r"\s*(?:###\s*)?(?:Keep\s+reading\s+with\s+THE\s+DECODER\+|使用解码器\+继续阅读).*$", re.I | re.S), "", "decoder"),
    (re.compile(r"\s*在\s*X\s*平台上关注[^。]{2,60}并在\s*Instagram\s*上关注[。.]?\s*$", re.I), "", "instagram"),
    (re.compile(r"\s*最重要新闻的免费每日摘要[。.]?\s*"), " ", "免费每日摘要"),
    (re.compile(r"\s*免费将\s*Stocktwits\s*每日速递发送至您的收件箱[。.]?\s*", re.I), " ", "stocktwits"),
    (re.compile(r"\s*（您现在可以订阅我们的[^）]{0,40}WhatsApp\s*频道）\s*(?:（追踪\s*Sensex[^）]{0,80}）)?\s*", re.I), " ", "whatsapp"),
    (re.compile(r"\s*\(You\s+can\s+now\s+subscribe\s+to\s+our\s+[^)]{0,50}WhatsApp\s+channel\s*\)\s*(?:\(What's\s+moving\s+Sensex[^)]{0,80}\))?\s*", re.I), " ", "whatsapp"),
    (re.compile(r"\s*阅读更多[，,][^。]{0,90}（20\d{2}年\d+月\d+日[^）]*）[。.]?\s*"), " ", "阅读更多"),
    (re.compile(r"\s*阅读更多[。.]?\s*[^。]{0,45}·\s*雅虎财经\s*"), " ", "雅虎财经"),
    (re.compile(r"\s*点击此处阅读更多[。.]?[（\(]赞助[）\)]\s*"), " ", "点击此处"),
    (re.compile(r"\s*For\s+more\s+information,?\s*contact\s+sales@[\w.-]+\s*\.?\s*$", re.I), "", "sales@"),
    (re.compile(r"\s*(?:Source|资料来源)\s*[:：][^\n.。]{0,90}\[…\]\s*", re.I), " ", "[…]"),
    (re.compile(r"\s*\[…\]\s*"), " ", "[…]"),
    (re.compile(r"\s*\|\s*BGNES\s*$", re.I), "", "bgnes"),
    (re.compile(r"\s*[\(（]\s*Unsplash\s*[\)）]\s*(?:Summary\s+)?", re.I), " ", "unsplash"),
    (re.compile(r"\s*\(\s*Photo\s+by\s+[^)]{2,60}\)\s*", re.I), " ", "photo by"),
    (re.compile(r"\s*\(\s*AFP\s+via\s+Getty\s+Images[^)]{0,30}\)\s*", re.I), " ", "afp via"),
    (re.compile(r"^.{10,220}?\s+[-–—]\s*AFP\s+via\s+Getty\s+Images(?:/[A-Za-z][A-Za-z.\-']*(?:\s+[A-Za-z][A-Za-z.\-']*){0,1})?\s+(?=[A-Z\"'])", re.I), "", "afp via getty"),
    (re.compile(r"\s*（\s*[^）]{2,12}摄\s*）\s*"), " ", "摄）"),
    (re.compile(r"\s*This\s+is\s+a\s+Mint\s+Premium\s+article\s+gifted\s+to\s+you\.?\s*Subscribe\s+to\s+enjoy\s+similar\s+stories\.?\s*", re.I), " ", "mint premium"),
    (re.compile(r"\s*这是赠送给您的\s*Mint\s*Premium\s*文章[。.]?\s*订阅以享受类似的故事[。.]?\s*", re.I), " ", "mint premium"),
    (re.compile(r"\s*加入我们的\s*WhatsApp\s*频道[^。\n]*[。.]?\s*", re.I), " ", "whatsapp"),
    (re.compile(r"\s*This\s+is\s+the\s+title\s+for\s+the\s+native\s+ad\.?\s*", re.I), " ", "native ad"),
    (re.compile(r"\s*A\s+free\s+daily\s+digest\s+of\s+the\s+news\s+that\s+matters\s+most\.?\s*", re.I), " ", "daily digest"),
    (re.compile(r"\s*\(What['’]s\s+moving\s+Sensex[^)]{0,180}\)\s*", re.I), " ", "sensex"),
    # 2026-12-23 inline/glued cleaners
    (re.compile(r"^(?:AI-generated\s+illustration\s+)?Key\s+Points\s+.*?(?:…|\.{3})\s*View\s+more\s*", re.I), "", "view more"),
    (re.compile(r"^.{0,220}?\bREUTERS/[A-Za-z\s.\-']+/(?:Illustration|File\s+Photo)\s*", re.I), "", "reuters/"),
    (re.compile(r"^(?:[A-Z][A-Z\s,/.]{1,30},?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\s+\(Reuters\)\s*[-–—:]+\s*"), "", "(reuters)"),
    (re.compile(r"\s*Photograph\s*:\s*[A-Za-z\s.\-']+\s*/\s*(?:Getty\s+Images|AFP|Reuters|AP|Bloomberg|Shutterstock|PA|EPA)\s*", re.I), " ", "photograph:"),
    (re.compile(r"\s*ALSO\s+READ\s*:\s*[^.\n]+(?:\.|$)\s*", re.I), " ", "also read:"),
    (re.compile(r"\s*Sorry,\s+there\s+are\s+no\s+recent\s+results\s+for\s+popular\s+(?:images|videos|commented\s+articles)\.?\s*", re.I), " ", "no recent results"),
    (re.compile(r"\s*Additional\s+reporting\s+by\s+[^.\n]+\.?\s*$", re.I), "", "additional reporting"),
    (re.compile(r"\s*This\s+story\s+originally\s+appeared\s+in\s+The\s+Algorithm,\s+our\s+weekly\s+newsletter\s+on\s+AI\.\s*To\s+get\s+stories\s+like\s+this\s+in\s+your\s+inbox\s+first,\s*sign\s+up\s+here\s*\.?\s*", re.I), " ", "the algorithm"),
    (re.compile(r"\s*When\s+you\s+buy\s+through\s+links\s+on\s+our\s+articles,?.{0,80}\bmay\s+earn\s+a\s+commission\.?\s*", re.I), " ", "earn a commission"),
    (re.compile(r"\s*(?:FT\.\s*)?Disclaimer\s+Content\s+provided\s+by\s+Seeking\s+Alpha.*$", re.I | re.S), "", "seeking alpha"),
    (re.compile(r"\s*This\s+article\s+is\s+for\s+informational\s+purposes\s+only\s+and\s+does\s+not\s+constitute\s+investment\s+advice\.?\s*", re.I), " ", "investment advice"),
    (re.compile(r"\s*(?:The\s+current\s+news\s+is\s+available\s+on\s+the\s+)?UA\.News\s+Telegram\s+channel(?:\s+Telegram)?\.?\s*", re.I), " ", "ua.news"),
    (re.compile(r"\s*My\s+Alerts\s+is\s+a\s+service\s+for\s+subscribers\.\s*Please\s+login\s+or\s+subscribe\s+in\s+order\s+to\s+use\s+My\s+Alerts\.?\s*", re.I), " ", "my alerts"),
    (re.compile(r"\s*Sign\s+in\s+to\s+manage\s+your\s+newsletters\s*».*$", re.I | re.S), "", "manage your newsletters"),
    (re.compile(r"\s*Subscribe\s+to\s+LBC\s+Catch\s+Up\s+Plus\s+from\s+[£$€][\d.]+\s+a\s+month\.?\s*", re.I), " ", "lbc catch up"),
    (re.compile(r"\s*Gift\s+articles\s+to\s+anyone\s+you\s+choose\s+each\s+month\s+when\s+you\s+subscribe\.?\s*", re.I), " ", "gift articles"),
    (re.compile(r"\s*Subscribe\s+now\.\s*This\s+article\s+originally\s+appeared\s+on\s+Moneywise\.com.*$", re.I | re.S), "", "moneywise"),
    (re.compile(r"\s*\b(?:NATURALGAS|BRENT|CRUDE|WTI|GOLD|SILVER|COPPER|EURUSD|GBPUSD|USDJPY|SPX|NDX|DJI)1!\s*"), " ", "1!"),
    (re.compile(r"\([^)]{0,40}\b(?:Alamy|Getty|PA|Reuters|AP)\b[^)]{0,30}\)\s*[A-Z][a-z]+\s+[A-Z][a-z]+\s*\d+\s+(?:minutes?|hours?|days?)\s+ago\s*", re.I), " ", "ago"),
    (re.compile(r"\s*For\s+an\s+interview\s+story,\s*click\s+here\.?\s*$", re.I), "", "click here"),
    # 2026-12-29 inline Reuters photo caption + correction notice stripping
    (re.compile(r"\s*\bREUTERS/[A-Z][A-Za-z\s.\-']+/(?:File\s+Photo|Illustration)(?:\s*\([^)]{0,160}\))?\s*", re.I), " ", "reuters/"),
    (re.compile(r"\s*\bREUTERS/[A-Z][A-Za-z\s.\-']+/File\s*$", re.I), "", "reuters/"),
    # 2026-12-31 audit hardening: Nikkei montage / inline credit / crypto fact-check / CLB bio tails
    (re.compile(r"\s*\(\s*Nikkei\s+montage/Source\s+photos?\s+by\s+[^)]{2,80}\)\s*", re.I), " ", "nikkei montage"),
    (re.compile(r"\s*This\s+article\s+is\s+for\s+information\s+only\s+and\s+is\s+not\s+financial\s+advice\.?\s*[A-Z][a-z]+\s+[A-Z][a-z]+\s+fact-?checks?\s+our\s+cryptocurrency.*$", re.I | re.S), "", "fact-checks"),
    (re.compile(r"\s*Adam\s+Editor\s+in\s+Chief\s+Editor\s+in\s+Chief\s+overseeing\s+CLB\.org\.hk.*$", re.I | re.S), "", "clb.org.hk"),
)

_CREDIT_KEY_HINT_RE = re.compile(r"(?:image|photo|picture|illustration|图片来源|图片说明|图片署名|图源|摄影)", re.I)
_MULTI_SPACE_RE = re.compile(r"\s{2,}")


def strip_glued_editorial_prefixes(text: str) -> str:
    """
    Strip glued site navigation / byline / timestamp / wire-caption prefixes while
    preserving any real journalistic sentence that follows. Uses precompiled regexes
    with fast substring guards to stay O(n) on huge archives.
    """
    if not text:
        return ""
    t = str(text).strip()
    if not t:
        return ""
    low = t.lower()
    for rx, repl, hint in _GLUED_PREFIX_SUBS:
        if hint is not None and hint not in low:
            continue
        new_t = rx.sub(repl, t)
        if new_t != t:
            t = new_t.strip()
            if not t:
                return ""
            low = t.lower()
    if _CREDIT_KEY_HINT_RE.search(t):
        t, _ = extract_and_strip_image_credits(t)
    return _MULTI_SPACE_RE.sub(" ", t).strip()


def _compile_union(patterns: Iterable[re.Pattern]) -> re.Pattern:
    return re.compile("|".join(f"(?:{p.pattern})" for p in patterns), re.I)


_NEWSLETTER_PROMO_UNION = _compile_union(NEWSLETTER_PROMO_INDICATORS)
_PAYWALL_LOGIN_UNION = _compile_union(PAYWALL_LOGIN_NOISE_INDICATORS)
_WATERMARK_CLI_UNION = _compile_union(WATERMARK_OR_CLI_NOISE_INDICATORS)


_REVERSED_ANTISCRAPE_RE = re.compile(
    r"\b(?:eht|dna|taht|htiw|dluow|dluoc|evah|dias|gnieb|era|rof|ton|sti|deton|tnemnrevog|noitalfni|sknab|lartnec)\b",
    re.I,
)


def is_reversed_antiscrape_text(text: str) -> bool:
    """Detect character-reversed anti-scrape obfuscation paragraphs (e.g. '.raey eht fo elddim...')."""
    if not text:
        return False
    t = str(text).strip()
    hits = len(_REVERSED_ANTISCRAPE_RE.findall(t))
    if hits >= 3:
        return True
    if re.match(r'^["“\'‘]?\.[A-Za-z0-9%]', t) and hits >= 1:
        return True
    return False


def is_editorial_noise_or_watermark(text: str) -> bool:
    """Detect trademark/copyright footers, raw CLI/BibTeX/torrent noise, reversed anti-scrape text, and promo/paywall banners."""
    if not text:
        return False
    t = text.strip()
    return bool(
        is_reversed_antiscrape_text(t)
        or _WATERMARK_CLI_UNION.search(t)
        or _PAYWALL_LOGIN_UNION.search(t)
        or _NEWSLETTER_PROMO_UNION.search(t)
    )


def is_newsletter_or_promo_noise(text: str) -> bool:
    """Detects whether text is an email newsletter signup footer or promo link."""
    if not text:
        return False
    return bool(_NEWSLETTER_PROMO_UNION.search(text.strip()))


INLINE_IMAGE_CREDIT_RES: Tuple[re.Pattern, ...] = (
    # Bracketed / parenthesized image source or credit (e.g. "[Image Credit: Vanguard]", "(Image credit: Microsoft)", "（图片来源：新华社）")
    re.compile(r"\s*[\[\(（]\s*((?:image|photo|picture|illustration)\s*(?:source|credit)|图片来源|图片说明|图片署名|图源|摄影)\s*[:：]\s*([^\]\)）]{2,90}?)\s*[\]\)）]\s*", re.I),
    # Bare English sentence credit (e.g. "Image source: Official Federal Reserve Photo.", "Image source: Getty Images.")
    re.compile(r"(?:^|(?<=[\s.!?]))((?:image|photo|picture|illustration)\s*(?:source|credit))\s*[:：]\s*([^.\n;!?]{2,90}?)(?:\.|(?=$))\s*", re.I),
    # Bare Chinese sentence credit (e.g. "图片来源：美联储官方照片。")
    re.compile(r"\s*(图片来源|图片说明|图片署名|图源)\s*[:：]\s*([^。！？\n]{2,60}?)(?:[。.]|(?=$))\s*"),
    # Inline Nikkei montage source credit (singular or plural photos)
    re.compile(r"\s*\(\s*(Nikkei\s+montage/Source\s+photos?\s+by)\s+([^)]{2,80}?)\s*\)\s*", re.I),
)


def extract_and_strip_image_credits(text: str) -> Tuple[str, List[str]]:
    """
    Extract inline image source/credit attributions from editorial prose and strip them out.
    Returns (cleaned_text, extracted_credits), where each credit is normalized for <figcaption> display.
    """
    if not text:
        return "", []
    cleaned = str(text)
    credits: List[str] = []
    seen: set = set()
    for rx in INLINE_IMAGE_CREDIT_RES:
        def _repl(m: re.Match) -> str:
            label = re.sub(r"\s+", " ", str(m.group(1) or "").strip())
            val = re.sub(r"\s+", " ", str(m.group(2) or "").strip().rstrip(".,;。；"))
            if val and len(val) >= 2:
                sep = "：" if re.search(r"[\u4e00-\u9fa5]", label) else ": "
                full = f"{label}{sep}{val}"
                low = full.lower()
                if low not in seen:
                    seen.add(low)
                    credits.append(full)
            return " "

        cleaned = rx.sub(_repl, cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned, credits


def extract_cover_credit_from_paragraphs(paragraphs: Iterable[Any]) -> str:
    """Return the first inline image credit found across paragraph text (for website <figcaption>)."""
    if not paragraphs:
        return ""
    for p in paragraphs:
        _, found = extract_and_strip_image_credits(str(p or ""))
        if found:
            return found[0]
    return ""


def is_photo_caption_or_credit(
    text: str,
    inline_images: Optional[Iterable[Any]] = None,
    cover_caption: Optional[str] = None,
    is_zh: bool = False
) -> bool:
    """
    Returns True if the text represents an image caption, photo credit,
    or matches an inline/cover image caption or alt text.
    """
    if not text:
        return True
    t = text.strip()
    if len(t) < 5:
        return True

    # 1. Indicator regexes
    for rx in PHOTO_CAPTION_INDICATORS:
        if rx.search(t):
            return True

    # 2. Match against candidate image captions and alt texts
    candidate_captions = []
    if cover_caption:
        candidate_captions.append(str(cover_caption).strip().lower())

    if inline_images:
        for im in inline_images:
            if isinstance(im, dict):
                for k in ("caption", "alt", "caption_zh", "alt_zh"):
                    v = str(im.get(k) or "").strip().lower()
                    if v:
                        candidate_captions.append(v)
            elif isinstance(im, str):
                pass

    t_low = t.lower()
    for cap in candidate_captions:
        if len(cap) < 15:
            continue
        # Exact or substring match
        if t_low == cap or (len(t_low) >= 20 and t_low in cap):
            return True
        if len(cap) >= 20 and cap in t_low and len(t_low) <= len(cap) + 40:
            return True
        # Overlap match
        tw = set(t_low.split())
        cw = set(cap.split())
        if len(tw) >= 5 and len(cw) >= 5:
            # If the paragraph has significantly more words than the caption,
            # it's a full article paragraph from which the caption was excerpted, not an isolated caption.
            if len(tw) >= len(cw) + 5:
                continue
            overlap = len(tw & cw) / float(min(len(tw), len(cw)))
            if overlap >= 0.85:
                return True

    return False


def clean_article_paragraphs(
    paragraphs: Iterable[Any],
    inline_images: Optional[Iterable[Any]] = None,
    cover_caption: Optional[str] = None,
    is_zh: bool = False
) -> List[str]:
    """
    Cleans paragraph lists by:
    1. Un-gluing and stripping 'View image in fullscreen' prefixes.
    2. Dropping pure image captions and photo credits.
    3. Dropping newsletter signup footers and promotional noise.
    4. Dropping paywall teaser notices and login gates.
    5. Dropping hanging truncated sentences ending with ellipses.
    6. Removing empty or trivial fragments.
    """
    if not paragraphs:
        return []

    def _is_bare_headline_line(s: str) -> bool:
        if not (30 <= len(s) <= 130) or s.startswith("### "):
            return False
        if s[-1] in ".?!:\"”'’。！？" or s.isupper():
            return False
        words = [w for w in re.split(r"\s+", s) if w]
        if len(words) < 5:
            return False
        cap_words = sum(1 for w in words if w[0].isupper() or w[0].isdigit())
        return (cap_words / float(len(words))) >= 0.55

    cleaned = []
    for p in paragraphs:
        p_str = str(p or "").strip()
        if not p_str:
            continue
        # Stop at trailing syndicated "Most Read from Bloomberg" widget block
        if re.match(r"^\s*most\s+read\s+from\s+bloomberg(?:\s+businessweek)?\s*$", p_str, re.I):
            break
        # Un-glue Guardian fullscreen prefix & wire/navigation glued prefixes
        p_str = clean_guardian_fullscreen_prefix(p_str)
        p_str = strip_glued_editorial_prefixes(p_str)
        if not p_str or len(p_str) < 10:
            continue
        # Check trademark watermarks / CLI / BibTeX / newsletter / paywall noise (also rejects noisy ### subheadings!)
        if is_editorial_noise_or_watermark(p_str):
            continue
        # Preserve legitimate section subheadings (`### Heading`) without caption/truncation false positives
        if p_str.startswith("### "):
            cleaned.append(p_str)
            continue
        # Check hanging truncation
        if is_truncated_paragraph(p_str):
            continue
        # Check photo caption/credit
        if is_photo_caption_or_credit(p_str, inline_images=inline_images, cover_caption=cover_caption, is_zh=is_zh):
            continue
        cleaned.append(p_str)

    # Strip contiguous runs (>= 3) of unpunctuated Title-Case sidebar headline links
    if len(cleaned) >= 4:
        filtered: List[str] = []
        i = 0
        while i < len(cleaned):
            if _is_bare_headline_line(cleaned[i]):
                j = i
                while j < len(cleaned) and _is_bare_headline_line(cleaned[j]):
                    j += 1
                if j - i >= 3:
                    i = j
                    continue
            filtered.append(cleaned[i])
            i += 1
        cleaned = filtered

    return cleaned


AD_IMAGE_DOMAINS: Tuple[str, ...] = (
    "doubleclick.net", "2mdn.net", "googlesyndication.com", "googleadservices.com",
    "adservice.google", "amazon-adsystem.com", "adnxs.com", "appnexus.com",
    "outbrain.com", "taboola.com", "criteo.com", "criteo.net", "pubmatic.com",
    "rubiconproject.com", "openx.net", "casalemedia.com", "bidswitch.net",
    "smartadserver.com", "moatads.com", "adsafeprotected.com", "mediavine.com",
    "adthrive.com", "cafemedia.com", "ezoic.net", "buysellads.com", "carbonads.net",
    "carbonads.com", "revcontent.com", "mgid.com", "teads.tv", "dianomi.com",
    "nativo.com", "sharethrough.com", "zemanta.com", "gumgum.com", "triplelift.com",
    "sovrn.com", "lijit.com", "paved.com", "liveintent.com", "powerinbox.com",
    "feedblitz.com", "ads-twitter.com", "adcolony.com", "applovin.com",
    "spotxchange.com", "springserve.com", "yieldmo.com", "indexexchange.com",
    "contextweb.com", "adform.net", "flashtalking.com", "sizmek.com",
)

_AD_URL_TOKEN_RE = re.compile(
    r"/(?:ads?|advert(?:orial|isement|ising)?|adserver|adsystem|adslot|adunit|"
    r"sponsored|house-?ads?|affiliates?)/|"
    r"(?<![a-z0-9])(?:advert(?:isement|orial|ising)?|adserver|adsystem|adslot|adunit|"
    r"ad[-_]?banner|ad[-_]?choice|ad[-_]?holder|ad[-_]?frame|house[-_]?ads?|"
    r"sponsor[-_]?(?:banner|logo|card|box|img|cta)|"
    r"promo[-_]?(?:banner|box|card|tile|cta)|"
    r"(?:newsletter|subscribe|paywall)[-_]?(?:banner|cta|promo)|"
    r"affiliate[-_]?(?:banner|widget|badge)|leaderboard|skyscraper|medrect|gampad|dfp)(?![a-z0-9])|"
    r"(?:^|[/_\-.])logo(?:[/_\-.]|\.(?:jpe?g|png|webp|gif))",
    re.I,
)

_IAB_SIZE_TOKEN_RE = re.compile(
    r"(?<![0-9])(?:300x250|728x90|970x90|970x250|160x600|300x600|320x50|"
    r"320x100|468x60|120x600|336x280|250x250|120x240|234x60|1x1|2x2|"
    r"256x160|200x100|180x180|128x128|160x90|240x135)(?![0-9])",
    re.I,
)

_IAB_AD_DIMENSIONS: Set[Tuple[int, int]] = {
    (300, 250), (728, 90), (970, 90), (970, 250), (160, 600), (300, 600),
    (320, 50), (320, 100), (468, 60), (120, 600), (336, 280), (250, 250),
    (120, 240), (234, 60),
}

_BAD_NON_EDITORIAL_IMAGE_MARKERS: Tuple[str, ...] = (
    "author-headshot", "headshot", "avatar", "author-profile", "bwrite-generic-profile",
    "gravatar", "favicon", "site-logo", "brand-logo", "brand-ft-logo", "masthead",
    "wordmark", "lockup", "techcrunch-logo", "tc-logo", "logo1.jpg", "rsslogo",
    "twitter-image.png", "pml.png", "techmeme.com/img", "techmeme.com/pml",
    "spacer", "pixel", "tracking", "1x1", ".svg", "data:image", "wsrv.nl",
    "grey-placeholder", "placeholder", "googleusercontent.com/j6_cofbog",
    "static.phemex.com/pubimg/", "bing.com/th?id=onut", "bing.com/aclick",
    "unsplash.com/photo-1620712943543",
    "tg-share", "share-small", "share-icon", "share_icon", "social-share",
    "e-paper", "epaper", "/static-content/", "cts.businesswire.com/ct",
    "investing.com/images", "nav-logo", "brand_logo",
)

_AD_HTML_CONTEXT_RE = re.compile(
    r"\b(?:advertisement|advertorial|sponsored(?:\s+(?:by|content|post|link|story))?|"
    r"paid\s+(?:post|content|partner)|partner\s+(?:content|offer|spotlight)|"
    r"promoted(?:\s+by)?|ad[\s\-_]?choices?|ad[\s\-_]?(?:slot|unit|banner|container|wrapper|box|frame|label|holder)|"
    r"house[\s\-_]?ad|newsletter[\s\-_]?(?:signup|promo|banner)|subscribe[\s\-_]?(?:now|banner|cta)|"
    r"buy\s+now|shop\s+now|limited[\s\-_]+time[\s\-_]+offer|affiliate)\b|"
    r"data-ad(?:-[a-z0-9]+)?=|data-google-query-id|width=[\"']?[12][\"']?|height=[\"']?[12][\"']?",
    re.I,
)


def is_ad_or_promo_image(
    img_url: str,
    context_text: str = "",
    width: int = 0,
    height: int = 0,
) -> bool:
    """
    Detect advertising banners, affiliate widgets, newsletter CTAs, tracking pixels,
    IAB ad dimensions, and generic brand/avatar placeholders so only genuine editorial
    photography and diagrams are accepted.
    """
    if not img_url or not isinstance(img_url, str):
        return True
    import html as _html
    raw = _html.unescape(img_url).strip()
    low = raw.lower()
    if not (low.startswith("http") or low.startswith("/images/")):
        return True

    # Decode percent-encoded parts carefully (e.g. proxy/CDN image wrappers)
    try:
        from urllib.parse import unquote, urlparse
        decoded_low = unquote(raw).lower()
        parsed = urlparse(raw)
        host = (parsed.netloc or "").lower().removeprefix("www.")
        path_query = f"{parsed.path}?{parsed.query}".lower()
    except Exception:
        decoded_low = low
        host = ""
        path_query = low

    # 1. Known ad-tech / affiliate / native-ad / tracking domains
    if any(host == dom or host.endswith("." + dom) or dom in decoded_low for dom in AD_IMAGE_DOMAINS):
        return True

    # 2. Known non-editorial badges, avatars, logos, pixels, and proxy placeholders
    if any(m in decoded_low for m in _BAD_NON_EDITORIAL_IMAGE_MARKERS):
        return True

    # 3. Path/query URL tokens indicating an ad/sponsor/promo banner or IAB slot dimensions
    # Check both direct path_query and unwrapped URL path when proxy-wrapped (avoid matching hosts)
    check_str = unquote(path_query).lower()
    if _AD_URL_TOKEN_RE.search(check_str) or _IAB_SIZE_TOKEN_RE.search(check_str):
        return True

    # 4. HTML tag / parent container / alt / figcaption context check
    if context_text and _AD_HTML_CONTEXT_RE.search(str(context_text)):
        return True

    # 5. Physical image pixel dimensions & extreme banner aspect-ratio checks
    if width > 0 and height > 0:
        if (width, height) in _IAB_AD_DIMENSIONS:
            return True
        if width < 200 or height < 120:
            return True
        ratio = width / float(height)
        if ratio > 3.2 or ratio < 0.45:
            return True

    return False


def strip_ad_and_promo_tags(html_text: str) -> str:
    """Remove <aside>, <ins>, <iframe>, and obvious self-contained ad/sponsor/promo containers before scanning images."""
    if not html_text:
        return ""
    cleaned = re.sub(r"<(?:aside|ins|iframe)[^>]*>.*?</(?:aside|ins|iframe)>", " ", html_text, flags=re.I | re.S)
    cleaned = re.sub(
        r"<(?:div|section|figure)[^>]+(?:class|id|aria-label)=[\"'][^\"']*(?:advertisement|ad-slot|ad-container|ad-wrapper|sponsored-content|promo-banner|taboola|outbrain|newsletter-signup)[^\"']*[\"'][^>]*>(?:(?!<(?:div|section|figure)\b).)*?</(?:div|section|figure)>",
        " ",
        cleaned,
        flags=re.I | re.S,
    )
    return cleaned


_SEMANTIC_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "from", "into", "over", "after", "under", "about",
    "that", "this", "these", "those", "their", "there", "what", "when", "where",
    "which", "while", "whose", "will", "would", "could", "should", "are", "was",
    "were", "has", "had", "not", "but", "yet", "more", "than", "most", "some",
    "have", "been", "being", "says", "said", "amid", "amidst", "rate", "rates",
    "twice", "overall", "major", "new",
}


def extract_semantic_tokens(text: str) -> Set[str]:
    """Extract normalized lowercase content tokens (preserving key short acronyms like ai/pc/uk, normalizing plurals/gerunds)."""
    words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    out: Set[str] = set()
    for w in words:
        if w in _SEMANTIC_STOPWORDS:
            continue
        if w.isdigit() and len(w) == 4:
            continue
        if len(w) == 2 and w not in {"ai", "pc", "uk", "us", "eu"}:
            continue
        if len(w) > 4 and w.endswith("ing"):
            w = w[:-3]
        elif len(w) > 3 and w.endswith("es") and not w.endswith("ses"):
            w = w[:-1] if w.endswith("ces") else w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(w)
    return out


def semantic_overlap_ratio(ref_tokens: Set[str], cand_text: str) -> Tuple[float, int]:
    """Compute token overlap ratio & shared count against reference headline tokens."""
    if not ref_tokens or not cand_text:
        return 0.0, 0
    cand_tokens = extract_semantic_tokens(cand_text)
    if not cand_tokens:
        return 0.0, 0
    shared = len(ref_tokens & cand_tokens)
    return shared / float(len(ref_tokens)), shared


def is_cached_article_valid(cached: Any, url: str = "") -> bool:
    """Validate disk-cached crawler entry against paywall, promo, paid-PR, and bad-URL filters."""
    if not isinstance(cached, dict) or not cached:
        return False
    paras = cached.get("paragraphs") or []
    if not isinstance(paras, list) or not paras:
        return False
    if has_paywall_or_truncation_noise(paras):
        return False
    title = str(cached.get("title") or "")
    target_url = str(url or cached.get("url") or "")
    body = "\n\n".join(str(p or "") for p in paras)
    if is_low_value_roundup_or_promo(title=title, url=target_url, body=body):
        return False
    for p in paras:
        p_str = str(p or "").strip()
        if p_str and is_newsletter_or_promo_noise(p_str):
            return False
    if title and len(paras) >= 2 and not is_article_relevant_to_title(title, paras, min_ratio=0.30, min_shared=2):
        return False
    return True


def _is_bad_editorial_text(text: str) -> bool:
    """Detect paywall, promo, Yahoo disclosure, or paid-PR text in any derived field."""
    s = str(text or "").strip()
    if not s:
        return False
    return (
        is_paywall_or_login_noise(s)
        or is_newsletter_or_promo_noise(s)
        or is_low_value_roundup_or_promo(body=s)
    )


def scrub_poisoned_news_item(item: Dict[str, Any]) -> bool:
    """
    Atomically scrub paywall/promo/paid-PR poison from paragraphs AND all derived fields
    (content_snippet, lead_paragraph, summary_en/zh, article_content*, fact_bullets_*, ai_analysis, cover_image).
    Returns True if any contamination was found and scrubbed.
    """
    if not isinstance(item, dict):
        return False

    scrubbed = False
    inline_imgs = item.get("inline_images")
    cover_cap = item.get("image_caption")

    raw_en = item.get("paragraphs") if isinstance(item.get("paragraphs"), list) else []
    raw_zh_pre = item.get("paragraphs_zh") if isinstance(item.get("paragraphs_zh"), list) else []
    if not str(item.get("image_caption") or "").strip():
        _cap_en = extract_cover_credit_from_paragraphs(raw_en)
        if _cap_en:
            item["image_caption"] = _cap_en
            scrubbed = True
    if not str(item.get("image_caption_zh") or "").strip():
        _cap_zh = extract_cover_credit_from_paragraphs(raw_zh_pre)
        if _cap_zh:
            item["image_caption_zh"] = _cap_zh
            scrubbed = True
    cover_cap = item.get("image_caption")
    raw_en_joined = "\n\n".join(str(p or "") for p in raw_en)
    whole_doc_flagged, _ = detect_low_value_roundup_or_promo(
        title=str(item.get("title") or ""),
        url=str(item.get("url") or ""),
        body=raw_en_joined or str(item.get("article_content") or item.get("full_text_en") or ""),
    )
    if whole_doc_flagged:
        clean_en = []
        clean_zh = []
        item["paragraphs"] = []
        if isinstance(item.get("paragraphs_zh"), list):
            item["paragraphs_zh"] = []
        item["is_substantive"] = False
        scrubbed = True
    else:
        clean_en = clean_article_paragraphs(raw_en, inline_images=inline_imgs, cover_caption=cover_cap)
        if raw_en and clean_en != [str(p or "").strip() for p in raw_en]:
            item["paragraphs"] = clean_en
            scrubbed = True

        raw_zh = item.get("paragraphs_zh") if isinstance(item.get("paragraphs_zh"), list) else []
        clean_zh = clean_article_paragraphs(raw_zh, inline_images=inline_imgs, cover_caption=cover_cap, is_zh=True)
        if raw_zh and clean_zh != [str(p or "").strip() for p in raw_zh]:
            item["paragraphs_zh"] = clean_zh
            scrubbed = True

    en_changed = bool(whole_doc_flagged) or (bool(raw_en) and clean_en != [str(p or "").strip() for p in raw_en])
    # Rebuild or clear English long-form text if poisoned or out of sync with cleaned paragraphs
    for k in ("article_content", "article_content_en", "full_text_en"):
        val = str(item.get(k) or "").strip()
        if not val and k == "full_text_en":
            continue
        if (val and _is_bad_editorial_text(val)) or (val and en_changed):
            item[k] = "\n\n".join(clean_en) if clean_en else ""
            scrubbed = True

    raw_zh = item.get("paragraphs_zh") if isinstance(item.get("paragraphs_zh"), list) else []
    zh_changed = bool(whole_doc_flagged) or (bool(raw_zh) and clean_zh != [str(p or "").strip() for p in raw_zh])
    # Rebuild or clear Chinese long-form text if poisoned or paragraphs_zh changed
    for k in ("article_content_zh", "full_text_zh"):
        val = str(item.get(k) or "").strip()
        if not val:
            continue
        if _is_bad_editorial_text(val) or zh_changed:
            if clean_zh:
                item[k] = "\n\n".join(clean_zh)
            else:
                item[k] = ""
            scrubbed = True

    clean_lead = clean_en[0] if clean_en else ""

    if _is_bad_editorial_text(str(item.get("lead_paragraph") or "")):
        item["lead_paragraph"] = clean_lead
        scrubbed = True

    if _is_bad_editorial_text(str(item.get("content_snippet") or "")):
        item["content_snippet"] = clean_lead[:280] if clean_lead else ""
    if sanitize_editorial_text_fields(item, clean_lead=clean_lead):
        scrubbed = True

    if _is_bad_editorial_text(str(item.get("summary_en") or "")):
        item["summary_en"] = clean_lead[:260] if clean_lead else ""
        scrubbed = True

    if _is_bad_editorial_text(str(item.get("app_hook") or "")):
        item["app_hook"] = ""
        scrubbed = True

    if _is_bad_editorial_text(str(item.get("summary_zh") or "")):
        item["summary_zh"] = ""
        scrubbed = True

    for bk in ("fact_bullets_zh", "fact_bullets_en"):
        raw_b = item.get(bk)
        if isinstance(raw_b, list):
            kept = [b for b in raw_b if str(b or "").strip() and not _is_bad_editorial_text(str(b))]
            if len(kept) != len(raw_b):
                item[bk] = kept
                scrubbed = True

    ai_ana = item.get("ai_analysis")
    if isinstance(ai_ana, dict):
        if _is_bad_editorial_text(str(ai_ana.get("briefing_en") or "")):
            ai_ana["briefing_en"] = str(item.get("summary_en") or clean_lead[:260] or "")
            scrubbed = True
        if _is_bad_editorial_text(str(ai_ana.get("briefing_zh") or "")):
            ai_ana["briefing_zh"] = str(item.get("summary_zh") or "")
            scrubbed = True
        for ik in ("insight_en", "insight_zh"):
            if _is_bad_editorial_text(str(ai_ana.get(ik) or "")):
                ai_ana[ik] = ""
                scrubbed = True
        for ek in ("elements_en", "elements_zh"):
            el_dict = ai_ana.get(ek)
            if isinstance(el_dict, dict):
                for subk, subv in list(el_dict.items()):
                    if _is_bad_editorial_text(str(subv or "")):
                        el_dict[subk] = ""
                        scrubbed = True

    for imgk in ("cover_image", "image_url"):
        img_val = str(item.get(imgk) or "").strip()
        if img_val and not img_val.endswith("/images/og-default.jpg") and is_ad_or_promo_image(img_val):
            item[imgk] = "https://ainewsradar.xyz/images/og-default.jpg"
            scrubbed = True

    if isinstance(item.get("inline_videos"), list):
        kept_vids = [
            vd for vd in item["inline_videos"]
            if not is_blocked_syndication_target(str((vd.get("url") if isinstance(vd, dict) else vd) or ""))
        ]
        if len(kept_vids) != len(item["inline_videos"]):
            item["inline_videos"] = kept_vids
            scrubbed = True
    v_url = str(item.get("video_url") or "").strip()
    if v_url and is_blocked_syndication_target(v_url):
        v_rem = item.get("inline_videos") or []
        item["video_url"] = (v_rem[0].get("url") if v_rem and isinstance(v_rem[0], dict) else (v_rem[0] if v_rem else None))
        if not item["video_url"]:
            item["has_video"] = False
        scrubbed = True

    return scrubbed


# =========================================================================
# Social / X (Twitter) Tweet Anti-Ad, Anti-Crypto & Technical Substance Filter
# =========================================================================

VIP_X_HANDLES: Set[str] = {
    # Core lab leaders & scientists
    "sama", "karpathy", "ylecun", "demishassabis", "ilyasut", "darioamodei",
    "gdb", "elonmusk", "finkd", "satyanadella", "sundarpichai", "andrewyng",
    "drjimfan", "jeffdean", "drfeifei", "aravsrinivas", "arthurmensch", "aidangomez",
    "boztank", "jasonwei", "_jasonwei", "markchen90", "woj_zaremba", "johnschulman2",
    "amandaaskell", "ch402", "jackclarksf", "percyliang", "pabbeel", "svlevine",
    "chelseabfinn", "chrmanning", "danqic", "npew", "danhendrycks", "paul_christiano",
    "janleike", "leopoldasch", "dwarkesh_sp", "tegmark", "esyudkowsky",
    "clementdelangue", "tunguz", "kantrowitz", "goodfellow_ian", "lexfridman",
    # Engineers, researchers & top tech chroniclers
    "thsottiaux", "_mohansolo", "polynoamial", "officiallogank", "swyx", "danshipper",
    "aaronlevie", "alliekmiller", "jasonlk", "eladgil", "benthompson", "lennysan",
    "alexandr_wang", "bindureddy", "svpino", "rowancheung", "samyamiam",
    "mikeyk", "alexalbert__", "kevin_t_ngo", "hwchase17", "jerryjliu0",
    "levelsio", "amasad", "emostaque", "fchollet", "emollick", "simonw",
    "rauchg", "rohanpaul_ai", "higgsfield_ai", "willdepue", "mattshumer_",
    "bcherny", "steipete", "hardmaru", "mustafasuleyman", "timsweeneyepic",
    "chamath", "paulg", "pmarca", "balajis", "gergelyorosz", "omarsar0",
    "addyosmani", "snowmaker",
    # Official frontier labs & core dev tools
    "openai", "openaidevs", "anthropicai", "claudeai", "claudedevs",
    "deepseek_ai", "googledeepmind", "googleai", "googleaistudio", "xai",
    "mistralai", "cursor_ai", "huggingface", "metaai", "aiatmeta",
    "msftresearch", "nvidiaai", "nvidia", "alibaba_qwen", "moonshotai",
    "zhipuai", "minimax_ai", "stepfun_ai", "cohere", "perplexityai",
    "perplexity_ai", "langchainai", "llama_index", "ollama", "lmstudioai",
    "vllm_project", "sgl_project", "unslothai", "crewaiinc", "replit", "v0",
    "vercel", "stackblitz", "codeiumdev", "togethercompute", "groqinc",
    "bfl_ml", "bfl_ai", "midjourney", "runwayml", "luma_ai", "kling_ai",
    "hailuo_ai", "suno_ai_", "elevenlabsio", "artificialanlys", "arena",
    "palantirtech", "snowflakedb", "databricks", "scale_ai",
}

SLOP_X_HANDLES: Set[str] = {
    "thelastrefuge2", "adi_8xx", "dummerspast39", "averymonroe_1",
    "hwaifu34", "dear_autumn0403", "arabnewspk", "philippinestar",
    "soayeb_0x", "slash1sol", "aiden_tech_ai", "2xnmore", "retrochainer",
    "sadcreatortalks", "sonofpeace0001", "joyasweets", "coolcha41",
    "monicaanan59099", "0sean__",
    # Repeat B2B SaaS ads, crypto promos & off-topic spam handles
    "ishanmkh", "rox_ai", "suinetwork", "lineabuild", "glennbeck", "kick",
    "albertaradios", "latexbunny00", "loneloom_", "sanrotasu0216", "mtslive",
    "jam_etc_art", "aftersell", "heytoha", "code_santrexai", "manishkumar_dev",
    "erkamyaman_ng", "deitaone", "kherah4", "collinsmbaka", "oglamozda",
    "wisdomofpower1", "alwitw2", "diademutd", "cyrilxbt", "mtave0128",
    "0xaminhajj", "kengdaica", "web3_tech_", "blockstercom",
}

X_DISCLOSED_AD_RE = re.compile(
    r"(?:^\s*(?:ad|advertisement|sponsored|promo)\s*[:：\-—]|(?:^|\s)(?:#ad|#sponsored|paid\s+partnership)\b)",
    re.I,
)

X_SAAS_PROMO_CTA_RE = re.compile(
    r"(\b(?:get|request|claim)\s+early\s+access\b|"
    r"\b(?:book|schedule)\s+(?:a|your)\s+(?:demo|call|meeting)\b|"
    r"\bjoin\s+(?:the\s+)?waitlist\b|"
    r"\bstart\s+(?:your\s+)?free\s+trial\b|"
    r"\bsign\s+up\s+(?:today|now)\b|"
    r"\buse\s+(?:promo\s+)?code\b|"
    r"\b(?:limited[- ]time|special)\s+offer\b.{0,80}(?:\$\d|\bstarts?\s+at\b|\buntil\b|\b%\s*off\b)|"
    r"\bstarts?\s+at\s+(?:just\s+)?\$\d+(?:\.\d+)?/(?:sec|min|mo|month|hr|hour|1k|token)\b|"
    r"\bsubscribe\s+to\s+our\s+newsletter\b|订阅我们的新闻通讯|"
    r"\bguided\s+switch\s+from\b|"
    r"\bget\s+\d+%\s+off\s+all\b.{0,40}\bmodels\b|"
    r"\bchristmas\s+came\s+early\s+to\b.{0,40}\bgateway\b|"
    r"\bfollow\s+us\s+and\s+reply\s+below\b|"
    r"\bfirst\s+\d+\s+.{0,40}\b(?:receive|win)\s+[\d,]+\s+(?:creation\s+)?credits\b|"
    r"关注我们并在下面回复|"
    r"\bmy\s+bullish\s+conviction\s+on\s+\$[a-z]{2,6}\b|"
    r"\badding\s+more\s+to\s+my\s+position\b|"
    r"\$[a-z]{2,6}\s+bears['’]?\s+biggest\s+disappointments\b|"
    r"\bwondering\s+if\s+anyone\s+else\s+saw\s+\$[a-z]{2,6}\b|"
    r"https?://hubs\.li/\S+|"
    r"https?://amzn\.to/\S+|"
    r"https?://[^\s]+/(?:contact|demo|book-?a?-?demo|waitlist|free-?trial)\b|"
    r"\blowest\s+price\s+(?:in|on)\s+the\s+market\b|"
    r"utm_source=x\b|"
    r"\bis\s+(?:now\s+)?live\s+on\s+[a-z0-9_]{3,24}\.[\s\S]{0,400}\btry\s+it\s*:\s*https?://|"
    r"\bis\s+now\s+available\s+on\s+[a-z0-9_]{3,24}!|"
    r"\btake\s+your\s+ai\s+\w+\s+creation\s+further\b|"
    r"\bright\s+inside\s+your\s+ai\s+workflow!|"
    r"\btry\s+the\s+workflow,\s*link\s+below\b|"
    r"\bone\s+integration\.\s*every\s+ai\s+storefront\b|"
    r"\bsave\s+(?:up\s+to\s+)?\d+%\s+on\b.{0,50}\b(?:plans?|subscriptions?|annual|billing|pricing)\b|"
    r"\bglobal\s+.{0,35}challenge\s+is\s+now\s+online\b|"
    r"\bprizes?\s+up\s+to\s+(?:us)?\$\d[\d,]*\b|"
    r"\b\d+\s+prizes?\s+in\s+total\b|"
    r"\bsend\s+it\s+to\s+(?:claude|chatgpt|gpt)\s+now,\s*or\s+delete\s+it\s+forever\b|"
    r"\bqr\s*=\s*full\s+skill\b|"
    # 2026-12-29 audit hardening: cash-prize contests, standalone SaaS "Try it:" CTAs, price comparison ads, waitlist UTM links
    r"\$\d[\d,]*\s+in\s+(?:cash\s+)?prizes\b|"
    r"\bgrand\s+prize\b|"
    r"\$\d[\d,]*\s+worth\s+of\s+(?:creative\s+)?credits\b|"
    r"\bcompete\s+for\s+\$\d[\d,]*\s+in\s+ip\s+development\b|"
    r"(?:^|\n|\s)try\s+it\s*:\s*https?://|"
    r"\bwe\s+compared\s+standard\s+prices\s+at\s+\d+\s+places\b|"
    r"utm_campaign=sales\b.{0,120}#waitlist\b|"
    r"#waitlist\b|"
    # 2026-12-31 audit hardening: API discount promos & Leanpub/ebook coupon ads
    r"\bis\s+now\s+\d+%\s+off\b|"
    r"\b\d+%\s+off\s+on\b|"
    r"\bis\s+on\s+sale\s+on\b|"
    r"\bwith\s+this\s+coupon\s*:|"
    r"\bget\s+it\s+for\s+\$\d+(?:\.\d+)?\s+with\b|"
    # 2026-12-31 post-Plan-A audit: CapCut Web affiliate wave, BytePlus holiday ads, training demo pitches, SEO growth threads
    r"\b(?:on|in)\s+capcut\s+web\b|"
    r"\bcapcut\s+web['’]s\s+model\s+lineup\b|"
    r"\bfirst-month\s+ultra\s+offer\b|"
    r"\bbook\s+your\s+free\s+demo\b|"
    r"\bquickest\s+seo\s+win\b|"
    r"\bhappy\s+20\d{2}\s+from\s+byteplus\b|"
    # 2027-01-02 accuracy audit hardening: Kling New Year pricing ads, MCP free-trial lead-gen, newsletter blurb
    r"\btry\s+(?:the\s+)?[a-z0-9_ ]{2,24}\s+mcp\s+for\s+free\s*:|"
    r"\blimited-time\s+new\s+year\s+offer\b|"
    r"\bpromotion\s+period\s*\(utc|"
    r"\bnew\s+users\s+can\s+get\s+started\s+at\s+just\s+\$\d|"
    r"^\s*issue\s+#\d+\s*:\s*[a-z])",
    re.I,
)

X_B2B_SALES_PITCH_RE = re.compile(
    r"(what\s+if\s+there\s+was\s+a\s+\w+\s+for\s+sales|"
    r"\b(?:agentic\s+crm|revenue\s+agent|gtm\s+workflow|sort\s+sales\s+leads|shopify\s+upsell)\b|"
    r"\bmigrate\s+off\s+(?:of\s+)?salesforce\b|"
    r"\bgenerate\s+\$\d+[mb]\s+in\s+pipeline\b|"
    r"\benterprise\s+accounts\s+by\s+eoq\b|"
    r"\bturn\s+any\s+idea\s+into\s+a\s+funnel\b|"
    r"\bintroducing\s+the\s+aftersell\b|"
    r"\bsmart\s+ring\s+turn\s+into\b|"
    r"\$\d+(?:\.\d+)?k\s*/\s*(?:mo|month)\b.*(?:cheat\s+code|exposed)|"
    r"\balready\s+pulling\s+\$\d+(?:\.\d+)?k\s+in\s+verified\s+revenue\b|"
    r"\bfor\s+just\s+\$\d+(?:\.\d+)?/(?:mo|month)\b)",
    re.I,
)

X_CRYPTO_WEB3_RE = re.compile(
    r"(\b(?:crypto|web3|blockchain|on[- ]?chain|nft|nfts|memecoin|airdrop|tokenomics|"
    r"presale|whitelist\s+mint|free\s+mint|cashtag|pump\.fun|make\.fun|dex)\b|"
    r"\$(?:sol|eth|btc|xrp|pepe|tao)\b|"
    r"#bitcoin\b|"
    r"\bundervalued\s+ai\s+trade\b|"
    r"\bagainst\s+#?bitcoin\b|"
    r"\bdiscovering\s+bitcoin['’]s\s+true\s+value\b|"
    r"\bblockworks\s+mcp\b|"
    r"\bhard\s+forks?\b.{0,80}\bchain\s+shutdowns?\b|"
    r"\bgive\s+away\b.*\bnft\b|"
    r"\bgenesis\s+(?:raffle|collection)\b|"
    r"\b(?:sui\s+agent|suinetwork|mysten_labs|walrusprotocol|teneo_protocol)\b)",
    re.I,
)

X_OFFTOPIC_JUNK_RE = re.compile(
    r"(latex\s+fits|#katiesigmond|#sfxmakeup|#shtwt|\bbl4de\b|\bglobalist\b|\bmaga\b|"
    r"\bll\.b\b|\bll\.m\b|#corporatelaw|#lawyer|"
    r"\bsubmit\s+your\s+music\s+to:\b|\bonlyfans\b|\bfansly\b|\bdildo\b|\bhentai\b|\bfuta\b|"
    r"\btung\s+tung\b|\bbrainrot\b|\bno\s+brush\s+engine\b|"
    r"\bneuro\s+weapons\b|\bbieng\s+tortured\b|\bretweet\s+to\s+win\b|\bfree\s+claude\s+pro\b|"
    r"\bwin\s+1\s+year\b|赢得\s*1\s*年|\bgiveaway\b|\bdrop\s+your\s+wallet\b|follow\s+\+\s+rt|"
    r"\bfarming\s+engagement\b|\bboilerplate\s+internet\s+summary\b)",
    re.I,
)

X_STRICT_AI_SUBSTANCE_RE = re.compile(
    r"\b(ai|artificial\s+intelligence|llm|llms|gpt(?:-\d+(?:\.\d+)?)?|chatgpt|"
    r"claude|gemini|deepseek|qwen|llama|mistral|grok|astra|flux|sora|kling|wan|muse|"
    r"openai|anthropic|deepmind|huggingface|agentic|ai\s+agents?|multi-agent|"
    r"agent\s+(?:harness|loop|framework|sdk|memory|evals?)|"
    r"mcp|rag|vlm|tts|asr|whisper|copilot|codex|cursor|comfyui|ollama|vllm|gguf|lora|"
    r"embedding|neural|foundation\s+model|open[- ]weights|"
    r"open[- ]source\s+(?:model|agent|benchmark|llm)|benchmark|swe-bench|"
    r"reasoning|transformer|diffusion|robotics|nvidia|gpu|tpu|agi|compute|inference|"
    r"fine-?tun(?:e|ing|ed)|post-?train(?:ed|ing)|model\s+weights|evals?|prompt(?:s|ing)?|"
    r"vibe[- ]?cod(?:e|ing)|vibecod(?:e|ing)|attention\s+layer|self-attention|mocap|vggt|"
    r"github|deep\s+learning|machine\s+learning)\b",
    re.I,
)


def parse_social_metric_number(val: Any) -> float:
    """Parse compact social metric counts like '101.6k' or '1.2M' into float."""
    s = str(val or "").strip().lower().replace(",", "")
    if not s:
        return 0.0
    mult = 1_000_000.0 if s.endswith("m") else (1_000.0 if s.endswith("k") else 1.0)
    try:
        return float(s.rstrip("mk")) * mult
    except ValueError:
        return 0.0


INVALID_X_HANDLES: Set[str] = {
    "i", "web", "status", "home", "intent", "share", "search", "explore",
    "settings", "notifications", "messages", "compose", "hashtag", "topics",
}

X_MUSK_OFFTOPIC_RE = re.compile(
    r"\b(starship|super\s+heavy|orbital\s+rocket|rocket\s+engineers|booster|reentry|caught\s+by\s+the\s+tower|"
    r"model\s+y|model\s+3|cybertruck|best-selling\s+car|spacex\s+delivers|total\s+earth\s+payload|"
    r"neuralink|blindsight|brain\s+interface|multiplanetary|ad\s+astra|mars\s+colon)\b",
    re.I,
)


def is_vip_x_handle(handle: str = "") -> bool:
    """Return True if an X handle belongs to a curated Tier-1 AI leader or flagship lab."""
    h = str(handle or "").strip().lstrip("@").lower()
    return bool(h and h in VIP_X_HANDLES)


def detect_low_value_or_promo_tweet(
    item: Optional[Dict[str, Any]] = None,
    *,
    text: str = "",
    title_zh: str = "",
    author_handle: str = "",
    author_name: str = "",
    author_role: str = "",
    metrics: Optional[Dict[str, Any]] = None,
    is_vip: Optional[bool] = None,
    require_substantive_ai: bool = True,
) -> Tuple[bool, str]:
    """
    Detect disclosed ads, B2B SaaS lead-gen pitches, crypto/NFT promos, NSFW/off-topic
    noise, invalid handles (e.g. `@i`), off-topic VIP replies/space/car posts, hashtag-only
    AI spam, and low-engagement promoted videos on X/Threads posts.
    """
    src = item if isinstance(item, dict) else {}
    h = str(author_handle or src.get("author_handle") or src.get("author") or "").strip().lstrip("@").lower()
    raw_en = str(
        text
        or src.get("full_text_en")
        or src.get("content_snippet")
        or src.get("title_en")
        or src.get("title")
        or ""
    ).strip()
    zh = str(title_zh or src.get("title_zh") or src.get("summary_zh") or "").strip()
    a_name = str(author_name or src.get("author") or "").strip()
    a_role = str(author_role or src.get("author_role") or "").strip()
    m = metrics if isinstance(metrics, dict) else (src.get("metrics") if isinstance(src.get("metrics"), dict) else {})

    vip_flag = is_vip_x_handle(h) if is_vip is None else bool(is_vip)

    if h in INVALID_X_HANDLES or (h and len(h) <= 1):
        return True, f"invalid_handle:{h}"

    if h in SLOP_X_HANDLES:
        return True, f"slop_handle:{h}"

    if X_DISCLOSED_AD_RE.search(raw_en):
        return True, "disclosed_ad"

    bio_and_text = f"{h} {a_name} {a_role} {raw_en} {zh}"
    if X_OFFTOPIC_JUNK_RE.search(bio_and_text):
        return True, "offtopic_or_nsfw_junk"

    # Strip #hashtags, @mentions and URLs once for substance checks
    sub_plain = re.sub(r"https?://\S+|@\w+|#[\w-]+", "", raw_en)
    sub_plain = re.sub(r"\s+", " ", sub_plain).strip()

    # Keep VIP feed strictly AI-focused: block Elon's pure SpaceX/Model Y/Neuralink posts & non-AI @replies
    if vip_flag:
        if h == "elonmusk" and X_MUSK_OFFTOPIC_RE.search(sub_plain) and not X_STRICT_AI_SUBSTANCE_RE.search(sub_plain):
            return True, "vip_offtopic_non_ai:elonmusk"
        if raw_en.lstrip().startswith("@") and not X_STRICT_AI_SUBSTANCE_RE.search(sub_plain):
            return True, f"vip_offtopic_reply:{h}"

    if not vip_flag:
        if X_CRYPTO_WEB3_RE.search(bio_and_text):
            return True, "crypto_web3_promo"

        if X_B2B_SALES_PITCH_RE.search(raw_en):
            return True, "b2b_sales_pitch"

        # Exempt multi-section long-form interview breakdowns (e.g. podcast show notes)
        is_longform_notes = len(raw_en) >= 1600 and ("00:00" in raw_en or "Timestamps:" in raw_en)
        if not is_longform_notes and X_SAAS_PROMO_CTA_RE.search(raw_en):
            return True, "saas_leadgen_cta"

        # Strip #hashtags, @mentions and URLs so unrelated posts cannot slip through via #AI / #LLM tags
        if require_substantive_ai:
            if not X_STRICT_AI_SUBSTANCE_RE.search(sub_plain):
                return True, "no_substantive_ai_topic"

        # Guard against paid Amplify / promoted videos with high impressions but flat organic likes
        views = parse_social_metric_number(m.get("views"))
        likes = parse_social_metric_number(m.get("likes"))
        is_fake_placeholder = views in (186_500.0, 152_000.0) and likes in (45_800.0, 38_200.0)
        if not is_fake_placeholder and views >= 10_000 and likes > 0:
            if (likes / views) < 0.003 and likes < 350:
                return True, f"low_engagement_ratio:{int(likes)}/{int(views)}"
        if not is_fake_placeholder and views >= 1_500 and likes <= 3 and (likes / views) < 0.0025:
            return True, f"low_engagement_stub:{int(likes)}/{int(views)}"

    return False, ""


def is_low_value_or_promo_tweet(*args: Any, **kwargs: Any) -> bool:
    """Boolean wrapper around detect_low_value_or_promo_tweet for streamlined gates."""
    flagged, _ = detect_low_value_or_promo_tweet(*args, **kwargs)
    return flagged


def clean_techmeme_title(title: str) -> str:
    """Strip Techmeme aggregator suffixes like '(Author Name/Source)' or '(Publisher Name)' and leading 'Report:'/'Filing:' prefixes."""
    if not title:
        return ""
    t = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", str(title)).strip()
    t = re.sub(r"\s*\([^()/]{2,60}/[^()/]{2,45}\)\s*$", "", t).strip()
    m_pub = re.search(r"\s*\(([A-Z][A-Za-z0-9\.\-&' ]{2,40})\)\s*$", t)
    if m_pub and len(t) >= 40:
        inner = m_pub.group(1).strip()
        # Keep genuine technical qualifiers (model versions, years, hardware specs)
        is_tech_qual = bool(re.search(r"\b(?:v\d|gpt|claude|gemini|deepseek|qwen|llama|ram|gpu|cpu|gb|tb|mb|usd|yc\s+[ws]\d+|q[1-4]|20\d{2}|beta|alpha|part\s+\d|updated?)\b", inner, re.I))
        known_pub = bool(re.search(r"\b(?:content|times|journal|post|bloomberg|reuters|forbes|fortune|verge|wired|techcrunch|cnbc|axios|politico|guardian|economist|insider|register|semafor|decoder|tribune|news|blog|review|chronicle|herald|press|wire|dispatch|standard|globe|observer|daily|weekly|magazine|press|media|report|digest)\b", inner, re.I))
        if not is_tech_qual and known_pub:
            t = t[:m_pub.start()].strip()
    t = re.sub(r"^(?:Report|Filing|Scoop|Source|Exclusive)\s*:\s*", "", t, flags=re.I).strip()
    t = re.sub(r"\s+", " ", t).strip()
    return t


_TRANSIENT_TRACKING_PARAM_PREFIXES: Tuple[str, ...] = (
    "utm_", "fbclid", "gclid", "mc_cid", "mc_eid", "guccounter",
    "accesstoken", "access_token", "reflink", "syn-", "mrfcid",
    "smod", "sharetoken", "sr_share", "smid", "cmpid", "oc",
)


def canonicalize_news_url(url: str) -> str:
    """Strip gift/tracking tokens (accessToken, reflink, st, syn-*, utm_*) while preserving canonical article identity."""
    if not url or not isinstance(url, str):
        return ""
    u = str(url).split("#")[0].strip()
    if not u.startswith(("http://", "https://")):
        return u
    from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse
    try:
        parsed = urlparse(u)
        host = (parsed.netloc or "").lower()
        # FT content UUID URLs never need query parameters
        if "ft.com" in host and "/content/" in parsed.path.lower():
            return urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "", ""))
        if not parsed.query:
            return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
        kept = []
        for k, v in parse_qsl(parsed.query, keep_blank_values=False):
            kl = k.lower()
            if any(kl == p or kl.startswith(p) for p in _TRANSIENT_TRACKING_PARAM_PREFIXES):
                continue
            # Drop WSJ share token `st=...`
            if kl == "st" and ("wsj.com" in host or "barrons.com" in host or "marketwatch.com" in host):
                continue
            # Drop standalone Bloomberg/Reuters/NYT share params
            if kl in ("embedded-checkout", "leadsource", "unlocked_article_code", "smtyp", "smvar"):
                continue
            kept.append((k, v))
        new_q = urlencode(kept) if kept else ""
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", new_q, ""))
    except Exception:
        return u


_CORE_AI_TOPIC_RE = re.compile(
    r"\b(ai|a\.i\.|artificial\s+intelligence|llm|llms|gpt(?:-\d+(?:\.\d+)?)?|chatgpt|o[134]-?(?:mini|pro)?|"
    r"claude|sonnet|opus|haiku|fable|anthropic|openai|deepmind|gemini|gemma|veo|genie|"
    r"deepseek|qwen|llama|mistral|grok|xai|meta\s+ai|copilot|codex|cursor|windsurf|"
    r"hugging\s*face|perplexity|midjourney|runway|sora|kling|hailuo|elevenlabs|"
    r"agent|agents|agentic|mcp|rag|vlm|chatbot|chatbots|neural|transformer|diffusion|"
    r"machine\s+learning|deep\s+learning|foundation\s+model|open[- ]weight|open[- ]source\s+(?:model|llm|agent)|"
    r"superintelligence|alignment|misalignment|evals?|metr|benchmark|swe-bench|inference|post-train|"
    r"reasoning\s+model|prompt\s+injection|hallucinat|synthetic\s+data|training\s+data|"
    r"nvidia|jensen\s+huang|sam\s+altman|dario\s+amodei|demis\s+hassabis|"
    r"blackwell|rubin|h100|h200|b200|tpu|npu|gpu|gpus|ai\s+chip|ai\s+chips|chip\s+export|"
    r"chip\s+bills?|chip\s+sector|chips\s+bills?|semiconductor|tsmc|asml|broadcom|amd|arm|qualcomm|"
    r"nous\s+research|megaspeed|trade\s+blacklist|entity\s+list|reverse\s+acquihire|model\s+collapse|"
    r"data\s*center|data\s*centre|server\s+farm|orbital\s+data|compute\s+power|hyperscaler|coreweave|oracle.*ai|compute|sovereign\s+ai|"
    r"robotics?|humanoid|embodied\s+ai|autonomous\s+(?:vehicle|driving|drone)|waymo|palantir|"
    r"rabbit\s+r1|smart\s+glasses|scale\s+ai|mercor|databricks|plaud|safe\s+superintelligence|thinking\s+machines|vibe\s+cod|vibe\s+hack)\b|"
    r"人工智能|大模型|大语言模型|智能体|机器人|人形机器人|芯片|半导体|算力|数据中心|深度学习|机器学习|英伟达|开源模型|推理模型|世界模型",
    re.I,
)

_NON_AI_LAB_ALLOW_RE = re.compile(
    r"(?:openai\.com|anthropic\.com|claude\.com|deepmind\.google|institute\.deepmind\.com|ai\.google|ai\.meta\.com|huggingface\.co|the-decoder\.com|siliconangle\.com)",
    re.I,
)

_EXPLICIT_NON_AI_FLUFF_RE = re.compile(
    r"\b(?:pornhub|aylo|luxury\s+yachts?|tiny\s+trackers.*insects|lives\s+of\s+insects|"
    r"anacron\s+backdoor|mobilebackup\s+zero-day|child\s+safety\s+reforms.*roblox|"
    r"opens\s+article\s+publishing.*premium\s+users)\b",
    re.I,
)


def is_news_ai_relevant(
    title: str = "",
    summary: str = "",
    url: str = "",
    source: str = "",
) -> bool:
    """Return True if a news item is genuinely about AI, frontier models, chips, compute, robotics, or AI policy/security."""
    t = str(title or "").strip()
    s = str(summary or "").strip()
    u = str(url or "").strip()
    src = str(source or "").strip()
    if u and _NON_AI_LAB_ALLOW_RE.search(u):
        return True
    if _EXPLICIT_NON_AI_FLUFF_RE.search(f"{t} {u}"):
        return False
    # Allow explicit AI vertical URL paths unless blocked above
    if re.search(r"/(?:ai-artificial-intelligence|ai-memes|ai-religion)/", u, re.I):
        return True
    # Check title + url + short summary (strictly without body boilerplate dilution)
    check_text = f"{t} {s[:360]} {src}"
    return bool(_CORE_AI_TOPIC_RE.search(check_text))


def has_semantic_summary_match(
    item_title: str,
    item_body: str,
    summary_text: str,
    min_shared: int = 2,
    min_ratio: float = 0.08,
) -> bool:
    """
    Verify an AI-generated English summary/briefing actually describes the source article
    (catches cross-article Gemini batch index shifts or stale hallucinations).
    Returns True when valid or when reference text is too short to evaluate.
    """
    sum_toks = extract_semantic_tokens(summary_text or "")
    if len(sum_toks) < 6:
        return True
    ref_body = (item_body or "").strip()
    ref_text = f"{item_title or ''} {ref_body[:2000]}".strip()
    ref_toks = extract_semantic_tokens(ref_text)
    if len(ref_toks) < 6:
        return True
    shared_set = ref_toks & sum_toks
    shared = len(shared_set)
    # Ignore generic vocabulary overlap (e.g. {"technology", "company"} on shifted Anthropic/Target summaries!)
    _GENERIC_SUMMARY_TOKENS = {
        "ai", "model", "models", "tech", "technology", "company", "companies", "report", "reports",
        "system", "systems", "data", "platform", "platforms", "business", "enterprise", "industry",
        "product", "products", "service", "services", "user", "users", "development", "framework",
        "software", "application", "applications", "security", "digital", "global", "market",
        "network", "tool", "tools", "code", "coding", "access", "million", "billion", "percent",
        "year", "years", "work", "time", "world", "power", "team", "built", "build", "make",
        "makes", "made", "says", "said", "based", "using", "used", "help", "helps", "new",
        "first", "large", "high", "real", "more", "most", "much", "many", "also", "even",
        "just", "over", "into", "public", "private", "agent", "agents", "china", "united", "states",
    }
    non_generic_shared = len(shared_set - _GENERIC_SUMMARY_TOKENS)
    if non_generic_shared < 2:
        return False
    denom = float(min(len(ref_toks), len(sum_toks)))
    ratio = shared / max(1.0, denom)
    return shared >= min_shared or ratio >= min_ratio


def is_article_relevant_to_title(
    title: str,
    paragraphs: Iterable[Any],
    cand_title: str = "",
    min_ratio: float = 0.40,
    min_shared: int = 2,
) -> bool:
    """
    Verify using whole-word normalized semantic tokens that an extracted/syndicated
    article actually corresponds to the target headline (prevents cross-article mismatches).
    """
    clean_t = clean_techmeme_title(title or "")
    ref_tokens = extract_semantic_tokens(clean_t)
    if len(ref_tokens) < 3:
        return True
    p_list = [str(p or "").strip() for p in (paragraphs or []) if str(p or "").strip()]
    if not p_list:
        return False
    # Validate strictly against ACTUAL body paragraphs (never mix cand_title into body,
    # otherwise falling back to the original headline creates a 100% self-match loophole).
    lead_sample = " ".join(p_list[:5])
    ov_body, shared_body = semantic_overlap_ratio(ref_tokens, lead_sample)
    req_shared = min(min_shared, len(ref_tokens))
    if shared_body < req_shared or ov_body < min_ratio:
        return False
    if cand_title:
        ov_title, shared_title = semantic_overlap_ratio(ref_tokens, cand_title)
        if len(ref_tokens) >= 4 and shared_title < 2 and ov_title < 0.30:
            return False
    return True





