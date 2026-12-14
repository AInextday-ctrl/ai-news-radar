#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
Business Insider Dedicated Crawler (`businessinsider.com`)
=============================================================================
Isolated crawler for Business Insider AI & Big Tech features:
- Extracts full editorial body via DOM (`.content-lock-content`, `[data-e2e-name="article-body"]`)
  and JSON-LD `articleBody` / Wayback fallback for metered paywalls.
- Strips BI subscription cards, "Read the original article on Business Insider",
  and newsletter promo tails.
- Localizes `i.insider.com` cover imagery -> `/images/bi_<hash>.jpg`.
=============================================================================
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from .content_filters import has_paywall_or_truncation_noise, is_editorial_noise_or_watermark
from .editorial_dom import (
    DATA_DIR,
    canonicalize_url,
    extract_structured_article,
    fetch_html_multi_tier,
    get_proxies,
    load_disk_cache,
    localize_cover_image,
    save_disk_cache,
)

_CACHE_FILE = os.path.join(DATA_DIR, "businessinsider_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    "[data-e2e-name='article-body']",
    ".content-lock-content",
    ".post-content",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[-|–—]\s*Business Insider\s*$",
    r"\s*[-|–—]\s*Insider\s*$",
)

NOISE_PHRASES = (
    "read the original article on business insider",
    "read the original article on insider",
    "business insider tells the innovative stories",
    "sign up to get the inside scoop",
    "check out more stories",
    "got a tip?",
    "subscribe to business insider",
    "sign up for notifications from insider",
    "when you buy through our links, insider may earn",
)


def is_businessinsider_url(url: str) -> bool:
    """Return True if URL belongs to Business Insider / Insider domains."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return (
        host == "businessinsider.com"
        or host.endswith(".businessinsider.com")
        or host == "insider.com"
        or host.endswith(".insider.com")
    )


def crawl_businessinsider(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated Business Insider crawler returning cleaned article body and local cover."""
    result: Dict[str, Any] = {
        "url": url,
        "source": "Business Insider",
        "domain": "businessinsider.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "Business Insider",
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
    if not url or not is_businessinsider_url(url):
        return result

    cache_key = canonicalize_url(url)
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
            merged["url"] = url
            return merged

    proxies = get_proxies() if html_text is None else None
    raw_html = html_text
    tier = "injected_html"
    if raw_html is None:
        raw_html, tier = fetch_html_multi_tier(url, proxies=proxies)
    if not raw_html:
        return result

    extracted = extract_structured_article(
        html_text=raw_html,
        url=url,
        source_name="Business Insider",
        domain="businessinsider.com",
        body_selectors=BODY_SELECTORS,
        title_suffix_patterns=TITLE_SUFFIXES,
        extra_noise_phrases=NOISE_PHRASES,
        decompose_selectors=(".piano-paywall", "[data-e2e-name='newsletter-signup']", ".insider-plus-cta"),
        stop_phrases=("read the original article on business insider", "related video", "more: "),
        bad_image_tokens=("insider-logo", "bi-logo", "avatar"),
    )

    if localize_cover and html_text is None and extracted.get("cover_image"):
        loc = localize_cover_image(extracted["cover_image"], "bi", proxies=proxies, referer=url)
        extracted["cover_image"] = loc
        extracted["image_url"] = loc

    if not extracted.get("title") and title:
        extracted["title"] = re.sub(r"\s*[-|]\s*Business Insider\s*$", "", title, flags=re.I).strip()

    extracted["extraction_tier"] = tier
    if use_cache and html_text is None and extracted.get("is_substantive"):
        _MEM_CACHE[cache_key] = dict(extracted)
        save_disk_cache(_CACHE_FILE, _MEM_CACHE)
    return extracted
