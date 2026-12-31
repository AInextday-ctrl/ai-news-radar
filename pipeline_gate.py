#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single Source of Truth Admission Gate (`pipeline_gate.py`)
==========================================================
Fail-closed admission & sanitization gate shared by AI News (`main.py`),
Finance Desk (`scripts/finance_news_pipeline.py`), and Telegram sync
(`scripts/telegram_sync.py`) so bad articles, paywall screens, mismatched
Tier-2 bodies, promo tweets, and brand mistranslations are stopped BEFORE
entering master stores, disk caches, or D1.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Set, Tuple

from crawlers.content_filters import (
    canonicalize_news_url,
    clean_techmeme_title,
    detect_low_value_or_promo_tweet,
    detect_low_value_roundup_or_promo,
    is_ad_or_promo_image,
    is_article_relevant_to_title,
    is_blocked_syndication_target,
    is_news_ai_relevant,
    is_reversed_antiscrape_text,
    scrub_poisoned_news_item,
)

_NORM_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def normalize_headline_key(title: str) -> str:
    """Normalized alphanumeric headline key for cross-source/GNews redirect dedup."""
    return _NORM_NON_ALNUM_RE.sub(" ", str(title or "").lower()).strip()


def admit_item(
    item: Dict[str, Any],
    track: str = "ai",
    *,
    category: Optional[str] = None,
    check_relevance: bool = True,
    is_vip_tweet: Optional[bool] = None,
    scrub_in_place: bool = True,
    seen_norm_titles: Optional[Set[str]] = None,
) -> Tuple[bool, str]:
    """
    Validate and optionally scrub a single news/finance/celebrity item before
    admission into stores, feeds, or Telegram D1.

    Returns (allowed: bool, reason: str). When `allowed` is False, `reason`
    names the exact gate that rejected the item.
    """
    if not isinstance(item, dict) or not item:
        return False, "invalid_item"

    cat = str(category or item.get("category") or ("finance" if track == "finance" else "news")).strip().lower()
    if item.get("is_filtered_out"):
        return False, "pre_filtered_out"

    title_en = str(item.get("title_en") or item.get("title") or "").strip()
    title_zh = str(item.get("title_zh") or "").strip()
    url = str(item.get("url") or "").strip()
    source = str(item.get("source") or "").strip()
    summary_en = str(item.get("summary_en") or item.get("summary") or "").strip()

    if cat == "celebrity":
        if not (title_en or title_zh or str(item.get("full_text_en") or "").strip() or str(item.get("full_text_zh") or "").strip()):
            return False, "empty_tweet"
    elif not title_en and not title_zh:
        return False, "empty_title"

    # 1. URL canonicalization (preserves Bloomberg tokens & HN item?id=)
    if url and url.startswith(("http://", "https://")) and scrub_in_place:
        cu = canonicalize_news_url(url)
        if cu and "bloomberg.com" not in url.lower():
            url = cu
            item["url"] = cu

    # 2. Scrub poisoned body/footer/image/video fields first when requested
    if scrub_in_place and cat in ("news", "finance"):
        scrub_poisoned_news_item(item)
        # Re-read cleaned title/summary
        title_en = str(item.get("title_en") or item.get("title") or "").strip()
        summary_en = str(item.get("summary_en") or item.get("summary") or "").strip()
        if title_en:
            ct = clean_techmeme_title(title_en)
            if ct and ct != title_en:
                item["title"] = ct
                if item.get("title_en"):
                    item["title_en"] = ct
                title_en = ct

    # 3. Celebrity / X tweets gate
    if cat == "celebrity":
        flagged, reason = detect_low_value_or_promo_tweet(
            item,
            is_vip=is_vip_tweet,
            require_substantive_ai=(False if is_vip_tweet else check_relevance),
        )
        if flagged:
            return False, f"tweet:{reason}"
        return True, "ok"

    # 4. Editorial news & finance gates
    if cat in ("news", "finance"):
        if is_blocked_syndication_target(url, source):
            return False, f"blocked_domain:{source or url[:48]}"

        paras = item.get("paragraphs") if isinstance(item.get("paragraphs"), list) else []
        body_en = str(item.get("article_content_en") or item.get("article_content") or "").strip()
        if not body_en and paras:
            body_en = "\n\n".join(str(p or "") for p in paras)

        # Reject reversed anti-scrape garbage if still present after scrub
        if body_en and is_reversed_antiscrape_text(body_en):
            return False, "reversed_antiscrape_body"

        flagged, reason = detect_low_value_roundup_or_promo(
            title=title_en or title_zh,
            url=url,
            body=body_en,
            summary=summary_en,
        )
        if flagged:
            return False, f"roundup_or_promo:{reason}"

        # Track relevance check (AI news): do not let a poisoned/cross-article summary forge AI relevance
        if track == "ai" and cat == "news" and check_relevance:
            _sum_for_ai = summary_en
            if _sum_for_ai and title_en and not is_article_relevant_to_title(title_en, [_sum_for_ai], min_ratio=0.12, min_shared=1):
                _sum_for_ai = ""
            if not is_news_ai_relevant(title=title_en, summary=_sum_for_ai, url=url, source=source):
                return False, "non_ai_topic"

        # Pure-body semantic relevance check (catches cross-article / NBC homepage mismatches)
        if title_en and len(paras) >= 2 and not is_article_relevant_to_title(title_en, paras, min_ratio=0.30, min_shared=2):
            return False, "body_title_mismatch"

        # Strip ad/logo/placeholder cover URLs in place
        if scrub_in_place:
            for imgk in ("cover_image", "image_url"):
                iv = str(item.get(imgk) or "").strip()
                if iv and not iv.endswith("/images/og-default.jpg") and (
                    "opengraph.githubassets.com" in iv.lower() or is_ad_or_promo_image(iv)
                ):
                    item[imgk] = None

        # Optional cross-source normalized headline dedup (catches GNews redirect duplicates)
        if seen_norm_titles is not None and title_en:
            nk = normalize_headline_key(title_en)
            if len(nk) >= 35:
                if nk in seen_norm_titles:
                    return False, "dup_normalized_title"
                seen_norm_titles.add(nk)

    return True, "ok"
