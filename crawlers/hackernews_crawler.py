#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dedicated Hacker News (`news.ycombinator.com`) High-Signal Discovery & Extraction Channel
========================================================================================
Ensures Hacker News contributes genuine engineering breakthroughs, open-source AI tools,
and deep technical discussions while blocking low-effort low-score water posts (`5 pts / 2 cmts`),
"without AI" / anti-AI rants, job postings, and empty placeholder shells.

Pipeline:
  1. Dual-track discovery (`search_by_date` `points>=30` + `tags=front_page` AI match).
  2. Strict relevance & engagement gating (`is_high_value_hn_story`):
     - Self-posts (`news.ycombinator.com`): requires `points >= 50` and `comments >= 15`.
     - External engineering/research links: requires `points >= 30` (or `Show HN` >= 25 & comments >= 5).
     - Anti-AI / generic career / hiring / rant exclusion (`without AI`, `who is hiring`, etc.).
  3. Full HN Algolia Item API (`/api/v1/items/{id}`) extraction for Ask HN / Show HN threads,
     aggregating the OP prompt + top-ranked technical replies cleanly with zero fake stock covers.
"""

from __future__ import annotations

import html as html_lib
import json
import os
import re
import threading
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

from crawlers.content_filters import (
    clean_article_paragraphs,
    has_paywall_or_truncation_noise,
    is_ad_or_promo_image,
    is_newsletter_or_promo_noise,
    is_paywall_or_login_noise,
)

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DISK_CACHE_FILE = os.path.join(_PROJECT_ROOT, "data", "hackernews_cache.json")

_CACHE_LOCK = threading.Lock()
_HN_MEMORY_CACHE: Dict[str, Dict[str, Any]] = {}
_DISK_CACHE_LOADED = False

HN_AI_CORE_RE = re.compile(
    r"\b(ai|llm|llms|gpt|openai|anthropic|claude|deepseek|gemini|qwen|llama|mistral|minimax|"
    r"grok|agent|agents|agentic|mcp|rag|diffusion|transformer|neural|nvidia|robotics|"
    r"copilot|cursor|vllm|ollama|reasoning|inference|open-weight|open\s+weights|benchmark|benchmarks)\b",
    re.I,
)

HN_ANTI_OR_OFFTOPIC_RE = re.compile(
    r"\bwithout\s+ai\b|"
    r"\bno\s+ai\b|"
    r"\banti-?ai\b|"
    r"\bnon[- ]?ai\s+frontpage\b|"
    r"\bstop\s+using\s+(?:ai|claude|chatgpt)\b|"
    r"\bmass\s+casualty\b|"
    r"\bunpopular\s+opinion\b|"
    r"\bis\s+a?\s*founding\b.*\bengineer\b|"
    r"\bwho\s+is\s+hiring\b|"
    r"\bwho\s+wants\s+to\s+be\s+hired\b|"
    r"\bdeal\s+with\s+overwhelm\b|"
    r"\bwhat\s+are\s+you\s+working\s+on\b|"
    r"\bbest\s+podcasts\b|"
    r"\byc\s+needs\b|"
    r"\bwhen\s+was\s+(?:the\s+)?last\s+time\s+ai\b|"
    r"\bhow\s+are\s+you\s+hoping\s+to\s+build\s+a\s+business\b|"
    r"\bwhere\s+did\s+you\s+move\s+to\s+from\b|"
    r"\bwill\s+[\"“']?ai\s+safety\b.*\bdystopia\b|"
    r"\bwhat\s+is\s+your\s+experience\s+with\b",
    re.I,
)

_JOB_DOMAINS: Tuple[str, ...] = (
    "jobs.ashbyhq.com",
    "boards.greenhouse.io",
    "jobs.lever.co",
    "workatastartup.com",
    "ycombinator.com/companies",
)

MIN_HN_EXTERNAL_POINTS = 30
MIN_HN_SHOW_POINTS = 30
MIN_HN_SHOW_COMMENTS = 8
MIN_HN_SELF_POINTS = 80
MIN_HN_SELF_COMMENTS = 25
MIN_HN_EXTERNAL_ARTICLE_CHARS = 800
MIN_HN_EXTERNAL_PARAS = 3

_README_CODE_LINE_RE = re.compile(
    r"^\s*(?://|/\*|\*/|#\s*README\.md\b|>\s*/?(?:plugin|npx|npm|pip|uv|curl|git|brew)\b|\$\s+|curl\s+-fsSL\b|irm\s+https?://|git\s+clone\b|@article\{|Fetch\s+\.torrent|Link:\s*https?://|import\s+\{|export\s+(?:default|const|function)\b)",
    re.I,
)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html;q=0.9",
}


def is_hackernews_url(url: str) -> bool:
    """Return True if URL points to a Hacker News item or domain (`news.ycombinator.com`)."""
    if not url or not isinstance(url, str):
        return False
    try:
        host = (urllib.parse.urlparse(url).netloc or "").lower().split(":")[0]
        return host == "news.ycombinator.com" or host == "ycombinator.com"
    except Exception:
        return "news.ycombinator.com" in url.lower()


def _extract_hn_item_id(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"[?&]id=(\d+)", url)
    return m.group(1) if m else ""


def _canonical_hn_key(url: str) -> str:
    iid = _extract_hn_item_id(url)
    if iid:
        return f"https://news.ycombinator.com/item?id={iid}"
    return (url or "").split("#")[0].strip()


def is_high_value_hn_story(hit: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Validate whether an Algolia Hacker News hit meets quality, topical AI relevance,
    and community engagement thresholds.
    Returns (True, "ok") or (False, reason).
    """
    if not isinstance(hit, dict):
        return False, "invalid_hit"

    title = str(hit.get("title") or "").strip()
    if not title:
        return False, "empty_title"

    url = str(hit.get("url") or "").strip()
    points = int(hit.get("points") or 0)
    comments = int(hit.get("num_comments") or 0)

    if HN_ANTI_OR_OFFTOPIC_RE.search(title):
        return False, "anti_or_offtopic_title"

    if not HN_AI_CORE_RE.search(title):
        return False, "non_ai_topic"

    if url:
        low_u = url.lower()
        if any(jd in low_u for jd in _JOB_DOMAINS):
            return False, "job_posting"

    is_self = (not url) or is_hackernews_url(url)
    is_show_hn = title.lower().startswith("show hn:")

    if is_self:
        if points < MIN_HN_SELF_POINTS or comments < MIN_HN_SELF_COMMENTS:
            return False, f"low_engagement_self({points}pts,{comments}cmts)"
        return True, "ok_self"

    if is_show_hn:
        if points >= MIN_HN_SHOW_POINTS and comments >= MIN_HN_SHOW_COMMENTS:
            return True, "ok_show_hn"
        return False, f"low_engagement_show({points}pts,{comments}cmts)"

    if points >= MIN_HN_EXTERNAL_POINTS:
        return True, "ok_external"

    return False, f"low_engagement_external({points}pts)"


def is_low_value_hn_content(text: str, title: str = "", url: str = "") -> Tuple[bool, str]:
    """
    Detect low-value single-page Show HN tool READMEs, code-comment landings (`// ...`),
    CLI install snippets, and shallow < 800-char blurbs that do not qualify as substantive news.
    """
    raw = (text or "").strip()
    if not raw:
        return True, "empty_body"

    raw_lines = [ln.strip() for ln in re.split(r"\n+", raw) if ln.strip()]
    if not raw_lines:
        return True, "empty_lines"

    code_like = sum(1 for ln in raw_lines if _README_CODE_LINE_RE.search(ln))
    if len(raw_lines) >= 2 and (code_like / float(len(raw_lines))) >= 0.4:
        return True, f"code_comment_readme({code_like}/{len(raw_lines)})"

    # Keep genuine narrative paragraphs (not CLI commands / // comment snippets)
    narrative_paras = [
        ln for ln in raw_lines
        if len(ln) >= 40
        and not _README_CODE_LINE_RE.search(ln)
        and re.search(r"[\.!\?\"'”’\)\u3002\uff01\uff1f]$", ln)
    ]
    clean_len = sum(len(p) for p in narrative_paras)
    if len(narrative_paras) < MIN_HN_EXTERNAL_PARAS or clean_len < MIN_HN_EXTERNAL_ARTICLE_CHARS:
        return True, f"shallow_prose(paras={len(narrative_paras)},chars={clean_len})"

    return False, "ok"


def is_substantive_hn_external_article(article_text: str, title: str = "", url: str = "") -> bool:
    """Return True only when an external HN link provides >= 800 chars of real multi-paragraph reporting."""
    bad, _ = is_low_value_hn_content(article_text, title=title, url=url)
    return not bad


def _clean_hn_html_fragment(raw_html: str) -> str:
    """Convert HN Algolia/HTML comment markup into clean, readable plain-text paragraphs."""
    if not raw_html:
        return ""
    s = str(raw_html)
    # Turn <p> and <br> boundaries cleanly before stripping HTML tags
    s = re.sub(r"<(?:br|p)\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</p>", "\n", s, flags=re.I)
    # Remove reply links / navigation chrome
    s = re.sub(r'<a[^>]+href=["\']reply\?[^"\']+["\'][^>]*>.*?</a>', " ", s, flags=re.I | re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_lib.unescape(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s).strip()
    return s


def _collect_top_hn_comments(
    children: List[Dict[str, Any]],
    limit: int = 8,
) -> List[str]:
    """Flatten top-level / top-scored HN discussion replies with attribution."""
    if not children or not isinstance(children, list):
        return []

    scored: List[Tuple[int, str, str]] = []
    for child in children:
        if not isinstance(child, dict):
            continue
        author = str(child.get("author") or "").strip()
        raw_text = str(child.get("text") or "").strip()
        if not author or not raw_text:
            continue
        cleaned = _clean_hn_html_fragment(raw_text)
        # Skip trivial one-liners or deleted placeholders
        if len(cleaned) < 80 or cleaned.lower() in ("[deleted]", "[dead]", "[flagged]"):
            continue
        if is_paywall_or_login_noise(cleaned) or is_newsletter_or_promo_noise(cleaned):
            continue
        # Score by comment point weight + depth of nested discussion + bounded length
        c_pts = int(child.get("points") or 0)
        sub_count = len(child.get("children") or [])
        rank = c_pts * 5 + sub_count * 12 + min(len(cleaned), 450) // 15
        # Collapse inner newlines inside a single speaker block cleanly
        single_para = re.sub(r"\s+", " ", cleaned).strip()
        if len(single_para) > 650:
            single_para = single_para[:647].rsplit(" ", 1)[0] + "."
        scored.append((rank, author, single_para))

    scored.sort(key=lambda x: x[0], reverse=True)
    out: List[str] = []
    seen_authors: Set[str] = set()
    for _, author, body in scored:
        if author in seen_authors:
            continue
        seen_authors.add(author)
        out.append(f"{author}: {body}")
        if len(out) >= limit:
            break
    return out


def _load_disk_cache() -> None:
    global _DISK_CACHE_LOADED
    with _CACHE_LOCK:
        if _DISK_CACHE_LOADED:
            return
        _DISK_CACHE_LOADED = True
        if not os.path.exists(_DISK_CACHE_FILE):
            return
        try:
            with open(_DISK_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if not isinstance(v, dict):
                        continue
                    paras = v.get("paragraphs") or []
                    if not paras or has_paywall_or_truncation_noise(paras):
                        continue
                    _HN_MEMORY_CACHE[k] = v
        except Exception:
            pass


def _save_disk_cache(key: str, entry: Dict[str, Any]) -> None:
    if not key or not isinstance(entry, dict):
        return
    if not entry.get("is_substantive") or has_paywall_or_truncation_noise(entry.get("paragraphs") or []):
        return
    with _CACHE_LOCK:
        _HN_MEMORY_CACHE[key] = entry
        try:
            from crawlers.editorial_dom import save_disk_cache
            serializable = {
                k: v
                for k, v in list(_HN_MEMORY_CACHE.items())[-120:]
                if isinstance(v, dict) and v.get("is_substantive")
            }
        except Exception:
            return
    try:
        save_disk_cache(_DISK_CACHE_FILE, serializable, max_entries=120)
    except Exception:
        pass


def _parse_hn_html(url: str, html_text: str, hint_title: str = "") -> Dict[str, Any]:
    """Parse injected HTML (supports standard <article> audit HTML as well as HN thread DOM)."""
    res: Dict[str, Any] = {
        "status": "failed",
        "source": "Hacker News",
        "url": url,
        "title": hint_title or "",
        "author": "Hacker News",
        "published_at": None,
        "cover_image": None,
        "image_url": None,
        "inline_images": [],
        "subheadings": [],
        "paragraphs": [],
        "paras_count": 0,
        "full_text": "",
        "lead_paragraph": "",
        "is_substantive": False,
        "is_paywalled": False,
    }
    if not html_text or len(html_text) < 120:
        return res

    # Title
    m_og = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    m_title = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    m_hn_link = re.search(r'<span[^>]+class=["\'][^"\']*titleline[^"\']*["\'][^>]*>.*?<a[^>]*>(.*?)</a>', html_text, re.I | re.S)
    raw_t = (
        (m_og.group(1) if m_og else "")
        or (re.sub(r"<[^>]+>", "", m_hn_link.group(1)) if m_hn_link else "")
        or (re.sub(r"\s*\|\s*Hacker News\s*$", "", m_title.group(1), flags=re.I) if m_title else "")
    )
    clean_t = html_lib.unescape(" ".join(raw_t.split())).strip()
    if clean_t:
        res["title"] = clean_t

    # Author
    m_au = re.search(r'<meta[^>]+name=["\']author["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    m_hn_user = re.search(r'class=["\']hnuser["\'][^>]*>(.*?)</a>', html_text, re.I | re.S)
    if m_au:
        res["author"] = html_lib.unescape(m_au.group(1)).strip()
    elif m_hn_user:
        res["author"] = html_lib.unescape(re.sub(r"<[^>]+>", "", m_hn_user.group(1))).strip()

    # Optional og:image (filtered through ad-image guard)
    m_img = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_img:
        cand_img = html_lib.unescape(m_img.group(1)).strip()
        if not is_ad_or_promo_image(cand_img, context_text=m_img.group(0)):
            res["cover_image"] = cand_img
            res["image_url"] = cand_img

    paras: List[str] = []
    # Check HN DOM .toptext / .commtext first
    m_top = re.search(r'<div[^>]+class=["\'][^"\']*toptext[^"\']*["\'][^>]*>(.*?)</div>', html_text, re.I | re.S)
    if m_top:
        top_txt = _clean_hn_html_fragment(m_top.group(1))
        for line in top_txt.split("\n"):
            line_c = line.strip()
            if len(line_c) >= 20:
                paras.append(line_c)
    for cm in re.finditer(r'<div[^>]+class=["\'][^"\']*commtext[^"\']*["\'][^>]*>(.*?)</div>', html_text, re.I | re.S):
        c_txt = _clean_hn_html_fragment(cm.group(1))
        c_line = re.sub(r"\s+", " ", c_txt).strip()
        if len(c_line) >= 40:
            paras.append(c_line)

    # Generic <article> fallback (used by audit_source_crawlers.py & blog links; never raw full-page <html>)
    if not paras:
        art_m = re.search(r"<(?:article|main)\b[^>]*>(.*?)</(?:article|main)>", html_text, re.I | re.S)
        if art_m:
            scope = re.sub(
                r"<(?:style|script|noscript|nav|footer|aside)\b[^>]*>.*?</(?:style|script|noscript|nav|footer|aside)>",
                " ",
                art_m.group(1),
                flags=re.I | re.S,
            )
            for pm in re.findall(r"<p[^>]*>(.*?)</p>", scope, re.I | re.S):
                p_clean = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", pm))).strip()
                if len(p_clean) >= 25:
                    paras.append(p_clean)

    from crawlers.content_filters import is_editorial_noise_or_watermark
    paras = [p for p in clean_article_paragraphs(paras) if not is_editorial_noise_or_watermark(p)]
    if paras:
        cli_hits = sum(1 for p in paras if is_editorial_noise_or_watermark(p) or re.search(r'(?:curl\s+-fsSL|\birm\s+https?://|\bgit\s+clone\b|@article\{|Fetch\s+\.torrent)', p, re.I))
        if cli_hits > max(1, int(len(paras) * 0.2)):
            paras = []
    if paras:
        res["paragraphs"] = paras
        res["paras_count"] = len(paras)
        res["full_text"] = "\n\n".join(paras)
        res["lead_paragraph"] = paras[0]
        res["is_substantive"] = len(paras) >= 2 and len(res["full_text"]) >= 250
        if res["is_substantive"]:
            res["status"] = "success"
    return res


def crawl_hackernews(
    url: str,
    title: str = "",
    html_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Isolated Hacker News crawler.
    Fetches genuine OP prompt + top-scored community replies via Algolia Items API
    for `news.ycombinator.com/item?id=...` threads, rejecting empty shells.
    """
    _load_disk_cache()
    res: Dict[str, Any] = {
        "status": "failed",
        "source": "Hacker News",
        "url": url,
        "title": title or "",
        "author": "Hacker News",
        "published_at": None,
        "cover_image": None,
        "image_url": None,
        "inline_images": [],
        "subheadings": [],
        "paragraphs": [],
        "paras_count": 0,
        "full_text": "",
        "lead_paragraph": "",
        "is_substantive": False,
        "is_paywalled": False,
    }
    if not url or not is_hackernews_url(url):
        return res

    if html_text is not None:
        return _parse_hn_html(url, html_text, hint_title=title)

    cache_key = _canonical_hn_key(url)
    with _CACHE_LOCK:
        cached = _HN_MEMORY_CACHE.get(cache_key)
    if cached and cached.get("is_substantive") and not has_paywall_or_truncation_noise(cached.get("paragraphs") or []):
        copy_res = dict(cached)
        copy_res["url"] = url
        if title and not copy_res.get("title"):
            copy_res["title"] = title
        return copy_res

    item_id = _extract_hn_item_id(url)
    if not item_id:
        return res

    try:
        with httpx.Client(headers=_HEADERS, timeout=12, follow_redirects=True) as client:
            r = client.get(f"https://hn.algolia.com/api/v1/items/{item_id}")
            if r.status_code != 200:
                return res
            data = r.json()
    except Exception:
        return res

    hn_title = str(data.get("title") or title or "").strip()
    points = int(data.get("points") or 0)
    children = data.get("children") or []
    est_comments = len(children)

    # Check high-signal gate if full metadata returned from API
    if hn_title and HN_ANTI_OR_OFFTOPIC_RE.search(hn_title):
        return res
    if points > 0 and points < MIN_HN_SELF_POINTS and est_comments < MIN_HN_SELF_COMMENTS:
        # Respect engagement bar for HN self-posts
        return res

    paras: List[str] = []
    op_raw = str(data.get("text") or "").strip()
    if op_raw:
        op_clean = _clean_hn_html_fragment(op_raw)
        for line in op_clean.split("\n"):
            lc = line.strip()
            if len(lc) >= 20:
                paras.append(lc)

    top_replies = _collect_top_hn_comments(children, limit=8)
    paras.extend(top_replies)
    from crawlers.content_filters import is_editorial_noise_or_watermark
    paras = [p for p in clean_article_paragraphs(paras) if not is_editorial_noise_or_watermark(p)]

    if len(paras) < 2 or sum(len(p) for p in paras) < 250 or has_paywall_or_truncation_noise(paras):
        return res

    res["title"] = hn_title
    res["author"] = str(data.get("author") or "Hacker News").strip()
    res["published_at"] = data.get("created_at")
    res["paragraphs"] = paras
    res["paras_count"] = len(paras)
    res["full_text"] = "\n\n".join(paras)
    res["lead_paragraph"] = paras[0]
    res["is_substantive"] = True
    res["status"] = "success"
    _save_disk_cache(cache_key, res)
    return res


def discover_high_value_hn_stories(max_items: int = 12) -> List[Dict[str, Any]]:
    """
    Dual-track discovery from Hacker News Algolia API:
      Track 1: Recent high-score AI stories (`search_by_date` `points>=30`).
      Track 2: Current HN Front Page (`tags=front_page`) matching AI engineering topics.
    Deduplicates and ranks strictly by engagement + topical signal.
    """
    candidates: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()

    cutoff_7d = int(time.time()) - 7 * 86400
    queries = [
        f"https://hn.algolia.com/api/v1/search_by_date?tags=story&query=AI+LLM+OpenAI+Claude+DeepSeek+Agent+Gemini&optionalWords=AI,LLM,OpenAI,Claude,DeepSeek,Agent,Gemini&numericFilters=points>=30,created_at_i>{cutoff_7d}&hitsPerPage=35",
        "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30",
    ]

    try:
        with httpx.Client(headers=_HEADERS, timeout=12) as client:
            for q_url in queries:
                try:
                    resp = client.get(q_url)
                    if resp.status_code != 200:
                        continue
                    for hit in resp.json().get("hits", []):
                        ok, _ = is_high_value_hn_story(hit)
                        if not ok:
                            continue
                        oid = str(hit.get("objectID") or "")
                        raw_u = (hit.get("url") or f"https://news.ycombinator.com/item?id={oid}").split("#")[0]
                        if oid in seen_keys or raw_u in seen_keys:
                            continue
                        if oid:
                            seen_keys.add(oid)
                        seen_keys.add(raw_u)
                        candidates.append(hit)
                except Exception:
                    continue
    except Exception:
        pass

    # Rank high-signal external engineering & high-heat HN debates highest
    candidates.sort(
        key=lambda x: (int(x.get("points") or 0) * 2 + int(x.get("num_comments") or 0)),
        reverse=True,
    )
    return candidates[:max_items]
