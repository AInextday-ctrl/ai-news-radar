#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Affiliate Product Real Photo Fetcher & Optimizer (v2.0)
=======================================================
Fetches real organic product photographs (or verified publisher/ISBN book covers),
validates image resolution, studio-white border hygiene (rejects black-box or
baked-in checkerboard backgrounds), and perceptual dHash uniqueness, then
optimizes to compact 480px WebP thumbnails under `public/images/products/{id}.webp`.

Zero-CAPTCHA Policy:
  - Never attempts to solve or bypass anti-bot/CAPTCHA challenges. If Amazon
    returns a bot/CAPTCHA check on the active IP, Amazon probing pauses cleanly
    and falls back to O'Reilly Cover CDN, OpenLibrary Covers, and clean studio
    product image search results.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import os
import random
import re
import socket
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Set, Tuple

from curl_cffi import requests
from PIL import Image, ImageStat

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_PATH = os.path.join(WORKSPACE_DIR, "data", "affiliate_products.json")
OUT_DIR = os.path.join(WORKSPACE_DIR, "public", "images", "products")

ACCESSORY_PENALTY_WORDS = {
    "case", "cover", "sleeve", "skin", "sticker", "screen protector",
    "tempered glass", "replacement ear", "ear tips", "charging cable",
    "adapter only", "mount only", "stand only", "carrying bag", "pouch",
    "side shield", "recertified", "refurbished", "wallpaper", "mockup",
    "istock", "shutterstock", "alamy", "getty", "123rf", "dreamstime",
    "unboxing", "hands-on", "review", "thumbnail", "youtube", "banner",
}

PREFERRED_IMAGE_DOMAINS = (
    "m.media-amazon.com",
    "images-na.ssl-images-amazon.com",
    "store.storeimages.cdn-apple.com",
    "sony.scene7.com",
    "resource.logitech.com",
    "pisces.bbystatic.com",
    "media.ldlc.com",
    "static.bhphoto.com",
    "www.bhphotovideo.com",
    "dji-official-fe.djicdn.com",
    "cdn.shopify.com",
    "learning.oreilly.com",
)

BAD_IMAGE_DOMAINS = (
    "istockphoto.com",
    "shutterstock.com",
    "gettyimages.com",
    "alamy.com",
    "dreamstime.com",
    "123rf.com",
    "tenor.com",
    "giphy.com",
    "wikimedia.org/wiki",
    "fbcdn.net",
)


def detect_proxies() -> Optional[Dict[str, str]]:
    """Detect active local proxy dynamically (7897 / 7890 / OS env); None in CI."""
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        return None
    sys_p = urllib.request.getproxies()
    if sys_p.get("https") or sys_p.get("http"):
        p = sys_p.get("https") or sys_p.get("http")
        return {"http": p, "https": p}
    for port in (7897, 7890):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.35):
                proxy_url = f"http://127.0.0.1:{port}"
                return {"http": proxy_url, "https": proxy_url}
        except OSError:
            continue
    return None


PROXIES: Optional[Dict[str, str]] = detect_proxies()
_AMZ_CHALLENGED = False
_AMZ_LOCK = threading.Lock()


def _get_pixels(im: Image.Image) -> List[Any]:
    fn = getattr(im, "get_flattened_data", None)
    return list(fn()) if callable(fn) else list(im.getdata())


def compute_dhash(im: Image.Image, hash_size: int = 8) -> int:
    """Compute a 64-bit difference hash (dHash) for near-duplicate image detection."""
    gray = im.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = _get_pixels(gray)
    bits = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            if pixels[row_start + col] > pixels[row_start + col + 1]:
                bits |= 1 << (row * hash_size + col)
    return bits


def hamming_distance(h1: int, h2: int) -> int:
    return (h1 ^ h2).bit_count()


def _has_baked_checkerboard(im: Image.Image) -> bool:
    """Detect baked-in PNG transparency checkerboard grids in edge strips."""
    w, h = im.size
    if w < 64 or h < 64:
        return False
    rgb = im.convert("RGB")
    # Sample top-left 48x48 corner where background normally sits
    crop = rgb.crop((0, 0, min(48, w), min(48, h)))
    px = _get_pixels(crop)
    gray_like = sum(1 for r, g, b in px if abs(r - g) <= 4 and abs(g - b) <= 4 and 185 <= r <= 238)
    white_like = sum(1 for r, g, b in px if r >= 245 and g >= 245 and b >= 245)
    # Alternating neutral gray & pure white in corner is classic fake checkerboard
    if gray_like > len(px) * 0.25 and white_like > len(px) * 0.25:
        transitions = 0
        row_w = crop.width
        for y in range(crop.height):
            for x in range(1, row_w):
                r0 = px[y * row_w + x - 1][0]
                r1 = px[y * row_w + x][0]
                if abs(r0 - r1) >= 18 and min(r0, r1) >= 180:
                    transitions += 1
        if transitions > crop.height * 2:
            return True
    return False


def validate_studio_image(
    im: Image.Image,
    is_book: bool = False,
    require_white_bg: bool = False,
) -> Tuple[bool, str]:
    """Validate resolution, contrast, and optical-blending background hygiene."""
    w, h = im.size
    if w < 120 or h < 90:
        return False, f"too_small:{w}x{h}"

    rgb = im.convert("RGB")
    stat = ImageStat.Stat(rgb)
    if max(stat.stddev) < 10.0:
        return False, "uniform_blank"

    if not is_book:
        # Check outer border + all 4 corners to avoid black-box studio backgrounds
        bw = max(2, min(6, w // 20))
        bh = max(2, min(6, h // 20))
        border_px: List[Tuple[int, int, int]] = []
        top = rgb.crop((0, 0, w, bh))
        bot = rgb.crop((0, h - bh, w, h))
        left = rgb.crop((0, 0, bw, h))
        right = rgb.crop((w - bw, 0, w, h))
        for strip in (top, bot, left, right):
            border_px.extend(_get_pixels(strip))
        avg_lum = sum((r + g + b) / 3.0 for r, g, b in border_px) / max(1, len(border_px))

        cw = max(4, min(10, w // 16))
        ch = max(4, min(10, h // 16))
        corners = [
            rgb.crop((0, 0, cw, ch)),
            rgb.crop((w - cw, 0, w, ch)),
            rgb.crop((0, h - ch, cw, h)),
            rgb.crop((w - cw, h - ch, w, h)),
        ]
        corner_lums = []
        for corner in corners:
            cpx = _get_pixels(corner)
            corner_lums.append(sum((r + g + b) / 3.0 for r, g, b in cpx) / max(1, len(cpx)))
        if avg_lum < 75.0 or max(corner_lums) < 85.0:
            return False, f"dark_border:{avg_lum:.1f}"
        if require_white_bg:
            white_corners = 0
            for corner in corners:
                cpx = _get_pixels(corner)
                cl = sum((r + g + b) / 3.0 for r, g, b in cpx) / max(1, len(cpx))
                csat = sum(max(r, g, b) - min(r, g, b) for r, g, b in cpx) / max(1, len(cpx))
                if cl >= 225.0 and csat <= 22.0:
                    white_corners += 1
            if white_corners < 3:
                return False, f"non_white_bg:{white_corners}/4"
        if _has_baked_checkerboard(rgb):
            return False, "baked_checkerboard"

    return True, "ok"


def _tokenize(text: str) -> List[str]:
    return [
        w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
        if len(w) >= 2 and w not in {"the", "for", "with", "and", "pro", "plus", "edition", "series", "gen"}
    ]


def _score_candidate(product_name: str, alt: str, img_url: str = "") -> float:
    p_toks = set(_tokenize(product_name))
    a_toks = set(_tokenize(alt))
    if not p_toks or not a_toks:
        base = 0.0
    else:
        base = len(p_toks & a_toks) / max(1, len(p_toks))

    alt_low = (alt or "").lower()
    name_low = (product_name or "").lower()
    url_low = (img_url or "").lower()
    if "wf" in p_toks and ("wh" in a_toks or "wh1000" in alt_low.replace("-", "").replace(" ", "")):
        base -= 1.2
    if "wh" in p_toks and ("wf" in a_toks or "wf1000" in alt_low.replace("-", "").replace(" ", "")):
        base -= 1.2
    if "palma" in p_toks and not ("palma" in a_toks or "palma" in url_low):
        base -= 0.9
    if "earbuds" in name_low and "headphones" in alt_low and "earbuds" not in alt_low:
        base -= 0.6
    for bad in ACCESSORY_PENALTY_WORDS:
        if (bad in alt_low or bad in url_low) and bad not in name_low:
            base -= 0.55

    if any(dom in url_low for dom in BAD_IMAGE_DOMAINS):
        base -= 1.2
    if any(dom in url_low for dom in PREFERRED_IMAGE_DOMAINS):
        base += 0.35
    if url_low.endswith((".gif", ".svg")):
        base -= 2.0
    return base


def _is_amazon_challenged(html_text: str) -> bool:
    low = (html_text or "").lower()
    return (
        "type the characters you see in this image" in low
        or "api-services-support@amazon.com" in low
        or "opfcaptcha" in low
        or ("continue shopping" in low and "s-search-result" not in low and "producttitle" not in low)
    )


def _extract_amz_candidates(html_text: str, url: str, product_name: str) -> List[Tuple[float, str, str]]:
    cands: List[Tuple[float, str, str]] = []
    if "/dp/" in url:
        for pat in [
            r'id="(?:landingImage|imgBlkFront|ebooksImgBlkFront)"[^>]+?(?:data-old-hires|src)="(https://m\.media-amazon\.com/images/I/[^"]+)"',
            r'"hiRes":"(https://m\.media-amazon\.com/images/I/[^"]+)"',
            r'"large":"(https://m\.media-amazon\.com/images/I/[^"]+)"',
        ]:
            m = re.search(pat, html_text)
            if m:
                src = m.group(1)
                hires = re.sub(r'\._[^.]+\.(jpg|jpeg|png|webp)$', '._AC_SX679_.jpg', src)
                cands.append((2.0, hires, "dp-direct"))
                break

    blocks = html_text.split('data-component-type="s-search-result"')
    for idx, blk in enumerate(blocks[1:14]):
        head = blk[:1400]
        if "AdHolder" in head or "puis-sponsored" in head or ">Sponsored<" in head:
            continue
        m_img = re.search(r'<img[^>]+class="[^"]*s-image[^"]*"[^>]*>', blk)
        if not m_img:
            continue
        tag = m_img.group(0)
        m_src = re.search(r'src="(https://m\.media-amazon\.com/images/I/[^"]+)"', tag)
        m_alt = re.search(r'alt="([^"]*)"', tag)
        if not m_src:
            continue
        src = m_src.group(1)
        alt = html.unescape(m_alt.group(1)) if m_alt else ""
        hires = re.sub(r'\._[^.]+\.(jpg|jpeg|png|webp)$', '._AC_SX679_.jpg', src)
        score = _score_candidate(product_name, alt, hires) - idx * 0.02
        cands.append((score, hires, alt))

    cands.sort(key=lambda x: x[0], reverse=True)
    return cands


def _search_bing_studio_candidates(query: str, product_name: str) -> List[Tuple[float, str, str]]:
    """Query clean product images from Bing Image async endpoint without anti-bot bypass."""
    cands: List[Tuple[float, str, str]] = []
    search_q = f"{query} product white background"
    urls = [
        (
            "https://www.bing.com/images/async?q="
            + urllib.parse.quote_plus(search_q)
            + "&first=1&count=24&qft=+filterui:imagesize-medium+filterui:photo-photo+filterui:color2-FGcls_WHITE"
        ),
        (
            "https://www.bing.com/images/async?q="
            + urllib.parse.quote_plus(f"{query} official studio photo")
            + "&first=1&count=20&qft=+filterui:imagesize-medium+filterui:photo-photo"
        ),
    ]
    seen_urls: Set[str] = set()
    for b_idx, url in enumerate(urls):
        try:
            r = requests.get(
                url,
                impersonate="chrome",
                proxies=PROXIES,
                timeout=15,
                headers={"Accept-Language": "en-US,en;q=0.9"},
            )
            if r.status_code != 200:
                continue
            cards = re.findall(r'class="iusc"[^>]+m="([^"]+)"', r.text)
            for idx, raw_m in enumerate(cards[:20]):
                try:
                    obj = json.loads(html.unescape(raw_m))
                except Exception:
                    continue
                img_url = str(obj.get("murl") or "").strip()
                alt = str(obj.get("t") or "").strip()
                if not img_url.startswith("https://") or img_url in seen_urls:
                    continue
                seen_urls.add(img_url)
                sc = _score_candidate(product_name, alt, img_url) - idx * 0.015 - b_idx * 0.25
                if sc > -0.25:
                    cands.append((sc, img_url, alt))
        except Exception:
            pass
        if len(cands) >= 12:
            break
    cands.sort(key=lambda x: x[0], reverse=True)
    return cands


def _download_and_optimize_image(
    img_url: str,
    dest_path: str,
    is_book: bool = False,
    referer: str = "https://www.amazon.com/",
    existing_hashes: Optional[Dict[int, str]] = None,
    pid: str = "",
    require_white_bg: bool = False,
) -> Tuple[bool, str]:
    try:
        r = requests.get(
            img_url,
            impersonate="chrome",
            proxies=PROXIES,
            timeout=15,
            headers={"Referer": referer} if referer else {},
        )
        if r.status_code != 200 or len(r.content) < 2500:
            return False, f"http_{r.status_code}_len_{len(r.content)}"
        im = Image.open(io.BytesIO(r.content))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")
        if im.mode == "RGBA":
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[3])
            im = bg

        ok_hygiene, reason = validate_studio_image(
            im, is_book=is_book, require_white_bg=require_white_bg
        )
        if not ok_hygiene:
            return False, f"rejected:{reason}"

        im.thumbnail((480, 480), Image.Resampling.LANCZOS)
        dhash = compute_dhash(im)
        if existing_hashes is not None:
            for prev_hash, prev_pid in existing_hashes.items():
                if prev_pid != pid and hamming_distance(dhash, prev_hash) <= 2:
                    return False, f"duplicate_image_of:{prev_pid}"

        tmp_path = dest_path + ".tmp"
        im.save(tmp_path, format="WEBP", quality=82, method=4)
        os.replace(tmp_path, dest_path)
        if os.path.exists(dest_path) and os.path.getsize(dest_path) > 1500:
            if existing_hashes is not None:
                existing_hashes[dhash] = pid
            return True, "ok"
        return False, "output_too_small"
    except Exception as e:
        return False, f"exc:{str(e)[:40]}"


def fetch_one_product_image(
    item: Dict[str, Any],
    force: bool = False,
    existing_hashes: Optional[Dict[int, str]] = None,
) -> Tuple[str, bool, str]:
    """Fetch and validate a real studio WebP image for a single catalog item."""
    global _AMZ_CHALLENGED
    pid = item["id"]
    name = item["en"]["name"]
    url = item["url"]
    is_book = item.get("category") == "book"
    dest_path = os.path.join(OUT_DIR, f"{pid}.webp")

    if not force and os.path.exists(dest_path) and os.path.getsize(dest_path) > 1800:
        return pid, True, "cached"

    # 1. Books: fast deterministic official publisher / OpenLibrary cover sources first
    isbn13 = str(item.get("isbn13") or "").replace("-", "").strip()
    isbn10_m = re.search(r"/dp/([A-Z0-9]{10})", url)
    isbn10 = isbn10_m.group(1) if isbn10_m else ""

    if is_book:
        if isbn13:
            orel_url = f"https://learning.oreilly.com/library/cover/{isbn13}/400w/"
            ok, _reason = _download_and_optimize_image(
                orel_url, dest_path, is_book=True, referer="https://learning.oreilly.com/",
                existing_hashes=existing_hashes, pid=pid,
            )
            if ok:
                return pid, True, "oreilly_cdn"
        if isbn10:
            ol_url = f"https://covers.openlibrary.org/b/isbn/{isbn10}-L.jpg?default=false"
            ok, _reason = _download_and_optimize_image(
                ol_url, dest_path, is_book=True, referer="https://openlibrary.org/",
                existing_hashes=existing_hashes, pid=pid,
            )
            if ok:
                return pid, True, "openlibrary"

    # 2. Amazon DP/Search (only if not challenged in this run)
    clean_q = re.sub(r"\([^)]*\)", "", name).strip()
    with _AMZ_LOCK:
        amz_blocked = _AMZ_CHALLENGED

    if not amz_blocked:
        queries = [url, "https://www.amazon.com/s?k=" + urllib.parse.quote_plus(clean_q)]
        for target_url in queries:
            try:
                time.sleep(random.uniform(0.25, 0.7))
                r = requests.get(
                    target_url,
                    impersonate="chrome",
                    proxies=PROXIES,
                    timeout=18,
                    headers={"Accept-Language": "en-US,en;q=0.9"},
                )
                if r.status_code == 200:
                    if _is_amazon_challenged(r.text):
                        with _AMZ_LOCK:
                            _AMZ_CHALLENGED = True
                        break
                    cands = _extract_amz_candidates(r.text, target_url, name)
                    for _score, img_url, alt in cands[:4]:
                        ok, _r = _download_and_optimize_image(
                            img_url, dest_path, is_book=is_book,
                            existing_hashes=existing_hashes, pid=pid,
                        )
                        if ok:
                            return pid, True, f"amz:{alt[:35]}"
            except Exception:
                pass

    # 3. Clean Bing studio product search fallback (respecting white-border & dHash hygiene)
    bing_q = f"{clean_q} book cover" if is_book else clean_q
    bing_cands = _search_bing_studio_candidates(bing_q, name)
    for require_white in ([False] if is_book else [True, False]):
        for sc, img_url, alt in bing_cands[:12]:
            if sc < -0.1:
                continue
            ok, _r = _download_and_optimize_image(
                img_url, dest_path, is_book=is_book, referer="https://www.bing.com/",
                existing_hashes=existing_hashes, pid=pid, require_white_bg=require_white,
            )
            if ok:
                return pid, True, f"bing:{alt[:35]}"

    return pid, False, "failed"


def _load_existing_hashes(exclude_ids: Set[str]) -> Dict[int, str]:
    hashes: Dict[int, str] = {}
    if not os.path.isdir(OUT_DIR):
        return hashes
    for fn in os.listdir(OUT_DIR):
        if not fn.endswith(".webp"):
            continue
        pid = fn[:-5]
        if pid in exclude_ids:
            continue
        p = os.path.join(OUT_DIR, fn)
        try:
            with Image.open(p) as im:
                hashes[compute_dhash(im)] = pid
        except Exception:
            continue
    return hashes


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch & validate studio product images")
    parser.add_argument("--force", action="store_true", help="Re-fetch images even if cached")
    parser.add_argument("--ids", default="", help="Comma-separated product IDs to target")
    parser.add_argument("--workers", type=int, default=4, help="Parallel fetch workers")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        items: List[Dict[str, Any]] = json.load(f)

    target_ids: Set[str] = {s.strip() for s in args.ids.split(",") if s.strip()}
    targets = [it for it in items if not target_ids or it["id"] in target_ids]
    existing_hashes = _load_existing_hashes({it["id"] for it in targets} if args.force else set())

    total = len(targets)
    print(f"[INFO] Image sync for {total} products (force={args.force}, proxy={PROXIES})...")

    ok_count = 0
    failed: List[str] = []

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {
            pool.submit(fetch_one_product_image, it, args.force or bool(target_ids), existing_hashes): it
            for it in targets
        }
        for idx, fut in enumerate(as_completed(futs), 1):
            pid, ok, info = fut.result()
            if ok:
                ok_count += 1
            else:
                failed.append(pid)
            if idx % 20 == 0 or idx == total or not ok or target_ids:
                print(f"[{idx}/{total}] {pid}: {'OK' if ok else 'FAIL'} ({info})")

    for it in items:
        pid = it["id"]
        rel_img = f"/images/products/{pid}.webp"
        if os.path.exists(os.path.join(OUT_DIR, f"{pid}.webp")):
            it["image"] = rel_img

    with open(CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

    print(f"[DONE] Real product photos ready: {ok_count}/{total}, failed: {len(failed)}")
    if failed:
        print("[WARN] Failed IDs:", failed)


if __name__ == "__main__":
    main()
