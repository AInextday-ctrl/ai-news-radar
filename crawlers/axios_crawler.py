#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
Axios Dedicated Crawler (`axios.com`)
=============================================================================
Isolated crawler for Axios tech & AI briefings:
- Extracts structured DOM (`[data-testid="story-body"]` / `StoryText`) and
  decodes Next.js `__NEXT_DATA__` story blocks when server HTML is dehydrated.
- Preserves Axios bullet clarity ("Why it matters", "Zoom in", "The big picture")
  while stripping newsletter signup CTAs & share bars.
- Localizes cover imagery -> `/images/axios_<hash>.jpg`.
=============================================================================
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional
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

_CACHE_FILE = os.path.join(DATA_DIR, "axios_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    "[data-testid='story-body']",
    "div[class*='StoryText']",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[-|–—]\s*Axios\s*$",
)

NOISE_PHRASES = (
    "subscribe to axios",
    "get axios",
    "go deeper",
    "axios pro",
    "get more from axios",
    "sign up for",
    "illustration:",
    "all rights reserved",
)


def is_axios_url(url: str) -> bool:
    """Return True if URL belongs to `axios.com`."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return host == "axios.com" or host.endswith(".axios.com")


def _extract_next_data_blocks(html_text: str) -> List[str]:
    """Pull paragraph text blocks embedded inside Axios Next.js `__NEXT_DATA__`."""
    m = re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', html_text, re.I | re.S)
    if not m:
        return []
    try:
        payload = json.loads(m.group(1))
    except Exception:
        return []

    collected: List[str] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") in ("paragraph", "text") and isinstance(node.get("text"), str):
                collected.append(node["text"])
            elif isinstance(node.get("blocks"), list):
                for b in node["blocks"]:
                    _walk(b)
            else:
                for v in node.values():
                    if isinstance(v, (dict, list)):
                        _walk(v)
        elif isinstance(node, list):
            for it in node:
                _walk(it)

    _walk(payload)
    return collected


def crawl_axios(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated Axios crawler returning cleaned article fields and local cover."""
    result: Dict[str, Any] = {
        "url": url,
        "source": "Axios",
        "domain": "axios.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "Axios",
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
    if not url or not is_axios_url(url):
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

    extra_paras = _extract_next_data_blocks(raw_html)
    extracted = extract_structured_article(
        html_text=raw_html,
        url=url,
        source_name="Axios",
        domain="axios.com",
        body_selectors=BODY_SELECTORS,
        title_suffix_patterns=TITLE_SUFFIXES,
        extra_noise_phrases=NOISE_PHRASES,
        decompose_selectors=("[data-cy='newsletter-signup']", "[class*='Newsletter']", "[class*='Share']"),
        stop_phrases=("go deeper", "get axios newsletters", "subscribe to axios", "what to read next", "explore axios newsletters", "sms (opens in new window)", "about axios", "advertise with us"),
        bad_image_tokens=("axios-logo", "avatar"),
        extra_paragraphs=extra_paras,
    )

    if localize_cover and html_text is None and extracted.get("cover_image"):
        loc = localize_cover_image(extracted["cover_image"], "axios", proxies=proxies, referer=url)
        extracted["cover_image"] = loc
        extracted["image_url"] = loc

    if not extracted.get("title") and title:
        extracted["title"] = re.sub(r"\s*[-|]\s*Axios\s*$", "", title, flags=re.I).strip()

    extracted["extraction_tier"] = tier
    if use_cache and html_text is None and extracted.get("is_substantive"):
        _MEM_CACHE[cache_key] = dict(extracted)
        save_disk_cache(_CACHE_FILE, _MEM_CACHE)
    return extracted
