#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dedicated Financial Times (`ft.com`) Independent Penetration & Extraction Channel
==================================================================================
Multi-tier compliant pipeline:
  Tier 1a: Direct FT HTML (.n-content-body / JSON-LD) or Wayback Machine snapshot.
  Tier 1b: Official FT public RSS (`artificial-intelligence?format=rss` / `technology?format=rss`)
           & Google News `site:ft.com` lookup to recover exact headline, lead, and pubDate by UUID.
  Tier 2 : Cross-channel syndicated & corroborating open-reporting penetration (Google News RSS
           with decoded target URLs + Bing News RSS) protected by >= 35% semantic token overlap,
           multi-candidate quality scoring, WAF/paywall/caption circuit breakers, and local
           cover-image mirroring under `public/images/ft_<hash>.<ext>`.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import os
import re
import socket
import threading
import time
import urllib.parse
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import feedparser
from curl_cffi import requests as cffi_req

from crawlers.content_filters import (
    BLOCKED_SYNDICATION_DOMAINS,
    clean_article_paragraphs,
    extract_semantic_tokens,
    has_paywall_or_truncation_noise,
    is_ad_or_promo_image,
    is_article_relevant_to_title,
    is_blocked_syndication_target,
    is_editorial_noise_or_watermark,
    is_low_value_roundup_or_promo,
    is_newsletter_or_promo_noise,
    is_paywall_or_login_noise,
    is_photo_caption_or_credit,
    is_trusted_tier2_syndication_url,
    semantic_overlap_ratio,
    strip_ad_and_promo_tags,
    strip_glued_editorial_prefixes,
)
from crawlers.editorial_dom import is_valid_editorial_image_bytes, save_disk_cache

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PUBLIC_IMG_DIR = os.path.join(_PROJECT_ROOT, "public", "images")
_DISK_CACHE_FILE = os.path.join(_PROJECT_ROOT, "data", "ft_cache.json")
PUBLIC_IMG_BASE_URL = "https://ainewsradar.xyz/images"

DEFAULT_PROXIES = ["http://127.0.0.1:7897", "http://127.0.0.1:7890"]

_CACHE_LOCK = threading.Lock()
_FT_MEMORY_CACHE: Dict[str, Dict[str, Any]] = {}
_DISK_CACHE_LOADED = False
_FT_RSS_FEED_CACHE: Dict[str, Tuple[float, List[Dict[str, str]]]] = {}

FT_OFFICIAL_RSS_FEEDS = [
    "https://www.ft.com/artificial-intelligence?format=rss",
    "https://www.ft.com/technology?format=rss",
    "https://www.ft.com/rss/home",
]

# Blocked paywalls & low-quality/watermarked financial scraper domains
_BLOCKED_TIER2_DOMAINS = {
    "ft.com",
    "wsj.com",
    "bloomberg.com",
    "nytimes.com",
    "economist.com",
    "barrons.com",
    "theinformation.com",
    "luxtimes.lu",
    "marketscreener.com",
    "zonebourse.com",
    "streetinsider.com",
    "investing.com",
    "finviz.com",
    "ceo.com.pl",
    *BLOCKED_SYNDICATION_DOMAINS,
}

# Reputable journalism / research publishers prioritized during Tier-2 penetration
_TRUSTED_OPEN_DOMAINS: Dict[str, int] = {
    "pymnts.com": 45,
    "reuters.com": 50,
    "apnews.com": 50,
    "cnbc.com": 45,
    "finance.yahoo.com": 40,
    "fortune.com": 40,
    "techcrunch.com": 40,
    "theverge.com": 40,
    "arstechnica.com": 40,
    "bbc.com": 40,
    "bbc.co.uk": 40,
    "theguardian.com": 38,
    "explainx.ai": 28,
    "msn.com": 25,
}  # Must remain a strict subset of content_filters.TRUSTED_TIER2_SYNDICATION_DOMAINS

# Low-editorial crypto/newsletter wire sites penalized vs primary open journalism
_LOW_PRIORITY_DOMAINS: Dict[str, int] = {
    "phemex.com": -40,
    "panews.io": -40,
    "panewslab.com": -40,
    "techflowpost.com": -30,
    "kpmg.com": -20,
}

_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "from", "into", "over", "after", "under", "about",
    "that", "this", "these", "those", "their", "there", "what", "when", "where",
    "which", "while", "whose", "will", "would", "could", "should", "are", "was",
    "were", "has", "had", "not", "but", "yet", "more", "than", "most", "some",
    "have", "been", "being", "says", "said", "amid", "amidst", "rate", "rates",
    "twice", "overall", "major", "new",
}

_FT_NOISE_RES = [
    re.compile(r"^\s*simply sign up to\b", re.I),
    re.compile(r"\bmyft digest\b", re.I),
    re.compile(r"\bunlock the editor[’']?s digest\b", re.I),
    re.compile(r"\bsubscribe to unlock\b", re.I),
    re.compile(r"\bfinancial times subscription\b", re.I),
    re.compile(r"\breuse this content\b", re.I),
    re.compile(r"\bfollow the topics in this article\b", re.I),
    re.compile(r"\bcomments have not been allowed\b", re.I),
    re.compile(r"\bsecurity verification\b", re.I),
    re.compile(r"\bcopyright the financial times\b", re.I),
    re.compile(r"\ball news\s+top stories\s+editors[’']?\s+picks\b", re.I),
    re.compile(r"\bthe latest update follows our earlier article\b", re.I),
    re.compile(r"\bsave items to your mind and share them with any llm\b", re.I),
    re.compile(r"\bthen\s+[\$£€]\d+(?:\.\d+)?\s+per\s+month\b", re.I),
    re.compile(r"\b(?:complete|essential)\s+digital\s+access\s+to\s+quality\s+ft\s+journalism\b", re.I),
    re.compile(r"\bcheck\s+whether\s+you\s+already\s+have\s+(?:free\s+)?access\s+via\s+your\s+university\s+or\s+organi[sz]ation\b", re.I),
    re.compile(r"\bdigital\s+access\s+for\s+organi[sz]ations\b", re.I),
    re.compile(r"\bpay\s+a\s+year\s+upfront\s+and\s+save\b", re.I),
    re.compile(r"\bcancel\s+or\s+change\s+your\s+plan\s+anytime\s+during\s+your\s+trial\b", re.I),
    re.compile(r"\btry\s+unlimited\s+access\b", re.I),
]

_BAD_IMG_PATTERNS = (
    "author-headshot", "headshot", "avatar", "author-profile", "bwrite-generic-profile",
    "favicon", "site-logo", "brand-logo", "brand-ft-logo", "masthead", "logo1.jpg",
    "twitter-image.png", "pml.png", "rsslogo", "1x1", "pixel", "spacer", "tracking",
    ".svg", "wsrv.nl", "unsplash.com", "grey-placeholder", "googleusercontent.com/j6_cofbog",
)


def is_ft_url(url: str) -> bool:
    """Return True if URL belongs to Financial Times (`ft.com`)."""
    if not url or not isinstance(url, str):
        return False
    try:
        host = (urllib.parse.urlparse(url).netloc or "").lower().split(":")[0]
        return host == "ft.com" or host.endswith(".ft.com")
    except Exception:
        return "ft.com" in url.lower()


def _ft_uuid_from_url(url: str) -> str:
    m = re.search(r"/content/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", url or "", re.I)
    return m.group(1).lower() if m else ""


def _canonical_ft_key(url: str) -> str:
    u = _strip_wayback_prefix((url or "").strip())
    uuid = _ft_uuid_from_url(u)
    if uuid:
        return f"https://www.ft.com/content/{uuid}"
    return u.split("#")[0].split("?")[0]


def _strip_wayback_prefix(url: str) -> str:
    if not url:
        return ""
    m = re.match(r"^https?://web\.archive\.org/web/\d+(?:[a-z_]+)?/(https?://.+)$", url.strip(), re.I)
    return m.group(1) if m else url.strip()


def _ft_media_stem(url: str) -> str:
    """Extract canonical UUID or filename stem for FT image deduplication."""
    if not url:
        return ""
    decoded = urllib.parse.unquote(url.strip())
    m_uuid = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", decoded, re.I)
    if m_uuid:
        return m_uuid.group(1).lower()
    path = urllib.parse.urlparse(decoded).path
    base = os.path.basename(path)
    stem, _ = os.path.splitext(base)
    return stem.lower()


def _is_valid_ft_image(
    url: str,
    context_text: str = "",
    width: int = 0,
    height: int = 0,
) -> bool:
    """Validate that an image URL is genuine editorial media and not an ad banner, sponsor card, headshot, or tracking pixel."""
    return not is_ad_or_promo_image(
        url,
        context_text=context_text,
        width=width,
        height=height,
    )


def _get_proxies() -> Optional[Dict[str, str]]:
    """Auto-detect active local HTTP proxy (for dev/CN environments) with zero CI penalty."""
    env_p = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if env_p:
        return {"http": env_p, "https": env_p}
    for p in DEFAULT_PROXIES:
        try:
            parsed = urllib.parse.urlparse(p)
            host = parsed.hostname or "127.0.0.1"
            port = parsed.port or 7897
            with socket.create_connection((host, port), timeout=0.2):
                return {"http": p, "https": p}
        except OSError:
            continue
    return None


def _http_get(
    url: str,
    timeout: int = 12,
    headers: Optional[Dict[str, str]] = None,
) -> Optional[Any]:
    """Unified HTTP GET using curl_cffi TLS Chrome fingerprint with optional proxy."""
    proxies = _get_proxies()
    hdrs = {"Accept-Language": "en-US,en;q=0.9"}
    if headers:
        hdrs.update(headers)
    try:
        return cffi_req.get(
            url,
            headers=hdrs,
            impersonate="chrome124",
            proxies=proxies,
            timeout=timeout,
            allow_redirects=True,
        )
    except Exception:
        if proxies:
            try:
                return cffi_req.get(
                    url,
                    headers=hdrs,
                    impersonate="chrome124",
                    timeout=timeout,
                    allow_redirects=True,
                )
            except Exception:
                pass
    return None


def _load_disk_cache() -> None:
    global _DISK_CACHE_LOADED
    with _CACHE_LOCK:
        if _DISK_CACHE_LOADED:
            return
        _DISK_CACHE_LOADED = True
        if not os.path.exists(_DISK_CACHE_FILE):
            return
        try:
            with open(_DISK_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if not isinstance(v, dict):
                        continue
                    paras = v.get("paragraphs") or []
                    if not paras or has_paywall_or_truncation_noise(paras):
                        continue
                    cov = str(v.get("cover_image") or "")
                    if cov.startswith(f"{PUBLIC_IMG_BASE_URL}/"):
                        fname = cov.rsplit("/", 1)[-1]
                        if not os.path.exists(os.path.join(_PUBLIC_IMG_DIR, fname)):
                            v["cover_image"] = None
                    _FT_MEMORY_CACHE[k] = v
        except Exception:
            pass


def _save_disk_cache(key: str, entry: Dict[str, Any]) -> None:
    if not key or not isinstance(entry, dict):
        return
    if not entry.get("is_substantive") or has_paywall_or_truncation_noise(entry.get("paragraphs") or []):
        return
    with _CACHE_LOCK:
        _FT_MEMORY_CACHE[key] = entry
        try:
            serializable: Dict[str, Any] = {}
            for k, v in list(_FT_MEMORY_CACHE.items())[-120:]:
                if isinstance(v, dict) and v.get("is_substantive"):
                    serializable[k] = v
            save_disk_cache(_DISK_CACHE_FILE, serializable, max_entries=120)
        except Exception:
            pass


def _clean_ft_paragraph(text: str) -> str:
    """Clean FT / syndicated paragraphs from wire prefixes, nav breadcrumbs, promos, and captions."""
    if not text:
        return ""
    t = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(text)))
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([,\.;:!\?])", r"\1", t)
    if not t or len(t) < 25:
        return ""
    # Reject punctuation-free headline teaser links ("Banks Lobby to Prevent 10% Cap on Credit Card Interest")
    if len(t) < 120 and not re.search(r"[\.!\?\"'”’\)\u3002\uff01\uff1f]$", t):
        return ""
    # Reject HTML/SVG/Angular/template attribute fragments leaked inside malformed <p> tags
    if re.search(r"\{\{|\}\}|aria-label=|class=|font-size=|dominant-baseline=|text-anchor=|xmlns=", t, re.I):
        return ""
    if re.match(r"^\d+\s*[\"']\s*[a-z\-]+=", t, re.I):
        return ""
    # Strip third-party wire datelines (AGENTS.md §1.1)
    t = re.sub(
        r"^(?:By\s+[A-Z][a-zA-Z\.\-\s]{2,50}\s*\((?:Reuters|Bloomberg|AP|AFP)\)\s*[-–—]\s*|[A-Z]{2,20}(?:/[A-Z]{2,20})?\s*\((?:Reuters|AP|AFP)\)\s*[-–—:]\s*)",
        "",
        t,
    ).strip()
    # Strip trailing TradersUnion / CMS nav fragments if glued at paragraph start
    t = re.sub(r"^.*?(?:Voiceover\s*-->\s*)+", "", t, flags=re.I).strip()
    t = strip_glued_editorial_prefixes(t)
    if len(t) < 25:
        return ""
    if is_paywall_or_login_noise(t) or is_newsletter_or_promo_noise(t) or is_photo_caption_or_credit(t) or is_editorial_noise_or_watermark(t):
        return ""
    if any(rx.search(t) for rx in _FT_NOISE_RES):
        return ""
    return t


def _extract_tokens(text: str) -> Set[str]:
    """Delegate semantic token extraction to shared crawlers.content_filters helper."""
    return extract_semantic_tokens(text)


def _semantic_overlap_ratio(ref_tokens: Set[str], cand_text: str) -> Tuple[float, int]:
    """Delegate semantic overlap calculation to shared crawlers.content_filters helper."""
    return semantic_overlap_ratio(ref_tokens, cand_text)


def _extract_lead_entities(lead_hint: str, exclude_lowers: Set[str]) -> List[str]:
    """Extract proper-noun named entities and acronyms from an FT RSS lead sentence."""
    if not lead_hint:
        return []
    skip_entity_words = {
        "the", "this", "that", "these", "those", "financial", "times", "ft",
        "start", "ups", "such", "new", "legislation", "reports", "report",
        "according", "amid", "after", "before", "while", "when", "where",
    }
    entities: List[str] = []
    # Multi-word capitalized phrases (e.g. "Electric Twin", "New York", "European Commission") or acronyms
    for m in re.finditer(r"\b(?:[A-Z][a-zA-Z0-9\-]*|[A-Z]{2,})(?:\s+(?:[A-Z][a-zA-Z0-9\-]*|[A-Z]{2,}))*\b", lead_hint):
        phrase = m.group(0).strip()
        if not phrase:
            continue
        words = phrase.split()
        # Strip leading sentence-start article/generic word (e.g. "The European Commission" -> "European Commission")
        if m.start() == 0 and words:
            if len(words) == 1 and not words[0].isupper():
                continue
            if words[0].lower() in _STOPWORDS or words[0].lower() in skip_entity_words:
                words = words[1:]
                phrase = " ".join(words).strip()
        if not phrase:
            continue
        # Reject single generic words or words already in core title nouns
        if len(words) == 1:
            wl = words[0].lower()
            if len(words[0]) < 2 or wl in _STOPWORDS or wl in skip_entity_words or wl in exclude_lowers:
                continue
        else:
            # Keep phrase if at least one word adds new signal beyond core nouns/stopwords
            if all(w.lower() in _STOPWORDS or w.lower() in exclude_lowers for w in words):
                continue
            if phrase.lower() in ("financial times",):
                continue
        if phrase not in entities:
            entities.append(phrase)
    return entities


def _build_ft_search_queries(clean_title: str, lead_hint: str = "") -> List[str]:
    """Build targeted search queries from FT title + RSS lead entities so Bing/Google RSS find exact open coverage."""
    queries: List[str] = []
    if clean_title:
        queries.append(clean_title[:95])

    _HYPE_VERBS = {
        "drives", "drive", "driven", "rise", "rises", "rising", "record",
        "boom", "surge", "surges", "jump", "jumps", "soar", "soars", "sparks",
        "spark", "fuel", "fuels", "fueled", "hit", "hits", "biggest", "fastest",
        "in", "on", "to", "of", "at", "by", "as",
    }
    title_words = [
        w for w in re.findall(r"[A-Za-z0-9\-]{2,}", clean_title or "")
        if w.lower() not in _STOPWORDS and w.lower() not in _HYPE_VERBS
    ]
    all_title_nonstop = [
        w for w in re.findall(r"[A-Za-z0-9\-]{2,}", clean_title or "")
        if w.lower() not in _STOPWORDS
    ]

    # Prefer concrete domain nouns ("computer", "prices") plus topic anchor ("AI")
    core_nouns = [w for w in title_words if len(w) >= 3]
    if not core_nouns:
        core_nouns = [w for w in all_title_nonstop if len(w) >= 3]

    # Cross-pollinate concrete named entities first (e.g. "Aaru", "Electric Twin", "New York", "Illinois"),
    # then fall back to generic lead keywords so slot #1 (used by Google News RSS) is maximally discriminative.
    if lead_hint and core_nouns:
        core_lowers = {cw.lower() for cw in core_nouns}
        has_ai = bool(re.search(r"\bai\b", clean_title or "", re.I))
        base_core = core_nouns[:3]
        lead_entities = _extract_lead_entities(lead_hint, core_lowers)
        if lead_entities:
            ent_words: List[str] = []
            for ent in lead_entities:
                for ew in ent.split():
                    if ew.lower() not in {x.lower() for x in ent_words}:
                        ent_words.append(ew)
                if len(ent_words) >= 4:
                    break
            ai_suffix = ["AI"] if (has_ai and "ai" not in [x.lower() for x in base_core + ent_words]) else []
            # Slot #1: concise proper-noun entity query (highest recall for rewritten headlines & exact events)
            queries.append(" ".join(ent_words[:4] + base_core[:2] + ai_suffix))
            if len(lead_entities) >= 2:
                queries.append(" ".join(lead_entities[:2] + ai_suffix))

        lead_words = [
            w for w in re.findall(r"[A-Za-z]{2,}", lead_hint)
            if w.lower() not in _STOPWORDS
            and w.lower() not in _HYPE_VERBS
            and w.lower() not in core_lowers
            and w.lower() not in {"prices", "price", "overall", "rate", "rates", "twice", "start", "ups", "such"}
        ]
        lead_uniq: List[str] = []
        for lw in lead_words:
            if lw not in lead_uniq:
                lead_uniq.append(lw)
        if lead_uniq and not lead_entities:
            # e.g. "computer prices inflation AI"
            queries.append(" ".join(base_core + [lead_uniq[0]] + (["AI"] if has_ai and "ai" not in [x.lower() for x in base_core] else [])))
        if len(lead_uniq) >= 2:
            # e.g. "computer prices Eurozone Canada UK AI"
            queries.append(" ".join(base_core + lead_uniq[:3] + (["AI"] if has_ai and "ai" not in [x.lower() for x in base_core] else [])))

    if len(all_title_nonstop) >= 3:
        queries.append(" ".join(all_title_nonstop[:5]))

    deduped: List[str] = []
    seen_q: Set[str] = set()
    for q in queries:
        qn = " ".join(q.split())
        if qn and qn.lower() not in seen_q:
            seen_q.add(qn.lower())
            deduped.append(qn)
    return deduped[:4]


def _localize_ft_image(img_url: str, slug_hint: str = "") -> Optional[str]:
    """Download genuine editorial cover image and stage under `public/images/ft_<hash>.jpg`."""
    if not _is_valid_ft_image(img_url):
        return None
    if img_url.startswith(f"{PUBLIC_IMG_BASE_URL}/"):
        fname = img_url.rsplit("/", 1)[-1]
        if os.path.exists(os.path.join(_PUBLIC_IMG_DIR, fname)):
            return img_url
        return None
    if img_url.startswith("/images/"):
        return f"https://ainewsradar.xyz{img_url}"

    resp = _http_get(img_url, timeout=12)
    if not resp or resp.status_code != 200 or not resp.content or len(resp.content) < 8000:
        return None

    ct = (resp.headers.get("content-type") or "").lower()
    data = resp.content
    # Reject HTML error pages, SVG icons, tiny thumbnails, square white logos, or white publisher banners
    if "html" in ct or "svg" in ct or data[:15].lstrip().startswith(b"<"):
        return None
    if not is_valid_editorial_image_bytes(data, img_url):
        return None

    digest = hashlib.md5(f"{slug_hint}:{img_url}".encode("utf-8")).hexdigest()[:12]
    os.makedirs(_PUBLIC_IMG_DIR, exist_ok=True)

    # Convert WebP / PNG safely to standard progressive JPEG when Pillow is available
    target_name = f"ft_{digest}.jpg"
    target_path = os.path.join(_PUBLIC_IMG_DIR, target_name)
    try:
        import io
        from PIL import Image

        im = Image.open(io.BytesIO(data))
        if im.width < 400 or im.height < 220 or is_ad_or_promo_image(img_url, width=im.width, height=im.height):
            return None
        if im.mode in ("RGBA", "P", "LA"):
            im = im.convert("RGB")
        elif im.mode != "RGB":
            im = im.convert("RGB")
        im.save(target_path, format="JPEG", quality=88, optimize=True)
        return f"{PUBLIC_IMG_BASE_URL}/{target_name}"
    except Exception:
        ext = ".webp" if ("webp" in ct or data[:4] == b"RIFF") else (".png" if data[:4] == b"\x89PNG" else ".jpg")
        target_name = f"ft_{digest}{ext}"
        target_path = os.path.join(_PUBLIC_IMG_DIR, target_name)
        with open(target_path, "wb") as f:
            f.write(data)
        return f"{PUBLIC_IMG_BASE_URL}/{target_name}"


def _parse_ft_html(url: str, html_text: str, hint_title: str = "") -> Dict[str, Any]:
    """Parse Financial Times (or Wayback snapshot) HTML for headline, authors, body, and imagery."""
    res: Dict[str, Any] = {
        "status": "failed",
        "source": "Financial Times",
        "url": url,
        "title": hint_title or "",
        "author": "Financial Times",
        "published_at": None,
        "cover_image": None,
        "image_url": None,
        "inline_images": [],
        "subheadings": [],
        "paragraphs": [],
        "paras_count": 0,
        "full_text": "",
        "lead_paragraph": "",
        "is_substantive": False,
        "is_paywalled": False,
    }
    if not html_text or len(html_text) < 200:
        return res

    low_html = html_text.lower()
    if any(
        marker in low_html
        for marker in (
            "security verification | financial times",
            "subscribe to unlock this article",
            "complete digital access to quality ft journalism",
            "check whether you already have free access via your university",
            "digital access for organisations",
            'data-trackable="barrier"',
            "data-trackable='barrier'",
        )
    ):
        res["is_paywalled"] = True

    # 1. Title
    m_og = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    m_h1 = re.search(r'<h1[^>]*class=["\'][^"\']*o-topper__headline[^"\']*["\'][^>]*>(.*?)</h1>', html_text, re.I | re.S)
    m_title = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    raw_title = (
        (m_og.group(1) if m_og else "")
        or (re.sub(r"<[^>]+>", "", m_h1.group(1)) if m_h1 else "")
        or (re.sub(r"\s*\|\s*Financial Times\s*$", "", m_title.group(1), flags=re.I) if m_title else "")
    )
    clean_title = html_lib.unescape(" ".join(raw_title.split())).strip()
    if clean_title and clean_title.lower() not in ("subscribe to read", "security verification"):
        res["title"] = clean_title

    # 2. Published timestamp & JSON-LD fallback
    for ld_m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_text, re.I | re.S):
        try:
            ld = json.loads(ld_m.group(1))
            if isinstance(ld, list):
                ld = ld[0] if ld else {}
            if isinstance(ld, dict):
                if ld.get("datePublished") and not res["published_at"]:
                    res["published_at"] = str(ld["datePublished"]).strip()
                if ld.get("headline") and not res["title"]:
                    res["title"] = html_lib.unescape(str(ld["headline"])).strip()
        except Exception:
            pass

    # 3. Author bylines
    authors: List[str] = []
    byline_block = re.search(r'<div[^>]+class=["\'][^"\']*n-content-byline[^"\']*["\'][^>]*>(.*?)</div>', html_text, re.I | re.S)
    if byline_block:
        for am in re.finditer(r"<a[^>]*>(.*?)</a>", byline_block.group(1), re.I | re.S):
            nm = html_lib.unescape(re.sub(r"<[^>]+>", "", am.group(1))).strip()
            if nm and nm not in authors:
                authors.append(nm)
    if not authors:
        meta_auth = re.search(r'<meta[^>]+name=["\'](?:author|ft:article-author)["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
        if meta_auth:
            authors.append(html_lib.unescape(meta_auth.group(1)).strip())
    if authors:
        if len(authors) == 2:
            res["author"] = f"{authors[0]} and {authors[1]}"
        else:
            res["author"] = ", ".join(authors)

    # 4. Cover image
    m_img = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_img:
        cand_img = _strip_wayback_prefix(html_lib.unescape(m_img.group(1)).strip())
        if _is_valid_ft_image(cand_img):
            res["cover_image"] = cand_img
            res["image_url"] = cand_img

    # 5. Body container (.n-content-body preferred, else <article>; never fall back to full barrier page HTML!)
    body_match = re.search(
        r'<div[^>]+class=["\'][^"\']*n-content-body[^"\']*["\'][^>]*>(.*)',
        html_text,
        re.I | re.S,
    )
    if body_match:
        body_html = body_match.group(1)
        end_m = re.search(r"</body>", body_html, re.I)
        if end_m:
            body_html = body_html[: end_m.start()]
    else:
        art_m = re.search(r"<article[^>]*>(.*?)</article>", html_text, re.I | re.S)
        if not art_m:
            res["is_paywalled"] = True
            return res
        body_html = art_m.group(1)

    # Extract subheadings inside body
    subheadings: List[str] = []
    for hm in re.finditer(r"<h[23][^>]*>(.*?)</h[23]>", body_html, re.I | re.S):
        sh = html_lib.unescape(re.sub(r"<[^>]+>", "", hm.group(1))).strip()
        if 4 <= len(sh) <= 100 and not any(b in sh.lower() for b in ("subscribe", "comments", "related", "follow")):
            subheadings.append(sh)
    res["subheadings"] = subheadings[:8]

    # Extract inline figures (deduplicated against cover image by UUID stem, stripped of ad widgets)
    cover_stem = _ft_media_stem(res.get("cover_image") or "")
    seen_stems: Set[str] = {cover_stem} if cover_stem else set()
    inline_images: List[Dict[str, str]] = []
    clean_body_for_figs = strip_ad_and_promo_tags(body_html)
    for fig_m in re.finditer(r"<figure[^>]*>(.*?)</figure>", clean_body_for_figs, re.I | re.S):
        fig_html = fig_m.group(1)
        src_m = re.search(r'(?:src|data-src)=["\']([^"\'\s]+)["\']', fig_html, re.I)
        if not src_m:
            continue
        img_u = _strip_wayback_prefix(html_lib.unescape(src_m.group(1)).strip())
        if not _is_valid_ft_image(img_u, context_text=fig_m.group(0)):
            continue
        stem = _ft_media_stem(img_u)
        if stem and stem in seen_stems:
            continue
        seen_stems.add(stem)
        cap_m = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", fig_html, re.I | re.S)
        cap = html_lib.unescape(re.sub(r"<[^>]+>", "", cap_m.group(1))).strip() if cap_m else ""
        inline_images.append({"url": img_u, "caption": cap[:160], "alt": cap[:100]})
        if len(inline_images) >= 10:
            break
    res["inline_images"] = inline_images
    try:
        from crawlers.editorial_dom import extract_article_media as _extract_media
        ft_media = _extract_media(html_text, url, cover_image=res.get("cover_image"))
        if ft_media.get("inline_videos"):
            res["inline_videos"] = ft_media["inline_videos"]
            res["video_url"] = ft_media.get("video_url")
            res["has_video"] = True
    except Exception:
        pass

    # Extract paragraphs
    raw_paras = re.findall(r"<p[^>]*>(.*?)</p>", body_html, re.I | re.S)
    inline_caps = [im["caption"] for im in inline_images if im.get("caption")]
    clean_paras: List[str] = []
    for rp in raw_paras:
        cp = _clean_ft_paragraph(rp)
        if cp:
            clean_paras.append(cp)

    clean_paras = clean_article_paragraphs(clean_paras, inline_images=inline_images)
    # Remove any paragraph identical to a figure caption
    if inline_caps:
        cap_lows = {c.lower() for c in inline_caps}
        clean_paras = [p for p in clean_paras if p.lower() not in cap_lows]

    if clean_paras:
        res["paragraphs"] = clean_paras
        res["paras_count"] = len(clean_paras)
        res["full_text"] = "\n\n".join(clean_paras)
        res["lead_paragraph"] = clean_paras[0]
        res["is_substantive"] = len(clean_paras) >= 3 or len(res["full_text"]) >= 300
        if res["is_substantive"] and not res["is_paywalled"]:
            res["status"] = "success"
    return res


def _resolve_ft_meta_from_feeds(url: str, hint_title: str = "") -> Dict[str, str]:
    """
    When ft.com article HTML is 403-blocked, recover authoritative FT headline,
    lead description, and pubDate from FT's public RSS feeds (matched by UUID)
    or Google News `site:ft.com` RSS.
    """
    meta = {"title": hint_title or "", "description": "", "published_at": ""}
    uuid = _ft_uuid_from_url(url)
    now = time.time()

    # 1. Search cached/live FT public RSS feeds by content UUID
    if uuid:
        for feed_url in FT_OFFICIAL_RSS_FEEDS:
            cached = _FT_RSS_FEED_CACHE.get(feed_url)
            entries: List[Dict[str, str]] = []
            if cached and (now - cached[0]) < 900:
                entries = cached[1]
            else:
                r = _http_get(feed_url, timeout=10)
                if r and r.status_code == 200 and r.text:
                    fp = feedparser.parse(r.text)
                    entries = [
                        {
                            "title": (e.get("title") or "").strip(),
                            "link": (e.get("link") or "").strip(),
                            "id": (e.get("id") or "").strip(),
                            "summary": re.sub(r"<[^>]+>", " ", (e.get("summary") or e.get("description") or "")).strip(),
                            "published": (e.get("published") or "").strip(),
                        }
                        for e in (fp.entries or [])
                    ]
                    _FT_RSS_FEED_CACHE[feed_url] = (now, entries)
            for e in entries:
                if uuid in e["link"].lower() or uuid == e["id"].lower():
                    if e["title"]:
                        meta["title"] = e["title"]
                    if e["summary"]:
                        meta["description"] = e["summary"]
                    if e["published"]:
                        meta["published_at"] = e["published"]
                    return meta

    # 2. Fallback: Google News RSS exact UUID or hint_title query on site:ft.com
    q_str = uuid if (uuid and not meta["title"]) else (f'site:ft.com "{meta["title"]}"' if meta["title"] else "")
    if q_str:
        g_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q_str)}&hl=en-US&gl=US&ceid=US:en"
        rg = _http_get(g_url, timeout=10)
        if rg and rg.status_code == 200 and rg.text:
            fg = feedparser.parse(rg.text)
            for e in (fg.entries or [])[:5]:
                t = (e.get("title") or "").rsplit(" - ", 1)[0].strip()
                if t and not meta["title"]:
                    meta["title"] = t
                if (e.get("published") or "") and not meta["published_at"]:
                    meta["published_at"] = e["published"]
                break

    return meta


def _decode_gnews_urls_batch(gnews_urls: List[str]) -> Dict[str, str]:
    """Batch-decode Google News redirect links in a single request to avoid per-link throttling."""
    out: Dict[str, str] = {}
    targets = [u for u in gnews_urls if u and "news.google.com/rss/articles" in u]
    if not targets:
        return out
    try:
        from googlenewsdecoder import gnewsdecoder
        proxies = _get_proxies()
        proxy_url = proxies["https"] if proxies else None
        results = (
            gnewsdecoder(targets, interval=0.25, proxy=proxy_url)
            if proxy_url
            else gnewsdecoder(targets, interval=0.25)
        )
        if isinstance(results, list):
            for orig, res in zip(targets, results):
                if isinstance(res, dict) and (res.get("success") or res.get("status")) and res.get("decoded_url"):
                    out[orig] = res["decoded_url"]
    except Exception:
        pass
    return out


def _is_date_close(cand_pub: str, ft_pub: str, max_days: float = 1.0) -> bool:
    """Reject stale archive articles (> 24h older/newer) when both publish dates are known."""
    if not cand_pub or not ft_pub:
        return True
    try:
        from email.utils import parsedate_to_datetime
        dt_c = parsedate_to_datetime(cand_pub) if "," in cand_pub else None
        dt_f = parsedate_to_datetime(ft_pub) if "," in ft_pub else None
        if dt_c and dt_f:
            return abs((dt_f - dt_c).total_seconds()) <= max_days * 86400
    except Exception:
        pass
    return True


def _extract_generic_article_fields(cand_url: str, html_text: str) -> Dict[str, Any]:
    """Lightweight isolated extraction of title, author, paragraphs, and cover image from open reporting."""
    out: Dict[str, Any] = {
        "title": "",
        "author": "",
        "cover_image": None,
        "paragraphs": [],
        "inline_images": [],
    }
    if not html_text or len(html_text) < 400:
        return out

    low_all = html_text.lower()
    if any(m in low_all for m in (
        "security verification",
        "just a moment",
        "keep out automated programs",
        "then $75 per month",
        "complete digital access to quality ft journalism",
        "this is a paid press release",
        "no lock-in contract",
        "the australian digital subscription",
        "view offer your selection",
    )):
        return out

    # Headline
    m_og = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    m_t = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    raw_t = (m_og.group(1) if m_og else "") or (re.sub(r"<[^>]+>", "", m_t.group(1)) if m_t else "")
    out["title"] = html_lib.unescape(" ".join(raw_t.split())).strip()

    # Author
    m_au = re.search(r'<meta[^>]+name=["\']author["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_au:
        au = html_lib.unescape(m_au.group(1)).strip()
        if 2 < len(au) < 60 and not any(b in au.lower() for b in ("admin", "staff", "editor", "unknown")):
            out["author"] = au

    # Cover image (og:image / twitter:image -> fallback clean editorial image inside stripped <article>)
    for rx in (
        r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
        r'<meta[^>]+name=["\']twitter:image(?::src)?["\'][^>]+content=["\']([^"\']+)["\']',
    ):
        mi = re.search(rx, html_text, re.I)
        if mi:
            img_u = html_lib.unescape(mi.group(1)).strip()
            if _is_valid_ft_image(img_u, context_text=mi.group(0)):
                out["cover_image"] = img_u
                break

    # Body container preference: <article> -> <main> (never raw full-page <html> fallback)
    art_m = re.search(r"<article[^>]*>(.*?)</article>", html_text, re.I | re.S)
    scope_html = art_m.group(1) if art_m and len(art_m.group(1)) > 400 else ""
    if not scope_html:
        main_m = re.search(r"<main[^>]*>(.*?)</main>", html_text, re.I | re.S)
        scope_html = main_m.group(1) if main_m and len(main_m.group(1)) > 400 else ""

    if scope_html:
        # Strip ad/sponsor/svg/form/button/nav/header/footer/aside tags inside scope before extracting image/paragraphs
        scope_html = strip_ad_and_promo_tags(scope_html)
        scope_html = re.sub(
            r"<(?:nav|header|footer|aside|script|style|svg|noscript|button|form|template)[^>]*>.*?</(?:nav|header|footer|aside|script|style|svg|noscript|button|form|template)>",
            " ",
            scope_html,
            flags=re.I | re.S,
        )

        if not out["cover_image"]:
            for im_m in re.finditer(r"<img[^>]+(?:src|data-src)=[\"']([^\"'\s]+)[\"'][^>]*>", scope_html, re.I):
                cand_u = html_lib.unescape(im_m.group(1)).strip()
                tag_s = im_m.group(0)
                w_m = re.search(r'\bwidth=["\']?(\d+)', tag_s, re.I)
                h_m = re.search(r'\bheight=["\']?(\d+)', tag_s, re.I)
                w_val = int(w_m.group(1)) if w_m else 0
                h_val = int(h_m.group(1)) if h_m else 0
                if _is_valid_ft_image(cand_u, context_text=tag_s, width=w_val, height=h_val):
                    out["cover_image"] = cand_u
                    break
        raw_ps = re.findall(r"<p[^>]*>(.*?)</p>", scope_html, re.I | re.S)
    else:
        raw_ps = []

    if is_low_value_roundup_or_promo(title=out["title"], url=cand_url, body="\n".join(raw_ps)):
        raw_ps = []

    clean_ps: List[str] = []
    for rp in raw_ps:
        plain_rp = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", rp))).strip()
        if clean_ps and len(clean_ps) >= 3 and re.search(
            r"^(?:for\s+all\s+daily\b.*\bsubscribe\s+to\b|subscribe\s+to\s+|recommended\s*:?\s*$|related\s+(?:articles|stories)\s*:?\s*$)",
            plain_rp,
            re.I,
        ):
            break
        cp = _clean_ft_paragraph(rp)
        if cp and cp not in clean_ps:
            clean_ps.append(cp)

    # Also check JSON-LD articleBody if <p> extraction yielded <3 paragraphs (e.g. React/SPA sites)
    if len(clean_ps) < 3:
        for ldm in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_text, re.I | re.S):
            try:
                ld = json.loads(ldm.group(1))
                if isinstance(ld, dict) and isinstance(ld.get("articleBody"), str):
                    body_str = html_lib.unescape(ld["articleBody"]).strip()
                    chunks = [c.strip() for c in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", body_str) if len(c.strip()) > 35]
                    if len(chunks) >= 3:
                        # Group pairs into natural paragraphs if split per sentence
                        grouped: List[str] = []
                        buf = ""
                        for ch in chunks:
                            if len(buf) + len(ch) < 320:
                                buf = (buf + " " + ch).strip()
                            else:
                                if buf:
                                    cleaned = _clean_ft_paragraph(buf)
                                    if cleaned:
                                        grouped.append(cleaned)
                                buf = ch
                        if buf:
                            cleaned = _clean_ft_paragraph(buf)
                            if cleaned:
                                grouped.append(cleaned)
                        if len(grouped) > len(clean_ps):
                            clean_ps = grouped
                        break
            except Exception:
                pass

    clean_ps = clean_article_paragraphs(clean_ps)
    if clean_ps and is_low_value_roundup_or_promo(title=out["title"], url=cand_url, body="\n\n".join(clean_ps)):
        clean_ps = []
    if has_paywall_or_truncation_noise(clean_ps):
        # Drop only trailing truncated paragraphs if core article is rich, else discard
        non_trunc = [p for p in clean_ps if not is_paywall_or_login_noise(p)]
        if len(non_trunc) < 3 or any("keep out automated programs" in p.lower() for p in clean_ps):
            clean_ps = []
        else:
            clean_ps = clean_article_paragraphs(non_trunc)

    out["paragraphs"] = clean_ps[:18]
    return out


def _fetch_ft_open_coverage(
    ft_title: str,
    ft_url: str,
    lead_hint: str = "",
    ft_pub_date: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Tier-2 Cross-Channel Penetration:
    Queries Bing News RSS & Google News RSS for authoritative open-reporting coverage
    matching the FT headline (>= 35% token overlap & close publication window), extracts
    clean full paragraphs + genuine non-ad editorial cover image, scores candidates
    holistically (no blind early return), and returns the best validated package.
    """
    clean_title = re.sub(r"\s*[-|]\s*Financial Times\s*$", "", ft_title or "", flags=re.I).strip()
    ref_tokens = _extract_tokens(clean_title)
    if len(ref_tokens) < 2:
        return None
    lead_tokens = _extract_tokens(lead_hint)

    search_queries = _build_ft_search_queries(clean_title, lead_hint=lead_hint)
    candidates: List[Tuple[str, str, str, str]] = []
    seen_urls: Set[str] = set()

    # 1. Bing News RSS across FT-derived query variants (direct target URLs without batchexecute)
    for b_q in search_queries:
        rb = _http_get(f"https://www.bing.com/news/search?q={urllib.parse.quote(b_q)}&format=rss", timeout=10)
        if rb and rb.status_code == 200 and "<item>" in rb.text:
            fb = feedparser.parse(rb.text)
            for e in (fb.entries or [])[:8]:
                raw_l = e.get("link") or ""
                real_u = urllib.parse.unquote(raw_l.split("url=")[1].split("&")[0]) if "url=" in raw_l else raw_l
                if not real_u.startswith("http"):
                    continue
                pub_s = e.get("published") or ""
                if not _is_date_close(pub_s, ft_pub_date):
                    continue
                key_u = real_u.split("#")[0]
                if key_u not in seen_urls:
                    seen_urls.add(key_u)
                    candidates.append((real_u, e.get("title") or "", pub_s, re.sub(r"<[^>]+>", " ", e.get("summary") or "").strip()))

    # 2. Google News RSS (single batch-decode request)
    g_raw: List[Tuple[str, str, str, str]] = []
    for g_q in search_queries[:2]:
        rg = _http_get(f"https://news.google.com/rss/search?q={urllib.parse.quote(g_q)}&hl=en-US&gl=US&ceid=US:en", timeout=10)
        if rg and rg.status_code == 200 and "<item>" in rg.text:
            fg = feedparser.parse(rg.text)
            for e in (fg.entries or [])[:10]:
                rss_t = (e.get("title") or "").rsplit(" - ", 1)[0].strip()
                pub_s = e.get("published") or ""
                if not _is_date_close(pub_s, ft_pub_date):
                    continue
                ov, shared = _semantic_overlap_ratio(ref_tokens, rss_t)
                if ov < 0.35 or shared < 2:
                    continue
                raw_u = e.get("link") or ""
                if raw_u and raw_u not in {x[0] for x in g_raw}:
                    g_raw.append((raw_u, rss_t, pub_s, ""))
        if len(g_raw) >= 6:
            break

    decoded_map = _decode_gnews_urls_batch([x[0] for x in g_raw[:6]])
    for raw_u, rss_t, pub_s, desc_s in g_raw[:6]:
        dec_u = decoded_map.get(raw_u) or raw_u
        if dec_u.startswith("http") and "news.google.com" not in dec_u:
            key_u = dec_u.split("#")[0]
            if key_u not in seen_urls:
                seen_urls.add(key_u)
                candidates.append((dec_u, rss_t, pub_s, desc_s))

    # Score & filter candidate URLs before HTTP fetch
    fetch_queue: List[Tuple[int, str, str, str]] = []
    for cand_u, rss_t, rss_pub, rss_desc in candidates:
        host = (urllib.parse.urlparse(cand_u).netloc or "").lower().removeprefix("www.")
        if any(host == bd or host.endswith("." + bd) for bd in _BLOCKED_TIER2_DOMAINS) or not is_trusted_tier2_syndication_url(cand_u, rss_t):
            continue
        ov, shared = _semantic_overlap_ratio(ref_tokens, f"{rss_t} {rss_desc[:120]}")
        if ov < 0.35 or shared < 2:
            continue
        prior = 0
        for td, pts in _TRUSTED_OPEN_DOMAINS.items():
            if host == td or host.endswith("." + td):
                prior += pts
                break
        for ld, pen in _LOW_PRIORITY_DOMAINS.items():
            if host == ld or host.endswith("." + ld):
                prior += pen
                break
        if "financial times" in (rss_t + " " + rss_desc).lower():
            prior += 35
        if lead_tokens:
            ov_lead, _ = _semantic_overlap_ratio(lead_tokens, f"{rss_t} {rss_desc}")
            prior += int(ov_lead * 30)
        fetch_queue.append((prior + int(ov * 40), cand_u, rss_t, rss_pub))

    fetch_queue.sort(key=lambda x: x[0], reverse=True)

    scored_results: List[Tuple[int, Dict[str, Any]]] = []
    for base_prior, cand_u, rss_t, rss_pub in fetch_queue[:10]:
        r = _http_get(cand_u, timeout=10)
        if not r or r.status_code != 200 or not r.text:
            continue
        ext = _extract_generic_article_fields(cand_u, r.text)
        paras = ext["paragraphs"]
        if len(paras) < 3 or sum(len(p) for p in paras) < 300:
            continue
        if has_paywall_or_truncation_noise(paras):
            continue

        # Verify actual body paragraphs strictly align with FT headline tokens (zero title self-match)
        verify_body = " ".join(paras[:4])
        ov_body, shared_body = _semantic_overlap_ratio(ref_tokens, verify_body)
        req_shared = 3 if len(ref_tokens) >= 4 else 2
        if ov_body < 0.55 or shared_body < req_shared:
            continue
        if not is_article_relevant_to_title(clean_title, paras, cand_title=(ext["title"] or rss_t), min_ratio=0.50, min_shared=req_shared):
            continue

        score = base_prior
        if ext["cover_image"] and _is_valid_ft_image(ext["cover_image"]):
            score += 100
        if len("\n\n".join(paras)) >= 800:
            score += 35
        full_lower = " ".join(paras).lower()
        cites_ft = ("financial times" in full_lower or " ft " in full_lower or "(ft)" in full_lower)
        if cites_ft:
            score += 110
        if lead_tokens:
            ov_l_body, shared_l = _semantic_overlap_ratio(lead_tokens, full_lower)
            score += shared_l * 35 + int(ov_l_body * 60)
        if ext["author"]:
            score += 15

        scored_results.append((score, {
            "cand_url": cand_u,
            "author": ext["author"] or "Financial Times",
            "cover_image": ext["cover_image"],
            "paragraphs": paras,
            "published_at": rss_pub,
            "cites_ft": cites_ft,
        }))

    if not scored_results:
        # Image-only fallback: recover an authentic verified cover photo from closely matching open coverage
        for _, cand_u, rss_t, _ in fetch_queue[:6]:
            ov_c, sh_c = _semantic_overlap_ratio(ref_tokens, rss_t)
            if ov_c < 0.50 or sh_c < 2:
                continue
            r_img = _http_get(cand_u, timeout=8)
            if not r_img or r_img.status_code != 200 or not r_img.text:
                continue
            ext_img = _extract_generic_article_fields(cand_u, r_img.text)
            cov_cand = ext_img.get("cover_image")
            if cov_cand and _is_valid_ft_image(cov_cand):
                return {
                    "cand_url": cand_u,
                    "author": ext_img.get("author") or "Financial Times",
                    "cover_image": cov_cand,
                    "paragraphs": ext_img.get("paragraphs") if len(ext_img.get("paragraphs") or []) >= 2 else [],
                    "published_at": "",
                    "cites_ft": False,
                }
        return None

    scored_results.sort(key=lambda x: x[0], reverse=True)
    _, best = scored_results[0]
    return best


def crawl_ft(
    url: str,
    title: str = "",
    html_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Isolated Financial Times (`ft.com`) Multi-Tier Penetration Crawler.
    Accepts `crawl_ft(url, html_text=...)` (extractor/audit) and `crawl_ft(url, title=...)` (pipeline).
    """
    _load_disk_cache()
    base_res: Dict[str, Any] = {
        "status": "failed",
        "source": "Financial Times",
        "url": url,
        "title": title or "",
        "author": "Financial Times",
        "published_at": None,
        "cover_image": None,
        "image_url": None,
        "inline_images": [],
        "subheadings": [],
        "paragraphs": [],
        "paras_count": 0,
        "full_text": "",
        "lead_paragraph": "",
        "is_substantive": False,
        "is_paywalled": False,
    }
    if not url or not is_ft_url(url):
        return base_res

    # Synchronous test/audit path with injected HTML (must remain side-effect-free & offline)
    if html_text is not None:
        parsed = _parse_ft_html(url, html_text, hint_title=title)
        if parsed["is_substantive"] and not parsed["cover_image"]:
            parsed["cover_image"] = None
        return parsed

    cache_key = _canonical_ft_key(url)
    with _CACHE_LOCK:
        cached = _FT_MEMORY_CACHE.get(cache_key)
    if cached and cached.get("is_substantive") and not has_paywall_or_truncation_noise(cached.get("paragraphs") or []):
        # Respect missing title upgrade if caller didn't pass one
        res_copy = dict(cached)
        res_copy["url"] = url
        if title and not res_copy.get("title"):
            res_copy["title"] = title
        return res_copy

    # Tier 1a: Direct FT HTTP -> Wayback Machine
    for candidate_fetch in (url,):
        resp = _http_get(candidate_fetch, timeout=12)
        if resp and resp.status_code == 200 and resp.text:
            parsed = _parse_ft_html(url, resp.text, hint_title=title)
            if parsed["is_substantive"] and not parsed["is_paywalled"]:
                if parsed.get("cover_image"):
                    loc_img = _localize_ft_image(parsed["cover_image"], slug_hint=_ft_uuid_from_url(url) or cache_key)
                    parsed["cover_image"] = loc_img
                    parsed["image_url"] = loc_img
                _save_disk_cache(cache_key, parsed)
                return parsed

    # Wayback Machine fallback
    wb_api = f"https://archive.org/wayback/available?url={urllib.parse.quote(_canonical_ft_key(url))}"
    r_wb = _http_get(wb_api, timeout=10)
    if r_wb and r_wb.status_code == 200:
        try:
            snap = (r_wb.json().get("archived_snapshots") or {}).get("closest") or {}
            snap_u = snap.get("url")
            if snap.get("available") and snap_u:
                rw = _http_get(snap_u, timeout=12)
                if rw and rw.status_code == 200 and rw.text:
                    parsed = _parse_ft_html(url, rw.text, hint_title=title)
                    if parsed["is_substantive"] and not parsed["is_paywalled"]:
                        if parsed.get("cover_image"):
                            loc_img = _localize_ft_image(parsed["cover_image"], slug_hint=_ft_uuid_from_url(url) or cache_key)
                            parsed["cover_image"] = loc_img
                            parsed["image_url"] = loc_img
                        _save_disk_cache(cache_key, parsed)
                        return parsed
        except Exception:
            pass

    # Tier 1b: Recover canonical FT headline / lead / pubDate from FT Official RSS or Google News `site:ft.com`
    ft_meta = _resolve_ft_meta_from_feeds(url, hint_title=title)
    resolved_title = ft_meta.get("title") or title or ""
    if resolved_title:
        base_res["title"] = resolved_title
    if ft_meta.get("published_at"):
        base_res["published_at"] = ft_meta["published_at"]

    # Tier 2: Multi-channel Open-Reporting & Syndicated Wire Penetration
    if resolved_title:
        open_pkg = _fetch_ft_open_coverage(
            resolved_title,
            url,
            lead_hint=ft_meta.get("description") or "",
            ft_pub_date=ft_meta.get("published_at") or "",
        )
        if open_pkg:
            loc_img = None
            if open_pkg.get("cover_image"):
                loc_img = _localize_ft_image(
                    open_pkg["cover_image"],
                    slug_hint=_ft_uuid_from_url(url) or resolved_title[:40],
                )
            if loc_img:
                base_res["cover_image"] = loc_img
                base_res["image_url"] = loc_img
            if open_pkg.get("paragraphs"):
                paras = clean_article_paragraphs(open_pkg["paragraphs"])
                if paras and not has_paywall_or_truncation_noise(paras):
                    base_res["paragraphs"] = paras
                    base_res["paras_count"] = len(paras)
                    base_res["full_text"] = "\n\n".join(paras)
                    base_res["lead_paragraph"] = paras[0]
                    base_res["author"] = open_pkg.get("author") or "Financial Times"
                    if not base_res["published_at"] and open_pkg.get("published_at"):
                        base_res["published_at"] = open_pkg["published_at"]
                    base_res["is_substantive"] = len(paras) >= 3 or len(base_res["full_text"]) >= 300
                    base_res["is_paywalled"] = False
                    base_res["syndicated_from"] = open_pkg.get("cand_url")
                    if base_res["is_substantive"]:
                        base_res["status"] = "success"
                        _save_disk_cache(cache_key, base_res)
                    return base_res

    base_res["is_paywalled"] = True
    return base_res
