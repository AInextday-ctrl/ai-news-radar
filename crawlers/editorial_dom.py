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
    extract_semantic_tokens,
    has_paywall_or_truncation_noise,
    is_ad_or_promo_image,
    is_article_relevant_to_title,
    is_blocked_syndication_target,
    is_cached_article_valid,
    is_editorial_noise_or_watermark,
    is_newsletter_or_promo_noise,
    is_paywall_or_login_noise,
    is_photo_caption_or_credit,
    is_trusted_tier2_syndication_url,
    semantic_overlap_ratio,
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

try:
    import trafilatura as _trafilatura

    HAS_TRAFILATURA = True
except ImportError:
    _trafilatura = None
    HAS_TRAFILATURA = False

try:
    from htmldate import find_date as _htmldate_find_date

    HAS_HTMLDATE = True
except ImportError:
    _htmldate_find_date = None
    HAS_HTMLDATE = False


def extract_verified_html_date(
    html_text: str,
    url: str = "",
    original_date: bool = True,
) -> Optional[str]:
    """Extract normalized YYYY-MM-DD publication/original date via htmldate (graceful no-op if unavailable)."""
    if not HAS_HTMLDATE or _htmldate_find_date is None or not html_text:
        return None
    try:
        found = _htmldate_find_date(
            html_text,
            url=url or None,
            original_date=original_date,
            outputformat="%Y-%m-%d",
        )
        return str(found).strip() if found else None
    except Exception:
        return None


def _extract_expected_date_from_url(url: str) -> Optional[str]:
    """Extract explicit YYYY-MM-DD anchor embedded in publisher article URLs (Bloomberg/NYT/Reuters/etc.)."""
    if not url:
        return None
    m = re.search(r"/(20\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])(?:/|-|$|\?)", url)
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def extract_paragraphs_with_trafilatura(
    html_text: str,
    url: str = "",
    extra_noise_phrases: Iterable[str] = (),
    extra_strip_patterns: Iterable[str] = (),
) -> List[str]:
    """Precision boilerplate-free article body fallback powered by trafilatura (zero browser)."""
    if not HAS_TRAFILATURA or _trafilatura is None or not html_text:
        return []
    try:
        extracted = _trafilatura.extract(
            html_text,
            url=url or None,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
    except Exception:
        return []
    if not extracted:
        return []
    out: List[str] = []
    seen: set = set()
    for line in str(extracted).splitlines():
        cp = clean_editorial_paragraph(
            line,
            extra_noise_phrases=extra_noise_phrases,
            extra_strip_patterns=extra_strip_patterns,
        )
        if cp and len(cp) >= 22:
            pk = cp.lower()[:120]
            if pk not in seen:
                seen.add(pk)
                out.append(cp)
    return out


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
    "art19.com",
    "acast.com",
    "stitcher.com",
)

PLAYABLE_VIDEO_EMBED_PROVIDERS: Tuple[Tuple[str, str], ...] = (
    ("youtube.com/embed/", "youtube"),
    ("youtube-nocookie.com/embed/", "youtube"),
    ("youtube.com/watch", "youtube"),
    ("youtu.be/", "youtube"),
    ("player.vimeo.com/video/", "vimeo"),
    ("vimeo.com/", "vimeo"),
    ("players.brightcove.net/", "brightcove"),
    ("cdn.jwplayer.com/", "jwplayer"),
    ("content.jwplatform.com/", "jwplayer"),
    ("bloomberg.com/multimedia/api/embed", "bloomberg"),
    ("video.wsj.com/", "wsj"),
    ("video-api.wsj.com/", "wsj"),
    ("video.barrons.com/", "barrons"),
    ("video.marketwatch.com/", "marketwatch"),
    ("player.cnbc.com/", "cnbc"),
    ("vplayer.cnbc.com/", "cnbc"),
    ("dailymotion.com/embed/video/", "dailymotion"),
    ("fast.wistia.net/embed/", "wistia"),
    ("play.vidyard.com/", "vidyard"),
    ("streamable.com/e/", "streamable"),
)

_NON_PLAYABLE_VIDEO_NOISE = (
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "taboola.com",
    "outbrain.com",
    "amazon-adsystem.com",
    "preroll",
    "midroll",
    "postroll",
    "/ads/",
    "ad_break",
    "bumper",
    "cookie",
    "consent",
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
    """Safely load a per-crawler JSON disk cache dict, dropping poisoned article entries centrally."""
    if not os.path.exists(cache_file):
        return {}
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        clean_out: Dict[str, Dict[str, Any]] = {}
        for k, v in data.items():
            # Only validate entries shaped like extracted articles (with non-empty paragraphs list)
            if isinstance(v, dict) and isinstance(v.get("paragraphs"), list) and v.get("paragraphs"):
                if not is_cached_article_valid(v, url=str(k or v.get("url") or "")):
                    continue
            clean_out[k] = v
        return clean_out
    except Exception:
        return {}


def save_disk_cache(cache_file: str, data: Dict[str, Dict[str, Any]], max_entries: int = 1200) -> None:
    """Persist per-crawler JSON disk cache compactly and atomically, rejecting poisoned entries."""
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    with _CACHE_LOCK:
        filtered: Dict[str, Dict[str, Any]] = {}
        for k, v in data.items():
            if isinstance(v, dict) and isinstance(v.get("paragraphs"), list) and v.get("paragraphs"):
                if not is_cached_article_valid(v, url=str(k or v.get("url") or "")):
                    continue
            filtered[k] = v
        trimmed = filtered
        if len(filtered) > max_entries:
            keys = list(filtered.keys())[-max_entries:]
            trimmed = {k: filtered[k] for k in keys}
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
    """Validate downloaded image bytes are genuine editorial photography (reject tiny thumbnails, icons, ribbons, and flat white publisher logos)."""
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
            if w < 440 or h < 240:
                return False
            if img_url and img_url.startswith(("http://", "https://", "/images/")) and is_ad_or_promo_image(img_url, width=w, height=h):
                return False
            ratio = w / float(max(1, h))
            if ratio > 3.2 or ratio < 0.45:
                return False
            bpp = len(raw_bytes) / float(max(1, w * h))
            if bpp < 0.008:
                return False
            thumb = im.convert("RGB").resize((64, 64))
            pixels = list(thumb.get_flattened_data()) if hasattr(thumb, "get_flattened_data") else list(thumb.getdata())
            if pixels:
                n_px = float(len(pixels))
                near_white = sum(1 for r, g, b in pixels if r > 238 and g > 238 and b > 238) / n_px
                border = (
                    pixels[:64]
                    + pixels[63 * 64 :]
                    + [pixels[y * 64] for y in range(64)]
                    + [pixels[y * 64 + 63] for y in range(64)]
                )
                border_white = sum(1 for r, g, b in border if r > 238 and g > 238 and b > 238) / float(len(border))
                sat_ratio = sum(1 for r, g, b in pixels if (max(r, g, b) - min(r, g, b)) > 35) / n_px
                # Reject tiny-bpp mostly white banners
                if bpp < 0.022 and len(raw_bytes) < 13000 and near_white >= 0.72:
                    return False
                # Reject square white-bordered corporate logos (e.g. MarineLink 1050x1050 logo)
                if 0.85 <= ratio <= 1.18 and near_white >= 0.65 and border_white >= 0.90:
                    return False
                # Reject wide pure-white monochrome publisher banners/wordmarks (e.g. WSJ masthead, Bloomberg Tax/Gov/Law)
                if near_white >= 0.88 and border_white >= 0.95 and sat_ratio < 0.008:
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


def _pick_best_srcset_url(srcset_raw: str) -> str:
    """Return the highest-resolution URL candidate from an HTML srcset attribute."""
    if not srcset_raw:
        return ""
    best_u = ""
    best_score = -1.0
    for chunk in str(srcset_raw).split(","):
        parts = chunk.strip().split()
        if not parts:
            continue
        u = parts[0].strip()
        if not u or u.startswith("data:"):
            continue
        score = 0.0
        if len(parts) >= 2:
            desc = parts[1].strip().lower()
            m_w = re.match(r"^(\d+)w$", desc)
            m_x = re.match(r"^(\d+(?:\.\d+)?)x$", desc)
            if m_w:
                score = float(m_w.group(1))
            elif m_x:
                score = float(m_x.group(1)) * 1000.0
        if score >= best_score:
            best_score = score
            best_u = u
    return best_u


def classify_playable_video_url(raw_url: Optional[str], base_url: str = "") -> Optional[Dict[str, str]]:
    """Validate and classify a genuinely playable video URL (direct MP4/WebM, HLS/DASH stream, or playable embed)."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    cleaned = html.unescape(raw_url).strip()
    if not cleaned or cleaned.startswith(("data:", "blob:", "javascript:", "about:", "#")):
        return None
    if cleaned.startswith("//"):
        cleaned = f"https:{cleaned}"
    elif base_url and not cleaned.startswith(("http://", "https://")):
        cleaned = urljoin(base_url, cleaned)
    if not cleaned.startswith(("http://", "https://")):
        return None

    low = cleaned.lower()
    if any(aud in low for aud in AUDIO_ONLY_IFRAME_DOMAINS):
        return None
    if any(bad in low for bad in _NON_PLAYABLE_VIDEO_NOISE):
        return None

    path_only = urlparse(cleaned).path.lower()
    if path_only.endswith((".mp4", ".m4v", ".webm")) or "mime=video/mp4" in low or "format=mp4" in low:
        return {"url": cleaned, "type": "mp4", "provider": "direct"}
    if path_only.endswith((".m3u8", ".mpd")) or "format=m3u8" in low:
        return {"url": cleaned, "type": "hls", "provider": "stream"}

    # Normalize YouTube watch/short URLs into clean playable URLs
    m_yt = re.search(r"(?:youtube\.com/watch\?[^#]*v=|youtu\.be/|youtube(?:-nocookie)?\.com/embed/)([A-Za-z0-9_-]{11})", cleaned, re.I)
    if m_yt:
        vid_id = m_yt.group(1)
        return {
            "url": f"https://www.youtube.com/watch?v={vid_id}",
            "embed_url": f"https://www.youtube.com/embed/{vid_id}",
            "type": "embed",
            "provider": "youtube",
        }

    for marker, provider in PLAYABLE_VIDEO_EMBED_PROVIDERS:
        if marker in low:
            return {"url": cleaned, "type": "embed", "provider": provider}
    return None


def _extract_videos_from_json_ld(html_text: str, base_url: str) -> List[Dict[str, Any]]:
    """Extract playable VideoObject entries from JSON-LD scripts (standalone or nested inside NewsArticle)."""
    found: List[Dict[str, Any]] = []
    seen: set = set()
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
            video_nodes: List[Dict[str, Any]] = []
            if any(t in ("VideoObject", "Clip", "BroadcastEvent") for t in types):
                video_nodes.append(node)
            v_field = node.get("video")
            if isinstance(v_field, dict):
                video_nodes.append(v_field)
            elif isinstance(v_field, list):
                video_nodes.extend(x for x in v_field if isinstance(x, dict))

            for vn in video_nodes:
                poster = _extract_image_from_ld(vn.get("thumbnailUrl") or vn.get("thumbnail"), base_url) or ""
                v_title = clean_text_fragment(str(vn.get("name") or ""))[:140]
                for key in ("contentUrl", "embedUrl", "url"):
                    raw_u = vn.get(key)
                    if not isinstance(raw_u, str) or not raw_u.strip():
                        continue
                    info = classify_playable_video_url(raw_u, base_url=base_url)
                    if info and info["url"] not in seen:
                        seen.add(info["url"])
                        rec = dict(info)
                        if poster:
                            rec["poster"] = poster
                        if v_title:
                            rec["title"] = v_title
                        found.append(rec)
                        if info["type"] == "mp4":
                            break
    return found


def extract_article_media(
    html_text: str,
    url: str,
    body_selectors: Tuple[str, ...] = (),
    bad_image_tokens: Tuple[str, ...] = (),
    cover_image: Optional[str] = None,
    max_images: int = 12,
    max_videos: int = 6,
) -> Dict[str, Any]:
    """
    Universal media extractor for ANY crawler (editorial_dom or legacy dedicated crawlers).
    Captures ALL valid article images (excluding avatars/logos/ads) AND ALL playable videos
    (`<video>`/`<source>`, JSON-LD VideoObject, `og:video`, `twitter:player:stream`, playable iframes).
    """
    inline_images: List[Dict[str, Any]] = []
    inline_videos: List[Dict[str, Any]] = []
    seen_imgs: set = set()
    seen_vids: set = set()

    if cover_image:
        seen_imgs.add(str(cover_image).split("?")[0].lower())

    def _add_img(raw_u: str, caption: str = "") -> None:
        if len(inline_images) >= max_images or not raw_u:
            return
        full_u = urljoin(url, html.unescape(raw_u.strip()))
        if not is_valid_editorial_image(full_u, extra_bad_tokens=bad_image_tokens, context_text=caption):
            return
        stem = full_u.split("?")[0].lower()
        if stem in seen_imgs:
            return
        seen_imgs.add(stem)
        inline_images.append({"url": full_u, "caption": caption[:220] if len(caption) >= 5 else ""})

    def _add_vid(raw_u: str, poster: str = "", title: str = "") -> None:
        if len(inline_videos) >= max_videos or not raw_u:
            return
        info = classify_playable_video_url(raw_u, base_url=url)
        if not info or info["url"] in seen_vids:
            return
        seen_vids.add(info["url"])
        rec = dict(info)
        if poster and is_valid_editorial_image(urljoin(url, poster), extra_bad_tokens=bad_image_tokens):
            rec["poster"] = urljoin(url, poster)
        if title:
            rec["title"] = title[:140]
        inline_videos.append(rec)

    if not html_text:
        return {"inline_images": [], "inline_videos": [], "video_url": None, "has_video": False}

    # 1. JSON-LD VideoObject & image lists
    for vrec in _extract_videos_from_json_ld(html_text, url):
        if len(inline_videos) < max_videos and vrec["url"] not in seen_vids:
            seen_vids.add(vrec["url"])
            inline_videos.append(vrec)

    # 2. OpenGraph / Twitter playable video meta tags
    for meta_k in ("og:video:secure_url", "og:video:url", "og:video", "twitter:player:stream", "twitter:player"):
        mv = _extract_meta_bidirectional(html_text, meta_k)
        if mv:
            _add_vid(mv)

    # 3. DOM extraction scoped to article body (prevents sidebar/related noise!)
    if HAS_SELECTOLAX and LexborHTMLParser is not None:
        try:
            tree = LexborHTMLParser(html_text)
            container = None
            for sel in body_selectors:
                cand = tree.css_first(sel)
                if cand is not None:
                    container = cand
                    break
            if container is None:
                container = tree.css_first("article") or tree.css_first("main") or tree.body
            if container is not None:
                # Remove ad/related/recirc containers before scanning media
                for dsel in (
                    "nav", "footer", "aside", "[class*='related']", "[class*='recirc']",
                    "[class*='advert']", "[class*='promo']", "[class*='newsletter']",
                    "[class*='recommend']", "[class*='sidebar']",
                ):
                    try:
                        for bad in container.css(dsel):
                            if bad != container:
                                bad.decompose()
                    except Exception:
                        continue

                for node in container.css("picture, figure, img, video, iframe"):
                    tag = (node.tag or "").lower()
                    if tag == "picture":
                        src_node = node.css_first("source[srcset]")
                        img_node = node.css_first("img")
                        best_u = _pick_best_srcset_url(src_node.attributes.get("srcset") or "") if src_node else ""
                        alt_txt = clean_text_fragment(img_node.attributes.get("alt") or "") if img_node else ""
                        if best_u:
                            _add_img(best_u, alt_txt)
                    elif tag in ("figure", "img"):
                        if tag == "img" and node.parent is not None and (node.parent.tag or "").lower() == "picture":
                            if node.parent.css_first("source[srcset]") is not None:
                                continue
                        img_node = node if tag == "img" else node.css_first("img")
                        if img_node is None:
                            continue
                        raw_src = _pick_best_srcset_url(img_node.attributes.get("srcset") or img_node.attributes.get("data-srcset") or "")
                        if not raw_src:
                            for attr_k in ("data-src", "data-lazy-src", "data-original", "src"):
                                val = (img_node.attributes.get(attr_k) or "").strip()
                                if val and not val.startswith("data:image/"):
                                    raw_src = val
                                    break
                        alt_txt = clean_text_fragment(img_node.attributes.get("alt") or "")
                        if tag == "figure" and not alt_txt:
                            fc = node.css_first("figcaption")
                            if fc:
                                alt_txt = clean_text_fragment(fc.text(separator=" "))
                        if raw_src:
                            _add_img(raw_src, alt_txt)
                    elif tag == "video":
                        poster = (node.attributes.get("poster") or "").strip()
                        vsrc = (node.attributes.get("src") or node.attributes.get("data-src") or "").strip()
                        if vsrc:
                            _add_vid(vsrc, poster=poster)
                        for s_node in node.css("source"):
                            su = (s_node.attributes.get("src") or s_node.attributes.get("data-src") or "").strip()
                            if su:
                                _add_vid(su, poster=poster)
                    elif tag == "iframe":
                        isrc = (node.attributes.get("src") or node.attributes.get("data-src") or "").strip()
                        if isrc:
                            _add_vid(isrc)
        except Exception:
            pass

    # 4. Direct MP4/M3U8 playable stream scan inside structured JSON/video tags (strict noise filter)
    if len(inline_videos) < max_videos:
        for vm in re.finditer(r'(?:contentUrl|mp4Url|hlsUrl|videoUrl|streamUrl|src)["\']?\s*[:=]\s*["\'](https?://[^"\'\s<>]+?\.(?:mp4|m3u8)(?:\?[^"\'\s<>]*)?)["\']', html_text, re.I):
            _add_vid(vm.group(1).replace("\\/", "/"))

    # Prefer direct MP4 -> HLS -> embed when selecting primary video_url
    type_rank = {"mp4": 0, "hls": 1, "embed": 2}
    inline_videos.sort(key=lambda v: type_rank.get(str(v.get("type") or "embed"), 9))
    primary_video = inline_videos[0]["url"] if inline_videos else None
    return {
        "inline_images": inline_images[:max_images],
        "inline_videos": inline_videos[:max_videos],
        "video_url": primary_video,
        "has_video": bool(primary_video),
    }


def localize_inline_images(
    inline_images: Iterable[Any],
    prefix: str,
    proxies: Optional[Dict[str, str]] = None,
    referer: Optional[str] = None,
    strict_local: bool = True,
    max_images: int = 10,
    skip_urls: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """Download, byte-validate, and localize ALL valid in-article images into `/images/<prefix>_<hash>.jpg`."""
    localized: List[Dict[str, Any]] = []
    seen: set = set()
    for su in (skip_urls or ()):
        if su:
            seen.add(str(su).strip().lower())
            seen.add(str(su).split("?")[0].strip().lower())

    for entry in (inline_images or ()):
        if len(localized) >= max_images:
            break
        if isinstance(entry, dict):
            raw_u = str(entry.get("url") or "").strip()
            caption = str(entry.get("caption") or "").strip()
            after_para = entry.get("after_para")
        elif isinstance(entry, str):
            raw_u = entry.strip()
            caption = ""
            after_para = None
        else:
            continue
        if not raw_u:
            continue
        stem = raw_u.split("?")[0].lower()
        if raw_u.lower() in seen or stem in seen:
            continue
        hosted = localize_cover_image(raw_u, prefix=prefix, proxies=proxies, referer=referer, strict_local=strict_local)
        if not hosted:
            continue
        h_low = hosted.lower()
        if h_low in seen:
            continue
        seen.add(raw_u.lower())
        seen.add(stem)
        seen.add(h_low)
        rec: Dict[str, Any] = {"url": hosted}
        if caption:
            rec["caption"] = caption[:220]
        if after_para is not None:
            rec["after_para"] = after_para
        localized.append(rec)
    return localized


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
            seen_vid_urls = set()
            for node in container.css("h2, h3, h4, picture, figure, img, video, iframe, p, blockquote, li"):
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

                if tag == "picture":
                    src_node = node.css_first("source[srcset]")
                    img_node = node.css_first("img")
                    best_u = _pick_best_srcset_url(src_node.attributes.get("srcset") or "") if src_node else ""
                    if best_u:
                        full_u = urljoin(url, html.unescape(best_u))
                        alt_txt = clean_text_fragment(img_node.attributes.get("alt") or "") if img_node else ""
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

                if tag == "figure" or tag == "img":
                    if tag == "img" and node.parent is not None and (node.parent.tag or "").lower() == "picture":
                        if node.parent.css_first("source[srcset]") is not None:
                            continue
                    img_node = node if tag == "img" else node.css_first("img")
                    if img_node is not None:
                        raw_src = _pick_best_srcset_url(img_node.attributes.get("srcset") or img_node.attributes.get("data-srcset") or "")
                        if not raw_src:
                            for attr_k in ("data-src", "data-lazy-src", "data-original", "src"):
                                val = (img_node.attributes.get(attr_k) or "").strip()
                                if val and not val.startswith("data:image/"):
                                    raw_src = val
                                    break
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

                if tag == "video":
                    poster = (node.attributes.get("poster") or "").strip()
                    v_cands: List[str] = []
                    vsrc = (node.attributes.get("src") or node.attributes.get("data-src") or "").strip()
                    if vsrc:
                        v_cands.append(vsrc)
                    for s_node in node.css("source"):
                        su = (s_node.attributes.get("src") or s_node.attributes.get("data-src") or "").strip()
                        if su:
                            v_cands.append(su)
                    for vc in v_cands:
                        vinfo = classify_playable_video_url(vc, base_url=url)
                        if vinfo and vinfo["url"] not in seen_vid_urls:
                            seen_vid_urls.add(vinfo["url"])
                            vrec = dict(vinfo)
                            vrec["after_para"] = max(-1, len(paragraphs) - 1)
                            if poster and is_valid_editorial_image(urljoin(url, poster), extra_bad_tokens=bad_image_tokens):
                                vrec["poster"] = urljoin(url, poster)
                            inline_videos.append(vrec)
                    continue

                if tag == "iframe":
                    src = html.unescape((node.attributes.get("src") or node.attributes.get("data-src") or "").strip())
                    vinfo = classify_playable_video_url(src, base_url=url)
                    if vinfo and vinfo["url"] not in seen_vid_urls:
                        seen_vid_urls.add(vinfo["url"])
                        vrec = dict(vinfo)
                        vrec["after_para"] = max(-1, len(paragraphs) - 1)
                        inline_videos.append(vrec)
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

    # Fallback 0: Precision boilerplate-free extraction via trafilatura before raw regex <p>
    if len(paragraphs) < 2 and HAS_TRAFILATURA:
        traf_paras = extract_paragraphs_with_trafilatura(
            html_text,
            url=url,
            extra_noise_phrases=extra_noise_phrases,
            extra_strip_patterns=extra_strip_patterns,
        )
        for tp in traf_paras:
            pk = tp.lower()[:120]
            if pk not in seen_p:
                seen_p.add(pk)
                paragraphs.append(tp)

    # Fallback 1: Fill missing publication date via htmldate (multi-format HTML/JSON-LD/byline parser)
    if not resolved_pub and HAS_HTMLDATE:
        hd = extract_verified_html_date(html_text, url=url, original_date=True)
        if hd:
            resolved_pub = f"{hd}T00:00:00Z"

    # Fallback 2: Regex <p> extraction strictly inside <article>/<main> after stripping script/style/nav/footer/svg
    if len(paragraphs) < 2:
        scope_m = re.search(r"<(?:article|main)[^>]*>(.*?)</(?:article|main)>", html_text, re.I | re.S)
        if scope_m:
            scope = re.sub(
                r"<(?:script|style|noscript|svg|nav|footer|aside|form)[^>]*>.*?</(?:script|style|noscript|svg|nav|footer|aside|form)>",
                " ",
                scope_m.group(1),
                flags=re.I | re.S,
            )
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

    # Supplement playable videos from JSON-LD VideoObject & og:video / twitter:player:stream
    existing_vurls = {str(v.get("url") or "") for v in inline_videos if isinstance(v, dict)}
    for vrec in _extract_videos_from_json_ld(html_text, url):
        if vrec["url"] not in existing_vurls and len(inline_videos) < 6:
            existing_vurls.add(vrec["url"])
            inline_videos.append(vrec)
    for meta_k in ("og:video:secure_url", "og:video:url", "og:video", "twitter:player:stream", "twitter:player"):
        mv = _extract_meta_bidirectional(html_text, meta_k)
        if mv:
            vinfo = classify_playable_video_url(mv, base_url=url)
            if vinfo and vinfo["url"] not in existing_vurls and len(inline_videos) < 6:
                existing_vurls.add(vinfo["url"])
                inline_videos.append(vinfo)
    type_rank = {"mp4": 0, "hls": 1, "embed": 2}
    inline_videos.sort(key=lambda v: type_rank.get(str(v.get("type") or "embed"), 9))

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
    r"^(?:By\s+[^()\n]{2,60}\s*\((?:Reuters|Bloomberg|AP|Dow\s+Jones|AFP)\)\s*[-–—:]+\s*|"
    r"[A-Z][A-Z\s,/.]{1,35}\((?:Reuters|Bloomberg|AP|Dow\s+Jones|AFP)\)\s*[-–—:]+\s*|"
    r"\((?:Reuters|Bloomberg|Dow\s+Jones|MarketWatch)\)\s*[-–—:]+\s*)",
    re.I,
)

_SYND_OPEN_HOSTS = (
    "finance.yahoo.com",
    "yahoo.com",
    "msn.com",
    "morningstar.com",
    "cnbc.com",
    "tradingview.com",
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
    min_overlap: float = 0.50,
    expected_pub_date: str = "",
    max_date_drift_days: int = 7,
) -> Dict[str, Any]:
    """
    Entity-verified syndication/corroboration fallback for metered/hard-paywall finance outlets.
    - Enforces bidirectional keyword overlap (AGENTS.md §1.7)
    - Enforces htmldate publication-date drift gate against expected URL/article date (blocks stale reprints!)
    - Uses trafilatura precision extraction fallback when DOM selectors yield < 3 paragraphs
    - Strips leading wire agency prefixes (AGENTS.md §1.1) and leading hyphens from slugs (AGENTS.md §1.5)
    """
    out: Dict[str, Any] = {"paragraphs": [], "cover_image": None, "synd_source": "", "synd_url": ""}
    ref_tokens = _extract_clean_slug_tokens(url, title)
    if len(ref_tokens) < 3:
        return out
    eff_expected_date = (expected_pub_date or _extract_expected_date_from_url(url) or "")[:10]
    from datetime import date as _date_cls
    expected_d = None
    if re.match(r"^\d{4}-\d{2}-\d{2}$", eff_expected_date):
        try:
            expected_d = _date_cls.fromisoformat(eff_expected_date)
        except ValueError:
            expected_d = None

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
            sm = re.search(r"<source[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</source>", blk, re.DOTALL | re.I)
            cand_src = html.unescape(sm.group(1)).strip() if sm else ""
            if not cand_link or cand_link in seen_links:
                continue
            # Unwrap Bing News redirect wrapper `url=...`
            if "bing.com/news/apiclick" in cand_link.lower():
                m_real = re.search(r"[?&]url=([^&]+)", cand_link)
                if m_real:
                    from urllib.parse import unquote as _unq
                    cand_link = _unq(m_real.group(1))
            if is_blocked_syndication_target(cand_link, cand_src):
                continue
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
        # Zero-Trust Tier-2 allowlist: reject all unvetted third-party domains by default
        if not is_trusted_tier2_syndication_url(target_u, cand_title):
            continue
        if source_domain and source_domain.lower() in target_u.lower():
            continue

        page_html, _ = fetch_html_multi_tier(target_u, proxies=proxies, min_len=2500, use_wayback=False)
        if not page_html:
            continue

        # Gate stale syndication reprints AT CRAWL TIME using htmldate before parsing/scoring!
        cand_date_str = extract_verified_html_date(page_html, url=target_u, original_date=True)
        if expected_d is not None and cand_date_str and re.match(r"^\d{4}-\d{2}-\d{2}$", cand_date_str):
            try:
                cand_d = _date_cls.fromisoformat(cand_date_str)
                if abs((cand_d - expected_d).days) > max_date_drift_days:
                    continue
            except ValueError:
                pass

        parsed = extract_structured_article(
            html_text=page_html,
            url=target_u,
            source_name=urlparse(target_u).netloc,
            domain=urlparse(target_u).netloc,
            body_selectors=("[itemprop='articleBody']", ".caas-body", ".article-body", "article", "main"),
            extra_noise_phrases=extra_noise_phrases,
            bad_image_tokens=bad_image_tokens,
        )
        # Prefer trafilatura main-content extraction for Tier-2 syndication pages (strips chrome/sidebars/footers far more reliably)
        raw_paras: List[str] = []
        if HAS_TRAFILATURA:
            traf_paras = extract_paragraphs_with_trafilatura(
                page_html,
                url=target_u,
                extra_noise_phrases=extra_noise_phrases,
            )
            if len(traf_paras) >= 3:
                raw_paras = traf_paras
        if len(raw_paras) < 3:
            raw_paras = parsed.get("paragraphs") or []
        cleaned_paras: List[str] = []
        for p in raw_paras:
            p2 = _WIRE_PREFIX_RE.sub("", str(p)).strip()
            p2 = clean_editorial_paragraph(p2, extra_noise_phrases=extra_noise_phrases)
            if p2 and len(p2) >= 35:
                cleaned_paras.append(p2)
        cleaned_paras = clean_article_paragraphs(cleaned_paras)
        if len(cleaned_paras) < 3 or has_paywall_or_truncation_noise(cleaned_paras):
            continue
        if detect_low_value_roundup_or_promo(
            title=str(parsed.get("title") or cand_title or ""),
            url=target_u,
            body="\n\n".join(cleaned_paras),
        )[0]:
            continue

        # Body-only semantic alignment (zero title self-match!)
        cand_tokens = extract_semantic_tokens(" ".join(cleaned_paras[:5]))
        ref_sem_tokens = extract_semantic_tokens(title or " ".join(ref_tokens))
        if not ref_sem_tokens:
            ref_sem_tokens = set(ref_tokens)
        body_hits = len(ref_sem_tokens & cand_tokens)
        body_ratio = body_hits / max(1, len(ref_sem_tokens))
        # Reject low-substance generic AI/aggregator summaries (long text with 0 numbers and 0 quotes)
        body_low = " ".join(cleaned_paras).lower()
        has_quant = bool(re.search(r"(?:\$|€|£)\d|\d+(?:\.\d+)?%|\b\d+\s*(?:bps|billion|million|trillion|tons|jobs)\b", body_low, re.I))
        has_quote = bool(re.search(r'["\u201c][^"\u201d]{15,}["\u201d]', " ".join(cleaned_paras)))
        if len(body_low) > 2200 and not has_quant and not has_quote:
            continue
        # Enforce whole-word title + opening-body semantic alignment
        parsed_title = str(parsed.get("title") or cand_title or "")
        if not is_article_relevant_to_title(title or " ".join(ref_tokens), cleaned_paras, cand_title=parsed_title, min_ratio=min_overlap, min_shared=3):
            continue
        if body_hits >= min(3, len(ref_sem_tokens)) and body_ratio >= min_overlap:
            out["paragraphs"] = cleaned_paras[:14]
            out["cover_image"] = parsed.get("cover_image")
            out["inline_images"] = parsed.get("inline_images") or []
            out["inline_videos"] = parsed.get("inline_videos") or []
            out["synd_source"] = urlparse(target_u).netloc
            out["synd_url"] = target_u
            if cand_date_str:
                out["synd_date"] = cand_date_str
            return out

    return out
