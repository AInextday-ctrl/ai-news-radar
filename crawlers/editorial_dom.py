#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
Shared Editorial DOM, Media Localization & Anti-Pollution Engine
=============================================================================
Reusable, thread-safe helper layer for dedicated editorial crawlers:
- Multi-tier HTTP/TLS fetching (`curl_cffi` -> `requests` -> Wayback Machine CDX)
- Google News redirect decoding (supports `googlenewsdecoder` + direct HTML/HTTP redirect)
- Bidirectional `<meta>`, JSON-LD (`NewsArticle`/`Article`), and DOM extraction
- Pure-Python & `selectolax` fallback HTML paragraph parsing
- Strict editorial purity gating via `crawlers.content_filters`
- Cover image validation & localization into `public/images/<prefix>_<hash>.jpg`
=============================================================================
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import socket
import threading
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote, urljoin, urlparse

from .content_filters import (
    clean_article_paragraphs,
    detect_low_value_roundup_or_promo,
    has_paywall_or_truncation_noise,
    is_ad_or_promo_image,
    is_editorial_noise_or_watermark,
    is_newsletter_or_promo_noise,
    is_paywall_or_login_noise,
    is_photo_caption_or_credit,
    strip_glued_editorial_prefixes,
)

try:
    from curl_cffi import requests as cffi_requests

    HAS_CURL_CFFI = True
except ImportError:
    cffi_requests = None
    HAS_CURL_CFFI = False

try:
    import requests

    HAS_REQUESTS = True
except ImportError:
    requests = None
    HAS_REQUESTS = False

try:
    from selectolax.lexbor import LexborHTMLParser

    HAS_SELECTOLAX = True
except ImportError:
    LexborHTMLParser = None
    HAS_SELECTOLAX = False

try:
    import googlenewsdecoder as _gnews_dec
except ImportError:
    _gnews_dec = None


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
PUBLIC_IMAGES_DIR = os.path.join(ROOT_DIR, "public", "images")

DEFAULT_PROXIES = ["http://127.0.0.1:7890", "http://127.0.0.1:7897"]

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

AUDIO_ONLY_IFRAME_DOMAINS = (
    "simplecast.com",
    "open.spotify.com",
    "megaphone.fm",
    "omny.fm",
    "podcasts.apple.com",
    "soundcloud.com",
)

BAD_COVER_TOKENS = (
    "unsplash.com",
    "placeholder",
    "icon",
    "pixel",
    "avatar",
    "favicon",
    "og-default",
    "1x1",
    "spacer",
    "default-image",
    "author-profile",
    "headshot",
    "staff-photo",
    "googleusercontent.com",
    "pml.png",
    "brand-logo",
    "site-logo",
)

_CACHE_LOCK = threading.Lock()


def get_proxies() -> Optional[Dict[str, str]]:
    """Return working proxy mapping when local proxy/env proxy is reachable."""
    env_p = (
        os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("HTTP_PROXY")
        or os.environ.get("http_proxy")
    )
    if env_p:
        return {"http": env_p, "https": env_p}
    for candidate in DEFAULT_PROXIES:
        try:
            host_port = candidate.replace("http://", "").replace("https://", "")
            host, port_str = host_port.split(":", 1)
            with socket.create_connection((host, int(port_str)), timeout=0.35):
                return {"http": candidate, "https": candidate}
        except Exception:
            continue
    return None


def resolve_google_news_url(url: str, proxies: Optional[Dict[str, str]] = None) -> str:
    """Resolve `news.google.com` redirect links to authentic publisher URLs."""
    if not url or "news.google.com" not in url.lower():
        return url
    clean = url.split("#")[0].strip()
    if _gnews_dec is not None:
        for fn_name in ("gnewsdecoder", "new_decoderv1"):
            fn = getattr(_gnews_dec, fn_name, None)
            if fn is None:
                continue
            try:
                res = fn(clean, interval=0.1) if fn_name == "new_decoderv1" else fn(clean)
                if isinstance(res, dict) and (res.get("status") or res.get("success")):
                    dec_u = res.get("decoded_url") or res.get("url")
                    if dec_u and "news.google.com" not in dec_u.lower():
                        return str(dec_u).strip()
            except Exception:
                continue
    if HAS_REQUESTS:
        try:
            r = requests.get(
                clean,
                headers=DEFAULT_HEADERS,
                proxies=proxies,
                timeout=10,
                allow_redirects=True,
            )
            if r.url and "news.google.com" not in r.url.lower():
                return r.url.split("#")[0].strip()
            m_href = re.search(
                r'<a[^>]+href=["\'](https?://(?!news\.google\.com|policies\.google\.com)[^"\']+)["\']',
                r.text or "",
                re.I,
            )
            if m_href:
                return html.unescape(m_href.group(1)).strip()
        except Exception:
            pass
    return url


def canonicalize_url(url: str) -> str:
    """Normalize article URL by dropping fragments and common UTM tracking params."""
    if not url:
        return ""
    u = url.split("#")[0].strip()
    parsed = urlparse(u)
    if not parsed.query:
        return u.rstrip("/")
    kept = [
        part
        for part in parsed.query.split("&")
        if part and not part.lower().startswith(("utm_", "fbclid=", "gclid=", "mc_cid=", "mc_eid=", "guccounter="))
    ]
    base = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
    return f"{base}?{'&'.join(kept)}" if kept else base


def load_disk_cache(cache_file: str) -> Dict[str, Dict[str, Any]]:
    """Safely load a per-crawler JSON disk cache dict."""
    if not os.path.exists(cache_file):
        return {}
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_disk_cache(cache_file: str, data: Dict[str, Dict[str, Any]], max_entries: int = 1200) -> None:
    """Persist per-crawler JSON disk cache compactly under a lock."""
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    with _CACHE_LOCK:
        trimmed = data
        if len(data) > max_entries:
            keys = list(data.keys())[-max_entries:]
            trimmed = {k: data[k] for k in keys}
        tmp = f"{cache_file}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(trimmed, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, cache_file)
        except Exception:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass


def is_valid_editorial_image(
    img_url: Optional[str],
    extra_bad_tokens: Tuple[str, ...] = (),
    context_text: str = "",
) -> bool:
    """Return True if candidate URL looks like a genuine article image (not avatar/logo/ad)."""
    if not img_url or not isinstance(img_url, str):
        return False
    u = img_url.strip()
    if u.startswith("/images/"):
        return True
    if not u.startswith(("http://", "https://")):
        return False
    low = u.lower()
    if any(tok in low for tok in BAD_COVER_TOKENS) or any(tok in low for tok in extra_bad_tokens):
        return False
    if re.search(r"(?:[?&](?:w|width|h|height)=(?:[1-9]\d?|1[0-5]\d)\b|-\d{2,3}x\d{2,3}\.)", low):
        # Reject explicit tiny thumbnails (< 160px) or cropped WP avatar thumbnails
        if re.search(r"-(?:44x44|48x48|64x64|80x80|96x96|100x100|120x120|150x150)\.", low):
            return False
        if re.search(r"[?&](?:w|width)=(?:[1-9]\d?|1[0-4]\d)(?:&|$)", low):
            return False
    if is_ad_or_promo_image(u, context_text=context_text):
        return False
    return True


def is_valid_editorial_image_bytes(raw_bytes: Optional[bytes], img_url: str = "") -> bool:
    """Validate downloaded image bytes are genuine editorial photography (reject tiny icons, ribbons, and flat white logos)."""
    if not raw_bytes or len(raw_bytes) < 8000:
        return False
    head = raw_bytes[:64].lstrip()
    if head.startswith((b"<html", b"<!DOCTYPE", b"<svg", b"{")):
        return False
    try:
        from io import BytesIO
        from PIL import Image

        with Image.open(BytesIO(raw_bytes)) as im:
            w, h = im.size
            if w < 320 or h < 180:
                return False
            if img_url and is_ad_or_promo_image(img_url, width=w, height=h):
                return False
            ratio = w / float(max(1, h))
            if ratio > 3.2 or ratio < 0.45:
                return False
            bpp = len(raw_bytes) / float(max(1, w * h))
            if bpp < 0.008:
                return False
            if bpp < 0.022 and len(raw_bytes) < 13000:
                thumb = im.convert("RGB").resize((32, 32))
                pixels = list(thumb.getdata()) if hasattr(thumb, "getdata") else []
                if pixels:
                    near_white = sum(1 for r, g, b in pixels if r > 240 and g > 240 and b > 240) / len(pixels)
                    if near_white >= 0.72:
                        return False
    except Exception:
        return False
    return True


def localize_cover_image(
    img_url: Optional[str],
    prefix: str,
    proxies: Optional[Dict[str, str]] = None,
    referer: Optional[str] = None,
    strict_local: bool = False,
) -> Optional[str]:
    """Download external image into `public/images/<prefix>_<hash>.jpg`, returning `/images/...`."""
    if not img_url:
        return None
    u = html.unescape(img_url.strip())
    if u.startswith("/images/"):
        return u
    if not u.startswith(("http://", "https://")) or not is_valid_editorial_image(u):
        return None

    os.makedirs(PUBLIC_IMAGES_DIR, exist_ok=True)
    digest = hashlib.md5(u.encode("utf-8")).hexdigest()[:12]
    filename = f"{prefix}_{digest}.jpg"
    local_path = os.path.join(PUBLIC_IMAGES_DIR, filename)
    public_url = f"/images/{filename}"

    if os.path.exists(local_path):
        try:
            with open(local_path, "rb") as f:
                cached_bytes = f.read()
            if is_valid_editorial_image_bytes(cached_bytes, u):
                return public_url
            os.remove(local_path)
        except Exception:
            pass

    headers = dict(DEFAULT_HEADERS)
    headers["Accept"] = "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"
    if referer:
        headers["Referer"] = referer

    raw_bytes: Optional[bytes] = None
    if HAS_CURL_CFFI:
        for imp in ("chrome124", "safari17_2_ios"):
            try:
                r = cffi_requests.get(u, impersonate=imp, headers=headers, proxies=proxies, timeout=14, allow_redirects=True)
                if r.status_code == 200 and r.content:
                    ct = (r.headers.get("content-type") or "").lower()
                    if "html" not in ct and "xml" not in ct:
                        raw_bytes = r.content
                        break
            except Exception:
                continue
    if raw_bytes is None and HAS_REQUESTS:
        try:
            r = requests.get(u, headers=headers, proxies=proxies, timeout=14, allow_redirects=True)
            if r.status_code == 200 and r.content:
                ct = (r.headers.get("content-type") or "").lower()
                if "html" not in ct and "xml" not in ct:
                    raw_bytes = r.content
        except Exception:
            pass

    if raw_bytes is not None:
        if not is_valid_editorial_image_bytes(raw_bytes, u):
            return None
        try:
            with open(local_path, "wb") as f:
                f.write(raw_bytes)
            return public_url
        except Exception:
            pass
    return None if strict_local else u


def fetch_html_multi_tier(
    url: str,
    proxies: Optional[Dict[str, str]] = None,
    min_len: int = 3500,
    use_wayback: bool = True,
) -> Tuple[Optional[str], str]:
    """Fetch HTML across `curl_cffi` TLS impersonation -> `requests` -> Wayback Machine CDX."""
    if HAS_CURL_CFFI:
        for imp in ("chrome124", "safari17_2_ios", "chrome110"):
            try:
                r = cffi_requests.get(
                    url,
                    impersonate=imp,
                    headers=DEFAULT_HEADERS,
                    proxies=proxies,
                    timeout=18,
                    allow_redirects=True,
                )
                if r.status_code == 200 and len(r.text) >= min_len:
                    low = r.text[:2500].lower()
                    if "just a moment..." not in low and "enable javascript and cookies" not in low:
                        return r.text, f"direct_{imp}"
            except Exception:
                continue

    if HAS_REQUESTS:
        try:
            r = requests.get(url, headers=DEFAULT_HEADERS, proxies=proxies, timeout=16, allow_redirects=True)
            if r.status_code == 200 and len(r.text) >= min_len:
                low = r.text[:2500].lower()
                if "just a moment..." not in low and "enable javascript and cookies" not in low:
                    return r.text, "direct_requests"
        except Exception:
            pass

    if use_wayback and HAS_REQUESTS:
        clean_u = url.split("?")[0]
        try:
            cdx_url = (
                f"https://web.archive.org/cdx/search/cdx?url={quote(clean_u, safe='')}"
                "&output=json&limit=2&filter=statuscode:200&collapse=digest"
            )
            cr = requests.get(cdx_url, proxies=proxies, timeout=10, headers={"User-Agent": DEFAULT_HEADERS["User-Agent"]})
            if cr.status_code == 200:
                rows = cr.json()
                if isinstance(rows, list) and len(rows) > 1:
                    ts, orig = rows[-1][1], rows[-1][2]
                    wr = requests.get(
                        f"https://web.archive.org/web/{ts}id_/{orig}",
                        proxies=proxies,
                        timeout=18,
                        headers={"User-Agent": DEFAULT_HEADERS["User-Agent"]},
                    )
                    if wr.status_code == 200 and len(wr.text) >= min_len:
                        return wr.text, "wayback_cdx"
        except Exception:
            pass

    return None, "failed"


def clean_text_fragment(raw: str) -> str:
    """Normalize whitespace and decode HTML entities cleanly."""
    if not raw:
        return ""
    t = html.unescape(raw)
    t = t.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _extract_meta_bidirectional(html_text: str, key: str, attr_names: Tuple[str, ...] = ("property", "name")) -> str:
    """Match meta tag regardless of attribute order (`property=... content=...` or `content=... property=...`)."""
    attr_pat = "|".join(attr_names)
    key_esc = re.escape(key)
    p1 = re.search(
        rf'<meta[^>]+(?:{attr_pat})=["\']{key_esc}["\'][^>]+content=["\']([^"\']+)["\']',
        html_text,
        re.I,
    )
    if p1:
        return clean_text_fragment(p1.group(1))
    p2 = re.search(
        rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:{attr_pat})=["\']{key_esc}["\']',
        html_text,
        re.I,
    )
    if p2:
        return clean_text_fragment(p2.group(1))
    return ""


def _walk_json_ld_nodes(obj: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(obj, dict):
        yield obj
        if isinstance(obj.get("@graph"), list):
            for child in obj["@graph"]:
                yield from _walk_json_ld_nodes(child)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk_json_ld_nodes(item)


def _extract_image_from_ld(img_val: Any, base_url: str) -> Optional[str]:
    if isinstance(img_val, str):
        u = urljoin(base_url, img_val.strip())
        return u if is_valid_editorial_image(u) else None
    if isinstance(img_val, dict):
        for k in ("url", "contentUrl", "thumbnailUrl"):
            v = img_val.get(k)
            if isinstance(v, str) and v.strip():
                u = urljoin(base_url, v.strip())
                if is_valid_editorial_image(u):
                    return u
    if isinstance(img_val, list):
        for item in img_val:
            u = _extract_image_from_ld(item, base_url)
            if u:
                return u
    return None


def _extract_authors_from_ld(auth_val: Any) -> str:
    names: List[str] = []
    if isinstance(auth_val, str) and auth_val.strip():
        names.append(clean_text_fragment(auth_val))
    elif isinstance(auth_val, dict) and auth_val.get("name"):
        names.append(clean_text_fragment(str(auth_val["name"])))
    elif isinstance(auth_val, list):
        for a in auth_val:
            if isinstance(a, dict) and a.get("name"):
                names.append(clean_text_fragment(str(a["name"])))
            elif isinstance(a, str) and a.strip():
                names.append(clean_text_fragment(a))
    dedup: List[str] = []
    for n in names:
        if n and n not in dedup:
            dedup.append(n)
    return ", ".join(dedup)


def extract_json_ld_metadata(html_text: str, base_url: str) -> Dict[str, Any]:
    """Extract headline, author, datePublished, description, image, and articleBody from JSON-LD."""
    meta: Dict[str, Any] = {
        "title": "",
        "author": "",
        "published_at": "",
        "summary": "",
        "cover_image": None,
        "article_body": "",
    }
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_text, re.I | re.S):
        raw_j = (m.group(1) or "").strip()
        if not raw_j:
            continue
        try:
            parsed = json.loads(raw_j)
        except Exception:
            continue
        for node in _walk_json_ld_nodes(parsed):
            n_type = node.get("@type")
            types = [n_type] if isinstance(n_type, str) else (n_type if isinstance(n_type, list) else [])
            if not any(t in ("Article", "NewsArticle", "BlogPosting", "ReportageNewsArticle", "AnalysisNewsArticle", "WebPage") for t in types):
                continue
            if not meta["title"] and node.get("headline"):
                meta["title"] = clean_text_fragment(str(node["headline"]))
            if not meta["author"] and node.get("author"):
                meta["author"] = _extract_authors_from_ld(node["author"])
            if not meta["published_at"] and node.get("datePublished"):
                meta["published_at"] = str(node["datePublished"]).strip()
            if not meta["summary"] and node.get("description"):
                meta["summary"] = clean_text_fragment(str(node["description"]))
            if not meta["cover_image"] and node.get("image"):
                meta["cover_image"] = _extract_image_from_ld(node["image"], base_url)
            if not meta["article_body"] and isinstance(node.get("articleBody"), str):
                meta["article_body"] = clean_text_fragment(node["articleBody"])
    return meta


def clean_editorial_paragraph(
    raw_txt: str,
    extra_noise_phrases: Iterable[str] = (),
    extra_strip_patterns: Iterable[str] = (),
) -> str:
    """Clean one candidate paragraph using glued prefix stripping + source/global noise rules."""
    t = clean_text_fragment(raw_txt)
    if not t:
        return ""
    for pat in extra_strip_patterns:
        t = re.sub(pat, "", t, flags=re.I).strip()
    t = strip_glued_editorial_prefixes(t)
    if not t or len(t) < 18:
        return ""
    low = t.lower()
    if any(np.lower() in low for np in extra_noise_phrases):
        if len(t) < 320:
            return ""
    if (
        is_newsletter_or_promo_noise(t)
        or is_paywall_or_login_noise(t)
        or is_photo_caption_or_credit(t)
        or is_editorial_noise_or_watermark(t)
    ):
        return ""
    return t


def extract_structured_article(
    html_text: str,
    url: str,
    source_name: str,
    domain: str,
    body_selectors: Tuple[str, ...],
    title_suffix_patterns: Tuple[str, ...] = (),
    extra_noise_phrases: Tuple[str, ...] = (),
    extra_strip_patterns: Tuple[str, ...] = (),
    decompose_selectors: Tuple[str, ...] = (),
    stop_phrases: Tuple[str, ...] = (),
    bad_image_tokens: Tuple[str, ...] = (),
    extra_paragraphs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Unified structured extractor combining meta tags, JSON-LD, DOM order, and content filters."""
    ld = extract_json_ld_metadata(html_text, url)
    og_title = _extract_meta_bidirectional(html_text, "og:title") or _extract_meta_bidirectional(html_text, "twitter:title")
    og_desc = _extract_meta_bidirectional(html_text, "og:description") or _extract_meta_bidirectional(html_text, "description", ("name",))
    og_img = (
        _extract_meta_bidirectional(html_text, "og:image")
        or _extract_meta_bidirectional(html_text, "og:image:secure_url")
        or _extract_meta_bidirectional(html_text, "twitter:image")
        or _extract_meta_bidirectional(html_text, "twitter:image:src")
    )
    meta_author = _extract_meta_bidirectional(html_text, "author", ("name",)) or _extract_meta_bidirectional(html_text, "byl", ("name",))
    meta_pub = (
        _extract_meta_bidirectional(html_text, "article:published_time")
        or _extract_meta_bidirectional(html_text, "og:published_time")
        or _extract_meta_bidirectional(html_text, "pubdate", ("name",))
    )

    resolved_title = ld["title"] or og_title
    resolved_author = ld["author"] or meta_author or source_name
    resolved_pub = ld["published_at"] or meta_pub or None
    resolved_summary = ld["summary"] or og_desc

    cover_cand: Optional[str] = None
    for raw_c in (og_img, ld["cover_image"]):
        if raw_c:
            full_c = urljoin(url, raw_c)
            if is_valid_editorial_image(full_c, extra_bad_tokens=bad_image_tokens):
                cover_cand = full_c
                break

    paragraphs: List[str] = []
    subheadings: List[str] = []
    inline_images: List[Dict[str, Any]] = []
    inline_videos: List[Dict[str, Any]] = []
    seen_p = set()
    seen_img_urls = set()

    if HAS_SELECTOLAX and LexborHTMLParser is not None:
        tree = LexborHTMLParser(html_text)
        if not resolved_title:
            h1 = tree.css_first("h1")
            if h1:
                resolved_title = clean_text_fragment(h1.text(separator=" "))
        if not resolved_pub:
            t_node = tree.css_first("time[datetime]")
            if t_node and t_node.attributes.get("datetime"):
                resolved_pub = t_node.attributes["datetime"].strip()

        container = None
        for sel in body_selectors:
            cand = tree.css_first(sel)
            if cand is not None:
                container = cand
                break
        if container is None:
            container = tree.css_first("article") or tree.css_first("main") or tree.body

        if container is not None:
            base_decompose = (
                "script",
                "style",
                "noscript",
                "nav",
                "footer",
                "aside",
                "form",
                "svg",
                "[class*='newsletter']",
                "[class*='subscribe']",
                "[class*='signup']",
                "[class*='advert']",
                "[class*='promo']",
                "[class*='related']",
                "[class*='recirc']",
                "[class*='social']",
                "[class*='share']",
                "[data-testid*='newsletter']",
                "[data-component='rich-link']",
                ".sr-only",
                ".screen-reader-text",
            ) + decompose_selectors
            for dsel in base_decompose:
                try:
                    for bad in container.css(dsel):
                        if bad != container:
                            bad.decompose()
                except Exception:
                    continue

            stopped = False
            for node in container.css("h2, h3, h4, figure, img, video, iframe, p, blockquote, li"):
                if stopped:
                    break
                tag = (node.tag or "").lower()
                if tag in ("p", "blockquote", "li"):
                    anc = node.parent
                    inside_fig = False
                    while anc is not None and anc != container:
                        if (anc.tag or "").lower() in ("figure", "figcaption"):
                            inside_fig = True
                            break
                        anc = anc.parent
                    if inside_fig:
                        continue

                if tag == "figure" or tag == "img":
                    img_node = node if tag == "img" else node.css_first("img")
                    if img_node is not None:
                        raw_src = ""
                        for attr_k in ("data-src", "data-lazy-src", "data-original", "src"):
                            val = (img_node.attributes.get(attr_k) or "").strip()
                            if val and not val.startswith("data:image/"):
                                raw_src = val
                                break
                        if not raw_src and img_node.attributes.get("srcset"):
                            parts = [p.strip().split()[0] for p in img_node.attributes["srcset"].split(",") if p.strip()]
                            if parts:
                                raw_src = parts[-1]
                        if raw_src:
                            full_u = urljoin(url, html.unescape(raw_src))
                            alt_txt = clean_text_fragment(img_node.attributes.get("alt") or "")
                            if is_valid_editorial_image(full_u, extra_bad_tokens=bad_image_tokens, context_text=alt_txt):
                                stem = full_u.split("?")[0].lower()
                                if stem not in seen_img_urls:
                                    seen_img_urls.add(stem)
                                    if not cover_cand:
                                        cover_cand = full_u
                                    else:
                                        inline_images.append(
                                            {
                                                "url": full_u,
                                                "after_para": max(-1, len(paragraphs) - 1),
                                                "caption": alt_txt[:220] if len(alt_txt) >= 5 else "",
                                            }
                                        )
                    continue

                if tag == "iframe":
                    src = html.unescape((node.attributes.get("src") or node.attributes.get("data-src") or "").strip())
                    low_src = src.lower()
                    if any(aud in low_src for aud in AUDIO_ONLY_IFRAME_DOMAINS):
                        continue
                    if "youtube.com/embed/" in low_src or "youtube-nocookie.com/embed/" in low_src or "player.vimeo.com/video/" in low_src:
                        inline_videos.append(
                            {"url": src, "provider": "iframe", "after_para": max(-1, len(paragraphs) - 1)}
                        )
                    continue

                txt = clean_text_fragment(node.text(separator=" "))
                if not txt:
                    continue
                low_txt = txt.lower()
                if any(sp.lower() in low_txt for sp in stop_phrases):
                    stopped = True
                    break

                if tag in ("h2", "h3", "h4"):
                    cleaned_h = clean_editorial_paragraph(txt, extra_noise_phrases=extra_noise_phrases)
                    if cleaned_h and len(cleaned_h) <= 120:
                        subheadings.append(cleaned_h)
                        hk = f"h:{cleaned_h.lower()}"
                        if hk not in seen_p:
                            seen_p.add(hk)
                            paragraphs.append(f"### {cleaned_h}")
                    continue

                if tag == "li" and len(txt) < 35:
                    continue

                cp = clean_editorial_paragraph(
                    txt,
                    extra_noise_phrases=extra_noise_phrases,
                    extra_strip_patterns=extra_strip_patterns,
                )
                if cp and len(cp) >= 22:
                    pk = cp.lower()[:120]
                    if pk not in seen_p:
                        seen_p.add(pk)
                        paragraphs.append(cp)

    # Fallback: Regex <p> extraction if selectolax unavailable or found < 2 paras
    if len(paragraphs) < 2:
        scope_m = re.search(r"<article[^>]*>(.*?)</article>", html_text, re.I | re.S)
        scope = scope_m.group(1) if scope_m else html_text
        for pm in re.findall(r"<p[^>]*>(.*?)</p>", scope, re.I | re.S):
            raw_p = re.sub(r"<[^>]+>", " ", pm)
            cp = clean_editorial_paragraph(
                raw_p,
                extra_noise_phrases=extra_noise_phrases,
                extra_strip_patterns=extra_strip_patterns,
            )
            if cp and len(cp) >= 22:
                pk = cp.lower()[:120]
                if pk not in seen_p:
                    seen_p.add(pk)
                    paragraphs.append(cp)

    # Extra source-supplied paragraphs (e.g. __NEXT_DATA__ or JSON-LD articleBody)
    if len(paragraphs) < 2 and extra_paragraphs:
        for ep in extra_paragraphs:
            cp = clean_editorial_paragraph(
                ep,
                extra_noise_phrases=extra_noise_phrases,
                extra_strip_patterns=extra_strip_patterns,
            )
            if cp and len(cp) >= 22:
                pk = cp.lower()[:120]
                if pk not in seen_p:
                    seen_p.add(pk)
                    paragraphs.append(cp)

    if len(paragraphs) < 2 and ld["article_body"]:
        for sent_chunk in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", ld["article_body"]):
            cp = clean_editorial_paragraph(
                sent_chunk,
                extra_noise_phrases=extra_noise_phrases,
                extra_strip_patterns=extra_strip_patterns,
            )
            if cp and len(cp) >= 25:
                pk = cp.lower()[:120]
                if pk not in seen_p:
                    seen_p.add(pk)
                    paragraphs.append(cp)

    for suf_pat in title_suffix_patterns:
        if resolved_title:
            resolved_title = re.sub(suf_pat, "", resolved_title, flags=re.I).strip()

    paragraphs = clean_article_paragraphs(paragraphs, inline_images=inline_images)
    full_text = "\n\n".join(paragraphs).strip()
    is_paywalled = has_paywall_or_truncation_noise(paragraphs) if paragraphs else False
    flagged, reason = detect_low_value_roundup_or_promo(
        title=resolved_title,
        url=url,
        body=full_text,
        summary=resolved_summary,
    )

    is_substantive = len(paragraphs) >= 2 and len(full_text) >= 240 and not flagged and not is_paywalled
    out: Dict[str, Any] = {
        "url": url,
        "source": source_name,
        "domain": domain,
        "title": resolved_title,
        "summary": resolved_summary,
        "author": resolved_author,
        "published_at": resolved_pub,
        "cover_image": cover_cand,
        "image_url": cover_cand,
        "inline_images": inline_images[:15],
        "inline_videos": inline_videos[:6],
        "subheadings": subheadings,
        "paragraphs": paragraphs,
        "paras_count": len(paragraphs),
        "lead_paragraph": paragraphs[0] if paragraphs else "",
        "full_text": full_text,
        "article_content": full_text,
        "article_content_en": full_text,
        "is_substantive": is_substantive,
        "is_paywalled": is_paywalled,
        "is_filtered_out": flagged,
        "filter_reason": reason if flagged else "",
        "status": "filtered_promo_or_roundup" if flagged else ("success" if is_substantive else "failed"),
    }
    if inline_videos:
        out["has_video"] = True
        out["video_url"] = inline_videos[0]["url"]
    return out


_SYND_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "over", "amid", "after", "that",
    "this", "says", "said", "will", "plans", "plan", "about", "more", "than",
    "have", "been", "being", "their", "they", "what", "when", "where", "how",
    "why", "new", "its", "are", "was", "were", "has", "had", "not", "but", "all",
    "out", "can", "could", "would", "should", "may", "might", "also", "other",
    "news", "stock", "stocks", "market", "markets", "report", "update", "opinion",
    "barrons", "barron", "economist", "marketwatch", "nikkei", "asia", "block",
}

_WIRE_PREFIX_RE = re.compile(
    r"^(?:By\s+[^()\n]{2,60}\s*\((?:Reuters|Bloomberg|AP|Dow\s+Jones|AFP)\)\s*[-–—:]\s*|"
    r"[A-Z][A-Z\s,/.]{1,35}\((?:Reuters|Bloomberg|AP|Dow\s+Jones|AFP)\)\s*[-–—:]\s*|"
    r"\((?:Reuters|Bloomberg|Dow\s+Jones|MarketWatch)\)\s*[-–—:]+\s*)",
    re.I,
)

_SYND_OPEN_HOSTS = (
    "finance.yahoo.com",
    "yahoo.com",
    "msn.com",
    "morningstar.com",
    "marketscreener.com",
    "cnbc.com",
    "investing.com",
    "tradingview.com",
    "benzinga.com",
    "aol.com",
    "coindesk.com",
    "theblock.co",
    "decrypt.co",
    "apnews.com",
    "bbc.com",
    "theguardian.com",
)


def _extract_clean_slug_tokens(url: str, title: str = "") -> List[str]:
    """Build normalized search tokens from title or URL slug (never keeping leading hyphens)."""
    text = (title or "").strip()
    if len(text) < 16 and url:
        path = urlparse(url).path.rstrip("/")
        slug = path.split("/")[-1] if path else ""
        slug = re.sub(r"\.(?:html?|php|aspx)$", "", slug, flags=re.I)
        slug = re.sub(r"-[a-f0-9]{6,}$", "", slug, flags=re.I)
        slug = re.sub(r"^-+|-+$", "", slug)
        text = re.sub(r"[-_]+", " ", slug).strip()
    raw_words = re.findall(r"[A-Za-z0-9]{3,}", text.lower())
    out: List[str] = []
    seen = set()
    for w in raw_words:
        if w in _SYND_STOPWORDS or w.isdigit():
            continue
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def fetch_syndication_corroboration(
    url: str,
    title: str = "",
    source_domain: str = "",
    proxies: Optional[Dict[str, str]] = None,
    extra_noise_phrases: Tuple[str, ...] = (),
    bad_image_tokens: Tuple[str, ...] = (),
    min_overlap: float = 0.35,
) -> Dict[str, Any]:
    """
    Entity-verified syndication/corroboration fallback for metered/hard-paywall finance outlets.
    - Enforces >= 35% bidirectional keyword overlap (AGENTS.md §1.7)
    - Strips leading wire agency prefixes (AGENTS.md §1.1)
    - Strips leading hyphens from slugs before search queries (AGENTS.md §1.5)
    """
    out: Dict[str, Any] = {"paragraphs": [], "cover_image": None, "synd_source": "", "synd_url": ""}
    ref_tokens = _extract_clean_slug_tokens(url, title)
    if len(ref_tokens) < 3:
        return out

    query = " ".join(ref_tokens[:7])
    rss_urls = [
        f"https://news.google.com/rss/search?q={quote(query)}&hl=en-US&gl=US&ceid=US:en",
        f"https://www.bing.com/news/search?q={quote(query)}&format=rss",
    ]

    candidates: List[Tuple[int, str, str]] = []
    seen_links = set()
    for rss_u in rss_urls:
        xml_text: Optional[str] = None
        if HAS_CURL_CFFI and cffi_requests is not None:
            try:
                r = cffi_requests.get(rss_u, impersonate="chrome124", headers=DEFAULT_HEADERS, proxies=proxies, timeout=10)
                if r.status_code == 200 and len(r.text) > 300:
                    xml_text = r.text
            except Exception:
                pass
        if not xml_text and HAS_REQUESTS and requests is not None:
            try:
                r = requests.get(rss_u, headers=DEFAULT_HEADERS, proxies=proxies, timeout=10)
                if r.status_code == 200 and len(r.text) > 300:
                    xml_text = r.text
            except Exception:
                pass
        if not xml_text:
            continue

        for item_m in re.finditer(r"<item>(.*?)</item>", xml_text, re.DOTALL | re.I):
            blk = item_m.group(1)
            tm = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", blk, re.DOTALL | re.I)
            lm = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", blk, re.DOTALL | re.I)
            if not tm or not lm:
                continue
            cand_title = html.unescape(tm.group(1)).strip()
            cand_link = html.unescape(lm.group(1)).strip()
            if not cand_link or cand_link in seen_links:
                continue
            # Unwrap Bing News redirect wrapper `url=...`
            if "bing.com/news/apiclick" in cand_link.lower():
                m_real = re.search(r"[?&]url=([^&]+)", cand_link)
                if m_real:
                    from urllib.parse import unquote as _unq
                    cand_link = _unq(m_real.group(1))
            if source_domain and source_domain.lower() in cand_link.lower():
                continue

            cand_tokens = set(_extract_clean_slug_tokens("", cand_title))
            ref_set = set(ref_tokens)
            overlap = len(ref_set & cand_tokens)
            ratio = overlap / max(1, min(len(ref_set), len(cand_tokens) or len(ref_set)))
            if overlap < 2 or ratio < min_overlap:
                continue

            host_bonus = 2 if any(h in cand_link.lower() for h in _SYND_OPEN_HOSTS) else 0
            seen_links.add(cand_link)
            candidates.append((overlap + host_bonus, cand_title, cand_link))

        if candidates:
            break

    candidates.sort(key=lambda x: x[0], reverse=True)
    for _, cand_title, raw_link in candidates[:4]:
        target_u = resolve_google_news_url(raw_link, proxies=proxies) if "news.google.com" in raw_link else raw_link
        if not target_u or "news.google.com" in target_u:
            continue
        if source_domain and source_domain.lower() in target_u.lower():
            continue

        page_html, _ = fetch_html_multi_tier(target_u, proxies=proxies, min_len=2500, use_wayback=False)
        if not page_html:
            continue

        parsed = extract_structured_article(
            html_text=page_html,
            url=target_u,
            source_name=urlparse(target_u).netloc,
            domain=urlparse(target_u).netloc,
            body_selectors=("[itemprop='articleBody']", ".caas-body", ".article-body", "article", "main"),
            extra_noise_phrases=extra_noise_phrases,
            bad_image_tokens=bad_image_tokens,
        )
        raw_paras = parsed.get("paragraphs") or []
        cleaned_paras: List[str] = []
        for p in raw_paras:
            p2 = _WIRE_PREFIX_RE.sub("", p).strip()
            if p2 and len(p2) >= 35 and not is_paywall_or_login_noise(p2):
                cleaned_paras.append(p2)
        cleaned_paras = clean_article_paragraphs(cleaned_paras)
        if len(cleaned_paras) < 3 or has_paywall_or_truncation_noise(cleaned_paras):
            continue

        body_low = " ".join(cleaned_paras).lower()
        body_hits = sum(1 for tok in ref_tokens if tok in body_low)
        body_ratio = body_hits / max(1, len(ref_tokens))
        if body_hits >= min(3, len(ref_tokens)) and body_ratio >= min_overlap:
            out["paragraphs"] = cleaned_paras[:14]
            out["cover_image"] = parsed.get("cover_image")
            out["synd_source"] = urlparse(target_u).netloc
            out["synd_url"] = target_u
            return out

    return out
