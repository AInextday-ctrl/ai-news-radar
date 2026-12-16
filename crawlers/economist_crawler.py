#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
The Economist Dedicated Crawler (`economist.com`)
=============================================================================
Isolated crawler for The Economist Finance & Economics and Business analysis:
- Tier 1: Direct `curl_cffi` multi-impersonate HTML + dedicated `__NEXT_DATA__`
  `content.text` paragraph extractor + DOM (`section[data-body-id]`,
  `[data-component='paragraph']`) + JSON-LD `articleBody`.
- Tier 2: Wayback Machine CDX recovery when Cloudflare/subscriber wall blocks.
- Tier 3: Strict >=35% entity-verified syndication corroboration fallback.
- Image gate: Strict local byte-validated cover localization (`/images/economist_<hash>.jpg`).
=============================================================================
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .content_filters import (
    clean_article_paragraphs,
    has_paywall_or_truncation_noise,
    is_editorial_noise_or_watermark,
)
from .editorial_dom import (
    DATA_DIR,
    canonicalize_url,
    clean_text_fragment,
    extract_structured_article,
    fetch_html_multi_tier,
    fetch_syndication_corroboration,
    get_proxies,
    load_disk_cache,
    localize_cover_image,
    localize_inline_images,
    resolve_google_news_url,
    save_disk_cache,
)

_CACHE_FILE = os.path.join(DATA_DIR, "economist_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    "section[data-body-id]",
    "[data-component='article-body']",
    ".article__body-text",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[-|–—]\s*The Economist\s*$",
    r"\s*\|\s*Finance\s*&\s*economics\s*$",
    r"\s*\|\s*Business\s*$",
)

NOISE_PHRASES = (
    "for more expert analysis of the biggest stories in economics",
    "sign up to money talks",
    "listen to this story",
    "enjoy more audio and podcasts on ios or android",
    "reuse this content",
    "subscribe to the economist",
    "subscribers only",
    "this article appeared in the",
    "download the economist app",
    "already a subscriber?",
)

STRIP_PATTERNS = (
    r"\s*■\s*$",
)

BAD_IMAGE_TOKENS = (
    "economist-logo",
    "the-economist-logo",
    "e-paper",
    "static-content",
    "avatar",
    "headshot",
    "author-profile",
)


def is_economist_url(url: str) -> bool:
    """Return True if URL belongs to The Economist (`economist.com`)."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return host == "economist.com" or host.endswith(".economist.com")


def _extract_economist_next_data_paragraphs(html_text: str) -> List[str]:
    """Extract paragraph strings from The Economist's `__NEXT_DATA__` structured tree."""
    m = re.search(
        r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
        html_text or "",
        re.DOTALL | re.I,
    )
    if not m:
        return []
    try:
        payload = json.loads(m.group(1))
    except Exception:
        return []

    out: List[str] = []
    seen = set()

    def _collect_text(node: Any) -> str:
        if isinstance(node, str):
            return node
        if isinstance(node, list):
            return "".join(_collect_text(x) for x in node)
        if isinstance(node, dict):
            if node.get("type") == "text" and isinstance(node.get("data"), str):
                return node["data"]
            if "children" in node:
                return _collect_text(node["children"])
        return ""

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "tag" and node.get("name") == "p":
                txt = clean_text_fragment(_collect_text(node.get("children", [])))
                txt = re.sub(r"\s*■\s*$", "", txt).strip()
                if len(txt) >= 35:
                    k = txt.lower()[:120]
                    if k not in seen:
                        seen.add(k)
                        out.append(txt)
                return
            for v in node.values():
                if isinstance(v, (dict, list)):
                    _walk(v)
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, (dict, list)):
                    _walk(item)

    _walk(payload)
    return out[:35]


def crawl_economist(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated The Economist crawler with `__NEXT_DATA__`, Wayback, and syndication penetration."""
    result: Dict[str, Any] = {
        "url": url,
        "source": "The Economist",
        "domain": "economist.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "The Economist",
        "published_at": None,
        "cover_image": None,
        "image_url": None,
        "inline_images": [],
        "inline_videos": [],
        "subheadings": [],
        "paragraphs": [],
        "paras_count": 0,
        "lead_paragraph": "",
        "full_text": "",
        "article_content": "",
        "article_content_en": "",
        "is_substantive": False,
        "is_paywalled": False,
        "status": "failed",
    }
    if not url:
        return result

    proxies = get_proxies() if html_text is None else None
    target_url = url
    if "news.google.com" in target_url and html_text is None:
        target_url = resolve_google_news_url(target_url, proxies=proxies)
    if not is_economist_url(target_url):
        return result

    cache_key = canonicalize_url(target_url)
    if use_cache and not force_refresh and html_text is None:
        if not _MEM_CACHE:
            _MEM_CACHE.update(load_disk_cache(_CACHE_FILE))
        cached = _MEM_CACHE.get(cache_key)
        c_paras = cached.get("paragraphs") or [] if isinstance(cached, dict) else []
        if (
            isinstance(cached, dict)
            and cached.get("is_substantive")
            and c_paras
            and not has_paywall_or_truncation_noise(c_paras)
            and not any(is_editorial_noise_or_watermark(p) for p in c_paras)
        ):
            merged = dict(result)
            merged.update(cached)
            merged["url"] = target_url
            return merged

    raw_html = html_text
    tier = "injected_html"
    if raw_html is None:
        raw_html, tier = fetch_html_multi_tier(target_url, proxies=proxies, use_wayback=True)

    extracted: Dict[str, Any] = dict(result)
    if raw_html:
        next_paras = _extract_economist_next_data_paragraphs(raw_html)
        extracted = extract_structured_article(
            html_text=raw_html,
            url=target_url,
            source_name="The Economist",
            domain="economist.com",
            body_selectors=BODY_SELECTORS,
            title_suffix_patterns=TITLE_SUFFIXES,
            extra_noise_phrases=NOISE_PHRASES,
            extra_strip_patterns=STRIP_PATTERNS,
            decompose_selectors=("[data-testid='paywall']", ".regwall", ".newsletter-signup", "aside"),
            stop_phrases=("for more expert analysis", "this article appeared in the", "reuse this content"),
            bad_image_tokens=BAD_IMAGE_TOKENS,
            extra_paragraphs=next_paras,
        )

    if not extracted.get("title") and title:
        clean_t = title.strip()
        for suf in TITLE_SUFFIXES:
            clean_t = re.sub(suf, "", clean_t, flags=re.I).strip()
        extracted["title"] = clean_t

    if html_text is None and (not extracted.get("is_substantive") or len(extracted.get("paragraphs") or []) < 3):
        synd = fetch_syndication_corroboration(
            url=target_url,
            title=extracted.get("title") or (title or ""),
            source_domain="economist.com",
            proxies=proxies,
            extra_noise_phrases=NOISE_PHRASES,
            bad_image_tokens=BAD_IMAGE_TOKENS,
        )
        synd_paras: List[str] = synd.get("paragraphs") or []
        if len(synd_paras) >= 3:
            merged_paras = clean_article_paragraphs(list(extracted.get("paragraphs") or []) + synd_paras)
            if len(merged_paras) >= 3 and not has_paywall_or_truncation_noise(merged_paras):
                full_text = "\n\n".join(merged_paras).strip()
                extracted["paragraphs"] = merged_paras
                extracted["paras_count"] = len(merged_paras)
                extracted["lead_paragraph"] = merged_paras[0]
                extracted["full_text"] = full_text
                extracted["article_content"] = full_text
                extracted["article_content_en"] = full_text
                extracted["is_substantive"] = len(full_text) >= 240
                extracted["is_paywalled"] = False
                extracted["status"] = "success" if extracted["is_substantive"] else "failed"
                if not extracted.get("cover_image") and synd.get("cover_image"):
                    extracted["cover_image"] = synd["cover_image"]
                    extracted["image_url"] = synd["cover_image"]
                if synd.get("inline_images") and not extracted.get("inline_images"):
                    extracted["inline_images"] = synd["inline_images"]
                if synd.get("inline_videos") and not extracted.get("inline_videos"):
                    extracted["inline_videos"] = synd["inline_videos"]
                    extracted["video_url"] = synd["inline_videos"][0].get("url")
                    extracted["has_video"] = True
                tier = f"syndication:{synd.get('synd_source') or 'wire'}"

    if localize_cover and html_text is None:
        raw_cov = extracted.get("cover_image")
        if raw_cov:
            loc = localize_cover_image(
                raw_cov,
                "economist",
                proxies=proxies,
                referer=target_url,
                strict_local=True,
            )
            extracted["cover_image"] = loc
            extracted["image_url"] = loc
        if extracted.get("inline_images"):
            extracted["inline_images"] = localize_inline_images(
                extracted["inline_images"],
                "economist",
                proxies=proxies,
                referer=target_url,
                strict_local=True,
                skip_urls=[raw_cov, extracted.get("cover_image")],
            )
    elif not localize_cover:
        extracted["cover_image"] = None
        extracted["image_url"] = None
        extracted["inline_images"] = []

    extracted["url"] = target_url
    extracted["extraction_tier"] = tier
    if use_cache and html_text is None and extracted.get("is_substantive"):
        _MEM_CACHE[cache_key] = dict(extracted)
        save_disk_cache(_CACHE_FILE, _MEM_CACHE)
    return extracted
