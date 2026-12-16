#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Affiliate Product Catalog Validator & Compiler (v2.0)
=====================================================
Validates `data/affiliate_products.json` (>= 100 unique AI/tech items, all Amazon URLs
with `tag=purrpulse-20`, zero hardcoded prices, zero duplicate tags, zero blocklisted
or retired items, bilingual EN+ZH fields, unique studio WebP presence & image hygiene),
exports slim runtime `public/data/affiliate_products.json`, and keeps `monetization.js`
lightweight.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Set

from PIL import Image

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_PATH = os.path.join(WORKSPACE_DIR, "data", "affiliate_products.json")
LIFECYCLE_PATH = os.path.join(WORKSPACE_DIR, "data", "affiliate_lifecycle.json")
PUBLIC_CATALOG_PATH = os.path.join(WORKSPACE_DIR, "public", "data", "affiliate_products.json")
MONETIZATION_JS_PATH = os.path.join(WORKSPACE_DIR, "public", "js", "monetization.js")

ALLOWED_CATEGORIES: Set[str] = {
    "speaker", "earbuds", "recorder", "glasses", "creator",
    "gpu", "memory", "computer", "edge", "gear", "book",
}
ALLOWED_ACCENTS: Set[str] = {"indigo", "sky", "emerald", "violet", "amber", "rose"}


def _compute_dhash(im: Image.Image, hash_size: int = 8) -> int:
    gray = im.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    fn = getattr(gray, "get_flattened_data", None)
    pixels = list(fn()) if callable(fn) else list(gray.getdata())
    bits = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            if pixels[row_start + col] > pixels[row_start + col + 1]:
                bits |= 1 << (row * hash_size + col)
    return bits


def _load_lifecycle_rules() -> Dict[str, Any]:
    if not os.path.exists(LIFECYCLE_PATH):
        return {}
    try:
        with open(LIFECYCLE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def validate_catalog(items: List[Dict[str, Any]]) -> None:
    assert isinstance(items, list), "Catalog must be a JSON array"
    assert len(items) >= 100, f"Catalog must contain >= 100 products, got {len(items)}"

    lifecycle = _load_lifecycle_rules()
    blocked_ids = set(lifecycle.get("blocked_ids") or [])
    blocked_kws = [str(k).lower() for k in (lifecycle.get("blocked_keywords") or []) if k]

    seen_ids: Set[str] = set()
    seen_urls: Set[str] = set()
    seen_hashes: Dict[int, str] = {}
    price_re = re.compile(r"\$\s*\d+(?:,\d{3})*(?:\.\d{2})?")

    for idx, it in enumerate(items):
        pid = str(it.get("id") or "").strip()
        assert pid and pid not in seen_ids, f"Duplicate or empty id at index {idx}: {pid}"
        assert pid not in blocked_ids, f"Blocklisted retired id still in catalog: {pid}"
        seen_ids.add(pid)

        cat = str(it.get("category") or "").strip()
        assert cat in ALLOWED_CATEGORIES, f"Invalid category '{cat}' on {pid}"
        accent = str(it.get("accent") or "indigo").strip()
        assert accent in ALLOWED_ACCENTS, f"Invalid accent '{accent}' on {pid}"

        url = str(it.get("url") or "").strip()
        assert url.startswith("https://www.amazon.com/") and "tag=purrpulse-20" in url, (
            f"Invalid affiliate URL for {pid}: {url}"
        )
        assert url not in seen_urls, f"Duplicate affiliate URL for {pid}: {url}"
        seen_urls.add(url)

        combined_check = " ".join([
            pid,
            url,
            str((it.get("en") or {}).get("name") or ""),
            str((it.get("en") or {}).get("tagline") or ""),
            str((it.get("zh") or {}).get("name") or ""),
        ]).lower()
        for bkw in blocked_kws:
            assert bkw not in combined_check, f"Blocked keyword '{bkw}' found in {pid}"

        img = str(it.get("image") or "").strip()
        assert img.startswith("/images/products/") and img.endswith(".webp"), (
            f"Missing or invalid product photo path on {pid}: {img}"
        )
        img_disk = os.path.join(WORKSPACE_DIR, "public", img.lstrip("/").replace("/", os.sep))
        assert os.path.exists(img_disk) and os.path.getsize(img_disk) > 1024, (
            f"Product photo missing or too small on disk for {pid}: {img_disk}"
        )
        with Image.open(img_disk) as im:
            w, h = im.size
            assert w >= 120 and h >= 90, f"Product photo too small ({w}x{h}) on {pid}"
            dh = _compute_dhash(im)
            for prev_dh, prev_pid in seen_hashes.items():
                if (dh ^ prev_dh).bit_count() <= 1:
                    raise AssertionError(
                        f"Duplicate/cloned product photo detected between {pid} and {prev_pid}"
                    )
            seen_hashes[dh] = pid

        tags = it.get("tags", [])
        assert isinstance(tags, list) and len(tags) >= 4, f"Too few tags on {pid}"
        norm_tags = [str(t or "").strip().lower() for t in tags if str(t or "").strip()]
        assert len(norm_tags) == len(set(norm_tags)), f"Duplicate tags on {pid}: {tags}"

        for lang in ("en", "zh"):
            block = it.get(lang)
            assert isinstance(block, dict), f"Missing {lang} copy on {pid}"
            for fld in ("badge", "name", "tagline", "cta", "hint"):
                val = str(block.get(fld) or "").strip()
                assert val, f"Empty {lang}.{fld} on {pid}"
                assert not price_re.search(val), f"Hardcoded price forbidden by Amazon TOS in {pid}.{lang}.{fld}: {val}"

    print(f"[OK] Validated {len(items)} unique Amazon Associates (purrpulse-20) AI/tech products (zero duplicates, zero retired items).")


def _atomic_write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp_path, path)


def sync_into_monetization_js(items: List[Dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(PUBLIC_CATALOG_PATH), exist_ok=True)
    # Strip internal curation metadata so client runtime payload remains lean
    slim_items = [
        {
            k: it[k]
            for k in ("id", "category", "iconType", "accent", "url", "tags", "en", "zh", "image")
            if k in it
        }
        for it in items
    ]
    payload_str = json.dumps(slim_items, ensure_ascii=False, separators=(",", ":"))
    _atomic_write_text(PUBLIC_CATALOG_PATH, payload_str)
    cat_hash = hashlib.md5(payload_str.encode("utf-8")).hexdigest()[:8]
    print(f"[OK] Exported {len(slim_items)} products to {os.path.relpath(PUBLIC_CATALOG_PATH, WORKSPACE_DIR)} ({os.path.getsize(PUBLIC_CATALOG_PATH) / 1024:.1f} KB)")

    with open(MONETIZATION_JS_PATH, "r", encoding="utf-8") as f:
        src = f.read()

    # Keep monetization.js thin: runtime lazy-loads /data/affiliate_products.json when slots enter view
    pattern = re.compile(r"var PRODUCT_POOL = \[(?:[\s\S]*?\n  \]|\]);")
    assert pattern.search(src), "Could not locate `var PRODUCT_POOL = [...];` block in public/js/monetization.js"
    updated = pattern.sub(lambda _m: "var PRODUCT_POOL = [];", src, count=1)
    updated = re.sub(r"var PHOTO_VER = '[^']+';", f"var PHOTO_VER = 'v5-{cat_hash}';", updated, count=1)
    updated = re.sub(r"/data/affiliate_products\.json\?v=[a-zA-Z0-9_-]+", f"/data/affiliate_products.json?v=48-{cat_hash}", updated, count=1)

    if updated != src:
        _atomic_write_text(MONETIZATION_JS_PATH, updated)
    print(f"[OK] Synced slim stub for {len(slim_items)} products in {os.path.relpath(MONETIZATION_JS_PATH, WORKSPACE_DIR)} ({os.path.getsize(MONETIZATION_JS_PATH) / 1024:.1f} KB)")


if __name__ == "__main__":
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        catalog = json.load(f)
    validate_catalog(catalog)
    sync_into_monetization_js(catalog)
