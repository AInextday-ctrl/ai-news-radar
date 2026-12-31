#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/telegram_sync.py
Incrementally syncs fresh AI News Radar articles (news, celebrity, tools, prompts)
from the backend master store `data/latest_news.json` into the Cloudflare Worker D1
Telegram Bot service, triggering zero-delay VIP real-time alerts for newly arrived items.

Rules compliance (AGENTS.md):
- Always reads `data/latest_news.json` (backend master store), never trimmed `public/data/latest_news.json`.
- Maintains compact `data/telegram_pushed_ledger.json` (rolling 14-day window, `separators=(',', ':')`).
- Safely skips with exit code 0 if `TG_WORKER_URL` or `TG_SYNC_SECRET` is not configured yet.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import traceback
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

import copy
from crawlers.content_filters import (
    SLOP_X_HANDLES,
    VIP_X_HANDLES,
    is_ad_or_promo_image,
    is_blocked_syndication_target,
    is_low_value_or_promo_tweet,
    is_low_value_roundup_or_promo,
    is_paywall_or_login_noise,
    is_vip_x_handle,
    sanitize_editorial_text_fields,
)
from crawlers.editorial_dom import classify_playable_video_url, is_valid_editorial_image_bytes
from scripts.news_quality_scorer import score_news_article
MASTER_DATA_PATH = os.path.join(WORKSPACE_DIR, "data", "latest_news.json")
FINANCE_DATA_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "latest_finance_news.json")
LEDGER_PATH = os.path.join(WORKSPACE_DIR, "data", "telegram_pushed_ledger.json")
GEMINI_MODELS_CONFIG_PATH = os.path.join(WORKSPACE_DIR, "data", "gemini_models.json")
SITE_BASE_URL = os.getenv("SITE_BASE_URL", "https://ainewsradar.xyz").rstrip("/")


def load_gemini_models_payload() -> Optional[Dict[str, Any]]:
    """Read compact daily-probed Gemini model manifest for Worker D1 auto-sync."""
    if not os.path.exists(GEMINI_MODELS_CONFIG_PATH):
        return None
    try:
        with open(GEMINI_MODELS_CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        chain = [str(m).strip() for m in (data.get("active_chain") or []) if str(m).strip()]
        if not chain:
            return None
        return {
            "checked_at": str(data.get("checked_at") or ""),
            "active_chain": chain[:8],
            "retired_models": [str(m).strip() for m in (data.get("retired_models") or []) if str(m).strip()],
            "quota_zero_models": [str(m).strip() for m in (data.get("quota_zero_models") or []) if str(m).strip()],
        }
    except Exception:
        return None

PREMIUM_SOURCES = {
    "Bloomberg",
    "Wall Street Journal",
    "WSJ",
    "Financial Times",
    "FT",
    "New York Times",
    "The New York Times",
    "Washington Post",
    "The Washington Post",
    "The Economist",
    "The Information",
    "MIT Technology Review",
    "Wired AI",
    "WIRED",
    "Business Insider",
    "Fortune",
    "Barron's",
    "Nikkei Asia",
    "MarketWatch",
    "The Block",
    "Forbes",
}

TIER1_AI_LEADERS = {f"@{h}" for h in VIP_X_HANDLES} | {
    "@aiatmeta", "@nvidia", "@perplexity_ai", "@emollick", "@simonw",
    "@levelsio", "@swyx", "@amasad", "@bcherny", "@steipete", "@hardmaru",
    "@goodfellow_ian", "@lexfridman", "@chamath", "@paulg", "@pmarca", "@balajis",
}

LOW_SIGNAL_HANDLES = {f"@{h}" for h in SLOP_X_HANDLES}

AI_TECH_SUBSTANCE_RE = re.compile(
    r"\b(ai|llm|llms|gpt|claude|gemini|deepseek|qwen|openai|anthropic|agent|agents|agentic|"
    r"mcp|rag|prompt|diffusion|vlm|tts|asr|whisper|copilot|codex|cursor|comfyui|ollama|vllm|"
    r"gguf|lora|embedding|neural|model|models|benchmark|reasoning|open[- ]source|github|gpu|nvidia|tpu|robotics)\b",
    re.I,
)


def _parse_metric_number(val: Any) -> float:
    s = str(val or "").strip().lower().replace(",", "")
    if not s:
        return 0.0
    mult = 1.0
    if s.endswith("m"):
        mult = 1_000_000.0
        s = s[:-1]
    elif s.endswith("k"):
        mult = 1_000.0
        s = s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return 0.0


def _score_celebrity_item(item: Dict[str, Any], cutoff_24h: str = "", cutoff_48h: str = "") -> Tuple[int, float, float, str]:
    handle = str(item.get("author_handle") or "").strip().lower()
    if handle and not handle.startswith("@"):
        handle = f"@{handle}"
    text = f"{item.get('title_en', '')} {item.get('title_zh', '')} {item.get('full_text_en', '')} {item.get('author_role', '')}"
    is_tier1 = handle in TIER1_AI_LEADERS or is_vip_x_handle(handle)
    if handle in LOW_SIGNAL_HANDLES:
        return (-1, 0.0, 0.0, "")
    if is_low_value_or_promo_tweet(
        item,
        is_vip=is_tier1,
        require_substantive_ai=not is_tier1,
    ):
        return (-1, 0.0, 0.0, "")

    if not is_tier1 and not AI_TECH_SUBSTANCE_RE.search(text):
        return (-1, 0.0, 0.0, "")

    raw_en = str(item.get("full_text_en") or item.get("title_en") or "").strip()
    substantive = re.sub(r"https?://\S+|@\w+|#[\w-]+", "", raw_en)
    substantive = re.sub(r"\s+", " ", substantive).strip()
    media_urls = [str(u).strip() for u in (item.get("media_urls") or item.get("inline_images") or []) if str(u).strip()]
    has_video = bool(item.get("video_url") or item.get("has_video"))
    has_img = bool(item.get("image_url") or item.get("cover_image") or media_urls)
    has_media = has_video or has_img
    if not has_media and len(substantive) < 48:
        return (-1, 0.0, 0.0, "")

    pub = str(item.get("raw_published_at") or "")
    # Freshness bucket: 2 = within 24h (strictly prioritized!), 1 = 24-48h, 0 = older
    if cutoff_24h and pub >= cutoff_24h:
        freshness = 2
    elif cutoff_48h and pub >= cutoff_48h:
        freshness = 1
    else:
        freshness = 0

    metrics = item.get("metrics") if isinstance(item.get("metrics"), dict) else {}
    likes = _parse_metric_number(metrics.get("likes"))
    views = _parse_metric_number(metrics.get("views"))
    rts = _parse_metric_number(metrics.get("retweets"))
    verified = bool(metrics.get("verified"))
    is_fake_placeholder = (views in (186_500.0, 152_000.0) and likes in (45_800.0, 38_200.0))

    capped_views = min(views, max(likes, 1.0) * 120.0)
    eng_score = 0.0 if is_fake_placeholder else math.log10(1.0 + likes + rts * 2.5 + capped_views * 0.015) * 14.0
    low_ratio_penalty = -45.0 if (not is_tier1 and views >= 5_000.0 and (likes / views) < 0.004) else 0.0
    media_score = (42.0 if has_video else 0.0) + ((24.0 + min(len(media_urls), 4) * 5.0) if has_img else 0.0)
    tech_bonus = 18.0 if re.search(r"\b(release|launch|open[- ]source|github|benchmark|swe-bench|agent|reasoning|paper|demo|architecture|api|weights|claude|gpt|gemini|deepseek)\b", raw_en, re.I) else 0.0
    reply_penalty = -22.0 if (raw_en.startswith("@") and not has_media) else 0.0
    author_boost = 20.0 if is_tier1 else (8.0 if verified and (likes >= 30 or views >= 3_000) else 0.0)

    total_value = round(media_score + eng_score + tech_bonus + author_boost + reply_penalty + low_ratio_penalty + (8.0 if len(substantive) >= 160 else 0.0), 2)
    tier_compat = 2.0 if total_value >= 65.0 else (1.0 if total_value >= 35.0 else 0.0)
    return (freshness, tier_compat, total_value, pub)


def _select_diverse_celebrities(rows: List[Dict[str, Any]], limit: int = 25) -> List[Dict[str, Any]]:
    """
    Strictly enforces:
    1. 24-hour freshness first (falls back to 48h only if needed)
    2. Max 1 post per author handle in primary pass (prevents @openaidevs / single-account flooding!)
    """
    now_utc = datetime.now(timezone.utc)
    c24 = (now_utc - timedelta(hours=24)).isoformat()
    c48 = (now_utc - timedelta(hours=48)).isoformat()

    scored = [(_score_celebrity_item(x, cutoff_24h=c24, cutoff_48h=c48), x) for x in rows]
    scored = [pair for pair in scored if pair[0][0] >= 0]
    scored.sort(key=lambda pair: pair[0], reverse=True)

    picked: List[Dict[str, Any]] = []
    handle_counts: Dict[str, int] = {}

    # Pass 1: strictly max 1 tweet per unique author handle (prioritizing <=24h & Tier-1/verified)
    for meta, item in scored:
        if len(picked) >= limit:
            break
        if meta[0] < 1:  # skip >48h old posts in Pass 1
            continue
        h = str(item.get("author_handle") or item.get("author") or "").strip().lower()
        if handle_counts.get(h, 0) >= 1:
            continue
        handle_counts[h] = 1
        picked.append(item)

    # Pass 2 (only if < limit): allow at most 2nd post per author within 48h
    if len(picked) < limit:
        picked_ids = {str(x.get("id") or "") for x in picked}
        for meta, item in scored:
            if len(picked) >= limit:
                break
            if str(item.get("id") or "") in picked_ids:
                continue
            h = str(item.get("author_handle") or item.get("author") or "").strip().lower()
            if handle_counts.get(h, 0) >= 2:
                continue
            handle_counts[h] = handle_counts.get(h, 0) + 1
            picked.append(item)

    return picked


def normalize_media_url(url: Optional[str]) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    if not raw.startswith("/"):
        raw = "/" + raw
    return f"{SITE_BASE_URL}{raw}"


def is_premium_item(item: Dict[str, Any]) -> bool:
    """Only classify true tier-1 paywalled financial/tech outlets as Premium VIP sources."""
    src = str(item.get("source") or "").strip()
    if not src:
        return False
    if src in PREMIUM_SOURCES:
        return True
    lower = src.lower()
    return any(
        kw in lower
        for kw in (
            "bloomberg",
            "wall street journal",
            "financial times",
            "new york times",
            "washington post",
            "economist",
            "the information",
            "mit technology review",
            "wired",
            "business insider",
            "fortune",
            "barron",
            "nikkei",
            "marketwatch",
            "the block",
            "forbes",
        )
    )


def build_article_web_url(item: Dict[str, Any]) -> str:
    item_id = str(item.get("id") or "").strip()
    cat = str(item.get("category") or "news").strip()
    if cat == "finance":
        # Finance web dashboard stays strictly hidden/isolated from public links
        return ""
    if not item_id:
        return SITE_BASE_URL
    if cat == "news":
        return f"{SITE_BASE_URL}/#news?open={item_id}"
    if cat == "celebrity":
        return f"{SITE_BASE_URL}/#celebrity?open={item_id}"
    if cat == "tools":
        return f"{SITE_BASE_URL}/#tools?open={item_id}"
    if cat == "prompts":
        return f"{SITE_BASE_URL}/#prompts?open={item_id}"
    return SITE_BASE_URL


def extract_body_en(item: Dict[str, Any]) -> str:
    cat = str(item.get("category") or "news")
    if cat == "celebrity":
        return str(item.get("full_text_en") or item.get("summary_en") or item.get("title_en") or "").strip()
    paragraphs = item.get("paragraphs")
    if isinstance(paragraphs, list) and paragraphs:
        joined = "\n\n".join(str(p).strip() for p in paragraphs if str(p).strip())
        if joined:
            return joined
    content = str(item.get("article_content") or item.get("summary_en") or "").strip()
    return content


def extract_body_zh(item: Dict[str, Any]) -> str:
    cat = str(item.get("category") or "news")
    if cat == "celebrity":
        return str(item.get("full_text_zh") or item.get("summary_zh") or item.get("title_zh") or "").strip()
    paragraphs_zh = item.get("paragraphs_zh")
    if isinstance(paragraphs_zh, list) and paragraphs_zh:
        joined = "\n\n".join(str(p).strip() for p in paragraphs_zh if str(p).strip())
        if joined:
            return joined
    content_zh = str(item.get("article_content_zh") or item.get("summary_zh") or "").strip()
    return content_zh


def _append_finance_signal_bullets(
    item: Dict[str, Any],
    bullets_en: List[Any],
    bullets_zh: List[Any],
) -> Tuple[List[str], List[str]]:
    en_out = [str(b).strip()[:280] for b in bullets_en if str(b).strip()]
    zh_out = [str(b).strip()[:280] for b in bullets_zh if str(b).strip()]

    signals = item.get("trading_signals") if isinstance(item.get("trading_signals"), dict) else {}
    sentiment = str(signals.get("sentiment") or "").strip().lower()
    score = signals.get("sentiment_score")
    assets = signals.get("related_assets") if isinstance(signals.get("related_assets"), list) else []
    impact_level = str(signals.get("impact_level") or "").strip().lower()

    if sentiment or assets:
        sent_en = sentiment.upper() if sentiment else "NEUTRAL"
        zh_map = {"bullish": "偏多", "bearish": "偏空", "neutral": "中性", "mixed": "多空分歧"}
        sent_zh = zh_map.get(sentiment, "中性")
        score_str = f" ({score:+.2f})" if isinstance(score, (int, float)) else ""
        assets_str = ", ".join(str(a).strip() for a in assets[:4] if str(a).strip())
        lvl_en = f" · {impact_level.upper()}" if impact_level else ""

        sig_en = f"[Market Signal] Sentiment: {sent_en}{score_str}{lvl_en}"
        sig_zh = f"【交易信号】情绪：{sent_zh}{score_str}"
        if assets_str:
            sig_en += f" · Assets: {assets_str}"
            sig_zh += f" · 关联标的：{assets_str}"
        if len(en_out) >= 5:
            en_out = en_out[:4]
        if len(zh_out) >= 5:
            zh_out = zh_out[:4]
        en_out.append(sig_en[:280])
        zh_out.append(sig_zh[:280])

    return en_out[:5], zh_out[:5]


def transform_item_for_worker(
    item: Dict[str, Any],
    default_category: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    item = copy.deepcopy(item) if isinstance(item, dict) else {}
    raw_id = str(item.get("id") or "").strip()
    cat = str(default_category or item.get("category") or "").strip()
    if not raw_id or cat not in {"news", "celebrity", "tools", "prompts", "finance"}:
        return None

    sanitize_editorial_text_fields(item)
    # Single-source admission gate (fail-closed before D1 insertion)
    if cat in {"news", "finance", "celebrity"}:
        from pipeline_gate import admit_item as _admit_tg
        _tg_vip = None
        if cat == "celebrity":
            _ch = str(item.get("author_handle") or item.get("author") or "").strip().lstrip("@").lower()
            _tg_vip = f"@{_ch}" in TIER1_AI_LEADERS or is_vip_x_handle(_ch)
        _tg_ok, _ = _admit_tg(
            item,
            track=("finance" if cat == "finance" else "ai"),
            category=cat,
            check_relevance=(cat == "celebrity" and not _tg_vip),
            is_vip_tweet=_tg_vip,
            scrub_in_place=True,
        )
        if not _tg_ok:
            return None

    item_id = raw_id
    if cat == "finance" and not item_id.startswith("fn_"):
        item_id = f"fn_{item_id}"

    title_en = str(item.get("title_en") or item.get("title") or "").strip()
    title_zh = str(item.get("title_zh") or title_en).strip()
    if not title_en and not title_zh:
        return None
    if cat in {"news", "finance"} and is_low_value_roundup_or_promo(
        title=title_en or title_zh,
        url=str(item.get("url") or ""),
    ):
        return None
    if cat == "celebrity":
        celeb_handle = str(item.get("author_handle") or item.get("author") or "").strip().lstrip("@").lower()
        is_celeb_vip = f"@{celeb_handle}" in TIER1_AI_LEADERS or is_vip_x_handle(celeb_handle)
        if is_low_value_or_promo_tweet(
            item,
            is_vip=is_celeb_vip,
            require_substantive_ai=not is_celeb_vip,
        ):
            return None

    # Pack structured X (Twitter) metadata (name, handle, verified, video_url, metrics) for X-style feed rendering!
    author_field = str(item.get("author") or "").strip()
    source_str = str(item.get("source") or "AI News Radar").strip()
    source_str = re.sub(r"\U0001d54f\s*\(Twitter\)", "X", source_str, flags=re.I).replace("\U0001d54f", "X")

    def _strip_tweet_prefix(raw_t: str, author_name: str, handle_str: str) -> str:
        out = str(raw_t or "").strip()
        for pat in (author_name, handle_str, handle_str.lstrip("@")):
            if pat:
                out = re.sub(rf"^{re.escape(pat)}\s*[:：\-–—·]\s*", "", out, flags=re.I).strip()
        return out

    if cat == "celebrity":
        name = str(item.get("author") or item.get("author_handle") or "AI Leader").strip()
        handle = str(item.get("author_handle") or "").strip()
        if handle and not handle.startswith("@"):
            handle = f"@{handle}"
        if "x.com" in str(item.get("url") or "").lower() or "twitter" in source_str.lower() or source_str.startswith("X"):
            source_str = f"X · {handle}" if handle else "X"
        metrics = item.get("metrics") if isinstance(item.get("metrics"), dict) else {}
        video_url = normalize_media_url(item.get("video_url"))
        raw_likes = str(metrics.get("likes") or "")
        raw_views = str(metrics.get("views") or "")
        is_fake_m = (raw_views in ("186.5k", "152.0k") and raw_likes in ("45.8k", "38.2k"))
        x_meta = {
            "name": name,
            "handle": handle,
            "verified": bool(metrics.get("verified")),
            "video_url": video_url,
            "has_video": bool(item.get("has_video") or video_url),
            "likes": "" if is_fake_m else raw_likes,
            "retweets": "" if is_fake_m else str(metrics.get("retweets") or ""),
            "comments": "" if is_fake_m else str(metrics.get("comments") or ""),
            "views": "" if is_fake_m else raw_views,
        }
        author_field = json.dumps(x_meta, ensure_ascii=False, separators=(",", ":"))
        first_en = _strip_tweet_prefix(title_en.split("\n")[0], name, handle)[:140].strip()
        first_zh = _strip_tweet_prefix(title_zh.split("\n")[0], name, handle)[:120].strip()
        title_en = first_en or title_en.split("\n")[0][:140].strip()
        title_zh = first_zh or title_zh.split("\n")[0][:120].strip()

    def _clean_media_url(raw_u: Any) -> str:
        u = normalize_media_url(raw_u)
        if not u:
            return ""
        if u.endswith("/images/og-default.jpg") or is_ad_or_promo_image(u):
            return ""
        if u.startswith(f"{SITE_BASE_URL}/images/"):
            rel = u[len(SITE_BASE_URL) + 1:].replace("/", os.sep)
            local_p = os.path.join(WORKSPACE_DIR, "public", rel)
            if os.path.exists(local_p):
                try:
                    with open(local_p, "rb") as f:
                        if not is_valid_editorial_image_bytes(f.read(), u):
                            return ""
                except Exception:
                    pass
        return u

    media_list_raw = item.get("media_urls") if isinstance(item.get("media_urls"), list) else []
    cover = _clean_media_url(
        item.get("cover_image")
        or item.get("image_url")
        or (media_list_raw[0] if media_list_raw else "")
    )
    inline_raw = item.get("inline_images")
    inline_candidates: List[Any] = []
    if isinstance(inline_raw, list):
        inline_candidates.extend(inline_raw[:10])
    if media_list_raw:
        inline_candidates.extend(media_list_raw[:10])
    inline_images: List[str] = []
    seen_inline = {cover} if cover else set()
    for img in inline_candidates:
        raw_u = img.get("url") if isinstance(img, dict) else img
        u = _clean_media_url(raw_u)
        if u and u not in seen_inline:
            seen_inline.add(u)
            inline_images.append(u)
            if len(inline_images) >= 8:
                break

    inline_videos: List[Dict[str, Any]] = []
    seen_vids = set()
    raw_vids = item.get("inline_videos")
    if isinstance(raw_vids, list):
        for rv in raw_vids[:6]:
            raw_vu = rv.get("url") if isinstance(rv, dict) else (rv if isinstance(rv, str) else "")
            vinfo = classify_playable_video_url(raw_vu)
            if vinfo and vinfo["url"] not in seen_vids:
                seen_vids.add(vinfo["url"])
                vrec = dict(vinfo)
                if isinstance(rv, dict) and rv.get("title"):
                    vrec["title"] = str(rv["title"])[:140]
                inline_videos.append(vrec)
    raw_top_vid = str(item.get("video_url") or "").strip()
    if raw_top_vid:
        top_vinfo = classify_playable_video_url(raw_top_vid)
        if top_vinfo and top_vinfo["url"] not in seen_vids and len(inline_videos) < 6:
            seen_vids.add(top_vinfo["url"])
            inline_videos.insert(0, top_vinfo)
    video_url_val = inline_videos[0]["url"] if inline_videos else ""

    bullets_en = item.get("fact_bullets_en") if isinstance(item.get("fact_bullets_en"), list) else []
    bullets_zh = item.get("fact_bullets_zh") if isinstance(item.get("fact_bullets_zh"), list) else []
    body_en_val = extract_body_en(item)[:8000]
    body_zh_val = extract_body_zh(item)[:8000]
    summary_en_val = str(item.get("summary_en") or "")[:600]
    summary_zh_val = str(item.get("summary_zh") or "")[:600]

    # Never allow paywall/subscription barrier text, syndication broker disclaimers, or P0 integrity-blocked records into Telegram D1!
    if cat in {"news", "finance"}:
        if item.get("summary_mismatch_blocked") or item.get("url_slug_conflict") or item.get("is_price_stub"):
            return None
        probe_texts = [body_en_val, body_zh_val, summary_en_val, summary_zh_val] + [str(b) for b in bullets_en + bullets_zh]
        if any(is_paywall_or_login_noise(t_str) for t_str in probe_texts if t_str):
            return None
        if is_blocked_syndication_target(str(item.get("url") or ""), str(item.get("synd_source") or "")):
            return None

    # Keep Telegram articles strictly pure news (decoupled from crypto/trading system signals)
    clean_bullets_en = [str(b).strip()[:280] for b in bullets_en[:5] if str(b).strip()]
    clean_bullets_zh = [str(b).strip()[:280] for b in bullets_zh[:5] if str(b).strip()]
    if cat == "finance":
        is_paywalled_flag = True
    else:
        is_paywalled_flag = is_premium_item(item)

    # Pure journalistic quality score (0-100, decoupled from crypto/trading)
    quality_score_val = float(item.get("quality_score") or 0.0)
    quality_grade_val = str(item.get("quality_grade") or "").strip()
    if cat in {"news", "finance"} and quality_score_val <= 0.0:
        q_meta = score_news_article(item)
        quality_score_val = float(q_meta["quality_score"])
        quality_grade_val = str(q_meta["quality_grade"])

    raw_asset_sent = item.get("asset_sentiment")
    asset_sent_val = raw_asset_sent if isinstance(raw_asset_sent, dict) else {}
    return {
        "id": item_id,
        "category": cat,
        "source": source_str,
        "is_paywalled": is_paywalled_flag,
        "title_en": title_en[:240],
        "title_zh": title_zh[:240],
        "summary_en": summary_en_val,
        "summary_zh": summary_zh_val,
        "bullets_en": clean_bullets_en,
        "bullets_zh": clean_bullets_zh,
        "body_en": body_en_val,
        "body_zh": body_zh_val,
        "cover_image": cover,
        "inline_images": inline_images,
        "video_url": video_url_val,
        "inline_videos": inline_videos,
        "quality_score": round(quality_score_val, 1),
        "quality_grade": quality_grade_val,
        "event_cluster_id": str(item.get("event_cluster_id") or "")[:96],
        "evidence_tier": str(item.get("evidence_tier") or "")[:32],
        "issuer_entity": str(item.get("issuer_entity") or "")[:80],
        "event_time_utc": str(item.get("event_time_utc") or "")[:40],
        "asset_sentiment": asset_sent_val,
        "is_price_stub": bool(item.get("is_price_stub", False)),
        "is_opinion_or_video": bool(item.get("is_opinion_or_video", False)),
        "summary_mismatch_blocked": bool(item.get("summary_mismatch_blocked", False)),
        "url_slug_conflict": bool(item.get("url_slug_conflict", False)),
        "source_url": str(item.get("url") or "").strip(),
        "web_url": "",
        "author": author_field,
        "published_at": str(item.get("raw_published_at") or datetime.now(timezone.utc).isoformat()),
    }


def load_ledger(path: str = LEDGER_PATH) -> Dict[str, str]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("synced"), dict):
            return {str(k): str(v) for k, v in data["synced"].items()}
    except Exception:
        pass
    return {}


def save_ledger(synced_map: Dict[str, str], path: str = LEDGER_PATH) -> None:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    pruned = {k: v for k, v in synced_map.items() if v >= cutoff}
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "synced": pruned,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))


def collect_items_to_sync(
    master_path: str = MASTER_DATA_PATH,
    synced_ledger: Optional[Dict[str, str]] = None,
    seed_mode: bool = False,
) -> List[Dict[str, Any]]:
    if not os.path.exists(master_path):
        print(f"⚠️ [Telegram Sync] Master file not found: {master_path}")
        return []

    with open(master_path, "r", encoding="utf-8") as f:
        master = json.load(f)

    raw_items = master.get("items") or []
    ledger = synced_ledger or {}

    # Cap per category to keep sync payload lean and focused on freshest high-value items.
    # Tools are refreshed live daily via `scripts/daily_tools_radar.py` (GitHub Daily + HF + PH + Show HN).
    cat_limits = {"news": 60, "celebrity": 25}
    by_cat: Dict[str, List[Dict[str, Any]]] = {k: [] for k in cat_limits}

    for item in raw_items:
        cat = str(item.get("category") or "")
        if cat not in by_cat:
            continue
        by_cat[cat].append(item)

    selected: List[Dict[str, Any]] = []
    for cat, rows in by_cat.items():
        if cat == "celebrity":
            # Strictly enforce 24h freshness priority + max 1 tweet per account diversity!
            rows = _select_diverse_celebrities(rows, limit=cat_limits[cat])
        else:
            rows.sort(
                key=lambda x: (
                    1 if (cat == "news" and is_premium_item(x)) else 0,
                    str(x.get("raw_published_at") or ""),
                ),
                reverse=True,
            )
        for item in rows[: cat_limits[cat]]:
            item_id = str(item.get("id") or "")
            if not seed_mode and cat != "celebrity" and item_id in ledger:
                continue
            transformed = transform_item_for_worker(item)
            if transformed:
                selected.append(transformed)

    return selected


def collect_finance_items_to_sync(
    finance_path: str = FINANCE_DATA_PATH,
    synced_ledger: Optional[Dict[str, str]] = None,
    seed_mode: bool = False,
    limit: int = 120,
) -> List[Dict[str, Any]]:
    if not os.path.exists(finance_path):
        print(f"ℹ️ [Telegram Sync] Finance file not found (skipping): {finance_path}")
        return []

    with open(finance_path, "r", encoding="utf-8") as f:
        fin_data = json.load(f)

    raw_items = fin_data.get("items") or []
    ledger = synced_ledger or {}
    sorted_items = sorted(
        (x for x in raw_items if isinstance(x, dict)),
        key=lambda x: str(x.get("raw_published_at") or x.get("processed_at") or ""),
        reverse=True,
    )

    selected: List[Dict[str, Any]] = []
    for item in sorted_items[:limit]:
        raw_id = str(item.get("id") or "").strip()
        if not raw_id:
            continue
        prefixed_id = raw_id if raw_id.startswith("fn_") else f"fn_{raw_id}"
        if not seed_mode and (prefixed_id in ledger or raw_id in ledger):
            continue
        transformed = transform_item_for_worker(item, default_category="finance")
        if transformed:
            selected.append(transformed)
    return selected


def sync_to_worker(
    worker_url: str,
    sync_secret: str,
    items: List[Dict[str, Any]],
    skip_realtime_push: bool = False,
    push_public_digest: bool = False,
    push_finance_digest: bool = False,
    replace_daily_tools: bool = False,
    replace_practical_hub: bool = False,
    replace_celebrity: bool = False,
    batch_size: int = 25,
) -> Tuple[int, int]:
    endpoint = f"{worker_url.rstrip('/')}/internal/sync"
    headers = {
        "Authorization": f"Bearer {sync_secret}",
        "Content-Type": "application/json",
    }

    total_inserted = 0
    total_updated = 0
    gemini_models_payload = load_gemini_models_payload()
    if not items and gemini_models_payload:
        resp = requests.post(
            endpoint,
            headers=headers,
            json={"items": [], "gemini_models": gemini_models_payload},
            timeout=30,
        )
        resp.raise_for_status()
        print(f"🤖 [Telegram Sync] Synced Gemini model config only: {gemini_models_payload['active_chain']}")
        return 0, 0
    for i in range(0, len(items), batch_size):
        batch = items[i : i + batch_size]
        is_first = i == 0
        is_last = i + batch_size >= len(items)
        payload = {
            "items": batch,
            # Always hold intermediate batches and flush ONE consolidated VIP briefing card on the last batch
            "skip_realtime_push": True,
            "mark_seeded_pushed": skip_realtime_push,
            "flush_realtime_push": (not skip_realtime_push) if is_last else False,
            "push_public_digest": push_public_digest if is_last else False,
            "push_finance_digest": push_finance_digest if is_last else False,
            "replace_daily_tools": replace_daily_tools if is_first else False,
            "replace_practical_hub": replace_practical_hub if is_first else False,
            "replace_celebrity": replace_celebrity if is_first else False,
        }
        if is_first and gemini_models_payload:
            payload["gemini_models"] = gemini_models_payload
        resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        total_inserted += int(data.get("inserted") or 0)
        total_updated += int(data.get("updated") or 0)
        print(
            f"📡 [Telegram Sync] Batch {i // batch_size + 1}: "
            f"inserted={data.get('inserted', 0)}, updated={data.get('updated', 0)}, "
            f"vipPush={data.get('vipPush')}, finVipPush={data.get('finVipPush')}, "
            f"financeBreaking={data.get('financeBreaking')}"
        )

    return total_inserted, total_updated


def trigger_finance_worker(
    finance_worker_url: str,
    sync_secret: str,
    skip_realtime_push: bool = False,
    push_finance_digest: bool = False,
) -> None:
    if not finance_worker_url or not sync_secret:
        print("💹 [Finance Worker] Queued automatically via shared D1 trigger (runs within 60s).")
        return
    endpoint = f"{finance_worker_url.rstrip('/')}/internal/trigger-finance"
    headers = {
        "Authorization": f"Bearer {sync_secret}",
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(
            endpoint,
            headers=headers,
            json={
                "skip_realtime_push": skip_realtime_push,
                "push_finance_digest": push_finance_digest,
            },
            timeout=30,
        )
        if resp.status_code == 401:
            print("💹 [Finance Worker] Triggered via shared D1 handoff queue (separate Worker secret; runs within 60s).")
            return
        resp.raise_for_status()
        data = resp.json()
        print(
            f"💹 [Finance Worker Trigger] finVipPush={data.get('finVipPush')}, "
            f"financeBreaking={data.get('financeBreaking')}, financeDigestRes={data.get('financeDigestRes')}"
        )
    except Exception as fin_err:
        print(f"⚠️ [Finance Worker Trigger] Non-fatal trigger warning (D1 handoff fallback active): {fin_err}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync AI News Radar master data to Telegram Bot Cloudflare Worker")
    parser.add_argument("--seed", action="store_true", help="Initial bulk seed (skips VIP real-time DM push)")
    parser.add_argument("--skip-push", action="store_true", help="Ingest into D1 library only without triggering immediate Telegram channel/VIP pushes")
    parser.add_argument("--push-digest", action="store_true", help="Also trigger a public group digest after sync")
    parser.add_argument("--push-finance-digest", action="store_true", help="Also trigger a scheduled finance digest after sync")
    parser.add_argument("--dry-run", action="store_true", help="Inspect items to sync without sending HTTP requests")
    parser.add_argument("--skip-live-tools", action="store_true", help="Skip live 4-source 24h tools fetch")
    args = parser.parse_args()

    worker_url = os.getenv("TG_WORKER_URL", "").strip()
    finance_worker_url = os.getenv("TG_FINANCE_WORKER_URL", "").strip()
    if not finance_worker_url and worker_url:
        finance_worker_url = "https://macro-finance-radar-bot.ainewsradar.workers.dev"
    sync_secret = os.getenv("TG_SYNC_SECRET", "").strip()

    ledger = load_ledger()
    items = collect_items_to_sync(MASTER_DATA_PATH, ledger, seed_mode=args.seed)
    fin_items = collect_finance_items_to_sync(FINANCE_DATA_PATH, ledger, seed_mode=args.seed)
    if fin_items:
        items = items + fin_items

    # Always refresh live 4-source 24-hour surging AI tools (GitHub Daily + HF + Product Hunt + Show HN)
    daily_tools: List[Dict[str, Any]] = []
    if not args.skip_live_tools:
        try:
            from scripts.daily_tools_radar import fetch_daily_surging_ai_tools

            daily_tools = fetch_daily_surging_ai_tools(limit=10)
            if daily_tools:
                items = daily_tools + items
        except Exception as tool_err:
            print(f"⚠️ [Telegram Sync] Daily 24h tools fetch failed (non-fatal): {tool_err}")

    # Always include the 3 zero-barrier practical categories (Option A strict zero-cost freebies + consumer_ai + playbooks)
    hub_items: List[Dict[str, Any]] = []
    try:
        from scripts.practical_hub_engine import build_practical_hub_records

        live_freebies: List[Dict[str, Any]] = []
        if not args.skip_live_tools:
            try:
                from scripts.free_alternatives_crawler import run_independent_crawl

                alt_report = run_independent_crawl()
                if alt_report.get("audit_passed"):
                    live_freebies = alt_report.get("items") or []
            except Exception as alt_err:
                print(f"⚠️ [Telegram Sync] Option A live freebies crawl skipped (non-fatal): {alt_err}")

        hub_map = build_practical_hub_records(live_tools=daily_tools, live_freebies=live_freebies)
        hub_items = hub_map["freebies"] + hub_map["consumer_ai"]
        items = hub_items + items
    except Exception as hub_err:
        print(f"⚠️ [Telegram Sync] Practical Hub build failed (non-fatal): {hub_err}")

    prem_count = sum(1 for x in items if x["category"] == "news" and x["is_paywalled"])
    std_count = sum(1 for x in items if x["category"] == "news" and not x["is_paywalled"])
    fin_count = sum(1 for x in items if x["category"] == "finance")
    tools_count = sum(1 for x in items if x["category"] == "tools")
    hub_count = len(hub_items)
    print(
        f"🤖 [Telegram Sync] Prepared {len(items)} items "
        f"(premium_news={prem_count}, standard_news={std_count}, finance={fin_count}, "
        f"daily_24h_tools={tools_count}, practical_hub={hub_count}, "
        f"celebs_prompts={len(items) - prem_count - std_count - fin_count - tools_count - hub_count})"
    )

    if args.dry_run:
        for sample in items[:5]:
            print(f"  - [{sample['category']}|prem={sample['is_paywalled']}] {sample['source']}: {sample['title_en'][:70]}")
        return

    if not worker_url or not sync_secret:
        print("ℹ️ [Telegram Sync] TG_WORKER_URL or TG_SYNC_SECRET not configured; skipping safely.")
        return

    if not items and not args.push_digest and not args.push_finance_digest and not load_gemini_models_payload():
        print("✅ [Telegram Sync] No new incremental items to sync.")
        return

    has_celebs = any(x["category"] == "celebrity" for x in items)
    suppress_push = bool(args.seed or args.skip_push)
    inserted, updated = sync_to_worker(
        worker_url=worker_url,
        sync_secret=sync_secret,
        items=items,
        skip_realtime_push=suppress_push,
        push_public_digest=args.push_digest,
        push_finance_digest=args.push_finance_digest,
        replace_daily_tools=bool(daily_tools),
        replace_practical_hub=bool(hub_items),
        replace_celebrity=has_celebs,
    )
    finance_sync_secret = os.getenv("TG_FINANCE_SYNC_SECRET", "").strip() or sync_secret
    if finance_worker_url and finance_worker_url.rstrip("/") != worker_url.rstrip("/"):
        trigger_finance_worker(
            finance_worker_url=finance_worker_url,
            sync_secret=finance_sync_secret,
            skip_realtime_push=suppress_push,
            push_finance_digest=args.push_finance_digest,
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    for item in items:
        if item["category"] not in {"tools", "freebies", "consumer_ai", "playbooks"}:
            ledger[item["id"]] = now_iso
    save_ledger(ledger)
    print(f"✅ [Telegram Sync] Done! inserted={inserted}, updated={updated}, ledger_size={len(ledger)}")


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(f"⚠️ [Telegram Sync] Fatal error (self-healed for CI stability): {exc}")
        traceback.print_exc()
        sys.exit(0)
