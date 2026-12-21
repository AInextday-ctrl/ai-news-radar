#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated Affiliate Product Pool Lifecycle Manager (v1.0)
=========================================================
Keeps `data/affiliate_products.json` fresh, verified, image-clean, and aligned
with the latest breaking AI news, developer tools, videos, and prompts:

  1. `--audit`: Audits catalog schema, duplicate tags, image border/checkerboard/
     dHash hygiene, orphan WebPs, superseded hardware generations, and simulates
     `monetization.js` relevance matching against current news & tools.
  2. `--clean`: Removes blocklisted/retired/broken items, deduplicates tags,
     prunes orphan WebPs, and logs retirements to `data/affiliate_lifecycle.json`.
  3. `--enrich`: Synchronizes high-signal tags from recent news topics onto
     genuinely aligned products and (when `GEMINI_API_KEY*` is available)
     discovers new Amazon products/books for uncovered news themes, admitting
     only candidates that obtain verified, unique studio WebP photos.
  4. `--auto`: Runs clean -> enrich -> audit -> `build_affiliate_catalog.py`.
  5. `--check-only`: Strict CI gate check (exits non-zero on hygiene failure).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from PIL import Image

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from tools.build_affiliate_catalog import (
    ALLOWED_ACCENTS,
    ALLOWED_CATEGORIES,
    sync_into_monetization_js,
    validate_catalog,
)
from tools.fetch_affiliate_images import (
    OUT_DIR as PRODUCT_IMG_DIR,
    compute_dhash,
    fetch_one_product_image,
    hamming_distance,
    validate_studio_image,
)

CATALOG_PATH = os.path.join(WORKSPACE_DIR, "data", "affiliate_products.json")
LIFECYCLE_PATH = os.path.join(WORKSPACE_DIR, "data", "affiliate_lifecycle.json")
NEWS_PATHS = [
    os.path.join(WORKSPACE_DIR, "public", "data", "latest_news.json"),
    os.path.join(WORKSPACE_DIR, "data", "latest_news.json"),
]

# Mirror `public/js/monetization.js` WEAK_GENERIC_TAGS for accurate scoring parity
WEAK_GENERIC_TAGS: Set[str] = {
    "amazon", "google", "apple", "samsung", "meta", "microsoft",
    "ai", "tech", "news", "digital", "smart", "pro", "video",
    "audio", "mobile", "voice", "desk", "travel", "creator",
    "gaming", "hardware", "office", "studio", "wireless", "usb",
    "github", "open source", "open-source", "startup", "app",
    "api", "eval", "engineering", "workflow",
    "gemini", "claude", "openai", "gpt", "anthropic", "deepseek",
    "llm", "llms", "agent", "agents", "rag", "coding", "developer",
    "programming", "nvidia", "mac", "linux", "windows", "python",
    "automation", "robot", "robotics", "security", "server", "cloud",
    "energy", "assistant", "wearable", "glasses", "laptop", "workstation",
    "model", "models", "inference", "training",
    "智能", "数码", "科技", "办公", "ai硬件",
}

# Deterministic domain-safe news topic -> tag enrichment rules
# Format: (news_trigger_keywords, target_product_categories_or_ids, tags_to_add)
NEWS_TAG_RULES: List[Tuple[Tuple[str, ...], Dict[str, Any], List[str]]] = [
    (
        ("computer use", "desktop agent", "screen control", "gui agent"),
        {"ids": {"hw-mac-mini-m6", "hw-macbook-pro-m5", "hw-macbook-air-m5", "desk-mx-master-4", "desk-dell-ultrasharp-4k", "hw-glinet-comet-kvm"}},
        ["computer use", "desktop agent"],
    ),
    (
        ("mlx", "apple silicon", "unified memory", "omlx"),
        {"ids": {"hw-mac-studio", "hw-mac-mini-m6", "hw-macbook-pro-m5", "hw-macbook-pro-14"}},
        ["mlx", "apple silicon", "unified memory", "local llm"],
    ),
    (
        ("deepseek", "nemotron", "open-weight", "open weight", "local ai", "local llm", "strix halo"),
        {"ids": {"hw-nvidia-dgx-spark", "hw-minisforum-ms-s1-max", "hw-gmktec-evo-x2", "hw-asus-rog-flow-z13", "hw-rtx-5090", "hw-mac-studio"}},
        ["open-weight", "local llm", "deepseek", "nemotron"],
    ),
    (
        ("phishing", "zero-day", "passkey", "fido2", "hack", "pentest", "cybersecurity", "fraud"),
        {"ids": {"desk-yubikey-5c", "hw-yubikey-5-nano", "hw-yubikey-bio", "hw-apricorn-aegis-ssd", "hw-glinet-flint2-router", "hw-glinet-travel-router"}},
        ["phishing", "passkey", "zero-day", "cybersecurity"],
    ),
    (
        ("humanoid", "vla", "embodied", "boston dynamics", "teleoperation"),
        {"ids": {"edge-jetson-orin-nano", "edge-recomputer-jetson-orin", "edge-waveshare-ugv-rover", "hw-oak-d-luxonis", "hw-intel-realsense-d435i", "hw-rplidar-slam", "hw-yahboom-ros2-robot", "hw-elegoo-robot-arm"}},
        ["humanoid", "vla", "embodied ai"],
    ),
    (
        ("lyria", "music generation", "audio synthesis", "daw", "midi", "stem"),
        {"ids": {"ai-midi-akai-mpk-mini", "ai-midi-arturia-minilab3", "ai-ua-volt-2", "ai-creator-focusrite-2i2", "hw-sony-mdr-7506"}},
        ["music generation", "lyria", "midi"],
    ),
    (
        ("guardrails", "alignment", "ai safety", "ai regulation", "licensing", "bubble", "economic index", "open-source", "congress"),
        {"ids": {"book-alignment-problem", "book-empire-of-ai", "book-ai-snake-oil", "book-coming-wave", "book-co-intelligence", "book-superintelligence", "book-genesis-ai"}},
        ["ai safety", "guardrails", "ai policy", "governance"],
    ),
    (
        ("tsmc", "chip", "semiconductor", "export curbs", "export rules", "foundry", "texas"),
        {"ids": {"book-chip-war", "hw-amd-9950x3d", "hw-amd-threadripper-9960x"}},
        ["semiconductor", "tsmc", "export curbs"],
    ),
    (
        ("mcp", "model context protocol", "langgraph", "multi-agent", "reasoning model", "context engineering"),
        {"ids": {"book-illustrated-ai-agents", "book-ai-agents-applications", "book-ai-agents-action", "book-build-reasoning-model", "book-context-engineering", "book-agents-rag-kg", "book-ai-engineering"}},
        ["mcp", "multi-agent", "reasoning model"],
    ),
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: Any, indent: Optional[int] = 2) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        if indent is None:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(data, f, ensure_ascii=False, indent=indent)
    os.replace(tmp_path, path)


def load_latest_news() -> Dict[str, Any]:
    for p in NEWS_PATHS:
        if os.path.exists(p):
            try:
                return load_json(p, {})
            except Exception:
                continue
    return {}


def _contains_tag(haystack: str, tag: str, cache: Dict[str, re.Pattern]) -> bool:
    if not haystack or not tag:
        return False
    if re.search(r"[\u4e00-\u9fff]", tag):
        return tag in haystack
    pat = cache.get(tag)
    if pat is None:
        pat = re.compile(r"(?:^|[^a-z0-9])" + re.escape(tag) + r"(?:$|[^a-z0-9])")
        cache[tag] = pat
    return bool(pat.search(haystack))


def _score_product(prod: Dict[str, Any], signals: Dict[str, str], cache: Dict[str, re.Pattern]) -> float:
    score = 0.0
    seen: Set[str] = set()
    for raw_t in prod.get("tags") or []:
        t = str(raw_t or "").strip().lower()
        if not t or t in seen:
            continue
        seen.add(t)
        w = 0.25 if t in WEAK_GENERIC_TAGS else 1.0
        if _contains_tag(signals["tags"], t, cache):
            score += 12.0 * w
        if _contains_tag(signals["title"], t, cache):
            score += 9.0 * w
        if _contains_tag(signals["desc"], t, cache):
            score += 4.0 * w
        if _contains_tag(signals["body"], t, cache):
            score += 2.0 * w
    return score


def _build_article_signals(it: Dict[str, Any]) -> Tuple[str, Dict[str, str]]:
    title = str(it.get("title_en") or it.get("title") or it.get("app_name") or "")
    desc = str(it.get("summary_en") or it.get("summary") or "")
    paras = it.get("paragraphs") or []
    body = " ".join(str(p) for p in paras[:16])[:3000]
    tags_parts: List[str] = []
    for k in ("primary_tag_en", "category", "source", "scenario_en", "title_en", "title"):
        v = it.get(k)
        if isinstance(v, str) and v.strip():
            tags_parts.append(v.strip())
    for lk in ("spec_tags_en", "spec_tags", "tags", "best_for_en"):
        arr = it.get(lk)
        if isinstance(arr, list):
            for el in arr:
                s = str(el or "").strip()
                if s:
                    tags_parts.append(s)
    sig = {
        "tags": ", ".join(dict.fromkeys(tags_parts))[:320].lower(),
        "title": title.lower(),
        "desc": desc.lower(),
        "body": body.lower(),
    }
    return title, sig


def audit_pool(
    catalog: List[Dict[str, Any]],
    lifecycle: Dict[str, Any],
    news_payload: Dict[str, Any],
) -> Dict[str, Any]:
    """Run full catalog hygiene, image integrity, generation staleness, and news coverage audit."""
    blocked_ids = set(lifecycle.get("blocked_ids") or [])
    blocked_kws = [str(k).lower() for k in (lifecycle.get("blocked_keywords") or []) if k]
    superseded_map = {str(k).lower(): str(v) for k, v in (lifecycle.get("superseded_patterns") or {}).items()}
    price_re = re.compile(r"\$\s*\d+(?:,\d{3})*(?:\.\d{2})?")

    issues: List[str] = []
    superseded_warnings: List[Tuple[str, str, str]] = []
    dup_tag_items: List[str] = []
    broken_img_items: List[str] = []
    dup_img_pairs: List[Tuple[str, str]] = []
    seen_hashes: Dict[int, str] = {}
    used_imgs: Set[str] = set()

    for it in catalog:
        pid = str(it.get("id") or "")
        url = str(it.get("url") or "")
        name_en = str((it.get("en") or {}).get("name") or "")
        if pid in blocked_ids:
            issues.append(f"blocked_id:{pid}")
        blob = f"{pid} {url} {name_en} {(it.get('en') or {}).get('tagline', '')}".lower()
        for bkw in blocked_kws:
            if bkw in blob:
                issues.append(f"blocked_keyword:{pid}:{bkw}")
        name_blob = f"{pid} {url} {name_en}".lower()
        for old_pat, new_gen in superseded_map.items():
            if old_pat in name_blob:
                superseded_warnings.append((pid, old_pat, new_gen))

        if not url.startswith("https://www.amazon.com/") or "tag=purrpulse-20" not in url:
            issues.append(f"bad_url:{pid}")

        tags = [str(t or "").strip().lower() for t in (it.get("tags") or []) if str(t or "").strip()]
        if len(tags) != len(set(tags)):
            dup_tag_items.append(pid)
        if len(set(tags)) < 4:
            issues.append(f"few_tags:{pid}")

        for lang in ("en", "zh"):
            blk = it.get(lang) or {}
            for fld in ("badge", "name", "tagline", "cta", "hint"):
                val = str(blk.get(fld) or "").strip()
                if not val or price_re.search(val):
                    issues.append(f"bad_copy:{pid}.{lang}.{fld}")

        rel_img = str(it.get("image") or "")
        used_imgs.add(os.path.basename(rel_img))
        disk_img = os.path.join(WORKSPACE_DIR, "public", rel_img.lstrip("/").replace("/", os.sep))
        if not os.path.exists(disk_img) or os.path.getsize(disk_img) <= 1024:
            broken_img_items.append(f"{pid}:missing")
        else:
            try:
                with Image.open(disk_img) as im:
                    ok, reason = validate_studio_image(im, is_book=(it.get("category") == "book"))
                    if not ok:
                        broken_img_items.append(f"{pid}:{reason}")
                    dh = compute_dhash(im)
                    for prev_dh, prev_pid in seen_hashes.items():
                        if hamming_distance(dh, prev_dh) <= 1:
                            dup_img_pairs.append((pid, prev_pid))
                    seen_hashes[dh] = pid
            except Exception as e:
                broken_img_items.append(f"{pid}:corrupt:{e}")

    disk_imgs = set(os.listdir(PRODUCT_IMG_DIR)) if os.path.isdir(PRODUCT_IMG_DIR) else set()
    orphan_imgs = sorted(f for f in disk_imgs if f.endswith(".webp") and f not in used_imgs)

    # Relevance coverage simulation against latest news + tools
    re_cache: Dict[str, re.Pattern] = {}
    coverage_report: Dict[str, Any] = {}
    grouped = news_payload.get("grouped") or {}
    for cat in ("news", "tools"):
        items = grouped.get(cat) or []
        weak_items: List[Tuple[str, float, str]] = []
        top_counter: collections.Counter = collections.Counter()
        scores: List[float] = []
        for art in items:
            title, sig = _build_article_signals(art)
            best_sc = 0.0
            best_pid = "NONE"
            for prod in catalog:
                sc = _score_product(prod, sig, re_cache)
                if sc > best_sc:
                    best_sc = sc
                    best_pid = prod["id"]
            scores.append(best_sc)
            top_counter[best_pid] += 1
            if best_sc < 8.0:
                weak_items.append((title[:64], round(best_sc, 1), best_pid))
        coverage_report[cat] = {
            "total": len(items),
            "avg_top_score": round(sum(scores) / max(1, len(scores)), 1),
            "below_8": len(weak_items),
            "below_14": sum(1 for s in scores if s < 14.0),
            "weak_examples": weak_items[:8],
            "top_concentrated": top_counter.most_common(5),
        }

    report = {
        "audited_at": _utc_now_iso(),
        "total_products": len(catalog),
        "categories": dict(collections.Counter(it.get("category") for it in catalog)),
        "issues": issues,
        "dup_tag_items": dup_tag_items,
        "broken_img_items": broken_img_items,
        "dup_img_pairs": dup_img_pairs,
        "orphan_imgs": orphan_imgs,
        "superseded_warnings": superseded_warnings,
        "coverage": coverage_report,
    }
    return report


def clean_pool(
    catalog: List[Dict[str, Any]],
    lifecycle: Dict[str, Any],
    repair_images: bool = True,
    prune_orphans: bool = True,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Remove blocklisted/retired/broken items, deduplicate tags, repair/prune images."""
    blocked_ids = set(lifecycle.get("blocked_ids") or [])
    blocked_kws = [str(k).lower() for k in (lifecycle.get("blocked_keywords") or []) if k]
    retired_log = lifecycle.setdefault("retired_history", [])
    logged_ids = {r.get("id") for r in retired_log if isinstance(r, dict)}

    cleaned: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    seen_urls: Set[str] = set()
    removed: List[Tuple[str, str]] = []
    tags_fixed = 0
    repaired_imgs: List[str] = []

    for it in catalog:
        pid = str(it.get("id") or "").strip()
        url = str(it.get("url") or "").strip()
        if not pid or pid in seen_ids or url in seen_urls:
            removed.append((pid or "unknown", "duplicate_id_or_url"))
            continue

        blob = f"{pid} {url} {(it.get('en') or {}).get('name', '')} {(it.get('en') or {}).get('tagline', '')}".lower()
        matched_kw = next((k for k in blocked_kws if k in blob), None)
        if pid in blocked_ids or matched_kw:
            reason = f"blocklist:{matched_kw or 'blocked_id'}"
            removed.append((pid, reason))
            if pid not in logged_ids:
                retired_log.append({"id": pid, "reason": reason, "retired_at": _utc_now_iso()})
                logged_ids.add(pid)
            continue

        # Normalize & deduplicate tags preserving order
        raw_tags = it.get("tags") or []
        dedup_tags: List[str] = []
        seen_t: Set[str] = set()
        for t in raw_tags:
            ts = str(t or "").strip()
            tl = ts.lower()
            if ts and tl not in seen_t:
                seen_t.add(tl)
                dedup_tags.append(ts)
        if len(dedup_tags) != len(raw_tags):
            tags_fixed += 1
        it["tags"] = dedup_tags

        # Check / repair studio image hygiene
        rel_img = str(it.get("image") or f"/images/products/{pid}.webp")
        disk_img = os.path.join(WORKSPACE_DIR, "public", rel_img.lstrip("/").replace("/", os.sep))
        needs_repair = False
        if not os.path.exists(disk_img) or os.path.getsize(disk_img) <= 1024:
            needs_repair = True
        else:
            try:
                with Image.open(disk_img) as im:
                    ok, _r = validate_studio_image(im, is_book=(it.get("category") == "book"))
                    if not ok:
                        needs_repair = True
            except Exception:
                needs_repair = True

        if needs_repair and repair_images:
            _pid, ok_fetch, _info = fetch_one_product_image(it, force=True)
            if ok_fetch:
                it["image"] = f"/images/products/{pid}.webp"
                repaired_imgs.append(pid)
            else:
                removed.append((pid, "unrecoverable_broken_image"))
                if pid not in logged_ids:
                    retired_log.append({"id": pid, "reason": "unrecoverable_broken_image", "retired_at": _utc_now_iso()})
                    logged_ids.add(pid)
                continue

        seen_ids.add(pid)
        seen_urls.add(url)
        cleaned.append(it)

    pruned_orphans: List[str] = []
    if prune_orphans and os.path.isdir(PRODUCT_IMG_DIR):
        active_imgs = {os.path.basename(str(it.get("image") or "")) for it in cleaned}
        for fn in sorted(os.listdir(PRODUCT_IMG_DIR)):
            if fn.endswith(".webp") and fn not in active_imgs:
                try:
                    os.remove(os.path.join(PRODUCT_IMG_DIR, fn))
                    pruned_orphans.append(fn)
                except OSError:
                    pass

    return cleaned, {
        "removed": removed,
        "tags_fixed": tags_fixed,
        "repaired_imgs": repaired_imgs,
        "pruned_orphans": pruned_orphans,
    }


def _discover_gemini_candidates(
    catalog: List[Dict[str, Any]],
    lifecycle: Dict[str, Any],
    news_payload: Dict[str, Any],
    max_add: int = 5,
) -> List[Dict[str, Any]]:
    """Use project Gemini failover pool (if keys are configured) to propose new Amazon picks for uncovered news."""
    has_key = any(
        os.environ.get(k)
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_TOPICS", "GEMINI_API_KEY_NEWS", "GEMINI_API_KEY_NEWS2", "GEMINI_API_KEY_2")
    )
    if not has_key or max_add <= 0:
        return []

    try:
        from processor import generate_content_with_failover
    except Exception:
        return []

    grouped = news_payload.get("grouped") or {}
    recent_headlines = [
        str(it.get("title_en") or it.get("title") or "")
        for it in (grouped.get("news") or [])[:25]
    ]
    recent_tools = [
        f"{it.get('app_name') or it.get('title', '')}: {str(it.get('summary_en') or '')[:90]}"
        for it in (grouped.get("tools") or [])[:15]
    ]
    existing_names = [str((p.get("en") or {}).get("name") or "") for p in catalog]
    blocked_kws = lifecycle.get("blocked_keywords") or []

    prompt = f"""You are the hardware & book merchandising curator for AI News Radar.
Based on the latest AI breaking news and developer tools below, propose up to {max_add} REAL, currently shipping products sold on Amazon US (https://www.amazon.com/) or real O'Reilly/Manning/popular AI books that fill topical gaps NOT already covered by the existing catalog.

STRICT RULES:
1. Every product MUST be a real, currently available product sold on Amazon US (NO direct-only brands like Framework or Even Realities, NO banned items like Flipper Zero, NO refurbished/recertified items).
2. ZERO dollar signs or hardcoded prices anywhere (`$99` etc. are strictly forbidden by Amazon Associates TOS).
3. URL MUST be `https://www.amazon.com/s?k=<URL+encoded+specific+product+query>&tag=purrpulse-20` (or `https://www.amazon.com/dp/<10-char-ISBN>?tag=purrpulse-20` ONLY if 100% sure of ISBN-10; otherwise use `/s?k=...`).
4. `category` must be one of: {sorted(ALLOWED_CATEGORIES)}.
5. `accent` must be one of: {sorted(ALLOWED_ACCENTS)}.
6. `tags` must have 7-10 distinct lowercase EN+ZH tags, avoiding generic single words like `ai` alone.
7. Do NOT duplicate existing products: {json.dumps(existing_names[-80:], ensure_ascii=False)}
8. Never mention or propose any of these blocked keywords: {json.dumps(blocked_kws, ensure_ascii=False)}

LATEST NEWS:
{chr(10).join('- ' + h for h in recent_headlines if h)}

LATEST TOOLS:
{chr(10).join('- ' + t for t in recent_tools if t)}

Return ONLY a valid JSON array of objects matching this exact schema:
[
  {{
    "id": "kebab-case-unique-id",
    "category": "computer|gpu|memory|edge|gear|creator|earbuds|glasses|recorder|speaker|book",
    "iconType": "minipc|gpu|ssd|memory|edge|robot|keyboard|dock|router|security|webcam|mic|earbuds|glasses|xr|recorder|speaker|book|monitor|laptop|mac",
    "accent": "indigo|sky|emerald|violet|amber|rose",
    "url": "https://www.amazon.com/s?k=...&tag=purrpulse-20",
    "tags": ["specific tag", "model", "use case", "中文标签"],
    "en": {{
      "badge": "SHORT UPPERCASE BADGE",
      "name": "Real Product Name",
      "tagline": "Concise technical value proposition (no prices).",
      "cta": "Check on Amazon",
      "hint": "Check Live Price"
    }},
    "zh": {{
      "badge": "中文短标签",
      "name": "真实产品中文名称",
      "tagline": "精炼中文技术卖点（严禁出现价格数字）。",
      "cta": "前往亚马逊查看",
      "hint": "查看实时报价"
    }}
  }}
]"""

    try:
        resp = generate_content_with_failover(prompt, response_mime_type="application/json")
        raw = str(getattr(resp, "text", "") or resp or "").strip()
        if not raw:
            return []
        m = re.search(r"\[[\s\S]*\]", raw)
        if not m:
            return []
        cands = json.loads(m.group(0))
        return cands if isinstance(cands, list) else []
    except Exception as e:
        print(f"[WARN] Gemini candidate discovery skipped: {e}")
        return []


def enrich_from_news(
    catalog: List[Dict[str, Any]],
    lifecycle: Dict[str, Any],
    news_payload: Dict[str, Any],
    discover: bool = False,
    max_add: int = 5,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Enrich relevant items with emerging news tags and optionally admit verified Gemini candidates."""
    grouped = news_payload.get("grouped") or {}
    corpus_parts: List[str] = []
    for cat in ("news", "tools", "videos", "prompts"):
        for it in (grouped.get(cat) or [])[:30]:
            corpus_parts.append(str(it.get("title_en") or it.get("title") or it.get("app_name") or ""))
            corpus_parts.append(str(it.get("summary_en") or ""))
    news_blob = " ".join(corpus_parts).lower()

    by_id = {it["id"]: it for it in catalog}
    tag_updates = 0

    for triggers, selector, add_tags in NEWS_TAG_RULES:
        if not any(tr in news_blob for tr in triggers):
            continue
        target_ids = selector.get("ids") or set()
        for tid in target_ids:
            prod = by_id.get(tid)
            if not prod:
                continue
            existing_low = {str(t or "").strip().lower() for t in prod.get("tags") or []}
            added_here = 0
            for nt in add_tags:
                if nt.lower() not in existing_low:
                    prod["tags"].append(nt)
                    existing_low.add(nt.lower())
                    added_here += 1
            if added_here:
                tag_updates += 1

    admitted: List[str] = []
    rejected_cands: List[Tuple[str, str]] = []

    if discover:
        blocked_ids = set(lifecycle.get("blocked_ids") or [])
        blocked_kws = [str(k).lower() for k in (lifecycle.get("blocked_keywords") or []) if k]
        existing_ids = {it["id"] for it in catalog}
        existing_urls = {it["url"] for it in catalog}
        price_re = re.compile(r"\$\s*\d+(?:,\d{3})*(?:\.\d{2})?")

        raw_cands = _discover_gemini_candidates(catalog, lifecycle, news_payload, max_add=max_add)
        for cand in raw_cands:
            if not isinstance(cand, dict):
                continue
            pid = re.sub(r"[^a-z0-9-]", "-", str(cand.get("id") or "").lower()).strip("-")
            if not pid or pid in existing_ids or pid in blocked_ids:
                rejected_cands.append((pid or "empty", "duplicate_or_blocked_id"))
                continue
            cat = str(cand.get("category") or "").strip()
            accent = str(cand.get("accent") or "indigo").strip()
            if cat not in ALLOWED_CATEGORIES or accent not in ALLOWED_ACCENTS:
                rejected_cands.append((pid, f"invalid_enum:{cat}/{accent}"))
                continue

            url = str(cand.get("url") or "").strip()
            if "tag=purrpulse-20" not in url:
                if url.startswith("https://www.amazon.com/"):
                    sep = "&" if "?" in url else "?"
                    url = f"{url}{sep}tag=purrpulse-20"
                else:
                    q = urllib.parse.quote_plus(str((cand.get("en") or {}).get("name") or pid))
                    url = f"https://www.amazon.com/s?k={q}&tag=purrpulse-20"
            if url in existing_urls:
                rejected_cands.append((pid, "duplicate_url"))
                continue

            blob = f"{pid} {url} {json.dumps(cand, ensure_ascii=False)}".lower()
            if any(bkw in blob for bkw in blocked_kws) or price_re.search(blob):
                rejected_cands.append((pid, "blocked_keyword_or_price"))
                continue

            # Deduplicate tags & require >= 4
            dedup_tags: List[str] = []
            seen_t: Set[str] = set()
            for t in (cand.get("tags") or []):
                ts = str(t or "").strip()
                if ts and ts.lower() not in seen_t:
                    seen_t.add(ts.lower())
                    dedup_tags.append(ts)
            if len(dedup_tags) < 4:
                rejected_cands.append((pid, "few_tags"))
                continue

            valid_copy = True
            for lang in ("en", "zh"):
                blk = cand.get(lang)
                if not isinstance(blk, dict) or any(not str(blk.get(f) or "").strip() for f in ("badge", "name", "tagline", "cta", "hint")):
                    valid_copy = False
                    break
            if not valid_copy:
                rejected_cands.append((pid, "incomplete_copy"))
                continue

            norm_cand: Dict[str, Any] = {
                "id": pid,
                "category": cat,
                "iconType": str(cand.get("iconType") or cat),
                "accent": accent,
                "url": url,
                "tags": dedup_tags,
                "en": cand["en"],
                "zh": cand["zh"],
                "image": f"/images/products/{pid}.webp",
                "added_at": _utc_now_iso(),
            }
            if cand.get("isbn13"):
                norm_cand["isbn13"] = str(cand["isbn13"])

            _pid, ok_img, img_info = fetch_one_product_image(norm_cand, force=True)
            if not ok_img:
                rejected_cands.append((pid, f"image_fetch_failed:{img_info}"))
                continue

            catalog.append(norm_cand)
            existing_ids.add(pid)
            existing_urls.add(url)
            admitted.append(pid)

    return catalog, {
        "tag_updates": tag_updates,
        "admitted": admitted,
        "rejected": rejected_cands,
    }


def print_audit_summary(report: Dict[str, Any]) -> None:
    print("\n" + "=" * 64)
    print(f"[Affiliate Pool Audit] {report['total_products']} products | {report['audited_at']}")
    print(f"  Categories : {report['categories']}")
    print(f"  Hard issues: {len(report['issues'])} -> {report['issues'][:6]}")
    print(f"  Dup tags   : {len(report['dup_tag_items'])} -> {report['dup_tag_items'][:6]}")
    print(f"  Broken imgs: {len(report['broken_img_items'])} -> {report['broken_img_items'][:6]}")
    print(f"  Dup images : {len(report['dup_img_pairs'])} -> {report['dup_img_pairs'][:6]}")
    print(f"  Orphans    : {len(report['orphan_imgs'])} -> {report['orphan_imgs'][:6]}")
    print(f"  Stale gens : {len(report['superseded_warnings'])} -> {report['superseded_warnings'][:6]}")
    for cat, cov in (report.get("coverage") or {}).items():
        print(
            f"  Coverage[{cat}]: total={cov['total']}, avg_top={cov['avg_top_score']}, "
            f"<8={cov['below_8']}, <14={cov['below_14']}, top5={cov['top_concentrated'][:3]}"
        )
        if cov["weak_examples"]:
            print(f"    Weak[{cat}]: {cov['weak_examples'][:4]}")
    print("=" * 64 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated Affiliate Product Pool Lifecycle Manager")
    parser.add_argument("--audit", action="store_true", help="Run full pool hygiene and news relevance audit")
    parser.add_argument("--clean", action="store_true", help="Prune blocked/broken items, dup tags & orphan images")
    parser.add_argument("--enrich", action="store_true", help="Enrich tags from latest news topics")
    parser.add_argument("--discover", action="store_true", help="Use Gemini pool (when configured) to discover new items")
    parser.add_argument("--max-add", type=int, default=5, help="Max Gemini candidates to admit per run")
    parser.add_argument("--auto", action="store_true", help="Full clean -> enrich -> discover -> compile -> audit")
    parser.add_argument("--check-only", action="store_true", help="Exit 1 if any hard hygiene issue is detected")
    args = parser.parse_args()

    if not any((args.audit, args.clean, args.enrich, args.discover, args.auto, args.check_only)):
        args.audit = True

    catalog: List[Dict[str, Any]] = load_json(CATALOG_PATH, [])
    lifecycle: Dict[str, Any] = load_json(LIFECYCLE_PATH, {"version": 1, "blocked_ids": [], "blocked_keywords": []})
    news_payload: Dict[str, Any] = load_latest_news()

    changed = False

    if args.clean or args.auto:
        catalog, clean_res = clean_pool(catalog, lifecycle, repair_images=True, prune_orphans=True)
        print(f"[CLEAN] removed={len(clean_res['removed'])}, tags_fixed={clean_res['tags_fixed']}, repaired_imgs={len(clean_res['repaired_imgs'])}, pruned_orphans={len(clean_res['pruned_orphans'])}")
        if clean_res["removed"] or clean_res["tags_fixed"] or clean_res["repaired_imgs"]:
            changed = True

    if args.enrich or args.discover or args.auto:
        catalog, enr_res = enrich_from_news(
            catalog,
            lifecycle,
            news_payload,
            discover=(args.discover or args.auto),
            max_add=args.max_add,
        )
        print(f"[ENRICH] tag_updates={enr_res['tag_updates']}, admitted={enr_res['admitted']}, rejected={len(enr_res['rejected'])}")
        lifecycle["last_enrich_at"] = _utc_now_iso()
        if enr_res["tag_updates"] or enr_res["admitted"]:
            changed = True

    if changed:
        save_json(CATALOG_PATH, catalog, indent=2)
        validate_catalog(catalog)
        sync_into_monetization_js(catalog)

    report = audit_pool(catalog, lifecycle, news_payload)
    lifecycle["last_audit_at"] = report["audited_at"]
    lifecycle["last_stats"] = {
        "total_products": report["total_products"],
        "categories": report["categories"],
        "coverage": {
            k: {
                "total": v["total"],
                "avg_top_score": v["avg_top_score"],
                "below_8": v["below_8"],
                "below_14": v["below_14"],
            }
            for k, v in (report.get("coverage") or {}).items()
        },
    }
    save_json(LIFECYCLE_PATH, lifecycle, indent=2)

    if args.audit or args.auto or args.check_only:
        print_audit_summary(report)

    if args.check_only:
        has_bad = bool(
            report["issues"]
            or report["dup_tag_items"]
            or report["broken_img_items"]
            or report["dup_img_pairs"]
        )
        if has_bad:
            print("[FAIL] Affiliate pool hygiene check failed!")
            sys.exit(1)
        validate_catalog(catalog)
        print("[PASS] Affiliate pool hygiene check passed 100%.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:
        import traceback
        print(f"\n[AffiliatePoolManager Error Shield] 捕获异常: {exc}")
        traceback.print_exc()
        sys.exit(1)
