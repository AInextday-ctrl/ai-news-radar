#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
POLITICO Dedicated Crawler (`politico.com`, `politico.eu`)
=============================================================================
Isolated crawler for POLITICO AI policy, antitrust & government coverage:
- Parses `.story-text`, `.article__content`, `.story-main-content`, `<article>`.
- Extracts bidirectional `og:image`, `twitter:image`, JSON-LD `ImageObject`,
  and `.fig-graphic img` hero photos, localizing to `/images/politico_<hash>.jpg`.
- Strips POLITICO Playbook / Pro signup & subscription promos.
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

_CACHE_FILE = os.path.join(DATA_DIR, "politico_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    ".story-text",
    ".article__content",
    ".story-main-content",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[-|–—]\s*POLITICO(?:\s+Europe)?\s*$",
)

NOISE_PHRASES = (
    "sign up for politico",
    "politico pro",
    "subscribe to politico",
    "playbook newsletter",
    "most read",
    "by continuing you agree",
    "got a confidential news tip?",
    "story continued below",
)


def is_politico_url(url: str) -> bool:
    """Return True if URL belongs to `politico.com` or `politico.eu`."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return (
        host == "politico.com"
        or host.endswith(".politico.com")
        or host == "politico.eu"
        or host.endswith(".politico.eu")
    )


def crawl_politico(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated POLITICO crawler returning cleaned article body and localized cover."""
    result: Dict[str, Any] = {
        "url": url,
        "source": "Politico",
        "domain": "politico.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "Politico",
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
    if not url or not is_politico_url(url):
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
        source_name="Politico",
        domain=urlparse(url).netloc.lower() or "politico.com",
        body_selectors=BODY_SELECTORS,
        title_suffix_patterns=TITLE_SUFFIXES,
        extra_noise_phrases=NOISE_PHRASES,
        decompose_selectors=(".story-interrupt", ".ad", ".fig-graphic__credit", ".social-share", ".story-section-tag"),
        stop_phrases=("most read", "politico pro", "sign up for politico"),
        bad_image_tokens=("politico-logo", "avatar"),
    )

    if localize_cover and html_text is None and extracted.get("cover_image"):
        loc = localize_cover_image(extracted["cover_image"], "politico", proxies=proxies, referer=url)
        extracted["cover_image"] = loc
        extracted["image_url"] = loc

    if not extracted.get("title") and title:
        extracted["title"] = re.sub(r"\s*[-|]\s*POLITICO\s*$", "", title, flags=re.I).strip()

    extracted["extraction_tier"] = tier
    if use_cache and html_text is None and extracted.get("is_substantive"):
        _MEM_CACHE[cache_key] = dict(extracted)
        save_disk_cache(_CACHE_FILE, _MEM_CACHE)
    return extracted
