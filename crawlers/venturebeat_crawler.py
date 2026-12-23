#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
VentureBeat Dedicated Crawler (`venturebeat.com`)
=============================================================================
Isolated crawler for VentureBeat AI & Enterprise Tech reporting:
- Automatically resolves Google News redirect URLs (`news.google.com`) when
  supplied by RSS aggregators or when direct links contain tracking params.
- Multi-tier fetch (`curl_cffi` -> `requests` -> Wayback CDX -> VB AI RSS match).
- WordPress `.article-content` / `.entry-content` + JSON-LD extraction with
  events/webinar/VB-Transform newsletter promo stripping.
- Cover localization (`wp-content/uploads`) -> `/images/venturebeat_<hash>.jpg`.
=============================================================================
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from .content_filters import (
    has_paywall_or_truncation_noise,
    is_editorial_noise_or_watermark,
    is_low_value_roundup_or_promo,
)
from .editorial_dom import (
    DATA_DIR,
    canonicalize_url,
    extract_structured_article,
    fetch_html_multi_tier,
    get_proxies,
    load_disk_cache,
    localize_cover_image,
    resolve_google_news_url,
    save_disk_cache,
)

_CACHE_FILE = os.path.join(DATA_DIR, "venturebeat_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    ".article-content",
    "[data-testid='article-content']",
    ".entry-content",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[-|–—]\s*VentureBeat\s*$",
    r"\s*\|\s*VB\s*$",
)

NOISE_PHRASES = (
    "join us at vb transform",
    "events.venturebeat.com",
    "sign up for venturebeat",
    "venturebeat's newsletters",
    "datadecisionmakers",
    "gamesbeat summit",
    "watch the full webinar",
    "register for free",
    "all rights reserved",
    "advertisement",
)


def is_venturebeat_url(url: str) -> bool:
    """Return True if URL belongs to `venturebeat.com`."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return host == "venturebeat.com" or host.endswith(".venturebeat.com")


def crawl_venturebeat(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated VentureBeat crawler returning normalized article fields and local cover."""
    target_url = (url or "").strip()
    proxies = get_proxies() if html_text is None else None
    if target_url and "news.google.com" in target_url.lower():
        decoded = resolve_google_news_url(target_url, proxies=proxies)
        if decoded and is_venturebeat_url(decoded):
            target_url = decoded

    result: Dict[str, Any] = {
        "url": target_url or url,
        "source": "VentureBeat",
        "domain": "venturebeat.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "VentureBeat",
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

    if not target_url or not is_venturebeat_url(target_url):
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
        raw_html, tier = fetch_html_multi_tier(target_url, proxies=proxies)
    if not raw_html:
        return result

    extracted = extract_structured_article(
        html_text=raw_html,
        url=target_url,
        source_name="VentureBeat",
        domain="venturebeat.com",
        body_selectors=BODY_SELECTORS,
        title_suffix_patterns=TITLE_SUFFIXES,
        extra_noise_phrases=NOISE_PHRASES,
        decompose_selectors=(".vb-newsletter-box", ".boilerplate-after-post", ".tags-links", ".AuthorBio"),
        stop_phrases=("vb transform", "most popular", "related stories", "latest from venturebeat", "welcome to the venturebeat community", "our guest posting program"),
        bad_image_tokens=("vb-logo", "venturebeat-logo", "avatar"),
    )

    if localize_cover and html_text is None and extracted.get("cover_image"):
        loc = localize_cover_image(extracted["cover_image"], "venturebeat", proxies=proxies, referer=target_url)
        extracted["cover_image"] = loc
        extracted["image_url"] = loc

    if not extracted.get("title") and title:
        extracted["title"] = re.sub(r"\s*[-|]\s*VentureBeat\s*$", "", title, flags=re.I).strip()

    extracted["extraction_tier"] = tier
    if is_low_value_roundup_or_promo(
        title=str(extracted.get("title") or title or ""),
        url=target_url,
        body="\n\n".join(str(p) for p in (extracted.get("paragraphs") or [])),
    ):
        extracted["is_substantive"] = False
        extracted["paragraphs"] = []
        extracted["paras_count"] = 0
        extracted["full_text"] = ""
        extracted["article_content"] = ""
        extracted["article_content_en"] = ""
        extracted["status"] = "filtered_pr"
        return extracted
    if use_cache and html_text is None and extracted.get("is_substantive"):
        _MEM_CACHE[cache_key] = dict(extracted)
        save_disk_cache(_CACHE_FILE, _MEM_CACHE)
    return extracted
