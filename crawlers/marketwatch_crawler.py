#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
MarketWatch Dedicated Crawler (`marketwatch.com`)
=============================================================================
Isolated crawler for MarketWatch (Dow Jones) real-time US macro data (CPI,
jobs, FOMC), Treasury yields, Wall Street market pulse, and corporate filings:
- Tier 1: Direct `curl_cffi` multi-impersonate HTML + DOM (`.article__body`,
  `#js-article__body`, `[itemprop="articleBody"]`) + JSON-LD extraction.
- Tier 2: Wayback Machine CDX recovery when DataDome returns 401/403.
- Tier 3: Strict >=35% entity-verified syndication corroboration across open
  Dow Jones/Yahoo Finance/MSN/Morningstar syndication partners.
- Strips Dow Jones ticker arrows, personal-finance advice noise, and promo tails.
=============================================================================
"""

from __future__ import annotations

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

_CACHE_FILE = os.path.join(DATA_DIR, "marketwatch_cache.json")
_MEM_CACHE: Dict[str, Dict[str, Any]] = {}

BODY_SELECTORS = (
    ".article__body",
    "#js-article__body",
    "[itemprop='articleBody']",
    ".article-body",
    "article",
    "main",
)

TITLE_SUFFIXES = (
    r"\s*[-|–—]\s*MarketWatch\s*$",
    r"^\s*(?:Market\s+Extra|Need\s+to\s+Know|The\s+Ratings\s+Game)\s*[:|]\s*",
)

NOISE_PHRASES = (
    "subscribe to marketwatch",
    "already a subscriber?",
    "read next:",
    "don't miss:",
    "write to ",
    "copyright ©",
    "dow jones & company",
    "this copy is for your personal, non-commercial use only",
    "an error has occurred, please try again later",
    "sign up for our newsletters",
)

STRIP_PATTERNS = (
    r"\s*[A-Z]{1,5}\s*[+-]?\d+(?:\.\d+)?%\s*(?:increase|decrease);\s*(?:up|down)\s+pointing\s+triangle",
    r"\bWrite\s+to\s+[^.\n]+?@marketwatch\.com\.?",
)

BAD_IMAGE_TOKENS = (
    "marketwatch-logo",
    "mw-logo",
    "dowjones-logo",
    "e-paper",
    "static-content",
    "avatar",
    "headshot",
    "author-profile",
)


def is_marketwatch_url(url: str) -> bool:
    """Return True if URL belongs to MarketWatch (`marketwatch.com`)."""
    if not url or not isinstance(url, str):
        return False
    host = (urlparse(url).netloc or "").lower()
    return host == "marketwatch.com" or host.endswith(".marketwatch.com")


def crawl_marketwatch(
    url: str,
    title: Optional[str] = None,
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Isolated MarketWatch crawler with Dow Jones cleaning and multi-tier penetration."""
    result: Dict[str, Any] = {
        "url": url,
        "source": "MarketWatch",
        "domain": "marketwatch.com",
        "title": (title or "").strip(),
        "summary": "",
        "author": "MarketWatch",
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
    if not is_marketwatch_url(target_url):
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
        extracted = extract_structured_article(
            html_text=raw_html,
            url=target_url,
            source_name="MarketWatch",
            domain="marketwatch.com",
            body_selectors=BODY_SELECTORS,
            title_suffix_patterns=TITLE_SUFFIXES,
            extra_noise_phrases=NOISE_PHRASES,
            extra_strip_patterns=STRIP_PATTERNS,
            decompose_selectors=(
                ".paywall",
                ".dj-paywall",
                ".article__inset",
                ".newsletter-signup",
                ".most-popular",
                ".related-stories",
                ".element--list",
                "[data-testid='related-stories']",
                "[data-module='MostPopular']",
                "aside",
            ),
            stop_phrases=("write to ", "copyright ©", "read next:", "see also:"),
            bad_image_tokens=BAD_IMAGE_TOKENS,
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
            source_domain="marketwatch.com",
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
                "mw",
                proxies=proxies,
                referer=target_url,
                strict_local=True,
            )
            extracted["cover_image"] = loc
            extracted["image_url"] = loc
        if extracted.get("inline_images"):
            extracted["inline_images"] = localize_inline_images(
                extracted["inline_images"],
                "mw",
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
