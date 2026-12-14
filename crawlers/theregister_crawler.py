#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
The Register Dedicated Crawler (`theregister.com`)
=============================================================================
Isolated crawler for The Register enterprise AI, infrastructure & security news:
- Parses `#body`, `#article`, `<article>`.
- Strips Register whitepaper promos, Bootnote/Sponsored widgets, & reg-jobs links.
- Localizes `regmedia.co.uk` editorial cover photography -> `/images/theregister_<hash>.jpg`.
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

_CACHE_FILE = os.path.join(DATA_DIR, "theregister_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    "#body",
    "#article",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[•·\-|]\s*The Register\s*$",
)

NOISE_PHRASES = (
    "get our tech resources",
    "sponsored",
    "get more in-depth coverage",
    "send us a news tip",
    "situation publishing",
    "all rights reserved",
    "bootnote",
)


def is_theregister_url(url: str) -> bool:
    """Return True if URL belongs to `theregister.com` or `theregister.co.uk`."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return (
        host == "theregister.com"
        or host.endswith(".theregister.com")
        or host == "theregister.co.uk"
        or host.endswith(".theregister.co.uk")
    )


def crawl_theregister(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated The Register crawler returning cleaned article body and local cover."""
    result: Dict[str, Any] = {
        "url": url,
        "source": "The Register",
        "domain": "theregister.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "The Register",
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
    if not url or not is_theregister_url(url):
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
        source_name="The Register",
        domain="theregister.com",
        body_selectors=BODY_SELECTORS,
        title_suffix_patterns=TITLE_SUFFIXES,
        extra_noise_phrases=NOISE_PHRASES,
        decompose_selectors=(".wptl", ".list_tagline", ".promo", ".comments", "#article-comments"),
        stop_phrases=("get our tech resources", "more about these topics", "tips and corrections"),
        bad_image_tokens=("theregister-logo", "vulture", "avatar", "reg_logo"),
    )

    if localize_cover and html_text is None and extracted.get("cover_image"):
        loc = localize_cover_image(extracted["cover_image"], "theregister", proxies=proxies, referer=url)
        extracted["cover_image"] = loc
        extracted["image_url"] = loc

    if not extracted.get("title") and title:
        extracted["title"] = re.sub(r"\s*[•·\-|]\s*The Register\s*$", "", title, flags=re.I).strip()

    extracted["extraction_tier"] = tier
    if use_cache and html_text is None and extracted.get("is_substantive"):
        _MEM_CACHE[cache_key] = dict(extracted)
        save_disk_cache(_CACHE_FILE, _MEM_CACHE)
    return extracted
